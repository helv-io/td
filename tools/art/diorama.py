#!/usr/bin/env python3
"""Paint the ground of the compendium diorama from the map kit.

usage: diorama.py [kit_dir] [out_dir]

Writes ground-<region>.webp, the top of the tile seen from above, and
side-<region>.webp, the cut face of earth around it, for each region. Also
writes dio.json with the road the ground was painted along, which
web/diorama3.js follows. Tile coordinates run from -HALF to HALF, x to the
right and z toward the bottom of the image.
Dev-only tool: needs numpy, scipy, pillow.
"""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as ndi

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HALF = 4.0
N = 1024
ROAD = 0.78  # half width
GATE = (2.55, 0.0)
TOWER = (0.75, -2.15)


def road_z(x):
    """The road wanders in from the left and straightens before the gate."""
    k = np.clip((1.6 - np.asarray(x, float)) / 2.6, 0, 1)
    k = k * k * (3 - 2 * k)
    return k * (0.5 + 0.4 * np.sin((x + 1.2) * 0.7))


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(n, sigma, seed, m=None):
    r = np.random.default_rng(seed).standard_normal((m or n, n))
    v = ndi.gaussian_filter(r, sigma, mode="wrap")
    return (v - v.mean()) / (v.std() + 1e-6)


def load(kit, name, cells):
    im = np.asarray(Image.open(os.path.join(kit, name)).convert("RGB"), np.float32) / 255
    return {k: im[y:y + 512, x:x + 512] for k, (x, y) in cells.items()}


