"""A cluster of mossy boulders for the diorama."""
from kit import *
from kit.scenery import *


def build():
    m = Model("dio_rocks", unit=0.8, tex=1024, static=True, ao_reach=0.25)
    stones = [
        Boulder((-0.08, -0.10, 0.25), (0.34, 0.30, 0.40), 3, yaw=20, tilt=(0, -8), cracks=5),
        Boulder((0.27, 0.02, 0.15), (0.25, 0.23, 0.26), 5, yaw=70, tilt=(5, 12), cracks=3),
        Boulder((-0.31, 0.14, 0.12), (0.23, 0.21, 0.22), 8, yaw=130, tilt=(8, -10), cracks=3),
        Boulder((0.04, 0.28, 0.07), (0.18, 0.15, 0.15), 11, yaw=40, cracks=2),
        Boulder((-0.12, -0.37, 0.08), (0.19, 0.16, 0.16), 14, yaw=200, cracks=1),
        Boulder((0.27, 0.30, 0.03), (0.08, 0.07, 0.07), 17, yaw=10, cuts=7, cracks=0, soft=0.015),
        Boulder((-0.46, -0.10, 0.03), (0.09, 0.08, 0.08), 19, yaw=80, cuts=7, cracks=0, soft=0.015),
        Boulder((0.24, -0.30, 0.04), (0.11, 0.09, 0.09), 23, yaw=150, cuts=8, cracks=0, soft=0.015),
    ]
    S = m.sculpt(k=0.01, tris=1440, res=0.009, name="rocks")
    mat_ = painted(rock_painter(stones, moss=0.56, seed=2), gloss=0.06)
    ground = plane((0, 0, -0.03), (0, 0, -1))
    for b in stones:
        S.add(b.shape.clip(ground), "root", mat_)
    S.rough(lambda P: (fbm(P, 9, 2, 4) - 0.5) * 0.02)
    return m
