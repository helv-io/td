"""Shapes, materials and motion shared by the beasts and the wheeled engines."""
import math
import numpy as np
from .geo import *
from .paint import Mat, rgb, mix, noise, fbm, cells
from .model import ease, lin, fall, wave, other


# ---------------------------------------------------------------- small maths
def hash1(i, seed=0):
    """A repeatable value in 0..1 for an integer or an array of them."""
    x = np.sin(np.asarray(i, float) * 127.1 + seed * 311.7) * 43758.5453
    return x - np.floor(x)


def hash2(i, j, seed=0):
    x = np.sin(np.asarray(i, float) * 127.1 + np.asarray(j, float) * 269.5 + seed * 311.7) * 43758.5453
    return x - np.floor(x)


def ramp3(a, b, c, t):
    """Three stop colour ramp."""
    t = np.clip(np.asarray(t, float), 0, 1)
    return np.where((t < 0.5)[..., None], mix(a, b, t * 2), mix(b, c, t * 2 - 1))


def over(c, col, w):
    """Lay colour `col` over colours `c` with weight w."""
    w = np.clip(np.asarray(w, float), 0, 1)
    return c + (rgb(col) - c) * (w[..., None] if w.ndim else w)


def seg_dist(P, a, b):
    """Distance from points to the segment a-b and the position along it."""
    a, b = V(a), V(b)
    ab = b - a
    t = np.clip((P - a) @ ab / max(ab @ ab, 1e-12), 0, 1)
    return np.linalg.norm(P - a - t[:, None] * ab, axis=-1), t


def line_dist(P, pts):
    """Distance from points to a polyline and the position 0..1 along it."""
    pts = np.asarray(pts, float)
    L = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    acc = np.concatenate([[0], np.cumsum(L)])
    best, at = np.full(len(P), 1e9), np.zeros(len(P))
    for i in range(len(pts) - 1):
        d, t = seg_dist(P, pts[i], pts[i + 1])
        near = d < best
        best = np.where(near, d, best); at = np.where(near, (acc[i] + t * L[i]) / max(acc[-1], 1e-9), at)
    return best, at


def symp(P):
    """Positions folded onto the right side."""
    Q = np.array(P, float)
    Q[:, 0] = np.abs(Q[:, 0])
    return Q


# ---------------------------------------------------------------- meshes
def faces_out(m, centre=None):
    """Turn a closed mesh right side out if its faces point inward."""
    t = m.v[m.f]
    c = m.v.mean(0) if centre is None else V(centre)
    vol = np.einsum("ij,ij->i", t[:, 0] - c, np.cross(t[:, 1] - c, t[:, 2] - c)).sum()
    if vol < 0:
        m = Mesh(m.v, m.f[:, ::-1].copy(), None if m.n is None else -m.n, m.uv)
    return m


def facing(m, d):
    """Turn an open sheet so that its faces look along d."""
    t = m.v[m.f]
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]).sum(0)
    if n @ V(d) < 0:
        m = Mesh(m.v, m.f[:, ::-1].copy(), None if m.n is None else -m.n, m.uv)
    return m


def polys(vs, fs, uv=None, flat=True):
    """Mesh from vertices and polygons of any size (fans)."""
    F = []
    for f in fs:
        F += [(f[0], f[i], f[i + 1]) for i in range(1, len(f) - 1)]
    m = Mesh(vs, F, None, uv)
    return m.flat() if flat else m


def section(n, w, up, dn=None, sq=2.0, phase=0.0):
    """Ring of n points (x, z) around a superellipse with separate heights
    above and below the centre. Starts at the top and runs toward -x."""
    dn = up if dn is None else dn
    a = np.linspace(0, 2 * np.pi, n, endpoint=False) + math.radians(phase)
    s, c = -np.sin(a), np.cos(a)
    e = 2.0 / sq
    x = np.sign(s) * np.abs(s) ** e * w
    z = np.sign(c) * np.abs(c) ** e
    return np.stack([x, np.where(z > 0, z * up, z * dn)], 1)


def loft(secs, n=10, sq=2.0, cap0=True, cap1=True, phase=0.0, smooth=None):
    """Skin through sections along y: (y, z, half width, up, down[, x]).
    uv: u around from the top, v along from the first section."""
    S = np.array([list(s) + [0.0] * (6 - len(s)) if len(s) >= 5 else list(s) + [s[3], 0.0] for s in secs], float)
    if smooth:
        S = spline(S, smooth)
    rings = []
    for y, z, w, up, dn, x in S:
        q = section(n, max(w, 1e-4), max(up, 1e-4), max(dn, 1e-4), sq, phase)
        rings.append(np.stack([q[:, 0] + x, np.full(n, y), q[:, 1] + z], 1))
    return faces_out(grid(rings, True, cap0, cap1))


def sweep(pts, radii, n=6, rows=None, side=None, cap0=False, cap1=False, phase=0.0, prof=None):
    """Tube along a path with elliptical or custom sections. `prof` is a
    list of (x, y) unit points replacing the circle."""
    pts = np.asarray(pts, float)
    rows = rows or len(pts)
    C = spline(pts, rows) if rows != len(pts) else pts
    r = ramp(radii, rows)
    if r.ndim == 1:
        r = np.stack([r, r], 1)
    T = norm(np.gradient(C, axis=0))
    X = frame(T[0], side)[:, 0]
    if prof is None:
        a = np.radians(phase) + np.linspace(0, 2 * np.pi, n, endpoint=False)
        prof = np.stack([np.cos(a), np.sin(a)], 1)
    prof = np.asarray(prof, float)
    rings = []
    for i in range(rows):
        X = X - T[i] * np.dot(X, T[i])
        X = norm(X) if np.linalg.norm(X) > 1e-6 else frame(T[i])[:, 0]
        Y = np.cross(T[i], X)
        rings.append(C[i] + np.outer(prof[:, 0] * r[i, 0], X) + np.outer(prof[:, 1] * r[i, 1], Y))
    return faces_out(grid(rings, True, cap0, cap1))


def cone(base, tip, r, n=4, phase=45.0, flat=1.0, side=None, cap=False):
    """A straight point: tooth, claw, spike. n triangles."""
    a, b = V(base), V(tip)
    F = frame(b - a, side)
    ang = np.radians(phase) + np.linspace(0, 2 * np.pi, n, endpoint=False)
    ring_ = [a + F[:, 0] * math.cos(t) * r + F[:, 1] * math.sin(t) * r * flat for t in ang]
    v = ring_ + [b]
    uv = [(i / n, 0) for i in range(n)] + [(0.5, 1)]
    f = [(i, (i + 1) % n, n) for i in range(n)]
    if cap:
        f += [(0, i + 1, i) for i in range(1, n - 1)]
    return Mesh(v, f, None, uv)


def fang(base, tip, r, bend=(0, 0, 0), n=5, rows=3, flat=1.0, side=None, power=0.8):
    """A curved point without end caps. uv.v runs from root to tip."""
    a, b, k = V(base), V(tip), V(bend)
    ts = np.linspace(0, 1, rows)
    pts = [lerp(a, b, t) + k * 4 * t * (1 - t) for t in ts[:-1]]
    m = sweep(pts + [b], [((r * (1 - t) ** power) + 1e-5, (r * (1 - t) ** power) * flat + 1e-5) for t in ts], n, side=side)
    return m


def dome(c, r, look=(0, 0, 1), n=6, rows=2, up=(0, 0, 1), h=None):
    """A half ellipsoid sitting on a surface: studs, rivets, eyes.
    r is a radius or (half width, half height)."""
    rx, ry = (r, r) if np.ndim(r) == 0 else r
    h = min(rx, ry) * 0.7 if h is None else h
    d = norm(look)
    x = np.cross(up, d)
    x = norm(x) if np.linalg.norm(x) > 1e-4 else frame(d)[:, 0]
    y = np.cross(d, x)
    F = np.stack([x, y, d], 1)
    prof = [(math.cos(t), math.sin(t)) for t in np.linspace(0, math.pi / 2, rows + 1)]
    prof[-1] = (1e-4, 1.0)
    return lathe(prof, n, caps=False).xf(F, c, (rx, ry, h))


def blob(c, r, n=8, rows=5, rot=None):
    """An ellipsoid with true poles."""
    prof = [(max(math.sin(t), 1e-6), -math.cos(t)) for t in np.linspace(0, math.pi, rows + 1)]
    return lathe(prof, n, caps=False).xf(rot, c, r)


def look_frame(d, up=(0, 0, 1)):
    """Frame with z along d and y as near `up` as it can be."""
    d = norm(d)
    x = np.cross(up, d)
    x = norm(x) if np.linalg.norm(x) > 1e-4 else frame(d)[:, 0]
    return np.stack([x, np.cross(d, x), d], 1)


# ---------------------------------------------------------------- surfaces of sculpts
class Skin:
    """Fast probes of a sculpt's surface."""

    def __init__(self, S):
        self.S, self.f = S, S.shape()

    def hit(self, inside, d, reach=0.8, lift=0.0):
        """Where rays from points inside the body along d leave it."""
        P = np.atleast_2d(np.asarray(inside, float))
        D = np.broadcast_to(norm(d), P.shape)
        ts = np.linspace(0, reach, 160)
        Q = (P[:, None] + D[:, None] * ts[None, :, None]).reshape(-1, 3)
        val = self.f(Q).reshape(len(P), len(ts))
        i = np.clip(np.argmax(val > 0, 1), 1, len(ts) - 1)
        r = np.arange(len(P))
        a, b = val[r, i - 1], val[r, i]
        t = ts[i - 1] + (ts[i] - ts[i - 1]) * np.clip(-a / np.maximum(b - a, 1e-9), 0, 1)
        out = P + D * (t + lift)[:, None]
        return out[0] if np.ndim(inside) == 1 else out

    def normal(self, p, e=0.004):
        P = np.atleast_2d(np.asarray(p, float))
        n = norm(np.stack([self.f(P + o) - self.f(P - o) for o in np.eye(3) * e], 1))
        return n[0] if np.ndim(p) == 1 else n

    def snap(self, p, lift=0.0):
        P = np.atleast_2d(np.asarray(p, float)).copy()
        for _ in range(6):
            P -= self.normal(P) * (self.f(P) - lift)[:, None]
        return P[0] if np.ndim(p) == 1 else P


