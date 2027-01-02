"""Helpers for the village pack: cheap solids, wall frames, faceted rocks
and the painters for timber, fieldstone, thatch, shingles, grass and snow.

Local wall frames follow kit.scenery.facing: x runs to the viewer's right,
y up and z out of the wall.
"""
import math
import numpy as np
from kit.geo import V, Mesh, norm, lerp, sstep, rotm, axis_angle, frame, spline, ramp, join, triangulate, vnormals
from kit.paint import rgb, noise, fbm
from kit.props import Prop, Tile
from kit.scenery import (TAU, UP, ramp3, hsh, n2, col, over, painted, Faces, facing, polar, outward, area2, inset, prism, rect,
                         cbox, revolve, ngon, panel, flatpoly, Batch, face_coords, Courses, box_s, round_s, arch_pts, arch_geom,
                         strokes, voro, sd_seg, sd_box, sd_poly, jitter, shard, ICE)

# ---------------------------------------------------------------- palette
# Albedo values. The game's sun lifts lit faces by about a third.
OAK = ("#2a170c", "#4a2c16", "#6c4422", "#8c5e32", "#aa7c48")
DARKOAK = ("#1e100a", "#36200f", "#4e3018", "#684222", "#82582e")
PALE = ("#4a3018", "#6e4c28", "#8e6a3c", "#a88452", "#bc9c68")
BARKP = ("#22150c", "#3c2816", "#583c22", "#725030", "#8a6640")
CUT = ("#5a3a1c", "#7e562c", "#9c7040", "#b48a54", "#c4a06c")
THATCH = ("#3a2612", "#5e4220", "#7e5c2c", "#98743a", "#ae8c4c")
HAY = ("#4a3416", "#705424", "#927234", "#aa8a42", "#bca052")
WHEAT = ("#4a3210", "#74521c", "#96702a", "#ae8838", "#c09e4c")
SHINGLE = ("#2e1a10", "#4c2e1a", "#6a4426", "#845a34", "#9a7044")
GRASS = ("#222a0c", "#363e10", "#4a5216", "#5e641c", "#727626")
MOSS = ("#1c240c", "#2e3810", "#424c16", "#565e1c", "#6a7026")
FIELD = ("#2e2822", "#4c443a", "#6a6052", "#867a68", "#9e927c", "#b2a690")
WARMROCK = ("#2a2720", "#464034", "#645c4a", "#7e755e", "#968c72", "#aaa084")
BASALT = ("#221c1a", "#3a302a", "#54463c", "#6c5c4e", "#847462", "#9a8a76")
SPIRE = ("#26221f", "#403a34", "#5a5148", "#74695c", "#8c8070", "#a29684")
SNOWP = ("#5c6c9c", "#7a8ab8", "#94a4cc", "#a8b6d8", "#b6c2e0", "#c2cce6")
PLASTER = ("#7a684e", "#9a8668", "#b2a07e", "#c2b08c", "#ccba98")
IRONP = ("#1a1a20", "#2c2e36", "#42454e", "#5e626c", "#80848c")
GILT = ("#5e3a0c", "#8e6016", "#b48424", "#cca03c", "#dcb85c")
EARTH = ("#2e2014", "#4a3420", "#64482c", "#7a5a38", "#8c6c46")
HEMP = ("#4a3a22", "#6e5a38", "#8e764c", "#a89062", "#bca67a")


# ---------------------------------------------------------------- small tools


def nz(P, f=1.0, seed=0, o=3):
    """Mottling about -1..1."""
    return (fbm(P, f, o, seed) - 0.5) * 3.0


def nz2(x, y, f=1.0, seed=0, o=2):
    return nz(np.stack([x, y, np.full_like(x, 0.37)], -1), f, seed, o)


def voro2(x, y, f=1.0, seed=0, jit=0.8, stretch=1.0):
    """Flat cells: (offset x, offset y, distance, gap, id) in cell units."""
    from kit.paint import _h, _jit, _val
    qx, qy = np.asarray(x) * f, np.asarray(y) * f * stretch
    ix, iy = np.floor(qx).astype(np.int64), np.floor(qy).astype(np.int64)
    n = len(qx)
    d1 = np.full(n, 9.0); d2 = d1.copy(); cid = np.zeros(n); ox = np.zeros(n); oy = np.zeros(n)
    k = np.full(n, seed * 11 + 5)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            i, j = ix + a, iy + b
            h = _h(i, j, k)
            J = _jit[h]
            ex = qx - (i + 0.5 + (J[:, 0] - 0.5) * jit); ey = qy - (j + 0.5 + (J[:, 1] - 0.5) * jit)
            d = np.sqrt(ex * ex + ey * ey)
            near = d < d1
            d2 = np.where(near, d1, np.minimum(d2, d))
            cid = np.where(near, _val[h], cid)
            ox = np.where(near, ex, ox); oy = np.where(near, ey, oy)
            d1 = np.where(near, d, d1)
    return ox, oy, d1, d2 - d1, cid


def dim(c, k):
    """Darken in a cool, painterly way; k 0..1."""
    k = np.clip(np.asarray(k, float), 0, 1)[..., None]
    return c * (1 - k * np.array([0.96, 1.0, 0.9]))


def scale(c, k):
    return c * np.asarray(k, float)[..., None]


def fill(d, aa=0.006):
    """Coverage of a distance field."""
    return 1 - sstep(-aa, aa, d)


# ---------------------------------------------------------------- mesh tools


def fnorm(P):
    P = np.asarray(P, float)
    c = P.mean(0)
    return np.cross(P - c, np.roll(P, -1, 0) - c).sum(0)


def poly(F, P, N=None, U=None, out=None):
    """Add a polygon to Faces F, turned to face `out` (or N)."""
    P = np.asarray(P, float)
    ref = out if out is not None else (None if N is None else np.asarray(N, float).reshape(-1, 3).mean(0))
    if ref is not None and fnorm(P) @ np.asarray(ref, float) < 0:
        P = P[::-1]
        if N is not None and np.ndim(N) == 2:
            N = np.asarray(N)[::-1]
        if U is not None and np.ndim(U) == 2:
            U = np.asarray(U)[::-1]
    F.poly(P, N, U)
    return F


def quadm(P, N=None, U=None, out=None):
    return poly(Faces(), P, N, U, out).mesh()


def sheetm(P, U=None, out=None, smooth=True, wrap=False, alt=False):
    """Surface through grid P[rows, cols, 3] facing `out` (direction or
    fn(points) -> directions)."""
    P = np.asarray(P, float)
    R, C, _ = P.shape
    if U is None:
        u, v = np.meshgrid(np.linspace(0, 1, C), np.linspace(0, 1, R))
        U = np.dstack([u, v])
    v = P.reshape(-1, 3)
    f = []
    for i in range(R - 1):
        for j in range(C if wrap else C - 1):
            a, b = i * C + j, i * C + (j + 1) % C
            if alt and (i + j) % 2:
                f += [(a, b, a + C), (b, b + C, a + C)]
            else:
                f += [(a, b, b + C), (a, b + C, a + C)]
    f = np.array(f)
    if out is not None:
        t = v[f]
        fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        o = out(t.mean(1)) if callable(out) else np.broadcast_to(V(out), fn.shape)
        if (fn * o).sum() < 0:
            f = f[:, ::-1].copy()
    m = Mesh(v, f, None, np.asarray(U, float).reshape(-1, 2))
    m.normals()
    return m if smooth else m.flat()


def keep(m, mask):
    """The faces of m where mask holds, without unused vertices."""
    m.normals()
    f = m.f[np.asarray(mask, bool)]
    used, inv = np.unique(f, return_inverse=True)
    return Mesh(m.v[used], inv.reshape(-1, 3), m.n[used], m.uv[used])


def fnorms(m):
    t = m.v[m.f]
    return norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]))


def withuv(m, u, v):
    o = m.copy(); o.normals()
    n = len(o.v)
    o.uv = np.column_stack([np.broadcast_to(u, (n,)), np.broadcast_to(v, (n,))]).astype(float)
    return o


def cap(ring, out, U=None):
    """Close a convex ring with a fan, no centre vertex."""
    return quadm(ring, norm(out), U, out)


def lathe_(prof, seg=8, c=(0, 0, 0), a0=0.0, hard=50.0, top=False, bot=False, flat=False, rmod=None):
    """revolve with cheap caps."""
    m = revolve(prof, seg, a0, 360.0, c, hard, flat=flat, rmod=rmod)
    parts = [m]
    ang = np.radians(a0 + np.linspace(0, 360, seg, endpoint=False))
    for on, i, s in ((top, len(prof) - 1, 1), (bot, 0, -1)):
        r, z = prof[i]
        if on and r > 1e-6:
            R = V(c) + np.stack([np.sin(ang) * r, np.cos(ang) * r, np.full(seg, z)], 1)
            parts.append(cap(R, UP * s, R[:, :2] - V(c)[:2]))
    return join(parts)


def tube_(pts, radii, seg=6, caps=(False, False), smooth=True, ph=0.0, side=None, sy=1.0):
    """A tube through a polyline. uv = (around 0..1, along in units)."""
    P = np.asarray(pts, float)
    n = len(P)
    r = ramp(radii, n) if np.ndim(radii) else np.full(n, float(radii))
    T = norm(np.gradient(P, axis=0))
    X = frame(T[0], side)[:, 0]
    a = math.radians(ph) + np.arange(seg + 1) * TAU / seg
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    rings, D = [], []
    for i in range(n):
        X = norm(X - T[i] * (X @ T[i])); Y = np.cross(T[i], X)
        d = np.outer(np.cos(a), X) + np.outer(np.sin(a), Y)
        D.append(d)
        rings.append(P[i] + (np.outer(np.cos(a), X) + np.outer(np.sin(a) * sy, Y)) * r[i])
    G = Faces()
    for i in range(n - 1):
        for j in range(seg):
            Q = [rings[i][j], rings[i][j + 1], rings[i + 1][j + 1], rings[i + 1][j]]
            N = [D[i][j], D[i][j + 1], D[i + 1][j + 1], D[i + 1][j]] if smooth else None
            G.poly(Q, N, [(j / seg, along[i]), ((j + 1) / seg, along[i]), ((j + 1) / seg, along[i + 1]), (j / seg, along[i + 1])])
    for on, i, s in ((caps[0], 0, -1), (caps[1], n - 1, 1)):
        if on and r[i] > 1e-5:
            poly(G, rings[i][:seg], T[i] * s, (0.5, along[i]))
    return G.mesh()


def boxm(c, size, hide=("-z",), bev=0.0, M=None, soft=0.5):
    """Box of full size centred at c; bev chamfers the top rim only."""
    return cbox(V(size) / 2, bev, hide, soft, edges=False).xf(M, c)


def axes(a, b, side=None):
    """Frame with z from a to b and y toward side."""
    z = norm(V(b) - V(a))
    y = V(side) if side is not None else (UP if abs(z[2]) < 0.9 else V(0, 1, 0))
    y = y - z * (y @ z)
    if np.linalg.norm(y) < 1e-6:
        y = V(1, 0, 0) - z * z[0]
    y = norm(y)
    return np.stack([np.cross(y, z), y, z], 1)


def extrude(outline, z0, z1, front=True, back=False, skip=(), taper=1.0):
    """Straight prism of a 2D outline in local xy between z0 and z1."""
    p = np.asarray(outline, float)
    if area2(p) < 0:
        p = p[::-1]
        skip = tuple((len(p) - 2 - i) % len(p) for i in skip)
    c = p.mean(0)
    q = c + (p - c) * taper
    A = np.column_stack([p, np.full(len(p), z0)]); B = np.column_stack([q, np.full(len(p), z1)])
    G = Faces()
    n = len(p)
    for i in range(n):
        if i in skip:
            continue
        j = (i + 1) % n
        Q = np.array([A[i], A[j], B[j], B[i]])
        G.poly(Q, None, Q[:, :2])
    T = np.asarray(triangulate(p)) if n > 4 else np.array([(0, i, i + 1) for i in range(1, n - 1)])
    if front:
        G.poly(B, (0, 0, 1), q, T)
    if back:
        G.poly(A, (0, 0, -1), p, T[:, ::-1])
    return G.mesh()


def lump(c, r, seg=6, rows=3, seed=0, rough=0.12, lo=-0.3, M=None, flat=False):
    """A soft blob, open underneath. rows counts bands; the top is a fan."""
    rng = np.random.default_rng(seed)
    r = np.broadcast_to(V(r), (3,))
    ph = rng.uniform(0, TAU)
    a = ph + np.arange(seg) * TAU / seg
    J = 1 + rough * rng.uniform(-1, 1, (rows, seg))
    P = []
    for i in range(rows):
        e = lerp(lo, 1.0, i / rows)
        el = e * math.pi / 2
        k = math.cos(el) * J[i]
        aa = a + (i % 2) * TAU / seg * 0.5
        P.append(np.stack([np.cos(aa) * k * r[0], np.sin(aa) * k * r[1], np.full(seg, math.sin(el) * r[2])], 1))
    v = np.vstack(P + [np.array([[0, 0, r[2]]])])
    f = []
    for i in range(rows - 1):
        for j in range(seg):
            A, B = i * seg + j, i * seg + (j + 1) % seg
            C, D = A + seg, B + seg
            if i % 2 == 0:
                f += [(A, B, C), (B, D, C)]
            else:
                f += [(A, B, D), (A, D, C)]
    top = rows * seg
    for j in range(seg):
        f.append(((rows - 1) * seg + j, (rows - 1) * seg + (j + 1) % seg, top))
    m = Mesh(v, f)
    m.normals()
    if flat:
        m = m.flat()
    return m.xf(M, c)


# ---------------------------------------------------------------- wall frames


class Wall:
    """A frame on a wall: origin o, facing d."""

    def __init__(self, o, d, up=(0, 0, 1)):
        self.o, self.M = V(o), facing(d, up)
        self.x, self.y, self.d = self.M[:, 0], self.M[:, 1], self.M[:, 2]

    def __call__(self, x=0.0, y=0.0, z=0.0):
        return self.o + self.M @ V(x, y, z)

    def put(self, m, x=0.0, y=0.0, z=0.0):
        return m.xf(self.M, self(x, y, z))

    def local(self, P):
        return (np.asarray(P) - self.o) @ self.M

    def sub(self, x, y, z=0.0):
        w = Wall.__new__(Wall)
        w.o, w.M, w.x, w.y, w.d = self(x, y, z), self.M, self.x, self.y, self.d
        return w

    def rect(self, x0, x1, y0, y1, z=0.0, nu=1, nv=1):
        return self.put(panel((x0, y0, z), (x1 - x0, 0, 0), (0, y1 - y0, 0), nu, nv, (x0, y0)))

    def shape(self, pts, z=0.0):
        return self.put(flatpoly(pts, z))


def sides4(w, d, c=(0, 0), z=0.0):
    """Front, +x, back and -x walls of a box with half sizes w and d."""
    return [Wall((c[0], c[1] + d, z), (0, 1, 0)), Wall((c[0] + w, c[1], z), (1, 0, 0)),
            Wall((c[0], c[1] - d, z), (0, -1, 0)), Wall((c[0] - w, c[1], z), (-1, 0, 0))]


# ---------------------------------------------------------------- the kit of one prop


