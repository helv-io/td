"""Towers firing, impacts, melee and spells."""
from sfx_lib import *  # noqa: F401,F403


# ---------- towers firing ----------
@cue("bow", "D", 4, 0.25, max=4, gap=0.05, pitch=0.06, hp=110, lp=11000, gain=0.28)
def _(i):
    return bowshot([0, 2, 4, 1][i], [0, 0.5, -1.5, -1][i], 0.25)


@cue("volley", "C", 2, 0.4, max=3, gap=0.15, verb=-24, hp=100, gain=0.42)
def _(i):
    offs = [(0, 0.05, 0.11), (0, 0.07, 0.1)][i]
    return mix(*[(bowshot(i * 2 + j, -2 - j * 0.7, 0.28), t, -j * 1.5) for j, t in enumerate(offs)])


@cue("crossbow", "D", 2, 0.25, max=3, gap=0.08, hp=150)
def _(i):
    snap = tap(pick(["fs:384905", "fs:384906", "fs:384905"], i), 0.14, p=[-3, -4][i], dec=0.16)
    return mix(snap, (tap(f"ki:impactWood_light_00{i}", 0.08, p=4), 0, -6),
               (hit(*pick(BOWS, i + 1), 0.15, p=2, hp_=150, dec=0.18), 0.005, -7),
               (flight(i + 2, 2, 0.2, 0.05), 0.02, -8),
               (shape(hiss(i, 0.2), [(0, 0), (0.05, 1), (0.2, 0)]), 0.04, -13))


@cue("catapult", "C", 2, 0.6, max=3, gap=0.12, gain=0.42)
def _(i):
    rel, knock_at = [(1.25, 1.93), (6.95, 7.63)][i]
    return mix((hit("fs:479922", rel, 0.3, fo=0.15), 0, -2),
               (creak([0, 2][i], 0.22, -5), 0, -9),
               (heave(i * 2, -5 - 2 * i, 0.36), 0.05, -3),
               (air(0.36, 200, 900, 300, 0.45), 0.05, -10),
               (hit("fs:479922", knock_at, 0.3, p=1.5 * i, dec=0.6), 0.3, 0),
               (tap(["mw:wood_slam_01", "fs:386228"][i], 0.25, p=-4), 0.3, -6))


@cue("trebuchet", "B", 1, 0.9, pitch=0.04, gap=0.2, gain=0.65, prio=1)
def _(i):
    rel, knock_at = (19.61, 20.29)
    return mix((creak(2, 0.3, -4 - i), 0, -6),
               (hit("fs:479922", rel, 0.4, p=-5, fo=0.2), 0.0, -3),
               (hit("fs:675969", 5.36, 0.35, p=-3, dec=0.4), 0.08, -3),
               (sub(100, 45, 0.35), 0.08, -10),
               (heave(i * 3, -9 + 2 * i, 0.65), 0.1, 0),
               (air(0.7, 150, 700, 200, 0.5, 2.0), 0.1, -6),
               (hit("fs:479922", knock_at, 0.35, p=-5, dec=0.5), 0.55, -3))


@cue("cannon", "B", 2, 0.9, pitch=0.05, gap=0.2, max=3, verb=-18, gain=0.62, prio=1)
def _(i):
    k, a, p = [("fs:675612", 0.02, 0), ("fs:675608", 0.24, 1)][i]
    return mix(hit(k, a, 0.9, p=p, dec=1.6, fo=0.45),
               (S(["bang:cannon_02", "bang:cannon_01"][i], p=-3, dur=0.5, dec=0.6), 0, -6),
               (sub(120, 45, 0.35), 0, -9))


MAGIC = ["D5 E5 A5 D6 E6", "E6 D6 A5 E5 D5", "G5 A5 D6 E6 G6"]


def arcane(notes, dur, i=0, step=0.025):
    """Warm shimmer from a harp glissando, a bell tree and bowed vibes."""
    ns = notes.split()
    return L(mix(arp("harp", ns, step, dur, -3, 0),
                 (glint(i, dur, -4), 0.0, -6),
                 (chord("vibes", [ns[0], ns[-1]], dur, att=0.05, rel=dur * 0.6), 0, -9)))


