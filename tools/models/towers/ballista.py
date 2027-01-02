"""Ballista towers: a heavy bolt thrower and its crew on a turning mount.

0 a timber platform on a stone footing with a wooden ballista. Its lone
  gunner yanks the lever, is thrown on his back, cranks and slams in a bolt.
1 a round stone tower with a steel armed ballista. A drilled soldier sights,
  hammers the release, skids, hauls a great wheel and rams a bolt home.
2 a square keep with a heavier, gilded ballista. A captain gives the order
  with his sword and tosses the next bolt to the loader at the windlass.
3 Dragonslayer: a dark keep fronted by a dragon skull, under a winged engine.
  The wings flare and two hunters haul a great bolt up out of a well.
4 Repeater: a round timber fort with gears and a three bow repeater. An
  engineer turns the crank once for each bolt and the magazines feed.
"""
from kit import *
from kit import scenery as sc
from kit.scenery import TAU, UP, polar, outward, facing, wall_frame, revolve, prism, rect, cbox, flatpoly, grime, shade_under, ramp3, over, col, hsh, planks, masonry, Courses, round_s, painted
from kit.tw_ballista import *


def base_kit(T, stone=STONE, oak=OAK, tone=0.5, seed=1):
    K = Kit(T, seed)
    K.def_("stone", sc.stone_painter(stone, edge=0.022), ao=0.8, post=[grime(0.35, 0.25)])
    K.def_("wood", wood(oak, tone), ao=0.7)
    K.def_("eng", wood(oak, tone, 0.08), ao=0.6, texel=1.25)
    K.def_("ash", wood(ASH, 0.55, 0.05), ao=0.4, texel=0.8)
    K.def_("iron", metal(IRON, 0.45, rust=0.2, lift=0.08), gloss=0.4, metal=0.35, ao=0.6, texel=1.1)
    K.def_("steel", metal(STEEL, 0.5, lift=0.1), gloss=0.55, metal=0.4, ao=0.5, texel=1.2)
    K.def_("gold", metal(GOLD, 0.5, lift=0.15), gloss=0.65, metal=0.45, ao=0.5, texel=1.2)
    K.def_("brass", metal(BRASS, 0.5, lift=0.12), gloss=0.6, metal=0.45, ao=0.5, texel=1.1)
    K.def_("head", headpaint(), gloss=0.6, metal=0.4, ao=0.3, texel=1.4)
    K.def_("fletch", vanepaint(), ao=0.3, texel=1.0)
    K.def_("rope", rope(), ao=0.5, texel=0.8)
    K.def_("dark", flat("#1a1418", "#2a2226"), ao=0.0, texel=0.3)
    return K


RIV = (0.0, 0.011, 0.07)
RIV1 = (0.0, 0.013, 0.0)


# ---------------------------------------------------------------- shared architecture
def timber_deck(K, hw, z, depth=0.12, fit="iron", post=0.11, straps=(-0.5, 0.5), lip=0.04, knob=0.035, pal=OAK, lean=False):
    """A square plank deck framed by heavy beams, corner posts and straps.
    hw is the half width to the outside of the frame, z the floor."""
    W, I = K["wood"], K[fit]
    bw = 0.1
    inner = hw - bw
    K.surf(lid(inner + 0.01, z), deckpaint(pal, 0.5, 0.085, 0, 3, rim=lambda t: inner - np.maximum(abs(t.x), abs(t.y)), shade=0.22), texel=0.9, ao=0.6)
    K.surf(lid(hw - 0.01, z - depth, up=False), lambda t: planks(t.x, t.y, t.p, 0.08, pal, 0.3), texel=0.3, ao=0.5)
    zc, hh = z + (lip - depth) / 2, depth + lip
    for i in range(4):
        with K.on(M=(0, 0, 90 * i)):
            c = hw - bw / 2
            bar(W, (-hw + post * 0.6, c, zc), (hw - post * 0.6, c, zc), bw, hh, bev=0.018, mode="top", caps=(False, False), k=(0.02, 0, 0, 2))
            # a moulding under the beam
            bar(W, (-hw + 0.03, hw - 0.015, z - depth - 0.005), (hw - 0.03, hw - 0.015, z - depth - 0.005), 0.07, 0.05, caps=(False, False), k=(-0.14,), hide=("-x", "+y") if lean else ("-x",), bev=0.0 if lean else 0.012, mode="top")
            for f in straps:
                x = f * hw
                bar(I, (x, hw - bw - 0.006, zc), (x, hw + 0.012, zc), 0.055, hh + 0.022, caps=(not lean, True), hide=("-y",), k=RIV)
            pc = V(hw - post / 2 + 0.015, hw - post / 2 + 0.015, 0)
            bar(W, pc + V(0, 0, z - depth - 0.02), pc + V(0, 0, z + lip + knob), post, post, up=(0, 1, 0), bev=0.02, caps=(False, True), k=(0.05,))
            stud_(I, pc + V(0, post / 2, zc), (0, 1, 0), 0.024)
            stud_(I, pc + V(post / 2, 0, zc), (1, 0, 0), 0.024)


def footing(K, hw, z0, h, n=4, depth=0.13, bev=0.024, tone=0.0, lean=0.0, mat="stone"):
    """A square course of big blocks, outer half width hw."""
    S = K[mat]
    rng = K.rng
    for i in range(4):
        with K.on(M=(0, 0, 90 * i)):
            # each side runs from its left corner up to the next side's first block
            x0, x1 = -hw, hw - depth
            cuts = np.linspace(x0, x1, n + 1)
            cuts[1:-1] += rng.uniform(-0.03, 0.03, n - 1)
            for a, b in zip(cuts, cuts[1:]):
                hh = h * rng.uniform(0.95, 1.05)
                o = rng.uniform(-0.006, 0.008)
                m = sc.wedge(b - a - 0.008, b - a - 0.008, depth, hh, bev, lean)
                S.add(m, None, ((a + b) / 2, hw - depth / 2 + o, z0), k=(tone + rng.uniform(-0.05, 0.05), 0))


def quoins(K, hw, z0, z1, n=3, L=0.17, d=0.025, tone=0.05, mat="stone", hw1=None):
    """Alternating long and short stones wrapping each corner of a square wall."""
    S = K[mat]
    h = (z1 - z0) / n
    for i in range(4):
        with K.on(M=(0, 0, 90 * i)):
            for j in range(n):
                a, b = (L, L * 0.62) if j % 2 == 0 else (L * 0.62, L)
                w = hw if hw1 is None else lerp(hw, hw1, (j + 0.5) / n)
                c = (w + d - a / 2, w + d - b / 2, z0 + h * (j + 0.5))
                S.add(cbox((a / 2, b / 2, h / 2 - 0.004), 0.016, ("-x", "-y", "-z"), edges=False), None, c, h=(a / 2, b / 2, h / 2), k=(tone, 0))


def proud(K, C, hw, spots, d=0.024, mat="stone"):
    """A few stones standing out of square walls: spots = [(side, x, z)]."""
    for side, x, z in spots:
        dd = outward(side * 90)
        X = np.cross(UP, dd)
        p = dd * hw + X * x + UP * z
        # snap to the painted course under that point
        s = (p[1] + 7.3) if abs(dd[0]) > 0.5 else (p[0] + (3.1 if dd[1] < 0 else 0))
        bx, by, w, h, r, r2 = C.at(np.array([s]), np.array([z]))
        off = -bx[0]
        shift = V(0, off, 0) if abs(dd[0]) > 0.5 else V(off, 0, 0)
        sc.tile(K[mat], p + shift - UP * by[0] - dd * 0.004, facing(dd), w[0] - 0.014, h[0] - 0.014, d, tone=0.05)


def door(K, o, M, w=0.2, h=0.32, frame_="stone", fit="iron", pal=OAK, thick=0.06, depth=0.05, cheap=False, n=5, jambs=2, rise=None):
    """An arched plank door in a frame of stones; o at its foot on the wall."""
    o = V(o)
    S = K[frame_]
    S.add(prism(sc.arch_pts(w + thick * 1.6, h + thick * 0.8, 6, rise), 0.12, 0.0, z0=-0.12), M, o, k=(-0.15, 0))
    sc.voussoirs(S, o, M, w, h, thick=thick, depth=depth, n=n, jambs=jambs, bev=0.012, cheap=cheap, rise=rise)

    def paint(t):
        q = (t.p - o) @ M
        c = planks(q[:, 0] + w / 8, q[:, 1], t.p, w / 4, pal, 0.42, seed=3)
        c = over(c, "#1a0e08", 1 - sstep(0.003, 0.008, np.abs(q[:, 0])))
        return c * (0.65 + 0.35 * sstep(0.0, 0.06, w / 2 - np.abs(q[:, 0])))[:, None]
    K.surf(flatpoly(sc.arch_pts(w + 0.01, h + 0.005, 6, rise), 0.012).xf(M, o), paint, texel=1.3, ao=0.6)
    for zz in (0.25, 0.62):
        K.put(fit, cbox((w / 2, 0.016, 0.007), 0.0, ("-z",)), M, o + M @ V(0, zz * h, 0.018), h=(w / 2, 0.016, 0.007), k=(0, 0.009, 0.06))
    stud_(K[fit], o + M @ V(w * 0.22, h * 0.44, 0.014), M[:, 2], 0.02)


def slit_(K, o, M, w=0.045, h=0.16, mat="stone"):
    o = V(o)
    K.put("dark", flatpoly(sc.arch_pts(w, h, 3), 0.006).xf(M, o - M[:, 1] * h / 2))
    sc.tile(K[mat], o + M @ V(0, -h / 2 - 0.015, 0), M, w + 0.08, 0.035, 0.03, tone=0.06, jit=0.002)
    sc.tile(K[mat], o + M @ V(0, h / 2 + 0.018, 0), M, w + 0.07, 0.04, 0.025, tone=0.06, jit=0.002)


def round_tiles(K, C, R, rad, z0, z1, n=8, skip=None, d=0.022, mat="stone"):
    """Up to n stones standing proud of a round wall, bent to its curve."""
    S = K[mat]
    bl = [b for b in C.blocks(z0, z1)]
    K.rng.shuffle(bl)
    done = 0
    for s_, z, w, h in bl:
        a = math.degrees(s_ / C.span * TAU)
        if skip and skip(a, z):
            continue
        r = rad(z)
        ww = w * (TAU * r / C.span) - 0.014
        m = prism(rect(ww, h - 0.014), d + 0.01, d, z0=-0.01, soft=0.6)
        g = sc.wrap(m, r, a, z=z)
        S.add(g, facing(outward(a)), polar(a, r, z), h=(ww / 2, h / 2, d), k=(0.05, 1), world=True)
        done += 1
        if done >= n:
            break


def merlons(K, hw, z, xs, w=0.1, h=0.1, d=0.08, mat="stone", corners=True, bev=0.016):
    """Crenellations around a square parapet whose outer face is at hw."""
    for i in range(4):
        with K.on(M=(0, 0, 90 * i)):
            for x in ([-hw + d / 2] if corners else []) + list(xs):
                ww = d if x == -hw + d / 2 else w
                blk(K[mat], (x, hw - d / 2, z + h / 2), (ww, d, h), bev=bev, hide=("-z",), cheap=True, k=(0.05, 0))


def giltpaint(t):
    return ramp3(GOLD, 0.5 + 0.25 * t.n[:, 2] + (noise(t.p, 20, 1) - 0.5) * 0.3)


# ---------------------------------------------------------------- turntable and machinery
ROPEC = ("#6a5434", "#c0a878")


def table(K, z, R, th=0.04, pal=OAK, rim="iron", n=16, bone="aim", tone=0.55, paint=None):
    """The round turntable the engine and its crew ride on. Returns its top."""
    top = z + th
    if paint:
        K.surf(sc.disc((0, 0, top), R - 0.02, n), paint, texel=0.8, ao=0.6, bone=bone, gloss=0.3, metal=0.3)
    else:
        K.surf(sc.disc((0, 0, top), R - 0.02, n), deckpaint(pal, tone, 0.075, 90, 9, 0.5, rim=lambda t: R - 0.02 - np.hypot(t.x, t.y)), texel=0.8, ao=0.6, bone=bone)
    with K.on(bone):
        K.put(rim, revolve([(R, z + 0.004), (R, top - 0.006), (R - 0.015, top + 0.008), (R - 0.04, top - 0.004)], n, hard=40), k=(0, 0, 0, 1))
    return top


def yoke(K, E, yx, s=1.0, body="eng", fit="iron", boss="iron", foot=0.2, parent="aim", deep=0.15):
    """A braced post under the trunnion ending in a U shaped yoke."""
    W, I = K[body], K[fit]
    g, pz = E.g, E.pz
    top = max(pz - deep * s, g + 0.08)
    with E.frame(parent):
        for i in range(4):
            with K.on(M=(0, 0, 45 + 90 * i)):
                L = foot * s
                side_plate(W, [(0.03, g), (L, g), (L, g + 0.04 * s), (L - 0.04 * s, g + 0.07 * s), (0.03, g + 0.08 * s)], 0, 0.085 * s)
                if top - g > 0.14:
                    bar(W, (0, L * 0.8, g + 0.05 * s), (0, 0.05 * s, top), 0.06 * s, 0.055 * s, up=(0, 1, 1), caps=(False, False), k=(-0.06,), hide=("-y",))
        pw = 0.15 * s
        bar(W, (0, 0, g), (0, 0, top + 0.02), pw, pw, up=(0, 1, 0), bev=0.025, caps=(False, False), taper=0.9)
        bar(I, (0, 0, top - 0.06 * s), (0, 0, top - 0.015 * s), pw + 0.01, pw + 0.01, up=(0, 1, 0), caps=(False, False), k=RIV1)
        yo, yi = yx + 0.03 * s, yx - 0.028 * s
        zb = top - 0.01
        U = [(-yo, pz + 0.02 * s), (-yo, zb + 0.05 * s), (-yo + 0.06 * s, zb), (yo - 0.06 * s, zb), (yo, zb + 0.05 * s), (yo, pz + 0.02 * s),
             (yx, pz + 0.06 * s), (yi, pz + 0.03 * s), (yi, zb + 0.065 * s), (-yi, zb + 0.065 * s), (-yi, pz + 0.03 * s), (-yx, pz + 0.06 * s)]
        plate_(W, U, (0, 0, 0), (-1, 0, 0), (0, 0, 1), 0.11 * s, back_=True, z0=-0.055 * s, k=(0.02,))
        with K.on(sym=True):
            turned(K[boss], (yo - 0.004, 0, pz), (1, 0, 0), [(0.052 * s, 0), (0.052 * s, 0.016), (0.03 * s, 0.024), (0, 0.046)], 7)