class Kit:
    """Gathers the parts of one prop and hands them over for baking with
    soft occlusion worked out per texel."""

    def __init__(self, name, tex=256, unit=2.0, reach=0.35, ao=0.55, ground=True, seed=1, **kw):
        self.P = Prop(name, unit=unit, tex=tex, **kw)
        self.reach, self.ao, self.ground = reach, ao, ground
        self.items, self.batches, self.post = [], {}, []
        self.rng = np.random.default_rng(seed)
        self.even = False
        self._occ = None

    def surf(self, m, fn, texel=1.0, ao=1.0, glow=0.0, post=True, occ=True, lift=0.0):
        if isinstance(m, (list, tuple)):
            m = [q for q in m if q is not None and len(q.f)]
            if not m:
                return None
            m = join(m)
        if m is None or not len(m.f):
            return None
        m = m.copy(); m.normals()
        if lift:
            # lean the normals skyward so that steep faces keep some sun
            m.n = norm(m.n + UP * lift * sstep(-0.3, 0.1, m.n[:, 2:]))
        if not callable(fn):
            cc = rgb(fn)
            fn = lambda t: col(cc, len(t.x))
        self.items.append(dict(m=m, fn=fn, texel=texel, ao=ao, glow=glow, post=post, occ=occ))
        return m

    def batch(self, key, painter=None, **kw):
        if key not in self.batches:
            seed = kw.pop("seed", len(self.batches) + 3)
            b = Batch(painter, seed=seed)
            b.kw = kw
            self.batches[key] = b
        return self.batches[key]

    def wood(self, key="wood", pal=OAK, tone=0.5, **kw):
        opts = {k: kw.pop(k) for k in ("var", "edge", "f") if k in kw}
        return self.batch(key, woodp(pal, tone, **opts), **kw)

    def mark(self, kind, p):
        self.P.mark(kind, p)

    def done(self):
        for b in self.batches.values():
            if b.ms:
                self.surf(join(b.ms), b.paint, **b.kw)
        self.batches = {}
        allv = np.vstack([i["m"].v[np.unique(i["m"].f)] for i in self.items])
        z0, z1 = allv[:, 2].min(), allv[:, 2].max()
        for it in self.items:
            def f(t, it=it):
                c = np.asarray(it["fn"](t), float)
                if c.ndim == 1:
                    c = np.broadcast_to(c, t.p.shape).copy()
                if it["post"]:
                    for p in self.post:
                        c = p(t, c)
                if self.ao * it["ao"] > 0:
                    c = dim(c, (1 - self.occlusion(t.p, t.n)) * self.ao * it["ao"])
                if self.even:
                    hgt = (t.z - z0) / max(z1 - z0, 1e-6)
                    c = c / (0.84 + 0.24 * hgt + 0.08 * t.n[:, 2])[:, None] * 0.96
                return c
            self.P.add(it["m"], "root", painted(f, glow=it["glow"]), texel=it["texel"], ao=0.0)
        return self.P

    # ---- occlusion
    def occlusion(self, P, N):
        if self._occ is None:
            self._occ = Occluder([i["m"] for i in self.items if i["occ"]], self.reach, self.ground)
        return self._occ(P, N)


class Occluder:
    """Ambient occlusion sampled on a coarse lattice over the surfaces."""

    def __init__(self, ms, reach, ground=True, rays=14):
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
        self.Vector = Vector
        v, f, off = [], [], 0
        for m in ms:
            v.append(m.v); f.append(m.f + off); off += len(m.v)
        v = np.vstack(v); f = np.vstack(f)
        self.lo = v.min(0) - reach; hi = v.max(0) + reach
        if ground:
            g = np.array([[self.lo[0] - 1, self.lo[1] - 1, 0], [hi[0] + 1, self.lo[1] - 1, 0], [hi[0] + 1, hi[1] + 1, 0], [self.lo[0] - 1, hi[1] + 1, 0]])
            f = np.vstack([f, np.array([[0, 1, 2], [0, 2, 3]]) + len(v)]); v = np.vstack([v, g])
        self.tree = BVHTree.FromPolygons(v.tolist(), f.tolist())
        self.reach = reach
        self.cell = max(reach / 7, (hi - self.lo).max() / 60)
        self.n = np.ceil((hi - self.lo) / self.cell).astype(int) + 2
        k = np.arange(rays) + 0.5
        r = np.sqrt(k / rays) * 0.95; a = k * 2.39996
        self.H = np.stack([r * np.cos(a), r * np.sin(a), np.sqrt(1 - r * r)], 1)
        self.cache = {}
        self.ground = ground

    def sample(self, p, n):
        Vector, reach = self.Vector, self.reach
        t = np.cross(n, (0.3, 0.5, 0.8) if abs(n[2]) < 0.9 else (1, 0, 0)); t /= np.linalg.norm(t)
        b = np.cross(n, t)
        D = self.H @ np.stack([t, b, n])
        o = Vector(p + n * self.cell * 0.25)
        occ = 0.0
        cast = self.tree.ray_cast
        for d in D.tolist():
            h = cast(o, d, reach)
            if h[0] is not None:
                occ += 1 - (h[3] / reach) ** 1.5
        return 1 - occ / len(D)

    def __call__(self, P, N):
        if self.ground:
            P = P.copy(); P[:, 2] = np.maximum(P[:, 2], 0.01)
        ax = np.abs(N).argmax(1)
        bucket = ax * 2 + (N[np.arange(len(N)), ax] > 0)
        q = (P - self.lo) / self.cell
        i = np.floor(q).astype(np.int64)
        nx, ny, nz_ = self.n
        key = ((bucket * nx + i[:, 0]) * ny + i[:, 1]) * nz_ + i[:, 2]
        uk, inv = np.unique(key, return_inverse=True)
        inv = inv.reshape(-1)
        # one sample per cell, the texel nearest the cell's mean
        cnt = np.bincount(inv)
        mean = np.zeros((len(uk), 3)); np.add.at(mean, inv, P); mean /= cnt[:, None]
        dist = ((P - mean[inv]) ** 2).sum(1)
        order = np.lexsort((dist, inv))
        pick = order[np.concatenate([[0], np.cumsum(cnt)[:-1]])]
        val = np.empty(len(uk)); pos = np.empty((len(uk), 3))
        for j, k in enumerate(uk.tolist()):
            hit = self.cache.get(k)
            if hit is None:
                s = pick[j]
                hit = self.cache[k] = (self.sample(P[s], N[s]), P[s].copy())
            val[j], pos[j] = hit
        # gather from the neighbouring cells of the same facing
        out = np.zeros(len(P)); wsum = np.zeros(len(P))
        allk = np.array(list(self.cache.keys()), np.int64)
        so = np.argsort(allk); allk = allk[so]
        allv = np.array([self.cache[k][0] for k in allk.tolist()])
        allp = np.array([self.cache[k][1] for k in allk.tolist()])
        sig = self.cell * 1.1
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    c = i + (dx, dy, dz)
                    kk = ((bucket * nx + c[:, 0]) * ny + c[:, 1]) * nz_ + c[:, 2]
                    j = np.minimum(np.searchsorted(allk, kk), len(allk) - 1)
                    ok = allk[j] == kk
                    d2 = ((allp[j] - P) ** 2).sum(1)
                    w = np.where(ok, np.exp(-d2 / (sig * sig)) + 1e-6, 0)
                    out += w * allv[j]; wsum += w
        return out / np.maximum(wsum, 1e-12)


# ---------------------------------------------------------------- timber


def streaks(across, along, r, f=1.0):
    """Broad wood grain that survives small textures, about -1..1."""
    o = r * 37.0
    w = n2(across * 6 * f + o, along * 1.2 * f, 1, 1) - 0.5
    a = n2(across * 32 * f + o + w * 3, along * 2.2 * f, 1, 2) - 0.5
    b = n2(across * 70 * f + o + w * 4, along * 5 * f, 1, 3) - 0.5
    line = sstep(0.55, 0.9, np.sin(across * 60 * f + w * 8 + o)) * sstep(0.35, 0.6, n2(across * 14 * f + o, along * 3, 1, 6))
    return a * 1.6 + b * 0.8 - line * 0.7 + w * 0.9


def woodp(pal=OAK, tone=0.5, var=0.12, edge=0.016, f=1.0):
    """Painter for timbers in a Batch; grain follows local z."""
    def paint(t, L):
        x, y, z = L.q[:, 0], L.q[:, 1], L.q[:, 2]
        hx, hy, hz = L.h[:, 0], L.h[:, 1], L.h[:, 2]
        fa = np.abs(L.n).argmax(1)
        across = np.where(fa == 0, y, x); hc = np.where(fa == 0, hy, hx)
        g = streaks(across + fa * 0.37, z, L.r, f)
        v = tone + (L.r - 0.5) * 2 * var + L.k[:, 0] + g * 0.12 + 0.05 * L.up
        e = np.maximum(hc - np.abs(across), 0)
        rnd = L.k[:, 1] > 0.5
        rim = (1 - sstep(edge * 0.3, edge * 1.4, e)) * ~rnd
        v = v + rim * (0.08 + 0.12 * np.clip(t.n[:, 2] + 0.6, 0, 1))
        v = v + rnd * 0.10 * t.n[:, 2]
        end = fa == 2
        if end.any():
            rr = np.hypot(x, y) / np.maximum(hx, 1e-3)
            v = np.where(end, tone + 0.14 + L.k[:, 0] + 0.07 * np.sin(rr * 14) - 0.12 * sstep(0.7, 1.0, rr), v)
        el = np.maximum(hz - np.abs(z), 0)
        v = v - 0.10 * (1 - sstep(0, 0.04, el)) * ~end
        return ramp3(pal, v)
    return paint


def beam(b, a, c, w, d=None, side=None, caps=(False, False), tone=0.0, hide=(), taper=1.0, bev=0.0):
    """Squared timber from a to c. `side` is where its depth d faces. hide
    may list '-y', '+y', '-x', '+x'."""
    a, c = V(a), V(c)
    d = d or w
    L = np.linalg.norm(c - a)
    M = axes(a, c, side)
    if bev > 0:
        o = rect(w, d, min(bev, min(w, d) * 0.3))
        m = extrude(o, -L / 2, L / 2, caps[1], caps[0], taper=taper)
    else:
        skip = [i for i, nm in enumerate(("-y", "+x", "+y", "-x")) if nm in hide]
        m = extrude(rect(w, d), -L / 2, L / 2, caps[1], caps[0], skip, taper)
    return b.add(m, M, (a + c) / 2, h=(w / 2, d / 2, L / 2), k=(tone,))


def post(b, a, c, r0, r1=None, seg=6, caps=(False, True), tone=0.0, ph=0.0, smooth=True):
    a, c = V(a), V(c)
    L = np.linalg.norm(c - a)
    M = axes(a, c)
    m = tube_([(0, 0, -L / 2), (0, 0, L / 2)], [r0, r1 or r0], seg, caps, smooth, ph, side=(1, 0, 0))
    return b.add(m, M, (a + c) / 2, h=(r0, r0, L / 2), k=(tone, 1))


def plank(b, W, p, q, w, d=0.03, z=0.0, tone=0.0, caps=(False, False), hide=()):
    """A timber lying on wall W between two of its points, back left out."""
    a, c = W.M @ V(p[0], p[1], 0), W.M @ V(q[0], q[1], 0)
    o = W(0, 0, z + d / 2 - 0.004)
    return beam(b, o + a, o + c, w, d + 0.008, W.d, caps, tone, ("-y",) + tuple(hide))


def wblock(b, W, x, y, w, h, d, z=0.0, tone=0.0, hide=(), along=None):
    """A timber block on wall W with its grain along the longer side."""
    if (along or ("x" if w >= h else "y")) == "x":
        return plank(b, W, (x - w / 2, y), (x + w / 2, y), h, d, z, tone, (True, True), hide)
    return plank(b, W, (x, y - h / 2), (x, y + h / 2), w, d, z, tone, (True, True), hide)


def boards(s, z, width=0.1, pal=OAK, tone=0.5, var=0.12, seed=0, gap=0.008, length=None, f=1.0):
    """Painted boards running along z, side by side along s."""
    i = np.floor(s / width)
    x = s - (i + 0.5) * width
    r = hsh(i, seed + 0.3)
    endd = np.full_like(s, 9.0)
    if length:
        zz = z + r * length
        j = np.floor(zz / length)
        endd = np.minimum(zz - j * length, (j + 1) * length - zz)
        r = hsh(i, j, seed + 0.7)
    g = streaks(x, z, r, f)
    e = width / 2 - np.abs(x)
    v = tone + (r - 0.5) * 2 * var + g * 0.12
    v = v + 0.12 * (1 - sstep(gap, gap + 0.02, e)) * (x < 0) - 0.10 * (1 - sstep(gap, gap + 0.02, e)) * (x > 0)
    c = ramp3(pal, v)
    return over(c, rgb(pal[0]) * 0.7, (1 - sstep(gap * 0.3, gap * 1.3, np.minimum(e, endd))) * 0.9)


def rings(x, y, r, pal=CUT, tone=0.6, n=5, seed=0.0, bark=BARKP, rim=0.14):
    """End grain of a cut log; x, y from its centre."""
    a = np.arctan2(y, x)
    d = np.hypot(x, y) / r
    wob = (n2(np.cos(a) * 1.5 + seed * 9, np.sin(a) * 1.5, 1, 4) - 0.5) * 0.18
    dd = d + wob * (0.4 + d)
    ring_ = np.sin(dd * n * TAU)
    v = tone + 0.10 * ring_ - 0.12 * sstep(0.6, 1.0, ring_) - 0.08 * d + (n2(x * 40 + seed, y * 40, 1, 2) - 0.5) * 0.12
    # a split or two from the heart
    for k in range(2):
        ang = hsh(seed * 13 + k, 2.0) * TAU
        da = np.abs((a - ang + math.pi) % TAU - math.pi) * np.maximum(d, 0.05)
        v = v - 0.4 * (1 - sstep(0.02, 0.06, da)) * sstep(0.15 + 0.3 * k, 0.5 + 0.3 * k, d)
    c = ramp3(pal, v)
    if rim > 0:
        c = over(c, ramp3(bark, 0.35 + wob), sstep(1 - rim - 0.05, 1 - rim + 0.03, dd))
    return c


def barkv(u, v, r=0.0, girth=0.5, ridges=8, seed=0):
    """Value offset of furrowed bark. u around 0..1, v along."""
    a = u * TAU
    P = np.column_stack([np.cos(a) * girth / TAU + r * 13, np.sin(a) * girth / TAU, v + r * 5])
    w = fbm(P * [1, 1, 0.3], 10, 2, seed + 3) - 0.5
    off, d, gap, cid = voro((P + w[:, None] * 0.04) * [1, 1, 0.16], ridges / girth, seed + 4)
    furrow = 1 - sstep(0.04, 0.3, gap)
    return (cid - 0.5) * 0.2 + 0.22 * (0.5 - d) - 0.3 * furrow + w * 0.5 + off[:, 0] * 0.12


def logp(pal=BARKP, tone=0.5, ridges=7, cut=CUT, ctone=0.6, nr=4, var=0.16, rim=0.16):
    """Painter for round logs along local z in a Batch."""
    def paint(t, L):
        x, y, z = L.q[:, 0], L.q[:, 1], L.q[:, 2]
        r = L.h[:, 0]
        u = (np.arctan2(y, x) / TAU) % 1.0
        g = float(np.median(r)) * TAU
        v = tone + barkv(u, z, L.r, g, ridges) + (L.r - 0.5) * var + L.k[:, 0] + 0.08 * t.n[:, 2]
        c = ramp3(pal, v)
        end = np.abs(L.n[:, 2]) > 0.75
        if end.any():
            c[end] = rings(x[end], y[end], r[end], cut, ctone, nr, L.r[end] * 10, pal, rim)
        return c
    return paint


def log(b, a, c, r0, r1=None, seg=6, caps=(True, True), tone=0.0, ph=0.0, smooth=True):
    a, c = V(a), V(c)
    L = np.linalg.norm(c - a)
    M = axes(a, c)
    m = tube_([(0, 0, -L / 2), (0, 0, L / 2)], [r0, r1 or r0], seg, caps, smooth, ph, side=(1, 0, 0))
    return b.add(m, M, (a + c) / 2, h=(r0, r0, L / 2), k=(tone,))


def metalp(pal=IRONP, tone=0.45):
    def paint(t, L=None):
        v = tone + 0.25 * t.n[:, 2] + nz(t.p, 20, 6, 2) * 0.12
        if L is not None:
            v = v + 0.12 * L.up + L.k[:, 0]
        return ramp3(pal, v)
    return paint


def ropep(pal=HEMP, pitch=0.05):
    def paint(t, L):
        s = (L.b / pitch + L.a * 2) % 1.0
        return ramp3(pal, 0.25 + 0.5 * np.sin(s * math.pi) + 0.15 * t.n[:, 2])
    return paint


# ---------------------------------------------------------------- stone and plaster