@cue("magic", "C", 3, 0.5, pitch=0.0, max=3, gap=0.08, verb=-17, hp=200, gain=0.4)
def _(i):
    return mix(decay(arcane(MAGIC[i], 0.5, i), 1.0, 0.08),
               (arp("glock", [midi(n) + 12 for n in MAGIC[i].split()[::2]], 0.05, 0.4), 0.01, -10),
               (air(0.4, 500, 2200, 800, 0.3, 1.8), 0, -15))


@cue("frost", "C", 2, 0.52, pitch=0.0, max=3, gap=0.1, verb=-17, hp=250, gain=0.4, tame=2, floor=0.3)
def _(i):
    ns = ["A6 E7 D7", "D7 A6 E6"][i]
    return mix(arp("glock", ns, 0.05, 0.5),
               (bed("vsco:windchimes_desc1", [0.5, 1.1][i], 0.52, p=-7, fi=0.01, fo=0.25, lp_=10000), 0, -2),
               (bed("frz:freeze", [0.6, 1.0][i], 0.55, fi=0.03, fo=0.25), 0, -7),
               (air(0.55, 1200, 4000, 2000, 0.35, 1.5), 0, -10))


@cue("thunder", "B", 2, 1.1, pitch=0.05, gap=0.2, max=2, verb=None, comp=False, gain=0.6, prio=1)
def _(i):
    k, a = [("fs:188767", 0.2), ("fs:840628", 0.8)][i]
    return hit(k, a, 1.1, fo=0.5)


def torsion(i, p):
    k, a = pick(BOWS, i)
    return L(mix(hit(k, a, 0.3, p=p, hp_=80),
                 (tap(pick(["fs:384915", "fs:384916", "fs:384917"], i), 0.2, p=p + 6, hp_=70), 0, -2),
                 (L(decay(note("pizz", midi("D3") + p, 0.35), 0.3)), 0, -5),
                 (tap(pick(["mw:wood_hit_07", "mw:wood_hammer_01", "mw:wood_close_02"], i), 0.2, p=p / 2), 0, -5)))


@cue("ballista", "C", 2, 0.48, max=3, gap=0.1, gain=0.45)
def _(i):
    return mix(torsion(i * 2, -5 - i), (heave(i * 2, -1, 0.4), 0.03, -4), (air(0.4, 500, 1800, 600, 0.3), 0.03, -10))


@cue("slayer", "B", 1, 0.7, pitch=0.04, gap=0.2, gain=0.62, prio=1)
def _(i):
    return mix(torsion(i + 1, -8), (sub(140, 50, 0.3), 0, -10),
               (tap("ki:impactPlate_heavy_000", 0.4, p=-2, dec=0.5), 0, -6),
               (anvil(i + 2, 0.5, -7), 0.005, -10),
               (heave(i + 1, -5, 0.6), 0.04, -3), (air(0.6, 300, 1300, 400, 0.3), 0.04, -9))


@cue("repeater", "D", 3, 0.16, max=4, gap=0.08, pitch=0.05, hp=150, gain=0.28)
def _(i):
    return mix(tap(["fs:384905", "fs:384906", "fs:384905"][i], 0.1, p=[-2, -4, -6][i], dec=0.1),
               (hit(*pick(BOWS, i * 2), 0.12, p=1 + i, hp_=150, dec=0.14), 0, -3),
               (tap(f"ki:impactWood_light_00{i}", 0.08, p=3), 0, -7),
               (S(["ow:Swish_1", "ow:Slash", "ow:Swish_2"][i], dur=0.14), 0.01, -8))


@cue("flask", "D", 2, 0.32, max=3, gap=0.08, hp=150)
def _(i):
    slosh = [S("wat:bubble_03", dur=0.3, hp_=200), S("wat:bubble_01", dur=0.3, p=2, hp_=200)][i]
    return mix(slosh, (swing(i, -3, 0.28), 0, -6), (air(0.3, 400, 1400, 500, 0.4), 0, -11))


# ---------- impacts ----------
@cue("arrow_hit", "E", 4, 0.15, max=4, gap=0.05, pitch=0.07, hp=120, gain=0.22)
def _(i):
    k, a = [("fs:534950", 0.18), ("fs:534955", 2.12), ("fs:534953", 2.81), ("fs:534951", 3.04)][i]
    return mix(hit(k, a, 0.15, dec=0.2), (tap(f"ki:impactPunch_medium_00{i}", 0.12, p=4), 0, -8))


