"""Crew and shared fittings for the archer towers.

The crew are chunky hooded figures about half a unit tall, each on a small
rig of its own under an aim bone. They are modelled facing +y. Every figure
has an idle of its own (IDLES, HIDLES) and an attack (ACTS, HACTS); Crew
gathers them into the tower's idle and fire clips.
"""
import math
import numpy as np
from .geo import V, Mesh, norm, lerp, sstep, rotm, axis_angle, between, frame, spline, join, vnormals
from .paint import rgb, noise, fbm, cells
from .model import Pose, ease, seg, lin, snap, fall, wave, bounce, keys
from .tower import back, TINY
from . import scenery as sc
from .scenery import TAU, UP, ramp3, hsh, col, over, painted, Faces, polar, outward, Batch, surface

SPAN = 16.0


# ---------------------------------------------------------------- low poly meshes
def loft(P, wrap=True, cap0=None, cap1=None, uv=None, inside=None, flat=False, flip=False):
    """Surface through rings P[r, c]. Faces turn away from the ring centres
    (or `inside`). cap0/cap1: True for a fan, or an apex point."""
    P = np.asarray(P, float)
    R, C, _ = P.shape
    if uv is None:
        u, w = np.meshgrid(np.linspace(0, 1, C + 1)[:C] if wrap else np.linspace(0, 1, C), np.linspace(0, 1, R))
        uv = np.dstack([u, w])
    uv = np.asarray(uv, float)
    if wrap:
        Q = np.concatenate([P, P[:, :1]], 1)
        e = uv[:, :1].copy(); e[:, 0, 0] = uv[:, -1, 0] + (uv[:, -1, 0] - uv[:, -2, 0])
        U = np.concatenate([uv, e], 1)
    else:
        Q, U = P, uv
    K = Q.shape[1]
    F = []
    for i in range(R - 1):
        for j in range(K - 1):
            a, b = i * K + j, i * K + j + 1
            F += [(a, b, b + K), (a, b + K, a + K)]
    verts = list(Q.reshape(-1, 3)); uvs = list(U.reshape(-1, 2))
    for cap, i, fl in ((cap0, 0, True), (cap1, R - 1, False)):
        if cap is None or cap is False:
            continue
        c = len(verts)
        verts.append(P[i].mean(0) if cap is True else V(cap))
        uvs.append([0.5, uv[i, :, 1].mean()])
        for j in range(K - 1):
            a = i * K + j
            F.append((c, a + 1, a) if fl else (c, a, a + 1))
    v = np.array(verts); f = np.array(F)
    t = v[f]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    ctr = t.mean(1)
    if inside is None:
        rc = P.mean(1)
        ins = np.repeat(rc, K, 0)
        ins = np.vstack([ins, np.repeat(v.mean(0)[None], len(v) - len(ins), 0)])
        d = ctr - ins[f].mean(1)
    else:
        d = ctr - V(inside)
    if (fn * d).sum() < 0:
        f = f[:, ::-1].copy()
    if flip:
        f = f[:, ::-1].copy()
    m = Mesh(v, f, None, np.array(uvs))
    return m.flat() if flat else m


def rings_z(prof, n=8, ph=0.0, c=(0, 0)):
    """Rings about z from [(rx, ry, z) or (rx, ry, z, dy)]. Angle 0 is +y."""
    a = math.radians(ph) + np.arange(n) * TAU / n
    out = []
    for p in prof:
        rx, ry, z = p[:3]
        dy = p[3] if len(p) > 3 else 0.0
        out.append(np.stack([c[0] + rx * np.sin(a), c[1] + dy + ry * np.cos(a), np.full(n, z)], 1))
    return np.array(out)


def turned(prof, n=8, ph=0.0, cap0=None, cap1=None, c=(0, 0), **kw):
    prof = [(p[0], p[0], p[1]) if len(p) == 2 else p for p in prof]
    return loft(rings_z(prof, n, ph, c), True, cap0, cap1, **kw)


def pipe(pts, radii, n=5, side=(1, 0, 0), cap0=None, cap1=None, ph=0.0, **kw):
    """Tube through explicit stations. radii: r or (rx, ry)."""
    C = np.asarray(pts, float)
    r = np.asarray(radii, float)
    if r.ndim == 0:
        r = np.full(len(C), float(r))
    if r.ndim == 1:
        r = np.stack([r, r], 1)
    T = norm(np.gradient(C, axis=0))
    X = V(side) - T[0] * (V(side) @ T[0])
    if np.linalg.norm(X) < 1e-4:
        X = frame(T[0])[:, 0]
    X = norm(X)
    a = math.radians(ph) + np.arange(n) * TAU / n
    P = []
    for i in range(len(C)):
        X = norm(X - T[i] * (X @ T[i])); Y = np.cross(T[i], X)
        P.append(C[i] + np.outer(np.cos(a) * r[i, 0], X) + np.outer(np.sin(a) * r[i, 1], Y))
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    u, w = np.meshgrid(np.arange(n) / n, L / max(L[-1], 1e-9))
    return loft(P, True, cap0, cap1, np.dstack([u, w]), **kw)


def blob(c, r, n=6, rows=2, M=None):
    """A cheap ellipsoid: 2*n*rows triangles."""
    t = np.linspace(-math.pi / 2, math.pi / 2, rows + 2)[1:-1]
    m = turned([(math.cos(a), math.sin(a)) for a in t], n, cap0=(0, 0, -1), cap1=(0, 0, 1))
    return m.xf(M, c, r)


def card(a, b, c, d=None, n=None):
    """One flat quad or triangle."""
    P = np.array([a, b, c] + ([d] if d is not None else []), float)
    f = [(0, 1, 2)] + ([(0, 2, 3)] if d is not None else [])
    fn = norm(np.cross(P[1] - P[0], P[2] - P[0])) if n is None else norm(n)
    uv = [(0, 0), (1, 0), (1, 1), (0, 1)][:len(P)]
    return Mesh(P, f, np.repeat(fn[None], len(P), 0), uv)


def horn(pts, r, n=5, k=5, flat=1.0, side=(1, 0, 0), pw=0.8):
    """A curved tapering horn through points, ending in a point."""
    C = spline(pts, k)
    ts = np.linspace(0, 1, k)
    rr = [((r * (1 - t) ** pw) * flat, r * (1 - t) ** pw) for t in ts[:-1]]
    m = pipe(C[:-1], rr, n, side, cap1=C[-1])
    return m


# ---------------------------------------------------------------- skinned batches
class Skin:
    """Collects painted pieces with explicit weights into one part."""

    def __init__(self, gloss=0.12, metal=0.0, glow=0.0, texel=1.8, ao=0.6):
        self.fin = dict(gloss=gloss, metal=metal, glow=glow)
        self.texel, self.ao = texel, ao
        self.ms, self.ws, self.ps, self.fr = [], [], [], []

    def add(self, m, w, paint, M=None, o=(0, 0, 0), s=1.0, local=None):
        """m in its own frame, placed by scale s, M and o. paint(q, n, uv)
        sees the piece's own frame. w: bone, {bone: w} or fn(P_local)."""
        R = np.eye(3) if M is None else np.asarray(M, float)
        o = V(o)
        m = m.copy(); m.normals()
        nv = len(m.v)
        if isinstance(w, str):
            w = {w: 1.0}
        elif callable(w):
            w = w(m.v)
        w = {k: np.broadcast_to(np.asarray(x, float), (nv,)).copy() for k, x in w.items()}
        out = m.xf(R, o, s)
        i = len(self.ms)
        out.uv = np.column_stack([i * SPAN + 4 + np.clip(m.uv[:, 0], -3, 10), m.uv[:, 1]])
        self.ms.append(out); self.ws.append(w); self.ps.append(paint); self.fr.append((R, o, s))
        return out

    def paint(self, t):
        idx = np.clip(np.floor(t.u / SPAN).astype(int), 0, len(self.ms) - 1)
        c = np.zeros((len(idx), 3))
        for i in np.unique(idx):
            s = idx == i
            R, o, k = self.fr[i]
            p = self.ps[i]
            if callable(p):
                q = ((t.p[s] - o) @ R) / k
                c[s] = p(q, t.n[s] @ R, np.column_stack([t.u[s] - i * SPAN - 4, t.v[s]]))
            else:
                c[s] = rgb(p)
        return c

    def emit(self, model):
        if not self.ms:
            return
        names = sorted({k for w in self.ws for k in w})
        W = {k: np.concatenate([w.get(k, np.zeros(len(m.v))) for w, m in zip(self.ws, self.ms)]) for k in names}
        model.add(join(self.ms), lambda P: W, painted(self.paint, **self.fin), texel=self.texel, ao=self.ao)


def cloth(c, dark=None, light=None, f=30.0, amt=0.5, seed=0):
    """Painted cloth with soft folds and top light."""
    c = rgb(c)
    dark = c * [0.5, 0.48, 0.62] if dark is None else rgb(dark)
    light = np.minimum(1, c * [1.35, 1.3, 1.15] + 0.05) if light is None else rgb(light)

    def fn(q, n, uv, k=0.0):
        v = (noise(q * [1, 1, 0.3], f, seed) - 0.5) * 2.2 * amt + (noise(q, f * 3, seed + 1) - 0.5) * 0.4 * amt + 0.35 * n[:, 2] + k
        v = np.clip(v, -1, 1)[:, None]
        return np.where(v < 0, c + (dark - c) * -v, c + (light - c) * v)
    return fn


def tone(c, amt=0.3, f=40.0, seed=3):
    c = rgb(c)
    return lambda q, n, uv: np.clip(c * (1 + amt * n[:, 2] + (noise(q, f, seed) - 0.5) * amt)[:, None], 0, 1)


# ---------------------------------------------------------------- outfits
def outfit(kind):
    base = dict(skin="#e8a878", hair="#6a3c1c", leather="#7a4a26", boot="#5a3620", glove="#8a5a30", trim="#e8b040",
                metal="#d8a030", bow=("#5a2c10", "#a8601e", "#e0a050"), fletch="#f4ecd8", head="#c8ccd4", string="#efe6cc",
                cape=None, mask=None, hoodtip=0.5, quiver="#8a5228", arrowlen=0.235, bowlen=0.19, cant=24, glow=False, pad=None)
    if kind == "scout":
        base.update(tunic="#4f9a34", tunic2="#2f6a2a", hood="#2f5fd8", hood2="#1a3488", trim="#e8c070", legs="#4a4a6a", pad=None)
    elif kind == "bowman":
        base.update(tunic="#3f9a48", tunic2="#24683a", hood="#2a58d8", hood2="#18308a", trim="#f0c040", legs="#3c4a78", pad="#8a5a30")
    elif kind == "marksman":
        base.update(tunic="#3c9a50", tunic2="#1f6a40", hood="#2a58e0", hood2="#162c90", trim="#ffc83a", legs="#34406e", pad="#c8ccd8",
                    fletch="#f0f4ff", bow=("#4a200c", "#9a4c18", "#e09a48"))
    elif kind == "ranger":
        base.update(tunic="#4c9a2c", tunic2="#2a6418", hood="#4a9a2a", hood2="#245c16", cape="#3c8424", trim="#f0c040",
                    legs="#4a4030", hair="#c88a3a", hoodtip=1.0, bowlen=0.225, arrowlen=0.25, cant=22, fletch="#f4e2a0",
                    bow=("#6a3a10", "#c08028", "#f4cc68"), pad="#8a5a2c")
    elif kind == "hunter":
        base.update(tunic="#8e5a30", tunic2="#4a3020", hood="#6e5a4c", hood2="#3a2e2c", cape="#54443e", trim="#a8c838",
                    legs="#3a3438", leather="#5a3a22", boot="#3a2c26", glove="#6a4a30", skin="#e8b088", mask="#4e6a2a",
                    hoodtip=0.8, fletch="#a0d030", head="#58c010", glow=True, pad="#8a7a68", quiver="#4a3424", metal="#c0a060")
    return base