class Windlass:
    """A drum on two posts standing on the turntable, its axle along
    `axis`, with a crank handle at either or both ends."""

    def __init__(self, K, c, floor, axis=(1, 0, 0), half=0.09, r=0.045, arm=0.075, sides=(1,), name="crank", parent="aim",
                 body="eng", fit="iron", wheel_=None, phase=40.0, grip=0.07, spread=0.07, drum="rope", handles=True):
        self.T, self.c, self.name = K.T, V(c), name
        self.ax = norm(axis)
        self.f = norm(np.cross(UP, self.ax))      # horizontal, across the axle
        self.arm, self.half, self.grip, self.r = arm, half, grip, r
        self.phase = phase
        self.sides = sides
        K.T.bone(name, parent, self.c, self.c + self.ax * 0.1)
        W, I = K[body], K[fit]
        c = self.c
        with K.on(parent):
            for sg in (-1, 1):
                q = c + self.ax * sg * (half + 0.025)
                fl = V(q[0], q[1], floor)
                for d in (-1, 1):
                    bar(W, fl + self.f * d * spread, q + UP * 0.03, 0.045, 0.04, up=self.ax, caps=(False, True), k=(-0.05,))
        with K.on(name):
            cyl_(K[drum], c - self.ax * half, c + self.ax * half, r, n=7, caps=(False, False))
            cyl_(I, c - self.ax * (half + 0.07), c + self.ax * (half + 0.07), 0.016, n=4, caps=(True, True))
            for sg in (-1, 1):
                turned(I, c + self.ax * sg * (half - 0.01), self.ax * sg, [(r * 1.35, 0), (r * 1.35, 0.018), (0.02, 0.02)], 6)
            for i, sg in enumerate(sides):
                e = c + self.ax * sg * (half + 0.065)
                d = self.dir(0, i)
                if wheel_:
                    wheel_(K, e, self.ax * sg)
                if handles:
                    bar(I, e - d * 0.02, e + d * (arm + 0.015), 0.032, 0.024, up=self.ax)
                    h0 = e + d * arm
                    cyl_(K["ash"], h0, h0 + self.ax * sg * (grip + 0.04), 0.02, n=5, caps=(False, True))

    def dir(self, deg, i=0):
        a = math.radians(self.phase + 180 * i)
        d = self.f * math.cos(a) + UP * math.sin(a)
        return axis_angle(self.ax, deg) @ d

    def handle(self, deg, i=0):
        sg = self.sides[i]
        return self.c + self.ax * sg * (self.half + 0.065 + self.grip) + self.dir(deg, i) * self.arm

    def turn(self, p, deg):
        p.turn(self.name, self.ax, deg)

    def work(self, G, deg, i=0, frm=None, dist=0.15, off=0.0, amp=1.0, both=True, **kw):
        """The pose of a crew member working handle i, standing on the
        side `frm` of it and rocking with each turn."""
        sg = self.sides[i]
        out = self.ax * sg
        frm = out if frm is None else norm(V(frm[0], frm[1], 0))
        c = self.handle(0, i) - self.dir(0, i) * self.arm
        hd = self.handle(deg, i)
        d = self.dir(deg, i)
        o = G.by(c, frm, dist, off)
        r = G.right(o["turn"])
        o.update(lean=14 + 10 * amp * (d @ -frm) - 6 * amp * d[2], side=8 * amp * (d @ r), crouch=0.012 * amp * (1 - d[2]), nod=8)
        if both:
            o.update(gR=hd + r * 0.025, gL=hd - r * 0.025)
        else:
            o["gR" if (hd - G.loc(o, (0, 0, 0))) @ r > 0 else "gL"] = hd
        o.update(kw)
        return o


class Lever:
    """A firing lever on the turntable, pivoting about `axis`."""

    def __init__(self, K, c, floor, L=0.2, axis=(1, 0, 0), lean=-15, name="lever", parent="aim", fit="iron", knob="brass"):
        self.c, self.ax, self.L, self.name = V(c), norm(axis), L, name
        self.d0 = axis_angle(self.ax, lean) @ UP
        K.T.bone(name, parent, self.c, self.c + self.d0 * L)
        with K.on(parent):
            bar(K["eng"], (c[0], c[1], floor), self.c + UP * 0.02, 0.06, 0.06, up=self.ax, caps=(False, True), k=(-0.08,))
        with K.on(name):
            bar(K[fit], self.c - self.d0 * 0.02, self.c + self.d0 * L, 0.026, 0.026, up=self.ax, caps=(False, False))
            knob_(K[knob], self.c + self.d0 * L, 0.034, 5)

    def tip(self, deg):
        return self.c + axis_angle(self.ax, deg) @ self.d0 * self.L

    def pull(self, p, deg):
        p.turn(self.name, self.ax, deg)


def quiver(K, c, n=3, L=0.42, r=0.07, h=0.16, lean=(0, 0), parent="aim", body="eng", fit="iron", s=1.0):
    """A tub of spare bolts standing points up."""
    c = V(c)
    with K.on(parent):
        turned(K[body], c, UP, [(r * 0.85, 0), (r, h), (r * 0.8, h)], 8, k=(0, 1), flat_=True)
        turned(K[fit], c, UP, [(r * 0.97, h * 0.62), (r * 1.04, h * 0.8)], 8)
        K.put("dark", sc.disc(c + UP * (h - 0.02), r * 0.85, 8))
        for i in range(n):
            a = i * TAU / n + 0.5
            o = V(math.cos(a), math.sin(a), 0) * r * 0.45
            d = norm(V(lean[0], lean[1], 1) + o * 2.5)
            b = c + o + UP * (h - 0.05)
            ln = (L - h) * (0.85 + 0.15 * ((i * 7) % 3) / 2)
            cyl_(K["steel"], b, b + d * ln, 0.016 * s, n=4, caps=(False, False))
            K.put("head", cheaphead(b + d * (ln - 0.01), 0.14 * s, 0.048 * s, 0.024 * s, d, norm(np.cross(d, (0.3, 1, 0)))))
    return c + UP * (L - 0.1)


def stock(K, E, s, sw, sh, y0, y1, by, ny, body="eng", fit="iron", rail=None, cap="brass", cheek=None, bands=(0.1,)):
    """The grooved stock with its bindings, head cheeks and catch."""
    W, I = K[body], K[fit]
    zt = sh / 2
    hw_ = sw / 2 + 0.07 * s
    yx = E.yx
    with E.frame("stock"):
        py = -E.shift
        cyl_(K["iron"], (-yx, py, E.pz), (yx, py, E.pz), 0.035 * s, n=6, caps=(False, False))
        gw, gd = 0.064 * s, 0.035 * s
        cw = (sw - gw) / 2
        bar(W, (0, y0, -gd / 2), (0, y1, -gd / 2), sw, sh - gd, bev=0.02, k=(0.0, 0, 0, 2))
        K.put("dark", flatpoly(rect(gw, y1 - y0 - 0.01), zt - gd + 0.003).xf(None, (0, (y0 + y1) / 2, 0)))
        with K.on(sym=True):
            bar(K[rail or body], (gw / 2 + cw / 2, y0, zt - gd / 2 - 0.004), (gw / 2 + cw / 2, y1, zt - gd / 2 - 0.004), cw, gd + 0.008, bev=0.012, mode="top", hide=("-y",), k=(0.05,))
            side_plate(I, [(ny - 0.09 * s, zt - 0.05), (ny + 0.03 * s, zt - 0.05), (ny + 0.01 * s, zt + 0.03 * s), (ny - 0.03 * s, zt + 0.055 * s), (ny - 0.08 * s, zt + 0.055 * s)],
                       sw / 2 - 0.005, 0.03, k=RIV1)
        for yy, ln, cc in [(y0 + 0.035 * s, 0.08, (True, False)), (y1 - 0.035 * s, 0.08, (False, True))] + [(b * s, 0.05, (False, False)) for b in bands]:
            bar(I, (0, yy - ln * s / 2, -0.01), (0, yy + ln * s / 2, -0.01), sw + 0.026, sh, caps=cc, k=RIV)
        bar(K[cheek or body], (-hw_, by, -0.035 * s), (hw_, by, -0.035 * s), 0.14 * s, sh, bev=0.02, caps=(False, False), k=(-0.04,))
        with K.on(sym=True):
            cx = hw_ - 0.04 * s
            bar(K[cheek or body], (cx, by, -sh / 2 - 0.05 * s), (cx, by, zt + 0.075 * s), 0.1 * s, 0.16 * s, up=(0, 1, 0), bev=0.02, k=(-0.02,))
            if not cheek:
                for zz in (-sh / 2 - 0.02 * s, zt + 0.05 * s):
                    bar(I, (cx, by, zz - 0.02 * s), (cx, by, zz + 0.02 * s), 0.118 * s, 0.178 * s, up=(0, 1, 0), caps=(False, False), k=RIV)
                stud_(K[cap], (cx, by, zt + 0.075 * s), UP, 0.035 * s)
    E.d = dict(s=s, sw=sw, sh=sh, y0=y0, y1=y1, zt=zt, by=by, ny=ny, bz=zt + 0.014 * s, hw=hw_, cx=hw_ - 0.04 * s)
    return E.d


def prod(K, E, span, limb="eng", cap="brass", band="iron", lw=0.095, lh=0.11, depth=0.37, swing=24, k=None, n=8, tips=True, pre="", sweep_=0.04):
    """The bow across the head of the stock, with capped tips and strings."""
    D = E.d
    s, by, bz, ny, rx = D["s"], D["by"], D["bz"], D["ny"], D["hw"]
    path = [(rx - 0.04, by, bz), (rx + (span - rx) * 0.36, by + sweep_ * s, bz), (rx + (span - rx) * 0.74, by - depth * 0.14 * s, bz),
            (span, by - depth * 0.6 * s, bz), (span * 0.95, by - depth * s, bz)]
    E.bow(path, ny, swing=swing, slack=0.04 * s, pre=pre)
    lw, lh = lw * s, lh * s
    D["lw"], D["lh"] = lw, lh
    E.limbs(limb, [lw * 1.15, lw * 1.05, lw * 0.8], [lh * 1.1, lh, lh * 0.85], n=n, k=k if k is not None else ((0.04,) if limb == "eng" else (0.0, 0, 0, 1)))
    if band:
        with E.frame(E.a1 + ".R", sym=True):
            q, d = E.on_limb(0.3)
            bar(K[band], q - d * 0.024 * s, q + d * 0.024 * s, lw * 1.3, lh * 1.25, caps=(False, False))
    if tips:
        with E.frame(E.tipbone(), sym=True):
            q, d = E.on_limb(0.9)
            bar(K[cap], q - d * 0.06 * s, q + d * 0.075 * s, lw * 1.3, lh * 1.25, bev=0.015, k=RIV1)
            out = norm(V(-d[1], d[0], 0))
            spike_(K[cap], q + out * lw * 0.6, q + out * (lw * 0.6 + 0.09 * s) - d * 0.01, 0.04 * s)
    q, d = E.on_limb(0.93)
    E.strings(0.014 * s, at=q)
    with E.frame(E.nk):
        blk(K[band or cap], (0, ny - 0.012, bz), (0.08 * s, 0.06 * s, 0.06 * s), bev=0.01, cheap=True, hide=("-z",))
    return E


def load_bolt(K, E, over_=0.3, r=0.025, head=0.27, hw=0.1, name="bolt", spare=True, deco=None, vl=0.2, **kw):
    """The loaded bolt, and its twin that the crew carries (hidden at rest
    on the turntable, so that it stays in their hands at any tilt)."""
    D = E.d; s = D["s"]
    b0, b1, z = D["ny"] + 0.01, D["y1"] + over_ * s, D["bz"]
    c = V(0, (b0 + b1) / 2, z)
    E.blen = b1 - b0
    E.bc = E.w(c)
    for nm, par in ((name, "stock"), ("spare", "aim")):
        if nm == "spare" and not spare:
            continue
        E.bone(nm, par, c)
        with E.frame(nm):
            bolt(K, b0, b1, z, r=r * s, head=head * s, hw=hw * s, vl=vl * s, **kw)
            if deco:
                deco(b0, b1, z)
    if spare:
        K.T.add_move(lambda p, t: p.scale("spare", TINY))
    return b0, b1, z


def spokes(R, n=4, rim="eng", arm="eng", hub="iron", w=0.028, handles=False, seg_=10):
    """A spoked wheel for a Windlass end."""
    def f(K, e, ax):
        M = frame(ax, UP)
        # wheel() lies in the yz plane about +x
        with K.on(M=np.stack([ax, M[:, 0], M[:, 1]], 1), o=e):
            wheel(K, (0.0001, 0, 0), R, n, rim=rim, arm=arm, hub=hub, w=w, handles=handles, n=seg_)
    return f


def haul_rope(K, E, src, src_bone="aim", r=0.012):
    """Rope from a windlass up under the tail of the stock and on to the nock."""
    D = E.d
    m = cordmat(*ROPEC)
    tail = E.w((0, D["y0"] + 0.03, -D["sh"] / 2))
    cord(K.T, src, tail, src_bone, "stock", r, m)
    cord(K.T, E.w((0, D["y0"] + 0.04, D["zt"] - 0.01)), E.w((0, D["ny"], D["bz"] - 0.01)), "stock", E.nk, r * 0.9, m)
    with E.frame("stock"):
        cyl_(K["iron"], (-0.04, D["y0"] + 0.03, -D["sh"] / 2 - 0.01), (0.04, D["y0"] + 0.03, -D["sh"] / 2 - 0.01), 0.035, n=6, caps=(True, True))


def recoil(p, S, t, kick=0.14, rise=10.0, rec=0.45, pre=0.0, roll=0.0, extra_y=0.0, extra_p=0.0):
    """The stock's blow and settle. Returns (kick, wobble)."""
    k = kickf(t, S.hit, 0.06, rec)
    w = ringf(t, S.hit + 0.08, 3.0, 5.0, S.hit + 0.06 + rec + 0.3)
    p.move("stock", 0, -kick * k + 0.02 * pre + extra_y, 0.012 * k)
    p.rot("stock", pitch=-rise * k + 3 * pre + 2.5 * w + extra_p, roll=roll * w + 1.2 * w)
    return k, w


def bowdraw(E, p, S, t, c0, c1, pulls=4, strain=0.0, hold=0.35, amp=0.18):
    """Strain, loose, ring and be cranked home. Returns crank progress."""
    back_ = ratchet(lin(t, c0, c1), pulls, hold) if pulls else seg(t, c0, c1)
    u = -strain + S.loosed(t) * (1 - back_)
    rg = ringf(t, S.hit + S.fr, 9.0, 8.0, c0 + 0.05)
    E.draw(p, u + amp * rg, 0.012 * rg)
    return back_, u


def path_at(t, ks, last="f"):
    """Position and direction along keys (time, pos, dir[, how[, arc]])."""
    ks = [(k[0], V(k[1]), norm(k[2]), k[3] if len(k) > 3 else "e", k[4] if len(k) > 4 else 0.0) for k in ks]
    if t <= ks[0][0]:
        return ks[0][1], ks[0][2]
    for i, ((a0, p0, d0, _, _), (a1, p1, d1, how, arc)) in enumerate(zip(ks, ks[1:])):
        if t <= a1:
            if i == len(ks) - 2 and how == "e":
                how = last
            w = track(t, (a0, 0.0), (a1, 1.0, how))
            pos = lerp(p0, p1, w) + UP * hopf(lin(t, a0, a1), arc)
            return pos, norm(lerp(d0, d1, min(1, max(0, w))) + 1e-6)
    return ks[-1][1], ks[-1][2]


class Carry:
    """The life of the bolt through a shot: it rides the string, is gone,
    comes back in the crew's hands at the first key and lands home at
    t_home. Keys are (time, centre, direction[, how[, arc]])."""

    def __init__(self, E, S, ks, t_home, swap=0.1, grow=0.08, settle=0.03, how="f", arc=0.0):
        self.E, self.S = E, S
        fr = lambda x: round(x * 24) / 24
        self.t0, self.t1 = fr(ks[0][0]), fr(t_home)
        self.ts = fr(t_home - swap)
        self.ks = list(ks) + [(self.t1, E.bc, (0, 1, 0), how, arc)]
        self.grow, self.settle = grow, settle

    def at(self, t):
        return path_at(t, self.ks)

    def grips(self, G, o, t, spread=0.07, a=0.0, off=(0, 0, 0), lo=-0.45, hi=0.25):
        """Both hands of a posed figure on the stretch of shaft nearest
        its shoulders, kept `spread` apart either side of the middle."""
        pos, d = self.at(t)
        pos = pos + V(off)
        L = self.E.blen
        sh = {s: G.shoulder(o, s) for s in "RL"}
        at = {s: float((sh[s] - pos) @ d) for s in "RL"}
        m = float(np.clip((at["R"] + at["L"]) / 2 + a, L * lo + spread, L * hi - spread))
        k = 1 if at["R"] >= at["L"] else -1
        return dict(o, gR=pos + d * (m + k * spread), gL=pos + d * (m - k * spread))

    def pose(self, p, t, u):
        E, S = self.E, self.S
        if not S.gone(t):
            p.move("bolt", 0, E.travel(u), 0)
            return
        f = S.fr
        pos, d = self.at(t)
        R = along_y(d)
        if t < self.ts - 0.5 * f:
            p.scale("bolt", TINY)
            if t > self.ts - 3 * f:
                carry(p, "bolt", pos, R)
        elif t < self.t1 - 0.5 * f:
            carry(p, "bolt", pos, R)
        else:
            p.move("bolt", 0, 0, self.settle * abs(ringf(t, self.t1, 4, 14, S.end)))
        if self.t0 - 3 * f < t < self.ts + 3 * f:
            carry(p, "spare", pos, R)
            if self.t0 - 0.5 * f < t < self.ts + 0.5 * f:
                p.scale("spare", 1.0 if self.grow <= 0 else max(TINY, 0.5 + 0.5 * snap(t, self.t0, self.t0 + self.grow, 2)))


