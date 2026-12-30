#!/usr/bin/env python3
"""Chroma-key incoming magenta art and slice the UI kit into HUD pieces."""
from __future__ import annotations

import os
from PIL import Image, ImageFilter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC = "/cursor/stores/bot/td-incoming"
OUT = os.path.join(ROOT, "web", "ui")
os.makedirs(OUT, exist_ok=True)


def is_key(r, g, b):
    # flat magenta and its darker JPEG shadow
    if g > 70:
        return False
    if r < 70 or b < 40:
        return False
    if r < g + 40 or b < g + 20:
        return False
    return (r + b) > 140 and g < 55


def key_magenta(im: Image.Image) -> Image.Image:
    im = im.convert("RGBA")
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, _a = px[x, y]
            if is_key(r, g, b):
                px[x, y] = (0, 0, 0, 0)
            elif g < 80 and r > 120 and b > 70 and r > g + 30:
                # fringe despill
                px[x, y] = (min(r, g + 50), g, min(b, g + 40), 180)
    alpha = im.split()[-1].filter(ImageFilter.MedianFilter(3))
    im.putalpha(alpha)
    return im


def save_crop(im, box, name, pad=2):
    crop = im.crop(box)
    bb = crop.split()[-1].point(lambda a: 255 if a > 24 else 0).getbbox()
    if not bb:
        print("empty", name)
        return
    x0, y0, x1, y1 = bb
    x0 = max(0, x0 - pad)
    y0 = max(0, y0 - pad)
    x1 = min(crop.width, x1 + pad)
    y1 = min(crop.height, y1 + pad)
    crop.crop((x0, y0, x1, y1)).save(os.path.join(OUT, name))
    print(name, x1 - x0, y1 - y0)


def main():
    keyart = Image.open(os.path.join(SRC, "keyart.jpg")).convert("RGB")
    keyart.save(os.path.join(ROOT, "web", "assets", "keyart.jpg"), quality=88)

    logo = key_magenta(Image.open(os.path.join(SRC, "logo-magenta.jpg")))
    bb = logo.split()[-1].point(lambda a: 255 if a > 24 else 0).getbbox()
    logo = logo.crop(bb)
    logo.save(os.path.join(OUT, "logo.png"))
    icons = os.path.join(ROOT, "web", "icons")
    os.makedirs(icons, exist_ok=True)
    for size, name in [(512, "icon-512.png"), (192, "icon-192.png"), (180, "apple-touch-icon.png"), (32, "favicon-32.png")]:
        canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        fitted = logo.copy()
        fitted.thumbnail((int(size * 0.9), int(size * 0.9)), Image.Resampling.LANCZOS)
        canvas.paste(fitted, ((size - fitted.width) // 2, (size - fitted.height) // 2), fitted)
        canvas.save(os.path.join(icons, name))
    mask = Image.new("RGBA", (512, 512), (22, 48, 40, 255))
    fitted = logo.copy()
    fitted.thumbnail((340, 340), Image.Resampling.LANCZOS)
    mask.paste(fitted, ((512 - fitted.width) // 2, (512 - fitted.height) // 2), fitted)
    mask.save(os.path.join(icons, "icon-512-maskable.png"))
    canvas = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    fitted = logo.copy()
    fitted.thumbnail((60, 60), Image.Resampling.LANCZOS)
    canvas.paste(fitted, ((64 - fitted.width) // 2, (64 - fitted.height) // 2), fitted)
    canvas.save(os.path.join(ROOT, "web", "favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48)])

    kit = key_magenta(Image.open(os.path.join(SRC, "uikit-magenta.jpg")))
    # tighter boxes on the 1024 sheet, measured from the source layout
    save_crop(kit, (30, 20, 270, 270), "btn-wood.png")
    save_crop(kit, (310, 20, 560, 270), "btn-wood-b.png")
    save_crop(kit, (720, 20, 1000, 290), "btn-stone.png")
    save_crop(kit, (20, 290, 530, 620), "panel.png")
    save_crop(kit, (30, 640, 200, 820), "icon-coin.png")
    save_crop(kit, (210, 640, 400, 820), "icon-heart.png")
    save_crop(kit, (410, 630, 630, 830), "icon-wave.png")
    save_crop(kit, (650, 640, 800, 820), "icon-pause.png")
    save_crop(kit, (810, 630, 1010, 830), "icon-fast.png")
    save_crop(kit, (10, 830, 230, 1010), "icon-speaker.png")
    save_crop(kit, (240, 820, 450, 1010), "icon-book.png")
    save_crop(kit, (470, 830, 690, 1010), "icon-upgrade.png")
    save_crop(kit, (720, 830, 1000, 1010), "icon-sell.png")
    print("ui prepared")


if __name__ == "__main__":
    main()
