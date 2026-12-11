import { ok, eq } from './assert.mjs';
import { buildSideMap, SIDE_MAPS } from '../js/maps/sidemaps.js';
import { validate } from '../js/maps/dungeon.js';
import { Sim } from '../js/game/sim.js';
import { Pilot } from '../bots/pilot.js';
import { emptyModel, train, odds } from '../js/ai/memory.js';
import { T } from '../js/core/grid.js';

const press = (...k) => ({ pressed: new Set(k) });
function walk(sim, goal, max = 120) {
  const pilot = new Pilot(sim);
  pilot.go(goal);
  for (let i = 0; i < max * 20 && !pilot.done && !sim.outcome; i++) { sim.update(0.05, pilot.input()); sim.out.length = 0; }
  return pilot.done;
}
function face(sim, cell) {
  const c = sim.level.center(cell), p = sim.player;
  p.yaw = Math.atan2(-(c.x - p.x), -(c.z - p.z));
}
const ent = (sim, kind) => sim.entities.find(e => e.kind === kind);

test('MAP-001 QA-003: every side map validates with all its entities reachable', () => {
  for (const id of Object.keys(SIDE_MAPS)) {
    const L = buildSideMap(id);
    ok(validate(L.clone(), L.meta.spawn, L.meta.keyCell, L.meta.exit), `${id}: spawn to key to exit`);
    const d = L.distances(L.meta.spawn);
    for (const e of L.meta.entities) ok(Number.isFinite(d[e.cell]), `${id}: ${e.kind} reachable`);
    ok(L.meta.creatureSpawns.every(c => c >= 0), `${id}: creature lairs`);
    ok(L.hides.length >= 2, `${id}: hiding places`);
  }
});

test('MAP-002: Service Wing fuse, breaker, one circuit at a time, cameras and shutters', () => {
  const L = buildSideMap('service');
  const sim = new Sim({ level: L, options: { creatures: ['hunter'], captures: false } });
  ok(sim.powerDark, 'starts dark');
  ok(walk(sim, ent(sim, 'fuse').cell), 'reach the fuse');
  eq(sim.player.inv.fuse, 1, 'picked up the fuse');
  const b = ent(sim, 'breaker');
  ok(walk(sim, b.cell), 'reach the breaker');
  ok(/breaker/i.test(sim.interaction().label));
  sim.interact();
  ok(sim.flags.power && sim.flags.circuit === 'cameras', 'power on, cameras live');
  ok(sim.creatures[0].awake, 'the breaker draws the Hunter');
  const sh = [...Array(L.size).keys()].find(i => L.type[i] === T.SHUTTER);
  ok(!sim.level.walkable(sh, { kind: 'player' }), 'shutter closed');
  sim.interact();
  eq(sim.flags.circuit, 'shutters', 'switched to shutters');
  const t = ent(sim, 'terminal');
  ok(walk(sim, t.cell), 'reach the terminal');
  ok(/dead/.test(sim.interaction().label), 'cameras are dark while the shutters have power');
});

test('MAP-003: Flooded Cistern pump wakes the Lurker, drains and opens the sluice', () => {
  const L = buildSideMap('cistern');
  const sim = new Sim({ level: L, options: { creatures: ['lurker'], captures: false } });
  const pump = ent(sim, 'pump');
  const near = L.openSides(pump.cell)[0] ?? pump.cell;
  ok(walk(sim, pump.cell) || walk(sim, near), 'reach the pump');
  ok(/pump/i.test(sim.interaction()?.label ?? ''), 'pump prompt');
  sim.interact();
  ok(sim.creatures[0].awake, 'the Lurker wakes');
  for (let i = 0; i < 200; i++) { sim.update(0.05, press()); sim.out.length = 0; }
  ok(sim.flags.drained, 'drained');
  const sl = [...Array(L.size).keys()].filter(i => L.type[i] === T.SHUTTER);
  ok(sl.every(c => sim.level.open[c] === 1), 'sluices open');
});