class Held:
    """A prop in a crew member's fist, on a bone of its own so that it can
    be aimed freely. Model it about the origin with its length along +y.
    Poses aim it with `pd` (in the figure's upright frame) and tuck it at
    the hip with `stow`."""

    def __init__(self, G, build, s="R", name="prop", rest=(0, 1, 0.3)):
        self.G, self.s, self.name = G, s, name
        self.o = G.w(G.fist(s))
        G.T.bone(name, "aim", self.o, self.o + V(0, 0.1, 0))
        with G.K.on(name, o=self.o):
            build(G.K)
        self.rest = V(rest)
        G.held = self

    def pose(self, p, d=None, stow=0.0):
        G = self.G
        i = p.i(G.b["legs"])
        M = p.R[i] @ G.R
        up = M @ V(0.25, -0.6, 1)
        pos, R = G.hand(p, self.s), along_y(M @ norm(self.rest if d is None else d), up)
        if stow > 0:
            w = min(1.0, stow)
            sg = -1 if self.s == "R" else 1
            pos = lerp(pos, G.point(p, (sg * 0.1, 0.06, 0.2)), w)
            R = slerp_(R, along_y(M @ norm(V(sg * 0.15, -0.8, -0.6)), up), w)
        carry(p, self.name, pos, R)
        p.scale(self.name, p.S[i])


def rack(K, c, d=(0, 1, 0), n=3, L=0.5, h=0.14, gap=0.07, parent="aim", body="eng", fit="iron", s=1.0, shaft="steel"):
    """Spare bolts lying side by side on two trestles. Returns the top."""
    c, d = V(c), norm(V(d[0], d[1], 0))
    X = np.cross(d, UP)
    w = gap * n
    with K.on(parent):
        for e in (-1, 1):
            m = c + d * e * L * 0.28
            bar(K[body], m - X * (w / 2 + 0.03) + UP * h, m + X * (w / 2 + 0.03) + UP * h, 0.045, 0.04)
            for sg in (-1, 1):
                bar(K[body], m + X * sg * (w / 2 + 0.01), m + X * sg * (w / 2 + 0.01) + UP * (h + 0.07), 0.04, 0.04, up=d, caps=(False, True), k=(-0.06,))
        for i in range(n):
            o = c + X * (i - (n - 1) / 2) * gap + UP * (h + 0.04)
            cyl_(K[shaft], o - d * L / 2, o + d * (L / 2 - 0.1), 0.018 * s, n=4, caps=(True, False))
            K.put("head", cheaphead(o + d * (L / 2 - 0.12), 0.16 * s, 0.048 * s, 0.026 * s, d, X))
            G = Faces()
            q = o - d * (L / 2 - 0.03)
            G.poly([q, q + UP * 0.05, q + d * 0.06 + UP * 0.05, q + d * 0.12], None, [(0, 0), (1, 0), (1, 0.5), (0, 1)])
            K.put("fletch", G.mesh())
    return c + UP * (h + 0.06)


def mount(K, deck, lift, y=0.12, R=0.45, drop=0.04, back_=0.0, lo=-20, hi=35, **kw):
    """Engine rig and the turntable under it. `lift` is the height of the
    trunnion over the turntable. Returns (engine, floor)."""
    E = Engine(K, deck, lift + 0.04, y=y, lo=lo, hi=hi, drop=drop, back_=back_)
    F = table(K, deck, R, **kw)
    E.g = F - E.o[2]
    E.F = F
    return E, F


def muzzle(E, ahead=0.12, size=1.0):
    E.T.fx("muzzle", E.w((0, E.d["y1"] + ahead, E.d["bz"])), size=size, bone="stock")


def steps(t, a, b, n=2, h=0.03):
    """Little hops for a scurry between a and b."""
    if t <= a or t >= b:
        return 0.0
    return h * abs(math.sin(math.pi * n * (t - a) / (b - a)))


def plunger(K, c, h=0.2, name="lever", parent="aim", fit="iron", knob="brass", body="eng"):
    """A release post whose head is hammered down."""
    c = V(c)
    K.T.bone(name, parent, c + UP * h, c + UP * (h + 0.08))
    with K.on(parent):
        bar(K[body], c, c + UP * (h - 0.04), 0.08, 0.08, up=(0, 1, 0), caps=(False, True), bev=0.012, k=(-0.06,))
        bar(K[fit], c + UP * (h - 0.08), c + UP * (h - 0.05), 0.095, 0.095, up=(0, 1, 0), caps=(False, False), k=RIV1)
    with K.on(name):
        cyl_(K[fit], c + UP * (h - 0.08), c + UP * (h + 0.03), 0.018, n=5, caps=(False, False))
        turned(K[knob], c + UP * (h + 0.02), UP, [(0.02, 0), (0.05, 0.01), (0.05, 0.035), (0.03, 0.05), (0, 0.05)], 8)
    return c + UP * (h + 0.07)


def sword(K, L=0.36):
    bar(K["steel"], (0, 0.05, 0), (0, L, 0), 0.06, 0.018, taper=(0.6, 1), caps=(False, False), k=(0.15, 0, 0, 1))
    spike_(K["steel"], (0, L, 0), (0, L + 0.07, 0), 0.026, 4, ph=0, flat_=0.5, side=(1, 0, 0))
    bar(K["gold"], (-0.06, 0.05, 0), (0.06, 0.05, 0), 0.025, 0.025)
    bar(K["eng"], (0, -0.05, 0), (0, 0.05, 0), 0.022, 0.022, caps=(False, False))
    knob_(K["gold"], (0, -0.055, 0), 0.02, 4)
# ---------------------------------------------------------------- level 0
def level0():
    T = Ballista("ballista-0")
    K = base_kit(T, seed=3)
    DECK = 0.46
    footing(K, 0.50, 0.0, 0.11, 4, 0.14)
    K.surf(lid(0.40, 0.09), lambda t: col("#5a5048", len(t.x)), texel=0.2)
    C = courses(0.1, 0.18, 4, z0=0.10)
    hw = 0.42
    K.surf(shell([(hw + 0.015, 0.08), (hw, 0.38)]), wallpaint(C), [grime(0.3, 0.2), shade_under(0.36, 0.12, 0.3)], ao=0.6)
    quoins(K, hw + 0.005, 0.11, 0.35, 2, 0.17)
    proud(K, C, hw + 0.006, [(1, 0.08, 0.25), (1, -0.14, 0.16), (2, -0.22, 0.25), (3, 0.1, 0.25), (3, -0.1, 0.16), (0, 0.24, 0.16)])
    timber_deck(K, 0.50, DECK, 0.11, lip=0.03, knob=0.03)
    for i in range(4):
        with K.on(M=(0, 0, 90 * i)):
            for x in ((-0.28, 0.28) if i % 2 == 0 else (-0.22, 0.0, 0.22)):
                bar(K["wood"], (x, hw - 0.01, 0.22), (x, hw + 0.07, DECK - 0.11), 0.065, 0.055, up=(0, 1, 0), caps=(False, False), k=(-0.08,))
    hang(K, (0, 0.545, DECK + 0.0), (0, 1, 0), 0.30, 0.36, None, rod="gold", reach=0.05, amp=1.6)
    hang(K, (0, -0.545, DECK + 0.0), (0, -1, 0), 0.26, 0.32, None, rod="gold", reach=0.05, texel=1.1, amp=1.6)

    # ---- engine, set forward to leave the crew room behind it
    s = 0.95
    E, F = mount(K, DECK, 0.30, y=0.13, R=0.45, drop=0.04)
    sw, sh = 0.18 * s, 0.145 * s
    E.yx = sw / 2 + 0.04
    yoke(K, E, E.yx, s, foot=0.16, deep=0.13)
    stock(K, E, s, sw, sh, -0.30 * s, 0.50 * s, 0.36 * s, -0.16 * s)
    prod(K, E, 0.57 * s, depth=0.32)
    with E.frame("arm2.R", sym=True):
        q, d = E.on_limb(0.62)
        cyl_(K["rope"], q - d * 0.035, q + d * 0.035, E.d["lw"] * 0.68, n=6, caps=(False, False))
    load_bolt(K, E, 0.26, collar="iron", barbs=0.5)
    muzzle(E)

    Wl = Windlass(K, (-0.13, -0.27, F + 0.19), F, (0, 1, 0), half=0.055, arm=0.09, sides=(-1,), grip=0.05, spread=0.06, wheel_=spokes(0.1, 4, "eng", "eng", "iron", 0.026, seg_=8))
    haul_rope(K, E, Wl.c + UP * 0.04)
    Lv = Lever(K, (0.17, -0.06, F + 0.08), F, 0.18, axis=(1, 0, 0), lean=-25)
    Qv = quiver(K, (0.36, 0.0, F), 3, 0.38, lean=(0.3, 0.1), r=0.06)

    # ---- the lone gunner, a farmhand in a leather cap
    G = Crew(K, "gun", (0.22, -0.24, F), face=15, h=0.5, look=dict(coat="#c0341f", trim="#e8b040", hat="cap", hatc="#c89a50", hair="#8a4a1a", sleeve="#e0d0a8", legs="#5a4a3a", scowl=0.0))

    def fidget(a, t, e):
        # scratches his head now and then
        k = bump(t, 0.45, 0.6, 0.9)
        if k > 0:
            a = mixpose(G, a, P_(G.base, R=(-0.2, 0.1 + 0.3 * wave(t, 0, 12), 1), tilt=10, nod=8), k)
        return a
    G.idle(0.1, fn=fidget, lean=4, gL=Lv.tip(0), R=(0.6, -0.1, -0.8))

    S = Shot(T, 2.0, 0.42)
    h = S.hit
    S.cue("draw", 0.06)
    c0, c1 = S.cue("crank", 0.92), 1.30
    t_show, t_home = 1.42, S.cue("load", 1.71)
    work = lambda deg: Wl.work(G, deg, frm=(1, 0.2), dist=0.16, off=0.0, amp=1.4)
    grab = G.by(Qv, (-0.5, -1), 0.17, lean=14, gR=Qv - UP * 0.06, gL=Qv - UP * 0.14, nod=-4)
    heave = G.spot(0.2, -0.2, d=(-0.8, 0.8), lean=-8, nod=-18, hop=0.06)
    slam = G.spot(0.17, -0.14, d=(-0.7, 1), lean=30, nod=12, crouch=0.02)
    B = Carry(E, S, [(t_show, Qv + V(0.06, 0.02, 0.1), (0.3, 0.15, 1)),
                     (1.50, Qv + V(-0.06, -0.06, 0.3), (0.0, 0.8, 0.7), "q"),
                     (1.62, E.bc + V(0.1, -0.26, 0.12), (-0.1, 1, 0.12), "e")], t_home, swap=0.08)

    def fire(p, t):
        pre = seg(t, 0.0, h - 0.1) * (1 - S.loosed(t))
        trem = math.sin(t * 70) * pre
        cr, u = bowdraw(E, p, S, t, c0, c1, 3, strain=0.14 * pre + 0.015 * trem)
        land = ringf(t, t_home, 5, 12, S.end)
        recoil(p, S, t, 0.14, 14, 0.4, pre, roll=4, extra_p=3 * land)
        deg = 720 * cr
        Wl.turn(p, deg)
        pull = -12 * pre + 60 * snap(t, h - 0.1, h + 0.02) * (1 - seg(t, c0, c1))
        Lv.pull(p, pull)
        tip = Lv.tip(pull)
        B.pose(p, t, u)

        brace = dict(lean=26 + 2 * trem, nod=-8, gL=tip, gR=tip, crouch=0.04, move=(-0.02, 0.0, 0))
        yank = dict(lean=-14, nod=-10, gL=tip, gR=tip, move=(0, -0.03, 0))
        fl = math.sin(t * 30)
        thrown = dict(move=(-0.04, -0.08, 0), tip=-30, lean=-15, nod=-20, R=(0.8, 0.3 + 0.5 * fl, 0.8), L=(0.8, 0.3 - 0.5 * fl, 0.8), turn=-10)
        sat = dict(move=(-0.06, -0.1, -0.02), tip=-62, lean=38, nod=10, R=(0.9, 0.3, -0.4), L=(0.9, 0.3, -0.4), turn=-10)
        daze = P_(sat, look=35 * math.sin((t - h) * 40), tilt=12 * math.sin((t - h) * 40))
        play(G, p, t, (0, None), (h - 0.16, brace), (h - 0.08, brace), (h + 0.02, yank, "f"), (h + 0.14, thrown, "s"), (h + 0.27, sat, "f"), (h + 0.40, daze),
             (c0, work(deg), "q"), (c1, work(deg)), (t_show, grab), (1.50, B.grips(G, P_(grab, lean=-10, nod=-15, hop=0.03), t), "q"),
             (1.62, B.grips(G, heave, t)), (t_home, B.grips(G, slam, t), "f"), (S.end, None),
             hop=hopf(lin(t, h + 0.02, h + 0.27), 0.12) + hopf(lin(t, h + 0.40, c0), 0.07) + steps(t, c1, t_show, 2) + steps(t, t_home, S.end, 1))
    S.done(fire)
    flourish(E, K.flags, [G])
    K.emit()
    return T.done(idle=3.5, cuts=[0.11, 0.33, DECK + 0.15], split=3, style="wood")


