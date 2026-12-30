#!/usr/bin/env python3
"""2x raster atlas, biome tiles, logo, thumbnails, icons. No SVG."""
from __future__ import annotations

import math
import os
import random
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "web", "assets")
ICONS = os.path.join(ROOT, "web", "icons")
CELL = 128
COLS = 16
ROWS = 12

os.makedirs(OUT, exist_ok=True)
os.makedirs(ICONS, exist_ok=True)

BIOMES = {
    0: {  # meadow
        "ground": [(62, 124, 58), (52, 112, 50), (74, 136, 66)],
        "path": (168, 128, 74),
        "path_dark": (112, 82, 44),
        "water": (42, 108, 158),
        "rock": (118, 116, 110),
        "decor": "tree",
    },
    1: {  # desert
        "ground": [(196, 154, 86), (184, 140, 74), (210, 168, 98)],
        "path": (150, 108, 62),
        "path_dark": (96, 64, 34),
        "water": (46, 132, 128),
        "rock": (150, 112, 78),
        "decor": "cactus",
    },
    2: {  # snow
        "ground": [(214, 226, 234), (198, 214, 226), (230, 238, 244)],
        "path": (156, 168, 178),
        "path_dark": (96, 108, 120),
        "water": (92, 150, 186),
        "rock": (132, 140, 150),
        "decor": "pine",
    },
}


def clamp(v, a=0, b=255):
    return max(a, min(b, int(v)))


def mix(a, b, t):
    return tuple(clamp(a[i] + (b[i] - a[i]) * t) for i in range(3))


def rgba(c, a=255):
    return (int(c[0]), int(c[1]), int(c[2]), int(a))


def new_cell():
    return Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))


def noise(img, rng, amp=9):
    px = img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            n = rng.randint(-amp, amp)
            px[x, y] = (clamp(r + n), clamp(g + n), clamp(b + n), a)


def drop_shadow(base, ox=6, oy=8, blur=6, alpha=110):
    shadow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    mask = base.split()[-1]
    sh = Image.new("RGBA", base.size, (0, 0, 0, alpha))
    shadow.paste(sh, (ox, oy), mask)
    shadow = shadow.filter(ImageFilter.GaussianBlur(blur))
    out = Image.new("RGBA", base.size, (0, 0, 0, 0))
    out.alpha_composite(shadow)
    out.alpha_composite(base)
    return out


def outline_ellipse(d, box, fill, outline, width=3):
    x0, y0, x1, y1 = box
    d.ellipse((x0 - width, y0 - width, x1 + width, y1 + width), fill=rgba(outline))
    d.ellipse(box, fill=rgba(fill))


def shade_blob(d, box, base, light, dark):
    x0, y0, x1, y1 = box
    d.ellipse(box, fill=rgba(dark))
    d.ellipse((x0 + 3, y0 + 3, x1 - 3, y1 - 2), fill=rgba(base))
    d.ellipse((x0 + (x1 - x0) * 0.18, y0 + (y1 - y0) * 0.12,
               x0 + (x1 - x0) * 0.58, y0 + (y1 - y0) * 0.46), fill=rgba(light, 180))
    # ambient occlusion along the bottom
    d.arc((x0 + 4, y0 + 8, x1 - 4, y1 - 2), 20, 160, fill=rgba(dark, 140), width=4)


