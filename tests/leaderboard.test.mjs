import { ok, eq } from './assert.mjs';
import { Sim } from '../js/game/sim.js';
import { Pilot } from '../bots/pilot.js';
import { boardLevel, boardOpen, boardFor, cleanName, submission, verifyRun, handleLeaderboard, memoryLeaderboard } from '../js/share/leaderboard.js';
import { weekKey } from '../js/share/everyone.js';

function escape(level, maxT = 600) {
  const sim = new Sim({ level, options: { creatures: [], captures: false } });
  const pilot = new Pilot(sim);
  for (const goal of [level.meta.keyCell, level.meta.exit]) {
    pilot.go(goal);
    while (!sim.outcome && sim.t < maxT) {
      if (pilot.done) { if (sim.player.cell === goal) break; pilot.go(goal); }
      sim.update(0.05, pilot.input()); sim.out.length = 0;
    }
  }
  return sim;
}
const now = new Date(Date.UTC(2026, 11, 11, 12));

test('LB-001: real escapes check out on the daily, the weekly dungeon and a side map', () => {
  for (const board of ['daily:2026-12-11', `everyone:${weekKey(now)}`, 'map:service', 'map:plant']) {
    ok(boardOpen(board, now), `${board} open`);
    const sim = escape(boardLevel(board));
    eq(sim.outcome, 'escape', `${board}: the bot escaped`);
    const s = submission(sim, board, 'Tester', 'a'.repeat(16));
    eq(verifyRun(boardLevel(board), s.trail, s.time), null, `${board}: verified`);
  }
});

test('LB-001: forged runs are refused', () => {
  const board = 'map:service', level = boardLevel(board);
  const s = submission(escape(level), board, 'Tester', 'b'.repeat(16));
  const scale = k => s.trail.map(([c, t]) => [c, t * k]);
  ok(verifyRun(level, scale(0.3), s.time * 0.3), 'three times faster is refused');
  ok(verifyRun(level, s.trail.filter((_, i) => i % 3 !== 1), s.time), 'skipped cells are refused');
  ok(verifyRun(level, s.trail.slice(0, -3), s.time), 'not ending on the exit is refused');
  const noKey = s.trail.filter(([c]) => c !== level.meta.keyCell);
  ok(verifyRun(level, noKey, s.time), 'a run without the key is refused');
  const wall = level.type.findIndex(t => t === 1);
  ok(verifyRun(level, [s.trail[0], [wall, 1], ...s.trail.slice(1)], s.time), 'walking through rock is refused');
});

test('LB-001: names, boards, one entry per player and ranks', async () => {
  eq(cleanName('  Ana   K '), 'Ana K');
  for (const bad of ['a', 'x'.repeat(17), '<script>', 'fuckface', 'ab\u0000']) eq(cleanName(bad), null, `refused: ${bad}`);
  ok(!boardOpen('daily:2020-01-01', now) && !boardOpen('map:nowhere', now) && !boardOpen('everyone:2020-W01', now), 'closed boards');
  eq(boardFor({ kind: 'side', map: 'tower', scope: 'main' }), 'map:tower');
  eq(boardFor({ kind: 'side', map: 'tower', scope: 'campaign', site: {} }), null);
  eq(boardFor({ kind: 'tutorial' }), null);
  const store = memoryLeaderboard(), board = 'map:service', level = boardLevel(board);
  const sim = escape(level);
  const post = async (player, name, k = 1) => {
    const s = submission(sim, board, name, player);
    s.time = Math.round(s.time * k * 100) / 100; s.trail = s.trail.map(([c, t]) => [c, t * k]);
    return handleLeaderboard({ method: 'POST', body: JSON.stringify(s), client: 'net' }, store, now);
  };
  const a = await post('1'.repeat(16), 'Ana', 1.2);
  eq(a.status, 200, JSON.stringify(a.data)); eq(a.data.rank, 1);
  const b = await post('2'.repeat(16), 'Ben', 1.0);
  eq(b.data.rank, 1, 'faster takes first');
  const a2 = await post('1'.repeat(16), 'Ana', 1.5);
  ok(!a2.data.improved && a2.data.best < sim.t * 1.5, 'a slower time keeps the best');
  const top = await handleLeaderboard({ method: 'GET', query: { board } }, store, now);
  eq(top.data.top.map(r => r.name).join(','), 'Ben,Ana');
  eq(top.data.total, 2, 'one entry per player');
  const bad = await handleLeaderboard({ method: 'POST', body: JSON.stringify({ board, name: 'Ok', player: '3'.repeat(16), time: 9, trail: [] }), client: 'net' }, store, now);
  eq(bad.status, 422);
});

test('MON-003: the Keeper hears further than the Hunter and sees less', async () => {
  const { Creature, KINDS } = await import('../js/ai/creature.js');
  const { buildSideMap } = await import('../js/maps/sidemaps.js');
  const { makeNoise } = await import('../js/core/noise.js');
  const L = buildSideMap('plant');
  eq(L.meta.creatureSpawns.length, 2, 'two creatures on the Power Plant');
  const at = L.id(10, 1, 0);
  const keeper = new Creature('keeper', at, L), hunter = new Creature('hunter', at, L);
  // a noise far along the corridor: out of the Hunter's reach, inside the Keeper's
  let heardBy = null;
  for (const x of [15, 16, 17, 18, 19, 20, 21]) {
    const n = makeNoise(L.id(x, 1, 0), 7, 'test', 0, { strength: 6 });
    const k = keeper.hear({ level: L }, [n]), h = hunter.hear({ level: L }, [n]);
    if (k && !h) { heardBy = x; break; }
  }
  ok(heardBy, 'somewhere only the Keeper hears it');
  ok(KINDS.keeper.sight < KINDS.hunter.sight && KINDS.keeper.dark < KINDS.hunter.dark, 'shorter sight');
});

test('ART-003: every wall variant (-b, -c) is fitted as a wall like its base panel', async () => {
  const fs = await import('node:fs');
  const { isWall } = await import('../js/render/fit.js');
  const models = JSON.parse(fs.readFileSync(new URL('../models/manifest.json', import.meta.url))).models;
  for (const n of Object.keys(models)) {
    const m = /^(.*)-[b-z]$/.exec(n);
    if (m && isWall(m[1])) ok(isWall(n), `${n} is a wall like ${m[1]}`);
  }
});

test('UX-004: sound mixer channels route each cue to the right channel', async () => {
  const { channelFor, CHANNELS, DEFAULT_MIX } = await import('../js/audio/audio.js');
  eq(CHANNELS.length, 6); eq(Object.keys(DEFAULT_MIX).length, 6);
  eq(channelFor('hunter_step', { source: 'creature' }), 'creatures');
  eq(channelFor('keeper_alert'), 'creatures');
  eq(channelFor('climb_ladder', { source: 'creature' }), 'creatures');
  eq(channelFor('step_walk_stone', { source: 'player' }), 'steps');
  eq(channelFor('step_walk_steel', { source: 'env' }), 'effects');   // the survivor's limp is not your footstep
  eq(channelFor('door_wood', { source: 'env' }), 'effects');
  eq(channelFor('ui_select', { source: 'ui' }), 'ui');
  eq(channelFor('achievement'), 'ui');
});
