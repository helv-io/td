"""Static scenery for the battlefield, packed many to one file.

A Prop is a Model, so everything in kit.scenery works on it. It may also
carry cards: meshes mapped onto ready-made RGBA tiles, for leaves, grass and
flowers. `write_pack` bakes every prop, lays their textures into one atlas
and writes a glTF file with one named mesh per prop. See
tools/models/props.py.

Scale: 1 unit = 50 pixels of the 1280x720 map core. +y is the front, +z up,
the ground is z = 0.

Per vertex the game reads four values in 0..1:
  sway   how far the wind moves it (1 is about 0.1 units)
  glow   self lit
  leaf   1 for foliage: lit softly, and normals are never flipped
  snow   how readily snow settles on upward faces in winter
"""
import json, math, os, struct, tempfile
import numpy as np
from .geo import V, norm
from .model import Model


class Tile:
    """An RGBA image (h, w, 4) in 0..1, row 0 at the top, shared by cards."""

    def __init__(self, img):
        self.img = np.asarray(img, np.float32)


class _Still:
    def __init__(self, m):
        self.m = m

    def add(self, fn):
        pass

    def done(self, *a):
        pass


class Prop(Model):
    def __init__(self, name, unit=2.0, tex=256, sway=None, snow=1.0, leaf=0.0, **meta):
        """sway: fn(P) -> 0..1 for the baked body. meta goes to the game."""
        meta.setdefault("ao_reach", 0.16)
        super().__init__(name, unit=unit, tex=tex, **meta)
        self.sway, self.snow, self.leaf = sway, snow, leaf
        self.cards = []
        self.rig = _Still(self)   # for scenery helpers that want a rig
        self.marks = {}

    def mark(self, kind, p):
        """A point for the game: torch, smoke, window, light, forge, glow,
        hub, door. Further points of a kind are numbered from 1."""
        i = 0
        while (kind if i == 0 else f"{kind}{i}") in self.marks:
            i += 1
        self.marks[kind if i == 0 else f"{kind}{i}"] = V(p)

    def card(self, mesh, tile, sway=0.0, glow=0.0, leaf=1.0, snow=0.0, col=1.0):
        """Add a mesh whose uv (0..1, v up) maps onto `tile`. Each value is a
        number, a per vertex array, or fn(P). `col` multiplies the texture
        and may be an (n, 3) array, so one grey tile serves many hues."""
        n = len(mesh.v)
        val = lambda x: np.broadcast_to(np.asarray(x(mesh.v) if callable(x) else x, float), (n,)).copy()
        c = np.asarray(col(mesh.v) if callable(col) else col, float)
        c = np.broadcast_to(c[:, None] if c.ndim == 1 and len(c) == n and n != 3 else c, (n, 3)).copy()
        self.cards.append(dict(mesh=mesh, tile=tile, fx=np.stack([val(sway), val(glow), val(leaf), val(snow)], 1), col=c))
        return mesh


# ---------------------------------------------------------------- packing
def _gl(p):
    p = np.asarray(p, float).reshape(-1, 3)
    return np.stack([-p[:, 0], p[:, 2], p[:, 1]], 1)


def _weld(v, n, uv, col, fx, f):
    key = np.round(np.hstack([v * 2000, n * 100, uv * 8192, col * 255, fx * 255])).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return v[first], n[first], uv[first], col[first], fx[first], inv.reshape(-1)[f]


def bake_prop(P):
    """Returns the pieces of a prop: [(image, v, n, uv, col, fx, f)]."""
    from . import bake
    out = []
    if P.parts or P.sculpts:
        bake.clear()
        M = bake.bake(P, log=lambda s: None)
        v = M["v"]
        img = np.dstack([M["img"][::-1], np.ones(M["img"].shape[:2])]).astype(np.float32)
        uv = np.stack([M["uv"][:, 0], 1 - M["uv"][:, 1]], 1)
        sway = np.broadcast_to(np.asarray(P.sway(v) if callable(P.sway) else (P.sway or 0.0), float), (len(v),))
        fx = np.stack([sway, M["fin"][:, 2], np.full(len(v), P.leaf), np.full(len(v), P.snow)], 1)
        out.append((img, *_weld(v, M["n"], uv, np.ones((len(v), 3)), fx, M["f"])))
    by = {}
    for c in P.cards:
        by.setdefault(id(c["tile"]), []).append(c)
    for cs in by.values():
        off, vs, ns, us, cl, fx, fs = 0, [], [], [], [], [], []
        for c in cs:
            m = c["mesh"]
            vs.append(m.v); ns.append(m.normals()); us.append(np.stack([m.uv[:, 0], 1 - m.uv[:, 1]], 1))
            cl.append(c["col"]); fx.append(c["fx"]); fs.append(m.f + off); off += len(m.v)
        out.append((cs[0]["tile"].img, *_weld(*map(np.vstack, (vs, ns, us, cl, fx, fs)))))
    return out


