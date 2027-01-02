"""Parts shared by the catapult family: rigged batches, chunky timbers,
forged fittings, wheels, boulders, cobbles, bastion shells, cloth, and the
crew who work the engines with the timing of their shots."""
import math
import numpy as np
from .geo import between, V, norm, lerp, sstep, rotm, axis_angle, frame, spline, join, vnormals
from .paint import rgb, noise, fbm
from .model import wave, seg, lin, bounce
from . import scenery as S
from .scenery import (TAU, UP, Faces, Batch, ramp3, hsh, n2, over, painted, facing, rect, ngon,
                      revolve, prism, cbox, sweep, flatpoly, face_coords, woodgrain, grain, tint, voro, masonry,
                      Courses, chain_weights, surface)
from .tower import Tower, back, TINY

X_, Y_, Z_ = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)

# ---------------------------------------------------------------- palettes
OAK = ("#2c160c", "#58301a", "#84502c", "#ac7646", "#cc9c68")
DARKOAK = ("#1e120e", "#3a2418", "#5a3a24", "#7a5232", "#9a6e44")
STEEL = ("#1c1c24", "#30323c", "#484c58", "#6a6e7c", "#989ca8")
BRASS = ("#54300c", "#8c5a18", "#bc8428", "#dcaa44", "#f4d47c")
BRONZE = ("#3a1c0e", "#6a3a1a", "#96582a", "#bc7c40", "#dca868")
GUNMETAL = ("#121012", "#201c1e", "#322c2e", "#4c4446", "#746a68")
HEMP = ("#34241a", "#54402c", "#76603e", "#96805a", "#b09c74")
EMBER = ("#5a0c02", "#9a1e02", "#d04404", "#ec700a", "#f8a020")
SANDSTONE = dict(base="#a08c78", warm="#ae9478", cool="#928880", dark="#4a3e40", light="#dccab0", mortar="#4c4240")
COBBLE = dict(base="#9a8068", warm="#a88a6c", cool="#8c7a6c", dark="#4a3a36", light="#ccb092", mortar="#4e4038")
BASALT = dict(base="#544a4a", warm="#62524c", cool="#4c484e", dark="#1e1a1e", light="#9a8a82", mortar="#201c1e")
BOULDER = ("#26252c", "#403e46", "#5e5a5e", "#807a78", "#a69c94")
ROYAL = ("#0e1a5c", "#18308e", "#2448bc", "#3a66dc", "#6a92f0")
GILT = ("#8a5410", "#c88a1c", "#f0bc34", "#ffdc68", "#fff2b0")
FLAMECLOTH = ("#6a1a06", "#a8340a", "#dc5a10", "#f47e1e", "#ffa848")
SOOTCLOTH = ("#121016", "#1e1c24", "#2e2c36", "#44404c", "#5e5866")
SOOTTRIM = ("#0e0c10", "#1a161c", "#2a242c", "#3a323a", "#4a4048")


# ---------------------------------------------------------------- rigged batches
class Parts(Batch):
    """A Batch whose pieces may ride on different bones. `bone` names the
    bone of the pieces added next; `xf` (M, o, s) places them all."""

    def __init__(self, painter, **kw):
        super().__init__(painter, **kw)
        self.bones = []
        self.xf = None

    def add(self, mesh, M=None, o=(0, 0, 0), h=None, r=None, k=(0, 0, 0, 0), world=False):
        m = super().add(mesh, M, o, h, r, k, world)
        if self.xf is not None:
            R, t, s = self.xf
            self.ms[-1] = m.xf(R, t, s)
            self.R[-1] = R @ self.R[-1]
            self.o[-1] = R @ (self.o[-1] * s) + t
            self.h[-1] = self.h[-1] * s
        self.bones.append(self.bone)
        return self.ms[-1]

    def emit(self, model, bone=None):
        if not self.ms:
            return self
        names = sorted(set(self.bones))
        if len(names) == 1:
            return super().emit(model, names[0])
        W = {n: np.concatenate([np.full(len(m.v), 1.0 if b == n else 0.0) for m, b in zip(self.ms, self.bones)]) for n in names}
        model.add(join(self.ms), W, painted(self.paint, **self.fin), texel=self.texel, ao=self.ao)
        return self


class Shop:
    """The batches of one model, switched between bones together."""

    def __init__(self, T):
        self.T, self.b = T, {}

    def __getattr__(self, n):
        if n in ("T", "b"):
            raise AttributeError(n)
        return self.b[n]

    def new(self, name, painter, **kw):
        kw.setdefault("seed", len(self.b) + 3)
        self.b[name] = Parts(painter, **kw)
        return self.b[name]

    def on(self, bone):
        for b in self.b.values():
            b.bone = bone
        return self

    def place(self, M=None, o=(0, 0, 0), s=1.0):
        for b in self.b.values():
            b.xf = None if M is None and s == 1.0 and not np.any(o) else (np.eye(3) if M is None else M, V(o), s)

    def emit(self):
        for b in self.b.values():
            b.emit(self.T)


# ---------------------------------------------------------------- painters
# L.k = (tone, mode, a, b)
#   mode 0  box or timber, grain along local z
#   mode 1  turned about local z
#   mode 2  staves about local z, a staves around
#   mode 3  boards across local x running along local y, a = board width
#   mode 4  plain
def wood(pal=OAK, tone=0.52, var=0.13, edge=0.018, f=0.8, amt=0.24):
    def paint(t, L):
        idx = np.arange(len(L.r))
        mode = L.k[:, 1].astype(int)
        q, n, h = L.q, L.n, L.h
        fa = np.abs(n).argmax(1)
        cr = np.where(fa == 0, 1, 0)
        along, across, hc = q[:, 2], q[idx, cr], h[idx, cr]
        r = L.r
        v = tone + (r - 0.5) * 2 * var + L.k[:, 0] + 0.07 * L.up
        seam = np.zeros(len(v))
        rr = np.hypot(q[:, 0], q[:, 1])
        ang = np.arctan2(q[:, 1], q[:, 0])
        R = h[:, 0]
        # timbers
        g = woodgrain(across, along, r, f)
        e = np.maximum(hc - np.abs(across), 0)
        rim = 1 - sstep(edge * 0.3, edge * 1.4, e)
        el = np.maximum(h[:, 2] - np.abs(along), 0)
        end = fa == 2
        vb = v + g * amt + rim * (0.10 + 0.12 * np.clip(t.n[:, 2] + 0.5, 0, 1)) - 0.10 * (1 - sstep(0, 0.04, el))
        # a soft crown across each face
        vb = vb + 0.05 * (1 - np.clip(np.abs(across) / np.maximum(hc, 1e-3), 0, 1) ** 2)
        ve = v + 0.10 + 0.07 * np.sin(rr * 260 + r * 9) - 0.12 * sstep(0.6, 1.0, np.maximum(np.abs(q[:, 0]) / h[:, 0], np.abs(q[:, 1]) / h[:, 1]))
        vb = np.where(end, ve, vb)
        out = vb
        cap = np.abs(n[:, 2]) > 0.7
        if (mode == 1).any():
            s = mode == 1
            g1 = woodgrain(ang * R, q[:, 2], r, f)
            rings = np.sin(rr / np.maximum(R, 1e-3) * 16 + r * 7 + (noise(t.p, 30, 3) - 0.5) * 3)
            v1 = np.where(cap, v + 0.08 + 0.06 * rings - 0.14 * sstep(0.75, 1.0, rr / R), v + g1 * amt)
            out = np.where(s, v1, out)
        if (mode == 2).any():
            s = mode == 2
            N = np.maximum(L.k[:, 2], 3)
            u = (ang / TAU + 0.5) * N
            i = np.floor(u) % N
            fu = u - np.floor(u)
            w = TAU * R / N
            ri = hsh(i, r * 50)
            g2 = woodgrain(fu * w, q[:, 2], ri, f)
            e2 = np.minimum(fu, 1 - fu) * w
            v2 = tone + L.k[:, 0] + (ri - 0.5) * 2.4 * var + g2 * amt + 0.08 * L.up + 0.08 * np.sin(fu * math.pi) - 0.04
            inward = (n[:, 0] * q[:, 0] + n[:, 1] * q[:, 1]) < -1e-4
            v2 = np.where(cap, v + 0.12 + g2 * 0.08, v2)
            v2 = np.where((inward & ~cap) | (cap & (np.abs(q[:, 2]) < h[:, 2] * 0.8)), v2 - 0.3, v2)
            out = np.where(s, v2, out)
            seam = np.where(s & ~cap, 1 - sstep(0.002, 0.007, e2), seam)
        if (mode == 3).any():
            s = mode == 3
            w = np.maximum(L.k[:, 2], 0.01)
            u = q[:, 0] / w + 0.5
            i = np.floor(u)
            fu = u - i
            ri = hsh(i, r * 50)
            g3 = woodgrain(fu * w, q[:, 1], ri, f)
            e3 = np.minimum(fu, 1 - fu) * w
            v3 = tone + L.k[:, 0] + (ri - 0.5) * 2.4 * var + g3 * amt + 0.06 * L.up + 0.08 * (1 - sstep(0.004, 0.014, fu * w))
            v3 = np.where(cap, v3, v + woodgrain(q[:, 2], ang * R + q[:, 0], r, f) * amt)
            out = np.where(s, v3, out)
            seam = np.where(s & cap, 1 - sstep(0.002, 0.007, e3), seam)
        if (mode == 4).any():
            out = np.where(mode == 4, v + (fbm(t.p, 25, 2, 3) - 0.5) * 0.4, out)
        c = ramp3(pal, out)
        return over(c, rgb(pal[0]) * 0.55, seam * 0.9)
    return paint


