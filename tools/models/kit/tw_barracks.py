"""Building kit for the barracks: walls, plinths, thatch and tile roofs,
hinged doors, weapons, shields, cloth, the little crews that man each hall
and the motion that musters soldiers.

Everything here builds on kit.scenery. Local frames follow `facing`: x runs
to the viewer's right, y up and z out of the wall.
"""
import math
import numpy as np
from .geo import V, Mesh, norm, lerp, sstep, rotm, axis_angle, frame, spline, join, triangulate
from .paint import rgb, noise, fbm, Texel, Mat
from .model import seg, lin, snap, fall, bump, wave, bounce, ease
from .tower import Tower, back as overshoot, TINY
from .scenery import (TAU, UP, ramp3, hsh, n2, col, over, painted, Faces, facing, polar, outward, area2, inset, prism, rect,
                      cbox, revolve, sweep, ngon, panel, flatpoly, Batch, stone_painter, Courses, masonry, box_s, round_s,
                      woodgrain, wood_painter, planks, gold_painter, iron_painter, stud, knob, timber, pole, arch_pts,
                      arch_geom, arch_wall, banner, strokes, sd_seg, sd_poly, jitter, grime, shade_under, surface,
                      flagstones, wallbox, limbmesh)

DUR, HIT = 1.0, 0.3

# ---------------------------------------------------------------- palette
OAK = ("#3a2010", "#68401e", "#8e5c30", "#b07c46", "#cc9c64")
STONE = dict(base="#b49c84", warm="#c4a888", cool="#a29488", dark="#5a4844", light="#f0dcc0", mortar="#5e4c46")
SLATE = dict(base="#8c8484", warm="#9a8e86", cool="#7e808c", dark="#3e3a44", light="#d0c4b4", mortar="#403a42")
ROOF = ("#0c1c58", "#18388e", "#2656c0", "#4278dc", "#76a6f0")
STRAW = ("#3e2610", "#6e4a24", "#9c723c", "#bc9252", "#d8b474")
STEEL = ("#3c404c", "#626876", "#8c929e", "#b6bac2", "#e6e8ec")
DARK = "#1a1210"


# ---------------------------------------------------------------- painters
def steel_painter(tone=0.0, pal=STEEL):
    def paint(t, L=None):
        v = 0.5 + tone + 0.28 * t.n[:, 2] + (fbm(t.p, 22, 2, 6) - 0.5) * 0.4
        if L is not None:
            v = v + 0.14 * L.up + L.k[:, 0]
        return ramp3(pal, v)
    return paint


def blade_painter(pal=STEEL, tone=0.0):
    """Blades built along local y: bright edges, a darker fuller."""
    def paint(t, L):
        w = np.maximum(L.k[:, 1], 1e-3)
        e = np.abs(L.q[:, 0]) / w
        side = np.sign(L.q[:, 0])
        u = np.clip(L.q[:, 1] / np.maximum(L.k[:, 2], 1e-3), 0, 1)
        v = 0.55 + tone + 0.16 * side + 0.15 * u + 0.12 * t.n[:, 2] + (fbm(t.p, 25, 2, 3) - 0.5) * 0.25
        v = v + 0.3 * sstep(0.55, 0.85, e)
        v = v - 0.3 * (1 - sstep(0.1, 0.22, e)) * (1 - sstep(0.55, 0.7, u))
        return ramp3(pal, v)
    return paint


# ---------------------------------------------------------------- the kit
class Hall(Tower):
    """A Tower whose moving parts may be told which piece of the body they
    ride on while it rises and falls."""

    def __init__(self, name, **kw):
        super().__init__(name, **kw)
        self.rides = {}
        self.carry = set()

    def _clips(self):
        super()._clips()
        first = 2 + len(self.chunks)
        # children of a bone the muster moves must come along with it
        for i, b in enumerate(self.bones):
            if b.name in self.carry or (b.parent > 0 and self.bones[b.parent].upper and b.parent >= first):
                b.upper = 1.0

    def regroup(self, parts):
        super().regroup(parts)
        for b, at in self.rides.items():
            at = V(at)
            best, dist = None, 1e9
            for p in parts:
                d = np.linalg.norm(p.mesh.v - at, axis=1)
                i = int(d.argmin())
                j = int(p.W[i].argmax())
                if d[i] < dist and self.bones[j].name.startswith("c") and "_" in self.bones[j].name:
                    best, dist = j, d[i]
            if best is not None:
                self.bones[self.index[b]].parent = best


class Kit:
    """Holds the batches of one building, one per material and bone, and
    gathers what each moving part does when soldiers muster."""

    def __init__(self, name, seed=1, dur=DUR, hit=HIT, **kw):
        self.T = Hall(name, **kw)
        self.dur, self.hit, self.cues = dur, hit, {}
        self.skins = {}
        self.rng = np.random.default_rng(seed)
        self.defs, self.batches, self.acts, self.late = {}, {}, [], []
        self.post = []
        self.seed = seed
        self.stats = {}
        self.mat("iron", iron_painter(0.1), gloss=0.5, metal=0.4, ao=0.6, texel=0.9)
        self.mat("steel", steel_painter(0.05), gloss=0.5, metal=0.4, ao=0.4, texel=1.1)
        self.mat("gold", gold_painter(-0.06), gloss=0.7, metal=0.5, ao=0.5, texel=1.0)
        self.mat("blade", blade_painter(), gloss=0.6, metal=0.5, ao=0.3, texel=1.5)
        self.mat("dark", lambda t, L: col(DARK, len(t.x)) * (1 + 0.3 * L.up[:, None]), ao=0.0, texel=0.3, post=False)

    def mat(self, name, painter, post=True, **kw):
        self.defs[name] = (painter, post, kw)

    def __call__(self, name, bone="root"):
        k = (name, bone)
        if k not in self.batches:
            painter, post, kw = self.defs[name]
            b = Batch(painter, seed=self.seed * 31 + len(self.batches), bone=bone, **kw)
            if post:
                b.post = self.post
            self.batches[k] = b
        return self.batches[k]

    def surf(self, mesh, fn, post=True, tag="surf", **kw):
        self.stats[tag] = self.stats.get(tag, 0) + len(mesh.f)
        extra = list(kw.pop("extra", ()))
        return surface(self.T, mesh, fn, (self.post if post else []) + extra, **kw)

    def bone(self, name, at, parent="root", ride=None):
        self.T.bone(name, parent, at)
        if ride is not None:
            self.T.rides[name] = V(ride)
        return name

    def idle(self, fn):
        self.T.add_move(fn)
        return fn

    def act(self, fn, at=None):
        """fn(pose, t) for the muster. Stock motions are written for a hit
        at 0.3; `at` moves that moment (default: this level's hit)."""
        if at is False:
            self.acts.append(fn)
        else:
            h = self.hit if at is None else at
            self.acts.append(lambda p, t: fn(p, warp(t, h)))
        return fn

    def cue(self, name, t):
        self.cues[name] = round(float(t), 3)

    def skin(self, kind="cloth"):
        if kind not in self.skins:
            self.skins[kind] = {"cloth": lambda: Skin(0.12, 0.0, 0.0, 1.7, 0.5), "metal": lambda: Skin(0.35, 0.25, 0.0, 1.4, 0.4),
                                "glow": lambda: Skin(0.0, 0.0, 1.0, 0.6, 0.0)}[kind]()
        return self.skins[kind]

    def hidden(self, name, at, parent="root", ride=None):
        """A bone for an effect that only shows during the muster."""
        self.bone(name, at, parent, ride)
        self.idle(lambda p, t: p.scale(name, TINY))
        self.acts.append(lambda p, t: p.scale(name, TINY))
        return name

    def flush(self):
        for (n, b), bt in self.batches.items():
            self.stats[n] = self.stats.get(n, 0) + bt.tris()
            bt.emit(self.T)
        self.batches = {}
        for n, sk in self.skins.items():
            self.stats["crew_" + n] = self.stats.get("crew_" + n, 0) + sk.tris()
            sk.emit(self.T)
        self.skins = {}

    def shift(self, d):
        """Move everything built so far by d, to make room for a yard."""
        d = V(d[0], d[1], 0) if len(d) == 2 else V(d)
        self.flush()
        T = self.T
        for p in T.parts:
            p.mesh = p.mesh.copy(); p.mesh.v = p.mesh.v + d
            m = p.mats[0]
            p.mats = [Mat(lambda t, m=m: m(Texel(t.p - d, t.n, t.uv), T.unit), "matte", gloss=m.gloss, metal=m.metal, glow=m.glow)]
            w, soft = p.W
            if callable(w):
                p.W = ((lambda P, w=w: w(P - d)), soft)
        for b in T.bones[1:]:
            b.head = b.head + d; b.tail = b.tail + d
        T.points = {k: (b, q + d) for k, (b, q) in T.points.items()}
        T.rides = {k: q + d for k, q in T.rides.items()}
        return d

    def pop(self, bone, a=0.62, b=0.92):
        """Let a part spring into place late in the build and upgrade."""
        self.late.append((bone, a, b))

    def done(self, **kw):
        T = self.T
        self.flush()
        T.stats = dict(sorted(self.stats.items(), key=lambda kv: -kv[1]))
        acts = list(self.acts)

        def shoot(p, t):
            for f in acts:
                f(p, t)
        T.fire(self.dur, self.hit, shoot, cues=dict(sorted(self.cues.items(), key=lambda kv: kv[1])))
        if self.late:
            late = list(self.late)

            def grow(p, t, shift=0.0):
                for b, a, e in late:
                    i = p.i(b)
                    p.S[i] = max(TINY, p.S[i] * overshoot(lin(t, a - shift, e - shift), 2.0))
            T.also("build", grow)
            T.also("upgrade", lambda p, t: grow(p, t, 0.15))
        return T.done(**kw)


# ---------------------------------------------------------------- motion
def warp(t, h):
    """Map clip time onto the stock timing, whose hit falls at HIT."""
    if abs(h - HIT) < 1e-6:
        return t
    return t / h * HIT if t < h else HIT + (t - h) / (1 - h) * (1 - HIT)


def pulse(t, h, rise=0.06, fall_=0.2):
    """A sharp knock peaking at h."""
    if t < h:
        return fall(t, h - rise, h, 2)
    return 1 - snap(t, h, h + fall_, 2)


def windup(t, a=0.0, b=0.17, c=0.27):
    return bump(t, a, b, c)


def burst(t, a=0.2, b=0.36, c=0.62, d=0.96, k=2.2):
    """Snaps out around the hit, holds, and eases home."""
    if t <= a or t >= d:
        return 0.0
    return overshoot(lin(t, a, b), k) * (1 - seg(t, c, d))


def rattle(t, a=HIT, b=0.9, n=4.0, ph=0.0):
    u = lin(t, a, b)
    if t <= a or t >= b:
        return 0.0
    return math.sin((u * n + ph) * TAU) * (1 - u) ** 1.6 * min(1.0, u * 12)


def hop(t, a=HIT, b=0.55):
    u = lin(t, a, b)
    return 4 * u * (1 - u)


# ---------------------------------------------------------------- frames
class Face:
    """A frame on a wall: x to the viewer's right, y up, z outward."""

    def __init__(self, o, d=(0, 1, 0), up=UP, M=None):
        self.o = V(o)
        self.M = facing(d, up) if M is None else np.asarray(M, float)

    @property
    def d(self):
        return self.M[:, 2]

    @property
    def x(self):
        return self.M[:, 0]

    @property
    def y(self):
        return self.M[:, 1]

    def __call__(self, x=0.0, y=0.0, z=0.0):
        return self.o + self.M @ V(x, y, z)

    def put(self, m, x=0.0, y=0.0, z=0.0):
        return m.xf(self.M, self(x, y, z))

    def sub(self, x=0.0, y=0.0, z=0.0, rot=0.0, lean=0.0, turn=0.0):
        """A frame inside this one. rot turns it counter-clockwise in the
        wall, lean tips its face upward, turn swings it to the right."""
        M = self.M @ axis_angle((0, 1, 0), turn) @ axis_angle((1, 0, 0), -lean) @ axis_angle((0, 0, 1), rot)
        return Face(self(x, y, z), M=M)

    def add(self, batch, m, x=0.0, y=0.0, z=0.0, **kw):
        return batch.add(m, self.M, self(x, y, z), **kw)

    def local(self, P):
        return (P - self.o) @ self.M


def sides(w, d, c=(0, 0), z=0.0):
    """Faces at the foot of the four walls of a box of half sizes w, d:
    front, right (+x), back, left (-x)."""
    return [Face((c[0], c[1] + d, z), (0, 1, 0)), Face((c[0] + w, c[1], z), (1, 0, 0)),
            Face((c[0], c[1] - d, z), (0, -1, 0)), Face((c[0] - w, c[1], z), (-1, 0, 0))]


# ---------------------------------------------------------------- solids
def ccw(p):
    p = np.asarray(p, float)
    return p if area2(p) > 0 else p[::-1]


def quad(F, P, N=None, U=None, out=None):
    """Add a polygon, turning it to face `out` (or N) if needed."""
    P = np.asarray(P, float)
    ref = out if out is not None else (None if N is None else np.asarray(N, float).reshape(-1, 3).mean(0))
    if ref is not None:
        c = P.mean(0)
        fn = np.cross(P - c, np.roll(P, -1, 0) - c).sum(0)
        if fn @ np.asarray(ref, float) < 0:
            P = P[::-1]
            if N is not None and np.ndim(N) == 2:
                N = np.asarray(N)[::-1]
            if U is not None and np.ndim(U) == 2:
                U = np.asarray(U)[::-1]
    F.poly(P, N, U)
    return F


def lift(m, k=0.5, d=UP):
    """Bend normals toward d so that upright faces catch more light."""
    m = m.copy()
    m.n = norm(m.normals() + norm(d) * k)
    return m


def sheetm(P, U=None, out=None, smooth=True, wrap=False):
    """Surface through a grid P[rows, cols, 3], facing `out` (a direction
    or fn(points) -> directions)."""
    P = np.asarray(P, float)
    R, C, _ = P.shape
    if U is None:
        u, v = np.meshgrid(np.linspace(0, 1, C), np.linspace(0, 1, R))
        U = np.dstack([u, v])
    U = np.asarray(U, float)
    v = P.reshape(-1, 3)
    f = []
    for i in range(R - 1):
        for j in range(C if wrap else C - 1):
            a, b = i * C + j, i * C + (j + 1) % C
            f += [(a, b, b + C), (a, b + C, a + C)]
    f = np.array(f)
    if out is not None:
        t = v[f]
        fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        o = out(t.mean(1)) if callable(out) else np.broadcast_to(V(out), fn.shape)
        if (fn * o).sum() < 0:
            f = f[:, ::-1].copy()
    m = Mesh(v, f, None, U.reshape(-1, 2))
    return m if smooth else m.flat()


def plan(w, d, c=(0, 0), cut=0.0):
    return rect(2 * w, 2 * d, cut) + np.asarray(c, float)


def loft(outline, prof, top=False, bottom=False, skip=(), soft=0.0, split=False, cell=0.0):
    """Walls around a plan outline through [(grow, z), ...] from the bottom
    up. With split each side comes back as its own mesh."""
    p = ccw(outline)
    n = len(p)
    rings = [np.column_stack([inset(p, -g) if g else p, np.full(n, z)]) for g, z in prof]
    acc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.roll(p, -1, 0) - p, axis=1))])
    out, F = [], Faces()
    for i in range(n):
        if i in skip:
            continue
        j = (i + 1) % n
        G = Faces() if split else F
        k = max(1, int(round((acc[i + 1] - acc[i]) / cell))) if cell else 1
        for r in range(len(prof) - 1):
            for q in range(k):
                a, b = q / k, (q + 1) / k
                Q = [lerp(rings[r][i], rings[r][j], a), lerp(rings[r][i], rings[r][j], b),
                     lerp(rings[r + 1][i], rings[r + 1][j], b), lerp(rings[r + 1][i], rings[r + 1][j], a)]
                sa, sb = lerp(acc[i], acc[i + 1], a), lerp(acc[i], acc[i + 1], b)
                G.poly(Q, None, [(sa, Q[0][2]), (sb, Q[1][2]), (sb, Q[2][2]), (sa, Q[3][2])])
        if split:
            out.append(G.mesh())
    if top:
        R = rings[-1]
        F.poly(R, UP, R[:, :2], triangulate(R[:, :2]) if n > 4 else None)
    if bottom:
        R = rings[0]
        F.poly(R, -UP, R[:, :2], np.asarray(triangulate(R[:, :2]))[:, ::-1])
    if split:
        return out + ([F.mesh()] if top or bottom else [])
    return F.mesh()


def wall(F, x0, x1, y0, y1, cell=0.3, z=0.0):
    w, h = x1 - x0, y1 - y0
    m = panel((x0, y0, z), (w, 0, 0), (0, h, 0), max(1, round(w / cell)), max(1, round(h / cell)), (x0, y0))
    return F.put(m)


def shape(F, outline, z=0.0):
    return F.put(flatpoly(outline, z))


def doorway(F, x0, x1, y0, y1, w, h, rise=None, n=8, cx=0.0):
    """A wall on face F with an arched opening rising from y0."""
    m = arch_wall(x0, x1, y0, y1, w, h, rise, n, 0.0, cx, back=True)
    # arch_wall lies in xz facing -y; turn it into the face's frame
    R = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
    return F.put(m.xf(R))


