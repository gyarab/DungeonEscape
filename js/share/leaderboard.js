// Leaderboards (LB-001): fastest escapes on the layouts every player shares — today's Daily
// Challenge, this week's "Dungeon Remembers Everyone" dungeon, and each side map. Pure code shared
// by the browser, the Cloudflare Worker, the local preview server and the tests.
//
// A posted time is not taken on trust: the server rebuilds that board's map and replays the run's
// trail of cell entries. It must start at the spawn, step only between neighbouring cells (or along
// a stair or ladder), never through solid rock, pick up the key, end on the exit, and never cover
// ground faster than a sprinting explorer with a speed potion. One entry per player per board: a
// better time replaces the old one. Names are short nicknames; nothing else about the player is kept.

import { generateDungeon, LATEST_LAYOUT } from '../maps/dungeon.js';
import { buildSideMap, SIDE_MAPS } from '../maps/sidemaps.js';
import { DIFFICULTIES, DAILY } from '../maps/themes.js';
import { T } from '../core/grid.js';
import { weekKey, weekSeed, validWeek, EVERYONE_DIFFICULTY } from './everyone.js';

export const LB = { top: 20, trail: 6000, minTime: 8, maxTime: 7200, postsPerHour: 30, bodyBytes: 120000, nameMin: 2, nameMax: 16 };
// fastest possible ground speed: sprint 3.75 m/s x speed potion 1.45, plus slack for cell timing
export const MAX_SPEED = 3.75 * 1.45 * 1.08;

// ---------- boards ----------
const dateKey = d => `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, '0')}-${String(d.getUTCDate()).padStart(2, '0')}`;
const daySeed = key => { const [y, m, d] = key.split('-').map(Number); return y * 10000 + m * 100 + d; };

export function boardName(board) {
  const [kind, arg] = board.split(':');
  if (kind === 'daily') return `Daily Challenge ${arg}`;
  if (kind === 'everyone') return `The Dungeon Remembers Everyone, ${arg}`;
  if (kind === 'map') return SIDE_MAPS[arg]?.name ?? arg;
  return board;
}

// which boards accept times now: the daily for yesterday, today or tomorrow (time zones), the
// current or previous week's shared dungeon, and every side map
export function boardOpen(board, now = new Date()) {
  if (typeof board !== 'string' || board.length > 40) return false;
  const [kind, arg, extra] = board.split(':');
  if (extra !== undefined) return false;
  if (kind === 'daily') return [-1, 0, 1].some(k => dateKey(new Date(now.getTime() + k * 86400000)) === arg);
  if (kind === 'everyone') return validWeek(arg) && (arg === weekKey(now) || arg === weekKey(new Date(now.getTime() - 7 * 86400000)));
  if (kind === 'map') return Object.hasOwn(SIDE_MAPS, arg);
  return false;
}

// the exact level a board is played on (the same calls the game makes)
export function boardLevel(board) {
  const [kind, arg] = board.split(':');
  if (kind === 'daily') return generateDungeon({ seed: daySeed(arg), difficulty: DIFFICULTIES[DAILY.difficulty].id, layout: LATEST_LAYOUT, themes: DAILY.themes });
  if (kind === 'everyone') return generateDungeon({ seed: weekSeed(arg), difficulty: EVERYONE_DIFFICULTY, layout: LATEST_LAYOUT });
  if (kind === 'map') return buildSideMap(arg);
  return null;
}

// the board a finished run belongs to, or null (practice, campaign sites, codes, co-op...)
export function boardFor(cfg) {
  if (!cfg) return null;
  if (cfg.kind === 'daily' && cfg.dailyKey) return `daily:${cfg.dailyKey}`;
  if (cfg.kind === 'everyone' && cfg.board) return cfg.board;
  if (cfg.kind === 'side' && cfg.map && !cfg.site && (cfg.scope ?? 'main') === 'main' && !cfg.noMap) return `map:${cfg.map}`;
  return null;
}

