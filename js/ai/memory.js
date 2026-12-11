// The creatures' learned model of the explorer (AI-003, AI-004, AI-006).
// A per-maze smoothed first-order Markov model over directed grid transitions at decision
// points (junctions and stair/ladder cells), with a separate table for the escape leg after
// the key, plus per-cell visit counts, hiding preferences and time per region.
// Pure data and arithmetic: no machine-learning dependency, runs in Node and the browser.

import { trainTraps } from "./traps.js";

export const DEFAULT_LEARNING = { rate: 1.0, retention: 0.82, perRunCap: 3, alpha: 0.35 };

export function emptyModel(mapKey) {
  return { v: 1, mapKey, runs: 0, trans: {}, escape: {}, visits: {}, hides: {}, regions: {}, habits: {}, lastRun: {} };
}

// Decision key: the cell the explorer came from and the junction cell, "prev>cell"
export const dkey = (prev, cell) => prev + '>' + cell;

export function isDecision(level, cell) {
  return level.openSides(cell).length >= 3 || level.links.has(cell);
}

// Extract the directed transitions at decision points from a trail of cells.
// Returns [{key, prev, cell, next, t, phase}] (phase 'explore' or 'escape').
export function decisionsFromTrail(level, trail, keyTime = Infinity) {
  const out = [];
  const cells = [];
  for (const step of trail) if (!cells.length || cells[cells.length - 1].cell !== step.cell) cells.push(step);
  for (let i = 1; i < cells.length - 1; i++) {
    const cur = cells[i].cell;
    if (!isDecision(level, cur)) continue;
    const prev = cells[i - 1].cell, next = cells[i + 1].cell;
    out.push({ key: dkey(prev, cur), prev, cell: cur, next, t: cells[i].t, phase: cells[i].t >= keyTime ? 'escape' : 'explore' });
  }
  return out;
}

// Smoothed odds of each legal next move at (prev -> cell). Going back the way you came is
// legal but gets a small prior. Returns [{next, p}] sorted by p.
export function odds(model, level, prev, cell, phase = 'explore', alpha = DEFAULT_LEARNING.alpha) {
  const options = level.openSides(cell).filter((v, i, a) => a.indexOf(v) === i);
  if (!options.length) return [];
  const k = dkey(prev, cell);
  const primary = phase === 'escape' ? model.escape[k] : model.trans[k];
  const fallback = phase === 'escape' ? model.trans[k] : null;
  let total = 0;
  const weights = options.map(next => {
    const prior = next === prev ? alpha * 0.25 : alpha;
    let c = primary?.[next] ?? 0;
    if (fallback && !primary) c += (fallback[next] ?? 0) * 0.5;
    const w = prior + c;
    total += w;
    return { next, w };
  });
  return weights.map(({ next, w }) => ({ next, p: w / total })).sort((a, b) => b.p - a.p);
}

// Train after a completed attempt (win or capture). run: {trail:[{cell,t}], keyTime, hides:[hideIndex],
// regions:{name:seconds}, habits:{...}}. Contributions per decision are bounded per run.
// A decision point the run never reached fades four times more slowly than one it passed.
export function train(model, level, run, opts = {}) {
  trainSite(model, run.site);
  trainTraps(model, run.traps, run.outcome);
  return trainDecisions(model, {
    seen: decisionsFromTrail(level, run.trail, run.keyTime ?? Infinity),
    cells: [...new Set(run.trail.map(s => s.cell))], hides: run.hides, regions: run.regions,
  }, opts);
}

// The counting half of training, without the layout: decisions already extracted from a run
// ({key, next, phase}), the cells walked, hiding places used and seconds per region. The shared
// "Dungeon Remembers Everyone" memory trains with this on the server (EVR-001).
export function trainDecisions(model, { seen = [], cells = [], hides = [], regions = {} }, opts = {}) {
  const o = { ...DEFAULT_LEARNING, ...opts };
  const rate = Math.max(0, o.rate), keep = Math.min(0.999, Math.max(0, o.retention));
  const keepUnreached = 1 - (1 - keep) / 4;
  const reached = new Set(seen.map(d => d.key));
  for (const table of [model.trans, model.escape]) {
    for (const k of Object.keys(table)) {
      const f = reached.has(k) ? keep : keepUnreached;
      for (const n of Object.keys(table[k])) {
        table[k][n] *= f;
        if (table[k][n] < 0.01) delete table[k][n];
      }
      if (!Object.keys(table[k]).length) delete table[k];
    }
  }
  const added = new Map();
  for (const d of seen) {
    const tableList = d.phase === 'escape' ? [model.escape, model.trans] : [model.trans];
    for (const [i, table] of tableList.entries()) {
      const tag = i + ':' + d.key + ':' + d.next;
      const sofar = added.get(tag) ?? 0;
      const add = Math.min(rate, o.perRunCap * rate - sofar);
      if (add <= 0) continue;
      added.set(tag, sofar + add);
      table[d.key] ??= {};
      table[d.key][d.next] = (table[d.key][d.next] ?? 0) + add * (i === 1 ? 0.5 : 1);
    }
    model.lastRun[d.key] = model.runs + 1;
  }
  // per-cell visits: decayed and bounded (one count per cell per run)
  for (const c of Object.keys(model.visits)) { model.visits[c] *= keep; if (model.visits[c] < 0.02) delete model.visits[c]; }
  for (const c of new Set(cells)) model.visits[c] = (model.visits[c] ?? 0) + rate;
  // hiding preferences: a spot used in this run counts once (twice at most)
  for (const h of Object.keys(model.hides)) { model.hides[h] *= keep; if (model.hides[h] < 0.02) delete model.hides[h]; }
  const hideCounts = {};
  for (const h of hides ?? []) hideCounts[h] = Math.min(2, (hideCounts[h] ?? 0) + 1);
  for (const [h, n] of Object.entries(hideCounts)) model.hides[h] = (model.hides[h] ?? 0) + n * rate;
  // time per region (seconds, decayed)
  for (const r of Object.keys(model.regions)) model.regions[r] *= keep;
  for (const [r, s] of Object.entries(regions ?? {})) model.regions[r] = (model.regions[r] ?? 0) + Math.min(120, s) * rate;
  model.runs += 1;
  return model;
}

