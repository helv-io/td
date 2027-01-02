"""Sounds for the animated towers: the small moments of each shot, the
character of the upper tiers, and the layers of a bigger meteor."""
import numpy as np

from sfx_lib import *  # noqa: F401,F403
from sfx_cues_combat import torsion
from sfx_cues_v31 import gather, gong, ramp, shaped, steady, strings, tape


def anim(name, n, dur, gain=0.16, **kw):
    """A moment of a tower's animation: quieter than any shot, and the first
    thing dropped when the field is busy."""
    opts = dict(gain=gain, prio=0, max=1, gap=0.35, pitch=0.05, verb=None, hp=140, lp=9000, tame=4.0, squash=8.0)
    opts.update(kw)
    return cue(name, "E", n, dur, **opts)


def rising(dur, lo=-16.0):
    return [(0, lo), (dur * 0.85, 0), (dur, -4)]


def sparks(dur, density, lo=1200, hi=7000, grow=1.0, key=0):
    """Irregular electric crackle. grow > 1 crowds the sparks toward the end."""
    r = np.random.default_rng(key)
    n = n_(dur)
    y = np.zeros(n)
    for _ in range(int(density * dur)):
        u = r.uniform(0, 1) ** (1 / grow)
        i = int(u * (n - 400))
        k = int(r.integers(20, 300))
        y[i:i + k] += r.standard_normal(k) * np.exp(-np.arange(k) / (k / 4)) * r.uniform(0.2, 1) ** 2
    return L(bp(y, lo, hi))


# ---------- animation cues ----------
@anim("cue_draw", 2, 0.24, 0.14, gap=0.3, hp=250, fo=0.05)
def _(i):
    k, a = [("fs:676988", 0.5), ("fs:676987", 0.1)][i]
    strain = S(k, a, None, p=-6, dur=0.26, hp_=250, thr=-24)
    strain = L(tape(strain, [(0, -1.5), (0.24, 1.5)], 0.24))
    leather = S("wpn:quiver-leather-squeeze-05", 0.12 + 0.04 * i, None, p=i - 1, dur=0.24, hp_=250)
    return shaped(mix(strain, (leather, 0, -5), (creak(0, 0.24, 3 + i), 0, -10)), rising(0.24, -10))


@anim("cue_crank", 2, 0.4, 0.16, gap=0.5, hp=200, tame=5.0)
def _(i):
    k, p = [("fs:193058", -12), ("vcsl:Ratchet2_Crank_v1_rr2_Mid", -11)][i]
    return mix(hit(k, 0.0, 0.4, p=p, hp_=200, lp_=5500),
               (S("vcsl:Ratchet1_Slow_rr1_Mid", 1.0 + i, None, p=-10, dur=0.4, hp_=200, lp_=5000), 0, -7))


@anim("cue_load", 3, 0.2, 0.16, gap=0.3, hp=130)
def _(i):
    wood = tap(["mw:wood_hit_07", "mw:wood_close_02", "mw:wood_hammer_01"][i], 0.18, p=-1 + i, dec=0.2)
    rock = tap(["bfh:rock_falling_02", "bfh:rock_falling_04", "s2:stones_02"][i], 0.15, p=-7, dec=0.16, lp_=5000)
    return mix(wood, (rock, 0.003, -5), (tap(f"ki:impactWood_medium_00{i}", 0.15, p=4), 0, -6),
               (tap("mw:wood_hit_05", 0.08, p=2), 0.09, -13))


@anim("cue_fuse", 2, 0.45, 0.14, gap=0.6, hp=500, lp=11000, floor=0.2, tame=2.0, fi=0.005)
def _(i):
    return shaped(mix(S("fs:237402", [2.0, 1.6][i], None, p=-6, dur=0.45, thr=-24),
                      (bed("fs:483320", [7.0, 12.0][i], 0.45, hp_=800), 0, -5)), [(0, -6), (0.05, 0), (0.3, -2), (0.45, -14)])


CHARGE = ["D4 E4 A4 D5 E5 A5", "G4 A4 D5 G5 A5 D6"]


