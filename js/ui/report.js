// Results and report (REP-001): capture or escape, stats, floor-by-floor maps with traffic,
// predicted hotspots, ambush holds and locker checks, and the prediction hit rate based on the
// creatures' memory at the start of the run.
import { drawFloor } from './mapdraw.js';
import { modes } from '../modes.js';
import { CREATURE_NAMES } from '../ai/creature.js';
import { leaderboardCard } from '../modes/leaderboard.js';

export class Report {
  constructor(app) { this.app = app; }
  show(res, sim, cfg) {
    const { el, fmt } = helpers();
    const app = this.app;
    const escaped = res.outcome === 'escape';
    const lvl = sim.level;
    const items = Object.entries(res.items).map(([k, v]) => `${itemName(k)} ×${v}`).join(', ') || 'none';
    const maps = [];
    for (let f = 0; f < lvl.floors; f++) {
      const c = el('canvas', { width: 420, height: 420 });
      drawFloor(c.getContext('2d'), lvl, f, { traffic: res.traffic, predicted: res.predicted, holds: res.ambushHolds, checks: res.lockerChecks, marks: sim.marks, label: lvl.floorNames[f] ?? `Floor ${f + 1}` });
      maps.push(el('figure', {}, c, el('figcaption', {}, lvl.floorNames[f] ?? `Floor ${f + 1}`)));
    }
    const hit = res.decisions ? `${Math.round(res.hitRate * 100)}%` : 'no decisions';
    const learnedNote = res.runIndex === 0 ? 'First attempt on this map: the creatures had nothing to predict from yet.' : `Scored against what the creatures knew before attempt ${res.runIndex + 1}.`;
    const buttons = [];
    if (!escaped) buttons.push(el('button', { class: 'primary', onclick: () => app.retry() }, 'Retry', el('small', {}, 'The creatures remember this attempt')));
    else buttons.push(el('button', { class: 'primary', onclick: () => app.retry() }, 'Play again', el('small', {}, 'Same layout: will they predict you?')));
    buttons.push(el('button', { onclick: () => modes.replay?.(app, res, sim) }, escaped ? 'Map replay' : 'Map replay (last 20 s)'));
    buttons.push(el('button', { onclick: () => modes.clip?.(app, res, sim, cfg) }, '3D hunt clip', el('small', {}, "With the Monster's Mind")));
    if (res.firstAmbush) buttons.push(el('button', { onclick: () => modes.replay?.(app, res, sim, { jump: 'ambush' }) }, 'First ambush decision'));
    if (escaped && cfg.scope === 'main' || escaped && cfg.kind === 'daily') buttons.push(el('button', { onclick: () => modes.escapeCard?.(app, res, sim, cfg) }, 'Escape card (PNG)'));
    if (escaped && cfg.kind === 'standard') buttons.push(el('button', { onclick: () => modes.challengeExport?.(app, res, sim, cfg) }, 'Friend challenge code', el('small', {}, 'It Knows My Route')));
    buttons.push(el('button', { onclick: () => modes.evidence?.(app, 'results') }, 'Evidence wall'));
    buttons.push(el('button', { onclick: () => app.title() }, 'Main menu'));
    app.screen(
      el('h1', {}, escaped ? 'Escaped' : 'Caught'),
      el('p', { class: 'sub' }, escaped ? 'You made it out with the key.' : `${CREATURE_NAMES[res.captor] ?? 'The Hunter'} ${res.reason === 'caught' ? 'caught you' : res.reason}. The monster is learning…`),
      cfg.extraSummary ? cfg.extraSummary(res, sim) : null,
      leaderboardCard(app, res, sim, cfg),
      el('div', { class: 'row' }, ...buttons),
      el('div', { class: 'stats' },
        stat('Time', fmt(res.time)), stat('Distance', `${res.distance.toFixed(0)} m`), stat('Times spotted', res.spotted),
        stat('Items used', items), stat('Distractions that drew creatures', res.distractions), stat('Prediction hit rate', hit),
        stat('Next-turn accuracy', res.decisions ? `${Math.round(res.nextMove * 100)}%` : '–'), stat('Ambush holds', res.ambushHolds.length), stat('Hiding spots checked', res.lockerChecks.length)),
      el('p', { class: 'note' }, learnedNote, ' Hit rate: how often the creatures\' model forecast your next four choices at junctions.'),
      el('div', { class: 'legend' }, legend('#5aaaff', 'your traffic'), legend('#ff5a28', 'predicted hotspots'), legend('#ff281e', 'ambush holds'), legend('#d0a030', 'locker checks'), legend('#ff3020', 'checks while you hid')),
      el('div', { class: 'maps' }, ...maps),
    );
    function stat(k, v) { return el('div', {}, k, el('b', {}, String(v))); }
    function legend(c, t) { return el('span', {}, el('i', { style: `background:${c}` }), t); }
  }
}
export function itemName(k) {
  return { stone: 'Stone', decoy: 'Decoy', wedge: 'Wedge', spareOil: 'Spare oil', potionSpeed: 'Speed potion', potionInvis: 'Invisibility potion', bronzeKey: 'Bronze key', mirror: 'Mirror' }[k] ?? k;
}
function helpers() {
  const el = (tag, attrs = {}, ...kids) => {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) { if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (v !== false && v != null) e.setAttribute(k, v); }
    for (const k of kids.flat()) if (k != null) e.append(k.nodeType ? k : document.createTextNode(k));
    return e;
  };
  const fmt = s => { const m = Math.floor(s / 60), r = s - m * 60; return `${m}:${r.toFixed(1).padStart(4, '0')}`; };
  return { el, fmt };
}
