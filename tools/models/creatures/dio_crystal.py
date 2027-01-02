"""A cluster of icy blue crystals for the winter diorama, with a few shards
drifting around it."""
from kit import *
from kit.scenery import *


def build():
    m = Model("dio_crystal", unit=0.8, tex=1024, static=True, ao_reach=0.2)
    rng = np.random.default_rng(12)
    fin = dict(gloss=0.5, glow=0.35, ao=0.5)
    ice = Batch(ice_painter(), seed=3, **fin)

    def grow(a, d, tilt, r, h, seg=6, tone=0.0, tip=0.38, swell=0.0, turn=0.0):
        out = outward(a + turn)
        ax = norm(out * math.sin(math.radians(tilt)) + UP * math.cos(math.radians(tilt)))
        sink = r * (0.4 + math.sin(math.radians(tilt)))
        base = outward(a) * d - ax * sink
        M = frame(ax) @ rotm(0, 0, rng.uniform(0, 360))
        mesh = shard(r, h + sink, rng, seg, tip * rng.uniform(0.85, 1.2), rng.uniform(0.82, 1.0), swell=swell)
        w = mesh.xf(M, base)
        w.v[:, 2] = np.maximum(w.v[:, 2], -0.01)
        ice.add(w, M, base, h=(r, r, h), k=(tone + rng.uniform(-0.05, 0.05),), world=True)

    grow(200, 0.01, 5, 0.095, 0.80, tip=0.4, swell=0.3)
    for a, tilt, r, h in ((65, 22, 0.072, 0.60), (215, 23, 0.074, 0.56), (295, 21, 0.068, 0.55), (140, 27, 0.062, 0.48), (10, 25, 0.06, 0.45)):
        grow(a, 0.07, tilt, r, h, swell=0.3)
    for i in range(10):
        a = i * 36 + 25 + rng.uniform(-10, 10)
        grow(a, rng.uniform(0.1, 0.14), rng.uniform(28, 42), rng.uniform(0.045, 0.058), rng.uniform(0.26, 0.40), tone=-0.03, swell=0.3)
    for i in range(15):
        a = i * 24 + rng.uniform(-9, 9)
        grow(a, rng.uniform(0.13, 0.19), rng.uniform(34, 50), rng.uniform(0.036, 0.05), rng.uniform(0.15, 0.26), 5, -0.04, 0.45, turn=rng.uniform(-15, 15))
    for i in range(24):
        a = i * 15 + rng.uniform(-7, 7)
        grow(a, rng.uniform(0.18, 0.25), rng.uniform(42, 68), rng.uniform(0.03, 0.045), rng.uniform(0.08, 0.16), 5, -0.02, 0.55, turn=rng.uniform(-25, 25))
    ice.emit(m)

    # a dark heart of ice fills the gaps between the feet of the crystals
    heart = revolve([(0.24, -0.01), (0.17, 0.06), (0.0, 0.16)], 10, flat=True)
    surface(m, heart, lambda t: ramp3(ICE, 0.25 + (fbm(t.p, 16, 2, 3) - 0.5) * 0.6), texel=0.4, **fin)

    rig = Rig(m)
    for i, (a, d, z, r, h) in enumerate(((100, 0.37, 0.50, 0.04, 0.19), (250, 0.38, 0.46, 0.035, 0.16), (340, 0.34, 0.58, 0.03, 0.14))):
        c = polar(a, d, z)
        name = f"drift{i}"
        m.bone(name, "root", c, c + UP * 0.05)
        b = Batch(ice_painter(tone=0.52), seed=20 + i, bone=name, **fin)
        b.add(shard(r, h, rng, 6, 0.38, 1.0, 0.1, both=True), rotm(8, -6, i * 40), c, h=(r, r, h))
        b.emit(m)

        def move(p, t, name=name, i=i):
            p.move(name, z=0.035 * wave(t, i * 0.33))
            p.rot(name, 6 * wave(t, i * 0.5), 0, 360 * t * (1 if i % 2 else -1))
        rig.add(move)
    rig.done(6.0)
    return m
