"""A creature: skeleton, skinned parts and animation clips."""
import math
import numpy as np
from .geo import V, Shape, Mesh, norm, lerp, sstep, rotm, axis_angle, between, smin, smax, vnormals, weld_ids, join
from .paint import mat, Mat, Texel


class Bone:
    def __init__(self, name, parent, head, tail, upper=0.0):
        self.name, self.parent, self.head, self.tail, self.upper = name, parent, V(head), V(tail), upper


class Part:
    def __init__(self, mesh, mats, W, texel=1.0, sculpt=None, ao=1.0):
        self.mesh, self.mats, self.W, self.texel, self.sculpt, self.ao = mesh, mats, W, texel, sculpt, ao


class Sculpt:
    """Smoothly blended shapes that become one skinned surface."""

    def __init__(self, model, k=0.03, tris=1500, res=None, blend=None, soft=None, texel=1.0, name="body"):
        self.m, self.k, self.tris, self.res, self.name = model, k, tris, res, name
        self.blend = blend if blend is not None else k * 1.2
        self.soft = soft if soft is not None else model.unit * 0.004
        self.texel = texel
        self.items, self.paints, self.disp = [], [], None

    def add(self, shape, bone, material, k=None, sym=False):
        """Blend a shape in. bone is a name, a list of names along a chain
        (weights follow the nearest bone segments), or {name: weight}.
        sym adds the mirrored shape with R/L swapped in bone names."""
        self.items.append(("add", shape, bone, mat(material), self.k if k is None else k))
        if sym:
            self.items.append(("add", flip(shape), swap(bone), mat(material), self.k if k is None else k))
        return self

    def sub(self, shape, material=None, k=None, sym=False):
        """Carve a shape out, optionally colouring the cut."""
        for s in ([shape, flip(shape)] if sym else [shape]):
            self.items.append(("sub", s, None, None if material is None else mat(material), self.k * 0.5 if k is None else k))
        return self

    def paint(self, where, material, soft=None, sym=False):
        """Repaint the surface inside a shape, or by fn(texel) -> 0..1."""
        soft = self.soft * 1.5 if soft is None else soft
        if isinstance(where, Shape):
            for s in ([where, flip(where)] if sym else [where]):
                self.paints.append((lambda t, s=s: sstep(soft, -soft, s(t.p)), mat(material)))
        else:
            self.paints.append((where, mat(material)))
        return self

    def shape(self):
        """The sculpt so far as one shape."""
        items = list(self.items)

        def f(P):
            d = np.full(len(P), 1e3)
            for op, s, _, _, k in items:
                e = s(P)
                d = smin(d, e, k) if op == "add" else smax(d, -e, k)
            return d
        adds = [it[1] for it in items if it[0] == "add"]
        return Shape(f, np.min([s.lo for s in adds], 0), np.max([s.hi for s in adds], 0))

    def onto(self, p, d=(0, -1, 0), lift=0.0):
        """The point where a ray through p along d first meets the surface,
        searching from outside. Use it to seat details on the skin."""
        p, d = V(p), norm(d)
        S = self.shape()
        ts = np.linspace(-self.m.unit, self.m.unit * 0.5, 600)
        P = p + ts[:, None] * d
        i = int(np.argmax(S(P) < 0))
        return P[i] - d * lift

    def cover(self, region, material, th=0.012, tris=500, k=0.0, gap=0.0, name="cover", **kw):
        """A shell hugging this sculpt inside `region`, such as a tunic, a
        breastplate or a hood. It takes its weights from the body beneath."""
        body = self.shape()
        src = self
        kk = k or th * 0.6

        def f(P):
            r = region(P)
            d = r.copy()
            near = r < th * 4
            if near.any():
                b = body(P[near])
                d[near] = smax(smax(b - th - gap, (gap - th * 2.5) - b, 0), r[near], kk)
            return d
        sh = Shape(f, np.maximum(body.lo - th - gap, region.lo), np.minimum(body.hi + th + gap, region.hi))
        C = self.m.sculpt(k=0.0, tris=tris, name=name, res=kw.pop("res", max(th * 0.7, self.m.unit / 200)), **kw)
        C.add(sh, lambda P: src.weigh(P), material)
        return C

    def weigh(self, P):
        adds = [it for it in self.items if it[0] == "add"]
        D = np.stack([s(P) for _, s, *_ in adds], 1)
        E = np.exp(-np.maximum(D - D.min(1, keepdims=True), 0) / max(self.blend, 1e-6))
        E[E < 0.02] = 0
        W = np.zeros((len(P), len(self.m.bones)))
        for j, (_, s, bone, _, _) in enumerate(adds):
            sel = E[:, j] > 0
            if sel.any():
                W[sel] += self.m.weights(P[sel], bone, self.blend) * E[sel, j, None]
        W /= W.sum(1, keepdims=True)
        return {b.name: W[:, i] for i, b in enumerate(self.m.bones) if W[:, i].any()}

    def rough(self, fn):
        """Displace the surface: fn(P) -> offset, positive carves in."""
        self.disp = fn
        return self

    def field(self, P):
        d = np.full(len(P), 1e3)
        for op, s, _, _, k in self.items:
            e = s(P)
            d = smin(d, e, k) if op == "add" else smax(d, -e, k)
        return d + self.disp(P) if self.disp else d


