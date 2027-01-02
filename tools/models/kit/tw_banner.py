"""Shared parts of the War Banner towers: heraldic charges, waving cloth on
bone chains, gilded eagles, war drums, braziers, coins, masonry and the
little crew figures that carry out each flourish."""
import math
import numpy as np
from .geo import (V, Mesh, norm, lerp, sstep, rotm, axis_angle, between, frame, spline, ramp, grid, join, triangulate,
                  weld_ids, vnormals)
from .paint import rgb, noise, fbm, Texel
from .model import Bone, ease, seg, lin, snap, fall, bump, wave, bounce
from .tower import Tower, back, TINY
from .scenery import (TAU, UP, ramp3, hsh, n2, col, over, painted, Faces, facing, polar, outward, area2, inset, prism,
                      rect, cbox, revolve, sweep, ngon, flatpoly, Batch, tint, grain, stone_painter, Courses, masonry,
                      box_s, woodgrain, wood_painter, planks, knob, stud, sd_seg, sd_box, sd_poly, sd_path, stone,
                      jitter, tile, timber, pole, arch_pts, voussoirs, glow_spots, grime, shade_under, surface,
                      wall_frame, arch_wall, arch_tunnel, wallbox, flagstones, voro, rope_painter)
from .beasts import coinpile, coin as _coin, coinface, scatter

# ---------------------------------------------------------------- palette
RED = ("#5a0c12", "#96161a", "#c8261e", "#e4442a", "#f87448")
CRIMSON = ("#56081a", "#920e24", "#c41a2c", "#e2363a", "#f66a58")
BLUE = ("#0e1c5c", "#1a3494", "#2850c8", "#4070e4", "#70a0f8")
ROYAL = ("#0c1858", "#16309c", "#2448d0", "#3c6aec", "#78a4ff")
GILT = ("#8a4c10", "#c8841c", "#f0b42c", "#ffd654", "#fff2b0")
AURUM = ("#6a3408", "#a8640e", "#dc9a1c", "#f6c43a", "#fff0a0")
BRASS = ("#5e3010", "#9a5c18", "#cc8c28", "#ecb848", "#fadc90")
COINS = ("#6a3004", "#b0640a", "#e49c18", "#ffcc38", "#fff4a8")
OAK = ("#40220e", "#74421c", "#a06a30", "#c48c48", "#e0b070")
WALNUT = ("#30160a", "#5a2e14", "#84481e", "#a8682e", "#c88a48")
SAND = dict(base="#a89478", warm="#bca27e", cool="#968c80", dark="#4e423e", light="#ecdcb8", mortar="#54483f")
KEEP = dict(base="#ae9c84", warm="#bea888", cool="#9e948a", dark="#50443e", light="#f0e0c0", mortar="#564a44")
VAULT = dict(base="#b0a48e", warm="#bcae94", cool="#a29c92", dark="#544a44", light="#f0e4c8", mortar="#5a5048")
MARBLE = dict(base="#e4dccf", warm="#ece2d0", cool="#d6d4d6", dark="#9a9098", light="#fffcf4", mortar="#aaa0a4")
ROPEG = ("#6a4418", "#9a6c28", "#c89840", "#e4bc68", "#f4dc98")


# ---------------------------------------------------------------- charges
def _U(*ds):
    return np.minimum.reduce(ds)


def _circ(x, y, cx, cy, r):
    return np.hypot(x - cx, y - cy) - r


def _ell(x, y, cx, cy, rx, ry):
    return (np.hypot((x - cx) / rx, (y - cy) / ry) - 1) * min(rx, ry)


def _curve(x, y, pts, radii, n=10):
    C = spline(pts, n)
    R = np.interp(np.linspace(0, len(radii) - 1, n), np.arange(len(radii)), radii)
    return sd_path(x, y, C, R)


def _leaf(x, y, a, b, w, bend=0.0, n=7):
    a, b = np.array(a, float), np.array(b, float)
    d = b - a
    m = (a + b) / 2 + np.array([-d[1], d[0]]) * bend
    return _curve(x, y, [a, m, b], [w * 0.7, w, w * 0.75, 0.01], n)


def _line(x, y, pts, w=0.018):
    return _curve(x, y, pts, [w * 0.3, w, w * 0.3], 7)


# outline of the rampant lion, in hundredths
_LION = """
-60,90 -62,88 -58,81 -63,79 -64,74 -60,71 -58,66 -53,64 -50,56 -51,52 -51,49 -45,45 -44,37 -36,32 -34,27 -37,24
-47,21 -49,22 -50,27 -53,31 -55,32 -58,32 -59,27 -64,27 -66,25 -65,22 -62,18 -65,13 -64,10 -62,8 -57,7 -56,2
-52,-2 -50,-1 -48,2 -43,6 -41,5 -38,2 -34,5 -30,4 -26,7 -23,3 -18,2 -1,-13 -2,-14 -11,-13 -17,-13 -25,-16
-31,-20 -36,-21 -37,-24 -30,-27 -30,-34 -26,-37 -23,-43 -26,-45 -31,-46 -34,-43 -37,-38 -43,-36 -45,-36 -47,-39
-44,-43 -48,-48 -48,-51 -42,-54 -41,-60 -37,-63 -30,-58 -26,-61 -23,-59 -18,-60 -15,-57 -11,-57 -10,-52 -7,-50
-7,-47 -9,-42 -7,-36 -5,-34 1,-35 2,-37 2,-46 6,-53 3,-58 3,-60 6,-62 10,-61 15,-62 19,-64 20,-68 19,-74 17,-77
13,-76 9,-73 3,-75 2,-78 5,-81 3,-84 1,-90 3,-91 9,-90 12,-97 15,-99 17,-98 18,-95 21,-92 25,-94 28,-94 30,-90
30,-84 36,-81 34,-77 35,-73 40,-70 40,-68 36,-64 40,-60 39,-56 31,-54 27,-50 29,-37 31,-36 38,-40 44,-41 50,-38
54,-34 57,-26 57,-12 60,-6 60,-2 57,-1 56,1 62,10 62,12 60,13 55,10 54,11 55,13 60,17 60,20 55,23 50,23 50,25
53,30 52,33 49,33 44,29 43,30 41,36 41,46 46,53 50,53 53,48 52,41 53,36 56,33 59,34 66,41 66,45 62,54 62,60
59,62 55,61 48,62 42,60 37,54 34,46 34,33 39,12 38,11 34,11 32,8 39,3 40,0 40,-3 47,-10 50,-19 50,-23 47,-29
43,-32 39,-32 36,-31 32,-27 26,-13 16,3 15,13 18,17 17,25 18,26 23,25 24,26 23,36 28,39 25,51 29,53 29,55 27,59
26,65 30,68 30,70 25,73 22,76 26,83 23,86 24,92 21,93 15,89 11,89 10,90 12,97 10,100 7,99 4,96 -2,94 -6,97
-9,97 -10,94 -8,89 -9,86 -18,82 -20,80 -20,77 -19,69 -23,69 -27,74 -30,73 -27,66 -22,64 -17,64 -16,57 -8,54
-10,52 -20,49 -24,49 -29,52 -40,65 -43,71 -43,75 -39,83 -44,92 -48,93 -50,87 -55,91
"""
# its inner shading, 4 is flat
_LION_SHADE = """
444444444444444444466644444444444444
444444444444444554456646444444444444
444455654444444455443566544444444444
443353544444444323323563344444444444
442253444444476466643211344444444444
464245344444777523454444344444444444
466555334466665543465332444444444444
453245334466554457775354564444444444
442335444466410024653333554444444444
444324554455541114453352234447644544
444433554444445345455454334766654444
444444455444454223245452444664445344
444444345554444202454542246632244334
444454145654346556545634246522344334
444442234422555666646433346534454444
444444343325554655465432346434453444
444444442125655445553341246534542234
444566422155465465535343246645543244
454355442222653653435224345635444444
445354454345414625435324445535345444
433554456654345415414434444453255544
432345665665544424411334444453444544
455545654444443322333124444454424644
454244333342522345354224465344416644
443253112032424556665324454445544544
444443212233324555655334443334433444
444444344444434345555433444455423444
444444444444444333555533444444544544
444444444444445433355543344434543344
444444444446666542135653334444543444
444444444446665443024654334444543444
444444444445655444205665333444543444
444444444314544443315654333445543444
444444444224554333236654324455633444
444444564433553222156554304556433444
444444566543453222466643323333334444
444444335543344334566543233323344444
444445544555644334555443124444444444
444445545455544344544453234444444444
444444324544444234444444445554444444
444444445323133344443345456554444444
444444443333233444432234444444444444
444444443344444444434234542344444444
444444444444444444444434543444444444
444444444444444444555444532344444444
444444444444444444555445532244444444
444444444444444444424555434444444444
444444444444444444555455423444444444
444444444444444444523544544444444444
444444444444444444433422334444444444
444444444444444444444312334444444444
444444444444444444443324444444444444
"""


def _bilin(A, fx, fy):
    H, W = A.shape
    fx, fy = np.clip(fx, 0, W - 1.001), np.clip(fy, 0, H - 1.001)
    i, j = fx.astype(int), fy.astype(int)
    u, v = fx - i, fy - j
    return (A[j, i] * (1 - u) + A[j, i + 1] * u) * (1 - v) + (A[j + 1, i] * (1 - u) + A[j + 1, i + 1] * u) * v


def lion_f(x, y):
    P = np.array([[float(v) / 100 for v in tok.split(",")] for tok in _LION.split()])
    d = sd_poly(x, y, P)
    d = np.maximum(d, -sd_poly(x, y, [(-0.25, 0.71), (-0.05, 0.665), (-0.06, 0.625), (-0.2, 0.612)]))
    d = np.minimum(d, _curve(x, y, [(-0.06, 0.645), (-0.2, 0.655), (-0.27, 0.69), (-0.29, 0.755)], [0.024, 0.026, 0.022, 0.012], 8))
    d = np.maximum(d, -_ell(x, y, -0.035, 0.785, 0.04, 0.026))
    g = _U(_line(x, y, [(-0.06, -0.11), (0.03, -0.16), (0.07, -0.25), (0.03, -0.36)], 0.022),
           _line(x, y, [(0.12, 0.56), (0.07, 0.42), (-0.02, 0.30), (-0.12, 0.18)], 0.016),
           _line(x, y, [(0.17, 0.48), (0.12, 0.32), (0.05, 0.16)], 0.016),
           _line(x, y, [(0.04, 0.52), (-0.06, 0.42), (-0.22, 0.36)], 0.016),
           _line(x, y, [(-0.06, 0.36), (-0.18, 0.29), (-0.28, 0.2)], 0.015))
    S = np.array([[int(ch) for ch in row] for row in _LION_SHADE.split()]) / 4 - 1
    H, W = S.shape
    tone = _bilin(S, (x + 0.7) / 1.4 * (W - 1), (1 - y) / 2 * (H - 1))
    return dict(d=d, g=g, tone=tone * 0.4)


def crown_f(x, y):
    ax = np.abs(x)
    yb = y - 0.12 * (1 - np.clip(x / 0.8, -1.2, 1.2) ** 2)
    half = 0.64 + (yb + 0.45) * 0.28
    band = np.maximum(np.abs(yb + 0.42) - 0.15, ax - half)
    lip = np.maximum(np.abs(yb + 0.26) - 0.05, ax - 0.75)
    ring_o = _ell(x, y, 0, -0.62, 0.66, 0.19)
    ring_i = _ell(x, y, 0, -0.645, 0.55, 0.105)
    # scalloped gallery above the band
    gal = np.maximum(np.maximum(yb - 0.02, -0.3 - yb), ax - (0.72 + (yb + 0.2) * 0.3))
    gal = np.maximum(gal, -_ell(ax, yb, 0.21, 0.03, 0.14, 0.2))
    gal = np.maximum(gal, -_ell(ax, yb, 0.585, 0.03, 0.12, 0.2))

    def fleur(cx, cy, k):
        u, v = (ax - cx) / k, (y - cy) / k
        au = np.abs(u)
        return _U(sd_seg(u, v, 0, -0.14, 0, 0.08, 0.06, 0.04), _leaf(u, v, (0, 0.02), (0, 0.22), 0.07),
                  _circ(au, v, 0.115, 0.02, 0.068), sd_seg(au, v, 0, -0.04, 0.11, 0.02, 0.04)) * k
    fl = _U(fleur(0.0, 0.14, 1.15), fleur(0.41, 0.08, 1.05), fleur(0.77, 0.0, 0.95))
    mid = sd_box(x, y, 0, 0.42, 0.085, 0.32, 0.02)
    a1 = _curve(ax, y, [(0.41, 0.14), (0.50, 0.36), (0.47, 0.55), (0.30, 0.66), (0.06, 0.63)], [0.06, 0.07, 0.07, 0.065, 0.06], 12)
    a2 = _curve(ax, y, [(0.77, 0.06), (0.9, 0.26), (0.93, 0.44), (0.84, 0.55), (0.72, 0.52), (0.69, 0.44)], [0.055, 0.065, 0.065, 0.06, 0.05, 0.04], 12)
    cr = _U(_circ(x, y, 0, 0.78, 0.095), sd_box(x, y, 0, 0.97, 0.045, 0.15), sd_box(x, y, 0, 0.99, 0.15, 0.045),
            _circ(ax, y, 0.15, 0.99, 0.06), _circ(x, y, 0, 1.12, 0.06))
    d = _U(band, lip, ring_o, gal, fl, mid, a1, a2, cr)
    g = _U(np.where(ax < 0.72, np.abs(yb + 0.315) - 0.012, 9), np.abs(ring_i) - 0.012,
           np.where((y > 0.4) & (y < 0.7), np.abs(ax - 0.09) - 0.012, 9),
           np.where(y > 0.5, np.abs(_circ(x, y, 0, 0.78, 0.1)) - 0.01, 9))
    for k in range(3):
        g = np.minimum(g, np.abs(_circ(x, y, 0, 0.43 + k * 0.1, 0.04)) - 0.008)
    gems = _U(_ell(ax, yb, 0.0, -0.43, 0.075, 0.065), _ell(ax, yb, 0.36, -0.43, 0.06, 0.055))
    studs = _circ(ax, yb, 0.18, -0.43, 0.025)
    g = np.minimum(g, np.minimum(np.abs(gems - 0.01) - 0.01, studs))
    return dict(d=d, g=g, hollow=ring_i, gem=gems, tone=0.1 * sstep(-0.6, -0.3, yb))


def eagle_f(x, y):
    """Heraldic eagle displayed, head to the left."""
    ax = np.abs(x)
    body = _U(_ell(x, y, 0, -0.08, 0.22, 0.32), _ell(x, y, 0, 0.16, 0.25, 0.22))
    neck = sd_seg(x, y, 0, 0.25, -0.02, 0.55, 0.17, 0.14)
    head = _ell(x, y, -0.04, 0.66, 0.2, 0.17)
    beak = _curve(x, y, [(-0.16, 0.71), (-0.33, 0.70), (-0.42, 0.56)], [0.1, 0.07, 0.02], 6)
    tuft = _U(_leaf(x, y, (0.02, 0.76), (0.26, 0.9), 0.07), _leaf(x, y, (0.08, 0.64), (0.3, 0.66), 0.07))
    arm = _curve(ax, y, [(0.16, 0.2), (0.34, 0.26), (0.46, 0.48), (0.64, 0.6), (0.84, 0.7)], [0.12, 0.11, 0.1, 0.09, 0.06], 10)
    cov = sd_poly(ax, y, [(0.16, 0.25), (0.34, 0.28), (0.46, 0.5), (0.66, 0.62), (0.76, 0.5), (0.68, 0.28), (0.52, 0.08), (0.32, -0.04), (0.16, -0.02)])
    F = [((0.68, 0.6), (1.08, 0.92)), ((0.7, 0.47), (1.12, 0.56)), ((0.64, 0.33), (1.04, 0.2)), ((0.54, 0.2), (0.86, -0.12))]
    fe = _U(*[_leaf(ax, y, a, b, 0.12, 0.08) for a, b in F])
    gap = np.full_like(x, 9.0)
    for (a, b), (c, e) in zip(F, F[1:]):
        p = (np.array(a) + c) / 2; q = (np.array(b) + e) / 2
        gap = np.minimum(gap, sd_seg(ax, y, *(p + (q - p) * 0.35), *(p + (q - p) * 1.15), 0.01, 0.07))
    wing = _U(arm, cov, np.maximum(fe, -gap))
    tail = _U(_leaf(x, y, (0, -0.28), (0, -1.05), 0.13), _leaf(ax, y, (0.08, -0.3), (0.36, -0.95), 0.12, -0.05))
    tail = np.maximum(tail, -sd_seg(ax, y, 0.07, -0.55, 0.2, -1.1, 0.01, 0.07))
    leg = _curve(ax, y, [(0.15, -0.2), (0.36, -0.36), (0.56, -0.52)], [0.11, 0.08, 0.055], 6)
    tal = _U(*[sd_seg(ax, y, 0.56, -0.52, 0.56 + dx, -0.52 + dy, 0.05, 0.025) for dx, dy in ((0.2, 0.06), (0.18, -0.13), (0.04, -0.2))])
    d = _U(body, neck, head, beak, tuft, wing, tail, leg, tal)
    d = np.maximum(d, -_circ(x, y, -0.1, 0.7, 0.045))
    g = _U(_line(ax, y, [(0.28, 0.12), (0.44, 0.2), (0.56, 0.4), (0.74, 0.54)], 0.025),
           _line(ax, y, [(0.22, 0.24), (0.27, 0.04), (0.2, -0.16)], 0.025))
    for cx, cy in ((0.0, 0.08), (0.0, -0.14)):
        g = np.minimum(g, _line(x, y, [(cx - 0.1, cy + 0.06), (cx, cy - 0.04), (cx + 0.1, cy + 0.06)], 0.022))
    return dict(d=d, g=g)


def _heater_d(x, y, w=0.72, top=0.82, mid=0.1, bot=-0.98):
    ax = np.abs(x)
    u = np.clip((mid - y) / (mid - bot), 0, 1)
    half = w * np.sqrt(np.clip(1 - u ** 1.8, 0, 1))
    return np.maximum(np.maximum((ax - half) * (1 - 0.35 * u), y - top), bot - y)


def shield_f(x, y):
    d = _heater_d(x, y)
    g = _U(np.abs(x) - 0.04, np.abs(y - 0.2) - 0.04, np.abs(d + 0.14) - 0.022)
    return dict(d=d, g=g, tone=np.where((x > 0) == (y > 0.2), 0.08, -0.06))


def sun_f(x, y):
    r, a = np.hypot(x, y), np.arctan2(y, x)
    k = np.abs(((a / TAU * 12) % 1) - 0.5) * 2
    rays = (r - (0.55 + 0.45 * k ** 1.5)) * 0.6
    d = _U(r - 0.5, rays)
    return dict(d=d, g=np.abs(r - 0.42) - 0.03)


CHARGES = {"lion": lion_f, "crown": crown_f, "eagle": eagle_f, "shield": shield_f, "sun": sun_f}


class Charge:
    """A heraldic charge sampled once onto a grid, so that it paints cheaply
    with relief. Coordinates run about -1..1 with y up."""
    _made = {}

    @classmethod
    def get(cls, name):
        if name not in cls._made:
            cls._made[name] = cls(CHARGES[name])
        return cls._made[name]

    def __init__(self, fn, ext=1.3, n=220):
        self.ext, self.n = ext, n
        ax = np.linspace(-ext, ext, n)
        X, Y = np.meshgrid(ax, ax)
        r = fn(X.ravel(), Y.ravel())
        get = lambda k, v: np.broadcast_to(r.get(k, v), X.size).reshape(n, n).astype(float)
        self.d, self.g, self.hollow, self.gem, self.tone = get("d", 9), get("g", 9), get("hollow", 9), get("gem", 9), get("tone", 0)
        self.step = ax[1] - ax[0]
        h = np.clip(-self.d / 0.13, 0, 1) ** 0.55 - 0.5 * np.clip(1 - self.g / 0.03, 0, 1)
        for _ in range(4):
            h = (h + np.roll(h, 1, 0) + np.roll(h, -1, 0) + np.roll(h, 1, 1) + np.roll(h, -1, 1)) / 5
        gy, gx = np.gradient(h, self.step)
        self.l = np.clip((gy * 0.92 - gx * 0.35) * 0.09, -1, 1)
        self.r = h

    def at(self, A, x, y, out=1.0):
        fx, fy = (x + self.ext) / self.step, (y + self.ext) / self.step
        ok = (fx >= 0) & (fy >= 0) & (fx < self.n - 1) & (fy < self.n - 1)
        return np.where(ok, _bilin(A, fx, fy), out)

    def paint(self, c, x, y, pal=GILT, aa=0.02, tone=0.0, bold=0.0, shadow=0.45, gem="#c02030"):
        """Lay the charge over colours c. aa is the size of a texel in charge units."""
        c = c.copy()
        sel = (np.abs(x) < self.ext) & (np.abs(y) < self.ext)
        if not sel.any():
            return c
        x, y, cc = x[sel], y[sel], c[sel]
        tone = tone[sel] if np.ndim(tone) else tone
        d = self.at(self.d, x, y) - bold
        sh = self.at(self.d, x - 0.025, y + 0.05) - bold - 0.02
        cc = cc * (1 - shadow * (1 - sstep(-0.03, 0.07, sh)))[:, None]
        l, r, g = self.at(self.l, x, y, 0.0), self.at(self.r, x, y, 0.0), self.at(self.g, x, y)
        v = 0.56 + tone + self.at(self.tone, x, y, 0.0) + 0.1 * y + 0.34 * l + 0.14 * (r - 0.5)
        fine = float(np.clip((0.03 - aa) / 0.014, 0.15, 1.0))      # small charges keep to their outline
        v = v - 0.32 * fine * (1 - sstep(0.0, 0.02 + aa * 0.6, g)) - 0.1 * sstep(-0.04, 0.0, d) + 0.1 * (1 - fine)
        k = ramp3(pal, v)
        k = over(k, "#4a2a0c", (1 - sstep(-aa, aa, self.at(self.hollow, x, y))) * 0.85)
        gm = self.at(self.gem, x, y)
        k = over(k, ramp3(("#3a0810", gem, "#ffb0a0"), 0.5 + 0.4 * l + 0.3 * sstep(-0.02, -0.06, gm)), 1 - sstep(-aa, aa, gm))
        c[sel] = over(cc, k, 1 - sstep(-aa, aa, d))
        return c


