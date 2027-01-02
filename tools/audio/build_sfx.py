#!/usr/bin/env python3
"""Build the sound effect bank of the game.

usage: build_sfx.py [--cache DIR] [--out DIR] [--only a,b] [--wav DIR]
                    [--credits FILE] [--verify]

Downloads the CC0 recordings listed in sfx_sources.json into a cache
directory (--cache or $SFX_CACHE, default ~/.cache/td-sfx), layers and
masters every cue defined in sfx_cues_*.py, and writes to
web/assets/audio/fx/:

  sfx.ogg, sfx.m4a   one mono sprite holding every one-shot
  amb.ogg, amb.m4a   one mono sprite holding the ambience loops
  sfx.json           where each clip sits and how it is played; "v" is a
                     short hash of the audio for cache busting

Both sprites carry a single click at 0.1 s so the player can measure
decoder delay. Each loop is stored with half a second of its own end before
it and of its own start after it.

--only renders the named cues and writes nothing but --wav output.
--verify checks an existing bank. --credits writes a markdown table of the
sources used.

Needs numpy, scipy and ffmpeg with libopus and aac. The output is
deterministic for a given set of library versions.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import sfx_dsp as D  # noqa: E402
import sfx_lib as LIB  # noqa: E402
import sfx_cues_ui, sfx_cues_combat, sfx_cues_monsters, sfx_cues_amb, sfx_cues_v31, sfx_cues_v32  # noqa: E402,F401

ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "web", "assets", "audio", "fx")
SOURCES = os.path.join(HERE, "sfx_sources.json")

SYNC = 0.1
LEAD = 0.5      # first clip starts here, clear of the sync search window
GAP = 0.26      # silence between clips
WRAP = 0.5      # loop padding on each side
ENCODE = {
    "sfx": {"ogg": ["-c:a", "libopus", "-b:a", "72k", "-vbr", "constrained", "-application", "audio"],
            "m4a": ["-c:a", "aac", "-b:a", "92k", "-cutoff", "14000", "-movflags", "+faststart"]},
    "amb": {"ogg": ["-c:a", "libopus", "-b:a", "64k", "-vbr", "constrained", "-application", "audio"],
            "m4a": ["-c:a", "aac", "-b:a", "64k", "-cutoff", "12000", "-movflags", "+faststart"]},
}


# ---------- sources ----------
def fetch(url, path):
    if os.path.exists(path):
        return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    err = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (sfx builder)"})
            with urllib.request.urlopen(req, timeout=180) as r, open(path + ".part", "wb") as f:
                while True:
                    b = r.read(1 << 16)
                    if not b:
                        break
                    f.write(b)
            os.replace(path + ".part", path)
            return path
        except OSError as e:
            err = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"cannot download {url}: {err}")


class Sources:
    """sfx_sources.json: {"packs": {id: {...}}, "files": {"pack:name": ...}}.

    A pack with `archive` is a zip whose members are named in `files`. A
    pack with `base` serves each file at base + path. A pack without either
    holds single files, each with its own url, page, author and license."""

    def __init__(self, cache, manifest=SOURCES):
        self.cache = cache
        m = json.load(open(manifest, encoding="utf-8"))
        self.packs, self.files = m["packs"], m["files"]
        for pid, p in self.packs.items():
            for rec in [p] + [f for k, f in self.files.items() if k.startswith(pid + ":") and isinstance(f, dict)]:
                if rec.get("license", p.get("license")) != "CC0 1.0":
                    raise SystemExit(f"{pid}: only CC0 sources are allowed")

    def locate(self, key):
        pid = key.split(":", 1)[0]
        p, f = self.packs[pid], self.files[key]
        if "archive" in p:
            arc = os.path.join(self.cache, pid, os.path.basename(urllib.parse.unquote(p["archive"])))
            return p["archive"], arc, f
        if "base" in p:
            return p["base"] + urllib.parse.quote(f), os.path.join(self.cache, pid, f), None
        return f["url"], os.path.join(self.cache, pid, os.path.basename(f["url"])), None

    def prefetch(self):
        jobs = {}
        for k in self.files:
            url, path, _ = self.locate(k)
            if not os.path.exists(path):
                jobs[path] = url
        if jobs:
            print(f"downloading {len(jobs)} files to {self.cache}")
            with ThreadPoolExecutor(6) as ex:
                list(ex.map(lambda kv: fetch(kv[1], kv[0]), jobs.items()))

    def has(self, key):
        return key in self.files

    def __call__(self, key):
        if key not in self.files:
            raise KeyError(f"{key} is not in sfx_sources.json")
        url, path, member = self.locate(key)
        fetch(url, path)
        if member is None:
            return path
        out = os.path.join(os.path.dirname(path), "x", member)
        if not os.path.exists(out):
            with zipfile.ZipFile(path) as z:
                z.extract(member, os.path.join(os.path.dirname(path), "x"))
        return out

    def credits(self, used):
        rows = ["| Asset | Source with link | Author | License |", "| --- | --- | --- | --- |"]
        for pid, p in self.packs.items():
            keys = sorted(k for k in used if k.split(":", 1)[0] == pid)
            if not keys:
                continue
            if "page" in p:
                rows.append(f"| {p['use']} | [{p['title']}]({p['page']}) | {p['author']} | {p['license']} |")
            else:
                # one row per author, linking every recording
                by = {}
                for k in keys:
                    by.setdefault(self.files[k]["author"], []).append(k)
                for author in sorted(by, key=str.lower):
                    ks = sorted(by[author], key=lambda k: self.files[k]["title"].lower())
                    cues = sorted({c for k in ks for c in used[k] if c})
                    what = ", ".join(cues[:6]) + (f" and {len(cues) - 6} more" if len(cues) > 6 else "")
                    links = ", ".join(f"[{self.files[k]['title']}]({self.files[k]['page']})" for k in ks)
                    rows.append(f"| {what} | {p['title']}: {links} | {author} | {p['license']} |")
        rows.append("| Sub thumps, whooshes, shimmer and other sweetening | Synthesized by `tools/audio/build_sfx.py` | Original to this project | Original to this project |")
        return "\n".join(rows) + "\n"


# ---------- sprites ----------
def click():
    t = np.arange(-24, 25)
    return 0.7 * np.sinc(t / 4) * np.hanning(49)


class Sprite:
    def __init__(self):
        self.parts = [np.zeros(D.n_(LEAD))]
        c = click()
        s = D.n_(SYNC) - len(c) // 2
        self.parts[0][s:s + len(c)] = c
        self.n = D.n_(LEAD)

    def add(self, x):
        at = self.n
        self.parts += [x, np.zeros(D.n_(GAP))]
        self.n += len(x) + D.n_(GAP)
        return [round(at / D.SR, 5), round(len(x) / D.SR, 5)]

    def audio(self):
        return np.concatenate(self.parts)


def encode(x, base, kind):
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "in.wav")
        D.write_wav(wav, x)
        for ext, args in ENCODE[kind].items():
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-map_metadata", "-1", "-fflags", "+bitexact",
                            "-flags:a", "+bitexact", "-ar", str(D.SR), "-ac", "1", *args, f"{base}.{ext}"], check=True)


def encode_cues(x, base, cues):
    """Encode the one-shots. A cue that a codec pushes past -1 dBTP is
    turned down in the sprite and made up for in its playback gain."""
    x = x.copy()
    for _ in range(3):
        encode(x, base, "sfx")
        dec = [D.decode(f"{base}.{ext}") for ext in ENCODE["sfx"]]
        fixed = False
        for c in cues.values():
            spans = [(D.n_(s), D.n_(s + d)) for s, d in c["clips"]]
            tp = max(D.true_peak(y[a:b]) for y in dec for a, b in spans)
            if tp > -1.0:
                g = D.db(-1.5 - tp)
                for a, b in spans:
                    x[a:b] *= g
                c["gain"] = round(min(1.0, c["gain"] / g), 2)
                fixed = True
        if not fixed:
            break
    return x


def quant(x):
    """Whole milliseconds keep the manifest tidy."""
    n = -(-len(x) // 48) * 48
    return np.concatenate([x, np.zeros(n - len(x))])


def verify(out, ref=None):
    man = json.load(open(os.path.join(out, "sfx.json")))
    ok = True
    for kind in ("sfx", "amb"):
        clips = ([c for v in man["cues"].values() for c in v["clips"]] if kind == "sfx"
                 else [v["clip"] for v in man["loops"].values()])
        for ext in ("ogg", "m4a"):
            path = os.path.join(out, f"{kind}.{ext}")
            y = D.decode(path)
            head = np.abs(y[:D.n_(man["sync"] + 0.15)])
            shift = (int(np.argmax(head)) - D.n_(man["sync"])) / D.SR
            tp = D.true_peak(y)
            msg = f"{kind}.{ext}: {os.path.getsize(path) / 1e6:.2f} MB, {len(y) / D.SR:.1f} s, sync shift {shift * 1000:+.2f} ms, true peak {tp:.2f} dBTP"
            bad = abs(shift) > 0.05 or tp > -1.0 or clips[-1][0] + clips[-1][1] > len(y) / D.SR
            if ref and kind in ref:
                r = ref[kind]
                worst = 0
                for s, d in clips[:: max(1, len(clips) // 40)]:
                    a, n = D.n_(s), min(D.n_(d), D.n_(0.5))
                    b = a + D.n_(shift)
                    seg, w = r[a:a + n], y[b - 480:b + n + 480]
                    cc = np.correlate(w, seg, "valid")
                    worst = max(worst, abs(int(np.argmax(cc)) - 480))
                msg += f", worst clip offset {worst / D.SR * 1000:.2f} ms"
                bad |= worst > 96
            quiet = [c for c in clips if D.peak(y[D.n_(c[0] + shift):D.n_(c[0] + c[1] + shift)]) < 0.02]
            if quiet:
                msg += f", {len(quiet)} silent clips"
                bad = True
            print(("FAIL " if bad else "ok   ") + msg)
            ok &= not bad
    for ext in ("ogg", "m4a"):
        tot = sum(os.path.getsize(os.path.join(out, f"{k}.{ext}")) for k in ("sfx", "amb"))
        print(f"total {ext}: {tot / 1e6:.2f} MB")
    n = sum(len(v["clips"]) for v in man["cues"].values())
    d = sum(c[1] for v in man["cues"].values() for c in v["clips"])
    print(f"{len(man['cues'])} cues, {n} clips, {d:.1f} s of one-shots, {len(man['loops'])} loops")
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", default=os.environ.get("SFX_CACHE", os.path.join(os.path.expanduser("~"), ".cache", "td-sfx")))
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--only", default="")
    ap.add_argument("--wav", default="", help="also write each clip as a wav here")
    ap.add_argument("--credits", default="")
    ap.add_argument("--verify", action="store_true")
    a = ap.parse_args()
    if a.verify:
        sys.exit(0 if verify(a.out) else 1)

    src = Sources(a.cache)
    LIB.set_resolver(src)
    only = [s for s in a.only.split(",") if s]
    if not only:
        src.prefetch()
    if a.wav:
        os.makedirs(a.wav, exist_ok=True)

    man = {"sync": SYNC, "cues": {}, "loops": {}}
    sfx, amb = Sprite(), Sprite()
    for name, c in LIB.CUES.items():
        if only and name not in only:
            continue
        clips = []
        takes, gain = LIB.level([LIB.render(name, i) for i in range(c["n"])], c["gain"])
        for i, x in enumerate(takes):
            x = quant(x)
            if a.wav:
                D.write_wav(os.path.join(a.wav, f"{name}_{i + 1}.wav"), x)
            clips.append(sfx.add(x))
        man["cues"][name] = {"clips": clips, "gain": gain, "max": c["max"], "gap": c["gap"], "pitch": c["pitch"], "prio": c["prio"]}
        print(f"  {name:13} {c['n']} x {c['dur']:.2f} s", flush=True)
    for name, c in LIB.LOOPS.items():
        if only and name not in only:
            continue
        x = LIB.render_loop(name)
        if a.wav:
            D.write_wav(os.path.join(a.wav, f"{name}.wav"), x)
        w = D.n_(WRAP)
        at, _ = amb.add(np.concatenate([x[-w:], x, x[:w]]))
        man["loops"][name] = {"clip": [round(at + WRAP, 5), round(len(x) / D.SR, 5)], "gain": c["gain"]}
        print(f"  {name:13} loop {c['length']:.1f} s", flush=True)

    if a.credits:
        with open(a.credits, "w") as f:
            f.write(src.credits(LIB.USED))
    if only:
        return
    os.makedirs(a.out, exist_ok=True)
    ref = {"sfx": encode_cues(sfx.audio(), os.path.join(a.out, "sfx"), man["cues"]), "amb": amb.audio()}
    encode(ref["amb"], os.path.join(a.out, "amb"), "amb")
    h = hashlib.sha1()
    for x in ref.values():
        h.update(np.asarray(x, np.float32).tobytes())
    # one cue per line keeps the manifest readable
    lines = ["{", f' "sync": {SYNC},', f' "v": "{h.hexdigest()[:8]}",']
    for sec in ("cues", "loops"):
        lines.append(f' "{sec}": {{')
        lines.append(",\n".join(f'  "{k}": {json.dumps(v)}' for k, v in man[sec].items()))
        lines.append(" }," if sec == "cues" else " }")
    lines.append("}")
    with open(os.path.join(a.out, "sfx.json"), "w") as f:
        f.write("\n".join(lines) + "\n")
    sys.exit(0 if verify(a.out, ref) else 1)


if __name__ == "__main__":
    main()
