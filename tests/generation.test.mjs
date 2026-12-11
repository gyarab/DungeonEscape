import { ok, eq } from './assert.mjs';
import { generateDungeon, validate, roomDoors } from '../js/maps/dungeon.js';
import { T } from '../js/core/grid.js';

test('QA-001 CORE-001: spawn, key and exit mutually reachable across 200 seeds per difficulty, key far from spawn', () => {
  for (const difficulty of ['cellar', 'dark', 'remembers']) for (let seed = 0; seed < 200; seed++) {
    const L = generateDungeon({ seed, difficulty });
    ok(validate(L, L.meta.spawn, L.meta.keyCell, L.meta.exit), `${difficulty} ${seed} unreachable`);
    const d = L.distances(L.meta.spawn);
    ok(d[L.meta.keyCell] >= 18, `${difficulty} ${seed} key too close (${d[L.meta.keyCell]})`);
    eq(L.floors >= 2, true, 'at least two floors');
    eq(L.xyf(L.meta.keyCell)[2], 1, 'key on the upper floor');
  }
});

test('TECH-003: generation is deterministic per seed and layout 1 ignores rooms', () => {
  const a = generateDungeon({ seed: 42, difficulty: 'dark', layout: 2 }), b = generateDungeon({ seed: 42, difficulty: 'dark', layout: 2 });
  eq(Buffer.from(a.type).toString('hex'), Buffer.from(b.type).toString('hex'), 'same layout');
  const l1 = generateDungeon({ seed: 42, difficulty: 'dark', layout: 1 });
  eq(l1.meta.rooms.length, 0, 'layout 1 has no rooms');
  ok(l1.meta.mapKey.endsWith(':L1') && a.meta.mapKey.endsWith(':L2'), 'memory kept apart per layout version');
});

test('MAP-006: rooms have two or three per floor, two exits, a blocked centre and avoid start and shafts', () => {
  for (let seed = 0; seed < 60; seed++) {
    const L = generateDungeon({ seed, difficulty: 'dark' });
    for (let f = 0; f < L.floors; f++) {
      const rooms = L.meta.rooms.filter(r => r.f === f);
      ok(rooms.length >= 2 && rooms.length <= 3, `seed ${seed} floor ${f}: ${rooms.length} rooms`);
      for (const r of rooms) {
        ok([[3, 3], [5, 3], [3, 5], [5, 5]].some(([w, h]) => w === r.w && h === r.h), 'room size');
        eq(L.type[r.centre], T.BLOCK, 'centrepiece blocks the middle');
        ok(roomDoors(L, r).length >= 2, `seed ${seed}: room needs two exits`);
        for (const id of [L.meta.spawn, ...L.meta.links.stair, ...L.meta.links.ladder]) {
          const [x, y, rf] = L.xyf(id);
          ok(!(rf === f && x >= r.x && x < r.x + r.w && y >= r.y && y < r.y + r.h), 'room covers start or shaft');
        }
      }
    }
  }
});

test('CORE-004: optional shortcuts are locked and the main route never needs them; collapse preserves the route', () => {
  for (let seed = 0; seed < 80; seed++) {
    const L = generateDungeon({ seed, difficulty: 'remembers' });
    const c = L.clone();
    for (let id = 0; id < c.size; id++) if (c.type[id] === T.LOCKED || c.type[id] === T.SECRET) c.open[id] = 0;
    for (const ev of L.meta.events) if (ev.kind === 'collapse') c.type[ev.cell] = T.RUBBLE;
    ok(validate(c, L.meta.spawn, L.meta.keyCell, L.meta.exit), `seed ${seed}`);
  }
});

test('CORE-003: hiding places face a walkable entrance', () => {
  const L = generateDungeon({ seed: 9, difficulty: 'dark' });
  ok(L.hides.length >= 6, 'enough hiding places');
  for (const h of L.hides) { eq(L.type[h.id], T.HIDE); ok(L.walkable(h.entrance), 'entrance walkable'); }
});
