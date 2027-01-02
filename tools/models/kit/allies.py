"""Shared bodies, gear and motion for the barracks soldiers."""
import math
import numpy as np
from .geo import *
from .paint import Mat, rgb, mix, noise, fbm, cells, Texel, mat as as_mat
from .model import Model, Pose, Part, Sculpt, ease, seg, lin, snap, fall, bump, wave, bounce, keys, blend, other, swap
from .biped import Biped

TAU = 2 * math.pi
MX = np.array([-1.0, 1, 1])


def cl(x, a=0.0, b=1.0):
    return min(b, max(a, x))


def sm(a, b, x):
    return float(sstep(a, b, x))


# ================================================================ meshes
def surf(P, wrap=False, uv=None, cap0=None, cap1=None, out=None, sharp=None, crease=(), seam=True):
    """Surface through rows of points P[r, c]. `out` fixes the winding: a
    point inside the surface, a per-vertex array of inside points, or a
    callable. `crease` lists rows that get a hard edge. Caps are True for a
    fan about the row centre, or an apex point."""
    P = np.asarray(P, float)
    R, C, _ = P.shape
    if uv is None:
        u, w = np.meshgrid(np.linspace(0, 1, C + 1)[:C] if wrap else np.linspace(0, 1, C), np.linspace(0, 1, R))
        uv = np.dstack([u, w])
    uv = np.asarray(uv, float)
    if wrap and seam:
        P = np.concatenate([P, P[:, :1]], 1)
        e = uv[:, :1].copy()
        e[:, 0, 0] = uv[:, -1, 0] + (uv[:, -1, 0] - uv[:, -2, 0])
        uv = np.concatenate([uv, e], 1)
        C += 1
        closed = False
    else:
        closed = wrap
    F = []
    for i in range(R - 1):
        for j in range(C if closed else C - 1):
            a, b = i * C + j, i * C + (j + 1) % C
            F += [(a, b, b + C), (a, b + C, a + C)]
    verts = list(P.reshape(-1, 3)); uvs = list(uv.reshape(-1, 2))
    nC = C if closed else C - 1
    for cap, i, fl in ((cap0, 0, True), (cap1, R - 1, False)):
        if cap is None or cap is False:
            continue
        ring_ = P[i] if closed else P[i, :nC] if wrap else P[i]
        c = len(verts)
        verts.append(ring_.mean(0) if cap is True else V(cap))
        uvs.append(uv[i].mean(0))
        for j in range(nC):
            a, b = i * C + j, i * C + (j + 1) % C
            F.append((c, b, a) if fl else (c, a, b))
    m = Mesh(verts, F, None, uvs)
    nq = (R - 1) * nC * 2
    quads = np.stack([m.f[0:nq:2, 0], m.f[0:nq:2, 1], m.f[0:nq:2, 2], m.f[1:nq:2, 2]], 1)
    if out is not None and inward(m, out):
        m.f = m.f[:, ::-1].copy()
    if sharp:
        return m.sharp(sharp)
    t = m.v[m.f]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    qn = fn[0:nq:2] + fn[1:nq:2]
    ids = weld_ids(m.v)

    def normals(sel_q, sel_t):
        acc = np.zeros((ids.max() + 1, 3))
        for j in range(4):
            np.add.at(acc, ids[quads[sel_q, j]], qn[sel_q])
        for j in range(3):
            np.add.at(acc, ids[m.f[nq:][sel_t, j]], fn[nq:][sel_t])
        return norm(acc[ids])
    if not crease:
        m.n = normals(slice(None), slice(None))
        return m
    cuts = sorted(crease)
    bq = np.searchsorted(cuts, quads.min(1) // C, side="right")
    bt = np.searchsorted(cuts, m.f[nq:].min(1) // C, side="right")
    bf = np.concatenate([np.repeat(bq, 2), bt])
    parts = []
    for b in np.unique(bf):
        N = normals(bq == b, bt == b)
        f = m.f[bf == b]
        used, inv = np.unique(f, return_inverse=True)
        parts.append(Mesh(m.v[used], inv.reshape(-1, 3), N[used], m.uv[used]))
    return join(parts)


def inward(m, out):
    t = m.v[m.f]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    c = t.mean(1)
    d = out(c) if callable(out) else c - np.asarray(out, float)
    return (fn * d).sum() < 0


def face_out(m, out):
    if inward(m, out):
        return flipped(m)
    return m


def toward(d):
    d = V(d)
    return lambda c: np.broadcast_to(d, c.shape)


def radial(c=(0, 0)):
    """Winding hint: away from a vertical axis."""
    return lambda q: (q - V(c[0], c[1], 0)) * [1, 1, 0]


def patch(fn, nu, nv, out=None, wrap=False, uvf=None, **kw):
    """Surface fn(u, v) -> point."""
    us = np.linspace(0, 1, nu + (0 if wrap else 1))
    vs = np.linspace(0, 1, nv + 1)
    P = np.array([[fn(u, v) for u in us] for v in vs], float)
    uv = None
    if uvf:
        uv = np.array([[uvf(u, v) for u in us] for v in vs], float)
    return surf(P, wrap, uv, out=out, **kw)


def split(m, which):
    """Split a mesh into groups by a per-face label, keeping normals."""
    m.normals()
    lab = np.asarray(which(m.v[m.f].mean(1), m.uv[m.f].mean(1)) if callable(which) else which)
    out = {}
    for k in np.unique(lab):
        f = m.f[lab == k]
        used, inv = np.unique(f, return_inverse=True)
        out[k.item() if hasattr(k, "item") else k] = Mesh(m.v[used], inv.reshape(-1, 3), m.n[used], m.uv[used])
    return out


def sq(a, n=2.0):
    """Superellipse: (x, y) for angle a, 0 at the front (+y), pi/2 at +x."""
    s, c = np.sin(a), np.cos(a)
    if n == 2.0:
        return s, c
    e = 2.0 / n
    return np.sign(s) * np.abs(s) ** e, np.sign(c) * np.abs(c) ** e


def curve(xs, ys, x):
    """Smooth monotone-ish interpolation of rows ys over xs."""
    xs = np.asarray(xs, float); ys = np.asarray(ys, float)
    x = np.clip(np.asarray(x, float), xs[0], xs[-1])
    i = np.clip(np.searchsorted(xs, x, side="right") - 1, 0, len(xs) - 2)
    h = xs[i + 1] - xs[i]
    t = (x - xs[i]) / h
    d = np.diff(ys, axis=0) / np.diff(xs)[:, None]
    g = np.zeros_like(ys)
    g[1:-1] = np.where(d[:-1] * d[1:] > 0, 2 * d[:-1] * d[1:] / np.where(d[:-1] + d[1:] == 0, 1, d[:-1] + d[1:]), 0)
    t = t[..., None]; h = h[..., None]
    return ((2 * t ** 3 - 3 * t ** 2 + 1) * ys[i] + (t ** 3 - 2 * t ** 2 + t) * h * g[i]
            + (-2 * t ** 3 + 3 * t ** 2) * ys[i + 1] + (t ** 3 - t ** 2) * h * g[i + 1])


class Form:
    """A stacked body. rows: (z, half width, front, back, y centre[, square]).
    Angle 0 is the front, +90 degrees the right side."""

    def __init__(self, rows, n=2.2, c=(0, 0, 0), warp=None):
        r = np.array([list(q) + [n] * (6 - len(q)) for q in rows], float)
        self.zs, self.vals = r[:, 0], r[:, 1:]
        self.c = V(c)
        self.warp = warp

    def sec(self, z):
        return curve(self.zs, self.vals, z)

    def pt(self, a, z, off=0.0):
        a, z, off = np.broadcast_arrays(np.asarray(a, float), np.asarray(z, float), np.asarray(off, float))
        s = self.sec(z)
        w, f, b, cy, n = (s[..., i] for i in range(5))
        sn, cs = np.sin(a), np.cos(a)
        e = 2.0 / n
        x = np.sign(sn) * np.abs(sn) ** e
        y = np.sign(cs) * np.abs(cs) ** e
        d = np.where(cs >= 0, f, b)
        P = np.stack([x * (w + off), cy + y * (d + off), z], -1)
        if self.warp:
            P = self.warp(P, a, z)
        return P + self.c

    def front(self, x, z, off=0.0, back=False):
        """Point on the front (or back) surface at lateral offset x."""
        s = self.sec(z)
        w, f, b, cy, n = s
        u = cl(x / (w + off), -0.999, 0.999)
        y = (1 - abs(u) ** n) ** (1 / n)
        return V(x, cy + (-(b + off) if back else (f + off)) * y, z) + self.c

    def mesh(self, zs, seg=12, off=0.0, arc=None, cap0=None, cap1=None, angs=None, zf=None, **kw):
        """zs bottom to top. arc in degrees. off may be fn(a, z). zf(a, i, z) reshapes rows."""
        if angs is not None:
            A = np.radians(angs)
        elif arc is None:
            A = np.linspace(0, TAU, seg, endpoint=False) - math.pi
        else:
            A = np.radians(np.linspace(arc[0], arc[1], seg + 1))
        wrap = arc is None and angs is None
        P, UV = [], []
        for i, z in enumerate(zs):
            o = off[i] if isinstance(off, (list, tuple, np.ndarray)) else off
            Z = np.array([zf(a, i, z) if zf else z for a in A])
            O = np.array([o(a, zz) if callable(o) else o for a, zz in zip(A, Z)])
            P.append(self.pt(A, Z, O))
            UV.append(np.stack([(A + math.pi) / TAU if wrap else (A - A[0]) / (A[-1] - A[0]), np.full(len(A), i / max(1, len(zs) - 1))], 1))
        P = np.array(P)
        cen = P.mean(1)
        c0 = self.c

        def hint(q):
            s = self.sec(q[:, 2] - c0[2])
            return np.stack([q[:, 0] - c0[0], q[:, 1] - c0[1] - s[:, 3], (q[:, 2] - cen[:, 2].mean()) * 0.3], 1)
        kw.setdefault("out", hint)
        return surf(P, wrap, np.array(UV), cap0, cap1, **kw)


class Limb:
    """A path through joints with a frame at every station. Station s runs
    0..len(joints)-1 along the joints. Angle 0 faces `fwd`."""

    def __init__(self, joints, fwd=(0, 1, 0), prof=None):
        self.J = np.asarray(joints, float)
        self.fwd = norm(fwd)
        self.prof = prof  # rows (s, rx, ry[, dx, dy])

    def at(self, s):
        n = len(self.J) - 1
        i = int(cl(math.floor(s), 0, n - 1))
        return self.J[i] + (self.J[i + 1] - self.J[i]) * (s - i)

    def tan(self, s):
        n = len(self.J) - 1
        T = [norm(self.J[i + 1] - self.J[i]) for i in range(n)]
        i = int(cl(math.floor(s), 0, n - 1))
        t = T[i].copy()
        f = s - i
        if i > 0 and f < 0.5:
            t = lerp(norm(T[i - 1] + T[i]), T[i], sm(0, 0.35, f))
        if i < n - 1 and f > 0.5:
            t = lerp(T[i], norm(T[i] + T[i + 1]), sm(0.65, 1.0, f))
        return norm(t)

    def axes(self, s):
        t = self.tan(s)
        y = self.fwd - t * np.dot(self.fwd, t)
        y = norm(y)
        return np.cross(y, t), y, t

    def rad(self, s):
        pr = np.asarray([list(q) + [0.0] * (5 - len(q)) for q in self.prof], float)
        return curve(pr[:, 0], pr[:, 1:], s)

    def pt(self, s, a, off=0.0, n=2.0, r=None):
        rx, ry, dx, dy = self.rad(s) if r is None else (list(r) + [0, 0])[:4]
        X, Y, T = self.axes(s)
        x, y = sq(np.asarray(a, float), n)
        return self.at(s) + np.multiply.outer(dx + x * (rx + off), X) + np.multiply.outer(dy + y * (ry + off), Y)

    def mesh(self, ss, seg=8, off=0.0, n=2.0, arc=None, cap0=None, cap1=None, radii=None, phase=0.0, sf=None, **kw):
        """ss stations. radii overrides the profile per station. sf(a, i, s)."""
        A = (np.linspace(0, TAU, seg, endpoint=False) + math.radians(phase)) if arc is None else np.radians(np.linspace(arc[0], arc[1], seg + 1))
        P, UV, C = [], [], []
        for i, s in enumerate(ss):
            o = off[i] if isinstance(off, (list, tuple, np.ndarray)) else off
            r = None if radii is None else ((radii[i], radii[i]) if np.ndim(radii[i]) == 0 else radii[i])
            if sf:
                P.append([self.pt(sf(a, i, s), a, o, n, r) for a in A])
            else:
                P.append(self.pt(s, A, o, n, r))
            C.append(self.at(s))
            UV.append(np.stack([np.linspace(0, 1, len(A) + (1 if arc is None else 0))[:len(A)], np.full(len(A), i / max(1, len(ss) - 1))], 1))
        C = np.array(C)

        def hint(q):
            k = np.argmin(((q[:, None] - C[None]) ** 2).sum(2), 1)
            return q - C[k] + (q - C.mean(0)) * 0.05
        kw.setdefault("out", hint)
        if cap0 is not None and not isinstance(cap0, (bool, np.bool_)):
            cap0 = self.at(cap0) if np.ndim(cap0) == 0 else cap0
        if cap1 is not None and not isinstance(cap1, (bool, np.bool_)):
            cap1 = self.at(cap1) if np.ndim(cap1) == 0 else cap1
        return surf(np.array(P), arc is None, np.array(UV), cap0, cap1, **kw)

    def station(self, P):
        """Nearest station of each point."""
        best = np.full(len(P), 1e9); S = np.zeros(len(P))
        n = len(self.J) - 1
        for i in range(n):
            a, ab = self.J[i], self.J[i + 1] - self.J[i]
            t = (P - a) @ ab / (ab @ ab)
            tc = np.clip(t, -1 if i == 0 else 0, 2 if i == n - 1 else 1)
            d = np.linalg.norm(P - a - tc[:, None] * ab, axis=1)
            k = d < best
            best[k] = d[k]; S[k] = i + tc[k]
        return S


def sweep(pts, radii, seg=6, side=(1, 0, 0), cap0=True, cap1=True, n=None, phase=0.0, sq_=2.0, **kw):
    """Tube through points with explicit stations. radii: r or (rx, ry)."""
    C = np.asarray(pts, float)
    if n:
        C = spline(C, n)
        radii = ramp(radii, n)
    r = np.asarray(radii, float)
    if r.ndim == 1:
        r = np.stack([r, r], 1)
    T = norm(np.gradient(C, axis=0))
    X = V(side) - T[0] * np.dot(side, T[0])
    if np.linalg.norm(X) < 1e-4:
        X = frame(T[0])[:, 0]
    X = norm(X)
    A = np.linspace(0, TAU, seg, endpoint=False) + math.radians(phase)
    cx, cy = sq(A, sq_)
    P = []
    for i in range(len(C)):
        X = norm(X - T[i] * np.dot(X, T[i]))
        Y = np.cross(T[i], X)
        P.append(C[i] + np.outer(cx * r[i, 0], X) + np.outer(cy * r[i, 1], Y))
    P = np.array(P)
    t0, t1, t2 = P[0, 0], P[0, 1], P[1, 1]
    fn = np.cross(t1 - t0, t2 - t0)
    m = surf(P, True, None, cap0, cap1, **kw)
    if fn @ ((t0 + t1 + t2) / 3 - (C[0] + C[1]) / 2) < 0:
        m = flipped(m)
    return m


def flipped(m):
    m = m.copy(); m.f = m.f[:, ::-1].copy()
    if m.n is not None:
        m.n = -m.n
    return m


def lathe2(prof, seg=10, phase=0.0, cap0=False, cap1=False, **kw):
    """Revolve (r, z) about z, listed bottom to top on the outside."""
    pr = np.asarray(prof, float)
    A = np.radians(phase) + np.linspace(0, TAU, seg, endpoint=False)
    P = np.stack([pr[:, 0, None] * np.cos(A), pr[:, 0, None] * np.sin(A), np.repeat(pr[:, 1, None], seg, 1)], -1)
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pr, axis=0), axis=1))])
    u, w = np.meshgrid(np.linspace(0, 1, seg, endpoint=False), L / max(L[-1], 1e-9))
    return surf(P, True, np.dstack([u, w]), cap0, cap1, **kw)


