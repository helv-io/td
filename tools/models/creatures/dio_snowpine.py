"""Snow laden pine for the diorama."""
from kit import *
from kit.scenery import *


def build():
    m = Model("dio_snowpine", unit=2.2, tex=1024, static=True, ao_reach=0.12)
    conifer(m, H=2.2, R=0.68, z0=0.24, seed=7, pal=FROSTLEAF, snow=0.6, thick=0.85, soft=0.25, lift=0.03,
            full=0.6, wide=1.05, per=(8, 5), tone=0.05, droop=0.55, detail=(0.38, 0.2))
    return m
