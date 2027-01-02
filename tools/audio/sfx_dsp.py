"""Small mono DSP toolkit for building sound effects. All signals are float64
arrays at 48 kHz. Times are in seconds, gains in dB."""
import subprocess
import zlib
from fractions import Fraction

import numpy as np
from scipy import signal
from scipy.ndimage import minimum_filter1d, uniform_filter1d

SR = 48000
_rng = np.random.default_rng(0)


def seed(key):
    """Reseed the shared generator so each cue renders the same on its own."""
    global _rng
    _rng = np.random.default_rng(zlib.crc32(str(key).encode()))


def n_(t):
    return max(0, int(round(t * SR)))


def db(g):
    return 10.0 ** (g / 20.0)


def todb(a):
    return 20 * np.log10(np.maximum(a, 1e-12))


# ---------- io ----------
def decode(path, start=None, dur=None):
    cmd = ["ffmpeg", "-v", "error", "-nostdin"]
    if start:
        cmd += ["-ss", f"{start:.4f}"]
    if dur:
        cmd += ["-t", f"{dur:.4f}"]
    cmd += ["-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode:
        raise RuntimeError(f"cannot decode {path}: {r.stderr.decode(errors='replace')}")
    return np.frombuffer(r.stdout, dtype=np.float32).astype(np.float64)


def write_wav(path, x, ch=1):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", str(ch), "-i", "-",
                    "-c:a", "pcm_f32le", path], input=np.asarray(x, np.float32).tobytes(), check=True)


# ---------- levels ----------
def peak(x):
    return float(np.max(np.abs(x))) if len(x) else 0.0


def rms(x):
    return float(np.sqrt(np.mean(x * x))) if len(x) else 0.0


_KB1, _KA1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585]
_KB2, _KA2 = [1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621]


def kweight(x):
    return signal.lfilter(_KB2, _KA2, signal.lfilter(_KB1, _KA1, x))


def loudness(x, win=0.2):
    """K-weighted loudness (LUFS) of the loudest window. Clips shorter than
    the window are padded with silence, so a tick reads quieter than a held
    note of the same level, as the ear hears it."""
    w = n_(win)
    y = kweight(np.concatenate([x, np.zeros(n_(0.05))]))
    if len(y) < w:
        y = np.concatenate([y, np.zeros(w - len(y))])
    c = np.concatenate([[0.0], np.cumsum(y * y)])
    m = np.max(c[w:] - c[:-w]) / w
    return -0.691 + 10 * np.log10(max(m, 1e-12))


def loudness_avg(x):
    y = kweight(x)
    return -0.691 + 10 * np.log10(max(np.mean(y * y), 1e-12))


def lnorm(x, target=-20.0):
    return x * db(target - loudness(x))


def true_peak(x):
    if not len(x):
        return -120.0
    return float(todb(np.max(np.abs(signal.resample_poly(x, 4, 1)))))


# ---------- editing ----------
def cut(x, a=0.0, b=None):
    return x[n_(a):(n_(b) if b is not None else len(x))].copy()


def fit(x, dur):
    n = n_(dur)
    return x[:n].copy() if len(x) >= n else np.concatenate([x, np.zeros(n - len(x))])


def fade(x, a=0.0, r=0.0, curve=2.0):
    x = x.copy()
    na, nr = min(n_(a), len(x)), min(n_(r), len(x))
    if na:
        x[:na] *= np.sin(np.linspace(0, np.pi / 2, na)) ** 2
    if nr:
        x[len(x) - nr:] *= np.linspace(1, 0, nr) ** curve
    return x


def env(x, win=0.005):
    return np.sqrt(np.maximum(uniform_filter1d(x * x, max(1, n_(win))), 0))


def trim(x, thr=-40.0, pre=0.002, tail=None):
    """Drop leading (and optionally trailing) audio below thr dB re peak."""
    if not len(x):
        return x
    e = np.abs(x)
    p = e.max()
    if p == 0:
        return x
    idx = np.nonzero(e > p * db(thr))[0]
    a = max(0, idx[0] - n_(pre))
    b = len(x)
    if tail is not None:
        j = np.nonzero(e > p * db(tail))[0]
        b = min(len(x), j[-1] + n_(0.01))
    return x[a:b].copy()


