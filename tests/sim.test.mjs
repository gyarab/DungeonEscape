import { ok, eq } from './assert.mjs';
import { generateDungeon } from '../js/maps/dungeon.js';
import { Sim } from '../js/game/sim.js';
import { Pilot } from '../bots/pilot.js';
import { T } from '../js/core/grid.js';
import { storage } from '../js/core/storage.js';

function runTo(sim, pilot, goal, maxT = 400) {
  pilot.go(goal);
  while (!sim.outcome && sim.t < maxT) {
    if (pilot.done) { if (sim.player.cell === goal) return true; pilot.go(goal); }
    sim.update(0.05, pilot.input()); sim.out.length = 0;
  }
  return sim.player.cell === goal;
}

test('QA-002: a full escape with captures disabled, on every difficulty', () => {
  for (const difficulty of ['cellar', 'dark', 'remembers']) for (const seed of [1, 2, 3]) {
    const L = generateDungeon({ seed, difficulty });
    const sim = new Sim({ level: L, options: { creatures: ['hunter', 'lurker'], captures: false } });
    const pilot = new Pilot(sim);
    ok(runTo(sim, pilot, L.meta.keyCell), `${difficulty} ${seed}: reached the key`);
    ok(sim.player.hasKey, 'took the key');
    ok(sim.creatures.every(c => c.awake), 'key wakes the creatures');
    runTo(sim, pilot, L.meta.exit);
    eq(sim.outcome, 'escape', `${difficulty} ${seed}`);
  }
});

test('QA-002 AI-001: a creature chases and captures a still player; no catch through walls or floors', () => {
  const L = generateDungeon({ seed: 5, difficulty: 'dark' });
  const sim = new Sim({ level: L, options: { creatures: ['hunter'] } });
  const cr = sim.creatures[0];
  cr.wake(sim);
  // put the creature on the far side of a wall from the player: no capture
  const p = sim.player;
  const [px, py, pf] = L.xyf(p.cell);
  let wallSide = -1;
  for (const [dx, dy] of [[2, 0], [-2, 0], [0, 2], [0, -2]]) {
    const mid = L.id(px + dx / 2, py + dy / 2, pf), far = L.id(px + dx, py + dy, pf);
    if (L.inside(px + dx, py + dy, pf) && L.type[mid] === T.WALL && L.walkable(far)) { wallSide = far; break; }
  }
  if (wallSide >= 0) {
    const c = L.center(wallSide);
    cr.x = c.x; cr.z = c.z; cr.cell = wallSide; cr.f = pf; cr.state = 'investigate'; cr.path = []; cr.pause = 5;
    p.x = (p.x + c.x) / 2 * 0 + p.x;
    sim.checkCaptures();
    eq(sim.outcome, null, 'no capture through a wall');
  }
  // other floor directly above: no capture
  const above = L.id(px, py, 1 - pf);
  cr.f = 1 - pf; cr.cell = above; cr.x = p.x; cr.z = p.z; cr.pause = 0;
  sim.checkCaptures();
  eq(sim.outcome, null, 'no capture between floors');
  // same corridor: it hunts the player down
  cr.f = pf; const c0 = L.center(p.cell); cr.x = c0.x + 0.3; cr.z = c0.z; cr.cell = p.cell;
  cr.lastSeen = { cell: p.cell, t: 0 }; cr.state = 'chase';
  for (let i = 0; i < 200 && !sim.outcome; i++) { sim.update(0.05, { pressed: new Set() }); sim.out.length = 0; }
  eq(sim.outcome, 'capture');
});

test('CORE-002: sprint drains stamina and is louder; sneak is slower and quieter', () => {
  const L = generateDungeon({ seed: 3, difficulty: 'cellar' });
  const make = () => new Sim({ level: L, options: { creatures: [] } });
  const a = make(), b = make();
  const noises = sim => { let r = 0; for (let i = 0; i < 60; i++) { sim.update(0.05, sim._in); for (const n of sim.freshNoises) r = Math.max(r, n.radius); sim.out.length = 0; } return r; };
  a._in = { forward: 1, sprint: true, yaw: a.player.yaw, pressed: new Set() };
  b._in = { forward: 1, sneak: true, yaw: b.player.yaw, pressed: new Set() };
  const ra = noises(a), rb = noises(b);
  ok(a.player.stamina < 100, 'stamina drains');
  ok(ra > rb, `sprint ${ra} louder than sneak ${rb}`);
});

test('CORE-005: spare oil restores 45 up to capacity; refilling requires holding the torch; lantern only picked up on its tile', () => {
  const L = generateDungeon({ seed: 4, difficulty: 'cellar' });
  const sim = new Sim({ level: L, loadout: ['spareOil', 'decoy'], options: { creatures: [] } });
  const p = sim.player;
  eq(p.inv.spareOil, 1); eq(p.inv.decoy, 1); eq(p.inv.wedge, 0);
  p.oil = 30;
  sim.update(0.05, { pressed: new Set(['setLantern']) });
  ok(!p.lantern.held, 'set down');
  sim.update(0.05, { pressed: new Set(['oil']) });
  eq(p.inv.spareOil, 1, 'cannot refill without the torch');
  sim.update(0.05, { pressed: new Set(['setLantern']) });
  ok(p.lantern.held, 'picked up on its tile');
  sim.update(0.05, { pressed: new Set(['oil']) });
  ok(Math.abs(p.oil - 75) < 0.2, 'restored 45');
});

test('TECH-004: storage failures fall back to memory', () => {
  storage._useBackend({ getItem() { throw new Error('blocked'); }, setItem() { throw new Error('full'); }, removeItem() { throw new Error('x'); }, key() { return null; }, length: 0 });
  storage.write('x', { a: 1 });
  eq(storage.read('x').a, 1, 'kept in memory');
  ok(!storage.available, 'reports unavailable');
  storage._useBackend(null);
});