def dot(dx, dy, r):
    """Shading of a painted rivet: (cover, value shift)."""
    d = np.hypot(dx, dy) / r
    cover = 1 - sstep(0.8, 1.15, d)
    val = 0.12 + 0.35 * np.clip(dy / r, -1, 1) - 0.1 * np.clip(dx / r, -1, 1)
    halo = (1 - sstep(1.0, 1.7, np.hypot(dx, dy + r * 0.4) / r)) * (1 - cover)
    return cover, val, halo


def forged(pal=STEEL, tone=0.5, edge=0.012, rust=0.0, amt=0.5):
    """Metal. mode 0: plate or strap with bright edges; a > 0 paints a
    rivet of that radius in the middle of each side face (b of them along z).
    mode 1: turned about z; a rivets around the rim at radius b (or on the
    wall when b = 0). mode 4: plain."""
    def paint(t, L):
        mode = L.k[:, 1].astype(int)
        q, n, h = L.q, L.n, L.h
        v = tone + L.k[:, 0] + 0.2 * t.n[:, 2] + 0.08 * L.up + (fbm(t.p, 22, 2, 6) - 0.5) * amt + (L.r - 0.5) * 0.08
        x, y, hx, hy, e = face_coords(L)
        box = mode == 0
        rim = (1 - sstep(edge * 0.3, edge * 1.3, e)) * box
        v = v + rim * 0.2
        # rivets on plates
        rv = box & (L.k[:, 2] > 0)
        if rv.any():
            cnt = np.maximum(L.k[:, 3], 1)
            # along the longer side of the face
            long_y = hy >= hx
            a_, b_ = np.where(long_y, x, y), np.where(long_y, y, x)
            ha, hb = np.where(long_y, hx, hy), np.where(long_y, hy, hx)
            step = 2 * hb / cnt
            j = np.clip(np.floor((b_ + hb) / step), 0, cnt - 1)
            db = b_ - ((j + 0.5) * step - hb)
            rad = np.maximum(np.minimum(L.k[:, 2], ha * 0.6), 1e-3)
            cv, val, halo = dot(a_, db, rad)
            ok = rv & (ha > rad * 1.2)
            v = v + ok * (cv * val - halo * 0.3)
        turned = mode == 1
        if turned.any():
            rr = np.hypot(q[:, 0], q[:, 1])
            R = h[:, 0]
            cap = np.abs(n[:, 2]) > 0.7
            ez = h[:, 2] - np.abs(q[:, 2])
            v1 = np.where(cap, 0.18 * (1 - sstep(0.0, edge * 1.5, R - rr)), 0.16 * (1 - sstep(0.0, edge * 1.2, ez)))
            v = v + turned * v1
            N = L.k[:, 2]
            rv = turned & (N > 0)
            if rv.any():
                ang = np.arctan2(q[:, 1], q[:, 0]) / TAU * np.maximum(N, 1)
                da = (ang - np.floor(ang) - 0.5) / np.maximum(N, 1) * TAU
                rb = L.k[:, 3]
                onface = rb > 0
                rad = np.where(onface, np.minimum(0.016, rb * 0.22), np.minimum(0.016, h[:, 2] * 0.5))
                dx = da * np.where(onface, rb, R)
                dy = np.where(onface, rr - rb, q[:, 2])
                cv, val, halo = dot(dx, dy, np.maximum(rad, 1e-3))
                ok = rv & (cap == onface)
                v = v + ok * (cv * val - halo * 0.3)
        c = ramp3(pal, v)
        if rust:
            c = over(c, "#6a3a20", sstep(0.6, 0.78, fbm(t.p, 14, 2, 8)) * rust)
        return c
    return paint


def rope(pal=HEMP, pitch=0.04, tone=0.0):
    """Twisted cord on swept meshes; on turned meshes (mode 1) coils."""
    def paint(t, L):
        turned = L.k[:, 1] == 1
        ang = np.arctan2(L.q[:, 1], L.q[:, 0]) / TAU
        s = np.where(turned, (L.q[:, 2] / pitch + ang * 1.0) % 1.0, (L.b / pitch + L.a / pitch * 0.9) % 1.0)
        v = 0.22 + tone + L.k[:, 0] + 0.55 * np.sin(s * math.pi) ** 0.7 + 0.12 * t.n[:, 2] + (noise(t.p, 60, 2) - 0.5) * 0.2
        return ramp3(pal, v)
    return paint


def plain(c, amt=0.1):
    base = rgb(c)
    return lambda t, L: base * (1 + amt * (fbm(t.p, 20, 2, 1) - 0.5) * 3 + 0.1 * t.n[:, 2])[:, None] * (1 + L.k[:, 0:1])


def ember(pal=EMBER, tone=0.5, f=18):
    def paint(t, L):
        v = tone + L.k[:, 0] + (fbm(t.p, f, 3, 5) - 0.5) * 1.3
        return ramp3(pal, v)
    return paint


def rock(pal=BOULDER, tone=0.5, f=1.0):
    """Chiselled stone for boulders built about their own centre."""
    def paint(t, L):
        q = L.q / L.h
        P = q * 0.12 + L.r[:, None] * 7
        mid = fbm(P, 14 * f, 3, 3) - 0.5
        off, d1, gap, cid = voro(P + mid[:, None] * 0.03, 16 * f, 4)
        v = tone + L.k[:, 0] + (L.r - 0.5) * 0.12 + mid * 0.7 + (cid - 0.5) * 0.2 + off[:, 2] * 0.25
        v = v + 0.14 * q[:, 2] + 0.10 * t.n[:, 2]
        v = v - 0.22 * (1 - sstep(0.0, 0.07, gap))
        return ramp3(pal, v)
    return paint


# ---------------------------------------------------------------- solids
def axes(a, b, side=None):
    """Frame with z from a to b and y leaning to `side`."""
    z = norm(V(b) - V(a))
    y = V(side) if side is not None else (UP if abs(z[2]) < 0.9 else Y_)
    y = y - z * (y @ z)
    if np.linalg.norm(y) < 1e-6:
        y = X_ - z * z[0]
    y = norm(y)
    return np.stack([np.cross(y, z), y, z], 1)


def loft(rings, caps=(False, False), soft=0.35, skip=(), flat=False, closed=True):
    """Skin through rings [n, k, 3] wound counter-clockwise about the
    direction of travel. soft rounds the shading across corners."""
    R = np.asarray(rings, float)
    n, k, _ = R.shape
    F = Faces()
    # face normals per segment and side
    A, B = R[:-1], R[1:]
    A2, B2 = np.roll(A, -1, 1), np.roll(B, -1, 1)
    fn = norm(np.cross(B2 - A, B - A2))
    prev = np.roll(fn, 1, 1)
    nxt = np.roll(fn, -1, 1)

    def blend(a, b):
        m = norm(a + b)
        return norm(lerp(m, a, 1 - soft)) if soft > 0 else a
    n0, n1 = blend(fn, prev), blend(fn, nxt)
    for i in range(n - 1):
        for j in range(k if closed else k - 1):
            if j in skip:
                continue
            j2 = (j + 1) % k
            Q = [R[i, j], R[i, j2], R[i + 1, j2], R[i + 1, j]]
            F.poly(Q, None if flat else [n0[i, j], n1[i, j], n1[i, j], n0[i, j]])
    for cap, i, s in ((caps[0], 0, -1), (caps[1], n - 1, 1)):
        if cap:
            Q = R[i] if s > 0 else R[i][::-1]
            F.poly(Q)
    return F.mesh()


def spar(b, a, c, w, d=None, bev=0.014, side=None, caps=(True, True), tone=0.0, taper=1.0, cheap=False, hide=(),
         k=None, mid=None, soft=0.4):
    """A squared timber from a to c, w wide (across) and d deep (toward
    `side`). taper scales the far end. hide drops sides: '-y', '+y', '-x', '+x'.
    mid: extra stations [(u, scale)]."""
    a, c = V(a), V(c)
    d = d or w
    L = float(np.linalg.norm(c - a))
    M = axes(a, c, side)
    cut = 0 if cheap else min(bev, min(w, d) * 0.28)
    sec = rect(w, d, cut)
    # rect edges: plain 0 -y, 1 +x, 2 +y, 3 -x; cut 0 -y, 2 +x, 4 +y, 6 -x
    names = {"-y": 0, "+x": 1, "+y": 2, "-x": 3}
    skip = [names[s] * (2 if cut else 1) for s in hide]
    st = [(0.0, 1.0)] + list(mid or []) + [(1.0, taper)]
    rings = [np.column_stack([sec * s, np.full(len(sec), (u - 0.5) * L)]) for u, s in st]
    m = loft(rings, caps, soft, skip)
    kk = (tone, 0, 0, 0) if k is None else (tone,) + tuple(k)
    return b.add(m, M, (a + c) / 2, h=(w / 2, d / 2, L / 2), k=kk)


