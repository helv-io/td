#!/usr/bin/env python3
"""Prepare the title art, the logo, the app icons and the share image.

usage: brand.py src_dir web_dir

src_dir holds key-wide.png and key-tall.png (title paintings), logo.webp
(cut out with cutout.py), icon.jpg and icon-wide.jpg (the same icon with
room around it for masks). Dev-only tool: needs pillow.
"""
import os, sys
from PIL import Image, ImageDraw, ImageFilter


def fit(im, w):
    return im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)


def rounded(im, r):
    k = 4
    mask = Image.new("L", (im.width * k, im.height * k))
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.width * k - 1, im.height * k - 1), r * k, fill=255)
    out = im.convert("RGBA")
    out.putalpha(mask.resize(im.size, Image.LANCZOS))
    return out


def main(src, web):
    wide = Image.open(f"{src}/key-wide.png").convert("RGB")
    tall = Image.open(f"{src}/key-tall.png").convert("RGB")
    logo = Image.open(f"{src}/logo.webp").convert("RGBA")
    icon = Image.open(f"{src}/icon.jpg").convert("RGB")
    roomy = Image.open(f"{src}/icon-wide.jpg").convert("RGB")

    fit(wide, 1920).save(f"{web}/assets/v3/title.webp", quality=82, method=6)
    fit(tall, 1080).save(f"{web}/assets/v3/title-tall.webp", quality=82, method=6)
    fit(logo, 720).save(f"{web}/ui/v3/logo.webp", quality=90, method=6)

    # v2 served its icons as immutable, so these take new addresses
    icons = f"{web}/icons/v3"
    os.makedirs(icons, exist_ok=True)
    sq = lambda im, n: im.resize((n, n), Image.LANCZOS)
    for n in (192, 512):
        rounded(sq(icon, n), n // 6).save(f"{icons}/icon-{n}.png", optimize=True)
    sq(roomy, 512).save(f"{icons}/icon-512-maskable.png", optimize=True)
    sq(icon, 180).save(f"{icons}/apple-touch-icon.png", optimize=True)
    # small sizes crop in on the tower
    m = icon.width // 10
    near = icon.crop((m, 0, icon.width - m, icon.height - 2 * m))
    for path in (f"{icons}/favicon.ico", f"{web}/favicon.ico"):
        rounded(sq(near, 64), 12).save(path, sizes=[(16, 16), (32, 32), (48, 48)])

    # share image: the painting with the crest in its open sky
    W, H = 1200, 630
    card = fit(wide, W)
    top = (card.height - H) // 3
    card = card.crop((0, top, W, top + H)).convert("RGBA")
    crest = fit(logo, 400)
    at = ((W - crest.width) // 2 + 10, (H - crest.height) // 2 - 20)
    shade = Image.new("RGBA", card.size)
    shade.paste((20, 10, 0, 170), (at[0] + 6, at[1] + 14), crest.getchannel("A"))
    card.alpha_composite(shade.filter(ImageFilter.GaussianBlur(14)))
    card.alpha_composite(crest, at)
    card.convert("RGB").save(f"{web}/assets/share.jpg", quality=86, optimize=True, progressive=True)


if __name__ == "__main__":
    main(*sys.argv[1:3])
