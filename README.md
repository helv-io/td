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

Choose Campaign or Run on the mode select screen. Quick Play, below them, offers free play on any hero map you have reached.

Place towers on the build plots beside the road. Call a wave early for bonus gold. Upgrade or sell a selected tower. A tower at tier three chooses one of two specializations. Barracks send soldiers to hold the road, and Rally moves them. A selected tower cycles First, Last, Strong, Close, and Weak targeting. Meteor asks for a tap on the road, strikes that spot, and breaks a monster's windup. Guard shields towers for ten seconds and, once every five waves, mends up to three lives, never past the starting count. In Quick Play the Endless setting keeps the waves coming after wave 20. The compendium lists every tower and monster with its counter. Keyboard: `W A S D` pan, `+ -` zoom, `U` upgrade, `Enter` call wave, `Space` pause, `Esc` cancel.

Progress and settings live in `localStorage` and work offline. Campaign progress is stored under `td.campaign.v1`, Run records under `td.run.v1`, and Quick Play stars under `td.stars.*`. **Reset campaign** in Settings erases campaign progress.

### Campaign and Legendary

Twelve stages cross a painted overworld. You start with three towers and unlock the rest by clearing stages. Each stage awards up to three stars and then opens a Heroic and an Iron challenge. Every battle, won or lost, pays renown, which buys specializations and perks in the Armory. In the campaign Meteor is free and recharges. Clearing the last stage opens Legendary, a fifteen wave gauntlet with a new seed on every attempt.

### Run mode

Choose Run and pick a difficulty, a depth, and optionally a seed, or open `/?seed=123` to play an endless run on a generated map. The same seed always gives the same map, waves, and offers. Words work as seeds too, and an empty `?seed=` picks a random one. `&depth=3` raises map complexity (0 to 20) and `&diff=2` sets difficulty (0 to 2, default 1). Pick a boon with a tap or the keys `1` to `3`.

## Build

Blood `0.0.30` compiles the simulation, pathing, targeting, waves, and economy to `web/td.wasm`. The browser host draws the battlefield, plays audio, and registers the service worker.

v3 is a hand-painted medieval revamp in progress, drawn by the WebGL2 renderer in `web/painted.js`. Design notes and the milestone plan are in `docs/design-v3.md`. `docs/DESIGN.md` describes v2.

```sh
curl -fsSL https://blood-lang.org/install.sh | sh -s -- --version 0.0.30
export PATH="$HOME/.blood/bin:$PATH"
sh tools/build.sh
```

`package.blood` pins the compiler with `toolchain: "0.0.30"`.

v3 tower and monster stats and each map's waves live in `tools/gen_roster.py`. Props, boons, elites, and weather live in `tools/kitdefs.py`. Campaign stages, armory upgrades, and the renown economy live in `tools/campdefs.py`, with measured tuning in `tools/camptune.json`. After editing any of them, run `python3 tools/gen_roster.py` to regenerate `roster.blood`, `camp_defs.blood`, `web/roster.js`, and `web/campdefs.js`.

| File | Holds |
| --- | --- |
| `battle.blood` | v3 combat rules |
| `genmap.blood` | Seeded map generator and validator |
| `director.blood` | Endless waves, boons, weather, and luck |
| `campaign.blood` | Campaign stages, challenges, armory perks, and Legendary |
| `career.blood` | Simulated careers through the campaign |
| `balance.blood` | Commander that plays maps headlessly |
| `balance_tests.blood` | Full campaigns and runs that check the balance |
| `camp_tests.blood` | Campaign rules, perks, and balance guards |
| `sweep.blood` | Win rate sweep: `blood run --release main`, or `blood run --release main -- runs 12` for endless runs |
| `web/camp3.js` | Mode select, overworld, stage intros, Armory, and unlock reveals |
| `web/progress3.js` | Campaign progress storage |

Campaign sweeps take the number of simulated plays:

```sh
blood run --release main -- stages 36                # every stage and challenge
blood run --release main -- stages 24 0 100 bare     # story stages with no upgrades
blood run --release main -- legend 600 100 99 50000  # Legendary at every upgrade level, seed base 50000
blood run --release main -- legend 600 100 32        # Legendary with all 32 upgrades
blood run --release main -- perks 500 91             # worth of each upgrade at 91% monster health
blood run --release main -- career 16 250            # pacing over 16 careers of up to 250 plays
```

Painted map layouts live in `tools/art/layouts/`. After editing one, run `python3 tools/art/gen_layout.py`. `tools/art/kit.py` builds the kit for generated maps and `tools/art/menu.py` prepares the campaign menu art. The other scripts in `tools/art/` prepare art offline and need numpy, scipy, pillow, and opencv.

## Google sign-in (planned)

Sign in with Google and synced progress arrive in milestone 5. The current image is static and reads no environment variables. You can create the OAuth client now.

In the Google Cloud console, create an OAuth client of type **Web application**.

| Setting | Value |
| --- | --- |
| Authorized JavaScript origins | `https://td.helv.io` |
| Authorized JavaScript origins, optional, for local testing | `http://localhost` and `http://localhost:8080` |
| Authorized redirect URIs | None. Leave empty. |
| Authorized domain on the consent screen | `helv.io` |
| Scopes | The defaults (`openid`, `email`, `profile`). Add nothing. |

No redirect URI or client secret is needed, because the button returns an ID token to a JavaScript callback and the server only verifies it. The deployment will read `GOOGLE_CLIENT_ID` and mount a volume for the SQLite database. The full list of variables will be documented here when the backend lands.

## Credits

See `CREDITS.md` for every asset and its license.
