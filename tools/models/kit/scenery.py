"""Helpers for the scenery of the compendium diorama: cheap bevelled solids,
batches of pieces that share one painted material, masonry, timber, roof
tiles, banners, torches, trees, rocks, palisades and crystals.

Model space as in geo.py: +y is the front, +z is up, the ground is z = 0.
"""
import math
import numpy as np
from .geo import V, Mesh, Shape, smax, norm, lerp, sstep, rotm, axis_angle, frame, spline, ramp, grid, join, triangulate, weld_ids, vnormals
from .paint import Mat, rgb, noise, fbm, cells
from .model import wave

TAU = 2 * math.pi
UP = V(0, 0, 1)


# ---------------------------------------------------------------- colour and noise
def ramp3(stops, x):
    """Colour ramp through evenly spaced stops, x in 0..1."""
    S = np.array([rgb(c) for c in stops])
    x = np.clip(np.asarray(x, float), 0, 1) * (len(S) - 1)
    i = np.minimum(x.astype(int), len(S) - 2)
    f = (x - i)[..., None]
    return S[i] * (1 - f) + S[i + 1] * f


def hsh(*a):
    """Repeatable hash of integer-like arrays to 0..1."""
    h = np.zeros(np.broadcast(*a).shape)
    for k, v in enumerate(a):
        h = h + np.asarray(v, float) * (127.1, 311.7, 74.7, 269.5)[k % 4]
    s = np.sin(h) * 43758.5453
    return s - np.floor(s)


def n2(x, y, f=1.0, seed=0):
    return noise(np.stack([x * f, y * f, np.full_like(x, 0.37 + seed)], -1), 1.0, seed)


def col(c, n):
    return np.broadcast_to(rgb(c), (n, 3)).copy()


def over(c, d, w):
    w = np.clip(np.asarray(w, float), 0, 1)[..., None]
    return c + (rgb(d) - c) * w


def painted(fn, gloss=0.08, metal=0.0, glow=0.0):
    return Mat(fn, "matte", gloss=gloss, metal=metal, glow=glow)


# ---------------------------------------------------------------- mesh building
class Faces:
    """Collects polygons with per corner normals and a local coordinate."""

    def __init__(self):
        self.v, self.n, self.uv = [], [], []

    def poly(self, P, N=None, U=None, tris=None):
        P = np.asarray(P, float)
        k = len(P)
        if N is None:
            c = P.mean(0)
            fn = np.cross(P - c, np.roll(P, -1, 0) - c).sum(0)
            N = np.broadcast_to(norm(fn), P.shape)
        N = np.broadcast_to(np.asarray(N, float), P.shape)
        U = np.zeros((k, 2)) if U is None else np.broadcast_to(np.asarray(U, float), (k, 2))
        if tris is None:
            tris = [(0, i, i + 1) for i in range(1, k - 1)]
        T = np.asarray(tris, int).reshape(-1)
        self.v.append(P[T]); self.n.append(N[T]); self.uv.append(U[T])
        return self

    def quad(self, a, b, c, d, N=None, U=None):
        return self.poly([a, b, c, d], N, U)

    def mesh(self):
        if not self.v:
            return Mesh(np.zeros((0, 3)), np.zeros((0, 3), int), np.zeros((0, 3)))
        v = np.vstack(self.v)
        return Mesh(v, np.arange(len(v)).reshape(-1, 3), norm(np.vstack(self.n)), np.vstack(self.uv))


def facing(d, up=(0, 0, 1)):
    """Frame whose z looks along d and whose y leans toward up."""
    z = norm(d)
    x = np.cross(up, z)
    if np.linalg.norm(x) < 1e-6:
        x = np.cross((0, 1, 0), z)
    x = norm(x)
    return np.stack([x, np.cross(z, x), z], 1)


def polar(a, r, z=0.0, c=(0, 0)):
    """Point at angle a (degrees, 0 = front, 90 = +x) and radius r."""
    t = math.radians(a)
    return V(c[0] + r * math.sin(t), c[1] + r * math.cos(t), z)


def outward(a):
    t = math.radians(a)
    return V(math.sin(t), math.cos(t), 0)


def area2(p):
    return 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])


def inset(p, d):
    """Offset a counter-clockwise polygon inward by d."""
    p = np.asarray(p, float)
    e1 = norm(p - np.roll(p, 1, 0)); e2 = norm(np.roll(p, -1, 0) - p)
    n1 = np.stack([-e1[:, 1], e1[:, 0]], 1); n2_ = np.stack([-e2[:, 1], e2[:, 0]], 1)
    b = norm(n1 + n2_)
    k = np.maximum((b * n1).sum(1), 0.45)
    return p + b * (d / k)[:, None]


def _cap(p):
    if len(p) <= 4:
        return [(0, i, i + 1) for i in range(1, len(p) - 1)]
    return triangulate(p)


def prism(outline, depth, bev=0.0, bev0=0.0, back=False, front=True, sides=True, soft=0.5, skip=(), z0=0.0, taper=0.0):
    """Extrude a 2D outline in local xy from z0 to z0 + depth, with a chamfer
    on the front rim (and bev0 on the back rim). soft rounds the shading of
    the chamfer. skip lists outline edges whose walls are left out.
    taper shrinks the front outline."""
    p = np.asarray(outline, float)
    if area2(p) < 0:
        p = p[::-1]
        skip = tuple((len(p) - 2 - i) % len(p) for i in skip)
    n = len(p)
    e = norm(np.roll(p, -1, 0) - p)
    en = np.stack([e[:, 1], -e[:, 0], np.zeros(n)], 1)
    F = Faces()
    Z = V(0, 0, 1)
    P3 = lambda q, z: np.column_stack([q, np.full(n, z)])
    pf = inset(p, taper) if taper else p
    bev = min(bev, depth * (0.5 if bev0 else 1.0))
    bev0 = min(bev0, depth * 0.5)
    z1 = z0 + depth
    A = P3(p, z0 + bev0); B = P3(pf, z1 - bev)
    C = P3(inset(pf, bev), z1) if bev > 0 else B
    D = P3(inset(p, bev0), z0) if bev0 > 0 else A
    U = lambda q: q[:, :2]

    def band(L0, L1, i, na, nb):
        j = (i + 1) % n
        Q = [L0[i], L0[j], L1[j], L1[i]]
        F.poly(Q, [na, na, nb, nb], U(np.array(Q)))

    for i in range(n):
        if i in skip:
            continue
        s = en[i]
        if sides and (z1 - bev) - (z0 + bev0) > 1e-6:
            if taper and not bev:
                mid = norm(s + Z * 0.8)
                band(A, B, i, norm(lerp(mid, s, soft)), norm(lerp(mid, Z, soft)))
            else:
                band(A, B, i, s, s)
        if bev > 0:
            mid = norm(s + Z)
            band(B, C, i, norm(lerp(mid, s, soft)), norm(lerp(mid, Z, soft)))
        if bev0 > 0:
            mid = norm(s - Z)
            band(D, A, i, norm(lerp(mid, -Z, soft)), norm(lerp(mid, s, soft)))
    if front:
        F.poly(C, Z, U(C), _cap(C[:, :2]))
    if back:
        T = np.asarray(_cap(D[:, :2]))[:, ::-1]
        F.poly(D, -Z, U(D), T)
    return F.mesh()


def rect(w, h, cut=0.0, jit=0.0, rng=None):
    """Rectangle outline centred on the origin, optionally with cut corners."""
    x, y = w / 2, h / 2
    if np.any(np.asarray(cut) > 0):
        c = [cut] * 4 if np.ndim(cut) == 0 else cut
        p = [(-x + c[0], -y), (x - c[1], -y), (x, -y + c[1]), (x, y - c[2]), (x - c[2], y), (-x + c[3], y), (-x, y - c[3]), (-x, -y + c[0])]
        q = [p[0]]
        for a in p[1:]:
            if abs(a[0] - q[-1][0]) + abs(a[1] - q[-1][1]) > 1e-6:
                q.append(a)
        if abs(q[0][0] - q[-1][0]) + abs(q[0][1] - q[-1][1]) < 1e-6:
            q.pop()
        p = np.array(q)
    else:
        p = np.array([(-x, -y), (x, -y), (x, y), (-x, y)], float)
    if jit and rng is not None:
        p = p + rng.uniform(-jit, jit, p.shape)
    return p


def cbox(half, bev=0.0, hide=(), soft=0.5, edges=True):
    """Chamfered box centred on the origin. hide lists faces left out, such
    as '-z'. With edges=False only the rim of the +z face is chamfered."""
    h = V(half)
    b = min(bev, h.min() * 0.8)
    names = {(0, 1): "+x", (0, -1): "-x", (1, 1): "+y", (1, -1): "-y", (2, 1): "+z", (2, -1): "-z"}
    if not edges:
        # walls and a chamfered top
        o = rect(2 * h[0], 2 * h[1])
        skip = [i for i, nm in enumerate(("-y", "+x", "+y", "-x")) if nm in hide]
        return prism(o, 2 * h[2], b, back="-z" not in hide, front="+z" not in hide, soft=soft, skip=skip, z0=-h[2])
    F = Faces()
    hid = lambda ax, s: names[(ax, s)] in hide
    # chamfer only where both faces show
    def ch(a1, s1, a2, s2):
        return b if b > 0 and not hid(a1, s1) and not hid(a2, s2) else 0.0

    def corner(ax, sg):
        """point of the face on axis ax at the corner sg"""
        q = np.array(sg, float) * h
        for o in range(3):
            if o != ax:
                q[o] -= sg[o] * ch(ax, sg[ax], o, sg[o])
        return q

    def axn(ax, s):
        v = np.zeros(3); v[ax] = s; return v

    for ax in range(3):
        u, w = (ax + 1) % 3, (ax + 2) % 3
        for s in (1, -1):
            if hid(ax, s):
                continue
            Q = []
            for su, sw in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                sg = [0, 0, 0]; sg[ax] = s; sg[u] = su; sg[w] = sw
                Q.append(corner(ax, sg))
            if s < 0:
                Q = Q[::-1]
            F.poly(Q, axn(ax, s))
    if b > 0:
        for ax in range(3):
            u, w = (ax + 1) % 3, (ax + 2) % 3
            for su in (1, -1):
                for sw in (1, -1):
                    if not ch(u, su, w, sw):
                        continue
                    Q = []
                    for sa, f in ((-1, u), (1, u), (1, w), (-1, w)):
                        sg = [0, 0, 0]; sg[ax] = sa; sg[u] = su; sg[w] = sw
                        Q.append(corner(f, sg))
                    nu, nw = axn(u, su), axn(w, sw)
                    mid = norm(nu + nw)
                    N = [norm(lerp(mid, nu, soft))] * 2 + [norm(lerp(mid, nw, soft))] * 2
                    if su * sw > 0:
                        Q, N = Q[::-1], N[::-1]
                    F.poly(Q, N)
        for sx in (1, -1):
            for sy in (1, -1):
                for sz in (1, -1):
                    sg = (sx, sy, sz)
                    if hid(0, sx) or hid(1, sy) or hid(2, sz):
                        continue
                    Q = [corner(a, sg) for a in range(3)]
                    mid = norm(V(sg))
                    N = [norm(lerp(mid, axn(a, sg[a]), soft)) for a in range(3)]
                    if sx * sy * sz < 0:
                        Q, N = Q[::-1], N[::-1]
                    F.poly(Q, N)
    return F.mesh()


def revolve(profile, seg=16, a0=0.0, arc=360.0, c=(0, 0, 0), hard=40.0, cap0=False, cap1=False, flat=False, rmod=None):
    """Revolve [(r, z), ...] about z. The profile runs so that the outside
    is on its right when r points right (bottom to top on an outer wall).
    Angle 0 is the front. uv = (arc length, length along the profile)."""
    pr = np.asarray(profile, float)
    full = arc >= 360
    C = seg + 1
    ang = np.radians(a0 + np.linspace(0, arc, C))
    d = np.diff(pr, axis=0)
    ln = np.linalg.norm(d, axis=1)
    acc = np.concatenate([[0], np.cumsum(ln)])
    sn = np.stack([d[:, 1], -d[:, 0]], 1) / np.maximum(ln, 1e-9)[:, None]
    cs = math.cos(math.radians(hard))
    rref = max(pr[:, 0].mean(), 1e-3)
    F = Faces()
    dirs = np.stack([np.sin(ang), np.cos(ang), np.zeros(C)], 1)
    rows = []
    for i, (r, z) in enumerate(pr):
        rr = np.full(C, r) if rmod is None else np.array([rmod(r, z, a, j % seg if full else j, i) for j, a in enumerate(ang)])
        rows.append(dirs * rr[:, None] + V(0, 0, z) + V(c))
    for i in range(len(d)):
        if ln[i] < 1e-9:
            continue
        na = nb = sn[i]
        if i > 0 and sn[i - 1] @ sn[i] > cs:
            na = norm(sn[i - 1] + sn[i])
        if i < len(d) - 1 and sn[i + 1] @ sn[i] > cs:
            nb = norm(sn[i + 1] + sn[i])
        for j in range(seg):
            Q = [rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]]
            N3 = lambda nn, k: dirs[k] * nn[0] + UP * nn[1]
            N = [N3(na, j), N3(na, j + 1), N3(nb, j + 1), N3(nb, j)]
            U = [(ang[j] * rref, acc[i]), (ang[j + 1] * rref, acc[i]), (ang[j + 1] * rref, acc[i + 1]), (ang[j] * rref, acc[i + 1])]
            # increasing angle runs clockwise seen from above, so reverse
            Q, N, U = Q[::-1], N[::-1], U[::-1]
            if flat:
                N = None
            if pr[i, 0] < 1e-6 and pr[i + 1, 0] < 1e-6:
                continue
            F.poly(Q, N, U)
    for cap, i, s in ((cap0, 0, -1), (cap1, len(pr) - 1, 1)):
        if cap and pr[i, 0] > 1e-6:
            ring_ = rows[i][:seg] if full else rows[i]
            ctr = V(c) + V(0, 0, pr[i, 1])
            if not full:
                ctr = ring_.mean(0)
            m_ = len(ring_)
            for j in range(m_ if full else m_ - 1):
                a, b = ring_[j], ring_[(j + 1) % m_]
                T = [ctr, b, a] if s > 0 else [ctr, a, b]
                F.poly(T, UP * s, [(q[0] - c[0], q[1] - c[1]) for q in T])
    return F.mesh()


def disc(c, r, seg=16, up=True, rings=1, a0=0.0):
    prof = [(r * (1 - k / rings), 0.0) for k in range(rings + 1)]
    if not up:
        prof = prof[::-1]
    return revolve(prof, seg, a0, c=c)


def wrap(m, R, a=0.0, c=(0, 0), z=0.0):
    """Bend a mesh built in local xy (x along the wall, y up, z outward) onto
    a cylinder of radius R, centred at angle a."""
    o = m.copy(); n = m.normals()
    t = math.radians(a) - o.v[:, 0] / R
    # seen from outside at the front, local +x points toward -x of the model
    s, co = np.sin(t), np.cos(t)
    r = R + o.v[:, 2]
    v = np.stack([c[0] + r * s, c[1] + r * co, z + o.v[:, 1]], 1)
    tx = np.stack([-co, s, np.zeros_like(t)], 1)
    rad = np.stack([s, co, np.zeros_like(t)], 1)
    o.n = norm(tx * n[:, 0:1] + UP * n[:, 1:2] + rad * n[:, 2:3])
    o.v = v
    return o


