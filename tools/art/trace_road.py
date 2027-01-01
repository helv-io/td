#!/usr/bin/env python3
"""Snap a hand-drawn road polyline onto the centre of a painted road.

usage: trace_road.py config.json
config: {"image", "crop": [x,y,w,h], "size": [w,h], "points": [[x,y],...],
         "hold": [[i0,i1],...] (point ranges left untouched, e.g. bridges),
         "spacing": 24, "out": "path.json", "preview": "trace.png"}
Dev-only tool: needs numpy, scipy, opencv.
"""
import json, sys
import cv2
import numpy as np
from scipy.ndimage import map_coordinates, gaussian_filter1d


def spline(p, n=12):
    p = np.vstack([p[0] * 2 - p[1], p, p[-1] * 2 - p[-2]])
    out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1], p[i], p[i + 1], p[i + 2]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t ** 3))
    out.append(p[-2])
    return np.array(out)


def road_mask(im):
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    m = ((r > 140) & (r > g + 15) & (g > b + 25) & (r - b > 65)).astype(np.float32)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7)))
    return cv2.GaussianBlur(m, (0, 0), 4)


def main(cfg_path):
    cfg = json.load(open(cfg_path))
    im = cv2.imread(cfg["image"])
    if "crop" in cfg:
        x, y, w, h = cfg["crop"]; im = im[y:y + h, x:x + w]
    if "size" in cfg:
        im = cv2.resize(im, tuple(cfg["size"]), interpolation=cv2.INTER_AREA)
    m = road_mask(im[..., ::-1].astype(np.float32))
    n = 12
    s = spline(np.array(cfg["points"], float), n)
    free = np.ones(len(s))
    for i0, i1 in cfg.get("hold", []):
        free[i0 * n:i1 * n + 1] = 0
    free = gaussian_filter1d(free, 4)
    reach = cfg.get("reach", 36)
    off = np.linspace(-reach, reach, 2 * reach + 1)
    for _ in range(5):
        t = np.gradient(s, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]
        nrm = np.stack([-t[:, 1], t[:, 0]], 1)
        q = s[:, None, :] + nrm[:, None, :] * off[None, :, None]
        v = map_coordinates(m, [q[..., 1], q[..., 0]], order=1)
        w = v.sum(1)
        c = (v * off).sum(1) / np.maximum(w, 1e-3)
        c[w < 15] = 0
        c = gaussian_filter1d(c * free, 6) * free
        s = s + nrm * c[:, None]
        sm = np.stack([gaussian_filter1d(s[:, k], 3, mode="nearest") for k in (0, 1)], 1)
        s = s + (sm - s) * free[:, None]
    print("road width", float(w[w > 15].mean()))
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(s, axis=0), axis=1))]
    print("length", float(d[-1]))
    u = np.linspace(0, d[-1], int(d[-1] / cfg.get("spacing", 24)) + 1)
    o = np.stack([np.interp(u, d, s[:, 0]), np.interp(u, d, s[:, 1])], 1)
    json.dump(np.round(o).astype(int).tolist(), open(cfg["out"], "w"))
    if "preview" in cfg:
        cv2.polylines(im, [o.astype(np.int32)], False, (0, 0, 255), 2)
        cv2.imwrite(cfg["preview"], im)


if __name__ == "__main__":
    main(sys.argv[1])
