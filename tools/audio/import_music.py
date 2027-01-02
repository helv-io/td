#!/usr/bin/env python3
"""Fill the music slots of the game.

usage: import_music.py [source_dir] [--trim CUE=FROM:TO ...]

source_dir holds one file per cue, named after it: menu, realm, armory,
greenvale, ironridge, frostmere, run, boss, legendary, victory, defeat,
unlock. Each may come as .ogg and .m4a, or in any format ffmpeg reads. Loops
should already loop seamlessly. Cues left out keep what they had.

Files are copied to web/assets/audio/music/ untouched when they are already
Opus or AAC at a sensible size. Loudness that strays from the target is made
up at playback. web/assets/audio/music/music.json lists what is installed,
with the exact length of each loop so that padding added by a decoder is
never played.

--trim plays only part of a stinger, in seconds: --trim unlock=1.15: skips
its opening and --trim defeat=:8.7 ends it early. The files stay whole.
--trim CUE=: clears it.

Without source_dir the manifest is rebuilt from the files in place.
Needs ffmpeg and ffprobe.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MUSIC = os.path.join(ROOT, "web", "assets", "audio", "music")
MANIFEST = os.path.join(MUSIC, "music.json")
CODEC = {"ogg": "opus", "m4a": "aac"}
ENCODE = {"ogg": ["-c:a", "libopus", "-b:a", "128k", "-vbr", "on"], "m4a": ["-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"]}
MAX_KBPS = {"ogg": 200, "m4a": 256}
SOURCES = ("ogg", "opus", "m4a", "aac", "flac", "wav", "mp3")
RATE = 48000


def cues():
    """The cue table of web/sound3.js: {name: once}."""
    src = open(os.path.join(ROOT, "web", "sound3.js"), encoding="utf-8").read()
    table = src[src.index("export const CUES"):]
    table = table[:table.index("};")]
    return {name: "once: true" in body for name, body in re.findall(r"^\s*(\w+): \{(.*)\},?$", table, re.M)}


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_name:format=duration,bit_rate", "-of", "json", path], capture_output=True, text=True)
    try:
        d = json.loads(r.stdout)
        return d["streams"][0]["codec_name"], float(d["format"]["duration"]), int(d["format"].get("bit_rate", 0)) / 1000
    except (KeyError, IndexError, ValueError):
        sys.exit(f"{path}: not an audio file")


def decoded(path):
    """Seconds of audio in a file, counted in samples. The container's own
    figure for Opus includes its pre-skip."""
    n = 0
    with subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", str(RATE), "-"], stdout=subprocess.PIPE) as p:
        while chunk := p.stdout.read(1 << 20):
            n += len(chunk)
    if p.returncode or not n:
        sys.exit(f"{path}: cannot decode")
    return n / 2 / RATE


def loudness(path, start=0, end=0):
    cut = (["-ss", str(start)] if start else []) + (["-to", str(end)] if end else [])
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *cut, "-i", path, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True)
    found = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    return float(found[-1]) if found else -70.0


def entry(name, once, start=0, end=0):
    base = os.path.join(MUSIC, name)
    path = base + ".ogg"
    length = decoded(path)
    lufs = loudness(path, start, end)
    off = (-14.0 if once else -16.0) - lufs
    gain = 1.0 if abs(off) < 1.0 else round(min(1.6, max(0.3, 10 ** (off / 20))), 3)
    h = hashlib.sha1()
    for ext in CODEC:
        h.update(open(f"{base}.{ext}", "rb").read())
    print(f"  {name:10} {length:9.3f} s {lufs:6.1f} LUFS" + (f"  gain {gain}" if gain != 1 else "") + (f"  plays {start or 0} to {end or round(length, 2)}" if start or end else ""))
    out = {"len": round(length, 6), "gain": gain, "v": h.hexdigest()[:8]}
    if start:
        out["from"] = start
    if end:
        out["to"] = end
    return out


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
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", given or best, "-vn", "-map_metadata", "-1", "-ar", str(RATE), "-ac", "2", *ENCODE[ext], out], check=True)
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", nargs="?")
    ap.add_argument("--trim", action="append", default=[], metavar="CUE=FROM:TO")
    a = ap.parse_args()
    table = cues()
    trims = {}
    for t in a.trim:
        m = re.fullmatch(r"(\w+)=([\d.]*):([\d.]*)", t)
        if not m or not table.get(m[1]):
            sys.exit(f"--trim {t}: expected a stinger and two times, as in unlock=1.2:")
        trims[m[1]] = (float(m[2] or 0), float(m[3] or 0))
    os.makedirs(MUSIC, exist_ok=True)
    got = []
    if a.src:
        if not os.path.isdir(a.src):
            sys.exit(f"{a.src} is not a directory")
        for f in sorted(os.listdir(a.src)):
            stem, _, ext = f.rpartition(".")
            if ext.lower() in SOURCES and stem not in table:
                print(f"  skipped {f}: no cue of that name")
        got = [n for n, once in table.items() if install(n, a.src, once)]
        if not got:
            sys.exit(f"no music found in {a.src}")
    known = json.load(open(MANIFEST))["cues"] if os.path.exists(MANIFEST) else {}
    man = {"cues": {}}
    for n, once in table.items():
        if not os.path.exists(os.path.join(MUSIC, n + ".ogg")):
            print(f"  {n} has no file")
            continue
        was = {} if n in got else known.get(n, {})
        man["cues"][n] = entry(n, once, *trims.get(n, (was.get("from", 0), was.get("to", 0))))
    with open(MANIFEST, "w") as f:
        f.write('{\n "cues": {\n' + ",\n".join(f'  "{n}": {json.dumps(e)}' for n, e in man["cues"].items()) + "\n }\n}\n")
    print(f"{len(man['cues'])} of {len(table)} cues installed")


if __name__ == "__main__":
    main()
