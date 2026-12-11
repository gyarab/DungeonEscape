# Architecture

The game is a static page. `index.html` loads `js/main.js` as an ES module; three.js comes from `vendor/`. Everything runs in the browser; Node runs the same simulation for tests and bots.

## Layers

**Grid authority (`js/core/`).** The world is a layered grid: 1 m cells, floors 3.4 m apart, walls 2.12 m high. `grid.js` holds cell types (floor, wall, door, water, stair, ladder, hide, locked, secret, gate, shutter, barricade, narrow, walkway, exit…), per-cell open state, stair and ladder links between floors, hiding places, walkability per agent (player, creature, survivor), line of sight and Dijkstra distances. `pathfind.js` is A*; `noise.js` propagates sound along routes (doors and floors dampen it); `rng.js` gives named, seeded random streams so a seed always produces the same dungeon and the same creature dice; `storage.js` wraps localStorage with a memory fallback.

**Maps (`js/maps/`).** `dungeon.js` generates the two-floor dungeon from a seed and difficulty and validates it. `sidemaps.js` builds the hand-made side maps from ASCII plans, applies campaign site changes and workshop layouts. `themes.js` holds visual themes and difficulty settings.

**Simulation (`js/game/sim.js`).** One `Sim` per run, fixed 1/60 s steps, no rendering. It owns the player (movement, stamina, torch oil, inventory, hiding, climbing), items (stones, decoy, wedges, potions, gate traps), events (drafts, collapses), creatures, captures, the recorder and the outgoing event queue (sounds, captions, messages, door openings…) that the renderer and audio consume. Map mechanics plug in through `features.js`; `sidefeatures.js` registers the Service Wing, Cistern, Tower, Foundry, rescue and operator mechanics. `recorder.js` keeps the trail for learning, a 20 s replay ring, the whole escape leg for the clip (thinned, never truncated) and a bounded decision history.

**Creatures (`js/ai/`).** `creature.js` is the state machine (asleep, patrol, investigate, search, chase, check hiding places, ambush, stakeout, area, retreat) with sight, hearing and climbing. `memory.js` is the learned model; `plan.js` turns it into ambushes; `traps.js` adds habit traps and imitated gear. See [LEARNING.md](LEARNING.md).

**Rendering (`js/render/`).** `world.js` builds each floor as instanced wall, floor and ceiling chunks, then fixtures, mechanisms, pickups, hiding furniture, creatures and the torch, and draws one frame per animation frame from the simulation state. `assets.js` loads the owner's converted models (`models/<name>/<name>.bin` plus WebP maps) with the preview page's placement and material settings; `textures.js` makes procedural stand-ins for slots without a finished model. `torch.js` runs the held torch with the owner's unchanged `fire.js` flame. `creatures.js` animates creature limbs; `decals.js` draws claw marks, scratches, ripples and footprints.

**Audio (`js/audio/audio.js`).** Plays the owner's approved recordings from `sounds/library.json` by checklist ID, with variation, pitch jitter, stereo pan, distance falloff and a low-pass for other floors; synthesizes a placeholder for any ID without an approved recording.

**UI and modes.** `main.js` is the app shell: screens, the run loop, HUD, captions, training after each run and the report. `ui/report.js` draws results; `ui/mapdraw.js` draws floor maps everywhere. Each mode lives in `js/modes/` and registers itself in `modes.js`: side maps and demo, replay and clip, share (escape card and challenge codes), campaign (with evidence wall, contracts, expedition), extras (rescue, operator mission), workshop and practice. `share/codes.js` encodes and validates challenge codes. `progress.js` stores settings, models per scope, records, daily boards, achievements, contracts, campaign, expedition and workshop state.

## Data flow of a run

1. A mode builds a level and a run config (scope, creatures, objective, hooks) and calls `startRun`.
2. The stored model for that map and scope is loaded; the sim keeps a frozen copy (`startModel`) that creatures plan from and reports score against.
3. Each frame: input → `sim.update` → events to audio and captions → `world.update` renders.
4. On escape or capture the model is trained (not for challenges or the tutorial), records and evidence are saved, and the report opens.

## Assets

`tools/sync-assets.mjs` reads `ClaudeTextures/PROGRESS.md` and `ClaudeSounds/manifest.json`, converts finished models (settled for a few minutes) and approved sounds, and writes `models/manifest.json`, `sounds/library.json` and `ASSETS.md` with content versions for cache busting. Source files over 95 MB are held out of Git (LFS is disabled for this repository; see `tools/lfs-config.json`).
