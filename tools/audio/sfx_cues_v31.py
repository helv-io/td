"""Stings for the wave banner and the approach of a meteor. Each sting is a
layer that starts together with `wave`, `drums` or `boss` and fills the
register those leave open. Every cue here is tied to an animation, so it
keeps its timing: no leading trim and no pitch jitter."""
import numpy as np

from sfx_lib import *  # noqa: F401,F403

TIMED = dict(keep=True, pitch=0.0, prio=3)


# ---------- shared ----------
def ramp(x, pts):
    """Gain envelope from [(t, dB), ...]."""
    ts, gs = zip(*pts)
    return x * db(np.interp(np.arange(len(x)) / SR, ts, gs))


def shaped(x, pts):
    """A layer under a drawn envelope, back at the common loudness."""
    return L(ramp(x, pts))


def tape(x, pts, dur):
    """`dur` seconds of x played at a speed that follows [(t, semitones), ...]
    in output time, like a tape that runs up and then drags."""
    ts, ss = zip(*pts)
    r = 2 ** (np.interp(np.arange(n_(dur)) / SR, ts, ss) / 12)
    if r.max() > 1:
        x = lp(x, 20000 / r.max())
    pos = np.concatenate([[0], np.cumsum(r)[:-1]])
    return np.interp(pos, np.arange(len(x)), x, right=0.0)


def steady(x, win=0.15, amt=0.8):
    """Even out the loudness of a texture, so that an envelope drawn over it
    comes out as drawn."""
    e = env(kweight(x), win) + 1e-9
    return L(x * np.clip((np.mean(e) / e) ** amt, 0.25, 4.0))


def gather(x, dur, r=0.03):
    """A struck sound played backwards, so that it swells into its strike."""
    return L(fade(rev(fit(x, dur)), dur * 0.4, r))


def gong(dur, p=0.0, soft=False, **kw):
    """The gong, which rings just under D3, tuned to D3 (p=-5 gives A2). The
    softer strike is tuned a touch higher to suit short reversed swells."""
    key, tune = ("vsco:gongHit_mf", 0.7) if soft else ("vsco:gongHit_f", 0.6)
    return S(key, p=p + tune, dur=dur, **kw)


def strings(dur, **kw):
    """Low cello tremolo on D and A, read where both samples sit in tune."""
    return L(mix(note("ctrem", "D3", dur, skip=1.5, **kw), (note("ctrem", "A3", dur, skip=1.0, **kw), 0, -3)))


# ---------- wave banner ----------
def snap():
    """Heavy cloth cracking open as the banner unfurls."""
    flap = S("fs:701647", 8.40, 8.75, dur=0.22, raw_=True, fi=0.002, fo=0.1, hp_=400)
    return L(mix(L(highshelf(flap, 1500, 5)),
                 (tap("ad:cloth", 0.2, p=1, dec=0.3, hp_=450), 0.0, -6),
                 (S("ow:Classic_Swish_1", p=2, dur=0.15, hp_=700), 0.0, -12)))


def herald(n, dur, rel=0.5):
    """One trumpet: the bite of a staccato over a held note."""
    return L(mix(note("tpt", n, dur, rel, 0.006, skip=0.01), (note("tpt_s", n, min(dur, 0.4), skip=0.008), 0, -2)))


