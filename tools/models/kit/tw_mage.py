"""Helpers for the mage towers: faceted crystals and set gems, moulded
frames, swept horns and claws, rune glyphs, painters for gilt, glaze and
ice, little robed wizards, and the rigging and timing of their spells."""
import math
from contextlib import contextmanager
import numpy as np
from .geo import V, norm, lerp, sstep, rotm, axis_angle, between, frame, spline, ramp, join
from .paint import rgb, noise, fbm
from .model import Pose, ease, seg, lin, snap, fall, bump, wave
from .tower import Tower, back, TINY
from .scenery import (TAU, UP, ramp3, hsh, n2, col, over, Faces, facing, polar, outward, area2, inset, prism, rect,
                      cbox, revolve, ngon, flatpoly, Batch, face_coords, tint, grain,
                      stone_painter, Courses, masonry, round_s, sd_seg, sd_poly, wall_frame, adiff,
                      grime, shade_under, glow_spots, surface, voro)

O2 = (0, 0)

# ---------------------------------------------------------------- palettes
SAND = dict(base="#bcae96", warm="#c8b290", cool="#aca69c", dark="#5a4c4a", light="#f6ecd4", mortar="#62544c")
ARCANE = ("#22065e", "#3c0c98", "#5a14c4", "#7a22e0", "#9a3cf0", "#b868f8", "#e0b4ff")
FROST = ("#062a6e", "#0a4496", "#0e66b8", "#1a8ad0", "#3aaee2", "#7cd0f0", "#c4eeff")
STORM = ("#7a3a00", "#a85a00", "#cc7c00", "#e8a008", "#f4c020", "#fadc60", "#fff4b0")
GILT = ("#55300e", "#80501a", "#a87426", "#c8963a", "#e2b85c", "#f6dc96")
BRONZE = ("#3e200c", "#6a3c14", "#965c1c", "#bc8030", "#dcaa50", "#f4d48c")
SILVER = ("#3c4658", "#5c6880", "#808ca2", "#a4b0c2", "#c6d0de", "#e8eef6")
AZURE = ("#0e2a5c", "#163e80", "#1e56a4", "#2c70c0", "#4a8ed4", "#7cb4e8")


# ---------------------------------------------------------------- the tower
class Spire(Tower):
    """A Tower with two additions. Fittings made of several materials can
    be held together in one chunk (`hold`), and the shot carries along
    every bone hanging below those it moves, because the game lays the
    shot over the idle one bone at a time."""
    def __init__(self, name, **kw):
        super().__init__(name, **kw)
        self.rides = {}

    def ride(self, bone, at, whole=False):
        """Let a moving part ride on the chunk chosen for point `at`."""
        self.rides[bone] = (V(at), whole)

    def regroup(self, parts):
        super().regroup(parts)
        cuts = list(self.opts["cuts"])
        n = self.opts["split"]
        phase = np.random.default_rng(self.opts["seed"]).uniform(0, 2 * math.pi)
        where = {c["name"]: self.index[c["name"]] for c in self.chunks}
        cores = sorted((int(k[1:].split("_")[0]), i) for k, i in where.items())

        def chunk(c, whole):
            s = int(np.searchsorted(cuts, c[2]))
            k = -1
            if not whole and s > 0 and n > 1 and math.hypot(c[0], c[1]) >= 0.16:
                a = (math.atan2(c[1], c[0]) + phase) % (2 * math.pi)
                k = int(a / (2 * math.pi) * n) % n
            for nm in (f"c{s}_{k + 1}", f"c{s}_0"):
                if nm in where:
                    return where[nm]
            return min(cores, key=lambda q: abs(q[0] - s))[1]
        # the baker measures height from a sample of vertices and may miss a tip
        q = Pose(self)
        self._idle(q, 0.0)
        G, H = q.world()
        heads = np.array([b.head for b in self.bones])
        top = 0.0
        for p in parts:
            j = p.W.argmax(1)
            z = np.einsum("nj,nj->n", G[j][:, 2], p.mesh.v - heads[j]) + H[j][:, 2]
            top = max(top, float(z.max()))
        self.meta.setdefault("height", round(top, 4))
        for p in parts:
            for idx, c, whole in getattr(p, "holds", ()):
                p.W[idx] = 0
                p.W[idx, chunk(c, whole)] = 1
        for b, (c, whole) in self.rides.items():
            self.bones[self.index[b]].parent = chunk(c, whole)
        for nm, (b, pt) in list(self.points.items()):
            h = getattr(self, "held", {}).get(id(pt))
            if h:
                self.points[nm] = (self.bones[chunk(*h)].name, pt)

    def _clips(self):
        super()._clips()
        if not FREE:
            for b in self.bones:
                if b.parent >= 0 and self.bones[b.parent].upper:
                    b.upper = 1.0


# ---------------------------------------------------------------- batches by material and bone
class _B(Batch):
    def add(self, mesh, *a, **kw):
        m = super().add(mesh, *a, **kw)
        self.holds.append(self.shop.held if self.bone == "root" else None)
        return m


class Shop:
    """Keeps one Batch per material and bone, made on demand."""

    def __init__(self, T, seed=1):
        self.T, self.seed = T, seed
        self.kinds, self.b, self.post = {}, {}, []
        self.rng = np.random.default_rng(seed)
        self.held = None
        self.on = "root"
        T.held = {}

    @contextmanager
    def onto(self, bone):
        """Everything added inside without a bone of its own rides `bone`."""
        old, self.on = self.on, bone
        try:
            yield
        finally:
            self.on = old

    def kind(self, name, painter, post=True, **kw):
        kw.setdefault("ao", 0.8)
        self.kinds[name] = (painter, post, kw)

    @contextmanager
    def hold(self, at, whole=False):
        """Everything added inside stays in the chunk chosen for `at`."""
        old, self.held = self.held, (V(at), whole)
        try:
            yield
        finally:
            self.held = old

    def fx(self, kind, p, size=1.0, bone="root"):
        nm = self.T.fx(kind, p, size, bone)
        if bone == "root" and self.held:
            self.T.held[id(self.T.points[nm][1])] = self.held
        return nm

    def __call__(self, name, bone=None):
        bone = bone or self.on
        k = (name, bone)
        if k not in self.b:
            painter, post, kw = self.kinds[name]
            B = _B(painter, seed=self.seed * 31 + len(self.b), bone=bone, **kw)
            if post:
                B.post = self.post
            B.tag, B.shop, B.holds = name, self, []
            self.b[k] = B
        return self.b[k]

    def surf(self, mesh, fn, post=True, tag="surf", **kw):
        kw.setdefault("ao", 0.8)
        kw.setdefault("bone", self.on)
        surface(self.T, mesh, fn, self.post if post is True else (post or ()), **kw)
        p = self.T.parts[-1]
        p.tag = tag
        if self.held and kw["bone"] == "root":
            p.holds = [(np.arange(len(mesh.v)), *self.held)]
        return mesh

    def emit(self):
        for B in self.b.values():
            if B.ms:
                B.emit(self.T)
                p = self.T.parts[-1]
                p.tag = B.tag
                off, hs = 0, []
                for m, h in zip(B.ms, B.holds):
                    if h:
                        hs.append((np.arange(off, off + len(m.v)), *h))
                    off += len(m.v)
                p.holds = hs
        self.b = {}


# ---------------------------------------------------------------- meshes
def poly(G, P, N=None, U=None, out=None):
    """Add a polygon, turned so that it faces along `out` (or its normals)."""
    P = [V(p) for p in P]
    c = np.mean(P, 0)
    A = np.array(P)
    fn = np.cross(A - c, np.roll(A, -1, 0) - c).sum(0)
    ref = V(out) if out is not None else (None if N is None else np.mean(np.broadcast_to(np.asarray(N, float), A.shape), 0))
    if ref is not None and fn @ ref < 0:
        P = P[::-1]
        if N is not None and np.ndim(N) == 2:
            N = list(N)[::-1]
        if U is not None and np.ndim(U) == 2:
            U = list(U)[::-1]
    G.poly(P, N, U)


def loft(R, closed=True, smooth=True, cap0=False, cap1=False, U=None, flip=False):
    """Skin through rings R[rows, cols, 3]. Columns run counter-clockwise
    seen from beyond the last row. U[rows, cols, 2] optional uv; with
    closed the seam column may be given as an extra column in U.
    smooth="along" keeps the lengthwise edges crisp; a number between 0
    and 1 softens them that much."""
    R = np.asarray(R, float)
    n, k, _ = R.shape
    if U is None:
        u, w = np.meshgrid(np.linspace(0, 1, k + 1) if closed else np.linspace(0, 1, k), np.linspace(0, 1, n))
        U = np.dstack([u, w])
    U = np.asarray(U, float)
    G = Faces()
    segs = k if closed else k - 1
    soft = None
    if not isinstance(smooth, (bool, str)):
        soft, smooth = float(smooth), "along"
    if isinstance(smooth, str):
        dv = np.gradient(R, axis=0)
        FN = []
        for j in range(segs):
            j2 = (j + 1) % k
            e = R[:, j2] - R[:, j]
            FN.append(norm(np.cross(e, dv[:, j] + dv[:, j2])) * (-1 if flip else 1))
    elif smooth:
        # vertex normals
        if closed:
            du = np.roll(R, -1, 1) - np.roll(R, 1, 1)
        else:
            du = np.gradient(R, axis=1)
        dv = np.gradient(R, axis=0)
        N = norm(np.cross(du, dv))
        if flip:
            N = -N
    for i in range(n - 1):
        for j in range(segs):
            j2 = (j + 1) % k
            ju = j + 1 if U.shape[1] > k else j2
            idx = [(i, j, j), (i, j2, ju), (i + 1, j2, ju), (i + 1, j, j)]
            if flip:
                idx = idx[::-1]
            P = [R[a, b] for a, b, _ in idx]
            Q = [U[a, c] for a, _, c in idx]
            if isinstance(smooth, str):
                NN = [FN[j][a] for a, _, _ in idx]
                if soft:
                    NN = [norm(lerp(FN[j][a], norm(FN[j][a] + FN[(b - 1) % segs if b == j else b % segs][a]), soft)) for a, b, _ in idx]
            else:
                NN = [N[a, b] for a, b, _ in idx] if smooth else None
            # collapse degenerate quads
            if np.linalg.norm(P[0] - P[1]) < 1e-6:
                P, Q, NN = P[1:], Q[1:], (NN[1:] if NN else None)
            elif np.linalg.norm(P[2] - P[3]) < 1e-6:
                P, Q, NN = P[:3], Q[:3], (NN[:3] if NN else None)
            G.poly(P, NN, Q)
    for cap, i, s in ((cap0, 0, -1), (cap1, n - 1, 1)):
        if cap:
            c = R[i].mean(0)
            o = R[min(max(i - s, 0), n - 1)].mean(0)
            d = norm(c - o) if np.linalg.norm(c - o) > 1e-6 else UP * s
            if not isinstance(cap, bool):
                d = V(cap)
            for j in range(k):
                poly(G, [c, R[i][j], R[i][(j + 1) % k]], d, [U[i][j]] * 3)
    return G.mesh()


def ball(r=1.0, seg=12, rows=8, c=(0, 0, 0)):
    """A smooth sphere with true poles."""
    G = Faces()
    th = np.linspace(0, math.pi, rows + 1)
    ph = np.arange(seg + 1) * TAU / seg
    D = np.array([[(math.sin(t) * math.cos(p), math.sin(t) * math.sin(p), -math.cos(t)) for p in ph] for t in th])
    D[0] = (0, 0, -1); D[-1] = (0, 0, 1)
    c = V(c)
    for i in range(rows):
        for j in range(seg):
            q = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
            if i == 0:
                q = q[1:]
            elif i == rows - 1:
                q = q[:3]
            N = [D[a, b] for a, b in q]
            G.poly([c + n * r for n in N], N, [(b / seg, a / rows) for a, b in q])
    return G.mesh()