# ---------------------------------------------------------------- the tower
class Clock:
    hit, dur = 0.35, 1.4


class Standard(Tower):
    """A Tower that gathers its idle and rally motions and keeps moving
    assemblies on the chunk that holds them up."""

    def __init__(self, name, dur=1.4, lead=0.49, **kw):
        super().__init__(name, **kw)
        self.dur, self.hit = dur, round(lead / dur, 3)
        Clock.hit, Clock.dur = self.hit, dur
        self.rally, self.cues = [], {}
        self.pins, self.cores = {}, []
        self.late = []

    def _rally(self, p, t):
        for f in self.rally:
            f(p, t)

    def on_rally(self, fn):
        self.rally.append(fn)
        return fn

    def cue(self, name, t):
        self.cues[name] = round(float(t), 3)

    def at_s(self, sec):
        """Clip time `sec` seconds after the hit."""
        return self.hit + sec / self.dur

    def pin(self, bone, at):
        """Let `bone` ride on the chunk nearest the point `at`. "own" makes
        it a chunk of its own, "core" ties it to the middle of its storey
        and "ground" to the footing. ("core", z) ties it to the storey at z."""
        self.pins[bone] = at if isinstance(at, (str, tuple)) and isinstance(at[0], str) else V(at)

    def pop(self, bone, a=0.62, b=0.95, hop=0.12):
        """`bone` springs in late while the tower rises and leaves first."""
        self.late.append((bone, a, b, hop))

    def done(self, **kw):
        self.fire(self.dur, self.hit, self._rally, cues=dict(self.cues))
        if self.late:
            late = list(self.late)

            def grow(p, t, sh=0.0):
                for b, a, e, hop in late:
                    u = lin(t, a - sh, e - sh)
                    i = p.i(b)
                    p.S[i] = max(TINY, p.S[i] * back(u, 2.2))
                    p.move(b, z=hop * math.sin(u * math.pi))

            def leave(p, t):
                for b, a, e, hop in late:
                    d = max(0.0, 0.7 - a) * 0.3
                    u = lin(t, d, 0.3 + d)
                    i = p.i(b)
                    p.S[i] = max(TINY, p.S[i] * (1 - fall(u, 0.3, 1.0)))
                    p.move(b, z=hop * 1.5 * math.sin(u * math.pi))
            self.also("build", grow)
            self.also("upgrade", lambda p, t: grow(p, t, 0.12))
            self.also("sell", leave)
        return super().done(**kw)

    def core(self, lo, hi):
        """Pieces centred in this box (in plan) belong to the middle of their storey."""
        self.cores.append((V(lo[0], lo[1]), V(hi[0], hi[1])))

    def regroup(self, parts):
        """Cuts the body into chunks as Tower.regroup does, but lets the
        author say which pieces hold together and what carries each mover."""
        o = self.opts
        allv = np.vstack([p.mesh.v for p in parts])
        H = float(np.percentile(allv[:, 2], 99.5))
        cuts = list(o["cuts"])
        storey = lambda z: int(np.searchsorted(cuts, z))
        rng = np.random.default_rng(o["seed"])

        def key(c, ext):
            s = storey(c[2])
            if s == 0 or ext > 0.7 or any((c[:2] >= lo).all() and (c[:2] <= hi).all() for lo, hi in self.cores):
                return (s, -1)
            if not self.cores and math.hypot(c[0], c[1]) < 0.16:
                return (s, -1)
            n = o["split"]
            if n <= 1:
                return (s, -1)
            return (s, 0 if c[0] > 0 else 1) if n == 2 else (s, int(((math.atan2(c[1], c[0]) + 0.3) % TAU) / TAU * n) % n)

        assign, groups = [], {}
        for p in parts:
            v, f = p.mesh.v, p.mesh.f
            onroot = p.W[:, 0] > 0.5
            out = [None] * len(v)
            if onroot.any() and len(f):
                ids = weld_ids(v, 1e-4)
                par = list(range(ids.max() + 1))

                def find(i):
                    while par[i] != i:
                        par[i] = par[par[i]]; i = par[i]
                    return i
                for a, b, c in ids[f].tolist():
                    ra = find(a); par[find(b)] = ra; par[find(c)] = ra
                comp = np.array([find(i) for i in ids.tolist()])
                for c in np.unique(comp[onroot]):
                    sel = np.nonzero((comp == c) & onroot)[0]
                    lo, hi = v[sel].min(0), v[sel].max(0)
                    k = key((lo + hi) / 2, max(hi[0] - lo[0], hi[1] - lo[1]))
                    groups.setdefault(k, []).append(v[sel])
                    for i in sel:
                        out[i] = k
            assign.append(out)
        G = {k: np.vstack(v) for k, v in groups.items()}

        def near(at):
            return min(G, key=lambda k: np.linalg.norm(G[k] - at, axis=1).min())
        old = self.bones
        top = {}
        for i, b in enumerate(old):
            if i:
                top[i] = i if b.parent == 0 else top[b.parent]
        hang = {}
        for i, b in enumerate(old):
            if i and b.parent == 0:
                sub = [j for j in top if top[j] == i]
                pts = np.vstack([p.mesh.v[p.W[:, sub].sum(1) > 0.5] for p in parts])
                pin = self.pins.get(b.name)
                if isinstance(pin, tuple):
                    k = (storey(pin[1]), -1)
                elif isinstance(pin, str):
                    k = {"own": (max(1, storey(b.head[2])), 100 + i), "core": (storey(b.head[2]), -1), "ground": (0, -1)}[pin]
                elif pin is not None:
                    k = near(pin)
                else:
                    k = key((pts.min(0) + pts.max(0)) / 2 if len(pts) else b.head, 0.0)
                    if k not in groups:
                        k = (k[0], -1)
                hang[i] = k
                groups.setdefault(k, []).append(pts if len(pts) else b.head[None])
        keys_ = sorted(groups)
        used = sorted({k[0] for k in keys_})
        bones = [old[0], Bone("body", -1, (0, 0, 0), (0, 0, 0.3))]
        bones[1].parent = 0
        where = {}
        self.chunks = []
        for n_, k in enumerate(keys_):
            pts = np.vstack(groups[k])
            lo, hi = pts.min(0), pts.max(0)
            c = (lo + hi) / 2
            piv = V(c[0] if k[1] >= 0 else 0, c[1] if k[1] >= 0 else 0, max(0.0, lo[2]))
            if k[1] < 0 and self.cores:
                piv = V(c[0], c[1], piv[2]) if k[0] > 0 else piv
            name = f"c{k[0]}_{n_}"
            where[k] = len(bones)
            bones.append(Bone(name, 1, piv, piv + [0, 0, 0.2]))
            self.chunks.append(dict(name=name, s=used.index(k[0]), whole=k[1] < 0 or k[1] >= 100, piv=piv, c=c, lo=lo, hi=hi, r=rng.random(4)))
        self.nst, self.H = len(used), H
        off = len(bones) - 1
        for i, b in enumerate(old[1:], 1):
            b.parent = where[hang[i]] if b.parent == 0 else b.parent + off
            bones.append(b)
        self.bones = bones
        self.index = {b.name: i for i, b in enumerate(bones)}
        for p, out in zip(parts, assign):
            W = np.zeros((len(p.W), len(bones)))
            W[:, off + 1:] = p.W[:, 1:]
            for i in np.nonzero(p.W[:, 0] > 0)[0]:
                W[i, where[out[i]] if out[i] is not None else 1] = p.W[i, 0]
            p.W = W
        for n, (b, pt) in list(self.points.items()):
            if b == "root":
                self.points[n] = (bones[where[near(pt)]].name, pt)
        self._clips()


# ---------------------------------------------------------------- timing
def secs(x):
    """Seconds as a share of the rally clip."""
    return x / Clock.dur


def windup(t, lag=0.0):
    """Gathering before the hit."""
    h = Clock.hit + lag
    return seg(t, 0.01 + lag * 0.5, h - secs(0.1)) * (1 - seg(t, h - secs(0.1), h + secs(0.03)))


def burst(t, lag=0.0, hold=0.25, end=0.97):
    """The snap at the hit, held for `hold` seconds and then let go."""
    h = Clock.hit + lag
    return snap(t, h - secs(0.08), h + secs(0.14), 2.5) * (1 - seg(t, min(h + secs(0.14 + hold), end - 0.05), end))


def after(t, lag=0.0, n=3.0, end=0.98):
    """A dying wobble after the hit."""
    return bounce(t, Clock.hit + lag, end, n)


def beat(t, at, w=0.2):
    """A sharp thump at `at` that dies away over w seconds."""
    a, b = secs(0.04), secs(w)
    if t < at - a or t > at + b:
        return 0.0
    return seg(t, at - a, at) * (1 - lin(t, at, min(1.0, at + b))) ** 2


def env(t, a, b, c, d):
    """Up from a to b, held, down from c to d."""
    return seg(t, a, b) * (1 - seg(t, c, d))


def arc(t, a, b):
    return math.sin(lin(t, a, b) * math.pi)


def osc(t, hz, ph=0.0):
    """A sine at hz cycles per second, counted from the hit."""
    return math.sin(TAU * ((t - Clock.hit) * Clock.dur * hz + ph))


EASE = {"e": ease, "l": lambda u: u, "s": lambda u: 1 - (1 - u) ** 3, "f": lambda u: u * u, "b": lambda u: back(u, 1.8),
        "i": lambda u: u ** 3}


def mixk(a, b, w):
    return {k: a[k] + (b[k] - a[k]) * w for k in a}


def track(base, *ks):
    """Keyframes over a dict of values: (time, {changes}, easing). Keys
    inherit from the one before; None returns to base."""
    full = [{k: (np.asarray(v, float) if np.ndim(v) else float(v)) for k, v in base.items()}]
    times, eases = [0.0], ["e"]
    for k in ks:
        t, ch = k[0], k[1]
        cur = dict(full[0]) if ch is None else dict(full[-1])
        for n, v in (ch or {}).items():
            assert n in cur, n
            cur[n] = np.asarray(v, float) if np.ndim(v) else float(v)
        full.append(cur); times.append(t); eases.append(k[2] if len(k) > 2 else "e")

    def f(t):
        if t <= 0:
            return dict(full[0])
        for i in range(1, len(full)):
            if t <= times[i]:
                u = (t - times[i - 1]) / max(times[i] - times[i - 1], 1e-9)
                return mixk(full[i - 1], full[i], EASE[eases[i]](u))
        return dict(full[-1])
    return f


# ---------------------------------------------------------------- batches per bone
def gilt_painter(tone=0.0, pal=AURUM):
    def paint(t, L=None):
        v = 0.5 + tone + 0.2 * t.n[:, 2] + (fbm(t.p, 16, 2, 4) - 0.5) * 0.45
        # a soft sheen that turns with the surface
        v = v + 0.1 * np.sin(np.arctan2(t.n[:, 0], t.n[:, 1]) * 3 + t.z * 9)
        if L is not None:
            v = v + 0.14 * L.up + L.k[:, 0]
        return ramp3(pal, v)
    return paint


def steel_painter(tone=0.0):
    pal = ("#26262e", "#40424c", "#5e626c", "#84878e", "#aeaca8")

    def paint(t, L=None):
        v = 0.5 + tone + 0.25 * t.n[:, 2] + (fbm(t.p, 20, 2, 6) - 0.5) * 0.45
        if L is not None:
            v = v + 0.12 * L.up + L.k[:, 0]
        return over(ramp3(pal, v), "#6a4028", sstep(0.6, 0.8, fbm(t.p, 12, 2, 8)) * 0.3)
    return paint


def pole_painter(pal=OAK, tone=0.55, f=1.0):
    """Grain running along round poles (local z)."""
    def paint(t, L):
        a = np.arctan2(L.q[:, 1], L.q[:, 0])
        r = np.maximum(L.h[:, 0], 0.02)
        across = np.where(np.abs(a) < 1.6, a, np.sign(a) * math.pi - a) * r * 1.5
        g = woodgrain(across, L.q[:, 2], L.r, 1.3 * f)
        v = tone + L.k[:, 0] + (L.r - 0.5) * 0.08 + g * 0.12 + 0.12 * t.n[:, 2]
        v = v + 0.1 * np.cos(a * 2 + L.r * 6)
        return ramp3(pal, v)
    return paint


def flat_painter(pal, tone=0.5, f=14, amt=0.4):
    def paint(t, L=None):
        v = tone + 0.18 * t.n[:, 2] + (fbm(t.p, f, 2, 5) - 0.5) * amt
        if L is not None:
            v = v + 0.12 * L.up + L.k[:, 0]
        return ramp3(pal, v)
    return paint


class Kit:
    """Batches of rigid pieces, one per stuff and bone."""

    def __init__(self, T, pal=SAND, post=()):
        self.T, self.pal, self.post = T, pal, list(post)
        self.B = {}
        self.stuffs = {
            "stone": lambda: Batch(stone_painter(pal, edge=0.022, f=1.3, cracks=0.15), ao=0.8, seed=3),
            "wood": lambda: Batch(wood_painter(OAK, tone=0.5, var=0.1, f=1.2), ao=0.7, seed=4),
            "pole": lambda: Batch(pole_painter(), ao=0.7, seed=5, gloss=0.15),
            "gold": lambda: Batch(gilt_painter(0.0), gloss=0.55, metal=0.35, ao=0.6, texel=0.8),
            "brass": lambda: Batch(gilt_painter(-0.05, BRASS), gloss=0.6, metal=0.45, ao=0.6),
            "iron": lambda: Batch(steel_painter(), gloss=0.4, metal=0.3, ao=0.7),
            "rope": lambda: Batch(rope_painter(ROPEG, 0.03), ao=0.6, texel=0.8),
            "gem": lambda: Batch(flat_painter(("#4a0810", "#a01828", "#e04050", "#ffb0b0"), 0.5), gloss=0.9, glow=0.15, ao=0.3),
            "dark": lambda: Batch(lambda t, L: col("#1e1820", len(t.x)), texel=0.3, ao=0),
        }

    def stuff(self, name, make):
        self.stuffs[name] = make

    def __call__(self, name, bone="root"):
        k = (name, bone)
        if k not in self.B:
            b = self.stuffs[name]()
            b.bone = bone
            if name == "stone":
                b.post += self.post
            self.B[k] = b
        return self.B[k]

    def emit(self):
        for b in self.B.values():
            b.emit(self.T)
        self.B = {}


# ---------------------------------------------------------------- solids
def face_out(m, d):
    """Turn an open sheet so that its faces look along d."""
    t = m.v[m.f]
    if np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]).sum(0) @ V(d) < 0:
        return Mesh(m.v, m.f[:, ::-1].copy(), None, m.uv)
    return m


def limb_m(pts, radii, seg=6, n=None, caps=(False, False), up=(0, 0, 1)):
    """A smooth tube through points; radii may be (across, up) pairs."""
    pts = np.asarray(pts, float)
    n = n or len(pts)
    C = spline(pts, n) if n != len(pts) else pts
    return sweep(C, ngon(seg, 1.0), scale=np.asarray(radii, float), caps=caps, up=up, smooth=True)


def hoopm(c, r, h, d=0.012, seg=10, axis=None, inner=0.0, fine=False):
    """A rounded collar around the z axis through c."""
    pr = [(r - inner, -h / 2), (r + d, -h * 0.3), (r + d, h * 0.3), (r - inner, h / 2)] if fine else [(r - inner, -h / 2), (r + d * 1.15, 0.0), (r - inner, h / 2)]
    m = revolve(pr, seg, hard=100)
    return m.xf(None if axis is None else frame(axis), c)


def spear(batch, p, s=1.0, d=(0, 0, 1), seg=8):
    """Collar and faceted point crowning a pole."""
    M = frame(d)
    p = V(p)
    k = lambda pr: [(r * s, z * s) for r, z in pr]
    pr = [(0.05, -0.03), (0.07, -0.012), (0.07, 0.012), (0.045, 0.03), (0.04, 0.065)] if seg > 6 else [(0.05, -0.03), (0.075, 0.0), (0.04, 0.06)]
    batch.add(revolve(k(pr), seg, hard=60), M, p)
    batch.add(revolve(k([(0.04, 0.05), (0.088, 0.11), (0.0, 0.25)]), 4, a0=45, flat=True), M, p)


def acorn(batch, p, d, s=1.0, seg=6):
    """Turned knob ending a crossbar."""
    pr = [(0.03, -0.01), (0.048, 0.005), (0.03, 0.028), (0.052, 0.055), (0.0, 0.12)] if seg > 5 else [(0.03, -0.01), (0.055, 0.04), (0.0, 0.12)]
    batch.add(revolve([(r * s, z * s) for r, z in pr], seg, hard=55), frame(d), p)


def rrect(hx, hy, c=0.0, cx=0.0, cy=0.0):
    return rect(2 * hx, 2 * hy, c) + [cx, cy]


def stack(outline, rows, top=True, bottom=False, soft=0.35, skip=()):
    """Walls lofted through an outline at several heights. rows: [(inset, z)]
    from the bottom up. Each band is shaded on its own, softened by `soft`."""
    p = np.asarray(outline, float)
    if area2(p) < 0:
        p = p[::-1]
        skip = tuple((len(p) - 2 - i) % len(p) for i in skip)
    n = len(p)
    e = norm(np.roll(p, -1, 0) - p)
    en = np.stack([e[:, 1], -e[:, 0], np.zeros(n)], 1)
    R = [np.column_stack([inset(p, i) if i else p, np.full(n, z)]) for i, z in rows]
    F = Faces()
    for k in range(len(rows) - 1):
        di, dz = rows[k + 1][0] - rows[k][0], rows[k + 1][1] - rows[k][1]
        if abs(di) + abs(dz) < 1e-7:
            continue
        for i in range(n):
            if i in skip:
                continue
            j = (i + 1) % n
            Q = [R[k][i], R[k][j], R[k + 1][j], R[k + 1][i]]
            nn = norm(en[i] * dz + UP * di)
            if abs(di) > 1e-6 and abs(dz) > 1e-6 and abs(abs(di) - abs(dz)) < 0.6 * abs(dz):
                s = UP * np.sign(di)
                a, b = (en[i], s) if di > 0 else (s, en[i])
                na, nb = norm(lerp(nn, a, soft)), norm(lerp(nn, b, soft))
            else:
                na = nb = nn
            F.poly(Q, [na, na, nb, nb], [(q[0] + q[1], q[2]) for q in Q])
    cap = lambda q: [(0, i, i + 1) for i in range(1, len(q) - 1)] if len(q) <= 4 else triangulate(q)
    if top:
        F.poly(R[-1], UP, R[-1][:, :2], cap(R[-1][:, :2]))
    if bottom:
        F.poly(R[0], -UP, R[0][:, :2], np.asarray(cap(R[0][:, :2]))[:, ::-1])
    return F.mesh()


def slabm(x0, x1, y0, y1, z0, z1, bev=0.015, cut=0.0, top=True, bottom=False, skip=(), taper=0.0):
    """An axis aligned block with a chamfered top. skip takes sides f b l r."""
    o = np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], float)
    if cut:
        o = rrect((x1 - x0) / 2, (y1 - y0) / 2, cut, (x0 + x1) / 2, (y0 + y1) / 2)
    sk = [{"b": 0, "r": 1, "f": 2, "l": 3}[s] for s in skip] if not cut else ()
    rows = [(0, z0), (taper, z1 - bev), (taper + bev, z1)] if bev else [(0, z0), (taper, z1)]
    return stack(o, rows, top, bottom, skip=sk)


def walls(C, pal, top=None, **kw):
    """Masonry on upright faces, paving on level ones."""
    kw.setdefault("gap", 0.006); kw.setdefault("bev", 0.02)

    def f(t):
        s, z = box_s(t)
        c = masonry(C, s, z, t.p, pal, **kw)
        flat = np.abs(t.n[:, 2]) > 0.7
        if flat.any():
            q = top(t) if top else masonry(C, t.y + 1.7, t.x + 3.0, t.p, pal, **kw) * 1.04
            c = np.where(flat[:, None], q * np.where(t.n[:, 2:] > 0, 1.0, 0.6), c)
        return c
    return f


