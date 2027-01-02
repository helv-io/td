#!/usr/bin/env python3
"""Build the modular map kit used by generated maps.

usage: kit.py texture_dir sprite_dir out_dir

texture_dir holds painted swatches named grass, meadow, road, dirt, stone,
water, cliff and woods. sprite_dir holds prop cutouts from cutout.py.

Writes into out_dir:
  terrain.webp  seamlessly tiling terrain swatches, one 512 px cell each
  auto.png      16 corner autotile transitions (marching squares), 4x4
  strips.webp   road and river cross sections that tile along their length
  props.webp    prop atlas
  winter.webp   snow, frozen earth, cold stone, ice and snowy woods, when
                texture_dir holds snow.jpg. Winter props are named w-<prop>.
  kit.json      manifest
Dev-only tool: needs numpy, scipy, pillow.
"""
import glob, json, math, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pack import skyline  # noqa: E402

N = 512
# target mean colour and contrast for each swatch, matched to Greenvale
SWATCH = {
    "grass": ((150, 138, 44), 0.8),
    "meadow": ((136, 134, 46), 0.85),
    "dirt": ((156, 116, 70), 0.7),
    "stone": ((176, 152, 112), 0.5),
    "water": ((62, 136, 142), 1.1),
    "cliff": ((112, 100, 78), 0.8),
    "woods": ((62, 70, 30), 1.1),
    "road": ((228, 174, 104), 1.0),
}
REPS = {"stone": 2, "cliff": 2}
# winter swatches: (source swatch, mean colour, contrast)
WINTER = {
    "grass": ("snow", (214, 224, 238), 0.8),
    "meadow": ("snow", (200, 213, 232), 0.9),
    "dirt": ("dirt", (150, 140, 140), 0.6),
    "stone": ("stone", (160, 166, 180), 0.5),
    "water": ("water", (110, 170, 205), 0.8),
    "cliff": ("cliff", (110, 118, 140), 0.8),
    "woods": ("woods", (120, 138, 165), 0.7),
}


def load(p):
    return np.asarray(Image.open(p).convert("RGB"), np.float32) / 255


def save(a, p, **kw):
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(p, **kw)


def resize(a, w, h):
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
    return np.asarray(im.resize((w, h), Image.LANCZOS), np.float32) / 255


def wnoise(n, sigma, seed, m=None):
    r = np.random.default_rng(seed).standard_normal((m or n, n))
    v = ndi.gaussian_filter(r, sigma, mode="wrap")
    return (v - v.mean()) / (v.std() + 1e-6)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def flatten(a, sigma=60):
    """Remove broad lighting drift so repeats do not show."""
    low = ndi.gaussian_filter(a, (sigma, sigma, 0), mode="reflect")
    return a - low + a.mean((0, 1))