def _layout(sizes, W, pad):
    """Shelf packing, tallest first. Returns positions and the height used."""
    order = sorted(range(len(sizes)), key=lambda i: -sizes[i][1])
    pos, x, y, row = [None] * len(sizes), 0, 0, 0
    for i in order:
        w, h = sizes[i]
        if x + w + pad * 2 > W:
            x, y, row = 0, y + row, 0
        pos[i] = (x + pad, y + pad)
        x += w + pad * 2; row = max(row, h + pad * 2)
    return pos, y + row


def _bleed(img):
    """Spread colour under transparent texels so that edges stay clean."""
    rgb, a = img[..., :3].copy(), img[..., 3]
    m = a > 0.3
    if m.all() or not m.any():
        return img
    acc = rgb * m[..., None]; w = m.astype(np.float32)
    # push-pull fill over a small pyramid
    pyr = [(acc, w)]
    while min(pyr[-1][1].shape) > 4:
        c, k = pyr[-1]
        h2, w2 = k.shape[0] // 2 * 2, k.shape[1] // 2 * 2
        c, k = c[:h2, :w2], k[:h2, :w2]
        pyr.append((c.reshape(h2 // 2, 2, w2 // 2, 2, 3).sum((1, 3)), k.reshape(h2 // 2, 2, w2 // 2, 2).sum((1, 3))))
    c, k = pyr[-1]
    fill = np.where(k[..., None] > 0, c / np.maximum(k, 1e-6)[..., None], rgb[m].mean(0))
    for c, k in reversed(pyr[:-1]):
        up = np.repeat(np.repeat(fill, 2, 0), 2, 1)
        up = np.pad(up, ((0, k.shape[0] - up.shape[0]), (0, k.shape[1] - up.shape[1]), (0, 0)), mode="edge")
        fill = np.where(k[..., None] > 0, c / np.maximum(k, 1e-6)[..., None], up)
    return np.dstack([np.where(m[..., None], rgb, fill), a]).astype(np.float32)


def encode(img, quality=90):
    """RGBA float image, row 0 at the top -> (bytes, mime)."""
    import bpy
    h, w = img.shape[:2]
    alpha = bool((img[..., 3] < 0.99).any())
    im = bpy.data.images.new("pack", w, h, alpha=alpha)
    if alpha:
        im.alpha_mode = "CHANNEL_PACKED"
    im.pixels.foreach_set(np.ascontiguousarray(img[::-1], np.float32).ravel())
    path = os.path.join(tempfile.mkdtemp(), "t.webp")
    im.filepath_raw = path; im.file_format = "WEBP"
    im.save(filepath=path, quality=quality)
    bpy.data.images.remove(im)
    return open(path, "rb").read(), "image/webp"


def write_pack(props, path, width=2048, pad=6):
    """props: [(Prop, pieces)] as returned by bake_prop."""
    imgs, index = [], {}
    for _, pieces in props:
        for pc in pieces:
            if id(pc[0]) not in index:
                index[id(pc[0])] = len(imgs); imgs.append(pc[0])
    sizes = [(i.shape[1], i.shape[0]) for i in imgs]
    pos, H = _layout(sizes, width, pad)
    H = int(math.ceil(H / 4) * 4)
    atlas = np.zeros((H, width, 4), np.float32); atlas[..., 3] = 1
    for im, (x, y) in zip(imgs, pos):
        im = np.pad(_bleed(im), ((pad, pad), (pad, pad), (0, 0)), mode="edge")
        atlas[y - pad:y - pad + im.shape[0], x - pad:x - pad + im.shape[1]] = im

    blob, views, accs = bytearray(), [], []

    def view(data, target=None, stride=None):
        while len(blob) % 4:
            blob.append(0)
        v = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)}
        if target: v["target"] = target
        if stride: v["byteStride"] = stride
        blob.extend(data); views.append(v)
        return len(views) - 1

    def acc(arr, ct, dt, typ, target=34962, normalized=False, minmax=False, stride=None):
        arr = np.ascontiguousarray(np.asarray(arr).astype(dt))
        a = {"bufferView": view(arr.tobytes(), target, stride), "componentType": ct, "count": len(arr), "type": typ}
        if normalized: a["normalized"] = True
        if minmax: a["min"], a["max"] = arr.min(0).tolist(), arr.max(0).tolist()
        accs.append(a)
        return len(accs) - 1

    data, mime = encode(atlas)
    image = {"bufferView": view(data), "mimeType": mime}
    meshes, nodes, meta = [], [], {}
    for P, pieces in props:
        off, V_, N_, U_, C_, X_, F_ = 0, [], [], [], [], [], []
        for im, v, n, uv, col, fx, f in pieces:
            x, y = pos[index[id(im)]]
            V_.append(v); N_.append(n); C_.append(col); X_.append(fx); F_.append(f + off); off += len(v)
            U_.append((np.clip(uv, 0, 1) * [im.shape[1], im.shape[0]] + [x, y]) / [width, H])
        v, n, uv, col, fx, f = map(np.vstack, (V_, N_, U_, C_, X_, F_))
        g, gn = _gl(v), _gl(norm(n))
        n4 = np.zeros((len(v), 4)); n4[:, :3] = gn
        c4 = np.ones((len(v), 4)); c4[:, :3] = np.clip(col, 0, 1)
        attrs = {
            "POSITION": acc(g, 5126, np.float32, "VEC3", minmax=True),
            "NORMAL": acc(np.round(n4 * 127), 5120, np.int8, "VEC3", normalized=True, stride=4),
            "TEXCOORD_0": acc(np.round(uv * 65535), 5123, np.uint16, "VEC2", normalized=True),
            "COLOR_0": acc(np.round(c4 * 255), 5121, np.uint8, "VEC4", normalized=True),
            "_FX": acc(np.round(np.clip(fx, 0, 1) * 255), 5121, np.uint8, "VEC4", normalized=True),
        }
        big = len(v) > 65535
        ind = acc(f.reshape(-1), 5125 if big else 5123, np.uint32 if big else np.uint16, "SCALAR", 34963)
        meshes.append({"name": P.name, "primitives": [{"attributes": attrs, "indices": ind, "material": 0}]})
        nodes.append({"name": P.name, "mesh": len(meshes) - 1})
        m = {k: val for k, val in P.meta.items() if k != "ao_reach"}
        m["box"] = [g.min(0).round(3).tolist(), g.max(0).round(3).tolist()]
        if P.marks:
            m["at"] = {k: _gl(p)[0].round(3).tolist() for k, p in P.marks.items()}
        meta[P.name] = m
        print(f"  {P.name}: {len(f)} triangles")
    while len(blob) % 4:
        blob.append(0)
    J = {"asset": {"version": "2.0", "generator": "tools/models/props.py"}, "scene": 0,
         "scenes": [{"nodes": list(range(len(nodes))), "extras": {"td": json.dumps(meta)}}],
         "nodes": nodes, "meshes": meshes, "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": len(blob)}],
         "images": [image], "textures": [{"extensions": {"EXT_texture_webp": {"source": 0}}}],
         "materials": [{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0}, "alphaMode": "MASK", "doubleSided": True}],
         "extensionsUsed": ["EXT_texture_webp", "KHR_mesh_quantization"], "extensionsRequired": ["EXT_texture_webp", "KHR_mesh_quantization"]}
    js = json.dumps(J, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(blob)))
        fh.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        fh.write(struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))
    print(f"built {os.path.basename(path)}: {len(props)} props, atlas {width}x{H}, {os.path.getsize(path) / 1024:.0f} KB")
