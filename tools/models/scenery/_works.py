"""Helpers for the `works` pack: a prop that bakes itself with per texel
occlusion and per vertex snow, sway and glow, cheap solids, and the painted
stone, timber, earth and fire shared by the castle, lairs and fortifications.

Local frames follow kit.scenery.facing: x to the viewer's right, y up and z
out of the wall.
"""
import math, sys
from contextlib import contextmanager
import numpy as np
from kit.geo import V, Mesh, norm, lerp, sstep, rotm, between, frame, spline, ramp, join, triangulate, vnormals, weld_ids
from kit.paint import rgb, noise, fbm, Texel
from kit.props import Prop, Tile
from kit.scenery import (TAU, UP, ramp3, hsh, n2, col, over, painted, Faces, facing, polar, outward, area2, prism, rect,
                         cbox, revolve, panel, flatpoly, Batch, face_coords, tint, crack, Courses, round_s, box_s,
                         woodgrain, wood_painter, timber, pole, arch_pts, arch_geom, voussoirs, banner, CLOTH, TRIM,
                         sd_box, sd_poly, jitter, glow_spots, wallbox, voro, wall_frame, wedge, logbark, ROPE)

FRONT, BACK = facing((0, 1, 0)), facing((0, -1, 0))

# ---------------------------------------------------------------- palette
KEEP = dict(base="#ac9880", warm="#baa284", cool="#9e9088", dark="#54464a", light="#e6d2b4", mortar="#6a5a52")
FORT = dict(base="#a08c76", warm="#ae967a", cool="#92867e", dark="#4e4244", light="#dac4a6", mortar="#62544c")
SLATE = dict(base="#76706e", warm="#847a72", cool="#6c6c74", dark="#322e36", light="#b4aa9c", mortar="#3c363c")
RIDGE = dict(base="#8c7a68", warm="#9a846c", cool="#7e726c", dark="#40342e", light="#c6b098", mortar="#4a3e38")
ROOF = ("#0c1a58", "#18328e", "#264cb8", "#3e6cd6", "#6e98ec")
OAK = ("#3a1e0c", "#6a3c18", "#965e2c", "#bc8446", "#dcaa68")
DARKOAK = ("#22140c", "#3e2616", "#5c3a22", "#7a5232", "#98704a")
EARTH = ("#6a4424", "#8a5c32", "#a67442", "#bc8a52", "#cca068")
ROAD = ("#7c5a34", "#9a7242", "#b48c56", "#c49e66", "#d0ac76")
# the shader lifts glowing colour, so these run darker than they show
FIRE = ("#3a0802", "#6e1604", "#a83206", "#cc5a0a", "#e08a18", "#eeb040")
BONE = ("#5c4a38", "#806c52", "#9c886a", "#b4a084", "#c6b69a")
MOSS = ("#222a0c", "#364014", "#4a561a", "#606a22", "#787c2c")
GILT = ("#6e420e", "#a8701a", "#d8a02c", "#f2c850", "#fff0a0")
IRON = ("#1c1c24", "#30323c", "#4a4e5a", "#6e7482", "#989eaa")
VOID = "#120c0c"


# ================================================================ the prop
class Work(Prop):
    """A Prop baked here, so that occlusion is worked out per texel (coarse
    meshes stay clean) and snow, sway and glow can differ from part to part.
    `done()` hands the result to the packer as one card."""

    def __init__(self, name, tex=256, reach=0.35, ao=1.0, snow=1.0, ground=0.0, grad=(0.88, 1.06), cull=False,
                 cell=None, rays=20, budget=None, planar=None, ss=2, **meta):
        super().__init__(name, unit=2.0, tex=tex, snow=snow, **meta)
        self.size = _SIZE[0] or (tex, tex)
        if _ONLY:
            # a trial build packs into 1024 texels, less the packer's padding
            self.size = (min(self.size[0], 1012), self.size[1])
        self.reach, self.aok, self.ground, self.grad = reach, ao, ground, grad
        self.cull, self.cell, self.rays, self.budget = cull, cell, rays, budget
        self.planar, self.ss = planar, ss
        self.cur = {}
        self.batches, self.groups = {}, {}
        self.post = []
        self.blockers = []     # extra occluders that are never drawn
        self.solids = []       # fn(P) -> bool, volumes whose insides are hidden
        self.rng = np.random.default_rng(sum(map(ord, name)))
        self.baked = None

    # ---- collecting
    def add(self, mesh, bone="root", material="#808080", sym=False, texel=1.0, soft=None, ao=1.0, **kw):
        if isinstance(mesh, (list, tuple)):
            mesh = join(list(mesh))
        if mesh is None or not len(mesh.f):
            return mesh
        super().add(mesh, bone, material, False, texel, soft, ao)
        p = self.parts[-1]
        o = dict(snow=self.snow, sway=0.0, glow=None, cast=True, keep=False, leaf=0.0, tag="")
        o.update(self.cur); o.update(kw)
        if "texel" in self.cur and texel == 1.0:
            p.texel = self.cur["texel"]
        if "ao" in self.cur and ao == 1.0:
            p.ao = self.cur["ao"]
        p.o = o
        return mesh

    @contextmanager
    def fx(self, **kw):
        old = self.cur
        self.cur = {**old, **kw}
        try:
            yield self
        finally:
            self.cur = old

    def put(self, mesh, paint, post=None, texel=1.0, ao=1.0, glow=0.0, metal=0.0, **kw):
        """Add a mesh painted by fn(t) or a flat colour."""
        fn = paint if callable(paint) else (lambda t, c=rgb(paint): np.broadcast_to(c, t.p.shape).copy())
        ps = self.post if post is None else post
        g = glow if not callable(glow) else 0.0

        def f(t):
            c = fn(t)
            for q in ps:
                c = q(t, c)
            return c
        return self.add(mesh, "root", painted(f, 0.08, metal, g), texel=texel, ao=ao, glow=glow if callable(glow) else None, **kw)

    def kind(self, name, painter, texel=1.0, ao=1.0, glow=0.0, metal=0.0, post=True, **kw):
        b = Batch(painter, metal=metal, glow=glow if not callable(glow) else 0.0, texel=texel, ao=ao, seed=len(self.batches) + 7)
        b.opts = dict(kw, glow=glow if callable(glow) else None)
        b.usepost = post
        self.batches[name] = b
        return b

    def __getitem__(self, name):
        return self.batches[name]

    def group(self, name, mesh, paint=None, **kw):
        """Collect meshes that share one painter."""
        g = self.groups.get(name)
        if g is None:
            g = self.groups[name] = [[], paint, {**self.cur, **kw}]
        g[0].append(mesh)
        return mesh

    def flush(self):
        for name, (ms, paint, kw) in self.groups.items():
            if ms:
                kw = dict(kw)
                tx, a = kw.pop("texel", 1.0), kw.pop("ao", 1.0)
                self.put(join(ms), paint, texel=tx, ao=a, **kw)
        self.groups = {}
        for b in self.batches.values():
            if b.ms:
                if b.usepost:
                    b.post = b.post + list(self.post)
                self.add(join(b.ms), "root", painted(b.paint, **b.fin), texel=b.texel, ao=b.ao, **b.opts)
                b.ms = []

    # ---- finishing
    def bake(self):
        self.flush()
        self.baked = bake_work(self)
        self.parts, self.sculpts = [], []
        return self.baked

    def done(self):
        B = self.bake()
        n = len(B["f"]) + sum(len(c["mesh"].f) for c in self.cards)
        if self.budget and n > self.budget:
            raise ValueError(f"{self.name} has {n} triangles, over its budget of {self.budget}")
        if not _HOLD:
            attach(self, B, Tile(B["img"]), (0, 0, 1, 1))
        return self


# ---------------------------------------------------------------- shared sheets
_HOLD = []
_READY = {}
_SIZE = [None]
_ONLY = any(a == "--only" or a.startswith("--only=") for a in sys.argv)


def shelve(builders, sheets, gap=4):
    """Wrap builders so that a full build lays several props on shared
    sheets. The packer's shelf layout would otherwise leave the space beside
    the largest texture half empty. sheets: [((w, h), [(name, x, y, w, h)])]."""
    where = {it[0]: i for i, (_, items) in enumerate(sheets) for it in items}
    size = {}
    for (w, h), items in sheets:
        for nm, x, y, a, b in items:
            assert x + a <= w and y + b <= h, nm
            size[nm] = (a, b)
            for o, x2, y2, a2, b2 in items:
                assert o == nm or x + a + gap <= x2 or x2 + a2 + gap <= x or y + b + gap <= y2 or y2 + b2 + gap <= y, (nm, o)

    def one(nm):
        _SIZE[0] = size.get(nm)
        try:
            return builders[nm]()
        finally:
            _SIZE[0] = None

    def get(nm):
        if nm not in where or _ONLY:
            return one(nm)
        if nm not in _READY:
            (w, h), items = sheets[where[nm]]
            img = np.zeros((h, w, 4), np.float32); img[..., 3] = 1
            done = []
            for o, x, y, a, b in items:
                _HOLD.append(o)
                try:
                    W = one(o)
                finally:
                    _HOLD.pop()
                g = gap // 2
                im = np.pad(W.baked["img"], ((g, g), (g, g), (0, 0)), mode="edge")
                x0, y0, x1, y1 = max(x - g, 0), max(y - g, 0), min(x + a + g, w), min(y + b + g, h)
                img[y0:y1, x0:x1] = im[y0 - (y - g):y1 - (y - g), x0 - (x - g):x1 - (x - g)]
                done.append((o, W, (x / w, 1 - (y + b) / h, a / w, b / h)))
            T = Tile(img)
            for o, W, r in done:
                attach(W, W.baked, T, r)
                W.baked = None
                _READY[o] = W
        return _READY.pop(nm)
    return {nm: (lambda nm=nm: get(nm)) for nm in builders}


def attach(W, B, tile_, r):
    x0, y0, sx, sy = r
    uv = B["uv"] * [sx, sy] + [x0, y0]
    m = Mesh(B["v"], B["f"], B["n"], uv)
    fx = B["fx"]
    W.card(m, tile_, sway=fx[:, 0], glow=fx[:, 1], leaf=fx[:, 2], snow=fx[:, 3])


# ---------------------------------------------------------------- baking
def _clean(m):
    m = m.copy(); m.normals()
    ids = weld_ids(m.v, 1e-5)[m.f]
    ok = (ids[:, 0] != ids[:, 1]) & (ids[:, 1] != ids[:, 2]) & (ids[:, 0] != ids[:, 2])
    t = m.v[m.f]
    ok &= np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) > 1e-10
    _, first = np.unique(np.sort(ids, 1), axis=0, return_index=True)
    keep = np.zeros(len(ok), bool); keep[first] = True
    m.f = m.f[ok & keep]
    return m


def _gather(parts):
    off, vs, ns, fs, us, own = 0, [], [], [], [], []
    for i, p in enumerate(parts):
        m = p.mesh
        vs.append(m.v); ns.append(m.n); fs.append(m.f + off); us.append(m.uv); own += [i] * len(m.f); off += len(m.v)
    return np.vstack(vs), np.vstack(ns), np.vstack(fs), np.vstack(us), np.array(own)


def _tree(v, f, extra=()):
    from mathutils.bvhtree import BVHTree
    vs, fs, off = [v], [f], len(v)
    for m in extra:
        vs.append(m.v); fs.append(m.f + off); off += len(m.v)
    return BVHTree.FromPolygons(np.vstack(vs).tolist(), np.vstack(fs).tolist())


def _sphere(k):
    i = np.arange(k) + 0.5
    z = 1 - 2 * i / k; r = np.sqrt(1 - z * z); a = i * 2.39996
    return np.stack([r * np.cos(a), r * np.sin(a), z], 1)


def _hidden(W, v, f, own, parts):
    """Triangles that no outside view can reach."""
    from mathutils import Vector
    tree = _tree(v, f, W.blockers)
    D = _sphere(64)
    D = D[D[:, 2] > -0.25] if W.ground is not None else D
    Dv = [Vector(d) for d in D]
    T = v[f]
    fn = norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]))
    C = T.mean(1)
    S = np.concatenate([C[:, None], C[:, None] + (T - C[:, None]) * 0.8,
                        C[:, None] + ((T + np.roll(T, 1, 1)) / 2 - C[:, None]) * 0.85], 1)
    inside = np.zeros(S.shape[:2], bool)
    for s in W.solids:
        inside |= s(S.reshape(-1, 3)).reshape(S.shape[:2])
    keep = np.array([bool(p.o["keep"]) for p in parts])[own]
    out = inside.all(1) & ~keep
    if W.cull:
        for i in np.nonzero(~out & ~keep)[0]:
            seen = False
            order = np.argsort(-(D @ fn[i]))
            order = order[(D @ fn[i])[order] > 0.05]
            for j in (0, 1, 2, 3, 4, 5, 6):
                if inside[i, j]:
                    continue
                o = Vector(S[i, j] + fn[i] * 0.004)
                for k in order:
                    if tree.ray_cast(o, Dv[k], 20.0)[0] is None:
                        seen = True; break
                if seen:
                    break
            out[i] = not seen
    return out


