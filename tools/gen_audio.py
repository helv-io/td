#!/usr/bin/env python3
"""Layered original SFX and menu/battle loops. CC0."""
from __future__ import annotations

import math
import os
import struct
import subprocess
import wave

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "web", "assets", "audio")
os.makedirs(OUT, exist_ok=True)
SR = 22050


def write_wav(path, samples):
    with wave.open(path, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        frames = b"".join(struct.pack("<h", max(-32767, min(32767, int(s * 32767)))) for s in samples)
        w.writeframes(frames)


def env(i, n, a=0.01, r=0.08):
    t = i / SR
    dur = n / SR
    if t < a:
        return t / max(a, 1e-6)
    if t > dur - r:
        return max(0.0, (dur - t) / max(r, 1e-6))
    return 1.0


def tone(freq, dur, vol=0.4, kind="sine", slide=0.0):
    n = int(SR * dur)
    out = []
    for i in range(n):
        t = i / SR
        f = max(20.0, freq + slide * t)
        ph = 2 * math.pi * f * t
        if kind == "square":
            v = 1.0 if math.sin(ph) >= 0 else -1.0
        elif kind == "saw":
            v = 2.0 * ((f * t) % 1.0) - 1.0
        elif kind == "noise":
            v = ((i * 1103515245 + 12345) % 32768) / 16384.0 - 1.0
        elif kind == "tri":
            v = 2.0 * abs(2.0 * ((f * t) % 1.0) - 1.0) - 1.0
        else:
            v = math.sin(ph)
        out.append(v * vol * env(i, n))
    return out


def mix_at(buf, samples, at):
    start = int(at * SR)
    if start + len(samples) > len(buf):
        buf.extend([0.0] * (start + len(samples) - len(buf)))
    for i, s in enumerate(samples):
        buf[start + i] += s


def to_ogg(wav_path, ogg_path, bitrate="72k"):
    subprocess.check_call(
        ["ffmpeg", "-y", "-i", wav_path, "-c:a", "libopus", "-b:a", bitrate, ogg_path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    os.remove(wav_path)


def layer(*parts):
    buf = []
    for at, samples in parts:
        mix_at(buf, samples, at)
    return buf


def sfx():
    if os.path.exists(os.path.join(OUT, "bolt_1.ogg")):
        print("keeping layered sfx variants")
        return
    specs = {
        "click": layer((0, tone(920, 0.05, 0.22, "square")), (0.01, tone(1400, 0.04, 0.1, "sine"))),
        "place": layer((0, tone(280, 0.1, 0.28, "sine", 160)), (0.04, tone(520, 0.08, 0.16, "tri"))),
        "upgrade": layer((0, tone(420, 0.12, 0.26, "sine", 280)), (0.08, tone(760, 0.12, 0.18, "sine"))),
        "sell": layer((0, tone(520, 0.12, 0.24, "saw", -240)), (0.05, tone(180, 0.1, 0.16, "noise"))),
        "wave": layer((0, tone(196, 0.16, 0.26, "square")), (0.12, tone(247, 0.16, 0.22, "square")), (0.24, tone(330, 0.2, 0.24, "square"))),
        "leak": layer((0, tone(140, 0.28, 0.34, "saw", -50)), (0.04, tone(90, 0.22, 0.2, "noise"))),
        "death": layer((0, tone(240, 0.12, 0.22, "noise")), (0.03, tone(160, 0.14, 0.18, "saw", -80))),
        "win": layer((0, tone(523, 0.18, 0.22)), (0.12, tone(659, 0.18, 0.22)), (0.24, tone(784, 0.18, 0.22)), (0.36, tone(1046, 0.28, 0.24))),
        "lose": layer((0, tone(392, 0.2, 0.24, "saw")), (0.14, tone(330, 0.2, 0.24, "saw")), (0.28, tone(262, 0.22, 0.24, "saw")), (0.42, tone(196, 0.3, 0.26, "saw"))),
        "bolt": layer((0, tone(880, 0.05, 0.18, "square")), (0.01, tone(1320, 0.04, 0.1)), (0.0, tone(220, 0.04, 0.08, "noise"))),
        "mortar": layer((0, tone(80, 0.14, 0.32, "noise")), (0.02, tone(60, 0.16, 0.22, "sine", -20))),
        "frost": layer((0, tone(980, 0.1, 0.18, "sine", -220)), (0.03, tone(1400, 0.08, 0.1, "tri"))),
        "lance": layer((0, tone(180, 0.08, 0.24, "saw", 420)), (0.02, tone(90, 0.08, 0.12, "noise"))),
        "hit": layer((0, tone(300, 0.04, 0.16, "noise")), (0.0, tone(180, 0.05, 0.1, "square"))),
        "boom": layer((0, tone(70, 0.2, 0.38, "noise")), (0.02, tone(48, 0.22, 0.22, "sine", -10))),
        "invalid": layer((0, tone(160, 0.09, 0.24, "square", -40)), (0.04, tone(120, 0.08, 0.12, "saw"))),
    }
    for name, samples in specs.items():
        wav = os.path.join(OUT, f"{name}.wav")
        write_wav(wav, samples)
        to_ogg(wav, os.path.join(OUT, f"{name}.ogg"))


def main():
    sfx()
    for stale in ("menu.ogg", "battle.ogg", "music.ogg"):
        path = os.path.join(OUT, stale)
        if os.path.exists(path):
            os.remove(path)
    print("wrote layered audio")


if __name__ == "__main__":
    main()
