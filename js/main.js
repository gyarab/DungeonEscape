// Dungeon Escape: application shell. Menus, the run loop, HUD, captions, results.
import { World } from './render/world.js';
import { keyName } from './core/grid.js';
import { Input } from './input.js';
import { Audio, CHANNELS, DEFAULT_MIX, CHANNEL_SAMPLES } from './audio/audio.js';
import { Sim, PLAYER } from './game/sim.js';
import { generateDungeon, LATEST_LAYOUT } from './maps/dungeon.js';
import { DIFFICULTIES, DAILY, dailySeed, THEMES } from './maps/themes.js';
import { train, trainHabits } from './ai/memory.js';
import { progress } from './progress.js';
import { storage } from './core/storage.js';
import { drawFloor } from './ui/mapdraw.js';
import { modes } from './modes.js';
import { Report } from './ui/report.js';
import './modes/side.js';
import './modes/replay.js';
import './modes/share.js';
import './modes/campaign.js';
import './modes/extras.js';
import './modes/workshop.js';
import './modes/practice.js';
import './modes/everyone.js';
import './modes/leaderboard.js';

const $ = s => document.querySelector(s);
const el = (tag, attrs = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k === 'html') e.innerHTML = v;
    else if (v !== false && v != null) e.setAttribute(k, v === true ? '' : v);
  }
  for (const k of kids.flat()) if (k != null) e.append(k.nodeType ? k : document.createTextNode(k));
  return e;
};

class App {
  constructor() {
    this.ui = { el, $, fmtTime, toolName };
    this.settings = progress.settings();
    this.canvas = $('#game');
    this.world = new World(this.canvas, this.settings);
    this.input = new Input(this.canvas);
    this.input.sensitivity = this.settings.sensitivity;
    this.audio = new Audio();
    this.audio.setVolume(this.settings.volume);
    this.audio.setMix(this.settings.mix);
    this.input.onAction = (a, e) => this.action(a, e);
    this.input.onLockLost = () => { if (this.state === 'playing' && !this.input.lockDenied && !this.touchMode) this.pause(); };
    this.input.bindTouch($('#touch'));
    this.touchMode = matchMedia('(pointer: coarse)').matches;
    this.state = 'menu';
    this.sim = null; this.run = null;
    this.captions = []; this.mapOpen = false;
    this.last = performance.now(); this.acc = 0;
    this.report = new Report(this);
    addEventListener('beforeunload', e => { if (this.state === 'playing' || this.state === 'paused') { e.preventDefault(); e.returnValue = ''; } });
    document.addEventListener('fullscreenchange', () => this.world.resize());
    requestAnimationFrame(t => this.frame(t));
    this.title();
    if (!progress.storageOk) this.toast('Browser storage is blocked: progress is kept for this session only.');
  }

  // ---------------- screens ----------------
  screen(...content) {
    const s = $('#screen');
    s.hidden = false; s.innerHTML = '';
    s.append(el('div', { class: 'inner' }, ...content));
    s.scrollTop = 0;
    const first = s.querySelector('button.primary, button');
    if (first && !this.touchMode) first.focus({ preventScroll: true });
    return s;
  }
  hideScreen() { $('#screen').hidden = true; }