// ---------- names ----------
const BLOCKED = ['fuck', 'shit', 'cunt', 'nigg', 'fagg', 'whore', 'bitch', 'rape', 'hitler', 'nazi', 'kurva', 'píč', 'pic', 'kokot', 'čurák', 'curak', 'zmrd', 'debil'];
export function cleanName(raw) {
  if (typeof raw !== 'string') return null;
  const name = raw.normalize('NFC').replace(/\s+/g, ' ').trim();
  if (name.length < LB.nameMin || name.length > LB.nameMax) return null;
  if (!/^[\p{L}\p{N} _.\-']+$/u.test(name)) return null;
  const flat = name.toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');
  if (BLOCKED.some(w => w.length > 3 ? flat.includes(w) : flat === w)) return null;
  return name;
}

// ---------- the run, as posted ----------
export function submission(sim, board, name, player) {
  const trail = sim.rec.trail;
  return {
    board, name, player,
    time: Math.round(sim.t * 100) / 100,
    trail: trail.slice(0, LB.trail).map(s => [s.cell, Math.round(s.t * 100) / 100]),
  };
}

// replays the trail on the board's level; returns null when the run holds up, or the reason
export function verifyRun(level, trail, time) {
  if (!Array.isArray(trail) || trail.length < 2 || trail.length > LB.trail) return 'bad trail';
  if (typeof time !== 'number' || !(time >= LB.minTime && time <= LB.maxTime)) return 'bad time';
  const linked = new Set();
  for (const [a, list] of level.links) for (const l of list) { linked.add(`${a}>${l.to}`); linked.add(`${l.to}>${a}`); }
  const hides = new Set(level.hides.map(h => h.id));
  const solid = c => { const t = level.type[c]; return (t === T.WALL && !hides.has(c)) || t === T.VOID || t === T.BLOCK; };
  let prevT = 0, keyAt = -1;
  const cells = [], times = [];
  for (const s of trail) {
    if (!Array.isArray(s) || s.length !== 2) return 'bad trail entry';
    const [c, t] = s;
    if (!Number.isInteger(c) || c < 0 || c >= level.size || typeof t !== 'number' || !(t >= prevT - 1e-6) || t > time + 0.5) return 'bad trail entry';
    if (solid(c)) return 'walked through rock';
    if (c === level.meta.keyCell && keyAt < 0) keyAt = cells.length;
    cells.push(c); times.push(t); prevT = t;
  }
  if (cells[0] !== level.meta.spawn) return 'does not start at the start';
  if (cells[cells.length - 1] !== level.meta.exit) return 'does not end at the exit';
  if (level.meta.keyCell >= 0 && keyAt < 0) return 'never took the key';
  // each step: a neighbouring cell on the same floor (diagonal when cutting a corner) or a link
  const dist = [0];
  for (let i = 1; i < cells.length; i++) {
    const a = cells[i - 1], b = cells[i];
    const [ax, ay, af] = level.xyf(a), [bx, by, bf] = level.xyf(b);
    let d;
    if (af === bf && Math.max(Math.abs(ax - bx), Math.abs(ay - by)) <= 1) d = Math.hypot(ax - bx, ay - by);
    else if (linked.has(`${a}>${b}`)) d = 1.2;   // a stair or ladder climb: slow, counted short
    else return 'jumped between cells';
    dist.push(dist[i - 1] + d);
  }
  // speed: over every stretch of the run, no faster than the fastest explorer (cell entry times
  // are taken at boundaries, so each stretch gets a cell of slack)
  for (let i = 0; i < cells.length; i++) for (let j = i + 4; j < cells.length && j <= i + 40; j += 4) {
    if (dist[j] - dist[i] - 1.5 > MAX_SPEED * (times[j] - times[i])) return 'faster than any explorer';
  }
  if (dist[dist.length - 1] - 2 > MAX_SPEED * time) return 'faster than any explorer';
  if (times[times.length - 1] > time + 0.5) return 'trail longer than the time';
  return null;
}

// ---------- the API ----------
// store: { top(board, n) -> [{name, time, at}], count(board), best(board, player) -> {time} | null,
//          put(board, player, name, time, at), rank(board, time) -> n, hit(key, limit, windowS) }
export async function handleLeaderboard({ method, query = {}, body, client }, store, now = new Date()) {
  const out = (status, data) => ({ status, data });
  if (method === 'GET') {
    const board = query.board;
    // past boards stay readable; only well-formed names, and side maps that exist
    const ok = typeof board === 'string' && (/^daily:\d{4}-\d{2}-\d{2}$/.test(board) || /^everyone:\d{4}-W\d{2}$/.test(board) || (/^map:[a-z]+$/.test(board) && Object.hasOwn(SIDE_MAPS, board.slice(4))));
    if (!ok) return out(400, { error: 'unknown board' });
    const rows = await store.top(board, LB.top);
    return out(200, { board, name: boardName(board), total: await store.count(board), top: rows.map((r, i) => ({ rank: i + 1, name: r.name, time: r.time, at: r.at })) });
  }
  if (method !== 'POST') return out(405, { error: 'method' });
  if (typeof body !== 'string' || body.length > LB.bodyBytes) return out(413, { error: 'too large' });
  let b;
  try { b = JSON.parse(body); } catch { return out(400, { error: 'not JSON' }); }
  if (!b || typeof b !== 'object') return out(400, { error: 'not an object' });
  if (!boardOpen(b.board, now)) return out(400, { error: 'this board is closed' });
  const name = cleanName(b.name);
  if (!name) return out(400, { error: 'pick a nickname of 2 to 16 letters or digits' });
  if (typeof b.player !== 'string' || !/^[a-f0-9]{16,32}$/.test(b.player)) return out(400, { error: 'bad player id' });
  if (!(await store.hit(`lb:${client}`, LB.postsPerHour, 3600))) return out(429, { error: 'too many posts from this network, try later' });
  const level = boardLevel(b.board);
  const why = level ? verifyRun(level, b.trail, b.time) : 'unknown board';
  if (why) return out(422, { error: `the run did not check out (${why})` });
  const time = Math.round(b.time * 100) / 100;
  const prev = await store.best(b.board, b.player);
  const improved = !prev || time < prev.time;
  if (improved) await store.put(b.board, b.player, name, time, now.getTime());
  const best = improved ? time : prev.time;
  return out(200, { board: b.board, time, best, improved, rank: await store.rank(b.board, best), total: await store.count(b.board) });
}

// in-memory store for the local preview server and the tests
export function memoryLeaderboard() {
  const rows = new Map(), hits = new Map();
  const list = board => [...rows.values()].filter(r => r.board === board).sort((a, b) => a.time - b.time || a.at - b.at);
  return {
    async top(board, n) { return list(board).slice(0, n); },
    async count(board) { return list(board).length; },
    async best(board, player) { return rows.get(`${board}|${player}`) ?? null; },
    async put(board, player, name, time, at) { rows.set(`${board}|${player}`, { board, player, name, time, at }); },
    async rank(board, time) { return list(board).filter(r => r.time < time).length + 1; },
    async hit(key, limit, windowS) { const now = Date.now() / 1000, l = (hits.get(key) ?? []).filter(t => t > now - windowS); if (l.length >= limit) return false; l.push(now); hits.set(key, l); return true; },
  };
}
