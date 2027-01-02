#!/usr/bin/env python3
"""Pack sprite cutouts and procedural effect sprites into one atlas.

usage: pack.py sprite_dir out.webp out.json [icon_dir]
       pack.py --unpack atlas.webp atlas.json sprite_dir
       pack.py --append sprite_dir atlas.webp atlas.json
       pack.py --repack sprite_dir atlas.webp atlas.json [drop ...]
       pack.py --icons sprite_dir icon_dir
Writes an RGBA atlas and a manifest {name: [x, y, w, h, ax, ay, bw]} where
(ax, ay) is the ground anchor in 0..1 and bw the footprint width in px.

Names: `<tower>-<n>` towers (0-2 tiers, 3-4 specializations) and `<unit>`
creatures, both stills rendered by tools/models/stills.mjs, `p-*` props,
`fx-*` effects. An anchors.json in sprite_dir gives {name: [ax, ay, bw]} for
cutouts whose footing is known. `drop` takes names or patterns such as 'r-*'.
`<unit>_<n>` poses of older sheets are registered to their base pose. Painted
`fx-*` files in sprite_dir override the procedural ones.
Dev-only tool: needs numpy, scipy, pillow.
"""
import fnmatch, glob, json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as ndi
from scipy.signal import fftconvolve

rng = np.random.default_rng(7)


def grid(n, m=None):
    m = m or n
    y, x = np.mgrid[0:m, 0:n].astype(np.float32)
    return (x + 0.5) / n * 2 - 1, (y + 0.5) / m * 2 - 1


def img(rgb, a):
    a = np.clip(a, 0, 1)
    if np.ndim(rgb) == 1:
        rgb = np.broadcast_to(np.array(rgb, np.float32), a.shape + (3,))
    return Image.fromarray((np.dstack([np.clip(rgb, 0, 1), a]) * 255 + 0.5).astype(np.uint8), "RGBA")


def noise(n, sigma, seed):
    r = np.random.default_rng(seed).standard_normal((n, n))
    v = ndi.gaussian_filter(r, sigma, mode="wrap")
    return (v - v.mean()) / (v.std() + 1e-6)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def canvas(w, h, s=4):
    im = Image.new("RGBA", (w * s, h * s)); return im, ImageDraw.Draw(im), s


