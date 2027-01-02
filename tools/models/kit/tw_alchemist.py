"""Shared parts for the alchemist's towers: painted copper, brass and iron,
brews and glassware, pipes, hearths, chimneys, cauldrons, gauges, the crew
and the machines they work, launchers, a bronze dragon and the small
motions that keep a workshop alive.

Model space as in geo.py: +y is the front, +z is up, the ground is z = 0.
"""
import math
import numpy as np
from .geo import V, Mesh, norm, lerp, sstep, rotm, axis_angle, frame, between, spline, ramp, join
from .paint import rgb, noise, fbm, cells
from .model import ease, seg, lin, snap, fall, bump, wave, keys
from .tower import Tower, back, TINY
from .scenery import (TAU, UP, ramp3, hsh, col, over, painted, Faces, facing, polar, outward, prism, rect, cbox, revolve, disc,
                      sweep, ngon, flatpoly, Batch, face_coords, tint, grain, stone_painter, Courses, masonry, round_s,
                      wood_painter, planks, stud, stone, timber, pole, arch_pts, arch_geom, voussoirs, glow_spots, surface,
                      wall_frame, parapet_paint, wedge, arch_tunnel, wallbox, flagstones, voro, band)

# ---------------------------------------------------------------- palettes
STONE = dict(base="#8a8074", warm="#9c8a74", cool="#7a7a7c", dark="#383034", light="#d4c6b0", mortar="#3a3232")
BRICK = dict(base="#8e7c70", warm="#a4846c", cool="#7e7a7e", dark="#3a2e32", light="#d6c0a6", mortar="#3e3234")
COPPER = ("#38140c", "#642614", "#92401c", "#b45c2a", "#cc7a42", "#e4a46c")
BRASS = ("#3e240e", "#6a4418", "#946626", "#b48434", "#cca04c", "#e6c47c")
IRON = ("#16161e", "#262832", "#3a3e4c", "#545a6c", "#788094", "#a8b0c0")
VERDI = ("#121a18", "#1e2c28", "#2c4038", "#40584a", "#5e7a64", "#8aa488")
OAK = ("#34190c", "#5e3216", "#8a5226", "#ae743a", "#cc9a5c")
CLAY = ("#4a1e10", "#7a3418", "#a44e24", "#c46c36", "#dc9058")
TILE = ("#4a160c", "#7a2814", "#a83e1c", "#c85a28", "#e08244")
MOSS = ("#1c2a0c", "#2e4410", "#46601a", "#627c22", "#86982e")


class Brew:
    """Colours of a glowing liquid, from its coolest to its hottest, and of
    the glass that holds it."""

    def __init__(self, stops, glass, light, glow=0.85):
        self.stops, self.glass, self.light, self.glow = stops, glass, light, glow


FIRE = Brew(("#6a0c02", "#a01a02", "#c83202", "#d85004", "#e0720a", "#e89a24"), ("#3c4048", "#6c7078", "#aab0b8"), "#ff8a30")
VENOM = Brew(("#0a2e0c", "#14500e", "#22700e", "#3a8e10", "#62aa18", "#98c43a"), ("#1a2a24", "#3a5046", "#78907e"), "#7cff30")
AZURE = Brew(("#0a1a5a", "#12308a", "#1c4cb4", "#2e6ccc", "#4a90d8", "#80b8e0"), ("#2a2e3a", "#5a6270", "#98a0b0"), "#4080ff", 0.6)
PLUM = Brew(("#3a0c4a", "#5e1470", "#82209a", "#a03cb0", "#b860c4", "#d090d8"), ("#34283a", "#645870", "#a098b0"), "#c050ff", 0.6)
# ---------------------------------------------------------------- motion
def easing(u, how="e"):
    u = min(1.0, max(0.0, u))
    if how == "e":
        return u * u * (3 - 2 * u)
    if how == "s":
        return 1 - (1 - u) ** 3
    if how == "i":
        return u * u
    if how == "I":
        return u * u * u
    if how == "o":
        return back(u, 1.8)
    return u


def _val(v):
    return np.asarray(v, float) if isinstance(v, (tuple, list, np.ndarray)) else v


def track(t, *ks):
    """Keyed values: (time, value[, ease]). ease shapes the approach:
    e smooth, l linear, s snap out, i accelerate, o overshoot."""
    if t <= ks[0][0]:
        return _val(ks[0][1])
    for k0, k1 in zip(ks, ks[1:]):
        if t <= k1[0]:
            u = easing((t - k0[0]) / max(k1[0] - k0[0], 1e-9), k1[2] if len(k1) > 2 else "e")
            a, b = _val(k0[1]), _val(k1[1])
            return a + (b - a) * u
    return _val(ks[-1][1])


class Act:
    """Keyed channels for a performance. Each key (time, {channel: value}[, ease])
    holds every channel it leaves out."""

    def __init__(self, base, *ks):
        self.base = {k: _val(v) for k, v in base.items()}
        self.keys = []
        cur = dict(self.base)
        for k in ks:
            cur = dict(cur)
            cur.update({c: _val(v) for c, v in k[1].items()})
            self.keys.append((k[0], cur, k[2] if len(k) > 2 else "e"))

    def __call__(self, t):
        K = self.keys
        if t <= K[0][0]:
            return dict(K[0][1])
        for (t0, a, _), (t1, b, how) in zip(K, K[1:]):
            if t <= t1:
                u = easing((t - t0) / max(t1 - t0, 1e-9), how)
                return {c: a[c] + (b[c] - a[c]) * u for c in a}
        return dict(K[-1][1])


def rattle(t, a, b, n=6, ph=0.0):
    """A shudder that dies away between a and b."""
    if t <= a or t >= b:
        return 0.0
    u = (t - a) / (b - a)
    return math.sin((u * n + ph) * TAU) * (1 - u) ** 1.5 * min(1.0, u * 12)


def twitch(t, n=3, ph=0.0):
    """Nervous needle motion that loops over t in 0..1."""
    return 0.55 * wave(t, ph, n) + 0.3 * wave(t, ph * 1.7 + 0.2, n * 3 + 1) + 0.15 * wave(t, ph + 0.6, n * 7)


def swell(u):
    """A bubble over its life u in 0..1: grows, holds and pops."""
    u = u % 1.0
    if u < 0.6:
        return 0.25 + 0.75 * ease(u / 0.6)
    if u < 0.72:
        return 1.0 + 0.25 * (u - 0.6) / 0.12
    if u < 0.8:
        return 1.25 - 1.2 * (u - 0.72) / 0.08
    return 0.05 + 0.2 * (u - 0.8) / 0.2


def flick(t, ph=0.0):
    return 0.5 * wave(t, ph, 7) + 0.3 * wave(t, ph + 0.3, 11) + 0.2 * wave(t, ph + 0.7, 17)


# ---------------------------------------------------------------- painters
def metal_painter(pal, tone=0.5, dent=0.0, patina=None, amt=0.3, f=1.0, edge=0.12):
    """Hand painted metal for a Batch. L.k[0] shifts the tone."""
    def paint(t, L=None):
        nz = t.n[:, 2]
        v = tone + 0.2 * nz + (fbm(t.p, 16 * f, 2, 6) - 0.5) * 0.4
        # soft sheen bands so that upright pipes keep some life
        az = np.arctan2(t.n[:, 0], t.n[:, 1])
        v = v + 0.07 * np.cos(az * 3 + 0.6) * (1 - np.abs(nz))
        if dent:
            off, d, gap, cid = voro(t.p, 38 * f, 4)
            v = v + dent * (off[:, 2] * 0.22 + (cid - 0.5) * 0.08)
        if L is not None:
            v = v + L.k[:, 0] + 0.08 * L.up
            if edge:
                x, y, hx, hy, e = face_coords(L)
                v = v + edge * (1 - sstep(0.002, 0.012, e)) * (L.k[:, 1] < 0.5)
        c = ramp3(pal, v)
        if patina:
            k = sstep(0.58, 0.72, fbm(t.p * [1, 1, 0.6], 11 * f, 3, 12)) * amt
            c = over(c, patina, k)
        return c
    return paint


def brew_paint(brew, P, heat, f=30.0, seed=0, cells_=1.0):
    """Molten, marbled liquid. heat in 0..1 sets the base."""
    w = fbm(P, f * 0.3, 3, seed + 3) - 0.5
    w2 = fbm(P + 3.1, f * 0.45, 2, seed + 7) - 0.5
    Q = P + np.column_stack([w, w2, w - w2]) * (3.0 / f)
    vein = np.abs(fbm(Q, f * 0.5, 2, seed + 1) - 0.5)
    d1, gap, cid = cells(Q, f, seed)
    v = heat + w * 0.8 + w2 * 0.4
    v = v + (1 - sstep(0.0, 0.07, vein)) * 0.16 * cells_
    v = v + (cid - 0.5) * 0.10 * cells_ + (0.5 - d1) * 0.18 * cells_ - (1 - sstep(0.0, 0.15, gap)) * 0.06 * cells_
    v = v + 0.22 * sstep(0.2, 0.08, d1) * (cid > 0.72) * cells_
    return ramp3(brew.stops, v)


def glints(az, el, n=3, ph=0.4, width=0.10, lo=0.25, hi=0.95):
    """Painted window reflections around a round glass. az in radians, el
    the elevation in radians."""
    u = ((az + ph) / TAU * n) % 1.0 - 0.5
    u = u * TAU / n
    span = sstep(lo, lo + 0.12, el) * (1 - sstep(hi - 0.12, hi, el))
    a = (1 - sstep(width * 0.6, width, np.abs(u))) * span
    b = (1 - sstep(width * 0.2, width * 0.4, np.abs(u - width * 2.0))) * sstep(lo + 0.1, lo + 0.2, el) * (1 - sstep(hi - 0.3, hi - 0.2, el))
    return np.maximum(a, b * 0.8)


def liquid_painter(brew, f=4.0, glow_k=0.0):
    """Liquid seen through glass, for pieces whose frame is centred on the
    bulb with L.h = (radius, radius, half height) and L.k[0] the fill line
    in units of the radius."""
    def paint(t, L):
        R = L.h[:, 0]
        q = L.q / R[:, None]
        fill = L.k[:, 0]
        depth = fill - q[:, 2]
        az = np.arctan2(q[:, 0], q[:, 1])
        # hot hearts repeat around the bulb so that every side glows
        heart = 0.5 + 0.5 * np.cos(az * 3 + L.r * 6 + 1.0)
        mid = np.exp(-((q[:, 2] - (fill - 0.5)) / 0.45) ** 2)
        heat = 0.42 + glow_k + L.k[:, 1] + 0.3 * mid * (0.5 + 0.5 * heart) - 0.2 * sstep(0.7, 1.5, depth)
        P = q + L.r[:, None] * 9
        c = brew_paint(brew, P, heat, f * 0.8, 5, 0.7)
        d1, gap, cid = cells(P * [1, 1, 0.9], f * 1.6, 8)
        bub = (cid > 0.6) * (1 - sstep(0.16, 0.26, d1))
        c = over(c, brew.stops[-1], bub * 0.75)
        c = over(c, brew.stops[-1], (1 - sstep(0.03, 0.13, depth)) * 0.9)
        el = np.arcsin(np.clip(L.n[:, 2], -1, 1))
        g = glints(az, el, 3, L.r * 6, 0.08, -0.25, 0.75)
        return over(c, np.minimum(1, rgb(brew.stops[-1]) * 1.2 + 0.12), g * 0.6)
    return paint


def glass_painter(brew, tint_=0.6):
    """Empty glass above a glowing liquid, in the same frame as liquid_painter."""
    def paint(t, L):
        R = L.h[:, 0]
        q = L.q / R[:, None]
        fill = L.k[:, 0]
        up = q[:, 2] - fill
        az = np.arctan2(q[:, 0], q[:, 1])
        el = np.arcsin(np.clip(L.n[:, 2], -1, 1))
        heart = 0.5 + 0.5 * np.cos(az * 3 + L.r * 6 + 1.0)
        base = ramp3(brew.glass, 0.45 + 0.3 * L.n[:, 2] + 0.3 * (heart - 0.5) + (noise(q + L.r[:, None] * 7, 3, 2) - 0.5) * 0.15)
        warm = ramp3(brew.stops, 0.55 + 0.2 * (1 - sstep(0, 0.6, up))) * 1.2
        k = tint_ * (0.08 + 0.92 * (1 - sstep(0.0, 0.6, up))) * (0.6 + 0.4 * heart)
        c = over(base, warm, k)
        # the far surface of the liquid, glimpsed through the glass
        surf = L.k[:, 2]
        if (surf > 0).any():
            s = (1 - sstep(surf * 0.85, surf, up + 0.025 * np.sin(az * 5))) * (surf > 0)
            c = over(c, brew_paint(brew, q * [1, 1, 2.5] + L.r[:, None] * 9, 0.8, 3.5, 9, 0.7) * 1.25, s * 0.9)
        g = glints(az, el, 3, L.r * 6, 0.13, 0.2, 1.1)
        neck = (1 - sstep(0.2, 0.4, np.abs(((az + L.r * 6) / TAU * 3 % 1.0) - 0.5) * 4)) * (q[:, 2] > 0.95)
        return over(c, "#fffaf2", np.maximum(g * 0.9, neck * 0.6))
    return paint


def ember_painter(brew, f=40.0, heat=0.55):
    def paint(t, L=None):
        d1, gap, cid = cells(t.p, f, 3)
        v = heat + (cid - 0.5) * 0.5 + 0.3 * (1 - sstep(0.0, 0.15, gap)) - 0.25 * sstep(0.1, 0.5, 0.6 - d1) * (cid < 0.5)
        v = v + 0.15 * t.n[:, 2] + (noise(t.p, f * 0.4, 1) - 0.5) * 0.4
        return ramp3(brew.stops, v)
    return paint


def plain(c, amt=0.08, f=20):
    cc = rgb(c)
    return lambda t, L=None: cc * (1 + amt * 4 * (noise(t.p, f, 3) - 0.5) + 0.12 * t.n[:, 2])[:, None]


def moss(amt=0.5, pal=MOSS, seed=0, z1=9.0):
    """Post effect: moss creeping over upward faces and down in streaks."""
    def f(t, c):
        nz = fbm(t.p, 6, 3, seed + 21) - 0.5
        streak = fbm(t.p * [1, 1, 0.3], 13, 2, seed + 22) - 0.5
        off, d2, g2, c2 = voro(t.p, 55, seed + 4)
        k = t.n[:, 2] * 0.45 + nz * 1.5 + streak * 1.0 + (amt - 0.5) * 1.2 + (c2 - 0.5) * 0.12
        k = k - sstep(z1 - 0.3, z1, t.z) * 0.6
        w = sstep(0.42, 0.48, k)
        mv = 0.42 + 0.25 * t.n[:, 2] + (c2 - 0.5) * 0.3 + off[:, 2] * 0.4 + (0.5 - d2) * 0.3 + nz * 0.9 - 0.2 * (1 - sstep(0.45, 0.7, k))
        c = c * (1 - 0.3 * sstep(0.32, 0.44, k))[:, None]
        return over(c, ramp3(pal, mv), w)
    return f


def soot(p, r, amt=0.5, up=1.8):
    """Post effect: soot staining above a hearth mouth."""
    p = V(p)

    def f(t, c):
        d = t.p - p
        d = d * [1, 1, 1 / up]
        d[:, 2] = np.where(d[:, 2] < 0, d[:, 2] * 4, d[:, 2])
        k = (1 - sstep(0.2, 1.0, np.linalg.norm(d, axis=1) / r + (noise(t.p * [1, 1, 0.4], 14, 5) - 0.5) * 0.5)) * amt
        return over(c, "#1e1818", k)
    return f


# ---------------------------------------------------------------- geometry
def sphere_prof(r, a0, a1, k, z=0.0, sz=1.0):
    """Profile of a ball between elevations a0 and a1 in degrees."""
    return [(max(0.0, r * math.cos(math.radians(a))), z + r * sz * math.sin(math.radians(a))) for a in np.linspace(a0, a1, k + 1)]


def ball_(r, n=8, k=4, sz=1.0):
    return revolve(sphere_prof(r, -90, 90, k, 0, sz), n, hard=90)


def dome_(r, n=6, k=2, sz=1.0):
    return revolve(sphere_prof(r, 0, 90, k, 0, sz), n, hard=90)


def rounded(pts, bend=0.06, k=2):
    """A polyline with its corners rounded off."""
    P = [V(p) for p in pts]
    out = [P[0]]
    for i in range(1, len(P) - 1):
        a, b, c = P[i - 1], P[i], P[i + 1]
        la, lc = np.linalg.norm(a - b), np.linalg.norm(c - b)
        d = min(bend, la * 0.48, lc * 0.48)
        p0, p1 = b + (a - b) / la * d, b + (c - b) / lc * d
        for u in np.linspace(0, 1, k + 1):
            out.append((1 - u) ** 2 * p0 + 2 * u * (1 - u) * b + u * u * p1)
    out.append(P[-1])
    return np.array(out)


def tube_(pts, r, n=6, caps=(False, False), scale=1.0):
    return sweep(pts, ngon(n, r, 180 / n), scale=scale, caps=caps, smooth=True)


def band_(r, w, n=6, lip=1.3):
    return revolve([(r * 0.97, -w / 2), (r * lip, 0), (r * 0.97, w / 2)], n, hard=90)


def ring_(R, r, n=8, k=3):
    """A low torus in the xy plane."""
    prof = [(R + r * math.cos(a), r * math.sin(a)) for a in np.linspace(-math.pi / 2, 1.5 * math.pi, k + 1)]
    return revolve(prof, n, hard=130)


def hoop_(c, r, z, h, d, n=16, a0=0.0, arc=360.0, under=True):
    """A cheap moulded band standing d proud of a wall of radius r."""
    prof = ([(r - 0.005, z - h / 2), (r + d, z - h / 2 + h * 0.25)] if under else [(r + d, z - h / 2)]) + [(r + d, z + h / 2 - h * 0.25), (r - 0.005, z + h / 2)]
    return revolve(prof, n, a0, arc, c=(c[0], c[1], 0), hard=60)


def front(outline, d=0.0):
    """A flat shape drawn in (x, z), facing +y at depth d."""
    # facing(+y): local x = -x, local y = z
    return flatpoly(np.asarray(outline, float), d).xf(facing((0, 1, 0)))


def extrude(outline, d0, d1, bev=0.0, **kw):
    """Extrude an outline drawn in (x, z) from depth d0 to d1 along +y."""
    return prism(outline, d1 - d0, bev, z0=d0, **kw).xf(facing((0, 1, 0)))


def quad(a, b, c, d, N=None):
    P = np.array([a, b, c, d], float)
    if N is not None and np.cross(P[1] - P[0], P[2] - P[0]) @ V(N) < 0:
        P = P[::-1]
    return Faces().poly(P, N).mesh()