def band(skin, centre, axis, w, th=0.012, n=16, lift=0.0, arc=None, start=(0, 0, 1), reach=0.6):
    """A strap wrapped around a sculpt in the plane through `centre` normal
    to `axis`. Returns the mesh and the (points, normals) along its middle.
    uv: u around, v across."""
    c, ax = V(centre), norm(axis)
    s0 = norm(V(start) - ax * np.dot(start, ax))
    s1 = np.cross(ax, s0)
    full = arc is None
    a0, a1 = (0, 360) if full else arc
    ang = np.radians(np.linspace(a0, a1, n, endpoint=not full))
    D = np.outer(np.cos(ang), s0) + np.outer(np.sin(ang), s1)
    C = np.repeat(c[None], n, 0)
    mid = skin.hit(C, D, reach)
    e0 = skin.hit(C - ax * w / 2, D, reach)
    e1 = skin.hit(C + ax * w / 2, D, reach)
    # straps bridge hollows
    rad = lambda P: ((P - c) * D).sum(1)
    R = np.maximum.reduce([rad(mid), rad(e0), rad(e1)])
    if full:
        R = np.maximum(R, (np.roll(R, 1) + np.roll(R, -1)) / 2)
    base = c + D * (R + lift)[:, None]
    rows = [base - ax * w / 2 - D * th * 0.8, base - ax * w * 0.42 + D * th, base + ax * w * 0.42 + D * th, base + ax * w / 2 + -D * th * 0.8]
    U, W = np.meshgrid(np.linspace(0, 1, n + full)[:n], [0, 0.12, 0.88, 1])
    m = grid(rows, full, uv=np.dstack([U, W]))
    t = m.v[m.f]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    if (fn * (t.mean(1) - c)).sum() < 0:
        m = Mesh(m.v, m.f[:, ::-1].copy(), None, m.uv)
    return m, base + D * th, D


# ---------------------------------------------------------------- faces
def almond(c, look, w, h, tilt=0.0, depth=None, n=10, up=(0, 0, 1), skew=0.0, lid=1.0):
    """An almond shaped eye lens. tilt > 0 raises the outer (+x) corner.
    Returns the mesh and a function giving (x, y) in -1..1 for texels."""
    c = V(c)
    F = look_frame(look, up)
    # x of the frame points to the viewer's right; make +x run outward
    if F[0, 0] < 0:
        F = F @ np.diag([-1, 1, 1])
    F = F @ axis_angle((0, 0, 1), tilt)
    depth = h * 0.6 if depth is None else depth
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ox = np.cos(a)
    oy = np.sin(a) * (0.55 + 0.45 * np.abs(np.sin(a)))
    oy = np.where(oy > 0, oy * lid, oy) + skew * ox
    ring_ = np.stack([ox * w, oy * h, np.zeros(n)], 1)
    mid = np.stack([ox * w * 0.6, oy * h * 0.62, np.full(n, depth * 0.75)], 1)
    top = np.zeros((n, 3)) + [0, 0, depth]
    m = grid([ring_, mid, top], True).xf(F, c)

    def loc(t, sym=True):
        q = ((symp(t.p) if sym else t.p) - c) @ F
        return q[:, 0] / w, q[:, 1] / h
    return m, loc


def ear(base, tip, w, face=(0, 1, 0), th=0.03, cup=0.02, bend=(0, 0, 0), n=6, rows=5, shape=(0.7, 1.0, 0.85, 0.5, 0.0)):
    """A cupped, pointed ear. uv: u across 0..1, v root to tip; the inner
    face has u in 0..1 and the back u in 2..3."""
    a, b, k = V(base), V(tip), V(bend)
    d = norm(b - a)
    X = norm(np.cross(d, face))
    N = np.cross(X, d)
    ts = np.linspace(0, 1, rows)
    W = ramp(shape, rows) * w
    half = n // 2
    rings, uvs = [], []
    for t, ww in zip(ts, W):
        c = lerp(a, b, t) + k * 4 * t * (1 - t)
        ww = max(ww, 1e-5)
        s = ww / w
        R, U = [], []
        for j in range(half + 1):  # inner face, -1 .. 1
            q = -1 + 2 * j / half
            R.append(c + X * q * ww - N * cup * s * (1 - q * q)); U.append(((q + 1) / 2, t))
        for j in range(1, half):  # back
            q = 1 - 2 * j / half
            R.append(c + X * q * ww - N * (cup + th) * s * (1 - q * q) ** 0.7); U.append((2 + (q + 1) / 2, t))
        rings.append(R); uvs.append(U)
    m = grid(rings, True, uv=uvs)
    # duplicate rim vertices for the back so that u does not smear
    m = faces_out(m)
    return m


# ---------------------------------------------------------------- weights
def along_w(names, pts, soft=0.3):
    """Weights along a chain of bones through len(names)+1 points, blending
    over `soft` of each segment around the joints."""
    pts = np.asarray(pts, float)
    L = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    acc = np.concatenate([[0], np.cumsum(L)])

    def w(P):
        _, u = line_dist(P, pts)
        s = u * acc[-1]
        out = {}
        edges = []
        for i in range(1, len(names)):
            r = soft * min(L[i - 1], L[i])
            edges.append(sstep(acc[i] - r, acc[i] + r, s))
        prev = np.ones(len(P))
        for i, nme in enumerate(names):
            nxt = edges[i] if i < len(edges) else np.zeros(len(P))
            out[nme] = out.get(nme, 0) + prev * (1 - nxt)
            prev = prev * nxt
        return out
    return w


def axis_w(stops, axis=1):
    """Weights blended along one axis: stops = [(position, bone), ...]."""
    stops = sorted(stops)

    def w(P):
        s = P[:, axis]
        out = {}
        for i, (x, nme) in enumerate(stops):
            lo = np.ones(len(P)) if i == 0 else sstep(stops[i - 1][0], x, s)
            hi = np.ones(len(P)) if i == len(stops) - 1 else 1 - sstep(x, stops[i + 1][0], s)
            out[nme] = out.get(nme, 0) + lo * hi
        return out
    return w


# ---------------------------------------------------------------- motion
def track(t, *ks):
    """Like keys, with an optional easing per key: (time, value[, how]).
    how: 'e' ease, 'l' linear, 's' snap, 'f' fall, 'o' overshoot."""
    def arr(v):
        return np.asarray(v, float)
    if t <= ks[0][0]:
        r = arr(ks[0][1])
        return float(r) if r.ndim == 0 else r
    for k0, k1 in zip(ks, ks[1:]):
        if t <= k1[0]:
            u = (t - k0[0]) / max(k1[0] - k0[0], 1e-9)
            how = k1[2] if len(k1) > 2 else "e"
            if how == "e": u = u * u * (3 - 2 * u)
            elif how == "s": u = 1 - (1 - u) ** 3
            elif how == "q": u = 1 - (1 - u) ** 2
            elif how == "f": u = u * u
            elif how == "F": u = u ** 3
            elif how == "o":
                q = u - 1; u = 1 + 2.7 * q ** 3 + 1.7 * q ** 2
            r = arr(k0[1]) + (arr(k1[1]) - arr(k0[1])) * u
            return float(r) if r.ndim == 0 else r
    r = arr(ks[-1][1])
    return float(r) if r.ndim == 0 else r


def cycle(t, *ks):
    """Smooth periodic curve through (phase, value) keys, phases in 0..1."""
    T = np.array([k[0] for k in ks], float)
    Y = np.array([k[1] for k in ks], float)
    n = len(T)
    t = t % 1.0
    if t < T[0]:
        t += 1.0
    i = min(int(np.searchsorted(T, t, "right")) - 1, n - 1)

    def at(j):
        return T[j % n] + j // n, Y[j % n]
    (t0, y0), (t1, y1), (t2, y2), (t3, y3) = at(i - 1), at(i), at(i + 1), at(i + 2)
    h = t2 - t1
    u = (t - t1) / h
    m1 = (y2 - y0) / (t2 - t0) * h
    m2 = (y3 - y1) / (t3 - t1) * h
    r = (2 * u ** 3 - 3 * u ** 2 + 1) * y1 + (u ** 3 - 2 * u ** 2 + u) * m1 + (-2 * u ** 3 + 3 * u ** 2) * y2 + (u ** 3 - u ** 2) * m2
    return float(r) if np.ndim(r) == 0 else r


def slerp(A, B, w):
    """Rotation part way from A to B."""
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


def mixpose(a, b, w):
    """Blend two poses, taking the short way round each joint."""
    if w <= 0: return a.copy()
    if w >= 1: return b.copy()
    o = a.copy()
    for i in range(len(a.R)):
        o.R[i] = slerp(a.R[i], b.R[i], w)
    o.T = lerp(a.T, b.T, w); o.S = lerp(a.S, b.S, w)
    return o


def posed(m, fn, *a, **kw):
    p = m.pose()
    r = fn(p, *a, **kw)
    return r if r is not None else p


def shake(t, a, b, n=4, amp=1.0, ph=0.0):
    """A rattle that dies away between a and b."""
    if t <= a or t >= b:
        return 0.0
    u = (t - a) / (b - a)
    return amp * math.sin(2 * math.pi * (u * n + ph)) * (1 - u) ** 1.5 * min(1.0, u * 12)


def hop(u, h):
    """Height along a thrown arc, 0 at both ends."""
    u = min(1.0, max(0.0, u))
    return 4 * h * u * (1 - u)


