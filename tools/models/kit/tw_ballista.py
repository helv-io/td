"""Shared pieces of the ballista towers: a collector of painted parts per
bone, cheap bevelled beams and shells, metal and cloth painters, and the
rigged engine itself, the crew that serves it and their shot."""
import math
from contextlib import contextmanager
import numpy as np
from .geo import V, norm, lerp, sstep, rotm, axis_angle, frame, spline, ramp, grid, join
from .paint import Mat, rgb, noise, fbm, cells
from .model import ease, seg, lin, snap, fall, bump, wave, bounce, other
from . import scenery as sc
from .scenery import (TAU, UP, Faces, Batch, ramp3, hsh, over, painted, facing, polar, prism, cbox, revolve, ngon,
                      flatpoly, face_coords, woodgrain, planks, Courses, masonry)
from .tower import Tower, TINY, back

# ---------------------------------------------------------------- palettes
OAK = ("#34190a", "#5e3214", "#8a5226", "#b0763c", "#d09c5c")
DARKOAK = ("#24140c", "#45281a", "#6a4024", "#8e5e34", "#b4844e")
ASH = ("#4a2c16", "#7a5028", "#a47440", "#c89a60", "#e0bc84")
RED = ("#4a0c0e", "#7a1614", "#a8221a", "#cc3624", "#e85c3c")
BLACK = ("#0c0c12", "#17171f", "#24242e", "#34343f", "#4a4a58")
GILT = ("#8a5410", "#c88a1c", "#f0bc34", "#ffdc68", "#fff2b0")

IRON = ("#16161c", "#2a2b33", "#40434d", "#5e626e", "#8a8e9a")
STEEL = ("#1e2129", "#353a47", "#525a6a", "#788294", "#aab4c4")
GUNMETAL = ("#14141a", "#26282f", "#3c4049", "#5e636e", "#9298a4")
GOLD = ("#6a3a0a", "#a86c14", "#d89c26", "#f6c84a", "#ffe890")
BRASS = ("#4e2c0e", "#7e5018", "#ac7a2a", "#d0a048", "#ecc878")

STONE = dict(base="#a39480", warm="#b6a084", cool="#938c86", dark="#4a4040", light="#e0ceb0", mortar="#4c423e")