def tile_ground(biome, variant, rng):
    pal = BIOMES[biome]
    img = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 255))
    px = img.load()
    base = pal["ground"][variant % 3]
    for y in range(CELL):
        for x in range(CELL):
            n = rng.randint(-11, 11)
            ao = int(10 * (y / CELL))
            px[x, y] = (clamp(base[0] + n - ao), clamp(base[1] + n - ao), clamp(base[2] + n - ao // 2), 255)
    d = ImageDraw.Draw(img)
    if biome == 0:
        for _ in range(18):
            x, y = rng.randint(4, 120), rng.randint(4, 120)
            d.line((x, y, x + rng.randint(-3, 3), y - rng.randint(6, 12)), fill=(92, 158, 74, 190), width=2)
        if variant == 2:
            d.ellipse((86, 34, 102, 50), fill=(214, 86, 108, 230))
            d.ellipse((90, 38, 98, 46), fill=(244, 214, 92, 230))
    elif biome == 1:
        for _ in range(14):
            x, y = rng.randint(6, 118), rng.randint(6, 118)
            d.ellipse((x, y, x + rng.randint(2, 5), y + rng.randint(2, 4)), fill=(168, 124, 64, 160))
        if variant == 1:
            d.polygon([(30, 90), (38, 70), (46, 90)], fill=(120, 150, 70, 200))
    else:
        for _ in range(16):
            x, y = rng.randint(4, 120), rng.randint(4, 120)
            d.ellipse((x, y, x + 3, y + 2), fill=(255, 255, 255, 160))
        d.arc((10, 80, 70, 120), 200, 340, fill=(180, 200, 214, 120), width=2)
    noise(img, rng, 6)
    return img


def tile_path(biome, rng, mask=0):
    pal = BIOMES[biome]
    img = Image.new("RGBA", (CELL, CELL), rgba(pal["path"]))
    px = img.load()
    for y in range(CELL):
        for x in range(CELL):
            n = rng.randint(-10, 10)
            px[x, y] = (clamp(pal["path"][0] + n), clamp(pal["path"][1] + n), clamp(pal["path"][2] + n), 255)
    d = ImageDraw.Draw(img)
    for _ in range(22):
        x, y = rng.randint(4, 120), rng.randint(4, 120)
        r = rng.randint(2, 5)
        d.ellipse((x, y, x + r, y + r), fill=rgba(pal["path_dark"], 80))
    fringe = pal["ground"][1]
    dark = pal["path_dark"]
    if mask & 1:
        d.polygon([(0, 0), (127, 0), (127, 14), (96, 20), (64, 12), (32, 20), (0, 14)], fill=rgba(fringe))
        d.line([(0, 16), (32, 22), (64, 14), (96, 22), (127, 16)], fill=rgba(dark, 160), width=3)
    if mask & 2:
        d.polygon([(127, 0), (127, 127), (112, 127), (106, 96), (114, 64), (106, 32), (112, 0)], fill=rgba(fringe))
        d.line([(110, 0), (104, 32), (112, 64), (104, 96), (110, 127)], fill=rgba(dark, 160), width=3)
    if mask & 4:
        d.polygon([(0, 127), (127, 127), (127, 112), (96, 106), (64, 114), (32, 106), (0, 112)], fill=rgba(fringe))
        d.line([(0, 110), (32, 104), (64, 112), (96, 104), (127, 110)], fill=rgba(dark, 160), width=3)
    if mask & 8:
        d.polygon([(0, 0), (0, 127), (16, 127), (22, 96), (14, 64), (22, 32), (16, 0)], fill=rgba(fringe))
        d.line([(18, 0), (24, 32), (16, 64), (24, 96), (18, 127)], fill=rgba(dark, 160), width=3)
    return img


def tile_water(biome, rng):
    pal = BIOMES[biome]
    img = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 255))
    px = img.load()
    base = pal["water"]
    for y in range(CELL):
        for x in range(CELL):
            wave = int(12 * math.sin((x + y) * 0.18))
            px[x, y] = (clamp(base[0] + wave), clamp(base[1] + wave), clamp(base[2] + wave), 255)
    d = ImageDraw.Draw(img)
    for i in range(5):
        y = 16 + i * 22
        d.arc((8, y, 120, y + 16), 200, 340, fill=(210, 236, 246, 150), width=3)
    return img


def tile_rock(biome, rng):
    img = tile_ground(biome, 0, rng)
    d = ImageDraw.Draw(img)
    shade_blob(d, (22, 34, 108, 108), BIOMES[biome]["rock"], mix(BIOMES[biome]["rock"], (255, 255, 255), 0.28), mix(BIOMES[biome]["rock"], (0, 0, 0), 0.35))
    d.polygon([(40, 58), (62, 38), (84, 60)], fill=rgba(mix(BIOMES[biome]["rock"], (255, 255, 255), 0.2), 220))
    return drop_shadow(img, 4, 6, 5, 80)