def sweep(pts, section, scale=1.0, caps=(False, False), up=(0, 0, 1), closed=False, smooth=False, twist=0.0):
    """Sweep a 2D section [(x, y)...] (counter-clockwise) along a polyline.
    Section y leans toward `up`. uv = (around, along) in model units."""
    P = np.asarray(pts, float)
    S = np.asarray(section, float)
    if area2(S) < 0:
        S = S[::-1]
    n, k = len(P), len(S)
    sc = ramp(scale, n) if np.ndim(scale) else np.full(n, float(scale))
    if sc.ndim == 1:
        sc = np.stack([sc, sc], 1)
    if closed:
        T = norm(np.roll(P, -1, 0) - np.roll(P, 1, 0))
    else:
        T = norm(np.gradient(P, axis=0))
    up = V(up)
    X = np.cross(T[0], up)
    if np.linalg.norm(X) < 1e-6:
        X = np.cross(T[0], (1, 0, 0))
    X = norm(X)
    rings, frames = [], []
    for i in range(n):
        X = X - T[i] * (X @ T[i]); X = norm(X)
        Y = np.cross(X, T[i])
        tw = math.radians(twist) * i / max(1, n - 1)
        Xr, Yr = X * math.cos(tw) + Y * math.sin(tw), Y * math.cos(tw) - X * math.sin(tw)
        frames.append((Xr, Yr))
        rings.append(P[i] + np.outer(S[:, 0] * sc[i, 0], Xr) + np.outer(S[:, 1] * sc[i, 1], Yr))
    rings = np.array(rings)
    # frame check: X x Y should equal T for counter-clockwise sections
    flip = np.cross(frames[0][0], frames[0][1]) @ T[0] < 0
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    per = np.concatenate([[0], np.cumsum(np.linalg.norm(np.roll(S, -1, 0) - S, axis=1))])
    e = norm(np.roll(S, -1, 0) - S)
    en = np.stack([e[:, 1], -e[:, 0]], 1)
    vn = norm(en + np.roll(en, 1, 0))
    F = Faces()
    segs = n if closed else n - 1
    for i in range(segs):
        i2 = (i + 1) % n
        a1 = along[i2] if i2 else along[i] + np.linalg.norm(P[0] - P[i])
        for j in range(k):
            j2 = (j + 1) % k
            Q = [rings[i][j], rings[i][j2], rings[i2][j2], rings[i2][j]]
            U = [(per[j], along[i]), (per[j + 1], along[i]), (per[j + 1], a1), (per[j], a1)]
            w3 = lambda ii, q: frames[ii][0] * q[0] + frames[ii][1] * q[1]
            if smooth:
                N = [w3(i, vn[j]), w3(i, vn[j2]), w3(i2, vn[j2]), w3(i2, vn[j])]
            else:
                N = None
            if flip:
                Q, U = Q[::-1], U[::-1]
                N = N[::-1] if N else None
            F.poly(Q, N, U)
    if not closed:
        for cap, i, s in ((caps[0], 0, -1), (caps[1], n - 1, 1)):
            if cap and sc[i].max() > 1e-5:
                Q = list(rings[i]); U = list(S * sc[i] + [0, 100.0])
                if (s < 0) != flip:
                    Q, U = Q[::-1], U[::-1]
                F.poly(Q, T[i] * s, U)
    return F.mesh()


def ngon(k, r=1.0, ph=0.0, sy=1.0):
    a = math.radians(ph) + np.arange(k) * TAU / k
    return np.stack([np.cos(a) * r, np.sin(a) * r * sy], 1)


def panel(o, ex, ey, nu=1, nv=1, uv0=(0, 0)):
    """Flat grid from corner o spanning ex and ey; faces along ex x ey."""
    o, ex, ey = V(o), V(ex), V(ey)
    lx, ly = np.linalg.norm(ex), np.linalg.norm(ey)
    N = norm(np.cross(ex, ey))
    F = Faces()
    for i in range(nu):
        for j in range(nv):
            cs = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            F.poly([o + ex * a / nu + ey * b / nv for a, b in cs], N, [(uv0[0] + lx * a / nu, uv0[1] + ly * b / nv) for a, b in cs])
    return F.mesh()


def flatpoly(outline, z=0.0, flip=False):
    p = np.asarray(outline, float)
    if area2(p) < 0:
        p = p[::-1]
    T = np.asarray(_cap(p))
    P = np.column_stack([p, np.full(len(p), z)])
    if flip:
        return Faces().poly(P, (0, 0, -1), p, T[:, ::-1]).mesh()
    return Faces().poly(P, (0, 0, 1), p, T).mesh()


# ---------------------------------------------------------------- batches
SPAN = 64.0


class Look:
    """Per texel view of the pieces in a batch."""
    pass


class Batch:
    """Many rigid pieces that share one painter and one finish.

    painter(t, L) -> colours. L.q and L.n are position and normal in each
    piece's own frame, L.h its half size, L.r a random number per piece,
    L.k extra numbers per piece, L.a and L.b the mesh's own uv, L.up the
    height within the piece and L.i its index.
    """

    def __init__(self, painter, gloss=0.08, metal=0.0, glow=0.0, texel=1.0, ao=1.0, seed=1, bone="root"):
        self.painter, self.fin = painter, dict(gloss=gloss, metal=metal, glow=glow)
        self.texel, self.ao, self.bone = texel, ao, bone
        self.rng = np.random.default_rng(seed)
        self.ms, self.R, self.o, self.h, self.r, self.k = [], [], [], [], [], []
        self.post = []

    def add(self, mesh, M=None, o=(0, 0, 0), h=None, r=None, k=(0, 0, 0, 0), world=False):
        """Add a mesh built in its own frame, placed by M and o. With
        world=True the mesh is already placed and M, o only describe it."""
        R = np.eye(3) if M is None else (np.asarray(M, float) if np.shape(M) == (3, 3) else rotm(*M))
        o = V(o)
        m = mesh.copy() if world else mesh.xf(R, o)
        m.normals()
        if h is None:
            # centre the frame on the piece's bounds
            loc = (m.v - o) @ R
            lo, hi = loc.min(0), loc.max(0)
            o = o + R @ ((lo + hi) / 2)
            h = np.maximum((hi - lo) / 2, 1e-3)
        i = len(self.ms)
        m.uv = np.column_stack([i * SPAN + np.clip(m.uv[:, 0], -30, 30) + 32, m.uv[:, 1]])
        self.ms.append(m); self.R.append(R); self.o.append(o); self.h.append(V(h))
        self.r.append(self.rng.random() if r is None else r)
        kk = np.zeros(4); kk[:len(k)] = k; self.k.append(kk)
        return m

    def tris(self):
        return sum(len(m.f) for m in self.ms)

    def paint(self, t):
        i = np.clip(np.floor(t.u / SPAN).astype(int), 0, len(self.ms) - 1)
        R, o = np.array(self.R), np.array(self.o)
        L = Look()
        L.i, L.a, L.b = i, t.u - i * SPAN - 32, t.v
        L.q = np.einsum("nji,nj->ni", R[i], t.p - o[i])
        L.n = np.einsum("nji,nj->ni", R[i], t.n)
        L.h, L.r, L.k = np.array(self.h)[i], np.array(self.r)[i], np.array(self.k)[i]
        # height within the piece, -1 at its bottom to 1 at its top
        ext = (np.abs(R[:, 2, :]) * np.array(self.h)).sum(1)
        L.up = np.clip((t.z - o[i, 2]) / np.maximum(ext[i], 1e-3), -1, 1)
        c = self.painter(t, L)
        for f in self.post:
            c = f(t, c)
        return c

    def emit(self, model, bone=None):
        if self.ms:
            model.add(join(self.ms), bone or self.bone, painted(self.paint, **self.fin), texel=self.texel, ao=self.ao)
        return self


def face_coords(L):
    """For box-like pieces: 2D position on the face a texel lies on, the
    face's half size, and the distance to the face's border."""
    ax = np.abs(L.n).argmax(1)
    idx = np.arange(len(ax))
    a = np.where(ax == 0, 1, 0); b = np.where(ax == 2, 1, 2)
    x, y = L.q[idx, a], L.q[idx, b]
    hx, hy = L.h[idx, a], L.h[idx, b]
    return x, y, hx, hy, np.maximum(np.minimum(hx - np.abs(x), hy - np.abs(y)), 0)


# ---------------------------------------------------------------- stone
GREY = dict(base="#8a8784", warm="#9a8f80", cool="#7a7f8a", dark="#3a3944", light="#cfc6b6", mortar="#3e3b44")
def tint(pal, r, r2, var=1.0):
    b, w, c = rgb(pal["base"]), rgb(pal["warm"]), rgb(pal["cool"])
    t = np.where(r2[:, None] < 0.5, lerp(c, b, (r2 * 2)[:, None]), lerp(b, w, (r2 * 2 - 1)[:, None]))
    t = lerp(b, t, min(1.0, var))
    return t * (1 + (r[:, None] - 0.5) * 0.28 * var)


def grain(P, f=1.0, seed=0):
    """Painterly mottling, about -1..1."""
    a = fbm(P, 8 * f, 3, seed) - 0.5
    b = noise(P * [1, 1, 1.7], 30 * f, seed + 7) - 0.5
    return a * 2.6 + b * 0.8


def crack(x, y, r, w, h, chance=0.2, width=0.004):
    """A jagged crack running in from the edge of some blocks. x, y are
    offsets from the block centre in model units."""
    on = hsh(r * 91.7, 3.1) < chance
    ang = (hsh(r * 13.1, 7.7) - 0.5) * 1.8
    off = (hsh(r * 51.3, 1.3) - 0.5) * 0.5
    ca, sa = np.cos(ang), np.sin(ang)
    u = x * ca - y * sa - off * w
    v = (x * sa + y * ca) * np.where(hsh(r * 7.1, 2.2) < 0.5, 1, -1)
    jag = (n2(v * 35 + r * 50, r * 20, 1, 3) - 0.5) * 0.04 + (n2(v * 100, r * 9, 1, 4) - 0.5) * 0.012
    d = np.abs(u + jag)
    reach = sstep(-0.25, 0.3, v / np.maximum(h, 1e-3))
    return (1 - sstep(width * 0.3, width * (0.6 + reach), d)) * on * sstep(0, 0.3, reach)


def stone_painter(pal=GREY, var=1.0, edge=0.02, f=1.0, cracks=0.2):
    """Painter for bevelled blocks in a Batch. L.k[0] shifts a block's value;
    L.k[1] = 1 marks a tile set in a wall, whose front is local +z."""
    dark, light = rgb(pal["dark"]), rgb(pal["light"])

    def paint(t, L):
        c = tint(pal, L.r, hsh(L.r * 100, 5.0), var) * (1 + L.k[:, 0:1])
        x, y, hx, hy, e = face_coords(L)
        tile = L.k[:, 1] > 0.5
        x = np.where(tile, L.q[:, 0], x); y = np.where(tile, L.q[:, 1], y)
        hx = np.where(tile, L.h[:, 0], hx); hy = np.where(tile, L.h[:, 1], hy)
        e = np.where(tile, np.maximum(np.minimum(hx - np.abs(x), hy - np.abs(y)), 0), e)
        c = c * (1 + 0.09 * grain(t.p, f, 2) + 0.10 * L.up)[:, None]
        wob = noise(t.p, 28, 5)
        rim = 1 - sstep(edge * 0.4, edge * (0.9 + 1.0 * wob), e)
        lit = np.clip(0.6 + 0.7 * t.n[:, 2] + 0.4 * L.up, 0, 1.2)
        c = c * (1 - 0.1 * sstep(0.5, 1.0, t.n[:, 2]))[:, None]
        c = over(c, light, rim * 0.42 * lit)
        c = over(c, dark, rim * np.clip(0.55 - lit, 0, 1) * 0.9)
        c = c * (1 - 0.2 * sstep(-0.1, -0.9, t.n[:, 2]))[:, None]
        # the sunk rim of a tile
        sunk = tile * sstep(0.2, -1.0, L.q[:, 2] / L.h[:, 2])
        c = over(c, dark, sunk * 0.45)
        if cracks:
            c = over(c, dark, crack(x, y, L.r, 2 * hx, 2 * hy, cracks) * 0.65)
        c = over(c, dark, sstep(0.80, 0.87, noise(t.p, 40, 9)) * 0.22)
        return c
    return paint


class Courses:
    """A layout of stone courses over a strip `span` wide, for painting
    masonry. With wrap the strip closes on itself."""

    def __init__(self, span, height=0.11, width=0.2, rows=40, seed=0, wrap=True, jitter=0.35, z0=0.0):
        rng = np.random.default_rng(seed)
        self.span, self.wrap, self.z0, self.seed = span, wrap, z0, seed
        hs = height * rng.uniform(0.85, 1.15, rows)
        self.zs = np.concatenate([[0], np.cumsum(hs)])
        self.rows = []
        K = int(span / (width * (1 - jitter))) + 4
        self.J = np.full((rows, K + 1), 1e9)
        self.off = rng.uniform(0, width, rows)
        for i in range(rows):
            n = max(1, int(round(span / width)))
            w = rng.uniform(1 - jitter, 1 + jitter, n)
            w = w / w.sum() * span
            self.J[i, :n + 1] = np.concatenate([[0], np.cumsum(w)])
            self.J[i, n] = span

    def at(self, s, z):
        """Returns (x, y, w, h, r, r2): offset from the block centre, block
        size and two random numbers."""
        z = z - self.z0
        row = np.clip(np.searchsorted(self.zs, z, side="right") - 1, 0, len(self.off) - 1)
        u = (s + self.off[row]) % self.span
        # find the block in each row
        key = (np.arange(len(self.off))[:, None] * (self.span * 4 + 10) + np.minimum(self.J, self.span * 2)).ravel()
        kk = row * (self.span * 4 + 10) + u
        j = np.searchsorted(key, kk, side="right") - 1
        J = self.J.ravel()
        x0, x1 = J[j], J[j + 1]
        y0, y1 = self.zs[row], self.zs[row + 1]
        w, h = x1 - x0, y1 - y0
        return u - x0 - w / 2, z - y0 - h / 2, w, h, hsh(j, self.seed + 0.5), hsh(j, self.seed + 9.5)

    def blocks(self, z0, z1):
        """(s centre, z centre, w, h) of every block between two heights."""
        out = []
        for i in range(len(self.off)):
            a, b = self.zs[i] + self.z0, self.zs[i + 1] + self.z0
            if a < z0 - 1e-6 or b > z1 + 1e-6:
                continue
            J = self.J[i][self.J[i] < 1e8]
            for p, q in zip(J, J[1:]):
                out.append((((p + q) / 2 - self.off[i]) % self.span, (a + b) / 2, q - p, b - a))
        return out


def masonry(C, s, z, P, pal=GREY, var=1.0, gap=0.006, bev=0.018, cracks=0.15, f=1.0):
    """Hand painted stone courses."""
    # wobble the joints a little
    ws = (noise(P, 14, 31) - 0.5) * 0.012
    wz = (noise(P, 14, 32) - 0.5) * 0.010
    x, y, w, h, r, r2 = C.at(s + ws, z + wz)
    dark, light, mortar = rgb(pal["dark"]), rgb(pal["light"]), rgb(pal["mortar"])
    rad = np.minimum(w, h) * 0.22
    qx, qy = np.abs(x) - (w / 2 - gap - rad), np.abs(y) - (h / 2 - gap - rad)
    d = -(np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rad)
    # chipped corners
    chip = sstep(0.62, 0.8, noise(P, 22, 33)) * 0.012
    d = d - chip
    c = tint(pal, r, r2, var)
    c = c * (1 + 0.09 * grain(P, f, 2) + 0.13 * (y / (h / 2)))[:, None]
    # which way the nearest edge faces
    ex, ey = w / 2 - np.abs(x), h / 2 - np.abs(y)
    vert = sstep(-0.01, 0.01, ex - ey)
    ny = np.sign(y) * vert
    rim = 1 - sstep(bev * 0.3, bev * (1.0 + 0.6 * noise(P, 30, 5)), d)
    c = over(c, light, rim * (0.18 + 0.5 * np.maximum(ny, 0) + 0.12 * (1 - vert)))
    c = over(c, dark, rim * 0.6 * np.maximum(-ny, 0))
    # pillow shading
    c = c * (0.93 + 0.07 * sstep(0, bev * 2.5, d))[:, None]
    if cracks:
        c = over(c, dark, crack(x, y, r, w, h, cracks) * 0.6)
    c = over(c, dark, sstep(0.80, 0.87, noise(P, 40, 9)) * 0.2)
    m = mortar * (0.85 + 0.3 * noise(P, 25, 8))[:, None]
    return over(m, c, sstep(-0.002, 0.004, d))


