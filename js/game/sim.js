// The headless game simulation (CORE-001..005, AI-001..008). Runs in the browser and in Node:
// no DOM, no three.js. The renderer and audio read its state and its event queue.
import { T, FLOOR_H, TYPE_NAMES, keyName } from '../core/grid.js';
import { streams } from '../core/rng.js';
import { makeNoise } from '../core/noise.js';
import { Creature, HURRY } from '../ai/creature.js';
import { planAmbush, likelyArea, clawMarks, relativeLabel, PLAN } from '../ai/plan.js';
import { odds, hotspots, emptyModel, scoreTrail, isDecision } from '../ai/memory.js';
import { Recorder } from './recorder.js';
import { features } from './features.js';
import './sidefeatures.js';
import { considerTraps, trapTells, imitations } from '../ai/traps.js';

export const PLAYER = {
  radius: 0.24, walk: 2.15, sprint: 3.75, sneak: 1.15, eye: 1.48,
  staminaMax: 100, sprintDrain: 24, staminaRegen: 15, regenDelay: 0.9,
  oilMax: 100, oilBurn: 0.5, oilPickup: 35, spareOil: 45,
};
export const TOOLS = ['decoy', 'wedge', 'spareOil'];
const STEP = { walk: [0.64, 4.5], sprint: [0.82, 9.5], sneak: [0.5, 1.6] };

export class Sim {
  constructor(opts) {
    const { level, model = null, settings = {}, difficulty = 'dark', loadout = ['decoy', 'wedge'], options = {} } = opts;
    this.level = level.clone();
    this.base = level;
    this.settings = { learningRate: 1, retention: 0.82, stalker: false, captions: true, ...settings };
    this.options = { captures: true, pace: 1, creatures: ['hunter'], runIndex: 0, ...options };
    this.difficulty = difficulty;
    this.mapKey = level.meta.mapKey;
    this.model = model ?? emptyModel(this.mapKey);
    // the model as it existed at the start of the run: used to play and to score (AI-006)
    this.startModel = JSON.parse(JSON.stringify(this.model));
    this.streams = streams(`${level.meta.seed}:${this.mapKey}:run`);
    this.t = 0;
    this.out = [];
    this.noises = []; this.freshNoises = [];
    this.outcome = null; this.outcomeReason = '';
    this.keyTaken = false; this.keyTime = Infinity;
    this.stalker = this.options.stalker ?? this.settings.stalker;
    this.powerDark = Boolean(level.meta.dark);
    this.rec = new Recorder();
    this.stats = { distance: 0, spotted: 0, items: {}, distractions: 0, distractionKinds: {}, sprintTime: 0, lockerChecks: [], ambushHolds: [], contacts: 0, loudSteps: 0, hideSurvived: false };
    this.flags = { litEver: !(options.lanternUnlit || level.meta.lanternUnlit) };
    this.marks = [];          // claw marks: {cell, kind:'old'|'fresh', t}
    this.prints = [];         // footprint trail (FND-002)
    this.thrown = [];         // stones in flight
    this.decoys = [];
    this.wedges = new Map();  // door cell -> seconds of hold
    this.armedGates = new Set();
    this.entities = (level.meta.entities ?? []).map((e, i) => ({ ...e, id: i, taken: false }));
    this.events = (level.meta.events ?? []).map(e => ({ ...e, done: false }));
    this.revealed = new Set();
    this.explored = new Set();
    const spawn = level.meta.spawn;
    const c = this.level.center(spawn);
    const inv = { stones: 2, decoy: 0, wedge: 0, spareOil: 0, potionSpeed: 0, potionInvis: 0, mirror: 0 };
    for (const tool of loadout.slice(0, 2)) if (TOOLS.includes(tool)) inv[tool] += 1;
    this.player = {
      x: c.x, z: c.z, f: c.f, y: c.f * FLOOR_H, yaw: level.meta.spawnYaw ?? 0, pitch: 0,
      cell: spawn, prevCell: spawn, stamina: PLAYER.staminaMax, regenWait: 0, oil: options.oil ?? 80,
      lantern: { lit: !(options.lanternUnlit || level.meta.lanternUnlit), held: true, spot: -1, cooldown: 0, snuffT: 0 },
      hidden: null, climb: null, speedT: 0, invisT: 0, inv, hasKey: false, hasBronze: false,
      sprinting: false, sneaking: false, stepAcc: 0, moving: false, peek: null, wet: 0, frozen: false,
    };
    if (options.inventory) Object.assign(inv, options.inventory);
    this.rec.enter(spawn, 0);
    this.patrolCells = this.level.walkableCells(null, { kind: 'creature' }).filter(id => this.level.type[id] === T.FLOOR);
    this.hotspots = hotspots(this.startModel, this.level, null, 12);
    this.feature = features(this);
    this.spawnCreatures();
    this.markExplored();
    // AI-008: old claw marks just past learned turns after the key, from the third attempt
    this.oldMarks = clawMarks(this.startModel, this.level, level.meta.keyCell, level.meta.exit, this.options.runIndex);
    this.feature.init?.();
  }

  rng(name) { return this.streams.get(name); }

  spawnCreatures() {
    this.creatures = [];
    const kinds = this.options.creatures;
    const dSpawn = this.level.distances(this.player.cell);
    const keyCell = this.level.meta.keyCell;
    const dKey = keyCell >= 0 ? this.level.distances(keyCell) : dSpawn;
    const placeRng = this.rng('spawn');
    const used = [];
    const fixed = this.level.meta.creatureSpawns ?? [];
    kinds.forEach((kind, i) => {
      let cell = fixed[i] ?? -1;
      if (cell < 0) {
        // lairs: far from the spawn, a fair distance from the key, alternating floors and apart
        const wantF = this.level.floors > 1 ? (i % 2 === 0 ? this.level.xyf(keyCell >= 0 ? keyCell : this.player.cell)[2] : this.player.f) : 0;
        const apart = id => used.every(u => this.level.xyf(u)[2] !== this.level.xyf(id)[2] || Math.abs(this.level.xyf(u)[0] - this.level.xyf(id)[0]) + Math.abs(this.level.xyf(u)[1] - this.level.xyf(id)[1]) > 6);
        let candidates = this.patrolCells.filter(id => this.level.xyf(id)[2] === wantF && dSpawn[id] >= 14 && Number.isFinite(dSpawn[id]) && dKey[id] >= 10 && dKey[id] <= 24 && apart(id));
        if (!candidates.length) candidates = this.patrolCells.filter(id => dSpawn[id] >= 12 && dKey[id] >= 8 && apart(id));
        const pool = candidates.length ? candidates : this.patrolCells.filter(id => dSpawn[id] >= 8);
        cell = placeRng.pick(pool.length ? pool : this.patrolCells);
      }
      used.push(cell);
      const cr = new Creature(kind, cell, this.level, { pace: this.options.pace, id: i + 1 });   // ids per run: a run plays the same whatever ran before it
      cr.index = i;
      this.creatures.push(cr);
    });
    if (this.level.meta.awake) for (const cr of this.creatures) { cr.awake = true; cr.state = 'patrol'; cr.reason = 'patrols'; }
  }

