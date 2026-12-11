#!/usr/bin/env node
// Exports everything the film draws from the real game: a committed bot seed's dungeon, the route
// bot's runs on it (production simulation, same pilot as bots/harness.mjs), what the creatures
// decided, the learned odds, and the harness averages. Nothing in presentation/data is hand-typed.
//   node presentation/tools/export-data.mjs
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { generateDungeon } from '../../js/maps/dungeon.js';
import { Sim, PLAYER } from '../../js/game/sim.js';
import { Pilot } from '../../bots/pilot.js';
import { emptyModel, train, odds, DEFAULT_LEARNING } from '../../js/ai/memory.js';
import { DIFFICULTIES, THEMES } from '../../js/maps/themes.js';
import { routesFor, pickSeeds } from '../../bots/routes.js';
import { runBot } from '../../bots/harness.mjs';
import { T, TYPE_NAMES } from '../../js/core/grid.js';
import { soundDistance } from '../../js/core/noise.js';
import { PLAN } from '../../js/ai/plan.js';
import { KINDS } from '../../js/ai/creature.js';
import { MAX_SPEED } from '../../js/share/leaderboard.js';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '../..');
const DIFF = 'dark', SEED = 1, DT = 1 / 60;
const d = DIFFICULTIES[DIFF];
const level = generateDungeon({ seed: SEED, difficulty: DIFF });
const routes = routesFor(level);
const xyf = c => level.xyf(c);
const r2 = v => Math.round(v * 100) / 100;

// ---- the dungeon ----
const CH = { [T.WALL]: '#', [T.FLOOR]: '.', [T.DOOR]: 'D', [T.STAIR]: 'S', [T.LADDER]: 'L', [T.HIDE]: 'H', [T.BLOCK]: 'B', [T.LOCKED]: 'K', [T.SECRET]: 'X', [T.EXIT]: 'E', [T.GATE]: 'G', [T.RUBBLE]: 'R', [T.VOID]: ' ' };
const floors = [];
for (let f = 0; f < level.floors; f++) {
  const rows = [];
  for (let y = 0; y < level.h; y++) { let s = ''; for (let x = 0; x < level.w; x++) s += CH[level.type[level.id(x, y, f)]] ?? '.'; rows.push(s); }
  floors.push(rows);
}
const decisionCells = [];
for (let id = 0; id < level.size; id++) if (level.walkable(id) && level.openSides(id).length >= 3) decisionCells.push(xyf(id));

// ---- the route bot's attempts (captures on), sampled ten times a second ----
let model = emptyModel(level.meta.mapKey);
const attempts = [];
const split = routes.split;
const splitOdds = m => odds(m, level, split.prev, split.cell, 'escape').map(o => ({ to: xyf(o.next), p: r2(o.p), count: r2(m.escape[split.prev + '>' + split.cell]?.[o.next] ?? 0) }));
for (let a = 0; a < 4; a++) {
  const before = splitOdds(model);
  const sim = new Sim({ level, model: JSON.parse(JSON.stringify(model)), difficulty: DIFF, loadout: ['decoy', 'wedge'], options: { creatures: d.creatures, pace: d.pace, captures: true, runIndex: model.runs } });
  const pilot = new Pilot(sim); const plan = [routes.toKey, routes.a]; let step = 0;
  const go = () => { const r = plan[step]; if (!r) return; const i = r.indexOf(sim.player.cell); pilot.go(r[r.length - 1], { route: i >= 0 ? r.slice(i) : null }); if (!pilot.route.length) pilot.go(r[r.length - 1]); };
  go();
  const samples = []; let n = 0;
  while (!sim.outcome && sim.t < 420) {
    if (pilot.done && plan[step]) { step++; go(); }
    sim.update(DT, pilot.input()); sim.out.length = 0;
    if (n++ % 6 === 0 || sim.outcome) samples.push([r2(sim.t), r2(sim.player.x), r2(sim.player.z), sim.player.f, ...sim.creatures.flatMap(c => [r2(c.x), r2(c.z), c.f, c.state])]);
  }
  attempts.push({
    attempt: a + 1, outcome: sim.outcome, time: r2(sim.t), keyTime: r2(sim.keyTime), endCell: xyf(sim.player.cell), captor: sim.results().captor ?? null,
    creatures: sim.creatures.map(c => c.kind), samples, splitOddsBefore: before,
    decisions: sim.rec.decisions.map(x => ({ t: r2(x.t), creature: x.creature ?? x.name ?? null, kind: x.kind, reason: x.reason, target: x.target != null ? xyf(x.target) : null })),
  });
  model = JSON.parse(JSON.stringify(model)); if (sim.model.checked) model.checked = sim.model.checked;
  train(model, level, sim.runRecord(), { rate: d.learning, retention: DEFAULT_LEARNING.retention });
}

// ---- how far a footstep carries (route distance through the grid), from the key cell ----
const stepSrc = fs.readFileSync(path.join(root, 'js/game/sim.js'), 'utf8').match(/const STEP = (\{[^;]+\});/);
const STEP = stepSrc ? Function('return ' + stepSrc[1])() : null;
const noiseFrom = routes.a[6];
const noise = {};
for (const gait of ['sneak', 'walk', 'sprint']) {
  const radius = STEP[gait][1]; const cells = [];
  for (let id = 0; id < level.size; id++) { if (!level.walkable(id) && level.type[id] !== T.DOOR) continue; const dist = soundDistance(level, noiseFrom, id, radius); if (dist !== Infinity) cells.push([...xyf(id), r2(dist)]); }
  noise[gait] = { radius, cells };
}

