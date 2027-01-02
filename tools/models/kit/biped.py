"""Shared skeleton, body parts, gear and motion for two-legged creatures."""
import math
import numpy as np
from .geo import *
from .paint import Mat, rgb, mix, noise, fbm
from .model import ease, seg, lin, snap, fall, bump, wave, bounce, keys, blend


class Biped:
    """Proportions in model units. All x values are for the right side.

    hip      height of the hip joints        hipw   half spacing of the hips
    chest    height of the chest centre      neck   height of the neck base
    shw      half spacing of the shoulders   shz    shoulder height
    arm      (upper, fore) arm lengths       spread angle of the arms from vertical
    lean     forward offset of the shoulders over the hips
    """

    def __init__(self, m, hip=0.42, hipw=0.1, chest=0.62, neck=0.74, head=0.8, top=1.0, shw=0.2, shz=0.7,
                 arm=(0.17, 0.16), spread=38, lean=0.03, ankle=0.07, foot=0.12, stance=0.02, hand=0.05):
        self.m = m
        self.__dict__.update(hip=hip, hipw=hipw, chest=chest, neck=neck, headz=head, top=top, shw=shw, shz=shz,
                             arm=arm, lean=lean, ankle=ankle, foot=foot, handr=hand)
        self.H = top
        y = lambda z: lean * np.clip((z - hip) / (shz - hip), 0, 1.3)
        self.y = y
        self.pelvis = V(0, 0, hip + 0.02 * top)
        self.spine = V(0, y((hip + chest) / 2), (hip + chest) / 2)
        self.chestp = V(0, y(chest), chest)
        self.neckp = V(0, y(neck), neck)
        self.headp = V(0, y(head) + 0.01 * top, head)
        m.bone("hips", "root", self.pelvis, self.spine)
        m.bone("spine", "hips", self.spine, self.chestp, upper=0.6)
        m.bone("chest", "spine", self.chestp, self.neckp, upper=1.0)
        m.bone("head", "chest", self.headp, (0, self.headp[1], top))
        a = math.radians(spread)
        self.sh = V(shw, y(shz), shz)
        d1 = V(math.sin(a), -0.12, -math.cos(a))
        self.el = self.sh + norm(d1) * arm[0]
        d2 = V(math.sin(a) * 0.8, 0.35, -math.cos(a))
        self.wr = self.el + norm(d2) * arm[1]
        self.fd = norm(d2)
        self.grip = self.wr + self.fd * hand
        m.bone("arm.R", "chest", self.sh, self.el, sym=True)
        m.bone("fore.R", "arm.R", self.el, self.wr, sym=True)
        m.bone("hand.R", "fore.R", self.wr, self.grip + self.fd * hand, sym=True)
        self.hp = V(hipw, 0, hip)
        self.an = V(hipw + stance, -0.01 * top, ankle)
        self.kn = lerp(self.hp, self.an, 0.5) + V(0.005, 0.04 * top, 0)
        self.toe = self.an + V(0, foot, -ankle * 0.6)
        m.bone("thigh.R", "hips", self.hp, self.kn, sym=True)
        m.bone("shin.R", "thigh.R", self.kn, self.an, sym=True)
        m.bone("foot.R", "shin.R", self.an, self.toe, sym=True)
        self.leg = np.linalg.norm(self.kn - self.hp) + np.linalg.norm(self.an - self.kn)
        self.props = {}

    # ------------------------------------------------------------ gear mounts
    def prop(self, side="R", fwd=(0, 1, 0.3)):
        """A bone for whatever the hand holds. Gear is modelled with its grip
        at the origin, its length along +z and its striking edge toward +y.
        Returns a function placing such a mesh in the hand."""
        k = 1 if side == "R" else -1
        g = self.grip * [k, 1, 1]
        z = norm(fwd)
        # the edge of the gear faces along the forearm
        fd = self.fd * [k, 1, 1]
        yy = norm(fd - z * np.dot(fd, z))
        F = np.stack([np.cross(yy, z), yy, z], 1)
        name = f"prop.{side}"
        self.m.bone(name, f"hand.{side}", g, g + z * 0.1 * self.H)
        self.props[side] = (F, g)
        return lambda mesh: mesh.xf(F, g)

    def mount(self, side, mesh, material, **kw):
        F, g = self.props[side]
        return self.m.add(mesh.xf(F, g), f"prop.{side}", material, **kw)

    # ------------------------------------------------------------ posing
    def legs(self, p, R=(0, 0, 0), L=(0, 0, 0), pitch=(0, 0), splay=0.15, yaw=(0, 0)):
        """Plant the feet at offsets from their rest spots."""
        for s, k, o, pt, yw in (("R", 1, R, pitch[0], yaw[0]), ("L", -1, L, pitch[1], yaw[1])):
            tgt = self.an * [k, 1, 1] + V(o)
            p.reach(f"thigh.{s}", f"shin.{s}", f"foot.{s}", tgt, (splay * k, 1, 0.1), rotm(pt, 0, yw))

    def hold(self, p, side, pos, d, edge=(0, 0, -1), pole=None, space="chest"):
        """Bring the grip in hand `side` to `pos`, the gear pointing along d
        with its edge toward `edge`. Given in the rest frame of `space`
        (or the world when space is None)."""
        k = 1 if side == "R" else -1
        F, g = self.props[side]
        z = norm(d)
        yy = V(edge) - z * np.dot(edge, z)
        yy = norm(yy)
        x = np.cross(yy, z)
        M = np.stack([x, yy, z], 1) @ F.T
        pos = V(pos)
        pole = V(pole if pole is not None else (0.7 * k, -0.5, -0.6))
        if space:
            S = p.grot(space)
            pos, M, pole = p.where(space, pos), S @ M, S @ pole
        wr = self.wr * [k, 1, 1]
        p.reach(f"arm.{side}", f"fore.{side}", f"hand.{side}", pos - M @ (g - wr), pole, M)

    def hand(self, p, side, pos, pole=None, space="chest", rot=None):
        """Bring a free hand's grip point near `pos`."""
        k = 1 if side == "R" else -1
        pos = V(pos)
        pole = V(pole if pole is not None else (0.6 * k, -0.6, -0.5))
        S = np.eye(3)
        if space:
            S = p.grot(space); pos, pole = p.where(space, pos), S @ pole
        sh = p.where(f"arm.{side}")
        tgt = pos - norm(pos - sh) * self.handr
        p.reach(f"arm.{side}", f"fore.{side}", f"hand.{side}", tgt, pole, None if rot is None else S @ rotm(*rot))

    def torso(self, p, pitch=0.0, roll=0.0, yaw=0.0, look=0.6):
        """Bend through spine and chest; the head counters part of it."""
        p.rot("spine", pitch * 0.45, roll * 0.5, yaw * 0.45)
        p.rot("chest", pitch * 0.55, roll * 0.5, yaw * 0.55)
        p.rot("head", -pitch * look, -roll * look, -yaw * look)

    # ------------------------------------------------------------ stock motion
    def gait(self, p, t, stride=0.5, lift=0.08, duty=0.6, bob=0.025, sway=0.02, twist=8, drop=0.03, lean=8, roll=3, width=0.0):
        """Walk cycle. Returns the phase swing in -1..1 (1 = right foot forward)."""
        H = self.H
        offs, pits = [], []
        for ph, k in ((0.0, 1), (0.5, -1)):
            u = (t + ph) % 1.0
            if u < duty:
                s = u / duty
                offs.append((width * k, stride * duty * (0.5 - s), 0.0))
                pits.append(keys(s, (0, -12), (0.2, 0), (0.7, 0), (1, 22)))
            else:
                s = (u - duty) / (1 - duty)
                offs.append((width * k, stride * duty * (-0.5 + ease(s)), lift * math.sin(math.pi * s) ** 0.8))
                pits.append(keys(s, (0, 22), (0.4, 25), (1, -12)))
        c = math.cos(2 * math.pi * t)
        p.move("hips", sway * math.sin(2 * math.pi * t + 0.6), 0, -drop - bob * math.cos(4 * math.pi * t))
        p.rot("hips", 0, roll * math.sin(2 * math.pi * t), twist * c)
        self.torso(p, lean + 2 * math.cos(4 * math.pi * t), -roll * 0.6 * math.sin(2 * math.pi * t), -twist * 1.8 * c)
        self.legs(p, offs[0], offs[1], pits)
        return c

    def stand(self, p, t=0.0, drop=0.03, lean=6, wide=0.02, stagger=0.05, breath=1.0):
        b = wave(t) * breath
        p.move("hips", 0, 0, -drop - 0.006 * self.H * b)
        self.torso(p, lean + 1.5 * b)
        p.rot("head", 1.5 * wave(t, 0.2) * breath, 0, 5 * wave(t, 0.1) * breath)
        self.legs(p, (wide, -stagger, 0), (-wide, stagger, 0))
        return b