class Hull:
    """Sample points of a model's surface, to rest poses on the ground."""

    def __init__(self, m, per=60):
        pts, ws = [], []
        rng = np.random.default_rng(3)
        for p in m.parts:
            v = p.mesh.v
            if len(v) > per:
                # keep the extremes
                keep = set(np.concatenate([v.argmin(0), v.argmax(0)]).tolist())
                keep |= set(rng.choice(len(v), per, replace=False).tolist())
                v = v[sorted(keep)]
            pts.append(v); ws.append(m.weights(v, *p.W))
        dirs = norm(rng.normal(size=(per, 3)))
        for S in m.sculpts:
            adds = [it for it in S.items if it[0] == "add"]
            f = S.shape()
            for _, s, *_ in adds:
                c = (s.lo + s.hi) / 2
                R = np.linalg.norm(s.hi - s.lo) / 2 + 0.01
                D = dirs[:24]
                lo, hi = np.zeros(len(D)), np.full(len(D), R)
                for _ in range(12):
                    mid = (lo + hi) / 2
                    ins = s(c + D * mid[:, None]) < 0
                    lo, hi = np.where(ins, mid, lo), np.where(ins, hi, mid)
                P = c + D * lo[:, None]
                P = P[f(P) > -0.01 * m.unit]
                if len(P):
                    pts.append(P); ws.append(m.weights(P, S.weigh(P)))
        self.v, self.W = np.vstack(pts), np.vstack(ws)
        self.m = m
        self.heads = np.array([b.head for b in m.bones])
        self.dom = self.W.argmax(1)

    def at(self, p, sel=None):
        G, H = p.world()
        v, W = (self.v, self.W) if sel is None else (self.v[sel], self.W[sel])
        out = np.zeros_like(v)
        for i in np.nonzero(W.any(0))[0]:
            out += W[:, i:i + 1] * ((v - self.heads[i]) @ G[i].T + H[i])
        return out

    def of(self, *bones):
        return np.isin(self.dom, [self.m.index[b] for b in bones])

    def low(self, p, sel=None):
        return float(self.at(p, sel)[:, 2].min())

    def ground(self, p, bone, z=0.0, w=1.0, sel=None, only_up=False):
        """Shift `bone` vertically so the lowest point rests at z."""
        d = z - self.low(p, sel)
        if only_up:
            d = max(d, 0.0)
        p.place(bone, p.where(bone) + V(0, 0, d * w))
        return d


def limb3(p, bones, target, bend, pole, foot=None, space=None, follow=0.5, slide=0.0):
    """Three segment leg ending in a paw: bones = (upper, lower, cannon, paw).
    `target` is where the paw's head goes; `bend` pitches the cannon from its
    rest angle (> 0 swings its lower end back); `foot` is the paw's rotation.
    `follow` lets the cannon lean with the whole leg; `slide` lets the top
    joint travel toward the target. With `space` the angles are relative to
    that bone, or to that rotation."""
    up, lo, can, paw = bones
    m = p.m
    S = np.eye(3) if space is None else p.grot(space) if isinstance(space, str) else space
    Si = S.T
    target = V(target)
    a, b, c, d = (m.at(n) for n in bones)
    if slide:
        A = p.where(up)
        dy = (Si @ (target - A))[1] - (d - a)[1]
        par = m.bones[m.bones[m.index[up]].parent].name
        p.move(up, *(p.grot(par).T @ (S @ V(0, dy * slide, 0))))
    A = p.where(up)
    r0, r1 = d - a, Si @ (target - A)
    lean = math.degrees(math.atan2(-r1[1], -r1[2]) - math.atan2(-r0[1], -r0[2]))
    lean = (lean + 180) % 360 - 180
    C = S @ rotm(bend + lean * follow)
    off = C @ (c - d)
    # out of reach: line the cannon up with the leg before giving up
    L = (np.linalg.norm(b - a) + np.linalg.norm(c - b)) * 0.97
    far = np.linalg.norm(target + off - A) - L
    if far > 0:
        lc = np.linalg.norm(c - d)
        straight = between(S @ (c - d), A - target) @ S
        C = slerp(C, straight, min(1.0, far / (lc * 0.8)))
        off = C @ (c - d)
    p.reach(up, lo, can, target + off, pole, C)
    p.orient(paw, S @ (np.eye(3) if foot is None else foot))
    return p


def gait(u, stride, duty, lift, reach=0.5, carry=0.25, peak=0.85):
    """Foot path over one cycle: (y offset, z offset, swing phase or -1 on
    the ground, stance phase). `reach` is the share of the stance ahead of
    the rest spot."""
    u = u % 1.0
    D = stride * duty
    y0, y1 = D * reach, -D * (1 - reach)
    if u < duty:
        s = u / duty
        return y0 - D * s, 0.0, -1.0, s
    s = (u - duty) / (1 - duty)
    # leave and arrive moving with the ground
    v = -D / duty * (1 - duty) * carry
    y = (2 * s ** 3 - 3 * s ** 2 + 1) * y1 + (s ** 3 - 2 * s ** 2 + s) * v + (-2 * s ** 3 + 3 * s ** 2) * y0 + (s ** 3 - s ** 2) * v
    z = lift * math.sin(math.pi * s ** peak) ** 0.9
    return y, z, s, 0.0


def lock(base, tip, w, th=0.03, bend=(0, 0, 0), out=(0, 0, 1), rows=3, closed=False, skew=0.0, full=0.7):
    """A ridged lock of fur lying over the body, its ridge toward `out`.
    Open beneath unless closed. uv: u across, v root to tip."""
    a, b, k, o = V(base), V(tip), V(bend), norm(out)
    d = norm(b - a)
    X = np.cross(d, o)
    X = norm(X) if np.linalg.norm(X) > 1e-4 else frame(d)[:, 0]
    N = np.cross(X, d)
    ts = np.linspace(0, 1, rows) ** 1.1
    C = np.array([lerp(a, b, t) + k * 4 * t * (1 - t) for t in ts])
    prof = [0.85] + [(1 - t) ** full * 1.15 for t in ts[1:-1]] + [0.0]
    if rows == 2:
        prof = [1.0, 0.0]
    vs, uv, fs = [], [], []
    cols = 4 if closed else 3
    for i in range(rows - 1):
        s = prof[i]
        c = C[i] + X * skew * w * ts[i] ** 2
        vs += [c - X * w * s - N * th * 0.3 * s, c + N * th * s, c + X * w * s - N * th * 0.3 * s]
        uv += [(0, ts[i]), (0.5, ts[i]), (1, ts[i])]
        if closed:
            vs.append(c - N * th * 0.8 * s); uv.append((0.5, ts[i]))
    tipv = len(vs); vs.append(C[-1]); uv.append((0.5, 1))
    edges = [(0, 1), (1, 2)] + ([(2, 3), (3, 0)] if closed else [])
    for i in range(rows - 1):
        for e0, e1 in edges:
            p, q = i * cols + e0, i * cols + e1
            if i < rows - 2:
                fs += [(p, q, q + cols), (p, q + cols, p + cols)]
            else:
                fs.append((p, q, tipv))
    m = Mesh(vs, fs, None, uv)
    t = m.v[m.f[0]]
    if np.cross(t[1] - t[0], t[2] - t[0]) @ N < 0:
        m.f = m.f[:, ::-1].copy()
    return m


def furk(P, flow, f=30, seed=0, stretch=0.8):
    """Streaks of painted fur in about -1..1, flowing along `flow`."""
    a = norm(flow)
    s = P @ a
    q = P - s[:, None] * a * stretch
    w = fbm(q, f, 3, seed) - 0.5
    r = noise(q * 1.0 + 3.1, f * 0.45, seed + 7)
    ridge = 1 - np.abs(r * 2 - 1)
    return w * 3.0 + (ridge - 0.6) * 1.1


def shade(base, k, amt=1.0, cool=(0.55, 0.53, 0.64), warm=(1.36, 1.32, 1.24)):
    """Push colours toward a cool shadow (k < 0) or a warm light (k > 0)."""
    base = np.asarray(base, float)
    k = np.clip(np.asarray(k, float) * amt, -1, 1)[:, None]
    dark = base * np.array(cool)
    light = np.minimum(1, base * np.array(warm) + 0.03)
    return np.where(k < 0, base + (dark - base) * -k, base + (light - base) * k)


def fill(c, t):
    return np.broadcast_to(rgb(c), t.p.shape).copy()


def lockmat(root, tip, kind="fur", streak=0.5, mid=None):
    """Material for locks and tufts, shaded from root to tip."""
    def f(t):
        c = mix(root, tip, sstep(0.05, 0.95, t.v)) if mid is None else ramp3(root, mid, tip, t.v)
        q = np.stack([t.u * 7 + t.x * 13 + t.y * 7, t.v * 1.2 + t.z * 5, t.y * 11], 1)
        k = (noise(q, 1.0, 5) - 0.5) * 2.6
        return shade(c, k, streak)
    return Mat(f, kind, pattern="none")


def wedge(a, b, wa, wb, ha, hb=None, r=0.02, up=(0, 0, 1), rb=None):
    """Rounded block from a to b whose half width and half height taper.
    Gives muzzles and jaws deliberate planes."""
    a, b = V(a), V(b)
    hb = ha if hb is None else hb
    rb = r if rb is None else rb
    F = look_frame(b - a, up)
    L = np.linalg.norm(b - a)

    def f(P):
        q = (P - a) @ F
        t = np.clip(q[:, 2] / L, 0, 1)
        rr = r + (rb - r) * t
        hx = wa + (wb - wa) * t - rr
        hy = ha + (hb - ha) * t - rr
        d = np.stack([np.abs(q[:, 0]) - hx, np.abs(q[:, 1]) - hy, np.abs(q[:, 2] - L / 2) - (L / 2 - rr)], 1)
        return np.linalg.norm(np.maximum(d, 0), axis=1) + np.minimum(d.max(1), 0) - rr
    e = math.hypot(max(wa, wb), max(ha, hb))
    return Shape(f, np.minimum(a, b) - e, np.maximum(a, b) + e)