def _charts(v, f, lim=50.0, longest=None):
    """Split a mesh into nearly flat charts, each projected on its own
    plane. Returns coordinates per corner in model units and a chart id."""
    ids = weld_ids(v, 1e-5)[f]
    T = v[f]
    cr = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    area = np.linalg.norm(cr, axis=1)
    N = cr / np.maximum(area, 1e-12)[:, None]
    C = T.mean(1)
    E = {}
    for i, (a, b, c) in enumerate(ids.tolist()):
        for p, q in ((a, b), (b, c), (c, a)):
            E.setdefault((p, q) if p < q else (q, p), []).append(i)
    nb = [[] for _ in range(len(f))]
    for L in E.values():
        if len(L) == 2:
            nb[L[0]].append(L[1]); nb[L[1]].append(L[0])
    cid = np.full(len(f), -1)
    uv = np.zeros((len(f), 3, 2))
    cl = math.cos(math.radians(lim))
    k = 0
    for s in np.argsort(-area, kind="stable").tolist():
        if cid[s] >= 0:
            continue
        n0 = N[s]
        ax, ay = _basis(n0)
        grp = [s]; cid[s] = k; stack = [s]
        seen = None
        while stack:
            i = stack.pop()
            for j in nb[i]:
                if cid[j] >= 0 or N[j] @ n0 <= cl:
                    continue
                if longest and np.linalg.norm(C[j] - C[s]) > longest:
                    continue
                if N[j] @ N[i] < 0.999 or seen is not None:
                    # keep folded surfaces from landing on themselves
                    if seen is None:
                        seen = _Cover(ax, ay, [T[g] for g in grp])
                    if not seen.add(T[j]):
                        continue
                cid[j] = k; grp.append(j); stack.append(j)
        g = np.array(grp)
        n = cr[g].sum(0); n /= max(np.linalg.norm(n), 1e-12)
        ax, ay = _basis(n)
        uv[g] = _fit(np.stack([T[g] @ ax, T[g] @ ay], -1))
        k += 1
    return uv, cid


def _basis(n):
    ax = np.cross(n, [0, 0, 1.0]) if abs(n[2]) < 0.95 else np.cross(n, [0, 1.0, 0])
    ax = ax / np.linalg.norm(ax)
    return ax, np.cross(n, ax)


class _Cover:
    """Rough record of the ground a chart covers, to refuse overlaps."""
    Q = 40.0

    def __init__(self, ax, ay, tris):
        self.M = np.stack([ax, ay], 1) * self.Q
        self.cells = set()
        for t in tris:
            self.cells |= self._cells(t)

    def _cells(self, t):
        a, b, c = (t @ self.M).tolist()
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-9:
            return set()
        x0, x1 = math.ceil(min(a[0], b[0], c[0])), math.floor(max(a[0], b[0], c[0]))
        y0, y1 = math.ceil(min(a[1], b[1], c[1])), math.floor(max(a[1], b[1], c[1]))
        if x1 < x0 or y1 < y0:
            return set()
        ys, xs = np.mgrid[y0:y1 + 1, x0:x1 + 1]
        w0 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / d
        w1 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / d
        m = (w0 > 0.02) & (w1 > 0.02) & (1 - w0 - w1 > 0.02)
        return set(zip(xs[m].tolist(), ys[m].tolist()))

    def add(self, t):
        c = self._cells(t)
        if len(c & self.cells) > 1:
            return False
        self.cells |= c
        return True


def _fit(P):
    """Turn a chart into its smallest bounding box, long side along x."""
    Q = P.reshape(-1, 2)
    e = (np.roll(P, -1, 1) - P).reshape(-1, 2)
    o = np.argsort(-np.hypot(e[:, 0], e[:, 1]), kind="stable")[:10]
    best = None
    for a in [0.0] + (np.arctan2(e[o, 1], e[o, 0]) % (math.pi / 2)).tolist():
        c, s = math.cos(a), math.sin(a)
        r = Q @ np.array([[c, -s], [s, c]])
        lo = r.min(0); ext = r.max(0) - lo
        A = ext[0] * ext[1]
        if best is None or A < best[0] * 0.98:
            best = (A, r - lo, ext)
    _, r, ext = best
    if ext[1] > ext[0]:
        r = r[:, ::-1]
    return r.reshape(P.shape)


def _skyline(sizes, W, H):
    """Bottom left packing of (w, h) boxes. Positions, or None if they do not fit."""
    sky = [(0, 0, W)]
    pos = []
    for w, h in sizes:
        best = None
        for i in range(len(sky)):
            x = sky[i][0]
            if x + w > W:
                break
            y, rem, j = 0, w, i
            while rem > 0 and y + h <= H:
                y = max(y, sky[j][1]); rem -= sky[j][2]; j += 1
            if y + h <= H and (best is None or y < best[0]):
                best = (y, x, i)
        if best is None:
            return None
        y, x, i = best
        pos.append((x, y))
        new = sky[:i] + [(x, y + h, w)]
        rem, j = w, i
        while rem > 0:
            sx, sy, sw = sky[j]; j += 1
            if sw > rem:
                new.append((sx + rem, sy, sw - rem)); break
            rem -= sw
        new += sky[j:]
        sky = [new[0]]
        for q in new[1:]:
            if q[1] == sky[-1][1]:
                sky[-1] = (sky[-1][0], q[1], sky[-1][2] + q[2])
            else:
                sky.append(q)
    return pos


def _pack(ext, W, H, gap):
    """Largest scale at which boxes of `ext` fit W x H texels."""
    order = np.lexsort((-ext[:, 0], -ext[:, 1]))
    E = ext[order]

    def attempt(s):
        return _skyline((np.maximum(np.ceil(E * s), 1).astype(int) + gap).tolist(), W - gap, H - gap)
    hi = math.sqrt(W * H / max((ext[:, 0] * ext[:, 1]).sum(), 1e-9)); lo = hi * 0.6
    best = attempt(lo)
    while best is None:
        hi, lo = lo, lo * 0.7
        best = attempt(lo)
    for _ in range(8):
        mid = (lo + hi) / 2
        r = attempt(mid)
        if r is None:
            hi = mid
        else:
            lo, best = mid, r
    off = np.zeros((len(ext), 2)); off[order] = best
    return lo, off + gap


def _unwrap(parts, W, H, gap=3):
    """Texture coordinates in 0..1 for every corner, over a W x H image."""
    best = None
    span = math.sqrt(sum(0.5 * np.linalg.norm(np.cross(p.mesh.v[p.mesh.f[:, 1]] - p.mesh.v[p.mesh.f[:, 0]],
                                                       p.mesh.v[p.mesh.f[:, 2]] - p.mesh.v[p.mesh.f[:, 0]]), axis=1).sum() for p in parts))
    for lim, longest in ((45.0, None), (58.0, None), (58.0, span * 0.3)):
        U, C, k = [], [], 0
        for p in parts:
            uv, c = _charts(p.mesh.v, p.mesh.f, lim, longest)
            U.append(uv * p.texel); C.append(c + k); k += c.max() + 1
        U, C = np.vstack(U), np.concatenate(C)
        ext = np.zeros((k, 2)); np.maximum.at(ext, C, U.max(1))
        s, off = _pack(ext, W, H, gap)
        if best is None or s > best[0] * 1.03:
            best = (s, (U * s + off[C][:, None]) / [W, H])
    return best[1]


def _raster(uv, W, H):
    """kit.bake.raster for images of any shape."""
    from kit import bake
    N = max(W, H)
    T, B = bake.raster(uv * [W / N, H / N], N)
    return T[:H, :W], B[:H, :W]


def _blur(img, mask, r):
    """Masked box blur, twice."""
    a = img * mask; w = mask.astype(float)
    for _ in range(2):
        for ax in (0, 1):
            def box(x):
                c = np.cumsum(np.pad(x, [(r + 1, r) if i == ax else (0, 0) for i in range(2)]), axis=ax)
                n = x.shape[ax]
                return np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=ax) - np.take(c, np.arange(n), axis=ax)
            a, w = box(a), box(w)
    return a / np.maximum(w, 1e-9)


def _occlusion(W, tree, P, N, FN):
    """Openness of each texel, sampled on a coarse lattice in space."""
    from mathutils import Vector
    cell = W.cell or W.reach / 7
    # lattice per facing so that the two sides of a wall stay apart
    ax = np.abs(FN).argmax(1)
    side = ax * 2 + (FN[np.arange(len(FN)), ax] > 0)
    q = np.floor(P / cell).astype(np.int64)
    key = ((q[:, 0] + 2048) * 4096 + (q[:, 1] + 2048)) * 4096 + (q[:, 2] + 2048)
    key = key * 8 + side
    _, inv = np.unique(key, return_inverse=True)
    inv = inv.reshape(-1)
    K = inv.max() + 1
    cnt = np.bincount(inv, minlength=K).astype(float)
    avg = lambda A: np.stack([np.bincount(inv, A[:, i], K) for i in range(3)], 1) / cnt[:, None]
    cp, cn, cf = avg(P), norm(avg(N)), norm(avg(FN))
    # start from a real texel near the middle of each cell
    d = ((P - cp[inv]) ** 2).sum(1)
    o = np.lexsort((d, inv))
    first = o[np.concatenate([[0], np.nonzero(np.diff(inv[o]))[0] + 1])]
    cp = P[first]
    rays = W.rays
    k = np.arange(rays) + 0.5
    r = np.sqrt(k / rays); a = k * 2.39996
    H = np.stack([r * np.cos(a), r * np.sin(a), np.sqrt(1 - r * r)], 1)
    t = norm(np.cross(cn, np.where(np.abs(cn[:, 2:3]) < 0.9, [[0.3, 0.5, 0.8]], [[1.0, 0, 0]])))
    b = np.cross(cn, t)
    D = H[None, :, 0:1] * t[:, None] + H[None, :, 1:2] * b[:, None] + H[None, :, 2:3] * cn[:, None]
    # keep rays above the true surface
    dn = (D * cf[:, None]).sum(2, keepdims=True)
    D = norm(D - cf[:, None] * np.minimum(dn - 0.05, 0) * 1.5)
    O = cp + cf * (W.reach * 0.015 + 0.002)
    reach = W.reach
    occ = np.zeros(K)
    cast = tree.ray_cast
    Dl, Ol = D.tolist(), O.tolist()
    for i in range(K):
        o_ = Vector(Ol[i]); s = 0.0
        for dd in Dl[i]:
            h = cast(o_, dd, reach)
            if h[0] is not None:
                s += 1 - (h[3] / reach) ** 1.5
        occ[i] = s / rays
    return (1 - occ)[inv]