  title() {
    this.state = 'menu';
    this.showHud(false);
    this.audio.stopAll();
    if (this.audio.ctx) this.audio.loop('bed', 'menu_loop', 0.5);
    const s = this.settings;
    const diff = DIFFICULTIES[s.difficulty] ?? DIFFICULTIES.dark;
    const seed = progress.seed(diff.id, diff.seed);
    const model = progress.loadModel(`dungeon:${diff.id}:${seed}:L${s.layout ?? LATEST_LAYOUT}`);
    const unlocks = progress.unlocks();
    const m = modes;
    // first visit: offer the tutorial until it is played or declined
    const tut = progress.tutorial();
    const offer = !tut.practice && !tut.declined ? el('div', { class: 'card tut-offer' },
      el('p', {}, el('b', {}, 'New here? '), 'The tutorial walks you through every move in a safe little cellar, about three minutes.'),
      el('div', { class: 'row' },
        el('button', { class: 'primary', onclick: () => m.practice?.(this) }, 'Play the tutorial'),
        el('button', { onclick: () => { const t = progress.tutorial(); t.declined = true; progress.setTutorial(t); this.title(); } }, 'No thanks'))) : null;
    this.screen(
      el('h1', {}, 'Dungeon Escape'),
      el('p', { class: 'sub' }, 'Find the gold key. Get back to the exit. The dungeon remembers how you run.'),
      offer,
      el('div', { class: 'menu' },
        el('button', { class: 'primary', onclick: () => this.startStandard() }, 'Escape the dungeon', el('small', {}, `${diff.name} · attempt ${model.runs + 1} on this layout`)),
        el('button', { class: s.noMap ? 'on' : '', onclick: () => { s.noMap = !s.noMap; progress.saveSettings(s); this.title(); } }, `No-map mode: ${s.noMap ? 'on' : 'off'}`, el('small', {}, s.noMap ? 'Every run is played from memory: the map (M) stays shut' : 'Switch on to play every run without the map')),
        el('button', { onclick: () => this.playSetup() }, 'Difficulty and loadout', el('small', {}, `${s.loadout.map(toolName).join(' + ')}`)),
        el('button', { onclick: () => m.everyone?.(this) }, 'The Dungeon Remembers Everyone', el('small', {}, 'One dungeon a week, one memory shared by every player')),
        el('button', { onclick: () => this.startDaily() }, 'Daily Challenge', el('small', {}, `${dailySeed().key} · Castle Crypt and Ashen Catacombs`)),
        el('button', { onclick: () => m.campaignMenu?.(this) }, "The Keeper's Route", el('small', {}, 'Campaign: four chapters')),
        el('button', { onclick: () => m.sideMenu?.(this) }, 'Side maps', el('small', {}, 'Service Wing · Flooded Cistern · Bell Tower · Iron Foundry · Power Plant')),
        el('button', { onclick: () => m.demo?.(this) }, 'Bell Tower demo', el('small', {}, 'Two escapes: the tower learns your first')),
        el('button', { onclick: () => m.extrasMenu?.(this) }, 'Contracts, expedition and more', el('small', {}, unlocks.rescue ? 'Rescue unlocked' : 'Contracts · Expedition · Co-op · Workshop')),
        el('button', { onclick: () => m.challengeImport?.(this) }, 'It Knows My Route', el('small', {}, 'Play a friend challenge code')),
        el('button', { onclick: () => m.leaderboards?.(this) }, 'Leaderboards', el('small', {}, 'Fastest escapes: the Daily, the weekly dungeon, side maps')),
        el('button', { onclick: () => m.evidence?.(this, 'menu') }, 'Evidence wall', el('small', {}, 'Notes, relics, habits, trap encounters')),
        el('button', { onclick: () => this.howToPlay() }, 'How to play', el('small', {}, progress.tutorial().practice ? 'Controls and the tutorial' : 'Controls and a three-minute tutorial')),
        el('button', { onclick: () => this.settingsScreen('menu') }, 'Settings'),
        el('button', { onclick: () => this.recordsScreen() }, 'Records and achievements'),
      ),
      el('p', { class: 'note' }, this.touchMode ? 'Left side of the screen moves, drag elsewhere to look, the big Use button acts. Landscape and headphones help.' : 'Click the view to capture the mouse. WASD moves, I shows every control. Headphones help.'),
    );
  }

  playSetup() {
    const s = this.settings;
    const diffSel = el('select', {}, ...Object.values(DIFFICULTIES).map(d => el('option', { value: d.id, selected: d.id === s.difficulty }, d.name)));
    const tools = ['decoy', 'wedge', 'spareOil'];
    const boxes = tools.map(t => el('label', {}, el('input', { type: 'checkbox', value: t, checked: s.loadout.includes(t) }), ' ', toolName(t)));
    const stalker = el('input', { type: 'checkbox', checked: s.stalker });
    const layoutSel = el('select', {}, el('option', { value: 2, selected: (s.layout ?? 2) === 2 }, 'Layout 2 (rooms)'), el('option', { value: 1, selected: s.layout === 1 }, 'Layout 1 (original maze)'));
    const msg = el('p', { class: 'note' });
    const save = () => {
      const chosen = boxes.map(b => b.querySelector('input')).filter(i => i.checked).map(i => i.value);
      if (chosen.length !== 2) { msg.textContent = 'Choose exactly two tools.'; msg.className = 'warn-text'; return false; }
      s.loadout = chosen; s.difficulty = diffSel.value; s.stalker = stalker.checked; s.layout = Number(layoutSel.value);
      progress.saveSettings(s); return true;
    };
    this.screen(
      el('h2', {}, 'Difficulty and loadout'),
      el('div', { class: 'row' }, el('label', {}, 'Difficulty '), diffSel),
      el('p', { class: 'note' }, 'Cellar Echoes: one Hunter. Hunt in the Dark: Hunter and Lurker. The Dungeon Remembers: three creatures, faster, learning harder.'),
      el('h3', {}, 'Starting tools (exactly two)'), el('div', { class: 'row' }, ...boxes),
      el('p', { class: 'note' }, 'Wind-up decoy: rolls down a clear corridor ticking. Door wedge: a creature forcing a wedged door loses seconds. Spare oil: +45 torch oil.'),
      el('div', { class: 'row' }, el('label', {}, stalker, ' Stalker encounters (creatures may back away and circle)')),
      el('div', { class: 'row' }, el('label', {}, 'Layout '), layoutSel),
      msg,
      el('div', { class: 'row' },
        el('button', { class: 'primary', onclick: () => { if (save()) this.startStandard(); } }, 'Start'),
        el('button', { onclick: () => { if (save()) { const d = DIFFICULTIES[s.difficulty]; progress.setSeed(d.id, (Math.random() * 1e9) | 0); this.title(); } } }, 'New dungeon layout', el('small', {}, 'A fresh maze; the creatures start learning anew')),
        el('button', { onclick: () => { if (save()) this.title(); } }, 'Back')),
    );
  }

