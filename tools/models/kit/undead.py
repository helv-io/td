"""Shared builders for the armoured, skeletal and robed creatures: lofted
hard-surface plates, bones, skulls, horns, ragged cloth, hands, and a keyed
posing rig on top of Biped."""
import math
import numpy as np
from .geo import *
from .paint import Mat, rgb, mix, noise, fbm, cells, Texel
from .model import ease, lin, wave, bounce, keys
from .biped import Biped

TAU = 2 * math.pi


# ================================================================ geometry
def surf(P, wrap=True, cap0=False, cap1=False, uv=None, sharp=None, flip=False, vs=None, us=None):
    """Surface through rings P[rows, cols, 3], columns counter-clockwise seen
    from the last row. Wrapped surfaces keep a split seam so u runs 0..1."""
    P = np.asarray(P, float)
    if flip:
        P = P[:, ::-1]
        if uv is not None:
            uv = np.asarray(uv)[:, ::-1]
    R, C, _ = P.shape
    if vs is None:
        d = np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1)
        vs = np.concatenate([[0], np.cumsum(d)])
        vs = vs / max(vs[-1], 1e-9)
    if us is None:
        us = np.linspace(0, 1, C + 1 if wrap else C)
    if uv is None:
        U, W = np.meshgrid(us, vs)
        uv = np.dstack([U, W])
    elif wrap and np.shape(uv)[1] == C:
        uv = np.asarray(uv, float)
        uv = np.concatenate([uv, uv[:, :1]], 1)
    Q = np.concatenate([P, P[:, :1]], 1) if wrap else P
    K = Q.shape[1]
    verts, uvs = list(Q.reshape(-1, 3)), list(np.asarray(uv, float).reshape(-1, 2))
    F = []
    for i in range(R - 1):
        for j in range(K - 1):
            a, b = i * K + j, i * K + j + 1
            F += [(a, b, b + K), (a, b + K, a + K)]
    for cap, i, fl in ((cap0, 0, True), (cap1, R - 1, False)):
        if cap:
            c = len(verts)
            verts.append(P[i].mean(0) + (V(cap) if np.ndim(cap) else 0))
            uvs.append([0.5, float(vs[i])])
            for j in range(C):
                a, b = i * K + j, i * K + (j + 1) % K
                F.append((c, b, a) if fl else (c, a, b))
    m = Mesh(verts, F, None, uvs)
    return m.sharp(sharp) if sharp else m


def sect(n, rx, ry=None, sq=2.0, keel=0.0, back=1.0, arc=None, phase=0.0, pinch=0.0):
    """Cross-section points (x, y). Angle 0 is the front (+y) and runs toward
    -x, counter-clockwise from above. sq > 2 squares it, keel pushes a ridge
    out at the front, back scales the rear half."""
    ry = rx if ry is None else ry
    if arc is None:
        a = np.radians(phase) + np.linspace(0, TAU, n, endpoint=False)
    else:
        a = np.radians(np.linspace(arc[0], arc[1], n + 1))
    s, c = np.sin(a), np.cos(a)
    e = 2.0 / sq
    x = -np.sign(s) * np.abs(s) ** e * rx
    y = np.sign(c) * np.abs(c) ** e * ry
    y = np.where(y < 0, y * back, y)
    if keel:
        y = y + keel * np.maximum(c, 0) ** 6
    if pinch:
        x = x * (1 - pinch * np.maximum(c, 0))
    return np.stack([x, y], 1)


def stack(levels, n=12, sq=2.0, keel=0.0, back=1.0, arc=None, phase=0.0, cap0=False, cap1=False, sharp=None,
          c=(0, 0, 0), warp=None, vs=None, pinch=0.0):
    """Loft horizontal sections bottom to top. Each level is (z, rx, ry) or
    (z, rx, ry, cy) or (z, rx, ry, cy, cx), or a dict with those and any of
    sq, keel, back, dz (fn(angle) -> z offset)."""
    rows = []
    ang = (np.radians(phase) + np.linspace(0, TAU, n, endpoint=False)) if arc is None else np.radians(np.linspace(arc[0], arc[1], n + 1))
    for L in levels:
        if not isinstance(L, dict):
            L = dict(zip(("z", "rx", "ry", "cy", "cx"), L))
        q = sect(n, L["rx"], L.get("ry", L["rx"]), L.get("sq", sq), L.get("keel", keel), L.get("back", back), arc, phase, L.get("pinch", pinch))
        z = np.full(len(q), float(L["z"]))
        if "dz" in L:
            z = z + L["dz"](ang)
        rows.append(np.stack([q[:, 0] + L.get("cx", 0), q[:, 1] + L.get("cy", 0), z], 1))
    P = np.array(rows) + V(c)
    if warp is not None:
        P = warp(P)
    return surf(P, arc is None, cap0 and arc is None, cap1 and arc is None, sharp=sharp, vs=vs)


def frames_along(C, side=None):
    T = norm(np.gradient(C, axis=0))
    X = frame(T[0], side)[:, 0]
    out = []
    for t in T:
        X = X - t * np.dot(X, t)
        X = norm(X) if np.linalg.norm(X) > 1e-6 else frame(t)[:, 0]
        out.append((X, np.cross(t, X), t))
    return out


def sweep(pts, radii, n=6, rows=None, cap0=False, cap1=False, side=None, phase=0.0, sharp=None, sq=2.0, twist=0.0, shape=None):
    """Sweep a section along a path. Without `rows` and with more than two
    points the path is smoothed; rows=0 uses the points as given. radii may
    be scalars or (rx, ry) with rx along `side`."""
    pts = np.asarray(pts, float)
    if rows == 0 or (rows is None and len(pts) == 2):
        C = pts
    else:
        C = spline(pts, rows or max(4, len(pts) * 2))
    k = len(C)
    r = ramp(radii, k)
    if r.ndim == 1:
        r = np.stack([r, r], 1)
    a = np.radians(phase) + np.linspace(0, TAU, n, endpoint=False)
    e = 2.0 / sq
    ca, sa = np.cos(a), np.sin(a)
    ca, sa = np.sign(ca) * np.abs(ca) ** e, np.sign(sa) * np.abs(sa) ** e
    rings = []
    for i, (X, Y, T) in enumerate(frames_along(C, side)):
        u = i / max(1, k - 1)
        cc, ss = ca, sa
        if twist:
            b = math.radians(twist) * u
            cc, ss = ca * math.cos(b) - sa * math.sin(b), ca * math.sin(b) + sa * math.cos(b)
        q = np.outer(cc * r[i, 0], X) + np.outer(ss * r[i, 1], Y)
        if shape is not None:
            q = q * shape(u, a)[:, None]
        rings.append(C[i] + q)
    return surf(rings, True, cap0, cap1, sharp=sharp)


def along(a, b, prof, n=8, side=None, **kw):
    """Sweep a profile [(t, r) or (t, rx, ry), ...] from a (t=0) to b (t=1)."""
    a, b = V(a), V(b)
    pts = [lerp(a, b, q[0]) for q in prof]
    rad = [q[1] if len(q) == 2 else (q[1], q[2]) for q in prof]
    return sweep(pts, rad, n, rows=0, side=side, **kw)


def turn(prof, n=10, **kw):
    """Lathe of (r, z) or (rx, ry, z) about +z."""
    lv = [(q[1], q[0], q[0]) if len(q) == 2 else (q[2], q[0], q[1]) for q in prof]
    return stack(lv, n, **kw)


def blob(c=(0, 0, 0), r=1.0, n=8, rows=5, rot=None, sq=2.0):
    """A closed ellipsoid without wasted pole caps."""
    t = np.linspace(-np.pi / 2, np.pi / 2, rows + 1)[1:-1]
    q = sect(n, 1, 1, sq)
    P = np.array([np.column_stack([q * math.cos(a), np.full(n, math.sin(a))]) for a in t])
    m = surf(P, True, (0, 0, -1 - math.sin(t[0])), (0, 0, 1 - math.sin(t[-1])))
    return m.xf(rot, c, r)


def dome(prof, n=10, top=None, **kw):
    """Open-bottomed lathe closed by a point at height `top`."""
    z1 = prof[-1][-1]
    return turn(prof, n, cap1=(0, 0, (top if top is not None else z1) - z1 + 1e-6), **kw)


def stud(c, nrm, r, h=None, n=4, rot=45):
    """A cheap rivet or pyramid spike standing on a surface."""
    h = r * 0.8 if h is None else h
    F = frame(nrm)
    a = np.radians(rot) + np.linspace(0, TAU, n, endpoint=False)
    base = np.stack([np.cos(a) * r, np.sin(a) * r, np.full(n, -r * 0.15)], 1)
    v = np.vstack([base, [[0, 0, h]]])
    f = [(i, (i + 1) % n, n) for i in range(n)]
    uv = np.vstack([np.zeros((n, 2)), [[0.5, 1]]])
    return Mesh(v, f, None, uv).flat().xf(F, c)


def thorn(base, tip, r, n=5, bend=(0, 0, 0), rows=3, flat=1.0, side=None, cap=False, sharp=None):
    a, b, k = V(base), V(tip), V(bend)
    if rows <= 1:
        F = frame(b - a, side)
        ang = np.linspace(0, TAU, n, endpoint=False) + np.pi / n
        ring_ = a + np.outer(np.cos(ang) * r * flat, F[:, 0]) + np.outer(np.sin(ang) * r, F[:, 1])
        v = np.vstack([ring_, [b]])
        f = [(i, (i + 1) % n, n) for i in range(n)]
        if cap:
            f += [(0, i + 1, i) for i in range(1, n - 1)]
        out = Mesh(v, f, None, np.vstack([np.zeros((n, 2)), [[0.5, 1]]]))
        return out.flat() if sharp else out
    ts = np.linspace(0, 1, rows + 1)
    pts = [lerp(a, b, t) + k * 4 * t * (1 - t) for t in ts]
    rr = [r * (1 - t) ** 0.85 for t in ts[:-1]]
    m = sweep(pts[:-1], [(q * flat, q) for q in rr], n, rows=0, side=side)
    return _tip(m, n, rows, b, cap, sharp)


def _tip(m, n, rows, tip, cap=False, sharp=None):
    """Close the last ring of a wrapped surf with a point."""
    K = n + 1
    v = np.vstack([m.v, [tip]])
    uv = np.vstack([m.uv * [1, (rows - 1) / rows], [[0.5, 1]]])
    o = (rows - 1) * K
    F = list(m.f) + [(o + j, o + j + 1, len(v) - 1) for j in range(n)]
    if cap:
        v = np.vstack([v, [m.v[:n].mean(0)]]); uv = np.vstack([uv, [[0.5, 0]]])
        F += [(len(v) - 1, j + 1, j) for j in range(n)]
    out = Mesh(v, F, None, uv)
    return out.sharp(sharp) if sharp else out


def horn(pts, r, n=6, rows=7, taper=0.9, flat=1.0, side=None, ridges=0.0, cap=False, prof=None):
    """A curved horn through points, ending in a point at the last one."""
    C = spline(pts, rows + 1)
    ts = np.linspace(0, 1, rows + 1)[:-1]
    rr = r * (1 - ts) ** taper if prof is None else r * ramp(prof, rows + 1)[:-1]
    if ridges:
        rr = rr * (1 + ridges * (np.arange(rows) % 2))
    m = sweep(C[:-1], [(q * flat, q) for q in rr], n, rows=0, side=side)
    return _tip(m, n, rows, C[-1], cap)