def tunnel(F, w, h, depth, rise=None, n=8, z0=0.0, outline=None):
    """Inward facing reveal running back from the face."""
    pts = ccw(arch_pts(w, h, n, rise) if outline is None else outline)
    G = Faces()
    acc = 0.0
    for i in range(1, len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        ln = np.linalg.norm(b - a)
        if ln < 1e-6:
            continue
        e = (b - a) / ln
        N = V(-e[1], e[0], 0)
        Q = [(*a, z0), (*b, z0), (*b, z0 - depth), (*a, z0 - depth)]
        quad(G, Q, N, [(acc, 0), (acc + ln, 0), (acc + ln, depth), (acc, depth)])
        acc += ln
    return F.put(G.mesh())


def interior(K, F, w, h, depth=0.3, rise=None, n=8, mouth="#5a3a22", deep="#120a08", glow=None, z0=0.0, floor=True, lit=0.25):
    """The dark room behind a doorway on face F."""
    pts = arch_pts(w + 0.004, h + 0.002, n, rise)
    ms = [tunnel(F, w, h, depth, z0=z0, outline=pts)]
    ms.append(F.put(flatpoly(pts, z0 - depth)))
    if floor:
        ms.append(F.put(panel((-w / 2, 0.002, z0), (w, 0, 0), (0, 0, -depth), 1, 2, (0, 0))))

    def paint(t):
        q = F.local(t.p)
        k = np.clip((z0 - q[:, 2]) / depth, 0, 1)
        c = ramp3((mouth, deep, deep), k * 1.5 + 0.15 * q[:, 1] / h)
        c = c * (0.85 + 0.3 * noise(t.p, 18, 3))[:, None]
        if glow is not None:
            g = np.exp(-((q[:, 0] / (w * 0.45)) ** 2 + ((q[:, 1] - h * 0.35) / (h * 0.4)) ** 2)) * sstep(0.3, 1.0, k)
            c = over(c, glow, g * 0.8)
        return c
    K.surf(join(ms), paint, post=False, tag="inside", texel=0.4, ao=0.3, glow=lit if glow is not None else 0.0)


def ring_frame(outer, inner, d, bev=0.0, z0=0.0, closed=True, inside=True, outside=True):
    """A raised frame between two outlines with the same number of points,
    in local xy from z0 to z0 + d."""
    O, I = np.asarray(outer, float), np.asarray(inner, float)
    if area2(O) < 0:
        O, I = O[::-1], I[::-1]
    n = len(O)
    G = Faces()
    P3 = lambda q, z: V(q[0], q[1], z)
    z1 = z0 + d
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        e = norm(O[j] - O[i])
        N = V(e[1], -e[0], 0)
        if bev > 0:
            k = np.minimum(bev / np.maximum(np.linalg.norm(I - O, axis=1), 1e-6), 0.4)[:, None]
            A, B = O + (I - O) * k, I + (O - I) * k
            zm = z1 - bev
            quad(G, [P3(O[i], zm), P3(O[j], zm), P3(A[j], z1), P3(A[i], z1)], norm(N + V(0, 0, 1)))
            quad(G, [P3(A[i], z1), P3(A[j], z1), P3(B[j], z1), P3(B[i], z1)], V(0, 0, 1))
            quad(G, [P3(B[i], z1), P3(B[j], z1), P3(I[j], zm), P3(I[i], zm)], norm(-N + V(0, 0, 1)))
        else:
            zm = z1
            quad(G, [P3(O[i], z1), P3(O[j], z1), P3(I[j], z1), P3(I[i], z1)], V(0, 0, 1))
        if zm - z0 > 1e-6:
            if outside:
                quad(G, [P3(O[i], z0), P3(O[j], z0), P3(O[j], zm), P3(O[i], zm)], N)
            if inside:
                quad(G, [P3(I[i], z0), P3(I[j], z0), P3(I[j], zm), P3(I[i], zm)], -N)
    return G.mesh()


def arch_band(w, h, th, n=8, rise=None, y0=0.0):
    """Outer and inner outlines of an open band around an arch."""
    R, cz, a0 = arch_geom(w, h, rise)
    r2 = None if rise is None else rise + th * (1 - math.sin(a0))
    I = arch_pts(w, h, n, rise, y0)
    O = arch_pts(w + 2 * th, h + th, n, r2, y0)
    # open at the bottom: start at the right foot and go round
    return np.vstack([O[1:], O[:1]]), np.vstack([I[1:], I[:1]])


def beam(batch, a, b, w, d=None, side=None, caps=(False, False), tone=0.0, fine=False, bev=0.012):
    return timber(batch, a, b, w, d, bev, side, caps, tone, cheap=not fine)


def board(batch, F, a, b, w, d=0.03, tone=0.0, z=0.0, caps=(False, False), fine=False):
    """A timber lying on a wall between two points of face F, standing d
    proud of it. Its back is left out."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    t = (b - a) / L
    s = np.array([-t[1], t[0]])
    # local frame of the piece: x across, y out, z along
    X = F.M @ V(s[0], s[1], 0); Y = F.d; Z = F.M @ V(t[0], t[1], 0)
    M = np.stack([X, Y, Z], 1)
    if np.linalg.det(M) < 0:
        M = np.stack([-X, Y, Z], 1)
    hw = w / 2
    c = min(0.012, hw * 0.5, d * 0.6) if fine else 0.0
    sec = [(hw, -0.005), (hw, d - c), (hw - c, d), (-hw + c, d), (-hw, d - c), (-hw, -0.005)] if c else [(hw, -0.005), (hw, d), (-hw, d), (-hw, -0.005)]
    G = Faces()
    for (p, q) in zip(sec, sec[1:]):
        P = [(p[0], p[1], -L / 2), (q[0], q[1], -L / 2), (q[0], q[1], L / 2), (p[0], p[1], L / 2)]
        e = norm(np.subtract(q, p))
        quad(G, P, V(e[1], -e[0], 0))
    for on, zz, sg in ((caps[0], -L / 2, -1), (caps[1], L / 2, 1)):
        if on:
            quad(G, [(p[0], p[1], zz) for p in sec], V(0, 0, sg))
    m = (a + b) / 2
    return batch.add(G.mesh(), M, F(m[0], m[1], z), h=(hw, d, L / 2), k=(tone,))


def blk(batch, c, size, bev=0.015, hide=("-z",), tone=0.0, fine=False, M=None, jit=0.0):
    h = V(size) / 2
    m = cbox(h, bev, hide, 0.5, edges=fine)
    if jit:
        m = jitter(m, jit, batch.rng)
    return batch.add(m, M, c, h=h, k=(tone, 0))


def boss(batch, F, x, y, w, h, d=0.025, z=0.0, bev=0.01, tone=0.0, deep=True):
    """A block standing out of a wall."""
    m = prism(rect(w, h), d, bev if deep else d, soft=0.5)
    return F.add(batch, m, x, y, z, k=(tone, 0))


def plinth(batch, w, d, c=(0, 0), z=0.0, h=0.12, depth=0.1, size=0.2, gap=0.008, bev=0.02, lean=0.015, skip=None,
           jit=0.005, tone=0.0, which=(0, 1, 2, 3), ends=False):
    """A course of fitted blocks around a rectangle whose outer half sizes
    are w and d. skip(x, y) leaves blocks out."""
    from .scenery import wedge
    rng = batch.rng
    for i, F in enumerate(sides(w, d, c, z)):
        if i not in which:
            continue
        span = 2 * (w if i % 2 == 0 else d)
        # long sides take the corners
        if (i % 2 == 0) == (w < d):
            span -= 2 * depth
        n = max(1, round(span / size))
        ws = rng.uniform(0.75, 1.25, n); ws = ws / ws.sum() * span
        x = -span / 2
        M = np.stack([np.cross(F.d, UP), F.d, UP], 1)
        for k, ww in enumerate(ws):
            xm = x + ww / 2; x += ww
            o = F(xm, 0, -depth / 2)
            if skip and skip(o[0], o[1]):
                continue
            hh = h * rng.uniform(0.95, 1.05)
            m = wedge(ww - gap, ww - gap, depth, hh, bev, lean, back=ends)
            if jit:
                m = jitter(m, jit, rng); m.v[:, 2] = np.maximum(m.v[:, 2], 0)
            batch.add(m, M, o + F.d * rng.uniform(-jit, jit), k=(tone + rng.uniform(-0.04, 0.04), 0))


def run(batch, F, x0, x1, h=0.12, depth=0.1, size=0.2, y=0.0, gap=0.008, bev=0.02, lean=0.015, jit=0.005, tone=0.0, back=False, n=None):
    """A row of fitted blocks whose outer face lies on face F."""
    from .scenery import wedge
    rng = batch.rng
    span = x1 - x0
    n = n or max(1, round(span / size))
    ws = rng.uniform(0.8, 1.2, n); ws = ws / ws.sum() * span
    x = x0
    d = norm(F.d * [1, 1, 0])
    M = np.stack([np.cross(d, UP), d, UP], 1)
    for ww in ws:
        xm = x + ww / 2; x += ww
        o = F(xm, y, -depth / 2)
        hh = h * rng.uniform(0.96, 1.04)
        m = wedge(ww - gap, ww - gap, depth, hh, bev, lean, back=back)
        if jit:
            m = jitter(m, jit, rng); m.v[:, 2] = np.maximum(m.v[:, 2], 0)
        batch.add(m, M, o + d * rng.uniform(-jit, jit), k=(tone + rng.uniform(-0.04, 0.04), 0))


def masonry_fn(pal=STONE, h=0.1, w=0.18, seed=1, z0=0.0, gap=0.006, bev=0.018, cracks=0.12, var=1.0, top=True):
    C = Courses(5.0, h, w, seed=seed, rows=40, z0=z0 - 0.0)

    def f(t):
        s, z = box_s(t)
        c = masonry(C, s, z, t.p, pal, var=var, gap=gap, bev=bev, cracks=cracks, f=1.3)
        if top:
            fl = np.abs(t.n[:, 2]) > 0.7
            if fl.any():
                c = np.where(fl[:, None], c * np.where(t.n[:, 2:] > 0, 1.0, 0.65), c)
        return c
    f.C = C
    return f


def proud(batch, C, F, x0, x1, y0, y1, n=4, d=0.018, avoid=None, tone=0.03):
    """A few real stones standing out of a painted wall, on its courses."""
    rng = batch.rng
    nrm = F.d
    cand = []
    for s, z, w, h in C.blocks(F.o[2] + y0, F.o[2] + y1):
        # invert box_s
        if abs(nrm[0]) > abs(nrm[1]):
            off = 7.3
            base = F.o[1]
        else:
            off = 3.1 if nrm[1] < 0 else 0.0
            base = F.o[0]
        for k in (-1, 0, 1):
            g = s - off + k * C.span
            q = V(F.o[0], g, z) if abs(nrm[0]) > abs(nrm[1]) else V(g, F.o[1], z)
            l = F.local(q)
            if x0 + w / 2 <= l[0] <= x1 - w / 2 and not (avoid and avoid(l[0], l[1], w, h)):
                cand.append((l[0], l[1], w, h))
    if not cand:
        return
    for i in rng.choice(len(cand), min(n, len(cand)), replace=False):
        x, y, w, h = cand[i]
        m = prism(rect(w - 0.012, h - 0.012, jit=0.004, rng=rng), d * rng.uniform(0.7, 1.2), d * 2, soft=0.6)
        F.add(batch, m, x, y, -0.002, k=(tone, 1))


# ---------------------------------------------------------------- roofs
class Gable:
    """A pitched roof whose ridge runs along y at x = cx. `bow` > 0 swells
    the slopes outward, < 0 hollows them."""

    def __init__(self, W, y0, y1, ze, zr, cx=0.0, bow=0.0, sag=0.0):
        self.W, self.y0, self.y1, self.ze, self.zr, self.cx, self.bow, self.sag = W, y0, y1, ze, zr, cx, bow, sag
        self.L = math.hypot(W, zr - ze)

    def D(self, s):
        return V(s * self.W, 0, self.ze - self.zr) / self.L

    def N(self, s):
        return V(s * (self.zr - self.ze), 0, self.W) / self.L

    def at(self, s, y, v, h=0.0):
        """Point on side s at y, v down the slope (0 ridge, 1 eave) and h
        above it."""
        u = (y - self.y0) / (self.y1 - self.y0)
        lift = self.bow * math.sin(math.pi * min(max(v, 0), 1)) - self.sag * math.sin(math.pi * min(max(u, 0), 1)) * (1 - 0.6 * min(v, 1))
        return V(self.cx, y, self.zr) + self.D(s) * (v * self.L) + self.N(s) * (h + lift)

    def z(self, x):
        """Height of the slope above x."""
        return self.zr + (self.ze - self.zr) * abs(x - self.cx) / self.W


def strands(x, y, r, w=0.016, seed=0):
    """Side by side straws of width w. Returns (tone -1..1, across -1..1,
    id, id2) for the straw at x; straws lean a little with y."""
    xx = x + (n2(x * 6, y * 5 + r, 1, seed) - 0.5) * w * 2.5
    k = xx / w + r * 3.1
    i = np.floor(k); f = k - i
    a = hsh(i, r, seed + 0.5); b = hsh(i, r, seed + 7.5)
    across = f * 2 - 1
    return (a - 0.5) * 2 * 0.7 + 0.3 * (1 - across ** 2) - 0.5 * sstep(0.6, 1.0, np.abs(across)), across, a, b


def straw(x, y, r, tone=0.5, f=1.0, seed=0, rough=1.0):
    """Value of combed straw. x across, y down the slope in model units."""
    s1, _, _, _ = strands(x, y * rough, r, 0.02 / f, seed)
    s2, _, _, _ = strands(x + 0.37, y * rough, r + 1, 0.03 / f, seed + 4)
    pick = sstep(0.4, 0.6, n2(x * 14, y * 5 + r * 3, 1, seed + 6))
    seg_ = n2(x * 50 * f, y * 6 * f + r, 1, seed + 8) - 0.5
    broad = n2(x * 9 * f, y * 3 * f + r * 1.7, 1, seed + 2) - 0.5
    return tone + lerp(s1, s2, pick) * 0.26 + seg_ * 0.3 * rough + broad * 0.25 * rough


def thatch(K, G, rows=5, th=0.08, pal=STRAW, tone=0.5, tufts=6, jag=0.03, seed=1, over_=0.0, texel=1.1, f=1.0,
           rough=1.0, v0=0.0, v1=1.0, under=True, lap=0.3, droop=0.0, tag="thatch", patchy=0.0, sides_=(1, -1),
           lump=0.15, y0=None, y1=None, lift0=0.0, per=3, roll_=0.04, fringe=1.0, crease=0.12):
    """Overlapping courses of straw down both slopes of gable G. Each course
    is a row of `tufts` rounded bundles with ragged ends, rolled under at
    the gable ends."""
    rng = np.random.default_rng(seed)
    y0 = G.y0 if y0 is None else y0
    y1 = G.y1 if y1 is None else y1
    ms, unders = [], []
    span = (v1 - v0) / rows
    cols = tufts * per
    for s in sides_:
        for i in range(rows):
            a = v0 + span * i - (span * lap if i else 0.0)
            b = v0 + span * (i + 1) + span * 0.1
            last = i == rows - 1
            ext = over_ * rng.uniform(0.5, 1.2)
            wts = rng.uniform(0.6, 1.4, tufts)
            edges = y0 - ext + roll_ + np.concatenate([[0], np.cumsum(wts) / wts.sum()]) * (y1 - y0 + 2 * ext - 2 * roll_)
            ys, hem, puff, us = [], [], [], []
            for k in range(tufts):
                L_ = jag * rng.uniform(0.1, 1.4)
                pf = th * (1 + lump * rng.uniform(-1, 1))
                skew = rng.uniform(-0.12, 0.12)
                ys.append(edges[k]); hem.append(-jag * rng.uniform(-0.3, 0.6)); puff.append(th * 0.88); us.append(float(k))
                for j in range(1, per):
                    u = j / per + skew
                    bul = math.sin(math.pi * u)
                    ys.append(lerp(edges[k], edges[k + 1], u)); hem.append(L_ * bul ** 0.6 * rng.uniform(0.6, 1.3))
                    puff.append(pf * (0.88 + 0.16 * bul)); us.append(k + u)
            ys.append(edges[-1]); hem.append(-jag * 0.4); puff.append(th * 0.88); us.append(float(tufts))
            ys, hem, puff, us = np.array(ys), np.array(hem) / G.L, np.array(puff), np.array(us)
            code = 10.0 * (i + 1 + (20 if s > 0 else 0))
            low = lift0 - (th * 0.3 if last else 0.01)
            # (along the course, thickness, share of the hem, painted along)
            prof = [(0.0, 0.1 if i else 0.55, 0.0, 0.0), (0.6, 0.92, 0.25, 0.6), (1.0, 0.82, 1.0, 1.0), (0.97, None, 0.7, 1.35)]
            P, U = [], []
            for r, (q, hh, j, pq) in enumerate(prof):
                row, ur = [], []
                for k in range(-1, cols + 2):
                    kk = min(max(k, 0), cols)
                    v = lerp(a, b, q) + hem[kk] * j
                    h = low if hh is None else lift0 + puff[kk] * hh
                    y, u = ys[kk], us[kk]
                    if k != kk:
                        sg = -1 if k < 0 else 1
                        y = y + sg * roll_
                        u = u + sg * 0.3
                        h = low if hh is None else lift0 + (h - lift0) * 0.3 - 0.012
                        v -= 0.03 * q
                    pt = G.at(s, y, v, h)
                    if last and droop and r >= 2:
                        pt = pt - UP * droop * (r - 1) / 2
                    row.append(pt); ur.append((u, code + pq))
                P.append(row); U.append(ur)
            P = np.array(P); U = np.array(U)
            m = sheetm(P, U, G.N(s) + G.D(s) * 0.3)
            m.n = norm(m.normals() + UP * 0.2)
            ms.append(m)
            if last or i == 0:
                E = Faces()
                for k, sg in ((0, -1), (cols + 2, 1)):
                    c0 = G.at(s, P[0, k, 1], a, low)
                    quad(E, [c0] + list(P[:, k]), out=V(0, sg, 0), U=[(0.5, code + 1.3)] * 5)
                ms.append(E.mesh())
        if under:
            ys = np.linspace(y0, y1, 3)
            vs = np.linspace(v0, v1, 4)
            P = [[G.at(s, y, v, lift0 - (0.012 if v < v1 else th * 0.3)) for y in ys] for v in vs]
            U = [[(y, v * G.L) for y in ys] for v in vs]
            unders.append(sheetm(P, U, -G.N(s), smooth=False))
    ln = span * (1 + lap) * G.L
    bw = (y1 - y0) / tufts

    def paint(t):
        r = np.floor(t.v / 10 + 0.01)
        q = t.v - r * 10
        u = t.u
        ci = np.floor(u); fu = u - ci
        cid = hsh(ci, r, seed + 0.3)
        x = u * bw + r * 1.37
        y = q * ln
        # strands gather toward the tip of each bundle
        xs = x + (fu - 0.5) * bw * 0.35 * np.clip(q, 0, 1.3)
        v = straw(xs, y, r, tone, f, seed, rough) + (cid - 0.5) * 0.14 * rough
        e = np.abs(fu - 0.5) * 2
        v = v - crease * sstep(0.6, 1.0, e) * sstep(0.4, 1.0, q) + 0.05 * (0.5 - fu)
        _, _, ha, hb = strands(xs, y * 0.2, r, 0.022, seed + 11)
        _, _, hc, _ = strands(xs, y * 0.2, r, 0.04, seed + 12)
        rag = ((ha - 0.5) * 0.22 + (hc - 0.5) * 0.2) * fringe
        qq = q + rag
        first = (r % 20) <= 1
        w = v - 0.4 * (1 - sstep(0.28, 0.6, qq)) * ~first - 0.1 * (1 - sstep(0, 0.5, q))
        w = w + 0.16 * sstep(0.5, 0.95, q)
        # cut ends of the straw along the hem
        tipq = 1.04 + 0.26 * hb * fringe + 0.1 * hc
        w = np.where(q > tipq, tone - 0.34 + 0.12 * ha, np.where(q > 1.0, w - 0.1 - 0.6 * (q - 1.0), w))
        if patchy:
            w = w + patchy * (fbm(t.p, 5, 2, seed) - 0.5) * 2
        c = ramp3(pal, w)
        return c * (1 + (cid[:, None] - 0.5) * np.array([0.08, 0.03, -0.06]))
    K.surf(join(ms), paint, tag=tag, texel=texel, ao=0.5, gloss=0.03)
    if under:
        K.surf(join(unders), lambda t: ramp3(pal, straw(t.u, t.v, 1, 0.18)), tag=tag, texel=0.35, ao=0.5)


def roll(K, a, b, r, pal=STRAW, tone=0.55, seg=8, ties=5, tie="#6a5236", seed=0, flat=0.75):
    """A rolled bundle of straw along a ridge, pinched by ties."""
    a, b = V(a), V(b)
    L = np.linalg.norm(b - a)
    k = ties * 2 + 1
    us = np.linspace(0, 1, k)
    pts = [lerp(a, b, u) for u in us]
    sc = [r * (0.86 if i % 2 == 1 else 1.0) for i in range(k)]
    sc[0] *= 0.85; sc[-1] *= 0.85
    # only the upper part shows
    ang = np.radians(np.linspace(-30, 210, seg))
    sec = np.stack([np.cos(ang), np.sin(ang) * flat], 1)
    d = norm(b - a); X = norm(np.cross(d, UP)); Y = np.cross(X, d)
    P = np.array([[p + X * sx * s_ + Y * sy * s_ for sx, sy in sec] for p, s_ in zip(pts, sc)])
    U = np.array([[(j / (seg - 1) * r * 4, u * L) for j in range(seg)] for u in us])
    m = sheetm(P, U, lambda c: c - (a + np.outer((c - a) @ d, d)))
    per = L / ties

    def paint(t):
        v = straw(t.u, t.v, 3, tone, 1.0, seed) + 0.12 * t.n[:, 2]
        dd = np.abs((t.v % per) - per / 2)
        v = v - 0.2 * (1 - sstep(0.01, 0.05, dd))
        c = ramp3(pal, v)
        return over(c, rgb(tie) * (0.8 + 0.4 * np.sin(t.u * 300))[:, None], 1 - sstep(0.009, 0.014, dd))
    K.surf(m, paint, tag="thatch", texel=0.9, ao=0.6)


def tiles(x, y, tw, th, pal=ROOF, tone=0.5, seed=0, round_=0.2, var=0.24):
    """Flat courses of roof tiles. x across, y up the slope in model units."""
    fr = y / th
    row = np.floor(fr); fv = fr - row
    u = x / tw + 0.5 * (row % 2)
    ci = np.floor(u); fu = u - ci
    r = hsh(row, ci, seed + 0.1); r2 = hsh(row, ci, seed + 4.1)
    e = np.abs(2 * fu - 1)
    lift = round_ * (1 - np.sqrt(np.maximum(1 - e ** 4, 0)))
    dv = fv - lift
    val = tone + (r - 0.5) * var + 0.14 * (1 - sstep(0.0, 0.8, dv)) - 0.04
    val = val - 0.28 * sstep(0.55, 1.0, fv)
    val = val + 0.25 * (1 - sstep(0.02, 0.12, dv))
    val = val + 0.06 * (fu - 0.5)
    val = val + (n2(x * 40, y * 25, 1, seed) - 0.5) * 0.12
    c = ramp3(pal, val)
    c = c * (1 + (r2[:, None] - 0.5) * np.array([0.2, 0.08, 0.0]))
    du = (0.5 - np.abs(fu - 0.5)) * tw
    c = over(c, rgb(pal[0]) * 0.6, (1 - sstep(0.002, 0.007, du)) * 0.85)
    return over(c, rgb(pal[0]) * 0.55, 1 - sstep(-0.03, 0.03, dv))


def tiled(K, G, rows=5, tw=0.11, pal=ROOF, tone=0.5, step=0.022, th=0.04, seed=0, texel=1.1, under="#4a2c18", v0=0.0, v1=1.0,
          y0=None, y1=None, round_=0.2, sides_=(1, -1), edge=True):
    """Stepped courses of tiles on gable G."""
    y0 = G.y0 if y0 is None else y0
    y1 = G.y1 if y1 is None else y1
    F, E, Un = Faces(), Faces(), Faces()
    span = (v1 - v0) / rows
    rh = span * G.L
    for s in sides_:
        off = 3.3 if s > 0 else 0.0
        for i in range(rows):
            a, b = v0 + span * i, v0 + span * (i + 1)
            ya = (rows - i) * rh; yb = (rows - i - 1) * rh
            A0, A1 = G.at(s, y0, a, 0.0), G.at(s, y1, a, 0.0)
            B0, B1 = G.at(s, y0, b, step), G.at(s, y1, b, step)
            C0, C1 = G.at(s, y0, b, 0.0 if i < rows - 1 else -th), G.at(s, y1, b, 0.0 if i < rows - 1 else -th)
            nrm = norm(np.cross(A1 - A0, B0 - A0))
            if nrm @ G.N(s) < 0:
                nrm = -nrm
            nrm = norm(nrm + G.N(s) * 0.5)
            quad(F, [A0, A1, B1, B0], nrm, [(y0 + off, ya - 1e-3), (y1 + off, ya - 1e-3), (y1 + off, yb + 1e-3), (y0 + off, yb + 1e-3)])
            quad(E, [B0, B1, C1, C0], norm(G.D(s) - G.N(s) * 0.4), [(y0 + off, yb), (y1 + off, yb), (y1 + off, yb), (y0 + off, yb)])
            if edge:
                for yy, sg, A, B, C in ((y0, -1, A0, B0, C0), (y1, 1, A1, B1, C1)):
                    quad(E, [A, B, C, G.at(s, yy, b, -th), G.at(s, yy, a, -th)], V(0, sg, 0), [(0, 0)] * 5)
        if under is not None:
            quad(Un, [G.at(s, y0, v0, -th), G.at(s, y1, v0, -th), G.at(s, y1, v1, -th), G.at(s, y0, v1, -th)], -G.N(s),
                 [(y0, 0), (y1, 0), (y1, G.L), (y0, G.L)])
    K.surf(F.mesh(), lambda t: tiles(t.u, t.v, tw, rh, pal, tone, seed, round_), tag="roof", texel=texel, ao=0.6, gloss=0.3)
    K.surf(E.mesh(), lambda t: ramp3(pal, 0.18 + 0.1 * (n2(t.u * 30, t.v * 30) - 0.5)), tag="roof", texel=0.4, ao=0.6, gloss=0.2)
    if under is not None:
        K.surf(Un.mesh(), lambda t: planks(t.u, t.v, t.p, 0.08, tone=0.3) if under == "wood" else col(under, len(t.x)), tag="roof", texel=0.35, ao=0.5)


# ---------------------------------------------------------------- doors and windows
def leaf_outline(w, h, rise=None, n=8, half=0):
    """Outline of a door leaf; half = -1 or 1 keeps one side of a pair."""
    p = arch_pts(w, h, n, rise)
    if not half:
        return p
    q = [(0.0, 0.0)] + [tuple(a) for a in p[1:] if a[0] > 1e-6] + [(0.0, h)]
    q = np.array(q)
    return q if half > 0 else ccw(q * [-1, 1])


def swing(K, name, F, sgn, rest=0.0, wide=100.0, delay=0.0, creak=0.0, at=None):
    """Motion of a door leaf hinged on bone `name`. sgn = +1 when the leaf
    runs from its hinge toward the face's +x. Angles open outward; a
    negative `wide` opens inward."""
    ax = F.y
    # turning about +y by a positive angle carries +x toward -z (inward)
    k = -sgn
    way = 1.0 if wide > rest else -1.0

    def turn(p, a):
        p.turn(name, ax, k * a)
    if creak:
        K.idle(lambda p, t: turn(p, way * creak * (0.5 + 0.5 * wave(t, 0.1)) * (0.6 + 0.4 * wave(t, 0.3, 2))))

    def act(p, t):
        u = t - delay
        # a rattle on the latch, then flung wide with a rebound, then shut
        knock = 5 * abs(math.sin(lin(u, 0.02, 0.2) * TAU))
        o = burst(u, 0.18, 0.36, 0.6, 0.93, 1.8)
        turn(p, way * knock + (wide - rest) * o + way * 6 * rattle(u, 0.34, 0.62, 1.5))
    K.act(act, at)


def door(K, F, w, h, name="door", rise=None, n=8, pair=False, hinge=-1, rest=0.0, wide=100.0, th=0.035, z=-0.03,
         pal=OAK, tone=0.5, straps=(0.25, 0.68), metal="iron", handle="iron", paint=None, creak=0.0, ride=None, deco=None, boards=None,
         at=None, motion=None):
    """A plank door, or a pair, filling the arched opening at the foot of
    face F. Returns the bones."""
    R, cz, a0 = arch_geom(w, h, rise)
    spring = cz + R * math.sin(a0)
    half_at = lambda y: w / 2 if y <= spring else math.sqrt(max(R * R - (y - cz) ** 2, 0))
    out = []
    for hs in ((-1, 1) if pair else (hinge,)):
        nm = name + ("L" if hs < 0 else "R") if pair else name
        g = 0.006
        o = leaf_outline(w - 2 * g, h - g, None if rise is None else rise - g * 0.5, n, hs if pair else 0)
        o = o + [0, 0.004]
        piv = F(hs * (w / 2 - g), 0, z)
        # model the leaf already swung to its rest angle
        sgn = -hs
        ang = -sgn * rest
        Rm = axis_angle(F.y, ang)
        G = Face(piv + Rm @ (F(0, 0, z) - piv), M=Rm @ F.M)
        K.bone(nm, piv, ride=ride if ride is not None else F(0, h + 0.05, 0))
        lw = w / 2 if pair else w
        bw = boards or lw / max(2, round(lw / 0.055))

        def dp(t, G=G, hs=hs):
            q = G.local(t.p)
            x, y = q[:, 0], q[:, 1]
            c = planks(x + (0 if pair else w / 2), y, t.p, bw, pal=pal, tone=tone, seed=4 + hs, var=0.12, gap=0.004)
            e = np.minimum(w / 2 - np.abs(x), np.where(y > spring, R - np.hypot(x, y - cz), 9))
            if pair:
                e = np.minimum(e, np.abs(x))
            c = c * ((0.7 + 0.3 * sstep(0, 0.04, e)) * (0.82 + 0.18 * sstep(0, h * 0.6, y)))[:, None]
            if paint:
                c = paint(c, x, y, q, t)
            backf = (t.n @ G.d) < -0.5
            return np.where(backf[:, None], c * 0.6, c)
        K.surf(G.put(prism(o, th, 0.0, back=True, z0=-th)), dp, tag="door", bone=nm, texel=1.3, ao=0.35)
        x_in = 0.0 if pair else -hs * w / 2   # free edge
        if metal:
            mb = K(metal, nm)
            for f in straps:
                y = h * f
                hw = half_at(y + 0.02) - 0.012
                x0 = hs * hw
                L = (hw - 0.03) if pair else (2 * hw - 0.04)
                sw = max(0.014, h * 0.04)
                pts = [(0, -sw), (L - sw * 2.5, -sw * 0.8), (L - sw * 1.8, -sw * 1.6), (L, 0), (L - sw * 1.8, sw * 1.6), (L - sw * 2.5, sw * 0.8), (0, sw)]
                G.add(mb, prism([(x0 + sgn * a, y + b) for a, b in pts], 0.012, 0.0))
        if handle:
            hb = K(handle, nm)
            hx = x_in - sgn * min(0.045, lw * 0.3)
            r = max(0.016, min(0.026, h * 0.05))
            G.add(hb, revolve([(r, -0.004), (r * 1.25, 0.008), (r * 0.8, 0.012), (r * 0.7, 0.0)], 6, hard=90), hx, h * 0.42, 0.004)
        if deco:
            deco(G, nm, hs, sgn, half_at)
        if motion:
            # motion(t, side) -> degrees opened beyond rest
            K.act(lambda p, t, nm=nm, sgn=sgn, hs=hs: p.turn(nm, F.y, -sgn * motion(t, hs)), at=False)
        else:
            swing(K, nm, F, sgn, rest, wide, 0.03 if (pair and hs > 0) else 0.0, creak, at)
        out.append(nm)
    return out


def window(K, F, x, y, w=0.1, h=0.12, fr=0.03, d=0.03, mat="wood", arch=False, sill=True, cross=False, glow=None, tone=0.05):
    """A small framed window centred at (x, y) on face F."""
    b = K(mat)
    if arch:
        I = arch_pts(w, h, 4, None, -h / 2)
        O = arch_pts(w + 2 * fr, h + fr, 4, None, 0) + [0, -h / 2]
        O[0, 1] = O[1, 1] = -h / 2 - fr
        F.add(K(glow or "dark"), flatpoly(I, 0.006), x, y)
        F.add(b, ring_frame(O, I, d, 0.0, -0.004), x, y, k=(tone,))
    else:
        F.add(K(glow or "dark"), flatpoly(rect(w, h), 0.006), x, y)
        F.add(b, ring_frame(rect(w + 2 * fr, h + 2 * fr), rect(w, h), d, 0.008, -0.004), x, y, k=(tone,))
    if sill:
        boss(b, F, x, y - h / 2 - fr * 0.9, w + fr * 3, fr * 0.9, d + 0.02, -0.004, 0.008, tone + 0.08)
    if cross:
        board(b, F, (x, y - h / 2), (x, y + h / 2), fr * 0.5, 0.016, tone)
        board(b, F, (x - w / 2, y), (x + w / 2, y), fr * 0.5, 0.014, tone)


# ---------------------------------------------------------------- arms
def spear(K, bone, a, b, r=0.013, head=0.13, wood="wood", metal="steel", seg=5):
    a, b = V(a), V(b)
    d = norm(b - a)
    neck = b - d * head
    pole(K(wood, bone), a, neck + d * 0.01, r, r, seg, (False, False), tone=0.1)
    M = frame(d)
    w = head * 0.24
    G = Faces()
    ring_ = [V(w, 0, head * 0.38), V(0, w * 0.4, head * 0.38), V(-w, 0, head * 0.38), V(0, -w * 0.4, head * 0.38)]
    tip, base = V(0, 0, head), V(0, 0, head * 0.08)
    for i in range(4):
        p, q = ring_[i], ring_[(i + 1) % 4]
        quad(G, [p, q, tip], out=(p + q) / 2)
        quad(G, [q, p, base], out=(p + q) / 2 - V(0, 0, head * 0.5))
    K(metal, bone).add(lift(G.mesh().xf(M, neck), 0.7), M, neck, k=(0.15,), world=True)
    K("iron", bone).add(revolve([(r * 1.5, -0.01), (r * 1.3, head * 0.16)], 5), M, neck)


def blade_mesh(L, w, th, taper=0.85):
    """Diamond section blade along +y from the origin."""
    G = Faces()
    st = [(0.0, 1.0, 1.0), (0.78, taper, 0.85)]
    R = [[V(w * a, L * u, 0), V(0, L * u, th * b), V(-w * a, L * u, 0), V(0, L * u, -th * b)] for u, a, b in st]
    tip = V(0, L, 0)
    for i in range(4):
        j = (i + 1) % 4
        c = (R[0][i] + R[0][j]) / 2 * [1, 0, 1]
        quad(G, [R[0][i], R[0][j], R[1][j], R[1][i]], out=c)
        quad(G, [R[1][i], R[1][j], tip], out=c + V(0, 0.01, 0))
    return G.mesh()


def sword(K, bone, F, L=0.3, w=0.03, hilt="gold", grip="wood"):
    """A broad sword lying in face F, its guard at the origin and its point
    up the face's y."""
    th = w * 0.4
    F.add(K("blade", bone), blade_mesh(L, w, th), h=(w, L, th), k=(0, w, L))
    g = w * 2.3
    hb = K(hilt, bone)
    o = [(-g, -0.012), (-g * 0.3, -0.016), (g * 0.3, -0.016), (g, -0.012), (g * 1.05, 0.016), (g * 0.3, 0.012), (-g * 0.3, 0.012), (-g * 1.05, 0.016)]
    o = [(a, b * w / 0.03) for a, b in o]
    F.add(hb, prism(o, th * 2.6, 0.006, 0.0, back=True, z0=-th * 1.3))
    gl = L * 0.3
    pole(K(grip, bone), F(0, -0.01), F(0, -gl), w * 0.42, w * 0.38, 5, (False, False), tone=-0.2)
    knob(hb, F(0, -gl - w * 0.3), w * 0.7, 5)


def shield_painter(kind="wood", pal=OAK, R=0.12):
    def paint(t, L):
        x, y = L.q[:, 0] / L.h[:, 0], L.q[:, 1] / L.h[:, 0]
        r = np.hypot(x, y)
        a = np.arctan2(y, x)
        if kind == "wood":
            n = 10
            k = (a / TAU + 0.5) * n
            i = np.floor(k); f = k - i
            rr = hsh(i, L.r * 50)
            g = woodgrain((f - 0.5) * 0.06, r * 0.12, rr, 1.5)
            v = 0.55 + (rr - 0.5) * 0.25 + g * 0.12 + 0.1 * y
            c = ramp3(pal, v)
            c = over(c, rgb(pal[0]) * 0.7, 1 - sstep(0.03, 0.1, np.minimum(f, 1 - f)))
        else:
            n = 8
            k = (a / TAU + 0.5 + L.r) * n
            i = np.floor(k) % n; f = k - np.floor(k)
            rr = hsh(i, L.r * 50)
            g = woodgrain((f - 0.5) * 0.06, r * 0.12, rr, 1.5)
            v = 0.52 + (rr - 0.5) * 0.16 + g * 0.1 + 0.14 * y + (L.r - 0.5) * 0.1
            c = ramp3(pal, v)
            c = over(c, rgb(pal[0]) * 0.6, (1 - sstep(0.02, 0.08, np.minimum(f, 1 - f))) * 0.8)
            # scuffs
            c = over(c, "#b08a60", sstep(0.72, 0.8, noise(t.p, 45, 3)) * 0.35)
        c = c * (1 - 0.35 * sstep(0.7, 0.88, r) - 0.3 * (1 - sstep(0.28, 0.42, r)))[:, None]
        return np.where((L.n[:, 2] < -0.3)[:, None], ramp3(OAK, 0.25 + 0.1 * np.sin(x * 20)), c)
    return paint


def shield(K, bone, F, R=0.12, mat="shield", rim="steel", seg=12, back=False, boss_=0.27, cheap=False):
    """A round shield centred on face F, bulging outward."""
    bl = R * 0.2
    ri = R * 0.86
    yy = lambda r: bl * (1 - (r / R) ** 2)
    prof = [(ri + 0.004, yy(ri)), (R * boss_ * 0.8, yy(R * boss_))] if cheap else [(ri + 0.004, yy(ri)), (R * 0.55, yy(R * 0.55)), (R * boss_ * 0.8, yy(R * boss_))]
    m = revolve(prof, seg, hard=80)
    if back:
        m = join([m, revolve([(0, -R * 0.08), (R * 0.95, -R * 0.1)], seg)])
    F.add(K(mat, bone), m, h=(R, R, bl))
    rb = K(rim, bone)
    rp = [(R, -R * 0.1), (R * 0.97, yy(R) + R * 0.08), (ri - R * 0.02, yy(ri))] if cheap else \
        [(R * 0.97, -R * 0.1), (R, yy(R) + R * 0.05), (ri + R * 0.02, yy(ri) + R * 0.08), (ri - R * 0.03, yy(ri) - 0.004)]
    F.add(rb, revolve(rp, seg, hard=50), k=(-0.12,))
    b = R * boss_
    bp = [(b * 1.1, yy(b) - 0.004), (b * 0.75, yy(b) + b * 0.6), (0, yy(b) + b * 0.9)] if cheap else \
        [(b * 1.25, yy(b) - 0.004), (b, yy(b) + b * 0.25), (b * 0.7, yy(b) + b * 0.7), (0, yy(b) + b * 0.95)]
    F.add(rb, revolve(bp, 5 if cheap else 8, hard=60), k=(0.1,))


def axe(K, bone, F, L=0.5, s=1.0, side=1, wood="wood"):
    """A great bearded axe in face F: haft from the origin up y to L, bit
    reaching toward side * x."""
    r = 0.022 * s
    pole(K(wood, bone), F(0, 0), F(0, L), r, r * 1.1, 5, (True, False), tone=0.1)
    ib = K("iron", bone)
    pole(ib, F(0, -0.005), F(0, 0.05 * s), r * 1.4, r * 1.4, 5, (True, False))
    hz = L - 0.1 * s
    pole(ib, F(0, hz - 0.075 * s), F(0, hz + 0.075 * s), r * 1.75, r * 1.6, 5, (True, True))
    F.add(K("steel", bone), revolve([(r * 1.3, 0), (0, 0.06 * s)], 4, flat=True).xf(axis_angle((1, 0, 0), -90)), 0, hz + 0.07 * s)
    # bit: stations (root x, root y, edge x, edge y, half thickness)
    st = np.array([(0.11, -0.16, 0.125, -0.19, 0.003), (0.09, -0.11, 0.18, -0.12, 0.011), (0.03, -0.055, 0.215, -0.03, 0.018),
                   (0.03, 0.045, 0.21, 0.07, 0.018), (0.085, 0.085, 0.175, 0.145, 0.011), (0.11, 0.13, 0.13, 0.18, 0.003)]) * s
    us = np.array([0.0, 0.66, 1.0]); ks = np.array([1.0, 0.7, 0.12])
    ms, sides_ = [], []
    for sg in (1, -1):
        P = np.array([[(side * lerp(ax_, bx, u), hz + lerp(ay, by, u), sg * th * k) for u, k in zip(us, ks)] for ax_, ay, bx, by, th in st])
        U = np.array([[(u, i / (len(st) - 1)) for u in us] for i in range(len(st))])
        ms.append(sheetm(P[:, :2], U[:, :2], (0, 0, sg)))
        ms.append(sheetm(P[:, 1:], U[:, 1:], (0, 0, sg)))
        sides_.append(P)
    ms.append(sheetm([sides_[0][:, 0], sides_[1][:, 0]], [[(0, i / 5) for i in range(6)]] * 2, (-side, 0, 0), smooth=False))
    F.add(K("axe", bone), join(ms))
    sp = [(0.02, -0.04), (0.11, 0.0), (0.02, 0.04)]
    F.add(ib, prism([(-side * a * s, hz + b * s) for a, b in sp], 0.026 * s, 0.0, back=True, z0=-0.013 * s))


def axe_painter(t, L):
    u, v = L.a, L.b
    g = (fbm(t.p, 30, 2, 5) - 0.5)
    val = 0.36 + 0.22 * u + g * 0.5 + 0.14 * (v - 0.5) + 0.1 * t.n[:, 2]
    val = val - 0.3 * (1 - sstep(0.0, 0.05, np.abs(u - 0.63)))
    val = np.where(u > 0.66, 0.78 + 0.7 * (u - 0.66) + g * 0.2, val)
    val = val - 0.2 * (1 - sstep(0.015, 0.04, np.abs(u - 0.42))) * sstep(0.15, 0.3, v) * (1 - sstep(0.7, 0.85, v))
    return ramp3(STEEL, val)


def clash(K, bones, F, spread=28.0, lift=0.03, out=0.03, delay=0.0, at=None, grow=0.0):
    """Two crossed weapons, each on a bone at the crossing. bones[i][1] is
    +1 when its head leans to the face's +x. They draw apart and slam
    together at the hit."""
    for i, (nm, sg) in enumerate(bones):
        def act(p, t, nm=nm, sg=sg, i=i):
            u = t - delay
            apart = seg(u, 0.0, 0.2) * (1 - fall(u, 0.2, HIT, 2.0))
            hitk = rattle(u, HIT, 0.85, 3.5)
            again = bump(u, 0.42, 0.5, 0.58) * 0.45
            a = spread * (apart + again) + 7 * hitk
            # clockwise for the right leaning head opens the cross
            p.turn(nm, F.d, -sg * a)
            mv = F.y * (lift * (apart + 0.5 * hop(u, HIT, 0.5))) + F.d * (out * burst(u, 0.0, 0.2, 0.6, 0.9, 0.5)) + F.x * (sg * 0.02 * apart)
            p.move(nm, *mv)
            if grow:
                p.scale(nm, 1 + grow * burst(u, 0.05, 0.3, 0.6, 0.9, 1.5))
        K.act(act, at)


def jostle(K, nm, F, amp=1.0, delay=0.0, up=0.04, out=0.02, spin=14.0, at=None):
    """Something hung on a wall jumps and rattles."""
    def act(p, t):
        u = t - delay
        k = rattle(u, HIT - 0.02, 0.88, 3.0)
        k2 = rattle(u, HIT - 0.02, 0.8, 4.0, 0.25)
        pre = windup(u, 0.05, 0.2, 0.28)
        p.turn(nm, F.d, spin * amp * k + 4 * pre * amp)
        p.turn(nm, F.x, -10 * amp * abs(k2) - 8 * amp * hop(u, HIT - 0.02, 0.5))
        p.move(nm, *(F.y * (up * amp * (hop(u, HIT - 0.02, 0.5) + 0.35 * hop(u, 0.5, 0.64)) - 0.01 * pre) + F.d * out * amp * burst(u, 0.22, 0.34, 0.55, 0.85)))
    K.act(act, at)


# ---------------------------------------------------------------- cloth
def hang(K, name, top, d, w, h, emblem="lily", rod="gold", reach=0.05, amp=1.6, ph=0.0, snapk=1.0, delay=0.0, ride=None, at=None, **kw):
    """A banner on a rod, stirring in the wind and snapping out at the hit."""
    T = K.T
    top, d = V(top), norm(V(d[0], d[1], 0))
    X = np.cross(UP, d)
    if rod:
        rb = K(rod)
        e = w / 2 + 0.025
        pole(rb, top - X * e, top + X * e, 0.011, seg=5, caps=(False, False))
        for s in (-1, 1):
            knob(rb, top + X * (e + 0.008) * s, 0.02, 4)
            if reach:
                pole(K("iron"), top + X * w * 0.32 * s, top + X * w * 0.32 * s - d * reach, 0.009, seg=4, caps=(False, False))
    kw.setdefault("nu", 4); kw.setdefault("nv", 5); kw.setdefault("texel", 1.8)
    names = banner(T, T.rig, top, d, w, h, emblem, bones=2, name=name, amp=amp, ph=ph, **kw)
    K.stats["cloth"] = K.stats.get("cloth", 0) + len(T.parts[-1].mesh.f)
    T.rides[names[0]] = V(ride) if ride is not None else top - d * reach

    def act(p, t):
        u = t - delay
        o = burst(u, 0.2, 0.36, 0.5, 0.92, 2.0)
        pre = windup(u, 0.02, 0.16, 0.24)
        fl = rattle(u, 0.3, 0.95, 3.0, ph)
        p.turn(names[0], X, -(30 * o - 3 * pre + 6 * fl) * snapk)
        p.turn(names[1], X, -(22 * burst(u, 0.25, 0.42, 0.52, 0.95, 2.5) + 22 * fl) * snapk)
        p.turn(names[1], d, 8 * fl * snapk)
    K.act(act, at)
    K.pop(names[0], 0.66 + ph * 0.1, 0.94)
    return names


# ---------------------------------------------------------------- towers and gates
def drum(K, c, prof, pal=STONE, seg=12, a0=0.0, arc=360.0, h=0.1, w=0.17, seed=1, flat=False, **kw):
    """A round (or, with flat, many sided) masonry shaft."""
    R = max(r for r, _ in prof) * 0.95
    C = Courses(TAU * R, h, w, seed=seed, rows=30, z0=0.0)
    kw.setdefault("ao", 0.5)
    m = revolve(prof, seg, a0, arc, c=(c[0], c[1], 0), flat=flat, hard=35)
    return K.surf(m, lambda t: masonry(C, round_s(t, c, R), t.z, t.p, pal, gap=0.006, bev=0.018, cracks=0.1, f=1.3), tag="wall", **kw)


def spire(batch, p, s=1.0, seg=6):
    """A cheaper turned finial."""
    pr = [(0.064, -0.02), (0.032, 0.04), (0.05, 0.085), (0.026, 0.125), (0.0, 0.27)]
    batch.add(revolve([(r * s, z * s) for r, z in pr], seg, hard=50), o=p)


def merlons(batch, F, x0, x1, y, n, w=0.1, h=0.1, d=0.08, bev=0.014, tone=0.04, fine=False):
    """n merlons spread evenly along face F, their outer side on the face."""
    dd = norm(F.d * [1, 1, 0])
    M = np.stack([np.cross(dd, UP), dd, UP], 1)
    for i in range(n):
        x = lerp(x0, x1, (i + 0.5) / n)
        blk(batch, F(x, y + h / 2 - 0.005, -d / 2), (w, d, h), bev, M=M, tone=tone, fine=fine, jit=0.003)


def portcullis(K, F, w, h, name="gate", rise=None, z=-0.06, cols=5, rows=6, bar=0.026, up=0.34, mat="iron", ride=None, room=None, motion=None):
    """An iron grid filling the opening at the foot of face F, hoisted by
    `up`. When the wall above has only `room` to hide it, the upper half of
    the grid travels less and the lower half slides up behind it."""
    R, cz, a0 = arch_geom(w, h, rise)
    crown = lambda x: cz + math.sqrt(max(R * R - x * x, 0))
    room = up if room is None else min(room, up)
    ride = ride if ride is not None else F(0, h + 0.06, 0)
    G = F.sub(0, 0, z)
    pitch = w / cols
    step = (h - 0.1) / rows
    up = min(up, 2 * room)
    parts = [(name, up, 0.0, 9.0, 0.0)]
    if room < up:
        parts = [(name, up, 0.0, h - room, 0.0), (name + "2", room, h - room, 9.0, -0.022)]
    sec = ngon(4, bar * 0.62, 45)
    for nm, go, lo, hi, dz in parts:
        K.bone(nm, F(0, 0, z), ride=ride)
        b = K(mat, nm)
        H = G.sub(0, 0, dz)
        for i in range(cols):
            x = -w / 2 + pitch * (i + 0.5)
            y0, y1 = max(lo - 0.01, 0.07), min(hi + 0.01, crown(x) + 0.03)
            ms = [sweep([(x, y0, 0), (x, y1, 0)], sec, up=(0, 0, 1))]
            if lo == 0:
                S = Faces()
                ring_ = [V(x + p, 0.07, q) for p, q in sec]
                for k in range(4):
                    p, q = ring_[k], ring_[(k + 1) % 4]
                    quad(S, [p, q, V(x, 0.0, 0)], out=(p + q) / 2 - V(x, 0.1, 0))
                ms.append(S.mesh())
            H.add(b, join(ms))
        for j in range(rows + 1):
            y = 0.1 + j * step
            if y > h - 0.03 or not lo <= y < hi:
                continue
            hw = w / 2 if y <= cz else math.sqrt(max(R * R - (y - cz) ** 2, 0))
            H.add(b, sweep([(-hw - 0.02, y, -0.008), (hw + 0.02, y, -0.008)], ngon(4, bar * 0.55, 45), up=(0, 0, 1)))

        def act(p, t, nm=nm, go=go):
            if motion:
                z_ = motion(t) * up
                p.move(nm, *(F.y * min(z_, go)))
                return
            # strains, is winched up in two heaves, hangs, and drops home
            strain = 0.012 * abs(math.sin(lin(t, 0.0, 0.14) * TAU))
            k = 0.45 * snap(t, 0.12, 0.22, 2) + 0.55 * overshoot(lin(t, 0.22, 0.36), 1.2)
            k = k * (1 - fall(t, 0.68, 0.84, 2.2))
            reb = 0.03 * abs(bounce(t, 0.84, 1.0, 1.5))
            # the upper half leads so that the lower never shows doubled
            kk = k if go == up else min(1.0, k * up / go) if k < 1 else k
            p.move(nm, *(F.y * (go * kk + strain + reb) + F.x * 0.006 * rattle(t, 0.84, 1.0, 3)))
        K.act(act, False if motion else None)
    return name


def rsq(h, cut, n=1):
    """A square of half size h with corners rounded over `cut`."""
    if n <= 1:
        return rect(2 * h, 2 * h, cut)
    pts = []
    for k, (sx, sy) in enumerate(((1, -1), (1, 1), (-1, 1), (-1, -1))):
        c = np.array([sx * (h - cut), sy * (h - cut)])
        for j in range(n + 1):
            a = math.radians(-90 + 90 * k + 90 * j / n)
            pts.append(c + cut * np.array([math.cos(a), math.sin(a)]))
    return np.array(pts)


# ---------------------------------------------------------------- the chapel
def lancet(w, h, n=4, y0=0.0, sharp=1.0):
    """Outline of a pointed window, counter-clockwise from the bottom left.
    sharp = 1 is equilateral."""
    r = w / 2
    R = w * (0.5 + 0.5 * sharp) if sharp > 0 else r
    R = max(R, r)
    rise = math.sqrt(R * R - (R - r) ** 2)
    sp = h - rise
    cx = r - R
    a1 = math.acos((R - r) / R)
    right = [(cx + R * math.cos(a1 * i / n), sp + R * math.sin(a1 * i / n)) for i in range(n + 1)]
    right[-1] = (0.0, h)
    left = [(-x, y) for x, y in right[-2::-1]]
    return np.array([(-r, y0), (r, y0)] + right + left)


def glass_painter(t, L):
    """Leaded stained glass in deep blue with a golden vine. L.q in the
    window's frame, L.h = (half width, height, _)."""
    w, h = L.h[:, 0], L.h[:, 1]
    x, y = L.q[:, 0] / w, L.q[:, 1] / w
    H = h / w
    # diamond quarries
    a, b = (x + y) * 1.6, (x - y) * 1.6
    ia, ib = np.floor(a), np.floor(b)
    fa, fb = a - ia, b - ib
    r = hsh(ia, ib, L.r * 40)
    lead = 1 - sstep(0.04, 0.12, np.minimum(np.minimum(fa, 1 - fa), np.minimum(fb, 1 - fb)))
    v = 0.35 + 0.4 * r + 0.25 * (1 - np.abs(x)) - 0.1
    c = ramp3(("#0a1a6a", "#1434a8", "#1e58d0", "#3a86e8", "#78b8f4"), v)
    c = over(c, "#0c1440", lead * 0.7)
    # golden tracery
    ax = np.abs(x)
    cy = H - 1.25
    ring_ = np.abs(np.hypot(x, y - cy) - 0.42) - 0.09
    stem = np.maximum(ax - 0.08, y - cy + 0.4)
    per = 1.5
    yy = (y % per) - per / 2
    leaf = np.abs(np.hypot(ax - 0.0, yy) - 0.62) - 0.08
    leaf = np.maximum(leaf, y - cy + 0.5)
    gem = np.hypot(x, y - cy) - 0.2
    g = np.minimum.reduce([ring_, stem, leaf])
    c = over(c, "#c88a18", 1 - sstep(-0.03, 0.05, g))
    c = over(c, "#d03a20", 1 - sstep(-0.03, 0.05, gem))
    c = over(c, "#d8a020", (1 - sstep(-0.03, 0.05, np.hypot(x, yy) - 0.16)) * (y < cy - 0.6))
    return c * (0.75 + 0.25 * sstep(1.0, 0.7, ax))[:, None]


def stained(K, F, x, y, w, h, fr=0.03, d=0.03, mat="gold", n=3, sill=True, sharp=0.8, cheap=False):
    """A pointed stained glass window standing on (x, y) of face F."""
    I = lancet(w, h, n, 0, sharp)
    F.add(K("glass"), flatpoly(I, 0.006), x, y, h=(w / 2, h, 0.01))
    O = lancet(w + 2 * fr, h + fr * 1.3, n, 0, sharp)
    b = K(mat)
    F.add(b, ring_frame(np.vstack([O[1:], O[:1]]), np.vstack([I[1:], I[:1]]), d, 0.0, -0.004, closed=False, inside=not cheap), x, y)
    if sill:
        boss(b, F, x, y - fr * 0.4, w + fr * 3, fr * 0.9, d + 0.012, -0.004, 0.006, deep=False)


def sunrays(r0, r1, r2, n=12, th=0.02, w=0.5, both=False):
    """Faceted rays of a sun in local xy, ridged toward +z."""
    G = Faces()
    for i in range(n):
        a = i * TAU / n
        L = r1 if i % 2 == 0 else r2
        d = V(math.sin(a), math.cos(a), 0); s = V(math.cos(a), -math.sin(a), 0)
        hw = r0 * math.pi / n * w * 1.6
        b0, b1, tip = d * r0 * 0.85 + s * hw, d * r0 * 0.85 - s * hw, d * L
        for sg in ((1, -1) if both else (1,)):
            m = d * r0 * 1.05 + V(0, 0, th * sg)
            quad(G, [b0, tip, m], out=V(0, 0, sg) + s * 0.3)
            quad(G, [tip, b1, m], out=V(0, 0, sg) - s * 0.3)
    return G.mesh()


def sun_mark(x, y):
    """Emblem: a sun with eight rays."""
    a = np.arctan2(x, y); r = np.hypot(x, y)
    k = a / TAU * 8
    i = np.round(k); f = (k - i) * TAU / 8
    al, ac = r * np.cos(f), np.abs(r * np.sin(f))
    L = np.where(i.astype(int) % 2 == 0, 1.05, 0.75)
    ray = np.maximum(ac - 0.2 * np.clip((L - al) / (L - 0.3), 0, 1.2), al - L)
    return np.minimum(np.maximum(ray, 0.42 - r), r - 0.32)


def wing(batch, F, side, s=1.0, n=8, cov=None):
    """A raised heraldic wing rooted at the origin of face F, spreading
    toward side * x and sweeping upward."""
    arm = spline([(0, 0.0), (0.07, 0.02), (0.1, 0.1), (0.13, 0.17), (0.2, 0.22), (0.28, 0.27)], 40)

    def at(u):
        return arm[int(round(min(max(u, 0), 1) * 39))]

    def feather_dir(u):
        a = math.radians(np.interp(u, [0, 0.25, 0.5, 0.75, 1.0], [-55, -25, 0, 22, 42]))
        return np.array([math.cos(a), math.sin(a)])
    reach = lambda u: np.interp(u, [0, 0.25, 0.5, 0.8, 1.0], [0.12, 0.19, 0.24, 0.25, 0.2])

    def layer(n, k, z0, th, u1=1.0, tone=0.0, tgt=batch, back=True):
        cols = []
        for i in range(n):
            for f, e in ((0.0, 0.86), (0.5, 1.0)):
                cols.append(((i + f) / n * u1, e, f))
        cols.append((u1, 0.86, 1.0))
        rows = (0.0, 0.55, 1.0)
        grids, ms = [], []
        for sg in (1, -1):
            P, U = [], []
            for v in rows:
                pr, ur = [], []
                for (u, e, f) in cols:
                    d = feather_dir(u)
                    L = reach(u) * k * lerp(1.0, e, v)
                    q = at(u) + d * L * v + np.array([-d[1], d[0]]) * 0.025 * v * v
                    ridge = 1.0 if f == 0.5 else 0.5
                    b = th * (1 - 0.75 * v) * (1 - 0.4 * u) * ridge + 0.003
                    pr.append((side * q[0] * s, q[1] * s, (z0 + sg * b) * s)); ur.append((u / u1 * n, v))
                P.append(pr); U.append(ur)
            grids.append(np.array(P))
            if sg > 0 or back:
                ms.append(sheetm(P, U, (0, 0, sg), smooth=False))
        A, B = grids
        if back:
            ms.append(sheetm([A[0], B[0]], [[(c[0] / u1 * n, 0.05) for c in cols]] * 2, (-side, 0.5, 0), smooth=False))
        ms.append(sheetm([A[2], B[2] - [0, 0, 0 if back else 0.01]], [[(c[0] / u1 * n, 1.0) for c in cols]] * 2, (side, 0, 0), smooth=False))
        F.add(tgt, join(ms), k=(tone,))
    layer(n, 1.0, 0.0, 0.034)
    layer(n - 2, 0.52, 0.024, 0.02, 0.85, 0.1, cov or batch, back=False)
    pts = [V(side * at(u)[0] * s, at(u)[1] * s, 0.014 * s) for u in np.linspace(0, 1, 7)]
    m = sweep(pts, ngon(5, 1.0), np.array([0.045, 0.048, 0.046, 0.042, 0.036, 0.026, 0.01]) * s, smooth=True)
    m.uv = np.column_stack([np.full(len(m.v), 0.5), np.full(len(m.v), 0.75)])
    F.add(cov or batch, m, k=(0.12,))


def wing_painter(pal):
    def paint(t, L):
        f = L.a - np.floor(L.a); u = L.b
        i = np.floor(L.a)
        e = np.abs(f - 0.5) * 2
        v = 0.55 + 0.3 * u + (hsh(i, 3.0) - 0.5) * 0.08 + L.k[:, 0] + 0.1 * t.n[:, 2]
        v = v - 0.4 * sstep(0.7, 1.0, e) * sstep(0.1, 0.4, u) + 0.08 * (1 - sstep(0.0, 0.15, e)) - 0.1 * (f - 0.5)
        v = v - 0.2 * (1 - sstep(0.0, 0.3, u))
        return ramp3(pal, v)
    return paint


# ---------------------------------------------------------------- crew
class Skin:
    """Pieces for several bones in one part, each painted in its own frame
    by paint(q, n, uv) or a flat colour."""

    def __init__(self, gloss=0.12, metal=0.0, glow=0.0, texel=1.6, ao=0.5):
        self.fin, self.texel, self.ao = dict(gloss=gloss, metal=metal, glow=glow), texel, ao
        self.ms, self.ws, self.ps, self.fr = [], [], [], []

    def add(self, m, bone, paint, M=None, o=(0, 0, 0), s=1.0):
        R = np.eye(3) if M is None else np.asarray(M, float)
        o = V(o)
        m = m.copy(); m.normals()
        out = m.xf(R, o, s)
        i = len(self.ms)
        out.uv = np.column_stack([i * 64.0 + 32 + np.clip(m.uv[:, 0], -30, 30), m.uv[:, 1]])
        self.ms.append(out); self.ws.append(bone); self.ps.append(paint); self.fr.append((R, o, s))
        return out

    def tris(self):
        return sum(len(m.f) for m in self.ms)

    def paint(self, t):
        idx = np.clip(np.floor(t.u / 64.0).astype(int), 0, len(self.ms) - 1)
        c = np.zeros((len(idx), 3))
        for i in np.unique(idx):
            s = idx == i
            R, o, k = self.fr[i]
            p = self.ps[i]
            if callable(p):
                c[s] = p(((t.p[s] - o) @ R) / k, t.n[s] @ R, np.column_stack([t.u[s] - i * 64.0 - 32, t.v[s]]))
            else:
                c[s] = rgb(p)
        return c

    def emit(self, model):
        if not self.ms:
            return
        names = sorted({w for w in self.ws})
        W = {k: np.concatenate([np.full(len(m.v), 1.0 if w == k else 0.0) for w, m in zip(self.ws, self.ms)]) for k in names}
        model.add(join(self.ms), lambda P: W, painted(self.paint, **self.fin), texel=self.texel, ao=self.ao)


def stuff(c, amt=0.35, f=30.0, folds=0.0, seed=0):
    """Soft painted cloth, skin or metal."""
    c = rgb(c)
    dark = c * [0.55, 0.5, 0.62]
    light = np.minimum(1, c * [1.3, 1.25, 1.12] + 0.05)

    def fn(q, n, uv=None, k=0.0):
        v = (noise(q, f, seed) - 0.5) * amt * 1.5 + 0.4 * n[:, 2] + k
        if folds:
            v = v + (noise(q * [1, 1, 0.25], f * 1.3, seed + 3) - 0.5) * 2.4 * folds
        v = np.clip(v, -1, 1)[:, None]
        return np.where(v < 0, c + (dark - c) * -v, c + (light - c) * v)
    return fn


def rings(spec, seg=8, ph=0.0, cap0=False, cap1=False, arc=None):
    """Smooth body through elliptical rings (rx, ry, z[, y, x]) bottom to
    top. Angle 0 is the front. uv = (turns, z)."""
    full = arc is None
    A = np.radians(ph + (np.arange(seg + 1) * 360 / seg if full else np.linspace(arc[0], arc[1], seg + 1)))
    P, U = [], []
    for r in spec:
        rx, ry, z = r[:3]
        y = r[3] if len(r) > 3 else 0.0
        x = r[4] if len(r) > 4 else 0.0
        P.append([(x + rx * math.sin(a), y + ry * math.cos(a), z) for a in A])
        U.append([(a / TAU, z) for a in A])
    P = np.array(P)
    ctr = np.array([[(r[4] if len(r) > 4 else 0), (r[3] if len(r) > 3 else 0), r[2]] for r in spec])
    mid = ctr.mean(0)
    m = sheetm(P, U, lambda c: (c - mid) * [1, 1, 0.3])
    ms = [m]
    for on, i, sg in ((cap0, 0, -1), (cap1, -1, 1)):
        if on and full:
            G = Faces()
            cc = ctr[i] + V(0, 0, on if not isinstance(on, bool) else 0)
            for j in range(seg):
                quad(G, [cc, P[i, j], P[i, j + 1]], out=V(0, 0, sg), U=[(0, cc[2]), U[i][j], U[i][j + 1]])
            ms.append(G.mesh())
    return join(ms)


def ball_(r, seg=6, n=4, lo=-90, hi=90):
    r = np.broadcast_to(V(r) if np.ndim(r) else np.full(3, r), (3,))
    spec = []
    for e in np.radians(np.linspace(lo, hi, n + 1)):
        k = max(math.cos(e), 0.0)
        spec.append((r[0] * k, r[1] * k, r[2] * math.sin(e)))
    return rings(spec, seg)


def limb_(pts, radii, seg=5, cap0=False, cap1=False):
    """A limb through points; uv = (around, along 0..1)."""
    pts = np.asarray(pts, float)
    m = sweep(pts, ngon(seg, 1.0, 90), radii, caps=(cap0, cap1), smooth=True, up=(0, 1, 0) if abs(norm(pts[-1] - pts[0])[1]) < 0.9 else (1, 0, 0))
    L = np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()
    capm = m.uv[:, 1] > 50
    m.uv = np.column_stack([m.uv[:, 0] / TAU, np.where(capm, 1.0, m.uv[:, 1] / L)])
    return m


def basis(fwd, up):
    """Frame with y along fwd and z toward up."""
    y = norm(fwd)
    x = np.cross(y, up)
    if np.linalg.norm(x) < 1e-5:
        x = np.cross(y, (1, 0, 0) if abs(y[0]) < 0.9 else (0, 1, 0))
    x = norm(x)
    return np.stack([x, y, np.cross(x, y)], 1)


def arcR(a, b):
    from .geo import between
    return between(a, b)


OUTFITS = {
    "recruit": dict(skin="#e8a878", hair="#7a4420", tunic="#2a56c0", under="#7c808c", trim="#e8b440", legs="#6a4a30", boot="#5e3a20",
                    sleeve="#80848e", hand="#8a5a34", belt="#6a4024", helm="kettle", metal="#7a808c", beard=None),
    "guard": dict(skin="#e0a070", hair="#5a3418", tunic="#2448b4", under="#6e7280", trim="#ecb840", legs="#5e6270", boot="#4a3a30",
                  sleeve="#7a7e8a", hand="#6a4a30", belt="#5a3620", helm="nasal", metal="#80868f", beard=None, pads="#80868f"),
    "ringer": dict(skin="#eab088", hair="#b8602a", tunic="#c08a48", under="#2c58c0", trim="#2c58c0", legs="#5a4634", boot="#4e3220",
                   sleeve="#e4d4b4", hand="#eab088", belt="#5a3620", helm="hair", metal="#9a9ea8", beard=None),
    "paladin": dict(skin="#d89a6c", hair="#c89a48", tunic="#ece4d0", under="#8e909c", trim="#e8a828", legs="#8a8c98", boot="#c8c0b0",
                    sleeve="#9a9ca8", hand="#7a6a58", belt="#6a4428", helm="winged", metal="#d4d0c8", beard=None, pads="#e8a828", cape="#2a50b8", gilt=True),
    "acolyte": dict(skin="#eab088", hair="#7a4a24", tunic="#e8dec8", under="#e8dec8", trim="#e8a828", legs="#8a7a68", boot="#6a5040",
                    sleeve="#e8dec8", hand="#eab088", belt="#d8a030", helm="hair", metal="#e0a830", beard=None, robe=True, stole="#2a50b8"),
    "berserker": dict(skin="#d89a6c", hair="#b85a1e", tunic="#7a4c2a", under="#d89a6c", trim="#5e7a34", legs="#5a4030", boot="#4a3020",
                      sleeve="#d89a6c", hand="#d89a6c", belt="#3e2818", helm="horns", metal="#6a6c74", beard="#c8641e", fur="#8a6440", bare=True),
    "drummer": dict(skin="#c88c5c", hair="#3a2418", tunic="#9a2a20", under="#c88c5c", trim="#d8b070", legs="#4a3a2c", boot="#3e2a1c",
                    sleeve="#c88c5c", hand="#c88c5c", belt="#3e2818", helm="topknot", metal="#8a8c94", beard="#3a2418", fur="#b09a78", bare=True, paint="#2a5ab0"),
}


def plate(c, amt=0.25):
    """Painted metal for small figures: bright crown, dark underside."""
    c = rgb(c)
    dark = c * [0.5, 0.5, 0.62]
    light = np.minimum(1, c * 1.25 + 0.05)

    def fn(q, n, uv=None, k=0.0):
        v = np.clip(0.6 * n[:, 2] - 0.2 + k + (noise(q, 35, 2) - 0.5) * amt * 2, -1, 1)[:, None]
        return np.where(v < 0, c + (dark - c) * -v, c + (light - c) * v)
    return fn


class Man:
    """A chunky little soldier. Built 0.5 tall in its own frame (feet at the
    origin, facing +y, right hand at +x) and scaled by `h`.

    R, L: where the hands rest, in the 0.5 frame.
    Poses are dicts; see `apply`."""

    SH = {"R": V(0.105, 0.0, 0.26), "L": V(-0.105, 0.0, 0.26)}
    HIP = V(0, 0, 0.1)
    NECK = V(0, 0, 0.3)
    HEAD = V(0, 0.008, 0.385)

    def __init__(self, K, name, kind, at, face=(0, 1), h=0.46, R=(0.15, 0.06, 0.17), L=(-0.15, 0.06, 0.17), parent="root",
                 ride=None, bulk=1.0, give=0.05, **over_):
        self.give = give
        self.K, self.n, self.kind = K, name, kind
        self.o = dict(OUTFITS[kind], **over_)
        self.at, self.s = V(at), h / 0.5
        f = norm(V(face[0], face[1], 0))
        self.M = np.stack([np.cross(f, UP), f, UP], 1)
        self.bulk = bulk
        self.parent = parent
        self.b = self._bone("b", parent, self.HIP)
        if ride is not None or parent == "root":
            K.T.rides[self.b] = V(ride) if ride is not None else self.at
        self.hb = self._bone("h", self.b, self.NECK)
        self.sh = {k: v * [bulk, 1, 1] for k, v in self.SH.items()}
        self.hand = {"R": V(R), "L": V(L)}
        self.arm = {k: self._bone(k.lower(), self.b, self.sh[k]) for k in "RL"}
        self.grip, self.g0 = {}, {}
        self.rest = dict(lean=0.0, tilt=0.0, twist=0.0, move=V(0, 0, 0), nod=0.0, look=0.0, cock=0.0, R=self.hand["R"], L=self.hand["L"], size=1.0)
        self.idler = None
        self.build()

    def w(self, p):
        return self.at + self.M @ (V(p) * self.s)

    def loc(self, p):
        """model -> figure frame"""
        return (self.M.T @ (V(p) - self.at)) / self.s

    def _bone(self, k, parent, p):
        nm = f"{self.n}_{k}"
        self.K.T.bone(nm, parent, self.w(p))
        return nm

    def put(self, m, bone, paint, M=None, o=(0, 0, 0), metal=False, s=1.0):
        R = self.M if M is None else self.M @ M
        return self.K.skin("metal" if metal else "cloth").add(m, bone, paint, R, self.w(o), self.s * s)

    # ---- construction
    def build(self):
        o, b, k = self.o, self.b, self.bulk
        gilt = o.get("gilt", False)
        bare = o.get("bare", False)
        # legs
        boot, legs = rgb(o["boot"]), rgb(o["legs"])
        if not o.get("robe"):
            def lp(q, n, uv):
                z = q[:, 2]
                c = boot * (0.7 + 0.5 * sstep(0, 0.08, z))[:, None]
                c = over(c, boot * 1.35 + 0.03, (1 - sstep(0.008, 0.014, np.abs(z - 0.072))))
                return np.where((z < 0.085)[:, None], c, legs * 0.8)
            for sd in (-1, 1):
                m = rings([(0.046, 0.068, 0.0, 0.02), (0.043, 0.05, 0.055, 0.006), (0.04, 0.042, 0.14)], 5, 0)
                self.put(m, b, lp, rotm(0, 0, -sd * 12), (sd * 0.06 * k, -sd * 0.012, 0), metal=gilt)
        # torso
        tun, und, trim, belt = stuff(o["tunic"], folds=0.5), stuff(o["under"]), rgb(o["trim"]), rgb(o["belt"])
        hem = 0.015 if o.get("robe") else 0.095
        stole = o.get("stole")
        mail = not bare and not o.get("robe") and self.kind != "ringer"

        def tp(q, n, uv):
            x, y, z = q[:, 0], q[:, 1], q[:, 2]
            a = np.abs(np.arctan2(x, y))
            c = tun(q, n, uv, (z - 0.2) * 3)
            side = sstep(0.95, 1.05, a) * (1 - sstep(2.1, 2.2, a))
            if bare:
                c = np.where((z > 0.19)[:, None], und(q, n, uv), c)
                d = np.abs((x * 0.9 - (z - 0.25)) * 0.75)
                c = over(c, belt, (1 - sstep(0.014, 0.02, d)) * (z > 0.19))
                c = over(c, trim, (1 - sstep(0.35, 0.45, a)) * (z < 0.17))
            elif o.get("robe"):
                c = over(c, stole, (1 - sstep(0.013, 0.019, np.abs(np.abs(x) - 0.036))) * (y > 0))
                c = over(c, stole, sstep(0.27, 0.28, z))
            else:
                u = und(q, n, uv)
                if mail:
                    u = u * (0.85 + 0.25 * (np.sin(z * 420 + np.sin(a * 30)) > 0))[:, None]
                c = over(c, u, side)
                c = over(c, trim, (1 - sstep(0.07, 0.13, np.minimum(np.abs(a - 0.95), np.abs(a - 2.2)))) * 0.95)
                c = over(c, trim, sstep(0.288, 0.296, z) * 0.9)
                if gilt:
                    e = sun_mark(x / 0.042, (z - 0.242) / 0.042)
                    c = over(c, trim, (1 - sstep(-0.05, 0.1, e)) * (y > 0))
                elif self.kind == "guard":
                    ch = np.maximum(np.abs(x) - 0.012, np.abs(z - 0.243) - 0.034)
                    ch = np.minimum(ch, np.maximum(np.abs(x) - 0.034, np.abs(z - 0.252) - 0.011))
                    c = over(c, trim, (1 - sstep(0, 0.005, ch)) * (y > 0))
            c = over(c, trim, 1 - sstep(0.014, 0.022, z - hem))
            c = over(c, belt, 1 - sstep(0.014, 0.019, np.abs(z - 0.185)))
            c = over(c, "#e8c050", (1 - sstep(0.017, 0.022, np.maximum(np.abs(x), np.abs(z - 0.185)))) * (y > 0))
            return c
        fl = 0.13 if o.get("robe") else 0.115
        self.put(rings([(fl * k, fl * 0.85 * k, hem), (0.088 * k, 0.074 * k, 0.185), (0.108 * k, 0.084 * k, 0.255), (0.06, 0.055, 0.315)], 8, 22.5), b, tp)
        if o.get("fur"):
            fp = stuff(o["fur"], 0.8, 60, 1.0)
            m = rings([(0.15 * k, 0.118 * k, 0.24), (0.125 * k, 0.1 * k, 0.29), (0.065, 0.06, 0.325)], 10, 18)
            ang = np.arctan2(m.v[:, 0], m.v[:, 1])
            low = m.v[:, 2] < 0.245
            m.v[low, 2] -= 0.04 * (np.round(ang[low] / TAU * 10 - 0.5) % 2)
            self.put(m, b, lambda q, n, uv: fp(q, n, uv, (q[:, 2] - 0.26) * 8))
        if o.get("cape"):
            cp = stuff(o["cape"], folds=0.8)
            P = [[(sx * wd * k, -0.075 - 0.05 * v - 0.02 * (1 - abs(sx)), 0.29 - 0.22 * v) for sx in (-1, -0.33, 0.33, 1)] for v, wd in ((0, 0.085), (0.5, 0.115), (1, 0.135))]
            self.put(sheetm(P, None, (0, -1, 0)), b, lambda q, n, uv: over(cp(q, n, uv), trim, sstep(0.86, 0.9, uv[:, 1])))
        # arms
        sl, hd = stuff(o["sleeve"]), stuff(o["hand"])
        cuff = rgb(o["belt"]) if bare else trim

        def ap(q, n, uv):
            v = uv[:, 1]
            c = sl(q, n, uv)
            c = over(c, cuff, (1 - sstep(0.07, 0.11, np.abs(v - 0.66))) * (1.0 if bare or gilt or o.get("robe") else 0.0))
            return np.where((v > 0.78)[:, None], hd(q, n, uv), c)
        for sd in "RL":
            a, e = self.sh[sd], self.hand[sd]
            d = norm(e - a)
            r = 0.04 * (1.12 if bare else 1.0)
            m = limb_([a - d * 0.03, lerp(a, e, 0.75), e + d * 0.008, e + d * 0.042], [r, r * 0.9, r * 1.2, r * 0.55], 5)
            # remap so the fist starts at 0.78 whatever the length
            Ln = np.linalg.norm(e - a) + 0.072
            f0 = (np.linalg.norm(e - a) * 0.75 + 0.03) / Ln
            vv = m.uv[:, 1]
            m.uv[:, 1] = np.where(vv < f0, vv / f0 * 0.78, 0.78 + (vv - f0) / (1 - f0) * 0.22)
            self.put(m, self.arm[sd], ap, metal=gilt)
            if o.get("pads"):
                pc = plate(o["pads"])
                self.put(ball_((0.064, 0.062, 0.052), 6, 2, -15, 90), b, lambda q, n, uv, pc=pc: over(pc(q, n, uv, 0.1), pc(q, n, uv, -0.8), 1 - sstep(-0.008, 0.0, q[:, 2])),
                         rotm(0, 25 if sd == "R" else -25, 0), a + V(0, 0, 0.008), metal=True)
        self.head()

    def head(self):
        o, hb = self.o, self.hb
        c = self.HEAD
        r = V(0.086, 0.08, 0.082)
        hs = 1.12
        put0 = self.put
        put = lambda m, bone, paint, M=None, o=(0, 0, 0), metal=False: put0(m, bone, paint, M, c + (V(o) - c) * hs, metal, hs)
        skin, hair = rgb(o["skin"]), rgb(o["hair"])
        helm = o["helm"]
        beard = o.get("beard")
        warpaint = o.get("paint")
        angry = self.kind in ("berserker", "drummer", "guard", "paladin")

        def face(q, n, uv):
            x, y, z = q[:, 0] / r[0], q[:, 1] / r[1], q[:, 2] / r[2]
            ax = np.abs(x)
            col_ = skin * (0.85 + 0.2 * sstep(-0.9, 0.2, z))[:, None]
            front = sstep(0.2, 0.4, y)
            col_ = over(col_, "#e06850", (1 - sstep(0.1, 0.3, np.hypot(ax - 0.6, z + 0.36))) * 0.4 * front)
            if warpaint:
                col_ = over(col_, warpaint, (1 - sstep(0.12, 0.18, np.abs(z + 0.08))) * front * 0.85)
            col_ = over(col_, skin * [0.82, 0.64, 0.56], (1 - sstep(0.08, 0.16, np.hypot(x, (z + 0.3) * 1.2))) * front * 0.8)
            col_ = over(col_, "#fbf4e6", (1 - sstep(0.9, 1.15, np.hypot((ax - 0.37) / 0.18, (z + 0.1) / 0.2))) * front)
            col_ = over(col_, "#1c120c", (1 - sstep(0.8, 1.1, np.hypot((ax - 0.35) / 0.12, (z + 0.11) / 0.17))) * front)
            col_ = over(col_, "#ffffff", (1 - sstep(0.03, 0.06, np.hypot(x - np.sign(x) * 0.35 - 0.04, z + 0.05))) * front * 0.9)
            bz = 0.17 + (ax - 0.37) * (0.55 if angry else -0.15)
            col_ = over(col_, hair * 0.5, (1 - sstep(0.06, 0.11, np.abs(z - bz))) * (1 - sstep(0.2, 0.27, np.abs(ax - 0.38))) * front)
            if beard:
                bm = sstep(-0.3, -0.4, z - 0.6 * np.maximum(ax - 0.3, 0)) * sstep(-0.2, 0.1, y)
                col_ = over(col_, rgb(beard) * (0.8 + 0.4 * noise(q * [1, 1, 0.3], 90, 2))[:, None], bm)
            col_ = over(col_, "#6a2418", (1 - sstep(0.05, 0.1, np.abs(z + 0.56 + (ax * 0.4 if angry else -ax * 0.5)))) * (1 - sstep(0.16, 0.24, ax)) * front)
            hl = np.where(y > 0.3, 0.42 + 0.08 * np.sin(x * 10), lerp(-0.6, 0.4, sstep(-0.5, 0.3, y)))
            col_ = over(col_, hair * (0.8 + 0.4 * noise(q * [1, 1, 0.4], 70, 1))[:, None], sstep(hl, hl + 0.08, z))
            if helm in ("nasal", "winged"):
                # a coif of mail, or plate, framing the face
                coif = np.maximum(1 - sstep(0.25, 0.35, y), sstep(0.68, 0.76, ax))
                if helm == "winged":
                    cc = rgb(o["metal"]) * (0.75 + 0.25 * sstep(-0.8, 0.3, z))[:, None]
                    cc = over(cc, "#d89a28", 1 - sstep(0.05, 0.12, np.abs(y - 0.25)))
                else:
                    cc = rgb("#6a6e7a") * (0.75 + 0.3 * (np.sin(z * 40 + np.sin(x * 25 + y * 25)) > 0) + 0.1 * z)[:, None]
                col_ = over(col_, cc, coif)
            return col_
        put(ball_(r, 8, 4), hb, face, None, c)
        met = plate(o["metal"])
        gold_ = plate("#e0a028")
        if beard:
            ln = 0.1
            bp = stuff(beard, 0.7, 70, 1.0)
            put(rings([(0.0, 0.0, -0.07 - ln, 0.07), (0.04, 0.03, -0.1, 0.062), (0.07, 0.04, -0.062, 0.045), (0.07, 0.03, -0.035, 0.045)], 6), hb, bp, None, c)
        tilt = rotm(-10)
        if helm == "kettle":
            def kp(q, n, uv):
                rr = np.hypot(q[:, 0], q[:, 1])
                a = np.arctan2(q[:, 0], q[:, 1]) / TAU * 10
                cc = met(q, n, uv)
                cc = np.where((rr > 0.09)[:, None], met(q, n, uv, -0.35), cc)
                cc = over(cc, met(q, n, uv, -0.7), (1 - sstep(0.008, 0.012, np.abs(q[:, 2] - 0.052))) * (rr < 0.092))
                return over(cc, met(q, n, uv, 0.8), (1 - sstep(0.15, 0.25, np.abs(a - np.round(a)))) * (np.abs(q[:, 2] - 0.052) < 0.006))
            put(rings([(0.11, 0.11, 0.026), (0.09, 0.088, 0.04), (0.08, 0.078, 0.08), (0.046, 0.045, 0.106), (0.0, 0.0, 0.113)], 8, 22.5), hb, kp, tilt, c, metal=True)
        elif helm in ("nasal", "horns", "winged"):
            def hp(q, n, uv):
                cc = met(q, n, uv, 0.05)
                band_ = 1 - sstep(0.011, 0.016, np.abs(q[:, 2] - 0.042))
                if helm == "winged":
                    band_ = np.maximum(band_, 1 - sstep(0.01, 0.015, np.abs(q[:, 0])))
                    return over(cc, gold_(q, n), band_)
                return over(cc, met(q, n, uv, -0.6), band_)
            tipz = 0.135 if helm == "nasal" else 0.112
            put(rings([(0.097, 0.094, 0.028), (0.094, 0.091, 0.058), (0.072, 0.07, 0.094), (0, 0, tipz)], 8, 22.5), hb, hp, tilt, c, metal=True)
            if helm == "winged":
                # cheek guards
                for sd in (-1, 1):
                    G = Faces()
                    P = [V(sd * 0.088, 0.035, 0.04), V(sd * 0.094, -0.03, 0.03), V(sd * 0.086, -0.02, -0.05), V(sd * 0.07, 0.04, -0.07), V(sd * 0.082, 0.05, -0.02)]
                    quad(G, P, out=V(sd, 0.2, 0))
                    put(G.mesh(), hb, lambda q, n, uv: over(met(q, n, uv, -0.2), gold_(q, n), 1 - sstep(-0.05, -0.04, q[:, 2] + q[:, 1] * 0.3)), None, c, metal=True)
            if helm == "horns":
                bone_ = lambda q, n, uv: ramp3(("#8a7458", "#d8c8a4", "#f4ecd8"), uv[:, 1] * 1.1)
                for sd in (-1, 1):
                    put(limb_([(sd * 0.07, 0, 0.06), (sd * 0.135, 0.0, 0.07), (sd * 0.17, 0.02, 0.125), (sd * 0.155, 0.04, 0.19)], [0.032, 0.027, 0.017, 0.0], 5), hb, bone_, None, c)
            if helm == "winged":
                wp = stuff("#f6f2e8", 0.3)
                for sd in (-1, 1):
                    G = Faces()
                    pts = [V(0, 0.03, 0.02), V(0, -0.03, 0.03), V(0, -0.09, 0.06), V(0, -0.075, 0.09), V(0, -0.11, 0.12), V(0, -0.08, 0.14), V(0, -0.07, 0.19), V(0, -0.01, 0.12)]
                    for i in range(1, len(pts) - 1):
                        quad(G, [pts[0], pts[i], pts[i + 1]], out=V(sd, 0, 0))
                    put(G.mesh(), hb, lambda q, n, uv: wp(q, n, uv, 0.3 - 0.5 * (np.sin(np.arctan2(q[:, 2], -q[:, 1]) * 14) > 0.6)), rotm(0, sd * 20, -sd * 40), c + V(sd * 0.08, 0, 0.01))
        elif helm == "topknot":
            hp = stuff(o["hair"], 0.6, 60, 1.0)
            put(limb_([(0, -0.01, 0.07), (0, -0.03, 0.13), (0, -0.09, 0.14), (0, -0.13, 0.07)], [0.025, 0.035, 0.03, 0.0], 5), hb, hp, None, c)
        elif helm == "hair":
            hp = stuff(o["hair"], 0.6, 60, 1.0)
            m = rings([(0.093, 0.09, 0.03, -0.006), (0.086, 0.084, 0.065, -0.004), (0.055, 0.055, 0.094, 0.0), (0, 0, 0.104, 0.005)], 8, 22.5)
            low = m.v[:, 2] < 0.035
            ang = np.arctan2(m.v[low, 0], m.v[low, 1])
            m.v[low, 2] -= 0.016 * (np.round(ang / TAU * 8 - 0.5) % 2) + 0.05 * np.clip(-np.cos(ang), 0, 1)
            put(m, hb, lambda q, n, uv: hp(q, n, uv, (q[:, 2] - 0.05) * 8), rotm(-14), c)

    # ---- things held
    def hold(self, sd, fwd, up=(0, 0, 1), own=True):
        """Take hold of a prop in hand sd. Props are built in a frame with
        +y along fwd and +z toward up, the fist at the origin. Returns a
        function put(mesh, paint, metal=False, M=None, o=0)."""
        B = basis(fwd, up)
        if own:
            nm = self._bone("g" + sd.lower(), self.arm[sd], self.hand[sd])
            self.grip[sd] = nm
            self.g0[sd] = B
            self.rest[sd + "f"], self.rest[sd + "u"] = B[:, 1].copy(), B[:, 2].copy()
        else:
            nm = self.arm[sd]

        def put(m, paint, metal=False, M=None, o=(0, 0, 0), glow=False):
            R = self.M @ B @ (np.eye(3) if M is None else M)
            kind = "glow" if glow else "metal" if metal else "cloth"
            return self.K.skin(kind).add(m, nm, paint, R, self.w(self.hand[sd] + B @ V(o)), self.s)
        put.bone = nm
        put.w = lambda p: self.w(self.hand[sd] + B @ V(p))
        return put

    # ---- posing
    def body(self, st):
        g = lambda k: st.get(k, self.rest[k])
        return rotm(g("lean"), g("tilt"), g("twist"))

    def apply(self, p, st):
        """st keys: lean (forward), tilt (to the right), twist (to the left)
        in degrees, move (figure units), nod (down), look (left), cock,
        R / L hand targets, Rf Ru / Lf Lu prop forward and up, size."""
        g = lambda k: st.get(k, self.rest[k])
        M = self.M
        tow = lambda R: M @ R @ M.T
        i = p.i(self.b)
        p.R[i] = tow(self.body(st))
        p.T[i] = M @ (V(g("move")) * self.s)
        p.S[i] = g("size")
        p.R[p.i(self.hb)] = tow(rotm(g("nod"), g("cock"), g("look")))
        for sd in "RL":
            r0 = self.hand[sd] - self.sh[sd]
            r1 = V(g(sd)) - self.sh[sd]
            A = arcR(r0, r1)
            # let the shoulder give a little to reach
            ext = np.clip(np.linalg.norm(r1) - np.linalg.norm(r0), -self.give, self.give)
            j = p.i(self.arm[sd])
            p.R[j] = tow(A)
            p.T[j] = M @ (norm(r1) * ext * self.s)
            if sd in self.grip:
                B = basis(g(sd + "f"), g(sd + "u"))
                p.R[p.i(self.grip[sd])] = tow(A.T @ B @ self.g0[sd].T)

    def reach(self, sd, target):
        """Where the hand really ends up for a target."""
        r0 = self.hand[sd] - self.sh[sd]; r1 = V(target) - self.sh[sd]
        ext = np.clip(np.linalg.norm(r1) - np.linalg.norm(r0), -self.give, self.give)
        return self.sh[sd] + norm(r1) * (np.linalg.norm(r0) + ext)

    def posed(self, st, q):
        """Model space position of body point q in pose st."""
        k = st.get("size", 1.0)
        return self.w(self.HIP + V(st.get("move", (0, 0, 0))) + self.body(st) @ (V(q) - self.HIP) * k)

    def unposed(self, st, P):
        """Body point that lands on model space point P in pose st."""
        k = st.get("size", 1.0)
        return self.HIP + self.body(st).T @ (self.loc(P) - self.HIP - V(st.get("move", (0, 0, 0)))) / k

    def tip(self, st, sd, q):
        """Model space position of point q of the prop held in hand sd."""
        g = lambda k: st.get(k, self.rest[k])
        return self.posed(st, self.reach(sd, g(sd)) + basis(g(sd + "f"), g(sd + "u")) @ V(q))

    def aim(self, st, sd, P, up=(0, 0, 1)):
        """Turn the prop in hand sd to point at model space point P."""
        g = lambda k: st.get(k, self.rest[k])
        st = dict(st)
        st[sd + "f"] = norm(self.unposed(st, P) - self.reach(sd, g(sd)))
        st[sd + "u"] = self.body(st).T @ V(up)
        return st

    def level(self, st, sd, f, up=(0, 0, 1)):
        """Point the prop along f given in the upright figure frame,
        whatever the body does."""
        B = self.body(st).T
        return dict(st, **{sd + "f": B @ norm(f), sd + "u": B @ V(up)})

    def idle(self, fn):
        """fn(t) -> pose dict."""
        self.idler = fn
        self.K.idle(lambda p, t: self.apply(p, fn(t)))

    def act(self, fn, a=0.12, b=0.85):
        """fn(t) -> pose dict, blended in over [0, a] and out over [b, 1]."""
        def run(p, t):
            base = dict(self.rest, **(self.idler(0.0) if self.idler else {}))
            w = seg(t, 0.0, a) * (1 - seg(t, b, 1.0))
            st = dict(self.rest, **fn(t))
            self.apply(p, blendst(base, st, w))
        self.K.act(run, at=False)
        self.K.T.carry.add(self.b)
        self.actor = lambda t: dict(self.rest, **fn(t))


def swapst(st):
    """The same pose mirrored left to right."""
    out = {}
    for k, v in st.items():
        if k[0] in "RL" and k[1:] in ("", "f", "u"):
            out[("L" if k[0] == "R" else "R") + k[1:]] = V(v) * [-1, 1, 1]
        elif k == "move":
            out[k] = V(v) * [-1, 1, 1]
        elif k in ("tilt", "twist", "look", "cock"):
            out[k] = -v
        else:
            out[k] = v
    return out


def blendst(A, B, w):
    out = {}
    for k in set(A) | set(B):
        a, b = A.get(k, B.get(k)), B.get(k, A.get(k))
        out[k] = lerp(np.asarray(a, float), np.asarray(b, float), w) if np.ndim(a) else a + (b - a) * w
    return out


def seq(t, *ks):
    """Interpolate pose dicts through (time, dict[, ease]) keys. Missing
    keys carry over from the key before. ease: 'e' smooth, 'i' accelerate,
    'o' decelerate, 'l' linear, 'b' overshoot."""
    full, cur = [], {}
    for k in ks:
        cur = dict(cur, **k[1])
        full.append((k[0], cur, k[2] if len(k) > 2 else "e"))
    # back fill keys first named later
    allk = {}
    for _, d, _ in full:
        for kk, v in d.items():
            allk.setdefault(kk, v)
    full = [(tt, dict(allk, **d), e) for tt, d, e in full]
    if t <= full[0][0]:
        return dict(full[0][1])
    for (t0, d0, _), (t1, d1, e) in zip(full, full[1:]):
        if t <= t1:
            u = (t - t0) / max(t1 - t0, 1e-9)
            w = {"e": ease(u), "i": u * u, "o": 1 - (1 - u) ** 3, "l": u, "b": overshoot(u, 1.6)}[e]
            return blendst(d0, d1, w)
    return dict(full[-1][1])


# props are built along +y in the grip frame; `along` turns a z-built mesh
Y_UP = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)   # z -> y