def tile_decor(biome, rng, kind):
    img = tile_ground(biome, 1, rng)
    layer = new_cell()
    d = ImageDraw.Draw(layer)
    if BIOMES[biome]["decor"] == "tree" or kind == 0 and biome == 0:
        d.rectangle((58, 78, 70, 112), fill=(96, 60, 32, 255))
        shade_blob(d, (24, 18, 104, 92), (36, 108, 50), (86, 160, 78), (18, 64, 30))
        shade_blob(d, (36, 8, 92, 64), (46, 124, 56), (104, 176, 86), (22, 74, 34))
    elif biome == 1:
        d.rounded_rectangle((56, 40, 74, 112), radius=8, fill=(46, 122, 62, 255))
        d.rounded_rectangle((34, 58, 56, 74), radius=6, fill=(46, 122, 62, 255))
        d.rounded_rectangle((74, 50, 98, 66), radius=6, fill=(46, 122, 62, 255))
        d.ellipse((60, 34, 70, 44), fill=(220, 80, 70, 255))
    else:
        d.rectangle((60, 86, 70, 114), fill=(92, 64, 40, 255))
        d.polygon([(64, 10), (104, 70), (24, 70)], fill=(36, 92, 58, 255))
        d.polygon([(64, 28), (96, 86), (32, 86)], fill=(28, 78, 50, 255))
        d.polygon([(64, 48), (90, 104), (38, 104)], fill=(22, 66, 44, 255))
        d.polygon([(50, 40), (64, 18), (78, 40)], fill=(230, 238, 244, 200))
    img.alpha_composite(drop_shadow(layer, 5, 8, 6, 120))
    return img


def tile_spawn(biome, rng):
    img = tile_path(biome, rng)
    d = ImageDraw.Draw(img)
    d.ellipse((34, 34, 94, 94), outline=(220, 72, 52, 255), width=6)
    d.polygon([(64, 40), (88, 82), (40, 82)], fill=(232, 92, 62, 235))
    return img


def tile_exit(biome, rng):
    img = tile_path(biome, rng)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((36, 28, 92, 100), radius=8, outline=(80, 186, 230, 255), width=5)
    d.polygon([(48, 64), (82, 44), (82, 84)], fill=(96, 206, 240, 235))
    return img


def tower_base(kind, tier, rng):
    img = new_cell()
    d = ImageDraw.Draw(img)
    stones = [(92, 78, 58), (78, 70, 64), (70, 96, 120), (110, 62, 54), (120, 96, 52)]
    c = mix(stones[kind], (255, 255, 255), tier * 0.08)
    shade_blob(d, (22, 78, 106, 116), c, mix(c, (255, 255, 255), 0.25), mix(c, (0, 0, 0), 0.4))
    d.ellipse((40, 86, 88, 108), fill=rgba(mix(c, (0, 0, 0), 0.25)))
    if tier >= 1:
        d.rectangle((28, 92, 40, 104), fill=(210, 180, 80, 255))
    if tier >= 2:
        d.rectangle((88, 92, 100, 104), fill=(240, 210, 90, 255))
    return drop_shadow(img, 4, 7, 5, 100)