def dome(r, h, seg=8, rings=3, base=0.0):
    """A half ellipsoid sitting on z=0, opening downward."""
    pr = [(r * math.cos(t), base + h * math.sin(t)) for t in np.linspace(0, math.pi / 2, rings + 1)[:-1]]
    return lathe2(pr, seg, cap1=(0, 0, base + h))


def stud(r, h=None, seg=6):
    """A rivet head facing +z."""
    h = r * 0.7 if h is None else h
    return lathe2([(r, 0), (r * 0.72, h * 0.7)], seg, cap1=(0, 0, h))


def pyr(r, h, seg=4, phase=45):
    A = np.radians(phase) + np.linspace(0, TAU, seg, endpoint=False)
    v = [(r * math.cos(a), r * math.sin(a), 0) for a in A] + [(0, 0, h)]
    return Mesh(v, [(i, (i + 1) % seg, seg) for i in range(seg)]).flat()


def on(m, p, nrm, up=(0, 0, 1)):
    """Seat a mesh built facing +z at p, facing nrm."""
    nrm = norm(nrm)
    x = np.cross(up, nrm)
    if np.linalg.norm(x) < 1e-4:
        x = np.cross((0, 1, 0), nrm)
    x = norm(x)
    return m.xf(np.stack([x, np.cross(nrm, x), nrm], 1), p)


def ball2(c, r, seg=8, rings=5, rot=None):
    t = np.linspace(-math.pi / 2, math.pi / 2, rings + 1)[1:-1]
    pr = [(math.cos(a), math.sin(a)) for a in t]
    return lathe2(pr, seg, cap0=(0, 0, -1), cap1=(0, 0, 1)).xf(rot, c, r)


def area2(p):
    p = np.asarray(p)
    return 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])


def ccw(p):
    p = np.asarray(p, float)
    return p if area2(p) > 0 else p[::-1].copy()


def inset(p, d):
    """Offset a ccw polygon inward by d (scalar or per vertex), mitred."""
    p = np.asarray(p, float)
    e1 = norm(p - np.roll(p, 1, 0)); e2 = norm(np.roll(p, -1, 0) - p)
    n1 = np.stack([-e1[:, 1], e1[:, 0]], 1); n2 = np.stack([-e2[:, 1], e2[:, 0]], 1)
    nn = norm(n1 + n2)
    k = 1 / np.maximum((nn * n1).sum(1), 0.45)
    d = np.broadcast_to(np.asarray(d, float), (len(p),))
    return p + nn * (d * k)[:, None]


def extrude(outline, layers, front=True, back=True, flat=True):
    """Stack an outline drawn in (x, z). layers: [(inset, y), ...] from back
    to front. The front faces +y. uv is the outline position."""
    p = ccw(outline)
    n = len(p)
    rings = [inset(p, d) if np.any(d) else p for d, _ in layers]
    P = np.array([[(q[0], y, q[1]) for q in r] for r, (_, y) in zip(rings, layers)])
    UV = np.array(rings)
    parts = []
    if len(layers) > 1:
        F = []
        for i in range(len(layers) - 1):
            for j in range(n):
                a, b = i * n + j, i * n + (j + 1) % n
                F += [(a, a + n, b + n), (a, b + n, b)]
        parts.append(Mesh(P.reshape(-1, 3), F, None, UV.reshape(-1, 2)))
    if back:
        parts.append(Mesh(P[0], triangulate(rings[0]), None, rings[0]))
    if front:
        parts.append(Mesh(P[-1], triangulate(rings[-1])[:, ::-1], None, rings[-1]))
    m = join(parts)
    return m.flat() if flat else m


def ribbon(pts, w, nrm, th=0.0, lift=0.0):
    """A flat strip along points lying on a surface with normals nrm."""
    C = np.asarray(pts, float)
    N = norm(np.broadcast_to(np.asarray(nrm, float), C.shape))
    T = norm(np.gradient(C, axis=0))
    S = norm(np.cross(T, N))
    w = np.broadcast_to(np.asarray(w, float), (len(C),))[:, None]
    if th <= 0:
        P = np.stack([C - S * w + N * lift, C + S * w + N * lift], 1)
    else:
        P = np.stack([C - S * w, C - S * w * 0.7 + N * th, C + S * w * 0.7 + N * th, C + S * w], 1)
    return surf(P, False, out=lambda q: N[np.argmin(((q[:, None] - C[None]) ** 2).sum(2), 1)])


def tuft(base, tip, w, th, bend=(0, 0, 0), side=(1, 0, 0), n=4, seg=4, root=0.7):
    """A lock of hair, fur or a feather: flattened, swelling then pointed."""
    a, b, k = V(base), V(tip), V(bend)
    ts = np.linspace(0, 1, n)
    pts = [lerp(a, b, t) + k * 4 * t * (1 - t) for t in ts[:-1]]
    prof = [root + (1 - root) * min(1, t / 0.3) if t < 0.3 else max(0.05, (1 - (t - 0.3) / 0.7) ** 0.8) for t in ts[:-1]]
    m = sweep(pts, [(th * q, w * q) for q in prof], seg, side, cap0=False, cap1=b)
    # v runs along the lock
    L = np.linalg.norm(b - a)
    m.uv = np.stack([m.uv[:, 0], np.clip(((m.v - a) @ norm(b - a)) / L, 0, 1)], 1)
    return m


# ================================================================ paint
def over(c, col, k):
    """Lay colour col over c with coverage k."""
    k = np.clip(np.asarray(k, float), 0, 1)
    return c + (rgb(col) - c) * (k[:, None] if k.ndim else k)


def fill(d, aa=0.003):
    """Coverage of a signed distance (negative inside)."""
    return sstep(aa, -aa, d)


def line(d, w, aa=0.003):
    return sstep(w + aa, w - aa, np.abs(d))


def sd_circ(x, y, cx, cy, r):
    return np.hypot(x - cx, y - cy) - r


def sd_ell(x, y, cx, cy, rx, ry, rot=0.0):
    dx, dy = x - cx, y - cy
    if rot:
        c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        dx, dy = dx * c + dy * s, -dx * s + dy * c
    return (np.hypot(dx / rx, dy / ry) - 1) * min(rx, ry)


def sd_seg(x, y, a, b, ra, rb=None):
    rb = ra if rb is None else rb
    ax, ay = a; bx, by = b[0] - ax, b[1] - ay
    t = np.clip(((x - ax) * bx + (y - ay) * by) / max(bx * bx + by * by, 1e-12), 0, 1)
    return np.hypot(x - ax - t * bx, y - ay - t * by) - (ra + (rb - ra) * t)


def sd_path(x, y, pts, r0, r1=None, n=None):
    pts = np.asarray(pts, float)
    if n:
        pts = spline(pts, n)
    r = np.linspace(r0, r0 if r1 is None else r1, len(pts)) if np.ndim(r0) == 0 else ramp(r0, len(pts))
    d = np.full(np.shape(x), 1e9)
    for i in range(len(pts) - 1):
        d = np.minimum(d, sd_seg(x, y, pts[i], pts[i + 1], r[i], r[i + 1]))
    return d


def sd_box(x, y, cx, cy, hx, hy, r=0.0):
    qx, qy = np.abs(x - cx) - hx + r, np.abs(y - cy) - hy + r
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def sd_poly(x, y, pts):
    p = np.asarray(pts, float)
    d = np.full(np.shape(x), 1e9); inside = np.zeros(np.shape(x), bool)
    for i in range(len(p)):
        a, b = p[i - 1], p[i]
        d = np.minimum(d, sd_seg(x, y, a, b, 0))
        if a[1] != b[1]:
            inside ^= ((a[1] > y) != (b[1] > y)) & (x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0])
    return np.where(inside, -d, d)


def sd_star(x, y, n=8, r0=0.4, r1=1.0, r2=None, w=0.25, rot=0.0):
    """Sunburst of n pointed rays; r2 is the length of every other ray."""
    a = np.arctan2(x, y) - math.radians(rot)
    r = np.hypot(x, y)
    k = a / TAU * n
    i = np.round(k)
    f = (k - i) * TAU / n
    along, across = r * np.cos(f), np.abs(r * np.sin(f))
    L = r1 if r2 is None else np.where(i.astype(int) % 2 == 0, r1, r2)
    hw = w * np.clip((L - along) / (L - r0 * 0.6), 0, 1.5)
    return np.minimum(np.maximum(across - hw, along - L) * 0.9, r - r0)


def local(M, t, fn):
    """Wrap fn(texel) so that it sees the frame the mesh was built in."""
    M, t = np.asarray(M, float), V(t)
    return lambda q: fn(Texel((q.p - t) @ M, q.n @ M, q.uv))


class Layers(Sculpt):
    """Several materials painted on one built mesh, each keeping its own
    finish. layers: [(fn(texel) -> 0..1, Mat), ...] over a base."""

    def __init__(self, base, layers, M=None, t=(0, 0, 0)):
        self.k, self.soft, self.disp, self.name = 0.0, 0.004, None, "layers"
        w = (lambda f: f) if M is None else (lambda f: local(M, t, f))
        base = as_mat(base) if M is None else localize(base, M, t)
        self.items = [("add", Shape(lambda P: np.zeros(len(P)), [-9] * 3, [9] * 3), None, base, 0.0)]
        self.paints = [(w(f), as_mat(mt) if M is None else localize(mt, M, t)) for f, mt in layers]

    def field(self, P):
        return np.zeros(len(P))


def localize(mt, M, t):
    """A material whose paint functions work in a local frame."""
    mt = as_mat(mt)
    o = mt.but()
    if callable(mt.color):
        o.color = local(M, t, mt.color)
    if mt.over is not None:
        f = mt.over
        M_, t_ = np.asarray(M, float), V(t)
        o.over = lambda q, c: f(Texel((q.p - t_) @ M_, q.n @ M_, q.uv), c)
    o.axis = np.asarray(M, float) @ mt.axis
    return o


def shade(mt, fn):
    """Add a paint pass fn(texel, colours) -> colours over a material."""
    mt = as_mat(mt)
    prev = mt.over
    return mt.but(over=fn if prev is None else (lambda t, c: fn(t, prev(t, c))))


# palette shared by the barracks
def steel(c="#7c7e86", dark="#44464f", light="#b8bac0", metal=0.6, **kw):
    kw.setdefault("amount", 0.5)
    return Mat(c, "metal", dark=dark, light=light, metal=metal, gloss=kw.pop("gloss", 0.6), **kw)


def gold(c="#b07c2a", dark="#6a4014", light="#e0b860", metal=0.6, **kw):
    kw.setdefault("amount", 0.45)
    return Mat(c, "gold", dark=dark, light=light, metal=metal, gloss=kw.pop("gloss", 0.65), **kw)


def cloth(c, dark=None, light=None, **kw):
    kw.setdefault("amount", 0.5)
    return Mat(c, "cloth", dark=dark, light=light, **kw)


def leather(c="#6e4528", dark=None, light=None, **kw):
    kw.setdefault("amount", 0.5)
    return Mat(c, "leather", dark=dark, light=light, **kw)


def mail(c="#7c7c80", dark="#2e2e36", light="#c8c8c8", scale=55, **kw):
    """Chain mail: offset rows of rings."""
    def f(t, col):
        # wrap around the dominant horizontal direction
        h = np.where(np.abs(t.n[:, 0]) > np.abs(t.n[:, 1]), t.y, t.x) * scale
        v = t.z * scale * 1.25
        row = np.floor(v)
        fx = (h + 0.5 * (row % 2)) % 1 - 0.5
        fy = v % 1 - 0.5
        d = np.hypot(fx, fy * 1.1)
        ringk = sstep(0.12, 0.3, d) * (1 - sstep(0.45, 0.62, d))
        out = mix(dark, c, 0.3 + 0.7 * ringk)
        out = over(out, light, ringk * sstep(0.0, 0.4, fy) * 0.6)
        return out * (0.85 + 0.3 * fbm(t.p, 14, 2))[:, None]
    return Mat(c, "metal", metal=kw.pop("metal", 0.45), gloss=0.5, pattern="none", over=f, **kw)