def bake_work(W):
    from kit import bake
    bake.clear()
    parts = []
    for p in W.parts:
        p.mesh = _clean(p.mesh)
        if len(p.mesh.f):
            parts.append(p)
    v, n, f, luv, own = _gather(parts)
    if W.cull or W.solids:
        hid = _hidden(W, v, f, own, parts)
        o = 0
        for p in parts:
            k = len(p.mesh.f); p.mesh.f = p.mesh.f[~hid[o:o + k]]; o += k
        parts = [p for p in parts if len(p.mesh.f)]
        v, n, f, luv, own = _gather(parts)
    TW, TH = W.size[0] * W.ss, W.size[1] * W.ss
    if W.planar is not None:
        uv = W.planar(v[f].reshape(-1, 3)).reshape(-1, 3, 2)
    else:
        uv = _unwrap(parts, *W.size)
    cast = np.array([bool(p.o["cast"]) for p in parts])[own]
    extra = list(W.blockers)
    if W.ground is not None:
        g = 30.0
        extra.append(Mesh([(-g, -g, W.ground), (g, -g, W.ground), (g, g, W.ground), (-g, g, W.ground)], [(0, 1, 2), (0, 2, 3)]))
    tree = _tree(v, f[cast], extra)

    if W.planar is not None:
        # the highest surface wins each texel, and parts marked `over` win over the rest
        o = np.lexsort((v[f][:, :, 2].mean(1), np.array([p.o.get("over", 0) for p in parts])[own]))
        T, B = _raster(uv[o], TW, TH)
        T = np.where(T >= 0, o[np.maximum(T, 0)], -1)
    else:
        T, B = _raster(uv, TW, TH)
    ys, xs = np.nonzero(T >= 0)
    ti = T[ys, xs]; bw = np.clip(B[ys, xs], 0, 1).astype(float); bw /= bw.sum(1, keepdims=True)
    tri = f[ti]
    at = lambda A: (A[tri] * bw[..., None]).sum(1)
    P, Nn, L = at(v), norm(at(n)), at(luv)
    tv = v[f]
    FN = norm(np.cross(tv[:, 1] - tv[:, 0], tv[:, 2] - tv[:, 0]))
    # agree with the shading normals
    FN = np.where(((FN * n[f].sum(1)).sum(1) < 0)[:, None], -FN, FN)
    area = 0.5 * np.linalg.norm(np.cross(tv[:, 1] - tv[:, 0], tv[:, 2] - tv[:, 0]), axis=1).sum()
    ppu = math.sqrt(len(ti) / max(area, 1e-6))

    owner = own[ti]
    aok = np.array([p.ao for p in parts])[owner] * W.aok
    A = np.ones(len(ti))
    sel = np.nonzero(aok > 0)[0]
    if len(sel):
        if W.cell is None:
            W.cell = max(W.reach / 8, 2.5 / ppu)
        raw = _occlusion(W, tree, P[sel], Nn[sel], FN[ti[sel]])
        img = np.zeros((TH, TW)); msk = np.zeros((TH, TW), bool)
        img[ys[sel], xs[sel]] = raw; msk[ys[sel], xs[sel]] = True
        img = _blur(img, msk, max(1, int(round(W.cell * ppu * 0.6))))
        A[sel] = 1 - (1 - img[ys[sel], xs[sel]]) * aok[sel]

    C, G = np.zeros((len(ti), 3)), np.zeros(len(ti))
    order = np.argsort(owner, kind="stable")
    cuts = np.searchsorted(owner[order], np.arange(len(parts) + 1))
    for i, p in enumerate(parts):
        s = order[cuts[i]:cuts[i + 1]]
        if not len(s):
            continue
        t = Texel(P[s], Nn[s], L[s]); t.ao = A[s]
        m = p.mats[0]
        C[s] = m(t, W.unit)
        G[s] = np.clip(p.o["glow"](t), 0, 1) if p.o["glow"] is not None else m.glow

    z0 = max(v[:, 2].min(), 0.0) if W.ground is not None else v[:, 2].min()
    z1 = v[:, 2].max()
    hgt = np.clip((P[:, 2] - z0) / max(z1 - z0, 1e-6), 0, 1)
    sh = np.clip(A, 0, 1) ** 1.2
    lit = C * lerp(np.array([0.46, 0.41, 0.54]), np.ones(3), sh[:, None])
    lit *= (lerp(W.grad[0], W.grad[1], hgt) + 0.06 * Nn[:, 2])[:, None]
    C = np.clip(lerp(lit, C, G[:, None]), 0, 1)
    img = np.zeros((TH, TW, 3)); img[ys, xs] = C
    mask = T >= 0
    if W.ss > 1:
        k, (MW, MH) = W.ss, W.size
        cnt = mask.reshape(MH, k, MW, k).sum((1, 3))
        img = img.reshape(MH, k, MW, k, 3).sum((1, 3)) / np.maximum(cnt, 1)[..., None]
        mask = cnt > 0
    img = bake.dilate(img, mask, 10)

    # per vertex glow
    gv, gc = np.zeros(len(v)), np.zeros(len(v))
    for j in range(3):
        np.add.at(gv, tri[:, j], G * bw[:, j]); np.add.at(gc, tri[:, j], bw[:, j])
    gv /= np.maximum(gc, 1e-9)
    fx = np.zeros((len(v), 4)); fx[:, 1] = gv
    o = 0
    for p in parts:
        k = len(p.mesh.v); sl = slice(o, o + k)
        if p.o["glow"] is None:
            fx[sl, 1] = p.mats[0].glow
        for ch, nm in ((0, "sway"), (2, "leaf"), (3, "snow")):
            val = p.o[nm]
            fx[sl, ch] = val(v[sl]) if callable(val) else val
        o += k

    key = np.concatenate([f.reshape(-1, 1), np.round(uv.reshape(-1, 2) * 8192)], 1).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    src = f.reshape(-1)[first]
    im = np.dstack([img[::-1], np.ones(img.shape[:2])]).astype(np.float32)
    return dict(v=v[src], n=n[src], uv=uv.reshape(-1, 2)[first], f=inv.reshape(-1, 3), fx=fx[src], img=im)


# ================================================================ solids
class Geo(Faces):
    """Faces that can be told which way to look."""

    def face(self, P, out=None, N=None, U=None):
        P = np.asarray(P, float)
        c = P.mean(0)
        fn = np.cross(P - c, np.roll(P, -1, 0) - c).sum(0)
        if np.linalg.norm(fn) < 1e-12:
            return self
        fn = norm(fn)
        k = len(P)
        if N is not None:
            N = np.broadcast_to(np.asarray(N, float), P.shape)
            if out is None:
                out = N.sum(0)
        if U is not None:
            U = np.broadcast_to(np.asarray(U, float), (k, 2))
        if out is not None and fn @ np.asarray(out, float) < 0:
            P, fn = P[::-1], -fn
            N = None if N is None else N[::-1]
            U = None if U is None else U[::-1]
        return self.poly(P, fn if N is None else N, U)


def quad(a, b, c, d, out=None, U=None):
    return Geo().face([a, b, c, d], out, None, U).mesh()


def loft(R, wrap=True, smooth=False, cap0=False, cap1=False, uv=None, flip=False, hard=None, skip=None, centre=None):
    """Skin through rings R[rows, cols, 3]. Columns run counter-clockwise
    seen from the last row. smooth gives shared normals; `hard` is an angle
    for Mesh.sharp. skip(i, j) leaves a quad out."""
    R = np.asarray(R, float)
    nr, nc, _ = R.shape
    if uv is None:
        u, w = np.meshgrid(np.linspace(0, 1, nc + (1 if wrap else 0)), np.linspace(0, 1, nr))
        uv = np.dstack([u, w])
        if wrap:
            R = np.concatenate([R, R[:, :1]], 1); nc += 1; wrap = False
    uv = np.asarray(uv, float)
    if wrap:
        R = np.concatenate([R, R[:, :1]], 1); uv = np.concatenate([uv, uv[:, :1]], 1); nc += 1
    idx = np.arange(nr * nc).reshape(nr, nc)
    F = []
    for i in range(nr - 1):
        for j in range(nc - 1):
            if skip and skip(i, j):
                continue
            a, b, c, d = idx[i, j], idx[i, j + 1], idx[i + 1, j + 1], idx[i + 1, j]
            F += [(a, b, c), (a, c, d)]
    F = np.array(F, int).reshape(-1, 3)
    Vf, Uf = R.reshape(-1, 3), uv.reshape(-1, 2)
    if flip:
        F = F[:, ::-1]
    m = Mesh(Vf, F, None, Uf)
    if centre is not None:
        t = Vf[F]
        fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        if ((t.mean(1) - V(centre)) * fn).sum() < 0:
            m.f = m.f[:, ::-1].copy()
    m = m.sharp(hard) if hard else (m if smooth else m.flat())
    m.normals()
    out = [m]
    for cap, i, s in ((cap0, 0, -1), (cap1, nr - 1, 1)):
        if cap:
            ring_ = R[i]
            if np.linalg.norm(ring_[0] - ring_[-1]) < 1e-6:
                ring_ = ring_[:-1]
            c = ring_.mean(0)
            d = (R[min(i + 1, nr - 1)].mean(0) - R[max(i - 1, 0)].mean(0)) * s
            if not np.isscalar(cap) and cap is not True:
                c = V(cap)
            G = Geo()
            for j in range(len(ring_)):
                G.face([c, ring_[j], ring_[(j + 1) % len(ring_)]], d, U=(0.5, float(i > 0)))
            out.append(G.mesh())
    return join(out) if len(out) > 1 else m


def drop_degenerate(m):
    t = m.v[m.f]
    ok = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) > 1e-10
    o = m.copy(); o.normals(); o.f = o.f[ok]
    return o


def turn(profile, seg=12, c=(0, 0, 0), a0=0.0, arc=360.0, hard=40.0, flat=False, **kw):
    """revolve without the degenerate halves of quads at the axis."""
    return drop_degenerate(revolve(profile, seg, a0, arc, c=(c[0], c[1], c[2] if len(c) > 2 else 0), hard=hard, flat=flat, **kw))


def bx(x0, x1, y0, y1, z0, z1, faces="fblrt", bev=0.0, full=False):
    """Axis aligned box. faces as in wallbox: f +y, b -y, l -x, r +x, t, d."""
    x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1))
    if bev <= 0:
        return wallbox(x0, x1, y0, y1, z0, z1, faces, cell=99)
    nm = dict(f="+y", b="-y", l="-x", r="+x", t="+z", d="-z")
    hide = tuple(v for k, v in nm.items() if k not in faces)
    h = V(x1 - x0, y1 - y0, z1 - z0) / 2
    return cbox(h, bev, hide, 0.5, edges=full).at(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))


def blk(b, c, size, bev=0.0, hide=("-z",), tone=0.0, M=None, jit=0.0, full=False, k=None):
    """A block in a batch. By default only its top rim is chamfered."""
    h = V(size) / 2
    m = cbox(h, bev, hide, 0.5, edges=full)
    if jit:
        m = jitter(m, jit, b.rng)
    return b.add(m, M, c, h=h, k=k or (tone, 0))


def boss(b, o, M, w, h, d, tone=0.0, taper=None, jit=0.0, skip=(), z0=0.0, deep=False):
    """A stone standing out of a wall, ten triangles."""
    o_ = rect(w, h, 0, jit, b.rng)
    tp = (min(d, min(w, h) * 0.2) if taper is None else taper)
    m = prism(o_, d, tp, soft=0.6, skip=skip, z0=z0) if deep else prism(o_, d, 0.0, soft=0.6, skip=skip, z0=z0, taper=tp)
    return b.add(m, M, o, k=(tone, 1))


def bar(b, a, c, w, d=None, side=None, caps=(False, False), tone=0.0, fine=False):
    return timber(b, a, c, w, d, 0.012, side, caps, tone, cheap=not fine)


def stick(b, a, c, r0, r1=None, seg=5, caps=(False, False), tone=0.0):
    return pole(b, a, c, r0, r1, seg, caps, tone)


def run_x(prof, xs, zf=None, caps=(False, False), skip=(), y_sign=1):
    """Sweep an open profile [(y, z)...] along x through the stations xs,
    lifted by zf(x). The profile climbs the +y side, crosses the top and
    comes down the -y side. uv = (x, length along the profile)."""
    prof = np.asarray(prof, float)
    xs = np.asarray(xs, float)
    zs = np.zeros_like(xs) if zf is None else np.asarray(zf(xs), float)
    R = np.array([[(x, y * y_sign, z + dz) for y, z in prof] for x, dz in zip(xs, zs)])
    acc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))])
    uv = np.array([[(x, a) for a in acc] for x in xs])
    G = Geo()
    for j in range(len(prof) - 1):
        if j in skip:
            continue
        e = prof[j + 1] - prof[j]
        # outward is to the right of travel in (y, z)
        n2_ = norm(V(e[1], -e[0]))
        out = V(0, n2_[0] * y_sign, n2_[1])
        for i in range(len(xs) - 1):
            sl = (zs[i + 1] - zs[i]) / (xs[i + 1] - xs[i])
            N = norm(out - V(sl * out[2], 0, 0))
            G.face([R[i, j], R[i + 1, j], R[i + 1, j + 1], R[i, j + 1]], N, N, [uv[i, j], uv[i + 1, j], uv[i + 1, j + 1], uv[i, j + 1]])
    for cap, i, s in ((caps[0], 0, -1), (caps[1], -1, 1)):
        if cap:
            p2 = prof.copy()
            T = np.asarray(triangulate(p2 if area2(p2) > 0 else p2[::-1]))
            Q = R[i] if area2(p2) > 0 else R[i][::-1]
            for t in T:
                G.face(Q[t], (s * np.sign(xs[-1] - xs[0]), 0, 0), U=Q[t][:, 1:])
    return G.mesh()


def horn(pts, r0, r1=0.0, seg=5, n=4, flat=1.0, side=None):
    """A tapering curved horn or tusk through points."""
    C = spline(pts, n)
    R = r0 + (r1 - r0) * np.linspace(0, 1, n) ** 0.9
    T = norm(np.gradient(C, axis=0))
    X = frame(T[0], side)[:, 0]
    rings = []
    a = np.arange(seg) * TAU / seg
    for i in range(n):
        X = norm(X - T[i] * (X @ T[i])); Y = np.cross(T[i], X)
        rings.append(C[i] + np.outer(np.cos(a) * R[i] * flat, X) + np.outer(np.sin(a) * R[i], Y))
    return drop_degenerate(loft(rings, True, True))


def tube_(pts, radii, seg=5, n=None, caps=(False, False), smooth=True):
    C = np.asarray(pts, float) if n is None else spline(pts, n)
    R = ramp(radii, len(C))
    T = norm(np.gradient(C, axis=0))
    X = frame(T[0])[:, 0]
    a = np.arange(seg) * TAU / seg
    rings = []
    for i in range(len(C)):
        X = norm(X - T[i] * (X @ T[i])); Y = np.cross(T[i], X)
        rings.append(C[i] + np.outer(np.cos(a) * R[i], X) + np.outer(np.sin(a) * R[i], Y))
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    uv = np.array([[(j / seg, al) for j in range(seg + 1)] for al in along])
    rings = np.array(rings); rings = np.concatenate([rings, rings[:, :1]], 1)
    return drop_degenerate(loft(rings, False, smooth, caps[0], caps[1], uv))


