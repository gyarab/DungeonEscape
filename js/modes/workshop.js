// Challenge Workshop (FND-005): relocate the key and two tools on a side map, choose the tool
// types and one known creature habit, validate, test-escape that exact version, then share.
import { registerMode, modes } from '../modes.js';
import { buildSideMap, SIDE_MAPS, WORKSHOP_ITEMS, WORKSHOP_HABITS, workshopCells, validateWorkshop, workshopModel } from '../maps/sidemaps.js';
import { drawFloor } from '../ui/mapdraw.js';
import { emptyModel } from '../ai/memory.js';
import { encodeChallenge } from '../share/codes.js';
import { progress } from '../progress.js';
import { itemName } from '../ui/report.js';
import { download } from './replay.js';

const MAPS = ['tower', 'service', 'cistern', 'foundry', 'plant'];
const sig = d => JSON.stringify([d.map, d.key, d.items, d.habit]);

function defaults(map) {
  const L = buildSideMap(map);
  const ok = [...workshopCells(L)];
  const d = L.distances(L.meta.spawn);
  ok.sort((a, b) => d[b] - d[a]);
  return { map, key: L.meta.keyCell, items: [{ kind: 'stones', cell: ok[Math.floor(ok.length / 2)] }, { kind: 'oil', cell: ok[Math.floor(ok.length / 3)] }], habit: Object.keys(WORKSHOP_HABITS).find(h => !WORKSHOP_HABITS[h].maps || WORKSHOP_HABITS[h].maps.includes(map)) };
}

