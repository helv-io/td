"""Shared anatomy for dragons and wyverns: a trunk running from tail tip to
skull, a horned head with a hinged jaw, clawed legs and bat wings whose
membrane stays whole however the fingers fold."""
import math
import numpy as np
from .geo import *
from .paint import Mat, rgb, mix, noise, fbm
from .model import ease, other


FLIP = np.diag([-1.0, 1, 1])


# ---------------------------------------------------------------- small helpers
def hsh(i, j=0.0, seed=0.0):
    return np.modf(np.abs(np.sin(i * 127.1 + j * 311.7 + seed * 74.7) * 43758.5453))[0]


def ramp3(a, b, c, t):
    """Colour ramp through three stops for t in 0..1."""
    t = np.clip(np.asarray(t, float), 0, 1)
    return np.where((t < 0.5)[..., None], mix(a, b, t * 2), mix(b, c, t * 2 - 1))


def over(c, col, w):
    w = np.clip(np.asarray(w, float), 0, 1)
    return c + (rgb(col) - c) * w[..., None]


def mx(P):
    """Points folded onto the right side."""
    Q = np.array(P, float)
    Q[..., 0] = np.abs(Q[..., 0])
    return Q


def basis(d, n):
    """Frame with columns (d, n x d, n)."""
    d = norm(d)
    n = V(n) - d * np.dot(n, d)
    if np.linalg.norm(n) < 1e-6:
        n = np.cross(d, [0.3, 0.5, 0.8])
    n = norm(n)
    return np.stack([d, np.cross(n, d), n], 1)


def carry(d0, n0, d1, n1):
    """Rotation taking direction d0 and normal n0 onto d1 and n1."""
    return basis(d1, n1) @ basis(d0, n0).T


def slerp(A, B, w):
    if w <= 0:
        return np.array(A)
    if w >= 1:
        return np.array(B)
    D = A.T @ B
    ang = math.acos(max(-1.0, min(1.0, (np.trace(D) - 1) / 2)))
    if ang < 1e-6:
        return np.array(A)
    if ang > math.pi - 1e-3:
        i = int(np.argmax(np.diag(D)))
        ax = D[:, i] + np.eye(3)[i]
    else:
        ax = np.array([D[2, 1] - D[1, 2], D[0, 2] - D[2, 0], D[1, 0] - D[0, 1]])
    return A @ axis_angle(ax, math.degrees(ang) * w)


def facing(mesh, d):
    t = mesh.v[mesh.f]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]).sum(0)
    if fn @ V(d) < 0:
        mesh.f = mesh.f[:, ::-1].copy()
        mesh.n = None
    return mesh


def skin(m, mesh, W, material, sym=False, **kw):
    """Attach a mesh with explicit weights per vertex: {bone: array}."""
    W = {k: np.broadcast_to(np.asarray(v, float), (len(mesh.v),)).copy() for k, v in W.items()}
    W = {k: v for k, v in W.items() if v.max() > 1e-4}
    return m.add(mesh, lambda P: W, material, sym=sym, **kw)


def surface(P, uv=None, wrap=False):
    """Quad surface through P[rows, cols, 3]. A wrapped surface repeats its
    first column so that uv does not run backward across the seam."""
    P = np.asarray(P, float)
    R, C, _ = P.shape
    if uv is None:
        u, w = np.meshgrid(np.linspace(0, 1, C + (1 if wrap else 0)), np.linspace(0, 1, R))
        uv = np.dstack([u, w])
    uv = np.asarray(uv, float)
    if wrap:
        P = np.concatenate([P, P[:, :1]], 1)
        if uv.shape[1] == C:
            uv = np.concatenate([uv, uv[:, :1]], 1)
        C += 1
    return grid(P, False, uv=uv)


def closed(P, uv=None, cap0=True, cap1=True):
    """A closed tube through rings P[rows, cols, 3], capped at both ends."""
    P = np.asarray(P, float)
    R, C, _ = P.shape
    if uv is None:
        u, w = np.meshgrid(np.linspace(0, 1, C + 1), np.linspace(0, 1, R))
        uv = np.dstack([u, w])
    uv = np.asarray(uv, float)
    Q = np.concatenate([P, P[:, :1]], 1)
    if uv.shape[1] == C:
        uv = np.concatenate([uv, uv[:, :1]], 1)
    g = grid(Q, False, uv=uv)
    K = C + 1
    vs, uvs, F = [g.v], [g.uv], [g.f]
    n = len(g.v)
    for cap, i, flip in ((cap0, 0, True), (cap1, R - 1, False)):
        if not cap:
            continue
        vs.append(P[i].mean(0)[None]); uvs.append(np.array([[uv[i, :, 0].mean(), uv[i, 0, 1]]]))
        idx = i * K + np.arange(C)
        tri = np.stack([np.full(C, n), idx + 1, idx] if flip else [np.full(C, n), idx, idx + 1], 1)
        F.append(tri); n += 1
    mesh = Mesh(np.vstack(vs), np.vstack(F), None, np.vstack(uvs))
    # orient outward using the middle ring
    i = R // 2 if R > 2 else 0
    i = min(i, R - 2)
    t = mesh.v[mesh.f[i * C * 2:(i + 1) * C * 2]]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    c = (P[i].mean(0) + P[i + 1].mean(0)) / 2
    if (fn * (t.mean(1) - c)).sum() < 0:
        mesh.f = mesh.f[:, ::-1].copy()
    return mesh


def frames_along(C, side=(1, 0, 0)):
    """Tangents and carried side and up vectors along a polyline."""
    C = np.asarray(C, float)
    T = norm(np.gradient(C, axis=0))
    X = V(side) - T[0] * np.dot(side, T[0])
    if np.linalg.norm(X) < 1e-4:
        X = frame(T[0])[:, 0]
    X = norm(X)
    Xs, Ys = [], []
    for t in T:
        X = norm(X - t * np.dot(X, t))
        Xs.append(X); Ys.append(np.cross(t, X))
    return T, np.array(Xs), np.array(Ys)


def sweep(C, r, n=6, side=(1, 0, 0), cap0=False, cap1=False, phase=0.0, prof=None):
    """Tube through the given points (no resampling). r: radius or (rx, ry)
    per point. uv = (around 0..1, along 0..1)."""
    C = np.asarray(C, float)
    r = np.asarray(r, float)
    if r.ndim == 0 or len(r) != len(C):
        r = ramp(r, len(C))
    if r.ndim == 1:
        r = np.stack([r, r], 1)
    T, X, Y = frames_along(C, side)
    a = math.radians(phase) + np.linspace(0, 2 * np.pi, n, endpoint=False)
    cs, sn = np.cos(a), np.sin(a)
    if prof is not None:
        cs, sn = prof(a)
    P = C[:, None] + (r[:, 0, None] * cs)[..., None] * X[:, None] + (r[:, 1, None] * sn)[..., None] * Y[:, None]
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    u, w = np.meshgrid(np.linspace(0, 1, n + 1), L / max(L[-1], 1e-9))
    return closed(P, np.dstack([u, w]), cap0, cap1)