@cue("splash", "B", 1, 1.1, gain=0.52, max=1, gap=0.8, hp=180, verb=-14, tame=1.0, fo=0.32, **TIMED)
def _(i):
    T = 0.27  # the accent, between the second beats of the two `wave` takes
    m = Mix(1.1)
    m.add(snap(), 0, -5)
    # a rising pickup that lands on D5
    run = Mix()
    for n, t, d, g in [("E4", 0.05, 0.095, -2.5), ("G4", 0.12, 0.095, -1.2), ("A4", 0.19, 0.1, 0)]:
        run.add(note("tpt_s", n, d, rel=0.04, att=0.003), t, g)
    # an open fifth above `wave`, which holds D4 or A3
    hold = mix(herald("D5", 1.0), (herald("A4", 1.0), 0.004, -5),
               (note("horn_s", "D5", 0.4), 0, -9), (note("horn", "D4", 1.0, 0.5, 0.01, skip=0.04), 0.004, -12))
    hold = ramp(L(hold), [(0, 0), (0.1, -1), (0.28, -3.5), (0.85, -7)])
    call = mix((L(run.x), 0, -5.5), (hold, T, 0))
    m.add(L(eq(highshelf(call, 1600, 4), 420, -3, 0.8)), 0, 0)
    # a tight field drum: the cues underneath already carry the low end
    drum = mix(S("vsco:tenorH_ff_1", dur=0.4, dec=0.5, hp_=180),
               (S("vcsl:RopeSnare_low_sn_Main_vl3_rr1", dur=0.4, dec=0.5, hp_=250), 0, -3),
               (tap("vsco:timpsnaretenor_ff", 0.4, dec=0.5, hp_=180), 0, -5))
    m.add(L(drum), T, -3)
    # light sweeping across the banner around 0.5 s
    shine = mix(arp("harp", "A5 D6 E6 A6", 0.035, 0.5, -5, 0),
                (sparkle(0.22, "A6 D7 E7 A7".split(), 80, 0.3, 1), 0.0, -1),
                (arp("glock", "A6 D7", 0.07, 0.45, -3, 0, att=0.008), 0.04, -6),
                (glint(1, 0.5, -1, fi=0.06), 0.0, -6))
    m.add(L(decay(shine, 1.1, 0.15)), 0.45, -10)
    return fit(m.x, 1.1)


def growl(notes, dur, rel=0.2, fall=-8.0):
    """Gritty low brass that bites and then sinks by `fall` dB. Each voice is
    driven on its own and read from later in the sample than `boss` reads
    it, so the two do not cancel."""
    m = Mix()
    for j, n in enumerate(notes.split()):
        k = midi(n)
        v = mix(note("tbn", k, dur, rel, 0.01, skip=1.2),
                (note("tbn", k, dur, rel, 0.01, skip=2.6, cents=-10), 0.012, -5),
                (note("tbn_s", k, min(dur, 0.4), skip=0.015), 0, -1))
        m.add(L(drive(highshelf(v, 1000, 5), 3.0)), 0.004 * j, -2 * j)
    k = midi(notes.split()[0])
    m.add(L(drive(note("tuba", k - 12 if k >= 50 else k, dur, rel, 0.02, skip=1.0), 3.0)), 0, -4)
    m.add(note("horn", k, dur, rel, 0.02, skip=1.5, cents=8), 0.008, -7)
    x = m.x
    x = x + lp(hp(drive(x, 5.0), 1200), 4500) * 0.4
    return L(ramp(eq(x, 450, -4, 0.8), [(0, 0), (0.08, -1), (dur, fall)]))


@cue("splash_boss", "A", 1, 2.3, gain=0.6, max=1, gap=2.0, verb=-14, fo=0.6, **TIMED)
def _(i):
    T = 0.40  # the crest slams down on the second drum of `boss`
    m = Mix(2.3)
    # intake
    m.add(gather(gong(T, soft=True, dec=1.0), T), 0, -7)
    m.add(gather(S("vcsl:cymbal_crash1_mf1", p=-8, dur=T, lp_=4000), T), 0, -8)
    m.add(shaped(strings(T, att=0.03, rel=0.02), [(0, -20), (T, 0)]), 0, -7)
    # slam
    m.add(big_drum(0, 0.9, -4), T, -3)
    m.add(L(decay(note("timp", "D3", 1.0), 1.4)), T, -8)
    m.add(sub(110, 40, 0.7), T, -8)
    # the gong leads, lifted where `boss` is thin, with its bloom pulled
    # forward to the strike and a darker gong on A beneath
    g = eq(highshelf(lowshelf(gong(2.0), 220, -4), 700, 6), 1800, 3, 0.8)
    bloom = L(decay(bed("vsco:gongHit_f", 0.7, 2.0, p=0.6, hp_=700, fi=0.06), 3.0))
    g = mix(L(g), (gong(2.0, -5, soft=True, lp_=900), 0, -8), (bloom, 0.01, -6))
    m.add(shaped(g, [(0, 0), (0.4, 0), (1.9, -7)]), T, 0)
    clang = mix(S("tiny:metal-hammer-hit-01", p=-7, dur=0.7, hp_=200),
                (tap("ki:impactPlate_heavy_000", 0.4, p=-2, dec=0.5, hp_=150), 0, -6))
    m.add(L(decay(lp(clang, 4500), 0.9)), T, -10)
    # brass on the grid of `boss`: D, A at 0.8, D at 1.2
    m.add(growl("D3 A3", 0.42, 0.08), T, -3)
    m.add(growl("A2 E3", 0.42, 0.08), 0.8, -7)
    m.add(growl("D3 A3", 1.3, 0.8, -12), 1.2, -5.5)
    return fit(m.x, 2.3)