# ---------------------------------------------------------------- level 1
def level1():
    T = Ballista("ballista-1")
    K = base_kit(T, seed=5)
    St = K["stone"]
    DECK = 0.74
    O = (0, 0)
    Z1 = DECK - 0.14
    rad = lambda z: float(np.interp(z, [0.1, 0.3, Z1], [0.55, 0.5, 0.49]))
    R = 0.5
    C = Courses(TAU * R, 0.11, 0.21, seed=7, z0=0.13)
    wall = lambda t: masonry(C, round_s(t, O, R), t.z, t.p, STONE, gap=0.007, bev=0.022)
    post = [grime(0.35, 0.25), shade_under(Z1, 0.2, 0.35)]
    CUT = 0.36
    K.surf(revolve([(rad(z), z) for z in (0.08, 0.2, 0.28, CUT)], 20), wall, post, ao=0.7)
    K.surf(revolve([(rad(CUT), CUT + 0.0006), (rad(Z1), Z1 + 0.01)], 20), wall, post, ao=0.7)
    sc.course(St, O, 0.62, 0.0, 0.14, 13, depth=0.15, bev=0.03, a0=6, jit=0.008, lean=0.025, gap=0.012)

    flags = [0, 90, 180, 270]
    slits = [45, 135, 225, 315]
    for a in slits:
        slit_(K, polar(a, rad(0.40) - 0.006, 0.40), facing(outward(a)))
    busy = lambda a, z: any(abs(sc.adiff(a, f)) < 27 and z > 0.2 for f in flags) or any(abs(sc.adiff(a, f)) < 18 and abs(z - 0.40) < 0.17 for f in slits)
    round_tiles(K, C, R, rad, 0.2, Z1 - 0.03, 10, busy)

    # corbels and a broad, low parapet
    PR, PZ, PT = 0.60, Z1, DECK + 0.03
    for i in range(12):
        a = i * 30 + 15
        if any(abs(sc.adiff(a, f)) < 16 for f in flags):
            continue
        sc.corbel(St, polar(a, 0.485, PZ + 0.005), facing(outward(a)), w=0.08, h=0.12, d=0.1, steps=1)
    C3 = Courses(TAU * PR, 0.085, 0.18, seed=12, z0=PZ)
    K.surf(revolve([(0.485, PZ), (PR - 0.015, PZ), (PR, PZ + 0.015), (PR, PT - 0.012), (PR - 0.012, PT), (PR - 0.08, PT), (PR - 0.08, DECK - 0.01)], 20, hard=50),
           sc.parapet_paint(C3, O, PR, STONE, gap=0.006, bev=0.016), ao=0.8)
    sc.course(St, O, PR + 0.005, PT - 0.005, 0.065, 12, depth=0.085, bev=0.02, a0=15, jit=0.003, vary=0.0, hv=0.05, fill=0.6, back=True, tone=0.05)
    K.surf(sc.disc((0, 0, DECK), PR - 0.075, 16), deckpaint(OAK, 0.45, 0.085, 20, 5, rim=lambda t: PR - 0.075 - np.hypot(t.x, t.y)), texel=0.6, ao=0.6)
    for a in flags:
        hang(K, polar(a, PR + 0.03, PT - 0.035), outward(a), 0.28, 0.44, None, rod="gold", reach=0.06, amp=1.6, texel=1.4 if a != 180 else 1.1)

    # ---- steel armed engine
    s = 1.02
    E, F = mount(K, DECK, 0.33, y=0.14, R=0.5, drop=0.04)
    sw, sh = 0.19 * s, 0.15 * s
    E.yx = sw / 2 + 0.04
    yoke(K, E, E.yx, s, foot=0.16, deep=0.13, boss="gold")
    stock(K, E, s, sw, sh, -0.30 * s, 0.50 * s, 0.36 * s, -0.16 * s, cap="gold", rail="steel")
    prod(K, E, 0.6 * s, limb="steel", cap="gold", band="gold", depth=0.32)
    with E.frame("arm2.R", sym=True):
        q, d = E.on_limb(0.66)
        bar(K["gold"], q - d * 0.02, q + d * 0.02, E.d["lw"] * 1.25, E.d["lh"] * 1.2, caps=(False, False))
    with E.frame("stock"):
        # an iron sight on the tail
        bar(K["iron"], (0.06, E.d["y0"] + 0.04, E.d["zt"]), (0.06, E.d["y0"] + 0.04, E.d["zt"] + 0.09), 0.02, 0.02, up=(0, 1, 0), caps=(False, True))
    load_bolt(K, E, 0.3, head=0.29, hw=0.105, collar="gold", barbs=0.75)
    muzzle(E)

    # a great wheel on the left of the tail, worked from behind the stock
    Wl = Windlass(K, (-0.25, -0.17, F + 0.2), F, (0, 1, 0), half=0.06, r=0.05, arm=0.13, sides=(-1,), grip=0.0, handles=False,
                  wheel_=spokes(0.12, 6, "iron", "eng", "gold", 0.03, handles=True, seg_=10))
    haul_rope(K, E, Wl.c + UP * 0.04)
    Pl = plunger(K, (0.2, -0.1, F), 0.2)
    Rk = rack(K, (0.37, 0.1, F), (0.1, 1), n=2, L=0.42, h=0.1, gap=0.08)

    # ---- a drilled man at arms in a kettle hat
    G = Crew(K, "gun", (0.2, -0.29, F), face=5, h=0.5, look=dict(coat="#b02a20", trim="#e8b840", hat="kettle", hatc="#6c7484", armor="#646c7c", tabard=True, hair="#3a2414", beard="#4a2c18", sleeve="#b02a20", legs="#4a4a54", mark=True, scowl=0.8))

    def watch(a, t, e):
        # shades his eyes and sweeps the horizon
        k = env(t, 0.15, 0.3, 0.7, 0.85)
        if k > 0:
            sw_ = math.sin((t - 0.3) * 2 * math.pi / 0.4)
            a = mixpose(G, a, P_(G.base, R=(-0.35, 0.75, 0.75), look=40 * sw_, twist=15 * sw_, nod=-8), k)
        return a
    G.idle(0.3, fn=watch, scan=10, lean=-3, R=(0.5, -0.2, -0.8), L=(0.7, -0.3, -0.6))

    S = Shot(T, 2.08, 0.42)
    h = S.hit
    S.cue("draw", 0.05)
    c0, c1 = S.cue("crank", 0.80), 1.18
    t_show, t_home = 1.30, S.cue("load", 1.67)

    sight = G.spot(0.1, -0.33, d=(-0.2, 1), lean=30, nod=-18, crouch=0.05, gL=(0.03, -0.17, F + 0.38), gR=(0.12, -0.16, F + 0.36))
    cock = G.spot(0.2, -0.29, d=(0, 1), lean=-16, twist=-25, nod=-12, R=(0.3, -0.2, 1), L=(0.3, 1, 0.2), hop=0.03)
    grab = G.spot(0.3, -0.18, d=(0.25, 1), lean=35, nod=10, crouch=0.04, gR=Rk - V(0, 0.12, 0), gL=Rk - V(0.03, 0.14, 0))
    lift = G.spot(0.22, -0.27, d=(-0.4, 1), lean=-10, nod=-20)
    draw_ = G.spot(0.08, -0.38, d=(-0.1, 1), lean=-14, nod=-6, twist=-30)
    ram = G.spot(0.04, -0.29, d=(-0.1, 1), lean=34, nod=0, twist=10, crouch=0.02)
    salute = dict(lean=-6, nod=-6, R=(-0.3, 0.6, 0.9), L=(0.4, 0, -1))
    top = G.loc(lift, (0, 0.1, 0.52))
    B = Carry(E, S, [(t_show, Rk + V(0, 0.08, 0.02), (0.1, 1, 0.05)),
                     (1.38, top, (1, 0.4, 0.1), "q"),
                     (1.44, top + UP * 0.04, (0.5, -1, 0.1), "l"),
                     (1.50, top + UP * 0.04, (-1, 0.2, 0.1), "l"),
                     (1.57, E.bc + V(0.03, -0.45, 0.05), (0, 1, 0.0), "q")], t_home, swap=0.08, how="f", settle=0.015)
    wc = Wl.c + V(0, -0.13, 0)

    def haul(t):
        # hauls the great wheel down hand over hand
        a_ = math.sin((t - c0) / (c1 - c0) * 4 * math.pi)
        g = lambda v, dy: wc + V(0.13 - 0.05 * max(v, 0), dy, 0.11 * v)
        return G.spot(wc[0] + 0.28, wc[1] - 0.04, d=(-1, 0.15), lean=16 + 10 * abs(a_), twist=20 * a_, nod=4, crouch=0.015 + 0.015 * abs(a_), gR=g(a_, 0.03), gL=g(-a_, -0.03))

    def fire(p, t):
        pre = seg(t, 0.0, h - 0.12) * (1 - S.loosed(t))
        cr, u = bowdraw(E, p, S, t, c0, c1, 4, strain=0.12 * pre, amp=0.14, hold=0.2)
        land = ringf(t, t_home, 5, 12, S.end)
        recoil(p, S, t, 0.15, 8, 0.36, pre, roll=1.5, extra_y=0.03 * land)
        # the engine hunts for its mark before settling
        p.rot("stock", yaw=6 * math.sin(t / (h - 0.14) * math.pi * 2) * env(t, 0, 0.05, h - 0.22, h - 0.14))
        Wl.turn(p, 720 * cr)
        dn = 0.05 * snap(t, h - 0.04, h + 0.02) * (1 - seg(t, c0, c1))
        p.move("lever", 0, 0, -dn)
        B.pose(p, t, u)
        hammer = G.spot(0.2, -0.28, d=(0, 1), lean=30, twist=20, nod=10, crouch=0.04, gR=Pl - UP * dn, L=(0.5, -0.6, -0.3))
        skid = G.spot(0.16, -0.38, d=(-0.3, 1), lean=38, tip=8, nod=-20, crouch=0.05, R=(-0.1, 1, 0.5), L=(-0.1, 1, 0.5))
        play(G, p, t, (0, None), (0.12, sight), (h - 0.2, sight), (h - 0.08, cock, "q"), (h + 0.01, hammer, "F"), (h + 0.13, skid, "s"), (h + 0.26, P_(skid, lean=30)),
             (c0, haul(t)), (c1, haul(t)), (t_show, grab), (1.38, B.grips(G, lift, t), "q"), (1.50, B.grips(G, P_(lift, hop=0.02), t, spread=0.03)),
             (1.57, B.grips(G, draw_, t)), (t_home, P_(ram, R=(0.1, 1, 0.25), L=(0.1, 1, 0.25)), "f"), (1.78, salute, "o"), (1.82, salute), (S.end, None),
             hop=steps(t, h + 0.26, c0, 1, 0.04) + steps(t, c1, t_show, 2, 0.04))
    S.done(fire)
    flourish(E, K.flags, [G])
    K.emit()
    return T.done(idle=3.5, cuts=[0.15, CUT, Z1 - 0.05, DECK + 0.17], split=3, style="stone")


# ---------------------------------------------------------------- level 2
def gild(K, E, s):
    """Extra weight and gilding for the third tier's engine."""
    D = E.d
    G = K["gold"]
    sw, sh, zt = D["sw"], D["sh"], D["zt"]
    # a gilded leaf along the back of each limb
    C = E.C
    T_ = norm(np.gradient(C, axis=0))
    out = np.stack([-T_[:, 1], T_[:, 0], np.zeros(len(C))], 1)
    for side in "RL":
        P = C[2:19] + out[2:19] * D["lw"] * 0.6
        if side == "L":
            P = P * V(-1, 1, 1)
        nm = "leaf." + side
        with E.frame(nm):
            limb_(G, P, [0.045 * s, 0.04 * s, 0.02 * s], [D["lh"] * 0.72, D["lh"] * 0.62, D["lh"] * 0.4], 5, 0.0, k=(0, 0, 0, 1), caps=(False, False))
        K.batches.pop(("gold", nm)).emit(K.T, E.weights(side))
    with E.frame(E.tipbone(), sym=True):
        q, d = E.on_limb(0.92)
        spike_(G, q + UP * D["lh"] * 0.55, q + UP * (D["lh"] * 0.55 + 0.09 * s), 0.035 * s)
    # gilded fins on the cheeks that snap up as the shot leaves
    x, z0 = D["cx"], zt + 0.07 * s
    E.bone("fin.R", "stock", (x, D["by"] + 0.04 * s, z0), sym=True)
    with E.frame("fin.R", sym=True):
        side_plate(G, [(D["by"] - 0.08 * s, z0), (D["by"] + 0.08 * s, z0), (D["by"] + 0.05 * s, z0 + 0.07 * s), (D["by"] - 0.14 * s, z0 + 0.15 * s), (D["by"] - 0.07 * s, z0 + 0.06 * s)], x, 0.035)
    with E.frame("stock"):
        with K.on(sym=True):
            side_plate(G, [(-0.08 * s, -0.055 * s), (0.24 * s, -0.055 * s), (0.27 * s, -0.01), (0.24 * s, 0.035 * s), (-0.08 * s, 0.035 * s), (-0.11 * s, -0.01)], sw / 2 + 0.008, 0.02, k=RIV, both=False)
        # a gilded prow under the nose
        bar(G, (0, D["y1"] - 0.02, -0.03 * s), (0, D["y1"] + 0.1 * s, -0.0), sw * 0.8, sh * 0.6, taper=(0.3, 0.3), caps=(False, True))


