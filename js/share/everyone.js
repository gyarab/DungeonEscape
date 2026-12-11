// The Dungeon Remembers Everyone (EVR-001): one dungeon a week, the same layout for every
// player, and one shared memory that every run there teaches. Pure code shared by the browser,
// the Cloudflare Worker (worker/index.js), the local preview server and the tests.
//
// What a run sends: the turns taken at junctions ({key, next, phase}), the cells walked, the
// hiding places used, seconds per region, a few habit numbers between 0 and 1, the outcome and
// the time. No name or account. The server checks it all, limits how often one network may
// send, and trains the shared model with a slow, capped crowd learning rate.

import { emptyModel, trainDecisions, trainHabits, decisionsFromTrail } from '../ai/memory.js';

// The crowd learns slower than a personal model so it reflects many players, not the last few
export const CROWD_LEARNING = { rate: 0.6, retention: 0.97, perRunCap: 2 };
export const EVERYONE_DIFFICULTY = 'remembers';
const HABITS = ['earlySprint', 'hiding', 'doubleBack', 'gear', 'saving', 'sprintShare', 'decoyUse', 'wedgeUse'];
export const LIMITS = { seen: 600, cells: 2500, hides: 40, regions: 60, maxCell: 20000, runsPerHour: 20, minTime: 15, maxTime: 7200, bodyBytes: 64000 };

// ISO week in UTC, e.g. "2026-W50"; a new dungeon and a fresh memory every Monday
export function weekKey(date = new Date()) {
  const d = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate()));
  const day = d.getUTCDay() || 7;
  d.setUTCDate(d.getUTCDate() + 4 - day);
  const yearStart = new Date(Date.UTC(d.getUTCFullYear(), 0, 1));
  const week = Math.ceil(((d - yearStart) / 86400000 + 1) / 7);
  return `${d.getUTCFullYear()}-W${String(week).padStart(2, '0')}`;
}
export const validWeek = w => typeof w === 'string' && /^\d{4}-W\d{2}$/.test(w);

// The week's layout seed (FNV-1a of the week key): every player builds the same dungeon
export function weekSeed(week) {
  let h = 2166136261;
  for (const ch of 'everyone:' + week) { h ^= ch.charCodeAt(0); h = Math.imul(h, 16777619); }
  return (h >>> 0) % 1000000000;
}

// Browser side: what a finished run contributes
export function contribution(sim, week) {
  const run = sim.runRecord();
  return {
    week,
    seen: decisionsFromTrail(sim.level, run.trail, run.keyTime ?? Infinity).slice(0, LIMITS.seen).map(d => ({ key: d.key, next: d.next, phase: d.phase })),
    cells: [...new Set(run.trail.map(s => s.cell))].slice(0, LIMITS.cells),
    hides: (run.hides ?? []).slice(0, LIMITS.hides),
    regions: Object.fromEntries(Object.entries(run.regions ?? {}).slice(0, LIMITS.regions).map(([k, v]) => [k, Math.round(v * 10) / 10])),
    habits: run.habits ?? {},
    outcome: run.outcome,
    time: Math.round(sim.t * 10) / 10,
  };
}

const int = (v, max) => Number.isInteger(v) && v >= 0 && v <= max;
// Server side: accept only well-formed, bounded data. Returns { ok, value } or { ok:false, error }.
export function validateContribution(body, week) {
  const fail = error => ({ ok: false, error });
  if (!body || typeof body !== 'object' || Array.isArray(body)) return fail('not an object');
  if (body.week !== week) return fail('this run belongs to another week');
  if (body.outcome !== 'escape' && body.outcome !== 'capture') return fail('bad outcome');
  if (typeof body.time !== 'number' || !(body.time >= LIMITS.minTime && body.time <= LIMITS.maxTime)) return fail('bad time');
  const { seen, cells, hides, regions, habits } = body;
  if (!Array.isArray(seen) || seen.length > LIMITS.seen) return fail('bad decisions');
  for (const d of seen) {
    if (!d || typeof d.key !== 'string' || !/^\d{1,5}>\d{1,5}$/.test(d.key)) return fail('bad decision key');
    const [a, b] = d.key.split('>').map(Number);
    if (!int(a, LIMITS.maxCell) || !int(b, LIMITS.maxCell) || !int(d.next, LIMITS.maxCell)) return fail('bad decision cell');
    if (d.phase !== 'explore' && d.phase !== 'escape') return fail('bad phase');
  }
  if (!Array.isArray(cells) || cells.length > LIMITS.cells || !cells.every(c => int(c, LIMITS.maxCell))) return fail('bad cells');
  if (!Array.isArray(hides) || hides.length > LIMITS.hides || !hides.every(h => int(h, LIMITS.maxCell))) return fail('bad hides');
  if (!regions || typeof regions !== 'object' || Array.isArray(regions) || Object.keys(regions).length > LIMITS.regions) return fail('bad regions');
  for (const [k, v] of Object.entries(regions)) if (!/^[\w:.-]{1,40}$/.test(k) || typeof v !== 'number' || !(v >= 0 && v <= LIMITS.maxTime)) return fail('bad region');
  if (!habits || typeof habits !== 'object' || Array.isArray(habits)) return fail('bad habits');
  const cleanHabits = {};
  for (const [k, v] of Object.entries(habits)) {
    if (!HABITS.includes(k) || typeof v !== 'number' || !(v >= 0 && v <= 1)) return fail('bad habit');
    cleanHabits[k] = v;
  }
  return { ok: true, value: { seen: seen.map(d => ({ key: d.key, next: d.next, phase: d.phase })), cells, hides, regions, habits: cleanHabits, outcome: body.outcome, time: body.time } };
}

