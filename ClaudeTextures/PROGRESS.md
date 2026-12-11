# ClaudeTextures progress

Original models for Dungeon Escape, made to replace the downloaded ones in `.local-art/`.
Nothing here is copied from `TEXTURES/` or `.local-art/`; existing models were only measured.

## How to continue (read this first)

- Tools: Blender 5.3 flatpak (GPU/OptiX works headless). It cannot see the host `/tmp`, so everything lives here.
- Build one model: `_lib/run.sh <script.py> <name> [<name>...]`, e.g. `_lib/run.sh walls.py crypt-wall`.
  Each build is self-contained and rewrites `ClaudeTextures/<name>/` completely.
- Scripts: `_lib/ctlib.py` (shared library: mesh helpers, shader builder, material kit, high-to-low
  bake, tiling heightfield, export, preview, save), `_lib/walls.py` (walls, floors),
  `_lib/props_a.py` (barrels, torch), `_lib/props_b.py` (bottle, candle, vase, potions),
  `_lib/props_c.py` (furniture, crate, wardrobes, basket), `_lib/props_d.py` (stone props, skeleton,
  fire pit), `_lib/props_e.py` (keys and Service Wing steelwork).
  A build takes 20 s to 5 min; run long batches in the background (foreground limit is 10 min).
- Judge in the browser, not in Blender:
  `python3 -m http.server 8137 --bind 127.0.0.1 --directory /home/vlada/dungeons` then open
  `http://127.0.0.1:8137/ClaudeTextures/preview/index.html?m=<name>&v=a` (views a, b, c, d; `h` = held torch).
  The page uses the game's own three.js, its fitting rules (copied from `js/local-art.js`) and its
  lighting (copied from `js/render.js`). Screenshots go to `preview/shots/` (taken with the Playwright browser tool; it leaves a
  `.playwright-mcp/` log folder in the project root, delete it afterwards).
- Before showing the user anything: a fresh agent compares the browser screenshots with the mood
  references and lists what looks fake; fix that first. At least two views and two fix rounds per model.

## Per-model folder

`<name>.blend` (game mesh + hidden `high` collection with the high-poly source and its procedural
materials), `<name>.obj`, `<name>-color.png` (sRGB, ambient occlusion already multiplied in),
`<name>-normal.png` (OpenGL), `<name>-roughness.png`, `<name>-ao.png` (kept for reference),
`preview.png` (Blender render), `preview-game.png` (browser page, game lighting). `<name>` matches the file name in `.local-art/`.

## Style decisions

- All surfaces are dielectric (metalness 0). The game has no environment map, so metal is done with
  dark colour, roughness contrast and normal detail.
- The game's light is a very strong point light 10-40 cm from the camera, with no shadows. Up close
  everything is over-lit and flat, so depth has to come from baked AO and cavity dirt in the colour map.
  Albedo is kept low (stone about 0.05-0.10 linear, aged wood 0.01-0.06, iron 0.03). The downloaded
  textures are 2-5x brighter and blow out next to the player.
- Anything held in the hand sits about 0.4 m from the light: even black reads as pale tan there
  (specular floor of the standard material). The torch therefore uses roughness near 1.
- Props are judged at walking distance (1.3-3 m), not at 0.5 m.
- Walls: irregular coursed blocks, chisel facets, recessed gritty mortar, soot towards the ceiling,
  damp and moss towards the floor. Periodic in x; contrast between blocks is kept modest so the 1 m
  repeat does not jump out. No unique landmarks on a tiling surface.
- Wall panel OBJ: long in Z, stone face toward -X (the loader turns it +90 deg). A flat back face with
  the same UVs is included in case a panel is ever seen from behind.
- Props: origin bottom centre, front toward +Z in the OBJ. Exceptions follow the loader: wooden
  wardrobes are exported like wall panels (front -X, `turn=True`), the skeleton is exported tipped
  up (`lay=True`) because the loader lays it down, keys are centred and hang at y = 1.
- Value separation matters more than detail: under the game light every mid-grey stone turns the
  same sandy brown as the walls. Props get their own value and material: wood very dark
  (0.004-0.025), shrine stone near black, burial stone and bone pale, boulder cold slate, iron and
  paint dark with roughness contrast.
- Service Wing = old power plant: thick grey-green enamel flaking to rust (`paint_s` in props_e),
  rivets and spot welds, bare steel hinges and handles, brass plates, bakelite, conduit. No text.
- Moving parts: `finish_prop(parts={...})` writes `<name>-<part>.obj` with the pivot at the origin and
  `<name>-parts.json` with each pivot in the whole model's OBJ coordinates. All parts share the
  model's one texture set. Done for: wardrobe and crypt-wardrobe (body, door-l, door-r),
  service-locker (body, door-l, door-r), service-breaker (body, lever), service-door (frame, leaf).
- Budgets: walls and floors < 2k triangles, props < 5k, monsters < 20k; textures 1024 (monsters 2048).

## Notes for the game side (not changed by me)

- `js/local-art.js` loads `.webp` from `/_local-art/`; these folders hold PNG. Converting and wiring
  them in is a separate step outside `ClaudeTextures/`.
- The loader skips normal/roughness maps for some names (`under-*`, `service-key`, `service-breaker`,
  `skeleton`, `boulder`, monsters) and uses flat colours for `key`, `tomb`, `service-door` and the
  potions. My versions of those will ship full map sets; the loader has to opt in to show them.
- Wall panels are scaled to 0.997 m, which leaves a 3 mm gap between panels (dark hairline).

Preview page controls: drag orbits the model, wheel zooms, keys 1-4 switch the preset views, H shows a
wall-mounted model held in the hand; add `&clean` to hide the caption and button for screenshots.
`index.html` loads `preview.js` with a time stamp, so a plain reload always picks up edits.

### Fire (torch lighting and putting out)

- `preview/fire.js` is a self-contained effect: `createFire(T, {anchor, scene, ...})` gives a procedural
  flame (two billboard layers locked to world-up, GLSL noise, no textures), sparks, smoke, a point
  light, and two timed animations: `ignite()` (three flint strikes, the third catches, the flame
  creeps then whooshes up) and `extinguish(direction)` (gust bends and shreds the flame, embers are
  blown off, smoke plume, embers cool over about 8 s). `emberMaterial()` makes a model's emissive
  map behave like cooling embers. It takes the three.js module as an argument, so the game can
  import it unchanged.