# ---------------------------------------------------------------- the tower
class Ballista(Tower):
    """A Tower whose shot also carries every bone hanging below the bones
    it moves, since the game lays the shot over the idle bone by bone.
    `tie` keeps fittings and the cloth or gears on them in one chunk."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.ties = []

    def tie(self, c, r, bones=(), whole=False):
        """Small pieces of the body within r of c, and the named bones,
        ride together on the chunk at c (or on its storey's core)."""
        self.ties.append((V(c), r, list(bones), whole))

    def regroup(self, parts):
        super().regroup(parts)
        if not self.ties:
            return
        from .geo import weld_ids
        cuts = self.opts["cuts"]
        names = {c["name"]: c for c in self.chunks}
        core = {}
        for c in self.chunks:
            if c["whole"]:
                core[int(c["name"][1:].split("_")[0])] = self.index[c["name"]]
        comps = []
        for p in parts:
            j = p.W.argmax(1)
            if self.bones[j[0]].name not in names:
                comps.append(None); continue
            v, f = p.mesh.v, p.mesh.f
            ids = weld_ids(v, 1e-4)
            par = list(range(ids.max() + 1))

            def find(i):
                while par[i] != i:
                    par[i] = par[par[i]]; i = par[i]
                return i
            for a, b, c in ids[f].tolist():
                ra = find(a); par[find(b)] = ra; par[find(c)] = ra
            comp = np.array([find(i) for i in ids.tolist()])
            order = np.argsort(comp, kind="stable")
            groups = np.split(order, np.nonzero(np.diff(comp[order]))[0] + 1)
            comps.append([(g, (v[g].min(0) + v[g].max(0)) / 2, np.ptp(v[g], 0).max()) for g in groups])
        for c, r, bones, whole in self.ties:
            st = int(np.searchsorted(cuts, c[2]))
            tgt = None
            if whole:
                tgt = core.get(st)
            if tgt is None:
                best = 1e9
                for p, cs in zip(parts, comps):
                    for g, mid, ext in cs or ():
                        d = np.linalg.norm(mid - c)
                        if d < best and ext < 0.7:
                            best, tgt = d, int(p.W[g[0]].argmax())
                if bones and not whole and best > r:
                    tgt = self.bones[self.index[bones[0]]].parent
            if tgt is None:
                continue
            for b in bones:
                self.bones[self.index[b]].parent = tgt
            for p, cs in zip(parts, comps):
                for g, mid, ext in cs or ():
                    if ext < 2 * r and np.linalg.norm(mid - c) < r:
                        p.W[g] = 0; p.W[g, tgt] = 1
            for n, (b, pt) in list(self.points.items()):
                if b in names and np.linalg.norm(pt - c) < r:
                    self.points[n] = (self.bones[tgt].name, pt)

    def _clips(self):
        super()._clips()
        for b in self.bones:
            if b.parent >= 0 and self.bones[b.parent].upper:
                b.upper = 1.0


# ---------------------------------------------------------------- collecting parts
class Stuff:
    def __init__(self, painter, gloss=0.08, metal=0.0, glow=0.0, texel=1.0, ao=0.7, post=()):
        self.painter, self.fin = painter, dict(gloss=gloss, metal=metal, glow=glow, texel=texel, ao=ao)
        self.post = list(post)


class Pen:
    """Stands in for a scenery Batch: forwards each piece to the batch of
    the current bone, carried through the current frame."""

    def __init__(self, kit, name):
        self.kit, self.name = kit, name

    @property
    def rng(self):
        return self.kit.rng

    def add(self, mesh, M=None, o=(0, 0, 0), h=None, r=None, k=(0, 0, 0, 0), world=False):
        K = self.kit
        R = np.eye(3) if M is None else (np.asarray(M, float) if np.shape(M) == (3, 3) else rotm(*M))
        o = V(o)
        m = mesh.copy() if world else mesh.xf(R, o)
        m.normals()
        if h is None:
            loc = (m.v - o) @ R
            lo, hi = loc.min(0), loc.max(0)
            o = o + R @ ((lo + hi) / 2)
            h = np.maximum((hi - lo) / 2, 1e-3)
        r = K.rng.random() if r is None else r
        out = None
        for flip in ((False, True) if K.sym else (False,)):
            bone = other(K.bone) if flip else K.bone
            g, RR, oo = m.xf(K.M, K.o), K.M @ R, K.M @ o + K.o
            if flip:
                F = np.diag([-1.0, 1, 1])
                g, RR, oo = g.mirrored(), F @ RR, F @ oo
                if K.mx:
                    sh_ = V(2 * K.mx, 0, 0)
                    g, oo = g.xf(None, sh_), oo + sh_
            out = K.batch(self.name, bone).add(g, RR, oo, h=h, r=r, k=k, world=True)
        return out


class Kit:
    def __init__(self, T, seed=1):
        self.T = T
        self.rng = np.random.default_rng(seed)
        self.stuff, self.batches = {}, {}
        self.bone, self.M, self.o, self.sym = "root", np.eye(3), V(0, 0, 0), False
        self.flags = []
        self.mx = 0.0       # plane of symmetry

    def def_(self, name, painter, **kw):
        self.stuff[name] = Stuff(painter, **kw)
        return Pen(self, name)

    def __getitem__(self, name):
        return Pen(self, name)

    def batch(self, name, bone):
        key = (name, bone)
        if key not in self.batches:
            s = self.stuff[name]
            b = Batch(s.painter, bone=bone, **s.fin)
            b.post = list(s.post)
            self.batches[key] = b
        return self.batches[key]

    @contextmanager
    def on(self, bone=None, M=None, o=None, sym=None):
        old = (self.bone, self.M, self.o, self.sym)
        if bone is not None:
            self.bone = bone
        if M is not None or o is not None:
            M = np.eye(3) if M is None else (np.asarray(M, float) if np.shape(M) == (3, 3) else rotm(*M))
            o = V(0, 0, 0) if o is None else V(o)
            self.o = self.M @ o + self.o
            self.M = self.M @ M
        if sym is not None:
            self.sym = sym
        try:
            yield self
        finally:
            self.bone, self.M, self.o, self.sym = old

    def at(self, p):
        return self.M @ V(p) + self.o

    def put(self, name, mesh, M=None, o=(0, 0, 0), **kw):
        return Pen(self, name).add(mesh, M, o, **kw)

    def surf(self, mesh, fn, post=(), bone=None, **kw):
        return sc.surface(self.T, mesh, fn, post, bone=bone or self.bone, **kw)

    def emit(self):
        stats = {}
        for (name, bone), b in self.batches.items():
            stats[name] = stats.get(name, 0) + b.tris()
            b.emit(self.T)
        self.batches = {}
        self.T.stats = sorted(stats.items(), key=lambda a: -a[1])


class Dab:
    """A pen whose pieces each carry a colour or a paint function of their
    own: fn(t, L) -> colours. One finish for all of them."""

    def __init__(self, K, name, **kw):
        self.fns, self.ids = [], {}
        self.pen = K.def_(name, self.paint, **kw)
        self.cur = 0

    def paint(self, t, L):
        out = np.zeros((len(t.x), 3))
        ids = L.k[:, 0].astype(int)
        for i in np.unique(ids):
            sel = ids == i
            f = self.fns[i]
            if callable(f):
                sub = sc.Look()
                for a, v in L.__dict__.items():
                    setattr(sub, a, v[sel])
                from .paint import Texel
                out[sel] = f(Texel(t.p[sel], t.n[sel], t.uv[sel]), sub)
            else:
                out[sel] = f * (1 + 0.12 * t.n[sel, 2] + 0.08 * L.up[sel] + (noise(t.p[sel], 30, 3) - 0.5) * 0.12)[:, None]
        return out

    def __call__(self, f):
        key = f if isinstance(f, str) else id(f)
        if key not in self.ids:
            self.ids[key] = len(self.fns); self.fns.append(rgb(f) if isinstance(f, str) else f)
        return _DabPen(self.pen, self.ids[key])


class _DabPen:
    def __init__(self, pen, i):
        self.pen, self.i = pen, i

    @property
    def rng(self):
        return self.pen.rng

    def add(self, mesh, M=None, o=(0, 0, 0), h=None, r=None, k=(), world=False):
        return self.pen.add(mesh, M, o, h=h, r=r, k=(self.i,), world=world)


# ---------------------------------------------------------------- painters
def wood(pal=OAK, tone=0.5, var=0.12, edge=0.014, f=0.9, boards=0.0):
    """Timber painter after scenery.wood_painter. L.k[0] tone, L.k[1] = 1
    for hoops, L.k[2] = 1 for swept limbs (grain along uv), L.k[3] splits
    broad faces into that many boards."""
    def paint(t, L):
        idx = np.arange(len(L.r))
        ax = L.h.argmax(1)
        fa = np.abs(L.n).argmax(1)
        o1, o2 = (ax + 1) % 3, (ax + 2) % 3
        cr = np.where(fa == o1, o2, o1)
        along, across = L.q[idx, ax], L.q[idx, cr]
        hc = L.h[idx, cr]
        hoop_ = L.k[:, 1] > 0.5
        along = np.where(hoop_, L.a, along)
        across = np.where(hoop_, L.q[:, 2] + 0.5 * (np.hypot(L.q[:, 0], L.q[:, 1]) - L.h[:, 0]), across)
        hc = np.where(hoop_, L.h[:, 2], hc)
        sw = L.k[:, 2] > 0
        along = np.where(sw, L.b, along)
        across = np.where(sw, L.a, across)
        hc = np.where(sw, np.maximum(L.k[:, 2], 1e-3), hc)
        nb = np.maximum(L.k[:, 3], 1)
        nb = np.where(hc > 0.05, nb, 1)
        bw = 2 * hc / nb
        bi = np.clip(np.floor((across + hc) / bw), 0, nb - 1)
        bx = across + hc - (bi + 0.5) * bw
        r = np.where(nb > 1, hsh(bi, L.r * 50), L.r)
        g = woodgrain(bx, along, r, f)
        v = tone + (r - 0.5) * 2 * var + L.k[:, 0] + g * 0.15 + 0.06 * L.up + 0.05 * t.n[:, 2]
        e = np.maximum(bw / 2 - np.abs(bx), 0)
        rim = 1 - sstep(edge * 0.3, edge * 1.4, e)
        v = v + rim * (0.10 + 0.12 * np.clip(t.n[:, 2] + 0.5, 0, 1))
        end = ((fa == ax) & ~hoop_ & ~sw) | (sw & (L.b > 50))
        if end.any():
            rr = np.hypot(L.q[idx, o1], L.q[idx, o2]) + (noise(t.p, 30, 3) - 0.5) * 0.01
            v = np.where(end, tone + 0.08 + L.k[:, 0] + 0.07 * np.sin(rr * 300), v)
        el = np.maximum(L.h[idx, ax] - np.abs(along), 0)
        v = v - 0.12 * (1 - sstep(0, 0.03, el)) * (~end & ~hoop_ & ~sw)
        c = ramp3(pal, v)
        return over(c, rgb(pal[0]) * 0.7, (nb > 1) * (1 - sstep(0.002, 0.006, e)) * ~end)
    return paint


def metal(pal=IRON, tone=0.5, edge=0.012, rust=0.0, lift=0.16):
    """Forged metal with bright worn edges. L.k[0] tone; L.k[1] > 0 paints
    rivets of that radius, spaced L.k[2] apart along the long side of each
    face (0 for a single one in the middle); L.k[3] = 1 for round pieces."""
    def paint(t, L):
        x, y, hx, hy, e = face_coords(L)
        rnd = L.k[:, 3] > 0.5
        v = tone + L.k[:, 0] + lift * t.n[:, 2] + 0.06 * L.up + (fbm(t.p, 16, 2, 6) - 0.5) * 0.35 + (L.r - 0.5) * 0.08
        wear = noise(t.p, 30, 4)
        rim = (1 - sstep(edge * 0.3, edge * 1.3, e)) * ~rnd
        v = v + rim * (0.10 + 0.16 * wear)
        # a soft sheen across each face
        v = v + 0.08 * np.sin((x + y) * 18 + L.r * 6) * ~rnd
        c = ramp3(pal, v)
        if rust:
            c = over(c, "#6a3c22", sstep(0.6, 0.8, fbm(t.p, 12, 2, 8)) * rust)
        rr = L.k[:, 1]
        on = rr > 0
        if on.any():
            sp = L.k[:, 2]
            swap = hy > hx
            a, b = np.where(swap, y, x), np.where(swap, x, y)
            ha = np.where(swap, hy, hx)
            n = np.where(sp > 0, np.maximum(1, np.floor(2 * ha / np.maximum(sp, 1e-3) + 0.3)), 1)
            step = 2 * ha / n
            i = np.clip(np.floor((a + ha) / step), 0, n - 1)
            da = a - (-ha + (i + 0.5) * step)
            dx, dy = np.where(swap, b, da), np.where(swap, da, b)
            R = np.maximum(rr, 1e-3)
            d = np.hypot(dx, dy) / R
            c = over(c, rgb(pal[0]) * 0.6, on * sstep(1.7, 1.0, np.hypot(dx, dy + R * 0.3) / R) * 0.6)
            c = over(c, ramp3(pal, 0.62 + 0.3 * dy / R - 0.1 * dx / R), on * sstep(1.1, 0.8, d))
        return c
    return paint


def flat(c0, c1=None, f=20, amt=0.3):
    def paint(t, L):
        v = 0.5 + (noise(t.p, f, 3) - 0.5) * amt * 2 + 0.25 * t.n[:, 2] + L.k[:, 0]
        return ramp3((c0, c1 or c0), v)
    return paint


def rope(pal=("#4a3820", "#7a6440", "#a88e60", "#cbb488"), pitch=0.03):
    def paint(t, L):
        s = (L.b / pitch + L.a / pitch * 0.8) % 1.0
        return ramp3(pal, 0.25 + 0.55 * np.sin(s * math.pi) + 0.15 * t.n[:, 2])
    return paint


def glowp(stops, f=30):
    def paint(t, L):
        return ramp3(stops, 0.5 + (fbm(t.p, f, 2, 3) - 0.5) * 1.6 + L.k[:, 0])
    return paint


# ---------------------------------------------------------------- solids
def axes(a, b, up=(0, 0, 1)):
    """Frame with z from a to b and y leaning toward up."""
    z = norm(V(b) - V(a))
    y = V(up) - z * (V(up) @ z)
    if np.linalg.norm(y) < 1e-5:
        y = V(0, 1, 0) - z * z[1]
        if np.linalg.norm(y) < 1e-5:
            y = V(1, 0, 0) - z * z[0]
    y = norm(y)
    return np.stack([np.cross(y, z), y, z], 1)


def sect(w, h, bev=0.0, mode="all"):
    """Section of half width w and half height h, counter-clockwise.
    mode: all | top (only the upper edges chamfered)."""
    k = min(bev, w * 0.7, h * 0.7)
    if k <= 0:
        return np.array([(w, -h), (w, h), (-w, h), (-w, -h)])
    if mode == "top":
        return np.array([(w, -h), (w, h - k), (w - k, h), (-w + k, h), (-w, h - k), (-w, -h)])
    return np.array([(w, -h + k), (w, h - k), (w - k, h), (-w + k, h), (-w, h - k), (-w, -h + k), (-w + k, -h), (w - k, -h)])


def bar(pen, a, b, w, h=None, up=(0, 0, 1), bev=0.0, mode="all", caps=(True, True), hide=(), taper=1.0, k=(), soft=0.0, r=None):
    """A squared beam from a to b, `w` wide and `h` high (full sizes).
    hide names faces to leave out: '+x' '-x' '+y' '-y' in the beam's frame
    (y along up), or world directions."""
    a, b = V(a), V(b)
    h = w if h is None else h
    L = np.linalg.norm(b - a)
    M = axes(a, b, up)
    S = sect(w / 2, h / 2, bev, mode)
    tp = np.broadcast_to(np.asarray(taper, float), (2,))
    A = np.column_stack([S, np.full(len(S), -L / 2)])
    B = np.column_stack([S * tp, np.full(len(S), L / 2)])
    named = {"+x": V(1, 0, 0), "-x": V(-1, 0, 0), "+y": V(0, 1, 0), "-y": V(0, -1, 0)}
    hid = [named[d] if isinstance(d, str) else M.T @ norm(d) for d in hide]
    F = Faces()
    n = len(S)
    slope = (1 - tp.mean()) * (w + h) / 4 / L
    for i in range(n):
        j = (i + 1) % n
        e = S[j] - S[i]
        o = norm(V(e[1], -e[0], 0))
        if any(o @ d > 0.8 for d in hid):
            continue
        nn = norm(o + V(0, 0, slope))
        if soft and bev <= 0:
            N = [norm(nn + V(q[0] / (w / 2), q[1] / (h / 2), 0) * soft) for q in (S[i], S[j], S[j], S[i])]
        elif bev > 0 and abs(o[0]) > 0.3 and abs(o[1]) > 0.3:
            n0 = norm(nn + (V(np.sign(o[0]), 0, 0) if abs(S[i][0]) > abs(S[j][0]) else V(0, np.sign(o[1]), 0)) * 0.6)
            n1 = norm(nn + (V(np.sign(o[0]), 0, 0) if abs(S[j][0]) > abs(S[i][0]) else V(0, np.sign(o[1]), 0)) * 0.6)
            N = [n0, n1, n1, n0]
        else:
            N = nn
        F.poly([A[i], A[j], B[j], B[i]], N)
    if caps[0]:
        F.poly(A[::-1], (0, 0, -1))
    if caps[1]:
        F.poly(B, (0, 0, 1))
    return pen.add(F.mesh(), M, (a + b) / 2, h=(w / 2, h / 2, L / 2), k=k, r=r)


def blk(pen, c, size, bev=0.0, M=None, hide=(), k=(), cheap=False, r=None):
    """A box of full `size` centred at c."""
    h = V(size) / 2
    return pen.add(cbox(h, bev, hide, edges=not cheap), M, c, h=h, k=k, r=r)


def cyl_(pen, a, b, r0, r1=None, n=8, caps=(False, True), k=(0, 0, 0, 1), flat_=False, ph=0.0):
    a, b = V(a), V(b)
    L = np.linalg.norm(b - a)
    r1 = r0 if r1 is None else r1
    M = frame(b - a)
    m = revolve([(r0, -L / 2), (r1, L / 2)], n, a0=ph, cap0=caps[0], cap1=caps[1], flat=flat_)
    return pen.add(m, M, (a + b) / 2, h=(max(r0, r1), max(r0, r1), L / 2), k=k)


def turned(pen, c, axis, prof, n=8, k=(0, 0, 0, 1), hard=40, flat_=False, ph=0.0, ref=None):
    """A revolved profile about `axis` through c."""
    M = frame(axis, ref)
    return pen.add(revolve(prof, n, a0=ph, hard=hard, flat=flat_), M, c, k=k)


def spike_(pen, a, b, r, n=4, ph=45, flat_=1.0, side=None, k=(0, 0, 0, 1), smooth=False):
    a, b = V(a), V(b)
    F = frame(b - a, side)
    S = ngon(n, r, ph, flat_)
    R = [a + F[:, 0] * x + F[:, 1] * y for x, y in S]
    G = Faces()
    for i in range(n):
        j = (i + 1) % n
        N = None
        if smooth:
            N = [norm(R[i] - a), norm(R[j] - a), norm((R[i] + R[j]) / 2 - a + (b - a) * 0.2)]
        G.poly([R[i], R[j], b], N, [(0, 0), (1, 0), (0.5, 1)])
    return pen.add(G.mesh(), k=k)


def horn_(pen, pts, r, n=6, rows=6, power=0.9, flat_=1.0, side=None, k=(0, 0, 0, 1), tip=0.0, ridge=0.0):
    """A tapered curved horn through points; uv.y runs root to tip."""
    C = spline(pts, rows)
    u = np.linspace(0, 1, rows)
    rr = r * (tip + (1 - tip) * (1 - u) ** power)
    if ridge:
        rr = rr * (1 + ridge * np.where(np.arange(rows) % 2 == 0, 1, -0.5) * (1 - u))
    m = tube_(C, np.stack([rr * flat_, rr], 1), n, side)
    return pen.add(m, k=k)


def tube_(C, rr, n=6, side=None, cap0=False, cap1=False, ph=0.0):
    """Smooth tube through points with uv = (around, along 0..1)."""
    C = np.asarray(C, float)
    rr = np.asarray(rr, float)
    if rr.ndim == 0:
        rr = np.full(len(C), rr)
    if rr.ndim == 1:
        rr = np.stack([rr, rr], 1)
    T = norm(np.gradient(C, axis=0))
    X = frame(T[0], side)[:, 0]
    a = math.radians(ph) + np.arange(n) * TAU / n
    rings, N = [], []
    for i in range(len(C)):
        X = X - T[i] * (X @ T[i]); X = norm(X)
        Y = np.cross(T[i], X)
        D = np.outer(np.cos(a), X) + np.outer(np.sin(a), Y)
        rings.append(C[i] + np.outer(np.cos(a) * rr[i, 0], X) + np.outer(np.sin(a) * rr[i, 1], Y))
        N.append(D)
    rings, N = np.array(rings), np.array(N)
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    L = L / max(L[-1], 1e-9)
    G = Faces()
    for i in range(len(C) - 1):
        for j in range(n):
            j2 = (j + 1) % n
            U = [(j / n, L[i]), ((j + 1) / n, L[i]), ((j + 1) / n, L[i + 1]), (j / n, L[i + 1])]
            if rr[i + 1].max() < 1e-6:
                G.poly([rings[i][j], rings[i][j2], C[i + 1]], [N[i][j], N[i][j2], norm(N[i][j] + N[i][j2] + T[i + 1] * 0.5)], [U[0], U[1], ((j + 0.5) / n, 1.0)])
            else:
                G.poly([rings[i][j], rings[i][j2], rings[i + 1][j2], rings[i + 1][j]], [N[i][j], N[i][j2], N[i + 1][j2], N[i + 1][j]], U)
    if cap0:
        G.poly(rings[0][::-1], -T[0], (0.5, 0))
    if cap1 and rr[-1].max() > 1e-6:
        G.poly(rings[-1], T[-1], (0.5, 1))
    return G.mesh()


def limb_(pen, pts, w, h, n=8, bev=0.3, up=(0, 0, 1), caps=(False, True), k=(), prof=None, smooth=False):
    """A swept beam of full width w and height h (numbers or lists along
    it). uv = (across each face from its middle, along)."""
    C = spline(pts, n) if n != len(pts) else np.asarray(pts, float)
    W = ramp(w, n) / 2; H = ramp(h, n) / 2
    S = sect(1, 1, bev) if prof is None else np.asarray(prof, float)
    T = norm(np.gradient(C, axis=0))
    X = norm(np.cross(T[0], up))
    rings, fr = [], []
    for i in range(n):
        X = norm(X - T[i] * (X @ T[i])); Y = np.cross(X, T[i])
        fr.append((X, Y))
        rings.append(C[i] + np.outer(S[:, 0] * W[i], X) + np.outer(S[:, 1] * H[i], Y))
    rings = np.array(rings)
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    e = np.roll(S, -1, 0) - S
    en = norm(np.stack([e[:, 1], -e[:, 0]], 1))
    vn = norm(en + np.roll(en, 1, 0))
    half = float(max(W.max(), H.max()))
    G = Faces()
    m = len(S)
    for j in range(m):
        j2 = (j + 1) % m
        fw = np.linalg.norm(e[j] * [W.mean(), H.mean()]) / 2
        cham = fw < half * 0.5
        hw = half if not cham else half
        a0, a1 = (-hw, hw) if cham else (-hw + 0.004, hw - 0.004)
        for i in range(n - 1):
            Q = [rings[i][j], rings[i + 1][j], rings[i + 1][j2], rings[i][j2]]
            U = [(a0, along[i]), (a0, along[i + 1]), (a1, along[i + 1]), (a1, along[i])]
            w3 = lambda ii, q: fr[ii][0] * q[0] + fr[ii][1] * q[1]
            if smooth:
                N = [w3(i, vn[j]), w3(i + 1, vn[j]), w3(i + 1, vn[j2]), w3(i, vn[j2])]
            else:
                q0 = norm(en[j] + vn[j] * 0.5) if cham else en[j]
                q1 = norm(en[j] + vn[j2] * 0.5) if cham else en[j]
                N = [w3(i, q0), w3(i + 1, q0), w3(i + 1, q1), w3(i, q1)]
            G.poly(Q, N, U)
    for cap, i, s in ((caps[0], 0, -1), (caps[1], n - 1, 1)):
        if cap:
            Q = list(rings[i]) if s < 0 else list(rings[i][::-1])
            G.poly(Q, T[i] * s, (0, 100.0))
    kk = list(k) + [0] * (4 - len(k))
    kk[2] = half
    return pen.add(G.mesh(), k=kk)


def plate_(pen, outline, o, ex, ey, th, bev=0.0, back_=False, k=(), sides=True, z0=0.0, taper=0.0):
    """An outline extruded `th` along ex x ey from o."""
    ex, ey = norm(ex), norm(ey)
    M = np.stack([ex, ey, np.cross(ex, ey)], 1)
    return pen.add(prism(outline, th, bev, back=back_, sides=sides, z0=z0, taper=taper), M, o, k=k)


def side_plate(pen, outline, x, th, bev=0.0, k=(), both=True):
    """A plate cut from an outline in (y, z), centred on x = x."""
    M = np.array([[0, 0, 1.0], [1, 0, 0], [0, 1, 0]])   # local x->y, y->z, z->x
    return pen.add(prism(outline, th, bev, bev0=bev if both else 0.0, back=both, z0=-th / 2), M, (x, 0, 0), k=k)


def stud_(pen, p, d, r, n=4):
    sc.stud(pen, p, d, r, n)


def knob_(pen, p, r, n=5):
    sc.knob(pen, p, r, n)


# ---------------------------------------------------------------- shells
def shell(prof, n=4, a0=None, c=(0, 0, 0), hard=30.0, flat_=None, gap=0.0):
    """A shell through [(half width, z), ...] around a vertical axis. For
    n = 4 the half width is measured to the middle of each side and the
    sides face the axes. `gap` lifts the first row a hair so that storeys
    stacked in one part come apart."""
    if a0 is None:
        a0 = 180 / n
    s = 1 / math.cos(math.pi / n)
    prof = [(r * s, z) for r, z in prof]
    if gap:
        prof[0] = (prof[0][0], prof[0][1] + gap)
    return revolve(prof, n, a0=a0, c=c, hard=hard, flat=(n <= 8) if flat_ is None else flat_)


def lid(r, z, n=4, up=True, c=(0, 0)):
    s = 1 / math.cos(math.pi / n)
    pts = [polar(180 / n + i * 360 / n, r * s, 0, c)[:2] for i in range(n)]
    return flatpoly(pts, z, flip=not up)


def ringtop(r0, r1, z, n=4, c=(0, 0)):
    return shell([(r1, z), (r0, z)], n, c=(c[0], c[1], 0))


def wallpaint(C, pal=STONE, top=None, **kw):
    """Masonry on walls; `top` paints upward faces."""
    kw.setdefault("gap", 0.007)
    kw.setdefault("bev", 0.02)

    def f(t):
        s, z = sc.box_s(t)
        c = masonry(C, s, z, t.p, pal, **kw)
        up = t.n[:, 2] > 0.75
        if up.any() and top is not None:
            c[up] = top(t)[up]
        dn = t.n[:, 2] < -0.6
        c[dn] *= 0.6
        return c
    return f


def courses(h, w, seed=0, z0=0.0, span=6.0, rows=30, jitter=0.3):
    return Courses(span, h, w, rows=rows, seed=seed, z0=z0, jitter=jitter)


def deckpaint(pal=OAK, tone=0.5, width=0.085, ang=0.0, seed=2, length=0.55, rim=None, shade=None):
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))

    def f(t):
        s, z = t.x * ca - t.y * sa, t.x * sa + t.y * ca
        c = planks(s, z, t.p, width, pal, tone, 0.12, seed, length, 0.006, 0.9)
        if rim is not None:
            c = c * (0.7 + 0.3 * sstep(0, 0.08, rim(t)))[:, None]
        if shade is not None:
            r = np.hypot(t.x, t.y)
            c = c * (0.72 + 0.28 * sstep(shade * 0.6, shade * 1.3, r))[:, None]
        return c
    return f