def level2():
    T = Ballista("ballista-2")
    K = base_kit(T, seed=8)
    St = K["stone"]
    WALK, DECK = 0.58, 1.10
    hw0, hw1 = 0.45, 0.43
    C = courses(0.1, 0.18, 11, z0=0.0)
    top = lambda t: sc.flagstones(t, STONE, 7)
    wall = wallpaint(C, STONE, top)
    post = [grime(0.35, 0.25), shade_under(WALK - 0.06, 0.15, 0.3)]
    CUT = 0.32
    mid = lerp(hw0, hw1, (CUT - 0.14) / (WALK - 0.2))
    K.surf(shell([(hw0 + 0.045, 0.0), (hw0 + 0.045, 0.1), (hw0, 0.14)]), wall, post, ao=0.7)
    K.surf(shell([(hw0, 0.14), (mid, CUT)], gap=0.0006), wall, post, ao=0.7)
    K.surf(shell([(mid, CUT), (hw1, WALK - 0.06)], gap=0.0006), wall, post, ao=0.7)
    PR = hw1 + 0.05
    C3 = courses(0.075, 0.15, 13, z0=WALK - 0.07)
    K.surf(shell([(hw1 - 0.005, WALK - 0.08), (PR, WALK - 0.06), (PR, WALK + 0.06), (PR - 0.07, WALK + 0.06), (PR - 0.07, WALK)]), wallpaint(C3, STONE, top, gap=0.006, bev=0.016), ao=0.8)
    K.surf(shell([(PR - 0.01, WALK - 0.07), (PR + 0.012, WALK - 0.065), (PR + 0.012, WALK - 0.035), (PR - 0.005, WALK - 0.03)]), giltpaint, gloss=0.6, metal=0.45, ao=0.5)
    U0, U1 = 0.32, 0.31
    K.surf(ringtop(U0 - 0.02, PR - 0.065, WALK), top, texel=0.5, ao=0.8)
    merlons(K, PR, WALK + 0.055, (-0.2, 0.0, 0.2), 0.11, 0.09, 0.075, corners=False)

    # corner turrets
    Cp = courses(0.11, 0.2, 17, z0=0.0)
    pier = wallpaint(Cp, dict(STONE, base="#b0a088", warm="#c0aa8c"), top)
    lo_, hi_ = [], []
    PC = 0.42
    for i in range(4):
        c = polar(45 + 90 * i, PC * 1.4142)
        lo_.append(shell([(0.13, 0.0), (0.13, 0.13), (0.105, 0.18)], c=c))
        hi_.append(shell([(0.105, 0.18), (0.095, WALK - 0.08), (0.115, WALK - 0.06), (0.115, WALK + 0.1), (0.0, WALK + 0.1)], c=c, gap=0.0006))
        K.surf(shell([(0.127, WALK - 0.065), (0.127, WALK - 0.035), (0.11, WALK - 0.03)], c=c), giltpaint, gloss=0.6, metal=0.45, ao=0.5)
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            if (sx * c[0] < 0) and (sy * c[1] < 0):
                continue
            blk(St, c + V(sx * 0.075, sy * 0.075, WALK + 0.14), (0.08, 0.08, 0.08), bev=0.0, hide=("-z",), cheap=True, k=(0.06, 0))
    K.surf(join(lo_), pier, post, ao=0.7)
    K.surf(join(hi_), pier, post, ao=0.7)

    for i in range(4):
        a = 90 * i
        d = outward(a)
        X = np.cross(UP, d)
        with K.on(M=(0, 0, -a)):
            St.add(sc.wedge(0.12, 0.12, 0.12, 0.16, 0.02), None, (0, hw0 + 0.03, 0), k=(0.04, 0))
            St.add(sc.wedge(0.09, 0.09, 0.09, WALK - 0.24, 0.0, lean=0.03), None, (0, hw0 + 0.0, 0.16), k=(0.04, 0))
        for sg in (-1, 1):
            live = i == 0
            hang(K, d * (PR + 0.03) + X * sg * 0.18 + UP * (WALK - 0.075), d, 0.19, 0.38, "lily", rod="gold", reach=0.0,
                 still=not live, amp=1.6, texel=1.5 if i != 2 else 0.9, mark=0.8, knobs=False, nu=2, nv=3 if live else 2)

    # upper storey under a broad overhanging deck
    C2 = courses(0.095, 0.16, 21, z0=WALK)
    K.surf(shell([(U0, WALK - 0.01), (U1, DECK - 0.1)]), wallpaint(C2, STONE), [shade_under(DECK - 0.11, 0.14, 0.35)], ao=0.7)
    quoins(K, 0.315, WALK, DECK - 0.13, 3, 0.13, 0.02)
    DH = 0.49
    timber_deck(K, DH, DECK, 0.11, fit="iron", post=0.1, straps=(-0.6, 0.6), lip=0.03, knob=0.03, lean=True)
    for i in range(4):
        d = outward(90 * i)
        with K.on(M=(0, 0, 90 * i)):
            for x in (-0.24, 0.24):
                bar(K["wood"], (x, U1 - 0.01, DECK - 0.3), (x, DH - 0.06, DECK - 0.1), 0.07, 0.06, up=(0, 1, 0), caps=(False, False), k=(-0.08,))
        hang(K, d * (DH + 0.04) + UP * (DECK - 0.02), d, 0.24, 0.36, "lily", rod="gold", reach=0.05, still=i == 2, amp=1.5, texel=1.5 if i != 2 else 0.9, mark=0.75, nv=3, knobs=i == 0)

    # ---- heavy gilded engine
    s = 1.08
    E, F = mount(K, DECK, 0.32, y=0.13, R=0.47, drop=0.04, rim="iron")
    sw, sh = 0.2 * s, 0.155 * s
    E.yx = sw / 2 + 0.04
    yoke(K, E, E.yx, s, foot=0.15, deep=0.13, boss="gold")
    stock(K, E, s, sw, sh, -0.28 * s, 0.50 * s, 0.36 * s, -0.15 * s, fit="gold", cap="gold", rail="steel", bands=())
    prod(K, E, 0.62 * s, limb="steel", cap="gold", band="gold", lw=0.105, lh=0.12, depth=0.31, n=7)
    gild(K, E, s)
    load_bolt(K, E, 0.32, r=0.028, head=0.31, hw=0.115, collar="gold", barbs=1.0)
    muzzle(E, size=1.2)

    Wl = Windlass(K, (-0.02, -0.32, F + 0.2), F, (1, 0, 0), half=0.06, r=0.05, arm=0.085, sides=(1,), grip=0.04, spread=0.06, fit="iron",
                  wheel_=spokes(0.1, 4, None, "gold", "gold", 0.03, handles=True))
    haul_rope(K, E, Wl.c + UP * 0.04)
    Lv = Lever(K, (0.24, 0.0, F + 0.1), F, 0.18, axis=(1, 0, 0), lean=-25, knob="gold")
    Qv = quiver(K, (-0.35, 0.06, F), 3, 0.42, lean=(-0.3, 0.15), fit="gold", s=1.1)

    # ---- a plumed captain and a burly loader
    Cap = Crew(K, "cap", (-0.27, -0.2, F), face=-15, h=0.52, look=dict(coat="#b0241c", trim="#e8b030", hat="helm", hatc="#6c7484", armor="#646c7c", tabard=True, pad="#c8962a", plume="#d82a20",
                                                                     cape="#a01c18", hair="#4a2c18", beard="#5a3420", legs="#3e3e4a", mark=True, scowl=0.8))
    Held(Cap, sword, "R", "sword", rest=(0.2, 0.6, 0.8))
    G = Crew(K, "gun", (0.28, -0.17, F), face=20, h=0.5, bulk=1.2, look=dict(coat="#8a5a30", trim="#c0341f", hat="kettle", hatc="#6c7484", hair="#a85a20", beard="#b8642a", bigbeard=True,
                                                                           sleeve="#c0341f", legs="#4a4038", sash="#3e2616", scowl=0.5))

    def drill(a, t, e):
        # the captain inspects his blade, then points out a mark
        k = env(t, 0.1, 0.22, 0.4, 0.5)
        k2 = env(t, 0.55, 0.65, 0.82, 0.92)
        if k > 0:
            a = mixpose(Cap, a, P_(Cap.base, R=(-0.3, 0.9, 0.3), pd=(-0.3, 0.3, 1), nod=10, look=-15), k)
        if k2 > 0:
            a = mixpose(Cap, a, P_(Cap.base, L=(0.5, 1, 0.35), look=25, twist=15, lean=6), k2)
        return a
    Cap.idle(0.2, fn=drill, scan=15, lean=-4, R=(0.45, 0.6, -0.5), L=(0.8, -0.3, -0.5), pd=(0.2, 0.6, 0.8))

    def flex(a, t, e):
        # the loader rolls his shoulders and thumps his chest
        k = env(t, 0.3, 0.4, 0.65, 0.75)
        if k > 0:
            b_ = abs(math.sin((t - 0.4) * math.pi * 8))
            a = mixpose(G, a, dict(lean=-10, nod=-10, R=(-0.5 + 0.5 * b_, 0.8, 0.3), L=(0.9, 0.1, 0.6), side=-5), k)
        return a
    G.idle(0.6, fn=flex, lean=6, gL=Lv.tip(0), R=(0.6, 0.1, -0.8))

    S = Shot(T, 2.17, 0.46)
    h = S.hit
    S.cue("cheer", 0.08)
    S.cue("draw", 0.2)
    c0, c1 = S.cue("crank", 0.84), 1.30
    t_show, t_toss, t_catch, t_home = 1.08, 1.30, 1.58, S.cue("load", 1.80)
    S.cue("whoosh", t_toss)
    work = lambda deg: Wl.work(G, deg, frm=(1, 0.3), dist=0.16, amp=1.5)

    # captain's marks
    raise_ = dict(lean=-14, nod=-18, twist=-15, R=(0.35, 0.0, 1), pd=(0.1, -0.3, 1), L=(0.2, 1, 0.3), hop=0.0)
    chop = dict(lean=22, nod=0, twist=15, R=(0.0, 1, 0.1), pd=(0.1, 1, -0.05), L=(0.6, -0.6, -0.2), move=(0, 0.03, 0), crouch=0.03)
    hold_ = dict(lean=14, nod=-6, twist=10, R=(0.1, 1, 0.25), pd=(0.15, 1, 0.2), L=(0.6, -0.5, -0.3), move=(0, -0.04, 0), crouch=0.04)
    urge = Cap.spot(-0.25, -0.26, look_at=(0.2, -0.3), lean=10, R=(0.3, 1, 0.4), pd=(0.1, 1, 0.5), L=(0.4, 1, 0.2))
    fetch = Cap.by(Qv, (0.5, -1), 0.17, lean=15, stow=1, gR=Qv - UP * 0.05, gL=Qv - UP * 0.13)
    wind = Cap.spot(-0.24, -0.2, d=(1, -0.1), lean=-20, nod=-15, stow=1, crouch=0.03)
    toss = Cap.spot(-0.21, -0.2, d=(1, -0.1), lean=15, nod=-25, stow=1, R=(0.2, 0.8, 0.9), L=(0.2, 0.8, 0.9), hop=0.04)
    cheer = dict(lean=-12, nod=-15, R=(0.4, 0.2, 1), pd=(0.2, 0.2, 1), L=(0.6, 0.2, 0.8), look=-20)

    # loader's marks
    ready = G.spot(0.24, -0.27, d=(-1, 0.3), lean=-8, nod=-25, R=(0.3, 0.6, 1), L=(0.3, 0.6, 1))
    caught = G.spot(0.25, -0.28, d=(-1, 0.4), lean=10, nod=5, crouch=0.06)
    heave = G.spot(0.22, -0.2, d=(-0.9, 0.7), lean=-8, nod=-15, hop=0.07)
    slam = G.spot(0.2, -0.14, d=(-0.8, 0.8), lean=30, nod=10, crouch=0.03)
    B = Carry(E, S, [(t_show, Qv + V(-0.08, 0.04, 0.12), (-0.3, 0.15, 1)),
                     (1.22, Cap.loc(wind, (0, 0.1, 0.5)), (0, 1, 0.15), "q"),
                     (t_toss, Cap.loc(toss, (0, 0.2, 0.56)), (0, 1, 0.2), "f"),
                     (t_catch, G.loc(caught, (0, 0.14, 0.4)), (0, 1, 0.05), "l", 0.35),
                     (1.70, E.bc + V(0.1, -0.3, 0.12), (-0.1, 1, 0.12), "e")], t_home, swap=0.08)

    def fire(p, t):
        pre = seg(t, 0.1, h - 0.1) * (1 - S.loosed(t))
        trem = math.sin(t * 70) * pre
        cr, u = bowdraw(E, p, S, t, c0, c1, 4, strain=0.16 * pre + 0.012 * trem, amp=0.2)
        land = ringf(t, t_home, 5, 12, S.end)
        k, w = recoil(p, S, t, 0.16, 12, 0.42, pre, roll=2, extra_p=4 * land)
        p.move("stock", 0, 0, -0.02 * pre)
        fin = -25 * pre + 35 * kickf(t, h, 0.06, 0.5) + 8 * w
        p.both("fin", pitch=fin)
        deg = -720 * cr
        Wl.turn(p, deg)
        pull = -10 * pre + 60 * snap(t, h - 0.08, h + 0.02) * (1 - seg(t, c0, c1))
        Lv.pull(p, pull)
        tip = Lv.tip(pull)
        B.pose(p, t, u)

        pump = math.sin((t - c0) * 28)
        play(Cap, p, t, (0, None), (0.2, raise_, "o"), (h - 0.1, P_(raise_, R=(0.35 + 0.1 * trem, -0.1, 1))), (h + 0.02, chop, "F"), (h + 0.14, hold_, "s"), (h + 0.3, hold_),
             (c0 + 0.04, P_(urge, R=(0.3, 1, 0.4 + 0.4 * pump), pd=(0.1, 1, 0.5 + 0.5 * pump))), (0.98, P_(urge, R=(0.3, 1, 0.4 + 0.4 * pump), pd=(0.1, 1, 0.5 + 0.5 * pump))),
             (t_show, fetch), (1.22, B.grips(Cap, wind, t, 0.1), "q"), (t_toss, toss, "f"), (1.45, P_(toss, hop=0, lean=5)), (1.72, cheer, "o"), (1.86, cheer), (S.end, None),
             hop=hopf(lin(t, 1.62, 1.8), 0.06))

        brace = dict(lean=28 + 2 * trem, nod=-10, gL=tip, gR=tip, crouch=0.05)
        yank = dict(lean=-10, nod=-10, gL=tip, gR=tip, move=(0, -0.03, 0), crouch=0.03)
        shoulder = dict(move=(0.02, -0.09, 0), turn=25, lean=35, tip=10, side=-10, nod=-15, crouch=0.06, R=(0.0, 1, 0.6), L=(0.0, 1, 0.6))
        play(G, p, t, (0, None), (0.25, brace), (h - 0.08, brace), (h + 0.02, yank, "f"), (h + 0.12, shoulder, "s"), (h + 0.28, P_(shoulder, lean=25, tip=4)),
             (c0, work(deg)), (c1, work(deg)), (1.44, ready), (1.52, ready), (t_catch, B.grips(G, caught, t, 0.1), "f"),
             (1.70, B.grips(G, heave, t, 0.07), "q"), (t_home, B.grips(G, slam, t, 0.05), "f"), (1.9, dict(lean=-10, nod=-12, R=(0.5, 0.2, 1), L=(0.6, 0, -0.7)), "o"), (S.end, None),
             hop=steps(t, h + 0.28, c0, 1, 0.04) + steps(t, c1, 1.44, 1, 0.03))
    S.done(fire)
    flourish(E, K.flags, [Cap, G])
    K.emit()
    return T.done(idle=4.0, cuts=[0.13, CUT, WALK - 0.1, WALK + 0.2, DECK + 0.15], split=2, style="stone")


# ---------------------------------------------------------------- level 3: Dragonslayer
DARKSTONE = dict(base="#5c5a5c", warm="#66605a", cool="#52555e", dark="#1e1d24", light="#9a948a", mortar="#222026")


def ironpaint(R):
    """Riveted iron plates of a heavy turntable."""
    def f(t):
        r = np.hypot(t.x, t.y)
        a = np.arctan2(t.y, t.x)
        seg_ = (a / TAU * 10) % 1.0
        ring_ = np.abs(r - R * 0.62)
        seam = np.minimum(np.minimum(seg_, 1 - seg_) * TAU * r / 10, ring_)
        v = 0.5 + (fbm(t.p, 14, 2, 5) - 0.5) * 0.4 + (hsh(np.floor(a / TAU * 10), (r > R * 0.62) * 1.0) - 0.5) * 0.15
        c = ramp3(GUNMETAL, v)
        c = over(c, "#121216", 1 - sstep(0.003, 0.008, seam))
        rv = np.hypot((np.minimum(seg_, 1 - seg_) * TAU * r / 10) - 0.025, ((r * 12) % 1 - 0.5) / 12)
        return over(c, "#b08a40", 1 - sstep(0.006, 0.01, rv))
    return f


def column(K, E, s, yx, r=0.2, body="gun", trim="gold"):
    """A round iron foot and column carrying a heavy yoke."""
    B, G = K[body], K[trim]
    g, pz = E.g, E.pz
    with E.frame("aim"):
        turned(B, (0, 0, g), UP, [(r * s, 0), (r * s, 0.04 * s), (r * s - 0.025, 0.06 * s), (0.12 * s, 0.065 * s)], 10)
        top = pz - 0.13 * s
        turned(B, (0, 0, g), UP, [(0.11 * s, 0.06 * s), (0.095 * s, top - g + 0.02)], 8)
        for i in range(4):
            with K.on(M=(0, 0, 45 + 90 * i)):
                side_plate(G, [(0.08 * s, g), (r * s + 0.03, g), (r * s + 0.03, g + 0.07 * s), (0.09 * s, g + 0.13 * s)], 0, 0.06 * s)
        yo, yi = yx + 0.035 * s, yx - 0.03 * s
        zb = top - 0.02
        U = [(-yo, pz + 0.02 * s), (-yo, zb + 0.05 * s), (-yo + 0.07 * s, zb), (yo - 0.07 * s, zb), (yo, zb + 0.05 * s), (yo, pz + 0.02 * s),
             (yx, pz + 0.07 * s), (yi, pz + 0.03 * s), (yi, zb + 0.07 * s), (-yi, zb + 0.07 * s), (-yi, pz + 0.03 * s), (-yx, pz + 0.07 * s)]
        plate_(B, U, (0, 0, 0), (-1, 0, 0), (0, 0, 1), 0.13 * s, back_=True, z0=-0.065 * s)
        with K.on(sym=True):
            turned(G, (yo - 0.004, 0, pz), (1, 0, 0), [(0.065 * s, 0), (0.065 * s, 0.016), (0.035 * s, 0.028), (0, 0.055)], 7)