def sheen(mt, lo=0.72, hi=1.15, z0=0.0, z1=1.0):
    """Painted vertical gradient over a material."""
    return shade(mt, lambda t, c: c * lerp(lo, hi, sstep(z0, z1, t.z))[:, None])


def rivets(c, x, y, pts, r, col, dark=None):
    """Paint domed rivet heads at 2D points."""
    for px, py in pts:
        d = np.hypot(x - px, y - py)
        if dark is not None:
            c = over(c, dark, fill(np.hypot(x - px - r * 0.25, y - py + r * 0.3) - r * 1.15, r * 0.3) * 0.8)
        k = fill(d - r, r * 0.25)
        g = np.clip(0.75 + 0.6 * ((y - py) - (x - px) * 0.5) / r, 0.45, 1.4)
        c = c + (rgb(col) * g[:, None] - c) * k[:, None]
    return c


# ================================================================ rig
def basis(d, e):
    """Frame with z along d and y toward e."""
    z = norm(d)
    y = V(e) - z * np.dot(e, z)
    if np.linalg.norm(y) < 1e-6:
        y = np.cross(z, (1, 0, 0))
    y = norm(y)
    return np.stack([np.cross(y, z), y, z], 1)


def facing(n, up=(0, 0, 1)):
    """Frame with y along n and z toward up."""
    y = norm(n)
    z = norm(V(up) - y * np.dot(up, y))
    return np.stack([np.cross(y, z), y, z], 1)


def slerp(A, B, w):
    if w <= 0:
        return A
    if w >= 1:
        return B
    D = A.T @ B
    c = cl((np.trace(D) - 1) / 2, -1, 1)
    ang = math.acos(c)
    if ang < 1e-5:
        return A
    if c < -0.999:
        ax = np.sqrt(np.maximum((np.diag(D) + 1) / 2, 0))
        i = int(np.argmax(ax))
        ax = D[:, i] + np.eye(3)[i]
    else:
        ax = np.array([D[2, 1] - D[1, 2], D[0, 2] - D[2, 0], D[1, 0] - D[0, 1]])
    return A @ axis_angle(ax, math.degrees(ang) * w)


def twist_of(M, axis):
    """The part of rotation M about `axis`, in degrees."""
    a = norm(axis)
    u = norm(np.cross(a, (0.3, 0.5, 0.8) if abs(a[2]) < 0.9 else (1, 0, 0)))
    w = M @ u
    w = w - a * np.dot(w, a)
    if np.linalg.norm(w) < 1e-6:
        return 0.0
    w = norm(w)
    return math.degrees(math.atan2(np.dot(np.cross(u, w), a), np.dot(u, w)))


def chain_w(L, bones, soft=0.18, first=None, first_k=0.5, first_len=0.35):
    """Weights along a limb: bones[i] owns segment i, blended at joints.
    `first` takes a share near the root."""
    def w(P):
        s = L.station(P)
        out = {}
        prev = np.ones(len(P))
        for i, b in enumerate(bones):
            nxt = sstep(i + 1 - soft, i + 1 + soft, s) if i < len(bones) - 1 else np.zeros(len(P))
            out[b] = out.get(b, 0) + prev * (1 - nxt)
            prev = prev * nxt
        if first:
            k = first_k * (1 - sstep(-0.1, first_len, s))
            out = {b: v * (1 - k) for b, v in out.items()}
            out[first] = out.get(first, 0) + k
        return out
    return w


class Soldier(Biped):
    """A barracks soldier: chibi skeleton plus helpers to dress and move it."""

    def __init__(self, m, **kw):
        d = dict(hip=0.36, hipw=0.085, chest=0.52, neck=0.64, head=0.67, top=1.0, shw=0.165, shz=0.595,
                 arm=(0.15, 0.145), spread=40, lean=0.01, ankle=0.075, foot=0.11, stance=0.015, hand=0.045)
        d.update(kw)
        super().__init__(m, **d)
        self.armL = Limb([self.sh, self.el, self.wr, self.grip + self.fd * self.handr])
        self.legL = Limb([self.hp, self.kn, self.an])
        self.mounts = {}
        self.extra = []
        self.flaps = []
        self.shoulders = False
        self.tris = {}
        self.tag = "body"
        self.ground = []
        m.S = self

    # ---- dressing
    def add(self, mesh, bone, mt, sym=False, texel=1.0, ao=1.0, M=None, t=(0, 0, 0), soft=None):
        """Attach a mesh. With M or t given the mesh and its paint live in
        that local frame. mt may be a Mat or (base, [(mask, Mat), ...])."""
        self.tris[self.tag] = self.tris.get(self.tag, 0) + len(mesh.f) * (2 if sym else 1)
        for side in ((1, -1) if sym else (1,)):
            F = np.eye(3) if M is None else np.asarray(M, float)
            T = V(t)
            g = mesh if M is None and not np.any(T) else mesh.xf(F, T)
            b = bone
            if side < 0:
                g = g.mirrored(); b = swap(bone)
                F = np.diag(MX) @ F; T = T * MX
            moved = M is not None or np.any(T) or side < 0
            if isinstance(mt, tuple):
                base, layers = mt
                L = Layers(base, layers, F if moved else None, T)
                self.m.parts.append(Part(g, [L.items[0][3]], (b, soft), texel, L, ao))
            else:
                self.m.parts.append(Part(g, [localize(mt, F, T) if moved else as_mat(mt)], (b, soft), texel, None, ao))
        return mesh

    def group(self, tag):
        self.tag = tag

    def torso_w(self, P):
        z = P[:, 2]
        a = sstep(self.spine[2] - 0.05, self.spine[2] + 0.03, z)
        b = sstep(self.chest - 0.05, self.chest + 0.03, z)
        return {"hips": 1 - a, "spine": a * (1 - b), "chest": a * b}

    def arm_w(self, soft=0.2, k=0.5, hand=True):
        return chain_w(self.armL, ["arm.R", "fore.R"] + (["hand.R"] if hand else []), soft, "chest", k)

    def leg_w(self, soft=0.2, k=0.5):
        return chain_w(self.legL, ["thigh.R", "shin.R"], soft, "hips", k, 0.3)

    def pauldron_bones(self, at=None):
        c = self.sh if at is None else V(at)
        self.m.bone("pad.R", "chest", c, c + (0.05, 0, 0.05), sym=True)
        self.shoulders = True

    # ---- gear
    def wield(self, side, fwd=(0, 1, 0.25), bend=55):
        """Mount for a weapon in hand `side`. Weapon space: grip at origin,
        length along +z, edge toward +y (along the forearm)."""
        self.prop(side, fwd)
        F, g = self.props[side]
        self.mounts[side] = dict(F=F, g=g, kind="weapon", axis=F[:, 2].copy(), bend=bend)
        return F, g

    def carry(self, side, n=(-0.8, 0.6, 0), up=(0, 0, 1), off=0.06):
        """Mount for a shield on hand `side`. Shield space: face toward +y,
        top toward +z, centre at the origin."""
        k = 1 if side == "R" else -1
        g = self.grip * [k, 1, 1]
        F = facing(n, up)
        c = g + F[:, 1] * off
        self.m.bone(f"prop.{side}", f"hand.{side}", c, c + F[:, 2] * 0.1)
        self.mounts[side] = dict(F=F, g=c, kind="shield", axis=norm((0, 1, 0.25)), bend=0.0, off=off)
        return F, c

    def gear(self, side, mesh, mt, texel=1.0, ao=0.6):
        mt_ = self.mounts[side]
        return self.add(mesh, f"prop.{side}", mt, texel=texel, ao=ao, M=mt_["F"], t=mt_["g"])

    def gear_pt(self, side, q):
        mt_ = self.mounts[side]
        return mt_["g"] + mt_["F"] @ V(q)


# ================================================================ body parts
def fist_mesh(r, side="R"):
    """A closed fist in weapon space. The grip runs along z, the knuckles
    face +y and the back of the hand faces outward."""
    k = 1 if side == "R" else -1
    # mitten: rings along z
    rows = [(-0.8, 0.78, 0.84, 0.02), (0.0, 1.02, 1.08, 0.1), (0.8, 0.8, 0.86, 0.02)]
    A = np.linspace(0, TAU, 8, endpoint=False) + TAU / 16
    x, y = sq(A, 2.8)
    P = [[(xx * a * r * 0.92, (yy * b + o) * r, z * r) for xx, yy in zip(x, y)] for z, a, b, o in rows]
    body = surf(P, True, cap0=(0, 0, -1.05 * r), cap1=(0, 0, 1.05 * r), out=(0, 0, 0))
    # thumb wraps the inner side near the top
    th = sweep([(-0.55 * r, -0.6 * r, 0.35 * r), (-0.95 * r, 0.1 * r, 0.62 * r), (-0.55 * r, 0.85 * r, 0.6 * r)],
               [0.36 * r, 0.36 * r, 0.26 * r], 5, side=(0, 0, 1), cap0=False)
    # wrist stub back toward the forearm
    wr = sweep([(0.1 * r, -0.5 * r, 0), (0.1 * r, -1.5 * r, 0)], [0.62 * r, 0.6 * r], 6, side=(1, 0, 0), cap0=False, cap1=False)
    m = join([body, th, wr])
    return m if k > 0 else m.mirrored()


def fist_paint(mt, r, dark):
    def f(t, c):
        front = sstep(0.2 * r, 0.7 * r, t.y)
        g = np.abs(((t.z / r + 0.75) / 0.5) % 1 - 0.5)
        c = over(c, dark, sstep(0.36, 0.5, g) * front * (np.abs(t.z) < 0.8 * r) * 0.7)
        return c
    return shade(mt, f)


def hand(S, side, r, mt, dark="#5a3020"):
    """Fist around the weapon grip of `side`."""
    mt_ = S.mounts[side]
    S.add(fist_mesh(r, side), f"hand.{side}", fist_paint(mt, r, dark), M=mt_["F"], t=mt_["g"])


def mitt(S, side, r, mt, dark="#5a3020"):
    """Fist for a hand that carries a shield, mostly hidden behind it."""
    k = 1 if side == "R" else -1
    g = S.grip * [k, 1, 1]
    fd = S.fd * [k, 1, 1]
    F = basis((0, 1, 0.25), fd)
    m = sweep([(0, -1.5 * r, 0), (0, -0.6 * r, 0), (0, 0.3 * r, 0), (0, 0.9 * r, 0)],
              [(0.6 * r, 0.6 * r), (0.85 * r, 0.9 * r), (0.95 * r, 1.0 * r), (0.7 * r, 0.8 * r)], 6, side=(1, 0, 0), cap0=False, cap1=(0, 1.15 * r, 0))
    S.add(m, f"hand.{side}", fist_paint(mt, r, dark), M=F, t=g, texel=0.6)


def boot(S, w=0.062, L=0.15, h=0.085, heel=0.06, toe=1.0, lift=0.0):
    """A chunky flat-soled boot for the right foot, from heel to toe."""
    x0, y0 = S.an[0], S.an[1]
    # (y, half width, top)
    st = [(-heel, 0.66, 0.66), (-heel * 0.4, 0.94, 1.0), (L * 0.3, 1.0, 0.88), (L * 0.72, 1.08 * toe, 0.68), (L, 0.7 * toe, 0.46)]
    sec = [(0.95, 0.0), (1.04, 0.35), (0.82, 0.82), (0.0, 1.04), (-0.82, 0.82), (-1.04, 0.35), (-0.95, 0.0)]
    P = []
    for y, ww, tt in st:
        z0 = lift * max(0, y / L - 0.5) * 2
        P.append([(x0 + a * w * ww, y0 + y, z0 + b * h * tt) for a, b in sec])
    return surf(P, True, cap0=(x0, y0 - heel * 1.25, h * 0.28), cap1=(x0, y0 + L * 1.08, lift + h * 0.2), out=(x0, y0 + L * 0.3, h * 0.35))


def soled(mt, col="#2e2018", h=0.016):
    return shade(mt, lambda t, c: over(c, col, sstep(h + 0.004, h - 0.002, t.z)))


# ================================================================ head
class Head:
    """A chibi head centred at c with half width s. Features are placed in
    head units: x right, z up, both in multiples of s."""

    def __init__(self, S, c, s=0.13, jaw=1.0, chin=1.0, long=1.0):
        self.S, self.c, self.s = S, V(c), s
        j, ch, l = jaw, chin, long
        rows = [(-0.96 * l, 0.36 * j, 0.52, 0.05, 0.22, 2.5),
                (-0.89 * l, 0.60 * j, 0.72 * ch, 0.36, 0.12, 2.8),
                (-0.70 * l, 0.83 * j, 0.86, 0.62, 0.06, 2.8),
                (-0.42, 0.96 * (0.4 + 0.6 * j), 0.93, 0.84, 0.02, 2.7),
                (-0.10, 1.00, 0.95, 0.96, 0.0, 2.5),
                (0.25, 1.00, 0.96, 1.02, 0.0, 2.4),
                (0.60, 0.90, 0.87, 0.95, 0.0, 2.2),
                (0.88, 0.62, 0.62, 0.68, 0.0, 2.1),
                (1.02, 0.25, 0.25, 0.28, 0.0, 2.0)]
        self.F = Form([(z * s, w * s, f * s, b * s, y * s, n) for z, w, f, b, y, n in rows], c=self.c)

    def p(self, x, y, z):
        return self.c + V(x, y, z) * self.s

    def f(self, x, z, off=0.0):
        """Point on the face."""
        return self.F.front(x * self.s, z * self.s, off * self.s)

    def a(self, deg, z, off=0.0):
        return self.F.pt(math.radians(deg), z * self.s, off * self.s)

    def mesh(self, top=0.6, zs=None):
        z0 = self.F.zs[0] / self.s
        zs = zs or [z0, z0 * 0.93, z0 * 0.73, -0.42, -0.12, 0.15, 0.42, 0.7, 0.92]
        zs = [z for z in zs if z <= top + 1e-6]
        if zs[-1] < top - 0.05:
            zs.append(top)
        angs = [-180, -135, -100, -75, -55, -37, -19, 0, 19, 37, 55, 75, 100, 135]
        A = np.radians(angs)
        P = np.array([self.F.pt(A, z * self.s) for z in zs])
        return surf(P, True, cap0=self.p(0, 0.4, z0 - 0.04), cap1=self.p(0, 0, min(top + 0.12, 1.06)), out=self.c)


