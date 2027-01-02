#!/usr/bin/env python3
"""Rewrite the list of files the service worker keeps for offline play.

usage: python3 tools/precache.py

Run it after adding or removing a file under web/. Audio is left out: the
page asks for the one format its browser plays. Upgraded towers are fetched
after the install, so that it stays quick.
"""
import os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
SKIP = {"/sw.js", "/favicon.ico", "/assets/share.jpg", "/fonts/OFL-grenze.txt"}
PAGES = {"/index.html": "/"}


def files():
    out = {"/td.wasm"}
    for base, _, names in os.walk(WEB):
        for n in names:
            url = "/" + os.path.relpath(os.path.join(base, n), WEB).replace(os.sep, "/")
            if url in SKIP or url.endswith((".ogg", ".m4a")) or "/shot-" in url or n.startswith("."):
                continue
            out.add(PAGES.get(url, url))
    return sorted(out, key=lambda u: (u.count("/") > 1, u))


def later(url):
    return re.search(r"/towers/\w+-[1-4]\.glb$", url) is not None


def render(src):
    every = files()
    for name, urls in (("PRECACHE", [u for u in every if not later(u)]), ("LATER", [u for u in every if later(u)])):
        body = f"const {name} = [\n" + "".join(f'  "{u}",\n' for u in urls) + "];"
        src = re.sub(rf"const {name} = \[.*?\];", lambda _: body, src, count=1, flags=re.S)
    return src


if __name__ == "__main__":
    path = os.path.join(WEB, "sw.js")
    src = open(path, encoding="utf-8").read()
    open(path, "w", encoding="utf-8").write(render(src))