def bez(a, b, c, d=None, n=8):
    t = np.linspace(0, 1, n)[:, None]
    a, b, c = V(a), V(b), V(c)
    if d is None:
        return (1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c
    d = V(d)
    return (1 - t) ** 3 * a + 3 * t * (1 - t) ** 2 * b + 3 * t * t * (1 - t) * c + t ** 3 * d


def horn(pts, r, n=6, rows=8, flat=1.0, side=(1, 0, 0), power=0.85, rings=0.0, cap=False, tip=0.04):
    """A tapered horn through points. `rings` swells growth ridges."""
    C = spline(pts, rows)
    t = np.linspace(0, 1, rows)
    rr = r * (tip + (1 - tip) * (1 - t) ** power)
    if rings:
        rr = rr * (1 + rings * np.where(np.arange(rows) % 2 == 0, 1, -0.4) * (1 - t))
    return sweep(C, np.stack([rr * flat, rr], 1), n, side, cap0=cap, cap1=False)


def thorn(base, tip, r, bend=(0, 0, 0), n=5, rows=4, flat=1.0, side=(1, 0, 0), power=0.9):
    a, b = V(base), V(tip)
    C = bez(a, (a + b) / 2 + V(bend) * 2, b, n=rows)
    t = np.linspace(0, 1, rows)
    rr = r * (1 - t) ** power + r * 0.03
    return sweep(C, np.stack([rr * flat, rr], 1), n, side)


def blade(base, tip, w, th, back, n=4, rows=4, lean=0.0, belly=1.0):
    """A flattened spike or scute. It is `w` half wide in the plane of its
    axis and `back`, and `th` half thick across that plane."""
    a, b, k = V(base), V(tip), norm(back)
    d = b - a
    side = np.cross(d, k)
    side = norm(side) if np.linalg.norm(side) > 1e-9 else frame(d)[:, 0]
    t = np.linspace(0, 1, rows)
    L = np.linalg.norm(d)
    C = np.array([a + d * u + k * L * lean * (u * u - 0.3 * u) for u in t])
    prof = np.array([(1 - u) ** 0.75 * (1 + 0.25 * belly * math.sin(math.pi * min(1, u * 1.6))) for u in t])
    rr = np.stack([th * prof + th * 0.04, w * prof + w * 0.02], 1)
    return sweep(C, rr, n, side)


def knob(c, r, n=6, rows=4, R=None):
    """Low ellipsoid."""
    t = np.linspace(-np.pi / 2, np.pi / 2, rows + 1)[1:-1]
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    P = np.array([[(math.cos(q) * math.cos(s), math.cos(q) * math.sin(s), math.sin(q)) for s in a] for q in t])
    g = grid(P, True)
    K = len(t)
    v = np.vstack([g.v, [[0, 0, -1], [0, 0, 1]]])
    uv = np.vstack([g.uv, [[0.5, 0], [0.5, 1]]])
    F = list(map(tuple, g.f))
    for j in range(n):
        F.append((K * n, (j + 1) % n, j))
        F.append((K * n + 1, (K - 1) * n + j, (K - 1) * n + (j + 1) % n))
    return Mesh(v, F, None, uv).xf(R, c, r)


# ---------------------------------------------------------------- painted patterns
def shingles(a, b, seed=0.0, jit=0.22, long=1.15, point=0.25):
    """Overlapping rounded scales in cell units. `a` grows toward the head
    and each scale laps over the one behind it. Returns (rim 0 centre .. 1
    edge, along -1 free edge .. 1 root, across, cell id)."""
    i0 = np.floor(a + 0.5)
    n = len(a)
    best = np.full(n, -1e9)
    D, Q, K, I = np.ones(n), np.zeros(n), np.zeros(n), np.zeros(n)
    for di in (-1, 0, 1):
        i = i0 + di
        off = 0.5 * np.mod(i, 2)
        x = b - off
        j0 = np.floor(x)
        for dj in (0, 1):
            j = j0 + dj
            h1 = hsh(i, j, seed); h2 = np.modf(h1 * 57.31)[0]; h3 = np.modf(h1 * 913.7)[0]
            da = a - (i + (h1 - 0.5) * 2 * jit)
            db = x - j - (h2 - 0.5) * 2 * jit
            r = 0.80 + 0.14 * h3
            ws = 1 + point * np.clip(da, -1.2, 1.2)
            d = np.sqrt((da / long) ** 2 + (db / ws) ** 2) / r
            pr = np.where(d < 1, (i - i0) - d * 0.8 + h3 * 0.3, -10 - d)
            take = pr > best
            best = np.where(take, pr, best)
            D = np.where(take, d, D); Q = np.where(take, da / r, Q); K = np.where(take, db / r, K); I = np.where(take, h3, I)
    return np.minimum(D, 1.2), Q, K, I


def scale_k(a, b, **kw):
    """Shade 0..1 of painted scales: dark seams, a lit dome and a bright lip."""
    D, Q, K, I = shingles(a, b, **kw)
    body = sstep(1.02, 0.84, D)
    k = 0.30 + 0.36 * (1 - np.minimum(D, 1) ** 2) + 0.30 * sstep(0.5, -0.7, Q) + (I - 0.5) * 0.26
    k = k + 0.12 * sstep(0.6, 0.85, D) * sstep(0.0, -0.6, Q)
    return np.clip(k, 0, 1.1) * (0.12 + 0.88 * body)


def plates(a, x, chevron=0.5, curve=0.0):
    """Belly scutes. a in plate units growing toward the head, x across in
    -1..1. Returns shade 0..1 and the plate id."""
    s = a + chevron * np.abs(x) + curve * x * x
    i = np.floor(s)
    u = s - i  # 0 at the trailing lip, 1 tucked under the next plate
    groove = sstep(0.0, 0.07, u) * sstep(1.0, 0.93, u)
    k = 0.30 + 0.55 * (1 - u) ** 1.2
    k = k + 0.15 * sstep(0.25, 0.1, u)
    k = k * (1 - 0.35 * np.abs(x) ** 2)
    k = k + (hsh(i, 1.0) - 0.5) * 0.12
    return k * groove, i


def horn_mat(root, mid, tip, rings=9, amt=0.5, gloss=0.35):
    """Horn or claw shading along the mesh v, with growth rings."""
    def col(t):
        v = t.v
        c = ramp3(root, mid, tip, v * 1.15)
        if rings:
            r = (v * rings + 0.15 * np.sin(t.u * 6.283)) % 1.0
            g = (1 - sstep(0.0, 0.22, r)) * (1 - sstep(0.5, 0.9, v)) * amt
            c = over(c, rgb(root) * 0.7, g)
        return c
    return Mat(col, "bone", pattern="none", gloss=gloss)


# ---------------------------------------------------------------- trunk
class Trunk:
    """The body core from tail tip to the base of the skull, lying in the
    y-z plane. stations: (y, z, half width, depth above, depth below)."""

    def __init__(self, stations, n=160):
        S = np.asarray(stations, float)
        D = spline(S, n)
        self.ctrl = S
        C = np.stack([np.zeros(n), D[:, 0], D[:, 1]], 1)
        self.C = C
        self.s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
        self.L = self.s[-1]
        self.w, self.up, self.dn = np.maximum(D[:, 2], 0.002), np.maximum(D[:, 3], 0.002), np.maximum(D[:, 4], 0.002)
        T = norm(np.gradient(C, axis=0))
        self.T = T
        self.U = np.stack([np.zeros(n), -T[:, 2], T[:, 1]], 1)
        # arc length of each control station
        self.cs = self.s[np.round(np.linspace(0, n - 1, len(S))).astype(int)]
        self.bones = []

    def _i(self, s, A):
        s = np.asarray(s, float)
        if A.ndim == 1:
            return np.interp(s, self.s, A)
        return np.stack([np.interp(s, self.s, A[:, k]) for k in range(A.shape[1])], -1)

    def at(self, s):
        return self._i(s, self.C)

    def tan(self, s):
        return norm(self._i(s, self.T))

    def dorsal(self, s):
        return norm(self._i(s, self.U))

    def size(self, s):
        return self._i(s, self.w), self._i(s, self.up), self._i(s, self.dn)

    def surf(self, s, ang, k=1.0):
        """Point on the skin at arc length s; ang 0 on the spine, 90 on the
        right flank, 180 under the belly."""
        w, up, dn = self.size(s)
        a = math.radians(ang)
        c = math.cos(a)
        return self.at(s) + V(math.sin(a) * w * k, 0, 0) + self.dorsal(s) * c * (up if c > 0 else dn) * k

    def mark(self, i):
        """Arc length at control station i (fractional allowed)."""
        return float(np.interp(i, np.arange(len(self.cs)), self.cs))

    # ---- projection
    def project(self, P, step=2):
        """For points: arc length, lateral x, dorsal offset, and the local
        half width and depth."""
        P = np.asarray(P, float)
        idx = np.unique(np.concatenate([np.arange(0, len(self.C), step), [len(self.C) - 1]]))
        C = self.C[idx][:, 1:]
        S = self.s[idx]
        A, Bv = C[:-1], C[1:]
        AB = Bv - A
        LL = (AB ** 2).sum(1)
        out = np.zeros(len(P))
        q = P[:, 1:]
        for o in range(0, len(P), 20000):
            Q = q[o:o + 20000]
            best = np.full(len(Q), 1e9); bs = np.zeros(len(Q))
            for k in range(len(A)):
                d = Q - A[k]
                t = np.clip((d @ AB[k]) / LL[k], 0, 1)
                e = d - t[:, None] * AB[k]
                dist = (e ** 2).sum(1)
                better = dist < best
                best[better] = dist[better]
                bs[better] = S[k] + t[better] * (S[k + 1] - S[k])
            out[o:o + 20000] = bs
        c = self.at(out); U = self.dorsal(out)
        h = ((P - c) * U).sum(1)
        w, up, dn = self.size(out)
        return out, P[:, 0], h, w, np.where(h > 0, up, dn)

    # ---- distance field
    def sdf(self, s0=0.0, s1=None, pieces=8, keel=0.0, grow=0.0):
        """The trunk between two arc lengths as a list of shapes."""
        s1 = self.L if s1 is None else s1
        cuts = np.linspace(s0, s1, pieces + 1)
        return [self._piece(a, b, keel, grow) for a, b in zip(cuts, cuts[1:])]

    def _piece(self, s0, s1, keel, grow):
        n = max(3, int((s1 - s0) / (self.L / 70)) + 2)
        ss = np.linspace(s0, s1, n)
        C = self.at(ss)[:, 1:]
        w, up, dn = self.size(ss)
        w, up, dn = w + grow, up + grow, dn + grow
        A, AB = C[:-1], C[1:] - C[:-1]
        LL = (AB ** 2).sum(1)
        Nn = np.stack([-AB[:, 1], AB[:, 0]], 1) / np.sqrt(LL)[:, None]

        def f(P):
            q = P[:, 1:]
            best = np.full(len(P), 1e9)
            x = np.abs(P[:, 0])
            for k in range(len(A)):
                d = q - A[k]
                t = np.clip((d @ AB[k]) / LL[k], 0, 1)
                e = d - t[:, None] * AB[k]
                h = e @ Nn[k]
                along = np.sqrt(np.maximum((e ** 2).sum(1) - h * h, 0))
                ww = w[k] + (w[k + 1] - w[k]) * t
                dd = np.where(h > 0, up[k] + (up[k + 1] - up[k]) * t, dn[k] + (dn[k + 1] - dn[k]) * t)
                if keel:
                    ww = ww * (1 - keel * np.clip(h / dd, 0, 1) ** 2)
                ex, eh = x / ww, h / dd
                r = np.sqrt(ex * ex + eh * eh + (along / dd) ** 2)
                dist = (r - 1) * np.minimum(ww, dd)
                best = np.minimum(best, dist)
            return best
        R = max(w.max(), up.max(), dn.max())
        lo = np.array([-w.max(), *(C.min(0) - R)]); hi = np.array([w.max(), *(C.max(0) + R)])
        return Shape(f, lo, hi)

    # ---- skeleton
    def rig(self, spans):
        """spans: [(bone, s0, s1)] covering the trunk in order."""
        self.bones = sorted(spans, key=lambda b: b[1])

    def weigh_s(self, s, soft=0.5):
        """Weights along the trunk; `soft` is the share of each segment
        over which neighbours blend."""
        s = np.asarray(s, float)
        W = {}
        B = self.bones
        for i, (name, a, b) in enumerate(B):
            L = b - a
            w = np.ones_like(s)
            if i > 0:
                h = soft * min(L, B[i - 1][2] - B[i - 1][1])
                w = w * sstep(a - h, a + h, s)
            if i < len(B) - 1:
                h = soft * min(L, B[i + 1][2] - B[i + 1][1])
                w = w * (1 - sstep(b - h, b + h, s))
            if w.max() > 1e-4:
                W[name] = W.get(name, 0) + w
        return W

    def weigh(self, P, soft=0.5):
        return self.weigh_s(self.project(P)[0], soft)

    def w_at(self, s, soft=0.5):
        return {k: float(v[0]) for k, v in self.weigh_s([s], soft).items()}

    def coords(self, P):
        """Cached projection for painting: s, x, h, angle from the spine
        (0) to the belly (pi), and how far out the point lies (1 = skin)."""
        key = (len(P), float(P[0, 0]) if len(P) else 0, float(P[-1, 2]) if len(P) else 0, float(P[len(P) // 2, 1]) if len(P) else 0)
        c = getattr(self, "_cache", {})
        if key not in c:
            s, x, h, w, d = self.project(P)
            ang = np.arctan2(np.abs(x) / w, h / d)
            out = np.hypot(x / w, h / d)
            if len(c) > 6:
                c.clear()
            c[key] = (s, x, h, ang, out, w, d)
            self._cache = c
        return c[key]


class Limb:
    """Coordinates along a limb for painting and weighting: arc length from
    the root and the angle around it."""

    def __init__(self, pts, radii, side=(1, 0, 0), n=24):
        self.C = spline(pts, n) if len(pts) > 2 else np.array([lerp(V(pts[0]), V(pts[1]), u) for u in np.linspace(0, 1, n)])
        self.r = ramp(radii, n)
        self.s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(self.C, axis=0), axis=1))])
        self.L = self.s[-1]
        self.T, self.X, self.Y = frames_along(self.C, side)

    def coords(self, P):
        A, AB = self.C[:-1], np.diff(self.C, axis=0)
        LL = (AB ** 2).sum(1)
        # a soft blend over nearby segments keeps the coordinate continuous
        E, T_ = np.zeros((len(A), len(P))), np.zeros((len(A), len(P)))
        for k in range(len(A)):
            d = P - A[k]
            t = np.clip(d @ AB[k] / LL[k], 0, 1)
            e = np.sqrt(((d - t[:, None] * AB[k]) ** 2).sum(1))
            r = self.r[k] + (self.r[k + 1] - self.r[k]) * t
            E[k] = e - r; T_[k] = self.s[k] + t * (self.s[k + 1] - self.s[k])
        best = E.min(0)
        near = T_[E.argmin(0), np.arange(len(P))]
        soft = 0.35 * self.r.mean()
        w = np.exp(-(E - best) / soft) * (np.abs(T_ - near) < 3 * self.r.max())
        S = (w * T_).sum(0) / w.sum(0)
        c = np.stack([np.interp(S, self.s, self.C[:, i]) for i in range(3)], 1)
        q = P - c
        X = np.stack([np.interp(S, self.s, self.X[:, i]) for i in range(3)], 1)
        Y = np.stack([np.interp(S, self.s, self.Y[:, i]) for i in range(3)], 1)
        ang = np.arctan2((q * Y).sum(1), (q * X).sum(1))
        return S, ang, np.interp(S, self.s, self.r), best