def face_mat(H, skin="#e0a070", blush="#d8705a", shade_="#a85a40", eye_x=0.41, eye_z=-0.10, eye_r=0.215,
             iris="#4a2a18", look=0.0, angry=0.5, mouth="smirk", mouth_z=-0.60, hair=None, hairline=0.45,
             side=0.0, extra=None, lid="#2a1810", white="#f6efe2", tall=1.0, layers=()):
    """Skin with painted eyes, cheeks and mouth for head H."""
    s, c0 = H.s, H.c
    aa = 0.018

    def coords(t):
        q = (t.p - c0) / s
        return q[:, 0], q[:, 1], q[:, 2]

    def paint(t, c):
        x, y, z = coords(t)
        fr = sstep(0.25, 0.5, y)
        ax = np.abs(x)
        # warmth on cheeks and nose, shade under the jaw
        c = over(c, blush, np.exp(-(((ax - 0.55) / 0.22) ** 2 + ((z + 0.42) / 0.14) ** 2)) * fr * 0.55)
        c = over(c, shade_, sstep(-0.3, -0.9, t.n[:, 2]) * 0.6)
        c = over(c, shade_, np.exp(-(((ax - eye_x) / 0.3) ** 2 + ((z - eye_z - 0.12) / 0.16) ** 2)) * fr * 0.35)
        # eyes
        ex, ez = ax - eye_x, z - eye_z
        rx, rz = eye_r, eye_r * 0.9 * tall
        # upper lid slopes down toward the nose when angry
        lidz = rz * (0.85 - 0.3 * angry) + ex * angry * 0.55 - 1.0 * ex * ex
        d_eye = np.maximum(sd_ell(ex, ez, 0, 0, rx, rz), ez - lidz)
        c = over(c, lid, fill(d_eye - 0.018, aa) * fr * 0.7)
        inside = fill(d_eye, aa) * fr
        c = over(c, white, inside)
        sgn = np.sign(x)
        ix = (x - sgn * eye_x) - look * rx + sgn * rx * 0.15
        iz = ez + rz * 0.05
        ir = rx * 0.58
        c = over(c, iris, fill(sd_ell(ix, iz, 0, 0, ir, ir * 1.15), aa) * inside)
        c = over(c, "#120a08", fill(sd_ell(ix, iz, 0, 0.01, ir * 0.62, ir * 0.75), aa) * inside)
        c = over(c, "#ffffff", fill(sd_circ(ix, iz, ir * 0.35, ir * 0.4, ir * 0.3), aa) * inside)
        # bold upper lash line
        lash = np.maximum(np.abs(ez - lidz - 0.015) - 0.035 - 0.015 * sstep(-rx, rx, ex), np.abs(ex - 0.02) - rx * 1.12)
        lash = np.maximum(lash, sd_ell(ex, ez, 0.01, 0, rx * 1.2, rz * 1.35))
        c = over(c, lid, fill(lash, aa) * fr)
        # mouth
        mz = z - mouth_z
        if mouth == "smirk":
            d = sd_path(x, mz, [(-0.22, 0.0), (-0.05, -0.015), (0.14, 0.0), (0.25, 0.05)], [0.016, 0.024, 0.024, 0.014])
            c = over(c, "#6a2a20", fill(d, aa) * fr)
            c = over(c, shade_, fill(sd_ell(x, mz, 0.02, -0.1, 0.12, 0.03), 0.03) * fr * 0.5)
        elif mouth == "frown":
            d = sd_path(x, mz, [(-0.25, -0.07), (-0.12, 0.0), (0.12, 0.0), (0.25, -0.07)], [0.016, 0.028, 0.028, 0.016])
            c = over(c, "#5a2218", fill(d, aa) * fr)
            c = over(c, shade_, fill(sd_ell(x, mz, 0, -0.11, 0.13, 0.035), 0.03) * fr * 0.5)
        elif mouth == "grit":
            d = sd_box(x, mz + 0.6 * x * x, 0, 0, 0.24, 0.07, 0.05)
            c = over(c, "#4a1810", fill(d - 0.025, aa) * fr)
            c = over(c, "#f2e8d4", fill(d, aa) * fr)
            c = over(c, "#8a6a58", line(mz + 0.6 * x * x, 0.008, aa) * fill(d, aa) * fr)
        elif mouth == "roar":
            d = sd_ell(x, mz, 0, -0.02, 0.26, 0.15)
            c = over(c, "#3a100c", fill(d, aa) * fr)
            c = over(c, "#f2e8d4", fill(np.maximum(d + 0.01, 0.05 - mz), aa) * fr)
            c = over(c, "#a83a30", fill(np.maximum(d + 0.02, sd_ell(x, mz, 0, -0.14, 0.16, 0.07)), aa) * fr)
        if hair is not None:
            c = over(c, hair, hair_mask(t))
        if extra:
            c = extra(t, c, x, y, z)
        return c

    def hair_mask(t):
        x, y, z = coords(t)
        ang = np.abs(np.arctan2(x, y))
        # hairline drops from the forehead past the temples to the nape
        hl = hairline - (hairline + 0.8) * sstep(1.0, 2.3, ang) - side * np.exp(-((ang - 1.3) / 0.13) ** 2)
        return sstep(hl - 0.03, hl + 0.03, z)

    base = Mat(skin, "skin", amount=0.25, dark=shade_, over=paint)
    return (base, list(layers)) if layers else base


def nose(H, mt, z=-0.32, size=1.05, out=0.17):
    k = size * H.s
    b = H.f(0, z)
    # bridge, tip and underside as a small wedge
    rows = [(0.14, 0.06, -0.01), (0.05, 0.10, 0.5), (-0.03, 0.15, 1.0), (-0.09, 0.14, 0.5)]
    P = []
    for dz, w, o in rows:
        q = H.f(0, z + dz * size)
        y = q[1] + out * o * H.s
        P.append([q + (-w * 1.3 * k, -0.04 * k, 0), (q[0] - w * 0.8 * k, y - 0.05 * k, q[2]), (q[0], y, q[2]),
                  (q[0] + w * 0.8 * k, y - 0.05 * k, q[2]), q + (w * 1.3 * k, -0.04 * k, 0)])
    P.append([H.f(x * size, z - 0.13 * size, -0.02) for x in (-0.12, -0.06, 0, 0.06, 0.12)])
    m = surf(P, False, out=b - (0, 0.3 * H.s, 0))
    H.S.add(m, "head", mt, texel=1.5)


def brows(H, mt, x=0.41, z=0.15, w=0.25, th=0.07, angry=0.5, out=0.04):
    s = H.s
    pts = [H.f(x - w, z - 0.08 * angry, out * 0.5), H.f(x - w * 0.2, z + 0.01, out), H.f(x + w * 0.6, z + 0.05 * angry + 0.02, out * 0.8),
           H.f(x + w * 1.1, z + 0.04 * angry - 0.02, 0.0)]
    m = sweep(pts, [(th * 1.0 * s, 0.06 * s), (th * 1.05 * s, 0.07 * s), (th * 0.8 * s, 0.06 * s), (th * 0.3 * s, 0.03 * s)], 4, side=(0, 0, 1), phase=45, cap1=False)
    H.S.add(m, "head", mt, sym=True, texel=1.5)


def ears(H, mt, z=-0.18, size=1.0, deg=98, inner="#a85a40"):
    c = H.a(deg, z, -0.03)
    r = V(0.11, 0.16, 0.22) * H.s * size
    M = rotm(-10, 12, -20)
    m = ball2((0, 0, 0), r, 6, 4)
    H.S.add(m, "head", shade(mt, lambda t, col: over(col, inner, fill(sd_ell(t.y, t.z, 0.1 * r[1], 0, r[1] * 0.5, r[2] * 0.55), r[1] * 0.2) * (t.x > 0))),
            sym=True, M=M, t=c + V(0.07, 0, 0) * H.s)


# ================================================================ posing
POLE_W, POLE_S = V(0.7, -0.5, -0.6), V(0.8, -0.4, -0.6)


def G(pos, d, e=(0, 0, -1), pole=None, w=0.0, st=0.0):
    """A grip: where the held gear is, where its +z points and where its +y
    faces. pole x is outward. `st` steadies the grip against the turn of the
    chest; w=1 puts it in world space."""
    return dict(pos=V(pos), M=basis(d, e), pole=V(POLE_W if pole is None else pole), w=w, st=st, free=0.0)


def Gm(pos, d, e=(0, 0, -1), **kw):
    """The grip G mirrored for the other hand."""
    return G(V(pos) * MX, V(d) * MX, V(e) * MX, **kw)


def Sh(pos, n, up=(0, 0, 1), pole=None, w=0.0, st=0.0):
    """A shield hold: centre, facing and up."""
    return dict(pos=V(pos), M=facing(n, up), pole=V(POLE_S if pole is None else pole), w=w, st=st, free=1.0)


def moved(g, dpos=(0, 0, 0), rot=None, **kw):
    o = dict(g)
    o["pos"] = g["pos"] + V(dpos)
    if rot is not None:
        o["M"] = (rotm(*rot) if np.shape(rot) == (3,) else rot) @ g["M"]
    o.update(kw)
    return o


def vslerp(a, b, w, via=None):
    a, b = norm(a), norm(b)
    if via is not None:
        # quadratic path through the neighbourhood of `via`
        c = norm(via) * 2 - (a + b) * 0.5
        return norm((1 - w) ** 2 * a + 2 * w * (1 - w) * c + w * w * b)
    R = between(a, b)
    return slerp(np.eye(3), R, w) @ a


def mixg(a, b, w):
    if w <= 0:
        return a
    if w >= 1:
        return b
    o = {n: lerp(a[n], b[n], w) for n in ("pos", "pole", "w", "st", "free")}
    A, B = a["M"], b["M"]
    via = b.get("via")
    if via is None:
        o["M"] = slerp(A, B, w)
    else:
        # carry the main axis along a chosen path and roll about it
        d = vslerp(A[:, 2], B[:, 2], w, via)
        e0 = between(A[:, 2], d) @ A[:, 1]
        e1 = between(B[:, 2], d) @ B[:, 1]
        o["M"] = basis(d, slerp(np.eye(3), between(e0, e1), w) @ e0)
    if "arc" in b:
        o["pos"] = o["pos"] + V(b["arc"]) * math.sin(math.pi * w)
    return o


def via(g, d=None, arc=None):
    """Route the move into grip g through direction d and bulge arc."""
    o = dict(g)
    if d is not None:
        o["via"] = V(d)
    if arc is not None:
        o["arc"] = V(arc)
    return o


DEFAULT = dict(hip=(0, 0, 0), hr=(0, 0, 0), tr=(0, 0, 0), hd=(0, 0, 0), look=0.6,
               fR=(0, 0, 0), fL=(0, 0, 0), rR=(0, 0, 0), rL=(0, 0, 0), kR=(0.2, 1, 0.1), kL=(0.2, 1, 0.1), plant=1.0)


def K(base=None, **kw):
    """A key pose. hip offset; hr hips, tr torso, hd head as (pitch, roll,
    yaw); fR/fL foot offsets; rR/rL foot (pitch, roll, yaw); kR/kL knee
    poles (x outward); R/L grips. Other keys are free channels."""
    o = {k: (V(v) if np.ndim(v) else v) for k, v in DEFAULT.items()} if base is None else dict(base)
    if base is not None:
        for s in "RL":
            if s in o and ("via" in o[s] or "arc" in o[s]):
                o[s] = {n: v for n, v in o[s].items() if n not in ("via", "arc")}
    for k, v in kw.items():
        o[k] = v if isinstance(v, dict) or np.ndim(v) == 0 else V(v)
    return o


def plus(k, **kw):
    o = dict(k)
    for n, v in kw.items():
        if isinstance(o.get(n), dict):
            o[n] = moved(o[n], v)
        else:
            o[n] = o.get(n, 0.0) + (V(v) if np.ndim(v) else v)
    return o


def mixk(a, b, w):
    if w <= 0:
        return a
    if w >= 1:
        return b
    o = {}
    for n in a.keys() | b.keys():
        x, y = a.get(n, 0.0), b.get(n, 0.0)
        o[n] = mixg(x, y, w) if isinstance(x, dict) else lerp(x, y, w)
    return o


EASE = {"s": ease, "l": lambda u: u, "o": lambda u: 1 - (1 - u) ** 2, "O": lambda u: 1 - (1 - u) ** 3,
        "i": lambda u: u * u, "I": lambda u: u ** 3, "io": lambda u: 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2}


def track(*ks):
    """track((t, key), (t, key, ease), ...) -> fn(t). The ease shapes the
    move into that key."""
    ks = [(k[0], k[1], EASE[k[2]] if len(k) > 2 else ease) for k in ks]

    def f(t):
        if t <= ks[0][0]:
            return ks[0][1]
        for (t0, a, _), (t1, b, e) in zip(ks, ks[1:]):
            if t <= t1:
                return mixk(a, b, e(cl((t - t0) / max(t1 - t0, 1e-9))))
        return ks[-1][1]
    return f


def angle_of(R):
    return math.degrees(math.acos(cl((np.trace(R) - 1) / 2, -1, 1)))


def limit(A, B, most):
    """Turn from A toward B by at most `most` degrees, softly."""
    a = angle_of(A.T @ B)
    if a < 1e-3:
        return B
    return slerp(A, B, most * math.tanh(a / most) / a)


def _body(self, p, k):
    p.move("hips", *k["hip"])
    p.rot("hips", *k["hr"])
    self.torso(p, *k["tr"], look=k["look"])
    p.rot("head", *k["hd"])
    return p


