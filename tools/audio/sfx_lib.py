"""Source loading, sampled instruments, shared layers, the cue registry and
the mastering chain."""
import os
import re

import numpy as np

import sfx_dsp as D
from sfx_dsp import *  # noqa: F401,F403

# ---------- sources ----------
_resolve = None
_cache = {}
USED = {}
_current = [None]


def set_resolver(fn):
    global _resolve
    _resolve = fn


def known(key):
    """Whether a source is available. Instrument tables may list more notes
    than the manifest carries."""
    return getattr(_resolve, "has", lambda k: True)(key)


def raw(key):
    USED.setdefault(key, set()).add(_current[0])
    if key not in _cache:
        x = D.decode(_resolve(key))
        _cache[key] = x - np.mean(x) if len(x) else x
    return _cache[key]


def S(key, a=None, b=None, p=0.0, dur=None, fi=0.002, fo=None, hp_=None, lp_=None, rev_=False, thr=-36.0,
      st=None, dec=None, raw_=False):
    """Load a layer. a, b cut the source (seconds); leading silence is then
    trimmed unless raw_. p transposes in semitones (varispeed), st stretches
    time, dur caps the length, fo is the fade out, dec imposes a decay.
    Every layer comes back at the same loudness so mix gains compare."""
    x = raw(key)
    if a is not None or b is not None:
        x = D.cut(x, a or 0.0, b)
    ratio = 2 ** (p / 12.0)
    if hp_:
        x = D.hp(x, hp_ / ratio)
    if not raw_:
        x = D.trim(x, thr, 0.002, tail=-55)
    k = ratio / (st or 1.0)
    if dur is not None:
        x = x[:D.n_(dur * k) + 64]
    if p:
        x = D.pitch(x, p)
    if st:
        x = D.stretch(x, st)
    if rev_:
        x = D.rev(x)
    if dur is not None:
        x = x[:D.n_(dur)]
    if lp_:
        x = D.lp(x, lp_)
    if dec:
        x = D.decay(x, dec)
    if fo is None:
        fo = min(0.3 * len(x) / SR, 0.2) if (dur is not None or b is not None) else 0.01
    x = D.fade(x, fi, fo)
    return D.lnorm(x, -20.0)


def L(x):
    """Bring a synthesized layer to the common layer loudness."""
    return D.lnorm(x, -20.0)


def hit(key, at, dur, **kw):
    """A slice of `dur` seconds that starts just before `at` in the source."""
    k = 2 ** (kw.get("p", 0) / 12.0) / (kw.get("st") or 1.0)
    kw.setdefault("thr", -24.0)
    return S(key, max(0, at - 0.03), at + dur * k + 0.1, dur=dur, **kw)


def bed(key, at, dur, **kw):
    """An untrimmed slice of a longer texture."""
    k = 2 ** (kw.get("p", 0) / 12.0) / (kw.get("st") or 1.0)
    kw.setdefault("fi", 0.01)
    return S(key, at, at + dur * k + 0.02, dur=dur, raw_=True, **kw)


def tap(key, dur=0.15, lead=0.004, **kw):
    """A percussive slice that starts right at its main transient."""
    x = raw(key)
    e = D.env(x, 0.002)
    i = int(np.argmax(e > e.max() * 0.35))
    k = 2 ** (kw.get("p", 0) / 12.0)
    a = max(0.0, i / SR - lead * k)
    kw.setdefault("dec", dur * 1.3)
    kw.setdefault("fi", 0.001)
    return S(key, a, a + dur * k + 0.02, dur=dur, raw_=True, **kw)


def pk(x):
    """Time of the loudest moment."""
    return float(np.argmax(D.env(x, 0.01))) / SR


# ---------- instruments ----------
_NOTE = re.compile(r"(?:^|_)([A-G]#?\d)(?:_|$)")
INSTR = {}


def instrument(name, keys, octave=12, fixed=None, tune=True, att=0.0, skip=0.0):
    """Register sampled notes. octave corrects the labelling convention."""
    table = []
    for k in keys:
        if fixed and k in fixed:
            m = fixed[k]
        else:
            m = D.midi(_NOTE.search(k.split(":")[1])[1]) + octave
        table.append((m, k))
    INSTR[name] = dict(table=sorted(table), tune=tune, att=att, skip=skip)


