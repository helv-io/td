#!/usr/bin/env python3
"""Fill the music slots of the game.

usage: import_music.py [source_dir]

source_dir holds one file per cue, named after it: menu, realm, armory,
greenvale, ironridge, frostmere, run, boss, legendary, victory, defeat,
unlock. Each may come as .ogg and .m4a, or in any format ffmpeg reads. Loops
should already loop seamlessly. Cues left out keep what they had.

Files are copied to web/assets/audio/music/ untouched when they are already
Opus or AAC at a sensible size. Loudness that strays from the target is made
up at playback. web/assets/audio/music/music.json lists what is installed,
and v2 tracks that no cue falls back on any more are removed.

Without source_dir the manifest is rebuilt from the files in place.
Needs ffmpeg and ffprobe.
"""
import hashlib, json, os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AUDIO = os.path.join(ROOT, "web", "assets", "audio")
MUSIC, OLD = os.path.join(AUDIO, "music"), os.path.join(AUDIO, "fallback")
MANIFEST = os.path.join(MUSIC, "music.json")
CODEC = {"ogg": "opus", "m4a": "aac"}
ENCODE = {"ogg": ["-c:a", "libopus", "-b:a", "112k", "-vbr", "on"], "m4a": ["-c:a", "aac", "-b:a", "144k", "-movflags", "+faststart"]}
MAX_KBPS = {"ogg": 160, "m4a": 200}
SOURCES = ("ogg", "opus", "m4a", "aac", "flac", "wav", "mp3")


def cues():
    """The cue table of web/sound3.js: {name: (once, kin, old)}."""
    src = open(os.path.join(ROOT, "web", "sound3.js"), encoding="utf-8").read()
    table = src[src.index("export const CUES"):]
    table = table[:table.index("};")]
    out = {}
    for name, body in re.findall(r"^\s*(\w+): \{(.*)\},?$", table, re.M):
        kin = re.search(r"kin: \[(.*?)\]", body)
        old = re.search(r'old: "(\w+)"', body)
        out[name] = ("once: true" in body, re.findall(r'"(\w+)"', kin.group(1)) if kin else [], old.group(1) if old else None)
    return out


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_name:format=duration,bit_rate", "-of", "json", path], capture_output=True, text=True)
    try:
        d = json.loads(r.stdout)
        return d["streams"][0]["codec_name"], float(d["format"]["duration"]), int(d["format"].get("bit_rate", 0)) / 1000
    except (KeyError, IndexError, ValueError):
        sys.exit(f"{path}: not an audio file")


def loudness(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True)
    found = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    return float(found[-1]) if found else -70.0


def entry(base, once):
    path = base + ".ogg" if os.path.exists(base + ".ogg") else base + ".m4a"
    _, length, _ = probe(path)
    lufs = loudness(path)
    off = (-14.0 if once else -16.0) - lufs
    gain = 1.0 if abs(off) < 1.0 else round(min(1.6, max(0.3, 10 ** (off / 20))), 3)
    h = hashlib.sha1()
    for ext in CODEC:
        if os.path.exists(f"{base}.{ext}"):
            h.update(open(f"{base}.{ext}", "rb").read())
    print(f"  {os.path.relpath(base, AUDIO):24} {length:6.1f} s {lufs:6.1f} LUFS" + (f"  gain {gain}" if gain != 1 else ""))
    return {"len": round(length, 4), "gain": gain, "v": h.hexdigest()[:8]}


def install(name, src, once):
    have = {e: os.path.join(src, f"{name}.{e}") for e in SOURCES if os.path.isfile(os.path.join(src, f"{name}.{e}"))}
    if not have:
        return False
    best = next(have[e] for e in ("flac", "wav", "m4a", "ogg", "opus", "aac", "mp3") if e in have)
    _, length, _ = probe(best)
    if length < (1 if once else 10):
        sys.exit(f"{best}: only {length:.1f} s long")
    if length > (30 if once else 400):
        print(f"  warning: {name} is {length:.0f} s long")
    for ext, codec in CODEC.items():
        out = os.path.join(MUSIC, f"{name}.{ext}")
        given = have.get(ext)
        if given:
            c, _, kbps = probe(given)
            if c == codec and kbps <= MAX_KBPS[ext]:
                shutil.copyfile(given, out)
                continue
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", given or best, "-vn", "-map_metadata", "-1", "-ar", "48000", "-ac", "2", *ENCODE[ext], out], check=True)
    return True


def main():
    table = cues()
    os.makedirs(MUSIC, exist_ok=True)
    if len(sys.argv) > 1:
        src = sys.argv[1]
        if not os.path.isdir(src):
            sys.exit(f"{src} is not a directory")
        for f in sorted(os.listdir(src)):
            stem, _, ext = f.rpartition(".")
            if ext.lower() in SOURCES and stem not in table:
                print(f"  skipped {f}: no cue of that name")
        got = [n for n, (once, _, _) in table.items() if install(n, src, once)]
        if not got:
            sys.exit(f"no music found in {src}")
    known = json.load(open(MANIFEST)) if os.path.exists(MANIFEST) else {}
    man = {"cues": {}, "old": {}}
    for n, (once, _, _) in table.items():
        if os.path.exists(os.path.join(MUSIC, n + ".ogg")):
            man["cues"][n] = entry(os.path.join(MUSIC, n), once)
    need = {}
    for n, (once, kin, old) in table.items():
        if n in man["cues"]:
            continue
        lent = next((k for k in kin if k in man["cues"]), None)
        print(f"  {n} has no file: " + (f"borrows {lent}" if lent else f"falls back on v2 {old}" if old else "plays a sound effect"))
        if old and not lent:
            need[old] = once
    for old, once in need.items():
        base = os.path.join(OLD, old)
        if os.path.exists(base + ".ogg"):
            man["old"][old] = known.get("old", {}).get(old) or entry(base, once)
    if os.path.isdir(OLD):
        for f in os.listdir(OLD):
            if f.split(".")[0] not in man["old"]:
                os.remove(os.path.join(OLD, f))
        if not os.listdir(OLD):
            os.rmdir(OLD)
    with open(MANIFEST, "w") as f:
        json.dump(man, f, indent=1)
        f.write("\n")
    print(f"{len(man['cues'])} of {len(table)} cues installed")


if __name__ == "__main__":
    main()