def rubble(s, z, P, h=0.13, w=0.22, pal=FIELD, tone=0.55, seed=0, gap=0.012, span=6.0, var=0.22, round_=0.4, mortar=None, C=None, z0=0.0):
    """Rough fieldstone laid in uneven courses."""
    C = C or Courses(span, h, w, rows=int(4.5 / h) + 4, seed=seed, jitter=0.45, z0=z0 - 0.5)
    ws = (noise(P, 7, 31) - 0.5) * h * 0.35
    wz = (noise(P, 7, 32) - 0.5) * h * 0.3
    x, y, bw, bh, r, r2 = C.at(s + ws, z + wz)
    rad = np.minimum(bw, bh) * round_
    qx, qy = np.abs(x) - (bw / 2 - gap - rad), np.abs(y) - (bh / 2 - gap - rad)
    d = -(np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rad)
    d = d + (noise(P, 25, 33) - 0.5) * h * 0.12
    g = nz(P, 14, seed + 2, 2)
    pil = sstep(0, min(h, w) * 0.4, d)
    v = tone + (r - 0.5) * var + g * 0.07 + 0.14 * (y / (bh / 2)) + 0.10 * pil - 0.08
    v = v + 0.12 * (1 - sstep(0, h * 0.18, d)) * sstep(0, 0.5, y / (bh / 2))
    v = v - 0.12 * (1 - sstep(0, h * 0.2, d)) * sstep(0, -0.5, y / (bh / 2))
    c = ramp3(pal, v)
    c = c * (1 + (r2[:, None] - 0.5) * np.array([0.10, 0.02, -0.10]))
    m = col(mortar if mortar is not None else rgb(pal[0]) * 1.1, len(s)) * (1 + 0.15 * g)[:, None]
    return over(m, c, sstep(-0.004, 0.006, d))


def stonep(pal=FIELD, tone=0.55, var=0.1, edge=0.025, f=1.0):
    """Painter for single blocks in a Batch."""
    def paint(t, L):
        x, y, hx, hy, e = face_coords(L)
        g = nz(t.p, 12 * f, 2)
        v = tone + (L.r - 0.5) * 2 * var + L.k[:, 0] + g * 0.1 + 0.08 * L.up - 0.2 * np.maximum(t.n[:, 2], 0)
        rim = 1 - sstep(edge * 0.3, edge * (1.0 + noise(t.p, 25, 5)), e)
        v = v + rim * (0.16 * np.clip(L.up + 0.6 + t.n[:, 2], 0, 1) - 0.14 * np.clip(-L.up, 0, 1))
        v = v - 0.15 * sstep(-0.2, -0.9, t.n[:, 2])
        # joints across long blocks
        long_ = np.maximum(hx, hy)
        al = np.where(hx >= hy, x, y)
        nj = np.maximum(np.round(long_ * 2 / 0.24), 1)
        fj = ((al / long_ + 1) / 2 * nj) % 1
        v = v - 0.35 * (nj > 1) * (L.k[:, 1] > 0.5) * (1 - sstep(0.0, 0.012, np.minimum(fj, 1 - fj) * long_ * 2 / nj)) * (e > 0.01)
        c = ramp3(pal, v)
        return c * (1 + (hsh(L.r * 77, 1.0)[:, None] - 0.5) * np.array([0.08, 0.0, -0.08]))
    return paint


def sblock(b, c, size, bev=0.02, hide=("-z",), tone=0.0, M=None, jit=0.0, joints=0.0):
    h = V(size) / 2
    m = cbox(h, bev, hide, 0.5, edges=False)
    if jit:
        m = jitter(m, jit, b.rng)
    return b.add(m, M, c, h=h, k=(tone, joints))


def wstone(b, W, x, y, w, h, d=0.025, tone=0.0, z=0.0, jit=0.006, taper=0.82):
    """A stone standing proud of wall W."""
    o = rect(w, h, jit=jit, rng=b.rng)
    m = prism(o, d, d, soft=0.6) if taper is None else extrude(o, -0.005, d, taper=taper)
    return b.add(m, W.M, W(x, y, z), h=(w / 2, h / 2, d), k=(tone,))


def plaster(P, pal=PLASTER, tone=0.6, seed=0):
    g = nz(P, 5, seed) * 0.10 + nz(P, 22, seed + 4, 2) * 0.05
    return ramp3(pal, tone + g)


def framing(c, x, y, segs, pal=DARKOAK, tone=0.5, seed=0, shadow=0.35):
    """Paint timbers [(x0, y0, x1, y1, half width)] over colour c."""
    d = np.full_like(x, 9.0); val = np.zeros_like(x); sh = np.zeros_like(x)
    for i, (x0, y0, x1, y1, hw) in enumerate(segs):
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy); ux, uy = dx / L, dy / L
        al = (x - x0) * ux + (y - y0) * uy
        ac = -(x - x0) * uy + (y - y0) * ux
        e = np.maximum(np.abs(ac) - hw, np.maximum(-al, al - L))
        near = (e < 0.08)
        if not near.any():
            continue
        # which way across points up
        upk = ux if abs(ux) > 0.3 else 0.5
        take = near & (e < d)
        if take.any():
            g = streaks(ac[take], al[take], np.full(take.sum(), (i * 0.37 + seed * 0.11) % 1))
            k = ac[take] / hw * (1 if upk > 0 else -1)
            val[take] = tone + g * 0.12 + 0.14 * k + (float(hsh(i, seed + 0.5)) - 0.5) * 0.12 + 0.1 * sstep(0.6, 0.95, k)
        d = np.minimum(d, e)
        es = np.maximum(np.abs(-(x - x0) * uy + (y + 0.02 - y0) * ux) - hw, np.maximum(-al, al - L))
        sh = np.maximum(sh, 1 - sstep(0, 0.04, np.minimum(e, es)))
    c = dim(c, sh * shadow)
    return over(c, ramp3(pal, val), fill(d, 0.005))


# ---------------------------------------------------------------- roofs


def strawv(x, y, seed=0, f=1.0, layer=0):
    """Value offset of combed straw. x across, y down the slope."""
    h1, A1, X1, I1, _, _ = strokes(x, y * 0.6, 11 * f, seed, 1.5, 0.55, 0.0, 0.12, 0.8, layer=layer)
    h2, A2, X2, I2, _, _ = strokes(x, y * 0.5, 26 * f, seed + 3, 1.6, 0.4, 0.0, 0.15, 0.8, layer=layer)
    fine = n2(x * 110 * f, y * 6 * f, 1, seed + 5) - 0.5
    v = h1 * ((I1 - 0.5) * 0.2 + 0.12 * A1 - 0.10 * np.abs(X1)) - (1 - h1) * 0.12
    v = v + h2 * ((I2 - 0.5) * 0.2 + 0.10 * A2) - (1 - h2) * 0.08 + fine * 0.35
    return v


def shinglev(x, y, w=0.16, h=0.2, seed=0, tone=0.5, var=0.24, pal=SHINGLE):
    """Rows of wooden shingles. x across, y down the slope from the top of
    a row at multiples of h."""
    row = np.floor(y / h)
    fy = y / h - row
    off = hsh(row, seed + 0.2) * 3
    u = x / w + off
    # uneven widths
    u = u + 0.18 * np.sin(u * 2.1 + row * 1.7)
    ci = np.floor(u); fx = u - ci
    r = hsh(row, ci, seed + 1.3); r2 = hsh(row, ci, seed + 7.1)
    g = n2(x * 60 + r * 20, y * 6, 1, seed) - 0.5
    v = tone + (r - 0.5) * var + g * 0.25 + 0.22 * (fy - 0.5)
    v = v - 0.28 * (1 - sstep(0.0, 0.4, fy)) + 0.16 * sstep(0.82, 0.95, fy)
    v = v + (fx - 0.5) * 0.08 * np.sign(r2 - 0.5)
    c = ramp3(pal, v)
    c = c * (1 + (r2[:, None] - 0.5) * np.array([0.12, 0.02, -0.08]))
    # weathering in broad patches
    c = over(c, c * np.array([0.9, 0.95, 1.0]), sstep(0.0, 0.8, nz2(x, y, 2.5, seed + 5)) * 0.8)
    e = (0.5 - np.abs(fx - 0.5)) * w
    return over(c, rgb(pal[0]) * 0.6, (1 - sstep(0.004, 0.012, e)) * 0.9)


class Gable:
    """Pitched roof with its ridge along y. v runs 0 at the ridge to 1 at
    the eave."""

    def __init__(self, W, y0, y1, ze, zr, cx=0.0, bow=0.0, sag=0.0):
        self.W, self.y0, self.y1, self.ze, self.zr, self.cx, self.bow, self.sag = W, y0, y1, ze, zr, cx, bow, sag
        self.L = math.hypot(W, zr - ze)

    def D(self, s):
        return V(s * self.W, 0, self.ze - self.zr) / self.L

    def N(self, s):
        return V(s * (self.zr - self.ze), 0, self.W) / self.L

    def at(self, s, y, v, h=0.0):
        u = min(max((y - self.y0) / (self.y1 - self.y0), 0), 1)
        vc = min(max(v, 0), 1)
        lift = self.bow * math.sin(math.pi * vc) - self.sag * math.sin(math.pi * u) * (1 - 0.6 * vc)
        return V(self.cx, y, self.zr) + self.D(s) * (v * self.L) + self.N(s) * (h + lift)

    def z(self, x):
        return self.zr + (self.ze - self.zr) * abs(x - self.cx) / self.W

    def under(self, P):
        """Distance below the roof plane."""
        return (self.zr + (self.ze - self.zr) * np.abs(P[:, 0] - self.cx) / self.W) - P[:, 2]


def thatch(K, G, rows=4, th=0.12, cols=10, jag=0.05, seed=1, pal=THATCH, tone=0.55, lap=0.3, texel=1.0, f=1.0, under=0.06, sides=(1, -1), roll=0.08):
    """Overlapping courses of thatch down both slopes, rolled over at the
    gable ends."""
    rng = np.random.default_rng(seed)
    ms = []
    span = 1.0 / rows
    for s in sides:
        for i in range(rows):
            last = i == rows - 1
            a = span * i - (span * lap if i else 0.03)
            b = span * (i + 1) + span * 0.12
            ext = 0.03 * rng.uniform(0, 1) + (0.02 if last else 0)
            y0, y1 = G.y0 - ext, G.y1 + ext
            ys = np.linspace(y0 + roll, y1 - roll, cols + 1)
            ys[1:-1] += rng.uniform(-0.3, 0.3, cols - 1) * (ys[1] - ys[0])
            hem = np.array([(0.9 if (k + i) % 2 else -0.5) * rng.uniform(0.2, 1.3) for k in range(cols + 1)]) * jag / G.L
            puff = th * rng.uniform(0.85, 1.15, cols + 1)
            lay = (i * 2 + (s > 0)) * 10.0 + 5
            low = -under if last else -0.01
            prof = [(0.0, 0.05 if i else 0.6, 0.0, 0.0), (0.6, 1.0, 0.3, 0.6), (1.0, 0.8, 1.0, 1.0), (0.96, None, 0.7, 1.3)]
            P, U = [], []
            for q, hh, j, uq in prof:
                row, ur = [], []
                for k in range(-1, cols + 2):
                    kk = min(max(k, 0), cols)
                    v = lerp(a, b, q) + hem[kk] * j
                    h = low if hh is None else puff[kk] * hh
                    y = ys[kk]
                    if k != kk:
                        y = y0 if k < 0 else y1
                        h = low if hh is None else min(h, th * 0.15) - 0.01
                        v -= 0.02 * q
                    row.append(G.at(s, y, v, h))
                    ur.append((y + lay + (0 if k == kk else (-0.08 if k < 0 else 0.08)), uq))
                P.append(row); U.append(ur)
            P = np.array(P); U = np.array(U)
            ms.append(sheetm(P, U, G.N(s) + G.D(s) * 0.3))
            if last:
                for k, sg in ((0, -1), (cols + 2, 1)):
                    pts = list(P[:, k]) + [G.at(s, P[0, k, 1], a, low)]
                    ms.append(quadm(pts, (0, sg, 0), [(p[2] + lay, 1.2) for p in pts]))

    def paint(t):
        lay = np.floor(t.u / 10)
        x = t.u - lay * 10 - 5
        q = t.v
        # ragged bundles along the hem
        rag = (n2(x * 14 + lay, lay * 1.0, 1, seed) - 0.5) * 0.3 + (n2(x * 50 + lay, lay * 2.0, 1, seed + 1) - 0.5) * 0.2
        qq = q + rag
        v = tone + strawv(x, q * span * G.L * 1.3 + lay * 3.1, seed, f, lay)
        v = v + 0.18 * (np.clip(q, 0, 1) - 0.5) - 0.26 * (1 - sstep(0.12, 0.5, qq))
        v = v + nz(t.p, 3, seed) * 0.08
        v = v - 0.35 * sstep(0.98, 1.3, qq)
        c = ramp3(pal, v)
        # weathered patches
        return over(c, c * np.array([0.86, 0.9, 0.8]), sstep(0.2, 0.7, nz(t.p, 2.5, seed + 9)) * 0.6)
    K.surf(ms, paint, texel=texel, ao=0.5, lift=0.25)


def shingle_roof(K, G, rows=5, th=0.05, cols=4, seed=1, pal=SHINGLE, tone=0.55, w=0.17, texel=1.0, under=0.04, sides=(1, -1), jag=0.02):
    """Stepped courses of wooden shingles."""
    rng = np.random.default_rng(seed)
    ms = []
    span = 1.0 / rows
    for s in sides:
        for i in range(rows):
            last = i == rows - 1
            a, b = span * i, span * (i + 1) + 0.01
            ys = np.linspace(G.y0, G.y1, cols + 1)
            hem = rng.uniform(-1, 1, cols + 1) * jag / G.L
            lay = (s > 0) * 10.0 + 5
            top = [G.at(s, y, a, 0.0) for y in ys]
            mid = [G.at(s, y, b + hem[k], th) for k, y in enumerate(ys)]
            low = [G.at(s, y, b + hem[k], -under if last else -0.005) for k, y in enumerate(ys)]
            U = lambda q: [(y + lay, (i + q) * 1.0) for y in ys]
            ms.append(sheetm([top, mid], [U(0), U(1)], G.N(s), smooth=False))
            ms.append(sheetm([mid, low], [U(1.0), U(1.0)], G.D(s), smooth=False))
            m = ms[-1]; m.uv[:, 0] += 20
            for k, sg in ((0, -1), (cols, 1)):
                pts = [top[k], mid[k], low[k], G.at(s, ys[k], a, -under)]
                ms.append(quadm(pts, (0, sg, 0), (40.0, 0.5)))
    rh = span * G.L

    def paint(t):
        x = (t.u % 10) - 5 + np.floor(t.u / 10) * 3.3
        c = shinglev(x, np.minimum(t.v, rows - 0.001) * rh, w, rh, seed, tone, pal=pal)
        c = scale(c, 1 + nz(t.p, 3, seed) * 0.08)
        edge = t.u > 19
        c[edge] = ramp3(pal, tone - 0.25 + nz(t.p[edge], 30, 2, 1) * 0.1) if edge.any() else c[edge]
        c[t.u > 39] = ramp3(pal, 0.25)
        return c
    K.surf(ms, paint, texel=texel, ao=0.6, lift=0.2)


def soffit(K, G, inset_x, h=-0.03, color="#2e1e12", sides=(1, -1)):
    """Underside of the overhangs of a gable roof."""
    ms = []
    for s in sides:
        v0 = inset_x / G.W
        pts = [G.at(s, G.y0, 0.0 if inset_x <= 0 else v0, h), G.at(s, G.y1, 0.0 if inset_x <= 0 else v0, h), G.at(s, G.y1, 1.0, h), G.at(s, G.y0, 1.0, h)]
        ms.append(quadm(pts, -G.N(s)))
    K.surf(ms, lambda t: boards(t.y, t.x, 0.14, tone=0.2) * 0.8 if color is None else scale(col(color, len(t.x)), 1 + nz(t.p, 10) * 0.2), texel=0.3, ao=0.3)


# ---------------------------------------------------------------- ground cover


def grassv(P, seed=0, f=1.0):
    x, y = P[:, 0] + P[:, 2] * 0.7, P[:, 1] + P[:, 2] * 0.5
    h1, A1, X1, I1, _, _ = strokes(x, y, 14 * f, seed, 1.2, 0.5, 0.6, 1.2, 0.6)
    h2, A2, X2, I2, _, _ = strokes(x, y, 30 * f, seed + 2, 1.3, 0.4, -0.4, 1.0, 0.6)
    return nz(P, 3 * f, seed) * 0.12 + h1 * ((I1 - 0.5) * 0.2 + 0.1 * A1) - (1 - h1) * 0.1 + h2 * ((I2 - 0.5) * 0.16 + 0.1 * A2) - (1 - h2) * 0.08