def blocks_row(batch, a, b, z0, z1, depth, n, bev=0.018, gap=0.008, jit=0.005, tone=0.0, vary=0.25, cheap=True, out=None):
    """A row of fitted blocks whose outer face runs from a to b (xy). The
    outside is to the right of a -> b unless `out` says otherwise."""
    a, b = V(a[0], a[1], 0), V(b[0], b[1], 0)
    L = np.linalg.norm(b - a); T_ = (b - a) / L
    O = V(T_[1], -T_[0], 0) if out is None else V(out[0], out[1], 0)
    rng = batch.rng
    w = rng.uniform(1 - vary, 1 + vary, n); w = w / w.sum() * L
    M = np.stack([np.cross(O, UP), O, UP], 1)
    s = 0.0
    for i in range(n):
        ww = w[i]; mid = a + T_ * (s + ww / 2); s += ww
        h = (z1 - z0) + rng.uniform(-jit, jit)
        c = mid - O * (depth / 2 - rng.uniform(-jit, jit)) + UP * (z0 + h / 2)
        stone(batch, c, (ww - gap, depth, h), M, bev, ("-z", "-y"), tone + rng.uniform(-0.03, 0.03), jit * 0.6, cheap)


# ---------------------------------------------------------------- cloth
def hem_of(kind, cut=0.2):
    """Breakpoints (across -1..1, reach 0..1) of a banner's free edge."""
    if kind == "swallow":
        return [(-1, 1), (0, 1 - cut), (1, 1)]
    if kind == "point":
        return [(-1, 1 - cut), (0, 1), (1, 1 - cut)]
    if kind == "triple":
        return [(-1, 1), (-0.5, 1 - cut), (0, 1), (0.5, 1 - cut), (1, 1)]
    if kind == "quad":
        return [(-1 + i / 3, 1 - cut * (i % 2)) for i in range(7)]
    return [(-1, 1), (1, 1)]


def edge_dist(x, y, P):
    """Distance from points to an open polyline."""
    d = np.full_like(x, 9.0)
    for a, b in zip(P, P[1:]):
        d = np.minimum(d, sd_seg(x, y, a[0], a[1], b[0], b[1], 0.0))
    return d


class Cloth:
    """A sheet of cloth fixed along one edge and carried by bone chains.

    O is the middle of the fixed edge, A runs across it, D runs out along
    the cloth and N is the side it faces. The sheet spans `half` either
    side of O and reaches L along D. `shape(a, s)` may move points of the
    flat layout (a across in -1..1, s along in 0..1) and returns (across,
    along) in model units."""

    def __init__(self, T, name, O, A, D, N, L, half, cols, rows, shape, parent="root", anchor=True, bones=4, chains=1,
                 spread=0.55, relief=None, spine=None):
        self.T, self.name = T, name
        self.O, self.A, self.D, self.N = V(O), norm(A), norm(D), norm(N)
        self.L, self.half, self.nb = L, half, bones
        self.spine = spine or (lambda s: (0.0, s * L, 0.0))
        self.anchor = parent
        if anchor:
            self.anchor = name
            T.bone(name, parent, self.O, self.O + self.D * 0.1)
        self.offs = [0.0] if chains == 1 else [-spread, spread]
        self.chains = []
        for k, o in enumerate(self.offs):
            pts = [self.world(*self._on(o, i / bones)) for i in range(bones + 1)]
            self.chains.append(T.chain(f"{name}{'ab'[k] if chains > 1 else ''}", self.anchor, pts))
        self.pinned = chains > 1
        # grid
        cols, rows = np.asarray(cols, float), np.asarray(rows, float)
        P, UV = [], []
        for s in rows:
            pr, ur = [], []
            for a in cols:
                x, y = shape(a, s)
                z = relief(x, y) if relief else 0.0
                pr.append(self.world(x, y, z)); ur.append((x, y))
            P.append(pr); UV.append(ur)
        self.mesh = face_out(grid(np.array(P), False, uv=np.array(UV)), self.N)
        self.mesh.normals()
        self.limit = None

    def _on(self, o, s):
        x, y, z = self.spine(s)
        return x + o * self.half, y, z

    def world(self, x, y, z=0.0):
        return self.O + self.A * x + self.D * y + self.N * z

    def local(self, P):
        q = np.asarray(P) - self.O
        return q @ self.A, q @ self.D, q @ self.N

    def weights(self, P):
        x, y, _ = self.local(P)
        n = self.nb
        s = np.clip(y / self.L * n, 0, n)
        W = {}
        if self.pinned:
            # the fixed edge stays with the anchor
            wa = sstep(0.75, 0.0, s)
            c = np.clip(s - 0.5, 0, n - 1)
            o = self.offs[1] * self.half
            side = sstep(-o * 1.3, o * 1.3, x)
            W[self.anchor] = wa
            share = [(1 - side) * (1 - wa), side * (1 - wa)]
        else:
            c = np.clip(s - 0.5, 0, n - 1)
            share = [np.ones_like(s)]
        for ch, k in zip(self.chains, share):
            for i, b in enumerate(ch):
                W[b] = np.clip(1 - np.abs(c - i), 0, 1) * k + 1e-7 * (i == 0)
        return W

    def emit(self, paint, texel=2.0, ao=0.35, glow=0.0):
        self.T.add(self.mesh, self.weights, painted(paint, gloss=0.04, glow=glow), texel=texel, ao=ao)
        return self

    def bone_at(self, f):
        return self.chains[0][min(self.nb - 1, int(f * self.nb))]

    # ---- motion, in absolute degrees per segment
    def pose(self, p, k, swing, sway=None, twist=None):
        """swing > 0 carries the cloth toward N, sway > 0 toward A."""
        ch = self.chains[k]
        ax_s, ax_w = np.cross(self.D, self.N), np.cross(self.D, self.A)
        prev = np.zeros(3)
        for i, b in enumerate(ch):
            cur = np.array([swing[i], 0 if sway is None else sway[i], 0 if twist is None else twist[i]])
            r = cur - prev; prev = cur
            if r[0]: p.turn(b, ax_s, r[0])
            if r[1]: p.turn(b, ax_w, r[1])
            if r[2]: p.turn(b, self.D, r[2])

    def furl(self, t0=0.55, curl=70, side=1.0):
        """Unroll the cloth as the tower rises and is upgraded."""
        ax = np.cross(self.D, self.N)

        def mk(a, b):
            def f(p, t):
                u = lin(t, a, b)
                if u >= 1:
                    return
                k = 1 - back(u, 1.3)
                for ch in self.chains:
                    p.scale(ch[0], max(TINY, 0.2 + 0.8 * snap(t, a, a + (b - a) * 0.6)))
                    for i, bn in enumerate(ch):
                        p.turn(bn, ax, side * curl * k * (0.5 if i == 0 else 1.0))
            return f
        self.T.also("build", mk(t0, 1.0))
        self.T.also("upgrade", mk(t0 - 0.12, 0.95))

    def drive(self, fn, idle=False):
        """Add motion: fn(t, u, o) -> (swing, sway, twist) in absolute
        degrees for the segment ending at u (0..1 along) of the chain at
        offset o (-1, 0 or 1)."""
        n = self.nb
        offs = [0 if not o else (1 if o > 0 else -1) for o in self.offs]

        def run(p, t):
            for k, o in enumerate(offs):
                r = np.array([fn(t, (i + 1) / n, o) for i in range(n)], float)
                r[0, 2] = 0.0
                if self.limit is not None:
                    r[:, 0] = np.where(r[:, 0] < 0, r[:, 0] * self.limit, r[:, 0])
                self.pose(p, k, r[:, 0], r[:, 1], r[:, 2])
        (self.T.add_move if idle else self.T.on_rally)(run)
        return self


def hang_idle(C, amp=1.0, ph=0.0, lean=4.0, cycles=2, back_=0.3):
    """A breeze rippling down a hanging banner. `lean` holds the cloth off
    whatever stands behind it; back_ limits how far it swings in."""
    C.limit = back_
    two = 0.6 if len(C.chains) > 1 else 1.0

    def f(t, u, o):
        gust = 0.75 + 0.25 * wave(t, ph + 0.1)
        q = ph + o * 0.09
        sw = lean * (0.6 + 0.8 * u) + amp * gust * (3 + 13 * u) * (wave(t, q - 0.55 * u, cycles) + 0.35 * wave(t, q * 2 + 0.3 - 0.8 * u, cycles + 1))
        wy = amp * (1.5 + 6 * u) * wave(t, ph + 0.25 - 0.4 * u, 1) + amp * 2.5 * u * wave(t, ph - 0.6 * u, cycles)
        tw = amp * two * (4 + 10 * u) * wave(t, ph + 0.6 - 0.5 * u, 1)
        return sw, wy, tw
    return C.drive(f, True)


def billow(C, power=1.0, lag=0.0, hold=0.25, flare=1.0, side=1.0, hz=3.0, lift=1.0):
    """The cloth gathers, snaps outward and streams, then settles."""
    two = 0.5 if len(C.chains) > 1 else 1.0

    def f(t, u, o):
        g = lag + secs(0.1 * u + (0.03 if o > 0 else 0))
        w, b, a = windup(t, g * 0.6), burst(t, g, hold), after(t, g + secs(0.06), 3.0)
        up = (34 - 22 * u) * b + (10 + 26 * u) * burst(t, g + secs(0.11), hold * 0.5)
        sw = -10 * w * (0.5 + u) + up * lift + (6 + 20 * u) * osc(t, hz, -u * 0.9 + o * 0.1) * b + 14 * u * a
        wy = o * flare * (5 + 9 * u) * b + side * (3 + 9 * u) * osc(t, hz * 0.52, -u * 0.6) * b - 3 * w * side
        tw = side * two * (8 + 16 * u) * osc(t, hz * 0.62, -u * 0.7) * b
        return sw * power, wy * power, tw * power
    return C.drive(f)


def pump(C, beats, power=1.0, lag=0.0):
    """A kick runs down the cloth on every beat."""
    def f(t, u, o):
        k = 0.0
        for j, b in enumerate(beats):
            b0 = b + lag + secs(0.12 * u)
            k += beat(t, b0, 0.3) * (1.0 if (o == 0 or (j % 2 == 0) == (o > 0)) else 0.6)
        return power * (14 + 22 * u) * k, 0.0, power * 8 * u * k
    return C.drive(f)


def fly_idle(C, amp=1.0, ph=0.0, cycles=3, droop=0.0):
    """A pennant fluttering. A points up."""
    def f(t, u, o):
        gust = 0.8 + 0.2 * wave(t, ph + 0.2)
        sw = amp * gust * (6 + 22 * u) * wave(t, ph - 0.75 * u, cycles) + 4 * amp * wave(t, ph + 0.4 - 0.3 * u)
        wy = -droop * u + amp * (2 + 7 * u) * wave(t, ph + 0.3 - 0.6 * u, cycles - 1)
        tw = amp * (6 + 14 * u) * wave(t, ph + 0.1 - 0.7 * u, cycles)
        return sw, wy, tw
    return C.drive(f, True)


def fly_snap(C, power=1.0, lag=0.0, hold=0.3, hz=3.5, lift=1.0):
    def f(t, u, o):
        g = lag + secs(0.08 * u)
        w, b, a = windup(t, g * 0.5), burst(t, g, hold), after(t, g + secs(0.07), 3.5)
        sw = -25 * w * (0.4 + u) + (10 + 34 * u) * osc(t, hz, -u) * b + 20 * u * a
        wy = -(18 + 22 * u) * w + (22 - 6 * u) * b * lift + 10 * u * osc(t, hz * 0.7, -u) * b + 8 * a
        tw = (10 + 24 * u) * osc(t, hz * 0.8, -u * 0.8) * b
        return sw * power, wy * power, tw * power
    return C.drive(f)


def cloth_base(x, y, L, pal, fold, seed=0, tone=0.0):
    """Painted folds and weave."""
    v = 0.56 + tone + 0.2 * fold - 0.16 * (y / L) + 0.06
    v = v + (n2(x * 26 + seed, y * 5, 1, 3) - 0.5) * 0.2 + (n2(x * 90, y * 90, 1, 7) - 0.5) * 0.06
    return ramp3(pal, v)


def banner(T, name, top, d, w, h, charge="lion", hem="triple", cut=0.2, pal=BLUE, trim=GILT, bones=4, chains=1,
           sub=2, rows=10, size=0.8, at=0.42, border=0.075, folds=2.5, depth=1.0, sag=0.0, flare=0.0, texel=2.0,
           parent="root", anchor=True, seed=0, inner=False, bow=0.0, bold=0.0, tone=0.0, gem="#c02030", head=True):
    """A hanging banner whose top edge is centred on `top`, facing d.
    size: half height of the charge as a share of the half width."""
    top, d = V(top), norm(V(d[0], d[1], 0))
    X = np.cross(UP, d)
    H = np.array(hem_of(hem, cut))
    reach = lambda a: np.interp(a, H[:, 0], H[:, 1])
    cols = [lerp(a, b, i / sub) for a, b in zip(H[:-1, 0], H[1:, 0]) for i in range(sub)] + [1.0]
    if len(H) == 2:
        cols = list(np.linspace(-1, 1, max(sub, 4) + 1))
    hw = w / 2
    knee = 1 - cut - 0.12

    def width(s):
        return hw * (1 + flare * s)

    def shape(a, s):
        r = float(reach(a))
        ss = s if s <= knee else knee + (s - knee) / (1 - knee) * (r - knee)
        return a * width(ss), ss * h + sag * (1 - a * a) * max(0.0, 1 - s * 4)
    ph = seed * 1.7

    def foldf(x, y):
        u = x / hw
        return np.sin(u * math.pi * folds * 0.5 + 0.7 + ph + y / h * 1.6) * 0.75 + 0.25 * np.sin(u * math.pi * folds * 1.1 + ph * 2 - y / h * 2)

    def relief(x, y):
        s = y / h
        return depth * w * 0.035 * float(foldf(x, y)) * (0.35 + 0.65 * min(1, s * 1.5)) + bow * s * s
    C = Cloth(T, name, top, X, -UP, d, h, hw, cols, np.linspace(0, 1, rows + 1), shape, parent, anchor, bones, chains, relief=relief)
    # outline for the border
    edge = [(width(0) * -1, -0.2)] + [(a * width(r), r * h) for a, r in H] + [(width(0), -0.2)]
    bw = w * border
    aa = 0.0045 if w > 0.4 else 0.004
    E = Charge.get(charge) if charge else None
    es = hw * size
    ey = h * at

    def paint(t):
        x, y = t.u, t.v
        fo = foldf(x, y) * (0.45 + 0.55 * np.clip(y / h * 1.6, 0, 1))
        c = cloth_base(x, y, h, pal, fo, seed, tone)
        c = c * (1 - 0.3 * (1 - sstep(0, 0.07 * h + 0.02, y)))[:, None]
        e = edge_dist(x, y, edge)
        if head:
            e = np.minimum(e, y + bw * 0.35)
        # a dark seam inside the border
        c = c * (1 - 0.35 * (1 - sstep(bw, bw * 1.7, e)))[:, None]
        if E is not None:
            c = E.paint(c, x / es, (ey - y) / es, trim, aa=aa / es, tone=0.1 * fo, bold=bold, gem=gem)
        g = 1 - sstep(bw - aa, bw + aa, e)
        gv = 0.58 + 0.16 * fo - 0.12 * y / h + 0.2 * (1 - sstep(0, bw * 0.5, np.abs(e - bw * 0.45))) - 0.25 * sstep(bw * 0.7, bw, e) - 0.12 * (1 - sstep(0, bw * 0.2, e))
        if inner:
            g2 = 1 - sstep(bw * 0.12, bw * 0.12 + aa * 1.5, np.abs(e - bw * 1.55))
            g = np.maximum(g, g2 * 0.9)
        return over(c, ramp3(trim, gv), g)
    C.emit(paint, texel)
    C.mid = C.world(0, ey, 0.03)
    C.w, C.h = w, h
    return C


def pennant(T, name, top, d, L, h, charge=None, kind="swallow", pal=RED, trim=GILT, bones=4, cols=14, rows=8, droop=0.12,
            taper=0.25, cut=0.3, border=0.07, size=0.62, at=0.33, texel=2.0, parent="root", anchor=True, seed=0, depth=1.0,
            face=None, bold=0.0, tone=0.0):
    """A pennant flying from a pole along d, its upper fixed corner at `top`."""
    top, d = V(top), norm(d)
    N = norm(np.cross(d, UP)) if face is None else norm(face)
    A = norm(np.cross(N, d))
    if A[2] < 0:
        A = -A
    O = top - A * h / 2
    sgn = 1.0 if np.cross(UP, N) @ d > 0 else -1.0   # viewer's right along d?

    def mid(s):
        return -droop * L * s ** 1.5 + 0.03 * L * math.sin(s * 5 + seed) * s

    def half(s):
        if kind == "streamer":
            return h / 2 * max(0.04, (1 - s) ** 0.85)
        return h / 2 * (1 - taper * s)

    def reach(a):
        return 1 - cut * (1 - abs(a)) if kind == "swallow" else 1.0
    knee = 1 - cut - 0.1 if kind == "swallow" else 2.0

    def shape(a, s):
        r = reach(a)
        ss = s if s <= knee else knee + (s - knee) / (1 - knee) * (r - knee)
        return mid(ss) + a * half(ss), ss * L

    def foldf(x, y):
        return np.sin(y / L * 9 - x / h * 1.5 + seed)

    def relief(x, y):
        s = y / L
        return depth * L * 0.035 * float(foldf(x, y)) * min(1, s * 2.5)
    cs = np.linspace(-1, 1, rows + 1)
    C = Cloth(T, name, O, A, d, N, L, h / 2, cs, np.linspace(0, 1, cols + 1), shape, parent, anchor, bones, 1,
              relief=relief, spine=lambda s: (mid(s), s * L, 0.0))
    ss = np.linspace(0, 1, 12)
    if kind == "swallow":
        up_ = [shape(1, s) for s in ss]; lo_ = [shape(-1, s) for s in ss[::-1]]
        edge = up_ + [shape(0, 1)] + lo_ + [up_[0]]
    else:
        edge = [shape(1, s) for s in ss] + [shape(-1, s) for s in ss[::-1]]
        edge.append(edge[0])
    bw = h * border
    aa = 0.004
    E = Charge.get(charge) if charge else None
    es = h / 2 * size
    ey, ex = L * at, mid(at)

    def paint(t):
        x, y = t.u, t.v
        fo = foldf(x, y) * (0.3 + 0.7 * np.clip(y / L * 2, 0, 1))
        c = cloth_base(y, (h / 2 - x) * 0.8 + y * 0.3, L, pal, fo, seed, tone)
        c = c * (1 - 0.25 * (1 - sstep(0, 0.06, y)))[:, None]
        if E is not None:
            c = E.paint(c, sgn * (y - ey) / es, (x - ex) / es, trim, aa=aa / es, tone=0.1 * fo, bold=bold)
        if not border:
            return c
        e = edge_dist(x, y, edge)
        c = c * (1 - 0.3 * (1 - sstep(bw, bw * 1.7, e)))[:, None]
        g = 1 - sstep(bw - aa, bw + aa, e)
        gv = 0.6 + 0.16 * fo + 0.18 * (1 - sstep(0, bw * 0.5, np.abs(e - bw * 0.45))) - 0.22 * sstep(bw * 0.7, bw, e)
        return over(c, ramp3(trim, gv), g)
    C.emit(paint, texel)
    C.mid = C.world(ex, ey, 0.0)
    return C


# ---------------------------------------------------------------- fittings
def crossbar(K, c, d, half, r=0.026, bone="root", stuff="pole", ends="gold", tabs=(), tab="gold", knob_s=None, seg=7, tabw=0.05):
    """A bar across the facing d with turned ends and loops for the cloth."""
    c, d = V(c), norm(d)
    X = np.cross(UP, d)
    pole(K(stuff, bone), c - X * half, c + X * half, r, seg=seg, caps=(False, False))
    ks = knob_s or r / 0.03
    for s in (-1, 1):
        acorn(K(ends, bone), c + X * half * s, X * s, ks, 6 if seg > 6 else 5)
    for u in tabs:
        K(tab, bone).add(hoopm(c + X * u, r * 0.9, tabw, r * 0.5, min(seg, 6), X))
    return X


def medallion(K, c, d, r, bone="root", stuff="gold", seg=10):
    """A round boss with a raised cross, as on the bar of a standard."""
    M = facing(d)
    c = V(c)
    b = K(stuff, bone)
    b.add(revolve([(r, -r * 0.3), (r * 1.05, r * 0.1), (r * 0.8, r * 0.3), (0, r * 0.25)], seg, hard=50), M, c)
    for a in (0, 90):
        b.add(cbox((r * 0.13, r * 0.55, r * 0.1), 0.0, ("-z",)), M @ rotm(0, 0, a), c + M[:, 2] * r * 0.34, k=(0.15,))