_tuned = {}


def _measure(x, m):
    """Fine tuning offset in semitones of a sample near midi note m."""
    f0 = D.hz(m)
    seg = x[D.n_(0.08):D.n_(0.9)]
    if len(seg) < 4096:
        seg = x[:D.n_(0.9)]
    nfft = 1 << 18
    X = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), nfft))
    df = SR / nfft
    num = den = 0.0
    for h in range(1, 6):
        f = f0 * h
        if f > 6000:
            break
        lo, hi = int(f * 2 ** (-0.6 / 12) / df), int(f * 2 ** (0.6 / 12) / df) + 1
        i = lo + int(np.argmax(X[lo:hi]))
        if i in (lo, hi - 1):
            continue
        w = X[i]
        num += w * 12 * np.log2(i * df / f)
        den += w
    return num / den if den else 0.0


def note(inst, n, dur=None, rel=None, att=None, skip=None, cents=0.0):
    """Play note n on a sampled instrument."""
    I = INSTR[inst]
    m = D.midi(n)
    sm, key = min((t for t in I["table"] if known(t[1])), key=lambda t: (abs(t[0] - m), t[0] < m))
    x = raw(key)
    if key not in _tuned:
        y = D.trim(x, -40, 0.003)
        _tuned[key] = (y, _measure(y, sm) if I["tune"] else 0.0)
    y, off = _tuned[key]
    s = I["skip"] if skip is None else skip
    if s:
        y = y[D.n_(s):]
    semis = m - sm - off + cents / 100
    ratio = 2 ** (semis / 12)
    if dur is not None:
        y = y[:D.n_(dur * ratio) + 64]
    y = D.pitch(y, semis)
    if dur is not None:
        y = y[:D.n_(dur)]
        rel = min(0.4 * dur, 0.5) if rel is None else min(rel, 0.7 * dur)
    a = I["att"] if att is None else att
    return D.lnorm(D.fade(y, max(a, 0.002), rel or 0.05), -20.0)


def arp(inst, notes, step=0.07, dur=0.8, g0=0.0, g1=0.0, **kw):
    """Notes one after another."""
    notes = notes.split() if isinstance(notes, str) else notes
    m = Mix()
    for i, n in enumerate(notes):
        u = i / max(1, len(notes) - 1)
        m.add(note(inst, n, dur, **kw), i * step, g0 + (g1 - g0) * u)
    return L(m.x)


def chord(inst, notes, dur=1.0, roll=0.0, **kw):
    notes = notes.split() if isinstance(notes, str) else [notes] if np.isscalar(notes) else notes
    m = Mix()
    for i, n in enumerate(notes):
        m.add(note(inst, n, dur, **kw), i * roll)
    return L(m.x)


def phrase(inst, seq, **kw):
    """seq: [(note, at, dur[, gain]), ...]"""
    m = Mix()
    for s in seq:
        n, at, dur = s[:3]
        g = s[3] if len(s) > 3 else 0.0
        for nn in n.split():
            m.add(note(inst, nn, dur, **kw), at, g)
    return L(m.x)


# ---------- registry ----------
CUES = {}
LOOPS = {}
TIER = {"A": 1.0, "B": 0.75, "C": 0.5, "D": 0.32, "E": 0.2}
# mastering defaults per tier
STYLE = {
    "A": dict(hp=32, verb=-13, tame=1.5, max=1, gap=0.5, pitch=0.0, prio=3, comp=True),
    "B": dict(hp=40, verb=-16, tame=2.0, max=2, gap=0.15, pitch=0.0, prio=2, comp=True),
    "C": dict(hp=55, verb=None, tame=2.5, max=3, gap=0.08, pitch=0.05, prio=1, comp=True),
    "D": dict(hp=90, verb=None, tame=3.5, max=3, gap=0.06, pitch=0.06, prio=1, comp=False),
    "E": dict(hp=120, verb=None, tame=4.0, max=2, gap=0.06, pitch=0.05, prio=0, comp=False),
}


