"""Geometry for creature models: signed distance sculpts and built meshes.

Model space: +x is the creature's right, +y is forward, +z is up. The ground
is z = 0. Units are free; the game scales each model to its height on screen.
"""
import math
import numpy as np


def V(*a):
    return np.array(a[0] if len(a) == 1 else a, dtype=np.float64)


def norm(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def lerp(a, b, t):
    return a + (b - a) * t


def sstep(a, b, x):
    t = np.clip((np.asarray(x, dtype=np.float64) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def rotm(pitch=0.0, roll=0.0, yaw=0.0):
    """Rotation in degrees. pitch > 0 tips the top forward (nose down),
    roll > 0 tips the top toward +x, yaw > 0 turns the nose toward -x."""
    p, r, y = (math.radians(a) for a in (pitch, roll, yaw))
    cp, sp, cr, sr, cy, sy = math.cos(p), math.sin(p), math.cos(r), math.sin(r), math.cos(y), math.sin(y)
    X = np.array([[1, 0, 0], [0, cp, sp], [0, -sp, cp]])
    Y = np.array([[cr, 0, sr], [0, 1, 0], [-sr, 0, cr]])
    Z = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    return Z @ X @ Y


def axis_angle(axis, deg):
    a = norm(axis)
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) * c + s * K + (1 - c) * np.outer(a, a)


def between(a, b):
    """Shortest rotation taking direction a to direction b."""
    a, b = norm(a), norm(b)
    c = float(np.dot(a, b))
    if c > 0.999999:
        return np.eye(3)
    if c < -0.999999:
        o = np.cross(a, [1, 0, 0])
        if np.linalg.norm(o) < 1e-4:
            o = np.cross(a, [0, 1, 0])
        return axis_angle(o, 180)
    k = np.cross(a, b)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def frame(z, x=None):
    """Matrix whose columns are a frame with its z along `z`."""
    z = norm(z)
    if x is None:
        x = [1, 0, 0] if abs(z[0]) < 0.9 else [0, 1, 0]
    x = np.asarray(x, float)
    x = x - z * np.dot(x, z)
    if np.linalg.norm(x) < 1e-6:
        x = np.cross(z, [0, 1, 0])
    x = norm(x)
    return np.stack([x, np.cross(z, x), z], axis=1)


def mirror(p):
    p = V(p)
    p[0] = -p[0]
    return p


def spline(pts, n=12):
    """Catmull-Rom curve through points, n samples in all."""
    P = np.asarray(pts, float)
    if len(P) < 3:
        return np.array([lerp(P[0], P[-1], t) for t in np.linspace(0, 1, n)])
    E = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for u in np.linspace(0, len(P) - 1, n):
        i = min(int(u), len(P) - 2)
        t = u - i
        a, b, c, d = E[i], E[i + 1], E[i + 2], E[i + 3]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out)


def ramp(vals, n):
    """Resample a list of values (or tuples) to n."""
    vals = np.asarray(vals, float)
    if vals.ndim == 0:
        return np.full(n, float(vals))
    u = np.linspace(0, len(vals) - 1, n)
    if vals.ndim == 1:
        return np.interp(u, np.arange(len(vals)), vals)
    return np.stack([np.interp(u, np.arange(len(vals)), vals[:, k]) for k in range(vals.shape[1])], 1)


# ---------------------------------------------------------------- distance shapes
class Shape:
    """A signed distance function with bounds."""

    def __init__(self, f, lo, hi):
        self.f, self.lo, self.hi = f, V(lo), V(hi)

    def __call__(self, P):
        return self.f(P)

    def moved(self, d):
        d = V(d)
        return Shape(lambda P: self.f(P - d), self.lo + d, self.hi + d)

    def grown(self, r):
        return Shape(lambda P: self.f(P) - r, self.lo - r, self.hi + r)

    def shell(self, t):
        return Shape(lambda P: np.abs(self.f(P)) - t, self.lo - t, self.hi + t)

    def cut(self, other, k=0.0):
        return Shape(lambda P: smax(self.f(P), -other.f(P), k), self.lo, self.hi)

    def clip(self, other, k=0.0):
        return Shape(lambda P: smax(self.f(P), other.f(P), k), np.maximum(self.lo, other.lo), np.minimum(self.hi, other.hi))

    def __or__(self, o):
        return union([self, o])

    def __sub__(self, o):
        return self.cut(o)

    def __and__(self, o):
        return self.clip(o)


def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


def union(shapes, k=0.0):
    shapes = list(shapes)

    def f(P):
        d = shapes[0].f(P)
        for s in shapes[1:]:
            d = smin(d, s.f(P), k)
        return d
    return Shape(f, np.min([s.lo for s in shapes], 0), np.max([s.hi for s in shapes], 0))


def _R(rot):
    if rot is None:
        return None
    rot = np.asarray(rot, float)
    return rot if rot.shape == (3, 3) else rotm(*rot)


def ball(c, r, rot=None):
    """Ellipsoid. r is a radius or (rx, ry, rz)."""
    c = V(c)
    R = _R(rot)
    if np.ndim(r) == 0:
        return Shape(lambda P: np.linalg.norm(P - c, axis=1) - r, c - r, c + r)
    r = V(r)

    def f(P):
        q = P - c
        if R is not None:
            q = q @ R
        k0 = np.linalg.norm(q / r, axis=1)
        k1 = np.linalg.norm(q / (r * r), axis=1)
        return k0 * (k0 - 1) / np.maximum(k1, 1e-9)
    e = np.abs(R) @ r if R is not None else r
    return Shape(f, c - e, c + e)


def limb(a, b, ra, rb=None, flat=1.0, side=None):
    """Tapered capsule from a to b. `flat` squashes it across `side`."""
    a, b = V(a), V(b)
    rb = ra if rb is None else rb
    ab = b - a
    L = np.linalg.norm(ab)
    m = max(ra, rb)
    if L < 1e-9:
        return ball(a, m)
    if flat != 1.0:
        F = frame(ab, side if side is not None else [1, 0, 0])
        S = np.array([1 / flat, 1, 1])

        def g(P):
            q = ((P - a) @ F) * S
            t = np.clip(q[:, 2] / L, 0, 1)
            q = q - np.outer(t * L, [0, 0, 1])
            return (np.linalg.norm(q, axis=1) - (ra + (rb - ra) * t)) * min(1, flat)
        return Shape(g, np.minimum(a, b) - m * max(1, flat), np.maximum(a, b) + m * max(1, flat))

    def f(P):
        q = P - a
        t = np.clip(q @ ab / (L * L), 0, 1)
        return np.linalg.norm(q - t[:, None] * ab, axis=1) - (ra + (rb - ra) * t)
    return Shape(f, np.minimum(a, b) - m, np.maximum(a, b) + m)


def chain(pts, radii, n=None, **kw):
    """A smooth tapered tube through points."""
    n = n or max(6, len(pts) * 4)
    C = spline(pts, n)
    r = ramp(radii, n)
    return union([limb(C[i], C[i + 1], r[i], r[i + 1], **kw) for i in range(n - 1)])


def box(c, half, r=0.0, rot=None):
    c, h = V(c), V(half)
    R = _R(rot)
    r = min(r, h.min())

    def f(P):
        q = P - c
        if R is not None:
            q = q @ R
        q = np.abs(q) - (h - r)
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r
    e = np.abs(R) @ h if R is not None else h
    return Shape(f, c - e, c + e)


def cyl(a, b, ra, rb=None, r=0.0):
    """Flat-ended tapered cylinder."""
    a, b = V(a), V(b)
    rb = ra if rb is None else rb
    F = frame(b - a)
    L = np.linalg.norm(b - a)
    m = max(ra, rb)

    def f(P):
        q = (P - a) @ F
        t = np.clip(q[:, 2] / L, 0, 1)
        d1 = np.hypot(q[:, 0], q[:, 1]) - (ra + (rb - ra) * t) + r
        d2 = np.abs(q[:, 2] - L / 2) - L / 2 + r
        return np.minimum(np.maximum(d1, d2), 0) + np.hypot(np.maximum(d1, 0), np.maximum(d2, 0)) - r
    return Shape(f, np.minimum(a, b) - m, np.maximum(a, b) + m)


def torus(c, R, r, axis=(0, 0, 1), squash=1.0):
    c = V(c)
    F = frame(axis)

    def f(P):
        q = (P - c) @ F
        return np.hypot(np.hypot(q[:, 0], q[:, 1] / squash) - R, q[:, 2]) - r
    e = R / min(1, squash) * max(1, squash) + r
    return Shape(f, c - e, c + e)


def plane(p, n):
    """Half space behind the plane through p with outward normal n."""
    p, n = V(p), norm(n)
    return Shape(lambda P: (P - p) @ n, [-1e3] * 3, [1e3] * 3)


# ---------------------------------------------------------------- meshes
class Mesh:
    """Triangles with optional per-vertex normals and a local coordinate
    `uv` (u around, v along) that materials may paint with."""

    def __init__(self, v, f, n=None, uv=None):
        self.v = np.asarray(v, float).reshape(-1, 3)
        self.f = np.asarray(f, np.int64).reshape(-1, 3)
        self.n = None if n is None else np.asarray(n, float)
        self.uv = np.zeros((len(self.v), 2)) if uv is None else np.asarray(uv, float)

    def copy(self):
        return Mesh(self.v.copy(), self.f.copy(), None if self.n is None else self.n.copy(), self.uv.copy())

    def xf(self, M=None, t=(0, 0, 0), s=1.0):
        """Scale, then rotate by M (matrix or (pitch, roll, yaw)), then move."""
        R = _R(M)
        R = np.eye(3) if R is None else R
        s = np.broadcast_to(np.asarray(s, float), (3,))
        o = self.copy()
        o.v = (self.v * s) @ R.T + V(t)
        if self.n is not None:
            o.n = norm((self.n / s) @ R.T)
        if np.linalg.det(R) * np.prod(s) < 0:
            o.f = o.f[:, ::-1].copy()
        return o

    def at(self, t, rot=None, s=1.0):
        return self.xf(rot, t, s)

    def along(self, a, b, side=None):
        """Place a mesh built along +z from 0 so that it runs from a toward b."""
        return self.xf(frame(V(b) - V(a), side), a)

    def mirrored(self):
        return self.xf(None, (0, 0, 0), (-1, 1, 1))

    def warp(self, fn):
        o = self.copy()
        o.v = np.asarray(fn(o.v.copy()), float)
        o.n = None
        return o

    def __add__(self, o):
        return join([self, o])

    def normals(self):
        if self.n is None:
            self.n = vnormals(self.v, self.f)
        return self.n

    def flat(self):
        """Unshared vertices with face normals."""
        v = self.v[self.f].reshape(-1, 3)
        t = v.reshape(-1, 3, 3)
        n = np.repeat(norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])), 3, 0)
        return Mesh(v, np.arange(len(v)).reshape(-1, 3), n, self.uv[self.f].reshape(-1, 2))

    def sharp(self, deg=50):
        """Split normals across edges sharper than `deg`."""
        t = self.v[self.f]
        fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        fu = norm(fn)
        key = weld_ids(self.v)
        faces = {}
        for i, tri in enumerate(key[self.f]):
            for k in tri:
                faces.setdefault(k, []).append(i)
        c = math.cos(math.radians(deg))
        V_, N_, U_, F_ = [], [], [], np.zeros_like(self.f)
        seen = {}
        for i, tri in enumerate(self.f):
            for j, vi in enumerate(tri):
                near = [g for g in faces[key[vi]] if fu[g] @ fu[i] > c]
                n = norm(fn[near].sum(0))
                k = (vi, *np.round(n, 2))
                if k not in seen:
                    seen[k] = len(V_)
                    V_.append(self.v[vi]); N_.append(n); U_.append(self.uv[vi])
                F_[i, j] = seen[k]
        return Mesh(V_, F_, N_, U_)


