// Replayable practice tutorial (UX-003): a small safe cellar that walks through every action.
// Nothing here is learned or saved except "practice completed".
import { registerMode } from '../modes.js';
import { buildSideMap } from '../maps/sidemaps.js';
import { progress } from '../progress.js';

export const PRACTICE = {
  name: 'Practice Cellar', theme: 'castle-cellar', surface: 'stone', creatures: ['hunter'],
  floors: [[
    '###############',
    '#X@......#.s..#',
    '#.######.#.##.#',
    '#.#....#...#..#',
    '#.#.##.#####.##',
    '#...#w.....#..#',
    '###.#.####.#.##',
    '#...#....#....#',
    '#.#####.##.##.#',
    '#.....h.#...K.#',
    '###############',
  ]],
  notes: [],
};

const STEPS = [
  { text: 'Look around with the mouse and walk with WASD. Walk to the end of the first corridor.', done: (s, st) => s.stats.distance > 6 },
  { text: 'Press F to put your torch out, then F again to light it. Darkness hides you, but you see less.', done: (s, st) => { st.off ||= !s.player.lantern.lit; return st.off && s.player.lantern.lit; } },
  { text: 'Hold C and walk: sneaking is slow but nearly silent.', done: (s, st) => { if (s.player.sneaking && s.player.moving) st.sneak = (st.sneak ?? 0) + 1 / 60; return st.sneak > 1.5; } },
  { text: 'Hold Shift while moving to run. Running is fast, loud, and uses stamina.', done: s => s.player.stamina < 70 },
  { text: 'Find the two stones (top right of the cellar) and walk over them to pick them up.', done: s => s.player.inv.stones >= 4 || (s.stats.items.stone ?? 0) > 0 },
  { text: 'Press Q to throw a stone. Where it lands, the noise draws creatures away from you.', done: s => (s.stats.items.stone ?? 0) > 0 },
  { text: 'Find the wardrobe and press E facing it to hide. Press E again to step out.', done: (s, st) => { st.hid ||= Boolean(s.player.hidden); return st.hid && !s.player.hidden; } },
  { text: 'Now take the gold key (bottom right). Taking it wakes the creature — it cannot catch you here.', done: s => s.player.hasKey },
  { text: 'Get back to the exit at the top left. Press M for the map if you need it.', done: s => s.outcome === 'escape' },
];

function practiceConfig() {
  const level = buildSideMap('practice', { def: PRACTICE });
  level.meta.map = 'practice'; level.meta.mapKey = 'practice';
  const st = { i: 0, flags: {} };
  return {
    kind: 'tutorial', scope: 'tutorial', level, creatures: ['hunter'], difficulty: 'cellar', pace: 0.7, captures: false, loadout: ['decoy', 'wedge'],
    objective: sim => {
      while (st.i < STEPS.length - 1 && STEPS[st.i].done(sim, st.flags)) { st.i++; st.flags = {}; window.app?.audio.play('ui_select', { source: 'ui' }); }
      return `Practice ${st.i + 1}/${STEPS.length}: ${STEPS[st.i].text}`;
    },
    onEnd: res => { if (res.outcome === 'escape') { const t = progress.tutorial(); t.practice = true; progress.setTutorial(t); } },
    extraSummary: res => { const { el } = window.app.ui; return el('p', {}, res.outcome === 'escape' ? 'Practice complete. In a real run the creatures learn from every escape and capture.' : 'Practice ended.'); },
    retry: app => app.startRun(practiceConfig()),
  };
}
registerMode('practice', app => app.startRun(practiceConfig()));