def cue(name, tier, n=1, dur=1.0, **kw):
    """Register fn(i) -> signal for variant i."""
    def deco(fn):
        c = dict(STYLE[tier], name=name, tier=tier, n=n, dur=dur, fn=fn, gain=TIER[tier], fo=None, lp=14000,
                 mid=0.0, keep=False, squash=7.0, fi=0.001, thr=-36.0, eq=(), floor=0.4)
        c.update(kw)
        CUES[name] = c
        return fn
    return deco


def loop(name, gain=0.2, length=11.0):
    def deco(fn):
        LOOPS[name] = dict(name=name, gain=gain, length=length, fn=fn)
        return fn
    return deco


TARGET = -18.0  # LUFS over the loudest 200 ms
CEIL = -2.3     # dBTP before encoding, leaving room for codec overshoot


def _bands(x):
    F = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1 / SR)
    t = F.sum() + 1e-20
    return F[f < 200].sum() / t, F[(f >= 200) & (f < 4000)].sum() / t, F[f >= 4000].sum() / t


def balance(x, floor):
    """Keep at least `floor` of the energy between 200 Hz and 4 kHz, so that
    every cue still reads on a phone speaker."""
    for _ in range(4):
        lo, mid, hi = _bands(x)
        if mid >= floor:
            break
        if lo >= hi:
            x = D.eq(D.lowshelf(D.body(x, -12), 160, -3), 600, 2, 0.7)
        else:
            x = D.eq(D.highshelf(x, 5000, -3), 2200, 2, 0.8)
    return x


def master(x, c):
    x = np.asarray(x, float)
    x = x - np.mean(x)
    x = D.hp(x, c["hp"], 2)
    if not c["keep"]:
        x = D.trim(x, c["thr"], 0.0015)
    if c["mid"]:
        x = D.eq(x, 700, c["mid"], 0.6)
    for f, g, q in c["eq"]:
        x = D.eq(x, f, g, q)
    if c["floor"]:
        x = balance(x, c["floor"])
    if c["tame"]:
        x = D.eq(x, 3300, -c["tame"], 0.9)
    x = D.lp(x, c["lp"], 2)
    if c["comp"]:
        x = D.comp(x, -14, 2.0, 0.012, 0.12)
    dur = c["dur"]
    x = x[:D.n_(dur)]
    if c["verb"] is not None:
        x = D.reverb(x, c["verb"], tail=dur)[:D.n_(dur)]
    fo = c["fo"] if c["fo"] is not None else min(max(0.25 * dur, 0.03), 0.8)
    x = D.fade(x, c["fi"], fo, 2.0)
    # Loudness with peak control. Very peaky clips give up at most `squash`
    # dB to the limiter; what is left over is made up in the playback gain.
    x = D.lnorm(x, TARGET)
    over = D.true_peak(x) - CEIL
    if over > c["squash"]:
        x = x * D.db(c["squash"] - over)
        over = c["squash"]
    goal = D.loudness(x)
    if over > 3:
        x = D.soften(x, over - 2)
    for _ in range(4):
        x = D.lnorm(x, goal)
        if D.true_peak(x) <= CEIL + 0.05:
            break
        x = D.limit(x, CEIL - 0.2)
    tp = D.true_peak(x)
    if tp > CEIL:
        x = x * D.db(CEIL - tp)
    return D.fade(x, 0.0005, 0.005)


def level(clips, gain):
    """Match the variants of a cue and return them with the playback gain
    that lands the cue on its intended loudness."""
    ls = [D.loudness(x) for x in clips]
    low = min(ls)
    clips = [x * D.db(low - l) for x, l in zip(clips, ls)]
    short = TARGET - low
    if short > 0.3:
        gain = min(1.0, gain * D.db(short))
    return clips, round(float(gain), 2)


def render(name, i):
    c = CUES[name]
    _current[0] = name
    D.seed(f"{name}/{i}")
    x = c["fn"](i)
    if isinstance(x, Mix):
        x = x.x
    return master(x, c)


def render_loop(name):
    c = LOOPS[name]
    _current[0] = name
    D.seed(name)
    x = c["fn"](c["length"])
    assert len(x) == D.n_(c["length"]), (name, len(x))
    x = x - np.mean(x)
    x = x * D.db(TARGET - 3 - D.loudness_avg(x))
    tp = D.true_peak(x)
    if tp > CEIL:
        x = D.circ(lambda y: D.limit(y, CEIL - 0.3, rel=0.1), x)
    return x