class Hide:
    """Paints a sculpted body: scales flowing down the trunk and each limb,
    banded scutes under the belly.

    cols   (dark, base, light) of the scales
    belly  (dark, base, light) of the scutes
    cell   scale size in model units
    width  half angle of the belly in radians, a number or fn(s)
    """

    def __init__(self, T, cols, belly, cell=0.035, plate=0.055, width=0.8, chevron=-0.5, amt=1.0, back=0.18, kw=None, curve=0.0, soft=1.0):
        self.T, self.cols, self.bcols = T, cols, belly
        self.cell, self.plate, self.width, self.chev, self.amt, self.back = cell, plate, width, chevron, amt, back
        self.kw = kw or {}
        self.curve, self.soft = curve, soft
        g = (T.w * 2 + T.up + T.dn) / 4
        self.gmax = g.max()
        st = np.clip(cell * (g / self.gmax) ** 0.6, cell * 0.4, cell)
        self.cum = np.concatenate([[0], np.cumsum(np.diff(T.s) / st[1:])])
        bt = np.clip(plate * (g / self.gmax) ** 0.6, plate * 0.4, plate)
        self.bcum = np.concatenate([[0], np.cumsum(np.diff(T.s) / bt[1:])])
        self.around = max(4, round(math.pi * self.gmax / (cell * 1.1)))
        self.limbs = []
        self.extra = []

    def limb(self, pts, radii, k=0.9, fade=0.25):
        L = Limb(pts, radii)
        L.k, L.fade = k, fade
        L.around = max(5, round(2 * math.pi * np.mean(radii) / (self.cell * k * 1.1)))
        self.limbs.append(L)
        return L

    def _limbness(self, P):
        s, x, h, ang, out, w, d = self.T.coords(P)
        Q = mx(P)
        res = []
        for L in self.limbs:
            lo, hi = L.C.min(0) - L.r.max() * 1.6, L.C.max(0) + L.r.max() * 1.6
            sel = np.nonzero(np.all((Q > lo) & (Q < hi), 1))[0]
            if not len(sel):
                continue
            S, A, R, dist = L.coords(Q[sel])
            # the limb wins where the point is nearer its skin than the trunk's
            td = (out[sel] - 1) * (w[sel] + d[sel]) / 2
            wgt = sstep(-0.05, 0.15, (td - dist) / R) * sstep(0.5 * L.fade * L.L, L.fade * L.L + 1e-6, S) * sstep(R * 1.3, R * 0.8, dist)
            res.append((L, sel, S, A, R, wgt))
        return res

    def scales(self, t):
        T = self.T
        s, x, h, ang, out, w, d = T.coords(t.p)
        a = np.interp(s, T.s, self.cum)
        b = ang / math.pi * self.around
        n1 = fbm(t.p, 0.25 / self.cell, 2, 4) - 0.5
        bias = -self.back * sstep(1.3, 0.1, ang) + 0.10 * sstep(1.4, 2.3, ang) + n1 * 0.35
        k = 0.5 + (scale_k(a, b, **self.kw) - 0.5) * self.amt + bias
        for L, sel, S, A, R, wgt in self._limbness(t.p):
            la = 40 - S / (self.cell * L.k)
            # fold the pattern on the inner side of the limb to hide the wrap
            lb = ((A / (2 * math.pi)) % 1.0) * L.around
            lb = np.minimum(lb, L.around - lb) + 3.3
            lk = 0.5 + (scale_k(la, lb, seed=3.0, **self.kw) - 0.5) * self.amt + n1[sel] * 0.35 + 0.04
            k[sel] = lerp(k[sel], lk, wgt)
        c = ramp3(*self.cols, k)
        for fn in self.extra:
            c = fn(t, c)
        return c

    def belly_mask(self, t):
        s, x, h, ang, out, w, d = self.T.coords(t.p)
        lim = self.width(s) if callable(self.width) else self.width
        a = np.interp(s, self.T.s, self.bcum)
        # scalloped border following each scute
        lim = lim + 0.06 * np.sin(np.pi * (a % 1.0))
        e = (math.pi - ang) - lim
        m = sstep(0.05, -0.05, e) * sstep(1.45, 1.2, out)
        for L, sel, S, A, R, wgt in self._limbness(t.p):
            m[sel] *= 1 - wgt
        return m

    def scutes(self, t):
        s, x, h, ang, out, w, d = self.T.coords(t.p)
        a = np.interp(s, self.T.s, self.bcum)
        lim = self.width(s) if callable(self.width) else self.width
        xx = np.clip((math.pi - ang) / lim, 0, 1.2) * np.sign(x)
        k, i = plates(a, xx, self.chev, self.curve)
        k = 0.55 + (k - 0.55) * self.soft
        k = k + (fbm(t.p, 0.3 / self.cell, 2, 8) - 0.5) * 0.3
        return ramp3(*self.bcols, k)

    def apply(self, S, gloss=0.4):
        S.paint(self.belly_mask, Mat(self.scutes, "scale", pattern="none", gloss=gloss * 0.8))

    def mat(self, gloss=0.4):
        return Mat(self.scales, "scale", pattern="none", gloss=gloss)


def culled(shapes, k=0.0, reach=0.1):
    """Union of many shapes that only evaluates each near its bounds."""
    shapes = list(shapes)

    def f(P):
        d = np.full(len(P), reach + k)
        for s in shapes:
            near = np.all((P > s.lo - reach - k) & (P < s.hi + reach + k), 1)
            if near.any():
                d[near] = smin(d[near], s.f(P[near]), k)
        return d
    return Shape(f, np.min([s.lo for s in shapes], 0), np.max([s.hi for s in shapes], 0))


# ---------------------------------------------------------------- head
def almond(c, look, w, h, up=(0, 0, 1), depth=0.35, n=12, rows=2, tilt=0.0, lid=0.0, point=0.6):
    """An almond eye bulging toward `look`. Returns the mesh, a function
    giving (across, up) in -1..1 for points (+across is forward) and the
    frame. tilt raises the rear corner; lid lowers the upper lid in front."""
    c, d = V(c), norm(look)
    X = norm(np.cross(up, d))
    if X[1] < 0:
        X = -X
    Y = norm(np.cross(d, X))
    if Y @ V(up) < 0:
        Y = -Y
    R = axis_angle(np.cross(X, Y), -tilt)
    X, Y = R @ X, R @ Y
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ca, sa = np.cos(a), np.sin(a)
    yy = np.sign(sa) * np.abs(sa) ** (1 + point)
    yy = np.where(yy > 0, yy * (1 - lid * (0.5 + 0.5 * ca)), yy * (1 - lid * 0.3 * (0.5 - 0.5 * ca)))
    rings = []
    for k in range(rows + 1):
        r = 1.0 - k / (rows + 0.5)
        bulge = depth * w * math.sqrt(max(0, 1 - r * r)) if k else -0.25 * w
        rings.append(c + np.outer(ca * r * w, X) + np.outer(yy * r * h, Y) + d * bulge)
    g = closed(np.array(rings), None, False, True)
    g.v[-1] = c + d * depth * w
    facing(g, d)

    def loc(P):
        q = mx(P) - V(abs(c[0]), c[1], c[2])
        return (q @ X) / w, (q @ Y) / h
    return g, loc, (X, Y, d)