def _apply(self, p, k):
    """Pose the skeleton from a key."""
    self.body(p, k)
    for s, sx in (("R", 1), ("L", -1)):
        r = k["r" + s]
        tgt = self.an * [sx, 1, 1] + k["f" + s]
        roll = k.get("plant", 1.0)
        if roll > 0 and r[0] != 0:
            o = foot_roll(self, r[0])
            tgt = tgt + rotm(0, 0, r[2]) @ o * roll
        pole = k["k" + s] * [sx, 1, 1]
        hp = p.where(f"thigh.{s}")
        d = tgt - hp
        n = np.linalg.norm(d)
        if n < self.leg * 0.5:  # never fold the leg flat
            tgt = hp + d / n * self.leg * 0.5
        p.reach(f"thigh.{s}", f"shin.{s}", f"foot.{s}", tgt, pole, rotm(*r))
    for s in ("R", "L"):
        if s in k and s in self.mounts:
            self.grip_to(p, s, k[s])
    if self.shoulders:
        for s in ("R", "L"):
            R = p.R[p.i(f"arm.{s}")]
            d0 = norm(self.el - self.sh) * [1 if s == "R" else -1, 1, 1]
            sw = between(d0, R @ d0)
            p.set(f"pad.{s}", slerp(np.eye(3), sw, self.pad_follow))
    self.swing_flaps(p, k)
    for fn in self.extra:
        fn(p, k)
    return p


def _frame_of(self, p, g):
    """World placement of a grip."""
    C = p.grot("chest")
    piv = V(0, self.chestp[1], self.shz - 0.05)
    Cs = slerp(C, np.eye(3), g["st"]) if g["st"] > 0 else C
    pos = p.where("chest", piv) + Cs @ (g["pos"] - piv)
    M, pole = Cs @ g["M"], Cs
    if g["w"] > 0:
        pos = lerp(pos, g["pos"], g["w"]); M = slerp(M, g["M"], g["w"]); pole = slerp(Cs, np.eye(3), g["w"])
    return pos, M, pole


def _grip_to(self, p, s, g):
    mt = self.mounts[s]
    sx = 1 if s == "R" else -1
    pos, M, Fr = self.frame_of(p, g)
    pole = Fr @ (g["pole"] * [sx, 1, 1])
    D = M @ mt["F"].T  # rotation of the gear from rest
    wr, gr = self.wr * [sx, 1, 1], self.grip * [sx, 1, 1]
    fd = self.fd * [sx, 1, 1]
    arm, fore, hnd, prp = f"arm.{s}", f"fore.{s}", f"hand.{s}", f"prop.{s}"
    hold = pos - D @ (mt["g"] - gr)  # where the fist centre goes
    free = g["free"]
    ax0 = mt["axis"]  # rest direction of the fist's grip axis

    def natural(Fm):
        f = Fm @ fd
        a0 = Fm @ ax0
        a1 = D @ ax0
        a1p = a1 - f * np.dot(a1, f)
        a0p = norm(a0 - f * np.dot(a0, f))
        n = np.linalg.norm(a1p)
        if n < 1e-4:
            return Fm
        a1p = a1p / n
        tw = math.degrees(math.atan2(np.dot(np.cross(a0p, a1p), f), np.dot(a0p, a1p)))
        tw *= sm(0.15, 0.6, n) * (1 - sm(120, 175, abs(tw))) * (1 - free)
        return axis_angle(f, tw) @ Fm

    guess = hold - (D @ (gr - wr)) * (1 - free) - norm(hold - p.where(arm)) * self.handr * free
    for _ in range(2):
        p.reach(arm, fore, hnd, guess, pole)
        Fm = p.grot(fore)
        N = natural(Fm)
        Hm = slerp(limit(N, D, mt["bend"]), N, free) if free < 1 else N
        guess = hold - Hm @ (gr - wr)
    p.reach(arm, fore, hnd, guess, pole)
    Fm = p.grot(fore)
    N = natural(Fm)
    Hm = slerp(limit(N, D, mt["bend"]), N, free) if free < 1 else N
    # the forearm takes half the twist of the wrist
    tw = twist_of(Fm.T @ Hm, fd)
    tw *= 1 - sm(120, 175, abs(tw))
    p.orient(fore, Fm @ axis_angle(fd, tw * 0.5))
    p.orient(hnd, Hm)
    fist = p.where(hnd, gr)
    at = fist + D @ (mt["g"] - gr)
    if "loose" in g:
        at, lM = g["loose"]
        D = lM @ mt["F"].T
    p.place(prp, at, D)


def _flap(self, name, pivot, tip, drive, parent="hips", gain=0.8):
    """A hanging panel on its own bone. drive: 'F', 'B', 'R', 'L' or a
    corner such as 'FR'."""
    self.m.bone(name, parent, pivot, tip, upper=0.0)
    self.flaps.append((name, drive, gain))
    return name


def _swing_flaps(self, p, k):
    if not self.flaps:
        return
    G_, H_ = p.world()
    Hm = G_[p.i("hips")]
    ang = {}
    for s, sx in (("R", 1), ("L", -1)):
        d = Hm.T @ (H_[p.i(f"shin.{s}")] - H_[p.i(f"thigh.{s}")])
        r = self.kn - self.hp
        fwd = math.degrees(math.atan2(d[1], -d[2]) - math.atan2(r[1], -r[2]))
        out = math.degrees(math.atan2(d[0] * sx, -d[2]))
        ang[s] = (cl(fwd, -60, 75), cl(out, -20, 40))
    lift = k.get("lift", 0.0)
    sway = k.get("sway", 0.0)
    calm = 1 - k.get("calm", 0.0)
    press = k.get("press", 0.0)  # > 0 lying on the back, < 0 on the front
    for name, drive, g in self.flaps:
        fR, fL = ang["R"][0], ang["L"][0]
        g = g * calm
        if press:
            if drive[0] == "B":
                p.rot(name, -28 * max(press, 0) + 12 * min(press, 0))
            elif drive[0] == "F":
                p.rot(name, 12 * max(press, 0) - 28 * min(press, 0))
        if drive in ("F", "FR", "FL"):
            f = max(fR, fL) if drive == "F" else max(ang[drive[1]][0], 0.5 * max(fR, fL))
            p.rot(name, -max(f, 0) * g - lift * 0.3, sway * 0.5)
        elif drive in ("B", "BR", "BL"):
            f = min(fR, fL) if drive == "B" else min(ang[drive[1]][0], 0.5 * min(fR, fL))
            p.rot(name, -min(f, 0) * g + lift, sway * 0.5)
        elif drive in ("R", "L"):
            f, o = ang[drive]
            sx = 1 if drive == "R" else -1
            p.rot(name, -f * g * 0.6 + lift * 0.5, -sx * (max(o, 0) * g + abs(f) * 0.12 * g + lift * 0.3))


