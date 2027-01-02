"""Painting and building helpers for the nature pack.

Every prop is made of cards on shared tiles (Prop.card), trunks included,
so nothing is baked. Tiles are painted procedurally with numpy. Build
collects the pieces of one prop, fits it to its size and checks its
triangle budget."""
import math
import numpy as np
from kit.geo import V, Mesh, norm, lerp, sstep, frame, spline, ramp, vnormals
from kit.paint import rgb
from kit.props import Prop, Tile

TAU = 2 * math.pi
UP = V(0, 0, 1)


def pal(stops):
    return np.array([rgb(c) for c in stops])


def _light(base, d, ny, leaf=1.0):
    """The game's light on foliage (web/props3.js), for choosing albedo."""
    wrap = np.clip((d + 0.3 + 0.25 * leaf) / (1.3 + 0.25 * leaf), 0, 1)
    lit = wrap * wrap * (3 - 2 * wrap)
    lit = lit + (sstep(0.38, 0.62, wrap) - lit) * 0.4 * (1 - leaf * 0.6)
    amb = lerp(V(0.46, 0.36, 0.34), V(0.54, 0.58, 0.76), ny * 0.5 + 0.5)
    sh = base * amb * 1.08; g = sh.sum(-1, keepdims=True) * 0.33; sh = g + (sh - g) * 1.2
    return sh + (base * V(1.12, 1.0, 0.84) * 1.1 + base * amb * 0.25 - sh) * lit


def seen(stops, d0=0.0, d1=0.75, leaf=1.0):
    """Albedo ramp that shows as `stops` on screen, the dark end taken in
    half shade and the bright end in full sun."""
    T = pal(stops)
    t = np.linspace(0, 1, len(T))[:, None]
    d, ny = lerp(d0, d1, t), lerp(0.0, 0.8, t)
    b = T.copy()
    for _ in range(40):
        b = np.clip(b * (T + 1e-3) / (_light(b, d, ny, leaf) + 1e-3), 0, 1)
    return b


def ramp3(S, x):
    S = S if isinstance(S, np.ndarray) else pal(S)
    x = np.clip(np.asarray(x, float), 0, 1) * (len(S) - 1)
    i = np.minimum(x.astype(int), len(S) - 2)
    f = (x - i)[..., None]
    return S[i] * (1 - f) + S[i + 1] * f


def vnoise(h, w, cells, seed=0, wrap=False):
    """Smooth value noise image in 0..1 with about `cells` cells across."""
    rng = np.random.default_rng(seed)
    cx, cy = (cells, cells) if np.isscalar(cells) else cells
    cx, cy = max(1, int(cx)), max(1, int(cy))
    G = rng.random((cy + 1, cx + 1))
    if wrap:
        G[:, -1] = G[:, 0]; G[-1] = G[0]
    x = (np.arange(w) + 0.5) / w * cx; y = (np.arange(h) + 0.5) / h * cy
    ix, iy = x.astype(int), y.astype(int)
    fx, fy = x - ix, y - iy
    fx, fy = fx * fx * (3 - 2 * fx), (fy * fy * (3 - 2 * fy))[:, None]
    a = G[iy][:, ix] * (1 - fx) + G[iy][:, ix + 1] * fx
    b = G[iy + 1][:, ix] * (1 - fx) + G[iy + 1][:, ix + 1] * fx
    return a * (1 - fy) + b * fy


def fbm2(h, w, cells, seed=0, octaves=3, wrap=False):
    cx, cy = (cells, cells) if np.isscalar(cells) else cells
    s, a, tot = 0, 0.5, 0
    for o in range(octaves):
        s = s + a * vnoise(h, w, (cx << o, cy << o), seed * 7 + o, wrap); tot += a; a *= 0.5
    return s / tot


def blur(img, r):
    """Cheap separable box blur, three passes."""
    r = int(max(1, round(r)))
    out = np.asarray(img, float)
    for _ in range(3):
        for ax in (0, 1):
            pad = [(0, 0)] * out.ndim; pad[ax] = (r + 1, r)
            c = np.cumsum(np.pad(out, pad, mode="edge"), axis=ax)
            n = out.shape[ax]
            hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=ax)
            lo = np.take(c, np.arange(0, n), axis=ax)
            out = (hi - lo) / (2 * r + 1)
    return out


