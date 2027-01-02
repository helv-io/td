"""Monster deaths and abilities, and the dragons."""
from sfx_lib import *  # noqa: F401,F403


def voice(key, dur, p=0.0, a=None, drop=0.0, **kw):
    """A creature's cry, optionally sagging in pitch as it dies."""
    kw.setdefault("thr", -26)
    kw.setdefault("fi", 0.004)
    kw.setdefault("fo", dur * 0.4)
    x = S(key, a, None, p=p, dur=dur, **kw)
    return L(fade(glide(x, 0, -drop), 0, dur * 0.2)) if drop else x


def bones(i=0, dur=0.55, p=0.0):
    """A skeleton coming apart."""
    k, a, q, st = pick([("fs:202102", 3.1, 3, 0.5), ("fs:202102", 1.0, 0, 0.5), ("fs:202091", 1.2, 0, 0.6)], i)
    return L(mix(S(k, a, None, p=p + q, st=st, dur=dur, hp_=200, thr=-24, fo=dur * 0.4),
                 (S("fs:381859", p=p - 4 - i % 3, dur=dur * 0.8, hp_=200), 0, -7)))


def dragon(at, dur, p=0.0, st=None):
    return hit("fs:479380", at, dur, p=p, st=st, fo=dur * 0.4, fi=0.01, thr=-20)


# ---------- deaths ----------
@cue("die_goblin", "D", 3, 0.36, max=3, gap=0.08, hp=200, lp=8000, gain=0.28)
def _(i):
    k, p = [("fs:736274", 0), ("gob:goblin-15", 1), ("cr:hurt_02", -2)][i]
    return mix(voice(k, 0.28, p, drop=2), (fall(i, 5, 0.14), 0.21, -11))


@cue("die_orc", "D", 3, 0.52, max=3, gap=0.1, hp=90)
def _(i):
    k, p = [("cr:monster_03", -1), ("cr:grunt_03", 0), ("cr2:roar_04", 1)][i]
    return mix(voice(k, 0.4, p, drop=1.5), (fall(i, 0, 0.25), 0.27, -4))


@cue("die_knight", "C", 2, 0.62, max=2, gap=0.12, hp=80, gain=0.45)
def _(i):
    other = [hit("fs:587442", 2.94, 0.6, p=-5), S("bfh:metal_falling_01", 0.15, None, p=-4, dur=0.6, thr=-20)][i]
    return mix(S("bfh:metal_falling_02", p=-6 + 2 * i, dur=0.62), (other, 0.03, -4 + 2 * i),
               (S("ad:chainmail2", p=-5, dur=0.55), 0.04, -7), (fall(i + 1, -2, 0.4), 0.0, -7))


@cue("die_warg", "D", 3, 0.4, max=2, gap=0.1, hp=250, lp=8000, gain=0.28)
def _(i):
    k, a, p = [("fs:752093", 2.68, -3), ("fs:495661", 0.14, -3), ("fs:160477", 0.75, -3)][i]
    return hit(k, a, 0.42, p=p, hp_=300, fi=0.008, fo=0.15, thr=-20)


@cue("die_bat", "E", 3, 0.28, max=2, gap=0.08, hp=800, lp=10000, gain=0.22)
def _(i):
    k, a, p = [("fs:788212", 0.4, 5), ("cr2:misc_17", 0.0, 3), ("fs:445958", 0.0, -9)][i]
    return voice(k, 0.28, p, a, drop=2)


@cue("die_wyvern", "C", 2, 0.72, max=2, gap=0.15, hp=200, lp=9000, gain=0.45)
def _(i):
    k, a, p = [("fs:675500", 2.29, 0), ("fs:788212", 0.3, -5)][i]
    return mix(voice(k, 0.75, p, a, drop=3, fo=0.35), (hit("fs:437968", 6.55, 0.6, p=-5 - i, fo=0.3), 0.02, -9))