def snowc(t, tone=0.62, seed=0, f=1.0, extra=0.0):
    g = nz(t.p, 5 * f, seed) * 0.10 + nz(t.p, 18 * f, seed + 3, 2) * 0.04
    return ramp3(SNOWP, tone + g + 0.3 * (t.n[:, 2] - 0.6) + extra)


# ---------------------------------------------------------------- faceted rock


def hull(pts):
    """Convex hull of a few points: triangles (index triples) wound outward."""
    P = np.asarray(pts, float)
    n = len(P)
    i0 = int(P[:, 0].argmin()); i1 = int(np.linalg.norm(P - P[i0], axis=1).argmax())
    e = norm(P[i1] - P[i0])
    q = P - P[i0]
    i2 = int(np.linalg.norm(q - np.outer(q @ e, e), axis=1).argmax())
    nn = norm(np.cross(P[i1] - P[i0], P[i2] - P[i0]))
    i3 = int(np.abs(q @ nn).argmax())
    ctr = P[[i0, i1, i2, i3]].mean(0)
    eps = 1e-7 * max(1.0, np.ptp(P, 0).max())

    def mk(a, b, c):
        fn = norm(np.cross(P[b] - P[a], P[c] - P[a]))
        if fn @ (P[a] - ctr) < 0:
            b, c, fn = c, b, -fn
        return (a, b, c, fn, fn @ P[a])
    F = [mk(i0, i1, i2), mk(i0, i1, i3), mk(i0, i2, i3), mk(i1, i2, i3)]
    for i in range(n):
        if i in (i0, i1, i2, i3):
            continue
        vis = [f for f in F if f[3] @ P[i] - f[4] > eps]
        if not vis:
            continue
        edges = set()
        for a, b, c, _, _ in vis:
            edges |= {(a, b), (b, c), (c, a)}
        ids = {id(f) for f in vis}
        F = [f for f in F if id(f) not in ids]
        for a, b in edges:
            if (b, a) not in edges:
                fn = norm(np.cross(P[b] - P[a], P[i] - P[a]))
                F.append((a, b, i, fn, fn @ P[a]))
    return [f[:3] for f in F]


class Rocks:
    """A set of faceted stones sharing one painter. Each facet knows its
    outline, so that its edges can catch painted light."""

    def __init__(self, seed=0):
        self.rng = np.random.default_rng(seed)
        self.F = Faces()
        self.facets = []   # (origin, ex, ey, 2d outline, stone, kind)
        self.stones = []   # (centre, half size, random, tone, kind)
        self.vols = []     # convex bodies (stone, normals, offsets) that hide what lies inside them

    def stone(self, c, h, tone=0.0, kind=0.0):
        self.stones.append((V(c), V(h), self.rng.random(), tone, kind))
        return len(self.stones) - 1

    def facet(self, si, P, out=None, N=None, kind=0.0, tris=None):
        P = np.asarray(P, float)
        fn = fnorm(P)
        if np.linalg.norm(fn) < 1e-10:
            return
        if out is not None and fn @ np.asarray(out, float) < 0:
            P = P[::-1]; fn = -fn
            if N is not None and np.ndim(N) == 2:
                N = np.asarray(N)[::-1]
            if tris is not None:
                tris = None
        fn = norm(fn)
        M = facing(fn)
        o = P.mean(0)
        q = (P - o) @ M
        k = len(self.facets)
        self.facets.append((o, M[:, 0], M[:, 1], q[:, :2], si, kind, fn))
        if tris is None and len(P) > 4:
            tris = triangulate(q[:, :2]) if area2(q[:, :2]) > 0 else None
        self.F.poly(P, fn if N is None else N, (float(k), 0.0), tris)

    def hull(self, pts, tone=0.0, kind=0.0, floor=None, soft=0.0, drop=None, merge=8.0):
        """A stone from the convex hull of pts. Faces wholly below `floor`
        or facing down are dropped."""
        pts = np.asarray(pts, float)
        T = np.array(hull(pts))
        used = np.unique(T)
        lo, hi = pts[used].min(0), pts[used].max(0)
        c, h = (lo + hi) / 2, np.maximum((hi - lo) / 2, 1e-3)
        si = self.stone(c, h, tone, kind)
        tv = pts[T]
        fn = norm(np.cross(tv[:, 1] - tv[:, 0], tv[:, 2] - tv[:, 0]))
        ar = np.linalg.norm(np.cross(tv[:, 1] - tv[:, 0], tv[:, 2] - tv[:, 0]), axis=1)
        alive = np.ones(len(T), bool)
        alive &= fn[:, 2] > -0.75
        if floor is not None:
            alive &= tv[:, :, 2].max(1) > floor
        if drop is not None:
            alive &= ~drop(tv.mean(1), fn)
        vn = vnormals(pts, T)
        self.volume(si, tv, fn)
        # group nearly coplanar neighbours into facets
        grp = -np.ones(len(T), int)
        emap = {}
        for i, t in enumerate(T):
            for a in range(3):
                emap[(t[a], t[(a + 1) % 3])] = i
        cs = math.cos(math.radians(merge))
        for i in np.argsort(-ar):
            if grp[i] >= 0 or not alive[i]:
                continue
            grp[i] = i; stack = [i]; members = [i]
            while stack:
                j = stack.pop()
                t = T[j]
                for a in range(3):
                    o = emap.get((t[(a + 1) % 3], t[a]))
                    if o is not None and grp[o] < 0 and alive[o] and fn[o] @ fn[i] > cs:
                        grp[o] = i; stack.append(o); members.append(o)
            gn = norm((fn[members] * ar[members, None]).sum(0))
            M = facing(gn)
            vs = np.unique(T[members])
            o3 = pts[vs].mean(0)
            edges = []
            for j in members:
                t = T[j]
                for a in range(3):
                    o = emap.get((t[(a + 1) % 3], t[a]))
                    if o is None or grp[o] != i:
                        edges.append((t[a], t[(a + 1) % 3]))
            E = ((pts[np.array(edges)] - o3) @ M)[..., :2]
            k = len(self.facets)
            self.facets.append((o3, M[:, 0], M[:, 1], E, si, 0.0, gn))
            for j in members:
                N = norm(lerp(np.broadcast_to(fn[j], (3, 3)), vn[T[j]], soft)) if soft else fn[j]
                self.F.poly(pts[T[j]], N, (float(k), 0.0))
        return si

    def volume(self, si, tv, fn):
        d = (fn * tv[:, 0]).sum(1)
        _, first = np.unique(np.round(np.column_stack([fn, d]) * 50).astype(int), axis=0, return_index=True)
        self.vols.append((si, fn[first], d[first]))

    def block_of(self, si, pts):
        """The convex body of stone si, which hides facets buried in it."""
        pts = np.asarray(pts, float)
        tv = pts[np.array(hull(pts))]
        self.volume(si, tv, norm(np.cross(tv[:, 1] - tv[:, 0], tv[:, 2] - tv[:, 0])))

    def solid(self, rings, tone=0.0, kind=0.0, top=True, skip=None, apex=None, topkind=0.0, soft=0.0, c=None, bot=False, vol=True):
        """A stone from stacked rings [rows, cols, 3] going up, counter
        clockwise seen from above. skip(i, j, centre, normal) drops quads."""
        R = np.asarray(rings, float)
        allp = R.reshape(-1, 3)
        if apex is not None:
            allp = np.vstack([allp, V(apex)])
        lo, hi = allp.min(0), allp.max(0)
        ctr, h = (lo + hi) / 2, np.maximum((hi - lo) / 2, 1e-3)
        si = self.stone(ctr if c is None else c, h, tone, kind)
        nr, nc, _ = R.shape
        if area2(R[0][:, :2]) < 0:
            R = R[:, ::-1]
        if vol:
            # the body shrunk a little, so that only surely buried facets go
            q = allp - ctr
            self.block_of(si, ctr + q * [0.9, 0.9, 0.97])
        vn = None
        if soft:
            vn = sheetm(R, wrap=True).n.reshape(R.shape)
        for i in range(nr - 1):
            for j in range(nc):
                k = (j + 1) % nc
                Q = np.array([R[i, j], R[i, k], R[i + 1, k], R[i + 1, j]])
                fn = norm(fnorm(Q))
                if skip is not None and skip(i, j, Q.mean(0), fn):
                    continue
                N = norm(lerp(np.broadcast_to(fn, (4, 3)), np.array([vn[i, j], vn[i, k], vn[i + 1, k], vn[i + 1, j]]), soft)) if soft else None
                self.facet(si, Q, None, N)
        if apex is not None:
            for j in range(nc):
                k = (j + 1) % nc
                Q = np.array([R[-1, j], R[-1, k], V(apex)])
                fn = norm(fnorm(Q))
                if skip is not None and skip(nr - 1, j, Q.mean(0), fn):
                    continue
                self.facet(si, Q, None, None, topkind)
        elif top:
            self.facet(si, R[-1], UP, None, topkind)
        if bot:
            self.facet(si, R[0], -UP)
        return si

    def mesh(self, cull=False):
        m = self.F.mesh()
        if not cull:
            return m
        t = m.v[m.f]
        si = np.array([f[4] for f in self.facets])[np.round(m.uv[m.f[:, 0], 0]).astype(int)]
        ctr = t.mean(1, keepdims=True)
        fn = norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]))
        S = np.concatenate([ctr, lerp(t, ctr, 0.12)], 1) + fn[:, None] * 0.01
        hid = np.zeros(S.shape[:2], bool)
        for o, N, D in self.vols:
            inside = ((S.reshape(-1, 3) @ N.T) <= D).all(1).reshape(hid.shape)
            hid |= inside & (si != o)[:, None]
        return keep(m, ~hid.all(1))

    def look(self, t):
        """Per texel facet data."""
        k = np.clip(np.round(t.u).astype(int), 0, len(self.facets) - 1)
        n = len(k)
        L = type("L", (), {})()
        L.e = np.zeros(n); L.up = np.zeros(n); L.fx = np.zeros(n); L.fy = np.zeros(n)
        L.en = np.zeros(n); L.fh = np.zeros(n); L.fw = np.zeros(n)
        order = np.argsort(k, kind="stable")
        ks, start = np.unique(k[order], return_index=True)
        end = np.append(start[1:], n)
        for kk, a, b in zip(ks, start, end):
            o, ex, ey, E, si, kind, fn = self.facets[kk]
            idx = order[a:b]
            d = t.p[idx] - o
            x, y = d @ ex, d @ ey
            if E.ndim == 2:
                E = np.stack([E, np.roll(E, -1, 0)], 1)
            best = np.full(len(idx), 9.0); en = np.zeros(len(idx))
            for (ax, ay), (bx, by) in E:
                dx, dy = bx - ax, by - ay
                l2 = dx * dx + dy * dy
                if l2 < 1e-12:
                    continue
                s = np.clip(((x - ax) * dx + (y - ay) * dy) / l2, 0, 1)
                px, py = ax + s * dx - x, ay + s * dy - y
                dd = np.sqrt(px * px + py * py)
                m = dd < best
                best[m] = dd[m]
                # outward direction of the edge in the facet plane
                en[m] = -dx / math.sqrt(l2)
            L.e[idx] = best; L.en[idx] = en; L.fx[idx] = x; L.fy[idx] = y
            L.fh[idx] = max(np.abs(E[..., 1]).max(), 1e-3); L.fw[idx] = max(np.abs(E[..., 0]).max(), 1e-3)
        fs = np.array([f[4] for f in self.facets]); fk = np.array([f[5] for f in self.facets])
        S = np.array([np.concatenate([s[0], s[1], s[2:]]) for s in self.stones])
        si = fs[k]
        L.si, L.fkind, L.k = si, fk[k], k
        L.fr = hsh(k, 3.7)
        L.c, L.h = S[si, :3], S[si, 3:6]
        L.r, L.tone, L.kind = S[si, 6], S[si, 7], S[si, 8]
        L.q = (t.p - L.c) / L.h
        L.fn = np.array([f[6] for f in self.facets])[k]
        return L

    def emit(self, K, painter, cull=False, **kw):
        return K.surf(self.mesh(cull), lambda t: painter(t, self.look(t)), **kw)


def rockv(t, L, tone=0.5, f=1.0, edge=0.03, seed=0, strata=0.0, cracks=0.5, facet=0.12, grad=0.14, stretch=0.6, split=0.0, joints=0.0):
    """Value of painted rock on faceted stones."""
    P = t.p * f
    big = nz(P, 3, seed) ; mid = nz(P * [1, 1, 0.7], 11, seed + 3, 2)
    fine = noise(P, 45, seed + 8) - 0.5
    off, d1, gap, cid = voro((P + mid[:, None] * 0.02) * [1, 1, stretch], 7, seed + 2)
    v = tone + L.tone + (L.r - 0.5) * 0.12 + (L.fr - 0.5) * facet + big * 0.08 + mid * 0.08 + fine * 0.08
    v = v + (cid - 0.5) * 0.10 + off[:, 2] * 0.12
    v = v + grad * np.clip(L.q[:, 2], -1, 1) + 0.10 * np.clip(L.fy / L.fh, -1, 1) * (1 - np.abs(L.fn[:, 2]))
    v = v - 0.04 * np.maximum(L.fn[:, 2], 0)
    if cracks:
        v = v - 0.22 * cracks * (1 - sstep(0.0, 0.07, gap)) * sstep(-0.2, 0.3, mid + big * 0.5)
    if split:
        # one or two deep fissures across each stone
        a = L.r * 40
        nn = norm(np.column_stack([np.cos(a), np.sin(a), 0.5 * np.sin(a * 1.7)]))
        q = (t.p - L.c) / L.h
        dd = (q * nn).sum(1) - (hsh(L.r * 13, 1.0) - 0.5) * 0.6 + mid * 0.12 + big * 0.1
        on = sstep(-0.3, 0.2, (q * np.column_stack([-nn[:, 1], nn[:, 0], nn[:, 2]])).sum(1) + 0.3) * split
        w = 0.035
        v = v - 0.35 * on * (1 - sstep(0, w, np.abs(dd))) + 0.12 * on * sstep(w, w * 1.6, dd) * (1 - sstep(w * 1.6, w * 3, dd))
    if joints:
        # cross joints breaking each column into blocks
        jz = (t.z + L.r * 3 + ((t.x - L.c[:, 0]) + (t.y - L.c[:, 1])) * (L.r - 0.5) * 0.8 + mid * 0.03) / (joints * (0.8 + 0.6 * L.r))
        fj = jz - np.floor(jz)
        on = (hsh(np.floor(jz), L.r * 50) > 0.35) * (np.abs(L.fn[:, 2]) < 0.6)
        v = v - 0.3 * on * (1 - sstep(0.0, 0.07, fj)) + 0.14 * on * sstep(0.86, 0.98, fj) + 0.1 * on * (fj - 0.5)
    if strata:
        s = (t.z * f * 9 + t.x * 1.5 + big * 0.8 + mid * 0.3)
        fr = s - np.floor(s)
        v = v + strata * (0.10 * (fr - 0.5) - 0.16 * (1 - sstep(0.0, 0.12, fr))) * sstep(-0.6, 0.2, mid + 0.3)
    if edge:
        w = edge * (0.6 + 0.9 * noise(P, 18, seed + 5))
        rim = 1 - sstep(w * 0.3, w * 1.3, L.e)
        upf = np.where(np.abs(L.fn[:, 2]) > 0.8, 0.7, L.en)
        v = v + rim * (0.20 * np.clip(upf + 0.35, 0, 1) - 0.10 * np.clip(-upf, 0, 1))
    return v


def mossmask(t, L, amt=0.5, seed=0, f=1.0):
    P = t.p * f
    a = nz(P, 5, seed + 21); b = nz(P * [1, 1, 0.4], 12, seed + 22, 2)
    return t.n[:, 2] * 0.55 + 0.25 * np.clip(L.q[:, 2], -1, 1) + a * 0.35 + b * 0.2 + (amt - 0.5) * 1.2


def mossc(t, k, pal=MOSS, seed=0, f=1.0, tone=0.45):
    P = t.p * f
    o2, d2, g2, c2 = voro(P, 28, seed + 4)
    v = tone + 0.25 * t.n[:, 2] + (c2 - 0.5) * 0.25 + o2[:, 2] * 0.35 + (0.5 - d2) * 0.3 + nz(P, 6, seed + 9) * 0.12
    v = v - 0.22 * (1 - sstep(0.0, 0.2, k))
    return ramp3(pal, v)


