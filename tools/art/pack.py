#!/usr/bin/env python3
"""Pack sprite cutouts and procedural effect sprites into one atlas.

usage: pack.py sprite_dir out.webp out.json
Writes shelf-packed RGBA atlas and a manifest {name: [x, y, w, h, ax, ay, bw]}
where (ax, ay) is the ground anchor in 0..1 and bw the footprint width in px.
Dev-only tool: needs numpy, scipy, pillow.
"""
import glob, json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as ndi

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


def anchor(name, im):
    a = np.asarray(im)[..., 3] > 128
    H, W = a.shape
    if name.startswith("fx-") or name == "sails":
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
    return float(xs.mean() / W), float((bot - H * 0.03) / H), W


def soften_plot(im):
    """Warm the plot toward the meadow and feather its rim."""
    a = np.asarray(im).astype(np.float32) / 255
    rgb, al = a[..., :3], a[..., 3]
    l = rgb.mean(-1, keepdims=True)
    rgb = (l + (rgb - l) * 0.72) * np.array([1.08, 1.02, 0.86])
    al = ndi.gaussian_filter(ndi.grey_erosion(al, size=3), 0.8)
    return img(rgb, al)


def main(src, out, manifest):
    S = {os.path.basename(f).rsplit(".", 1)[0]: Image.open(f).convert("RGBA") for f in sorted(glob.glob(os.path.join(src, "*")))}
    for k in ("plot", "foundation"):
        if k in S: S[k] = soften_plot(S[k])
    if "sails" in S:
        a = np.asarray(S["sails"]).astype(np.float32) / 255
        S["sails"] = img(a[..., :3] * np.array([0.86, 0.8, 0.74]), a[..., 3])
    S.update(effects())
    W, pad = 2048, 6
    order = sorted(S, key=lambda k: -S[k].height)
    x = y = pad; shelf = 0; pos = {}
    for k in order:
        w, h = S[k].size
        if x + w + pad > W: x = pad; y += shelf + pad; shelf = 0
        pos[k] = (x, y); x += w + pad; shelf = max(shelf, h)
    H = 1 << math.ceil(math.log2(y + shelf + pad))
    atlas = Image.new("RGBA", (W, H))
    man = {"size": [W, H], "sprites": {}}
    for k, (px, py) in pos.items():
        im = S[k]; atlas.paste(im, (px, py))
        ax, ay, bw = anchor(k, im)
        man["sprites"][k] = [px, py, im.width, im.height, round(float(ax), 3), round(float(ay), 3), int(bw)]
    atlas.save(out, quality=92, method=6)
    json.dump(man, open(manifest, "w"), separators=(",", ":"))
    print(out, W, H, os.path.getsize(out))


if __name__ == "__main__":
    main(*sys.argv[1:])