def done(im, s=4):
    return im.convert("RGBa").resize((im.width // s, im.height // s), Image.LANCZOS).convert("RGBA")


def effects():
    E = {}
    x, y = grid(128); r = np.hypot(x, y)
    E["fx-glow"] = img([1, 1, 1], np.exp(-r * r * 5) * sstep(1, 0.7, r))
    E["fx-dot"] = img([1, 1, 1], sstep(0.95, 0.55, r))
    E["fx-shadow"] = img([1, 1, 1], sstep(1.0, 0.35, r))
    E["fx-ring"] = img([1, 1, 1], np.exp(-((r - 0.82) ** 2) / 0.004) * sstep(1, 0.95, r))
    star = np.exp(-np.abs(x) * 18) * np.exp(-np.abs(y) * 3) + np.exp(-np.abs(y) * 18) * np.exp(-np.abs(x) * 3)
    E["fx-star"] = img([1, 1, 1], (star + np.exp(-r * r * 20)) * sstep(1, 0.8, r))
    # smoke puffs: clustered soft lobes with top-left lighting
    for i in range(3):
        g = np.random.default_rng(20 + i)
        d = np.zeros_like(r)
        for _ in range(9):
            a = g.uniform(0, 6.28); o = g.uniform(0, 0.38); rad = g.uniform(0.3, 0.48)
            d = np.maximum(d, 1 - np.hypot(x - math.cos(a) * o, y - math.sin(a) * o) / rad)
        d = d + noise(128, 6, i) * 0.08
        a = sstep(0.0, 0.45, d) * sstep(1, 0.85, r)
        sh = np.clip(0.78 - (x + y) * 0.22 + noise(128, 5, i + 9) * 0.05, 0.5, 1)
        E[f"fx-smoke{i}"] = img(np.dstack([sh, sh, sh]), a * 0.95)
    # flame tongue
    x2, y2 = grid(64, 128)
    t = (y2 + 1) / 2  # 0 top 1 bottom
    wdt = 0.75 * np.sin(np.clip(t, 0, 1) ** 1.6 * math.pi) + 1e-3
    f = 1 - np.abs(x2 + 0.12 * np.sin(t * 7)) / wdt
    core = sstep(0.2, 0.9, f) * sstep(0.2, 0.8, t)
    col = np.dstack([np.ones_like(f), 0.45 + 0.5 * core, 0.1 + 0.6 * core ** 2])
    E["fx-flame"] = img(col, sstep(0, 0.35, f))
    # scorch
    sc = sstep(0.95, 0.2, r + noise(128, 5, 3) * 0.12)
    E["fx-scorch"] = img([0.12, 0.08, 0.05], sc * 0.8)
    # frost patch
    ang = np.arctan2(y, x)
    fr = sstep(0.9, 0.3, r + 0.12 * np.sin(ang * 9) + noise(128, 3, 5) * 0.1)
    E["fx-frost"] = img(np.dstack([0.6 + 0.3 * fr, 0.85 + 0.1 * fr, np.ones_like(fr)]), fr * 0.7)
    # leaf
    x3, y3 = grid(32, 32)
    lf = (np.abs(y3) < 0.45 * (1 - x3 ** 2).clip(0))
    E["fx-leaf"] = img(np.dstack([np.full_like(x3, 1.0), 0.85 + 0.15 * (y3 > 0), np.full_like(x3, 0.7)]), ndi.gaussian_filter(lf.astype(float), 0.8))
    E["fx-white"] = img([1, 1, 1], np.ones((8, 8)))
    # streak
    x4, y4 = grid(128, 32)
    E["fx-streak"] = img([1, 1, 1], np.exp(-y4 ** 2 * 6) * ((x4 + 1) / 2) ** 1.5 * sstep(1, 0.9, x4))

    # arrow
    im, d, s = canvas(96, 20)
    P = lambda pts: [(a * s, b * s) for a, b in pts]
    d.polygon(P([(4, 8), (78, 8), (78, 12), (4, 12)]), fill=(92, 58, 30, 255), outline=(40, 24, 12, 255))
    d.polygon(P([(74, 4), (95, 10), (74, 16)]), fill=(225, 228, 232, 255), outline=(50, 50, 60, 255), width=s)
    d.polygon(P([(2, 3), (20, 9), (20, 11), (2, 17), (7, 10)]), fill=(250, 244, 228, 255), outline=(150, 40, 30, 255), width=s)
    E["fx-arrow"] = done(im)
    im, d, s = canvas(160, 32)
    d.polygon(P([(6, 12), (124, 12), (124, 20), (6, 20)]), fill=(120, 78, 40, 255), outline=(40, 24, 12, 255), width=s)
    d.line(P([(10, 14), (120, 14)]), fill=(180, 130, 80, 255), width=s)
    d.polygon(P([(118, 6), (158, 16), (118, 26), (124, 16)]), fill=(210, 215, 225, 255), outline=(40, 40, 50, 255), width=2 * s)
    d.polygon(P([(2, 4), (34, 13), (34, 19), (2, 28), (12, 16)]), fill=(190, 40, 36, 255), outline=(70, 15, 15, 255), width=s)
    E["fx-bolt"] = done(im)
    # boulder
    x5, y5 = grid(64); a5 = np.arctan2(y5, x5); r5 = np.hypot(x5, y5)
    edge = 0.82 + 0.07 * np.sin(a5 * 5) + 0.04 * np.sin(a5 * 8 + 1)
    sh = np.clip(0.62 - (x5 + y5) * 0.35 + noise(64, 3, 11) * 0.07, 0.2, 1)
    sh = sh * (0.45 + 0.55 * sstep(edge, edge - 0.15, r5))
    E["fx-rock"] = img(np.dstack([sh * 0.85, sh * 0.78, sh * 0.7]), sstep(edge, edge - 0.06, r5))
    # ice shard
    im, d, s = canvas(64, 32)
    d.polygon(P([(2, 16), (24, 5), (62, 16), (24, 27)]), fill=(120, 210, 255, 255), outline=(30, 90, 170, 255), width=2 * s)
    d.polygon(P([(8, 16), (24, 8), (56, 16)]), fill=(225, 248, 255, 255))
    E["fx-shard"] = done(im)
    # bird
    for i, lift in enumerate((-10, 6)):
        im, d, s = canvas(64, 40)
        d.line(P([(4, 20 + lift), (18, 14 + lift / 2), (32, 22), (46, 14 + lift / 2), (60, 20 + lift)]), fill=(50, 38, 34, 255), width=4 * s, joint="curve")
        E[f"fx-bird{i}"] = done(im)
    # range disc
    x6, y6 = grid(512); r6 = np.hypot(x6, y6)
    fill = 0.10 + 0.22 * sstep(0.55, 0.98, r6)
    rim = sstep(0.955, 0.975, r6)
    a6 = np.maximum(fill, rim * 0.95) * sstep(1.0, 0.99, r6)
    E["fx-range"] = img([1, 1, 1], a6)
    return E


GROUNDED = {"p-bones", "p-ice", "p-wreck", "p-flag", "p-chest", "p-chestopen"}
FLYERS = {"bat", "wyvern"}
# creatures whose poses are registered on the body core only
CORE = {"warg": (0.45, 0.1, 1.0, 0.7), "ram": (0.0, 0.0, 0.6, 1.0), "dragon": (0.2, 0.45, 0.8, 1.0),
        "bat": (0.35, 0.2, 0.65, 1.0), "wyvern": (0.55, 0.2, 1.0, 0.8)}


def cutouts(src):
    """The pictures in src by name, and the anchors noted beside them."""
    files = [f for f in sorted(glob.glob(os.path.join(src, "*"))) if f.lower().endswith((".png", ".webp"))]
    notes = os.path.join(src, "anchors.json")
    known = json.load(open(notes)) if os.path.isfile(notes) else {}
    return {os.path.basename(f).rsplit(".", 1)[0]: Image.open(f).convert("RGBA") for f in files}, known


def is_unit(name):
    return "-" not in name and name not in ("plot", "foundation", "sails")


def anchor(name, im):
    a = np.asarray(im)[..., 3] > 128
    H, W = a.shape
    if name in GROUNDED:
        ys, xs = np.where(a)
        bot = ys.max()
        cx = np.where(a[int(bot - H * 0.1):bot + 1])[1].mean() if name == "p-flag" else xs.mean()
        return float(cx / W), float((bot - H * (0.08 if name == "p-flag" else 0.22)) / H), W
    if name.startswith(("fx-", "p-", "r-")) or name == "sails":
        return 0.5, 0.5, W
    rows = np.where(a.any(1))[0]; bot = rows[-1]
    ys, xs = np.where(a)
    if "-" in name or name in ("plot", "foundation"):
        best = (0, bot, W / 2)
        for yy in range(int(H * (0.4 if "-" not in name else 0.6)), bot + 1):
            xx = np.where(a[yy])[0]
            if len(xx) and xx[-1] - xx[0] > best[0]:
                best = (xx[-1] - xx[0], yy, (xx[0] + xx[-1]) / 2)
        bw, by, bx = best
        # footprint centre sits a little above the bottom edge
        by = max(by, bot - bw * 0.3) if "-" in name else bot - bw * 0.34
        return bx / W, by / H, bw
    return float(xs.mean() / W), float((bot - H * 0.03) / H), H


def feature(im, k):
    small = im.resize((max(1, im.width // k), max(1, im.height // k)), Image.BILINEAR)
    a = np.asarray(small).astype(np.float32) / 255
    return a[..., :3] * a[..., 3:] , a[..., 3]


def register(base, pose, box):
    """Offset (dx, dy) that places `pose` over `base`, matching the core box."""
    k = 3
    bc, ba = feature(base, k); pc, pa = feature(pose, k)
    H, W = ba.shape
    x0, y0, x1, y1 = int(box[0] * W), int(box[1] * H), int(box[2] * W), int(box[3] * H)
    m = np.zeros_like(ba); m[y0:y1, x0:x1] = 1
    score = 0
    for c in range(3):
        f = (bc[..., c] - 0.5) * ba * m; g = (pc[..., c] - 0.5) * pa
        score = score + fftconvolve(f, g[::-1, ::-1], mode="full")
    score = score + 0.15 * fftconvolve(ba * m, pa[::-1, ::-1], mode="full")
    oy, ox = np.unravel_index(score.argmax(), score.shape)
    return (ox - pa.shape[1] + 1) * k, (oy - pa.shape[0] + 1) * k


def unit_anchors(S):
    out = {}
    for name in S:
        if not is_unit(name) or "_" in name: continue
        base = S[name]
        ax, ay, ref = anchor(name, base)
        out[name] = (ax, ay, ref)
        for other in S:
            if not other.startswith(name + "_"): continue
            pose = S[other]
            dx, dy = register(base, pose, CORE.get(name, (0.15, 0.25, 0.85, 1.0)))
            px = (ax * base.width - dx) / pose.width
            if name in FLYERS or name == "warg":
                py = (ay * base.height - dy) / pose.height
            else:
                py = anchor(other, pose)[1]
            out[other] = (px, py, ref)
    return out


def soften_plot(im):
    """Warm the plot toward the meadow and feather its rim."""
    a = np.asarray(im).astype(np.float32) / 255
    rgb, al = a[..., :3], a[..., 3]
    l = rgb.mean(-1, keepdims=True)
    rgb = (l + (rgb - l) * 0.72) * np.array([1.08, 1.02, 0.86])
    al = ndi.gaussian_filter(ndi.grey_erosion(al, size=3), 0.8)
    return img(rgb, al)


def skyline(S, W, pad):
    """Bottom-left skyline packing."""
    sky = np.full(W, pad)
    pos = {}
    for k in sorted(S, key=lambda k: (-S[k].height, k)):
        w, h = S[k].width + pad, S[k].height + pad
        xs = np.arange(pad, W - w, 4)
        win = np.lib.stride_tricks.sliding_window_view(sky, w).max(1)[xs]
        j = int(np.argmin(win)); x, y = int(xs[j]), int(win[j])
        pos[k] = (x, y); sky[x:x + w] = y + h
    return pos, int(sky.max())


def icons(S, out):
    os.makedirs(out, exist_ok=True)
    for k, im in S.items():
        if not k.endswith("-1"): continue
        im = im.copy(); im.thumbnail((176, 176), Image.LANCZOS)
        c = Image.new("RGBA", (192, 192)); c.paste(im, ((192 - im.width) // 2, (192 - im.height) // 2))
        c.save(os.path.join(out, k[:-2] + ".webp"), quality=90, method=6)


def unpack(atlas, manifest, out):
    """Recover cutouts from a packed atlas. plot, foundation and sails come out
    already graded, so keep their originals."""
    os.makedirs(out, exist_ok=True)
    im = Image.open(atlas).convert("RGBA")
    proc = set(effects())
    for k, (x, y, w, h, *_) in json.load(open(manifest))["sprites"].items():
        if k not in proc:
            im.crop((x, y, x + w, y + h)).save(os.path.join(out, k + ".png"))


def main(src, out, manifest, icon_dir=None):
    S, known = cutouts(src)
    for k in ("plot", "foundation"):
        if k in S: S[k] = soften_plot(S[k])
    if "sails" in S:
        a = np.asarray(S["sails"]).astype(np.float32) / 255
        S["sails"] = img(a[..., :3] * np.array([0.86, 0.8, 0.74]), a[..., 3])
    if icon_dir: icons(S, icon_dir)
    S = {**effects(), **S}
    units = unit_anchors(S)
    area = sum(im.width * im.height for im in S.values())
    W, pad = (2048 if area < 3.4e6 else 4096), 8
    pos, used = skyline(S, W, pad)
    H = 1 << math.ceil(math.log2(used))
    if H > 4096: sys.exit(f"atlas too tall ({used}px): shrink the cutouts")
    atlas = Image.new("RGBA", (W, H))
    man = {"size": [W, H], "sprites": {}}
    for k, (px, py) in pos.items():
        im = S[k]; atlas.paste(im, (px, py))
        ax, ay, bw = known.get(k) or units.get(k) or anchor(k, im)
        man["sprites"][k] = [px, py, im.width, im.height, round(float(ax), 3), round(float(ay), 3), int(bw)]
    atlas.save(out, quality=90, method=6)
    json.dump(man, open(manifest, "w"), separators=(",", ":"))
    print(out, W, H, f"used {used}", os.path.getsize(out))


def append(src, out, manifest, pad=8):
    """Add cutouts to a packed atlas, using free gaps and growing it downward
    only when none fit. Sprites already packed keep their place."""
    man = json.load(open(manifest))
    atlas = Image.open(out).convert("RGBA")
    W, H = man["size"]
    S, known = cutouts(src)
    units = unit_anchors(S)
    q = 8
    used = np.zeros((4096 // q, W // q), bool)

    def take(x, y, w, h):
        used[max(0, (y - pad) // q):(y + h + pad) // q + 1, max(0, (x - pad) // q):(x + w + pad) // q + 1] = True

    for k in S: man["sprites"].pop(k, None)
    for x, y, w, h, *_ in man["sprites"].values(): take(x, y, w, h)
    placed = []
    for k in sorted(S, key=lambda k: -S[k].height):
        w, h = S[k].size
        cw, ch = -(-(w + 1) // q), -(-(h + 1) // q)
        sat = np.pad(used.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
        free = (sat[ch:, cw:] - sat[:-ch, cw:] - sat[ch:, :-cw] + sat[:-ch, :-cw]) == 0
        free[0, :] = free[:, 0] = False
        ys, xs = np.nonzero(free)
        if not len(ys): sys.exit("atlas is full")
        x, y = int(xs[0]) * q, int(ys[0]) * q
        take(x, y, w, h)
        ax, ay, bw = known.get(k) or units.get(k) or anchor(k, S[k])
        man["sprites"][k] = [x, y, w, h, round(float(ax), 3), round(float(ay), 3), int(bw)]
        placed.append((k, x, y))
        H = max(H, -(-(y + h + pad) // 64) * 64)
    grown = Image.new("RGBA", (W, H)); grown.paste(atlas, (0, 0))
    for k, x, y in placed: grown.paste(S[k], (x, y))
    man["size"] = [W, H]
    grown.save(out, quality=92, method=6)
    json.dump(man, open(manifest, "w"), separators=(",", ":"))
    print(out, W, H, os.path.getsize(out))


def repack(src, out, manifest, *drop, pad=8):
    """Lay a packed atlas out afresh. Cutouts in src replace or join the
    packed sprites and `drop` names those to leave out; every other sprite
    keeps its pixels and its anchor."""
    man = json.load(open(manifest))
    atlas = Image.open(out).convert("RGBA")
    S, A = {}, {}
    for k, (x, y, w, h, *rest) in man["sprites"].items():
        if any(fnmatch.fnmatchcase(k, d) for d in drop): continue
        S[k] = atlas.crop((x, y, x + w, y + h)); A[k] = rest
    new, known = cutouts(src)
    units = unit_anchors(new)
    for k, im in new.items():
        ax, ay, bw = known.get(k) or units.get(k) or anchor(k, im)
        S[k] = im; A[k] = [round(float(ax), 3), round(float(ay), 3), int(bw)]
    area = sum((im.width + pad) * (im.height + pad) for im in S.values())
    W = 2048 if area < 3.6e6 else 4096
    pos, used = skyline(S, W, pad)
    H = -(-used // 64) * 64
    if H > 4096: sys.exit(f"atlas too tall ({used}px): shrink the cutouts")
    sheet = Image.new("RGBA", (W, H))
    man = {"size": [W, H], "sprites": {}}
    for k, (px, py) in pos.items():
        sheet.paste(S[k], (px, py))
        man["sprites"][k] = [px, py, S[k].width, S[k].height, *A[k]]
    sheet.save(out, quality=92, method=6)
    json.dump(man, open(manifest, "w"), separators=(",", ":"))
    print(out, W, H, os.path.getsize(out))


if __name__ == "__main__":
    if sys.argv[1] == "--unpack": unpack(*sys.argv[2:])
    elif sys.argv[1] == "--append": append(*sys.argv[2:])
    elif sys.argv[1] == "--icons": icons(cutouts(sys.argv[2])[0], sys.argv[3])
    elif sys.argv[1] == "--repack": repack(*sys.argv[2:])
    else: main(*sys.argv[1:])