def staff(K, a, b, r0, r1=None, bone="root", stuff="pole", seg=8, bands=(), band="gold", tip=1.0, tipstuff="gold"):
    a, b = V(a), V(b)
    r1 = r1 or r0 * 0.85
    pole(K(stuff, bone), a, b, r0, r1, seg=seg, caps=(False, tip == 0))
    for f in bands:
        K(band, bone).add(hoopm(lerp(a, b, f), lerp(r0, r1, f) * 0.95, r0 * 0.9, r0 * 0.28, seg))
    if tip:
        spear(K(tipstuff, bone), b, r1 / 0.045 * tip, b - a, seg)


# ---------------------------------------------------------------- drums
HIDE = ("#8a6a48", "#b89870", "#dcc4a0", "#f0e2c4", "#fff8e4")


def thump(T, bone, beats, hop=0.04, swell=0.12, tilt=(1, 0, 0), rock=8.0):
    """A drum jumps and swells on every beat of the rally."""
    def f(p, t):
        k = sum(beat(t, b, 0.22) for b in beats)
        w = sum(bounce(t, b, min(1.0, b + secs(0.4)), 2.0) for b in beats)
        p.scale(bone, 1 + swell * min(k, 1.3))
        p.move(bone, z=hop * min(k, 1.3))
        p.turn(bone, tilt, rock * w)
    T.on_rally(f)


def hide_paint(c, M, R):
    def head(t):
        q = (t.p - c) @ M
        rr = np.hypot(q[:, 0], q[:, 1]) / R
        return ramp3(HIDE, 0.75 - 0.45 * sstep(0.55, 0.95, rr) - 0.15 * (1 - sstep(0.1, 0.45, rr)) + (noise(t.p, 25, 1) - 0.5) * 0.2)
    return head


def war_drum(T, K, name, c, axis, R=0.16, L=0.24, parent="root", seg=10, pivot=None, hoop="iron", cord="#d8c090", both=False):
    """A barrel war drum: oak staves, iron hoops, laced cords and a hide
    head facing along `axis`. Returns the centre of the head."""
    c, axis = V(c), norm(axis)
    M = facing(axis, (0, 0, 1) if abs(axis[2]) < 0.95 else (0, 1, 0))
    piv = c - axis * L / 2 if pivot is None else V(pivot)
    T.bone(name, parent, piv, c)
    h = L / 2
    prof = [(R * 0.9, -h), (R, 0), (R * 0.92, h)]
    girth = TAU * R

    def staves(t):
        q = (t.p - c) @ M
        a = (np.arctan2(q[:, 1], q[:, 0]) / TAU) % 1
        cc = planks(a * girth, q[:, 2], t.p, girth / 12, OAK, tone=0.58, seed=3, gap=0.006, f=1.4)
        v = np.clip((q[:, 2] + h * 0.7) / (h * 1.4), 0, 1)
        zig = np.abs(((a * 8) % 1) * 2 - 1)
        per = girth / 16
        dist = np.abs(v - zig) * h * 1.4 / math.sqrt(1 + (h * 1.4 / per) ** 2)
        cc = cc * (0.85 + 0.2 * v)[:, None] * (1 - 0.4 * (1 - sstep(0.008, 0.02, dist)))[:, None]
        return over(cc, shade(cord, 0.75 - dist * 30), 1 - sstep(0.007, 0.011, dist))
    surface(T, revolve(prof, seg, hard=60).xf(M, c), staves, bone=name, texel=1.1, ao=0.7)
    ir = K(hoop, name)
    ir.add(revolve([(R * 0.95, h - 0.05), (R * 1.06, h - 0.01), (R * 0.9, h + 0.01)], seg, hard=60), M, c, k=(0.08,))
    ir.add(revolve([(R * 0.98, -h - 0.005), (R * 1.05, -h + 0.025), (R * 0.95, -h + 0.05)], seg, hard=60), M, c)
    heads = [revolve([(R * 0.93, h + 0.004), (0, h + 0.012)], seg, hard=80)]
    if both:
        heads.append(revolve([(0, -h), (R * 0.92, -h)], seg))
    surface(T, join(heads).xf(M, c), hide_paint(c, M, R), bone=name, texel=1.0, ao=0.4)
    return c + axis * h


def field_drum(T, K, name, c, R=0.13, H=0.2, parent="root", seg=10, pal=ROYAL, tilt=None):
    """An upright drum with a painted shell, gilt hoops and zigzag cords."""
    c = V(c)
    M = np.eye(3) if tilt is None else tilt
    T.bone(name, parent, c, c + UP * H)
    shell = revolve([(R, 0.03), (R, H - 0.03)], seg, hard=60).xf(M, c)
    n = 8

    def paint(t):
        q = (t.p - c) @ M
        a = (np.arctan2(q[:, 0], q[:, 1]) / TAU) % 1 * n
        v = np.clip((q[:, 2] - 0.035) / (H - 0.07), 0, 1)
        zig = np.abs((a % 1) * 2 - 1)
        per = TAU * R / n
        dist = np.abs(v - zig) * (H - 0.07) / math.sqrt(1 + ((H - 0.07) / (per / 2)) ** 2)
        cc = ramp3(pal, 0.45 + 0.25 * v + (noise(t.p, 30, 2) - 0.5) * 0.2)
        cc = cc * (1 - 0.35 * (1 - sstep(0.008, 0.02, dist)))[:, None]
        return over(cc, ramp3(GILT, 0.75 - dist * 30), 1 - sstep(0.007, 0.011, dist))
    surface(T, shell, paint, bone=name, texel=1.4, ao=0.6, gloss=0.3)
    gd = K("gold", name)
    gd.add(revolve([(R * 1.07, 0.0), (R * 1.08, 0.035), (R * 0.97, 0.045)], seg, hard=50), M, c)
    gd.add(revolve([(R * 0.97, H - 0.045), (R * 1.09, H - 0.02), (R * 0.9, H + 0.005)], seg, hard=60), M, c)
    skin = revolve([(R * 0.93, H), (0, H + 0.01)], seg, hard=80).xf(M, c)
    surface(T, skin, hide_paint(c, M, R), bone=name, texel=1.0, ao=0.4)
    return c + M @ V(0, 0, H)


def drummer(f, heads, beats, L=0.17, power=1.0, cheer=None, lift=1.0, **kw):
    """Give figure f two mallets and a rhythm. heads: world points struck
    by the right and left hands. beats: [(time, 'R' | 'L' | 'B')].
    cheer: (t0, t1) when both mallets are flung up."""
    R0 = 0.15
    hit = {}
    for sd, sg, w in (("R", 1, heads[0]), ("L", -1, heads[1])):
        tgt = f.loc(w) + V(0, 0, 0.035)
        # the hand strikes from beside the chest, down onto the skin
        d = norm(tgt - V(sg * 0.14, 0.08, 0.27))
        d = norm(V(d[0], d[1], min(d[2], -0.4)))
        hit[sd] = (tgt, d, sg)
    rest = {}
    for sd, (tgt, d, sg) in hit.items():
        rd = norm(V(d[0], d[1], 0.15))
        g = tgt - d * L + V(0, -0.01, 0.05)
        rest[sd] = (g, rd)
        give_mallet(f, "m" + sd.lower(), sd, g, rd, L, **kw)

    def lift_of(sd, t):
        """0 on the skin, 1 raised."""
        mine = [b for b, w in beats if w in (sd, "B")]
        if not mine:
            return R0, 0.0
        first = mine[0]
        if t < first:
            up = seg(t, max(0.0, first - secs(0.6)), first - secs(0.1))
            return lerp(R0, 1.25, up) * (1 - fall(t, first - secs(0.11), first - secs(0.01), 2)), 1 - seg(t, 0, first * 0.5)
        for a, b in zip(mine, mine[1:]):
            if t < b:
                gap = b - a
                top = min(1.0, 0.45 + gap * Clock.dur * 2.2)
                dn = min(secs(0.08), gap * 0.4)
                return top * seg(t, a + secs(0.04), b - dn) * (1 - fall(t, b - dn, b - secs(0.01), 2)), 0.0
        last = mine[-1] + secs(0.04)
        return R0 * seg(t, last, last + secs(0.25)) + 0.5 * arc(t, last, last + secs(0.3)), seg(t, last, min(1.0, last + secs(0.35)))

    allb = [b for b, _ in beats]

    def act(t):
        k = {n: (np.asarray(v, float).copy() if np.ndim(v) else float(v)) for n, v in f.base.items()}
        w = windup(t)
        th = min(1.2, sum(beat(t, b, 0.2) for b in allb))
        on = env(t, allb[0] - secs(0.1), allb[0], allb[-1], min(1.0, allb[-1] + secs(0.3)))
        sway = sum((1 if s_ == "R" else -1 if s_ == "L" else 0) * beat(t, b + secs(0.03), 0.25) for b, s_ in beats)
        k["lean"] = -10 * w * power + 5 * on + 7 * th
        k["nod"] = -15 * w - 4 * on + 12 * th
        k["z"] = 0.03 * w * power
        k["size"] = 1 + 0.06 * w - 0.05 * th
        k["tilt"] = 6 * sway; k["turn"] = 10 * sway
        if cheer:
            c = env(t, cheer[0], cheer[0] + secs(0.12), cheer[1] - secs(0.2), cheer[1])
            k["lean"] -= 22 * c; k["nod"] -= 20 * c; k["z"] += 0.08 * arc(t, cheer[0], cheer[0] + secs(0.35))
        return k

    def fix(k, t, clock):
        for sd, (tgt, d, sg) in hit.items():
            key = "m" + sd.lower()
            g_hit = f.to_body(k, f.W(tgt))
            Rb = rotm(k["lean"], k["tilt"], -k["turn"])
            dh = Rb.T @ d
            tap = R0 + 0.15 * max(0.0, wave(clock, (0.0 if sd == "R" else 0.5) + f.ph, 4))
            if t is None:
                u = tap
            else:
                u, r = lift_of(sd, t)
                u = u + (tap - R0) * r
                if cheer:
                    u = max(u, 1.4 * env(t, cheer[0], cheer[0] + secs(0.12), cheer[1] - secs(0.2), cheer[1]))
            g0 = g_hit - dh * L
            side = norm(np.cross(dh, UP))
            dd = axis_angle(side, 90 * u) @ dh
            dd = norm(dd + V(sg * 0.8, 0, 0) * max(0.0, u - 0.2))
            k[key] = g0 + V(sg * 0.08, 0.02, 0.13) * u * power * lift
            k[key + "d"] = dd
            k[key + "u"] = np.cross(side, dd)
    idle = None
    return idle, act, fix


# ---------------------------------------------------------------- masonry
def step_ring(batch, x0, x1, y0, y1, z0, z1, depth=0.12, size=0.2, bev=0.02, sides="fblr", jit=0.005, tone=0.0, cheap=True, gap=0.008):
    """Fitted blocks around the rim of a rectangular step. Front and back
    rows run the full width; the side rows fit between them."""
    n = lambda L: max(1, int(round(L / size)))
    if "f" in sides: blocks_row(batch, (x1, y1), (x0, y1), z0, z1, depth, n(x1 - x0), bev, gap, jit, tone, cheap=cheap)
    if "b" in sides: blocks_row(batch, (x0, y0), (x1, y0), z0, z1, depth, n(x1 - x0), bev, gap, jit, tone, cheap=cheap)
    ya = y0 + (depth if "b" in sides else 0); yb = y1 - (depth if "f" in sides else 0)
    if "r" in sides: blocks_row(batch, (x1, ya), (x1, yb), z0, z1, depth, n(yb - ya), bev, gap, jit, tone, cheap=cheap)
    if "l" in sides: blocks_row(batch, (x0, yb), (x0, ya), z0, z1, depth, n(yb - ya), bev, gap, jit, tone, cheap=cheap)


def paving(C, pal, k=1.0, **kw):
    kw.setdefault("gap", 0.006); kw.setdefault("bev", 0.02)
    return lambda t: masonry(C, t.x + 2.3, t.y + 3.1, t.p, pal, **kw) * k


def proud(batch, o, M, spots, d=0.018, tone=0.04):
    """A few stones standing proud of a flat wall: [(x, y, w, h)]."""
    for x, y, w, h in spots:
        tile(batch, V(o) + M @ V(x, y, -0.004), M, w, h, d, tone=tone, jit=0.003)


FRONT, BACK, RIGHT, LEFT = facing((0, 1, 0)), facing((0, -1, 0)), facing((1, 0, 0)), facing((-1, 0, 0))


# ---------------------------------------------------------------- the eagle
def loft_z(rows, seg=10, cap0=False, cap1=True):
    """Smooth body through horizontal sections (z, cy, rx, ry[, cx]).
    uv = (around 0..1 from the front, z)."""
    a = np.linspace(0, TAU, seg + 1)
    P, UV = [], []
    for r in rows:
        z, cy, rx, ry = r[:4]; cx = r[4] if len(r) > 4 else 0.0
        P.append(np.stack([cx + rx * np.sin(a), cy + ry * np.cos(a), np.full(seg + 1, z)], 1))
        UV.append(np.stack([a / TAU, np.full(seg + 1, z)], 1))
    P, UV = np.array(P), np.array(UV)
    m = grid(P, False, uv=UV)
    m.f = m.f[:, ::-1].copy()
    parts = [m]
    for cap, i, s in ((cap0, 0, -1), (cap1, len(rows) - 1, 1)):
        if cap:
            c = P[i, :-1].mean(0)
            v = np.vstack([P[i], c]); uv = np.vstack([UV[i], UV[i].mean(0)])
            f = np.array([(j, j + 1, seg + 1) if s < 0 else (j + 1, j, seg + 1) for j in range(seg)])
            parts.append(Mesh(v, f, None, uv))
    o = join(parts)
    o.n = vnormals(o.v, o.f)
    return o


def scales(u, v, n, h):
    """Overlapping feathers in rows: returns a shade offset."""
    zz = v / h
    row = np.floor(zz)
    g = (u * n + 0.5 * row) % 1
    f = 1 - (zz - row)
    e = f + 0.6 * (np.abs(g - 0.5) * 2) ** 2
    return 0.25 * f - 0.1 - 0.5 * sstep(0.9, 1.1, e) - 0.1 * (1 - sstep(0, 0.25, f))


def wing_mesh(span=0.34, n=6, th=0.016):
    """Right wing of an eagle in the xz plane, root at the origin, reaching
    toward +x. Returns (mesh, wrist, leading edge). uv = (span 0..1, chord 0..1)."""
    lead = spline([(0.0, 0.0), (0.13, 0.03), (0.22, 0.16), (0.29, 0.31), (0.42, 0.39), (0.65, 0.41), (1.0, 0.52)], 80)
    at = lambda u: lead[int(round(min(max(u, 0), 1) * 79))]

    def trail(u):
        a = math.radians(np.interp(u, [0, 0.25, 0.45, 0.7, 1.0], [-75, -58, -38, -16, 6]))
        ln = np.interp(u, [0, 0.2, 0.45, 0.7, 1.0], [0.5, 0.6, 0.68, 0.68, 0.56])
        return np.array([math.cos(a), math.sin(a)]) * ln
    cols = []
    for i in range(n):
        a, b = i / n, (i + 1) / n
        cols += [(a, 0.82), (lerp(a, b, 0.5), 1.0)]
    cols.append((1.0, 0.95))
    cupf = lambda u, v: -0.07 * span * math.sin(u * math.pi * 0.9) * (0.3 + v)
    sides, G = [], []
    for sg in (1, -1):
        P, UV = [], []
        for v in (0.0, 0.45, 1.0):
            row, uvr = [], []
            for j, (u, k) in enumerate(cols):
                q = at(u * 0.78) + trail(u) * v * lerp(1.0, k, v)
                b = th * (1.4 - 1.4 * v) * (1 - 0.5 * u) * (1.0 if (j % 2 or v == 0) else 0.6)
                row.append((q[0] * span, cupf(u, v) + sg * b, q[1] * span)); uvr.append((u, v))
            P.append(row); UV.append(uvr)
        P = np.array(P); G.append(P)
        sides.append(face_out(grid(P, False, uv=np.array(UV)), (0, sg, 0)))
    edge = [V(*(lambda q: (q[0] * span, cupf(u, 0), q[1] * span))(at(u * 0.78))) for u in (0, 0.2, 0.38, 0.52, 0.75, 1.0)]
    w = at(0.42)
    return join(sides), V(w[0] * span, 0, w[1] * span * 0.75), edge


def wing_paint(n=6):
    def f(t):
        u, v = t.u, t.v
        g = (u * n) % 1
        e = np.minimum(g, 1 - g)
        fe = 0.42 + 0.3 * v + 0.16 * np.sin(g * math.pi) - 0.45 * (1 - sstep(0.02, 0.22, e))
        fe = fe + 0.12 * (1 - sstep(0.0, 0.1, np.abs(g - 0.5)))
        g2 = (u * n * 1.5) % 1
        row = np.clip((v - 0.08) / 0.37, 0, 1)
        sc = row + 0.45 * (np.abs(g2 - 0.5) * 2) ** 2
        cv = 0.5 + 0.25 * row - 0.45 * sstep(0.95, 1.2, sc) - 0.2 * (1 - sstep(0, 0.15, np.minimum(g2, 1 - g2)))
        val = np.where(v < 0.45, cv, fe - 0.3 * (1 - sstep(0.45, 0.62, v)))
        val = val + 0.1 * t.n[:, 2] - 0.12 * (1 - sstep(0, 0.2, u)) - 0.06
        return ramp3(AURUM, val)
    return f


class Eagle:
    pass