def pelt(u, v, seed=0, wid=0.85, ln=2.2, fine=0.45):
    """Overlapping painted locks of fur in a 2D layout where one unit is
    about one lock and v grows toward the tips. Returns (shade, lock id)."""
    u, v = np.asarray(u, float), np.asarray(v, float)
    q = np.stack([u, v, np.full_like(u, seed * 3.7)], 1)
    st = (noise(q * [5, 0.8, 1], 1.0, seed + 9) - 0.5) * 2.2
    u = u + (noise(q, 0.6, seed) - 0.5) * 1.2
    v = v + (noise(q, 0.5, seed + 3) - 0.5) * 0.8
    best, val, idv = np.full_like(u, -1e9), np.full_like(u, -0.5), np.full_like(u, 0.5)
    fu, fv = np.floor(u), np.floor(v)
    for dj in (-2, -1, 0):
        for di in (-1, 0, 1):
            i, j = fu + di, fv + dj
            h, h2, h3 = hash2(i, j, seed), hash2(i, j, seed + 1), hash2(i, j, seed + 2)
            cu, cv = i + 0.5 + (h - 0.5) * 0.9, j + h2 * 0.8 - 0.4
            t = (v - cv) / (ln * (0.7 + 0.6 * h3))
            tc = np.clip(t, 0, 1)
            w = wid * (0.7 + 0.5 * h2) * (1 - tc) * np.sqrt(np.clip(tc * 3 + 0.2, 0, 1))
            e = np.abs(u - cu - (h3 - 0.5) * tc ** 1.5) / np.maximum(w, 1e-3)
            take = (t > 0) & (t < 1) & (e < 1) & (-cv > best)
            g = sstep(0, 0.3, tc)
            s = ((tc * 1.5 - 0.7) * (1 - 0.5 * e) - 0.35 * e * e + (h - 0.5) * 0.6) * g - 0.3 * (1 - g)
            val, best, idv = np.where(take, s, val), np.where(take, -cv, best), np.where(take, h, idv)
    return val * 0.8 + st * fine, idv


def pelt3(t, flow, f=14, seed=0, **kw):
    """`pelt` wrapped over a surface, flowing roughly along `flow`."""
    a = norm(flow)
    # two projections blended by the normal
    ref = V(1, 0, 0) if abs(a[0]) < 0.8 else V(0, 1, 0)
    b1 = norm(np.cross(a, ref)); b2 = np.cross(a, b1)
    v = t.p @ a * f * 0.8
    w = sstep(0.55, 0.8, np.abs(t.n @ b1))
    k1, i1 = pelt(t.p @ b1 * f, v, seed, **kw)
    k2, i2 = pelt(t.p @ b2 * f + 31.7, v, seed + 5, **kw)
    return lerp(k1, k2, w), lerp(i1, i2, w)


def field(fn, lo, hi):
    """A custom distance shape from fn(P) -> distances."""
    return Shape(fn, lo, hi)


def quill(base, tip, w, th=None, bend=(0, 0, 0), out=(0, 0, 1), n=5, rows=4, prof=(0.8, 1.0, 0.62, 0.0)):
    """A solid, tapering spike of fur with a flattened section."""
    a, b, k, o = V(base), V(tip), V(bend), norm(out)
    th = w * 0.6 if th is None else th
    d = norm(b - a)
    X = np.cross(o, d)
    X = norm(X) if np.linalg.norm(X) > 1e-4 else frame(d)[:, 0]
    ts = np.linspace(0, 1, rows)
    pr = ramp(prof, rows)
    pts = [lerp(a, b, t) + k * 4 * t * (1 - t) for t in ts]
    return sweep(pts, [(w * p + 1e-5, th * p + 1e-5) for p in pr], n, side=X, phase=90)


def soften(m, skin, w=0.6, centre=None):
    """Bend a fur mesh's normals toward those of the body beneath (or away
    from `centre`), so that separate locks shade as one mass."""
    n = m.normals()
    b = skin.normal(skin.snap(m.v)) if centre is None else norm(m.v - V(centre))
    o = m.copy()
    o.n = norm(lerp(n, b, w))
    return o


def strapmat(base="#5a3a24", edge="#2e1c12", stitch="#a88a64", studs=0, stud="#c8a060", length=1.0, stitches=40):
    """Leather for `band`: dark edges, stitching, studs."""
    def f(t):
        c = shade(fill(base, t), (fbm(t.p, 30, 2, 3) - 0.5) * 2.5, 0.6)
        e = np.minimum(t.v, 1 - t.v)
        c = over(c, edge, sstep(0.2, 0.1, e))
        c = shade(c, sstep(0.3, 0.5, e) * 0.3)
        if stitch:
            dash = ((t.u * stitches) % 1 < 0.55) * sstep(0.05, 0.02, np.abs(e - 0.24))
            c = over(c, stitch, dash * 0.7)
        if studs:
            du = ((t.u * studs) % 1 - 0.5) / studs * length
            dv = (t.v - 0.5) * 0.07
            d = np.hypot(du, dv)
            c = over(c, "#1a100a", sstep(0.02, 0.016, d) * 0.6)
            c = over(c, mix(stud, "#fff0c0", sstep(0.0, 0.01, dv)), sstep(0.015, 0.011, d))
        return c
    return Mat(f, "leather", pattern="none")


def dogbone(a, b, r, n=6, side=(0, 0, 1)):
    """A cartoon bone from a to b, its knobs spread along `side`."""
    a, b = V(a), V(b)
    L = np.linalg.norm(b - a)
    e = min(0.3, r * 1.6 / L)
    ts = [0, e * 0.35, e, e * 1.5, 1 - e * 1.5, 1 - e, 1 - e * 0.35, 1]
    pr = [(0.9, 0.5), (1.9, 1.0), (1.7, 1.0), (0.8, 0.75), (0.8, 0.75), (1.7, 1.0), (1.9, 1.0), (0.9, 0.5)]
    m = sweep([lerp(a, b, t) for t in ts], [(r * x, r * y) for x, y in pr], n, side=side, cap0=True, cap1=True)
    # pinch a notch between the knobs
    d = norm(b - a); X = frame(d, side)[:, 0]
    q = m.v - a
    t = q @ d / L; x = q @ X
    end = np.where(t < 0.5, 1, -1) * sstep(e * 1.2, 0, np.minimum(t, 1 - t)) * sstep(r * 0.8, 0, np.abs(x))
    m.v = m.v + np.outer(end * r * 0.9, d)
    return m


def frame_buckle(c, nrm, along, w, h, r, n=8, sides=4):
    """A squarish ring lying on a surface."""
    F = look_frame(nrm, along)
    a = np.linspace(0, 2 * np.pi, n, endpoint=False) + np.pi / n
    sq = lambda v: np.sign(v) * np.abs(v) ** 0.5
    P = np.stack([sq(np.cos(a)) * w, sq(np.sin(a)) * h, np.zeros(n)], 1)
    return loop_tube(P @ F.T + V(c), r, sides, nrm)


def loop_tube(P, r, n=4, up=(0, 0, 1)):
    """A closed tube through a loop of points."""
    P = np.asarray(P, float)
    T = norm(np.roll(P, -1, 0) - np.roll(P, 1, 0))
    U = np.broadcast_to(norm(up), P.shape)
    X = norm(np.cross(T, U)); Y = np.cross(X, T)
    a = np.linspace(0, 2 * np.pi, n, endpoint=False) + np.pi / n
    r = np.broadcast_to(r, (len(P),))[:, None, None]
    G = P[:, None] + (np.cos(a)[None, :, None] * X[:, None] + np.sin(a)[None, :, None] * Y[:, None]) * r
    G = np.concatenate([G, G[:1]])
    m = grid(G, True)
    t = m.v[m.f[:2 * n]]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    if (fn * (t.mean(1) - (P[0] + P[1]) / 2)).sum() < 0:
        m = Mesh(m.v, m.f[:, ::-1].copy(), None, m.uv)
    return m


def panel(a0, a1, b0, b1, nu=4, nv=4, scallop=0.2, billow=(0, 0, 0), bow_a=(0, 0, 0), bow_b=(0, 0, 0), edge=None):
    """Membrane stretched between two spars a0->a1 and b0->b1, its free edge
    scalloped inward. uv: u from spar a to spar b, v from root to edge."""
    a0, a1, b0, b1, bl = V(a0), V(a1), V(b0), V(b1), V(billow)
    ka, kb = V(bow_a), V(bow_b)

    def fn(u, v):
        s = math.sin(math.pi * u)
        w = v * (1 - scallop * s ** 0.8) if edge is None else v * edge(u)
        pa = lerp(a0, a1, w) + ka * 4 * w * (1 - w)
        pb = lerp(b0, b1, w) + kb * 4 * w * (1 - w)
        return lerp(pa, pb, u) + bl * s * math.sin(math.pi * min(1, v * 0.8 + 0.1 * v)) 
    return sheet(fn, nu, nv)


def spar_w(spars, sharp=2.0, reach=None):
    """Weights shared among spars [(bone, a, b), ...] by inverse distance."""
    def w(P):
        D = np.stack([seg_dist(P, a, b)[0] for _, a, b in spars], 1)
        E = 1 / (D + 0.01) ** sharp
        E[E < E.max(1, keepdims=True) * 0.05] = 0
        out = {}
        for i, (n, _, _) in enumerate(spars):
            out[n] = out.get(n, 0) + E[:, i]
        return out
    return w


def uv_w(mesh, fn):
    """Weights computed from a mesh's own uv: fn(u, v) -> {bone: w}."""
    d = fn(mesh.uv[:, 0], mesh.uv[:, 1])
    return lambda P: d


def gape(hinge, deg, length, width, back=0.0, drop=0.0, r=0.01):
    """The wedge of an open mouth hinged at `hinge`, opening toward +y and
    downward by `deg`. `drop` tilts the upper lip down."""
    h = V(hinge)
    a0, a1 = math.radians(drop), math.radians(drop + deg)
    n0 = V(0, math.sin(a0), math.cos(a0))      # out of the wedge, upward
    n1 = -V(0, math.sin(a1), math.cos(a1))     # out of the wedge, downward

    def f(P):
        q = P - h
        d = np.maximum(q @ n0, q @ n1)
        d = np.maximum(d, np.abs(q[:, 0]) - width)
        d = np.maximum(d, back - q[:, 1])
        return d
    return Shape(f, h - [width, 0.05, length], h + [width, length, length * 0.5])


def jaw_w(hinge, deg, drop=0.0, head="head", jaw="jaw", soft=0.012, back=0.03):
    """Weights splitting a head sculpted with its mouth open (see gape)."""
    h = V(hinge)
    a = math.radians(drop + deg / 2)
    n = V(0, math.sin(a), math.cos(a))

    def w(P):
        q = P - h
        k = sstep(soft, -soft, q @ n) * sstep(-back, back, q[:, 1])
        return {head: 1 - k, jaw: k}
    return w