# ---------------------------------------------------------------- the figure
class Figure:
    """Shared body of archers and hunters. Local frame: feet on z = 0 at the
    origin, facing +y. `turn` is how far the torso is turned (degrees)."""

    def __init__(self, T, crew, i, at, kind, s=1.0, turn=-45.0, off=(0, 0), flip=False):
        self.T, self.crew, self.i, self.at, self.s = T, crew, i, V(at), s
        self.flip = flip
        self.F = np.diag([-1.0, 1, 1]) if flip else np.eye(3)
        self.o = outfit(kind) if isinstance(kind, str) else kind
        self.turn = turn
        self.B = rotm(0, 0, turn)            # torso frame -> figure frame
        self.off = V(off[0], off[1], 0)      # torso axis in the figure frame
        self.aim = "aim" if i == 0 else f"aim{i}"
        self.bones = []
        self.ph = (i * 0.37 + 0.11) % 1.0

    def n(self, k):
        return f"c{self.i}{k}"

    def w(self, p):
        """figure frame -> model"""
        return self.at + self.F @ V(p) * self.s

    def tb(self, p):
        """torso frame -> figure frame"""
        return self.off + self.B @ V(p)

    def bone(self, k, parent, p, tail=None):
        nm = self.n(k)
        par = self.aim if parent is None else self.n(parent)
        self.T.bone(nm, par, self.w(p), self.w(tail if tail is not None else V(p) + [0, 0, 0.1]))
        self.bones.append(nm)
        return nm

    def put(self, m, w, paint, M=None, o=(0, 0, 0), skin=None):
        M = np.eye(3) if M is None else M
        (skin or self.crew.skin).add(m, w, paint, self.F @ M, self.w(o), self.s)

    def R(self, p, k, M):
        p.R[p.i(self.n(k))] = self.F @ M @ self.F if self.flip else M

    def M(self, p, k, v):
        p.T[p.i(self.n(k))] = self.F @ V(v) * self.s

    def place_root(self, p, k):
        i = p.i(self.aim)
        p.T[i] = self.F @ V(k["root"]) * self.s
        self.R(p, "body", rotm(*k["body"]))
        self.M(p, "body", k["shift"])
        self.R(p, "head", rotm(*k["head"]))
        if self.o["cape"]:
            # swing outward from the back
            self.R(p, "cape", axis_angle(self.B @ V(1, 0, 0), -k["cape"]) @ axis_angle(self.B @ V(0, 1, 0), k["sway"]))

    def putb(self, m, w, paint, skin=None):
        self.put(m, w, paint, self.B, self.off, skin)

    # ---- body parts
    def legs(self, spread=0.058, stance=0.035):
        o = self.o
        L = rotm(0, 0, self.turn * 0.6)
        boot, legs = rgb(o["boot"]), rgb(o["legs"])

        def paint(q, n, uv):
            z = q[:, 2]
            c = np.where((z < 0.085)[:, None], boot * (0.8 + 0.5 * sstep(0.0, 0.08, z))[:, None], legs * (0.8 + 0.3 * sstep(0.08, 0.14, z))[:, None])
            c = over(c, boot * 1.5, (1 - sstep(0.004, 0.01, np.abs(z - 0.078))))
            return c * (0.7 + 0.3 * sstep(0.0, 0.02, z))[:, None]
        for sd in (-1, 1):
            # boot: a wedge foot rising into the shin
            P = rings_z([(0.04, 0.058, 0.0, 0.02), (0.036, 0.042, 0.05, 0.008), (0.034, 0.034, 0.14, 0.0)], 5)
            m = loft(P, True)
            pos = self.off + L @ V(sd * spread, -sd * stance, 0)
            top = self.n("body")
            self.put(m, lambda q: {self.aim: 1 - sstep(0.07, 0.16, q[:, 2]), top: sstep(0.07, 0.16, q[:, 2])}, paint, L @ rotm(0, 0, -sd * 12), pos)

    def torso(self, hem=0.095, flare=0.108):
        o = self.o
        cl = cloth(o["tunic"], seed=self.i)
        cl2 = cloth(o["tunic2"], seed=self.i + 5)
        trim, lea, met = rgb(o["trim"]), rgb(o["leather"]), rgb(o["metal"])
        bz = 0.2

        def paint(q, n, uv):
            x, y, z = q[:, 0], q[:, 1], q[:, 2]
            a = np.arctan2(x, y)
            c = cl(q, n, uv, (z - 0.2) * 3 - 0.1)
            # skirt panels
            fold = np.sin(a * 8)
            c = c * (1 + 0.12 * fold * sstep(bz, hem, z))[:, None]
            c = over(c, cl2(q, n, uv), sstep(0.25, 0.1, np.abs(a)) * sstep(bz, bz - 0.02, z) * 0.8)
            c = over(c, trim, 1 - sstep(0.012, 0.02, z - hem))
            c = over(c, trim, (1 - sstep(0.06, 0.14, np.abs(np.abs(a) - 0.3))) * sstep(bz, bz - 0.02, z) * 0.9)
            # baldric
            d = np.abs((x * 0.8 - (z - 0.25)) * 0.78)
            c = over(c, lea, (1 - sstep(0.012, 0.018, d)) * (z > bz))
            # belt and buckle
            c = over(c, lea * (0.8 + 0.5 * sstep(bz - 0.015, bz + 0.015, z))[:, None], 1 - sstep(0.014, 0.019, np.abs(z - bz)))
            bk = np.maximum(np.abs(x), np.abs(z - bz))
            c = over(c, met, (1 - sstep(0.016, 0.021, bk)) * (y > 0))
            return c
        P = rings_z([(flare, flare * 0.85, hem), (0.078, 0.066, bz), (0.094, 0.072, 0.265), (0.05, 0.045, 0.315)], 8, 22.5)
        # scalloped hem
        P[0, ::2, 2] -= 0.012
        m = loft(P, True)
        self.putb(m, self.n("body"), paint)

    def mantle(self, r=0.118):
        o = self.o
        cl = cloth(o["hood"], seed=self.i + 2)
        trim = rgb(o["trim"])

        def paint(q, n, uv):
            c = cl(q, n, uv, 0.1)
            return over(c, trim, 1 - sstep(0.1, 0.18, uv[:, 1]))
        P = rings_z([(r, r * 0.82, 0.262), (0.055, 0.05, 0.335)], 8, 0)
        P[0, 0, 2] -= 0.035; P[0, 4, 2] -= 0.03
        P[0, 1::2, 2] -= 0.012
        self.putb(loft(P, True), self.n("body"), paint)

    def head(self, c, look=-10.0):
        """Hooded head centred at c (figure frame)."""
        o = self.o
        hb = self.n("head")
        M = rotm(-8, 0, look)
        r = V(0.074, 0.072, 0.076)
        skin, hair = rgb(o["skin"]), rgb(o["hair"])
        mask = None if o["mask"] is None else rgb(o["mask"])

        def face(q, n, uv):
            x, y, z = q[:, 0] / r[0], q[:, 1] / r[1], q[:, 2] / r[2]
            ax = np.abs(x)
            c_ = skin * (0.85 + 0.2 * sstep(-0.8, 0.2, z))[:, None]
            c_ = over(c_, "#e0705a", (1 - sstep(0.1, 0.3, np.hypot(ax - 0.55, z + 0.35))) * 0.45)
            # eyes
            e = np.hypot((ax - 0.36) / 0.13, (z + 0.02) / 0.2)
            c_ = over(c_, "#f8f0e0", 1 - sstep(1.0, 1.3, np.hypot((ax - 0.36) / 0.17, (z + 0.02) / 0.22)))
            c_ = over(c_, "#20140e", 1 - sstep(0.8, 1.1, e))
            # brows
            bz = 0.3 + (ax - 0.36) * 0.35
            c_ = over(c_, hair * 0.6, (1 - sstep(0.05, 0.1, np.abs(z - bz))) * (1 - sstep(0.2, 0.28, np.abs(ax - 0.38))))
            if mask is None:
                c_ = over(c_, "#7a3020", (1 - sstep(0.05, 0.1, np.abs(z + 0.52 - ax * 0.3))) * (1 - sstep(0.15, 0.22, ax)))
            else:
                c_ = over(c_, mask * (0.8 + 0.4 * sstep(-0.9, -0.25, z))[:, None], 1 - sstep(-0.3, -0.22, z + ax * 0.1))
            # fringe and the shadow of the hood
            c_ = over(c_, hair, sstep(0.45, 0.55, z + 0.1 * np.sin(x * 9)))
            c_ = c_ * (1 - (0.45 if mask is None else 0.25) * sstep(0.2, 0.8, z))[:, None]
            c_ = c_ * (1 - 0.5 * sstep(0.75, 1.0, ax))[:, None]
            return np.where((y < 0.1)[:, None], rgb(o["hood2"]) * 0.6, c_)
        # the front of the head only
        A = np.radians(np.linspace(-95, 95, 5))
        E = np.radians([-62, -20, 20, 60])
        P = np.array([[(r[0] * math.cos(e) * math.sin(a), r[1] * math.cos(e) * math.cos(a), r[2] * math.sin(e)) for a in A] for e in E])
        self.put(loft(P, False, inside=(0, 0, 0)), hb, face, M, c)

        # hood: rings from the face opening back over the crown
        tip = o["hoodtip"]
        hr = V(0.1, 0.1, 0.1)
        nC = 8
        ang = np.linspace(-2.75, 2.75, nC + 1)
        rows = []
        spec = [(0.0, 58), (0.3, 92), (0.62, 130), (0.85, 158)]
        for v, th in spec:
            row = []
            for a in ang:
                sp = lerp(1.0, math.pi / 2.75, min(1, v * 3))
                aa = a * sp
                t_ = math.radians(th)
                d = V(math.sin(t_) * math.sin(aa), math.cos(t_), math.sin(t_) * math.cos(aa))
                q = d * hr
                topn = max(0.0, math.cos(aa)) ** 4
                low = max(0.0, -d[2])
                q[2] -= low * 0.07
                q[0] *= 1 + 0.5 * low
                q[1] += 0.025 * topn * (1 - v) ** 2 + 0.004 * (1 - v)
                q[2] += 0.018 * tip * topn * (1 - 0.4 * v)
                q[0] *= 1 - 0.3 * tip * topn
                k = max(0.0, 1 - abs(aa) / 2.0) * math.sin(v * math.pi * 0.7)
                q += V(0, -0.03, 0.035) * tip * k
                row.append(q)
            rows.append(row)
        rows = np.array(rows)
        apex = V(0, -0.1 - 0.05 * tip, 0.0 + 0.03 * tip - 0.02)
        cl = cloth(o["hood"], seed=self.i + 7)
        cl2 = cloth(o["hood2"], seed=self.i + 8)
        trim = rgb(o["trim"])

        def hood(q, n, uv):
            v, u = uv[:, 1], uv[:, 0]
            c_ = cl(q, n, uv, 0.15 + q[:, 2] * 4)
            c_ = over(c_, cl2(q, n, uv), sstep(0.0, -0.1, q[:, 2]) * 0.6)
            c_ = c_ * (1 - 0.25 * (1 - sstep(0.0, 0.03, np.abs(u - 0.5))) * sstep(0.2, 0.4, v))[:, None]
            return over(c_, trim * (0.85 + 0.2 * n[:, 2])[:, None], 1 - sstep(0.07, 0.12, v))
        hm = loft(rows, False, cap1=apex, inside=(0, 0, 0))
        self.put(hm, hb, hood, M, c)
        # lining
        inner = rows[:1] * [0.78, 0.9, 0.8] + [0, -0.05, -0.005]
        lin_ = loft(np.array([rows[0], inner[0]]), False, inside=(0, -0.2, 0))
        self.put(lin_, hb, lambda q, n, uv: col(rgb(o["hood2"]) * 0.55, len(q)), M, c)

    def cape(self, length=0.24, width=0.13):
        o = self.o
        top = V(0, -0.06, 0.3)
        cb = self.bone("cape", "body", self.tb(top), self.tb(top - [0, 0.03, 0.2]))
        cl = cloth(o["cape"], seed=self.i + 11, f=40, amt=0.7)
        trim = rgb(o["trim"])
        P = []
        for v in (0, 0.35, 0.7, 1.0):
            row = []
            for u in np.linspace(-1, 1, 5):
                a = u * lerp(1.3, 1.15, v)
                rr = lerp(0.075, width, v ** 0.8)
                z = top[2] - length * v + (0.02 * abs(u) * v)
                row.append((rr * math.sin(a), -rr * math.cos(a) * 0.8 - 0.012 * v - 0.012, z))
            P.append(row)
        m = loft(P, False, inside=(0, 0.05, 0.2))

        def paint(q, n, uv):
            u, v = uv[:, 0], uv[:, 1]
            c = cl(q, n, uv, 0.25 * np.sin(u * 16) * v - 0.2 * v)
            e = np.minimum(np.minimum(u, 1 - u) * 1.3, 1 - v)
            return over(c, trim, 1 - sstep(0.05, 0.09, e))
        self.putb(m, lambda q: {self.n("body"): 1 - sstep(0.3, 0.15, q[:, 2]), cb: sstep(0.3, 0.15, q[:, 2])}, paint)

    def quiver(self, a, b, r=0.03):
        """Quiver from a (bottom) to b (mouth), torso frame."""
        o = self.o
        a, b = V(a), V(b)
        d = norm(b - a)
        qc, trim = rgb(o["quiver"]), rgb(o["trim"])
        m = pipe([a, b], [r * 0.7, r], 5, cap0=a - d * 0.01)
        self.putb(m, self.n("body"), lambda q, n, uv: over(qc * (0.7 + 0.5 * uv[:, 1])[:, None], trim, sstep(0.8, 0.86, uv[:, 1])))
        fl = rgb(o["fletch"])
        f = pipe([b - d * 0.01, b + d * 0.05], [r * 0.6, r * 1.25], 5, cap1=b + d * 0.075)
        f.v[5:11] += np.outer([0.012, -0.01, 0.008, -0.012, 0.01, 0.012], d)
        self.putb(f, self.n("body"), lambda q, n, uv: fl * (0.6 + 0.45 * uv[:, 1] + 0.2 * np.sin(uv[:, 0] * 31))[:, None] * np.where((uv[:, 1] < 0.35)[:, None], [0.75, 0.55, 0.35], 1))

    def arm(self, S, E, H, wS, wE, wH, r=0.031):
        """Arm in the figure frame. Weights for shoulder, elbow and hand."""
        o = self.o
        S, E, H = V(S), V(E), V(H)
        cl = cloth(o["tunic"], seed=self.i + 3)
        lea, gl = rgb(o["leather"]), rgb(o["glove"])
        pad = None if o["pad"] is None else rgb(o["pad"])
        d2 = norm(H - E)
        W = H - d2 * 0.02
        pts = [S - norm(E - S) * 0.012, E, W, H + d2 * 0.012]
        m = pipe(pts, [r * 1.25, r * 1.05, r * 1.05, r * 1.2], 4, side=(0, 0, 1), cap1=H + d2 * 0.04, ph=45)
        L1 = np.linalg.norm(E - pts[0]); L2 = np.linalg.norm(pts[3] - E)

        def paint(q, n, uv):
            v = uv[:, 1] * (L1 + L2)
            c = cl(q, n, uv)
            if pad is not None:
                c = over(c, pad * (0.8 + 0.4 * n[:, 2])[:, None], 1 - sstep(L1 * 0.35, L1 * 0.45, v))
            c = over(c, lea * (0.9 + 0.3 * n[:, 2])[:, None], sstep(L1 + L2 * 0.25, L1 + L2 * 0.3, v))
            return over(c, gl * (0.9 + 0.3 * n[:, 2])[:, None], sstep(L1 + L2 * 0.7, L1 + L2 * 0.75, v))
        K = 5
        names = set(wS) | set(wE) | set(wH)
        W8 = {}
        for k in names:
            arr = np.zeros(len(m.v))
            arr[:K] = wS.get(k, 0); arr[K:2 * K] = wE.get(k, 0); arr[2 * K:] = wH.get(k, 0)
            W8[k] = arr
        self.put(m, W8, paint)

    # ---- posing helpers (figure frame, in the rest space of the body)
    def _ik(self, S, target, l1, l2, pole):
        d = target - S
        L = np.clip(np.linalg.norm(d), abs(l1 - l2) + 0.01, (l1 + l2) * 0.995)
        dn = norm(d)
        pl = norm(V(pole) - dn * (V(pole) @ dn))
        x = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
        h = math.sqrt(max(l1 * l1 - x * x, 0))
        return S + dn * x + pl * h, S + dn * L, pl

    def _basis(self, u, v):
        u = norm(u); w = norm(np.cross(u, v))
        return np.stack([u, np.cross(w, u), w], 1)

    def rig_arm(self, S, H, l1, l2, pole):
        self.S, self.l1, self.l2 = V(S), l1, l2
        self.E, self.H, self.pl = self._ik(self.S, V(H), l1, l2, pole)
        a = self.bone("arm", "body", self.S, self.E)
        f = self.bone("fore", "arm", self.E, self.H)
        self.arm(self.S, self.E, self.H, {self.n("body"): 0.5, a: 0.5}, {a: 0.5, f: 0.5}, {f: 1.0})

    def pose_arm(self, p, target, pole):
        E, H, pl = self._ik(self.S, V(target), self.l1, self.l2, pole)
        M1 = self._basis(E - self.S, pl) @ self._basis(self.E - self.S, self.pl).T
        M2 = self._basis(H - E, pl) @ self._basis(self.H - self.E, self.pl).T
        self.R(p, "arm", M1)
        self.R(p, "fore", M1.T @ M2)
        return H

    def when(self, t):
        """Time within this figure's share of the idle loop."""
        self.clock = t
        return t if self.span is None else lin(t, *self.span)

    def timing(self, act, t, hit, fr):
        h = hit + self.lag * fr
        return act(self, lin(t, 0, hit), lin(t, h, 1.0), t > h + fr * 0.5)

    def mark(self, p):
        # every bone under the body must take part in the shot
        for b in [self.aim] + self.bones:
            i = p.i(b)
            if np.abs(p.R[i] - np.eye(3)).max() < 2e-4 and np.abs(p.T[i]).max() < 2e-5 and abs(p.S[i] - 1) < 2e-4:
                p.T[i][2] += 3e-5

    def pop(self):
        """Crew hops in last when built and leaps off when sold."""
        a = self.aim
        d = self.i * 0.05

        def build(p, t):
            u = lin(t, 0.68 + d, 0.9 + d)
            p.scale(a, max(TINY, back(u, 2.5)))
            p.move(a, z=0.25 * math.sin(min(1, u) * math.pi))

        def upg(p, t):
            u = lin(t, 0.5 + d, 0.85 + d)
            p.scale(a, max(TINY, 0.2 + 0.8 * back(u, 2.5)))
            p.move(a, z=0.2 * math.sin(u * math.pi))

        def sell(p, t):
            u = lin(t, 0.02 + d, 0.3 + d)
            p.move(a, z=0.35 * math.sin(u * math.pi))
            p.scale(a, max(TINY, 1 - fall(t, 0.15 + d, 0.32 + d)))
        self.T.also("build", build); self.T.also("upgrade", upg); self.T.also("sell", sell)


