// Escape card PNG, friend challenge export and import (REP-006, BFL-007).
import { registerMode, modes } from '../modes.js';
import { drawFloor } from '../ui/mapdraw.js';
import { encodeChallenge, decodeChallenge, strongestClue, sampleRoute, compareRoutes } from '../share/codes.js';
import { generateDungeon } from '../maps/dungeon.js';
import { buildSideMap, SIDE_MAPS } from '../maps/sidemaps.js';
import { DIFFICULTIES } from '../maps/themes.js';
import { download } from './replay.js';

registerMode('escapeCard', (app, res, sim, cfg) => {
  const { fmtTime } = app.ui;
  const lvl = sim.level, W = 1200, H = 630;
  const c = document.createElement('canvas'); c.width = W; c.height = H;
  const ctx = c.getContext('2d');
  const g = ctx.createLinearGradient(0, 0, 0, H); g.addColorStop(0, '#2a1c12'); g.addColorStop(1, '#0b0907');
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  const n = lvl.floors, size = Math.min(470, (W - 60 - (n - 1) * 20) / n);
  for (let f = 0; f < n; f++) {
    const fc = document.createElement('canvas'); fc.width = fc.height = Math.round(size);
    drawFloor(fc.getContext('2d'), lvl, f, { route: res.trail, holds: res.ambushHolds, checks: res.lockerChecks, label: lvl.floorNames[f] ?? `Floor ${f + 1}` });
    ctx.drawImage(fc, 30 + f * (size + 20), 120);
  }
  ctx.fillStyle = '#e8c070'; ctx.font = 'bold 48px Georgia'; ctx.fillText('Escaped', 30, 70);
  ctx.fillStyle = '#e8dcc4'; ctx.font = '28px Georgia';
  const where = lvl.meta.def?.name ?? `${DIFFICULTIES[cfg.difficulty]?.name ?? 'Dungeon'} · seed ${lvl.meta.seed}`;
  ctx.fillText(`${fmtTime(res.time)}  ·  ${where}  ·  attempt ${res.runIndex + 1}`, 250, 68);
  ctx.font = '18px Georgia'; ctx.fillStyle = '#b8a888';
  ctx.fillText(`Ambush holds ${res.ambushHolds.length} · hiding checks ${res.lockerChecks.length} · spotted ${res.spotted} · predicted ${Math.round((res.hitRate ?? 0) * 100)}% · ${new Date().toLocaleDateString()}`, 30, H - 22);
  ctx.fillStyle = '#5aaaff'; ctx.fillRect(W - 330, H - 36, 14, 14); ctx.fillStyle = '#b8a888'; ctx.fillText('route', W - 310, H - 23);
  ctx.fillStyle = '#ff281e'; ctx.fillRect(W - 240, H - 36, 14, 14); ctx.fillStyle = '#b8a888'; ctx.fillText('ambush points', W - 220, H - 23);
  c.toBlob(b => download(b, `dungeon-escape-${Math.round(res.time)}s.png`), 'image/png');
});

function makeCode(res, sim, cfg, withRival) {
  const lvl = sim.level;
  return encodeChallenge({
    kind: 'standard', seed: lvl.meta.seed, difficulty: cfg.difficulty, layout: lvl.meta.layout ?? 2, time: Math.max(0.1, Math.round(res.time * 10) / 10),
    loadout: cfg.loadout ?? [], stalker: Boolean(cfg.stalker), model: trainedModel(sim),
    rival: withRival ? sampleRoute(res.trail) : undefined,
  });
}
// the creature a friend faces: the model trained by this escape
function trainedModel(sim) { return window.app?.lastTrained ?? sim.model; }

registerMode('challengeExport', (app, res, sim, cfg) => {
  const { el } = app.ui;
  const rival = el('input', { type: 'checkbox', checked: true });
  const box = el('textarea', { rows: 6, style: 'width:100%', readonly: true });
  const refresh = () => { box.value = makeCode(res, sim, cfg, rival.checked); };
  rival.addEventListener('change', refresh);
  refresh();
  res.challengeCode = box.value;
  app.screen(
    el('h2', {}, 'It Knows My Route'),
    el('p', {}, `Send this code to a friend. They play the same dungeon against the creature you just trained, with your time to beat (${app.ui.fmtTime(res.time)}) and your loadout.`),
    el('label', {}, rival, ' Include my sampled route (shown to them only after their run)'),
    box,
    el('div', { class: 'row' },
      el('button', { class: 'primary', onclick: async () => { try { await navigator.clipboard.writeText(box.value); app.toast('Copied'); } catch { box.select(); app.toast('Select and copy the code'); } } }, 'Copy code'),
      el('button', { onclick: () => download(new Blob([box.value], { type: 'text/plain' }), 'challenge-code.txt') }, 'Download as a file'),
      el('button', { onclick: () => app.report.show(res, sim, cfg) }, 'Back to results')),
  );
});

