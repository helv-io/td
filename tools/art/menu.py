#!/usr/bin/env python3
"""Prepare the painted art of the campaign menus.

usage: menu.py src_dir cut_dir web_dir

src_dir holds the generated paintings and cut_dir the sprites cut from them
with cutout.py. Writes web/assets/v3/realm/ and web/ui/v3/camp/.
Dev-only tool: needs numpy and pillow.
"""
import glob, os, sys
import numpy as np
from PIL import Image

PAINTINGS = {  # source: (name, width, quality)
    "mode-campaign": ("mode-campaign", 720, 84), "mode-run": ("mode-run", 720, 84),
    "armory-bg": ("armory", 1280, 80), "reveal-bg": ("reveal", 1280, 82), "legend-art": ("legend", 1280, 84),
}
SMALL = {"star", "renown", "lock", "heroic", "iron", "crown", "back", "gear", "armory", "boss", "dice", "map", "laurel", "shield"}
SKIP = {"horn", "walls", "spoils", "sign"}


def fit(im, side):
    im = im.copy()
    im.thumbnail((side, side), Image.LANCZOS)
    return im


def main(src, cut, web):
    realm, ui = os.path.join(web, "assets/v3/realm"), os.path.join(web, "ui/v3/camp")
    os.makedirs(realm, exist_ok=True); os.makedirs(ui, exist_ok=True)
    for s, (name, w, q) in PAINTINGS.items():
        im = Image.open(f"{src}/{s}.jpg").convert("RGB")
        if im.width > w: im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
        im.save(f"{realm}/{name}.webp", quality=q, method=6)
    world = Image.open(f"{src}/world.png").convert("RGB")
    world.save(f"{realm}/world.webp", quality=82, method=6)

    for f in sorted(glob.glob(f"{cut}/ic/*.webp")):
        k = os.path.basename(f)[:-5]
        if k in SKIP: continue
        im = Image.open(f).convert("RGBA")
        fit(im, 128 if k in SMALL else 256).save(f"{ui}/{k}.webp", quality=88, method=6)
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