def prism(c, half, ch=0.0, rot=None, taper=1.0, bevel=0.0, sharp=30):
    """A box with chamfered upright edges; cheaper than a full bevel."""
    h = V(half)
    ch = min(ch or h[:2].min() * 0.3, h[0] * 0.95, h[1] * 0.95)

    def ring(z, s, i=0.0):
        x, y, k = h[0] * s - i, h[1] * s - i, ch * s
        return [(x, -y + k, z), (x, y - k, z), (x - k, y, z), (-x + k, y, z), (-x, y - k, z), (-x, -y + k, z), (-x + k, -y, z), (x - k, -y, z)]
    if bevel > 0:
        P = [ring(-h[2], 1, bevel), ring(-h[2] + bevel, 1), ring(h[2] - bevel, taper), ring(h[2], taper, bevel)]
    else:
        P = [ring(-h[2], 1), ring(h[2], taper)]
    return surf(P, True, True, True, sharp=sharp).xf(rot, c)


def cube(c, half, rot=None, taper=(1, 1), shift=(0, 0)):
    """A 12 triangle box whose top may taper and shift."""
    h = V(half)
    s = np.array([[1, -1], [1, 1], [-1, 1], [-1, -1]], float)
    lo = np.column_stack([s * h[:2], np.full(4, -h[2])])
    hi = np.column_stack([s * h[:2] * V(taper) + V(shift), np.full(4, h[2])])
    return surf([lo, hi], True, True, True).flat().xf(rot, c)


def patch(fn, nu, nv, lip=0.0, wrap=False, sharp=None, flip=False, back=False, uvf=None):
    """A plate over fn(u, v) -> point. `lip` folds the border inward by that
    depth so the plate reads as thick; `back` closes it fully."""
    C = nu if wrap else nu + 1
    us = np.linspace(0, 1, C, endpoint=not wrap)
    vs = np.linspace(0, 1, nv + 1)
    P = np.array([[fn(u, v) for u in us] for v in vs], float)
    U, W = np.meshgrid(us, vs)
    uv = np.dstack([U, W]) if uvf is None else uvf(U, W)
    m = surf(P, wrap, uv=uv, flip=flip)
    if lip <= 0:
        return m.sharp(sharp) if sharp else m
    N = m.normals()
    K = nu + 1
    G = m.v.reshape(nv + 1, K, 3); NN = N.reshape(nv + 1, K, 3); UV = m.uv.reshape(nv + 1, K, 2)
    if back:
        inner = G - NN * lip
        bm = surf(inner[:, :C] if wrap else inner, wrap, uv=UV[:, :C] if wrap else UV, flip=True)
    if wrap:
        loops = [[(0, j) for j in range(K)], [(nv, j) for j in range(K - 1, -1, -1)]]
    else:
        loops = [[(0, j) for j in range(K)] + [(i, K - 1) for i in range(1, nv + 1)] + [(nv, j) for j in range(K - 2, -1, -1)] + [(i, 0) for i in range(nv - 1, -1, -1)]]
    parts = [m.sharp(sharp) if sharp else m]
    if back:
        parts.append(bm)
    for lp in loops:
        A = np.array([G[i, j] for i, j in lp]); Nn = np.array([NN[i, j] for i, j in lp]); T = np.array([UV[i, j] for i, j in lp])
        Bq = A - Nn * lip
        if not back:
            ctr = G.reshape(-1, 3).mean(0)
            Bq = Bq + (ctr - A) * 0.12
        r = surf([Bq, A], False, uv=np.array([T, T]))
        parts.append(r.flat() if sharp else r)
    return join(parts)


def shell(prof, n=10, arc=None, sq=2.0, sy=1.0, lip=0.012, sharp=40, top=None, dz=None, phase=0.0, keel=0.0):
    """An armour shell revolved about +z from (r, z) pairs listed from the
    rim upward. The rim folds inward by `lip`. dz(angle, i) offsets heights;
    angle 0 is +y."""
    ang = (np.radians(phase) + np.linspace(0, TAU, n, endpoint=False)) if arc is None else np.radians(np.linspace(arc[0], arc[1], n + 1))
    prof = list(prof)
    full = ([(prof[0][0] - lip, prof[0][1] + lip * 0.3)] if lip > 0 else []) + prof
    rows = []
    for i, (r, z) in enumerate(full):
        q = sect(n, r, r * sy, sq, keel, 1.0, arc, phase)
        zz = np.full(len(q), float(z))
        if dz is not None:
            zz = zz + dz(ang, max(0, i - (1 if lip > 0 else 0)))
        rows.append(np.column_stack([q, zz]))
    cap = (0, 0, top - prof[-1][1] + 1e-6) if top is not None and arc is None else False
    return surf(rows, arc is None, False, cap, sharp=sharp)


def crystal(c, r, up, down=None, n=5, rot=None, mid=0.0):
    """A faceted bipyramid along +z."""
    down = up * 0.6 if down is None else down
    a = np.linspace(0, TAU, n, endpoint=False)
    ring_ = lambda z, s: np.stack([np.cos(a) * r * s, np.sin(a) * r * s, np.full(n, z)], 1)
    if mid > 0:
        P = [ring_(-mid, 0.9), ring_(mid, 1.0)]
        m = surf(P, True, (0, 0, -down), (0, 0, up), vs=[0.3, 0.6])
    else:
        m = surf([ring_(0, 1.0), ring_(up * 0.25, 0.95)], True, (0, 0, -down), (0, 0, up * 0.75), vs=[0.35, 0.5])
    return m.flat().xf(rot, c)


def leaf(base, tip, w, side=(1, 0, 0), bend=(0, 0, 0), rows=4, fold=0.25, prof=(0.3, 1.0, 0.9, 0.5, 0.0)):
    """A folded single-layer blade: feather, ear, rag. u across, v along."""
    a, b, k = V(base), V(tip), V(bend)
    d = norm(b - a)
    s = norm(V(side) - d * np.dot(side, d))
    nrm = np.cross(s, d)
    ts = np.linspace(0, 1, rows + 1)
    ww = ramp(prof, rows + 1) * w
    P = []
    for t, q in zip(ts, ww):
        c = lerp(a, b, t) + k * 4 * t * (1 - t)
        q = max(q, w * 0.04)
        P.append([c - s * q, c + nrm * q * fold, c + s * q])
    return surf(P, False, us=[0, 0.5, 1], vs=ts)


def ribbon(pts, widths, side=(1, 0, 0), rows=None, fold=0.0, cols=None):
    """A strip of cloth along a path; u across, v along."""
    C = spline(pts, rows) if rows else np.asarray(pts, float)
    w = ramp(widths, len(C))
    cols = cols or (3 if fold else 2)
    P = []
    for (X, Y, T), c, q in zip(frames_along(C, side), C, w):
        P.append([c + X * q * (2 * s - 1) + Y * fold * q * (1 - abs(2 * s - 1)) for s in np.linspace(0, 1, cols)])
    return surf(P, False)


def band(pts, w, th, out, rows=None, caps=False):
    """A flat strap along points lying on a surface whose outward direction
    is `out` (a vector or fn(point) -> vector)."""
    C = spline(pts, rows) if rows else np.asarray(pts, float)
    T = norm(np.gradient(C, axis=0))
    P = []
    for c, t in zip(C, T):
        o = norm(out(c) if callable(out) else out)
        s = norm(np.cross(t, o)); o = np.cross(s, t)
        # counter-clockwise seen from the end of the path
        P.append([c - s * w - o * th * 0.3, c - s * w * 0.85 + o * th, c + s * w * 0.85 + o * th, c + s * w - o * th * 0.3])
    P = np.array(P)
    # check winding: s x o should equal t for outward faces
    m = surf(P, False, sharp=50)
    t0 = T[0]; o0 = norm(out(C[0]) if callable(out) else out)
    tri = m.v[m.f[2]]
    if np.dot(np.cross(tri[1] - tri[0], tri[2] - tri[0]), o0) < 0:
        m = surf(P, False, sharp=50, flip=True)
    return m


# ================================================================ paint
def local(F, o, s=1.0):
    """fn(texel) -> texel coordinates in a local frame."""
    F, o = np.asarray(F, float), V(o)
    return lambda t: ((t.p - o) @ F) / s


def over(*fns):
    """Chain over(t, c) functions."""
    def f(t, c):
        for g in fns:
            if g is not None:
                c = g(t, c)
        return c
    return f


def tint(col, fn, k=1.0):
    col = rgb(col)
    return lambda t, c: mix(c, col, np.clip(fn(t) * k, 0, 1))


def shade(fn):
    return lambda t, c: c * np.asarray(fn(t))[..., None] if np.ndim(fn(t)) else c * fn(t)


def edge_v(a=0.08, b=0.08, soft=0.04):
    """Mask near v=0 and v=1."""
    def f(t):
        m = np.zeros(len(t.v))
        if a > 0:
            m = np.maximum(m, 1 - sstep(a - soft, a + soft, t.v))
        if b > 0:
            m = np.maximum(m, sstep(1 - b - soft, 1 - b + soft, t.v))
        return m
    return f


def edge_uv(a=0.1, soft=0.05, aspect=1.0):
    def f(t):
        d = np.minimum(np.minimum(t.u, 1 - t.u) * aspect, np.minimum(t.v, 1 - t.v))
        return 1 - sstep(a - soft, a + soft, d)
    return f


def line(x, at, w, soft=None):
    soft = w * 0.6 if soft is None else soft
    return 1 - sstep(w, w + soft, np.abs(x - at))


def steel(base="#5a5a5e", dark="#2a2a30", light="#9a9894", trim=None, mask=None, extra=None, metal=0.45, gloss=0.5, wear=0.5, seed=0):
    """Painted plate: mottled, lighter on top, worn edges where mask says."""
    b, d, l = rgb(base), rgb(dark), rgb(light)
    tr = rgb(trim) if trim is not None else l

    def ov(t, c):
        up = np.clip(t.n[:, 2], -1, 1)
        c = mix(c, l, sstep(0.2, 1.0, up) * 0.45)
        c = mix(c, d, sstep(0.1, -0.7, up) * 0.6)
        # broad hammered dents and a few bright scratches
        dn = fbm(t.p, 22, 2, seed + 5)
        c = c * (0.82 + 0.36 * dn)[:, None]
        sc = noise(t.p * [1, 1.3, 4], 38, seed + 7)
        c = mix(c, l, sstep(0.74, 0.84, sc) * 0.5 * wear)
        if mask is not None:
            k = mask(t) * (0.65 + 0.35 * noise(t.p, 30, seed + 3))
            c = mix(c, tr, np.clip(k, 0, 1))
        return extra(t, c) if extra else c
    return Mat(b, "metal", dark=d, light=l, amount=0.55, scale=14, metal=metal, gloss=gloss, seed=seed, over=ov)


def rusty(base="#7a5236", rust="#8a4a22", bare="#8d857a", dark="#3a2416", mask=None, extra=None, seed=0, amount=0.5, metal=0.3):
    b, r, s, d = rgb(base), rgb(rust), rgb(bare), rgb(dark)

    def col(t):
        n1 = fbm(t.p, 16, 3, seed)
        n2 = noise(t.p, 45, seed + 4)
        c = mix(b, r, sstep(0.66 - amount * 0.3, 0.80 - amount * 0.3, n1))
        c = mix(c, s, sstep(0.42, 0.30, n1) * 0.7)
        c = mix(c, d, sstep(0.70, 0.85, n2) * 0.5)
        return c * (1 + 0.15 * t.n[:, 2])[:, None]

    def ov(t, c):
        if mask is not None:
            c = mix(c, np.minimum(1, s * 1.25), np.clip(mask(t) * (0.5 + 0.5 * noise(t.p, 35, seed)), 0, 1))
        return extra(t, c) if extra else c
    return Mat(col, "metal", amount=0.35, scale=20, metal=metal, gloss=0.4, seed=seed, over=ov)