def rockp(pal=WARMROCK, tone=0.5, moss=0.0, mosspal=MOSS, seed=0, f=1.0, foot=0.25, **kw):
    def paint(t, L):
        v = rockv(t, L, tone, f, seed=seed, **kw)
        c = ramp3(pal, v)
        c = c * (1 + (hsh(L.r * 91, 2.0)[:, None] - 0.5) * np.array([0.08, 0.0, -0.08]))
        # cool in the hollows, warm on the lit planes
        c = c * (1 + np.clip(v - tone, -0.4, 0.4)[:, None] * np.array([0.12, 0.0, -0.14]))
        if moss > 0:
            k = mossmask(t, L, moss, seed, f) - 0.5
            # keep to slopes that winter snow will cover
            k = np.minimum(k, (t.n[:, 2] - 0.72 + nz(t.p * f, 14, seed + 23, 1) * 0.08) * 1.5)
            c = dim(c, 0.3 * sstep(-0.1, 0.0, k))
            c = over(c, mossc(t, k, mosspal, seed, f), sstep(0.0, 0.04, k))
        if foot:
            c = dim(c, foot * (1 - sstep(-0.02, 0.18, t.z)))
        return c
    return paint


def polytope(planes, tol=0.02):
    """Corners of the convex body behind planes [(normal, offset)]."""
    N = np.array([p[0] for p in planes], float); D = np.array([p[1] for p in planes], float)
    i, j, k = np.array([(a, b, c) for a in range(len(N)) for b in range(a + 1, len(N)) for c in range(b + 1, len(N))]).T
    A = np.stack([N[i], N[j], N[k]], 1); d = np.stack([D[i], D[j], D[k]], 1)
    ok = np.abs(np.linalg.det(A)) > 1e-6
    X = np.linalg.solve(A[ok], d[ok][..., None])[..., 0]
    X = X[(X @ N.T <= D + 1e-6).all(1)]
    out = []
    for x in X:
        if not out or np.linalg.norm(np.array(out) - x, axis=1).min() > tol:
            out.append(x)
    return np.array(out)


def worn_pts(c, r, seed=0, sides=7, rough=0.1, yaw=0.0, tilt=(0, 0), flat=0.92, floor=-0.1, rings_=((0.05, 1.0, 1.0), (0.6, 0.85, 1.0), (1.1, 0.5, 1.0)), boxy=1.0):
    """Corners of a weathered boulder: rings of cutting planes around an
    ellipsoid. rings_: (elevation, share of sides, depth)."""
    rng = np.random.default_rng(seed)
    r = V(r); c = V(c)
    M = rotm(tilt[0], tilt[1], yaw)
    pl = []

    def cut(d, depth):
        w = M @ (norm(d) / r)
        l = np.linalg.norm(w)
        pl.append((w / l, depth / l + (w / l) @ c))
    ph = rng.uniform(0, TAU)
    for k, (el, share, dep) in enumerate(rings_):
        n = max(3, int(round(sides * share)))
        for i in range(n):
            a = ph + TAU * (i + 0.5 * k + rng.uniform(-0.25, 0.25)) / n
            e = el + rng.uniform(-0.12, 0.12)
            cut((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)), dep * boxy + rough * rng.uniform(-1.2, 0.5))
    cut((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), 1), flat)
    pl.append((V(0, 0, -1), -floor))
    return polytope(pl, r.min() * 0.16)


def col_rings(c, r, levels, seg=6, seed=0, rough=0.15, ph=None, sy=1.0, yaw=0.0, jit=0.2):
    """Rings of a rock column. levels: [(z, scale, dx, dy, tiltx, tilty)]."""
    rng = np.random.default_rng(seed)
    ph = rng.uniform(0, TAU) if ph is None else math.radians(ph)
    a = ph + (np.arange(seg) + rng.uniform(-jit, jit, seg)) * TAU / seg
    k = 1 + rough * rng.uniform(-1, 1, seg)
    ca, sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    out = []
    for lv in levels:
        lv = tuple(lv) + (0,) * (6 - len(lv))
        z, s, dx, dy, tx, ty = lv
        x = np.cos(a) * k * r * s; y = np.sin(a) * k * r * s * sy
        X = x * ca - y * sa; Y = x * sa + y * ca
        out.append(np.stack([c[0] + dx + X, c[1] + dy + Y, z + tx * X + ty * Y], 1))
    return np.array(out)


def cobble(R, c, r, seg=5, seed=0, floor=-0.05, yaw=0.0, tone=0.0, soft=0.4, top=0.6, mid=0.55, kind=0.0, lean=(0, 0), foot=0.95):
    """A cheap rounded stone of two rings and a cap: 6 * seg - 2 triangles,
    or 4 * seg - 2 without the middle ring."""
    rng = np.random.default_rng(seed)
    r = V(r)
    a = math.radians(yaw) + (np.arange(seg) + rng.uniform(-0.2, 0.2, seg)) * TAU / seg
    k = rng.uniform(0.85, 1.1, seg)
    tx, ty = rng.uniform(-0.25, 0.25, 2)

    def ring(s, z, sh=0.0):
        x = np.cos(a + sh) * k * r[0] * s; y = np.sin(a + sh) * k * r[1] * s
        f = max(z, 0) / r[2]
        return np.stack([c[0] + x + lean[0] * f, c[1] + y + lean[1] * f, c[2] + z + (tx * x + ty * y) * f], 1)
    A = ring(foot, 0); A[:, 2] = floor
    rings_ = [A, ring(1.0, r[2] * mid), ring(top, r[2], 0.25)] if mid else [A, ring(top, r[2], 0.25)]
    return R.solid(rings_, tone, kind, soft=soft, vol=False)


def pebble_(R, c, r, seed=0, floor=-0.03, seg=5, yaw=0.0, tone=0.0):
    """A small rounded stone: a ring and a twisted, smaller crown."""
    rng = np.random.default_rng(seed)
    r = V(r)
    a = math.radians(yaw) + (np.arange(seg) + rng.uniform(-0.2, 0.2, seg)) * TAU / seg
    k = rng.uniform(0.85, 1.12, seg)
    A = np.stack([c[0] + np.cos(a) * k * r[0], c[1] + np.sin(a) * k * r[1], np.full(seg, floor)], 1)
    b = a + TAU / seg / 2
    B = np.stack([c[0] + np.cos(b) * k * r[0] * 0.62, c[1] + np.sin(b) * k * r[1] * 0.62, c[2] + r[2] * rng.uniform(0.8, 1.05, seg)], 1)
    si = R.stone((c[0], c[1], (floor + r[2]) / 2), (r[0], r[1], (r[2] - floor) / 2), tone)
    ctr = V(c[0], c[1], -r[2] * 0.2)
    N = lambda p: norm((p - ctr) / [r[0], r[1], r[2]])
    for j in range(seg):
        q = (j + 1) % seg
        for T in ((A[j], A[q], B[j]), (A[q], B[q], B[j])):
            T = np.array(T)
            fn = norm(fnorm(T))
            R.facet(si, T, None, norm(lerp(np.broadcast_to(fn, (3, 3)), N(T), 0.6)))
    R.facet(si, B, UP, norm(N(B) + UP))
    return si


# ---------------------------------------------------------------- fittings
GLOWP = ("#7a3a0c", "#b0641a", "#d08a2c", "#e0a848", "#ecc070")


def arch_sd(x, y, w, h, rise=None):
    """Distance to an arched opening standing on y = 0."""
    R, cz, a0 = arch_geom(w, h, rise)
    spring = cz + R * math.sin(a0)
    body = sd_box(x, y, 0, spring / 2, w / 2, spring / 2)
    top = np.maximum(np.hypot(x, y - cz) - R, spring - y - 0.01)
    return np.minimum(body, np.maximum(top, np.abs(x) - w / 2))


def band_(outer, inner, d, z0=0.0, closed=False, inside=True, outside=True):
    """Raised frame between two outlines in local xy."""
    O, I = np.asarray(outer, float), np.asarray(inner, float)
    n = len(O)
    G = Faces()
    P3 = lambda q, z: V(q[0], q[1], z)
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        mid = (O[i] + O[j]) / 2 - (I[i] + I[j]) / 2
        N = norm(V(mid[0], mid[1], 0))
        Q = [P3(O[i], z0 + d), P3(O[j], z0 + d), P3(I[j], z0 + d), P3(I[i], z0 + d)]
        poly(G, Q, (0, 0, 1), [q[:2] for q in Q])
        if outside:
            Q = [P3(O[i], z0), P3(O[j], z0), P3(O[j], z0 + d), P3(O[i], z0 + d)]
            poly(G, Q, N, [q[:2] for q in Q])
        if inside:
            Q = [P3(I[i], z0), P3(I[j], z0), P3(I[j], z0 + d), P3(I[i], z0 + d)]
            poly(G, Q, -N, [q[:2] for q in Q])
    return G.mesh()


def arch_ring(w, h, th, n=6, rise=None):
    r2 = None if rise is None else rise + th * 0.8
    I = arch_pts(w, h, n, rise); O = arch_pts(w + 2 * th, h + th, n, r2)
    return np.vstack([O[1:], O[:1]]), np.vstack([I[1:], I[:1]])


class Fit:
    """Collects the doors, windows and odds of a building."""

    def __init__(self, K, glow=0.45):
        self.K, self.glow = K, glow
        self.panes, self.doors, self.dark = [], [], []
        self.warm = []

    def window(self, W, wd, x, y, w=0.24, h=0.28, fr=0.045, d=0.04, mark=False, shutters=None, sill=True, cheap=False, arch=False, panes=(2, 2), lit=1.0):
        S = W.sub(x, y)
        i = len(self.panes)
        if arch:
            pts = arch_pts(w, h, 4) - (0, h / 2)
            m = S.shape(pts, 0.012)
            O = arch_pts(w + 2 * fr, h + fr, 4) - (0, h / 2)
            wd.add(band_(np.vstack([O[1:], O[:1]]), np.vstack([pts[1:], pts[:1]]), d, outside=not cheap), S.M, S.o, h=(w, h, d), k=(0.0,))
        else:
            m = S.rect(-w / 2, w / 2, -h / 2, h / 2, 0.012)
            if cheap:
                # a sloped surround, open below when a sill closes it
                I = rect(w, h); O = rect(w + 2.4 * fr, h + 2.4 * fr)
                G_ = Faces()
                for a in ((1, 2, 3) if sill else (0, 1, 2, 3)):
                    b = (a + 1) % 4
                    Q = [(*O[a], 0.0), (*O[b], 0.0), (*I[b], d * 0.8), (*I[a], d * 0.8)]
                    poly(G_, Q, None, None, (0, 0, 1))
                    poly(G_, [(*I[a], d * 0.8), (*I[b], d * 0.8), (*I[b], 0.0), (*I[a], 0.0)], None, None, (-(I[a][0] + I[b][0]), -(I[a][1] + I[b][1]), 0))
                wd.add(G_.mesh(), S.M, S.o, h=(w, h, d), k=(0.0,))
            else:
                for s in (-1, 1):
                    plank(wd, S, (s * (w / 2 + fr / 2), -h / 2), (s * (w / 2 + fr / 2), h / 2), fr, d)
                wblock(wd, S, 0, h / 2 + fr / 2, w + 2 * fr + 0.05, fr * 1.1, d + 0.015, tone=0.04)
        if sill:
            wblock(wd, S, 0, -h / 2 - fr / 2, w + 2 * fr + 0.07, fr, d + 0.04, tone=0.08, hide=("-x",))
        if shutters is not None:
            for s in (-1, 1):
                sw = w * 0.45
                shutters.add(extrude(rect(sw, h + fr), 0, 0.025, skip=(0, 3 if s > 0 else 1)), S.M, S(s * (w / 2 + fr + sw / 2 + 0.005), 0), h=(sw / 2, (h + fr) / 2, 0.025))
        self.panes.append((withuv(m, float(i), 0.0), S, w, h, panes, lit))
        self.warm.append((S(0, 0, 0.12), 0.45 * lit))
        if mark:
            self.K.mark("window", S(0, 0, 0.06))

    def door(self, W, wd, x, y, w=0.36, h=0.6, fr=0.06, d=0.05, rise=None, stone=None, pal=OAK, n=6, bend=None):
        S = W.sub(x, y)
        O, I = arch_ring(w, h, fr, n, rise)
        b = stone or wd
        ring_ = band_(O, I, d)
        leaf = S.shape(arch_pts(w + 0.01, h + 0.005, n, rise), 0.012)
        if bend is not None:
            # follow the curve of a round wall
            ring_.v = (bend(ring_.v @ S.M.T + S.o) - S.o) @ S.M
            A = arch_pts(w + 0.01, h + 0.005, n, rise)[2:]
            leaf = sheetm([[S(p[0], 0, 0.015) for p in A], [S(p[0], p[1], 0.015) for p in A]], out=S.d)
            leaf.v = bend(leaf.v)
        b.add(ring_, S.M, S.o, h=(w, h, d), k=(0.03,))
        self.doors.append((withuv(leaf, float(len(self.doors)), 0.0), S, w, h, rise, pal))

    def hole(self, m):
        self.dark.append(m)

    def emit(self):
        K = self.K
        if self.panes:
            def paint(t):
                c = np.zeros((len(t.x), 3))
                idx = np.round(t.u).astype(int)
                for i, (_, S, w, h, (px, py), lit) in enumerate(self.panes):
                    s = idx == i
                    if not s.any():
                        continue
                    q = S.local(t.p[s]); x, y = q[:, 0], q[:, 1]
                    u, v = x / w + 0.5, y / h + 0.5
                    g = 1 - np.hypot((u - 0.5) * 1.3, (v - 0.4) * 1.2)
                    cc = ramp3(GLOWP, (0.25 + 0.75 * g) * lit + nz(t.p[s], 20, i, 1) * 0.06)
                    e = np.minimum(np.minimum(u, 1 - u) * w, np.minimum(v, 1 - v) * h)
                    cc = dim(cc, 0.5 * (1 - sstep(0.0, 0.05, e)))
                    bx = np.abs((u * px + 0.5) % 1 - 0.5) * w / px
                    by = np.abs((v * py + 0.5) % 1 - 0.5) * h / py
                    bar = np.minimum(bx if px > 1 else bx + 9, by if py > 1 else by + 9)
                    bar = np.where(e < 0.02, 9, bar)
                    c[s] = over(cc, "#2a180c", fill(bar - 0.014, 0.005))
                return c
            K.surf([p[0] for p in self.panes], paint, texel=1.6, ao=0, glow=self.glow, post=False, occ=False)
        if self.doors:
            def dpaint(t):
                c = np.zeros((len(t.x), 3))
                idx = np.round(t.u).astype(int)
                for i, (_, S, w, h, rise, pal) in enumerate(self.doors):
                    s = idx == i
                    if not s.any():
                        continue
                    q = S.local(t.p[s]); x, y = q[:, 0], q[:, 1]
                    nb = 4
                    cc = boards(x + w / 2, y, w / nb, pal, 0.55, 0.1, i + 3)
                    e = -arch_sd(x, y - 0.0, w, h, rise)
                    e = np.where(y < 0.1, w / 2 - np.abs(x), e)
                    cc = dim(cc, 0.55 * (1 - sstep(0.0, 0.08, e)) + 0.15 * (1 - sstep(0, 0.15, y)))
                    for hy in (0.25, 0.68):
                        hd = sd_seg(x, y, -w / 2, h * hy, w * 0.22, h * hy, 0.022, 0.012)
                        cc = over(cc, ramp3(IRONP, 0.5 + (y - h * hy) * 10), fill(hd))
                    rd = np.abs(np.hypot(x - w * 0.26, y - h * 0.45) - 0.028) - 0.009
                    cc = over(cc, "#1c1a1e", fill(rd))
                    c[s] = cc
                return c
            K.surf([p[0] for p in self.doors], dpaint, texel=1.4, ao=0.4, occ=False)
        if self.dark:
            K.surf(self.dark, "#16100e", texel=0.3, ao=0, post=False)