def eagle(T, K, base, s=1.0, parent="root", legs=True, name="eagle", look=60, sweep_=14, span=0.36):
    """A gilded eagle with raised wings standing on `base`, facing +y.
    About 0.4 * s tall and 0.9 * s across. Returns handles to pose it."""
    base = V(base)
    P = lambda x, y, z: base + V(x, y, z) * s
    body, head = name, name + "hd"
    T.bone(body, parent, P(0, 0, 0.04), P(0, 0, 0.25))
    T.bone(head, body, P(0, 0.015, 0.26), P(0, 0.02, 0.38))
    fin = dict(gloss=0.5, metal=0.3)

    rows = [(0.05, -0.03, 0.035, 0.035), (0.09, -0.015, 0.075, 0.068), (0.15, 0.005, 0.1, 0.09), (0.205, 0.015, 0.102, 0.09),
            (0.25, 0.015, 0.075, 0.07), (0.29, 0.018, 0.056, 0.058), (0.34, 0.02, 0.05, 0.052)]
    bm = loft_z(rows, 10, cap0=True, cap1=False).xf(None, base, s)
    gm = painted(lambda t: ramp3(AURUM, 0.44 + 0.16 * t.n[:, 2] + scales(t.u, t.v, 8, 0.055) + 0.6 * (t.v - 0.18)), **fin)
    hk = lambda Q: sstep(0.26, 0.3, (Q[:, 2] - base[2]) / s)
    T.add(bm, lambda Q: {body: 1 - hk(Q), head: hk(Q)}, gm, texel=1.1, ao=0.6)

    # head in profile: a flat crown, a heavy brow and a great hooked beak
    Hm = rotm(0, 0, look)
    hc = P(0, 0.02, 0.345)
    hs = s * 0.92
    Q = lambda x, y, z: hc + Hm @ (V(x, y, z) * hs)
    secs_ = [(-0.075, -0.015, 0.012, 0.015), (-0.048, 0.0, 0.048, 0.052), (-0.01, 0.01, 0.06, 0.062), (0.035, 0.01, 0.052, 0.054), (0.065, 0.004, 0.036, 0.04)]
    hm = tube_m([(0, y, z) for y, z, _, _ in secs_], [(rx, rz) for _, _, rx, rz in secs_], 8, cap1=False, side=(1, 0, 0))

    def face(t):
        q = ((t.p - hc) @ Hm) / hs
        v = 0.42 + 0.2 * t.n[:, 2] - 0.25 * sstep(0.0, -0.045, q[:, 2]) + 0.1 * np.sin(q[:, 2] * 200 + q[:, 1] * 70) * (q[:, 1] < 0.01)
        c = ramp3(AURUM, v)
        side = np.abs(q[:, 0]) > 0.02
        eye = np.hypot((q[:, 1] - 0.028) / 0.015, (q[:, 2] - 0.006) / 0.011) - 1
        brow = q[:, 2] - (0.024 + (0.03 - q[:, 1]) * 0.4)
        c = over(c, "#6a3808", (1 - sstep(0.0, 0.008, np.abs(brow))) * (np.abs(q[:, 1] - 0.022) < 0.04) * side * 0.85)
        return over(c, "#2a1204", (1 - sstep(-0.2, 0.4, eye)) * side)
    T.add(hm.xf(Hm, hc, s), head, painted(face, **fin), texel=1.6, ao=0.5)
    gd = K("gold", head)
    gd.add(tube_m([Q(0, 0.05, 0.008), Q(0, 0.095, 0.01), Q(0, 0.13, -0.01), Q(0, 0.138, -0.062)],
                  [(0.036 * hs, 0.04 * hs), (0.03 * hs, 0.035 * hs), (0.02 * hs, 0.025 * hs), (0.002, 0.002)], 6, cap1=False, side=Hm[:, 0]), k=(0.22,))
    gd.add(tube_m([Q(0, 0.055, -0.03), Q(0, 0.108, -0.036)], [(0.024 * hs, 0.014 * hs), (0.008 * hs, 0.006 * hs)], 4, side=Hm[:, 0]), k=(-0.15,))
    # heavy brow
    gd.add(tube_m([Q(-0.055, -0.005, 0.042), Q(-0.044, 0.04, 0.032), Q(0, 0.068, 0.038), Q(0.044, 0.04, 0.032), Q(0.055, -0.005, 0.042)],
                  [0.006 * hs, 0.016 * hs, 0.014 * hs, 0.016 * hs, 0.006 * hs], 4, cap1=False), k=(0.1,))

    gb = K("gold", body); gb.texel = 0.7; gd.texel = 0.8
    if legs:
        for sx in (-1, 1):
            gb.add(tube_m([P(sx * 0.045, 0.0, 0.13), P(sx * 0.055, 0.015, 0.065), P(sx * 0.056, 0.02, 0.01)], [0.05 * s, 0.042 * s, 0.02 * s], 6, cap1=False), k=(-0.08,))
            o = P(sx * 0.056, 0.02, 0.012)
            for a in (-35, 0, 35):
                d = rotm(0, 0, a) @ V(0, 1, 0)
                gb.add(tube_m([o, o + (d * 0.065 - UP * 0.01) * s], [0.02 * s, 0.004 * s], 3, cap1=False), k=(0.1,))
    tl = []
    for i in (-1, 0, 1):
        o = P(i * 0.015, -0.05, 0.11); e = P(i * 0.07, -0.15, 0.015 if legs else 0.05)
        tl.append(tube_m([o, lerp(o, e, 0.65), e], [(0.024 * s, 0.012 * s), (0.036 * s, 0.012 * s), (0.01 * s, 0.005 * s)], 3, cap1=False, side=(1, 0, 0)))
    gb.add(join(tl), k=(-0.12,))

    nf = 6
    wm, wrist, edge = wing_mesh(span * s, nf, 0.016 * s)
    arm = tube_m(edge, [r * s for r in (0.032, 0.03, 0.028, 0.025, 0.017, 0.004)], 5, cap1=False, side=(0, 1, 0))
    mat_ = painted(wing_paint(nf), **fin)
    amat = painted(lambda t: ramp3(AURUM, 0.62 + 0.25 * t.n[:, 2]), **fin)
    wings = []
    for sx, sd in ((1, "R"), (-1, "L")):
        root = P(sx * 0.06, -0.02, 0.2)
        M = rotm(0, 0, -sweep_ * sx) @ rotm(0, -8 * sx, 0) @ np.diag([sx, 1, 1.0])
        wr = root + M @ wrist
        b1, b2 = f"{name}w.{sd}", f"{name}x.{sd}"
        T.bone(b1, body, root, wr); T.bone(b2, b1, wr, root + M @ V(span * s, 0, 0.15 * s))
        ax = M @ V(1, 0, 0)

        def wts(Pp, root=root, ax=ax, b1=b1, b2=b2):
            k = sstep(0.2 * span * s, 0.55 * span * s, (Pp - root) @ ax)
            return {b1: 1 - k, b2: k}
        T.add(wm.xf(M, root), wts, mat_, texel=1.0, ao=0.5)
        T.add(arm.xf(M, root), wts, amat, texel=0.5, ao=0.5)
        wings.append((sx, b1, b2, M))

    E = Eagle()
    E.body, E.head, E.look, E.s, E.top = body, head, look, s, P(0, 0, 0.25)

    def flap(p, lift=0.0, fwd=0.0, bend=0.0, grow=1.0, twist=0.0):
        """lift raises the wings, fwd sweeps them forward, bend lifts the
        hands further."""
        for sx, b1, b2, M in wings:
            nrm = -(M @ V(0, 1, 0)) * sx
            if twist: p.turn(b1, M @ V(1, 0, 0), twist)
            p.turn(b1, nrm, lift)
            p.turn(b1, UP, sx * fwd)
            p.turn(b2, nrm, bend)
            if grow != 1.0:
                p.scale(b1, grow)
    E.flap = flap

    def idle(p, t):
        flap(p, 3 * wave(t, 0.0, 2), 3 * wave(t, 0.2, 2), 4 * wave(t, -0.12, 2))
        p.rot(head, yaw=12 * wave(t, 0.1), pitch=3 * wave(t, 0.3, 2))
    T.add_move(idle)
    return E


# ---------------------------------------------------------------- braziers and shields
EMBER = ("#3a0c04", "#8a2406", "#d0560c", "#f09020", "#ffc850")


def brazier(T, K, name, c, r=0.12, ph=0.0, size=1.0, flare=None):
    """A bronze fire bowl standing on c with glowing coals and a low flame.
    flare(t) -> 0..1 makes the flame leap up in the rally."""
    c = V(c)
    k = r / 0.12
    pr = [(0.075, 0.0), (0.05, 0.03), (0.105, 0.075), (0.135, 0.15), (0.1, 0.135)]
    bowl = revolve([(a * k, z * k) for a, z in pr], 8, hard=50).xf(None, c)

    def bronze(t):
        q = (t.p - c) / k
        z = q[:, 2]
        a = np.arctan2(q[:, 0], q[:, 1])
        v = 0.42 + 0.25 * t.n[:, 2] + (fbm(t.p, 25, 2, 4) - 0.5) * 0.3
        v = v + 0.12 * np.cos(a * 10) * ((z > 0.04) & (z < 0.11))
        v = v + 0.3 * (1 - sstep(0.006, 0.012, np.abs(z - 0.1))) - 0.25 * (1 - sstep(0.004, 0.01, np.abs(z - 0.085)))
        return ramp3(BRASS, v + 0.25 * sstep(0.125, 0.14, z))
    surface(T, bowl, bronze, gloss=0.55, metal=0.4, ao=0.6, texel=1.1)
    top = c + UP * 0.13 * k
    bed = revolve([(0.104 * k, 0.0), (0.0, 0.05 * k)], 8, hard=80).xf(None, top)

    def coals(t):
        off, d1, gap, cid = voro(t.p, 34, 3)
        return ramp3(EMBER, 0.3 + 0.55 * (1 - sstep(0.0, 0.3, gap)) + (cid - 0.5) * 0.5)
    surface(T, bed, coals, glow=0.85, gloss=0, ao=0, texel=0.8)

    o = top + UP * 0.02 * k
    T.bone(name, "root", o, o + UP * 0.1)
    T.pin(name, c)

    def tongue(off, h, rr, lean):
        m = lathe_m([(rr * 0.7, 0), (rr, h * 0.3), (0.0, h)], 5)
        u = m.v[:, 2] / h
        m.uv = np.column_stack([u, u])
        m.v = m.v + np.outer(u ** 2, V(lean)) + V(off) + o
        return m
    fl = join([tongue((0, 0, 0), 0.2 * k, 0.055 * k, (0.01 * k, 0, 0)), tongue((0.045 * k, 0.01, 0), 0.13 * k, 0.035 * k, (0.035 * k, 0, 0)),
               tongue((-0.04 * k, -0.02, 0), 0.14 * k, 0.035 * k, (-0.035 * k, 0, 0)), tongue((0, 0.045 * k, 0), 0.11 * k, 0.032 * k, (0, 0.035 * k, 0))])
    surface(T, fl, lambda t: ramp3(("#f0b030", "#e88018", "#d04a0a", "#a02406"), t.v * 1.05 + (noise(t.p, 40, 2) - 0.5) * 0.3), glow=1.0, gloss=0, bone=name, ao=0, texel=0.6)
    flick = lambda t: 1 + 0.1 * wave(t, ph, 5) + 0.06 * wave(t, ph + 0.3, 8)

    def idle(p, t):
        p.scale(name, flick(t)); p.rot(name, 8 * wave(t, ph, 4), 8 * wave(t, ph + 0.4, 6))
    T.add_move(idle)
    if flare:
        def leap(p, t):
            g = flare(t)
            p.scale(name, flick(0.0) * (1 + 1.3 * g)); p.rot(name, 10 * g * osc(t, 6), 10 * g * osc(t, 5, 0.3))
        T.on_rally(leap)
    T.fx("fire", top + UP * 0.05 * k, size)
    return top


def heater(w, h, n=5):
    """Outline of a heater shield, w wide and h tall, centred."""
    right = [(w / 2, h / 2), (w / 2, h * 0.1)]
    for i in range(1, n):
        u = i / n
        right.append((w / 2 * math.sqrt(max(0, 1 - u ** 1.8)), h * 0.1 - h * 0.6 * u))
    return np.array([(0, -h / 2)] + right[::-1] + [(-x, y) for x, y in right])


def escutcheon(T, K, c, d, w, h, charge="lion", pal=BLUE, depth=0.03, bone="root", texel=2.0):
    """A shield with a gilt rim hung flat against a wall."""
    M = facing(d)
    c = V(c)
    o = heater(w, h)
    K("gold", bone).add(prism(o, depth, depth * 0.5, soft=0.5), M, c)
    inner = inset(o, w * 0.1)
    E = Charge.get(charge)

    def paint(t):
        q = (t.p - c) @ M
        x, y = q[:, 0], q[:, 1]
        cc = ramp3(pal, 0.55 + 0.35 * y / h - 0.2 * x / w + (noise(t.p, 30, 2) - 0.5) * 0.15)
        es = h * 0.36
        return E.paint(cc, x / es, (y - h * 0.05) / es, aa=0.004 / es, bold=0.03)
    surface(T, flatpoly(inner, depth + 0.004).xf(M, c), paint, bone=bone, texel=texel, ao=0.4, gloss=0.3)
    return M


# ---------------------------------------------------------------- side standards and shells
def side_banner(T, K, name, foot, d, top, w, h, charge, pal, ph=0.0, r=0.028, stuff="pole", bar="pole", size=0.85, at=0.38,
                hem="swallow", cut=0.24, texel=1.5, bold=0.04, ride=None, **kw):
    """A small standard on its own pole. The whole of it rides one bone."""
    foot, d = V(foot), norm(d)
    T.bone(name, "root", foot, foot + UP * top)
    T.pin(name, foot if ride is None else ride)
    staff(K, foot - UP * 0.02, foot + UP * top, r, r * 0.85, name, stuff, seg=6, tip=1.25)
    K("gold", name).add(revolve([(r * 1.7, -0.01), (r * 1.6, 0.03), (r, 0.05)], 6, hard=50), None, foot)
    bz = foot + UP * (top - 0.1) + d * (r + 0.02)
    crossbar(K, bz, d, w / 2 + 0.035, r * 0.7, name, bar, tabs=(-w * 0.36, w * 0.36), seg=5, tabw=0.035)
    C = banner(T, name + "c", bz - UP * 0.012 + d * 0.008, d, w, h, charge, hem, cut, pal, bones=3, sub=2, rows=6, size=size, at=at,
               border=0.1, folds=1.6, parent=name, anchor=False, texel=texel, seed=int(ph * 10) + 2, bold=bold, **kw)
    hang_idle(C, amp=1.2, ph=ph, lean=4, back_=0.3)
    C.furl(0.58)
    C.staff, C.fwd = name, np.cross(UP, d)
    return C


def subset(m, keep):
    """The triangles of m whose centres and normals pass keep(c, n)."""
    t = m.v[m.f]
    fn = norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]))
    f = m.f[keep(t.mean(1), fn)]
    used, inv = np.unique(f, return_inverse=True)
    return Mesh(m.v[used], inv.reshape(-1, 3), m.normals()[used], m.uv[used])


def shell_out(T, meshes, paint, post=(), texel=0.8, ao=0.8, dim=None, low=0.4, **kw):
    """Emit masonry shells; faces chosen by dim(c, n) get fewer texels."""
    m = join(meshes) if isinstance(meshes, (list, tuple)) else meshes
    m.normals()
    if dim is None:
        surface(T, m, paint, post, texel=texel, ao=ao, **kw)
        return
    a, b = subset(m, lambda c, n: ~dim(c, n)), subset(m, dim)
    if len(a.f): surface(T, a, paint, post, texel=texel, ao=ao, **kw)
    if len(b.f): surface(T, b, paint, post, texel=low, ao=ao, **kw)


def ashlar(h=0.16, w=0.28, seed=1, z0=0.0, jitter=0.3):
    return Courses(6.0, h, w, rows=int(8 / h) + 10, seed=seed, z0=z0 - 0.0, jitter=jitter)


def quoins(batch, cx, cy, hx, hy, z0, z1, n, a=0.14, b=0.09, out=0.012, tone=0.05, corners=((1, 1), (-1, 1), (1, -1), (-1, -1))):
    """Alternating corner stones on a rectangular block."""
    h = (z1 - z0) / n
    for sx, sy in corners:
        for j in range(n):
            lx, ly = (a, b) if j % 2 == 0 else (b, a)
            c = (cx + sx * (hx + out - lx / 2), cy + sy * (hy + out - ly / 2), z0 + h * (j + 0.5))
            hide = ("-z", "-x" if sx > 0 else "+x", "-y" if sy > 0 else "+y")
            stone(batch, c, (lx, ly, h - 0.006), bev=0.012, cheap=True, tone=tone, hide=hide)


# ---------------------------------------------------------------- marble
def veins(P, f=5.0, seed=0):
    w = fbm(P, f * 0.7, 3, seed + 40)
    v = np.abs(np.sin((P[:, 0] * 0.8 + P[:, 1] * 0.5 + P[:, 2] * 0.9) * f * 2 + w * 9))
    return (1 - sstep(0.0, 0.12, v)) * sstep(0.35, 0.6, fbm(P, f * 0.5, 2, seed + 41))


def marble(C, pal=MARBLE, inlay=None, gap=0.005, bev=0.022):
    """Dressed marble blocks. inlay(t) -> 0..1 lays gilt bands over them."""
    def f(t):
        s, z = box_s(t)
        flat = np.abs(t.n[:, 2]) > 0.7
        s = np.where(flat, t.x + 2.3, s); z = np.where(flat, t.y + 3.1, z)
        x, y, w, h, r, r2 = C.at(s, z)
        d = np.minimum(w / 2 - np.abs(x), h / 2 - np.abs(y)) - gap
        c = tint(pal, r, r2, 0.35)
        c = c * (1 + 0.04 * grain(t.p, 1.0, 2) + 0.06 * np.where(flat, 0, y / (h / 2)))[:, None]
        c = over(c, "#a89c98", veins(t.p) * 0.45)
        rim = 1 - sstep(0.0, bev, d)
        up = np.where(flat, 0.5, np.where(h / 2 - np.abs(y) < w / 2 - np.abs(x), np.sign(y), 0.2))
        c = over(c, pal["light"], rim * np.maximum(up, 0) * 0.7)
        c = over(c, pal["dark"], rim * np.maximum(-up, 0) * 0.5)
        c = over(c, pal["mortar"], 1 - sstep(-0.002, 0.004, d))
        c = c * np.where(t.n[:, 2:] < -0.5, 0.7, 1.0)
        if inlay is not None:
            g, e = inlay(t)
            gv = 0.55 + 0.25 * t.n[:, 2] + 0.2 * (1 - sstep(0, 0.012, e)) - 0.25 * (1 - sstep(0, 0.005, e)) + (noise(t.p, 20, 3) - 0.5) * 0.2
            c = c * (1 - 0.25 * (1 - sstep(0.0, 0.02, -e)) * (g < 0.5))[:, None]
            c = over(c, ramp3(GILT, gv), g)
        return c
    return f


def marble_painter(pal=MARBLE):
    base = stone_painter(pal, var=0.3, edge=0.02, f=1.0, cracks=0.0)
    return lambda t, L: over(base(t, L), "#a89c98", veins(t.p, 6, 3) * 0.4)


def stripe(dist, half, aa=0.004):
    """(mask, depth inside) of a band `half` wide about dist = 0."""
    e = half - np.abs(dist)
    return sstep(-aa, aa, e), e


def crown3d(T, K, c, r, h, n=6, bone="root", pal=ROYAL, seg=12):
    """A jewelled crown with a velvet cap, standing on c."""
    c = V(c)
    gd = K("gold", bone)
    b = h * 0.3
    gd.add(revolve([(r * 0.92, 0), (r * 1.0, b * 0.15), (r * 1.02, b * 0.85), (r * 1.08, b), (r * 0.95, b * 1.05)], seg, hard=50), None, c)
    cap = revolve([(r * 0.95, b), (r * 1.02, h * 0.55), (r * 0.85, h * 0.8), (r * 0.45, h * 0.95), (0, h * 0.97)], seg, hard=80,
                  rmod=lambda rr, z, a, j, i: rr * (1.0 if j % 2 else 0.93)).xf(None, c)
    surface(T, cap, lambda t: ramp3(pal, 0.45 + 0.3 * t.n[:, 2] + 0.15 * np.cos(np.arctan2(t.x - c[0], t.y - c[1]) * n)), bone=bone, ao=0.6, texel=1.0)
    for i in range(n):
        a = 360 * i / n + 180 / n
        pts = [c + polar(a, r * k, h * z) for k, z in ((1.0, 0.28), (1.14, 0.55), (1.02, 0.82), (0.6, 1.0))]
        gd.add(limb_m(pts, [r * 0.11, r * 0.1, r * 0.09, r * 0.07], 4, up=outward(a)), k=(0.08,))
        # fleur between the arches
        a2 = a + 180 / n
        o = c + polar(a2, r * 1.04, b * 0.9)
        M = facing(outward(a2) + UP * 0.25)
        q = r * 0.3
        gd.add(prism([(0, 0), (q * 0.7, q * 0.8), (0, q * 1.7), (-q * 0.7, q * 0.8)], r * 0.08, r * 0.08), M, o, k=(0.12,))
        stud(K("gem", bone), c + polar(a2, r * 1.0, b * 0.5), outward(a2), r * 0.13)


# ---------------------------------------------------------------- treasure
COINF = dict(gloss=0.45, metal=0.2)


def coin_col(k):
    return ramp3(COINS, k)


def coin_mat():
    return painted(lambda t: coin_col(np.where(t.u > 2, 0.3 + 0.2 * t.v, coinface(t.u * 0.9, t.v * 0.9, 0.08)) + (noise(t.p, 18, 5) - 0.5) * 0.2), **COINF)


def coin(c, nrm=(0, 0, 1), r=0.04, th=None, n=7, down=None, whole=True, back=False):
    return _coin(c, nrm, r, th if th is not None else r * 0.32, n, down, whole, back)


def heap(T, mesh, r=0.04, seed=0, bone="root", texel=1.6, tone=0.0, glow=0.0, post=(), ao=0.3):
    """Paint a mound as a heap of overlapping coins."""
    mesh.normals()
    pile = coinpile(mesh, r, seed, 0.85, 0.35, 1.25)
    z0, z1 = mesh.v[:, 2].min(), mesh.v[:, 2].max()

    def f(t):
        k = pile(t.p) + tone + 0.1 * (t.z - z0) / max(z1 - z0, 1e-3) + (fbm(t.p, 8, 2, 2) - 0.5) * 0.2
        return coin_col(0.08 + k * 0.95)
    surface(T, mesh, f, post, bone=bone, texel=texel, ao=ao, glow=glow, **COINF)
    return mesh


def mound(c, rx, ry, h, seg=10, rings=4, seed=0, wob=0.12, pw=1.6):
    """A lumpy heap standing on c."""
    rng = np.random.default_rng(seed)
    ph = rng.uniform(0, TAU, 2)
    a = np.linspace(0, TAU, seg, endpoint=False)
    w = 1 + wob * np.sin(2 * a + ph[0]) + wob * 0.6 * np.sin(3 * a + ph[1])
    rows = []
    for i in range(rings):
        s = 1 - i / rings
        z = h * (1 - s ** pw) ** 1.1 - (0.01 if i == 0 else 0)
        rows.append(np.stack([c[0] + rx * s * w * np.cos(a), c[1] + ry * s * w * np.sin(a), np.full(seg, c[2]) + z], 1))
    return grid(rows, True, cap1=True)


def strew(mesh, n, r, rng, lift=0.008, tilt=0.18, keep=None):
    """Loose coins lying over a mound."""
    P, N = scatter(mesh, r * 1.6, int(rng.integers(1000)))
    out = []
    for i in rng.permutation(len(P)):
        if len(out) >= n:
            break
        if keep is not None and not keep(P[i]):
            continue
        nn = norm(N[i] * 0.7 + UP * 0.4 + rng.normal(0, tilt, 3))
        down = V(N[i][0], N[i][1], 0) + rng.normal(0, 0.2, 3)
        out.append(coin(P[i] + nn * lift, nn, r * rng.uniform(0.9, 1.15), r * 0.35, 7, down, whole=False))
    return out