class Spine:
    """A smooth path with a carried frame, for horns, claws and coils."""

    def __init__(self, pts, radii=1.0, n=10, side=(1, 0, 0), smooth=True):
        pts = np.asarray(pts, float)
        self.P = spline(pts, n) if smooth and len(pts) > 2 else np.array([lerp(pts[0], pts[-1], u) for u in np.linspace(0, 1, n)]) if smooth else pts
        n = self.n = len(self.P)
        self.r = ramp(radii, n)
        self.T = norm(np.gradient(self.P, axis=0))
        X = V(side)
        self.X, self.Y = [], []
        for t in self.T:
            X = X - t * (X @ t)
            if np.linalg.norm(X) < 1e-6:
                X = frame(t)[:, 0]
            X = norm(X)
            self.X.append(X); self.Y.append(np.cross(t, X))
        self.X, self.Y = np.array(self.X), np.array(self.Y)
        self.L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(self.P, axis=0), axis=1))])

    def at(self, u):
        """(point, tangent, x, y, radius) at u in 0..1 along the path."""
        f = min(max(u, 0), 1) * (self.n - 1)
        i = min(int(f), self.n - 2); w = f - i
        g = lambda A: lerp(A[i], A[i + 1], w)
        t = norm(g(self.T)); x = g(self.X); x = norm(x - t * (x @ t))
        return g(self.P), t, x, np.cross(t, x), g(self.r)

    def mesh(self, sec=None, k=8, smooth=True, cap0=False, cap1=False, ph=0.0, flat=(1, 1), i0=0, i1=None, grow=0.0):
        """Skin along the path. uv = (around 0..1, along 0..1)."""
        sec = ngon(k, 1.0, ph) if sec is None else np.asarray(sec, float)
        if area2(sec) < 0:
            sec = sec[::-1]
        sec = sec * V(flat[0], flat[1])
        i1 = self.n - 1 if i1 is None else i1
        R, U = [], []
        m = len(sec)
        for i in range(i0, i1 + 1):
            r = self.r[i] + grow
            R.append(self.P[i] + np.outer(sec[:, 0] * r, self.X[i]) + np.outer(sec[:, 1] * r, self.Y[i]))
            U.append([(j / m, self.L[i] / self.L[-1]) for j in range(m + 1)])
        return loft(R, True, smooth, cap0, cap1, U)

    def collar(self, u, w, grow=0.015, k=8, ph=0.0, sec=None, flat=(1, 1), smooth=False, bev=0.3, prof=None):
        """A band w wide around the path at u."""
        du = w / 2 / self.L[-1]
        sec = ngon(k, 1.0, ph) if sec is None else np.asarray(sec, float)
        if area2(sec) < 0:
            sec = sec[::-1]
        sec = sec * V(flat[0], flat[1])
        prof = prof or ((-1, -0.3), (-1 + bev, 1.0), (1 - bev, 1.0), (1, -0.3))
        R, U = [], []
        m = len(sec)
        for f, g in prof:
            p, t, x, y, r = self.at(u + f * du)
            rr = r + grow * g
            R.append(p + np.outer(sec[:, 0] * rr, x) + np.outer(sec[:, 1] * rr, y))
            U.append([(0.5 + 0.5 * f, j / m) for j in range(m + 1)])
        return loft(R, True, smooth, U=U)


def mould(path, sec, closed=False, caps=True, z=0.0, smooth=False, scale=None):
    """A moulding swept along a 2D path in local xy. sec lists (across,
    depth) from the left side of travel over the top to the right side;
    on a counter-clockwise loop the right side is outside. Corners mitre.
    uv = (across 0..1, along in model units)."""
    P = np.asarray(path, float)
    sec = np.asarray(sec, float)
    n = len(P)
    if closed:
        prv, nxt = np.roll(P, 1, 0), np.roll(P, -1, 0)
    else:
        prv = np.vstack([2 * P[0] - P[1], P[:-1]]); nxt = np.vstack([P[1:], 2 * P[-1] - P[-2]])
    e0, e1 = norm(P - prv), norm(nxt - P)
    n0 = np.stack([e0[:, 1], -e0[:, 0]], 1); n1 = np.stack([e1[:, 1], -e1[:, 0]], 1)
    b = norm(n0 + n1)
    mit = 1 / np.maximum((b * n0).sum(1), 0.5)
    sc = np.ones(n) if scale is None else ramp(scale, n)
    R = np.array([[(*(P[i] + b[i] * a * mit[i] * sc[i]), z + d * (0.4 + 0.6 * sc[i])) for a, d in sec] for i in range(n)])
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    m = len(sec)
    G = Faces()
    # section normals in (across, depth)
    se = norm(np.diff(sec, axis=0))
    sn = np.stack([-se[:, 1], se[:, 0]], 1)
    vn = np.array([norm(sn[max(j - 1, 0)] + sn[min(j, m - 2)]) for j in range(m)])
    for i in range(n if closed else n - 1):
        i2 = (i + 1) % n
        a1 = along[i2] if i2 else along[i] + np.linalg.norm(P[0] - P[i])
        e = norm(P[i2] - P[i]); rt = V(e[1], -e[0], 0)
        for j in range(m - 1):
            Q = [R[i][j], R[i][j + 1], R[i2][j + 1], R[i2][j]]
            U = [(j / (m - 1), along[i]), ((j + 1) / (m - 1), along[i]), ((j + 1) / (m - 1), a1), (j / (m - 1), a1)]
            out = rt * sn[j, 0] + UP * sn[j, 1]
            if smooth:
                w3 = lambda ii, jj: norm(V(*b[ii], 0) * vn[jj, 0] + UP * vn[jj, 1])
                poly(G, Q, [w3(i, j), w3(i, j + 1), w3(i2, j + 1), w3(i2, j)], U, out)
            else:
                poly(G, Q, None, U, out)
    if caps and not closed:
        for i, d in ((0, -e1[0]), (n - 1, e0[-1])):
            if sc[i] > 1e-3:
                poly(G, list(R[i]), V(*d, 0), [(0.5, along[i])] * m)
    return G.mesh()


def strip(P, N, sec, closed=False, caps=True, scale=None, smooth=False):
    """A moulding swept along 3D points P with outward normals N. sec as
    in `mould`."""
    P, N, sec = np.asarray(P, float), norm(np.asarray(N, float)), np.asarray(sec, float)
    n, m = len(P), len(sec)
    if closed:
        T = norm(np.roll(P, -1, 0) - np.roll(P, 1, 0))
    else:
        T = norm(np.gradient(P, axis=0))
    Sx = norm(np.cross(T, N)); N = norm(np.cross(Sx, T))
    sc = np.ones(n) if scale is None else ramp(scale, n)
    R = np.array([[P[i] + Sx[i] * a * sc[i] + N[i] * d * (0.4 + 0.6 * sc[i]) for a, d in sec] for i in range(n)])
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    se = norm(np.diff(sec, axis=0)); sn = np.stack([-se[:, 1], se[:, 0]], 1)
    vn = np.array([norm(sn[max(j - 1, 0)] + sn[min(j, m - 2)]) for j in range(m)])
    G = Faces()
    for i in range(n if closed else n - 1):
        i2 = (i + 1) % n
        a1 = along[i2] if i2 else along[i] + np.linalg.norm(P[0] - P[i])
        for j in range(m - 1):
            Q = [R[i][j], R[i][j + 1], R[i2][j + 1], R[i2][j]]
            U = [(j / (m - 1), along[i]), ((j + 1) / (m - 1), along[i]), ((j + 1) / (m - 1), a1), (j / (m - 1), a1)]
            out = Sx[i] * sn[j, 0] + N[i] * sn[j, 1]
            w3 = lambda ii, jj: norm(Sx[ii] * vn[jj, 0] + N[ii] * vn[jj, 1])
            poly(G, Q, [w3(i, j), w3(i, j + 1), w3(i2, j + 1), w3(i2, j)] if smooth else None, U, out)
    if caps and not closed:
        for i, d in ((0, -T[0]), (n - 1, T[-1])):
            if sc[i] > 1e-3:
                poly(G, list(R[i]), d, [(0.5, along[i])] * m)
    return G.mesh()


def bead(w, d, top=0.5, sink=0.01):
    """Section for mould: a chamfered strip w wide and d deep."""
    return [(-w / 2, -sink), (-w / 2 * top, d), (w / 2 * top, d), (w / 2, -sink)]


def bead4(w, d, c=0.3, sink=0.01):
    """Section for mould with upright sides and chamfers."""
    return [(-w / 2, -sink), (-w / 2, d * (1 - c * 1.5)), (-w / 2 * (1 - c), d), (w / 2 * (1 - c), d), (w / 2, d * (1 - c * 1.5)), (w / 2, -sink)]


def ridge(w, d, sink=0.01):
    return [(-w / 2, -sink), (0, d), (w / 2, -sink)]


def ccw(p):
    p = np.asarray(p, float)
    return p if area2(p) > 0 else p[::-1]


def gothic(w, h, n=4, k=0.8, z0=0.0, spring=None):
    """Path of a pointed arch from the left foot over the apex to the right
    foot. k sets how pointed: 0.5 is round, 1.0 equilateral."""
    r = w / 2
    R = max(w * k, r)
    cx = R - r                      # centre of the left arc
    rise = math.sqrt(R * R - cx * cx)
    sp = h - rise if spring is None else spring
    a1 = math.acos(cx / R) if R > 0 else math.pi / 2
    left = [(cx - R * math.cos(a), sp + R * math.sin(a)) for a in np.linspace(0, a1, n + 1)]
    left[-1] = (0.0, sp + rise)
    right = [(-x, y) for x, y in left[-2::-1]]
    return np.array([(-r, z0)] + left + right + [(r, z0)])


def kite(w, up, dn, sh=0.0, mid=0.0):
    """Lozenge outline, counter-clockwise from the top. sh widens the
    shoulders into a hexagon-like kite."""
    if sh:
        return ccw([(0, up), (-w * sh, up * 0.45 + mid), (-w, mid), (0, -dn), (w, mid), (w * sh, up * 0.45 + mid)])
    return ccw([(0, up), (-w, mid), (0, -dn), (w, mid)])


def offset(p, d):
    """Grow a closed outline by d."""
    return inset(ccw(p), -d)


def plate(outline, d, bev=0.0, z0=0.0, taper=0.0, back=False, sides=True):
    return prism(ccw(outline), d, bev, z0=z0, taper=taper, back=back, sides=sides)


def bend(m, R):
    """Bend a mesh in local xy (z outward) around a cylinder of radius R
    whose axis runs along local y at z = -R."""
    o = m.copy(); n = m.normals().copy()
    t = o.v[:, 0] / R
    r = R + o.v[:, 2]
    s, c = np.sin(t), np.cos(t)
    o.v = np.stack([r * s, o.v[:, 1], r * c - R], 1)
    o.n = norm(np.stack([n[:, 0] * c + n[:, 2] * s, n[:, 1], -n[:, 0] * s + n[:, 2] * c], 1))
    return o


def on_wall(a, r, z, lean=0.0):
    """(M, o) for placing local xy work on a round wall. lean tilts the
    face upward by that many degrees."""
    t = math.radians(lean)
    return facing(outward(a) * math.cos(t) + UP * math.sin(t)), polar(a, r, z)


def side_frame(a):
    """Frame for side profiles at angle a: x outward, y up, z across."""
    d = outward(a)
    return np.stack([d, UP, np.cross(d, UP)], 1)


def fin(prof, w, bev=0.0, taper=0.0, skip=()):
    """A buttress from a side profile [(out, up)], w thick, centred."""
    p = np.asarray(prof, float)
    if bev > 0:
        return prism(p, w, bev, bev, back=True, z0=-w / 2, skip=skip, taper=0.0)
    return prism(p, w, 0.0, back=True, z0=-w / 2, skip=skip)


def tbox(w0, d0, w1, d1, h, bev=0.0, y1=0.0, hide=("-z",), soft=0.5):
    """A tapered block: w0 x d0 at z = 0, w1 x d1 at z = h shifted by y1."""
    def ring(w, d, z, y=0.0, i=0.0):
        x, yy = w / 2 - i, d / 2 - i
        return [V(-x, y - yy, z), V(x, y - yy, z), V(x, y + yy, z), V(-x, y + yy, z)]
    A = ring(w0, d0, 0)
    G = Faces()
    names = ("-y", "+x", "+y", "-x")
    if bev > 0:
        f = (h - bev) / h
        B = ring(lerp(w0, w1, f), lerp(d0, d1, f), h - bev, y1 * f)
        C = ring(w1, d1, h, y1, bev)
    else:
        B = C = ring(w1, d1, h, y1)
    for i in range(4):
        if names[i] in hide:
            continue
        j = (i + 1) % 4
        Q = [A[i], A[j], B[j], B[i]]
        fn = norm(np.cross(Q[1] - Q[0], Q[3] - Q[0]))
        G.poly(Q, fn)
        if bev > 0:
            mid = norm(fn + UP)
            G.poly([B[i], B[j], C[j], C[i]], [norm(lerp(mid, fn, soft))] * 2 + [norm(lerp(mid, UP, soft))] * 2)
    if "+z" not in hide:
        G.poly(C, UP)
    if "-z" not in hide:
        G.poly(A[::-1], -UP)
    return G.mesh()


