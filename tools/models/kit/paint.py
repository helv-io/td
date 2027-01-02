"""Materials and the procedural patterns baked into each model's texture."""
import numpy as np
from .geo import V, sstep, lerp, norm


def rgb(c):
    if isinstance(c, str):
        c = c.lstrip("#")
        return np.array([int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    return np.asarray(c, float)


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    t = np.asarray(t, float)
    return a + (b - a) * (t[..., None] if t.ndim else t)


# ---------------------------------------------------------------- noise
_rng = np.random.default_rng(11)
_perm = _rng.permutation(256)
_perm = np.concatenate([_perm, _perm])
_val = _rng.random(256)
_jit = _rng.random((256, 3))


def _h(i, j, k):
    return _perm[(_perm[(_perm[i & 255] + j) & 255] + k) & 255]


def noise(P, f=1.0, seed=0):
    """Value noise in 0..1. f may be a 3-vector for stretched noise."""
    q = np.asarray(P) * f + seed * 17.31
    i = np.floor(q).astype(np.int64)
    t = q - i
    t = t * t * (3 - 2 * t)
    x, y, z = i[:, 0], i[:, 1], i[:, 2]
    g = lambda a, b, c: _val[_h(x + a, y + b, z + c)]
    u, v, w = t[:, 0], t[:, 1], t[:, 2]
    return lerp(lerp(lerp(g(0, 0, 0), g(1, 0, 0), u), lerp(g(0, 1, 0), g(1, 1, 0), u), v),
                lerp(lerp(g(0, 0, 1), g(1, 0, 1), u), lerp(g(0, 1, 1), g(1, 1, 1), u), v), w)


def fbm(P, f=1.0, octaves=3, seed=0):
    s, a, tot = 0.0, 0.5, 0.0
    f = np.asarray(f, float)
    for o in range(octaves):
        s = s + a * noise(P, f, seed + o)
        tot += a; a *= 0.5; f = f * 2.03
    return s / tot


def cells(P, f=1.0, seed=0):
    """Cellular noise: (distance to nearest, gap to the second, cell id 0..1)."""
    q = np.asarray(P) * f + seed * 7.7
    i = np.floor(q).astype(np.int64)
    d1 = np.full(len(q), 9.0); d2 = d1.copy(); cid = np.zeros(len(q))
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1):
                x, y, z = i[:, 0] + a, i[:, 1] + b, i[:, 2] + c
                h = _h(x, y, z)
                o = np.stack([x, y, z], 1) + 0.15 + 0.7 * _jit[h]
                d = np.linalg.norm(o - q, axis=1)
                near = d < d1
                d2 = np.where(near, d1, np.minimum(d2, d))
                cid = np.where(near, _val[h], cid)
                d1 = np.where(near, d, d1)
    return d1, d2 - d1, cid


# ---------------------------------------------------------------- materials
class Texel:
    """What a paint function sees: positions p, normals n, local uv."""

    def __init__(self, p, n, uv):
        self.p, self.n, self.uv = p, n, uv
        self.x, self.y, self.z = p[:, 0], p[:, 1], p[:, 2]
        self.u, self.v = uv[:, 0], uv[:, 1]


# kind: (metal, gloss, glow)
KINDS = {"matte": (0, 0.1, 0), "skin": (0, 0.25, 0), "scale": (0, 0.45, 0), "cloth": (0, 0.0, 0), "leather": (0, 0.3, 0),
         "wood": (0, 0.1, 0), "bone": (0, 0.35, 0), "stone": (0, 0.1, 0), "fur": (0, 0.05, 0), "metal": (1, 0.8, 0),
         "gold": (1, 0.9, 0), "glow": (0, 0, 1), "eye": (0, 1.0, 0.25)}


class Mat:
    """A painted surface.

    color     base colour, or fn(texel) -> colours
    kind      one of KINDS; picks a default pattern and finish
    dark      colour of the pattern's recesses (defaults to a deeper base)
    light     colour of its highlights
    scale     pattern cells per model unit
    amount    strength of the pattern, 0..1
    axis      direction of wood grain, fur flow or plate bands
    glow      self illumination 0..1
    """

    def __init__(self, color, kind="matte", dark=None, light=None, scale=None, amount=None, axis=(0, 0, 1),
                 pattern=None, glow=None, metal=None, gloss=None, seed=0, over=None):
        self.color, self.kind = color, kind
        m, g, e = KINDS[kind]
        self.metal = m if metal is None else metal
        self.gloss = g if gloss is None else gloss
        self.glow = e if glow is None else glow
        self.dark = None if dark is None else rgb(dark)
        self.light = None if light is None else rgb(light)
        self.pattern = pattern or {"skin": "mottle", "scale": "scales", "cloth": "cloth", "leather": "leather", "wood": "wood",
                                   "bone": "mottle", "stone": "stone", "fur": "fur", "metal": "metal", "gold": "metal"}.get(kind, "none")
        self.scale = scale
        self.amount = amount
        self.axis = norm(axis)
        self.seed = seed
        self.over = over

    def but(self, **kw):
        o = Mat.__new__(Mat)
        o.__dict__.update(self.__dict__)
        for k, v in kw.items():
            setattr(o, k, rgb(v) if k in ("dark", "light") and v is not None else norm(v) if k == "axis" else v)
        return o

    def __call__(self, t, unit):
        base = np.asarray(self.color(t), float) if callable(self.color) else np.broadcast_to(rgb(self.color), t.p.shape).copy()
        if base.ndim == 1:
            base = np.broadcast_to(base, t.p.shape).copy()
        dark = self.dark if self.dark is not None else base * np.array([0.62, 0.55, 0.62])
        light = self.light if self.light is not None else np.minimum(1, base * np.array([1.28, 1.22, 1.1]) + 0.04)
        f = (self.scale or DEFAULT_SCALE.get(self.pattern, 12)) / unit
        amt = DEFAULT_AMT.get(self.pattern, 0.5) if self.amount is None else self.amount
        c = base
        if self.pattern != "none" and amt > 0:
            k = PATTERNS[self.pattern](self, t, f)  # -1 recess .. 1 highlight
            k = np.clip(k * amt, -1, 1)[:, None]
            c = np.where(k < 0, base + (dark - base) * -k, base + (light - base) * k)
        if self.over is not None:
            c = self.over(t, c)
        return np.clip(c, 0, 1)


def _along(m, P):
    a = m.axis
    s = P @ a
    return s, P - s[:, None] * a


def _stretch(m, P, k):
    s, r = _along(m, P)
    return r + (s * k)[:, None] * m.axis


def _mottle(m, t, f):
    return (fbm(t.p, f, 3, m.seed) - 0.5) * 3.2


def _scales(m, t, f):
    d1, gap, cid = cells(t.p, f, m.seed)
    edge = 1 - sstep(0.02, 0.22, gap)
    return (0.55 - d1) * 1.6 + (cid - 0.5) * 0.7 - edge * 1.3


def _cloth(m, t, f):
    folds = noise(_stretch(m, t.p, 0.18), f, m.seed) - 0.5
    weave = noise(t.p, f * 9, m.seed + 3) - 0.5
    return folds * 2.6 + weave * 0.8


def _leather(m, t, f):
    return (fbm(t.p, f, 3, m.seed) - 0.5) * 2.6 + (noise(t.p, f * 6, m.seed + 1) - 0.5) * 0.8


def _wood(m, t, f):
    q = _stretch(m, t.p, 0.08)
    w = fbm(q, f, 2, m.seed)
    return np.sin(w * 28) * 0.45 + (fbm(q, f * 0.5, 2, m.seed + 5) - 0.5) * 2.4


def _stone(m, t, f):
    d1, gap, cid = cells(t.p + (fbm(t.p, f, 2, m.seed)[:, None] - 0.5) / f, f, m.seed)
    return (cid - 0.5) * 0.8 + (fbm(t.p, f * 3, 2, m.seed) - 0.5) * 2 - (1 - sstep(0.0, 0.08, gap)) * 1.2


def _fur(m, t, f):
    q = _stretch(m, t.p, 0.22)
    return (fbm(q, f, 3, m.seed) - 0.5) * 3.6


def _metal(m, t, f):
    return (fbm(t.p, f, 3, m.seed) - 0.5) * 2.4 + (noise(t.p, f * 5, m.seed + 2) - 0.5) * 0.6


def _bands(m, t, f):
    s, _ = _along(m, t.p)
    u = (s * f + (noise(t.p, f * 0.5, m.seed) - 0.5) * 0.3) % 1.0
    return np.where(u < 0.18, -1.0 + u * 3, (u - 0.5) * 1.4)


def _stripes(m, t, f):
    s, _ = _along(m, t.p)
    return np.where((s * f) % 1.0 < 0.5, 1.0, -1.0)


def _mail(m, t, f):
    d1, gap, cid = cells(t.p, f, m.seed)
    return np.where(d1 < 0.25, -0.8, 0.6 - gap)


def _spots(m, t, f):
    d1, gap, cid = cells(t.p, f, m.seed)
    return -(1 - sstep(0.2, 0.35, d1)) * (cid > 0.4) + (fbm(t.p, f, 2, m.seed) - 0.5)


def _grad(m, t, f):
    """Along the mesh's own v, dark at 0 to light at 1."""
    return t.v * 2 - 1


PATTERNS = {"mottle": _mottle, "scales": _scales, "cloth": _cloth, "leather": _leather, "wood": _wood, "stone": _stone,
            "fur": _fur, "metal": _metal, "bands": _bands, "stripes": _stripes, "mail": _mail, "spots": _spots, "grad": _grad}
DEFAULT_SCALE = {"mottle": 9, "scales": 26, "cloth": 14, "leather": 12, "wood": 22, "stone": 9, "fur": 30, "metal": 10,
                 "bands": 22, "stripes": 10, "mail": 60, "spots": 14}
DEFAULT_AMT = {"mottle": 0.45, "scales": 0.75, "cloth": 0.6, "leather": 0.55, "wood": 0.7, "stone": 0.7, "fur": 0.7,
               "metal": 0.45, "bands": 0.8, "stripes": 1.0, "mail": 0.7, "spots": 0.8, "grad": 1.0}


def mat(m):
    return m if isinstance(m, Mat) else Mat(m)
