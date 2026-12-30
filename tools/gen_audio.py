#!/usr/bin/env python3
"""Self-generated SFX and looping music for td. CC0 / original."""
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
        return t / a
    if t > dur - r:
        return max(0.0, (dur - t) / r)
    return 1.0


def tone(freq, dur, vol=0.4, kind="sine", slide=0.0):
    n = int(SR * dur)
    out = []
    for i in range(n):
        t = i / SR
        f = freq + slide * t
        ph = 2 * math.pi * f * t
        if kind == "square":
            v = 1.0 if math.sin(ph) >= 0 else -1.0
        elif kind == "saw":
            v = 2.0 * ((f * t) % 1.0) - 1.0
        elif kind == "noise":
            v = ((i * 1103515245 + 12345) % 32768) / 16384.0 - 1.0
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


def to_ogg(wav_path, ogg_path):
    subprocess.check_call(
        ["ffmpeg", "-y", "-i", wav_path, "-c:a", "libopus", "-b:a", "64k", ogg_path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    os.remove(wav_path)


def sfx():
    specs = {
        "click": tone(880, 0.06, 0.25, "square"),
        "place": tone(320, 0.12, 0.35, "sine", 180),
        "upgrade": tone(420, 0.18, 0.32, "sine", 360),
        "sell": tone(500, 0.14, 0.3, "saw", -220),
        "wave": tone(180, 0.28, 0.35, "square", 80),
        "leak": tone(140, 0.3, 0.4, "saw", -60),
        "death": tone(260, 0.16, 0.3, "noise"),
        "win": tone(523, 0.5, 0.3, "sine", 200),
        "lose": tone(220, 0.55, 0.35, "saw", -120),
        "bolt": tone(740, 0.07, 0.22, "square"),
        "mortar": tone(90, 0.16, 0.4, "noise"),
        "frost": tone(980, 0.12, 0.22, "sine", -200),
        "lance": tone(180, 0.1, 0.28, "saw", 400),
        "hit": tone(300, 0.05, 0.2, "noise"),
        "boom": tone(70, 0.22, 0.45, "noise"),
        "invalid": tone(160, 0.1, 0.28, "square", -40),
    }
    # richer layered shots
    bolt = []
    mix_at(bolt, tone(880, 0.05, 0.2, "square"), 0)
    mix_at(bolt, tone(1320, 0.04, 0.12, "sine"), 0.01)
    specs["bolt"] = bolt
    wave = []
    mix_at(wave, tone(196, 0.18, 0.28, "square"), 0)
    mix_at(wave, tone(247, 0.18, 0.24, "square"), 0.12)
    mix_at(wave, tone(330, 0.22, 0.26, "square"), 0.24)
    specs["wave"] = wave
    win = []
    for i, f in enumerate([523, 659, 784, 1046]):
        mix_at(win, tone(f, 0.22, 0.25, "sine"), i * 0.12)
    specs["win"] = win
    lose = []
    for i, f in enumerate([392, 330, 262, 196]):
        mix_at(lose, tone(f, 0.24, 0.28, "saw"), i * 0.14)
    specs["lose"] = lose

    for name, samples in specs.items():
        wav = os.path.join(OUT, f"{name}.wav")
        ogg = os.path.join(OUT, f"{name}.ogg")
        write_wav(wav, samples)
        to_ogg(wav, ogg)


def music():
    dur = 16.0
    n = int(SR * dur)
    buf = [0.0] * n
    # bass
    bass_notes = [110, 110, 146, 130, 110, 98, 130, 146]
    for i, f in enumerate(bass_notes * 2):
        mix_at(buf, tone(f, 0.95, 0.16, "sine"), i * 1.0)
    # pad
    for i in range(8):
        mix_at(buf, tone(220 + (i % 3) * 20, 1.9, 0.05, "sine"), i * 2.0)
    # melody
    melody = [440, 494, 523, 494, 440, 392, 440, 523, 587, 523, 494, 440, 392, 440, 494, 440]
    for i, f in enumerate(melody):
        mix_at(buf, tone(f, 0.42, 0.09, "triangle" if False else "sine"), i * 1.0 + 0.05)
    # light pulse
    for i in range(32):
        mix_at(buf, tone(80, 0.08, 0.08, "noise"), i * 0.5)
    # fade loop edges
    fade = int(0.05 * SR)
    for i in range(fade):
        buf[i] *= i / fade
        buf[-1 - i] *= i / fade
    wav = os.path.join(OUT, "music.wav")
    ogg = os.path.join(OUT, "music.ogg")
    write_wav(wav, buf)
    subprocess.check_call(
        ["ffmpeg", "-y", "-i", wav, "-c:a", "libopus", "-b:a", "80k", ogg],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    os.remove(wav)


def main():
    sfx()
    music()
    print("wrote audio")


if __name__ == "__main__":
    main()