@cue("clank", "D", 3, 0.26, max=3, gap=0.07, hp=300, lp=10000)
def _(i):
    k, p = [("fs:270589", -1), ("tiny:metal-hammer-hit-01", 2), ("fs:270588", -3)][i]
    return mix(tap(k, 0.26, p=p, dec=0.35),
               (tap(["fs:1426", "fs:1417", "fs:1422"][i], 0.2), 0, -6),
               (tap("mw:metal_hit_04", 0.2, p=-4 - i, dec=0.25), 0, -9))


@cue("block", "D", 3, 0.24, max=3, gap=0.07, hp=120)
def _(i):
    return mix(tap(["mw:wood_hit_05", "mw:wood_hammer_02", "fs:386228"][i], 0.24, p=[-2, 0, 2][i], dec=0.3),
               (hit("fs:534956", 0.11, 0.2, p=i - 1), 0, -3),
               (tap(f"ki:impactPlank_medium_00{i + 2}", 0.2, p=5), 0, -6))


@cue("bolt_hit", "C", 2, 0.36, max=3, gap=0.08, verb=-24)
def _(i):
    return mix(tap(["fs:452554", "fs:386224"][i], 0.36, p=-4, dec=0.45),
               (thud(i, 0, 0.3), 0, -5), (sub(130, 55, 0.25), 0, -12),
               (tap(["mw:wood_cracking_04", "bfh:wood_breaking_03"][i], 0.15, p=-5), 0.005, -10))


@cue("magic_hit", "D", 3, 0.38, pitch=0.0, max=3, gap=0.07, verb=-19, hp=200, gain=0.28)
def _(i):
    ns = ["D5 A5 E6", "E5 A5 D6", "G5 D6 A6"][i]
    return mix(decay(chord("harp", ns, 0.38), 0.6),
               (sparkle(0.2, OPEN[4:], 90, 0.25, -1), 0, -3),
               (S(["vsco:fx1_short_r01_main", "vsco:fx1_short_r02_main", "vsco:fx2_short_r01_main"][i], dur=0.38, p=-5, dec=0.5), 0, -6),
               (decay(chord("glock", [midi(n) + 12 for n in ns.split()[:2]], 0.35), 0.4), 0, -9))


@cue("frost_hit", "C", 2, 0.48, max=3, gap=0.1, hp=200, lp=12000, gain=0.4, floor=0.35)
def _(i):
    return mix(tap(["fs:719973", "ice:LedasLuzta"][i], 0.48, p=-1, dec=0.7),
               (tap("fs:422633", 0.4, p=-2 + 3 * i, dec=0.5), 0.005, -7))


@cue("freeze", "C", 1, 0.8, max=2, gap=0.2, hp=200, lp=12000, gain=0.4, fi=0.005)
def _(i):
    ice = shape(bed("fs:396447", 0.25, 0.8, hp_=250), [(0, 0.7), (0.4, 1), (0.8, 0.5)])
    grind = shape(bed("fs:452645", 2.0, 0.8, hp_=400), [(0, 0.4), (0.5, 1), (0.8, 0)])
    return mix(ice, (grind, 0, -8), (hit("fs:342546", 3.95, 0.25, p=-2), 0.45, -8))


@cue("boulder", "C", 2, 0.68, max=3, gap=0.1, gain=0.44)
def _(i):
    return mix(stone(i, -2, 0.68), (S(["fs:522099", "fs:711657"][i], dur=0.6), 0, -9))


@cue("quake", "B", 1, 1.15, pitch=0.04, gap=0.2, gain=0.65, prio=1)
def _(i):
    slide = shape(bed("fs:675736", 11.5, 1.1, p=-2, hp_=50), [(0, 1), (0.3, 0.6), (1.1, 0)])
    return mix(stone(3, -5, 1.0), (S("fs:703248", p=-3, dur=1.1, dec=1.6), 0, -3),
               (slide, 0.05, -5), (sub(90, 38, 0.6), 0, -7),
               (L(decay(rumble(1.1, 220), 1.5)), 0, -10), (rubble(i + 1, -6, 0.9), 0.15, -10))


@cue("explode", "B", 2, 1.0, pitch=0.05, gap=0.2, max=3, verb=-18, gain=0.62, prio=1)
def _(i):
    return mix(boom([1, 2][i], 1, 1.0),
               (S(["bang:bang_09", "bang:cannon_04"][i], p=-2, dur=0.5, dec=0.6), 0, -7),
               (flame(i + 1, 0.9), 0.03, -7), (sub(110, 42, 0.4), 0, -10))


