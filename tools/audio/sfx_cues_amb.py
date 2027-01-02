"""Seamless ambience loops."""
import numpy as np

from sfx_lib import *  # noqa: F401,F403

XF = 2.0


def layer(key, at, n, lo=100, hi=12000, p=0.0, even=0.0):
    """A looped slice of a field recording at a common average loudness.
    `even` (0..1) flattens slow swells so that no moment marks the loop."""
    k = 2 ** (p / 12.0)
    x = cut(raw(key), at, at + (n + XF) * k + 0.1)
    x = lp(hp(pitch(x, p) if p else x, lo, 2), hi, 2)
    if even:
        e = env(x, 1.0) + 1e-9
        x = x * (np.mean(e) / e) ** even
    x = loopify(x, n, XF)
    return x * db(-20 - loudness_avg(x))


def gusts(n, cycles, depth, phase=0.0):
    """A slow swell that fits the loop a whole number of times."""
    u = np.arange(n_(n)) / n_(n) * 2 * np.pi
    w = 0.65 * np.sin(cycles * u + phase) + 0.35 * np.sin((cycles + 1) * u + 2.1 * phase + 1)
    return db(depth * w)


def place(out, y, at, g):
    """Lay a sound on a loop, wrapping its tail around to the start."""
    idx = (n_(at) + np.arange(len(y))) % len(out)
    np.add.at(out, idx, y * db(g))


def far(y, f=2500):
    return L(reverb(lp(y, f), -4, 1.8, tail=1.5))


@loop("amb_vale", 0.2, 11.0)
def _(n):
    birds = layer("fs:440807", 44.0, n, 500, 10000, even=0.5)
    more = layer("fs:385279", 52.0, n, 900, 9000, even=0.6)
    stream = layer("fs:433589", 2.0, n, 250, 3500)
    breeze = layer("fs:473816", 40.0, n, 150, 2500) * gusts(n, 1, 4)
    return birds + more * db(-6) + stream * db(-11) + breeze * db(-12)


@loop("amb_ridge", 0.2, 11.0)
def _(n):
    out = layer("fs:473816", 60.0, n, 140, 6000, even=0.3) * gusts(n, 2, 3)
    out = out + layer("fs:628850", 22.0, n, 200, 6000, even=0.5) * db(-6)
    out = out + layer("fs:483311", 6.0, n, 300, 6000, even=0.5) * db(-12)
    for j, t in enumerate([1.2, 1.9, 2.6, 6.4, 7.1, 7.8, 8.5]):
        place(out, far(anvil(j, 0.6, -2), 3500), t, -7 - (j % 3))
    return out


@loop("amb_mere", 0.2, 11.0)
def _(n):
    out = layer("fs:454365", 62.0, n, 220, 7000, even=0.5) * gusts(n, 1, 3, 1.0)
    out = out + layer("fs:117611", 18.0, n, 300, 6000, even=0.7) * db(-6)
    out = out + layer("fs:450141", 20.0, n, 300, 8000) * db(-8)
    for t, a in [(2.0, 5.67), (5.8, 10.46), (9.0, 24.91)]:
        place(out, far(hit("fs:522884", a, 1.2, p=-8, fi=0.1, fo=0.5), 4000), t, -6)
    return out


@loop("amb_rain", 0.2, 10.5)
def _(n):
    out = layer("fs:393728", 42.0, n, 150, 11000, even=0.6) + layer("rain:1", 5.0, n, 200, 9000, even=0.6) * db(-8)
    return circ(limit, out, todb(rms(out)) + 17)


@loop("amb_gale", 0.22, 11.0)
def _(n):
    g = gusts(n, 2, 6, 0.5)
    out = layer("fs:565140", 20.0, n, 140, 7000, even=0.4) * g
    out = out + layer("fs:628850", 8.0, n, 200, 8000) * gusts(n, 3, 4, 2.0) * db(-4)
    out = out + layer("fs:117611", 4.0, n, 350, 6000, even=0.6) * g * db(-10)
    return out