def flip(s):
    F = np.array([-1.0, 1, 1])
    lo, hi = s.lo * F, s.hi * F
    return Shape(lambda P: s.f(P * F), np.minimum(lo, hi), np.maximum(lo, hi))


def other(n):
    if n.endswith(".R"):
        return n[:-2] + ".L"
    if n.endswith(".L"):
        return n[:-2] + ".R"
    return n


def swap(b):
    if isinstance(b, str):
        return other(b)
    if isinstance(b, dict):
        return {other(k): v for k, v in b.items()}
    if callable(b):
        return lambda P: {other(k): v for k, v in b(P * [-1, 1, 1]).items()}
    return [other(n) for n in b]


class Clip:
    def __init__(self, name, dur, fn, loop=False, fps=24, **meta):
        self.name, self.dur, self.fn, self.loop, self.fps, self.meta = name, dur, fn, loop, fps, meta


class Model:
    def __init__(self, name, unit=1.0, tex=512, **meta):
        """unit is roughly the model's height; it scales default pattern
        sizes and softness. meta goes to the game (see README in build.py)."""
        self.name, self.unit, self.tex, self.meta = name, unit, tex, meta
        self.bones, self.index = [], {}
        self.parts, self.sculpts, self.clips, self.points = [], [], {}, {}
        self.bone("root", None, (0, 0, 0), (0, 0, unit * 0.1))

    # ---- skeleton
    def bone(self, name, parent, head, tail=None, upper=None, sym=False):
        """Add a joint at `head`. `tail` only guides automatic weights.
        `upper` (0..1) is how much the hit reaction moves it; inherited."""
        head = V(head)
        tail = V(tail) if tail is not None else head + [0, 0, self.unit * 0.05]
        if upper is None:
            upper = self.bones[self.index[parent]].upper if parent else 0.0
        assert name not in self.index, name
        self.index[name] = len(self.bones)
        self.bones.append(Bone(name, self.index[parent] if parent else -1, head, tail, upper))
        if sym:
            self.bone(other(name), other(parent), head * [-1, 1, 1], tail * [-1, 1, 1], upper)
        return self

    def chain(self, prefix, parent, pts, upper=None, sym=False):
        """Bones prefix1..n through the points. For sym use prefix 'x{}.R'."""
        names = []
        for i in range(len(pts) - 1):
            n = prefix.format(i + 1) if "{}" in prefix else f"{prefix}{i + 1}"
            self.bone(n, parent, pts[i], pts[i + 1], upper, sym)
            names.append(n); parent = n
        return names

    def at(self, name):
        return self.bones[self.index[name]].head.copy()

    def tip(self, name):
        return self.bones[self.index[name]].tail.copy()

    def point(self, name, bone, p):
        """A named point the game can follow, such as the mouth."""
        self.points[name] = (bone, V(p))

    # ---- weights
    def weights(self, P, spec, soft=None):
        W = np.zeros((len(P), len(self.bones)))
        if isinstance(spec, str):
            W[:, self.index[spec]] = 1
        elif isinstance(spec, dict) or callable(spec):
            d = spec(P) if callable(spec) else spec
            for k, v in d.items():
                W[:, self.index[k]] += v
        else:
            soft = soft or self.unit * 0.03
            ids = [self.index[n] for n in spec]
            D = []
            for i in ids:
                b = self.bones[i]
                ab = b.tail - b.head
                t = np.clip((P - b.head) @ ab / max(ab @ ab, 1e-12), 0, 1)
                D.append(np.linalg.norm(P - b.head - t[:, None] * ab, axis=1))
            D = np.stack(D, 1)
            E = np.exp(-(D - D.min(1, keepdims=True)) / soft)
            for j, i in enumerate(ids):
                W[:, i] += E[:, j]
        return W / np.maximum(W.sum(1, keepdims=True), 1e-9)

    # ---- parts
    def sculpt(self, **kw):
        s = Sculpt(self, **kw)
        self.sculpts.append(s)
        return s

    def add(self, mesh, bone, material, sym=False, texel=1.0, soft=None, ao=1.0):
        """Attach a built mesh. bone as in Sculpt.add."""
        self.parts.append(Part(mesh, [mat(material)], (bone, soft), texel, None, ao))
        if sym:
            self.parts.append(Part(mesh.mirrored(), [mat(material)], (swap(bone), soft), texel, None, ao))
        return mesh

    # ---- animation
    def clip(self, name, dur, fn=None, loop=False, **meta):
        """Register fn(pose, t) with t in 0..1. Usable as a decorator.
        meta: hit=time of impact in 0..1, stride=distance per cycle."""
        def reg(f):
            self.clips[name] = Clip(name, dur, f, loop, 24, **meta)
            return f
        return reg(fn) if fn else reg

    def pose(self):
        return Pose(self)