def arrow_mesh(L, r=0.009, head=0.055, fl=0.075):
    """Arrow along +y from the nock at the origin. uv.y: 0..1 shaft, 2 head, 3 fletch."""
    sh = pipe([(0, 0, 0), (0, L - head * 0.8, 0)], r, 3, side=(1, 0, 0))
    hd = pipe([(0, L - head, 0), (0, L - head * 0.7, 0)], [(r * 3.0, r * 1.8), (r * 2.6, r * 1.6)], 3, side=(1, 0, 0), cap1=(0, L, 0), flat=True, ph=90)
    hd.uv[:, 1] = 2
    f1 = card((0, 0.005, 0), (0, fl, 0), (0, fl * 0.7, 0.026), (0, -0.005, 0.03), n=(1, 0, 0.3))
    f2 = card((0, 0.005, 0), (0, fl, 0), (0.026, fl * 0.7, -0.012), (0.03, -0.005, -0.014), n=(0, 0, 1))
    f3 = f2.mirrored()
    for f in (f1, f2, f3):
        f.uv[:, 1] = 3
    return sh, hd, join([f1, f2, f3])


# ---------------------------------------------------------------- motion helpers
def whirl_mesh(r=0.07, L=0.3, n=3):
    """Ribbons of wind spiralling back from a point that flies along +y."""
    ms = []
    for i in range(n):
        P = []
        for j in range(6):
            v = j / 5
            a = i * TAU / n + v * 3.2
            rr = r * (0.25 + 0.75 * math.sin(min(1, v * 1.6) * math.pi / 2)) * (1 - 0.5 * v)
            c = V(rr * math.cos(a), 0.06 - L * v, rr * math.sin(a))
            wd = V(0, 0.03 * (1 - v * 0.8), 0) + V(-math.sin(a), 0, math.cos(a)) * 0.012 * (1 - v)
            P.append([c - wd, c + wd])
        ms.append(loft(P, False, inside=(0, -L / 2, 0)))
    ms.append(pipe([(0, -L * 0.8, 0), (0, 0.02, 0)], [0.004, 0.022], 4, cap1=(0, 0.1, 0)))
    ms[-1].uv[:, 1] = 1 - ms[-1].uv[:, 1]
    return join(ms)


def K_(**kw):
    """A pose of a figure. Missing channels take their rest values."""
    return {k: (np.asarray(v, float) if np.ndim(v) else float(v)) for k, v in kw.items()}


def mixk(a, b, w):
    if w <= 0:
        return dict(a)
    if w >= 1:
        return dict(b)
    return {k: a[k] + (b[k] - a[k]) * w for k in a}


def addk(a, **kw):
    o = dict(a)
    for k, v in kw.items():
        o[k] = a[k] + (np.asarray(v, float) if np.ndim(v) else v)
    return o


def withk(a, **kw):
    o = dict(a)
    o.update(K_(**kw))
    return o


def seq(t, *ks):
    """Blend through (time, pose[, ease]) keys."""
    if t <= ks[0][0]:
        return dict(ks[0][1])
    for k0, k1 in zip(ks, ks[1:]):
        if t <= k1[0]:
            u = (t - k0[0]) / max(k1[0] - k0[0], 1e-9)
            f = k1[2] if len(k1) > 2 else ease
            return mixk(k0[1], k1[1], f(u))
    return dict(ks[-1][1])


def out3(u):
    return 1 - (1 - u) ** 3


def in2(u):
    return u * u


def hold(t, a, b, c, d):
    """Rises over a..b, holds, falls over c..d."""
    return seg(t, a, b) * (1 - seg(t, c, d))


def arc(u):
    return math.sin(min(1.0, max(0.0, u)) * math.pi)


class Archer(Figure):
    """A bowman. The bow swings about the chest on `aim` = (raise, swing)
    and turns in the hand on `wrist`."""

    def __init__(self, T, crew, i, at, kind="scout", s=1.0, idle="scan", act="rookie", flip=False, lag=0, ph=None, span=None, lean=0, **var):
        super().__init__(T, crew, i, at, kind, s, turn=-55, off=(-0.035, -0.045), flip=flip)
        o = self.o
        o.update(var)
        self.idle, self.act, self.lag, self.span, self.var = idle, act, lag, span, lean
        if ph is not None:
            self.ph = ph
        T.aim(self.at, self.aim)
        self.hip = self.tb((0, 0, 0.14))
        self.bone("body", None, self.hip)
        hc = self.hc = self.off + V(-0.005, 0.01, 0.395)
        self.bone("head", "body", hc - [0, 0, 0.07], hc + [0, 0, 0.08])
        self.legs()
        self.torso()
        self.mantle()
        self.head(hc, look=-14)
        if o["cape"]:
            self.cape(0.17, 0.115)

        # quiver over the right shoulder, or at the hip beside a cape
        self.hipq = bool(o["cape"])
        if self.hipq:
            qa, qb = V(0.09, -0.06, 0.08), V(0.125, 0.0, 0.2)
            self.quiver(qa, qb, 0.03)
            self.reach = self.tb(qb + [0.02, 0.04, 0.05])
        else:
            qa, qb = V(-0.03, -0.08, 0.16), V(0.065, -0.085, 0.31)
            self.quiver(qa, qb, 0.03)
            self.reach = self.tb(qb + [0.05, 0.03, 0.06])

        # bow
        self.G = V(0.06, 0.155, 0.325)
        self.piv = V(0.0, -0.01, 0.3)
        bl = o["bowlen"]
        self.C = rotm(0, o["cant"], 0)       # bow frame -> figure frame
        depth = self.depth = 0.06 if bl < 0.21 else 0.065
        bw = hand_b = self.bone("bow", "body", self.G, self.G + [0, 0.1, 0])
        self.twirls = act == "high"
        par = "bow"
        if self.twirls:
            bw = self.bone("twirl", "bow", self.G); par = "twirl"
        self.d0 = 0.05                        # draw at rest
        self.d1 = 0.145 if bl < 0.21 else 0.155
        self.N0 = self.G + V(0, -depth - self.d0, 0)
        st = self.bone("str", par, self.N0)
        ar = self.bone("arrow", par, self.N0)
        self.flex = 0.3

        ts = np.array([-1, -0.7, -0.38, 0.0, 0.38, 0.7, 1.0])
        rec = kind in ("marksman", "ranger")

        def by(t):
            a = abs(t)
            y = -depth * a ** 1.7
            if rec and a > 0.7:
                y += 0.018 * ((a - 0.7) / 0.3) ** 2
            return y
        self.tipy = by(1.0)
        pts = [V(0, by(t), t * bl) for t in ts]
        rad = [(0.01 + 0.01 * (1 - abs(t)), 0.011 + 0.011 * (1 - abs(t))) for t in ts]
        m = pipe(pts, rad, 3, side=(1, 0, 0), ph=90)
        pal = o["bow"]; trim = rgb(o["trim"]); lea = rgb(o["leather"])
        fancy = kind in ("marksman", "ranger", "bowman")

        def bowp(q, n, uv):
            a = np.abs(q[:, 2]) / bl
            c = ramp3(pal, 0.55 + 0.3 * n[:, 1] + 0.15 * n[:, 2] - 0.2 * a)
            c = over(c, lea * 0.8, 1 - sstep(0.12, 0.16, a))
            if fancy:
                c = over(c, trim, np.maximum(sstep(0.84, 0.88, a), 1 - sstep(0.03, 0.06, np.abs(a - 0.26))))
            return c
        fw = lambda q: self.flex * sstep(0.1, 1.0, np.abs(q[:, 2]) / bl)
        self.put(m, lambda q: {bw: 1 - fw(q), st: fw(q)}, bowp, self.C, self.G)

        nk = self.C.T @ (self.N0 - self.G)
        sm = []
        for sg in (1, -1):
            tp = V(0, self.tipy, sg * bl * 0.97)
            for e in (V(0.006, 0, 0), V(0, 0.006, 0)):
                sm.append(card(tp - e, tp + e, nk + e, nk - e, n=(0.3, 0.5, 0.8)))
        sm = join(sm)
        sw = lambda q: np.where(np.abs(q[:, 2]) > bl * 0.5, self.flex, 1.0)
        self.put(sm, lambda q: {bw: 1 - sw(q), st: sw(q)}, o["string"], self.C, self.G)

        self.AL = o["arrowlen"]
        sh, hd, fl = arrow_mesh(self.AL)
        ao = self.N0 + V(-0.014, 0, 0.006)
        self.put(sh, ar, "#f0cc88", None, ao)
        if o["glow"]:
            g = o["glow"]
            self.put(hd, ar, lambda q, n, uv: ramp3(g, 0.5 + 0.4 * n[:, 2]), None, ao, crew.glow)
        else:
            self.put(hd, ar, tone(o["head"], 0.4), None, ao)
        self.put(fl, ar, tone(o["fletch"], 0.2), None, ao)
        T.fx("muzzle", self.w(self.G + [0, 0.08, 0]), bone=hand_b)
        bw = hand_b
        self.fx = act == "sky"
        if self.fx:
            self.fxat = self.G + V(-0.014, 0.06, 0.006)
            fb = self.bone("fx", None, self.fxat)
            g = o["glow"] or ("#a08010", "#e0b020", "#f0d040")
            self.put(whirl_mesh(), fb, lambda q, n, uv: ramp3(g, 1.0 - uv[:, 1] * 0.8), None, self.fxat, crew.glow)

        SL = self.tb((-0.085, 0.01, 0.285))
        EL = lerp(SL, self.G, 0.5) + V(-0.015, 0, -0.012)
        self.arm(SL, EL, self.G + V(-0.004, -0.005, 0), {self.n("body"): 0.8, bw: 0.2}, {self.n("body"): 0.4, bw: 0.6}, {bw: 1.0})
        SR = self.tb((0.085, 0.0, 0.285))
        self.pole = V(0.7, -0.7, 0.15)
        self.hoff = V(0.012, -0.02, 0)
        self.rig_arm(SR, self.N0 + self.hoff, 0.1, 0.105, self.pole)

        # landmarks for the free hand
        full = self.G + V(0, -depth - self.d1, 0)
        self.P = dict(flick=full + V(0.08, -0.07, 0.05), grab=self.reach, brow=hc + V(0.04, 0.11, 0.06),
                      high=SR + V(0.13, 0.04, 0.16), out=SR + V(0.17, -0.02, 0.04), hip=self.tb((0.13, 0.03, 0.19)))
        self.pop()
        if self.fx:
            self.shot_k = ACTS[act](self, 1.0, 0.0, False)

    # ---- posing
    def rest(self):
        return K_(root=(0, 0, 0), body=(2, 0, 0), shift=(0, 0, 0), head=(0, 0, 0), aim=(-8, 0), push=-0.02,
                  wrist=(4, 6, 0), draw=0.0, hand=self.H, free=0, pole=self.pole, carry=0, arot=(0, 0, 0), ascale=1,
                  cape=4, sway=0, twirl=0, boff=(0, 0, 0), fx=0, fxgo=0, fxspin=0)

    def k(self, base=None, **kw):
        if isinstance(kw.get("hand"), str):
            kw["hand"] = self.P[kw["hand"]]
            kw.setdefault("free", 1.0)
        return withk(self.rest() if base is None else base, **kw)

    def hold(self, g, up, fwd=(0, 1, 0), base=None, **kw):
        """A pose with the grip at g, the upper limb along `up` and the
        arrow along `fwd`."""
        z = norm(up); y = norm(V(fwd) - z * (V(fwd) @ z)); x = np.cross(y, z)
        M = np.stack([x, y, z], 1) @ self.C.T
        return self.k(base, aim=(0, 0), push=0.0, boff=V(g) - self.G, wrist=euler(M), **kw)

    def frame_(self, k):
        Ro = rotm(-k["aim"][0], 0, k["aim"][1])
        Rb = Ro @ rotm(*k["wrist"])
        g = self.piv + Ro @ (self.G - self.piv + V(0, k["push"], 0)) + V(k["boff"])
        return g, Rb, Ro

    def apply(self, p, k):
        self.place_root(p, k)
        g, Rb, Ro = self.frame_(k)
        self.R(p, "bow", Rb); self.M(p, "bow", g - self.G)
        if self.twirls:
            self.R(p, "twirl", axis_angle(self.C[:, 0], k["twirl"]))
        d = k["draw"]
        dd = (self.d1 - self.d0) * d if d >= 0 else (self.d0 + 0.015) * d
        self.M(p, "str", (0, -dd, 0))
        nock = g + Rb @ (self.N0 - self.G + V(0, -dd, 0))
        fr_ = min(1.0, max(0.0, k["free"]))
        tgt = lerp(nock + Rb @ self.hoff, V(k["hand"]), fr_)
        H = self.pose_arm(p, tgt, lerp(Ro @ V(k["pole"]), V(k["pole"]), fr_))
        carry = min(1.0, max(0.0, k["carry"]))
        if carry > 0:
            pos = lerp(nock, H - self.hoff, carry)
            self.M(p, "arrow", Rb.T @ (pos - g) - (self.N0 - self.G))
            self.R(p, "arrow", rotm(*k["arot"]))
        else:
            self.M(p, "arrow", (0, -dd, 0)); self.R(p, "arrow", np.eye(3))
        p.scale(self.n("arrow"), max(TINY, k["ascale"]))
        if self.fx:
            self.place_fx(p, k)

    def place_fx(self, p, k):
        """The effect rides the arrow while it gathers and flies on along
        the line of the shot once loosed."""
        src = self.shot_k if k["fxgo"] > 0 else k
        g, Rb, _ = self.frame_(src)
        tip = g + Rb @ V(-0.014, 0.06, 0.006)
        Rbody = rotm(*src["body"])
        pos = self.hip + V(src["shift"]) + Rbody @ (tip - self.hip)
        R = Rbody @ Rb
        pos = pos + R @ V(0, k["fxgo"], 0)
        self.M(p, "fx", pos - self.fxat)
        self.R(p, "fx", R @ axis_angle((0, 1, 0), k["fxspin"]))
        p.scale(self.n("fx"), max(TINY, k["fx"]))

    def idle_k(self, t):
        return IDLES[self.idle](self, self.when(t))

    def fire_k(self, t, hit, fr):
        return self.timing(ACTS[self.act], t, hit, fr)


