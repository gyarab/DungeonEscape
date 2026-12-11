// A* over the layered grid (AI-001). Options: agent kind, a penalty per cell (for example
// to avoid crossing the explorer's earlier trail), forbidden cells and an expansion cap.
import { heapPush, heapPop } from './grid.js';

export function astar(level, start, goal, opts = {}) {
  if (start < 0 || goal < 0) return null;
  if (start === goal) return [start];
  const { agent = null, penalty = null, forbid = null, maxExpand = 20000 } = opts;
  const [gx, gy, gf] = level.xyf(goal);
  const h = id => { const [x, y, f] = level.xyf(id); return Math.abs(x - gx) + Math.abs(y - gy) + Math.abs(f - gf) * 4; };
  const g = new Map([[start, 0]]);
  const came = new Map();
  const heap = [[h(start), start]];
  const closed = new Set();
  const nb = [];
  let expanded = 0;
  while (heap.length) {
    const [, id] = heapPop(heap);
    if (id === goal) {
      const path = [id];
      let c = id;
      while (came.has(c)) { c = came.get(c); path.push(c); }
      return path.reverse();
    }
    if (closed.has(id)) continue;
    closed.add(id);
    if (++expanded > maxExpand) break;
    const base = g.get(id);
    for (const { to, cost } of level.neighbors(id, agent, nb)) {
      if (forbid && forbid.has(to) && to !== goal) continue;
      const extra = penalty ? (penalty.get?.(to) ?? penalty[to] ?? 0) : 0;
      const ng = base + cost + extra;
      if (ng < (g.get(to) ?? Infinity)) {
        g.set(to, ng); came.set(to, id);
        heapPush(heap, [ng + h(to), to]);
      }
    }
  }
  return null;
}

export function pathCost(level, path, agent = null) {
  let total = 0;
  const nb = [];
  for (let i = 1; i < path.length; i++) {
    const step = level.neighbors(path[i - 1], agent, nb).find(n => n.to === path[i]);
    total += step ? step.cost : 1;
  }
  return total;
}