  howToPlay() {
    const t = progress.tutorial();
    this.screen(
      el('h2', {}, 'How to play'),
      el('p', {}, 'Explore the maze, find the gold key, and return to the marked exit. The key wakes the creatures. Every escape and every capture teaches them your habits: the turns you take, where you hide, when you run.'),
      guideKeys(),
      el('div', { class: 'row' },
        el('button', { class: 'primary', onclick: () => modes.practice?.(this) }, 'Tutorial', el('small', {}, t.practice ? 'Completed: replay it any time' : 'A guided, safe walkthrough of every move')),
        el('button', { onclick: () => this.title() }, 'Back')),
    );
  }

  settingsScreen(back) {
    const s = this.settings;
    const rows = [];
    const range = (key, label, min, max, step, fmt = v => v) => {
      const out = el('span', {}, fmt(s[key]));
      const r = el('input', { type: 'range', min, max, step, value: s[key], oninput: e => { s[key] = Number(e.target.value); out.textContent = fmt(s[key]); this.applySettings(); } });
      rows.push(el('label', {}, label), r, out);
    };
    const check = (key, label) => {
      const c = el('input', { type: 'checkbox', checked: s[key], onchange: e => { s[key] = e.target.checked; this.applySettings(); } });
      rows.push(el('label', {}, label), c, el('span'));
    };
    range('sensitivity', 'Look sensitivity', 0.2, 3, 0.05, v => v.toFixed(2));
    range('volume', 'Master volume', 0, 1, 0.05, v => Math.round(v * 100) + '%');
    // sound mixer (UX-004): one level per channel, under the master volume; letting go plays a sample
    s.mix = { ...DEFAULT_MIX, ...(s.mix ?? {}) };
    rows.push(el('h3', { class: 'settings-head' }, 'Sound mixer'));
    for (const [key, label] of CHANNELS) {
      const out = el('span', {}, Math.round(s.mix[key] * 100) + '%');
      const r = el('input', { type: 'range', min: 0, max: 1.5, step: 0.05, value: s.mix[key], 'aria-label': `${label} volume`,
        oninput: e => { s.mix[key] = Number(e.target.value); out.textContent = Math.round(s.mix[key] * 100) + '%'; this.applySettings(); },
        onchange: async () => { await this.audio.unlock(); const id = CHANNEL_SAMPLES[key]; if (id) this.audio.play(id, { source: key === 'steps' ? 'player' : key === 'ui' ? 'ui' : key === 'creatures' ? 'creature' : 'env' }); } });
      rows.push(el('label', { class: 'mix' }, label), r, out);
    }
    rows.push(el('span'), el('button', { class: 'small', onclick: () => { s.mix = { ...DEFAULT_MIX }; this.applySettings(); this.settingsScreen(back); } }, 'Reset mixer'), el('span'));
    range('brightness', 'Brightness', 0.5, 2, 0.05, v => v.toFixed(2));
    range('learningRate', 'Creature learning rate', 0, 2, 0.05, v => v.toFixed(2));
    range('retention', 'Creature memory retention', 0.4, 0.98, 0.01, v => Math.round(v * 100) + '%');
    check('stalker', 'Stalker encounters on all maps');
    check('captions', 'Audio captions');
    check('reducedMotion', 'Reduced motion');
    this.screen(
      el('h2', {}, 'Settings'), el('div', { class: 'settings' }, ...rows),
      el('p', { class: 'note' }, storage.available ? 'Saved in this browser.' : 'Storage is blocked: settings last for this session only.'),
      el('div', { class: 'row' },
        el('button', { onclick: () => { if (this.fullscreen(true) === false) this.toast('Fullscreen is not available here'); } }, 'Toggle fullscreen'),
        el('button', { onclick: () => { if (confirm('Forget everything the creatures have learned?')) { progress.resetModels(); this.toast('Creature memory cleared'); } } }, 'Reset creature memory'),
        el('button', { class: 'primary', onclick: () => { progress.saveSettings(s); back === 'pause' ? this.pauseMenu() : this.title(); } }, 'Done')),
    );
  }
  applySettings() {
    const s = this.settings;
    this.input.sensitivity = s.sensitivity;
    this.audio.setVolume(s.volume);
    this.audio.setMix(s.mix);
    this.world.settings = s;
    if (this.sim) this.world.applyTheme(this.sim.player.f);
    progress.saveSettings(s);
  }