def weld_ids(v, eps=1e-5):
    q = np.round(np.asarray(v) / eps).astype(np.int64)
    _, inv = np.unique(q, axis=0, return_inverse=True)
    return inv.reshape(-1)


def vnormals(v, f):
    ids = weld_ids(v)
    t = v[f]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    acc = np.zeros((ids.max() + 1 if len(ids) else 0, 3))
    for j in range(3):
        np.add.at(acc, ids[f[:, j]], fn)
    return norm(acc[ids])


def join(ms):
    ms = [m for m in ms if m is not None]
    off, F = 0, []
    for m in ms:
        F.append(m.f + off)
        off += len(m.v)
    n = np.vstack([m.normals() for m in ms])
    return Mesh(np.vstack([m.v for m in ms]), np.vstack(F), n, np.vstack([m.uv for m in ms]))


def grid(P, wrap=True, cap0=False, cap1=False, uv=None):
    """Surface through rings P[rows, cols, 3]. Columns run counter-clockwise
    seen from the last row, so faces point outward."""
    P = np.asarray(P, float)
    R, C, _ = P.shape
    if uv is None:
        u, w = np.meshgrid(np.linspace(0, 1, C + (1 if wrap else 0))[:C], np.linspace(0, 1, R))
        uv = np.dstack([u, w])
    verts, uvs = list(P.reshape(-1, 3)), list(np.asarray(uv).reshape(-1, 2))
    F = []
    for i in range(R - 1):
        for j in range(C if wrap else C - 1):
            a, b = i * C + j, i * C + (j + 1) % C
            F += [(a, b, b + C), (a, b + C, a + C)]
    for cap, i, flip in ((cap0, 0, True), (cap1, R - 1, False)):
        if cap:
            c = len(verts)
            verts.append(P[i].mean(0)); uvs.append([0.5, float(i > 0)])
            for j in range(C):
                a, b = i * C + j, i * C + (j + 1) % C
                F.append((c, b, a) if flip else (c, a, b))
    return Mesh(verts, F, None, uvs)