def warmth(spots, color="#ff9a40", strength=0.35):
    cc = rgb(color)

    def f(t, c):
        k = np.zeros(len(t.x))
        for p, r in spots:
            d = t.p - V(p)
            dist = np.linalg.norm(d, axis=1)
            k += np.clip(1 - dist / r, 0, 1) ** 2
        k = np.minimum(k, 1.0)[:, None] * strength
        return c * (1 + k * cc * 1.5) + k * cc * 0.08
    return f


def shutterp(pal, tone=0.5):
    def paint(t, L):
        x, y = L.q[:, 0], L.q[:, 1]
        hx, hy = L.h[:, 0], L.h[:, 1]
        v = tone + (L.r - 0.5) * 0.1 + streaks(x, y, L.r) * 0.1 + 0.08 * L.up
        v = v - 0.3 * (1 - sstep(0.004, 0.012, np.abs(x)))
        ledge = np.abs(np.abs(y) - hy * 0.6)
        v = v + 0.12 * (ledge < 0.02) - 0.2 * ((ledge >= 0.02) & (ledge < 0.032))
        return ramp3(pal, v)
    return paint


def chimney(K, fit, c, w, z0, z1, pal=FIELD, seed=0, d=None, capw=0.04, tone=0.52):
    """A stone stack with a capped, open flue."""
    d = d or w
    x, y = c
    C = Courses(4.0, 0.12, 0.17, rows=30, seed=seed, jitter=0.3, z0=-0.5)
    body = boxm((x, y, (z0 + z1) / 2), (w, d, z1 - z0), ("-z", "+z"))
    K.surf(body, lambda t: dim(rubble(*box_s(t), t.p, 0.12, 0.17, pal, tone, seed, 0.01, C=C, round_=0.25), 0.35 * sstep(z1 - 0.25, z1, t.z)))
    st = K.batch("stone", stonep(pal))
    o = rect(w + 2 * capw, d + 2 * capw); i = rect(w - 0.1, d - 0.1)
    st.add(band_(o, i, 0.1, -0.05, closed=True), None, (x, y, z1 + 0.01), h=(w / 2 + capw, d / 2 + capw, 0.05), k=(-0.12,))
    fit.hole(flatpoly(i, z1 - 0.02).xf(None, (x, y, 0)))
    K.mark("smoke", (x, y, z1 + 0.08))
    return st


# ---------------------------------------------------------------- shared foliage cards
_TILES = {}


class Canvas:
    """A small RGBA canvas painted with tapered strokes; y runs up."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.img = np.zeros((h, w, 4))
        ys, xs = np.mgrid[0:h, 0:w]
        self.x, self.y = xs + 0.5, h - ys - 0.5

    def _put(self, box, d, c):
        x0, y0, x1, y1 = box
        a = np.clip(0.5 - d, 0, 1)
        sub = self.img[self.h - y1:self.h - y0, x0:x1]
        c = np.broadcast_to(c, sub[..., :3].shape)
        na = a + sub[..., 3] * (1 - a)
        sub[..., :3] = (c * a[..., None] + sub[..., :3] * (sub[..., 3] * (1 - a))[..., None]) / np.maximum(na, 1e-6)[..., None]
        sub[..., 3] = na

    def _box(self, xs, ys, r):
        return (int(max(0, min(xs) - r - 2)), int(max(0, min(ys) - r - 2)), int(min(self.w, max(xs) + r + 3)), int(min(self.h, max(ys) + r + 3)))

    def _xy(self, b):
        x0, y0, x1, y1 = b
        return self.x[self.h - y1:self.h - y0, x0:x1], self.y[self.h - y1:self.h - y0, x0:x1]

    def stroke(self, pts, r0, r1, c0, c1, n=8, bulge=0.0):
        """A tapered stroke along a curve through pts, shaded c0 to c1."""
        P = spline(np.asarray(pts, float), n) if len(pts) > 2 else np.array([lerp(np.asarray(pts[0], float), np.asarray(pts[1], float), u) for u in np.linspace(0, 1, n)])
        b = self._box(P[:, 0], P[:, 1], max(r0, r1) + bulge)
        if b[2] <= b[0] or b[3] <= b[1]:
            return
        x, y = self._xy(b)
        best = np.full(x.shape, 1e9); U = np.zeros(x.shape); S = np.zeros(x.shape)
        for i in range(n - 1):
            (ax, ay), (bx, by) = P[i], P[i + 1]
            dx, dy = bx - ax, by - ay
            t = np.clip(((x - ax) * dx + (y - ay) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
            u = (i + t) / (n - 1)
            r = r0 + (r1 - r0) * u + bulge * np.sin(np.pi * u)
            d = np.hypot(x - ax - t * dx, y - ay - t * dy) - r
            m = d < best
            best[m] = d[m]; U[m] = u[m]
            S[m] = (((x - ax) * dy - (y - ay) * dx) / max(math.hypot(dx, dy), 1e-9) / np.maximum(r, 0.5))[m]
        c = lerp(rgb(c0), rgb(c1), U[..., None]) * (1 + 0.12 * np.clip(S, -1, 1))[..., None]
        self._put(b, best, c)

    def dot(self, cx, cy, r, c0, c1=None):
        b = self._box([cx], [cy], r)
        if b[2] <= b[0] or b[3] <= b[1]:
            return
        x, y = self._xy(b)
        d = np.hypot(x - cx, y - cy) - r
        k = np.clip((y - cy) / r * 0.5 + 0.5, 0, 1)[..., None]
        self._put(b, d, lerp(rgb(c0), rgb(c1 if c1 is not None else c0), k))


def _shade(pal, v):
    return ramp3(pal, np.array([v]))[0]


def foliage():
    """The shared sheet of cut-out foliage: 3 x 2 cells of 128."""
    if "f" in _TILES:
        return _TILES["f"]
    rng = np.random.default_rng(7)
    S = 128
    sheet_ = np.zeros((2 * S, 3 * S, 4))

    def put(i, cv):
        r, c = divmod(i, 3)
        sheet_[r * S:(r + 1) * S, c * S:(c + 1) * S] = cv.img

    def tuft(pal, n=26, seed=0, tall=1.0, flowers=()):
        cv = Canvas(S, S)
        for i in range(n):
            k = i / n
            x0 = S / 2 + rng.normal(0, 20)
            x0 = min(max(x0, 22), S - 22)
            hgt = (50 + 62 * rng.random()) * tall * (1 - abs(x0 - S / 2) / 110)
            lean = (x0 - S / 2) * 0.7 + rng.normal(0, 12)
            x1 = min(max(x0 + lean, 6), S - 6)
            v = 0.25 + 0.5 * k + rng.uniform(-0.1, 0.1)
            cv.stroke([(x0, 2), (x0 + (x1 - x0) * 0.3, hgt * 0.6), (x1, hgt)], 6.5, 1.2, _shade(pal, v * 0.6), _shade(pal, v + 0.3), 6)
        for fc in flowers:
            for _ in range(3):
                fx, fy = rng.uniform(30, 98), rng.uniform(55, 100)
                cv.stroke([(fx * 0.6 + 25, 4), (fx, fy)], 2.2, 1.8, _shade(pal, 0.3), _shade(pal, 0.6), 2)
                for a in range(5):
                    cv.dot(fx + 6 * math.cos(a * 1.257), fy + 6 * math.sin(a * 1.257), 5, _shade((fc, fc), 0) * 0.8, fc)
                cv.dot(fx, fy, 3.5, "#b07a10", "#d8a020")
        return cv
    put(0, tuft(GRASS))
    put(1, tuft(GRASS, 20, flowers=("#d8d0b8", "#c8a020")))

    # a row of grass across the whole cell
    cv = Canvas(S, S)
    for i in range(44):
        k = i / 44
        x0 = 8 + 112 * rng.random()
        hgt = rng.uniform(45, 118) * (0.55 + 0.45 * min(1, min(x0, S - x0) / 30))
        x1 = min(max(x0 + rng.normal(0, 12), 5), S - 5)
        v = 0.3 + 0.45 * k + rng.uniform(-0.1, 0.1)
        cv.stroke([(x0, 3), (x0 + (x1 - x0) * 0.3, hgt * 0.6), (x1, hgt)], 6.5, 1.3, _shade(GRASS, v * 0.7), _shade(GRASS, v + 0.3), 5)
    put(2, cv)

    # wheat: slender ears of paired grains
    cv = Canvas(S, S)
    for i in range(15):
        k = i / 15
        x0 = 10 + 108 * ((i * 0.618 + 0.1) % 1)
        hgt = rng.uniform(80, 122) * (0.8 + 0.2 * min(1, min(x0, S - x0) / 30))
        x1 = min(max(x0 + rng.normal(0, 10) + (x0 - 64) * 0.1, 9), S - 9)
        v = 0.25 + 0.5 * k
        cv.stroke([(x0, 3), ((x0 + x1) / 2, hgt * 0.5), (x1, hgt - 20)], 3.4, 2.4, _shade(WHEAT, v * 0.45), _shade(WHEAT, v), 4)
        if i % 3 == 0:
            sg = 1 if i % 2 else -1
            cv.stroke([(x0, 8), (x0 + sg * 8, 40), (min(max(x0 + sg * 22, 5), 123), 58)], 4.5, 1.2, _shade(WHEAT, v * 0.5), _shade(WHEAT, v + 0.05), 4)
        dx = (x1 - x0) / hgt
        for g in range(5):
            gy = hgt - 40 + g * 8
            gx = x1 + dx * (gy - hgt)
            for sg in (-1, 1):
                cv.stroke([(gx, gy - 4), (gx + sg * 4.5, gy + 5)], 3.6, 2.0, _shade(WHEAT, v - 0.05), _shade(WHEAT, v + 0.3), 2)
        cv.stroke([(x1, hgt - 6), (x1 + dx * 8, min(hgt + 3, 124))], 3, 1.2, _shade(WHEAT, v + 0.1), _shade(WHEAT, v + 0.35), 2)
    put(3, cv)

    # fern fronds, green and turning russet
    sp = spline(np.array([(64, 2), (62, 50), (68, 90), (74, 122)], float), 12)
    for cell, FERN in ((4, ("#1c2a0c", "#2e4212", "#445c18", "#5c7420", "#78882c")), (5, ("#2e240c", "#4a3a12", "#6a5218", "#866a22", "#9e8230"))):
        cv = Canvas(S, S)
        for i in range(1, 11):
            u = i / 11
            L = 46 * math.sin(math.pi * min(1, u * 0.9 + 0.12)) ** 0.8 + 6
            for sg in (-1, 1):
                a = sp[i] + (0, 3 * sg)
                tip = a + (sg * L, L * 0.5)
                tip[0] = min(max(tip[0], 5), 123); tip[1] = min(tip[1], 123)
                cv.stroke([a, a + (sg * L * 0.5, L * 0.36), tip], 3.5, 1.2, _shade(FERN, 0.25 + 0.3 * u), _shade(FERN, 0.6 + 0.35 * u), 4, bulge=2.2)
        cv.stroke(sp[::3].tolist() + [sp[-1]], 3, 1.5, _shade(FERN, 0.5), _shade(FERN, 0.8), 6)
        put(cell, cv)

    # keep a clear border in every cell
    for i in range(6):
        r, c = divmod(i, 3)
        cell = sheet_[r * S:(r + 1) * S, c * S:(c + 1) * S]
        cell[:2, :, 3] = 0; cell[-2:, :, 3] = 0; cell[:, :2, 3] = 0; cell[:, -2:, 3] = 0
    _TILES["f"] = Tile(np.clip(sheet_, 0, 1))
    return _TILES["f"]


CELL = dict(grass=0, bloom=1, row=2, wheat=3, fern=4, bracken=5)


def celluv(kind, u, v):
    r, c = divmod(CELL[kind], 3)
    return ((c + 0.02 + 0.96 * u) / 3, (1 - r + 0.02 + 0.96 * v) / 2)


def cardq(K, kind, a, b, c, d, n=None, sway=(0.0, 0.6), tint_=1.0, snow=0.0, leaf=1.0):
    """A card with corners a, b at the bottom and c, d at the top."""
    P = np.array([a, b, c, d], float)
    uv = [celluv(kind, 0, 0), celluv(kind, 1, 0), celluv(kind, 1, 1), celluv(kind, 0, 1)]
    N = np.broadcast_to(norm(V(0, 0, 1) if n is None else n), (4, 3)) if n is None or np.ndim(n) == 1 else np.asarray(n)
    m = Mesh(P, [(0, 1, 2), (0, 2, 3)], N, uv)
    K.P.card(m, foliage(), sway=np.array([sway[0], sway[0], sway[1], sway[1]]), leaf=leaf, snow=snow, col=tint_)
    return m


def tuft(K, p, s=0.3, kind="grass", yaw=None, n=2, sway=0.5, tint_=1.0, snow=0.3, wide=1.0, lean=0.15):
    """Crossed cards of grass standing on p."""
    p = V(p)
    yaw = K.rng.uniform(0, 180) if yaw is None else yaw
    for i in range(n):
        a = math.radians(yaw + i * 180 / n + (K.rng.uniform(-15, 15) if n > 1 else 0))
        e = V(math.cos(a), math.sin(a), 0) * s * 0.5 * wide
        o = V(-math.sin(a), math.cos(a), 0)
        up = UP * s + o * s * lean * (1 if i % 2 else -1)
        N = [norm(UP + o * 0.3 - e / s * 0.6), norm(UP + o * 0.3 + e / s * 0.6)] * 2
        N = [N[0], N[1], N[3], N[2]]
        cardq(K, kind, p - e, p + e, p + e + up, p - e + up, N, (0, sway), tint_, snow)


def fern(K, p, s=0.4, n=5, yaw=0.0, rise=0.7, tint_=1.0, dry=0.0):
    """Arching fronds around p; `dry` is the share turned russet."""
    p = V(p)
    for i in range(n):
        a = math.radians(yaw + i * 360 / n + K.rng.uniform(-20, 20))
        o = V(math.cos(a), math.sin(a), 0); e = V(-o[1], o[0], 0)
        L = s * K.rng.uniform(0.8, 1.15)
        w = e * L * 0.36
        m1 = p + o * L * 0.4 + UP * L * rise
        m2 = p + o * L * 0.95 + UP * L * rise * 0.75
        P = np.array([p - w * 0.5, p + w * 0.5, m1 - w, m1 + w, m2 - w * 0.8, m2 + w * 0.8])
        kind = "bracken" if (i * 0.618 + yaw / 90) % 1 < dry else "fern"
        uv = [celluv(kind, u, v) for v in (0, 0.5, 1) for u in (0, 1)]
        N = np.array([norm(UP + o * 0.2)] * 2 + [norm(UP + o * 0.4)] * 2 + [norm(UP + o * 0.8)] * 2)
        K.P.card(Mesh(P, [(0, 1, 3), (0, 3, 2), (2, 3, 5), (2, 5, 4)], N, uv), foliage(), sway=np.array([0, 0, 0.3, 0.3, 0.7, 0.7]), leaf=1.0, snow=1.0, col=tint_)


# ---------------------------------------------------------------- house shells


def gable_wall(W, hw, z0, ze, zr):
    """Pentagon of a gable end on wall W."""
    return W.shape([(-hw, z0), (hw, z0), (hw, ze), (0, zr), (-hw, ze)])


def footing(K, hw, hd, h=0.2, out=0.05, pal=FIELD, seed=0, c=(0, 0), tone=0.5, floor=-0.15):
    """A battered stone footing around a box."""
    o = rect(2 * hw, 2 * hd)
    A = inset(o, -out - 0.02); B = inset(o, -out); Cc = inset(o, 0.01)
    R3 = lambda q, z: np.column_stack([q + c, np.full(4, z)])
    rings_ = [R3(A, floor), R3(B, h - 0.03), R3(Cc, h + 0.01)]
    G = Faces()
    for i in range(4):
        j = (i + 1) % 4
        for r in range(2):
            G.poly([rings_[r][i], rings_[r][j], rings_[r + 1][j], rings_[r + 1][i]])
    C = Courses(6.0, 0.16, 0.3, rows=12, seed=seed, jitter=0.4, z0=-0.5 + 0.0)
    K.surf(G.mesh(), lambda t: rubble(*box_s(t), t.p, 0.16, 0.3, pal, tone, seed, 0.012, C=C), ao=0.8)


def roofshade(G, depth=0.4, amt=0.4):
    """Shadow cast by a gable roof on whatever stands under it."""
    def f(t, c):
        d = G.under(t.p)
        k = (1 - sstep(0.0, depth, d)) * (d > -0.02) * (np.abs(t.x - G.cx) < G.W) * (t.y > G.y0) * (t.y < G.y1)
        return dim(c, k * amt)
    return f


def foot(h=0.35, amt=0.25):
    return lambda t, c: dim(c, amt * (1 - sstep(0.0, h, t.z + nz(t.p, 6, 3, 2) * 0.06)))


def ridge_roll(K, G, w=0.24, lift=0.1, ext=0.06, pal=THATCH, tone=0.6, cols=8, seed=0, bind=True):
    """A cap of thatch folded over the ridge and pegged with a lattice."""
    rng = np.random.default_rng(seed)
    ys = np.linspace(G.y0 - ext, G.y1 + ext, cols + 1)
    vv = w / G.L
    hem = [(0.03 if k % 2 else -0.01) * rng.uniform(0.5, 1.2) for k in range(cols + 1)]
    P, U = [], []
    for k, y in enumerate(ys):
        e = 0.6 if k in (0, cols) else 1.0
        sec = [(-1, vv + hem[k], lift * 0.7), (-1, vv * 0.9, lift * 1.25 * e + 0.02), (-1, vv * 0.35, lift * 1.3 * e + 0.03),
               (1, vv * 0.35, lift * 1.3 * e + 0.03), (1, vv * 0.9, lift * 1.25 * e + 0.02), (1, vv + hem[k], lift * 0.7)]
        row = [G.at(s, y, v, h) for s, v, h in sec]
        row.insert(3, V(G.cx, y, G.at(1, y, 0)[2] + lift * 1.3 * e + 0.06))
        P.append(row)
        U.append([(y, u) for u in (-1.15, -1, -0.4, 0, 0.4, 1, 1.15)])
    P = np.array(P)
    ms = [sheetm(P, U, UP)]
    for k, sg in ((0, -1), (cols, 1)):
        ctr = V(G.cx, ys[k], G.zr - 0.1)
        Fc = Faces()
        for a_, b_ in zip(P[k], P[k][1:]):
            poly(Fc, [ctr, a_, b_], (0, sg, 0), [(q[0], 2.0) for q in (ctr, a_, b_)])
        ms.append(Fc.mesh())

    def paint(t):
        q = np.abs(t.v)
        v = tone + strawv(t.u, q * w, seed + 4, 1.2) + 0.12 * (q - 0.5) - 0.3 * sstep(1.0, 1.15, q)
        c = ramp3(pal, v)
        if bind:
            u = t.u / 0.22
            zz = np.abs((u % 1) - 0.5) * 2
            lat = np.minimum(np.abs(q - (0.45 + 0.4 * zz)), np.minimum(np.abs(q - 0.45), np.abs(q - 0.85))) * w
            c = over(c, ramp3(DARKOAK, 0.6 + 0.0 * q), fill(lat - 0.012, 0.006) * 0.85)
        end = t.v > 1.5
        if end.any():
            c[end] = ramp3(pal, tone - 0.15 + nz(t.p[end], 40, 1, 2) * 0.15)
        return c
    K.surf(ms, paint, ao=0.4, lift=0.25)


class Sub:
    """A subset of a texel's samples."""

    def __init__(self, t, s):
        self.p, self.n, self.uv = t.p[s], t.n[s], t.uv[s]
        self.x, self.y, self.z = self.p[:, 0], self.p[:, 1], self.p[:, 2]
        self.u, self.v = self.uv[:, 0], self.uv[:, 1]