def _keys(prefix, fmt, notes):
    return [f"{prefix}:{fmt.format(n)}" for n in notes.split()]


# Most Versilian samples are labelled an octave low.
instrument("horn", _keys("vsco", "MOHorn_sus_{}_v3_1", "D#1 A#1 D2 F2 A2 C3"))
instrument("horn_s", _keys("vsco", "MOHorn_stac_{}_v3_rr1", "A#1 D2 F2 A2 C3 D4"))
instrument("tbn", _keys("vsco", "tenortbn_sus_{}_v3_1", "D#1 F1 A#1 D2 F2 C3 D#3"))
instrument("tbn_s", _keys("vsco", "tenortbn_stac_{}_v3_rr1", "A#1 F2 A#2 D3"))
instrument("tpt", _keys("vsco", "Sum_SHTrumpet_sus_{}_v3_rr1", "A2 C3 D#3 G3 A#3 D4 F4"))
instrument("tpt_s", _keys("vsco", "Sum_SHTrumpet_stac_{}_v3_rr1", "A2 D#3 F3 G3 A#3 D4"))
instrument("tuba", _keys("vsco", "Tuba3_sus_{}_v3_rr1_Mid", "D#1 F1 A#1 D2"))
instrument("harp", _keys("vsco", "KSHarp_{}_mf", "A2 C3 E3 G3 B3 D4 F4 A4 C5 E5 G5 B5 D6 F6 A6"), octave=0)
instrument("folk", _keys("vcsl", "EWHarp_Normal_{}_v3_RR1", "D2 F#2 G#2 C3 D3 E3 F#3 G#3 C4 D4 E4 F#4 G#4 C5 D5"))
instrument("lute", _keys("vcsl", "Strumstick_Finger_Str1_Main_{}_vl3_rr1", "D2 E2 G2")
           + _keys("vcsl", "Strumstick_Finger_Str2_Main_{}_vl3_rr1", "A2 B2 D3")
           + _keys("vcsl", "Strumstick_Finger_Str3_Main_{}_vl3_rr1", "E3 F#3 G3 A3 B3 D4 E4"))
instrument("chime", _keys("vcsl", "sus_{}_r01_main", "D3 E3 F#3 G#3 A4 C4 D4 E4 F#4 G#4 C5 D5 E5 F#5"))
instrument("glock", _keys("vcsl", "glock_medium_{}_01", "G4 C5 G5 C6 G6"))
instrument("tubular", ["vcsl:TB_hit_D4_v4_2", "vcsl:TB_hit_G4_v4_1", "vcsl:TB_hit_A4_v4_1", "vcsl:TB_hit_D5_v4_1"], octave=0, tune=False)
instrument("glass", _keys("vcsl", "{}", "glass1_D#4_Fast_1_main glass2_F#4_Fast_1_Main glass3_A#4_Fast_1_Main glass4_D5_Fast_1_Main"),
           fixed={"vcsl:glass3_A#4_Fast_1_Main": 82.6}, att=0.08, skip=0.5)
instrument("vibes", _keys("vcsl", "Vibes_bowed_{}_rr1_Main", "E3 G3 D4 A4 E5"), att=0.08, skip=1.0)
instrument("vln", _keys("vsco", "VlnEns_susVib_{}_v1", "A2 D3 F#3 A3 E4 D5"), att=0.1, skip=1.0)
instrument("trem", _keys("vsco", "VlnEns_Trem_{}_v1", "D3 A3 E4 D5"), att=0.1, skip=0.3)
instrument("ctrem", _keys("vsco", "trem_{}_v1_1", "G1 D2 A2"), att=0.1, skip=0.3)
instrument("pizz", _keys("vsco", "pizzT_{}_v2_RR1", "C1 E1 G1 D2 A2"))
instrument("timp", ["vsco:Timpani1_Hit_v3_rr1_Sum", "vsco:Timpani2_Hit_v3_rr1_Sum", "vsco:Timpani3_Hit_v3_rr1_Sum", "vsco:Timpani4_Hit_v3_rr1_Sum"],
           fixed={"vsco:Timpani1_Hit_v3_rr1_Sum": 41.5, "vsco:Timpani2_Hit_v3_rr1_Sum": 46.85,
                  "vsco:Timpani3_Hit_v3_rr1_Sum": 49.5, "vsco:Timpani4_Hit_v3_rr1_Sum": 52.4}, tune=False)