  // ---------------- event helpers ----------------
  emit(ev) { this.out.push(ev); }
  emitSound(id, at, extra = {}) {
    const ev = { type: 'sound', id, x: at.x, z: at.z, f: at.f ?? 0, y: at.y, volume: extra.volume ?? 1, caption: extra.caption ?? null, source: extra.source ?? (at instanceof Creature ? 'creature' : 'env'), creature: at instanceof Creature ? at.kind : null, loop: extra.loop };
    this.out.push(ev);
    return ev;
  }
  caption(text, kind = 'info') { this.out.push({ type: 'caption', text, kind }); }
  message(text, seconds = 3) { this.out.push({ type: 'message', text, seconds }); }
  noise(cell, radius, kind, extra = {}) {
    const n = makeNoise(cell, radius, kind, this.t, extra);
    this.noises.push(n); this.freshNoises.push(n);
    if (radius >= 6) {
      const c = this.level.center(cell);
      this.rec.event(this.t, { kind: 'noise', noise: kind, x: c.x, z: c.z, f: c.f, radius, weight: radius >= 10 ? 1 : 0 });
    }
    return n;
  }

  lightAtPlayer() {
    const p = this.player, l = p.lantern;
    if (l.lit && l.held) return true;
    if (this.level.meta.lightsOn) return true;
    if (l.lit && l.spot >= 0) {
      const c = this.level.center(l.spot);
      if (c.f === p.f && Math.hypot(c.x - p.x, c.z - p.z) < 3.5) return true;
    }
    return false;
  }

  // ---------------- main update ----------------
  update(dt, input = {}) {
    if (this.outcome) return;
    dt = Math.min(dt, 0.1);
    this.t += dt;
    this.freshNoises = [];
    this.noises = this.noises.filter(n => this.t - n.t < 1.5);
    const p = this.player;
    const pressed = input.pressed ?? new Set();

    p.speedT = Math.max(0, p.speedT - dt);
    p.invisT = Math.max(0, p.invisT - dt);
    p.lantern.cooldown = Math.max(0, p.lantern.cooldown - dt);
    this.updateLantern(dt);

    if (p.climb) this.updateClimb(dt);
    else if (p.hidden) { if (pressed.has('interact')) this.leaveHide(); }
    else if (p.peek) {
      const handled = this.feature.updatePeek?.(dt, pressed);
      if (!handled && (pressed.has('interact') || pressed.has('mirror'))) this.endPeek();
    }
    else {
      this.movePlayer(dt, input);
      this.handleActions(pressed, input);
    }
    this.updateThrown(dt);
    this.updateDecoys(dt);
    this.updateEvents(dt);
    this.feature.update?.(dt);

    for (const cr of this.creatures) cr.update(dt, this);
    trapTells(this, dt);
    imitations(this, dt);
    this.checkCaptures();
    this.updatePrints(dt);
    this.recordFrame(dt);
  }

  // ---------------- player movement ----------------
  movePlayer(dt, input) {
    const p = this.player;
    if (typeof input.yaw === 'number') p.yaw = input.yaw;
    if (typeof input.pitch === 'number') p.pitch = input.pitch;
    if (p.frozen) { p.moving = false; return; }
    let fx = input.forward ?? 0, sx = input.strafe ?? 0;
    const len = Math.hypot(fx, sx);
    if (len > 1) { fx /= len; sx /= len; }
    const moving = len > 0.05;
    const wantSprint = Boolean(input.sprint) && moving && fx > -0.2;
    p.sneaking = Boolean(input.sneak) && !wantSprint;
    p.sprinting = wantSprint && p.stamina > 1;
    if (p.sprinting) {
      p.stamina = Math.max(0, p.stamina - PLAYER.sprintDrain * dt); p.regenWait = PLAYER.regenDelay;
      this.stats.sprintTime += dt;
      if (this.t - (this.rec.firstSprint ?? 99) > 0 || this.rec.firstSprint == null) this.rec.firstSprint ??= this.t;
      if (p.stamina <= 0) this.emitSound('stamina_breath', p, { source: 'player', volume: 0.8, caption: 'You gasp for breath' });
    } else {
      p.regenWait -= dt;
      if (p.regenWait <= 0) p.stamina = Math.min(PLAYER.staminaMax, p.stamina + PLAYER.staminaRegen * dt);
    }
    let speed = p.sprinting ? PLAYER.sprint : p.sneaking ? PLAYER.sneak : PLAYER.walk;
    if (p.speedT > 0) speed *= 1.45;
    const t = this.level.type[p.cell];
    if (t === T.WATER && !this.flags.drained) speed *= 0.62;
    if (this.flags.survivorFollowing) speed = Math.min(speed, PLAYER.walk * 0.85);
    const sin = Math.sin(p.yaw), cos = Math.cos(p.yaw);
    // forward is -z at yaw 0
    const vx = (-sin * fx + cos * sx) * speed, vz = (-cos * fx - sin * sx) * speed;
    const ox = p.x, oz = p.z;
    this.collideMove(p, vx * dt, vz * dt);
    const moved = Math.hypot(p.x - ox, p.z - oz);
    p.moving = moved > 0.001;
    this.stats.distance += moved;
    const cell = this.level.cellAt(p.x, p.z, p.f);
    if (cell >= 0 && cell !== p.cell) this.enterCell(cell);
    this.rec.region(this.level.regions.get(p.cell), dt);
    // footsteps
    const gait = p.sprinting ? 'sprint' : p.sneaking ? 'sneak' : 'walk';
    p.stepAcc += moved;
    if (p.stepAcc >= STEP[gait][0]) { p.stepAcc = 0; this.playerStep(gait); }
  }

  // circle vs solid cells with corner rounding (CORE-002)
  collideMove(p, dx, dz) {
    const r = PLAYER.radius, lvl = this.level, agent = { kind: 'player' };
    const solidAt = (cx, cz) => {
      const id = lvl.inside(cx, cz, p.f) ? lvl.id(cx, cz, p.f) : -1;
      if (id < 0) return true;
      if (lvl.type[id] === T.DOOR && lvl.open[id] !== 1) { this.openDoor(id, 'player'); return true; }
      return lvl.solid(id, agent);
    };
    const steps = Math.max(1, Math.ceil(Math.hypot(dx, dz) / 0.2));
    for (let s = 0; s < steps; s++) {
      p.x += dx / steps; this.resolve(p, r, solidAt);
      p.z += dz / steps; this.resolve(p, r, solidAt);
    }
  }
  resolve(p, r, solidAt) {
    const cx = Math.floor(p.x), cz = Math.floor(p.z);
    for (let oz = -1; oz <= 1; oz++) for (let ox = -1; ox <= 1; ox++) {
      const gx = cx + ox, gz = cz + oz;
      if (!solidAt(gx, gz)) continue;
      const nx = Math.max(gx, Math.min(p.x, gx + 1)), nz = Math.max(gz, Math.min(p.z, gz + 1));
      const ddx = p.x - nx, ddz = p.z - nz, d = Math.hypot(ddx, ddz);
      if (d < r) {
        if (d > 1e-6) { p.x = nx + ddx / d * r; p.z = nz + ddz / d * r; }
        else if (ox !== 0) p.x = ox > 0 ? gx - r : gx + 1 + r;
        else p.z = oz > 0 ? gz - r : gz + 1 + r;
      }
    }
  }

