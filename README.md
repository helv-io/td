# td

Tower defense written in Blood, compiled to WebAssembly, and shipped as a PWA in one container image. Sign in with Google is optional and syncs progress between devices.

## Run

```sh
docker compose up
```

The compose file pulls `ghcr.io/helv-io/td:latest` and publishes port 8080. Open `http://localhost:8080`. Health is `GET /healthz`. To turn on sign-in, run `GOOGLE_CLIENT_ID=... docker compose up`. See [Google sign-in and sync](#google-sign-in-and-sync).

To build locally:

```sh
docker build -t td .
docker run --rm -p 8080:80 td
```

## Play

Choose Campaign or Run on the mode select screen. Quick Play, below them, offers free play on any hero map you have reached.

Place towers on the build plots beside the road. Call a wave early for bonus gold. Upgrade or sell a selected tower. A tower at tier three chooses one of two specializations. Barracks send soldiers to hold the road, and Rally moves them. A selected tower cycles First, Last, Strong, Close, and Weak targeting. Meteor asks for a tap on the road, strikes that spot, and breaks a monster's windup. Guard shields towers for ten seconds and, once every five waves, mends up to three lives, never past the starting count. In Quick Play the Endless setting keeps the waves coming after wave 20. The compendium lists every tower and monster with its counter. Keyboard: `W A S D` pan, `+ -` zoom, `U` upgrade, `Enter` call wave, `Space` pause, `Esc` cancel.

Progress and settings live in `localStorage` and work offline. Campaign progress is stored under `td.campaign.v1`, Run records under `td.run.v1`, and Quick Play stars under `td.stars.*`. Signing in syncs them across devices. **Reset campaign** in Settings erases campaign progress, on every device when signed in.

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
| `web/merge3.js` | Rules for merging two copies of a player's progress, shared with the server |
| `web/sync3.js`, `web/account3.js` | Sync client and the account dialog |
| `server/` | Sign-in and progress service, with its tests |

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

## Google sign-in and sync

Players can sign in with Google from mode select, the overworld, or Settings. Campaign progress, unlocks, Run records, Quick Play stars, achievements, and settings then follow them to every device. The game keeps working offline and syncs when it reconnects. Signed-out play stays on the device.

### Deployment

The same image serves the game and the API under `/api/` on port 80.

| Variable | Default | Meaning |
| --- | --- | --- |
| `GOOGLE_CLIENT_ID` | empty | OAuth client id, ending in `.apps.googleusercontent.com`. Empty turns sign-in off and hides it in the game. |
| `DATA_DIR` | `/data` | Directory for the SQLite database `td.sqlite`. |
| `SESSION_DAYS` | `180` | Days a device stays signed in without opening the game, from 1 to 400. |

| Volume | Holds |
| --- | --- |
| `/data` | `td.sqlite`, with all synced progress and sessions. A few kilobytes per player. |

```sh
docker run -d --name td --restart unless-stopped \
  -p 8080:80 \
  -e GOOGLE_CLIENT_ID=1234567890-abc.apps.googleusercontent.com \
  -v td-data:/data \
  ghcr.io/helv-io/td:latest
```

No client secret or session key is needed. `GOOGLE_CLIENT_ID` is public by design.

- Serve the site over HTTPS. The container speaks plain HTTP, so put it behind a TLS proxy that forwards every path, `/api/` included, to port 80. Do not cache `/api/`. The cookie is marked `Secure` from the browser's `Origin`, or from `X-Forwarded-Proto: https`.
- The container needs outbound HTTPS to `www.googleapis.com` to fetch Google's signing keys.
- The service runs as uid and gid 10001 and takes ownership of `DATA_DIR` at start, so a named volume or a bind mount both work. Without a volume, progress is lost when the container is replaced, and the log warns about it.
- Run one replica per volume.
- To back up, stop the container and copy `td.sqlite`.
- If `GOOGLE_CLIENT_ID` is set and the database cannot be opened, the container exits with the reason in its log.

Check a deployment with `curl https://td.helv.io/api/session`. It should return your client id.

### OAuth client

In the Google Cloud console, under Google Auth Platform, create an OAuth client of type **Web application**.

| Setting | Value |
| --- | --- |
| Authorized JavaScript origins | `https://td.helv.io` |
| Authorized JavaScript origins, optional, for local testing | `http://localhost` and `http://localhost:8080` |
| Authorized redirect URIs | None. Leave empty. |
| Authorized domain on the Branding page | `helv.io` |
| Scopes | The defaults (`openid`, `email`, `profile`). Add nothing. |
| Audience | External, with publishing status **In production**, so that any Google account can sign in. |

No redirect URI or client secret is needed. Google's button hands an ID token to the page, and the server verifies its signature, issuer, audience, and expiry before opening a session of its own.

### What is stored

The server keeps the Google account id (`sub`), game progress, and hashed session tokens. The player's name and email address are shown in the game and kept only in that browser. Google's script loads only when a player opens the sign-in dialog.

### Tests

```sh
node --test server/*.test.mjs   # Node 24 or newer, no packages to install
docker build -t td:ci . && sh tools/smoke.sh td:ci
```

## Credits

See `CREDITS.md` for every asset and its license.