registerMode('workshop', (app, draft) => {
  const { el } = app.ui;
  const w = progress.workshop();
  const d = draft ?? w.drafts.current ?? defaults('tower');
  const L = buildSideMap(d.map);
  const ok = workshopCells(L);
  let brush = 'key', floor = L.xyf(d.key)[2];
  const msg = el('p', { class: 'note' });
  const cv = el('canvas', { width: 520, height: 520, style: 'cursor:crosshair;max-width:100%' });
  const save = () => { w.drafts.current = d; progress.saveWorkshop(w); };
  const draw = () => {
    const ctx = cv.getContext('2d');
    const g = drawFloor(ctx, L, floor, { label: L.floorNames[floor] });
    // allowed tiles, then the pieces
    ctx.fillStyle = 'rgba(120,200,120,.18)';
    for (const c of ok) if (L.xyf(c)[2] === floor) { const [x, y] = L.xyf(c); ctx.fillRect(g.ox + x * g.s + 1, g.oy + y * g.s + 1, g.s - 2, g.s - 2); }
    const mark = (cell, text, color) => { const [x, y, f] = L.xyf(cell); if (f !== floor) return; ctx.fillStyle = color; ctx.fillRect(g.ox + x * g.s + 2, g.oy + y * g.s + 2, g.s - 4, g.s - 4); ctx.fillStyle = '#000'; ctx.font = `bold ${Math.floor(g.s * 0.6)}px Georgia`; ctx.fillText(text, g.ox + x * g.s + g.s * 0.28, g.oy + y * g.s + g.s * 0.72); };
    mark(L.meta.spawn, 'S', '#60c0ff'); mark(L.meta.exit, 'X', '#6fa0b8');
    mark(d.key, 'K', '#ffd040'); mark(d.items[0].cell, '1', '#c0e0a0'); mark(d.items[1].cell, '2', '#c0e0a0');
    cv.userData = g;
    const err = validateWorkshop(L, d);
    msg.textContent = err ?? (w.unlocked[sig(d)] ? 'Tested: you escaped this exact version. The code is ready.' : 'Valid. Escape it yourself to unlock the code.');
    msg.className = err ? 'warn-text' : 'note';
    shareBtn.disabled = Boolean(err) || !w.unlocked[sig(d)];
    save();
  };
  const place = cell => {
    if (!ok.has(cell)) { msg.textContent = 'That tile is not allowed: pick a highlighted open floor tile.'; msg.className = 'warn-text'; return; }
    if (brush === 'key') d.key = cell; else d.items[brush === 'tool1' ? 0 : 1].cell = cell;
    draw();
  };
  cv.addEventListener('click', e => {
    const r = cv.getBoundingClientRect(), g = cv.userData;
    const px = (e.clientX - r.left) * cv.width / r.width, py = (e.clientY - r.top) * cv.height / r.height;
    const x = Math.floor((px - g.ox) / g.s), y = Math.floor((py - g.oy) / g.s);
    if (L.inside(x, y, floor)) place(L.id(x, y, floor));
  });
  // keyboard-accessible coordinate entry
  const xIn = el('input', { type: 'number', min: 0, max: L.w - 1, style: 'width:4em', 'aria-label': 'column' });
  const yIn = el('input', { type: 'number', min: 0, max: L.h - 1, style: 'width:4em', 'aria-label': 'row' });
  const brushSel = el('select', { 'aria-label': 'piece to place' }, el('option', { value: 'key' }, 'Gold key'), el('option', { value: 'tool1' }, 'Tool 1'), el('option', { value: 'tool2' }, 'Tool 2'));
  brushSel.addEventListener('change', () => { brush = brushSel.value; });
  const floorSel = el('select', { 'aria-label': 'floor' }, ...L.floorNames.map((n, i) => el('option', { value: i, selected: i === floor }, n)));
  floorSel.addEventListener('change', () => { floor = +floorSel.value; draw(); });
  const toolSel = i => { const s = el('select', { 'aria-label': `tool ${i + 1} type` }, ...WORKSHOP_ITEMS.map(k => el('option', { value: k, selected: d.items[i].kind === k }, itemName(k) === k ? ({ stones: 'Two stones', oil: 'Lantern oil', mapReveal: 'Map fragment' }[k] ?? k) : itemName(k)))); s.addEventListener('change', () => { d.items[i].kind = s.value; draw(); }); return s; };
  const habitSel = el('select', { 'aria-label': 'creature habit' }, ...Object.entries(WORKSHOP_HABITS).filter(([, h]) => !h.maps || h.maps.includes(d.map)).map(([k, h]) => el('option', { value: k, selected: d.habit === k }, h.name)));
  habitSel.addEventListener('change', () => { d.habit = habitSel.value; draw(); });
  const mapSel = el('select', { 'aria-label': 'map' }, ...MAPS.map(m => el('option', { value: m, selected: m === d.map }, SIDE_MAPS[m].name)));
  mapSel.addEventListener('change', () => modes.workshop(app, defaults(mapSel.value)));
  const shareBtn = el('button', { onclick: () => share() }, 'Get the challenge code');
  const test = () => {
    if (validateWorkshop(L, d)) return;
    const level = buildSideMap(d.map, { workshop: d });
    app.startRun({
      kind: 'workshopTest', scope: 'challenge', level, model: workshopModel(level, d.habit, emptyModel), creatures: SIDE_MAPS[d.map].creatures, difficulty: 'dark',
      objective: sim => sim.player.hasKey ? 'Test run: return to the exit' : 'Test run: find the gold key',
      onEnd: res => { if (res.outcome === 'escape') { const ww = progress.workshop(); ww.unlocked[sig(d)] = res.time; progress.saveWorkshop(ww); } },
      extraSummary: res => el('p', {}, res.outcome === 'escape' ? 'You escaped your own design: the code is unlocked in the workshop.' : 'Caught. Escape your own design to unlock its code.'),
      retry: a => modes.workshop(a, d),
    });
  };
  const share = () => {
    const time = progress.workshop().unlocked[sig(d)];
    if (!time) return;
    const level = buildSideMap(d.map, { workshop: d });
    const code = encodeChallenge({ kind: 'workshop', map: d.map, workshop: { key: d.key, items: d.items, habit: d.habit }, habit: d.habit, time, loadout: [], stalker: false, model: workshopModel(level, d.habit, emptyModel) });
    const box = el('textarea', { rows: 5, style: 'width:100%', readonly: true }); box.value = code;
    app.screen(el('h2', {}, 'Workshop challenge code'), el('p', {}, 'Recipients play your tested layout against the creature habit you chose. Their saves are untouched.'), box,
      el('div', { class: 'row' }, el('button', { class: 'primary', onclick: async () => { try { await navigator.clipboard.writeText(code); app.toast('Copied'); } catch { box.select(); } } }, 'Copy'), el('button', { onclick: () => download(new Blob([code], { type: 'text/plain' }), 'workshop-challenge.txt') }, 'Download'), el('button', { onclick: () => modes.workshop(app, d) }, 'Back to the workshop')));
  };
  app.screen(
    el('h2', {}, 'Challenge Workshop'),
    el('p', { class: 'note' }, 'Move the gold key and two tools, choose the tool types and one creature habit. Click or tap a highlighted tile on the map, or type a column and row and press Place. Escape your design once to unlock its code.'),
    el('div', { class: 'row' }, el('label', {}, 'Map ', mapSel), el('label', {}, 'Floor ', floorSel), el('label', {}, 'Habit ', habitSel)),
    el('div', { class: 'row' }, el('label', {}, 'Tool 1 ', toolSel(0)), el('label', {}, 'Tool 2 ', toolSel(1))),
    el('div', { class: 'row' }, el('label', {}, 'Place ', brushSel), el('label', {}, 'column ', xIn), el('label', {}, 'row ', yIn),
      el('button', { onclick: () => { const x = +xIn.value, y = +yIn.value; if (Number.isInteger(x) && Number.isInteger(y) && L.inside(x, y, floor)) place(L.id(x, y, floor)); else { msg.textContent = 'Enter a column and row inside the map.'; msg.className = 'warn-text'; } } }, 'Place')),
    cv, msg,
    el('div', { class: 'row' }, el('button', { class: 'primary', onclick: test }, 'Test escape'), shareBtn, el('button', { onclick: () => modes.extrasMenu(app) }, 'Back')),
  );
  draw();
});
