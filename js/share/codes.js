// Friend challenge codes, "It Knows My Route" (REP-006, BFL-007, FND-005). Pure functions:
// encode and decode, validation, size limits, the strongest-habit clue and route comparison.
// Format: "DE<version>." + base64url(JSON). Version 1 codes stay valid forever.
import { relativeLabel } from '../ai/plan.js';

export const CODE_VERSION = 1;
export const MAX_CODE_CHARS = 120000;
const KINDS = ['standard', 'workshop'];
const DIFFS = ['cellar', 'dark', 'remembers'];
const TOOLS = ['decoy', 'wedge', 'spareOil'];

const b64e = str => {
  const bytes = new TextEncoder().encode(str);
  let bin = ''; for (const b of bytes) bin += String.fromCharCode(b);
  return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
};
const b64d = str => {
  const bin = atob(str.replace(/-/g, '+').replace(/_/g, '/'));
  return new TextDecoder().decode(Uint8Array.from(bin, c => c.charCodeAt(0)));
};

// keep only what the creature needs to hunt: transition and escape tables, hides, habits
export function compactModel(m) {
  const r2 = v => Math.round(v * 100) / 100;
  const table = t => Object.fromEntries(Object.entries(t ?? {}).map(([k, n]) => [k, Object.fromEntries(Object.entries(n).map(([a, v]) => [a, r2(v)]).filter(([, v]) => v >= 0.05))]).filter(([, n]) => Object.keys(n).length));
  return { mapKey: m.mapKey, runs: m.runs ?? 0, trans: table(m.trans), escape: table(m.escape), hides: Object.fromEntries(Object.entries(m.hides ?? {}).map(([k, v]) => [k, r2(v)])), habits: m.habits ?? {}, tower: m.tower };
}

export function encodeChallenge(c) {
  const body = { v: CODE_VERSION, ...c, model: compactModel(c.model) };
  return `DE${CODE_VERSION}.` + b64e(JSON.stringify(body));
}

export function decodeChallenge(text) {
  const s = String(text ?? '').trim().replace(/\s+/g, '');
  if (!s) throw new Error('Paste a challenge code first.');
  if (s.length > MAX_CODE_CHARS) throw new Error('That code is too large.');
  const m = /^DE(\d+)\.([A-Za-z0-9_-]+)$/.exec(s);
  if (!m) throw new Error('That is not a Dungeon Escape challenge code.');
  if (Number(m[1]) > CODE_VERSION) throw new Error('That code comes from a newer version of the game.');
  let c;
  try { c = JSON.parse(b64d(m[2])); } catch { throw new Error('The code is damaged: it could not be read.'); }
  return validate(c);
}

function validate(c) {
  const bad = why => { throw new Error(`Invalid challenge: ${why}.`); };
  if (!c || typeof c !== 'object') bad('empty');
  if (!KINDS.includes(c.kind ?? 'standard')) bad('unknown kind');
  c.kind ??= 'standard';
  if (c.kind === 'standard') {
    if (!DIFFS.includes(c.difficulty)) bad('difficulty');
    if (!Number.isInteger(c.seed) || c.seed < 0 || c.seed > 2 ** 32) bad('seed');
    if (![1, 2].includes(c.layout ?? 2)) bad('layout');
  } else if (!['service', 'cistern', 'tower', 'foundry'].includes(c.map)) bad('map');
  if (c.kind === 'workshop' && !c.workshop) bad('workshop layout');
  if (!(typeof c.time === 'number' && c.time > 0 && c.time < 36000)) bad('time to beat');
  if (!Array.isArray(c.loadout) || c.loadout.length > 2 || c.loadout.some(t => !TOOLS.includes(t))) bad('loadout');
  c.stalker = Boolean(c.stalker);
  const m = c.model;
  if (!m || typeof m !== 'object' || typeof m.trans !== 'object' || typeof m.escape !== 'object') bad('model snapshot');
  const okTable = t => Object.entries(t).every(([k, n]) => /^\d+>\d+$/.test(k) && n && typeof n === 'object' && Object.entries(n).every(([a, v]) => /^\d+$/.test(a) && Number.isFinite(v) && v >= 0 && v < 1e4));
  if (!okTable(m.trans) || !okTable(m.escape)) bad('model tables');
  m.hides = Object.fromEntries(Object.entries(m.hides ?? {}).filter(([k, v]) => /^\d+$/.test(k) && Number.isFinite(v)));
  m.habits = Object.fromEntries(Object.entries(m.habits ?? {}).filter(([, v]) => Number.isFinite(v)));
  m.checked = {}; m.visits = {}; m.regions = {}; m.lastRun = null;
  m.runs = Math.max(0, Math.min(999, m.runs | 0));
  if (c.rival != null) {
    if (!Array.isArray(c.rival) || c.rival.length > 2000 || c.rival.some(x => !Number.isInteger(x) || x < 0)) bad('rival route');
  }
  if (c.workshop != null) {
    const w = c.workshop;
    if (typeof w !== 'object' || !Number.isInteger(w.key) || !Array.isArray(w.items) || w.items.length > 2 || w.items.some(it => !it || !Number.isInteger(it.cell) || typeof it.kind !== 'string')) bad('workshop layout');
  }
  return c;
}

// one evidence clue about the strongest learned habit (BFL-007)
export function strongestClue(model, level) {
  let best = null;
  for (const [k, nexts] of Object.entries(model.escape ?? {})) {
    const total = Object.values(nexts).reduce((a, b) => a + b, 0);
    const [n, v] = Object.entries(nexts).sort((a, b) => b[1] - a[1])[0] ?? [];
    if (n == null) continue;
    const score = v;
    if (!best || score > best.score) best = { k, n: +n, score, p: v / total };
  }
  if (best && level) {
    const [prev, cell] = best.k.split('>').map(Number);
    const dir = relativeLabel(level, prev, cell, best.n);
    const f = level.xyf(cell)[2];
    return `With the key, your friend turned ${dir} at one junction on ${level.floorNames?.[f] ?? `floor ${f + 1}`} ${Math.round(best.p * 100)}% of the time. The creature expects you to do the same.`;
  }
  const h = model.habits ?? {};
  const top = Object.entries(h).sort((a, b) => b[1] - a[1])[0];
  const text = { earlySprint: 'sprint early', hiding: 'hide', doubleBack: 'double back', gear: 'use decoys and wedges', saving: 'save their gear', sprintShare: 'run a lot' };
  return top && top[1] > 0.05 ? `It learned that your friend tends to ${text[top[0]] ?? top[0]}.` : 'It has not learned a strong habit yet.';
}

// sample every other cell of a route (keeps codes small)
export function sampleRoute(cells, max = 600) {
  const out = []; let last = -1;
  for (const c of cells) if (c !== last) { out.push(c); last = c; }
  const step = Math.max(1, Math.ceil(out.length / max));
  return out.filter((_, i) => i % step === 0 || i === out.length - 1);
}
export function compareRoutes(mine, rival) {
  const a = new Set(mine), b = new Set(rival);
  const shared = [...a].filter(c => b.has(c));
  return { shared, onlyMine: [...a].filter(c => !b.has(c)), onlyRival: [...b].filter(c => !a.has(c)), overlap: shared.length / Math.max(1, new Set([...a, ...b]).size) };
}