class Head:
    """A dragon skull with a hinged lower jaw, built in its own frame:
    origin at the neck joint, +y along the snout, +z up, one unit from the
    joint to the nose tip. `at`, `L` and `pitch` place it in the model."""

    def __init__(self, m, parent, at, L, pitch=0.0, skull=None, jaw=None, hinge=(0.10, -0.10), gape=0.0, girth=(1, 1, 1)):
        self.m, self.o, self.L = m, V(at), L
        self.k = V(girth) * L
        self.R = rotm(pitch)
        self.skull_st = np.asarray(skull, float)
        self.jaw_st = np.asarray(jaw, float)
        self.hinge = V(0, hinge[0], hinge[1])
        self.gape = gape
        self.J = rotm(gape)
        m.bone("head", parent, self.o, self.p(0, 0.8, 0.05))
        m.bone("jaw", "head", self.p(self.hinge), self.j(0, 0.85, -0.15))

    def p(self, x, y=None, z=None):
        q = V(x) if y is None else V(x, y, z)
        return self.o + (q * self.k) @ self.R.T

    def j(self, x, y=None, z=None):
        """A point of the lower jaw, given with the mouth shut."""
        q = V(x) if y is None else V(x, y, z)
        return self.p(self.hinge + (q - self.hinge) @ self.J.T)

    def loc(self, P):
        return ((np.asarray(P) - self.o) @ self.R) / self.k

    def jloc(self, P):
        return self.hinge + (self.loc(P) - self.hinge) @ self.J

    def mesh(self, g):
        return g.xf(self.R, self.o, self.k)

    def jmesh(self, g):
        return g.xf(self.J, self.hinge - self.J @ self.hinge).xf(self.R, self.o, self.k)

    def prof(self, y, jaw=False):
        """(half width, bottom, top) of the skull or jaw profile at y."""
        D = self._jd if jaw else self._sd
        return tuple(float(np.interp(y, D[:, 0], D[:, k])) for k in (1, 2, 3))

    # ---- building
    def build(self, skin_mat, jaw_mat, mouth_mat, sub=2, low=False, eye_at=0.42, eye_r=(0.10, 0.06),
              look=(0.80, 0.55, 0.18), texel=1.8, palate=0.07, sink=0.2, jowl=1.0, turn=0.5, lite=False):
        """Loft the skull and lower jaw from landmark sections.
        skull rows: (y, w, lip, top, shelf, tuck, flare, flat)
          w half width at the cheek, shelf pushes the brow out, tuck sinks
          the eye line, flare widens the jowl, flat squares the crown."""
        K = np.asarray(self.skull_st, float)
        ys = []
        for a, b in zip(K[:-1, 0], K[1:, 0]):
            ys += list(np.linspace(a, b, sub, endpoint=False))
        ys.append(K[-1, 0])
        # smooth interpolation of every column through the keys
        dense = spline(K, (len(K) - 1) * 20 + 1)
        self._sd = dense[:, :4]
        self._jd = spline(self.jaw_st, 80)
        self.tipy = K[-1, 0]
        self.y0 = self.hinge[1] + 0.10
        self.eye_r = eye_r
        self.low = low

        def row(y):
            return [float(np.interp(y, dense[:, 0], dense[:, c])) for c in range(1, dense.shape[1])]

        def sect(y):
            w, b, t, shelf, tuck, flare, flat = row(y)
            h = t - b
            P = lambda fx, fz, dx=0.0, dz=0.0: V(max(fx * w + dx, 0), y, b + fz * h + dz)
            o = [P(0, 1.0, 0, 0.012),
                 P(0.30 + 0.2 * flat, 0.965 + 0.02 * flat),
                 P(0.62 + 0.15 * flat, 0.86 + 0.06 * flat, shelf * 0.5, shelf * 0.3),
                 P(0.86 + 0.06 * flat, 0.70 + 0.05 * flat, shelf, shelf * 0.1),      # brow edge
                 P(0.90, 0.62, shelf * 0.2 - tuck * 0.6),                           # under brow
                 P(0.95, 0.50, -tuck),                                              # eye line
                 P(1.0, 0.36, flare * 0.6 - tuck * 0.3),                            # cheekbone
                 P(0.99, 0.20, flare),
                 P(0.95, 0.06, flare * 0.6),
                 P(0.88, 0.0, flare * 0.3),
                 P(0.74, 0.03)]
            if low:
                o = [o[i] for i in (0, 2, 3, 5, 6, 8, 9, 10)]
            elif lite:
                o = [o[i] for i in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10)]
            cav = palate * min(1, max(0, (y - self.y0 + 0.08) / 0.1)) * min(1, max(0, (self.tipy - 0.04 - y) / 0.1))
            inner = [V(0, y, b + cav * 1.2)] if low or lite else [V(w * 0.6, y, b + cav), V(0, y, b + cav * 1.3)]
            return o, inner
        self._sect = sect
        self._emit(ys, sect, skin_mat, mouth_mat, False, texel)

        jt = [(0.0, 0.0), (0.40, 0.03), (0.72, 0.16), (0.93, 0.42), (1.0, 0.70), (0.98, 0.90), (0.90, 1.0), (0.74, 0.97)]
        if low or lite:
            jt = [(0.0, 0.0), (0.6, 0.08), (0.95, 0.45), (1.0, 0.85), (0.9, 1.0), (0.72, 0.97)]
        ja, jb = self.jaw_st[0, 0], self.jaw_st[-1, 0]
        cy = self.hinge[1] + 0.12

        def jsect(y):
            w, b, t = self.prof(y, True)
            h = t - b
            pts = [V(fx * w + jowl * 0.04 * math.exp(-((y - cy) / 0.13) ** 2) * math.exp(-((fz - 0.6) / 0.3) ** 2) * (fx > 0.5), y, b + fz * h) for fx, fz in jt]
            cav = palate * 0.9 * min(1, max(0, (y - self.y0 + 0.1) / 0.1)) * min(1, max(0, (jb - 0.04 - y) / 0.1))
            inner = [V(0, y, t - cav)] if low or lite else [V(w * 0.6, y, t - cav), V(0, y, t - cav * 1.2)]
            return pts, inner
        self._jsect = jsect
        self._emit(list(np.linspace(ja, jb, max(6, int(len(ys) * 0.65)))), jsect, jaw_mat, mouth_mat, True, texel * 0.8)

        w, b, t, shelf, tuck, flare, flat = row(eye_at)
        # seat the eye on the skin, turned part way from the skin's own facing
        e = 0.04
        c0 = self.on(eye_at, 0.52)
        ty = self.on(eye_at + e, 0.52) - self.on(eye_at - e, 0.52)
        tz = self.on(eye_at, 0.60) - self.on(eye_at, 0.44)
        nrm = norm(np.cross(ty, tz))
        nrm = nrm if nrm[0] > 0 else -nrm
        self.eye_look = norm(lerp(nrm, norm(look), turn))
        self.eye_c = c0 - self.eye_look * eye_r[0] * sink + nrm * tuck * 0.3
        return self

    def _emit(self, ys, sect, skin_mat, mouth_mat, jaw, texel):
        outer, inner = [], []
        for y in ys:
            o, i = sect(y)
            o = np.array(o); i = np.array(i)
            M = V(-1, 1, 1)
            outer.append(np.vstack([o[:0:-1] * M, o]))
            inner.append(np.vstack([o[-1:], i, i[-2::-1] * M, o[-1:] * M]))
        O, I = np.array(outer), np.array(inner)
        xf = self.jmesh if jaw else self.mesh
        bone = "jaw" if jaw else "head"
        cen = (O.mean(1) + I.mean(1)) / 2
        for P, mt, tx, ao in ((O, skin_mat, texel, 1.0), (I, mouth_mat, 0.6, 0.5)):
            ends = []
            for k, d in ((0, -0.03), (-1, 0.015)):
                c = cen[k]
                ends.append(c + (P[k] - c) * 0.08 + V(0, d, 0))
            Q = np.concatenate([ends[0][None], P, ends[1][None]])
            u, v = np.meshgrid(np.linspace(-1, 1, Q.shape[1]), np.concatenate([[ys[0]], ys, [ys[-1]]]))
            g = surface(Q, np.dstack([u, v]))
            # outward test against the section centres
            C = np.concatenate([cen[:1], cen, cen[-1:]])
            t = g.v[g.f]
            fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            cc = np.repeat(C[:-1], (Q.shape[1] - 1) * 2, 0)
            sgn = (fn * (t.mean(1) - cc)).sum()
            if (sgn < 0) != (P is I):
                g.f = g.f[:, ::-1].copy()
            self.m.add(xf(g), bone, mt, texel=tx, ao=ao)

    def on(self, y, fz, lift=0.0, jaw=False):
        """Point in head units on the right side of the skull (or jaw) at y
        and height share fz (0 bottom .. 1 top)."""
        o, _ = (self._jsect if jaw else self._sect)(y)
        o = np.array(o[:-1])
        w, b, t = self.prof(y, jaw)
        z = b + (t - b) * fz
        q = o[int(np.argmax(o[:, 0]))]
        for i in range(len(o) - 1):
            z0, z1 = o[i, 2], o[i + 1, 2]
            if min(z0, z1) <= z <= max(z0, z1) and abs(z1 - z0) > 1e-6:
                q = lerp(o[i], o[i + 1], (z - z0) / (z1 - z0)); break
        return q + norm(V(q[0], 0, (q[2] - (b + t) / 2) * 0.7)) * lift

    def top(self, y, fx=0.0, lift=0.0):
        """Point on the crown at y, fx across the half width."""
        o, _ = self._sect(y)
        o = np.array(o[:3 if self.low else 4])
        w = self.prof(y)[0]
        return V(fx * w, y, np.interp(fx * w, o[:, 0], o[:, 2]) + lift)

    def put(self, g, material, sym=False, **kw):
        """Attach a mesh modelled in head units."""
        return self.m.add(self.mesh(g), "head", material, sym=sym, **kw)

    def jput(self, g, material, sym=False, **kw):
        return self.m.add(self.jmesh(g), "jaw", material, sym=sym, **kw)

    def brows(self, material, size=1.0, scowl=1.0, n=6, rows=7, back=0.2, lift=0.0, jut=0.2):
        """Heavy angular brow ridges overhanging the eyes."""
        ex, eh = self.eye_r
        c, L = self.eye_c, self.eye_look
        X = norm(np.cross((0, 0, 1), L)); X = X if X[1] > 0 else -X
        up = norm(V(0, 0, 1) - L * L[2])
        z = eh * lift

        def hug(q, d):
            w, b, t = self.prof(q[1])
            s_ = self.on(q[1], min(0.97, max(0.05, (q[2] - b) / (t - b))))
            return s_ + L * d
        p0 = hug(c + X * ex * 1.35 + up * (eh * (1.1 - 0.8 * scowl) + z), -ex * 0.2)
        p1 = c + X * ex * 0.6 + up * (eh * (1.2 - 0.4 * scowl) + z) + L * ex * jut * 0.6
        p2 = c - X * ex * 0.35 + up * (eh * (1.3 + 0.2 * scowl) + z) + L * ex * jut
        p3 = lerp(c - X * ex * 1.2 + up * (eh * 1.5 + z), hug(c - X * ex * 1.2 + up * (eh * 1.5 + z) + V(0, -back * 0.4, 0), 0), 0.6)
        p4 = hug(p3 + V(0, -back * 0.6, 0.02), -ex * 0.35)
        C = spline([p0, p1, p2, p3, p4], rows)
        r = ramp([0.45, 0.9, 1.0, 0.75, 0.3], rows) * 0.05 * size
        g = sweep(C, np.stack([r * 0.8, r * 1.3], 1), n, norm(up + L * 0.4), cap0=True)
        return self.put(g, material, sym=True, texel=1.5)

    def eyes(self, col, glow=0.8, tilt=14, lid=0.35, n=12, pupil=None, depth=0.4, point=0.6, shift=0.1, socket="#1a0806", rim=1.3, slit=None):
        w, h = self.eye_r
        if socket:
            s, _, _ = almond(self.eye_c - self.eye_look * w * 0.12, self.eye_look, w * rim, h * rim * 1.15, depth=depth * 0.7, n=n, rows=1, tilt=tilt, lid=lid * 0.7, point=point * 0.6)
            self.put(s, Mat(socket, "matte"), sym=True, ao=0.3, texel=0.5)
        g, loc, (X, Y, d) = almond(self.eye_c, self.eye_look, w, h, depth=depth, n=n, tilt=tilt, lid=lid, point=point)
        if slit:
            sw, sh_, sc = slit

            def paint(t):
                x, y = loc(self.loc(t.p))
                r = np.hypot((x - shift) / sw, y / sh_)
                return over(col(x, y), sc, sstep(1.1, 0.85, r))
        else:
            paint = lambda t: col(*loc(self.loc(t.p)))
        self.put(g, Mat(paint, "eye", glow=glow, gloss=0.6), sym=True, texel=3, ao=0)
        if pupil:
            pw, ph, pc = pupil
            c = self.eye_c + d * depth * w * 0.97 + X * w * shift
            F = np.stack([X, Y, d], 1)
            if np.linalg.det(F) < 0:
                F = np.stack([-X, Y, d], 1)
            self.put(knob(c, (pw * w, ph * h, 0.10 * w), 6, 3, F), Mat(pc, "matte", gloss=0.8), sym=True, ao=0)

    def teeth(self, material, upper, lower, inset=0.80, n=4, out=0.0, front=()):
        """upper/lower: [(y, length, radius)] per side; front: [(x, length, radius)]."""
        U, D = [], []
        for y, ln, r in upper:
            w, b, t = self.prof(y)
            base = V(w * inset, y, b + 0.03)
            tip = base + V(out + r * 0.3, -ln * 0.15, -ln - 0.03)
            U.append(thorn(base, tip, r, (0, ln * 0.08, 0), n, 3 if ln > 0.07 else 2, power=0.8))
        for x, ln, r in front:
            y = self.tipy - 0.06 - x * 0.4
            w, b, t = self.prof(y)
            base = V(x, y, b + 0.03)
            U.append(thorn(base, base + V(0, 0.005, -ln - 0.03), r, n=n, rows=2))
        for y, ln, r in lower:
            w, b, t = self.prof(y, True)
            base = V(w * inset * 0.97, y, t - 0.03)
            tip = base + V(out * 0.6, -ln * 0.1, ln + 0.03)
            D.append(thorn(base, tip, r, (0, ln * 0.06, 0), n, 3 if ln > 0.07 else 2, power=0.8))
        if U:
            self.put(join(U), material, sym=True, ao=0.5)
        if D:
            self.jput(join(D), material, sym=True, ao=0.5)

    def maw(self, mouth_mat, tongue_mat, throat_mat=None, n=6, web=0.30, tongue=1.0):
        """Tongue, throat and the cheek webs that close the corners of the
        mouth when the jaw drops."""
        y0 = self.y0
        y1 = self.jaw_st[-1, 0] - 0.14
        ys = np.linspace(y0 - 0.04, y0 + (y1 - y0) * tongue, 6)
        C = [V(0, y, self.prof(y, True)[2] - 0.05) for y in ys]
        C[3] = C[3] + V(0, 0, 0.015); C[-1] = C[-1] + V(0, 0, 0.035)
        rr = [(self.prof(y, True)[0] * 0.55 * f, 0.04 * f + 0.008) for y, f in zip(ys, (0.8, 1, 1, 0.9, 0.65, 0.2))]
        self.jput(sweep(C, rr, n, cap1=True), tongue_mat, ao=0.4)
        w, b, t = self.prof(y0 + 0.05)
        g = knob(V(0, y0 + 0.02, b), (w * 0.68, 0.10, 0.08), max(6, n + 2), 4 if n > 4 else 3)
        f = np.clip((b - g.v[:, 2]) / 0.08 * 0.5 + 0.5, 0, 1)
        P = np.array([lerp(self.p(q), self.j(q), ff) for q, ff in zip(g.v, f)])
        skin(self.m, Mesh(P, g.f, None, g.uv), {"head": 1 - f, "jaw": f}, throat_mat or mouth_mat, ao=0.2)
        if web:
            ya, yb = self.hinge[1] - 0.04, self.hinge[1] + web
            K = 5
            top, bot = [], []
            for i in range(K):
                u = i / (K - 1)
                y = lerp(ya, yb, u)
                w, b, t = self.prof(y)
                top.append(V(w * 0.80, y, b + 0.05))
                yj = lerp(max(ya, self.jaw_st[0, 0] + 0.02), yb - web * 0.2, u)
                wj, bj, tj = self.prof(yj, True)
                bot.append(V(wj * 0.82, yj, tj - 0.05))
            P, Wt = [], []
            for f in (0, 0.5, 1):
                row = []
                for i in range(K):
                    q = lerp(top[i], bot[i], f)
                    if f == 0.5:
                        q = q - V(0.01, (i / (K - 1)) * web * 0.3, 0)
                    row.append(lerp(self.p(q), self.j(q), f))
                P.append(row); Wt += [f] * K
            Wt = np.array(Wt)
            skin(self.m, facing(surface(P), (1, 0, 0)), {"head": 1 - Wt, "jaw": Wt}, mouth_mat, sym=True, ao=0.3)

    def mouth(self, gape=35, fwd=0.92):
        """Mark the point between the open jaws."""
        y = self.tipy * fwd
        q = V(0, y, self.prof(y)[1])
        mid = self.p(self.hinge + rotm(self.gape + gape * 0.5) @ (q - self.hinge))
        self.m.point("mouth", "head", mid)


