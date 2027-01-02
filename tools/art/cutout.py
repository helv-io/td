#!/usr/bin/env python3
"""Cut sprites out of a flat chroma-keyed sheet.

usage: cutout.py sheet.jpg out_prefix count [--max 384]

Estimates the key colour from the border, builds a soft alpha from chroma
distance, unmixes the key from edge pixels, and splits the sheet into `count`
sprites ordered left to right. With --glow the sheet holds light effects
painted on black and alpha comes from brightness. Dev-only tool: needs numpy,
scipy, pillow.
"""
import argparse
import numpy as np
from PIL import Image
from scipy import ndimage as ndi


def is_cyan(bg):
    return bg[1] > bg[0] and bg[2] > bg[0] + 0.4


def keyness(a, bg):
    """How strongly a pixel leans toward the key hue, 1.0 at the key colour."""
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    if is_cyan(bg):
        return np.minimum(g - r, b - r) / max(min(bg[1] - bg[0], bg[2] - bg[0]), 1e-3)
    if bg[1] > bg[0]:
        return (g - np.maximum(r, b)) / max(bg[1] - max(bg[0], bg[2]), 1e-3)
    # magenta-ish keys: both red and blue exceed green
    k = np.minimum(r - g, (b - g) * 1.6)
    kb = min(bg[0] - bg[1], (bg[2] - bg[1]) * 1.6)
    return k / max(kb, 1e-3)


def matte(a, lo=0.25, hi=0.7):
    border = np.concatenate([a[:6].reshape(-1, 3), a[-6:].reshape(-1, 3), a[:, :6].reshape(-1, 3), a[:, -6:].reshape(-1, 3)])
    bg = np.median(border, 0)
    k = keyness(a, bg)
    alpha = 1 - np.clip((k - lo) / (hi - lo), 0, 1)
    # solid interior: anything well inside the silhouette stays opaque
    solid = ndi.binary_opening(alpha > 0.5, iterations=1)
    lab, n = ndi.label(solid)
    sizes = ndi.sum(solid, lab, range(1, n + 1))
    keep = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s > 60])
    near = ndi.binary_dilation(keep, iterations=3)
    alpha = alpha * near
    inner = ndi.binary_erosion(keep, iterations=3)
    alpha[inner] = 1
    # unmix and despill
    al = np.maximum(alpha, 0.05)[..., None]
    fg = np.clip((a - (1 - al) * bg) / al, 0, 1)
    edge = (alpha < 0.999) | ~inner
    r, g, b = fg[..., 0], fg[..., 1], fg[..., 2]
    if is_cyan(bg):
        spill = np.where(edge, np.maximum(np.minimum(g - r, b - r), 0), 0)
        fg[..., 1] = g - spill
        fg[..., 2] = b - spill
    elif bg[1] > bg[0]:
        lim = np.maximum(r, b)
        fg[..., 1] = np.where(edge | (g > lim + 0.04), np.minimum(g, lim), g)
    else:
        spill = np.maximum(np.minimum(r - g, b - g), 0)
        spill = np.where(edge, spill, spill * 0.6)
        fg[..., 0] = r - spill
        fg[..., 2] = b - spill
    # bleed interior colour outward so filtering never picks up the key
    idx = ndi.distance_transform_edt(alpha < 0.5, return_distances=False, return_indices=True)
    bled = fg[idx[0], idx[1]]
    fg = np.where((alpha < 0.5)[..., None], bled, fg)
    return fg, alpha


def split(alpha, count):
    solid = alpha > 0.4
    lab, n = ndi.label(ndi.binary_dilation(solid, iterations=2))
    sizes = ndi.sum(solid, lab, range(1, n + 1))
    order = np.argsort(-sizes)
    seeds = [i + 1 for i in order[:count]]
    cents = {i: np.array(ndi.center_of_mass(lab == i)) for i in range(1, n + 1)}
    seeds.sort(key=lambda i: cents[i][1])
    owner = np.zeros_like(lab)
    for j, s in enumerate(seeds):
        owner[lab == s] = j + 1
    idx = ndi.distance_transform_edt(owner == 0, return_distances=False, return_indices=True)
    nearest = owner[idx[0], idx[1]]
    for i in range(1, n + 1):
        if i in seeds:
            continue
        m = lab == i
        votes = np.bincount(nearest[m], minlength=count + 1)
        owner[m] = votes.argmax()
    idx = ndi.distance_transform_edt(owner == 0, return_distances=False, return_indices=True)
    return owner[idx[0], idx[1]]