  recordsScreen() {
    const ach = progress.achievements();
    const names = { firstEscape: 'First escape', noSprint: 'Won without sprinting', unseen: 'Won unseen', daily: 'Daily escape' };
    const boards = Object.values(DIFFICULTIES).map(d => {
      const list = progress.records(`dungeon:${d.id}`);
      return el('div', {}, el('h3', {}, d.name), list.length ? el('table', { class: 'board' }, ...list.map((r, i) => el('tr', {}, el('td', {}, `${i + 1}.`), el('td', {}, fmtTime(r.time)), el('td', {}, r.date)))) : el('p', { class: 'note' }, 'No escapes yet'));
    });
    const side = ['service', 'cistern', 'tower', 'foundry', 'plant'].map(m => { const list = progress.records(`map:${m}`); return list.length ? el('p', {}, `${THEMES[m]?.name ?? m}: best ${fmtTime(list[0].time)}`) : null; });
    const daily = progress.daily();
    this.screen(
      el('h2', {}, 'Records'), ...boards, ...side,
      el('h3', {}, 'Daily boards (latest 14)'),
      el('table', { class: 'board' }, ...Object.entries(daily).reverse().map(([k, v]) => el('tr', {}, el('td', {}, k), el('td', {}, v.escaped ? fmtTime(v.time) : 'caught')))),
      el('h2', {}, 'Achievements'),
      el('div', {}, ...Object.entries(names).map(([k, n]) => el('p', {}, ach.has(k) ? '★ ' : '☆ ', n))),
      el('button', { onclick: () => this.title() }, 'Back'),
    );
  }

  // ---------------- runs ----------------
  standardLevel(difficulty, seed, layout, themes) { return generateDungeon({ seed, difficulty, layout, themes }); }

  startStandard() {
    const s = this.settings, d = DIFFICULTIES[s.difficulty] ?? DIFFICULTIES.dark;
    const seed = progress.seed(d.id, d.seed);
    const level = this.standardLevel(d.id, seed, s.layout ?? LATEST_LAYOUT);
    return this.startRun({ kind: 'standard', level, difficulty: d.id, scope: 'main', board: `dungeon:${d.id}`, creatures: d.creatures, pace: d.pace, learning: d.learning, loadout: s.loadout, stalker: s.stalker });
  }
  startDaily() {
    const { key, seed } = dailySeed();
    const d = DIFFICULTIES[DAILY.difficulty];
    const level = generateDungeon({ seed, difficulty: d.id, layout: LATEST_LAYOUT, themes: DAILY.themes });
    level.meta.mapKey = `daily:${key}`;
    return this.startRun({ kind: 'daily', dailyKey: key, level, difficulty: d.id, scope: 'daily', creatures: d.creatures, pace: d.pace, learning: d.learning, loadout: ['decoy', 'wedge'], stalker: false });
  }

  async startRun(cfg) {
    cfg.noMap ??= Boolean(this.settings.noMap) && cfg.kind !== 'tutorial';   // no-map mode (MODE-002)
    await this.audio.unlock();
    this.fullscreen(false, true);
    this.run = cfg;
    const level = cfg.level;
    const model = cfg.model ?? (ISOLATED.has(cfg.scope) ? null : progress.loadModel(level.meta.mapKey, cfg.scope));
    this.model = model;
    const sim = new Sim({
      level, model: model ? JSON.parse(JSON.stringify(model)) : undefined,
      settings: { ...this.settings }, difficulty: cfg.difficulty ?? 'dark', loadout: cfg.loadout ?? this.settings.loadout,
      options: { creatures: cfg.creatures ?? ['hunter'], pace: cfg.pace ?? 1, runIndex: model?.runs ?? 0, stalker: cfg.stalker ?? this.settings.stalker, captures: cfg.captures ?? true, noMap: cfg.noMap, ...(cfg.options ?? {}) },
    });
    this.sim = sim;
    this.hideScreen();
    $('#fade').hidden = false; $('#fadetext').textContent = 'Lighting the torch…';
    this.building = true;
    try { await this.world.build(level, sim); }
    catch (e) { console.error(e); this.toast('3D view failed: ' + e.message); }
    this.building = false;
    $('#fade').hidden = true;
    this.input.yaw = sim.player.yaw; this.input.pitch = 0;
    this.captions = []; $('#captions').innerHTML = '';
    this.mapOpen = false; $('#minimap').hidden = true;
    this.hintQueue = [];
    this.audio.stopAll();
    this.audio.listener = { x: sim.player.x, z: sim.player.z, f: sim.player.f, yaw: sim.player.yaw };
    this.audio.loop('bed', this.audio.bedFor(level), 0.55);
    this.audio.preload(['step_walk_stone', 'step_sprint_stone', 'step_sneak_stone', 'hunter_step', 'lurker_step', 'monster_wake', 'monster_spotted', 'capture', 'lantern_on', 'lantern_off', 'door_wood', 'pickup_escape_key']);
    cfg.onStart?.(sim, this);
    this.introHints();
    this.input.resetToggles();
    this.state = 'playing';
    this.showHud(true);
    this.input.setActive(true);
    this.input.lock();
  }