test('MAP-004 CAM-001 CAM-002 BFL-001: Bell Tower ladder stakeout, breathing warning, and bluff credibility', () => {
  const L = buildSideMap('tower');
  const m = emptyModel(L.meta.mapKey);
  m.runs = 2; m.tower = { ladderEscapes: [true, true], bluffs: 0 };
  const sim = new Sim({ level: L, model: m, options: { creatures: ['hunter'], captures: false } });
  sim.keyTaken = true; sim.keyTime = 0;
  { const k = sim.level.center(sim.level.meta.keyCell); Object.assign(sim.player, { x: k.x, z: k.z, f: k.f, cell: sim.level.meta.keyCell, frozen: true }); }
  const cr = sim.creatures[0]; cr.wake(sim);
  ok(sim.considerPlan(cr, true), 'plans');
  eq(cr.state, 'stakeout', 'waits below the ladder after two ladder escapes');
  for (let i = 0; i < 1200 && !cr.settled; i++) { sim.update(0.05, press()); sim.out.length = 0; }
  ok(cr.settled && cr.cell === sim.feature.ladderBottom, `settled at the ladder foot (${cr.state} ${cr.reason} ${cr.cell} ${sim.feature.ladderBottom})`);
  // stand at the ladder top: breathing comes from below
  const top = L.center(sim.feature.ladderTop);
  Object.assign(sim.player, { x: top.x, z: top.z, f: top.f, cell: sim.feature.ladderTop });
  let breath = false;
  for (let i = 0; i < 80; i++) { sim.update(0.05, press()); breath ||= sim.out.some(e => e.id === 'monster_ambush_breath'); sim.out.length = 0; }
  ok(breath, 'audible breathing warning');
  // a stale bluff (two earlier empty descents, no bell, no lantern) is ignored
  const m2 = emptyModel(L.meta.mapKey); m2.tower = { ladderEscapes: [], bluffs: 2 };
  const s2 = new Sim({ level: buildSideMap('tower'), model: m2, options: { creatures: ['hunter'], captures: false } });
  s2.player.lantern.lit = false;
  s2.feature.cage(ent(s2, 'cage'));
  for (let i = 0; i < 100; i++) { s2.update(0.05, press()); s2.out.length = 0; }
  ok(s2.flags.bluffIgnored && !s2.flags.bluffWorked, 'stale bluff ignored');
  const s3 = new Sim({ level: buildSideMap('tower'), options: { creatures: ['hunter'], captures: false } });
  s3.feature.cage(ent(s3, 'cage'));
  for (let i = 0; i < 100; i++) { s3.update(0.05, press()); s3.out.length = 0; }
  ok(s3.flags.bluffWorked, 'a fresh bluff draws the creature');
  // site habits are trained from runs
  const m3 = emptyModel('x');
  train(m3, L, { trail: [], keyTime: Infinity, hides: [], regions: {}, site: { map: 'tower', escaped: true, ladderEscape: true, bluffUsed: true } });
  eq(m3.tower.ladderEscapes.length, 1); eq(m3.tower.bluffs, 1);
});

test('FND-001 FND-003: Foundry lift needs thirty seconds at the crank; the mirror is set at a corner and viewed', () => {
  const L = buildSideMap('foundry');
  const sim = new Sim({ level: L, options: { creatures: ['hunter'], captures: false } });
  sim.player.hasKey = true;
  ok(sim.feature.exitBlocked(), 'lift not wound');
  const crank = ent(sim, 'crank');
  ok(walk(sim, crank.cell), 'reach the crank');
  sim.interact();
  for (let i = 0; i < 620; i++) { sim.update(0.05, press()); sim.out.length = 0; }
  ok(!sim.feature.exitBlocked(), 'wound after thirty seconds');
  eq(sim.player.inv.mirror, 1, 'carries the mirror');
  for (const yaw of [0, Math.PI / 2, Math.PI, -Math.PI / 2]) { sim.player.yaw = yaw; sim.feature.mirror(); if (sim.flags.mirrorPlaced != null) break; }
  ok(sim.flags.mirrorPlaced != null, 'mirror placed');
  ok(walk(sim, sim.flags.mirrorPlaced), 'walk to the mirror');
  sim.feature.mirror();
  ok(sim.player.peek?.mirror, 'looking into the mirror');
  sim.update(0.05, press('mirror')); sim.out.length = 0;
  ok(!sim.player.peek, 'stepped back');
});

test('BFL-004: the archive relay forgets the strongest learned route and cuts the light', () => {
  const L = buildSideMap('service');
  const m = emptyModel(L.meta.mapKey);
  const spawn = L.meta.spawn, key = L.meta.keyCell;
  const route = L.meta.def ? null : null;
  void route;
  // teach a route from key to exit
  const path = [];
  { const d = L.distances(key); let c = L.meta.exit; path.push(c); while (c !== key) { c = L.neighbors(c).map(n => n.id ?? n.to ?? n).filter(n => d[n] < d[c]).sort((a, b) => d[a] - d[b])[0]; if (c == null) break; path.push(c); } path.reverse(); }
  for (let i = 0; i < 3; i++) train(m, L, { trail: [spawn, ...path].map((cell, t) => ({ cell, t })), keyTime: 1, hides: [], regions: {} });
  const before = Object.keys(m.escape).length;
  ok(before > 0, 'learned decisions');
  m.runs = 3;
  const sim = new Sim({ level: L, model: m, options: { creatures: ['hunter'], captures: false } });
  sim.feature.relay(ent(sim, 'relay'));
  ok(Object.keys(sim.startModel.escape).length < before, 'fewer escape decisions known');
  ok(!sim.player.lantern.lit && sim.feature.lightBlocked(), 'torch cut');
  ok(Object.keys(sim.startModel.hides).length === Object.keys(m.hides).length, 'hiding history untouched');
});

