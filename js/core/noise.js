// Noise events (CORE-002): a source cell and a radius in metres. Hearing follows legal routes
// through the grid; closed doors and floor changes cost extra, so a sound behind a wall travels
// around it, and a sound on another floor must come through a stair or ladder.
import { T, heapPush, heapPop } from './grid.js';

export function makeNoise(cell, radius, kind, t, extra = {}) {
  return { cell, radius, kind, t, strength: extra.strength ?? radius, imitation: false, ...extra };
}

// Route distance a sound travels from source to listener, or Infinity beyond radius.
export function soundDistance(level, source, listener, radius) {
  if (source < 0 || listener < 0) return Infinity;
  if (source === listener) return 0;
  const dist = new Map([[source, 0]]);
  const heap = [[0, source]];
  const nb = [];
  while (heap.length) {
    const [d, id] = heapPop(heap);
    if (id === listener) return d;
    if (d > (dist.get(id) ?? Infinity)) continue;
    for (const { to, cost, link } of soundNeighbors(level, id, nb)) {
      const nd = d + cost + (link ? 3 : 0);
      if (nd > radius) continue;
      if (nd < (dist.get(to) ?? Infinity)) { dist.set(to, nd); heapPush(heap, [nd, to]); }
    }
  }
  return Infinity;
}

// Sound passes through every walkable cell and through closed doors (muffled) but not walls.
function soundNeighbors(level, id, out) {
  out.length = 0;
  const [x, y, f] = level.xyf(id);
  for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
    if (!level.inside(x + dx, y + dy, f)) continue;
    const n = level.id(x + dx, y + dy, f);
    const t = level.type[n];
    if (level.walkable(n) || t === T.BLOCK) out.push({ to: n, cost: 1, link: null });
    else if (t === T.DOOR || t === T.LOCKED || t === T.SHUTTER || t === T.HIDE) out.push({ to: n, cost: 3, link: null });
  }
  const links = level.links.get(id);
  if (links) for (const l of links) out.push({ to: l.to, cost: 1, link: l.kind });
  return out;
}
