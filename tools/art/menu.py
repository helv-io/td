#!/usr/bin/env python3
"""Prepare the painted art of the campaign menus.

usage: menu.py src_dir cut_dir web_dir

src_dir holds the generated paintings and cut_dir the sprites cut from them
with cutout.py. Writes web/assets/v3/realm/ and web/ui/v3/camp/. Sources
that are absent are skipped, so a few new pieces can be added on their own.
Dev-only tool: needs numpy and pillow.
"""
import glob, os, sys
import numpy as np
from PIL import Image

PAINTINGS = {  # source: (name, width, quality)
    "mode-campaign": ("mode-campaign", 720, 84), "mode-run": ("mode-run", 720, 84),
    "armory-bg": ("armory", 1280, 80), "reveal-bg": ("reveal", 1280, 82), "legend-art": ("legend", 1280, 84),
    "chronicle": ("chronicle", 720, 84),
}
SMALL = {"star", "renown", "lock", "heroic", "iron", "crown", "back", "gear", "armory", "boss", "dice", "map", "laurel", "shield", "key", "dove", "quill", "lute", "herald", "letter", "again", "lens", "easel"}
SKIP = {"horn", "walls", "spoils", "sign"}


def fit(im, side):
    im = im.copy()
    im.thumbnail((side, side), Image.LANCZOS)
    return im


def medallion(frame, bust, inner, outer, grey=0.0, S=192):
    """A portrait in a round frame: the rim of `frame` drawn thinner around `bust`."""
    from PIL import ImageDraw, ImageEnhance, ImageFilter
    K = 4 * S
    fr = np.asarray(frame.convert("RGBA").resize((K, K), Image.LANCZOS), np.float32) / 255
    c = (np.arange(K) + 0.5) / K * 2 - 1
    y, x = np.meshgrid(c, c, indexing="ij")
    r = np.hypot(x, y)
    hole, rim = 0.76, 0.60  # where the opening ends, here and in the source frame
    k = (rim + np.clip(r - hole, 0, None) / (1 - hole) * (1 - rim)) / np.maximum(r, 1e-6)
    sx = np.clip(((x * k + 1) / 2 * K).astype(int), 0, K - 1); sy = np.clip(((y * k + 1) / 2 * K).astype(int), 0, K - 1)
    ring = fr[sy, sx]
    ring[..., 3] *= np.clip((r - hole) * K / 4, 0, 1)
    t = np.clip(np.hypot(x + 0.2, y + 0.3) / 1.0, 0, 1)[..., None]
    bg = np.array(inner) * (1 - t) + np.array(outer) * t
    bg = bg * (1 - 0.45 * np.clip((r - hole + 0.14) / 0.14, 0, 1))[..., None]
    disc = Image.fromarray(np.dstack([bg, np.full(r.shape, 255)]).astype(np.uint8), "RGBA")
    b = bust.convert("RGBA")
    if grey: b = ImageEnhance.Brightness(ImageEnhance.Color(b).enhance(1 - grey)).enhance(0.92)
    w = int(K * 0.74); b = b.resize((w, w), Image.LANCZOS)
    at = ((K - w) // 2 + K // 60, int(K * 0.17))
    shade = Image.new("RGBA", (K, K)); shade.paste((0, 0, 0, 150), (at[0] + K // 40, at[1] + K // 40), b.getchannel("A"))
    disc.alpha_composite(shade.filter(ImageFilter.GaussianBlur(K / 80)))
    disc.alpha_composite(b, at)
    mask = Image.new("L", (K, K)); m = int(K * (1 - hole - 0.02) / 2)
    ImageDraw.Draw(mask).ellipse((m, m, K - m, K - m), fill=255)
    out = Image.new("RGBA", (K, K)); out.paste(disc, (0, 0), mask)
    out.alpha_composite(Image.fromarray((ring * 255).astype(np.uint8), "RGBA"))
    return out.convert("RGBa").resize((S, S), Image.LANCZOS).convert("RGBA")


def main(src, cut, web):
    realm, ui = os.path.join(web, "assets/v3/realm"), os.path.join(web, "ui/v3/camp")
    os.makedirs(realm, exist_ok=True); os.makedirs(ui, exist_ok=True)
    for s, (name, w, q) in PAINTINGS.items():
        if not os.path.exists(f"{src}/{s}.jpg"): continue
        im = Image.open(f"{src}/{s}.jpg").convert("RGB")
        if im.width > w: im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
        im.save(f"{realm}/{name}.webp", quality=q, method=6)
    if os.path.exists(f"{src}/world.png"):
        world = Image.open(f"{src}/world.png").convert("RGB")
        world.save(f"{realm}/world.webp", quality=82, method=6)

    for f in sorted(glob.glob(f"{cut}/ic/*.webp")):
        k = os.path.basename(f)[:-5]
        if k in SKIP: continue
        im = Image.open(f).convert("RGBA")
        fit(im, 128 if k in SMALL else 256).save(f"{ui}/{k}.webp", quality=88, method=6)
        if k == "knight":
            frame = Image.open(os.path.join(web, "ui/v3/round.webp"))
            medallion(frame, im, (120, 160, 235), (24, 40, 96)).save(f"{ui}/knight.webp", quality=90, method=6)
            medallion(frame, im, (150, 118, 84), (52, 34, 22), grey=0.6).save(f"{ui}/guest.webp", quality=90, method=6)
            continue
        if k == "star":
            # an empty socket for stars not yet won
            a = np.asarray(fit(im, 128), np.float32)
            l = a[..., :3].mean(-1, keepdims=True) / 255
            a[..., :3] = np.array([40, 28, 20]) + l * np.array([70, 55, 45])
            Image.fromarray(a.astype(np.uint8), "RGBA").save(f"{ui}/star-off.webp", quality=88, method=6)
    for f in sorted(glob.glob(f"{cut}/*.webp")):
        k = os.path.basename(f)[:-5]
        im = Image.open(f).convert("RGBA")
        if k.startswith(("node", "boss")): im = fit(im, 200)
        elif k.startswith("btn"): im = fit(im, 360)
        elif k == "panel": im = fit(im, 800)
        im.save(f"{ui}/{k}.webp", quality=88, method=6)

    if not os.path.exists(f"{src}/rays.jpg"): return
    # light rays painted on black become light with alpha
    a = np.asarray(Image.open(f"{src}/rays.jpg").convert("RGB").resize((640, 640), Image.LANCZOS), np.float32) / 255
    y, x = np.mgrid[0:640, 0:640] / 320 - 1
    fade = np.clip((1 - np.hypot(x, y)) / 0.35, 0, 1)
    peak = a.max(-1)
    alpha = np.clip((peak - 0.03) / 0.97, 0, 1) * fade
    rgb = np.clip(a / np.maximum(peak, 0.03)[..., None], 0, 1)
    Image.fromarray((np.dstack([rgb, alpha]) * 255).astype(np.uint8), "RGBA").save(f"{ui}/rays.webp", quality=85, method=6)


if __name__ == "__main__":
    main(*sys.argv[1:4])