def _samples(self):
    """Rest points and their main bone, for resting the body on the floor."""
    if not self.ground:
        V_, J_ = [], []
        for part in self.m.parts:
            v = part.mesh.v
            idx = np.unique(np.concatenate([np.arange(0, len(v), max(1, len(v) // 50)), v.argmin(0), v.argmax(0)]))
            v = v[idx]
            W = self.m.weights(v, *part.W) if isinstance(part.W, tuple) else part.W[idx]
            V_.append(v); J_.append(W.argmax(1))
        for sc in self.m.sculpts:
            for op, sh, b, _, _ in sc.items:
                if op != "add" or not isinstance(b, str):
                    continue
                c, h = (sh.lo + sh.hi) / 2, (sh.hi - sh.lo) / 2 * 0.8
                pts = np.array([c + h * d for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))])
                V_.append(pts); J_.append(np.full(6, self.m.index[b]))
        self.ground = (np.vstack(V_), np.concatenate(J_), np.array([b.head for b in self.m.bones]))
    return self.ground


def _posed(self, p, only=None, skip=()):
    v, j, heads = self._samples()
    sel = np.ones(len(v), bool)
    if only is not None:
        sel = np.isin(j, [self.m.index[b] for b in only])
    if skip:
        sel &= ~np.isin(j, [self.m.index[b] for b in skip if b in self.m.index])
    G_, H_ = p.world()
    jj = j[sel]
    return np.einsum("nij,nj->ni", G_[jj], v[sel] - heads[jj]) + H_[jj]


Soldier.apply = _apply
Soldier.body = _body
Soldier.frame_of = _frame_of
Soldier.grip_to = _grip_to
Soldier.flap = _flap
Soldier.swing_flaps = _swing_flaps
Soldier._samples = _samples
Soldier.posed = _posed
Soldier.pad_follow = 0.45


# ================================================================ motion
def hermite(u, ks):
    """Smooth path through (u, value) keys; values are arrays. Ends keep
    the given tangents when ks entries carry a third item."""
    ts = [k[0] for k in ks]
    vs = [np.asarray(k[1], float) for k in ks]
    n = len(ks)

    def tan(i):
        if len(ks[i]) > 2:
            return np.asarray(ks[i][2], float)
        a, b = max(i - 1, 0), min(i + 1, n - 1)
        return (vs[b] - vs[a]) / (ts[b] - ts[a])
    i = int(cl(np.searchsorted(ts, u, side="right") - 1, 0, n - 2))
    h = ts[i + 1] - ts[i]
    t = cl((u - ts[i]) / h)
    return ((2 * t ** 3 - 3 * t ** 2 + 1) * vs[i] + (t ** 3 - 2 * t ** 2 + t) * h * tan(i)
            + (-2 * t ** 3 + 3 * t ** 2) * vs[i + 1] + (t ** 3 - t ** 2) * h * tan(i + 1))


def foot_roll(S, pitch, toe=None, heel=0.06):
    """Ankle offset that keeps the toe (pitch > 0) or heel planted."""
    toe = S.toe[1] - S.an[1] + 0.02 if toe is None else toe
    piv = V(0, toe if pitch > 0 else -heel, -S.ankle)
    return piv - rotm(pitch) @ piv


def run_foot(S, u, stride, duty, lift, kick=1.0, reach=0.03, push=32, land=-12, bias=0.0):
    """Ankle offset and pitch of one foot at phase u of a run; u=0 is
    touchdown. `lift` is the ankle's rise at the top of the swing."""
    A = stride * duty
    y0, y1 = A / 2 + bias, -A / 2 + bias
    if u < duty:
        s = u / duty
        pt = keys(s, (0, land), (0.25, 0), (0.55, 0), (1, push))
        return V(0, lerp(y0, y1, s), 0) + foot_roll(S, pt), pt
    s = (u - duty) / (1 - duty)
    v = -stride * (1 - duty)  # ground speed in swing units
    a, b = V(0, y1, 0) + foot_roll(S, push), V(0, y0, 0) + foot_roll(S, land)
    path = [(0.0, (a[1], a[2], push), (v * 0.6, 0.25, 60)),
            (0.28, (a[1] - 0.03 * kick, max(a[2] + 0.03, lift * (0.7 + 0.3 * kick)), push + 22 * kick)),
            (0.58, (lerp(a[1], b[1], 0.5), lift * 0.85, 20)),
            (0.85, (b[1] + reach, lift * 0.5, land - 4)),
            (1.0, (b[1], b[2], land), (v * 0.6, -0.15, 0))]
    y, z, pt = hermite(s, path)
    return V(0, y, max(z, 0.0)), pt


class Act:
    """Builds the clips of a soldier around its idle stance."""

    def __init__(self, S, idle):
        self.S, self.m, self.idle = S, S.m, idle
        self.post = []
        self.late = []  # run after a dying body is kept above the floor

    def clip(self, name, dur, fn, loop=False, **meta):
        n = max(2, round(dur * 24))
        dur = n / 24
        if "hit" in meta:
            meta["hit"] = round(meta["hit"], 4)

        def run(p, t):
            k = fn(t)
            self.S.apply(p, k)
            for f in self.post:
                f(p, k, name, t)
            return p
        self.m.clip(name, dur, run, loop, **meta)
        return self

    def keyed(self, name, dur, ks, mod=None, step=0.035, **meta):
        tr = track(*ks)

        def f(t):
            k = tr(t)
            if step:
                k = steps(k, tr, t, step)
            return mod(dict(k), t) if mod else k
        return self.clip(name, dur, f, **meta)

    def run(self, stride, dur, body, duty=0.36, lift=0.11, drop=0.05, bob=0.03, sway=0.015, twist=10, roll=4,
            lean=14, nod=3, width=-0.01, arms=None, **kw):
        """A brisk run. `body` is the base key; arms(k, t, c, b) adjusts it,
        with c = 1 when the right foot leads and b = 1 at the top of flight."""
        S = self.S

        def f(t):
            k = dict(body, plant=0.0)
            for s, ph, sx in (("R", 0.0, 1), ("L", 0.5, -1)):
                o, pt = run_foot(S, (t + ph) % 1.0, stride, duty, lift, **kw)
                k["f" + s] = o + V(width * sx, 0, 0)
                k["r" + s] = V(pt, 0, 0)
                k["k" + s] = V(0.12, 1, 0.6)
            c = math.cos(TAU * (t + 0.06))
            b = -math.cos(2 * TAU * (t - duty / 2))  # lowest at mid stance
            side = math.cos(TAU * (t - duty / 2))
            k["hip"] = body["hip"] + V(sway * side, 0, -drop + bob * b)
            k["hr"] = body["hr"] + V(0, -roll * side, twist * c)
            k["tr"] = body["tr"] + V(lean - nod * b, roll * 0.8 * side, -twist * 1.9 * c)
            k["hd"] = body["hd"] + V(nod * 0.8 * math.cos(2 * TAU * (t - duty / 2 - 0.06)), 0, 0)
            k["lift"] = body.get("lift", 0.0) + 8 + 5 * b
            k["sway"] = 5 * side
            k["cyc"], k["spd"] = t, 1.0
            return arms(k, t, c, b) if arms else k
        return self.clip("walk", dur, f, loop=True, stride=stride)

    def breathe(self, dur, fn):
        def f(t):
            k = dict(self.idle)
            k["cyc"] = t
            return fn(k, t)
        return self.clip("idle", dur, f, loop=True)


def steps(k, tr, t, h=0.04, eps=0.05):
    """Lift feet while a track moves them, so that they step, not slide."""
    a, b = tr(max(0, t - eps)), tr(min(1, t + eps))
    k = dict(k)
    for s in "RL":
        d = np.linalg.norm((b["f" + s] - a["f" + s])[:2])
        if d > 1e-4:
            k["f" + s] = k["f" + s] + V(0, 0, h * min(1, d / 0.025))
    return k


def to_world(S, k):
    """The same key with its grips given in world space."""
    p = S.body(S.m.pose(), k)
    o = dict(k)
    for s, sx in (("R", 1), ("L", -1)):
        if s in k:
            g = dict(k[s])
            pos, M, Fr = S.frame_of(p, g)
            g.update(pos=pos, M=M, pole=(Fr @ (g["pole"] * [sx, 1, 1])) * [sx, 1, 1], w=1.0, st=0.0)
            o[s] = g
    return o


# ---------------------------------------------------------------- falling
def settle(S, k, sink=0.012, span=25, upper=("chest", "head")):
    """Tilt and lower a lying key until hips and shoulders both rest."""
    base = {n: v for n, v in k.items() if n not in ("R", "L")}
    best = None
    for d in np.linspace(-span, span, 26):
        q = plus(base, hr=(d, 0, 0))
        p = S.apply(S.m.pose(), q)
        a = S.posed(p, only=["hips"])[:, 2].min()
        b = S.posed(p, only=list(upper))[:, 2].min()
        if best is None or abs(a - b) < best[0]:
            best = (abs(a - b), d, min(a, b))
    _, d, lo = best
    return plus(k, hr=(d, 0, 0), hip=(0, 0, -lo - sink))


def rest_on_floor(S, side, xy, M, lift=0.0):
    """World position that lays the gear of `side` on the floor at xy."""
    mt = S.mounts[side]
    v, j, heads = S._samples()
    i = S.m.index[f"prop.{side}"]
    q = (v[j == i] - heads[i]) @ mt["F"]  # gear space
    if mt["kind"] == "shield":
        q = q[q[:, 1] > -mt["off"] * 0.75]  # straps may sink in
    q = q @ M.T
    return V(xy[0], xy[1], -q[:, 2].min() + lift)


def flat_w(deg):
    """A weapon lying flat, pointing `deg` degrees from forward toward +x."""
    a = math.radians(deg)
    d = V(math.sin(a), math.cos(a), 0)
    return basis(d, (d[1], -d[0], 0))


def reach_to(S, k, s, off, z=None, pole=(0.3, 0, 1), like=None):
    """A limp hand at a world offset from its shoulder in key k."""
    p = S.body(S.m.pose(), k)
    pos = p.where(f"arm.{s}") + V(off)
    if z is not None:
        pos[2] = z
    src = like or k.get(s)
    M = src["M"] if src else np.eye(3)
    mt = S.mounts[s]
    sx = 1 if s == "R" else -1
    pos = pos + (M @ mt["F"].T) @ (mt["g"] - S.grip * [sx, 1, 1])
    return dict(pos=pos, M=M, pole=V(pole), w=1.0, st=0.0, free=1.0)


def death(act, dur, ks, land, drops=None, mod=None, skip=(), give=0.03):
    """Register a death clip. drops: {side: (t0, t1, xy, M, hop)} lets go of
    gear, which tumbles to rest on the floor."""
    S = act.S
    ks = [(k[0], to_world(S, k[1])) + tuple(k[2:]) for k in ks]
    tr = track(*ks)
    rel = {}
    for s, (t0, t1, xy, M, hop) in (drops or {}).items():
        p = S.apply(S.m.pose(), tr(t0))
        mt = S.mounts[s]
        rel[s] = (t0, t1, p.where(f"prop.{s}"), p.grot(f"prop.{s}") @ mt["F"], rest_on_floor(S, s, xy, M), M, hop)
    skip = [f"prop.{s}" for s in "RL"] + list(skip)
    has = {S.m.bones[i].name for i in np.unique(S._samples()[1])}

    def f(t):
        k = dict(tr(t))
        if mod:
            k = mod(k, t)
        for s, (t0, t1, p0, M0, p1, M1, hop) in rel.items():
            if t > t0:
                u = lin(t, t0, t1)
                h = 1 - (1 - u) ** 1.6
                pos = V(lerp(p0[0], p1[0], h), lerp(p0[1], p1[1], h), lerp(p0[2], p1[2], u * u) + hop * 4 * u * (1 - u))
                pos[2] += abs(bounce(t, t1, min(1.0, t1 + 0.16), 1.0)) * 0.03
                g = dict(k[s]); g["loose"] = (pos, slerp(M0, M1, ease(u)))
                k[s] = g
        return k

    def lift_limb(p, a, b, c, dz):
        A, B, C = p.where(a), p.where(b), p.where(c)
        M = p.grot(c)
        p.reach(a, b, c, C + V(0, 0, dz), B - (A + C) / 2, M)

    def post(p, k, name, t):
        if name == "death":
            # feet and hands give way before the whole body is lifted
            for s in "RL":
                for a, b, c in ((f"thigh.{s}", f"shin.{s}", f"foot.{s}"), (f"arm.{s}", f"fore.{s}", f"hand.{s}")):
                    if c not in has:
                        continue
                    for _ in range(2):
                        lo = S.posed(p, only=[b, c])[:, 2].min()
                        if lo >= -give * 0.5:
                            break
                        lift_limb(p, a, b, c, -give * 0.5 - lo)
            lo = S.posed(p, skip=skip)[:, 2].min()
            if lo < -give:
                p.move("hips", 0, 0, -give - lo)
            for f in act.late:
                f(p, k)
            for s in rel:
                if "loose" in k[s]:
                    at, M = k[s]["loose"]
                    p.place(f"prop.{s}", at, M @ S.mounts[s]["F"].T)
    act.post.append(post)
    return act.clip("death", dur, f, land=land)


# ================================================================ gear
def sword(S, side, L=0.46, w=0.042, th=0.014, grip=0.065, guard=0.1, blade=None, hilt=None, wrap=None,
          fancy=0.0, pommel=0.03):
    """An arming sword. L is blade length, w its half width."""
    z0 = grip + 0.012
    blade = blade or steel("#a4a8b2", "#646a78", "#e8ecf0", metal=0.7)
    hilt = hilt or gold()
    wrap = wrap or leather("#4a2e1c")

    # diamond section blade with a ridge
    st = [(0.0, 1.0, 1.0), (0.74, 0.88, 0.85), (0.88, 0.6, 0.65)]
    P = [[(th * b, 0, z0 + L * u), (0, w * a, z0 + L * u), (-th * b, 0, z0 + L * u), (0, -w * a, z0 + L * u)] for u, a, b in st]
    bl = surf(P, True, cap1=(0, 0, z0 + L), out=lambda q: q * [1, 1, 0] + [0, 0, 0.002]).flat()

    def bp(t, c):
        u = (t.z - z0) / L
        e = np.abs(t.y) / w
        c = c * (0.82 + 0.3 * sstep(0.0, 0.8, u))[:, None]
        c = over(c, "#f2f4f6", sstep(0.55, 0.8, e) * 0.55)
        fuller = fill(sd_box(t.y, u * L, 0, L * 0.3, w * 0.16, L * 0.26, w * 0.15), 0.003)
        c = over(c, "#5c606c", fuller * 0.6)
        if fancy:
            c = over(c, "#d8a030", fill(np.abs(t.y) * 1.0 + (u * L) * 0.5 - w * 0.75, 0.003) * (u < 0.2))
        return c
    S.gear(side, bl, shade(blade, bp), texel=1.3)

    # crossguard
    g = guard
    if fancy:
        o = [(-g, 0.035), (-g * 0.93, 0.0), (-g * 0.5, -0.012), (0, -0.022), (g * 0.5, -0.012), (g * 0.93, 0.0), (g, 0.035),
             (g * 1.08, 0.012), (g * 1.02, -0.03), (g * 0.6, -0.03), (0.02, -0.04), (-0.02, -0.04), (-g * 0.6, -0.03), (-g * 1.02, -0.03), (-g * 1.08, 0.012)]
        o = [(x, z + 0.012) for x, z in o]
    else:
        o = [(-g, -0.026), (-g * 0.8, -0.016), (g * 0.8, -0.016), (g, -0.026), (g * 1.04, 0.0), (g, 0.026), (g * 0.8, 0.016),
             (-g * 0.8, 0.016), (-g, 0.026), (-g * 1.04, 0.0)]
    cg = extrude(o, [(0.007, -0.018), (0, 0.0), (0.007, 0.018)])
    S.gear(side, cg.xf(rotm(0, 0, 90), (0, 0, z0)), hilt)
    if fancy:
        S.gear(side, join([on(pyr(0.022, 0.014), (0.016 * k, 0, z0 - 0.004), (k, 0, 0)) for k in (1, -1)]), hilt)

    # grip and pommel
    gr = lathe2([(0.018, -grip), (0.019, grip)], 5)
    S.gear(side, gr, shade(wrap, lambda t, c: c * (0.75 + 0.35 * ((t.z * 70 + np.arctan2(t.x, t.y) / TAU) % 1))[:, None]))
    r = pommel
    pm = lathe2([(r * 0.7, -grip - r * 1.6), (r * 1.05, -grip - r * 0.9), (r * 0.55, -grip + 0.004)], 6, cap0=(0, 0, -grip - r * 1.85))
    S.gear(side, pm.sharp(50), hilt)
    return z0 + L


def shield_back(col="#6a4a2e"):
    return Mat(col, "wood", axis=(0, 0, 1), amount=0.7,
               over=lambda t, c: c * (1 - 0.45 * line(((t.x + 0.5) / 0.07) % 1 - 0.5, 0.04, 0.03))[:, None])


def straps(S, side, off, mt=None, w=0.022):
    """Grip bar and arm strap on the back of a shield."""
    mt = mt or leather("#4a3020")
    bar = sweep([(0, 0.0, -0.09), (0, -off, -0.06), (0, -off, 0.06), (0, 0.0, 0.09)], [(w, 0.012)] * 4, 4, side=(1, 0, 0), cap0=False, cap1=False, phase=45)
    S.gear(side, bar, mt, texel=0.6)


def round_shield(S, side, R, face, rim, boss, boss_rim=None, bulge=0.035, th=0.03, rimw=0.03, seg=18, back=None):
    """Round shield in shield space. face(t, c) or a Mat painted in x, z."""
    def y(r):
        return bulge * (1 - (r / R) ** 2)

    def rev(prof, **kw):
        # profile (r, depth) revolved so that +z of the lathe becomes +y
        m = lathe2(prof, seg, **kw)
        return m.xf(np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float))
    ri = R - rimw
    f = rev([(ri + 0.004, y(ri)), (ri * 0.55, y(ri * 0.55))], cap1=(0, 0, y(0)))
    S.gear(side, f, face, texel=1.8)
    r = rev([(ri - 0.004, y(ri) - th), (R, -th * 0.8), (R, 0.008), (ri + 0.006, y(ri) + 0.014), (ri - 0.004, y(ri) - 0.002)],
            crease=(1, 2, 3))
    S.gear(side, r, rim, texel=1.2)
    A = np.linspace(0, TAU, seg, endpoint=False)
    b = Mesh([(0, y(0) - th, 0)] + [(ri * math.cos(a), y(ri) - th, ri * math.sin(a)) for a in A],
             [(0, 1 + i, 1 + (i + 1) % seg) for i in range(seg)])
    b = face_out(b, toward((0, -1, 0)))
    S.gear(side, b, back or shield_back(), texel=0.6)
    br = R * 0.24
    if boss_rim is not None:
        S.gear(side, on(lathe2([(br * 1.45, -0.006), (br * 1.36, 0.008), (br * 0.95, 0.01)], 10), (0, y(br * 1.2), 0), (0, 1, 0)), boss_rim)
    S.gear(side, on(dome(br, br * 0.8, 10, 3), (0, y(br), 0), (0, 1, 0)), boss)


def heater(w, h, peak=0.03, n=5, shoulder=0.4):
    """Heater shield outline, half width w and height h."""
    top, bot = h * 0.45, -h * 0.55
    zs = top - h * shoulder
    right = [(w, top - peak), (w, zs)]
    for i in range(1, n):
        u = i / n
        right.append((w * (1 - u ** 1.8) ** 0.8, zs + (bot - zs) * u))
    return ccw([(0, top)] + [(-x, z) for x, z in right] + [(0, bot)] + right[::-1])


def kite(S, side, outline, face, rim, bend=0.05, th=0.03, rimw=0.03, lip=0.012, back=None, c=(0, 0.0), texel=2.0, ao=0.6, lift=0.0):
    """A shaped shield, curved about the vertical. Returns depth(x, z) of
    its face so that bosses can be seated on it."""
    o = ccw(outline)
    W = np.abs(o[:, 0]).max()
    c = np.asarray(c, float)

    def dep(x, z=0.0):
        return -bend * (np.asarray(x) / W) ** 2

    def P3(q, d):
        q = np.asarray(q, float)
        return np.stack([q[:, 0], dep(q[:, 0]) + d, q[:, 1]], 1)
    inner = inset(o, rimw)

    def fan(q, d, rings, out):
        R = [P3(lerp(q, c, f), d) for f in rings]
        m = surf(R, True, np.array([lerp(q, c, f) for f in rings]), cap1=P3([c], d)[0], out=toward((0, out, 0)), seam=False)
        return m
    fm = fan(inset(o, rimw * 0.8), 0.0, (0, 0.5), 1)
    S.gear(side, lift_n(fm, k=lift) if lift else fm, face, texel=texel, ao=ao)
    S.gear(side, fan(inner, -th, (0,), -1), back or shield_back(), texel=0.6)
    prof = [(rimw, -th), (0.0, -th), (-0.003, lip * 0.5), (rimw - 0.008, lip), (rimw + 0.002, -0.003)]
    R = [P3(inset(o, d), y) for d, y in prof]
    m = surf(R, True, seam=False, crease=(1, 2, 3))
    # the profile runs from the back, around the outside, to the front
    S.gear(side, face_out(m, lambda q: np.stack([q[:, 0] - c[0], (q[:, 1] - dep(q[:, 0]) + th * 0.4) * 3, q[:, 2] - c[1]], 1)), rim, texel=1.2)
    return dep


def densify(o, step):
    o = np.asarray(o, float); out = []
    for i in range(len(o)):
        a, b = o[i], o[(i + 1) % len(o)]
        n = max(1, int(math.ceil(np.linalg.norm(b - a) / step)))
        out += [lerp(a, b, j / n) for j in range(n)]
    return np.array(out)


# ================================================================ clothing
def band(F, z0, z1, off, th=0.012, seg=14, lip=0.006, zf=None, arc=None):
    """A raised belt around form F."""
    return F.mesh([z0, z0 + lip, z1 - lip, z1], seg, [off - th, off, off, off - th], arc=arc, zf=zf, crease=(1, 2))


def panel(F, a0, a1, z0, length, flare=0.05, off=0.012, nu=4, nv=3, hem=None, bulge=0.0, fold=0.0, nf=2, taper=0.0, curve_=1.0):
    """A cloth panel hanging from form F between angles a0..a1 (degrees).
    hem(u) scales the length across the panel. uv: u across, v down."""
    def fn(u, v):
        mid, half = (a0 + a1) / 2, (a1 - a0) / 2 * (1 - taper * v)
        a = math.radians(mid + (u * 2 - 1) * half)
        L = length * (hem(u) if hem else 1.0)
        top = F.pt(a, z0, off)
        d = norm((top - F.c - V(0, F.sec(z0)[3], z0)) * [1, 1, 0])
        r = flare * v ** curve_ + bulge * math.sin(math.pi * u) * v + fold * math.sin(u * nf * TAU) * v
        return top + d * r - V(0, 0, L * v)
    return patch(fn, nu, nv, out=radial((F.c[0], F.c[1])))


def hang(S, mesh, name, drive, z0, length, gain=0.8, parent="hips", root=0.25):
    """Hang a panel on its own flap bone."""
    top = mesh.v[mesh.v[:, 2] > z0 - 0.01].mean(0)
    bot = mesh.v[mesh.v[:, 2] < mesh.v[:, 2].min() + length * 0.3].mean(0)
    S.flap(name, top, V(bot[0], bot[1], z0 - length), drive, parent, gain)
    return lambda P: {name: sstep(0, root + 0.35, (z0 - P[:, 2]) / length), parent: 1 - sstep(0, root + 0.35, (z0 - P[:, 2]) / length)}


def trimmed(mt, trim, w=0.12, aspect=1.0, sides=True, top=False, wv=None, dark=0.35):
    """Cloth panel paint with a border along the sides and hem (uv space)."""
    wv = w * aspect if wv is None else wv

    def f(t, c):
        du = np.minimum(t.u, 1 - t.u) if sides else np.full(len(t.u), 9.0)
        dv = (1 - t.v) if not top else np.minimum(t.v, 1 - t.v)
        d = np.minimum(du / w, dv / wv) - 1
        c = c * (1 - dark * sstep(0.6, 0.0, d))[:, None]
        tc = rgb(trim) * (0.8 + 0.35 * sstep(0, -0.5, d) - 0.25 * sstep(-0.7, -1, d))[:, None]
        return c + (tc - c) * fill(d, 0.08)[:, None]
    return shade(mt, f)


def buckle(S, p, n, w, h, mt, bone="hips", inner=None):
    o = [(-w, -h), (w, -h), (w, h), (-w, h)]
    F = facing(n)
    m = extrude(o, [(0, -0.006), (0, 0.006), (0.005, 0.012)], back=False)

    def f(t, c):
        d = sd_box(t.x, t.z, 0, 0, w * 0.62, h * 0.55, 0.003)
        c = over(c, inner or "#3a2414", fill(d, 0.002))
        return over(c, "#c8a050", fill(sd_box(t.x, t.z, w * 0.2, 0, w * 0.5, h * 0.12), 0.002))
    S.add(m, bone, shade(mt, f), M=F, t=p, texel=2)


def gild(c, f, x, y, col="#d0a040", dark="#6a4010", light="#f8e090", e=0.02, aa=0.012, shadow=0.6):
    """Paint a raised gilt emblem from a 2D distance function f(x, y)."""
    d = f(x, y)
    c = over(c, "#0c1020", fill(f(x - e * 0.8, y + e * 0.8) - e * 0.6, e) * shadow)
    g = (f(x - e, y + e) - f(x + e, y - e)) / (2 * e)  # > 0 on upper left edges
    k = np.clip(g, -1, 1) * sstep(-e * 3, 0, d)
    base = np.broadcast_to(rgb(col), c.shape)
    base = over(base, light, np.maximum(k, 0) * 0.8)
    base = over(base, dark, np.maximum(-k, 0) * 0.8)
    return c + (base - c) * fill(d, aa)[:, None]


# ================================================================ plate armour
def plate(c="#80838c", **kw):
    """Polished plate with a soft painted sheen."""
    kw.setdefault("metal", 0.6)
    return steel(c, **kw)


def pauldron(r, seg=10, lames_=1, drop=0.55, long=1.2, trimw=0.16, flare=1.08):
    """Layered shoulder plate in a frame with +z up and +x outward.
    Returns (plates, trims)."""
    A = np.linspace(0, TAU, seg, endpoint=False)

    def rim(a, k=1.0):
        # hangs lowest on the outside, rises toward the neck
        o = math.cos(a)
        return (-drop * (0.3 + 0.7 * (o * 0.5 + 0.5)) ** 1.5 + 0.2 * max(-o, 0)) * k

    def ringp(sc, z, k=1.0, dz=0.0):
        return [(r * sc * math.cos(a), r * sc * long * math.sin(a), r * (z + rim(a, k) + dz)) for a in A]
    P = [ringp(1.0, 0.05), ringp(0.95, 0.32, 0.6), ringp(0.74, 0.58, 0.3), ringp(0.42, 0.72, 0.1)]
    plates = [surf(P, True, cap1=(0, 0, r * 0.77), out=(0, 0, 0))]
    T = [ringp(0.85, 0.0, dz=0.0), ringp(flare, 0.0, dz=-0.08), ringp(flare - 0.02, 0.0, dz=trimw * 0.6), ringp(0.97, 0.05, 0.92, dz=trimw)]
    trims = [surf(T, True, out=(0, 0, r * 0.1), crease=(1, 2))]
    for i in range(lames_):
        B = np.linspace(-1.8, 1.8, 6)
        z0 = -0.3 - 0.26 * i
        sc = 0.96 - 0.08 * i

        def arc(s_, z, dz=0.0):
            return [(r * (s_ * math.cos(a) + 0.14 * (i + 1)), r * s_ * long * 0.92 * math.sin(a), r * (z + rim(a) * 0.8 + dz + 0.3 * (abs(a) / 1.8) ** 2)) for a in B]
        plates.append(surf([arc(sc * 1.05, z0 + 0.05), arc(sc * 0.98, z0 + 0.25), arc(sc * 0.8, z0 + 0.5)], False, out=(0, 0, r * z0)))
        trims.append(surf([arc(sc * 0.92, z0, -0.03), arc(sc * 1.12, z0, -0.04), arc(sc * 1.05, z0, trimw * 0.8)], False, out=(0, 0, r * (z0 + 0.1)), crease=(1,)))
    return join(plates), join(trims)


def knee(r, seg=8):
    """A pointed cop facing +z."""
    return lathe2([(r * 1.05, -r * 0.15), (r * 0.8, r * 0.4)], seg, cap1=(0, 0, r * 0.72))


def dressed(S, L, rows, mats, w, seg=8, n=2.0, texel=1.0, sym=True, phase=0.0):
    """One limb surface in several materials. rows: (s, off, label, hard);
    label names the material of the span that follows the row, and hard
    creases the row. Spans labelled None are left out."""
    ss = [r[0] for r in rows]; offs = [r[1] for r in rows]
    hard = [i for i, r in enumerate(rows) if len(r) > 3 and r[3]]
    m = L.mesh(ss, seg, offs, n=n, crease=hard, phase=phase)
    # tag faces by the span their midpoint falls in
    labels = []
    for r in rows[:-1]:
        if r[2] not in labels:
            labels.append(r[2])
    def which(c, uv):
        i = np.clip(np.round(uv[:, 1] * (len(ss) - 1) - 0.5).astype(int), 0, len(ss) - 2)
        return np.array([labels.index(rows[j][2]) for j in i])
    for i, part in split(m, which).items():
        lab = labels[i]
        if lab is None:
            continue
        S.add(part, w, mats[lab], sym=sym, texel=texel)


def armored_limbs(S, under, plate_, trim, k=1.0, boot_=(0.066, 0.15, 0.095), seg=7):
    """Plate-clad arms and legs over a dark undersuit. k scales girth."""
    A, Lg = S.armL, S.legL
    A.prof = [(-0.25, 0.055 * k, 0.055 * k), (0.1, 0.062 * k, 0.062 * k), (0.9, 0.05 * k, 0.05 * k), (1.3, 0.05 * k, 0.05 * k), (2.05, 0.042 * k, 0.042 * k)]
    Lg.prof = [(-0.3, 0.068 * k, 0.072 * k), (0.2, 0.074 * k, 0.078 * k), (0.95, 0.06 * k, 0.062 * k), (1.4, 0.058 * k, 0.06 * k), (2.1, 0.052 * k, 0.056 * k)]

    def seams(L, at):
        def f(t, c):
            q = t.p
            s_ = L.station(q)
            for a in at:
                c = c * (1 - 0.45 * line(s_ - a, 0.025, 0.02))[:, None] + 0.06 * line(s_ - a - 0.06, 0.02, 0.02)[:, None]
            return c
        return shade(plate_, f)
    dressed(S, A, [(-0.3, -0.025, "j"), (0.1, 0.004, "u"), (0.84, 0.012, "u", 1), (0.9, -0.006, "j"), (1.14, -0.006, "j"),
                   (1.2, 0.022, "t", 1), (1.34, 0.018, "f", 1), (1.65, 0.015, "f"), (2.0, 0.012, "f", 1), (2.08, -0.012, None)],
            {"u": seams(A, [0.67]), "j": under, "t": trim, "f": seams(A, [1.8])}, S.arm_w(0.14, hand=False), seg)
    dressed(S, Lg, [(-0.3, 0.0, "u"), (0.3, 0.008, "u"), (0.82, 0.012, "u", 1), (0.9, -0.006, "j"), (1.1, -0.006, "j"),
                    (1.16, 0.016, "f", 1), (1.5, 0.019, "f"), (1.82, 0.016, "t", 1), (1.88, 0.022, "t", 1), (2.1, 0.02, None)],
            {"u": plate_, "j": under, "t": trim, "f": seams(Lg, [1.45])}, S.leg_w(0.13), seg)
    out = norm(np.cross(A.tan(1.0), (0, 1, 0)))
    out = out if out[0] > 0 else -out
    S.add(on(knee(0.045 * k, 6), S.el + out * 0.035 * k - V(0, 0.02, 0), out - V(0, 0.6, 0)), "fore.R", plate_, sym=True)
    kc = S.kn + V(0, 0.042 * k, 0.0)
    r = 0.064 * k
    km = lathe2([(r * 1.08, -r * 0.25), (r * 1.08, r * 0.1), (r * 0.86, r * 0.2), (r * 0.62, r * 0.55)], 8, cap1=(0, 0, r * 0.75), crease=(1, 2))
    parts = split(km, lambda c, uv: (np.hypot(c[:, 0], c[:, 1]) > r * 0.9).astype(int))
    S.add(on(parts[0], kc, (0.1, 1, 0.1)), "shin.R", plate_, sym=True)
    S.add(on(parts[1], kc, (0.1, 1, 0.1)), "shin.R", trim, sym=True)
    w, L, h = boot_
    y0 = S.an[1]

    def sab(t, c):
        u = (t.y - y0) / L
        k_ = (u * 3.2) % 1
        c = c * np.where(u > 0.25, 1 - 0.45 * sstep(0.2, 0.0, k_), 1.0)[:, None]
        return over(c, "#2a2420", sstep(0.02, 0.012, t.z))
    S.add(boot(S, w, L, h, toe=0.95), "foot.R", shade(plate_, sab), sym=True)


# ================================================================ secondary motion
def dangle(S, names, ch, run=(10, 8), idle=(2, 3), axis=1.0, lag=0.12, grow=1.0):
    """Drive a hanging chain. Channel `ch` adds pitch (positive swings a
    hanging tip backward), ch+'s' adds roll. run/idle: (pitch, sway) sway
    amplitudes; `drag` is read from channel ch+'d' while running."""
    def f(p, k):
        t, sp = k.get("cyc", 0.0), k.get("spd", 0.0)
        a, b = k.get(ch, 0.0), k.get(ch + "s", 0.0)
        n = len(names)
        for i, nm in enumerate(names):
            g = (1 + grow * i) / (1 + grow * (n - 1) / 2) / n
            ph = -lag * i
            amp, sw = (run if sp > 0 else idle)
            cyc = wave(t, ph, 2 if sp > 0 else 1) * amp
            side = wave(t, ph + 0.2, 1) * sw
            p.rot(nm, (a + cyc + k.get(ch + "d", 0.0) * sp) * g * axis, (b + side) * g * axis)
    S.extra.append(f)


def keep_up(S, p, names, floor=0.04, bias=(0, 0, 0)):
    """Swing each bone of a chain just enough to keep its tip above floor.
    `bias` is a world direction the chain prefers to slide along."""
    lean_ = V(bias)
    for nm in names:
        b = S.m.bones[S.m.index[nm]]
        h = p.where(nm)
        cur = p.where(nm, b.tail) - h
        if h[2] + cur[2] >= floor:
            continue
        L = np.linalg.norm(cur)
        flat = V(cur[0], cur[1], 0) + lean_ * L
        flat = norm(flat) if np.linalg.norm(flat) > 1e-3 else V(0, -1, 0)
        dz = cl(floor - h[2], -L * 0.95, L * 0.6)
        p.aim(nm, h + flat * math.sqrt(max(L * L - dz * dz, 0)) + V(0, 0, dz))


def droop(S, p, names, w, floor=0.04):
    """Let a chain fall toward the floor under gravity, by weight w."""
    if w <= 0:
        return
    for nm in names:
        b = S.m.bones[S.m.index[nm]]
        h = p.where(nm)
        cur = p.where(nm, b.tail) - h
        L = np.linalg.norm(cur)
        flat = V(cur[0], cur[1], 0)
        flat = norm(flat) if np.linalg.norm(flat) > 1e-3 else V(1, 0, 0)
        dz = cl(floor - h[2], -L * 0.95, L * 0.95)
        want = flat * math.sqrt(max(L * L - dz * dz, 0)) + V(0, 0, dz)
        p.aim(nm, h + vslerp(cur, want, w) * L)


def cloak(S, top, w0, w1, length, back, mt, bones=3, nu=8, nv=6, wrap=0.08, flare=0.08, folds=3, depth=0.015, hem=None,
          name="cape", y0=None, texel=1.0, ch="cp"):
    """A cloak from the shoulders on a chain of bones. Returns the bones."""
    y0 = S.y(top) - back if y0 is None else y0

    def fn(u, v):
        s = u * 2 - 1
        w = lerp(w0, w1, v ** 0.8)
        L = length * (hem(u) if hem else 1.0)
        f = math.cos(u * folds * TAU) * depth * (0.2 + 0.8 * v)
        return (s * w, y0 - flare * v ** 1.2 + wrap * s * s * (1 - 0.4 * v) + f, top - L * v - 0.02 * s * s * (1 - v))
    pts = [V(0, y0 - flare * (i / bones) ** 1.2, top - length * i / bones) for i in range(bones + 1)]
    names = S.m.chain(name, "chest", pts)

    def wts(P):
        v = np.clip((top - P[:, 2]) / length, 0, 1) * bones - 0.5
        out = {"chest": np.clip(-v * 2, 0, 1) * 0.8}
        for i, n in enumerate(names):
            if i == 0:
                out[n] = np.clip(1 - v, 0, 1)
            else:
                out[n] = np.clip(1 - np.abs(v - i), 0, 1) if i < bones - 1 else np.clip(1 - (i - v), 0, 1)
        return out
    S.add(patch(fn, nu, nv, out=toward((0, -1, 0))), wts, mt, texel=texel)
    return names


def cloak_motion(S, names, ch="cp", drag=40, follow=0.7):
    """Cloaks trail when running, hang plumb as the body leans, and keep
    clear of the legs. Channel ch lifts the cloak, ch+'s' swings it."""
    def f(p, k):
        t, sp = k.get("cyc", 0.0), k.get("spd", 0.0)
        C = p.grot("chest")
        lean = math.degrees(math.atan2(C[1, 2], C[2, 2]))  # forward lean of the chest
        free = 1 - k.get("calm", 0.0)
        # how far back the rear foot is
        G_, H_ = p.world()
        rear = 0.0
        for s in "RL":
            d = C.T @ (H_[p.i(f"foot.{s}")] - H_[p.i("hips")])
            rear = max(rear, math.degrees(math.atan2(-d[1], -d[2])))
        hang_ = -lean * follow * free
        lift = k.get(ch, 0.0) + drag * sp
        lift = max(lift, (min(rear, 50) - 22) * 0.8 * free - hang_) if free > 0 else lift
        n = len(names)
        for i, nm in enumerate(names):
            ph = -0.13 * i
            if sp > 0:
                fl = (4 + 5 * i) * wave(t, ph, 2)
                sd = 6 * wave(t, ph)
            else:
                fl = 1.5 * wave(t, ph)
                sd = 2.5 * wave(t, ph + 0.25)
            share = (0.75 if i == 0 else 0.25 / max(1, n - 1))
            base = (hang_ + lift) * share if i == 0 else lift * share + hang_ * 0.1
            p.rot(nm, base + fl * free + k.get(ch + "c", 0.0) * (i > 0), (sd * free + k.get(ch + "s", 0.0)) / n * 1.5)
    S.extra.append(f)


# ================================================================ more shapes
def prism(sec, st, axis=1, caps=(True, True)):
    """Extrude a 2D section through stations [(pos, scale), ...] along an
    axis. For axis=1 the section is (x, z)."""
    sec = ccw(sec)

    def P3(a, b, s):
        return (a, s, b) if axis == 1 else (s, a, b) if axis == 0 else (a, b, s)
    P = np.array([[P3(a * k, b * k, s) for a, b in sec] for s, k in st])
    mid = P.reshape(-1, 3).mean(0)
    m = surf(P, True, out=mid, seam=False)
    parts = [m.flat()]
    T = triangulate(sec)
    for i, on_ in ((0, caps[0]), (-1, caps[1])):
        if on_:
            parts.append(face_out(Mesh(P[i], T), mid).flat())
    return join(parts)


def octo(a, b, c):
    """Chamfered rectangle section."""
    return [(a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c), (-a + c, -b), (a - c, -b)]


def sunburst(r0, r1, r2, n=8, h=0.02, w=0.3, stretch=1.0):
    """Raised faceted sun rays facing +z."""
    V_, F_ = [], []
    for i in range(n):
        a = i * TAU / n
        L = r1 if i % 2 == 0 else r2
        d = np.array([math.sin(a), math.cos(a) * stretch]); s = np.array([math.cos(a), -math.sin(a)])
        ww = r0 * w * (1.0 if i % 2 == 0 else 0.8) * 1.6
        b = d * r0 * 0.8
        o = len(V_)
        V_ += [(*(b + s * ww), 0), (*(b - s * ww), 0), (*(d * L), 0), (*(d * r0 * 1.05), h)]
        F_ += [(o, o + 2, o + 3), (o + 2, o + 1, o + 3)]
    m = Mesh(V_, F_)
    t = m.v[m.f]
    nz = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])[:, 2]
    m.f[nz < 0] = m.f[nz < 0][:, ::-1]
    return m.flat()