# ---------------------------------------------------------------- body parts
def eye(m, c, r, look=(0, 1, 0), bone="head", white="#f4ecd0", iris="#1a1008", pupil=0.5, glow=None, sym=True, flat=0.6):
    """An eyeball with a pupil, or a glowing slit."""
    c, d = V(c), norm(look)
    F = frame(d, (0, 0, 1))
    if glow:
        m.add(orb(r=1, seg=8, rings=5).xf(F, c, (r * 0.7, r * 1.2, r * flat)), bone, Mat(glow, "glow"), sym=sym, ao=0)
        return
    def col(t, c=c, d=d):
        q = t.p.copy(); q[:, 0] = np.abs(q[:, 0]) if sym else q[:, 0]
        cc = np.array([abs(c[0]) if sym else c[0], c[1], c[2]])
        k = norm((q - cc) / r) @ d
        return mix(white, iris, sstep(1 - pupil * 0.45, 1 - pupil * 0.38, k))
    m.add(orb(r=1, seg=10, rings=6).xf(F, c, (r, r, r * flat)), bone, Mat(col, "eye"), sym=sym, texel=3, ao=0.3)


def fist(S, B, r, material, side="R", k=None):
    """A closed hand around the grip."""
    g = B.grip if side == "R" else mirror(B.grip)
    sx = 1 if side == "R" else -1
    S.add(ball(g, (r * 0.95, r * 1.1, r)), f"hand.{side}", material, k)
    S.add(ball(g + V(-sx * r * 0.55, r * 0.55, r * 0.45), r * 0.45), f"hand.{side}", material, k)