def euler(M):
    """(pitch, roll, yaw) of a rotation made by rotm."""
    p = math.asin(max(-1.0, min(1.0, -M[2, 1])))
    r = math.atan2(-M[2, 0], M[2, 2])
    y = math.atan2(-M[0, 1], M[1, 1])
    return np.degrees([p, r, y])


# ---- shared beats
def breathe(f, t, k=None):
    k = f.rest() if k is None else k
    ph = f.ph
    t = getattr(f, "clock", t)
    br = wave(t, ph, 2) - wave(0, ph, 2)
    return addk(k, body=(1.5 * br, 0, 0), shift=(0, 0, 0.006 * br), aim=(2 * br, 0), cape=3 * br, sway=4 * (wave(t, ph + 0.3) - wave(0, ph + 0.3)))


def renock(f, k, u, a=0.3, b=0.55, c=0.85, via=(0.04, 0.0, 0.05)):
    """Over u: hand to the quiver by b, a fresh arrow onto the string by c."""
    frm = V(k["hand"])
    grab = f.P["grab"]
    pole = V(0.8, -0.5, -0.3) if f.hipq else V(0.7, 0.0, 0.7)
    k = dict(k)
    if u < a:
        k["ascale"] = 0.0
        return k
    if u < b:
        w = seg(u, a, b)
        k["hand"] = lerp(frm, grab, w) + V(0.07, 0, 0) * arc(w)
        k["pole"] = lerp(V(k["pole"]), pole, w)
        k["free"] = max(k["free"], w)
        k["ascale"] = 0.0
        k["draw"] = -1.0
        return k
    w = seg(u, b, c)
    k["hand"] = lerp(grab, f.H, w) + V(via) * arc(w)
    k["pole"] = lerp(pole, f.pole, w)
    k["free"] = 1 - seg(u, c - 0.1, c + 0.02)
    k["ascale"] = 0.5 + 0.5 * snap(u, b, b + 0.12)
    cr = 1 - seg(u, c - 0.16, c)
    k["carry"] = cr
    k["arot"] = V((-25 if f.hipq else 25) * cr, 0, 10 * cr)
    k["draw"] = lerp(-1.0, 0.0, seg(u, c - 0.15, c + 0.08))
    return k


def twang(u):
    return -1.0 + 0.6 * abs(bounce(u, 0.0, 0.45, 1.5))


# ---- idles. Each starts and ends at rest.
def idle_scan(f, t):
    """Shades the eyes and sweeps the horizon."""
    k = breathe(f, t)
    e = hold(t, 0.06, 0.24, 0.76, 0.94)
    look = keys(t, (0.2, 0), (0.36, 1), (0.46, 1), (0.64, -1), (0.74, -1), (0.9, 0))
    g = f.k(k, hand="brow", pole=(1, 0.2, 0.3), aim=(-20, 25), push=-0.03, wrist=(10, 10, 0), draw=-0.6)
    g = addk(g, body=(6, 0, 20 * look), head=(-8, 0, 26 * look), shift=(0, 0.01, 0.012))
    return mixk(k, g, e)


def idle_stretch(f, t):
    """Reaches for the sky and leans from side to side."""
    k = breathe(f, t)
    e = hold(t, 0.08, 0.3, 0.72, 0.94)
    lean = wave(lin(t, 0.28, 0.74), 0, 1)
    g = f.hold((-0.13, 0.02, 0.43), (-0.3, 0.15, 1), (0.2, 1, 0), k, hand="high", pole=(1, 0, -0.3), draw=-0.6)
    g = addk(g, body=(-14, 14 * lean, 12), head=(-18, 8 * lean, 0), shift=(0, 0, 0.02), cape=8)
    return mixk(k, g, e)


def idle_quiver(f, t):
    """Pats the quiver, counts the arrows and nods."""
    k = breathe(f, t)
    e = hold(t, 0.08, 0.26, 0.76, 0.94)
    pat = abs(math.sin(lin(t, 0.28, 0.68) * math.pi * 3))
    g = f.k(k, hand=f.P["grab"] + V(0.01, 0.01, 0.05 * pat), free=1, pole=(0.8, -0.5, -0.3) if f.hipq else (0.7, 0.1, 0.7),
            aim=(-16, 20), push=-0.03, draw=-0.6)
    nod = 12 * arc(lin(t, 0.64, 0.82))
    g = addk(g, body=(6 if f.hipq else -5, 8, 10), head=((22 if f.hipq else 4) + nod, 14, -36), shift=(0, 0, -0.012 * pat))
    return mixk(k, g, e)


def idle_test(f, t):
    """Tests the string with a half draw and sights along the arrow."""
    k = breathe(f, t)
    e = hold(t, 0.08, 0.28, 0.72, 0.92)
    pull = 0.6 * hold(t, 0.25, 0.45, 0.62, 0.76)
    g = f.k(k, aim=(6, 14 + 8 * wave(t, 0, 1)), push=0.0, wrist=(0, -12, 0), draw=pull)
    g = addk(g, body=(-4, 0, -14), head=(4, -10, 14), shift=(0, 0, -0.015))
    return mixk(k, g, e)


def idle_eager(f, t):
    """Bounces on the toes and glances about."""
    k = breathe(f, t)
    e = hold(t, 0.05, 0.2, 0.8, 0.95)
    hop = abs(math.sin(lin(t, 0.15, 0.85) * math.pi * 4))
    look = keys(t, (0.1, 0), (0.3, 1), (0.45, 1), (0.6, -1), (0.75, -1), (0.9, 0))
    g = addk(k, root=(0, 0, 0.035 * hop), shift=(0, 0, -0.018 * (1 - hop)), head=(-4, 8 * look, 35 * look), body=(0, 4 * look, 12 * look), aim=(8 * hop, 0))
    return mixk(k, g, e)


def idle_salute(f, t):
    """Hand on hip, lifts the bow and turns it over to inspect it."""
    k = breathe(f, t)
    e = hold(t, 0.08, 0.3, 0.72, 0.92)
    turn = wave(lin(t, 0.3, 0.72), 0, 1)
    g = f.hold((-0.06, 0.13, 0.38), (-0.35, 0.1, 1), (0.8 * turn + 0.3, 1, 0), k, hand="hip", pole=(1, -0.3, 0), draw=-0.6)
    g = addk(g, body=(-6, -6, 12), head=(-6, -12 * turn, 25))
    return mixk(k, g, e)


IDLES = dict(scan=idle_scan, stretch=idle_stretch, quiver=idle_quiver, test=idle_test, eager=idle_eager, salute=idle_salute)


# ---- attacks. w runs 0..1 up to the release, u 0..1 after it.
def act_rookie(f, w, u, loosed):
    """The eager recruit: crouches, springs into the air drawing, looses at
    the top of the jump, lands in a wobble and punches the air."""
    r = f.rest()
    crouch = f.k(body=(20, 0, 12), shift=(0, 0, -0.055), head=(-14, 0, -10), aim=(-22, 0), push=-0.04, wrist=(10, 25, 0))
    full = f.k(root=(0, 0, 0.11), body=(-12, 0, -18), shift=(0, -0.01, 0.0), head=(10, -8, 18), aim=(12, 18), push=0.01, wrist=(0, -14, 0), draw=1)
    if not loosed:
        return seq(w, (0, r), (0.33, crouch), (0.85, full, out3), (1, full))
    kick = f.k(root=(0, -0.03, 0.12), body=(-24, 0, 8), head=(-6, 0, -6), aim=(26, -6), push=0.0, wrist=(-15, 10, 0), draw=-1, hand="flick")
    land = f.k(root=(0, -0.03, 0), body=(18, 10, 6), shift=(0, 0, -0.055), head=(6, 6, 0), aim=(-15, 0), push=-0.03, wrist=(10, 15, 0), draw=-1, hand="out")
    pump = f.k(root=(0, -0.01, 0.03), body=(-10, -10, 20), head=(-16, 0, -15), aim=(5, 25), push=-0.03, wrist=(0, 20, 0), draw=-1, hand="high", pole=(1, 0, -0.3))
    k = seq(u, (0, full), (0.1, kick, out3), (0.27, land, in2), (0.42, pump, out3), (0.52, pump), (0.9, r))
    k["draw"] = twang(u)
    return renock(f, k, u, 0.52, 0.66, 0.88)


def act_low(f, w, u, loosed):
    """Drops into a deep lunge and shoots with the bow laid flat, sweeps
    through and springs back up rolling the bow upright."""
    r = f.rest()
    pre = f.k(body=(-10, 0, 12), shift=(0, 0, 0.02), aim=(12, 0), wrist=(0, 15, 0))
    full = f.k(root=(0.02, 0.02, 0), body=(18, 10, -22), shift=(0, 0, -0.06), head=(-14, -6, 22), aim=(18, 22), push=0.0, wrist=(0, 58, 0), draw=1)
    if not loosed:
        return seq(w, (0, r), (0.25, pre), (0.82, full, out3), (1, full))
    kick = f.k(root=(0.02, -0.01, 0), body=(6, 14, 8), shift=(0, 0, -0.055), head=(-4, 0, -8), aim=(10, -22), push=-0.01, wrist=(0, 60, 0), draw=-1, hand="flick")
    rise = f.k(root=(0, 0, 0.06), body=(-12, -8, 0), head=(-12, 0, 0), aim=(18, 10), push=-0.02, wrist=(0, -35, 0), draw=-1, hand="out")
    k = seq(u, (0, full), (0.12, kick, out3), (0.25, kick), (0.45, rise, out3), (0.9, r))
    k["draw"] = twang(u)
    return renock(f, k, u, 0.45, 0.62, 0.88)


def act_high(f, w, u, loosed):
    """The show-off: rears up and leans out for a plunging shot, is kicked
    back on the heels and twirls the bow overhead."""
    r = f.rest()
    pre = f.k(body=(-16, 0, 10), shift=(0, -0.01, -0.035), aim=(22, 0), push=-0.03, head=(6, 0, 0))
    full = f.k(root=(-0.01, 0.02, 0.04), body=(16, -12, -18), shift=(0, 0.01, 0.02), head=(4, 6, 18), aim=(0, 18), push=0.01, wrist=(0, -34, 0), draw=1)
    if not loosed:
        return seq(w, (0, r), (0.3, pre), (0.82, full, out3), (1, full))
    kick = f.k(root=(0, -0.03, 0.06), body=(-22, -8, 10), head=(-10, 0, -8), aim=(30, 0), push=-0.01, wrist=(-10, 0, 0), draw=-1, hand="flick")
    mid = f.hold((-0.15, 0.07, 0.36), (0, 0, 1), (0, 1, 0), body=(-6, 6, 6), head=(-8, 0, 18), draw=-1, hand="out")
    k = seq(u, (0, full), (0.1, kick, out3), (0.3, mid), (0.68, mid), (0.92, r))
    k["draw"] = twang(u)
    k = renock(f, k, u, 0.45, 0.64, 0.9)
    # one full turn of the bow in the hand
    k["twirl"] = 360 * lin(u, 0.15, 0.72) % 360
    return k


def act_captain(f, w, u, loosed):
    """Thrusts a fist up to call the volley, then draws with the rank."""
    r = f.rest()
    call = f.k(body=(-14, -8, 22), shift=(0, 0, 0.02), head=(-18, 0, -18), aim=(-12, 25), push=-0.03, draw=-0.6, hand="high", pole=(1, 0, -0.3),
               carry=1, arot=(-75, 0, 0))
    full = volley_full(f)
    if not loosed:
        return seq(w, (0, r), (0.2, call, out3), (0.4, call), (0.88, full, out3), (1, full))
    return volley_after(f, full, u, 0.08)


def act_rank(f, w, u, loosed):
    """Stamps into stance at the call and draws skyward in step."""
    r = f.rest()
    plant = f.k(body=(12, 0, -6), shift=(0, 0, -0.055), head=(-14, 0, 6), aim=(-6, 6), push=-0.04, wrist=(0, 10, 0), draw=0.1)
    full = volley_full(f)
    if not loosed:
        return seq(w, (0, r), (0.33, plant, out3), (0.86, full, out3), (1, full))
    return volley_after(f, full, u, 0.06)


def volley_full(f):
    return f.k(body=(-12, 0, -18), shift=(0, -0.01, -0.03), head=(4, -8, 18), aim=(16, 18), push=0.01, wrist=(0, -18, 0), draw=1)


def volley_after(f, full, u, hop):
    """The whole rank recoils and hoists its bows overhead in triumph."""
    r = f.rest()
    kick = f.k(body=(-6, 0, 6), shift=(0, -0.02, -0.03), head=(-6, 0, -6), aim=(28, -6), push=0.0, wrist=(-15, 0, 0), draw=-1, hand="flick")
    cheer = f.hold((-0.15, 0.05, 0.44), (-0.3, 0.1, 1), (0.3, 1, 0.1), root=(0, 0, hop), body=(-10, 0, 25), head=(-18, 0, -20), draw=-1, hand="high", pole=(1, 0, -0.3))
    k = seq(u, (0, full), (0.1, kick, out3), (0.3, cheer, out3), (0.45, cheer), (0.9, r))
    k["draw"] = twang(u)
    return renock(f, k, u, 0.48, 0.64, 0.88)


def act_sky(f, w, u, loosed):
    """Sinks low, rears far back to aim steeply at the sky while the wind
    gathers on the arrow, looses and is driven down by the recoil."""
    r = f.rest()
    v = f.var
    sink = f.k(body=(22, 0, 14), shift=(0, 0, -0.06), head=(-18, 0, -12), aim=(6, 12), push=-0.05, wrist=(0, 50, 0), cape=12)
    full = f.k(body=(-26, v * 8, -16), shift=(0, -0.02, -0.04), head=(-14, -6, 16), aim=(30, 16 + v * 8), push=0.0, wrist=(0, -20 + v * 10, 0), draw=1, cape=14)
    if not loosed:
        d = 0.06 * abs(v)
        k = seq(w, (0, r), (0.22 + d, sink), (0.78 + d, full, out3), (1, full))
        tr = seg(w, 0.6, 0.85) * (1 - seg(w, 0.88, 1.0))
        k = addk(k, aim=(3 * math.sin(w * 40) * tr, 0), shift=(0, 0, 0.008 * math.sin(w * 33) * tr), cape=10 * tr)
        k["fx"] = 0.75 * seg(w, 0.35, 0.9)
        k["fxspin"] = 400 * w
        return k
    kick = f.k(root=(0, -0.02, 0), body=(-16, v * 6, 8), shift=(0, -0.02, -0.06), head=(-26, 0, -8), aim=(40, -6), push=-0.01, wrist=(-15, 10, 0), draw=-1, hand="flick", cape=34, sway=10)
    watch = f.k(root=(0, -0.01, 0), body=(-10, 0, 6), shift=(0, 0, -0.02), head=(-28, 0, -6), aim=(18, 5), push=-0.02, wrist=(0, 20, 0), draw=-1, hand="out", cape=24, sway=-10)
    k = seq(u, (0, full), (0.1, kick, out3), (0.3, watch), (0.45, watch), (0.92, r))
    k["draw"] = twang(u)
    k = renock(f, k, u, 0.45, 0.64, 0.9)
    k["fx"] = 1.6 * (1 - fall(u, 0.05, 0.45)) if u < 0.45 else 0.0
    k["fxgo"] = 0.05 + 0.6 * out3(lin(u, 0, 0.45))
    k["fxspin"] = 400 + 500 * u
    return k


