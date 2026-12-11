// Side maps menu (MAP-002..004, FND-001) and the two-attempt Bell Tower demo (BFL-001, FND-007).
import { registerMode, modes } from '../modes.js';
import { keyName } from '../core/grid.js';
import { buildSideMap, SIDE_MAPS } from '../maps/sidemaps.js';
import { progress } from '../progress.js';
import { storage } from '../core/storage.js';
import { emptyModel } from '../ai/memory.js';

const BLURB = {
  service: 'Dark concrete halls. Fit a fuse in the breaker, then power cameras or shutters, never both. Restoring the lights draws the Hunter.',
  cistern: 'Wade through water that slows and splashes. Start the pump to drain the basin and open a shorter sluice; the pump wakes the Lurker.',
  tower: 'Three floors to the belfry. Ring the bell to call the creature up, take the ladder while it climbs. It learns your ladder escapes.',
  plant: 'A turbine hall and a reactor gallery under failing lamps that stutter and go dark. The key is up on the gallery, where the Keeper drags his pipe: half-blind behind his mask, he hears far more than the others.',
  foundry: 'Wind the exit lift for thirty seconds at a noisy crank. Wet boots leave prints on the dry grates. Use the inspection mirror (V) to look round corners.',
};

function objective(map) {
  return sim => {
    const f = sim.flags, p = sim.player;
    if (map === 'service' && !f.power) return p.inv.fuse ? 'Fit the fuse in the breaker' : 'Find a fuse for the breaker — or find the key in the dark';
    if (map === 'cistern' && !p.hasKey && !f.drained) return `Find the ${keyName(sim.level)} (the pump drains a shorter way)`;
    if (map === 'foundry' && p.hasKey && (f.lift ?? 0) < 1) return `Wind the exit lift crank (${Math.round((f.lift ?? 0) * 100)}%)`;
    return p.hasKey ? 'Return to the marked exit' : `Find the ${keyName(sim.level)}`;
  };
}

export function sideConfig(map, extra = {}) {
  const def = SIDE_MAPS[map];
  return {
    kind: 'side', map, scope: extra.scope ?? 'main', level: buildSideMap(map, { site: extra.site }),
    creatures: def.creatures, difficulty: 'dark', stalker: def.stalker ? true : undefined,
    objective: objective(map),
    retry: app => app.startRun(sideConfig(map, extra)),
    ...extra,
  };
}

registerMode('sideMenu', app => {
  const { el } = app.ui;
  app.screen(
    el('h2', {}, 'Side maps'),
    el('p', { class: 'note' }, 'Hand-built maps with their own machinery. Each map keeps its own memory of how you escape it.'),
    el('div', { class: 'menu' }, ...Object.entries(SIDE_MAPS).map(([id, def]) => {
      const runs = progress.loadModel(`map:${id}`).runs ?? 0;
      const best = progress.records(`map:${id}`)[0];
      return el('button', { onclick: () => app.startRun(sideConfig(id)) }, def.name,
        el('small', {}, `${BLURB[id]} ${runs ? `· attempt ${runs + 1}` : ''}${best ? ` · best ${app.ui.fmtTime(best.time)}` : ''}`));
    }),
    el('button', { onclick: () => { for (const id of Object.keys(SIDE_MAPS)) storage.remove(progress.modelKey(`map:${id}`)); app.toast('Side map memories cleared'); modes.sideMenu(app); } }, 'Forget side map habits', el('small', {}, 'The creatures start fresh on every side map')),
    el('button', { onclick: () => app.title() }, 'Back')),
  );
});

// Two escapes in the Bell Tower: the first teaches the tower your route; the second shows a
// creature waiting under the ladder you used. Kept in its own memory scope.
registerMode('demo', app => {
  const { el } = app.ui;
  const key = progress.modelKey('map:tower', 'demo');
  const model = storage.read(key) ?? emptyModel('map:tower');
  const step = (model.runs ?? 0) >= 1 ? 2 : 1;
  app.screen(
    el('h2', {}, 'Bell Tower demo'),
    el('p', {}, step === 1
      ? 'Escape 1 of 2. Climb to the belfry, take the key, and get out. Try the outside ladder: ring the bell first to pull the creature up, then go down while it climbs.'
      : 'Escape 2 of 2. The tower remembers your first escape. If you took the ladder, listen at the top before you go down: something may be breathing below. Try the empty cage as a bluff.'),
    el('div', { class: 'menu' },
      el('button', { class: 'primary', onclick: () => app.startRun(demoConfig()) }, step === 1 ? 'Start escape 1' : 'Start escape 2'),
      el('button', { onclick: () => { storage.remove(key); modes.demo(app); } }, 'Restart the demo', el('small', {}, 'Forget what the tower learned')),
      el('button', { onclick: () => app.title() }, 'Back')),
  );
});

function demoConfig() {
  const base = sideConfig('tower', { scope: 'demo', demo: true });
  // in the demo the tower learns fast: one ladder escape is enough to set the trap
  base.learning = 1.6;
  base.onStart = sim => {
    const t = sim.startModel.tower;
    if (t && t.ladderEscapes.some(Boolean) && t.ladderEscapes.length < 2) t.ladderEscapes = [true, true];
  };
  base.extraSummary = (res, sim) => {
    const { el } = window.app.ui;
    const lines = [];
    if (sim.flags.ladderEscape) lines.push('You escaped by the ladder. The tower will remember it.');
    if (sim.flags.stakeout) lines.push('A creature waited at the ladder foot because of your last escape.');
    if (sim.flags.bluffWorked) lines.push('The empty cage bluff drew it away.');
    if (sim.flags.bluffIgnored) lines.push('It ignored the bluff: it has heard empty descents before.');
    return lines.length ? el('div', { class: 'card' }, ...lines.map(l => el('p', {}, l))) : null;
  };
  base.retry = app => modes.demo(app);
  return base;
}