def snowpillow(t, tone=0.6, seed=0):
    return snowc(t, tone, seed, 1.0, -0.3 * (1 - sstep(0.0, 0.8, t.u)) + (t.v - 0.5) * 0.08)


def logwall(x, y, P, h=0.15, pal=OAK, tone=0.5, seed=0, z0=0.0):
    """Painted horizontal logs."""
    i = np.floor((y - z0) / h)
    f = (y - z0) / h - i
    r = hsh(i, seed + 0.4)
    k = (f - 0.5) * 2
    g = streaks(f * h, x, r, 1.0)
    v = tone + (r - 0.5) * 0.16 + g * 0.12 + 0.22 * k - 0.1 * k * k
    c = ramp3(pal, v)
    return over(c, rgb(pal[0]) * 0.6, sstep(0.72, 0.98, np.abs(k)))


def snowroof(K, G, rows=3, cols=4, th=0.16, seed=0, ext=0.06, tone=0.6, over_=0.06):
    """Snow lying on gable G in overlapping courses of soft, rounded
    pillows, each course tucked under the one above."""
    rng = np.random.default_rng(seed)
    span = 1.0 / rows
    ms = []
    for s in (1, -1):
        for i in range(rows):
            last = i == rows - 1
            m_ = cols + (i % 2)
            b = np.linspace(0, 1, m_ + 1)
            b[1:-1] += rng.uniform(-0.025, 0.025, len(b) - 2)
            n = len(b) - 1
            ys = lerp(G.y0 - ext * (0.7 + 0.2 * i), G.y1 + ext * (0.7 + 0.2 * i), b)
            a = span * i - (span * 0.4 if i else 0.0)
            e = span * (i + 1) + (over_ / G.L if last else span * 0.15)
            lay = float(i * 2 + (s > 0))
            C = []   # (y, fullness, drop, puff, u)
            for k in range(n):
                w = ys[k + 1] - ys[k]
                drop = rng.uniform(-0.025, 0.04) / G.L
                puff = th * rng.uniform(0.9, 1.15)
                C.append((ys[k], 0.0, 0.0, th, float(k)))
                for f in (0.3, 0.7):
                    C.append((ys[k] + w * f, 1.0, drop, puff, k + f))
            C.append((ys[n], 0.0, 0.0, th, float(n)))
            low = -0.07 if last else -0.01
            # (along the course, height in the lobe, height between lobes, reach, shade)
            prof = [(0.0, 0.3 if i else 0.95, 0.2 if i else 0.8, 0.0, 0.35 if i else 0.85), (0.7, 1.1, 0.7, 0.5, 1.0), (1.0, 0.7, 0.5, 1.0, 0.75), (0.96, 0, 0, 0.85, 0.0)]
            if not last:
                prof = [prof[0], (0.78, 1.1, 0.72, 1.0, 1.0), (1.02, 0, 0, 1.0, 0.15)]
            P, U = [], []
            for pi, (q, hl, hb, reach, sh) in enumerate(prof):
                row, ur = [], []
                for j, (y, lobe, drop, puff, u) in enumerate(C):
                    end = j in (0, len(C) - 1)
                    v = lerp(a, e, q) + reach * ((0.04 / G.L + drop) if lobe else -0.07 / G.L)
                    under = pi == len(prof) - 1
                    h = low if under else lerp(th * hb, puff * hl, lobe)
                    yy = y
                    if end:
                        h = low if under else h * 0.6
                        yy = y + (-0.04 if j == 0 else 0.04) * under
                    p = V(G.cx, yy, G.zr + h * 1.2) if i == 0 and pi == 0 else G.at(s, yy, v, h)
                    row.append(p)
                    ur.append((u + lay * 20, sh))
                P.append(row); U.append(ur)
            P = np.array(P); U = np.array(U)
            ms.append(sheetm(P, U, G.N(s) + G.D(s) * 0.5))
            for j, sg in ((0, -1), (len(C) - 1, 1)):
                pts = list(P[:, j]) + [G.at(s, P[0, j, 1], max(a, 0.0), low) if i else V(G.cx, P[0, j, 1], G.zr - 0.02)]
                ms.append(quadm(pts, (0, sg, 0), (lay * 20 + 0.5, 0.4)))

    def paint(t):
        lay = np.floor(t.u / 20 + 0.01)
        x = t.u - lay * 20
        f = x - np.floor(x)
        lobe = np.sin(np.clip(f, 0, 1) * math.pi) ** 0.6
        r = hsh(np.floor(x), lay)
        k = (t.v - 0.75) * 0.4 + (lobe - 0.7) * 0.28 + (r - 0.5) * 0.06
        return snowc(t, tone, seed, 1.0, k)
    m = join(ms)
    # weld the two slopes over the ridge so that it shades softly
    ridge = np.abs(m.v[:, 0] - G.cx) < 1e-4
    m.n[ridge & (m.v[:, 2] > G.zr)] = UP
    K.surf(m, paint, ao=0.5, post=False)


def drift(c, r, seed=0, seg=7, yaw=0.0, rows=2):
    """A low heap of snow."""
    m = lump((0, 0, 0), r, seg, rows, seed, 0.15, 0.0)
    m = withuv(m, 0.6 + 0.4 * np.clip(m.v[:, 2] / r[2], 0, 1), 0.5)
    m.n = norm(m.n + UP * 0.6)
    return m.xf(rotm(0, 0, yaw), c)


def thatch_cone(K, c, R, H, z, rows=5, seg=14, flare=0.3, th=0.06, pal=THATCH, tone=0.56, seed=0, tip=0.05, jag=0.04, under=0.08, f=1.0):
    """A conical thatched roof in overlapping courses."""
    rng = np.random.default_rng(seed)
    c = V(c[0], c[1], 0)
    L = math.hypot(R, H)

    def rad(v):
        v = np.asarray(v, float)
        return tip + (R - tip) * ((1 - v) * (1 - flare) + flare * np.maximum(1 - v, 0) ** 2.2)
    ang = np.linspace(0, TAU, seg + 1)
    D = np.stack([np.sin(ang), np.cos(ang), np.zeros_like(ang)], 1)
    ms = []
    for i in range(rows):
        v0, v1 = i / rows, (i + 1) / rows
        hem = np.array([(1.0 if (k + i) % 2 else -0.4) * rng.uniform(0.3, 1.2) for k in range(seg)]) * jag
        hem = np.append(hem, hem[0])
        puff = th * rng.uniform(0.8, 1.2, seg); puff = np.append(puff, puff[0])
        vm = v0 + (v1 - v0) * 0.4
        vt = min(v1 + 0.3 / rows, 1.0)
        ring_ = lambda r, zz: c + D * np.broadcast_to(r, (seg + 1,))[:, None] + np.outer(np.broadcast_to(zz, (seg + 1,)), UP)
        r0 = float(rad(v0))
        prof = [ring_(r0 - 0.03, z + H * v0 - hem * 0.7 - (under if i == 0 else 0.0)),
                ring_(r0 + puff * 0.8, z + H * v0 - hem),
                ring_(float(rad(vm)) + puff * 0.8, z + H * vm - hem * 0.3),
                ring_(float(rad(vt)) - 0.005, z + H * vt)]
        if i >= rows - 1:
            prof = [prof[0], prof[1], prof[3]]; qs = (1.3, 1.0, 0.0)
        else:
            qs = (1.3, 1.0, 0.6, 0.0)
        U = np.array([[(a * R, q + i * 4) for a in ang] for q in qs])
        ms.append(sheetm(prof, U, lambda p: p - c + UP * 0.3))

    def paint(t):
        i = np.floor(t.v / 4 + 0.1); q = t.v - i * 4
        x = t.u * (1 - 0.6 * (i + 1 - np.clip(q, 0, 1)) / rows)
        rag = (n2(t.u * 14, i * 3.0, 1, seed) - 0.5) * 0.3 + (n2(t.u * 50, i * 5.0, 1, seed + 1) - 0.5) * 0.2
        v = tone + strawv(x, q * L / rows * 1.3 + i * 3.1, seed, f, i) + 0.18 * (np.clip(q, 0, 1) - 0.5)
        v = v - 0.26 * (1 - sstep(0.1, 0.5, q + rag)) - 0.35 * sstep(0.98, 1.3, q + rag) + nz(t.p, 3, seed) * 0.07
        return ramp3(pal, v)
    K.surf(ms, paint, ao=0.5, lift=0.3)
    K.surf(revolve([(0.0, z + 0.1), (R - 0.03, z - under)], seg, c=c), "#2e1e12", texel=0.25, ao=0.2, post=False)
    return rad


def spar(b, a, c, w, side=None, tone=0.0, caps=(False, False), taper=1.0, k=3):
    """A thin three sided stick, 6 triangles."""
    a, c = V(a), V(c)
    L = np.linalg.norm(c - a)
    m = extrude(ngon(k, w * 0.6, 90), -L / 2, L / 2, caps[1], caps[0], taper=taper)
    return b.add(m, axes(a, c, side), (a + c) / 2, h=(w * 0.6, w * 0.6, L / 2), k=(tone, 1))


def strands(x, y, f=20.0, seed=0, layer=0):
    """Value offset of long, overlapping bundles of straw hanging along +y."""
    h1, A1, X1, I1, _, _ = strokes(x, y * 0.3, f, seed, 1.5, 0.62, 0.0, 0.06, 0.9, layer=layer, point=0.6)
    h2, A2, X2, I2, _, _ = strokes(x, y * 0.25, f * 2.2, seed + 3, 1.6, 0.45, 0.0, 0.08, 0.9, layer=layer)
    v = h1 * ((I1 - 0.5) * 0.22 + 0.16 * A1 - 0.16 * np.abs(X1) ** 1.5) - (1 - h1) * 0.22
    return v + h2 * ((I2 - 0.5) * 0.16 + 0.08 * A2) - (1 - h2) * 0.1


def haystack(K, c, r, h, seg=10, seed=0, pal=HAY, tone=0.62, tiers=3):
    """A conical rick of straw in shaggy tiers, bound at the neck."""
    rng = np.random.default_rng(seed)
    c = V(c)
    ang = np.linspace(0, TAU, seg + 1)
    D = np.stack([np.cos(ang + seed), np.sin(ang + seed), np.zeros_like(ang)], 1)
    ms = []
    # a full cone drawn in to a bound neck
    shape = lambda v: r * np.interp(v, [0, 0.12, 0.35, 0.6, 0.84, 1.0], [0.94, 1.0, 0.8, 0.52, 0.16, 0.0])
    cuts = np.array([0.0, 0.3, 0.56, 0.84]) if tiers == 3 else np.linspace(0, 0.84, tiers + 1)
    lean = V(rng.uniform(-1, 1), rng.uniform(-1, 1), 0) * r * 0.08
    for i in range(tiers):
        v0, v1 = cuts[i], cuts[i + 1]
        last = i == tiers - 1
        hem_ = (rng.uniform(0, 0.5, seg) + ((np.arange(seg) + i) % 2) * 0.6) * 0.09 * h
        hem_ = np.append(hem_, hem_[0])
        puff = rng.uniform(0.95, 1.07, seg); puff = np.append(puff, puff[0])

        def ring_(rr, zz, k=1.0):
            zz = np.broadcast_to(zz, (seg + 1,))
            return c + D * (np.broadcast_to(rr, (seg + 1,)) * (1 + (puff - 1) * k))[:, None] + np.outer(zz, UP) + np.outer(zz / h, lean)
        vm = lerp(v0, v1, 0.45)
        vt = v1 if last else v1 + 0.1
        if i == 0:
            prof, qs = [ring_(shape(0.1) * 1.04, -0.1), ring_(shape(vt) * 0.86, h * vt, 0.3)], [1.0, 0.0]
        else:
            prof, qs = [ring_(shape(v0) * 1.1, h * v0 - hem_), ring_(shape(vm) * 1.05, h * vm), ring_(shape(vt) * (1.0 if last else 0.86), h * vt, 0.3)], [1.0, 0.55, 0.0]
        if last:
            # the tuft above the binding
            prof += [ring_(r * 0.2, h * 0.93, 2.5), ring_(0.0, h * 1.03)]
            qs += [0.7, 0.3]
        U = np.array([[(a * r, q + i * 4) for a in ang] for q in qs])
        ms.append(sheetm(prof, U, lambda p: p - c + UP * 0.2))

    def paint(t):
        i = np.floor(t.v / 4 + 0.1); q = t.v - i * 4
        up = (t.z - c[2]) / h
        rag = (n2(t.u * 18, i * 3.0, 1, seed) - 0.5) * 0.4
        x = t.u * (1.0 - 0.35 * np.clip(up, 0, 1))
        v = tone + strands(x, -t.z + i * 2.3, 16, seed, i) * 1.2 + 0.1 * (q - 0.5) + 0.12 * (up - 0.4)
        v = v - 0.3 * (1 - sstep(0.1, 0.5, q + rag)) * (i < tiers - 1) - 0.1 * sstep(0.93, 1.05, q + rag)
        c_ = ramp3(pal, v)
        return over(c_, ramp3(OAK, 0.35 + 0 * q), fill(np.abs(up - 0.845) - 0.025, 0.008))
    K.surf(ms, paint, ao=0.25, lift=0.6)