  introHints() {
    const t = progress.tutorial();
    if (this.run.kind === 'tutorial') return;
    const hints = this.touchMode
      ? ['Left side of the screen: move. Drag anywhere else to look.', 'Your torch is your light: “Torch” switches it.', 'Find the gold key. The creatures wake when you take it.', 'Run is loud. Sneak is quiet. Hide with “Use” at a wardrobe.']
      : ['WASD to move, mouse to look.', 'F switches your torch. Darkness hides you, but you see less.', 'Find the gold key. The creatures wake when you take it.', 'Shift runs (loud), C sneaks (quiet). E hides in a wardrobe. I shows all controls.'];
    if (!t.intro) { this.hintQueue = hints.map((h, i) => ({ at: 1 + i * 7, text: h })); t.intro = true; progress.setTutorial(t); }
  }

  pause() {
    if (this.state !== 'playing') return;
    this.state = 'paused';
    this.input.setActive(false);
    this.input.unlock();
    this.pauseMenu();
  }
  pauseMenu() {
    this.screen(
      el('h2', {}, 'Paused'),
      el('div', { class: 'menu' },
        el('button', { class: 'primary', onclick: () => this.resume() }, 'Resume'),
        ...(this.run?.pauseExtra?.(this) ?? []),
        el('button', { onclick: () => this.settingsScreen('pause') }, 'Settings'),
        el('button', { onclick: () => { $('#guide').hidden = false; $('#guide').innerHTML = ''; $('#guide').append(el('h2', {}, 'Controls'), guideKeys(), el('button', { onclick: () => { $('#guide').hidden = true; } }, 'Close')); } }, 'Controls guide'),
        el('button', { onclick: () => modes.evidence?.(this, 'pause') }, 'Evidence wall'),
        el('button', { onclick: () => this.fullscreen(true) }, 'Toggle fullscreen'),
        el('button', { onclick: () => { this.state = 'menu'; this.endRunCleanup(); this.title(); } }, 'Abandon run', el('small', {}, 'Nothing is learned from an abandoned run')),
      ));
  }
  resume() {
    this.hideScreen();
    $('#guide').hidden = true;
    this.state = 'playing';
    this.input.setActive(true);
    this.fullscreen(false, true);
    this.input.lock();
    this.last = performance.now();
  }
  action(a) {
    if (a === 'pause') {
      if (this.state === 'playing') this.pause();
      else if (this.state === 'paused' && !$('#screen').hidden && $('#guide').hidden) this.resume();
      else if (!$('#guide').hidden) $('#guide').hidden = true;
    } else if (a === 'map' && this.state === 'playing') {
      if (this.run?.noMap) { this.toast('No-map mode: find your way from memory'); return; }
      this.mapOpen = !this.mapOpen; $('#minimap').hidden = !this.mapOpen;
    }
    else if (a === 'guide') {
      const g = $('#guide');
      if (g.hidden) { g.innerHTML = ''; g.append(el('h2', {}, 'Controls'), guideKeys(), el('p', { class: 'note' }, 'Press I again to close.')); g.hidden = false; }
      else g.hidden = true;
    }
  }
  fullscreen(toggle, onStart = false) {
    const d = document;
    try {
      if (toggle && d.fullscreenElement) { d.exitFullscreen?.(); return true; }
      if ((toggle || onStart) && !d.fullscreenElement && d.documentElement.requestFullscreen) {
        // on phones, prefer landscape once fullscreen (portrait still works where the lock is refused)
        d.documentElement.requestFullscreen({ navigationUI: 'hide' }).then(() => { if (this.touchMode) screen.orientation?.lock?.('landscape').catch(() => {}); }).catch(() => {});
        return true;
      }
    } catch { return false; }
    return !toggle ? true : false;
  }

  // ---------------- frame loop ----------------
  frame(now) {
    requestAnimationFrame(t => this.frame(t));
    const dt = Math.min(0.1, (now - this.last) / 1000);
    this.last = now;
    if (!this.sim) return;
    const sim = this.sim;
    if (this.state === 'playing') {
      this.acc += dt;
      const step = 1 / 60;
      let n = 0;
      while (this.acc >= step && n++ < 6) {
        const input = this.input.frame();
        this.run.beforeStep?.(sim, input, this);
        sim.update(step, input);
        this.acc -= step;
        if (!sim.player.climb && !sim.player.hidden) { this.input.yaw = sim.player.yaw; this.input.pitch = sim.player.pitch; }
        this.consume(sim);
        if (sim.outcome) { this.endRun(); break; }
      }
      this.updateHud(dt);
      if (this.touchMode) this.world.adapt(dt);
    }
    if (this.state === 'playing' || this.state === 'paused' || this.state === 'ending') {
      const hidden = Boolean(sim.player.hidden);
      $('#blackout').hidden = !hidden;
      if (!hidden && !this.building) this.world.update(this.state === 'playing' ? dt : 0, sim);
      this.run?.afterRender?.(sim, this, dt);
    }
  }