def slayer(K, deck):
    s = 1.18
    sw, sh = 0.2 * s, 0.16 * s
    E, F = mount(K, deck, 0.39, y=0.16, R=0.56, drop=0.05, lo=-20, rim="gold", paint=ironpaint(0.56))
    W, G, I = K["eng"], K["gold"], K["gun"]
    yx = sw / 2 + 0.05 * s
    column(K, E, s, yx, 0.17)
    y0, y1 = -0.27 * s, 0.54 * s
    zt = sh / 2
    by, ny = 0.38 * s, -0.14 * s
    bz = zt + 0.016 * s
    hw_ = sw / 2 + 0.08 * s
    with E.frame("stock"):
        cyl_(I, (-yx, -E.shift, E.pz), (yx, -E.shift, E.pz), 0.04 * s, n=6, caps=(False, False))
        gw, gd = 0.08 * s, 0.04 * s
        cw = (sw - gw) / 2
        bar(W, (0, y0, -gd / 2), (0, y1, -gd / 2), sw, sh - gd, bev=0.02, k=(0.0, 0, 0, 2))
        K.put("dark", flatpoly(rect(gw, y1 - y0 - 0.01), zt - gd + 0.003).xf(None, (0, (y0 + y1) / 2, 0)))
        with K.on(sym=True):
            bar(I, (gw / 2 + cw / 2, y0, zt - gd / 2 - 0.004), (gw / 2 + cw / 2, y1, zt - gd / 2 - 0.004), cw, gd + 0.008, bev=0.012, mode="top", hide=("-y",))
            side_plate(G, [(-0.06 * s, -0.06 * s), (0.26 * s, -0.06 * s), (0.3 * s, -0.01), (0.26 * s, 0.03 * s), (-0.06 * s, 0.03 * s), (-0.09 * s, -0.01)], sw / 2 + 0.006, 0.02, k=RIV, both=False)
        for yy, ln, cc in ((y0 + 0.035 * s, 0.08, (True, False)), (y1 - 0.04 * s, 0.09, (False, True))):
            bar(G, (0, yy - ln * s / 2, -0.01), (0, yy + ln * s / 2, -0.01), sw + 0.03, sh + 0.005, caps=cc, k=RIV)
        bar(I, (-hw_, by, -0.04 * s), (hw_, by, -0.04 * s), 0.15 * s, sh, bev=0.02, caps=(False, False))
        with K.on(sym=True):
            cx = hw_ - 0.04 * s
            bar(G, (cx, by, -sh / 2 - 0.05 * s), (cx, by, zt + 0.08 * s), 0.11 * s, 0.17 * s, up=(0, 1, 0), bev=0.022, k=RIV1)
            horn_(G, [(cx, by + 0.06 * s, 0.0), (cx + 0.03 * s, by + 0.17 * s, 0.0), (cx + 0.01 * s, by + 0.27 * s, 0.05 * s)], 0.045 * s, 5, 4)
            horn_(G, [(cx, by, zt + 0.07 * s), (cx + 0.01, by - 0.03 * s, zt + 0.14 * s), (cx + 0.02, by - 0.1 * s, zt + 0.18 * s)], 0.04 * s, 4, 3)
            side_plate(G, [(ny - 0.1 * s, zt - 0.05), (ny + 0.03 * s, zt - 0.05), (ny, zt + 0.04 * s), (ny - 0.06 * s, zt + 0.08 * s)], sw / 2 - 0.005, 0.035)
        horn_(G, [(0, y0 + 0.01, -0.01), (0, y0 - 0.07 * s, 0.0), (0, y0 - 0.12 * s, 0.06 * s)], 0.06 * s, 5, 4)

    span = 0.66 * s
    path = [(hw_ - 0.04, by, bz), (hw_ + 0.16 * s, by + 0.05 * s, bz), (span * 0.8, by - 0.03 * s, bz), (span, by - 0.18 * s, bz), (span * 0.94, by - 0.31 * s, bz)]
    E.bow(path, ny, swing=26, slack=0.04 * s)
    lw, lh = 0.105 * s, 0.12 * s
    E.limbs("steel", [lw * 1.2, lw * 1.05, lw * 0.8], [lh * 1.15, lh, lh * 0.85], n=7, k=(-0.12, 0, 0, 1))
    with E.frame(E.tipbone(), sym=True):
        q, d = E.on_limb(0.92)
        bar(G, q - d * 0.06 * s, q + d * 0.065 * s, lw * 1.3, lh * 1.25, bev=0.016, k=RIV1)
        out = norm(V(-d[1], d[0], 0))
        horn_(G, [q + out * lw * 0.5, q + out * (lw * 0.5 + 0.08 * s) - d * 0.02, q + out * (lw * 0.5 + 0.12 * s) - d * 0.1 * s], 0.045 * s, 4, 3)
    for s_, bn in ((0.3, "arm.R"), (0.66, "arm2.R")):
        with E.frame(bn, sym=True):
            q, d = E.on_limb(s_)
            out = norm(V(-d[1], d[0], 0))
            bar(G, q - d * 0.025 * s, q + d * 0.025 * s, lw * 1.3, lh * 1.25, caps=(False, False))
            spike_(K["fang"], q + out * lw * 0.55, q + out * (lw * 0.55 + 0.11 * s) + d * 0.05 * s, 0.04 * s, 4)
    q, d = E.on_limb(0.95)
    E.strings(0.015 * s, at=q, mat=cordmat("#3a2a18", "#8a6a3a"))
    with E.frame("nock"):
        blk(G, (0, ny - 0.012, bz), (0.09 * s, 0.065 * s, 0.065 * s), bev=0.01, cheap=True, hide=("-z",))
    E.d = dict(s=s, sw=sw, sh=sh, y0=y0, y1=y1, zt=zt, by=by, ny=ny, bz=bz, hw=hw_, cx=hw_ - 0.04 * s, lw=lw, lh=lh)

    def deco(b0, b1, z):
        yb = b1 - 0.36 * s
        with K.on(sym=True):
            horn_(G, [(0.02, yb - 0.04, z), (0.09 * s, yb - 0.05, z), (0.13 * s, yb - 0.14 * s, z)], 0.028 * s, 4, 3)
        turned(K["ember2"], (0, yb - 0.16 * s, z), (0, 1, 0), [(0.036 * s, 0), (0.036 * s, 0.05)], 6)
    load_bolt(K, E, 0.40, r=0.034, head=0.36, hw=0.14, collar="gold", barbs=1.0, vl=0.24, vanes=3, deco=deco)
    muzzle(E, 0.18, 1.5)

    # broad wings rising from the shoulders of the stock, ahead of the crew
    wy = 0.14 * s
    with E.frame("stock", sym=True):
        blk(G, (sw / 2 + 0.01, wy, zt - 0.02), (0.07, 0.13, 0.11), bev=0.015, cheap=True)
    spar = painted(lambda t: ramp3(GOLD, 0.5 + 0.25 * t.n[:, 2] + (noise(t.p, 25, 3) - 0.5) * 0.3), 0.6, 0.45)
    Wg = Wings(K, "stock", (sw / 2 + 0.02, wy, zt), span=(0.95, -0.3, 0.3), lead=(0.0, 0.55, 0.85),
               wrist=(0.4, 0.45), fingers=[(40, 0.72, 0.14), (0, 0.78, 0.1), (-40, 0.66, 0.08), (-85, 0.45, 0.05)],
               anchor=(sw / 2, wy - 0.16 * s, 0.0), scale=0.7, o=E.o)
    Wg.build(("#1a1018", "#3a1e26", "#6e2e2a", "#a8502e"), spar, spar, r=0.032, edge="#c08a24")
    return E, F, Wg


def level3():
    T = Ballista("ballista-3")
    K = base_kit(T, DARKSTONE, DARKOAK, 0.55, seed=11)
    K.def_("gun", metal(GUNMETAL, 0.5, lift=0.12), gloss=0.5, metal=0.4, ao=0.6)
    K.def_("fang", hornpaint("#a08a64", "#e6d8b8", "#fff8e6", 0), gloss=0.35, ao=0.4, texel=0.8)
    K.def_("horn", hornpaint("#6e5638", "#c8b088", "#f4e8cc", 9, 0.6), gloss=0.35, ao=0.6, texel=1.3)
    K.def_("cog", gearpaint(GOLD, 4), gloss=0.6, metal=0.45, ao=0.5, texel=1.3)
    K.def_("fletch", vanepaint(BLACK, "#e0a830"), ao=0.3)
    K.def_("head", headpaint(("#2a2c36", "#4a4e5c", "#7a8090", "#b0b4c0", "#f0e6d0")), gloss=0.6, metal=0.4, ao=0.3, texel=1.4)
    K.def_("ember2", glowp(("#8a1a00", "#e04a00", "#ff8a10")), glow=0.8, gloss=0, ao=0, texel=0.6)
    K.def_("chain", rope(("#1a1a20", "#3a3c44", "#6a6e78", "#9a9ea8"), 0.04), gloss=0.4, metal=0.3, ao=0.5)
    S, G = K["stone"], K["gold"]
    DECK = 1.04
    hw0, hw1 = 0.48, 0.46
    hw = lambda z: float(np.interp(z, [0, 0.3, DECK], [hw0 + 0.03, hw0 - 0.02, hw1]))
    C = courses(0.12, 0.2, 31, z0=0.0)
    top = lambda t: sc.flagstones(t, DARKSTONE, 6)
    wall = wallpaint(C, DARKSTONE, top, gap=0.008, bev=0.022)
    post = [grime(0.4, 0.3, "#1c1a20")]
    CUT = 0.5
    K.surf(shell([(hw(0), 0), (hw(0.3), 0.3), (hw(CUT), CUT)]), wall, post, ao=0.7)
    K.surf(shell([(hw(CUT), CUT), (hw(DECK), DECK)], gap=0.0006), wall, post, ao=0.7)
    # parapet and deck
    PR = hw1 + 0.07
    C3 = courses(0.1, 0.16, 33, z0=DECK - 0.1)
    K.surf(shell([(hw(DECK - 0.14), DECK - 0.14), (PR, DECK - 0.09), (PR, DECK + 0.03), (PR - 0.015, DECK + 0.045), (PR - 0.06, DECK + 0.045), (PR - 0.06, DECK)]),
           wallpaint(C3, DARKSTONE, top), ao=0.8)
    Cd = courses(0.12, 0.14, 35, z0=-1, jitter=0.1)
    K.surf(lid(PR - 0.055, DECK), lambda t: masonry(Cd, t.x, t.y, t.p, DARKSTONE, gap=0.006, bev=0.015) * (0.7 + 0.3 * sstep(0.2, 0.4, np.hypot(t.x, t.y)))[:, None], texel=0.6, ao=0.7)
    BZ = 0.66
    K.surf(shell([(hw(BZ) - 0.005, BZ - 0.03), (hw(BZ) + 0.018, BZ - 0.02), (hw(BZ) + 0.018, BZ + 0.02), (hw(BZ) - 0.005, BZ + 0.03)]), giltpaint, gloss=0.6, metal=0.45, ao=0.5)

    # corner buttresses
    Cb = courses(0.13, 0.22, 37, z0=0.0)
    bw = wallpaint(Cb, dict(DARKSTONE, base="#66636a"), top, gap=0.008, bev=0.024)
    lo_, hi_ = [], []
    for i in range(4):
        c = polar(45 + 90 * i, 0.43 * 1.4142)
        lo_.append(shell([(0.13, 0), (0.13, 0.14), (0.11, 0.18), (0.11, 0.32), (0.09, 0.36), (0.088, CUT)], c=c))
        hi_.append(shell([(0.088, CUT), (0.085, DECK - 0.14), (0.11, DECK - 0.1), (0.11, DECK + 0.08), (0.085, DECK + 0.1), (0, DECK + 0.1)], c=c, gap=0.0006))
        d = outward(45 + 90 * i)
        b = c + UP * (DECK + 0.09)
        horn_(K["horn"], [b + d * 0.03 - UP * 0.04, b + d * 0.13 - UP * 0.02, b + d * 0.2 + UP * 0.05], 0.055, 5, 4)
    K.surf(join(lo_), bw, post, ao=0.7)
    K.surf(join(hi_), bw, post, ao=0.7)

    # sides and back: a tall banner between piers, steps below
    for i in (1, 2, 3):
        a = 90 * i
        d = outward(a)
        with K.on(M=(0, 0, -a)):
            for sg in (-1, 1):
                S.add(sc.wedge(0.1, 0.1, 0.16, 0.22, 0.02, lean=0.03), None, (sg * 0.2, hw(0) + 0.03, 0), k=(0.05, 0))
                S.add(sc.wedge(0.08, 0.08, 0.12, 0.2, 0.0, lean=0.04), None, (sg * 0.2, hw(0.2) + 0.01, 0.22), k=(0.05, 0))
            for k_ in range(2):
                S.add(sc.wedge(0.28, 0.28, 0.16 - k_ * 0.06, 0.08, 0.01), None, (0, hw(0) + 0.06 - k_ * 0.03, k_ * 0.08), k=(0.0, 0))
            blk(G, (0, PR + 0.005, DECK - 0.03), (0.2, 0.04, 0.14), bev=0.0, hide=("-y",), k=RIV1)
        hang(K, d * (PR + 0.03) + UP * (DECK - 0.12), d, 0.26, 0.62, "lily", cloth=BLACK, rod="gold", reach=0.1, bow=0.05, amp=1.4,
             texel=1.5 if i != 2 else 1.1, mark=0.75, still=i == 2)

    # front: a door beneath the skull, flanked by piers and banners
    FM = facing((0, 1, 0))
    door(K, (0, hw(0.1) + 0.03, 0.08), FM, 0.17, 0.26, fit="gold", pal=DARKOAK, thick=0.05, cheap=True, n=5, jambs=1)
    T.fx("door", (0, hw(0.1) + 0.06, 0.18))
    T.tie((0, hw(0.1) + 0.06, 0.18), 0.05, whole=True)
    for k_ in range(2):
        S.add(sc.wedge(0.3, 0.3, 0.16 - k_ * 0.06, 0.045, 0.01), None, (0, hw(0) + 0.1 - k_ * 0.03, k_ * 0.045))
    for sg in (-1, 1):
        S.add(sc.wedge(0.1, 0.1, 0.16, 0.3, 0.02, lean=0.04), None, (sg * 0.2, hw(0) + 0.04, 0), k=(0.05, 0))
        x = sg * 0.33
        tp = V(x, hw(0.7) + 0.06, 0.72)
        hang(K, tp, (0, 1, 0), 0.15, 0.42, "lily", cloth=BLACK, rod=None, bow=0.05, amp=1.3, mark=0.85, still=True)
        K.put("gold", tube_([tp + V(-0.11, -0.03, 0.07), tp + V(-0.07, 0.0, 0.0), tp + V(0, 0.01, -0.025), tp + V(0.07, 0.0, 0.0), tp + V(0.11, -0.03, 0.07)],
                            [0.0, 0.025, 0.03, 0.025, 0.0], 4), k=(0, 0, 0, 1))

    # the skull
    sk = dragon_skull(K, (0, 0.46, 0.9), s=0.72, pitch=58, gape=12, tris=600, wide=1.2, clip=box((0, 0.0, 0.6), (1, 0.42, 1)))
    W_ = sk["W"]
    H = K["horn"]
    with K.on("skull", sym=True):
        r0 = W_(0.2, 0.1, 0.16)
        horn_(H, [r0, r0 + V(0.1, 0.07, 0.08), r0 + V(0.22, 0.1, 0.13), r0 + V(0.32, 0.07, 0.17), r0 + V(0.37, 0.0, 0.22)], 0.085, 6, 7, power=0.8, ridge=0.08)
        r1 = W_(0.28, 0.16, 0.08)
        horn_(H, [r1, r1 + V(0.1, 0.03, 0.02), r1 + V(0.19, 0.02, 0.08), r1 + V(0.23, -0.02, 0.17)], 0.045, 5, 4)
        r2 = W_(0.3, 0.2, -0.08)
        horn_(H, [r2, r2 + V(0.08, 0.02, -0.02), r2 + V(0.14, 0.0, 0.02)], 0.035, 4, 3)
    with K.on("skull"):
        c0 = W_(0, 0.12, 0.2)
        horn_(H, [c0, c0 + V(0, 0.07, 0.06), c0 + V(0, 0.1, 0.12)], 0.07, 4, 3, flat_=0.5, side=(1, 0, 0))
        c1 = W_(0, 0.32, 0.19)
        horn_(H, [c1, c1 + V(0, 0.03, 0.07), c1 + V(0, 0.0, 0.13)], 0.045, 4, 3, flat_=0.5, side=(1, 0, 0))
    T.fx("glow", W_(0, 0.4, 0.25), size=0.7, bone="skull")
    T.tie((0, 0.55, 0.7), 0.01, ["skull"], whole=True)

    # ---- the winged engine
    E, F, Wg = slayer(K, DECK)
    # half mantled at rest, so that the flare has somewhere to go
    REST = dict(lift=8, sweep_=-8, fold=14)
    T.add_move(lambda p, t: Wg.pose(p, lift=REST["lift"] + 6 * wave(t), sweep_=REST["sweep_"] + 4 * wave(t, 0.25) * math.sin(math.pi * t), fold=REST["fold"], flap=9 * wave(t, 0, 2)))
    T.add_move(lambda p, t: p.rot("jaw", pitch=4 * (0.5 - 0.5 * math.cos(TAU * t))))

    # the hoist well in the stern, through which the next great bolt comes up
    WELL = V(0, -0.36, F)
    with K.on("aim"):
        K.put("dark", sc.disc(WELL + UP * 0.006, 0.1, 8))
        turned(K["gold"], WELL, UP, [(0.13, 0), (0.125, 0.035), (0.1, 0.04), (0.095, 0.0)], 8)

    cogw = lambda K, e, ax: gear(K["cog"], e - ax * 0.015, ax, 0.1, 6, 0.03, back_=True)
    Wl = Windlass(K, (0.0, -0.15, F + 0.17), F, (1, 0, 0), half=0.07, r=0.055, arm=0.09, sides=(1, -1), grip=0.06, spread=0.06,
                  body="gun", fit="gun", wheel_=cogw, drum="chain")
    haul_rope(K, E, Wl.c + UP * 0.05, r=0.014)

    # ---- two dragon hunters
    H1 = Crew(K, "hunt", (0.33, -0.2, F), face=35, h=0.52, bulk=1.1, look=dict(coat="#2e2a34", trim="#d8a030", hat="horned", hatc="#3c3e48", armor="#44464f", pad="#b8862a",
              hair="#2a1a14", beard="#3a241a", sleeve="#7a1c18", legs="#26242c", cape="#7a1c18", mark=True, scowl=1.0))
    H2 = Crew(K, "hunt2", (-0.33, -0.2, F), face=-35, h=0.52, bulk=1.1, look=dict(coat="#7a1c18", trim="#d8a030", hat="skull", hatc="#c8a878", armor="#44464f", pad="#d8c8a8", tabard=True,
              hair="#c8c0b0", beard="#d0c8b8", sleeve="#2e2a34", legs="#26242c", scowl=1.0))

    def scan1(a, t, e):
        k = env(t, 0.1, 0.25, 0.5, 0.62)
        return mixpose(H1, a, P_(H1.base, R=(-0.3, 0.8, 0.8), nod=-25, look=-30 + 50 * seg(t, 0.25, 0.5), lean=-8), k) if k > 0 else a

    def scan2(a, t, e):
        k = env(t, 0.5, 0.6, 0.85, 0.95)
        b_ = abs(math.sin((t - 0.6) * math.pi * 8))
        return mixpose(H2, a, P_(H2.base, R=(-0.6 + 0.7 * b_, 0.8, 0.1), L=(-0.5, 0.8, 0.0), lean=8, nod=10), k) if k > 0 else a
    H1.idle(0.1, fn=scan1, lean=2, R=(0.5, 0.3, -0.8), L=(0.7, -0.2, -0.6))
    H2.idle(0.5, fn=scan2, lean=5, R=(-0.6, 0.8, 0.1), L=(-0.6, 0.8, -0.1))

    S = Shot(T, 2.5, 0.54)
    h = S.hit
    S.cue("charge", 0.04)
    S.cue("draw", 0.25)
    S.cue("whoosh", h + 0.02)
    c0, c1 = S.cue("crank", 0.88), 1.22
    t_rise, t_grab, t1_, t_dip, t2_, t_over, t_home = 1.0, 1.33, 1.50, 1.60, 1.76, 1.96, S.cue("load", 2.125)
    S.cue("cheer", t_grab)
    S.cue("slam", t_home + 0.01)
    crew = ((H1, 1, 0), (H2, -1, 1))
    work = lambda C_, sg, i, deg: Wl.work(C_, deg, i, frm=(sg, -0.3), dist=0.15, amp=1.5)

    # The windlass draws the next great bolt up the well. Both hunters haul
    # it clear in two heaves, tip it level and drive it home by the tail.
    L2 = E.blen / 2
    bz_ = E.bc[2] - F
    by_tail = lambda y, z, d: (V(0, y, F + z) + norm(V(d)) * L2, d)
    up0, up1, up2 = (0, 0.04, 1), (0, 0.08, 1), (0, 0.3, 1)
    B = Carry(E, S, [(t_rise, *by_tail(WELL[1], 0.24 - E.blen, up0)),
                     (c1, *by_tail(WELL[1], 0.62 - E.blen, up0), "l"),
                     (t_grab, *by_tail(WELL[1], 0.66 - E.blen, up0)),
                     (t1_, *by_tail(WELL[1], 1.02 - E.blen, up1), "o"),
                     (t_dip, *by_tail(WELL[1], 0.98 - E.blen, up1)),
                     (t2_, *by_tail(WELL[1] - 0.06, 0.12, up2), "o"),
                     (t_over, *by_tail(-0.5, bz_ + 0.02, (0, 1, 0.06)), "e"),
                     (t_over + 0.06, *by_tail(-0.54, bz_ + 0.02, (0, 1, 0.04)))], t_home, swap=0.08, how="f", settle=0.04, grow=0.06)

    def fire(p, t):
        pre = seg(t, 0.0, h - 0.12) * (1 - S.loosed(t))
        trem = math.sin(t * 75) * pre
        cr, u = bowdraw(E, p, S, t, c0, c1, 3, strain=0.2 * pre + 0.02 * trem, amp=0.24, hold=0.4)
        land = ringf(t, t_home, 4, 10, S.end)
        k, w = recoil(p, S, t, 0.2, 14, 0.45, 0.3 * pre, roll=3, extra_p=1.5 * land, extra_y=0.04 * land)
        # rears like a beast before it strikes
        p.rot("stock", pitch=-9 * pre + 1.0 * trem)
        p.move("stock", 0, -0.04 * pre, 0.03 * pre - 0.02 * abs(land))
        gather = seg(t, 0.0, 0.26) * (1 - seg(t, 0.26, h - 0.04))
        spread = seg(t, 0.24, h - 0.03) * (1 - S.loosed(t))
        flare = snap(t, h - 0.02, h + 0.1) * (1 - seg(t, h + 0.35, h + 0.8))
        beat = (0.5 - 0.5 * math.cos((t - h - 0.05) * 15)) * env(t, h + 0.05, h + 0.1, h + 0.4, h + 0.65)
        tuck = env(t, t_dip, t2_ + 0.05, t_home, S.end)
        op = 0.5 * spread + flare
        Wg.pose(p, lift=-REST["lift"] * op + 10 * gather + 2 * flare + 20 * beat + 5 * w + 15 * tuck,
                sweep_=-REST["sweep_"] * op - 15 * gather + 12 * flare + 10 * tuck,
                fold=-REST["fold"] * op + 25 * gather - 12 * flare + 25 * tuck,
                flap=4 * trem + 14 * beat + 12 * w,
                size=1 - 0.08 * gather + 0.12 * spread + 0.35 * flare)
        roar = snap(t, h, h + 0.1) * (1 - seg(t, h + 0.4, h + 0.8))
        p.rot("jaw", pitch=-6 * pre + 26 * roar + 4 * math.sin(t * 50) * roar)
        p.rot("skull", pitch=-6 * roar + 2 * pre, yaw=3 * math.sin(t * 30) * roar)
        deg = 720 * cr
        Wl.turn(p, deg)
        B.pose(p, t, u)

        for C_, sg, i in crew:
            tail = E.w((sg * 0.13, E.d["y0"] + 0.06, 0.0))
            # brace against the tail of the stock
            brace = C_.spot(sg * 0.29, -0.26, d=(-sg * 0.6, 1), lean=30 + 2 * trem, nod=-12, crouch=0.05, gR=tail + V(0, 0.05 * sg, 0), gL=tail - V(0, 0.05 * sg, 0))
            heave_ = C_.spot(sg * 0.3, -0.29, d=(-sg * 0.6, 1), lean=-12, nod=-15, crouch=0.02, gR=tail, gL=tail)
            thrown = C_.spot(sg * 0.36, -0.33, d=(-sg * 0.6, 1), lean=20, tip=-8, nod=-20, crouch=0.07, R=(0.3, 1, 0.7), L=(0.3, 1, 0.7))
            set_ = P_(thrown, lean=32, tip=6, crouch=0.05)
            if i == 0:
                # the horned one gives the order with a raised fist
                brace = C_.spot(0.3, -0.27, d=(-0.4, 1), lean=-12, nod=-18, R=(0.4 + 0.08 * trem, 0.2, 1), gL=tail, twist=-15)
                heave_ = C_.spot(0.29, -0.27, d=(-0.5, 1), lean=30, nod=5, crouch=0.05, gR=tail + V(0, 0.04, 0.06), gL=tail, twist=15)
            hold = lambda o, a=0.0, sp=0.05: B.grips(C_, o, t, sp, a + 0.03 * sg, off=(sg * 0.04, 0, 0), lo=-0.5, hi=0.2)
            lag = 0.02 * i
            Y = WELL[1]
            grab = C_.spot(sg * 0.19, Y, d=(-sg, 0.1), lean=35, nod=10, crouch=0.06)
            haul1 = C_.spot(sg * 0.21, Y, d=(-sg, 0.1), lean=-24, nod=-20, tip=-6)
            dip = C_.spot(sg * 0.19, Y, d=(-sg, 0.15), lean=28, nod=0, crouch=0.06)
            haul2 = C_.spot(sg * 0.19, Y - 0.02, d=(-sg, 0.3), lean=-14, nod=-25, hop=0.06)
            over_ = C_.spot(sg * 0.16, -0.42 + 0.03 * sg, d=(-sg * 0.45, 1), lean=-6, nod=-18, hop=0.05)
            cock = C_.spot(sg * 0.16, -0.45 + 0.03 * sg, d=(-sg * 0.45, 1), lean=-10, nod=-14, hop=0.06)
            down = C_.spot(sg * 0.19, -0.27 + 0.02 * sg, d=(-sg * 0.3, 1), lean=34, nod=-4, crouch=0.04, R=(-0.3, 1, 0.35), L=(-0.3, 1, 0.35))
            roar_ = dict(lean=-14, nod=-20, R=(0.6, 0.3, 1), L=(0.6, 0.3, 1)) if i == 0 else dict(lean=-8, nod=-12, R=(-0.4, 0.8, 0.4), L=(0.5, 0.2, 1))
            play(C_, p, t, (0, None), (0.22 + 0.05 * i, brace), (h - 0.1, brace), (h, heave_, "f"), (h + 0.12, thrown, "s"), (h + 0.24, set_),
                 (c0, work(C_, sg, i, deg)), (c1, work(C_, sg, i, deg)), (t_grab, hold(grab)), (t1_ + lag, hold(haul1, 0.08), "o"),
                 (t_dip, hold(dip, -0.06)), (t2_ + lag, hold(haul2, 0.1), "o"),
                 (t_over, hold(over_, 0.0, 0.06)), (t_over + 0.06, hold(cock, 0.0, 0.06)), (t_home, down, "f"), (2.24, roar_, "o"), (S.end, None),
                 hop=hopf(lin(t, h, h + 0.14), 0.06) + steps(t, c1, t_grab, 1, 0.03) + steps(t, t_over + 0.06, t_home, 1, 0.04))
    S.done(fire)

    def more(p, clip, t):
        if clip == "sell":
            Wg.pose(p, lift=-30 * fall(t, 0.1, 0.5), fold=40 * seg(t, 0.1, 0.5))
            p.rot("jaw", pitch=25 * seg(t, 0.1, 0.4))
        else:
            a = 0.7 if clip == "build" else 0.5
            u = 1 - back(lin(t, a, 0.98), 1.5)
            Wg.pose(p, lift=-20 * u, fold=60 * u, sweep_=-30 * u)
    flourish(E, K.flags, [H1, H2], more)
    K.emit()
    return T.done(idle=4.0, cuts=[0.16, CUT, DECK - 0.16, DECK + 0.17], split=2, style="stone")


