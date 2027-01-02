"""Shared rig for the towers. See tools/models/build.py for the contract.

A Tower is a Model that knows how it rises, is upgraded and comes down. Its
author builds the body on "root", hangs moving parts from bones of their own,
and describes only the idle and the shot. When the model is baked, the body
is cut into chunks, each on a bone of its own, and those chunks carry the
build, upgrade and sell clips.

    T = Tower("archer-1")
    T.aim((0, 0, 1.2))                 # everything below "aim" turns to the target
    T.bone("bow", "aim", (0, 0.2, 1.5))
    ...
    T.fx("muzzle", (0, 0.4, 1.5), bone="aim")
    T.fx("glow", (0, 0, 2.0), size=1.2)
    T.fire(0.6, 0.4, shoot)            # shoot(pose, t)
    return T.done(idle=3.0, cuts=[0.3, 1.1, 1.7])

Scale: one unit is the same for every tower. A footprint has a radius of
about 0.55 to 0.75 and towers stand 1.2 to 2.6 tall. The front is +y.
"""
import math
import numpy as np
from .geo import V, norm, weld_ids
from .model import Model, Bone, Pose, seg, lin, snap, fall, bump, bounce

TINY = 0.01


def back(u, k=1.7):
    """Overshoots and settles."""
    u = min(1.0, max(0.0, u)) - 1
    return 1 + (k + 1) * u ** 3 + k * u ** 2


