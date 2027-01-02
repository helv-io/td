#!/usr/bin/env python3
"""Prepare the painted art of the wave splash (web/splash3.js).

usage: splash.py cut_dir web_dir

cut_dir holds banner, champ, boss, ribbon and ribbon-boss, cut out with
cutout.py, and fire.jpg and spark.jpg painted on black. Each crest is split
into its frame and the wings behind it, so the wings can unfurl, and gets a
mask of the metal a glint runs over. The wave numerals are gilded from the
lining figures of web/fonts/grenze.woff2.
Dev-only tool: needs numpy, scipy, pillow and fonttools.
"""
import io, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

WIDTH = 1040

# Where each frame ends, as fractions of the crest on its left half. `core`
# is surely frame; inside `reach` the gilded filigree belongs to it too.
CRESTS = {
    "banner": dict(
        core=[(.30, 0), (.30, .2), (.255, .25), (.235, .30), (.228, .40), (.225, .55), (.232, .72), (.235, .80), (.27, .86), (.30, 1)],
        reach=[(.26, 0), (.26, .2), (.205, .27), (.208, .33), (.222, .37), (.222, .44), (.20, .45), (.165, .57), (.18, .65), (.218, .68), (.228, .76), (.228, .80), (.26, .87), (.26, 1)]),
    "champ": dict(
        core=[(.30, 0), (.30, .2), (.255, .26), (.25, .33), (.245, .40), (.235, .55), (.245, .72), (.25, .78), (.30, .9), (.30, 1)],
        reach=[(.26, 0), (.26, .22), (.25, .30), (.25, .38), (.205, .42), (.20, .62), (.215, .72), (.235, .78), (.27, .84), (.28, 1)]),
    "boss": dict(
        core=[(.30, 0), (.30, .15), (.26, .25), (.232, .265), (.238, .33), (.252, .40), (.256, .50), (.252, .585), (.228, .625), (.25, .64), (.262, .72), (.266, .78), (.266, .86), (.30, 1)],
        reach=None),
}
# ribbon: (width of each end in source pixels, middle kept, height shipped)
RIBBONS = {"ribbon": (230, 300, 132), "ribbon-boss": (270, 300, 150)}


def load(cut, name):
    for ext in ("png", "webp"):
        p = f"{cut}/{name}.{ext}"
        if os.path.exists(p):
            return Image.open(p).convert("RGBA")
    sys.exit(f"missing {cut}/{name}")


def arr(im): return np.asarray(im, np.float32) / 255
def img(a): return Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8), "RGBA")


def fit(im, w):
    return im.convert("RGBa").resize((w, round(im.height * w / im.width)), Image.LANCZOS).convert("RGBA")


