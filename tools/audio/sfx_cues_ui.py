"""Interface, building, economy and battle flow cues."""
from sfx_lib import *  # noqa: F401,F403

UI = dict(prio=2, max=2, gap=0.04)


# ---------- interface ----------
@cue("click", "E", 3, 0.11, pitch=0.02, hp=180, lp=7000, squash=5, **UI)
def _(i):
    t = tap(pick(["vcsl:wood_click_f_rr1", "vcsl:wood_click3_vl2", "vcsl:wood_click_f_rr2", "vcsl:wood_click3_vl1"], i),
            0.1, p=-6 - (i % 2), dec=0.1, lp_=3500)
    b = tap(pick(["mw:wood_hit_05", "mw:wood_hit_07", "bfh:wood_hit_01", "mw:wood_misc_08"], i), 0.08, p=3, dec=0.07)
    string = lp(decay(note("lute", pick(["A4", "A4", "D5", "A4"], i), 0.11), 0.14), 2200)
    return mix(t, (b, 0, -3), (L(string), 0.003, -12))


@cue("back", "E", 2, 0.15, pitch=0.02, hp=140, lp=5000, squash=5, **UI)
def _(i):
    t = tap(pick(["mw:wood_hit_07", "mw:wood_hit_05"], i), 0.14, p=-3, dec=0.14, lp_=2200)
    string = lp(decay(note("lute", pick(["D4", "E4"], i), 0.15), 0.18), 1500)
    return mix(t, (tap(f"ki:impactWood_light_00{i + 2}", 0.1, p=3), 0, -5), (L(string), 0.004, -11))


@cue("toggle", "E", 2, 0.14, pitch=0.03, hp=200, lp=8000, **UI)
def _(i):
    a = tap(pick(["vcsl:wood_click_f_rr1", "vcsl:wood_click_f_rr2"], i), 0.05, p=-3, dec=0.05)
    b = tap(pick(["mw:wood_close_02", "mw:wood_hit_03"], i), 0.1, p=2, dec=0.1)
    c = tap("k:metalLatch", 0.07, p=-5, lp_=5000)
    return mix((a, 0, -5), (b, 0.04 + 0.01 * i, 0), (c, 0.04 + 0.01 * i, -13))


@cue("select", "D", 2, 0.22, pitch=0.04, gain=0.28, lp=9000, hp=150, **UI)
def _(i):
    belt = S(["k:clothBelt2", "k:clothBelt"][i], dur=0.22, p=[0, -2][i], thr=-24, hp_=200)
    clink = tap(f"ki:impactMetal_light_00{i}", 0.16, p=-3 + i, dec=0.2, lp_=6000)
    return mix(belt, (S("k:handleSmallLeather", dur=0.18, p=2, hp_=200), 0, -8), (clink, 0.03, -8))


@cue("invalid", "D", 2, 0.28, pitch=0.0, hp=150, lp=4000, prio=2, max=1, gap=0.15)
def _(i):
    k1 = tap(pick(["mw:wood_hit_07", "mw:wood_hammer_01"], i), 0.11, p=-3, dec=0.12, lp_=2000)
    k2 = tap(pick(["mw:wood_hit_05", "mw:wood_hit_07"], i), 0.16, p=-5, dec=0.16, lp_=1600)
    s1 = L(lp(decay(note("lute", "E3", 0.13), 0.13), 1200))
    s2 = L(lp(decay(note("lute", "D3", 0.17), 0.17), 1000))
    return mix(k1, (s1, 0, -7), (k2, 0.11, -1), (s2, 0.11, -7))


@cue("page", "D", 2, 0.34, pitch=0.05, hp=250, lp=10000, **UI)
def _(i):
    src = [("bb:Page_Turn_Fast", 3.05, 0), ("rpg:book_02", 0.25, 0)][i]
    return S(src[0], src[1], None, p=src[2], dur=0.34, fi=0.01, thr=-24, hp_=250, lp_=8000)


@cue("book", "D", 1, 0.55, pitch=0.03, hp=90, verb=-22, **UI)
def _(i):
    return mix(S("k:bookPlace2", p=-4, dur=0.3),
               (S("k:bookOpen", p=-3, dur=0.2), 0.0, -4),
               (S("k:creak3", p=2, dur=0.2, hp_=300), 0.06, -14),
               (S("bb:Page_Turn_1", 1.15, None, dur=0.42, fi=0.03, hp_=300), 0.1, -3),
               (S("k:bookClose", p=-5, dur=0.2), 0.36, -8))