def mirR(R):
    """The same rotation mirrored to the other side."""
    F = np.diag([-1.0, 1, 1])
    return F @ R @ F


def turn2(p, b, s, R):
    """Apply a right side rotation to bone b.R, or mirrored to b.L."""
    i = p.i(f"{b}.{s}")
    p.R[i] = (R if s == "R" else mirR(R)) @ p.R[i]
    return p


def keyed(t, *ks, zero=None):
    """Interpolate between keyed poses given as (time, {name: value}[, easing]).
    Names missing from a key take `zero[name]` or 0 (or zeros of that size)."""
    zero = zero or {}
    shape = {}
    for k in ks:
        for n, v in k[1].items():
            shape.setdefault(n, np.shape(v))
    out = {}
    for n, sh in shape.items():
        z = zero.get(n, np.zeros(sh) if sh else 0.0)
        out[n] = track(t, *[(k[0], k[1].get(n, z)) + tuple(k[2:]) for k in ks])
    return out


# ================================================================ built things: timber, iron, wheels
def paint(fn, kind="matte", **kw):
    """A material whose colour comes wholly from fn(texel)."""
    return Mat(fn, kind, pattern="none", **kw)


def n2(x, y, f=1.0, seed=0, z=0.0):
    """Value noise over a plane."""
    x = np.asarray(x, float)
    return noise(np.stack([x, y, np.broadcast_to(z, x.shape)], 1), f, seed)


def fbm2(x, y, f=1.0, seed=0, o=3, z=0.0):
    x = np.asarray(x, float)
    return fbm(np.stack([x, y, np.broadcast_to(z, x.shape)], 1), f, o, seed)


class Faces:
    """Collects flat or smooth polygons into one mesh."""

    def __init__(self):
        self.v, self.n, self.uv, self.f, self.k = [], [], [], [], 0

    def poly(self, pts, uv=None, out=None, nrm=None):
        """Add a convex polygon. `out` is the side it should face."""
        P = np.asarray(pts, float)
        fn = np.cross(P[1] - P[0], P[2] - P[0])
        if np.linalg.norm(fn) < 1e-12 and len(P) > 3:
            fn = np.cross(P[2] - P[0], P[3] - P[0])
        fn = norm(fn)
        uv = np.zeros((len(P), 2)) if uv is None else np.asarray(uv, float)
        N = np.broadcast_to(fn, P.shape) if nrm is None else np.broadcast_to(np.asarray(nrm, float), P.shape)
        idx = list(range(len(P)))
        if out is not None and fn @ V(out) < 0:
            idx = idx[::-1]
            if nrm is None:
                N = -N
        self.v.append(P); self.n.append(np.array(N)); self.uv.append(uv)
        self.f += [(self.k + idx[0], self.k + idx[i], self.k + idx[i + 1]) for i in range(1, len(P) - 1)]
        self.k += len(P)
        return self

    def mesh(self):
        return Mesh(np.vstack(self.v), self.f, np.vstack(self.n), np.vstack(self.uv))


class Batch:
    """Gathers rigid meshes by bone and material and adds them in one go."""

    def __init__(self, m):
        self.m, self.g = m, {}

    def put(self, mesh, bone, mat, sym=False, texel=None, ao=None):
        texel = getattr(mat, "texel", 1.0) if texel is None else texel
        ao = getattr(mat, "ao", 1.0) if ao is None else ao
        if sym:
            self.put(mesh.mirrored(), other(bone), mat, False, texel, ao)
        self.g.setdefault((bone, id(mat), texel, ao), (mat, []))[1].append(mesh)
        return mesh

    def done(self):
        for (bone, _, texel, ao), (mat, ms) in self.g.items():
            self.m.add(join(ms), bone, mat, texel=texel, ao=ao)
        self.g = {}


def stuff(fn, kind="matte", texel=1.0, ao=1.0, **kw):
    """`paint` that also remembers its texel density and occlusion for Batch."""
    mt = paint(fn, kind, **kw)
    mt.texel, mt.ao = texel, ao
    return mt


# Every face of a timber carries the number of its record in uv.x, so that
# one material can paint many timbers, each with its own size and extras.
_FACES = []
_SPAN = 16.0


def _record(**kw):
    _FACES.append(kw)
    return (len(_FACES) - 1) * _SPAN + 4.0


class Boards:
    """What a timber painter sees: x across the face and y along it in model
    units, w and l the face's size, seed, kind (0 face, 1 chamfer, 2 end)."""

    def __init__(self, t):
        i = np.floor(t.u / _SPAN).astype(int)
        self.t, self.i = t, i
        self.x, self.y = t.u - i * _SPAN - 4.0, t.v
        tab = _table()
        r = tab[i]
        self.w, self.l, self.seed, self.kind, self.n, self.tone = (r[:, k] for k in range(6))
        self.ex = np.minimum(self.x, self.w - self.x)
        self.ey = np.minimum(self.y, self.l - self.y)
        self.e = np.minimum(self.ex, self.ey)


_TAB = [np.zeros((0, 6))]


def _table():
    if len(_TAB[0]) < len(_FACES):
        _TAB[0] = np.array([[f["w"], f["l"], f["seed"], f["kind"], f.get("n", 1), f.get("tone", 0.0)] for f in _FACES])
    return _TAB[0]


def _extras(b, c):
    for i in np.unique(b.i):
        fn = _FACES[i].get("extra")
        if fn is not None:
            s = b.i == i
            c[s] = fn(b.x[s], b.y[s], b.w[s], b.l[s], c[s])
    return c


_SEED = [0]


def _next():
    _SEED[0] += 1
    return float(hash1(_SEED[0], 17))


def timber(a, b, w, h=None, up=(0, 0, 1), bev=0.0, caps=(True, True), hide=(), taper=1.0, boards=1, tone=0.0,
           extra=None, soft=0.0, seed=None, only=None, bev_top=False):
    """A squared timber from a to b, half width w and half height h along
    `up`. bev chamfers the long edges (bev_top: only the two upper ones).
    hide lists world directions of faces to leave out. boards splits each
    broad face into painted planks. extra(x, y, w, l, c) paints over faces,
    or only over those facing `only`."""
    a, b = V(a), V(b)
    h = w if h is None else h
    L = np.linalg.norm(b - a)
    D = (b - a) / L
    X = np.cross(D, up)
    X = norm(X) if np.linalg.norm(X) > 1e-5 else frame(D)[:, 0]
    Y = np.cross(X, D)
    seed = _next() if seed is None else seed
    hide = [norm(d) for d in hide]
    F = Faces()
    k = min(bev, w * 0.8, h * 0.8)
    if k <= 0:
        S = [(w, -h), (w, h), (-w, h), (-w, -h)]
        kinds = [0, 0, 0, 0]
    elif bev_top:
        S = [(w, -h), (w, h - k), (w - k, h), (-w + k, h), (-w, h - k), (-w, -h)]
        kinds = [0, 1, 0, 1, 0, 0]
    else:
        S = [(w, -h + k), (w, h - k), (w - k, h), (-w + k, h), (-w, h - k), (-w, -h + k), (-w + k, -h), (w - k, -h)]
        kinds = [0, 1] * 4
    S = np.array(S)
    P = lambda q, s: a + D * L * s + (X * q[0] + Y * q[1]) * lerp(1.0, taper, s)
    for i in range(len(S)):
        q0, q1 = S[i], S[(i + 1) % len(S)]
        e = q1 - q0
        wd = np.linalg.norm(e)
        o = norm(X * e[1] - Y * e[0])
        if any(o @ d > 0.8 for d in hide):
            continue
        nb = boards if kinds[i] == 0 and wd >= max(w, h) * 1.5 else 1
        ex = extra if (extra is not None and kinds[i] == 0 and (only is None or (norm(np.atleast_2d(only)) @ o > 0.7).any())) else None
        r = _record(w=wd, l=L, seed=(seed + 0.37 * i) % 1, kind=kinds[i], n=nb, tone=tone, extra=ex)
        pts = [P(q0, 0), P(q1, 0), P(q1, 1), P(q0, 1)]
        nrm = None
        if soft > 0 and k <= 0:
            nrm = [norm(o + (X * q[0] / w + Y * q[1] / h) * soft) for q in (q0, q1, q1, q0)]
        F.poly(pts, [(r, 0), (r + wd, 0), (r + wd, L), (r, L)], o, nrm)
    for s, on in ((0, caps[0]), (1, caps[1])):
        if on:
            r = _record(w=2 * w, l=2 * h, seed=seed, kind=2, tone=tone)
            F.poly([P(q, s) for q in S], [(r + q[0] + w, q[1] + h) for q in S], D * (1 if s else -1))
    return F.mesh()


def crate(c, half, axis=1, **kw):
    """A timber given by centre and half extents, its grain along `axis`."""
    c, half = V(c), V(half)
    d = np.eye(3)[axis] * half[axis]
    up = kw.pop("up", (0, 1, 0) if axis == 2 else (0, 0, 1))
    D = np.eye(3)[axis]
    X = norm(np.cross(D, up)); Y = np.cross(X, D)
    return timber(c - d, c + d, abs(X) @ half, abs(Y) @ half, up, **kw)