# ---------------------------------------------------------------- the workshop
class Still(Tower):
    """A Tower whose shot carries along every bone below those it moves:
    the game lays the shot over the idle one bone at a time."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.kept = []      # [(ranges {id(part): (a, b)}, bone names, point names)]

    def regroup(self, parts):
        super().regroup(parts)
        # outbuildings rise and fall in one piece
        byname = {self.index[c["name"]]: c for c in self.chunks}
        for ranges, bones, pts in self.kept:
            sel = [(p, ranges[id(p)]) for p in parts if id(p) in ranges]
            if not sel:
                continue
            votes = {}
            for p, (a, b) in sel:
                for j in p.W[a:b].argmax(1):
                    if j in byname:
                        votes[j] = votes.get(j, 0) + 1
            if not votes:
                continue
            up = [j for j in votes if byname[j]["s"] > 0] or list(votes)
            low = min(byname[j]["s"] for j in up)
            tgt = max((j for j in up if byname[j]["s"] == low), key=votes.get)
            c = byname[tgt]
            for p, (a, b) in sel:
                p.W[a:b] = 0
                p.W[a:b, tgt] = 1
                c["lo"] = np.minimum(c["lo"], p.mesh.v[a:b].min(0))
                c["hi"] = np.maximum(c["hi"], p.mesh.v[a:b].max(0))
            c["piv"] = V(c["piv"][0], c["piv"][1], max(0.0, c["lo"][2]))
            for bn in bones:
                self.bones[self.index[bn]].parent = tgt
            for n in pts:
                self.points[n] = (c["name"], self.points[n][1])

    def _clips(self):
        super()._clips()
        for b in self.bones:
            if b.parent >= 0 and self.bones[b.parent].upper:
                b.upper = 1.0


class Works:
    """Collects the pieces of one tower by material and bone."""

    def __init__(self, name, brew=FIRE, pal=STONE, seed=1, metal=COPPER, trim=BRASS, dark=IRON):
        self.T = Still(name)
        self.crew = []
        self.skins = {}
        self.brew, self.pal = brew, pal
        self.rng = np.random.default_rng(seed)
        self.seed = seed
        self.kinds, self.batches = {}, {}
        self.post, self.spots, self.reacts = [], [], []
        self.T.tally = {}
        self.groups, self._g = [], None
        self.kind("stone", stone_painter(pal, edge=0.016, f=1.3), ao=0.8)
        self.kind("wood", wood_painter(OAK, tone=0.5, f=1.3), ao=0.7)
        self.kind("metal", metal_painter(metal, 0.46, patina="#3e7a66" if metal is COPPER else None, amt=0.18), gloss=0.55, metal=0.45, ao=0.6)
        self.kind("trim", metal_painter(trim, 0.46), gloss=0.55, metal=0.45, ao=0.6)
        self.kind("iron", metal_painter(dark, 0.48), gloss=0.45, metal=0.45, ao=0.7)
        self.kind("dark", plain("#1a1416"), texel=0.3, ao=0.0, lit=False)
        self.kind("cork", plain("#a87a48", 0.12, 60), texel=0.6, ao=0.5)
        self.kind("ember", ember_painter(brew), glow=0.9, gloss=0, texel=0.7, ao=0, lit=False)
        self.kind("hot", lambda t, L: ramp3(brew.stops, 0.78 + 0.2 * t.n[:, 2] + (noise(t.p, 50, 2) - 0.5) * 0.3), glow=0.95, gloss=0, texel=0.5, ao=0, lit=False)
        self.kind("clay", self._clay, gloss=0.15, ao=0.7)
        self.brews = {}
        self.glassware(brew)

    def _clay(self, t, L):
        v = 0.5 + 0.18 * t.n[:, 2] + 0.14 * L.up + (L.r - 0.5) * 0.2 + (fbm(t.p, 25, 2, 3) - 0.5) * 0.35 + L.k[:, 0]
        v = v + 0.04 * np.sin(L.q[:, 2] * 260)
        return ramp3(CLAY, v)

    def glassware(self, brew, key=""):
        self.brews[key] = brew
        self.kind("liq" + key, liquid_painter(brew), glow=brew.glow, gloss=0.5, texel=1.3, ao=0.2, lit=False)
        self.kind("glass" + key, glass_painter(brew), glow=0.25, gloss=1.0, texel=1.3, ao=0.3, lit=False)
        return key

    def kind(self, name, painter, lit=True, **kw):
        self.kinds[name] = (painter, lit, kw)

    def b(self, kind, bone="root"):
        key = (kind, bone)
        if key not in self.batches:
            painter, lit, kw = self.kinds[kind]
            self.batches[key] = Batch(painter, seed=self.seed * 31 + len(self.batches), bone=bone, **kw)
        return self.batches[key]

    def add(self, kind, m, bone="root", M=None, o=(0, 0, 0), tone=0.0, round_=False, **kw):
        """Add a piece. Without M and o the mesh is taken as placed."""
        k = kw.pop("k", (tone, 1.0 if round_ else 0.0))
        return self.b(kind, bone).add(m, M, o, k=k, **kw)

    def put(self, mesh, fn, bone="root", lit=True, tag="misc", **kw):
        self.T.tally[tag] = self.T.tally.get(tag, 0) + len(mesh.f)
        post = self._post if lit else []
        return surface(self.T, mesh, fn, post, bone=bone, **kw)

    @property
    def _post(self):
        if not hasattr(self, "_chain"):
            self._chain = [self._apply]
        return self._chain

    def _apply(self, t, c):
        for f in self.post:
            c = f(t, c)
        if self.spots:
            if not hasattr(self, "_gs"):
                self._gs = glow_spots(self.spots, self.brew.light, 0.55)
            c = self._gs(t, c)
        return c

    def light(self, p, r):
        self.spots.append((V(p), r))

    def bone(self, name, at, parent="root", tail=None):
        self.T.bone(name, parent, at, tail)
        return name

    def idle(self, fn):
        self.T.add_move(fn)
        return fn

    def react(self, fn):
        self.reacts.append(fn)
        return fn

    def keep(self, on=True):
        """Everything built between keep() and keep(False) stays in one
        piece when the tower is built or sold."""
        snap_ = ({k: len(b.ms) for k, b in self.batches.items() if k[1] == "root"}, len(self.T.parts), len(self.T.bones), set(self.T.points))
        if on:
            self._g = snap_
        elif self._g:
            self.groups.append((self._g, snap_))
            self._g = None

    def _kept(self, emitted):
        T = self.T
        for (b0, p0, n0, q0), (b1, p1, n1, q1) in self.groups:
            ranges = {}
            for p in T.parts[p0:p1]:
                if isinstance(p.W[0], str) and p.W[0] == "root":
                    ranges[id(p)] = (0, len(p.mesh.v))
            for k, m1 in b1.items():
                m0 = b0.get(k, 0)
                if m1 > m0:
                    part, off = emitted[k]
                    ranges[id(part)] = (off[m0], off[m1])
            bones = [b.name for b in T.bones[n0:n1] if b.parent == 0]
            self.T.kept.append((ranges, bones, [n for n in q1 - q0 if T.points[n][0] == "root"]))

    def finish(self, shoot, dur=1.4, hit=0.32, cues=None, **kw):
        self.keep(False)
        for sk in self.skins.values():
            self.T.tally["crew"] = self.T.tally.get("crew", 0) + sk.tris()
            sk.emit(self.T)
        emitted = {}
        for (kind, bone), b in self.batches.items():
            if self.kinds[kind][1]:
                b.post.append(self._apply)
            self.T.tally[kind] = self.T.tally.get(kind, 0) + b.tris()
            b.emit(self.T)
            if b.ms:
                emitted[(kind, bone)] = (self.T.parts[-1], np.cumsum([0] + [len(m.v) for m in b.ms]))
        self._kept(emitted)

        def fire(p, t):
            shoot(p, t)
            for f in self.reacts:
                f(p, t)
        self.T.fire(dur, hit, fire, cues={k: round(v, 3) for k, v in (cues or {}).items()})
        for i, F in enumerate(self.crew):
            F.entrances(i)
        kw.setdefault("split", 2)
        return self.T.done(**kw)

    # ------------------------------------------------------------ masonry
    def footing(self, R, h=0.07, n=20, c=(0, 0), inner=0.0, proud=0.4, floor=None, pal=None, seg=20, skip=None, depth=0.12):
        """A cheaper round footing: a moulded ring painted as kerb stones,
        with some real stones standing proud of it."""
        pal = pal or self.pal
        c3 = (c[0], c[1], 0)
        rng = self.rng
        jit = rng.uniform(-0.008, 0.008, seg)
        m = revolve([(R, 0.0), (R - 0.006, h - 0.018), (R - 0.026, h), (R - depth, h)], seg, c=c3, hard=50,
                    rmod=lambda r, z, a, j, i: r + jit[j])

        def fn(t):
            a = (np.arctan2(t.x - c[0], t.y - c[1]) / TAU) % 1.0
            rr = np.hypot(t.x - c[0], t.y - c[1])
            u = a * n + 0.3
            i = np.floor(u) % n
            w = TAU * R / n
            x = (u - np.floor(u) - 0.5) * w
            top = t.n[:, 2] > 0.6
            y = np.where(top, rr - (R - depth / 2), t.z - h / 2)
            hy = np.where(top, depth / 2, h / 2)
            e = np.minimum(w / 2 - np.abs(x), hy - np.abs(y) + 0.004)
            col_ = tint(pal, hsh(i, 1.7), hsh(i, 6.1)) * (0.97 + 0.09 * grain(t.p, 1.3, 2))[:, None]
            col_ = over(col_, pal["light"], (1 - sstep(0.006, 0.022, e)) * 0.4)
            col_ = col_ * np.where(top, 1.0, 0.8 + 0.2 * t.z / h)[:, None]
            return over(col_, pal["mortar"], 1 - sstep(0.002, 0.007, w / 2 - np.abs(x)))
        self.put(m, fn, texel=0.9, ao=0.8, tag="plinth")
        fl = floor or (lambda t: flagstones(t, pal, 7.0, 0.92))
        self.put(revolve([(R - depth + 0.01, h - 0.004), (inner, h - 0.004)], seg, c=c3), fl, texel=0.7, ao=0.8, tag="plinth")
        st = self.b("stone")
        for i in range(n):
            a = (i + 0.5 - 0.3) / n * 360
            if rng.random() > proud or (skip and skip(a)):
                continue
            half = math.pi / n
            ro, ri = R + 0.012, R - depth
            w1, w0 = 2 * ro * math.sin(half) - 0.01, 2 * ri * math.sin(half) - 0.01
            st.add(wedge(w0, w1, ro - ri, h + 0.012, 0.02), wall_frame(a), polar(a, (ro + ri) / 2, 0, c), k=(0.02, 0))
        return h - 0.004

    def drum(self, c, prof, n=16, course_h=0.1, width=0.17, seed=0, pal=None, post=(), bone="root", texel=1.0, a0=0.0, arc=360.0, flat=False, paint=None, **kw):
        """A round wall of painted masonry. Returns its Courses."""
        pal = pal or self.pal
        R = float(np.mean([p[0] for p in prof]))
        C = Courses(TAU * R, course_h, width, seed=seed + self.seed, z0=prof[0][1] - 0.01, rows=int((prof[-1][1] - prof[0][1]) / course_h) + 6)
        fn = paint or parapet_paint(C, c, R, pal, gap=0.006, bev=0.016, f=1.3, **kw)
        self.put(revolve(prof, n, a0, arc, c=(c[0], c[1], 0), hard=40, flat=flat), fn, bone, texel=texel, ao=0.75, tag="drum")
        if post:
            self._extra(post)
        C.R = R
        return C

    def _extra(self, post):
        part = self.T.parts[-1]
        f0 = part.mats[0].color

        def f(t):
            c = f0(t)
            for g in post:
                c = g(t, c)
            return c
        part.mats[0] = part.mats[0].but(color=f)

    def block(self, x0, x1, y0, y1, z0, z1, faces="fblrt", course_h=0.1, width=0.17, seed=0, pal=None, post=(), M=None, o=(0, 0, 0), bone="root", texel=1.0, mesh=None):
        """A boxy wall of painted masonry, optionally turned by M about o."""
        pal = pal or self.pal
        C = Courses(6.0, course_h, width, seed=seed + 40 + self.seed, z0=z0 - 0.01, rows=40)
        m = mesh if mesh is not None else wallbox(x0, x1, y0, y1, z0, z1, faces, cell=0.3)
        M = np.eye(3) if M is None else M
        o = V(o)

        def fn(t):
            q = (t.p - o) @ M; n = t.n @ M
            an = np.abs(n)
            s = np.where(an[:, 0] > an[:, 1], q[:, 1] + 2.3 + (n[:, 0] > 0) * 1.1, q[:, 0] + 0.7 + (n[:, 1] < 0) * 3.1)
            out = masonry(C, s, q[:, 2], t.p, pal, gap=0.006, bev=0.016, f=1.3)
            top = n[:, 2] > 0.7
            if top.any():
                out = np.where(top[:, None], flagstones(t, pal, 8.0, 1.0), out)
            return np.where((n[:, 2] < -0.7)[:, None], out * 0.6, out)
        self.put(m.xf(M, o), fn, bone, texel=texel, ao=0.75, tag="block")
        if post:
            self._extra(post)
        return C

    def chimney(self, c, z0, z1, w=0.15, w1=None, yaw=0.0, pal=None, split=None, smoke=1.0, bone="root"):
        """A square tapering stack with a hollow cap."""
        pal = pal or self.pal
        w1 = w1 or w * 0.8
        M = rotm(0, 0, yaw)
        o = V(c[0], c[1], 0)
        cap = 0.06
        zt = z1 - cap
        hw = lambda z: lerp(w, w1, (z - z0) / (zt - z0)) / 2

        def shaft(a, b):
            G = Faces()
            S = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            for i in range(4):
                (ax, ay), (bx, by) = S[i], S[(i + 1) % 4]
                P = [(ax * hw(a), ay * hw(a), a), (bx * hw(a), by * hw(a), a), (bx * hw(b), by * hw(b), b), (ax * hw(b), ay * hw(b), b)]
                G.poly(P)
            return G.mesh()
        cuts = [z0] + ([split] if split else []) + [zt]
        stain = lambda t, cc: over(cc, "#221c1c", sstep(zt - 0.25, zt, t.z + (noise(t.p, 20, 2) - 0.5) * 0.1) * 0.45)
        for a, b in zip(cuts, cuts[1:]):
            self.block(0, 0, 0, 0, z0, z1, course_h=0.075, width=0.11, seed=7, pal=pal, M=M, o=o, mesh=shaft(a, b), post=[stain], bone=bone)
        st = self.b("stone", bone)
        e = w1 / 2 + 0.022
        th = 0.045
        # cap around a dark flue
        i_ = e - th
        st.add(revolve([(hw(zt) * 1.41, zt - 0.01), (e * 1.41, zt + 0.005), (e * 1.41, zt + cap), (i_ * 1.41, zt + cap)], 4, a0=45, flat=True), M, o, k=(0.0, 0))
        self.add("dark", revolve([(i_ * 1.41, zt + cap), (i_ * 1.41, zt - 0.02)], 4, a0=45), bone, M, o)
        self.add("dark", flatpoly(rect(2 * i_, 2 * i_), zt + 0.005), bone, M, o)
        if smoke:
            self.T.fx("smoke", (c[0], c[1], z1 + 0.02), smoke, bone)
        return o + V(0, 0, z1)

    def steps(self, o, a, w, n=2, rise=0.05, run=0.07, bone="root"):
        """Steps descending outward from o (the top front edge's foot line)."""
        M = wall_frame(a)
        st = self.b("stone", bone)
        for i in range(n):
            h = rise * (n - i)
            d = run * (i + 1)
            stone(st, V(o) + M @ V(0, d / 2 - 0.02, h / 2), (w + 0.02 * i, d + 0.04, h), M, bev=0.014, hide=("-z", "-y"), cheap=True, tone=0.03)

    # ------------------------------------------------------------ openings
    def hearth(self, o, a, w=0.2, h=0.26, depth=0.08, out=0.05, thick=0.065, n=5, jambs=1, grate=0, fire=0.0, brew=None,
               bone="root", cheap=False, housing=True, coals=True, light=0.45, rise=None, name=None, sill=True):
        """An arched fire mouth. o is the bottom centre of the opening on the
        wall plane; the face of the housing stands `out` in front of it."""
        brew = brew or self.brew
        M = wall_frame(a)
        o = V(o)
        F = facing(outward(a))
        st = self.b("stone", bone)
        face = o + M[:, 1] * out
        if housing:
            # the block that carries the arch out of a curved wall
            ow, oh = w + thick * 1.7, h + thick * 0.85
            self._housing(face, M, w, h, ow, oh, out + 0.12, rise, bone)
        deep = depth + out
        tun = arch_tunnel(w, h, out - deep, out + 0.004, rise, 6)
        back_ = -depth

        def tunp(t):
            q = (t.p - o) @ M
            k = sstep(out, back_, q[:, 1])
            return ramp3(brew.stops, 0.15 + 0.45 * k - 0.15 * q[:, 2] / h + (noise(t.p, 40, 1) - 0.5) * 0.3)
        self.put(tun.xf(M, o), tunp, bone, lit=False, glow=0.55, texel=0.6, ao=0, tag="hearth")
        self.put(front(arch_pts(w + 0.01, h + 0.005, 6, rise and rise), back_ + 0.002).xf(M, o), self.fire_paint(o, M, w, h, brew, grate), bone,
                 lit=False, glow=0.95, gloss=0, texel=1.4, ao=0, tag="hearth")
        self.add("ember", quad((-w / 2, back_, 0.004), (w / 2, back_, 0.004), (w / 2, out, 0.004), (-w / 2, out, 0.004), (0, 0, 1)), bone, M, o)
        if thick:
            voussoirs(st, face - M[:, 1] * 0.005, F, w, h, thick=thick, depth=0.04, n=n, rise=rise, bev=0.012, jambs=jambs, cheap=cheap, gap=0.007)
        if sill:
            stone(st, face + M @ V(0, 0.0, -0.012), (w + thick * 2.2, 0.09, 0.035), M, bev=0.01, hide=("-z", "-y"), cheap=True, tone=0.02)
        if coals:
            for i, x in enumerate((-0.25, 0.05, 0.28)):
                r = w * (0.16 if i == 1 else 0.13)
                self.add("ember", dome_(r, 5, 1, 0.9), bone, M @ rotm(0, 0, i * 30), o + M @ V(x * w, back_ + deep * (0.45 + 0.2 * (i % 2)), 0.0))
        if grate and grate > 0:
            gy = out - 0.012
            R_, cz, a0 = arch_geom(w, h, rise)
            for i in range(grate):
                x = (i - (grate - 1) / 2) * w / (grate + 0.5)
                top = cz + math.sqrt(max(R_ * R_ - x * x, 0))
                timber(self.b("iron", bone), o + M @ V(x, gy, 0), o + M @ V(x, gy, top), 0.016, 0.016, side=M[:, 1], cheap=True)
            timber(self.b("iron", bone), o + M @ V(-w / 2, gy, h * 0.45), o + M @ V(w / 2, gy, h * 0.45), 0.016, 0.016, side=M[:, 1], cheap=True)
        mid = o + M @ V(0, out - deep * 0.45, 0.03)
        if name:
            self.flames(name, mid, w * 0.7, h * 0.6, M, brew, bone)
        if light:
            self.light(o + M @ V(0, out + 0.1, h * 0.4), light)
        if fire:
            self.T.fx("fire", mid, fire, bone)
        return mid

    def _housing(self, face, M, w, h, ow, oh, d, rise, bone):
        inner = arch_pts(w, h, 6, rise)
        outer = arch_pts(ow, oh, 6, None if rise is None else rise + thick_of(ow, w))
        G = Faces()
        P = lambda q, y: V(q[0], y, q[1])
        for i in range(1, len(inner)):
            j = (i + 1) % len(inner)
            a, b, c, e = P(inner[i], 0), P(inner[j], 0), P(outer[j], 0), P(outer[i], 0)
            G.poly([a, e, c, b], (0, 1, 0))
            G.poly([e, P(outer[i], -d), P(outer[j], -d), c])
        m = G.mesh()
        # make sure the side walls face outward
        fix_out(m, V(0, -d / 2, oh * 0.4), skip_front=True)
        pal = self.pal
        C = Courses(4.0, 0.09, 0.14, seed=3, z0=-0.01, rows=12)

        def fn(t):
            q = (t.p - face) @ M
            return masonry(C, q[:, 0] + q[:, 1] + 1.0, q[:, 2], t.p, pal, gap=0.005, bev=0.014, f=1.3) * 0.9
        self.put(m.xf(M, face), fn, bone, texel=0.7, ao=0.8, tag="hearth")

    def fire_paint(self, o, M, w, h, brew, grate=0):
        def fn(t):
            q = (t.p - o) @ M
            x, z = q[:, 0] / (w / 2), q[:, 2] / h
            fl = fbm(np.column_stack([x * 2.2, z * 1.2, np.full_like(x, o[0] * 7 + o[1] * 3)]), 1.6, 3, 4) - 0.5
            tongue = 0.5 + 0.5 * np.sin(x * 7 + fl * 6 + o[0] * 10)
            core = 1 - np.hypot(x * 0.75, (z - 0.3) * 1.1)
            v = 0.4 + 0.8 * core + fl * 0.7 + 0.18 * tongue * (1 - z)
            d1, gap, cid = cells(t.p, 45, 2)
            low = sstep(0.3, 0.1, z)
            v = v + low * ((cid - 0.5) * 0.5 + 0.2 * (1 - sstep(0, 0.15, gap)))
            c = ramp3(brew.stops, v)
            if grate < 0:
                k = -grate
                u = (x + 1) / 2 * (k + 1)
                bars = (np.abs(u - np.round(u)) < 0.13) & (np.round(u) > 0) & (np.round(u) < k + 1)
                bars |= np.abs(z - 0.45) < 0.05
                c = np.where(bars[:, None], rgb("#1c100c"), c)
            return c
        return fn

    def flames(self, name, p, w, h, M=None, brew=None, parent="root", n=3, amp=1.0):
        """A few low tongues of fire that flicker on a bone of their own."""
        brew = brew or self.brew
        M = np.eye(3) if M is None else M
        p = V(p)
        self.bone(name, p, parent)
        ms = []
        for i in range(n):
            u = (i - (n - 1) / 2) / max(n - 1, 1)
            hh = h * (1 - abs(u) * 0.7)
            r = w * 0.24
            m = revolve([(r * 0.7, 0), (r, hh * 0.28), (r * 0.6, hh * 0.62), (0, hh)], 5, hard=90)
            s = m.v[:, 2] / hh
            m.uv = np.column_stack([s, s])
            m.v[:, 1] *= 0.7
            m.v[:, 0] += np.sin(s * 4 + i) * s * r * 0.5
            ms.append(m.xf(M, p + M @ V(u * w * 0.6, (i % 2) * r * 0.5, 0)))
        self.put(join(ms), lambda t: ramp3(brew.stops, 1.0 - t.u * 0.6 + (noise(t.p, 50, 2) - 0.5) * 0.3), name, lit=False, glow=1.0, gloss=0, texel=0.5, ao=0, tag="flames")
        ph = self.rng.random()
        self.idle(lambda q, t: (q.scale(name, 1 + 0.12 * amp * flick(t, ph)), q.rot(name, 5 * amp * wave(t, ph, 5), 6 * amp * wave(t, ph + 0.4, 8))))
        return name

    def window(self, o, a, w=0.06, h=0.1, brew=None, bone="root", frame_=True, bars=True, d=0.0, light=0.0):
        """A small glowing arched window centred at o on a wall."""
        brew = brew or self.brew
        M = wall_frame(a)
        o = V(o) - UP * h / 2 + M[:, 1] * d

        def fn(t):
            q = (t.p - o) @ M
            x, z = q[:, 0] / (w / 2), q[:, 2] / h
            v = 0.85 - 0.45 * np.hypot(x * 0.8, (z - 0.4) * 1.4) + (noise(t.p, 60, 3) - 0.5) * 0.2
            c = ramp3(brew.stops, v)
            if bars:
                bar = (np.abs(x) < 0.13) | (np.abs(z - 0.45) < 0.06)
                c = np.where(bar[:, None], rgb("#24140c"), c)
            return c
        self.put(front(arch_pts(w, h, 4), 0.008).xf(M, o), fn, bone, lit=False, glow=0.9, gloss=0, texel=1.5, ao=0, tag="window")
        if frame_:
            st = self.b("stone", bone)
            F = facing(outward(a))
            th = max(0.022, w * 0.38)
            inner, outer = arch_pts(w, h, 4), arch_pts(w + 2 * th, h + th, 4, z0=-th * 0.6)
            G = Faces()
            for i in range(len(inner)):
                j = (i + 1) % len(inner)
                A, B = V(*inner[i], 0.006), V(*inner[j], 0.006)
                C_, D = V(*outer[j], -0.02), V(*outer[i], -0.02)
                E, Fq = V(*lerp(inner[i], outer[i], 0.45), 0.026), V(*lerp(inner[j], outer[j], 0.45), 0.026)
                for Q in ([A, E, Fq, B], [E, D, C_, Fq]):
                    G.poly(Q)
            m = fix_out(G.mesh(), V(0, h / 2, -0.2))
            st.add(m, F, o, k=(0.03, 0))
        if light:
            self.light(o + M @ V(0, 0.06, h / 2), light)

    # ------------------------------------------------------------ metalwork
    def pipe(self, pts, r=0.03, kind="metal", n=6, bend=None, collars=(), ck="trim", bone="root", k=2, caps=(False, False), ends=(False, False), tone=0.0):
        """A pipe through corner points. collars are distances 0..1 along it."""
        P = rounded(pts, bend or r * 2.2, k)
        self.add(kind, tube_(P, r, n, caps), bone, tone=tone, round_=True)
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])

        def at(u):
            s = u * L[-1]
            i = min(max(np.searchsorted(L, s) - 1, 0), len(P) - 2)
            f = (s - L[i]) / max(L[i + 1] - L[i], 1e-9)
            return lerp(P[i], P[i + 1], f), norm(P[i + 1] - P[i])
        for u in collars:
            p, d = at(u)
            self.collar(p, d, r, ck, n, bone)
        for e, u, s in ((ends[0], 0.0, 1), (ends[1], 1.0, -1)):
            if e:
                p, d = at(u)
                self.flange(p, d * s, r, ck, n, bone, e if e is not True else 0.0)
        return at

    def collar(self, p, d, r, kind="trim", n=6, bone="root", w=None):
        self.add(kind, band_(r, w or r * 1.1, n, 1.4), bone, frame(d), p, round_=True)

    def flange(self, p, d, r, kind="trim", n=6, bone="root", off=0.0):
        """A flared foot where a pipe leaves a wall along d."""
        m = revolve([(r * 1.8, -0.02), (r * 1.65, r * 0.55), (r * 0.98, r * 0.8)], n, hard=70)
        self.add(kind, m, bone, frame(d), V(p) + norm(d) * off, round_=True)

    def plate_paint(self, c, R, H, z, gores=12, pal=COPPER, rivets=True, rows=2, tone=0.5, patina=0.25, M=None):
        c = V(c)

        def fn(t):
            q = t.p - c
            if M is not None:
                q = q @ M
            a = (np.arctan2(q[:, 0], q[:, 1]) / TAU) % 1.0
            rr = np.hypot(q[:, 0], q[:, 1])
            h = np.clip((q[:, 2] - z) / H, 0, 1)
            el = np.arcsin(h) / (math.pi / 2) if rows >= 0 else h
            u = a * gores
            g = np.floor(u)
            fu = u - g
            gw = TAU * np.maximum(rr, 0.02) / gores
            du = (0.5 - np.abs(fu - 0.5)) * gw
            nr = abs(rows)
            vv = el * nr + 0.0
            row = np.floor(vv)
            arc = H * 1.4 / nr
            dv = (0.5 - np.abs(vv - row - 0.5)) * arc
            r1 = hsh(g, row, 3.0)
            off, d, gap, cid = voro(t.p, 30, 4)
            v = tone - 0.04 + 0.16 * t.n[:, 2] + (r1 - 0.5) * 0.12 + (fbm(t.p, 9, 3, 6) - 0.5) * 0.45
            v = v + off[:, 2] * 0.16 + (cid - 0.5) * 0.06
            v = v + 0.10 * np.sin(fu * math.pi) - 0.05
            v = v + 0.06 * np.cos(a * TAU * 3 + 0.5)
            e = np.minimum(du, dv)
            v = v + 0.14 * (1 - sstep(0.006, 0.02, e)) * sstep(0.002, 0.006, e)
            col_ = ramp3(pal, v)
            if patina:
                k = sstep(0.56, 0.72, fbm(t.p * [1, 1, 0.5], 10, 3, 12)) * patina * (1.2 - h)
                col_ = over(col_, "#3f7a64", k)
            col_ = over(col_, rgb(pal[0]) * 0.7, 1 - sstep(0.002, 0.006, e))
            if rivets:
                # rivets beside each seam and along the foot
                sp = 0.05
                s_ = el * H * 1.4
                ry = (s_ / sp % 1.0 - 0.5) * sp
                rx = (fu * gw) - 0.018
                dd = np.hypot(rx, ry)
                on = (gw > 0.07)
                col_ = over(col_, pal[0], (1 - sstep(0.008, 0.012, dd)) * on * 0.8)
                col_ = over(col_, pal[-1], (1 - sstep(0.003, 0.007, np.hypot(rx + 0.002, ry - 0.003))) * on * 0.8)
            return col_
        return fn

    def rivets(self, c, r, z, n, size=0.014, kind="iron", bone="root", a0=0.0, tilt=0.0, arc=360.0):
        b = self.b(kind, bone)
        for i in range(n):
            a = a0 + arc * i / n
            d = norm(outward(a) + UP * tilt)
            stud(b, polar(a, r, z, c), d, size, 4)

    # ------------------------------------------------------------ glass and brew
    def flask(self, p, r=0.08, fill=0.25, key="", neck=1.0, n=10, k=None, cork=True, bone="root", M=None, lip=True, tone=0.0, nw=0.3, flat=0.75, surf=0.0, cheap=False):
        """A round flask standing on p. fill is the liquid line in radii above
        the bulb's centre. Returns the top of the neck."""
        M = np.eye(3) if M is None else np.asarray(M, float)
        c = V(p) + M @ V(0, 0, r * flat)
        a_lo = -math.degrees(math.asin(flat))
        a_f = math.degrees(math.asin(np.clip(fill, -0.9, 0.9)))
        a_n = math.degrees(math.acos(nw))
        kl, kh = k or ((2, 2) if cheap else (3, 2))
        lo = sphere_prof(r, a_lo, a_f, kl)
        hi = sphere_prof(r, a_f, a_n - 10, kh)
        zn = r * math.sin(math.radians(a_n)) + r * 0.1
        top = zn + r * 0.75 * neck
        hi += [(r * nw, zn)]
        if lip and not cheap:
            hi += [(r * nw, top - r * 0.05), (r * nw * 1.4, top + r * 0.15)]
            top += r * 0.15
        else:
            hi += [(r * nw * (1.2 if lip else 1.0), top)]
        rv = self.rng.random()
        hh = (r, r, r)
        self.b("liq" + key, bone).add(revolve(lo, n, hard=80), M, c, h=hh, r=rv, k=(fill, tone))
        self.b("glass" + key, bone).add(revolve(hi, n, hard=80), M, c, h=hh, r=rv, k=(fill, tone, surf))
        if cork:
            cm = revolve([(r * nw * 0.95, top - r * 0.05), (r * nw * 1.15, top + r * 0.38)], 6 if not cheap else 5, cap1=True, hard=40)
            self.add("cork", cm, bone, M, c)
        elif cork is False:
            self.add("dark", flatpoly(ngon(6, r * nw * 1.15), top - r * 0.06), bone, M, c)
        return c + M @ V(0, 0, top)

    def pool(self, name, c, r, brew=None, n=14, bubbles=4, parent="root", fizz=1.0, bsize=1.0, surge=1.0, avoid=0.0, spin=False):
        """An open surface of bubbling brew. The middle rides on bone
        name+'s' so that it can heave; bubbles swell and pop."""
        brew = brew or self.brew
        c = V(c)
        self.bone(name, c, parent)
        mid = self.bone(name + "s", c, name)
        m = revolve([(r, 0), (r * 0.55, 0.005), (0, 0.01)], n, c=c, hard=90)
        f = 5.5 / max(r, 0.12) * 0.9

        def fn(t):
            d = np.hypot(t.x - c[0], t.y - c[1]) / r
            a = np.arctan2(t.x - c[0], t.y - c[1])
            sw = a + d * 2.5
            P = np.column_stack([np.cos(sw) * d * r, np.sin(sw) * d * r, np.full_like(d, c[0] * 3)])
            heat = 0.9 - 0.55 * sstep(0.1, 1.0, d)
            col_ = brew_paint(brew, P, heat, f, 11, 1.5)
            d1, gap, cid = cells(P, f * 2.2, 4)
            ring = (cid > 0.6) * (1 - sstep(0.03, 0.09, np.abs(d1 - 0.25)))
            return over(col_, brew.stops[-1], ring * 0.6)
        w = lambda P: {mid: 1 - sstep(0.2, 0.95, np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]) / r), name: sstep(0.2, 0.95, np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]) / r)}
        self.put(m, fn, w, lit=False, glow=brew.glow + 0.05, gloss=0.3, texel=1.3, ao=0, tag="pool")
        ph = self.rng.random()
        self.idle(lambda q, t: q.move(mid, z=0.008 * r / 0.2 * wave(t, ph, 3)))
        names = []
        for i in range(bubbles):
            a = i * 360 / bubbles + self.rng.uniform(-25, 25) + ph * 360
            d = r * self.rng.uniform(max(0.3, avoid), 0.72)
            br = r * self.rng.uniform(0.13, 0.2) * bsize
            p = polar(a, d, c[2] - 0.004, c)
            bn = self.bone(f"{name}b{i}", p, name)
            bm = dome_(br, 6, 2, 0.85).xf(None, p)

            def bp(t, p=p, br=br):
                q = (t.p - p) / br
                g = 1 - sstep(0.1, 0.35, np.linalg.norm(q - V(0.35, 0.3, 0.75), axis=1))
                return over(ramp3(brew.stops, 0.55 + 0.35 * q[:, 2]), np.minimum(1, rgb(brew.stops[-1]) * 1.2 + 0.1), g)
            self.put(bm, bp, bn, lit=False, glow=0.9, gloss=0.5, texel=0.8, ao=0, tag="pool")
            cyc = 2 + i % 2
            o_ = (i * 0.37 + 0.15 + ph) % 1.0
            self.idle(lambda q, t, bn=bn, cyc=cyc, o_=o_: q.scale(bn, swell(t * cyc + o_)))
            names.append(bn)
        if surge:
            def react(q, t):
                s = track(t, (0, 0), (0.22, -0.5), (0.36, 1.0, "s"), (0.55, -0.3), (0.72, 0.35), (1.0, 0))
                q.move(mid, z=0.05 * surge * r / 0.2 * s)
                q.move(name, z=0.012 * surge * max(s, -0.5))
            self.react(react)
        if fizz:
            self.T.fx("fizz", c + UP * 0.02, fizz, name)
        return names

    def cauldron(self, c, r, h, z, pal=IRON, n=16, bone="root", handles=(90, -90), heat=True, legs=0, leg_h=0.08, brew=None, paint=None, rim=1.0, k=1.0):
        """A pot-bellied cauldron whose belly starts at z. Returns the height
        and radius of the liquid."""
        brew = brew or self.brew
        c3 = V(c[0], c[1], 0)
        S = [(0.0, 0.0), (0.5, 0.04), (0.82, 0.18), (1.0, 0.42), (0.97, 0.64), (0.84, 0.84), (0.83, 0.9)]
        body = [(a * r, z + b * h) for a, b in S]
        lip = [(0.83 * r, z + 0.9 * h), (0.83 * r + 0.1 * r * rim, z + 0.92 * h), (0.83 * r + 0.12 * r * rim, z + 1.0 * h), (0.80 * r, z + 1.02 * h)]
        inner = [(0.80 * r, z + 1.02 * h), (0.76 * r, z + 0.86 * h)]
        base = metal_painter(pal, 0.5, dent=1.0, f=0.8)

        def fn(t):
            col_ = base(t)
            u = (t.z - z) / h
            col_ = col_ * (0.8 + 0.3 * sstep(0.2, 0.9, u))[:, None]
            if paint:
                col_ = paint(t, col_, u)
            if heat:
                kk = (1 - sstep(0.05, 0.5, u + (noise(t.p, 18, 3) - 0.5) * 0.2))
                col_ = over(col_, ramp3(brew.stops, 0.25 + 0.4 * kk) * 1.1, kk * 0.75)
            return col_
        self.put(revolve(body, n, c=c3, hard=70), fn, bone, gloss=0.45, metal=0.45, ao=0.7, tag="cauldron")
        rp = metal_painter(pal, 0.42, f=1.2)
        self.put(revolve(lip, n, c=c3, hard=50), lambda t: rp(t) * 0.8, bone, gloss=0.4, metal=0.35, ao=0.6, tag="cauldron")
        self.put(revolve(inner, n, c=c3), lambda t: ramp3(brew.stops, 0.15 + 0.4 * sstep(z + 1.02 * h, z + 0.88 * h, t.z)), bone, lit=False, glow=0.5, texel=0.5, ao=0, tag="cauldron")
        for a in handles:
            d = outward(a)
            p = polar(a, r * 0.9, z + h * 0.74, c)
            hr = r * 0.2
            # a loop standing out from the shoulder
            pts = [p + d * (hr * (0.2 + 1.0 * math.sin(s))) + UP * hr * math.cos(s) * 1.1 for s in np.linspace(0.1, math.pi - 0.1, 6)]
            self.add("iron", tube_(pts, r * 0.055, 4), bone, tone=0.08, round_=True)
        for i in range(legs):
            a = 180 / legs + i * 360 / legs
            p0, p1 = polar(a, r * 0.55, z + h * 0.15, c), polar(a, r * 0.72, z - leg_h, c)
            self.add("iron", tube_([p0, lerp(p0, p1, 0.5) + outward(a) * 0.01, p1], r * 0.11, 5, scale=[1.2, 0.9, 0.8]), bone, round_=True)
        return z + 0.9 * h, r * 0.79

    def pot(self, p, r=0.07, h=0.15, n=8, bone="root", kind="clay", glow=False, ears=False, tone=0.0, yaw=0.0, cheap=False):
        """A clay storage jar standing on p."""
        if cheap:
            prof = [(0.6, 0), (1.0, 0.45), (0.62, 0.82), (0.72, 1.0), (0.5, 0.97)]
        else:
            prof = [(0.55, 0), (0.92, 0.25), (1.0, 0.5), (0.8, 0.74), (0.58, 0.84), (0.72, 0.93), (0.68, 1.0), (0.5, 0.98)]
        M = rotm(0, 0, yaw)
        self.add(kind, revolve([(a * r, b * h) for a, b in prof], n, hard=60), bone, M, p, tone=tone)
        self.add("hot" if glow else "dark", disc((0, 0, h * 0.9), r * 0.6, n), bone, M, p)
        if ears:
            for s in (-1, 1):
                pts = [V(s * r * 0.6, 0, h * 0.8), V(s * r * 1.12, 0, h * 0.82), V(s * r * 1.15, 0, h * 0.66), V(s * r * 0.95, 0, h * 0.55)]
                self.add(kind, tube_(pts, r * 0.1, 4), bone, M, p, tone=tone)

    def barrel(self, p, r=0.08, h=0.2, n=10, bone="root"):
        p = V(p)
        prof = [(r * 0.82, 0), (r, h * 0.5), (r * 0.82, h)]

        def fn(t):
            s = round_s(t, p, r)
            u = (t.z - p[2]) / h
            c = planks(s, t.z, t.p, TAU * r / 12, OAK, tone=0.5, f=1.5)
            hp = (np.abs(u - 0.22) < 0.06) | (np.abs(u - 0.78) < 0.06)
            return np.where(hp[:, None], ramp3(IRON, 0.4 + 0.3 * np.cos((u - 0.22) * 40) * 0.5 + 0.1), c)
        self.put(revolve(prof, n, c=p, hard=60), fn, bone, tag="barrel", texel=0.9)
        self.put(disc(p + UP * (h - 0.012), r * 0.84, n), lambda t: planks(t.x - p[0], t.y - p[1], t.p, 0.04, OAK, 0.6, f=1.5), bone, tag="barrel", texel=0.8)

    # ------------------------------------------------------------ instruments
    def gauge(self, name, p, d, r=0.05, parent="root", kind="trim", stem=0.0, amp=30, ph=None):
        """A pressure dial facing d with a twitching needle."""
        p, d = V(p), norm(d)
        F = facing(d)
        self.add(kind, revolve([(r * 0.7, -r * 0.5), (r * 1.15, -r * 0.2), (r * 1.12, r * 0.12), (r * 0.95, r * 0.1)], 8, hard=60), parent, F, p, round_=True)

        def dial(t):
            q = (t.p - p) @ F / r
            rr = np.hypot(q[:, 0], q[:, 1])
            a = np.degrees(np.arctan2(q[:, 0], q[:, 1]))
            c = col("#f0e2c0", len(rr)) * (1 - 0.25 * sstep(0.5, 1, rr))[:, None]
            tick = (np.abs(((a + 180) / 30) % 1 - 0.5) > 0.38) & (rr > 0.62) & (rr < 0.85) & (np.abs(a) < 130)
            red = (a > 50) & (a < 125) & (rr > 0.6) & (rr < 0.86)
            c = np.where(red[:, None], rgb("#c8281a"), c)
            return np.where(tick[:, None], rgb("#2a201a"), c)
        self.put(disc((0, 0, r * 0.06), r, 8).xf(F, p), dial, parent, lit=False, glow=0.15, texel=2.0, ao=0.2, tag="gauge")
        if stem:
            pole(self.b(kind, parent), p - F[:, 1] * r * 0.8, p - F[:, 1] * (r + stem), r * 0.3, seg=5, caps=(False, False))
        o = p + d * r * 0.14
        self.bone(name, o, parent)
        nd = flatpoly([(-0.12 * r, -0.2 * r), (0.12 * r, -0.2 * r), (0.03 * r, 0.8 * r), (-0.03 * r, 0.8 * r)], 0.004)
        self.put(nd.xf(F @ rotm(0, 0, -20), o), lambda t: col("#b01c10", len(t.x)), name, lit=False, texel=0.5, ao=0, tag="gauge")
        ph = self.rng.random() if ph is None else ph
        self.idle(lambda q, t: q.turn(name, d, amp * twitch(t, 2, ph)))
        self.react(lambda q, t: q.turn(name, d, -80 * track(t, (0, 0), (0.3, 1), (0.45, 0.9), (0.9, 0)) + 15 * rattle(t, 0.3, 0.8, 7)))
        return name

    def valve(self, name, p, d, r=0.05, parent="root", kind="trim", stem=0.04, turn=60, ph=None, spokes=3):
        """A hand wheel facing d that turns to and fro."""
        p, d = V(p), norm(d)
        F = facing(d)
        if stem:
            pole(self.b("iron", parent), p - d * (stem + 0.02), p, r * 0.22, seg=5, caps=(False, False))
        self.bone(name, p, parent)
        self.add(kind, ring_(r, r * 0.2, 8, 3), name, F, p, round_=True)
        for i in range(spokes):
            a = math.radians(i * 360 / spokes + 90)
            e = V(math.cos(a) * r, math.sin(a) * r, 0)
            self.add(kind, tube_([(0, 0, 0), e], r * 0.13, 3), name, F, p, round_=True)
        self.add(kind, revolve([(r * 0.3, -r * 0.15), (r * 0.25, r * 0.2), (0, r * 0.25)], 5), name, F, p, round_=True)
        ph = self.rng.random() if ph is None else ph
        # turned in two steps and back again over the loop
        self.idle(lambda q, t: q.turn(name, d, turn * (seg((t + ph) % 1, 0.1, 0.3) - seg((t + ph) % 1, 0.6, 0.8)) - turn * (seg(ph % 1, 0.1, 0.3) - seg(ph % 1, 0.6, 0.8))))
        self.react(lambda q, t: q.turn(name, d, 150 * track(t, (0, 0), (0.28, 1), (0.5, 1), (0.95, 0))))
        return name