@anim("cue_charge", 2, 0.45, 0.16, gap=0.4, pitch=0.0, hp=200, fo=0.06)
def _(i):
    N = 0.45
    ns = CHARGE[i]
    return mix(arp("harp", ns, 0.065, 0.3, -10, 0),
               (gather(decay(chord("chime", ns.split()[-2:], N), 0.8), N, 0.05), 0, -3),
               (shaped(sparkle(N, OPEN[2:], 70, 0.25, 1), rising(N)), 0, -5),
               (shaped(L(sweep(noise(N, "pink"), 400, 3000, 1.5)), rising(N)), 0, -14))


@anim("cue_charge_frost", 2, 0.45, 0.16, gap=0.4, pitch=0.0, hp=400, lp=11000, fo=0.06, floor=0.3, tame=2.0)
def _(i):
    N = 0.45
    tree = ["vsco:BellTree_Stroke3_v1_Sum", "vcsl:BellTree_Stroke_3_Mid"][i]
    return mix(gather(S(tree, dur=N, p=-2 - i), N, 0.05),
               (shaped(bed("frz:freeze", [0.6, 1.0][i], N), rising(N)), 0, -4),
               (arp("glock", ["A6 D7 E7", "E6 A6 D7"][i], 0.12, 0.3, -6, 0), 0, -4))


@anim("cue_charge_storm", 2, 0.45, 0.16, gap=0.4, hp=150, fo=0.06)
def _(i):
    N = 0.45
    k, a = [("fs:188767", 0.2), ("fs:840628", 0.8)][i]
    return mix(shaped(sparks(N, 800, 600, 6500, 2.0, 11 + i), rising(N)),
               (shaped(bed("tiny:paralyzer-discharge-01", 0.15 * i, N, p=-10), rising(N)), 0, -4),
               (gather(hit(k, a, N, p=2), N, 0.05), 0, -6))


@anim("cue_vent", 2, 0.42, 0.15, gap=0.5, hp=500, lp=11000, floor=0.2, tame=2.0)
def _(i):
    x = [hit("fs:131302", 0.4, 0.42, p=-7, hp_=500), S("fs:234782", 0.55, None, p=-8, dur=0.42, hp_=500, fi=0.004)][i]
    return shaped(mix(x, (L(bp(noise(0.42, "pink"), 700, 3500)), 0, -10)), [(0, 0), (0.15, -2), (0.42, -16)])


@anim("cue_slam", 2, 0.32, 0.2, gap=0.4, hp=90)
def _(i):
    return mix(tap(["mw:wood_slam_01", "mw:wood_slam_04"][i], 0.3, p=-2, dec=0.35),
               (tap("mw:metal_slam_01", 0.28, p=-1 + 2 * i, dec=0.3), 0.004, -6),
               (tap(f"ki:impactPunch_heavy_00{i}", 0.2, p=4), 0, -8))


@anim("cue_cheer", 2, 0.55, 0.16, gap=2.5, pitch=0.04, hp=200, lp=6000, fi=0.01, fo=0.2)
def _(i):
    k, a, st = [("fs:521832", 0.08, 0.9), ("fs:764274", 0.4, 0.7)][i]
    return S(k, a, None, st=st, dur=0.55, thr=-20, fi=0.015, fo=0.22, hp_=200)


@anim("cue_drum", 2, 0.5, 0.2, gap=1.5, pitch=0.03, hp=70, fo=0.2)
def _(i):
    if i == 0:
        return mix(big_drum(0, 0.5), (tom(0, 0.4), 0, -5))
    return mix((tom(1, 0.3), 0, -3), (big_drum(1, 0.36), 0.14, 0), (tom(2, 0.3), 0.14, -6))


@anim("cue_bell", 1, 0.6, 0.16, gap=2.0, pitch=0.0, hp=250, fo=0.3)
def _(i):
    return decay(note("tubular", "D5", 0.6), 1.4)