# ---------- meteor ----------
def texture(key, at, lo, dur=1.8):
    return steady(bed(key, at, dur, hp_=lo, fo=0.01))


@cue("meteor_fall", "B", 2, 1.3, gain=0.7, max=2, gap=0.2, comp=False, verb=None, hp=55, fi=0.01, fo=0.005, **TIMED)
def _(i):
    T, N = 0.8, 1.3  # time slows at T and the meteor lands at N
    K = (T + 0.14) / N  # where the drop has settled, as a share of the clip
    fire = mix(texture("fsf:f18", [0.3, 0.6][i], 110), (texture("fs:483307", [2.0, 5.0][i], 110), 0, -3),
               (texture("fs:483321", [2.0, 7.0][i], 500), 0, -5))
    wind = mix(texture("fs:479298", [11.8, 16.5][i], 200), (texture("fs:628850", [8.0, 24.0][i], 250), 0, -6))
    low = mix(texture("fs:483280", [4.0, 8.0][i], 90), (texture("fs:675736", [11.0, 13.0][i], 120), 0, -4))
    # flicker drawn on the tape slows down with it
    fire = fire * (1 + drift(len(fire), 22, 0.35))
    low = low * (1 + drift(len(low), 14, 0.4))
    run = [(0, -6), (T, 4), (T + 0.14, -8), (N, -12)]
    fire, wind = tape(fire, run, N), tape(wind, run, N)
    low = tape(low, [(0, -2), (T, 3), (T + 0.14, -4), (N, -8)], N)
    band = L(sweep(wind, 0, 0, 2.0, pts=[(0, 400), (T / N, 2800), (K, 700), (1, 500)]))
    rush = L(sweep(noise(N, "pink"), 0, 0, 1.5, pts=[(0, 500), (T / N, 4000), (K, 800), (1, 500)]))
    # harmonics of the rumble keep the muffled end audible on small speakers
    low = eq(body(low, -4, 220), 500, 4, 0.8)
    x = mix(L(highshelf(fire, 1500, 3)), (L(wind), 0, -5), (band, 0, -3),
            (ramp(rush, [(0, -8), (T, 0), (N, -6)]), 0, -11),
            (ramp(L(low), [(0, -12), (T, -8), (T + 0.15, 0)]), 0, -4))
    x = fit(reverb(x, -18, 0.8, tail=0), N)
    x = sweep(x, 0, 0, kind="lp", pts=[(0, 2500), (T / N, 13000), (K, 1200), (1, 900)])
    x = ramp(steady(x, 0.1, 0.75), [(0, -16), (0.4, -8), (T, 0), (T + 0.15, -7), (N, -7.5)])
    return fit(x, N)


@cue("meteor_call", "B", 1, 0.6, max=2, gap=0.2, gain=0.6, comp=False, verb=-12, hp=60, fi=0.01, fo=0.15, **TIMED)
def _(i):
    N, T = 0.6, 0.45  # the swell crests at T
    d = T + 0.04
    up = [(0, -20), (0.2, -11), (T, 0), (N, -9)]
    m = Mix(N)
    m.add(gather(S("vcsl:cymbal_crash1_mf1", p=-6, dur=d, lp_=5000), d, 0.08), 0, -5)
    m.add(gather(gong(d, -5, soft=True, dec=1.4), d, 0.08), 0, -4)
    m.add(shaped(strings(N, att=0.02, rel=0.08), up), 0, -3)
    m.add(shaped(mix(voices("D3", N, 0.02, 0.08), (voices("A2", N, 0.02, 0.08, 4.0), 0, -4)), up), 0, -5)
    # dark shimmer: chimes and a bell tree, both drawn in backwards
    m.add(gather(decay(chord("chime", "A4 D5 E5", d), 1.0), d, 0.08), 0, -8)
    m.add(gather(S("vsco:BellTree_Stroke3_v1_Sum", 0.2, None, p=-13, dur=d, lp_=4000, dec=1.0, raw_=True), d, 0.08), 0, -9)
    return fit(m.x, N)