def thick_of(ow, w):
    return (ow - w) / 2


def fix_out(m, c, skip_front=False):
    """Turn every triangle of an unshared mesh to face away from c."""
    t = m.v[m.f]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    bad = (fn * (t.mean(1) - V(c))).sum(1) < 0
    if skip_front:
        bad &= ~(m.n[m.f[:, 0], 1] > 0.99)
    m.f[bad] = m.f[bad][:, ::-1]
    m.n = m.n.copy()
    flipn = (m.n[m.f] * np.where(bad, -1, 1)[:, None, None] * fn[:, None]).sum(2) < 0
    idx = m.f[flipn]
    m.n[idx] *= -1
    return m


# ---------------------------------------------------------------- launchers
def ammo_mesh(r, n=7):
    """A stoppered throwing flask centred on the origin: (body, cork)."""
    body = revolve([(0, -r), (r * 0.92, -r * 0.45), (r * 0.92, r * 0.45), (r * 0.36, r * 1.0), (r * 0.36, r * 1.4)], n, hard=85)
    cork = revolve([(r * 0.4, r * 1.35), (r * 0.45, r * 1.75)], 5, cap1=True, hard=40)
    return body, cork


def shot_flask(W, name, c, r, parent, key="", M=None, n=7):
    """A flask ready to fly, centred on c, on a bone of its own."""
    M = np.eye(3) if M is None else M
    W.bone(name, c, parent)
    body, cork = ammo_mesh(r, n)
    W.b("liq" + key, name).add(body, M, c, h=(r, r, r), k=(1.3, 0.15))
    W.add("cork", cork, name, M, c)
    return name