// ---- harness averages (three committed seeds per difficulty, nine attempts) ----
const harness = {};
for (const difficulty of Object.keys(DIFFICULTIES)) for (const bot of ['route', 'switch']) for (const captures of [false, true]) {
  const seeds = pickSeeds(difficulty).slice(0, 3);
  const runs = seeds.map(seed => runBot({ seed, difficulty, bot, captures }));
  const avg = k => Array.from({ length: 9 }, (_, i) => r2(runs.reduce((s, r) => s + (r.attempts[i][k] ?? 0), 0) / runs.length));
  harness[`${difficulty}/${bot}/${captures ? 'on' : 'off'}`] = {
    seeds, splitOdds: avg('splitOdds'), accuracy: avg('accuracy'),
    escapes: runs.reduce((s, r) => s + r.attempts.filter(a => a.outcome === 'escape').length, 0),
    captures: runs.reduce((s, r) => s + r.attempts.filter(a => a.outcome === 'capture').length, 0),
  };
}
// this seed's own nine attempts (odds at the first split, before each attempt)
const own = runBot({ seed: SEED, difficulty: DIFF, bot: 'route', captures: true });
const ownSwitch = runBot({ seed: SEED, difficulty: DIFF, bot: 'switch', captures: false });

// ---- three more generated dungeons (plans only) for the "it is all generated" moment ----
const gallery = [['cellar', 9], ['remembers', 5], ['dark', 9]].map(([difficulty, seed]) => {
  const lv = generateDungeon({ seed, difficulty }); const fl = [];
  for (let f = 0; f < lv.floors; f++) { const rows = []; for (let y = 0; y < lv.h; y++) { let s = ''; for (let x = 0; x < lv.w; x++) s += CH[lv.type[lv.id(x, y, f)]] ?? '.'; rows.push(s); } fl.push(rows); }
  return { difficulty, seed, w: lv.w, h: lv.h, floors: fl };
});

// ---- counts ----
const manifest = JSON.parse(fs.readFileSync(path.join(root, 'models/manifest.json'), 'utf8'));
const sounds = JSON.parse(fs.readFileSync(path.join(root, 'sounds/library.json'), 'utf8'));
const tris = [...fs.readFileSync(path.join(root, 'ASSETS.md'), 'utf8').matchAll(/\((\d+) triangles\)/g)].map(m => +m[1]).sort((a, b) => a - b);
let tests = null;
try { tests = +execFileSync(process.execPath, [path.join(root, 'tests/run.mjs')], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).match(/(\d+) passed, (\d+) failed/)?.[1]; } catch { /* reported as null */ }
let commits = null;
try { commits = +execFileSync('git', ['-C', root, 'rev-list', '--count', 'origin/main'], { encoding: 'utf8' }).trim(); } catch { /* not a checkout */ }
const jsLines = (function walk(dir) { return fs.readdirSync(dir, { withFileTypes: true }).reduce((s, e) => s + (e.isDirectory() ? walk(path.join(dir, e.name)) : e.name.endsWith('.js') ? fs.readFileSync(path.join(dir, e.name), 'utf8').split('\n').length - 1 : 0), 0); })(path.join(root, 'js'));

const out = {
  generated: 'presentation/tools/export-data.mjs', difficulty: DIFF, difficultyName: d.name, seed: SEED,
  level: { w: level.w, h: level.h, floors, floorNames: level.floorNames, spawn: xyf(level.meta.spawn), key: xyf(level.meta.keyCell), exit: xyf(level.meta.exit),
    stair: level.meta.links.stair.map(xyf), ladder: level.meta.links.ladder.map(xyf), hides: level.hides.map(h => ({ cell: xyf(h.id), entrance: xyf(h.entrance) })), decisionCells },
  routes: { toKey: routes.toKey.map(xyf), a: routes.a.map(xyf), b: routes.b.map(xyf), split: { cell: xyf(split.cell), prev: xyf(split.prev), a: xyf(split.a), b: xyf(split.b) } },
  gallery, attempts, noise: { from: xyf(noiseFrom), ...noise },
  own: { splitOdds: own.attempts.map(a => r2(a.splitOdds)), outcomes: own.attempts.map(a => a.outcome), times: own.attempts.map(a => a.time) },
  ownSwitch: { splitOdds: ownSwitch.attempts.map(a => r2(a.splitOdds)) },
  harness,
  sight: Object.fromEntries(Object.entries(KINDS).map(([k, v]) => [k, [v.sight, v.dark]])),
  constants: { reliable: PLAN.reliable, holdMax: PLAN.holdMax, retention: DEFAULT_LEARNING.retention, alpha: DEFAULT_LEARNING.alpha, walk: PLAYER.walk, sprint: PLAYER.sprint, maxSpeed: r2(MAX_SPEED), step: STEP },
  counts: { models: Object.keys(manifest.models).length, sounds: Object.keys(sounds.sounds).length, themes: Object.keys(THEMES).length, trianglesMedian: tris[tris.length >> 1], trianglesTotal: tris.reduce((a, b) => a + b, 0), tests, commits, jsLines },
};
fs.writeFileSync(path.join(here, '../data/film.json'), JSON.stringify(out));
console.log('wrote presentation/data/film.json', (JSON.stringify(out).length / 1024).toFixed(0) + ' KB');
console.log(JSON.stringify({ attempts: attempts.map(a => [a.attempt, a.outcome, a.time, a.keyTime, a.captor, a.splitOddsBefore.map(o => o.p).join('/')]), own: out.own, ownSwitch: out.ownSwitch, counts: out.counts, constants: out.constants, noise: Object.fromEntries(Object.entries(noise).map(([k, v]) => [k, [v.radius, v.cells.length]])) }, null, 0));
console.log(Object.entries(harness).map(([k, v]) => `${k}: ${v.splitOdds.join(' ')} | esc ${v.escapes} cap ${v.captures}`).join('\n'));