# ---------------------------------------------------------------- wings
class Wing:
    """A pair of bat wings. The layout is drawn flat in (a, b): a runs out
    from the shoulder, b toward the leading edge.

    root     shoulder in model space
    span     model direction of +a
    lead     model direction of +b
    elbow, wrist   joints in (a, b)
    fingers  [(angle in degrees from +a toward +b, length, bow)] from the
             leading finger back
    anchor   where the trailing edge meets the flank, in model space
    """

    def __init__(self, m, parent, root, span, lead, elbow, wrist, fingers, anchor, anchor_bone=None,
                 segs=2, scale=1.0, upper=None, name="w", fold=None):
        self.m, self.parent, self.name = m, parent, name
        self.o = V(root)
        A = norm(span)
        Bv = norm(V(lead) - A * np.dot(lead, A))
        N = np.cross(A, Bv)
        self.A, self.B, self.N, self.k = A, Bv, N, scale
        self.anchor_bone = anchor_bone or parent
        self.segs = segs
        E2, W2 = V(elbow), V(wrist)
        self.S, self.E, self.W = self.o.copy(), self.p(E2), self.p(W2)
        self.F = []  # per finger: points along its curve
        for ang, ln, bow in fingers:
            r = math.radians(ang)
            d = V(math.cos(r), math.sin(r)); q = V(-d[1], d[0])
            pts2 = [W2 + d * ln * u + q * bow * ln * 4 * u * (1 - u) for u in np.linspace(0, 1, 13)]
            self.F.append(np.array([self.p(x) for x in pts2]))
        self.anchor = V(anchor)
        self.nf = len(fingers)
        nm = lambda s: f"{name}{s}.R"
        self.arm, self.fore = nm("arm"), nm("fore")
        m.bone(self.arm, parent, self.S, self.E, upper, sym=True)
        m.bone(self.fore, self.arm, self.E, self.W, sym=True)
        self.fb = []
        self.fj = []
        for i, C in enumerate(self.F):
            J = [C[int(round(12 * s / segs))] for s in range(segs + 1)]
            names = m.chain(f"{name}f{i}" + "{}.R", self.fore, J, sym=True)
            self.fb.append(names); self.fj.append(J)
        self.l1, self.l2 = np.linalg.norm(self.E - self.S), np.linalg.norm(self.W - self.E)
        self.fold = fold or {}

    def p(self, q, c=0.0):
        return self.o + (self.A * q[0] + self.B * q[1] + self.N * c) * self.k

    def flat(self, P):
        d = (np.asarray(P) - self.o) / self.k
        return np.stack([d @ self.A, d @ self.B], -1)

    # ---- weights
    def fcurve(self, i, u):
        C = self.F[i]
        x = np.clip(u, 0, 1) * 12
        j = min(int(x), 11)
        return lerp(C[j], C[j + 1], x - j)

    def fweight(self, i, u):
        """Weights along finger i."""
        if self.segs == 1:
            return {self.fb[i][0]: 1.0}
        x = min(max(u * self.segs - 0.5, 0), self.segs - 1)
        s = min(int(x), self.segs - 2)
        f = ease((x - s - 0.5) * 1.6 + 0.5)
        return {self.fb[i][s]: 1 - f, self.fb[i][s + 1]: f}

    def _rail(self):
        """The inner edge of the membrane: wrist, elbow, shoulder, anchor."""
        pts = [self.W, self.E, self.S, self.anchor]
        L = np.concatenate([[0], np.cumsum([np.linalg.norm(b - a) for a, b in zip(pts, pts[1:])])])
        return pts, L / L[-1]

    def rweight(self, u):
        pts, L = self._rail()
        h = 0.06
        a = ease((u - L[1]) / (2 * h) + 0.5)   # fore -> arm
        b = ease((u - L[2]) / (2 * h) + 0.5)   # arm -> body
        c = ease((u - L[2]) / max(1 - L[2], 1e-6))
        W = {self.fore: 1 - a, self.arm: a * (1 - b)}
        W[self.parent] = W.get(self.parent, 0) + b * (1 - c)
        W[self.anchor_bone] = W.get(self.anchor_bone, 0) + b * c
        return W

    def rcurve(self, u):
        pts, L = self._rail()
        k = min(int(np.searchsorted(L, u, "right")) - 1, 2)
        return lerp(pts[k], pts[k + 1], (u - L[k]) / (L[k + 1] - L[k]))

    def membrane(self, material, rows=6, cols=4, icols=6, scallop=0.22, iscallop=0.18, billow=0.06, texel=0.8, ao=0.5, start=0.04):
        """One welded sheet stretched between the fingers and on to the flank."""
        us = list(np.linspace(start, 1, rows + 1))
        _, L = self._rail()
        # make sure the elbow and shoulder sit on a row
        for j in L[1:3]:
            k = int(np.argmin([abs(u - j) for u in us]))
            if 0 < k < rows:
                us[k] = float(j)
        us = np.array(sorted(us))
        self.us = us
        columns = []
        for i in range(self.nf):
            inner = i == self.nf - 1
            nc = icols if inner else cols
            A = lambda u, i=i: self.fcurve(i, u)
            Aw = lambda u, i=i: self.fweight(i, u)
            B = self.rcurve if inner else (lambda u, i=i: self.fcurve(i + 1, u))
            Bw = self.rweight if inner else (lambda u, i=i: self.fweight(i + 1, u))
            width = np.linalg.norm(A(1) - B(1))
            for c in range(nc + (1 if inner else 0)):
                f = c / nc
                bow = math.sin(math.pi * f)
                pts, ws, uv = [], [], []
                for u in us:
                    if inner:
                        uu = u
                        q = lerp(A(u), B(u), f)
                        # draw the trailing edge in toward the elbow
                        pull = (self.E - lerp(A(1), B(1), f)) * iscallop * bow ** 0.9
                        q = q + pull * u ** 2.2
                    else:
                        uu = start + (u - start) * (1 - scallop * bow ** 0.8)
                        q = lerp(A(uu), B(uu), f)
                    q = q + self.N * billow * width * bow * math.sin(math.pi * min(1, u * 0.8))
                    w = {}
                    for kk, v in Aw(uu).items():
                        w[kk] = w.get(kk, 0) + v * (1 - f)
                    for kk, v in Bw(uu).items():
                        w[kk] = w.get(kk, 0) + v * f
                    pts.append(q); ws.append(w); uv.append((i + f, u))
                columns.append((pts, ws, uv))
        P = np.array([c[0] for c in columns]).transpose(1, 0, 2)
        UV = np.array([c[2] for c in columns]).transpose(1, 0, 2)
        g = facing(surface(P, UV), self.N)
        flatw = [columns[c][1][r] for r in range(len(us)) for c in range(len(columns))]
        self.mem = g
        self.memw = _stack(flatw)
        skin(self.m, g, self.memw, material, sym=True, texel=texel, ao=ao)
        return g

    def bones(self, material, r, claw=None, n=6, fn=4, lead=1.5, tipclaw=0.12, thumb=0.16, rows=5, knuckle=1.35, sink=0.5,
              spar=0.55, claws=None, crows=4, cn=4, lite=False):
        """Arm, finger spars and claws. r is the arm radius."""
        m = self.m
        S, E, W, N = self.S, self.E, self.W, self.N
        d1, d2 = norm(E - S), norm(W - E)
        C = [S - d1 * r * 2 * sink, S + d1 * self.l1 * 0.2, lerp(S, E, 0.6), E - d1 * r * 1.3, E + norm(d1 - d2) * r * 0.2, E + d2 * r * 1.3,
             lerp(E, W, 0.35), W - d2 * r * 1.6, W - d2 * r * 0.3, W + d2 * r * 0.8, W + d2 * r * 1.3]
        R = np.array([1.5, 1.4, 1.0, 0.95, 1.2, 1.0, 0.95, 0.78, knuckle, knuckle * 0.85, knuckle * 0.3]) * r
        wa = np.array([0, 0, 0, 0.15, 0.5, 0.85, 1, 1, 1, 1, 1.0])
        wp = np.array([0.7, 0.2, 0, 0, 0, 0, 0, 0, 0, 0, 0])
        if lite:
            keep = [0, 1, 3, 4, 5, 7, 8, 10]
            C, R, wa, wp = [C[i] for i in keep], R[keep], wa[keep], wp[keep]
        g = sweep(C, R, n, N)
        rep = lambda a: np.repeat(a, n + 1)
        skin(m, g, {self.arm: rep((1 - wa) * (1 - wp)), self.fore: rep(wa), self.parent: rep(wp)}, material, sym=True)
        for i in range(self.nf):
            us = np.linspace(0, 1, rows + 1)
            P = np.array([self.fcurve(i, u) for u in us])
            k = lead if i == 0 else 1.0
            rr = r * spar * k * (1 - 0.7 * us)
            rr = rr * (1 + 0.25 * np.exp(-((us - 0.5) / 0.08) ** 2)) if self.segs == 2 else rr
            g = sweep(P, rr, fn if i else fn + 1, N, phase=45)
            ws = _stack([self.fweight(i, u) for u in us])
            skin(m, g, {kk: np.repeat(v, (fn if i else fn + 1) + 1) for kk, v in ws.items()}, material, sym=True)
            if claw is not None and tipclaw and (claws is None or i < claws):
                d = norm(P[-1] - P[-2])
                ln = tipclaw * self.k * (1.25 if i == 0 else 1.0)
                back = -norm(np.cross(N, d))
                c = thorn(P[-1] - d * ln * 0.3, P[-1] + d * ln * 0.75 + back * ln * 0.5, max(rr[-1] * 1.6, r * 0.4), d * ln * 0.1 - back * ln * 0.12, cn, crows, side=N)
                m.add(c, self.fb[i][-1], claw, sym=True)
        if claw is not None and thumb:
            ln = thumb * self.k
            d = norm(d2 * 0.8 + self.B * 0.6 - self.A * 0.4)
            c = thorn(W, W + d * ln + self.A * ln * 0.35, r * 0.8, d * ln * 0.12 - self.A * ln * 0.22, cn + 1, crows + 1, side=N)
            m.add(c, self.fore, claw, sym=True)
        return self

    # ---- posing
    def _ang(self, d):
        return math.degrees(math.atan2(d @ self.B, d @ self.A))

    def chain_rots(self, G0, fold=0.0, spread=0.0, bend=0.0, hand=0.0, curl=0.0, swing=0.0, twist=0.0, arm=0.0, fan=None, stack=1.0):
        """Rotation of each wing bone (right side) given G0, the rotation of
        the wing as a whole.
        fold    0 as built .. 1 folded into the angles in self.fold
        arm, swing, hand   extra in-plane degrees for upper arm, forearm, fingers
        spread  extra degrees between neighbouring fingers
        bend    out of plane degrees at the wrist (toward +N)
        curl    out of plane degrees along each finger
        twist   roll of the hand about the forearm
        """
        F = self.fold
        a1, a2 = self._ang(self.E - self.S), self._ang(self.W - self.E)
        f1 = F.get("arm", a1 - 50); f2 = F.get("fore", a2 + 40)
        t1 = lerp(a1, f1, fold) + arm
        t2 = lerp(a2, f2, fold) + arm + swing
        rotN = lambda deg: axis_angle(self.N, deg)
        out = {}
        G1 = G0 @ rotN(t1 - a1)
        G2 = G0 @ rotN(t2 - a2)
        if twist:
            G2 = axis_angle(G2 @ (self.W - self.E), twist) @ G2
        out[self.arm], out[self.fore] = G1, G2
        fa = [self._ang(J[-1] - J[0]) for J in self.fj]
        shut = F.get("hand", f2 + 180)
        gap = F.get("gap", 7.0)
        mid = (self.nf - 1) / 2
        for i in range(self.nf):
            tgt = shut - gap * i
            ti = lerp(fa[i], tgt, fold) + arm + swing + hand + spread * (mid - i) * (1 - 0.7 * min(max(fold, 0), 1))
            if fan is not None:
                ti += fan[i]
            G = G2 @ rotN((ti - fa[i]) - (t2 - a2))
            d0 = norm(self.fj[i][-1] - self.fj[i][0])
            ax = np.cross(d0, self.N)
            b = bend + stack * fold * (i - mid) * 3.0
            if b:
                G = G @ axis_angle(ax, b)
            for s in range(self.segs):
                if curl:
                    ds = norm(self.fj[i][s + 1] - self.fj[i][s])
                    G = G @ axis_angle(np.cross(ds, self.N), curl / self.segs * (0.6 if s == 0 and self.segs > 1 else 1.0) * (1 + 0.15 * i))
                out[self.fb[i][s]] = G
        return out

    def turned(self, lift=0.0, sweep=0.0, pitch=0.0):
        """Whole wing rotation in body axes: lift raises the tip, sweep
        brings it forward, pitch > 0 drops the leading edge."""
        return rotm(0, 0, sweep) @ rotm(0, -lift, 0) @ rotm(pitch, 0, 0)

    def aimed(self, span, lead):
        """Whole wing rotation that points +a along span and +b along lead."""
        A = norm(span); Bv = norm(V(lead) - A * np.dot(lead, A))
        return np.stack([A, Bv, np.cross(A, Bv)], 1) @ np.stack([self.A, self.B, self.N], 1).T

    def order(self):
        seq = [(self.arm, None, self.S, self.E), (self.fore, self.arm, self.E, self.W)]
        for i in range(self.nf):
            for s in range(self.segs):
                seq.append((self.fb[i][s], self.fb[i][s - 1] if s else self.fore, self.fj[i][s], self.fj[i][s + 1]))
        return seq

    def apply(self, p, side, rots, world=0.0, floor=None, Gp=None):
        """Set the bones of one wing. rots are relative to the parent bone's
        rest frame; `world` blends them toward being absolute. `floor`
        keeps every joint above that height."""
        nm = (lambda n: n) if side == "R" else other
        mir = (lambda M: M) if side == "R" else (lambda M: FLIP @ M @ FLIP)
        mp = (lambda v: v) if side == "R" else (lambda v: v * V(-1, 1, 1))
        Gp = p.grot(self.parent) if Gp is None else Gp
        S = p.where(nm(self.arm))
        W, H = {}, {}
        for n, par, h, t in self.order():
            M = mir(rots[n])
            G = Gp @ M
            if world > 0:
                G = slerp(G, M, world)
            head = S if par is None else H[par][0] + W[par] @ (mp(h) - H[par][1])
            if floor is not None:
                d = G @ mp(t - h)
                if head[2] + d[2] < floor:
                    L = np.linalg.norm(d)
                    dz = max(-L * 0.98, min(L * 0.98, floor - head[2]))
                    hz = V(d[0], d[1], 0)
                    hz = norm(hz) if np.linalg.norm(hz) > 1e-6 else V(1 if side == "R" else -1, 0, 0)
                    nd = hz * math.sqrt(max(L * L - dz * dz, 0)) + V(0, 0, dz)
                    G = between(d, nd) @ G
            W[n] = G; H[n] = (head, mp(h))
            P = Gp if par is None else W[par]
            p.set(nm(n), P.T @ G)
        return W