def reload(t, hit=0.3, a=0.62, b=0.85):
    """Scale of a thrown flask: gone at the hit, back during recovery."""
    if t < hit:
        return 1.0
    if t < a:
        return TINY
    return max(TINY, back(lin(t, a, b), 2.0))


def burst(W, name, p, d, r, parent, brew=None, n=7, length=1.6):
    """A gout of fire or froth at a muzzle, hidden until the shot."""
    brew = brew or W.brew
    p, d = V(p), norm(d)
    W.bone(name, p, parent)
    F = frame(d)
    a = np.arange(n * 2) / (n * 2) * TAU
    sp = np.where(np.arange(n * 2) % 2 == 0, 1.0, 0.55)
    ring = lambda rr, z: np.column_stack([np.cos(a) * rr, np.sin(a) * rr, np.broadcast_to(z, a.shape)])
    L_ = r * 1.7 * length
    rows = [ring(r * 0.55, -r * 0.1), ring(r * (0.6 + 0.75 * sp), L_ * (0.25 + 0.2 * sp)), ring(r * 0.6 * (0.6 + 0.5 * sp), L_ * 0.7)]
    m = loft(rows, False, (0, 0, L_ * 0.35))
    m.uv = np.column_stack([np.clip(m.v[:, 2] / (r * 1.7 * length), 0, 1), np.zeros(len(m.v))])
    W.put(m.xf(F, p), lambda t: ramp3(brew.stops, 1.05 - 0.7 * t.u + (noise(t.p, 40, 5) - 0.5) * 0.4), name, lit=False, glow=1.0, gloss=0, texel=0.5, ao=0, tag="burst")
    W.idle(lambda q, t: q.scale(name, TINY))
    return name


def gout(t, hit=0.3, dur=0.22):
    if t < hit - 0.02 or t > hit + dur:
        return TINY
    u = (t - hit + 0.02) / (dur + 0.02)
    return max(TINY, min(1, u * 6) * (1 - u) ** 0.6 * 1.3)


def bore(W, bone, F, mouth, r, depth, n, brew):
    """The glowing throat of a launcher."""
    m = revolve([(r, 0.0), (0, -depth)], n, hard=80)
    mouth = V(mouth); d = F[:, 2]
    W.put(m.xf(F, mouth), lambda t: ramp3(brew.stops, 0.05 + 0.75 * sstep(0.0, depth, -((t.p - mouth) @ d))), bone, lit=False, glow=0.7, gloss=0, texel=0.5, ao=0, tag="bore")


def load(p, t, d, hit=0.3, fr=0.06, name="flask"):
    if t < hit:
        p.move(name, *(-V(d) * fr * 0.5 * seg(t, 0.05, hit * 0.8)))
        p.scale(name, 1.0)
    else:
        u = lin(t, 0.6, 0.9)
        p.scale(name, TINY if u <= 0 else 1.0 if u > 0.15 else max(TINY, u / 0.15))
        p.move(name, *(-V(d) * fr * 2.2 * (1 - back(u, 1.6))))


def barrel_tiles(s, v, P, tw=0.075, th=0.09, pal=TILE, seed=0, tone=0.5):
    """Rows of rounded clay tiles. s runs along the eave, v up the slope."""
    i = np.floor(s / tw)
    fu = s / tw - i
    vv = v / th + 0.0
    j = np.floor(vv)
    fv = vv - j
    r = hsh(i, j, seed + 0.5); r2 = hsh(i, j, seed + 3.5)
    bulge = np.sin(fu * math.pi)
    val = tone + (r - 0.5) * 0.24 + 0.30 * (bulge - 0.6) + 0.10 * (0.5 - fu)
    val = val + 0.14 * (1 - fv) - 0.30 * sstep(0.55, 1.0, fv)
    val = val + 0.16 * (1 - sstep(0.0, 0.1, fv))
    val = val + (noise(P, 30, seed) - 0.5) * 0.15
    c = ramp3(pal, val)
    c = c * (1 + (r2[:, None] - 0.5) * np.array([0.0, 0.25, 0.1]))
    c = over(c, rgb(pal[0]) * 0.6, (1 - sstep(0.0, 0.1, np.minimum(fu, 1 - fu))) * 0.85)
    return over(c, rgb(pal[0]) * 0.6, (1 - sstep(0.0, 0.05, fv)) * 0.5)


def hip_roof(W, c, hx, hy, z, H, tx, ty, M=None, rows=3, pal=TILE, step=0.014, lip=0.035, ridge="clay", bone="root", flare=0.25, tw=0.075):
    """A hipped tile roof over a rectangle of half size hx, hy, rising to a
    flat top of half size tx, ty."""
    M = np.eye(3) if M is None else M
    c = V(c[0], c[1], 0)
    S = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)], float)

    def ring(u, e=0.0, dz=0.0):
        k = (1 - u) * (1 - flare) + flare * (1 - u) ** 2
        ax, ay = tx + (hx - tx) * k + e, ty + (hy - ty) * k + e
        return np.column_stack([S[:, 0] * ax, S[:, 1] * ay, np.full(4, z + H * u + dz)])
    slope = math.hypot(H, hx - tx)
    G = Faces()
    for i in range(rows):
        u0, u1 = i / rows, (i + 1) / rows
        A, B = ring(u0, step, -step * 0.4 if i else 0), ring(u1)
        N0 = ring(u1, step, -step * 0.4)
        for f in range(4):
            g = (f + 1) % 4
            ax = 0 if f % 2 == 0 else 1
            o = f * 3.0
            G.poly([A[f], A[g], B[g], B[f]], None, [(A[f][ax] + o, u0 * slope), (A[g][ax] + o, u0 * slope), (B[g][ax] + o, u1 * slope), (B[f][ax] + o, u1 * slope)])
            if i + 1 < rows:
                G.poly([B[f], B[g], N0[g], N0[f]], None, [(0, -1)] * 4)
    A = ring(0, step)
    D = ring(0, step * 0.5, -lip)
    for f in range(4):
        g = (f + 1) % 4
        G.poly([D[f], D[g], A[g], A[f]], None, [(0, -2)] * 4)
    th = slope / (rows * 1.0) if rows >= 3 else slope / 4

    def fn(t):
        col_ = barrel_tiles(t.u, np.maximum(t.v, 0), t.p, tw, th, pal, 3)
        col_ = np.where((t.v < -0.5)[:, None], rgb(pal[0]) * 0.8, col_)
        return np.where((t.v < -1.5)[:, None], rgb(pal[1]) * 0.8, col_)
    W.put(G.mesh().xf(M, c), fn, bone, gloss=0.25, texel=1.2, ao=0.7, tag="roof")
    W.put(flatpoly(D[:, :2], z - lip, flip=True).xf(M, c), lambda t: planks(t.x, t.y, t.p, 0.07, OAK, 0.3), bone, texel=0.3, tag="roof")
    if tx > 0.01:
        W.put(flatpoly(ring(1)[:, :2], z + H).xf(M, c), lambda t: col(pal[1], len(t.x)), bone, texel=0.3, tag="roof")
    for f in range(4):
        pts = [ring(u, step + 0.004, 0.008)[f] for u in (0, 0.5, 1)]
        W.add(ridge, tube_(pts, 0.028, 4, (True, False)), bone, M, c, tone=0.05)
    return lambda u: ring(u)