def haft(put, y0, y1, r=0.014, c="#8a5a30", seg=4):
    put(limb_([(0, y0, 0), (0, y1, 0)], [r, r], seg), stuff(c, 0.5))


def p_spear(put, back=0.2, fwd=0.36, r=0.016):
    haft(put, -back, fwd, r)
    m = blade_mesh(0.15, 0.042, 0.02).xf(axis_angle((0, 1, 0), 90))
    put(m, lambda q, n, uv: ramp3(STEEL, 0.55 + 0.3 * np.sign(q[:, 2]) + q[:, 1]), True, o=(0, fwd - 0.01, 0))
    put(limb_([(0, fwd - 0.05, 0), (0, fwd, 0)], [r * 1.5, r * 1.3], 4), stuff("#b02a24", 0.5))


def p_sword(put, L=0.26, w=0.032, hilt="#e0a830"):
    haft(put, -0.06, 0.04, 0.015, "#5a3620")
    put(cbox((0.018, 0.016, 0.07)), plate(hilt), True, o=(0, 0.045, 0))
    put(blade_mesh(L, w, 0.013).xf(axis_angle((0, 1, 0), 90)), lambda q, n, uv: ramp3(STEEL, 0.6 + 0.3 * np.sign(q[:, 2]) + 0.2 * q[:, 1] / L), True, o=(0, 0.05, 0))


