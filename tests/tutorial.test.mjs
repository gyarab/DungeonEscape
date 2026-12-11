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
