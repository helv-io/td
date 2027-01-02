#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 tools/check_assets.py
blood test --all-reaching
blood build --target wasm32-unknown-unknown --emit cdylib -o web/td.wasm
