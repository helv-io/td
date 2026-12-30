#!/usr/bin/env python3
"""Procedural raster atlas, icons, and UI chrome for td. No SVG."""
from __future__ import annotations

import math
import os
import random
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "web", "assets")
ICONS = os.path.join(ROOT, "web", "icons")
CELL = 64
COLS = 16
ROWS = 4

os.makedirs(OUT, exist_ok=True)
os.makedirs(ICONS, exist_ok=True)


def clamp(v, a=0, b=255):
    return max(a, min(b, int(v)))


def mix(a, b, t):
    return tuple(clamp(a[i] + (b[i] - a[i]) * t) for i in range(3))


def rgba(c, a=255):
    return (c[0], c[1], c[2], a)


def noise_fill(img, rng, amp=10):
    px = img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            n = rng.randint(-amp, amp)
            px[x, y] = (clamp(r + n), clamp(g + n), clamp(b + n), a)


def shade_ellipse(draw, box, base, light, dark):
    x0, y0, x1, y1 = box
    draw.ellipse(box, fill=rgba(dark))
    inset = 2
    draw.ellipse((x0 + inset, y0 + inset, x1 - inset, y1 - 1), fill=rgba(base))
    hx0 = x0 + (x1 - x0) * 0.18
    hy0 = y0 + (y1 - y0) * 0.12
    hx1 = x0 + (x1 - x0) * 0.62
    hy1 = y0 + (y1 - y0) * 0.48
    draw.ellipse((hx0, hy0, hx1, hy1), fill=rgba(light, 170))