def skirt(m, top, rx, ry, length, flare, material, bones=("hips",), n=16, rows=4, jag=0.0, arc=None, y0=0.0, follow=0.6, thick=0.0, seed=1):
    """A hanging cloth or kilt from height `top`. Its hem follows the thighs."""
    rng = np.random.default_rng(seed)
    cut = rng.random(n + 1) * jag
    a0, a1 = (0, 2 * math.pi) if arc is None else (math.radians(arc[0]), math.radians(arc[1]))

    def fn(u, v):
        a = a0 + (a1 - a0) * u
        i = int(round(u * n)) % (n if arc is None else n + 1)
        L = length * (1 - cut[i] * (1 if i % 2 else 0.3))
        f = 1 + flare * v
        return (math.sin(a) * rx * f, y0 + math.cos(a) * ry * f, top - L * v)

    def w(P):
        v = np.clip((top - P[:, 2]) / length, 0, 1) * follow
        r = sstep(-rx * 0.5, rx * 0.5, P[:, 0])
        return {bones[0]: 1 - v, "thigh.R": v * r, "thigh.L": v * (1 - r)}
    mesh = sheet(fn, n, rows, thick, wrap=arc is None)
    return m.add(mesh, w, material)


def cape(m, B, top_w, bot_w, length, material, back=0.12, bones=3, jag=0.15, n=8, z=None, name="cape"):
    """A cloak hanging from the shoulders on its own chain of bones."""
    z = B.shz + 0.02 if z is None else z
    y0 = B.y(z) - back
    pts = [V(0, y0 - 0.05 * B.H * (i / bones), z - length * i / bones) for i in range(bones + 1)]
    names = m.chain(name, "chest", pts)
    rng = np.random.default_rng(5)
    cut = rng.random(n + 1) * jag

    def fn(u, v):
        i = int(round(u * n))
        w = lerp(top_w, bot_w, v)
        s = u * 2 - 1
        L = length * (1 - cut[i] * (1 if i % 2 else 0.2))
        return (s * w, y0 - 0.05 * B.H * v + (s * s) * back * (0.9 - 0.5 * v) - 0.012 * math.sin(u * 18) * v, z - L * v)
    m.add(sheet(fn, n, 6), names, material, soft=length / bones * 0.4)
    return names