# ---------------------------------------------------------------- cloth
def hang(K, top, d, w, h, emblem="lily", cloth=RED, trim=GILT, still=False, amp=1.3, ph=None, rod="gold", reach=0.05,
         tail="point", bow=0.0, texel=1.5, mark=0.62, nv=None, knobs=True, whole=True, nu=None):
    """A banner on a rod. `top` is where the cloth hangs; `reach` is how
    far behind it the wall stands."""
    top, d = V(top), norm(V(d[0], d[1], 0))
    X = np.cross(UP, d)
    i = len(K.flags)
    ph = (i * 0.37) % 1 if ph is None else ph
    if rod:
        pen = K[rod]
        rr = min(0.014, max(0.01, w * 0.045))
        bar(pen, top - X * (w / 2 + 0.02) + UP * 0.005, top + X * (w / 2 + 0.02) + UP * 0.005, rr * 2, rr * 2, up=UP, caps=(not knobs, not knobs), soft=0.6)
        for s in (-1, 1):
            e = top + X * s * (w / 2 + 0.02) + UP * 0.005
            if knobs:
                spike_(pen, e, e + X * s * rr * 3.0, rr * 1.9, 4)
            if reach and (knobs or s > 0 or w > 0.2):
                q = top + X * s * w * 0.36 + UP * 0.005
                bar(pen, q, q - d * reach, rr * 1.6, rr * 1.6, caps=(False, False), hide=("-y",))
    names = sc.banner(K.T, K.T.rig, top, d, w, h, emblem, tail=tail, bones=2, name=f"flag{i}_", amp=amp, ph=ph,
                      nu=nu or (4 if w > 0.16 else 2), nv=nv or (4 if not still else 3), cloth=cloth, trim=trim, texel=texel, mark=mark, still=still, bow=bow)
    K.flags.append(names)
    if hasattr(K.T, "tie"):
        K.T.tie(top - UP * 0.02 - d * reach * 0.4, 0.09, names[:1], whole=whole)
    return names


# ---------------------------------------------------------------- gears
def gear_mesh(R, teeth, th, depth=None, hub=0.3, back_=False, hole=0.0):
    """A cog in local xy, its face toward +z, from z = 0 to th."""
    depth = depth or R * 0.22
    r0 = R - depth
    pts = []
    for i in range(teeth):
        a = i * TAU / teeth
        s = TAU / teeth
        for f, r in ((-0.32, r0), (-0.17, R), (0.17, R), (0.32, r0)):
            pts.append((r * math.cos(a + f * s), r * math.sin(a + f * s)))
    P = np.array(pts)
    n = len(P)
    G = Faces()
    A = np.column_stack([P, np.zeros(n)]); B = np.column_stack([P, np.full(n, th)])
    for i in range(n):
        j = (i + 1) % n
        G.poly([A[i], A[j], B[j], B[i]])
    # face as a fan around an inner ring
    inner = np.array([(r0 * 0.8 * math.cos(i * TAU / teeth), r0 * 0.8 * math.sin(i * TAU / teeth), th) for i in range(teeth)])
    for i in range(teeth):
        q = [B[4 * i + k] for k in range(4)] + [B[(4 * i + 4) % n]]
        c0, c1 = inner[i], inner[(i + 1) % teeth]
        G.poly([c0, q[0], q[1]], UP); G.poly([c0, q[1], q[2]], UP); G.poly([c0, q[2], q[3]], UP)
        G.poly([c0, q[3], c1], UP); G.poly([c1, q[3], q[4]], UP)
    G.poly(inner, UP)
    if back_:
        G.poly([(*p, 0) for p in P[::4][::-1]], -UP)
    return G.mesh()


def gearpaint(pal=BRASS, spokes=5):
    """Cog faces: rim, dark gaps between spokes, hub. L.h[0] is the radius."""
    def paint(t, L):
        R = L.h[:, 0]
        x, y = L.q[:, 0] / R, L.q[:, 1] / R
        r = np.hypot(x, y)
        a = np.arctan2(y, x)
        face = L.n[:, 2] > 0.7
        v = 0.55 + 0.2 * t.n[:, 2] + (fbm(t.p, 20, 2, 4) - 0.5) * 0.3 + L.k[:, 0]
        sp = np.abs(((a / TAU * spokes) % 1) - 0.5) * 2   # 1 on a spoke
        gapm = sstep(0.62, 0.55, sp) * sstep(0.30, 0.36, r) * sstep(0.64, 0.58, r) * face
        v = v + face * (0.18 * sstep(0.62, 0.7, r) * sstep(0.8, 0.72, r) + 0.15 * sstep(0.3, 0.22, r) - 0.3 * sstep(0.12, 0.08, r))
        c = ramp3(pal, v)
        return over(c, "#1e140c", gapm * 0.85)
    return paint


def gear(pen, c, d, R, teeth=8, th=0.03, k=(), hub=None, back_=False, spin=0.0, up=(0, 0, 1)):
    M = facing(d, up) @ axis_angle((0, 0, 1), spin)
    pen.add(gear_mesh(R, teeth, th, back_=back_), M, c, h=(R, R, th), k=k)
    if hub is not None:
        turned(hub, V(c) + norm(d) * th, d, [(R * 0.26, 0), (R * 0.2, th * 0.8), (0, th * 0.9)], 6)


# ---------------------------------------------------------------- the engine
def cord(T, a, b, ba, bb, r, mat, n=3):
    """A taut cord from a on bone ba to b on bone bb."""
    a, b = V(a), V(b)
    F = frame(b - a)
    S = ngon(n, r, 90)
    R = [F[:, 0] * x + F[:, 1] * y for x, y in S]
    G = Faces()
    for i in range(n):
        j = (i + 1) % n
        G.poly([a + R[i], a + R[j], b + R[j], b + R[i]], [R[i], R[j], R[j], R[i]])
    m = G.mesh()
    w = ((m.v - a) @ (b - a)) / ((b - a) @ (b - a))
    w = np.clip(w, 0, 1)
    T.add(m, {ba: 1 - w, bb: w}, mat, texel=0.4, ao=0.2)


def cordmat(c="#2e2620", c2="#5a4a3a"):
    return painted(lambda t: ramp3((c, c2), 0.5 + 0.5 * t.n[:, 2]), 0.1)


def broadhead(c, L, hw, th, barbs=0.0, d=(0, 1, 0), side=(1, 0, 0)):
    """A ridged spear head from c along d. uv.x runs from the ridge to the edge."""
    c, d, side = V(c), norm(d), norm(side)
    up = np.cross(side, d)
    G = Faces()
    P = lambda a, x, z: c + d * a * L + side * x * hw + up * z * th
    tip = P(1, 0, 0)
    # stations: (along at edge, along at ridge, width, thickness)
    st = [(0.0, 0.0, 0.3, 0.6), (0.30 - 0.32 * barbs, 0.30, 1.0, 1.0), (0.62, 0.62, 0.55, 0.6)]
    def ring_(s):
        e, m, w, t = s
        return [P(e, w, 0), P(m, 0, t), P(e, -w, 0), P(m, 0, -t)]
    R = [ring_(s) for s in st]
    U = [1, 0, 1, 0]
    for k in range(len(R) - 1):
        for i in range(4):
            j = (i + 1) % 4
            G.poly([R[k][i], R[k + 1][i], R[k + 1][j], R[k][j]], None, [(U[i], st[k][1]), (U[i], st[k + 1][1]), (U[j], st[k + 1][1]), (U[j], st[k][1])])
    for i in range(4):
        j = (i + 1) % 4
        G.poly([R[-1][i], tip, R[-1][j]], None, [(U[i], 0.62), (0.5, 1), (U[j], 0.62)])
    G.poly(R[0], -d, (0, -0.3))
    return G.mesh()


