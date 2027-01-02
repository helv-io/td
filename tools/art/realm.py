#!/usr/bin/env python3
"""Raise the 3D overworld from the painted map.

usage: realm.py [out_dir] [--debug dir]

Reads web/assets/v3/realm/world.webp and the terrain of the map kit, and
writes into web/assets/v3/realm/:
  land.webp    the ground seen from above, without light or shadow
  cliffs.webp  rock for steep faces and the water's surface, side by side
  relief.bin   heights, masks (water, snow, rock, flow) and the scenery
               standing on the land, read by web/mapview3.js

Features are placed in pixels of the 1280x720 painting. The world keeps x
and stretches depth by DEPTH, as web/mapview3.js does.
Dev-only tool: needs numpy, scipy, opencv, pillow.
"""
import json, math, os, struct, sys
import numpy as np
import cv2
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.dont_write_bytecode = True
import campdefs  # noqa: E402

DEPTH = 1.25
X0, Z0, X1, Z1 = -280, -360, 1560, 1280
CELL = 10
TEX = 0.8  # texels per world unit
rng = np.random.default_rng(7)


def W(p):
    return (p[0], p[1] * DEPTH)


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    t = np.asarray(t)
    if t.ndim == 2 and (np.ndim(a) == 3 or np.ndim(b) == 3 or np.ndim(a) == 1):
        t = t[..., None]
    return a + (b - a) * t


def rgb(h):
    return np.array([(h >> 16) & 255, (h >> 8) & 255, h & 255], np.float32) / 255


def spline(pts, n=8):
    P = np.asarray(pts, float)
    out = []
    for k in range(len(P) - 1):
        a, b, c, d = P[max(0, k - 1)], P[k], P[k + 1], P[min(len(P) - 1, k + 2)]
        for j in range(n):
            t = j / n
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    out.append(P[-1])
    return np.array(out)


def dense(P, step=2.0):
    seg = np.hypot(*np.diff(P[:, :2], axis=0).T)
    u = np.concatenate([[0], np.cumsum(seg)])
    s = np.linspace(0, u[-1], max(2, int(u[-1] / step)))
    return np.stack([np.interp(s, u, P[:, k]) for k in range(P.shape[1])], 1), s


def to_world(pts):
    P = np.array(pts, float)
    P[:, 1] *= DEPTH
    return P


# ---------------------------------------------------------------- geography
SITES = [tuple(s["at"]) for s in campdefs.STAGES] + [tuple(campdefs.LEGEND_AT)]
road = [SITES[0]]
for i, r in enumerate(campdefs.ROAD):
    road += [tuple(p) for p in r] + [SITES[i + 1]]
ROAD_IN = [(40, 1100), (70, 900), (85, 760), (110, 690), (140, 630), (168, 590), SITES[0]]
ROAD_OUT = [SITES[11], (1092, 240), (1112, 222), (1118, 205)]
LEGEND_WAY = [(1040, 588), (1052, 606), (1060, 630), SITES[12]]

WEST = [(100, 70, 6), (94, 105, 10), (88, 140, 13), (62, 172, 14), (46, 202, 15), (78, 232, 15), (86, 264, 15),
        (56, 300, 16), (50, 336, 17), (74, 372, 17), (58, 412, 18), (22, 450, 19), (28, 488, 20), (78, 520, 20), (104, 560, 20),
        (92, 610, 22), (52, 660, 24), (22, 720, 26), (10, 820, 34), (40, 950, 50), (60, 1150, 60)]
GORGE = [(640, 95, 6), (640, 120, 9), (640, 150, 10), (655, 190, 11), (680, 228, 12), (700, 268, 12), (708, 310, 13), (700, 370, 14),
         (672, 420, 15), (664, 455, 15), (676, 500, 15), (668, 545, 15), (664, 600, 17), (656, 650, 19), (668, 720, 21), (690, 850, 24), (670, 1150, 28)]
LAKE = (1122, 346, 100, 50)
POND = (985, 196, 34, 13)  # the frozen reach below the northern wood
LAKE_Y = 20.0

FIELDS = [  # wheat, as polygons
    [(232, 318), (290, 290), (370, 276), (440, 282), (462, 312), (430, 350), (400, 366), (340, 346), (270, 340)],
    [(180, 640), (230, 600), (300, 578), (370, 576), (410, 610), (390, 650), (320, 690), (270, 730), (230, 720), (210, 680)],
    [(-230, 330), (-150, 300), (-80, 340), (-100, 400), (-190, 420)],
]

# Landmarks: kind, x, y, scale, heading in degrees (0 faces south), clearing.
# Scale 1 is UNIT world units per model unit.
UNIT = 30.0
MARKS = [
    ("castle", 272, 218, 1.12, -6, 80),
    ("castle", 812, 496, 1.08, -8, 78),
    ("citadel", 1128, 214, 1.2, -22, 96),
    ("watch", 146, 458, 1.3, 10, 28),
    ("cottage", 200, 482, 0.85, -15, 28),
    ("house", 112, 482, 0.7, 25, 22),
    ("mill", 275, 455, 1.2, 12, 34),
    ("cottage", 150, 272, 0.75, 20, 26),
    ("mine", 795, 268, 1.15, -12, 46),
    ("cragrock", 778, 170, 1.25, 0, 40), ("crag", 748, 190, 1.0, 30, 26), ("mossrocks", 815, 196, 1.0, 0, 20),
    ("forge", 880, 330, 0.7, -30, 26),
    ("menhirs", 1062, 660, 1.15, 0, 62),
    ("barrow", 1262, 420, 0.9, -40, 34),
    ("cave", 492, 440, 0.6, -50, 28),
    ("cabin", 1250, 300, 0.7, -30, 26),
    ("well", 240, 512, 0.9, 0, 12),
    ("hay", 318, 470, 1.0, 0, 12), ("hay", 338, 478, 0.8, 40, 10), ("hay", 214, 612, 0.9, 0, 10),
    ("cart", 300, 488, 0.9, 60, 12),
    ("barrels", 214, 500, 0.8, 0, 8),
    ("sign", 236, 578, 1.0, 10, 6),
    ("banner", 222, 232, 1.2, 0, 6), ("banner", 326, 230, 1.2, 0, 6),
    ("banner", 762, 512, 1.2, 0, 6), ("banner", 856, 508, 1.2, 0, 6),
    ("ruin", 486, 392, 0.9, 20, 22),
    ("brazier", 1062, 222, 1.4, 0, 8), ("brazier", 1135, 250, 1.4, 0, 8),
    ("brazier", 1022, 622, 1.2, 0, 8), ("brazier", 1100, 622, 1.2, 0, 8),
    ("furnace", 742, 300, 1.0, -20, 18),
    ("woodpile", 1222, 318, 1.0, 30, 10),
    # beyond the painted country
    ("house", -120, 520, 0.8, 30, 26), ("cottage", -170, 560, 0.8, 10, 26), ("mill", -60, 250, 1.0, 20, 30),
    ("farm", 180, 830, 0.9, 10, 46), ("cottage", 270, 800, 0.8, -10, 26),
    ("cabin", 1380, 520, 0.8, -30, 26), ("turret", 520, 820, 1.0, 0, 24),
]
CRYSTALS = [(945, 622, 1.9), (968, 640, 1.2), (1180, 640, 2.0), (1150, 672, 1.4), (1228, 560, 1.7), (1205, 585, 1.1), (1050, 500, 1.3),
            (1062, 506, 0.9), (918, 272, 1.4), (934, 392, 1.2), (1150, 262, 1.2), (1222, 222, 1.3), (1262, 690, 1.6), (990, 760, 1.6), (1330, 600, 1.8)]