def barrelp(pal=OAK, tone=0.55, staves=10, hoops=(0.2, 0.8)):
    """Painter for barrels along local z, centred, L.h = (r, r, half height)."""
    def paint(t, L):
        x, y, z = L.q[:, 0], L.q[:, 1], L.q[:, 2]
        r, hh = L.h[:, 0], L.h[:, 2]
        a = np.arctan2(y, x) / TAU + 0.5
        u = a * staves
        i = np.floor(u); f = u - i
        rr = hsh(i, L.r * 50)
        g = streaks(f * 0.08, z, rr, 1.2)
        v = tone + (rr - 0.5) * 0.2 + (L.r - 0.5) * 0.1 + g * 0.1 + L.k[:, 0]
        v = v - 0.25 * (1 - sstep(0.0, 0.14, np.minimum(f, 1 - f)))
        c = ramp3(pal, v)
        w = (z / hh + 1) / 2
        for hp in hoops:
            d = (w - hp) * 2 * hh
            c = dim(c, 0.35 * (1 - sstep(0.0, 0.05, -d - 0.02)) * (d < 0))
            c = over(c, ramp3(IRONP, 0.5 + d * 12), fill(np.abs(d) - 0.022, 0.005))
        top = np.abs(L.n[:, 2]) > 0.7
        sunk = (L.k[:, 1] > 0.5) & (np.abs(z) > hh - 0.045) & (np.hypot(x, y) < r * 0.76) & ((L.n[:, 0] * x + L.n[:, 1] * y) < 0)
        c[sunk] = ramp3(pal, tone - 0.12 + 0 * x[sunk])
        if top.any():
            q = np.hypot(x[top], y[top]) / r[top]
            cc = boards(x[top] + 0.03, y[top], 0.07, pal, tone + 0.02, 0.1, 2)
            cc = dim(cc, 0.3 * sstep(0.5, 0.7, q))
            cc = over(cc, ramp3(pal, tone + 0.12 + 0 * q), sstep(0.69, 0.73, q))
            c[top] = cc
        return c
    return paint


def barrel(b, c, r=0.16, h=0.38, seg=8, M=None, tone=0.0, bot=False, fine=False):
    """A barrel standing on c (or centred on c when turned by M). fine
    gives it a rounder belly and a sunk lid."""
    if fine:
        m = lathe_([(r * 0.8, -h / 2), (r * 0.97, -h * 0.2), (r * 0.97, h * 0.2), (r * 0.8, h / 2), (r * 0.68, h / 2 - 0.035)], seg, hard=80, top=True, bot=bot)
    else:
        m = lathe_([(r * 0.8, -h / 2), (r, 0), (r * 0.8, h / 2)], seg, hard=80, top=True, bot=bot)
    o = V(c) + (UP * h / 2 if M is None else 0)
    return b.add(m, M, o, h=(r, r, h / 2), k=(tone, 1.0 if fine else 0.0))


def cratep(pal=OAK, tone=0.58):
    def paint(t, L):
        x, y, hx, hy, e = face_coords(L)
        fr = np.minimum(hx, hy) * 0.28
        inner = boards(y + hy, x, (2 * hy - 2 * fr) / 3, pal, tone - 0.08, 0.1, 4)
        inner = dim(inner, 0.4 * (1 - sstep(fr, fr + 0.04, e)))
        # diagonal brace
        d1 = np.abs(x / hx - y / hy) * np.minimum(hx, hy) * 0.7
        br = ramp3(pal, tone + streaks(x - y, x + y, L.r) * 0.1)
        c = dim(inner, 0.3 * (1 - sstep(fr * 0.4, fr * 0.9, d1)))
        c = over(c, br, fill(d1 - fr * 0.45, 0.005))
        horiz = (hy - np.abs(y)) < (hx - np.abs(x))
        g = streaks(np.where(horiz, y, x), np.where(horiz, x, y), L.r)
        fc = ramp3(pal, tone + 0.08 + g * 0.1 + (L.r - 0.5) * 0.12 + 0.12 * (1 - sstep(0, 0.015, e)))
        return over(c, fc, fill(e - fr, 0.005))
    return paint


def crate(b, c, s, yaw=0.0, hide=("-z",), bev=0.0):
    s = np.broadcast_to(V(s), (3,))
    return b.add(cbox(s / 2, bev, hide, 0.5), rotm(0, 0, yaw), V(c) + UP * s[2] / 2, h=s / 2)


def shift(K, d):
    """Move everything gathered so far."""
    d = V(d)
    for it in K.items:
        it["m"] = it["m"].xf(None, d)
    for b in K.batches.values():
        b.ms = [m.xf(None, d) for m in b.ms]
        b.o = [o + d for o in b.o]
    for c in K.P.cards:
        c["mesh"] = c["mesh"].xf(None, d)
    K.P.marks = {k: p + d for k, p in K.P.marks.items()}


# ---------------------------------------------------------------- rock formations


def pillar(R, c, r, z0, z1, seg=6, seed=0, bev=0.06, lean=(0, 0), tilt=0.15, taper=0.9, sy=1.0, yaw=0.0, rough=0.15,
           tone=0.0, kind=0.0, topkind=0.0, skip=None, mid=None, ph=None, soft=0.0, flare=1.0, top=True):
    """A rock column with a chamfered, slanted crown."""
    rng = np.random.default_rng(seed + 1000)
    tx, ty = rng.uniform(-tilt, tilt, 2)
    h = z1 - z0
    b = min(bev, r * 0.4)
    lv = [(z0, flare, 0, 0)]
    if mid is not None:
        f, s = mid
        lv.append((z0 + h * f, s, lean[0] * f, lean[1] * f, tx * 0.5, ty * 0.5))
    if b > 0:
        lv.append((z1 - b, taper, lean[0], lean[1], tx, ty))
        lv.append((z1, taper * (1 - b / r), lean[0], lean[1], tx, ty))
    else:
        lv.append((z1, taper, lean[0], lean[1], tx, ty))
    return R.solid(col_rings(c, r, lv, seg, seed, rough, ph, sy, yaw), tone, kind, top, skip=skip, topkind=topkind, soft=soft)


def cragblock(R, c, out, w, d, z1, seed, z0=-0.15, lean=0.08, tilt=0.12, taper=0.86, flare=1.08, bev=0.07,
              twist=0.0, tone=0.0, kind=0.0, topkind=0.0, rough=0.15, kink=None, deep=1.4):
    """A chunky block of rock standing in the face of a larger mass and
    looking along `out`. w and d are its half width and half depth. Only
    the three faces that show are built, their crown edges worn back.
    kink: (share of height, scale, push) of a break in the shaft. Returns
    the crown."""
    rng = np.random.default_rng(seed)
    o = norm(np.array(out, float)[:2])
    ca, sa = math.cos(twist), math.sin(twist)
    o = np.array([o[0] * ca - o[1] * sa, o[0] * sa + o[1] * ca])
    e = np.array([o[1], -o[0]])
    c = np.asarray(c, float)[:2]
    # plan in (across, outward), counter clockwise seen from above; the
    # front face lies off centre and turned a little
    m, hw = rng.uniform(-0.25, 0.25), rng.uniform(0.4, 0.68)
    sl = rng.uniform(-0.2, 0.2)
    plan = np.array([(1.0, -0.3), (m + hw, 0.9 + sl), (m - hw, 0.9 - sl), (-1.0, -0.3), (0.0, -1.25)])
    front = (0, 1, 2)
    plan = plan + rng.uniform(-rough, rough, plan.shape)
    plan[-1, 1] *= deep
    loc = plan * [w, d]
    P = loc[:, :1] * e + loc[:, 1:] * o
    tx, ty = rng.uniform(-tilt, tilt, 2)
    h = z1 - z0
    sh = -o * lean
    n = len(P)

    def ring(f, s, off=0.0):
        q = P * s
        xy = c + q + sh * f + off
        return np.column_stack([xy, z0 + h * f + (q[:, 0] * tx + q[:, 1] * ty) * f])
    rings = [ring(0, flare)]
    if kink is not None:
        f, s, k = kink
        rings.append(ring(f, s, o * k))
    top = ring(1, taper)
    rings.append(top.copy())
    if bev > 0:
        # only the outer corners are worn back, each by its own amount
        ctr = top[:, :2].mean(0)
        for j in range(len(front) + 1):
            b = bev * rng.uniform(0.6, 1.6) * (1.0 if 0 < j < len(front) else 0.7)
            q = top[j, :2] - ctr
            rings[-1][j, 2] -= b * 1.2
            top[j, :2] -= norm(q) * b
    rings = np.array(rings)
    allp = np.vstack([rings.reshape(-1, 3), top])
    lo, hi = allp.min(0), allp.max(0)
    ctr = (lo + hi) / 2
    si = R.stone(ctr, np.maximum((hi - lo) / 2, 1e-3), tone + rng.uniform(-0.05, 0.05), kind)
    R.block_of(si, ctr + (allp - ctr) * [0.9, 0.9, 0.97])
    for i in range(len(rings) - 1):
        for j in front:
            k = (j + 1) % n
            R.facet(si, [rings[i, j], rings[i, k], rings[i + 1, k], rings[i + 1, j]])
    if bev > 0:
        for j in front:
            k = (j + 1) % n
            R.facet(si, [rings[-1, j], rings[-1, k], top[k], top[j]], None, None, 2.0)
    R.facet(si, top, UP, None, topkind)
    return top


def ring_at(c, rx, ry, a, k=1.0):
    """Point on an oval at angle a (degrees) and the way out from it."""
    a = math.radians(a)
    ca, sa = math.cos(a), math.sin(a)
    return np.array([c[0] + ca * rx * k, c[1] + sa * ry * k]), norm(np.array([ca / rx, sa / ry]))


def sod(outline, z, dome=0.12, sink=0.1, seed=0, inner=0.62, lift=0.6, rise=0.04, rings_=2):
    """A low cushion of turf over a plan outline, its hem tucked into the
    rock under it. uv.x runs 0 at the hem to 1 on top."""
    rng = np.random.default_rng(seed)
    o = np.asarray(outline, float)
    n = len(o)
    zz = np.broadcast_to(np.asarray(z, float), (n,)).copy()
    if area2(o) < 0:
        o, zz = o[::-1], zz[::-1]
    c = o.mean(0)
    d = o - c
    R3 = lambda q, h: np.column_stack([q, h])
    zm = zz.mean()
    rows = [R3(o, zz - sink)]
    qs = [0.0]
    if rings_ > 1:
        rows.append(R3(c + d * 0.9, zz + rise + rng.uniform(0, 0.03, n))); qs.append(0.5)
    rows.append(R3(c + d * inner, zm + rise + dome * (0.75 + 0.5 * rng.uniform(0, 1, n)))); qs.append(1.0)
    v = np.vstack(rows + [np.array([[c[0], c[1], zm + rise + dome * 1.15]])])
    uv = np.concatenate([np.full(n, q) for q in qs] + [[1.0]])
    f = []
    for i in range(len(rows) - 1):
        for k in range(n):
            a, b = i * n + k, i * n + (k + 1) % n
            f += [(a, b, b + n), (a, b + n, a + n)]
    m = (len(rows) - 1) * n
    for k in range(n):
        f.append((m + k, m + (k + 1) % n, m + n))
    mesh = Mesh(v, f, None, np.column_stack([uv, np.zeros(len(uv))]))
    mesh.normals()
    mesh.n = norm(mesh.n + UP * lift)
    return mesh


def sodc(P, seed=0, tone=0.6, f=1.0, pal=GRASS):
    """Turf seen from above: clumps of blades in broader patches."""
    x, y = P[:, 0], P[:, 1]
    ox, oy, d, gap, cid = voro2(x, y, 4.5 * f, seed + 3, 1.0)
    # blades fan out of each clump
    fan = lambda a, b: np.arctan2(*voro2(a, b, 4.5 * f, seed + 3, 1.0)[:2])
    h1, A1, X1, I1, _, _ = strokes(x, y, 13 * f, seed, 1.4, 0.5, fan, 0.5, 0.5)
    h2, A2, X2, I2, _, _ = strokes(x, y, 26 * f, seed + 2, 1.5, 0.4, fan, 0.7, 0.5)
    big = nz(P, 2.2, seed)
    v = tone + big * 0.1 + (cid - 0.5) * 0.12 + (0.5 - d) * 0.3 - 0.1 * (1 - sstep(0, 0.2, gap))
    v = v + h1 * ((I1 - 0.5) * 0.22 + 0.14 * A1) - (1 - h1) * 0.12 + h2 * ((I2 - 0.5) * 0.18 + 0.1 * A2) - (1 - h2) * 0.08
    c = ramp3(pal, v)
    return over(c, c * np.array([1.14, 1.04, 0.85]), sstep(0.0, 0.7, nz(P, 1.6, seed + 7)) * 0.7)


def sodp(seed=0, tone=0.6, f=1.0):
    def paint(t):
        c = sodc(t.p, seed, tone, f)
        return dim(c, 0.12 * (1 - sstep(0.0, 0.4, t.u)))
    return paint


def outcropp(seed=0, field=None, tone=0.5, moss=0.2, gtone=0.66, f=1.0, spill=0.12):
    """Rock of an outcrop built of cragblocks. field(P) > 0 where turf lies
    over the crowns; crowns of fkind 1 carry a patch of their own, and
    blocks of kind > 0 let a little hang over their edge."""
    base = rockp(WARMROCK, tone, moss, MOSS, seed, 0.9, 0.3, edge=0.035, stretch=0.45, cracks=1.0, strata=0.0, facet=0.14, grad=0.16, joints=0.0, split=0.6)

    def paint(t, L):
        c = base(t, L)
        # streaks down the faces and one broken joint across some blocks
        side_ = np.abs(L.fn[:, 2]) < 0.5
        st = nz(t.p * [1, 1, 0.15], 9, seed + 6, 2)
        c = scale(c, 1 + 0.1 * st * side_)
        jz = L.c[:, 2] + L.h[:, 2] * (hsh(L.r * 31, 4.0) - 0.4) + (t.x - L.c[:, 0] + t.y - L.c[:, 1]) * (L.r - 0.5) * 0.6 + nz(t.p, 8, seed, 1) * 0.03
        dj = t.z - jz
        on = side_ & (hsh(L.r * 17, 8.0) > 0.45)
        c = scale(c, 1 - on * 0.35 * (1 - sstep(0.0, 0.03, np.abs(dj))) + on * 0.12 * sstep(-0.02, -0.04, dj) * (1 - sstep(-0.05, -0.1, dj)))
        g = nz(t.p, 5, seed + 3) * 0.12 + nz(t.p, 18, seed + 4, 1) * 0.06
        flat = L.fn[:, 2] > 0.55
        k = field(t.p) + g
        own = (L.fkind == 1.0)
        k = np.where(own, np.maximum(k, 0.12 + g * 1.2 - 0.1 * (1 - sstep(0.0, 0.1, L.e))), k)
        k = np.where((L.fkind == 2.0) & (L.kind > 0.5), np.maximum(k, 0.05 + g), k)
        below = (L.c[:, 2] + L.h[:, 2]) - t.z
        # a ragged fringe hangs a little way down the sides
        s = t.x * L.fn[:, 1] - t.y * L.fn[:, 0]
        rag = (n2(s * 25, L.r * 9, 1, seed) - 0.2) * 2
        side = np.where(L.kind > 0.5, spill * np.clip(rag, 0, 1.5) * L.kind - below, -1.0)
        k = np.where(flat, k, side)
        c = dim(c, 0.3 * sstep(-0.05, 0.0, k))
        return over(c, sodc(t.p, seed, gtone, f), sstep(0.0, 0.02, k))
    return paint


def emit_outcrop(K, R, paint, lift=1.0):
    """Crowns look up, so that snow settles on all of them in winter."""
    m = R.mesh(cull=True)
    up = m.n[:, 2] > 0.5
    m.n[up] = norm(m.n[up] + UP * lift)
    m.n[~up] = norm(m.n[~up] + UP * 0.12)
    K.surf(m, lambda t: paint(t, R.look(t)))