@cue("map", "C", 1, 0.65, pitch=0.03, hp=150, verb=-22, **UI)
def _(i):
    roll = bed("fs:202107", 1.25, 0.62, p=-1, fi=0.03, hp_=200)
    roll = shape(roll, [(0, 0.5), (0.25, 1), (0.62, 0.6)])
    return mix(roll, (S("k:bookFlip2", p=-3, dur=0.3, hp_=250), 0.0, -5),
               (air(0.5, 500, 2500, 900, 0.5), 0.02, -14),
               (S("k:bookPlace3", p=-2, dur=0.15), 0.48, -9))


@cue("dice", "D", 1, 0.65, pitch=0.04, hp=200, lp=10000, **UI)
def _(i):
    return mix(S("acc:dice-two-roll-02", p=-2, dur=0.65), (S("cas:dice-throw-3", dur=0.6), 0.0, -7))


@cue("door", "C", 1, 0.85, pitch=0.02, hp=60, squash=5, **UI)
def _(i):
    return S("fs:398749", 0.05, None, p=-3, dur=0.85, hp_=80, fo=0.3)


@cue("forge", "B", 1, 1.0, pitch=0.02, hp=80, verb=-20, **UI)
def _(i):
    return mix(anvil(0, 0.8), (anvil(2, 0.8), 0.3, -2),
               (shape(embers(0, 0.6), [(0, 0.2), (0.1, 1), (0.6, 0)]), 0.4, -15),
               (S("fs:237407", p=-5, dur=0.55, fi=0.05, lp_=8000), 0.45, -22))


@cue("star", "C", 1, 0.7, pitch=0.0, max=3, gap=0.1, prio=2, verb=-17, tame=1.5)
def _(i):
    # one note only: the game transposes it into a major triad
    return mix(decay(note("chime", "D5", 0.75), 1.2),
               (decay(note("glock", "D6", 0.7), 0.9), 0, -2),
               (decay(note("glock", "D7", 0.5), 0.6), 0, -12),
               (decay(note("tubular", "D5", 0.75), 1.0), 0, -9),
               (sub(200, 110, 0.15), 0, -13),
               (tap("ki:impactSoft_heavy_001", 0.12, p=9), 0, -13))