def round_s(t, c=(0, 0), R=0.5):
    """Arc length around a vertical axis, matching `polar` angles."""
    a = np.arctan2(t.x - c[0], t.y - c[1])
    return (a % TAU) * R


def box_s(t):
    """Planar coordinates for painting masonry on boxy walls."""
    n = np.abs(t.n)
    s = np.where(n[:, 0] > n[:, 1], t.y + 7.3, t.x + np.where(t.n[:, 1] < 0, 3.1, 0))
    z = t.z.copy()
    top = n[:, 2] > 0.7
    return np.where(top, t.x, s), np.where(top, t.y + 2, z)


# ---------------------------------------------------------------- timber
WOOD = ("#3a2010", "#64391a", "#8e5a2c", "#b47e44", "#d2a266")
BARK = ("#2c2016", "#4a3824", "#685234", "#86704a", "#a48e62")


def woodgrain(across, along, r, f=1.0):
    """Streaks of grain, about -1..1."""
    o = r * 37.0
    w = n2(across * 9 * f + o, along * 1.5 * f, 1, 1) - 0.5
    a = n2(across * 55 * f + o + w * 3, along * 3.0 * f, 1, 2) - 0.5
    b = n2(across * 120 * f + o + w * 4, along * 7 * f, 1, 3) - 0.5
    line = np.sin((across * 70 * f + w * 9 + o)) * 0.5
    line = sstep(0.25, 0.5, line) * sstep(-0.1, 0.3, n2(across * 20 * f + o, along * 4, 1, 6) - 0.5)
    return a * 1.5 + b * 0.7 - line * 0.6 + w * 0.8


def wood_painter(pal=WOOD, tone=0.5, var=0.16, edge=0.012, axis=None, f=1.0):
    """Painter for timbers in a Batch. Grain follows the longest local axis
    (or `axis`). L.k[0] shifts the tone."""

    def paint(t, L):
        idx = np.arange(len(L.r))
        ax = L.h.argmax(1) if axis is None else np.full(len(idx), axis)
        fa = np.abs(L.n).argmax(1)
        o1, o2 = (ax + 1) % 3, (ax + 2) % 3
        cr = np.where(fa == o1, o2, o1)
        along, across = L.q[idx, ax], L.q[idx, cr]
        hc = L.h[idx, cr]
        ring_ = L.k[:, 1] > 0.5  # a hoop: grain runs around
        along = np.where(ring_, L.a, along); across = np.where(ring_, L.q[:, 2] + 0.5 * (np.hypot(L.q[:, 0], L.q[:, 1]) - L.h[:, 0]), across)
        hc = np.where(ring_, L.h[:, 2], hc)
        g = woodgrain(across, along, L.r, f)
        v = tone + (L.r - 0.5) * 2 * var + L.k[:, 0] + g * 0.13 + 0.06 * L.up
        e = np.maximum(hc - np.abs(across), 0)
        rim = 1 - sstep(edge * 0.3, edge * 1.3, e)
        v = v + rim * (0.10 + 0.12 * np.clip(t.n[:, 2] + 0.5, 0, 1))
        end = (fa == ax) & ~ring_
        if end.any():
            rr = np.hypot(L.q[idx, o1], L.q[idx, o2]) + (noise(t.p, 30, 3) - 0.5) * 0.01
            v = np.where(end, tone + 0.12 + L.k[:, 0] + 0.08 * np.sin(rr * 420) - 0.1, v)
        # ends of boards darken a touch
        el = np.maximum(L.h[idx, ax] - np.abs(along), 0)
        v = v - 0.12 * (1 - sstep(0, 0.03, el)) * (~end & ~ring_)
        return ramp3(pal, v)
    return paint


def planks(s, z, P, width=0.08, pal=WOOD, tone=0.5, var=0.14, seed=0, length=None, gap=0.005, f=1.0):
    """Painted boards running along z, side by side along s."""
    i = np.floor(s / width)
    x = s - (i + 0.5) * width
    r = hsh(i, seed + 0.3)
    along = z
    endd = np.full_like(s, 9.0)
    if length:
        zz = z + r * length
        j = np.floor(zz / length)
        endd = np.minimum(zz - j * length, (j + 1) * length - zz)
        r = hsh(i, j, seed + 0.7)
    g = woodgrain(x, along, r, f)
    e = width / 2 - np.abs(x)
    v = tone + (r - 0.5) * 2 * var + g * 0.13
    v = v + 0.12 * (1 - sstep(gap, gap + 0.012, e)) * (x < 0) - 0.08 * (1 - sstep(gap, gap + 0.012, e)) * (x > 0)
    c = ramp3(pal, v)
    seam = 1 - sstep(gap * 0.4, gap * 1.2, np.minimum(e, endd))
    return over(c, rgb(pal[0]) * 0.6, seam)


# ---------------------------------------------------------------- metal
def gold_painter(tone=0.0):
    pal = ("#7a4a10", "#b87a1c", "#e8b030", "#ffd860", "#fff0a8")

    def paint(t, L=None):
        v = 0.55 + tone + 0.3 * t.n[:, 2] + (fbm(t.p, 18, 2, 4) - 0.5) * 0.5
        if L is not None:
            v = v + 0.15 * L.up
        return ramp3(pal, v)
    return paint


def iron_painter(tone=0.0):
    pal = ("#1e1e26", "#34363f", "#4e525e", "#747a88", "#a0a6b0")

    def paint(t, L=None):
        v = 0.45 + tone + 0.25 * t.n[:, 2] + (fbm(t.p, 20, 2, 6) - 0.5) * 0.5
        if L is not None:
            x, y, hx, hy, e = face_coords(L)
            v = v + 0.18 * (1 - sstep(0.002, 0.01, e))
        c = ramp3(pal, v)
        return over(c, "#6a3c22", sstep(0.62, 0.8, fbm(t.p, 12, 2, 8)) * 0.35)
    return paint


def gold(texel=1.0, tone=0.0, **kw):
    return Batch(gold_painter(tone), gloss=0.7, metal=0.55, texel=texel, ao=0.6, **kw)


def iron(texel=1.0, tone=0.0, **kw):
    return Batch(iron_painter(tone), gloss=0.5, metal=0.5, texel=texel, ao=0.7, **kw)


# ---------------------------------------------------------------- roofs
BLUE = ("#0e1c5c", "#1a3494", "#2850c4", "#4474e0", "#7aa4f4")


def shingles(a, v, rows, n0, n1=None, pal=BLUE, seed=0, tone=0.5, R=0.5, H=0.6, scallop=0.25):
    """Roof tiles on a cone. a is the angle in turns 0..1, v runs 0 at the
    eave to 1 at the tip. n0 tiles around at the eave, n1 near the tip."""
    n1 = n1 or max(4, n0 // 3)
    # scalloped lower edge shifts the row boundary
    def layout(vv):
        fr = vv * rows
        row = np.floor(fr)
        n = np.maximum(3, np.round(lerp(n0, n1, np.clip(row / max(rows - 1, 1), 0, 1))))
        u = a * n + 0.5 * (row % 2)
        return row, fr - row, n, u
    row, fv, n, u = layout(v)
    fu = u - np.floor(u)
    # the tile above overlaps with a rounded lip
    row2, fv2, n2_, u2 = layout(v + scallop / rows)
    fu2 = u2 - np.floor(u2)
    lip = scallop * (1 - np.sqrt(np.maximum(1 - (2 * fu2 - 1) ** 2, 0)))
    lipd = (scallop - lip)  # how far the upper tile hangs down, in rows
    hang = (row2 > row) & ((1 - fv) < lipd)
    row = np.where(hang, row2, row); n = np.where(hang, n2_, n); u = np.where(hang, u2, u)
    fv = np.where(hang, fv - 1, fv); fu = u - np.floor(u)
    ci = np.floor(u) % n
    r = hsh(row, ci, seed + 0.1); r2 = hsh(row, ci, seed + 4.1)
    mylip = scallop * np.sqrt(np.maximum(1 - (2 * fu - 1) ** 2, 0))
    dv = fv + mylip  # height above this tile's lower lip
    tw = TAU * R * (1 - v * 0.8) / n
    th = H / rows
    du = (0.5 - np.abs(fu - 0.5)) * tw
    val = tone + (r - 0.5) * 0.26 + 0.10 * v
    val = val + 0.16 * (1 - sstep(0.0, 0.7, dv)) - 0.05
    # shadow cast by the row above
    na = np.maximum(3, np.round(lerp(n0, n1, np.clip((row + 1) / max(rows - 1, 1), 0, 1))))
    ua = a * na + 0.5 * ((row + 1) % 2)
    fa = ua - np.floor(ua)
    above = (1 - fv) - scallop * np.sqrt(np.maximum(1 - (2 * fa - 1) ** 2, 0))
    val = val - 0.26 * (1 - sstep(0.0, 0.5, above))
    val = val + 0.22 * (1 - sstep(0.0, 0.012 / th + 0.04, dv))
    c = ramp3(pal, val)
    c = c * (1 + (r2[:, None] - 0.5) * np.array([0.25, 0.1, 0.0]))
    c = over(c, rgb(pal[0]) * 0.55, (1 - sstep(0.002, 0.007, du)) * 0.85)
    c = over(c, rgb(pal[0]) * 0.6, (1 - sstep(0.0, 0.05, dv)) * 0.5)
    return c


def cone_roof(model, c, R, H, z, rows=6, n0=16, seg=20, flare=0.35, pal=BLUE, step=0.018, tiers=None, under="#4a2c18",
              lip=0.03, texel=1.0, seed=0, tip=0.02, tone=0.5, ao=0.7):
    """A conical tiled roof with its eave at height z. Each tier of tiles
    stands proud of the one below. Returns the profile function r(v)."""
    tiers = tiers or rows
    c = V(c[0], c[1], 0)

    def rad(v):
        v = np.asarray(v, float)
        # concave sweep: flared at the eave, straight toward the tip
        k = (1 - v) * (1 - flare) + flare * (1 - v) ** 2.2
        return tip + (R - tip) * k

    prof, vs = [], []
    for i in range(tiers):
        v0, v1 = i / tiers, (i + 1) / tiers
        st = step * (1 - 0.5 * v0)
        prof += [(float(rad(v0)) + st, z + H * v0 - (0.0 if i == 0 else st * 0.3)), (float(rad(v1)), z + H * v1)]
    # build each tier separately so that uv.y carries v
    ang = np.linspace(0, TAU, seg + 1)
    D = np.stack([np.sin(ang), np.cos(ang), np.zeros_like(ang)], 1)
    G = Faces()
    for i in range(tiers):
        (r0, z0), (r1, z1) = prof[2 * i], prof[2 * i + 1]
        v0, v1 = i / tiers, (i + 1) / tiers
        sl = norm(V(z1 - z0, r0 - r1))
        A = c + D * r0 + V(0, 0, z0); B = c + D * r1 + V(0, 0, z1)
        N = D * sl[0] + UP * sl[1]
        for j in range(seg):
            G.poly([A[j + 1], A[j], B[j], B[j + 1]], [N[j + 1], N[j], N[j], N[j + 1]],
                   [((j + 1) / seg, v0), (j / seg, v0), (j / seg, v1), ((j + 1) / seg, v1)])
        if i + 1 < tiers:
            r2, z2 = prof[2 * i + 2]
            Cc = c + D * r2 + V(0, 0, z2)
            for j in range(seg):
                G.poly([B[j + 1], B[j], Cc[j], Cc[j + 1]], -UP * 0.8 + D[j] * 0.6, [(0, -1)] * 4)
    roof = G.mesh()

    def paint(t):
        col_ = shingles(t.u, np.clip(t.v, 0, 0.9999), rows, n0, max(5, int(n0 * 0.4)), pal, seed, tone, R, math.hypot(H, R))
        col_ = col_ * (1 + 0.06 * grain(t.p, 1.5, 3))[:, None]
        return np.where((t.v < -0.5)[:, None], rgb(pal[0]) * 0.7, col_)
    model.add(roof, "root", painted(paint, gloss=0.3), texel=texel, ao=ao)
    # eave thickness and underside
    r0 = prof[0][0]
    if lip > 0:
        eave = revolve([(r0 * 0.97, z - lip), (r0, z)], seg, c=c)
        model.add(eave, "root", painted(lambda t: col(rgb(pal[1]) * 0.8, len(t.x)), gloss=0.2), texel=0.5)
    if under is not None:
        soffit = revolve([(0.0, z - lip + 0.03), (r0 * 0.97, z - lip)], seg, c=c)
        model.add(soffit, "root", painted(lambda t: planks(t.x - c[0], t.y - c[1], t.p, 0.07, tone=0.3) * 0.8 if under == "wood" else col(under, len(t.x))), texel=0.4)
    return rad


def finial(batch, p, s=1.0, seg=8):
    """A turned golden spike standing on p."""
    pr = [(0.055, -0.02), (0.064, 0.005), (0.03, 0.04), (0.024, 0.06), (0.045, 0.095), (0.022, 0.135), (0.032, 0.155), (0.0, 0.28)]
    batch.add(revolve([(r * s, z * s) for r, z in pr], seg, hard=50), o=p)


def knob(batch, p, r, seg=6):
    pr = [(0, -r), (r * 0.9, -r * 0.45), (r * 0.9, r * 0.45), (0, r)]
    batch.add(revolve(pr, seg, hard=80), o=p)


def stud(batch, p, d, r, k=4):
    """A little pyramid rivet on a surface facing d."""
    S = ngon(k, r, 45)
    F = Faces()
    tip = V(0, 0, r * 0.7)
    for i in range(k):
        a, b = S[i], S[(i + 1) % k]
        F.poly([(*a, 0), (*b, 0), tip])
    batch.add(F.mesh(), facing(d), p)


# ---------------------------------------------------------------- emblems (2D distance fields, y up, about -1..1)
def sd_seg(x, y, ax, ay, bx, by, ra, rb=None):
    rb = ra if rb is None else rb
    dx, dy = bx - ax, by - ay
    t = np.clip(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0, 1)
    return np.hypot(x - ax - t * dx, y - ay - t * dy) - (ra + (rb - ra) * t)


def sd_box(x, y, cx, cy, hx, hy, r=0.0):
    qx, qy = np.abs(x - cx) - hx + r, np.abs(y - cy) - hy + r
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def sd_poly(x, y, pts):
    P = np.asarray(pts, float)
    d = np.full_like(x, 1e9); s = np.ones_like(x)
    for i in range(len(P)):
        a, b = P[i - 1], P[i]
        e = b - a; w0, w1 = x - a[0], y - a[1]
        t = np.clip((w0 * e[0] + w1 * e[1]) / (e @ e), 0, 1)
        d = np.minimum(d, np.hypot(w0 - e[0] * t, w1 - e[1] * t))
        c1 = y >= a[1]; c2 = y < b[1]; c3 = e[0] * w1 > e[1] * w0
        s = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -s, s)
    return d * s


def sd_path(x, y, pts, radii):
    d = np.full_like(x, 1e9)
    for i in range(len(pts) - 1):
        d = np.minimum(d, sd_seg(x, y, *pts[i], *pts[i + 1], radii[i], radii[i + 1]))
    return d


def lily(x, y):
    """Fleur-de-lis."""
    ax = np.abs(x)
    # central petal
    mid = sd_path(ax, y, [(0, -0.2), (0, 0.25), (0, 0.55), (0, 0.98)], [0.07, 0.2, 0.17, 0.01])
    # side petals curling outward and down
    side = sd_path(ax, y, [(0.1, -0.2), (0.2, 0.12), (0.38, 0.36), (0.6, 0.36), (0.72, 0.18), (0.66, -0.04), (0.56, -0.12)],
                   [0.06, 0.09, 0.13, 0.13, 0.1, 0.06, 0.02])
    band = sd_box(ax, y, 0, -0.27, 0.36, 0.075, 0.03)
    foot = sd_path(ax, y, [(0, -0.35), (0, -0.6), (0, -0.92)], [0.08, 0.13, 0.01])
    curl = sd_path(ax, y, [(0.14, -0.36), (0.26, -0.55), (0.42, -0.62), (0.5, -0.54)], [0.06, 0.08, 0.06, 0.02])
    d = np.minimum.reduce([mid, side, foot, curl])
    d = np.maximum(d, -sd_box(ax, y, 0, -0.27, 0.5, 0.12))
    return np.minimum(d, band)