def lathe(profile, seg=10, caps=True, phase=0.0, arc=360.0):
    """Revolve [(radius, z), ...] about +z, bottom to top."""
    pr = np.asarray(profile, float)
    full = arc >= 360
    C = seg if full else seg + 1
    a = np.radians(phase + np.linspace(0, arc, C, endpoint=not full))
    P = np.stack([pr[:, 0, None] * np.cos(a), pr[:, 0, None] * np.sin(a), np.repeat(pr[:, 1, None], C, 1)], -1)
    return grid(P, full, caps and full and pr[0, 0] > 1e-6, caps and full and pr[-1, 0] > 1e-6)


def tube(pts, radii, seg=7, n=None, caps=True, side=None, twist=0.0, phase=0.0):
    """Sweep a circle or ellipse (rx, ry) along a smooth path."""
    pts = np.asarray(pts, float)
    n = n or (2 if len(pts) == 2 else max(5, len(pts) * 2))
    C = spline(pts, n)
    r = ramp(radii, n)
    if r.ndim == 1:
        r = np.stack([r, r], 1)
    T = norm(np.gradient(C, axis=0))
    F = frame(T[0], side)
    X = F[:, 0]
    a = np.radians(phase) + np.linspace(0, 2 * np.pi, seg, endpoint=False)
    rings = []
    for i in range(n):
        X = X - T[i] * np.dot(X, T[i])
        X = norm(X) if np.linalg.norm(X) > 1e-6 else frame(T[i])[:, 0]
        Y = np.cross(T[i], X)
        b = a + math.radians(twist) * i / max(1, n - 1)
        rings.append(C[i] + np.outer(np.cos(b) * r[i, 0], X) + np.outer(np.sin(b) * r[i, 1], Y))
    return grid(rings, True, caps and r[0].max() > 1e-5, caps and r[-1].max() > 1e-5)


