import { ok, eq } from './assert.mjs';
import { weekKey, weekSeed, validWeek, contribution, validateContribution, handleEveryone, memoryStore, freshRecord, EVERYONE_DIFFICULTY, LIMITS } from '../js/share/everyone.js';
import { generateDungeon } from '../js/maps/dungeon.js';
import { Sim } from '../js/game/sim.js';
import { Pilot } from '../bots/pilot.js';
import { odds } from '../js/ai/memory.js';

function runTo(sim, pilot, goal, maxT = 600) {
  pilot.go(goal);
  while (!sim.outcome && sim.t < maxT) {
    if (pilot.done) { if (sim.player.cell === goal) return true; pilot.go(goal); }
    sim.update(0.05, pilot.input()); sim.out.length = 0;
  }
  return sim.player.cell === goal;
}
// a real escape on this week's shared dungeon, captures off
function escapeRun(week) {
  const L = generateDungeon({ seed: weekSeed(week), difficulty: EVERYONE_DIFFICULTY });
  const sim = new Sim({ level: L, options: { creatures: ['hunter'], captures: false } });
  const pilot = new Pilot(sim);
  runTo(sim, pilot, L.meta.keyCell); runTo(sim, pilot, L.meta.exit);
  return { sim, L };
}
const NOW = new Date('2026-12-11T12:00:00Z');

test('EVR-001: ISO week keys and a stable layout seed per week', () => {
  eq(weekKey(new Date('2026-12-11T12:00:00Z')), '2026-W50');
  eq(weekKey(new Date('2026-01-01T00:00:00Z')), '2026-W01');
  eq(weekKey(new Date('2027-01-01T00:00:00Z')), '2026-W53');
  eq(weekKey(new Date('2026-12-14T00:00:00Z')), '2026-W51', 'a new dungeon on Monday');
  ok(validWeek('2026-W50') && !validWeek('2026-50'), 'week format');
  eq(weekSeed('2026-W50'), weekSeed('2026-W50')); ok(weekSeed('2026-W50') !== weekSeed('2026-W51'), 'weeks differ');
});

test('EVR-001: a real escape contributes valid data; the server trains the shared model and counts the run', async () => {
  const week = weekKey(NOW);
  const { sim, L } = escapeRun(week);
  eq(sim.outcome, 'escape', 'bot escaped');
  const c = JSON.parse(JSON.stringify(contribution(sim, week)));
  ok(c.seen.length > 3, 'decisions recorded');
  const v = validateContribution(c, week);
  ok(v.ok, `valid: ${v.error}`);
  const store = memoryStore();
  const first = await handleEveryone({ method: 'GET', path: '/api/everyone', client: 'a' }, store, NOW);
  eq(first.status, 200); eq(first.data.runs, 0); eq(first.data.seed, weekSeed(week));
  const post = await handleEveryone({ method: 'POST', path: '/api/everyone/run', body: JSON.stringify(c), client: 'a' }, store, NOW);
  eq(post.status, 200, JSON.stringify(post.data)); eq(post.data.you, 1); eq(post.data.escapes, 1); ok(post.data.best > 0, 'fastest time');
  const after = await handleEveryone({ method: 'GET', path: '/api/everyone', client: 'b' }, store, NOW);
  eq(after.data.runs, 1);
  // the shared model now prefers the turn the run took at its first escape decision
  const d = c.seen.find(s => s.phase === 'escape') ?? c.seen[0];
  const [prev, cell] = d.key.split('>').map(Number);
  const o = odds(after.data.model, L, prev, cell, d.phase);
  eq(o[0].next, d.next, 'the crowd model learned the turn');
});

test('EVR-001: the server rejects malformed, foreign-week, oversized and too-frequent runs', async () => {
  const week = weekKey(NOW);
  const good = { week, seen: [{ key: '10>11', next: 12, phase: 'explore' }], cells: [10, 11, 12], hides: [], regions: { r1: 5 }, habits: { hiding: 0.5 }, outcome: 'escape', time: 60 };
  ok(validateContribution(good, week).ok, 'baseline valid');
  const bad = [
    { ...good, week: '2026-W01' }, { ...good, outcome: 'won' }, { ...good, time: 2 }, { ...good, seen: [{ key: 'x', next: 1, phase: 'explore' }] },
    { ...good, seen: [{ key: '1>2', next: -4, phase: 'explore' }] }, { ...good, cells: [1.5] }, { ...good, habits: { evil: 1 } }, { ...good, habits: { hiding: 7 } },
    { ...good, regions: { '<script>': 1 } }, { ...good, seen: Array(LIMITS.seen + 1).fill(good.seen[0]) }, null, [],
  ];
  for (const b of bad) ok(!validateContribution(b, week).ok, `rejected ${JSON.stringify(b)?.slice(0, 60)}`);
  const store = memoryStore();
  const r = await handleEveryone({ method: 'POST', path: '/api/everyone/run', body: '{nope', client: 'c' }, store, NOW);
  eq(r.status, 400);
  const big = await handleEveryone({ method: 'POST', path: '/api/everyone/run', body: 'x'.repeat(LIMITS.bodyBytes + 1), client: 'c' }, store, NOW);
  eq(big.status, 413);
  for (let i = 0; i < LIMITS.runsPerHour; i++) eq((await handleEveryone({ method: 'POST', path: '/api/everyone/run', body: JSON.stringify(good), client: 'c' }, store, NOW)).status, 200);
  eq((await handleEveryone({ method: 'POST', path: '/api/everyone/run', body: JSON.stringify(good), client: 'c' }, store, NOW)).status, 429, 'rate limited');
  eq((await handleEveryone({ method: 'POST', path: '/api/everyone/run', body: JSON.stringify(good), client: 'd' }, store, NOW)).status, 200, 'other networks still welcome');
  eq((await handleEveryone({ method: 'GET', path: '/api/nothing', client: 'c' }, store, NOW)).status, 404);
});

test('EVR-001: concurrent runs are both counted (optimistic retry)', async () => {
  const week = weekKey(NOW);
  const base = memoryStore();
  // a store that loses the first write race once
  let raced = false;
  const store = { ...base, async put(r, prev) { if (!raced) { raced = true; const other = freshRecord(week); other.runs = 1; await base.put(other, 0); return false; } return base.put(r, prev); } };
  const good = { week, seen: [], cells: [1], hides: [], regions: {}, habits: {}, outcome: 'capture', time: 30 };
  const r = await handleEveryone({ method: 'POST', path: '/api/everyone/run', body: JSON.stringify(good), client: 'e' }, store, NOW);
  eq(r.status, 200); eq(r.data.runs, 2, 'retried on top of the other run');
});