def strap(prof, w, d=0.03, a=0.0, sink=0.02, top=0.7):
    """A raised band running over a side profile [(r, z), ...] (bottom to
    top, outside on the right) at angle a."""
    P = np.asarray(prof, float)
    prv = np.vstack([2 * P[0] - P[1], P[:-1]]); nxt = np.vstack([P[1:], 2 * P[-1] - P[-2]])
    e0, e1 = norm(P - prv), norm(nxt - P)
    n0 = np.stack([e0[:, 1], -e0[:, 0]], 1); n1 = np.stack([e1[:, 1], -e1[:, 0]], 1)
    b = norm(n0 + n1)
    mit = 1 / np.maximum((b * n0).sum(1), 0.6)
    o = outward(a); X = np.cross(o, UP)
    sec = [(-w / 2, -sink), (-w / 2 * top, d), (w / 2 * top, d), (w / 2, -sink)]
    R, U = [], []
    acc = 0.0
    for i in range(len(P)):
        if i:
            acc += np.linalg.norm(P[i] - P[i - 1])
        row = []
        for x, h in sec:
            q = P[i] + b[i] * h * mit[i]
            row.append(o * q[0] + UP * q[1] + X * x)
        R.append(row); U.append([(j / 3, acc) for j in range(4)])
    m = loft(R, False, False, U=U)
    t = m.v[m.f]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    mid = fn[2] if len(fn) > 2 else fn[0]
    if mid @ (o * n0[0, 0] + UP * n0[0, 1]) < 0:
        m = loft(R, False, False, U=U, flip=True)
    return m


def boss(w, up, dn, d, z0=0.0, sh=0.0, wall=0.0, c=0.0):
    """A faceted lozenge boss in local xy, rising to a point d out."""
    p = kite(w, up, dn, sh)
    G = Faces()
    apex = V(0, c, z0 + d)
    for i in range(len(p)):
        a, b = p[i], p[(i + 1) % len(p)]
        o = V(*(a + b) / 2, 0)
        poly(G, [(*a, z0 + wall), (*b, z0 + wall), apex], None, None, o + V(0, 0, w))
        if wall > 0:
            poly(G, [(*a, z0), (*b, z0), (*b, z0 + wall), (*a, z0 + wall)], None, None, o)
    return G.mesh()


def hewn(w0, w1, d, h, bev=0.03, rng=None, cut=0.0, lean=0.0, back=0.0, side=1.0, jit=0.0, soft=0.55, under=False):
    """A hand cut block for round courses, standing on z = 0: w0 wide at
    the back (-y), w1 at the front (+y). `cut` chamfers the front corners.
    `side` < 1 keeps only that share of the side walls; `back` > 0 keeps
    that depth of the back wall."""
    rng = rng or np.random.default_rng(0)
    yb, yf = -d / 2, d / 2
    J = (lambda s=1.0: rng.uniform(-jit, jit) * s) if jit else (lambda s=1.0: 0.0)
    c1, c2 = (cut * rng.uniform(0.6, 1.4), cut * rng.uniform(0.6, 1.4)) if cut else (0, 0)
    fl, fr = np.array([-w1 / 2, yf + J()]), np.array([w1 / 2, yf + J()])
    bl, br = np.array([-w0 / 2, yb]), np.array([w0 / 2, yb])
    # outline counter-clockwise seen from above: bl, br, fr, fl
    q = inset(np.array([bl, br, fr, fl]), bev)
    if not back:
        q[0, 1] = q[1, 1] = yb

    def shape(c4, k):
        bl, br, fr, fl = c4
        if not cut:
            return np.array(c4)
        dd, ww = np.linalg.norm(fr - br), np.linalg.norm(fr - fl)
        return np.array([bl, br, lerp(br, fr, 1 - c1 * k / dd), lerp(fr, fl, c1 * k / ww), lerp(fl, fr, c2 * k / ww), lerp(bl, fl, 1 - c2 * k / dd)])
    o, top = shape([bl, br, fr, fl], 1.0), shape(q, 0.6)
    n = len(o)
    hz = np.array([h + J(0.8) for _ in range(n)])
    if jit:
        # a gently tilted top
        tx, ty = J(0.8), J(0.8)
        hz = h + tx * o[:, 0] / max(w1, 1e-3) + ty * o[:, 1] / d
    sh = lambda q: q - np.array([0, lean]) * np.clip((q[:, 1:2] - yb) / d, 0, 1)
    A = np.column_stack([o, np.zeros(n)])
    B = np.column_stack([sh(o), hz - bev])
    C = np.column_stack([sh(top), hz])
    e = norm(np.roll(o, -1, 0) - o)
    en = np.stack([e[:, 1], -e[:, 0], np.zeros(n)], 1)
    G = Faces()
    for i in range(n):
        j = (i + 1) % n
        s = en[i]
        a0, a1, b0, b1 = A[i], A[j], B[i], B[j]
        if i == 0:
            if not back:
                continue
            a0, a1 = b0 - UP * back, b1 - UP * back
        elif side < 1 and (i == 1 or i == n - 1):
            # drop the hidden lower inner part of the side wall
            if i == 1:
                a0 = lerp(b0, a0, side)
            else:
                a1 = lerp(b1, a1, side)
        G.poly([a0, a1, b1, b0], s)
        if bev > 0:
            mid = norm(s + UP)
            G.poly([B[i], B[j], C[j], C[i]], [norm(lerp(mid, s, soft))] * 2 + [norm(lerp(mid, UP, soft))] * 2)
    G.poly(C, UP)
    if under:
        G.poly(A[::-1], -UP)
    return G.mesh()


def ringcourse(B, R, z, hgt, n, depth=0.14, bev=0.03, gap=0.012, a0=0.0, arc=360.0, jit=0.008, lean=0.0, tone=0.0, skip=None,
               vary=0.3, hv=0.1, fill=1.0, back=0.0, side=1.0, cut=0.0, c=O2, under=False):
    """A course of hewn blocks around the vertical axis, outer radius R."""
    rng = B.rng
    w = rng.uniform(1 - vary, 1 + vary, n)
    w = w / w.sum() * arc
    a = a0
    out = []
    for i in range(n):
        am = a + w[i] / 2; a += w[i]
        if skip and skip(am):
            continue
        half = math.radians(w[i] * fill) / 2
        rr = R + rng.uniform(-jit, jit)
        hh = hgt * (1 + rng.uniform(-hv, hv))
        ri = rr - depth
        w1 = 2 * rr * math.sin(half) - gap
        w0 = max(2 * ri * math.sin(half) - gap, 0.02)
        ro, rii = rr * math.cos(half), ri * math.cos(half)
        m = hewn(w0, w1, ro - rii, hh, bev, rng, cut, lean, back, side, jit, under=under)
        B.add(m, wall_frame(am), polar(am, (ro + rii) / 2, z, c), k=(tone + rng.uniform(-0.05, 0.05), 0))
        out.append((am, z + hh))
    return out


# ---------------------------------------------------------------- crystals
def _fuv(f, reg, x, u):
    return (x, (f * 4 + reg) * 2.0 + u)


def cutgem(r, h, k=6, top=0.3, bot=0.25, foot=0.88, ph=0.0, ch=0.13, mid=None, rng=None, irr=0.0):
    """A hero crystal like `crystal`, with its long edges cut into narrow
    bright chamfers that stay crisp at any size."""
    rng = rng or np.random.default_rng(0)
    A = math.radians(ph) + (np.arange(k) + rng.uniform(-1, 1, k) * irr * 0.25) * TAU / k
    K = 1 + rng.uniform(-1, 1, k) * irr * 0.15
    D = np.stack([np.cos(A) * K, np.sin(A) * K, np.zeros(k)], 1)
    z0 = -h / 2 if bot > 0 else 0.0
    za, zb = z0 + h * bot, z0 + h * (1 - top)

    def ring(s, z):
        P = D * r * s + V(0, 0, z)
        return [(lerp(P[j], P[j - 1], ch), lerp(P[j], P[(j + 1) % k], ch)) for j in range(k)]
    rings = [(ring(foot, za), 0.0)] + ([(ring(mid[1], lerp(za, zb, mid[0])), mid[0])] if mid else []) + [(ring(1.0, zb), 1.0)]
    apex, low = V(0, 0, z0 + h), V(0, 0, z0)
    G = Faces()
    E = lambda u: (5.0, u)          # marks a chamfer
    hi, lo = rings[-1][0], rings[0][0]
    for j in range(k):
        q = (j + 1) % k
        G.poly([hi[j][1], hi[q][0], apex], None, [_fuv(j, 1, -1, 0), _fuv(j, 1, 1, 0), _fuv(j, 1, 0, 1)])
        G.poly([hi[j][0], hi[j][1], apex], None, [E(0.8), E(0.8), E(1.0)])
        for (a, ua), (b, ub) in zip(rings, rings[1:]):
            G.poly([a[j][1], a[q][0], b[q][0], b[j][1]], None, [_fuv(j, 0, -1, ua), _fuv(j, 0, 1, ua), _fuv(j, 0, 1, ub), _fuv(j, 0, -1, ub)])
            G.poly([a[j][0], a[j][1], b[j][1], b[j][0]], None, [E(0.3 + 0.5 * ua), E(0.3 + 0.5 * ua), E(0.3 + 0.5 * ub), E(0.3 + 0.5 * ub)])
        if bot > 0:
            G.poly([lo[q][0], lo[j][1], low], None, [_fuv(j, 2, 1, 0), _fuv(j, 2, -1, 0), _fuv(j, 2, 0, 1)])
            G.poly([lo[j][1], lo[j][0], low], None, [E(0.3), E(0.3), E(0.0)])
    return G.mesh()


def crystal(r, h, k=6, top=0.3, bot=0.25, rng=None, irr=0.0, skew=0.0, foot=0.85, ph=0.0, mid=None, flat=1.0, jag=0.0):
    """A faceted crystal along +z. With bot > 0 it is pointed at both ends
    and centred on the origin; otherwise it stands open on z = 0. top and
    bot are the shares of h taken by the points. foot scales the lower
    girdle. mid = (share, scale) adds a girdle between."""
    rng = rng or np.random.default_rng(0)
    A = math.radians(ph) + (np.arange(k) + rng.uniform(-1, 1, k) * irr * 0.25) * TAU / k
    K = 1 + rng.uniform(-1, 1, k) * irr * 0.15
    D = np.stack([np.cos(A) * K, np.sin(A) * K * flat, np.zeros(k)], 1)
    z0 = -h / 2 if bot > 0 else 0.0
    za, zb = z0 + h * bot, z0 + h * (1 - top)
    rings = [(D * r * foot + V(0, 0, za), 0.0)]
    if mid:
        rings.append((D * r * mid[1] + V(0, 0, lerp(za, zb, mid[0])), mid[0]))
    hi = D * r + V(0, 0, zb)
    if jag:
        hi[:, 2] += rng.uniform(-1, 1, k) * jag * h
    rings.append((hi, 1.0))
    apex = V(rng.uniform(-1, 1) * skew * r, rng.uniform(-1, 1) * skew * r, z0 + h)
    low = V(0, 0, z0)
    G = Faces()
    for j in range(k):
        q = (j + 1) % k
        G.poly([hi[j], hi[q], apex], None, [_fuv(j, 1, -1, 0), _fuv(j, 1, 1, 0), _fuv(j, 1, 0, 1)])
        if zb - za > 1e-6:
            for (a, ua), (b, ub) in zip(rings, rings[1:]):
                G.poly([a[j], a[q], b[q], b[j]], None, [_fuv(j, 0, -1, ua), _fuv(j, 0, 1, ua), _fuv(j, 0, 1, ub), _fuv(j, 0, -1, ub)])
        if bot > 0:
            lo = rings[0][0]
            G.poly([lo[q], lo[j], low], None, [_fuv(j, 2, 1, 0), _fuv(j, 2, -1, 0), _fuv(j, 2, 0, 1)])
    return G.mesh()


def gem(outline, d, table=0.45, z0=0.0, c=None, wall=0.0, shift=(0, 0)):
    """A cut gem filling a 2D outline in local xy, its crown d out. With
    table = 0 the facets meet in a point; otherwise a ring of split facets
    rises to a smaller, slightly peaked table."""
    p = ccw(outline)
    c = p.mean(0) if c is None else np.asarray(c, float)
    c2 = c + np.asarray(shift, float)
    G = Faces()
    n = len(p)
    zb = z0 + wall
    for i in range(n):
        j = (i + 1) % n
        a, b = V(*p[i], zb), V(*p[j], zb)
        if wall > 0:
            G.poly([V(*p[i], z0), V(*p[j], z0), b, a], None, [_fuv(i, 0, -1, 0.2), _fuv(i, 0, 1, 0.2), _fuv(i, 0, 1, 0.3), _fuv(i, 0, -1, 0.3)])
    if table <= 0:
        for i in range(n):
            j = (i + 1) % n
            G.poly([V(*p[i], zb), V(*p[j], zb), V(*c2, z0 + d)], None, [_fuv(i, 1, -1, 0), _fuv(i, 1, 1, 0), _fuv(i, 1, 0, 1)])
        return G.mesh()
    # the inner ring sits over the middles of the outer edges
    mid = (p + np.roll(p, -1, 0)) / 2
    q = c2 + (mid - c) * (table * 1.25)
    zq = zb + (z0 + d - zb) * 0.72
    top = V(*c2, z0 + d)
    for i in range(n):
        j = (i + 1) % n
        a, b = V(*p[i], zb), V(*p[j], zb)
        m0, m1 = V(*q[i - 1], zq), V(*q[i], zq)
        G.poly([a, b, m1], None, [_fuv(2 * i, 1, -1, 0), _fuv(2 * i, 1, 1, 0), _fuv(2 * i, 1, 0, 1)])
        G.poly([m1, m0, a], None, [_fuv(2 * i + 1, 1, -1, 0), _fuv(2 * i + 1, 1, 1, 0), _fuv(2 * i + 1, 1, 0, 1)])
        G.poly([m1, V(*q[j], zq), top], None, [_fuv(2 * i + 40, 1, -1, 0), _fuv(2 * i + 40, 1, 1, 0), _fuv(2 * i + 40, 1, 0, 1)])
    return G.mesh()