def p_hammer(put, L=0.3, s=1.0):
    """A gilded war hammer, its head lying along the grip's z."""
    haft(put, -0.1, L, 0.018, "#5a3a24", 5)
    g = plate("#e8a824")
    hl, hw = 0.105 * s, 0.052 * s
    head = cbox((hw, hw * 1.05, hl), 0.014 * s, (), 0.5, edges=True)

    def paint(q, n, uv):
        z = np.abs(q[:, 2]) / hl
        c = g(q, n, uv, 0.15)
        c = over(c, plate("#c8c4bc")(q, n, uv, 0.1), 1 - sstep(0.3, 0.36, z))
        c = over(c, "#8a5410", 1 - sstep(0.04, 0.09, np.abs(z - 0.4)))
        return over(c, "#fff0a0", sstep(0.93, 0.98, z) * 0.5)
    put(head, paint, True, o=(0, L, 0))
    put(revolve([(0.028 * s, 0), (0, 0.06 * s)], 4, 45, flat=True), g, True, Y_UP, (0, L + hw, 0))
    put(limb_([(0, L - hw - 0.05, 0), (0, L - hw, 0)], [0.024, 0.03], 5), g, True)


def p_axe(put, L=0.26, s=1.0):
    haft(put, -0.08, L + 0.05, 0.017, "#7a4c28")
    o = np.array([(-0.03, -0.03), (0.04, -0.035), (0.1, -0.11), (0.14, -0.03), (0.135, 0.05), (0.1, 0.1), (0.04, 0.035), (-0.03, 0.03)]) * s
    # outline x -> grip z, outline y -> grip y
    m = prism(o, 0.024, 0.0, 0.0, back=True, z0=-0.012)
    mm = m.xf(np.array([[0, 0, 1], [0, 1, 0], [1, 0, 0]], float))
    put(mm, lambda q, n, uv: ramp3(STEEL, 0.38 + 0.6 * sstep(0.095 * s, 0.11 * s, q[:, 2] + 0.6 * np.abs(q[:, 1]) - 0.01) + 1.5 * q[:, 1]), True, o=(0, L - 0.02, 0))