def bonemat(base="#d8c8a4", dark="#8a7050", light="#f4ead0", extra=None, seed=0, cracks=0.0):
    def ov(t, c):
        if cracks:
            _, gap, cid = cells(t.p + (noise(t.p, 30, seed)[:, None] - 0.5) * 0.02, 14, seed + 2)
            c = mix(c, rgb(dark) * 0.6, (1 - sstep(0.0, 0.05, gap)) * (cid > 0.55) * cracks)
        return extra(t, c) if extra else c
    return Mat(base, "bone", dark=dark, light=light, amount=0.5, scale=16, seed=seed, over=ov, gloss=0.3)


def hornmat(root="#6a5238", mid="#c8b088", tip="#efe4c8", rings=7, extra=None):
    def col(t):
        v = t.v
        c = mix(root, mid, sstep(0.0, 0.45, v))
        c = mix(c, tip, sstep(0.5, 1.0, v))
        g = np.sin(v * rings * TAU + noise(t.p, 20) * 2)
        return c * (1 - 0.22 * sstep(0.5, 0.95, g) * (1 - v))[:, None]
    return Mat(col, "bone", amount=0.25, scale=20, over=extra)


def clothmat(base, dark=None, light=None, grime=None, hem=0.35, trim=None, trimw=0.0, folds=0, extra=None, seed=0, scale=16, amount=0.6, axis=(0, 0, 1)):
    """Cloth for sheets whose v runs from the top (0) to the hem (1)."""
    b = rgb(base)
    d = rgb(dark) if dark is not None else b * np.array([0.55, 0.5, 0.6])
    l = rgb(light) if light is not None else np.minimum(1, b * 1.35 + 0.03)
    g = rgb(grime) if grime is not None else d * 0.8

    def ov(t, c):
        if folds:
            f = np.sin(t.u * folds * TAU + noise(t.p, 6, seed) * 3)
            c = c * (1 + 0.16 * f * sstep(0, 0.6, t.v))[:, None]
        if trim is not None and trimw > 0:
            c = mix(c, trim, sstep(1 - trimw - 0.02, 1 - trimw + 0.01, t.v))
        if hem > 0:
            k = sstep(1 - hem, 1.0, t.v + (noise(t.p, 25, seed + 1) - 0.5) * 0.2)
            c = mix(c, g, k * 0.75)
        return extra(t, c) if extra else c
    return Mat(b, "cloth", dark=d, light=l, scale=scale, amount=amount, seed=seed, over=ov, axis=axis)


def woodmat(base="#5e3e24", dark="#2e1c10", light="#8a6238", axis=(0, 0, 1), extra=None, scale=30):
    return Mat(base, "wood", dark=dark, light=light, axis=axis, scale=scale, amount=0.7, over=extra)


def leathermat(base="#5a3a22", dark=None, light=None, extra=None, scale=18):
    return Mat(base, "leather", dark=dark, light=light, scale=scale, amount=0.55, over=extra)


# ================================================================ parts
class Kit:
    """Collects meshes per (bone, material) and adds them in one go."""

    def __init__(self, m):
        self.m = m
        self.groups = {}

    def add(self, mesh, bone, material, sym=False, texel=1.0, ao=1.0):
        if mesh is None:
            return
        if not isinstance(bone, str) or not isinstance(material, Mat):
            self.m.add(mesh, bone, material, sym=sym, texel=texel, ao=ao)
            return mesh
        k = (bone, id(material), sym, texel, ao)
        self.groups.setdefault(k, (material, []))[1].append(mesh)
        return mesh

    def done(self):
        for (bone, _, sym, texel, ao), (mt, ms) in self.groups.items():
            self.m.add(join(ms) if len(ms) > 1 else ms[0], bone, mt, sym=sym, texel=texel, ao=ao)
        self.groups = {}


def longbone(a, b, r, knob=1.7, n=5, bow=(0, 0, 0), side=None, ends=(1, 1), flat=1.0, lite=False):
    """A stylised long bone with swollen ends."""
    a, b, k = V(a), V(b), V(bow)
    ka, kb = 1 + (knob - 1) * ends[0], 1 + (knob - 1) * ends[1]
    if lite:
        ts, rs = [0.04, 0.25, 0.75, 0.96], [ka, 1.0, 0.95, kb]
    else:
        ts, rs = [0.0, 0.1, 0.3, 0.7, 0.9, 1.0], [ka * 0.8, ka, 1.0, 0.95, kb, kb * 0.8]
    pts = [lerp(a, b, t) + k * 4 * t * (1 - t) for t in ts]
    L = np.linalg.norm(b - a); d = (b - a) / L
    e = r * (1.0 if lite else 0.6)
    return sweep(pts, [(r * q * flat, r * q) for q in rs], n, rows=0, side=side, cap0=tuple(-d * e), cap1=tuple(d * e), phase=45 if n == 4 else 0)


def bonefist(r, k=1, haft=0.018, fingers=3):
    """Skeletal fingers wrapped round a haft, in the gear frame."""
    parts = [sweep([(haft + r * 0.3, -r * 1.1, 0), (haft + r * 0.4, -r * 0.4, 0), (haft + r * 0.35, r * 0.3, 0)],
                   [(r * 0.4, r * 0.25), (r * 0.7, r * 0.22), (r * 0.72, r * 0.24)], 4, rows=0, side=(0, 0, 1), cap0=True, cap1=True, phase=45)]
    h = r * 1.4 / fingers
    for i in range(fingers):
        z = -r * 0.7 + h * (i + 0.5)
        R_ = haft + h * 0.4
        pts = [(R_ * 1.05, r * 0.1, z), (R_ * 0.6, R_ * 1.05, z), (-R_ * 0.6, R_ * 1.0, z), (-R_ * 1.05, -R_ * 0.1, z)]
        parts.append(sweep(pts, [h * 0.62, h * 0.58, h * 0.55, h * 0.3], 3, rows=0, side=(0, 0, 1)))
    parts.append(sweep([(haft * 0.5, -r * 0.8, r * 0.4), (-haft - r * 0.3, -r * 0.4, r * 0.7), (-haft - r * 0.25, r * 0.25, r * 0.62)], [r * 0.3, r * 0.28, r * 0.14], 3, rows=0))
    m = join(parts)
    return m if k > 0 else m.mirrored()


def miniskull(c, r, R=None, n=8, snout=1.0, jaw=True, wide=1.0):
    """A cheap angular skull facing +y in frame R, for trophies and buckles.
    Returns (mesh, fn(t) -> local coords) for skullpaint."""
    R = np.eye(3) if R is None else (rotm(*R) if np.shape(R) == (3,) else np.asarray(R))
    # sections from the back of the cranium to the tip of the snout: (y, half width, top, bottom)
    S = [(-0.95, 0.35, 0.45, -0.15), (-0.6, 0.78, 0.85, -0.45), (-0.05, 0.92, 0.95, -0.55), (0.45, 0.86, 0.72, -0.62),
         (0.72, 0.62, 0.30, -0.72), (0.72 + 0.38 * snout, 0.40, 0.02 - 0.1 * snout, -0.78)]
    if not jaw:
        S = [(a, b, c_, max(d, -0.5)) for a, b, c_, d in S]
    rows = []
    ang = np.linspace(0, TAU, n, endpoint=False) + np.pi / n
    for i, (yy, w, tp, bt) in enumerate(S):
        cx, cz = np.cos(ang), np.sin(ang)
        e = 0.8
        x = np.sign(cx) * np.abs(cx) ** e * w * wide
        z = (tp + bt) / 2 + np.sign(cz) * np.abs(cz) ** e * (tp - bt) / 2
        x = x * np.where(cz < 0, 0.82, 1.0)
        rows.append(np.stack([x, np.full(n, yy), z], 1))
    # (x, z) counter-clockwise is clockwise seen from +y
    m = surf(rows, True, (0, -0.1, 0), (0, 0.08, -0.05), flip=True, sharp=55)
    return m.xf(R, c, r), local(R, c, r)


def skullpaint(loc, base="#d8c8a4", dark="#8a7050", hole="#1e140e", glow=None, sym=False, snout=1.0):
    """Bone with painted sockets for miniskull."""
    def L(t):
        if sym:
            q = t.p.copy(); q[:, 0] = np.abs(q[:, 0])
            return loc(Texel(q, t.n, t.uv))
        return loc(t)
    tipy = 0.72 + 0.38 * snout

    def ov(t, c):
        q = L(t); x, y, z = np.abs(q[:, 0]), q[:, 1], q[:, 2]
        c = mix(c, dark, sstep(0.0, -0.8, z) * 0.5)
        # slanted sockets wrapping round the brow
        ex, ez = x - 0.42, z - 0.14 - (x - 0.42) * 0.35
        e = np.hypot(ex / 0.27, ez / 0.24)
        front = sstep(0.25, 0.45, y)
        c = mix(c, dark, (1 - sstep(1.0, 1.7, e)) * front * 0.6)
        c = mix(c, hole, (1 - sstep(0.85, 1.1, e)) * front)
        if glow:
            c = mix(c, glow, (1 - sstep(0.25, 0.55, e)) * front)
        nz = np.hypot(x / 0.13, (z + 0.30) / 0.17)
        c = mix(c, hole, (1 - sstep(0.8, 1.2, nz * (1 + np.clip(z + 0.3, 0, 1) * 4))) * sstep(tipy - 0.3, tipy - 0.15, y))
        fr = sstep(0.3, 0.5, y)
        a = np.arctan2(q[:, 0], y - 0.3)
        teeth = (np.abs(((a * 4.5) % 1) - 0.5) > 0.33) & (z < -0.52)
        c = mix(c, hole, teeth * fr * 0.75)
        c = mix(c, hole, line(z, -0.53, 0.025) * fr * 0.7)
        return c
    return bonemat(base, dark, extra=ov, cracks=0.4)


def feather(base, tip, w, side=(1, 0, 0), bend=(0, 0, 0), rows=4):
    return leaf(base, tip, w, side, bend, rows, fold=0.3, prof=(0.15, 0.8, 1.0, 0.75, 0.1))


def feathermat(base="#e8dcc0", tipc="#4a3020", quill="#8a7458", bands=0.0, bandc=None):
    def col(t):
        c = mix(base, tipc, sstep(0.55, 0.7, t.v + 0.08 * np.abs(t.u - 0.5)))
        if bands:
            c = mix(c, bandc or tipc, (np.sin((t.v - np.abs(t.u - 0.5) * 0.4) * bands * TAU) > 0.4) * 0.6)
        barb = np.sin((t.v * 14 - np.abs(t.u - 0.5) * 6) * TAU)
        c = c * (0.92 + 0.08 * barb)[:, None]
        return mix(c, quill, line(t.u, 0.5, 0.04, 0.05) * 0.8)
    return Mat(col, "matte")


# ---------------------------------------------------------------- cloth shapes
def ragged(n, depth=0.3, seed=0, wrap=False, every=2):
    """Per column length factors for a torn hem: long points and short notches."""
    rng = np.random.default_rng(seed)
    C = n if wrap else n + 1
    out = np.ones(C)
    off = rng.integers(0, every)
    for i in range(C):
        if (i + off) % every == 0:
            out[i] = 1 - depth * 0.5 * rng.random() ** 1.5
        else:
            out[i] = 1 - depth * (0.5 + 0.6 * rng.random())
    return out