@cue("die_troll", "B", 2, 1.05, pitch=0.04, gap=0.25)
def _(i):
    k, p = [("cr2:roar_06", -3), ("ad:giant2", -4)][i]
    return mix(voice(k, 0.8, p, drop=2.5),
               (hit("fs:504626", 0.42, 0.55, p=-4 - i), 0.55, 0),
               (thud(i, -3, 0.45), 0.55, -4), (sub(100, 40, 0.35), 0.55, -11),
               (S("fs:522098", p=-3, dur=0.5), 0.56, -10))


@cue("die_bones", "D", 3, 0.5, max=3, gap=0.08, hp=200, lp=10000)
def _(i):
    return bones(i, 0.5)


@cue("die_caster", "D", 1, 0.65, max=2, gap=0.12, hp=150, pitch=0.03)
def _(i):
    return mix(voice("cr2:monster_20", 0.62, 6, fo=0.35),
               (decay(arp("chime", "E6 A5 E5", 0.08, 0.4), 0.8), 0.1, -9),
               (sparkle(0.4, OPEN, 30, 0.3, -1), 0.1, -13))


@cue("die_ram", "B", 1, 1.35, pitch=0.03, gap=0.3, fo=0.5)
def _(i):
    return mix(hit("fs:139952", 0.75, 1.35, fo=0.5),
               (shape(hit("fs:487142", 3.55, 1.3), [(0, 1), (0.5, 0.7), (1.3, 0)]), 0.05, -5),
               (S("fs:562189", p=-5, dur=0.9), 0, -3),
               (hit("fs:675969", 3.79, 0.5, p=-3), 0, -6))


@cue("die_dragon", "A", 1, 2.7, fo=0.9, gap=1.0)
def _(i):
    cry = L(fade(glide(dragon(4.0, 1.7, 1, st=0.8), 0, -5), 0, 0.5))
    return mix(cry, (voice("fs:537883", 1.4, -3, drop=4, fo=0.6), 0.05, -7),
               (hit("fs:504626", 0.42, 0.9, p=-7), 1.3, 0),
               (boom(0, -2, 1.2), 1.3, -8), (stone(0, -6, 1.0), 1.3, -6), (sub(90, 35, 0.8), 1.3, -6),
               (arp("harp", "D4 A4 D5 E5 A5 D6 E6", 0.06, 1.1, -4, 0), 1.5, -6),
               (chord("vln", "A4 D5 E5", 1.3, att=0.3, rel=0.8), 1.5, -10),
               (glint(1, 1.2, -3), 1.55, -11), (sparkle(0.9, OPEN, 30, 0.5, 1), 1.55, -12))


# ---------- abilities ----------
@cue("heal", "D", 1, 0.85, max=2, gap=0.2, pitch=0.0, hp=150, verb=-20)
def _(i):
    rattle = shape(bed("vsco:maraca_shake", 3.5, 0.8, p=-6, lp_=7000), [(0, 1), (0.5, 0.8), (0.8, 0)])
    return mix(rattle, (arp("folk", "D4 E4 A4 D5 E5", 0.09, 0.5), 0.05, -3),
               (arp("chime", "A5 D6 E6", 0.14, 0.5), 0.15, -9))


@cue("raise", "C", 1, 1.2, max=2, gap=0.3, pitch=0.0, hp=70, verb=-15, fi=0.004, gain=0.42)
def _(i):
    up = [(0, 0.25), (0.75, 1), (1.2, 0)]
    return mix(shape(bed("gb:ghostbreath", 0.8, 1.2, p=-2), up),
               (shape(bed("fs:339827", 1.5, 1.2, hp_=300), up), 0, -4),
               (shape(chord("ctrem", "D3 A3", 1.2, att=0.05), up), 0, -5),
               (shape(chord("trem", "E5 A5", 1.2, att=0.05), up), 0, -10),
               (L(rev(S("vsco:gongHit_mf", dur=0.8, fo=0.5))), 0, -12),
               (air(1.1, 400, 2000, 800, 0.65), 0.05, -12))