def coin_stack(c, r, h, n=8, rng=None):
    """A pile of stacked coins. uv as for coins on top; sides carry v."""
    c = V(c)
    lean = V(*(rng.uniform(-0.2, 0.2, 2) * r), 0) if rng is not None else V(0, 0, 0)
    a = np.linspace(0, TAU, n + 1)
    D = np.stack([np.cos(a), np.sin(a), 0 * a], 1)
    F = Faces()
    for i in range(n):
        q = [c + D[i] * r, c + D[i + 1] * r, c + lean + D[i + 1] * r + UP * h, c + lean + D[i] * r + UP * h]
        F.poly(q, [D[i], D[i + 1], D[i + 1], D[i]], [(8 + i / n, 0), (8 + (i + 1) / n, 0), (8 + (i + 1) / n, h), (8 + i / n, h)])
    top = c + lean + UP * h
    F.poly([top + d * r for d in D[:n]], [norm(UP + d * 0.25) for d in D[:n]], [d[:2] for d in D[:n]])
    return F.mesh()


def stack_paint(t):
    side = t.u > 6
    g = (t.v / 0.018) % 1
    k = np.where(side, 0.3 + 0.45 * np.sin(g * math.pi) ** 0.7 + 0.1 * np.sin(t.u * TAU * 2), coinface(t.u * 0.97, t.v * 0.97, 0.1))
    return coin_col(k)


def hopper(T, name, c, nrm, r, t0, height, drift=(0, 0, 0), turns=1, parent="root", dur=0.3, spin=(1, 0.3, 0)):
    """A coin that leaps and flips during the rally and lands where it lay."""
    c = V(c)
    T.bone(name, parent, c, c + UP * 0.05)
    T.add(coin(c + norm(nrm) * r * 0.15, nrm, r, r * 0.3, 8, (1, 0.2, 0), back=True), name, coin_mat(), texel=1.2, ao=0.2)
    ax = norm(spin)

    def f(p, t):
        u = lin(t, t0, t0 + dur)
        if 0 < u < 1:
            p.move(name, *(V(drift) * math.sin(u * math.pi) + UP * height * 4 * u * (1 - u)))
            p.turn(name, ax, 360 * turns * u)
            p.scale(name, 1 + 0.5 * math.sin(u * math.pi))
        v = lin(t, t0 + dur, min(1.0, t0 + dur + 0.12))
        if 0 < v < 1:
            p.move(name, z=height * 0.18 * 4 * v * (1 - v))
    T.on_rally(f)
    return name


def chest(T, K, name, c, yaw, w=0.36, d=0.24, h=0.18, lid=105, seed=0, bone=None):
    """An open treasure chest brimming with gold. Its front faces +y turned
    by yaw. Returns the top of the hoard."""
    c = V(c)
    M = rotm(0, 0, yaw)
    W = lambda x, y, z: c + M @ V(x, y, z)
    hw, hd = w / 2, d / 2
    body = bone or "root"

    def boards(t, hinge=None, R=None):
        q = (t.p - c) @ M if hinge is None else (t.p - hinge) @ R
        n = t.n @ (M if hinge is None else R)
        end = np.abs(n[:, 0]) > 0.7
        s = np.where(end, q[:, 1], q[:, 0])
        z = q[:, 2] if hinge is None else np.arctan2(q[:, 2], q[:, 1] - hd) * hd
        cc = planks(z + 0.01, s, t.p, h / 3 if hinge is None else 0.07, WALNUT, tone=0.55, seed=seed, gap=0.005, f=1.5)
        half = np.where(end, hd, hw)
        e = half - np.abs(s)
        ez = np.minimum(q[:, 2], h - q[:, 2]) if hinge is None else np.where(end, q[:, 2], np.minimum(z, math.pi * hd - z))
        band = np.minimum(e, ez)
        strap = np.abs(np.abs(q[:, 0]) - hw * 0.55)
        g = np.maximum(1 - sstep(0.022, 0.027, band), (1 - sstep(0.014, 0.019, strap)) * ~end)
        gv = 0.55 + 0.2 * t.n[:, 2] + (noise(t.p, 30, 1) - 0.5) * 0.3
        return over(cc, ramp3(GILT, gv), g)
    box_ = slabm(-hw, hw, -hd, hd, 0, h, 0.0, top=False, taper=-0.012)
    rim = stack(rrect(hw + 0.012, hd + 0.012), [(0, h), (0.03, h), (0.03, h - 0.05)], top=False)
    surface(T, box_.xf(M, c), boards, bone=body, texel=1.3, ao=0.7, gloss=0.2)
    K("gold", body).add(rim.xf(M, c), k=(-0.05,))
    # lock plate and ring
    F = M @ FRONT
    K("gold", body).add(prism(heater(0.07, 0.08, 3), 0.015, 0.015), F, W(0, hd + 0.008, h - 0.05), k=(0.1,))
    K("dark", body).add(flatpoly(rect(0.014, 0.03), 0.018), F, W(0, hd + 0.008, h - 0.05))
    # hoard
    hm = mound((0, 0, h - 0.03), hw * 1.02, hd * 1.05, 0.1, 10, 3, seed, 0.05)
    hm.v[:, 0] = np.clip(hm.v[:, 0] * 1.25, -hw + 0.01, hw - 0.01); hm.v[:, 1] = np.clip(hm.v[:, 1] * 1.25, -hd + 0.01, hd - 0.01)
    hm.n = None
    hm = hm.xf(M, c)
    heap(T, hm, 0.032, seed + 3, body, 1.5, 0.05)
    rng = np.random.default_rng(seed)
    T.add(join(strew(hm, 6, 0.034, rng)), body, coin_mat(), texel=1.0, ao=0.2)

    # lid, hinged at the back
    hinge = W(0, -hd, h)
    lb = body
    if name:
        lb = name
        T.bone(name, body, hinge, W(0, hd, h))
    R = M @ rotm(-lid)
    lh = hd * 0.8
    arc = [(hd + hd * math.cos(a), lh * math.sin(a)) for a in np.linspace(0, math.pi, 7)]
    # lid frame: x across, y from hinge to front, z up when shut
    G = Faces(); I = Faces()
    inner = [(hd + (y - hd) * 0.86, z * 0.8) for y, z in arc]
    for (y0, z0), (y1, z1), (i0, j0), (i1, j1) in zip(arc, arc[1:], inner, inner[1:]):
        n0 = norm(V(0, (y0 - hd) / hd, z0 / lh)); n1 = norm(V(0, (y1 - hd) / hd, z1 / lh))
        G.poly([(hw, y0, z0), (-hw, y0, z0), (-hw, y1, z1), (hw, y1, z1)], [n0, n0, n1, n1])
        I.poly([(-hw + 0.02, i0, j0), (hw - 0.02, i0, j0), (hw - 0.02, i1, j1), (-hw + 0.02, i1, j1)], [-n0, -n0, -n1, -n1])
        for s in (-1, 1):
            q = [(s * hw, y0, z0), (s * hw, y1, z1), (s * (hw - 0.02), i1, j1), (s * (hw - 0.02), i0, j0)]
            G.poly(q if s > 0 else q[::-1], (0, 0, -1))
    for s in (-1, 1):
        o = [(s * hw, y, z) for y, z in arc]
        G.poly(o if s > 0 else o[::-1], (s, 0, 0))
        o = [(s * (hw - 0.02), y, z) for y, z in inner]
        I.poly(o[::-1] if s > 0 else o, (-s, 0, 0))
    for (y0, _), (i0, _) in ((arc[0], inner[0]), (arc[-1], inner[-1])):
        q = [(-hw, y0, 0), (hw, y0, 0), (hw - 0.02, i0, 0), (-hw + 0.02, i0, 0)]
        G.poly(q if y0 > hd else q[::-1], (0, 0, -1))
    surface(T, G.mesh().xf(R, hinge), lambda t: boards(t, hinge, R), bone=lb, texel=1.2, ao=0.6, gloss=0.2)
    surface(T, I.mesh().xf(R, hinge), lambda t: planks(((t.p - hinge) @ R)[:, 2] + 0.02, ((t.p - hinge) @ R)[:, 0], t.p, 0.06, WALNUT, 0.4, seed=seed + 1),
            bone=lb, texel=0.7, ao=0.6)
    return W(0, 0, h + 0.06), M


def carpet(fn, x0, x1, y0, y1, cell=0.06, sink=0.02, drop=None):
    """A sheet over the ground following the heights fn(x, y). Where they
    fall to nothing the sheet dips under the ground and is cut away."""
    nx, ny = max(1, int(round((x1 - x0) / cell))), max(1, int(round((y1 - y0) / cell)))
    X, Y = np.meshgrid(np.linspace(x0, x1, nx + 1), np.linspace(y0, y1, ny + 1))
    Z = np.maximum(fn(X.ravel(), Y.ravel()).reshape(X.shape), -sink)
    m = face_out(grid(np.dstack([X, Y, Z]), False), UP)
    tri = m.v[m.f]
    keep = (tri[:, :, 2] > 0.004).any(1)
    if drop is not None:
        keep &= ~drop(tri.mean(1))
    f = m.f[keep]
    used, inv = np.unique(f, return_inverse=True)
    return Mesh(m.v[used], inv.reshape(-1, 3), None, m.uv[used])


def rim_coins(fn, x0, x1, y0, y1, n, r, rng, keep=None, gap=0.09):
    """Loose coins along the edge of a carpet, to break up its outline."""
    P = np.column_stack([rng.uniform(x0, x1, 3000), rng.uniform(y0, y1, 3000)])
    z = fn(P[:, 0], P[:, 1])
    out, got = [], []
    for (x, y), h in zip(P, z):
        if len(out) >= n:
            break
        if not -0.012 < h < 0.012 or (keep is not None and not keep((x, y))):
            continue
        if any((x - a) ** 2 + (y - b) ** 2 < gap * gap for a, b in got):
            continue
        got.append((x, y))
        out.append(coin((x, y, 0.016), norm(V(rng.normal(0, 0.12), rng.normal(0, 0.12), 1)), r * rng.uniform(0.9, 1.15), 0.018, 7, (rng.normal(), rng.normal(), 0), whole=False))
    return out


def blob2(x, y, cx, cy, rx, ry, h, pw=1.0):
    """Height of a rounded heap."""
    d = np.hypot((x - cx) / rx, (y - cy) / ry)
    return np.where(d < 1, h * np.maximum(1 - d * d, 0) ** pw, (1 - d) * 0.15)


def smax(a, b, k=0.04):
    h = np.clip(0.5 + 0.5 * (a - b) / k, 0, 1)
    return b + (a - b) * h + k * h * (1 - h)


def coin_dye(q, n, uv, t):
    return coin_col(np.where(uv[:, 0] > 2, 0.35, coinface(uv[:, 0] * 0.95, uv[:, 1] * 0.95, 0.12)))


def flying_mat():
    return painted(lambda t: coin_col(np.where(t.u > 2, 0.4, 0.25 + 0.7 * coinface(t.u * 0.93, t.v * 0.93, 0.05))), glow=0.3, gloss=0.3, metal=0.1)


def shower(T, name, a, b, t0, dur, height, r=0.06, n=1, seed=0, spread=1.6, turns=2, grow=1.0):
    """A cluster of coins flung from a to b in an arc, seen only in flight."""
    a, b = V(a), V(b)
    rng = np.random.default_rng(seed)
    T.bone(name, "root", a, a + UP * 0.05)
    T.pin(name, "ground")
    ms = []
    for i in range(n):
        o = V(0, 0, 0) if i == 0 else norm(rng.normal(0, 1, 3)) * r * spread * rng.uniform(0.8, 1.3)
        ms.append(coin(a + o, norm(rng.normal(0, 1, 3)), r * rng.uniform(0.85, 1.1), r * 0.3, 7, (1, 0.3, 0.2), whole=False))
    T.add(join(ms), name, flying_mat(), texel=0.8, ao=0)
    ax = norm(rng.normal(0, 1, 3))
    hidden(T, name, lambda t: grow * min(1.0, lin(t, t0, t0 + dur * 0.1)) * (1 - lin(t, t0 + dur * 0.88, t0 + dur)))

    def f(p, t):
        u = lin(t, t0, t0 + dur)
        if 0 < u < 1:
            p.move(name, *((b - a) * u + UP * height * 4 * u * (1 - u)))
            p.turn(name, ax, 360 * turns * u)
    T.on_rally(f)
    return name


def vault_door(T, K, name, hinge, w, h, swing, th=0.06):
    """An iron bound door hung at `hinge`, closing toward -x and swung
    `swing` degrees open toward the front."""
    hinge = V(hinge)
    T.bone(name, "root", hinge, hinge + UP * 0.3)
    DM = rotm(0, 0, -swing) @ np.stack([V(-1, 0, 0), UP, V(0, 1, 0)], 1)
    outline = arch_pts(w, h, 6, w * 0.32) + [w / 2, 0]
    leaf = prism(outline, th, 0.008, 0.008, back=True, z0=-th / 2)
    iron_ = ("#26262e", "#44464f", "#66686e", "#8c8c8c", "#b4b0a6")
    bars = (0.16 * h / 0.6, 0.4 * h / 0.6)
    studs = [(w * 0.27, h * 0.12), (w * 0.73, h * 0.12), (w * 0.27, h * 0.47), (w * 0.73, h * 0.47), (w * 0.27, h * 0.8), (w * 0.73, h * 0.8)]

    def paint(t):
        q = (t.p - hinge) @ DM
        n = t.n @ DM
        x, z = q[:, 0], q[:, 1]
        c = planks(x, z, t.p, w / 6, OAK, 0.42, seed=4, f=1.4, gap=0.005)
        e = -sd_poly(x, z, outline)
        d = np.minimum(e - 0.04, np.abs(x - w / 2) - 0.018)
        for bz in bars:
            d = np.minimum(d, np.abs(z - bz) - 0.02)
        g = 1 - sstep(-0.003, 0.003, d)
        g = np.maximum(g, (np.abs(n[:, 2]) < 0.5) * 1.0)
        c = c * (1 - 0.45 * (1 - sstep(0.0, 0.025, d)))[:, None]
        ir = ramp3(iron_, 0.42 + (noise(t.p, 30, 2) - 0.5) * 0.4 + 0.3 * sstep(-0.012, 0.0, d) * (np.abs(n[:, 2]) > 0.5) + 0.1 * z / h)
        c = over(c, ir, g)
        for bx, bz in studs:
            dd = np.hypot(x - bx, z - bz)
            c = c * (1 - 0.4 * (1 - sstep(0.02, 0.035, np.hypot(x - bx, z - bz + 0.008))))[:, None]
            c = over(c, ramp3(GILT, 0.75 - dd * 14 + (z - bz) * 14), 1 - sstep(0.018, 0.023, dd))
        return c
    surface(T, leaf.xf(DM, hinge), paint, bone=name, texel=1.2, ao=0.5, gloss=0.2)
    for sg in (1, -1):
        o = DM[:, 2] * sg
        hp = hinge + DM @ V(w * 0.78, h * 0.45, sg * th / 2)
        pts = [hp + UP * 0.07, hp + o * 0.045 + UP * 0.055, hp + o * 0.05 - UP * 0.055, hp - UP * 0.07]
        K("gold", name).add(tube_m(pts, [0.016, 0.018, 0.018, 0.016], 4, cap1=False), k=(0.1,))
    return DM


def dome(T, K, c, R, H, ribs=10, bone="root"):
    """A ribbed gilded dome standing on c. Returns the height of its crown."""
    c = V(c)
    z0 = 0.05
    el = np.linspace(0, 1.36, 6)
    at = lambda a: (R * math.cos(a), z0 + H * math.sin(a) ** 0.95)
    prof = [at(a) for a in el]

    def paint(t):
        q = t.p - c
        a = np.arctan2(q[:, 0], q[:, 1])
        u = (a / TAU * ribs) % 1
        rr = np.hypot(q[:, 0], q[:, 1])
        e = np.arctan2((q[:, 2] - z0) / H, rr / R)
        rib = np.minimum(u, 1 - u) * TAU * rr / ribs
        band_ = (e - 0.7) * R
        pid = hsh(np.floor(a / TAU * ribs), (e > 0.7) * 1.0)
        # a broad sheen painted across the gores
        sheen = (np.cos(a - 0.6) * 0.5 + 0.5) ** 3 + 0.6 * (np.cos(a + 2.4) * 0.5 + 0.5) ** 4
        v = 0.2 + 0.24 * t.n[:, 2] + 0.3 * sheen + (pid - 0.5) * 0.14 + (fbm(t.p, 14, 2, 3) - 0.5) * 0.35
        v = v + 0.16 * (np.sin(u * math.pi) - 0.5) - 0.12 * (1 - sstep(0.0, 0.3, e))
        v = v - 0.2 * (1 - sstep(0.01, 0.035, rib)) - 0.25 * (1 - sstep(0.003, 0.01, np.abs(band_)))
        v = v + 0.15 * (1 - sstep(0.0, 0.012, np.abs(band_ + 0.016)))
        return ramp3(AURUM, v)
    surface(T, revolve(prof, ribs * 2, hard=70).xf(None, c), paint, gloss=0.4, metal=0.2, ao=0.5, texel=1.1, bone=bone)
    gd = K("gold", bone)
    ms = []
    for i in range(ribs):
        a = 360 * i / ribs
        pts = [c + polar(a, r + 0.004, z) for r, z in (at(e) for e in np.linspace(0.05, 1.3, 5))]
        ms.append(tube_m(pts, [(0.016, 0.012)] * 4 + [(0.01, 0.008)], 3, cap1=False, side=polar(a + 90, 1)))
    gd.add(join(ms), k=(0.12,))
    gd.add(revolve([(R + 0.01, -0.06), (R + 0.03, 0.0), (R + 0.03, 0.045), (R - 0.005, 0.07)], 20, hard=50), None, c, k=(-0.12,))
    top = at(1.36)[1]
    gd.add(revolve([(0.13, -0.04), (0.13, 0.005), (0.1, 0.02), (0.1, 0.045), (0.065, 0.06), (0.05, 0.1), (0.03, 0.12)], 10, hard=50), None, c + UP * top, k=(0.0,))
    return c[2] + top + 0.1


def crest(T, K, c, d, w=0.17, h=0.24):
    """An almond shaped gilt crest with a raised boss."""
    M = facing(d)
    c = V(c)
    o = np.array([(w / 2 * math.sin(a) * (1 - 0.3 * abs(math.cos(a))), h / 2 * math.cos(a)) for a in np.linspace(0, TAU, 12, endpoint=False)])[::-1]

    def paint(t):
        q = (t.p - c) @ M
        x, y = q[:, 0], q[:, 1]
        e = -sd_poly(x, y, o)
        v = 0.55 + y * 1.6 - x * 1.2 + 0.2 * (1 - sstep(0.0, 0.015, e))
        v = np.where(e > 0.024, 0.22 + y, v)
        return ramp3(AURUM, v)
    surface(T, prism(o, 0.045, 0.015).xf(M, c), paint, gloss=0.4, metal=0.2, ao=0.5, texel=1.5)
    gd = K("gold")
    gd.add(revolve([(w * 0.24, 0.04), (w * 0.2, 0.065), (0, 0.08)], 8, hard=70), M, c, k=(0.25,))
    for i in range(6):
        a = TAU * i / 6 + TAU / 4
        dd = np.array([math.cos(a), math.sin(a)])
        L = (h * 0.36 if i % 3 == 0 else w * 0.36)
        nn = np.array([-dd[1], dd[0]]) * 0.014
        gd.add(prism([dd * w * 0.2 + nn, dd * L, dd * w * 0.2 - nn], 0.012, 0.012, z0=0.043), M, c, k=(0.15,))


def barred(K, o, M, w=0.15, h=0.17):
    """A small window crossed by gilt bars."""
    o = V(o)
    K("dark").add(flatpoly(rect(w, h), 0.006), M, o)
    gd = K("gold")
    outer, inner = rect(w + 0.05, h + 0.05), rect(w, h)
    F = Faces()
    for i in range(4):
        j = (i + 1) % 4
        a, b, c_, d = outer[i], outer[j], inner[j], inner[i]
        F.poly([(*a, 0.022), (*b, 0.022), (*c_, 0.022), (*d, 0.022)], (0, 0, 1))
        F.poly([(*a, 0), (*b, 0), (*b, 0.022), (*a, 0.022)])
        F.poly([(*d, 0.022), (*c_, 0.022), (*c_, 0), (*d, 0)])
    gd.add(F.mesh(), M, o, k=(-0.05,))
    gd.add(join([flatpoly(rect(0.02, h), 0.014), flatpoly(rect(w, 0.02), 0.016)]), M, o, k=(0.1,))


def purse(f, at, s=1.0, col_="#8a4a24"):
    """A fat coin purse hung at the belt."""
    f.add(lathe_m([(0.03, -0.06), (0.06, -0.03), (0.055, 0.01), (0.022, 0.045), (0.04, 0.075)], 6, cap0=True, cap1=True).xf(None, (0, 0, 0), s), f.body,
          lambda q, n, uv, t: np.where((np.abs(q[:, 2] / s - 0.045) < 0.01)[:, None], ramp3(GILT, 0.7 + 0 * q[:, 0]), shade(col_, 0.5 + 0.25 * t.n[:, 2] + q[:, 2] * 3)), None, at)