def crest(x, y):
    """The castle's charge: a crowned lozenge between raised wings."""
    ax = np.abs(x)
    body = sd_poly(x, y, [(0, 0.5), (0.26, 0.12), (0.3, -0.22), (0, -0.98), (-0.3, -0.22), (-0.26, 0.12)])
    w1 = sd_path(ax, y, [(0.22, -0.12), (0.5, 0.02), (0.7, 0.3), (0.74, 0.62)], [0.13, 0.13, 0.09, 0.01])
    w2 = sd_path(ax, y, [(0.24, -0.36), (0.5, -0.3), (0.68, -0.1)], [0.1, 0.09, 0.01])
    crown = sd_poly(x, y, [(-0.26, 0.62), (0.26, 0.62), (0.34, 0.98), (0.14, 0.82), (0, 1.04), (-0.14, 0.82), (-0.34, 0.98)])
    d = np.minimum(body, np.maximum(np.minimum(w1, w2), 0.07 - body))
    d = np.maximum(d, -(np.abs(x) + np.abs(y + 0.1) * 0.6 - 0.12))
    return np.minimum(d, crown)


def arrow_mark(x, y):
    """Two crossed arrows."""
    d = np.full_like(x, 1e9)
    for s in (1, -1):
        u = (x * s + y) * 0.7071; v = (y - x * s) * 0.7071
        d = np.minimum(d, sd_seg(u, v, 0, -0.9, 0, 0.6, 0.07))
        d = np.minimum(d, sd_poly(u, v, [(0, 1.05), (0.26, 0.55), (-0.26, 0.55)]))
        for k in (0, 0.22):
            d = np.minimum(d, sd_seg(np.abs(u), v, 0, -0.55 - k, 0.22, -0.78 - k, 0.06))
    return d


EMBLEMS = {"lily": lily, "crest": crest, "arrows": arrow_mark}
CLOTH = ("#101c66", "#1a2f9c", "#2444c8", "#3a62e4", "#6a90f4")
TRIM = ("#8a5410", "#c88a1c", "#f0bc34", "#ffdc68", "#fff2b0")


# ---------------------------------------------------------------- cloth
class Rig:
    """Collects the moving parts of a scenery model into one idle loop."""

    def __init__(self, model):
        self.m, self.moves = model, []

    def add(self, fn):
        self.moves.append(fn)

    def done(self, dur=3.0):
        if self.moves:
            def idle(p, t):
                for f in self.moves:
                    f(p, t)
            self.m.clip("idle", dur, idle, loop=True)


def chain_weights(names, s):
    """Smooth weights along a chain of bones for s in 0..len(names)."""
    n = len(names)
    s = np.clip(s, 0.5, n - 0.5)
    return {nm: np.clip(1 - np.abs(s - (i + 0.5)), 0, 1) + 1e-6 * (i == 0) for i, nm in enumerate(names)}


def banner(model, rig, top, d, w, h, emblem="lily", tail="point", bones=3, name="flag", amp=1.0, ph=0.0, nu=4, nv=8,
           cloth=CLOTH, trim=TRIM, texel=1.6, mark=0.62, still=False, folds=2.0, bow=0.0):
    """A hanging banner whose top edge is centred at `top`, facing d."""
    top, d = V(top), norm(V(d[0], d[1], 0))
    X = np.cross(UP, d)  # viewer's right
    cut = {"point": 0.22, "swallow": 0.2, "flat": 0.0, "round": 0.15}[tail]

    def hem(u):  # fraction of h where the cloth ends at u in -1..1
        u = np.asarray(u, float)
        if tail == "point":
            return 1 - cut * np.abs(u)
        if tail == "swallow":
            return 1 - cut * (1 - np.abs(u))
        if tail == "round":
            return 1 - cut * (1 - np.sqrt(np.maximum(1 - u * u, 0)))
        return np.ones_like(u)

    def pos(u, v):
        vv = v * hem(u)
        f = 0.012 * w / 0.25 * math.sin(u * math.pi * folds * 0.5 + 0.6) * (0.3 + 0.7 * vv)
        f += bow * vv * vv + 0.01 * math.sin(vv * 5 + ph * 6) * vv
        return top + X * (u * w / 2) + d * f - UP * (vv * h)

    G = Faces()
    us = np.linspace(-1, 1, nu + 1); vs = np.linspace(0, 1, nv + 1)
    for i in range(nv):
        for j in range(nu):
            cs = [(us[j], vs[i + 1]), (us[j + 1], vs[i + 1]), (us[j + 1], vs[i]), (us[j], vs[i])]
            G.poly([pos(a, b) for a, b in cs], d, [(a * w / 2, b * float(hem(a)) * h) for a, b in cs])
    mesh = G.mesh()
    mesh.n = vnormals(mesh.v, mesh.f)
    em = EMBLEMS.get(emblem) if isinstance(emblem, str) else emblem
    es = w * 0.5 * mark * 1.15
    ey = h * (0.44 if tail != "flat" else 0.5)

    def paint(t):
        x, y = t.u, t.v
        u = x / (w / 2)
        fold = np.sin(u * math.pi * folds * 0.5 + 0.6 + y * 3)
        val = 0.52 + 0.16 * fold * (0.4 + 0.6 * y / h) - 0.12 * (y / h) + 0.06
        val = val + (n2(x * 30, y * 6, 1, 3) - 0.5) * 0.18
        val = val - 0.25 * (1 - sstep(0, 0.05, y))
        c = ramp3(cloth, val)
        # distance to the cloth's edge
        side = w / 2 - np.abs(x)
        slope = {"point": cut * h / (w / 2), "swallow": cut * h / (w / 2), "round": 0.6, "flat": 0}[tail]
        bot = (hem(u) * h - y) / math.sqrt(1 + slope * slope)
        e = np.minimum(side, bot)
        bw = w * 0.085
        aa = 0.004
        g = sstep(bw * 0.25 - aa, bw * 0.25 + aa, e) * (1 - sstep(bw * 1.15 - aa, bw * 1.15 + aa, e))
        g = np.maximum(g, (1 - sstep(bw * 0.9, bw * 0.9 + aa, np.abs(y - h * 0.07) + bw * 0.5)))
        gv = 0.6 + 0.2 * fold - 0.15 * y / h
        if em is not None:
            ex, eyy = x / es, (ey - y) / es
            dist = em(ex, eyy) * es
            sh = em(ex - 0.06, eyy + 0.08) * es
            c = c * (1 - 0.4 * (1 - sstep(-aa, aa * 2, sh)))[:, None]
            gm = 1 - sstep(-aa, aa, dist)
            gv = np.where(gm > 0.01, 0.62 + 0.25 * eyy + 0.1 * fold - 0.25 * sstep(-0.012, 0, dist) * (eyy < 0.2), gv)
            g = np.maximum(g, gm)
        return over(c, ramp3(trim, gv), g)

    mat_ = painted(paint, gloss=0.05)
    if still or rig is None:
        model.add(mesh, "root", mat_, texel=texel, ao=0.5)
        return []
    pts = [top - UP * h * i / bones for i in range(bones + 1)]
    names = model.chain(name, "root", pts)

    def wts(P):
        return chain_weights(names, (top[2] - P[:, 2]) / h * bones)
    model.add(mesh, wts, mat_, texel=texel, ao=0.5)
    def move(p, t):
        # a negative turn about X swings the cloth outward
        for i, nm in enumerate(names):
            k = (1.6 + 2.2 * i) * amp
            p.turn(nm, X, -(k * (0.9 + 0.9 * wave(t, ph - i * 0.18))))
            p.turn(nm, d, 1.2 * amp * wave(t, ph + 0.3 - i * 0.15) * (i + 1) * 0.6)
    rig.add(move)
    return names


# ---------------------------------------------------------------- laying stones
def stone(batch, c, size, M=None, bev=0.018, hide=("-z",), tone=0.0, jit=0.0, cheap=False, soft=0.5):
    """A free standing bevelled block of full `size`, centred at c."""
    h = V(size) / 2
    m = cbox(h, bev, hide, soft, edges=not cheap)
    if jit:
        m = jitter(m, jit, batch.rng)
    return batch.add(m, M, c, h=h, k=(tone, 0))


def jitter(m, amt, rng):
    """Nudge the corners of a mesh, keeping shared corners together."""
    ids = weld_ids(m.v, 1e-4)
    off = rng.uniform(-amt, amt, (ids.max() + 1, 3))
    o = m.copy(); o.v = o.v + off[ids]
    return o


def tile_mesh(w, h, d, bev, rng=None, jit=0.0, cut=0.0, deep=False):
    """A wall stone in local xy facing +z, from z = 0 to d."""
    if cut and rng is not None:
        cuts = [cut * rng.uniform(0.6, 1.6) if rng.random() < 0.4 else 0 for _ in range(4)]
        o = rect(w, h, cuts if any(cuts) else 0.0)
    else:
        o = rect(w, h)
    if jit and rng is not None:
        o = o + rng.uniform(-jit, jit, o.shape)
    return prism(o, d, bev if deep else d, soft=0.6)


def tile(batch, c, M, w, h, d=0.02, bev=0.015, tone=0.0, jit=0.004, cut=0.0, deep=False):
    """A stone standing proud of a flat wall. c is on the wall, M from facing()."""
    m = tile_mesh(w, h, d, bev, batch.rng, jit, cut, deep)
    return batch.add(m, M, c, k=(tone, 1))


def wall_tiles(batch, C, c, R, z0, z1, d=0.018, chance=1.0, gap=0.008, skip=None, rad=None, tone=0.0, cut=0.0):
    """Real stones following a Courses layout on a round wall."""
    rng = batch.rng
    for s, z, w, h in C.blocks(z0, z1):
        a = math.degrees(s / C.span * TAU)
        if rng.random() > chance or (skip and skip(a, z, w, h)):
            continue
        r = rad(z) if rad else R
        ww = w * (TAU * r / C.span) - gap
        dd = d * rng.uniform(0.7, 1.3)
        m = tile_mesh(ww, h - gap, dd, dd, rng, 0.004, cut)
        slope = 0.0
        if rad:
            slope = math.degrees(math.atan2(rad(z - 0.05) - rad(z + 0.05), 0.1))
        o = outward(a)
        t = math.radians(slope)
        M = facing(o * math.cos(t) + UP * math.sin(t))
        # sink the flat tile so its middle meets the curve
        sag = r * (1 - math.cos(min(ww / 2 / r, 1.2)))
        batch.add(m, M, polar(a, r - sag * 0.8 - 0.004, z, c), k=(tone, 1))


# ---------------------------------------------------------------- timbers and fittings
def timber(batch, a, b, w, d=None, bev=0.012, side=None, caps=(False, False), tone=0.0, cheap=False):
    """A squared beam from a to b, w wide and d deep (full sizes). `side`
    is the direction its depth faces."""
    a, b = V(a), V(b)
    d = d or w
    L = np.linalg.norm(b - a)
    z = norm(b - a)
    y = V(side) if side is not None else (UP if abs(z[2]) < 0.9 else V(0, 1, 0))
    y = y - z * (y @ z)
    if np.linalg.norm(y) < 1e-6:
        y = V(1, 0, 0) - z * z[0]
    y = norm(y); x = np.cross(y, z)
    M = np.stack([x, y, z], 1)
    sec = rect(w, d, 0 if cheap else min(bev, min(w, d) * 0.3))
    m = sweep([(0, 0, -L / 2), (0, 0, L / 2)], sec, caps=caps, up=(0, 1, 0))
    return batch.add(m, M, (a + b) / 2, h=(w / 2, d / 2, L / 2), k=(tone,))


def pole(batch, a, b, r0, r1=None, seg=6, caps=(False, True), tone=0.0):
    a, b = V(a), V(b)
    L = np.linalg.norm(b - a)
    M = frame(b - a)
    m = sweep([(0, 0, -L / 2), (0, 0, L / 2)], ngon(seg, 1.0), scale=[r0, r1 or r0], caps=caps, up=(0, 1, 0), smooth=True)
    return batch.add(m, M, (a + b) / 2, h=(r0, r0, L / 2), k=(tone,))


def hoop(batch, c, r, z, w, h, seg=16, a0=0.0, arc=360.0, bev=0.012, tone=0.0, inner=False):
    """A beam bent around a vertical axis; r is its outer radius."""
    prof = [(r - w, z - h / 2), (r - bev, z - h / 2), (r, z - h / 2 + bev), (r, z + h / 2 - bev), (r - bev, z + h / 2), (r - w, z + h / 2)]
    if inner:
        prof.append((r - w, z - h / 2))
    m = revolve(prof, seg, a0, arc, c=(c[0], c[1], 0), hard=30)
    return batch.add(m, None, (c[0], c[1], z), h=(r, r, h / 2), k=(tone, 1), world=True)


def arch_pts(w, h, n=8, rise=None, z0=0.0):
    """Outline of an arched opening w wide and h tall, counter-clockwise
    from the bottom left. rise < w/2 gives a segmental arch."""
    r = w / 2
    rise = r if rise is None else rise
    R = (r * r + rise * rise) / (2 * rise)
    cz = h - R
    a0 = math.atan2(R - rise, r)
    pts = [(-r, z0), (r, z0)]
    for i in range(n + 1):
        a = a0 + (math.pi - 2 * a0) * i / n
        pts.append((R * math.cos(a), cz + R * math.sin(a)))
    return np.array(pts)


def arch_geom(w, h, rise=None):
    r = w / 2
    rise = r if rise is None else rise
    R = (r * r + rise * rise) / (2 * rise)
    return R, h - R, math.atan2(R - rise, r)


def voussoirs(batch, o, M, w, h, thick=0.1, depth=0.05, n=9, rise=None, bev=0.015, jambs=3, gap=0.008, key=1.25, z0=0.0, tone=0.05, cheap=False):
    """Wedge stones around an arched opening and blocks down its jambs.
    o is the bottom centre of the opening on the wall, M from facing()."""
    R, cz, a0 = arch_geom(w, h, rise)
    o = V(o)
    rng = batch.rng
    span = math.pi - 2 * a0
    for i in range(n):
        g = gap / R / 2
        A, B = a0 + span * i / n + g, a0 + span * (i + 1) / n - g
        isk = i == n // 2 and n % 2 == 1
        th = thick * (key if isk else rng.uniform(0.92, 1.08))
        dd = depth * (1.35 if isk else rng.uniform(0.85, 1.15))
        mid = (A + B) / 2
        P = lambda a, rr: np.array([rr * math.cos(a), cz + rr * math.sin(a)])
        q = [P(A, R), P(A, R + th), P(B, R + th), P(B, R)]
        ctr = np.mean(q, 0)
        # build in the stone's own frame so that its edges paint well
        ca, sa = math.cos(mid), math.sin(mid)
        Rl = np.array([[sa, ca, 0], [-ca, sa, 0], [0, 0, 1.0]])
        loc = (np.array(q) - ctr) @ Rl[:2, :2]
        m = prism(loc, dd, 0.0 if cheap else bev, soft=0.5, taper=bev if cheap else 0.0)
        batch.add(m, M @ Rl, o + M @ V(ctr[0], ctr[1], 0), k=(tone + (0.06 if isk else 0), 0))
    spring = cz + R * math.sin(a0)
    if jambs:
        hh = (spring - z0) / jambs
        for s in (-1, 1):
            for j in range(jambs):
                ww = thick * (1.25 if j % 2 == 0 else 0.95)
                dd = depth * rng.uniform(0.85, 1.1)
                m = prism(rect(ww, hh - gap), dd, 0.0 if cheap else bev, soft=0.5, taper=bev if cheap else 0.0)
                batch.add(m, M, o + M @ V(s * (w / 2 + ww / 2), z0 + hh * (j + 0.5), 0), k=(tone, 0))