# ---------- shared layers ----------
# One key family: D. Menus use the full D major; sounds heard over battle
# music keep to the open notes D, E, G and A, which sit in every key the
# score uses.
OPEN = "D5 E5 G5 A5 D6 E6 G6 A6 D7".split()
MAJOR = "D5 E5 F#5 A5 B5 D6 E6 F#6 A6 B6 D7".split()


def pick(seq, i):
    return seq[i % len(seq)]


def sub(f0=130, f1=48, dur=0.35, **kw):
    return L(D.thump(f0, f1, dur, **kw))


def air(dur=0.3, f0=400, f1=1800, f2=None, at=0.4, width=1.6):
    return L(D.whoosh(dur, f0, f1, f2, at, width))


def sparkle(dur=0.6, notes=None, density=28, t60=0.35, rise=0.0):
    return L(D.shimmer(notes or OPEN, dur, density, t60, rise))


def big_drum(i=0, dur=0.9, p=0.0):
    """War drum: bass drum weight, frame drum skin and a tom for the mids."""
    return L(D.body(mix(
        (S(pick(["vsco:bdrum_muted_fff_1", "vsco:bdrum_muted_fff_2"], i), p=p, dur=dur, dec=dur * 1.3, hp_=45), 0, -3),
        (S(pick(["vsco:EthnicLargeMallet_hit_ff_1", "vsco:EthnicLargeMallet_hit_ff_2"], i), p=p - 2, dur=dur), 0, -1),
        (S(pick(["vcsl:TomL_HitM_v4_rr1_Mid", "vcsl:TomL_HitM_v4_rr2_Mid"], i), p=p - 2, dur=dur, dec=dur), 0.004, -2),
        (S(pick(["vcsl:HDrumL_Hit_v3_rr1_Sum", "vcsl:HDrumL_Hit_v3_rr2_Sum"], i), p=p, dur=dur * 0.7, dec=0.6), 0.002, -3),
        (S(pick(["vcsl:HDrumS_HitMuted_v3_rr1_Sum", "vcsl:HDrumS_HitMuted_v3_rr2_Sum"], i), p=p - 3, dur=0.3), 0.002, -8),
    ), -8))


def tom(i=0, dur=0.5, p=0.0):
    return L(mix(
        S(pick(["vsco:tenor_ff_1", "vsco:tenor_ff_2", "vsco:tenor_ff_3"], i), p=p - 2, dur=dur, dec=dur * 1.2),
        (S(pick(["vsco:EthnicLargeSticks_hit_f_1", "vsco:EthnicLargeSticks_hit_f_2"], i), p=p, dur=dur), 0, -4),
    ))


def beat(pattern):
    """pattern: [(t, 'B'|'T'|'H', gain), ...]"""
    m = Mix()
    for j, (t, kind, g) in enumerate(pattern):
        if kind == "B":
            m.add(big_drum(j), t, g)
        elif kind == "T":
            m.add(tom(j), t, g)
        else:
            m.add(S(pick(["vsco:tenorH_ff_1", "vsco:tenorH_ff_2"], j), p=-2, dur=0.4, dec=0.5), t, g)
    return L(m.x)


def anvil(i=0, dur=0.8, p=0.0):
    at = pick([9.30, 3.19, 15.66, 5.99], i)
    return L(mix(hit("fs:103071", at, dur, p=p),
                 (S("tiny:metal-hammer-hit-01", p=p, dur=dur, dec=dur), 0, -12)))


def war_horn(n, dur, rel=0.35, att=0.03, low=True):
    """Stacked brass: horns over trombones an octave down."""
    m = D.midi(n)
    t = m - 12 if m >= 57 else m
    x = Mix().add(note("horn", m, dur, rel, att))
    x.add(note("horn", m, dur, rel, att, cents=7, skip=0.05), 0.012, -5)
    x.add(note("horn_s", m, min(dur, 0.4)), 0, -4)
    x.add(note("tbn", t, dur, rel, att), 0.005, -4)
    x.add(note("tbn_s", t, min(dur, 0.4)), 0.005, -7)
    if low:
        x.add(note("tuba", m - 24 if m >= 62 else m - 12, dur, rel, att), 0.01, -8)
    return L(D.eq(D.drive(x.x, 1.8), 1200, 3, 0.8))