@anim("cue_coins", 2, 0.42, 0.15, gap=1.0, hp=600, lp=10000, floor=0.25)
def _(i):
    return mix(decay(coins(i, 0.42, -3), 0.9), (S(["acc:coins-shake-02", "acc:coins-shake-06"][i], 0.1, None, p=-6, dur=0.35, hp_=800), 0, -6))


@anim("cue_bubble", 2, 0.45, 0.15, gap=0.6, hp=150, fi=0.005)
def _(i):
    return shaped(bed("wat:loop_bubbles_1", [3.5, 2.8][i], 0.45, p=[0, -2][i], fi=0.005), [(0, 0), (0.3, -2), (0.45, -12)])


@anim("cue_whoosh", 2, 0.26, 0.15, gap=0.3, hp=200, pitch=0.07)
def _(i):
    return mix(heave([0, 3][i], [2, -1][i], 0.26), (air(0.26, 400, 1600, 500, 0.4), 0, -8))


@anim("cue_horn", 1, 0.5, 0.18, gap=3.0, pitch=0.0, hp=150, lp=7000, fo=0.18, verb=-20)
def _(i):
    return mix((note("tpt_s", "A4", 0.12, rel=0.04), 0, -3),
               (brass("D5", 0.38, rel=0.18, inst="tpt"), 0.11, 0),
               (brass("D4", 0.38, rel=0.18), 0.11, -4))


# ---------- upper tiers ----------
@cue("bow_heavy", "D", 3, 0.32, gain=0.32, max=4, gap=0.06, pitch=0.05, hp=90, lp=11000)
def _(i):
    a, b = [(0, 4), (2, 3), (4, 1)][i]
    return mix(bowshot(a, -2.5, 0.3), (bowshot(b, -1, 0.28), 0.018 + 0.006 * i, -3),
               (L(decay(note("pizz", ["D3", "E3", "A2"][i], 0.25), 0.25)), 0.004, -9),
               (flight(i + 2, -3, 0.26, 0.09), 0.04, -8))


@cue("catapult_heavy", "C", 2, 0.72, gain=0.46, max=3, gap=0.12)
def _(i):
    rel, knock_at = [(19.61, 20.29), (32.15, 32.87)][i]
    return mix((hit("fs:479922", rel, 0.35, p=-3, fo=0.15), 0, -2),
               (creak(2, 0.25, -3 - i), 0, -8),
               (heave(i * 2 + 1, -7 + 2 * i, 0.45), 0.05, -2),
               (air(0.45, 160, 800, 250, 0.45), 0.05, -9),
               (hit("fs:479922", knock_at, 0.36, p=-3, dec=0.7), 0.36, 0),
               (hit("fs:675969", [3.79, 8.41][i], 0.3, p=-1, dec=0.4), 0.36, -5),
               (tap("mw:metal_slam_01", 0.25, p=-3), 0.365, -12))


@cue("beam", "C", 2, 0.58, gain=0.4, max=2, gap=0.15, pitch=0.0, hp=180, verb=-19, comp=False, fo=0.15)
def _(i):
    # a held stream of ringing bells over bowed vibes and a running harp
    N = 0.58
    hold = [(0, -3), (0.05, 0), (0.38, -2), (N, -16)]
    at, p, ns, run = [(0.1, -5, "D5 A5 E6", "D5 E5 A5 D6 E6 A5"), (2.9, -4, "A5 D6 E6", "G5 A5 D6 G6 D6 A5")][i]
    run = run.split()
    return mix(shaped(steady(S("vsco:fx_med_main", at, None, dur=N, p=p)), hold),
               (shaped(chord("vibes", ns, N, att=0.01, rel=0.05), hold), 0, -1),
               (shaped(arp("harp", [run[j % 6] for j in range(12)], 0.035, 0.25), hold), 0, -6),
               (shaped(air(N, 700, 2200, 1200, 0.3, 1.8), hold), 0, -10))