def cheaphead(c, L, hw, th, d=(0, 1, 0), side=(1, 0, 0)):
    """A six sided dart head for spare bolts."""
    c, d, side = V(c), norm(d), norm(side)
    up = np.cross(side, d)
    R = [c + d * L * 0.25 + side * hw, c + d * L * 0.35 + up * th, c + d * L * 0.25 - side * hw, c + d * L * 0.35 - up * th]
    tip, U = c + d * L, [1, 0, 1, 0]
    G = Faces()
    for i in range(4):
        j = (i + 1) % 4
        G.poly([R[i], tip, R[j]], None, [(U[i], 0.3), (0.5, 1), (U[j], 0.3)])
        G.poly([R[j], c, R[i]], None, [(U[j], 0.3), (0.5, 0), (U[i], 0.3)])
    return G.mesh()


def bolt(K, y0, y1, z, r=0.02, head=0.2, hw=0.075, shaft="steel", tip="head", fl="fletch", collar=None, x=0.0, barbs=0.5, vanes=2, vl=0.16, n=5):
    """A heavy bolt lying along +y from its nock at y0 to its point at y1."""
    yb = y1 - head
    cyl_(K[shaft], (x, y0, z), (x, yb + 0.02, z), r, r, n, caps=(True, False), k=(0.05, 0, 0, 1))
    K.put(tip, broadhead((x, yb, z), head, hw, hw * 0.5, barbs))
    if collar:
        turned(K[collar], (x, yb - 0.05, z), (0, 1, 0), [(r * 1.05, 0), (r * 1.7, 0.03), (r * 1.0, 0.07)], 5)
    if fl:
        G = Faces()
        angs = {2: (20, 160), 3: (90, 210, 330), 4: (30, 150, 210, 330)}[vanes]
        for a in angs:
            a = math.radians(a)
            d = V(math.cos(a), 0, math.sin(a))
            o = V(x, y0 + 0.035, z)
            vh = r + hw * 0.62
            G.poly([o + d * r * 0.8 + V(0, 0.02, 0), o + d * vh - V(0, 0.02, 0), o + d * vh + V(0, vl * 0.5, 0), o + d * r * 0.8 + V(0, vl, 0)], None,
                   [(0, 0), (1, 0), (1, 0.5), (0, 1)])
        K.put(fl, G.mesh())


def headpaint(pal=STEEL):
    def paint(t, L):
        e = np.clip(L.a, 0, 1)
        v = 0.5 + 0.1 * t.n[:, 2] + 0.35 * sstep(0.75, 1.0, e) + 0.1 * np.clip(L.b, 0, 1) - 0.15 * sstep(0.35, 0.0, e) + (noise(t.p, 40, 2) - 0.5) * 0.15
        v = v - 0.2 * (L.b < -0.01)
        return ramp3(pal, v)
    return paint


def vanepaint(pal=RED, tipc="#f0e0c0"):
    def paint(t, L):
        c = ramp3(pal, 0.45 + 0.3 * L.a + 0.1 * np.sin(L.b * 30 + L.a * 8))
        return over(c, tipc, sstep(0.72, 0.8, L.a) * 0.8) if tipc else c
    return paint


def wheel(K, c, R, spokes=4, rim="iron", arm="wood", hub="iron", w=0.03, handles=True, n=10):
    """A spoked windlass wheel in the yz plane, centred at c."""
    c = V(c)
    s = 1 if c[0] >= 0 else -1
    if rim:
        turned(K[rim], c, (1, 0, 0), [(R - w * 0.5, -w * 0.7), (R, 0), (R - w * 0.5, w * 0.7), (R - w, 0), (R - w * 0.5, -w * 0.7)], n, hard=100)
    for i in range(spokes):
        a = i * TAU / spokes + 0.4
        d = V(0, math.cos(a), math.sin(a))
        ext = R + (0.045 if handles else -w * 0.5)
        bar(K[arm], c + d * 0.01, c + d * ext, w * 0.9, w * 0.9, up=(1, 0, 0), caps=(False, handles), taper=0.8)
    cyl_(K[hub], c - V(s * 0.05, 0, 0), c + V(s * 0.03, 0, 0), R * 0.32, R * 0.28, 6, caps=(False, True))


class Engine:
    """The rig and motion of one ballista. Geometry is authored in the
    engine's own frame: origin at the trunnion, +y forward, z = 0 on the
    axis of the stock."""

    def __init__(self, K, deck, lift, y=0.0, lo=-20, hi=35, drop=0.06, back_=0.0, parent="aim"):
        """The trunnion stands `lift` over the deck, `drop` below the axis
        of the stock and `back_` behind the origin of the engine frame."""
        self.K, self.T = K, K.T
        self.deck = deck
        self.piv = V(0, y, deck + lift)
        self.o = self.piv + V(0, back_, drop)
        self.shift = back_
        self.pz, self.g = -drop, -drop - lift
        T = self.T
        T.aim((0, 0, deck + 0.2))
        T.tilt(self.piv, parent=parent, lo=lo, hi=hi)
        T.bone("stock", "tilt", self.piv, self.piv + V(0, 0.3, 0))
        self.nk = None

    @contextmanager
    def frame(self, bone="stock", sym=None):
        """The engine frame; parts on "aim" are centred under the trunnion."""
        o = self.o - V(0, self.shift, 0) if bone == "aim" else self.o
        old, self.K.mx = self.K.mx, self.o[0]
        try:
            with self.K.on(bone, o=o, sym=sym):
                yield self.K
        finally:
            self.K.mx = old

    def w(self, p):
        return self.o + V(p)

    def bone(self, name, parent, p, q=None, sym=False):
        if sym and abs(self.o[0]) > 1e-9:
            # mirrored about the engine's own middle
            F = V(-1, 1, 1)
            self.T.bone(name, parent, self.w(p), None if q is None else self.w(q))
            self.T.bone(other(name), other(parent), self.w(V(p) * F), None if q is None else self.w(V(q) * F))
            return
        self.T.bone(name, parent, self.w(p), None if q is None else self.w(q), sym=sym)

    # ---- the bow
    def bow(self, path, nock, swing=22.0, split=0.5, share=0.45, slack=0.0, pre="", parent="stock", x=0.0, two=True):
        """Rig a bow whose right limb runs through `path` (drawn) and whose
        string is held at y = nock. `swing` degrees open each limb."""
        P = np.asarray(path, float) + V(x, 0, 0)
        C = spline(P, 25)
        self.C = C
        root, tip = C[0], C[-1]
        mid = C[int(24 * split)]
        z = tip[2]
        self.pre, self.two, self.swing, self.share, self.x = pre, two, swing, share, x
        self.a1, self.a2, self.nk = pre + "arm", pre + "arm2", pre + "nock"
        self.bone(self.a1 + ".R", parent, root, mid if two else tip, sym=True)
        if two:
            self.bone(self.a2 + ".R", self.a1 + ".R", mid, tip, sym=True)
        self.root, self.mid, self.tip = root, mid, tip
        self.nock = V(x, nock, z)
        self.bone(self.nk, parent, self.nock, self.nock + V(0, 0.1, 0))
        self.L = np.linalg.norm(tip - self.nock)
        t1 = self.tip_at(1.0)
        self.free = t1[1] - slack
        return self

    def angles(self, u):
        a = self.swing * u
        return (a * (1 - self.share), a * self.share) if self.two else (a, 0.0)

    def tip_at(self, u):
        a, b = self.angles(u)
        A, B = rotm(0, 0, a), rotm(0, 0, b)
        if self.two:
            return self.root + A @ (self.mid - self.root + B @ (self.tip - self.mid))
        return self.root + A @ (self.tip - self.root)

    def nock_y(self, u):
        """Where the nock sits for an opening u (0 drawn, 1 loosed)."""
        t = self.tip_at(u)
        dx = t[0] - self.x
        taut = t[1] - math.sqrt(max(self.L ** 2 - dx * dx, 0.0))
        # blend from the taut length toward the loosed position
        free = t[1] - (self.tip_at(1.0)[1] - self.free)
        k = min(1.0, max(0.0, u))
        return lerp(taut, free, k * k * (3 - 2 * k)) if u > 0 else taut

    def weights(self, side="R", parent="stock"):
        C = self.C * (V(1, 1, 1) if side == "R" else V(-1, 1, 1))
        if side != "R":
            C = self.C.copy(); C[:, 0] = 2 * self.x - C[:, 0]
        C = C + self.o

        def f(P):
            d = np.linalg.norm(P[:, None] - C[None], axis=2)
            s = d.argmin(1) / 24
            w0 = 1 - sstep(0.0, 0.16, s)
            if not self.two:
                return {parent: w0, f"{self.a1}.{side}": 1 - w0}
            w2 = sstep(0.36, 0.64, s)
            return {parent: w0, f"{self.a1}.{side}": (1 - w0) * (1 - w2), f"{self.a2}.{side}": w2}
        return f

    def limbs(self, stuff, w, h, n=9, bev=0.35, parent="stock", prof=None, k=(), smooth=False, caps=(False, True)):
        """Both limbs, skinned to bend."""
        for side in "RL":
            C = self.C if side == "R" else self.C * V(-1, 1, 1) + V(2 * self.x, 0, 0)
            name = f"{self.pre}limb.{side}"
            with self.frame(name):
                limb_(self.K[stuff], C, w, h, n, bev, k=k, prof=prof, smooth=smooth, caps=caps)
            b = self.K.batches.pop((stuff, name))
            b.emit(self.T, self.weights(side, parent))

    def on_limb(self, s):
        """Point and direction along the right limb at s in 0..1."""
        i = min(int(s * 24), 23)
        f = s * 24 - i
        return lerp(self.C[i], self.C[i + 1], f) - V(self.x, 0, 0), norm(self.C[i + 1] - self.C[i])

    def tipbone(self):
        return (self.a2 if self.two else self.a1) + ".R"

    def strings(self, r=0.011, mat=None, at=None):
        mat = mat or cordmat()
        t = self.tip if at is None else V(at) + V(self.x, 0, 0)
        for side, sg in (("R", 1), ("L", -1)):
            q = V(self.x + sg * (t[0] - self.x), t[1], t[2])
            cord(self.T, self.w(q), self.w(self.nock), other(self.tipbone()) if sg < 0 else self.tipbone(), self.nk, r, mat)

    def sub(self, dy=0.0, dz=0.0, dx=0.0):
        """Another bow on the same engine, shifted in the engine frame."""
        o = Engine.__new__(Engine)
        o.__dict__.update(self.__dict__)
        o.o = self.o + V(dx, dy, dz)
        return o

    def draw(self, p, u, buzz=0.0):
        """Pose the bow: u = 0 drawn, 1 loosed, < 0 overdrawn."""
        a, b = self.angles(u)
        p.rot(self.a1 + ".R", yaw=a); p.rot(self.a1 + ".L", yaw=-a)
        if self.two:
            p.rot(self.a2 + ".R", yaw=b); p.rot(self.a2 + ".L", yaw=-b)
        p.move(self.nk, 0, self.nock_y(u) - self.nock[1], buzz)

    def travel(self, u):
        return self.nock_y(u) - self.nock[1]


def ratchet(u, n=4, hold=0.35):
    """Progress in n pulls with short rests."""
    u = min(1.0, max(0.0, u)) * n
    i = min(int(u), n - 1)
    return (i + ease((u - i) / (1 - hold))) / n


def flourish(E, flags=(), crew=(), extra=None, bows=None, spin=160):
    """Character for the stock clips: the engine swings into place and
    draws, cloth unfurls, the crew hops aboard, and the wreck lets fly."""
    T = E.T
    bows = bows or [E]

    def unfurl(p, t, a):
        for i, names in enumerate(flags):
            if names:
                s = back(lin(t, a + 0.03 * (i % 4), min(1.0, a + 0.25 + 0.03 * (i % 4))), 1.5)
                p.scale(names[0], max(TINY, s))

    def draw(p, u):
        for b in bows:
            b.draw(p, u)

    def build(p, t):
        s = lin(t, 0.6, 0.95)
        p.rot("stock", pitch=-20 * (1 - back(s, 2.0)))
        draw(p, 1 - back(lin(t, 0.68, 0.95), 1.2))
        if p.has("bolt"):
            p.scale("bolt", max(TINY, snap(t, 0.82, 0.95)))
        unfurl(p, t, 0.6)
        for i, c in enumerate(crew):
            c.pop(p, "build", t, 0.03 * i)
        if extra: extra(p, "build", t)

    def upgrade(p, t):
        p.rot("aim", yaw=spin * (1 - snap(t, 0.15, 0.8, 3)))
        p.rot("stock", pitch=-15 * bump(t, 0.3, 0.55, 0.95))
        draw(p, 0.8 * (1 - back(lin(t, 0.5, 0.95), 1.5)))
        if p.has("bolt"):
            p.scale("bolt", max(TINY, snap(t, 0.75, 0.92)))
        unfurl(p, t, 0.5)
        for i, c in enumerate(crew):
            c.pop(p, "upgrade", t, 0.06 * i)
        if extra: extra(p, "upgrade", t)

    def sell(p, t):
        draw(p, snap(t, 0.05, 0.15) + 0.1 * bounce(t, 0.15, 0.5, 3))
        p.rot("stock", pitch=22 * fall(t, 0.15, 0.5), roll=14 * fall(t, 0.2, 0.55), yaw=25 * seg(t, 0.1, 0.6))
        if p.has("bolt"):
            p.scale("bolt", max(TINY, 1 - lin(t, 0.08, 0.14)))
        for i, c in enumerate(crew):
            c.pop(p, "sell", t, 0.05 * i)
        if extra: extra(p, "sell", t)
    T.also("build", build); T.also("upgrade", upgrade); T.also("sell", sell)