@cue("pebble", "D", 2, 0.25, max=3, gap=0.06, hp=150, lp=8000, tame=5)
def _(i):
    return mix(tap(["s2:stones_02", "bfh:rock_falling_04"][i], 0.25, p=-6, dec=0.35),
               (tap("bfh:rock_falling_02", 0.2, p=i * 2 - 2), 0, -6))


@cue("shatter", "C", 2, 0.7, max=3, gap=0.1, hp=120, gain=0.42)
def _(i):
    fire = shape(hp(flame(1 + 2 * i, 0.6, 3), 200), [(0, 0.2), (0.12, 1), (0.6, 0)])
    return mix(glassbreak([0, 2][i], -1, 0.55), (L(fire), 0.1, -8),
               (shape(embers(i, 0.55), [(0, 1), (0.55, 0)]), 0.12, -10))


@cue("plague", "C", 1, 0.9, max=2, gap=0.15, hp=100, gain=0.42)
def _(i):
    bub = shape(bed("wat:loop_bubbles_1", 0.0, 0.8, p=-3 - i), [(0, 0.5), (0.2, 1), (0.8, 0)])
    return mix((glassbreak(1, -1, 0.4), 0, -2), (bub, 0.1, 0),
               (S("fs:202094", 0.5 + 0.4 * i, None, dur=0.78, fi=0.05, fo=0.4), 0.12, -5),
               (shape(hiss(i, 0.75), [(0, 0), (0.15, 1), (0.75, 0)]), 0.1, -9))


@cue("inferno", "C", 2, 0.95, max=2, gap=0.15, hp=80, gain=0.42)
def _(i):
    roar = shape(blaze(i, 0.95, 1 + 2 * i), [(0, 0.3), (0.12, 1), (0.4, 0.7), (0.95, 0)])
    return mix(flame([1, 3][i], 0.95), (roar, 0, -4),
               (shape(embers(i, 0.95), [(0, 1), (0.95, 0)]), 0, -8))


@cue("crit", "C", 1, 0.38, max=2, gap=0.12, hp=200, pitch=0.03, gain=0.42)
def _(i):
    snap = tap("vsco:slapstick1", 0.2, p=-2)
    return mix(snap, (tap("ad:metal-ringing", 0.38, p=-2, dec=0.5), 0, -3))


@cue("execute", "C", 1, 0.48, max=2, gap=0.12)
def _(i):
    return mix((swing(i, -6, 0.15), 0, -6),
               (tap("fs:452554", 0.4, p=-5, dec=0.5), 0.06, 0),
               (blade(i + 3, -8, 0.35), 0.06, -7), (thud(i + 2, -2, 0.35), 0.06, -4),
               (tap("tiny:apple-cut-01", 0.2, p=-4), 0.07, -8))


@cue("wildfire", "C", 2, 0.6, max=2, gap=0.12, hp=90)
def _(i):
    return mix(flame([1, 3][i], 0.6, 2), (S("fsf:f19", dur=0.6, p=2 * i, hp_=90), 0, -6))


# ---------- melee ----------
@cue("sword", "D", 4, 0.28, max=3, gap=0.07, hp=300, lp=10000, gain=0.28, floor=0.35)
def _(i):
    return mix(blade(i, -5 - (i % 2), 0.28), (swing(i, 0, 0.15), -0.03, -10),
               (tap(["fs:1416", "fs:1420", "fs:1423", "fs:1425"][i], 0.2), 0, -8))


@cue("cleave", "D", 3, 0.35, max=3, gap=0.08, hp=100)
def _(i):
    return mix((swing(i, -5, 0.15), 0, -6),
               (tap(["fs:452554", "fs:386223", "fs:537434"][i], 0.28, p=-2, dec=0.35), 0.06, 0),
               (tap(f"ki:impactPunch_medium_00{i}", 0.2), 0.06, -6), (blade(i + 4, -8, 0.2), 0.06, -12))


@cue("smite", "D", 2, 0.4, max=3, gap=0.08, pitch=0.0, hp=200, gain=0.3)
def _(i):
    return mix(blade(i * 2 + 1, -5, 0.3), (tap(f"ki:impactPlate_medium_00{i}", 0.25, p=3), 0, -6),
               (decay(note("chime", ["A5", "D6"][i], 0.4), 0.5), 0.01, -9),
               (decay(note("glock", ["A6", "D7"][i], 0.3), 0.35), 0.01, -16))