def wing(L=0.28, n=5, th=0.014):
    """A heraldic wing in the x-z plane: root at the origin, leading edge
    rising along +z, feathers trailing toward +x. uv: u along the leading
    edge from root to tip, v out along each feather."""
    spine_ = spline([(0, 0), (-0.14, 0.18), (-0.16, 0.40), (-0.10, 0.60), (0.0, 0.74)], 40)

    def at(u):
        return spine_[int(round(cl(u) * 39))]

    def dirn(u):
        a = math.radians(lerp(100, 30, u ** 0.85))
        return np.array([math.sin(a), math.cos(a)])

    def reach(u):
        return np.interp(u, [0, 0.2, 0.5, 0.8, 1.0], [0.36, 0.52, 0.64, 0.62, 0.50])
    cols = []  # (u, depth scale, ridge)
    for i in range(n):
        u0, u1 = i / n, (i + 1) / n
        cols += [(u0, 0.78, 0.0), (lerp(u0, u1, 0.6), 1.0, 1.0)]
    cols.append((1.0, 0.86, 0.0))
    sides = []
    for sg in (1, -1):
        P, UV = [], []
        for v in (0.0, 0.5, 1.0):
            row, uvr = [], []
            for u, k, r in cols:
                d = dirn(u)
                q = at(u) + d * reach(u) * lerp(1.0, k, v) * v
                # feathers curl upward toward their tips
                q = q + np.array([-d[1], d[0]]) * 0.05 * v * v * (1 - u)
                b = th * (1 - 0.85 * v) * (1 - 0.6 * u) * (0.5 + 0.7 * r) + 0.0015
                row.append((q[0] * L, sg * b, q[1] * L)); uvr.append((u, v))
            P.append(row); UV.append(uvr)
        sides.append(surf(P, False, np.array(UV), out=toward((0, sg, 0))))
    # close the leading edge
    A = np.array([s_.v[:len(cols)] for s_ in sides])
    uv = np.array([[(u, 0.0) for u, _, _ in cols]] * 2)
    sides.append(surf([A[0], A[1]], False, uv, out=toward((-1, 0, 0.3))))
    return join(sides)