- `crypt-torch-emissive.png` is the ember glow map (baked like the other maps). Any material can
  get one: pass `glow=<colour socket>` to `NB.finish()` and `bake_hilo` writes `<name>-emissive.png`.
- In the page: L or the button lights / puts out; `&lit=1` starts lit; K switches the player's own
  light off so only the torch lights the corridor. In the held view (H) the flame drives the
  player's light exactly like the game's `effects.light` (17 x level) and the hand moves: the head
  is brought in and knocked by each strike; putting out is two sharp shakes.
- Recordings: `preview/shots/crypt-torch-fire-wall.mp4|gif`, `crypt-torch-fire-held.mp4|gif`.
- Game side (not done, outside ClaudeTextures/): the game's held torch has a small lathe "ember"
  flame and no way to put the torch out; wiring needs `fire.js`, the emissive map in the loader
  and a key binding. Reuse the same effect for crypt-bonfire and castle-candle (smaller scale).

## Status

Test set approved by the user on 2026-12-10 ("barrel and walls are really good", torch "looks good").
Everything after that has been built, browser-checked from at least two views, reviewed by a fresh
agent against the references and fixed, but not yet seen by the user.

| Model | Script | State | Triangles |
|---|---|---|---|
| crypt-wall | walls | approved by the user | 1762 |
| crypt-barrel | props_a | approved by the user | 1940 |
| crypt-torch | props_a | approved; ember map and lighting / putting-out mode added | 1302 |
| crypt-floor, floor | walls | reviewed, fixed (coursed flags, seamless edges measured) | 1154 each |
| wall (castle brick on a stone plinth) | walls | reviewed, fixed | 1762 |
| real-barrel | props_a | reviewed, fixed (dark bark hoops, darker staves) | 1940 |
| castle-bottle, castle-candle, crypt-vase | props_b | reviewed, fixed | 388 / 424 / 932 |
| potion-speed, potion-invisible | props_b | reviewed, fixed; emissive maps | 508 / 476 |
| castle-table, crypt-table, castle-chair, under-box | props_c | reviewed, fixed | 616 / 484 / 880 / 440 |
| wardrobe, crypt-wardrobe | props_c | reviewed, fixed; door parts | 1440 / 820 |
| crypt-basket | props_c | reviewed, rebuilt with a real over-under weave | 872 |
| under-pillar, under-ornament | props_d | reviewed, passed | 884 / 128 |
| under-altar, boulder, tomb, skeleton, crypt-bonfire | props_d | second review fixes applied, browser-checked | 728 / 2576 / 348 / 4378 / 1128 |
| key, service-key | props_e | second review fixes applied, browser-checked | 772 / 604 |
| service-breaker, service-locker, service-door | props_e | reviewed, passed, polish applied | 404 / 388 / 752 |
| service-concrete, service-tile | walls_b | built, reviewed 2026-12-11, fixes applied | 1762 / 1154 |
| service-pipe, service-pipe-elbow, service-pipe-bracket | props_f | built, reviewed 2026-12-11, fixes applied | 200 / 260 / 196 |
| service-lamp, service-fuse, service-sign | props_f | built, reviewed 2026-12-11, fixes applied | 108 / 196 / 12 |
| service-camera, service-terminal, service-vent | props_f | built, reviewed 2026-12-11, fixes applied | 212 / 178 / 104 |
| service-shutter, service-shutter-box | props_f | built, reviewed 2026-12-11, fixes applied | 244 / 208 |
| key-bronze, stone-throw, map-fragment, oil-flask | props_g | built, reviewed 2026-12-11, fixes applied | 772 / 80 / 96 / 224 |
| door-wedge, door-wedge-snapped, noise-decoy, lantern | props_g | built, reviewed 2026-12-11, fixes applied | 12 / 24 / 244 / 648 |
| ladder-wood, ladder-iron, trap-plate | props_g | built, reviewed 2026-12-11, fixes applied | 168 / 152 / 220 |
| door-wood, portcullis | props_h | built, reviewed 2026-12-11, fixes applied | 576 / 616 |
| gate-chain, gate-pulley, gate-lever | props_h | built, reviewed 2026-12-11, fixes applied | 396 / 252 / 172 |
| stone-arch, under-arch | props_h | built, reviewed 2026-12-11, fixes applied | 748 / 748 |
| crypt-ceiling, castle-ceiling | walls_c | built, reviewed 2026-12-11, fixes applied | 1154 each |
| cave-wall, cave-floor, cave-ceiling | walls_c | built, reviewed 2026-12-11, fixes applied | 1762 / 1154 / 1154 |
| cistern-wall, cistern-floor | walls_c | built, reviewed 2026-12-11, fixes applied | 1762 / 1154 |
| cave-outcrop, cave-rubble | props_i | built, reviewed 2026-12-11, fixes applied | 1080 / 1156 |
| secret-door, sliding-slab | props_i | built, reviewed 2026-12-11, fixes applied | 792 / 420 |
| shortcut-lever, route-plaque | props_i | built, reviewed 2026-12-11, fixes applied | 348 / 44 |
| walkway-straight, walkway-corner, walkway-end, walkway-railing | props_j | built, reviewed 2026-12-11, fixes applied | 388 / 388 / 500 / 92 |
| stone-steps, cistern-arch | props_j | built, reviewed 2026-12-11, fixes applied | 88 / 748 |
| cistern-pump, water-gauge, intake-grate, drain-outlet, sluice-gate | props_j | built, reviewed 2026-12-11, fixes applied | 752 / 140 / 188 / 116 / 492 |
| tower-wall | walls_c | built, reviewed 2026-12-11, fixes applied | 1762 |
| spiral-step, spiral-handrail, belfry-arch | props_k | built, reviewed 2026-12-11, fixes applied | 56 / 104 / 748 |
| tower-bell, bell-rope, ladder-caged, hanging-metal | props_k | built, reviewed 2026-12-11, fixes applied | 414 / 184 / 312 / 406 |
| field-log, archive-vault, archive-relay | props_l | built, reviewed 2026-12-11, fixes applied | 364 / 244 / 328 |
| maintenance-cage, escape-hatch, observation-grille | props_l | built, reviewed 2026-12-11, fixes applied | 984 / 300 / 40 |
| barricade, barricade-collapsed | props_l | built, reviewed 2026-12-11, fixes applied | 308 / 308 |
| paper-sketch, paper-roster, paper-survey | props_l | built, reviewed 2026-12-11, fixes applied | 96 each |
| foundry-grating | walls_c | built, reviewed 2026-12-11, fixes applied | 1154 |
| foundry-furnace, foundry-lift, transfer-gate | props_m | built, reviewed 2026-12-11, fixes applied | 268 / 420 / 504 |
| puddle, bootprints, inspection-mirror | props_m | built, reviewed 2026-12-11, fixes applied | 80 / 112 / 228 |
| worker | monsters | reviewed, fixes applied; jointed limbs | 16820 |
| crypt-wall-b, crypt-wall-c | walls | built, browser-checked mixed with crypt-wall; review pending | 1762 each |
| tower-wall-b, cistern-wall-b | walls_c | built, browser-checked mixed with their originals; review pending | 1762 each |
| wall-b, wall-c, service-concrete-b, service-concrete-c | walls, walls_b | built, browser-checked mixed with their originals; review pending | 1762 each |
| cave-wall-b | walls_c | built, browser-checked mixed with cave-wall; review pending | 1762 |
| plant-wall, plant-wall-b, plant-floor, plant-ceiling | walls_b | reviewed 2026-12-11, fixes applied | 1762 / 1762 / 1154 / 1154 |
| service-ceiling, foundry-ceiling, foundry-wall, foundry-wall-b | procedural | built without Blender (numpy maps, grid mesh), checked in the game; not reviewed | 1162 / 1162 / 2058 / 2058 |
| foundry-crank | procedural | built without Blender (primitives: base plate, column, gear drum, spoked handwheel), checked in the game; not reviewed | 932 |
| plant-column, plant-truss, plant-rail, plant-striplight, plant-hazard-sign | props_n | reviewed 2026-12-11, fixes applied | 60 / 120 / 92 / 68 / 12 |
| plant-pipe, plant-riser, plant-vessel, plant-tank | props_n | reviewed 2026-12-11, fixes applied | 408 / 684 / 508 / 460 |
| plant-console, plant-generator, plant-reactor, plant-warhead, plant-drum | props_n | reviewed 2026-12-11, fixes applied | 344 / 536 / 760 / 544 / 396 |
| plant-cable-tray, plant-duct, plant-pipe-bundle, plant-catwalk | props_n | reviewed 2026-12-11, duct fixed | 376 / 92 / 212 / 316 |
| plant-door, plant-wardrobe, plant-portal | props_o | reviewed 2026-12-11, passed | 436 / 232 / 60 |
| plant-table, plant-chair, plant-box, plant-toolbox | props_o | reviewed 2026-12-11, chair and box fixed | 144 / 512 / 64 / 52 |
| plant-key, plant-helmet, plant-flask, plant-geiger, plant-extinguisher | props_o | reviewed 2026-12-11, key, helmet and geiger fixed | 284 / 476 / 180 / 112 / 316 |
| plant-lamp, plant-wall-strip | props_o | reviewed 2026-12-11, lamp fixed | 468 / 72 |
| keeper | monsters | new plant monster (user asked 2026-12-11); six rounds, one reviewer pass with fixes applied, fixes not re-reviewed | 18416 |
| hunter | monsters | user: "much better"; four reviews, fixes applied; jointed limbs (elbow, wrist, knee, ankle) | 18866 |
| lurker | monsters | same; sack over the head, heavy slack body; jointed limbs | 19892 |