def split_grid(alpha, cols, rows):
    """Assign each connected piece to the grid cell holding its centroid."""
    H, W = alpha.shape
    lab, n = ndi.label(alpha > 0.3)
    owner = np.zeros_like(lab)
    for i, (cy, cx) in enumerate(ndi.center_of_mass(lab > 0, lab, range(1, n + 1))):
        owner[lab == i + 1] = int(cy * rows / H) * cols + int(cx * cols / W) + 1
    idx = ndi.distance_transform_edt(owner == 0, return_distances=False, return_indices=True)
    return owner[idx[0], idx[1]]


def glow_matte(a):
    """Light painted on black: brightness is coverage, colour is unpremultiplied."""
    peak = a.max(-1)
    alpha = np.clip((peak - 0.04) / 0.96, 0, 1)
    fg = np.clip(a / np.maximum(peak, 0.04)[..., None], 0, 1)
    return fg, alpha


def drop_strays(alpha):
    """Remove specks that spilled in from a neighbouring cell."""
    lab, n = ndi.label(ndi.binary_dilation(alpha > 0.05, iterations=6))
    if n < 2:
        return alpha
    mass = ndi.sum(alpha, lab, range(1, n + 1))
    keep = np.isin(lab, [i + 1 for i, m in enumerate(mass) if m > mass.max() * 0.02])
    return alpha * keep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sheet"); ap.add_argument("out"); ap.add_argument("count", type=int)
    ap.add_argument("--max", type=int, default=384)
    ap.add_argument("--lo", type=float, default=0.25); ap.add_argument("--hi", type=float, default=0.7)
    ap.add_argument("--names", default="")
    ap.add_argument("--shared", action="store_true", help="one scale for every sprite on the sheet")
    ap.add_argument("--grid", default="", help="COLSxROWS for multi-row sheets")
    ap.add_argument("--square", action="store_true", help="pad every sprite to a square")
    ap.add_argument("--glow", action="store_true", help="effects painted on black")
    args = ap.parse_args()
    a = np.asarray(Image.open(args.sheet).convert("RGB"), np.float32) / 255
    fg, alpha = glow_matte(a) if args.glow else matte(a, args.lo, args.hi)
    if args.glow:
        cols, rows = map(int, (args.grid or f"{args.count}x1").split("x"))
        yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
        owner = (yy * rows // a.shape[0]) * cols + xx * cols // a.shape[1] + 1
    else:
        owner = split_grid(alpha, *map(int, args.grid.split("x"))) if args.grid else split(alpha, args.count)
    if args.glow:
        alpha = sum(drop_strays(alpha * (owner == j + 1)) for j in range(args.count))
    boxes = []
    for j in range(args.count):
        ys, xs = np.where((owner == j + 1) & (alpha > 0.05))
        boxes.append((xs.min() - 4, ys.min() - 4, xs.max() + 5, ys.max() + 5))
    shared = max(max(b[2] - b[0], b[3] - b[1]) for b in boxes)
    names = args.names.split(",") if args.names else [str(j) for j in range(args.count)]
    for j, (x0, y0, x1, y1) in enumerate(boxes):
        if names[j] == "_":
            continue
        x0, y0 = max(x0, 0), max(y0, 0)
        al = alpha[y0:y1, x0:x1] * (owner[y0:y1, x0:x1] == j + 1)
        rgba = np.dstack([fg[y0:y1, x0:x1], al])
        im = Image.fromarray((rgba * 255 + 0.5).astype(np.uint8), "RGBA")
        if args.square:
            side = max(im.size)
            sq = Image.new("RGBA", (side, side)); sq.paste(im, ((side - im.width) // 2, (side - im.height) // 2)); im = sq
        s = min(1.0, args.max / (shared if args.shared else max(im.size)))
        if s < 1:
            im = im.convert("RGBa").resize((round(im.width * s), round(im.height * s)), Image.LANCZOS).convert("RGBA")
        path = f"{args.out}{names[j]}.webp"
        im.save(path, quality=92, method=4, exact=False)
        print(path, im.size)


if __name__ == "__main__":
    main()
