"""Shared building blocks for the brutes: orc, goblin, shield-bearer and troll.

Holds planar sculpt shapes, tools that fit gear to a sculpted surface,
economical hard-surface meshes, hands, ears, cloth, and a keyed rig that
drives the body through inverse kinematics.
"""
import math
import numpy as np
from .geo import *
from .paint import Mat, rgb, mix, noise, fbm, cells, Texel
from .model import ease, seg, lin, snap, fall, bump, wave, keys, other, Sculpt, flip


# ================================================================ math
def M3(r):
    return rotm(*r) if np.shape(r) == (3,) else np.asarray(r, float)


def basis(z, y):
    """Frame with +z along z and +y as near to y as it can be."""
    z = norm(z)
    y = V(y) - z * np.dot(y, z)
    if np.linalg.norm(y) < 1e-5:
        y = np.cross(z, [1, 0, 0] if abs(z[0]) < 0.9 else [0, 1, 0])
    y = norm(y)
    return np.stack([np.cross(y, z), y, z], 1)


def quat(M):
    t = np.trace(M)
    if t > 0:
        s = math.sqrt(t + 1) * 2
        return np.array([0.25 * s, (M[2, 1] - M[1, 2]) / s, (M[0, 2] - M[2, 0]) / s, (M[1, 0] - M[0, 1]) / s])
    i = int(np.argmax(np.diag(M)))
    j, k = (i + 1) % 3, (i + 2) % 3
    s = math.sqrt(max(1 + M[i, i] - M[j, j] - M[k, k], 1e-12)) * 2
    q = np.zeros(4)
    q[0] = (M[k, j] - M[j, k]) / s
    q[i + 1] = 0.25 * s
    q[j + 1] = (M[j, i] + M[i, j]) / s
    q[k + 1] = (M[k, i] + M[i, k]) / s
    return q / np.linalg.norm(q)


def unquat(q):
    w, x, y, z = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def slerp(A, B, t):
    if t <= 0:
        return A
    if t >= 1:
        return B
    a, b = quat(A), quat(B)
    d = float(a @ b)
    if d < 0:
        b, d = -b, -d
    if d > 0.9995:
        return unquat(a + (b - a) * t)
    th = math.acos(d)
    return unquat((math.sin((1 - t) * th) * a + math.sin(t * th) * b) / math.sin(th))


def angle_of(M):
    """Axis and degrees of a rotation."""
    c = np.clip((np.trace(M) - 1) / 2, -1, 1)
    a = math.acos(c)
    if a < 1e-6:
        return V(0, 0, 1), 0.0
    q = quat(M)
    if q[0] < 0:
        q = -q
    return norm(q[1:]), math.degrees(a)


def twist_of(M, axis):
    """Degrees of M's rotation about axis."""
    q = quat(M)
    if q[0] < 0:
        q = -q
    return math.degrees(2 * math.atan2(float(q[1:] @ norm(axis)), q[0]))


def sgn(s):
    return 1.0 if s == "R" else -1.0


def X(p, s):
    return V(p) * [sgn(s) if isinstance(s, str) else s, 1, 1]


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def loopc(t, *ks):
    """Smooth periodic passage through keys in 0..1."""
    ts = np.array([k[0] for k in ks], float)
    vs = [np.asarray(k[1], float) for k in ks]
    n = len(ts)
    t = (t - ts[0]) % 1.0 + ts[0]
    T = lambda j: ts[j % n] + (j // n)
    i = max(j for j in range(n) if ts[j] <= t)
    t0, t1 = T(i), T(i + 1)
    u = (t - t0) / (t1 - t0)
    tan = lambda j: (vs[(j + 1) % n] - vs[(j - 1) % n]) / (T(j + 1) - T(j - 1))
    m0, m1 = tan(i) * (t1 - t0), tan(i + 1) * (t1 - t0)
    a, b = vs[i], vs[(i + 1) % n]
    r = (2 * u ** 3 - 3 * u ** 2 + 1) * a + (u ** 3 - 2 * u ** 2 + u) * m0 + (-2 * u ** 3 + 3 * u ** 2) * b + (u ** 3 - u ** 2) * m1
    return r if r.ndim else float(r)


# ================================================================ sculpt shapes
def _rot(rot):
    return None if rot is None else M3(rot)


def chunk(c, r, e=3.0, rot=None, taper=(1, 1), ez=None):
    """A rounded block between an ellipsoid (e=2) and a box (e=6).
    taper scales x and y toward the top."""
    c, r = V(c), np.broadcast_to(V(r), (3,)).copy()
    R = _rot(rot)
    ez = ez or e
    tx, ty = (taper, taper) if np.ndim(taper) == 0 else taper

    def f(P):
        q = P - c
        if R is not None:
            q = q @ R
        h = np.clip(q[:, 2] / r[2], -1, 1) * 0.5 + 0.5
        sx, sy = 1 + (tx - 1) * h, 1 + (ty - 1) * h
        a = np.abs(q) / np.stack([r[0] * sx, r[1] * sy, np.full(len(q), r[2])], 1)
        k = (a[:, 0] ** e + a[:, 1] ** e) ** (1 / e)
        k = (k ** ez + a[:, 2] ** ez) ** (1 / ez)
        return (k - 1) * r.min() * 0.95
    ext = (np.abs(R) @ r if R is not None else r) * max(1, tx, ty)
    return Shape(f, c - ext, c + ext)


def stack(rows, e=2.6, cap=0.03):
    """A body mass through horizontal slices (z, y, rx, ry[, x])."""
    A = np.array([list(r) + [0.0] * (5 - len(r)) for r in rows], float)
    z0, z1 = A[0, 0], A[-1, 0]
    # smooth the profile
    zz = np.linspace(z0, z1, 48)
    prof = spline(A[:, [0, 1, 2, 3, 4]], 64)
    order = np.argsort(prof[:, 0])
    prof = prof[order]
    cols = [np.interp(zz, prof[:, 0], prof[:, i]) for i in range(1, 5)]

    def f(P):
        z = P[:, 2]
        cy, rx, ry, cx = (np.interp(z, zz, c) for c in cols)
        a, b = np.abs(P[:, 0] - cx) / rx, np.abs(P[:, 1] - cy) / ry
        k = (a ** e + b ** e) ** (1 / e)
        d = (k - 1) * np.minimum(rx, ry)
        dz = np.maximum(z0 - z, z - z1)
        return smax(d, dz, cap)
    lo = V((A[:, 4] - A[:, 2]).min(), (A[:, 1] - A[:, 3]).min(), z0) - 0.01
    hi = V((A[:, 4] + A[:, 2]).max(), (A[:, 1] + A[:, 3]).max(), z1) + 0.01
    return Shape(f, lo, hi)


def muscle(a, b, ra, rm, rb, at=0.45, flat=1.0, side=None, bow=(0, 0, 0)):
    """A limb segment that swells between its ends."""
    a, b = V(a), V(b)
    m = lerp(a, b, at) + V(bow)
    return union([limb(a, m, ra, rm, flat, side), limb(m, b, rm, rb, flat, side)], min(ra, rb) * 0.5)


def region(fn, lo, hi):
    return Shape(fn, lo, hi)


def both(shape):
    return union([shape, flip(shape)])


def only(S, pred):
    """The part of a sculpt whose bones satisfy pred(bone)."""
    items = [it for it in S.items if it[0] == "add" and pred(it[2])]

    def f(P):
        d = np.full(len(P), 1e3)
        for _, s, _, _, k in items:
            d = smin(d, s(P), k)
        return d
    return Shape(f, np.min([i[1].lo for i in items], 0), np.max([i[1].hi for i in items], 0))


def has(bone, *names):
    bs = [bone] if isinstance(bone, str) else list(bone) if not callable(bone) else []
    return any(b in names or b.split(".")[0] in names for b in bs)


# ================================================================ surface fitting
class Surf:
    """Queries on a distance field, for seating gear on it."""

    def __init__(self, shape):
        self.shape = shape.shape() if isinstance(shape, Sculpt) else shape
        self.f = self.shape.f

    def d(self, P):
        return self.f(np.atleast_2d(np.asarray(P, float)))

    def n(self, P, e=0.004):
        P = np.atleast_2d(np.asarray(P, float))
        g = np.stack([self.f(P + o) - self.f(P - o) for o in np.eye(3) * e], 1)
        return norm(g)

    def _march(self, O, D, far, sign, steps=48):
        O, D = np.atleast_2d(np.asarray(O, float)), norm(np.atleast_2d(np.asarray(D, float)))
        n = max(len(O), len(D))
        O, D = np.broadcast_to(O, (n, 3)), np.broadcast_to(D, (n, 3))
        ts = np.linspace(0, far, steps)
        P = (O[:, None] + D[:, None] * ts[None, :, None]).reshape(-1, 3)
        hit = (self.f(P).reshape(n, steps) * sign) > 0
        i = np.where(hit.any(1), hit.argmax(1), steps - 1)
        b = ts[i]
        a = ts[np.maximum(i - 1, 0)]
        for _ in range(10):
            m = (a + b) / 2
            h = self.f(O + D * m[:, None]) * sign > 0
            b, a = np.where(h, m, b), np.where(h, a, m)
        return O + D * ((a + b) / 2)[:, None]

    def out(self, C, D, far=0.5, lift=0.0):
        """Where rays leaving an inside point C exit the surface."""
        P = self._march(C, D, far, 1)
        return P + norm(np.atleast_2d(D)) * lift if lift else P

    def hit(self, O, D, far=1.0, lift=0.0):
        """Where rays from outside first meet the surface."""
        P = self._march(O, D, far, -1, 96)
        return P - norm(np.atleast_2d(D)) * lift if lift else P

    def at(self, p, d=(0, -1, 0), lift=0.0, back=0.4):
        d = norm(d)
        return self.hit(V(p) - d * back, d, back * 2, lift)[0]

    def from_(self, c, d, lift=0.0, far=0.5):
        return self.out(V(c), V(d), far, lift)[0]

# ================================================================ meshes
def outward(m, c=None):
    """Make sure faces point away from c (default: the centroid)."""
    t = m.v[m.f]
    c = m.v.mean(0) if c is None else V(c)
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    if (fn * (t.mean(1) - c)).sum() < 0:
        m.f = m.f[:, ::-1].copy()
        m.n = None if m.n is None else -m.n
    return m


def loft(R, wrap=True, cap0=False, cap1=False, uv=None, sharp=None, c=None):
    R = np.asarray(R, float)
    m = outward(grid(R, wrap, cap0, cap1, uv), c)
    return m.sharp(sharp) if sharp else m


def seamed(R, uv):
    """A closed grid whose uv runs on to 1 across the seam."""
    R, uv = np.asarray(R, float), np.asarray(uv, float)
    end = uv[:, :1].copy()
    end[..., 0] = 1.0
    return grid(np.concatenate([R, R[:, :1]], 1), False, uv=np.concatenate([uv, end], 1))


def sect(c, ax, ay, rx, ry, n=8, e=2.0, phase=0.0, a0=0.0, a1=360.0):
    """Ring of n points: a superellipse in the plane of ax, ay."""
    full = (a1 - a0) >= 360
    a = np.radians(phase + np.linspace(a0, a1, n, endpoint=not full))
    ca, sa = np.cos(a), np.sin(a)
    x = np.sign(ca) * np.abs(ca) ** (2 / e) * rx
    y = np.sign(sa) * np.abs(sa) ** (2 / e) * ry
    return V(c) + np.outer(x, ax) + np.outer(y, ay)


def sweep(pts, radii, n=8, e=2.0, side=(1, 0, 0), cap0=True, cap1=True, sharp=None, phase=0.0, smooth=0):
    """Loft superellipse sections through points, keeping every point."""
    pts = np.asarray(pts, float)
    r = np.asarray(radii, float)
    if r.ndim == 1:
        r = np.stack([r, r], 1)
    if len(r) != len(pts):
        r = ramp(r, len(pts))
    if smooth:
        pts, r = spline(pts, smooth), ramp(r, smooth)
    T = norm(np.gradient(pts, axis=0))
    Xa = frame(T[0], side)[:, 0]
    R = []
    for i in range(len(pts)):
        Xa = Xa - T[i] * np.dot(Xa, T[i])
        Xa = norm(Xa) if np.linalg.norm(Xa) > 1e-6 else frame(T[i])[:, 0]
        Ya = np.cross(T[i], Xa)
        R.append(sect(pts[i], Xa, Ya, max(r[i, 0], 1e-4), max(r[i, 1], 1e-4), n, e, phase))
    return loft(R, True, cap0 and r[0].max() > 2e-3, cap1 and r[-1].max() > 2e-3, sharp=sharp)


def lathe2(profile, n=10, cap0=False, cap1=False, sharp=None, phase=0.0, sx=1.0, sy=1.0, e=2.0):
    R = [sect((0, 0, z), (1, 0, 0), (0, 1, 0), max(r * sx, 1e-4), max(r * sy, 1e-4), n, e, phase) for r, z in profile]
    return loft(R, True, cap0, cap1, sharp=sharp)


def stud(c, nrm, r, h=None, n=5):
    """A cheap rivet."""
    h = h or r * 0.7
    F = frame(nrm)
    base = sect((0, 0, -h * 0.3), (1, 0, 0), (0, 1, 0), r, r, n)
    v = np.vstack([base, [[0, 0, h]]])
    f = [(i, (i + 1) % n, n) for i in range(n)]
    nn = norm(np.vstack([base / r * [1, 1, 0] + [0, 0, 0.5], [[0, 0, 1]]]))
    return Mesh(v, f, nn).xf(F, c)


def thorn(base, tip, r, n=4, bend=(0, 0, 0), rows=3, flat=1.0, side=None, pw=0.8, cap=False):
    """A cheap horn, tooth or spike."""
    a, b, k = V(base), V(tip), V(bend)
    ts = np.linspace(0, 1, rows)
    pts = [lerp(a, b, t) + k * 4 * t * (1 - t) for t in ts]
    rr = [(r * (1 - t) ** pw * flat + 3e-4, r * (1 - t) ** pw + 3e-4) for t in ts]
    return sweep(pts, rr, n, side=side if side is not None else (1, 0, 0), cap0=cap, cap1=False, phase=45 if n == 4 else 0)


def gem(c, r, n=6, rows=4, rot=None, e=2.0):
    """A low ellipsoid."""
    t = np.linspace(-np.pi / 2, np.pi / 2, rows + 1)
    return lathe2([(max(math.cos(a), 0.03), math.sin(a)) for a in t], n, e=e).xf(rot, c, r)


def brick(c, half, bevel=0.0, rot=None, taper=1.0):
    """Chamfered box; taper scales the top face."""
    m = block((0, 0, 0), half, bevel)
    if np.any(np.asarray(taper) != 1):
        tp = np.broadcast_to(np.asarray(taper, float), (2,))
        u = (m.v[:, 2] / half[2] + 1) / 2
        m.v[:, :2] *= 1 + (tp - 1) * u[:, None]
        m = m.flat()
    return m.xf(rot, c)


def plate(P, th=0.012, wrap=False, back=True, rim=True, uv=None, inset=0.0):
    """A solid plate from a grid of outer points P[rows, cols]. The inside
    lies `th` behind. Returns the mesh with uv over the outer face."""
    P = np.asarray(P, float)
    R, C, _ = P.shape
    if uv is None:
        u, w = np.meshgrid(np.linspace(0, 1, C + (1 if wrap else 0))[:C], np.linspace(0, 1, R))
        uv = np.dstack([u, w])
    g = grid(P, wrap, uv=uv)
    N = g.normals().reshape(R, C, 3)
    Q = P - N * th
    if inset:
        cen = P.reshape(-1, 3).mean(0)
        Q = Q + (cen - Q) * inset
    parts = [g]
    if back:
        parts.append(Mesh(Q.reshape(-1, 3), g.f[:, ::-1].copy(), -N.reshape(-1, 3), g.uv))
    if rim:
        def strip(A, B, ua, ub):
            k = len(A)
            F = []
            for i in range(k - 1):
                F += [(i, i + 1, i + 1 + k), (i, i + 1 + k, i + k)]
            return Mesh(np.vstack([A, B]), F, None, np.vstack([ua, ub]))
        U = np.asarray(uv)
        edges = [((0, slice(None)), True), ((R - 1, slice(None)), False)]
        strips = []
        for ix, fl in edges:
            A, B, ua = P[ix], Q[ix], U[ix]
            if wrap:
                A, B, ua = np.vstack([A, A[:1]]), np.vstack([B, B[:1]]), np.vstack([ua, ua[:1]])
            strips.append(strip(B, A, ua, ua) if fl else strip(A, B, ua, ua))
        if not wrap:
            strips.append(strip(P[:, 0], Q[:, 0], U[:, 0], U[:, 0]))
            strips.append(strip(Q[:, -1], P[:, -1], U[:, -1], U[:, -1]))
        parts += [s.flat() for s in strips]
    m = join(parts)
    return m


def facing(P, away):
    """Order a grid so that its front faces away from point `away`."""
    P = np.asarray(P, float)
    g = grid(P, False)
    t = g.v[g.f]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    return P if (fn * (t.mean(1) - V(away))).sum() >= 0 else P[:, ::-1].copy()


def patch(fn, nu, nv):
    return np.array([[fn(u, v) for u in np.linspace(0, 1, nu + 1)] for v in np.linspace(0, 1, nv + 1)], float)


# ---------------------------------------------------------------- fitted gear
def hoop(S, c, axis=(0, 0, 1), n=16, side=(1, 0, 0), far=0.5, a0=0, a1=360, lift=0.0):
    """Points around a body where rays from c leave it."""
    F = frame(axis, side)
    full = a1 - a0 >= 360
    a = np.radians(np.linspace(a0, a1, n, endpoint=not full))
    D = np.outer(np.cos(a), F[:, 0]) + np.outer(np.sin(a), F[:, 1])
    return S.out(V(c), D, far, lift), D


def band(S, c, axis=(0, 0, 1), h=0.06, th=0.015, n=16, side=(1, 0, 0), far=0.5, prof=None, a0=0, a1=360, sharp=50, sag=None, even=0.0, sink=0.008):
    """A band hugging a surface around `axis`. prof lists (along, out) in
    units of h and th, from bottom to top."""
    ax = norm(axis)
    prof = prof or [(-0.5, -sink / th), (-0.42, 1), (0.42, 1), (0.5, -sink / th)]
    full = a1 - a0 >= 360
    F = frame(ax, side)
    a = np.radians(np.linspace(a0, a1, n, endpoint=not full))
    D = np.outer(np.cos(a), F[:, 0]) + np.outer(np.sin(a), F[:, 1])
    off = np.array([sag(i / n) if sag else 0.0 for i in range(n)])
    R, rad = [], []
    for s, o in prof:
        C = V(c) + np.outer(off + s * h, ax)
        P = S.out(C, D, far)
        rad.append(np.linalg.norm(P - C, axis=1))
    rad = np.array(rad)
    if even:
        rad = rad * (1 - even) + rad.max(0) * even
    for (s, o), r in zip(prof, rad):
        C = V(c) + np.outer(off + s * h, ax)
        R.append(C + D * (r + o * th)[:, None])
    R = np.array(R)
    u, w = np.meshgrid(np.linspace(0, 1, n + (1 if full else 0))[:n], np.array([s + 0.5 for s, _ in prof]))
    m = seamed(R, np.dstack([u, w])) if full else grid(R, full, uv=np.dstack([u, w]))
    return m.sharp(sharp) if sharp else m


def cuff(a, b, ra, rb, n=10, th=0.012, prof=None, side=(1, 0, 0), e=2.0, sy=1.0, sharp=50, lip=True):
    """A free standing sleeve from a to b with a bevelled profile."""
    a, b = V(a), V(b)
    L = np.linalg.norm(b - a)
    F = frame(b - a, side)
    prof = prof or ([(0, -th), (0.04, th * 0.6), (0.5, th * 0.2), (0.96, th * 0.6), (1, -th)] if lip else [(0, 0), (1, 0)])
    R = [sect((0, 0, s * L), (1, 0, 0), (0, 1, 0), lerp(ra, rb, s) + o, (lerp(ra, rb, s) + o) * sy, n, e) for s, o in prof]
    u, w = np.meshgrid(np.linspace(0, 1, n, endpoint=False), [s for s, _ in prof])
    m = outward(seamed(R, np.dstack([u, w])))
    return (m.sharp(sharp) if sharp else m).xf(F, a)


def ribbon(P, N, w, th=0.01, closed=False, sink=0.006, bevel=0.25, sharp=60, cheap=False):
    """A flat strap along points P lying on a surface with normals N.
    w may vary along the path. uv: u across, v along."""
    P, N = np.asarray(P, float), norm(np.asarray(N, float))
    if closed:
        T = norm(np.roll(P, -1, 0) - np.roll(P, 1, 0))
    else:
        T = norm(np.gradient(P, axis=0))
    B = norm(np.cross(T, N))
    w = np.broadcast_to(np.asarray(w, float), (len(P),))[:, None]
    th = np.broadcast_to(np.asarray(th, float), (len(P),))[:, None]
    cols = [P - B * w - N * sink, P - B * w * (1 - bevel) + N * th, P + B * w * (1 - bevel) + N * th, P + B * w - N * sink]
    us = np.array([0, 0.15, 0.85, 1.0])
    if cheap:
        cols, us = [P - B * w - N * sink * 0.5, P + N * th * 1.3, P + B * w - N * sink * 0.5], np.array([0, 0.5, 1.0])
    R = np.stack(cols, 1)
    if closed:
        R = np.concatenate([R, R[:1]])
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(R[:, 1], axis=0), axis=1))]
    U, W = np.meshgrid(us, L / max(L[-1], 1e-9))
    m = grid(R, False, uv=np.dstack([U, W]))
    t = m.v[m.f]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    NN = np.repeat(np.vstack([N, N[:1]]) if closed else N, len(us), 0)[m.f[:, 0]]
    if (fn * NN).sum() < 0:
        m.f = m.f[:, ::-1].copy()
    return m.sharp(sharp) if sharp else m