# ---------------------------------------------------------------- level 4: Repeater
FORT = ("#2e1a0c", "#55341a", "#7c5228", "#a2743e", "#c49a60")
FORTSTONE = dict(base="#9a8a70", warm="#ac9674", cool="#8c8478", dark="#463c34", light="#d8c4a0", mortar="#463c34")


def stavepaint(R, n=36, pal=FORT, tone=0.5, hoops=()):
    """Upright staves round a drum, with painted iron hoops at `hoops`."""
    w = TAU * R / n

    def f(t):
        s = round_s(t, (0, 0), R)
        c = planks(s, t.z, t.p, w, pal, tone, 0.14, 5, 0.5, 0.006, 0.9)
        for z, hh in hoops:
            d = np.abs(t.z - z)
            m = 1 - sstep(hh, hh + 0.006, d)
            c = over(c, ramp3(IRON, 0.5 + 0.25 * (t.z - z) / hh), m)
            rv = np.hypot(((s / (w * 2)) % 1 - 0.5) * w * 2, t.z - z)
            c = over(c, "#c8a060", m * (1 - sstep(0.007, 0.011, rv)))
        return c
    return f


def cratepaint(t, L):
    """A slatted crate of bolts seen from above."""
    x, y, hx, hy, e = face_coords(L)
    c = ramp3(FORT, 0.5 + woodgrain(y, x, L.r, 1.0) * 0.15 + 0.1 * t.n[:, 2])
    top = L.n[:, 2] > 0.7
    inner = top & (e > 0.025)
    k = (L.q[:, 0] / 0.045) % 1.0
    shaft = ramp3(STEEL, 0.3 + 0.6 * np.sin(k * math.pi))
    shaft = over(shaft, "#c0341f", (L.q[:, 1] < -L.h[:, 1] * 0.45) * 0.9)
    c = np.where(inner[:, None], shaft, c)
    return over(c, "#b8862a", (1 - sstep(0.018, 0.026, e)) * 0.85)


def dart(K, y0, y1, z, x=0.0, r=0.017):
    """A light repeater bolt."""
    cyl_(K["steel"], (x, y0, z), (x, y1 - 0.1, z), r, n=4, caps=(False, False), ph=45, k=(0.1, 0, 0, 1))
    K.put("head", cheaphead((x, y1 - 0.13, z), 0.13, 0.045, 0.026))
    G = Faces()
    for sg in (-1, 1):
        o = V(x, y0 + 0.01, z)
        d = V(sg * 0.045, 0, 0.015)
        G.poly([o, o + d, o + d + V(0, 0.05, 0), o + V(0, 0.1, 0)], None, [(0, 0), (1, 0), (1, 0.5), (0, 1)])
    K.put("fletch", G.mesh())


PITCH = 0.06


def repeater_unit(K, E, i, twin=False):
    """One of the repeater's three throwers: stock, bow, barrel cluster
    and an open magazine over the breech. Returns its bow rig."""
    W, I, Bz = K["eng"], K["iron"], K["brass"]
    sl = f"slide{i}"
    E.bone(sl, "stock", (0, 0, 0))
    sw, sh = (0.17 if twin else 0.12), 0.1
    y0, y1, by, ny = -0.24, 0.5, 0.36, -0.14
    zt = sh / 2
    bz = zt + 0.02
    mw = sw / 2 + 0.01
    with E.frame(sl):
        bar(W, (0, y0, 0), (0, y1, 0), sw, sh, bev=0.018, mode="top", k=(0.03,))
        K.put("dark", flatpoly(rect(sw * 0.5, 0.56), zt + 0.003).xf(None, (0, 0.1, 0)))
        bar(I, (0, y0 - 0.005, 0), (0, y0 + 0.05, 0), sw + 0.02, sh + 0.02, caps=(True, False), k=RIV)
        # head block
        bar(Bz, (-sw / 2 - 0.05, by, 0.0), (sw / 2 + 0.05, by, 0.0), 0.1, sh + 0.06, k=RIV1)
        # barrel cluster at the nose
        turned(K["steel"], (0, y1 - 0.04, 0.0), (0, 1, 0), [(0.055, 0), (0.08, 0.02), (0.08, 0.09), (0.065, 0.11), (0, 0.11)], 8, k=(-0.05, 0, 0, 1))
        nb = 4 if twin else 3
        for j in range(nb):
            a = j * TAU / nb + (0.785 if twin else 1.57)
            o = V(math.cos(a) * 0.04, y1 + 0.06, math.sin(a) * 0.04)
            cyl_(I, o, o + V(0, 0.07, 0), 0.025, n=5, caps=(False, False))
            K.put("dark", sc.disc((0, 0, 0), 0.023, 5).xf(frame((0, 1, 0)), o + V(0, 0.066, 0)))
        # magazine: an open frame over the breech
        mh = PITCH * 3 + 0.06
        with K.on(sym=True):
            for yy in (-0.12, 0.12):
                bar(W, (mw, yy, zt - 0.02), (mw, yy, zt + mh), 0.025, 0.035, up=(0, 1, 0), caps=(False, True), k=(-0.05,))
            bar(Bz, (mw, -0.14, zt + mh), (mw, 0.14, zt + mh), 0.03, 0.025)
            bar(W, (mw, -0.12, zt + 0.03), (mw, 0.12, zt + 0.03), 0.02, 0.05, caps=(False, False), hide=("-y",))
    span = 0.36
    rx = sw / 2 + 0.04
    path = [(rx, by, bz), (rx + 0.11, by + 0.04, bz), (span * 0.85, by - 0.03, bz), (span, by - 0.14, bz), (span * 0.95, by - 0.24, bz)]
    E.bow(path, ny, swing=26, slack=0.03, pre=f"b{i}", parent=sl, two=False)
    E.limbs("steel", [0.07, 0.062, 0.05], [0.08, 0.072, 0.06], n=7, bev=0.0, parent=sl, k=(0, 0, 0, 1), smooth=True)
    with E.frame(E.tipbone(), sym=True):
        q, d = E.on_limb(0.92)
        bar(Bz, q - d * 0.04, q + d * 0.045, 0.08, 0.09)
    q, d = E.on_limb(0.95)
    E.strings(0.012, at=q)
    xs = (-0.04, 0.04) if twin else (0.0,)
    E.bone(f"dart{i}", sl, (0, 0.1, bz))
    with E.frame(f"dart{i}"):
        for x in xs:
            dart(K, ny, 0.34, bz, x, 0.022)
    E.sl, E.dart, E.bz, E.xs, E.ny, E.nose = sl, f"dart{i}", bz, xs, ny, y1 + 0.13
    return E