ACTS = dict(rookie=act_rookie, low=act_low, high=act_high, captain=act_captain, rank=act_rank, sky=act_sky)


VENOM = ("#1e5a06", "#3c940c", "#6cc414", "#a8e030")


def venom(q, n, uv):
    return ramp3(VENOM, 0.55 + 0.3 * n[:, 2] + (noise(q, 60, 2) - 0.5) * 0.4)


class Hunter(Figure):
    """Crossbow hunter. `act` is crank (winds a crank on the stock) or dip.
    The dipper stands beside a cauldron, `vat` = (x, y, height, radius) of
    its surface in the figure's frame, and circles it on the aim bone, so
    that the venom is always within reach of a fresh bolt."""

    def __init__(self, T, crew, i, at, kind="hunter", s=1.0, idle="scan", act="crank", flip=False, lag=0, ph=None, span=None,
                 vat=(0.26, 0.06, 0.22, 0.15), **var):
        super().__init__(T, crew, i, at, kind, s, turn=-30 if act == "crank" else -15, off=(-0.02, -0.05) if act == "crank" else (0.0, -0.04), flip=flip)
        o = self.o
        o.update(var)
        self.idle, self.act, self.lag, self.span = idle, act, lag, span
        if ph is not None:
            self.ph = ph
        T.aim(self.w((vat[0], vat[1], 0)) if act == "dip" else self.at, self.aim)
        self.hip = self.tb((0, 0, 0.14))
        self.bone("body", None, self.hip)
        hc = self.hc = self.off + V(0.0, 0.012, 0.395)
        self.bone("head", "body", hc - [0, 0, 0.07], hc + [0, 0, 0.08])
        self.legs(0.055, 0.03)
        self.torso(hem=0.09, flare=0.1)
        self.mantle(0.118)
        self.head(hc, look=-8)
        self.cape(0.17, 0.11)
        # bone spurs on the shoulders
        for sd in (-1, 1):
            b0 = V(sd * 0.085, -0.01, 0.3)
            self.putb(horn([b0, b0 + V(sd * 0.04, -0.01, 0.03), b0 + V(sd * 0.05, -0.02, 0.08)], 0.02, 4, 3), self.n("body"), tone("#d8ccb0", 0.3))

        if act == "dip":
            qa, qb = V(-0.06, -0.1, 0.14), V(0.06, -0.11, 0.27)
        else:
            qa, qb = V(0.07, -0.08, 0.1), V(0.12, -0.03, 0.21)
        self.quiver(qa, qb, 0.028)

        self.G = V(0.05, 0.03, 0.28) if act == "crank" else V(0.0, 0.02, 0.3)
        self.piv = V(0.02, -0.05, 0.27)
        bw = self.bone("bow", "body", self.G, self.G + [0, 0.1, 0])
        self.cock, self.loose = 0.0, 0.12
        self.N0 = self.G + V(0, self.cock, 0.034)
        st = self.bone("str", "bow", self.N0)
        ar = self.bone("arrow", "bow", self.N0)
        wood = ("#3a2010", "#8a5428", "#c89050")
        steel = ("#5a4a30", "#b09a68", "#f0e0b0")
        stock = pipe([(0, -0.1, -0.03), (0, -0.03, 0.0), (0, 0.18, 0.0)], [(0.024, 0.04), (0.03, 0.03), (0.026, 0.024)], 4, ph=45, cap0=True, cap1=True, flat=True)
        self.put(stock, bw, lambda q, n, uv: over(ramp3(wood, 0.55 + 0.35 * n[:, 2] + 0.1 * np.sin(q[:, 1] * 120)), "#c8a860",
                                                  (np.abs(q[:, 1] - 0.1) < 0.012).astype(float)), None, self.G)
        span_, py = (0.165, 0.155) if act == "crank" else (0.13, 0.14)
        ts = np.array([-1, -0.65, -0.25, 0.25, 0.65, 1.0])
        pts = [V(t * span_, py - 0.065 * abs(t) ** 1.6 + (0.02 if abs(t) > 0.9 else 0), 0.005) for t in ts]
        prod = pipe(pts, [(0.014 + 0.012 * (1 - abs(t)), 0.014 + 0.014 * (1 - abs(t))) for t in ts], 3, side=(0, 0, 1), ph=90)
        self.flex = 0.25
        fw = lambda q: self.flex * sstep(0.2, 1.0, np.abs(q[:, 0]) / span_)
        self.put(prod, lambda q: {bw: 1 - fw(q), st: fw(q)}, lambda q, n, uv: ramp3(steel, 0.6 + 0.35 * n[:, 2] - 0.3 * (np.abs(q[:, 0]) < 0.04)), None, self.G)
        nk = V(0, self.cock, 0.03)
        sm = []
        for sg in (1, -1):
            tp = V(sg * span_ * 0.97, pts[-1][1], 0.008)
            for e in (V(0, 0, 0.007), V(0, 0.007, 0)):
                sm.append(card(tp - e, tp + e, nk + e, nk - e, n=(0, 0.3, 1)))
        sm = join(sm)
        sw = lambda q: np.where(np.abs(q[:, 0]) > span_ * 0.5, self.flex, 1.0)
        self.put(sm, lambda q: {bw: 1 - sw(q), st: sw(q)}, "#d8e8a0", None, self.G)
        self.AL = 0.22
        sh, hd, fl = arrow_mesh(self.AL, 0.013, 0.085, 0.05)
        self.put(sh, ar, "#d8b080", None, self.N0)
        self.put(fl, ar, tone(o["fletch"], 0.2), None, self.N0)
        self.put(hd, ar, venom, None, self.N0, crew.glow)
        T.fx("muzzle", self.w(self.G + [0, 0.22, 0.03]), bone=bw)

        # windlass crank lying flat on the right of the stock, so that its
        # turning reads from above
        self.cr = V(0.08, 0.0, 0.0)
        self.crr = 0.085
        if act == "crank":
            cb = self.bone("crank", "bow", self.G + self.cr)
            c0 = self.G + self.cr
            self.put(pipe([(0.0, 0.0, -0.01), (0.08, 0.0, -0.01)], 0.018, 3), bw, "#5a5c68", None, self.G)
            wheel = turned([(0.08, -0.025), (0.08, 0.005)], 8, cap1=(0, 0, 0.015), flat=True)
            wheel.v[:, :2] *= np.where((np.round(np.arctan2(wheel.v[:, 1], wheel.v[:, 0]) / (TAU / 8)) % 2 == 0)[:, None], 1.15, 0.8)
            self.put(wheel, cb, lambda q, n, uv: ramp3(("#3a3c48", "#7a7e8c", "#c0c4d0"), 0.45 + 0.3 * n[:, 2] + 0.35 * (q[:, 0] > 0.0)), None, c0)
            arm_ = pipe([(0, 0, 0.02), (self.crr, 0, 0.02), (self.crr, 0, 0.07)], 0.024, 3, side=(0, 1, 0), cap1=(self.crr, 0, 0.09))
            self.put(arm_, cb, tone("#f0b030", 0.4), None, c0)

        # where the bolt meets the venom, and the splash it throws up
        self.vat = None
        if act == "dip":
            cc = V(vat[0], vat[1], 0)
            self.vat = cc - norm(cc - V(0.05, -0.05, 0)) * vat[3] * 0.45 + V(0, 0, vat[2])
            fb = self.bone("fx", None, self.vat)
            self.put(splash_mesh(0.08, 0.11, 5, 3), fb, lambda q, n, uv: ramp3(VENOM, 0.95 - q[:, 2] * 5), None, self.vat, crew.glow)

        SL = self.tb((-0.085, 0.0, 0.285))
        HL = self.G + V(-0.005, 0.09, -0.03)
        EL = lerp(SL, HL, 0.5) + V(-0.03, 0, -0.04)
        self.arm(SL, EL, HL, {self.n("body"): 0.8, bw: 0.2}, {self.n("body"): 0.4, bw: 0.6}, {bw: 1.0})
        SR = self.tb((0.085, 0.0, 0.285))
        self.pole = V(0.8, -0.4, -0.5)
        self.hoff = V(0.012, -0.03, -0.025)
        l1, l2 = (0.105, 0.11) if act == "crank" else (0.115, 0.12)
        self.rig_arm(SR, self.G + self.hoff, l1, l2, self.pole)
        self.P = dict(brow=hc + V(0.04, 0.11, 0.06))
        self.pop()

    def rest(self):
        return K_(root=(0, 0, 0), body=(3, 0, 0), shift=(0, 0, 0), head=(0, 0, 0), aim=(-6 if self.act == "crank" else 2, 0), push=0.0, lift=0.0,
                  wrist=(-2, 0, 0), boff=(0, 0, 0), loose=0, onstr=0, oncrank=0, crank=0, hand=self.H, free=0, pole=self.pole, carry=0,
                  adir=(0, 1, 0), ascale=1, cape=4, sway=0, fx=0, world=0)

    k = Archer.k

    def frame_(self, k):
        Ro = rotm(-k["aim"][0], 0, k["aim"][1])
        Rb = Ro @ rotm(*k["wrist"])
        g = self.piv + Ro @ (self.G - self.piv + V(0, k["push"], 0)) + V(0, 0, k["lift"]) + V(k["boff"])
        return g, Rb

    def apply(self, p, k):
        self.place_root(p, k)
        g, Rb = self.frame_(k)
        self.R(p, "bow", Rb); self.M(p, "bow", g - self.G)
        dd = (self.loose - self.cock) * k["loose"]
        self.M(p, "str", (0, dd, 0))
        W = lambda q: g + Rb @ V(q)
        tgt = W(self.hoff)
        tgt = lerp(tgt, W((0.0, self.cock + dd, 0.05)), min(1, max(0, k["onstr"])))
        if self.act == "crank":
            Rc = rotm(0, 0, k["crank"])
            self.R(p, "crank", Rc)
            tgt = lerp(tgt, W(self.cr + Rc @ V(self.crr, 0, 0.07)), min(1, max(0, k["oncrank"])))
        Rbody = rotm(*k["body"])
        # `world` pins the hand and the bolt to the ground frame
        wl = min(1.0, max(0.0, k["world"]))
        hand = V(k["hand"])
        if wl > 0:
            hand = lerp(hand, self.hip + Rbody.T @ (hand - self.hip - V(k["shift"]) - V(k["root"])), wl)
        tgt = lerp(tgt, hand, min(1, max(0, k["free"])))
        H = self.pose_arm(p, tgt, k["pole"])
        carry = min(1.0, max(0.0, k["carry"]))
        rest = self.N0 - self.G
        if carry > 0:
            d = norm(k["adir"])
            d = norm(lerp(d, Rbody.T @ d, wl))
            dl = norm(lerp(V(0, 1, 0), Rb.T @ d, carry))
            Ra = between((0, 1, 0), dl)
            pos = lerp(W(rest), H - d * 0.06, carry)
            self.M(p, "arrow", Rb.T @ (pos - g) - rest)
            self.R(p, "arrow", Ra)
        else:
            self.M(p, "arrow", (0, 0, 0)); self.R(p, "arrow", np.eye(3))
        p.scale(self.n("arrow"), max(TINY, k["ascale"]))
        if self.vat is not None:
            p.scale(self.n("fx"), max(TINY, k["fx"]))

    def idle_k(self, t):
        return HIDLES[self.idle](self, self.when(t))

    def fire_k(self, t, hit, fr):
        return self.timing(HACTS[self.act], t, hit, fr)


def splash_mesh(r, h, n=6, drops=4):
    """A crown of liquid thrown up from the origin."""
    a = np.arange(n * 2) * TAU / (n * 2)
    ring_ = lambda rr, z: np.stack([rr * np.cos(a), rr * np.sin(a), np.full(len(a), z)], 1)
    top = ring_(r, h)
    top[1::2, :2] *= 0.8; top[1::2, 2] *= 0.5
    ms = [loft([ring_(r * 0.4, -0.01), ring_(r * 0.65, h * 0.4), top], True)]
    for i in range(drops):
        b = i * TAU / drops + 0.4
        ms.append(blob((r * 1.05 * math.cos(b), r * 1.05 * math.sin(b), h * (1.25 + 0.3 * (i % 2))), r * 0.2, 4, 1))
    return join(ms)


def hidle_scan(f, t):
    """Hunches and sweeps the field from under a shading hand."""
    k = breathe(f, t)
    e = hold(t, 0.08, 0.26, 0.74, 0.92)
    look = keys(t, (0.2, 0), (0.38, -1), (0.48, -1), (0.64, 1), (0.72, 1), (0.88, 0))
    g = f.k(k, hand="brow", pole=(1, 0.2, 0.3), aim=(-14, 10), lift=-0.02)
    g = addk(g, body=(8, 0, 18 * look), head=(-8, 0, 24 * look), shift=(0, 0, -0.02))
    return mixk(k, g, e)


def dipdir(f, k=0.45):
    o = norm((f.vat - f.S) * [1, 1, 0])
    return norm(o * k + V(0, 0, -1))


def hidle_admire(f, t):
    """Lifts the bolt off the stock, stirs the cauldron with it and
    admires the dripping point."""
    k = breathe(f, t)
    a = lin(t, 0.2, 0.55) * TAU * 2
    down = dipdir(f)
    stir = f.k(k, hand=f.vat - down * 0.14 + V(0.02 * math.cos(a), 0.02 * math.sin(a), 0), free=1, pole=(0.5, -0.6, 0.6), aim=(12, 30), lift=0.03,
               carry=1, adir=down, world=1)
    stir = addk(stir, body=(6, 8, -20), head=(20, 6, -35), shift=(0.01, 0, -0.01))
    s = wave(lin(t, 0.6, 0.85), 0, 1)
    look = f.k(k, hand=f.hc + V(0.13, 0.1, -0.1), free=1, pole=(1, -0.2, -0.4), aim=(4, 20), lift=0.01, carry=1, adir=(-0.3 + 0.25 * s, 0.5, 1))
    look = addk(look, body=(-4, 4, -6), head=(-8, 14 * s, -28))
    mid = mixk(stir, look, 0.5); mid["adir"] = V(0.3, 1, 0)
    return seq(t, (0.05, k), (0.22, stir), (0.52, stir), (0.59, mid), (0.66, look), (0.8, look), (0.96, k))


HIDLES = dict(scan=hidle_scan, admire=hidle_admire)