def drape(top, bot, n=8, rows=4, hem=None, fold=0.0, folds=3, bulge=None, wrap=False, phase=0.0, out=None):
    """Cloth hanging between two curves top(u) and bot(u). hem: per column
    length factors. fold pushes alternating columns along `out`(u, p)."""
    C = n if wrap else n + 1
    us = np.linspace(0, 1, C, endpoint=not wrap)
    hem = np.ones(C) if hem is None else np.asarray(hem)
    P = np.zeros((rows + 1, C, 3)); UV = np.zeros((rows + 1, C, 2))
    for j, u in enumerate(us):
        a, b = V(top(u)), V(bot(u))
        for i in range(rows + 1):
            v = i / rows
            # tears reach up into the lower rows
            w = v * (1 - (1 - hem[j]) * v ** 1.5) if i < rows else hem[j]
            p = lerp(a, b, w)
            if bulge is not None:
                p = p + V(bulge(u, w))
            if fold:
                o = V(out(u, p)) if out else norm(V(p[0], p[1], 0))
                p = p + o * fold * math.sin(u * folds * TAU + phase) * (0.25 + 0.75 * w)
            P[i, j] = p; UV[i, j] = (u, v)
    return P, UV


def cloth(P, UV, wrap=False, centre=None, outward=None):
    """Mesh from a drape grid with faces turned away from `centre`."""
    m = surf(P, wrap, uv=UV)
    tri = m.v[m.f]
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    mid = tri.mean(1)
    if outward is not None:
        o = np.broadcast_to(V(outward), mid.shape)
    else:
        c = V(centre) if centre is not None else np.zeros(3)
        o = mid - c; o[:, 2] = 0
    if (fn * o).sum() < 0:
        m = surf(P, wrap, uv=UV, flip=True)
    return m


def along_w(s, names, parent=None, root=0.25, soft=0.5):
    """Weights for coordinate s in bone units along a chain."""
    s = np.asarray(s, float)
    W = {}
    k = len(names)
    for i, n in enumerate(names):
        lo = sstep(i - soft * 0.5, i + soft * 0.5, s) if i > 0 else np.ones_like(s)
        hi = 1 - sstep(i + 1 - soft * 0.5, i + 1 + soft * 0.5, s) if i < k - 1 else np.ones_like(s)
        W[n] = lo * hi
    if parent:
        r = 1 - sstep(-root * 0.3, root, s)
        for n in names:
            W[n] = W[n] * (1 - r)
        W[parent] = W.get(parent, 0) + r
    return W


def uvw(mesh, fn):
    """Weight function driven by the mesh's own uv: fn(u, v, P) -> dict."""
    uv = mesh.uv.copy()
    return lambda P: fn(uv[:, 0], uv[:, 1], P)


# ================================================================ rotation helpers
def gear(d, edge):
    """Gear frame: +z along d, +y toward edge."""
    z = norm(d)
    y = V(edge) - z * np.dot(edge, z)
    if np.linalg.norm(y) < 1e-6:
        y = frame(z)[:, 1]
    y = norm(y)
    return np.stack([np.cross(y, z), y, z], 1)


def slerp(A, B, w):
    """Rotate from matrix A toward B along the shortest arc."""
    if w <= 0:
        return A
    if w >= 1:
        return B
    D = A.T @ B
    c = np.clip((np.trace(D) - 1) / 2, -1, 1)
    ang = math.acos(c)
    if ang < 1e-5:
        return A
    if c < -0.9999:
        M = (D + np.eye(3)) / 2
        ax = norm(M[:, np.argmax(np.diag(M))])
    else:
        ax = np.array([D[2, 1] - D[1, 2], D[0, 2] - D[2, 0], D[1, 0] - D[0, 1]]) / (2 * math.sin(ang))
    return A @ axis_angle(ax, math.degrees(ang) * w)


EASE = {
    "e": ease,
    "l": lambda u: u,
    "o": lambda u: 1 - (1 - u) ** 3,
    "o2": lambda u: 1 - (1 - u) ** 2,
    "i": lambda u: u * u,
    "i3": lambda u: u ** 3,
    "s": lambda u: u * u * u * (u * (6 * u - 15) + 10),
    "b": lambda u: 1 + 2.2 * (u - 1) ** 3 + 1.2 * (u - 1) ** 2,
    "h": lambda u: 0.0 if u < 1 else 1.0,
}


def ismat(v):
    return isinstance(v, np.ndarray) and v.shape == (3, 3)


def mixst(a, b, w):
    out = {}
    for k, x in a.items():
        y = b.get(k, x)
        if ismat(x):
            out[k] = slerp(x, y, min(1, max(0, w))) if w <= 1 else y
        else:
            out[k] = x + (y - x) * w
    return out


def st(base, **kw):
    """A copy of a state with changes. Pairs like w=(pos, dir, edge) set
    w and wq together."""
    o = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in base.items()}
    for k, v in kw.items():
        if k in ("W", "O", "WG", "OG"):
            key = k[0].lower() + k[1:]
            o[key] = V(v[0]); o[key + "q"] = gear(v[1], v[2])
            if len(v) > 3:
                o[key + "p"] = V(v[3])
        elif isinstance(v, (tuple, list, np.ndarray)):
            o[k] = np.asarray(v, float)
        else:
            o[k] = float(v)
    return o


def add(s, **kw):
    """Add offsets to a state in place."""
    for k, v in kw.items():
        s[k] = s[k] + (np.asarray(v, float) if isinstance(v, (tuple, list, np.ndarray)) else v)
    return s


class Track:
    """Keyed states. Each key changes some fields of the one before."""

    def __init__(self, base):
        self.base = base
        self.k = [(0.0, base, "e")]

    def key(self, t, e="e", **kw):
        self.k.append((t, st(self.k[-1][1], **kw), e))
        return self

    def home(self, t=1.0, e="e", **kw):
        self.k.append((t, st(self.base, **kw), e))
        return self

    def __call__(self, t):
        ks = self.k
        if t <= ks[0][0]:
            return st(ks[0][1])
        for (t0, a, _), (t1, b, e) in zip(ks, ks[1:]):
            if t <= t1:
                u = (t - t0) / max(t1 - t0, 1e-9)
                f = EASE[e] if isinstance(e, str) else e
                return mixst(a, b, f(u))
        return st(ks[-1][1])