# ---------------------------------------------------------------- bone, horns and wings
BONE = ("#6a5236", "#a88c62", "#d6c09a", "#eee0c0", "#fff6e0")


def hornpaint(root="#7a6040", mid="#d2bc92", tip="#f6ecd2", rings=8, amt=0.5):
    def paint(t, L):
        v = np.clip(L.b, 0, 1)
        c = ramp3((root, mid, tip), v * 1.1 + 0.1 * t.n[:, 2] + L.k[:, 0])
        if rings:
            r = (v * rings + 0.12 * np.sin(L.a * TAU)) % 1.0
            g = (1 - sstep(0.0, 0.25, r)) * (1 - sstep(0.55, 0.95, v)) * amt
            c = over(c, rgb(root) * 0.6, g)
            c = c * (1 + 0.1 * sstep(0.5, 0.9, r) * (1 - v))[:, None]
        return c * (1 + (noise(t.p, 30, 5) - 0.5) * 0.12)[:, None]
    return paint


def xform(shape, R, o, s=1.0):
    """A distance shape modelled in a local frame, placed by R, o and s."""
    R, o = np.asarray(R, float), V(o)
    C = np.array([[x, y, z] for x in (shape.lo[0], shape.hi[0]) for y in (shape.lo[1], shape.hi[1]) for z in (shape.lo[2], shape.hi[2])])
    W = (C * s) @ R.T + o
    from .geo import Shape
    Ri = np.linalg.inv(R)
    return Shape(lambda P: shape.f(((P - o) @ Ri.T) / s) * s, W.min(0), W.max(0))


def dragon_skull(K, o, s=0.7, pitch=50, bone="skull", jaw="jaw", gape=14, tris=760, eye=("#7a1000", "#e04a00", "#ffa020"), clip=None, wide=1.0):
    """A great dragon skull. Local frame: origin behind the cranium, +y
    along the snout (one unit long), +z up. Returns a dict of landmarks."""
    from .geo import ball, limb
    from .beasts import wedge as wdg, Skin
    T = K.T
    R = rotm(pitch) @ np.diag([wide, 1.0, 1.0])
    Ri = np.linalg.inv(R)
    o = V(o)
    W = lambda *p: o + R @ (V(*p) * s)
    X = lambda sh: xform(sh, R, o, s)
    loc = lambda P: ((P - o) @ Ri.T) / s
    T.bone(bone, "root", W(0, 0.1, 0), W(0, 0.8, 0))
    hinge = V(0, 0.12, -0.16)
    J = rotm(gape)
    jo = hinge - J @ hinge
    RJ = R @ J
    RJi = np.linalg.inv(RJ)
    oj = o + R @ (jo * s)
    WJ = lambda *p: oj + RJ @ (V(*p) * s)
    XJ = lambda sh: xform(sh, RJ, oj, s)
    T.bone(jaw, bone, W(*hinge), WJ(0, 0.8, -0.2))

    EY = V(0.25, 0.36, 0.06)
    look = norm(V(0.75, 0.45, 0.5))
    NO = V(0.065, 0.86, 0.06)
    FE = V(0.17, 0.60, -0.02)

    def bonecol(t):
        q = loc(t.p)
        ax = np.abs(q[:, 0])
        m = np.column_stack([ax, q[:, 1], q[:, 2]])
        k = 0.58 + (fbm(t.p, 9, 3, 4) - 0.5) * 0.5 + 0.12 * t.n[:, 2]
        # chevron plates down the brow and snout
        a = (q[:, 1] * 7.5 - ax * 5.0)
        f = a % 1.0
        topm = sstep(-0.02, 0.1, q[:, 2]) * sstep(0.32, 0.2, ax)
        k = k + topm * (0.16 * (f - 0.5) - 0.3 * (1 - sstep(0.0, 0.1, f)))
        k = k - topm * 0.25 * (1 - sstep(0.0, 0.015, ax))
        # cracks
        d1, gp, cid = cells(t.p * [1, 1, 0.8], 11, 7)
        k = k - 0.22 * (1 - sstep(0.0, 0.06, gp)) * sstep(0.45, 0.6, noise(t.p, 6, 2)) + (cid - 0.5) * 0.08
        k = k - 0.2 * sstep(-0.05, -0.2, q[:, 2])
        de = np.linalg.norm((m - EY) / V(0.16, 0.17, 0.13), axis=1)
        k = k - 0.3 * sstep(1.5, 0.8, de)
        c = ramp3(BONE, k)
        return c
    bm = Mat(bonecol, "bone", pattern="none", gloss=0.3)
    hole = Mat("#1c100c", "matte", gloss=0.0)

    S = T.sculpt(k=0.035 * s, tris=tris, res=0.011 * s / 0.7 * 0.8, texel=1.7, name="skull", soft=0.006)
    add = lambda sh, k=0.04, sym=False: S.add(X(sh), bone, bm, k=k * s, sym=sym)
    sub = lambda sh, k=0.015, sym=False, m=hole: S.sub(X(sh), m, k=k * s, sym=sym)
    # cranium
    add(ball((0, 0.14, 0.04), (0.27, 0.24, 0.2)))
    add(wdg((0, 0.05, 0.03), (0, 0.45, 0.02), 0.27, 0.2, 0.17, 0.13, 0.08))
    # snout
    add(wdg((0, 0.38, -0.01), (0, 0.93, -0.07), 0.19, 0.085, 0.13, 0.085, 0.06), 0.06)
    add(ball((0, 0.9, -0.06), (0.1, 0.1, 0.09)), 0.04)
    # nasal ridge and crest
    add(limb((0, 0.1, 0.22), (0, 0.5, 0.15), 0.07, 0.05), 0.04)
    add(limb((0, 0.5, 0.14), (0, 0.92, 0.03), 0.045, 0.035), 0.03)
    # brows
    add(limb((0.1, 0.5, 0.12), (0.27, 0.36, 0.19), 0.05, 0.075), 0.03, True)
    add(limb((0.27, 0.36, 0.19), (0.3, 0.16, 0.2), 0.075, 0.07), 0.03, True)
    # cheekbones
    add(limb((0.17, 0.52, -0.07), (0.31, 0.3, -0.06), 0.045, 0.06), 0.03, True)
    add(limb((0.31, 0.3, -0.06), (0.3, 0.1, -0.1), 0.06, 0.07), 0.03, True)
    # upper jaw line
    add(limb((0.2, 0.3, -0.12), (0.08, 0.92, -0.14), 0.06, 0.045), 0.04, True)
    # horn roots
    add(ball((0.2, 0.08, 0.17), (0.11, 0.12, 0.1)), 0.04, True)
    # sockets
    EF = facing(look, (0, -1, 0.3))
    sub(ball(EY + look * 0.03, (0.1, 0.13, 0.11), EF @ axis_angle((0, 0, 1), -25)), 0.015, True)
    sub(ball(NO + V(0.01, 0.02, 0.03), (0.035, 0.075, 0.06), rotm(10, 0, 12)), 0.01, True)
    sub(ball(FE + V(0.03, 0, 0), (0.06, 0.09, 0.04), rotm(8)), 0.012, True)
    sub(ball((0.33, 0.14, 0.05), (0.07, 0.08, 0.07)), 0.015, True)
    # hollow palate
    sub(wdg((0, 0.3, -0.2), (0, 0.85, -0.2), 0.13, 0.04, 0.07, 0.06, 0.03), 0.01)
    if clip is not None:
        S.sub(clip, None, k=0.0)

    # lower jaw
    def jawcol(t):
        q = ((t.p - oj) @ RJi.T) / s
        k = 0.5 + (fbm(t.p, 10, 2, 8) - 0.5) * 0.5 + 0.1 * t.n[:, 2] - 0.15 * sstep(-0.2, -0.3, q[:, 2])
        return ramp3(BONE, k)
    jm = Mat(jawcol, "bone", pattern="none", gloss=0.3)
    SJ = T.sculpt(k=0.03 * s, tris=int(tris * 0.3), res=0.012 * s / 0.7 * 0.8, texel=1.2, name="jaw")
    jadd = lambda sh, k=0.03, sym=False: SJ.add(XJ(sh), jaw, jm, k=k * s, sym=sym)
    jadd(wdg((0.25, 0.1, -0.22), (0.17, 0.45, -0.25), 0.05, 0.045, 0.09, 0.06, 0.035), 0.03, True)
    jadd(wdg((0.17, 0.45, -0.25), (0.06, 0.9, -0.23), 0.045, 0.04, 0.06, 0.05, 0.03), 0.03, True)
    jadd(ball((0, 0.9, -0.24), (0.08, 0.07, 0.055)), 0.03)
    jadd(limb((0.24, 0.12, -0.2), (0.26, 0.12, -0.1), 0.06, 0.05), 0.03, True)

    # teeth
    F = K["fang"]
    with K.on(bone, R, o, sym=True):
        for i, (y, ln, r) in enumerate(((0.42, 0.1, 0.035), (0.53, 0.12, 0.038), (0.64, 0.11, 0.036), (0.75, 0.13, 0.04), (0.86, 0.2, 0.05))):
            x = np.interp(y, [0.3, 0.92], [0.21, 0.09])
            b = V(x, y, -0.13)
            horn_(F, [b * s, (b + V(0.015, 0.01, -ln * 0.6)) * s, (b + V(0.01, -0.02, -ln - 0.03)) * s], r * s, 4, 3)
        b = V(0.04, 0.96, -0.12)
        spike_(F, b * s, (b + V(0.005, 0.02, -0.14)) * s, 0.032 * s, 4, smooth=True)
    with K.on(jaw, RJ, oj, sym=True):
        for y, ln, r in ((0.48, 0.09, 0.03), (0.6, 0.1, 0.032), (0.71, 0.1, 0.032), (0.82, 0.14, 0.038)):
            x = np.interp(y, [0.45, 0.9], [0.17, 0.07])
            b = V(x, y, -0.22)
            spike_(F, b * s, (b + V(0.01, 0.0, ln + 0.03)) * s, r * s, 4, smooth=True)

    # embers deep in the sockets
    ec = EY - look * 0.035
    if eye:
        K.def_("ember", lambda t, L: ramp3(eye, 1.1 - np.linalg.norm(L.q / L.h, axis=1) * 0.9 + 0.3 * (L.n @ look)), glow=0.9, gloss=0, ao=0, texel=1.5)
        with K.on(bone, R, o, sym=True):
            K.put("ember", blob_((0, 0, 0), 0.05 * s, 6, 3), None, ec * s, h=(0.05 * s,) * 3)
    return dict(W=W, WJ=WJ, R=R, o=o, s=s, eye=W(*ec), look=norm(R @ look), skin=Skin(S), RJ=RJ, oj=oj)