# ---------------------------------------------------------------- frames on walls
class Wall:
    """A frame on a wall: origin o, looking along d."""

    def __init__(self, o, d=(0, 1, 0)):
        self.o = V(o)
        self.M = np.asarray(d, float) if np.shape(d) == (3, 3) else facing(d)
        self.d = self.M[:, 2]

    def at(self, x=0.0, y=0.0, z=0.0):
        return self.o + self.M @ V(x, y, z)

    def put(self, m, x=0.0, y=0.0, z=0.0):
        return m.xf(self.M, self.at(x, y, z))

    def loc(self, t):
        return (t.p - self.o) @ self.M

    def rect(self, x0, x1, y0, y1, z=0.0):
        return self.put(panel((x0, y0, z), (x1 - x0, 0, 0), (0, y1 - y0, 0), uv0=(x0, y0)))

    def poly(self, outline, z=0.0, flip=False):
        return self.put(flatpoly(outline, z, flip))

    def holed(self, x0, x1, y0, y1, w, h, rise=None, n=8, cx=0.0, z=0.0, base=None):
        """A wall with an arched opening standing on y0 (or `base`)."""
        b = y0 if base is None else base
        m = arch_wall_lite(x0, x1, b, y1, w, h, rise, n, cx)
        if b > y0:
            m = m + panel((x0, y0, 0), (cx - w / 2 - x0, 0, 0), (0, b - y0, 0)) + panel((cx + w / 2, y0, 0), (x1 - cx - w / 2, 0, 0), (0, b - y0, 0))
        return self.put(m, 0, 0, z)

    def reveal(self, outline, depth, z=0.0, closed=False, scale=1.0, about=(0, 0)):
        """Inward facing walls running back from an outline."""
        p = np.asarray(outline, float)
        if area2(p) < 0:
            p = p[::-1]
        ab = np.asarray(about, float)
        q = ab + (p - ab) * scale
        G = Geo(); acc = 0.0
        n = len(p)
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            e = p[j] - p[i]; ln = np.linalg.norm(e)
            if ln < 1e-9:
                continue
            N = V(-e[1] / ln, e[0] / ln, 0)
            G.face([(*p[i], z), (*p[j], z), (*q[j], z - depth), (*q[i], z - depth)], N, None,
                   [(acc, 0), (acc + ln, 0), (acc + ln, depth), (acc, depth)])
            acc += ln
        return self.put(G.mesh())


def arch_line(w, h, n=8, rise=None, z0=0.0):
    """Open outline of an arch from the bottom right over to the bottom left."""
    p = arch_pts(w, h, n, rise, z0)
    return np.vstack([p[1:], p[:1]])


def arch_wall_lite(x0, x1, z0, z1, w, h, rise=None, n=8, cx=0.0):
    """Flat wall in local xy facing +z with an arched opening from z0."""
    R, cz, a0 = arch_geom(w, h, rise)
    cz += z0
    spring = cz + R * math.sin(a0)
    G = Geo()
    Z = (0, 0, 1)
    f = lambda pts: G.face([(a, b, 0) for a, b in pts], Z, Z, pts)
    L, Rr = cx - w / 2, cx + w / 2
    A = [(cx + R * math.cos(a0 + (math.pi - 2 * a0) * i / n), cz + R * math.sin(a0 + (math.pi - 2 * a0) * i / n)) for i in range(n + 1)]
    if L - x0 > 1e-6:
        if spring - z0 > 1e-6:
            f([(x0, z0), (L, z0), (L, spring), (x0, spring)])
        f([(x0, spring), (L, spring), (L, z1), (x0, z1)])
    if x1 - Rr > 1e-6:
        if spring - z0 > 1e-6:
            f([(Rr, z0), (x1, z0), (x1, spring), (Rr, spring)])
        f([(Rr, spring), (x1, spring), (x1, z1), (Rr, z1)])
    for (xa, za), (xb, zb) in zip(A, A[1:]):
        f([(xb, zb), (xa, za), (xa, z1), (xb, z1)])
    return G.mesh()


def arch_ring(w, h, th, d, n=8, rise=None, z0=0.0, jamb=True, inner=True, outer=True, bev=0.0):
    """A continuous band around an arched opening in local xy, d deep.
    uv = (along the band, across 0..1 on the face, -1..0 inside)."""
    R, cz, a0 = arch_geom(w, h, rise)
    A = [a0 + (math.pi - 2 * a0) * i / n for i in range(n + 1)]
    I = [(R * math.cos(a), cz + R * math.sin(a)) for a in A]
    O = [((R + th) * math.cos(a), cz + (R + th) * math.sin(a)) for a in A]
    if rise is not None and rise < w / 2 - 1e-6 and jamb:
        # keep the jambs upright
        O[0] = (w / 2 + th, I[0][1]); O[-1] = (-w / 2 - th, I[-1][1])
    if jamb and I[0][1] - z0 > 1e-6:
        I = [(w / 2, z0)] + I + [(-w / 2, z0)]
        O = [(w / 2 + th, z0)] + O + [(-w / 2 - th, z0)]
    I, O = np.array(I), np.array(O)
    acc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff((I + O) / 2, axis=0), axis=1))])
    G = Geo()
    P3 = lambda p, z: (p[0], p[1], z)
    for i in range(len(I) - 1):
        a, b = acc[i], acc[i + 1]
        e = norm(I[i + 1] - I[i]); out = V(e[1], -e[0], 0)
        if bev > 0:
            k = min(bev / th, 0.4)
            Ii, Oi = lerp(I[i], O[i], k), lerp(O[i], I[i], k)
            Ij, Oj = lerp(I[i + 1], O[i + 1], k), lerp(O[i + 1], I[i + 1], k)
            G.face([P3(Ii, d), P3(Oi, d), P3(Oj, d), P3(Ij, d)], (0, 0, 1), None, [(a, k), (a, 1 - k), (b, 1 - k), (b, k)])
            G.face([P3(I[i], d - bev), P3(Ii, d), P3(Ij, d), P3(I[i + 1], d - bev)], -out + (0, 0, 1), None, [(a, 0), (a, k), (b, k), (b, 0)])
            G.face([P3(Oi, d), P3(O[i], d - bev), P3(O[i + 1], d - bev), P3(Oj, d)], out + (0, 0, 1), None, [(a, 1 - k), (a, 1), (b, 1), (b, 1 - k)])
        else:
            G.face([P3(I[i], d), P3(O[i], d), P3(O[i + 1], d), P3(I[i + 1], d)], (0, 0, 1), None, [(a, 0), (a, 1), (b, 1), (b, 0)])
        dd = d - bev
        if inner:
            G.face([P3(I[i], 0), P3(I[i], dd), P3(I[i + 1], dd), P3(I[i + 1], 0)], -out, None, [(a, -0.5), (a, -0.01), (b, -0.01), (b, -0.5)])
        if outer:
            G.face([P3(O[i], 0), P3(O[i], dd), P3(O[i + 1], dd), P3(O[i + 1], 0)], out, None, [(a, 1.5), (a, 1.01), (b, 1.01), (b, 1.5)])
    return G.mesh()


# ================================================================ paint
def mottle(P, f=1.0, seed=0):
    """Broad painterly variation, about -1..1."""
    return (fbm(P, 3.0 * f, 3, seed) - 0.5) * 3.0


def blocks(C, s, z, P, pal=KEEP, var=0.7, gap=0.009, bev=0.028, cracks=0.06, px=0.008, round_=0.2, relief=0.9, wob=0.6):
    """Chunky hand painted masonry that survives coarse textures. px is
    about one texel in model units."""
    ws = (noise(P, 7, 31) - 0.5) * 0.03 * wob
    wz = (noise(P, 7, 32) - 0.5) * 0.022 * wob
    x, y, w, h, r, r2 = C.at(s + ws, z + wz)
    return block_shade(x, y, w, h, r, r2, P, pal, var, gap, bev, cracks, px, round_, relief)


def block_shade(x, y, w, h, r, r2, P, pal=KEEP, var=0.7, gap=0.009, bev=0.028, cracks=0.06, px=0.008, round_=0.2, relief=0.9):
    dark, light, mortar = rgb(pal["dark"]), rgb(pal["light"]), rgb(pal["mortar"])
    rad = np.minimum(w, h) * round_
    qx, qy = np.abs(x) - (w / 2 - gap - rad), np.abs(y) - (h / 2 - gap - rad)
    d = -(np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rad)
    d = d - sstep(0.6, 0.85, noise(P, 12, 33)) * bev * 0.5
    c = tint(pal, r, r2, var)
    g = (fbm(P, 9, 2, 2) - 0.5) * 2.4 + (noise(P, 24, 7) - 0.5) * 0.7
    c = c * (1 + 0.08 * g + 0.10 * relief * (y / (h / 2)))[:, None]
    ex, ey = w / 2 - np.abs(x), h / 2 - np.abs(y)
    vert = sstep(-bev * 0.5, bev * 0.5, ex - ey)
    ny = np.sign(y) * vert
    rim = 1 - sstep(bev * 0.2, bev * (1.0 + 0.5 * noise(P, 16, 5)), d)
    c = over(c, light, rim * relief * (0.12 + 0.45 * np.maximum(ny, 0) + 0.08 * (1 - vert)))
    c = over(c, dark, rim * relief * 0.55 * np.maximum(-ny, 0))
    c = c * (1 - 0.06 * relief * (1 - sstep(0, bev * 2.5, d)))[:, None]
    if cracks:
        c = over(c, dark, crack(x, y, r, w, h, cracks, max(0.004, px * 0.8)) * 0.55)
    m = mortar * (0.85 + 0.3 * noise(P, 14, 8))[:, None]
    return over(m, c, sstep(-px * 0.6, px * 0.6, d))


def courses(h=0.17, w=0.32, seed=1, span=7.0, z0=-0.5, jitter=0.35):
    return Courses(span, h, w, rows=int(8 / h) + 4, seed=seed, z0=z0, jitter=jitter)


def wallpaint(pal=KEEP, h=0.17, w=0.32, seed=1, C=None, top=None, k=1.0, z0=-0.5, **kw):
    """Masonry on boxy walls, paving on the flats."""
    C = C or courses(h, w, seed, z0=z0)
    kw.setdefault("gap", h * 0.055); kw.setdefault("bev", h * 0.18)

    def f(t):
        s, z = box_s(t)
        out = blocks(C, s, z, t.p, pal, **kw)
        fl = np.abs(t.n[:, 2]) > 0.72
        if fl.any():
            sub = sub_t(t, fl)
            out[fl] = top(sub) if top else paving(sub, pal, 1 / (w * 0.9), seed=seed)
            out[fl] *= np.where(sub.n[:, 2:] < 0, 0.6, 1.0)
        return out * k
    return f


def roundpaint(c, R, pal=KEEP, h=0.17, w=0.32, seed=1, k=1.0, z0=-0.5, **kw):
    C = courses(h, w, seed, span=TAU * R, z0=z0)
    kw.setdefault("gap", h * 0.055); kw.setdefault("bev", h * 0.18)

    def f(t):
        out = blocks(C, round_s(t, c, R), t.z, t.p, pal, **kw)
        fl = np.abs(t.n[:, 2]) > 0.72
        if fl.any():
            sub = sub_t(t, fl)
            n = max(6, round(TAU * R / w))
            u = np.arctan2(sub.x - c[0], sub.y - c[1]) / TAU * n
            i = np.floor(u)
            p = tint(pal, hsh(i, 3.3), hsh(i, 8.1)) * (1.03 + 0.08 * mottle(sub.p, 3, 4))[:, None]
            e = (0.5 - np.abs(u - i - 0.5)) * TAU * R / n
            p = over(p, pal["mortar"], 1 - sstep(0.004, 0.014, e))
            out[fl] = p * np.where(sub.n[:, 2:] < 0, 0.6, 1.0)
        return out * k
    return f


def sub_t(t, s):
    o = Texel(t.p[s], t.n[s], t.uv[s])
    if hasattr(t, "ao"):
        o.ao = t.ao[s]
    return o


def ringpaint(pal=KEEP, size=0.2, th=0.15, k=1.06, seed=0, **kw):
    """Stones along an arch_ring."""
    kw.setdefault("gap", 0.01); kw.setdefault("bev", 0.03); kw.setdefault("cracks", 0.05)

    def f(t):
        i = np.floor(t.u / size)
        x = t.u - (i + 0.5) * size
        y = (np.clip(t.v, 0, 1) - 0.5) * th
        r, r2 = hsh(i, seed + 0.5), hsh(i, seed + 7.5)
        c = block_shade(x, y, np.full_like(x, size), np.full_like(x, th), r, r2, t.p, pal, **kw)
        side = (t.v < 0) | (t.v > 1)
        e = size / 2 - np.abs(x)
        sc = over(tint(pal, r, r2) * 0.92, pal["mortar"], 1 - sstep(0.004, 0.014, e))
        return np.where(side[:, None], sc, c) * k
    return f