def tile_grass(rng, variant):
    img = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    px = img.load()
    bases = [(62, 122, 58), (54, 114, 52), (70, 130, 64)]
    base = bases[variant % 3]
    for y in range(CELL):
        for x in range(CELL):
            n = rng.randint(-12, 12)
            blade = 8 if ((x * 3 + y * 5 + variant) % 7 == 0) else 0
            px[x, y] = (
                clamp(base[0] + n - blade),
                clamp(base[1] + n + blade // 2),
                clamp(base[2] + n - blade),
                255,
            )
    d = ImageDraw.Draw(img)
    for _ in range(10):
        x = rng.randint(2, 60)
        y = rng.randint(2, 60)
        d.line((x, y, x + rng.randint(-2, 2), y - rng.randint(3, 7)), fill=(90, 150, 70, 180), width=1)
    if variant == 2:
        d.ellipse((40, 18, 48, 26), fill=(210, 90, 110, 230))
        d.ellipse((42, 20, 46, 24), fill=(240, 210, 90, 230))
    return img


def tile_path(rng):
    img = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    px = img.load()
    for y in range(CELL):
        for x in range(CELL):
            n = rng.randint(-10, 10)
            px[x, y] = (clamp(156 + n), clamp(122 + n), clamp(74 + n), 255)
    d = ImageDraw.Draw(img)
    for _ in range(18):
        x = rng.randint(0, 63)
        y = rng.randint(0, 63)
        r = rng.randint(1, 3)
        d.ellipse((x, y, x + r, y + r), fill=(120, 90, 52, 160))
    return img


def tile_water(rng):
    img = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    px = img.load()
    for y in range(CELL):
        for x in range(CELL):
            wave = int(10 * math.sin((x + y) * 0.35))
            px[x, y] = (clamp(36 + wave), clamp(92 + wave), clamp(148 + wave), 255)
    d = ImageDraw.Draw(img)
    for i in range(4):
        y = 10 + i * 14
        d.arc((4, y, 60, y + 10), 200, 340, fill=(170, 220, 240, 140), width=2)
    return img


def tile_rock(rng):
    img = tile_grass(rng, 0)
    d = ImageDraw.Draw(img)
    shade_ellipse(d, (10, 16, 54, 52), (118, 116, 112), (168, 166, 160), (70, 68, 66))
    d.polygon([(18, 28), (30, 18), (40, 30)], fill=(150, 148, 142, 220))
    return img


def tile_tree(rng):
    img = tile_grass(rng, 1)
    d = ImageDraw.Draw(img)
    d.rectangle((29, 38, 35, 56), fill=(92, 58, 32, 255))
    shade_ellipse(d, (12, 8, 52, 46), (36, 102, 48), (78, 150, 72), (20, 64, 30))
    shade_ellipse(d, (18, 4, 46, 32), (44, 118, 54), (96, 168, 80), (24, 72, 34))
    return img


def tile_spawn(rng):
    img = tile_path(rng)
    d = ImageDraw.Draw(img)
    d.ellipse((16, 16, 48, 48), outline=(220, 70, 50, 255), width=4)
    d.polygon([(32, 20), (44, 40), (20, 40)], fill=(230, 90, 60, 230))
    return img


def tile_exit(rng):
    img = tile_path(rng)
    d = ImageDraw.Draw(img)
    d.rectangle((18, 14, 46, 50), outline=(80, 180, 230, 255), width=3)
    d.polygon([(24, 32), (40, 22), (40, 42)], fill=(90, 200, 240, 230))
    return img


def tower_base_plate(d, color):
    shade_ellipse(d, (10, 40, 54, 58), color, mix(color, (255, 255, 255), 0.25), mix(color, (0, 0, 0), 0.35))


def draw_tower(kind, tier, rng):
    img = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    palettes = [
        ((196, 154, 72), (90, 58, 28), (230, 210, 140)),
        ((120, 78, 52), (60, 40, 28), (180, 180, 186)),
        ((70, 150, 190), (30, 70, 110), (190, 230, 245)),
        ((150, 70, 62), (70, 32, 30), (220, 190, 120)),
        ((170, 120, 50), (90, 50, 90), (240, 210, 90)),
    ]
    body, dark, accent = palettes[kind]
    body = mix(body, (255, 255, 255), tier * 0.08)
    tower_base_plate(d, dark)
    if kind == 0:
        d.rectangle((26, 18, 38, 46), fill=rgba(body))
        d.polygon([(22, 22), (32, 8 - tier), (42, 22)], fill=rgba(accent))
        d.rectangle((30, 12, 34, 28), fill=rgba(dark))
        d.ellipse((28, 6, 36, 14), fill=rgba(mix(accent, (255, 80, 40), 0.3)))
    elif kind == 1:
        d.rectangle((18, 28, 46, 48), fill=rgba(body))
        d.ellipse((16, 16, 48, 40), fill=rgba(dark))
        d.ellipse((22, 20, 42, 36), fill=rgba((40, 40, 44)))
        d.rectangle((40, 22, 56, 28), fill=rgba(accent))
    elif kind == 2:
        d.polygon([(32, 6), (50, 28), (32, 50), (14, 28)], fill=rgba(body))
        d.polygon([(32, 12), (44, 28), (32, 44), (20, 28)], fill=rgba(accent, 200))
        d.ellipse((26, 22, 38, 34), fill=rgba((230, 250, 255)))
    elif kind == 3:
        d.rectangle((28, 14, 36, 48), fill=rgba(body))
        d.polygon([(18, 20), (32, 8), (46, 20), (32, 26)], fill=rgba(accent))
        d.rectangle((14, 24, 50, 28), fill=rgba(dark))
        d.polygon([(46, 22), (60, 26), (46, 30)], fill=rgba((230, 230, 230)))
    else:
        d.rectangle((29, 16, 35, 48), fill=rgba(dark))
        d.polygon([(35, 16), (56, 24), (35, 34)], fill=rgba(accent))
        d.ellipse((22, 8, 42, 22), fill=rgba(body))
        d.rectangle((24, 44, 40, 50), fill=rgba(body))
    if tier >= 1:
        d.ellipse((8, 8, 16, 16), fill=rgba(accent))
    if tier >= 2:
        d.ellipse((48, 8, 56, 16), fill=rgba((255, 230, 120)))
    img = img.filter(ImageFilter.SMOOTH)
    return img


def draw_enemy(kind, frame, rng):
    img = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    bob = int(2 * math.sin(frame * math.pi / 2))
    pal = [
        ((80, 170, 70), (40, 90, 40)),
        ((120, 90, 70), (60, 44, 34)),
        ((150, 120, 210), (70, 50, 120)),
        ((200, 110, 50), (110, 50, 24)),
        ((70, 170, 150), (30, 90, 80)),
        ((150, 40, 50), (70, 16, 24)),
    ]
    body, dark = pal[kind]
    cy = 34 + bob
    if kind == 2:
        shade_ellipse(d, (14, 16 + bob, 50, 48 + bob), body, mix(body, (255, 255, 255), 0.4), dark)
        d.polygon([(10, 30 + bob), (22, 24 + bob), (22, 38 + bob)], fill=rgba(mix(body, (255, 255, 255), 0.2)))
        d.polygon([(54, 30 + bob), (42, 24 + bob), (42, 38 + bob)], fill=rgba(mix(body, (255, 255, 255), 0.2)))
    elif kind == 5:
        shade_ellipse(d, (8, 14 + bob, 56, 56 + bob), body, mix(body, (255, 180, 80), 0.25), dark)
        d.polygon([(16, 18 + bob), (24, 6 + bob), (30, 18 + bob)], fill=rgba((220, 190, 70)))
        d.polygon([(34, 18 + bob), (42, 6 + bob), (50, 18 + bob)], fill=rgba((220, 190, 70)))
    else:
        shade_ellipse(d, (14, 18 + bob, 50, 52 + bob), body, mix(body, (255, 255, 255), 0.3), dark)
        leg = 4 if frame % 2 == 0 else -3
        d.rectangle((20, 48 + bob, 26, 58 + bob + leg), fill=rgba(dark))
        d.rectangle((38, 48 + bob, 44, 58 + bob - leg), fill=rgba(dark))
    d.ellipse((24, cy - 10, 30, cy - 4), fill=(20, 16, 16, 255))
    d.ellipse((36, cy - 10, 42, cy - 4), fill=(20, 16, 16, 255))
    if kind == 4:
        d.ellipse((28, 12 + bob, 36, 20 + bob), fill=(180, 255, 210, 230))
    if kind == 3:
        d.polygon([(32, 10 + bob), (38, 22 + bob), (26, 22 + bob)], fill=rgba((240, 200, 80)))
    return img


def draw_shot(kind):
    img = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    colors = [(240, 220, 90), (80, 80, 86), (140, 220, 245), (230, 80, 60)]
    c = colors[kind]
    if kind == 1:
        shade_ellipse(d, (18, 18, 46, 46), c, (140, 140, 146), (30, 30, 34))
    elif kind == 3:
        d.polygon([(8, 32), (50, 26), (56, 32), (50, 38)], fill=rgba(c))
    else:
        shade_ellipse(d, (20, 20, 44, 44), c, mix(c, (255, 255, 255), 0.5), mix(c, (0, 0, 0), 0.3))
    return img


def draw_fx(kind):
    img = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if kind == 0:
        d.ellipse((18, 18, 46, 46), fill=(255, 230, 120, 180))
        d.ellipse((24, 24, 40, 40), fill=(255, 255, 220, 220))
    elif kind == 1:
        d.ellipse((8, 8, 56, 56), fill=(255, 140, 40, 90))
        d.ellipse((16, 16, 48, 48), fill=(255, 200, 80, 160))
        d.ellipse((24, 24, 40, 40), fill=(255, 250, 220, 220))
    elif kind == 2:
        d.ellipse((12, 12, 52, 52), outline=(160, 230, 255, 200), width=3)
        d.arc((16, 16, 48, 48), 20, 200, fill=(220, 250, 255, 220), width=2)
    else:
        d.ellipse((16, 16, 48, 48), fill=(80, 220, 160, 90))
        d.polygon([(32, 14), (36, 30), (32, 28), (28, 30)], fill=(180, 255, 210, 230))
    return img


def paste_cell(atlas, img, index):
    r, c = divmod(index, COLS)
    atlas.paste(img, (c * CELL, r * CELL), img)


def make_atlas():
    rng = random.Random(21)
    atlas = Image.new("RGBA", (COLS * CELL, ROWS * CELL), (0, 0, 0, 0))
    sprites = [None] * 64
    sprites[0] = tile_grass(rng, 0)
    sprites[1] = tile_grass(rng, 1)
    sprites[2] = tile_grass(rng, 2)
    sprites[3] = tile_path(rng)
    sprites[4] = tile_water(rng)
    sprites[5] = tile_rock(rng)
    sprites[6] = tile_spawn(rng)
    sprites[7] = tile_exit(rng)
    sprites[8] = tile_tree(rng)
    for k in range(5):
        for t in range(3):
            sprites[16 + k * 3 + t] = draw_tower(k, t, rng)
    for k in range(6):
        for f in range(4):
            sprites[32 + k * 4 + f] = draw_enemy(k, f, rng)
    for k in range(4):
        sprites[56 + k] = draw_shot(k)
    for k in range(4):
        sprites[60 + k] = draw_fx(k)
    for i, spr in enumerate(sprites):
        if spr is not None:
            paste_cell(atlas, spr, i)
    atlas.save(os.path.join(OUT, "atlas.png"), "PNG")
    atlas.save(os.path.join(OUT, "atlas.webp"), "WEBP", quality=90, method=6)
    return atlas


def icon_image(size, maskable=False):
    img = Image.new("RGBA", (size, size), (18, 42, 36, 255))
    d = ImageDraw.Draw(img)
    pad = int(size * (0.18 if maskable else 0.08))
    d.rounded_rectangle((pad, pad, size - pad, size - pad), radius=size // 8, fill=(34, 92, 70, 255))
    # path
    path = [
        (pad + size * 0.12, size * 0.62),
        (size * 0.38, size * 0.62),
        (size * 0.38, size * 0.34),
        (size * 0.70, size * 0.34),
        (size * 0.70, size * 0.70),
        (size - pad - size * 0.08, size * 0.70),
    ]
    d.line(path, fill=(176, 132, 74, 255), width=max(6, size // 14))
    # tower
    tx, ty = size * 0.52, size * 0.50
    tw = size * 0.16
    d.rectangle((tx - tw * 0.35, ty - tw * 0.2, tx + tw * 0.35, ty + tw * 0.9), fill=(214, 176, 82, 255))
    d.polygon([(tx - tw * 0.55, ty - tw * 0.15), (tx, ty - tw * 0.95), (tx + tw * 0.55, ty - tw * 0.15)], fill=(236, 214, 130, 255))
    d.ellipse((tx - tw * 0.18, ty - tw * 1.15, tx + tw * 0.18, ty - tw * 0.8), fill=(240, 90, 50, 255))
    return img


def save_icons():
    icon_image(192).save(os.path.join(ICONS, "icon-192.png"))
    icon_image(512).save(os.path.join(ICONS, "icon-512.png"))
    icon_image(512, maskable=True).save(os.path.join(ICONS, "icon-512-maskable.png"))
    icon_image(180).save(os.path.join(ICONS, "apple-touch-icon.png"))
    ico = icon_image(64)
    ico.save(os.path.join(ROOT, "web", "favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48)])
    icon_image(32).save(os.path.join(ICONS, "favicon-32.png"))
    # splash-ish background
    splash = Image.new("RGB", (1280, 720), (12, 28, 26))
    sd = ImageDraw.Draw(splash)
    sd.rectangle((0, 480, 1280, 720), fill=(28, 70, 52))
    splash.save(os.path.join(OUT, "splash.png"))


def save_ui():
    panel = Image.new("RGBA", (256, 256), (16, 28, 26, 230))
    d = ImageDraw.Draw(panel)
    for y in range(256):
        shade = 18 + y // 16
        d.line((0, y, 255, y), fill=(shade, shade + 10, shade + 8, 230))
    noise_fill(panel, random.Random(3), 6)
    panel.save(os.path.join(OUT, "panel.png"))
    btn = Image.new("RGBA", (128, 48), (0, 0, 0, 0))
    bd = ImageDraw.Draw(btn)
    bd.rounded_rectangle((0, 0, 127, 47), radius=10, fill=(46, 110, 82, 255))
    bd.rounded_rectangle((2, 2, 125, 28), radius=8, fill=(70, 150, 112, 90))
    btn.save(os.path.join(OUT, "button.png"))


def main():
    make_atlas()
    save_icons()
    save_ui()
    print("wrote atlas, icons, ui")


if __name__ == "__main__":
    main()
