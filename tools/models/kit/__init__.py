"""Toolkit for building rigged creatures. See tools/models/build.py."""
import math
import numpy as np
from .geo import *  # noqa
from .paint import Mat, rgb, mix, noise, fbm, cells, Texel  # noqa
from .model import Model, Pose, ease, seg, lin, snap, fall, bump, wave, bounce, keys, blend, other  # noqa