def paving(t, pal=KEEP, f=3.5, k=1.0, seed=0, gap=0.05, P=None):
    P = t.p if P is None else P
    off, d1, g, cid = voro(P * [1, 1, 0.1] + [0, 0, 0.5 / f], f, seed + 3, 0.75)
    c = tint(pal, cid, hsh(cid * 100, 1.0), 0.8) * k * (1 + 0.09 * mottle(P, 3, 4))[:, None]
    c = c * (0.86 + 0.14 * sstep(gap, gap + 0.25, g))[:, None]
    c = over(c, pal["light"], (1 - sstep(gap, gap + 0.12, g)) * sstep(0.0, 0.3, off[:, 1] + off[:, 0] * 0.5) * 0.3)
    return over(c, pal["mortar"], 1 - sstep(gap * 0.5, gap * 1.3, g))


def stonepaint(pal=KEEP, var=0.65, edge=0.03, cracks=0.1):
    """Painter for blocks in a batch, tuned for coarse textures."""
    dark, light = rgb(pal["dark"]), rgb(pal["light"])

    def paint(t, L):
        c = tint(pal, L.r, hsh(L.r * 100, 5.0), var) * (1 + L.k[:, 0:1])
        x, y, hx, hy, e = face_coords(L)
        tl = L.k[:, 1] > 0.5
        x = np.where(tl, L.q[:, 0], x); y = np.where(tl, L.q[:, 1], y)
        hx = np.where(tl, L.h[:, 0], hx); hy = np.where(tl, L.h[:, 1], hy)
        e = np.where(tl, np.maximum(np.minimum(hx - np.abs(x), hy - np.abs(y)), 0), e)
        g = (fbm(t.p, 9, 2, 2) - 0.5) * 2.4 + (noise(t.p, 24, 7) - 0.5) * 0.7
        c = c * (1 + 0.10 * g + 0.12 * L.up)[:, None]
        ed = np.minimum(edge, np.minimum(hx, hy) * 0.6)
        rim = 1 - sstep(ed * 0.3, ed * (1.0 + 0.8 * noise(t.p, 16, 5)), e)
        lit = np.clip(0.6 + 0.7 * t.n[:, 2] + 0.45 * L.up, 0, 1.2)
        c = c * (1 - 0.08 * sstep(0.5, 1.0, t.n[:, 2]))[:, None]
        c = over(c, light, rim * 0.45 * lit)
        c = over(c, dark, rim * np.clip(0.6 - lit, 0, 1) * 0.9)
        c = c * (1 - 0.2 * sstep(-0.1, -0.9, t.n[:, 2]))[:, None]
        sunk = tl * sstep(0.3, -1.0, L.q[:, 2] / L.h[:, 2])
        c = over(c, dark, sunk * 0.4)
        if cracks:
            c = over(c, dark, crack(x, y, L.r, 2 * hx, 2 * hy, cracks, 0.008) * 0.55)
        return c
    return paint


def plain(pal, tone=0.5, var=0.1, amt=0.1, f=3.0, up=0.1, seed=4):
    """Plain painted stuff for a batch."""
    def paint(t, L=None):
        v = tone + amt * mottle(t.p, f, seed) + 0.08 * t.n[:, 2]
        if L is not None:
            v = v + (L.r - 0.5) * 2 * var + L.k[:, 0] + up * L.up
        return ramp3(pal, v)
    return paint


def giltpaint(tone=0.0, pal=GILT):
    def paint(t, L=None):
        v = 0.52 + tone + 0.28 * t.n[:, 2] + 0.12 * mottle(t.p, 4, 4)
        if L is not None:
            v = v + 0.15 * L.up + L.k[:, 0]
        return ramp3(pal, v)
    return paint


def ironpaint(tone=0.0, pal=IRON):
    def paint(t, L=None):
        v = 0.45 + tone + 0.25 * t.n[:, 2] + 0.12 * mottle(t.p, 4, 6)
        if L is not None:
            x, y, hx, hy, e = face_coords(L)
            v = v + 0.15 * (1 - sstep(0.004, 0.02, e)) + L.k[:, 0]
        return over(ramp3(pal, v), "#6a3c22", sstep(0.6, 0.8, fbm(t.p, 8, 2, 8)) * 0.35)
    return paint


def woodpaint(pal=OAK, tone=0.5, var=0.12, f=0.6, edge=0.02):
    return wood_painter(pal, tone, var, edge, f=f)


def boards(s, z, P, width=0.12, pal=OAK, tone=0.5, var=0.12, seed=0, length=None, gap=0.01):
    i = np.floor(s / width)
    x = s - (i + 0.5) * width
    r = hsh(i, seed + 0.3)
    endd = np.full_like(s, 9.0)
    if length:
        zz = z + r * length
        j = np.floor(zz / length)
        endd = np.minimum(zz - j * length, (j + 1) * length - zz)
        r = hsh(i, j, seed + 0.7)
    g = woodgrain(x, z, r, 0.55)
    e = width / 2 - np.abs(x)
    v = tone + (r - 0.5) * 2 * var + g * 0.14
    v = v + 0.12 * (1 - sstep(gap, gap + 0.025, e)) * (x < 0) - 0.1 * (1 - sstep(gap, gap + 0.025, e)) * (x > 0)
    return over(ramp3(pal, v), rgb(pal[0]) * 0.6, 1 - sstep(gap * 0.4, gap * 1.3, np.minimum(e, endd)))


def earth(x, y, P, pal=EARTH, tone=0.55, streak=1.0, seed=0):
    """Packed dirt. Streaks run along x."""
    big = mottle(P, 0.8, seed + 1)
    st = n2(x * 1.2, y * 9, 1, seed + 2) - 0.5
    st2 = n2(x * 3, y * 22, 1, seed + 3) - 0.5
    fine = noise(P, 30, seed + 4) - 0.5
    v = tone + big * 0.10 + (st * 0.28 + st2 * 0.16) * streak + fine * 0.12
    c = ramp3(pal, v)
    off, d, g, cid = voro(P * [1, 1, 0.1], 14, seed + 5)
    peb = (cid > 0.86) * (1 - sstep(0.16, 0.24, d))
    c = over(c, ramp3(pal, 0.75 + off[:, 1] * 1.2) * [0.95, 0.97, 1.05], peb * 0.8)
    return c


def scales(a, v, rows, n0, n1, pal=ROOF, seed=0, tone=0.5, R=0.5, H=0.6, scallop=0.28, px=0.01):
    """kit.scenery.shingles with seams wide enough for coarse textures."""
    cnt = lambda row: np.maximum(3, np.round(lerp(n0, n1, np.clip(row / max(rows - 1, 1), 0, 1))))

    def lay(vv):
        fr = vv * rows; row = np.floor(fr); n = cnt(row)
        return row, fr - row, n, a * n + 0.5 * (row % 2)
    row, fv, n, u = lay(v)
    row2, fv2, n2_, u2 = lay(v + scallop / rows)
    fu2 = u2 - np.floor(u2)
    lipd = scallop * np.sqrt(np.maximum(1 - (2 * fu2 - 1) ** 2, 0))
    hang = (row2 > row) & ((1 - fv) < lipd)
    row = np.where(hang, row2, row); n = np.where(hang, n2_, n); u = np.where(hang, u2, u); fv = np.where(hang, fv - 1, fv)
    fu = u - np.floor(u); ci = np.floor(u) % n
    r, r2 = hsh(row, ci, seed + 0.1), hsh(row, ci, seed + 4.1)
    dv = fv + scallop * np.sqrt(np.maximum(1 - (2 * fu - 1) ** 2, 0))
    tw = TAU * R * (1 - v * 0.8) / n
    du = (0.5 - np.abs(fu - 0.5)) * tw
    val = tone + (r - 0.5) * 0.24 + 0.12 * v + 0.16 * (1 - sstep(0.0, 0.7, dv)) - 0.05
    ua = a * cnt(row + 1) + 0.5 * ((row + 1) % 2); fa = ua - np.floor(ua)
    above = (1 - fv) - scallop * np.sqrt(np.maximum(1 - (2 * fa - 1) ** 2, 0))
    val = val - 0.26 * (1 - sstep(0.0, 0.5, above)) + 0.2 * (1 - sstep(0.0, 0.12, dv))
    c = ramp3(pal, val) * (1 + (r2[:, None] - 0.25) * np.array([0.25, 0.1, 0.0]))
    c = over(c, rgb(pal[0]) * 0.55, (1 - sstep(px * 0.3, px * 1.1, du)) * 0.8)
    return over(c, rgb(pal[0]) * 0.6, (1 - sstep(0.0, 0.06, dv)) * 0.5)


def fire(x, y, seed=0, heat=1.0):
    """Painted flames in a mouth: x -1..1 across, y 0..1 up. Returns 0..1."""
    rng = np.random.default_rng(seed)
    w = (n2(x * 3, y * 3, 1, seed) - 0.5) * 0.3 * y
    v = 0.35 * np.clip(1 - np.hypot(x * 0.9, (y - 0.1) * 1.1), 0, 1)
    for i, (cx, hh, ww) in enumerate(((0.0, 0.95, 0.42), (-0.42, 0.68, 0.32), (0.4, 0.75, 0.32), (-0.75, 0.45, 0.25), (0.75, 0.5, 0.25), (0.2, 0.6, 0.25), (-0.2, 0.55, 0.25))):
        hh = hh * rng.uniform(0.9, 1.1); ph = rng.uniform(0, 6)
        u = np.clip(y / hh, 0, 1.2)
        sway = np.sin(u * 5 + ph) * 0.12 * u
        half = ww * np.maximum(1 - u, 0) ** 0.8 * (0.7 + 0.6 * np.sin(np.minimum(u * 2.5, 1) * 1.57))
        d = 1 - np.abs(x + w - cx * (1 - 0.3 * u) - sway) / np.maximum(half, 1e-3)
        v = np.maximum(v, np.where(d > 0, (0.45 + 0.55 * np.sqrt(np.maximum(d, 0))) * (1.05 - 0.6 * u), 0))
    return np.clip(v * heat, 0, 1)


def embers(P, f=14.0, seed=0, heat=0.6):
    off, d, g, cid = voro(P, f, seed)
    v = heat + (cid - 0.5) * 0.5 + 0.35 * (1 - sstep(0.0, 0.25, g)) - 0.25 * sstep(0.1, 0.5, g) + 0.2 * mottle(P, 3, seed)
    return ramp3(FIRE, v)


def dirt(z1=0.4, amt=0.3, color="#4a3c30"):
    def f(t, c):
        k = (1 - sstep(0, z1, t.z + (noise(t.p, 5, 3) - 0.5) * z1 * 0.7)) * amt
        return over(c, rgb(color) * (0.6 + c), k)
    return f


def vary(amt=0.08, f=0.6, seed=11):
    return lambda t, c: c * (1 + amt * mottle(t.p, f, seed))[:, None]


def toward(fn, color=VOID):
    return lambda t, c: over(c, color, fn(t))