class Wings:
    """A pair of bat wings on two bones each. The layout is drawn flat:
    a runs outward along `span`, b toward the leading edge along `lead`."""

    def __init__(self, K, parent, root, span, lead, wrist, fingers, anchor, scale=1.0, name="wing", o=(0, 0, 0)):
        self.K, self.T, self.parent = K, K.T, parent
        self.o = V(o) + V(root)
        A = norm(span); B = norm(V(lead) - A * (V(lead) @ A))
        self.A, self.B, self.N, self.k = A, B, np.cross(A, B), scale
        self.w2 = V(wrist)
        self.S, self.Wr = self.o, self.p(self.w2)
        self.F = []
        for ang, ln, bow in fingers:
            r = math.radians(ang); d = V(math.cos(r), math.sin(r)); q = V(-d[1], d[0])
            self.F.append([self.w2 + d * ln * u + q * bow * ln * 4 * u * (1 - u) for u in np.linspace(0, 1, 9)])
        self.anchor = V(o) + V(anchor)
        self.b1, self.b2 = name + ".R", name + "2.R"
        self.T.bone(self.b1, parent, self.S, self.Wr, sym=True)
        self.T.bone(self.b2, self.b1, self.Wr, self.p(self.F[1][-1]), sym=True)

    def p(self, q, c=0.0):
        return self.o + (self.A * q[0] + self.B * q[1] + self.N * c) * self.k

    def f(self, i, u):
        x = min(max(u, 0), 1) * 8; j = min(int(x), 7)
        return lerp(self.F[i][j], self.F[i][j + 1], x - j)

    def build(self, skin_pal, spar_mat, claw_mat, r=0.03, scallop=0.28, rows=3, cols=3, n=5, edge=None):
        T = self.T
        nf = len(self.F)
        Wt = []
        us = np.linspace(0.06, 1, rows + 1)
        colsl = []
        for i in range(nf):
            inner = i == nf - 1
            for c in range(cols + (1 if inner else 0)):
                fr = c / cols
                bow = math.sin(math.pi * fr)
                colm = []
                for u in us:
                    if inner:
                        A_ = self.p(self.f(i, u))
                        # rail from wrist to shoulder to anchor
                        L1 = np.linalg.norm(self.S - self.Wr); L2 = np.linalg.norm(self.anchor - self.S)
                        d = u * (L1 + L2)
                        B_ = lerp(self.Wr, self.S, d / L1) if d < L1 else lerp(self.S, self.anchor, (d - L1) / L2)
                        q = lerp(A_, B_, fr)
                        mid = lerp(self.p(self.f(i, 1)), self.anchor, fr)
                        q = q + (lerp(self.Wr, self.S, 0.5) - mid) * scallop * 0.9 * bow * u ** 2
                        w2 = (1 - fr) * 1.0
                        w0 = fr * max(0.0, (d - L1 * 0.6) / (L2 + L1 * 0.4))
                    else:
                        uu = 0.06 + (u - 0.06) * (1 - scallop * bow ** 0.8)
                        q = self.p(lerp(self.f(i, uu), self.f(i + 1, uu), fr), 0.05 * bow * math.sin(math.pi * min(1, u * 0.8)))
                        w2, w0 = 1.0, 0.0
                    colm.append((q, (i + fr, u), (w2 * (1 - w0), w0)))
                colsl.append(colm)
        G = np.array([[c[r_][0] for c in colsl] for r_ in range(len(us))])
        U = np.array([[c[r_][1] for c in colsl] for r_ in range(len(us))])
        Wt = np.array([c[r_][2] for r_ in range(len(us)) for c in colsl])
        m = grid(G, False, uv=U)
        t = m.v[m.f]
        if np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]).sum(0) @ self.N < 0:
            m.f = m.f[:, ::-1].copy()

        def paint(tx):
            i = np.minimum(np.floor(tx.u), nf - 1); fr = tx.u - i; u = tx.v
            mid = np.sin(np.pi * np.clip(fr, 0, 1))
            k = 0.15 + 0.6 * mid ** 0.8 * sstep(0.05, 0.6, u) + (fbm(tx.p, 8, 2, 3) - 0.5) * 0.5
            x = np.abs(fr - 0.5) * 2
            ph = (u * 4.0 - x * 1.2 + i * 0.37 + (noise(tx.p, 12, 2) - 0.5) * 0.6) % 1.0
            k = k - 0.25 * (1 - sstep(0.0, 0.08, np.abs(ph - 0.5))) * sstep(0.1, 0.5, x)
            c = ramp3(skin_pal, k)
            if edge is not None:
                c = over(c, edge, sstep(0.9, 0.98, u) * 0.8)
            return c
        w2, w0 = Wt[:, 0], Wt[:, 1]
        T.add(m, {self.b2: w2, self.b1: np.maximum(1 - w2 - w0, 0) + 1e-4, self.parent: w0}, painted(paint, 0.15), sym=True, texel=1.0, ao=0.4)

        # spars
        d1 = norm(self.Wr - self.S)
        arm = tube_([self.S - d1 * r, lerp(self.S, self.Wr, 0.5) + self.B * r, self.Wr, self.Wr + d1 * r * 1.2], [r * 1.3, r, r * 1.35, r * 0.5], n)
        T.add(arm, self.b1, spar_mat, sym=True, ao=0.4)
        fs = []
        for i in range(nf):
            C = [self.p(self.f(i, u)) for u in (0, 0.35, 0.7, 1.0)]
            k = 1.0 if i == 0 else 0.62
            fs.append(tube_(C, [r * k, r * k * 0.85, r * k * 0.6, 0.0 if i else r * 0.3], 4 if i else n, ph=45))
        T.add(join(fs), self.b2, spar_mat, sym=True, ao=0.4)
        # claws
        tip, dd = self.p(self.f(0, 1)), norm(self.p(self.f(0, 1)) - self.p(self.f(0, 0.85)))
        bk = -norm(np.cross(self.N, dd))
        L = 0.16 * self.k
        cl = [tube_([tip - dd * L * 0.3, tip + dd * L * 0.4, tip + dd * L * 0.8 + bk * L * 0.5], [r * 0.9, r * 0.6, 0], 4)]
        th = norm(d1 * 0.5 + self.B - self.A * 0.5)
        L = 0.2 * self.k
        cl.append(tube_([self.Wr, self.Wr + th * L * 0.55, self.Wr + th * L + self.A * L * 0.4], [r * 1.1, r * 0.7, 0], 5))
        T.add(join(cl), self.b2, claw_mat, sym=True, ao=0.3)
        return self

    def pose(self, p, lift=0.0, sweep_=0.0, fold=0.0, flap=0.0, size=1.0, twist=0.0):
        """lift raises the wings, sweep_ brings them forward, fold closes
        the hand toward the body, flap bends the hand out of plane."""
        M1 = rotm(0, 0, sweep_) @ rotm(0, -lift, 0) @ axis_angle(self.A, twist)
        d = norm(self.p(self.f(1, 1)) - self.Wr)
        M2 = axis_angle(self.N, -fold) @ axis_angle(np.cross(d, self.N), flap)
        Fm = np.diag([-1.0, 1, 1])
        i1, i2 = p.i(self.b1), p.i(self.b2)
        p.R[i1] = M1 @ p.R[i1]; p.R[i2] = M2 @ p.R[i2]
        j1, j2 = p.i(other(self.b1)), p.i(other(self.b2))
        p.R[j1] = Fm @ M1 @ Fm @ p.R[j1]; p.R[j2] = Fm @ M2 @ Fm @ p.R[j2]
        p.S[i1] = p.S[j1] = p.S[i1] * size


# ---------------------------------------------------------------- motion helpers
def track(t, *ks):
    """Keys (time, value[, how]); how: e ease, l linear, s snap, q quick,
    f fall, F drop, o overshoot."""
    arr = lambda v: np.asarray(v, float)
    out = lambda r: float(r) if np.ndim(r) == 0 else r
    if t <= ks[0][0]:
        return out(arr(ks[0][1]))
    for k0, k1 in zip(ks, ks[1:]):
        if t <= k1[0]:
            u = (t - k0[0]) / max(k1[0] - k0[0], 1e-9)
            how = k1[2] if len(k1) > 2 else "e"
            if how == "e": u = u * u * (3 - 2 * u)
            elif how == "s": u = 1 - (1 - u) ** 3
            elif how == "q": u = 1 - (1 - u) ** 2
            elif how == "f": u = u * u
            elif how == "F": u = u ** 3
            elif how == "o": u = back(u, 1.8)
            elif how == "h": u = 0.0
            return out(arr(k0[1]) + (arr(k1[1]) - arr(k0[1])) * u)
    return out(arr(ks[-1][1]))


def env(t, a, b, c, d):
    """Up from a to b, held, down from c to d."""
    return seg(t, a, b) * (1 - seg(t, c, d))


def kickf(t, a, rise=0.05, fall_=0.4):
    """A sharp blow at a that dies away."""
    if t <= a:
        return 0.0
    return snap(t, a, a + rise, 2) * (1 - seg(t, a + rise, a + rise + fall_))


def ringf(t, a, f=8.0, decay=6.0, end=None):
    if t <= a:
        return 0.0
    s = t - a
    v = math.sin(s * f * TAU) * math.exp(-s * decay)
    return v * (1 - seg(t, end - 0.15, end)) if end else v


def hopf(u, h=1.0):
    u = min(1.0, max(0.0, u))
    return 4 * h * u * (1 - u)


def slerp_(A, B, w):
    if w <= 0:
        return A
    if w >= 1:
        return B
    D = A.T @ B
    ang = math.acos(max(-1.0, min(1.0, (np.trace(D) - 1) / 2)))
    if ang < 1e-6:
        return A
    if ang > math.pi - 1e-3:
        i = int(np.argmax(np.diag(D))); ax = D[:, i] + np.eye(3)[i]
    else:
        ax = np.array([D[2, 1] - D[1, 2], D[0, 2] - D[2, 0], D[1, 0] - D[0, 1]])
    return A @ axis_angle(ax, math.degrees(ang) * w)


def along_y(d, up=(0, 0, 1)):
    """Rotation taking +y onto d, keeping +z as near up as it can."""
    y = norm(d)
    x = np.cross(y, up)
    if np.linalg.norm(x) < 1e-4:
        x = np.cross(y, (1, 0, 0))
    x = norm(x)
    return np.stack([x, y, np.cross(x, y)], 1)


def carry(p, bone, pos, R, w=1.0):
    """Move a bone so its head sits at world `pos` with world rotation R,
    blended by w from where its parent holds it."""
    i = p.i(bone)
    if w <= 0:
        return
    T0, R0 = p.T[i].copy(), p.R[i].copy()
    p.place(bone, pos, R)
    if w < 1:
        p.T[i] = lerp(T0, p.T[i], w); p.R[i] = slerp_(R0, p.R[i], w)


class Shot:
    """A fire clip authored in seconds."""

    def __init__(self, T, dur, hit):
        self.T = T
        self.n = round(dur * 24)
        self.dur = self.n / 24
        self.hit = round(hit * 24) / 24
        self.fr = 1 / 24
        self.end = self.dur - 0.16      # the game blends out over the last moments
        self.cues = {}

    def cue(self, name, t):
        self.cues[name] = round(t / self.dur, 3)
        return t

    def loosed(self, t):
        """0 until the shot leaves, 1 a frame and a half later. The game
        may hold the windup just short of `hit`."""
        return lin(t, self.hit - 0.004, self.hit + 1.2 * self.fr)

    def gone(self, t):
        return t > self.hit + 0.5 * self.fr

    def done(self, fn):
        cues = dict(sorted(self.cues.items(), key=lambda kv: kv[1]))
        self.T.fire(self.dur, round(self.hit / self.dur, 4), lambda p, u: fn(p, u * self.dur), cues=cues)


# ---------------------------------------------------------------- crew
SKIN = "#e8a878"


def blob_(c, r, n=8, rows=5, lo=-90, hi=90, R=None, ph=0.0):
    """A low ellipsoid, or a band of one between latitudes lo and hi."""
    prof = []
    for a in np.linspace(lo, hi, rows + 1):
        a = math.radians(a)
        prof.append((max(math.cos(a), 0.0) if abs(abs(math.degrees(a)) - 90) > 1e-3 else 0.0, math.sin(a)))
    r = np.broadcast_to(np.asarray(r, float), (3,))
    m = revolve(prof, n, a0=ph, hard=80)
    return m.xf(R, c, r)


