"""A short run of palisade stakes for the diorama."""
from kit import *
from kit.scenery import *


def build():
    m = Model("dio_fence", unit=1.0, tex=1024, static=True, ao_reach=0.15)
    rng = np.random.default_rng(6)
    logs = Batch(log_painter(tone=0.55), seed=2, ao=0.8)
    cuts = Batch(hewn_painter(), seed=3, ao=0.5)
    rope = Batch(rope_painter(pitch=0.04), seed=4, ao=0.5, gloss=0.03, texel=1.5)
    beams = Batch(wood_painter(tone=0.3, var=0.08), seed=5, ao=0.8)

    pegs = iron(texel=0.6)

    n, W = 12, 1.5
    step = W / n
    RZ = 0.40
    logs.post.append(lambda t, c: c * (0.6 + 0.4 * sstep(0.02, 0.07, np.abs(t.z - RZ + 0.01)))[:, None])
    posts = []
    for i in range(n):
        end = i in (0, n - 1)
        r = step * (0.56 if end else 0.52) * rng.uniform(0.95, 1.04)
        h = (0.84 if end else 0.73) + rng.uniform(-0.035, 0.035)
        x = -W / 2 + step * (i + 0.5)
        y = rng.uniform(-0.008, 0.008)
        M = rotm(rng.uniform(-1.0, 1.0), rng.uniform(-1.2, 1.2), 0)
        shaft, point = stake(r, h, 0.17 if end else 0.15, rng, 10, 2)
        o = V(x, y, 0)
        rr = rng.random()
        logs.add(shaft, M, o, h=(r, r, h / 2), r=rr)
        cuts.add(point, M, o, h=(r, r, h / 2), r=rr)
        posts.append((o + M @ V(0, 0, RZ), r * 0.99))
    rope.add(lashing(posts, RZ, 0.024, 0.022, 0.008, 0.55), None, (0, 0, RZ), h=(W / 2, 0.1, 0.05), world=True)
    # cross rails behind
    for z in (0.17, 0.53):
        y = -step * 0.5 - 0.02
        timber(beams, (-W / 2 + 0.04, y, z), (W / 2 - 0.04, y, z + 0.012), 0.075, 0.05, 0.012, side=(0, -1, 0), caps=(True, True))
        for i in range(0, n, 2):
            x = -W / 2 + step * (i + 0.5 + (z > 0.3))
            stud(pegs, (x, y - 0.025, z + 0.006), (0, -1, 0), 0.016)
    for b in (cuts, logs, rope, beams, pegs):
        b.emit(m)
    return m