def flame(model, rig, p, s=1.0, name="flame", ph=0.0):
    """A glowing, flickering torch flame standing on p. Returns its centre."""
    p = V(p)

    def tongue(off, h, r, lean, seg=6, curl=0.0):
        pr = [(0.45, 0.0), (1.0, 0.22), (0.82, 0.48), (0.42, 0.75), (0.0, 1.0)]
        m = revolve([(a * r, b * h) for a, b in pr], seg, hard=80)
        u = m.v[:, 2] / h
        m.uv = np.column_stack([u, np.zeros(len(u))])
        m.v = m.v + np.outer(u ** 2, V(lean)) + np.outer(np.sin(u * 5) * u * curl, V(1, 0.4, 0)) + V(off)
        return m
    k = lambda *a: V(*a) * s
    outer = join([tongue(k(0, 0, 0), 0.24 * s, 0.052 * s, k(0.0, 0, 0), 7, 0.02 * s),
                  tongue(k(0.028, 0.012, 0.0), 0.14 * s, 0.03 * s, k(0.035, 0.01, 0), 5),
                  tongue(k(-0.026, -0.012, 0.0), 0.16 * s, 0.03 * s, k(-0.035, -0.01, 0), 5),
                  tongue(k(0.005, -0.03, 0.0), 0.12 * s, 0.028 * s, k(0, -0.03, 0), 5),
                  tongue(k(-0.005, 0.03, 0.0), 0.13 * s, 0.028 * s, k(0, 0.03, 0), 5)]).xf(None, p)
    pal = ("#e8a020", "#e07a10", "#d04a08", "#b02a06", "#8a1a06")
    mat_ = painted(lambda t: ramp3(pal, t.u * 1.1 + (noise(t.p, 40, 2) - 0.5) * 0.35), glow=1.0, gloss=0)
    core = join([tongue(k(0.012, 0.034, 0.015), 0.12 * s, 0.03 * s, k(0, 0.012, 0), 5),
                 tongue(k(-0.036, 0.0, 0.015), 0.1 * s, 0.026 * s, k(-0.01, 0, 0), 5),
                 tongue(k(0.036, -0.01, 0.015), 0.1 * s, 0.026 * s, k(0.01, 0, 0), 5)]).xf(None, p)
    cm = painted(lambda t: ramp3(("#f0d070", "#f0b840", "#e88a18"), t.u), glow=1.0, gloss=0)
    model.bone(name, "root", p, p + UP * 0.1 * s)
    model.bone(name + "t", name, p + UP * 0.08 * s, p + UP * 0.24 * s)
    w = lambda P: {name: 1 - sstep(0.03 * s, 0.16 * s, P[:, 2] - p[2]), name + "t": sstep(0.03 * s, 0.16 * s, P[:, 2] - p[2])}
    model.add(outer, w, mat_, ao=0, texel=0.8)
    model.add(core, w, cm, ao=0, texel=0.6)

    def move(q, t):
        q.scale(name, 1 + 0.06 * wave(t, ph, 5) + 0.04 * wave(t, ph + 0.3, 8))
        q.rot(name + "t", 9 * wave(t, ph, 4), 10 * wave(t, ph + 0.4, 6))
        q.scale(name + "t", 1 + 0.15 * wave(t, ph + 0.1, 7))
    rig.add(move)
    return p + UP * 0.09 * s


def glow_spots(spots, color="#ff9a40", strength=0.5):
    """Post effect warming surfaces near light sources: [(pos, radius)]."""
    cc = rgb(color)

    def f(t, c):
        k = np.zeros(len(t.x))
        for p, r in spots:
            d = t.p - V(p)
            dist = np.linalg.norm(d, axis=1)
            face = np.clip(0.35 + 0.65 * -(t.n * d).sum(1) / np.maximum(dist, 1e-6), 0, 1)
            k += np.clip(1 - dist / r, 0, 1) ** 2 * face
        k = np.minimum(k, 1.2)[:, None] * strength
        return c * (1 + k * cc * 1.6) + k * cc * 0.12
    return f


def grime(z1=0.4, amt=0.25, color="#4a4034"):
    """Post effect darkening surfaces near the ground."""
    def f(t, c):
        k = (1 - sstep(0, z1, t.z + (noise(t.p, 8, 3) - 0.5) * z1 * 0.6)) * amt
        return over(c, rgb(color) * (0.6 + c), k)
    return f


def shade_under(z, depth=0.25, amt=0.35, inside=None):
    """Post effect: soft shadow cast down from an overhang at height z."""
    def f(t, c):
        k = sstep(z - depth, z, t.z) * (t.z < z + 0.01) * amt
        if inside is not None:
            k = k * inside(t)
        return c * (1 - k[:, None] * np.array([1.0, 1.05, 0.85]))
    return f


def surface(model, mesh, fn, post=(), gloss=0.08, metal=0.0, glow=0.0, texel=1.0, ao=1.0, bone="root"):
    """Add a mesh painted by fn(t), followed by post effects."""
    def f(t):
        c = fn(t)
        for p in post:
            c = p(t, c)
        return c
    return model.add(mesh, bone, painted(f, gloss, metal, glow), texel=texel, ao=ao)


def wall_frame(a):
    """Frame on a round wall at angle a: x along the wall, y outward, z up."""
    d = outward(a)
    return np.stack([np.cross(d, UP), d, UP], 1)


def adiff(a, b):
    return (a - b + 180) % 360 - 180


def slit(batch, dark, o, M, w=0.05, h=0.2, fr=0.035, d=0.025):
    """An arrow slit: a dark recess framed by stones. o at its centre."""
    o = V(o)
    dark.append(flatpoly(arch_pts(w, h, 4), 0.006).xf(M, o - M[:, 1] * h / 2))
    for s in (-1, 1):
        for k in (-1, 1):
            ww = fr * (1.3 if k > 0 else 1.0)
            tile(batch, o + M @ V(s * (w / 2 + ww / 2), k * h * 0.2 - h * 0.08, 0), M, ww, h * 0.38, d, tone=0.05, jit=0.002)
    tile(batch, o + M @ V(0, -h / 2 - fr * 0.4, 0), M, w + fr * 3, fr * 0.9, d * 1.4, tone=0.06, jit=0.002, deep=True, bev=0.008)
    tile(batch, o + M @ V(0, h / 2 + fr * 0.45, 0), M, w + fr * 2.6, fr * 1.1, d * 1.2, tone=0.06, jit=0.002)


def corbel(batch, o, M, w=0.07, h=0.16, d=0.12, tone=-0.04, steps=2):
    """A stepped bracket jutting from a wall; o is its top on the wall."""
    # side profile in (out, up), extruded across
    if steps == 0:
        pr = [(0, 0), (0, -h), (d, -h * 0.4), (d, 0)]
    elif steps == 2:
        pr = [(0, 0), (0, -h), (d * 0.45, -h), (d * 0.55, -h * 0.5), (d * 0.9, -h * 0.45), (d, -h * 0.3), (d, 0)]
    else:
        pr = [(0, 0), (0, -h), (d * 0.35, -h), (d, -h * 0.35), (d, 0)]
    # prism frame: x = out, y = up, z = across
    F = np.stack([M[:, 2], M[:, 1], -M[:, 0]], 1)
    m = prism(pr, w, 0.0, back=True, z0=-w / 2)
    return batch.add(m, F, o, k=(tone, 0))


def parapet_paint(C, c, R, pal=GREY, **kw):
    """Masonry on the walls of a round parapet, plain stone on its flats."""
    def f(t):
        out = masonry(C, round_s(t, c, R), t.z, t.p, pal, **kw)
        flat = np.abs(t.n[:, 2]) > 0.7
        if flat.any():
            a = np.arctan2(t.x - c[0], t.y - c[1])
            n = max(8, round(TAU * R / 0.18))
            u = a / TAU * n
            r = hsh(np.floor(u), 3.3)
            p = tint(pal, r, hsh(np.floor(u), 8.1)) * 1.04 * (1 + 0.08 * grain(t.p, 1.2, 4))[:, None]
            e = (0.5 - np.abs(u - np.floor(u) - 0.5)) * TAU * R / n
            p = over(p, pal["mortar"], 1 - sstep(0.003, 0.008, e))
            p = np.where((t.n[:, 2] < 0)[:, None], p * 0.6, p)
            out = np.where(flat[:, None], p, out)
        return out
    return f


def wedge(w0, w1, d, h, bev, lean=0.0, back=False, bottom=False, soft=0.5):
    """A tapered block for round courses: w0 wide at the back (-y), w1 at
    the front (+y), standing on z = 0, centred in x and y. `lean` pulls the
    top front edge back."""
    o = np.array([(-w0 / 2, -d / 2), (w0 / 2, -d / 2), (w1 / 2, d / 2), (-w1 / 2, d / 2)])
    m = prism(o, h, bev, back=bottom, skip=() if back else (0,), soft=soft)
    if lean:
        k = np.clip(m.v[:, 2] / h, 0, 1) * np.clip(m.v[:, 1] / d + 0.5, 0, 1)
        m.v[:, 1] -= lean * k
    return m


def course(batch, c, R, z, hgt, n, depth=0.14, bev=0.025, gap=0.01, a0=0.0, arc=360.0, jit=0.006, lean=0.0, tone=0.0,
           skip=None, vary=0.3, hv=0.08, fill=1.0, back=False):
    """A course of fitted wedge blocks around a vertical axis, outer radius R.
    fill < 1 leaves gaps, as between merlons."""
    rng = batch.rng
    w = rng.uniform(1 - vary, 1 + vary, n)
    w = w / w.sum() * arc
    a = a0
    for i in range(n):
        am = a + w[i] / 2; a += w[i]
        if skip and skip(am):
            continue
        half = math.radians(w[i] * fill) / 2
        rr = R + rng.uniform(-jit, jit)
        hh = hgt * (1 + rng.uniform(-hv, hv))
        ri = rr - depth
        w1 = 2 * rr * math.sin(half) - gap
        w0 = 2 * ri * math.sin(half) - gap
        ro = rr * math.cos(half); rii = ri * math.cos(half)
        m = wedge(w0, w1, ro - rii, hh, bev, lean, back)
        if jit:
            m = jitter(m, jit * 0.7, rng)
            m.v[:, 2] = np.maximum(m.v[:, 2], 0)
        batch.add(m, wall_frame(am), polar(am, (ro + rii) / 2, z, c), k=(tone + rng.uniform(-0.04, 0.04), 0))


def arch_wall(x0, x1, z0, z1, w, h, rise=None, n=10, y=0.0, cx=0.0, back=False, rows=1):
    """A flat wall in the xz plane at depth y with an arched opening rising
    from z0. Faces +y, or -y with back."""
    R, cz, a0 = arch_geom(w, h, rise)
    cz += z0
    G = Faces()
    N = V(0, -1 if back else 1, 0)

    def q(pts):
        P = [V(px, y, pz) for px, pz in pts]
        # counter-clockwise in (x, z) faces -y
        if not back:
            P = P[::-1]
        G.poly(P, N, [(p[0], p[2]) for p in P])

    def box_(a, b, c, d, k=1, j=1):
        if b - a < 1e-6 or d - c < 1e-6:
            return
        for i in range(k):
            for l in range(j):
                xa, xb = lerp(a, b, i / k), lerp(a, b, (i + 1) / k)
                za, zb = lerp(c, d, l / j), lerp(c, d, (l + 1) / j)
                q([(xa, za), (xb, za), (xb, zb), (xa, zb)])
    L, Rr = cx - w / 2, cx + w / 2
    spring = cz + R * math.sin(a0)
    box_(x0, L, z0, spring, 1, 3 * rows); box_(x0, L, spring, z1, 1, 2 * rows)
    box_(Rr, x1, z0, spring, 1, 3 * rows); box_(Rr, x1, spring, z1, 1, 2 * rows)
    A = [(cx + R * math.cos(a0 + (math.pi - 2 * a0) * i / n), cz + R * math.sin(a0 + (math.pi - 2 * a0) * i / n)) for i in range(n + 1)]
    for (xa, za), (xb, zb) in zip(A, A[1:]):
        for l in range(rows):
            f0, f1 = l / rows, (l + 1) / rows
            q([(xb, lerp(zb, z1, f0)), (xa, lerp(za, z1, f0)), (xa, lerp(za, z1, f1)), (xb, lerp(zb, z1, f1))])
    return G.mesh()


def arch_tunnel(w, h, y0, y1, rise=None, n=10, z0=0.0, cx=0.0):
    """The inward facing reveal of an arched passage from y0 to y1."""
    pts = arch_pts(w, h, n, rise)
    G = Faces()
    acc = 0.0
    for i in range(1, len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        ln = np.linalg.norm(b - a)
        P = [V(cx + a[0], y0, z0 + a[1]), V(cx + b[0], y0, z0 + b[1]), V(cx + b[0], y1, z0 + b[1]), V(cx + a[0], y1, z0 + a[1])]
        e = (b - a) / ln
        N = V(-e[1], 0, e[0])  # inward for a counter-clockwise outline
        fn = np.cross(P[1] - P[0], P[2] - P[0])
        U = [(y0, acc), (y0, acc + ln), (y1, acc + ln), (y1, acc)]
        if fn @ N < 0:
            P, U = P[::-1], U[::-1]
        G.poly(P, N, U)
        acc += ln
    return G.mesh()


def wallbox(x0, x1, y0, y1, z0, z1, faces="fblrt", cell=0.4):
    """Axis aligned block of flat panels: f(+y) b(-y) l(-x) r(+x) t(+z) d(-z)."""
    X, Y, Z = V(x1 - x0, 0, 0), V(0, y1 - y0, 0), V(0, 0, z1 - z0)
    k = lambda v: max(1, int(round(np.linalg.norm(v) / cell)))
    o = V(x0, y0, z0)
    spec = {"f": (V(x1, y1, z0), -X, Z), "b": (o, X, Z), "r": (V(x1, y0, z0), Y, Z), "l": (V(x0, y1, z0), -Y, Z),
            "t": (o + Z, X, Y), "d": (V(x0, y1, z0), X, -Y)}
    return join([panel(spec[f][0], spec[f][1], spec[f][2], k(spec[f][1]), k(spec[f][2])) for f in faces])


def flagstones(t, pal=GREY, f=5.0, k=1.0):
    d1, gap, cid = cells(t.p * [1, 1, 0.2], f, 3)
    c = tint(pal, cid, hsh(cid * 100, 1.0)) * k * (1 + 0.08 * grain(t.p, 1.2, 4))[:, None]
    c = c * (0.85 + 0.15 * sstep(0.02, 0.2, gap))[:, None]
    return over(c, pal["mortar"], 1 - sstep(0.02, 0.07, gap))


# ---------------------------------------------------------------- foliage
def voro(P, f=1.0, seed=0, jit=0.8):
    """Cellular noise returning (offset from the nearest centre, distance,
    gap to the second, cell id), in cell units."""
    from .paint import _h, _jit, _val
    q = np.asarray(P) * f + seed * 7.7
    i = np.floor(q).astype(np.int64)
    d1 = np.full(len(q), 9.0); d2 = d1.copy(); cid = np.zeros(len(q)); off = np.zeros_like(q)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1):
                x, y, z = i[:, 0] + a, i[:, 1] + b, i[:, 2] + c
                h = _h(x, y, z)
                o = q - (np.stack([x, y, z], 1) + 0.5 + (_jit[h] - 0.5) * jit)
                d = np.sqrt((o * o).sum(1))
                near = d < d1
                d2 = np.where(near, d1, np.minimum(d2, d))
                cid = np.where(near, _val[h], cid)
                off[near] = o[near]
                d1 = np.where(near, d, d1)
    return off, d1, d2 - d1, cid