def tower_turret(kind, tier, rng):
    img = new_cell()
    d = ImageDraw.Draw(img)
    pal = [
        ((206, 164, 74), (92, 58, 28), (236, 214, 140)),
        ((128, 84, 54), (58, 38, 26), (186, 186, 192)),
        ((74, 158, 196), (28, 72, 112), (196, 234, 246)),
        ((158, 72, 64), (72, 32, 30), (226, 194, 122)),
        ((176, 124, 52), (92, 50, 92), (244, 214, 92)),
    ]
    body, dark, accent = pal[kind]
    body = mix(body, (255, 255, 255), tier * 0.1)
    if kind == 0:
        d.rounded_rectangle((52, 40, 76, 96), radius=6, fill=rgba(body))
        d.polygon([(44, 48), (64, 18 - tier * 2), (84, 48)], fill=rgba(accent))
        d.rectangle((60, 22, 68, 58), fill=rgba(dark))
        d.ellipse((56, 12, 72, 28), fill=rgba((240, 90, 50)))
    elif kind == 1:
        d.ellipse((28, 36, 100, 100), fill=rgba(dark))
        d.ellipse((40, 46, 88, 90), fill=rgba((36, 36, 40)))
        d.rounded_rectangle((78, 54, 118, 70), radius=4, fill=rgba(accent))
        d.rectangle((36, 88, 92, 104), fill=rgba(body))
    elif kind == 2:
        d.polygon([(64, 12), (104, 64), (64, 112), (24, 64)], fill=rgba(body))
        d.polygon([(64, 26), (90, 64), (64, 100), (38, 64)], fill=rgba(accent, 210))
        d.ellipse((52, 52, 76, 76), fill=rgba((236, 250, 255)))
    elif kind == 3:
        d.rectangle((56, 28, 72, 104), fill=rgba(body))
        d.polygon([(30, 40), (64, 14), (98, 40), (64, 52)], fill=rgba(accent))
        d.rectangle((22, 50, 106, 60), fill=rgba(dark))
        d.polygon([(100, 46), (124, 55), (100, 64)], fill=rgba((236, 236, 236)))
    else:
        d.rectangle((58, 28, 70, 104), fill=rgba(dark))
        d.polygon([(70, 30), (116, 48), (70, 68)], fill=rgba(accent))
        d.ellipse((42, 14, 86, 46), fill=rgba(body))
    if tier >= 1:
        d.ellipse((16, 16, 32, 32), fill=rgba(accent))
    if tier >= 2:
        d.ellipse((96, 16, 112, 32), fill=rgba((255, 230, 120)))
        d.ellipse((56, 56, 72, 72), outline=rgba((255, 255, 255), 180), width=2)
    return drop_shadow(img, 3, 6, 4, 90)


def enemy_frame(kind, frame, rng):
    img = new_cell()
    d = ImageDraw.Draw(img)
    bob = int(4 * math.sin(frame * math.pi / 3))
    pal = [
        ((78, 176, 72), (36, 92, 40)),
        ((126, 92, 70), (62, 44, 34)),
        ((156, 124, 214), (72, 50, 124)),
        ((206, 112, 50), (112, 52, 24)),
        ((68, 174, 152), (28, 92, 82)),
        ((158, 40, 52), (72, 16, 24)),
    ]
    body, dark = pal[kind]
    cy = 70 + bob
    if kind == 2:
        shade_blob(d, (28, 32 + bob, 100, 96 + bob), body, mix(body, (255, 255, 255), 0.4), dark)
        wing = 10 if frame % 2 == 0 else -8
        d.polygon([(18, 64 + bob), (40, 50 + bob + wing), (40, 78 + bob)], fill=rgba(mix(body, (255, 255, 255), 0.2)))
        d.polygon([(110, 64 + bob), (88, 50 + bob + wing), (88, 78 + bob)], fill=rgba(mix(body, (255, 255, 255), 0.2)))
    elif kind == 5:
        shade_blob(d, (16, 28 + bob, 112, 112 + bob), body, mix(body, (255, 180, 80), 0.25), dark)
        d.polygon([(32, 36 + bob), (48, 10 + bob), (60, 36 + bob)], fill=rgba((226, 194, 72)))
        d.polygon([(68, 36 + bob), (84, 10 + bob), (100, 36 + bob)], fill=rgba((226, 194, 72)))
    else:
        shade_blob(d, (28, 36 + bob, 100, 104 + bob), body, mix(body, (255, 255, 255), 0.3), dark)
        step = 8 if frame % 2 == 0 else -6
        d.rounded_rectangle((40, 96 + bob, 54, 118 + bob + step), radius=4, fill=rgba(dark))
        d.rounded_rectangle((74, 96 + bob, 88, 118 + bob - step), radius=4, fill=rgba(dark))
    d.ellipse((48, cy - 18, 60, cy - 6), fill=(18, 14, 14, 255))
    d.ellipse((70, cy - 18, 82, cy - 6), fill=(18, 14, 14, 255))
    d.ellipse((51, cy - 16, 55, cy - 12), fill=(240, 240, 240, 220))
    if kind == 4:
        d.ellipse((56, 24 + bob, 72, 40 + bob), fill=(180, 255, 210, 230))
    if kind == 3:
        d.polygon([(64, 18 + bob), (76, 42 + bob), (52, 42 + bob)], fill=rgba((242, 204, 82)))
    return drop_shadow(img, 4, 7, 5, 100)