def p_mallet(put, L=0.18):
    haft(put, -0.04, L, 0.013, "#7a4c28")
    put(ball_(0.042, 6, 3), stuff("#d8c8a8", 0.6, 60), o=(0, L, 0))


def p_shield(put, R=0.11, face="#2c58b8", rim="#e0b048", mark=None, off=(0, 0.04, 0)):
    """A round shield facing +y of the grip."""
    fc, rc = stuff(face, 0.4), rgb(rim)

    def paint(q, n, uv):
        r = np.hypot(q[:, 0], q[:, 1]) / R
        c = fc(q, n, uv, 0.2)
        if mark == "cross":
            c = over(c, rc, 1 - sstep(0.1, 0.16, np.minimum(np.abs(q[:, 0]), np.abs(q[:, 1])) / R))
        elif mark == "sun":
            c = over(c, rc, 1 - sstep(0, 0.1, sun_mark(q[:, 0] / R * 1.4, -q[:, 1] / R * 1.4)))
        elif mark == "planks":
            c = c * (1 - 0.35 * (1 - sstep(0.0, 0.08, np.abs(((q[:, 0] / R * 2 + 0.5) % 1) - 0.5))))[:, None]
        c = c * (1 - 0.3 * sstep(0.6, 0.8, r))[:, None]
        c = over(c, rc, sstep(0.78, 0.84, r))
        return np.where((n[:, 2] < -0.5)[:, None], rgb("#6a4a2e"), c)
    put(revolve([(0, -0.012), (R, -0.012), (R, 0.01), (0, 0.04)], 10, hard=50), paint, False, Y_UP, off)
    if mark != "sun":
        put(revolve([(R * 0.28, 0.03), (R * 0.2, 0.055), (0, 0.065)], 6), plate("#a0a4ac"), True, Y_UP, off)