  consume(sim) {
    const p = sim.player;
    this.audio.listener = { x: p.x, z: p.z, f: p.f, yaw: p.yaw };
    for (const ev of sim.out) {
      this.world.onEvent(ev, sim);
      if (ev.type === 'sound') {
        this.audio.play(ev.id, ev);
        if (ev.caption && this.settings.captions) this.caption(ev.caption, ev.source === 'creature' ? 'warn' : 'info');
      } else if (ev.type === 'caption') { if (this.settings.captions || ev.kind === 'hint') this.caption(ev.text, ev.kind); }
      else if (ev.type === 'message') this.showMessage(ev.text, ev.seconds);
      else if (ev.type === 'decision') this.run.onDecision?.(ev.decision, this);
      this.run.onEvent?.(ev, sim, this);
    }
    sim.out.length = 0;
    // loops: danger rises with proximity, the torch flame, the pump
    let nearest = 99;
    for (const c of sim.creatures) if (c.awake) {
      const d = Math.hypot(c.x - p.x, c.z - p.z) + Math.abs(c.f - p.f) * 6;
      nearest = Math.min(nearest, d);
    }
    const danger = nearest < 14 ? Math.min(1, (14 - nearest) / 11) : 0;
    this.danger = danger;
    this.audio.loop('danger', 'danger_loop', danger * 0.9, {});
    this.audio.loop('flame', 'lantern_burn', p.lantern.lit && p.lantern.held && !p.hidden ? 0.22 : 0);
    if (sim.flags.pumping) this.audio.loop('pump', 'pump_draining', 0.7); else this.audio.stopLoop('pump');
  }

  caption(text, kind = 'info') {
    const box = $('#captions');
    const d = el('div', { class: kind }, text);
    box.append(d);
    while (box.children.length > 4) box.firstChild.remove();
    setTimeout(() => d.remove(), 4200);
  }
  showMessage(text, seconds = 3) {
    const m = $('#message');
    m.textContent = text; m.hidden = false;
    clearTimeout(this.msgT);
    this.msgT = setTimeout(() => { m.hidden = true; }, seconds * 1000);
  }
  toast(text) { this.caption(text, 'hint'); }

  // touch HUD (UX-005): only items you carry, counts on the buttons, Use lights up when it does something
  updateTouch(sim, p, inter) {
    const inv = p.inv;
    const mapBtn = document.querySelector('#touch-top [data-act="map"]');
    if (mapBtn && mapBtn.hidden !== Boolean(this.run?.noMap)) mapBtn.hidden = Boolean(this.run?.noMap);   // no-map mode
    for (const b of document.querySelectorAll('#touch-items [data-item]')) {
      const n = inv[b.dataset.item] ?? 0;
      const show = !p.hidden && (n > 0 || (b.dataset.item === 'mirror' && Boolean(sim.flags.mirrorOut)));
      if (b.hidden === show) b.hidden = !show;
      const badge = b.querySelector('b'); if (badge) { const t = n > 1 ? String(n) : ''; if (badge.textContent !== t) badge.textContent = t; }
    }
    const set = $('#t-set'), onTile = !p.lantern.held && p.lantern.spot === p.cell;
    set.hidden = p.hidden || !(p.lantern.held || onTile); set.textContent = p.lantern.held ? 'Set torch' : 'Pick up torch';
    $('#t-torch').classList.toggle('on', p.lantern.held && p.lantern.lit);
    $('#t-torch').hidden = !p.lantern.held || Boolean(p.hidden);
    // inside a hiding place only the leave control stays (with map and pause)
    $('#t-run').hidden = $('#t-sneak').hidden = Boolean(p.hidden);
    $('#t-use').classList.toggle('ready', Boolean(inter) || Boolean(p.hidden));
    $('#t-use').textContent = p.hidden ? 'Leave' : 'Use';
    $('#touch-op').hidden = !this.input.operatorKeys;
    $('#touch').classList.toggle('coop', Boolean(this.input.operatorKeys));
  }

  showHud(on) {
    $('#hud').hidden = !on;
    $('#touch').hidden = !(on && this.touchMode);
    $('#vignette').hidden = !on;
    if (!on) { $('#blackout').hidden = true; $('#hint').hidden = true; $('#guide').hidden = true; }
  }

