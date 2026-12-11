// The tutorial (UX-003): a small safe cellar with a guided walkthrough of every action. A step
// card at the top says what to do (keyboard or touch wording), a glowing beacon marks where to
// go, the touch button to press pulses, and each step ticks off when done. It ends with a staged
// encounter (the woken Hunter comes, you hide) and a short explanation of how the creatures learn.
// Nothing here is learned or saved except "tutorial completed". Steps can be skipped from pause.
import { registerMode } from '../modes.js';
import { buildSideMap } from '../maps/sidemaps.js';
import { progress } from '../progress.js';

export const PRACTICE = {
  name: 'Practice Cellar', theme: 'castle-cellar', surface: 'stone', creatures: ['hunter'],
  floors: [[
    '###############',
    '#X@......#.s..#',
    '#.######D#.##.#',
    '#.#....#...#..#',
    '#.#.##.#####.##',
    '#...#w.....#..#',
    '###.######.#.##',
    '#...#....#....#',
    '#.#####.##.##.#',
    '#.....h.#...K.#',
    '###############',
  ]],
  notes: [],
};

const at = (L, x, y) => L.id(x, y, 0);
const near = (s, cell, r = 0.75) => { const c = s.level.center(cell); return Math.hypot(s.player.x - c.x, s.player.z - c.z) < r; };

// Each step: title, keyboard text, touch text, the touch button to highlight, where the beacon
// stands, and when it is done. st is per-step scratch state.
export const STEPS = [
  { title: 'Move and look', key: 'Walk with W A S D and look with the mouse (click the view first). Walk to the glowing light.', touch: 'Touch the left side and drag to walk; drag anywhere else to look around. Walk to the glowing light.',
    target: L => at(L, 7, 1), done: (s, ev) => ev.walked },
  { title: 'Your torch', key: 'Press F to put your torch out, then F again to light it. Darkness hides you from the creatures, but you see much less.', touch: 'Tap Torch to put it out, then tap it again to light it. Darkness hides you from the creatures, but you see much less.', act: 'lantern',
    done: (s, ev) => ev.torch },
  { title: 'Sneak', key: 'Hold C while you walk. Sneaking is slow but almost silent: creatures hear running from far away.', touch: 'Tap Sneak, then walk. Sneaking is slow but almost silent: creatures hear running from far away. Tap Sneak again to stop.', act: 'sneak',
    done: (s, ev) => ev.sneakT > 1.5 },
  { title: 'Run', key: 'Hold Shift while moving to run. Fast and loud, and it uses stamina (the green bar).', touch: 'Push the stick far out, or tap Run, to run. Fast and loud, and it uses stamina (the green bar).', act: 'sprint',
    done: (s, ev) => ev.ran },
  { title: 'Doors', key: 'Doors open as you walk into them. Go through the door at the corner.', touch: 'Doors open as you walk into them. Go through the door at the corner.',
    target: L => at(L, 8, 3), done: (s, ev) => ev.door },
  { title: 'Door wedge', key: 'Standing by the door, press R to wedge it shut behind you. A creature has to break a wedged door, and it makes noise doing it.', touch: 'Standing by the door, tap Wedge to jam it shut behind you. A creature has to break a wedged door, and it makes noise doing it.', act: 'wedge',
    target: L => at(L, 8, 2), done: s => (s.stats.items.wedge ?? 0) > 0 },
  { title: 'Pick up stones', key: 'Walk over the stones by the light to pick them up.', touch: 'Walk over the stones by the light to pick them up.',
    target: L => at(L, 11, 1), done: (s, ev) => ev.stones },
  { title: 'Throw a stone', key: 'Press Q to throw a stone. Where it lands, the noise pulls creatures away from you.', touch: 'Tap Stone to throw one. Where it lands, the noise pulls creatures away from you.', act: 'stone',
    done: s => (s.stats.items.stone ?? 0) > 0 },
  { title: 'The map', key: 'Press M to open the map of the tiles you have explored, then M again to close it.', touch: 'Tap Map to open the map of the tiles you have explored, then tap it again to close it.', act: 'map',
    done: (s, ev) => ev.map },
  { title: 'Wind-up decoy', key: 'Press G to set down the wind-up decoy. Its ticking draws creatures to it while you slip away.', touch: 'Tap Decoy to set it down. Its ticking draws creatures to it while you slip away.', act: 'decoy',
    done: s => (s.stats.items.decoy ?? 0) > 0 },
  { title: 'Hide', key: 'Go to the wardrobe by the light, face it and press E to hide inside. Press E again to step out.', touch: 'Go to the wardrobe by the light, face it and tap Use to hide inside. Tap Leave to step out.', act: 'interact',
    target: L => at(L, 6, 5), done: (s, ev) => ev.hide },
  { title: 'The gold key', key: 'Take the gold key by the light. Taking it wakes the creature, so be ready.', touch: 'Take the gold key by the light. Taking it wakes the creature, so be ready.',
    target: L => L.meta.keyCell, done: s => s.player.hasKey },
  { title: 'It is coming', key: 'The Hunter is awake and hunting you. Get back to the wardrobe and hide (E) until it gives up. It cannot catch you here.', touch: 'The Hunter is awake and hunting you. Get back to the wardrobe and hide (Use) until it gives up. It cannot catch you here.', act: 'interact',
    target: L => at(L, 6, 5),
    done: (s, ev, L, dt, st) => {
      if (!s.player.hidden) return false;
      st.t = (st.t ?? 0) + dt;
      const close = s.creatures.some(c => c.f === s.player.f && Math.hypot(c.x - s.player.x, c.z - s.player.z) < 5);
      st.close ||= close;
      return (st.close && !close && st.t > 4) || st.t > 14;
    } },
  { title: 'Escape', key: 'It lost you. Step out (E) and get back to the exit where you started. In a real run, it would remember which way you went.', touch: 'It lost you. Step out (Leave) and get back to the exit where you started. In a real run, it would remember which way you went.',
    target: L => L.meta.exit, done: s => s.outcome === 'escape' },
];