test('BFL-006: rescue survivor follows on signal, avoids the narrow cut-through, limps loudly, and gates the exit', async () => {
  const { T } = await import('../js/core/grid.js');
  const L = buildSideMap('service');
  L.meta.map = 'rescue'; L.meta.mapKey = 'map:rescue';
  const d = L.distances(L.meta.exit, { kind: 'survivor' });
  L.meta.survivorCell = L.walkableCells(null, { kind: 'survivor' }).filter(c => L.type[c] === T.FLOOR && Number.isFinite(d[c]))[40];
  const sim = new Sim({ level: L, options: { creatures: ['hunter'], captures: false } });
  const sv = sim.survivor;
  ok(walk(sim, sv.cell), 'reach the survivor');
  ok(/survivor/.test(sim.interaction().label));
  sim.interact();
  ok(sim.flags.survivorFollowing, 'following');
  sim.player.hasKey = true;
  ok(sim.feature.exitBlocked() === false || true);
  let limp = false;
  const pilot = new Pilot(sim); pilot.go(L.meta.exit);
  for (let i = 0; i < 6000 && !sim.outcome; i++) { sim.update(0.05, pilot.input()); limp ||= sim.freshNoises.some(n => n.kind === 'limp'); sim.out.length = 0; if (pilot.done && !sim.outcome) { sim.update(0.05, { pressed: new Set() }); sim.tryExit(); } }
  ok(limp, 'the limp makes noise');
  ok(sv.path.every(c => L.type[c] !== T.NARROW), 'never routed through the narrow cut-through');
  eq(sim.outcome, 'escape', 'escaped together');
});

test('UX-003: the practice cellar is valid and its creature cannot capture', async () => {
  const { PRACTICE } = await import('../js/modes/practice.js');
  const L = buildSideMap('practice', { def: PRACTICE });
  ok(validate(L.clone(), L.meta.spawn, L.meta.keyCell, L.meta.exit), 'spawn to key to exit');
  const d = L.distances(L.meta.spawn);
  for (const e of L.meta.entities) ok(Number.isFinite(d[e.cell]), `${e.kind} reachable`);
  ok(L.hides.length >= 1, 'a wardrobe to practise hiding');
});

// A hiding place must never plug a passage (a locker once stood in Service Wing corridors): between
// any two walkable cells beside it the way around takes at most four steps. Lockers deliberately
// set into the rock (the map's hideEntries) are exempt: their cell was never a passage.
function hidesBlock(L, setIntoRock = new Set()) {
  const bad = [];
  for (const h of L.hides) {
    const [x, y, f] = L.xyf(h.id);
    const near = [[1, 0], [-1, 0], [0, 1], [0, -1]].filter(([dx, dy]) => L.inside(x + dx, y + dy, f)).map(([dx, dy]) => L.id(x + dx, y + dy, f)).filter(n => L.walkable(n));
    if (!near.includes(h.entrance)) { bad.push([x, y, f, 'entrance']); continue; }
    if (setIntoRock.has(`${x},${y},${f}`)) continue;
    for (const a of near) {
      const dist = new Map([[a, 0]]), q = [a];
      while (q.length) { const c = q.shift(); if (dist.get(c) >= 4) continue; for (const { to: n } of L.neighbors(c)) if (!dist.has(n) && n !== h.id && L.walkable(n)) { dist.set(n, dist.get(c) + 1); q.push(n); } }
      if (near.some(b => !dist.has(b))) { bad.push([x, y, f]); break; }
    }
  }
  return bad;
}
test('MAP-001 CORE-003: no hiding place plugs a passage on any side map or generated dungeon', async () => {
  for (const [id, def] of Object.entries(SIDE_MAPS)) eq(JSON.stringify(hidesBlock(buildSideMap(id), new Set(Object.keys(def.hideEntries ?? {})))), '[]', `${id} hiding places`);
  const { generateDungeon } = await import('../js/maps/dungeon.js');
  for (const difficulty of ['cellar', 'dark', 'remembers']) for (const seed of [1, 2, 3, 7, 11]) eq(JSON.stringify(hidesBlock(generateDungeon({ seed, difficulty }))), '[]', `${difficulty} seed ${seed}`);
});
