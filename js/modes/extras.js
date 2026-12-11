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