@cue("claw", "E", 3, 0.22, max=3, gap=0.08, hp=120, gain=0.22)
def _(i):
    return mix(tap(["bfh:hit_06", "bfh:hit_08", "ki:impactPunch_medium_002"][i], 0.22, p=1),
               (tap(["ki:impactPunch_medium_000", "mw:wood_hit_05", "bfh:hit_06"][i], 0.2, p=-2), 0.004, -5),
               (tap(f"ki:impactPlate_light_00{i}", 0.2, p=2), 0.005, -9))


@cue("smash", "C", 2, 0.52, max=2, gap=0.15)
def _(i):
    return mix(S(["fs:711657", "bfh:breaking_03"][i], p=-3, dur=0.52, dec=0.7),
               (S("fs:522098", p=-2 - i, dur=0.45, dec=0.6), 0, -5),
               (thud(i, -2, 0.4), 0, -6), (S("fs:562189", p=-4 - i, dur=0.45), 0.01, -8))


@cue("fallen", "D", 2, 0.5, max=2, gap=0.12, hp=100)
def _(i):
    metal = [S("bfh:metal_falling_02", p=-3, dur=0.5), hit("fs:587442", 2.94, 0.5, p=-2)][i]
    return mix(metal, (fall(i, 0, 0.4), 0, -5), (S("ad:chainmail2", p=-3 - i, dur=0.45), 0.03, -6))


@cue("mend", "D", 1, 0.75, pitch=0.0, max=1, gap=0.5, verb=-15, hp=200, fi=0.01)
def _(i):
    return mix(arp("chime", "D5 A5 E6", 0.09, 0.7, -4, 0, att=0.015),
               (chord("glass", "A5 D6", 0.8, att=0.15, rel=0.5), 0, -6),
               (arp("harp", "D5 E5 A5", 0.06, 0.6), 0.02, -8),
               (sparkle(0.5, OPEN[2:], 25, 0.35, 1), 0.1, -14))


# ---------- spells ----------
@cue("meteor", "A", 2, 1.8, pitch=0.03, max=2, gap=0.3, fo=0.9, verb=-15)
def _(i):
    return mix(boom([2, 3][i], -2, 1.9), (boom(0, -3 - i, 1.4), 0, -3),
               (hit("fs:483280", 0.41, 1.9, p=-i, fo=1.0, dec=2.6), 0.02, -6),
               (sub(100, 35, 0.9), 0, -7),
               (flame(3, 1.5, -2 - i), 0.05, -7),
               (shape(bed("fs:675736", [11, 14][i], 1.7, p=-3), [(0, 0.2), (0.3, 1), (1.7, 0)]), 0.15, -10),
               (stone(i, -4, 0.8), 0.0, -8))


@cue("ward", "A", 1, 1.5, verb=-11, fo=0.7, hp=70)
def _(i):
    return mix(note("tubular", "D5", 1.6), (note("tubular", "A4", 1.5), 0.0, -6),
               (voices("D3", 1.55, 0.2, 0.8), 0.03, 1), (voices("A3", 1.5, 0.25, 0.8, 3.5), 0.06, -3),
               (voices("D4", 1.4, 0.3, 0.8, 4.5), 0.1, -8),
               (brass("D3 A3 D4", 1.4, att=0.3, rel=0.8), 0.05, -8),
               (chord("vln", "A4 D5 E5", 1.4, att=0.3, rel=0.8), 0.1, -11),
               (arp("harp", "D4 A4 D5 E5 A5 D6", 0.05, 1.0), 0.0, -8),
               (sparkle(1.0, OPEN, 25, 0.5, 1), 0.1, -15))


@cue("interrupt", "B", 1, 0.72, max=1, gap=0.3, hp=150, pitch=0.0)
def _(i):
    return mix(tap("fs:719973", 0.6, p=-3, dec=0.8),
               (glassbreak(0, -3, 0.5), 0.005, -5),
               (decay(arp("harp", "E6 A5 E5 D5 A4", 0.03, 0.5), 0.9), 0.01, -4),
               (S("vsco:fx_med_main", 2.9, None, p=-4, dur=0.6, dec=0.8), 0.01, -7),
               (sparkle(0.4, OPEN[2:], 60, 0.3, -1), 0.03, -8),
               (sub(200, 60, 0.3), 0, -10))