class Pose:
    """Rotations are in degrees about the model's axes as seen in the rest
    pose, carried along by parent bones:
      pitch > 0  tips the top of the bone forward (a hanging limb swings back)
      roll  > 0  tips the top toward +x
      yaw   > 0  turns the front toward -x (the creature turns left)
    """

    def __init__(self, m):
        self.m = m
        n = len(m.bones)
        self.R = np.tile(np.eye(3), (n, 1, 1))
        self.T = np.zeros((n, 3))
        self.S = np.ones(n)

    def i(self, b):
        return self.m.index[b]

    def has(self, b):
        return b in self.m.index

    def rot(self, b, pitch=0.0, roll=0.0, yaw=0.0):
        if b in self.m.index:
            i = self.i(b)
            self.R[i] = rotm(pitch, roll, yaw) @ self.R[i]
        return self

    def turn(self, b, axis, deg):
        i = self.i(b)
        self.R[i] = axis_angle(axis, deg) @ self.R[i]
        return self

    def set(self, b, M):
        self.R[self.i(b)] = M
        return self

    def move(self, b, x=0.0, y=0.0, z=0.0):
        self.T[self.i(b)] += (x, y, z)
        return self

    def scale(self, b, s):
        self.S[self.i(b)] = s
        return self

    def side(self, b, s, pitch=0.0, out=0.0, twist=0.0):
        """Rotate b.R or b.L symmetrically. out > 0 swings a hanging limb
        away from the body; twist > 0 turns its front toward the midline."""
        k = 1 if s == "R" else -1
        return self.rot(f"{b}.{s}", pitch, -out * k, twist * k)

    def both(self, b, pitch=0.0, out=0.0, twist=0.0):
        return self.side(b, "R", pitch, out, twist).side(b, "L", pitch, out, twist)

    # ---- forward kinematics
    def world(self, upto=None):
        B = self.m.bones
        n = len(B) if upto is None else upto + 1
        G = np.zeros((n, 3, 3)); H = np.zeros((n, 3))
        for i in range(n):
            b = B[i]
            L = self.R[i] * self.S[i]
            if b.parent < 0:
                G[i] = L; H[i] = b.head + self.T[i]
            else:
                p = b.parent
                G[i] = G[p] @ L
                H[i] = H[p] + G[p] @ (b.head - B[p].head + self.T[i])
        return G, H

    def where(self, b, p=None):
        """World position of a rest-space point carried by bone b."""
        i = self.i(b)
        G, H = self.world(i)
        h = self.m.bones[i].head
        return H[i] + G[i] @ ((h if p is None else V(p)) - h)

    def grot(self, b):
        i = self.i(b)
        return self.world(i)[0][i]

    def orient(self, b, M):
        """Give bone b the world rotation M (relative to its rest pose)."""
        i = self.i(b)
        p = self.m.bones[i].parent
        P = self.world(p)[0][p] if p >= 0 else np.eye(3)
        self.R[i] = P.T @ M
        return self

    def place(self, b, pos, M=None):
        """Put bone b's head at a world position."""
        i = self.i(b)
        bb = self.m.bones[i]
        if bb.parent < 0:
            self.T[i] = V(pos) - bb.head
        else:
            G, H = self.world(bb.parent)
            p = bb.parent
            self.T[i] = np.linalg.solve(G[p], V(pos) - H[p]) - (bb.head - self.m.bones[p].head)
        if M is not None:
            self.orient(b, M)
        return self

    def aim(self, b, target, rest_dir=None):
        """Swing bone b so that it points at a world target."""
        i = self.i(b)
        bb = self.m.bones[i]
        G, H = self.world(i)
        d = (bb.tail - bb.head) if rest_dir is None else V(rest_dir)
        cur = G[i] @ d
        self.orient(b, between(cur, V(target) - H[i]) @ G[i])
        return self

    def reach(self, upper, lower, end, target, pole, end_rot=None):
        """Two bone IK: bring the head of `end` to `target`, bending the
        middle joint toward the world direction `pole`."""
        B = self.m.bones
        a, b = self.i(upper), self.i(lower)
        c = self.i(end) if isinstance(end, str) else None
        ra, rb = B[a].head, B[b].head
        rc = B[c].head if c is not None else V(end)
        G, H = self.world(a)
        A = H[a]
        l1, l2 = np.linalg.norm(rb - ra), np.linalg.norm(rc - rb)
        d = V(target) - A
        L = np.clip(np.linalg.norm(d), abs(l1 - l2) + 1e-4, (l1 + l2) * 0.999)
        dn = norm(d)
        pl = V(pole) - dn * np.dot(pole, dn)
        pl = norm(pl)
        x = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
        h = math.sqrt(max(l1 * l1 - x * x, 0))
        K = A + dn * x + pl * h
        E = A + dn * L
        # keep the hinge consistent with the rest bend
        r1, r2 = norm(rb - ra), norm(rc - rb)
        rd = norm(rc - ra)
        rp = (rb - ra) - rd * np.dot(rb - ra, rd)
        rp = norm(rp) if np.linalg.norm(rp) > 1e-3 * l1 else norm(V(pole) - rd * np.dot(pole, rd))

        def basis(u, v):
            u = norm(u); w = norm(np.cross(u, v)); return np.stack([u, np.cross(w, u), w], 1)
        M1 = basis(K - A, pl) @ basis(r1, rp).T
        M2 = basis(E - K, pl) @ basis(r2, rp).T
        self.orient(upper, M1)
        self.orient(lower, M2)
        if c is not None and end_rot is not None:
            self.orient(end, end_rot)
        return self

    def copy(self):
        o = Pose(self.m)
        o.R, o.T, o.S = self.R.copy(), self.T.copy(), self.S.copy()
        return o


