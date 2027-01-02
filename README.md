# td

Tower defense written in Blood, compiled to WebAssembly, and shipped as a static PWA.

## Run

```sh
docker compose up
```

The compose file pulls `ghcr.io/helv-io/td:latest` and publishes port 8080. Open `http://localhost:8080`. Health is `GET /healthz`.

To build locally:

```sh
docker build -t td .
docker run --rm -p 8080:80 td
```

## Play

Pick a map and difficulty. On Greenvale, place towers on the build plots beside the road. On the other maps, place them on grass. Call a wave early for bonus gold. Upgrade or sell a selected tower. A selected tower cycles First, Last, Strong, Close, and Weak targeting. Meteor asks for a tap on the road, then strikes that spot. Guard restores three lives. Endless keeps the waves coming after wave 20. Keyboard: `W A S D` pan, `+ -` zoom, `U` upgrade, `Enter` call wave, `Space` pause, `Esc` cancel.

On Greenvale, a tower at tier three chooses one of two specializations. Barracks send soldiers to hold the road, and Rally moves them. Meteor breaks a monster's windup. Guard also shields towers for ten seconds and mends lives only up to the starting count. The compendium lists every tower and monster with its counter.

Progress (best wave and stars per map and difficulty) and settings live in `localStorage`.

## Build

Blood `0.0.30` compiles the simulation, pathing, targeting, waves, and economy to `web/td.wasm`. The browser host draws the battlefield, plays audio, and registers the service worker.

v3 is a hand-painted medieval revamp in progress. Greenvale uses the painted WebGL2 renderer in `web/painted.js`, and the remaining maps still use the v2 3D renderer. Design notes are in `docs/design-v3.md` and `docs/DESIGN.md`.

```sh
curl -fsSL https://blood-lang.org/install.sh | sh -s -- --version 0.0.30
export PATH="$HOME/.blood/bin:$PATH"
sh tools/build.sh
```

`package.blood` pins the compiler with `toolchain: "0.0.30"`.

v3 tower and monster stats and the Greenvale waves live in `tools/gen_roster.py`. After editing them, run `python3 tools/gen_roster.py` to regenerate `roster.blood` and `web/roster.js`. `battle.blood` holds the v3 rules and `battle_tests.blood` plays full campaigns to check that they can be won.

Painted map layouts live in `tools/art/layouts/`. After editing one, run `python3 tools/art/gen_layout.py`. The other scripts in `tools/art/` prepare art offline and need numpy, scipy, pillow, and opencv.

## Credits

See `CREDITS.md` for every asset and its license.