Reviewer findings that became rules:
- (2026-12-11 round, two reviewers, 84 models: 43 passed, 41 fixed.) A matt black never looks
  black under the game's head-on light: its specular floor equals the walls' albedo and it reads
  tan. Dark glass, bores and openings are therefore GLOSSY black (roughness 0.1): black with one
  small glint. `Metal`'s 'dark' layer does this now.
- Chamfer strips on a low-poly stone box bake as rows of dark dashes. Use `low_box(...,
  chamfer=0)` for stone; the normal map carries the rounded edge.
- The bake only sees what is in front of the nearest high-poly surface: detail set back inside
  a solid casing (the furnace's coals) bakes as the casing. Build such things proud of the face.
- A thin shell (bucket, bell lip) displaced along its normals crosses itself and bakes black
  slits: dent it along a fixed axis instead.
- Rock: bedding drawn as contour lines reads as wood grain. `_rock()` in walls_c now makes
  broken planes from the polygonal-stone generator.
- Small pale props near the player (wedge, keys, hatch) need albedo two to three times darker
  than furniture, or they read as plastic.
- A secret door must not have a frame; a pile must have height; a blank sheet needs its drawing
  visible at 2 m.
- Done later the same day: the worker's head, grating treads on walkway-end, and the arches:
  their ring stones were boxes, which overlap on the underside and gape on top; `stone(...,
  r_mid=)` in props_h now tapers each into a wedge (204 triangles per arch).
- Second review of the three figures (2026-12-11): hunter 6.5/10, lurker 5 to 6.5, worker 6 far
  and 3 close. Its points, applied the same day: claws uneven and bone-coloured, the hunter's
  skull paler than anything else on it, its collar low on the neck, paler rags; the lurker's
  head lying on its shoulder, uneven dim eyes, an off-white sack, purple hands and feet
  (`livid` spheres in `skin_mat`), curled fingers, the cut rope down to the hip; the worker's
  eyes sunk, nose and lips reduced, pale matt skin, blue suit, one flat bandage instead of
  rings, creases broken up (even rings read as a tyre man), buttons instead of a hose.
  Not done: the hunter's barrel ribs and waist, the lurker's feet.
- Wood: 30-40% darker than first tried, greyer, matt, finer grain, dirt at the floor, dust on tops.
- Glass is opaque in the game: near-black tinted body, very low roughness, thin dust film, liquid as
  a dark-to-light gradient with no marbling.
- Bones must be the palest thing in the scene, rough not waxy, with joint shapes (ball, paired
  knuckles), not plain tubes.
- Bake cage must be larger than the deepest chip or relief, or the miss bakes black.
- The preview's low view (camera under the light) makes table and altar tops look black; that is
  the game's light sitting 15 cm below the eye, not a texture fault. Judge at eye height 1.48 m.

Service Wing surfaces (`_lib/walls_b.py`): `service-concrete` is board-marked concrete with tie-rod
holes weeping rust and a works-green painted dado to 1.16 m; `service-tile` is black quarry tile,
eight to the metre. The game today only loads `service-concrete-*` and `service-tile-*` texture
sets onto generated geometry (js/industrial.js); the panel OBJs are there if it switches to
panels. View props in the wing with `&wall=service-concrete&floorm=service-tile`.

Wall and floor generators (`_lib/walls.py`):
- `masonry()` coursed blocks (walls; `wrap_y=True` for floor slabs; `bounds`, `edge_joint=False` and a
  length function for brick), `break_slabs()` cracks, `tint_blocks()` colour, `weather()`
  dirt/damp/moss/soot/salt (`floor=True` for floors).
- `stone_wall()` + `crypt_wall()` are the approved dungeon wall: do not change their output (it was
  fingerprinted before `masonry()` was extended and is identical).
- Floors are 45 mm thick (flat back face) so the game's exact fit does not stretch the relief.
- Tile edges were measured: the difference across the seam equals the difference between
  neighbouring pixels inside the tile (colour and normal, both axes for floors, x for walls).

Panel variants: `crypt_wall_variant()` in walls.py builds crypt-wall-b and crypt-wall-c with the
same stones in the same places as the approved crypt-wall (so every joint meets its neighbour)
but other tints, stains, damp and moss (`wseed` of `stone_wall`), blended back to the original
within 4 cm of the panel edge. The three can be mixed panel by panel; the game has to pick one
per panel. Preview: `?m=crypt-wall&mix=crypt-wall-b,crypt-wall-c`. The same is done for
cistern-wall-b and tower-wall-b (walls_c `_panel`), the brick wall-b and wall-c (walls.py
`panel(name, make, wseed)`) and service-concrete-b and -c (walls_b; boards, fins and tie holes
stay, spalls, paint and stains move) and cave-wall-b (walls_c; the rock stays, seeps, lime and
moss move).

Known limits, told to the user:
- One 1 m panel repeated along a corridor can always be spotted when you look for it. A real cure
  is 2-3 panel variants chosen per cell on the game side; the generator can make them (other seeds).
- The held torch is 0.4 m from the game light and reads pale whatever its colour.
- The game leaves 3 mm gaps between panels and tiles (0.997 scale); they show as dark hairlines.
- Wall-mounted props (torch, plaque) are placed by the game about 2-4 cm off the wall face.
- The game draws `key`, `tomb`, `service-door` and the potions in one flat colour and ignores their
  textures; only their shape shows until the loader is changed.

Second review (2026-12-10), all applied the same day (kept as a record of what the reviewer looks for):
- key: darker brass with near-black tarnish in the recesses, thinner bit with two or three wards.
  Cause of the flat look: `edge_mask` radius 3 mm covers a whole key; use about 1 mm for small things.
- service-key: dark gunmetal (same edge-mask cause makes it pale), round the tally (24 segments on
  the game mesh), solid bit with ward cuts, punch marks instead of the three bars.
- skeleton: black shards on the ribs (bake cage 3.5 mm is smaller than the rib offset: use 6 mm),
  dirtier bones with stained joints, a patch of dirt or rotted cloth under it.
- boulder: make it a pile of 5-7 angular blocks with a rubble skirt and pale fresh-break faces.
- crypt-bonfire: grey angular sooted stones, glow only on faces turned to the fire, embers in an
  ash bed, not on the log sides, logs as collapsed charred stubs, scorch ring on the floor.
- under-altar: two black dashes left on the slab edge, pale tallow candles with wicks (keep under
  5 cm or the uniform fit shrinks the altar), darker dried blood in the bowl and channel.
- tomb: the gabled lid reads as a tilted slab from the front: use a flat moulded slab pushed askew
  with a skull and bones visible inside; lid the same value as the chest; black specks round the
  rosettes come from the chest surface poking through the relief panel (raise the panel 5 mm).
- optional polish: breaker (bigger paint chips, darker green, one zigzag on the warning plate, dark
  glass, conduit elbowed into the wall), locker (pressed door panels, rust low down, thicker
  handles), door (green enamel frame and kick plate, thicker bare-steel bars, dark keyhole).
- `chip()` in props_d was fixed (one direction per chip); it used to fold edges and bake black.
- Flat sheets on the floor (shroud, grit, ash) must face up: use `face_up()` in props_d. Facing
  down, the baked normals point into the floor and the game renders the sheet black.
- Small things within about 1 m of the player (the floating keys) look pale whatever their
  texture: that is the game's light, not the albedo.
- Sizes are fixed by the game's placement boxes, so "make it taller" advice cannot be followed.

Monsters (`_lib/monsters.py`). The user's verdict on the first versions (2026-12-10): "the monsters
are not scary enough". What changed, and what the reviewer said makes them read as toys:
- No balls anywhere: sphere joints, bead knuckles, a row of round spine knobs and round buttocks
  read as an animatronic. Joints are now uneven bone ends (short tubes), fingers are waisted
  phalanges, spine knobs are uneven ovals.
- Value: hunter near black (albedo 0.0005-0.004), lurker cold grey; bone shows pale through the
  skin (`mark_bone` writes a vertex attribute from the clay that stood for bone), eye sockets and
  nose are painted black (`pits`), mouths near-black red (`mouth`), black slaver below (`drool`).
  Blood-red patches looked like paint: keep them few and dark brown-red.
- Faces: a real skull (`skull_clay`, from props_d.skull_shape) added in the last fuse so it stays
  sharp, far too big for the neck, tilted; eyes are 4.6 mm sparks deep in the sockets.
- Hunter: stoops, torso twisted, left arm lunging at the player, right arm cocked high, jaw
  dropped 42 degrees and skewed, needle teeth, claws. Lurker: tall, jawless blind skull lolling
  42 degrees, one shoulder dropped, a gash from collar bone to navel cut out of the chest
  (boolean) with two rows of uneven rib-fangs, one arm past the knee, the other hand flat on
  the wall with long thin fingers. They must differ in value, eye colour (orange-red / cold
  white) and hands (claws / long fingers).
- Detail pass (user: "much better but more details would be better"): the skin material gained
  healed slashes, clusters of boils, raised veins, stronger sinew and cracked, pitted, stained
  bone (bump strength 1.5); and each creature wears things with their own materials, passed to
  `assemble(gear=...)`: hunter an iron collar and a wrist shackle trailing chain and sacking rags
  on a rope belt; lurker a noose with its cut tail, iron spikes driven into the shoulders and
  strings of flesh across the chest gash. Gear must be placed with care: anything stray widens
  the bounding box and the exact fit squeezes the whole creature.
- Colour pass (user: "add colour to it, skull, they look similar (they shouldn't)"): the two must
  not share a head or a palette. Hunter: burnt red-brown hide, yellowed ivory skull, fresh blood
  round the teeth and on the lunging hand, orange-red eyes. Lurker: no skull at all, a burlap sack
  over the head tied with the noose (`sack_head`, `sack_mat`), two cold white points through the
  weave, drowned blue-green skin with purple mottling, crimson chest gash. `skin_mat` takes
  `mottle`, `gore` and `slaver` colours for this.
- The sack's stains (vertex attribute 'stain' under the eyes and mouth) were first baked so
  soft that the game's light washed them out; they are now thresholded to a hard-edged soaked
  patch, near black. Check a faint effect in the colour PNG before assuming it failed.
- Screenshots: `_lib/shot.sh <model> key=query ...` (headless browser, needs the server on 8137).
- Backup: the user wants the textures committed to the private repo KuranV/ABC as work goes on,
  and nothing but `ClaudeTextures/` touched there. Copy this folder into `~/ABC/ClaudeTextures`
  with rsync, add only that folder, commit, `git pull --rebase`, push. Another session commits
  sounds in the same working copy. Files over 100 MB need Git LFS (three blends are listed in
  that repo's root .gitattributes): keep new blend files under that size. Stone built with
  props_d `block()` gets huge when `edge` is small on a long stone (a 2 m slab at edge=0.012
  saved a 430 MB blend); use edge 0.02-0.03 for anything over half a metre.
- Method: clay. Balls and tubes fused by voxel remesh and smoothed in three stages (masses 5 mm,
  bone-under-skin 3.5 mm, hands/feet/sinews/skull 2.4 mm), then decimated to the game mesh.
  One fused skin; `split_parts()` cuts it at shoulder and hip and gives each face to the nearest
  limb axis; limbs are exported capped as `<name>-arm-l|arm-r|leg-l|leg-r.obj` with the pivot at
  the origin (left and right are the creature's own). The build log prints the triangle count of
  each part; they should be roughly even left to right.
- Each model is stretched to fill its box exactly, so poses must fill width and depth.
- Blender's Pointiness saturates on voxel meshes: do not use it in the skin material.
- The Playwright browser tool lost its browser (version mismatch); screenshots are taken with
  the headless shell in `~/.cache/ms-playwright/chromium_headless_shell-*/` instead:
  `chrome-headless-shell --no-sandbox --window-size=960,600 --enable-unsafe-swiftshader
  --use-angle=swiftshader --virtual-time-budget=25000 --screenshot=out.png "<page url>"`.
  Monster views used: `v=a`, `v=b`, `v=d`, `v=b&yaw=1.1`, `v=b&yaw=3.14`,
  `cam=0.45,1.5,1.3&look=0.5,1.5,0.3`.

Service Wing fixtures (`_lib/props_f.py`, built on the `Metal` class in props_e, which now also
has a 'glow' layer for lamp glass and pilot lights and a 'white' layer for ceramic). These are new
names, not in the game's placement table; the preview page shows each at the size it was modelled
(table in preview.js) and hangs wall fixtures at a sensible height (`fixedAt`, or `&y=`).
Sizes follow js/industrial.js where the game draws the thing today (lamp 0.52 x 0.22 x 0.075 under
the ceiling, pipe 75 mm at 1.88 m, collar about 0.1 m). Moving parts: service-camera (bracket,
head: pivot on the bracket pin), service-terminal (body, screen: a flat quad to draw the feed
on), service-shutter (frame, curtain: origin at the middle of its bottom edge),
service-shutter-box (body, lamp, button-up, button-down). The lamp glass, the terminal's first
pilot light and the shutter box's lamp have emissive maps.

Shared pickups and tools (`_lib/props_g.py`): key-bronze (the same key in verdigrised bronze),
stone-throw, map-fragment (stands upright so its face shows while it turns), door-wedge and
door-wedge-snapped, noise-decoy (parts body, key), lantern (one model for the hand and the floor;
parts body, bail; the glass has an emissive map and the game adds the flame), oil-flask,
ladder-wood and ladder-iron (1 m sections that stack, rungs every 0.25 m), trap-plate.

Castle and dungeon set (`_lib/props_h.py`): door-wood (oak plank door with a bronze lock; parts
frame, leaf hung on the hinge side), portcullis (parts frame, gate with its origin at the foot),
gate-chain (0.53 m section), gate-pulley (parts cheek, wheel), gate-lever (parts mount, lever),
stone-arch (round, keystone) and under-arch (pointed, basalt; same size as the game's
`under-arch` box). Door, portcullis and arches fill one corridor opening, 0.93-0.95 x 2.07 m.

More tiling surfaces (`_lib/walls_c.py`): crypt-ceiling (smoked slabs with lime teats),
castle-ceiling (oak joists and boards), cave-wall / cave-floor / cave-ceiling (bedded slate, wet
seams; `_rock()` is the shared generator), cistern-wall (black-green below a tide line at 0.72 m,
pale crust on the line) and cistern-floor (flags with standing water). Ceilings are floor-type
tiles; the game has to turn them over. View a set with `&wall=cave-wall&floorm=cave-floor`.

Cave and shrine props (`_lib/props_i.py`): cave-outcrop, cave-rubble, secret-door (coursed blocks
in a rough frame; parts frame, door hung on one side), sliding-slab (parts frame, slab with its
origin at the foot), shortcut-lever (an iron ring on a chain let into a stone boss; parts boss,
pull), route-plaque (blank tablet, the game draws the sign). Known blemish: cave-wall shows a
few black slivers at grazing angles close up (relief steeper than the panel mesh follows).

Flooded Cistern set (`_lib/props_j.py`): walkway-straight (1.0 x 0.8 m grating, deck at 0.4 m),
walkway-corner (0.8 m square), walkway-end (half deck and two treads down), walkway-railing (1 m),
stone-steps, cistern-pump (parts body, wheel), water-gauge (parts board, float), intake-grate,
drain-outlet, sluice-gate (parts frame, gate with its origin at the foot), cistern-arch (the
round arch in wet stone). Notes: a black opening that faces the player's light never looks
black in the game (the material's specular floor); recess it behind bars or a rim instead. A few
dark dashes remain on the nosing of the stone steps (also seen on other chamfered stone edges);
the cause is not found, a wider bake margin (now 32 px in ctlib) did not remove them.

Bell Tower set (`_lib/props_k.py`, wall in walls_c): tower-wall (pale ashlar, one putlog hole),
belfry-arch (pointed), spiral-step (tread and its slice of the centre post; twelve to a turn,
0.19 m rise, 30 degrees, radius 0.5 m) and spiral-handrail (one step's length), tower-bell (parts
bell with headstock swinging on the gudgeons, clapper), bell-rope (parts beam, rope), ladder-caged
(1 m section with a safety hoop), hanging-metal (parts hook, load).

Campaign props (`_lib/props_l.py`): field-log (ledger open on a reading desk), archive-vault
(parts body, lid, latch), archive-relay (knife switch; parts box, blade; pilot light emissive),
maintenance-cage (parts cage, handle), escape-hatch (parts curb, lid), observation-grille (parts
plate, cover), barricade and barricade-collapsed, and three evidence sheets that stand upright
like the map: paper-sketch (charcoal strokes), paper-roster (ruled ledger), paper-survey
(blueprint). `paper_mat()` draws marks but never writing.

Iron Foundry set (`_lib/props_m.py`, floor in walls_c): foundry-grating (tiling floor),
foundry-furnace (parts body, door; the fire is emissive), foundry-lift (parts frame, platform,
crank), transfer-gate (parts frame, gate), puddle and bootprints (thin flat sheets),
inspection-mirror (a pickup; the 'mirror' layer of `Metal` is as near a mirror as the game's
material goes).

The wounded worker (`worker()` in monsters.py) is built like the monsters: one fused skin, limbs
marked as parts (body, arm-l, arm-r, leg-l, leg-r), 0.62 x 0.46 x 1.72 m. Boiler suit, flat cap
and boots are one material with sphere masks for skin, leather and wool (`worker_mat`); the
stick, belt and leg bandage are gear. The head is a real skull (`skull_clay`, narrowed) with a
jaw, cheeks, eyeballs under lids, nose, lips and ears added as clay. Lesson: a three-point neck
whose middle point is not between its ends makes a lump beside the jaw.

Every entry of MODEL_CHECKLIST.md now has a model. What is left is quality: the fresh-agent
review of everything marked "review pending", then fixes.

Review history of the figures and wall variants (2026-12-11), each round by a fresh reader:
- Second review: hunter 6.5/10, lurker 5 to 6.5, worker 6 far and 3 close. Applied: uneven
  claws, a paler skull, the collar low on the neck; the lurker's head lying on its shoulder, dim
  uneven eyes, an off-white sack, purple hands and feet (`livid` spheres in `skin_mat`), curled
  fingers; the worker's eyes sunk, smaller nose and lips, pale matt skin, blue suit, one flat
  bandage instead of rings, creases broken up (even rings read as a tyre man), buttons.
- Third review (a stricter reader: hunter 5/10, lurker 4 to 6, worker 5 far and 3 close).
  Applied: hunter pelvis as a shallow basin, bent thin waist, hip crests as blades, thinner
  ribs, dark horn claws (only the skull is ivory), smaller eye blotches, shorter teeth, a real
  loincloth of paler rags; lurker sack with a half-matt brown-black soak (glossy read as a
  helmet, fully matt washed out), 32-sided game mesh, a short crooked rope end, dry skin; worker
  head larger, cap no wider than the head, slimmer neck, smaller hands, fist closed on the
  stick, stronger blue.
- Walls in the third review: no colour step between variants anywhere. Tells fixed: flat tan
  patches on the cave wall (the bake missing where relief was too deep: 0.04 down to 0.027),
  the tower's putlog hole (removed), the same rust streak under every concrete tie hole (now
  varies per hole and per variant). Tells left: one small square stone on the crypt wall, the
  cistern's identical waterline, and the joint layout itself beyond the first panel or two.
- Still weak: the worker's lower face close up; hunter and lurker share tube limbs.
- Working rules learned the hard way: after a chain of text replacements check the file was
  written before building (a failed match aborts before the write); in the shell write
  `check || exit 1` on its own line, because `check && wait; build` builds anyway; never run two
  builds of one model at once.

Fourth round (2026-12-11, after the user's go-ahead on the three open points):
- Relaid wall variants: `masonry(..., relay=<int>)` in walls.py lays the stones of every course
  afresh while keeping the courses, the stone that crosses the panel edge and every joint within
  17 cm of it. crypt-wall-b and -c, tower-wall-b and cistern-wall-b are now relaid as well as
  re-weathered and still mix with their originals without a seam. The relay keeps every joint
  within `relay_zone` of the edge and fills each stretch between kept joints with new stones
  scaled to fit, so it also works for brick: wall-b and wall-c use relay_zone 0.08 with a
  narrower blend (`panel(..., blend=(0.02, 0.07))`). cave-wall-b uses `flagstones(relay=)`:
  stones within a third of the width from each side stay, the middle is laid afresh. Only the
  concrete is not relaid (its boards are regular; its tells were spalls and streaks).
- Lurker: a heavy slack body (arm radii 0.082 to 0.036, thighs 0.125, a dropped belly) so its
  outline is unlike the hunter's starved one.
- Worker: thinner jaw line, small flat chin, no collar rolls.
- None of this round has been reviewed.

Fourth review (2026-12-11): hunter 6 far and 5 close, lurker 4.5 and 5.5, worker 6 and 3.5. Brick
variants: clean, no readable repeat. On every other wall the repeat is now given away only by
what sits on the seam itself, which all variants share. Rule: keep the seam strip bland.
Applied: tower and cistern walls built with `edge_joint=False` (no joints on the seam; they
stacked into a column) and their stains reseeded per variant; no concrete spalls within 5 cm of
the seam, rust streaks of different lengths. Left: the crypt wall's narrow top-course stone at
the seam (that panel is user-approved) and one crack junction on the cave seam. A real cure
needs two kinds of edge and game logic to match them.
Figures, applied: hunter body ashen grey with the skull the lightest value, matt dark claws
(`horn_mat(gloss=)`), ten narrow rag strips; lurker without the black slaver on the belly, a
darker gash so the teeth show at range, the right arm groping forward instead of flat on the
wall, the sack's soak lower (round the mouth), the rope end down the back; worker deeper blue,
whiter bandage, thicker stick. Not done: a larger head for the worker (its features are placed
in fixed head coordinates), toes-down feet for the lurker, a carved skull for the hunter.
Reviewers have contradicted each other on the worker's hands; do not chase every remark.

Jointed limbs (user, 2026-12-11: "give for the monsters knees so I can animate them moving (same
for hands)"). hunter, lurker and worker now export every limb twice: whole, as before
(`<name>-arm-l.obj`, pivot at the shoulder), and as three bones with a joint between them:
  arm-l-upper (pivot shoulder) > arm-l-fore (pivot elbow) > arm-l-hand (pivot wrist)
  leg-l-thigh (pivot hip) > leg-l-shin (pivot knee) > leg-l-foot (pivot ankle or hock)
and the same for -r (left and right are the figure's own). Each bone's OBJ has its joint at the
origin and its cut ends closed. `<name>-parts.json` gives for each part `file`, `pivot` (in the
whole model's OBJ coordinates: x right, y up, z to the front) and `parent`; a bone's place
relative to its parent is its pivot minus the parent's pivot. To rig: one group per bone at
that offset inside its parent's group, the bone's mesh inside it, then turn the groups. The
front is +z, so a turn about x by a negative angle swings a limb forward. Claws, shackle,
bandage and the worker's stick ride on the right bone. Use either the whole limbs or the bones,
never both. Code: `seg_of()` and `split_parts()` in monsters.py (face attribute 'seg'),
`export_parts()` in ctlib. Test in the preview: `?m=hunter&walk` animates a walk cycle,
`&walk=<radians>` holds one phase (`rigged()` and `walk()` in preview.js show how to build the
hierarchy in three.js). Walk mode opens on the 1.7 m view: from 3.3 m the user took it for
static. `node _lib/live.mjs <url>` checks a page in real time (three frames 0.6 s apart and any
script errors); `shot.sh` runs on fake time and cannot show animation. Triangles with the joint cuts: hunter 18866, lurker 19892, worker 16820.

Power plant set (2026-12-11). The user sent three references for the plant and said "continue on
the powerplant": (1) a turbine hall in cool grey-blue steel and concrete: lattice trusses,
H-columns, catwalks with rails, big lagged pipes with flanges, three pressure vessels in cages,
a ribbed generator casing, control desks, strip lights; (2) an olive bomb with yellow bands, red
marks and yellow-and-black trefoil signs; (3) a white reactor hall with a round vessel, a stair
tower with yellow handrails, tanks on skids. They were given in the chat, not as files to keep.
Palette taken from them (props_n.py): STEEL grey-blue, LAG white-grey, safety YELLOW, RED, OLIVE.
Models (`_lib/props_n.py`, on `Metal`, which now has 'paint2' and 'paint3' layers for a second and
third enamel): plant-column, plant-truss (1 m, under the ceiling), plant-rail (yellow), plant-pipe
(1 m lagged main for a wall), plant-riser (parts pipe, wheel), plant-vessel (caged, wall),
plant-tank (on a skid), plant-console (one pilot light emissive), plant-generator, plant-reactor
(fills a cell, floor to ceiling), plant-warhead (on a cradle, 0.99 m long), plant-drum,
plant-hazard-sign, plant-striplight (emissive tube). Helpers there: `turned()` (lathe along any
axis), `capsule()`, `trefoil()` with `on_cyl()` to lay the hazard sign on a curved surface as a
thin sheet that bakes onto it. Added after the review: plant-cable-tray and plant-duct (under the
ceiling), plant-pipe-bundle (four pipes up a wall, one a red fire main), plant-catwalk (grating
at 0.4 m with yellow rails) and plant-ceiling (ribbed steel deck; view with `&ceilm=plant-ceiling`).
Review of the first pass (6 passed, 10 fixed) and what it taught:
- Cream enamel read warm and clean; LAG is now a cold dirty grey-white and every plant model
  gets more rust and grime by default. Only the hazard yellow and oxide red carry colour.
- A lathed flange needs its inner radius on the game mesh too, or it renders as a hollow hoop.
- `Metal.plate` no longer chamfers the game mesh (the strips baked as dark dashes). Older Metal
  models keep their dashes until they are rebuilt.
- A sign sheet laid on a curved body must clear the high-poly surface by about a centimetre: the
  body's spline bulges past the coarse profile and buried half the warhead's disc.
- Deep ribs on a 24 x 24 tile mesh leave unbaked pale stripes: the deck's ribs are 12 mm deep.
- Things under the ceiling hang 0.6 m from the player's light: make them very dark.
Surfaces (walls_b): plant-wall and plant-wall-b (the concrete
generator with a grey-blue dado under a yellow line), plant-floor (sealed screed, saw cuts on the
tile edge). View: `&wall=plant-wall&mix=plant-wall-b&floorm=plant-floor`. No lettering anywhere.

Plant, everyday props (user, 2026-12-11: "now make doors, wardrobe... with this theme", then
"make there also instead of torches on wall lights that are flickering"). `_lib/props_o.py`:
plant-door (bulkhead door; parts frame, leaf hung on the left, wheel on its spindle),
plant-wardrobe (switchgear cabinet to hide in; parts body, door-l, door-r; same box as the other
wardrobes, front toward -y like service-locker), plant-portal (doorway frame), plant-table
(workbench), plant-chair, plant-box (transit crate), plant-key (hangs upright), plant-helmet,
plant-flask, plant-toolbox, plant-extinguisher (wall), plant-geiger (pilot lamp emissive),
plant-lamp (caged bulkhead lamp, the torch's place on the wall) and plant-wall-strip (wall tube
light). Helpers: `stripes()` (diagonal hazard bars as a sheet over a yellow plate), `wheel()`.
Flicker: `preview/flicker.js` exports `flicker(t, seed, kind)`, brightness 0 to about 1 for time
t, stateless (same inputs, same value), kind 'tube' (stutters and goes out) or 'bulb' (dips);
multiply the lamp's emissive intensity and its point light by it. The preview does this for
plant-lamp, plant-wall-strip and plant-striplight and turns the player's own light down to 12%
so it shows (`&steady` stops it, `&flicker=<seconds>` holds one moment, `&own=1` keeps the
player's light). The flicker and the light are code: the game has to adopt them.

Keeper, the plant's monster (user: "now make new monster for the plant theme"). `keeper()` in
monsters.py: the last man of the last shift in his protective suit. Hood, gas mask with two
glowing green lenses, canister, ribbed hose to a filter box strapped on the chest; growths with
glowing veins burst through the suit on his left shoulder and back; black gauntlets and boots;
he stoops, reaches with the left hand and drags a flanged pipe in the right. Box 0.95 x 0.78 x
1.96, jointed limbs like the others (the pipe rides on the right hand). Kept apart from the
other two by shape and colour: hunter starved and ashen with an ivory skull, lurker heavy and
blue-grey with a sack head, keeper bulky in dull yellow-olive rubber with green light.
Materials: `suit_mat` (growth, rubber and rip spheres; the veins' glow goes to the emissive
map), `lens_mat`, `rubber_mat`. Lessons: suit roughness 0.5 read as bronze, 0.8 to 0.94 reads
as rubber; hi-poly-only detail such as the lenses must lie within about 6 mm of the skin or the
bake misses it, so the mask has lens housings in the skin itself; warp the vein pattern well.

Keeper after its review (first version scored 5/10 at 3.3 m and 3.5 at 1.7 m: "a smooth clay
mannequin with owl eyes offering a handshake"). Rebuilt: the limbs are plain sleeves and trouser
legs (the arm()/leg() cores and muscle are replaced by two tubes each) and the trunk is one bag
with no waist, with folds pushed in across every joint; head thrust forward and down; the
growth shoulder rides high and the growths also come over the collar and up the hood; the free
hand hangs hooked; the pipe trails behind; flat boots. Mask: small lenses set wide, one dead
(glossy black), one lit dirty yellow-green; canister hung to the side; a corrugated hose in a
slack loop into the side of a small filter box with a grille; straps, belt, taped cuffs, one
worn yellow arm band. Lessons: a hoop's game mesh needs enough segments that its chords never
dip inside the suit (R 0.24 needs 20), otherwise it bakes with black dashes at every chord, and
it must clear the cloth's folds; rubber at roughness 0.8 read as tan cloth and at 0.42 as
chrome, 0.5 reads as rubber; hose ribs need a path sampled finer than the ribs (160 points).
Open: the rigid knee shows a torn edge in mid-stride (same limit as the other figures).
`&own=<0..1>` in the preview now dims the player's light for any model (keeper-dark.png).

Plant props review (2026-12-11, one fresh reviewer, 18 props not reviewed before): SHIP door,
wardrobe, portal, table, toolbox, extinguisher, wall-strip, flask, cable-tray, pipe-bundle,
catwalk; FIX chair, box, lamp, key, helmet, geiger, duct. Fixes applied and browser-checked,
not re-reviewed: chair (stout legs, foot ring, three-facet back pad on two bent tubes), box
(latches stood outside the bake cage and baked as black holes: cage 0.018), lamp (guard and hoop
are real geometry, rounder dome; a bulb now browns out to about a third in flicker.js), key
(round bow, stepped bit, large red tag), helmet (brighter yellow, round brim, one ridge in the
outline, dark inside), geiger (lit dial, knobs and lamp on the front, yellow band, probe moved
to the back), duct (galvanised grey-blue, joints and grille box as real geometry). Left as
they were (reviewer's minor notes on SHIP items): door wheel thin, portal's foot wedges, table
top dark, toolbox washes pink when lit close, wall-strip's conduit stub, flask large, cable
tray's straight cables, catwalk rails clean. The key is still not seen from 3.3 m: a 20 cm
pickup needs the game's own highlight.

Gallery: `python3 _lib/gallery.py` writes `preview/gallery.html`, every model with its triangle
count, parts and screenshots (open http://127.0.0.1:8137/ClaudeTextures/preview/gallery.html).
Run it again after new screenshots.

To do, in order:
1. Get the user's verdict on the redesigned monsters and act on it.
2. Monsters: hunter, lurker (2048 textures, under 20k triangles). Measure `.local-art/hunter.obj`
   and `lurker.obj` first (placement boxes .97 x 1.90 x .75 and .98 x 1.97 x .78, exact fit).
3. Fresh-agent review of the Service Wing set (walls_b, props_f), then fix.
4. The rest of MODEL_CHECKLIST.md (list above). The user was asked for two or three power-plant
   reference pictures; none received yet.

Procedural panels (2026-12-11, after the Blender agent stopped): `_lib/procedural.py` builds
service-ceiling (board-formed concrete: six shuttering boards, tie holes, damp patches, a hairline
crack), foundry-ceiling (four riveted iron deck plates, soot, rust), foundry-wall and foundry-wall-b
(firebrick in running bond on a bolted cast-iron skirting, soot rising to the top; B adds an iron tie
strap and a scorch bloom), and foundry-crank (cast-iron lift winch: bolted base plate, column, gear
drum on an axle, a five-spoked handwheel with a grip, built from cylinders, boxes and a torus). No Blender: the maps are painted in numpy (tileable value noise, height
field to a tangent-space normal map) and the mesh is a grid displaced by the height field, with the
same bounds, facing and UV layout as the Blender panels. Run `python3 _lib/procedural.py [name]`.