# ================================================================ rig
class Rig(Biped):
    """Biped with a keyed pose state and gear in either hand.

    State fields: hip, hr (hip offset and rotation), tr (torso), hd (head),
    look, fR/fL foot offsets, rR/rL foot rotations, kR/kL knee poles,
    w/wq/wp main hand grip, gear frame and elbow pole, o/oq/op the same for
    the off hand, two (0..1 pulls the off hand onto the haft), wg/og (0..1
    moves that hand to the world-space target wG/wGq or oG/oGq), fk (0..1
    moves the legs from IK to the angles lR/lL)."""

    def __init__(self, m, main="R", legs=True, **kw):
        super().__init__(m, **kw)
        if not legs:
            # legless: drop the leg bones Biped just made
            for b in [b for b in m.bones if b.name.split(".")[0] in ("thigh", "shin", "foot")]:
                del m.index[b.name]
            m.bones = [b for b in m.bones if b.name in m.index]
            m.index = {b.name: i for i, b in enumerate(m.bones)}
        self.main = main
        self.off = "L" if main == "R" else "R"
        self.k = 1 if main == "R" else -1
        self.two = 0.15
        self.give = {"R": 0.0, "L": 0.0}
        self.hooks = []
        self.pre, self.mid = [], []
        self.sole = (self.foot, self.foot * 0.4)
        self.cloud = None
        self.legs_on = legs
        self.reachlog = []

    # ---- gear
    def mount_on(self, side, fwd=(0, 1, 0.3), bone=True):
        """Define the gear frame of a hand. Returns fn(mesh) -> placed mesh."""
        k = 1 if side == "R" else -1
        g = self.grip * [k, 1, 1]
        fd = self.fd * [k, 1, 1]
        z = norm(V(fwd) * [k, 1, 1])
        F = gear(z, fd)
        if bone:
            self.m.bone(f"prop.{side}", f"hand.{side}", g, g + z * 0.1 * self.H)
        self.props[side] = (F, g)
        return lambda mesh: mesh.xf(F, g)

    def gpt(self, side, p):
        F, g = self.props[side]
        return g + F @ V(p)

    def gloc(self, side):
        F, g = self.props[side]
        return local(F, g)

    def gaxis(self, side, d=(0, 0, 1)):
        return self.props[side][0] @ V(d)

    # ---- state
    def base(self, **kw):
        H = self.H
        s = dict(hip=V(0, 0, -0.03), hr=V(0, 0, 0), tr=V(5, 0, 0), hd=V(0, 0, 0), look=0.6,
                 fR=V(0.02, -0.04, 0), fL=V(-0.02, 0.04, 0), rR=V(0, 0, -8), rL=V(0, 0, 8),
                 kR=V(0.25, 1, 0.1), kL=V(-0.25, 1, 0.1),
                 w=V(self.k * (self.shw + 0.08), 0.15, self.hip + 0.05), wq=gear((0, 0.5, 1), (0, 1, -0.5)), wp=V(0.7 * self.k, -0.5, -0.5),
                 o=V(-self.k * (self.shw + 0.08), 0.1, self.hip), oq=gear((0, 1, 0.3), (0, 0.3, -1)), op=V(-0.7 * self.k, -0.5, -0.5),
                 two=0.0, free=1.0, wfree=0.0, wg=0.0, og=0.0, wG=V(0, 0, 0), wGq=np.eye(3), oG=V(0, 0, 0), oGq=np.eye(3),
                 lvl=0.0, fk=0.0, lR=V(0, 0, 0, 0), lL=V(0, 0, 0, 0))
        return st(s, **kw)

    def body(self, p, s):
        p.move("hips", *s["hip"])
        p.rot("hips", *s["hr"])
        self.torso(p, *s["tr"], look=s["look"])
        p.rot("head", *s["hd"])

    def feet(self, p, s):
        for sd, k in (("R", 1), ("L", -1)):
            tgt = self.an * [k, 1, 1] + s["f" + sd]
            R = rotm(*s["r" + sd])
            # roll over the toe or the heel so the sole stays on the ground
            piv = V(0, self.sole[0] if s["r" + sd][0] > 0 else -self.sole[1], -self.ankle)
            tgt = tgt + piv - R @ piv
            p.reach(f"thigh.{sd}", f"shin.{sd}", f"foot.{sd}", tgt, s["k" + sd], R)
            self.reachlog.append((f"foot.{sd}", float(np.linalg.norm(p.where(f"foot.{sd}") - tgt))))

    def loose_legs(self, p, s):
        """Blend the legs from IK toward FK angles lR/lL = (thigh pitch,
        thigh out, knee bend, foot pitch)."""
        w = s["fk"]
        for sd, k in (("R", 1), ("L", -1)):
            a = s["l" + sd]
            fk = [rotm(a[0], -a[1] * k, 0), rotm(a[2], 0, 0), rotm(a[3], 0, 0)]
            for b, R in zip(("thigh", "shin", "foot"), fk):
                i = p.i(f"{b}.{sd}")
                p.R[i] = slerp(p.R[i], R, w)

    def target(self, p, s, key):
        """World grip, gear frame and pole of hand `key` ('w' or 'o')."""
        S = p.grot("chest")
        if s["lvl"] > 0:
            # hold the target in an upright frame that only travels with the chest
            S = slerp(S, np.eye(3), s["lvl"])
        c = self.m.at("chest")
        pos, Q, pole = p.where("chest") + S @ (s[key] - c), S @ s[key + "q"], S @ s[key + "p"]
        g = s[key + "g"]
        if g > 0:
            pos, Q = lerp(pos, s[key + "G"], g), slerp(Q, s[key + "Gq"], g)
            pole = lerp(pole, s.get(key + "Gp", pole), g)
        return pos, Q, pole

    def arm_to(self, p, side, cpos, cQ, cpole, free=0.0):
        """Grip of `side` at world pos with gear frame Q. free=1 lets the
        hand simply continue the forearm."""
        k = 1 if side == "R" else -1
        F, g = self.props[side]
        wr = self.wr * [k, 1, 1]
        off = g - wr
        M = cQ @ F.T
        sh = p.where(f"arm.{side}")
        A, Fo, Hd = f"arm.{side}", f"fore.{side}", f"hand.{side}"
        give = max(self.give[side], free)
        if give <= 0:
            p.reach(A, Fo, Hd, cpos - M @ off, cpole, M)
        else:
            tgt = cpos - M @ off
            if free > 0:
                ft = cpos - norm(cpos - sh) * self.handr
                for _ in range(2):
                    p.reach(A, Fo, Hd, ft, cpole)
                    ft = cpos - p.grot(Fo) @ off
                tgt = lerp(tgt, ft, free)
            p.reach(A, Fo, Hd, tgt, cpole)
            Gf = p.grot(Fo)
            # the hand keeps part of the gear's twist and follows the forearm
            nat = between(Gf @ off, M @ off) @ Gf
            Hm = slerp(M, nat, self.give[side])
            if free > 0:
                Hm = slerp(Hm, Gf, free)
            if free < 1:
                p.reach(A, Fo, Hd, lerp(cpos - Hm @ off, tgt, free), cpole)
            p.orient(Hd, Hm)
            if f"prop.{side}" in self.m.index:
                p.place(f"prop.{side}", p.where(Hd, g), M)
        self.reachlog.append((Hd, float(np.linalg.norm(p.where(Hd, g) - cpos))))
        return p.where(Hd, g), cQ

    def arms(self, p, s):
        pos, Q = self.arm_to(p, self.main, *self.target(p, s, "w"), s.get("wfree", 0.0))
        o, oq, op = self.target(p, s, "o")
        w2 = s["two"]
        if w2 > 0:
            tgt = pos + Q[:, 2] * s.get("grip2", self.two)
            sh = p.where(f"arm.{self.off}")
            Q2 = gear(Q[:, 2], tgt - sh + Q[:, 1] * 0.05)
            self.arm_to(p, self.off, lerp(o, tgt, w2), slerp(oq, Q2, w2), op, s["free"] * (1 - w2))
        else:
            self.arm_to(p, self.off, o, oq, op, s["free"])

    def apply(self, p, s, what="", t=0.0):
        self.reachlog = []
        self.body(p, s)
        for h in self.pre:
            h(p, s, what, t)
        if self.legs_on:
            self.feet(p, s)
            if s.get("fk", 0) > 0:
                self.loose_legs(p, s)
        self.arms(p, s)
        for h in self.mid:
            h(p, s, what, t)
        for h in self.hooks:
            h(p, s, what, t)
        return p

    def posed(self, s, what="idle", t=0.0):
        return self.apply(self.m.pose(), s, what, t)

    def clip(self, name, dur, fn, loop=False, post=None, **meta):
        """fn(t) -> state. post(p, s, t) may adjust the pose."""
        def run(p, t):
            s = fn(t)
            self.apply(p, s, name, t)
            if post:
                r = post(p, s, t)
                if r is not None:
                    return r
        self.m.clip(name, dur, run, loop, **meta)

    # ---- gait
    def step(self, u, stride, duty=0.6, lift=0.08, heel=-10, toe=20, kick=15, ease_f=None):
        """Offset and pitch of one foot at phase u (0 = touchdown)."""
        u = u % 1.0
        D = stride * duty
        if u < duty:
            s = u / duty
            return V(0, D * (0.5 - s), 0), keys(s, (0, heel), (0.18, 0), (0.72, 0), (1, toe))
        s = (u - duty) / (1 - duty)
        f = ease_f(s) if ease_f else ease(s)
        return V(0, D * (-0.5 + f), lift * math.sin(math.pi * s) ** 0.8), keys(s, (0, toe), (0.4, kick), (1, heel))

    # ---- measuring
    def measure(self):
        """Sample points of the geometry carried by each bone."""
        m = self.m
        pts = {b.name: [] for b in m.bones}
        for part in m.parts:
            v = part.mesh.v
            spec = part.W[0] if isinstance(part.W, tuple) else None
            if isinstance(spec, str):
                pts[spec].append(v[:: max(1, len(v) // 150)])
            else:
                W = m.weights(v, *part.W) if spec is not None else part.W
                j = W.argmax(1)
                for i in np.unique(j):
                    q = v[j == i]
                    pts[m.bones[i].name].append(q[:: max(1, len(q) // 80)])
        dirs = norm(np.array([(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y or z], float))
        for S in m.sculpts:
            for op, sh, bone, _, _ in S.items:
                if op != "add" or callable(bone):
                    continue
                c = (sh.lo + sh.hi) / 2; ext = np.linalg.norm(sh.hi - sh.lo) / 2
                ts = np.linspace(0, ext, 24)
                Q = c + dirs[:, None, :] * ts[None, :, None]
                d = sh(Q.reshape(-1, 3)).reshape(len(dirs), -1)
                idx = np.clip((d > 0).argmax(1), 0, 23)
                q = Q[np.arange(len(dirs)), idx]
                name = bone if isinstance(bone, str) else (max(bone, key=bone.get) if isinstance(bone, dict) else None)
                if name:
                    pts[name].append(q)
                else:
                    W = m.weights(q, bone)
                    for i in np.unique(W.argmax(1)):
                        pts[m.bones[i].name].append(q[W.argmax(1) == i])
        self.cloud = {k: np.vstack(v) for k, v in pts.items() if v}
        return self.cloud

    def low(self, p, bones=None, skip=()):
        """Lowest z of the posed geometry."""
        if self.cloud is None:
            self.measure()
        G, H = p.world()
        lo = 1e9
        for b, q in self.cloud.items():
            if (bones and b not in bones) or b in skip:
                continue
            i = self.m.index[b]
            z = (q - self.m.bones[i].head) @ G[i][2] + H[i][2]
            lo = min(lo, z.min())
        return lo

    def rest_on(self, b, M, xy, lift=0.0, centre=True):
        """World position for bone b's head so that, turned by M, its
        geometry rests on the ground centred over xy."""
        if self.cloud is None:
            self.measure()
        h = self.m.at(b)
        q = (self.cloud[b] - h) @ M.T
        c = (q.min(0) + q.max(0)) / 2 if centre else np.zeros(3)
        return V(xy[0] - c[0], xy[1] - c[1], -q[:, 2].min() + lift)


def setworld(p, G, H, S=None):
    """Write world transforms (rotation*scale G, heads H) into a pose."""
    B = p.m.bones
    for i, b in enumerate(B):
        sc = np.linalg.norm(G[i][:, 0]) if S is None else S[i]
        R = G[i] / max(np.linalg.norm(G[i][:, 0]), 1e-9)
        if b.parent < 0:
            p.R[i] = R; p.T[i] = H[i] - b.head; p.S[i] = sc
        else:
            j = b.parent
            ps = np.linalg.norm(G[j][:, 0])
            Pr = G[j] / ps
            p.R[i] = Pr.T @ R
            p.S[i] = sc / ps
            p.T[i] = (Pr.T @ (H[i] - H[j])) / ps - (b.head - B[j].head)
    return p


def ground(rig, p, w=1.0, floor=0.0, skip=(), bones=None, only_up=False):
    """Shift the hips so the lowest geometry touches the floor."""
    d = floor - rig.low(p, bones, skip)
    if only_up and d < 0:
        return 0.0
    p.move("hips", 0, 0, d * w)
    return d * w


# ================================================================ hands
# Built in a gear frame: the haft runs along z through the origin, the
# forearm arrives from -y, and k*x is the back of the hand.

def fistmesh(r, k=1, haft=0.02, n=8, sq=2.6, sharp=None, thumb=True):
    """A chunky closed fist around a haft. r is about half its height along
    the haft. uv: u around the haft (0 at the back of the hand), v along it."""
    # outline in (x, y): back of hand at +x, knuckles at +y, fingers at -x
    o = haft
    out = [(o + r * 0.55, -r * 0.2), (o + r * 0.62, r * 0.45), (o * 0.6 + r * 0.25, o + r * 0.62), (-o * 0.5 - r * 0.3, o + r * 0.58),
           (-o - r * 0.52, o * 0.5 + r * 0.2), (-o - r * 0.5, -r * 0.35), (-r * 0.35, -r * 0.95), (r * 0.35, -r * 1.05)]
    out = np.array(out)
    ctr = out.mean(0)
    rows = []
    for z, s in ((-0.82, 0.72), (-0.55, 1.0), (0.5, 1.02), (0.8, 0.75)):
        q = ctr + (out - ctr) * s
        rows.append(np.column_stack([q, np.full(len(q), z * r)]))
    parts = [surf(rows, True, True, True, sharp=sharp)]
    if thumb:
        parts.append(sweep([(r * 0.1, -r * 0.8, r * 0.45), (-o - r * 0.3, -r * 0.55, r * 0.72), (-o - r * 0.5, -r * 0.05, r * 0.78), (-o - r * 0.3, r * 0.35, r * 0.66)],
                           [r * 0.32, r * 0.3, r * 0.27, r * 0.15], 5, rows=0, cap1=True))
    m = join(parts)
    return m if k > 0 else m.mirrored()


def fistpaint(loc, r, k=1, n=3, dark=0.45, haft=0.02):
    """over() painting finger grooves on a fistmesh."""
    def ov(t, c):
        q = loc(t) / r
        x, y, z = q[:, 0] * k, q[:, 1], q[:, 2]
        f = ((z + 0.8) / 1.6 * n) % 1.0
        g = 1 - sstep(0.04, 0.16, np.minimum(f, 1 - f))
        where = sstep(-0.55, -0.3, y) * (np.abs(z) < 0.75) * (1 - sstep(0.75, 0.95, x - haft / r) * (y < 0.2))
        where = where * (1 - sstep(0.55, 0.7, z) * (x < 0))
        c = c * (1 - dark * g * where)[:, None]
        return c * (1 + 0.12 * np.sin(f * np.pi) * where)[:, None]
    return ov


def openhand(r, k=1, fingers=4, curl=0.5, spread=1.0, length=1.0, thick=1.0, n=4, claws=False):
    """An open or half-curled hand. Fingers run toward +y, the palm faces -k*x."""
    parts = [sweep([(0, -r * 1.1, 0), (0, -r * 0.6, 0), (r * 0.03, 0, 0), (0, r * 0.35, 0)],
                   [(r * 0.42, r * 0.36), (r * 0.62, r * 0.36 * thick), (r * 0.72, r * 0.32 * thick), (r * 0.62, r * 0.24 * thick)], 6, rows=0, side=(0, 0, 1), cap0=True, cap1=True)]
    tips = []
    w = r * 1.25 / fingers
    for i in range(fingers):
        u = (i / (fingers - 1)) * 2 - 1 if fingers > 1 else 0
        z = -u * r * 0.5
        L = r * 1.25 * length * (1 - 0.18 * abs(u + 0.2))
        a = V(0, r * 0.25, z)
        d = norm(V(0, 1, -u * 0.35 * spread))
        pts = [a]
        ang = 0.0
        for j in range(3):
            ang += curl * (0.5 + 0.25 * j) * (1 + 0.15 * u)
            dd = norm(d * math.cos(ang) + V(-1, 0, 0) * math.sin(ang))
            pts.append(pts[-1] + dd * L / 3)
        fr = w * 0.55 * thick
        if claws:
            parts.append(horn(pts, fr, n, 3, taper=0.6))
        else:
            parts.append(sweep(pts, [fr, fr * 0.95, fr * 0.85, fr * 0.6], n, rows=0, cap1=True, phase=45))
        tips.append(pts[-1])
    a = V(-r * 0.1, -r * 0.45, r * 0.5)
    pts = [a, a + V(-r * 0.25, r * 0.35, r * 0.45), a + V(-r * (0.35 + 0.3 * curl), r * 0.85, r * 0.55)]
    fr = r * 0.24 * thick
    parts.append(horn(pts, fr, n, 3, taper=0.6) if claws else sweep(pts, [fr * 1.2, fr, fr * 0.65], n, rows=0, cap1=True, phase=45))
    m = join(parts)
    return m if k > 0 else m.mirrored()


# ================================================================ secondary motion
def hang(p, names, d=(0, 0, -1), w=0.5, floor=None, spread=None):
    """Let a chain droop toward world direction d, keeping it above floor."""
    for j, b in enumerate(names):
        i = p.i(b)
        bb = p.m.bones[i]
        G, H = p.world(i)
        rest = bb.tail - bb.head
        L = np.linalg.norm(rest)
        cur = norm(G[i] @ rest)
        dd = norm(lerp(cur, norm(d), w))
        if floor is not None and H[i][2] + dd[2] * L < floor:
            dz = np.clip((floor - H[i][2]) / L, -1, 1)
            hz = V(dd[0], dd[1], 0)
            if np.linalg.norm(hz) < 0.2:
                hz = V(spread if spread is not None else (cur[0], cur[1], 0)) * [1, 1, 0]
                if np.linalg.norm(hz) < 1e-3:
                    hz = V(0, -1, 0)
            dd = norm(hz) * math.sqrt(max(0, 1 - dz * dz)) + V(0, 0, dz)
        p.orient(b, between(cur, dd) @ G[i])


def jolt(t, a, dur=0.3, n=2.0):
    """Decaying shake starting at a."""
    return bounce(t, a, a + dur, n)


def rattle(t, f=9, seed=0.0):
    """Irregular but repeatable jitter in -1..1; loops over t in 0..1."""
    return 0.6 * math.sin(TAU * (f * t + seed)) + 0.4 * math.sin(TAU * ((f * 2 + 1) * t + seed * 1.7))


def legswing(p, sd):
    """Forward swing (degrees, + forward) and outward swing of a thigh
    relative to the hips."""
    k = 1 if sd == "R" else -1
    b = p.m.bones[p.i(f"thigh.{sd}")]
    R = p.R[p.i(f"thigh.{sd}")]
    d0 = norm(b.tail - b.head); d = R @ d0
    fw = math.degrees(math.atan2(d[1], -d[2]) - math.atan2(d0[1], -d0[2]))
    out = math.degrees(math.atan2(d[0] * k, -d[2]) - math.atan2(d0[0] * k, -d0[2]))
    return fw, out


def flare(p, b, ac, deg, twist=0.0):
    """Swing a skirt bone hanging at angle ac (0 front, 90 = +x) outward."""
    a = math.radians(ac)
    o = V(math.sin(a), math.cos(a), 0)
    p.turn(b, np.cross(V(0, 0, -1), o), deg)
    if twist:
        p.turn(b, o, twist)


def follow(p, b, src, w, twist=0.0):
    """Let bone b (a sibling of src) take part of src's swing."""
    i = p.i(src)
    bb = p.m.bones[i]
    d = norm(bb.tail - bb.head)
    R = p.R[i]
    sw = between(d, R @ d)
    if twist:
        sw = slerp(sw, R, twist)
    j = p.i(b)
    p.R[j] = slerp(np.eye(3), sw, w) @ p.R[j]


def lay_arm(rig, p, side, pos, pole=(0, 0, 1), w=1.0):
    """Blend an arm toward a world-space grip target, hand trailing."""
    if w <= 0:
        return
    ids = [p.i(f"{b}.{side}") for b in ("arm", "fore", "hand")]
    old = [p.R[i].copy() for i in ids]
    for i in ids:
        p.R[i] = np.eye(3)
    rig.arm_to(p, side, V(pos), np.eye(3), V(pole), 1.0)
    for i, o in zip(ids, old):
        p.R[i] = slerp(o, p.R[i], w)


def lay_leg(rig, p, side, pos, pole, R, w=1.0):
    """Blend a leg toward a world-space ankle target."""
    if w <= 0:
        return
    ids = [p.i(f"{b}.{side}") for b in ("thigh", "shin", "foot")]
    old = [p.R[i].copy() for i in ids]
    p.reach(f"thigh.{side}", f"shin.{side}", f"foot.{side}", V(pos), pole, R)
    for i, o in zip(ids, old):
        p.R[i] = slerp(o, p.R[i], w)


class Toss:
    """A prop let go at time t0 that tumbles to rest at (pos, Q) by t1."""

    def __init__(self, rig, side, start, t0, t1, pos, Q, arc=0.1, hops=((0.1, 0.04), (0.07, 0.012))):
        self.rig, self.side, self.t0, self.t1 = rig, side, t0, t1
        self.b = f"prop.{side}"
        self.p0, self.M0 = start.where(self.b), start.grot(self.b)
        self.p1, self.M1 = V(pos), Q @ rig.props[side][0].T
        self.arc, self.hops = arc, hops

    def __call__(self, p, t):
        if t <= self.t0:
            return
        u = lin(t, self.t0, self.t1)
        pos = lerp(self.p0, self.p1, u)
        pos[2] = lerp(self.p0[2], self.p1[2], u * u) + self.arc * 4 * u * (1 - u)
        M = slerp(self.M0, self.M1, ease(u) * 0.5 + u * 0.5)
        a = self.t1
        for d, h in self.hops:
            if a < t < a + d:
                k = math.sin(math.pi * (t - a) / d)
                pos = pos + V(0, 0, h * k)
                M = rotm(0, h * 250 * k, 0) @ M
            a += d
        p.place(self.b, pos, M)


# ================================================================ skulls
def skullhead(m, c, r, bone="head", jaw=None, base="#dccaa6", dark="#8a6e4c", light="#f6ecd4", hole="#1a100c",
              glow="#7010e0", core="#d8a0ff", tris=420, angry=0.5, R=None, teeth=5, eyebone=None, socket=None, grin=0.0, cracks=0.5,
              long=1.0, eyes=1.0, fangs=False):
    """A sculpted skull centred on c with cranium radius r, facing +y (or
    along frame R). With `jaw` the mandible goes on that bone. `long`
    stretches the face downward. Returns anchor points in model space."""
    R = np.eye(3) if R is None else np.asarray(R, float)
    c = V(c)
    sc = V(1, 1, 1)

    def zz(z):
        return z * long if z < 0 else z
    P = lambda x, y, z: c + R @ (V(x, y, zz(z)) * r)

    def L(t):
        q = ((t.p - c) @ R) / r
        q[:, 2] = np.where(q[:, 2] < 0, q[:, 2] / long, q[:, 2])
        return q

    def B_(x, y, z, rad, rot=None):
        M = R if rot is None else R @ rotm(*rot)
        rad = V(rad, rad, rad) if np.ndim(rad) == 0 else V(rad)
        if z < 0:
            rad = rad * [1, 1, long]
        return ball(P(x, y, z), rad * r, M)

    def Lb(a, b, ra, rb=None):
        return limb(P(*a), P(*b), ra * r, (rb if rb is not None else ra) * r)

    def Bx(x, y, z, h, rr, rot=None):
        M = R if rot is None else R @ rotm(*rot)
        h = V(h) * ([1, 1, long] if z < 0 else sc)
        return box(P(x, y, z), h * r, rr * r, M)

    def pair(f):
        return union([f(1), f(-1)])

    ex, ey, ez = 0.37, 0.84, -0.02
    sock_c = socket or hole

    def paint(t, col):
        q = L(t); x, y, z = np.abs(q[:, 0]), q[:, 1], q[:, 2]
        col = mix(col, dark, sstep(-0.15, -0.7, z) * 0.35)
        # shadow in the temples and under the cheekbones
        col = mix(col, dark, np.exp(-(((x - 0.85) / 0.2) ** 2 + ((y - 0.25) / 0.3) ** 2 + ((z - 0.05) / 0.3) ** 2)) * 0.6)
        col = mix(col, dark, np.exp(-(((x - 0.5) / 0.2) ** 2 + ((y - 0.6) / 0.3) ** 2 + ((z + 0.5) / 0.15) ** 2)) * 0.7)
        # grime round the sockets
        e = np.hypot(x - ex, z - ez)
        col = mix(col, dark, (1 - sstep(0.25, 0.42, e)) * sstep(0.3, 0.6, y) * 0.6)
        col = mix(col, light, np.exp(-(((x - 0.5) / 0.2) ** 2 + ((z + 0.27) / 0.07) ** 2)) * sstep(0.4, 0.7, y) * 0.6)
        return col
    bm = bonemat(base, dark, light, extra=paint, cracks=cracks)
    S = m.sculpt(k=0.10 * r, tris=tris, texel=1.8, name=bone + "_skull", res=r / 30, soft=r * 0.025)
    S.add(B_(0, -0.12, 0.2, (0.86, 0.98, 0.82)), bone, bm)
    S.add(B_(0, 0.34, 0.04, (0.72, 0.58, 0.56)), bone, bm)
    S.add(Bx(0, 0.50, -0.02, (0.56, 0.34, 0.30), 0.24), bone, bm)
    # cheekbones
    S.add(pair(lambda k: Lb((0.50 * k, 0.72, -0.28), (0.74 * k, 0.10, -0.22), 0.13, 0.09)), bone, bm, k=0.06 * r)
    S.add(pair(lambda k: Bx(0.50 * k, 0.70, -0.27, (0.2, 0.14, 0.09), 0.07, (0, 10 * k, -20 * k))), bone, bm, k=0.06 * r)
    # maxilla
    S.add(Bx(0, 0.62, -0.42, (0.33, 0.30, 0.17), 0.12), bone, bm, k=0.1 * r)
    S.add(B_(0, 0.60, -0.56, (0.38, 0.34, 0.12)), bone, bm, k=0.05 * r)
    S.sub(Bx(0, 0.5, -1.12, (1.5, 1.5, 0.5), 0.0), k=0.02 * r)
    # brow
    tilt = 0.12 * angry
    S.add(pair(lambda k: Lb((0.08 * k, 0.88, 0.22 - tilt), (0.60 * k, 0.68, 0.30 + tilt * 0.5), 0.12, 0.10)), bone, bm, k=0.07 * r)
    S.add(Lb((0, 0.88, 0.2), (0, 0.97, -0.14), 0.08, 0.07), bone, bm, k=0.06 * r)
    S.sub(pair(lambda k: B_(1.0 * k, 0.28, 0.10, (0.2, 0.32, 0.28))), k=0.1 * r)
    S.sub(pair(lambda k: B_(0.66 * k, 0.62, -0.56, (0.24, 0.32, 0.17))), k=0.06 * r)
    # sockets
    er = V(0.27, 0.34, 0.25 - 0.05 * angry)
    sockm = Mat(lambda t: mix(sock_c, hole, sstep(0.1, 0.3, np.hypot(np.abs(L(t)[:, 0]) - ex, L(t)[:, 2] - ez))), "matte")
    for k in (1, -1):
        S.sub(B_(ex * k, ey, ez, er, (0, -20 * angry * k, -12 * k)), sockm, k=0.04 * r)
    nose = union([Lb((0, 1.02, -0.17), (0.065 * k, 1.0, -0.37), 0.035, 0.075) for k in (1, -1)])
    S.sub(nose, Mat(hole), k=0.03 * r)

    if glow:
        gm = Mat(lambda t: mix(core, glow, sstep(0.02, 0.12 * eyes, np.hypot(np.abs(L(t)[:, 0]) - ex, L(t)[:, 2] - ez))), "glow")
        for k in (1, -1):
            m.add(blob(r=1, n=7, rows=3).xf(R @ rotm(90, 0, -10 * k), P(ex * k, ey - 0.2, ez), V(0.17, 0.16, 0.10) * r * eyes), eyebone or bone, gm, ao=0, texel=1.5)

    def trow(z0, z1, rad=0.35, dz=0.0):
        n = 6
        rows_ = [[P(math.sin(a) * rad * s, 0.58 + math.cos(a) * rad * s, z - dz) for a in np.linspace(-1.3, 1.3, n + 1)] for z, s in ((z0, 1.0), (z1, 0.96))]
        return surf(rows_, False, flip=z1 > z0)

    def tcol(t):
        g = np.abs(((t.u * (teeth + 2)) % 1.0) - 0.5)
        col = mix(mix(base, light, 0.6), dark, sstep(0.5, 0.0, t.v) * 0.5)
        return mix(col, hole, np.maximum(sstep(0.33, 0.43, g), sstep(0.75, 1.0, t.v) * sstep(0.15, 0.4, g)) * 0.9)
    tm = Mat(tcol, "bone")
    if fangs:
        # worn as a headdress: no mandible, a row of fangs instead
        for i in range(teeth + 1):
            a = lerp(-1.6, 1.6, i / teeth)
            L_ = 0.5 if i in (1, teeth - 1) else 0.3 + 0.08 * (i % 2)
            b0 = P(math.sin(a) * 0.55, 0.62 + math.cos(a) * 0.42, -0.48)
            m.add(thorn(b0, b0 + R @ V(math.sin(a) * 0.08, 0.12, -L_) * r, 0.1 * r, 4, rows=2 if L_ > 0.4 else 1, bend=R @ V(0, 0.04, 0) * r), bone, tm.but(color=base, over=None))
        return dict(P=P, eye=P(ex, ey - 0.2, ez), top=P(0, -0.1, 1.0), sculpt=S, mat=bm, L=L)
    m.add(trow(-0.58, -0.76), bone, tm, texel=2)

    jb = jaw or bone
    jm = bonemat(base, dark, light, extra=lambda t, c: mix(c, dark, sstep(-0.85, -1.1, L(t)[:, 2]) * 0.5))
    drop = 0.0 if jaw else grin
    half = [(0.56, 0.14, -0.36), (0.52, 0.26, -0.80), (0.38, 0.60, -0.93), (0.15, 0.86, -0.97)]
    path = [(-x, y, z) for x, y, z in half] + half[::-1]
    path = [P(x, y, z - drop * max(0, y)) for x, y, z in path]
    rad = [(0.12, 0.08), (0.19, 0.10), (0.15, 0.11), (0.17, 0.13)]
    rad = [(a * r, b * r) for a, b in rad + rad[::-1]]
    m.add(sweep(path, rad, 4, rows=10, side=R @ V(0, 0, 1), phase=45, sq=3), jb, jm, texel=1.3)
    m.add(trow(-0.92, -0.77, 0.33, drop * 0.8), jb, tm, texel=2)
    m.add(blob(r=1, n=6, rows=3).xf(R, P(0, 0.50, -0.74), V(0.32, 0.32, 0.17 * long) * r), bone, Mat(hole), ao=0)
    return dict(P=P, eye=P(ex, ey - 0.2, ez), hinge=P(0, 0.14, -0.36), chin=P(0, 0.86, -0.96), top=P(0, -0.1, 1.0), sculpt=S, mat=bm, L=L)


# ================================================================ loose pieces
class Heap:
    """Breaks a rig into rigid pieces that fall into a pile.

    Each piece is a lead bone plus the descendants that stay attached to it.
    Placements are given as a world rotation and the (x, y) the piece's
    geometry should centre on; z comes from resting it on the ground."""

    def __init__(self, rig, start):
        self.rig, self.m = rig, rig.m
        if rig.cloud is None:
            rig.measure()
        self.G0, self.H0 = start.world()
        self.start = start
        self.pieces = []
        self.owner = {}

    def piece(self, lead, xy, M, lift=0.0, t0=0.3, t1=0.6, arc=0.05, hop=0.03, keep=(), order=0.0, local_=None):
        """M: world rotation of the lead bone. keep: descendants riding along."""
        i = self.m.index[lead]
        mem = [i] + [self.m.index[k] for k in keep]
        # geometry of the group in the lead's rest frame, as posed at the start
        h = self.m.bones[i].head
        Gi, Hi = self.G0[i], self.H0[i]
        rel = {j: (Gi.T @ self.G0[j], Gi.T @ (self.H0[j] - Hi)) for j in mem}
        if local_:
            for k, (Rk, off) in local_.items():
                rel[self.m.index[k]] = (Rk, V(off))
        pts = []
        for j in mem:
            b = self.m.bones[j]
            if b.name in self.rig.cloud:
                Rk, off = rel[j]
                pts.append((self.rig.cloud[b.name] - b.head) @ Rk.T + off)
        pts = np.vstack(pts) if pts else np.zeros((1, 3))
        q = pts @ M.T
        c = (q.min(0) + q.max(0)) / 2
        pos = V(xy[0] - c[0], xy[1] - c[1], -q[:, 2].min() + lift)
        c0 = (pts.min(0) + pts.max(0)) / 2
        pc = dict(i=i, mem=mem, rel=rel, M=M, pos=pos, c=c0, t0=t0, t1=t1, arc=arc, hop=hop, order=order, pts=pts[:: max(1, len(pts) // 60)])
        self.pieces.append(pc)
        for j in mem:
            self.owner[j] = pc
        return pc

    def _put(self, G, H, pc, M, centre, rel=None):
        rel = rel or pc["rel"]
        head = centre - M @ pc["c"]
        for j in pc["mem"]:
            Rk, off = rel[j]
            G[j] = M @ Rk; H[j] = head + M @ off

    def _floor(self, pc, M, centre):
        lo = ((pc["pts"] - pc["c"]) @ M[2]).min() + centre[2]
        if lo < 0:
            centre = centre + V(0, 0, -lo)
        return centre

    def ends(self, pc, G, H):
        i = pc["i"]
        return G[i], H[i] + G[i] @ pc["c"]

    def rest(self, pc):
        return pc["M"], pc["pos"] + pc["M"] @ pc["c"]

    def launch(self, fn):
        """Each piece leaves from the intact pose fn(t0)."""
        for pc in self.pieces:
            pc["from"] = self.ends(pc, *fn(pc["t0"]).world())
        return self

    def fall(self, t, live=None):
        """Pose at time t of the collapse. `live` is the intact pose that
        pieces follow until their t0."""
        G, H = (live.world() if live is not None else (self.G0.copy(), self.H0.copy()))
        Gl, Hl = G.copy(), H.copy()
        for n, pc in enumerate(self.pieces):
            if t <= pc["t0"]:
                continue
            M0, c0 = pc["from"] if "from" in pc else self.ends(pc, self.G0, self.H0)
            M1, c1 = self.rest(pc)
            u = lin(t, pc["t0"], pc["t1"])
            c = lerp(c0, c1, 1 - (1 - u) ** 1.5)
            c[2] = lerp(c0[2], c1[2], u * u) + pc["arc"] * 4 * u * (1 - u)
            M = slerp(M0, M1, u)
            if u >= 1:
                d = 0.14
                v = lin(t, pc["t1"], pc["t1"] + d)
                k = math.sin(math.pi * v) if v < 1 else 0.0
                v2 = lin(t, pc["t1"] + d, pc["t1"] + d * 1.6)
                k2 = math.sin(math.pi * v2) if 0 < v2 < 1 else 0.0
                c = c1 + V(0, 0, pc["hop"] * (k + 0.3 * k2))
                M = axis_angle((math.cos(n * 2.4), math.sin(n * 2.4), 0), 300 * pc["hop"] * (k - 0.3 * k2)) @ M1
            else:
                c = self._floor(pc, M, c)
            self._put(G, H, pc, M, c)
        return self._finish(G, H, Gl, Hl)

    def gather(self, t, target, span=0.45, arc=0.12, shake=0.0, swirl=0.0):
        """Pose at time t of reassembly into `target`; pieces leave the pile
        at order*(1-span) and arrive `span` later."""
        Gt, Ht = target.world()
        G, H = Gt.copy(), Ht.copy()
        for n, pc in enumerate(self.pieces):
            M0, c0 = self.rest(pc)
            M1, c1 = self.ends(pc, Gt, Ht)
            a = pc["order"] * (1 - span)
            u = lin(t, a, a + span)
            if u >= 1:
                continue
            i = pc["i"]
            rel1 = {j: (Gt[i].T @ Gt[j], Gt[i].T @ (Ht[j] - Ht[i])) for j in pc["mem"]}
            e = ease(u)
            e2 = EASE["b"](u) if u > 0 else 0.0
            c = lerp(c0, c1, e)
            c[2] = lerp(c0[2], c1[2], e2) + arc * math.sin(math.pi * u)
            if swirl:
                ang = swirl * math.sin(math.pi * u)
                c = c + V(math.cos(n * 2.4 + u * 5), math.sin(n * 2.4 + u * 5), 0) * ang
            M = slerp(M0, M1, e)
            if shake and u <= 0:
                c = c + V(0, 0, abs(rattle(t, 7, n * 0.37)) * 0.02 * shake)
                M = axis_angle((math.cos(n), math.sin(n), 0), 8 * shake * rattle(t, 6, n * 0.61)) @ M
            rel = {j: (slerp(pc["rel"][j][0], rel1[j][0], e), lerp(pc["rel"][j][1], rel1[j][1], e)) for j in pc["mem"]}
            self._put(G, H, pc, M, c, rel)
        return self._finish(G, H, Gt, Ht)

    def _finish(self, G, H, Gl, Hl):
        # bones outside every piece keep their live relation to the parent
        B = self.m.bones
        for j, b in enumerate(B):
            if j not in self.owner and b.parent >= 0:
                i = b.parent
                Rk = Gl[i].T @ Gl[j]; off = Gl[i].T @ (Hl[j] - Hl[i])
                G[j] = G[i] @ Rk; H[j] = H[i] + G[i] @ off
        return setworld(self.m.pose(), G, H)


def jerk(t, n=4, hold=0.5):
    """Phase that advances in n sudden steps per cycle, holding between."""
    x = (t % 1.0) * n
    i = math.floor(x)
    return (i + ease((x - i - hold) / (1 - hold))) / n


def lie_along(rig, b, d, roll=0.0):
    """World rotation laying bone b's axis along direction d."""
    bb = rig.m.bones[rig.m.index[b]]
    a = norm(bb.tail - bb.head)
    return between(a, d) @ axis_angle(a, roll)


def swordblade(z0, L, prof, th, n=None):
    """A blade along +z with edges toward +-y. prof: [(t, w_front, w_back)].
    Diamond section, flat shaded; uv.x is 0 on the centre line, 1 on edges."""
    rows, uvs = [], []
    for t, a, b in prof:
        z = z0 + L * t
        k = th * min(1, 0.4 + (a + b) / (2 * max(q[1] for q in prof)))
        rows.append([(0, a, z), (-k, 0, z), (0, -b, z), (k, 0, z)])
        uvs.append([(1, t), (0, t), (1, t), (0, t)])
    m = surf(rows, True, False, (0, 0, L * (1 - prof[-1][0]) + 1e-6), uv=np.array(uvs, float))
    m.uv[-1] = (0.5, 1)
    return m.flat()


# ================================================================ robes
def hood(c, r, n=12, rows=5, open_=55, peak=(0, -0.5, 0.4), drop=1.0, brow=0.3, span=2.6, point=0.3):
    """A cowl around centre c, open toward +y. Rings run from the face
    opening back over the crown. uv: u around the opening (0.5 at the top),
    v from the rim (0) to the back (1). Returns (outer, lining)."""
    c = V(c); r = V(r) if np.ndim(r) else V(r, r, r)

    def grid_(n, rows, k):
        P = []
        for i in range(rows + 1):
            v = i / rows
            row = []
            for j in range(n + 1):
                u = j / n
                sp_ = lerp(span, math.pi, min(1.0, v * 2.5))
                a = lerp(-sp_, sp_, u)
                th0 = math.radians(open_) * (1 - 0.25 * point * max(0, math.cos(a)) ** 4)
                th_ = lerp(th0, math.pi * 0.995, v ** 0.85)
                d = V(math.sin(th_) * math.sin(a), math.cos(th_), math.sin(th_) * math.cos(a))
                q = d * r
                topness = max(0.0, math.cos(a)) ** 6
                q[2] += point * r[2] * 0.5 * topness * (1 - 0.5 * v)
                q[0] *= 1 - 0.25 * point * topness
                low = max(0.0, -d[2])
                q[2] -= low * r[2] * 0.9 * drop
                q[0] *= 1 + 0.55 * low * drop
                q[1] += brow * r[1] * max(0, math.cos(a)) ** 2 * (1 - v) ** 2
                kk = max(0.0, 1 - abs(a) / 1.8) ** 1.5 * math.sin(min(1.0, v) * math.pi * 0.62)
                # gather every column onto one point at the back
                kk = lerp(kk, 0.6 * math.sin(math.pi * 0.62), float(sstep(0.6, 1.0, v)))
                q = q + V(peak) * r * kk
                row.append(c + q * k)
            P.append(row)
        return np.array(P)
    P = grid_(n, rows, 1.0)
    m = surf(P, False)
    tri = m.v[m.f]
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    fl = (fn * (tri.mean(1) - c)).sum() < 0
    outer = surf(P, False, flip=fl)
    # lining: the front part of the same surface, drawn inward
    N = surf(P, False, flip=fl).normals().reshape(P.shape)
    if fl:
        N = N[:, ::-1]
    k = max(2, rows - 2)
    Q = P[:k] - N[:k] * (r.mean() * 0.07)
    Q[0] = P[0] - N[0] * (r.mean() * 0.01)
    lining = surf(Q, False, flip=not fl)
    return outer, lining


def sleeve(a, b, r0, r1, n=8, rows=3, t0=0.0, t1=1.0, sag=0.0, jag=0.0, seed=0, down=(0, 0, -1)):
    """A flared, ragged sleeve from a to b. v runs to the cuff."""
    a, b = V(a), V(b)
    d = norm(b - a); L = np.linalg.norm(b - a)
    dn = V(down) - d * np.dot(down, d)
    dn = norm(dn) if np.linalg.norm(dn) > 1e-3 else frame(d)[:, 1]
    X = norm(np.cross(dn, d))
    hem = ragged(n, jag, seed, wrap=True) if jag else np.ones(n)
    P = []
    for i in range(rows + 1):
        v = i / rows
        row = []
        for j in range(n):
            ang = TAU * j / n
            o = dn * math.cos(ang) + X * math.sin(ang)
            w = v * (1 - (1 - hem[j]) * v * v)
            r = lerp(r0, r1, w ** 1.3)
            s = max(0.0, math.cos(ang))
            row.append(a + d * L * lerp(t0, t1, w) + o * r * (1 + 0.5 * sag * s * w) + V(down) * sag * r1 * s * w * w)
        P.append(row)
    P = np.array(P)
    m = surf(P, True, vs=np.linspace(0, 1, rows + 1))
    tri = m.v[m.f]
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    mid = tri.mean(1) - a
    o = mid - (mid @ d)[:, None] * d
    return surf(P, True, vs=np.linspace(0, 1, rows + 1), flip=(fn * o).sum() < 0)


class Robe:
    """A long skirt on a ring of bone chains. Angles: 0 front, 90 = +x."""

    def __init__(self, m, parent, top, rx, ry, length, flare=1.6, n=6, bones=3, cy=0.0, trail=0.0, phase=0.0, name="robe", lens=None):
        self.m, self.parent, self.top, self.rx, self.ry, self.L = m, parent, top, rx, ry, length
        self.flare, self.n, self.nb, self.cy, self.trail, self.phase = flare, n, bones, cy, trail, phase
        self.ang = [phase + 360 * i / n for i in range(n)]
        self.lens = lens or [1.0] * n
        self.chains = []
        for i, a in enumerate(self.ang):
            pts = [self.at(a, k / bones * self.lens[i]) for k in range(bones + 1)]
            self.chains.append(m.chain(f"{name}{chr(97 + i)}", parent, pts))

    def at(self, a, v, grow=1.0):
        t = math.radians(a)
        f = (1 + (self.flare - 1) * (1 - (1 - min(v, 1.2) * 0.8) ** 2) / 0.96) * grow
        back = self.trail * v * v
        return V(math.sin(t) * self.rx * f, self.cy + math.cos(t) * self.ry * f - back, self.top - self.L * v)

    def weights(self, A, Vv, root=0.5):
        """Weights for points at angles A and depths Vv (0..1 of length)."""
        x = ((np.asarray(A) - self.phase) / 360 * self.n) % self.n
        i0 = np.floor(x).astype(int) % self.n
        fr = x - np.floor(x)
        fr = fr * fr * (3 - 2 * fr)
        W = {}
        for i in range(self.n):
            wi = np.where(i0 == i, 1 - fr, 0) + np.where((i0 + 1) % self.n == i, fr, 0)
            if not wi.any():
                continue
            for k, w in along_w(np.asarray(Vv) / self.lens[i] * self.nb, self.chains[i], self.parent, root, 0.9).items():
                W[k] = W.get(k, 0) + w * wi
        return W

    def layer(self, material, depth=1.0, grow=1.0, cols=24, rows=5, jag=0.3, seed=0, fold=0.012, folds=None, arc=None, start=0.0, lens=True, every=2, **kw):
        """A continuous skirt over the chains."""
        wrap = arc is None
        a0, a1 = (0, 360) if wrap else arc
        C = cols if wrap else cols + 1
        hem = ragged(cols, jag, seed, wrap, every)
        P = np.zeros((rows + 1, C, 3)); UV = np.zeros((rows + 1, C, 2)); A = np.zeros(C); D = np.zeros((rows + 1, C))
        folds = folds or cols / 4
        for j in range(C):
            u = j / cols
            a = lerp(a0, a1, u); A[j] = a
            ln = depth
            if lens:
                x = ((a - self.phase) / 360 * self.n) % self.n
                i = int(x) % self.n
                ln *= lerp(self.lens[i], self.lens[(i + 1) % self.n], x - int(x))
            o = V(math.sin(math.radians(a)), math.cos(math.radians(a)), 0)
            for i in range(rows + 1):
                v = i / rows
                w = v * (1 - (1 - hem[j]) * v ** 1.5)
                d = lerp(start, ln, w); D[i, j] = d
                P[i, j] = self.at(a, d, grow) + o * fold * math.sin(u * folds * TAU + seed) * (0.2 + 0.8 * v)
                UV[i, j] = (u, v)
        mesh = cloth(P, UV, wrap, centre=(0, self.cy, 0))
        # recover angle and depth from position
        AA = np.tile(A, rows + 1).reshape(rows + 1, C)
        order = self._order(mesh, P, wrap)
        Af, Df = order(AA), order(D)
        self.m.add(mesh, lambda Q: self.weights(Af, Df), material, **kw)
        return mesh

    @staticmethod
    def _order(mesh, P, wrap):
        fl = np.linalg.norm(mesh.v[0] - P[0, 0]) > 1e-9

        def f(G):
            G = G[:, ::-1] if fl else G
            if wrap:
                G = np.concatenate([G, G[:, :1]], 1)
            return G.reshape(-1)
        return f

    def strip(self, i, material, width=1.0, start=0.3, end=1.0, grow=1.04, cols=3, rows=4, tip=0.5, off=0.0, skew=0.0, jag=0.25, seed=0, bulge=0.03, **kw):
        """One tatter with a torn end, riding chain i."""
        a = self.ang[i] + off
        half = 180 / self.n * width
        ln = self.lens[i] * end
        hem = ragged(cols, jag, seed + i * 7)
        hem[int(np.argmax(hem))] = 1.0
        P = np.zeros((rows + 1, cols + 1, 3)); UV = np.zeros((rows + 1, cols + 1, 2)); D = np.zeros((rows + 1, cols + 1))
        for r in range(rows + 1):
            v = r / rows
            wdt = half * lerp(1.0, tip, v ** 1.5)
            for c in range(cols + 1):
                u = c / cols
                s = u * 2 - 1
                w = v * (1 - (1 - hem[c]) * v ** 1.5)
                d = lerp(start, ln, w)
                P[r, c] = self.at(a + s * wdt + skew * v, d, grow + bulge * (1 - s * s) * min(1, v * 3))
                UV[r, c] = (u, v); D[r, c] = d
        mesh = cloth(P, UV, centre=(0, self.cy - self.trail * 0.5, 0))
        Df = self._order(mesh, P, False)(D)
        names = self.chains[i]
        self.m.add(mesh, lambda Q: along_w(Df / self.lens[i] * self.nb, names, self.parent, 0.5, 0.9), material, **kw)
        return mesh

    def pose(self, p, t, trail=0.0, amp=6.0, n=1, lag=0.2, spread=0.0, side=0.0, ph=0.12, sway=0.5):
        """trail: degrees each bone streams backward; spread: outward."""
        for i, ch in enumerate(self.chains):
            for j, b in enumerate(ch):
                g = 0.6 + 0.4 * j
                q = i * ph - lag * j
                if spread:
                    flare(p, b, self.ang[i], spread * (1.0 if j == 0 else 0.4))
                p.rot(b, trail * g + amp * g * wave(t, q, n), side * g + amp * sway * g * wave(t, q + 0.3, n))

    def out(self, i):
        a = math.radians(self.ang[i])
        return V(math.sin(a), math.cos(a), 0)


def shoe(secs, n=8, sq=2.6, at=(0, 0, 0), sharp=None):
    """A boot or foot from sections (y, half width, top[, bottom]) heel to toe."""
    rows = []
    for q_ in secs:
        yy, w, tp = q_[:3]
        bt = q_[3] if len(q_) > 3 else 0.0
        q = sect(n, w, (tp - bt) / 2, sq, phase=180 / n)
        z = np.where(q[:, 1] < -(tp - bt) * 0.3, bt, q[:, 1] + (tp + bt) / 2)
        rows.append(np.stack([q[:, 0], np.full(n, yy), z], 1))
    return surf(rows, True, True, True, sharp=sharp, flip=True).xf(None, at)


def gnarl(pts, radii, n=6, rows=12, amt=0.18, seed=0, twist=200, **kw):
    """A knotted, twisting branch."""
    return sweep(pts, radii, n, rows=rows, twist=twist, cap0=kw.pop("cap0", True),
                 shape=lambda u, a: 1 + amt * np.sin(a * 2 + u * 17 + seed) + amt * 0.6 * np.sin(u * 31 + seed * 2), **kw)


def eyeball(m, c, r, look=(0, 1, 0), bone="head", white="#f0e6b0", iris="#1a1206", pupil=0.45, tall=0.8, n=8):
    """A cheap eyeball: a low dome with a painted pupil."""
    c, d = V(c), norm(look)
    F = frame(d, (0, 0, 1))
    mesh = dome([(1.0, -0.3), (0.8, 0.35)], n, top=0.6).xf(F, c, (r * tall, r, r))

    def col(t):
        q = (t.p - c) @ F
        e = np.hypot(q[:, 0], q[:, 1]) / r
        return mix(white, iris, 1 - sstep(pupil, pupil + 0.12, e))
    m.add(mesh, bone, Mat(col, "eye"), texel=3, ao=0.3)
