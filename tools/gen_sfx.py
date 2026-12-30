#!/usr/bin/env python3
"""Layer Kenney CC0 samples with synthesized tones into game SFX variants.

Sources, all CC0:
- Kenney RPG Audio, Interface Sounds, Sci-Fi Sounds (OpenGameArt mirrors)
Impact Sounds could not be downloaded here, so impacts are synthesized and
layered with the packs above.
"""
from __future__ import annotations

import math
import os
import random
import struct
import subprocess
import wave
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "web", "assets", "audio")
SRC = "/tmp/sfxsrc"
SR = 44100
random.seed(7)


def extract():
    os.makedirs("/tmp/sfxsrc/unpacked", exist_ok=True)
    for name in ("interface", "rpg", "scifi"):
        zpath = os.path.join(SRC, f"{name}.zip")
        if os.path.exists(zpath):
            with zipfile.ZipFile(zpath) as zf:
                zf.extractall(os.path.join("/tmp/sfxsrc/unpacked", name))


def find(pack, filename):
    root = os.path.join("/tmp/sfxsrc/unpacked", pack)
    for dirpath, _, files in os.walk(root):
        if filename in files:
            return os.path.join(dirpath, filename)
    return None


def write_wav(path, samples):
    with wave.open(path, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        frames = b"".join(struct.pack("<h", max(-32767, min(32767, int(s * 32767)))) for s in samples)
        w.writeframes(frames)


def synth(dur, fn):
    n = int(SR * dur)
    return [fn(i / SR, i, n) for i in range(n)]


def env(t, dur, a=0.005, r=0.08):
    if t < a:
        return t / a
    if t > dur - r:
        return max(0.0, (dur - t) / r)
    return 1.0


def tone(freq, dur, vol=0.3, kind="sine", slide=0.0):
    def fn(t, i, n):
        f = freq + slide * t
        phase = 2 * math.pi * f * t
        if kind == "tri":
            s = 2 * abs(2 * ((f * t) % 1) - 1) - 1
        elif kind == "noise":
            s = random.uniform(-1, 1)
        else:
            s = math.sin(phase)
        return s * vol * env(t, dur)
    return synth(dur, fn)


def mix(base, extra, at=0.0, gain=1.0):
    start = int(at * SR)
    need = start + len(extra)
    if len(base) < need:
        base.extend([0.0] * (need - len(base)))
    for i, s in enumerate(extra):
        base[start + i] += s * gain
    return base


def load_ogg(path):
    wav = path + ".wav"
    subprocess.check_call(["ffmpeg", "-y", "-i", path, "-ac", "1", "-ar", str(SR), wav], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with wave.open(wav, "r") as w:
        frames = w.readframes(w.getnframes())
    os.remove(wav)
    samples = [struct.unpack_from("<h", frames, i)[0] / 32767 for i in range(0, len(frames), 2)]
    return samples


def encode(name, samples):
    peak = max(0.001, max(abs(s) for s in samples))
    samples = [s / peak * 0.89 for s in samples]
    wav = os.path.join(OUT, name + ".wav")
    ogg = os.path.join(OUT, name + ".ogg")
    write_wav(wav, samples)
    subprocess.check_call([
        "ffmpeg", "-y", "-i", wav,
        "-af", "highpass=f=80,lowpass=f=12000,acompressor=threshold=-18dB:ratio=3:attack=5:release=80,loudnorm=I=-18:TP=-2:LRA=7",
        "-c:a", "libopus", "-b:a", "72k", ogg,
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.remove(wav)


def sample(pack, filename, gain=1.0):
    path = find(pack, filename)
    if not path:
        return []
    return [s * gain for s in load_ogg(path)]


def variants(base, count, builder):
    for i in range(count):
        encode(f"{base}_{i+1}", builder(i))
    # keep the legacy filename as the first variant
    subprocess.check_call(["cp", os.path.join(OUT, f"{base}_1.ogg"), os.path.join(OUT, f"{base}.ogg")])


def main():
    extract()
    os.makedirs(OUT, exist_ok=True)

    variants("bolt", 4, lambda i: mix(mix(sample("rpg", f"drawKnife{(i%3)+1}.ogg", 0.9), tone(880 + i * 30, 0.12, 0.18, "tri", -400)), tone(240, 0.08, 0.12, "noise"), 0.02))
    variants("mortar", 3, lambda i: mix(mix(tone(70, 0.28, 0.7, "sine", -30), sample("scifi", f"explosionCrunch_00{i}.ogg", 0.55), 0.02), tone(40, 0.5, 0.25, "sine"), 0.08))
    variants("frost", 3, lambda i: mix(tone(1400 + i * 80, 0.22, 0.22, "sine", 600), tone(2100, 0.18, 0.12, "tri"), 0.04))
    variants("lance", 3, lambda i: mix(tone(180, 0.16, 0.2, "tri", 900), sample("scifi", "forceField_000.ogg", 0.35) or tone(600, 0.2, 0.2, "sine"), 0.05))
    variants("hit", 4, lambda i: mix(tone(160 + i * 20, 0.08, 0.35, "noise"), sample("rpg", "knifeSlice.ogg", 0.45), 0.0))
    variants("death", 3, lambda i: mix(tone(220, 0.22, 0.25, "tri", -140), sample("rpg", f"cloth{(i%4)+1}.ogg", 0.5), 0.03))
    variants("coin", 3, lambda i: mix(sample("rpg", "handleCoins.ogg" if i % 2 == 0 else "handleCoins2.ogg", 0.8), tone(1320, 0.08, 0.12, "sine"), 0.0))
    variants("place", 3, lambda i: mix(sample("rpg", f"bookPlace{(i%3)+1}.ogg", 0.8), tone(90, 0.1, 0.25, "sine"), 0.0))
    variants("upgrade", 3, lambda i: mix(tone(520, 0.18, 0.18, "sine", 400), sample("interface", f"confirmation_00{(i%4)+1}.ogg", 0.55), 0.04))
    variants("sell", 3, lambda i: mix(sample("rpg", "handleCoins2.ogg", 0.75), tone(660, 0.1, 0.1, "tri"), 0.05))
    variants("wave", 3, lambda i: mix(tone(196, 0.35, 0.28, "tri"), tone(294, 0.28, 0.18, "sine"), 0.08))
    variants("click", 4, lambda i: sample("interface", f"click_00{(i%5)+1}.ogg", 0.9) or tone(800, 0.04, 0.2))
    variants("invalid", 3, lambda i: sample("interface", f"error_00{(i%4)+1}.ogg", 0.8) or tone(140, 0.12, 0.3, "tri"))
    variants("leak", 2, lambda i: mix(tone(140, 0.3, 0.35, "tri", -40), sample("interface", "error_004.ogg", 0.4), 0.05))
    variants("boom", 3, lambda i: mix(sample("scifi", f"explosionCrunch_00{i+1}.ogg", 0.8), tone(55, 0.4, 0.3, "sine"), 0.0))
    print("wrote layered sfx variants")


if __name__ == "__main__":
    main()
