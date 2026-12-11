# Dungeon Escape

A first-person 3D escape game in the browser. Find the gold key, get back to the exit, and survive creatures that **learn how you run**: the turns you take, where you hide, when you sprint and which gear you use. Every escape and every capture teaches them, and the next attempt they wait where you usually go.

Plain HTML, CSS and JavaScript modules with a vendored copy of three.js. No build step, no install. Everything but the shared weekly dungeon works offline; your progress and your creatures' memory stay on your device. `PROMPT.md` is the living specification the game is built from.

## Play

**Online: https://balatrobot.com/** (any modern browser, desktop or phone).

The quickest way:

- **Windows:** double-click `play.cmd`. **Linux/macOS:** `bash playLinux.sh`. Both clone or update the game, start the local server and open the browser.

By hand (needs Node.js 18 or newer and Git):

```
git clone https://github.com/gyarab/DungeonEscape.git
cd DungeonEscape
node tools/serve.mjs            # then open http://127.0.0.1:8080/
```

The preview server binds to loopback only and serves only the game's runtime files (`index.html`, `css/`, `js/`, `vendor/`, `models/`, `sounds/`); the `ClaudeTextures` and `ClaudeSounds` source libraries are never served.

### Same Wi-Fi (another computer)

Find this computer's address on the network (`ipconfig` on Windows, `ip addr` on Linux) and bind to it explicitly:

```
node tools/serve.mjs --host=192.168.1.20 --port=8080
```

Then open `http://192.168.1.20:8080/` on the other device. Binding to every interface needs `--host=0.0.0.0 --yes`. Allow Node through the firewall on private networks only.

### Publishing to balatrobot.com

`bash tools/deploy.sh` copies only the runtime files into `.deploy/` and deploys them with Cloudflare's `wrangler` as the Worker `dungeon-escape` (configured in `wrangler.jsonc`), which is attached to `balatrobot.com`. It needs a one-time `npx wrangler login`. The same Worker (`worker/index.js`) answers `/api/everyone` for the shared weekly dungeon from the D1 database `dungeon-everyone` (schema in `worker/schema.sql`); the local preview server offers the same API in memory, so the mode can be tried offline. The `/excel` and `/kocofotky` pages on the same domain are separate Workers and are not touched.

### Static hosting

Any static web host works: upload `index.html`, `css/`, `js/`, `vendor/`, `models/` and `sounds/` with their folder structure. Do not upload `ClaudeTextures/`, `ClaudeSounds/`, `tools/`, `tests/`, `bots/` or `shots/`. Note that anything a browser downloads can be saved by its user.

## Controls

| Action | Keys |
|---|---|
| Move / look | WASD or arrows, mouse (click the view to capture the mouse) |
| Run (loud) / sneak (quiet) | Shift / C |
| Use, hide, read, climb | E |
| Torch on/off | F |
| Set down / pick up the torch | L |
| Throw a stone | Q |
| Wind-up decoy / door wedge | G / R |
| Refill oil (spare oil) | K |
| Speed / invisibility potion | 1 / 2 |
| Inspection mirror (Iron Foundry) | V |
| Map | M |
| All controls | I |
| Pause | Esc |

### Phone and tablet

Open the same address on the phone (see *Same Wi-Fi* above); landscape works best, portrait works too. The left side of the screen is a move stick (push it far to run), dragging anywhere else looks around, and the big **Use** button lights up when something is in reach: hiding, climbing, levers, doors, notes and keys. Run, Sneak and Torch sit beside it; buttons for your items appear only while you carry them, with how many you have. Map and pause are at the top right. In the two-player operator mission the explorer plays on the left half and the operator's camera, gate and intercom buttons take the right half. Starting a run goes fullscreen and asks for landscape where the browser allows it. On slower phones the game lowers its resolution by itself to keep the frame rate up.

## What is in the game

- **Escape the dungeon:** a generated two-floor dungeon per difficulty (Cellar Echoes, Hunt in the Dark, The Dungeon Remembers) with rooms, a locked shortcut, a secret wall, gate traps, drafts and collapses. **Daily Challenge** with a fixed seed per local date.
- **The Dungeon Remembers Everyone** (online, on balatrobot.com): one dungeon a week, the same for every player, against creatures with one shared memory that every run there teaches. A new layout and a fresh memory every Monday. Your personal creatures are not affected.
- **No-map mode:** a switch on the title menu. While it is on, every run (not the tutorial) is played from memory: the map stays shut.
- **Leaderboards:** fastest escapes on today's Daily Challenge, the week's shared dungeon and every side map. Post your time from the report after an escape (a nickname, no account). The server replays the run's trail on the same map before a time counts, so impossible times are refused.
- **Side maps:** Service Wing (fuse, breaker, cameras or shutters), Flooded Cistern (pump, sluice, the Lurker), Bell Tower (three floors, bell, ladder stakeout, cage bluff), Iron Foundry (30-second lift crank, wet footprints, inspection mirror). Each has maintenance notes, an observation grille, a vault and an archive relay. Power Plant (turbine hall and reactor gallery under failing wall lamps and strip lights that flicker; the key is up on the gallery with the Keeper, the plant's own creature: half-blind behind a gas mask, but it hears much further than the others).
- **The Keeper's Route:** a four-chapter campaign ending in the three-site Blackout; site changes persist, general habits carry between chapters.
- **Bell Tower demo:** two escapes; the second shows the tower using what it learned from the first.
- **Contracts, expedition, Service Wing rescue, two-player operator mission, Challenge Workshop.**
- **It Knows My Route:** share a friend challenge code with your trained creature and route.
- **Reports:** floor maps with traffic and predictions, a scrubbable map replay, a 3D hunt clip with the Monster's Mind and video export, an escape card PNG, and the evidence wall.

## Development

- `node tests/run.mjs [filter]`: the test suite, dependency-free.
- `node bots/harness.mjs [--difficulty=all] [--bots=route,hide,switch] [--captures=both|on|off] [--attempts=9] [--rate=1] [--retention=0.82] [--json] [--out=file.json]`: headless bots on the committed seeds in `bots/seeds.json`.
- `node tools/browser-check.mjs --steps=steps.json --out=dir`: drives headless Chrome, captures screenshots and console errors.
- `tools/refresh-sources.sh`: pulls the owner's asset repository and mirrors `ClaudeTextures` and `ClaudeSounds` here as a backup.
- `node tools/sync-assets.mjs`: converts finished models to `models/` and approved sounds to `sounds/`, and writes `ASSETS.md`.

More: [architecture](docs/ARCHITECTURE.md), [the learning model](docs/LEARNING.md), [model checklist](docs/MODEL_CHECKLIST.md), [sound checklist](docs/SOUND_CHECKLIST.md), [asset manifest](ASSETS.md).

Future additions (not built): gamepad support, a playable-monster mode.
