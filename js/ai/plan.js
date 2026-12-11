// Ambush planning from the learned model (AI-004, AI-005, AI-008).
// The creature forecasts the explorer's route several legal moves ahead and waits just past a
// turn the explorer reliably takes, preferring forks where another way also reaches the exit.
// It only chooses spots it reaches before the explorer would, judged by travel time, and it
// approaches without crossing the explorer's earlier trail.
import { odds, forecast, isDecision, dkey } from './memory.js';
import { astar, pathCost } from '../core/pathfind.js';

export const PLAN = {
  reliable: 0.6,       // route odds that count as a turn the explorer reliably takes
  early: 0.5,          // seconds early that lets the creature settle and breathe
  margin: 2.5,         // hold past the explorer's due time
  holdMax: 14,         // finite limit on any hold
  areaCommit: 5,       // short commitment when no spot exists
};

// Estimate travel time along a list of cells at a speed (m/s); links cost their climb time.
export function travelTimes(level, cells, speed) {
  const times = [0];
  const nb = [];
  for (let i = 1; i < cells.length; i++) {
    const step = level.neighbors(cells[i - 1], null, nb).find(n => n.to === cells[i]);
    const cost = step ? (step.link ? step.cost * 0.6 : step.cost) : 1;
    times.push(times[i - 1] + cost / speed);
  }
  return times;
}

// opts: {model, level, creature:{cell, speed}, explorer:{prev, cell, speed}, phase, horizon,
//        exit, trail:Set of earlier trail cells, kind:'hunter'|'lurker'}
export function planAmbush(opts) {
  const { model, level, creature, explorer, phase = 'escape', horizon = 4, exit = -1, trail = new Set() } = opts;
  const fc = forecast(model, level, explorer.prev, explorer.cell, phase, Math.max(horizon, 4), { maxCells: 160, minCells: opts.reach ?? (horizon >= 8 ? 60 : 40) });
  const route = fc.cells;
  if (route.length < 3) return { spot: null, reason: 'no player route forecast', forecast: fc };
  const eta = travelTimes(level, route, explorer.speed);
  const indexOf = new Map(route.map((c, i) => [c, i]));
  const penalty = new Map();
  for (const c of trail) penalty.set(c, 40);   // approach without crossing the earlier trail
  const candidates = [];
  for (const step of fc.steps) {
    if (step.p < PLAN.reliable) continue;
    const iTurn = indexOf.get(step.cell);
    if (iTurn == null) continue;
    // just past the turn: one or two cells beyond the chosen next cell
    for (const ahead of [1, 2]) {
      const iSpot = iTurn + ahead;
      if (iSpot >= route.length) break;
      const spot = route[iSpot];
      if (!level.walkable(spot, { kind: 'creature' }) || isDecision(level, spot) && ahead === 2) continue;
      const path = astar(level, creature.cell, spot, { agent: { kind: 'creature' }, penalty, maxExpand: 6000 });
      if (!path) continue;
      const crosses = path.some(c => trail.has(c) && c !== spot);
      if (crosses) continue;
      const tCreature = pathCost(level, path, { kind: 'creature' }) / creature.speed;
      const tExplorer = eta[iSpot];
      if (tCreature > tExplorer) continue;     // would arrive at the last moment or late: a chase
      const fork = forkHasAlternative(level, step, spot, exit);
      candidates.push({ spot, turn: step.cell, from: step.prev, next: step.next, p: step.p, options: step.options,
        path, tCreature, tExplorer, slack: tExplorer - tCreature, fork, ahead });
    }
  }
  if (!candidates.length) {
    return { spot: null, reason: fc.steps.length ? 'no reachable spot before the explorer' : 'no player route forecast', forecast: fc };
  }
  // Within each kind of spot, prefer one reached at least half a second early.
  const rank = c => (c.fork ? 0 : 2) + (c.slack >= PLAN.early ? 0 : 1);
  candidates.sort((a, b) => rank(a) - rank(b) || b.p - a.p || a.tExplorer - b.tExplorer);
  const best = candidates[0];
  const hold = Math.min(PLAN.holdMax, best.tExplorer + PLAN.margin);
  return {
    spot: best.spot, turn: best.turn, from: best.from, next: best.next, p: best.p, options: best.options,
    path: best.path, hold, eta: best.tExplorer, slack: best.slack, fork: best.fork,
    reason: best.fork ? 'waits past a reliable turn with another way out' : 'waits past a reliable turn',
    forecast: fc,
  };
}