def tile(t, reps, shape=(N, N), off=(0, 0)):
    s = int(round(N / reps))
    im = Image.fromarray((t * 255).astype(np.uint8)).resize((s, s), Image.LANCZOS)
    a = np.asarray(im, np.float32) / 255
    a = np.tile(a, (shape[0] // s + 2, shape[1] // s + 2, 1))
    return a[off[1]:off[1] + shape[0], off[0]:off[0] + shape[1]]


def mix(a, b, k):
    return a + (b - a) * k[..., None]


REGIONS = {
    "vale": dict(seed=3, grass=(0.93, 1.04, 0.92), road=(1, 1, 1), bits=[(1, 0.95, 0.8), (1, 0.82, 0.25), (0.75, 0.6, 0.95), (0.95, 0.45, 0.4)], tuft=(0.42, 0.52, 0.16), earth=(0.42, 0.29, 0.18), lip=(0.45, 0.55, 0.16)),
    "ridge": dict(seed=8, grass=(1.1, 0.9, 0.78), road=(1.0, 0.93, 0.88), bits=[(0.85, 0.3, 0.12), (0.95, 0.55, 0.15), (0.7, 0.2, 0.1), (0.95, 0.72, 0.25)], tuft=(0.55, 0.45, 0.15), earth=(0.4, 0.27, 0.2), lip=(0.6, 0.45, 0.15)),
    "mere": dict(seed=5, grass=(1, 1, 1), road=(1, 1, 1), bits=[], tuft=(0.45, 0.5, 0.5), earth=(0.36, 0.36, 0.42), lip=(0.93, 0.96, 1.0), snow=True),
}


def ground(name, R, T, S, strip):
    snow = R.get("snow", False)
    seed = R["seed"]
    rng = np.random.default_rng(seed)
    c = (np.arange(N) + 0.5) / N * 2 * HALF - HALF
    X, Z = np.meshgrid(c, c)
    n1, n2, n3 = noise(N, 70, seed), noise(N, 22, seed + 1), noise(N, 4, seed + 2)

    g1, g2 = tile(T["grass"], 2.5), tile(T["meadow"], 2.5, off=(90, 40))
    col = mix(g1, g2, sstep(-0.6, 0.6, n1))
    col = col * (1 + 0.06 * n1 + 0.04 * n2)[..., None] * np.array(R["grass"])
    if snow:
        col = col * np.array([0.97, 0.98, 1.02]) + np.array([-0.03, -0.01, 0.02]) * n2[..., None]
    dirt = tile(T["dirt"], 3)
    woods = tile(T["woods"], 2.5)
    stone = tile(T["stone"], 3 if not snow else 4)

    # distance to the road centre line
    xs = np.linspace(-HALF - 1, GATE[0] + 0.6, 400)
    pts = np.stack([xs, road_z(xs)], 1)
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    from scipy.spatial import cKDTree
    d, i = cKDTree(pts).query(np.stack([X.ravel(), Z.ravel()], 1))
    d, i = d.reshape(N, N), i.reshape(N, N)
    side = np.sign(Z - pts[i, 1])
    along = seg[i]

    # shaded floor under the trees at the back
    grove = sstep(-1.2, -2.6, Z + n2 * 0.3) * sstep(0.6, -0.8, X) + sstep(2.6, 3.6, np.hypot(X, Z) + n2 * 0.25) * 0.7
    col = mix(col, woods * (1.25 if not snow else 1.1) * np.array(R["grass"]), np.clip(grove, 0, 1) * (0.55 if not snow else 0.35))
    # worn patches
    patch = sstep(1.0, 1.8, n2 + n3 * 0.3) * sstep(2.4, 1.2, d)
    col = mix(col, dirt, patch * (0.5 if not snow else 0.25))

    # trodden earth around the tower
    td = np.hypot(X - TOWER[0], Z - TOWER[1]) + n3 * 0.05 + n2 * 0.08
    col = mix(col, dirt * 0.95, sstep(1.15, 0.8, td) * 0.8)
    col = mix(col, stone * 1.05, sstep(0.85, 0.7, td) * 0.9)

    e = d + n3 * 0.025 + n2 * 0.04
    col = mix(col, dirt * 1.05, sstep(ROAD + 0.4, ROAD, e + n3 * 0.08) * (0.45 if not snow else 0.3))
    col = col * (1 - 0.25 * sstep(ROAD + 0.06, ROAD - 0.08, e))[..., None]
    # the road surface: the broad swatch, with the ruts of the strip over it
    surf = tile(S["road"], 2.2) * (1 + 0.04 * n2)[..., None]
    v = np.clip((side * d / ROAD * 0.5 + 0.5) * strip.shape[0], 0, strip.shape[0] - 1).astype(int)
    u = (along * 150).astype(int) % strip.shape[1]
    st = strip[v, u]
    surf = mix(surf, st[..., :3], st[..., 3] * 0.65)
    # pebbled grain from the dirt swatch
    grain = dirt.mean(-1, keepdims=True)
    surf = surf * (1 + (grain - grain.mean()) * (0.5 if snow else 0.9))
    surf = surf * (1 - 0.16 * sstep(ROAD * 0.55, ROAD, e))[..., None] * np.array(R["road"])
    if snow:
        l = surf.mean(-1, keepdims=True)
        surf = (surf * 0.6 + l * 0.4) * np.array([0.98, 0.92, 0.97])
        surf = mix(surf, np.array([0.88, 0.91, 0.96]), sstep(ROAD * 0.62, ROAD * 0.95, e + n3 * 0.1) * 0.75)
    a = sstep(ROAD + 0.02, ROAD - 0.1, e + n3 * 0.04)
    col = mix(col, surf, a)
    # cobbles before the gate
    apron = np.hypot((X - GATE[0]) / 1.5, (Z - GATE[1]) / 1.25) + n3 * 0.06 + n2 * 0.08
    col = mix(col, dirt * 0.95, sstep(1.25, 1.0, apron) * 0.6)
    col = mix(col, mix(stone, surf, np.full_like(apron, 0.25)) * np.array([1.08, 1.03, 0.98]), sstep(1.05, 0.9, apron) * 0.9)

    im = Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8)).convert("RGBA")
    over = Image.new("RGBA", (N * 2, N * 2))
    dr = ImageDraw.Draw(over)
    px = lambda x, z: ((x + HALF) / (2 * HALF) * N * 2, (z + HALF) / (2 * HALF) * N * 2)
    dist = lambda x, z: d[int(np.clip((z + HALF) / (2 * HALF) * N, 0, N - 1)), int(np.clip((x + HALF) / (2 * HALF) * N, 0, N - 1))]
    rgb = lambda c, k=1, al=255: tuple(int(np.clip(v * k, 0, 1) * 255) for v in c) + (al,)

    def pebble(x, z, r, base):
        X0, Y0 = px(x, z)
        w, h = r * rng.uniform(0.9, 1.4), r * rng.uniform(0.7, 1.0)
        dr.ellipse([X0 - w + 3, Y0 - h + 5, X0 + w + 3, Y0 + h + 5], fill=(40, 25, 10, 90))
        dr.ellipse([X0 - w, Y0 - h, X0 + w, Y0 + h], fill=rgb(base, 0.72))
        dr.ellipse([X0 - w * 0.85, Y0 - h * 0.9, X0 + w * 0.7, Y0 + h * 0.6], fill=rgb(base, 1.0))
        dr.ellipse([X0 - w * 0.6, Y0 - h * 0.7, X0 + w * 0.1, Y0 - h * 0.05], fill=rgb(base, 1.18, 200))

    stone_c = (0.66, 0.64, 0.66) if snow else (0.76, 0.62, 0.45)
    for _ in range(90):
        k = rng.integers(0, 300)
        x, z = pts[k]
        off = rng.choice([-1, 1]) * (ROAD * rng.uniform(0.75, 1.08) if rng.random() < 0.75 else ROAD * rng.uniform(0, 0.7))
        if x > GATE[0] - 1.5: continue
        pebble(x, z + off, rng.uniform(4, 10), tuple(np.array(stone_c) * rng.uniform(0.85, 1.1)))

    def tuft(x, z, s=1.0):
        X0, Y0 = px(x, z)
        base = np.array(R["tuft"]) * rng.uniform(0.85, 1.2)
        for _ in range(7):
            ang = rng.uniform(-1.1, 1.1) - math.pi / 2
            L = rng.uniform(16, 34) * s
            bx = X0 + rng.uniform(-8, 8)
            tip = (bx + math.cos(ang) * L, Y0 + math.sin(ang) * L)
            dr.polygon([(bx - 4, Y0), (bx + 4, Y0), tip], fill=rgb(base, rng.uniform(0.7, 1.35), 230))

    for _ in range(60 if snow else 260):
        x, z = rng.uniform(-HALF, HALF, 2)
        if dist(x, z) < ROAD + 0.08 or math.hypot(x - TOWER[0], z - TOWER[1]) < 1.0 or x > GATE[0] - 0.8 and abs(z) < 2: continue
        tuft(x, z, rng.uniform(0.7, 1.3))
    if R["bits"]:
        leaf = name == "ridge"
        for _ in range(40 if leaf else 26):
            cx, cz = rng.uniform(-HALF, HALF, 2)
            base = R["bits"][rng.integers(len(R["bits"]))]
            for _ in range(rng.integers(5, 14)):
                x, z = cx + rng.normal(0, 0.35 if leaf else 0.18), cz + rng.normal(0, 0.35 if leaf else 0.18)
                if dist(x, z) < (0.3 if leaf else ROAD + 0.15) or math.hypot(x - TOWER[0], z - TOWER[1]) < 1.0: continue
                X0, Y0 = px(x, z)
                cc = R["bits"][rng.integers(len(R["bits"]))] if leaf else base
                if leaf:
                    ang, L = rng.uniform(0, 6.28), rng.uniform(9, 15)
                    ca, sa = math.cos(ang), math.sin(ang)
                    P = lambda u, v: (X0 + ca * u * L - sa * v * L, Y0 + sa * u * L + ca * v * L)
                    dr.polygon([P(-1, 0), P(0, -0.55), P(1, 0), P(0, 0.55)], fill=rgb(cc, rng.uniform(0.8, 1.1), 235))
                    dr.line([P(-1, 0), P(1, 0)], fill=rgb(cc, 0.65, 200), width=2)
                else:
                    r = rng.uniform(5, 8)
                    dr.ellipse([X0 - r + 2, Y0 - r + 4, X0 + r + 2, Y0 + r + 4], fill=(30, 40, 10, 90))
                    for q in range(5):
                        ox, oy = math.cos(q * 1.2566) * r * 0.6, math.sin(q * 1.2566) * r * 0.6
                        dr.ellipse([X0 + ox - r * 0.5, Y0 + oy - r * 0.5, X0 + ox + r * 0.5, Y0 + oy + r * 0.5], fill=rgb(cc))
                    dr.ellipse([X0 - r * 0.35, Y0 - r * 0.35, X0 + r * 0.35, Y0 + r * 0.35], fill=(240, 170, 40, 255))
    over = over.resize((N, N), Image.LANCZOS)
    return Image.alpha_composite(im, over).convert("RGB")