# ================================================================ fittings
def spire(W, c, R, H, z, seg=12, rows=None, n0=None, flare=0.4, tiers=3, pal=ROOF, seed=0, tone=0.5, under=0.0, lip=0.04,
          texel=1.0, tip=0.025, step=0.0, snow=0.55, a0=0.0):
    """A flared conical roof of blue tiles. `under` is the radius the
    soffit runs in to."""
    c3 = V(c[0], c[1], 0)
    slant = math.hypot(R, H)
    rows = rows or max(3, round(slant / 0.15))
    n0 = n0 or max(8, round(TAU * R / 0.2))

    def rad(v):
        v = np.asarray(v, float)
        return tip + (R - tip) * ((1 - v) * (1 - flare) + flare * (1 - v) ** 2.4)
    ang = np.radians(a0) + np.linspace(0, TAU, seg + 1)
    D = np.stack([np.sin(ang), np.cos(ang), np.zeros_like(ang)], 1)
    vs = [0, 0.22, 0.55, 1.0] if tiers == 3 else [0, 0.3, 1.0] if tiers == 2 else list(np.linspace(0, 1, tiers + 1) ** 1.3)
    G = Geo()
    for i in range(tiers):
        v0, v1 = vs[i], vs[i + 1]
        r0, r1 = float(rad(v0)) + (step if i else 0), float(rad(v1))
        z0, z1 = z + H * v0, z + H * v1
        A = c3 + D * r0 + V(0, 0, z0); B = c3 + D * r1 + V(0, 0, z1)
        # smooth normals from the curve
        def nn(v):
            e = 0.02
            dr = float(rad(min(v + e, 1)) - rad(max(v - e, 0))) / ((min(v + e, 1) - max(v - e, 0)) * H)
            s = norm(V(1, -dr))
            return D * s[0] + UP * s[1]
        NA, NB = nn(v0), nn(v1)
        for j in range(seg):
            G.face([A[j], A[j + 1], B[j + 1], B[j]], D[j] + D[j + 1], [NA[j], NA[j + 1], NB[j + 1], NB[j]],
                   [(j / seg, v0), ((j + 1) / seg, v0), ((j + 1) / seg, v1), (j / seg, v1)])
        if step and i:
            Cc = c3 + D * (r0 - step) + V(0, 0, z0)
            for j in range(seg):
                G.face([Cc[j], Cc[j + 1], A[j + 1], A[j]], -UP, None, (0, -1))
    if lip:
        A = c3 + D * R * 0.97 + V(0, 0, z - lip); B = c3 + D * R + V(0, 0, z)
        for j in range(seg):
            G.face([A[j], A[j + 1], B[j + 1], B[j]], D[j] + D[j + 1], [D[j], D[j + 1], D[j + 1], D[j]], (0, -2))
    if under is not None and under >= 0:
        A = c3 + D * R * 0.97 + V(0, 0, z - lip); B = c3 + D * under + V(0, 0, z - lip + 0.02)
        for j in range(seg):
            if under > 0:
                G.face([A[j], A[j + 1], B[j + 1], B[j]], -UP, None, (0, -3))
            else:
                G.face([A[j], A[j + 1], B[j]], -UP, None, (0, -3))

    def paint(t):
        cc = scales(t.u, np.clip(t.v, 0, 0.9999), rows, n0, max(4, int(n0 * 0.35)), pal, seed, tone, R, slant)
        cc = cc * (1 + 0.06 * mottle(t.p, 2, 3))[:, None]
        cc = np.where((t.v < -0.5)[:, None], rgb(pal[0]) * 0.8, cc)
        cc = np.where((t.v < -1.5)[:, None], rgb(pal[1]) * 0.85, cc)
        return np.where((t.v < -2.5)[:, None], rgb("#3a2a24"), cc)
    W.put(G.mesh(), paint, post=(), texel=texel, ao=0.7, snow=snow, tag="spire")
    return rad


def finial_(b, p, s=1.0, seg=5, mast=0.0):
    """A cheap golden finial, optionally carrying a flag mast. Returns the top."""
    pr = [(0.06, -0.03), (0.035, 0.05), (0.055, 0.1), (0.0 if not mast else 0.018, 0.16 if mast else 0.3)]
    pr = [(r * s, z * s) for r, z in pr]
    if mast:
        pr += [(0.014 * s, 0.16 * s + mast), (0.0, 0.16 * s + mast + 0.08 * s)]
    b.add(turn(pr, seg, hard=70), None, p)
    return V(p) + UP * pr[-1][1]


def pennant(W, p, d, L=0.45, h=0.2, pal=CLOTH, trim=TRIM, n=4, sway=0.8, ph=0.0, tail=0.0, texel=1.4, droop=0.12):
    """A small flag flying from p along d."""
    p, d = V(p), norm(V(d[0], d[1], 0))
    side = np.cross(UP, d)
    G = Geo()

    def at(u, v):
        hh = h * (1 - u * (0.92 if not tail else 0.25))
        mid = -h / 2 - droop * L * u * u
        return p + d * (u * L) + side * (0.07 * L * math.sin(u * 5.5 + ph) * (0.3 + u)) + UP * (mid + (v - 0.5) * hh)
    for i in range(n):
        u0, u1 = i / n, (i + 1) / n
        if tail and i == n - 1:
            G.face([at(u0, 0), at(u1, 0), at(u1 - tail, 0.5), at(u0, 0.5)], side, None, [(u0, 0), (u1, 0), (u1 - tail, 0.5), (u0, 0.5)])
            G.face([at(u0, 0.5), at(u1 - tail, 0.5), at(u1, 1), at(u0, 1)], side, None, [(u0, 0.5), (u1 - tail, 0.5), (u1, 1), (u0, 1)])
        else:
            G.face([at(u0, 0), at(u1, 0), at(u1, 1), at(u0, 1)], side, None, [(u0, 0), (u1, 0), (u1, 1), (u0, 1)])
    m = G.mesh(); m.n = vnormals(m.v, m.f)

    def paint(t):
        fold = np.cos(t.u * 5.5 + ph)
        c = ramp3(pal, 0.55 + 0.2 * fold + 0.1 * (t.v - 0.5))
        if trim is not None:
            e = np.minimum(t.v, 1 - t.v)
            g = (1 - sstep(0.1, 0.16, e)) if tail else (1 - sstep(0.03, 0.06, np.abs(t.u - 0.22 + np.abs(t.v - 0.5) * 0.3)))
            c = over(c, ramp3(trim, 0.6 + 0.2 * fold), g)
        return c
    W.put(m, paint, post=(), texel=texel, ao=0.3, cast=False, keep=True, snow=0.0,
          sway=lambda v: sway * np.clip(((v - p) @ d) / L, 0, 1) ** 1.2, tag="pennant")


def hanging(W, top, d, w, h, emblem="crest", tail="point", sway=0.25, nu=2, nv=3, texel=1.8, rod=None, reach=0.06, **kw):
    """A heraldic banner from kit.scenery, stirring a little in the wind."""
    top, d = V(top), norm(V(d[0], d[1], 0))
    with W.fx(sway=lambda v: sway * np.clip((top[2] - v[:, 2]) / h, 0, 1) ** 1.5, snow=0.0, keep=True, cast=False, tag="banner"):
        banner(W, None, top, d, w, h, emblem, tail, nu=nu, nv=nv, texel=texel, still=True, **kw)
    if rod is not None:
        X = np.cross(UP, d)
        stick(rod, top - X * w * 0.62 + UP * 0.01, top + X * w * 0.62 + UP * 0.01, 0.022, seg=4, caps=(True, True))
        if reach:
            for s in (-1, 1):
                q = top + X * w * 0.35 * s + UP * 0.01
                stick(rod, q, q - d * reach, 0.016, seg=3)


def window(W, F, w=0.16, h=0.34, fr=0.05, d=0.04, n=4, lit=0.0, st="stone", sill=True, cross=True, key="win"):
    """An arched window on wall frame F (origin at the bottom centre)."""
    out = arch_pts(w, h, n)
    if fr > 0:
        ring_ = arch_ring(w, h, fr, d, n, inner=True, outer=True)
        W.group(key + "f", F.put(ring_), ringpaint(W.pal, 0.14, fr), texel=0.9, tag="winframe")
    if sill:
        boss(W[st], F.at(0, -fr * 0.45, 0), F.M, w + fr * 2.6, fr * 0.9, d * 1.5, tone=0.06, z0=-0.02)

    def paint(t, w=w, h=h):
        x, y = t.u / (w / 2), t.v / h
        c = ramp3(("#120e14", "#1e1a26", "#2e2c40"), 0.2 + 0.6 * y - 0.3 * np.abs(x))
        if lit:
            c = over(c, ramp3(("#6a2a08", "#b85a14", "#e8962c"), 0.9 - 0.6 * y - 0.4 * np.abs(x)), lit)
        if cross:
            bar_ = np.maximum(1 - sstep(0.008, 0.016, np.abs(t.u)), 1 - sstep(0.008, 0.016, np.abs(t.v - h * 0.55)))
            c = over(c, "#1a1414", bar_ * 0.85)
        return c
    W.group(f"{key}{w:.2f}{h:.2f}{lit}{cross}", F.poly(out, 0.012), paint, post=(), texel=1.2, ao=0.5, glow=lit * 0.6, snow=0.0, tag="win")
    return F.at(0, h * 0.5, 0.05)


def brazier(W, p, s=1.0, seg=6, post=0.0, ir="iron"):
    """An iron fire basket whose rim is at p, with glowing coals. The game
    draws the flame at the mark this sets."""
    p = V(p)
    b = W[ir]
    b.add(turn([(0.03 * s, -0.13 * s), (0.1 * s, -0.03 * s), (0.115 * s, 0.0)], seg, hard=60), None, p)
    if post:
        stick(b, p - UP * (0.12 * s + post), p - UP * 0.1 * s, 0.03 * s, 0.025 * s, seg=4)
    coals = turn([(0.105 * s, -0.005), (0.06 * s, 0.04 * s), (0.0, 0.055 * s)], seg, hard=80).at(p)
    W.group("coals", coals, lambda t: embers(t.p, 30, 1, 0.5), post=(), glow=0.85, ao=0, snow=0.0, texel=1.0, cast=False, tag="coals")
    W.mark("torch", p + UP * 0.04 * s)


def torch(W, F, s=1.0, reach=0.14, ir="iron", wd="wood"):
    """A wall torch on frame F. Returns nothing; marks the flame."""
    base = F.at()
    top = F.at(0, 0.1 * s, reach)
    foot = F.at(0, -0.16 * s, reach * 0.55)
    stick(W[ir], base, lerp(foot, top, 0.55), 0.018 * s, seg=3)
    stick(W[wd], foot, top - UP * 0.05 * s, 0.022 * s, 0.032 * s, seg=4)
    brazier(W, top, 0.7 * s, 5, ir=ir)


def kit_up(W, pal=KEEP, wood=OAK, wtone=0.5):
    W.pal = pal
    W.kind("stone", stonepaint(pal), tag="stone")
    W.kind("wood", woodpaint(wood, wtone), tag="wood")
    W.kind("gold", giltpaint(), ao=0.6, texel=0.8, snow=0.3, tag="gold")
    W.kind("iron", ironpaint(), ao=0.7, texel=0.7, tag="iron")
    return W["stone"], W["wood"], W["gold"], W["iron"]


def dark(W, m, c="#1a1418"):
    W.group("dark" + c, m, c, post=(), texel=0.3, ao=0.0, snow=0.0, tag="dark")


def battlements(b, p0, p1, z, n=None, h=0.16, d=0.12, fill=0.58, pitch=0.32, bev=0.0, tone=0.04, inset_=0.0, skip=None):
    """Merlons along a straight run from p0 to p1 (xy), centred on the line."""
    p0, p1 = V(p0[0], p0[1], 0), V(p1[0], p1[1], 0)
    L = np.linalg.norm(p1 - p0); e = (p1 - p0) / L
    n = n or max(1, round(L / pitch))
    s = np.cross(UP, e)
    M = np.stack([e, s, UP], 1)
    w = L / n * fill
    for i in range(n):
        c = p0 + e * (L * (i + 0.5) / n) + UP * (z + h / 2 - 0.005)
        if skip and skip(c):
            continue
        blk(b, c, (w, d, h), bev, tone=tone, M=M)


def solid_box(x0, x1, y0, y1, z0, z1, m=0.02):
    lo, hi = V(x0 + m, y0 + m, z0), V(x1 - m, y1 - m, z1 - m)
    return lambda P: np.all((P > lo) & (P < hi), 1)


def solid_cyl(c, r, z0, z1, m=0.03):
    return lambda P: (np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]) < r - m) & (P[:, 2] > z0) & (P[:, 2] < z1 - m)


# ================================================================ rock and moss
CRAG = ("#302b26", "#4c453c", "#6a6052", "#867a68", "#a09480", "#b6aa94")
GRASS = ("#262e0c", "#3c4814", "#54621c", "#6c7a26", "#869032")


def cells2(x, y, f=1.0, seed=0, jit=0.8, stretch=1.0):
    """Flat cells: (offset x, offset y, distance, gap to the next, id)."""
    from kit.paint import _h, _jit, _val
    qx, qy = np.asarray(x, float) * f, np.asarray(y, float) * f * stretch
    ix, iy = np.floor(qx).astype(np.int64), np.floor(qy).astype(np.int64)
    n = len(qx)
    d1 = np.full(n, 9.0); d2 = d1.copy(); cid = np.zeros(n); ox = np.zeros(n); oy = np.zeros(n)
    k = np.full(n, seed * 11 + 5)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            i, j = ix + a, iy + b
            h = _h(i, j, k)
            J = _jit[h]
            ex = qx - (i + 0.5 + (J[:, 0] - 0.5) * jit); ey = qy - (j + 0.5 + (J[:, 1] - 0.5) * jit)
            d = np.sqrt(ex * ex + ey * ey)
            near = d < d1
            d2 = np.where(near, d1, np.minimum(d2, d))
            cid = np.where(near, _val[h], cid)
            ox = np.where(near, ex, ox); oy = np.where(near, ey, oy)
            d1 = np.where(near, d, d1)
    return ox, oy, d1, d2 - d1, cid


def dim(c, k):
    """Darken toward a cool shade; k in 0..1."""
    k = np.clip(np.asarray(k, float), 0, 1)[..., None]
    return c * (1 - k * np.array([0.96, 1.0, 0.9]))