class Crew:
    """A chunky little soldier. Built facing +y about its feet, then set
    down at `at` turned by `face` degrees (positive turns toward -x).
    Bones: legs (the whole figure), body, head and two arms."""

    def __init__(self, K, name, at, face=0.0, h=0.48, parent="aim", look=None, bulk=1.0):
        self.K, self.T, self.name = K, K.T, name
        self.at, self.face, self.h, self.k = V(at), face, h, h / 0.48
        self.R = rotm(0, 0, face)
        self.look = dict(coat="#b02a20", trim="#e0a830", legs="#4a3a30", boots="#3a2418", skin=SKIN, hair="#5a3418",
                         hat="cap", hatc="#8a5a30", beard=None, sleeve=None, glove="#6a4428", belt="#3e2616", armor=None, plume=None)
        self.look.update(look or {})
        self.bulk = bulk
        self.held = None
        k = self.k
        self.hip = V(0, 0, 0.13 * k)
        self.neck = V(0, 0, 0.285 * k)
        self.sh = {"R": V(0.085 * k * bulk, 0, 0.255 * k), "L": V(-0.085 * k * bulk, 0, 0.255 * k)}
        self.reach = 0.165 * k
        self.rest = {"R": norm(V(0.35, 0.25, -1)), "L": norm(V(-0.35, 0.25, -1))}
        b = self.b = {n: f"{name}_{n}" for n in ("legs", "body", "head", "R", "L")}
        T = self.T
        T.bone(b["legs"], parent, self.w((0, 0, 0)), self.w(self.hip))
        T.bone(b["body"], b["legs"], self.w(self.hip), self.w(self.neck))
        T.bone(b["head"], b["body"], self.w(self.neck), self.w(self.neck + V(0, 0, 0.15 * k)))
        for s in "RL":
            T.bone(b[s], b["body"], self.w(self.sh[s]), self.w(self.sh[s] + self.rest[s] * self.reach))
        if "crew" not in K.stuff:
            K.dab = Dab(K, "crew", gloss=0.12, texel=1.9, ao=0.45)
            K.mdab = Dab(K, "crewm", gloss=0.35, metal=0.25, texel=1.5, ao=0.45)
        self.build()

    def w(self, p):
        return self.at + self.R @ V(p)

    def on(self, part):
        return self.K.on(self.b[part], self.R, self.at)

    # ---- modelling, in units of a 0.48 figure
    def build(self):
        L, k, B = self.look, self.k, self.bulk
        D, M = self.K.dab, self.K.mdab
        coat, trim, skin = rgb(L["coat"]), rgb(L["trim"]), rgb(L["skin"])

        def put(pen, m, o=(0, 0, 0)):
            # every piece keeps the figure's frame, in 0.48 units scaled by k
            pen.add(m.xf(None, (0, 0, 0), k), None, (0, 0, 0), h=(k, k, k))

        def Q(l):
            return l.q / k

        # legs and boots
        with self.on("legs"):
            for s in (-1, 1):
                x = 0.042 * s * B
                put(D(L["legs"]), tube_([(x, 0, 0.15), (x * 1.15, 0.005, 0.04)], [0.038, 0.033], 5))
                put(D(L["boots"]), tube_([(x * 1.15, -0.035, 0.03), (x * 1.15, 0.02, 0.032), (x * 1.25, 0.075, 0.022)], [(0.032, 0.032), (0.04, 0.038), (0.028, 0.022)], 4, side=(1, 0, 0), cap0=True, cap1=True, ph=45))

        # torso
        armor = L["armor"]

        def torso(t, l):
            q = Q(l); x, y, z = q[:, 0], q[:, 1], q[:, 2]
            c = coat * (0.8 + 0.3 * sstep(0.1, 0.28, z) + (noise(t.p, 40, 2) - 0.5) * 0.1)[:, None]
            c = over(c, trim, (1 - sstep(0.012, 0.02, np.abs(z - 0.118))))
            front = y > 0
            c = over(c, trim, front * (1 - sstep(0.008, 0.014, np.abs(x))) * (z > 0.19) * (0 if armor else 1))
            if L.get("mark"):
                d = np.abs(x) + np.abs(z - 0.235) * 0.8
                c = over(c, trim, (1 - sstep(0.026, 0.034, d)) * (np.abs(y) > 0.03))
            if L.get("sash"):
                c = over(c, L["sash"], 1 - sstep(0.012, 0.018, np.abs((z - 0.225) - x * 0.8)))
            c = over(c, L["belt"], 1 - sstep(0.014, 0.02, np.abs(z - 0.172)))
            c = over(c, "#e8b840", front * (np.abs(x) < 0.018) * (np.abs(z - 0.172) < 0.016))
            return c
        with self.on("body"):
            prof = [(0.0, 0.12), (0.092, 0.105), (0.078, 0.17), (0.09, 0.235), (0.072, 0.278), (0.03, 0.3)]
            if armor:
                prof = prof[:4]
            m = revolve(prof, 8, a0=22.5, hard=70).xf(None, (0, 0, 0), (B, 0.82 * B, 1))
            put(D(torso), m)
            if armor:
                ac = rgb(armor)
                def pa(t, l):
                    q = Q(l)
                    c = ac * (0.8 + 0.35 * sstep(0.19, 0.28, q[:, 2]) + 0.1 * t.n[:, 2])[:, None]
                    if L.get("tabard"):
                        c = over(c, coat * (0.85 + 0.25 * sstep(0.19, 0.28, q[:, 2]))[:, None], 1 - sstep(0.05, 0.058, np.abs(q[:, 0])))
                    c = over(c, trim, 1 - sstep(0.198, 0.206, q[:, 2]))
                    if L.get("mark"):
                        c = over(c, trim, (1 - sstep(0.024, 0.032, np.abs(q[:, 0]) + np.abs(q[:, 2] - 0.24) * 0.8)) * (q[:, 1] > 0.03))
                    if L.get("sash"):
                        c = over(c, L["sash"], 1 - sstep(0.012, 0.018, np.abs((q[:, 2] - 0.235) - q[:, 0] * 0.7)))
                    return c
                put(M(pa), revolve([(0.083, 0.19), (0.097, 0.235), (0.08, 0.278), (0.03, 0.305)], 8, a0=22.5, hard=70).xf(None, (0, 0, 0), (B, 0.87 * B, 1)))
            if L.get("cape"):
                cc = rgb(L["cape"])
                G = Faces()
                pts = [V(-0.07 * B, -0.06, 0.28), V(0.07 * B, -0.06, 0.28), V(0.1 * B, -0.11, 0.08), V(0, -0.125, 0.06), V(-0.1 * B, -0.11, 0.08)]
                G.poly([pts[0], pts[1], pts[2], pts[3]], (0, -1, 0.2)); G.poly([pts[0], pts[3], pts[4]], (0, -1, 0.2))
                put(D(lambda t, l: over(cc * (0.7 + 0.4 * sstep(0.06, 0.28, Q(l)[:, 2]))[:, None], trim, 1 - sstep(0.085, 0.1, Q(l)[:, 2]))), G.mesh())
            if L.get("pack"):
                put(D(L["pack"]), cbox((0.05, 0.03, 0.055), 0.0, ("+y",)).xf(None, (0, -0.085 * B, 0.21)))

        # head
        hc, hr = V(0, 0.005, 0.37), V(0.098, 0.092, 0.094)
        hair = rgb(L["hair"]); beard = rgb(L["beard"]) if L["beard"] else None

        def face(t, l):
            q = (Q(l) - hc) / hr
            x, y, z = q[:, 0], q[:, 1], q[:, 2]
            ax = np.abs(x)
            c = skin * (0.88 + 0.16 * sstep(-0.8, 0.6, z))[:, None]
            fr = sstep(0.2, 0.5, y)
            c = over(c, "#e0705a", fr * (1 - sstep(0.1, 0.3, np.hypot(ax - 0.55, z + 0.3))) * 0.5)
            # hair at the back and sides
            hl = sstep(0.1, -0.1, y - 0.25 * (z + 0.2) - 0.15) + sstep(0.45, 0.6, z)
            c = over(c, hair * (0.85 + 0.3 * noise(t.p, 60, 1))[:, None], np.clip(hl, 0, 1) * sstep(-0.9, -0.6, z + 0.3 * (y < 0)))
            if beard is not None:
                bm = sstep(-0.18, -0.3, z - 0.25 * ax + 0.1) * sstep(-0.3, 0.0, y)
                bm = np.maximum(bm, fr * (1 - sstep(0.08, 0.14, np.abs(z + 0.36 + 0.2 * ax))) * (ax < 0.5))
                c = over(c, beard * (0.85 + 0.3 * noise(t.p * [1, 1, 0.4], 70, 1))[:, None], bm)
            else:
                c = over(c, "#7a2a20", fr * (1 - sstep(0.04, 0.08, np.abs(z + 0.5 - 0.3 * ax * ax))) * (ax < 0.25))
            # eyes and brows
            e = np.hypot((ax - 0.36) / 0.14, (z + 0.04) / 0.2)
            c = over(c, "#1e1410", fr * (1 - sstep(0.8, 1.1, e)))
            c = over(c, "#ffffff", fr * (1 - sstep(0.03, 0.06, np.hypot(x - np.sign(x) * 0.36 + 0.04, z - 0.05))))
            bz = 0.25 + 0.5 * (ax - 0.36) * L.get("scowl", 0.6)
            c = over(c, hair * 0.6, fr * (1 - sstep(0.06, 0.1, np.abs(z - bz))) * (np.abs(ax - 0.36) < 0.22))
            return c
        with self.on("head"):
            put(D(face), blob_(hc, hr, 8, 5, ph=0))
            # nose
            n0 = hc + V(0, hr[1] * 0.95, -0.015)
            G = Faces()
            a, b_, c_, d_ = n0 + V(-0.016, -0.01, 0.015), n0 + V(0.016, -0.01, 0.015), n0 + V(0, 0.022, -0.012), n0 + V(0, -0.01, -0.02)
            G.poly([a, d_, c_]); G.poly([d_, b_, c_]); G.poly([b_, a, c_])
            put(D(L["skin"]), G.mesh())
            if beard is not None and L.get("bigbeard"):
                put(D(L["beard"]), tube_([hc + V(0, 0.05, -0.04), hc + V(0, 0.075, -0.09), hc + V(0, 0.08, -0.15)], [(0.07, 0.04), (0.055, 0.035), (0.0, 0.0)], 5, side=(1, 0, 0)))
            self.hat(put, D, M, hc, hr, Q)

        # arms
        sl = rgb(L["sleeve"] or L["coat"]); gl = rgb(L["glove"])
        for s in "RL":
            a = self.sh[s] / k; d = self.rest[s]; ln = self.reach / k

            def armp(t, l, a=a, d=d, ln=ln):
                u = ((Q(l) - a) @ d) / ln
                c = sl * (1.05 - 0.2 * u)[:, None]
                c = over(c, trim, 1 - sstep(0.04, 0.08, np.abs(u - 0.62)))
                return over(c, gl, sstep(0.68, 0.72, u))
            with self.on(s):
                C = [a - d * 0.03, a + d * 0.01, a + d * ln * 0.62, a + d * ln * 0.95, a + d * ln * 1.22]
                put(D(armp), tube_(C, [0.015, 0.038 * B, 0.031 * B, 0.043, 0.0], 5))
                if armor:
                    put(M(L.get("pad") or armor), blob_(a + V(0, 0, 0.012), (0.052 * B, 0.052, 0.042), 6, 2, lo=-10))

    def hat(self, put, D, M, hc, hr, Q):
        L = self.look
        kind, c = L["hat"], L["hatc"]
        top = hc + V(0, -0.005, 0.022)
        R = hr * 1.1
        if kind == "cap":       # leather cap with a rolled brim
            put(D(c), blob_(top + V(0, 0, 0.012), R * [1, 1, 0.95], 8, 2, lo=8, ph=22.5))
            put(D(L["belt"]), revolve([(R[0] * 1.1, 0.008), (R[0] * 1.08, 0.04)], 8, a0=22.5, c=top, hard=80))
            put(D(L["trim"]), tube_([top + V(0.08, -0.03, 0.03), top + V(0.12, -0.07, 0.1), top + V(0.13, -0.12, 0.15)], [(0.012, 0.008), (0.026, 0.01), (0, 0)], 4, side=(0, 1, 0)))
        elif kind == "kettle":  # brimmed iron hat
            kc, bc_ = rgb(c), rgb(L["coat"])
            put(M(lambda t, l: over(kc * (0.85 + 0.3 * t.n[:, 2])[:, None], bc_, (np.abs(Q(l)[:, 2] - top[2] - 0.042) < 0.012) * 1.0)),
                revolve([(0.09, 0.01), (0.132, 0.004), (0.106, 0.03), (0.085, 0.08), (0, 0.112)], 9, c=top, hard=50))
        elif kind == "helm":    # rounded helm with a nasal and crest
            o = top + V(0, -0.01, 0)
            kc, tc = rgb(c), rgb(L["trim"])
            put(M(lambda t, l: over(kc * (0.85 + 0.3 * t.n[:, 2])[:, None], tc, (np.abs(Q(l)[:, 2] - top[2] - 0.026) < 0.013) * 1.0)),
                revolve([(0.112, -0.04), (0.114, 0.03), (0.088, 0.09), (0, 0.126)], 8, a0=22.5, c=o, hard=60).warp(
                lambda v: v + np.outer(((v[:, 1] > hc[1] + 0.03) & (v[:, 2] < top[2])).astype(float), V(0, 0.004, 0.055))))
            put(M(L["trim"]), cbox((0.01, 0.01, 0.03), 0.0, ("-y", "+z")).xf(None, o + V(0, 0.112, -0.005)))
        elif kind == "goggles":
            put(D(c), blob_(top, R * [1, 1, 0.98], 8, 3, lo=0, ph=22.5))
            put(D(L["belt"]), revolve([(R[0] * 1.1, 0.01), (R[0] * 1.06, 0.035)], 8, a0=22.5, c=top, hard=80))
            for s in (-1, 1):
                g = top + V(s * 0.042, 0.095, 0.04)
                F = frame((s * 0.3, 1, 0.4))
                put(M(L["trim"]), revolve([(0.034, -0.015), (0.034, 0.018), (0.0, 0.014)], 6).xf(F, g))
                put(D("#7ad8f0"), revolve([(0.023, 0.02), (0, 0.024)], 6).xf(F, g))
        elif kind == "horned":
            kc, tc = rgb(c), rgb(L["trim"])
            put(M(lambda t, l: over(kc * (0.85 + 0.3 * t.n[:, 2])[:, None], tc, (Q(l)[:, 2] < top[2] + 0.02) * 1.0)),
                revolve([(0.114, -0.01), (0.112, 0.035), (0.085, 0.09), (0, 0.125)], 8, a0=22.5, c=top, hard=60))
            for s in (-1, 1):
                b = top + V(s * 0.09, 0, 0.045)
                put(D("#e8dcc0"), tube_([b, b + V(s * 0.065, 0, 0.02), b + V(s * 0.09, 0.0, 0.085), b + V(s * 0.07, 0.02, 0.14)], [0.028, 0.023, 0.014, 0], 4))
        elif kind == "skull":   # a drake's skull worn as a helm
            bone = "#e6d8b8"
            put(D(bone), revolve([(0.112, -0.03), (0.114, 0.03), (0.09, 0.085), (0.04, 0.115), (0, 0.12)], 8, a0=22.5, c=top, hard=60).warp(
                lambda v: v + np.outer(((v[:, 1] > hc[1] + 0.03) & (v[:, 2] < top[2])).astype(float), V(0, 0.004, 0.045))))
            put(D(bone), tube_([top + V(0, 0.06, 0.06), top + V(0, 0.13, 0.05), top + V(0, 0.19, 0.035)], [(0.06, 0.035), (0.04, 0.025), (0.02, 0.015)], 5, side=(1, 0, 0), cap1=True))
            for s in (-1, 1):
                put(D("#2a1410"), cbox((0.018, 0.01, 0.012), 0.0, ("-y", "-z")).xf(rotm(-30, 0, -s * 25), top + V(s * 0.045, 0.085, 0.085)))
                b = top + V(s * 0.07, -0.02, 0.07)
                put(D(c), tube_([b, b + V(s * 0.05, -0.05, 0.04), b + V(s * 0.07, -0.12, 0.1)], [0.024, 0.017, 0], 4))
        if L.get("plume"):
            b = top + V(0, 0, 0.11)
            put(D(L["plume"]), tube_([b + V(0, 0.04, -0.01), b + V(0, 0.0, 0.06), b + V(0, -0.09, 0.06), b + V(0, -0.16, -0.03)],
                                     [(0.015, 0.02), (0.028, 0.05), (0.025, 0.045), (0, 0)], 4, side=(1, 0, 0)))

    def fist(self, s="R"):
        return self.sh[s] + self.rest[s] * self.reach

    # ---- staging
    def to(self, x, y=None, z=0.0):
        """The `move` that puts the figure at (x, y) on the turntable."""
        if y is None:
            x, y = x[0], x[1]
        return V(x - self.at[0], y - self.at[1], z)

    def face_to(self, d, near=0.0):
        """The `turn` that faces the figure along direction d."""
        a = math.degrees(math.atan2(-d[0], d[1])) - self.face
        return near + ((a - near + 180) % 360 - 180)

    def spot(self, x, y, look_at=None, d=None, near=0.0, **kw):
        """A pose standing at (x, y) and facing a point or a direction."""
        if look_at is not None:
            d = (look_at[0] - x, look_at[1] - y)
        o = dict(move=self.to(x, y), **kw)
        if d is not None:
            o["turn"] = self.face_to(d, near)
        return o

    def by(self, target, frm, dist=0.17, off=0.0, near=0.0, **kw):
        """A pose standing `dist` from a target, on the side `frm` points
        to, facing it. `off` shifts the figure to its own right."""
        f = norm(V(frm[0], frm[1], 0))
        r = np.cross(-f, UP)
        q = V(target) + f * dist * self.k + r * off
        return self.spot(q[0], q[1], d=-f, near=near, **kw)

    def loc(self, o, q):
        """World position of a point in the frame of a posed figure
        (upright, ignoring lean), in units of a 0.48 figure."""
        m = V(o.get("move", (0, 0, 0)))
        return self.at + m + rotm(0, 0, self.face + o.get("turn", 0.0)) @ (V(q) * self.k)

    def shoulder(self, o, s="R"):
        """World position of a shoulder in the pose o."""
        R = rotm(0, 0, self.face + o.get("turn", 0.0)) @ rotm(o.get("tip", 0.0), o.get("roll", 0.0), 0)
        B = rotm(o.get("lean", 0.0), o.get("side", 0.0), o.get("twist", 0.0))
        q = self.hip + V(0, 0, -o.get("crouch", 0.0)) + B @ (self.sh[s] - self.hip)
        return self.at + V(o.get("move", (0, 0, 0))) + V(0, 0, o.get("hop", 0.0)) + R @ q

    # ---- posing
    def pose(self, p, move=(0, 0, 0), turn=0.0, lean=0.0, side=0.0, twist=0.0, nod=0.0, look=0.0, tilt=0.0,
             R=None, L=None, gR=None, gL=None, wR=1.0, wL=1.0, hop=0.0, tip=0.0, size=1.0, crouch=0.0, roll=0.0, pd=None, stow=0.0, **_):
        """Sets the whole figure. move: offset in the parent's frame. turn:
        extra yaw. lean > 0 bends forward, side > 0 bends to the figure's
        right, tip > 0 topples the whole figure forward. R, L: arm
        directions in the body's frame (x outward, y forward, z up).
        gR, gL: world points to reach for, weighted by wR, wL."""
        from .geo import between
        b, F = self.b, self.R
        Fi = F.T
        loc = lambda M: F @ M @ Fi
        i = p.i(b["legs"])
        p.T[i] = V(move) + V(0, 0, hop)
        p.R[i] = loc(rotm(0, 0, turn) @ rotm(tip, roll, 0))
        p.S[i] = size
        bi = p.i(b["body"])
        p.R[bi] = loc(rotm(lean, side, twist))
        p.T[bi] = V(0, 0, -crouch)
        p.R[p.i(b["head"])] = loc(rotm(nod, tilt, look))
        G = None
        for s in "RL":
            j = p.i(b[s]); p.T[j] = 0; p.S[j] = 1
        for s, d, g, w in (("R", R, gR, wR), ("L", L, gL, wL)):
            sg = 1 if s == "R" else -1
            j = p.i(b[s])
            dw = F @ (self.rest[s] if d is None else norm(V(d[0] * sg, d[1], d[2])))
            if g is not None and w > 0:
                if G is None:
                    G, H = p.world(p.i(b["L"]))
                Gb = G[bi] / max(np.linalg.norm(G[bi][:, 0]), 1e-6)
                to = Gb.T @ (V(g) - H[j])
                dist = np.linalg.norm(to)
                if dist > 1e-6:
                    w = min(1.0, w)
                    dw = norm(lerp(dw, to / dist, w) + 1e-6)
                    # a little give in the shoulder and the arm closes gaps
                    gap = dist - self.reach
                    st = min(1.3, max(0.85, 1 + gap / self.reach))
                    p.S[j] = 1 + (st - 1) * w
                    rest = gap - (st - 1) * self.reach
                    p.T[j] = to / dist * min(0.06 * self.k, max(-0.02 * self.k, rest)) * w
            p.R[j] = between(F @ self.rest[s], dw)
        if self.held is not None:
            self.held.pose(p, pd, stow)
        return self

    def right(self, turn=0.0):
        return rotm(0, 0, self.face + turn) @ V(1, 0, 0)

    def hand(self, p, s="R"):
        return p.where(self.b[s], self.w(self.fist(s)))

    def point(self, p, q, part="body"):
        """World position of a point given in the figure's frame."""
        return p.where(self.b[part], self.w(V(q) * self.k))

    def idle(self, ph=0.0, amp=1.0, fn=None, scan=30, **base):
        """Breathing and looking about, over a base pose. At t = 0 the
        figure holds the base pose, where every shot starts and ends."""
        self.base = base

        def f(p, t):
            a = dict(base)
            e = math.sin(math.pi * t) ** 0.7          # nothing at the seam
            add = lambda n, v: a.__setitem__(n, a.get(n, 0) + v * amp)
            add("lean", 3 * wave(t, 0, 2))
            add("look", scan * e * wave(t, ph, 1))
            add("nod", 5 * wave(t, 0, 2) * 0.6 + 4 * e * wave(t, ph, 3))
            add("side", 2.5 * wave(t, 0, 1))
            add("crouch", 0.006 * (0.5 - 0.5 * math.cos(2 * TAU * t)))
            if fn:
                r = fn(a, t, e)
                if r is not None:
                    a = r
            self.pose(p, **a)
        self.T.add_move(f)
        return self

    def clear(self, p):
        for n in self.b.values():
            i = p.i(n); p.R[i] = np.eye(3); p.T[i] = 0; p.S[i] = 1

    def pop(self, p, clip, t, delay=0.0):
        """Arrives last when built, tumbles off when sold."""
        i = p.i(self.b["legs"])
        if clip == "sell":
            u = lin(t, 0.08 + delay, 0.6)
            out = norm(V(self.at[0], self.at[1], 0) + V(0.01, 0, 0))
            self.clear(p)
            self.pose(p, move=out * 0.5 * u + V(0, 0, hopf(u, 0.35) - 0.9 * fall(t, 0.3, 0.8)), tip=-200 * u, R=(0.6, 0.2, 1), L=(0.6, -0.2, 1), nod=-20)
            p.S[i] = max(TINY, 1 - seg(t, 0.55, 0.8))
            return
        a = (0.72 if clip == "build" else 0.6) + delay
        u = lin(t, a, min(1.0, a + 0.24))
        if u >= 1:
            return
        ch = bump(u, 0.1, 0.45, 1.0)
        base = getattr(self, "base", {})
        o = mixpose(self, base, dict(R=(0.5, 0.2, 1), L=(0.5, 0.2, 1), nod=-15, lean=-8), ch)
        o["hop"] = o["hop"] + hopf(u, 0.12)
        self.pose(p, size=max(TINY, back(lin(t, a, a + 0.14), 2.0)), **o)