def spike(base, tip, r, bend=(0, 0, 0), seg=6, n=5, flat=1.0, side=None):
    """A horn, claw or thorn from base to tip, bowed by `bend`."""
    a, b, k = V(base), V(tip), V(bend)
    ts = np.linspace(0, 1, n)
    pts = [lerp(a, b, t) + k * 4 * t * (1 - t) for t in ts]
    rr = [(r * (1 - t) ** 0.8 * flat + 1e-4, r * (1 - t) ** 0.8 + 1e-4) for t in ts]
    return tube(pts, rr, seg, n, side=side)


def orb(c=(0, 0, 0), r=1.0, seg=8, rings=6, rot=None):
    t = np.linspace(-np.pi / 2, np.pi / 2, rings + 1)
    pr = [(max(math.cos(a), 0.02), math.sin(a)) for a in t]
    return lathe(pr, seg).xf(rot, c, r)


def block(c, half, bevel=0.0, rot=None):
    """A box, optionally chamfered."""
    h = V(half)
    b = min(bevel, h.min() * 0.9)
    if b <= 0:
        s = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], float)
        P = np.array([[(x * h[0], y * h[1], z * h[2]) for x, y in s] for z in (-1, 1)])
        return grid(P, True, True, True).flat().xf(rot, c)

    def ring(i, z):
        x, y, k = h[0] - i, h[1] - i, max(b - i * 0.5, 1e-4)
        return [(x, -y + k, z), (x, y - k, z), (x - k, y, z), (-x + k, y, z), (-x, y - k, z), (-x, -y + k, z), (-x + k, -y, z), (x - k, -y, z)]
    P = [ring(b, -h[2]), ring(0, -h[2] + b), ring(0, h[2] - b), ring(b, h[2])]
    return grid(P, True, True, True).flat().xf(rot, c)