def hact_crank(f, w, u, loosed):
    """Braces low, looses, is thrown back by the recoil, then winds the
    crank furiously and slaps in a bolt."""
    r = f.rest()
    pre = f.k(body=(-10, 0, 10), aim=(18, 0), lift=0.02, shift=(0, 0, 0.01))
    full = f.k(root=(0, 0.01, 0), body=(12, 0, -12), shift=(0, 0.0, -0.05), head=(0, -10, 12), aim=(12, 12), push=0.0, lift=0.04, wrist=(0, 0, 0))
    if not loosed:
        return seq(w, (0, r), (0.3, pre), (0.85, full, out3), (1, full))
    kick = f.k(root=(0, -0.04, 0.06), body=(-24, 0, 8), head=(-10, 0, -6), aim=(40, -6), push=-0.04, lift=0.03, loose=1, cape=30)
    wind = f.k(root=(0, -0.02, 0), body=(-4, -8, 0), shift=(0, 0, -0.035), head=(8, 0, -10), aim=(0, 0), boff=(-0.07, 0.06, -0.06), wrist=(-15, 0, 35), loose=1, oncrank=1, cape=10, pole=(1, -0.6, 0.2))
    slap = f.k(body=(8, 0, 0), shift=(0, 0, -0.025), head=(10, 0, 0), aim=(-4, 8), onstr=1)
    k = seq(u, (0, full), (0.07, kick, out3), (0.22, wind), (0.7, wind), (0.82, slap), (0.96, r))
    c = lin(u, 0.22, 0.7)
    k["loose"] = 1 - c
    k["crank"] = (720 * c) % 360
    k["shift"] = V(k["shift"]) + V(0.012 * math.cos(c * TAU * 2) * min(1, arc(c) * 3), 0, 0.02 * math.sin(c * TAU * 2))
    k["body"] = V(k["body"]) + V(7 * math.sin(c * TAU * 2), 6 * math.cos(c * TAU * 2) * min(1, arc(c) * 3), 0)
    k["ascale"] = snap(u, 0.7, 0.78) * (1 + 0.3 * (1 - seg(u, 0.76, 0.86)))
    if u > 0.7:
        k["carry"] = 1 - seg(u, 0.72, 0.83)
        k["adir"] = V(0, 1, 0.8)
    return k


def hact_dip(f, w, u, loosed):
    """Sights from the hip with a swagger, is rocked by the kick, hauls the
    string, plunges a fresh bolt into the cauldron, shows it off and loads."""
    r = f.rest()
    pre = f.k(body=(8, 0, 12), shift=(0, 0, -0.035), aim=(8, 5), wrist=(0, -20, 0))
    full = f.k(body=(-8, -6, -14), shift=(0, 0, -0.02), head=(8, 8, 14), aim=(-6, 14), push=0.0, lift=0.02, wrist=(0, 28, 0))
    if not loosed:
        return seq(w, (0, r), (0.3, pre), (0.85, full, out3), (1, full))
    kick = f.k(root=(0, -0.02, 0.04), body=(-18, -4, 12), head=(-8, 0, -10), aim=(35, 5), push=-0.03, wrist=(0, 30, 0), loose=1, cape=24)
    haul = f.k(body=(10, 0, 0), shift=(0, 0, -0.03), head=(14, 0, 0), aim=(6, 15), lift=0.01, loose=1, onstr=1)
    down = dipdir(f)
    over_ = f.k(body=(2, 6, -22), shift=(0.01, 0, 0.0), head=(18, 8, -40), aim=(25, 30), lift=0.03, hand=f.vat - down * 0.27, free=1,
                pole=(0.3, -0.8, 0.5), carry=1, adir=down, world=1)
    dip = withk(over_, hand=f.vat - down * 0.13, shift=(0.02, 0, -0.03), body=(8, 10, -22))
    up = f.k(body=(-8, 2, -8), head=(-14, 0, -25), aim=(6, 20), hand=f.hc + V(0.15, 0.06, -0.03), free=1, pole=(1, -0.3, -0.2), carry=1, adir=(0.2, 0.4, 1))
    mid = mixk(dip, up, 0.5); mid["adir"] = V(0.3, 1, 0)
    load = f.k(body=(6, 0, 0), head=(10, 0, 0), aim=(4, 8), onstr=1)
    k = seq(u, (0, full), (0.07, kick, out3), (0.18, haul), (0.26, withk(haul, loose=0)), (0.36, over_), (0.44, dip, in2), (0.52, dip),
            (0.59, mid), (0.66, up), (0.72, up), (0.86, load), (0.96, r))
    if u < 0.18:
        k["loose"] = 1.0
    k["ascale"] = snap(u, 0.26, 0.34) * (1 + 0.3 * (1 - seg(u, 0.72, 0.86)))
    k["fx"] = (1.3 * snap(u, 0.4, 0.47) * (1 - fall(u, 0.5, 0.72))) if 0.4 < u < 0.72 else 0.0
    return k


HACTS = dict(crank=hact_crank, dip=hact_dip)


class Crew:
    """All the figures of one tower."""

    def __init__(self, T):
        self.T = T
        self.skin = Skin()
        self.glow = Skin(gloss=0.2, glow=0.8, texel=1.0, ao=0.0)
        self.figs = []

    def add(self, cls, at, kind, **kw):
        f = cls(self.T, self, len(self.figs), at, kind, **kw)
        self.figs.append(f)
        return f

    def done(self, frames=14, at=6, cues=None, extra=None):
        """frames at 24 per second; the shot leaves on frame `at`. cues maps
        a name to ("w", x) in the windup or ("u", x) in the recovery.
        extra(pose, w, u, t) moves other parts with the shot."""
        T = self.T
        self.skin.emit(T); self.glow.emit(T)
        dur, hit, fr = frames / 24, at / frames, 1 / frames
        moves = list(T.moves)

        def idle(p, t):
            for f in self.figs:
                f.apply(p, f.idle_k(t))

        def moved(t):
            q = Pose(T)
            for m in moves:
                m(q, 0.0)
            q0 = q.copy()
            extra(q, lin(t, 0, hit), lin(t, hit, 1), t)
            return q, (np.abs(q.R - q0.R).max((1, 2)) > 0) | (np.abs(q.T - q0.T).max(1) > 0) | (q.S != q0.S)
        touched = []

        def shoot(p, t):
            if extra:
                # parts the shot moves start from their idle pose at t = 0
                if not touched:
                    ch = np.zeros(len(T.bones), bool)
                    for x in np.linspace(0, 1, frames * 2 + 1):
                        ch |= moved(x)[1]
                    touched.append(ch)
                ch = touched[0]
                q = moved(t)[0]
                p.R[ch], p.T[ch], p.S[ch] = q.R[ch], q.T[ch], q.S[ch]
            for f in self.figs:
                f.apply(p, f.fire_k(t, hit, fr))
                f.mark(p)
        T.add_move(idle)
        out = {}
        for name, (ph, x) in (cues or {}).items():
            out[name] = round(x * hit if ph == "w" else hit + x * (1 - hit), 3)
        T.fire(dur, round(hit, 4), shoot, idle=False, cues=dict(sorted(out.items(), key=lambda kv: kv[1])))
        return hit


# ---------------------------------------------------------------- shared architecture
STONE = dict(base="#a09488", warm="#b8a088", cool="#8a8aa0", dark="#403c54", light="#ecdcc4", mortar="#4a4454")
OAK = ("#3c2412", "#6c4222", "#9a6634", "#bc8648", "#d8a868")
ROOF = ("#10206a", "#1e3ca8", "#2e5ad4", "#4c80ec", "#86b0fa")


class Kit:
    """The batches every archer tower draws from."""

    def __init__(self, T, stone=STONE, wood=OAK, tone=0.52, seed=1):
        self.T = T
        self.pal, self.wood = stone, wood
        self.st = Batch(sc.stone_painter(stone), seed=seed + 2, ao=0.8)
        self.wd = Batch(sc.wood_painter(wood, tone=tone), seed=seed + 3, ao=0.7)
        self.gd = sc.gold(texel=1.2)
        self.ir = sc.iron(texel=0.8)
        self.rope = Batch(sc.rope_painter(("#5a4024", "#8a6a40", "#b08c58", "#ccaa70", "#e0c48c"), 0.03), texel=0.8, ao=0.5)
        self.dark = []
        self.more = []
        self.post = []

    def surf(self, mesh, fn, post=(), **kw):
        return surface(self.T, mesh, fn, list(post) + self.post, **kw)

    def emit(self):
        if self.dark:
            surface(self.T, join(self.dark), lambda t: col("#1c1820", len(t.x)), texel=0.3, ao=0)
        for b in [self.st, self.wd, self.gd, self.ir, self.rope] + self.more:
            b.post += self.post
            b.emit(self.T)


def shell(K, prof, C, R, seg=20, c=(0, 0), post=(), gap=0.006, bev=0.02, **kw):
    """A round wall of painted masonry. Separate calls stay separate chunks."""
    pal = K.pal
    return K.surf(sc.revolve(prof, seg, c=(c[0], c[1], 0)), lambda t: sc.masonry(C, sc.round_s(t, c, R), t.z, t.p, pal, gap=gap, bev=bev),
                  post, ao=kw.pop("ao", 0.7), **kw)


def deck(K, c, r, z, seg=16, r0=0.0, tone=0.6, width=0.09, turn=20, texel=0.8, post=()):
    m = sc.revolve([(r, z), (r0, z)], seg, c=(c[0], c[1], 0)) if r0 else sc.disc((c[0], c[1], z), r, seg)
    a = math.radians(turn); ca, sa = math.cos(a), math.sin(a)
    pal = K.wood
    return K.surf(m, lambda t: sc.planks(t.x * ca - t.y * sa, t.x * sa + t.y * ca, t.p, width, pal, tone, length=0.7, seed=2), post, texel=texel, ao=0.7)


def beamring(batch, c, r, z, w, h, seg=16, tone=0.0, a0=0.0, arc=360.0, under=True, inner=False):
    """A cheaper bent beam than hoop: r is the outer radius."""
    b = min(w, h) * 0.25
    prof = ([(r - w, z - h / 2)] if under else []) + [(r, z - h / 2), (r, z + h / 2 - b), (r - b, z + h / 2), (r - w, z + h / 2)]
    if inner:
        prof.append((r - w, z - h / 2))
    m = sc.revolve(prof, seg, a0, arc, c=(c[0], c[1], 0), hard=30)
    return batch.add(m, None, (c[0], c[1], z), h=(r, r, h / 2), k=(tone, 1), world=True)


def post_(batch, x, y, z0, z1, w, tone=0.0, cheap=False, M=None, cap=True):
    """An upright squared post with a chamfered top."""
    m = sc.prism(sc.rect(w, w), z1 - z0, 0.0 if cheap else w * 0.18, front=cap, taper=w * 0.12 if cheap else 0.0)
    return batch.add(m, M, (x, y, z0), k=(tone,))


def lash(batch, p, r, h=0.04, seg=6, axis=(0, 0, 1)):
    """A band of rope around a post."""
    m = sc.revolve([(r * 0.92, -h / 2), (r * 1.08, 0), (r * 0.92, h / 2)], seg, hard=80)
    batch.add(m, frame(axis), p)


def shakes(s, v, P, pal=OAK, width=0.11, row=0.16, tone=0.5, seed=0):
    """Painted wooden shakes or slates on a flat slope. s across, v up the slope."""
    j = np.floor(v / row); fv = v / row - j
    u = s / width + 0.5 * (j % 2) + hsh(j, seed + 1.0) * 0.3
    i = np.floor(u); fu = u - i
    r = hsh(i, j, seed + 0.5)
    g = sc.woodgrain(fu * width, v, r, 1.2)
    val = tone + (r - 0.5) * 0.3 + g * 0.12 + 0.18 * (1 - fv) - 0.08 - 0.3 * sstep(0.55, 1.0, fv)
    val = val + 0.2 * (1 - sstep(0.0, 0.1, fv))
    c = ramp3(pal, val)
    e = (0.5 - np.abs(fu - 0.5)) * width
    c = over(c, rgb(pal[0]) * 0.6, 1 - sstep(0.002, 0.007, e))
    return over(c, rgb(pal[0]) * 0.6, (1 - sstep(0.0, 0.04, fv)) * 0.7)


def slope_roof(K, o, ex, ey, rows=3, thick=0.04, pal=None, width=0.11, tone=0.5, step=0.02, seed=0, texel=1.0, under=0.3, nu=1):
    """A flat roof slope of overlapping courses. o is the eave corner, ex
    runs along the eave and ey up the slope."""
    o, ex, ey = V(o), V(ex), V(ey)
    pal = pal or K.wood
    N = norm(np.cross(ex, ey))
    if N[2] < 0:
        o, ex = o + ex, -ex; N = -N
    L, W = np.linalg.norm(ey), np.linalg.norm(ex)
    G = Faces()
    for i in range(rows):
        a, b = i / rows, (i + 1) / rows
        A, B = o + ey * a + N * step, o + ey * b
        D = o + ey * a - (N * thick if i == 0 else 0)
        for k in range(nu):
            p, q = ex * k / nu, ex * (k + 1) / nu
            s0, s1 = W * k / nu, W * (k + 1) / nu
            G.poly([A + p, A + q, B + q, B + p], None, [(s0, a * L), (s1, a * L), (s1, b * L), (s0, b * L)])
            G.poly([D + p, D + q, A + q, A + p], None, [(s0, -1), (s1, -1), (s1, -1), (s0, -1)])
    # gable edges
    for p, sg in ((ex * 0, -1), (ex, 1)):
        Q = [o + p - N * thick, o + p + ey - N * thick, o + p + ey, o + p + N * step]
        G.poly(Q if sg > 0 else Q[::-1], norm(ex) * sg, [(0, -1)] * 4)
    K.surf(G.mesh(), lambda t: np.where((t.v < -0.5)[:, None], ramp3(pal, 0.25 + 0.1 * noise(t.p, 30, 1)), shakes(t.u, t.v, t.p, pal, width, L / rows, tone, seed)), texel=texel, ao=0.6)
    K.surf(sc.panel(o - N * thick, ey, ex), lambda t: sc.planks(t.v, t.u, t.p, 0.1, K.wood, under), texel=0.4)