def shot_sprite(kind):
    img = new_cell()
    d = ImageDraw.Draw(img)
    colors = [(242, 222, 92), (78, 78, 84), (142, 222, 246), (232, 82, 62)]
    c = colors[kind]
    if kind == 1:
        shade_blob(d, (36, 36, 92, 92), c, (150, 150, 156), (28, 28, 32))
    elif kind == 3:
        d.polygon([(16, 64), (100, 52), (116, 64), (100, 76)], fill=rgba(c))
    else:
        shade_blob(d, (40, 40, 88, 88), c, mix(c, (255, 255, 255), 0.5), mix(c, (0, 0, 0), 0.3))
    return img


def fx_sprite(kind):
    img = new_cell()
    d = ImageDraw.Draw(img)
    if kind == 0:
        d.ellipse((36, 36, 92, 92), fill=(255, 230, 120, 180))
        d.ellipse((48, 48, 80, 80), fill=(255, 255, 220, 230))
    elif kind == 1:
        d.ellipse((16, 16, 112, 112), fill=(255, 140, 40, 90))
        d.ellipse((32, 32, 96, 96), fill=(255, 200, 80, 160))
        d.ellipse((48, 48, 80, 80), fill=(255, 250, 220, 230))
    elif kind == 2:
        d.ellipse((24, 24, 104, 104), outline=(160, 230, 255, 210), width=5)
        d.arc((32, 32, 96, 96), 20, 220, fill=(220, 250, 255, 230), width=4)
    elif kind == 3:
        d.ellipse((32, 32, 96, 96), fill=(80, 220, 160, 100))
        d.polygon([(64, 28), (72, 60), (64, 56), (56, 60)], fill=(180, 255, 210, 230))
    elif kind == 4:  # muzzle
        d.polygon([(20, 64), (70, 40), (108, 64), (70, 88)], fill=(255, 230, 120, 220))
        d.ellipse((78, 50, 112, 78), fill=(255, 255, 230, 240))
    elif kind == 5:  # shadow
        d.ellipse((28, 48, 100, 84), fill=(0, 0, 0, 90))
    else:  # burst
        for i in range(8):
            a = i * math.pi / 4
            x = 64 + math.cos(a) * 36
            y = 64 + math.sin(a) * 36
            d.ellipse((x - 8, y - 8, x + 8, y + 8), fill=(255, 180, 70, 200))
        d.ellipse((44, 44, 84, 84), fill=(255, 240, 180, 230))
    return img


def paste(atlas, img, index):
    r, c = divmod(index, COLS)
    atlas.paste(img, (c * CELL, r * CELL), img)


def make_atlas():
    rng = random.Random(21)
    atlas = Image.new("RGBA", (COLS * CELL, ROWS * CELL), (0, 0, 0, 0))
    sprites = {}
    for b in range(3):
        base = b * 32
        sprites[base + 0] = tile_ground(b, 0, rng)
        sprites[base + 1] = tile_ground(b, 1, rng)
        sprites[base + 2] = tile_ground(b, 2, rng)
        sprites[base + 3] = tile_path(b, rng, 0)
        sprites[base + 4] = tile_water(b, rng)
        sprites[base + 5] = tile_rock(b, rng)
        sprites[base + 6] = tile_spawn(b, rng)
        sprites[base + 7] = tile_exit(b, rng)
        sprites[base + 8] = tile_decor(b, rng, 0)
        sprites[base + 9] = tile_decor(b, rng, 1)
        sprites[base + 10] = tile_decor(b, rng, 2)
        for m in range(16):
            sprites[base + 16 + m] = tile_path(b, rng, m)
    for k in range(5):
        for t in range(3):
            sprites[96 + k * 6 + t] = tower_base(k, t, rng)
            sprites[96 + k * 6 + 3 + t] = tower_turret(k, t, rng)
    for k in range(6):
        for f in range(6):
            sprites[128 + k * 6 + f] = enemy_frame(k, f, rng)
    for k in range(4):
        sprites[164 + k] = shot_sprite(k)
    for k in range(7):
        sprites[168 + k] = fx_sprite(k)
    for i, spr in sprites.items():
        paste(atlas, spr, i)
    atlas.save(os.path.join(OUT, "atlas.png"), "PNG")
    atlas.save(os.path.join(OUT, "atlas.webp"), "WEBP", quality=92, method=6)
    return atlas