# ---------------------------------------------------------------- painted pieces on many bones
class Pieces:
    """Many small pieces, each with its own painter and bone, emitted as one
    part. painter(q, n, uv, t) -> colours, with q and n in the piece's frame."""

    def __init__(self, gloss=0.12, metal=0.0, glow=0.0, texel=1.6, ao=0.5):
        self.fin = dict(gloss=gloss, metal=metal, glow=glow)
        self.texel, self.ao = texel, ao
        self.ms, self.fr, self.fn, self.bn = [], [], [], []

    def add(self, mesh, bone, fn, M=None, o=(0, 0, 0), s=1.0, place=None):
        """mesh in its own frame, put by (M, o, s) into a figure's frame and
        then by place=(M, o, s) into the world."""
        M = np.eye(3) if M is None else np.asarray(M, float)
        o = V(o)
        if place is not None:
            M2, o2, s2 = place
            M, o, s = M2 @ M, M2 @ (o * s2) + o2, s * s2
        m = mesh.xf(M, o, s)
        m.normals()
        i = len(self.ms)
        m.uv = np.column_stack([i * 64.0 + np.clip(m.uv[:, 0], -30, 30) + 32, m.uv[:, 1]])
        self.ms.append(m); self.fr.append((M, o, s)); self.fn.append(fn if callable(fn) else dye(fn)); self.bn.append(bone)
        return m

    def paint(self, t):
        idx = np.clip(np.floor(t.u / 64.0).astype(int), 0, len(self.ms) - 1)
        out = np.zeros((len(idx), 3))
        order = np.argsort(idx, kind="stable")
        cuts = np.nonzero(np.diff(idx[order]))[0] + 1
        for sel in np.split(order, cuts):
            if not len(sel):
                continue
            i = idx[sel[0]]
            M, o, s = self.fr[i]
            sub = Texel(t.p[sel], t.n[sel], np.column_stack([t.u[sel] - i * 64.0 - 32, t.v[sel]]))
            out[sel] = self.fn[i](((sub.p - o) @ M) / s, sub.n @ M, sub.uv, sub)
        return out

    def emit(self, T):
        if not self.ms:
            return
        names = sorted(set(self.bn))
        W = {n: np.concatenate([np.full(len(m.v), 1.0 if b == n else 0.0) for m, b in zip(self.ms, self.bn)]) for n in names}
        T.add(join(self.ms), W, painted(self.paint, **self.fin), texel=self.texel, ao=self.ao)


def tone3(c):
    c = rgb(c)
    return (c * np.array([0.55, 0.5, 0.62]), c, np.minimum(1, c * np.array([1.3, 1.25, 1.12]) + 0.05))


def shade(c, v):
    """Colour c at brightness v, 0.5 being itself."""
    d, m, l = tone3(c)
    v = np.clip(v, 0, 1)[..., None]
    return np.where(v < 0.5, d + (m - d) * v * 2, m + (l - m) * (v - 0.5) * 2)


def dye(c, k=0.0, amt=0.12, f=40):
    def fn(q, n, uv, t):
        return shade(c, 0.52 + k + 0.22 * t.n[:, 2] + (noise(t.p, f, 3) - 0.5) * amt * 2)
    return fn


def metal_dye(pal=AURUM, k=0.0):
    def fn(q, n, uv, t):
        return ramp3(pal, 0.52 + k + 0.3 * t.n[:, 2] + 0.12 * t.n[:, 0] + (noise(t.p, 40, 3) - 0.5) * 0.2)
    return fn


STEEL = ("#2c2e3a", "#4c5060", "#747886", "#a0a4ae", "#d0d0d0")


# ---------------------------------------------------------------- crew
def orb_m(c=(0, 0, 0), r=1.0, seg=6, lats=(-90, -30, 30, 90)):
    """A cheap ellipsoid through the given latitudes."""
    a = np.linspace(0, TAU, seg, endpoint=False) + math.pi / seg
    rows = [np.stack([math.cos(math.radians(l)) * np.cos(a), math.cos(math.radians(l)) * np.sin(a), np.full(seg, math.sin(math.radians(l)))], 1) for l in lats]
    return grid(rows, True).xf(None, c, r)


def ball_m(c=(0, 0, 0), r=1.0, seg=6, rings=3):
    return orb_m(c, r, seg, tuple(np.linspace(-90, 90, rings + 1)))


def tube_m(pts, radii, seg=6, cap0=False, cap1=True, side=None):
    """Smooth tube with shared vertices. uv = (around, along 0..1)."""
    C = np.asarray(pts, float)
    n = len(C)
    if isinstance(radii, (list, tuple)) and any(np.ndim(v) for v in radii):
        radii = [(v, v) if np.ndim(v) == 0 else v for v in radii]
    r = ramp(radii, n)
    if r.ndim == 1:
        r = np.stack([r, r], 1)
    Tg = norm(np.gradient(C, axis=0))
    X = frame(Tg[0], side)[:, 0]
    a = np.linspace(0, TAU, seg, endpoint=False)
    rings = []
    for i in range(n):
        X = X - Tg[i] * (X @ Tg[i])
        X = norm(X) if np.linalg.norm(X) > 1e-6 else frame(Tg[i])[:, 0]
        Y = np.cross(Tg[i], X)
        rings.append(C[i] + np.outer(np.cos(a) * r[i, 0], X) + np.outer(np.sin(a) * r[i, 1], Y))
    return grid(rings, True, cap0 and r[0].max() > 1e-4, cap1 and r[-1].max() > 1e-4)


def lathe_m(prof, seg=8, sy=1.0, cap0=False, cap1=False, a0=0.0):
    a = math.radians(a0) + np.linspace(0, TAU, seg, endpoint=False)
    P = np.array([[(r * math.cos(b), r * math.sin(b) * sy, z) for b in a] for r, z in prof])
    return grid(P, True, cap0, cap1)


SKINS = ("#e8a878", "#d89468", "#f0b888", "#b87a50")


class Fig:
    """A stocky little figure about 0.5 tall, standing at `at` and facing
    `yaw` degrees (0 looks to the front, 90 toward +x). Bones: body, head
    and two arms. Poses are dicts in the figure's own frame: +y ahead, +x
    to its right."""

    SH = V(0.105, 0.0, 0.265)     # right shoulder
    ARM = 0.15
    NECK = V(0, 0, 0.29)
    HC = V(0, 0.005, 0.385)       # centre of the head
    HR = 0.1

    def __init__(self, crew, name, at, yaw=0.0, s=1.0, parent="root", **look):
        self.crew, self.T, self.name = crew, crew.T, name
        self.at, self.s = V(at), s
        self.M = rotm(0, 0, -yaw)
        self.place = (self.M, self.at, s)
        T = self.T
        self.body, self.head = name, name + "h"
        self.arm = {"R": name + "R", "L": name + "L"}
        T.bone(self.body, parent, self.W((0, 0, 0.0)), self.W(self.NECK))
        if parent == "root":
            T.pin(self.body, self.at)
        T.bone(self.head, self.body, self.W(self.NECK), self.W(self.HC + UP * 0.1))
        self.rest_dir = {}
        for sd, k in (("R", 1), ("L", -1)):
            d = norm(V(0.35 * k, 0.25, -1))
            self.rest_dir[sd] = d
            sh = self.SH * [k, 1, 1]
            T.bone(self.arm[sd], self.body, self.W(sh), self.W(sh + d * self.ARM))
        self.props = {}
        self.look = dict(coat="#2a50b0", coat2=None, trim="#e0a830", legs="#4a3a30", boots="#3a2618", skin=SKINS[0], hair="#6a3c1c",
                         hat="cap", hatc=None, plume="#f0e8d8", beard=None, sleeve=None, glove=None, belt="#4a2c18", emblem=None,
                         cape=None, pads=None, belly=1.0, skirt=1.0, mail=False, tache=None, quarter=True)
        self.look.update(look)
        self.base = dict(x=0.0, y=0.0, z=0.0, lean=0.0, tilt=0.0, turn=0.0, size=1.0, nod=0.0, look=0.0, cock=0.0,
                         R=V(0.15, 0.04, 0.13), L=V(-0.15, 0.04, 0.13))
        self.ph = (len(crew.figs) * 0.37) % 1
        self._build()

    # frames
    def W(self, p):
        return self.at + self.M @ (V(p) * self.s)

    def Wd(self, d):
        return self.M @ V(d)

    def loc(self, p):
        return (self.M.T @ (V(p) - self.at)) / self.s

    def add(self, mesh, bone, fn, M=None, o=(0, 0, 0), s=1.0, metal=False):
        (self.crew.metal if metal else self.crew.skin).add(mesh, bone, fn, M, o, s, self.place)

    # ---- the figure
    def _build(self):
        L = self.look
        b, h = self.body, self.head
        bel = L["belly"]
        for k in (-1, 1):
            # one piece for leg and boot
            leg = tube_m([(k * 0.05, 0, 0.12), (k * 0.056, 0.0, 0.035), (k * 0.062, 0.075, 0.022)],
                         [0.034, 0.042, (0.036, 0.024)], 5, side=(1, 0, 0))
            self.add(leg, b, lambda q, n, uv, t: np.where((q[:, 2] > 0.07)[:, None], shade(L["legs"], 0.5 + 0 * q[:, 2]), shade(L["boots"], 0.5 + 0.3 * t.n[:, 2])))
        sk = L["skirt"]
        prof = [(0.12 * sk * bel, 0.085), (0.104 * bel, 0.16), (0.102 * (0.5 + bel / 2), 0.235), (0.075, 0.29), (0.0, 0.315)]
        self.add(lathe_m(prof, 8, 0.84, cap0=True, a0=112.5), b, self._coat())
        if L["cape"]:
            cp = L["cape"]

            def cape(u, v):
                a = math.radians(lerp(110, 250, u))
                r = lerp(0.1, 0.175, v)
                return V(r * math.sin(a), r * math.cos(a) * 0.9 - 0.01 - 0.03 * v, lerp(0.285, 0.06, v))
            P = np.array([[cape(u, v) for u in np.linspace(0, 1, 6)] for v in (0, 0.5, 1)])
            self.add(face_out(grid(P, False), (0, -1, 0)), b, lambda q, n, uv, t: over(shade(cp, 0.6 - 0.25 * uv[:, 1] + 0.12 * np.cos(uv[:, 0] * 18)), L["trim"], sstep(0.86, 0.9, uv[:, 1])))
        for sd, k in (("R", 1), ("L", -1)):
            sh = self.SH * [k, 1, 1]; d = self.rest_dir[sd]
            sl = L["sleeve"] or L["coat"]
            gl = L["glove"] or L["skin"]
            tr = L["trim"]
            A = self.ARM
            arm = tube_m([sh - d * 0.035, sh + d * 0.005, sh + d * 0.1, sh + d * (A - 0.005), sh + d * (A + 0.035)], [0.015, 0.043, 0.034, 0.04, 0.012], 6, cap1=False)

            def sleeve(q, n, uv, t, sl=sl, gl=gl, sh=sh, d=d):
                s = (q - sh) @ d
                v = 0.55 + 0.22 * t.n[:, 2]
                c = over(shade(sl, v), shade(tr, v), sstep(0.085, 0.09, s))
                return over(c, shade(gl, v), sstep(0.112, 0.118, s))
            self.add(arm, self.arm[sd], sleeve)
            if L["pads"]:
                self.add(orb_m(sh + V(k * 0.012, 0, 0.01), (0.058, 0.058, 0.048), 6, (0, 45, 90)), self.arm[sd], metal_dye(L["pads"], -0.15), metal=True)
        hc, hr = self.HC, self.HR
        self.add(orb_m((0, 0, 0), (hr, hr * 0.95, hr * 0.95), 10, (-90, -50, -15, 20, 55, 90)), h, self._face(), None, hc)
        self.add(tube_m([hc + V(0, hr * 0.85, -0.018), hc + V(0, hr * 1.1, -0.028)], [0.022, 0.01], 4, cap1=True), h, dye(L["skin"], -0.05))
        if L["beard"]:
            bd = L["beard"]
            self.add(tube_m([hc + V(0, 0.03, -0.045), hc + V(0, 0.06, -0.095), hc + V(0, 0.075, -0.165)], [(0.095, 0.065), (0.075, 0.052), (0.012, 0.01)], 6, cap1=False, side=(1, 0, 0)), h,
                     lambda q, n, uv, t: shade(bd, 0.5 - 0.25 * uv[:, 1] + 0.12 * np.sin(q[:, 0] * 250)))
        if L["tache"] or L["beard"]:
            tc = L["tache"] or L["beard"]
            for k in (-1, 1):
                self.add(tube_m([hc + V(0, hr * 0.98, -0.05), hc + V(k * 0.04, hr * 0.93, -0.056), hc + V(k * 0.075, hr * 0.78, -0.048)], [0.014, 0.015, 0.003], 4, cap1=False), h, dye(tc, -0.08))
        self._hat()

    def _coat(self):
        L = self.look
        c1, c2, tr, belt = L["coat"], L["coat2"], L["trim"], L["belt"]
        E = Charge.get(L["emblem"]) if L["emblem"] else None

        def fn(q, n, uv, t):
            x, y, z = q[:, 0], q[:, 1], q[:, 2]
            a = np.arctan2(x, y)
            v = 0.55 + 0.2 * t.n[:, 2] + (z - 0.2) * 1.5 + 0.08 * np.sin(a * 9) * sstep(0.16, 0.1, z)
            c = shade(c1, v)
            if L["mail"]:
                c = ramp3(STEEL, 0.45 + 0.25 * t.n[:, 2] + 0.12 * np.sin(a * 30) * np.sin(z * 300))
                tab = (np.abs(x) < 0.065)
                c = np.where(tab[:, None], shade(c1, v), c)
                c = over(c, tr, (np.abs(np.abs(x) - 0.065) < 0.008) * 1.0)
            if c2:
                quad = ((x > 0) ^ (z > 0.165)) if L.get("quarter", True) else (x > 0)
                c = np.where(quad[:, None], shade(c2, v), c)
            c = over(c, shade(tr, v), 1 - sstep(0.1, 0.108, z))
            if not c2 and not L["mail"]:
                c = over(c, shade(tr, v), (1 - sstep(0.008, 0.013, np.abs(x))) * (y > 0) * (E is None))
            c = over(c, shade(tr, v + 0.1), sstep(0.272, 0.28, z))
            if E is not None:
                fr = y > 0.03
                if fr.any():
                    c[fr] = E.paint(c[fr], -x[fr] / 0.05, (z[fr] - 0.222) / 0.05, aa=0.08, bold=0.05, shadow=0.2)
            c = over(c, shade(belt, v), 1 - sstep(0.014, 0.018, np.abs(z - 0.162)))
            bk = (np.abs(x) < 0.022) & (np.abs(z - 0.162) < 0.02) & (y > 0)
            return over(c, ramp3(GILT, v + 0.15), bk * 1.0)
        return fn

    def _face(self):
        L = self.look
        hr = self.HR
        skin, hair = L["skin"], L["hair"]

        def fn(q, n, uv, t):
            x, y, z = q[:, 0] / hr, q[:, 1] / hr, q[:, 2] / hr
            ax = np.abs(x)
            c = shade(skin, 0.58 + 0.25 * z)
            front = sstep(0.3, 0.5, y)
            c = over(c, "#e06a58", (1 - sstep(0.1, 0.3, np.hypot(ax - 0.55, z + 0.25))) * 0.45 * front)
            # hair at the back and sides
            line = np.where(y > 0.2, 0.62, lerp(-0.55, 0.35, sstep(-0.5, 0.4, y)))
            if L["hat"] == "bald":
                line = np.where(y > 0.0, 9, -0.4)
                hw = sstep(line, line + 0.1, z) * (1 - sstep(0.2, 0.35, z))
            else:
                hw = sstep(line, line + 0.1, z)
            c = over(c, shade(hair, 0.5 + 0.3 * z + 0.1 * np.sin(x * 30)), hw)
            eye = np.hypot((ax - 0.36) / 0.14, (z - 0.03) / 0.22)
            c = over(c, "#1e1210", (1 - sstep(0.8, 1.15, eye)) * front)
            c = over(c, "#ffffff", (1 - sstep(0.03, 0.06, np.hypot(x - np.sign(x) * 0.36 + 0.03, z - 0.06))) * front * 0.9)
            brow = np.abs(z - 0.27 + (ax - 0.36) * 0.25) - 0.05
            c = over(c, shade(hair, 0.3) * 0.8, (1 - sstep(0, 0.04, brow)) * (np.abs(ax - 0.37) < 0.17) * front)
            mouth = np.abs(np.hypot(x, z + 0.2) - 0.27) - 0.035
            c = over(c, "#6a2418", (1 - sstep(0, 0.04, mouth)) * (z < -0.36) * (ax < 0.2) * front)
            return c
        return fn

    def _hat(self):
        L = self.look
        hat, h, hc, hr = L["hat"], self.head, self.HC, self.HR
        col_ = L["hatc"] or L["coat"]
        o = hc + V(0, -0.014, 0.058)
        tilt = rotm(-18, 0, 0)
        band = lambda z0: (lambda q, n, uv, t: np.where((q[:, 2] < z0)[:, None], shade(L["trim"], 0.55 + 0.2 * t.n[:, 2]), shade(col_, 0.52 + 0.28 * t.n[:, 2])))
        if hat == "none":
            self.add(orb_m(hc + V(0, -0.015, 0.02), (hr * 1.07, hr * 1.05, hr * 1.0), 8, (20, 55, 90)), h, L["hair"])
        elif hat == "kettle":
            self.add(lathe_m([(0.142, -0.004), (0.106, 0.012), (0.09, 0.068), (0.0, 0.108)], 10), h,
                     lambda q, n, uv, t: ramp3(STEEL, 0.22 + 0.18 * t.n[:, 2] + 0.14 * t.n[:, 0] + 0.12 * (q[:, 2] < 0.008) + 0.15 * (np.abs(q[:, 0]) < 0.012) * (q[:, 2] > 0.012)), tilt, o, metal=True)
        elif hat == "helm":
            pal = L.get("steel", STEEL)
            self.add(lathe_m([(0.112, -0.012), (0.11, 0.03), (0.085, 0.08), (0.0, 0.115)], 8), h,
                     lambda q, n, uv, t: np.where(((q[:, 2] < 0.012) | (np.abs(q[:, 0]) < 0.012))[:, None], ramp3(GILT, 0.6 + 0.2 * t.n[:, 2]), ramp3(pal, 0.25 + 0.2 * t.n[:, 2] + 0.15 * t.n[:, 0])), tilt, o, metal=True)
            self._plume(o + V(0, -0.01, 0.1), 1.0)
        elif hat == "cap":
            R = rotm(-18, 10, 0)
            self.add(lathe_m([(0.1, -0.012), (0.122, 0.025), (0.085, 0.075), (0.0, 0.125)], 8, 1.15), h, band(0.03), R, o)
            self._feather(o + V(0.1, -0.02, 0.03))
        elif hat == "beret":
            R = rotm(-24, 14, 0)
            self.add(lathe_m([(0.1, -0.014), (0.135, 0.02), (0.122, 0.058), (0.0, 0.095)], 10), h, band(0.016), R, o + V(0.01, -0.01, 0))
            self._feather(o + V(-0.09, 0.02, 0.04), 1.1, -1)
        elif hat == "shako":
            self.add(lathe_m([(0.1, -0.012), (0.118, 0.14), (0.0, 0.15)], 8), h,
                     lambda q, n, uv, t: np.where(((q[:, 2] < 0.015) | (q[:, 2] > 0.118) | ((np.abs(q[:, 0]) + np.abs(q[:, 2] - 0.068) < 0.04) & (q[:, 1] > 0)))[:, None] & ~((q[:, 2] > 0.141)[:, None] & (np.hypot(q[:, 0], q[:, 1]) < 0.1)[:, None]),
                                                  ramp3(GILT, 0.6 + 0.2 * t.n[:, 2]), shade(col_, 0.55 + 0.2 * t.n[:, 2])), tilt, o)
            self.add(tube_m([o + V(0, 0.07, 0.13), o + V(0, 0.08, 0.19), o + V(0, 0.06, 0.25)], [0.015, 0.036, 0.004], 5, cap1=False), h, L["plume"])

    def _feather(self, p, s=1.0, k=1):
        pc = self.look["plume"]
        pts = [p, p + V(k * 0.03, -0.02, 0.07) * s, p + V(k * 0.08, -0.06, 0.12) * s, p + V(k * 0.14, -0.11, 0.13) * s, p + V(k * 0.19, -0.15, 0.09) * s]
        self.add(tube_m(pts, [(0.008, 0.008), (0.022, 0.036 * s), (0.026, 0.044 * s), (0.02, 0.032 * s), (0.003, 0.003)], 5, cap1=False, side=(0.6 * k, 0.8, 0)), self.head,
                 lambda q, n, uv, t: shade(pc, 0.65 - 0.3 * uv[:, 1]))

    def _plume(self, p, s=1.0):
        pc = self.look["plume"]
        pts = [p + V(0, 0.03, -0.01), p + V(0, 0.0, 0.06) * s, p + V(0, -0.09, 0.08) * s, p + V(0, -0.17, 0.0) * s, p + V(0, -0.19, -0.09) * s]
        self.add(tube_m(pts, [(0.015, 0.02), (0.032, 0.048), (0.036, 0.052), (0.03, 0.04), (0.006, 0.008)], 5, cap1=False, side=(1, 0, 0)), self.head,
                 lambda q, n, uv, t: shade(pc, 0.7 - 0.35 * uv[:, 1] + 0.1 * np.sin(uv[:, 1] * 40)))

    # ---- things held
    def prop(self, key, at, d, up=(0, 0, 1), grips=None):
        """A held thing on a bone of its own. It is built in a frame whose
        origin is `at` and whose +y runs along d. grips: {side: local point}."""
        bone = self.name + "_" + key
        F = basis(d, up)
        at = V(at)
        self.T.bone(bone, self.body, self.W(at), self.W(at + F[:, 1] * 0.1))
        self.props[key] = dict(bone=bone, at=at, F=F, grips={k: V(v) for k, v in (grips or {}).items()})
        self.base[key] = at.copy()
        self.base[key + "d"] = F[:, 1].copy()
        self.base[key + "u"] = F[:, 2].copy()
        self.base[key + "s"] = 1.0
        for sd in self.props[key]["grips"]:
            self.base[key + sd] = 1.0
        return lambda mesh, fn, metal=False, M=None, o=(0, 0, 0): self.add(mesh, bone, fn, F if M is None else F @ M, at + F @ V(o), metal=metal)

    # ---- posing
    def apply(self, p, k):
        M = self.M
        Rb = rotm(k["lean"], k["tilt"], -k["turn"])
        i = p.i(self.body)
        p.R[i] = M @ Rb @ M.T
        p.T[i] = M @ (V(k["x"], k["y"], k["z"]) * self.s)
        p.S[i] = k["size"]
        p.R[p.i(self.head)] = M @ rotm(k["nod"], k["cock"], -k["look"]) @ M.T
        hands = {"R": V(k["R"]), "L": V(k["L"])}
        for key, P in self.props.items():
            F = basis(k[key + "d"], k[key + "u"])
            j = p.i(P["bone"])
            p.R[j] = M @ F @ P["F"].T @ M.T
            p.T[j] = M @ ((V(k[key]) - P["at"]) * self.s)
            p.S[j] = max(TINY, k[key + "s"])
            for sd, g in P["grips"].items():
                hands[sd] = lerp(hands[sd], V(k[key]) + F @ g, k[key + sd])
        for sd, sg in (("R", 1), ("L", -1)):
            sh = self.SH * [sg, 1, 1]
            d = hands[sd] - sh
            ln = np.linalg.norm(d)
            d = d / max(ln, 1e-6)
            j = p.i(self.arm[sd])
            p.R[j] = M @ between(self.rest_dir[sd], d) @ M.T
            # the shoulder gives a little so that the hand meets its mark
            p.T[j] = M @ (d * np.clip(ln - self.ARM, -0.06, 0.07) * self.s)

    def to_body(self, k, w):
        """A world point in the frame of the posed body."""
        Rb = rotm(k["lean"], k["tilt"], -k["turn"])
        return Rb.T @ ((self.loc(w) - V(k["x"], k["y"], k["z"])) / k["size"])

    def head_pt(self, k, q):
        """A point fixed to the head, in the frame of the posed body."""
        return self.NECK + rotm(k["nod"], k["cock"], -k["look"]) @ (V(q) - self.NECK)

    def live(self, idle=None, act=None, fix=None, pop=0.62, calm=0.0):
        """idle(k, t) adjusts the resting pose, act(t) gives the pose of the
        rally and fix(k, t, clock) settles whatever depends on the rest.
        `calm` stills the idle offsets while the rally runs."""
        base = {n: (np.asarray(v, float) if np.ndim(v) else float(v)) for n, v in self.base.items()}

        def rest(t):
            k = dict(base)
            ph = self.ph
            k["size"] = 1 + 0.012 * wave(t, ph, 2)
            k["look"] += 14 * wave(t, ph + 0.2)
            k["nod"] += 3 * wave(t, ph, 2) - 8
            k["tilt"] += 1.5 * wave(t, ph + 0.1)
            if idle:
                idle(k, t)
            return k

        def run_idle(p, t):
            k = rest(t)
            if fix: fix(k, None, t)
            self.apply(p, k)
        r0 = rest(0.0)

        def run_act(p, t):
            k = act(t)
            keep = 1 - calm * env(t, 0, 0.15, 0.85, 1.0)
            for n in base:
                k[n] = k[n] + (r0[n] - base[n]) * keep
            if fix: fix(k, t, 0.0)
            self.apply(p, k)
        self.T.add_move(run_idle)
        if act:
            self.T.on_rally(run_act)
        if pop is not None:
            self.T.pop(self.body, pop, min(1.0, pop + 0.3))
        return self