def side(R, T):
    """A band that wraps around the tile: turf lip, earth, then rock."""
    W, H = 1024, 512
    seed = R["seed"] + 20
    rock = tile(T["cliff"], 2, (H, W))
    dirt = tile(T["dirt"], 3, (H, W))
    v = np.linspace(0, 1, H)[:, None] * np.ones((1, W))
    n1, n2 = noise(W, 14, seed, H), noise(W, 3, seed + 1, H)
    earth = dirt / dirt.mean((0, 1)) * np.array(R["earth"])
    strata = 1 + 0.1 * np.sin(v * 40 + n1 * 1.5)
    col = earth * strata[..., None]
    rk = rock / rock.mean((0, 1)) * np.array(R["earth"]) * 1.15
    rk = rk * 0.5 + rock * 0.6
    col = mix(col, rk, sstep(0.3, 0.42, v + n1 * 0.05))
    lip = sstep(0.13, 0.1, v + n1 * 0.03 + n2 * 0.015)
    turf = tile(T["grass"], 4, (H, W))
    turf = turf / turf.mean((0, 1)) * np.array(R["lip"])
    col = col * (1 - 0.4 * sstep(0.2, 0.12, v + n1 * 0.03))[..., None]
    col = mix(col, turf, lip)
    col = col * (1 - 0.45 * sstep(0.3, 1.0, v))[..., None]
    return Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8))


def main():
    kit = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "web/assets/v3/kit")
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "web/assets/v3/dio")
    os.makedirs(out, exist_ok=True)
    man = json.load(open(os.path.join(kit, "kit.json")))
    S, Wt = load(kit, "terrain.webp", man["terrain"]), load(kit, "winter.webp", man["winter"])
    x, y, w, h = man["strips"]["road"]
    strip = np.asarray(Image.open(os.path.join(kit, "strips.webp")).convert("RGBA"), np.float32)[y:y + h, x:x + w] / 255
    for name, R in REGIONS.items():
        T = Wt if R.get("snow") else S
        ground(name, R, T, S, strip).save(os.path.join(out, f"ground-{name}.webp"), quality=86, method=6)
        side(R, T).save(os.path.join(out, f"side-{name}.webp"), quality=82, method=6)
    xs = np.linspace(-HALF - 1, GATE[0], 48)
    json.dump({"half": HALF, "road": ROAD, "gate": GATE, "tower": TOWER,
               "path": [[round(float(x), 3), round(float(road_z(x)), 3)] for x in xs]}, open(os.path.join(out, "dio.json"), "w"), separators=(",", ":"))


if __name__ == "__main__":
    main()