def brass(notes, dur, att=0.02, rel=0.4, inst="horn"):
    x = chord(inst, notes, dur, att=att, rel=rel)
    if att < 0.1 and inst + "_s" in INSTR:
        x = L(mix(x, (chord(inst + "_s", notes, min(dur, 0.4)), 0, -5)))
    return x


def coins(i=0, dur=0.7, p=-4.0):
    """A handful of coins, pitched down a little for the weight of gold."""
    src = [("fs:162195", 0.79), ("fs:629985", 0.11), ("fs:184372", 0.9), ("fs:184372", 1.9)]
    k, at = pick(src, i)
    return S(k, at, None, p=p, dur=dur, hp_=500, thr=-26)


def jingle(i=0, dur=0.35):
    return L(mix(S(pick(["ad:chainmail1", "ad:chainmail2"], i), dur=dur, hp_=400),
                 (S(pick(["rpg:chain_02", "rpg:chain_01"], i), p=-7, dur=dur, lp_=7000), 0.01, -8)))


def knock(i=0, p=0.0, dur=0.2):
    """Hammer on timber."""
    return L(mix(S(pick(["mw:wood_hammer_01", "mw:wood_hit_07", "mw:wood_hit_08", "mw:wood_hammer_02"], i), p=p, dur=dur, dec=dur * 1.5),
                 (S(f"ki:impactWood_medium_00{i % 5}", p=p + 3, dur=dur), 0, -6)))


def thud(i=0, p=0.0, dur=0.3):
    return L(mix(S(f"ki:impactPunch_heavy_00{i % 5}", p=p, dur=dur, dec=dur * 1.3),
                 (S(f"ki:impactSoft_heavy_00{i % 5}", p=p + 5, dur=dur), 0, -5)))


def embers(i=0, dur=0.8):
    """Crackling fire."""
    k, a = pick([("fs:483321", 2.0), ("fs:483311", 5.0), ("fs:483321", 6.0), ("fs:483311", 12.0)], i)
    return bed(k, a, dur, hp_=300)


def blaze(i=0, dur=1.0, p=0.0):
    """The steady roar of a large fire."""
    return bed("fs:483307", pick([2.0, 4.0, 6.0, 3.0], i), dur, p=p, hp_=80)


def flame(i=0, dur=0.8, p=0.0, **kw):
    """A burst of flame."""
    kw.setdefault("fo", dur * 0.5)
    w = hit("fs:675520", pick([11.46, 0.57, 16.31, 5.83], i), dur, p=p, hp_=70, **kw)
    return L(mix(w, (D.shape(embers(i, dur), [(0, 0.5), (dur * 0.2, 1), (dur, 0)]), 0, -7)))


def creak(i=0, dur=0.4, p=0.0):
    k, a = pick([("fs:647646", 0.08), ("s100:door_01", 0.3), ("fs:675785", 2.7), ("s100:door_02", 0.3)], i)
    return bed(k, a, dur, p=p, fi=0.02, fo=dur * 0.4, hp_=150)


def hiss(i=0, dur=0.6):
    return bed("fs:483320", pick([2.0, 7.0, 12.0], i), dur, hp_=1500, fi=0.02)


def draw_sword(dur=0.6, p=0.0):
    return S("fs:581594", 0.28, None, p=p, dur=dur, hp_=600, lp_=9000)


def voices(n, dur, att=0.2, rel=0.5, at=2.5):
    """A recorded crowd singing 'aah', moved from F to note n (around F3)."""
    p = D.midi(n) - 53.18
    return bed("fs:764330", at, dur, p=p, fi=att, fo=rel, hp_=120)


BOWS = [("fs:534955", 1.86), ("fs:534953", 2.56), ("fs:534951", 2.80), ("fs:394178", 0.07), ("fs:394179", 0.10)]
FLIGHTS = [0.36, 1.40, 2.58, 3.64, 4.96]


