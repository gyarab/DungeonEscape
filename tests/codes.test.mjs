import { ok, eq } from './assert.mjs';
import { encodeChallenge, decodeChallenge, strongestClue, compareRoutes, sampleRoute, MAX_CODE_CHARS } from '../js/share/codes.js';
import { generateDungeon } from '../js/maps/dungeon.js';
import { emptyModel, train } from '../js/ai/memory.js';
import { routesFor } from '../bots/routes.js';

const L = generateDungeon({ seed: 3, difficulty: 'dark' });
const r = routesFor(L);
const model = emptyModel(L.meta.mapKey);
for (let i = 0; i < 3; i++) train(model, L, { trail: [...r.toKey, ...r.a.slice(1)].map((cell, t) => ({ cell, t })), keyTime: r.toKey.length - 1, hides: [], regions: {} });
const base = { kind: 'standard', seed: 3, difficulty: 'dark', layout: 2, time: 123.4, loadout: ['decoy', 'wedge'], stalker: false, model };

test('REP-006 QA-005: challenge codes round-trip with the trained model and a sampled rival route', () => {
  const code = encodeChallenge({ ...base, rival: sampleRoute([...r.toKey, ...r.a]) });
  ok(code.startsWith('DE1.'), 'versioned');
  ok(code.length < MAX_CODE_CHARS, 'bounded size');
  const c = decodeChallenge(code);
  eq(c.seed, 3); eq(c.difficulty, 'dark'); eq(c.time, 123.4);
  ok(Object.keys(c.model.escape).length > 0, 'model snapshot kept');
  ok(c.rival.length > 10, 'rival route');
  eq(JSON.stringify(c.model.checked), '{}', 'no stray state');
});

test('REP-006 QA-005: damaged, oversized and hostile codes are rejected', () => {
  const code = encodeChallenge(base);
  for (const bad of ['', 'hello', code.slice(0, -10) + '!!!', 'DE9.' + code.slice(4), 'DE1.' + 'A'.repeat(MAX_CODE_CHARS)]) {
    let threw = false; try { decodeChallenge(bad); } catch { threw = true; }
    ok(threw, `rejects ${bad.slice(0, 12)}`);
  }
  const evil = 'DE1.' + Buffer.from(JSON.stringify({ ...base, model: { trans: { 'x>y': { 1: 1 } }, escape: {} } })).toString('base64url');
  let threw = false; try { decodeChallenge(evil); } catch { threw = true; }
  ok(threw, 'bad model keys rejected');
  const big = 'DE1.' + Buffer.from(JSON.stringify({ ...base, model, difficulty: 'nightmare' })).toString('base64url');
  threw = false; try { decodeChallenge(big); } catch { threw = true; }
  ok(threw, 'unknown difficulty rejected');
});

test('BFL-007: one evidence clue about the strongest habit, and route comparison', () => {
  const clue = strongestClue(model, L);
  ok(/turned (left|right|straight|north|south|east|west|up|down)/.test(clue), clue);
  const cmp = compareRoutes(r.a, r.b);
  ok(cmp.shared.length >= 1 && cmp.onlyMine.length > 0 && cmp.onlyRival.length > 0, 'shared and different tiles');
});

test('QA-005: challenge and tutorial models are never saved over ordinary progression', async () => {
  const { storage } = await import('../js/core/storage.js');
  const { progress } = await import('../js/progress.js');
  const mem = new Map();
  storage._useBackend({ getItem: k => mem.get(k) ?? null, setItem: (k, v) => mem.set(k, v), removeItem: k => mem.delete(k), key: i => [...mem.keys()][i], get length() { return mem.size; } });
  const m = { ...model, runs: 9 };
  progress.saveModel(m, 'challenge'); progress.saveModel(m, 'tutorial');
  eq(mem.size, 0, 'nothing written');
  progress.saveModel(m, 'main');
  eq(mem.size, 1, 'ordinary save works');
  storage._useBackend(null);
});

test('FND-005: workshop placements are validated and codes round-trip into the tested layout', async () => {
  const { buildSideMap, workshopCells, validateWorkshop, workshopModel } = await import('../js/maps/sidemaps.js');
  const L = buildSideMap('tower');
  const cells = [...workshopCells(L)];
  const w = { map: 'tower', key: cells[5], items: [{ kind: 'stones', cell: cells[10] }, { kind: 'oil', cell: cells[20] }], habit: 'ladder' };
  eq(validateWorkshop(L, w), null, 'valid');
  ok(validateWorkshop(L, { ...w, key: L.meta.exit }), 'exit tile refused');
  ok(validateWorkshop(L, { ...w, items: [w.items[0], { kind: 'stones', cell: [...L.links.keys()][0] }] }), 'link tile refused');
  ok(validateWorkshop(buildSideMap('service'), { ...w, map: 'service', key: [...workshopCells(buildSideMap('service'))][3] }), 'habit must fit the map');
  const lvl = buildSideMap('tower', { workshop: w });
  const code = encodeChallenge({ kind: 'workshop', map: 'tower', workshop: w, habit: 'ladder', time: 50, loadout: [], stalker: false, model: workshopModel(lvl, 'ladder', emptyModel) });
  const c = decodeChallenge(code);
  const L2 = buildSideMap(c.map, { workshop: c.workshop });
  eq(L2.meta.keyCell, w.key, 'key moved');
  ok(L2.meta.entities.filter(e => e.kind === 'stones' || e.kind === 'oil').length === 2, 'exactly the two tools');
});