def loop_strap(S, c, nrm, w, th=0.01, n=20, lift=0.0, side=(1, 0, 0), far=0.6, **kw):
    """A strap all the way round the body in the plane through c."""
    P, D = hoop(S, c, nrm, n, side, far)
    N = norm(S.n(P, 0.012) + D * 0.5)
    return ribbon(P + N * lift, N, w, th, True, **kw), P + N * lift, N


def skin_w(S):
    """Weights borrowed from a sculpt."""
    return lambda P: S.weigh(P)


# ---------------------------------------------------------------- blades
def edge_blade(inner, outer, th, bevel=0.3, root=None, sharp=35):
    """A wedge blade between an inner (thick) curve and an outer (sharp)
    curve, both lists of 3D points in one plane with normal `root`.
    uv: u from inner to outer, v along."""
    A, B = np.asarray(inner, float), np.asarray(outer, float)
    k = len(A)
    nrm = norm(root) if root is not None else norm(np.cross(B[k // 2] - A[k // 2], A[-1] - A[0]))
    th = np.broadcast_to(np.asarray(th, float), (k,))[:, None]
    bv = np.broadcast_to(np.asarray(bevel, float), (k,))[:, None]
    Mid = lerp(B, A, bv)
    # section: inner+, mid+, edge, mid-, inner-
    secs = [A + nrm * th / 2, Mid + nrm * th * 0.36, B + nrm * th * 0.04, Mid - nrm * th * 0.36, A - nrm * th / 2]
    R = np.stack(secs, 1)
    us = np.array([0, 0.7, 1.0, 0.7, 0])
    U, W = np.meshgrid(us, np.linspace(0, 1, k))
    m = grid(R, True, True, True, uv=np.dstack([U, W]))
    m = outward(m)
    return m.sharp(sharp)


def lens_blade(rows, sharp=30):
    """A double edged blade along +z, edges toward +-y. rows: (z, half width, half thick[, y offset])."""
    R = []
    for r in rows:
        z, w, t = r[:3]
        o = r[3] if len(r) > 3 else 0
        R.append([(0, o + w, z), (t, o, z), (0, o - w, z), (-t, o, z)])
    U, W = np.meshgrid([1, 0, 1, 0], np.linspace(0, 1, len(rows)))
    return loft(R, True, True, False, uv=np.dstack([U, W]), sharp=sharp)


# ================================================================ body parts
def grip_frame(fd, hz):
    """Hand frame: z along the held haft (thumb side), y toward the knuckles."""
    return basis(hz, fd)


def fist_mesh(r, side="R", fingers=3, n=8, detail=1, wrist=1.7):
    """A closed fist in grip space: z runs along the haft toward the thumb,
    y toward the knuckles, and the back of a right hand faces +x."""
    k = sgn(side)
    # outline of the fist seen down the haft, in units of r
    if n >= 8:
        O = np.array([(0.55, -1.05), (0.88, -0.35), (0.9, 0.45), (0.5, 0.92), (-0.3, 0.95), (-0.82, 0.6), (-0.86, -0.1), (-0.5, -1.0)])
    else:
        O = np.array([(0.6, -1.0), (0.92, 0.2), (0.45, 0.95), (-0.45, 0.92), (-0.88, 0.3), (-0.55, -1.0)])
    zs = [(-1.0, 0.62), (-0.7, 1.0), (0.7, 1.04), (1.0, 0.66)] if detail else [(-1.0, 0.7), (-0.6, 1.0), (0.65, 1.03), (1.0, 0.7)]
    if detail > 1:
        zs = [(-1.0, 0.62)] + [(-0.75 + 1.5 * i / (fingers * 2 - 2), (1.03 if i % 2 == 0 else 0.93)) for i in range(fingers * 2 - 1)] + [(1.0, 0.66)]
    rows = []
    for z, s in zs:
        q = O * s
        if s < 0.97 and abs(z) < 0.99:
            q = np.where(O[:, 1:] < 0, O * 1.0, q)
        rows.append(np.c_[q * r, np.full(len(O), z * r)])
    body = loft(rows, True, True, True)
    wr = sweep([(0.08 * r, -0.7 * r, 0), (0.03 * r, -wrist * r, -0.05 * r)], [(0.6 * r, 0.8 * r), (0.6 * r, 0.66 * r)], 6, side=(1, 0, 0), cap0=False, cap1=False)
    th = [(-0.45 * r, -0.8 * r, 0.42 * r), (-0.92 * r, -0.15 * r, 0.68 * r), (-0.8 * r, 0.5 * r, 0.66 * r), (-0.5 * r, 0.88 * r, 0.55 * r)]
    thumb = sweep(th if detail else [th[0], th[1], th[3]], [0.42 * r, 0.4 * r, 0.34 * r, 0.16 * r] if detail else [0.42 * r, 0.4 * r, 0.2 * r], 4, cap0=False)
    m = join([body, wr, thumb])
    return m if k > 0 else m.mirrored()


def fist_paint(F, g, r, base, crease, fingers=3, side="R"):
    """Colour function drawing finger creases on a fist_mesh."""
    k = sgn(side)

    def col(t):
        q = (t.p - g) @ F
        q[:, 0] *= k
        z = q[:, 2] / (r * 0.95)
        ph = ((z + 1) / 2 * fingers) % 1
        line = 1 - sstep(0.04, 0.16, np.minimum(ph, 1 - ph))
        line *= (np.abs(z) < 0.9) * sstep(-0.45, -0.1, q[:, 1] / r)
        # where fingertips meet the palm
        tipm = (1 - sstep(0.03, 0.12, np.abs(q[:, 1] / r + 0.25))) * (q[:, 0] < -0.5 * r) * (z < 0.3)
        c = mix(base, crease, np.maximum(line, tipm) * 0.8)
        return c
    return col


def claw_mesh(r, side="R", fingers=3, curl=50, length=1.0, spread=10, n=5, thumb=True, rows=4):
    """An open or half closed hand in grip space (y to the fingers, z to the
    thumb, +x the back of a right hand). The palm centre is at the origin."""
    k = sgn(side)
    parts = [sweep([(0, -1.1 * r, 0), (0, -0.5 * r, 0), (0, 0.2 * r, 0), (0, 0.55 * r, 0)],
                   [(0.42 * r, 0.55 * r), (0.45 * r, 0.8 * r), (0.42 * r, 0.95 * r), (0.3 * r, 0.85 * r)], 6, 2.6, cap0=False)]
    fr = r * (1.75 / fingers) * 0.52
    for i in range(fingers):
        u = (i / (fingers - 1)) * 2 - 1 if fingers > 1 else 0
        L = r * 1.35 * length * (1 - 0.15 * abs(u))
        p = V(0.05 * r, 0.4 * r, u * r * 0.68)
        d = norm(V(0, 1, u * math.tan(math.radians(spread))))
        pts, rr = [p], [fr * 1.05]
        for j in range(rows - 1):
            ang = curl * (0.6 if j == 0 else 1.0) * 3 / (rows - 1)
            d = axis_angle((0, 0, 1), ang) @ d
            p = p + d * L / (rows - 1)
            pts.append(p)
            rr.append(fr * (1.0 - 0.25 * j / rows) if j < rows - 2 else fr * 0.45)
        parts.append(sweep(pts, rr, n, side=(0, 0, 1), cap0=False))
    if thumb:
        parts.append(sweep([(-0.15 * r, -0.45 * r, 0.6 * r), (-0.4 * r, 0.0, 1.15 * r), (-0.7 * r, 0.5 * r, 1.2 * r), (-0.85 * r, 0.8 * r, 1.05 * r)],
                           [fr * 1.3, fr * 1.15, fr, fr * 0.45], n, cap0=False))
    m = join(parts)
    return m if k > 0 else m.mirrored()


def ear_mesh(pts, widths, face=(0, 1, 0), th=0.012, cup=0.3, n=6, rows=6, skew=0.0):
    """A leaf ear along a spine. uv: u across (0 lower edge, 1 upper), v along;
    the hollow front has u in 0..0.5, the back 0.5..1."""
    C = spline(pts, rows)
    W = ramp(widths, rows)
    T = norm(np.gradient(C, axis=0))
    R, U = [], []
    for i in range(rows):
        f = norm(V(face) - T[i] * np.dot(face, T[i]))
        up = np.cross(T[i], f)
        if up[2] < 0:
            up = -up
        w = max(W[i], 1e-3)
        t = th * (1 - 0.6 * i / rows)
        c = C[i] + up * w * skew
        # front from lower to upper, then back
        prof = [(-1, 0.0, 0.0), (-0.45, -cup, 0.14), (0.45, -cup, 0.36), (1, 0.0, 0.5), (0.5, -cup - 1.0, 0.64), (-0.5, -cup - 1.0, 0.86)]
        if n == 4:
            prof = [(-1, 0, 0), (0, -cup, 0.25), (1, 0, 0.5), (0, -cup - 1.2, 0.75)]
        ring_, us = [], []
        for a, b, u in prof:
            depth = (b * w if b >= -cup else -cup * w + (b + cup) * t * 1.5)
            ring_.append(c + up * a * w + f * depth)
            us.append(u)
        R.append(ring_); U.append(us)
    U = np.array(U)
    _, Vv = np.meshgrid(np.arange(len(us)), np.linspace(0, 1, rows))
    R = np.array(R)
    # orient using the back
    m = grid(R, True, False, False, uv=np.dstack([U, Vv]))
    t = m.v[m.f]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    cen = np.repeat(R.mean(1), R.shape[1], 0)[m.f].mean(1)
    if (fn * (t.mean(1) - cen)).sum() < 0:
        m.f = m.f[:, ::-1].copy()
    return m


def eye_mesh(c, r, look, up=(0, 0, 1), wide=1.0, tall=1.0, deep=0.5, n=10, tilt=0.0):
    """A lens eyeball. uv holds the position on the eye, 0.5 at the centre."""
    F = basis(look, up)
    F = F @ rotm(0, 0, tilt)
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rings, uvs = [], []
    for s, d in ((1.0, -0.2), (0.82, 0.55), (0.45, 0.92)):
        rings.append(np.c_[np.cos(a) * s * r * wide, np.sin(a) * s * r * tall, np.full(n, d * r * deep)])
        uvs.append(np.c_[0.5 + np.cos(a) * s * 0.5, 0.5 + np.sin(a) * s * 0.5])
    m = grid(rings, True, False, True, uv=np.array(uvs))
    m.uv[-1] = (0.5, 0.5)
    m.v[-1] = (0, 0, r * deep)
    return m.xf(F, c)


def eye_mat(white="#f2e6c0", iris="#3a1c08", pupil=0.22, look=(0, 0), shade="#b89a70", glow=0.15, glint=True, ring_c=None):
    def col(t):
        x, y = t.u - 0.5, t.v - 0.5
        c = mix(white, shade, sstep(0.25, 0.5, np.hypot(x, y)) * 0.8 + sstep(0.1, 0.4, y) * 0.5)
        d = np.hypot(x - look[0], y - look[1])
        if ring_c:
            c = mix(c, ring_c, sstep(pupil * 1.45, pupil * 1.3, d))
        c = mix(c, iris, sstep(pupil * 1.08, pupil * 0.92, d))
        if glint:
            g = np.hypot(x - look[0] + pupil * 0.35, y - look[1] - pupil * 0.4)
            c = mix(c, "#ffffff", sstep(pupil * 0.38, pupil * 0.25, g))
        return c
    return Mat(col, "eye", glow=glow)


def teeth(m, pts, d, r, L, bone, mat, n=3):
    ms = []
    for i, p in enumerate(pts):
        dd = norm(d[i] if np.ndim(d) == 2 else d)
        l = L[i] if np.ndim(L) else L
        ms.append(thorn(V(p) - dd * l * 0.2, V(p) + dd * l, r, n, rows=2, pw=1))
    return m.add(join(ms), bone, mat, texel=1.5)


# ---------------------------------------------------------------- cloth
def rag(n, depth=0.3, seed=0):
    """Per column hem factors in 1-depth..1."""
    g = np.random.default_rng(seed)
    out = []
    for i in range(n):
        out.append(1 - depth * (g.uniform(0.4, 1.0) if i % 2 else g.uniform(0, 0.45)))
    return np.array(out)


def panel(top, bot, nu=6, nv=3, hem=None, fold=0.0, folds=3, bulge=(0, 0, 0), seed=0):
    """A hanging cloth sheet. top(u) and bot(u) give the edges; hem scales
    each column's length. uv: v = 0 at the top, 1 at the hem."""
    hem = np.ones(nu + 1) if hem is None else hem
    R, U = [], []
    for j in range(nv + 1):
        v = j / nv
        row, uv = [], []
        for i in range(nu + 1):
            u = i / nu
            a, b = V(top(u)), V(bot(u))
            s = v * hem[i]
            p = lerp(a, b, s) + V(bulge) * math.sin(math.pi * min(s, 1) * 0.8)
            row.append(p); uv.append((u, s))
        R.append(row); U.append(uv)
    R = np.array(R)
    if fold:
        g = grid(R, False)
        N = g.normals().reshape(R.shape)
        ph = np.sin(np.linspace(0, folds * 2 * np.pi, nu + 1) + seed)
        R = R + N * (ph[None, :, None] * fold * np.linspace(0.2, 1, nv + 1)[:, None, None])
    return grid(R, False, uv=np.array(U))


def hang_w(top, length, bones, root="hips", hold=0.15):
    """Weights running from `root` at the top down a chain of bones."""
    def w(P):
        v = np.clip((top - P[:, 2]) / length, 0, 1)
        out = {}
        k = len(bones)
        x = np.clip((v - hold) / (1 - hold), 0, 1) * k
        names = [root] + list(bones)
        for i, b in enumerate(names):
            out[b] = np.clip(1 - np.abs(x - i), 0, 1) if i < k else np.clip(x - i + 1, 0, 1)
        return out
    return w


# ================================================================ paint helpers
def grad3(a, b, c, t):
    t = np.clip(t, 0, 1)
    return np.where((t < 0.5)[..., None], mix(a, b, t * 2), mix(b, c, t * 2 - 1))


def spot(P, c, r, soft=1.0):
    d = np.linalg.norm((P - V(c)) / V(r) if np.ndim(r) else (P - V(c)) / r, axis=1)
    return sstep(1.0, 1.0 - soft, d)


def segd(P, a, b):
    a, b = V(a), V(b)
    ab = b - a
    t = np.clip((P - a) @ ab / (ab @ ab), 0, 1)
    return np.linalg.norm(P - a - t[:, None] * ab, axis=1)


def lined(P, pts):
    return np.min([segd(P, a, b) for a, b in zip(pts, pts[1:])], 0)


def strokes(P, lines, w, soft=0.5):
    """Mask of painted strokes, each a polyline in 3D (or 2D)."""
    d = np.min([lined(P, l) for l in lines], 0)
    return sstep(w, w * (1 - soft), d)


def local(F, g):
    """fn(texel) -> coordinates in a prop's own frame."""
    F, g = np.asarray(F), V(g)
    return lambda t: (t.p - g) @ F


def iron(base="#544e4a", dark="#2a2626", light="#9a8e80", metal=0.4, trim=None, **kw):
    """Worn, warm iron. trim(t) -> 0..1 brightens edges."""
    def over(t, c):
        c = c * (0.86 + 0.28 * fbm(t.p, 7, 2, 3))[:, None]
        if trim is not None:
            k = np.clip(trim(t), 0, 1)
            c = mix(c, light, k * 0.75)
        return c
    return Mat(base, "metal", dark=dark, light=light, metal=metal, gloss=0.55, amount=kw.pop("amount", 0.6), over=over, **kw)


def hide(base="#6a4428", dark="#3a2214", light="#9a6a40", over=None, **kw):
    return Mat(base, "leather", dark=dark, light=light, over=over, gloss=kw.pop("gloss", 0.2), **kw)


def stitched(base, dark, light, n=30, edge=0.2, **kw):
    """Leather strap material using ribbon uv: darker rims and stitches."""
    def over(t, c):
        e = np.minimum(t.u, 1 - t.u)
        c = mix(c, dark, sstep(edge, edge * 0.5, e) * 0.7)
        st = (np.abs(e - edge - 0.08) < 0.05) & ((t.v * n) % 1 < 0.55)
        return mix(c, light, st * 0.7)
    return hide(base, dark, light, over=over, **kw)


# ================================================================ rig
EASE = {
    "e": ease,
    "l": lambda u: u,
    "i": lambda u: u * u,
    "I": lambda u: u ** 3,
    "o": lambda u: 1 - (1 - u) ** 2,
    "O": lambda u: 1 - (1 - u) ** 3,
    "s": lambda u: u * u * u * (u * (u * 6 - 15) + 10),
    "b": lambda u: 1 + 2.2 * (u - 1) ** 3 + 1.2 * (u - 1) ** 2,
}


class Rig:
    """A two legged skeleton with collar bones, posed from a flat dict of
    channels. Points are for the right side; the left mirrors them.

    Channels (all optional):
      hp, hr      hips offset and rotation (pitch, roll, yaw)
      tr, hd      torso and head rotation;  look  how much the head counters
      jaw         degrees the jaw opens
      cR, cL      collar (raise, forward) in degrees
      fR, fL      ankle offset from rest;  aR, aL  foot rotation
      kR, kL      knee direction in hips space
      hR, hL      grip position of each hand, in the hand frame
      eR, eL      elbow direction
      dR, dL      direction of the haft through the fist (thumb side)
      nR, nL      direction the knuckles (or the weapon's edge) face
      wR, wL      0 = hand target rides the chest, 1 = world space
      gR, gL      how far along the haft the hand has slid
      two         0..1, how firmly the off hand holds the main hand's haft
      drop        0..1, how far the weapon has left the hand for (xp, xd, xn)
      oR, oL      0..1, how slackly a free hand hangs from the forearm
      sl          extra degrees the weapon may turn in the fist
    """

    def __init__(self, m, hips, spine, chest, head, top, clav, sh, el, wr, grip, hp, kn, an, toe, jaw=None, haft=(0, 1, 0.25)):
        self.m = m
        self.hips, self.spine, self.chest, self.head, self.top = map(V, (hips, spine, chest, head, top))
        self.clav, self.sh, self.el, self.wr, self.grip = map(V, (clav, sh, el, wr, grip))
        self.hp, self.kn, self.an, self.toe = map(V, (hp, kn, an, toe))
        self.fd = norm(self.grip - self.wr)
        m.bone("hips", "root", self.hips, self.spine)
        m.bone("spine", "hips", self.spine, self.chest, upper=0.6)
        m.bone("chest", "spine", self.chest, self.head, upper=1.0)
        m.bone("head", "chest", self.head, self.top)
        if jaw is not None:
            m.bone("jaw", "head", jaw[0], jaw[1])
        m.bone("clav.R", "chest", self.clav, self.sh, sym=True)
        m.bone("arm.R", "clav.R", self.sh, self.el, sym=True)
        m.bone("fore.R", "arm.R", self.el, self.wr, sym=True)
        m.bone("hand.R", "fore.R", self.wr, self.grip + self.fd * 0.04, sym=True)
        m.bone("thigh.R", "hips", self.hp, self.kn, sym=True)
        m.bone("shin.R", "thigh.R", self.kn, self.an, sym=True)
        m.bone("foot.R", "shin.R", self.an, self.toe, sym=True)
        self.leg = np.linalg.norm(self.kn - self.hp) + np.linalg.norm(self.an - self.kn)
        self.arm = np.linalg.norm(self.el - self.sh) + np.linalg.norm(self.wr - self.el)
        self.F = {"R": grip_frame(self.fd, haft)}
        self.F["L"] = grip_frame(mirror(self.fd), mirror(haft))
        self.G = {"R": self.grip.copy(), "L": mirror(self.grip)}
        self.props = {}
        self.main = "R"
        self.slip = {"R": 25.0, "L": 25.0}   # degrees a weapon may roll in the fist
        self.give = {"R": 20.0, "L": 20.0}   # degrees a weapon may tilt in the fist
        self.bend = 40.0                     # most the wrist bends
        self.extra = []
        self.err = {}
        self.base = dict(hp=V(0, 0, 0), hr=V(0, 0, 0), tr=V(0, 0, 0), hd=V(0, 0, 0), look=0.6, jaw=0.0,
                         cR=V(0, 0), cL=V(0, 0), fR=V(0, 0, 0), fL=V(0, 0, 0), aR=V(0, 0, 0), aL=V(0, 0, 0),
                         kR=V(0.25, 1, 0.1), kL=V(-0.25, 1, 0.1),
                         hR=self.G["R"].copy(), hL=self.G["L"].copy(), eR=V(0.6, -0.6, -0.5), eL=V(-0.6, -0.6, -0.5),
                         dR=self.F["R"][:, 2].copy(), dL=self.F["L"][:, 2].copy(),
                         nR=self.F["R"][:, 1].copy(), nL=self.F["L"][:, 1].copy(),
                         wR=0.0, wL=0.0, piv=1.0, sl=0.0, gR=0.0, gL=0.0, two=0.0, drop=0.0, oR=0.0, oL=0.0,
                         xp=V(0, 0, 0), xd=V(0, 1, 0), xn=V(1, 0, 0))
        L = self.toe[1] - self.an[1]
        self.sole = (L * 1.1, L * 0.5)       # reach of the sole ahead of and behind the ankle

    # ------------------------------------------------------------ gear
    def prop(self, side="R", haft=None):
        """A bone for held gear, modelled with the grip at the origin, its
        length along +z and its edge toward +y."""
        if haft is not None:
            self.F[side] = grip_frame(X(self.fd, side), haft)
            self.base["d" + side] = self.F[side][:, 2].copy()
            self.base["n" + side] = self.F[side][:, 1].copy()
        F, g = self.F[side], self.G[side]
        self.m.bone(f"prop.{side}", f"hand.{side}", g, g + F[:, 2] * 0.1)
        self.props[side] = (F, g)
        self.main = side
        return local(F, g)

    def mount(self, side, mesh, material, **kw):
        F, g = self.props[side]
        return self.m.add(mesh.xf(F, g), f"prop.{side}", material, **kw)

    def inhand(self, side, mesh, material, **kw):
        """Attach a mesh modelled in grip space to the hand."""
        return self.m.add(mesh.xf(self.F[side], self.G[side]), f"hand.{side}", material, **kw)

    # ------------------------------------------------------------ states
    def st(self, _from=None, **kw):
        s = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in (_from or self.base).items()}
        for k, v in kw.items():
            assert k in s, k
            s[k] = V(v) if np.ndim(v) else float(v)
        return s

    def add(self, s, **kw):
        for k, v in kw.items():
            s[k] = s[k] + (V(v) if np.ndim(v) else v)
        return s

    def mix(self, a, b, u):
        o = {}
        for k in a:
            o[k] = a[k] + (b[k] - a[k]) * u
        for d, n in (("dR", "nR"), ("dL", "nL"), ("xd", "xn")):
            if 0 < u < 1 and (np.abs(a[d] - b[d]).max() > 1e-6 or np.abs(a[n] - b[n]).max() > 1e-6):
                M = slerp(basis(a[d], a[n]), basis(b[d], b[n]), u)
                o[d], o[n] = M[:, 2], M[:, 1]
        return o

    def track(self, *ks):
        """track((t, state), (t, state, ease), ...) -> fn(t) -> state."""
        ks = [(k[0], k[1], EASE[k[2]] if len(k) > 2 and isinstance(k[2], str) else (k[2] if len(k) > 2 else ease)) for k in ks]

        def at(t):
            if t <= ks[0][0]:
                return self.st(ks[0][1])
            for (t0, a, _), (t1, b, e) in zip(ks, ks[1:]):
                if t <= t1:
                    return self.mix(a, b, e((t - t0) / max(t1 - t0, 1e-9)))
            return self.st(ks[-1][1])
        return at

    # ------------------------------------------------------------ solving
    def frame_of(self, p):
        """The frame hand targets live in: rides the chest."""
        G = p.grot("chest")
        c = self.chest
        w = p.where("chest")
        return G, w - G @ c

    def body(self, p, s):
        p.move("hips", *s["hp"])
        p.rot("hips", *s["hr"])
        pt, rl, yw = s["tr"]
        p.rot("spine", pt * 0.45, rl * 0.5, yw * 0.45)
        p.rot("chest", pt * 0.55, rl * 0.5, yw * 0.55)
        lk = s["look"]
        p.rot("head", -pt * lk + s["hd"][0], -rl * lk + s["hd"][1], -yw * lk + s["hd"][2])
        if s["jaw"]:
            p.rot("jaw", s["jaw"])
        for sd in "RL":
            up, fw = s["c" + sd]
            k = sgn(sd)
            p.rot("clav." + sd, 0, -up * k, fw * k)

    def foot_at(self, s, sd):
        """Ankle target; a pitched foot pivots on its toe or heel."""
        o, a = s["f" + sd], s["a" + sd]
        an = X(self.an, sd)
        M = rotm(*a)
        if s["piv"] > 0 and abs(a[0]) > 1e-3:
            piv = V(0, self.sole[0] if a[0] > 0 else -self.sole[1], -self.an[2])
            Y = rotm(0, 0, a[2])
            fix = (Y @ piv - M @ piv) * s["piv"]
            return an + o + V(fix[0] * 0.6, fix[1] * 0.6, fix[2]), M
        return an + o, M

    def legs(self, p, s):
        Gh = p.grot("hips")
        for sd in "RL":
            tgt, M = self.foot_at(s, sd)
            hipw = p.where("thigh." + sd)
            self.err["leg" + sd] = np.linalg.norm(tgt - hipw) / self.leg
            p.reach("thigh." + sd, "shin." + sd, "foot." + sd, tgt, Gh @ s["k" + sd], M)

    def target(self, s, sd, fr):
        G, o = fr
        pos, d, n, e = s["h" + sd], s["d" + sd], s["n" + sd], s["e" + sd]
        M = basis(d, n)
        w = s["w" + sd]
        if w <= 0:
            return G @ pos + o, G @ M, G @ e
        if w >= 1:
            return V(pos), M, V(e)
        return lerp(G @ pos + o, V(pos), w), slerp(G @ M, M, w), lerp(G @ e, V(e), w)

    def reach(self, p, sd, grip, M, pole, slip=180.0, give=0.0, loose=0.0):
        """Bring the fist to `grip` with grip frame M. The fist may roll
        `slip` degrees about the haft and tilt `give` degrees off it to
        spare the wrist. loose=1 lets a free hand follow the forearm.
        Returns the frame the fist took."""
        F0, g0, w0 = self.F[sd], self.G[sd], X(self.wr, sd)
        off = g0 - w0
        A, Fo, Hd = "arm." + sd, "fore." + sd, "hand." + sd
        sh = p.where(A)
        z = M[:, 2]
        ax = norm(w0 - X(self.el, sd))
        tgt = grip - norm(grip - sh) * np.linalg.norm(off)
        for it in range(3):
            p.reach(A, Fo, Hd, tgt, pole)
            Gf = p.grot(Fo)
            N = Gf @ F0                      # the hand at ease on the forearm
            if loose >= 0.999:
                Hm, Rm = N, Gf
                tgt = grip - Rm @ off
                continue
            # the easiest hold on this haft: least turn from ease
            E = between(N[:, 2], z) @ N
            if slip >= 180:
                Hm = E
            else:
                y, e = M[:, 1], E[:, 1]
                ang = math.degrees(math.atan2(np.dot(np.cross(y, e), z), np.dot(y, e)))
                # fade out near the half turn so the choice cannot flip
                k = 1 - float(sstep(120, 175, abs(ang)))
                Hm = axis_angle(z, clamp(ang, -slip, slip) * k) @ M
            dev = math.degrees(math.acos(np.clip(N[:, 2] @ z, -1, 1)))
            if dev > self.bend and give > 0:
                Hm = slerp(Hm, between(z, N[:, 2]) @ Hm, min(dev - self.bend, give) / dev)
            if loose > 0:
                Hm = slerp(Hm, N, loose)
            Rm = Hm @ F0.T
            tgt = grip - Rm @ off
        p.reach(A, Fo, Hd, tgt, pole)
        Gf = p.grot(Fo)
        self.err["arm" + sd] = np.linalg.norm(tgt - sh) / self.arm
        L = Gf.T @ Rm
        tw = twist_of(L, ax)
        self.err["wrist" + sd] = angle_of(L @ axis_angle(ax, -tw))[1]
        self.err["twist" + sd] = tw
        # share the twist along the arm
        if abs(tw) > 40:
            Ga = p.grot(A)
            ua = norm(X(self.el, sd) - X(self.sh, sd))
            p.orient(A, Ga @ axis_angle(ua, (tw - math.copysign(40, tw)) * 0.5))
        p.orient(Fo, Gf @ axis_angle(ax, tw * 0.6))
        p.orient(Hd, Rm)
        return Hm

    def arms(self, p, s):
        fr = self.frame_of(p)
        main = self.main
        off = other("." + main)[1]
        for sd in (main, off):
            pos, M, pole = self.target(s, sd, fr)
            if sd in self.props:
                grip = pos + M[:, 2] * s["g" + sd]
                dr = s["drop"] if sd == main else 0.0
                if dr > 0:
                    self.reach(p, sd, grip, M, pole, 180 * dr + self.slip[sd] * (1 - dr), self.give[sd], s["o" + sd] * dr)
                    X_ = slerp(M, basis(s["xd"], s["xn"]), dr)
                    F0 = self.props[sd][0]
                    p.place("prop." + sd, lerp(pos, s["xp"], dr), X_ @ F0.T)
                else:
                    self.reach(p, sd, grip, M, pole, self.slip[sd] + s["sl"], self.give[sd] + s["sl"] * 0.3)
                    F0 = self.props[sd][0]
                    # out of reach, the gear stays in the fist
                    pos = p.where("hand." + sd, self.G[sd]) - M[:, 2] * s["g" + sd]
                    p.place("prop." + sd, pos, M @ F0.T)
                if sd == main:
                    held = (pos, M)
                continue
            two = s["two"] if sd == off else 0.0
            if two > 0:
                hp_, hM = held
                g2 = hp_ + hM[:, 2] * s["g" + sd]
                pos = lerp(pos, g2, two)
                M = slerp(M, hM, two)
                self.reach(p, sd, pos, M, pole, 180, self.give[sd] + 10, s["o" + sd] * (1 - two))
            else:
                self.reach(p, sd, pos, M, pole, 180, max(30, self.give[sd]), s["o" + sd])

    def pose(self, p, s):
        self.body(p, s)
        self.legs(p, s)
        self.arms(p, s)
        for f in self.extra:
            f(p, s)
        return p

    def solved(self, s):
        return self.pose(self.m.pose(), s)

    def to_world(self, s, sides="RL"):
        """The same state with hand targets in world space."""
        p = self.m.pose()
        self.body(p, s)
        fr = self.frame_of(p)
        o = self.st(s)
        for sd in sides:
            pos, M, e = self.target(s, sd, fr)
            o["h" + sd], o["d" + sd], o["n" + sd], o["e" + sd], o["w" + sd] = pos, M[:, 2], M[:, 1], e, 1.0
        return o

    def clip(self, name, dur, fn, loop=False, **meta):
        """Register a clip from fn(t) -> state."""
        def run(p, t):
            self.pose(p, fn(t))
        self.m.clip(name, dur, run, loop, **meta)
        return fn


# ================================================================ motion helpers
def step(u, stride, duty=0.6, lift=0.08, heel=-10, push=25, hang=0.0, kick=0.0, peak=0.5):
    """One foot through a cycle. u=0 is touch down. Returns (dy, dz, pitch)."""
    u %= 1.0
    D = stride * duty
    if u < duty:
        s = u / duty
        return D * (0.5 - s), 0.0, keys(s, (0, heel), (0.18, 0), (0.62, 0), (1, push))
    s = (u - duty) / (1 - duty)
    f = ease(s)
    y = D * (-0.5 + f) - kick * math.sin(math.pi * min(1, s * 1.6)) * (1 - s)
    if hang:
        # rise, hang, slam
        z = lift * (math.sin(math.pi / 2 * min(1, s / peak)) ** 0.8 if s < peak else (1 - ((s - peak) / (1 - peak)) ** (1 + 2 * hang)))
    else:
        w = s ** (math.log(0.5) / math.log(peak))
        z = lift * math.sin(math.pi * w)
    return y, z, keys(s, (0, push), (0.35, push * 1.1), (0.8, heel * 0.8), (1, heel))


def thud(u, rise=0.12, decay=5.0):
    """Smooth periodic impact pulse starting at u=0."""
    u %= 1.0
    if u < rise:
        return math.sin(u / rise * math.pi / 2) ** 2
    v = (u - rise) / (1 - rise)
    return (1 - v) ** decay * 0.5 + 0.5 * math.cos(v * math.pi / 2) ** (decay * 1.5) if v < 1 else 0.0


def spring(drive, dur, k=120.0, damp=9.0, loop=False, n=None, gain=1.0):
    """Follow-through: a damped mass chasing drive(t). Returns fn(t) giving
    how far the mass lags behind the drive."""
    n = n or max(48, int(dur * 120))
    dt = dur / n
    x = np.asarray(drive(0.0), float)
    v = x * 0
    out = np.zeros((n + 1,) + x.shape)
    for rep in range(4 if loop else 1):
        for i in range(n + 1):
            t = i / n
            g = np.asarray(drive(t % 1.0 if loop else t), float)
            out[i] = x - g
            if i < n:
                for _ in range(2):
                    a = (g - x) * k - v * damp
                    v = v + a * dt / 2
                    x = x + v * dt / 2
    ts = np.linspace(0, 1, n + 1)

    def f(t):
        if loop:
            t %= 1.0
        if x.ndim == 0:
            return float(np.interp(t, ts, out)) * gain
        return np.array([np.interp(t, ts, out[:, j]) for j in range(x.shape[0])]) * gain
    return f


def wobble(t, a, freq=3.0, decay=5.0):
    """Damped oscillation after time a."""
    if t <= a:
        return 0.0
    u = t - a
    return math.sin(u * freq * 2 * math.pi) * math.exp(-u * decay)


# ================================================================ grounding
class Hull:
    """A sparse cloud of the model's surface, to find where a pose meets
    the ground."""

    def __init__(self, m, skip=(), n=500):
        self.m = m
        rng = np.random.default_rng(3)
        P, W = [], []
        for S in m.sculpts:
            sh = S.shape()
            sf = Surf(sh)
            adds = [it for it in S.items if it[0] == "add"]
            pts = []
            per = max(6, n // max(1, len(adds)))
            k = np.arange(per) + 0.5
            zz = 1 - 2 * k / per
            a = k * 2.39996
            D = np.c_[np.sqrt(1 - zz ** 2) * np.cos(a), np.sqrt(1 - zz ** 2) * np.sin(a), zz]
            C = np.array([(s.lo + s.hi) / 2 for _, s, *_ in adds])
            C = C[sf.d(C) < 0]
            if len(C):
                pts.append(sf._march(np.repeat(C, per, 0), np.tile(D, (len(C), 1)), 0.45 * m.unit, 1, 24))
            if pts:
                q = np.vstack(pts)
                P.append(q); W.append(m.weights(q, S.weigh(q)))
        for part in m.parts:
            v = part.mesh.v
            if len(v) > 80:
                v = v[rng.choice(len(v), 80, replace=False)]
            P.append(v); W.append(m.weights(v, *part.W))
        self.P, self.W = np.vstack(P), np.vstack(W)
        self.dom = self.W.argmax(1)
        self.heads = np.array([b.head for b in m.bones])
        self.keep = ~np.isin(self.dom, [m.index[b] for b in skip])

    def posed(self, p):
        G, H = p.world()
        out = np.zeros_like(self.P)
        for i in np.nonzero(self.W.max(0) > 0.01)[0]:
            w = self.W[:, i]
            sel = w > 0.01
            out[sel] += w[sel, None] * ((self.P[sel] - self.heads[i]) @ G[i].T + H[i])
        return out

    def low(self, p, bones=None, q=0.0):
        z = self.posed(p)[:, 2]
        sel = self.keep if bones is None else np.isin(self.dom, [self.m.index[b] for b in bones])
        z = z[sel]
        return float(np.quantile(z, q)) if q else float(z.min())


def dangle(R, names, ch, gain=(1.0, 0.8, 0.6)):
    """Drive a chain of bones from channel `ch` (pitch, roll, yaw)."""
    R.base.setdefault(ch, V(0, 0, 0))

    def f(p, s):
        for i, n in enumerate(names):
            g = gain[min(i, len(gain) - 1)]
            p.rot(n, *(s[ch] * g))
    R.extra.append(f)


def settle(R, hull, s, bones=None, sink=0.01, keys_=("fR", "fL", "hR", "hL")):
    """Shift a lying state so that the given bones rest on the ground."""
    dz = -hull.low(R.solved(s), bones) - sink
    o = R.st(s)
    o["hp"] = o["hp"] + V(0, 0, dz)
    for k in keys_:
        if k[0] == "h" and o["w" + k[1]] < 0.5:
            continue
        o[k] = o[k] + V(0, 0, dz)
    return o


def rest_on(R, hull, s, ch, i, bones, lo, hi, sink=0.01):
    """Search channel ch[i] in lo..hi for the value that rests `bones` on
    the ground."""
    def err(v):
        o = R.st(s)
        o[ch][i] = v
        return abs(hull.low(R.solved(o), bones) + sink), v, o
    best = min((err(v) for v in np.linspace(lo, hi, 13)), key=lambda e: e[0])
    d = (hi - lo) / 24
    for _ in range(4):
        best = min([best, err(best[1] - d), err(best[1] + d)], key=lambda e: e[0])
        d /= 2
    return best[2]


def keep_up(R, hull, s, parts, floor=-0.01):
    """Lift the targets of limbs that would sink into the ground.
    parts: {channel: bones that ride with it}."""
    p = R.solved(s)
    Q = hull.posed(p)
    for ch, bones in parts.items():
        sel = np.isin(hull.dom, [R.m.index[b] for b in bones])
        dz = floor - Q[sel, 2].min()
        if dz > 0:
            s[ch] = s[ch] + V(0, 0, dz)
    return s


def lie(R, s, feet=None, hands=None):
    """Place feet and hands of a fallen body relative to where the hips and
    shoulders ended up. feet/hands: {side: (dx, dy, z)} in world axes,
    z absolute."""
    o = R.st(s)
    p = R.m.pose()
    R.body(p, o)
    for sd, (x, y, z) in (feet or {}).items():
        h = p.where("thigh." + sd)
        o["f" + sd] = V(h[0] + x, h[1] + y, z) - X(R.an, sd)
    for sd, (x, y, z) in (hands or {}).items():
        h = p.where("arm." + sd)
        o["h" + sd], o["w" + sd] = V(h[0] + x, h[1] + y, z), 1.0
    return o


def lag(R, fn, dur, probe, k=140.0, damp=10.0, loop=False):
    """Follow-through of a point carried by the body: fn(t) -> offset."""
    def drive(t):
        p = R.m.pose()
        R.body(p, fn(t))
        return p.where(*probe)
    return spring(drive, dur, k, damp, loop, n=int(dur * 60))


def gait(R, s, t, stride, duty=0.6, lift=0.08, width=0.0, ahead=0.0, yaw=8, **kw):
    """Set both feet for a walk cycle; returns the swing, 1 with the right
    foot forward."""
    for sd, ph in (("R", 0.0), ("L", 0.5)):
        y, z, pt = step(t + ph, stride, duty, lift, **kw)
        s["f" + sd] = V(width * sgn(sd), y + ahead, z)
        s["a" + sd] = V(pt, 0, -yaw * sgn(sd))
    return math.cos(2 * math.pi * t)


def swing(th, tilt=0.0, yaw=0.0, roll=0.0):
    """(haft, edge) for a chop in an upright plane. th=0 points forward,
    90 up, 180 back; the edge leads as th falls. tilt leans the plane's top
    toward +x, yaw turns it left, roll turns the edge about the haft."""
    a = math.radians(th)
    M = rotm(0, tilt, yaw)
    d, e = M @ V(0, math.cos(a), math.sin(a)), M @ V(0, math.sin(a), -math.cos(a))
    if roll:
        e = axis_angle(d, roll) @ e
    return d, e


def held(R, s, sd, pos, th, tilt=0.0, yaw=0.0, roll=0.0, **kw):
    d, e = swing(th, tilt, yaw, roll)
    return R.st(s, **{"h" + sd: pos, "d" + sd: d, "n" + sd: e}, **kw)


def out_from(R, s, sd, d, f=0.85):
    """World point at fraction f of the arm's reach from the shoulder of
    side sd (or from between the shoulders for 'C') along d."""
    p = R.m.pose()
    R.body(p, s)
    a = (p.where("arm.R") + p.where("arm.L")) / 2 if sd == "C" else p.where("arm." + sd)
    return a + norm(d) * (R.arm + np.linalg.norm(R.grip - R.wr)) * f


# ================================================================ orc kind
ORC = dict(base="#6a8426", dark="#36461a", light="#98a63a", warm="#9a7a30")


def orc_rig(m, k=1.0, wide=1.0, haft=(0.1, 1, 0.4)):
    """Skeleton shared by the orcs. k scales it, wide broadens it."""
    w = wide
    P = lambda x, y, z: V(x * w, y, z) * k
    sh = P(0.24, 0.04, 0.67)
    el = sh + norm((0.62, -0.12, -0.78)) * 0.19 * k
    wr = el + norm((0.42, 0.42, -0.80)) * 0.18 * k
    grip = wr + norm(wr - el) * 0.06 * k
    hc = P(0, 0.135, 0.80)
    hs = 1.12 * k
    R = Rig(m, hips=P(0, 0, 0.40), spine=P(0, 0.01, 0.49), chest=P(0, 0.03, 0.585), head=P(0, 0.08, 0.735), top=P(0, 0.12, 0.93),
            clav=P(0.07, 0.04, 0.675), sh=sh, el=el, wr=wr, grip=grip,
            hp=P(0.12, 0, 0.375), kn=P(0.145, 0.045, 0.225), an=P(0.155, -0.01, 0.085), toe=P(0.16, 0.13, 0.03),
            jaw=(hc + V(0, -0.02, -0.04) * hs, hc + V(0, 0.12, -0.11) * hs), haft=haft)
    R.hc, R.k, R.w, R.hs = hc, k, w, hs
    R.P = P
    R.Hd = lambda x, y, z: hc + V(x, y, z) * hs
    m.rig = R
    return R


def orc_skin(R, pal=ORC, extra=None):
    k, hc, hs = R.k, R.hc, R.hs
    base, dark, light, warm = pal["base"], pal["dark"], pal["light"], pal["warm"]
    w = R.w
    # painted creases that carve the muscles
    front = [[(0.0, 0.2, 0.66), (0.0, 0.2, 0.57)],
             [(0.01, 0.2, 0.565), (0.09 * w, 0.2, 0.555), (0.17 * w, 0.16, 0.59)],
             [(0.0, 0.2, 0.56), (0.0, 0.2, 0.45)],
             [(0.0, 0.2, 0.51), (0.07, 0.19, 0.515)],
             [(0.0, 0.2, 0.465), (0.07, 0.19, 0.47)]]
    back = [[(0.0, -0.13, 0.72), (0.0, -0.13, 0.48)], [(0.05, -0.14, 0.66), (0.12 * w, -0.14, 0.60), (0.16 * w, -0.12, 0.64)]]

    def col(t):
        p, n = t.p / k, t.n
        up = n[:, 2] * 0.5 + 0.5
        c = grad3(dark, base, light, 0.22 + 0.55 * up + (fbm(p, 6, 2, 4) - 0.5) * 0.55)
        ax = np.c_[np.abs(p[:, 0]), p[:, 1:]]
        q = (t.p - hc) / hs
        aq = np.c_[np.abs(q[:, 0]), q[:, 1:]]
        wm = spot(q, (0, 0.15, -0.01), (0.055, 0.05, 0.045)) * 0.8
        wm = wm + spot(ax, R.el / k, 0.1) * 0.5 + spot(ax, R.kn / k + V(0, 0.05, 0), 0.08) * 0.5
        wm = wm + spot(aq, (0.085, 0.09, -0.03), 0.05) * 0.45
        c = mix(c, warm, np.clip(wm, 0, 1) * 0.5)
        # creases, projected through depth
        fl = np.c_[ax[:, 0], np.full(len(ax), 0.2), ax[:, 2]]
        cr = strokes(fl, [[(x, 0.2, z) for x, _, z in l] for l in front], 0.011, 0.8) * (p[:, 1] > 0.08) * (np.abs(p[:, 0]) < 0.2)
        bl = np.c_[ax[:, 0], np.full(len(ax), -0.13), ax[:, 2]]
        cr = cr + strokes(bl, [[(x, -0.13, z) for x, _, z in l] for l in back], 0.012, 0.8) * (p[:, 1] < -0.05) * (np.abs(p[:, 0]) < 0.2)
        c = mix(c, rgb(dark) * 0.8, np.clip(cr, 0, 1) * 0.6)
        return extra(t, p, c) if extra else c
    return Mat(col, "skin", amount=0.3, scale=11, gloss=0.15)


def orc_body(R, skin, tris=1250):
    m, k, w, P = R.m, R.k, R.w, R.P
    S = m.sculpt(k=0.035 * k, tris=tris, blend=0.03 * k, name="body")
    tor = ["hips", "spine", "chest"]
    S.add(stack([(z * k, y * k, rx * w * k, ry * k) for z, y, rx, ry in
                 [(0.33, 0.0, 0.13, 0.10), (0.40, 0.005, 0.17, 0.13), (0.47, 0.02, 0.175, 0.14),
                  (0.56, 0.035, 0.205, 0.155), (0.65, 0.035, 0.235, 0.155), (0.715, 0.02, 0.20, 0.125)]], 2.7, 0.04 * k), tor, skin)
    S.add(ball(P(0, 0.105, 0.50), V(0.14 * w, 0.09, 0.105) * k), ["hips", "spine"], skin, k=0.04 * k)
    S.add(chunk(P(0.10, 0.14, 0.625), V(0.105 * w, 0.065, 0.07) * k, 3.0, rot=(-8, -8, -14)), "chest", skin, k=0.018 * k, sym=True)
    S.add(chunk(P(0.12, -0.06, 0.60), V(0.105 * w, 0.085, 0.115) * k, 2.6, rot=(0, 18, 0)), ["spine", "chest"], skin, k=0.03 * k, sym=True)
    S.sub(limb(P(0, -0.16, 0.50), P(0, -0.155, 0.70), 0.018 * k), k=0.03 * k)
    # traps heaped up around the head
    S.add(limb(P(0.05, 0.0, 0.765), P(0.21, 0.02, 0.705), 0.08 * k, 0.062 * k), {"chest": 0.6, "clav.R": 0.4}, skin, k=0.03 * k, sym=True)
    S.add(limb(P(0, 0.04, 0.68), P(0, 0.11, 0.79), 0.105 * k, 0.09 * k), {"chest": 0.5, "head": 0.5}, skin, k=0.03 * k)
    sh, el, wr = R.sh, R.el, R.wr
    ua = norm(el - sh)
    S.add(chunk(sh + V(0.012, 0, 0.0) * k + ua * 0.02 * k, V(0.102, 0.11, 0.11) * k, 2.5, rot=frame(-ua)), {"arm.R": 0.8, "clav.R": 0.2}, skin, k=0.025 * k, sym=True)
    S.add(limb(sh, el, 0.084 * k, 0.068 * k), ["arm.R", "fore.R"], skin, k=0.02 * k, sym=True)
    S.add(muscle(lerp(sh, el, 0.3) + V(0, 0.03, 0) * k, lerp(sh, el, 0.92) + V(0, 0.02, 0) * k, 0.052 * k, 0.072 * k, 0.048 * k), "arm.R", skin, k=0.015 * k, sym=True)
    S.add(muscle(lerp(sh, el, 0.25) + V(0, -0.035, 0) * k, lerp(sh, el, 0.9) + V(0, -0.02, 0) * k, 0.058 * k, 0.07 * k, 0.048 * k), "arm.R", skin, k=0.015 * k, sym=True)
    S.add(muscle(el, wr, 0.068 * k, 0.088 * k, 0.058 * k, at=0.35), ["arm.R", "fore.R"], skin, k=0.02 * k, sym=True)
    hp, kn, an = R.hp, R.kn, R.an
    S.add(muscle(hp + V(0, 0, 0.01), kn, 0.105 * k, 0.106 * k, 0.076 * k, at=0.4), ["thigh.R", "shin.R"], skin, k=0.03 * k, sym=True)
    S.add(limb(kn, lerp(kn, an, 0.55), 0.072 * k, 0.06 * k), ["thigh.R", "shin.R"], skin, k=0.02 * k, sym=True)
    R.S = S
    R.torso = Surf(only(S, lambda b: has(b, "hips", "spine", "chest")))
    return S


def orc_head(R, skin, tris=620, tusk=1.0, bone=None, eye_c="#f2b632", mouth="#40140f", scowl=1.0, ears=1.0, pal=ORC, gape=1.0, crown=0.0):
    m, k, hc = R.m, R.hs, R.hc
    bone = bone or BONE()
    H = R.Hd
    r3 = lambda x, y, z: V(x, y, z) * k
    S = m.sculpt(k=0.02 * k, tris=tris, blend=0.007 * k, res=0.0045 * k, texel=1.8, name="head")
    cran = union([chunk(H(0, -0.005, 0.025 + crown), r3(0.102, 0.112, 0.088), 2.6), chunk(H(0, 0.06, 0.045), r3(0.085, 0.06, 0.05), 2.6, rot=(-20, 0, 0))], 0.02 * k)
    S.add(cran, "head", skin)
    S.add(chunk(H(0, 0.05, -0.012), r3(0.098, 0.072, 0.058), 3.0), "head", skin)
    S.add(chunk(H(0.072, 0.078, -0.025), r3(0.036, 0.04, 0.026), 2.8, rot=(0, -15, -25)), "head", skin, k=0.012 * k, sym=True)
    S.add(chunk(H(0, 0.098, -0.045), r3(0.064, 0.042, 0.028), 3.0), "head", skin, k=0.015 * k)
    # brow
    S.add(chunk(H(0.047, 0.102, 0.04), r3(0.058, 0.038, 0.026), 3.2, rot=(18, -24 * scowl, -20)), "head", skin, k=0.012 * k, sym=True)
    S.add(ball(H(0, 0.105, 0.035), r3(0.025, 0.025, 0.022)), "head", skin, k=0.012 * k)
    # nose
    S.add(limb(H(0, 0.12, 0.025), H(0, 0.152, -0.014), 0.018 * k, 0.028 * k), "head", skin, k=0.01 * k)
    S.add(ball(H(0.03, 0.136, -0.022), r3(0.023, 0.022, 0.019)), "head", skin, k=0.008 * k, sym=True)
    # jaw
    S.add(chunk(H(0, 0.06, -0.108), r3(0.11, 0.098, 0.046), 3.8, taper=(1.12, 1.0)), "jaw", skin, k=0.012 * k)
    S.add(chunk(H(0, 0.13, -0.124), r3(0.066, 0.04, 0.036), 3.8, taper=(1.2, 1)), "jaw", skin, k=0.012 * k)
    S.add(chunk(H(0.085, 0.025, -0.075), r3(0.036, 0.055, 0.052), 3.0), {"jaw": 0.6, "head": 0.4}, skin, k=0.015 * k, sym=True)
    S.add(limb(H(0, 0.152, -0.092), H(0.068, 0.128, -0.088), 0.021 * k, 0.02 * k), "jaw", skin, k=0.01 * k, sym=True)
    # sockets
    S.sub(ball(H(0.046, 0.122, 0.01), r3(0.03, 0.03, 0.014), rot=(0, -20 * scowl, -15)), "#2e2e10", k=0.007 * k, sym=True)
    g = 0.011 * gape
    mo = union([chunk(H(0, 0.14, -0.07), r3(0.064, 0.06, g), 3.0),
                both(limb(H(0.05, 0.14, -0.07), H(0.074, 0.112, -0.088), 0.011 * k, 0.007 * k))])
    S.sub(mo, mouth, k=0.005 * k)
    S.paint(ball(H(0.017, 0.168, -0.036), r3(0.011, 0.02, 0.009)), "#2a2410", sym=True)
    lines = [[(0.01, 0.03), (0.014, 0.06)], [(0.04, -0.012), (0.062, -0.04), (0.075, -0.07)], [(0.0, -0.108), (0.03, -0.104)]]
    S.paint(lambda t: strokes(np.c_[np.abs(t.x - hc[0]), t.z - hc[2]] / k, lines, 0.006, 0.7) * ((t.y - hc[1]) / k > 0.08) * 0.55, rgb(pal["dark"]) * 0.8)

    for sd in "RL":
        c = X(H(0.046, 0.104, 0.011), sd)
        m.add(eye_mesh(c, 0.02 * k, X((0.25, 1, 0.0), sd), wide=1.35, tall=0.66, deep=0.6, n=8, tilt=-18 * sgn(sd) * scowl), "head",
              eye_mat(eye_c, "#1a0e04", 0.2, (0.1 * sgn(sd), -0.02), "#b0601a", glow=0.4, glint=False), ao=0.1, texel=2.5)
    tm = bone.but(pattern="grad", dark="#9a7848", light="#fff6dc", amount=0.8)
    m.add(thorn(H(0.052, 0.132, -0.1), H(0.06 + 0.008 * tusk, 0.15, -0.1 + 0.088 * tusk), 0.023 * k * (0.75 + 0.25 * tusk), 6, bend=r3(0.012, 0.02, 0), rows=4, pw=0.75), "jaw", tm, sym=True, texel=1.5)
    teeth(m, [H(x, 0.143 - abs(x) * 0.3, -0.083) for x in (-0.027, -0.004, 0.024)], (0, 0.15, 1), 0.012 * k, [0.022 * k, 0.017 * k, 0.024 * k], "jaw", bone)
    if ears:
        e = ears
        pts = [H(0.085, 0.0, -0.005), H(0.085 + 0.045 * e, -0.012, 0.008 * e), H(0.085 + 0.08 * e, -0.03, 0.04 * e), H(0.085 + 0.1 * e, -0.05, 0.08 * e)]
        em = ear_mesh(pts, [0.03 * k, 0.037 * k, 0.025 * k, 0.002], face=(0.5, 1, 0.1), th=0.012 * k, cup=0.35, rows=5)
        m.add(em, "head", ear_mat(pal["base"], "#8a5a30", pal["light"]), sym=True)
    m.point("mouth", "head", H(0, 0.17, -0.07))
    R.cran = Surf(union([cran, chunk(H(0, 0.05, -0.012), r3(0.098, 0.072, 0.058), 3.0),
                         both(chunk(H(0.047, 0.10, 0.04), r3(0.058, 0.038, 0.026), 3.0, rot=(18, -24 * scowl, -20)))], 0.02 * k).grown(0.004 * k))
    return S


def BONE():
    return Mat("#dcc496", "bone", dark="#a08058", light="#f6e8c8", amount=0.5)


def ear_mat(base, inner, light):
    def col(t):
        u = t.u
        inside = sstep(0.04, 0.14, u) * sstep(0.46, 0.36, u) * sstep(0.95, 0.6, t.v)
        c = mix(base, light, sstep(0.3, 1.0, t.v) * 0.6)
        return mix(c, mix(inner, rgb(inner) * 0.6, sstep(0.5, 0.0, t.v)), inside * 0.9)
    return Mat(col, "skin", amount=0.3, gloss=0.15)


def hand_mat(R, sd, r, pal, fingers=3):
    F, g = R.F[sd], R.G[sd]
    cr = fist_paint(F, g, r, (0, 0, 0), (1, 1, 1), fingers, sd)

    def col(t):
        up = t.n[:, 2] * 0.5 + 0.5
        c = grad3(pal["dark"], pal["base"], pal["light"], 0.25 + 0.5 * up)
        q = (t.p - g) @ F
        c = mix(c, pal["warm"], sstep(0.3, 0.9, q[:, 1] / r) * 0.3)
        return mix(c, rgb(pal["dark"]) * 0.7, cr(t)[:, 0])
    return Mat(col, "skin", amount=0.25, gloss=0.15)


def orc_fists(R, pal=ORC, r=0.072, sides="RL", fingers=3):
    r *= R.k
    R.fr = r
    for sd in sides:
        R.inhand(sd, fist_mesh(r, sd, fingers), hand_mat(R, sd, r, pal, fingers))


def boot(R, leather, dark, cuffm=None, s=1.0, top=0.6, n=8, L=1.0):
    """A heavy boot on each leg: one skin from the cuff round to the toe."""
    m, k = R.m, R.k * s
    kn, an = R.kn, R.an
    ax = norm(an - kn)
    t0 = lerp(kn, an, 1 - top)
    fx, fy = an[0], an[1]
    R.sole = (0.17 * k * L, 0.07 * k)
    # (centre, half width, half depth, tilt of the section from flat to upright)
    path = [(t0, 0.078, 0.078, 0), (lerp(t0, an, 0.55), 0.07, 0.072, 5), (V(fx, fy - 0.005 * k, 0.075 * k), 0.074, 0.08, 30),
            (V(fx, fy + 0.04 * k * L, 0.055 * k), 0.082, 0.062, 70), (V(fx, fy + 0.10 * k * L, 0.048 * k), 0.09, 0.052, 90),
            (V(fx, fy + 0.155 * k * L, 0.045 * k), 0.086, 0.048, 90), (V(fx, fy + 0.198 * k * L, 0.038 * k), 0.05, 0.03, 90)]
    rings = []
    for i, (c, rx, ry, a) in enumerate(path):
        a = math.radians(a)
        # section axis: forward when flat, up when upright
        d = V(0, math.cos(a), math.sin(a)) if i > 1 else norm(V(0, 1, 0) - ax * ax[1])
        q = sect(c, (1, 0, 0), d, rx * k, ry * k, n, 3.0 if i > 2 else 2.4, 180 / n)
        q[:, 2] = np.maximum(q[:, 2], 0.0)
        rings.append(q)
    rings = np.array(rings)
    mesh = loft(rings, True, False, True)

    def w(P):
        f = sstep(an[2] + 0.035 * k, an[2] - 0.025 * k, P[:, 2])
        f = np.maximum(f, sstep(fy + 0.05 * k, fy + 0.1 * k, P[:, 1]))
        return {"foot.R": f, "shin.R": 1 - f}
    z1 = lerp(t0, an, 0.6)[2]

    def over(t, c):
        x = np.abs(t.x) - fx
        c = mix(c, "#2a1c14", sstep(0.022 * k, 0.015 * k, t.z))
        # straps round the ankle and over the instep
        s1 = sstep(0.013 * k, 0.009 * k, np.abs(t.z - z1 - (t.y - fy) * 0.25))
        s2 = sstep(0.013 * k, 0.009 * k, np.abs((t.y - fy) - 0.075 * k * L + (t.z - 0.05 * k) * 0.5)) * (t.z > 0.02 * k)
        c = mix(c, dark, np.maximum(s1, s2) * 0.85)
        bk = (np.abs(x - 0.07 * k) < 0.02 * k) & (np.abs(t.z - z1) < 0.016 * k) & (np.abs(t.y - fy) < 0.018 * k)
        return mix(c, "#a89878", bk * 0.8)
    m.add(mesh, w, leather.but(over=over), sym=True)
    if cuffm is not None:
        m.add(cuff(t0 - ax * 0.01 * k, t0 + ax * 0.04 * k, 0.084 * k, 0.08 * k, n, prof=[(0, -0.02 * k), (0.2, 0.01 * k), (1, -0.004 * k)], side=(1, 0, 0)), "shin.R", cuffm, sym=True)
    return w


# ---------------------------------------------------------------- orc gear
def armor(base="#4c4744", dark="#242020", light="#9c9084", edge=0.12, rivets=(), metal=0.4, rr=0.05, aspect=1.0, rims="uv"):
    """Plate iron painted in uv: bright worn rim, dark groove inside it and
    rivets at the given (u, v) spots."""
    def over(t, c):
        c = c * (0.85 + 0.3 * fbm(t.p, 9, 2, 3))[:, None]
        eu, ev = np.minimum(t.u, 1 - t.u) * aspect, np.minimum(t.v, 1 - t.v)
        e = np.minimum(eu if "u" in rims else 9, ev if "v" in rims else 9)
        c = mix(c, dark, sstep(0.035, 0.0, np.abs(e - edge - 0.03)) * 0.8)
        c = mix(c, light, sstep(edge, edge * 0.6, e) * (0.55 + 0.4 * noise(t.p, 30)))
        for u, v in rivets:
            d = np.hypot((t.u - u) * aspect, t.v - v) / rr
            c = mix(c, dark, sstep(1.5, 1.1, d) * 0.8)
            c = mix(c, light, sstep(1.0, 0.7, d) * (0.6 + 0.4 * np.clip((t.v - v) / rr + 0.5, 0, 1)))
        return c
    return Mat(base, "metal", dark=dark, light=light, metal=metal, gloss=0.5, amount=0.55, over=over)


def shell_grid(c, F, fn, nu, nv):
    """Grid in a local frame: fn(u, v) -> local point."""
    return patch(fn, nu, nv) @ np.asarray(F).T + V(c)


def pauldron(R, sd, mat, r=0.15, tilt=30, spikes=None, under=None, bone=None, follow=0.7):
    """A squared, arched shoulder plate with a lame beneath."""
    m, k = R.m, sgn(sd)
    r *= R.k
    c = X(R.sh, sd) + V(0.015 * k, 0, 0.02) * R.k
    F = rotm(0, tilt * k, 0)
    if k < 0:
        F = F @ np.diag([-1, 1, 1])
    bone = bone or f"pauld.{sd}"
    if bone not in m.index:
        m.bone(bone, f"clav.{sd}", X(R.sh, sd), X(R.sh, sd) + V(0.1 * k, 0, 0))
        ua = X(norm(R.el - R.sh), sd)

        def ride(p, s, b=bone, a=f"arm.{sd}"):
            # follow the swing of the arm, not its twist, and less as it rises
            ax, ang = angle_of(between(ua, p.R[p.i(a)] @ ua))
            p.set(b, axis_angle(ax, follow * ang if ang < 60 else follow * 60 + (ang - 60) * follow * 0.6))
        R.extra.append(ride)

    def arch(sc=1.0, b0=-62, b1=72, span=100, off=(0, 0, 0), sq=0.65, dome_=0.8):
        def fn(u, v):
            # u runs front to back over the arch, v from the neck outward
            a = math.radians(lerp(-span, span, u))
            b = math.radians(lerp(b0, b1, v))
            f = lambda x: math.copysign(abs(x) ** sq, x)
            ca, sa = f(math.cos(a)), f(math.sin(a))
            rad = r * sc * lerp(1.0, math.cos(b), dome_ if b < 0.3 else 0.6) * (1 + 0.08 * max(0, (v - 0.7) / 0.3))
            return V(off) * r + V(math.sin(b) * r * sc * 1.05, sa * rad * 1.08, ca * rad * 0.95)
        return fn
    fn = arch()
    G = facing(shell_grid(c, F, fn, 8, 4), c)
    m.add(plate(G, 0.022 * R.k, back=False), bone, mat, texel=1.3)
    if under is not None:
        f2 = arch(0.95, 45, 95, 80, (0.16, 0, -0.22), dome_=0.6)
        G2 = facing(shell_grid(c, F, f2, 6, 2), c + F @ (V(0.16, 0, -0.22) * r))
        m.add(plate(G2, 0.014 * R.k, back=False), bone, under)
    if spikes is not None:
        ms = []
        for u, v, L in spikes[1]:
            q = V(fn(u, v))
            b = c + F @ q
            d = norm(F @ norm(q + V(0.2 * r, 0, 0.3 * r)))
            ms.append(thorn(b - d * 0.015, b + d * r * L, r * 0.17, 5, rows=3, bend=(0, 0, r * 0.05), pw=1))
        m.add(join(ms), bone, spikes[0])
    return c, F


def bracer(R, sd, mat, a=0.3, b=0.98, r0=0.09, r1=0.068, n=8, flare=0.012, guard=None):
    m, k = R.m, R.k
    el, wr = X(R.el, sd), X(R.wr, sd)
    A, B = lerp(el, wr, a), lerp(el, wr, b)
    prof = [(0, -0.02 * k), (0.08, flare * k), (0.92, flare * 0.6 * k), (1, -0.015 * k)]
    m.add(cuff(A, B, r0 * k, r1 * k, n, prof=prof, e=2.4), f"fore.{sd}", mat)
    if guard is not None:
        # plate over the back of the hand
        r = R.fr
        G = patch(lambda u, v: (r * (0.98 - 0.35 * (2 * u - 1) ** 2) + 0.004, lerp(-1.25, 0.45, v) * r, (2 * u - 1) * r * lerp(0.8, 1.0, v)), 3, 2)
        G = facing(G, (0, 0, 0))
        pm = plate(G, 0.012 * k, back=False)
        R.inhand(sd, pm if sd == "R" else pm.mirrored(), guard)


def skull_buckle(m, c, r, bone, look=(0, 1, 0)):
    """A small skull facing along `look`, its sockets painted in."""
    c = V(c)
    F = basis((0, 0, 1), look)
    # local: y forward, z up
    rows = [(-1.0, 0.42, 0.3, 0.25), (-0.6, 0.56, 0.42, 0.22), (-0.25, 0.86, 0.62, 0.12), (0.3, 0.95, 0.75, 0.0), (0.8, 0.66, 0.56, -0.06), (1.02, 0.05, 0.05, -0.08)]
    rings = [sect((0, o * r, z * r), (1, 0, 0), (0, 1, 0), rx * r, ry * r, 8, 2.6, 22.5) for z, rx, ry, o in rows]
    mesh = loft(rings, True, True, False)

    def col(t):
        q = ((t.p - c) @ F) / r
        x, y, z = np.abs(q[:, 0]), q[:, 1], q[:, 2]
        col_ = grad3("#a88a5c", "#d8c090", "#f4e6c4", (z + 1) / 2)
        fr = sstep(0.1, 0.3, y)
        sock = sstep(0.3, 0.22, np.hypot((x - 0.38) * 1.0, (z + 0.08 + (x - 0.38) * 0.4) * 1.1)) * fr
        nose = sstep(0.16, 0.1, np.hypot(x * 1.3, (z + 0.45) * 0.8)) * fr
        tth = ((z < -0.68) & (z > -0.95) & ((q[:, 0] * 5.5) % 1 < 0.3)) * fr
        gum = sstep(0.05, 0.02, np.abs(z + 0.68)) * fr
        return mix(col_, "#24160e", np.clip(sock + nose + tth * 0.8 + gum * 0.8, 0, 1))
    m.add(mesh.xf(F, c), bone, Mat(col, "bone", amount=0.3), texel=2.5)


def kilt(R, top, length, mat, mat2=None, n=8, flare=0.03, seed=2, nu=6, nv=2, under=None, follow=1.1, jag=0.45):
    """Overlapping ragged panels round the hips. Each hangs from its own
    bone, which the thighs push aside."""
    m, k, S = R.m, R.k, R.torso
    g = np.random.default_rng(seed)
    c = V(0, 0.01 * k, top)
    names = []
    low = Surf(only(R.S, lambda b: has(b, "hips", "spine", "thigh")))
    dirn = lambda a: V(math.sin(a), math.cos(a), 0)

    def reach_(a, z):
        cc = V(0, c[1], z)
        return np.linalg.norm((low.hit(cc + dirn(a) * 0.5, -dirn(a), 0.5)[0] - cc)[:2])
    for i in range(n):
        a = 2 * math.pi * i / n
        half = math.pi / n * 1.3
        d = dirn(a)
        L = length * (1.15 if i == 0 else 1.05 if i == n // 2 else g.uniform(0.85, 1.0))
        lift = (0.014 if i % 2 == 0 else 0.0) * k
        T, Bt = [], []
        for u in np.linspace(0, 1, nu + 1):
            aa = a + (u * 2 - 1) * half
            dd = dirn(aa)
            tp = S.out(c, dd, 0.5)[0] + dd * (0.002 + lift * 0.6)
            rad = np.linalg.norm((tp - c)[:2])
            rad2 = max(rad + flare * k, max(reach_(aa, top - L * f) for f in (0.4, 0.7)) + 0.018 * k) + lift
            T.append(tp); Bt.append(V(0, c[1], top - L) + dd * rad2)
        hem = rag(nu + 1, jag, seed * 10 + i)
        hem[0], hem[-1] = min(hem[0], 0.75), min(hem[-1], 0.7)
        get = lambda A: (lambda u: A[int(round(u * nu))])
        mesh = outward(panel(get(T), get(Bt), nu, nv, hem, fold=0.01 * k, folds=2, bulge=d * 0.012 * k, seed=i), (0, c[1], top - L / 2))
        lay = under is not None and i % 2 == 0
        if lay:
            hem2 = rag(nu + 1, jag, seed * 31 + i)
            T2 = [tp + d * 0.012 * k + V(0, 0, 0.005) for tp in T]
            B2 = [lerp(tp, bt, 0.62) + d * 0.03 * k for tp, bt in zip(T, Bt)]
            m2 = outward(panel(get(T2), get(B2), nu, 1, hem2, seed=i + 3), (0, c[1], top - L / 2))
        nm = f"kilt{i}"
        root = T[nu // 2]
        m.bone(nm, "hips", root, root + V(0, 0, -L))
        names.append((nm, d, L, mesh.v[mesh.v[:, 2] < top - L * 0.3] - root))
        w = hang_w(top, L, [nm], hold=0.05)
        m.add(mesh, w, mat if (mat2 is None or i % 2 == 0) else mat2)
        if lay:
            m.add(m2, w, under)
    R.base["kz"] = 0.0      # extra flare in degrees
    R.base["ks"] = V(0, 0)  # swing toward (x, y) in degrees
    R.base["kf"] = 1.0      # how much the thighs drive the panels

    def drive(p, s):
        G_, H_ = p.world(p.i("hips"))
        Gh, hw = G_[1], H_[1]
        legs = {sd: (Gh.T @ (p.where("shin." + sd) - p.where("thigh." + sd)), X(R.kn - R.hp, sd)) for sd in "RL"}
        for nm, d, L, hemv in names:
            push = 0.0
            for sd in "RL":
                v, v0 = legs[sd]
                side = clamp(0.5 + d[0] * sgn(sd) * 2.0)
                if abs(d[0]) < 0.2:
                    side = 0.85
                a1 = math.asin(clamp(norm(v) @ d, -1, 1)); a0 = math.asin(clamp(norm(v0) @ d, -1, 1))
                push = max(push, math.degrees(a1 - a0) * side)
            ang = 70 * math.tanh(push * follow * s["kf"] / 70) + s["kz"]
            ax = np.cross(V(0, 0, -1), d)
            sw = rotm(-s["ks"][1], -s["ks"][0], 0)
            M = sw @ axis_angle(ax, ang)
            # fold out of the way rather than sink into the ground
            root = hw + Gh @ (m.at(nm) - R.hips)
            if root[2] < L * 1.5:
                M = clear_ground(Gh, root[2], hemv, lambda a: sw @ axis_angle(ax, ang + a))
            p.set(nm, M)
    R.extra.append(drive)
    return names


def clear_ground(G, z, pts, turn, floor=0.012, way=-1):
    """The least extra turn of a hanging panel that keeps its points above
    the ground. turn(deg) -> local rotation; way is the side it folds to."""
    low = lambda a: z + (pts @ (G @ turn(a))[2]).min()
    l0 = low(0)
    if l0 >= floor:
        return turn(0)
    best, a0 = (l0, 0.0), 0.0
    for i in range(1, 13):
        a = way * 10.0 * i
        l = low(a)
        if l >= floor:
            for _ in range(5):
                mid = (a + a0) / 2
                a, a0 = (mid, a0) if low(mid) >= floor else (a, mid)
            return turn(a)
        if l > best[0]:
            best = (l, a)
        a0 = a
    return turn(best[1])


def shag(top, mid, bot, dark="#2a100a", strands=9, seed=0):
    """Shaggy hide or fur cloth for panels: strands run down v."""
    def col(t):
        q = np.c_[t.u * strands, t.v * 1.5, np.full(len(t.u), seed * 3.1)]
        s = noise(q, 1.0, seed)
        s2 = noise(q * [2.3, 1.5, 1], 1.0, seed + 4)
        c = grad3(top, mid, bot, t.v * 1.1 + (s - 0.5) * 0.3)
        c = c * (0.72 + 0.5 * s * (0.6 + 0.4 * s2))[:, None]
        e = np.minimum(t.u, 1 - t.u)
        return mix(c, dark, sstep(0.12, 0.0, e) * 0.5)
    return Mat(col, "cloth", amount=0.3)


def harness(R, mat, w=0.03, buckle=None, cross=True, z=0.585):
    """Crossed straps over chest and back."""
    m, k, S = R.m, R.k, R.torso
    c = V(0, 0.03 * k, z * k)
    wts = skin_w(R.S)
    out = []
    for i, sx in enumerate((1, -1) if cross else (1,)):
        nrm = norm((0.75 * sx, 0.0, 0.66))
        mesh, P, N = loop_strap(S, c + V(0, 0, 0.0), nrm, w * k, 0.012 * k, 16, lift=0.004 + 0.008 * i, side=(0, 1, 0), cheap=True, sharp=None)
        m.add(mesh, wts, mat, texel=1.2)
        out.append((P, N))
    if buckle is not None:
        P, N = out[-1]
        j = int(np.argmax(P[:, 1]))
        F = basis(N[j], (0.66, 0, -0.75))
        m.add(buckle_mesh(0.036 * k, 0.03 * k, 0.012 * k).xf(F, P[j] + N[j] * 0.012 * k), wts, buckle)
    return out


def buckle_mesh(w, h, t=0.01):
    """A square frame in the xy plane facing +z."""
    o = np.array([(-w, -h), (w, -h), (w, h), (-w, h)])
    i = o * [0.62, 0.55]
    ring3 = lambda q, z: np.c_[q, np.full(4, z)]
    R = [ring3(o, -t), ring3(o, t * 0.6), ring3(i, t * 0.6), ring3(i, -t * 0.5)]
    g = grid(R, True).flat()
    return join([g, block((0, 0, t * 0.3), (w * 0.7, h * 0.14, t * 0.4))])


def girth(R, z, h, mat, th=0.018, n=14, sag=0.02):
    """A broad belt, dipping at the front."""
    k = R.k
    c = V(0, 0.01 * k, z)
    # side=(1,0,0): u=0.25 is the front
    mesh = band(R.torso, c, (0, 0, 1), h * k, th * k, n, sag=lambda u: -sag * k * max(0, math.sin(u * 2 * math.pi)) ** 2, even=0.5)
    R.m.add(mesh, "hips", mat, texel=1.2)
    return R.torso.from_(c + V(0, 0, -sag * k), (0, 1, 0), th * k)


def kneecop(R, mat, s=1.0):
    k = R.k * s
    c = R.kn + V(0.005, 0.062 * R.k, 0.0)
    F = basis((0.15, 1, 0.1), (0, 0, 1))
    o = np.array([(0, 1.0), (-0.8, 0.55), (-0.85, -0.3), (0, -1.0), (0.85, -0.3), (0.8, 0.55)])[::-1] * 0.07 * k
    rings = [np.c_[o * sc, np.full(6, z * k)] for sc, z in ((1.0, -0.02), (1.0, 0.005), (0.6, 0.035), (0.08, 0.048))]
    u = np.array([[(q[0] / (0.14 * k) + 0.5, q[1] / (0.14 * k) + 0.5) for q in r] for r in rings])
    R.m.add(loft(rings, True, uv=u, sharp=40).xf(F, c), "shin.R", mat, sym=True)


def cheek_straps(R, mat, z=0.05, L=0.13):
    """Leather flaps hanging from the headgear before the ears."""
    k, H = R.hs, R.Hd
    pts = [H(0.1, 0.04, z), H(0.112, 0.045, z - L * 0.45), H(0.124, 0.05, z - L)]
    N = [norm((1, 0.35, 0))] * 3
    R.m.add(ribbon(pts, N, np.array([0.02, 0.02, 0.013]) * k, 0.01 * k, sink=0.004), "head", mat, sym=True)


def wrapped(base="#5a3a24", dark="#2a1a12", light="#8a6040", f=40, loc=None):
    """Leather wound round a haft (in the haft's own frame)."""
    def col(t):
        q = loc(t) if loc else t.p
        a = np.arctan2(q[:, 1], q[:, 0]) / (2 * np.pi)
        u = (q[:, 2] * f + a) % 1
        return grad3(dark, base, light, np.sin(u * np.pi) ** 0.7 * 0.85)
    return Mat(col, "leather", amount=0.3, gloss=0.15)


def wood(loc, base="#6a4a30", dark="#3a2618", light="#94704a", scale=30, **kw):
    """Wood whose grain runs along the local z of a prop."""
    def col(t):
        q = loc(t)
        s = q * [1, 1, 0.12]
        w = fbm(s, scale, 2, 5)
        g = np.sin(w * 30) * 0.5 + 0.5
        return grad3(dark, base, light, 0.25 + 0.5 * g * 0.6 + (fbm(s, scale * 0.4, 2, 9) - 0.5) * 0.9)
    return Mat(col, "wood", pattern="none", **kw)


# ================================================================ clubs and more
def club_mesh(prof, n=8, lump=0.08, seed=1):
    """A knobbly club along +z from [(radius, z), ...]. uv: u around, v along;
    the cut end has v > 1."""
    g = np.random.default_rng(seed)
    z0, z1 = prof[0][1], prof[-1][1]
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    wob = g.uniform(-1, 1, n)
    R, U = [], []
    for i, (r, z) in enumerate(prof):
        v = (z - z0) / (z1 - z0)
        rr = r * (1 + lump * v * (wob * 0.7 + g.uniform(-1, 1, n) * 0.5))
        R.append(np.c_[np.cos(a) * rr, np.sin(a) * rr, np.full(n, z)])
        U.append(np.c_[np.arange(n) / n, np.full(n, v)])
    body = grid(R, True, True, False, uv=np.array(U))
    top = np.array(R[-1])
    r1 = prof[-1][0]
    inner = top * [0.6, 0.6, 1] + [0, 0, r1 * 0.12]
    vs = np.vstack([top, inner, [[0, 0, z1 + r1 * 0.16]]])
    uv = np.c_[vs[:, 0] / r1 * 0.5 + 0.5, 2 + vs[:, 1] / r1 * 0.5]
    F = []
    for i in range(n):
        j = (i + 1) % n
        F += [(i, j, j + n), (i, j + n, i + n), (i + n, j + n, 2 * n)]
    return join([body, Mesh(vs, F, None, uv)])


def club_mat(loc, base="#6e4c30", dark="#3a2618", light="#9a7450", end="#a07c54", wrap=None, scale=26):
    """Bark along the club and growth rings on its cut end. wrap=(z0, z1, colour)."""
    wd = wood(loc, base, dark, light, scale).color

    def col(t):
        q = loc(t)
        c = wd(t)
        e = t.v > 1.2
        if e.any():
            d = np.hypot(t.u - 0.5, t.v - 2) * 2
            ring_ = np.sin(d * 22 + noise(q, 30) * 3) * 0.5 + 0.5
            ec = mix(end, dark, ring_ * 0.45 + sstep(0.75, 0.95, d) * 0.6)
            c = np.where(e[:, None], ec, c)
        if wrap:
            z0, z1, wc = wrap
            a = np.arctan2(q[:, 1], q[:, 0]) / (2 * np.pi)
            u = (q[:, 2] * 30 + a) % 1
            w = grad3(rgb(wc) * 0.5, wc, rgb(wc) * 1.35, np.sin(u * np.pi) * 0.8)
            c = np.where(((q[:, 2] > z0) & (q[:, 2] < z1))[:, None], w, c)
        return c
    return Mat(col, "wood", pattern="none")


def knobs(spots, r, h=None, n=5):
    """Studs round a club: spots = [(angle deg, z, radius at z)]."""
    out = []
    for a, z, rad in spots:
        d = V(math.cos(math.radians(a)), math.sin(math.radians(a)), 0)
        out.append(stud(d * rad * 0.92 + V(0, 0, z), d, r, h or r, n))
    return join(out)


def limb_w(a, b, names):
    """Weights spread evenly along the line a -> b over `names`."""
    a, b = V(a), V(b)
    ab = b - a

    def w(P):
        x = np.clip((P - a) @ ab / (ab @ ab), 0, 1) * (len(names) - 1)
        return {n: np.clip(1 - np.abs(x - i), 0, 1) for i, n in enumerate(names)}
    return w


def crescent(x, y, r, cut, off):
    """Signed distance (inside < 0) of a crescent opening toward +y."""
    return np.maximum(np.hypot(x, y) - r, cut - np.hypot(x, y - off))


def curved(fn, nu, nv, th, uvf=None):
    """Front, back and rim of a curved board. fn(u, v) -> (x, y, z) with the
    front toward +y. Returns (front, rest)."""
    G = patch(fn, nu, nv)
    U = np.array([[uvf(u, v) if uvf else (u, v) for u in np.linspace(0, 1, nu + 1)] for v in np.linspace(0, 1, nv + 1)])
    g = grid(G, False, uv=U)
    if g.normals()[:, 1].mean() < 0:
        G, U = G[:, ::-1].copy(), U[:, ::-1].copy()
        g = grid(G, False, uv=U)
    full = plate(G, th, uv=U)
    nf = len(g.f)
    # split off everything behind the front
    rest = Mesh(full.v, full.f[nf:], full.n, full.uv)
    used = np.unique(rest.f)
    remap = np.zeros(len(full.v), int); remap[used] = np.arange(len(used))
    return g, Mesh(full.v[used], remap[rest.f], full.n[used], full.uv[used])


def rock(c, r, seed=0, cuts=7, depth=0.82, k=0.012, rot=None, e=2.6):
    """A chiselled lump: a rounded block shaved by random planes."""
    g = np.random.default_rng(seed)
    c, r = V(c), np.broadcast_to(V(r), (3,)).copy()
    s = chunk(c, r, e, rot)
    R = np.eye(3) if rot is None else M3(rot)
    for i in range(cuts):
        z = 1 - 2 * (i + 0.5) / cuts
        a = i * 2.4 + g.uniform(0, 1)
        n = norm(V(math.sqrt(1 - z * z) * math.cos(a), math.sqrt(1 - z * z) * math.sin(a), z) + g.uniform(-0.2, 0.2, 3))
        p = c + R @ (n * r * (depth + g.uniform(-0.05, 0.08)))
        s = s.clip(plane(p, R @ norm(n / r * r.mean())), k)
    return s


def glyph(S, c, nrm, up, size, strokes_, w=0.008, lift=0.006):
    """Glowing strokes laid on a surface. strokes_ are polylines in -1..1."""
    c, nrm = V(c), norm(nrm)
    F = basis(nrm, up)
    # seen from outside, +x of the drawing runs to the viewer's right
    out = []
    for st in strokes_:
        st = np.asarray(st, float)
        pts = []
        for a, b in zip(st, st[1:]):
            n = max(1, int(np.linalg.norm(b - a) * size / 0.03))
            pts += [lerp(a, b, i / n) for i in range(n)]
        pts.append(st[-1])
        G = np.array([c + F @ V(x * size, y * size, 0) for x, y in pts])
        P = S.hit(G + nrm * 0.2, -nrm, 0.4)
        N = norm(S.n(P, 0.01) + nrm)
        T = norm(np.gradient(P, axis=0))
        B = norm(np.cross(T, N))
        ww = np.full(len(P), w)
        ww[0] *= 0.6; ww[-1] *= 0.6
        R = np.stack([P - B * ww[:, None] + N * lift, P + B * ww[:, None] + N * lift], 1)
        out.append(outward(grid(R, False), c - nrm * 0.3))
    return join(out)


def circle2(r, n=8, cx=0, cy=0, a0=0, a1=360):
    return [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))) for a in np.linspace(a0, a1, n + 1)]