def beam(a, b, w, d=None, bevel=0.0, side=None):
    """A squared timber from a to b, half width w and half depth d."""
    a, b = V(a), V(b)
    L = np.linalg.norm(b - a)
    return block((0, 0, 0), (w, d or w, L / 2), bevel).xf(frame(b - a, side), (a + b) / 2)


def rod(a, b, ra, rb=None, seg=8, caps=True):
    a, b = V(a), V(b)
    L = np.linalg.norm(b - a)
    return lathe([(ra, 0), (ra if rb is None else rb, L)], seg, caps).sharp(60).along(a, b)


def _area(p):
    return 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])


def triangulate(p):
    """Ear clipping of a simple counter-clockwise polygon."""
    idx, out = list(range(len(p))), []
    cr = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        for k in range(len(idx)):
            i, j, l = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = p[i], p[j], p[l]
            if cr(a, b, c) <= 1e-12:
                continue
            if any(cr(a, b, p[m]) > 0 and cr(b, c, p[m]) > 0 and cr(c, a, p[m]) > 0 for m in idx if m not in (i, j, l)):
                continue
            out.append((i, j, l)); idx.pop(k)
            break
        else:
            break
    if len(idx) >= 3:
        out += [(idx[0], idx[k], idx[k + 1]) for k in range(1, len(idx) - 1)]
    return np.array(out)