def rev(x):
    return x[::-1].copy()


def shape(x, pts):
    """Gain envelope from [(t, gain), ...] with linear interpolation."""
    t = np.arange(len(x)) / SR
    ts, gs = zip(*pts)
    return x * np.interp(t, ts, gs)


def decay(x, t60, hold=0.0):
    """Impose an exponential decay reaching -60 dB after t60 seconds."""
    t = np.maximum(np.arange(len(x)) / SR - hold, 0)
    return x * np.exp(-6.9078 * t / t60)


def swell(x, a, r=None):
    """Rise over a seconds then fall to the end."""
    d = len(x) / SR
    r = d - a if r is None else r
    t = np.arange(len(x)) / SR
    up = np.clip(t / max(a, 1e-4), 0, 1) ** 2
    dn = np.clip(1 - (t - a) / max(r, 1e-4), 0, 1) ** 2
    return x * up * dn


class Mix:
    """A canvas to lay sounds on. Gains are in dB."""

    def __init__(self, dur=0.0):
        self.x = np.zeros(n_(dur))

    def add(self, y, at=0.0, g=0.0):
        i = n_(at)
        if at < 0:
            y, i = y[n_(-at):], 0
        end = i + len(y)
        if end > len(self.x):
            self.x = np.concatenate([self.x, np.zeros(end - len(self.x))])
        self.x[i:end] += y * db(g)
        return self

    def __call__(self, y, at=0.0, g=0.0):
        return self.add(y, at, g)


def mix(*layers):
    """mix(a, (b, at, g), ...)"""
    m = Mix()
    for l in layers:
        m.add(*l) if isinstance(l, tuple) else m.add(l)
    return m.x


# ---------- pitch and time ----------
def speed(x, ratio):
    """Resample: ratio > 1 is higher and shorter."""
    if abs(ratio - 1) < 1e-4 or len(x) < 8:
        return x
    f = Fraction(1 / ratio).limit_denominator(400)
    return signal.resample_poly(x, f.numerator, f.denominator)


def pitch(x, semis):
    return speed(x, 2 ** (semis / 12.0))


def glide(x, s0, s1, curve=1.0):
    """Varispeed from s0 to s1 semitones across the clip."""
    n = len(x)
    u = np.linspace(0, 1, n) ** curve
    r = 2 ** ((s0 + (s1 - s0) * u) / 12)
    if max(s0, s1) > 0:
        x = lp(x, min(20000, 20000 / r.max()))
    # integrate the rate over source position
    cum = np.concatenate([[0], np.cumsum(1 / r)])
    t = np.arange(0, max(1, cum[-1] - 1))
    pos = np.interp(t, cum, np.arange(n + 1))
    return np.interp(pos, np.arange(n), x)


