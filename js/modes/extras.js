// Service Wing rescue (BFL-006). Separate from timed boards.
import { registerMode, modes } from '../modes.js';
import { buildSideMap } from '../maps/sidemaps.js';
import { T } from '../core/grid.js';

function rescueConfig() {
  const level = buildSideMap('service');
  level.meta.map = 'rescue'; level.meta.mapKey = 'map:rescue';
  // the survivor waits deep in the wing, far from the exit, on a cell the survivor can reach
  const d = level.distances(level.meta.exit, { kind: 'survivor' });
  const cells = level.walkableCells(null, { kind: 'survivor' }).filter(c => level.type[c] === T.FLOOR && Number.isFinite(d[c]) && !level.meta.entities.some(e => e.cell === c));
  cells.sort((a, b) => d[b] - d[a]);
  level.meta.survivorCell = cells[Math.min(3, cells.length - 1)];
  return {
    kind: 'rescue', scope: 'main', level, creatures: ['hunter'], difficulty: 'dark',
    objective: sim => !sim.flags.survivorFound ? 'Find the wounded survivor' : !sim.player.hasKey ? 'Find the gold key — the survivor cannot squeeze through the narrow cut-through' : 'Bring the survivor to the exit',
    extraSummary: (res, sim) => { const { el } = window.app.ui; return el('p', {}, res.outcome === 'escape' ? 'You both made it out.' : sim.flags.survivorLost ? 'The creature reached the survivor.' : 'Caught.'); },
    retry: app => app.startRun(rescueConfig()),
  };
}
registerMode('rescue', app => app.startRun(rescueConfig()));

// ---------------- two-player operator mission (FND-004): one device, one simulation ----------------
function coopConfig() {
  const level = buildSideMap('service');
  level.meta.map = 'coop'; level.meta.mapKey = 'map:coop';
  level.meta.coopGate = [...Array(level.size).keys()].find(c => level.type[c] === T.SHUTTER);
  level.meta.lightsOn = true; level.meta.dark = false;
  return {
    kind: 'coop', scope: 'main', level, creatures: ['hunter'], difficulty: 'dark',
    objective: sim => `${!sim.flags.crossedGate ? 'Cross the transfer gate' : sim.player.hasKey ? 'Escape with the key' : 'Find the gold key'} · ${window.app.touchMode ? 'Operator buttons, top right' : 'Operator (arrows): ←/→ cameras · ↑ gate · ↓ intercom'} · gate ${sim.operator?.gateOpen ? 'up' : 'down'}${sim.operator?.intercomT > 0 ? ` · intercom ${Math.ceil(sim.operator.intercomT)} s` : ''}`,
    onStart: (sim, app) => {
      app.input.operatorKeys = true;
      app.input.onOperator = code => sim.feature.operator(code);
      app.world.split = () => sim.feature.operatorView();
      app.toast('Explorer: WASD and mouse. Operator: arrow keys on the same keyboard.');
    },
    onEnd: (res, sim, app) => { app.input.operatorKeys = false; app.input.onOperator = null; app.world.endSplit(); },
    extraSummary: res => { const { el } = window.app.ui; return el('p', {}, res.outcome === 'escape' ? 'The explorer is out. Good work, operator.' : 'The explorer was caught.'); },
    retry: app => app.startRun(coopConfig()),
  };
}
registerMode('coop', app => {
  const { el } = app.ui;
  app.screen(
    el('h2', {}, 'Two-player operator mission'),
    el('p', {}, window.app.touchMode
      ? 'Two players, one device, one Service Wing. The explorer holds the left side and plays with the normal touch controls on the left half of the view. The operator watches the right half and uses the Operator buttons at the top right: Cam switches between live cameras, Gate raises or lowers the transfer gate, Intercom sends a warning — which the creature hears too. A tablet or a large phone in landscape works best.'
      : 'Two players, one keyboard, one Service Wing. The explorer plays normally with WASD and the mouse on the left half of the screen. The operator watches the right half and uses the arrow keys: left and right switch between live cameras, up raises or lowers the transfer gate, down sends an intercom warning — which the creature hears too.'),
    el('p', {}, 'The explorer has to cross the transfer gate and escape with the key. Times are not recorded.'),
    el('div', { class: 'row' }, el('button', { class: 'primary', onclick: () => app.startRun(coopConfig()) }, 'Start'), el('button', { onclick: () => modes.extrasMenu(app) }, 'Back')),
  );
});