// Forecast the most likely route from the explorer's directed state several decisions ahead.
// Returns {cells:[...], steps:[{cell, prev, next, p, options}], confidence}
export function forecast(model, level, prev, cell, phase, horizon = 4, opts = {}) {
  const { minP = 0, maxCells = 80, minCells = 0 } = opts;
  const cells = [cell];
  const steps = [];
  let p = prev, c = cell, conf = 1, guard = 0;
  const visited = new Set([dkey(prev, cell)]);
  while ((steps.length < horizon || cells.length < minCells) && guard++ < maxCells) {
    let next;
    if (isDecision(level, c)) {
      const o = odds(model, level, p, c, phase);
      if (!o.length) break;
      if (o[0].p < minP) break;
      next = o[0].next;
      steps.push({ cell: c, prev: p, next, p: o[0].p, options: o });
      conf *= o[0].p;
    } else {
      const forward = level.openSides(c).filter(n => n !== p);
      next = forward.length ? forward[0] : p;   // a dead end turns the explorer back
    }
    const k = dkey(c, next);
    if (visited.has(k)) break;
    if (next === p && !isDecision(level, c) && steps.length === 0 && cells.length > 1 && cells.filter(x => x === p).length > 1) break;
    visited.add(k);
    p = c; c = next; cells.push(c);
  }
  // follow the corridor to the next decision so the last step has somewhere to go
  return { cells, steps, confidence: conf };
}

// Four-step accuracy of a model against an actual trail: at every decision the explorer
// passed, compare the next `horizon` predicted choices with the actual ones.
export function scoreTrail(model, level, trail, keyTime = Infinity, horizon = 4) {
  const ds = decisionsFromTrail(level, trail, keyTime);
  let hits = 0, total = 0, firstHits = 0, firstTotal = 0;
  for (let i = 0; i < ds.length; i++) {
    let prev = ds[i].prev, ok = 0, n = 0;
    for (let j = i; j < Math.min(ds.length, i + horizon); j++) {
      const o = odds(model, level, ds[j].prev, ds[j].cell, ds[j].phase);
      if (!o.length) break;
      n++;
      if (o[0].next === ds[j].next) ok++;
    }
    if (n) { hits += ok; total += n; }
    const o1 = odds(model, level, ds[i].prev, ds[i].cell, ds[i].phase);
    if (o1.length) { firstTotal++; if (o1[0].next === ds[i].next) firstHits++; }
    void prev;
  }
  return { accuracy: total ? hits / total : 0, nextMove: firstTotal ? firstHits / firstTotal : 0, decisions: ds.length };
}

// Most likely area: cells weighted by learned visits, used when no ambush spot exists
export function hotspots(model, level, f = null, count = 8) {
  return Object.entries(model.visits)
    .map(([c, v]) => [Number(c), v])
    .filter(([c]) => f == null || level.xyf(c)[2] === f)
    .sort((a, b) => b[1] - a[1]).slice(0, count);
}

// General habits carried between campaign chapters (CAM-003): small numeric tendencies
export function trainHabits(model, run, rate = 1, keep = 0.8) {
  const h = model.habits;
  for (const k of Object.keys(h)) h[k] *= keep;
  for (const [k, v] of Object.entries(run.habits ?? {})) h[k] = (h[k] ?? 0) + Math.min(1, v) * rate * (1 - keep);
}

// Remove the strongest learned escape route (archive relay, BFL-004): follow the most
// confident escape forecast from its strongest decision and drop the decisions along it,
// without wiping hiding history, region counts or the rest of the model.
export function forgetStrongestRoute(model, level) {
  let bestK = null, best = 0;
  for (const [k, nexts] of Object.entries(model.escape)) {
    const total = Object.values(nexts).reduce((a, b) => a + b, 0);
    if (total > best) { best = total; bestK = k; }
  }
  if (!bestK) return 0;
  const [prev, cell] = bestK.split('>').map(Number);
  const chain = new Set([bestK]);
  if (level) {
    const fc = forecast(model, level, prev, cell, 'escape', 12, { maxCells: 200 });
    for (const st of fc.steps) chain.add(dkey(st.prev, st.cell));
  }
  let removed = 0;
  for (const k of chain) if (model.escape[k]) { delete model.escape[k]; removed++; }
  return removed;
}

// Map-specific habits the creatures carry between attempts at one site (CAM-001, BFL-001)
export function trainSite(model, site = {}) {
  if (!site.map) return;
  if (site.map === 'tower') {
    const t = (model.tower ??= { ladderEscapes: [], bluffs: 0 });
    if (site.escaped) t.ladderEscapes = [...t.ladderEscapes, Boolean(site.ladderEscape)].slice(-3);
    if (site.bluffUsed) t.bluffs = (t.bluffs ?? 0) + 1;
  }
}
