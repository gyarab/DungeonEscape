import { ok, eq } from './assert.mjs';
import { runBot, summary } from '../bots/harness.mjs';
import { generateDungeon } from '../js/maps/dungeon.js';
import { routesFor, pickSeeds } from '../bots/routes.js';
import { emptyModel, train, odds, forecast } from '../js/ai/memory.js';
import { planAmbush } from '../js/ai/plan.js';
import { Sim } from '../js/game/sim.js';
import { Creature } from '../js/ai/creature.js';

const seeds = pickSeeds('dark').slice(0, 2);

test('QA-004 AI-006: repeating a route makes predictions more accurate within three to five attempts', () => {
  for (const seed of seeds) {
    const s = summary(runBot({ seed, difficulty: 'dark', bot: 'route', captures: false, attempts: 5 }));
    ok(s.splitOdds[0] < 0.6, `seed ${seed}: no knowledge at first (${s.splitOdds[0]})`);
    ok(s.splitOdds[3] >= 0.8 && s.splitOdds[4] >= s.splitOdds[2], `seed ${seed}: odds rise ${s.splitOdds}`);
    ok(s.accuracy[3] > s.accuracy[0], `seed ${seed}: four-step accuracy rises ${s.accuracy}`);
    ok(s.plansOnRoute.slice(1).reduce((a, b) => a + b, 0) > 0, `seed ${seed}: ambushes placed on the learned route`);
  }
});

test('QA-004 AI-006: switching habits makes the model adapt again', () => {
  const s = summary(runBot({ seed: seeds[0], difficulty: 'dark', bot: 'switch', captures: false, attempts: 9 }));
  ok(s.splitOdds[4] < 0.3, `odds for the new branch start low (${s.splitOdds[4]})`);
  ok(s.splitOdds[8] > 0.6, `and rise again (${s.splitOdds[8]})`);
  ok(s.splitOdds[8] > s.splitOdds[5], 'adaptation continues');
});

test('AI-003: unreached decisions fade four times more slowly than passed ones', () => {
  const L = generateDungeon({ seed: seeds[0], difficulty: 'dark' });
  const r = routesFor(L);
  const m = emptyModel(L.meta.mapKey);
  const full = [...r.toKey, ...r.a.slice(1)].map((cell, t) => ({ cell, t }));
  train(m, L, { trail: full, keyTime: r.toKey.length - 1, hides: [], regions: {} }, { retention: 0.8 });
  const k = `${r.split.prev}>${r.split.cell}`;
  const before = m.escape[k][r.split.a];
  // an early capture: the run never reaches the split
  train(m, L, { trail: r.toKey.slice(0, 5).map((cell, t) => ({ cell, t })), keyTime: Infinity, hides: [], regions: {} }, { retention: 0.8 });
  const after = m.escape[k][r.split.a];
  ok(Math.abs(after / before - 0.95) < 1e-6, `fades by 1-(0.2/4)=0.95, got ${after / before}`);
});

test('QA-004 AI-004: chosen ambush spots are reached before the explorer, by travel time', () => {
  const L = generateDungeon({ seed: seeds[1], difficulty: 'dark' });
  const r = routesFor(L);
  const m = emptyModel(L.meta.mapKey);
  for (let i = 0; i < 4; i++) train(m, L, { trail: [...r.toKey, ...r.a.slice(1)].map((cell, t) => ({ cell, t })), keyTime: r.toKey.length - 1, hides: [], regions: {} });
  let planned = 0;
  for (const c of L.walkableCells().filter((_, i) => i % 7 === 0)) {
    const p = planAmbush({ model: m, level: L, creature: { cell: c, speed: 2.4 }, explorer: { prev: r.toKey[r.toKey.length - 2], cell: L.meta.keyCell, speed: 2.15 }, phase: 'escape', horizon: 6, exit: L.meta.exit });
    if (!p.spot && p.spot !== 0) continue;
    planned++;
    ok(p.slack >= 0, 'never a spot it would reach late');
    ok(p.p >= 0.6, 'only reliable turns');
    ok(r.a.includes(p.spot), 'spot lies on the learned route');
    ok(p.hold <= 14, 'finite hold');
  }
  ok(planned > 3, `found plans from several places (${planned})`);
});

test('QA-008 AI-004: deterministic locker-search probe: the favourite spot is the one checked', () => {
  const L = generateDungeon({ seed: seeds[0], difficulty: 'dark' });
  const m = emptyModel(L.meta.mapKey);
  m.runs = 3;
  const fav = L.hides.find(h => L.xyf(h.id)[2] === 1);
  m.hides[fav.index] = 4;
  const sim = new Sim({ level: L, model: m, options: { creatures: ['hunter'] } });
  const cr = sim.creatures[0];
  cr.wake(sim);
  const origin = fav.entrance;
  const pick = sim.pickHideToCheck(cr, origin);
  eq(pick.index, fav.index, 'prefers the familiar spot');
  // and the check really happens
  cr.lastSeen = { cell: origin, t: sim.t };
  const c = L.center(origin); cr.x = c.x; cr.z = c.z; cr.cell = origin; cr.f = L.xyf(origin)[2];
  cr.state = 'search'; cr.path = []; cr.timer = 0;
  let checked = false;
  for (let i = 0; i < 400 && !checked; i++) { sim.update(0.05, { pressed: new Set() }); checked = sim.stats.lockerChecks.some(x => x.cell === fav.id); sim.out.length = 0; }
  ok(checked, 'creature rattled the favourite hiding place');
});

test('QA-008: the hiding bot builds a hiding preference that leads to checks', () => {
  const s = summary(runBot({ seed: seeds[0], difficulty: 'dark', bot: 'hide', captures: false, attempts: 4 }));
  ok(s.hidePref > 1, `hide preference learned (${s.hidePref})`);
  ok(s.checkedOccupied.slice(1).some(n => n > 0), `occupied spot checked on a later attempt (${s.checkedOccupied})`);
});