def belt(m, c, rx, ry, h, material, bone="hips", buckle=None, th=0.02):
    def fn(u, v):
        a = u * 2 * math.pi
        return (c[0] + math.cos(a) * rx, c[1] + math.sin(a) * ry, c[2] + (v - 0.5) * h)
    m.add(sheet(fn, 18, 1, th, wrap=True), bone, material)
    if buckle:
        m.add(block((c[0], c[1] + ry + th * 0.6, c[2]), (h * 0.6, th * 0.5, h * 0.62), th * 0.3), bone, buckle)


def pauldron(m, c, r, material, bone="arm.R", trim=None, tilt=25, sym=False, layers=2, flat=0.8):
    """Layered shoulder plate."""
    R = rotm(0, tilt, 0)
    for i in range(layers):
        s = 1 - i * 0.12
        prof = [(r * s * 0.8, -r * 0.1), (r * s * 1.04, -r * 0.22), (r * s, r * 0.05), (r * s * 0.82, r * 0.42), (r * s * 0.48, r * 0.68), (0.004, r * 0.76)]
        dome = lathe(prof, 12, caps=False).xf(None, (0, 0, 0), (1, 1.1, flat))
        off = R @ V(r * 0.18 * i, 0, -r * 0.32 * i)
        m.add(dome.xf(R, V(c) + off), bone, material, sym=sym)
        if trim:
            m.add(ring((0, 0, -r * 0.2), r * s * 1.02, r * 0.08, seg=12).xf(None, s=(1, 1.1, 1)).xf(R, V(c) + off), bone, trim, sym=sym)


def strap(m, pts, w, material, bones, th=0.012):
    """A flat band through points."""
    return m.add(tube(pts, [(th, w)], 6, 10), bones, material)


# gear, modelled along +z with the edge toward +y
def haft(length, r, below=0.25, seg=7):
    return rod((0, 0, -length * below), (0, 0, length * (1 - below)), r, r * 0.9, seg)


def axe_head(z, s, double=True, th=0.02):
    o = [(0.0, 0.10), (0.10, 0.09), (0.2, 0.17), (0.27, 0.2), (0.31, 0.08), (0.31, -0.08), (0.27, -0.2), (0.2, -0.16), (0.10, -0.08), (0.0, -0.09)]
    out = []
    for k in ((1, -1) if double else (1,)):
        pts = [(x * s * k, y * s) for x, y in o]
        # slab lies in x-z; turn it into y-z
        out.append(slab(pts, th, bevel=s * 0.05, edge=0.15).xf(rotm(0, 0, 90), (0, 0, z)))
    out.append(rod((0, 0, z - 0.11 * s), (0, 0, z + 0.12 * s), 0.045 * s, 0.045 * s, 8))
    return join(out)


def blade(length, w, th=0.012, z0=0.06, tip=0.2):
    o = [(-w, 0), (w, 0), (w * 0.9, length * (1 - tip)), (0, length), (-w * 0.9, length * (1 - tip))]
    return slab(o, th, bevel=w * 0.8, edge=0.1).xf(rotm(0, 0, 90), (0, 0, z0))


