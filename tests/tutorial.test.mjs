import { ok, eq } from './assert.mjs';
import fs from 'node:fs';
import { PRACTICE, STEPS } from '../js/modes/practice.js';
import { buildSideMap } from '../js/maps/sidemaps.js';
import { validate } from '../js/maps/dungeon.js';

test('UX-003: every tutorial step has keyboard and touch wording, a real touch button, and a reachable beacon', () => {
  const L = buildSideMap('practice', { def: PRACTICE });
  ok(validate(L) === true || validate(L)?.ok !== false, 'cellar validates');
  const html = fs.readFileSync(new URL('../index.html', import.meta.url), 'utf8');
  // reachable from the spawn
  const seen = new Set([L.meta.spawn]), q = [L.meta.spawn];
  while (q.length) { const c = q.shift(); for (const { to } of L.neighbors(c)) if (!seen.has(to) && L.walkable(to)) { seen.add(to); q.push(to); } }
  for (const s of STEPS) {
    ok(s.title && s.key && s.touch, `${s.title}: wording`);
    ok(!/\b(click|press [A-Z]\b|W A S D)/.test(s.touch), `${s.title}: touch wording has no keyboard words`);
    if (s.act) ok(html.includes(`data-act="${s.act}"`), `${s.title}: touch button ${s.act} exists`);
    const t = s.target?.(L);
    if (t != null) ok(seen.has(t), `${s.title}: beacon at a reachable cell`);
  }
  ok([...Array(L.size).keys()].some(i => L.type[i] === 2), 'a door for the wedge step');
  // the wardrobe sits in a one-sided alcove (it used to plug a passage)
  for (const h of L.hides) {
    const [x, y] = L.xyf(h.id);
    const open = [[1, 0], [-1, 0], [0, 1], [0, -1]].filter(([dx, dy]) => L.walkable(L.id(x + dx, y + dy, 0)));
    eq(open.length, 1, `wardrobe at ${x},${y} has one open side`);
  }
});

// Steps done before the card asks for them still count (a player ran through the door, took the
// stones and the key first, and the stone and door steps never ticked off).
test('UX-003: tutorial steps done out of order still count when their turn comes', async () => {
  const { Sim } = await import('../js/game/sim.js');
  const { track } = await import('../js/modes/practice.js');
  const L = buildSideMap('practice', { def: PRACTICE });
  const sim = new Sim({ level: L, options: { creatures: ['hunter'], captures: false } });
  const ev = {};
  const none = { move: { x: 0, z: 0 }, look: { yaw: 0, pitch: 0 }, held: new Set(), pressed: new Set() };
  const step = (n = 1) => { for (let i = 0; i < n; i++) { sim.update(1 / 60, none); track(sim, ev, L, 1 / 60); } };
  // walk cell by cell along a path so pickups trigger as in play
  const walk = cells => { for (const [x, y] of cells) { const c = L.center(L.id(x, y, 0)); sim.player.x = c.x; sim.player.z = c.z; step(2); } };
  const line = (x0, y0, x1, y1) => { const out = []; const dx = Math.sign(x1 - x0), dy = Math.sign(y1 - y0); let x = x0, y = y0; out.push([x, y]); while (x !== x1 || y !== y1) { if (x !== x1) x += dx; else y += dy; out.push([x, y]); } return out; };
  // spawn (2,1) → through the door (8,2) → stones (11,1) → key (12,9)
  walk([...line(2, 1, 8, 1), ...line(8, 2, 8, 3), [9, 3], [10, 3], [10, 2], [10, 1], [11, 1]]);
  walk([[10, 1], [10, 2], [10, 3], [11, 3], [11, 4], [11, 5], [11, 6], [11, 7], [12, 7], [13, 7], [13, 8], [13, 9], [12, 9]]);
  ok(sim.player.hasKey, 'took the key early');
  const done = STEPS.map(s => Boolean(s.done(sim, ev, L, 1 / 60, {})));
  const byTitle = Object.fromEntries(STEPS.map((s, i) => [s.title, done[i]]));
  ok(byTitle['Move and look'], 'walking counted');
  ok(byTitle['Doors'], 'the door counted though it was not asked for yet');
  ok(byTitle['Pick up stones'], 'the stones counted though picked up early');
  ok(byTitle['The gold key'], 'the key counted');
  ok(!byTitle['Your torch'] && !byTitle['Hide'], 'steps not done stay open');
});