@cue("tally", "D", 1, 0.8, pitch=0.0, hp=300, lp=11000, **UI)
def _(i):
    m = Mix()
    scale = "D6 E6 F#6 A6 B6 D7".split()
    t = 0.0
    for j in range(12):
        tick = tap(pick(["acc:coinflip-01", "rpg:item_coins_01", "acc:coinflip-03"], j), 0.07, p=-6 + j * 0.5, dec=0.08, hp_=800)
        m.add(tick, t, -4 + j * 0.3)
        m.add(decay(note("glock", scale[j // 2], 0.15), 0.15), t, -13)
        t += 0.075 - j * 0.003
    return m


@cue("achieve", "B", 1, 1.2, verb=-14, **UI)
def _(i):
    return mix(arp("harp", "D4 F#4 A4 D5 E5 F#5 A5", 0.055, 1.0, -6, 0),
               (arp("lute", "D4 A4 D5", 0.11, 0.8), 0, -8),
               (note("chime", "D6", 1.0), 0.36, -5),
               (note("tubular", "D5", 1.0), 0.36, -10),
               (note("glock", "A6", 0.9), 0.40, -10),
               (sparkle(0.5, MAJOR, 30, 0.4, 1), 0.3, -14))


@cue("ready", "D", 1, 0.55, pitch=0.0, verb=-16, prio=2, max=1, gap=0.3, fi=0.01)
def _(i):
    return mix(arp("chime", "A5 D6 E6", 0.08, 0.5, -5, 0, att=0.008),
               (arp("harp", "A5 D6 E6", 0.08, 0.4, -5, 0), 0.0, -6),
               (arp("glock", "A6 D7", 0.08, 0.4, att=0.01), 0.08, -13),
               (sparkle(0.3, OPEN[3:], 30, 0.3, 1), 0.05, -16))


@cue("aim", "D", 1, 0.42, pitch=0.03, hp=100, **UI)
def _(i):
    return mix(flame(1, 0.42, 2), (sparkle(0.25, OPEN[4:], 40, 0.2, 1), 0.06, -18))


# ---------- building and economy ----------
@cue("build", "B", 2, 0.6, pitch=0.03, hp=60, verb=-20, gap=0.1)
def _(i):
    t1 = 0.24 + 0.02 * i
    return mix(S(pick(["mw:wood_slam_01", "mw:wood_slam_04", "mw:wood_slam_02"], i), p=-4, dur=0.3),
               (thud(i, 2, 0.3), 0, -6),
               (sub(130, 60, 0.22), 0, -12),
               (hit("fs:675741", pick([0.21, 2.64, 4.54], i), 0.3, p=2, hp_=150), 0.0, -7),
               (knock(i, -1), t1, -3),
               (knock(i + 1, 0), t1 + 0.15, -2),
               (S(pick(["bfh:rock_falling_02", "rpg:stones_01", "bfh:rock_falling_08"], i), p=-5, dur=0.4, lp_=5000), 0.04, -12),
               (L(decay(lp(noise(0.5, "pink"), 1500), 0.5)), 0.02, -18))


@cue("upgrade", "B", 2, 0.8, verb=-16, gap=0.1)
def _(i):
    run = ["D4 A4 D5 E5 A5", "G3 D4 G4 A4 D5 G5"][i]
    return mix((anvil(i + 2, 0.5), 0, -3), (knock(i), 0, -6),
               (arp("harp", run, 0.06, 0.7, -5, 0), 0.08, 0),
               (arp("lute", run, 0.06, 0.5, -5, 0), 0.08, [-8, -2][i]),
               (note("chime", ["A5", "D6"][i], 0.5), 0.36, -8),
               (sparkle(0.35, OPEN, 30, 0.3, 1), 0.25, -15))


@cue("specialize", "B", 1, 1.3, verb=-13, max=1)
def _(i):
    return mix(anvil(1, 1.0, -2), (sub(140, 55, 0.4), 0, -8),
               (brass("D3 A3 D4", 1.2, att=0.25, rel=0.6), 0.15, -2),
               (brass("A4 D5", 1.1, att=0.3, rel=0.6, inst="tpt"), 0.25, -9),
               (brass("D3", 1.2, att=0.2, rel=0.6, inst="tbn"), 0.15, -7),
               (arp("harp", "D5 E5 A5 D6 E6", 0.05, 0.8), 0.3, -8),
               (S("vsco:BellTree_Stroke3_v1_Sum", p=-3, dur=1.0, lp_=9000), 0.35, -14),
               (sparkle(0.7, OPEN, 30, 0.4, 1), 0.35, -13))


@cue("sell", "C", 1, 0.6, pitch=0.03, prio=2, max=2, verb=-22)
def _(i):
    wood = S("mw:wood_falling_02", p=-4, dur=0.4)
    return mix(wood, (knock(i, -5, 0.25), 0, -4), (thud(i, 3, 0.2), 0.02, -9),
               (coins(i, 0.5), 0.16, -1))


@cue("banner", "B", 1, 1.0, verb=-15)
def _(i):
    flap = bed("fs:701647", 9.8, 0.5, fi=0.01, fo=0.25, hp_=200)
    return mix((flap, 0, -6), (S("ad:cloth", p=-2, dur=0.3), 0, -6),
               (note("tpt_s", "A4", 0.2), 0.1, -1), (note("horn_s", "A3", 0.2), 0.1, -4),
               (brass("D5", 0.75, rel=0.35, inst="tpt"), 0.24, 0),
               (brass("D4 A3", 0.75, rel=0.35), 0.24, -3),
               (brass("D3", 0.7, rel=0.35, inst="tbn"), 0.24, -9))


@cue("muster", "C", 1, 0.75, pitch=0.02, prio=2, max=2, verb=-19)
def _(i):
    return mix(draw_sword(0.5),
               (S("wpn:sword-table-leg-scrape-04", 0.08, None, dur=0.4, hp_=800, lp_=8000), 0.09, -7),
               (S("fs:384887", dur=0.3), 0.05, -6), (S("fs:384883", dur=0.3), 0.24, -6),
               (S("wpn:boots-leather-jump-01", dur=0.25), 0.24, -8),
               (tom(0, 0.35, 2), 0.4, -3), (S("vcsl:RopeSnare_low_sn_Main_vl3_rr1", p=-2, dur=0.3), 0.4, -6))


@cue("rally", "C", 2, 0.4, gain=0.42, prio=2, max=2, gap=0.12, verb=None, hp=80)
def _(i):
    a, b = [("fs:384887", "fs:384883"), ("fs:384886", "fs:384881")][i]
    return mix(S(a, dur=0.25), (S(b, dur=0.25), 0.15, -1),
               (S(f"wpn:boots-leather-step-0{i + 1}", dur=0.2), 0, -5),
               (S(f"wpn:boots-leather-step-0{i + 2}", dur=0.2), 0.15, -6),
               (jingle(i, 0.35), 0.01, -5))


@cue("coin", "E", 3, 0.22, gain=0.2, max=3, gap=0.07, pitch=0.05, hp=1000, lp=11000, tame=2.5, squash=6, floor=0.15)
def _(i):
    src = [("fs:163452", 0.0, -7), ("acc:coins-shake-02", 0.2, -6), ("acc:coins-shake-06", 0.08, -7)][i]
    c = S(src[0], src[1], None, p=src[2], dur=0.22, thr=-20, dec=0.35, hp_=1200)
    ring = tap(pick(["acc:coinflip-03", "acc:coinflip-02"], i), 0.18, p=-1 + i, dec=0.25, hp_=1500)
    return mix(c, (ring, 0.0, -5))


@cue("coins", "C", 2, 0.62, pitch=0.04, hp=300, lp=12000, tame=2, max=2, gap=0.15, prio=2, floor=0.15)
def _(i):
    return mix(coins(i, 0.7), (S(pick(["acc:coins-shake-03", "acc:coins-shake-04"], i), p=-6, dur=0.6, hp_=800), 0.03, -6),
               (S("fs:163452", p=-6, dur=0.3, hp_=1200), 0.0, -9))


@cue("chest_appear", "C", 1, 0.85, pitch=0.0, verb=-14, prio=2, max=1)
def _(i):
    return mix(arp("glock", "A5 D6 E6 A6", 0.07, 0.7, -6, 0),
               (arp("chime", "D5 A5 E6", 0.1, 0.8), 0.0, -5),
               (S("vsco:BellTree_Stroke3_v1_Sum", p=-2, dur=0.9, lp_=9000), 0.1, -10),
               (sparkle(0.6, OPEN, 40, 0.4, 1), 0.0, -8),
               (note("glass", "A5", 0.8, att=0.15, rel=0.5), 0.05, -12))


@cue("chest_open", "B", 1, 1.15, verb=-16, max=1)
def _(i):
    return mix((S("k:metalLatch", p=-5, dur=0.15), 0, -6),
               (S("fs:202092", 0.15, None, dur=0.7, hp_=100), 0.0, -2),
               (creak(0, 0.35, 0), 0.05, -6),
               (coins(2, 1.0, -3), 0.3, 0), (coins(0, 0.8), 0.36, -4),
               (arp("glock", "D6 E6 G6 A6 D7", 0.06, 0.6), 0.38, -11),
               (sparkle(0.6, OPEN, 30, 0.35, 1), 0.4, -14))


@cue("caravan", "C", 1, 1.15, pitch=0.02, verb=-18, prio=2, max=1, fi=0.01)
def _(i):
    cart = bed("fs:631829", 10.3, 1.25, fi=0.02, hp_=120)
    wheels = bed("fs:482766", 1.0, 1.25, fi=0.02, hp_=150)
    m = Mix().add(cart).add(wheels, 0, -5)
    for j, t in enumerate([0.05, 0.3, 0.55, 0.8]):
        m.add(S(f"vcsl:Sleighbells_Hit_rr{j % 2 + 1}_Mid", p=-6, dur=0.35, lp_=7000), t, -8 - (j % 2) * 3)
    m.add(decay(note("chime", "A5", 0.7), 0.8), 0.08, -12)
    m.add(decay(note("chime", "D6", 0.6), 0.7), 0.33, -13)
    return m


@cue("loot", "B", 1, 1.3, verb=-16, max=1)
def _(i):
    return mix(S("fs:562189", p=-3, dur=0.8),
               (hit("fs:487132", 2.11, 0.8), 0.0, -4),
               (S("mw:wood_breaking_01", p=-4, dur=0.4), 0.0, -6),
               (thud(2, 0, 0.3), 0, -6),
               (coins(3, 1.1, -3), 0.22, 0), (coins(1, 1.0), 0.32, -3), (coins(0, 0.8, -2), 0.5, -5),
               (sparkle(0.7, OPEN, 30, 0.35, -1), 0.3, -15))


# ---------- waves and flow ----------
@cue("wave", "B", 2, 1.4, verb=-13, max=1, gap=1.0, prio=3)
def _(i):
    calls = [[("A3", 0.0, 0.3), ("D4", 0.28, 1.1)],
             [("D4", 0.0, 0.25), ("A3", 0.25, 1.1)]][i]
    drums = [[(0, "B", 0), (0.28, "B", -1), (0.85, "T", -6), (1.0, "B", -3)],
             [(0, "B", 0), (0.25, "B", 0), (0.8, "T", -5), (0.95, "B", -3)]][i]
    m = Mix()
    for n, t, d in calls:
        m.add(war_horn(n, d, rel=min(0.4, d * 0.5)), t + 0.03)
    return mix(L(m.x), (beat(drums), 0, [-3, -2][i]))


@cue("drums", "B", 1, 1.4, hp=50, verb=-14, max=1, gap=0.8, prio=3, pitch=0.0)
def _(i):
    pat = [(0, "B", 0), (0.28, "T", -3), (0.42, "T", -2), (0.56, "B", 0), (0.84, "H", -5), (0.93, "T", -3), (1.02, "B", 0)]
    return mix(beat(pat), (note("timp", "D3", 0.8), pat[-1][0], -6),
               (S("vsco:timpsnaretenor_ff", p=-3, dur=0.4), pat[-1][0], -8))


@cue("boss", "A", 1, 2.4, verb=-12, gap=2.0, fo=0.7)
def _(i):
    drums = [(0, "B", 0), (0.4, "B", -1), (0.8, "B", 0), (1.0, "T", -4), (1.2, "B", 0), (1.5, "T", -3), (1.66, "T", -3), (1.82, "B", 0)]
    roar = lp(S("fs:479380", 36.8, None, p=-4, dur=1.8, fi=0.3, fo=0.8, hp_=80), 1400)
    return mix((beat(drums), 0, -1),
               (war_horn("D3", 0.8, rel=0.2), 0.0, -2),
               (war_horn("A2", 0.45, rel=0.15), 0.8, -3),
               (war_horn("D3", 1.4, rel=0.6), 1.2, 0),
               (brass("D2 A2", 1.4, att=0.1, rel=0.6, inst="tuba"), 1.2, -6),
               (brass("D4", 1.3, att=0.3, rel=0.6, inst="tbn"), 1.25, -9),
               (L(reverb(roar, -6, 2.0)), 0.7, -7),
               (S("vsco:gongHit_f", dur=2.0, dec=2.5), 1.2, -12))


@cue("cleared", "C", 1, 1.0, pitch=0.0, verb=-16, prio=2, max=1, gap=0.5)
def _(i):
    seq = [("A4", 0, 0.5), ("G4", 0.12, 0.5), ("E4", 0.24, 0.5), ("D4 A4 D5", 0.4, 0.7)]
    return mix(phrase("lute", seq), (phrase("folk", seq), 0.01, -6),
               (coins(i, 0.5), 0.45, -9),
               (note("chime", "D6", 0.6), 0.42, -12))


@cue("leak", "B", 2, 0.68, verb=-16, max=1, gap=0.4, prio=3)
def _(i):
    gate_ = hit("fs:675969", [2.23, 6.89][i], 0.5, p=-1)
    alarm = phrase("tbn", [("A2 D3", 0, 0.2), ("G2 D3" if i else "A2 D3", 0.22, 0.45)], rel=0.2)
    return mix(gate_, (S(pick(["mw:wood_slam_01", "mw:wood_slam_03"], i), p=-5, dur=0.4), 0, -3),
               (sub(110, 50, 0.3), 0, -10),
               (S("mw:wood_cracking_04", p=-5, dur=0.2), 0.01, -10),
               (L(drive(alarm, 2.0)), 0.08, -3),
               (note("horn", "D3", 0.6, rel=0.3), 0.1, -8))


@cue("boon_open", "C", 1, 0.9, pitch=0.0, verb=-15, prio=2, max=1)
def _(i):
    m = Mix()
    for j, (k, a) in enumerate([("cas:card-slide-4", 0.03), ("cas:card-shove-1", 0.08), ("cas:card-place-2", 0.12)]):
        m.add(S(k, a, None, dur=0.22, hp_=300, thr=-20), j * 0.13, 0)
    m.add(S("cas:card-fan-1", 0.3, None, dur=0.4, hp_=300), 0.0, -8)
    m.add(arp("harp", "D4 A4 E5 A5 D6", 0.07, 0.8, -6, 0), 0.1, -5)
    m.add(chord("glass", "D5 A5", 0.9, att=0.25, rel=0.5), 0.1, -10)
    m.add(sparkle(0.6, OPEN, 30, 0.4, 1), 0.15, -11)
    return m


@cue("boon_pick", "B", 1, 1.15, verb=-13, max=1)
def _(i):
    return mix(chord("harp", "D3 A3 D4 E4 A4 D5 E5", 1.2, roll=0.025),
               (chord("chime", "D5 A5 E6", 1.2, roll=0.03), 0.05, -6),
               (chord("vln", "D4 A4 E5", 1.2, att=0.12, rel=0.7), 0.05, -8),
               (note("glock", "D7", 0.8), 0.18, -12),
               (sub(150, 70, 0.3), 0, -10),
               (sparkle(0.7, OPEN, 35, 0.4, 1), 0.1, -12))


@cue("unlock", "A", 1, 2.7, verb=-12, keep=True, fo=1.0, gap=1.0, comp=False)
def _(i):
    T = 0.55  # the prize lands here
    gl = "G3 A3 B3 D4 E4 G4 A4 B4 D5 E5 G5 A5 B5 D6"
    n = len(gl.split())
    m = Mix()
    m.add(arp("harp", gl, (T - 0.03) / n, 0.6, -8, 0), 0.0, -8)
    m.add(L(riser(T, 400, 5000)), 0.0, -20)
    m.add(brass("G3 D4", T, att=T * 0.9, rel=0.03), 0.0, -14)
    # the hit
    m.add(brass("G3 B3 D4 G4", 2.4, att=0.02, rel=1.4), T, -2)
    m.add(brass("G2 D3", 2.4, att=0.02, rel=1.4, inst="tbn"), T, -5)
    m.add(brass("G4 B4 D5", 2.2, att=0.03, rel=1.3, inst="tpt"), T, -8)
    m.add(chord("vln", "G4 B4 D5 G5", 2.4, att=0.05, rel=1.4), T, -8)
    m.add(chord("harp", "G2 D3 G3 B3 D4 G4 B4 D5 G5", 2.2, roll=0.015), T, -4)
    m.add(note("tubular", "G4", 2.4), T, -7)
    m.add(note("tubular", "D5", 2.2), T + 0.02, -10)
    m.add(arp("glock", "G6 B6 D7 G6", 0.09, 1.2), T + 0.05, -11)
    m.add(note("timp", "G2", 1.5), T, -2)
    m.add(big_drum(0, 1.2), T, -4)
    m.add(S("vcsl:cymbal_crash1_mf1", dur=2.2, dec=2.5, lp_=9000), T, -14)
    m.add(sparkle(1.4, "G5 A5 B5 D6 E6 G6 A6 B6".split(), 25, 0.5, -1), T + 0.1, -14)
    return m


@cue("march", "B", 1, 1.3, verb=-14, max=1, gap=0.5)
def _(i):
    return mix(draw_sword(0.6),
               (big_drum(1, 1.0), 0.3, -2), (tom(1), 0.3, -6),
               (war_horn("A3", 0.2, rel=0.08), 0.32, -3),
               (war_horn("D4", 0.85, rel=0.4), 0.5, 0),
               (big_drum(0, 0.85), 0.5, -5))