def plate(outline, o, ex, ey, th, bev=0.0, back=True, sides=True, boards=1, tone=0.0, extra=None, seed=None, grain=1):
    """A flat board cut to a 2D outline in the plane through o spanned by
    ex and ey, `th` thick toward ex x ey. Grain runs along ey (grain=1) or ex."""
    p = np.asarray(outline, float)
    if 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]) < 0:
        p = p[::-1]
    o, ex, ey = V(o), norm(ex), norm(ey)
    N = np.cross(ex, ey)
    lo, hi = p.min(0), p.max(0)
    seed = _next() if seed is None else seed
    q = p - lo
    sz = hi - lo
    if grain == 0:
        q, sz = q[:, ::-1], sz[::-1]
    W3 = lambda s, z: o + np.outer(s[:, 0], ex) + np.outer(s[:, 1], ey) + N * z
    F = Faces()
    T = triangulate(p)
    inner = p
    if bev > 0:
        e1 = norm(p - np.roll(p, 1, 0)); e2 = norm(np.roll(p, -1, 0) - p)
        n1, n2_ = np.stack([-e1[:, 1], e1[:, 0]], 1), np.stack([-e2[:, 1], e2[:, 0]], 1)
        nn = norm(n1 + n2_)
        inner = p + nn * bev / np.maximum((nn * n1).sum(1, keepdims=True), 0.5)
    qi = inner - lo
    if grain == 0:
        qi = qi[:, ::-1]
    top = W3(inner, th)
    r = _record(w=sz[0], l=sz[1], seed=seed, kind=0, n=boards, tone=tone, extra=extra)
    for tri in T:
        F.poly(top[tri], [(r + qi[i, 0], qi[i, 1]) for i in tri], N)
    bot = W3(p, 0.0)
    if back:
        r = _record(w=sz[0], l=sz[1], seed=(seed + 0.5) % 1, kind=0, n=boards, tone=tone - 0.1)
        for tri in T:
            F.poly(bot[tri], [(r + q[i, 0], q[i, 1]) for i in tri], -N)
    mid = W3(p, th - bev) if bev > 0 else top
    n = len(p)
    for i in range(n):
        j = (i + 1) % n
        e = p[j] - p[i]; L = np.linalg.norm(e)
        out = ex * e[1] - ey * e[0]
        if sides:
            r = _record(w=th, l=L, seed=seed, kind=0, tone=tone - 0.1)
            F.poly([bot[i], bot[j], mid[j], mid[i]], [(r, 0), (r, L), (r + th, L), (r + th, 0)], out)
        if bev > 0:
            r = _record(w=bev, l=L, seed=seed, kind=1, tone=tone)
            F.poly([mid[i], mid[j], top[j], top[i]], [(r, 0), (r, L), (r + bev, L), (r + bev, 0)], norm(out) + N)
    return F.mesh()


def grain(x, y, seed, f=1.0):
    """Painted wood grain in about -1..1; y runs along the fibres."""
    z = seed * 40
    warp = (n2(x * 9 * f, y * 2.2 * f, 1, 3, z) - 0.5) * 0.05 / f
    xx = x + warp
    broad = fbm2(xx * 22 * f, y * 2.5 * f, 1, 5, 2, z) - 0.5
    fine = n2(xx * 70 * f, y * 5 * f, 1, 7, z) - 0.5
    line = np.abs(n2(xx * 30 * f, y * 3 * f, 1, 11, z) - 0.5)
    streak = sstep(0.07, 0.0, line) * sstep(0.35, 0.6, n2(x * 12, y * 4, 1, 13, z))
    return broad * 2.2 + fine * 0.9 - streak * 0.9


def woodmat(base, dark=None, light=None, var=0.18, edge=0.012, f=1.0, amt=0.8, gap=0.006, cracks=0.5, texel=1.0, ao=0.5, post=None, end=None):
    """Hand painted timber for `timber`, `crate` and `plate`."""
    base = rgb(base)
    dark = base * [0.45, 0.38, 0.42] if dark is None else rgb(dark)
    light = np.minimum(1, base * [1.55, 1.5, 1.35] + 0.05) if light is None else rgb(light)
    endc = lerp(base, light, 0.35) if end is None else rgb(end)

    def col(t):
        b = Boards(t)
        x, w, seed = b.x, b.w, b.seed
        bw = w / b.n
        bi = np.minimum(np.floor(x / bw), b.n - 1)
        bx = x - bi * bw
        multi = b.n > 1
        sd = np.where(multi, hash2(bi, np.floor(seed * 97), 3), seed)
        tone = 0.5 + b.tone + (sd - 0.5) * var * 2
        g = grain(bx, b.y, sd, f)
        k = tone + g * 0.28 * amt
        # worn, lighter long edges and a dark seam right at the corner
        ex = np.minimum(bx, bw - bx)
        wear = n2(b.y * 14, bx * 30, 1, 21, sd * 9)
        k = k + sstep(edge * 2.2, edge * 0.4, ex) * (0.12 + 0.3 * wear) * (b.kind == 0)
        k = k + (b.kind == 1) * (0.22 + 0.25 * wear)
        k = k - sstep(0.05, 0.0, b.ey) * 0.12 * (b.kind == 0)
        if cracks > 0:
            # splits running in from either end
            cx = bw * (0.25 + 0.5 * hash1(np.floor(sd * 997), 5))
            cl = b.l * (0.15 + 0.3 * hash1(np.floor(sd * 997), 6))
            from_end = np.where(hash1(np.floor(sd * 997), 8) > 0.5, b.y, b.l - b.y)
            cw = 0.006 / f * np.clip(1 - from_end / cl, 0, 1)
            on = (hash1(np.floor(sd * 997), 9) < cracks) & (b.kind == 0) & (bw > 0.03)
            k = k - on * sstep(cw + 0.002, cw * 0.3, np.abs(bx - cx - 0.004 * np.sin(b.y * 40))) * 0.6 * (cw > 0)
        c = ramp3(dark, base, light, k)
        seam = sstep(gap, gap * 0.3, ex) * multi
        c = over(c, dark * 0.7, seam * 0.85)
        c = over(c, dark, sstep(0.004, 0.0, b.e) * 0.5 * (b.kind == 0))
        e = b.kind == 2
        if e.any():
            rr = np.hypot(x - w * (0.4 + 0.3 * seed), b.y - b.l * 0.45) + (n2(x * 40, b.y * 40, 1, 4) - 0.5) * 0.01
            ring_ = np.sin(rr * 260 * f) * 0.5
            ce = ramp3(dark, endc, light, 0.5 + b.tone + ring_ * 0.15 - sstep(edge, 0, b.e) * 0.3)
            c = np.where(e[:, None], ce, c)
        c = _extras(b, c)
        return post(t, b, c) if post else c
    return stuff(col, "wood", texel, ao)


def rivet(dx, dy, r, c, col, dark="#1a120c", light="#f0e0c0"):
    """Paint a domed rivet at offset (dx, dy) from its centre; dy is up."""
    d = np.hypot(dx, dy) / r
    c = over(c, dark, sstep(1.6, 1.0, np.hypot(dx, dy + r * 0.35) / r) * 0.6)
    body = ramp3(rgb(col) * 0.55, col, light, 0.5 + 0.45 * (dy / r) - 0.15 * (dx / r))
    c = over(c, body, sstep(1.1, 0.85, d))
    return over(c, light, sstep(0.45, 0.15, np.hypot(dx + r * 0.3, dy - r * 0.35) / r) * 0.8)


def rivets(spots, r, col="#8a8078", **kw):
    """An `extra` that paints rivets at (fx, fy) fractions of each face, or
    fn(w, l) -> list of (x, y)."""
    def f(x, y, w, l, c):
        pts = spots(w[0], l[0]) if callable(spots) else [(a * w[0], b * l[0]) for a, b in spots]
        for px, py in pts:
            c = rivet(x - px, y - py, r, c, col, **kw)
        return c
    return f


def ironk(P, f=14, seed=0):
    """Hammered, scratched metal in about -1..1."""
    d1, gp, cid = cells(P, f * 1.6, seed)
    return (fbm(P, f * 0.6, 3, seed) - 0.5) * 2.0 + (cid - 0.5) * 0.5 + (0.4 - d1) * 0.5


def ironmat(base="#6a625c", dark=None, light=None, rust="#7a4424", rusting=0.3, f=14, metal=0.45, gloss=0.5, edge=0.012,
            texel=1.0, ao=0.6, kind="metal", post=None):
    """Forged metal for timbers and plates: bright worn edges, rust blooms."""
    base = rgb(base)
    dark = base * [0.42, 0.40, 0.46] if dark is None else rgb(dark)
    light = np.minimum(1, base * 1.7 + 0.1) if light is None else rgb(light)

    def col(t):
        b = Boards(t)
        wear = noise(t.p, 30, 4)
        k = 0.5 + b.tone + ironk(t.p, f) * 0.22 + (b.seed - 0.5) * 0.1
        k = k + sstep(edge * 1.8, edge * 0.3, b.e) * (0.2 + 0.3 * wear) * (b.kind != 1) + (b.kind == 1) * 0.35
        k = k + 0.08 * t.n[:, 2]
        c = ramp3(dark, base, light, k)
        if rusting > 0:
            r = sstep(0.62 - rusting * 0.3, 0.75 - rusting * 0.3, fbm(t.p, f * 0.5, 3, 31))
            c = over(c, rust, r * 0.55)
        c = _extras(b, c)
        return post(t, b, c) if post else c
    return stuff(col, kind, texel, ao, metal=metal, gloss=gloss)


def metalmat(base="#6a625c", dark=None, light=None, rust="#7a4424", rusting=0.3, f=14, metal=0.45, gloss=0.5,
             texel=1.0, ao=0.6, kind="metal", post=None, lift=0.12):
    """Forged metal for any mesh, lit from above in the paint."""
    base = rgb(base)
    dark = base * [0.42, 0.40, 0.46] if dark is None else rgb(dark)
    light = np.minimum(1, base * 1.7 + 0.1) if light is None else rgb(light)

    def col(t):
        k = 0.5 + ironk(t.p, f) * 0.22 + lift * t.n[:, 2]
        c = ramp3(dark, base, light, k)
        if rusting > 0:
            r = sstep(0.62 - rusting * 0.3, 0.75 - rusting * 0.3, fbm(t.p, f * 0.5, 3, 31))
            c = over(c, rust, r * 0.55)
        return post(t, c) if post else c
    return stuff(col, kind, texel, ao, metal=metal, gloss=gloss)