def pennant(T, name, p, d, L=0.3, H=0.13, cloth=sc.CLOTH, trim=sc.TRIM, ph=0.0, amp=1.0):
    """A swallow tailed pennant streaming from a pole at p along d."""
    p, d = V(p), norm(V(d[0], d[1], 0))
    X = np.cross(UP, d)
    names = T.chain(name, "root", [p, p + d * L * 0.5, p + d * L])
    nu = 5
    G = Faces()

    def at(u, v):
        hh = H * (1 - 0.55 * u)
        notch = 0.22 * (1 - abs(v)) * u ** 3
        return p + d * (L * (u - notch)) + UP * (v * hh / 2 - 0.03 * u * u) + X * 0.015 * math.sin(u * 7) * u
    for i in range(nu):
        for v0, v1 in ((-1, 0), (0, 1)):
            cs = [(i / nu, v0), ((i + 1) / nu, v0), ((i + 1) / nu, v1), (i / nu, v1)]
            G.poly([at(a, b) for a, b in cs], -X, cs)
    m = G.mesh(); m.n = vnormals(m.v, m.f)

    def paint(t):
        c = ramp3(cloth, 0.55 + 0.2 * np.sin(t.u * 9) + 0.1 * t.v)
        return over(c, ramp3(trim, np.full(len(t.u), 0.6)), np.maximum(sstep(0.7, 0.8, np.abs(t.v)), 1 - sstep(0.1, 0.14, t.u)))
    T.add(m, lambda P: sc.chain_weights(names, ((P - p) @ d) / L * 2), painted(paint, gloss=0.05), texel=1.2, ao=0.4)

    def move(q, t):
        for i, nm in enumerate(names):
            q.rot(nm, yaw=(10 + 12 * i) * amp * wave(t, ph - i * 0.2, 2))
            q.turn(nm, X, (4 + 5 * i) * amp * wave(t, ph + 0.3 - i * 0.2, 3))
    T.add_move(move)
    return names


def hang(K, name, top, d, w, h, emblem="lily", ph=0.0, amp=1.0, rod=True, reach=0.06, **kw):
    """A banner on a gilded rod."""
    top, d = V(top), norm(V(d[0], d[1], 0))
    X = np.cross(UP, d)
    if rod:
        e = w / 2 + 0.03
        sc.pole(K.gd, top - X * e, top + X * e, 0.013, seg=5, caps=(False, False))
        for s in (-1, 1):
            sc.knob(K.gd, top + X * (e + 0.008) * s, 0.024, 4)
            sc.pole(K.ir, top + X * w * 0.35 * s, top + X * w * 0.35 * s - d * reach, 0.012, seg=4, caps=(False, False))
    kw.setdefault("nv", 6); kw.setdefault("nu", 4); kw.setdefault("texel", 1.6)
    names = sc.banner(K.T, K.T.rig, top, d, w, h, emblem, bones=2, name=name, amp=amp, ph=ph, **kw)
    # unfurl as the tower rises
    K.T.also("build", lambda p, t: p.scale(names[0], max(TINY, back(lin(t, 0.6, 0.95), 1.5))))
    K.T.also("upgrade", lambda p, t: p.scale(names[0], max(TINY, 0.3 + 0.7 * back(lin(t, 0.45, 0.9), 1.5))))
    return names


def quiver_barrel(K, p, r=0.07, h=0.16, n=5, fletch="#f4ecd8"):
    """A tub of spare arrows."""
    p = V(p)
    pal = K.wood
    m = sc.revolve([(r * 0.85, 0), (r, h * 0.5), (r * 0.9, h)], 8, c=p, hard=60)
    K.surf(m, lambda t: over(sc.planks(sc.round_s(t, p, r), t.z, t.p, TAU * r / 10, pal, 0.5), "#3c3e4a",
                             ((np.abs(t.z - p[2] - h * 0.25) < 0.012) | (np.abs(t.z - p[2] - h * 0.78) < 0.012)).astype(float)), texel=0.8)
    K.dark.append(sc.disc(p + UP * (h - 0.01), r * 0.9, 8))
    S = Skin(texel=1.0)
    rng = np.random.default_rng(int(abs(p[0] * 100 + p[1] * 37)) + 3)
    for i in range(n):
        a = i * TAU / n
        b = p + V(math.cos(a) * r * 0.4, math.sin(a) * r * 0.4, h - 0.03)
        tp = b + V(math.cos(a) * 0.04, math.sin(a) * 0.04, 0.13 + rng.uniform(0, 0.04))
        S.add(pipe([b, tp], 0.008, 3), "root", "#e0b878")
        dd = norm(tp - b)
        S.add(pipe([tp - dd * 0.06, tp - dd * 0.01], [0.008, 0.022], 3, cap1=tp + dd * 0.005), "root", tone(fletch, 0.3))
    S.emit(K.T)


def crate(K, p, h=0.09, turn=0.0):
    p = V(p) + UP * h
    M = rotm(0, 0, turn)
    pal = K.wood

    def paint(t):
        q = (t.p - p) @ M; n = np.abs(t.n @ M)
        ax = n.argmax(1); i = np.arange(len(q))
        x, y = q[i, (ax + 1) % 3] / h, q[i, (ax + 2) % 3] / h
        e = np.maximum(np.abs(x), np.abs(y))
        c = sc.planks(x * h, y * h, t.p, h * 0.66, pal, 0.45)
        fr = (e > 0.72) | (np.abs(x - y) < 0.2)
        c = np.where(fr[:, None], ramp3(pal, 0.62 + 0.1 * (noise(t.p, 40, 2) - 0.5)), c)
        return c * (1 - 0.4 * (1 - sstep(0.0, 0.06, np.abs(e - 0.7))))[:, None]
    K.surf(sc.cbox((h, h, h), h * 0.12, ("-z",), edges=False).xf(M, p), paint, texel=0.8)


def railing(K, c, r, z, n=12, h=0.13, a0=0.0, skip=(), w=0.065, seg=None, tone=0.06, mid=False):
    """Low timber railing of posts and a bent rail."""
    for i in range(n):
        if i in skip:
            continue
        a = a0 + i * 360 / n
        q = polar(a, r, z, c)
        post_(K.wd, q[0], q[1], z - 0.03, z + h + 0.03, w, tone, cheap=True, M=sc.wall_frame(a))
    seg = seg or n
    beamring(K.wd, c, r + 0.02, z + h - 0.02, 0.045, 0.04, seg, tone + 0.04, a0=a0, inner=True, under=False)
    if mid:
        beamring(K.wd, c, r + 0.012, z + h * 0.45, 0.03, 0.03, seg, tone - 0.05, a0=a0, inner=True, under=False)


def spire(batch, p, s=1.0, seg=6):
    """A lighter golden finial."""
    pr = [(0.06, -0.03), (0.068, 0.01), (0.03, 0.05), (0.05, 0.1), (0.025, 0.15), (0.0, 0.3)]
    batch.add(sc.revolve([(r * s, z * s) for r, z in pr], seg, hard=50), o=p)


def spikelet(batch, p, s=1.0):
    batch.add(sc.revolve([(r * s, z * s) for r, z in ((0.032, -0.05), (0.04, 0.0), (0.02, 0.035), (0.032, 0.065), (0.0, 0.17))], 5, hard=50), None, p)


def merlons(batch, c, R, z, h, n, depth=0.1, fill=0.58, a0=0.0, bev=0.018, tone=0.03, skip=None, hgt=None):
    """Battlements around a round wall, cheaper than a full course."""
    for i in range(n):
        a = a0 + i * 360 / n
        if skip and skip(a):
            continue
        hh = hgt(a) if hgt else h
        half = math.pi / n * fill
        ri = R - depth
        w1, w0 = 2 * R * math.sin(half), 2 * ri * math.sin(half)
        ro, rii = R * math.cos(half), ri * math.cos(half)
        d = ro - rii
        o = np.array([(-w0 / 2, -d / 2), (w0 / 2, -d / 2), (w1 / 2, d / 2), (-w1 / 2, d / 2)])
        m = sc.prism(o, hh, 0.0, taper=bev)
        batch.add(m, sc.wall_frame(a), polar(a, (ro + rii) / 2, z, c), k=(tone + batch.rng.uniform(-0.04, 0.04), 0))


# ---------------------------------------------------------------- organic pieces
def rebind(S, bone):
    """Hang a whole sculpt from another bone."""
    S.items = [(op, s, bone if op == "add" else b, m, k) for op, s, b, m, k in S.items]
    return S


def rock(c, r, rng, n=6, yaw=0.0):
    """A cheap faceted boulder sitting on the ground at c."""
    a = np.arange(n) * TAU / n + rng.uniform(0, 1)
    j = rng.uniform(0.8, 1.15, n)
    r = V(r)
    rows = []
    for k, z in ((1.0, -0.1), (0.95, 0.5), (0.55, 0.92)):
        jj = j * rng.uniform(0.88, 1.1, n)
        rows.append(np.stack([np.cos(a) * r[0] * k * jj, np.sin(a) * r[1] * k * jj, r[2] * z * rng.uniform(0.9, 1.1, n)], 1))
    m = loft(rows, True, cap1=(r[0] * 0.1, 0, r[2] * 1.02))
    return m.sharp(35).xf(rotm(0, 0, yaw), c)


def leaf(L, W, fold=0.25):
    """A folded leaf along +y in the xy plane, facing +z."""
    P = [V(0, 0, 0), V(W, L * 0.45, 0), V(0, L, 0), V(-W, L * 0.45, 0), V(0, L * 0.45, W * fold)]
    G = Faces()
    for i in range(4):
        G.poly([P[i], P[(i + 1) % 4], P[4]], None, [(0, 0), (1, 0.5), (0.5, 0.5)])
    return G.mesh()


def leaf_at(base, d, nrm, L, W, fold=0.25):
    d = norm(d); nrm = V(nrm)
    x = norm(np.cross(d, nrm)); z = np.cross(x, d)
    return leaf(L, W, fold).xf(np.stack([x, d, z], 1), base)


def sprig(c, r, rng, n=5, up=0.5):
    """A rosette of leaves on the ground."""
    out = []
    a0 = rng.uniform(0, TAU)
    for i in range(n):
        a = a0 + i * TAU / n
        d = V(math.cos(a), math.sin(a), up * rng.uniform(0.6, 1.3))
        out.append(leaf_at(c, d, UP, r * rng.uniform(0.8, 1.2), r * 0.32))
    return join(out)