def level4():
    T = Ballista("ballista-4")
    K = base_kit(T, FORTSTONE, FORT, 0.52, seed=14)
    K.def_("cog", gearpaint(BRASS, 5), gloss=0.55, metal=0.4, ao=0.5, texel=1.3)
    K.def_("cog2", gearpaint(IRON, 4), gloss=0.45, metal=0.35, ao=0.5, texel=1.2)
    K.def_("crate", cratepaint, ao=0.6, texel=1.3)
    St, W, I, Bz = K["stone"], K["wood"], K["iron"], K["brass"]
    DECK = 0.92
    R = 0.56
    rad = lambda z: float(np.interp(z, [0.0, 0.3, DECK], [0.62, 0.575, 0.555]))
    CUT = 0.46
    wall = stavepaint(R, 36, hoops=((0.36, 0.022), (0.62, 0.022)))
    post = [grime(0.35, 0.3), shade_under(0.74, 0.12, 0.35)]
    K.surf(revolve([(rad(0.05), 0.05), (rad(0.3), 0.3), (rad(CUT), CUT)], 20), wall, post, ao=0.7)
    K.surf(revolve([(rad(CUT), CUT + 0.0006), (rad(DECK), DECK)], 20), wall, post, ao=0.7)

    # stone footing between the buttresses
    N = 8
    step = 360 / N
    for i in range(N):
        a = step * i + step / 2
        with K.on(M=wall_frame(a)):
            # buttress: stone foot, timber post
            St.add(sc.wedge(0.13, 0.15, 0.16, 0.2, 0.02, lean=0.03), None, (0, 0.64, 0), k=(0.03, 0))
            St.add(sc.wedge(0.1, 0.12, 0.12, 0.14, 0.018, lean=0.04), None, (0, 0.615, 0.2), k=(0.05, 0))
            bar(W, (0, 0.6, 0.33), (0, 0.585, 0.78), 0.1, 0.09, up=(0, 1, 0), bev=0.015, mode="top", caps=(False, True), hide=("-y",), k=(0.04,))
            bar(I, (0, 0.59, 0.5), (0, 0.588, 0.54), 0.115, 0.105, up=(0, 1, 0), caps=(False, False), hide=("-y",), k=RIV1)
    sc.course(St, (0, 0), 0.665, 0.0, 0.16, 16, depth=0.1, bev=0.02, a0=0, jit=0.006, lean=0.02, gap=0.01, vary=0.2)

    # heavy timber rings and the parapet
    ring = lambda prof, tone=0.0, n=20: K.put("wood", revolve(prof, n, hard=40), None, (0, 0, 0), h=(R, R, 0.05), k=(tone, 1), world=True)
    ring([(0.55, 0.70), (0.62, 0.71), (0.63, 0.77), (0.56, 0.79)], 0.02)
    ring([(0.555, DECK - 0.06), (0.6, DECK - 0.05), (0.61, DECK + 0.07), (0.595, DECK + 0.085), (0.545, DECK + 0.085), (0.54, DECK - 0.01)], 0.06)
    for i in range(N):
        a = step * i + step / 2
        with K.on(M=wall_frame(a)):
            bar(W, (0, 0.578, DECK - 0.08), (0, 0.578, DECK + 0.1), 0.09, 0.09, up=(0, 1, 0), caps=(False, True), k=(0.08,))
            stud_(Bz, (0, 0.578, DECK + 0.1), UP, 0.035)
    K.surf(sc.disc((0, 0, DECK), 0.55, 16), deckpaint(FORT, 0.5, 0.085, 30, 7), texel=0.5, ao=0.6)

    # bays: the gate in front, then banners and gear trains in turn
    cogs = []
    for i in range(N):
        a = step * i
        d = outward(a)
        X = np.cross(UP, d)
        if i == 0:
            door(K, d * 0.6 + UP * 0.06, facing(d), 0.2, 0.34, frame_="stone", fit="brass", pal=DARKOAK, thick=0.055, cheap=True, n=5, jambs=2)
            T.fx("door", d * 0.64 + UP * 0.2)
            T.tie(d * 0.62 + UP * 0.2, 0.2, whole=True)
            St.add(sc.wedge(0.3, 0.32, 0.14, 0.06, 0.012), None, (0, 0.68, 0))
            gear(K["cog"], d * 0.565 + UP * 0.58, d, 0.1, 8, 0.03, hub=I)
            continue
        if i % 2 == 1 or i == 4:
            hang(K, d * 0.655 + UP * 0.72, d, 0.24, 0.44, "lily", rod="gold", reach=0.04, bow=0.04, amp=1.4, still=i in (3, 4, 5),
                 texel=1.5 if i in (1, 7) else 1.0, mark=0.75, knobs=False)
            continue
        # a gear train on the wall
        c1 = d * 0.57 + X * -0.04 + UP * 0.5
        c2 = d * 0.575 + X * 0.11 + UP * 0.37
        live = i in (2, 6)
        for j, (c, r_, n_, m_) in enumerate(((c1, 0.13, 9, "cog"), (c2, 0.085, 6, "cog2"))):
            nm = f"cog{i}_{j}" if live else "root"
            if live:
                T.bone(nm, "root", c, c + d * 0.1)
                cogs.append((nm, d, (360 if j == 0 else -540) * (1 if i == 2 else -1)))
                T.tie(c, 0.02, [nm], whole=True)
            with K.on(nm):
                gear(K[m_], c, d, r_, n_, 0.035, hub=I if j == 0 else Bz, spin=10 * j)
        if i == 6 or i == 2:
            # a little side hatch below
            with K.on(M=wall_frame(a)):
                blk(W, (0, 0.665, 0.1), (0.16, 0.03, 0.14), hide=("-y", "-z"), k=(-0.1, 0, 0, 3))
    T.add_move(lambda p, t: [p.turn(nm, d, deg * t) for nm, d, deg in cogs])

    # ---- the three thrower engine
    E, F = mount(K, DECK, 0.40, y=0.16, R=0.52, drop=0.06, rim="brass", pal=FORT)
    column(K, E, 1.0, 0.16, 0.18, body="iron", trim="brass")
    UX, UZ = 0.42, 0.3
    with E.frame("stock"):
        cyl_(I, (-0.17, 0, E.pz), (0.17, 0, E.pz), 0.04, n=6, caps=(False, False))
        # carriage: a crossbeam and a riser
        bar(K["eng"], (-0.5, 0.0, -0.1), (0.5, 0.0, -0.1), 0.14, 0.09, bev=0.018, mode="top")
        bar(K["eng"], (0, 0.02, -0.14), (0, 0.02, UZ - 0.05), 0.14, 0.18, up=(0, 1, 0), caps=(False, False), bev=0.02)
        bar(I, (0, 0.02, 0.06), (0, 0.02, 0.1), 0.16, 0.2, up=(0, 1, 0), caps=(False, False), k=RIV)
        with K.on(sym=True):
            bar(K["eng"], (UX, -0.2, -0.07), (UX, 0.3, -0.07), 0.1, 0.05)
            bar(I, (0.07, 0.02, 0.16), (0.32, 0.02, -0.07), 0.04, 0.04, caps=(False, False))
            # crates of spare bolts slung under the nose
            K.put("crate", cbox((0.1, 0.12, 0.065), 0.0, ("-z",)), (10, 0, 0), (0.2, 0.3, -0.12), h=(0.1, 0.12, 0.065))
            bar(I, (0.2, 0.05, -0.11), (0.2, 0.2, -0.13), 0.04, 0.04, caps=(False, False))
        # gearbox at the back
        blk(K["eng"], (0, -0.15, 0.0), (0.2, 0.16, 0.18), bev=0.02, cheap=True)
    units = [repeater_unit(K, E.sub(0.0, 0.0, UX), 0), repeater_unit(K, E.sub(0.08, UZ, 0.0), 1, twin=True), repeater_unit(K, E.sub(0.0, 0.0, -UX), 2)]
    for u_, x in ((units[0], 0), (units[1], 0.04), (units[2], 0), (units[1], -0.04)):
        T.fx("muzzle", u_.w((x, u_.nose, 0.0)), size=0.8, bone="stock")

    # the bolts waiting in the magazines, fed down one notch a shot
    for j, u_ in enumerate(units):
        u_.feed = f"feed{j}"
        u_.bone(u_.feed, u_.sl, (0, 0, 0.1))
        with u_.frame(u_.feed):
            for j in (1, 2, 3):
                for x in u_.xs:
                    dart(K, u_.ny, 0.34, u_.bz + PITCH * j, x, 0.022)

    # drive gears on the carriage
    E.bone("drive", "stock", (0, -0.15, 0.0))
    with E.frame("drive", sym=True):
        gear(K["cog"], (0.1, -0.15, 0.0), (1, 0, 0), 0.1, 8, 0.03, hub=I)

    # a presser over each magazine that rams the stack down
    for u_ in units:
        with u_.frame(u_.feed):
            z = u_.bz + PITCH * 3 + 0.045
            bar(K["brass"], (0, -0.07, z), (0, 0.07, z), 0.1 if len(u_.xs) > 1 else 0.07, 0.03)

    # the gunner's crank on its own gearbox behind the engine
    gc = V(-0.12, -0.2, F + 0.24)
    AX = V(1, 0, 0)
    with K.on("aim"):
        blk(K["eng"], (gc[0], gc[1], F + 0.15), (0.16, 0.18, 0.3), bev=0.02, hide=("-z",), cheap=True)
        bar(I, (gc[0], gc[1], F + 0.05), (gc[0], gc[1], F + 0.09), 0.18, 0.2, up=(0, 1, 0), caps=(False, False), k=RIV)
        bar(Bz, (gc[0], gc[1] + 0.08, F + 0.22), (0, 0.02, F + 0.14), 0.05, 0.05, caps=(False, False))
        # spare bolts in a crate on the deck
        K.put("crate", cbox((0.09, 0.13, 0.07), 0.0, ("-z",)), (0, 0, 25), (-0.34, 0.0, F + 0.07), h=(0.09, 0.13, 0.07))
    T.bone("crank", "aim", gc, gc + AX * 0.1)
    ARM, PH = 0.11, 200.0
    cdir = lambda deg: axis_angle(AX, deg + PH) @ UP
    handle = lambda deg: gc + AX * 0.2 + cdir(deg) * ARM
    with K.on("crank"):
        gear(K["cog"], gc + AX * 0.08, AX, 0.15, 8, 0.035, hub=I)
        gear(K["cog2"], gc - AX * 0.08, -AX, 0.11, 8, 0.03)
        bar(I, gc + AX * 0.125, gc + AX * 0.125 + cdir(0) * (ARM + 0.02), 0.04, 0.028, up=AX)
        cyl_(K["ash"], gc + AX * 0.12 + cdir(0) * ARM, gc + AX * 0.29 + cdir(0) * ARM, 0.024, n=5)

    # ---- the gunner, an engineer in goggles, both hands on the crank
    G = Crew(K, "gun", (0.17, -0.36, F), face=30, h=0.52,
             look=dict(coat="#8a5a2c", trim="#d8a040", hat="goggles", hatc="#6a3e20", hair="#c8c0b0", beard="#d8d0c0", bigbeard=True,
                       sleeve="#c0341f", legs="#4a4038", sash="#c0341f", pack="#7a5a3a", scowl=0.3))

    def work(deg, amp=1.0, **kw):
        d = cdir(deg)
        hd = handle(deg)
        o = dict(lean=16 + 14 * amp * d[1] - 8 * amp * d[2], crouch=0.025 * amp * (1 - d[2]), nod=-4 - 8 * amp * d[1], twist=8 * amp * d[1],
                 gR=hd + V(0.04, 0, 0), gL=hd - V(0.03, 0, 0))
        o.update(kw)
        return o

    def tinker(a, t, e):
        # wipes his brow, then gives the works an encouraging thump
        k = env(t, 0.15, 0.25, 0.4, 0.5)
        if k > 0:
            a = mixpose(G, a, P_(G.base, gR=None, R=(-0.3 + 0.4 * wave(t, 0, 8), 0.7, 0.8), nod=-12, lean=2), k)
        k = env(t, 0.6, 0.68, 0.85, 0.93)
        if k > 0:
            a = mixpose(G, a, P_(G.base, gR=None, R=(0.5, 0.5, 0.2 + 0.8 * abs(math.sin((t - 0.68) * math.pi * 12))), nod=-10, look=-25, lean=4), k)
        return a
    G.idle(0.2, fn=tinker, scan=25, **work(0, 0.0, lean=12))

    # One turn of the crank looses one bolt. The game runs this cycle once
    # for each of the four bolts in a burst, hurrying the first three.
    S = Shot(T, 16 / 24, 4 / 24)
    S.end = S.dur - 2 / 24
    h, f = S.hit, S.fr
    S.cue("crank", 0.02)
    t_feed = S.cue("load", h + 8 * f)

    def fire(p, t):
        pre = seg(t, 0, h) * (1 - S.loosed(t))
        # drawn back against the load, then round once for every bolt
        deg = -360 * track(t, (0, 0.0), (h - 1.5 * f, -0.12, "e"), (h, 0.0, "f"), (S.end, 1.0, "l"))
        p.turn("crank", AX, deg)
        p.turn("drive", (1, 0, 0), deg)
        k = kickf(t, h, f, 7 * f)
        n_ = int(round((t - h) / f))
        sh_ = (1 if n_ % 2 else -1) * (1 - lin(t, h, h + 8 * f)) * (t > h + 0.5 * f)
        p.move("stock", 0, -0.06 * k + 0.02 * pre, 0.0)
        p.rot("stock", pitch=-6 * k + 2 * pre, roll=3.5 * sh_, yaw=2 * sh_)
        fd = fall(t, t_feed - 3 * f, t_feed)
        up_ = snap(t, h + f, t_feed - 3 * f, 2) * (1 - fd)
        for j, u_ in enumerate(units):
            a = h + j * f
            lo_ = lin(t, a - 0.004, a + f)
            back_ = seg(t, a + 2 * f, t_feed - f)
            m_ = int(round((t - a) / f))
            buzz = (0.45 if m_ % 2 else -0.45) * (1 - lin(t, a + f, a + 7 * f)) * (t > a + 0.5 * f)
            u = -0.15 * pre + lo_ * (1 - back_)
            u_.draw(p, u + buzz, 0.015 * buzz)
            kk = kickf(t, a, f, 5 * f)
            p.move(u_.sl, 0, -0.09 * kk, 0)
            p.rot(u_.sl, pitch=-4 * kk)
            if t < a + 0.5 * f:
                p.move(u_.dart, 0, u_.travel(u), 0)
            elif t < t_feed - 3.5 * f:
                p.scale(u_.dart, TINY)
            else:
                p.move(u_.dart, 0, -0.2 * (1 - fd), (PITCH + 0.07) * (1 - fd))
            # the stack is rammed down a notch and stands full again
            if t < t_feed - 0.5 * f:
                p.move(u_.feed, 0, 0, 0.07 * up_ - PITCH * fd)
        o = work(deg, 1.2)
        o["lean"] += -14 * pre * (1 - seg(t, h - 1.5 * f, h)) + 12 * seg(t, h - 1.5 * f, h) * (1 - seg(t, h, h + 3 * f)) - 6 * k
        o["move"] = V(0.01, -0.03, 0) * k
        o["nod"] -= 14 * k
        o["hop"] = 0.03 * k
        o["side"] = 8 * sh_
        w = env(t, 0, 2 * f, S.end - 3 * f, S.end)
        G.pose(p, **mixpose(G, G.base, o, w))
    S.done(fire)

    def more(p, clip, t):
        if clip != "sell":
            p.turn("crank", AX, 360 * (1 - snap(t, 0.6, 1.0, 2)))
            p.turn("drive", (1, 0, 0), 360 * (1 - snap(t, 0.6, 1.0, 2)))
    flourish(E, K.flags, [G], more, bows=units)
    K.emit()
    return T.done(idle=4.0, cuts=[0.18, CUT, 0.72, DECK + 0.17], split=2, style="wood")


def build(level):
    return [level0,level1,level2,level3,level4][level]()