# ---------------------------------------------------------------- crew
def loft(P, cap0=False, cap1=False, wrap=True):
    """Smooth surface through rings P[rows, cols, 3], facing outward.
    uv = (around 0..1, along 0..1)."""
    P = np.asarray(P, float)
    R, C, _ = P.shape
    Q = np.concatenate([P, P[:, :1]], 1) if wrap else P
    K = Q.shape[1]
    u, w = np.meshgrid(np.linspace(0, 1, K), np.linspace(0, 1, R))
    v = [Q.reshape(-1, 3)]; uv = [np.dstack([u, w]).reshape(-1, 2)]
    F = []
    for i in range(R - 1):
        for j in range(K - 1):
            a = i * K + j
            F += [(a, a + 1, a + K + 1), (a, a + K + 1, a + K)]
    n = R * K
    for cap, i in ((cap0, 0), (cap1, R - 1)):
        if cap is False or cap is None:
            continue
        c = P[i].mean(0) + (V(cap) if np.ndim(cap) else 0)
        v.append(c[None]); uv.append(np.array([[0.5, float(i > 0)]]))
        for j in range(C):
            a, b = i * K + j, i * K + j + 1
            F.append((n, b, a) if i == 0 else (n, a, b))
        n += 1
    v, F = np.vstack(v), np.array(F)
    i = min(R // 2, R - 2)
    t = v[F[i * (K - 1) * 2:(i + 1) * (K - 1) * 2]]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    c = (P[i].mean(0) + P[i + 1].mean(0)) / 2
    if (fn * (t.mean(1) - c)).sum() < 0:
        F = F[:, ::-1].copy()
    return Mesh(v, F, None, np.vstack(uv))


def turned(prof, n=8, c=(0, 0, 0), sy=1.0, cap0=False, cap1=False, ph=0.0):
    """Rings of (r, z) or (r, z, dy) stacked up z. u = 0.5 faces front."""
    a = (np.arange(n) / n - 0.5) * TAU + math.radians(ph)
    P = []
    for row in prof:
        r, z = row[0], row[1]
        dy = row[2] if len(row) > 2 else 0.0
        P.append(np.column_stack([r * np.sin(a), r * sy * np.cos(a) + dy, np.full(n, z)]))
    return loft(np.array(P) + V(c), cap0, cap1)


def limb_(pts, radii, n=5, cap0=False, cap1=False, side=None):
    P = np.asarray(pts, float)
    r = np.asarray(radii, float)
    if r.ndim == 0 or len(r) != len(P):
        r = ramp(r, len(P))
    if r.ndim == 1:
        r = np.column_stack([r, r])
    T = norm(np.gradient(P, axis=0))
    X = frame(T[0], side)[:, 0]
    a = np.arange(n) / n * TAU
    rings = []
    for i in range(len(P)):
        X = X - T[i] * (X @ T[i])
        X = norm(X) if np.linalg.norm(X) > 1e-6 else frame(T[i])[:, 0]
        Y = np.cross(T[i], X)
        rings.append(P[i] + np.outer(np.cos(a) * r[i, 0], X) + np.outer(np.sin(a) * r[i, 1], Y))
    e0 = -T[0] * r[0].mean() * 0.6 if cap0 is True else cap0
    e1 = T[-1] * r[-1].mean() * 0.6 if cap1 is True else cap1
    return loft(rings, e0, e1)


def blob_(c, r, n=6, k=3, M=None):
    t = np.linspace(-math.pi / 2, math.pi / 2, k + 1)[1:-1]
    a = (np.arange(n) / n - 0.5) * TAU
    P = np.array([[(math.cos(q) * math.sin(s), math.cos(q) * math.cos(s), math.sin(q)) for s in a] for q in t])
    return loft(P, (0, 0, -1 + P[0, 0, 2] * -1), (0, 0, 1 - P[-1, 0, 2])).xf(M, c, r)


class Skin:
    """Many small pieces on different bones, each painted in its own frame
    by fn(q, n, uv), merged into one part."""

    def __init__(self, gloss=0.12, metal=0.0, glow=0.0, texel=1.6, ao=0.6):
        self.fin = dict(gloss=gloss, metal=metal, glow=glow)
        self.texel, self.ao = texel, ao
        self.items = []

    def add(self, m, bone, fn, M=None, o=(0, 0, 0), s=1.0):
        M = np.eye(3) if M is None else np.asarray(M, float)
        w = m.xf(M, o, s)
        w.normals()
        i = len(self.items)
        w.uv = np.column_stack([i * 4.0 + 1 + np.clip(w.uv[:, 0], 0, 1), w.uv[:, 1]])
        if not callable(fn):
            fn = tone_(fn)
        self.items.append((w, bone, fn, M, V(o), s))
        return w

    def tris(self):
        return sum(len(it[0].f) for it in self.items)

    def paint(self, t):
        idx = np.clip(np.floor(t.u / 4.0).astype(int), 0, len(self.items) - 1)
        out = np.zeros((len(idx), 3))
        for i in np.unique(idx):
            _, _, fn, M, o, s = self.items[i]
            sel = idx == i
            q = ((t.p[sel] - o) @ M) / s
            n = t.n[sel] @ M
            uv = np.column_stack([t.u[sel] - i * 4.0 - 1, t.v[sel]])
            out[sel] = fn(q, n, uv)
        return out

    def emit(self, model):
        if not self.items:
            return
        W = {}
        N = sum(len(it[0].v) for it in self.items)
        o = 0
        for w, bone, *_ in self.items:
            k = len(w.v)
            spec = bone if isinstance(bone, dict) else {bone: 1.0}
            for b, val in spec.items():
                W.setdefault(b, np.zeros(N))[o:o + k] = val
            o += k
        model.add(join([it[0] for it in self.items]), lambda P: W, painted(self.paint, **self.fin), texel=self.texel, ao=self.ao)


def tone_(c, amt=0.12, f=9.0):
    """Flat colour with a little painterly variation, in figure units."""
    c = rgb(c)
    return lambda q, n, uv: c * (1 + amt * 2 * (noise(q, f, 3) - 0.5) + 0.12 * n[:, 2])[:, None]


def cloth_(c, amt=0.16):
    c = rgb(c)
    dark = c * np.array([0.6, 0.55, 0.65])

    def fn(q, n, uv):
        k = (noise(q * [1, 1, 0.35], 14, 5) - 0.5) * 2
        return over(c * (1 + 0.1 * n[:, 2])[:, None], dark, np.clip(0.25 - k * amt * 3, 0, 0.8))
    return fn


def basis_(d, ref):
    d = norm(d)
    x = V(ref) - d * (V(ref) @ d)
    if np.linalg.norm(x) < 1e-4:
        x = frame(d)[:, 0]
    x = norm(x)
    return np.stack([x, np.cross(d, x), d], 1)


OUTFITS = {
    # robe, trim, apron, skin, hair, hat colour, gloves, boots
    "novice": dict(robe="#b8481e", trim="#e8b040", apron="#d8c4a0", skin="#e8b088", hair="#6a3a1c", hat="#7a2a18", glove="#6a4024",
                   boot="#3e2618", legs="#4a3a34", head="cap", beard=None, goggles=True, lens="#e88a20"),
    "adept": dict(robe="#a8321c", trim="#f0c048", apron="#8a5a34", skin="#e0a47c", hair="#d8d4cc", hat="#5a2a6a", glove="#5a3420",
                  boot="#3a2418", legs="#3e3440", head="tall", beard="#e4e0d8", goggles=True, lens="#f0a020"),
    "master": dict(robe="#6a2a8a", trim="#f4c850", apron="#c8a878", skin="#e8b08c", hair="#f0ece4", hat="#4a1c6a", glove="#6a3c22",
                   boot="#34201a", legs="#3a2c44", head="wizard", beard="#f4f0e8", goggles=True, lens="#ff9020"),
    "hand": dict(robe="#3e6a8a", trim="#d8a040", apron="#a87848", skin="#d89a70", hair="#3a2416", hat="#c8402a", glove="#5a3820",
                 boot="#3a261a", legs="#4a4038", head="kerchief", beard=None, goggles=False, lens="#e88a20"),
    "hand2": dict(robe="#4e7a3a", trim="#d8a040", apron="#c8b490", skin="#a86c48", hair="#1e1612", hat="#b8402a", glove="#5a3820",
                  boot="#3a261a", legs="#40382e", head="bald", beard="#2a1c14", goggles=True, lens="#e88a20"),
    "doctor": dict(robe="#4a3a52", trim="#9ac83a", apron="#8a7450", skin="#c8b898", hair="#1a1a1a", hat="#3a3440", glove="#5a4030",
                   boot="#1c1a18", legs="#26282a", head="plague", beard=None, goggles=False, lens="#70d020"),
    "acolyte": dict(robe="#6a7a34", trim="#c0d860", apron="#8a7048", skin="#b8b090", hair="#1a1a1a", hat="#56662c", glove="#4a3a28",
                    boot="#1e1c18", legs="#2a2c24", head="hood", beard=None, goggles=False, lens="#70d020"),
    "stoker": dict(robe="#2e4e8a", trim="#e0a040", apron="#6a4630", skin="#d89a70", hair="#2a1a12", hat="#b07a30", glove="#3a2a20",
                   boot="#2a1e18", legs="#3a2e2a", head="helm", beard="#3a2214", goggles=True, lens="#ff7020"),
    "stoker2": dict(robe="#2a7a78", trim="#f0c060", apron="#5a4030", skin="#9a6444", hair="#1a1210", hat="#d8c8a0", glove="#3a2a20",
                    boot="#2a1e18", legs="#3a2e2a", head="kerchief", beard=None, goggles=True, lens="#ff7020"),
}

REST = dict(x=0.0, y=0.0, z=0.0, turn=0.0, lean=0.0, side=0.0, twist=0.0, nod=0.0, look=0.0, cock=0.0, sq=1.0,
            R=(0.28, 0.06, 0.25), L=(-0.28, 0.06, 0.25))


class Figure:
    """A chunky little worker. Its own frame has the feet at the origin,
    faces +y and stands 1.0 tall; `h` is that height in the model.
    Hand targets R and L are in that frame, carried by the torso."""

    SH = V(0.17, 0.0, 0.50)       # right shoulder
    WAIST = 0.26
    NECK = 0.56
    HC = V(0, 0.015, 0.75)        # head centre
    HR = 0.21
    ARM = 0.29

    def __init__(self, W, name, at, yaw=0.0, parent="root", h=0.48, outfit="novice", legs=False, elbows="", girth=1.0, lite=False, **over_):
        self.W, self.T, self.name = W, W.T, name
        self.o, self.h, self.yaw, self.parent = V(at), h, yaw, parent
        self.M = rotm(0, 0, yaw)
        self.O = dict(OUTFITS[outfit], **over_)
        self.g = girth
        self.lite = lite
        self.elbows = elbows
        self.props = []
        if "cloth" not in W.skins:
            W.skins["cloth"] = Skin(texel=1.5)
            W.skins["face"] = Skin(gloss=0.15, texel=2.6, ao=0.4)
            W.skins["shine"] = Skin(gloss=0.5, metal=0.3, texel=1.0)
            W.skins["lit"] = Skin(gloss=0.5, glow=0.8, texel=1.2, ao=0)
        W.crew.append(self)
        b = lambda k: f"{name}_{k}"
        self.base = self.body = b("body")
        if legs:
            self.base = b("legs")
            W.bone(self.base, self.w((0, 0, 0)), parent)
            W.bone(self.body, self.w((0, 0, self.WAIST)), self.base)
        else:
            W.bone(self.body, self.w((0, 0, 0.12)), parent)
        self.split = legs
        self.head = b("head")
        W.bone(self.head, self.w((0, 0, self.NECK)), self.body)
        self.arms = {}
        for s, k in (("R", 1), ("L", -1)):
            S = self.SH * [k * girth, 1, 1]
            d = norm(V(0.35 * k, 0.25, -1))
            H = S + d * self.ARM
            E = S + d * self.ARM * 0.5 + V(0.03 * k, -0.05, 0)
            up, lo = b("arm" + s), b("arm" + s)
            W.bone(up, self.w(S), self.body, self.w(H))
            if s in elbows:
                lo = b("fore" + s)
                W.bone(lo, self.w(E), up, self.w(H))
            else:
                E = S + d * self.ARM * 0.5 + V(0.015 * k, -0.025, 0)
            self.arms[s] = dict(S=S, E=E, H=H, up=up, lo=lo, k=k, two=s in elbows)
        self.build()

    # ---- frames
    def w(self, p):
        """Figure space to model space."""
        return self.o + self.M @ (V(p) * self.h)

    def f(self, p):
        """Model space to figure space."""
        return ((V(p) - self.o) @ self.M) / self.h

    def put(self, m, bone, fn, skin="cloth"):
        return self.W.skins[skin].add(m, bone, fn, self.M, self.o, self.h)

    def hand(self, s):
        return self.w(self.arms[s]["H"])

    def grip(self, s):
        return self.arms[s]["lo"]

    # ---- body
    def build(self):
        O, g = self.O, self.g
        n = 6 if self.lite else 8
        robe, trim, apron = rgb(O["robe"]), rgb(O["trim"]), rgb(O["apron"])
        long_ = O["head"] in ("wizard", "plague", "tall", "hood")
        hem = 0.07 if long_ else 0.16
        lg, bt = rgb(O["legs"]), rgb(O["boot"])
        bootp = lambda q, nn, uv: np.where((q[:, 2] > 0.11)[:, None], lg, bt) * (1 + 0.15 * nn[:, 2])[:, None]
        for k in (-1, 1):
            x = 0.09 * k * g
            if long_:
                m = limb_([(x, 0.02, 0.05), (x * 1.05, 0.15, 0.04)], [(0.06, 0.05), (0.05, 0.04)], 4, cap1=True, side=(1, 0, 0))
            else:
                m = limb_([(x, 0.0, self.WAIST if self.split else 0.2), (x, 0.0, 0.06), (x * 1.05, 0.11, 0.045)], [0.062, 0.064, 0.052], 4 if self.lite else 5, cap1=True, side=(1, 0, 0))
            self.put(m, self.base, bootp)
        cl = cloth_(robe)

        def coat(q, nn, uv):
            x, y, z = q[:, 0], q[:, 1], q[:, 2]
            c = cl(q, nn, uv) * (0.82 + 0.25 * sstep(hem, 0.55, z))[:, None]
            c = over(c, trim, 1 - sstep(0.035, 0.05, z - hem))
            fr = sstep(0.0, 0.05, y)
            aw = np.where(z < 0.34, 0.135 * g, 0.09 * g)
            ap = (1 - sstep(aw - 0.01, aw + 0.01, np.abs(x))) * fr * (z < 0.49) * (z > hem + 0.06)
            ac = apron * (0.85 + 0.2 * sstep(0.1, 0.5, z) + 0.1 * (noise(q, 12, 2) - 0.5))[:, None]
            ac = over(ac, apron * 0.6, (1 - sstep(0.0, 0.012, np.abs(np.maximum(np.abs(x) - 0.06, np.abs(z - 0.25) - 0.035)))) * 0.8)
            c = over(c, ac, ap)
            c = over(c, apron * 0.8, (1 - sstep(0.015, 0.025, np.abs(np.abs(x) - 0.085 * g))) * (z > 0.47) * 0.9)
            belt = 1 - sstep(0.025, 0.035, np.abs(z - 0.335))
            c = over(c, "#4a2c1a", belt)
            return over(c, "#e8b848", belt * fr * (np.abs(x) < 0.035))
        r0 = (0.21 if long_ else 0.185) * g
        if self.split:
            self.put(turned([(r0, hem), (0.16 * g, self.WAIST), (0.12 * g, self.WAIST + 0.1)], n, sy=0.85), self.base, coat)
            self.put(turned([(0.168 * g, self.WAIST - 0.03), (0.16 * g, 0.34), (0.172 * g, 0.45), (0.145 * g, 0.53), (0.07, 0.59)], n, sy=0.85), self.body, coat)
        else:
            pr = [(r0, hem), (0.158 * g, 0.33), (0.172 * g, 0.45), (0.145 * g, 0.53), (0.07, 0.59)]
            self.put(turned(pr if not self.lite else [pr[0], pr[1], (0.172 * g, 0.47), (0.08, 0.59)], n, sy=0.85), self.body, coat)
        if not self.lite:
            lens = self.W.brew.stops
            self.put(blob_((0.165 * g, 0.06, 0.28), (0.045, 0.045, 0.058), 5, 2), self.body, lambda q, nn, uv: ramp3(lens, 0.6 + 0.3 * nn[:, 2]), "lit")
        self.arms_()
        self.head_()

    def arms_(self):
        O = self.O
        cl, gl, tr = cloth_(O["robe"]), tone_(O["glove"]), rgb(O["trim"])
        for s, A in self.arms.items():
            S, E, H = A["S"], A["E"], A["H"]
            d1, d2 = norm(E - S), norm(H - E)
            cuff = H - d2 * 0.07

            def sl(q, nn, uv, H=H):
                dd = np.linalg.norm(q - H, axis=1)
                c = over(cl(q, nn, uv), tr, 1 - sstep(0.1, 0.115, dd))
                return over(c, gl(q, nn, uv), 1 - sstep(0.075, 0.085, dd))
            if A["two"]:
                self.put(limb_([S - d1 * 0.03, S + d1 * 0.03, E + d1 * 0.02], [0.05, 0.07, 0.056], 5), A["up"], sl)
                self.put(limb_([E - d2 * 0.03, cuff, H + d2 * 0.03], [0.058, 0.066, 0.06], 5, cap1=True), A["lo"], sl)
            else:
                if self.lite:
                    self.put(limb_([S - d1 * 0.02, cuff - d2 * 0.03, H + d2 * 0.03], [0.068, 0.062, 0.064], 5, cap1=True), A["up"], sl)
                else:
                    self.put(limb_([S - d1 * 0.04, S + d1 * 0.04, cuff - d2 * 0.02, H + d2 * 0.03], [0.045, 0.07, 0.064, 0.062], 5, cap1=True), A["up"], sl)

    def head_(self):
        O = self.O
        c, r = self.HC, self.HR
        kind = O["head"]
        skin, hair, hat, trim = rgb(O["skin"]), rgb(O["hair"]), rgb(O["hat"]), rgb(O["trim"])
        n = 7 if self.lite else 8
        hb = self.head
        if kind in ("plague", "hood"):
            self.masked(kind)
            return

        def face(q, nn, uv):
            p = (q - c) / r
            x, y, z = p[:, 0], p[:, 1], p[:, 2]
            ax = np.abs(x)
            col_ = skin * (0.92 + 0.12 * z)[:, None]
            fr = sstep(0.3, 0.5, y)
            col_ = over(col_, "#e0705a", np.exp(-(((ax - 0.58) / 0.18) ** 2 + ((z + 0.3) / 0.13) ** 2)) * fr * 0.55)
            e = np.hypot((ax - 0.36) / 0.15, (z + 0.06) / 0.22)
            col_ = over(col_, "#1e1410", (1 - sstep(0.85, 1.1, e)) * fr)
            col_ = over(col_, "#ffffff", (1 - sstep(0.06, 0.09, np.hypot(x - np.sign(x) * 0.36 - 0.05, z - 0.03))) * fr)
            brow = np.abs(z - 0.30 + (ax - 0.36) ** 2 * 2.0)
            col_ = over(col_, hair * 0.7, (1 - sstep(0.04, 0.07, brow)) * (np.abs(ax - 0.36) < 0.17) * fr * 0.9)
            if not O["beard"]:
                mo = np.abs(np.hypot(x, z + 0.25) - 0.25)
                col_ = over(col_, "#6a2a20", (1 - sstep(0.035, 0.065, mo)) * (z < -0.38) * fr)
            hl = np.where(y > 0.3, 0.6, lerp(-0.6, 0.6, sstep(-0.2, 0.5, y)))
            hw = sstep(hl - 0.05, hl + 0.05, z)
            if kind == "bald":
                hw = hw * (1 - sstep(0.15, 0.25, z))
            return over(col_, hair * (0.85 + 0.25 * noise(q * [1, 1, 0.4], 30, 1))[:, None], hw)
        prof = [(r * 0.6, -r * 0.82), (r * 0.95, -r * 0.45), (r, 0.05 * r), (r * 0.86, r * 0.55)]
        if kind == "bald":
            prof.append((r * 0.45, r * 0.9))
        self.put(turned(prof, n, c, sy=0.95, cap0=(0, 0, -r * 0.12), cap1=(0, 0, r * (0.1 if kind == "bald" else 0.3))), hb, face, "face")
        self.put(limb_([c + V(0, r * 0.88, -r * 0.2), c + V(0, r * 1.1, -r * 0.26)], [r * 0.15, r * 0.08], 4, cap1=True), hb, tone_(skin * [1.0, 0.88, 0.82]))
        if O["beard"]:
            bc = rgb(O["beard"])
            ln = 0.9 if kind in ("wizard", "tall") else 0.3
            pts = [c + V(0, r * 0.45, -r * 0.55), c + V(0, r * 0.68, -r * 0.85), c + V(0, r * 0.78, -r * (0.9 + ln * 0.55)), c + V(0, r * 0.76, -r * (0.95 + ln))]
            rr_ = [(r * 0.72, r * 0.4), (r * 0.55, r * 0.32), (r * 0.32, r * 0.24), (r * 0.06, r * 0.06)]
            if self.lite:
                pts, rr_ = [pts[0], pts[1], pts[3]], [rr_[0], rr_[1], rr_[3]]
            self.put(limb_(pts, rr_, 5 if self.lite else 6, side=(1, 0, 0)), hb,
                     lambda q, nn, uv: bc * (0.78 + 0.3 * noise(q * [1, 1, 0.25], 40, 4) + 0.1 * nn[:, 2])[:, None])
        hc = cloth_(hat, 0.1)
        # hats sit tipped back so that faces show from above
        tilt = rotm(-12)
        H_ = lambda m: m.xf(tilt, c)
        P_ = lambda *a: c + tilt @ (V(*a) * r)

        def hatp(q, nn, uv):
            z = ((q - c) @ tilt)[:, 2] / r
            return over(hc(q, nn, uv), trim, 1 - sstep(0.08, 0.12, np.abs(z - 0.72)))
        gz, gr = 0.78, 1.0
        if kind == "cap":
            pts = [V(0, 0, 0.42), V(0, -0.05, 0.8), V(0.1, -0.3, 1.2), V(0.35, -0.8, 1.3), V(0.5, -1.25, 1.05)]
            self.put(H_(limb_([q * r for q in pts], [r * v for v in (1.06, 1.02, 0.68, 0.34, 0.08)], n, side=(1, 0, 0))), hb, hatp)
        elif kind == "tall":
            self.put(H_(turned([(r * 1.0, r * 0.45), (r * 1.4, r * 0.5), (r * 1.0, r * 0.62), (r * 0.92, r * 1.45), (r * 1.05, r * 1.65)], n, cap1=(0, 0, 0.01))), hb, hatp)
            gz, gr = 0.95, 0.98
        elif kind == "wizard":
            self.put(H_(turned([(r * 0.9, r * 0.45), (r * 1.6, r * 0.47), (r * 1.02, r * 0.66)], n)), hb, hc)
            pts = [V(0, 0, 0.55), V(0, -0.05, 1.2), V(0, -0.3, 1.85), V(0.1, -0.8, 2.2), V(0.2, -1.25, 2.1)]
            self.put(H_(limb_([q * r for q in pts], [r * v for v in (1.06, 0.72, 0.42, 0.2, 0.04)], n, side=(1, 0, 0))), hb, hatp)
            gz, gr = 0.95, 0.86
        elif kind == "kerchief":
            self.put(H_(turned([(r * 1.06, r * 0.4), (r * 0.93, r * 0.7), (r * 0.5, r * 0.98)], n, cap1=(0, 0, r * 0.08))), hb,
                     lambda q, nn, uv: over(hc(q, nn, uv), "#f0e0c0", (np.sin(q[:, 0] * 60) * np.sin(q[:, 1] * 60 + q[:, 2] * 45) > 0.6) * 0.8))
            self.put(limb_([P_(0, -0.95, 0.5), P_(0.3, -1.4, 0.05)], [r * 0.2, r * 0.05], 4), hb, hc)
        elif kind == "helm":
            self.put(H_(turned([(r * 1.2, r * 0.42), (r * 1.06, r * 0.55), (r * 0.92, r * 0.92), (r * 0.45, r * 1.18)], n, cap1=(0, 0, r * 0.1))), hb,
                     lambda q, nn, uv: ramp3(IRON, 0.55 + 0.2 * nn[:, 2] + 0.3 * (np.abs(q[:, 0]) < 0.02)), "shine")
            gz = 0.82
        elif kind == "bald":
            gz, gr = 0.6, 0.8
            self.put(H_(turned([(r * 0.95, r * 0.48), (r * 0.82, r * 0.7)], n, sy=0.95)), hb, tone_("#4a2c1a"))
        if O["goggles"]:
            self.goggles([P_(0.4 * k * gr, 0.9 * gr, gz) for k in (-1, 1)], [tilt @ norm(V(0.45 * k, 1, 0.3)) for k in (-1, 1)], 0.052)

    def goggles(self, pts, ds, rr):
        lens = rgb(self.O["lens"])
        for p, d in zip(pts, ds):
            k_ = 5 if self.lite else 6
            self.put(limb_([p - d * 0.03, p + d * 0.03], [rr * 1.1, rr * 1.05], k_), self.head, lambda q, nn, uv: ramp3(BRASS, 0.5 + 0.3 * nn[:, 2]), "shine")
            self.put(flatpoly(ngon(k_, rr)).xf(frame(d), p + d * 0.026), self.head,
                     lambda q, nn, uv, p=p: over(lens * 0.75, "#fff4d0", 1 - sstep(0.008, 0.018, np.linalg.norm(q - p - d * 0.026 - V(0.015, 0, 0.015), axis=1))), "lit")

    def masked(self, kind):
        O = self.O
        c, r, hb = self.HC, self.HR, self.head
        hat, trim = rgb(O["hat"]), rgb(O["trim"])
        hc = cloth_(hat, 0.12)
        beak = rgb("#d8c8a0") if kind == "plague" else rgb("#9a8a68")
        prof = [(r * 1.2, -r * 1.0, -0.01), (r * 0.98, -r * 0.6), (r * 1.08, 0.0), (r * 0.95, r * 0.58, -0.01), (r * 0.5, r * 0.98, -0.03)]

        def hood(q, nn, uv):
            p = (q - c) / r
            e = np.hypot(p[:, 0] / 0.72, (p[:, 2] + 0.05) / 0.72)
            fr = sstep(0.2, 0.4, p[:, 1])
            col_ = over(hc(q, nn, uv), trim, (1 - sstep(0.08, 0.16, np.abs(e - 1.12))) * fr)
            return over(col_, beak * 0.8 if kind == "plague" else "#3a3024", (1 - sstep(0.95, 1.05, e)) * fr)
        self.put(turned(prof if not self.lite else [prof[0], prof[2], prof[3], prof[4]], 7 if self.lite else 8, c, cap1=(0, -0.03, r * 0.2)), hb, hood, "face")
        L = 1.0 if kind == "plague" else 0.6
        pts = [c + V(0, r * 0.75, -r * 0.15), c + V(0, r * (0.9 + 0.4 * L), -r * 0.22), c + V(0, r * (0.9 + 1.0 * L), -r * 0.45), c + V(0, r * (0.9 + 1.4 * L), -r * 0.9)]
        self.put(limb_(pts, [(r * 0.45, r * 0.42), (r * 0.32, r * 0.32), (r * 0.18, r * 0.2), (r * 0.04, r * 0.04)], 5 if self.lite else 6, side=(1, 0, 0)), hb,
                 lambda q, nn, uv: beak * (0.8 + 0.25 * nn[:, 2] - 0.25 * (np.abs(q[:, 0]) < 0.008))[:, None])
        self.goggles([c + V(0.44 * k * r, r * 0.98, r * 0.15) for k in (-1, 1)], [norm(V(0.45 * k, 1, 0.3)) for k in (-1, 1)], 0.064 if kind == "plague" else 0.058)
        if kind == "plague":
            tilt = rotm(-24)
            m = turned([(r * 0.8, r * 0.72), (r * 1.38, r * 0.78), (r * 0.95, r * 0.9), (r * 0.8, r * 1.6)], 9, cap1=(0, 0, 0.005)).xf(tilt, c + V(0, -0.02, 0))
            self.put(m, hb, lambda q, nn, uv: over(hc(q, nn, uv) * 1.15, "#8a6a3a", (np.abs(((q - c) @ tilt)[:, 2] / r - 1.06) < 0.1) * 1.0))

    # ---- posing
    def k(self, **kw):
        d = {c: _val(v) for c, v in REST.items()}
        d.update({c: _val(v) for c, v in kw.items()})
        return d

    def rotw(self, pitch=0.0, roll=0.0, yaw=0.0):
        return self.M @ rotm(pitch, roll, yaw) @ self.M.T

    def pose(self, p, k, grab=None):
        """Apply channels k. grab = {"R": (world point, weight)} pulls a hand
        onto something in the world."""
        M = self.M
        off = M @ (V(k["x"], k["y"], k["z"]) * self.h)
        if self.split:
            p.R[p.i(self.base)] = self.rotw(k["lean"] * 0.35, k["side"] * 0.35, k["turn"])
            p.T[p.i(self.base)] = off
            p.R[p.i(self.body)] = self.rotw(k["lean"] * 0.65, k["side"] * 0.65, k["twist"])
            p.S[p.i(self.base)] = k["sq"]
        else:
            i = p.i(self.body)
            p.R[i] = self.rotw(k["lean"], k["side"], k["turn"] + k["twist"])
            p.T[i] = off
            p.S[i] = k["sq"]
        p.R[p.i(self.head)] = self.rotw(k["nod"], k["cock"], k["look"])
        bi = p.i(self.body)
        G, H = p.world(bi)
        Gb = G[bi]
        sc = np.linalg.norm(Gb[:, 0])
        Rn = Gb / max(sc, 1e-9)
        bh = self.T.bones[bi].head
        for s, A in self.arms.items():
            tgt = H[bi] + Gb @ (self.w(k[s]) - bh)
            if grab and s in grab:
                g, w = grab[s]
                tgt = lerp(tgt, V(g), w)
            self.reach(p, s, tgt, H[bi] + Gb @ (self.w(A["S"]) - bh), Rn, sc)

    def reach(self, p, s, tgt, S, Rn, sc=1.0):
        A = self.arms[s]
        M = self.M
        ui = p.i(A["up"])
        S0, E0, H0 = self.w(A["S"]), self.w(A["E"]), self.w(A["H"])
        # elbows hang down and out
        pole = Rn @ (M @ norm(V(0.6 * A["k"], -0.5, -0.6)))
        d = V(tgt) - S
        dist = np.linalg.norm(d)
        dn = d / max(dist, 1e-9)
        if not A["two"]:
            L = np.linalg.norm(H0 - S0) * sc
            give = np.clip(dist - L, -0.25 * L, 0.3 * L)
            sh = dn * give
            p.T[ui] = (Rn.T @ sh) / sc
            R0 = basis_(H0 - S0, M @ norm(V(0.6 * A["k"], -0.5, -0.6)))
            R1 = basis_(dn, pole)
            p.R[ui] = Rn.T @ (R1 @ R0.T)
            return
        l1, l2 = np.linalg.norm(E0 - S0) * sc, np.linalg.norm(H0 - E0) * sc
        give = np.clip(dist - (l1 + l2) * 0.98, 0, 0.25 * (l1 + l2))
        sh = dn * give
        p.T[ui] = (Rn.T @ sh) / sc
        S = S + sh
        L = np.clip(dist - give, abs(l1 - l2) + 0.3 * l1, (l1 + l2) * 0.995)
        pl = pole - dn * (pole @ dn)
        pl = norm(pl) if np.linalg.norm(pl) > 1e-4 else frame(dn)[:, 0]
        x = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
        hh = math.sqrt(max(l1 * l1 - x * x, 0))
        E = S + dn * x + pl * hh
        Hn = S + dn * L
        r0 = norm(H0 - S0)
        rp = (E0 - S0) - r0 * ((E0 - S0) @ r0)
        n0 = norm(np.cross(r0, rp)); n1 = norm(np.cross(dn, pl))
        G1 = basis_(E - S, n1) @ basis_(E0 - S0, n0).T
        G2 = basis_(Hn - E, n1) @ basis_(H0 - E0, n0).T
        p.R[ui] = Rn.T @ G1
        p.R[p.i(A["lo"])] = G1.T @ G2

    def at(self, p, s="R", local=None):
        """World position of a hand (or of a figure space point on that arm)."""
        A = self.arms[s]
        return p.where(A["lo"], self.w(A["H"] if local is None else local))

    def entrances(self, i):
        """Arrive last when built and bolt first when sold, with any loose
        props in self.props."""
        bs = [self.base] + self.props
        a = 0.62 + 0.06 * (i % 4)

        def pop(p, t):
            u = lin(t, a, min(1.0, a + 0.2))
            for b in bs:
                j = p.i(b)
                p.S[j] *= max(TINY, back(u, 2.2)) if u < 1 else 1.0
                p.T[j] = p.T[j] + V(0, 0, 0.12 * math.sin(math.pi * u))

        def flee(p, t):
            u = lin(t, 0.0, 0.4)
            for b in bs:
                j = p.i(b)
                p.T[j] = p.T[j] + V(0, 0, 0.25 * math.sin(math.pi * min(1, u * 1.2)))
                p.S[j] *= max(TINY, 1 - seg(t, 0.2, 0.42))
        self.T.also("build", pop)
        self.T.also("upgrade", pop)
        self.T.also("sell", flee)


def carry(p, bone, pos, M=None, s=None):
    """Put a prop bone's head at a world point with a world rotation."""
    p.place(bone, pos, M)
    if s is not None:
        p.scale(bone, max(TINY, s))


def aimrot(d0, d1, ref0=(1, 0, 0), ref1=(1, 0, 0)):
    """Rotation taking direction d0 onto d1, keeping ref0 toward ref1."""
    return basis_(d1, ref1) @ basis_(d0, ref0).T


def arc_(a, b, u, lift=0.1):
    return lerp(V(a), V(b), u) + V(0, 0, lift * math.sin(math.pi * min(1, max(0, u))))


def perform(W, idle, fire):
    """idle(p, t) and fire(p, t) each pose the same bones outright."""
    W.idle(idle)
    W.react(fire)


def live(k, t, ph=0.0, amt=1.0):
    """Breathing and glancing added to a pose."""
    k = dict(k)
    k["lean"] = k["lean"] + 2.5 * amt * wave(t, ph, 2)
    k["nod"] = k["nod"] + 4 * amt * wave(t, ph + 0.2, 2)
    k["look"] = k["look"] + 14 * amt * wave(t, ph + 0.1, 1)
    k["z"] = k["z"] + 0.008 * amt * wave(t, ph, 2)
    return k


class Machine:
    """Something worked by hand, driven by one number."""

    def __init__(self, bone, fn, grips):
        self.bone, self.drive, self.grips = bone, fn, grips

    def set(self, p, v):
        self.drive(p, v)

    def grip(self, p, s):
        b, g = self.grips[s]
        return p.where(b, g)


def bellows(W, name, nozzle, d, L=0.3, w=0.2, h=0.16, parent="root", stand=0.08, handle=0.1, leather="#7a4a2a", spread=0.05):
    """Forge bellows. `d` points from the nozzle back to the handles.
    drive 0 shut .. 1 wide open."""
    nozzle, d = V(nozzle), norm(V(d[0], d[1], 0))
    X = np.cross(d, UP)
    M = np.stack([X, d, UP], 1)
    P = lambda x, y, z: nozzle + M @ V(x, y, z)
    e = 0.15 * w
    out = [(-e, 0.0), (e, 0.0), (w * 0.5, L * 0.55), (w * 0.46, L * 0.85), (w * 0.25, L), (-w * 0.25, L), (-w * 0.46, L * 0.85), (-w * 0.5, L * 0.55)]
    th = 0.022
    ang = math.degrees(math.atan2(h, L))
    hinge = P(0, 0, 0.02)
    fixed = W.bone(name + "0", hinge, parent) if parent == "root" else parent
    parent = fixed
    W.add("wood", prism(out, th, 0.0, back=True, z0=-th), fixed, M, nozzle, tone=-0.05)
    W.bone(name, hinge, parent)
    Rt = axis_angle(X, ang)          # opens the far end upward
    if (Rt @ d)[2] < 0:
        Rt = axis_angle(X, -ang); sg = -1
    else:
        sg = 1
    top = lambda x, y, z=0.0: hinge + Rt @ (M @ V(x, y, z))
    W.add("wood", prism(out, th, 0.008), name, Rt @ M, hinge, tone=0.08)
    # leather gusset, modelled open
    n = len(out)
    rows = []
    for f, bulge in ((0.0, 1.0), (0.5, 1.1), (1.0, 1.0)):
        row = []
        for x, y in out:
            cx, cy = x * bulge * 0.96, L * 0.6 + (y - L * 0.6) * (0.97 + (bulge - 1) * 0.5)
            row.append(lerp(P(cx, cy, 0.0), top(cx, cy, 0.0), f))
        rows.append(row)
    m = loft(rows)
    wt = np.repeat([0.0, 0.5, 1.0], n + 1)
    lc = rgb(leather)

    def lp(t):
        q = (t.p - nozzle) @ M
        u = q[:, 2] / np.maximum(q[:, 1] / L * h + 0.02, 0.01)
        return lc * (0.65 + 0.45 * np.abs(np.sin(u * math.pi * 3)))[:, None]
    W.put(m, lp, lambda Q: {name: wt, fixed: 1 - wt}, gloss=0.25, texel=0.8, ao=0.6, tag="bellows")
    # nozzle and handle
    W.add("trim", limb_([P(0, 0.03, 0.01), P(0, -0.1, 0.0)], [0.035 * w / 0.2, 0.018 * w / 0.2], 6), parent, round_=True)
    a, b = top(0, L * 0.9, th / 2), top(0, L + handle, th / 2)
    timber(W.b("wood", name), a, b, 0.03, 0.025, caps=(False, True), cheap=True)
    timber(W.b("wood", name), b - X * (spread + 0.03), b + X * (spread + 0.03), 0.028, 0.028, caps=(True, True), cheap=True, tone=0.1)
    if stand:
        for sx in (-1, 1):
            timber(W.b("wood", parent), P(sx * w * 0.3, L * 0.7, -th), P(sx * w * 0.38, L * 0.75, -th - stand), 0.03, cheap=True, tone=-0.1)
        timber(W.b("wood", parent), P(0, L * 0.2, -th), P(0, L * 0.2, -th - stand), 0.03, cheap=True, tone=-0.1)

    def drive(p, v):
        p.R[p.i(name)] = axis_angle(X, -sg * ang * (1 - v) * 0.85)
    # the worker faces the nozzle, so X lies on their left
    return Machine(name, drive, {"R": (name, b - X * spread), "L": (name, b + X * spread)})


def lever(W, name, base, d, L=0.25, swing=35.0, parent="root", kind="iron", knob_="trim", spread=0.0, rest=0.0, mount=True):
    """A lever hinged at base. drive -1 .. 1 tips its top along -d .. d."""
    base, d = V(base), norm(V(d[0], d[1], 0))
    X = norm(np.cross(UP, d))        # turning +angle about X tips the top toward d
    W.bone(name, base, parent)
    top = base + UP * L
    pole(W.b(kind, name), base, top, 0.014, 0.012, 5, (False, False))
    if spread:
        timber(W.b("wood", name), top - X * (spread + 0.03), top + X * (spread + 0.03), 0.03, 0.03, caps=(True, True), cheap=True, tone=0.1)
    else:
        W.add(knob_, ball_(0.03, 6, 3), name, o=top, round_=True)
    if mount:
        W.add("iron", cbox((0.035, 0.05, 0.025), 0.008, ("-z",), edges=False), parent, np.stack([X, d, UP], 1), base)
    drive = lambda p, v: p.set(name, axis_angle(X, swing * v + rest))
    return Machine(name, drive, {"R": (name, top + X * spread), "L": (name, top - X * spread), "C": (name, top)})


def pump(W, name, base, d, h=0.3, L=0.24, swing=24.0, parent="root", spread=0.05, kind="metal"):
    """A hand pump: an upright barrel with a rocking handle reaching along d
    toward the worker. drive -1 handle down .. 1 handle up."""
    base, d = V(base), norm(V(d[0], d[1], 0))
    W.add(kind, revolve([(0.062, 0), (0.042, 0.05), (0.042, h * 0.8), (0.056, h * 0.86), (0.045, h * 0.93)], 7, hard=50, cap1=True), parent, o=base, round_=True)
    piv = base + UP * h
    timber(W.b("iron", parent), base + UP * h * 0.9 - d * 0.03, piv - d * 0.03 + UP * 0.01, 0.025, cheap=True)
    W.bone(name, piv, parent)
    X = norm(np.cross(d, UP))        # +angle about X lifts the handle
    end = piv + d * L
    timber(W.b("iron", name), piv - d * 0.05, end, 0.026, 0.03, cheap=True, caps=(True, False))
    timber(W.b("wood", name), end - X * (spread + 0.03), end + X * (spread + 0.03), 0.03, 0.03, caps=(True, True), cheap=True, tone=0.1)
    rod = W.bone(name + "r", piv + d * 0.0, parent)
    W.add("trim", revolve([(0.014, -0.12), (0.014, 0.0)], 5), rod, o=piv + d * 0.0, round_=True)

    def drive(p, v):
        p.set(name, axis_angle(X, swing * v))
        p.T[p.i(rod)] = V(0, 0, 0.03 * v)
    return Machine(name, drive, {"R": (name, end - X * spread), "L": (name, end + X * spread)})


def worker(W, F, mach, idle, fire, k0=None, effort=1.0, hands="RL", extra=None):
    """A crew member working a machine with both hands. idle(t) and fire(t)
    give the machine's drive; the body follows it."""
    k0 = k0 or F.k(lean=10, nod=8)

    def run(p, v, t, busy):
        mach.set(p, v)
        k = dict(k0)
        k["lean"] = k["lean"] - 14 * effort * v
        k["nod"] = k["nod"] - 6 * effort * v
        k["z"] = k["z"] + 0.02 * effort * v
        grab = {s: (mach.grip(p, s), 1.0) for s in hands}
        if extra:
            k, grab = extra(p, k, grab, t, busy)
        F.pose(p, k, grab)
    perform(W, lambda p, t: run(p, idle(t), t, False), lambda p, t: run(p, fire(t), t, True))
    return run


def yaw_to(d):
    """Yaw in degrees that turns +y toward d."""
    return math.degrees(math.atan2(-d[0], d[1]))


def splash(W, name, c, r, parent="root", brew=None, n=7, h=1.0):
    """A crown of droplets thrown up from a liquid, hidden until used."""
    brew = brew or W.brew
    c = V(c)
    W.bone(name, c, parent)
    ms = [revolve([(r * 0.45, -0.01), (r * 0.7, r * 0.35 * h), (r * 0.95, r * 0.6 * h)], n * 2, hard=90,
                  rmod=lambda rr, z, a, j, i: rr * (1.15 if (j % 2 and i == 2) else 0.9 if i == 2 else 1.0))]
    m0 = ms[0]
    top = m0.v[:, 2] > r * 0.5 * h
    ang = np.arctan2(m0.v[:, 0], m0.v[:, 1])
    m0.v[top, 2] *= 0.7 + 0.6 * (np.cos(ang[top] * n) > 0)
    for i in range(n):
        a = i * 360 / n + 10
        ms.append(blob_(polar(a, r * (0.9 + 0.2 * (i % 3) / 2), r * h * (0.8 + 0.35 * ((i * 7) % 3) / 2)), r * (0.13 + 0.05 * (i % 2)), 4, 2))
    m = join(ms)
    m.uv = np.column_stack([np.clip(m.v[:, 2] / (r * 1.2 * h), 0, 1), np.zeros(len(m.v))])
    W.put(m.xf(None, c), lambda t: ramp3(brew.stops, 0.95 - 0.4 * t.u), name, lit=False, glow=0.95, gloss=0.3, texel=0.5, ao=0, tag="fx")
    W.idle(lambda q, t: q.scale(name, TINY))
    return name


def puff(W, name, c, r, parent="root", color=("#8a8480", "#c8c2bc", "#f0ece6"), glow=0.15, n=4):
    """A cluster of vapour balls, hidden until used."""
    c = V(c)
    W.bone(name, c, parent)
    ms = [blob_((0, 0, r * 0.5), r * 0.7, 6, 3)]
    for i in range(n - 1):
        a = i * 360 / (n - 1) + 20
        ms.append(blob_(polar(a, r * 0.55, r * (0.3 + 0.25 * (i % 2))), r * (0.5 - 0.05 * i), 5, 3))
    m = join(ms).xf(None, c)
    W.put(m, lambda t: ramp3(color, 0.5 + 0.4 * t.n[:, 2] + (noise(t.p, 30, 3) - 0.5) * 0.4), name, lit=False, glow=glow, gloss=0, texel=0.4, ao=0.3, tag="fx")
    W.idle(lambda q, t: q.scale(name, TINY))
    return name


def pop(t, a, b, rise=0.25):
    """Scale envelope: bursts in at a and dwindles away by b."""
    if t <= a or t >= b:
        return TINY
    u = (t - a) / (b - a)
    return max(TINY, snap(u, 0, rise) * (1 - fall(u, rise, 1.0, 1.6)))


def streak(W, name, a, b, r, parent, brew=None, n=5, bend=(0, 0, 0)):
    """A tapering trail of fire from a (thick) to b (thin), hidden until used."""
    brew = brew or W.brew
    a, b = V(a), V(b)
    W.bone(name, a, parent)
    pts = [lerp(a, b, u) + V(bend) * 4 * u * (1 - u) for u in np.linspace(0, 1, 6)]
    ms = [limb_(pts, [r * 0.8, r, r * 0.75, r * 0.5, r * 0.25, r * 0.03], n, cap0=True)]
    X = frame(b - a)[:, 0]; Y = frame(b - a)[:, 1]
    for i, u in enumerate((0.35, 0.6, 0.85)):
        o = (X * math.cos(i * 2.4) + Y * math.sin(i * 2.4)) * r * 1.5
        d = ball_(r * (0.45 - 0.1 * i), 4, 2).xf(None, lerp(a, b, u) + V(bend) * 4 * u * (1 - u) + o)
        d.uv = np.column_stack([np.zeros(len(d.v)), np.full(len(d.v), u)])
        ms.append(d)
    W.put(join(ms), lambda t: ramp3(brew.stops, 0.9 - 0.7 * t.v + (noise(t.p, 40, 1) - 0.5) * 0.3), name, lit=False, glow=1.0, gloss=0, texel=0.4, ao=0, tag="fx")
    W.idle(lambda q, t: q.scale(name, TINY))
    return name


def ladle(W, name, grip, tip, parent, over_=0.08, r=0.014, cup=0.045, kind="wood", bowl="metal"):
    """A long stirring ladle on a bone of its own at `grip`, its bowl at `tip`."""
    grip, tip = V(grip), V(tip)
    d = norm(tip - grip)
    W.bone(name, grip, parent, tip)
    pole(W.b(kind, name), grip - d * over_, tip - d * cup * 0.5, r, r * 0.9, 5, (True, False), tone=0.1)
    W.add(bowl, revolve([(0, -cup * 0.6), (cup * 0.7, -cup * 0.4), (cup, cup * 0.2), (cup * 0.8, cup * 0.2), (0, -cup * 0.2)], 7, hard=70), name, o=tip, round_=True)
    return name


def held(W, name, c, r, parent, key=""):
    """A flask that travels on its own bone; place it with carry()."""
    return shot_flask(W, name, c, r, parent, key, n=8)


# ---------------------------------------------------------------- guns
MORTAR = [(0.0, -0.42), (0.75, -0.3), (1.03, 0.0), (0.86, 0.7), (1.13, 0.9), (1.12, 1.0), (0.8, 1.0)]
BOMBARD = [(0.0, -0.3), (0.95, -0.15), (1.0, 0.2), (0.78, 0.5), (0.8, 0.75), (1.22, 1.0), (0.92, 1.0)]


class Gun:
    pass


def gun(W, name, piv, parent, r=0.1, L=0.26, elev=50.0, yaw=0.0, body="metal", band="trim", n=10, fr=None, prof=None, key="",
        bands=((0.15, 1.0), (0.6, 0.9)), ammo=True, blast=1.0, trunnion=True, brew=None, loose=False):
    """A lobbing barrel hinged at piv. loose puts its flask on the parent so
    that a hand can carry it."""
    G = Gun()
    brew = brew or W.brew
    piv = V(piv)
    e, y_ = math.radians(elev), math.radians(yaw)
    d = V(-math.sin(y_) * math.cos(e), math.cos(y_) * math.cos(e), math.sin(e))
    X = V(math.cos(y_), math.sin(y_), 0)
    F = frame(d, X)
    prof = prof or MORTAR
    W.bone(name, piv, parent)
    W.add(body, revolve([(a * r, b * L) for a, b in prof], n, hard=50), name, F, piv, round_=True)
    for u, k in bands:
        W.add(band, revolve([(r * k * 0.94, (u - 0.08) * L), (r * k * 1.12, u * L), (r * k * 0.92, (u + 0.08) * L)], n, hard=70), name, F, piv, round_=True)
    if trunnion:
        for s in (-1, 1):
            W.add(band, revolve([(r * 0.3, r * 0.8), (r * 0.3, r * 1.25), (0, r * 1.4)], 6, hard=50), name, frame(X * s), piv, round_=True)
    mouth = piv + d * L
    bore(W, name, F, mouth, r * prof[-1][0], L * 0.4, n, brew)
    G.bone, G.piv, G.d, G.X, G.F, G.mouth, G.r, G.L = name, piv, d, X, F, mouth, r, L
    G.fr = fr or r * 0.66
    G.seat = mouth + d * G.fr * 0.2
    G.ammo = G.blast = None
    if ammo:
        G.ammo = shot_flask(W, name + "f", G.seat, G.fr, parent if loose else name, key, M=F, n=7)
    if blast:
        G.blast = burst(W, name + "x", mouth, d, max(r * 1.15, 0.08) * blast, name, brew, n=5)
    W.T.fx("muzzle", mouth + d * 0.04, 1.0, name)
    return G


def kick(p, G, t, hit, back_=0.07, up=14.0, swell_=0.06, pre=0.0):
    """Trembling build up, a hard kick and a ringing settle."""
    w = seg(t, 0.0, hit * 0.8) * (1 - seg(t, hit, hit + 0.03))
    k = track(t, (0, 0), (hit * 0.8, 0.3), (hit, 0.3), (hit + 0.04, 1.0, "s"), (hit + 0.25, -0.18), (hit + 0.38, 0.06), (min(1, hit + 0.55), 0))
    a = track(t, (0, 0), (hit * 0.8, -pre), (hit, -pre), (hit + 0.05, up, "s"), (hit + 0.25, -up * 0.35), (hit + 0.38, up * 0.12), (min(1, hit + 0.55), 0))
    a += 1.5 * w * math.sin(t * 160)
    i = p.i(G.bone)
    p.T[i] = -G.d * back_ * k
    p.R[i] = axis_angle(G.X, a)
    p.S[i] = 1 + swell_ * w + 0.1 * bump(t, hit - 0.01, hit + 0.04, hit + 0.18)
    if G.blast:
        p.scale(G.blast, gout(t, hit, 0.2))
    return k


def stack(W, p, h=0.2, r=0.035, bone="root", kind="metal", vent=True, n=6):
    """A short upright vent pipe with a flared lip."""
    p = V(p)
    W.add(kind, revolve([(r * 1.4, -0.01), (r, 0.04), (r, h - 0.04), (r * 1.45, h)], n, hard=50), bone, o=p, round_=True)
    W.add("dark", flatpoly(ngon(n, r * 1.3), h - 0.012), bone, o=p)
    if vent:
        W.T.fx("vent", p + UP * (h + 0.02), 1.0, bone)
    return p + UP * h


def station(W, name, kind, at, toward, outfit="hand", h=0.46, parent="root", size=1.0, **kw):
    """A worker standing at `at`, facing `toward`, with the machine they
    work set before them. Returns (figure, machine)."""
    at = V(at)
    d = norm(V(toward[0], toward[1], 0))
    F = Figure(W, name, at, yaw_to(d), parent, h, outfit, lite=True, **kw)
    reach = 0.36 * h
    sp = 0.11 * h
    if kind == "bellows":
        L, hd, hb = 0.26 * size, 0.07 * size, 0.13 * size
        z = 0.30 * h
        noz = at + d * (reach + hd + L * 0.95) + UP * z
        M = bellows(W, name + "m", noz, -d, L, 0.2 * size, hb, parent, stand=z - 0.02, handle=hd, spread=sp)
        M.nozzle = noz
    elif kind == "pump":
        L = 0.2 * size
        M = pump(W, name + "m", at + d * (reach + L), -d, 0.5 * h, L, 26, parent, sp)
        M.nozzle = at + d * (reach + L)
    else:
        M = lever(W, name + "m", at + d * (reach + 0.02), -d, 0.5 * h, 24, parent, spread=sp)
        M.nozzle = at + d * reach
    return F, M


def toil(W, F, M, kind, hit, beats=2, ph=0.0, cheer=True, lag=0.0, hard=1.0):
    """Steady work between shots; a frantic burst before the shot, a flinch
    at the blast and a cheer after."""
    lo, hi = (0.15, 0.85) if kind == "bellows" else (-0.7, 0.7)
    mid, amp = (lo + hi) / 2, (hi - lo) / 2
    idle = lambda t: mid + amp * 0.8 * wave(t, ph, beats)
    v0 = idle(0.0)
    top, bot = (1.0, 0.0) if kind == "bellows" else (1.0, -1.0)
    a = lag
    if kind == "lever":
        ks = [(0, v0), (hit * 0.45 + a, bot), (hit * 0.75 + a, bot), (hit + a, top, "i"), (0.7, top), (0.95, v0)]
    else:
        ks = [(0, v0), (hit * 0.3 + a, top), (hit * 0.5 + a, bot, "i"), (hit * 0.72 + a, top), (hit * 0.95 + a, bot, "i"),
              (hit + 0.2, mid), (0.75, mid), (1.0, v0)]
    fire = lambda t: track(t, *ks)
    k0 = F.k(lean={"bellows": 26, "pump": 12}.get(kind, 6), nod=4)

    def extra(p, k, grab, t, busy):
        if not busy:
            k["look"] = 20 * math.sin(TAU * t) * (0.5 - 0.5 * math.cos(TAU * t))
            return k, grab
        k["lean"] += 10 * hard * bump(t, 0, hit * 0.6, hit + 0.1)
        k["z"] += 0.06 * hard * bump(t, hit * 0.55, hit * 0.75, hit * 0.95)
        if cheer:
            c = seg(t, hit + 0.08, hit + 0.2) * (1 - seg(t, 0.72, 0.88))
            hop = abs(math.sin((t - hit) * 22)) * c
            k["z"] += 0.1 * hop
            k["lean"] -= 22 * c
            k["nod"] -= 18 * c
            k["R"] = V(0.36, 0.08, 0.86 + 0.08 * math.sin(t * 40))
            k["L"] = V(-0.36, 0.08, 0.86 - 0.08 * math.sin(t * 40))
            grab = {s: (g, 1 - c) for s, (g, w) in grab.items()}
        return k, grab
    worker(W, F, M, idle, fire, k0, 1.8 if kind == "bellows" else 1.0, extra=extra)


def grow(p, b, s):
    """Scale a bone on top of whatever the idle gave it."""
    p.S[p.i(b)] *= s


def throb(W, b, amp=0.025, n=2, hit=0.32, big=0.1, shake=5.0, ph=None):
    """A vessel that breathes in idle, swells before the shot and shudders after."""
    ph = W.rng.random() if ph is None else ph
    W.idle(lambda q, t: q.scale(b, 1 + amp * wave(t, ph, n)))

    def react(q, t):
        grow(q, b, 1 + big * track(t, (0, 0), (hit * 0.9, 1), (hit + 0.05, -0.5, "s"), (hit + 0.2, 0.3), (hit + 0.4, 0)) + big * 0.4 * rattle(t, hit + 0.05, 0.85, 4, ph))
        if shake:
            q.rot(b, shake * 0.6 * rattle(t, hit, 0.85, 4, ph + 0.2), shake * rattle(t, hit, 0.85, 5, ph))
    W.react(react)


def vessel(W, c, r, fill=0.2, brew=None, n=16, lo=-30, hi=72, kl=3, kh=4, bone="root", sz=1.0, surf=0.3, haze=None, texel=1.4):
    """A great glass bulb: glowing brew below, and above it vapour lit from
    beneath behind shining glass."""
    brew = brew or W.brew
    c = V(c)
    a_f = math.degrees(math.asin(fill))
    ph = W.rng.random() * 6
    stops = brew.stops

    def loc(t):
        q = (t.p - c) / V(r, r, r * sz)
        return q, np.arctan2(q[:, 0], q[:, 1]), np.arcsin(np.clip(t.n[:, 2], -1, 1))

    def liq(t):
        q, az, el = loc(t)
        depth = fill - q[:, 2]
        heart = 0.5 + 0.5 * np.cos(az * 3 + ph)
        heat = 0.5 + 0.22 * heart * np.exp(-((depth - 0.35) / 0.35) ** 2) - 0.25 * sstep(0.3, 1.0, depth)
        col_ = brew_paint(brew, q + ph, heat, 3.2, 5, 0.8)
        d1, gap, cid = cells(q + ph, 7, 8)
        col_ = over(col_, stops[-1], (cid > 0.62) * (1 - sstep(0.15, 0.25, d1)) * 0.8)
        col_ = over(col_, stops[-1], (1 - sstep(0.02, 0.08, depth)))
        g = glints(az, el, 3, ph, 0.07, -0.3, 0.8)
        return over(col_, np.minimum(1, rgb(stops[-1]) * 1.2 + 0.15), g * 0.55)

    hz = haze or (rgb(stops[0]) * 0.45 + rgb("#2a2c34") * 0.6, rgb(stops[1]) * 0.9, rgb(stops[3]) * 1.15)

    def gls(t):
        q, az, el = loc(t)
        up = q[:, 2] - fill
        w = fbm(q * [1, 1, 0.7] + ph, 2.6, 3, 3) - 0.5
        heart = 0.5 + 0.5 * np.cos(az * 3 + ph)
        k = 0.95 - (up - surf) * 1.9 + w * 0.8 + 0.15 * (heart - 0.5)
        col_ = ramp3(hz, k)
        col_ = over(col_, ramp3(brew.glass, 0.5 + 0.5 * t.n[:, 2]), sstep(0.4, 0.8, up - surf + 0.3) * 0.6)
        # the surface of the brew seen through the glass
        edge = surf + 0.03 * np.sin(az * 6 + ph)
        s = 1 - sstep(edge - 0.02, edge + 0.01, up)
        sc = brew_paint(brew, q * [1, 1, 2.2] + ph, 0.72 + 0.2 * (1 - up / max(surf, 0.01)), 3.5, 9, 1.0) * 1.2
        d1, gap, cid = cells(q * [1, 1, 2] + ph, 6, 4)
        sc = over(sc, np.minimum(1, rgb(stops[-1]) * 1.25), (cid > 0.5) * (1 - sstep(0.04, 0.1, np.abs(d1 - 0.25))) * 0.8)
        col_ = over(col_, sc, s)
        g = glints(az, el, 3, ph, 0.12, 0.3, 1.15)
        return over(col_, "#fffaf0", g * 0.9)
    W.put(revolve(sphere_prof(r, lo, a_f, kl, 0, sz), n, c=c, hard=80), liq, bone, lit=False, glow=brew.glow, gloss=0.5, texel=texel, ao=0.2, tag="vessel")
    W.put(revolve(sphere_prof(r, a_f, hi, kh, 0, sz), n, c=c, hard=80), gls, bone, lit=False, glow=0.5, gloss=1.0, texel=texel, ao=0.2, tag="vessel")
    return c[2] + r * sz * math.sin(math.radians(hi)), r * math.cos(math.radians(hi))


# ---------------------------------------------------------------- plague garden
SHROOM = ("#0c2a14", "#16481a", "#24681e", "#3e8a24", "#6aa83a")


def shroom(W, p, h, r, lean=(0, 0, 0), bone="root", n=8, glow=True):
    """A glowing toadstool."""
    if "shroom" not in W.kinds:
        def cap(t, L):
            q = L.q / L.h[:, 0:1]
            d1, gap, cid = cells(q * 1.0 + L.r[:, None] * 7, 2.6, 3)
            c = ramp3(SHROOM, 0.75 - 0.6 * np.hypot(q[:, 0], q[:, 1]) + 0.15 * t.n[:, 2] + (L.r - 0.5) * 0.2)
            c = over(c, "#b8e070", (1 - sstep(0.22, 0.32, d1)) * (cid > 0.25) * 0.9)
            return np.where((t.n[:, 2] < -0.2)[:, None], ramp3(SHROOM, np.full(len(d1), 0.85)), c)
        W.kind("shroom", cap, glow=0.5, gloss=0.4, texel=1.0, ao=0.3, lit=False)
        W.kind("stem", lambda t, L: ramp3(("#4a5a30", "#8a9a60", "#c0d090"), 0.5 + 0.4 * L.up), glow=0.25, texel=0.5, lit=False)
    p, lean = V(p), V(lean)
    top = p + lean + UP * h
    W.add("stem", limb_([p - UP * 0.01, p + lean * 0.3 + UP * h * 0.5, top], [r * 0.32, r * 0.22, r * 0.2], 4), bone)
    M = between(UP, norm(UP * h + lean * 1.5))
    W.b("shroom", bone).add(revolve([(r * 0.2, -r * 0.05), (r, 0.0), (r * 0.8, r * 0.45), (r * 0.4, r * 0.72), (0, r * 0.78)] if n > 6 else
                                    [(r * 0.2, 0), (r, 0.0), (r * 0.7, r * 0.55), (0, r * 0.78)], n, hard=70), M, top, h=(r, r, r))


def skull(W, c, r, d, bone="root", jaw=None, pal=("#5a6448", "#b4bc98", "#e4e8c8"), eyes=None):
    """A craggy skull in relief, facing d. With `jaw` the mandible hangs on
    that bone."""
    from .undead import skullhead
    c, d = V(c), norm(d)
    X = norm(np.cross(d, UP)); Z = np.cross(X, d)
    M = np.stack([X, d, Z], 1)
    if jaw:
        W.bone(jaw, c + M @ (V(0, 0.14, -0.36) * r), bone)
    eyes = eyes or W.brew.stops
    n0 = len(W.T.parts)
    out = skullhead(W.T, c, r, bone, jaw, base=pal[1], dark=pal[0], light=pal[2], hole="#0c120c", glow=eyes[3], core=eyes[5], tris=260, angry=0.8, R=M, teeth=4)
    W.T.tally["skull"] = sum(len(p.mesh.f) for p in W.T.parts[n0:])
    out["X"] = X
    return out


def ivy(W, pts, w=0.05, bone="root", out=(0, 1, 0), n=7):
    """A ragged trail of ivy hanging along pts."""
    if "ivy" not in W.kinds:
        def f(t, L):
            off, d1, gap, cid = voro(t.p, 40, 7)
            return ramp3(MOSS, 0.45 + (cid - 0.5) * 0.5 + off[:, 2] * 0.5 + 0.15 * t.n[:, 2] - 0.35 * (1 - sstep(0, 0.1, gap)))
        W.kind("ivy", f, texel=0.9, ao=0.6)
    P = spline(pts, n)
    o = norm(out)
    G = Faces()
    rows = []
    for i, q in enumerate(P):
        T_ = norm(P[min(i + 1, n - 1)] - P[max(i - 1, 0)])
        S_ = norm(np.cross(T_, o))
        u = i / (n - 1)
        ww = w * (1 - 0.8 * u) * (1.25 if i % 2 else 0.8)
        rows.append((q - S_ * ww, q + o * w * 0.45 * (1 - u * 0.6), q + S_ * ww * (0.8 if i % 2 else 1.2)))
    for a, b in zip(rows, rows[1:]):
        for k in (0, 1):
            Q = [a[k], a[k + 1], b[k + 1], b[k]]
            if np.cross(Q[1] - Q[0], Q[2] - Q[0]) @ o < 0:
                Q = Q[::-1]
            G.poly(Q)
    W.add("ivy", G.mesh(), bone)


# ---------------------------------------------------------------- the bronze dragon
GILT = ("#26100a", "#4c260e", "#74421a", "#9a6226", "#bc8438", "#dcae62")
GREEK = Brew(("#6a0c02", "#a01c02", "#c83802", "#d85804", "#e07a0c", "#e8a028"), ("#3c4048", "#6c7078", "#aab0b8"), "#ffa030")


def scutes(a, b, seed=0.0, point=0.5):
    """Shade of overlapping cast plates, in plate units."""
    from .drakes import scale_k
    return scale_k(a, b, seed=seed, point=point, jit=0.12)


def dragon(W, parent, at, L=0.6, pitch=8.0, gape=14.0, pal=GILT):
    """A cast bronze dragon head with a hinged jaw. `at` is the neck joint
    and must lie on x = 0. Returns the Head."""
    from . import drakes as D
    T = W.T
    brew = W.brew
    #          y      w     lip    top   shelf  tuck  flare flat
    skull_ = [(-0.24, 0.20, -0.14, 0.20, 0.00, 0.00, 0.00, 0.4),
              (-0.10, 0.32, -0.17, 0.36, 0.00, 0.00, 0.04, 0.6),
              (0.08, 0.37, -0.17, 0.42, 0.03, 0.01, 0.07, 0.7),
              (0.26, 0.36, -0.16, 0.42, 0.07, 0.05, 0.06, 0.7),
              (0.40, 0.32, -0.15, 0.38, 0.08, 0.08, 0.03, 0.6),
              (0.53, 0.28, -0.14, 0.30, 0.03, 0.03, 0.00, 0.8),
              (0.68, 0.235, -0.14, 0.24, 0.00, 0.00, 0.00, 0.7),
              (0.84, 0.245, -0.16, 0.26, 0.03, 0.00, 0.01, 0.8),
              (0.95, 0.20, -0.18, 0.19, 0.01, 0.00, 0.00, 0.6),
              (1.02, 0.10, -0.18, 0.03, 0.00, 0.00, 0.00, 0.3)]
    jaw_ = [(0.00, 0.18, -0.26, -0.13), (0.14, 0.31, -0.37, -0.15), (0.34, 0.29, -0.37, -0.14), (0.56, 0.225, -0.32, -0.13),
            (0.76, 0.195, -0.31, -0.14), (0.89, 0.15, -0.30, -0.16), (0.96, 0.07, -0.26, -0.18)]
    H = D.Head(T, parent, at, L, pitch=pitch, skull=skull_, jaw=jaw_, hinge=(0.10, -0.15), gape=gape, girth=(1.1, 1.0, 1.0))
    fin_ = dict(gloss=0.55, metal=0.45)
    n0 = len(T.parts)

    def headcol(t):
        q = H.loc(t.p)
        ax = np.abs(q[:, 0])
        k = scutes(q[:, 1] / 0.16, np.arctan2(ax, q[:, 2] + 0.12) * 0.36 / 0.16, 5.0)
        # a ridge of broad plates down the crown and snout
        kp, _ = D.plates(q[:, 1] / 0.16, q[:, 0] / 0.16, 0.4)
        ridge = (1 - sstep(0.11, 0.14, ax)) * (q[:, 2] > 0.05)
        k = lerp(k, kp * 1.1, ridge)
        v = 0.5 + (k - 0.5) * 0.8 + 0.1 * t.n[:, 2] + (fbm(t.p, 14, 2, 3) - 0.5) * 0.3 - 0.12 * sstep(0.1, -0.1, q[:, 2])
        de = np.linalg.norm((D.mx(q) - H.eye_c) / V(0.25, 0.2, 0.16), axis=1)
        c = ramp3(pal, v - 0.4 * sstep(1.3, 0.7, de))
        lipz = np.interp(q[:, 1], H._sd[:, 0], H._sd[:, 2])
        c = over(c, "#d0601c", sstep(0.1, 0.0, q[:, 2] - lipz) * 0.55 * (q[:, 1] > 0.15))
        d = np.linalg.norm((D.mx(q) - H.nos) / V(0.06, 0.07, 0.05), axis=1)
        return over(c, "#1a0804", sstep(1.1, 0.75, d))

    def jawcol(t):
        q = H.jloc(t.p)
        top = np.interp(q[:, 1], H._jd[:, 0], H._jd[:, 3])
        k, _ = D.plates(q[:, 1] / 0.13, q[:, 0] / 0.3)
        c = ramp3(pal, 0.55 + (k - 0.5) * 0.45 - 0.2 * sstep(0.0, 0.22, top - q[:, 2]))
        return over(c, "#d0601c", sstep(0.07, 0.0, top - q[:, 2]) * 0.5)
    mouth = painted(lambda t: ramp3(brew.stops, 0.8 - 0.65 * sstep(0.2, 1.0, H.loc(t.p)[:, 1]) + (noise(t.p, 40, 1) - 0.5) * 0.3), glow=0.8, gloss=0)
    H.build(painted(headcol, **fin_), painted(jawcol, **fin_), mouth, sub=1, eye_at=0.43, eye_r=(0.16, 0.125), sink=-0.12,
            look=(0.62, 0.68, 0.4), texel=1.8, palate=0.08, turn=0.6, low=True)
    H.nos = H.on(0.90, 0.66)
    plate = painted(lambda t: ramp3(pal, 0.3 + 0.55 * t.v + 0.1 * t.n[:, 2] + (noise(t.p, 30, 2) - 0.5) * 0.2), **fin_)
    H.brows(plate, 1.35, scowl=1.0, n=4, rows=5, lift=0.45, back=0.18, jut=0.25)
    H.eyes(lambda x, y: ramp3(("#a02800", "#dc6a08", "#f0b030"), 1.15 - np.hypot(x * 0.9, y * 0.8)), glow=1.0, tilt=14, lid=0.15, n=8, point=0.2, depth=0.5,
           slit=(0.18, 0.95, "#3a0a00"), socket="#1a0a04", rim=1.35)
    fang = painted(lambda t: ramp3(("#8a6a3a", "#d8c090", "#f4ead0"), 0.3 + 0.7 * t.v), gloss=0.4)
    H.teeth(fang, [(0.52, 0.10, 0.045), (0.68, 0.11, 0.048), (0.85, 0.18, 0.06)],
            [(0.60, 0.09, 0.04), (0.77, 0.11, 0.045)], n=3, inset=0.84, front=[(0.08, 0.09, 0.04)])
    H.maw(mouth, painted(lambda t: ramp3(brew.stops, np.full(len(t.x), 0.5)), glow=0.8, gloss=0),
          painted(lambda t: ramp3(brew.stops, np.full(len(t.x), 0.95)), glow=1.0, gloss=0), n=4, web=0.3, tongue=0.7)
    hornm = painted(lambda t: ramp3(pal, 0.25 + 0.65 * t.v - 0.22 * ((t.v * 6) % 1 < 0.22) * (t.v < 0.75)), **fin_)
    H.put(D.horn([(0.18, 0.16, 0.32), (0.28, 0.02, 0.50), (0.36, -0.22, 0.58), (0.40, -0.46, 0.60), (0.40, -0.64, 0.72)], 0.14, 6, 6, power=0.8), hornm, sym=True, texel=1.2)
    H.put(D.horn([(0.31, 0.10, 0.14), (0.48, -0.06, 0.20), (0.58, -0.28, 0.28), (0.60, -0.48, 0.40)], 0.095, 5, 5), hornm, sym=True)
    fr = []
    for y, fz, ln, w, dz in ((0.22, 0.25, 0.30, 0.1, -0.05), (0.16, 0.10, 0.26, 0.09, -0.4), (0.0, 0.6, 0.34, 0.11, 0.4), (-0.04, 0.25, 0.32, 0.1, -0.1)):
        b0 = H.on(y, fz, -0.04)
        fr.append(D.blade(b0, b0 + norm(V(0.65, -1, dz)) * ln, w, w * 0.45, (0.2, -0.3, -1), 4, 3, 0.12))
    H.put(join(fr), plate, sym=True)
    crest = []
    for y, h, w in ((0.60, 0.12, 0.08), (0.42, 0.17, 0.10), (0.22, 0.22, 0.12), (0.02, 0.25, 0.13)):
        b0 = H.top(y, 0, -0.03)
        crest.append(D.blade(b0, b0 + V(0, -h * 1.1, h), w, w * 0.42, (0, -1, -0.4), 4, 3, 0.15))
    H.put(join(crest), plate)
    nb = H.top(0.84, 0, -0.03)
    H.put(D.thorn(nb, nb + V(0, -0.06, 0.15), 0.06, (0, 0.04, 0), 4, 3), hornm)
    H.jput(join([D.thorn((0, 0.84, -0.28), (0, 0.78, -0.47), 0.065, (0, 0.04, 0), 4, 3), D.thorn((0, 0.66, -0.29), (0, 0.58, -0.43), 0.055, n=4, rows=3)]), plate)
    T.tally["dragon"] = sum(len(p.mesh.f) for p in T.parts[n0:])
    return H


class Neck:
    """An armoured neck in the yz plane, posed by the absolute lean of each
    segment (degrees from upright, forward positive)."""

    def __init__(self, W, parent, base, lens, leans, radii, pal=GILT, n=10, per=2, spines=True):
        from . import drakes as D
        self.W, self.base, self.lens, self.leans = W, V(base), list(lens), list(leans)
        J = [self.base]
        for l, a in zip(lens, leans):
            J.append(J[-1] + self.dir(a) * l)
        self.J = J
        self.bones = W.T.chain("neck", parent, J)
        nb = len(lens)
        # run on into the skull so that no gap opens
        end = J[-1] + V(0, 1.0, 0.3) * radii[-1] * 0.8
        start = J[0] - V(0, 0, 0.16)
        C = spline([start] + J + [end], (nb + 2) * per + 1)
        s = np.linspace(-1, nb + 1, len(C))
        R = np.interp(s, np.arange(-1, nb + 2), [radii[0]] + list(radii) + [radii[-1] * 0.7])
        # each ring of armour laps over the one below
        R = R * np.where(np.arange(len(C)) % 2 == 0, 1.05, 0.97)
        m = D.sweep(C, np.column_stack([R, R]), n, side=(1, 0, 0))
        Tn, X, Y = D.frames_along(C, (1, 0, 0))
        self.front = Y[len(C) // 2]
        fs = 1.0 if self.front[1] > 0 else -1.0
        tot = np.linalg.norm(np.diff(C, axis=0), axis=1).sum()
        girth = TAU * float(np.mean(R))

        def paint(t):
            a = t.v * tot
            ang = t.u * TAU
            fr = np.sin(ang) * fs
            belly = sstep(0.45, 0.6, fr)
            seg_ = tot / ((nb + 2) * per / 2)
            kp, _ = D.plates(a / seg_, np.cos(ang) * 0.3, 0.3)
            k = scutes(a / 0.07, t.u * girth / 0.08, 2.0)
            v = lerp(0.42 + (kp - 0.5) * 0.5 + (k - 0.5) * 0.3, 0.55 + (kp - 0.5) * 0.5, belly) + 0.08 * t.n[:, 2]
            c = ramp3(pal, v)
            return over(c, "#e0701c", (0.3 + 0.7 * belly) * (1 - sstep(0.05, 0.25, kp)) * 0.85)
        sv = np.repeat(s, n + 1)
        Wt = {}
        for i, b in enumerate(self.bones):
            Wt[b] = np.clip(1 - np.abs(np.clip(sv, 0.5, nb - 0.5) - (i + 0.5)), 0, 1)
        hw = sstep(nb - 0.3, nb + 0.6, sv)
        Wt[self.bones[-1]] = Wt[self.bones[-1]] * (1 - hw)
        Wt["head"] = hw
        W.put(m, paint, Wt, gloss=0.55, metal=0.45, texel=1.1, ao=0.7, tag="neck")
        if spines:
            for i, b in enumerate(self.bones):
                j = int((i + 1.5) * per)
                bk = -Y[j] * fs
                o = C[j] + bk * R[j] * 0.8
                h = 0.15 - 0.02 * i
                W.add("trim", D.blade(o, o + bk * h - Tn[j] * h * 0.6, 0.065, 0.026, -Tn[j], 4, 3, 0.1), b, round_=True)

    @staticmethod
    def dir(a):
        a = math.radians(a)
        return V(0, math.sin(a), math.cos(a))

    def pose(self, p, leans, head=0.0, yaw=0.0, roll=0.0, lift=0.0, fwd=0.0):
        """leans per segment; head is the absolute pitch of the skull
        relative to rest; yaw is shared out along the neck."""
        prev = 0.0
        nb = len(self.bones)
        for i, b in enumerate(self.bones):
            d = leans[i] - self.leans[i]
            p.R[p.i(b)] = rotm(d - prev, 0, yaw * 0.5 / nb)
            prev = d
        p.T[p.i(self.bones[0])] = V(0, fwd, lift)
        p.R[p.i("head")] = rotm(head - prev, roll, yaw * 0.5)

    def at(self, p, u):
        """World point and rotation a share u along the posed neck."""
        nb = len(self.bones)
        x = min(max(u, 0), 0.999) * nb
        i = int(x)
        return p.where(self.bones[i], lerp(self.J[i], self.J[i + 1], x - i)), p.grot(self.bones[i]), i


def firepot(W, name, c, r, parent, M=None, n=7):
    """A clay pot of Greek fire with a glowing belly, centred on c."""
    M = np.eye(3) if M is None else M
    W.bone(name, c, parent)
    s = r / 0.45
    pr = [(0, -0.45), (0.36, -0.36), (0.45, -0.05), (0.22, 0.30), (0.27, 0.43), (0, 0.40)]
    c = V(c)

    def fn(t):
        z = ((t.p - c) @ M)[:, 2] / s
        cl = ramp3(CLAY, 0.5 + 0.25 * t.n[:, 2] + (noise(t.p, 60, 2) - 0.5) * 0.4)
        hot = np.maximum(1 - sstep(0.08, 0.13, np.abs(z + 0.02)), sstep(0.36, 0.4, z))
        return over(cl * 0.8, ramp3(W.brew.stops, 0.75 + 0.3 * (noise(t.p, 50, 4) - 0.5)), hot)
    W.put(revolve([(a * s, b * s) for a, b in pr], n, hard=60).xf(M, c), fn, name, lit=False, glow=0.55, gloss=0.2, texel=0.8, ao=0.2, tag="firepot")
    return name


def jet(W, name, p, d, r, L, parent, brew=None, n=8):
    """A long gout of dragon fire, hidden until the shot."""
    brew = brew or W.brew
    p, d = V(p), norm(d)
    W.bone(name, p, parent)
    F = frame(d)
    a = np.arange(n) / n * TAU
    sp = np.where(np.arange(n) % 2 == 0, 1.0, 0.7)
    rows = []
    for i, (u, k) in enumerate(((0.0, 0.4), (0.25, 0.7), (0.55, 1.0), (0.8, 0.95))):
        tw = a + i * 0.3
        rr = r * k * (1 + (sp - 0.85) * i * 0.6)
        rows.append(np.column_stack([np.cos(tw) * rr, np.sin(tw) * rr, np.full(n, u * L) + (sp - 0.85) * L * 0.08 * i]))
    ms = [loft(rows, False, (0, 0, r * 1.2))]
    for i in range(5):
        ang = i * TAU / 5 + 0.3
        o = V(math.cos(ang), math.sin(ang), 0)
        u0 = 0.35 + 0.12 * (i % 3)
        b0 = o * r * 0.5 + V(0, 0, u0 * L)
        ln = L * (0.5 - 0.05 * (i % 2))
        tg = limb_([b0, b0 + o * r * 0.55 + V(0, 0, ln * 0.45), b0 + o * r * 0.7 + V(0, 0, ln)], [r * 0.42, r * 0.3, r * 0.03], 4)
        tg.uv = np.column_stack([tg.uv[:, 0], np.clip(tg.v[:, 2] / (L * 1.1), 0, 1)])
        ms.append(tg)
    W.put(join(ms).xf(F, p), lambda t: ramp3(brew.stops, 1.1 - 0.85 * t.v + (fbm(t.p, 16, 2, 5) - 0.5) * 0.8), name, lit=False, glow=1.0, gloss=0, texel=0.5, ao=0, tag="fx")
    W.idle(lambda q, t: q.scale(name, TINY))
    return name


def vault(W, o, a, w=0.28, h=0.30, th=0.07, L=0.36, depth=0.16, n=8, hoops=(0.3, 0.65), pal=None, bone="root"):
    """A barrel vaulted furnace mouth. o is the foot of the opening's
    centre on its front face; the vault runs back L from there."""
    pal = pal or W.pal
    brew = W.brew
    o = V(o)
    M = wall_frame(a)
    inner = arch_pts(w, h, n)
    outer = arch_pts(w + 2 * th, h + th, n)
    P = lambda q, y: V(q[0], y, q[1])
    G = Faces()
    acc = 0.0
    for i in range(1, len(inner)):
        j = (i + 1) % len(inner)
        e = outer[j] - outer[i]
        ln = np.linalg.norm(e)
        N = V(e[1], 0, -e[0]) / ln
        Q = [P(outer[i], 0), P(outer[i], -L), P(outer[j], -L), P(outer[j], 0)]
        U = [(acc, 0), (acc, L), (acc + ln, L), (acc + ln, 0)]
        if np.cross(Q[1] - Q[0], Q[2] - Q[0]) @ N < 0:
            Q, U = Q[::-1], U[::-1]
        G.poly(Q, N, U)
        acc += ln
        Q = [P(inner[i], 0), P(outer[i], 0), P(outer[j], 0), P(inner[j], 0)]
        if np.cross(Q[1] - Q[0], Q[2] - Q[0])[1] < 0:
            Q = Q[::-1]
        G.poly(Q, (0, 1, 0), [(q[0], q[2]) for q in Q])
    C = Courses(6.0, 0.08, 0.13, seed=W.seed + 3, z0=-0.01, rows=20)
    W.put(G.mesh().xf(M, o), lambda t: masonry(C, t.v + 1.0, t.u, t.p, pal, gap=0.006, bev=0.015, f=1.3), bone, texel=1.0, ao=0.75, tag="vault")

    def tunp(t):
        q = (t.p - o) @ M
        k = sstep(0, -depth, q[:, 1])
        return ramp3(brew.stops, 0.1 + 0.5 * k - 0.15 * q[:, 2] / h + (noise(t.p, 40, 1) - 0.5) * 0.3)
    W.put(arch_tunnel(w, h, -depth, 0.004, None, n).xf(M, o), tunp, bone, lit=False, glow=0.55, texel=0.6, ao=0, tag="vault")
    W.put(front(arch_pts(w + 0.01, h + 0.005, n), -depth + 0.002).xf(M, o), W.fire_paint(o, M, w, h, brew), bone, lit=False, glow=0.95, gloss=0, texel=1.4, ao=0, tag="vault")
    W.add("ember", quad((-w / 2, -depth, 0.004), (w / 2, -depth, 0.004), (w / 2, 0, 0.004), (-w / 2, 0, 0.004), (0, 0, 1)), bone, M, o)
    # iron hoops and a heavy lip
    for u, bw, d, kind in [(0.0, 0.06, 0.022, "trim")] + [(u, 0.045, 0.016, "iron") for u in hoops]:
        y = -u * L - bw / 2 + (0.015 if u == 0 else 0)
        big = arch_pts(w + 2 * (th + d), h + th + d, n)
        mid = arch_pts(w + 2 * (th - 0.005), h + th - 0.005, n)
        if u == 0:
            mid = arch_pts(w - 0.01, h - 0.005, n)
        ring = lambda pts, yy: np.array([P(q, yy) for q in list(pts[1:]) + [pts[0]]])
        rows = [ring(mid, y - bw / 2), ring(big, y - bw / 2 + 0.01), ring(big, y + bw / 2 - 0.01), ring(mid, y + bw / 2)] if u == 0 else \
               [ring(mid, y - bw / 2), ring(big, y), ring(mid, y + bw / 2)]
        W.add(kind, loft(rows, wrap=False), bone, M, o, round_=True)
    return M