def _stack(ws):
    names = sorted({k for w in ws for k in w})
    return {k: np.array([w.get(k, 0.0) for w in ws]) for k in names}


def spar_mat(dark, base, light, length=0.5, cell=0.03, amt=0.6):
    """Scales running along a swept spar."""
    def col(t):
        k = scale_k(-t.v * length / cell, np.abs(t.u - 0.5) * 5, seed=2.0)
        return ramp3(dark, base, light, 0.5 + (k - 0.6) * amt + (fbm(t.p, 8, 2) - 0.5) * 0.4)
    return Mat(col, "scale", pattern="none")


def membrane_mat(wing, dark, base, light, vein=None, edge=None, veins=1.0, seed=0.0):
    """Leathery wing skin: deep near the bones, glowing through the middle
    of each panel, with fine veins fanning from the wrist."""
    vein = rgb(vein) if vein is not None else rgb(dark)
    nf = wing.nf

    def col(t):
        i = np.minimum(np.floor(t.u), nf - 1)
        f = t.u - i
        u = t.v
        mid = np.sin(np.pi * np.clip(f, 0, 1))
        n1 = fbm(t.p, 5 / wing.k, 3, seed)
        k = 0.12 + 0.62 * mid ** 0.8 * sstep(0.05, 0.6, u) + (n1 - 0.5) * 0.7
        c = ramp3(dark, base, light, k)
        if veins:
            # veins branch off the bones and run out toward the edge
            wob = (noise(t.p, 9 / wing.k, seed + 2) - 0.5) * 0.25
            x = (f - 0.5) * 2
            ph = (u * 5.0 - np.abs(x) * 1.3 + wob * 3 + i * 0.37) % 1.0
            ln = (1 - sstep(0.0, 0.07, np.abs(ph - 0.5))) * sstep(0.1, 0.5, np.abs(x)) * sstep(0.1, 0.3, u)
            # a few long tendons from the wrist
            ph2 = (f * 3 + wob + 0.5) % 1.0
            ln2 = (1 - sstep(0.0, 0.05, np.abs(ph2 - 0.5))) * sstep(0.9, 0.2, u) * sstep(0.05, 0.2, u)
            c = over(c, vein, np.maximum(ln * 0.55, ln2 * 0.4) * veins)
        c = over(c, dark, (1 - sstep(0.0, 0.10, np.minimum(f, 1 - f))) * 0.6)
        if edge is not None:
            c = over(c, edge, sstep(0.86, 1.0, u) * 0.7)
        return c
    return Mat(col, "leather", pattern="none", gloss=0.15)


# ---------------------------------------------------------------- legs
class Leg:
    """A pair of legs. joints: hip, knee, ankle[, ball] for the right side;
    the last joint carries the foot, which ends at `toe`."""

    def __init__(self, m, parent, name, joints, toe, upper=0.0, toes=False, pole=None):
        self.m, self.parent, self.name = m, parent, name
        self.J = [V(j) for j in joints]
        self.toe = V(toe)
        n = len(self.J)
        self.b = [f"{name}{i}.R" for i in range(n)]
        pts = self.J + [self.toe]
        par = parent
        for i in range(n):
            m.bone(self.b[i], par, pts[i], pts[i + 1], upper if i == 0 else None, sym=True)
            par = self.b[i]
        self.foot = self.b[-1]
        self.toeb = None
        if toes:
            self.toeb = f"{name}t.R"
            m.bone(self.toeb, self.foot, self.toe, self.toe + (self.toe - self.J[-1]) * V(1, 1, 0) * 0.6, sym=True)
        d = norm(self.J[2] - self.J[0])
        e = self.J[1] - self.J[0]
        self.pole = norm(e - d * (e @ d)) if pole is None else norm(pole)
        self.sole = None
        self.len = sum(np.linalg.norm(b - a) for a, b in zip(self.J, self.J[1:]))

    def n(self, i, side):
        b = self.b[i] if isinstance(i, int) else i
        return b if side == "R" else other(b)

    def plant(self, p, side, off=(0, 0, 0), pitch=0.0, yaw=0.0, roll=0.0, bend=0.0, pole=None, curl=0.0, at=None, R=None,
              free=0.0, foff=(0, 0, 0), frot=(0, 0, 0), fpole=None, fbend=0.0, floor=None, wpole=None):
        """Put the head of the foot bone at its rest spot plus `off` (x
        outward), or at world point `at`. pitch > 0 tips the toes down, yaw
        turns them inward. `bend` tilts the cannon of a four joint leg.
        `free` blends toward a target carried by the parent bone: rest spot
        plus `foff`, turned by `frot`. `wpole` (x, y, z, weight) bends the
        knee toward a world direction."""
        sg = 1 if side == "R" else -1
        k = V(sg, 1, 1)
        rest = self.J[-1] * k
        tgt = rest + V(off) * k if at is None else V(at)
        Rf = rotm(pitch, roll * sg, yaw * sg) if R is None else R
        Rc = rotm(0, 0, yaw * sg) @ rotm(bend)
        Gp = p.grot(self.parent)
        pl = Gp @ (self.pole * k) if pole is None else Gp @ (V(pole) * k)
        if wpole is not None:
            pl = norm(lerp(pl, norm(V(wpole[:3]) * k), wpole[3]))
        if free > 0:
            t2 = p.where(self.parent, rest + V(foff) * k)
            R2 = Gp @ rotm(frot[0], frot[1] * sg, frot[2] * sg)
            C2 = Gp @ rotm(0, 0, frot[2] * sg) @ rotm(fbend)
            p2 = Gp @ ((self.pole if fpole is None else norm(fpole)) * k)
            tgt, Rf, Rc, pl = lerp(tgt, t2, free), slerp(Rf, R2, free), slerp(Rc, C2, free), norm(lerp(pl, p2, free))
        if floor is not None and self.sole is not None:
            # keep the claws out of the ground
            S_ = self.sole
            if self.toeb and curl:
                S_ = (S_ - self.toe) @ rotm(curl).T + self.toe
            low = ((S_ * k - rest) @ Rf[2]).min()
            if tgt[2] + low < floor:
                tgt = V(tgt[0], tgt[1], floor - low)
        b = [self.n(i, side) for i in range(len(self.b))]
        if len(b) == 4:
            c = (self.J[2] - self.J[3]) * k
            p.reach(b[0], b[1], b[2], tgt + Rc @ c, pl, Rc)
            p.orient(b[3], Rf)
        else:
            p.reach(b[0], b[1], b[2], tgt, pl, Rf)
        if self.toeb:
            p.set(self.n(self.toeb, side), rotm(curl))
        return self

    def pivot(self, pitch):
        """Offset (x out, y, z) that keeps the toes planted while the foot
        pitches up onto them."""
        d = self.toe - self.J[-1]
        return d - rotm(pitch) @ d

    def fk(self, p, side, a=0.0, b=0.0, c=0.0, d=0.0, out=0.0, twist=0.0, curl=0.0):
        """Swing the joints directly. Positive angles swing the lower end back."""
        sg = 1 if side == "R" else -1
        for i, ang in enumerate((a, b, c, d)[:len(self.b)]):
            p.set(self.n(i, side), rotm(ang, -out * sg, twist * sg) if i == 0 else rotm(ang))
        if self.toeb:
            p.set(self.n(self.toeb, side), rotm(curl))