def club(length, r0, r1, below=0.15):
    z0, z1 = -length * below, length * (1 - below)
    pr = [(r0 * 1.3, z0), (r0 * 1.3, z0 + r0), (r0, z0 + r0 * 1.5), (r0, length * 0.2), (r1 * 0.8, length * 0.55), (r1, z1 - r1 * 0.6), (r1 * 0.7, z1), (0.005, z1 + r1 * 0.15)]
    return lathe(pr, 9)


def hammer_head(z, s):
    return join([block((0, 0, z), (s * 0.5, s, s * 0.55), s * 0.12),
                 block((0, s * 0.95, z), (s * 0.58, s * 0.12, s * 0.63), s * 0.05),
                 block((0, -s * 0.95, z), (s * 0.58, s * 0.12, s * 0.63), s * 0.05)])


def sword(B, side, length, w, steel, guard, grip, z0=None):
    z0 = z0 if z0 is not None else length * 0.14
    B.mount(side, blade(length, w, w * 0.45, z0), steel, texel=1.3)
    B.mount(side, block((0, 0, z0), (w * 0.6, w * 2.6, w * 0.45), w * 0.2), guard)
    B.mount(side, rod((0, 0, -z0), (0, 0, z0), w * 0.5, seg=6), grip)
    B.mount(side, orb((0, 0, -z0 * 1.1), w * 0.8, 6, 4), guard)


def skull(m, c, r, bone, material, dark="#1c120c", look=None, glow=None):
    """A small decorative skull facing +y (or along the frame `look`)."""
    R = np.eye(3) if look is None else _R_(look)
    P = lambda x, y, z: V(c) + R @ (V(x, y, z) * r)
    m.add(orb(r=1, seg=8, rings=6).xf(R, P(0, 0, 0.1), V(0.9, 1.0, 0.9) * r), bone, material)
    m.add(orb(r=1, seg=6, rings=4).xf(R, P(0, 0.45, -0.6), V(0.55, 0.5, 0.45) * r), bone, material)
    for k in (1, -1):
        m.add(orb(r=1, seg=6, rings=4).xf(R, P(0.38 * k, 0.82, -0.05), V(0.26, 0.2, 0.26) * r), bone, Mat(glow, "glow") if glow else dark, ao=0.2)


def _R_(look):
    return rotm(*look) if np.shape(look) == (3,) else np.asarray(look)


def tatter(n=7, depth=0.3, seed=0):
    """fn(u) -> 0..1 ragged hem factor."""
    r = np.random.default_rng(seed).random(n * 2 + 1)
    return lambda u: 1 - depth * (abs(((u * n) % 1) * 2 - 1) * 0.7 + 0.3 * r[int(u * n * 2) % (n * 2)])