def turf(t, seed=0, tone=0.5, pal=MOSS, f=1.0):
    """Cushions of moss and short grass."""
    P = t.p * f
    nz = mottle(P, 1.2, seed + 21)
    off, d, g, cid = voro(P, 20, seed + 4)
    o2, d2, g2, c2 = voro(P, 6, seed + 5)
    v = tone + nz * 0.13 + (c2 - 0.5) * 0.16 + o2[:, 2] * 0.2 + (cid - 0.5) * 0.22 + off[:, 2] * 0.35 + (0.5 - d) * 0.3 + 0.12 * t.n[:, 2]
    v = v - 0.12 * (1 - sstep(0.0, 0.15, g2))
    c = ramp3(pal, v)
    return c * (1 + (c2[:, None] - 0.5) * np.array([0.16, 0.04, -0.1]))


def rockval(P, N, tone=0.5, f=1.0, seed=0, strata=0.6, cracks=0.6):
    """Value of weathered rock."""
    P = P * f
    big = mottle(P, 0.9, seed)
    mid = (fbm(P * [1, 1, 0.6], 10, 2, seed + 3) - 0.5) * 3
    fine = noise(P, 32, seed + 8) - 0.5
    off, d1, gap, cid = voro((P + mid[:, None] * 0.02) * [1, 1, strata], 6, seed + 2)
    v = tone + big * 0.08 + mid * 0.08 + fine * 0.1 + (cid - 0.5) * 0.1 + off[:, 2] * 0.12
    return v - 0.25 * cracks * (1 - sstep(0.0, 0.08, gap)) * sstep(-0.2, 0.3, mid + big * 0.5)


def rockpaint(pal=CRAG, tone=0.5, f=1.0, seed=0, strata=0.6, cracks=0.6):
    def paint(t, L=None):
        v = rockval(t.p, t.n, tone, f, seed, strata, cracks) + 0.04 * t.n[:, 2]
        if L is None:
            return ramp3(pal, v)
        v = v + (L.r - 0.5) * 0.14 + L.k[:, 0] + 0.14 * L.up
        return ramp3(pal, v) * (1 + (hsh(L.r * 91, 2.0)[:, None] - 0.5) * np.array([0.08, 0.0, -0.08]))
    return paint


def mossmask(t, amt=0.0, seed=0, f=1.0):
    """Above zero where moss grows. amt shifts the cover."""
    P = t.p * f
    a = mottle(P, 1.3, seed + 21)
    b = (fbm(P * [1, 1, 0.35], 10, 2, seed + 22) - 0.5) * 3
    return t.n[:, 2] * 0.6 + a * 0.3 + b * 0.2 + amt - 0.5


def mossed(c, t, k, seed=0, pal=MOSS, tone=0.5, f=1.0):
    c = dim(c, 0.3 * sstep(-0.12, 0.0, k))
    m = turf(t, seed, tone, pal, f)
    return over(c, dim(m, 0.35 * (1 - sstep(0.0, 0.25, k))), sstep(-0.01, 0.05, k))


def cobbles(x, y, P, f=4.0, seed=0, pal=CRAG, tone=0.5, gap=0.08, stretch=1.0, seam=None, jit=0.85):
    """Rounded stones packed together, painted in a plane whose y is up.
    Returns (colour, cover)."""
    wx = (noise(P, f * 2, seed + 1) - 0.5) * 0.25 / f
    wy = (noise(P, f * 2, seed + 2) - 0.5) * 0.25 / f
    ox, oy, d, g, cid = cells2(x + wx, y + wy, f, seed, jit, stretch)
    # round the corners off
    e = np.minimum(g, (0.78 - d) * 1.6) - gap
    pil = sstep(0, 0.35, e)
    v = tone + (cid - 0.5) * 0.2 + oy * 0.35 + 0.16 * pil - 0.12 + 0.08 * mottle(P, f, seed + 3)
    v = v + 0.14 * (1 - sstep(0.02, 0.14, e)) * sstep(0.0, 0.3, oy) - 0.12 * (1 - sstep(0.02, 0.16, e)) * sstep(0.0, -0.3, oy)
    c = ramp3(pal, v) * (1 + (hsh(cid * 77, 1.0)[:, None] - 0.5) * np.array([0.1, 0.0, -0.1]))
    cov = sstep(-0.02, 0.04, e)
    return over(col(seam if seam is not None else rgb(pal[0]) * 0.9, len(v)), c, cov), cov