def revolve(prof, n=12, hard=40, phase=0.0, arc=None, wob=None):
    """Turn a profile [(r, z), ...] about +z. Walking the profile, the
    outside lies to the right (so bottom to top on an outer wall). Creases
    sharper than `hard` degrees stay crisp. uv: u around 0..1, v distance
    along the profile. r = 0 closes an end. wob(angle, i) scales radii."""
    pr = np.asarray(prof, float)
    full = arc is None
    a0, a1 = (phase, phase + 360) if full else arc
    C = n if full else n + 1
    ang = np.radians(np.linspace(a0, a1, C, endpoint=not full))
    cs, sn = np.cos(ang), np.sin(ang)
    d = np.diff(pr, axis=0)
    L = np.linalg.norm(d, axis=1)
    acc = np.concatenate([[0], np.cumsum(L)])
    sn2 = np.stack([d[:, 1], -d[:, 0]], 1) / np.maximum(L, 1e-9)[:, None]
    cth = math.cos(math.radians(hard))
    vs, ns, uvs, fs = [], [], [], []
    k = 0

    def row(i, nn):
        nonlocal k
        r = np.full(C, pr[i, 0])
        if wob is not None:
            r = r * wob(ang, i)
        vs.append(np.stack([r * cs, r * sn, np.full(C, pr[i, 1])], 1))
        ns.append(np.stack([cs * nn[0], sn * nn[0], np.full(C, nn[1])], 1))
        uvs.append(np.stack([np.arange(C) / n, np.full(C, acc[i])], 1))
        k += C
        return k - C
    prev = None
    for i in range(len(d)):
        na = sn2[i].copy()
        if i > 0 and sn2[i - 1] @ sn2[i] > cth:
            na = norm(sn2[i - 1] + sn2[i])
        nb = sn2[i].copy()
        if i < len(d) - 1 and sn2[i + 1] @ sn2[i] > cth:
            nb = norm(sn2[i + 1] + sn2[i])
        A = prev if prev is not None else row(i, na)
        B = row(i + 1, nb)
        prev = B if i < len(d) - 1 and sn2[i + 1] @ sn2[i] > cth else None
        for j in range(n):
            j1 = (j + 1) % C
            if pr[i, 0] > 1e-6:
                fs.append((A + j, A + j1, B + j1))
            if pr[i + 1, 0] > 1e-6:
                fs.append((A + j, B + j1, B + j))
    return Mesh(np.vstack(vs), fs, np.vstack(ns), np.vstack(uvs))


def on_axis(mesh, c, axis, ref=None):
    """Place a mesh built about +z at c with its axis along `axis`."""
    return mesh.xf(frame(axis, ref), c)


# a wheel built about +z, stood up with its outer face toward +x
WHEEL = np.array([[0, 0, 1.0], [1, 0, 0], [0, 1, 0]])


def stud(c, nrm, r, h=None, n=4, up=(0, 0, 1)):
    """A cheap pyramid rivet."""
    c, d = V(c), norm(nrm)
    return cone(c - d * r * 0.2, c + d * (r * 0.8 if h is None else h), r, n, 45, side=np.cross(up, d) if abs(d[2]) < 0.95 else None).flat()


def hornmat(root, mid, tip, rings=8, depth=0.25, texel=1.2, ao=0.6, kind="bone", **kw):
    """Horn or tusk shaded from root to tip with growth rings."""
    def col(t):
        c = ramp3(root, mid, tip, t.v)
        s = (t.v * rings + 0.15 * noise(t.p, 20, 3)) % 1.0
        k = (s - 0.5) * 1.2 * (1 - t.v * 0.7) * depth * 3 + (fbm(t.p, 25, 2, 8) - 0.5) * 0.8
        return shade(c, k, 0.8)
    return stuff(col, kind, texel, ao, **kw)


def tusk(base, d, L, r, curl=(0, 0, 1), n=6, rows=4, flat=1.0, side=None):
    """A curved horn leaving `base` along d and curling toward `curl`."""
    a, d, cu = V(base), norm(d), norm(curl)
    ts = np.linspace(0, 1, rows)
    pts = [a + (d * t + cu * 0.55 * t * t) * L for t in ts]
    return sweep(pts, [(r * (1 - t) ** 0.75 + 1e-5, r * (1 - t) ** 0.75 * flat + 1e-5) for t in ts], n, side=side)


# ---------------------------------------------------------------- wheels and wreckage
def roll(p, wheels, dist, R):
    """Turn wheels as if rolled `dist` forward."""
    deg = math.degrees(dist / R)
    for w in wheels:
        p.rot(w, deg)
    return p


def rattle(t, n=8, seed=0, sharp=1.0):
    """A seamless, uneven jolting over one loop, in about -1..1."""
    x = (t % 1.0) * n
    i = int(math.floor(x)); u = x - i
    a, b = hash1(i % n, seed) * 2 - 1, hash1((i + 1) % n, seed) * 2 - 1
    u = u * u * (3 - 2 * u)
    return float(a + (b - a) * u ** sharp)


def knock(t, at, width=0.12):
    """A bump in a loop: a quick rise at phase `at` and a slower settle."""
    u = ((t - at) % 1.0) / width
    if u >= 1:
        return 0.0
    return math.sin(math.pi * u ** 0.6) * (1 - u * 0.5)


class Wreck:
    """Throws rigid pieces of a model loose and lays them on the ground."""

    def __init__(self, hull):
        self.h, self.m, self.pts = hull, hull.m, {}
        for i, b in enumerate(self.m.bones):
            s = hull.dom == i
            if s.any():
                self.pts[b.name] = hull.v[s] - b.head

    def low(self, bone, R, also=()):
        """Height of the lowest point of a piece relative to its bone.
        `also` names child pieces, or (child, rotation) pairs."""
        z = (self.pts[bone] @ R.T)[:, 2].min()
        for o in also:
            o, C = o if isinstance(o, tuple) else (o, np.eye(3))
            off = self.m.at(o) - self.m.at(bone)
            z = min(z, ((self.pts[o] @ C.T + off) @ R.T)[:, 2].min())
        return float(z)

    def rest(self, bone, x, y, R, z=0.0, also=()):
        """Where the bone of a piece lies when the piece rests at height z."""
        return V(x, y, z - self.low(bone, R, also))

    def lay(self, bone, x, y, R, z=0.0, also=()):
        """Like `rest`, but (x, y) is where the middle of the piece ends up."""
        P = self.pts[bone] @ R.T
        c = (P.min(0) + P.max(0)) / 2
        return V(x - c[0], y - c[1], z - self.low(bone, R, also))

    def fly(self, p, bone, t, t0, t1, pos, R, arc=0.0, drop=False, bounce_=0.03, spin=None, wob=6.0, also=(), ease_=None, floor=0.0):
        """Carry `bone` from where its parent holds it to (pos, R) between
        t0 and t1, over an arc or in a fall, then bounce and settle.
        spin = (axis, degrees) adds whole turns on the way."""
        if t <= t0:
            return p
        p0, R0 = p.where(bone), p.grot(bone)
        u = lin(t, t0, t1)
        if drop:
            e = u * u if ease_ is None else ease_(u)
            q = lerp(p0, pos, e)
            q[:2] = lerp(p0[:2], pos[:2], u * (2 - u) * 0.5 + e * 0.5)
        else:
            e = u if ease_ is None else ease_(u)
            q = lerp(p0, pos, e)
            q[2] += hop(u, arc)
        M = slerp(R0, R, e if drop else 1 - (1 - u) ** 1.5)
        if spin is not None and u < 1:
            M = M @ axis_angle(spin[0], spin[1] * (1 - (1 - u) ** 1.5))
        if t > t1:
            span = max(t1 - t0, 0.08)
            s = t - t1
            d1 = span * 0.5
            if s < d1:
                q = q + V(0, 0, hop(s / d1, bounce_))
            elif s < d1 * 1.6:
                q = q + V(0, 0, hop((s - d1) / (d1 * 0.6), bounce_ * 0.3))
            k = shake(t, t1, t1 + span * 1.1, 1.5, wob)
            if k:
                M = rotm(k, k * 0.6) @ M
                q = q + V(0, 0, max(0.0, self.low(bone, R, also) - self.low(bone, M, also)) * 0.5)
        if u < 1 or t > t1:
            lo = q[2] + self.low(bone, M, also)
            lim = min(floor, pos[2] + self.low(bone, R, also))
            if lo < lim:
                q = q + V(0, 0, lim - lo)
        p.place(bone, q, M)
        return p


def pivot(p, bone, about, R):
    """Rotate `bone` by R about a rest space point other than its head."""
    h = p.m.at(bone)
    i = p.i(bone)
    p.R[i] = R @ p.R[i]
    p.T[i] += (V(about) - h) - R @ (V(about) - h)
    return p


def board(w, l, seed=None, kind=0, n=1, tone=0.0, extra=None):
    """Register a face for the timber painters. Returns the offset to add
    to uv.x (across the face); uv.y runs along it."""
    return _record(w=w, l=l, seed=_next() if seed is None else seed, kind=kind, n=n, tone=tone, extra=extra)


def shingle(o, across, down, out, w, L, lift, th, cut=(0, 0, 0), mid=0.5, seed=None, tone=0.0, skew=0.0, under=False):
    """A split shingle. `o` is the middle of its upper edge; it runs L along
    `down` and its butt stands `lift` off the deck. `cut` lengthens the
    three points of the butt edge."""
    o, X, D, N = V(o), norm(across), norm(down), norm(out)
    seed = _next() if seed is None else seed
    r, rb, rs = board(w, L, seed, 0, tone=tone), board(w, th, seed, 2, tone=tone), board(th, L, seed, 1, tone=tone)
    P = lambda x, s, h: o + X * (x - w / 2 + skew * s / L) + D * s + N * h
    xs = (0.0, w * mid, w)
    ss = [L + c for c in cut]
    t0, t1 = P(0.004, 0, 0), P(w - 0.004, 0, 0)
    hi = [P(x, s, lift) for x, s in zip(xs, ss)]
    lo = [P(x, s, lift - th) for x, s in zip(xs, ss)]
    nrm = norm(N - D * lift / L)
    uv = lambda i: (r + xs[i], ss[i])
    F = Faces()
    F.poly([t0, hi[0], hi[1]], [(r, 0), uv(0), uv(1)], N, nrm)
    F.poly([t0, hi[1], t1], [(r, 0), uv(1), (r + w, 0)], N, nrm)
    F.poly([t1, hi[1], hi[2]], [(r + w, 0), uv(1), uv(2)], N, nrm)
    for i in range(2):
        F.poly([hi[i], lo[i], lo[i + 1], hi[i + 1]], [(rb + xs[i], th), (rb + xs[i], 0), (rb + xs[i + 1], 0), (rb + xs[i + 1], th)], D)
    F.poly([t0, lo[0], hi[0]], [(rs, 0), (rs, L), (rs + th, L)], -X)
    F.poly([t1, lo[2], hi[2]], [(rs, 0), (rs, L), (rs + th, L)], X)
    if under:
        F.poly([t0, lo[0], lo[2], t1], [(rs, 0), (rs, L), (rs + th, L), (rs + th, 0)], -N)
    return F.mesh()