def make_logo():
    img = Image.new("RGBA", (768, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((8, 8, 760, 248), radius=28, fill=(18, 48, 40, 230))
    # path
    d.line([(60, 170), (180, 170), (180, 80), (340, 80), (340, 180), (520, 180)], fill=(176, 132, 74, 255), width=28)
    # tower
    d.rectangle((400, 90, 470, 190), fill=(214, 176, 82, 255))
    d.polygon([(380, 96), (435, 36), (490, 96)], fill=(236, 214, 130, 255))
    d.ellipse((418, 18, 452, 52), fill=(240, 90, 50, 255))
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 92)
    except Exception:
        font = ImageFont.load_default()
    d.text((540, 78), "TD", fill=(236, 244, 238, 255), font=font)
    img.save(os.path.join(OUT, "logo.png"))


def make_thumbs():
    colors = [((62, 124, 58), (168, 128, 74)), ((196, 154, 86), (150, 108, 62)), ((214, 226, 234), (156, 168, 178))]
    paths = [
        [(0, 90), (60, 90), (60, 30), (140, 30), (140, 150), (240, 150), (240, 70), (319, 70)],
        [(0, 30), (280, 30), (280, 70), (40, 70), (40, 110), (280, 110), (280, 150), (20, 150), (20, 180), (319, 180)],
        [(0, 170), (40, 170), (40, 40), (120, 40), (120, 130), (200, 130), (200, 30), (260, 30), (260, 170), (319, 170)],
    ]
    for i, ((g, p), path) in enumerate(zip(colors, paths)):
        img = Image.new("RGB", (320, 200), g)
        d = ImageDraw.Draw(img)
        d.line(path, fill=p, width=28)
        img.save(os.path.join(OUT, f"map-{i}.png"))


def icon_image(size, maskable=False):
    img = Image.new("RGBA", (size, size), (18, 42, 36, 255))
    d = ImageDraw.Draw(img)
    pad = int(size * (0.18 if maskable else 0.08))
    d.rounded_rectangle((pad, pad, size - pad, size - pad), radius=size // 8, fill=(34, 92, 70, 255))
    path = [
        (pad + size * 0.12, size * 0.62),
        (size * 0.38, size * 0.62),
        (size * 0.38, size * 0.34),
        (size * 0.70, size * 0.34),
        (size * 0.70, size * 0.70),
        (size - pad - size * 0.08, size * 0.70),
    ]
    d.line(path, fill=(176, 132, 74, 255), width=max(8, size // 12))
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
    icon_image(64).save(os.path.join(ROOT, "web", "favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48)])
    icon_image(32).save(os.path.join(ICONS, "favicon-32.png"))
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
    panel.save(os.path.join(OUT, "panel.png"))
    btn = Image.new("RGBA", (128, 48), (0, 0, 0, 0))
    bd = ImageDraw.Draw(btn)
    bd.rounded_rectangle((0, 0, 127, 47), radius=10, fill=(46, 110, 82, 255))
    bd.rounded_rectangle((2, 2, 125, 28), radius=8, fill=(70, 150, 112, 90))
    btn.save(os.path.join(OUT, "button.png"))


def main():
    make_atlas()
    make_thumbs()
    save_ui()
    # The v2 logo and icons are chroma-keyed from the incoming art and committed.
    # Regenerating them would replace that painted logo with the old procedural mark.
    if not os.path.exists(os.path.join(ROOT, "web", "ui", "logo.png")):
        make_logo()
        save_icons()
    print("wrote atlas and thumbs")


if __name__ == "__main__":
    main()