def leaf_field(P, N, f=12.0, seed=0, length=0.95, width=0.5, spread=0.9, lobes=0, flow=None, out=None, order=0.5):
    """Overlapping leaves scattered over a surface, each pointing down the
    slope (or along `flow`). Returns (hit 0/1, along -1..1 from stalk to tip,
    across -1..1, leaf id, centre of the leaf)."""
    from .paint import _h, _jit, _val
    n = len(P)
    if flow is None:
        flow = -UP + N * N[:, 2:3]
        ln = np.linalg.norm(flow, axis=1, keepdims=True)
        alt = (P - (0 if out is None else V(out))) * [1, 1, 0] + [1e-4, 2e-4, 0]
        flow = flow + alt / np.maximum(np.linalg.norm(alt, axis=1, keepdims=True), 1e-9) * np.clip(1 - ln / 0.6, 0, 1)
    T = norm(flow - N * (flow * N).sum(1, keepdims=True))
    B = np.cross(N, T)
    q = np.asarray(P) * f + seed * 7.7
    i = np.floor(q).astype(np.int64)
    best = np.full(n, -9.0); A = np.zeros(n); X = np.zeros(n); I = np.zeros(n); O = np.zeros((n, 3))
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1):
                x, y, z = i[:, 0] + a, i[:, 1] + b, i[:, 2] + c
                h = _h(x, y, z)
                J = _jit[h]
                o = q - (np.stack([x, y, z], 1) + 0.1 + 0.8 * J)
                w = (o * N).sum(1)
                cid = _val[h]
                ang = (J[:, 0] - 0.5) * 2 * spread
                ca, sa = np.cos(ang), np.sin(ang)
                u0, v0 = (o * B).sum(1), (o * T).sum(1)
                v = (u0 * sa + v0 * ca) / length
                u = (u0 * ca - v0 * sa) / width
                if lobes < 0:
                    # a star of pointed lobes, as on a maple
                    th = np.arctan2(u, v + 0.15)
                    rr = np.hypot(u, v + 0.15)
                    star = 0.62 + 0.48 * np.abs(np.cos(th * (-lobes) / 2)) ** 1.5
                    star = star * (1 - 0.35 * sstep(2.2, 3.1, np.abs(th)))
                    prof = star
                    inside = rr < star
                    xs = rr / star * np.sign(u + 1e-9)
                else:
                    prof = np.sqrt(np.maximum(1 - v * v, 0)) * (1 - 0.3 * v)
                    if lobes:
                        prof = prof * (0.7 + 0.3 * np.cos(v * lobes * math.pi))
                    inside = np.abs(u) < prof
                    xs = u / np.maximum(prof, 1e-3)
                pri = v0 * order + cid * 0.6 - np.abs(w) * 0.8
                take = inside & (np.abs(w) < 0.75) & (pri > best)
                best[take] = pri[take]; A[take] = v[take]
                X[take] = xs[take]; I[take] = cid[take]; O[take] = o[take]
    return (best > -9).astype(float), A, X, I, P - O / f


def limbmesh(pts, radii, seg=6, n=None, cap=False, flare=None, twist=0.0, seed=0, rough=0.0):
    """A smooth tapering branch or trunk through points. uv = (around 0..1, along)."""
    pts = np.asarray(pts, float)
    n = n or len(pts) * 2
    C = spline(pts, n)
    R = ramp(radii, n)
    T = norm(np.gradient(C, axis=0))
    X = frame(T[0])[:, 0]
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    rng = np.random.default_rng(seed)
    jit = 1 + rough * rng.uniform(-1, 1, seg)
    rings, nrm = [], []
    for i in range(n):
        X = norm(X - T[i] * (X @ T[i])); Y = np.cross(T[i], X)
        a = np.arange(seg + 1) * TAU / seg + math.radians(twist) * i / (n - 1)
        D = np.outer(np.cos(a), X) + np.outer(np.sin(a), Y)
        rr = R[i] * jit[np.arange(seg + 1) % seg]
        if flare is not None:
            rr = rr * flare(i / (n - 1), np.arange(seg + 1) % seg)
        rings.append(C[i] + D * rr[:, None]); nrm.append(D)
    G = Faces()
    for i in range(n - 1):
        for j in range(seg):
            G.poly([rings[i][j], rings[i][j + 1], rings[i + 1][j + 1], rings[i + 1][j]],
                   [nrm[i][j], nrm[i][j + 1], nrm[i + 1][j + 1], nrm[i + 1][j]],
                   [(j / seg, along[i]), ((j + 1) / seg, along[i]), ((j + 1) / seg, along[i + 1]), (j / seg, along[i + 1])])
    if cap:
        G.poly(rings[-1][:seg], T[-1], (0.5, along[-1]))
    return G.mesh()


def bark(t, u, v, girth=0.6, pal=BARK, tone=0.5, ridges=9, seed=0):
    """Furrowed bark. u around 0..1, v along in model units."""
    a = u * TAU
    # sample on a cylinder so that the pattern closes around the trunk
    P = np.column_stack([np.cos(a) * girth / TAU, np.sin(a) * girth / TAU, v])
    w = fbm(P * [1, 1, 0.3], 9, 2, seed) - 0.5
    fr = ridges / girth
    off, d, gap, cid = voro((P + w[:, None] * 0.05) * [1, 1, 0.16], fr, seed + 1)
    furrow = 1 - sstep(0.03, 0.25, gap)
    fine = noise(P * [1, 1, 0.15], 70, seed + 5) - 0.5
    val = tone + (cid - 0.5) * 0.18 + 0.14 * (0.55 - d) - 0.28 * furrow + fine * 0.22 + w * 0.35 + off[:, 0] * 0.1
    return ramp3(pal, val)


OAKLEAF = ("#0f1a0c", "#1a2c12", "#284016", "#3a561a", "#4c681e", "#647c26", "#829232")
MAPLELEAF = ("#3a1608", "#58220c", "#783210", "#944616", "#aa5a1c", "#bc6e26", "#c88234")
REDLEAF = ("#2c0c0a", "#46120f", "#621a14", "#7c241a", "#943022", "#a83e2c", "#b85038")


def trunk_mesh(pts, radii, roots=5, seed=0, reach=1.3, n=6, twist=18, flare_h=0.35, per=3):
    """A trunk whose foot spreads into buttress roots. uv as limbmesh."""
    rng = np.random.default_rng(seed)
    seg = roots * per
    H = pts[-1][2]
    amp = rng.uniform(0.7, 1.25, roots)
    ph = rng.uniform(0, TAU)
    # sample heights densely near the ground
    zs = (np.array([0, 0.05, 0.13, 0.27, 0.48, 0.72, 1.0]) if n == 7 else np.linspace(0, 1, n) ** 1.5) * H
    D = spline(pts, 40); DR = ramp(radii, 40)
    cen = np.column_stack([np.interp(zs, D[:, 2], D[:, k]) for k in range(3)])
    rad = np.interp(zs, D[:, 2], DR)
    prof = np.array([1.0, 0.2, 0.2]) if per == 3 else np.array([1.0, 0.0]) if per == 2 else np.array([1.0, 0.45, 0.1, 0.45])
    rings = []
    for i, z in enumerate(zs):
        f = max(0.0, 1 - z / flare_h) ** 2.2
        row = []
        for j in range(seg + 1):
            jj = j % seg
            a = ph + TAU * j / seg + math.radians(twist) * z / H
            if per == 3:
                a += (0, -0.3, 0.3)[jj % 3] * TAU / seg * 0.6
            k = 1 + reach * f * prof[jj % per] * amp[jj // per] + 0.12 * f
            row.append(cen[i] + V(math.cos(a), math.sin(a), 0) * rad[i] * k)
        rings.append(row)
    rings = np.array(rings)
    u, w = np.meshgrid(np.linspace(0, 1, seg + 1), zs)
    return grid(rings, False, uv=np.dstack([u, w]))


def limbs_to(clumps, picks, r0=0.07, sag=0.05, start=(0, 0)):
    """Branches from heights on the trunk out to chosen clumps."""
    out = []
    for i, z in picks:
        c = V(clumps[i][0])
        a = V(start[0], start[1], z)
        d = c - a
        out.append(([a - UP * 0.1, a + d * [0.26, 0.26, 0.42], a + d * [0.6, 0.6, 0.7] - UP * sag, c - UP * 0.05],
                    [r0, r0 * 0.72, r0 * 0.5, r0 * 0.25]))
    return out


class Crown:
    """A canopy of leaf masses [(centre, radii, tone, mix)], each made of a
    handful of lobes and sculpted into one surface."""

    def __init__(self, clumps, seed=0, lobes=5, scale=0.54, flat=0.7):
        self.c = np.array([V(k[0]) for k in clumps])
        self.r = np.array([np.broadcast_to(V(k[1]), (3,)).astype(float) for k in clumps])
        self.tone = np.array([k[2] if len(k) > 2 else 0.0 for k in clumps], float)
        self.mix = np.array([k[3] if len(k) > 3 else 0.0 for k in clumps], float)
        self.centre = self.c.mean(0)
        self.radius = (np.abs(self.c - self.centre) + self.r).max(0)
        self.seed, self.flat = seed, flat
        rng = np.random.default_rng(seed + 50)
        self.rng = rng
        lc, lr, li = [], [], []
        for i, (c, r) in enumerate(zip(self.c, self.r)):
            ph = rng.uniform(0, TAU)
            lc.append(c + UP * r[2] * 0.42); lr.append(r * scale * 1.15); li.append(i)
            for j in range(lobes):
                a = ph + TAU * j / lobes + rng.uniform(-0.3, 0.3)
                e = rng.uniform(-0.2, 0.5)
                d = V(math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))
                s = scale * rng.uniform(0.85, 1.15)
                lc.append(c + d * r * (1.04 - s * 0.8)); lr.append(r * s * [1, 1, 1.1]); li.append(i)
        self.lc, self.lr, self.li = np.array(lc), np.array(lr), np.array(li)

    def _lobe(self, c, r):
        fl = np.array([1, 1, 1 / self.flat]); sc = r.min() * 0.9

        def f(P):
            q = (P - c) / r
            q[:, 2] = np.where(q[:, 2] < 0, q[:, 2] * fl[2], q[:, 2])
            return (np.sqrt((q * q).sum(1)) - 1) * sc
        return Shape(f, c - r, c + r)

    def light(self, P, tone=0.0, contrast=1.0):
        q = (P[:, None, :] - self.c[None]) / self.r[None]
        d = np.sqrt((q * q).sum(2))
        w = np.exp(-(d - d.min(1, keepdims=True)) * 8)
        w /= w.sum(1, keepdims=True)
        l = np.einsum("nk,nkj->nj", w, q)
        g = (P - self.centre) / self.radius
        v = 0.43 + tone + w @ self.tone + 0.10 * g[:, 2] + 0.22 * contrast * np.clip(l[:, 2], -1, 1)
        v = v - 0.22 * (1 - sstep(0.5, 1.0, np.linalg.norm(g, axis=1)))
        return v, w, l, g

    def own(self, P):
        best = np.full(len(P), 1e9); o = np.zeros_like(P); idx = np.zeros(len(P), int)
        for j in range(len(self.lc)):
            q = (P - self.lc[j]) / self.lr[j]
            d = (q * q).sum(1)
            s = d < best
            best[s] = d[s]; o[s] = q[s]; idx[s] = j
        return o, idx

    def painter(self, pal, pal2=None, tone=0.0, contrast=1.0, fine=15.0, group=5.5, lobes=0, width=0.5, length=0.85, lobec=0.16,
                blend=0.12, groupc=1.0):
        def frame_(P):
            o0, _ = self.own(P)
            _, _, l0, g0 = self.light(P)
            return norm(norm(l0) + norm(g0) * 0.5 + norm(o0) * 0.4)

        def shade(Q, N, hit, A, X, I):
            v, w, l, g = self.light(Q, tone, contrast)
            o, idx = self.own(Q)
            # shingled clusters of leaves, each lit from above
            h3, A3, X3, cid, _ = leaf_field(Q, N, group, self.seed + 3, 0.95, 0.85, 0.3, 0, out=self.centre, order=1.0)
            lr_ = hsh(idx, 4.4)
            v = v + lobec * np.clip(o[:, 2], -1, 1) + (lr_ - 0.5) * 0.1
            v = v + groupc * (h3 * ((cid - 0.5) * 0.14 - 0.24 * A3 + 0.06 - 0.08 * np.abs(X3)) - (1 - h3) * 0.2)
            v = v + hit * (0.08 + (I - 0.5) * 0.18 + 0.16 * A + 0.04 * (X > 0) - 0.05 * sstep(0.6, 1, np.abs(X))) - (1 - hit) * 0.22
            c = ramp3(pal, v)
            if pal2 is not None:
                kk = w @ self.mix + (lr_ - 0.5) * 0.6 + (cid - 0.5) * 0.45 * h3 + (I - 0.5) * 0.35
                c = over(c, ramp3(pal2, v), sstep(0.5 - blend / 2, 0.5 + blend / 2, kk))
            return c

        def body(t):
            N = frame_(t.p)
            hit, A, X, I, Q = leaf_field(t.p, N, fine, self.seed, length, width, 0.9, lobes, out=self.centre)
            return shade(np.where(hit[:, None] > 0, Q, t.p), N, hit, A, X, I)

        return body

    def build(self, model, pal, pal2=None, tris=1100, k=0.035, rough=0.03, texel=1.0, core=0.74, **paint):
        S = model.sculpt(k=k, tris=tris, texel=texel, name="crown", res=0.022)
        mat_ = painted(self.painter(pal, pal2, **paint), gloss=0.03)
        for c, r in zip(self.c, self.r):
            S.add(self._lobe(c, r * core), "root", mat_, k=k * 1.5)
        for c, r in zip(self.lc, self.lr):
            S.add(self._lobe(c, r), "root", mat_, k=k)
        if rough:
            S.rough(lambda P: (noise(P, 9, self.seed) - 0.5) * rough)
        return S


def broadleaf(model, clumps, trunk, branches, pal, pal2=None, seed=1, barkpal=BARK, barktone=0.5, roots=5, reach=0.75,
              shape=None, **kw):
    """A broadleaf tree from clumps [(centre, radii, tone, mix)], a trunk
    (points, radii) and branches [(points, radii)]."""
    C = Crown(clumps, seed, **(shape or {}))
    low = (C.c[:, 2] - C.r[:, 2] * 0.6).min()
    tm = trunk_mesh(trunk[0], trunk[1], roots, seed, reach, 7, flare_h=trunk[1][0] * 2.4)
    girth = TAU * trunk[1][1]
    dk = lambda t: ((1 - 0.4 * sstep(low - 0.35, low + 0.3, t.z)) * (0.8 + 0.2 * sstep(0, 0.12, t.z)))[:, None]
    surface(model, tm, lambda t: bark(t, t.u, t.v, girth, barkpal, barktone, 14, seed) * dk(t), texel=1.0, ao=0.8)
    if branches:
        bm = join([limbmesh(bp, br, 5, 4, seed=seed + i) for i, (bp, br) in enumerate(branches)])
        surface(model, bm, lambda t: bark(t, t.u, t.v, 0.3, barkpal, barktone, 6, seed + 2) * dk(t), texel=0.8, ao=0.8)
    C.build(model, pal, pal2, **kw)
    return C


# ---------------------------------------------------------------- conifers
PINELEAF = ("#07120a", "#0f2012", "#1a3018", "#28421e", "#3c5824", "#5c742e", "#8e9c40")
FROSTLEAF = ("#0e1a24", "#162a34", "#203c42", "#2c4e50", "#3c6260", "#527a74", "#72968c")
SNOW = ("#5a6c9c", "#7c90c0", "#9eb0d8", "#b8c8e6", "#ccd8ee", "#dce6f6")


