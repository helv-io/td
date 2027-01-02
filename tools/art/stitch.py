#!/usr/bin/env python3
"""Stitch detail-refined tiles and outpainted surrounds into one map painting.

Each piece is registered against the base painting with ECC, its low
frequencies are pulled back to the base so seams vanish, and overlaps are
feathered. Dev-only tool: needs numpy, opencv and pillow.
"""
import json, sys
import cv2
import numpy as np


def load(p):
    return cv2.cvtColor(cv2.imread(p, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0


def save(p, a):
    cv2.imwrite(p, cv2.cvtColor((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), cv2.COLOR_RGB2BGR))


def register(ref, img, mask=None):
    """Warp img onto ref with an affine ECC fit."""
    g1 = cv2.GaussianBlur(cv2.cvtColor(ref, cv2.COLOR_RGB2GRAY), (0, 0), 3)
    g2 = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY), (0, 0), 3)
    m = np.eye(2, 3, dtype=np.float32)
    try:
        _, m = cv2.findTransformECC(g1, g2, m, cv2.MOTION_AFFINE,
                                    (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 200, 1e-6), mask, 5)
    except cv2.error as e:
        print("ecc failed", e)
    print("affine", np.round(m, 4).tolist())
    return cv2.warpAffine(img, m, (ref.shape[1], ref.shape[0]), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                          borderMode=cv2.BORDER_REFLECT)


def lowfix(ref, img, sigma):
    return img + cv2.GaussianBlur(ref, (0, 0), sigma) - cv2.GaussianBlur(img, (0, 0), sigma)


def ramp(n, a, b):
    w = np.ones(n, np.float32)
    if a: w[:a] = np.linspace(0, 1, a)
    if b: w[n - b:] = np.linspace(1, 0, b)
    return w * w * (3 - 2 * w)


def main(cfg_path):
    cfg = json.load(open(cfg_path))
    s = cfg["scale"]
    base = load(cfg["base"])
    H, W = base.shape[:2]
    big = cv2.resize(base, (W * s, H * s), interpolation=cv2.INTER_LANCZOS4)
    acc = np.zeros_like(big); wacc = np.zeros(big.shape[:2], np.float32)
    for t in cfg["tiles"]:
        x, y, w, h = [v * s for v in t["box"]]
        ref = big[y:y + h, x:x + w]
        img = cv2.resize(load(t["file"]), (w, h), interpolation=cv2.INTER_CUBIC)
        img = lowfix(ref, register(ref, img), cfg.get("sigma", 10) * s)
        f = cfg.get("feather", 80) * s
        wx = ramp(w, f if x > 0 else 0, f if x + w < W * s else 0)
        wy = ramp(h, f if y > 0 else 0, f if y + h < H * s else 0)
        wt = np.outer(wy, wx) + 1e-4
        acc[y:y + h, x:x + w] += img * wt[..., None]; wacc[y:y + h, x:x + w] += wt
    core = np.where(wacc[..., None] > 0, acc / np.maximum(wacc, 1e-6)[..., None], big)

    top, bot = cfg.get("top", 0) * s, cfg.get("bottom", 0) * s
    out = np.zeros((H * s + top + bot, W * s, 3), np.float32)
    out[top:top + H * s] = core
    for e in cfg.get("ext", []):
        oy = e["y"] * s + top
        img = cv2.resize(load(e["file"]), (W * s, H * s), interpolation=cv2.INTER_CUBIC)
        y0, y1 = max(oy, top), min(oy + H * s, top + H * s)
        ref = img.copy(); ref[y0 - oy:y1 - oy] = big[y0 - top:y1 - top]
        mask = np.zeros(img.shape[:2], np.uint8); mask[y0 - oy + 8:y1 - oy - 8, 8:-8] = 255
        img = register(ref, img, mask)
        # carry the colour offset measured in the overlap outward
        diff = cv2.GaussianBlur(ref[y0 - oy:y1 - oy] - img[y0 - oy:y1 - oy], (0, 0), 20 * s)
        edge = diff[30 * s] if oy < top else diff[-30 * s]
        edge = cv2.GaussianBlur(edge[None], (0, 0), sigmaX=60 * s, sigmaY=0.1)[0]
        full = np.repeat(edge[None], H * s, 0)
        full[y0 - oy:y1 - oy] = diff
        full = cv2.GaussianBlur(full, (0, 0), 15 * s)
        img = img + full
        f = e.get("feather", 60) * s
        if oy < top:
            out[oy:top] = img[:top - oy]
            w = ramp(f, 0, f)[:, None, None]
            out[top:top + f] = out[top:top + f] * (1 - w) + img[top - oy:top - oy + f] * w
        else:
            end = top + H * s
            out[end:oy + H * s] = img[end - oy:]
            w = ramp(f, f, 0)[:, None, None]
            out[end - f:end] = out[end - f:end] * (1 - w) + img[end - f - oy:end - oy] * w
    for p in cfg.get("patches", []):
        # a repainted strip blended over a seam; rows are in core coordinates
        oy = p["y"] * s + top
        ref = out[oy:oy + H * s].copy()
        img = cv2.resize(load(p["file"]), (W * s, H * s), interpolation=cv2.INTER_CUBIC)
        img = register(ref, img)
        img = img + cv2.GaussianBlur(ref - img, (0, 0), p.get("sigma", 60) * s)
        a, b, c, d = [(v - p["y"]) * s for v in p["rows"]]
        yy = np.arange(H * s, dtype=np.float32)
        w = np.clip((yy - a) / (b - a), 0, 1) * np.clip((d - yy) / (d - c), 0, 1)
        w = np.repeat((w * w * (3 - 2 * w))[:, None], W * s, 1)
        for x0, x1, lim in p.get("keep", []):
            k = np.zeros_like(w)
            k[(lim - p["y"]) * s:, x0 * s:x1 * s] = 1
            w = w * (1 - cv2.GaussianBlur(k, (0, 0), 8 * s))
        out[oy:oy + H * s] = ref * (1 - w[..., None]) + img * w[..., None]
    save(cfg["out"], out)


if __name__ == "__main__":
    main(sys.argv[1])