  updateHud(dt) {
    const sim = this.sim, p = sim.player;
    const hidden = Boolean(p.hidden);
    // inside a hiding place only the leave instruction and enabled captions stay visible
    $('#hud').hidden = false;
    if (hidden) $('#hint').hidden = true;
    for (const id of ['#objective', '#bars', '#inventory', '#effects', '#minimap']) $(id).style.visibility = hidden ? 'hidden' : '';
    const obj = this.run.objective?.(sim) ?? (p.hasKey ? 'Return to the marked exit' : `Find the ${keyName(sim.level)}`);
    $('#objective').textContent = obj;
    const inter = sim.interaction();
    const prompt = $('#prompt');
    if (inter && !p.climb) { prompt.hidden = false; prompt.textContent = `${this.touchMode ? 'Use' : 'E'}: ${inter.label}`; }
    else prompt.hidden = true;
    if (this.touchMode) this.updateTouch(sim, p, inter);
    $('#stamina').style.width = (p.stamina / PLAYER.staminaMax * 100) + '%';
    $('#oil').style.width = (p.oil / PLAYER.oilMax * 100) + '%';
    const inv = p.inv;
    const items = [
      ['Stones (Q)', inv.stones], ['Decoy (G)', inv.decoy], ['Wedge (R)', inv.wedge], ['Spare oil (K)', inv.spareOil],
      ['Speed potion (1)', inv.potionSpeed], ['Invisibility (2)', inv.potionInvis], ['Mirror (V)', inv.mirror], ['Fuse', inv.fuse],
    ].filter(([, n]) => n > 0);
    const keys = [p.hasKey ? '<b>Gold key</b>' : '', p.hasBronze ? '<b>Bronze key</b>' : ''].filter(Boolean);
    const torch = p.lantern.held ? (p.lantern.lit ? 'Torch lit (F)' : 'Torch out (F)') : 'Torch set down (L)';
    // on touch the item buttons carry the counts: the corner keeps only keys and the fuse
    $('#inventory').innerHTML = this.touchMode ? [...keys, inv.fuse ? 'Fuse <b>1</b>' : ''].filter(Boolean).join('<br>')
      : [...keys, torch, ...items.map(([n, c]) => `${n} <b>${c}</b>`)].join('<br>');
    const fx = [];
    if (p.speedT > 0) fx.push(`Speed ${p.speedT.toFixed(0)}s`);
    if (p.invisT > 0) fx.push(`Invisible ${p.invisT.toFixed(0)}s`);
    if (p.sneaking) fx.push('Sneaking'); if (p.sprinting) fx.push('Running');
    $('#effects').textContent = fx.join(' · ');
    $('#vignette').classList.toggle('threat', (this.danger ?? 0) > 0.55 && !this.settings.reducedMotion);
    if (hidden) { prompt.hidden = false; prompt.textContent = `${this.touchMode ? 'Use' : 'E'}: leave the hiding place`; }
    if (this.mapOpen) {
      const c = $('#minimap'), ctx = c.getContext('2d');
      drawFloor(ctx, sim.level, p.f, { explored: sim.explored, revealed: sim.revealed, player: p, marks: sim.marks.filter(m => sim.explored.has(m.cell)), label: sim.level.floorNames[p.f] ?? `Floor ${p.f + 1}` });
    }
    // first-30-seconds tutorial hints
    if (this.hintQueue?.length) {
      const h = this.hintQueue[0];
      if (sim.t >= h.at && !hidden) { $('#hint').textContent = h.text; $('#hint').hidden = false; this.hintQueue.shift(); clearTimeout(this.hintT); this.hintT = setTimeout(() => { $('#hint').hidden = true; }, 6000); }
    }
    this.run.hud?.(sim, this, dt);
  }