def stretch(x, factor):
    """WSOLA time stretch. factor > 1 lengthens."""
    if abs(factor - 1) < 0.01:
        return x
    w = 2048
    hop = w // 2
    tol = 480
    win = np.hanning(w + 1)[:-1]
    src = np.concatenate([np.zeros(w), x, np.zeros(3 * w)])
    nout = int(len(x) * factor)
    out = np.zeros(nout + 4 * w)
    nrm = np.zeros_like(out)
    prev = w // 2
    k = 0
    while k * hop < nout + w:
        target = int(w // 2 + k * hop / factor)
        target = min(target, len(src) - 2 * w)
        if k == 0:
            p = target
        else:
            nat = src[prev + hop:prev + hop + w]
            lo = max(0, target - tol)
            seg = src[lo:target + tol + w]
            c = signal.correlate(seg, nat, mode="valid", method="fft")
            p = lo + int(np.argmax(c))
        o = k * hop
        out[o:o + w] += src[p:p + w] * win
        nrm[o:o + w] += win
        prev = p
        k += 1
    out /= np.maximum(nrm, 0.5)
    s = int((w // 2) * factor)
    return out[s:s + nout]


def shift(x, semis):
    """Pitch shift that keeps the length."""
    r = 2 ** (semis / 12.0)
    return speed(stretch(x, r), r)


# ---------- filters ----------
def _sos(kind, f, order):
    f = np.clip(f, 10, SR * 0.47)
    return signal.butter(order, f, kind, fs=SR, output="sos")


def lp(x, f, order=2):
    return signal.sosfilt(_sos("lowpass", f, order), x)


def hp(x, f, order=2):
    return signal.sosfilt(_sos("highpass", f, order), x)


def bp(x, lo, hi, order=2):
    return signal.sosfilt(_sos("bandpass", [lo, hi], order), x)


def _biquad(kind, f, g, q):
    A = 10 ** (g / 40)
    w = 2 * np.pi * f / SR
    cw, sw = np.cos(w), np.sin(w)
    al = sw / (2 * q)
    if kind == "peak":
        b = [1 + al * A, -2 * cw, 1 - al * A]
        a = [1 + al / A, -2 * cw, 1 - al / A]
    else:
        s = 2 * np.sqrt(A) * al
        k = 1 if kind == "low" else -1
        b = [A * ((A + 1) - k * (A - 1) * cw + s), k * 2 * A * ((A - 1) - k * (A + 1) * cw), A * ((A + 1) - k * (A - 1) * cw - s)]
        a = [(A + 1) + k * (A - 1) * cw + s, -k * 2 * ((A - 1) + k * (A + 1) * cw), (A + 1) + k * (A - 1) * cw - s]
    return np.array(b) / a[0], np.array(a) / a[0]


def eq(x, f, g, q=1.0):
    return signal.lfilter(*_biquad("peak", f, g, q), x)


def lowshelf(x, f, g):
    return signal.lfilter(*_biquad("low", f, g, 0.707), x)


def highshelf(x, f, g):
    return signal.lfilter(*_biquad("high", f, g, 0.707), x)


def sweep(x, f0, f1, width=1.0, kind="bp", curve=1.0, pts=None):
    """Time-varying filter in the STFT domain. f0 -> f1 in Hz (log sweep) or
    pts [(u, hz), ...]. width is the band width in octaves."""
    nper = 1024
    pad = np.concatenate([x, np.zeros(nper)])
    f, t, Z = signal.stft(pad, SR, nperseg=nper, noverlap=nper * 3 // 4)
    u = np.clip(t / max(len(x) / SR, 1e-3), 0, 1)
    if pts:
        us, fs = zip(*pts)
        fc = np.exp(np.interp(u, us, np.log(fs)))
    else:
        fc = f0 * (f1 / f0) ** (u ** curve)
    o = np.log2(np.maximum(f, 10)[:, None] / fc[None, :])
    if kind == "bp":
        G = np.exp(-0.5 * (o / (width / 2)) ** 2)
    elif kind == "lp":
        G = 1 / np.sqrt(1 + 2 ** (o * 8))
    else:
        G = 1 / np.sqrt(1 + 2 ** (-o * 8))
    _, y = signal.istft(Z * G, SR, nperseg=nper, noverlap=nper * 3 // 4)
    return y[:len(x)]


# ---------- dynamics ----------
def drive(x, amt=2.0):
    """Soft saturation, level preserving."""
    p = peak(x)
    if p == 0:
        return x
    return np.tanh(x / p * amt) / np.tanh(amt) * p


def comp(x, thr=-18.0, ratio=3.0, att=0.005, rel=0.1):
    """Feed-forward compressor; thr in dB relative to the clip peak."""
    p = peak(x)
    if p == 0:
        return x
    hop = 48
    e = env(x / p, 0.004)[::hop]
    lvl = todb(e)
    over = np.maximum(lvl - thr, 0)
    gr = over * (1 - 1 / ratio)
    ca, cr = np.exp(-hop / (att * SR)), np.exp(-hop / (rel * SR))
    g = np.zeros_like(gr)
    s = 0.0
    for i, v in enumerate(gr):
        c = ca if v > s else cr
        s = c * s + (1 - c) * v
        g[i] = s
    return x * db(-np.interp(np.arange(len(x)), np.arange(len(g)) * hop, g))


def limit(x, ceil=-1.5, look=0.003, rel=0.06):
    """Look-ahead true-peak limiter."""
    c = db(ceil)
    up = np.abs(signal.resample_poly(x, 4, 1))[:len(x) * 4].reshape(-1, 4).max(1)
    need = np.minimum(1.0, c / np.maximum(up, 1e-9))
    if need.min() >= 1.0:
        return x
    L = n_(look)
    g = minimum_filter1d(need, 2 * L + 1)
    # release smoothing on a decimated curve
    hop = 16
    gd = minimum_filter1d(g, hop)[::hop]
    cr = np.exp(-hop / (rel * SR))
    s = 1.0
    for i, v in enumerate(gd):
        s = v if v < s else cr * s + (1 - cr) * v
        gd[i] = s
    g2 = np.minimum(g, np.interp(np.arange(len(x)), np.arange(len(gd)) * hop, gd))
    g2 = uniform_filter1d(g2, L)
    return x * np.minimum(g2, 1.0)


# ---------- space ----------
_IR = {}


def impulse(t60=1.3, pre=0.018, bright=5000, key=7):
    """One shared synthetic room: early reflections and a tail whose highs
    die sooner than its lows."""
    k = (t60, pre, bright, key)
    if k in _IR:
        return _IR[k]
    r = np.random.default_rng(key)
    n = n_(t60 * 1.1)
    t = np.arange(n) / SR
    w = r.standard_normal(n)
    bands = [(None, 300, 1.1), (300, 1200, 1.0), (1200, 3500, 0.75), (3500, None, 0.45)]
    ir = np.zeros(n)
    for lo, hi, m in bands:
        b = lp(w, hi) if lo is None else hp(w, lo) if hi is None else bp(w, lo, hi)
        ir += b * np.exp(-6.9078 * t / (t60 * m))
    ir *= 1 - np.exp(-t / 0.012)
    ir = lp(ir, bright)
    ir /= np.sqrt(np.sum(ir ** 2))
    for d, g in [(0.007, 0.25), (0.013, -0.2), (0.021, 0.17), (0.029, -0.13), (0.041, 0.1), (0.057, 0.08)]:
        ir[n_(d)] += g * 0.5
    ir = np.concatenate([np.zeros(n_(pre)), ir])
    _IR[k] = ir
    return ir


def reverb(x, wet=-14.0, t60=1.3, lo=180, hi=6000, tail=None, dry=0.0):
    """Shared hall. wet is the level of the return in dB."""
    ir = impulse(t60)
    send = lp(hp(x, lo), hi)
    y = signal.fftconvolve(send, ir)
    if tail is not None:
        y = y[:len(x) + n_(tail)]
    out = y * db(wet)
    out[:len(x)] += x * db(dry)
    return out


# ---------- synthesis ----------
def noise(dur, color="white"):
    n = n_(dur)
    w = _rng.standard_normal(n)
    if color == "white":
        return w * 0.3
    F = np.fft.rfft(w)
    f = np.fft.rfftfreq(n, 1 / SR)
    f[0] = f[1]
    F /= np.sqrt(f) if color == "pink" else f
    F[f < 20] = 0
    y = np.fft.irfft(F, n)
    return y / (np.std(y) + 1e-12) * 0.3


def drift(n, rate, depth=1.0):
    """Smooth random modulation in [-depth, depth]."""
    k = max(4, int(n / SR * rate) + 4)
    pts = _rng.uniform(-1, 1, k)
    xs = np.linspace(0, k - 3, n) + 1
    i = xs.astype(int)
    u = xs - i
    u = u * u * (3 - 2 * u)
    return (pts[i] * (1 - u) + pts[i + 1] * u) * depth


def thump(f0=140, f1=50, dur=0.3, t60=None, click=0.0):
    """Sub thump with a falling pitch and a little second harmonic."""
    n = n_(dur)
    t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t / (dur * 0.18))
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) + 0.25 * np.sin(2 * ph) * np.exp(-t / (dur * 0.2))
    y *= np.exp(-6.9078 * t / (t60 or dur * 1.2))
    if click:
        y += click * bp(noise(dur), 800, 4000) * np.exp(-t / 0.004) * 3
    return fade(y, 0.002, dur * 0.3)


def whoosh(dur=0.4, f0=300, f1=1500, f2=None, peak_at=0.5, width=1.6, color="pink"):
    """Filtered noise that swells and passes by."""
    x = noise(dur, color)
    f2 = f2 or f0
    y = sweep(x, 0, 0, width, pts=[(0, f0), (peak_at, f1), (1, f2)])
    return fade(swell(y, dur * peak_at), 0.003, 0.01)


def riser(dur=0.5, f0=300, f1=4000, width=2.0):
    y = sweep(noise(dur, "pink"), f0, f1, width)
    t = np.linspace(0, 1, len(y))
    return fade(y * t ** 2.5, 0, 0.01)


def hz(note):
    """'D4' or a midi number -> Hz."""
    return 440.0 * 2 ** ((midi(note) - 69) / 12)


_N = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi(note):
    if not isinstance(note, str):
        return float(note)
    v = _N[note[0]]
    rest = note[1:]
    if rest[0] == "#":
        v, rest = v + 1, rest[1:]
    elif rest[0] == "b":
        v, rest = v - 1, rest[1:]
    return 12 * (int(rest) + 1) + v


def bell(f, dur=1.0, t60=None, partials=((1, 1, 1), (2.0, 0.4, 0.7), (3.01, 0.2, 0.5), (4.2, 0.12, 0.3), (5.43, 0.06, 0.2)), att=0.002):
    """Additive struck tone. partials: (ratio, amp, decay scale)."""
    n = n_(dur)
    t = np.arange(n) / SR
    t60 = t60 or dur
    y = np.zeros(n)
    for r, a, d in partials:
        if f * r > 16000:
            continue
        y += a * np.sin(2 * np.pi * f * r * t + _rng.uniform(0, 6.28)) * np.exp(-6.9078 * t / (t60 * d))
    return fade(y, att, min(0.05, dur / 4))


def shimmer(notes, dur=1.0, density=30, t60=0.4, rise=0.0, spread=1.0):
    """A cloud of tiny glassy pings on the given notes. rise > 0 drifts the
    cloud upward through the list, < 0 downward."""
    m = Mix(dur)
    k = max(1, int(density * dur))
    fs = [hz(n) for n in notes]
    for _ in range(k):
        u = _rng.uniform(0, 1)
        if rise:
            c = u if rise > 0 else 1 - u
            i = int(np.clip((c + _rng.normal(0, 0.18 * spread)) * len(fs), 0, len(fs) - 1))
        else:
            i = _rng.integers(len(fs))
        d = t60 * _rng.uniform(0.6, 1.3)
        g = bell(fs[i] * (1 + _rng.normal(0, 0.002)), d, d, ((1, 1, 1), (2.76, 0.15, 0.4)), att=0.004)
        m.add(g, u * dur, _rng.uniform(-10, 0))
    return m.x


def rumble(dur=1.5, f=180, rate=9):
    x = lp(noise(dur, "brown"), f, 4)
    return x * (1 + drift(len(x), rate, 0.6))


def loopify(x, length, xf=1.5):
    """Seamless loop of `length` seconds from at least length + xf of audio."""
    n, c = n_(length), n_(xf)
    assert len(x) >= n + c, "not enough audio for the loop"
    out = x[:n].copy()
    u = np.linspace(0, np.pi / 2, c)
    out[:c] = x[:c] * np.sin(u) + x[n:n + c] * np.cos(u)
    return out


def circ(fn, x, *a, **k):
    """Run a filter over a loop so that its ends stay continuous."""
    n = len(x)
    return fn(np.concatenate([x, x, x]), *a, **k)[n:2 * n]


def soften(x, over=6.0):
    """Round off the top `over` dB of peaks with a soft knee."""
    p = peak(x)
    if p == 0:
        return x
    c = p * db(-over)
    a = np.abs(x)
    k = c * 0.6
    y = np.where(a > k, k + (c - k) * np.tanh((a - k) / (c - k)), a)
    return np.sign(x) * y


def body(x, amt=-8.0, f=220):
    """Add harmonics of the low end so that weight reads on small speakers."""
    low = lp(x, f, 4)
    h = hp(drive(low, 5.0), f, 2)
    return x + lp(h, 2500) * db(amt) * (rms(low) / (rms(h) + 1e-9)) * 2