def lift_n(m, d=(0, 0, 1), k=0.4):
    """Bend normals toward d so that a flat face catches more light."""
    m = m.copy()
    m.n = norm(m.normals() + norm(d) * k)
    return m


# ================================================================ fur and hide
def fur(c, dark, light, axis=(0, 0, 1), scale=48, **kw):
    kw.setdefault("amount", 0.6)
    return Mat(c, "fur", dark=dark, light=light, axis=axis, scale=scale, **kw)


def shaggy(mt, n=8, depth=0.4):
    """Paint clumps of fur down a panel in uv space (v runs to the tips)."""
    def f(t, c):
        g = (t.u * n) % 1
        e = np.abs(g * 2 - 1)
        return c * (1 - depth * sstep(0.45, 1.0, e) * (0.4 + 0.6 * t.v) + 0.12 * (1 - e) * t.v)[:, None]
    return shade(mt, f)


def jag(n, depth=0.3, seed=0, vary=0.35):
    """Hem factor for a panel of n points, 2n segments wide."""
    r = np.random.default_rng(seed).random(n * 2 + 2)

    def f(u):
        i = int(round(u * n * 2))
        return 1 - (0 if i % 2 else depth) - depth * vary * r[i]
    return f


def ruff(F, a0, a1, z0, z1, o0, o1, n=8, depth=0.3, seed=0, puff=0.02, zf=None, rows=3):
    """A shaggy band of fur around form F from z0 down to z1. zf(a) shifts
    the band vertically. uv: u around, v toward the tips."""
    full = abs(a1 - a0) >= 360
    hem = jag(n, depth, seed)
    nu = n * 2

    def fn(u, v):
        a = math.radians(lerp(a0, a1, u))
        dz = zf(a) if zf else 0.0
        w = v * hem(u)
        z = lerp(z0, z1, w) + dz
        o = lerp(o0, o1, w) + puff * math.sin(math.pi * min(1, v * 1.1)) * (0.6 + 0.4 * (int(round(u * nu)) % 2))
        return F.pt(a, z, o)
    return patch(fn, nu, rows, out=radial((F.c[0], F.c[1])), wrap=full)


def bit(st, bev=0.3, edge=0.15):
    """A wedge blade spanning stations (y0, z0, y1, z1, half thickness),
    from its root (y0, z0) to its edge (y1, z1). uv: u across to the edge,
    v along the stations."""
    st = np.asarray(st, float)
    n = len(st)
    us = np.array([0.0, 1 - bev, 1.0])
    ks = np.array([1.0, 0.62, edge])
    yz = st[:, None, :2] + (st[:, None, 2:4] - st[:, None, :2]) * us[None, :, None]
    th = st[:, 4][:, None] * ks[None]
    UV = np.dstack(np.meshgrid(us, np.linspace(0, 1, n)))
    sides = [np.dstack([sg * th, yz]) for sg in (1, -1)]
    parts = [surf(P, False, UV, out=toward((sg, 0, 0)), crease=()) for sg, P in zip((1, -1), sides)]
    parts = [p.sharp(25) for p in parts]
    mid = yz.reshape(-1, 2).mean(0)
    c = V(0, mid[0], mid[1])
    for sl in (np.s_[:, 2], np.s_[:, 0]):
        parts.append(surf([sides[0][sl], sides[1][sl]], False, np.array([UV[sl], UV[sl]]), out=c))
    return join(parts)


def axe(S, side, z=0.30, s=1.0, below=0.14, iron=None, wood=None):
    """A bearded hand axe with a short back spike."""
    iron = iron or steel("#5a5a60", "#303036", "#8e8e96", metal=0.55, gloss=0.55)
    wood = wood or Mat("#6a4426", "wood", amount=0.6)
    S.gear(side, lathe2([(0.021, -below), (0.023, z + 0.075 * s)], 5, cap1=(0, 0, z + 0.075 * s + 0.008)),
           shade(wood, lambda t, c: c * np.where(np.abs(t.z) < 0.09, 0.65 + 0.4 * ((t.z * 40 + np.arctan2(t.x, t.y) / TAU) % 1), 1.0)[:, None]))
    S.gear(side, lathe2([(0.024, -below - 0.03), (0.036, -below - 0.012), (0.024, -below + 0.012)], 6, cap0=(0, 0, -below - 0.034)), iron)
    S.gear(side, lathe2([(0.025, z - 0.07 * s), (0.035, z - 0.058 * s), (0.035, z + 0.05 * s), (0.025, z + 0.06 * s)], 6, crease=(1, 2)),
           shade(iron, lambda t, c: rivets(c, t.y, t.z, [(0, z - 0.028 * s), (0, z + 0.02 * s)], 0.009, "#b8b8bc", "#1c1c20")))
    st = [(0.122, -0.122, 0.135, -0.135, 0.004), (0.10, -0.085, 0.168, -0.085, 0.011), (0.02, -0.045, 0.183, -0.02, 0.017),
          (0.02, 0.035, 0.172, 0.05, 0.017), (0.095, 0.062, 0.15, 0.098, 0.011), (0.118, 0.10, 0.128, 0.118, 0.004)]
    st = [(a * s, b * s + z, c * s, d * s + z, e) for a, b, c, d, e in st]

    def bp(t, c):
        c = c * (0.8 + 0.25 * t.u)[:, None]
        c = c * (1 - 0.4 * line(t.u - 0.7, 0.02, 0.03))[:, None]
        return over(c, "#c8c8cc", sstep(0.72, 0.78, t.u) * (0.6 + 0.4 * sstep(0.8, 1.0, t.u)))
    S.gear(side, bit(st, 0.28), shade(iron, bp), texel=1.4)
    sp = [(-0.02, -0.03, -0.095, -0.045, 0.017), (-0.02, 0.03, -0.095, 0.045, 0.017)]
    sp = [(a * s, b * s + z, c * s, d * s + z, e) for a, b, c, d, e in sp]
    S.gear(side, bit(sp, 0.3, 0.5), shade(iron, lambda t, c: over(c, "#b0b0b6", sstep(0.7, 0.8, t.u) * 0.7)))