registerMode('challengeImport', app => {
  const { el } = app.ui;
  const box = el('textarea', { rows: 6, style: 'width:100%', placeholder: 'Paste a challenge code (DE1.…)' });
  const msg = el('p', { class: 'note' });
  const file = el('input', { type: 'file', accept: '.txt,text/plain' });
  file.addEventListener('change', async () => { const f = file.files[0]; if (f && f.size < 200000) box.value = await f.text(); else msg.textContent = 'That file is too large.'; });
  const start = () => {
    let c;
    try { c = decodeChallenge(box.value); } catch (e) { msg.textContent = e.message; msg.className = 'warn-text'; return; }
    app.startRun(challengeConfig(c));
  };
  app.screen(
    el('h2', {}, 'It Knows My Route'),
    el('p', {}, 'Play a friend\'s dungeon against the creature they trained. Nothing from this run changes your own saves, records or creatures.'),
    box, el('div', { class: 'row' }, el('label', {}, 'Or load a file: ', file)), msg,
    el('div', { class: 'row' }, el('button', { class: 'primary', onclick: start }, 'Start the challenge'), el('button', { onclick: () => app.title() }, 'Back')),
  );
});

export function challengeConfig(c) {
  const d = DIFFICULTIES[c.difficulty] ?? DIFFICULTIES.dark;
  const level = c.kind === 'workshop' ? buildSideMap(c.map, { workshop: c.workshop }) : generateDungeon({ seed: c.seed, difficulty: d.id, layout: c.layout ?? 2 });
  c.model.mapKey = level.meta.mapKey;
  const clue = strongestClue(c.model, level);
  return {
    kind: 'challenge', scope: 'challenge', level, model: c.model, difficulty: d.id, creatures: c.kind === 'workshop' ? SIDE_MAPS[c.map].creatures : d.creatures, pace: d.pace,
    loadout: c.loadout, stalker: c.stalker, challenge: c,
    onStart: (sim, app) => { app.toast(`Evidence: ${clue}`, 8000); if (c.habit) sim.flags.workshopHabit = c.habit; },
    objective: sim => sim.player.hasKey ? `Return to the exit — time to beat ${app().ui.fmtTime(c.time)}` : `Find the gold key — time to beat ${app().ui.fmtTime(c.time)}`,
    retry: a => a.startRun(challengeConfig(c)),
    extraSummary: (res, sim) => challengeSummary(c, res, sim, clue),
  };
}
const app = () => window.app;

function challengeSummary(c, res, sim, clue) {
  const { el, fmtTime } = app().ui;
  const won = res.outcome === 'escape';
  const lines = [el('p', {}, won ? (res.time < c.time ? `You beat your friend's ${fmtTime(c.time)} by ${(c.time - res.time).toFixed(1)} s.` : `Escaped, ${(res.time - c.time).toFixed(1)} s slower than your friend.`) : `Caught. Your friend's time was ${fmtTime(c.time)}.`),
    el('p', { class: 'note' }, `Evidence clue: ${clue}`),
    el('p', {}, `Loud steps: ${res.loudSteps}.`)];
  if (res.flags.bluffWorked) lines.push(el('p', {}, 'Your cage bluff drew the creature away.'));
  if (res.flags.stakeout && res.outcome === 'escape' && !res.flags.ladderEscape) lines.push(el('p', {}, 'You bypassed the ladder stakeout.'));
  if (c.rival?.length) {
    const cmp = compareRoutes(res.trail, c.rival);
    lines.push(el('p', {}, `Routes: ${cmp.shared.length} tiles shared, ${cmp.onlyMine.length} only yours, ${cmp.onlyRival.length} only your friend's (${Math.round(cmp.overlap * 100)}% overlap).`));
    const maps = [];
    for (let f = 0; f < sim.level.floors; f++) {
      const cv = el('canvas', { width: 320, height: 320 });
      drawFloor(cv.getContext('2d'), sim.level, f, { route: res.trail, rival: c.rival, label: sim.level.floorNames[f] });
      maps.push(cv);
    }
    lines.push(el('div', { class: 'legend' }, el('span', {}, el('i', { style: 'background:#78c8ff' }), 'your route'), el('span', {}, el('i', { style: 'background:#c8a0ff' }), "friend's route")));
    lines.push(el('div', { class: 'maps' }, ...maps));
  }
  return el('div', { class: 'card' }, ...lines);
}