// Watches the whole run, whatever step is showing, so a step done early (the door before it was
// asked for, the stones on the way to the key) still counts when its turn comes.
export function track(s, ev, L, dt) {
  const p = s.player;
  ev.walked ||= near(s, at(L, 7, 1)) || s.stats.distance > 9;
  ev.off ||= !p.lantern.lit; ev.torch ||= ev.off && p.lantern.lit;
  if (p.sneaking && p.moving) ev.sneakT = (ev.sneakT ?? 0) + dt;
  ev.ran ||= p.stamina < 75;
  ev.door ||= p.cell === at(L, 8, 2) || near(s, at(L, 8, 3));
  ev.stones ||= s.entities.some(e => e.kind === 'stones' && e.taken);
  const open = Boolean(globalThis.window?.app?.mapOpen); ev.mapOpened ||= open; ev.map ||= ev.mapOpened && !open;
  ev.hid ||= Boolean(p.hidden); ev.hide ||= ev.hid && !p.hidden;
}

const css = `
#tut { position:fixed; top:calc(10px + env(safe-area-inset-top,0px)); left:50%; transform:translateX(-50%); z-index:9; width:min(560px, 92vw); background:rgba(14,10,8,.86); border:1px solid rgba(214,186,140,.45); border-radius:8px; padding:10px 16px 12px; box-shadow:0 6px 24px rgba(0,0,0,.5); pointer-events:none; transition:border-color .3s, background .3s; }
#tut .tut-head { display:flex; justify-content:space-between; font-size:12px; color:var(--dim); letter-spacing:.04em; text-transform:uppercase; }
#tut h3 { margin:4px 0 2px; color:var(--gold); font-weight:normal; font-size:19px; }
#tut p { margin:0; font-size:15px; line-height:1.4; }
#tut .tut-bar { height:3px; background:rgba(255,255,255,.1); margin-top:9px; border-radius:2px; overflow:hidden; }
#tut .tut-bar i { display:block; height:100%; background:var(--gold); transition:width .4s; }
#tut.done { border-color:#9fd27a; background:rgba(24,34,16,.9); }
#tut.done h3::after { content:'  ✓'; color:#b6f08e; }
#touch button.tut { animation:tutPulse 1.1s ease-in-out infinite; border-color:#ffd27a !important; }
@keyframes tutPulse { 0%,100% { box-shadow:0 0 0 0 rgba(255,210,122,.0); } 50% { box-shadow:0 0 0 7px rgba(255,210,122,.35); } }
@media (pointer: coarse) { #tut { width:min(520px, 70vw); padding:8px 12px 10px; } #tut h3 { font-size:16px; } #tut p { font-size:13px; } }
body.tutorial #objective { display:none; }
`;