def trunk(zs, rad, cen, n=16, flutes=6, amp=0.12, twist=40.0, seed=0, flare=None):
    """A fluted, twisting trunk. rad(z), cen(z) -> (x, y). uv = (around, z)."""
    rng = np.random.default_rng(seed)
    ph = rng.uniform(0, TAU, 3)
    a = np.arange(n + 1) * TAU / n
    P, U = [], []
    for z in zs:
        tw = math.radians(twist) * z
        k = 1 + amp * np.sin(flutes * a + ph[0]) + amp * 0.5 * np.sin((flutes // 2 + 1) * a + ph[1] + z * 2)
        if flare is not None:
            k = k + flare(z, a)
        r = rad(z) * k
        cx, cy = cen(z)
        P.append(np.stack([cx + r * np.cos(a + tw), cy + r * np.sin(a + tw), np.full(n + 1, z)], 1))
        U.append(np.stack([a / TAU, np.full(n + 1, z)], 1))
    from .geo import grid
    return grid(np.array(P), False, uv=np.array(U))


# ---------------------------------------------------------------- parts that answer the shot
def jolt(u, rise=0.12, end=0.95):
    """Kicks in at the release and dies away."""
    return snap(u, 0, rise) * (1 - seg(u, rise, end))


def gust(names, d, amp=16.0, ph=0.0):
    """Cloth hanging from a chain of bones, facing d, billows outward."""
    X = np.cross(UP, norm(V(d[0], d[1], 0)))

    def f(p, w, u, t):
        e = jolt(u)
        for i, n in enumerate(names):
            p.turn(n, X, -amp * (1 + 0.5 * i) * e * (0.75 + 0.25 * math.sin(u * 16 + ph + i)))
    return f


def flutter(names, amp=25.0, ph=0.0):
    """A pennant whips about its pole."""
    def f(p, w, u, t):
        e = jolt(u)
        for i, n in enumerate(names):
            p.rot(n, yaw=amp * (1 + 0.5 * i) * e * math.sin(u * 20 + ph - i))
    return f


def both(*fs):
    def f(p, w, u, t):
        for g in fs:
            g(p, w, u, t)
    return f


def hidden(T, name, at, parent="root"):
    """A bone for an effect that shows only during the shot."""
    T.bone(name, parent, at)
    T.add_move(lambda p, t: p.scale(name, TINY))
    return name


def vane(T, name, p, L=0.34):
    """A golden arrow weathervane turning on a mast at p."""
    p = V(p)
    T.bone(name, "root", p, p + UP * 0.1)
    b = sc.gold(texel=1.2, bone=name)
    sc.pole(b, p - V(L / 2, 0, 0), p + V(L / 2 - 0.06, 0, 0), 0.012, seg=4, caps=(True, False))
    b.add(sc.revolve([(0.0, 0), (0.04, 0.0), (0.0, 0.1)], 4, flat=True).xf(None, (0, 0, 0), (0.5, 1, 1)), sc.facing((1, 0, 0)), p + V(L / 2 - 0.08, 0, 0))
    tail = sc.prism([(-0.07, -0.05), (0.03, -0.012), (0.03, 0.012), (-0.07, 0.05), (-0.04, 0)], 0.016, 0.0, back=True, z0=-0.008)
    b.add(tail, sc.facing((0, 1, 0)) @ rotm(0, 0, 180), p - V(L / 2 - 0.03, 0, 0))
    b.emit(T)
    T.add_move(lambda q, t: q.rot(name, yaw=25 * wave(t, 0.0) + 8 * wave(t, 0.0, 3)))
    late(T, name)
    return name


def late(T, name):
    """A fitting that springs in last and vanishes first."""
    T.also("build", lambda p, t: p.scale(name, max(TINY, back(lin(t, 0.8, 1.0), 2.0))))
    T.also("upgrade", lambda p, t: p.scale(name, max(TINY, back(lin(t, 0.7, 1.0), 2.0))))
    T.also("sell", lambda p, t: p.scale(name, max(TINY, 1 - seg(t, 0.0, 0.15))))


def bell(T, name, p, s=1.0):
    """A bronze bell hanging from p."""
    p = V(p)
    T.bone(name, "root", p, p - UP * 0.15 * s)
    b = sc.gold(texel=1.2, bone=name, tone=0.1)
    b.ao = 0.2
    pr = [(0.0, -0.13), (0.085, -0.15), (0.06, -0.11), (0.05, -0.05), (0.03, -0.015), (0.0, -0.01)]
    b.add(sc.revolve([(r * s, z * s) for r, z in pr], 8, hard=60), None, p)
    sc.knob(b, p - UP * 0.155 * s, 0.022 * s, 4)
    b.emit(T)
    late(T, name)
    return name


# ---------------------------------------------------------------- the venom hunters' lodge
BONE = ("#5a4a3a", "#8a7860", "#b4a284", "#d4c6a8", "#eee4cc")
SLATE = ("#14161e", "#232733", "#343a4a", "#4a5264", "#6a7286")


def tusk(S, base, out, L, r, curl=0.6, bone="root", n=5, k=4, up=(0, 0, 1), flat=0.85):
    """A curved horn of old bone leaving `base` along `out` and curling up."""
    base, out, up = V(base), norm(out), norm(up)
    side = norm(np.cross(out, up)) if np.linalg.norm(np.cross(out, up)) > 1e-3 else V(1, 0, 0)
    pts = [base - out * r * 0.5, base + out * L * 0.4 + up * L * 0.08 * curl, base + out * L * (0.72 - 0.2 * curl) + up * L * 0.45 * curl,
           base + out * L * (0.95 - 0.5 * curl) + up * L * (0.15 + 0.85 * curl)]
    m = horn(pts, r, n, k, flat, side, 0.65)
    seed = float(base[0] * 7 + base[2] * 3)

    def paint(q, nn, uv):
        v = uv[:, 1]
        val = 0.3 + 0.55 * v + 0.15 * nn[:, 2] + 0.08 * np.sin(v * 38 + seed) * (1 - v) + (noise(q, 30, 4) - 0.5) * 0.25
        return ramp3(BONE, val)
    return S.add(m, bone, paint)


def thorn(batch, base, tip, r, n=4, tone=0.0):
    """A straight faceted spike."""
    base, tip = V(base), V(tip)
    L = np.linalg.norm(tip - base)
    batch.add(sc.revolve([(r, 0), (r * 0.8, L * 0.35), (0, L)], n, a0=45, flat=True), frame(tip - base), base, k=(tone,))


def slates(s, v, P, pal=SLATE, width=0.1, row=0.09, tone=0.5, seed=0):
    """Painted overlapping slates with pointed feet. s across, v up."""
    j = np.floor(v / row); fv = v / row - j
    u = s / width + 0.5 * (j % 2)
    i = np.floor(u); fu = u - i
    # the pointed foot of the slate above hangs into this cell
    foot = 0.45 * np.abs(fu - 0.5) * 2
    below = fv < foot * 0.6
    j2 = np.where(below, j - 1, j)
    u2 = np.where(below, s / width + 0.5 * (j2 % 2), u)
    i2 = np.floor(u2); fu2 = u2 - i2
    fv2 = np.where(below, fv + 1, fv)
    r = hsh(i2, j2, seed + 0.5)
    foot2 = 0.45 * np.abs(fu2 - 0.5) * 2 * 0.6
    d = fv2 - foot2
    val = tone + (r - 0.5) * 0.3 + 0.15 - 0.4 * np.clip(d, 0, 1) + (noise(P, 40, 3) - 0.5) * 0.15
    val = val + 0.25 * (1 - sstep(0.03, 0.12, d))
    c = ramp3(pal, val)
    e = (0.5 - np.abs(fu2 - 0.5)) * width
    c = over(c, rgb(pal[0]) * 0.5, (1 - sstep(0.002, 0.006, e)) * 0.8)
    return over(c, rgb(pal[0]) * 0.5, (1 - sstep(0.0, 0.05, d)) * 0.8)


def gable(K, cx, y0, y1, hw, z0, H, rows=5, sag=0.05, lift=0.06, thick=0.04, pal=SLATE, nu=4, tone=0.5):
    """A steep, swaybacked gable roof with its ridge along y. Returns the
    height of the roof at (x, y)."""
    def z(x, y):
        a = np.clip(np.abs(np.asarray(x, float) - cx) / hw, 0, 1.0)
        b = np.abs((np.asarray(y, float) - (y0 + y1) / 2) / ((y1 - y0) / 2))
        return z0 + H * (1 - a) ** 1.35 - sag * (1 - b ** 2) * (1 - 0.6 * a) + lift * b ** 3 * a ** 2
    ys = np.linspace(y0, y1, nu + 1)
    G, U = Faces(), Faces()
    L = math.hypot(hw, H)
    for sg in (-1, 1):
        def P(a, y, off=0.0):
            x = cx + sg * hw * a
            return V(x, y, float(z(x, y)) + off)
        for i in range(rows):
            a0, a1 = 1 - i / rows, 1 - (i + 1) / rows
            st = 0.018
            for k in range(nu):
                ya, yb = ys[k], ys[k + 1]
                Q = [P(a0, ya, st), P(a0, yb, st), P(a1, yb), P(a1, ya)]
                uv = [(ya, (1 - a0) * L), (yb, (1 - a0) * L), (yb, (1 - a1) * L), (ya, (1 - a1) * L)]
                E = [P(a0, ya, -thick if i == 0 else 0), P(a0, yb, -thick if i == 0 else 0), P(a0, yb, st), P(a0, ya, st)]
                D = [P(a0, ya, -thick), P(a0, yb, -thick), P(a1, yb, -thick), P(a1, ya, -thick)]
                if sg < 0:
                    Q, uv, E = Q[::-1], uv[::-1], E[::-1]
                else:
                    D = D[::-1]
                G.poly(Q, None, uv); G.poly(E, None, (0, -1)); U.poly(D)
            for y, f in ((y0, -1), (y1, 1)):
                Q = [P(a0, y, -thick), P(a1, y, -thick), P(a1, y), P(a0, y, st)]
                G.poly(Q, (0, f, 0), (0, -1))
    K.surf(G.mesh(), lambda t: np.where((t.v < -0.5)[:, None], ramp3(pal, 0.2 + 0.1 * noise(t.p, 30, 1)), slates(t.u, t.v, t.p, pal, 0.1, L / rows / 1.0, tone)),
           texel=1.0, ao=0.6, gloss=0.25)
    K.surf(U.mesh(), lambda t: sc.planks(t.y, t.x, t.p, 0.08, K.wood, 0.25), texel=0.3)
    return lambda x, y: float(z(x, y))


def cauldron(K, G, c, r, h, seg_=12, drips=(20, 140, 250)):
    """An iron cauldron brimming with venom, standing at c. G is the Skin
    that takes the glowing parts. Returns the centre of the surface."""
    c = V(c)
    prof = [(0.5, 0.08), (0.88, 0.22), (1.0, 0.48), (0.93, 0.72), (0.8, 0.86), (0.93, 0.93), (0.9, 1.02), (0.74, 0.98)]
    m = sc.revolve([(a * r, b * h) for a, b in prof], seg_, c=c, hard=50, cap0=True)

    def iron_(t):
        q = t.p - c
        zz = q[:, 2] / h
        a = np.arctan2(q[:, 0], q[:, 1])
        v = 0.35 + 0.3 * zz + 0.2 * t.n[:, 2] + (fbm(t.p, 25, 2, 3) - 0.5) * 0.4
        v = v + 0.25 * sstep(0.88, 0.93, zz)
        col_ = ramp3(("#16161c", "#2a2c36", "#44485a", "#6a7084", "#9098ac"), v)
        # riveted band
        band = 1 - sstep(0.04, 0.06, np.abs(zz - 0.6))
        col_ = over(col_, "#5a5e70", band * 0.6)
        riv = np.hypot(((a * 12 / TAU) % 1 - 0.5) * 0.5, (zz - 0.6) * 3)
        col_ = over(col_, "#a0a4b4", (1 - sstep(0.06, 0.1, riv)))
        return over(col_, "#4a8a18", sstep(0.75, 1.0, zz) * 0.35)
    K.surf(m, iron_, gloss=0.4, metal=0.4, texel=1.2, ao=0.6)
    for i in range(3):
        a = i * 120 + 60
        thorn(K.ir, c + polar(a, r * 0.6, h * 0.25), c + polar(a, r * 0.8, -0.01), r * 0.16)
    top = c + UP * h * 0.96
    G.add(turned([(r * 0.77, 0), (r * 0.5, h * 0.05)], seg_, cap1=(0, 0, h * 0.08)), "root", brew(r), None, top)
    for i, a in enumerate(drips):
        L = (0.45, 0.3, 0.55)[i % 3]
        pts = [c + polar(a, r * f, h * g) for f, g in ((0.76, 0.97), (0.93, 1.05), (0.93, 0.86), (1.0, 0.7), (1.05, 0.9 - L))]
        G.add(pipe(pts, [(r * w, r * 0.07) for w in (0.22, 0.24, 0.15, 0.11, 0.14)], 4, side=outward(a + 90), cap1=pts[-1] - UP * r * 0.15), "root", venom)
    return top


def brew(r):
    def f(q, n, uv):
        d = np.hypot(q[:, 0], q[:, 1]) / r
        _, gap, cid = cells(q, 5 / r, 2)
        v = 0.85 - 0.6 * d + (cid - 0.5) * 0.3 - 0.25 * (1 - sstep(0, 0.1, gap))
        return ramp3(VENOM, v)
    return f


def serpent_skull(T, S, G, o, s=1.0, pitch=25.0, name="skull"):
    """A great serpent skull looking along +y, its jaw hinged on `name`jaw.
    S takes bone, G the glowing eyes. Returns (head bone, jaw bone)."""
    o = V(o)
    R = rotm(pitch, 0, 0)
    W = lambda p: o + R @ (V(p) * s)
    head, jaw = name, name + "jaw"
    T.bone(head, "root", W((0, -0.1, 0)), W((0, 0.3, 0)))
    hinge = V(0, 0.0, -0.05)
    T.bone(jaw, head, W(hinge), W((0, 0.3, -0.12)))

    # stations along the skull: y, half width, top, bottom
    st = [(-0.14, 0.1, 0.07, -0.05), (-0.04, 0.19, 0.12, -0.07), (0.08, 0.18, 0.125, -0.065), (0.17, 0.135, 0.1, -0.06),
          (0.26, 0.1, 0.07, -0.055), (0.34, 0.075, 0.045, -0.05), (0.39, 0.045, 0.015, -0.04)]
    # half section from the crown round to the palate: (x, z) in 0..1
    sec = [(0.0, 1.1), (0.5, 0.98), (0.92, 0.74), (1.0, 0.38), (0.9, 0.0), (0.0, 0.12)]
    ring2 = sec + [(-x, z) for x, z in sec[-2:0:-1]]
    P = np.array([[(x * w, y, b + z * (t - b)) for x, z in ring2] for y, w, t, b in st])
    # hollow the temples and the eye
    P[1, 3] *= [0.93, 1, 1]; P[1, 7] *= [0.93, 1, 1]
    P[3, 3] = P[3, 3] * [0.88, 1, 1]; P[3, 7] = P[3, 7] * [0.88, 1, 1]
    # heavy brows jutting over the eyes
    for i_, (dx, dz) in ((2, (0.015, 0.03)), (3, (0.01, 0.025))):
        P[i_, 2] += (dx, 0, dz); P[i_, 8] += (-dx, 0, dz)
    EY = V(0.128, 0.165, 0.012)
    look = norm(V(0.75, 0.55, 0.3))
    E1 = norm(np.cross(look, UP)); E2 = np.cross(E1, look)

    def bonecol(q, n, uv):
        m = q.copy(); m[:, 0] = np.abs(m[:, 0])
        k = 0.62 + (fbm(q, 12, 2, 8) - 0.5) * 0.4 + 0.2 * n[:, 2] - 0.3 * sstep(0.02, -0.06, q[:, 2])
        _, _, gap, cid = sc.voro(m * [1, 0.7, 1], 11, 5)
        k = k + (cid - 0.5) * 0.14 - 0.4 * (1 - sstep(0.0, 0.1, gap))
        k = k + 0.12 * (1 - sstep(0.0, 0.03, m[:, 0]))
        d = m - EY
        e = np.hypot((d @ E1) / 0.085, ((d @ E2) + 0.35 * (d @ E1)) / 0.05)
        k = k - 0.3 * sstep(1.6, 1.0, e)
        c = ramp3(BONE, k)
        c = over(c, "#140e0a", 1 - sstep(0.9, 1.1, e))
        nos = np.hypot((m[:, 0] - 0.03) / 0.016, (m[:, 2] - 0.0) / 0.022) + (m[:, 1] < 0.33) * 9
        c = over(c, "#140e0a", 1 - sstep(0.8, 1.2, nos))
        tmp = np.hypot((m[:, 1] - 0.0) / 0.06, (m[:, 2] - 0.01) / 0.035) + (m[:, 0] < 0.12) * 9
        c = over(c, "#2a1e16", (1 - sstep(0.7, 1.1, tmp)) * 0.85)
        return np.where((n[:, 2] < -0.6)[:, None], rgb("#2a1a14"), c)
    S.add(loft(P, True, cap0=(0, -0.17, 0.01), cap1=(0, 0.41, -0.015)).sharp(50), head, bonecol, R, o, s)

    bp = lambda q, n, uv: ramp3(BONE, 0.6 + 0.25 * n[:, 2] + (noise(q, 30, 2) - 0.5) * 0.3)
    fang = lambda q, n, uv: ramp3(BONE, 0.7 + 0.3 * uv[:, 1])
    for sg in (1, -1):
        F = lambda p: V(p[0] * sg, p[1], p[2])
        # glowing eye with a slit
        em = np.stack([E1 * [sg, 1, 1], E2 * [sg, 1, 1], look * [sg, 1, 1]], 1)
        eye = turned([(0.058, -0.01), (0.04, 0.014)], 6, cap1=(0, 0, 0.022)).xf(None, (0, 0, 0), (1.15, 0.72, 1))
        G.add(eye, head, lambda q, n, uv: over(ramp3(VENOM, 1.0 - np.hypot(q[:, 0], q[:, 1]) * 12), "#0a1404", 1 - sstep(0.006, 0.012, np.abs(q[:, 0]))),
              R @ em, W(F(EY + look * 0.008)), s)
        # great fangs and lesser teeth
        b = V(0.075, 0.3, -0.04)
        S.add(horn([F(b), F(b + V(0.015, 0.03, -0.1)), F(b + V(0.005, -0.03, -0.22))], 0.036, 5, 4), head, fang, R, o, s)
        G.add(blob(F(b + V(0.006, -0.025, -0.21)), (0.017, 0.017, 0.028), 4, 1), head, venom, R, o, s)
        for y, x in ((0.08, 0.155), (0.15, 0.13), (0.22, 0.1)):
            b = V(x, y, -0.05)
            S.add(pipe([F(b), F(b + V(0, 0, -0.02))], 0.018, 3, cap1=F(b + V(0, -0.005, -0.08))), head, fang, R, o, s)
        # lower jaw
        jp = [F(hinge + V(0.16, -0.02, 0)), F((0.15, 0.1, -0.1)), F((0.1, 0.24, -0.11)), F((0.0, 0.35, -0.105))]
        S.add(pipe(jp, [(0.026, 0.04), (0.025, 0.038), (0.022, 0.03), (0.022, 0.028)], 5, side=(1, 0, 0), cap0=True, cap1=True), jaw, bp, R, o, s)
        for y, x in ((0.13, 0.14), (0.2, 0.115), (0.27, 0.075)):
            b = V(x, y, -0.09)
            S.add(pipe([F(b), F(b + V(0, 0, 0.015))], 0.016, 3, cap1=F(b + V(0, 0, 0.07))), jaw, fang, R, o, s)
        # swept horns
        b = V(0.14, -0.03, 0.06)
        S.add(horn([F(b), F(b + V(0.1, -0.04, 0.02)), F(b + V(0.18, -0.02, 0.06))], 0.05, 5, 4), head, bp, R, o, s)
    S.add(blob((0, 0.08, -0.08), (0.13, 0.14, 0.05), 6, 1), head, "#1a100c", R, o, s)
    S.add(card((-0.13, 0.06, -0.115), (0.13, 0.06, -0.115), (0.05, 0.3, -0.115), (-0.05, 0.3, -0.115), n=(0, 0, 1)), jaw, "#4a1c16", R, o, s)
    return head, jaw
