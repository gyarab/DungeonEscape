// Two genuinely different escapes from the key (via the stair and via the ladder shaft), the
// first split between them, and an alcove beside route A for the hiding bot (QA-012).
import { astar } from '../js/core/pathfind.js';
import { generateDungeon } from '../js/maps/dungeon.js';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export function routesFor(level) {
  const { keyCell: key, exit, spawn, links } = level.meta;
  const [sb, st] = links.stair, [lb, lt] = links.ladder;
  const agent = { kind: 'player' };
  const join = (...parts) => parts.reduce((acc, p) => (acc.length ? acc.concat(p.slice(1)) : p.slice()), []);
  const toKey = astar(level, spawn, key, { agent, forbid: new Set([lt, lb]) }) ?? astar(level, spawn, key, { agent });
  const a1 = astar(level, key, st, { agent, forbid: new Set([lt]) }), a2 = astar(level, sb, exit, { agent, forbid: new Set([lb]) });
  const b1 = astar(level, key, lt, { agent, forbid: new Set([st]) }), b2 = astar(level, lb, exit, { agent, forbid: new Set([sb]) });
  if (!a1 || !a2 || !b1 || !b2) return null;
  const a = join(a1, [st, sb], a2), b = join(b1, [lt, lb], b2);
  // first split: the last shared cell before the routes part
  let i = 0;
  while (i < a.length && i < b.length && a[i] === b[i]) i++;
  const split = i > 0 && i < a.length && i < b.length ? { cell: a[i - 1], prev: i > 1 ? a[i - 2] : toKey[toKey.length - 2], a: a[i], b: b[i] } : null;
  // hiding bot: the hiding place whose entrance lies closest to route A after the key
  let hide = null, best = Infinity;
  const onA = new Set(a);
  for (const h of level.hides) {
    if (!onA.has(h.entrance)) continue;
    const idx = a.indexOf(h.entrance);
    if (idx < 3) continue;
    if (idx < best) { best = idx; hide = h; }
  }
  const shared = a.filter(c => new Set(b).has(c)).length / Math.min(a.length, b.length);
  return { toKey, a, b, split, hide, shared };
}

// Seeds whose dungeons offer two genuinely different escapes (committed in seeds.json)
const here = path.dirname(fileURLToPath(import.meta.url));
export function pickSeeds(difficulty) {
  const file = path.join(here, 'seeds.json');
  const all = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : {};
  return all[difficulty] ?? [];
}
export function findSeeds(difficulty, count = 8, from = 1) {
  const out = [];
  for (let seed = from; out.length < count && seed < from + 400; seed++) {
    const L = generateDungeon({ seed, difficulty });
    const r = routesFor(L);
    // the split must be a real junction: not the key cell where one escape simply turns back
    const realSplit = r?.split && r.split.a !== r.split.prev && r.split.b !== r.split.prev;
    if (r && realSplit && r.hide && r.shared < 0.35 && Math.max(r.a.length, r.b.length) / Math.min(r.a.length, r.b.length) < 1.6) out.push(seed);
  }
  return out;
}