class Crags:
    """Faceted stones built from stacked rings. Every facet carries its own
    coordinates, so that painted light can catch its edges."""

    def __init__(self, seed=0):
        self.rng = np.random.default_rng(seed)
        self.G = Geo()
        self.info = []   # per facet: width, height, stone random, tone, moss, z0, z1, kind, edge

    def solid(self, R, tone=0.0, moss=0.0, soft=0.35, top=True, dome=0.0, skip=None, apex=None, edge=1.0, up=UP):
        """R[rows, cols, 3] stacked along `up`. skip(centre, normal) drops quads."""
        R = np.asarray(R, float)
        nr, nc, _ = R.shape
        ctr = R.reshape(-1, 3).mean(0)
        ax = norm(R[-1].mean(0) - R[0].mean(0))
        if (np.cross(R[0] - R[0].mean(0), np.roll(R[0], -1, 0) - R[0].mean(0)).sum(0) @ ax) < 0:
            R = R[:, ::-1]
        zs = R[..., 2]
        st = (self.rng.random(), tone, moss, zs.min(), zs.max())
        c_top = R[-1].mean(0) + ax * dome if apex is None else V(apex)
        # shared normals
        v = np.vstack([R.reshape(-1, 3), c_top])
        F = []
        for i in range(nr - 1):
            for j in range(nc):
                a, b = i * nc + j, i * nc + (j + 1) % nc
                F += [(a, b, b + nc), (a, b + nc, a + nc)]
        for j in range(nc):
            F.append(((nr - 1) * nc + j, (nr - 1) * nc + (j + 1) % nc, nr * nc))
        vn = vnormals(v, np.array(F))
        N_ = vn[:-1].reshape(nr, nc, 3)
        mix = lambda fn, S: norm(lerp(np.broadcast_to(fn, S.shape), S, soft))
        for i in range(nr - 1):
            for j in range(nc):
                k = (j + 1) % nc
                Q = np.array([R[i, j], R[i, k], R[i + 1, k], R[i + 1, j]])
                fn = norm(np.cross(Q[2] - Q[0], Q[3] - Q[1]))
                if skip is not None and skip(Q.mean(0), fn):
                    continue
                w = (np.linalg.norm(Q[1] - Q[0]) + np.linalg.norm(Q[2] - Q[3])) / 2
                h = (np.linalg.norm(Q[3] - Q[0]) + np.linalg.norm(Q[2] - Q[1])) / 2
                o = len(self.info) * 4 + 1
                self.info.append((w, h, *st, 0.0, edge))
                self.G.poly(Q, mix(fn, np.array([N_[i, j], N_[i, k], N_[i + 1, k], N_[i + 1, j]])), [(o, 0), (o + 1, 0), (o + 1, 1), (o, 1)])
        if top:
            T = R[-1]
            rad = np.linalg.norm(T - c_top, axis=1).mean()
            o = len(self.info) * 4 + 1
            self.info.append((rad, rad, *st, 1.0, edge))
            for j in range(nc):
                k = (j + 1) % nc
                Q = np.array([T[j], T[k], c_top])
                fn = norm(np.cross(Q[1] - Q[0], Q[2] - Q[0]))
                self.G.poly(Q, mix(fn, np.array([N_[-1, j], N_[-1, k], vn[-1]])), [(o, 0), (o + 1, 0), (o + 0.5, 1)])

    def column(self, c, r, h, seg=6, z0=-0.2, taper=0.85, lean=(0, 0), sy=1.0, yaw=None, mid=0.55, bev=0.06, tilt=0.15, rough=0.15,
               flare=1.05, **kw):
        """An upright pillar of rock with a chamfered, slanted crown."""
        rng = self.rng
        ph = rng.uniform(0, TAU) if yaw is None else math.radians(yaw)
        A = ph + (np.arange(seg) + rng.uniform(-0.2, 0.2, seg)) * TAU / seg
        K = 1 + rng.uniform(-rough, rough, seg)
        D = np.stack([np.cos(A) * K, np.sin(A) * K * sy], 1) * r
        T = rng.uniform(-tilt, tilt, 2)
        b = min(bev, r * 0.4)
        lv = [(z0, flare, 0.0)]
        if mid:
            lv.append((z0 + (h - z0) * mid, lerp(1.0, taper, mid * 0.8), mid))
        if b > 0:
            lv.append((h - b, taper, 1.0))
        lv.append((h, taper * (1 - b / r), 1.0))
        R = [np.column_stack([np.asarray(c[:2]) + D * s + np.asarray(lean) * u, z + (D * s) @ T * u]) for z, s, u in lv]
        kw.setdefault("soft", 0.15)
        self.solid(R, **kw)

    def lump(self, c, r, seg=6, M=None, rows=2, rough=0.14, foot=0.9, crown=0.55, lean=(0, 0), **kw):
        """A rounded stone centred at c with radii r, open underneath in its
        own frame. rows=1 costs 3 * seg triangles, each further row 2 * seg."""
        rng = self.rng
        r = np.asarray(r, float)
        A = rng.uniform(0, TAU) + (np.arange(seg) + rng.uniform(-0.18, 0.18, seg)) * TAU / seg
        K = 1 + rng.uniform(-rough, rough, seg)
        lv = {1: [(-0.6, foot + 0.1), (0.55, crown + 0.15)], 2: [(-0.8, foot), (0.1, 1.0), (0.72, crown + 0.1)],
              3: [(-0.9, foot * 0.9), (-0.2, 1.0), (0.4, 0.92), (0.82, crown)]}[rows]
        M = np.eye(3) if M is None else M
        sh = np.asarray(lean) + rng.uniform(-0.15, 0.15, 2)
        T = rng.uniform(-0.2, 0.2, 2)
        R = []
        for i, (z, s) in enumerate(lv):
            u = (z + 1) / 2
            kk = K * s * (1 + rng.uniform(-rough, rough, seg) * 0.4)
            x, y = np.cos(A + 0.12 * i) * kk, np.sin(A + 0.12 * i) * kk
            zz = z + ((x * T[0] + y * T[1]) * u + rng.uniform(-0.06, 0.06, seg) if i else 0 * x)
            P = np.stack([(x + sh[0] * u) * r[0], (y + sh[1] * u) * r[1], zz * r[2]], 1)
            R.append(P @ M.T + V(c))
        kw.setdefault("soft", 0.6); kw.setdefault("edge", 0.5)
        self.solid(R, apex=V(sh[0] * r[0], sh[1] * r[1], r[2] * 0.95) @ M.T + V(c), **kw)

    def emit(self, W, pal=CRAG, tone=0.5, moss=None, mosspal=MOSS, post=(), seed=0, strata=0.0, f=1.0, foot=0.25, mtone=0.5,
             facet=0.1, where=None, **kw):
        """moss: None for bare rock, else a shift of the cover (0 is middling)."""
        I = np.array(self.info)

        def paint(t):
            k = np.clip((t.u // 4).astype(int), 0, len(I) - 1)
            u, v = t.u - k * 4 - 1, t.v
            w, h, r, tn, ms, z0, z1, kind, ed = I[k].T
            fr = hsh(k, 3.3)
            up = np.clip((t.z - z0) / np.maximum(z1 - z0, 1e-3), 0, 1)
            side = (kind < 0.5).astype(float)
            val = rockval(t.p, t.n, tone, f, seed, 0.5, 0.5) + tn + (r - 0.5) * 0.14 + (fr - 0.5) * facet + 0.26 * (up - 0.5)
            ex = np.minimum(u, 1 - u) * w; ey = (1 - v) * h; eb = v * h
            ew = np.minimum(0.03, np.minimum(w, h) * 0.25) * (0.6 + 0.9 * noise(t.p, 16, seed + 5))
            val = val + side * ed * (0.18 * (1 - sstep(ew * 0.3, ew * 1.4, ey)) + 0.08 * (1 - sstep(ew * 0.3, ew * 1.2, ex))
                                     - 0.1 * (1 - sstep(0, ew * 2, eb)) + 0.14 * (v - 0.5))
            val = val + (1 - side) * ed * 0.1 * (1 - sstep(0, 0.3, v))
            if strata:
                s = t.z * 5 * f + t.x * 0.8 + mottle(t.p, 1, seed) * 0.6 + r * 5
                q = s - np.floor(s)
                on = sstep(-0.5, 0.3, mottle(t.p, 1.5, seed + 9))
                val = val + side * strata * on * (0.12 * (q - 0.5) - 0.2 * (1 - sstep(0.0, 0.1, q)))
            c = ramp3(pal, val) * (1 + (hsh(r * 91, 2.0)[:, None] - 0.5) * np.array([0.08, 0.0, -0.08]))
            if moss is not None:
                kk = mossmask(t, moss + ms + 0.4 * (up - 0.5), seed, f)
                if where is not None:
                    kk = kk + where(t)
                c = mossed(c, t, kk, seed, mosspal, mtone, f)
            return dim(c, foot * (1 - sstep(-0.02, 0.25, t.z)))
        kw.setdefault("tag", "crags")
        return W.put(self.G.mesh(), paint, post=post, **kw)


def onto(n, spin=0.0):
    """Frame whose z looks along n, for stones bedded in a slope."""
    return between(UP, n) @ rotm(0, 0, spin)


def probe(meshes):
    """fn(origin, direction) -> (point, normal) or None on some meshes."""
    from mathutils import Vector
    m = join(meshes) if isinstance(meshes, (list, tuple)) else meshes
    tree = _tree(m.v, m.f)

    def hit(o, d, far=20.0):
        p, n, _, _ = tree.ray_cast(Vector(o), Vector(norm(V(d))), far)
        if p is None:
            return None
        n = V(n)
        return V(p), (n if n @ V(d) < 0 else -n)
    return hit


def cushion(outline, z, th=0.1, over_=0.05, dome=0.08, seed=0, drip=0.06, inner=0.6):
    """A cushion of turf over a plan outline, hanging over its edge.
    uv.x runs 0 at the hem to 1 on top."""
    rng = np.random.default_rng(seed)
    o = np.asarray(outline, float)
    n = len(o)
    zz = np.broadcast_to(np.asarray(z, float), (n,)).copy()
    if area2(o) < 0:
        o, zz = o[::-1], zz[::-1]
    c = o.mean(0); d = o - c; u = norm(d)
    j = rng.uniform(0, 1, n)
    dr = drip * np.where(np.arange(n) % 2, 1.0, 0.3) * (0.5 + j)
    R3 = lambda q, h: np.column_stack([q, h])
    rows = [R3(o + u * over_ * 0.6, zz - dr), R3(o + u * over_ * (0.8 + 0.5 * j)[:, None], zz + th * 0.5),
            R3(c + d * inner, zz.mean() + th + dome * (0.8 + 0.4 * rng.uniform(0, 1, n)))]
    v = np.vstack(rows + [np.array([[c[0], c[1], zz.mean() + th + dome * 1.2]])])
    uv = np.concatenate([np.full(n, q) for q in (0.0, 0.6, 1.0)] + [[1.0]])
    f = []
    for i in range(2):
        for k in range(n):
            a, b = i * n + k, i * n + (k + 1) % n
            f += [(a, b, b + n), (a, b + n, a + n)]
    for k in range(n):
        f.append((2 * n + k, 2 * n + (k + 1) % n, 3 * n))
    m = Mesh(v, f, None, np.column_stack([uv, np.zeros(len(uv))]))
    m.normals()
    return m


def cushionpaint(pal=GRASS, tone=0.5, seed=0):
    def paint(t):
        side = 1 - sstep(0.3, 0.8, t.u)
        bl = (n2((t.x + t.y) * 40, t.z * 8, 1, seed) - 0.5) * side
        return dim(turf(t, seed, tone, pal) * (1 + 0.5 * bl)[:, None], 0.4 * side * (1 - t.u) + 0.1 * side)
    return paint


# ================================================================ royal masonry
ROYAL = dict(base="#ae967c", warm="#bea080", cool="#9e9084", dark="#54443f", light="#e6ceb0", mortar="#6c5a4e")
SLATES = ("#0c1a54", "#18348a", "#2448ae", "#3a64cc", "#6a90e0")


def ashlar(C, s, z, P, pal=ROYAL, var=0.75, gap=0.007, bev=0.024, px=0.01, relief=0.95, cracks=0.05):
    """Dressed stone in tidy courses, calmer than `blocks`."""
    x, y, w, h, r, r2 = C.at(s + (noise(P, 6, 31) - 0.5) * 0.012, z + (noise(P, 6, 32) - 0.5) * 0.008)
    return ashlar_shade(x, y, w, h, r, r2, P, pal, var, gap, bev, px, relief, cracks)


def ashlar_shade(x, y, w, h, r, r2, P, pal=ROYAL, var=0.75, gap=0.007, bev=0.024, px=0.01, relief=0.95, cracks=0.05):
    dark, light, mortar = rgb(pal["dark"]), rgb(pal["light"]), rgb(pal["mortar"])
    ex, ey = w / 2 - np.abs(x), h / 2 - np.abs(y)
    rad = np.minimum(w, h) * 0.18
    qx, qy = rad + gap - ex, rad + gap - ey
    d = -(np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rad)
    d = d - sstep(0.68, 0.9, noise(P, 14, 33)) * bev * 0.4
    c = tint(pal, r, r2, var)
    g = (fbm(P, 8, 2, 2) - 0.5) * 2.2 + (noise(P, 26, 7) - 0.5) * 0.5
    c = c * (1 + 0.07 * g + 0.09 * relief * (y / (h / 2)))[:, None]
    vert = sstep(-bev * 0.4, bev * 0.4, ex - ey)
    rim = 1 - sstep(bev * 0.2, bev, d)
    up = np.sign(y) * vert
    c = over(c, light, rim * relief * (0.5 * np.maximum(up, 0) + 0.12 * (1 - vert)))
    c = over(c, dark, rim * relief * 0.45 * np.maximum(-up, 0))
    if cracks:
        c = over(c, dark, crack(x, y, r, w, h, cracks, max(0.005, px * 0.7)) * 0.45)
    return over(mortar * (0.92 + 0.16 * noise(P, 12, 8))[:, None], c, sstep(-px * 0.6, px * 0.6, d))


def flags(t, pal=ROYAL, h=0.2, w=0.3, seed=0, k=1.0):
    """Squared paving."""
    C = _FLAGS.get((h, w, seed))
    if C is None:
        C = _FLAGS[(h, w, seed)] = Courses(8.0, h, w, rows=int(10 / h), seed=seed + 40, z0=-5)
    return ashlar(C, t.x, t.y, t.p, pal, 0.5, 0.006, 0.02, relief=0.5, cracks=0.03) * k


_FLAGS = {}


def ashlar_walls(pal=ROYAL, h=0.14, w=0.27, seed=1, k=1.0, **kw):
    C = Courses(7.0, h, w, rows=int(7 / h), seed=seed, z0=-0.5, jitter=0.3)

    def f(t):
        s, z = box_s(t)
        out = ashlar(C, s, z, t.p, pal, **kw)
        fl = np.abs(t.n[:, 2]) > 0.72
        if fl.any():
            sub = sub_t(t, fl)
            out[fl] = flags(sub, pal, 0.2, 0.3, seed % 3) * np.where(sub.n[:, 2:] < 0, 0.6, 1.0)
        return out * k
    return f


def slates(s, v, tw=0.13, th=0.15, pal=SLATES, tone=0.5, seed=0, px=0.01, lift=0.0):
    """Rows of square cut slates: s across, v up the slope."""
    fr = v / th; row = np.floor(fr); fv = fr - row
    u = s / tw + 0.5 * (row % 2)
    return _slate(row, fv, u, tw, pal, tone + lift, seed, px)


def _slate(row, fv, u, tw, pal, tone, seed, px):
    ci = np.floor(u); fu = u - ci
    r, r2 = hsh(row, ci, seed + 0.1), hsh(row, ci, seed + 4.1)
    val = tone + (r - 0.5) * 0.2 + 0.10 * (0.5 - fv) - 0.2 * sstep(0.55, 1.0, fv) + 0.14 * (1 - sstep(0.04, 0.16, fv))
    c = ramp3(pal, val) * (1 + (r2[:, None] - 0.5) * np.array([0.2, 0.08, 0.0]))
    du = (0.5 - np.abs(fu - 0.5)) * tw
    c = over(c, rgb(pal[0]) * 0.6, (1 - sstep(px * 0.2, px * 1.0, du)) * 0.65)
    return over(c, rgb(pal[0]) * 0.6, (1 - sstep(0.0, 0.07, fv)) * 0.45)


def cone_slates(a, v, rows, n0, n1, R, pal=SLATES, seed=0, tone=0.5, px=0.01):
    fr = v * rows; row = np.floor(fr); fv = fr - row
    n = np.maximum(4, np.round(lerp(n0, n1, np.clip(row / max(rows - 1, 1), 0, 1))))
    u = (a * n + 0.5 * (row % 2)) % n
    return _slate(row, fv, u, TAU * R * (1 - v * 0.8) / n, pal, tone + 0.1 * v, seed, px)


def royal_spire(W, c, R, H, z, seg=12, seed=0, flare=0.3, a0=0.0, texel=1.0, snow=0.5, under=0.0):
    """A tall cone of slates with a flared eave."""
    c3 = V(c[0], c[1], 0)
    slant = math.hypot(R, H)
    rows = max(4, round(slant / 0.14))
    n0 = max(10, round(TAU * R / 0.14))
    tip = 0.02
    rad = lambda v: tip + (R - tip) * ((1 - v) * (1 - flare) + flare * (1 - v) ** 3.0)
    ang = np.radians(a0) + np.linspace(0, TAU, seg + 1)
    D = np.stack([np.sin(ang), np.cos(ang), np.zeros_like(ang)], 1)

    def nn(v):
        e = 0.02; lo, hi = max(v - e, 0), min(v + e, 1)
        s = norm(V(1, -(rad(hi) - rad(lo)) / ((hi - lo) * H)))
        return D * s[0] + UP * s[1]
    vs = [0, 0.14, 0.4, 1.0]
    G = Geo()
    for v0, v1 in zip(vs, vs[1:]):
        A = c3 + D * rad(v0) + UP * (z + H * v0); B = c3 + D * rad(v1) + UP * (z + H * v1)
        NA, NB = nn(v0), nn(v1)
        for j in range(seg):
            G.face([A[j], A[j + 1], B[j + 1], B[j]], D[j] + D[j + 1], [NA[j], NA[j + 1], NB[j + 1], NB[j]],
                   [(j / seg, v0), ((j + 1) / seg, v0), ((j + 1) / seg, v1), (j / seg, v1)])
    A = c3 + D * R + UP * z; B = c3 + D * (R - 0.01) + UP * (z - 0.035)
    Cc = c3 + D * under + UP * (z - 0.035)
    for j in range(seg):
        G.face([B[j], B[j + 1], A[j + 1], A[j]], D[j] + D[j + 1], [D[j], D[j + 1], D[j + 1], D[j]], (0, -1))
        if under:
            G.face([Cc[j], Cc[j + 1], B[j + 1], B[j]], -UP, None, (0, -2))

    def paint(t):
        cc = cone_slates(t.u, np.clip(t.v, 0, 0.9999), rows, n0, max(5, int(n0 * 0.4)), R, SLATES, seed)
        cc = cc * (1 + 0.05 * mottle(t.p, 2, 3))[:, None]
        cc = np.where((t.v < -0.5)[:, None], rgb(SLATES[1]), cc)
        return np.where((t.v < -1.5)[:, None], rgb("#3a2c28"), cc)
    W.put(G.mesh(), paint, post=(), texel=texel, ao=0.7, snow=snow, tag="spire")


def slate_roof(W, key="slates", texel=1.0, snow=0.5):
    """Collector for flat slate slopes: add(a, b, c, d) with a, b on the eave."""
    G = Geo()
    cnt = [0]

    def add(a, b, c, d=None, lip=0.0):
        a, b, c = V(a), V(b), V(c)
        d = c if d is None else V(d)
        e = norm(b - a)
        cnt[0] += 1
        o = cnt[0] * 2.71
        U = lambda p: (o + (p - a) @ e, np.linalg.norm((p - a) - e * ((p - a) @ e)))
        P = [a, b, c] if np.linalg.norm(c - d) < 1e-6 else [a, b, c, d]
        G.face(P, UP, None, [U(p) for p in P])
        if lip:
            out = np.cross(e, UP)
            if out @ ((c - a) * [1, 1, 0]) > 0:
                out = -out
            G.face([a, b, b - UP * lip, a - UP * lip], out, None, (0, -1))

    def done():
        def paint(t):
            cc = slates(t.u, np.maximum(t.v, 0), 0.14, 0.15, seed=3)
            cc = cc * (1 + 0.05 * mottle(t.p, 2, 3))[:, None]
            return np.where((t.v < -0.5)[:, None], rgb(SLATES[0]), cc)
        W.put(G.mesh(), paint, post=(), texel=texel, ao=0.8, snow=snow, tag=key)
    add.done = done
    return add


def mast_(b, p, s=1.0, mast=0.3, seg=5):
    """A slender golden mast with two knops. Returns its top."""
    k = s
    pr = [(0.05 * k, -0.04), (0.045 * k, 0.03 * k), (0.016 * k, 0.1 * k), (0.036 * k, 0.14 * k), (0.013 * k, 0.18 * k),
          (0.011 * k, 0.18 * k + mast), (0.0, 0.18 * k + mast + 0.06 * k)]
    b.add(turn(pr, seg, hard=70), None, p)
    return V(p) + UP * pr[-1][1]