def foot(m, leg, material, claw, at, fwd=(0, 1, 0), up=(0, 0, 1), size=0.1, toes=3, spread=28, length=1.0,
         clawlen=0.8, thick=1.0, n=6, dew=True, S=None, rows=4, cn=5, crows=4, hind=0.0):
    """A clawed foot. `at` is the centre of the pad at knuckle height. Toes
    fan about `fwd`. With a sculpt S the toes are blended into it."""
    at, f, u = V(at), norm(fwd), norm(up)
    x = norm(np.cross(f, u)); u = np.cross(x, f)
    bone = leg.toeb or leg.foot
    r = size * 0.26 * thick
    pads, nails = [], []
    for i in range(toes):
        a = (i - (toes - 1) / 2) / max((toes - 1) / 2, 1)
        d = axis_angle(u, -a * spread) @ f
        ln = size * length * (1 - 0.15 * abs(a))
        b0 = at + x * a * size * 0.42 - f * size * 0.15
        b1 = b0 + d * ln * 0.5 + u * r * 0.45
        b2 = b0 + d * ln
        if S is not None:
            S.add(limb(b0, b1, r * 1.15, r), bone, material, r * 0.5, True)
            S.add(limb(b1, b2, r, r * 0.85), bone, material, r * 0.4, True)
        else:
            C = spline([b0 - d * r, b1, b2 + d * r * 0.3], rows)
            pads.append(sweep(C, ramp([r * 1.1, r * 1.05, r * 0.95, r * 0.7], rows), n, x, cap1=True))
        cl = size * clawlen
        c0 = b2 - d * r * 0.3 + u * r * 0.15
        c1 = b2 + d * cl + (-u) * (r * 0.95)
        nails.append(thorn(c0, c1, r * 0.85, u * cl * 0.22 + d * cl * 0.08, cn, crows, flat=0.8, side=np.cross(d, u)))
    if dew:
        b0 = at - x * size * 0.45 - f * size * 0.45 + u * r * 0.6
        d = norm(-x * 0.8 + f * 0.5 - u * 0.3)
        cl = size * clawlen * 0.6
        m.add(thorn(b0, b0 + d * cl - u * cl * 0.4, r * 0.6, u * cl * 0.15, 4, 3), leg.foot, claw, sym=True)
    if hind:
        b0 = at - f * size * 0.4
        d = norm(-f - u * 0.2)
        ln = size * hind
        pads.append(sweep([b0, b0 + d * ln * 0.6 + u * r * 0.3, b0 + d * ln], [r, r * 0.9, r * 0.7], n, x, cap1=True))
        cl = size * clawlen * 0.8
        c0 = b0 + d * ln
        m.add(thorn(c0 - d * r * 0.3, c0 + d * cl - u * r, r * 0.75, u * cl * 0.2, cn, crows, side=x), leg.foot, claw, sym=True)
    if pads:
        m.add(join(pads), bone, material, sym=True)
    g = join(nails)
    m.add(g, bone, claw, sym=True)
    leg.sole = np.vstack([g.v[::3], [at - u * r, at - f * size * 0.6 - u * r]])


def spines(m, T, ss, height, material, width=0.5, thick=0.16, sweep_=0.6, ang=0, sink=0.85, n=4, rows=4, sym=False, out=0.0, lean=0.25):
    """A row of blades along the trunk. height: fn(s) or number."""
    for s in ss:
        h = height(s) if callable(height) else height
        if h <= 1e-4:
            continue
        base = T.surf(s, ang, sink)
        tg = T.tan(s)
        nrm = norm(T.surf(s, ang, 1.0) - T.at(s))
        nrm = norm(nrm + V(out, 0, 0))
        tip = base + nrm * h - tg * h * sweep_
        g = blade(base - nrm * h * 0.1, tip, h * width, h * thick, -tg, n, rows, lean)
        m.add(g, T.w_at(s), material, sym=sym)


# ---------------------------------------------------------------- motion helpers
def track(t, *ks):
    """Keyed values. Each key is (time, value[, ease]) where ease shapes the
    approach: 'e' smooth, 'l' linear, 's' snap out, 'i' accelerate, 'o' overshoot."""
    def val(v):
        return np.asarray(v, float) if np.ndim(v) else float(v)
    if t <= ks[0][0]:
        return val(ks[0][1])
    for k0, k1 in zip(ks, ks[1:]):
        if t <= k1[0]:
            u = (t - k0[0]) / max(k1[0] - k0[0], 1e-9)
            u = easing(u, k1[2] if len(k1) > 2 else "e")
            return val(k0[1]) + (val(k1[1]) - val(k0[1])) * u
    return val(ks[-1][1])


def easing(u, how="e"):
    u = min(1.0, max(0.0, u))
    if how == "e":
        return u * u * (3 - 2 * u)
    if how == "l":
        return u
    if how == "s":
        return 1 - (1 - u) ** 3
    if how == "q":
        return 1 - (1 - u) ** 2
    if how == "i":
        return u * u
    if how == "I":
        return u ** 3
    if how == "o":
        q = u - 1
        return 1 + 2.4 * q ** 3 + 1.4 * q ** 2
    if how == "E":
        return u * u * u * (u * (6 * u - 15) + 10)
    raise ValueError(how)