# ---------------------------------------------------------------- stock clips
class Moves:
    """Stock clips for an armed biped. Override pieces through arguments.

    carry   (pos, dir, edge) of the weapon hand at ease, in chest space
    off     where the free hand rests, or a callable off(p, swing, **k)
    two     distance along the haft to the second hand, for two-handed grips
    """

    def __init__(self, B, carry, off=None, two=None, gait=None, idle=None, extra=None, swing=0.08):
        self.B, self.m, self.H = B, B.m, B.H
        self.carry = [V(c) for c in carry]
        rest = V(off) if off is not None and not callable(off) else V(-B.shw - 0.06 * B.H, 0.1 * B.H, B.hip)
        self.off = off if callable(off) else (lambda p, sw=0.0, k=None: B.hand(p, "L", (rest if k is None else V(k)) + V(0, -sw * swing * B.H, 0)))
        self.two = two
        self.g = dict(stride=0.55 * B.H, lift=0.08 * B.H, bob=0.02 * B.H, sway=0.02 * B.H, drop=0.03 * B.H, lean=8)
        self.g.update(gait or {})
        self.i = dict(drop=0.03 * B.H, lean=6, wide=0.02 * B.H, stagger=0.05 * B.H)
        self.i.update(idle or {})
        self.extra = extra or (lambda p, t, what: None)

    def arms(self, p, pose=None, sw=0.0, off=None, free=0.0):
        pos, d, e = self.carry if pose is None else pose
        self.B.hold(p, "R", pos, d, e)
        if self.two is not None and free < 0.5:
            self.B.hand(p, "L", V(pos) + norm(d) * self.two, pole=(-0.6, -0.2, -0.8))
        else:
            self.off(p, sw, off)

    def mixp(self, *seq):
        """mixp(w1, pose1, w2, pose2, ...) starting from the carry pose."""
        cur = list(self.carry)
        for w, q in zip(seq[::2], seq[1::2]):
            cur = [lerp(a, V(b), w) for a, b in zip(cur, q)]
        return cur

    def shifted(self, d):
        return [self.carry[0] + V(d), self.carry[1], self.carry[2]]

    def walk(self, dur=1.0):
        H = self.H

        @self.m.clip("walk", dur, loop=True, stride=self.g["stride"])
        def _(p, t):
            c = self.B.gait(p, t, **self.g)
            self.arms(p, self.shifted((0, c * 0.03 * H, 0.012 * H * wave(t, 0.1, 2))), c)
            self.extra(p, t, "walk")

    def idle(self, dur=2.4):
        @self.m.clip("idle", dur, loop=True)
        def _(p, t):
            b = self.B.stand(p, t, **self.i)
            self.arms(p, self.shifted((0, 0, 0.01 * self.H * b)))
            self.extra(p, t, "idle")

    def _stand(self, p, **kw):
        a = dict(self.i, breath=0); a.update(kw)
        self.B.stand(p, 0, **a)

    def hit(self, dur=0.4, k=1.0):
        @self.m.clip("hit", dur)
        def _(p, t):
            a = snap(t, 0, 0.18) * (1 - seg(t, 0.22, 1)) * k
            self._stand(p)
            self.B.torso(p, -18 * a, 6 * a, 14 * a, look=0)
            p.rot("head", -16 * a, 6 * a, 12 * a)
            self.arms(p, self.shifted((0.03 * a * self.H, -0.05 * a * self.H, 0.06 * a * self.H)))
            self.extra(p, t, "hit")

    def attack(self, wind, strike, dur=0.8, hit=0.42, twist=(-26, 22), bend=(-14, 26), lunge=0.08, mid=None, off=None, hold=0.18):
        """Wind up into pose `wind`, smash into `strike`, recover. `mid` is a
        weapon direction passed through halfway, to keep the arc round."""
        B, H = self.B, self.H

        @self.m.clip("attack", dur, hit=hit)
        def _(p, t):
            a = seg(t, 0, hit * 0.8)
            s = snap(t, hit * 0.8, hit * 1.04, 2)
            r = seg(t, min(0.95, hit + hold), 1)
            live = 1 - r
            i = self.i
            p.move("hips", 0, (-0.3 * a + 1.3 * s) * lunge * H * live, -i["drop"] - 0.05 * H * s * live)
            p.rot("hips", 0, 0, (twist[0] * a + (twist[1] - twist[0]) * s) * 0.35 * live)
            B.torso(p, i["lean"] + (bend[0] * a + (bend[1] - bend[0]) * s) * live, 0, (twist[0] * a + (twist[1] - twist[0]) * s) * live)
            st = i["stagger"] + 0.03 * H
            B.legs(p, (i["wide"], -st, 0), (-i["wide"], st + lunge * H * 0.6 * s * live + 0.0, 0.04 * H * bump(t, hit * 0.6, hit)))
            q = self.mixp(a, wind, s, strike)
            if mid is not None and 0 < s < 1:
                q[1] = lerp(norm(q[1]) if np.linalg.norm(q[1]) > 1e-3 else V(mid), V(mid), math.sin(s * math.pi))
                q[0] = q[0] + norm(V(mid)) * 0.06 * H * math.sin(s * math.pi)
            q = [lerp(x, y, r) for x, y in zip(q, self.carry)]
            o = None
            if off is not None:
                o = lerp(lerp(V(off[0]), V(off[1]), a), V(off[2]), s)
                o = lerp(o, V(off[0]), r)
            self.arms(p, q, 0, o)
            self.extra(p, t, "attack")

    def chop(self, **kw):
        """Overhead smash."""
        B, H = self.B, self.H
        x = 0.10 * H if self.two is not None else B.shw * 0.8
        wind = ((x + 0.04 * H, -0.02 * H, B.top * 0.98), (0.15, -0.85, 0.5), (0, 0.5, 0.85))
        strike = ((x * 0.5, 0.40 * H, B.hip * 1.05), (-0.1, 0.85, -0.5), (0, -0.5, -0.85))
        self.attack(wind, strike, mid=(0, 0.4, 1), **kw)

    def slash(self, **kw):
        """Diagonal cut from high right to low left."""
        B, H = self.B, self.H
        wind = ((B.shw + 0.12 * H, 0.0, B.shz + 0.12 * H), (0.5, -0.6, 0.6), (0.3, 0.8, 0.5))
        strike = ((-0.08 * H, 0.36 * H, B.hip * 1.1), (-0.75, 0.6, -0.25), (-0.6, -0.75, -0.2))
        kw.setdefault("twist", (-30, 30))
        self.attack(wind, strike, mid=(0.5, 0.85, 0.2), **kw)

    def thrust(self, **kw):
        B, H = self.B, self.H
        wind = ((B.shw + 0.04 * H, -0.08 * H, B.chest - 0.05 * H), (-0.1, 1, 0.1), (0, 0, -1))
        strike = ((B.shw * 0.4, 0.45 * H, B.chest - 0.04 * H), (-0.1, 1, 0.0), (0, 0, -1))
        kw.setdefault("twist", (-30, 25)); kw.setdefault("bend", (-6, 16)); kw.setdefault("lunge", 0.12)
        self.attack(wind, strike, **kw)

    def death(self, dur=1.3, back=True, lie=None):
        """Stagger, buckle and crash down, backward or onto the face."""
        B, H = self.B, self.H
        lie = lie if lie is not None else 0.11 * H
        sg = -1 if back else 1

        @self.m.clip("death", dur, land=0.66)
        def _(p, t):
            a, k, d = snap(t, 0, 0.16), seg(t, 0.1, 0.42), fall(t, 0.36, 0.66)
            b = bounce(t, 0.66, 0.95, 1.5)
            sink = (B.hip - lie) / H
            p.move("hips", 0, (-0.04 * a * (1 - d) + sg * 0.16 * d) * H, -(0.03 + 0.10 * k * (1 - d)) * H - (sink - 0.03) * H * d + 0.015 * H * b)
            p.rot("hips", -8 * a * (1 - d) + sg * 84 * d, 6 * d, 12 * d)
            B.torso(p, (-16 * a + 34 * k) * (1 - d) + (-4 if back else 4) * d, 0, 10 * d, look=0.2)
            p.rot("head", (-14 * a + 26 * k) * (1 - d) - 6 * d, 0, (40 if back else 70) * d)
            fy = (0.30 if back else -0.36) * H * d
            B.legs(p, (0.03 * H + 0.07 * H * d, -0.05 * H + fy, (0.0 if back else 0.02) * H * d),
                   (-0.03 * H - 0.05 * H * d, 0.05 * H + fy * (0.75 if back else 1.05), 0.01 * H * d),
                   ((-60 if back else 80) * d, (-45 if back else 80) * d), splay=0.3 + 0.5 * d)
            w = max(d, 0.35 * a)
            sprawl = ((B.shw + 0.24 * H, 0.02 * H if back else 0.06 * H, B.shz - 0.02 * H), (0.7, 0.1, 0.7), (-0.7, 0, 0.7))
            self.arms(p, self.mixp(w, sprawl), 0, lerp(V(-B.shw - 0.08 * H, 0.15 * H, B.hip + 0.1 * H), V(-B.shw - 0.26 * H, 0.04 * H, B.shz + 0.06 * H), w), free=1 if w > 0.3 else 0)
            self.extra(p, t, "death")

    def all(self, attack="chop", walk=1.0, death=None, **kw):
        self.walk(walk); self.idle(); self.hit(); getattr(self, attack)(**kw); self.death(**(death or {}))
        return self