HORN = np.array([(0, -0.07, 0.005), (0, 0.0, -0.01), (0, 0.07, -0.012), (0, 0.135, 0.008), (0, 0.185, 0.05)])


def p_horn(put, s=1.0):
    """A war horn from its mouthpiece behind the fist, belled toward +y."""
    pts = HORN * s
    m = limb_(pts, np.array([0.014, 0.02, 0.027, 0.037, 0.052]) * s, 7)

    def paint(q, n, uv):
        v = uv[:, 1]
        c = ramp3(("#7a5a38", "#d8c094", "#f6ead0"), 0.25 + v + 0.15 * n[:, 2])
        band_ = np.maximum(1 - sstep(0.04, 0.06, np.abs(v - 0.55)), np.maximum(sstep(0.88, 0.92, v), 1 - sstep(0.08, 0.12, v)))
        return over(c, "#e8a828", band_)
    put(m, paint)
    d = norm(pts[-1] - pts[-2])
    put(revolve([(0.05 * s, 0), (0, -0.05 * s)], 7), "#6a4424", False, frame(d), pts[-1] - d * 0.004)


def p_bell(put, s=1.0):
    """A hand bell, mouth toward +y."""
    haft(put, -0.05, 0.05, 0.015, "#6a4428")
    put(bell_mesh(0.06 * s, 0.1 * s, 8).xf(axis_angle((1, 0, 0), 180)), plate("#e8a824"), True, Y_UP, (0, 0.04, 0))


def bell_mesh(r, h, seg=10):
    """A bell hanging down from its crown at the origin."""
    pr = [(r * 0.2, -h * 0.75), (r * 0.9, -h), (r, -h * 0.97), (r * 0.72, -h * 0.7), (r * 0.6, -h * 0.3), (r * 0.42, -h * 0.06), (0, 0)]
    return revolve(pr, seg, hard=50)


# ---------------------------------------------------------------- effects
def sparks(K, name, at, n=8, R=0.22, t0=None, dur=0.25, pal=("#f0c040", "#f08a18", "#d04a08"), d=None, size=0.03, parent="root", ride=None, seed=1):
    """A burst of streaks flying out from `at`, in the plane facing d or
    all around."""
    t0 = K.hit if t0 is None else t0
    at = V(at)
    nm = K.hidden(name, at, parent, ride)
    rng = np.random.default_rng(seed)
    sk = K.skin("glow")
    F = facing(d) if d is not None else np.eye(3)
    paint = lambda q, n_, uv: ramp3(pal, uv[:, 1])
    for i in range(n):
        a = (i + rng.uniform(-0.3, 0.3)) * TAU / n
        if d is not None:
            v = F @ V(math.cos(a), math.sin(a), rng.uniform(0.0, 0.5))
        else:
            v = V(math.cos(a), math.sin(a), rng.uniform(-0.3, 0.9))
        v = norm(v)
        r1 = R * rng.uniform(0.7, 1.15); r0 = r1 * rng.uniform(0.45, 0.65)
        s1 = norm(np.cross(v, F[:, 2] if d is not None else UP)) * size * 0.5
        s2 = norm(np.cross(v, s1)) * size * 0.5
        mid = v * lerp(r0, r1, 0.6)
        G = Faces()
        for s_ in (s1, s2):
            G.poly([v * r0, mid + s_, v * r1, mid - s_], None, [(0, 0), (0, 0.5), (0, 1), (0, 0.5)])
        sk.add(G.mesh(), nm, paint, None, at)

    def act(p, t):
        u = lin(t, t0, t0 + dur)
        if 0 < u < 1:
            p.scale(nm, max(TINY, (0.35 + 0.85 * snap(u, 0, 0.6)) * (1 - fall(u, 0.55, 1.0))))
    K.act(act, at=False)
    return nm


def crescent(R, w, a0, a1, n=8, taper=True):
    """A flat band of radius R in local xy from angle a0 to a1 (degrees,
    0 = +y), thickest in the middle."""
    G = Faces()
    pts = []
    for i in range(n + 1):
        u = i / n
        a = math.radians(lerp(a0, a1, u))
        k = (math.sin(math.pi * u) ** 0.7 if taper else 1.0) * w
        d = V(math.sin(a), math.cos(a), 0)
        pts.append((d * (R - k), d * (R + k), u))
    for (p0, p1, u0), (q0, q1, u1) in zip(pts, pts[1:]):
        G.poly([p0, p1, q1, q0], V(0, 0, 1), [(u0, 0), (u0, 1), (u1, 1), (u1, 0)])
    return G.mesh()


def waves(K, name, at, d, n=2, R=0.16, go=0.3, t0=None, gap=0.1, dur=0.3, color="#f0c860", parent="root", ride=None, w=0.022, r0=0.4, arcs=3):
    """Broken rings of sound travelling out from `at` along d."""
    t0 = K.hit if t0 is None else t0
    at, d = V(at), norm(d)
    out = []
    for i in range(n):
        a = t0 + i * gap
        nm = K.hidden(f"{name}{i}", at, parent, ride)
        m = join([crescent(R, w, k * 360 / arcs + 12 + i * 40, (k + 1) * 360 / arcs - 12 + i * 40, 5) for k in range(arcs)])
        K.skin("glow").add(m, nm, color, facing(d), at)

        def act(p, t, nm=nm, a=a):
            u = lin(t, a, min(0.99, a + dur))
            if 0 < u < 1:
                p.scale(nm, max(TINY, (r0 + (1.2 - r0) * snap(u, 0, 1, 2)) * (1 - fall(u, 0.65, 1.0, 2))))
                p.move(nm, *(d * go * snap(u, 0, 1, 2)))
        K.act(act, at=False)
        out.append(nm)
    return out