  // ---------------- end of run ----------------
  endRun() {
    const sim = this.sim, cfg = this.run;
    this.state = 'ending';
    this.input.setActive(false);
    this.input.unlock();
    const res = sim.results();
    res.clip = sim.rec.clip(sim.t);
    res.decisions = sim.rec.decisions; res.firstDecision = sim.rec.firstDecision; res.firstAmbush = sim.rec.firstAmbush;
    res.replay = { frames: sim.rec.ring.slice(), events: sim.rec.ringEvents.slice() };
    res.trail = sim.rec.trail.map(s => s.cell);
    // train after wins and captures, keeping tutorial play and imported challenges isolated
    let trained = null;
    if (!ISOLATED.has(cfg.scope) && this.model) {
      trained = JSON.parse(JSON.stringify(sim.model));   // includes per-run locker scratches
      const rate = (this.settings.learningRate ?? 1) * (cfg.learning ?? 1);
      train(trained, sim.level, sim.runRecord(), { rate, retention: this.settings.retention });
      trainHabits(trained, sim.runRecord(), rate);
      progress.saveModel(trained, cfg.scope);
      this.lastTrained = trained;
    }
    res.runIndex = sim.options.runIndex;
    this.lastResults = res;
    this.lastLevel = sim.level;
    if (res.outcome === 'escape') this.recordEscape(res);
    if (cfg.scope !== 'challenge' && cfg.scope !== 'tutorial') modes.recordEvidence?.(res, sim, cfg);
    cfg.onEnd?.(res, sim, this, trained);
    if (cfg.customEnd) return;
    const show = () => { $('#fade').hidden = true; this.endRunCleanup(false); this.report.show(res, sim, cfg); };
    if (res.outcome === 'capture') {
      $('#fade').hidden = false; $('#fadetext').textContent = 'The monster is learning…';
      setTimeout(show, 2400);
    } else setTimeout(show, 700);
  }
  recordEscape(res) {
    const cfg = this.run;
    if (cfg.board && cfg.scope === 'main') progress.addRecord(cfg.board, res.time);
    if (cfg.kind === 'side') progress.addRecord(`map:${cfg.map}`, res.time);
    if (cfg.kind === 'daily') { progress.addDaily(cfg.dailyKey, { time: res.time, escaped: true }); this.achieve('daily'); }
    if (cfg.scope === 'challenge' || cfg.scope === 'tutorial') return;
    this.achieve('firstEscape');
    if (!res.sprinted) this.achieve('noSprint');
    if (res.unseen) this.achieve('unseen');
  }
  achieve(id) {
    if (progress.unlock(id)) {
      const names = { firstEscape: 'First escape', noSprint: 'Won without sprinting', unseen: 'Won unseen', daily: 'Daily escape' };
      this.audio.play('achievement', { source: 'ui' });
      setTimeout(() => this.toast(`Achievement: ${names[id] ?? id}`), 900);
    }
  }
  endRunCleanup(stopAudio = true) {
    this.input.setActive(false);
    this.run?.cleanup?.(this);
    if (this.world.split) { this.world.endSplit(); this.input.operatorKeys = false; this.input.onOperator = null; }
    this.showHud(false);
    if (stopAudio) this.audio.stopAll(); else { this.audio.stopLoop('danger'); this.audio.stopLoop('flame'); this.audio.stopLoop('pump'); }
    if (this.run?.kind === 'daily' && this.sim?.outcome === 'capture') progress.addDaily(this.run.dailyKey, { time: this.sim.t, escaped: false });
  }
  retry() {
    const cfg = this.run;
    if (cfg.retry) return cfg.retry(this);
    if (cfg.kind === 'standard') return this.startStandard();
    if (cfg.kind === 'daily') return this.startDaily();
    return this.startRun({ ...cfg, level: cfg.level });
  }
}

// scopes whose model is never trained or saved on this device: the tutorial, friend challenges,
// and the shared weekly dungeon (trained on the server instead, EVR-001)
const ISOLATED = new Set(['tutorial', 'challenge', 'everyone']);

export function toolName(t) { return { decoy: 'Wind-up decoy', wedge: 'Door wedge', spareOil: 'Spare oil' }[t] ?? t; }
export function fmtTime(s) { const m = Math.floor(s / 60), r = s - m * 60; return `${m}:${r.toFixed(1).padStart(4, '0')}`; }
export function guideKeys() {
  if (window.app?.touchMode) {
    const rows = [['Left side', 'Touch and drag to move; push the stick far to run'], ['Elsewhere', 'Drag to look around'], ['Use', 'Big button, lights up when something is in reach: hide, climb, levers, doors, notes, keys'],
      ['Run / Sneak', 'Switch running (loud) or sneaking (quiet) on and off'], ['Torch', 'Switch your torch; darkness hides you but you see less'],
      ['Items', 'Buttons appear for what you carry (stones, decoy, wedge, oil, potions, mirror), with how many'], ['Set torch', 'Put the torch down or pick it back up on its tile'],
      ['Map', 'Explored tiles'], ['II', 'Pause']];
    return el('div', { class: 'keys' }, ...rows.flatMap(([k, v]) => [el('kbd', {}, k), el('span', {}, v)]));
  }
  const rows = [['W A S D', 'Move'], ['Mouse', 'Look (click to capture)'], ['Shift', 'Sprint (loud, uses stamina)'], ['C', 'Sneak (slow, quiet)'], ['E', 'Interact: hide, climb, levers, doors, notes'],
    ['F', 'Torch on / off'], ['L', 'Set the torch down / pick it up on its tile'], ['Q', 'Throw a stone'], ['G', 'Wind-up decoy'], ['R', 'Door wedge'], ['K', 'Spare oil'],
    ['1 / 2', 'Speed / invisibility potion'], ['V', 'Inspection mirror'], ['M', 'Map of explored tiles'], ['I', 'This guide'], ['Esc', 'Pause']];
  return el('div', { class: 'keys' }, ...rows.flatMap(([k, v]) => [el('kbd', {}, k), el('span', {}, v)]),
    el('kbd', {}, 'Touch'), el('span', {}, 'Left side moves (push far to run), drag to look, buttons for every action, II pauses'));
}
export { el, $ };

window.app = new App();