def trundle(W, p, bone, t, t0, t1, t2, R, path, lean, fallR, z=0.0):
    """A wheel of radius R breaks loose at t0, rolls upright along `path`
    (x, y offsets) until t1, leaning over, and topples to fallR by t2."""
    if t <= t0:
        return p
    p0 = p.where(bone)
    d = V(path[0], path[1], 0)
    L = np.linalg.norm(d)
    head = math.degrees(math.atan2(-d[0], d[1]))
    if head > 90: head -= 180; sgn = -1
    elif head < -90: head += 180; sgn = -1
    else: sgn = 1
    u = lin(t, t0, t1)
    e = 1 - (1 - u) ** 1.6
    f = fall(t, t1, t2)
    q = p0 + d * (e + 0.12 * f)
    yaw = rotm(0, 0, head * ease(u * 2.5))
    spin = rotm(sgn * math.degrees(L * (e + 0.12 * f) / R))
    wob = 6 * math.sin(u * 14) * u
    M = slerp(yaw @ rotm(0, lean * u + wob), yaw @ fallR, f) @ spin
    q[2] = z - W.low(bone, M) + hop(lin(t, t0, t0 + (t1 - t0) * 0.4), 0.06)
    if t > t2:
        s = lin(t, t2, t2 + 0.15)
        M = rotm(8 * (1 - s) * math.sin(s * 12), 8 * (1 - s) * math.cos(s * 12)) @ M
        q[2] = z - W.low(bone, M)
    p.place(bone, q, M)
    return p


def scatter(mesh, gap, seed=0, tries=16):
    """Points spread evenly over a mesh, about `gap` apart. Returns (P, N)."""
    rng = np.random.default_rng(seed)
    t = mesh.v[mesh.f]
    A = 0.5 * np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
    n = int(A.sum() / gap ** 2 * tries) + 10
    k = rng.choice(len(t), n, p=A / A.sum())
    a, b = rng.random(n), rng.random(n)
    s = a + b > 1
    a[s], b[s] = 1 - a[s], 1 - b[s]
    C = t[k, 0] + (t[k, 1] - t[k, 0]) * a[:, None] + (t[k, 2] - t[k, 0]) * b[:, None]
    vn = mesh.normals()[mesh.f[k]]
    N = norm(vn[:, 0] * (1 - a - b)[:, None] + vn[:, 1] * a[:, None] + vn[:, 2] * b[:, None])
    cell, P, Q = {}, [], []
    around = [(i, j, l) for i in (-1, 0, 1) for j in (-1, 0, 1) for l in (-1, 0, 1)]
    for c, nn in zip(C, N):
        i, j, l = np.floor(c / gap).astype(int).tolist()
        if any((o - c) @ (o - c) < gap * gap for di, dj, dl in around for o in cell.get((i + di, j + dj, l + dl), ())):
            continue
        cell.setdefault((i, j, l), []).append(c)
        P.append(c); Q.append(nn)
    return np.array(P), np.array(Q)


def coinface(x, y, tone=0.0):
    """Shade 0..1 of a coin's face at (x, y) in radii, with y uphill."""
    d = np.hypot(x, y)
    lit = -0.4 * x + 0.9 * y
    rim = sstep(0.55, 0.7, d)
    k = 0.52 + tone + 0.22 * lit + rim * (0.2 + 0.35 * lit)
    k = k - (1 - rim) * sstep(0.3, 0.58, d) * (0.15 + 0.45 * np.maximum(lit, 0))
    return k - 0.6 * sstep(0.84, 1.0, d)


def coinpile(mesh, r, seed=0, squash=0.8, thick=0.35, gap=1.3):
    """Painter for a heap of coins lying over `mesh` like shingles, each
    overlapping those below it. Returns fn(P) -> shade 0..1."""
    rng = np.random.default_rng(seed)
    C, N = scatter(mesh, r * gap, seed)
    order = np.argsort(C[:, 2] + rng.normal(0, r * 0.7, len(C)))
    pile = []
    for c, n in zip(C[order], N[order]):
        up = V(0, 0, 1) - n * n[2]
        if np.linalg.norm(up) < 0.25:
            a = rng.uniform(0, 6.3)
            up = V(math.cos(a), math.sin(a), 0)
            up = up - n * (up @ n)
        Y = norm(up); X = np.cross(Y, n)
        a = rng.normal(0, 0.35)
        X, Y = X * math.cos(a) + Y * math.sin(a), Y * math.cos(a) - X * math.sin(a)
        pile.append((c, X, Y, n, r * rng.uniform(0.85, 1.15), rng.uniform(0.85, 1.15) * squash, rng.uniform(-0.12, 0.12)))

    def fn(P):
        out = np.full(len(P), 0.1)
        for c, X, Y, n, rr, sq, tone in pile:
            q = P - c
            s = np.nonzero((np.abs(q) < rr * 1.8).all(1))[0]
            if not len(s):
                continue
            q = q[s] / rr
            x, y, near = q @ X, (q @ Y) / sq, np.abs(q @ n) < 1.0
            d, de = np.hypot(x, y), np.hypot(x, y + thick)
            o = out[s] * (1 - 0.75 * sstep(1.35, 0.95, np.hypot(x - 0.1, y + thick + 0.3)) * near)
            o = np.where((de < 1) & near, 0.3 - 0.1 * x - 0.25 * sstep(0.8, 1.0, de), o)
            out[s] = np.where((d < 1) & near, coinface(x, y, tone), o)
        return np.clip(out, 0, 1)
    return fn


def coin(c, nrm, r, th=None, n=8, down=None, whole=True, back=False, spin=0.0):
    """A single coin whose face is centred on c. uv holds the position on
    the face in radii (y toward -down); on the edge uv.x is shifted by 4.
    With whole=False only the downhill half of the edge is built."""
    th = r * 0.35 if th is None else th
    nrm = norm(nrm)
    d = V(1, 0, 0) if down is None else V(down)
    d = d - nrm * (d @ nrm)
    Y = -norm(d) if np.linalg.norm(d) > 1e-4 else frame(nrm)[:, 1]
    X = np.cross(Y, nrm)
    a = math.radians(spin) + np.linspace(0, 2 * math.pi, n, endpoint=False) - math.pi / 2
    U = np.stack([np.cos(a), np.sin(a)], 1)
    c = V(c)
    R_ = U[:, :1] * X + U[:, 1:] * Y
    top = c + R_ * r
    F = Faces()
    F.poly(top, U, nrm, norm(nrm + R_ * 0.25))
    if back:
        F.poly(top - nrm * th, U, -nrm)
    for i in range(n):
        j = (i + 1) % n
        if not whole and (U[i, 1] + U[j, 1]) / 2 > 0.5:
            continue
        e = [(4 + U[i, 0], 1), (4 + U[j, 0], 1), (4 + U[j, 0], 0), (4 + U[i, 0], 0)]
        F.poly([top[i], top[j], top[j] - nrm * th, top[i] - nrm * th], e, R_[i] + R_[j], [R_[i], R_[j], R_[j], R_[i]])
    return F.mesh()


def coinshade(t):
    """Shade 0..1 for coins built by `coin`."""
    edge = t.u > 2
    return np.clip(np.where(edge, 0.2 + 0.2 * t.v, coinface(t.u * 0.97, t.v * 0.97, 0.0)), 0, 1)


def sack(c, r, h, n=10, seed=0, lean=(0, 0), bottom=True):
    """A tied sack standing on c. uv: u around, v up (0..1); the tie is at
    0.73 and the inside of the frill has v > 1."""
    rng = np.random.default_rng(seed)
    prof = [(0.62, 0.0), (0.95, 0.1), (1.02, 0.28), (0.9, 0.47), (0.6, 0.63), (0.27, 0.74), (0.44, 0.88), (0.4, 1.0)]
    ph = rng.uniform(0, 6, 4)
    a = np.linspace(0, 2 * math.pi, n, endpoint=False) + ph[0]
    alt = np.where(np.arange(n) % 2, 1.0, -1.0)
    rows, uvs = [], []
    for i, (rr, z) in enumerate(prof):
        w = 1 + 0.08 * np.sin(2 * a + ph[1] + i * 0.6) + 0.05 * np.sin(3 * a + ph[2])
        zz = np.full(n, z)
        if i == 4:
            w = w + 0.1 * alt
        if i >= 6:
            k = (i - 5) / 2
            w = 1 + 0.2 * alt * (0.6 + 0.4 * k) + 0.12 * np.sin(a + ph[3]) * k
            zz = z + k * (-0.04 * alt + 0.05 * np.sin(a + ph[2]))
        t = zz ** 2
        rows.append(np.stack([np.cos(a) * rr * w * r + lean[0] * t, np.sin(a) * rr * w * r + lean[1] * t, zz * h], 1))
        uvs.append(np.stack([np.arange(n) / n, zz], 1))
    g = grid(rows, True, cap0=bottom, uv=uvs)
    # the hollow inside the frill
    lip = rows[-1]
    ctr = V(lean[0] * 0.85, lean[1] * 0.85, 0.9 * h)
    v = np.vstack([lip, ctr])
    f = [(i, (i + 1) % n, n) for i in range(n)]
    inner = Mesh(v, f, None, np.vstack([np.stack([np.arange(n) / n, np.full(n, 1.1)], 1), [[0.5, 2.0]]]))
    g = join([g, inner])
    g.v = g.v + V(c)
    return g


def split(mesh, keep):
    """The triangles of a mesh for which keep(centres, normals) holds."""
    t = mesh.v[mesh.f]
    fn = norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]))
    f = mesh.f[keep(t.mean(1), fn)]
    used, inv = np.unique(f, return_inverse=True)
    return Mesh(mesh.v[used], inv.reshape(-1, 3), mesh.normals()[used], mesh.uv[used])