def ripple(K, name, at, R=0.3, times=None, dur=0.3, color="#f0b040", w=0.03, rise=0.0, parent="root", ride=None, r0=0.3, seg_=16, arcs=0):
    """A ring of light spreading over the ground from `at` at each of
    `times`, which must not overlap."""
    times = times or [K.hit]
    at = V(at)
    nm = K.hidden(name, at, parent, ride)
    if arcs:
        m = join([crescent(R, w, i * 360 / arcs + 8, (i + 1) * 360 / arcs - 8, max(3, seg_ // arcs)) for i in range(arcs)])
    else:
        m = crescent(R, w, 0, 360, seg_, False)
    K.skin("glow").add(m, nm, color, axis_angle((1, 0, 0), 90), at)

    def act(p, t):
        for a in times:
            u = lin(t, a, min(0.99, a + dur))
            if 0 < u < 1:
                p.scale(nm, max(TINY, (r0 + (1 - r0) * snap(u, 0, 1, 2.5)) * (1 - fall(u, 0.7, 1.0, 2))))
                p.move(nm, z=rise * snap(u, 0, 1, 2))
                if arcs:
                    p.rot(nm, yaw=40 * u)
    K.act(act, at=False)
    return nm


def bits(K, name, at, n=7, R=0.25, t0=None, dur=0.4, color="#d8b060", size=0.03, up=0.15, seed=2, ride=None, d=(0, 0, 0)):
    """Chips or straw thrown out from `at` and falling."""
    t0 = K.hit if t0 is None else t0
    at = V(at)
    nm = K.hidden(name, at, "root", ride)
    rng = np.random.default_rng(seed)
    G = Faces()
    for i in range(n):
        a = (i + rng.uniform(0, 0.8)) * TAU / n
        c = V(math.cos(a), math.sin(a), rng.uniform(-0.4, 0.8)) * R * rng.uniform(0.6, 1.1)
        e1, e2 = norm(rng.normal(size=3)) * size, norm(rng.normal(size=3)) * size * 0.5
        G.poly([c - e1, c + e2, c + e1, c - e2])
    K.skin("cloth").add(G.mesh(), nm, stuff(color, 0.8, 50), None, at)

    def act(p, t):
        u = lin(t, t0, t0 + dur)
        if 0 < u < 1:
            p.scale(nm, max(TINY, (0.2 + 0.8 * snap(u, 0, 0.7, 2)) * (1 - fall(u, 0.75, 1.0))))
            p.move(nm, *(V(d) * u + UP * (up * 4 * u * (1 - u) - 0.1 * u)))
            p.rot(nm, 60 * u, 40 * u, 90 * u)
    K.act(act, at=False)
    return nm


def dummy(K, name, at, face=(0, 1), h=0.5):
    """A straw training dummy on a post. Returns (post bone, body bone)."""
    at = V(at); s = h / 0.5
    f = norm(V(face[0], face[1], 0))
    M = np.stack([np.cross(f, UP), f, UP], 1)
    w = lambda p: at + M @ (V(p) * s)
    wd = K("wood")
    for a in (45, 135):
        d = V(math.cos(math.radians(a)), math.sin(math.radians(a)), 0) * 0.11 * s
        beam(wd, at - d + UP * 0.02, at + d + UP * 0.02, 0.045, 0.04, caps=(True, True))
    pb = K.bone(name, at + UP * 0.03, ride=at)
    bb = K.bone(name + "_b", w((0, 0, 0.2)), pb)
    pole(K("wood", pb), w((0, 0, 0.02)), w((0, 0, 0.3)), 0.022 * s, 0.02 * s, 5, (False, False))
    sk = K.skin("cloth")
    sack = stuff("#c8a46a", 0.7, 50)

    def body(q, n, uv):
        c = sack(q, n, uv, (q[:, 2] - 0.28) * 3)
        r = np.hypot(q[:, 0], q[:, 2] - 0.29)
        fr_ = q[:, 1] > 0
        c = over(c, "#b8302a", ((np.abs(r - 0.045) < 0.012) | (r < 0.018)) * fr_ * 0.9)
        return over(c, "#6a4a2a", 1 - sstep(0.008, 0.013, np.abs(q[:, 2] - 0.215)))
    sk.add(rings([(0.05, 0.045, 0.19), (0.085, 0.07, 0.25), (0.09, 0.072, 0.33), (0.04, 0.04, 0.385)], 8), bb, body, M, at, s)
    sk.add(rings([(0.07, 0.06, 0.15), (0.045, 0.04, 0.2)], 7), bb, stuff("#d8b050", 0.9, 80, 1.0), M, at, s)

    def head(q, n, uv):
        c = sack(q, n, uv, 0.2)
        x, z = np.abs(q[:, 0]) - 0.025, q[:, 2]
        cr = np.minimum(np.abs(x - z), np.abs(x + z))
        c = over(c, "#3a2414", (1 - sstep(0.004, 0.008, cr)) * (np.maximum(np.abs(x), np.abs(z)) < 0.016) * (q[:, 1] > 0))
        return over(c, "#3a2414", (1 - sstep(0.003, 0.007, np.abs(z + 0.03))) * (np.abs(q[:, 0]) < 0.02) * (q[:, 1] > 0))
    sk.add(ball_((0.065, 0.06, 0.068), 7, 4), bb, head, M, w((0, 0, 0.44)), s)
    sk.add(rings([(0.02, 0.02, 0.49), (0.045, 0.04, 0.55)], 5), bb, stuff("#d8b050", 0.9, 80, 1.0), M, at, s)
    beam(K("wood", bb), w((-0.17, 0, 0.33)), w((0.17, 0, 0.33)), 0.035 * s, 0.035 * s, caps=(True, True), tone=0.1)
    for sd in (-1, 1):
        sk.add(limb_([(sd * 0.07, 0, 0.33), (sd * 0.14, 0, 0.325)], [0.035, 0.03], 5), bb, sack, M, at, s)
    return pb, bb


def bell(K, name, top, r=0.1, h=0.16, axis=(1, 0, 0), arm=0.0, mat="gold", ride=None, seg=10, axle=None, lever=0.0):
    """A bell hung by its crown from `top`, swinging about `axis`. `arm`
    adds a lever reaching out square to the axis. Returns the bone and the
    lever's end."""
    top, axis = V(top), norm(axis)
    nm = K.bone(name, top, ride=ride if ride is not None else top)
    b = K(mat, nm)
    b.add(bell_mesh(r, h, seg), o=top - UP * 0.02)
    knob(K("iron", nm), top - UP * (h + 0.03), r * 0.22, 4)
    ax = axle or r * 0.9
    beam(K("wood", nm), top - axis * ax, top + axis * ax, 0.05, 0.05, caps=(True, True))
    end = top
    if arm:
        out = norm(np.cross(axis, UP))
        hub = top + axis * lever
        end = hub + out * arm
        beam(K("wood", nm), hub, end, 0.035, 0.035, caps=(False, True), tone=0.1)
    return nm, end


def horn_pose(lift=0.35, s=1.3, look=-30.0, nod=0.0):
    """Hand target and horn axes that bring a horn of size s to the lips
    of a head turned by `look`."""
    Hm = rotm(nod, 0, look)
    f = Hm @ norm(V(0.15, 1, lift))
    mouth = Man.NECK + Hm @ (Man.HEAD + V(0.01, 0.085, -0.05) - Man.NECK)
    B = basis(f, UP)
    return dict(R=mouth - B @ (HORN[0] * s), Rf=f, Ru=B[:, 2], look=look, nod=nod)


def blower(K, name, kind, at, face, s=1.4, t0=None, t1=0.7, lift=0.4, scan=35, ph=0.0, turn=0.0, color="#f0c050", h=0.45, ride=None, **kw):
    """A sentry with a war horn. Idle: scans the horizon, horn at the hip.
    Muster: draws breath, throws the horn up and blows from t0 to t1.
    Returns the sentry and where the blast leaves the horn."""
    t0 = K.hit if t0 is None else t0
    blow = horn_pose(lift, s, -28.0, nod=-8)
    reach_ = np.linalg.norm(blow["R"] - Man.SH["R"]) - 0.04
    R0 = Man.SH["R"] + norm(V(0.5, 0.5, -0.7)) * reach_
    man = Man(K, name, kind, at, face, h=h, R=R0, L=(-0.16, 0.06, 0.2), give=0.06, ride=ride, **kw)
    g = man.hold("R", (0.1, 1, -0.2), (0, 0.2, 1))
    p_horn(g, s)

    def idle(t):
        # look one way, hold, look the other, shading the eyes once a loop
        a = math.sin(TAU * (t + ph))
        look = scan * max(-1, min(1, a * 1.8))
        u = (t + ph) % 1
        shade = seg(u, 0.08, 0.18) * (1 - seg(u, 0.36, 0.46))
        return dict(look=look, twist=look * 0.3, nod=-4 + 3 * wave(t, ph, 2), move=V(0, 0, 0.006 * wave(t, ph, 2)),
                    L=lerp(man.hand["L"] + V(0, 0.01, 0.01) * wave(t, ph, 2), V(-0.1, 0.12, 0.41), shade))
    man.idle(idle)
    base = dict(man.rest)
    breath = dict(base, lean=14.0, nod=12.0, twist=turn * 0.5, look=-10.0, move=V(0, 0, -0.02), size=0.95, R=V(0.14, 0.12, 0.24), Rf=V(0.1, 0.8, 0.6), Ru=V(0, -0.6, 0.8), L=V(-0.1, 0.12, 0.22))
    full = dict(base, **blow, lean=-12.0, twist=turn, move=V(0, -0.01, 0.01), size=1.07, L=V(-0.23, -0.02, 0.3))

    def act(t):
        st = seq(t, (0.0, base), (t0 * 0.7, breath, "o"), (t0, full, "o"), (t1, dict(lean=-9.0, size=1.03)))
        if t0 < t < t1:
            k = math.sin(math.pi * lin(t, t0, t1))
            sh = wave(t, 0, 8) * k
            st["move"] = V(st["move"]) + V(0, 0, 0.008 * sh)
            st["L"] = V(st["L"]) + V(0, 0, 0.03 * wave(t, 0, 6) * k)
            st["tilt"] = 3 * wave(t, 0, 4) * k
        return st
    man.act(act, min(0.1, t0 * 0.5), max(t1 + 0.05, 0.8))
    # sound leaves the bell of the horn
    tip = man.tip(full, "R", HORN[-1] * s)
    d = norm(man.M @ (man.body(full) @ full["Rf"]) + UP * 0.1)
    gap = (t1 - t0) / 3
    waves(K, name + "w", tip, d, 3, 0.15, 0.3, t0, gap * 0.8, min(0.3, 0.98 - t0 - 2 * gap), color, parent=man.parent,
          ride=K.T.rides.get(man.b), w=0.024)
    return man, tip


def toll(t, h, amp=50.0, n=1.75, pre=14.0):
    """Swing of a bell in degrees: drawn back, hauled through at h, then
    ringing down to rest."""
    a = h * 0.55
    if t < a:
        return -pre * seg(t, 0, a)
    if t < h:
        return lerp(-pre, amp, fall(t, a, h, 1.6))
    u = (t - h) / (1 - h)
    return amp * math.cos(u * TAU * n) * (1 - u) ** 1.2 * (1 - seg(u, 0.8, 1.0))


def ringer(K, name, kind, top, axis, r=0.11, h=0.18, arm=0.17, drop=0.55, floor=0.0, t0=None, amp=48.0, face=None, size=0.44,
           ride=None, cheer=0.55, turn=0.0, gap=0.15, look=45, axle=None, lever=0.0, peal=None, **kw):
    """A bell with a lever and rope, and the ringer who hauls it. Returns
    the ringer."""
    t0 = K.hit if t0 is None else t0
    top, axis = V(top), norm(axis)
    ride = top if ride is None else ride
    bn, end = bell(K, name + "bell", top, r, h, axis=axis, arm=arm, ride=ride, axle=axle, lever=lever)
    rn = K.bone(name + "rope", end, bn)
    K.skin().add(limb_([end, end - UP * (drop + 0.13)], [0.013, 0.013], 4), rn, stuff("#c8a870", 0.6, 80))
    K.skin().add(limb_([end - UP * (drop + 0.06), end - UP * (drop + 0.11), end - UP * (drop + 0.16)], [0.014, 0.032, 0.012], 5), rn, stuff("#c03028", 0.5))
    sw = lambda t: toll(t, t0, amp)
    isw = lambda t: 5 * wave(t, 0, 2)

    def hang_(p, a):
        p.turn(bn, axis, a); p.turn(rn, axis, -a)
    K.idle(lambda p, t: hang_(p, isw(t)))
    K.act(lambda p, t: hang_(p, sw(t)), at=False)
    grip_at = lambda a: top + axis_angle(axis, a) @ (end - top) - UP * drop
    out = norm((end - top) * [1, 1, 0])
    f = -out if face is None else norm(V(face[0], face[1], 0))
    at = V(end[0], end[1], floor) - f * gap
    man = Man(K, name, kind, at, f, h=size, R=(0.06, 0.13, 0.35), L=(-0.05, 0.13, 0.3), give=0.07, ride=ride if floor > 0 else None, **kw)

    def hands(a, st):
        g = man.unposed(st, grip_at(a))
        return dict(st, R=g + V(0.025, 0, 0.04), L=g + V(-0.025, 0, -0.04))

    def idle(t):
        glance = math.sin(math.pi * lin(t, 0.35, 0.85)) ** 2
        return hands(isw(t), dict(nod=-14 + 16 * glance, look=look * glance, lean=-3 + 3 * wave(t, 0, 2), twist=0.0, move=V(0, 0, 0)))
    man.idle(idle)

    def act(t):
        a = sw(t)
        pull = max(0.0, a) / amp
        up_ = seg(t, 0, t0 * 0.5) * (1 - seg(t, t0 * 0.55, t0))
        mv = V(0, -0.03 * pull, 0.08 * up_ - 0.03 * pull)
        s_ = hands(a, dict(man.rest, move=mv, lean=-16 * pull + 8 * up_, nod=-22 + 16 * pull, twist=0.0, look=0.0))
        w = seg(t, cheer, cheer + 0.1) if cheer else 0
        if w > 0:
            ch = dict(man.rest, R=V(0.2, 0.05, 0.42 + 0.04 * wave(t, 0, 8)), L=V(-0.2, 0.05, 0.42 - 0.04 * wave(t, 0, 8)), twist=turn, lean=-8, nod=-15, look=0.0,
                      move=V(0, -0.03, 0.07 * hop(t, cheer + 0.08, cheer + 0.24)))
            s_ = blendst(s_, ch, w)
        return s_
    man.act(act, 0.06, 0.86)
    K.pop(man.b, 0.74, 0.98)
    # peals spreading out around the belfry
    mid, reach_ = (top - UP * (h * 0.6), r * 3) if peal is None else peal
    for i in range(2):
        ripple(K, f"{name}w{i}", mid, reach_, [t0 + i * 0.14, t0 + 0.3 + i * 0.14], 0.28, "#f0b030", w=0.03, rise=0.12, ride=ride, r0=0.45, seg_=20, arcs=4)
    return man


# ---------------------------------------------------------------- the longhouse
def logs(s, z, P, h=0.09, pal=OAK, tone=0.5, seed=0):
    """Painted courses of round logs lying along s."""
    k = z / h
    i = np.floor(k); f = k - i
    r = hsh(i, seed + 0.5)
    g = woodgrain((f - 0.5) * h, s, r, 1.2)
    prof = np.sin(np.clip(f, 0, 1) * math.pi)
    v = tone + (r - 0.5) * 0.2 + g * 0.14 + 0.28 * (f - 0.5) + 0.1 * prof - 0.08
    v = v - 0.45 * (1 - sstep(0.0, 0.22, f)) - 0.2 * sstep(0.9, 1.0, f)
    return ramp3(pal, v)


def logwall(F, x0, x1, y0, y1, n=5, bulge=0.025):
    """A wall of n stacked logs, each bulging out of face F."""
    G = Faces()
    h = (y1 - y0) / n
    for i in range(n):
        a = y0 + i * h
        rows = [(a, 0.0, -0.8), (a + h * 0.5, bulge, 0.0), (a + h, 0.0, 0.8)]
        for (ya, za, na), (yb, zb, nb) in zip(rows, rows[1:]):
            A, B = norm(V(0, na, 1)), norm(V(0, nb, 1))
            G.poly([(x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb)], [A, A, B, B], [(x0, ya), (x1, ya), (x1, yb), (x0, yb)])
    return F.put(G.mesh())


def carved(pal=OAK, tone=0.5):
    """Timber with a knotwork band cut along it."""
    base = wood_painter(pal, tone, f=1.3)

    def paint(t, L):
        c = base(t, L)
        on = L.k[:, 2] > 0.5
        if on.any():
            u, v = L.q[:, 2], L.q[:, 0] / np.maximum(L.h[:, 0], 1e-3)
            per = L.h[:, 0] * 3.2
            ph = u / per * TAU
            d = np.minimum(np.abs(v - 0.5 * np.sin(ph)), np.abs(v + 0.5 * np.sin(ph)))
            cut = (1 - sstep(0.1, 0.22, d)) * (np.abs(L.n[:, 1]) > 0.7) * on
            edge = (1 - sstep(0.04, 0.1, np.abs(np.abs(v) - 0.78))) * (np.abs(L.n[:, 1]) > 0.7) * on
            c = over(c, rgb(pal[0]) * 0.8, np.maximum(cut, edge * 0.7) * 0.8)
        return c
    return paint


def carve(batch, a, b, w, d, side, tone=0.0, caps=(True, True)):
    m = timber(batch, a, b, w, d, 0.012, side, caps, tone)
    batch.k[-1][2] = 1
    return m


# a dragon's head in profile, neck rising along +y, jaws toward +x
DRAGON = [(-0.05, -0.04), (0.05, -0.04), (0.055, 0.05), (0.08, 0.085), (0.15, 0.085), (0.17, 0.115), (0.115, 0.125), (0.115, 0.145),
          (0.19, 0.15), (0.215, 0.185), (0.2, 0.22), (0.13, 0.215), (0.09, 0.25), (0.02, 0.255), (-0.06, 0.3),
          (-0.04, 0.22), (-0.075, 0.2), (-0.05, 0.15)]


def dragon_painter(pal=OAK, tone=0.6, eye="#f09018"):
    """Carved head: L.q in the head's frame, L.k = (side, scale)."""
    def paint(t, L):
        x, y = L.q[:, 0] * L.k[:, 0] / L.k[:, 1], L.q[:, 1] / L.k[:, 1]
        g = woodgrain(x, y, L.r, 1.5)
        v = tone + g * 0.12 + 0.1 * t.n[:, 2] + 0.3 * (y - 0.15)
        face = np.abs(L.n[:, 2]) > 0.5
        d = -sd_poly(x, y, np.array(DRAGON))
        v = v + 0.18 * (1 - sstep(0.004, 0.014, d)) * face
        # carved lines along the neck and brow
        cut = np.minimum(sd_seg(x, y, 0.0, -0.02, 0.005, 0.12, 0.006), sd_seg(x, y, 0.005, 0.12, 0.06, 0.2, 0.006))
        cut = np.minimum(cut, sd_seg(x, y, 0.05, 0.222, 0.12, 0.2, 0.006))
        v = v - 0.4 * (1 - sstep(0, 0.006, cut)) * face
        c = ramp3(pal, np.where(face, v, tone - 0.1 + 0.2 * t.n[:, 2]))
        e = np.hypot(x - 0.09, (y - 0.185) * 1.3)
        c = over(c, "#2a1408", (1 - sstep(0.02, 0.026, e)) * face)
        return over(c, eye, (1 - sstep(0.011, 0.016, e)) * face)
    return paint


def pelt(K, G, v1=0.4, th=0.1, pal=STRAW, tone=0.55, seed=3, tufts=7, inset_=0.06, rows=2):
    """A shaggy hide thrown over the ridge of gable G, hanging down both
    slopes to v1 in ragged locks."""
    rng = np.random.default_rng(seed)
    ms = []
    y0, y1 = G.y0 + inset_, G.y1 - inset_
    for row in range(rows):
        reach = v1 * (1 - 0.45 * row)
        lift_ = th + 0.035 * row
        n = tufts - row
        ya, yb = y0 + 0.05 * row, y1 - 0.05 * row
        cols = n * 2
        ys = np.linspace(ya, yb, cols + 1)
        ys[1:-1] += rng.uniform(-0.25, 0.25, cols - 1) * (ys[1] - ys[0])
        for s in (1, -1):
            code = 10.0 * (row * 2 + (s > 0) + 1)
            hem = np.array([(rng.uniform(0.08, 0.2) if k % 2 else rng.uniform(-0.08, 0.0)) for k in range(cols + 1)])
            # the hide narrows toward its ends
            taper = np.array([0.75 + 0.25 * math.sin(math.pi * k / cols) for k in range(cols + 1)])
            P, U = [], []
            for q, hh, j, pq in ((-0.04, 0.9, 0, 0.0), (0.45, 1.25, 0.2, 0.45), (1.0, 0.95, 1.0, 1.0), (0.95, 0.4, 0.8, 1.3)):
                pr, ur = [], []
                for k in range(cols + 1):
                    v = lerp(-0.04, reach * taper[k], q) + hem[k] * j
                    edge = 0.55 if k in (0, cols) else 1.0
                    bump_ = 1.15 if k % 2 else 0.9
                    pr.append(G.at(s, ys[k], v, lift_ * 0.7 + 0.08 * hh * edge * bump_))
                    ur.append((k / 2, code + pq))
                P.append(pr); U.append(ur)
            m = sheetm(P, U, G.N(s) + G.D(s) * 0.2)
            m.n = norm(m.normals() + UP * 0.3)
            ms.append(m)
    bw = (y1 - y0) / tufts

    def paint(t):
        r = np.floor(t.v / 10 + 0.01)
        q = t.v - r * 10
        u = t.u
        x = u * bw + r * 2.1
        y = q * v1 * G.L
        hit, A, X, I, _, _ = strokes(x, y * 0.7, 16, seed, 1.6, 0.5, 0.0, 0.35, 0.9, layer=r, point=0.8)
        hit2, A2, X2, I2, _, _ = strokes(x, y * 0.6, 30, seed + 2, 1.6, 0.4, 0.0, 0.3, 0.9, layer=r, point=0.8)
        v = tone + hit * ((I - 0.5) * 0.3 + 0.25 * A - 0.2 * np.abs(X)) - (1 - hit) * 0.25
        v = v + hit2 * ((I2 - 0.5) * 0.2 + 0.1 * A2) - (1 - hit2) * 0.1
        e = np.abs((u % 1) - 0.5) * 2
        v = v - 0.18 * sstep(0.6, 1.0, e) * sstep(0.4, 1.0, q) + 0.12 * (q - 0.5) - 0.2 * (1 - sstep(0, 0.35, q))
        v = np.where(q > 1.0, v - 0.3, v)
        return ramp3(pal, v)
    K.surf(join(ms), paint, tag="pelt", texel=1.1, ao=0.5, gloss=0.02)


def scroll_painter(pal=OAK, tone=0.55):
    """A spiral carved into the faces of a round boss."""
    def paint(t, L):
        x, y = L.q[:, 0] / L.h[:, 0], L.q[:, 1] / L.h[:, 0]
        r = np.hypot(x, y); a = np.arctan2(y, x) / TAU
        k = (r * 2.2 - a) % 1.0
        v = tone + 0.15 * L.up + (woodgrain(x * 0.05, y * 0.1, L.r, 1.5)) * 0.1
        v = v - 0.4 * (1 - sstep(0.1, 0.25, np.abs(k - 0.5))) * (r < 0.9) + 0.1 * (1 - r)
        return ramp3(pal, np.where(np.abs(L.n[:, 2]) > 0.6, v, tone - 0.05 + 0.15 * t.n[:, 2]))
    return paint


def tusk(K, pts, r, bone="root", seg=7, n=8, mat="tusk", radii=None):
    m = limbmesh(pts, radii or [r, r * 0.95, r * 0.75, r * 0.45, 0.004], seg, n)
    L = m.uv[:, 1].max()
    m.uv[:, 1] /= L
    K(mat, bone).add(m, None, (0, 0, 0), h=(1, 1, 1), world=True)


def tusk_painter(t, L):
    u, v = L.a, L.b
    g = n2(u * 30, v * 3, 1, 4) - 0.5
    val = 0.35 + 0.6 * v + g * 0.25 + 0.1 * t.n[:, 2]
    ring_ = np.abs(((v * 7 + 0.1 * np.sin(u * 12)) % 1) - 0.5)
    val = val - 0.18 * (1 - sstep(0.02, 0.08, ring_)) * (1 - v)
    return ramp3(("#6a4a2a", "#a8845a", "#d4b484", "#ecd8b0", "#fbf2dc"), val)


def brazier(K, name, at, s=1.0, ph=0.0, flare=None, parent="root", tall=0.0):
    """An iron fire basket heaped with coals. Adds a `fire` point, where the
    game draws the flame, and a tall tongue of fire that leaps up at
    `flare`."""
    at = V(at)
    ir, wd = K("iron"), K("wood")
    z = 0.13 * s + tall
    if tall:
        pole(wd, at, at + UP * z, 0.058 * s, 0.045 * s, 6, (False, False), tone=0.08)
        st = K("stone")
        st.add(jitter(revolve([(0.105 * s, 0), (0.095 * s, 0.07), (0.05 * s, 0.1)], 6, flat=True), 0.006, K.rng), o=at)
        ir.add(revolve([(0.055 * s, -0.11 * s), (0.06 * s, -0.07 * s), (0.085 * s, -0.005 * s)], 6, hard=50), o=at + UP * z)
    else:
        blk(wd, at + UP * 0.02 * s, (0.19 * s, 0.19 * s, 0.04 * s), 0.0, tone=-0.1)
        for k in range(4):
            a = k * TAU / 4 + TAU / 8
            d = V(math.cos(a), math.sin(a), 0)
            beam(ir, at + d * 0.085 * s + UP * 0.03, at + d * 0.06 * s + UP * z, 0.024 * s, 0.024 * s)
    c = at + UP * z
    ir.add(revolve([(0.03 * s, -0.03 * s), (0.085 * s, 0.0), (0.1 * s, 0.05 * s), (0.088 * s, 0.05 * s)], 8, hard=50), o=c)
    for k in range(4):
        a = k * 90 + 45
        p = c + polar(a, 0.095 * s, 0.04 * s)
        ir.add(revolve([(0.016 * s, 0), (0, 0.06 * s)], 3, flat=True), o=p)
    if "coals" not in K.defs:
        K.mat("coals", lambda t, L: ramp3(("#3a0c04", "#a02a06", "#e8640c", "#f0a020"), 0.3 + 0.9 * (noise(t.p, 60, 3) - 0.3) + 0.3 * L.up), glow=0.9, gloss=0, ao=0, texel=0.8, post=False)
        K.mat("flame", lambda t, L: ramp3(("#f0a020", "#e86a0c", "#c83a08", "#901c06"), L.a * 1.05 + (noise(t.p, 40, 2) - 0.5) * 0.3), glow=1.0, gloss=0, ao=0, texel=0.6, post=False)
    K("coals").add(revolve([(0.09 * s, 0.035 * s), (0.05 * s, 0.07 * s), (0, 0.08 * s)], 8, hard=80), o=c)
    base = c + UP * 0.06 * s
    nm = K.bone(name, base, parent, ride=at + UP * 0.1)

    def tongue(ox, oy, hh, rr, lx, ly):
        m = revolve([(rr * 0.7 * s, 0), (rr * s, hh * 0.22 * s), (rr * 0.75 * s, hh * 0.5 * s), (rr * 0.35 * s, hh * 0.78 * s), (0, hh * s)], 5, hard=80)
        u = m.v[:, 2] / (hh * s)
        m.uv = np.column_stack([u, u])
        m.v = m.v + np.outer(u ** 1.5, V(lx, ly, 0) * s) + np.outer(np.sin(u * 5), V(-ly, lx, 0) * 0.3 * s) + V(ox, oy, 0) * s
        return m
    if flare is not None:
        fn = K.hidden(name + "f", base, nm)
        for a in ((0, 0, 0.4, 0.075, 0.03, 0.0), (0.04, 0.02, 0.27, 0.05, 0.06, 0.03), (-0.04, -0.02, 0.3, 0.05, -0.06, -0.02)):
            K("flame", fn).add(tongue(*a), o=base)

        def act(p, t):
            k = burst(t, flare - 0.05, flare + 0.1, flare + 0.25, min(0.98, flare + 0.55), 2.0)
            if k > 0:
                p.scale(fn, max(TINY, k * (0.9 + 0.1 * wave(t, ph, 7))))
                p.rot(fn, 8 * wave(t, ph, 6), 8 * wave(t, ph + 0.3, 5), 240 * t)
        K.act(act, at=False)
    K.T.fx("fire", base, 1.1 * s, nm)
    return base + UP * 0.1 * s


def wardrum(K, name, at, r=0.15, h=0.2):
    """A war drum on splayed feet. Returns the bone of its body and the
    middle of its head."""
    at = V(at)
    for k in range(3):
        a = k * 120 + 30
        beam(K("wood"), at + polar(a, r * 1.05, 0), at + polar(a, r * 0.7, h * 0.6), 0.035, 0.035)
    nm = K.bone(name, at + UP * h * 0.3, ride=at)
    z0 = h * 0.3
    shellc, headc = stuff("#9a2a1c", 0.5), stuff("#dcc8a0", 0.5)

    def shell(q, n, uv):
        a = np.arctan2(q[:, 0], q[:, 1]) / TAU * 10
        v = (q[:, 2] - z0) / h
        c = shellc(q, n, uv)
        zig = np.abs(((a % 1) - 0.5) * 2)
        c = over(c, "#d8c098", 1 - sstep(0.06, 0.12, np.abs(v - 0.15 - 0.7 * zig)))
        return over(c, "#3a2414", np.maximum(1 - sstep(0.08, 0.12, v), sstep(0.86, 0.9, v)))
    K.skin().add(rings([(r * 0.8, r * 0.8, z0), (r, r, z0 + h * 0.5), (r * 0.95, r * 0.95, z0 + h)], 10, cap0=True), nm, shell, None, at)

    def head(q, n, uv):
        d = np.hypot(q[:, 0], q[:, 1]) / r
        c = headc(q, n, uv)
        c = over(c, "#a02a1c", (1 - sstep(0.05, 0.1, np.abs(d - 0.6))) + (1 - sstep(0.2, 0.26, d)))
        return c * (1 - 0.3 * sstep(0.8, 1.0, d))[:, None]
    K.skin().add(revolve([(r * 1.0, z0 + h - 0.01), (r * 0.98, z0 + h + 0.012), (0, z0 + h + 0.015)], 10), nm, head, None, at)
    return nm, at + UP * (z0 + h)


def drummer(K, name, at, face, beats, idle_beats=(0.25, 0.5, 0.75), size=0.45, r=0.13, kind="drummer", gap=0.28, **kw):
    """A drummer behind a war drum. `at` is where he stands. beats: times
    of the blows in the muster; the first is struck with both hands."""
    f = norm(V(face[0], face[1], 0))
    at = V(at)
    s = size / 0.5
    dc = at + f * gap * s
    dn, head = wardrum(K, name + "drum", dc, r, 0.17 * s / 0.9)
    man = Man(K, name, kind, at, f, h=size, R=(0.13, 0.13, 0.27), L=(-0.13, 0.13, 0.27), bulk=1.1, give=0.05, **kw)
    hz = man.loc(head)[2]
    for sd, k in (("R", 1), ("L", -1)):
        p_mallet(man.hold(sd, (-0.3 * k, 1, -0.1), (0, 0, 1)), 0.18 - (0.28 - gap))

    def arm(k, up, big=0.0):
        """up 0 = on the skin, 1 = raised"""
        lo = V(0.12 * k, 0.15, hz + 0.08); hi = V(0.16 * k + 0.02 * k * big, 0.08 - 0.04 * big, 0.36 + 0.06 * big)
        flo = norm(V(-0.35 * k, 1, -0.3)); fhi = norm(V(0.25 * k * big - 0.1 * k, 0.5 - 0.6 * big, 1))
        return lerp(lo, hi, up), norm(lerp(flo, fhi, up))

    def pose(ur, ul, big=0.0, **more):
        R, Rf = arm(1, ur, big); L, Lf = arm(-1, ul, big)
        return dict(R=R, Rf=Rf, Ru=np.cross(V(1, 0, 0), Rf), L=L, Lf=Lf, Lu=np.cross(V(1, 0, 0), Lf), **more)

    def lift_(t, hits, loop=False, span=0.12):
        k = 0.0
        for h in hits:
            for o in ((-1, 0, 1) if loop else (0,)):
                k = max(k, pulse(t, h + o, span * 0.5, span))
        return k

    ir_, il_ = idle_beats[0::2], idle_beats[1::2]

    def idle(t):
        a, b = lift_(t, ir_, True), lift_(t, il_, True)
        return pose(0.6 * (1 - a), 0.6 * (1 - b), lean=8 + 4 * max(a, b), nod=6 + 8 * max(a, b), twist=6 * (a - b))
    man.idle(idle)
    K.idle(lambda p, t: p.scale(dn, 1 + 0.04 * lift_(t, idle_beats, True, span=0.06)))
    fr_, fl_ = beats[0::2], (beats[0],) + tuple(beats[1::2])

    def act(t):
        h0 = beats[0]
        wind = seg(t, 0, h0 * 0.75) * (1 - fall(t, h0 * 0.8, h0))
        a, b = lift_(t, fr_, span=0.1), lift_(t, fl_, span=0.1)
        if t < h0:
            return pose(wind, wind, 1.0, lean=8 - 26 * wind, nod=6 - 25 * wind, move=V(0, -0.02 * wind, 0.03 * wind), size=1 + 0.06 * wind)
        end = seg(t, beats[-1] + 0.05, beats[-1] + 0.15)
        st = pose(0.9 * (1 - a), 0.9 * (1 - b), 0.4, lean=14 + 8 * max(a, b), nod=6 + 10 * max(a, b), twist=10 * (a - b),
                  move=V(0, 0.01, -0.015 * pulse(t, h0, 0.02, 0.15)))
        if end > 0:
            st = blendst(dict(man.rest, **st), dict(man.rest, **pose(1, 1, 1.0, lean=-12, nod=-20, move=V(0, 0, 0.05 * hop(t, beats[-1] + 0.08, beats[-1] + 0.2)))), end)
        return st
    man.act(act, 0.06, 0.88)
    K.act(lambda p, t: p.scale(dn, 1 + 0.12 * pulse(t, beats[0], 0.02, 0.12) + 0.06 * lift_(t, beats[1:], span=0.06)), at=False)
    K.pop(man.b, 0.74, 0.98); K.pop(dn, 0.66, 0.9)
    return man, head


def blows(K, man, hits, idle_hits=(0.3, 0.42), roar=True, L=0.24, s=1.2, R=0.13, yaw=0.0):
    """Beat the axe in the right hand down on the rim of the shield on the
    left. The swing lies in an upright plane before the chest, turned by
    `yaw` degrees, so that it reads from the front. The first of `hits` is
    the great blow."""
    Y = rotm(0, 0, yaw)
    ax, fwd = Y @ V(1, 0, 0), Y @ V(0, 1, 0)
    edge = V(0, L - 0.02, 0.11 * s)
    reach_ = math.hypot(edge[1], edge[2])
    lead = math.degrees(math.atan2(edge[2], edge[1]))

    def swing_(a, out=0.0):
        """Axe axes for a swing angle: 0 upright, 90 level across the body."""
        r = math.radians(a)
        f = norm(-ax * math.sin(r) + UP * math.cos(r) + fwd * out)
        u = -ax * math.cos(r) - UP * math.sin(r)
        return dict(Rf=f, Ru=u)
    face = dict(Lf=norm(fwd - ax * 0.15 + UP * 0.1), Lu=UP)
    base = dict(man.rest, **face)
    guard = dict(base, lean=5.0, R=V(0.2, 0.1, 0.24), L=V(-0.15, 0.13, 0.2), **swing_(-15, 0.15))

    def strike_(st, Lh, a=70.0):
        """Pose with the axe edge landing on the top of the shield."""
        st = dict(st, L=V(Lh))
        tgt = man.reach("L", st["L"]) + fwd * 0.07 + ax * (R * 0.6) + UP * (R * 0.7)
        best = None
        for b in sorted(np.arange(20, 110, 5.0), key=lambda b: abs(b - a)):
            r = math.radians(b + lead)
            want = tgt - (-ax * math.sin(r) + UP * math.cos(r)) * reach_
            got = man.reach("R", want)
            miss = np.linalg.norm(got - want) + abs(b - a) * 0.0005
            if best is None or miss < best[0]:
                best = (miss, got)
        h = best[1]
        # aim again from where the hand can reach
        q = tgt - h
        a2 = math.degrees(math.atan2(-(q @ ax), q[2])) - lead
        return dict(st, R=h, **swing_(a2, (q @ fwd) / max(np.linalg.norm(q), 1e-3)))
    cock = dict(guard, lean=0.0, twist=-8.0, R=V(0.21, 0.1, 0.34), L=V(-0.13, 0.14, 0.2), **swing_(-25))
    bang = strike_(dict(guard, lean=9.0, twist=6.0, look=-6.0, nod=6.0), (-0.12, 0.14, 0.18))

    def beat(t, hs, gap, loop=False):
        """(raised, struck)"""
        up = hit = 0.0
        for h in hs:
            for o in ((-1, 0, 1) if loop else (0,)):
                up = max(up, bump(t, h + o - gap, h + o - gap * 0.35, h + o))
                hit = max(hit, pulse(t, h + o, gap * 0.35, gap * 0.8))
        return up, hit

    def idle(t):
        up, hit = beat(t, idle_hits, 0.11, True)
        st = blendst(blendst(guard, cock, up), bang, hit)
        breathe = wave(t, 0, 3)
        st["move"] = V(0, 0, 0.006 * breathe)
        st["look"] = st["look"] + 25 * wave(t, 0.6) * (1 - max(up, hit)) * sstep(0.55, 0.7, t) * (1 - sstep(0.9, 1, t))
        st["size"] = 1 + 0.015 * breathe
        return st
    man.idle(idle)
    h0 = hits[0]
    big = dict(guard, lean=-12.0, twist=-10.0, look=8.0, nod=-12.0, size=1.06, move=V(0, -0.03, 0.03),
               R=V(0.25, 0.1, 0.36), L=V(-0.15, 0.14, 0.2), **swing_(-35, 0.25))
    mid = dict(big, lean=0.0, twist=-5.0, look=4.0, nod=0.0, move=V(0, 0.0, 0.02), R=V(0.2, 0.13, 0.38), **swing_(10))
    smash = strike_(dict(guard, lean=12.0, twist=8.0, look=-6.0, nod=2.0, move=V(0, 0.04, -0.015), size=1.04), (-0.12, 0.14, 0.17), 75.0)
    howl = dict(guard, lean=-14.0, nod=-25.0, size=1.1, R=V(0.22, 0.06, 0.39), L=V(-0.21, 0.1, 0.27),
                Rf=norm(ax * 0.35 + UP), Ru=norm(ax - UP * 0.35), Lf=norm(fwd - ax * 0.4 + UP * 0.25))

    def act(t):
        if t <= h0:
            return seq(t, (0.0, guard), (h0 * 0.68, big, "o"), (h0 * 0.8, dict(big, twist=-13.0)), (h0 * 0.92, mid, "l"), (h0, smash, "l"))
        up, hit = beat(t, hits[1:], 0.14)
        st = blendst(blendst(guard, cock, up), bang, hit)
        st = blendst(st, smash, 1 - seg(t, h0 + 0.04, h0 + 0.12))
        st["move"] = V(st["move"]) + V(0, 0, 0.025 * hit)
        if roar:
            e = hits[-1] + 0.06
            w = seg(t, e, e + 0.08)
            if w > 0:
                hw = dict(howl, move=V(0.008 * wave(t, 0, 9), 0, 0.06 * hop(t, e, e + 0.12)))
                st = blendst(st, hw, w)
        return st
    man.act(act, 0.06, 0.9)
    # sparks where axe meets shield
    at = man.tip(smash, "R", edge)
    sparks(K, man.n + "sp", at + man.M @ fwd * 0.04, 9, 0.24, h0, 0.22, d=man.M @ fwd, size=0.04, seed=5, ride=man.at)
    return at


def trim(batch, outline, z, h, g, skip=(), M=None, o=(0, 0, 0)):
    """A plain moulding around a plan outline."""
    m = loft(outline, [(g - h * 0.6, z), (g, z + h * 0.3), (g, z + h * 0.75), (g - h * 0.6, z + h)] if h > 0.035 else
             [(g, z), (g, z + h * 0.7), (g - h * 0.5, z + h)], skip=skip)
    c = np.asarray(outline).mean(0)
    ctr = V(c[0], c[1], z + h / 2)
    if M is not None:
        m = m.xf(M, o); ctr = np.asarray(M) @ ctr + V(o)
    return batch.add(m, None, ctr, h=(1, 1, h / 2), world=True)


def halo(K, name, at, d, R=0.45, n=16, parent="root", ride=None, pal=("#f0b030", "#e89018", "#d06a08"), inner=0.3, arc=360, w=0.5):
    """A hidden wheel of light rays facing d, or a fan of them over the
    upper `arc` degrees."""
    nm = K.hidden(name, at, parent, ride)
    G = Faces()
    r0 = R * inner
    full = arc >= 360
    step = math.radians(arc) / (n if full else n - 1)
    for i in range(n):
        a = i * step if full else (i - (n - 1) / 2) * step
        L = R if i % 2 == 0 else R * 0.74
        dd = V(math.sin(a), math.cos(a), 0); s = V(math.cos(a), -math.sin(a), 0)
        hw = r0 * step * 0.5 * w * 1.6
        b0, b1, tip, m = dd * r0 * 0.9 + s * hw, dd * r0 * 0.9 - s * hw, dd * L, dd * r0 * 1.1 + V(0, 0, 0.012)
        G.poly([b0, tip, m], None, [(0, 0), (0, 1), (0, 0.2)])
        G.poly([tip, b1, m], None, [(0, 1), (0, 0), (0, 0.2)])
    K.skin("glow").add(G.mesh(), nm, lambda q, n_, uv: ramp3(pal, uv[:, 1]), facing(d), at)
    return nm