def basis(d, up=(0, 0, 1)):
    """Frame with +y along d and +z as near `up` as it can be."""
    y = norm(d)
    x = np.cross(y, up)
    if np.linalg.norm(x) < 1e-4:
        x = np.cross(y, (1, 0, 0)) if abs(y[0]) < 0.9 else np.cross(y, (0, 1, 0))
    x = norm(x)
    return np.stack([x, y, np.cross(x, y)], 1)


class Crew:
    def __init__(self, T, texel=1.5):
        self.T = T
        self.skin = Pieces(texel=texel)
        self.metal = Pieces(gloss=0.35, metal=0.2, texel=texel * 0.8, ao=0.4)
        self.figs = []

    def fig(self, name, at, yaw=0.0, **kw):
        f = Fig(self, name, at, yaw, **kw)
        self.figs.append(f)
        return f

    def emit(self):
        self.skin.emit(self.T); self.metal.emit(self.T)


# ---------------------------------------------------------------- what the crew carries
def along_y(prof, seg=6, cap0=False, cap1=False):
    """Turned solid along +y from [(r, y)]."""
    return tube_m([(0, y, 0) for _, y in prof], [r for r, _ in prof], seg, cap0, cap1, side=(1, 0, 0))


def give_mallet(f, key, sd, at, d, L=0.17, head="#f0e6d0", r=0.045):
    put = f.prop(key, at, d, (0, 0, 1) if abs(norm(d)[2]) < 0.9 else (0, 1, 0), {sd: (0, 0, 0)})
    put(along_y([(0.016, -0.04), (0.016, L)], 4, True), "#b07a40")
    put(ball_m((0, L, 0), r, 6, 3), head)
    return put


def give_horn(f, key, at, d, grips, s=1.0):
    """A curved war horn; the mouthpiece is at the origin."""
    put = f.prop(key, at, d, (0, 0, 1), grips)
    pts = [V(0, 0, 0), V(0, 0.07, -0.03), V(0, 0.14, -0.03), V(0, 0.2, 0.0), V(0, 0.24, 0.05)]
    pts = [q * s for q in pts]
    horn = tube_m(pts, [r * s for r in (0.012, 0.018, 0.026, 0.038, 0.055)], 7, cap1=False)
    put(horn, lambda q, n, uv, t: np.where(((np.abs(uv[:, 1] - 0.3) < 0.06) | (uv[:, 1] > 0.88))[:, None], ramp3(GILT, 0.6 + 0.3 * t.n[:, 2]),
                                           ramp3(("#6a4a2a", "#c8b088", "#f4ead0"), 0.3 + uv[:, 1] * 0.8 + 0.2 * t.n[:, 2])))
    e = norm(pts[-1] - pts[-2])
    put(tube_m([pts[-1], pts[-1] - e * 0.05 * s], [0.05 * s, 0.01], 7), "#3a2414")
    return put


def give_trumpet(f, key, at, d, grips, L=0.42, flag=None, charge="crown"):
    """A long fanfare trumpet with a little banner hung beneath."""
    put = f.prop(key, at, d, (0, 0, 1), grips)
    put(along_y([(0.016, 0.0), (0.01, 0.03), (0.012, L * 0.7), (0.022, L * 0.88), (0.06, L)], 7), metal_dye(GILT, 0.05), True)
    put(along_y([(0.055, L), (0.01, L * 0.9)], 7), "#5a3408")
    put(ball_m((0, L * 0.45, 0), 0.022, 5, 2), metal_dye(GILT, 0.1), True)
    if flag:
        y0, y1, h = L * 0.36, L * 0.8, 0.15
        P = np.array([[(0, lerp(y0, y1, u), -0.01 - h * v) for u in (0, 0.5, 1)] for v in (0, 1)])
        E = Charge.get(charge)

        def fn(q, n, uv, t):
            u, v = (q[:, 1] - y0) / (y1 - y0), (-q[:, 2] - 0.01) / h
            e = np.minimum(np.minimum(u, 1 - u) * (y1 - y0), (1 - v) * h)
            c = ramp3(flag, 0.6 - 0.2 * v)
            c = E.paint(c, (q[:, 1] - (y0 + y1) / 2) / 0.055, (-q[:, 2] - 0.01 - h * 0.47) / 0.055, aa=0.08, bold=0.06, shadow=0.2)
            return over(c, ramp3(GILT, 0.65 + 0 * u), 1 - sstep(0.014, 0.02, e))
        put(grid(P, False), fn)
    return put


def give_sword(f, key, sd, at, d, up=(0, 1, 0), L=0.3):
    put = f.prop(key, at, d, up, {sd: (0, 0, 0)})
    put(along_y([(0.013, -0.05), (0.013, 0.04)], 4, True), "#4a2a18")
    put(ball_m((0, -0.06, 0), 0.022, 5, 2), metal_dye(), True)
    put(cbox((0.075, 0.015, 0.016), 0.0), metal_dye(GILT), True, None, (0, 0.045, 0))
    bl = tube_m([(0, 0.05, 0), (0, L * 0.85, 0), (0, L + 0.05, 0)], [(0.034, 0.01), (0.026, 0.009), (0.001, 0.001)], 4, side=(1, 0, 0)).flat()
    put(bl, lambda q, n, uv, t: ramp3(("#8a98b0", "#c8d4e4", "#ffffff"), 0.5 + np.sign(q[:, 0]) * 0.3 + q[:, 1]))
    return put


def give_shield(f, key, sd, at, d, up=(0, 0, 1), pal=ROYAL, charge="crown", w=0.2, h=0.26):
    """A heater shield facing along d."""
    put = f.prop(key, at, d, up, {sd: (0, -0.03, 0)})
    M = np.array([[-1.0, 0, 0], [0, 0, 1], [0, 1, 0]])  # prism x->-x, y->z, z->y
    o = heater(w, h, 4)
    E = Charge.get(charge)

    def fn(q, n, uv, t):
        e = sd_poly(q[:, 0], q[:, 1], o)
        c = ramp3(pal, 0.55 + q[:, 1] * 2)
        c = E.paint(c, q[:, 0] / (w * 0.36), (q[:, 1] - 0.01) / (w * 0.36), aa=0.07, bold=0.05, shadow=0.3)
        c = over(c, ramp3(GILT, 0.6 + q[:, 1] * 2), sstep(-0.026, -0.02, e))
        return np.where((n[:, 2] < -0.5)[:, None], shade("#6a4424", 0.5 + 0 * e), c)
    put(prism(o, 0.025, 0.008, back=True, z0=-0.01), fn, False, M)
    return put


def give_scroll(f, key, at, d, grips, up=(0, 0, 1), w=0.16, h=0.2):
    """An open proclamation. Its face looks along d; the top roller is at the origin."""
    put = f.prop(key, at, d, up, grips)
    for z in (0.0, -h):
        put(tube_m([(-w / 2 - 0.02, 0, z), (w / 2 + 0.02, 0, z)], [0.018, 0.018], 5, True, True), "#c8a878")
    P = np.array([[(x, 0.012 * math.sin(v * 3), -h * v) for x in (-w / 2, w / 2)] for v in (0, 0.5, 1)])

    def fn(q, n, uv, t):
        c = shade("#f0dcb0", 0.6 + 0 * q[:, 0])
        ln = (np.abs(((q[:, 2] / 0.03) % 1) - 0.5) < 0.16) & (np.abs(q[:, 0]) < w * 0.36) & (q[:, 2] < -0.03) & (q[:, 2] > -h + 0.07)
        c = over(c, "#5a4030", ln * 0.7)
        return over(c, "#b02020", 1 - sstep(0.018, 0.024, np.hypot(q[:, 0] - 0.03, q[:, 2] + h - 0.045)))
    put(grid(P, False), fn)
    return put


def give_baton(f, key, sd, at, d, L=0.24):
    put = f.prop(key, at, d, (0, 1, 0), {sd: (0, 0, 0)})
    put(along_y([(0.014, -0.06), (0.014, L)], 5, True), lambda q, n, uv, t: np.where((((q[:, 1] / 0.05) % 1) < 0.5)[:, None], ramp3(GILT, 0.65 + 0 * q[:, 0]), shade("#b02420", 0.6 + 0 * q[:, 0])))
    put(ball_m((0, L + 0.02, 0), 0.035, 6, 3), metal_dye(GILT, 0.1), True)
    return put


def mouth(f, k, out=0.0):
    return f.head_pt(k, f.HC + V(0, f.HR + 0.01 + out, -0.045))


def blow(f, key, k, w, aim):
    """Bring the mouthpiece of prop `key` to the lips, pointing along `aim`
    in the body's frame. w blends from the carried pose."""
    if w <= 0:
        return
    k[key] = lerp(V(k[key]), mouth(f, k), w)
    k[key + "d"] = norm(lerp(norm(k[key + "d"]), norm(aim), w))
    k[key + "u"] = norm(lerp(norm(k[key + "u"]), UP, w))


# ---------------------------------------------------------------- cobbles
def cobble_ring(batch, c, R, z, h, n, depth, a0=0.0, bev=0.03, tone=0.0, jit=0.008, vary=0.25, gap=0.006, arc_=360.0, skip=None):
    """A ring of plump fitted stones with rounded shoulders."""
    rng = batch.rng
    w = rng.uniform(1 - vary, 1 + vary, n); w = w / w.sum() * arc_
    a = a0
    for i in range(n):
        am = a + w[i] / 2; a += w[i]
        if skip and skip(am):
            continue
        half = math.radians(w[i]) / 2
        rr = R + rng.uniform(-jit, jit); ri = rr - depth
        hh = h * (1 + rng.uniform(-0.07, 0.07))
        # outline with a bowed front
        angs = np.linspace(-half, half, 3)
        g = gap / 2
        fr = [(rr * math.sin(t) - np.sign(t) * g, rr * math.cos(t)) for t in angs]
        bk = [(ri * math.sin(t) - np.sign(t) * g, ri * math.cos(t)) for t in (half, -half)]
        mid = (rr + ri) / 2
        o = np.array([(x, y - mid) for x, y in [bk[1], bk[0]] + fr[::-1]])
        m = stack(o, [(0, 0), (0.004, hh - bev), (bev * 0.45, hh - bev * 0.3), (bev, hh)], soft=0.6, skip=(0,))
        m = jitter(m, jit * 0.5, rng); m.v[:, 2] = np.maximum(m.v[:, 2], 0)
        batch.add(m, wall_frame(am), polar(am, mid, z, c), k=(tone + rng.uniform(-0.04, 0.04), 0))


def ledge(outer, inner, z):
    """The level top of a step between two outlines with equally many points."""
    o, i = np.asarray(outer, float), np.asarray(inner, float)
    if area2(o) < 0: o = o[::-1]
    if area2(i) < 0: i = i[::-1]
    F = Faces()
    n = len(o)
    for a in range(n):
        b = (a + 1) % n
        Q = [(*o[a], z), (*o[b], z), (*i[b], z), (*i[a], z)]
        F.poly(Q, UP, [q[:2] for q in Q])
    return F.mesh()


def terrace(outer, z0, z1, bev=0.02, inner=None):
    """A step with a chamfered rim. With `inner` its middle is left open."""
    outer = np.asarray(outer, float)
    if area2(outer) < 0: outer = outer[::-1]
    m = stack(outer, [(0, z0), (0, z1 - bev), (bev, z1)], top=inner is None)
    return m if inner is None else join([m, ledge(inset(outer, bev), inner, z1)])


def pillar(batch, c, w, h, cap=0.05, over_=0.02, tone=0.0, foot=0.0):
    """A square pedestal with a cap slab, standing on c."""
    x, y, z = c
    b = 0.015
    rows = [(-foot, z), (-foot, z + 0.06), (0, z + 0.08)] if foot else [(0, z)]
    rows += [(0.005, z + h - cap), (-over_, z + h - cap + 0.01), (-over_, z + h - b), (-over_ + b, z + h)]
    return batch.add(stack(rrect(w / 2, w / 2, 0, x, y), rows), k=(tone, 0))


# ---------------------------------------------------------------- radiance
def sunburst(c, r0, r1, n=12, w=0.5, th=0.015, d=(0, 1, 0), alt=0.7):
    """A wheel of pointed rays in the plane facing d. uv.x runs out along each ray."""
    M = facing(d)
    F = Faces()
    for i in range(n):
        a = TAU * i / n
        L = r1 if i % 2 == 0 else r0 + (r1 - r0) * alt
        da = math.pi / n * w * 1.6
        P = lambda r, t, z=0.0: (r * math.cos(t), r * math.sin(t), z)
        A, B, C_ = P(r0, a - da), P(r0, a + da), P(L, a)
        for sg in (1, -1):
            mid = P(r0 + (L - r0) * 0.25, a, th * sg)
            for p, q, up, uq in ((A, B, 0, 0), (B, C_, 0, 1), (C_, A, 1, 0)):
                tri, uv = [p, q, mid], [(up, 0), (uq, 0), (0.3, 1)]
                if sg < 0: tri, uv = tri[::-1], uv[::-1]
                F.poly(tri, None, uv)
    return F.mesh().xf(M, c)


def glint(c, r, th=0.2):
    """A four pointed sparkle, crossed so that it shows from every side."""
    F = Faces()
    for ax in (V(1, 0, 0), V(0, 1, 0)):
        for d, e in ((UP, ax), (-UP, ax), (ax, UP), (-ax, UP)):
            F.poly([V(c) + d * r, V(c) + e * r * th, V(c) - e * r * th], np.cross(ax, UP), [(1, 0), (0, 0), (0, 0)])
    return F.mesh()


def hidden(T, bone, show):
    """Keep `bone` shrunk away except while show(t) > 0 in the rally."""
    T.add_move(lambda p, t: p.scale(bone, TINY))
    T.on_rally(lambda p, t: p.scale(bone, max(TINY, show(t))))


def sparkle(T, name, c, r, times, ph=None, parent="root"):
    """A twinkle of light. times: moments in the rally; ph: also once per idle loop."""
    c = V(c)
    T.bone(name, parent, c, c + UP * 0.05)
    surface(T, glint(c, r, 0.16), lambda t: ramp3(("#ffe890", "#e8a020"), t.u), glow=1.0, gloss=0, bone=name, ao=0, texel=0.3)
    def idle(p, t):
        u = lin((t + (ph or 0)) % 1, 0.5, 0.7) if ph is not None else 0.0
        p.scale(name, max(TINY, math.sin(u * math.pi)))
        p.rot(name, yaw=120 * math.sin(u * math.pi))
    T.add_move(idle)

    def f(p, t):
        k = max(arc(t, a, a + secs(0.4)) for a in times)
        p.scale(name, max(TINY, 1.5 * k))
        p.rot(name, yaw=150 * k)
    T.on_rally(f)


def stairs(n, x0, x1, y_top, y_bot, z0, z1, bev=0.015, back=0.05):
    """A flight of n steps climbing from (y_bot, z0) back to (y_top, z1)."""
    out = []
    run, rise = (y_bot - y_top) / n, (z1 - z0) / n
    for i in range(n):
        yf = y_bot - i * run
        out.append(slabm(x0, x1, y_top - back, yf, z0 + i * rise - (0.004 if i else 0), z0 + (i + 1) * rise, bev, skip="b"))
    return out


def cross_plan(hx, hy, ax, ay, cx=0.0, cy=0.0, front=None, back_=None):
    """Outline of a plus sign: arms of half width ax reach to hy (or front/back_)
    and arms of half depth ay reach to hx."""
    f = hy if front is None else front
    b = hy if back_ is None else back_
    p = [(-ax, -b), (ax, -b), (ax, -ay), (hx, -ay), (hx, ay), (ax, ay), (ax, f), (-ax, f), (-ax, ay), (-hx, ay), (-hx, -ay), (-ax, -ay)]
    return np.array(p, float) + [cx, cy]


def moulding(batch, outline, z, h=0.04, d=0.012, tone=0.0, skip=()):
    return batch.add(stack(outline, [(0.0, z - h / 2), (-d, z - h / 4), (-d, z + h / 4), (0.0, z + h / 2)], top=False, skip=skip), k=(tone,))


def chamfer(outline, c, beyond=0.7):
    """Cut off the outer corners of an outline that reach beyond `beyond`."""
    p = np.asarray(outline, float)
    if area2(p) < 0:
        p = p[::-1]
    out = []
    for i in range(len(p)):
        a, b, d = p[i - 1], p[i], p[(i + 1) % len(p)]
        u, v = b - a, d - b
        if u[0] * v[1] - u[1] * v[0] > 0 and np.hypot(*b) > beyond:
            out += [b - norm(u) * c, b + norm(v) * c]
        else:
            out.append(b)
    return np.array(out)