def flight(i=0, p=0.0, dur=0.22, lead=0.07):
    """An arrow passing, cut so that its peak falls `lead` seconds in."""
    a = pick(FLIGHTS, i)
    x = S("fs:675821", a, a + 0.4, p=p, hp_=500, raw_=True, fi=0.0)
    s = max(0, D.n_(pk(x) - lead))
    return L(D.fade(x[s:s + D.n_(dur)], lead * 0.8, dur * 0.5))


def bowshot(i=0, p=0.0, dur=0.26):
    """Longbow release: string snap, a low thump of the limbs, arrow flight."""
    k, a = pick(BOWS, i)
    snap = hit(k, a, 0.18, p=p, hp_=120, dec=0.22)
    thock = tap(pick(["fs:384915", "fs:384916", "fs:384918"], i), 0.12, p=p + 7, dec=0.14, hp_=90)
    twang = L(D.decay(D.hp(note("pizz", D.midi(pick(["A2", "G2", "B2", "A2", "C3"], i)) + p, 0.2), 100), 0.16))
    return L(mix(snap, (thock, 0, -5), (twang, 0, -9), (flight(i, p, dur - 0.02), 0.02, -5)))


def swing(i=0, p=0.0, dur=0.25):
    return S(pick(["ow:Classic_Swish_1", "ow:Swish_4", "ow:Classic_Swish_2", "ow:Swish_2", "ow:Classic_Swish_3"], i), p=p, dur=dur, thr=-26, hp_=150)


def heave(i=0, p=0.0, dur=0.4):
    """A heavy swing through the air."""
    a = pick([5.88, 11.87, 17.72, 9.91], i)
    return S("fs:481954", a, a + 0.5, p=p, dur=dur, fi=0.01, thr=-26)


def blade(i=0, p=-5.0, dur=0.3):
    k = pick(["sn:sword_clash.10", "wpn:sword-knife-clash-11", "sn:sword_clash.2", "wpn:sword-knife-clash-18",
              "sn:sword_clash.4", "wpn:sword-knife-clash-22", "sn:sword_clash.1"], i)
    return tap(k, dur, p=p, dec=dur * 1.25, hp_=500, lp_=8000)


def stone(i=0, p=0.0, dur=0.7):
    return hit("fs:675741", pick([6.66, 4.54, 2.64, 8.38, 0.21], i), dur, p=p, fo=dur * 0.35)


def boom(i=0, p=0.0, dur=1.2):
    k, a = pick([("fs:251759", 0.09), ("fs:674908", 0.02), ("fs:674910", 0.59), ("fs:674907", 0.03), ("fs:674910", 12.66)], i)
    return hit(k, a, dur, p=p, dec=dur * 2.0, fo=dur * 0.5)


def glassbreak(i=0, p=0.0, dur=0.6):
    k, a = pick([("fs:202093", 0.33), ("fs:212698", 0.51), ("fs:371093", 0.13), ("vsco:glass_break2", 0.07), ("fs:371094", 0.21)], i)
    return hit(k, a, dur, p=p, hp_=300)


def rubble(i=0, p=-3.0, dur=0.6):
    return S(pick(["bfh:rock_falling_01", "bfh:rock_breaking_01", "bfh:rock_falling_03", "s2:stones_03"], i), p=p, dur=dur, thr=-24)


def glint(i=0, dur=0.5, p=-5.0, **kw):
    """A sweep across a bell tree or a mark tree."""
    k, a = pick([("vcsl:BellTree_Stroke_3_Mid", 0.2), ("vsco:BellTree_Stroke3_v1_Sum", 0.0),
                 ("vcsl:BellTree_Stroke_6_Mid", 0.05), ("vsco:windchimes_fastAsc1", 0.1)], i)
    kw.setdefault("fi", 0.01)
    return bed(k, a, dur, p=p, lp_=10000, fo=dur * 0.5, **kw)


def fall(i=0, p=0.0, dur=0.3):
    """A body hitting the ground."""
    return L(mix(hit("fs:504626", 0.42, dur, p=p + pick([0, 1.5, -1.5, 3], i), dec=dur * 1.4),
                 (S(f"ki:impactSoft_heavy_00{i % 5}", p=p + 5, dur=dur), 0, -6)))