class Tower(Model):
    def __init__(self, name, tex=512, unit=2.2, **meta):
        meta.setdefault("ao_reach", 0.14)
        super().__init__(name, unit=unit, tex=tex, tower=True, **meta)
        self.moves = []          # idle motion, fn(pose, t)
        self.shot = None
        self.extra = {}
        self.sizes = {}
        self.count = {}
        self.chunks = []
        self.opts = {}

    # ---- the Rig interface of kit.scenery
    def add_move(self, fn):
        self.moves.append(fn)

    @property
    def rig(self):
        T = self

        class _Rig:
            m = T

            def add(self, fn):
                T.moves.append(fn)
        return _Rig()

    # ---- rig
    def aim(self, at, name="aim", parent="root"):
        """A bone the game turns about the vertical through `at`, so that
        what hangs from it faces the target. Model it facing +y."""
        self.bone(name, parent, at, V(at) + [0, 0, 0.2])
        self.meta.setdefault("aim", []).append(name)
        return name

    def tilt(self, at, parent="aim", name="tilt", lo=-15, hi=30):
        """A bone under an aim bone that the game pitches toward the target,
        between lo and hi degrees (positive raises the front)."""
        self.bone(name, parent, at, V(at) + [0, 0.2, 0])
        self.meta.setdefault("tilt", []).append(name)
        self.meta["pitch"] = [lo, hi]
        return name

    def fx(self, kind, p, size=1.0, bone="root"):
        """Where the game puts an effect: muzzle, glow, fire, smoke, fizz,
        door, coins. Further points of a kind are numbered from 1."""
        i = self.count.get(kind, 0)
        self.count[kind] = i + 1
        name = kind if i == 0 else f"{kind}{i}"
        self.point(name, bone, p)
        if size != 1.0:
            self.sizes[name] = round(float(size), 2)
        return name

    def fire(self, dur, hit, fn=None, idle=True, **meta):
        """The shot. Before `hit` (0..1) is the windup, after it the release
        and recovery. Start and end at the idle pose at t = 0. The game lays
        the shot over the running idle on just the bones fn moves; with
        idle=False fn alone poses those bones."""
        def reg(f):
            self.shot = (dur, hit, f, idle, meta)
            return f
        return reg(fn) if fn else reg

    def also(self, clip, fn):
        """Extra motion for build, upgrade or sell: fn(pose, t)."""
        self.extra.setdefault(clip, []).append(fn)

    def done(self, idle=3.0, cuts=None, split=3, style="stone", build=1.0, upgrade=1.0, sell=1.1, seed=1, **opts):
        """cuts: heights that divide the body into storeys, bottom to top.
        split: chunks around each storey (the lowest stays whole).
        style: stone | wood | magic | tree, which colours the stock clips."""
        self.opts = dict(idle=idle, cuts=cuts, split=split, style=style, build=build, upgrade=upgrade, sell=sell, seed=seed, **opts)
        if self.sizes:
            self.meta["sizes"] = self.sizes
        assert self.shot, "call Tower.fire"
        return self

    # ---- cutting the body into chunks (called by the baker)
    def regroup(self, parts):
        o = self.opts
        allv = np.vstack([p.mesh.v for p in parts])
        H = float(np.percentile(allv[:, 2], 99.5))
        cuts = list(o["cuts"]) if o["cuts"] is not None else [H * f for f in (0.14, 0.45, 0.72)]
        storey = lambda z: int(np.searchsorted(cuts, z))
        rng = np.random.default_rng(o["seed"])
        phase = rng.uniform(0, 2 * math.pi)

        def key(c, ext):
            s = storey(c[2])
            n = o["split"] if s > 0 else 1
            r = math.hypot(c[0], c[1])
            if n <= 1 or r < 0.16 or ext > 0.7:
                return (s, -1)
            a = (math.atan2(c[1], c[0]) + phase) % (2 * math.pi)
            return (s, int(a / (2 * math.pi) * n) % n)

        # pieces of the body
        assign = []
        groups = {}
        for p in parts:
            v, f = p.mesh.v, p.mesh.f
            onroot = p.W[:, 0] > 0.5
            out = np.full(len(v), -1, object)
            if onroot.any() and len(f):
                ids = weld_ids(v, 1e-4)
                par = np.arange(ids.max() + 1)

                def find(i):
                    while par[i] != i:
                        par[i] = par[par[i]]; i = par[i]
                    return i
                F = ids[f]
                for a, b, c in F:
                    ra, rb, rc = find(a), find(b), find(c)
                    par[rb] = ra; par[find(rc)] = ra
                comp = np.array([find(i) for i in ids])
                for c in np.unique(comp[onroot]):
                    sel = np.nonzero((comp == c) & onroot)[0]
                    lo, hi = v[sel].min(0), v[sel].max(0)
                    mid = (lo + hi) / 2
                    k = key(mid, max(hi[0] - lo[0], hi[1] - lo[1]))
                    groups.setdefault(k, []).append(v[sel])
                    out[sel] = [k] * len(sel)
            assign.append(out)

        # moving parts ride on the storey they stand in
        old = self.bones
        top = {}
        for i, b in enumerate(old):
            if i:
                top[i] = i if b.parent == 0 else top[b.parent]
        hang = {}
        for i, b in enumerate(old):
            if i and b.parent == 0:
                sub = [j for j in top if top[j] == i]
                pts = [p.mesh.v[p.W[:, sub].sum(1) > 0.5] for p in parts]
                pts = np.vstack(pts) if pts else np.zeros((0, 3))
                c = (pts.min(0) + pts.max(0)) / 2 if len(pts) else b.head
                if b.name.startswith("aim"):
                    k = (storey(b.head[2]), -1)
                else:
                    k = key(c, 0.0)
                    if k not in groups:
                        k = (k[0], -1)
                hang[i] = k
                groups.setdefault(k, []).append(pts if len(pts) else b.head[None])

        keys = sorted(groups)
        used = sorted({k[0] for k in keys})
        bones = [old[0], Bone("body", -1, (0, 0, 0), (0, 0, 0.3))]
        bones[1].parent = 0
        where = {}
        self.chunks = []
        for k in keys:
            pts = np.vstack(groups[k])
            lo, hi = pts.min(0), pts.max(0)
            c = (lo + hi) / 2
            piv = V(c[0] if k[1] >= 0 else 0, c[1] if k[1] >= 0 else 0, max(0.0, lo[2]))
            name = f"c{k[0]}_{k[1] + 1}"
            where[k] = len(bones)
            bones.append(Bone(name, 1, piv, piv + [0, 0, 0.2]))
            self.chunks.append(dict(name=name, s=used.index(k[0]), whole=k[1] < 0, piv=piv, c=c, lo=lo, hi=hi, r=rng.random(4)))
        self.nst = len(used)
        self.H = H
        off = len(bones) - 1
        for i, b in enumerate(old[1:], 1):
            b.parent = where[hang[i]] if b.parent == 0 else b.parent + off
            bones.append(b)
        self.bones = bones
        self.index = {b.name: i for i, b in enumerate(bones)}
        for p, out in zip(parts, assign):
            W = np.zeros((len(p.W), len(bones)))
            W[:, off + 1:] = p.W[:, 1:]
            for i in np.nonzero(p.W[:, 0] > 0)[0]:
                k = out[i]
                W[i, where[k] if isinstance(k, tuple) else 1] = p.W[i, 0]
            p.W = W
        for n, (b, pt) in list(self.points.items()):
            if b == "root":
                k = key(pt, 0.0)
                if k not in where:
                    k = (k[0], -1) if (k[0], -1) in where else min(keys, key=lambda q: abs(q[0] - k[0]))
                self.points[n] = (bones[where[k]].name, pt)
        self._clips()

    # ---- clips
    def _idle(self, p, t):
        for f in self.moves:
            f(p, t % 1.0)

    def _clips(self):
        o = self.opts
        D = o["idle"]
        self.clip("idle", D, lambda p, t: self._idle(p, t), loop=True)
        dur, hit, fn, ik, meta = self.shot

        # The game lays the shot over the running idle, on the bones it moves.
        moved = np.zeros(len(self.bones), bool)
        for t in np.linspace(0, 1, 25):
            q = Pose(self)
            r = fn(q, t)
            q = r if r is not None else q
            moved |= (np.abs(q.R - np.eye(3)).max((1, 2)) > 1e-4) | (np.abs(q.T).max(1) > 1e-5) | (np.abs(q.S - 1) > 1e-4)
        for i, b in enumerate(self.bones):
            b.upper = 1.0 if moved[i] else 0.0

        def shoot(p, t):
            if ik:
                self._idle(p, 0.0)
            return fn(p, t)
        self.clip("fire", dur, shoot, hit=hit, **meta)

        def wrap(name, stock):
            def f(p, t):
                stock(p, t)
                for g in self.extra.get(name, []):
                    g(p, t)
            return f
        self.clip("build", o["build"], wrap("build", self._build), land=0.2)
        self.clip("upgrade", o["upgrade"], wrap("upgrade", self._upgrade), hit=0.35)
        self.clip("sell", o["sell"], wrap("sell", self._sell), land=0.55)

    def _order(self, c):
        """0..1: when a chunk takes its turn."""
        n = max(1, self.nst - 1)
        return min(1.0, c["s"] / n * 0.9 + (0 if c["whole"] else c["r"][0] * 0.1))

    def _build(self, p, t):
        style = self.opts["style"]
        self._idle(p, 0.0)
        for c in self.chunks:
            a = self._order(c) * 0.55
            b = a + 0.4
            n, h = c["name"], c["hi"][2] - c["lo"][2]
            if c["s"] == 0:
                # the footing heaves up out of the ground
                u = lin(t, 0.0, 0.32)
                p.move(n, z=-(h + 0.15) * (1 - back(u, 1.2)))
                p.scale(n, max(TINY, 0.6 + 0.4 * snap(t, 0, 0.25)))
                continue
            u = lin(t, a, b)
            if t <= a:
                p.scale(n, TINY); p.move(n, z=-c["piv"][2] - 1.0)
                continue
            if style in ("magic", "tree"):
                s = back(u, 1.4 if style == "magic" else 0.8)
                p.scale(n, max(TINY, s))
                if style == "magic":
                    p.rot(n, yaw=(1 - snap(t, a, b)) * -140)
                    p.move(n, z=0.5 * (1 - snap(t, a, b)))
                else:
                    p.move(n, z=-0.25 * (1 - snap(t, a, b)))
            else:
                # dropped into place, with a knock and a settle
                d = fall(t, a, a + 0.22)
                p.scale(n, max(TINY, snap(t, a, a + 0.12)))
                p.move(n, z=(0.9 if style == "stone" else 0.7) * (1 - d) + 0.05 * abs(bounce(t, a + 0.22, b + 0.05, 1.0)))
                if not c["whole"]:
                    out = norm(V(c["c"][0], c["c"][1], 0))
                    k = 1 - snap(t, a, a + 0.26)
                    p.move(n, *(out * 0.35 * k))
                    p.turn(n, np.cross(out, [0, 0, 1]), 25 * k)
                elif style == "wood":
                    p.rot(n, roll=8 * (1 - d), yaw=20 * (1 - d))
        p.rot("body", pitch=1.2 * bounce(t, 0.6, 1.0, 1.5))

    def _upgrade(self, p, t):
        style = self.opts["style"]
        self._idle(p, 0.0)
        # gathers itself, then bursts upward storey by storey
        p.scale("body", 0.72 + 0.28 * back(lin(t, 0.05, 0.6), 2.2))
        p.move("body", z=-0.25 * (1 - snap(t, 0.0, 0.4)))
        for c in self.chunks:
            if c["s"] == 0:
                continue
            a = 0.08 + self._order(c) * 0.4
            u = lin(t, a, a + 0.45)
            n = c["name"]
            p.scale(n, max(TINY, 0.35 + 0.65 * back(u, 2.0)))
            p.move(n, z=-0.18 * (1 - back(u, 2.0)) * (1 + c["s"] * 0.3))
            if c["whole"]:
                p.rot(n, yaw=(-120 if style == "magic" else -35) * (1 - snap(t, a, a + 0.5)))
            else:
                out = norm(V(c["c"][0], c["c"][1], 0))
                p.move(n, *(out * 0.12 * bump(t, a, a + 0.2, a + 0.5)))

    def _sell(self, p, t):
        style = self.opts["style"]
        self._idle(p, 0.0)
        shake = (1 - seg(t, 0.1, 0.35)) * seg(t, 0, 0.05)
        p.rot("body", pitch=2.5 * shake * math.sin(t * 90), roll=2.5 * shake * math.sin(t * 70 + 1))
        lean = self.chunks[0]["r"][1] * 2 * math.pi
        L = V(math.cos(lean), math.sin(lean), 0)
        for c in self.chunks:
            n, r = c["name"], c["r"]
            h = c["hi"][2] - c["lo"][2]
            a = 0.1 + (1 - self._order(c)) * 0.25
            if c["s"] == 0:
                p.move(n, z=-(h + 0.2) * fall(t, 0.45, 1.0))
                p.scale(n, 1 - 0.3 * seg(t, 0.5, 1.0))
                continue
            d = fall(t, a, a + 0.38)
            drop = max(0.0, c["piv"][2] - 0.05 - 0.06 * c["s"])
            if c["whole"]:
                out = norm(L + V(r[2] - 0.5, r[3] - 0.5, 0) * 0.8)
                ang = (18 + 14 * c["s"]) * (1.3 if style == "wood" else 1)
                go = 0.12 + 0.1 * c["s"]
            else:
                out = norm(V(c["c"][0], c["c"][1], 0))
                ang = 55 + 40 * r[1]
                go = 0.25 + 0.3 * r[2]
            ax = np.cross([0, 0, 1], out)
            hop = 0.12 * math.sin(min(1, lin(t, a, a + 0.3)) * math.pi) * (0 if c["whole"] else 1)
            sink = fall(t, 0.62, 1.0)
            p.move(n, out[0] * go * d, out[1] * go * d, -drop * d + hop + 0.04 * abs(bounce(t, a + 0.38, a + 0.6, 1)) - (h * 0.8 + 0.3) * sink)
            p.turn(n, ax, ang * d)
            if style == "magic":
                p.rot(n, yaw=160 * seg(t, a, 1.0))
            p.scale(n, max(TINY, 1 - 0.75 * sink))