def save(im, path, q=82, aq=85):
    im.save(path, quality=q, method=6, alpha_quality=aq)
    print(path, im.size, os.path.getsize(path) // 1024, "KB")


def shape(W, H, pts):
    full = pts + [(1 - x, y) for x, y in reversed(pts)]
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon([(x * W, y * H) for x, y in full], fill=255)
    return np.asarray(m) > 0


def gilded(a):
    r, g, b, al = a.transpose(2, 0, 1)
    return (r > b * 1.25) & (g > r * .45) & (al > .3)


def frame_mask(a, core, reach):
    H, W = a.shape[:2]
    m = shape(W, H, core)
    if reach:
        gold = ndi.binary_fill_holes(ndi.binary_closing(gilded(a), iterations=4))
        m = ndi.binary_opening(m | (shape(W, H, reach) & gold), iterations=2) | m
        lab, _ = ndi.label(m)
        m = ndi.binary_dilation(ndi.binary_fill_holes(lab == lab[H // 2, W // 2]), iterations=2)
    return m


def tuck(w, m, depth):
    """Carry the left wing on under the frame, so no gap opens as it moves."""
    H, W = m.shape
    out = w.copy()
    out[m, 3] = 0
    seen = (out[..., 3] > .6) & (np.arange(W)[None, :] < W // 2)
    # rows where the wing runs into the frame
    touch = ndi.binary_dilation(seen, structure=np.ones((1, 9))) & m
    rows = ndi.binary_closing(touch.any(1), iterations=12)
    dist, idx = ndi.distance_transform_edt(~ndi.binary_erosion(seen, iterations=3), return_indices=True)
    under = m & rows[:, None] & (dist < depth) & (np.arange(W)[None, :] < W // 2)
    col = ndi.gaussian_filter(w[idx[0], idx[1], :3], (6, 6, 0))
    k = np.clip(dist / depth, 0, 1)
    out[under, :3] = (col * (1 - .6 * k)[..., None])[under]
    out[under, 3] = np.clip((1 - k) * 2.5, 0, 1)[under]
    return out


def crest(cut, out, name):
    src = load(cut, name)
    a = arr(src)
    H, W = a.shape[:2]
    m = frame_mask(a, **CRESTS[name])
    soft = ndi.gaussian_filter(m.astype(np.float32), .8)
    frame = a.copy(); frame[..., 3] *= soft
    # stray bits of the frame left on the wings
    rest = (a[..., 3] > .3) & ~m
    lab, n = ndi.label(rest)
    sizes = ndi.sum(rest, lab, range(1, n + 1))
    keep = ndi.binary_dilation(np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s > 400]), iterations=4)
    w = a.copy(); w[..., 3] *= keep
    left, right = tuck(w, m, 70), tuck(w[:, ::-1], m[:, ::-1], 70)[:, ::-1]
    wings = np.concatenate([left[:, :W // 2], right[:, W // 2:]], 1)
    save(fit(img(frame), WIDTH), f"{out}/{name}.webp")
    save(fit(img(wings), WIDTH), f"{out}/{name}-wings.webp")

    # the glint catches the metal and bone of the frame and only grazes its field
    r, g, b, al = a.transpose(2, 0, 1)
    lum = .3 * r + .55 * g + .15 * b
    if name == "boss":
        shine = np.clip((lum - .08) * 3.2, 0, 1) + .14
    else:
        shine = np.where(gilded(a), .6 + .8 * lum, .16)
    shine = np.clip(ndi.gaussian_filter(shine, 1), 0, 1) * frame[..., 3]
    mask = np.dstack([np.ones_like(a[..., :3]), shine])
    save(fit(img(mask), 400), f"{out}/{name}-glint.webp", 50, 40)


def ribbon(cut, out, name):
    """Ends kept whole around a shortened middle, for a three part stretch."""
    end, mid, h = RIBBONS[name]
    a = arr(load(cut, name))
    W = a.shape[1]
    lap = 60
    L, R = a[:, :end + mid // 2 + lap], a[:, W - end - mid // 2:]
    t = np.linspace(0, 1, lap)[None, :, None]
    join = L[:, -lap:] * (1 - t) + R[:, :lap] * t
    im = img(np.concatenate([L[:, :-lap], join, R[:, lap:]], 1))
    save(fit(im, round(im.width * h / im.height)), f"{out}/{name}.webp", 84)


def light(path, out, size, gain=1.0, tint=1.0):
    """Light painted on black becomes light with alpha, cropped to its reach."""
    a = np.asarray(Image.open(path).convert("RGB"), np.float32) / 255
    ys, xs = np.where(ndi.gaussian_filter(a.max(-1), 4) > .08)
    cy, cx = (ys.min() + ys.max()) // 2, (xs.min() + xs.max()) // 2
    ry, rx = (ys.max() - ys.min()) // 2 + 8, (xs.max() - xs.min()) // 2 + 8
    a = a[max(0, cy - ry):cy + ry, max(0, cx - rx):cx + rx]
    a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize(size, Image.LANCZOS), np.float32) / 255
    y, x = (np.mgrid[0:size[1], 0:size[0]] + .5) / np.array(size[::-1])[:, None, None] * 2 - 1
    fade = np.clip((1 - np.hypot(x, y)) / .3, 0, 1)
    peak = a.max(-1)
    alpha = np.clip((peak - .05) / .95 * gain, 0, 1) * fade
    col = np.clip(a / np.maximum(peak, .05)[..., None] * np.array(tint), 0, 1)
    save(img(np.dstack([col, alpha])), out, 72, 60)


# ---------- numerals ----------
# Cell geometry of digits.webp, shared with web/splash3.js.
CAP, PAD, TOP, CELL_H = 128, 24, 24, 196
GOLD = dict(stops=[(0, "#fff3b8"), (.2, "#fbd865"), (.44, "#e8a424"), (.53, "#b86c0e"), (.62, "#d9921e"), (.82, "#f8cc52"), (1, "#c67c16")],
            hi="#fffbe0", lo="#6e3804")
EMBER = dict(stops=[(0, "#fff6d0"), (.22, "#ffd060"), (.46, "#ff9424"), (.56, "#e2520f"), (.66, "#f06c18"), (.86, "#ffae3a"), (1, "#d8561a")],
             hi="#fff8e0", lo="#741604")
EDGE, EXT, EXT2 = "#241004", "#6a3608", "#341806"


def rgb(h): return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)


def ramp(t, stops):
    xs, cs = [s[0] for s in stops], np.array([rgb(s[1]) for s in stops])
    return np.dstack([np.interp(t, xs, cs[:, c]) for c in range(3)])


def over(dst, col, a):
    a = a[..., None]
    dst[..., :3] = col * a + dst[..., :3] * (1 - a)
    dst[..., 3:] = a + dst[..., 3:] * (1 - a)


def flat(o):
    a = o[..., 3:]
    return np.dstack([np.where(a > 1e-4, o[..., :3] / np.maximum(a, 1e-4), 0), a])


def drop(m, d):
    o = np.zeros_like(m); o[d:] = m[:-d]; return o


def numerals(font_path, out):
    from fontTools.ttLib import TTFont
    S = 2  # drawn at twice the size shipped
    f = TTFont(font_path); f.flavor = None
    buf = io.BytesIO(); f.save(buf); buf.seek(0)
    k = CAP * S
    font = ImageFont.truetype(buf, round(k / .575), layout_engine=ImageFont.Layout.RAQM)
    font.set_variation_by_axes([800])
    adv = [round(font.getlength(c, features=["lnum"]) / S) for c in "0123456789"]
    rows = [[], [], []]
    for i, c in enumerate("0123456789"):
        W, H = (adv[i] + 2 * PAD) * S, CELL_H * S
        g = Image.new("L", (W, H))
        ImageDraw.Draw(g).text((PAD * S, (TOP + CAP) * S), c, font=font, fill=255, anchor="ls", features=["lnum"])
        mask = np.asarray(g, np.float32) / 255
        inside = mask > .5
        sd = np.where(inside, ndi.distance_transform_edt(inside) - .5, .5 - ndi.distance_transform_edt(~inside))
        sd = ndi.gaussian_filter(sd, 1.2)

        # backing: a dark rim, a short extrusion and a soft shadow
        rim = np.clip(k * .04 + sd + .5, 0, 1)
        depth = int(k * .055)
        ext, extc = np.zeros_like(rim), np.zeros((H, W, 3), np.float32)
        for d in range(depth, 0, -1):
            s = drop(rim, d)
            extc = np.where((s > .5)[..., None], rgb(EXT) * (1 - d / depth) + rgb(EXT2) * (d / depth), extc)
            ext = np.maximum(ext, s)
        outer = np.maximum(ext, np.clip(k * .016 - ndi.distance_transform_edt(ext < .5) + .5, 0, 1))
        back = np.zeros((H, W, 4), np.float32)
        over(back, np.zeros(3), drop(ndi.gaussian_filter(outer, k * .045), int(k * .05)) * .65)
        over(back, rgb(EDGE), outer)
        over(back, extc, ext)
        over(back, rgb(EDGE), rim)
        rows[0].append(flat(back))

        # faces: bevelled metal lit from the upper left
        bev = k * .06
        h = np.clip(sd / bev, 0, 1)
        h = (h * h * (3 - 2 * h)) * .6 + h * .4
        rng = np.random.default_rng(i)
        noise = ndi.gaussian_filter(rng.standard_normal((H, W)), k * .035); noise /= noise.std()
        hh = ndi.gaussian_filter(h, 2.5) * bev * .8 + ndi.gaussian_filter(mask, k * .08) * k * .05 + noise * k * .0012
        gy, gx = np.gradient(hh)
        n = np.dstack([-gx, -gy, np.ones_like(gx)]); n /= np.linalg.norm(n, axis=-1, keepdims=True)
        L = np.array([-.5, -.7, .55]); L /= np.linalg.norm(L)
        Hv = L + [0, 0, 1]; Hv /= np.linalg.norm(Hv)
        shade = ((n * L).sum(-1) - L[2])[..., None]
        spec = (np.clip((n * Hv).sum(-1), 0, 1) ** 40)[..., None]
        y, x = np.mgrid[0:H, 0:W]
        t = np.clip((y - TOP * S) / k + (x / W - .5) * .12 + noise * .02, 0, 1)
        for row, P in ((1, GOLD), (2, EMBER)):
            col = ramp(t, P["stops"])
            col = np.where(shade > 0, col + (rgb(P["hi"]) - col) * np.clip(shade * 1.8, 0, .9),
                           col + (rgb(P["lo"]) - col) * np.clip(-shade * 1.1, 0, .85))
            col = np.clip(col + spec * .35 * rgb(P["hi"]), 0, 1)
            rows[row].append(np.dstack([col, mask]))
    sheet = img(np.concatenate([np.concatenate(r, 1) for r in rows], 0))
    save(fit(sheet, sheet.width // S), f"{out}/digits.webp", 86)
    print("advances:", adv)


def main(cut, web):
    out = os.path.join(web, "ui/v3/splash")
    os.makedirs(out, exist_ok=True)
    for name in CRESTS: crest(cut, out, name)
    for name in RIBBONS: ribbon(cut, out, name)
    light(f"{cut}/fire.jpg", f"{out}/fire.webp", (480, 340), 1.1, (.9, .7, .6))
    light(f"{cut}/spark.jpg", f"{out}/spark.webp", (128, 128), 2.2)
    numerals(os.path.join(web, "fonts/grenze.woff2"), out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