def _full(c, d):
    """A complete, blendable description of a crew pose."""
    o = dict(move=V(0, 0, 0), turn=0.0, lean=0.0, side=0.0, twist=0.0, nod=0.0, look=0.0, tilt=0.0, hop=0.0, tip=0.0, crouch=0.0)
    if c.held is not None:
        o["pd"], o["stow"] = norm(c.held.rest), 0.0
    for s, sg in (("R", 1), ("L", -1)):
        o[s] = c.rest[s] * V(sg, 1, 1)
        o["w" + s] = 1.0 if d.get("g" + s) is not None else 0.0
        o["g" + s] = None
    for n, v in d.items():
        if n == "spin":
            continue
        o[n] = V(v) if n in ("move", "R", "L", "gR", "gL", "pd") and v is not None else v
    o["R"], o["L"] = norm(o["R"]), norm(o["L"])
    return o


def mixpose(c, A, B, w):
    A, B = _full(c, A), _full(c, B)
    o = {}
    for n in A:
        if n in ("gR", "gL"):
            a, b = A[n], B[n]
            o[n] = b if a is None else a if b is None else lerp(a, b, w)
        else:
            o[n] = A[n] + (B[n] - A[n]) * w
    if "pd" in o:
        o["pd"] = norm(o["pd"] + 1e-6)
    for s in "RL":
        o[s] = norm(o[s] + 1e-6)
        o["w" + s] = min(1.0, max(0.0, o["w" + s]))
    return o


def play(c, p, t, *ks, **add):
    """Run a crew member through keyed poses (time, dict[, how]). None
    stands for the base pose. `add` offsets numbers afterwards."""
    base = getattr(c, "base", {})
    get = lambda d: base if d is None else (d() if callable(d) else d)
    if t <= ks[0][0]:
        o = _full(c, get(ks[0][1]))
    elif t >= ks[-1][0]:
        o = _full(c, get(ks[-1][1]))
    else:
        for k0, k1 in zip(ks, ks[1:]):
            if t <= k1[0]:
                w = track(t, (k0[0], 0.0), (k1[0], 1.0) + tuple(k1[2:]))
                A, B = get(k0[1]), get(k1[1])
                ta, tb = A.get("turn", 0.0), B.get("turn", 0.0)
                if abs(tb - ta) > 180 and not (A.get("spin") or B.get("spin")):
                    B = dict(B, turn=ta + (tb - ta + 180) % 360 - 180)
                o = mixpose(c, A, B, w)
                break
    for n, v in add.items():
        o[n] = o[n] + (V(v) if n == "move" else v)
    c.pose(p, **o)
    return o


def P_(base=None, **kw):
    d = dict(base or {}); d.update(kw); return d