def slab(outline, thick, bevel=0.0, edge=1.0):
    """Extrude a 2D outline drawn in (x, z) to a slab `thick` deep in y,
    centred on y = 0. `edge` < 1 thins the rim, as on a blade. uv is the
    outline position scaled to 0..1."""
    p = np.asarray(outline, float)
    if _area(p) < 0:
        p = p[::-1]
    lo, hi = p.min(0), p.max(0)
    uv = (p - lo) / np.maximum(hi - lo, 1e-9)
    T = triangulate(p)
    n = len(p)
    P3 = lambda q, y: np.stack([q[:, 0], np.full(len(q), y), q[:, 1]], 1)
    h = thick / 2
    parts = []
    if bevel > 0 or edge < 1:
        e1 = norm(p - np.roll(p, 1, 0)); e2 = norm(np.roll(p, -1, 0) - p)
        nn = norm(np.stack([-e1[:, 1], e1[:, 0]], 1) + np.stack([-e2[:, 1], e2[:, 0]], 1))
        q = p + nn * bevel
        quv = (q - lo) / np.maximum(hi - lo, 1e-9)
        rim = h * edge if edge < 1 else max(h - bevel, h * 0.3)
        layers = [(q, -h, quv), (p, -rim, uv), (p, rim, uv), (q, h, quv)]
    else:
        q, quv = p, uv
        layers = [(p, -h, uv), (p, h, uv)]
    # seen from -y, counter-clockwise in (x, z) faces the viewer
    parts.append(Mesh(P3(q, -h), T, None, quv))
    parts.append(Mesh(P3(q, h), T[:, ::-1], None, quv))
    for (a, ya, ua), (b, yb, ub) in zip(layers, layers[1:]):
        F = []
        for i in range(n):
            j = (i + 1) % n
            F += [(i, i + n, j + n), (i, j + n, j)]
        parts.append(Mesh(np.vstack([P3(a, ya), P3(b, yb)]), F, None, np.vstack([ua, ub])))
    return join([m.flat() for m in parts])


def sheet(fn, nu=8, nv=8, thick=0.0, wrap=False):
    """A surface fn(u, v) -> point for u, v in 0..1. With thick > 0 it is a
    closed slab; otherwise a single layer, which the game draws from both
    sides."""
    us = np.linspace(0, 1, nu + (0 if wrap else 1))
    vs = np.linspace(0, 1, nv + 1)
    P = np.array([[fn(u, v) for u in us] for v in vs], float)
    U, W = np.meshgrid(us, vs)
    m = grid(P, wrap, uv=np.dstack([U, W]))
    N = m.normals()
    if thick <= 0:
        return m
    top = Mesh(m.v + N * thick / 2, m.f, N, m.uv)
    bot = Mesh(m.v - N * thick / 2, m.f[:, ::-1].copy(), -N, m.uv)
    C = len(us)
    F = []
    allv = np.vstack([top.v, bot.v]); o = len(m.v)
    edges = [(i, i + 1) for i in range(C - 1)] + [(nv * C + i + 1, nv * C + i) for i in range(C - 1)]
    if wrap:
        edges += [(C - 1, 0), (nv * C, nv * C + C - 1)]
    else:
        edges += [((r + 1) * C, r * C) for r in range(nv)] + [(r * C + C - 1, (r + 1) * C + C - 1) for r in range(nv)]
    for a, b in edges:
        F += [(a, a + o, b + o), (a, b + o, b)]
    rim = Mesh(allv, F, None, np.vstack([m.uv, m.uv])).flat()
    return join([top, bot, rim])


def ring(c, R, r, axis=(0, 0, 1), seg=14, sides=4, squash=1.0):
    a = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    b = -np.linspace(0, 2 * np.pi, sides, endpoint=False) - (np.pi / 4 if sides == 4 else 0)
    r = r * (1.3 if sides == 4 else 1)
    P = np.array([[((R + r * math.cos(t)) * math.cos(s), (R + r * math.cos(t)) * math.sin(s) * squash, r * math.sin(t)) for t in b] for s in a])
    P = np.concatenate([P, P[:1]])
    return grid(P, True).xf(frame(axis), c)