# ---------------------------------------------------------------- painting
class Canvas:
    """A painting surface. Channels are free: (value, hue) for foliage that
    is coloured later, or rgb. Coordinates in pixels, y down."""

    def __init__(self, w, h, ch=2, seed=0, wrap=False):
        self.w, self.h, self.ch, self.wrap = w, h, ch, wrap
        self.c = np.zeros((h, w, ch))
        self.a = np.zeros((h, w))
        self.rng = np.random.default_rng(seed)
        self.grain = fbm2(h, w, (max(2, w // 10), max(2, h // 10)), seed + 3, 2, wrap) - 0.5

    def box(self, x0, y0, x1, y1):
        """Index arrays and pixel centres for a region."""
        x0, y0, x1, y1 = int(math.floor(x0)), int(math.floor(y0)), int(math.ceil(x1)) + 1, int(math.ceil(y1)) + 1
        if self.wrap:
            xs, ys = np.arange(x0, x1), np.arange(y0, y1)
            return np.ix_(ys % self.h, xs % self.w), xs[None, :] + 0.5, ys[:, None] + 0.5
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, self.w), min(y1, self.h)
        if x1 <= x0 or y1 <= y0:
            return None
        return (slice(y0, y1), slice(x0, x1)), np.arange(x0, x1)[None, :] + 0.5, np.arange(y0, y1)[:, None] + 0.5

    def put(self, ix, m, col):
        """Lay colour `col` over the region with coverage m."""
        a0 = self.a[ix]
        c0 = self.c[ix]
        col = np.broadcast_to(col, c0.shape)
        k = np.where(a0 > 0.02, m, (m > 0.02).astype(float))[..., None]
        self.c[ix] = c0 + (col - c0) * k
        self.a[ix] = a0 + m * (1 - a0)

    def shade(self, ix, m, amt):
        """Darken what lies under coverage m."""
        c = self.c[ix]
        if self.ch == 2:
            c[..., 0] -= m * amt
        else:
            c *= (1 - m * amt)[..., None]
        self.c[ix] = c


def _prof(t, kind):
    t = np.clip(t, 0, 1)
    if kind == "round":
        return np.sqrt(np.maximum(1 - (2 * t - 1) ** 2, 0)) * (0.8 + 0.3 * t)
    if kind == "dab":
        # narrow at the stalk, full and blunt toward the tip
        return np.where(t < 0.6, 0.3 + 0.7 * np.sin(t / 0.6 * np.pi / 2), np.maximum(1 - ((t - 0.6) / 0.4) ** 2, 0) ** 0.6)
    if kind == "finger":
        # a blunt brush dab, widest past the middle
        return np.where(t < 0.55, 0.35 + 0.65 * np.sin(np.minimum(t / 0.55, 1) * np.pi / 2) ** 0.8, np.sqrt(np.maximum(1 - np.abs((t - 0.55) / 0.45) ** 2.4, 0)))
    if kind == "oval":
        return np.sin(np.pi * t ** 0.9) ** 0.65
    if kind == "oak":
        b = np.sin(np.pi * t ** 1.1) ** 0.6
        return b * (0.78 + 0.22 * np.cos(t * 5 * np.pi))
    if kind == "needle":
        return np.minimum(1, t * 5) * (1 - t) ** 0.6
    if kind == "petal":
        return np.sin(np.pi * t ** 1.3) ** 0.55
    if kind == "blade":
        return (1 - t ** 1.6) ** 0.8 * np.minimum(1, 0.6 + t * 3)
    if kind == "birch":
        return np.sin(np.pi * t ** 0.7) ** 0.9
    if kind == "drop":
        return np.where(t < 0.5, 0.3 + 0.7 * np.sin(np.minimum(t / 0.5, 1) * np.pi / 2), np.maximum(1 - (t - 0.5) / 0.5, 0) ** 0.75)
    if kind == "sprig":
        # a conifer finger: full in the middle, bluntly pointed
        return np.where(t < 0.45, 0.4 + 0.6 * np.sin(np.minimum(t / 0.45, 1) * np.pi / 2), np.maximum(1 - (np.maximum(t - 0.45, 0) / 0.55) ** 1.5, 0) ** 0.8)
    if kind == "dab2":
        return np.where(t < 0.5, 0.45 + 0.55 * np.sin(np.minimum(t / 0.5, 1) * np.pi / 2), np.sqrt(np.maximum(1 - ((t - 0.5) / 0.5) ** 2, 0)))
    return np.sin(np.pi * t ** 0.85) ** 0.7


def leaf(C, x, y, ang, L, W, val, hue=0.0, kind="oval", grad=0.12, fold=0.05, shadow=0.12, light=(0.0, -1.0),
         bend=0.0, soft=1.0, tip=0.0, grain=0.08, sh=(0.0, 0.25), col=None):
    """One painted leaf from its stalk at (x, y) toward `ang` (radians, 0 =
    +x, y down). L length, W half width. `col` may map (t, s, v) -> rgb."""
    ca, sa = math.cos(ang), math.sin(ang)
    sx, sy = sh[0] * L, sh[1] * L
    cx, cy = x + ca * L / 2, y + sa * L / 2
    e = L / 2 + W + abs(bend) * L + 2
    B = C.box(cx - e + min(sx, 0), cy - e + min(sy, 0), cx + e + max(sx, 0), cy + e + max(sy, 0))
    if B is None:
        return
    ix, X, Y = B

    def loc(ox, oy):
        dx, dy = X - x - ox, Y - y - oy
        t = (dx * ca + dy * sa) / L
        s = (-dx * sa + dy * ca) - bend * L * 4 * np.clip(t, 0, 1) * (1 - np.clip(t, 0, 1)) * 0.5
        hw = _prof(t, kind) * W
        d = np.minimum(hw - np.abs(s), np.minimum(t, 1 - t) * L)
        return t, s / np.maximum(hw, 0.5), d

    if shadow > 0:
        _, _, d = loc(sx, sy)
        C.shade(ix, np.clip(d / (soft * 2.5) + 0.5, 0, 1), shadow)
    t, s, d = loc(0, 0)
    m = np.clip(d / soft + 0.5, 0, 1)
    if not m.any():
        return
    # light across the leaf in screen space
    lx, ly = (X - cx) / (L / 2), (Y - cy) / (L / 2)
    v = val + grad * (lx * light[0] + ly * light[1]) + tip * (t - 0.5) + fold * np.tanh(s * 3) + grain * C.grain[ix]
    if col is not None:
        C.put(ix, m, col(t, s, v))
    elif C.ch == 2:
        C.put(ix, m, np.stack(np.broadcast_arrays(v, hue), -1))
    else:
        C.put(ix, m, np.asarray(val) * (1 + (v - 0))[..., None])


def star(C, x, y, ang, R, val, hue=0.0, grad=0.12, shadow=0.12, light=(0.0, -1.0), lobes=5, depth=0.45, sharp=1.3,
         soft=1.0, grain=0.08, sh=(0.0, 0.4), vein=0.05, squash=1.0, notch=0.3, col=None):
    """A lobed leaf (maple) or a flower centred at (x, y)."""
    sx, sy = sh[0] * R, sh[1] * R
    e = R + 2
    B = C.box(x - e + min(sx, 0), y - e + min(sy, 0), x + e + max(sx, 0), y + e + max(sy, 0))
    if B is None:
        return
    ix, X, Y = B
    ca, sa = math.cos(ang), math.sin(ang)

    def loc(ox, oy):
        dx, dy = X - x - ox, Y - y - oy
        u, w = dx * ca + dy * sa, (-dx * sa + dy * ca) / squash
        th = np.arctan2(w, u); r = np.hypot(u, w)
        k = np.abs(np.cos(th * lobes / 2)) ** sharp
        rr = R * (1 - depth + depth * k) * (1 - notch * sstep(2.3, 3.1, np.abs(th)))
        return th, r / rr, rr - r, k

    if shadow > 0:
        C.shade(ix, np.clip(loc(sx, sy)[2] / (soft * 2.5) + 0.5, 0, 1), shadow)
    th, r, d, k = loc(0, 0)
    m = np.clip(d / soft + 0.5, 0, 1)
    if not m.any():
        return
    lx, ly = (X - x) / R, (Y - y) / R
    v = val + grad * (lx * light[0] + ly * light[1]) + vein * (k - 0.5) + 0.06 * (r - 0.5) + grain * C.grain[ix]
    if col is not None:
        C.put(ix, m, col(r, k, v))
    else:
        C.put(ix, m, np.stack(np.broadcast_arrays(v, hue), -1))


def blob(C, x, y, rx, ry, val, hue=0.0, soft=1.5, ang=0.0, grad=0.0, light=(0.0, -1.0), col=None):
    e = max(rx, ry) + soft + 1
    B = C.box(x - e, y - e, x + e, y + e)
    if B is None:
        return
    ix, X, Y = B
    ca, sa = math.cos(ang), math.sin(ang)
    dx, dy = X - x, Y - y
    u, w = (dx * ca + dy * sa) / rx, (-dx * sa + dy * ca) / ry
    r = np.hypot(u, w)
    m = np.clip((1 - r) * min(rx, ry) / soft + 0.5, 0, 1)
    v = val + grad * ((dx / rx) * light[0] + (dy / ry) * light[1])
    if col is not None:
        C.put(ix, m, col(u, w, v))
    else:
        C.put(ix, m, np.stack(np.broadcast_arrays(v, hue), -1))


def colour(C, P, P2=None, gain=1.0, bias=0.0):
    """Map a (value, hue) canvas through a palette to RGBA."""
    v = C.c[..., 0] * gain + bias
    c = ramp3(P, v)
    if P2 is not None:
        k = np.clip(C.c[..., 1], 0, 1)[..., None]
        c = c + (ramp3(P2, v) - c) * k
    return np.dstack([c, C.a])


_CANVAS = {}


def canvas(key, fn):
    if key not in _CANVAS:
        _CANVAS[key] = fn()
    return _CANVAS[key]


# ---------------------------------------------------------------- leaf clusters
# L: leaf length in pixels of a 256 tile; W: half width over length
STYLES = {
    "oak": dict(kind="dab2", L=17, W=0.25, n=(5, 7)),
    "birch": dict(kind="drop", L=17, W=0.27, n=(4, 6)),
    "maple": dict(kind="star", L=17, W=0.5, n=(1, 1), depth=0.4, sharp=1.2),
    "bush": dict(kind="dab2", L=18, W=0.28, n=(5, 6)),
}


def scatter(rng, inside, n, gap, box, tries=30):
    """Up to n points in box that satisfy inside(x, y), kept `gap` apart."""
    pts = []
    for _ in range(n * tries):
        x, y = rng.uniform(box[0], box[2]), rng.uniform(box[1], box[3])
        if inside(x, y) and all((x - a) ** 2 + (y - b) ** 2 > gap * gap for a, b in pts):
            pts.append((x, y))
            if len(pts) == n:
                break
    return pts


def lobes_for(rng, k=5, spread=0.55, r=(0.36, 0.5), heart=0.55, squash=1.0):
    out = [(0.0, 0.0, heart)] if heart else []
    ph = rng.uniform(0, TAU)
    for i in range(k):
        a = ph + TAU * i / k + rng.uniform(-0.4, 0.4)
        d = spread * rng.uniform(0.8, 1.1)
        out.append((math.cos(a) * d, math.sin(a) * d * squash, rng.uniform(*r)))
    return out


def rosette(C, st, x, y, s, val, hue=0.0, light=(0.0, -1.0), squash=0.85, tilt=0.0, halo=0.16, grad=0.07, tip=0.16,
            var=0.04, sh=None, n=None, ang=None):
    """One spray with a dark halo that keeps it apart from its neighbours."""
    rng = C.rng
    sh = sh or (-light[0] * 0.35, -light[1] * 0.35)
    if halo > 0:
        R = s * 1.05
        B = C.box(x - R * 1.7, y - R * 1.7, x + R * 1.7, y + R * 1.7)
        if B is not None:
            ix, X, Y = B
            d = np.hypot(X - x - sh[0] * s, Y - y - sh[1] * s) / R
            C.shade(ix, np.clip((1.15 - d) * 2.2, 0, 1), halo)
    if st["kind"] == "star":
        a = rng.uniform(0, TAU) if ang is None else ang
        star(C, x, y, a, s * rng.uniform(0.9, 1.12), val + rng.uniform(-var, var), hue, grad=grad * 1.6, shadow=0.0,
             light=light, lobes=5, depth=st.get("depth", 0.5), sharp=st.get("sharp", 1.3), vein=0.07,
             squash=min(1, squash * rng.uniform(0.85, 1.1)), notch=0.35, grain=0.06)
        return
    n = n or int(rng.integers(st["n"][0], st["n"][1] + 1))
    a0 = rng.uniform(0, TAU) if ang is None else ang
    ct, stt = math.cos(tilt), math.sin(tilt)
    items = []
    for k in range(n):
        a = a0 + k / n * TAU + rng.uniform(-0.3, 0.3)
        u, w = math.cos(a), math.sin(a) * squash
        dx, dy = u * ct - w * stt, u * stt + w * ct
        items.append((dx * light[0] + dy * light[1], math.atan2(dy, dx), math.hypot(dx, dy)))
    for up, a, f in sorted(items):
        L = s * rng.uniform(0.75, 1.15) * max(f, 0.6)
        o = s * rng.uniform(-0.1, 0.12)
        leaf(C, x + math.cos(a) * o, y + math.sin(a) * o, a, L, s * st["W"] * rng.uniform(0.85, 1.15),
             val + grad * up + rng.uniform(-var, var), hue + rng.uniform(-0.06, 0.06), st["kind"], grad=0.04, fold=0.03,
             shadow=0.0, light=light, bend=rng.uniform(-0.12, 0.12), tip=tip, grain=0.05)


def foliage(style="oak", S=244, seed=0, scale=1.5, view="side", k=5, spread=0.55, r=(0.36, 0.5), heart=0.55, squash=1.0,
            lobes=None, dark=0.3, mid=0.5, lit=0.74, hot=0.9, contrast=0.14, local=0.14, cover=0.55, gap=1.45,
            fill=0.7, body=1.0, dapple=0.05, W=None, halo=0.16, group=0.5, margin=1.0, edge=0.0, C=None, at=None,
            midcover=0.85, hotn=0.25, **sk):
    """A cluster painted in passes, as a painter would: a dark body, a
    middle tone, then sunlit sprays in loose groups and a few highlights.
    view "side" lights it from the top of the tile, "top" from the middle."""
    st = STYLES[style] if isinstance(style, str) else style
    W = W or S
    C = C or Canvas(W, S, 2, seed)
    rng = C.rng
    s = st["L"] * min(S, W) / 256 * scale
    x0, y0, bw, bh = at or (0, 0, W, S)
    side = view == "side"
    L = np.array(lobes or lobes_for(rng, k, spread, r, heart, squash), float)
    lo = (L[:, :2] - L[:, 2:]).min(0); hi = (L[:, :2] + L[:, 2:]).max(0)
    mg = s * margin + 3
    f = min((bw - 2 * mg) / (hi[0] - lo[0]), (bh - 2 * mg) / (hi[1] - lo[1]))
    md = (lo + hi) / 2
    cx, cy = x0 + bw / 2, y0 + bh / 2
    P = np.array([((a - md[0]) * f + cx, (b - md[1]) * f + cy, c * f) for a, b, c in L])
    ext = (hi - lo) * f / 2
    lh = rng.uniform(0.1, 0.9, len(P)); lb = rng.uniform(-dapple, dapple, len(P))
    G = fbm2(C.h, C.w, (max(2, int(C.w / (s * 5))), max(2, int(C.h / (s * 5)))), seed + 17, 2)
    G = (G - G.mean()) / (G.std() + 1e-6)

    def lightat(x, y):
        if side:
            return (0.0, -1.0)
        dx, dy = x - cx, y - cy
        d = math.hypot(dx, dy) + 1e-6
        return (-dx / d * 0.7, -dy / d * 0.7)

    def info(x, y):
        """light on the point, its lobe, how near the rim of the lobe."""
        q = (np.array([x, y]) - P[:, :2]) / P[:, 2:]
        e = np.hypot(q[:, 0], q[:, 1])
        if side:
            l = -q[:, 1] * 0.85 + 0.3 * (0.6 - e)
        else:
            o = P[:, :2] - [cx, cy]; o = o / (np.linalg.norm(o, axis=1, keepdims=True) + 1e-6)
            l = 0.5 - 0.9 * e - 0.5 * (q * o).sum(1)
        i = int(np.argmax(np.where(e < 1.05, l, -9 + -e)))
        u, v = (x - cx) / ext[0], (y - cy) / ext[1]
        w = -v if side else 0.5 - 0.8 * math.hypot(u, v)
        return float(np.clip(l[i], -1, 1)), i, float(e.min()), w, math.atan2(q[i, 1], q[i, 0]), float(e[i])

    bx = (cx - ext[0] - s, cy - ext[1] - s, cx + ext[0] + s, cy + ext[1] + s)

    def pts(reach, gp):
        ins = lambda x, y: (np.hypot(P[:, 0] - x, P[:, 1] - y) < P[:, 2] * reach).any()
        return scatter(rng, ins, 400, gp * s, bx, 4)

    if fill:
        for px, py, pr in P:
            blob(C, px, py, pr * fill, pr * fill, dark - 0.06, 0.3, soft=2)
    if body:
        for x, y in pts(body * 0.92, 1.15):
            l, i, e, w, a, ei = info(x, y)
            rosette(C, st, x, y, s * 1.15, dark + contrast * 0.5 * w + rng.uniform(-0.05, 0.05), 0.3, lightat(x, y),
                    halo=0.06, grad=0.04, tip=0.06, tilt=a + math.pi / 2)
    passes = []
    for x, y in pts(1.0, gap * 0.95):
        l, i, e, w, a, ei = info(x, y)
        if body and rng.random() > midcover + 0.3 * l and e < 0.7:
            continue
        val = mid + lb[i] + contrast * w + local * l + rng.uniform(-dapple, dapple) + (edge if e > 0.7 else 0)
        passes.append((l + rng.uniform(-0.3, 0.3), x, y, val, lh[i], a, ei))
    for _, x, y, val, h, a, ei in sorted(passes):
        rosette(C, st, x, y, s * rng.uniform(0.88, 1.1), val, h + rng.uniform(-0.15, 0.15), lightat(x, y),
                squash=0.95 - 0.2 * min(ei, 1), tilt=a + math.pi / 2, halo=halo * 0.7, **sk)
    passes = []
    for x, y in pts(0.95, gap):
        l, i, e, w, a, ei = info(x, y)
        g = G[int(np.clip(y, 0, C.h - 1)), int(np.clip(x, 0, C.w - 1))]
        p = cover + 0.7 * l + 0.35 * w + group * 0.5 * g
        if rng.random() > p:
            continue
        val = lit + lb[i] + contrast * 0.7 * w + local * 0.6 * l + rng.uniform(-dapple, dapple)
        if rng.random() < hotn + 0.2 * l:
            val = hot + rng.uniform(-0.04, 0.04) + 0.05 * w
        passes.append((val, x, y, val, lh[i], a, ei))
    for _, x, y, val, h, a, ei in sorted(passes):
        rosette(C, st, x, y, s * rng.uniform(0.8, 1.05), val, h + rng.uniform(-0.2, 0.2), lightat(x, y),
                squash=0.95 - 0.2 * min(ei, 1), tilt=a + math.pi / 2, halo=halo, **sk)
    return C


BARK = ("#241c16", "#3a2e22", "#50402e", "#68543c", "#826c50")


def bark_tile(w=116, h=244, seed=0, P=BARK, ridges=8):
    """Furrowed bark that wraps around u."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w] / np.array([h, w])[:, None, None]
    warp = fbm2(h, w, (3, 3), seed, 3, True) - 0.5
    rows = 3
    K = ridges * rows
    cx = (np.arange(K) % ridges + rng.uniform(0.15, 0.85, K)) / ridges
    cy = (np.arange(K) // ridges + rng.uniform(0, 1, K)) / rows
    cv = rng.uniform(-1, 1, K)
    X = (x + warp * 0.12) % 1
    d1 = np.full((h, w), 9.0); d2 = d1.copy(); idv = np.zeros((h, w)); off = d1 * 0
    for i in range(K):
        dx = (X - cx[i] + 0.5) % 1 - 0.5
        dy = (y - cy[i] + 0.5) % 1 - 0.5
        d = np.hypot(dx * ridges, dy * rows)
        near = d < d1
        d2 = np.where(near, d1, np.minimum(d2, d))
        idv = np.where(near, cv[i], idv); off = np.where(near, dx * ridges, off)
        d1 = np.where(near, d, d1)
    furrow = 1 - sstep(0.05, 0.4, d2 - d1)
    fine = fbm2(h, w, (20, 4), seed + 5, 2, True) - 0.5
    v = 0.6 + idv * 0.12 - furrow * 0.38 + fine * 0.4 + warp * 0.3 + 0.15 * (0.5 - np.abs(off)) - off * 0.15
    return np.dstack([ramp3(P, v), np.ones((h, w))])


# ---------------------------------------------------------------- more painting


def stroke(C, pts, w0, w1=None, val=0.5, hue=0.0, col=None, soft=1.0, grad=0.0, light=(0.0, -1.0), shadow=0.0,
           sh=(0.0, 3.0), val1=None, grain=0.04):
    """A tapering brush stroke through 2D points. w0, w1 are half widths.
    col(t, s, v) -> rgb with t along the stroke and s across it."""
    P = np.asarray(pts, float)
    w1 = w0 if w1 is None else w1
    val1 = val if val1 is None else val1
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    acc = np.concatenate([[0], np.cumsum(seg)])
    tot = max(acc[-1], 1e-6)
    e = max(w0, w1) + 3
    lo, hi = P.min(0) - e, P.max(0) + e
    B = C.box(lo[0] + min(sh[0], 0), lo[1] + min(sh[1], 0), hi[0] + max(sh[0], 0), hi[1] + max(sh[1], 0))
    if B is None:
        return
    ix, X, Y = B

    def loc(ox, oy):
        shp = np.broadcast(X, Y).shape
        best = np.full(shp, -1e9); T = np.zeros(shp); S = np.zeros(shp); O = np.zeros(shp)
        for i in range(len(P) - 1):
            ax, ay = P[i]; dx, dy = P[i + 1] - P[i]
            l2 = max(dx * dx + dy * dy, 1e-9)
            px, py = X - ox - ax, Y - oy - ay
            u = np.clip((px * dx + py * dy) / l2, 0, 1)
            qx, qy = px - u * dx, py - u * dy
            t = (acc[i] + u * seg[i]) / tot
            w = w0 + (w1 - w0) * t
            d = w - np.hypot(qx, qy)
            k = d > best
            best = np.where(k, d, best); T = np.where(k, t, T)
            S = np.where(k, (-qx * dy + qy * dx) / math.sqrt(l2) / np.maximum(w, 0.5), S)
            O = np.where(k, (qx * light[0] + qy * light[1]) / np.maximum(w, 0.5), O)
        return T, S, O, best

    if shadow > 0:
        C.shade(ix, np.clip(loc(*sh)[3] / (soft * 2) + 0.5, 0, 1), shadow)
    t, s, o, d = loc(0, 0)
    m = np.clip(d / soft + 0.5, 0, 1)
    if not m.any():
        return
    v = val + (val1 - val) * t + grad * np.clip(o, -1, 1) + grain * C.grain[ix]
    C.put(ix, m, col(t, s, v) if col is not None else np.stack(np.broadcast_arrays(v, hue), -1))


def curve(p0, p1, p2, n=6):
    """Points on a quadratic curve."""
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2 = (np.asarray(p, float) for p in (p0, p1, p2))
    return (1 - t) ** 2 * p0 + 2 * t * (1 - t) * p1 + t * t * p2


def rgbcanvas(C, P, P2=None, gain=1.0, bias=0.0):
    """A (value, hue) canvas turned into an rgb canvas to paint over."""
    img = colour(C, P, P2, gain, bias)
    D = Canvas(C.w, C.h, 3, 0, C.wrap)
    D.c, D.a, D.rng, D.grain = img[..., :3].copy(), img[..., 3].copy(), C.rng, C.grain
    return D


def rgba(C):
    return np.dstack([np.clip(C.c[..., :3], 0, 1), np.clip(C.a, 0, 1)])


def ink(P):
    """col function for strokes and leaves: the value through palette P."""
    return lambda t, s, v: ramp3(P, v)


def shift(a, dx, dy):
    """Image moved by (dx, dy) pixels, edges repeated."""
    h, w = a.shape[:2]
    ys = np.clip(np.arange(h) - int(dy), 0, h - 1); xs = np.clip(np.arange(w) - int(dx), 0, w - 1)
    return a[ys][:, xs]


SNOW = pal(["#4a5c84", "#6c7ea6", "#94a4c4", "#bcc6dc", "#dcdfe8", "#f2f0f0"])


class Lumps:
    """A height field of soft lumps, for snow and other pillowy masses."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.z = np.zeros((h, w))

    def add(self, x, y, rx, ry=None, k=1.0, ang=0.0):
        ry = ry or rx
        e = max(rx, ry) + 1
        x0, x1 = max(int(x - e), 0), min(int(x + e) + 1, self.w)
        y0, y1 = max(int(y - e), 0), min(int(y + e) + 1, self.h)
        if x1 <= x0 or y1 <= y0:
            return
        X, Y = np.arange(x0, x1)[None] + 0.5 - x, np.arange(y0, y1)[:, None] + 0.5 - y
        ca, sa = math.cos(ang), math.sin(ang)
        q = ((X * ca + Y * sa) / rx) ** 2 + ((-X * sa + Y * ca) / ry) ** 2
        z = np.sqrt(np.maximum(1 - q, 0)) * k * min(rx, ry)
        R = self.z[y0:y1, x0:x1]
        # smooth union
        m = 0.35 * min(rx, ry) + 1e-6
        hh = np.clip(0.5 + 0.5 * (z - R) / m, 0, 1)
        self.z[y0:y1, x0:x1] = np.where((z > 0) & (R > 0), R + (z - R) * hh + m * hh * (1 - hh) * 0.5, np.maximum(R, z))

    def along(self, Q, r0, r1, rng, k=1.0, jit=0.25, every=0.7):
        Q = np.asarray(Q, float)
        seg = np.linalg.norm(np.diff(Q, axis=0), axis=1); acc = np.concatenate([[0], np.cumsum(seg)])
        d = 0.0
        while d <= acc[-1]:
            f = d / max(acc[-1], 1e-6); r = (r0 + (r1 - r0) * f) * rng.uniform(1 - jit, 1 + jit)
            x, y = np.interp(d, acc, Q[:, 0]), np.interp(d, acc, Q[:, 1])
            self.add(x + rng.uniform(-0.3, 0.3) * r, y + rng.uniform(-0.3, 0.3) * r, r, r * 0.85, k)
            d += max(r * every, 1.5)


# ---------------------------------------------------------------- conifers
def lay_snow(D, z, x0, y0, P=SNOW, val=0.66, drop=4, cast=0.5, k=1.0, light=(0.0, -1.0), soft=2, wrap=False):
    """Composite a patch of snow heights onto rgb canvas D at (x0, y0)."""
    h, w = z.shape
    ix = (slice(y0, y0 + h), (np.arange(x0, x0 + w) % D.w) if wrap else slice(x0, x0 + w))
    z = blur(z, 1)
    cov = np.clip((z - 0.6) / 1.2, 0, 1)
    sub_ = D.c[ix]; sa = D.a[ix]
    sh = blur(shift(cov, -light[0] * drop, -light[1] * drop), 2)[..., None] * cast
    sub_ = sub_ * (1 - sh * np.array([1.0, 0.88, 0.62]))
    gy, gx = np.gradient(blur(z, soft))
    r = np.clip(-(gx * light[0] + gy * light[1]) * k, -1, 1)
    c = ramp3(P, val + 0.32 * r + 0.08 * D.grain[ix])
    kk = np.where(sa > 0.02, cov, (cov > 0.02).astype(float))[..., None]
    D.c[ix] = sub_ + (c - sub_) * kk
    D.a[ix] = np.maximum(sa, cov)


def bough_arms(rng, cx, top, L, W, pairs=3, spread=1.0, curl=0.45):
    """Skeleton of one conifer bough hanging down from (cx, top), L long and
    about W wide. Returns arms [(path, t0, side)], the spine last."""
    arms = []
    T = lambda x, y: np.array([cx + x, top + y])
    sway = rng.uniform(-0.05, 0.05) * W
    spine = curve(T(0, 0), T(sway, L * 0.5), T(sway * 0.5, L), 8)
    for i in range(pairs):
        for sd in (-1, 1):
            u = i / max(pairs - 1, 1)
            t = 0.1 + 0.5 * u + (0.04 if sd > 0 else 0) + rng.uniform(-0.02, 0.02)
            p, a0 = along(spine, t)
            l = W * (0.66 - 0.3 * u) * rng.uniform(0.9, 1.08)
            a = a0 - sd * (spread - 0.5 * u) + rng.uniform(-0.08, 0.08)
            d = np.array([math.cos(a), math.sin(a)])
            b = a + sd * curl
            e = np.array([math.cos(b), math.sin(b)])
            c = p + d * l * 0.55
            arms.append((curve(p, c, c + e * l * 0.5, 5), t, sd))
    arms.sort(key=lambda q: q[1])
    arms.append((spine, 0.0, 0))
    return arms


def bough_dabs(rng, arms, L, s=0.24, step=0.42, fan=0.6):
    """Fingers along each arm: [(x, y, ang, len, t, off, arm)]."""
    out = []
    S = L * s
    for k, (Q, t0, sd) in enumerate(arms):
        ln = np.linalg.norm(np.diff(Q, axis=0), axis=1).sum()
        f0 = 0.05 if sd else 0.1
        n = max(2, int(round(ln * (0.85 - f0) / (S * step))))
        for j in range(n):
            f = f0 + (0.82 - f0) * j / n
            p, a = along(Q, f)
            t = t0 + (f * ln / L) * (0.7 if sd else 1.0)
            for d in ((-1, 1) if j % 2 else (1, -1)):
                l = S * (1 - 0.25 * f) * rng.uniform(0.85, 1.12)
                ang = a + d * fan * (1 - 0.3 * f) + rng.uniform(-0.12, 0.12)
                out.append((p[0], p[1], ang, l, t, f if sd else 0.1, k))
        p, a = along(Q, 0.78)
        out.append((p[0], p[1], a, max(ln * 0.22 + S * 0.3, S * 0.8), t0 + ln / L * 0.7, 0.9 if sd else 0.0, k))
    return out


def bough_light(t, off, peak=0.6):
    """How lit a point of a bough is: dark at the root, brightest on the
    outer spine, falling off along the side arms."""
    g = 0.1 + 0.9 * sstep(0.0, peak, t)
    return float(g * (1 - 0.65 * off))


def paint_arms(C, arms, dabs, L, dark=0.15, mid=0.42, lit=0.8, hot=0.98, w=0.22, kind="sprig", under=0.06, hue=None,
               cover=0.45, peak=0.6):
    """Paint one bough: a dark body hanging beneath, a middle tone, then
    sunlit fingers gathered on the spine."""
    rng = C.rng
    hue = rng.uniform(0.2, 0.8) if hue is None else hue
    u = L * under
    for Q, t0, sd in arms:
        stroke(C, Q[1:4] + [0, u * 0.6], L * 0.05, L * 0.03, dark, 0.2)
    for x, y, a, l, t, off, k in dabs:
        leaf(C, x, y + u, a, l * 1.06, l * w * 1.25, dark + 0.06 * t, 0.2, kind, grad=0.02, fold=0.0, shadow=0.04,
             tip=0.05, sh=(0, 0.2))
    for k in range(len(arms)):
        A = [d for d in dabs if d[6] == k][::-1]
        for x, y, a, l, t, off, _ in A:
            g = bough_light(t, off, peak)
            leaf(C, x, y, a, l, l * w * 1.15, mid - 0.16 + 0.22 * g + rng.uniform(-0.03, 0.03), hue + rng.uniform(-0.2, 0.2),
                 kind, grad=0.05, fold=0.03, shadow=0.12, tip=0.12, sh=(0, 0.25), grain=0.05)
        for x, y, a, l, t, off, _ in A:
            g = bough_light(t, off, peak)
            if g + rng.uniform(-0.2, 0.2) < cover:
                continue
            v = min(lit - 0.4 + 0.56 * g + rng.uniform(-0.06, 0.06), hot)
            ca, sa = math.cos(a), math.sin(a)
            leaf(C, x + ca * l * 0.12, y + sa * l * 0.12 - l * 0.12, a, l * 0.85, l * w * 1.05, v, hue + rng.uniform(-0.3, 0.3),
                 kind, grad=0.06, fold=0.03, shadow=0.1, tip=0.14, sh=(0, 0.22), grain=0.05)


def snow_arms(D, arms, dabs, L, P=SNOW, amt=1.0, val=0.68, w=0.2, seed=0, t0=0.12, reach=0.8, wrap=False):
    """Lay a cushion of snow with soft fingers over a painted bough, leaving
    the root and the outer fingers bare."""
    rng = np.random.default_rng(seed)
    J = rng.uniform(-1, 1, (len(dabs), 3))
    n = len(arms)
    A = np.vstack([q[0] for q in arms])
    e = L * 0.4 + 8
    x0, y0 = (A.min(0) - e).astype(int)
    x1, y1 = (A.max(0) + e).astype(int)
    if not wrap:
        x0, x1 = max(x0, 0), min(x1, D.w)
    y0, y1 = max(y0, 0), min(y1, D.h)
    if x1 - x0 < 6 or y1 - y0 < 6:
        return
    groups = [list(range(n - 1)), [n - 1]]
    for gi, G in enumerate(groups):
        Z = Lumps(x1 - x0, y1 - y0)
        for (x, y, a, l, t, off, k), j in zip(dabs, J):
            if k not in G or t < t0 or off > reach + 0.1 * j[1]:
                continue
            ca, sa = math.cos(a), math.sin(a)
            ll = l * amt * (0.95 + 0.15 * j[0])
            r = l * w * 1.25 * amt
            Z.add(x - x0 + ca * ll * 0.5, y - y0 + sa * ll * 0.5 - l * 0.12, ll * 0.55, r, 1.0, a)
        for k in G:
            Q, ta, sd = arms[k]
            for f in np.linspace(0.0 if sd else t0 + 0.05, 0.7 if sd else 0.8, 6):
                p, a = along(Q, f)
                r = L * (0.08 if sd else 0.1) * (1 - 0.5 * f) * amt
                Z.add(p[0] - x0, p[1] - y0 - L * 0.03, r * 1.4, r, 1.2, a)
        lay_snow(D, Z.z, x0, y0, P, val + 0.06 * gi, max(2, L * 0.05), 0.55, 1.3, soft=max(2, L * 0.02), wrap=wrap)


def fit_bough(arms, dabs, L, W, H, m=4, under=0.07):
    """Scale a bough's skeleton to fill its tile."""
    P = []
    for x, y, a, l, *_ in dabs:
        ca, sa = math.cos(a), math.sin(a)
        e = l * 0.24
        tx, ty = x + ca * l * 1.1, y + sa * l * 1.1 + L * under
        mx, my = x + ca * l * 0.5, y + sa * l * 0.5
        P += [(x, y - e * 0.5), (tx, ty)]
        P += [(mx + q * sa * e, my - q * ca * e + o) for q in (-1, 1) for o in (0, L * under)]
    P = np.array(P)
    lo, hi = P.min(0), P.max(0)
    k = min((W - 2 * m) / (hi[0] - lo[0]), (H - 2 * m) / (hi[1] - lo[1]))
    o = np.array([W, H]) / 2 - (lo + hi) / 2 * k
    arms = [(Q * k + o, t, sd) for Q, t, sd in arms]
    dabs = [(x * k + o[0], y * k + o[1], a, l * k, *r) for x, y, a, l, *r in dabs]
    return arms, dabs, L * k


def frond(W=180, H=180, seed=0, pairs=3, spread=1.0, s=0.3, w=0.22, kind="sprig", snow=None, P=None, P2=None, amt=1.0,
          t0=0.12, reach=0.8, wide=0.9, curl=0.45, fan=0.62, step=0.5, **kw):
    """One conifer bough seen from above and outside: root at the top of the
    tile, tip at the bottom. Returns a (value, hue) canvas, or RGBA laden
    with snow when `snow` (a palette) is given."""
    C = Canvas(W, H, 2, seed)
    rng = C.rng
    L = H * 0.8
    arms = bough_arms(rng, W / 2, 0, L, W * wide, pairs, spread, curl)
    dabs = bough_dabs(rng, arms, L, s, step, fan)
    arms, dabs, L = fit_bough(arms, dabs, L, W, H)
    paint_arms(C, arms, dabs, L, w=w, kind=kind, **kw)
    if snow is None:
        return C
    D = rgbcanvas(C, P, P2)
    snow_arms(D, arms, dabs, L, snow, amt, 0.68, w, seed, t0, reach)
    return rgba(D)


def leader_tile(W=116, H=116, seed=0, **kw):
    """A narrow bough, lit to its root, for the apex of a conifer."""
    return frond(W, H, seed, **dict(dict(pairs=3, spread=0.85, s=0.32, wide=0.9, dark=0.25, mid=0.48, lit=0.82, peak=0.3,
                                         cover=0.35, t0=0.0, reach=0.7), **kw))


def skirt(W=372, H=116, seed=0, n=4, pairs=2, spread=0.95, s=0.34, w=0.22, kind="sprig", snow=None, P=None, P2=None,
          amt=1.0, fill=0.3, wide=1.15, back=True, top=0.04, length=0.74, dark=0.15, mid=0.42, lit=0.8, hot=0.97,
          cap=False, reach=0.8, **kw):
    """A band of boughs side by side that wraps around a conifer's whorl."""
    C = Canvas(W, H, 2, seed)
    rng = C.rng
    bw = W / n
    L = H * length
    yy = np.arange(H)[:, None] / H
    nz = vnoise(H, W, (n * 3, 1), seed, True)
    C.a[:] = (yy < fill + 0.2 * (nz - 0.5)).astype(float)
    C.c[..., 0] = dark - 0.02; C.c[..., 1] = 0.2

    def make(x, y, l, pr):
        arms = bough_arms(rng, x, y, l, bw * wide, pr, spread)
        return arms, bough_dabs(rng, arms, l, s, 0.5), l

    def wrapped(arms, dabs, l):
        A = np.vstack([q[0] for q in arms])
        for o in (-W, 0, W):
            if A[:, 0].max() + o + l > 0 and A[:, 0].min() + o - l < W:
                yield [(Q + [o, 0], t, sd) for Q, t, sd in arms], [(x + o, *r) for x, *r in dabs]

    if back:
        for i in range(n):
            arms, dabs, l = make(bw * i, H * 0.02, L * 0.8, 2)
            for A, B in wrapped(arms, dabs, l):
                C.rng = np.random.default_rng(seed * 31 + 50 + i)
                paint_arms(C, A, B, l, dark, dark + 0.14, mid, mid + 0.1, w, kind, 0.05, cover=0.6)
    sets = [make(bw * (i + 0.5), H * (top + rng.uniform(0, 0.04)), L, pairs) for i in range(n)]
    for i, (arms, dabs, l) in enumerate(sets):
        for A, B in wrapped(arms, dabs, l):
            C.rng = np.random.default_rng(seed * 31 + i)
            paint_arms(C, A, B, l, dark, mid, lit, hot, w, kind, 0.05, **kw)
    C.rng = rng
    if snow is None:
        return C
    D = rgbcanvas(C, P, P2)
    if cap:
        D.c[yy[:, 0] < fill * 0.8] = ramp3(snow, 0.7)
    for i, (arms, dabs, l) in enumerate(sets):
        snow_arms(D, arms, dabs, l, snow, amt, 0.68, w, seed * 17 + i, 0.0 if cap else 0.1, reach, True)
    return rgba(D)


# ---------------------------------------------------------------- winter
FROSTED = pal(["#4c5470", "#6a7290", "#8c94ae", "#aeb6ca", "#ccd4e0", "#e8eef4"])
TWIG = pal(["#2c2c3a", "#403e50", "#585668", "#727084"])


def birch_bark(w=84, h=244, seed=0):
    """White birch bark with dark lenticels, wrapping around u."""
    P = pal(["#8a8c9c", "#a8aab8", "#c4c6d0", "#d8dae2", "#e8eaee"])
    C = Canvas(w, h, 3, seed, wrap=True)
    rng = C.rng
    nz = fbm2(h, w, (3, 8), seed, 3, True)
    C.a[:] = 1
    C.c[:] = ramp3(P, 0.62 + (nz - 0.5) * 0.9)
    D = pal(["#2a2630", "#3c3644", "#544c5c"])
    for _ in range(46):
        x, y, l = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(5, 16)
        stroke(C, [(x, y), (x + l / 2, y + rng.uniform(-1, 1.5)), (x + l, y)], rng.uniform(1.0, 2.2), 0.6,
               rng.uniform(0.2, 1.0), col=ink(D))
    for _ in range(7):
        x, y, l = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(10, 20)
        stroke(C, [(x - l, y + 6), (x, y), (x + l, y + 6)], 2.5, 1.5, 0.3, col=ink(D))
        stroke(C, [(x - 2, y), (x + 2, y)], 5, 4, 0.2, col=ink(D))
    return rgba(C)


def walk(rng, p, a, L, n=5, pull=0.0, toward=math.pi / 2, wob=0.15):
    """A wandering 2D path from p, turning `pull` of the way toward an angle each step."""
    pts = [np.asarray(p, float)]
    for _ in range(n):
        da = (toward - a + math.pi) % TAU - math.pi
        a += da * pull + rng.uniform(-wob, wob)
        pts.append(pts[-1] + np.array([math.cos(a), math.sin(a)]) * L / n)
    return np.array(pts)


def along(Q, f):
    """Point and heading at share f of a path."""
    m = len(Q) - 1
    i = min(int(f * m), m - 1)
    e = Q[i + 1] - Q[i]
    return Q[i] + e * (f * m - i), math.atan2(e[1], e[0])


def rime(D, Q, w0, w1, v, rng, frost=FROSTED, wood=TWIG, coat=0.85):
    """One frosted twig: dark wood beneath a pale crust."""
    stroke(D, Q + [0.7, 1.5], w0, w1, rng.uniform(0.3, 0.9), col=ink(wood), grad=0.2)
    if coat:
        stroke(D, Q - [0.2, 0.5], w0 * coat, w1 * coat, v, col=ink(frost), grad=0.22, val1=v - 0.1)


def fit(T, W, H, m=6):
    """Scale and centre a list of (path, ...) to fill a W x H tile."""
    A = np.vstack([t[0] for t in T])
    lo, hi = A.min(0), A.max(0)
    k = min((W - 2 * m) / (hi[0] - lo[0]), (H - 2 * m) / (hi[1] - lo[1]))
    o = np.array([W, H]) / 2 - (lo + hi) / 2 * k
    return [(t[0] * k + o, *t[1:]) for t in T]


def rime_tile(S=244, seed=0, view="side", berries=0.015):
    """A spray of frosted, weeping birch twigs. "side" arches over and
    hangs; "top" radiates from the middle."""
    D = Canvas(S, S, 3, seed)
    rng = D.rng
    main, fine = [], []
    if view == "side":
        # an arching limb with side limbs, all trailing hanging twigs
        arms = [(-1, 0.2), (1, 0.2), (-0.65, -0.3), (0.65, -0.3), (-0.3, -0.7), (0.3, -0.6), (-0.12, 0.3), (0.15, 0.5)]
        for o, lift in arms:
            a = -math.pi / 2 + o * 1.2 + rng.uniform(-0.25, 0.25)
            if abs(o) < 0.2:
                a = math.pi / 2 - o * 6
            Q = walk(rng, (o * 35, lift * 50 + rng.uniform(-15, 15)), a, rng.uniform(80, 120), 7, 0.2, math.pi / 2, 0.14)
            main.append((Q, 3.4, 1.8))
            for j in range(8):
                p, b = along(Q, 0.2 + 0.8 * j / 7)
                R = walk(rng, p, b + rng.uniform(-0.6, 0.6), rng.uniform(45, 110), 5, 0.35, math.pi / 2 + rng.uniform(-0.3, 0.3), 0.15)
                fine.append((R, 2.4, 1.7))
                for _ in range(2):
                    p2, b2 = along(R, rng.uniform(0.2, 0.7))
                    fine.append((walk(rng, p2, b2 + rng.choice([-1, 1]) * 0.6, rng.uniform(20, 40), 3, 0.35), 2.0, 1.6))
    else:
        for i in range(10):
            a = TAU * i / 10 + rng.uniform(-0.25, 0.25)
            Q = walk(rng, (math.cos(a) * 6, math.sin(a) * 6), a, rng.uniform(85, 110), 6, 0, 0, 0.18)
            main.append((Q, 3.6, 1.8))
            for j in range(7):
                p, b = along(Q, 0.25 + 0.75 * j / 6)
                sd = 1 if j % 2 else -1
                R = walk(rng, p, b + sd * rng.uniform(0.4, 0.8), rng.uniform(30, 50), 4, 0.15, b, 0.15)
                fine.append((R, 2.4, 1.7))
                p2, b2 = along(R, 0.5)
                fine.append((walk(rng, p2, b2 - sd * 0.6, 20, 2, 0), 2.0, 1.6))
    A = fit(fine + main, S, S, 8)
    fine, main = A[:len(fine)], A[len(fine):]
    idx = rng.permutation(len(fine))
    half = len(fine) // 2
    for i in idx[:half]:
        Q, w0, w1 = fine[i]
        rime(D, Q, w0, w1, rng.uniform(0.4, 0.6), rng, coat=0.8 if rng.random() < 0.8 else 0)
    for Q, w0, w1 in main:
        rime(D, Q, w0, w1, 0.7, rng)
    Z = Lumps(S, S)
    for Q, w0, w1 in main:
        Z.along(Q[1:5] - [0, 2], 4.5, 3.0, rng, 1.0, 0.4, 1.1)
    lay_snow(D, Z.z, 0, 0, SNOW, 0.76, 3, 0.3, 1.0, soft=1)
    for i in idx[half:]:
        Q, w0, w1 = fine[i]
        rime(D, Q, w0, w1, rng.uniform(0.7, 0.98), rng, coat=0.9)
        if rng.random() < 0.3:
            q, _ = along(Q, rng.uniform(0.2, 0.8))
            blob(D, q[0], q[1], 3.2, 2.6, 0.75, grad=0.3, col=ink(SNOW), soft=1)
    R = pal(["#6a2a34", "#9a4048", "#c06a6a"])
    for Q, w0, w1 in fine:
        if rng.random() < berries:
            blob(D, Q[-1][0], Q[-1][1], 2.8, 3.4, 0.5, grad=0.4, col=ink(R), soft=1)
    return rgba(D)


def shrub_tile(W=180, H=148, seed=0, n=13, view="side"):
    """Stiff bare twigs fanning up from the ground, crusted with snow."""
    D = Canvas(W, H, 3, seed)
    rng = D.rng
    F = pal(["#3a3e54", "#565a74", "#787c96", "#a0a4ba", "#c6c8d8", "#e8e6ec"])
    Wd = pal(["#2a2834", "#3e3a48", "#544e5c"])
    stems = []
    for i in range(n):
        if view == "side":
            o = (i / (n - 1)) * 2 - 1 + rng.uniform(-0.08, 0.08)
            a = -math.pi / 2 + o * 1.1
            L = H * (0.88 - 0.3 * abs(o) ** 1.5) * rng.uniform(0.7, 1.0)
            Q = walk(rng, (W / 2 + o * W * 0.14, H - 6), a, L, 5, 0.12, -math.pi / 2, 0.14)
        else:
            a = TAU * i / n + rng.uniform(-0.2, 0.2)
            Q = walk(rng, (W / 2 + math.cos(a) * 10, H / 2 + math.sin(a) * 10), a, W * rng.uniform(0.3, 0.42), 4, 0, 0, 0.15)
        kids = []
        for j in range(int(rng.integers(2, 4))):
            p, b = along(Q, rng.uniform(0.3, 0.75))
            kids.append(walk(rng, p, b + (1 if j % 2 else -1) * rng.uniform(0.35, 0.7), rng.uniform(18, 34), 3, 0.1, b, 0.15))
        stems.append((Q, kids))
    order = rng.permutation(n)
    for r, i in enumerate(order):
        Q, kids = stems[i]
        v = 0.35 + 0.45 * r / n + rng.uniform(-0.08, 0.08)
        for K in kids:
            rime(D, K, 2.8, 1.9, v, rng, F, Wd, 0.85)
        rime(D, Q, 4.6, 2.2, v + 0.05, rng, F, Wd, 0.85)
        Z = Lumps(W, H)
        for K in [Q] + kids:
            if rng.random() < 0.6:
                f = rng.uniform(0.15, 0.7)
                p, b = along(K, f)
                l = rng.uniform(6, 11)
                Z.add(p[0], p[1] - 1.5, l, rng.uniform(3.2, 4.6), 1.0, b)
        lay_snow(D, Z.z, 0, 0, SNOW, 0.6 + 0.2 * r / n, 3, 0.4, 1.0, soft=1)
    return rgba(D)


def snow_leaves(C, P, P2=None, seed=0, view="side", amt=0.75, s=12):
    """A leaf cluster buried under cushions of snow."""
    D = rgbcanvas(C, P, P2)
    rng = np.random.default_rng(seed)
    a = blur((C.a > 0.5).astype(float), 3)
    val = blur(C.c[..., 0], 4)
    ys, xs = np.where(a > 0.8)
    cx, cy = xs.mean(), ys.mean()
    R = max(xs.std(), ys.std()) * 1.6
    pts = scatter(rng, lambda x, y: a[int(y), int(x)] > 0.8, 300, s * 1.25, (xs.min(), ys.min(), xs.max(), ys.max()), 6)
    G = fbm2(C.h, C.w, 4, seed + 3, 2)
    keep = []
    for x, y in pts:
        up = -(y - cy) / R if view == "side" else 0.6 - math.hypot(x - cx, y - cy) / R
        keep.append((0.35 * up + 1.0 * (val[int(y), int(x)] - 0.5) + 1.5 * (G[int(y), int(x)] - 0.5) + rng.uniform(-0.3, 0.3), x, y))
    keep.sort(reverse=True)
    keep = keep[:int(len(keep) * amt)]
    key = (lambda q: q[2]) if view == "side" else (lambda q: math.hypot(q[1] - cx, q[2] - cy))
    keep.sort(key=key, reverse=True)
    nb = 6
    for b in range(nb):
        Z = Lumps(C.w, C.h)
        for sc, x, y in keep[b * len(keep) // nb:(b + 1) * len(keep) // nb]:
            a0 = math.pi / 2 if view == "side" else math.atan2(y - cy, x - cx)
            Z.add(x, y, s * 1.0, s * 0.75, 1.0, a0 + math.pi / 2)
            for k in range(4):
                an = a0 + (k - 1.5) * 0.55 + rng.uniform(-0.2, 0.2)
                l = s * rng.uniform(0.9, 1.4)
                Z.add(x + math.cos(an) * l * 0.55, y + math.sin(an) * l * 0.55, l * 0.6, s * 0.3, 1.0, an)
        lay_snow(D, Z.z, 0, 0, SNOW, 0.6 + 0.035 * b, 5, 0.5, 1.0, (0, -1) if view == "side" else (-0.4, -0.9))
    return rgba(D)


# ---------------------------------------------------------------- flowers and grass
def blossom(C, x, y, R, P, eye=None, petals=5, depth=0.45, squash=0.85, val=0.7, shadow=0.3, ang=None):
    """A small open flower on an rgb canvas."""
    rng = C.rng
    a = rng.uniform(0, TAU) if ang is None else ang
    star(C, x, y, a, R, val, grad=0.2, shadow=shadow, lobes=petals, depth=depth, sharp=0.7, sh=(0.1, 0.45), vein=0.12,
         squash=squash, notch=0, col=ink(P), grain=0.05)
    if eye is not None:
        blob(C, x, y, R * 0.3, R * 0.3 * squash, 0.6, grad=0.35, col=ink(eye), soft=1)


def bloom_over(C, P, P2, F, eye, n=7, R=11, seed=0, view="side"):
    """A leaf cluster dotted with flowers."""
    D = rgbcanvas(C, P, P2)
    rng = np.random.default_rng(seed)
    D.rng = rng
    a = blur((C.a > 0.5).astype(float), 4)
    ys, xs = np.where(a > 0.9)
    pts = scatter(rng, lambda x, y: a[int(y), int(x)] > 0.9, n, R * 3.2, (xs.min(), ys.min(), xs.max(), ys.max()))
    for x, y in sorted(pts, key=lambda q: q[1]):
        blossom(D, x, y, R * rng.uniform(0.85, 1.15), F, eye, 5, 0.4, 0.8 if view == "side" else 0.95, rng.uniform(0.62, 0.78), 0.4)
    return rgba(D)


def blade(C, x, y, L, lean, w, val, P=None, val1=None, curl=0.5, shadow=0.0, hue=0.0):
    """A grass blade rising from (x, y), leaning `lean` radians off upright."""
    tipx, tipy = x + math.sin(lean) * L, y - math.cos(lean) * L
    c = (x + math.sin(lean) * L * (0.5 - curl * 0.5), y - L * 0.6)
    Q = curve((x, y), c, (tipx, tipy), 6)
    stroke(C, Q, w, 0.6, val, hue, ink(P) if P is not None else None, 1.0, 0.08, (-0.6, -0.8), shadow, (2, 2),
           val + 0.3 if val1 is None else val1)
    return Q


def grass_tile(W=116, H=116, seed=0, n=24, P=None, P2=None, spread=0.95, w=5.0, base=0.22, tall=1.0, seeds=0, root=0.1):
    """A tuft of blades fanning up from the bottom middle."""
    C = Canvas(W, H, 3, seed)
    rng = C.rng
    for i in range(n):
        f = i / max(n - 1, 1)
        o = rng.uniform(-1, 1) if i >= n // 2 else (i / max(n // 2 - 1, 1)) * 2 - 1
        lean = o * spread * 0.7 + rng.uniform(-0.1, 0.1)
        L = H * tall * (0.97 - 0.3 * abs(o)) * (1.0 if i % 5 == 2 else rng.uniform(0.6, 1.0)) * (1 - 0.35 * f)
        Q = P if P2 is None or rng.random() < 0.6 else P2
        v = base + 0.25 * f + rng.uniform(-0.06, 0.06)
        blade(C, W / 2 + o * W * root + rng.uniform(-3, 3), H + 2, L, lean, w * rng.uniform(0.8, 1.2), v, Q, v + 0.42, 0.6, 0.25)
    for i in range(seeds):
        o = (i / max(seeds - 1, 1)) * 1.6 - 0.8 + rng.uniform(-0.1, 0.1)
        S = P if P2 is None else P2
        Q = blade(C, W / 2 + o * W * 0.1, H + 2, H * rng.uniform(0.8, 0.9), o * 0.5, 2.0, 0.5, S, 0.8, 0.3)
        e = Q[-1] - Q[-2]; a = math.atan2(e[1], e[0])
        for k in range(4):
            q = Q[-2] + e * k * 0.4
            leaf(C, q[0], q[1], a + (0.5 if k % 2 else -0.5), H * 0.09, 3.0, 0.75 + 0.05 * k, kind="oval", col=ink(S),
                 shadow=0.2, grad=0.1)
    return rgba(C)


def meadow_tile(W=180, H=116, seed=0, P=None, flowers=(), n=9, tall=4, R=10, blades=60, view="side", petals=6, spikes=None):
    """Wildflowers in grass. flowers: [(petal palette, eye palette)]."""
    C = Canvas(W, H, 3, seed)
    rng = C.rng
    if view == "top":
        cx, cy = W / 2, H / 2
        for i in range(blades * 2):
            a = rng.uniform(0, TAU); d = rng.uniform(0, W * 0.24)
            x, y = cx + math.cos(a) * d, cy + math.sin(a) * d
            v = 0.2 + 0.4 * i / (blades * 2)
            leaf(C, x, y, a + rng.uniform(-0.6, 0.6), W * rng.uniform(0.14, 0.23), 5.5, v, kind="blade", col=ink(P), shadow=0.25,
                 tip=0.3, bend=rng.uniform(-0.2, 0.2), sh=(0.05, 0.1))
        pts = scatter(rng, lambda x, y: math.hypot(x - cx, y - cy) < W * 0.36, n, R * 2.3, (0, 0, W, H))
        for x, y in pts:
            F, E = flowers[int(rng.integers(len(flowers)))]
            blossom(C, x, y, R * rng.uniform(0.8, 1.15), F, E, petals, 0.5, 0.95, rng.uniform(0.62, 0.8))
        return rgba(C)
    heads = []
    for i in range(tall):
        o = (i / max(tall - 1, 1)) * 2 - 1
        x0 = W / 2 + o * W * 0.22
        x1 = W / 2 + o * W * 0.36 + rng.uniform(-8, 8)
        y1 = H * rng.uniform(0.2 if spikes is not None else 0.14, 0.4)
        stroke(C, curve((x0, H + 2), (x0, (H + y1) / 2), (x1, y1)), 2.2, 1.8, 0.35, col=ink(P), val1=0.6)
        heads.append((x1, y1))
    for i in range(blades):
        f = i / (blades - 1)
        o = rng.uniform(-1, 1)
        x = W / 2 + o * W * 0.26
        L = H * (0.68 - 0.35 * abs(o)) * rng.uniform(0.55, 1.05)
        v = 0.2 + 0.32 * f + rng.uniform(-0.05, 0.05)
        blade(C, x, H + 2, L, o * 0.9 + rng.uniform(-0.3, 0.3), rng.uniform(4, 5.5), v, P, v + 0.35, 0.5, 0.25)
    pts = scatter(rng, lambda x, y: ((x - W / 2) / (W * 0.38)) ** 2 + ((y - H * 0.85) / (H * 0.5)) ** 2 < 1 and y < H * 0.85,
                  n, R * 2.4, (0, 0, W, H))
    for k, (x, y) in enumerate(sorted(heads + pts, key=lambda q: q[1])):
        F, E = flowers[int(rng.integers(len(flowers)))]
        if spikes is not None and k < tall:
            for j in range(6):
                r = R * (0.62 - 0.06 * j)
                blob(C, x + (2.5 if j % 2 else -2.5), y + 14 - j * 5.5, r, r * 0.8, 0.5 + 0.06 * j, grad=0.3, col=ink(spikes), soft=1)
            continue
        blossom(C, x, y, R * rng.uniform(0.8, 1.15), F, E, petals, 0.5, 0.8, rng.uniform(0.62, 0.8))
    return rgba(C)


def reed_tile(W=180, H=180, seed=0, P=None, P2=None, n=16):
    """Long arching reed blades."""
    C = Canvas(W, H, 3, seed)
    rng = C.rng
    for i in range(n):
        f = i / (n - 1)
        o = rng.uniform(-1, 1) if i % 2 else ((i * 0.618) % 1) * 2 - 1
        L = H * (0.98 - 0.3 * abs(o)) * rng.uniform(0.72, 1.0) * (1 - 0.25 * f)
        v = 0.1 + 0.3 * f + rng.uniform(-0.05, 0.05)
        Q = P2 if P2 is not None and rng.random() < 0.2 else P
        blade(C, W / 2 + o * W * 0.12, H + 2, L, o * 0.5 + rng.uniform(-0.1, 0.1), rng.uniform(5, 6.5), v, Q, v + 0.55, 0.7, 0.35)
    return rgba(C)


def cattail_tile(W=52, H=116, seed=0, P=None, head=None):
    """Left half: a cattail head wrapped around u. Right half: its stalk."""
    nz = fbm2(H, W, (6, 20), seed, 2, True)
    yy = np.linspace(0, 1, H)[:, None] * np.ones(W)
    xx = np.linspace(0, 1, W)[None] * np.ones((H, 1))
    c = ramp3(head, 0.55 + (nz - 0.5) * 0.8 + 0.25 * (0.5 - yy) - 0.3 * sstep(0.8, 1, yy))
    s = ramp3(P, 0.75 - 0.4 * yy + (nz - 0.5) * 0.3)
    return np.dstack([np.where((xx < 0.5)[..., None], c, s), np.ones((H, W))])


def lily_tile(S=116, seed=0, P=None):
    """One lily pad seen from above."""
    C = Canvas(S, S, 3, seed)
    rng = C.rng
    y, x = (np.mgrid[0:S, 0:S] + 0.5 - S / 2) / (S / 2 - 3)
    r = np.hypot(x, y); th = np.arctan2(y, x)
    ph = rng.uniform(0, TAU)
    edge = 0.95 + 0.025 * np.sin(th * 5 + ph) + 0.015 * np.sin(th * 9)
    notch = np.abs(th) - 0.2
    d = np.minimum((edge - r) * S / 2, notch * r * S / 2 + 0.5)
    m = np.clip(d, 0, 1)
    vein = np.abs(np.cos(th * 6 + ph)) ** 12
    nz = fbm2(S, S, 5, seed, 2) - 0.5
    v = 0.55 + 0.18 * vein * sstep(0.05, 0.3, r) - 0.12 * (1 - sstep(0, 0.4, r)) + nz * 0.35 + 0.1 * r
    v = v - 0.3 * sstep(0.82, 0.95, r) + 0.12 * np.exp(-((r - 0.8) / 0.04) ** 2)
    return np.dstack([ramp3(P, v), m])


def lotus_tile(S=84, seed=0, P=None, eye=None):
    """Left half: one water lily petal, root at the bottom. Right half: the
    golden heart."""
    C = Canvas(S, S, 3, seed)
    h = S // 2
    leaf(C, h / 2, S - 3, -math.pi / 2, S - 6, h * 0.42, 0.6, kind="petal",
         col=lambda t, s, vv: ramp3(P, vv + 0.45 * t - 0.25 - 0.15 * np.abs(s)), shadow=0, fold=0.06, grad=0.05)
    nz = vnoise(S, h, (6, 12), seed)
    C.c[:, h:] = ramp3(eye, 0.3 + nz * 0.7)
    C.a[:, h:] = 1
    return rgba(C)


def fern_tile(W=84, H=180, seed=0, P=None, P2=None):
    """A fern frond, root at the bottom."""
    C = Canvas(W, H, 3, seed)
    rng = C.rng
    n = 11
    for i in range(n):
        f = i / (n - 1)
        y = H - 14 - f * (H - 34)
        L = (W * 0.52) * math.sin(math.pi * (0.22 + 0.75 * f)) ** 0.8 + 4
        for sd in (-1, 1):
            a = -math.pi / 2 + sd * (1.25 - 0.5 * f) + rng.uniform(-0.06, 0.06)
            v = 0.35 + 0.4 * f + rng.uniform(-0.05, 0.05) + 0.05 * sd
            Q = P2 if P2 is not None and rng.random() < 0.3 else P
            leaf(C, W / 2, y + sd * 2, a, L, 8 - 3 * f, v, kind="oak", col=ink(Q), shadow=0.3, tip=0.25, fold=0.08,
                 bend=-sd * 0.15, sh=(0, 0.15), grad=0.05)
    leaf(C, W / 2, 26, -math.pi / 2, 22, 5, 0.8, kind="drop", col=ink(P), shadow=0.2, tip=0.2)
    stroke(C, [(W / 2, H - 1), (W / 2, 20)], 2.4, 1.0, 0.45, col=ink(P), val1=0.8)
    return rgba(C)


def straw_tile(W=244, H=180, seed=0, P=None, rows=3, fringe=False, nb=22):
    """Locks of straw combed downward, wrapping around u. With `fringe` the
    lower edge is ragged and cut out."""
    C = Canvas(W, H, 3, seed, wrap=not fringe)
    rng = C.rng
    C.c[:] = ramp3(P, 0.4 if fringe else 0.2)
    C.a[:] = 1
    if fringe:
        C.a[int(H * 0.3):] = 0
        rows = 1
    rh = H / rows
    for r in reversed(range(rows)):
        off = rng.uniform(0, W)
        for b in rng.permutation(nb):
            bx = off + W * (b + rng.uniform(-0.25, 0.25)) / nb
            bv = rng.uniform(-0.1, 0.1)
            y0 = r * rh + rng.uniform(-0.4, 0.4) * rh
            L0 = rh * rng.uniform(1.3, 2.0)
            if fringe:
                y0 = -H * rng.uniform(0.2, 0.6); L0 = H * rng.uniform(0.6, 0.95) - y0
            lean = rng.uniform(-0.08, 0.08)
            for k in rng.permutation(9):
                q = (k - 4) / 4
                x = bx + q * W / nb * 0.55 + rng.uniform(-1, 1)
                L = L0 * rng.uniform(0.8, 1.05) * (1 - 0.25 * abs(q))
                v = 0.5 + bv + rng.uniform(-0.1, 0.1) - 0.18 * abs(q)
                Q = [(x, y0), (x + lean * L * 0.5 + q, y0 + L * 0.5), (x + lean * L + q * 2.5, y0 + L)]
                for o in ((-W, 0, W) if fringe else (0,)):
                    if -20 < x + o < W + 20 or not fringe:
                        stroke(C, [(a + o, c) for a, c in Q], 2.0, 0.9, v - 0.22, col=ink(P), val1=v + 0.25, shadow=0.35,
                               sh=(2.5, 3), grad=0.15, light=(-1, 0))
    return rgba(C)


def wheat_tile(W=148, H=148, seed=0, P=None, n=40, view="side"):
    """Stalks of ripe wheat with slender ears."""
    C = Canvas(W, H, 3, seed)
    rng = C.rng

    def ear(x, y, a, L, v):
        ca, sa = math.cos(a), math.sin(a)
        leaf(C, x, y, a, L * 1.05, L * 0.13, v - 0.1, kind="oval", col=ink(P), shadow=0.35, sh=(0.15, 0.2), grad=0.1, tip=0.2)
        for k in range(5):
            f = 0.08 + k / 6
            sd = 1 if k % 2 else -1
            leaf(C, x + ca * L * f, y + sa * L * f, a + sd * 0.4, L * 0.34, L * 0.1, v + 0.15 * f, kind="oval", col=ink(P),
                 shadow=0.25, sh=(0.1, 0.3), grad=0.1, tip=0.15)
        stroke(C, [(x + ca * L * 0.9, y + sa * L * 0.9), (x + ca * L * 1.4, y + sa * L * 1.4)], 1.1, 0.6, v + 0.2, col=ink(P))

    if view == "top":
        cx, cy = W / 2, H / 2
        pts = scatter(rng, lambda x, y: math.hypot(x - cx, y - cy) < W * 0.34, 120, 8, (0, 0, W, H))
        for x, y in pts:
            blob(C, x, y, 6, 6, 0.15, col=ink(P), soft=1)
        for i, (x, y) in enumerate(pts):
            ear(x, y, math.atan2(y - cy, x - cx) + rng.uniform(-1, 1), 15, 0.35 + 0.45 * i / len(pts))
        return rgba(C)
    for i in range(20):
        o = rng.uniform(-1, 1)
        blade(C, W / 2 + o * W * 0.28, H + 2, H * rng.uniform(0.35, 0.65), o * 0.45 + rng.uniform(-0.3, 0.3), 3.5, 0.1, P, 0.45, 0.5, 0.25)
    for i in range(n):
        f = i / (n - 1)
        o = rng.uniform(-1, 1)
        x0 = W / 2 + o * W * 0.26
        lean = o * 0.28 + rng.uniform(-0.12, 0.12)
        L = H * rng.uniform(0.52, 0.72) * (1 - 0.2 * f) * (1 - 0.2 * abs(o))
        x1, y1 = x0 + math.sin(lean) * L, H - 2 - math.cos(lean) * L
        v = 0.2 + 0.35 * f
        stroke(C, [(x0, H + 2), ((x0 + x1) / 2, (H + y1) / 2), (x1, y1)], 2.0, 1.7, v - 0.12, col=ink(P), val1=v + 0.2, shadow=0.3, sh=(2, 1))
        ear(x1, y1 + 2, -math.pi / 2 + lean * 1.6, H * 0.16, v + 0.25)
    return rgba(C)


# ---------------------------------------------------------------- building
_TILES = {}


def tile(key, fn):
    if key not in _TILES:
        _TILES[key] = Tile(np.clip(fn(), 0, 1))
    return _TILES[key]


_BOUNDS = {}


def bounds(t):
    """The part (u0, v0, u1, v1) of a tile that holds paint."""
    if id(t) not in _BOUNDS:
        a = t.img[..., 3] > 0.3
        h, w = a.shape
        ys, xs = np.where(a.any(1))[0], np.where(a.any(0))[0]
        _BOUNDS[id(t)] = (max(xs[0] - 1, 0) / w, 1 - min(ys[-1] + 2, h) / h, min(xs[-1] + 2, w) / w, 1 - max(ys[0] - 1, 0) / h)
    return _BOUNDS[id(t)]


def trim(t, v, uv):
    """Pull the corners of a flat or folded quad in to the painted part."""
    u0, v0, u1, v1 = bounds(t)
    q = np.stack([u0 + (u1 - u0) * QUV[:, 0], v0 + (v1 - v0) * QUV[:, 1]], 1)
    # bilinear position of each trimmed corner in the original quad
    o = (q - uv[0]) / (uv[2] - uv[0])
    a, b = o[:, :1], o[:, 1:]
    p = (v[0] * (1 - a) + v[1] * a) * (1 - b) + (v[3] * (1 - a) + v[2] * a) * b
    return p, q


class Build:
    """Collects the pieces of one prop, grouped by tile."""

    def __init__(self, name, seed=0, unit=2.0, **meta):
        self.P = Prop(name, unit=unit, tex=128, **meta)
        self.rng = np.random.default_rng(seed)
        self.groups = {}
        self.tris = 0

    def add(self, t, v, f, uv, n=None, col=1.0, sway=0.0, leaf=1.0, snow=0.0, glow=0.0):
        v = np.asarray(v, float).reshape(-1, 3); f = np.asarray(f, int).reshape(-1, 3)
        k = len(v)
        n = vnormals(v, f) if n is None else np.broadcast_to(np.asarray(n, float), (k, 3))
        col = np.broadcast_to(rgb(col) if isinstance(col, str) else np.asarray(col, float), (k, 3))
        fx = np.stack([np.broadcast_to(np.asarray(q, float), (k,)) for q in (sway, glow, leaf, snow)], 1)
        g = self.groups.setdefault(id(t), dict(t=t, v=[], f=[], uv=[], n=[], c=[], fx=[], o=0))
        g["v"].append(v); g["f"].append(f + g["o"]); g["uv"].append(np.asarray(uv, float).reshape(-1, 2))
        g["n"].append(n); g["c"].append(col); g["fx"].append(fx); g["o"] += k
        self.tris += len(f)

    def extent(self):
        """Bounds of what is actually drawn, ignoring clear card corners."""
        pts = []
        m = 24 if self.tris < 150 else 10
        bc = np.array([[a, b, m - a - b] for a in range(m + 1) for b in range(m + 1 - a)]) / m
        for g in self.groups.values():
            v, f, uv = np.vstack(g["v"]), np.vstack(g["f"]), np.clip(np.vstack(g["uv"]), 0, 1)
            img = g["t"].img; h, w = img.shape[:2]
            P = np.einsum("kc,fcd->fkd", bc, v[f]).reshape(-1, 3)
            U = np.einsum("kc,fcd->fkd", bc, uv[f]).reshape(-1, 2)
            a = img[np.minimum(((1 - U[:, 1]) * h).astype(int), h - 1), np.minimum((U[:, 0] * w).astype(int), w - 1), 3]
            pts.append(P[a > 0.5])
        A = np.vstack(pts)
        return A.min(0), A.max(0)

    def done(self, size=None, limit=None):
        """size=(width, height) rescales the prop about the origin so that
        what shows has that size. Either may be None."""
        if limit is not None and self.tris > limit:
            raise ValueError(f"{self.P.name}: {self.tris} triangles, over {limit}")
        sc = np.ones(3)
        if size is not None:
            lo, hi = self.extent()
            w = (hi[0] - lo[0] + hi[1] - lo[1]) / 2
            if size[0]:
                sc[:2] = size[0] / w
            if len(size) > 1 and size[1]:
                sc[2] = size[1] / hi[2]
            elif len(size) == 1:
                sc[2] = sc[0]
        for g in self.groups.values():
            v, f, uv, n, c, fx = (np.vstack(g[k]) for k in ("v", "f", "uv", "n", "c", "fx"))
            self.P.card(Mesh(v * sc, f, norm(n / sc), np.clip(uv, 0, 1)), g["t"], sway=fx[:, 0], glow=fx[:, 1],
                        leaf=fx[:, 2], snow=fx[:, 3], col=np.clip(c, 0, 1))
        return self.P


QUAD = np.array([[0, 1, 2], [0, 2, 3]])
QUV = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float)


def sub(uv, rect):
    """Map 0..1 uv into rect (u0, v0, u1, v1)."""
    u0, v0, u1, v1 = rect
    uv = np.asarray(uv, float)
    return np.stack([u0 + (u1 - u0) * uv[..., 0], v0 + (v1 - v0) * uv[..., 1]], -1)


def axes(n, up=UP, roll=0.0):
    """Right and up vectors of a card facing n, its up leaning toward `up`."""
    n = norm(n)
    x = np.cross(up, n)
    if np.linalg.norm(x) < 1e-4:
        x = np.cross((0, 1, 0), n)
    x = norm(x); y = np.cross(n, x)
    if roll:
        c, s = math.cos(roll), math.sin(roll)
        x, y = x * c + y * s, y * c - x * s
    return x, y


def quad(c, x, y, w, h=None):
    h = w if h is None else h
    x, y = x * w / 2, y * h / 2
    return np.array([c - x - y, c + x - y, c + x + y, c - x + y])


def gridf(R, C):
    """Triangles of an R x C vertex grid; faces point along cross(col, row)."""
    i, j = np.meshgrid(np.arange(R - 1), np.arange(C - 1), indexing="ij")
    a = (i * C + j).ravel()
    return np.concatenate([np.stack([a, a + 1, a + C + 1], 1), np.stack([a, a + C + 1, a + C], 1)])


def sheet(P, uv=None):
    """(v, f, uv) of a grid of points P[rows, cols]."""
    P = np.asarray(P, float); R, C, _ = P.shape
    if uv is None:
        u, w = np.meshgrid(np.linspace(0, 1, C), np.linspace(0, 1, R))
        uv = np.dstack([u, w])
    return P.reshape(-1, 3), gridf(R, C), np.asarray(uv).reshape(-1, 2)


def limb(pts, radii, seg=5, tip=False, rect=(0, 0, 1, 1), phase=0.0, mod=None):
    """A tube through points with a uv seam. With `tip` the last point is a
    single apex. mod(i, angles) scales radii around ring i."""
    C = np.asarray(pts, float); n = len(C)
    T = norm(np.gradient(C, axis=0))
    X = frame(T[0])[:, 0]
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    along /= max(along[-1], 1e-9)
    a = phase + np.arange(seg + 1) * TAU / seg
    vs, ns, uvs = [], [], []
    m = n - 1 if tip else n
    for i in range(m):
        X = norm(X - T[i] * (X @ T[i])); Y = np.cross(T[i], X)
        D = np.outer(np.cos(a), X) + np.outer(np.sin(a), Y)
        r = radii[i] * (np.ones(seg + 1) if mod is None else mod(i, a))
        vs.append(C[i] + D * np.asarray(r)[..., None]); ns.append(D)
        uvs.append(np.stack([np.arange(seg + 1) / seg, np.full(seg + 1, along[i])], 1))
    v = np.vstack(vs); nn = np.vstack(ns); uv = np.vstack(uvs); f = gridf(m, seg + 1)
    if tip:
        k = len(v)
        v = np.vstack([v, C[-1]]); nn = np.vstack([nn, T[-1]]); uv = np.vstack([uv, [0.5, 1.0]])
        b = (m - 1) * (seg + 1)
        f = np.vstack([f, [[b + j, b + j + 1, k] for j in range(seg)]])
    return v, f, sub(uv, rect), nn


def trunk(B, t, pts, radii, roots=5, reach=0.9, flare=0.25, zs=(0.0, 0.08, 0.25, 0.6), sink=0.14, rect=(0, 0, 1, 1),
          shade=None, twist=0.5, snow=0.0, sway=None, per=2, tip=True, vrep=1.0):
    """A trunk flaring into buttress roots. zs are ring heights as shares of
    its height; the foot reaches `sink` below ground."""
    rng = B.rng
    D = spline(pts, 30); DR = ramp(radii, 30)
    H = D[-1, 2]
    seg = roots * per
    amp = rng.uniform(0.7, 1.25, roots)
    ph = rng.uniform(0, TAU)
    prof = {1: [0.5], 2: [1.0, 0.35], 3: [1.0, 0.3, 0.3]}[per]
    rows, uvs = [], []
    levels = ([-sink] if sink else []) + [z * H for z in zs] + ([] if tip else [H])
    for z in levels:
        zz = max(z, 0)
        c = np.array([np.interp(zz, D[:, 2], D[:, k]) for k in range(2)])
        r = np.interp(zz, D[:, 2], DR)
        f = max(0.0, 1 - zz / flare) ** 2.0
        row = []
        for j in range(seg + 1):
            jj = j % seg
            a = ph + TAU * j / seg + twist * zz / H
            k = 1 + reach * f * prof[jj % per] * amp[jj // per] + 0.2 * f
            k *= 1.1 if z < 0 else 1
            row.append([c[0] + math.cos(a) * r * k, c[1] + math.sin(a) * r * k, z])
        rows.append(row)
        uvs.append([[j / seg, (z - levels[0]) / (H - levels[0]) * vrep] for j in range(seg + 1)])
    v, f, uv = sheet(rows, uvs)
    if tip:
        k = len(v); b = k - seg - 1
        v = np.vstack([v, D[-1]]); uv = np.vstack([uv, [0.5, vrep]])
        f = np.vstack([f, [[b + j, b + j + 1, k] for j in range(seg)]])
    n = vnormals(v, f)
    B.add(t, v, f, sub(uv, rect), n, shade(v) if shade else 1.0, sway=sway(v) if sway else 0.0, leaf=0.0, snow=snow)
    return lambda z: V(np.interp(z, D[:, 2], D[:, 0]), np.interp(z, D[:, 2], D[:, 1]), z)


def bough(B, t, pts, r0, r1=0.02, seg=4, shade=None, rect=(0, 0, 0.5, 1), snow=0.0, sway=None, n=3, col=1.0):
    """A tapering branch through pts, ending in a point."""
    C = spline(pts, n) if len(pts) != n else np.asarray(pts, float)
    R = np.linspace(r0, r1, n)
    v, f, uv, nn = limb(C, R, seg, tip=True, rect=rect, phase=B.rng.uniform(0, TAU))
    B.add(t, v, f, uv, nn, shade(v) if shade else col, sway=sway(v) if sway else 0.0, leaf=0.0, snow=snow)


def sphere_dirs(n, z0=-1.0, z1=1.0, phase=0.0):
    """n directions spread evenly over the band z0..z1 of a sphere."""
    i = np.arange(n) + 0.5
    z = z1 + (z0 - z1) * i / n
    a = phase + i * 2.39996
    r = np.sqrt(np.maximum(1 - z * z, 0))
    return np.stack([r * np.cos(a), r * np.sin(a), z], 1)


def rand_dir(rng):
    return norm(rng.normal(size=3))


# ---------------------------------------------------------------- broadleaf crowns
def _sky(n=14):
    return sphere_dirs(n, -0.1, 1.0, 0.7)


SKY = _sky()


class Crown:
    """Leaf masses [(centre, radii)] that carry cards and shade each other."""

    def __init__(self, clumps, flat=0.75):
        self.c = np.array([V(k[0]) for k in clumps])
        self.r = np.array([np.broadcast_to(np.asarray(k[1], float), (3,)).copy() for k in clumps])
        lo = (self.c - self.r).min(0); hi = (self.c + self.r).max(0)
        self.centre = (lo + hi) / 2; self.radius = (hi - lo) / 2
        self.flat = flat

    def dist(self, P, skip=-1):
        """Smallest normalized distance from points to the clumps."""
        q = (np.atleast_2d(P)[:, None] - self.c[None]) / self.r[None]
        d = np.sqrt((q * q).sum(2))
        if skip >= 0:
            d[:, skip] = 9
        return d.min(1)

    def exposure(self, P, soft=0.8):
        """Share of the sky each point sees past the clumps, 0..1."""
        P = np.atleast_2d(P)
        acc = np.zeros(len(P)); tot = 0
        r = self.r * soft
        for d in SKY:
            w = 0.4 + max(d[2], 0)
            o = (P[:, None] - self.c[None]) / r[None]
            e = d[None, None] / r[None]
            a = (e * e).sum(2); b = (o * e).sum(2); c = (o * o).sum(2) - 1
            disc = b * b - a * c
            t = (-b + np.sqrt(np.maximum(disc, 0))) / a
            hit = (disc > 0) & (t > 0.05)
            # grazing hits occlude less
            occ = np.where(hit, np.clip(disc / a * 3, 0, 1), 0).max(1)
            acc += w * (1 - occ); tot += w
        return acc / tot


def dirn(az, e):
    return V(math.cos(e) * math.cos(az), math.cos(e) * math.sin(az), math.sin(e))


def pick(rng, pool):
    return pool[int(rng.integers(len(pool)))]


def shares(w, count):
    w = np.asarray(w, float); w = w / w.sum() * count
    a = np.floor(w).astype(int)
    for i in np.argsort(-(w - a))[:count - a.sum()]:
        a[i] += 1
    return a


def card_shape(kind, p, x, y, n, w, h, bend=0.2):
    """Vertices, faces and uv of one card centred at p."""
    if kind == "quad":
        return quad(p, x, y, w, h), QUAD, QUV.copy()
    if kind == "kink":
        q = quad(p, x, y, w, h)
        q[[0, 2]] -= n * w * bend * 0.5; q[[1, 3]] += n * w * bend * 0.5
        return q, QUAD, QUV.copy()
    if kind == "vee":
        P = [[p + x * (i - 1) * w / 2 + y * (j - 0.5) * h - n * (abs(i - 1) - 0.4) * w * bend for i in range(3)] for j in range(2)]
        return sheet(P)
    if kind == "arch":
        P = [[p + x * (i - 0.5) * w + y * (j - 1) * h / 2 - n * (abs(j - 1) - 0.4) * h * bend for i in range(2)] for j in range(3)]
        return sheet(P)
    if kind == "tent":
        q = quad(p - n * w * bend * 0.4, x, y, w, h)
        return (np.vstack([q, p + n * w * bend * 0.6]), np.array([[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]]),
                np.vstack([QUV, [0.5, 0.5]]))
    if kind in ("hex", "pent"):
        # a shallow dome over a polygon inscribed in the tile
        m = 6 if kind == "hex" else 5
        a = np.arange(m) * TAU / m
        cu, cv = np.cos(a), np.sin(a)
        v = p + np.outer(cu * w / 2, x) + np.outer(cv * h / 2, y) - n * w * bend * 0.4
        v = np.vstack([v, p + n * w * bend * 0.6])
        f = np.array([[i, (i + 1) % m, m] for i in range(m)])
        uv = np.vstack([np.stack([0.5 + 0.5 * cu, 0.5 + 0.5 * cv], 1), [0.5, 0.5]])
        return v, f, uv
    raise ValueError(kind)


COST = {"quad": 2, "kink": 2, "vee": 4, "arch": 4, "tent": 4, "hex": 6, "pent": 5}


class Cards:
    """Leaf cards gathered over a Crown, shaded together."""

    def __init__(self, B, K):
        self.B, self.K, self.items = B, K, []

    def add(self, t, p, n, w, i, h=None, kind="quad", bend=0.2, roll=0.0, up=None, tone=0.0):
        rng = self.B.rng
        n = norm(n)
        if up is None:
            if abs(n[2]) > 0.9:
                up = -norm((p - self.K.centre) * [1, 1, 0] + [1e-3, 2e-3, 0])
            else:
                up = UP
        x, y = axes(n, up, roll)
        v, f, uv = card_shape(kind, V(p), x, y, n, w, h or w, bend)
        if rng.random() < 0.5:
            uv = uv * [-1, 1] + [1, 0]
        if kind in ("quad", "kink", "tent") and not isinstance(t, tuple):
            q, quv = trim(t, v[:4], uv[:4])
            v = np.vstack([q, v[4:]]); uv = np.vstack([quv, uv[4:]])
        self.items.append((t, v, f, uv, i, tone, rng.random()))

    @property
    def tris(self):
        return sum(len(it[2]) for it in self.items)

    def emit(self, tone, blend=0.5, lift=0.15, sway=None, snow=0.0, leafv=1.0, ao=0.85, centre=None):
        if not self.items:
            return
        K = self.K
        A = np.vstack([it[1] for it in self.items])
        rep = lambda k: np.concatenate([np.full(len(it[1]), it[k]) for it in self.items])
        I, T, Q = rep(4), rep(5), rep(6)
        ln = norm((A - K.c[I]) / K.r[I])
        g = (A - (K.centre if centre is None else V(centre))) / K.radius
        gn = norm(g)
        N = norm(ln * (1 - blend) + gn * blend + UP * lift)
        ex = K.exposure(A, ao)
        col = tone(A, dict(ex=ex, ln=ln, gn=gn, g=g, i=I, q=Q, n=N, t=T))
        sw = sway(A) if sway else np.zeros(len(A))
        o = 0
        for t, v, f, uv, *_ in self.items:
            sl = slice(o, o + len(v)); o += len(v)
            tt, rect = t if isinstance(t, tuple) else (t, (0, 0, 1, 1))
            self.B.add(tt, v, f, sub(uv, rect), N[sl], col[sl], sw[sl], leafv, snow)
        self.items = []


def exposed_dirs(K, i, n, rng, z0=-0.4, z1=1.0, bury=0.7, at=0.9):
    """n directions on clump i that no other clump covers."""
    if n <= 0:
        return np.zeros((0, 3))
    c, r = K.c[i], K.r[i]
    D = sphere_dirs(max(n * 3, 12), z0, z1, rng.uniform(0, TAU))
    D = norm(D + rng.normal(size=D.shape) * 0.08)
    sc = K.dist(c + D * r * at, i)
    good = np.where(sc > bury)[0]
    if len(good) >= n:
        return D[good[((np.arange(n) + rng.random()) * len(good) / n).astype(int)]]
    return D[np.argsort(-sc)[:n]]


def allot(K, count, z0=-0.4, bury=0.7, weights=None):
    w = []
    for i, (c, r) in enumerate(zip(K.c, K.r)):
        D = sphere_dirs(60, z0, 1.0)
        keep = (K.dist(c + D * r * 0.9, i) > bury).mean()
        w.append((r[0] * r[1] + r[1] * r[2] + r[0] * r[2]) * (0.1 + keep) * (1 if weights is None else weights[i]))
    return shares(w, count)


def toner(dark="#7c94b4", light="#ffffff", var=0.06, hues=None, lw=0.35, lo=0.1, hi=0.85, hw=0.0):
    """Vertex tint from sky exposure and height within each clump."""
    dark, light = rgb(dark), rgb(light)

    def tone(P, I):
        x = I["ex"] * (1 - lw - hw) + lw * (I["ln"][:, 2] * 0.5 + 0.5) + hw * (I["g"][:, 2] * 0.5 + 0.5)
        x = np.clip((x + (I["q"] - 0.5) * var * 2 + I["t"] - lo) / (hi - lo), 0, 1)
        c = dark + (light - dark) * x[:, None]
        return c if hues is None else c * hues[I["i"]]
    return tone


def hues(rng, n, amt=0.07, axis=(1, 0.4, 1)):
    """Per clump tints, wandering along one warm-cool axis."""
    k = rng.uniform(-1, 1, (n, 1)) * amt
    return np.clip(1 - amt * 0.6 + k * np.array([axis[0], axis[1], -axis[2]]) + rng.uniform(-0.04, 0.04, (n, 1)), 0, 1)


def swayf(z0, z1, amt=0.6):
    return lambda P: np.clip((np.asarray(P)[:, 2] - z0) / (z1 - z0), 0, 1) ** 1.2 * amt


def ring_layout(rng, rings, top=(), flat=0.8, jit=0.25, zj=0.08, off=(0, 0)):
    """Clumps in rings [(count, radius, z, size)] under the `top` ones."""
    cl = [(V(c), V(r)) for c, r in top]
    ph = rng.uniform(0, TAU)
    for cnt, rad, z, s in rings:
        ph += math.pi / cnt + rng.uniform(-0.3, 0.3)
        for j in range(cnt):
            a = ph + TAU * j / cnt + rng.uniform(-jit, jit)
            rr = rad * rng.uniform(0.9, 1.1); ss = s * rng.uniform(0.88, 1.12)
            cl.append((V(off[0] + math.cos(a) * rr, off[1] + math.sin(a) * rr, z + rng.uniform(-zj, zj)), V(ss, ss, ss * flat)))
    return cl


class Leaves:
    """The tiles of one kind of foliage."""

    def __init__(self, name, shape, style, P, P2=None, body=None, tuft=None, nb=3, nt=2, ns=2, nm=1, S=244, S2=148,
                 gain=1.0, bias=0.0, post=None, topkw=None):
        body = dict(dict(scale=1.7, k=4, heart=0.6, spread=0.5, cover=0.72, lit=0.78, hot=0.95, mid=0.54, dark=0.32, hotn=0.3,
                         gap=1.4, halo=0.15, group=0.8, contrast=0.19, local=0.19), **(body or {}))
        tuft = dict(dict(body, k=3, scale=body["scale"] * 1.35, heart=0.5, spread=0.5, fill=0.3, body=0.75,
                         cover=body["cover"] + 0.05, mid=body["mid"] + 0.03, lit=body["lit"] + 0.02),
                    **(tuft or {}))
        topkw = dict(dict(cover=body["cover"] + 0.15, mid=body["mid"] + 0.05, lit=body["lit"] + 0.03), **(topkw or {}))

        def mk(tag, size, kw):
            def fn():
                C = canvas((shape, tag), lambda: foliage(style, size, **kw))
                img = colour(C, P, P2, gain, bias)
                return post(img, C, tag) if post else img
            return tile((name, tag), fn)
        self.side = [mk(("s", i), S, dict(body, seed=11 + i)) for i in range(nb)]
        self.top = [mk(("t", i), S, dict(dict(body, **topkw), seed=31 + i, view="top")) for i in range(nt)]
        self.small = [mk(("m", i), S2, dict(tuft, seed=51 + i)) for i in range(ns)]
        self.small = self.small or self.side
        self.smalltop = [mk(("n", i), S2, dict(tuft, seed=71 + i, view="top")) for i in range(nm)] or (self.top if not ns else self.small)


def heart(Cs, L, n=5, size=1.0, tone=-0.45, at=None, spread=0.3):
    """Dark cards filling the middle of a crown so that no sky shows through."""
    K, rng = Cs.K, Cs.B.rng
    c = K.centre if at is None else V(at)
    i = int(np.argmin(np.linalg.norm(K.c - c, axis=1)))
    ph = rng.uniform(0, TAU)
    for j in range(n):
        a = ph + TAU * j / n
        Cs.add(pick(rng, L.side), c + dirn(a, 0.2) * K.radius * spread, dirn(a, 0.8), size, i, kind="quad", tone=tone)
    Cs.add(pick(rng, L.top), c + UP * K.radius[2] * 0.1, UP, size * 1.1, i, tone=tone)


def tuft3(Cs, i, side, top, n=4, size=1.9, e=0.7, off=0.35, kind="kink", bend=0.25, cap=1.7, capkind="tent", capbend=0.25,
          bury=0.5, aspect=0.85, tone=0.0, capz=0.35, drop=0.0, jit=0.15):
    """A compact tuft: cards leaning out all around a point under a cap."""
    K, rng = Cs.K, Cs.B.rng
    c, r = K.c[i], K.r[i]
    R = (r[0] + r[1]) / 2
    ph = rng.uniform(0, TAU)
    for j in range(n):
        a = ph + TAU * (j + rng.uniform(-0.15, 0.15)) / n
        d = dirn(a, 0.15 - drop)
        if K.dist(c + d * r * 0.8, i)[0] < bury:
            continue
        s = R * size * rng.uniform(0.9, 1.1)
        Cs.add(pick(rng, side), c + d * r * off, dirn(a, e + rng.uniform(-jit, jit)), s, i, s * aspect, kind, bend,
               rng.uniform(-0.2, 0.2), tone=tone)
    if cap and K.dist(c + UP * r * 0.8, i)[0] > bury:
        g = (c - K.centre) / K.radius
        Cs.add(pick(rng, top), c + UP * r[2] * capz, norm(UP + g * [0.5, 0.5, 0] + rand_dir(rng) * 0.15), R * cap, i,
               kind=capkind, bend=capbend, roll=rng.uniform(0, TAU), tone=tone)


def shingle(Cs, side, top, budget, size=0.55, kind="kink", bend=0.25, shell=(0.6, 0.85), mix=0.5, e=(0.25, 1.25),
            tilt=0.25, jit=0.15, z0=-0.35, bury=0.75, tone=0.0, aspect=0.85, twist=0.25, roll=0.25, var=0.15,
            topcut=0.8, weights=None, z1=1.0):
    """Cards laid over the crown like shingles: each leans `tilt` flatter
    than the surface under it, so its lower edge stands proud."""
    K, rng = Cs.K, Cs.B.rng
    count = int(budget // COST[kind])
    if count <= 0:
        return
    for i, k in enumerate(allot(K, count, z0, bury, weights)):
        c, r = K.c[i], K.r[i]
        for d in exposed_dirs(K, i, k, rng, z0, z1, bury):
            p = c + d * r * rng.uniform(*shell)
            g = norm((p - K.centre) / K.radius)
            n = norm(d * (1 - mix) + g * mix)
            az = math.atan2(n[1], n[0]) + rng.uniform(-twist, twist)
            el = math.asin(np.clip(n[2], -1, 1)) + tilt + rng.uniform(-jit, jit)
            n = dirn(az, min(max(el, e[0]), e[1]))
            istop = n[2] > topcut
            s = size * rng.uniform(1 - var, 1 + var)
            Cs.add(pick(rng, top if istop else side), p, n, s, i, s * (1 if istop else aspect), kind, bend,
                   rng.uniform(0, TAU) if istop else rng.uniform(-roll, roll), tone=tone)


def stem(B, t, pts, radii, roots=4, reach=0.45, flare=0.24, sink=0.15, shade=None, sway=None, snow=0.0,
         rect=(0, 0, 1, 1), zs=(0.0, 0.07, 0.3, 0.5)):
    """A trunk flaring into soft buttress roots."""
    return trunk(B, t, pts, radii, roots, reach, flare, zs, sink, rect, shade, 0.3, snow, sway)


def crownfill(Cs, L, budget, n=5, cs=1.9, e=0.58, off=0.45, kind="kink", bend=0.25, cap=1.95, capkind="tent",
              capbend=0.28, aspect=0.85, bury=0.5, ssize=0.5, stone=0.08, shell=(0.5, 0.72), se=(0.5, 1.4), twist=0.25,
              low=0, drop=0.25, capz=0.35, skind="kink", smix=0.4, unit=None, sbend=0.25, stilt=0.3):
    """Every clump built as a tuft of leaning cards under a cap, then loose
    sprays over the skin with whatever triangles remain."""
    K = Cs.K
    t0 = Cs.tris
    for i in range(len(K.c)):
        (unit or tuft3)(Cs, i, L.side, L.top, n, cs, e, off, kind, bend, cap, capkind, capbend, bury, aspect, 0.0, capz, drop)
        if low:
            c, r = K.c[i], K.r[i]
            g = (c - K.centre) * [1, 1, 0]
            if np.linalg.norm(g) < 0.2:
                continue
            az = math.atan2(g[1], g[0])
            for j in range(low):
                a = az + (j - (low - 1) / 2) * 1.3
                d = dirn(a, -0.35)
                if K.dist(c + d * r * 0.8, i)[0] < bury:
                    continue
                s = (r[0] + r[1]) / 2 * cs * 0.75
                Cs.add(pick(Cs.B.rng, L.side), c + d * r * 0.55, dirn(a, 0.3), s, i, s * 0.8, "kink", 0.25, tone=-0.08)
    left = budget - (Cs.tris - t0)
    if left < 0:
        raise ValueError(f"{Cs.B.P.name}: crown body over budget by {-left}")
    shingle(Cs, L.small, L.smalltop, left, ssize, skind, sbend, shell, smix, se, stilt, 0.2, -0.3, 0.7, stone, 0.9, twist)


# ---------------------------------------------------------------- conifers
def whorl(c, r0, r1, h, seg=8, n=4, phase=0.0, rng=None, zig=0.12, sag=None, jit=0.06, reps=1, flip=False):
    """A conical skirt from radius r0 at the top down to r1, `h` lower, at
    c (the centre of its rim). The band tile holds n boughs and repeats
    `reps` times around. Returns v, f, uv, t (0 top .. 1 rim)."""
    rng = rng or np.random.default_rng(0)
    per = seg // reps
    rows = [0.0, 0.55, 1.0] if sag is not None else [0.0, 1.0]
    K = rng.uniform(1 - jit, 1 + jit, seg); Z = rng.uniform(-jit, jit, seg)
    vs, fs, uvs, ts = [], [], [], []
    o = 0
    for q in range(reps):
        P, U, T = [], [], []
        for t in rows:
            row, urow = [], []
            for j in range(per + 1):
                i = (q * per + j) % seg
                a = phase + TAU * (q * per + j) / seg
                uu = j / per
                # the rim reaches furthest at the middle of each bough
                zz = math.cos(TAU * (uu * n - 0.5))
                k = (K[i] + zig * zz)
                r = r0 + (r1 * k - r0) * t
                z = h * (1 - t) + Z[i] * h * t * 2
                if sag is not None and 0 < t < 1:
                    z -= sag * h
                row.append(c + V(math.cos(a) * r, math.sin(a) * r, z))
                urow.append([1 - uu if flip else uu, 1 - t])
                T.append(t)
            P.append(row); U.append(urow)
        v, f, uv = sheet(P, U)
        vs.append(v); fs.append(f[:, ::-1] + o); uvs.append(uv); ts += T; o += len(v)
    return np.vstack(vs), np.vstack(fs), np.vstack(uvs), np.array(ts)


def bough_mesh(root, az, L, W, droop, arch=0.1, fold=0.3, kind=7, roll=0.0, rootw=0.6, tipw=0.7, rect=(0, 0, 1, 1)):
    """A bough card from `root` outward along az, falling by `droop` radians
    and folded down either side of its ridge. arch > 0 bows it upward so the
    tip hangs. kind is the triangle count. Returns v, f, uv and (along,
    across) per vertex."""
    d = V(math.cos(az), math.sin(az), 0); x = V(-d[1], d[0], 0)
    x = norm(x * math.cos(roll) + UP * math.sin(roll))
    up = norm(np.cross(d, x))
    cd, sd = math.cos(droop), math.sin(droop)

    def at(t, s):
        c = root + d * (L * t * cd) - UP * (L * t * sd - arch * L * 4 * t * (1 - t))
        return c + x * s * W / 2 - up * abs(s) * W * fold * (0.6 + 0.4 * min(1, t * 2))

    r, e, m = rootw, tipw, 0.45
    if kind == 2:
        T = [(0, -r), (0, r), (1, e), (1, -e)]; f = [[0, 2, 1], [0, 3, 2]]
    elif kind == 4:
        T = [(0, -r), (0, 0), (0, r), (1, -e), (1, 0), (1, e)]; f = [[0, 3, 4], [0, 4, 1], [1, 4, 5], [1, 5, 2]]
    else:
        T = [(0, -r), (0, r), (m, -1), (m, 0), (m, 1), (1, -e), (1, 0), (1, e)]
        f = [[0, 2, 3], [0, 3, 1], [1, 3, 4], [2, 5, 6], [2, 6, 3], [3, 6, 7], [3, 7, 4]]
    T = np.array(T, float)
    v = np.array([at(t, s) for t, s in T])
    uv = sub(np.stack([0.5 + 0.5 * T[:, 1], 1 - T[:, 0]], 1), rect)
    return v, np.array(f), uv, T


def spruce(B, fronds, band, tiers, H, R, z0, kinds=None, dark="#4c6488", sway=0.4, droop=(0.45, 0.8), arch=0.08,
           fold=0.3, wide=1.0, bandr=0.7, bandh=1.5, bandtone=(-0.2, 0.4), lift=0.8, prof=1.0, jit=0.1, tint=(1, 1, 1),
           inset=0.15, var=0.1, top=0.34, hw=0.2, tone0=0.0, bulge=0.0, edge=0.2, zj=0.07, zig=0.12, spire=(0.6, 0.2),
           minl=0.34, tipw=0.7, rootw=0.6, crown=(), spireseg=5, spirek=4, spirew=1.0, spiretone=0.8, bandz=0.2,
           leader=None, apexk=4, apexw=1.0):
    """A conifer of distinct whorls. tiers: [(boughs, skirt segments)] from
    the lowest tips at z0 up to the spire (height, radius). Each whorl is a
    ring of folded boughs over a shaded conical skirt. crown: [(count, share
    of the spire's height, share of its radius, droop)] for the tip."""
    rng = B.rng
    n_t = len(tiers)
    dark = rgb(dark); tint = np.asarray(tint, float)
    sw = swayf(z0, H, sway)
    sh, sr = spire
    span = H - sh - z0
    gap = span / max(n_t - 1, 1)
    shade = lambda x: (dark + (1 - dark) * np.clip(x, 0, 1)[:, None]) * tint

    def rad(f):
        return R * (top + (1 - top) * (1 - f) ** prof) * (1 + bulge * (math.sin(math.pi * min(1, f * 1.4 + 0.2)) - 0.75))

    def ring(c, r0, r1, h, seg, ph, t0, t1):
        v, fc, uv, t = whorl(c, r0, r1, h, seg, 4, ph, rng, zig, None, 0.06, 1, rng.random() < 0.5)
        N = norm(norm((v - c) * [1, 1, 0] + 1e-4) + UP * lift)
        B.add(band, v, fc, uv, N, shade(t0 + (t1 - t0) * t), sw(v), 1.0)

    def one(a, zt, rr, L, dd, k, q, wd=wide, t_=None, t0=tone0, rw=rootw, tw=tipw):
        run = L * math.cos(dd)
        r0 = max(0.0, rr - run * 0.95)
        d = V(math.cos(a), math.sin(a), 0)
        root = V(0, 0, zt + L * math.sin(dd) * 0.95) + d * r0
        t_ = t_ or pick(rng, fronds)
        b = bounds(t_)
        asp = (b[2] - b[0]) * t_.img.shape[1] / ((b[3] - b[1]) * t_.img.shape[0])
        v, fc, uv, T = bough_mesh(root, a, L, L * asp * wd, dd, arch, fold, k, rng.uniform(-0.15, 0.15), rw, tw, b)
        if rng.random() < 0.5:
            uv[:, 0] = b[0] + b[2] - uv[:, 0]
        t, s = T[:, 0], T[:, 1]
        side = V(-d[1], d[0], 0)
        N = norm(norm(v * [1, 1, 0] + d * 0.1) + UP * lift + np.outer(s * 0.5, side) - np.outer((t - 0.5) * 0.4, UP))
        q = q + rng.uniform(-var, var)
        x = t0 + (1 - t0) * sstep(0.0, 0.6, t) - edge * np.abs(s) + q
        B.add(t_, v, fc, uv, N, shade(x), sw(v), 1.0)

    ph = rng.uniform(0, TAU)
    for i, (n, seg) in enumerate(tiers):
        f = i / max(n_t - 1, 1)
        r = rad(f)
        zt0 = z0 + span * f
        ph += math.pi / max(n, 3) + rng.uniform(-0.3, 0.3)
        dr = droop[0] + (droop[1] - droop[0]) * f
        q = hw * (f - 0.5)
        if seg:
            bh = min(max(gap * bandh, r * 0.7), H - sh * 0.45 - (zt0 + gap * bandz))
            br = bandr[i] if isinstance(bandr, (list, tuple)) else bandr
            ring(V(0, 0, zt0 + gap * bandz), r * 0.08, r * br, bh, seg, ph + 0.3, bandtone[0] + q, bandtone[1] + q)
        L0 = max(minl, r * (1 - inset) / math.cos(dr))
        k = kinds[i] if kinds else 7
        for j in range(n):
            a = ph + TAU * (j + rng.uniform(-0.2, 0.2)) / n
            one(a, zt0 + rng.uniform(-zj, zj), r * rng.uniform(0.95, 1.04), L0 * rng.uniform(1 - jit, 1 + jit),
                dr + rng.uniform(-0.07, 0.07), k, q)
    zb = H - sh
    if spireseg:
        ring(V(0, 0, zb + sh * 0.1), 0.01, sr * 0.75, sh * 0.75, spireseg, ph, bandtone[0] + 0.3, bandtone[1] + 0.3)
    # small steep boughs clothing the tip; the last whorl meets at the apex
    for i, (cnt, u, rk, dd) in enumerate(crown):
        ph += math.pi / cnt
        zt = zb + sh * u
        q = hw * 0.5 + 0.1
        if i == len(crown) - 1:
            L = (H - zt) / math.sin(dd) / 0.95
            rr = L * math.cos(dd) * 0.95
            for j in range(cnt):
                one(ph + TAU * j / cnt, zt, rr, L, dd, apexk, q, apexw, leader, spiretone, 0.45, 0.9)
        else:
            rr = sr * rk
            L = min(rr / math.cos(dd), (H - zt) / math.sin(dd))
            for j in range(cnt):
                one(ph + TAU * j / cnt, zt, rr, L, dd, spirek, q, spirew, None, spiretone * 0.6, 0.45)


# ---------------------------------------------------------------- small plants
def stand(B, t, base, az, w, h, lean=0.3, bend=0.0, segs=1, col=(0.6, 1.0), sway=0.3, up=1.5, out=0.6, rect=None,
          taper=1.0, leafv=1.0, snow=0.0, centre=(0, 0, 0), flip=None, roll=0.0):
    """An upright card rooted at `base`, facing outward along az and leaning
    out by `lean` radians; `bend` adds lean toward the top. col: (foot, top)."""
    rng = B.rng
    d = V(math.cos(az), math.sin(az), 0); x = V(-d[1], d[0], 0)
    if roll:
        x = norm(x * math.cos(roll) + d * math.sin(roll))
    rows, p = [], V(base)
    for i in range(segs + 1):
        f = i / segs
        k = w / 2 * (1 + (taper - 1) * f)
        rows.append([p - x * k, p + x * k])
        a = lean + bend * (i + 0.5) / segs
        p = p + (d * math.sin(a) + UP * math.cos(a)) * h / segs
    v, f, uv = sheet(rows)
    r = rect or bounds(t)
    if (rng.random() < 0.5) if flip is None else flip:
        uv[:, 0] = 1 - uv[:, 0]
    g = uv[:, 1].copy()
    o = (v - V(centre)) * [1, 1, 0]
    N = norm(o / (np.linalg.norm(o, axis=1, keepdims=True) + 0.05) * out + UP * up)
    c0, c1 = (np.broadcast_to(rgb(c) if isinstance(c, str) else np.asarray(c, float), (3,)) for c in col)
    B.add(t, v, f, sub(uv, r), N, c0 + (c1 - c0) * g[:, None], sway * g, leafv, snow)


def clump(B, tiles, n, r, w, h, lean=(0.25, 0.5), var=0.15, at=(0, 0, 0), **kw):
    """n standing cards around a point, leaning outward."""
    rng = B.rng
    ph = rng.uniform(0, TAU)
    for i in range(n):
        a = ph + TAU * (i + rng.uniform(-0.2, 0.2)) / n
        k = rng.uniform(1 - var, 1 + var)
        base = V(at) + V(math.cos(a), math.sin(a), 0) * r * rng.uniform(0.7, 1.2)
        stand(B, pick(rng, tiles), base, a + rng.uniform(-0.25, 0.25), w * k, h * k, rng.uniform(*lean), centre=at, **kw)


def cross(B, tiles, n, w, h, at=(0, 0, 0), lean=0.0, var=0.1, **kw):
    """n cards crossing through a point."""
    rng = B.rng
    ph = rng.uniform(0, TAU)
    for i in range(n):
        a = ph + math.pi * i / n + (math.pi if i % 2 else 0)
        k = rng.uniform(1 - var, 1 + var)
        stand(B, pick(rng, tiles), at, a, w * k, h * k, lean, centre=at, **kw)


def lie(B, t, c, w, az=0.0, tilt=0.0, kind="quad", bend=0.2, col=1.0, sway=0.0, n=None, rect=None, leafv=1.0, snow=0.0,
        h=None):
    """A card lying over point c, tipped toward az by `tilt`."""
    nn = dirn(az, math.pi / 2 - tilt)
    x, y = axes(nn, V(-math.cos(az), -math.sin(az), 0) + UP * 0.01)
    v, f, uv = card_shape(kind, V(c), x, y, nn, w, h or w, bend)
    if rect is None and kind in ("quad", "kink", "tent"):
        q, quv = trim(t, v[:4], uv[:4])
        v = np.vstack([q, v[4:]]); uv = np.vstack([quv, uv[4:]])
    elif rect is not None:
        uv = sub(uv, rect)
    N = norm((v - V(c)) / w + UP) if n is None else n
    B.add(t, v, f, uv, N, col, sway, leafv, snow)


def lathe(prof, seg=8, c=(0, 0, 0), phase=0.0, jit=None, rect=(0, 0, 1, 1), vs=None, tip=False):
    """Rings [(r, z)] from the bottom up. jit(i, a) scales radius. With `tip`
    the last ring is a single apex. Returns v, f, uv, normals."""
    c = V(c)
    a = phase + np.arange(seg + 1) * TAU / seg
    m = len(prof) - (1 if tip else 0)
    zs = np.array([p[1] for p in prof], float)
    L = np.concatenate([[0], np.cumsum(np.hypot(np.diff([p[0] for p in prof]), np.diff(zs)))])
    vs = L / L[-1] if vs is None else vs
    rows, uvs = [], []
    for i in range(m):
        r, z = prof[i]
        k = np.ones(seg + 1) if jit is None else np.asarray(jit(i, a % TAU))
        rows.append(np.stack([c[0] + np.cos(a) * r * k, c[1] + np.sin(a) * r * k, np.full(seg + 1, c[2] + z)], 1))
        uvs.append(np.stack([np.arange(seg + 1) / seg, np.full(seg + 1, vs[i])], 1))
    v, f, uv = sheet(rows, uvs)
    if tip:
        k = len(v); b = k - seg - 1
        f0 = np.vstack([f, [[b + j, b + j + 1, k] for j in range(seg)]])
        n = vnormals(np.vstack([v, c + [0, 0, prof[-1][1]]]), f0)
        n = np.vstack([n[:k], np.tile(n[k], (seg, 1))])
        v = np.vstack([v, np.tile(c + [0, 0, prof[-1][1]], (seg, 1))])
        uv = np.vstack([uv, [[(j + 0.5) / seg, vs[-1]] for j in range(seg)]])
        f = np.vstack([f, [[b + j, b + j + 1, k + j] for j in range(seg)]])
    else:
        n = vnormals(v, f)
    # weld the seam's normals
    for i in range(m):
        p, q = i * (seg + 1), i * (seg + 1) + seg
        n[p] = n[q] = norm(n[p] + n[q])
    return v, f, sub(uv, rect), n