class Beam:
    """Remembers a timber so that fittings can be hung on it."""

    def __init__(self, b, a, c, w, d=None, side=None, taper=1.0, **kw):
        self.a, self.c, self.w, self.d, self.taper = V(a), V(c), w, d or w, taper
        self.M = axes(a, c, side)
        self.L = float(np.linalg.norm(self.c - self.a))
        if b is not None:
            spar(b, a, c, w, self.d, side=side, taper=taper, **kw)

    @property
    def x(self): return self.M[:, 0]

    @property
    def y(self): return self.M[:, 1]

    def at(self, u, x=0.0, y=0.0):
        """Point at fraction u along; x, y in half widths (-1..1 on the faces)."""
        s = 1 + (self.taper - 1) * u
        return lerp(self.a, self.c, u) + self.x * x * self.w / 2 * s + self.y * y * self.d / 2 * s

    def band(self, b, u, length=0.05, th=0.012, rivet=0.014, hide=(), tone=0.0, cheap=True, n=1, cap=False):
        """A strap around the timber."""
        s = 1 + (self.taper - 1) * u
        du = length / 2 / self.L
        return spar(b, self.at(u - du), self.at(u + du), self.w * s + 2 * th, self.d * s + 2 * th, side=self.y,
                    caps=(False, cap), tone=tone, cheap=cheap, hide=hide, k=(0, rivet, n), bev=0.012)


def turn(b, c, axis, prof, seg=10, tone=0.0, mode=1, a=0.0, bb=0.0, hard=40, cap0=False, cap1=False, flat=False, ref=None, a0=0.0):
    """A turned solid: profile [(r, z)] about `axis` through c."""
    M = frame(axis, ref)
    pr = np.asarray(prof, float)
    m = revolve(pr, seg, a0, hard=hard, cap0=cap0, cap1=cap1, flat=flat)
    z0, z1 = pr[:, 1].min(), pr[:, 1].max()
    R = pr[:, 0].max()
    m.v = m.v - V(0, 0, (z0 + z1) / 2)
    return b.add(m, M, V(c) + M[:, 2] * (z0 + z1) / 2, h=(R, R, max((z1 - z0) / 2, 0.004)), k=(tone, mode, a, bb))


def rod(b, a, c, r0, r1=None, seg=6, caps=(False, True), tone=0.0, mode=1):
    a, c = V(a), V(c)
    L = float(np.linalg.norm(c - a))
    return turn(b, a, c - a, [(r0, 0), (r0 if r1 is None else r1, L)], seg, tone, mode, cap0=caps[0], cap1=caps[1], hard=60)


def boss(b, c, d, r, h=None, seg=6, tone=0.1):
    """A domed bolt head."""
    h = h or r * 0.7
    return turn(b, c, d, [(r, -h * 0.2), (r * 0.8, h * 0.6), (0, h)], seg, tone, 4, hard=80)


def ball(b, c, r, seg=8, rings=5, tone=0.0, lo=-90, mode=4, hard=80):
    prof = [(max(math.cos(math.radians(a)), 0) * r if abs(a) < 90 else 0.0, math.sin(math.radians(a)) * r)
            for a in np.linspace(lo, 90, rings + 1)]
    return turn(b, c, UP, prof, seg, tone, mode, hard=hard)


def plate(b, c, d, w, h, th=0.012, up=UP, rivet=0.0, n=1, tone=0.0, bev=0.0, shape=None):
    """A flat fitting on a surface facing d."""
    M = facing(d, up)
    o = rect(w, h) if shape is None else np.asarray(shape, float)
    m = prism(o, th, bev, z0=-0.002)
    return b.add(m, M, c, h=(w / 2, h / 2, th), k=(tone, 0, rivet, n))


def lozenge(b, c, d, r, th=0.02, up=UP, tone=0.05):
    """A diamond boss."""
    M = facing(d, up)
    o = np.array([(0, -r), (r, 0), (0, r), (-r, 0)])
    m = prism(o, th, 0.0, taper=r * 0.45, soft=0.3, z0=-0.002)
    return b.add(m, M, c, k=(tone, 4))


def block(b, c, size, M=None, bev=0.012, hide=(), tone=0.0, cheap=False, k=(0, 0, 0)):
    h = V(size) / 2
    return b.add(cbox(h, bev, hide, 0.5, edges=not cheap), M, c, h=h, k=(tone,) + tuple(k))


def cord(b, pts, r=0.014, seg=4, n=None, tone=0.0, caps=(False, False)):
    P = np.asarray(pts, float)
    if n:
        P = spline(P, n)
    return b.add(sweep(P, ngon(seg, r, 45), smooth=True, caps=caps), world=True, k=(tone, 0))


def boulder(b, c, r, seed=0, seg=8, rings=5, rough=0.16, squash=(1, 1, 0.92), tone=0.0, lo=-90, M=None):
    """A lumpy, faceted throwing stone."""
    rng = np.random.default_rng(seed)
    N = norm(rng.normal(size=(7, 3)))
    D = rng.uniform(1 - rough * 1.6, 1 - rough * 0.5, 7)
    ang = np.arange(seg) * TAU / seg
    rows = []
    lat = np.linspace(lo, 90, rings + 1)
    for i, la in enumerate(lat):
        la = math.radians(la)
        a = ang + (i % 2) * math.pi / seg
        d = np.stack([np.cos(a) * math.cos(la), np.sin(a) * math.cos(la), np.full(seg, math.sin(la))], 1)
        rad = np.ones(seg) * 1.08
        for nn, dd in zip(N, D):
            cs = d @ nn
            rad = np.minimum(rad, np.where(cs > 0.05, dd / np.maximum(cs, 0.05), 9))
        rows.append(d * rad[:, None] * r * V(squash))
    F = Faces()
    for i in range(rings):
        for j in range(seg):
            j2 = (j + 1) % seg
            p, q, s, t = rows[i][j], rows[i][j2], rows[i + 1][j], rows[i + 1][j2]
            if i % 2 == 0:
                tris = [(p, q, s), (q, t, s)]
            else:
                tris = [(p, q, t), (p, t, s)]
            for tri in tris:
                T3 = np.array(tri)
                fn = np.cross(T3[1] - T3[0], T3[2] - T3[0])
                if np.linalg.norm(fn) < 1e-10:
                    continue
                fn = norm(fn)
                F.poly(T3, norm(fn * 0.65 + norm(T3) * 0.35))
    return b.add(F.mesh(), M, c, h=V(squash) * r, k=(tone,))


def wheel(wd, mt, hub, c, s, R, W=0.07, seg=10, tire=0.2, rivets=0, boards=3, hubr=0.36, studs=0):
    """A solid plank wheel with an iron tyre, its outer face toward s*x."""
    ax = X_ * s
    ri = R * (1 - tire)
    h = W / 2
    ref = Y_
    turn(mt, c, ax, [(R * 0.95, -h), (R, h - 0.004), (ri, h + 0.004)], seg, -0.06, 1, rivets, (R + ri) / 2, ref=ref, hard=20)
    turn(wd, c, ax, [(ri, h), (0, h - 0.012)], seg, 0.06, 3, 2 * ri / boards, ref=ref)
    turn(wd, c, ax, [(0, -h), (R * 0.96, -h)], seg, -0.25, 4, ref=ref)
    hr = R * hubr
    turn(hub, c, ax, [(hr, h - 0.014), (hr * 0.8, h + 0.018), (0, h + 0.042)], 6, 0.1, 4, hard=60, ref=ref)
    for i in range(studs):
        a = i * TAU / studs + 0.5
        S.stud(hub, V(c) + ax * (h - 0.008) + V(0, math.cos(a), math.sin(a)) * R * 0.58, ax, R * 0.1)


# ---------------------------------------------------------------- ground and walls
def cobbles(x, y, P, pal=COBBLE, size=0.11, k=1.0, seed=3, gap=0.07):
    """Rounded cobblestones."""
    Q = np.column_stack([x, y, np.full_like(x, 0.5 * size)])
    Q = Q + (np.column_stack([noise(P, 12, 1), noise(P, 12, 2), np.zeros_like(x)]) - [0.5, 0.5, 0]) * size * 0.18
    off, d1, g, cid = voro(Q, 1 / size, seed, 0.85)
    c = tint(pal, cid, hsh(cid * 100, 1.0), 1.0) * k
    c = c * (1 + 0.08 * grain(P, 1.3, 4))[:, None]
    # each stone is a low dome lit from one side
    c = c * (0.80 + 0.26 * sstep(0.0, 0.4, g) + 0.10 * np.clip(off[:, 0] - off[:, 1], -0.6, 0.6))[:, None]
    rim = (1 - sstep(gap, gap + 0.12, g)) * sstep(gap * 0.5, gap, g)
    c = over(c, pal["light"], rim * np.clip(0.5 + off[:, 0] - off[:, 1], 0, 1) * 0.35)
    return over(c, rgb(pal["mortar"]) * (0.9 + 0.2 * noise(P, 30, 5))[:, None], 1 - sstep(gap * 0.5, gap * 1.2, g))


def pavers(x, y, P, pal=SANDSTONE, size=0.14, k=1.0, seed=2):
    C = Courses(size * 24, size * 0.8, size, rows=40, seed=seed, jitter=0.25, z0=-size * 12)
    return masonry(C, x, y, P, pal, gap=0.006, bev=0.016, cracks=0.08) * k