def glide(t, *ks, loop=False):
    """A smooth spline through (time, value) keys without stopping at each."""
    T = [k[0] for k in ks]; Y = [np.asarray(k[1], float) for k in ks]
    n = len(T)
    if loop:
        t = t % 1.0
        if t < T[0]:
            t += 1.0
        get = lambda j: (T[j % n] + j // n, Y[j % n])
        i = max(j for j in range(n) if T[j] <= t)
    else:
        if t <= T[0]:
            return float(Y[0]) if Y[0].ndim == 0 else Y[0].copy()
        if t >= T[-1]:
            return float(Y[-1]) if Y[-1].ndim == 0 else Y[-1].copy()
        get = lambda j: (T[min(max(j, 0), n - 1)], Y[min(max(j, 0), n - 1)])
        i = max(j for j in range(n) if T[j] <= t)
    (t0, y0), (t1, y1), (t2, y2), (t3, y3) = get(i - 1), get(i), get(i + 1), get(i + 2)
    h = t2 - t1
    u = (t - t1) / h
    m1 = (y2 - y0) / max(t2 - t0, 1e-9) * h if (loop or i > 0) else 0 * y1
    m2 = (y3 - y1) / max(t3 - t1, 1e-9) * h if (loop or i + 2 < n) else 0 * y1
    r = (2 * u ** 3 - 3 * u ** 2 + 1) * y1 + (u ** 3 - 2 * u ** 2 + u) * m1 + (-2 * u ** 3 + 3 * u ** 2) * y2 + (u ** 3 - u ** 2) * m2
    return float(r) if np.ndim(r) == 0 else r


def mixc(a, b, w):
    """Blend two control dicts."""
    if w <= 0:
        return dict(a)
    if w >= 1:
        return {**a, **b}
    o = dict(a)
    for k, v in b.items():
        u = a.get(k, 0.0)
        if isinstance(v, dict):
            o[k] = mixc(u if isinstance(u, dict) else {}, v, w)
        elif np.ndim(v) or np.ndim(u):
            o[k] = lerp(np.asarray(u, float) if np.ndim(u) else np.zeros(np.shape(v)) + u, np.asarray(v, float) if np.ndim(v) else np.zeros(np.shape(u)) + v, w)
        else:
            o[k] = u + (v - u) * w
    return o


def addc(a, **kw):
    """Control dict a plus offsets."""
    o = dict(a)
    for k, v in kw.items():
        u = o.get(k, 0.0)
        if isinstance(v, dict):
            o[k] = addc(u if isinstance(u, dict) else {}, **v)
        elif np.ndim(v) or np.ndim(u):
            o[k] = np.asarray(u, float) + np.asarray(v, float)
        else:
            o[k] = u + v
    return o


def withc(a, **kw):
    o = dict(a)
    for k, v in kw.items():
        o[k] = {**o[k], **v} if isinstance(v, dict) and isinstance(o.get(k), dict) else v
    return o


def seq(t, *ks):
    """Blend through (time, controls[, ease]) keys."""
    if t <= ks[0][0]:
        return dict(ks[0][1])
    for k0, k1 in zip(ks, ks[1:]):
        if t <= k1[0]:
            u = easing((t - k0[0]) / max(k1[0] - k0[0], 1e-9), k1[2] if len(k1) > 2 else "e")
            a, b = {**k1[1], **k0[1]}, {**k0[1], **k1[1]}
            return _extrap(a, b, u) if u > 1 else mixc(a, b, u)
    return dict(ks[-1][1])


def _extrap(a, b, u):
    o = {**a, **b}
    for k in o:
        if k in a and k in b:
            x, y = a[k], b[k]
            if isinstance(y, dict):
                o[k] = _extrap(x, y, u)
            elif np.ndim(y) or np.ndim(x):
                o[k] = np.asarray(x, float) + (np.asarray(y, float) - np.asarray(x, float)) * u
            else:
                o[k] = x + (y - x) * u
    return o


def step(u, stride, duty, lift, reach=0.5):
    """Foot path in a walk cycle: (forward, up, swing 0..1 or -1 when planted, stance 0..1)."""
    u = u % 1.0
    D = stride * duty
    y0, y1 = D * reach, -D * (1 - reach)
    if u < duty:
        s = u / duty
        return y0 - D * s, 0.0, -1.0, s
    s = (u - duty) / (1 - duty)
    v = -D / duty * (1 - duty) * 0.3
    y = (2 * s ** 3 - 3 * s ** 2 + 1) * y1 + (s ** 3 - 2 * s ** 2 + s) * v + (-2 * s ** 3 + 3 * s ** 2) * y0 + (s ** 3 - s ** 2) * v
    return y, lift * math.sin(math.pi * s) ** 0.8, s, 0.0


def tremor(t, f=9.0, ph=0.0):
    return math.sin(t * f * 6.283 + ph) * 0.6 + math.sin(t * f * 1.71 * 6.283 + ph * 2.3) * 0.4


# ---------------------------------------------------------------- posing helpers
class FK:
    """Cached forward kinematics over a Pose, for solvers that walk chains."""

    def __init__(self, p):
        self.p, self.B = p, p.m.bones

    def g(self, i):
        if isinstance(i, str):
            i = self.p.m.index[i]
        chain_ = []
        j = i
        while j >= 0:
            chain_.append(j); j = self.B[j].parent
        G, H, prev = np.eye(3), None, None
        for j in reversed(chain_):
            b = self.B[j]
            L = self.p.R[j] * self.p.S[j]
            if prev is None:
                G, H = L, b.head + self.p.T[j]
            else:
                H = H + G @ (b.head - self.B[prev].head + self.p.T[j])
                G = G @ L
            prev = j
        return G, H


def bend(p, bones, pitch=0.0, yaw=0.0, roll=0.0, w=None):
    """Spread a total bend over a chain."""
    n = len(bones)
    w = np.ones(n) / n if w is None else np.asarray(w, float) / np.sum(w)
    for b, k in zip(bones, w):
        p.rot(b, pitch * k, roll * k, yaw * k)


def lay(p, bones, dirs, radii=None, floor=0.0, w=1.0, ups=None):
    """Aim each bone of a chain along a world direction, keeping its far
    end at least `radii` above the floor. w blends from the current pose."""
    m = p.m
    fk = FK(p)
    i0 = m.index[bones[0]]
    G, H = fk.g(fk.B[i0].parent)
    par = fk.B[i0].parent
    for k, n in enumerate(bones):
        i = m.index[n]; b = fk.B[i]
        head = H + G @ (b.head - fk.B[par].head + p.T[i])
        cur = G @ p.R[i]
        d0 = b.tail - b.head
        L = np.linalg.norm(d0)
        dc = cur @ d0 / L
        dt = norm(lerp(dc, norm(dirs[k]), w)) if dirs is not None else dc
        r = (radii[k] if radii is not None else 0.0) + floor
        if head[2] + dt[2] * L < r:
            dz = max(-0.95, min(0.95, (r - head[2]) / L))
            hz = V(dt[0], dt[1], 0)
            hz = norm(hz) if np.linalg.norm(hz) > 1e-5 else V(0, -1, 0)
            dt = hz * math.sqrt(1 - dz * dz) + V(0, 0, dz)
        if ups is not None and ups[k] is not None:
            new = slerp(between(dc, dt) @ cur, carry(d0, (0, 0, 1) if abs(norm(d0)[2]) < 0.95 else (0, -1, 0), dt, ups[k]), w)
        else:
            new = between(dc, dt) @ cur
        p.R[i] = G.T @ new
        G, H, par = new, head, i
    return p


class Probe:
    """Points riding on bones, to measure where a posed body meets the ground."""

    def __init__(self, m):
        self.m, self.pts = m, {}

    def add(self, bone, P):
        self.pts.setdefault(bone, []).append(np.atleast_2d(np.asarray(P, float)))
        return self

    def gather(self, skip=(), only=None):
        """Take the outermost points of every rigidly bound part."""
        D = np.array([(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y or z], float)
        for part in self.m.parts:
            spec = part.W[0]
            if isinstance(spec, str) and spec not in skip and (only is None or spec in only):
                v = part.mesh.v
                self.add(spec, v[np.unique((v @ D.T).argmax(0))])
        return self

    def done(self):
        self.P = {b: np.vstack(v) for b, v in self.pts.items()}
        return self

    def low(self, p, bones=None):
        G, H = p.world()
        z = 1e9
        for b, P in self.P.items():
            if bones is not None and b not in bones:
                continue
            i = self.m.index[b]
            z = min(z, float(((P - self.m.bones[i].head) @ G[i][2] + H[i][2]).min()))
        return z


# ---------------------------------------------------------------- rig
class Drake:
    """Drives a whole dragon from a dict of controls.

    pos, rot     offset and (pitch, roll, yaw) of the hips
    bend         (pitch, roll, yaw) spread over spine and chest
    neck         (pitch, yaw, roll) spread over the neck
    arch         S bend of the neck: + pushes the head forward and down at
                 the base while the top curls back
    sway         sideways S of the neck
    head         (pitch, roll, yaw) of the head
    steady       0..1 how far the head holds the world aim `aim`
    aim          (pitch, roll, yaw) world aim of the head
    jaw          degrees open
    tail         (lift, curl, side) lift raises, curl bends up toward the tip,
                 side swings the tail toward +x
    twave        (amp, phase, waves) travelling sideways wave
    tlift        (amp, phase, waves) travelling vertical wave
    wing, wR, wL wing controls (shared, and offsets per side)
    """

    def __init__(self, m, T, neck, tail, wing, spine=("spine", "chest")):
        self.m, self.T, self.neck, self.tail, self.wing = m, T, list(neck), list(tail), wing
        self.spine = list(spine)
        # radius under each tail and neck joint, for resting on the ground
        span = {n: (a, b) for n, a, b in T.bones}
        self.trad = [float(max(T.size(span[n][0])[0], T.size(span[n][0])[2])) for n in self.tail]
        self.nrad = [float(T.size(span[n][1])[2]) for n in self.neck]

    def body(self, p, c):
        g = c.get
        p.move("hips", *g("pos", (0, 0, 0)))
        p.rot("hips", *g("rot", (0, 0, 0)))
        bp, br, by = g("bend", (0, 0, 0))
        bend(p, self.spine, bp, by, br)
        n = len(self.neck)
        npi, nyaw, nroll = g("neck", (0, 0, 0))
        arch, sway = g("arch", 0.0), g("sway", 0.0)
        for i, b in enumerate(self.neck):
            u = i / max(n - 1, 1) * 2 - 1  # -1 base .. 1 top
            k = 2.0 / n
            p.rot(b, npi / n - arch * u * k * 1.5, nroll / n, nyaw / n - sway * u * k * 1.5)
        hp, hr, hy = g("head", (0, 0, 0))
        st = g("steady", 0.0)
        if st > 0:
            G = p.grot("head")
            p.orient("head", slerp(G, rotm(*g("aim", (0, 0, 0))), min(st, 1)))
        p.rot("head", hp, hr, hy)
        p.rot("jaw", g("jaw", 0.0))
        # tail: bones run backward, so signs flip
        lift, curl, side = g("tail", (0, 0, 0))
        amp, ph, wv = g("twave", (0, 0, 1))
        la, lp, lw = g("tlift", (0, 0, 1))
        n = len(self.tail)
        for i, b in enumerate(self.tail):
            u = (i + 0.5) / n
            yaw = side / n * (0.6 + 0.8 * u) + amp * (0.4 + 1.2 * u) * math.sin(2 * math.pi * (ph - u * wv))
            pit = lift * max(0, 1 - i / 3) / 2 + curl / n * (0.4 + 1.2 * u) + la * (0.4 + 1.2 * u) * math.sin(2 * math.pi * (lp - u * lw))
            p.rot(b, pit, 0, yaw)

    def wingrots(self, p, c, side, Gp):
        """Rotations relative to the parent. `level` cancels that share of
        the body's own tilt, so raised wings stay upright in a rear."""
        w = addc(c.get("wing", {}), **c.get("w" + side, {}))
        W = self.wing
        G = W.turned(w.get("lift", 0), w.get("sweep", 0), w.get("pitch", 0))
        lv = w.get("level", 0.0)
        if lv:
            Gq = Gp if side == "R" else FLIP @ Gp @ FLIP
            G = slerp(np.eye(3), Gq.T, lv) @ G
        kw = {k: w[k] for k in ("fold", "spread", "bend", "hand", "curl", "swing", "twist", "arm") if k in w}
        return W.chain_rots(G, **kw)

    def wings(self, p, c, floor=None):
        Gp = p.grot(self.wing.parent)
        for s in "RL":
            self.wing.apply(p, s, self.wingrots(p, c, s, Gp), floor=floor, Gp=Gp)

    def slump(self, p, c, w, targets, floor=0.02):
        """Blend each wing from its posed shape toward one laid out in the
        world. targets[side] = (span, lead, controls), given for that side
        as if it were the right wing."""
        Gp = p.grot(self.wing.parent)
        for s in "RL":
            r = self.wingrots(p, c, s, Gp)
            span, lead, kw = targets[s]
            r2 = self.wing.chain_rots(self.wing.aimed(span, lead), **kw)
            Gq = Gp if s == "R" else FLIP @ Gp @ FLIP
            out = {k: slerp(Gq @ r[k], r2[k], w) for k in r}
            self.wing.apply(p, s, out, world=1.0, floor=floor, Gp=Gp)


def trunk_probe(m, T, probe=None, n=8):
    """Probe points round the trunk on every trunk bone."""
    pr = probe or Probe(m)
    for name, a, b in T.bones:
        pr.add(name, [T.surf(s, ang) for s in np.linspace(a, b, 4) for ang in np.linspace(0, 360, n, endpoint=False)])
    return pr


def isolate(S, groups):
    """Stop separate limbs of one sculpt from sharing skin weights: each
    vertex keeps only the limb group that holds it most."""
    m = S.m
    raw = S.weigh
    G = [[m.index[b] for b in g] for g in groups]

    def weigh(P):
        W = m.weights(P, raw(P))
        tot = np.stack([W[:, g].sum(1) for g in G], 1)
        top = tot.argmax(1)
        for i, g in enumerate(G):
            W[np.ix_(top != i, g)] = 0
        W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
        return {b.name: W[:, i] for i, b in enumerate(m.bones) if W[:, i].any()}
    S.weigh = weigh
    return S


def sides(leg):
    """Bone groups of the two legs of a pair."""
    b = leg.b + ([leg.toeb] if leg.toeb else [])
    return [b, [other(x) for x in b]]


def fin(root_a, root_b, tips, sag=0.35, bulge=(0, 0, 0), n=3):
    """A small scalloped membrane, as on an ear frill: stretched from the
    edge root_a..root_b out to a fan of tips. uv = (across, outward)."""
    a, b = V(root_a), V(root_b)
    tips = [V(t) for t in tips]
    cols = []
    K = len(tips)
    for i in range(K - 1):
        for j in range(n + (1 if i == K - 2 else 0)):
            f = j / n
            u = (i + f) / (K - 1)
            r = lerp(a, b, u)
            e = lerp(tips[i], tips[i + 1], f)
            e = lerp(e, r, sag * math.sin(math.pi * f))
            cols.append([lerp(r, e, v) + V(bulge) * math.sin(math.pi * v) * math.sin(math.pi * u) for v in (0, 0.5, 1)])
    P = np.array(cols).transpose(1, 0, 2)
    return surface(P)


def clear_floor(p, probe, bone, bones=None, floor=0.0, w=1.0, limit=60.0):
    """Tip `bone` about its joint just enough to lift the probe points of
    `bones` above the floor. w blends the correction in."""
    bones = bones or [bone]
    i = p.m.index[bone]
    R0 = p.R[i].copy()
    used = 0.0
    for _ in range(5):
        G, H = p.world()
        best, at = 1e9, None
        for b in bones:
            if b not in probe.P:
                continue
            j = p.m.index[b]
            Q = (probe.P[b] - p.m.bones[j].head) @ G[j].T + H[j]
            k = Q[:, 2].argmin()
            if Q[k, 2] < best:
                best, at = Q[k, 2], Q[k]
        if best >= floor - 1e-4 or used >= limit:
            break
        d = at - H[i]
        hz = V(d[0], d[1], 0)
        L = np.linalg.norm(hz)
        if L < 1e-4:
            break
        ang = min(math.degrees(math.atan2(floor - best + 1e-3, max(L, 0.08))), limit - used)
        used += ang
        p.orient(bone, axis_angle(np.cross(hz / L, (0, 0, 1)), ang) @ G[i])
    if w < 1:
        p.R[i] = slerp(R0, p.R[i], w)
    return p


def rest_head(p, probe, neck, dirs, radii, aim, w=1.0, floor=0.0, bones=("head", "jaw")):
    """Lay the neck along `dirs` with the head held at world rotation
    `aim`, raising the neck as far as the head needs to rest on the floor."""
    m = p.m
    ids = [m.index[b] for b in list(neck) + ["head"]]
    R0 = p.R[ids].copy()
    G0 = p.grot("head")
    radii = np.asarray(radii, float)
    ramp_ = np.linspace(0.3, 1, len(neck))
    lift = 0.0
    for _ in range(6):
        p.R[ids] = R0
        lay(p, neck, dirs, radii + lift * ramp_, floor)
        p.orient("head", aim)
        low = probe.low(p, list(bones)) - floor
        if low >= -1e-3:
            break
        lift -= low - 2e-3
    if w < 1:
        p.R[ids] = R0
        lay(p, neck, dirs, radii + lift * ramp_, floor, w)
        p.orient("head", slerp(G0, aim, w))
        # on the way down, hold the neck up wherever the head would dig in
        R1, G1 = p.R[ids].copy(), p.grot("head")
        up = 0.0
        for _ in range(4):
            low = probe.low(p, list(bones)) - floor
            if low >= -2e-3:
                break
            up -= low - 2e-3
            p.R[ids] = R1
            cur = [p.where(b, m.tip(b))[2] for b in neck]
            lay(p, neck, None, np.array(cur) + up * ramp_)
            p.orient("head", G1)
    return p