def strokes(x, y, f=10.0, seed=0, length=1.1, width=0.38, fan=0.0, spread=0.4, order=0.6, jit=0.8, layer=0, point=0.45):
    """Overlapping pointed brush strokes scattered in a plane, pointing along
    +y and turned toward +x by fan(x, y) radians. `layer` varies the pattern.
    Returns (hit, along -1..1, across -1..1, id, centre x, centre y)."""
    from .paint import _h, _jit, _val
    n = len(x)
    qx, qy = np.asarray(x) * f, np.asarray(y) * f
    ix, iy = np.floor(qx).astype(np.int64), np.floor(qy).astype(np.int64)
    best = np.full(n, -9.0); A = np.zeros(n); X = np.zeros(n); I = np.zeros(n); CX = np.zeros(n); CY = np.zeros(n)
    k0 = np.broadcast_to(np.asarray(layer).astype(np.int64) * 13 + seed * 7 + 3, (n,))
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            i, j = ix + a, iy + b
            h = _h(i, j, k0)
            J = _jit[h]; cid = _val[h]
            cx, cy = i + 0.5 + (J[:, 0] - 0.5) * jit, j + 0.5 + (J[:, 1] - 0.5) * jit
            ox, oy = qx - cx, qy - cy
            wx, wy = cx / f, cy / f
            ang = (fan(wx, wy) if callable(fan) else fan) + (J[:, 2] - 0.5) * 2 * spread
            ca, sa = np.cos(ang), np.sin(ang)
            v = (ox * sa + oy * ca) / length
            u = (ox * ca - oy * sa) / width
            prof = np.sqrt(np.maximum(1 - v * v, 0)) * (1 - point * v)
            pri = -oy * order + cid * 0.7
            take = (np.abs(u) < prof) & (pri > best)
            best[take] = pri[take]; A[take] = v[take]
            X[take] = (u / np.maximum(prof, 1e-3))[take]; I[take] = cid[take]
            CX[take] = wx[take]; CY[take] = wy[take]
    return (best > -9).astype(float), A, X, I, CX, CY


def paw(L, W, T, drop, rng, lift=0.06, lobes=3, curve=1.4, bend=0.0, belly=0.5, spread=1.0, full=0.0):
    """One plump conifer bough in its own frame, from the origin out along
    +y to length L. It has a domed back and ends in `lobes` fingers; `full`
    fills in the notches between them. uv = (across, along) in model units;
    the underside has along + 4."""
    def spine(u):
        return -drop * (max(u, 0) ** curve) + lift * L * max(0.0, (u - 0.7) / 0.3) ** 2

    def at(u, w, h=0.0):
        return V(w * W + bend * L * u * u, u * L, spine(u) + h * T)
    j = lambda s=0.04: rng.uniform(-s, s)
    G = Faces()

    def tri(a, b, c, down=False):
        P = [a, b, c]
        e1, e2 = b - a, c - a
        if ((e1[0] * e2[1] - e1[1] * e2[0]) < 0) != down:
            P = P[::-1]
        off = 4.0 if down else 0.0
        G.poly(P, None, [(p[0], p[1] + off) for p in P])

    r0 = at(0.0, 0, 0.3)
    c1 = at(0.38, 0, 1.0)
    tip = at(1.0, j(0.08), -0.15)
    low = at(0.5, 0, -belly - 0.3)
    c2 = at(0.70 + 0.06 * full, 0, 0.8)
    for s in (1, -1):
        if lobes >= 3:
            sh = at(0.22, s * 0.62, 0.5)
            e0 = at(0.30, s * 0.95 * spread, -0.2)
            f1 = at(0.66 + j(), s * (1.05 + j(0.08)) * spread, -0.25)
            k1 = at(0.52 + 0.04 * full, s * (0.62 + 0.1 * full) * spread, 0.6)
            n1 = at(0.70 + 0.1 * full + j(0.03), s * (0.46 + 0.2 * full), -0.1)
            for t in ((r0, e0, sh), (r0, sh, c1), (sh, e0, k1), (e0, f1, k1), (sh, k1, c1), (c1, k1, c2),
                      (k1, f1, n1), (k1, n1, c2), (c2, n1, tip)):
                tri(*t)
            rim = [r0, e0, f1, n1, tip]
        elif lobes == 2:
            e0 = at(0.34, s * 1.0, -0.2)
            f1 = at(0.74 + j(), s * (0.85 + j(0.08)) * spread, -0.25)
            k1 = at(0.55, s * 0.55, 0.65)
            n1 = at(0.80 + 0.08 * full, s * (0.36 + 0.2 * full), -0.1)
            for t in ((r0, e0, c1), (c1, e0, k1), (e0, f1, k1), (c1, k1, c2), (k1, f1, n1), (k1, n1, c2), (c2, n1, tip)):
                tri(*t)
            rim = [r0, e0, f1, n1, tip]
        else:
            e0 = at(0.45 + j(), s * 1.0, -0.15)
            for t in ((r0, e0, c1), (c1, e0, tip)):
                tri(*t)
            rim = [r0, e0, tip]
        for a, b in zip(rim, rim[1:]):
            tri(a, b, low, True)
    m = G.mesh()
    un = m.uv[:, 1] > 2.5
    top = vnormals(m.v, m.f[~un[m.f[:, 0]]])
    bot = vnormals(m.v, m.f[un[m.f[:, 0]]])
    m.n = np.where(un[:, None], bot, top)
    return m


def conifer(model, H=2.2, R=0.64, z0=0.3, tiers=9, pal=PINELEAF, seed=1, snow=0.0, barkpal=BARK, per=(8, 5),
            tone=0.0, shape=0.8, ao=0.5, droop=0.5, wide=1.15, thick=0.55, lift=0.08, trunk=0.1, core=0.62, inner=0.3,
            soft=0.4, jit=1.0, curve=1.4, belly=0.5, spread=1.0, wmax=0.55, detail=(0.36, 0.2), full=0.0, snowpal=SNOW, contrast=1.0, overlap=1.0):
    """A pine of tiers of drooping boughs around a dark core. snow > 0 lays
    snow over the backs of the boughs; more covers more."""
    rng = np.random.default_rng(seed)
    tm = trunk_mesh([(0, 0, 0), (0, 0, z0 + 0.1), (0, 0, z0 + 0.5)], [trunk, trunk * 0.78, trunk * 0.55], 5, seed, 0.8, 4, flare_h=0.16, per=2)
    surface(model, tm, lambda t: bark(t, t.u, t.v, 0.6, barkpal, 0.45, 10, seed) * (1 - 0.5 * sstep(z0 * 0.2, z0 + 0.2, t.z))[:, None], texel=0.8)
    span = H - z0

    def rad(z):
        u = np.clip((np.asarray(z) - z0) / span, 0, 1)
        return R * (1 - u) ** shape

    def paint(t, L):
        bw, ln, th = L.h[:, 0], L.h[:, 1], L.h[:, 2]
        under = L.b > 2.5
        across, along = L.a, np.where(under, L.b - 4, L.b)
        uu = np.clip(along / ln, 0, 1)
        # height on the dome of the bough: 1 on its back, below 0 at the rim
        sp = -L.k[:, 1] * uu ** curve + L.k[:, 2] * ln * np.maximum(0, (uu - 0.7) / 0.3) ** 2
        dome = np.where(L.k[:, 3] > 0, 0.8, (L.q[:, 2] - sp) / th)
        lay = L.i
        fan = lambda a, b: np.clip(a / bw, -1, 1) * 0.7
        h1, A1, X1, I1, cx1, cy1 = strokes(across, along, 10.0, seed, 1.3, 0.6, fan, 0.3, 0.8, layer=lay)
        h2, A2, X2, I2, cx2, cy2 = strokes(across, along, 20.0, seed + 1, 1.35, 0.4, fan, 0.4, 0.8, layer=lay)
        cy = np.where(h2 > 0, cy2, along)
        u = np.clip(lerp(along, cy, 0.7) / ln, 0, 1)
        v = 0.12 + tone + 0.50 * sstep(0.1, 0.9, u) + L.k[:, 0] + (L.r - 0.5) * 0.14
        v = v + 0.18 * (np.clip(dome, -0.2, 1) - 0.4)
        v = 0.40 + (v - 0.40) * contrast
        kc = 0.5 + 0.5 * contrast
        v = v + kc * (h1 * ((I1 - 0.5) * 0.16 + 0.12 * A1 - 0.06 * np.abs(X1)) - (1 - h1) * 0.12)
        v = v + kc * (h2 * (0.05 + (I2 - 0.5) * 0.16 + 0.14 * A2) - (1 - h2) * 0.14)
        v = np.where(under, 0.10 + 0.22 * u + h2 * (0.08 * A2 + (I2 - 0.5) * 0.1) + h1 * 0.06 * A1, v)
        c = ramp3(pal, v)
        if snow > 0:
            h3, A3, X3, I3, cx3, cy3 = strokes(across, along, 12.0, seed + 4, 1.3, 0.8, fan, 0.35, 0.8, layer=lay, point=0.25)
            lump = n2(across * 10 + L.r * 40, along * 8, 1, seed + 5) - 0.5
            cover = (dome - 0.5 + snow * 0.6) * 1.6 + lump * 0.6 + (L.r - 0.5) * 0.25 - 0.4 * sstep(0.82, 1.0, uu)
            cover = cover + h3 * (0.35 - 0.45 * np.abs(X3) + 0.15 * A3) - (1 - h3) * 0.25 + h2 * 0.06 * A2
            w = sstep(0.0, 0.08, cover) * (~under)
            sv = 0.50 + 0.32 * np.clip(dome, 0, 1) + lump * 0.4 + h3 * (0.10 * A3 - 0.16 * np.abs(X3) + (I3 - 0.5) * 0.12)
            sv = sv - 0.4 * (1 - sstep(0.05, 0.5, uu)) - 0.18 * (1 - sstep(0.02, 0.4, cover)) + (L.r - 0.5) * 0.08
            c = c * (1 - 0.3 * sstep(-0.2, 0.02, cover) * (~under))[:, None]
            c = over(c, ramp3(snowpal, sv), w)
        return c

    B = Batch(paint, gloss=0.03, ao=ao, seed=seed)
    top = H - 0.2
    gap = (top - z0) / (tiers - 1)
    ph = rng.uniform(0, TAU)
    prof = [(0.0, z0 + 0.18)]
    for i in range(tiers):
        f = i / (tiers - 1)
        zt = z0 + (top - z0) * f ** 0.92
        r = float(rad(zt))
        n = int(round(lerp(per[0], per[1], f)))
        ph += math.pi / n + rng.uniform(-0.35, 0.35)
        r_in = r * inner * (1 - f)
        dd = min(max((r - r_in) * droop * (1 + 0.6 * f), gap * overlap), H - 0.05 - zt)
        if i % 2 == 0 and f < 0.9:
            prof += [(r * core, zt + dd * 0.35), (r * core * 0.62, zt + dd * 0.35 + gap * 1.9)]
        for j in range(n):
            a = ph + TAU * (j + rng.uniform(-0.2, 0.2) * jit) / n
            rr = r * rng.uniform(1 - 0.1 * jit, 1 + 0.08 * jit)
            l = rr - r_in
            d = min(dd * rng.uniform(0.88, 1.12), H - 0.04 - zt)
            w = max(min(math.pi * rr / n * wide, l * wmax), 0.06) * rng.uniform(0.92, 1.1)
            th = w * thick
            lf = lift * rng.uniform(0.6, 1.4)
            out = V(math.cos(a), math.sin(a), 0)
            o = out * r_in + V(0, 0, zt + d + rng.uniform(-0.04, 0.04) * jit * (1 - f * 0.7))
            m = paw(l, w, th, d, rng, lf, 3 if l > detail[0] else 2 if l > detail[1] else 1,
                    curve, rng.uniform(-0.07, 0.07) * jit, belly, spread, full)
            M = np.stack([np.cross(out, UP), out, UP], 1) @ axis_angle((0, 1, 0), rng.uniform(-10, 10) * jit)
            mw = m.xf(M, o)
            un = mw.uv[:, 1] > 2.5
            g = norm(norm(mw.v * [1, 1, 0] + [1e-6, 0, 0]) * 0.85 + UP * 0.7)
            mw.n = np.where(un[:, None], mw.n, norm(lerp(mw.n, g, soft)))
            B.add(mw, M, o, h=(w, l, th), k=(0.0, d, lf, 0), world=True)
    # the leader
    tipm = revolve([(0.0, -0.4), (0.08, -0.28), (0.045, -0.13), (0.0, 0.0)], 6, hard=80)
    tipm.uv = np.column_stack([(tipm.v[:, 0] + tipm.v[:, 1]) * 0.6, 0.45 + tipm.v[:, 2]])
    B.add(tipm.xf(None, (0, 0, H)), None, (0, 0, H), h=(0.08, 0.6, 0.1), k=(-0.05, 0, 0, 1), world=True)
    B.emit(model)

    # dark heart, stepped so that glimpses of it read as more boughs
    prof = [p for p in prof if p[1] < H - 0.35] + [(0.0, H - 0.25)]
    cm = revolve(prof, 8, hard=30)

    def heart(t):
        N = norm(t.p * [1, 1, 0] + [1e-4, 0, 0.2])
        hit, A, X, I, Q = leaf_field(t.p, N, 14, seed, 1.1, 0.4, 0.5)
        return ramp3(pal, 0.12 + 0.1 * t.n[:, 2] + hit * (0.08 + 0.08 * A + (I - 0.5) * 0.1))
    surface(model, cm, heart, texel=0.4, ao=0.5, gloss=0.03)
    return B


# ---------------------------------------------------------------- boulders
ROCK = ("#2c2824", "#48423a", "#655d50", "#807664", "#9a8e78", "#b2a68e")
LICHEN = ("#222c0e", "#344212", "#485818", "#5e6c1e", "#7a822a")


def stone_planes(seed, cuts=12, depth=0.22):
    rng = np.random.default_rng(seed)
    ga = math.pi * (3 - math.sqrt(5))
    N, D = [], []
    for i in range(cuts):
        z = 1 - (i + 0.5) / cuts * 1.5
        r = math.sqrt(max(1 - z * z, 0)); a = ga * i + rng.uniform(-0.5, 0.5)
        N.append(norm(V(r * math.cos(a), r * math.sin(a), z) + rng.uniform(-0.25, 0.25, 3)))
        D.append(1 - depth * rng.uniform(0.4, 1.2))
    return np.array(N), np.array(D)


class Boulder:
    """A weathered boulder as a distance field: an ellipsoid worn by planes
    with softened edges, scored by a few fissures."""

    def __init__(self, c, r, seed=0, yaw=0.0, tilt=(0, 0), cuts=12, depth=0.26, soft=0.02, cracks=3, groove=0.01, boxy=1.15):
        self.c, self.r, self.seed = V(c), V(r), seed
        self.M = rotm(tilt[0], tilt[1], yaw)
        self.N, self.D = stone_planes(seed, cuts, depth)
        self.soft, self.groove, self.boxy = soft, groove, boxy
        self.s = self.r.min()
        rng = np.random.default_rng(seed + 100)
        self.cracks = []
        for i in range(cracks):
            a = rng.uniform(0, TAU)
            n = norm(V(math.cos(a), math.sin(a), rng.uniform(-0.5, 0.5)))
            # a fissure runs over one side only
            side = norm(np.cross(n, UP) * rng.choice([-1, 1]) + UP * rng.uniform(-0.3, 0.5))
            self.cracks.append((n, rng.uniform(-0.45, 0.45), side))
        e = np.abs(self.M) @ (self.r * 1.2)
        self.shape = Shape(self.field, self.c - e, self.c + e)

    def local(self, P):
        return ((P - self.c) @ self.M) / self.r

    def fissure(self, q):
        """Distance in model units to the nearest fissure."""
        d = np.full(len(q), 9.0)
        if not self.cracks:
            return d
        w = (noise(q * 2.5 + self.seed, 1.0, 4) - 0.5) * 0.35 + (noise(q * 8 + self.seed, 1.0, 5) - 0.5) * 0.12
        for n, o, side in self.cracks:
            e = np.abs(q @ n - o + w) * self.s
            e = e + np.maximum(0.35 - q @ side, 0) * 0.08
            d = np.minimum(d, e)
        return d

    def field(self, P):
        q = self.local(P)
        d = (np.sqrt((q * q).sum(1)) - self.boxy) * self.s
        k = self.soft
        for n, o in zip(self.N, self.D):
            d = smax(d, (q @ n - o) * self.s, k)
        if self.groove and self.cracks:
            d = d + self.groove * (1 - sstep(0.0, 0.016, self.fissure(q)))
        return d