def rosecut(outline, d, table=0.5, z0=0.0, shift=(0, 0)):
    """A bold cut gem: one broad facet from each edge up to a flat table."""
    p = ccw(outline)
    c = p.mean(0) + np.asarray(shift, float)
    q = c + (p - p.mean(0)) * table
    G = Faces()
    n = len(p)
    for i in range(n):
        j = (i + 1) % n
        G.poly([V(*p[i], z0), V(*p[j], z0), V(*q[j], z0 + d), V(*q[i], z0 + d)], None,
               [_fuv(i, 0, -1, 0), _fuv(i, 0, 1, 0), _fuv(i, 0, 1, 1), _fuv(i, 0, -1, 1)])
    top = V(*c, z0 + d * 1.12)
    for i in range(n):
        j = (i + 1) % n
        G.poly([V(*q[i], z0 + d), V(*q[j], z0 + d), top], None, [_fuv(i + 40, 1, -1, 0), _fuv(i + 40, 1, 1, 0), _fuv(i + 40, 1, 0, 1)])
    return G.mesh()


def crystal_painter(pal=ARCANE, tone=0.45, contrast=0.36, edge=1.0, inner=1.0, glowc=0.08):
    """Painter for crystals and gems in a Batch. L.h = (radius, radius,
    length). L.k[0] shifts the tone; L.k[1] = 1 for set gems, 2 for cut
    crystals whose chamfers carry the edges."""
    def paint(t, L):
        cham = L.a > 3
        code = np.floor(L.b / 2.0 + 1e-4)
        u = np.clip(L.b - code * 2.0, 0, 1)
        f = np.floor(code / 4.0); reg = code - f * 4
        x = np.clip(L.a, -1, 1)
        rad, ln = L.h[:, 0], L.h[:, 2]
        setg = (L.k[:, 1] > 0.5) & (L.k[:, 1] < 1.5)
        cut = L.k[:, 1] > 1.5
        r1 = hsh(f + reg * 13, L.r * 57 + 1)
        r2 = hsh(f + reg * 13, L.r * 23 + 7)
        # neighbours differ, so that facets read without much light
        alt = np.where((f % 2) == 0, 0.5, -0.5) * 0.7 + (r1 - 0.5) * 0.7
        alt = np.where(reg == 1, -alt * 0.8, alt)
        along = np.where(reg == 0, 0.25 + 0.5 * u, np.where(reg == 1, 0.75 + 0.25 * u, np.where(reg == 2, 0.25 - 0.25 * u, 0.3 + 0.3 * u)))
        tri = (reg == 1) | (reg == 2)
        half = rad * 0.52
        ex = np.where(tri, (1 - np.abs(x)) * half * np.maximum(1 - u, 0.0), (1 - np.abs(x)) * half)
        span = np.where(reg == 0, ln * 0.45, np.where(reg == 3, rad * 0.6, ln * 0.3))
        ey = np.where(reg == 0, np.minimum(u, 1 - u) * span, np.where(reg == 3, np.minimum(u, 1 - u) * span, u * span))
        v = tone + L.k[:, 0] + alt * contrast
        v = v + np.where(setg, 0.0, 0.34 * (along - 0.5)) + np.where(reg == 1, 0.12, np.where(reg == 2, -0.10, 0.0))
        sg = np.sign(r2 - 0.5)
        v = v + 0.10 * x * sg + 0.10 * t.n[:, 2]
        if setg.any():
            # set gems: lit from the upper left, with light thrown back from below
            lit = L.n[:, 0] * -0.55 + L.n[:, 1] * 0.85
            inner_ = f >= 40
            g = tone + 0.02 + L.k[:, 0] + np.where(inner_, -1.6 * lit + 0.14, 0.85 * lit) + (r1 - 0.5) * 0.12
            g = g + np.where(inner_, 0.10 * u, -0.14 * (1 - u) + 0.08 * u)
            v = np.where(setg, g, v)
        # light held inside the stone
        v = v + glowc * (1 - x * x) * np.where(reg == 0, np.sin(u * math.pi), 0.3)
        if inner > 0:
            P = np.column_stack([x * 0.6 + f * 3.7 + L.r * 17, along * ln / np.maximum(rad, 0.03) * 0.42 + reg * 0.7, np.full(len(x), 0.3)])
            off, d, gap, cid = voro(P * [1.0, 0.55, 1], 1.0, 5, 1.0)
            ki = inner * np.where(setg, 0.25, 1.0)
            v = v + ki * ((cid - 0.5) * 0.22 + off[:, 1] * 0.25 + 0.14 * (1 - sstep(0.0, 0.09, gap)))
            v = v + ki * (fbm(t.p, 14, 2, 3) - 0.5) * 0.25
        gl = (1 - sstep(0.08, 0.2, np.abs(x - (r2 - 0.5) * 0.9))) * sstep(0.3, 0.5, u) * (1 - sstep(0.75, 0.95, u)) * (r1 > 0.45) * (reg == 0)
        v = v + 0.25 * gl
        w = np.clip(rad * 0.08, 0.005, 0.012)
        ke = np.where(cut, 0.35, 1.0) * edge
        v = v + edge * 0.10 * (1 - sstep(w, w * 4, ex)) + ke * 0.45 * (1 - sstep(w * 0.5, w * 1.6, ex))
        v = v + edge * 0.36 * (1 - sstep(w * 0.5, w * 1.6, ey))
        v = np.where(cham, 0.74 + 0.24 * L.b + L.k[:, 0] * 0.5, v)
        return ramp3(pal, v)
    return paint


def grow(B, base, axis, r, h, tone=0.0, turn=None, **kw):
    """Stand a crystal on `base` pointing along `axis`."""
    rng = kw.pop("rng", B.rng)
    kw.setdefault("bot", 0.0)
    turn = rng.uniform(0, 360) if turn is None else turn
    M = frame(axis) @ rotm(0, 0, turn)
    m = crystal(r, h, rng=rng, **kw)
    return B.add(m, M, base, h=(r, r, h), k=(tone, 0))


def lean_axis(a, deg):
    t = math.radians(deg)
    return outward(a) * math.sin(t) + UP * math.cos(t)


def setgem(B, outline, M, o, d, table=0.4, z0=0.0, tone=0.0, bold=False, **kw):
    p = np.asarray(outline, float)
    ext = (p.max(0) - p.min(0)) / 2
    m = rosecut(p, d, table, z0, **kw) if bold else gem(p, d, table, z0, **kw)
    return B.add(m, M, o, h=(max(ext.min() * 1.3, 0.03), ext[1], ext.max() * 2.5), k=(tone, 1))


# ---------------------------------------------------------------- painters
def gilt_painter(pal=GILT, tone=0.5, f=1.0):
    """Hand painted metal. L.k[0] shifts the tone. L.k[1] = 1: a swept
    moulding, bright along its crown. L.k[1] = 2: plain. Otherwise boxy
    pieces get lit edges."""
    def paint(t, L):
        nz = fbm(t.p, 16 * f, 2, 4) - 0.5
        v = tone + L.k[:, 0] + 0.24 * t.n[:, 2] + nz * 0.45 + 0.10 * L.up + (L.r - 0.5) * 0.08
        kind = L.k[:, 1]
        x, y, hx, hy, e = face_coords(L)
        rim = (1 - sstep(0.003, 0.014, e)) * (kind < 0.5)
        v = v + 0.16 * rim
        crown = (1 - np.abs(L.a - 0.5) * 2) * ((kind > 0.5) & (kind < 1.5))
        v = v + ((kind > 0.5) & (kind < 1.5)) * (0.22 * crown - 0.12)
        v = v - 0.10 * sstep(0.68, 0.8, noise(t.p, 30, 9))
        return ramp3(pal, v)
    return paint


def trim(B, mesh, M=None, o=(0, 0, 0), tone=0.0, world=False):
    """Add a moulding to a gilt batch."""
    return B.add(mesh, M, o, k=(tone, 1), world=world)


def plain(B, mesh, M=None, o=(0, 0, 0), tone=0.0, world=False):
    return B.add(mesh, M, o, k=(tone, 2), world=world)


def hoopm(r, z, w, h, seg=16, a0=0.0, arc=360.0, c=(0, 0, 0), under=False, flat=False, bev=None, cheap=False):
    """A chamfered hoop of outer radius r."""
    bev = min(h * 0.3, w * 0.6) if bev is None else bev
    if cheap:
        prof = [(r - w, z - h / 2), (r, z - h * 0.15), (r - w, z + h / 2)] if under else [(r, z - h / 2), (r - w * 0.5, z + h / 2), (r - w, z + h / 2)]
        return revolve(prof, seg, a0, arc, c=c, hard=20, flat=flat)
    prof = ([(r - w, z - h / 2)] if under else []) + [(r - (bev if under else 0), z - h / 2)]
    if under:
        prof.append((r, z - h / 2 + bev))
    prof += [(r, z + h / 2 - bev), (r - bev, z + h / 2), (r - w, z + h / 2)]
    return revolve(prof, seg, a0, arc, c=c, hard=30, flat=flat)


def band3(r, z, w, h, seg=16, **kw):
    """The cheapest hoop: a sloped skirt and a top."""
    return revolve([(r - w, z - h / 2), (r, z), (r - w, z + h / 2)], seg, hard=kw.pop("hard", 20), **kw)