@cue("beam_hit", "D", 2, 0.45, gain=0.32, max=3, gap=0.08, pitch=0.0, hp=150, verb=-19)
def _(i):
    ns = ["A4 D5 A5 E6", "G4 D5 G5 D6"][i]
    return mix(decay(chord("harp", ns, 0.45), 0.7),
               (sparkle(0.25, OPEN[3:], 110, 0.3, -1), 0, -3),
               (S(["vsco:fx2_short_r01_main", "vsco:fx1_short_r01_main"][i], dur=0.45, p=-7, dec=0.6), 0, -5),
               (L(decay(bp(noise(0.3, "pink"), 400, 3000), 0.3)), 0, -9),
               (sub(180, 80, 0.2), 0, -12))


@cue("ballista_heavy", "C", 2, 0.58, gain=0.5, max=3, gap=0.12)
def _(i):
    return mix(torsion(i + 3, -6.5), (torsion(i, -4), 0.008, -6),
               (tap(f"ki:impactPlate_medium_00{i}", 0.25, p=-1), 0, -9),
               (sub(150, 60, 0.25), 0, -12),
               (heave(i + 1, -3, 0.5), 0.03, -3), (air(0.5, 400, 1600, 500, 0.3), 0.03, -10))


@cue("lob", "C", 2, 0.4, gain=0.36, max=3, gap=0.1, hp=70)
def _(i):
    pop = [S("bang:bang_03", dur=0.4, fo=0.2), S("bang:fw_03", p=-3, dur=0.4, fo=0.25)][i]
    return mix(pop, (sub(220, 90, 0.22), 0, -10),
               (tap("acc:bottle-glass-uncork-01", 0.2, p=5 - 2 * i, dec=0.25), 0, -10))


@cue("venom_hit", "E", 2, 0.3, gain=0.24, max=3, gap=0.07, pitch=0.06, hp=150)
def _(i):
    k, a = [("fs:534950", 0.18), ("fs:534953", 2.81)][i]
    return mix(hit(k, a, 0.14, dec=0.2),
               (S("wat:slime_06", p=2 * i, dur=0.28, thr=-20), 0.01, 0),
               (S("fs:237407", p=-6, dur=0.25, lp_=8000), 0.03, -8))


@cue("spit", "C", 2, 0.55, gain=0.4, max=2, gap=0.15, hp=90)
def _(i):
    burst = [(0, 0), (0.2, -2), (0.55, -18)]
    return mix(flame([1, 3][i], 0.55, 3), (shaped(blaze(i, 0.55, 3), burst), 0, -3),
               (S(["fsf:f1", "fsf:f3"][i], dur=0.5, hp_=100), 0, -6 + 3 * i),
               (S("cr:spit_01", p=-5 - i, dur=0.3, lp_=7000), 0, -11))


# ---------- meteor ----------
@cue("meteor_boom", "A", 1, 3.0, gain=0.8, max=1, gap=0.5, prio=2, pitch=0.0, hp=25, lp=2500, verb=None, comp=False,
     floor=0.12, fo=1.4, keep=True, fi=0.003)
def _(i):
    N = 3.0
    t = np.arange(n_(N)) / SR
    f = 34 + 60 * np.exp(-t / 0.18)
    ph = 2 * np.pi * np.cumsum(f) / SR
    drop = (np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph)) * np.exp(-t / 0.7)
    drop = L(fade(drop, 0.004, 0.5))
    tail = steady(bed("fs:483280", 1.0, N, p=-5, lp_=500), 0.3, 0.6)
    tail = tail * (1 + drift(len(tail), 6, 0.45))
    tail = L(body(tail, -6, 160))
    roll = L(lp(bed("vcsl:bassdrum_roll_ff", 2.0, N, p=-3), 400))
    return fit(mix(drop,
                   (S("vcsl:bassdrum_hit_ff", p=-4, dur=2.5, lp_=600), 0, -3),
                   (hit("fs:483280", 0.41, 1.5, p=-5, lp_=700, fo=1.0), 0, -5),
                   (shaped(tail, [(0, -10), (0.3, 0), (1.2, -5), (N, -24)]), 0, -4),
                   (shaped(roll, [(0, -12), (0.4, 0), (N, -26)]), 0, -9)), N)