  enterCell(cell) {
    const p = this.player;
    p.prevCell = p.cell; p.cell = cell;
    this.rec.enter(cell, this.t);
    this.markExplored();
    const t = this.level.type[cell];
    if (t === T.WATER && !this.flags.drained) p.wet = 1;
    if (t === T.GRATE || t === T.WALKWAY) p.wet = 0;
    // automatic pickups
    for (const e of this.entities) if (!e.taken && e.cell === cell) this.pickup(e);
    if (t === T.EXIT) this.tryExit();
    this.feature.enterCell?.(cell);
    // draft events
    for (const ev of this.events) {
      if (ev.done || ev.kind !== 'draft' || ev.cell !== cell) continue;
      ev.done = true;
      if (p.lantern.lit && p.lantern.held) {
        this.snuffLantern('draft', 6);
        this.emitSound('draft_snuff', p, { caption: 'A cold draft blows your torch out' });
      }
    }
  }
  markExplored() {
    const p = this.player, lvl = this.level;
    const [x, y, f] = lvl.xyf(p.cell);
    for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) {
      if (!lvl.inside(x + dx, y + dy, f)) continue;
      const id = lvl.id(x + dx, y + dy, f);
      if (Math.abs(dx) + Math.abs(dy) <= 2 && lvl.sight(x + .5, y + .5, x + dx + .5, y + dy + .5, f)) this.explored.add(id);
    }
  }

  playerStep(gait) {
    const p = this.player, t = this.level.type[p.cell];
    let surface = this.level.meta.surface ?? 'stone';
    let [, radius] = STEP[gait];
    if (t === T.WATER && !this.flags.drained) { surface = 'water'; radius += 3; }
    else if (t === T.GRATE || t === T.WALKWAY || this.level.marks.get(p.cell)?.steel) { surface = 'steel'; radius += t === T.WALKWAY ? -1.5 : 1.2; }
    else if (this.level.meta.damp || this.level.marks.get(p.cell)?.damp) surface = 'damp';
    if (gait === 'sprint') this.stats.loudSteps++;
    const id = surface === 'water' ? 'step_water' : `step_${gait}_${surface}`;
    this.emitSound(id, { x: p.x, z: p.z, f: p.f, y: p.y }, { source: 'player', volume: gait === 'sneak' ? 0.45 : gait === 'sprint' ? 1 : 0.7 });
    if (p.wet > 0 && this.level.meta.prints) this.leavePrint();
    this.noise(p.cell, radius, gait === 'sprint' ? 'running footsteps' : 'footsteps', { strength: radius, label: gait === 'sprint' ? 'running footsteps' : 'footsteps', player: true });
  }

  // ---------------- lantern (CORE-005, ART-002) ----------------
  updateLantern(dt) {
    const p = this.player, l = p.lantern;
    if (l.snuffT > 0) { l.snuffT -= dt; }
    if (l.lit) {
      p.oil = Math.max(0, p.oil - PLAYER.oilBurn * dt);
      if (p.oil <= 0) { this.snuffLantern('oil'); this.emitSound('lantern_sputter', p, { source: 'player', caption: 'Your torch sputters out: no oil' }); }
    }
  }
  snuffLantern(why, lock = 0) {
    const l = this.player.lantern;
    if (!l.lit) return;
    l.lit = false; l.snuffT = lock;
    this.emit({ type: 'lantern', lit: false, why, held: l.held });
    if (why === 'switch') this.emitSound('lantern_off', this.player, { source: 'player' });
  }
  lightLantern() {
    const p = this.player, l = p.lantern;
    if (l.lit || !l.held) return false;
    if (l.snuffT > 0) { this.message('The draft is still too strong to relight'); return false; }
    if (p.oil <= 0) { this.message('No oil left'); this.emitSound('ui_error', p, { source: 'ui' }); return false; }
    if (this.feature.lightBlocked?.()) { this.message('The relay surge has cut your light'); return false; }
    l.lit = true;
    this.flags.litEver = true;
    this.emit({ type: 'lantern', lit: true, held: true });
    this.emitSound('lantern_on', p, { source: 'player' });
    return true;
  }

  // ---------------- actions ----------------
  handleActions(pressed, input) {
    const p = this.player;
    if (pressed.has('interact')) this.interact();
    if (pressed.has('lantern')) {
      if (!p.lantern.held) this.message('Your torch is set down. Go back to it to pick it up (L).');
      else if (p.lantern.lit) this.snuffLantern('switch');
      else this.lightLantern();
    }
    if (pressed.has('setLantern')) this.toggleSetLantern();
    if (pressed.has('stone')) this.throwStone();
    if (pressed.has('decoy')) this.useDecoy();
    if (pressed.has('wedge')) this.useWedge();
    if (pressed.has('oil')) this.useSpareOil();
    if (pressed.has('potion1')) this.drink('potionSpeed');
    if (pressed.has('potion2')) this.drink('potionInvis');
    if (pressed.has('mirror')) this.feature.mirror?.();
    void input;
  }

  frontCell() {
    const p = this.player;
    const fx = p.x - Math.sin(p.yaw) * 0.75, fz = p.z - Math.cos(p.yaw) * 0.75;
    const c = this.level.cellAt(fx, fz, p.f);
    return c === p.cell ? this.level.cellAt(p.x - Math.sin(p.yaw) * 1.1, p.z - Math.cos(p.yaw) * 1.1, p.f) : c;
  }

  // What E would do now: {label, run}
  interaction() {
    const p = this.player, lvl = this.level;
    if (p.hidden) return { label: 'Leave the hiding place', run: () => this.leaveHide() };
    const here = p.cell, front = this.frontCell();
    const feat = this.feature.interaction?.(here, front);
    if (feat) return feat;
    const hide = lvl.hideAt.get(front);
    if (hide && hide.entrance === here) return { label: `Hide in the ${hide.kind === 'locker' ? 'locker' : hide.kind === 'alcove' ? 'alcove' : 'wardrobe'}`, run: () => this.enterHide(hide) };
    if (lvl.type[front] === T.LOCKED && lvl.open[front] !== 1) {
      return p.hasBronze ? { label: 'Unlock the door with the bronze key', run: () => this.unlock(front) } : { label: 'Locked: it needs a bronze key', run: () => this.emitSound('ui_error', p, { source: 'ui' }) };
    }
    if (lvl.type[front] === T.BARRICADE && lvl.open[front] !== 1) return { label: 'Kick down the barricade (loud: makes a new gap)', run: () => this.dropBarricade(front) };
    const lever = this.entities.find(e => e.kind === 'lever' && !e.taken && (e.cell === here || e.cell === front));
    if (lever) return { label: 'Pull the lever', run: () => this.pullLever(lever) };
    if (lvl.type[here] === T.GATE && !this.armedGates.has(here) && lvl.open[here] === 1) return { label: 'Arm the gate trap', run: () => this.armGate(here) };
    const links = lvl.links.get(here);
    if (links?.length) {
      const l = links[0];
      const up = lvl.xyf(l.to)[2] > p.f;
      return { label: `${l.kind === 'ladder' ? 'Climb the ladder' : 'Take the stairs'} ${up ? 'up' : 'down'}`, run: () => this.startClimb(l) };
    }
    if (lvl.type[here] === T.EXIT && !p.hasKey) return { label: `The exit is locked: find the ${keyName(lvl)}`, run: () => this.emitSound('ui_error', p, { source: 'ui' }) };
    return null;
  }
  interact() { const i = this.interaction(); if (i) i.run(); }
  // BFL-003: a dropped barricade becomes a permanent passage for player and creature alike
  dropBarricade(cell) {
    this.level.open[cell] = 1;
    this.emitSound('wedge_break', this.level.center(cell), { caption: 'The barricade crashes down' });
    this.noise(cell, 14, 'barricade', { strength: 9, label: 'the barricade falling' });
    (this.flags.barricades ??= []).push(cell);
    this.emit({ type: 'open', cell });
    this.feature.onOpen?.(cell, 'barricade');
  }

  pickup(e) {
    const p = this.player;
    const take = (sound, text) => { e.taken = true; this.emitSound(sound, p, { source: 'player' }); if (text) this.message(text); this.emit({ type: 'pickup', kind: e.kind, cell: e.cell }); };
    switch (e.kind) {
      case 'key':
        take('pickup_escape_key', `You have the ${keyName(this.level)}. Get back to the exit!`);
        p.hasKey = true; this.onKey(); break;
      case 'bronzeKey': take('pickup_key', 'A bronze key. It opens a locked shortcut.'); p.hasBronze = true; break;
      case 'oil': take('pickup_oil', 'Lantern oil'); p.oil = Math.min(PLAYER.oilMax, p.oil + PLAYER.oilPickup); break;
      case 'stones': take('pickup_stones', 'Two throwing stones'); p.inv.stones += 2; break;
      case 'potionSpeed': take('pickup_potion', 'A speed potion (1)'); p.inv.potionSpeed++; break;
      case 'potionInvis': take('pickup_potion', 'An invisibility potion (2)'); p.inv.potionInvis++; break;
      case 'mapReveal':
        if (this.options.noMap) { take('pickup_map', 'A torn map fragment, no use without a map'); break; }   // no-map mode
        take('pickup_map', 'A map fragment: nearby passages are marked'); this.revealAround(e.cell, 8); break;
      case 'fuse': take('pickup_fuse', 'A fuse. Bring it to the breaker.'); p.inv.fuse = 1; break;
      case 'mirror': take('pickup_generic', 'An inspection mirror (V)'); p.inv.mirror = 1; break;
      case 'relic': take('pickup_generic', 'A vault relic'); this.flags.relic = e.relic; break;
      case 'note': break; // notes are read with E, not picked up
      default:
        if (this.feature.pickup?.(e)) break;
        if (e.kind && !['lever', 'lockedDoor', 'secretWall', 'gateTrap'].includes(e.kind)) { /* not a pickup */ }
    }
  }
  revealAround(cell, r) {
    const [x, y, f] = this.level.xyf(cell);
    for (let dy = -r; dy <= r; dy++) for (let dx = -r; dx <= r; dx++) {
      if (!this.level.inside(x + dx, y + dy, f)) continue;
      const id = this.level.id(x + dx, y + dy, f);
      if (this.level.walkable(id) || this.level.type[id] === T.LOCKED || this.level.type[id] === T.SECRET) this.revealed.add(id);
    }
  }

  onKey() {
    this.keyTaken = true; this.keyTime = this.t;
    this.rec.startEscape(this.t, this.frameData());
    this.rec.event(this.t, { kind: 'key', weight: 2, cell: this.player.cell });
    this.noise(this.player.cell, 14, 'key', { strength: 9, label: 'the key being taken' });
    if (!this.level.meta.keyKeepsAsleep) for (const cr of this.creatures) {
      cr.wake(this);
      cr.lastHeard = { cell: this.player.cell, t: this.t, strength: 8, kind: 'key' };
      // a trained creature commits to the familiar escape route instead of rushing the key (AI-005)
      if ((this.startModel.runs ?? 0) >= 1 && this.considerPlan(cr, true)) continue;
      if (cr.setPath(this, this.player.cell)) cr.enter(this, 'investigate', 'heard the key being taken');
    }
    this.freshNoises = this.freshNoises.filter(n => n.kind !== 'key');
    if (this.oldMarks.length) {
      for (const m of this.oldMarks) this.marks.push({ ...m, t: this.t });
      this.emit({ type: 'marks' });
      this.caption('Old claw marks: the creatures have waited here for you before.', 'hint');
    }
  }

  tryExit() {
    const p = this.player;
    if (!p.hasKey) { this.message(`The exit is locked. Find the ${keyName(this.level)}.`); return; }
    if (this.feature.exitBlocked?.()) return;
    this.finish('escape', 'escaped');
  }

  enterHide(hide) {
    const p = this.player;
    p.hidden = hide; p.moving = false;
    this.rec.hide(hide.index, this.t);
    this.rec.event(this.t, { kind: 'hide', cell: hide.id, index: hide.index });
    this.emitSound(hide.kind === 'locker' ? 'hide_enter' : 'hide_enter', p, { source: 'player' });
    this.noise(p.cell, 2.5, 'door creak', { strength: 2.5 });
    this.emit({ type: 'hide', inside: true });
  }
  leaveHide() {
    const p = this.player, hide = p.hidden;
    if (!hide) return;
    p.hidden = null;
    const c = this.level.center(hide.entrance);
    p.x = c.x; p.z = c.z; p.yaw = hide.facing + Math.PI;
    this.emitSound('hide_exit', p, { source: 'player' });
    this.emit({ type: 'hide', inside: false });
    if (this.flags.checkedWhileHidden) { this.stats.hideSurvived = true; }
  }

  unlock(cell) {
    this.level.open[cell] = 1;
    this.emitSound('bronze_unlock', this.level.center(cell), { caption: 'The bronze lock turns' });
    this.noise(cell, 6, 'a lock', { strength: 5 });
    this.emit({ type: 'open', cell });
    this.stats.items.bronzeKey = (this.stats.items.bronzeKey ?? 0) + 1;
    this.feature.onOpen?.(cell, 'locked');
  }
  pullLever(lever) {
    lever.taken = true;
    this.emitSound('secret_lever', this.player, { caption: 'The lever grinds down' });
    const target = lever.target;
    if (target >= 0) {
      this.level.open[target] = 1;
      this.emitSound('secret_passage', this.level.center(target), { caption: 'Stone slides open somewhere nearby' });
      this.noise(target, 8, 'grinding stone', { strength: 6 });
      this.emit({ type: 'open', cell: target });
      this.feature.onOpen?.(target, 'secret');
    }
  }
  armGate(cell) {
    this.armedGates.add(cell);
    this.emitSound('pickup_generic', this.player, { source: 'player', caption: 'Gate trap armed' });
    this.message('Gate trap armed: it drops on the next creature to pass');
  }
  openDoor(cell, by) {
    if (this.level.open[cell] === 1) return;
    this.level.open[cell] = 1;
    const c = this.level.center(cell);
    this.emitSound('door_wood', c, { caption: by === 'player' ? null : 'A door creaks open' });
    this.noise(cell, 5, 'a door', { strength: 4, player: by === 'player' });
    this.emit({ type: 'open', cell });
  }

  // creature path blockers: closed doors, wedges, armed gates
  blockedFor(cr, next) {
    const lvl = this.level, t = lvl.type[next];
    if (t === T.DOOR && lvl.open[next] !== 1) {
      const wedge = this.wedges.get(next);
      if (wedge) {
        this.wedges.delete(next);
        cr.pause = wedge; cr.pauseReason = 'forcing a wedged door';
        this.emitSound('wedge_break', lvl.center(next), { caption: 'Wood splinters: the wedge gives way' });
        (this.flags.brokenWedges ??= []).push(next);
        this.noise(next, 8, 'a wedge breaking', { strength: 6, by: cr.id });
        this.feature.onWedgeBroken?.(next);
        this.openDoor(next, 'creature');
        return true;
      }
      cr.pause = 0.6; cr.pauseReason = 'opening a door';
      this.openDoor(next, 'creature');
      return true;
    }
    if (t === T.GATE && this.armedGates.has(next)) {
      this.armedGates.delete(next);
      lvl.open[next] = 0;   // the gate is down: it can still be lifted through, slowly
      cr.pause = 4.2; cr.pauseReason = 'pinned under a gate';
      this.emitSound('gate_drop', lvl.center(next), { caption: 'A gate crashes down on the creature' });
      this.noise(next, 9, 'a gate', { strength: 5, by: cr.id });
      this.rec.event(this.t, { kind: 'gate', cell: next, weight: 1 });
      setTimeoutSim(this, 4.2, () => { lvl.open[next] = 1; });
      return true;
    }
    return false;
  }

  // ---------------- tools ----------------
  throwStone() {
    const p = this.player;
    if (p.inv.stones <= 0) { this.message('No stones'); return; }
    p.inv.stones--;
    this.useItem('stone');
    // fly forward until a wall, at most 9 m; the distraction happens where it lands
    const dx = -Math.sin(p.yaw), dz = -Math.cos(p.yaw);
    let x = p.x, z = p.z, land = p.cell;
    for (let d = 0; d < 9; d += 0.25) {
      const c = this.level.cellAt(x + dx * 0.25, z + dz * 0.25, p.f);
      if (c < 0 || this.level.opaque(c)) break;
      x += dx * 0.25; z += dz * 0.25; land = c;
    }
    this.thrown.push({ x0: p.x, z0: p.z, x, z, f: p.f, cell: land, t: 0, time: 0.25 + Math.hypot(x - p.x, z - p.z) / 14 });
    this.emitSound('stone_throw', p, { source: 'player' });
  }
  updateThrown(dt) {
    for (const s of this.thrown) {
      s.t += dt;
      if (s.t >= s.time && !s.done) {
        s.done = true;
        this.emitSound('stone_impact', { x: s.x, z: s.z, f: s.f }, { caption: 'A stone clatters' });
        this.noise(s.cell, 11, 'a stone', { strength: 8, label: 'a stone landing', distraction: true });
        this.rec.event(this.t, { kind: 'stone', x: s.x, z: s.z, f: s.f });
      }
    }
    this.thrown = this.thrown.filter(s => s.t < s.time + 0.5);
  }
  useDecoy() {
    const p = this.player;
    if (p.inv.decoy <= 0) { this.message('No wind-up decoy'); return; }
    p.inv.decoy--;
    this.useItem('decoy');
    // travels down a clear corridor in the facing direction
    const dirs = [[1, 0], [0, 1], [-1, 0], [0, -1]];
    const fx = -Math.sin(p.yaw), fz = -Math.cos(p.yaw);
    const d = dirs.reduce((best, v) => (v[0] * fx + v[1] * fz > best[0] * fx + best[1] * fz ? v : best));
    const path = [p.cell];
    let [x, y, f] = this.level.xyf(p.cell);
    for (let i = 0; i < 10; i++) {
      x += d[0]; y += d[1];
      if (!this.level.inside(x, y, f)) break;
      const c = this.level.id(x, y, f);
      if (!this.level.walkable(c) || this.level.type[c] === T.DOOR && this.level.open[c] !== 1) break;
      path.push(c);
    }
    this.decoys.push({ path, i: 0, x: p.x, z: p.z, f: p.f, t: 0, life: 7, tick: 0 });
    this.emitSound('decoy_start', p, { source: 'player', caption: 'The decoy whirs away' });
  }
  updateDecoys(dt) {
    for (const d of this.decoys) {
      d.t += dt; d.tick -= dt;
      const target = d.path[Math.min(d.path.length - 1, d.i + 1)];
      const c = this.level.center(target);
      const dx = c.x - d.x, dz = c.z - d.z, len = Math.hypot(dx, dz);
      if (len > 0.02) { const s = Math.min(len, 1.6 * dt); d.x += dx / len * s; d.z += dz / len * s; }
      else if (d.i < d.path.length - 1) d.i++;
      d.cell = this.level.cellAt(d.x, d.z, d.f);
      if (d.tick <= 0 && d.t < d.life) {
        d.tick = 0.5;
        this.emitSound('decoy_tick', d, { caption: d.t < 1 ? 'Tick-tick-tick: the decoy' : null, volume: 0.9 });
        this.noise(d.cell, 9, 'the decoy', { strength: 7, label: 'a ticking decoy', distraction: true });
      }
      if (d.t >= d.life && !d.stopped) { d.stopped = true; this.emitSound('decoy_stop', d, {}); }
    }
    this.decoys = this.decoys.filter(d => d.t < d.life + 1);
  }
  useWedge() {
    const p = this.player;
    if (p.inv.wedge <= 0) { this.message('No door wedge'); return; }
    // the nearest closed or open wooden door next to you
    const lvl = this.level, [x, y, f] = lvl.xyf(p.cell);
    let door = -1;
    const front = this.frontCell();
    if (lvl.type[front] === T.DOOR) door = front;
    for (const [dx, dy] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]]) {
      if (door >= 0) break;
      const c = lvl.id(x + dx, y + dy, f);
      if (lvl.inside(x + dx, y + dy, f) && lvl.type[c] === T.DOOR) door = c;
    }
    if (door < 0) { this.message('Wedges only work in a doorway'); this.emitSound('ui_error', p, { source: 'ui' }); return; }
    p.inv.wedge--;
    this.useItem('wedge');
    lvl.open[door] = 0;   // shut it and jam it
    this.wedges.set(door, 3.5);
    this.emitSound('wedge_place', lvl.center(door), { source: 'player', caption: 'You jam a wedge under the door' });
    this.emit({ type: 'wedge', cell: door });
  }
  useSpareOil() {
    const p = this.player;
    if (p.inv.spareOil <= 0) { this.message('No spare oil'); return; }
    if (!p.lantern.held) { this.message('Refilling needs the torch in your hand'); return; }
    if (p.oil >= PLAYER.oilMax - 0.5) { this.message('The torch is already full'); return; }
    p.inv.spareOil--;
    this.useItem('spareOil');
    p.oil = Math.min(PLAYER.oilMax, p.oil + PLAYER.spareOil);
    this.emitSound('lantern_refill', p, { source: 'player', caption: 'You refill the torch' });
  }
  drink(kind) {
    const p = this.player;
    if (p.inv[kind] <= 0) { this.message(kind === 'potionSpeed' ? 'No speed potion' : 'No invisibility potion'); return; }
    p.inv[kind]--;
    this.useItem(kind);
    if (kind === 'potionSpeed') { p.speedT = 8; this.emitSound('potion_speed', p, { source: 'player', caption: 'Speed surges through your legs' }); }
    else { p.invisT = 8; this.emitSound('potion_invisibility', p, { source: 'player', caption: 'You fade from sight' }); }
  }
  useItem(kind) { this.stats.items[kind] = (this.stats.items[kind] ?? 0) + 1; this.rec.event(this.t, { kind: 'item', item: kind, x: this.player.x, z: this.player.z, f: this.player.f }); }

  toggleSetLantern() {
    const p = this.player, l = p.lantern;
    if (l.held) {
      const t = this.level.type[p.cell];
      if (t === T.WATER || t === T.STAIR || t === T.LADDER) { this.message('Find a dry landing to set the torch down'); return; }
      l.held = false; l.spot = p.cell;
      this.emitSound('lantern_down', p, { source: 'player' });
      this.emit({ type: 'lanternSpot', cell: p.cell, lit: l.lit });
    } else if (p.cell === l.spot) {
      l.held = true; l.spot = -1;
      this.emitSound('lantern_up', p, { source: 'player' });
      this.emit({ type: 'lanternSpot', cell: -1, lit: l.lit });
    } else this.message('Your torch is where you left it: pick it up on that tile');
  }

  // ---------------- looking through grilles, feeds and the mirror (BFL-002, FND-003) ----------------
  startPeek(view) {
    const p = this.player;
    p.peek = { ...view };
    p.frozen = true; p.moving = false;
    this.emit({ type: 'peek', on: true, label: view.label });
  }
  endPeek() {
    const p = this.player;
    if (!p.peek) return;
    p.peek = null; p.frozen = false;
    this.emit({ type: 'peek', on: false });
  }

  // ---------------- climbing ----------------
  startClimb(link) {
    const p = this.player;
    const time = link.kind === 'ladder' ? 2.6 : 2.2;
    p.climb = { from: p.cell, to: link.to, kind: link.kind, t: 0, time, fromF: p.f };
    const toF = this.level.xyf(link.to)[2];
    this.emitSound(link.kind === 'ladder' ? 'climb_ladder' : 'climb_tower', p, { source: 'player' });
    this.noise(p.cell, link.kind === 'ladder' ? 10 : 5, link.kind === 'ladder' ? 'the ladder' : 'stair steps', { strength: link.kind === 'ladder' ? 7 : 4, player: true });
    this.rec.event(this.t, { kind: 'climb', link: link.kind, from: p.f, to: toF });
    this.feature.onClimb?.(link);
  }
  updateClimb(dt) {
    const p = this.player, c = p.climb;
    c.t += dt;
    const toF = this.level.xyf(c.to)[2];
    const k = Math.min(1, c.t / c.time);
    p.y = (c.fromF + (toF - c.fromF) * k) * FLOOR_H;
    if (k >= 1) {
      p.climb = null; p.f = toF; p.y = toF * FLOOR_H;
      const ctr = this.level.center(c.to);
      p.x = ctr.x; p.z = ctr.z;
      this.enterCell(c.to);
      this.emit({ type: 'floor', f: toF });
      if (c.kind === 'ladder') this.flags.usedLadder = true;
    }
  }

  // ---------------- events: drafts, collapse ----------------
  updateEvents(dt) {
    for (const ev of this.events) {
      if (ev.done) continue;
      if (ev.kind === 'collapse' && this.keyTaken && this.t - this.keyTime >= ev.after) {
        ev.done = true;
        const lvl = this.level;
        if (this.player.cell === ev.cell || this.creatures.some(c => c.cell === ev.cell)) { ev.done = false; ev.after += 3; continue; }
        lvl.type[ev.cell] = T.RUBBLE;
        this.emitSound('cave_collapse', lvl.center(ev.cell), { caption: 'Rock thunders down: part of the passage has collapsed' });
        this.noise(ev.cell, 12, 'a collapse', { strength: 7 });
        this.emit({ type: 'rubble', cell: ev.cell });
        this.rec.event(this.t, { kind: 'collapse', cell: ev.cell, weight: 1 });
        for (const cr of this.creatures) if (cr.path.includes(ev.cell)) cr.path = [];
      }
    }
    for (const tm of this.timers ?? []) { tm.t -= dt; if (tm.t <= 0 && !tm.done) { tm.done = true; tm.fn(); } }
    if (this.timers) this.timers = this.timers.filter(tm => !tm.done);
  }

  // ---------------- footprint trail (FND-002) ----------------
  leavePrint() {
    const p = this.player;
    const existing = this.prints.find(pr => pr.cell === p.cell);
    if (existing) return;   // retracing over wet prints keeps their original timestamps
    this.prints.push({ cell: p.cell, x: p.x, z: p.z, f: p.f, yaw: p.yaw, t: this.t });
    p.wet = Math.max(0, p.wet - 0.12);
  }
  updatePrints() { this.prints = this.prints.filter(pr => this.t - pr.t < 40); }

  // ---------------- creature callbacks ----------------
  onSpotted(cr) {
    this.stats.spotted++;
    this.emitSound('monster_spotted', cr, { caption: `${cr.name} has seen you!` });
    this.rec.event(this.t, { kind: 'spotted', creature: cr.kind, x: cr.x, z: cr.z, f: cr.f, weight: 2 });
  }
  onHeard(cr, n) {
    if (n.distraction) { this.stats.distractions++; this.stats.distractionKinds[n.kind] = (this.stats.distractionKinds[n.kind] ?? 0) + 1; }
    const where = this.directionWord(cr);
    this.emitSound(`${cr.kind}_alert`, cr, { caption: `${cr.name} heard ${n.label ?? n.kind}${where}` });
    this.rec.event(this.t, { kind: 'heard', creature: cr.kind, cell: n.cell, noise: n.kind, x: cr.x, z: cr.z, f: cr.f });
  }
  directionWord(cr) {
    const p = this.player;
    if (cr.f !== p.f) return cr.f > p.f ? ' (above you)' : ' (below you)';
    return '';
  }
  onCreatureState(cr, prev, state, reason) {
    this.rec.event(this.t, { kind: 'state', creature: cr.kind, id: cr.id, state, reason, x: cr.x, z: cr.z, f: cr.f });
    if (state === 'ambush' || state === 'stakeout') {
      const near = cr.f === this.player.f && Math.hypot(cr.x - this.player.x, cr.z - this.player.z) < 14;
      // CAM-001: a trained creature taking an intercept imitates retreating steps; the tell is a dragging hitch
      if (state === 'ambush' && near && (this.startModel.runs ?? 0) >= 3 && (this.startModel.traps?.retreat ?? 1) > 0.4) {
        this.emitSound('stalker_retreat', cr, { caption: 'Footsteps hurry away from you… but one step drags, then stops' });
        (this.flags.traps ??= []).push({ kind: 'retreat', creature: cr.kind, t: this.t, spot: cr.plan?.spot ?? -1, caught: false });
        cr.trap = 'retreat';
      } else this.emitSound(`${cr.kind}_intercept`, cr, { caption: `${cr.name} moves off to cut you off` });
    }
  }
  onCreatureCell(cr) {
    // footprints: a creature without a stronger lead inspects readable prints
    if (this.prints.length && (cr.state === 'patrol' || cr.state === 'search')) {
      const pr = this.prints.find(p => p.f === cr.f && this.t - p.t < 30 && Math.abs(this.level.xyf(p.cell)[0] - this.level.xyf(cr.cell)[0]) + Math.abs(this.level.xyf(p.cell)[1] - this.level.xyf(cr.cell)[1]) <= 3);
      if (pr) {
        const newest = this.prints.filter(p => p.f === cr.f).sort((a, b) => b.t - a.t)[0];
        if (newest && cr.setPath(this, newest.cell)) cr.enter(this, 'investigate', 'follows wet footprints');
      }
    }
  }
  creatureStep(cr) {
    let id = cr.k.step;
    const p = this.player;
    if (cr.f !== p.f) id = cr.f > p.f ? 'monster_step_above' : 'monster_step_below';
    else if (this.level.type[cr.cell] === T.WATER && !this.flags.drained) id = 'monster_step_water';
    this.emitSound(id, cr, { volume: cr.state === 'chase' ? 1 : 0.75, fallback: cr.k.step });
    if (this.level.type[cr.cell] === T.WATER && !this.flags.drained) this.emit({ type: 'ripple', x: cr.x, z: cr.z, f: cr.f });
  }
  onAmbushSettled(cr) {
    const plan = cr.plan;
    if (!plan) return;
    this.stats.ambushHolds.push({ cell: plan.spot, t: this.t, creature: cr.kind });
    this.rec.event(this.t, { kind: 'ambushHold', creature: cr.kind, cell: plan.spot, weight: 1 });
    // fresh pale claw marks one step before the predicted turn (AI-008)
    if (plan.turn >= 0 && plan.from >= 0 && this.keyTaken) {
      this.marks.push({ cell: plan.from, turn: plan.turn, kind: 'fresh', t: this.t });
      this.emit({ type: 'marks' });
    }
  }
  onAmbushEnd(cr, why) { this.rec.event(this.t, { kind: 'ambushEnd', creature: cr.kind, why }); }

  // ---------------- hiding (CORE-003) ----------------
  hideUsage(hide) {
    const u = this.startModel.hides?.[hide.index] ?? 0;
    return Math.min(1, u / 3);
  }
  recency(cr) {
    const seen = Math.max(...this.creatures.map(c => c.lastSeen?.t ?? -999));
    return Math.exp(-(this.t - seen) / 12) * (cr ? 1 : 1);
  }
  hideSuspicion(cr, hide) {
    return Math.min(0.9, 0.12 + 0.5 * this.recency(cr) + 0.35 * this.hideUsage(hide));
  }
  pickHideToCheck(cr, origin) {
    const lvl = this.level, [, , of] = lvl.xyf(origin);
    const d = lvl.distances(origin, { kind: 'creature' }, 14);
    let best = null, bestScore = -Infinity;
    for (const h of lvl.hides) {
      if (lvl.xyf(h.id)[2] !== of || cr.checked.has(h.index)) continue;
      const dist = d[h.entrance];
      if (!Number.isFinite(dist)) continue;
      const score = this.hideUsage(h) * 3 + (this.player.hidden === h ? this.recency(cr) * 1.5 : 0) - dist * 0.12;
      if (score > bestScore) { bestScore = score; best = h; }
    }
    return bestScore > -1.2 ? best : null;
  }
  onHideCheckStart(cr, hide) {
    // position-aware handle rattle, even when another locker is empty
    this.emitSound('locker_check', this.level.center(hide.id), { caption: `${cr.name} rattles a hiding place${this.player.hidden === hide ? ' — yours!' : ''}` });
    this.stats.lockerChecks.push({ cell: hide.id, t: this.t, creature: cr.kind, occupied: this.player.hidden === hide });
    this.rec.event(this.t, { kind: 'check', cell: hide.id, creature: cr.kind, occupied: this.player.hidden === hide, weight: this.player.hidden === hide ? 2 : 0 });
    this.model.checked ??= {};
    this.model.checked[hide.index] = (this.model.checked[hide.index] ?? 0) + 1;
    this.emit({ type: 'scratch', hide: hide.index });
  }
  resolveHideCheck(cr, hide) {
    if (this.player.hidden !== hide) return false;
    const p = Math.min(0.92, 0.3 + 0.4 * this.recency(cr) + 0.3 * this.hideUsage(hide));
    this.flags.checkedWhileHidden = true;
    if (this.rng('hidecatch').chance(p)) { this.capture(cr, 'dragged out of the hiding place'); return true; }
    this.caption(`${cr.name} moves on. You hold your breath.`);
    return false;
  }

  // ---------------- planning ----------------
  considerPlan(cr, force = false) {
    if (!this.keyTaken && !force && !this.level.meta.planBeforeKey) return false;
    const trap = this.feature.considerTrap?.(cr) || considerTraps(this, cr);
    if (trap) return true;
    const model = this.startModel;
    if ((model.runs ?? 0) < 1) return false;
    // hard difficulty: the Hunter follows a fresh lead instead of planning
    if (this.difficulty === 'remembers' && cr.kind === 'hunter' && cr.lastHeard && this.t - cr.lastHeard.t < 4 && !force) return false;
    if (this.creatures.some(o => o !== cr && (o.state === 'ambush') && cr.kind === 'hunter' && !force && this.creatures.length < 3)) {
      // one ambusher at a time is enough unless the dungeon is crowded
    }
    const p = this.player;
    const explorer = { prev: p.prevCell, cell: p.cell, speed: p.sprinting ? PLAYER.sprint * 0.85 : PLAYER.walk };
    const trail = new Set(this.rec.trail.filter(s => s.t >= (this.keyTaken ? this.keyTime : 0) - 0.01).map(s => s.cell));
    trail.delete(p.cell);
    const phase = this.keyTaken ? 'escape' : 'explore';
    const plan = planAmbush({ model, level: this.level, creature: { cell: cr.cell, speed: cr.k.walk * cr.pace * HURRY }, explorer, phase, horizon: cr.k.horizon, exit: this.level.meta.exit, trail, kind: cr.kind });
    const decision = this.decisionRecord(cr, plan, explorer, phase);
    if (plan.spot != null && plan.spot >= 0) {
      if (cr.kind === 'hunter' && !force && this.rng('will:' + cr.id).next() > cr.k.ambushWill + 0.3) return false;
      cr.startAmbush(this, plan);
      decision.kind = 'ambush';
      this.rec.decision(decision);
      this.emit({ type: 'decision', decision });
      return true;
    }
    // no spot: the most likely area without a long commitment (the Lurker holds a nearby junction)
    const area = likelyArea(model, this.level, explorer, phase);
    if (area.cell >= 0 && area.cell !== cr.cell && cr.setPath(this, area.cell)) {
      cr.areaCommit = cr.kind === 'lurker' && this.difficulty === 'remembers' ? 7 : PLAN.areaCommit;
      cr.enter(this, 'area', 'heads for where the explorer usually goes');
      decision.kind = 'area'; decision.target = area.cell;
      this.rec.decision(decision);
      return true;
    }
    return false;
  }
  decisionRecord(cr, plan, explorer, phase) {
    const lvl = this.level, p = this.player;
    let probs = [];
    let fork = null;
    if (plan.spot != null && plan.turn >= 0) {
      fork = plan.turn;
      probs = (plan.options ?? []).map(o => ({ cell: o.next, p: o.p, label: relativeLabel(lvl, plan.from, plan.turn, o.next) }));
    } else if (plan.forecast?.steps?.length) {
      const s = plan.forecast.steps[0];
      fork = s.cell;
      probs = s.options.map(o => ({ cell: o.next, p: o.p, label: relativeLabel(lvl, s.prev, s.cell, o.next) }));
    }
    return {
      t: this.t, creature: cr.kind, creatureId: cr.id, kind: 'plan', strategic: true,
      target: plan.spot ?? -1, reason: plan.spot != null ? plan.reason : (plan.reason ?? 'no player route forecast'),
      forecastAvailable: Boolean(plan.forecast?.steps?.length),
      fork, from: plan.from ?? null, probs, trail: plan.forecast?.cells ?? [], eta: plan.eta ?? null, slack: plan.slack ?? null,
      player: { x: p.x, z: p.z, f: p.f, cell: p.cell }, at: { x: cr.x, z: cr.z, f: cr.f, cell: cr.cell }, phase,
      runIndex: this.options.runIndex,
    };
  }
  retreatCell(cr) {
    const lvl = this.level, d = lvl.distances(cr.cell, { kind: 'creature' }, 8);
    const pd = lvl.distances(this.player.cell, { kind: 'creature' }, 16);
    let best = -1, score = -Infinity;
    for (let id = 0; id < lvl.size; id++) {
      if (!Number.isFinite(d[id]) || d[id] < 2 || d[id] > 6) continue;
      const s = (pd[id] ?? 0) - d[id] * 0.3;
      if (Number.isFinite(s) && s > score) { score = s; best = id; }
    }
    return best;
  }
  cellsNear(origin, r) {
    const d = this.level.distances(origin, { kind: 'creature' }, r);
    const out = [];
    for (let i = 0; i < d.length; i++) if (d[i] > 0 && d[i] <= r) out.push(i);
    return out;
  }

  // ---------------- captures ----------------
  checkCaptures() {
    const p = this.player;
    if (p.hidden || p.climb) return;
    for (const cr of this.creatures) {
      if (!cr.awake || cr.climb || cr.f !== p.f || cr.pause > 0) continue;
      const d = Math.hypot(cr.x - p.x, cr.z - p.z);
      if (d < 0.78 && this.level.sight(cr.x, cr.z, p.x, p.z, p.f)) {
        this.capture(cr, 'caught');
        if (this.outcome) return;
      }
    }
  }
  capture(cr, why) {
    this.rec.event(this.t, { kind: 'capture', creature: cr.kind, x: cr.x, z: cr.z, f: cr.f, weight: 3 });
    if (cr.trap) for (const t of this.flags.traps ?? []) if (t.creature === cr.kind && t.kind === cr.trap) t.caught = true;
    if (!this.options.captures) {
      // captures disabled (bot harness): the contact is recorded and the hunt goes on
      this.stats.contacts++;
      if (!this.stats.firstContact) this.stats.firstContact = this.t - (this.keyTaken ? this.keyTime : 0);
      cr.pause = 3; cr.path = []; cr.state = 'patrol'; cr.reason = 'contact (captures off)';
      if (this.player.hidden) this.player.hidden = null;
      return;
    }
    this.emitSound('capture', cr, { caption: `${cr.name} catches you` });
    this.finish('capture', why, cr);
  }

  finish(outcome, reason, cr = null) {
    if (this.outcome) return;
    this.outcome = outcome; this.outcomeReason = reason;
    this.endT = this.t;
    this.captor = cr ? cr.kind : null;
    if (outcome === 'escape') this.emitSound('escape_success', this.player, { source: 'ui' });
    this.emit({ type: 'end', outcome, reason });
  }

  // ---------------- recording ----------------
  frameData() {
    const p = this.player;
    return {
      t: this.t,
      p: [round(p.x), round(p.z), p.f, round(p.yaw), p.hidden ? 1 : 0],
      c: this.creatures.map(c => [round(c.x), round(c.z), c.f, round(c.yaw), c.state, c.goal, c.awake ? 1 : 0, c.kind]),
    };
  }
  recordFrame(dt) {
    this.rec.frameT += dt;
    if (this.rec.frameT >= 0.1) { this.rec.frameT = 0; this.rec.frame(this.t, this.frameData()); }
  }

  // The data the learning step trains on (AI-003)
  runRecord() {
    return {
      trail: this.rec.trail, keyTime: this.keyTaken ? this.keyTime : Infinity,
      hides: this.rec.hides, regions: this.rec.regions, outcome: this.outcome,
      habits: this.habits(),
      traps: this.flags.traps ?? [],
      site: { map: this.level.meta.map, escaped: this.outcome === 'escape', ladderEscape: Boolean(this.flags.ladderEscape), bluffUsed: Boolean(this.flags.bluffUsed) },
    };
  }
  habits() {
    const total = Math.max(1, this.t);
    return {
      earlySprint: this.rec.firstSprint != null && this.rec.firstSprint < 20 ? 1 : 0,
      hiding: Math.min(1, this.rec.hides.length / 2),
      doubleBack: this.doubleBacks(),
      gear: Math.min(1, ((this.stats.items.decoy ?? 0) + (this.stats.items.wedge ?? 0)) / 2),
      saving: (this.stats.items.decoy ?? 0) + (this.stats.items.wedge ?? 0) === 0 ? 1 : 0,
      sprintShare: Math.min(1, this.stats.sprintTime / total),
      decoyUse: Math.min(1, (this.stats.items.decoy ?? 0) / 1),
      wedgeUse: Math.min(1, (this.stats.items.wedge ?? 0) / 1),
    };
  }
  doubleBacks() {
    const tr = this.rec.transitions.filter(s => s.t >= (this.keyTaken ? this.keyTime : 0));
    let n = 0;
    for (let i = 2; i < tr.length; i++) if (tr[i].to === tr[i - 1].from && tr[i - 1].to === tr[i].from) n++;
    return Math.min(1, n / 3);
  }

  // Results for the report (REP-001)
  // what this run changed at the site, for campaign persistence (BFL-003)
  siteChanges() {
    const L = this.level, opened = [];
    for (let id = 0; id < L.size; id++) if ([T.LOCKED, T.SECRET, T.SHUTTER].includes(L.type[id]) && L.open[id] === 1) opened.push(id);
    return { opened, barricades: this.flags.barricades ?? [], wedges: this.flags.brokenWedges ?? [], vaults: this.flags.vaultForced != null ? [this.flags.vaultForced] : [] };
  }
  results() {
    const score = scoreTrail(this.startModel, this.level, this.rec.trail, this.keyTaken ? this.keyTime : Infinity, 4);
    const traffic = {};
    for (const s of this.rec.trail) traffic[s.cell] = (traffic[s.cell] ?? 0) + 1;
    const predicted = hotspots(this.startModel, this.level, null, 30).map(([c, v]) => ({ cell: c, v }));
    return {
      outcome: this.outcome, reason: this.outcomeReason, time: this.endT ?? this.t, distance: this.stats.distance,
      spotted: this.stats.spotted, items: { ...this.stats.items }, distractions: this.stats.distractions,
      distractionKinds: { ...this.stats.distractionKinds }, hitRate: score.accuracy, nextMove: score.nextMove,
      decisions: score.decisions, traffic, predicted, ambushHolds: this.stats.ambushHolds, lockerChecks: this.stats.lockerChecks,
      sprinted: this.stats.sprintTime > 0.3, unseen: this.stats.spotted === 0, captor: this.captor,
      usedLadder: Boolean(this.flags.usedLadder), hideSurvived: this.stats.hideSurvived, flags: { ...this.flags },
      keyTime: this.keyTaken ? this.keyTime : null, loudSteps: this.stats.loudSteps, siteChanges: this.siteChanges(),
    };
  }
}

function round(v) { return Math.round(v * 100) / 100; }
function setTimeoutSim(sim, t, fn) { (sim.timers ??= []).push({ t, fn }); }
export { setTimeoutSim, TYPE_NAMES, isDecision, odds };