// Does another way from the fork also reach the exit without passing the spot?
function forkHasAlternative(level, step, spot, exit) {
  if (exit < 0) return false;
  const forbid = new Set([spot, step.next]);
  for (const o of step.options) {
    if (o.next === step.next || o.next === step.prev) continue;
    const path = astar(level, o.next, exit, { forbid: new Set([...forbid, step.cell]), maxExpand: 4000 });
    if (path) return true;
  }
  return false;
}

// When no spot exists: the most likely area along the forecast, without a long commitment
export function likelyArea(model, level, explorer, phase) {
  const fc = forecast(model, level, explorer.prev, explorer.cell, phase, 6, { maxCells: 60 });
  const c = fc.cells[Math.min(fc.cells.length - 1, 8)];
  return { cell: c, commit: PLAN.areaCommit, forecast: fc };
}

// AI-008: old claw marks just past up to three reliable post-key turns, spread from the
// first to the deepest learned turn, preferring forks with another way to the exit.
export function clawMarks(model, level, keyCell, exit, runIndex) {
  if (runIndex < 3 || keyCell < 0) return [];
  // walk the learned escape route from the key
  const sides = level.openSides(keyCell);
  let best = null;
  for (const first of sides) {
    const fc = forecast(model, level, keyCell, first, 'escape', 12, { maxCells: 200 });
    if (!best || fc.steps.length > best.steps.length) best = fc;
    // prefer the route the explorer actually takes from the key (strongest first move)
  }
  const fromKey = odds(model, level, keyCell, keyCell, 'escape');
  void fromKey;
  if (!best) return [];
  const turns = best.steps.filter(s => s.p >= PLAN.reliable && level.openSides(s.cell).length >= 3);
  if (!turns.length) return [];
  const scored = turns.map((s, i) => ({ s, i, fork: forkHasAlternative(level, s, s.next, exit) }));
  const pick = [];
  const forks = scored.filter(t => t.fork), rest = scored.filter(t => !t.fork);
  const pool = forks.length >= 3 ? forks : [...forks, ...rest];
  pool.sort((a, b) => a.i - b.i);
  if (pool.length <= 3) pick.push(...pool);
  else {
    pick.push(pool[0], pool[Math.floor((pool.length - 1) / 2)], pool[pool.length - 1]);
  }
  return pick.map(({ s }) => ({ cell: s.next, turn: s.cell, from: s.prev, p: s.p, kind: 'old' }));
}

// Relative direction labels for the Monster's Mind view (REP-007)
export function relativeLabel(level, from, at, to) {
  const [ax, ay, af] = level.xyf(from), [bx, by, bf] = level.xyf(at), [cx, cy, cf] = level.xyf(to);
  if (cf !== bf) return cf > bf ? 'up' : 'down';
  if (af !== bf || (ax === bx && ay === by)) return compass(cx - bx, cy - by);
  const ix = bx - ax, iy = by - ay, ox = cx - bx, oy = cy - by;
  const cross = ix * oy - iy * ox, dot = ix * ox + iy * oy;
  if (dot > 0) return 'straight';
  if (dot < 0) return 'back';
  return cross > 0 ? 'right' : 'left';
}
export function compass(dx, dy) {
  if (Math.abs(dx) > Math.abs(dy)) return dx > 0 ? 'east' : 'west';
  return dy > 0 ? 'south' : 'north';
}
export { dkey };