def rrect(hx, hy=None, r=0.1, n=3, m=1):
    """Rounded rectangle, counter-clockwise from above. m splits each side."""
    hy = hx if hy is None else hy
    pts = []
    cs = [(hx - r, hy - r, 0), (-hx + r, hy - r, 90), (-hx + r, -hy + r, 180), (hx - r, -hy + r, 270)]
    for i, (cx, cy, a0) in enumerate(cs):
        for j in range(n + 1):
            a = math.radians(a0 + 90 * j / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        nx, ny, na = cs[(i + 1) % 4]
        e = np.array([nx + r * math.cos(math.radians(na)), ny + r * math.sin(math.radians(na))])
        s0 = np.array(pts[-1])
        for j in range(1, m):
            pts.append(tuple(lerp(s0, e, j / m)))
    return np.array(pts)


def shell(rings, hard=40, soft=True, cap=False, closed=True):
    """Wall through stacked outlines [(outline, z)], counter-clockwise seen
    from above, running so the outside is on the right (bottom to top on an
    outer wall). uv = (distance around, z)."""
    R = [np.column_stack([np.asarray(o, float), np.full(len(o), z)]) for o, z in rings]
    k = len(R[0])
    ref = R[0][:, :2]
    per = np.concatenate([[0], np.cumsum(np.linalg.norm(np.roll(ref, -1, 0) - ref, axis=1))])
    F = Faces()
    fns = []
    for A, B in zip(R, R[1:]):
        A2, B2 = np.roll(A, -1, 0), np.roll(B, -1, 0)
        fns.append(norm(np.cross(B2 - A, B - A2)))
    cs = math.cos(math.radians(hard))
    for i, fn in enumerate(fns):
        pv, nx = np.roll(fn, 1, 0), np.roll(fn, -1, 0)
        a = np.where(((fn * pv).sum(1) > cs)[:, None] & soft, norm(fn + pv), fn)
        b = np.where(((fn * nx).sum(1) > cs)[:, None] & soft, norm(fn + nx), fn)
        for j in range(k if closed else k - 1):
            j2 = (j + 1) % k
            Q = [R[i][j], R[i][j2], R[i + 1][j2], R[i + 1][j]]
            F.poly(Q, [a[j], b[j], b[j], a[j]], [(per[j], Q[0][2]), (per[j + 1], Q[1][2]), (per[j + 1], Q[2][2]), (per[j], Q[3][2])])
    if cap:
        F.poly(R[-1], UP, R[-1][:, :2])
    return F.mesh()


def perimeter(o):
    o = np.asarray(o, float)
    return float(np.linalg.norm(np.roll(o, -1, 0) - o, axis=1).sum())


def walk(o, n, phase=0.5):
    """n evenly spaced (point, outward normal) around a closed outline."""
    o = np.asarray(o, float)
    e = np.roll(o, -1, 0) - o
    ln = np.linalg.norm(e, axis=1)
    acc = np.concatenate([[0], np.cumsum(ln)])
    out = []
    for i in range(n):
        s = (i + phase) / n * acc[-1] % acc[-1]
        j = min(np.searchsorted(acc, s, side="right") - 1, len(o) - 1)
        p = o[j] + e[j] * (s - acc[j]) / ln[j]
        d = norm(e[j])
        out.append((V(p[0], p[1], 0), V(d[1], -d[0], 0)))
    return out


def upright(d):
    """Frame with y along d and z up."""
    d = norm(V(d[0], d[1], 0))
    return np.stack([np.cross(d, UP), d, UP], 1)


def merlon(st, c, d, w, dep, h, bev=0.018, tone=0.03, jit=0.004, taper=0.0):
    """A battlement block standing on c, its face toward d."""
    o = rect(w, dep)
    o = o + st.rng.uniform(-jit, jit, o.shape)
    m = prism(o, h, bev, taper=taper)
    return st.add(m, upright(d), c, k=(tone + st.rng.uniform(-0.04, 0.04), 0))


def brick(st, c, d, w, dep, h, bev=0.02, tone=0.0, lean=0.0, jit=0.005, back=False):
    """A footing block centred under c on the ground plane of c, facing d."""
    m = S.wedge(w, w, dep, h, bev, lean, back)
    if jit:
        m = S.jitter(m, jit, st.rng)
        m.v[:, 2] = np.maximum(m.v[:, 2], 0)
    return st.add(m, upright(d), c, k=(tone + st.rng.uniform(-0.04, 0.04), 0))


def dentil(st, c, d, w, h, dep, tone=-0.05):
    """A small bracket under a parapet; c is its top on the wall."""
    M = upright(d)
    # local: y out, z up
    x = w / 2
    A = [(-x, 0, 0), (x, 0, 0), (x, dep, 0), (-x, dep, 0)]
    B = [(-x, 0, -h), (x, 0, -h), (x, dep * 0.5, -h * 0.8), (-x, dep * 0.5, -h * 0.8)]
    m = loft([B, A], (False, False), 0.3, skip=(0,))
    return st.add(m, M, c, k=(tone, 0))


# ---------------------------------------------------------------- cloth
def star(x, y):
    """Eight pointed star, long on the axes."""
    a = np.arctan2(y, x)
    r = np.hypot(x, y * 0.92)
    # fold into one eighth
    k = np.round(a / (math.pi / 4))
    f = a - k * math.pi / 4
    L = np.where(k % 2 == 0, 1.08, 0.78)
    u, v = r * np.cos(f), np.abs(r * np.sin(f))
    w = 0.24
    d = (v - w * (1 - u / L)) * 0.9
    d = np.maximum(d, u - L)
    return np.minimum(d, r - 0.3)


def hanger(T, b, top, d, w, h, name, cloth=ROYAL, trim=GILT, ph=0.0, amp=1.0, bow=0.0, reach=0.06, mark=0.8, charge=None,
           texel=1.8, parent="root"):
    """A pointed banner bearing the eight pointed star, on a rod held off
    the wall. `charge` colours the star apart from the trim."""
    top, d = V(top), norm(V(d[0], d[1], 0))
    X = np.cross(UP, d)
    hw = w / 2 + 0.03
    rc = top + UP * 0.008
    rod(b, rc - X * hw, rc + X * hw, 0.016, seg=4, caps=(False, False))
    for s in (-1, 1):
        turn(b, rc + X * hw * s, X * s, [(0.0, -0.012), (0.028, 0.012), (0.0, 0.042)], 4, 0.1, 4, hard=70)
        rod(b, rc + X * w * 0.32 * s, rc + X * w * 0.32 * s - d * reach, 0.013, seg=3, caps=(False, False), tone=-0.2)
    cut = min(0.3, w * 0.45 / h)
    hem = lambda u: 1 - cut * np.abs(u)

    def pos(u, v):
        vv = v * float(hem(u))
        f = 0.01 * w / 0.25 * math.sin(u * math.pi + 0.6) * (0.3 + 0.7 * vv) + bow * vv * vv
        return top + X * (u * w / 2) + d * f - UP * (vv * h)
    G = Faces()
    us, vs = np.linspace(-1, 1, 5), np.linspace(0, 1, 4)
    for i in range(3):
        for j in range(4):
            cs = [(us[j], vs[i + 1]), (us[j + 1], vs[i + 1]), (us[j + 1], vs[i]), (us[j], vs[i])]
            G.poly([pos(a, c) for a, c in cs], d, [(a * w / 2, c * float(hem(a)) * h) for a, c in cs])
    mesh = G.mesh()
    mesh.n = vnormals(mesh.v, mesh.f)
    es = w * 0.5 * mark
    ey = h * (1 - cut) * 0.56
    slope = cut * h / (w / 2)

    def paint(t):
        x, y = t.u, t.v
        u = x / (w / 2)
        fold = np.sin(u * math.pi + 0.6 + y * 3)
        val = 0.56 + 0.14 * fold * (0.4 + 0.6 * y / h) - 0.14 * (y / h) + (n2(x * 30, y * 6, 1, 3) - 0.5) * 0.15
        val = val - 0.25 * (1 - sstep(0, 0.04, y))
        c = ramp3(cloth, val)
        e = np.minimum(w / 2 - np.abs(x), (hem(u) * h - y) / math.sqrt(1 + slope * slope))
        bw, aa = w * 0.1, 0.004
        g = 1 - sstep(bw - aa, bw + aa, e)
        gv = 0.62 + 0.2 * fold - 0.15 * y / h - 0.25 * (1 - sstep(0, bw * 0.4, e))
        c = over(c, ramp3(trim, gv), g)
        ex, eyy = x / es, (ey - y) / es
        dist = star(ex, eyy) * es
        sh = star(ex - 0.07, eyy + 0.09) * es
        c = c * (1 - 0.4 * (1 - sstep(-aa, aa * 2, sh)))[:, None]
        cv = 0.62 + 0.25 * eyy + 0.1 * fold + 0.15 * (np.sin(np.arctan2(eyy, ex) * 8) > 0) - 0.1
        return over(c, ramp3(charge or trim, cv), 1 - sstep(-aa, aa, dist))
    pts = [top - UP * h * i / 2 for i in range(3)]
    names = T.chain(name, parent, pts)
    T.add(mesh, lambda P: chain_weights(names, (top[2] - P[:, 2]) / h * 2), painted(paint, gloss=0.05), texel=texel, ao=0.5)

    def move(p, t):
        for i, nm in enumerate(names):
            k = (1.8 + 2.6 * i) * amp
            p.turn(nm, X, -(k * (0.9 + 0.9 * wave(t, ph - i * 0.18))))
            p.turn(nm, d, 1.4 * amp * wave(t, ph + 0.3 - i * 0.15) * (i + 1) * 0.6)
    T.add_move(move)
    return names


def pennant(T, parent, top, d, L, h, name, cloth=ROYAL, trim=GILT, ph=0.0, amp=1.0, droop=0.15):
    """A swallow tailed pennant streaming from `top` along d."""
    top, d = V(top), norm(V(d[0], d[1], 0))
    N = np.cross(d, UP)

    def pos(u, v):  # u along 0..1, v across -1..1
        hh = h / 2 * (1 - 0.45 * u)
        notch = 0.22 * (1 - abs(v)) * max(0.0, (u - 0.6) / 0.4)
        uu = u - notch
        return top + d * uu * L - UP * (h / 2 + v * hh + droop * L * uu * uu) + N * 0.02 * L / 0.3 * math.sin(uu * 6 + ph * 6) * uu
    G = Faces()
    us, vs = np.linspace(0, 1, 6), (-1, 0, 1)
    for i in range(5):
        for j in range(2):
            cs = [(us[i], vs[j]), (us[i + 1], vs[j]), (us[i + 1], vs[j + 1]), (us[i], vs[j + 1])]
            G.poly([pos(a, b) for a, b in cs], N, cs)
    m = G.mesh()
    m.n = vnormals(m.v, m.f)

    def paint(t):
        u, v = t.u, t.v
        val = 0.55 + 0.18 * np.sin(u * 9 + ph * 6) - 0.1 * v
        c = ramp3(cloth, val)
        g = np.maximum(sstep(0.68, 0.74, np.abs(v)), 1 - sstep(0.08, 0.11, u))
        g = np.maximum(g, 1 - sstep(0.0, 0.08, np.abs(u - 0.36) * 2.2 + np.abs(v) * 0.9 - 0.42))
        return over(c, ramp3(trim, 0.6 + 0.2 * np.sin(u * 9)), g)
    pts = [top + d * L * i / 2 - UP * h / 2 for i in range(3)]
    names = T.chain(name, parent, pts)
    T.add(m, lambda P: chain_weights(names, ((P - top) @ d) / L * 2), painted(paint, gloss=0.05), texel=1.4, ao=0.4)

    def move(p, t):
        for i, nm in enumerate(names):
            p.turn(nm, UP, (9 + 9 * i) * amp * wave(t, ph - i * 0.2, 2))
            p.turn(nm, N, (4 + 5 * i) * amp * wave(t, ph + 0.3 - i * 0.2, 3))
    (T.drift if parent != "root" and hasattr(T, "drift") else T.add_move)(move)
    return names


# ---------------------------------------------------------------- motion
def track(t, *ks):
    """Keys (time, value[, how]): e ease, l linear, s snap, q soft snap,
    f fall, F hard fall, o overshoot."""
    if t <= ks[0][0]:
        return ks[0][1]
    for k0, k1 in zip(ks, ks[1:]):
        if t <= k1[0]:
            u = (t - k0[0]) / max(k1[0] - k0[0], 1e-9)
            how = k1[2] if len(k1) > 2 else "e"
            if how == "e": u = u * u * (3 - 2 * u)
            elif how == "s": u = 1 - (1 - u) ** 3
            elif how == "q": u = 1 - (1 - u) ** 2
            elif how == "f": u = u * u
            elif how == "F": u = u ** 3
            elif how == "o": u = back(u, 1.7)
            return k0[1] + (k1[1] - k0[1]) * u
    return ks[-1][1]


def shake(t, a, b, n=4, ph=0.0):
    if t <= a or t >= b:
        return 0.0
    u = (t - a) / (b - a)
    return math.sin(TAU * (u * n + ph)) * (1 - u) ** 1.5 * min(1.0, u * 10)


def ratchet(t, a, b, n=5, rest=0.35):
    """0..1 in n pulls with a pause after each."""
    u = lin(t, a, b) * n
    i = min(int(u), n - 1)
    f = min(1.0, (u - i) / (1 - rest))
    return (i + f * f * (3 - 2 * f)) / n


def rock_about(p, bone, about, R):
    """Rotate a bone by R about a rest space point."""
    h = p.m.at(bone)
    i = p.i(bone)
    p.R[i] = R @ p.R[i]
    p.T[i] += (V(about) - h) - R @ (V(about) - h)


def reload(p, bone, t, gone, a, b, drop=0.35, up=UP):
    """Hide a missile from `gone`, then drop a new one in between a and b."""
    if t < gone or t >= b:
        return
    if t < a:
        p.scale(bone, TINY)
        return
    u = lin(t, a, b)
    p.scale(bone, max(TINY, min(1.0, back(min(1, u * 1.8), 1.5)) if u < 0.55 else 1.0))
    fallu = min(1.0, u / 0.6)
    z = drop * (1 - fallu * fallu) + 0.05 * abs(bounce(u, 0.6, 1.0, 1.0))
    p.move(bone, *(V(up) * z))


# ---------------------------------------------------------------- fittings of the bases
def cable(T, a, b, ba, bb, r=0.013, pal=HEMP):
    """A taut line from point a on bone ba to point b on bone bb."""
    a, b = V(a), V(b)
    m = sweep([a, b], ngon(4, r, 45), smooth=True)
    w = np.clip(((m.v - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
    T.add(m, {ba: 1 - w, bb: w}, painted(lambda t: ramp3(pal, 0.5 + 0.2 * t.n[:, 2] + (noise(t.p, 50, 3) - 0.5) * 0.3)), texel=0.5, ao=0.3)


def doorway(T, st, ir, o, d, w, h, depth=0.05, thick=0.06, n=5, jambs=2, cheap=False, pal=OAK, arch=True, lean=0.0):
    """A plank door in a stone surround. o is its sill on the wall."""
    o, d = V(o), norm(V(d[0], d[1], 0))
    M = facing(d + UP * lean)
    out = S.arch_pts(w, h, 6) if arch else np.array([(-w / 2, 0), (w / 2, 0), (w / 2, h), (-w / 2, h)])

    def paint(t):
        q = (t.p - o) @ M
        c = S.planks(q[:, 0] + w / 2, q[:, 1], t.p, w / 4, pal=pal, tone=0.5, seed=3, f=1.4)
        c = over(c, "#1e1008", 1 - sstep(0.003, 0.008, np.abs(q[:, 0])))
        e = np.minimum(w / 2 - np.abs(q[:, 0]), h - q[:, 1])
        return c * (0.55 + 0.45 * sstep(0.0, 0.06, e))[:, None]
    surface(T, flatpoly(out, 0.012).xf(M, o), paint, texel=1.3, ao=0.6)
    if arch:
        S.voussoirs(st, o - d * 0.01, M, w, h, thick=thick, depth=depth, n=n, jambs=jambs, bev=0.012, cheap=cheap)
    else:
        for s in (-1, 1):
            for j in range(jambs):
                hh = h / jambs
                ww = thick * (1.2 if j % 2 == 0 else 1.0)
                st.add(prism(rect(ww, hh - 0.008), depth, 0.0, taper=0.01), M, o + M @ V(s * (w / 2 + ww / 2), hh * (j + 0.5), -0.01), k=(0.05, 0))
        st.add(prism(rect(w + thick * 2.6, thick), depth * 1.2, 0.0, taper=0.012), M, o + M @ V(0, h + thick / 2, -0.01), k=(0.08, 0))
    for f in (0.25, 0.62):
        plate(ir, o + M @ V(0, h * f, 0.012), M[:, 2], w * 0.96, 0.026, 0.008, up=M[:, 1], rivet=0.008, n=3, tone=-0.1)
    return M


def buttress(st, c, d, w, dep, h, tone=0.0, steps=2, bev=0.015):
    """A stepped pier against a wall. c is on the ground at the wall."""
    M = upright(d)
    z = 0.0
    for i in range(steps):
        hh = h * ((0.45 if i == 0 else 0.55) if steps == 2 else 1 / steps)
        dd = dep * (1 - 0.4 * i / max(steps - 1, 1)) if steps > 1 else dep
        ww = w * (1 - 0.12 * i)
        o = np.array([(-ww / 2, -0.04), (ww / 2, -0.04), (ww / 2, dd), (-ww / 2, dd)])
        m = prism(o, hh, bev, skip=(0,))
        k = np.clip(m.v[:, 2] / hh, 0, 1) * np.clip(m.v[:, 1] / dd, 0, 1)
        m.v[:, 1] -= dd * 0.3 * k
        st.add(m, M, V(c) + UP * z, k=(tone + 0.03 * i, 0))
        z += hh


def barrel(wd, mt, c, r=0.08, h=0.18, seg=9, M=None, tone=0.05):
    """A hooped cask standing on c."""
    ax = UP if M is None else M[:, 2]
    c = V(c)
    rad = lambda f: r * (0.82 + 0.18 * math.sin(math.pi * f))
    turn(wd, c, ax, [(rad(0), 0), (rad(0.5), h / 2), (rad(1), h), (rad(1) * 0.8, h), (rad(1) * 0.78, h - 0.018)], seg, tone, 2, seg, hard=50)
    turn(wd, c, ax, [(rad(1) * 0.8, h - 0.016), (0, h - 0.016)], seg, tone + 0.05, 3, r * 0.55)
    for f in (0.22, 0.78):
        z0, z1 = (f - 0.08) * h, (f + 0.08) * h
        turn(mt, c, ax, [(rad(f - 0.08) + 0.006, z0), (rad(f + 0.08) + 0.006, z1)], seg, 0.05, 1, hard=50)


def pendulum(path, L, dt, damp=1.5, g=9.0, sub=8):
    """Swing angles (degrees, as pitch) of a weight hanging L below a hinge
    that follows `path`, a list of (y, z) sampled every dt seconds."""
    P = np.asarray(path, float)
    acc = np.gradient(np.gradient(P, dt, axis=0), dt, axis=0)
    th, w = 0.0, 0.0
    out = [0.0]
    for i in range(len(P) - 1):
        for k in range(sub):
            ay, az = lerp(acc[i], acc[i + 1], k / sub)
            # th > 0 swings the bob toward -y, as a positive pitch does
            alpha = (-(g + az) * math.sin(th) + ay * math.cos(th)) / L - damp * w
            w += alpha * dt / sub
            th += w * dt / sub
        out.append(math.degrees(th))
    return np.array(out)


def drape(T, o, d, w, drop, over_=0.08, cloth=ROYAL, trim=GILT):
    """Cloth thrown over a parapet: o is on the outer top edge."""
    o, d = V(o), norm(V(d[0], d[1], 0))
    X = np.cross(UP, d)
    path = [(-over_, 0.012), (-0.01, 0.016), (0.018, -0.005), (0.022, -drop)]
    acc = np.concatenate([[0], np.cumsum([math.dist(a, b) for a, b in zip(path, path[1:])])])
    G = Faces()
    us = np.linspace(-1, 1, 5)
    for i in range(len(path) - 1):
        for j in range(4):
            Q, U = [], []
            for (ii, jj) in ((i + 1, j), (i + 1, j + 1), (i, j + 1), (i, j)):
                u = us[jj]
                a, z = path[ii]
                fold = 0.008 * math.cos(u * 7) if ii >= 2 else 0.0
                Q.append(o + X * u * w / 2 + d * (a + fold) + UP * z)
                U.append((u, acc[ii] / acc[-1]))
            G.poly(Q, None, U)
    m = G.mesh()

    def paint(t):
        fold = np.cos(t.u * 7)
        c = ramp3(cloth, 0.55 + 0.15 * fold + 0.1 * t.n[:, 2] - 0.15 * t.v)
        g = np.maximum(sstep(0.86, 0.9, t.v), sstep(0.9, 0.93, np.abs(t.u)))
        return over(c, ramp3(trim, 0.55 + 0.2 * fold), g)
    T.add(m, "root", painted(paint, gloss=0.05), texel=1.0, ao=0.5)


# ---------------------------------------------------------------- crew
class Swatch:
    """Collects the flat coloured pieces of figures into one painted part.
    Each piece has a colour and optionally a painter fn(q, n, c, t)."""

    def __init__(self, T, texel=1.8):
        self.T = T
        self.cols, self.fns = [], []
        self.b = Parts(self.paint, gloss=0.12, texel=texel, ao=0.35)

    def paint(self, t, L):
        i = L.k[:, 1].astype(int)
        C = np.array(self.cols)[i]
        c = C * (1 + 0.10 * L.up + 0.06 * t.n[:, 2] + (noise(t.p, 45, 3) - 0.5) * 0.16)[:, None]
        for j in np.unique(i):
            fn = self.fns[j]
            if fn is None:
                continue
            s = i == j
            c[s] = fn(L.q[s], L.n[s], c[s], L.up[s])
        return c

    def key(self, color, fn=None):
        self.cols.append(rgb(color)); self.fns.append(fn)
        return len(self.cols) - 1

    def put(self, bone, mesh, M, o, color, fn=None, h=None):
        self.b.bone = bone
        return self.b.add(mesh, M, o, h=h, k=(0, self.key(color, fn)))

    def emit(self):
        self.b.emit(self.T)


def blob(prof, seg=8, sy=1.0, hard=80, a0=0.0):
    m = revolve(prof, seg, a0, hard=hard)
    if sy != 1.0:
        m = m.xf(None, (0, 0, 0), (1, sy, 1))
    return m


def egg(r, seg=8, rings=4, lo=-90, hi=90):
    rx, ry, rz = (r, r, r) if np.ndim(r) == 0 else r
    prof = [((0.0 if abs(a) >= 90 else math.cos(math.radians(a))), math.sin(math.radians(a))) for a in np.linspace(lo, hi, rings + 1)]
    return revolve(prof, seg, hard=85).xf(None, (0, 0, 0), (rx, ry, rz))


SKINS = ("#e8b088", "#d89a70", "#f0c09a", "#b87a54")


class Hand:
    """A chunky crewman. Stands at `at` facing `yaw` degrees (0 = +y, 90 = -x).
    Bones: body, head, two arms and optionally two legs."""

    def __init__(self, T, sw, name, at, yaw=0.0, parent="aim", h=0.48, coat="#2c4cb0", trim="#e0b040", legs="#5a4030",
                 skin=SKINS[0], hair="#6a3a1a", hat="cap", hatc=None, beard=False, apron=None, belly=1.0, walk=False,
                 sleeve=None, glove=None, plume="#d83a2a", bulk=1.0, lite=False):
        self.T, self.name = T, name
        self.at, self.yaw = V(at), yaw
        s = self.s = h / 0.48
        F = self.F = rotm(0, 0, yaw)
        self.Fi = F.T
        P = self.P = lambda x, y, z: self.at + F @ (V(x, y, z) * s)
        hatc = hatc or coat
        sleeve = sleeve or coat
        glove = glove or skin
        b = self.b = name
        self.hd, self.aL, self.aR = name + "H", name + "L", name + "R"
        self.lL, self.lR = (name + "lL", name + "lR") if walk else (None, None)
        bw = 0.085 * bulk
        HIP = 0.13
        self.hip = HIP
        T.bone(b, parent, P(0, 0, HIP), P(0, 0, 0.28))
        T.bone(self.hd, b, P(0, 0, 0.275), P(0, 0, 0.42))
        SH = V(bw + 0.012, 0, 0.245)
        self.sh = SH
        self.reach = 0.15
        T.bone(self.aR, b, P(*SH), P(SH[0] + 0.03, 0, SH[2] - 0.15))
        T.bone(self.aL, b, P(-SH[0], 0, SH[2]), P(-SH[0] - 0.03, 0, SH[2] - 0.15))
        if walk:
            T.bone(self.lR, b, P(0.042, 0, HIP), P(0.042, 0, 0))
            T.bone(self.lL, b, P(-0.042, 0, HIP), P(-0.042, 0, 0))

        def put(bone, m, x, y, z, color, fn=None, R=None):
            return sw.put(bone, m.xf(None, (0, 0, 0), s), F if R is None else F @ R, P(x, y, z), color, fn)

        # legs and boots
        boot = "#3a2618"
        for sx, lb in ((1, self.lR), (-1, self.lL)):
            def legf(q, n, c, up):
                return np.where((q[:, 2] < -0.012 * s)[:, None], c * 0 + rgb(boot) * (1 + 0.2 * n[:, 2:3]), c)
            put(lb or b, blob([(0.0, -0.07), (0.042, -0.07), (0.036, 0.07)], 5, 1.3), sx * 0.043, 0.008, 0.07, legs, legf)

        # torso
        tc, ac = rgb(trim), rgb(apron) if apron else None

        def torsof(q, n, c, up):
            z = q[:, 2] / s
            x, y = q[:, 0] / s, q[:, 1] / s
            front = y > 0
            if ac is not None:
                c = over(c, ac * (1 + 0.1 * up)[:, None], (front & (np.abs(x) < 0.055 + 0.3 * np.maximum(-z, 0)) & (z < 0.06)).astype(float))
            else:
                c = over(c, tc, ((np.abs(x) < 0.012) & front).astype(float) * 0.9)
            c = over(c, tc, (z < -0.075).astype(float))
            belt = np.abs(z + 0.02) < 0.014
            c = over(c, "#3a2414", belt.astype(float))
            c = over(c, "#e8b840", (belt & front & (np.abs(x) < 0.016)).astype(float))
            return c
        r = bw
        prof = [(0.0, -0.1), (r * 1.08, -0.1), (r * 1.05 * belly, -0.03), (r * 0.95, 0.05), (r * 0.5, 0.1)]
        put(b, blob(prof, 7, 0.85 * (1 + (belly - 1) * 0.8)), 0, 0, 0.19, coat, torsof)

        # arms
        gc = rgb(glove)
        for sx, ab in ((1, self.aR), (-1, self.aL)):
            def armf(q, n, c, up):
                return np.where((q[:, 2] < -0.035 * s)[:, None], gc * (1 + 0.12 * n[:, 2:3]), c)
            m = blob([(0.0, -0.095), (0.036, -0.07), (0.036, 0.065), (0.0, 0.095)], 5)
            put(ab, m, sx * (SH[0] + 0.015), 0, SH[2] - 0.075, sleeve, armf, rotm(0, -sx * 11, 0))
        self.rest = {1: norm(V(0.03, 0, -0.15)), -1: norm(V(-0.03, 0, -0.15))}

        # head
        HR = 0.088
        hc = rgb(hair)

        def facef(q, n, c, up):
            x, y, z = q[:, 0] / s / HR, q[:, 1] / s / HR, q[:, 2] / s / HR
            ax = np.abs(x)
            fr = y > 0.2
            # hair at the back and sides
            hr = (y < -0.2 + 0.5 * np.maximum(z, 0)) | ((z > 0.55) & (y < 0.6)) | ((ax > 0.85) & (z > 0.0) & (y < 0.3))
            c = np.where(hr[:, None], hc * (1 + 0.15 * z)[:, None], c)
            # cheeks
            c = over(c, "#e07a68", fr * (1 - sstep(0.1, 0.28, np.hypot(ax - 0.55, z + 0.28))) * 0.5)
            if beard:
                bd = (z < -0.3 + 0.5 * np.maximum(ax - 0.45, 0)) & (y > -0.3)
                mus = (np.abs(z + 0.36 - 0.25 * ax) < 0.09) & (ax < 0.5) & fr
                c = np.where((bd | mus)[:, None], hc * (1 + 0.2 * z)[:, None], c)
                c = over(c, "#5a1a14", fr * (1 - sstep(0.6, 1.0, np.hypot(x / 0.16, (z + 0.56) / 0.08))))
            else:
                c = over(c, "#6a2418", fr * (1 - sstep(0.7, 1.0, np.hypot(x / 0.2, (z + 0.45 + 0.6 * x * x) / 0.07))))
            c = over(c, c * V(0.95, 0.8, 0.75), fr * (1 - sstep(0.08, 0.18, np.hypot(x, z + 0.24))))
            # eyes
            e = np.hypot((ax - 0.36) / 0.15, (z + 0.08) / 0.21)
            c = over(c, "#1a1210", fr * (1 - sstep(0.8, 1.1, e)))
            c = over(c, "#ffffff", fr * (1 - sstep(0.5, 1.0, np.hypot((x - np.sign(x) * 0.36 + 0.04) / 0.05, (z + 0.0) / 0.07))))
            # brows
            br = np.abs(z - 0.22 - 0.25 * (ax - 0.36)) < 0.05
            c = over(c, hc * 0.7, (fr & br & (np.abs(ax - 0.37) < 0.18)).astype(float))
            return c
        HZ = 0.36
        self.hz = HZ
        put(self.hd, egg((HR, HR * 0.95, HR * 0.95), 8 if lite else 9, 5), 0, 0, HZ, skin, facef)
        if beard:
            put(self.hd, blob([(0.0, -0.06), (0.045, -0.01), (0.06, 0.03)], 6, 0.7), 0, 0.045, HZ - 0.075, hair)

        # headgear
        top = HZ + 0.05
        if hat == "cap":       # soft work cap
            put(self.hd, blob([(HR * 1.06, -0.015), (HR * 1.08, 0.025), (HR * 0.75, 0.065), (0, 0.08)], 8), 0, -0.005, top, hatc, None, rotm(-8))
            put(self.hd, blob([(0, -0.006), (HR * 0.62, 0), (0, 0.012)], 6, 0.8), 0, HR * 0.8, top - 0.004, hatc, None, rotm(-12))
        elif hat == "band":    # headband and a tuft
            put(self.hd, blob([(HR * 1.03, -0.014), (HR * 0.96, 0.016)], 10, 0.96), 0, 0, top - 0.005, hatc)
            put(self.hd, blob([(HR * 0.95, 0.0), (HR * 0.7, 0.04), (0, 0.06)], 8), 0, -0.008, top + 0.005, hair)
            put(self.hd, blob([(0.018, 0), (0.026, 0.06), (0, 0.08)], 4, 0.4), 0.01, -HR * 0.95, top, hatc, None, rotm(-140, 10))
        elif hat == "kettle":  # kettle helm
            put(self.hd, blob([(HR * 0.9, -0.01), (HR * 1.45, -0.012), (HR * 1.02, 0.012), (HR * 0.85, 0.055), (0, 0.09)], 8 if lite else 9, hard=50), 0, 0, top, hatc)
        elif hat == "helm":    # plumed helm
            put(self.hd, blob([(HR * 1.08, -0.015), (HR * 1.1, 0.012), (HR * 0.85, 0.06), (0, 0.095)], 8 if lite else 9, hard=60), 0, 0, top, hatc,
                lambda q, n, c, up: over(c, tc, (q[:, 2] < -0.028 * s).astype(float)))
            put(self.hd, egg((0.028, 0.085, 0.045), 6, 3), 0, -0.02, top + 0.11, plume, None, rotm(-15))
        elif hat == "goggles":
            put(self.hd, blob([(HR * 1.06, -0.015), (HR * 1.02, 0.035), (HR * 0.6, 0.072), (0, 0.08)], 8), 0, -0.005, top, hatc)
            for sx in (-1, 1):
                put(self.hd, blob([(0.026, 0), (0.026, 0.02), (0, 0.024)], 6, hard=50), sx * 0.032, HR * 0.92, top + 0.022, "#d8a040",
                    lambda q, n, c, up: np.where((n[:, 2] > 0.7)[:, None] & (np.hypot(q[:, 0], q[:, 1]) < 0.018 * s)[:, None], rgb("#ffb040"), c), rotm(70))

    # ---- posing
    def L(self, pitch=0.0, roll=0.0, yaw=0.0):
        """A rotation given in the figure's own frame."""
        return self.F @ rotm(pitch, roll, yaw) @ self.Fi

    def vec(self, x=0.0, y=0.0, z=0.0):
        return self.F @ V(x, y, z)

    def armrot(self, sx, fwd=0.0, out=0.0, twist=0.0):
        """fwd raises the arm ahead (90 level, 180 overhead); out lifts it
        sideways; twist swings it across the body (positive inward)."""
        return self.L(0, 0, sx * twist) @ self.L(-fwd, -sx * out, 0)

    def pose(self, p, x=0.0, y=0.0, z=0.0, yaw=0.0, lean=0.0, side=0.0, nod=0.0, look=0.0, cock=0.0,
             lf=0.0, lo=0.0, lt=0.0, rf=0.0, ro=0.0, rt=0.0, stride=0.0, sc=1.0, ears=0.0, sit=0.0, step=0.0):
        """Offsets x (right), y (ahead), z in model units in the rest frame,
        `step` ahead along the turned facing; angles in degrees."""
        i = p.i(self.b)
        a = math.radians(yaw)
        p.T[i] = self.vec(x - step * math.sin(a), y + step * math.cos(a), z)
        p.R[i] = self.L(0, 0, yaw) @ self.L(lean, side, 0)
        p.S[i] = sc
        p.R[p.i(self.hd)] = self.L(nod, cock, look)
        p.R[p.i(self.aL)] = self.armrot(-1, lf, lo, lt)
        p.R[p.i(self.aR)] = self.armrot(1, rf, ro, rt)
        if self.lL:
            p.R[p.i(self.lL)] = self.L(-stride - sit, sit * 0.2)
            p.R[p.i(self.lR)] = self.L(stride - sit, -sit * 0.2)
        if ears > 0:
            for sx in (-1, 1):
                self.grab(p, sx, p.where(self.hd, self.P(sx * 0.11, 0.02, self.hz + 0.2)), ears)
        return self

    def grab(self, p, sx, target, w=1.0):
        """Point an arm at a world target."""
        if w <= 0:
            return
        ab = self.aR if sx > 0 else self.aL
        i = p.i(ab)
        G, H = p.world(i)
        par = G[self.T.bones[i].parent]
        d = norm(self.Fi @ np.linalg.solve(par, V(target) - H[i]))
        # swing forward or back first, then sideways, so that the twist of
        # the arm never flips
        fwd = math.degrees(math.atan2(d[1], -d[2]))
        if fwd < -120:
            fwd += 360
        R1 = rotm(-fwd)
        R = self.F @ (between(R1 @ self.rest[sx], d) @ R1) @ self.Fi
        p.R[i] = R if w >= 1 else slerp(p.R[i], R, w)

    def hand(self, p, sx, k=1.0):
        ab = self.aR if sx > 0 else self.aL
        return p.where(ab, self.T.at(ab) + self.F @ self.rest[sx] * self.reach * self.s * k)

    def grip(self, sx, k=1.0):
        """Rest position of a hand."""
        ab = self.aR if sx > 0 else self.aL
        return self.T.at(ab) + self.F @ self.rest[sx] * self.reach * self.s * k

    def spot(self, p, x, y, z):
        """World position of a point fixed to the body (figure units)."""
        return p.where(self.b, self.P(x, y, z))

    def idle(self, t, ph=0.0, **base):
        """Breathing and glancing about, as pose arguments."""
        a = dict(base)
        add = lambda k, v: a.__setitem__(k, a.get(k, 0.0) + v)
        add("z", 0.006 * wave(t, ph, 2))
        add("lean", 2.0 * wave(t, ph, 2))
        add("side", 1.5 * wave(t, ph + 0.2, 1))
        add("look", 22 * math.sin(TAU * (t + ph)) * (0.6 + 0.4 * math.cos(TAU * 2 * (t + ph))))
        add("nod", 4 * wave(t, ph + 0.1, 2))
        add("lo", 4 + 4 * wave(t, ph, 2))
        add("ro", 4 + 4 * wave(t, ph + 0.1, 2))
        return a


def slerp(A, B, w):
    if w <= 0: return A
    if w >= 1: return B
    D = A.T @ B
    ang = math.acos(max(-1.0, min(1.0, (np.trace(D) - 1) / 2)))
    if ang < 1e-5:
        return A
    if ang > math.pi - 1e-3:
        ax = np.sqrt(np.maximum((np.diag(D) + 1) / 2, 0))
        i = int(np.argmax(ax))
        ax = D[:, i] + np.eye(3)[i]
    else:
        ax = np.array([D[2, 1] - D[1, 2], D[0, 2] - D[2, 0], D[1, 0] - D[0, 1]])
    return A @ axis_angle(ax, math.degrees(ang) * w)


def act(*ks):
    """Keyed channels: (time, {name: value}[, easing]). Channels left out
    of a key are 0. Returns fn(t) -> dict."""
    names = []
    for k in ks:
        for n in k[1]:
            if n not in names:
                names.append(n)
    tr = {n: [(k[0], k[1].get(n, 0.0)) + tuple(k[2:]) for k in ks] for n in names}
    return lambda t: {n: track(t, *v) for n, v in tr.items()}


def plus(a, **kw):
    a = dict(a)
    for k, v in kw.items():
        a[k] = a.get(k, 0.0) + v
    return a


def mixd(a, b, w):
    return {k: a.get(k, 0.0) * (1 - w) + b.get(k, 0.0) * w for k in set(a) | set(b)}


def env(t, a, b, c, d):
    """0 -> 1 between a and b, back to 0 between c and d."""
    return seg(t, a, b) * (1 - seg(t, c, d))


def hops(t, a, b, n=2, h=0.06):
    if t <= a or t >= b:
        return 0.0
    return h * abs(math.sin(math.pi * n * (t - a) / (b - a)))


# stock gestures
CHEER = dict(lf=165, lo=35, rf=165, ro=35, nod=-15, lean=-8)
EARS = dict(ears=1.0, lean=14, nod=6, z=-0.015)
HOLD = dict(lf=70, lt=25, rf=70, rt=25)
LIFT = dict(lf=160, lt=15, rf=160, rt=15, lean=-10, nod=-10)
DUCK = dict(lean=35, nod=20, z=-0.02, lf=120, lt=40, rf=120, rt=40)
POINT = dict(rf=100, rt=5, lo=30, lf=20, lean=5)


class Keep(Tower):
    """A Tower whose shot carries every bone below the ones it moves: the
    game lays the shot over the idle bone by bone in model space."""

    def __init__(self, name, loop=3.0, **kw):
        super().__init__(name, **kw)
        self.loop, self.ambient, self._own = loop, [], None

    def owned(self):
        if self._own is None or self._own[0] != len(self.bones):
            own = set()
            for i, b in enumerate(self.bones):
                if b.parent in own or b.name == "aim":
                    own.add(i)
            self._own = (len(self.bones), sorted(i for i in own if self.bones[i].name != "aim"))
        return self._own[1]

    def drift(self, fn):
        """Idle motion that keeps running through the shot."""
        self.ambient.append(fn)
        self.moves.append(fn)

    def done(self, **kw):
        return super().done(idle=self.loop, **kw)

    def _clips(self):
        super()._clips()
        for i in self.owned():
            self.bones[i].upper = 1.0
        for b in self.bones:
            if b.parent >= 0 and self.bones[b.parent].upper:
                b.upper = 1.0


class Shot:
    """Timeline of a shot in seconds, snapped to baked frames."""

    def __init__(self, dur, hit):
        self.n = round(dur * 24)
        self.dur = self.n / 24
        self.hit = round(hit * 24) / 24

    def u(self, t):
        return round(t / self.dur, 4)

    def done(self, T, fn, **cues):
        """fn(pose, seconds) poses everything under the aim bone outright."""
        def run(p, t):
            for i in T.owned():
                p.R[i] = np.eye(3); p.T[i] = 0; p.S[i] = 1
            for g in T.ambient:
                g(p, t % 1.0)
            fn(p, t * self.dur)
        T.fire(self.dur, self.hit / self.dur, run, cues={k: self.u(v) for k, v in cues.items()})


def lob(a, b, u, h=0.2):
    """Point along a thrown arc."""
    u = min(1.0, max(0.0, u))
    return lerp(V(a), V(b), u) + V(0, 0, 4 * h * u * (1 - u))


def put_at(p, bone, pos, R=None, s=1.0):
    p.place(bone, pos, R)
    p.scale(bone, max(TINY, s))


def load(p, bone, t, gone, show, toss, land, held, h=0.18, grow=0.08, small=0.8):
    """A missile gone after `gone`, back in someone's hands at `show`
    (held() gives where), tossed at `toss` and home at `land`."""
    if t < gone or t >= land + 0.16:
        return
    if t < show:
        p.scale(bone, TINY)
        return
    home = p.where(bone)
    if t < toss:
        put_at(p, bone, held(), s=small * back(lin(t, show, show + grow), 1.5))
    elif t < land:
        u = lin(t, toss, land)
        put_at(p, bone, lob(held(), home, u, h), rotm(360 * u), lerp(small, 1.0, u))
    else:
        i = p.i(bone)
        G = p.grot(bone)
        p.T[i] += np.linalg.solve(G, V(0, 0, 0.04 * abs(bounce(t, land, land + 0.16, 1.0))))


def crank_hands(p, c, centre, axis, ang, r, w, both=True, side=1, off=0.04):
    """Hands following a crank handle turning about `axis` through centre."""
    ax, u, v = crank_basis(axis)
    a = math.radians(ang)
    hnd = V(centre) + (u * math.cos(a) + v * math.sin(a)) * r + ax * off
    c.grab(p, side, hnd, w)
    if both:
        c.grab(p, -side, hnd - ax * 0.03, w)
    return hnd


def gear(b, c, axis, r, w=0.03, teeth=8, tone=0.05, hub=None, both=False, sides=True):
    """A cog wheel."""
    M = frame(axis)
    pts = []
    for i in range(teeth):
        a = i * TAU / teeth
        d = TAU / teeth
        for f, k in ((0.0, 0.78), (0.25, 1.0), (0.6, 1.0)):
            pts.append((r * k * math.cos(a + f * d), r * k * math.sin(a + f * d)))
    m = prism(pts, w, 0.0, back=both, z0=-w / 2, sides=sides)
    b.add(m, M, c, h=(r, r, w / 2), k=(tone, 1, max(3, teeth // 2), r * 0.5))
    if hub is not None:
        turn(hub, c, axis, [(r * 0.3, w / 2 - 0.005), (r * 0.25, w * 1.2), (0, w * 1.5)], 6, 0.1, 4)


def crank_basis(axis):
    axis = norm(V(axis))
    u = norm(np.cross(axis, UP)) if abs(axis[2]) < 0.9 else X_
    return axis, u, np.cross(axis, u)


def crank(wd, mt, c, axis, r=0.08, grip=0.07, wheel_=True, spokes=4):
    """A crank whose handle sits at angle 0 of crank_hands. Returns the
    handle's rest position."""
    c = V(c)
    ax, u, v = crank_basis(axis)
    if wheel_:
        turn(wd, c, ax, [(r * 1.2, -0.016), (r * 1.2, 0.016), (r * 0.92, 0.016), (r * 0.92, -0.016)], 10, 0.08, 4, hard=30)
        for i in range(spokes // 2):
            a = i * math.pi / (spokes // 2)
            d = u * math.cos(a) + v * math.sin(a)
            spar(wd, c - d * r, c + d * r, 0.025, 0.022, side=ax, cheap=True, caps=(False, False), tone=-0.05)
    else:
        spar(mt, c - u * 0.02, c + u * (r + 0.015), 0.03, 0.02, side=ax, cheap=True)
    turn(mt, c, ax, [(0.03, -0.025), (0.03, 0.025), (0, 0.035)], 6, 0.1, 4)
    h0 = c + u * r
    rod(mt, h0, h0 + ax * grip, 0.016, seg=5, tone=0.15)
    return h0 + ax * grip * 0.6


class Line:
    """A winch line from an anchor on `base` to a point on `arm`. It can be
    cast off for the throw and hauled in again."""

    def __init__(self, T, a, b, base="frame", arm="arm2", r=0.014, name="line"):
        self.a, self.b, self.base, self.arm, self.name = V(a), V(b), base, arm, name
        T.bone(name, base, self.b)
        cable(T, self.a, self.b, base, name, r)

    def pose(self, p, on=1.0):
        """on = 1 made fast to the arm, 0 reeled in."""
        home = p.where(self.arm, self.b)
        if on < 1:
            home = lerp(p.where(self.base, self.a), home, max(on, 0.02))
        p.place(self.name, home)