@cue("rise", "D", 1, 0.6, max=2, gap=0.15, hp=200, lp=10000)
def _(i):
    gather = shape(S("fs:202102", 3.6, None, p=4, st=0.5, dur=0.5, hp_=200, thr=-24, fo=0.02), [(0, 0.35), (0.48, 1)])
    return mix(L(gather), (L(fade(rev(bones(2, 0.45, 1)), 0.1, 0.01)), 0.03, -6),
               (hit("fs:202091", 0.73, 0.12), 0.48, -2))


@cue("ram", "B", 2, 0.9, pitch=0.04, gap=0.25, gain=0.68)
def _(i):
    return mix(hit("fs:675969", [2.23, 6.89][i], 0.8, p=-2),
               (S(["mw:wood_slam_01", "mw:wood_slam_04"][i], p=-5, dur=0.5), 0, -4),
               (sub(100, 40, 0.5), 0, -8),
               (S("fs:562189", p=-6 - i, dur=0.8), 0.03, -7),
               (hit("fs:487128", [4.85, 3.55][i], 0.8, fo=0.5), 0.1, -9))


# ---------- dragons ----------
@cue("inhale", "B", 1, 1.5, max=1, gap=0.5, prio=3, fo=0.12, fi=0.004, verb=-20, keep=True)
def _(i):
    up = [(0, 0.2), (0.7, 0.55), (1.4, 1), (1.5, 0.8)]
    breath = S("fs:615047", 0.25, 1.2, p=-7, st=1.08, dur=1.5, fi=0.02, fo=0.1, raw_=True)
    return fit(mix(shape(breath, up),
                   (shape(S("fs:608216", 0.05, 0.6, p=-12, st=1.4, dur=1.5, fi=0.02, raw_=True), up), 0, -6),
                   (shape(bed("fs:675512", 1.8, 1.5, p=-4, lp_=900), up), 0, -9),
                   (shape(L(rumble(1.5, 260)), up), 0, -10),
                   (L(riser(1.5, 300, 2500)), 0, -15)), 1.5)


@cue("roar", "A", 2, 1.8, pitch=0.03, gap=1.0, fo=0.6)
def _(i):
    if i == 0:
        return mix(dragon(0.07, 1.8, -1, st=0.85), (voice("fs:537883", 1.6, -4, fo=0.7), 0.03, -6),
                   (hit("fs:223978", 4.16, 1.4, p=-4, fo=0.6), 0.05, -8))
    return mix(dragon(36.81, 1.8, -3, st=0.85), (hit("fs:675512", 1.68, 1.7, p=-1, fo=0.6), 0.03, -4),
               (hit("fs:675521", 18.44, 1.6, p=-6, fo=0.6), 0.05, -8))


@cue("rage", "A", 1, 2.0, gap=1.0, fo=0.6)
def _(i):
    x = mix(dragon(21.45, 2.1, 1, st=0.8),
            (hit("fs:675521", 2.86, 2.0, p=-4, fo=0.7), 0.05, -3),
            (voice("fs:537883", 1.8, -1, fo=0.7), 0.0, -4),
            (hit("fs:223978", 7.48, 1.5, p=-2, fo=0.6), 0.05, -7))
    return drive(x, 2.2)


@cue("breath", "A", 1, 1.5, pitch=0.04, gap=1.0, fo=0.5)
def _(i):
    hold = [(0, 0.6), (0.15, 1), (0.9, 0.85), (1.5, 0)]
    return mix(shape(bed("fs:483307", 2.0, 1.5, p=-1, hp_=70), hold),
               (shape(S("fsf:f18", dur=1.5, hp_=80), hold), 0, -3),
               (flame(3, 1.4, -2), 0, -4),
               (shape(hit("fs:479298", 11.5, 1.5), hold), 0, -8),
               (shape(embers(0, 1.5), hold), 0, -10))