ROCKS = ["bfh:rock_falling_02", "bfh:rock_falling_04", "bfh:rock_falling_08", "bfh:rock_breaking_03", "s2:stones_02", "rpg:stones_01"]


# the game starts this about 0.3 s after the impact
@cue("meteor_debris", "C", 1, 2.0, gain=0.45, max=1, gap=0.5, prio=2, pitch=0.03, hp=120, lp=11000, verb=-20, fo=0.6)
def _(i):
    N = 2.0
    r = np.random.default_rng(32)
    m = Mix(N)
    m.add(S("fs:488660", dur=2.0, p=-3, st=0.7, fo=0.6), 0, 0)
    m.add(S("fs:389618", p=-5, fo=0.4), 0.05, -3)
    m.add(S("bfh:rock_falling_01", p=-6, fo=0.3), 0.3, -6)
    m.add(S("bfh:rock_falling_03", p=-7, fo=0.3), 0.8, -8)
    for j in range(16):
        u = (j / 16) ** 1.4
        m.add(tap(pick(ROCKS, j * 5), 0.2, p=r.uniform(-9, -3), dec=0.25), 0.1 + u * 1.6 + r.uniform(0, 0.06), -6 - 12 * u - r.uniform(0, 4))
    fall_ = [(0, -6), (0.2, 0), (N, -20)]
    m.add(shaped(bed("fs:675736", 15.0, N, hp_=200), fall_), 0, -12)
    m.add(shaped(embers(2, N), fall_), 0, -9)
    m.add(shaped(hiss(1, N), fall_), 0, -16)
    return fit(m.x, N)


# up to five of these follow an impact within a second
@cue("meteor_burst", "B", 3, 0.8, gain=0.42, max=3, gap=0.16, prio=2, pitch=0.06, hp=60, verb=-19, fo=0.4)
def _(i):
    k, a, p = [("fs:251759", 0.09, 2), ("fs:674908", 0.02, 3), ("fs:674910", 12.66, 3)][i]
    return mix(hit(k, a, 0.8, p=p, dec=1.4, fo=0.4),
               (S(["bang:bang_01", "bang:bang_07", "bang:cannon_04"][i], dur=0.5, dec=0.6), 0, -5),
               (flame(i + 1, 0.75, 2), 0.02, -7))


@cue("meteor_aim", "D", 1, 1.2, gain=0.3, max=1, gap=0.3, prio=2, pitch=0.0, hp=50, lp=5000, verb=-16, comp=False,
     keep=True, fi=0.01, fo=0.5)
def _(i):
    N, T = 1.2, 0.4
    up = [(0, -16), (0.15, -6), (T, 0), (N, -14)]
    drag = [(0, 2), (T, 0), (N, -3)]  # time slowing down
    low = tape(mix(strings(1.5, att=0.02), (voices("D3", 1.5, 0.02, 0.05), 0, -3),
                   (note("horn", "A2", 1.5, 0.05, 0.02), 0, -8)), drag, N)
    wind = tape(steady(bed("fs:628850", 12.0, 1.5, hp_=150)), drag, N)
    return fit(mix(shaped(lp(low, 1800), up),
                   (gather(gong(T + 0.05, -5, soft=True, dec=1.4), T + 0.05, 0.1), 0, -6),
                   (shaped(sweep(wind, 0, 0, 2.0, pts=[(0, 1200), (T / N, 600), (1, 300)]), up), 0, -8),
                   (shaped(L(rumble(N, 200)), up), 0, -8)), N)


@cue("meteor_cancel", "E", 1, 0.5, gain=0.24, max=1, gap=0.2, prio=2, pitch=0.0, hp=100, lp=6000, verb=-18, fi=0.01, fo=0.25)
def _(i):
    N = 0.5
    down = [(0, -4), (0.06, 0), (N, -22)]
    breath = S("fs:615047", 1.5, None, p=-3, dur=N, fi=0.02)
    return mix(shaped(breath, down),
               (shaped(tape(strings(0.6, att=0.01), [(0, 0), (N, 3)], N), down), 0, -9),
               (decay(chord("chime", "A4 D5", N, att=0.01), 0.6), 0, -12))