def scales(a, v, rows, n0, n1=None, pal=AZURE, seed=0, tone=0.5, R=0.5, H=0.6, scallop=0.35, var=1.0):
    """Overlapping rounded scales, chunkier than shingles."""
    n1 = n1 or max(4, n0 // 2)

    def lay(vv):
        fr = vv * rows
        row = np.floor(fr)
        n = np.maximum(3, np.round(lerp(n0, n1, np.clip(row / max(rows - 1, 1), 0, 1))))
        return row, fr - row, n, a * n + 0.5 * (row % 2)
    row, fv, n, u = lay(v)
    row2, _, n2_, u2 = lay(v + scallop / rows)
    fu2 = u2 - np.floor(u2)
    hangd = scallop * np.sqrt(np.maximum(1 - (2 * fu2 - 1) ** 2, 0))
    hang = (row2 > row) & ((1 - fv) < hangd)
    row = np.where(hang, row2, row); n = np.where(hang, n2_, n); u = np.where(hang, u2, u)
    fv = np.where(hang, fv - 1, fv)
    fu = u - np.floor(u)
    ci = np.floor(u) % n
    r = hsh(row, ci, seed + 0.1); r2 = hsh(row, ci, seed + 4.1)
    dv = fv + scallop * np.sqrt(np.maximum(1 - (2 * fu - 1) ** 2, 0))
    tw = TAU * R * (1 - v * 0.6) / n
    du = (0.5 - np.abs(fu - 0.5)) * tw
    val = tone + (r - 0.5) * 0.24 * var + 0.08 * v
    val = val + 0.14 * (1 - sstep(0.0, 0.8, dv)) - 0.06 - 0.08 * (2 * fu - 1) ** 2
    _, _, _, ua = lay(v + 1.0 / rows)
    fa = ua - np.floor(ua)
    above = (1 - fv) - scallop * np.sqrt(np.maximum(1 - (2 * fa - 1) ** 2, 0))
    val = val - 0.24 * (1 - sstep(0.0, 0.45, above))
    val = val + 0.2 * (1 - sstep(0.03, 0.16, dv))
    c = ramp3(pal, val)
    c = c * (1 + (r2[:, None] - 0.5) * np.array([0.3, 0.1, -0.04]) * var)
    c = over(c, rgb(pal[0]) * 0.6, (1 - sstep(0.003, 0.010, du)) * 0.7 * sstep(0.1, 0.4, dv))
    return over(c, rgb(pal[0]) * 0.6, (1 - sstep(0.0, 0.06, dv)) * 0.6)


def mosaic(P, pal=AZURE, f=14.0, tone=0.5, seed=0, gapw=0.08, var=0.4):
    """Broken glazed tiles or crystal rubble."""
    off, d, gap, cid = voro(P, f, seed, 0.9)
    v = tone + (cid - 0.5) * var + (off[:, 0] + off[:, 2] + off[:, 1] * 0.5) * 0.35 + (noise(P, f * 3, seed) - 0.5) * 0.15
    v = v + 0.12 * (1 - sstep(gapw, gapw * 2.5, gap))
    c = ramp3(pal, v)
    return over(c, rgb(pal[0]) * 0.55, 1 - sstep(gapw * 0.4, gapw, gap))


# ---------------------------------------------------------------- ice and snow
RIME = ("#0c1e52", "#14307a", "#1c4a9e", "#2868bc", "#3e8ad2", "#68b0e4", "#a8d8f4")
FROSTSNOW = ("#5a78b4", "#7c9cd0", "#a0c0e6", "#c2daf2", "#dcecfa", "#f4faff")


def icecol(r, h, rng, k=6, top="cap", taper=0.85, lean=(0.0, 0.0), back=False, kink=0.0, tip=0.3, sy=1.0):
    """A column of glacier ice standing on z = 0, its face toward +y.
    top: "cap" for a broken, snowy top, "tip" for a point. Faces toward -y
    are left out unless back. uv as for crystals; the cap is region 3."""
    A = math.pi / 2 + math.pi / k * rng.uniform(0.3, 1.7) + np.arange(k) * TAU / k + rng.uniform(-0.15, 0.15, k)
    K_ = rng.uniform(0.85, 1.12, k)
    D = np.stack([np.cos(A) * K_, np.sin(A) * K_ * sy, np.zeros(k)], 1)
    L_ = V(lean[0], lean[1], 0)
    body = h * (1 - tip) if top == "tip" else h - r * 0.4
    lo = D * r
    hi = D * r * taper + L_ + UP * body
    hi[:, 2] += rng.uniform(-0.05, 0.05, k) * min(h, 0.6)
    rings = [(lo, 0.0)]
    if kink:
        u = rng.uniform(0.35, 0.6)
        mid = D * r * (lerp(1, taper, u) + kink * rng.uniform(0.3, 1.3, k))[:, None] + L_ * u + UP * body * u
        mid[:, 2] += rng.uniform(-0.08, 0.08, k) * body
        rings.append((mid, u))
    rings.append((hi, 1.0))
    G = Faces()
    keep = [back or (D[j, 1] + D[(j + 1) % k, 1]) / 2 > -0.3 * sy for j in range(k)]
    if top == "tip":
        apex = L_ * 1.2 + V(rng.uniform(-0.3, 0.3) * r, rng.uniform(-0.3, 0.3) * r, h)
    else:
        c = L_ + UP * h
        cap = D * r * taper * 0.7 + L_ + UP * (h - r * 0.08)
    for j in range(k):
        q = (j + 1) % k
        if keep[j]:
            for (a, ua), (b, ub) in zip(rings, rings[1:]):
                G.poly([a[j], a[q], b[q], b[j]], None, [_fuv(j, 0, -1, ua), _fuv(j, 0, 1, ua), _fuv(j, 0, 1, ub), _fuv(j, 0, -1, ub)])
        if top == "tip":
            G.poly([hi[j], hi[q], apex], None, [_fuv(j, 1, -1, 0), _fuv(j, 1, 1, 0), _fuv(j, 1, 0, 1)])
        else:
            G.poly([hi[j], hi[q], cap[q], cap[j]], None, [_fuv(j, 3, -1, 0), _fuv(j, 3, 1, 0), _fuv(j, 3, 1, 0.5), _fuv(j, 3, -1, 0.5)])
            G.poly([cap[j], cap[q], c], None, [_fuv(j, 3, -1, 0.5), _fuv(j, 3, 1, 0.5), _fuv(j, 3, 0, 1)])
    return G.mesh()


def stand(B, base, a, r, h, tone=0.0, snow=1.0, **kw):
    """Stand an ice column at `base`, facing out along angle a."""
    m = icecol(r, h, B.rng, **kw)
    return B.add(m, wall_frame(a), base, h=(r, r, h), k=(tone + B.rng.uniform(-0.06, 0.06), snow))


def glacier_painter(pal=RIME, tone=0.45):
    """Painter for ice columns: deep blue at the foot, paler upward, with
    bright arrises and snow lying on the caps and running down from them."""
    def paint(t, L):
        code = np.floor(L.b / 2.0 + 1e-4)
        u = np.clip(L.b - code * 2.0, 0, 1)
        f = np.floor(code / 4.0); reg = code - f * 4
        x = np.clip(L.a, -1, 1)
        rad, ln = L.h[:, 0], L.h[:, 2]
        r1 = hsh(f + reg * 13, L.r * 57 + 1)
        r2 = hsh(f + reg * 13, L.r * 23 + 7)
        alt = np.where((f % 2) == 0, 0.5, -0.5) * 0.5 + (r1 - 0.5) * 0.8
        P = np.column_stack([x * rad + f * 3.7 + L.r * 17, u * ln, np.full(len(x), 0.3)])
        off, d, gap, cid = voro(P * [1, 0.4, 1], 11, 5, 1.0)
        streak_ = noise(P * [1, 0.15, 1], 30, 3) - 0.5
        body = reg == 0
        v = tone + L.k[:, 0] + alt * 0.26 + np.where(body, 0.40 * (u - 0.5), 0.16 + 0.15 * u)
        v = v + (cid - 0.5) * 0.2 + off[:, 1] * 0.25 + streak_ * 0.25 + 0.08 * x * np.sign(r2 - 0.5)
        v = v + 0.16 * (1 - sstep(0.0, 0.08, gap)) * (cid > 0.5) - 0.14 * (1 - sstep(0.0, 0.1, gap)) * (cid <= 0.5)
        half = rad * 0.5
        ex = np.where(reg == 1, (1 - np.abs(x)) * half * (1 - u), (1 - np.abs(x)) * half)
        v = v + 0.10 * (1 - sstep(0.006, 0.03, ex)) + 0.3 * (1 - sstep(0.004, 0.012, ex))
        c = ramp3(pal, v)
        # snow on the caps, dripping down the faces
        down = (1 - u) * ln
        drip = (0.03 + 0.13 * sstep(0.35, 0.8, noise(P * [1, 0, 1] + 3.0, 18, 8))) * L.k[:, 1]
        sn = np.where(reg == 3, 1.0, np.where(body, 1 - sstep(drip * 0.8, drip + 0.012, down), 0.0)) * (L.k[:, 1] > 0)
        c = c * (1 - 0.3 * (1 - sstep(drip, drip + 0.07, down)) * body * (L.k[:, 1] > 0))[:, None]
        sc = ramp3(FROSTSNOW, np.where(reg == 3, 0.55 + 0.4 * u, 0.5) + (noise(t.p, 20, 2) - 0.5) * 0.3)
        return over(c, sc, sn)
    return paint


def rime(t, tone=0.5, seed=0, frost=0.5, pal=RIME, f=1.0):
    """Glacial ice: tall blue facets streaked downward, rimed with frost."""
    P = t.p * f
    w = fbm(P, 4, 2, seed) - 0.5
    off, d, gap, cid = voro((P + w[:, None] * 0.05) * [1, 1, 0.35], 8, seed + 1, 1.0)
    streak = noise(P * [1, 1, 0.12], 18, seed + 3) - 0.5
    v = tone + (cid - 0.5) * 0.24 + off[:, 2] * 0.3 + off[:, 0] * 0.2 + streak * 0.3 + w * 0.35 + 0.12 * t.n[:, 2]
    v = v + 0.2 * (1 - sstep(0.0, 0.08, gap)) * (cid > 0.45) - 0.16 * (1 - sstep(0.0, 0.1, gap)) * (cid <= 0.45)
    c = ramp3(pal, v)
    if frost > 0:
        k = sstep(0.60, 0.72, fbm(P * [1, 1, 0.45], 6, 2, seed + 8) + 0.25 * t.n[:, 2] + (frost - 0.5) * 0.4)
        c = over(c, ramp3(FROSTSNOW, 0.6 + streak), k * 0.8)
    return c


def drift(rx, ry, h, rng, seg=8):
    """A soft heap of snow lying on z = 0."""
    A = np.arange(seg) * TAU / seg
    K_ = rng.uniform(0.85, 1.15, seg)
    R = [[V(math.cos(a) * rx * k * s, math.sin(a) * ry * k * s, h * z) for a, k in zip(A, K_)] for s, z in ((1.0, -0.3), (0.92, 0.45), (0.55, 0.9), (0.0, 1.0))]
    return loft(R, True, True)


def snowpaint(t, tone=0.66, seed=0):
    n = fbm(t.p, 8, 2, seed) - 0.5
    return ramp3(FROSTSNOW, tone + 0.3 * (t.n[:, 2] - 0.5) + n * 0.45)


def icicle(r, L, k=4, ph=0.0):
    """A hanging spike from the origin down to -L."""
    S_ = ngon(k, r, ph)
    G = Faces()
    tip = V(0, 0, -L)
    for i in range(k):
        a, b = S_[i], S_[(i + 1) % k]
        G.poly([(*b, 0), (*a, 0), tip], None, [_fuv(i, 2, 1, 0), _fuv(i, 2, -1, 0), _fuv(i, 2, 0, 1)])
    return G.mesh()


# ---------------------------------------------------------------- storm
BASALT = dict(base="#4c4c5a", warm="#56525c", cool="#444858", dark="#1c1c26", light="#8c8a9c", mortar="#22222c")


def blade(a, b, w, d, at=0.3, w0=0.0):
    """A four edged blade from a to b in local xy, widest at share `at`.
    w0 > 0 leaves the root blunt."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    e = norm(b - a); n = np.array([-e[1], e[0]])
    m = lerp(a, b, at)
    ring = [V(*(m + n * w), 0), V(*m, d), V(*(m - n * w), 0), V(*m, -d)]
    G = Faces()
    c = V(*m, 0)
    tip = V(*b, 0)
    root = [V(*(a + n * w0), 0), V(*a, d * 0.6), V(*(a - n * w0), 0), V(*a, -d * 0.6)]
    for i in range(4):
        j = (i + 1) % 4
        poly(G, [ring[i], ring[j], tip], None, None, (ring[i] + ring[j]) / 2 - c + V(*e, 0) * 0.01)
        if w0 > 0:
            poly(G, [root[i], root[j], ring[j], ring[i]], None, None, (ring[i] + ring[j]) / 2 - c)
        else:
            poly(G, [ring[i], ring[j], V(*a, 0)], None, None, (ring[i] + ring[j]) / 2 - c - V(*e, 0) * 0.01)
    return G.mesh()


def wedge3(G, outline, ridge_, d, taper=None):
    """A faceted solid over a convex 2D outline in local xy, swelling to a
    ridge through the points `ridge_` at depth d on both sides."""
    P = [V(x, y, 0) for x, y in ccw(outline)]
    R = np.asarray(ridge_, float)
    c = np.mean(P, 0)
    for s in (1, -1):
        Q = [V(x, y, s * d * (taper[i] if taper else 1)) for i, (x, y) in enumerate(R)]
        near = [int(np.argmin([np.linalg.norm(p[:2] - r) for r in R])) for p in P]
        n = len(P)
        for i in range(n):
            j = (i + 1) % n
            a, b = near[i], near[j]
            out = (P[i] + P[j]) / 2 - c + V(0, 0, s * d * 2)
            if a == b:
                poly(G, [P[i], P[j], Q[a]], None, None, out)
            else:
                poly(G, [P[i], P[j], Q[b], Q[a]], None, None, out)


def bolt(h, w=1.0, d=None, twist=30.0):
    """A chunky faceted lightning bolt in local xy, standing on the origin:
    two overlapping blades, the upper one turned a little so that the bolt
    keeps its body from every side."""
    d = d or h * 0.12
    sx = 1 if w > 0 else -1
    k = abs(w)
    F = lambda pts: [(x * h * k * sx, y * h) for x, y in pts]
    G = Faces()
    wedge3(G, F([(-0.08, -0.04), (0.09, -0.04), (0.27, 0.60), (-0.03, 0.56)]), F([(0.01, 0.06), (0.11, 0.47)]), d, (0.8, 1.0))
    lo = G.mesh()
    G = Faces()
    wedge3(G, F([(-0.23, 0.40), (0.11, 0.45), (0.15, 1.0)]), F([(-0.04, 0.50), (0.07, 0.74)]), d, (1.0, 0.6))
    R = axis_angle(V(0, 1, 0), twist * sx)
    ax = V(0.04 * h * sx, 0, 0)
    return join([lo, G.mesh().xf(R, ax - R @ ax)])


def zigzag(a, b, n=5, amp=0.05, r=0.012, rng=None, k=3, taper=True):
    """A jagged arc of lightning from a to b."""
    rng = rng or np.random.default_rng(0)
    a, b = V(a), V(b)
    F = frame(b - a)
    P = [a]
    for i in range(1, n):
        u = i / n
        s = 1 if i % 2 else -1
        P.append(lerp(a, b, u) + F[:, 0] * s * amp * rng.uniform(0.5, 1.2) + F[:, 1] * amp * rng.uniform(-0.6, 0.6))
    P.append(b)
    sp = Spine(P, [r * 0.5, r, r, r * 0.3] if taper else r, smooth=False, side=F[:, 0])
    return sp.mesh(k=k, smooth=False)


def stack_coil(a, b, r0, r1, n=5, seg=8, depth=0.35):
    """A cheaper winding: a stack of rounded rings."""
    a, b = V(a), V(b)
    L = np.linalg.norm(b - a)
    prof = []
    for i in range(n):
        u0, u1 = i / n, (i + 1) / n
        r = lerp(r0, r1, (u0 + u1) / 2)
        if i == 0:
            prof.append((r * (1 - depth), 0.0))
        prof += [(r, L * (u0 + 0.3 / n)), (r, L * (u0 + 0.7 / n)), (r * (1 - depth), L * u1)]
    m = revolve(prof, seg, hard=70)
    return m.xf(frame(b - a), a)


# ---------------------------------------------------------------- runes
RUNES = [
    [((0, -1), (0, 1)), ((0, 0.2), (0.6, 0.8)), ((0, -0.3), (-0.6, 0.3))],
    [((-0.5, -1), (-0.5, 1)), ((-0.5, 1), (0.5, 0.3)), ((0.5, 0.3), (-0.5, -0.3)), ((-0.2, -0.1), (0.5, -1))],
    [((0, 1), (0.6, 0.2)), ((0.6, 0.2), (-0.5, -1)), ((0, 1), (-0.6, 0.2)), ((-0.6, 0.2), (0.5, -1))],
    [((-0.5, -1), (-0.5, 1)), ((0.5, -1), (0.5, 1)), ((-0.5, 0.4), (0.5, -0.3))],
    [((0.4, 1), (-0.4, 0.3)), ((-0.4, 0.3), (0.4, -0.3)), ((0.4, -0.3), (-0.4, -1))],
    [((0, -1), (0, 1)), ((0, 0.1), (0.6, 0.9)), ((0, 0.1), (-0.6, 0.9))],
    [((-0.5, 1), (0.5, -1)), ((0.5, 1), (-0.5, -1)), ((-0.5, 1), (-0.5, -1)), ((0.5, 1), (0.5, -1))],
    [((0, -1), (0, 1)), ((0, 1), (0.55, 0.4)), ((0, 1), (-0.55, 0.4))],
]


def rune_mesh(i, s, w=0.2, d=0.012):
    """Rune i as raised strokes in local xy, s half its height."""
    G = Faces()
    for (a, b) in RUNES[i % len(RUNES)]:
        a, b = np.array(a) * s, np.array(b) * s
        e = norm(b - a); n = np.array([-e[1], e[0]]) * w * s
        a2, b2 = a - e * w * s * 0.6, b + e * w * s * 0.6
        A, B_, C, D = V(*(a2 - n), 0), V(*(b2 - n), 0), V(*(b2 + n), 0), V(*(a2 + n), 0)
        m0, m1 = V(*a2, d), V(*b2, d)
        poly(G, [A, B_, m1, m0], None, [(0, 0), (0, 1), (1, 1), (1, 0)], V(*(-n), w * s))
        poly(G, [m0, m1, C, D], None, [(1, 0), (1, 1), (0, 1), (0, 0)], V(*n, w * s))
    return G.mesh()


def glowpaint(pal, tone=0.6, f=20.0, amt=0.3):
    def paint(t, L=None):
        v = tone + (fbm(t.p, f, 2, 7) - 0.5) * amt * 2
        if L is not None:
            v = v + L.k[:, 0]
        return ramp3(pal, v)
    return paint


def portal_paint(pal, w, h, tone=0.5, seed=0, mark=True):
    """Swirling light in a doorway, in local coords (x across, y up)."""
    def f(x, y):
        cx, cy = x / (w / 2), (y - h * 0.45) / (h * 0.55)
        rr = np.hypot(cx, cy)
        a = np.arctan2(cy, cx)
        sw = np.sin(a * 3 + rr * 7 + seed) * 0.5 + 0.5
        P = np.column_stack([x * 1.0, y * 0.8, np.full(len(x), seed * 1.3)])
        off, d, gap, cid = voro(P, 9.0 / max(w / 0.25, 0.6), seed + 2, 1.0)
        v = tone + 0.28 * (1 - sstep(0.1, 1.2, rr)) - 0.25 * sstep(0.6, 1.3, rr)
        v = v + (cid - 0.5) * 0.22 + 0.25 * (1 - sstep(0.02, 0.12, gap)) + (sw - 0.5) * 0.12
        if mark:
            s = w * 0.36
            g = np.abs(sd_poly(x / s, (y - h * 0.47) / s, [(0, 1.1), (0.5, 0.1), (0, -0.9), (-0.5, 0.1)]))
            g2 = np.minimum(sd_seg(x / s, (y - h * 0.47) / s, 0, -0.9, 0, 1.1, 0), sd_seg(x / s, (y - h * 0.47) / s, -0.5, 0.1, 0.5, 0.1, 0))
            v = v + 0.3 * (1 - sstep(0.03, 0.09, np.minimum(g, g2)))
        return ramp3(pal, v)
    return f


# ---------------------------------------------------------------- openings
def reveal(outline, z0, z1, closed=False):
    """Inward facing walls of an opening drawn counter-clockwise in local
    xy, from depth z0 to z1."""
    p = np.asarray(outline, float)
    n = len(p)
    G = Faces()
    acc = 0.0
    for i in range(n if closed else n - 1):
        a, b = p[i], p[(i + 1) % n]
        l = np.linalg.norm(b - a)
        e = (b - a) / max(l, 1e-9)
        N = V(-e[1], e[0], 0)
        poly(G, [(*a, z0), (*b, z0), (*b, z1), (*a, z1)], N, [(acc, z0), (acc + l, z0), (acc + l, z1), (acc, z1)])
        acc += l
    return G.mesh()


def surround(inner, outer, z0, z1, closed=False, bev=0.0):
    """A solid frame between two outlines with equal point counts, running
    the same way. Front at z1, outer wall back to z0."""
    A, B = np.asarray(inner, float), np.asarray(outer, float)
    n = len(A)
    G = Faces()
    zf = z1 - bev
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        e = norm(B[j] - B[i])
        out = V(e[1], -e[0], 0) if area2(B) > 0 else V(-e[1], e[0], 0)
        if bev > 0:
            ka, kb = lerp(A[i], B[i], 0.2), lerp(A[j], B[j], 0.2)
            la, lb = lerp(A[i], B[i], 0.8), lerp(A[j], B[j], 0.8)
            poly(G, [(*ka, z1), (*kb, z1), (*lb, z1), (*la, z1)], UP, [ka, kb, lb, la])
            poly(G, [(*la, z1), (*lb, z1), (*B[j], zf), (*B[i], zf)], norm(out + UP), [la, lb, B[j], B[i]])
            poly(G, [(*A[i], zf), (*A[j], zf), (*kb, z1), (*ka, z1)], norm(UP - out), [A[i], A[j], kb, ka])
        else:
            poly(G, [(*A[i], z1), (*A[j], z1), (*B[j], z1), (*B[i], z1)], UP, [A[i], A[j], B[j], B[i]])
        poly(G, [(*B[i], z0), (*B[j], z0), (*B[j], zf), (*B[i], zf)], out, [B[i], B[j], B[j], B[i]])
    return G.mesh()


def grow_path(path, d):
    """Offset an open 2D path to the left of travel by d (outward for a
    path drawn clockwise, as `gothic` draws it)."""
    P = np.asarray(path, float)
    prv = np.vstack([2 * P[0] - P[1], P[:-1]]); nxt = np.vstack([P[1:], 2 * P[-1] - P[-2]])
    e0, e1 = norm(P - prv), norm(nxt - P)
    n0 = np.stack([-e0[:, 1], e0[:, 0]], 1); n1 = np.stack([-e1[:, 1], e1[:, 0]], 1)
    b = norm(n0 + n1)
    return P + b * (d / np.maximum((b * n0).sum(1), 0.5))[:, None]


def archstones(B, path, M, o, thick=0.08, d=0.05, z0=0.0, bev=0.014, gap=0.008, tone=0.04, key=True, jit=0.15, deep=0.0):
    """Wedge stones laid along a clockwise arch path (as from `gothic`),
    one per segment. Skips the middle pair when key is 'skip'."""
    P = np.asarray(path, float)
    Q = grow_path(P, thick)
    n = len(P) - 1
    rng = B.rng
    for i in range(n):
        if key == "skip" and i in (n // 2 - 1, n // 2):
            continue
        a, b, c, e = P[i], P[i + 1], Q[i + 1], Q[i]
        k = 1 + rng.uniform(-jit, jit)
        c, e = b + (c - b) * k, a + (e - a) * k
        q = np.array([a, b, c, e])
        ctr = q.mean(0)
        ax = norm(b - a)
        q = q + (ctr - q) / np.maximum(np.linalg.norm(ctr - q, axis=1, keepdims=True), 1e-6) * gap * 0.7
        Rl = np.array([[ax[0], -ax[1], 0], [ax[1], ax[0], 0], [0, 0, 1.0]])
        loc = (q - ctr) @ Rl[:2, :2]
        dd = d * (1 + rng.uniform(-jit, jit))
        m = prism(loc, dd + deep, bev, z0=z0 - deep, soft=0.5)
        B.add(m, M @ Rl, V(o) + M @ V(ctr[0], ctr[1], 0), k=(tone + rng.uniform(-0.04, 0.04), 0))


def recess(m, M, o, w, h, depth=0.02, soft=0.08):
    """Push a wall back behind the plane of an opening at (M, o)."""
    o = V(o)
    q = (m.v - o) @ M
    k = (1 - sstep(w / 2, w / 2 + soft, np.abs(q[:, 0]))) * (1 - sstep(h, h + soft, q[:, 1])) * sstep(-soft - 0.05, -0.05, q[:, 1])
    push = np.maximum(q[:, 2] + depth, 0) * k * (q[:, 2] > -0.3)
    out = m.copy(); out.normals()
    out.v = m.v - np.outer(push, M[:, 2])
    return out


def local_paint(M, o, fn):
    """Wrap fn(x, y, z, t) in the frame (M, o) for `surface`."""
    M, o = np.asarray(M), V(o)
    return lambda t: fn(*((t.p - o) @ M).T, t)


# ---------------------------------------------------------------- timing of spells
def slerp_m(A, B, u):
    """Blend two rotations."""
    if u <= 0:
        return A
    if u >= 1:
        return B
    R = B @ A.T
    c = max(-1.0, min(1.0, (np.trace(R) - 1) / 2))
    ang = math.acos(c)
    if ang < 1e-5:
        return A
    ax = V(R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1])
    if np.linalg.norm(ax) < 1e-4:
        w, v = np.linalg.eigh(R)
        ax = v[:, -1]
    return axis_angle(ax, math.degrees(ang) * u) @ A


def put(p, b, pos, M=None):
    """Place bone b, whose parent is unmoved, at `pos` in model space with
    rotation M."""
    i = p.i(b)
    p.T[i] = V(pos) - p.m.bones[i].head
    if M is not None:
        p.R[i] = M


def arc(a, b, u, lift):
    """Point u of the way from a to b, bowed by `lift`."""
    return lerp(V(a), V(b), u) + V(lift) * (4 * u * (1 - u))


def spring(t, a, b, n=2.0, damp=4.0):
    """A decaying wobble from a, exactly 0 again at b."""
    if t <= a or t >= b:
        return 0.0
    u = (t - a) / (b - a)
    return math.sin(u * n * TAU) * math.exp(-damp * u) * (1 - u)


def shake(t, f=23.0, ph=0.0):
    return math.sin(t * f * TAU + ph) * 0.7 + math.sin(t * f * 1.61 * TAU + ph * 2.3) * 0.3


class Spell:
    """The timing of one shot. Windup runs 0..h, release follows.
    All envelopes are 0 at both ends of the clip."""

    def __init__(self, T, dur=1.25, lead=0.5, end=0.94, **cues):
        n = round(dur * 24)
        self.T, self.dur = T, n / 24
        self.h = round(lead * 24) / n
        self.end = end
        self.fns = []
        self.cues = dict(charge=0.02)
        self.cues.update(cues)
        self.f = 1 / n          # one frame

    def on(self, fn):
        self.fns.append(fn)
        return fn

    def w(self, u):
        """Time at share u of the windup."""
        return u * self.h

    def r(self, u):
        """Time at share u of the follow through."""
        return self.h + u * (self.end - self.h)

    def wind(self, t, a=0.0, b=0.92, p=1.0, out=0.1):
        """Gathers through the windup and lets go at the release."""
        u = lin(t, self.w(a), self.w(b))
        u = ease(u) if p == 1.0 else u ** p
        return u * (1 - snap(t, self.h, self.r(out), 2))

    def loose(self, t, rise=0.12, hold=0.25, fall_=1.0, p=3):
        """Snaps out at the release, holds, and eases home."""
        return snap(t, self.h, self.r(rise), p) * (1 - seg(t, self.r(hold), self.r(fall_)))

    def kick(self, t, rise=0.1, hold=0.2, home=0.8, k=1.7):
        """Like loose, but overshoots on the way home."""
        return snap(t, self.h, self.r(rise), 3) * (1 - back(lin(t, self.r(hold), self.r(home)), k))

    def flash(self, t, d=0.35, at=0.0):
        return snap(t, self.r(at), self.r(at + 0.07), 2) * (1 - seg(t, self.r(at + 0.07), self.r(at + d)))

    def wob(self, t, n=2.5, at=0.05, d=0.9):
        return spring(t, self.r(at), self.r(min(at + d, 1.0)), n)

    def tremble(self, t, a=0.3):
        return seg(t, self.w(a), self.w(0.9)) * (1 - lin(t, self.h, self.h + 2 * self.f))

    def whirl(self, t, turns=1, share=0.45, p=1.8, a=0.0, b=1.0):
        """Degrees of extra turning: winds up, then coasts to whole turns."""
        t0, t1 = self.w(a), self.r(b)
        if t <= t0:
            return 0.0
        if t >= t1:
            return 360.0 * turns
        if t <= self.h:
            u = (t - t0) / (self.h - t0)
            return 360.0 * turns * share * u ** p
        u = (t - self.h) / (t1 - self.h)
        k = share * p / (self.h - t0) * (t1 - self.h) / (1 - share)
        return 360.0 * turns * (share + (1 - share) * (1 - (1 - u) ** min(max(k, 1.0), 3.0)))

    def done(self):
        fns = list(self.fns)

        def shoot(p, t):
            for f in fns:
                f(p, t)
        self.T.fire(self.dur, round(self.h, 4), shoot, cues={k: round(v, 3) for k, v in self.cues.items()})
        return self


def idle(T, fn):
    T.add_move(fn)
    return fn


def conjure(T, bone, delay=0.0, drop=0.3, spin=0.0, burst=0.0, out=None):
    """Character for the stock clips: `bone` pops in last when the tower is
    built, flares when upgraded and winks out first when sold."""
    a = 0.55 + delay

    def kindle(p, t):
        i = p.i(bone); s0 = p.S[i]
        u = lin(t, a, min(a + 0.4, 1.0))
        p.S[i] = max(TINY, s0 * back(u, 2.2))
        p.move(bone, z=drop * (1 - snap(t, a, min(a + 0.4, 1.0))))
        if spin:
            p.rot(bone, yaw=spin * (1 - snap(t, a, min(a + 0.4, 1.0))))

    def flare(p, t):
        i = p.i(bone); s0 = p.S[i]
        b = 0.3 + delay
        p.S[i] = max(TINY, s0 * (0.4 + 0.6 * back(lin(t, b, min(b + 0.55, 1.0)), 2.6)))
        p.move(bone, z=drop * 0.6 * bump(t, b, b + 0.22, 1.0))

    def gutter(p, t):
        i = p.i(bone); s0 = p.S[i]
        p.S[i] = max(TINY, s0 * (1 + 0.25 * bump(t, 0.0, 0.1, 0.22) - seg(t, 0.18, 0.48)))
        p.move(bone, z=0.15 * snap(t, 0, 0.3))
        if burst and out is not None:
            p.move(bone, *(V(out) * burst * snap(t, 0.05, 0.5)))
    T.also("build", kindle); T.also("upgrade", flare); T.also("sell", gutter)


# The game crossfades from idle into the shot by mixing each bone's matrix,
# so a bone that has turned half a circle in idle collapses on the way in.
# Idle turns of bones the shot moves therefore stay within a swing. Once
# the game carries idle motion along under the shot, set FREE and the
# crystals, rings and shards circle freely again.
FREE = False


def revolve_(ax, t, turns=1, swing=40.0, nod=8.0):
    """Idle turning of a ring about its axis. Bounded, the ring's tilt
    travels round instead, which reads as steady circling."""
    if FREE:
        return axis_angle(ax, 360 * turns * t)
    a = TAU * turns * t
    F = frame(ax)
    # a wobble whose direction runs round the ring, at rest at t = 0
    w = (F[:, 0] * math.sin(a) + F[:, 1] * (1 - math.cos(a))) * nod
    ang = np.linalg.norm(w)
    M = axis_angle(ax, swing * wave(t))
    return (axis_angle(w, ang) @ M) if ang > 1e-6 else M


class Heart:
    """The floating crystal or orb. `core` carries the shot, `spin` below
    it the idle turn about the leaning axis."""

    def __init__(self, T, c, lean=16.0, bob=0.04, turns=1, glow=1.3, parent="aim", sway=3.0, swing=55.0):
        self.T, self.c, self.lean = T, V(c), lean
        self.M = rotm(lean, 0, 0)
        self.axis = self.M @ UP
        if parent == "aim" and "aim" not in T.index:
            T.aim(self.c)
        T.bone("core", parent, self.c)
        T.bone("spin", "core", self.c)
        T.fx("muzzle", self.c, bone="core")
        T.fx("glow", self.c, glow, bone="core")
        self.bob = bob

        def live(p, t):
            p.move("spin", z=bob * wave(t))
            if FREE:
                p.turn("spin", self.axis, 360 * turns * t)
            else:
                p.turn("spin", self.axis, swing * wave(t))
            if sway:
                p.rot("spin", sway * wave(t, 0.25), sway * 0.7 * wave(t, 0.6))
        T.add_move(live)
        conjure(T, "core")

    def pose(self, p, x=0.0, y=0.0, z=0.0, pitch=0.0, roll=0.0, turn=0.0, s=1.0):
        p.turn("core", self.axis, turn)
        p.rot("core", pitch, roll)
        p.move("core", x, y, z)
        p.scale("core", max(TINY, s))


def lead_glow(T, bone="core"):
    """Make the glow on `bone` the first glow point."""
    names = [n for n in T.points if n.startswith("glow")]
    items = [(T.points.pop(n), T.sizes.pop(n, None)) for n in names]
    items.sort(key=lambda it: it[0][0] != bone)
    T.count["glow"] = 0
    for (b, p), s in items:
        n = T.fx("glow", p, 1.0 if s is None else s, b)
        T.points[n] = (b, p)


class Mote:
    """A free floating piece on a bone of its own, child of an unmoved
    bone. Its idle path is fn(t) -> (pos, M, scale); the shot starts from
    the idle pose at t = 0."""

    def __init__(self, T, name, c, path, parent="aim"):
        self.T, self.n, self.c, self.path = T, name, V(c), path
        T.bone(name, parent, self.c)
        self.p0, self.M0, self.s0 = path(0.0)
        T.add_move(lambda p, t: self.set(p, *path(t)))

    def set(self, p, pos, M=None, s=1.0):
        put(p, self.n, pos, self.M0 if M is None else M)
        p.scale(self.n, max(TINY, s))


def orbit(c, r, a0, turns=1, z=0.0, bob=0.03, nb=2, ph=0.0, tilt=0.0, spin=0, roll=0.0, swing=28.0):
    """An idle path around c, at rest in angle and place at t = 0."""
    c = V(c)
    Tl = rotm(tilt, roll, 0)

    def path(t):
        if FREE:
            go, tw = 360 * turns * t, 360 * (turns + spin) * t
        else:
            k = 1 if turns > 0 else -1
            go = swing * k * (wave(t) + 0.35 * math.sin(TAU * ph) * wave(t, 0, 2))
            tw = 50 * k * wave(t, 0, 1 + (spin > 0))
            rr = r * (1 + 0.06 * wave(t, 0, 2) * math.cos(TAU * ph))
            pos = c + Tl @ (outward(a0 - go) * rr + UP * (z + bob * wave(t, ph, nb)))
            return pos, Tl @ rotm(0, 0, tw) @ Tl.T, 1.0
        pos = c + Tl @ (outward(a0 - go) * r + UP * (z + bob * wave(t, ph, nb)))
        return pos, Tl @ rotm(0, 0, tw) @ Tl.T, 1.0
    return path


class Burst:
    """Geometry seen only during the shot. It is modelled at scale k about
    `c` (so that it hides inside something solid while the light is baked)
    and blown up when shown."""

    def __init__(self, K, name, c, parent="aim", k=0.5, kind="chip"):
        self.T, self.n, self.c, self.k = K.T, name, V(c), k
        K.T.bone(name, parent, self.c)
        self.B = K(kind, name)
        K.T.add_move(lambda p, t: p.scale(name, TINY))

    def show(self, p, s, pos=None, M=None):
        i = p.i(self.n)
        if M is not None:
            p.R[i] = M
        if pos is not None:
            p.T[i] = V(pos) - self.c
        p.S[i] = s / self.k if s > 0.02 else TINY


# ---------------------------------------------------------------- rings
def halo_ring(c, R, w, seg=20, M=None, th=None, arc_=360.0, a0=0.0, taper=False):
    """A flat-ish ring of diamond section in the xy plane about c."""
    th = w if th is None else th
    rings = []
    for i in range(seg + 1):
        u = i / seg
        a = math.radians(a0 + arc_ * u)
        d = V(math.cos(a), math.sin(a), 0)
        k = math.sin(u * math.pi) ** 0.6 if taper else 1.0
        k = max(k, 0.02)
        o = d * R
        rings.append([o + d * w * k, o - UP * th * k, o - d * w * k, o + UP * th * k])
    m = loft(rings, True, False)
    return m.xf(M, c)


# ---------------------------------------------------------------- wizards
def doll(r, prof, seg=8, ph=0.0, sy=1.0, c=(0, 0, 0), cap0=False, cap1=False, smooth=True):
    """A soft turned solid for figures: prof [(radius, z)], squashed in y.
    uv = (around 0..1 from the front, up 0..1)."""
    prof = np.asarray(prof, float) * r
    z0, z1 = prof[:, 1].min(), prof[:, 1].max()
    R, U = [], []
    for rr, z in prof:
        row = []
        for j in range(seg):
            a = math.radians(ph) - TAU * j / seg
            row.append(V(c[0] + rr * math.sin(a), c[1] + rr * math.cos(a) * sy, c[2] + z))
        R.append(row)
        U.append([(j / seg, (z - z0) / max(z1 - z0, 1e-6)) for j in range(seg + 1)])
    return loft(R, True, smooth, cap0, cap1, U)


def limb_(pts, radii, k=5, n=None, side=(1, 0, 0), cap0=False, cap1=False, flat=(1, 1)):
    pts = np.asarray(pts, float)
    sp = Spine(pts, radii, n or len(pts), side=side, smooth=n is not None)
    return sp.mesh(k=k, cap0=cap0, cap1=cap1, flat=flat)


class Palette:
    """Many flat colours with soft painted shading in one batch."""

    def __init__(self, K, name="cloth", texel=2.0):
        self.K, self.name, self.cols, self.extra = K, name, [], []
        K.kind(name, self.paint, post=False, gloss=0.12, ao=0.5, texel=texel)

    def paint(self, t, L):
        C = np.array(self.cols)
        i = L.k[:, 0].astype(int)
        c = C[i]
        v = 1 + 0.16 * L.up + 0.08 * t.n[:, 2] + (noise(t.p, 45, 3) - 0.5) * 0.12
        c = c * v[:, None]
        e = L.k[:, 1].astype(int)
        for j, fn in enumerate(self.extra, 1):
            s = e == j
            if s.any():
                c[s] = fn(c[s], L.q[s], L.a[s], L.b[s], L.h[s])
        return c

    def deco(self, fn):
        self.extra.append(fn)
        return len(self.extra)

    def add(self, bone, mesh, color, deco=0, M=None, o=(0, 0, 0), h=None, world=False):
        c = tuple(np.round(rgb(color), 3))
        if c not in self.cols:
            self.cols.append(c)
        return self.K(self.name, bone).add(mesh, M, o, h=h, k=(self.cols.index(c), deco), world=world)


ROBES = {
    "novice": dict(robe="#7a34c0", trim="#e8b840", hat="#6a2cb0", skin="#e8b088", hair="#7a4a24", cape=None, wood="#7a4c28"),
    "adept": dict(robe="#e6dcc4", trim="#e0a830", hat="#2f5fd0", skin="#d8a078", hair="#4a2c1c", cape="#2f5fd0", wood="#6a4024"),
}


class Wizard:
    """A small robed caster about `h` tall to the tip of the hat, standing
    at `at` and facing +y. Bones: body, head, two arms and the staff."""

    def __init__(self, K, pal, name, at, parent="aim", h=0.52, look="novice", staff=True, gem="chip", hat=1.0, yaw=0.0):
        T = self.T = K.T
        self.n, self.at, self.s = name, V(at), h / 0.52
        self.Y = rotm(0, 0, yaw)
        L = ROBES[look] if isinstance(look, str) else look
        s = self.s
        S3 = V(1.15, 1.15, 1.0) * s
        W = lambda x, y, z: self.at + self.Y @ (V(x, y, z) * S3)
        self.W = W
        self.body, self.head, self.R, self.L = name, name + "h", name + "r", name + "l"
        T.bone(self.body, parent, W(0, 0, 0.0))
        T.bone(self.head, self.body, W(0, 0, 0.25))
        T.bone(self.R, self.body, W(0.068, 0, 0.22))
        T.bone(self.L, self.body, W(-0.068, 0, 0.22))

        def add(b, m, c, d=0):
            pal.add(b, m.xf(self.Y, self.at, S3), c, d)
        trimc = rgb(L["trim"])

        def robedeco(c, q, a, b, hh):
            fold = np.sin(a * TAU * 7) * 0.08 * (1 - b)
            c = c * (1 + fold)[:, None]
            front = np.minimum(a, 1 - a)
            g = (b < 0.13) | (front < 0.035) | ((b > 0.60) & (b < 0.70))
            return np.where(g[:, None], trimc * (0.9 + 0.2 * b[:, None]), c)

        def sleevedeco(c, q, a, b, hh):
            return np.where((b > 0.72)[:, None], trimc, c)

        def facedeco(c, q, a, b, hh):
            x, y, z = (q / hh).T
            fr = y > 0.2
            ex = np.abs(x) - 0.36
            brow = fr & (np.abs(z - 0.30 + ex * 0.3) < 0.07) & (np.abs(ex) < 0.2)
            cheek = fr & (np.hypot((np.abs(x) - 0.55) / 0.16, (z + 0.32) / 0.1) < 1)
            hair = (y < -0.15) | ((np.abs(x) > 0.8) & (z > -0.3)) | (z > 0.55)
            c = np.where(cheek[:, None], c * [1.05, 0.85, 0.82], c)
            c = np.where((brow | hair)[:, None], rgb(L["hair"]) * (0.95 + 0.1 * z[:, None]), c)
            return c

        def hatdeco(c, q, a, b, hh):
            band_ = (b > 0.04) & (b < 0.2)
            st_ = (np.sin(a * TAU * 5 + b * 9) > 0.93) & (np.sin(b * 30) > 0.6)
            return np.where((band_ | st_)[:, None], trimc * 1.05, c * (0.9 + 0.25 * b[:, None]))
        key = (look if isinstance(look, str) else name)
        cache = pal.__dict__.setdefault("cache", {})
        if key not in cache:
            cache[key] = [pal.deco(f) for f in (robedeco, sleevedeco, facedeco, hatdeco)]
        dr, ds, df, dh = cache[key]

        # robe
        add(self.body, doll(1, [(0.108, 0.0), (0.094, 0.07), (0.068, 0.15), (0.074, 0.205), (0.045, 0.25)], 8, sy=0.85), L["robe"], dr)
        if L["cape"]:
            add(self.body, doll(1, [(0.12, 0.16), (0.098, 0.215), (0.04, 0.262)], 8, sy=0.9), L["cape"])
            G = [[V(math.sin(q) * rr, -math.cos(q) * rr * 0.95 - 0.03 * v, 0.24 - 0.2 * v) for q in np.linspace(-1.2, 1.2, 5)]
                 for v, rr in ((0, 0.07), (0.5, 0.105), (1, 0.135))]
            add(self.body, loft(G, False, True), L["cape"])
        # head
        hc = V(0, 0.008, 0.31)
        hm = doll(1, [(0.0, -0.072), (0.052, -0.056), (0.074, -0.012), (0.07, 0.035), (0.04, 0.064)], 8, c=hc)
        pal.add(self.head, hm.xf(self.Y, self.at, S3), L["skin"], df, self.Y, W(*hc), h=V(0.074, 0.074, 0.07) * S3, world=True)
        for sx in (-1, 1):
            e = hc + V(sx * 0.027, 0.0705, -0.006)
            n_ = norm(V(sx * 0.4, 1, 0)); xx = np.cross(UP, n_) * 0.011; zz = UP * 0.017
            add(self.head, Faces().poly([e - xx - zz, e + xx - zz, e + xx + zz, e - xx + zz], n_).mesh(), "#1c1018")
        # hat, tipped back to show the face
        HM = rotm(-16, 0, 0)
        ho = hc + V(0, -0.012, 0.05)
        hh = 0.17 * hat
        add(self.head, doll(1, [(0.06, 0.0), (0.13, -0.01), (0.07, 0.02)], 9).xf(HM, ho), L["hat"])
        add(self.head, limb_([(0, 0, 0.01), (0, -0.005, hh * 0.4), (0.01, -0.03, hh * 0.75), (0.03, -0.085, hh * 0.92)],
                             [0.076, 0.05, 0.026, 0.003], 6, n=4).xf(HM, ho), L["hat"], dh)
        # arms, modelled reaching forward and a little down
        for b, sx in ((self.R, 1), (self.L, -1)):
            sh = V(sx * 0.068, 0, 0.22)
            hand = V(sx * 0.108, 0.085, 0.165)
            add(b, limb_([sh, hand], [0.032, 0.046], 5, side=(0, 0, 1)), L["robe"], ds)
            add(b, doll(1, [(0, -0.03), (0.03, 0), (0, 0.03)], 4, c=hand + V(0.004 * sx, 0.018, -0.008)), L["skin"])
        self.tip = self.staff = None
        if not staff:
            # light gathered in the open hands
            for b, sx in ((self.R, 1), (self.L, -1)):
                q = W(sx * 0.115, 0.15, 0.17)
                K(gem, b).add(crystal(0.03 * s, 0.09 * s, 4, 0.5, 0.5), None, q, h=(0.03 * s, 0.03 * s, 0.09 * s), k=(0.15, 0))
            self.tip = W(0.115, 0.15, 0.17)
        if staff:
            g = V(0.112, 0.10, 0.16)
            top = g + V(0.0, 0.03, 0.27)
            self.staff = name + "s"
            T.bone(self.staff, self.R, W(*g))
            add(self.staff, limb_([g - V(0, 0.015, 0.15), top], [0.013, 0.016], 4), L["wood"])
            add(self.staff, doll(1, [(0.012, -0.03), (0.038, 0.005), (0.0, 0.02)], 5, c=top), L["trim"])
            B = K(gem, self.staff)
            B.add(crystal(0.032 * s, 0.12 * s, 4, 0.5, 0.3, foot=0.8), self.Y, W(*(top + V(0, 0, 0.05))), h=(0.032 * s, 0.032 * s, 0.12 * s), k=(0.1, 0))
            self.tip = W(*(top + V(0, 0, 0.05)))

    # posing, in the figure's own frame
    def _r(self, pitch=0, roll=0, yaw=0):
        return self.Y @ rotm(pitch, roll, yaw) @ self.Y.T

    def lean(self, p, pitch=0.0, roll=0.0, yaw=0.0, x=0.0, y=0.0, z=0.0, s=None):
        i = p.i(self.body)
        p.R[i] = self._r(pitch, roll, yaw) @ p.R[i]
        p.T[i] += self.Y @ V(x, y, z)
        if s is not None:
            p.S[i] = max(TINY, s)

    def look(self, p, pitch=0.0, roll=0.0, yaw=0.0):
        i = p.i(self.head)
        p.R[i] = self._r(pitch, roll, yaw) @ p.R[i]

    def arm(self, p, side, up=0.0, out=0.0, tilt=0.0):
        """up raises the arm forward and overhead; out swings it aside.
        A staff stays upright and leans forward by `tilt`."""
        b, sx = (self.R, 1) if side == "R" else (self.L, -1)
        i = p.i(b)
        p.R[i] = self._r(-up, 0, -sx * out) @ p.R[i]
        if side == "R" and self.staff:
            j = p.i(self.staff)
            p.R[j] = p.R[i].T @ self._r(tilt, 0, -sx * out * 0.5)

    def live(self, ph=0.0, amp=1.0, hover=0.0):
        def f(p, t):
            self.lean(p, 2.5 * amp * wave(t, ph, 2), 2 * amp * wave(t, ph + 0.2), 0, z=hover * wave(t, ph))
            self.look(p, 4 * amp * wave(t, ph + 0.1, 2), 3 * wave(t, ph + 0.4), 14 * amp * wave(t, ph + 0.3))
            self.arm(p, "L", 10 * amp * wave(t, ph + 0.15, 2) + 8, 6)
            self.arm(p, "R", 5 * amp * wave(t, ph + 0.35, 2))
        self.T.add_move(f)
        conjure(self.T, self.body, 0.05, 0.0, 360)
        return self


def hover(K, bone, c, r=0.16, kind="stone", seg=8):
    """A floating flagstone for a wizard to ride, its top at c."""
    c = V(c)
    K(kind, bone).add(revolve([(0.0, -0.13), (r * 0.55, -0.08), (r, -0.035), (r, 0.0), (r * 0.9, 0.012), (0.0, 0.012)], seg, c=c - UP * 0.012, flat=True), k=(0.05, 0))
    plain(K("gold", bone), revolve([(r * 0.98, -0.05), (r * 1.07, -0.03), (r * 0.98, -0.008)], seg, c=c, flat=True), tone=0.1)
    B = K("chip", bone)
    B.add(crystal(r * 0.28, 0.16, 5, 0.6, 0.0, foot=0.8), rotm(180, 0, 0), c - UP * 0.09, h=(r * 0.28, r * 0.28, 0.16), k=(0.05, 0))


def glyph(i, s, w=0.22, d=None):
    """A rune of solid strokes, seen from every side, centred in local xy."""
    d = d or w * s
    G = Faces()
    for (a, b) in RUNES[i % len(RUNES)]:
        a, b = np.array(a) * s, np.array(b) * s
        e = norm(b - a); n = np.array([-e[1], e[0]]) * w * s
        a2, b2 = a - e * w * s * 0.8, b + e * w * s * 0.8
        ring = [V(*n, 0), V(0, 0, d), V(*(-n), 0), V(0, 0, -d)]
        A, B_ = V(*a2, 0), V(*b2, 0)
        for j in range(4):
            q0, q1 = ring[j], ring[(j + 1) % 4]
            poly(G, [A + q0, A + q1, B_ + q1, B_ + q0], None, None, q0 + q1)
    return G.mesh()


def petal(L, w, curl=0.3, cup=0.25, n=4, base=0.35):
    """A pointed petal rising along +z from the origin, its back toward +y
    and its tip curling toward -y (inward) by `curl`. Ridged down the
    middle; uv = (across, along)."""
    G = Faces()
    rows = []
    for i in range(n + 1):
        u = i / n
        ww = w * (base + (1 - base) * math.sin(min(u / 0.45, 1) * math.pi / 2)) * (1 - max(u - 0.45, 0) / 0.55) ** 0.8 if u < 1 else 0.0
        y = -curl * L * u * u + 0.12 * L * math.sin(u * math.pi)
        z = L * u * (1 - 0.25 * curl * u)
        c = V(0, y + cup * ww, z)
        rows.append((c + V(-ww, -cup * ww * 1.6, 0), c, c + V(ww, -cup * ww * 1.6, 0), u))
    for (a0, c0, b0, u0), (a1, c1, b1, u1) in zip(rows, rows[1:]):
        if u1 < 1:
            poly(G, [a0, c0, c1, a1], None, [(0, u0), (0.5, u0), (0.5, u1), (0, u1)], V(-0.5, 1, 0))
            poly(G, [c0, b0, b1, c1], None, [(0.5, u0), (1, u0), (1, u1), (0.5, u1)], V(0.5, 1, 0))
        else:
            poly(G, [a0, c0, c1], None, [(0, u0), (0.5, u0), (0.5, u1)], V(-0.5, 1, 0))
            poly(G, [c0, b0, c1], None, [(0.5, u0), (1, u0), (0.5, u1)], V(0.5, 1, 0))
    return G.mesh()


def armilla(c, R, w=0.03, th=0.014, seg=18, M=None, studs=0, sr=0.04):
    """A metal band standing around c in the xy plane."""
    ms = [revolve([(R - th, -w), (R + th, 0), (R - th, w), (R - th, -w)], seg, hard=10)]
    for i in range(studs):
        a = i * 360 / studs
        ms.append(revolve([(0, -sr * 1.6), (sr, 0), (0, sr * 1.6)], 4, flat=True).xf(None, polar(a, R, 0)))
    return join(ms).xf(M, c)


def muzzle_on(T, name, c, parent="aim"):
    """Move the muzzle to a carrier bone of its own, resting at c."""
    T.bone(name, parent, c)
    T.points["muzzle"] = (name, V(c))
    return name