export function applyContribution(model, c) {
  trainDecisions(model, c, CROWD_LEARNING);
  trainHabits(model, { habits: c.habits }, CROWD_LEARNING.rate, 0.95);
  return model;
}

export function freshRecord(week) {
  return { week, model: emptyModel(`everyone:${week}`), runs: 0, escapes: 0, captures: 0, best: null };
}
export const publicStats = r => ({ week: r.week, seed: weekSeed(r.week), runs: r.runs, escapes: r.escapes, captures: r.captures, best: r.best });

// The API, independent of the host. store: { get(week), put(record, prevRuns) -> bool (false on a
// concurrent update), hit(key, limit, windowSeconds) -> bool (false when over the limit) }.
//   GET  /api/everyone        -> { week, seed, runs, escapes, captures, best, model }
//   POST /api/everyone/run    -> { week, ..., you: run number }   body: contribution()
export async function handleEveryone({ method, path, body, client }, store, now = new Date()) {
  const week = weekKey(now);
  const json = (status, data) => ({ status, data });
  if (path === '/api/everyone' && method === 'GET') {
    const r = (await store.get(week)) ?? freshRecord(week);
    return json(200, { ...publicStats(r), model: r.model });
  }
  if (path === '/api/everyone/run' && method === 'POST') {
    if (typeof body === 'string' && body.length > LIMITS.bodyBytes) return json(413, { error: 'too large' });
    let parsed;
    try { parsed = typeof body === 'string' ? JSON.parse(body) : body; } catch { return json(400, { error: 'not JSON' }); }
    const v = validateContribution(parsed, week);
    if (!v.ok) return json(400, { error: v.error });
    if (!(await store.hit(`${week}:${client}`, LIMITS.runsPerHour, 3600))) return json(429, { error: 'Too many runs from this network in the last hour: try again later' });
    for (let attempt = 0; attempt < 4; attempt++) {
      const r = (await store.get(week)) ?? freshRecord(week);
      const prevRuns = r.runs;
      applyContribution(r.model, v.value);
      r.runs += 1;
      if (v.value.outcome === 'escape') { r.escapes += 1; if (r.best == null || v.value.time < r.best) r.best = v.value.time; } else r.captures += 1;
      if (await store.put(r, prevRuns)) return json(200, { ...publicStats(r), you: r.runs });
    }
    return json(503, { error: 'busy, try again' });
  }
  return json(404, { error: 'not found' });
}

// An in-memory store for the local preview server and the tests
export function memoryStore() {
  const recs = new Map(), hits = new Map();
  return {
    async get(week) { const r = recs.get(week); return r ? JSON.parse(JSON.stringify(r)) : null; },
    async put(r, prevRuns) { const cur = recs.get(r.week); if ((cur?.runs ?? 0) !== prevRuns) return false; recs.set(r.week, JSON.parse(JSON.stringify(r))); return true; },
    async hit(key, limit, windowS) { const t = Date.now() / 1000; const list = (hits.get(key) ?? []).filter(x => x > t - windowS); if (list.length >= limit) { hits.set(key, list); return false; } list.push(t); hits.set(key, list); return true; },
  };
}