# ---------------------------------------------------------------- timing helpers
def ease(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def seg(t, a, b):
    """0 before a, 1 after b, eased between."""
    return ease((t - a) / (b - a))


def lin(t, a, b):
    return min(1.0, max(0.0, (t - a) / (b - a)))


def snap(t, a, b, p=3):
    """Fast start, soft landing."""
    return 1 - (1 - lin(t, a, b)) ** p


def fall(t, a, b, p=2):
    """Accelerating, like a drop."""
    return lin(t, a, b) ** p


def bump(t, a, b, c=None):
    """Rises from a to b and settles back by c."""
    if c is None:
        c, b = b, (a + b) / 2
    return seg(t, a, b) * (1 - seg(t, b, c))


def wave(t, ph=0.0, n=1):
    return math.sin(2 * math.pi * (t * n + ph))


def bounce(t, a, b, n=2.0):
    """A decaying wobble after an impact at a."""
    u = lin(t, a, b)
    return math.sin(u * n * 2 * math.pi) * (1 - u) ** 2 if t > a else 0.0


def keys(t, *ks):
    """Eased interpolation through (time, value) pairs."""
    if t <= ks[0][0]:
        return np.asarray(ks[0][1], float) if np.ndim(ks[0][1]) else ks[0][1]
    for (t0, v0), (t1, v1) in zip(ks, ks[1:]):
        if t <= t1:
            u = ease((t - t0) / max(t1 - t0, 1e-9))
            return lerp(np.asarray(v0, float), np.asarray(v1, float), u) if np.ndim(v0) else v0 + (v1 - v0) * u
    return np.asarray(ks[-1][1], float) if np.ndim(ks[-1][1]) else ks[-1][1]


def blend(a, b, w):
    """Mix two poses."""
    o = a.copy()
    for i in range(len(a.R)):
        M = a.R[i] * (1 - w) + b.R[i] * w
        U, _, Vt = np.linalg.svd(M)
        o.R[i] = U @ Vt
    o.T = lerp(a.T, b.T, w); o.S = lerp(a.S, b.S, w)
    return o
