#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 tools/check_assets.py
blood test --all-reaching
python3 tools/gen_art.py
python3 tools/gen_audio.py
blood build --target wasm32-unknown-unknown --emit cdylib -o web/td.wasm