def seamless(a, seed=0):
    """Blend the swatch with a half-offset copy along a noisy, variance
    preserving seam so opposite edges meet."""
    n = a.shape[0]
    b = np.roll(a, (n // 2, n // 2), (0, 1))
    t = np.abs(np.linspace(-1, 1, n))
    edge = np.maximum(t[None, :], t[:, None])
    w = sstep(0.62, 0.9, edge + wnoise(n, 10, seed) * 0.06)[..., None]
    w = np.maximum(w, sstep(0.9, 0.98, edge)[..., None])
    mu = a.mean((0, 1))
    mix = (a - mu) * (1 - w) + (b - mu) * w
    return mu + mix / np.sqrt((1 - w) ** 2 + w ** 2)


def grade(a, mean, contrast):
    mu = a.mean((0, 1))
    return np.array(mean, np.float32) / 255 + (a - mu) * contrast


def swatch(src, name, i):
    a = load(os.path.join(src, name + ".jpg"))
    reps = REPS.get(name, 1)
    k = N // reps
    a = seamless(flatten(resize(a, k, k), 60 / reps), i)
    a = np.tile(a, (reps, reps, 1))
    return np.clip(grade(a, *SWATCH[name]), 0, 1)


def load_k(src, name, i):
    a = resize(load(os.path.join(src, name + ".jpg")), N, N)
    return np.rot90(a, i % 4).copy()


def autotiles(T=128):
    """Corner transitions. Index bits: 1 top-left, 2 top-right, 4 bottom-left,
    8 bottom-right. Edge noise is periodic over one tile, so neighbours meet."""
    y, x = (np.mgrid[0:T, 0:T] + 0.5) / T
    nz = wnoise(T, 9, 3) * 0.16 + wnoise(T, 3, 4) * 0.07 + wnoise(T, 1.2, 5) * 0.03
    out = np.zeros((T * 4, T * 4), np.float32)
    sx, sy = sstep(0, 1, x), sstep(0, 1, y)
    for i in range(16):
        tl, tr, bl, br = [(i >> b) & 1 for b in range(4)]
        v = (tl * (1 - sx) + tr * sx) * (1 - sy) + (bl * (1 - sx) + br * sx) * sy
        # keep the noise off fully empty and fully solid ground
        k = np.sin(np.clip(v, 0, 1) * np.pi)
        m = sstep(0.40, 0.60, v + nz * k)
        out[(i // 4) * T:(i // 4 + 1) * T, (i % 4) * T:(i % 4 + 1) * T] = m
    return out


def strip(tex, kind, L=512, Wd=128):
    """A cross section running left to right. Rows run across the piece."""
    y, x = np.mgrid[0:Wd, 0:L].astype(np.float32)
    v = (y + 0.5) / Wd * 2 - 1
    along = wnoise(L, (6, 18), 11, Wd)
    fine = wnoise(L, (1.5, 10), 12, Wd)
    base = tex[:Wd, :L].copy()
    if kind == "road":
        wob = wnoise(L, (1, 14), 13, 8)[0] * 0.05 + wnoise(L, (1, 3), 14, 8)[0] * 0.025
        r = np.abs(v) + wob[None]
        alpha = sstep(0.86, 0.78, r)
        # cart ruts and a lighter crown
        rut = np.exp(-((np.abs(v + along * 0.03) - 0.36) ** 2) / 0.006)
        crown = np.exp(-(v ** 2) / 0.08)
        shade = 1.0 + 0.05 * crown - 0.07 * rut + 0.04 * fine - 0.13 * sstep(0.5, 0.85, r)
        col = base * shade[..., None]
        # scattered pebbles
        rng = np.random.default_rng(5)
        for _ in range(60):
            cx, cy, s = rng.integers(0, L), int(Wd / 2 + rng.choice([-1, 1]) * rng.uniform(0.1, 0.8) * Wd / 2), rng.uniform(1.2, 3.2)
            for dy in range(-4, 5):
                for dx in range(-5, 6):
                    d = math.hypot(dx / 1.3, dy) / s
                    if d < 1 and 0 <= cy + dy < Wd:
                        col[cy + dy, (cx + dx) % L] *= 1.12 - 0.35 * (dy / s + 0.3) if d < 0.8 else 0.8
        return np.dstack([col, alpha])
    wob = wnoise(L, (1, 20), 21, 8)[0] * 0.06
    r = np.abs(v) + wob[None]
    alpha = sstep(0.9, 0.84, r)
    deep = sstep(0.85, 0.2, r)
    streak = wnoise(L, (1.2, 16), 22, Wd)
    col = base * (1.15 - 0.38 * deep)[..., None] + (sstep(1.3, 2.4, streak) * 0.14)[..., None]
    col = col * (1 - deep[..., None] * np.array([0.25, 0.08, 0.0]))
    foam = sstep(0.72, 0.83, r) * sstep(0.9, 0.84, r) * sstep(0.3, 1.4, fine)
    col = col + foam[..., None] * 0.22
    return np.dstack([col, alpha])


def clean(im):
    """Pull leftover key colour out of the fringe and warm the sprite."""
    a = np.asarray(im.convert("RGBA"), np.float32) / 255
    rgb, al = a[..., :3], a[..., 3]
    solid = al > 0.5
    inner = ndi.binary_erosion(solid, iterations=4)
    if inner.any():
        r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        spill = np.clip(np.minimum(r, b) - g, 0, 1)
        fringe = ~inner
        fix = fringe & (spill > 0.02)
        idx = ndi.distance_transform_edt(~inner, return_distances=False, return_indices=True)
        near = rgb[idx[0], idx[1]]
        rgb = np.where(fix[..., None], near, rgb)
        al = np.where(fix, al * 0.8, al)
    return Image.fromarray((np.dstack([np.clip(rgb, 0, 1), al]) * 255 + 0.5).astype(np.uint8), "RGBA")


def main(tex_dir, spr_dir, out):
    os.makedirs(out, exist_ok=True)
    names = list(SWATCH)
    T = {n: swatch(tex_dir, n, i) for i, n in enumerate(names)}
    sheet = np.zeros((N * 2, N * 4, 3), np.float32)
    man = {"cell": N, "terrain": {}, "strips": {}, "props": {}}
    for i, n in enumerate(names):
        x, y = (i % 4) * N, (i // 4) * N
        sheet[y:y + N, x:x + N] = T[n]
        man["terrain"][n] = [x, y]
    save(sheet, os.path.join(out, "terrain.webp"), quality=86, method=6)

    if os.path.exists(os.path.join(tex_dir, "snow.jpg")):
        cold = np.zeros((N * 2, N * 4, 3), np.float32)
        man["winter"] = {}
        for i, (n, (src, mean, con)) in enumerate(WINTER.items()):
            a = seamless(flatten(load_k(tex_dir, src, i)), 20 + i)
            a = a.mean(-1, keepdims=True).repeat(3, -1) * 0.7 + a * 0.3
            x, y = (i % 4) * N, (i // 4) * N
            cold[y:y + N, x:x + N] = np.clip(grade(a, mean, con), 0, 1)
            man["winter"][n] = [x, y]
        save(cold, os.path.join(out, "winter.webp"), quality=84, method=6)

    m = autotiles()
    save(np.dstack([np.ones(m.shape + (3,)), m]), os.path.join(out, "auto.png"), optimize=True)
    man["auto"] = 128

    strips = np.vstack([strip(T["road"], "road"), strip(T["water"], "water")])
    save(strips, os.path.join(out, "strips.webp"), quality=90, method=6)
    man["strips"] = {"road": [0, 0, 512, 128], "water": [0, 128, 512, 128]}

    S = {}
    for f in sorted(glob.glob(os.path.join(spr_dir, "*"))):
        k = os.path.basename(f).rsplit(".", 1)[0]
        S[k] = clean(Image.open(f))
    W = 2048
    pos, used = skyline(S, W, 6)
    H = (used + 3) // 4 * 4
    atlas = Image.new("RGBA", (W, H))
    for k, (x, y) in pos.items():
        atlas.paste(S[k], (x, y))
        man["props"][k] = [x, y, S[k].width, S[k].height]
    atlas.save(os.path.join(out, "props.webp"), quality=88, method=6)
    json.dump(man, open(os.path.join(out, "kit.json"), "w"), separators=(",", ":"))
    for f in sorted(os.listdir(out)):
        print(f, os.path.getsize(os.path.join(out, f)))


if __name__ == "__main__":
    main(*sys.argv[1:4])