def rock_painter(stones, pal=ROCK, moss=0.5, mosspal=LICHEN, seed=0, tone=0.0, f=1.0):
    """Painter for a cluster of Boulders: mottled, fissured stone with moss
    on the upper faces."""
    def paint(t):
        D = np.stack([b.field(t.p) for b in stones], 1)
        i = D.argmin(1)
        q = np.zeros_like(t.p); fis = np.full(len(t.p), 9.0); rr = np.zeros(len(t.p))
        for j, b in enumerate(stones):
            s = i == j
            if s.any():
                q[s] = b.local(t.p[s]); fis[s] = b.fissure(q[s]); rr[s] = hsh(j, seed + 0.5)
        P = t.p * f
        big = fbm(P, 5, 3, seed) - 0.5
        mid = fbm(P * [1, 1, 0.6], 16, 3, seed + 3) - 0.5
        fine = noise(P, 70, seed + 8) - 0.5
        # strata and facets
        off, d1, gap, cid = voro((P + mid[:, None] * 0.04) * [1, 1, 0.55], 9, seed + 2)
        v = 0.50 + tone + (rr - 0.5) * 0.12 + big * 0.5 + mid * 0.5 + fine * 0.14
        v = v + (cid - 0.5) * 0.12 + off[:, 2] * 0.14 + 0.12 * np.clip(q[:, 2], -1, 1) + 0.08 * t.n[:, 2]
        v = v - 0.14 * (1 - sstep(0.0, 0.06, gap)) * sstep(0.0, 0.12, mid)
        v = v - 0.32 * (1 - sstep(0.001, 0.008, fis)) + 0.10 * sstep(0.008, 0.013, fis) * (1 - sstep(0.013, 0.028, fis))
        v = v - 0.15 * (1 - sstep(0.0, 0.12, t.z))
        c = ramp3(pal, v)
        c = c * (1 + (rr[:, None] - 0.5) * np.array([0.08, 0.0, -0.08]))
        if moss > 0:
            nz = fbm(P, 7, 3, seed + 21) - 0.5
            streak = fbm(P * [1, 1, 0.35], 14, 2, seed + 22) - 0.5
            o2, d2, g2, c2 = voro(P, 60, seed + 4)
            k = t.n[:, 2] * 0.6 + 0.25 * np.clip(q[:, 2], -1, 1) + nz * 1.5 + streak * 0.9 + (moss - 0.5) * 1.2 + (c2 - 0.5) * 0.12
            w = sstep(0.50, 0.56, k)
            mv = 0.36 + 0.3 * t.n[:, 2] + (c2 - 0.5) * 0.3 + o2[:, 2] * 0.4 + (0.5 - d2) * 0.3 + nz * 0.9 + mid * 0.6 - 0.2 * (1 - sstep(0.52, 0.75, k))
            c = c * (1 - 0.3 * sstep(0.40, 0.52, k))[:, None]
            c = over(c, ramp3(mosspal, mv), w)
        return c
    return paint


# ---------------------------------------------------------------- palisade
HEWN = ("#5e3c22", "#805634", "#a07246", "#b88a5a", "#cca274")
ROPE = ("#3e3020", "#5e4c32", "#80694a", "#9c8460", "#b49c76")
LOGBARK = ("#26180e", "#422c1c", "#5e422a", "#7a5a3a", "#96744e")


def stake(r, h, tip, rng, seg=10, rows=2, jag=0.25):
    """A sharpened log standing on the origin, h tall with a hewn point of
    length `tip` cut in seg / 2 facets. Returns (shaft, point). Shaft uv =
    (around 0..1, along); point uv = (facet * 4 + across -1..1, up 0..1)."""
    ph = rng.uniform(0, TAU)
    A = ph + np.arange(seg + 1) * TAU / seg
    D = np.stack([np.cos(A), np.sin(A), np.zeros(seg + 1)], 1)
    jit = rng.uniform(0.95, 1.05, seg); jit = np.append(jit, jit[0])
    zs = h - tip
    nf = seg // 2
    # the middle of each facet reaches further down the log than its edges
    low = rng.uniform(0.6, 1.3, nf) * jag * tip
    high = rng.uniform(-0.1, 0.15, nf) * tip
    ztop = np.array([zs + (high[j // 2 % nf] if j % 2 == 0 else -low[j // 2]) for j in range(seg + 1)])
    apex = V(rng.uniform(-0.12, 0.12) * r, rng.uniform(-0.12, 0.12) * r, h)
    rings = []
    for i in range(rows + 1):
        u = i / rows
        k = 1.05 - 0.06 * u
        z = ztop if i == rows else np.full(seg + 1, (zs - jag * tip) * u * 0.95)
        rings.append(D * (r * k * jit)[:, None] + np.outer(z, UP))
    G = Faces()
    for i in range(rows):
        for j in range(seg):
            P = [rings[i][j], rings[i][j + 1], rings[i + 1][j + 1], rings[i + 1][j]]
            G.poly(P, [D[j], D[j + 1], D[j + 1], D[j]], [(j / seg, P[0][2]), ((j + 1) / seg, P[1][2]), ((j + 1) / seg, P[2][2]), (j / seg, P[3][2])])
    T = Faces()
    top = rings[-1]
    for f in range(nf):
        a, b, c = top[2 * f], top[2 * f + 1], top[2 * f + 2]
        o = float(f) * 4
        fn = norm(np.cross(c - a, apex - a))
        T.poly([apex, a, b], fn, [(o, 1), (o - 1, 0.2), (o, 0)])
        T.poly([b, c, apex], fn, [(o, 0), (o + 1, 0.2), (o, 1)])
    return G.mesh(), T.mesh()


def logbark(u, v, r, girth=0.44, pal=LOGBARK, tone=0.5, ridges=9):
    """Plated bark of a felled log. u around 0..1, v along, r per log."""
    a = u * TAU
    P = np.column_stack([np.cos(a) * girth / TAU + r * 13, np.sin(a) * girth / TAU, v + r * 5])
    w = fbm(P * [1, 1, 0.3], 12, 2, 3) - 0.5
    off, d, gap, cid = voro((P + w[:, None] * 0.025) * [1, 1, 0.14], ridges / girth, 4)
    furrow = 1 - sstep(0.03, 0.28, gap)
    fine = noise(P * [1, 1, 0.1], 140, 5) - 0.5
    val = tone + (cid - 0.5) * 0.2 + 0.2 * (0.5 - d) - 0.3 * furrow + fine * 0.25 + w * 0.4
    return ramp3(pal, val)


def log_painter(pal=LOGBARK, tone=0.5, ridges=9):
    """Bark for round logs in a Batch (uv as stake shafts)."""
    def paint(t, L):
        c = logbark(L.a, L.b, L.r, 0.44, pal, tone, ridges)
        c = c * (1 + (L.r[:, None] - 0.5) * 0.25 + L.k[:, 0:1])
        return c * (0.7 + 0.3 * sstep(0.0, 0.25, t.z))[:, None]
    return paint


def hewn_painter(pal=HEWN, tone=0.55):
    """Fresh cut wood on the points of stakes."""
    def paint(t, L):
        f = np.floor((L.a + 2) / 4)
        x = L.a - f * 4
        r = hsh(f, L.r * 91)
        g = woodgrain(x * 0.04, L.b * 0.25, r, 1.5)
        # growth rings cut on the slant
        ring_ = np.sin((L.b * 9 + np.abs(x) * 1.5 + g * 0.6 + r * 3) * TAU) * 0.5
        v = tone + (r - 0.5) * 0.22 + (L.r - 0.5) * 0.15 + g * 0.12 + ring_ * 0.06 + 0.18 * L.b - 0.2 * (1 - sstep(0, 0.3, L.b))
        v = v + 0.14 * sstep(0.75, 1.0, np.abs(x) / np.maximum(1 - L.b, 0.05))
        return ramp3(pal, v)
    return paint


def rope_painter(pal=ROPE, pitch=0.035):
    """Twisted rope for swept meshes."""
    def paint(t, L):
        s = (L.b / pitch + L.a / pitch * 0.8) % 1.0
        v = 0.2 + 0.6 * np.sin(s * math.pi) ** 0.7 + 0.15 * t.n[:, 2] + (noise(t.p, 80, 2) - 0.5) * 0.2
        return ramp3(pal, v)
    return paint


def band(path, w, d, closed=True):
    """A rounded strip of half width w and depth d following a path of
    (point, outward normal) pairs; its back is left open. uv = (across, along)."""
    P = np.array([p for p, _ in path]); N = norm(np.array([n for _, n in path]))
    n = len(P)
    nxt = np.roll(P, -1, 0) if closed else np.vstack([P[1:], P[-1:]])
    prv = np.roll(P, 1, 0) if closed else np.vstack([P[:1], P[:-1]])
    T = norm(nxt - prv)
    S = norm(np.cross(N, T))
    sec = [(-1.0, -0.3), (-0.55, 1.0), (0.55, 1.0), (1.0, -0.3)]
    R = [[P[i] + S[i] * a * w + N[i] * b * d for a, b in sec] for i in range(n)]
    NN = [[norm(S[i] * a * 1.3 + N[i] * (0.5 + max(b, 0))) for a, b in sec] for i in range(n)]
    G = Faces()
    acc = 0.0
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        l = np.linalg.norm(P[j] - P[i])
        for k in range(3):
            Q = [R[i][k], R[j][k], R[j][k + 1], R[i][k + 1]]
            Qn = [NN[i][k], NN[j][k], NN[j][k + 1], NN[i][k + 1]]
            U = [(sec[k][0] * w, acc), (sec[k][0] * w, acc + l), (sec[k + 1][0] * w, acc + l), (sec[k + 1][0] * w, acc)]
            # T x S = N, so this order faces outward
            G.poly(Q, Qn, U)
        acc += l
    return G.mesh()


def lashing(posts, z, w=0.022, d=0.018, amp=0.0, dip=0.75):
    """A rope wound around a row of posts [(centre, radius)] laid along x.
    `dip` is how far out the rope runs where it crosses between posts."""
    n = len(posts)
    path = []

    def on(i, a, dz=0.0):
        c, R = posts[i]
        t = math.radians(a)
        o = V(math.cos(t), math.sin(t), 0)
        path.append((V(c[0], c[1], z + dz) + o * R, o))

    def between_(i, s):
        (c0, r0), (c1, r1) = posts[i], posts[i + 1]
        c = (c0 + c1) / 2
        path.append((V(c[0], c[1] + s * (r0 + r1) / 2 * dip, z - amp), V(0, s, 0)))
    for a in (250, 215, 180, 145, 110, 70):
        on(0, a)
    for i in range(1, n - 1):
        between_(i - 1, 1)
        on(i, 122, amp * 0.5); on(i, 90, amp); on(i, 58, amp * 0.5)
    between_(n - 2, 1)
    for a in (110, 70, 35, 0, -35, -70, -110):
        on(n - 1, a)
    for i in range(n - 2, 0, -1):
        between_(i, -1)
        on(i, -58, amp * 0.5); on(i, -90, amp); on(i, -122, amp * 0.5)
    between_(0, -1)
    return band(path, w, d)


# ---------------------------------------------------------------- crystals
ICE = ("#12348c", "#1a54bc", "#2478d8", "#3a9aea", "#62bcf4", "#96d8fa", "#d0f0ff")


def shard(r, h, rng, seg=6, tip=0.36, taper=0.9, skew=0.3, both=False, swell=0.0):
    """A faceted crystal along +z from the origin, r thick and h long, ending
    in a point. `swell` narrows the foot so the body is widest partway up.
    With both=True it is pointed at both ends and centred.
    uv = (facet * 4 + across -1..1, along 0..1); tip facets have along + 2."""
    ph = rng.uniform(0, TAU)
    A = ph + (np.arange(seg) + rng.uniform(-0.18, 0.18, seg)) * TAU / seg
    K = rng.uniform(0.85, 1.12, seg)
    D = np.stack([np.cos(A) * K, np.sin(A) * K, np.zeros(seg)], 1)
    z0 = -h / 2 if both else 0.0
    body0 = z0 + (h * tip if both else 0.0)
    body1 = z0 + h * (1 - tip)
    apex = V(rng.uniform(-1, 1) * skew * r, rng.uniform(-1, 1) * skew * r, z0 + h)
    lo = D * r * (taper if both else 1.0 - swell) + V(0, 0, body0)
    hi = D * r * taper + V(0, 0, body1)
    hi[:, 2] += rng.uniform(-0.04, 0.04, seg) * h
    rings = [(lo, 0.0), (hi, 1.0)]
    if swell and not both:
        rings.insert(1, (D * r + V(0, 0, lerp(body0, body1, 0.45)), 0.45))
    G = Faces()
    for j in range(seg):
        k = (j + 1) % seg
        o = 4.0 * j
        G.poly([apex, hi[j], hi[k]], None, [(o, 3), (o - 1, 2), (o + 1, 2)])
        for (a, ua), (b, ub) in zip(rings, rings[1:]):
            G.poly([a[j], a[k], b[k], b[j]], None, [(o - 1, ua), (o + 1, ua), (o + 1, ub), (o - 1, ub)])
        if both:
            G.poly([lo[k], lo[j], V(0, 0, z0)], None, [(o + 1, 2), (o - 1, 2), (o, 3)])
    return G.mesh()


def ice_painter(pal=ICE, tone=0.47):
    """Painter for shards in a Batch: L.h = (radius, radius, length)."""
    def paint(t, L):
        f = np.floor((L.a + 2) / 4)
        x = L.a - f * 4
        istip = L.b > 1.5
        u = np.where(istip, L.b - 2, L.b)
        r = hsh(f + istip * 17, L.r * 77)
        r2 = hsh(f + istip * 17, L.r * 31 + 5)
        ln, rad = L.h[:, 2], L.h[:, 0]
        along = np.where(istip, 0.65 + 0.35 * u, u * 0.65)
        # distance to the facet's edges in model units
        half = rad * 0.5
        ex = np.where(istip, (1 - np.abs(x)) * half * (1 - u), (1 - np.abs(x)) * half)
        ey = np.where(istip, u * ln * 0.35, (1 - u) * ln * 0.65)
        # inner planes seen through the ice
        P = np.column_stack([x * 0.5 + f * 3.1 + L.r * 20, along * ln / np.maximum(rad, 0.02) * 0.5, np.full(len(x), 0.3)])
        off, d, gap, cid = voro(P * [1.2, 0.55, 1], 1.0, 5, 1.0)
        cloud = fbm(t.p, 12, 2, 3) - 0.5
        v = tone + (r - 0.5) * 0.5 + 0.34 * (along - 0.5) + 0.08 * istip + L.k[:, 0]
        v = v + (cid - 0.5) * 0.26 + off[:, 1] * 0.25 + cloud * 0.3 + 0.12 * x * np.sign(r2 - 0.5)
        v = v + 0.14 * (1 - sstep(0.0, 0.07, gap))
        # a glint streak on some facets
        gl = (1 - sstep(0.05, 0.14, np.abs(x - (r2 - 0.5) * 0.8))) * sstep(0.3, 0.5, u) * (1 - sstep(0.75, 0.95, u)) * (r > 0.45)
        v = v + 0.3 * gl
        w = np.clip(rad * 0.08, 0.003, 0.008)
        v = v + 0.14 * (1 - sstep(w, w * 5, ex)) + 0.4 * (1 - sstep(w * 0.4, w * 1.3, ex))
        v = v + 0.3 * (1 - sstep(w * 0.4, w * 1.3, ey))
        return ramp3(pal, v)
    return paint