RUNS = [("fence", [(250, 470), (262, 500), (300, 512)]), ("fence", [(420, 372), (452, 350), (470, 318)]),
        ("drywall", [(330, 236), (380, 248), (420, 244)]), ("palisade", [(840, 290), (870, 280)])]

# Woods: x, y, rx, ry, density.
WOODS = [
    (110, 130, 170, 60, 1.0), (30, 240, 45, 80, 0.9), (125, 205, 35, 25, 0.8), (390, 140, 100, 60, 1.0), (430, 205, 45, 25, 0.8),
    (25, 560, 50, 80, 1.0), (15, 400, 25, 40, 0.7), (112, 395, 22, 22, 0.6), (365, 495, 45, 22, 0.8), (432, 580, 40, 40, 1.0),
    (165, 705, 55, 35, 1.0), (370, 705, 90, 40, 1.0), (455, 395, 30, 50, 0.8),
    (505, 140, 60, 55, 1.0), (525, 300, 45, 40, 1.0), (478, 520, 40, 38, 1.0), (480, 655, 70, 55, 1.0), (600, 100, 90, 40, 1.0),
    (710, 95, 70, 35, 0.9), (860, 150, 40, 55, 1.0), (860, 250, 25, 25, 0.8), (770, 365, 40, 35, 1.0), (900, 400, 25, 40, 0.9),
    (560, 690, 45, 40, 0.9), (790, 660, 40, 30, 0.6), (880, 600, 25, 25, 0.6),
    (950, 140, 80, 50, 1.0), (930, 235, 30, 35, 0.9), (1260, 240, 50, 60, 1.0), (1270, 400, 30, 80, 0.9), (975, 505, 30, 26, 0.9),
    (1245, 650, 50, 70, 1.0), (930, 700, 35, 35, 0.7), (1150, 770, 120, 35, 0.8),
]
# Hero trees standing apart: kind, x, y, scale.
GROVES = [("oak", 108, 318, 1.25), ("oak2", 395, 200, 1.2), ("maple2", 520, 310, 1.4), ("maple", 505, 170, 1.4), ("maple2", 500, 560, 1.2),
          ("maple", 470, 640, 1.4), ("maple2", 850, 175, 1.3), ("maple", 755, 380, 1.3), ("maple3", 720, 130, 1.2), ("oak", 430, 600, 1.2),
          ("snowpine", 940, 245, 1.3), ("snowpine", 985, 505, 1.2), ("snowpine2", 1180, 250, 1.1), ("oak2", 160, 700, 1.3)]


# ---------------------------------------------------------------- grids
GW, GH = (X1 - X0) // CELL + 1, (Z1 - Z0) // CELL + 1
gx, gz = np.meshgrid(X0 + np.arange(GW) * CELL, Z0 + np.arange(GH) * CELL)
gx, gz = gx.astype(np.float32), gz.astype(np.float32)


