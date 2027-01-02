"""Pine for the diorama."""
from kit import *
from kit.scenery import *


def build():
    m = Model("dio_pine", unit=2.2, tex=1024, static=True, ao_reach=0.15)
    conifer(m, H=2.2, R=0.70, z0=0.3, seed=4, droop=0.42, wide=1.02, thick=0.6, lift=0.12, trunk=0.11,
            contrast=2.2, tone=0.02, overlap=0.9, soft=0.3, jit=1.2, detail=(0.38, 0.21))
    return m