function practiceConfig() {
  const level = buildSideMap('practice', { def: PRACTICE });
  level.meta.map = 'practice'; level.meta.mapKey = 'practice';
  const st = { i: 0, flags: {}, doneT: 0, shownBeacon: undefined, ev: {} };
  let panel = null;
  const touch = () => Boolean(window.app?.touchMode);
  const show = app => {
    const step = STEPS[st.i];
    panel.querySelector('.tut-n').textContent = `Step ${st.i + 1} of ${STEPS.length}`;
    panel.querySelector('h3').textContent = step.title;
    panel.querySelector('p').textContent = touch() ? step.touch : step.key;
    panel.querySelector('.tut-bar i').style.width = `${(st.i / STEPS.length) * 100}%`;
    panel.classList.remove('done');
    document.querySelectorAll('#touch [data-act]').forEach(b => b.classList.toggle('tut', b.dataset.act === step.act));
    const target = step.target?.(app.sim.level) ?? null;
    if (target !== st.shownBeacon) { app.world.setBeacon(app.sim.level, target); st.shownBeacon = target; }
  };
  const advance = app => {
    if (st.i >= STEPS.length - 1) return;
    st.i++; st.flags = {}; st.doneT = 0; show(app);
  };
  const cfg = {
    kind: 'tutorial', scope: 'tutorial', level, creatures: ['hunter'], difficulty: 'cellar', pace: 0.75, captures: false, loadout: ['decoy', 'wedge'],
    objective: () => `Tutorial · ${STEPS[st.i].title}`,
    onStart: (sim, app) => {
      if (!document.getElementById('tut-css')) { const s = document.createElement('style'); s.id = 'tut-css'; s.textContent = css; document.head.append(s); }
      panel?.remove();
      panel = document.createElement('div'); panel.id = 'tut';
      panel.innerHTML = '<div class="tut-head"><span>Tutorial</span><span class="tut-n"></span></div><h3></h3><p></p><div class="tut-bar"><i></i></div>';
      document.body.append(panel); document.body.classList.add('tutorial');
      app.hintQueue = [];   // the step card replaces the first-run hints
      show(app);
    },
    hud: (sim, app, dt) => {
      if (!panel) return;
      app.world.pulseBeacon(performance.now() / 1000);
      panel.style.visibility = sim.player.hidden && st.i !== 10 && st.i !== 12 ? 'hidden' : '';
      track(sim, st.ev, sim.level, dt);   // every frame, also while a tick is showing
      if (st.doneT > 0) { st.doneT -= dt; if (st.doneT <= 0) advance(app); return; }
      if (STEPS[st.i].done(sim, st.ev, sim.level, dt, st.flags)) {
        panel.classList.add('done');
        panel.querySelector('.tut-bar i').style.width = `${((st.i + 1) / STEPS.length) * 100}%`;
        app.audio.play('ui_select', { source: 'ui' });
        st.doneT = (st.flags.age ?? 0) > 0.3 ? 0.9 : 0.45;   // already done before it came up: tick it off quickly
      }
      st.flags.age = (st.flags.age ?? 0) + dt;
    },
    pauseExtra: app => [
      app.ui.el('button', { onclick: () => { advance(app); app.resume(); } }, 'Skip this tutorial step', app.ui.el('small', {}, STEPS[st.i].title)),
    ],
    cleanup: app => {
      panel?.remove(); panel = null; document.body.classList.remove('tutorial');
      document.querySelectorAll('#touch .tut').forEach(b => b.classList.remove('tut'));
      app.world.setBeacon(null, null);
    },
    onEnd: res => { if (res.outcome === 'escape') { const t = progress.tutorial(); t.practice = true; progress.setTutorial(t); } },
    extraSummary: res => {
      const { el } = window.app.ui;
      return el('div', { class: 'card' },
        el('h3', {}, res.outcome === 'escape' ? 'Tutorial complete' : 'Tutorial ended'),
        el('p', {}, 'Now the real thing: every escape and every capture teaches the creatures your habits. They learn the turns you take at each junction, the hiding places you like, when you run and which gear you use, and next time they wait where you usually go. The report after each run shows what they predicted.'),
        el('p', {}, 'So change your route, use your gear, and keep them guessing.'),
        el('div', { class: 'row' }, el('button', { class: 'primary', onclick: () => window.app.startStandard() }, 'Escape the dungeon', el('small', {}, 'Your first real run'))),
      );
    },
    retry: app => app.startRun(practiceConfig()),
  };
  return cfg;
}
registerMode('practice', app => app.startRun(practiceConfig()));