def noise(shape, scale, seed, octaves=4):
    """Fractal value noise in 0..1; `scale` is the size of a feature in samples."""
    r = np.random.default_rng(seed)
    out = np.zeros(shape, np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        s = max(1.0, scale / 2 ** o)
        n = (int(shape[0] / s) + 4, int(shape[1] / s) + 4)
        g = r.random(n).astype(np.float32)
        z = cv2.resize(g, (int(n[1] * s), int(n[0] * s)), interpolation=cv2.INTER_CUBIC)[:shape[0], :shape[1]]
        out += z * amp
        tot += amp
        amp *= 0.5
    return np.clip(out / tot, 0, 1)


def dist_to(P, x, z):
    D, u = dense(P)
    d, i = cKDTree(D[:, :2]).query(np.stack([x.ravel(), z.ravel()], 1))
    return d.reshape(x.shape).astype(np.float32), i.reshape(x.shape), D, u


def poly_mask(poly, x0, z0, w, h, k):
    m = np.zeros((h, w), np.uint8)
    P = ((to_world(poly) - [x0, z0]) * k).astype(np.int32)
    cv2.fillPoly(m, [P], 255)
    return m.astype(np.float32) / 255


def sample(G, x, z):
    return ndi.map_coordinates(G, [(np.asarray(z) - Z0) / CELL, (np.asarray(x) - X0) / CELL], order=1, mode="nearest")


def at(G, x, z):
    fx, fz = np.clip((x - X0) / CELL, 0, GW - 1.001), np.clip((z - Z0) / CELL, 0, GH - 1.001)
    i, j = int(fx), int(fz)
    u, v = fx - i, fz - j
    return float((G[j, i] * (1 - u) + G[j, i + 1] * u) * (1 - v) + (G[j + 1, i] * (1 - u) + G[j + 1, i + 1] * u) * v)


# ---------------------------------------------------------------- the painting
paint = np.asarray(Image.open(os.path.join(ROOT, "web/assets/v3/realm/world.webp")).convert("RGB").resize((1280, 720), Image.LANCZOS), np.float32) / 255
hsv = cv2.cvtColor(paint, cv2.COLOR_RGB2HSV)
H_, S_, V_ = hsv[..., 0], hsv[..., 1], hsv[..., 2]
py, px = np.mgrid[0:720, 0:1280].astype(np.float32)


def onto(img, x, z, shift=0.0):
    """Samples a painting-space image at world points, mirrored past its edges."""
    mx = np.abs(x)
    mx = np.where(mx > 1279, 2558 - mx, mx)
    my = z / DEPTH - shift
    my = np.where(my < 110, 220 - my, my)
    my = np.where(my > 719, 1438 - my, my)
    my = np.clip(my, 0, 719)
    return cv2.remap(img, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


# ---------------------------------------------------------------- relief
n1, n2, n3 = noise((GH, GW), 40, 1), noise((GH, GW), 14, 2), noise((GH, GW), 6, 3, 3)
my = gz / DEPTH

full_road = np.concatenate([spline(to_world(ROAD_IN))[:-1], spline(to_world(road)), spline(to_world(ROAD_OUT))[1:]])
d_road, i_road, RD, RU = dist_to(full_road, gx, gz)
d_way, *_ = dist_to(spline(to_world(LEGEND_WAY)), gx, gz)

# regions
edge_w = 470 + 18 * np.sin(my / 90) + (n2 - 0.5) * 50
edge_e = 905 + 30 * np.sin(my / 70 + 1) + (n2 - 0.5) * 50 - 30 * ss(250, 120, my)
ridge = ss(edge_w - 30, edge_w + 70, gx) * (1 - ss(edge_e - 90, edge_e + 40, gx))
autumn = ss(edge_w - 45, edge_w + 20, gx) * (1 - ss(edge_e - 10, edge_e + 30, gx))
# snow follows the painting where it can be read
snowy = ((S_ < 0.32) & (V_ > 0.55) & (px > 820)).astype(np.float32)
snowy = ndi.gaussian_filter(snowy, 14)
snow_p = onto(snowy, gx, gz, 10)
inside = ss(-60, 20, gx) * ss(1340, 1260, gx) * ss(80, 140, my) * ss(760, 700, my)
snow = np.clip(mix(ss(edge_e - 15, edge_e + 35, gx), np.maximum(ss(0.15, 0.5, snow_p), ss(edge_e + 10, edge_e + 60, gx)) * ss(edge_e - 70, edge_e - 20, gx), inside), 0, 1)

# the lie of the land
h = 12 + (n1 - 0.5) * 22 + (n2 - 0.5) * 6
h = h + ss(300, 0, my) * 10
# the ridge climbs in two terraces
terr = ss(0.15, 0.4, ridge + (n3 - 0.5) * 0.12) * 0.45 + ss(0.55, 0.8, ridge + (n3 - 0.5) * 0.12) * 0.55
mere = ss(edge_e - 90, edge_e + 40, gx)
h = h * (1 - mere) + (LAKE_Y + 9 + (n1 - 0.5) * 14 + (n2 - 0.5) * 4) * mere
h = h + terr * (40 + (n1 - 0.5) * 20)
# the crag above the mine
crag = np.exp(-(((gx - 775) / 70) ** 2 + ((my - 150) / 55) ** 2))
h = h + ss(0.1, 0.8, crag + (n3 - 0.5) * 0.2) * 14
# a shelf for the mine's cliff
shelf = np.exp(-(((gx - 790) / 75) ** 2 + ((my - 215) / 40) ** 2))
h = h + ss(0.25, 0.6, shelf) * 22

# foothills along the north; the peaks themselves are meshes
foot = 90 + 20 * np.sin(gx / 130) + (n2 - 0.5) * 40 - 40 * ss(300, 0, gx)
north = ss(foot + 30, foot - 200, my)
ridged = 1 - np.abs(noise((GH, GW), 22, 11, 5) * 2 - 1)
h = h + north * (30 + 40 * n1) + north * ridged * 30
PEAKS = []  # x, y, radius, height
pr_ = np.random.default_rng(3)
# the summits of the painting, then a farther range
for x, y, r, ht in [(180, -10, 120, 110), (370, -40, 150, 190), (545, -30, 140, 180), (690, -50, 160, 230), (800, -10, 110, 140),
                    (1000, -50, 170, 260), (1260, -30, 150, 200), (1400, 20, 150, 190), (20, -60, 130, 100), (-160, -40, 140, 110),
                    (470, 30, 80, 80), (900, 20, 80, 90), (270, 30, 80, 70), (620, 30, 70, 70)]:
    PEAKS.append((x, y, r, ht))
x = X0 - 100
while x < X1 + 150:
    PEAKS.append((x, -190 + pr_.uniform(-30, 30), pr_.uniform(170, 230), pr_.uniform(200, 300) * (0.7 + 0.4 * float(ss(-100, 1000, x)))))
    x += pr_.uniform(200, 280)
# hills closing the far sides
h = h + ss(1360, 1600, gx) * (40 + 60 * ridged) + ss(-180, -330, gx) * 30 * n1

# keep the road gentle: smooth the ground it runs over
soft = ndi.gaussian_filter(h, 7)
road_h = ndi.gaussian_filter1d(sample(soft, RD[:, 0], RD[:, 1]), 18, mode="nearest")
near = ss(70, 18, d_road)
h = mix(h, road_h[i_road], near)

# level pads under landmarks and sites
def pad(x, z, r, level=None, soft_=30):
    global h
    d = np.hypot(gx - x, gz - z)
    lv = at(soft, x, z) if level is None else level
    h = mix(h, lv, ss(r + soft_, r, d))
    return lv


def body(k, x, z, s, yaw):
    back = {"castle": 1.6, "citadel": 1.6, "mine": 1.2, "cave": 1.2, "camp": 1.0}.get(k, 0) * UNIT * s
    a = math.radians(yaw)
    return x - math.sin(a) * back, z - math.cos(a) * back


levels = {}
for i, s in enumerate(SITES):
    x, z = W(s)
    levels[i] = at(h, x, z)
for k, x, y, s, yaw, r in MARKS:
    if r >= 40:
        bx, bz = body(k, *W((x, y)), s, yaw)
        near_site = min(range(len(SITES)), key=lambda i: math.hypot(SITES[i][0] - x, SITES[i][1] - y))
        lv = levels[near_site] + 3 if k in ("castle", "citadel", "menhirs") else at(h, *W((x, y)))
        if k == "mine":
            pad(*W((x, y + 14)), 22, lv, 14)
        else:
            pad(bx, bz, r * 0.75, lv, 34)
for i, s in enumerate(SITES):
    pad(*W(s), 26, levels[i], 26)

# water
def river(pts):
    P = spline(to_world(pts), 8)
    d, i, D, u = dist_to(P, gx, gz)
    return d - D[i, 2], d, D, u, i


w_west, _, WD, WU, _ = river(WEST)
w_gorge, g_mid, GD, GU, gi = river(GORGE)
lx, lz = W(LAKE[:2])
ang = np.arctan2(gz - lz, gx - lx)
wob = 1 + 0.13 * np.sin(ang * 2 + 0.6) + 0.1 * np.sin(ang * 3 + 1) + 0.06 * np.sin(ang * 7) + (n2 - 0.5) * 0.5
w_lake = (np.hypot((gx - lx) / (LAKE[2] * wob), (gz - lz) / (LAKE[3] * DEPTH * wob)) - 1) * LAKE[3] * DEPTH
w_lake = np.maximum(w_lake, 26 - d_road)
qx, qz = W(POND[:2])
w_pond = (np.hypot((gx - qx) / POND[2], (gz - qz) / (POND[3] * DEPTH)) - 1) * 16
w_lake = np.minimum(w_lake, w_pond)

level = h.copy()
# the bridge over the gorge
cross_i = int(np.argmin(cKDTree(GD[:, :2]).query(RD[:, :2])[0]))
bx, bz = RD[cross_i, :2]
a_, b_ = RD[cross_i - 20, :2], RD[cross_i + 20, :2]
bdir = (b_ - a_) / np.hypot(*(b_ - a_))
BLEN = 140.0
by = float(max(road_h[cross_i - 33], road_h[cross_i + 33]))

e = w_west + (n3 - 0.5) * 6
h = np.minimum(h, -9 * ss(4, -16, e) + (h) * ss(-4, 26 + np.minimum(np.maximum(h - 10, 0), 40) * 1.0, e))
# the gorge: sheer walls, wider in the south
gw = g_mid - (24 + 14 * ss(420, 700, my)) + (n3 - 0.5) * 12
wall = ss(-4, 14, gw) * 0.8 + ss(14, 30, gw) * 0.2
cut = -10 * ss(6, -12, w_gorge) + 5 * ss(0, 10, w_gorge)
h = np.minimum(h, cut + (h - cut) * wall)
# abutments
al = (gx - bx) * bdir[0] + (gz - bz) * bdir[1]
sd = np.abs(-(gx - bx) * bdir[1] + (gz - bz) * bdir[0])
ab = ss(BLEN / 2 - 22, BLEN / 2 - 4, np.abs(al)) * ss(BLEN / 2 + 50, BLEN / 2 + 10, np.abs(al)) * ss(40, 18, sd)
h = mix(h, np.maximum(h, by - 1), ab)
e = w_lake + (n3 - 0.5) * 5
h = np.minimum(h, LAKE_Y - 10 * ss(2, -16, e) + (h - LAKE_Y) * ss(-2, 16, e))

wlevel = np.where(gx > 900, LAKE_Y, 0.0).astype(np.float32)
wet = np.minimum(np.minimum(w_west, w_gorge), w_lake)
depth = np.clip((wlevel - h) / 10, 0, 1)
depth[wet > 30] = 0

dz_, dx_ = np.gradient(h, CELL)
slope = np.hypot(dx_, dz_)
rock = np.clip(ss(0.6, 1.2, slope) + ss(110, 170, h) * 0.6, 0, 1)
snow_all = np.maximum(snow, ss(110, 170, h + (n2 - 0.5) * 60) * ss(200, 700, gx))

# ---------------------------------------------------------------- woods
wood = np.zeros_like(h)
for (x, y, rx, ry, k) in WOODS:
    d = np.hypot((gx - x) / rx, (my - y) / ry)
    wood = np.maximum(wood, k * ss(1.25, 0.6, d + (n2 - 0.5) * 0.7))
# read canopy from the painting: busy, darker ground
lum = paint.mean(2)
busy = ndi.gaussian_filter(np.abs(lum - ndi.gaussian_filter(lum, 3)), 10)
dark = ndi.gaussian_filter(lum, 12)
canopy = np.clip((busy - 0.035) * 18, 0, 1) * np.clip((0.5 - dark) * 4, 0, 1)
canopy = np.where(px > 930, np.clip((0.72 - dark) * 4, 0, 1) * (S_ > 0.2), canopy).astype(np.float32)
wood = np.maximum(wood, onto(canopy, gx, gz, 22) * inside * 0.35)
outside = 1 - ss(-80, 40, gx) * ss(1360, 1240, gx) * ss(800, 700, my)
wood = np.maximum(wood, outside * ss(0.45, 0.6, n1 * 0.6 + n2 * 0.4))
wood = np.maximum(wood, ss(140, 90, my) * ss(0, 60, my) * 0.75)
wood *= 1 - ss(100, 140, h)
for (x, y, r, ht) in PEAKS:
    wood *= ss(r * 0.55, r * 0.85, np.hypot(gx - x, gz - y * DEPTH))

field = np.zeros_like(h)
for f in FIELDS:
    field = np.maximum(field, poly_mask(f, X0, Z0, GW, GH, 1 / CELL))

clear = np.full_like(h, 999)
for k, x, y, s, yaw, r in MARKS:
    cx, cz = body(k, *W((x, y)), s, yaw)
    clear = np.minimum(clear, np.hypot(gx - cx, gz - cz) - r)
for (x, y, s) in CRYSTALS:
    clear = np.minimum(clear, np.hypot(gx - x, gz - y * DEPTH) - 10 * s)
for s in SITES:
    x, z = W(s)
    # room for the button and for the hero waiting beside it
    clear = np.minimum(clear, np.hypot((gx - x) * 0.72, gz - z - 6) - 46)

# ---------------------------------------------------------------- scenery
props = []
taken = []


def put(k, x, z, s=1.0, yaw=None, y=None, r=0):
    if yaw is None:
        yaw = float(rng.random() * 360)
    if y is None:
        q = max(3, r * 0.5)
        y = min(at(h, x, z), at(h, x + q, z), at(h, x - q, z), at(h, x, z + q), at(h, x, z - q))
    props.append([k, round(float(x), 1), round(float(y), 1), round(float(z), 1), round(float(s), 2), round(float(yaw)) % 360])


for k, x, y, s, yaw, r in MARKS:
    wx, wz = W((x, y))
    cx, cz = body(k, wx, wz, s, yaw)
    put(k, wx, wz, s, yaw, at(h, wx, wz) if k in ("mine", "cave") else at(h, cx, cz) - 0.5)
for i, (x, y, s) in enumerate(CRYSTALS):
    put("crystal" if s > 1.25 else "crystal2", *W((x, y)), s if s > 1.25 else s * 1.5, r=6)
SPAN = {"fence": 1.68, "drywall": 1.96, "wall": 2.24, "palisade": 2.04}
for k, pts in RUNS:
    P = to_world(pts)
    for a, b in zip(P[:-1], P[1:]):
        L = np.hypot(*(b - a))
        n = max(1, round(L / (SPAN[k] * UNIT * 0.7)))
        for j in range(n):
            c = a + (b - a) * (j + 0.5) / n
            put(k, c[0], c[1], L / n / (SPAN[k] * UNIT), -math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))
put("bridge_long", bx, bz, BLEN / (4.4 * UNIT), -math.degrees(math.atan2(bdir[1], bdir[0])), by)


def species(x, z, far):
    a, s = at(autumn, x, z), at(snow, x, z)
    r = rng.random()
    hue = at(n2, x * 1.7 % 1500, z)
    if s > 0.5:
        return "far_snowpine" if far else ("frostbirch" if r < 0.08 else "snowpine" if r < 0.55 else "snowpine2")
    if a > 0.5:
        if r < 0.14:
            return "far_pine" if far else "pine"
        v = (hue - 0.5) * 3 + (r - 0.5) * 0.9
        if far:
            return "far_red" if v < -0.15 else "far_maple" if v < 0.3 else "far_gold"
        return "maple2" if v < -0.15 else "maple" if v < 0.3 else "maple3"
    if r < 0.18 or z < 150 and r < 0.4:
        return "far_pine" if far else ("pine" if r < 0.1 else "pine2")
    if far:
        return "far_grove" if r < 0.5 else "far_oak"
    return ["oak", "oak2", "grove", "oak", "birch"][int(r * 97) % 5]


def free(x, z, r):
    return all((x - a) ** 2 + (z - b) ** 2 > (r + c) ** 2 for a, b, c in taken[-400:])


def ok(x, z, road_=26, margin=0):
    return (at(d_road, x, z) > road_ and at(d_way, x, z) > road_ * 0.8 and at(clear, x, z) > margin and at(wet, x, z) > 14
            and at(slope, x, z) < 0.75 and at(field, x, z) < 0.2)


trees = []
peaks_h = []
for k, x, y, s in GROVES:
    wx, wz = W((x, y))
    if ok(wx, wz, 22, -8) and min(math.hypot(wx - sx, wz - sy * DEPTH) for sx, sy in SITES) > 70:
        put(k, wx, wz, s, r=8)
        taken.append((wx, wz, 16))
        trees.append((wx, wz, s))

# trees near the road keep their detail; the rest are the light kind.
# They are listed in a shuffled order so that thinning them is even.
cand = []
step = 26
for z in np.arange(Z0 + 250, Z1 - 10, step * 0.9):
    for x in np.arange(X0 + 10, X1 - 10, step):
        tx, tz = x + rng.uniform(-12, 12), z + rng.uniform(-10, 10)
        w_ = at(wood, tx, tz)
        if rng.random() > w_ * (0.8 if at(snow, tx, tz) > 0.5 else 1.0):
            continue
        core = -40 < tx < 1320 and 60 < tz < 960
        if not core and rng.random() < (0.62 if tz > 900 else 0.72):
            continue
        # south of a site the view must stay open
        if any(abs(tx - sx) < 50 and 0 < tz - sy * DEPTH < 95 for sx, sy in SITES):
            continue
        if not ok(tx, tz, 32, 8) or not free(tx, tz, 7):
            continue
        cand.append((tx, tz, core))
rng.shuffle(cand)
fine = 0
for tx, tz, core in cand:
    near_road = at(d_road, tx, tz) < 110
    s = rng.uniform(0.6, 0.92) * (0.8 + 0.3 * at(wood, tx, tz)) * (1.0 if core else 1.35)
    detail = core and near_road and fine < 70
    fine += detail
    put(species(tx, tz, not detail), tx, tz, s, r=5)
    trees.append((tx, tz, s))

# undergrowth, stones and flowers
for _ in range(2600):
    x, z = rng.uniform(-60, 1340), rng.uniform(120, 980)
    if not ok(x, z, 17, 0):
        continue
    w_, a, s = at(wood, x, z), at(autumn, x, z), at(snow, x, z)
    r = rng.random()
    if 0.1 < w_ < 0.6 and r < (0.05 if s > 0.5 else 0.1):
        put("snowbush" if s > 0.5 else "redbush" if a > 0.5 else ("bloom" if r < 0.04 else "bush"), x, z, rng.uniform(0.7, 1.1))
    elif r > 0.988:
        put("rocks" if r > 0.994 else "boulder", x, z, rng.uniform(0.5, 0.9))
    elif w_ < 0.3 and a < 0.3 and s < 0.3 and r < 0.2:
        put("flowers" if r < 0.1 else "flowers2", x, z, rng.uniform(0.9, 1.3))
    elif s > 0.5 and r < 0.03:
        put("frostshrub", x, z, 1.3)
# wheat standing in the fields
# rows run square to the furrows painted below
row_n, row_t = np.array([0.35, 0.94]) / np.hypot(0.35, 0.94), np.array([0.94, -0.35]) / np.hypot(0.35, 0.94)
for a in np.arange(300, 1100, 14.0):
    for b in np.arange(-400, 400, 40.0):
        x, z = row_n * a + row_t * (b + rng.uniform(-4, 4))
        if 150 < x < 480 and 330 < z < 920 and at(field, x, z) > 0.95 and at(d_road, x, z) > 26 and rng.random() < 0.8:
            put("sheaves", x, z, rng.uniform(0.95, 1.05), -math.degrees(math.atan2(row_t[1], row_t[0])) + rng.uniform(-3, 3))
# along the western river
for i in range(0, len(WD), 9):
    x, z, w_ = WD[i]
    if not (100 < z < 1000):
        continue
    t = WD[min(i + 1, len(WD) - 1), :2] - WD[i, :2]
    t = t / (np.hypot(*t) or 1)
    sgn = 1 if rng.random() < 0.5 else -1
    nx, nz = -t[1] * sgn, t[0] * sgn
    r = rng.random()
    if r < 0.3:
        put("reeds", x + nx * (w_ + 3), z + nz * (w_ + 3), rng.uniform(0.9, 1.3))
    elif r < 0.45:
        put("rocks", x + nx * (w_ + 4), z + nz * (w_ + 4), rng.uniform(0.3, 0.5))
    elif r < 0.68:
        put("lilies", x + nx * w_ * 0.5, z + nz * w_ * 0.5, 1.1, y=0.4)
put("boat", *W((96, 585)), 1.2, 160, 0.3)
# rock along the gorge and the terraces
cl = []
# columns of rock line both walls of the gorge
for i in range(0, len(GD) - 1, 17):
    x0, z0, _w = GD[i]
    if not 180 < z0 < 1040:
        continue
    t = GD[i + 1, :2] - GD[i, :2]
    t = t / (np.hypot(*t) or 1)
    half = 24 + 14 * float(ss(420, 700, z0 / DEPTH))
    for sgn in (1, -1):
        nx, nz = -t[1] * sgn, t[0] * sgn
        x, z = x0 + nx * (half + 6), z0 + nz * (half + 6)
        if at(d_road, x, z) < 30 or math.hypot(x - bx, z - bz) < 78:
            continue
        hi = at(h, x + nx * 26, z + nz * 26)
        if hi < 20 or at(clear, x, z) < -14:
            continue
        cl.append((x, z))
        s = float(np.clip((hi + 2) / (1.8 * UNIT) * 1.02, 0.6, 1.5))
        put(["cliff", "cliff2", "cliff3"][len(cl) % 3], x, z, s, math.degrees(math.atan2(-nx, -nz)) + rng.uniform(-12, 12), -3)
for _ in range(3000):
    x, z = rng.uniform(380, 1000), rng.uniform(100, 1000)
    sl = at(slope, x, z)
    if sl < 1.1 or at(d_road, x, z) < 34 or at(clear, x, z) < -6 or math.hypot(x - bx, z - bz) < 80:
        continue
    if at(g_mid, x, z) < 80 or any((x - a) ** 2 + (z - b) ** 2 < 46 ** 2 for a, b in cl):
        continue
    gxv, gzv = at(dx_, x, z), at(dz_, x, z)
    g = math.hypot(gxv, gzv) or 1
    nx, nz = -gxv / g, -gzv / g
    lo, hi = at(h, x + nx * 16, z + nz * 16), at(h, x - nx * 16, z - nz * 16)
    if hi - lo < 18:
        continue
    cl.append((x, z))
    s = float(np.clip((hi - lo) / (1.8 * UNIT) * 1.1, 0.6, 1.2))
    put(["cliff", "cliff2", "cliff3"][len(cl) % 3], x + nx * 2, z + nz * 2, s, math.degrees(math.atan2(nx, nz)), max(lo, -2) - 4)
for _ in range(10):
    a, r = rng.uniform(0, 6.28), rng.uniform(0.55, 0.9)
    x, z = lx + math.cos(a) * LAKE[2] * r, lz + math.sin(a) * LAKE[3] * DEPTH * r
    if at(depth, x, z) > 0.2:
        put("floe" if r > 0.75 else "floe2", x, z, rng.uniform(0.6, 1.1), y=LAKE_Y + 0.3)
for i, (x, y, r, ht) in enumerate(PEAKS):
    z = y * DEPTH
    base = at(h, x, z) - 10
    props.append([["peak", "peak2", "peak3"][i % 3], round(x), round(base, 1), round(z), round(r / UNIT, 2), int(rng.integers(0, 360))])
    peaks_h.append(round(ht / r, 2))

# ---------------------------------------------------------------- painting the ground
TW, TH = int((X1 - X0) * TEX), int((Z1 - Z0) * TEX)
tx, tz = np.meshgrid(X0 + (np.arange(TW) + 0.5) / TEX, Z0 + (np.arange(TH) + 0.5) / TEX)
tx, tz = tx.astype(np.float32), tz.astype(np.float32)


def up(G):
    return cv2.remap(G.astype(np.float32), (tx - X0) / CELL, (tz - Z0) / CELL, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


kit = json.load(open(os.path.join(ROOT, "web/assets/v3/kit/kit.json")))


def swatches(name, table):
    im = np.asarray(Image.open(os.path.join(ROOT, f"web/assets/v3/kit/{name}.webp")).convert("RGB"), np.float32) / 255
    return {k: im[y:y + 512, x:x + 512] for k, (x, y) in table.items()}


K, KW = swatches("terrain", kit["terrain"]), swatches("winter", kit["winter"])


def tiled(t, size):
    s = cv2.resize(t, (size, size), interpolation=cv2.INTER_AREA)
    return np.tile(s, (TH // size + 1, TW // size + 1, 1))[:TH, :TW]


def grain(t, size, k=1.0):
    """The light and dark of a swatch about 1."""
    l = tiled(t, size).mean(2)
    return (1 + (l / l.mean() - 1) * k)[..., None]


def tint(t, size, col, k=1.0):
    return col * grain(t, size, k)


m1, m2, m3, m4 = noise((TH, TW), 260 * TEX, 21), noise((TH, TW), 70 * TEX, 22), noise((TH, TW), 18 * TEX, 23, 3), noise((TH, TW), 5 * TEX, 24, 2)

# broad colour of the painting, with buildings, road and water painted out
hole = np.zeros((720, 1280), np.uint8)
for (x0, y0, x1, y1) in [(195, 40, 345, 235), (720, 310, 900, 515), (1040, 0, 1245, 240), (100, 330, 230, 505), (235, 380, 310, 470), (120, 240, 185, 290), (995, 610, 1130, 700)]:
    cv2.rectangle(hole, (x0, y0), (x1, y1), 1, -1)
pr = spline(road).astype(np.int32)
cv2.polylines(hole, [pr], False, 1, 34)
cv2.polylines(hole, [np.array(ROAD_IN, np.int32)], False, 1, 34)
hole |= ((H_ > 170) & (H_ < 260) & (S_ > 0.35) & (px < 900)).astype(np.uint8)
hole |= ((H_ > 180) & (H_ < 240) & (S_ > 0.45)).astype(np.uint8)
hole[:110] = 1
keep = (1 - hole).astype(np.float32)


def filled(img, mask, sigma):
    wsum = ndi.gaussian_filter(mask, sigma) + 1e-4
    return np.stack([ndi.gaussian_filter(img[..., c] * mask, sigma) / wsum for c in range(3)], 2)


broad = filled(paint, keep, 16)
mid = filled(paint, keep, 4)
P_broad, P_mid = onto(broad, tx, tz, 12), onto(mid, tx, tz, 12)
T_in = up(inside)[..., None]
T_aut, T_snow, T_wood, T_rock = up(autumn), up(snow_all), up(wood), up(rock)
T_h, T_wet, T_slope = up(h), up(wet), up(slope)

# meadow
g_grass = grain(K["grass"], 260, 1.4) * grain(K["meadow"], 150, 1.0)
meadow = mix(rgb(0x6c8c2c), rgb(0xa4ac3c), ss(0.35, 0.65, m1 * 0.6 + m2 * 0.4))
meadow = mix(meadow, rgb(0x4f7a2c), ss(0.55, 0.7, m2) * 0.6)
col = mix(meadow, P_broad * 1.05, T_in[..., 0] * 0.45) * g_grass
# autumn floor
g_dirt = grain(K["dirt"], 200, 1.6)
floor = mix(rgb(0x8c7434), rgb(0xb88a40), ss(0.35, 0.65, m1 * 0.5 + m2 * 0.5))
floor = mix(floor, rgb(0x7c7a30), ss(0.5, 0.65, m2) * 0.7)
floor = mix(floor, P_broad * 1.25, T_in[..., 0] * 0.4) * g_grass * (0.5 + 0.5 * g_dirt)
col = mix(col, floor, ss(0.3, 0.7, T_aut + (m3 - 0.5) * 0.6))
# woodland floor
wf = mix(tiled(K["woods"], 220) * 1.3, tint(K["woods"], 220, rgb(0x7a4a24), 1.3), T_aut)
col = mix(col, wf, ss(0.25, 0.85, T_wood + (m3 - 0.5) * 0.4) * 0.85)

# snow
g_snow = grain(KW["grass"], 420, 1.3) * grain(KW["meadow"], 330, 0.8)
snowc = mix(rgb(0xc9d6f0), rgb(0xeef2fc), ss(0.25, 0.75, m1 * 0.7 + m2 * 0.3))
snowc = mix(snowc, np.maximum(P_broad, 0.78), T_in[..., 0] * 0.3)
snowc = mix(snowc, rgb(0x9fb2d8), ss(0.3, 0.9, T_wood) * 0.6) * g_snow
col = mix(col, snowc, ss(0.35, 0.65, T_snow + (m3 - 0.5) * 0.5))

# wheat
fm = np.zeros((TH, TW), np.float32)
for f in FIELDS:
    fm = np.maximum(fm, poly_mask(spline(f + f[:2], 6)[3:-3], X0, Z0, TW, TH, TEX))
fm = cv2.GaussianBlur(fm, (0, 0), 3)
rows = 0.5 + 0.5 * np.cos((tx * 0.35 + tz * 0.94) / np.hypot(0.35, 0.94) * (2 * math.pi / 14) - 300 * (2 * math.pi / 14))
wheat = mix(rgb(0xa86c20), rgb(0xe8b454), np.clip(rows * 0.5 + (m4 - 0.5) * 0.8 + (m2 - 0.5) * 0.6 + 0.2, 0, 1))
col = mix(col, rgb(0x6a5a20), ss(0.0, 0.4, fm) * 0.5)
col = mix(col, wheat, ss(0.35, 0.65, fm + (m3 - 0.5) * 0.4))

# bare rock
g_rock = grain(K["dirt"], 260, 2.2) * (0.8 + 0.4 * m3)[..., None]
rockc = mix(mix(rgb(0x8c8474), rgb(0xa0603e), T_aut), rgb(0x7c86a4), np.maximum(T_snow, ss(100, 160, T_h))) * g_rock
col = mix(col, rockc, ss(0.35, 0.7, T_rock + (m3 - 0.5) * 0.5) * (1 - 0.6 * ss(0.6, 1.0, T_snow) * (1 - ss(0.8, 1.6, T_slope))))

# banks and beds
e = T_wet + (m3 - 0.5) * 8
bank = mix(mix(tint(K["dirt"], 160, rgb(0x9a8058), 1.4), tint(K["cliff"], 160, rgb(0x7a4a34), 1.3), T_aut), rgb(0xb8c8e4), T_snow)
col = mix(col, col * np.array([0.8, 0.95, 0.85], np.float32), ss(50, 10, e) * (1 - T_snow) * (1 - T_aut))
col = mix(col, bank, ss(14, 3, e) * 0.85)
col = mix(col, rgb(0x2a6a80), ss(2, -8, e))

# brushwork
img = (np.clip(col, 0, 1) * 255).astype(np.uint8)
over = img.copy()
R = np.random.default_rng(5)
for _ in range(16000):
    i, j = int(R.integers(0, TW)), int(R.integers(0, TH))
    if T_wet[j, i] < 10:
        continue
    c = img[j, i].astype(int)
    if T_aut[j, i] > 0.5 and T_snow[j, i] < 0.3 and R.random() < 0.5:
        c = [(196, 74, 28), (226, 138, 36), (150, 44, 26), (230, 180, 60)][int(R.integers(0, 4))]
        cv2.ellipse(over, (i, j), (2, 1), float(R.uniform(0, 180)), 0, 360, c, -1, cv2.LINE_AA)
        continue
    k = R.uniform(0.86, 1.14)
    cc = tuple(int(v) for v in np.clip(c * k + (np.array([8, 6, -4]) if k > 1 and T_snow[j, i] < 0.5 else 0), 0, 255))
    cv2.ellipse(over, (i, j), (int(R.integers(3, 9)), int(R.integers(1, 4))), float(R.uniform(-30, 30)), 0, 360, cc, -1, cv2.LINE_AA)
col = cv2.addWeighted(img, 0.45, over, 0.55, 0).astype(np.float32) / 255

# cobbles before the castles and under each site
def disc(x, z, r, soft_=8):
    return ss(r + soft_, r - soft_, np.hypot(tx - x, tz - z) + (m3 - 0.5) * 10)


cob = tiled(K["stone"], 90)
cobw = tiled(KW["stone"], 110)
yards = np.zeros((TH, TW), np.float32)
for (x, y, r) in [(268, 236, 40), (810, 516, 40), (1112, 228, 44), (170, 480, 34), (790, 272, 24)]:
    yards = np.maximum(yards, disc(*W((x, y)), r))
col = mix(col, mix(cob * 1.05, cobw * 0.8, T_snow), yards * 0.8)
# scorched ground about the citadel and the circle
for (x, y, r, k) in [(1135, 170, 150, 0.6), (1062, 660, 70, 0.45)]:
    d = ss(r, r * 0.3, np.hypot(tx - x, tz - y * DEPTH) + (m2 - 0.5) * 60)
    col = mix(col, tint(KW["dirt"], 160, rgb(0x4a3c4c), 1.5), d * k)

# the road
d_r, i_r, RD2, RU2 = dist_to(full_road, tx, tz)
RW = 13.0
e = d_r + (m3 - 0.5) * 5 + (m4 - 0.5) * 2
verge = ss(RW + 12, RW, e) * 0.45
col = mix(col, mix(tint(K["dirt"], 160, rgb(0x8a6a40)), rgb(0xa8b4cc), T_snow), verge)
col = col * (1 - 0.25 * ss(RW + 3, RW - 1, e))[..., None]
roadc = tiled(K["road"], 200) * np.array([1.0, 0.98, 0.95], np.float32)
roadc = roadc * (0.9 + 0.14 * ss(RW, 0, d_r))[..., None]
# ruts
roadc = roadc * (1 - 0.08 * np.exp(-((d_r - 5) / 1.6) ** 2))[..., None]
roadc = mix(roadc, roadc.mean(2, keepdims=True) * np.array([1.05, 0.98, 0.95], np.float32), T_snow * 0.35)
roadc = mix(roadc, rgb(0xe4eaf6), T_snow * ss(RW * 0.55, RW, e) * 0.6)
on_land = ss(-6, 4, T_wet)
col = mix(col, roadc, ss(RW + 1, RW - 1.5, e) * on_land)
# the faint trail to the circle
d_w, *_ = dist_to(spline(to_world(LEGEND_WAY)), tx, tz)
col = mix(col, tint(KW["dirt"], 160, rgb(0x8a8098), 1.4), ss(9, 3, d_w + (m3 - 0.5) * 8) * 0.4 * (d_r > RW))
for s in SITES[:12]:
    x, z = W(s)
    i0, i1, j0, j1 = [int(v * TEX) for v in (x - X0 - 50, x - X0 + 50, z - Z0 - 50, z - Z0 + 50)]
    d = np.hypot(tx[j0:j1, i0:i1] - x, tz[j0:j1, i0:i1] - z) + (m3[j0:j1, i0:i1] - 0.5) * 8
    col[j0:j1, i0:i1] = mix(col[j0:j1, i0:i1], roadc[j0:j1, i0:i1], ss(32, 26, d) * on_land[j0:j1, i0:i1])

# pebbles edging the road
img = (np.clip(col, 0, 1) * 255).astype(np.uint8)
for i in range(0, len(RD2) - 1, 4):
    if R.random() < 0.6:
        continue
    t = RD2[i + 1, :2] - RD2[i, :2]
    t /= np.hypot(*t) or 1
    o = (RW + R.uniform(-1, 4)) * (1 if R.random() < 0.5 else -1)
    x, z = RD2[i, 0] - t[1] * o, RD2[i, 1] + t[0] * o
    if at(wet, x, z) < 6:
        continue
    c = (int((x - X0) * TEX), int((z - Z0) * TEX))
    r = int(R.integers(1, 3))
    cv2.circle(img, (c[0] + 1, c[1] + 1), r, (120, 94, 66), -1, cv2.LINE_AA)
    cv2.circle(img, c, r, (178, 158, 128), -1, cv2.LINE_AA)
col = img.astype(np.float32) / 255

# contact shade
ao = np.zeros((TH, TW), np.float32)


def blob(x, z, r, k):
    i, j, rr = int((x - X0) * TEX), int((z - Z0) * TEX), int(r * TEX) + 1
    a0, a1, b0, b1 = max(0, i - rr), min(TW, i + rr), max(0, j - rr), min(TH, j + rr)
    if a0 >= a1 or b0 >= b1:
        return
    d = np.hypot(tx[b0:b1, a0:a1] - x, tz[b0:b1, a0:a1] - z) / r
    ao[b0:b1, a0:a1] = np.maximum(ao[b0:b1, a0:a1], k * ss(1, 0.2, d))


for x, z, s in trees:
    blob(x, z, 30 * s, 0.42)
for k, x, y, s, yaw, r in MARKS:
    blob(*body(k, *W((x, y)), s, yaw), r * 1.25, 0.45)
for s in SITES:
    blob(*W(s), 36, 0.35)
# hollows
cav = np.clip((ndi.gaussian_filter(h, 4) - h) / 25, 0, 0.4)
ao = np.maximum(ao, up(cav))
shade = mix(np.array([0.42, 0.4, 0.5], np.float32), np.array([0.5, 0.58, 0.8], np.float32), T_snow)
col = col * mix(np.ones(3, np.float32), shade, ao)

# ---------------------------------------------------------------- output
args = [a for a in sys.argv[1:]]
dbg = None
if "--debug" in args:
    i = args.index("--debug")
    dbg = args[i + 1]
    del args[i:i + 2]
    os.makedirs(dbg, exist_ok=True)
out = args[0] if args else os.path.join(ROOT, "web/assets/v3/realm")
os.makedirs(out, exist_ok=True)


def save(a, name, **kw):
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(out, name), **kw)


save(col, "land.webp", quality=78, method=6)
# grey rock in upright blocks, tinted by the renderer, beside the water
def tile_noise(sy, sx, seed):
    g = np.random.default_rng(seed).random((sy, sx)).astype(np.float32)
    g = np.tile(g, (3, 3))
    z = cv2.resize(g, (1536, 1536), interpolation=cv2.INTER_CUBIC)
    return z[512:1024, 512:1024]


fine_ = tile_noise(64, 64, 4)
rr = np.random.default_rng(8)
seeds = np.array([((i + rr.uniform(0.2, 0.8)) * 512 / 12, (j + rr.uniform(0.1, 0.9)) * 512 / 5) for i in range(12) for j in range(5)])
tone = rr.uniform(0.38, 0.62, len(seeds)).astype(np.float32)
lean = rr.uniform(-1, 1, len(seeds)).astype(np.float32)
allp = np.concatenate([seeds + [a, b] for a in (-512, 0, 512) for b in (-512, 0, 512)])
yy, xx = np.mgrid[0:512, 0:512].astype(np.float32)
wob = np.stack([xx + (tile_noise(16, 16, 5) - 0.5) * 14, yy + (tile_noise(16, 16, 6) - 0.5) * 14], -1).reshape(-1, 2)
sc_ = np.array([1.0, 0.5])
dd, ii = cKDTree(allp * sc_).query(wob * sc_, k=2)
cid = ii[:, 0] % len(seeds)
rel = (wob - allp[ii[:, 0]]) / [22, 50]
gap = (dd[:, 1] - dd[:, 0]).astype(np.float32)
rk = tone[cid] + rel[:, 0] * lean[cid] * 0.1 - rel[:, 1] * 0.08
rk = rk + 0.16 * ss(9, 2, gap) * (rel[:, 1] < 0) - 0.3 * ss(3.5, 0.5, gap)
rk = rk.reshape(512, 512).astype(np.float32) + (fine_ - 0.5) * 0.12 + (tile_noise(8, 8, 3) - 0.5) * 0.12
rk = cv2.GaussianBlur(np.tile(rk, (3, 3)), (0, 0), 1.0)[512:1024, 512:1024]
save(np.concatenate([np.repeat(np.clip(rk, 0, 1)[..., None], 3, 2), K["water"]], 1), "cliffs.webp", quality=82, method=6)

kinds = sorted({p[0] for p in props})
flat = []
for k, x, y, z, s, yaw in props:
    flat += [kinds.index(k), round(x), round(y * 4), round(z), round(s * 100), yaw]
flow = np.clip(1 - np.minimum(w_west, w_gorge) / 40, 0, 1) * (gx < 900)
head = {
    "x0": X0, "z0": Z0, "cell": CELL, "w": GW, "h": GH, "unit": UNIT, "depth": DEPTH,
    "water": [0.0, LAKE_Y, 900],
    "bridge": {"x": round(float(bx), 1), "z": round(float(bz), 1), "y": round(by, 1), "dx": round(float(bdir[0]), 4), "dz": round(float(bdir[1]), 4),
               "len": BLEN, "rise": round(0.26 * BLEN / 4.4, 2)},
    "lake": [lx, lz, LAKE[2], LAKE[3] * DEPTH],
    "kinds": kinds, "count": len(props), "peaks": peaks_h,
}

js = json.dumps(head, separators=(",", ":")).encode()
q = np.round(h * 16).astype(np.int32)
dq = np.diff(q, axis=1, prepend=0).astype("<i2")
masks = np.stack([depth, snow_all, rock, flow], 2)
with open(os.path.join(out, "relief.bin"), "wb") as f:
    f.write(b"RLM1" + struct.pack("<I", len(js)) + js + b"\0" * ((4 - (8 + len(js)) % 4) % 4))
    f.write(dq.tobytes())
    f.write((np.clip(masks, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
    f.write(np.array(flat, "<i2").tobytes())

count = {}
for p in props:
    count[p[0]] = count.get(p[0], 0) + 1
print(f"{len(props)} props, {len(trees)} trees ({fine} fine), heights {h.min():.0f}..{h.max():.0f}, bridge at {bx:.0f},{bz:.0f} y={by:.0f}")
print(" ".join(f"{k}:{v}" for k, v in sorted(count.items())))
print("sites", [round(levels[i]) for i in range(len(SITES))])
for n in ("land.webp", "cliffs.webp", "relief.bin"):
    print(n, os.path.getsize(os.path.join(out, n)) // 1024, "K")

if dbg:
    nrm = np.stack([-dx_, np.ones_like(h), -dz_], 2)
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    L = np.array([-0.55, 0.72, 0.42])
    L /= np.linalg.norm(L)
    sh = np.clip((nrm @ L), 0, 1)
    small = cv2.resize(col, (GW, GH), interpolation=cv2.INTER_AREA)
    v = small * (0.45 + 0.8 * sh[..., None])
    v = np.where(depth[..., None] > 0.05, np.array([0.2, 0.5, 0.8]), v)
    v = cv2.resize((np.clip(v, 0, 1) * 255).astype(np.uint8), (GW * 4, GH * 4), interpolation=cv2.INTER_CUBIC)
    for k, x, y, z, s, yaw in props:
        c = (int((x - X0) / CELL * 4), int((z - Z0) / CELL * 4))
        cc = (200, 60, 30) if "maple" in k or "red" in k or "gold" in k else (220, 230, 255) if "snow" in k or "frost" in k else (30, 90, 30) if any(t in k for t in ("oak", "pine", "grove", "birch", "bush")) else (255, 0, 255) if k in ("castle", "citadel") else (60, 60, 60)
        cv2.circle(v, c, max(1, int(s * 4)), cc, -1)
    Image.fromarray(v).save(os.path.join(dbg, "relief.jpg"), quality=88)
    Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8)).resize((TW // 2, TH // 2)).save(os.path.join(dbg, "land.jpg"), quality=88)
