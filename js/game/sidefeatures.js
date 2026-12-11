// Mechanics of the side maps and campaign sites. Registered per map with the simulation.
// Service Wing (MAP-002), Flooded Cistern (MAP-003), Bell Tower (MAP-004, CAM-001, CAM-002,
// BFL-001), Iron Foundry (FND-001..003), and on every campaign site: maintenance notes and
// vaults (CAM-004), archive relays (BFL-004) and observation grilles (BFL-002).
import { registerFeatures } from './features.js';
import { T, FLOOR_H } from '../core/grid.js';
import { forgetStrongestRoute } from '../ai/memory.js';
import { astar } from '../core/pathfind.js';

const DIRS = [[1, 0], [0, 1], [-1, 0], [0, -1]];
const yawTo = (ax, az, bx, bz) => Math.atan2(-(bx - ax), -(bz - az));

// a wall camera hangs at the back of its cell and looks down the longest open corridor
export function aimCamera(L, [x, y, f]) {
  let best = null;
  for (const [dx, dy] of DIRS) {
    let n = 0;
    while (n < 20 && L.walkable(L.id(x + dx * (n + 1), y + dy * (n + 1), f))) n++;
    if (!best || n > best.n) best = { n, dx, dy };
  }
  return [x - best.dx * 0.4, y - best.dy * 0.4, f, Math.atan2(-best.dx, -best.dy)];
}

function common(sim, extra = {}) {
  const def = sim.level.meta.def ?? {};
  const site = sim.level.meta.site ?? {};
  const ents = kind => sim.entities.filter(e => e.kind === kind);
  const near = (e, here, front) => e.cell === here || e.cell === front;
  const f = {
    relayCut: 0,
    interaction(here, front) {
      const p = sim.player;
      for (const e of sim.entities) {
        if (!near(e, here, front)) continue;
        if (e.kind === 'note') return { label: 'Read the maintenance note', run: () => f.readNote(e) };
        if (e.kind === 'grille') return { label: 'Look through the observation grille', run: () => f.grille(e) };
        if (e.kind === 'relay' && !e.taken && !site.relaySpent) return { label: 'Trip the archive relay (one use)', run: () => f.relay(e) };
        if (e.kind === 'vault' && sim.keyTaken && !e.taken) {
          const forced = (site.vaults ?? []).includes(e.cell);
          return { label: forced ? 'Search the forced vault' : 'Break open the vault alcove (loud)', run: () => f.vault(e, forced) };
        }
        if (e.kind === 'vault' && !sim.keyTaken) return { label: 'A sealed vault alcove: it opens once the key is taken', run: () => {} };
      }
      const r = extra.interaction?.(here, front);
      if (r) return r;
      void p;
      return null;
    },
    readNote(e) {
      const text = e.text ?? def.notes?.[0] ?? 'A maintenance note, too stained to read.';
      sim.message(text, 8);
      sim.emitSound('pickup_map', sim.player, { source: 'player' });
      (sim.flags.notes ??= []).includes(sim.level.meta.map) || sim.flags.notes.push(sim.level.meta.map);
      sim.emit({ type: 'note', map: sim.level.meta.map, text });
    },
    grille(e) {
      const g = def.grille;
      if (!g) return;
      const lf = g.floor ?? sim.level.xyf(e.cell)[2];
      const c = sim.level.center(e.cell);
      const [lx, ly] = g.look;
      // the narrowed view looks from the grille toward the watched area, at that floor's height
      sim.startPeek({ x: c.x, z: c.z, y: (lf - sim.player.f) * FLOOR_H + (lf === sim.player.f ? 1.45 : 2.0), yaw: yawTo(c.x, c.z, lx + 0.5, ly + 0.5), pitch: lf === sim.player.f ? -0.05 : -0.35, f: lf, label: 'Observation grille — press E to step back', narrow: true });
      sim.emitSound('hide_enter', sim.player, { source: 'player', volume: 0.4 });
    },
    relay(e) {
      e.taken = true;
      sim.flags.relayUsed = true;
      const removed = forgetStrongestRoute(sim.startModel, sim.level);
      forgetStrongestRoute(sim.model, sim.level);   // the stored model forgets it too
      sim.emitSound('relay_surge', sim.level.center(e.cell), { caption: 'The archive relay discharges with a deafening crack' });
      sim.noise(e.cell, 22, 'relay', { strength: 12, label: 'the relay discharge' });
      sim.snuffLantern('relay', 7);
      f.relayCut = 7;
      sim.message(`The relay burns out what the creatures knew of your strongest escape route${removed ? '' : ' (they had not learned one yet)'}. Your torch is out for seven seconds.`, 6);
      for (const cr of sim.creatures) if (cr.state === 'ambush' || cr.state === 'stakeout') cr.endAmbush(sim, 'the relay erased its plan');
    },
    vault(e, forced) {
      e.taken = true;
      const c = sim.level.center(e.cell);
      if (!forced) {
        sim.emitSound('vault_break', c, { caption: 'The vault latch shatters — loud!' });
        sim.noise(e.cell, 18, 'vault', { strength: 11, label: 'the vault breaking' });
        // breaking it open releases the creatures' ambush commitment
        for (const cr of sim.creatures) if (cr.state === 'ambush' || cr.state === 'stakeout') cr.interrupt(sim, 'a loud crash released its commitment');
      } else sim.emitSound('pickup_generic', c, { source: 'player', caption: 'You search the forced vault quietly' });
      sim.flags.vaultForced = e.cell;
      sim.flags.relic = sim.level.meta.map;
      sim.message(`A relic of the previous escapee from the ${def.name ?? 'site'}. Escape with it to keep it in the archive.`, 5);
    },
    lightBlocked() { return f.relayCut > 0; },
    update(dt) {
      f.relayCut = Math.max(0, f.relayCut - dt);
      extra.update?.(dt);
    },
  };
  return Object.assign({}, extra, f, { interaction: f.interaction, update: f.update });
}

// ---------------- Service Wing ----------------
registerFeatures('service', sim => {
  const L = sim.level, def = L.meta.def;
  sim.flags.power = false; sim.flags.circuit = null; sim.flags.feed = 0;
  const shutters = [];
  for (let id = 0; id < L.size; id++) if (L.type[id] === T.SHUTTER) shutters.push(id);
  const aimed = def.cameras.map(c => aimCamera(L, c));
  const feedView = i => {
    const [x, y, f, yaw] = aimed[i % aimed.length];
    return { x: x + 0.5, z: y + 0.5, y: 1.95, yaw, pitch: -0.35, f, label: `Camera ${i % def.cameras.length + 1} of ${def.cameras.length} — E: next feed / step back`, camera: true };
  };
  return common(sim, {
    interaction(here, front) {
      const p = sim.player;
      const breaker = sim.entities.find(e => e.kind === 'breaker' && (e.cell === here || e.cell === front));
      if (breaker) {
        if (!sim.flags.power) return p.inv.fuse ? { label: 'Fit the fuse and throw the breaker (loud)', run: () => this.power() } : { label: 'The breaker needs a fuse', run: () => sim.emitSound('ui_error', p, { source: 'ui' }) };
        return { label: `Switch the circuit to ${sim.flags.circuit === 'cameras' ? 'the shutters' : 'the cameras'}`, run: () => this.circuit() };
      }
      const term = sim.entities.find(e => e.kind === 'terminal' && (e.cell === here || e.cell === front));
      if (term) return sim.flags.circuit === 'cameras' ? { label: 'Watch the camera feeds', run: () => { sim.flags.feed = 0; sim.startPeek(feedView(0)); sim.emitSound('camera_on', p, { source: 'player' }); } } : { label: 'The terminal is dead: the camera circuit has no power', run: () => {} };
      const sh = shutters.find(c => c === front || c === here);
      if (sh != null && L.open[sh] !== 1) return sim.flags.circuit === 'shutters' ? { label: 'Raise the shutter (noisy)', run: () => this.raise(sh) } : { label: 'The shutter controls have no power', run: () => {} };
      return null;
    },
    power() {
      const p = sim.player;
      p.inv.fuse = 0; sim.flags.power = true; sim.flags.circuit = 'cameras';
      L.meta.lightsOn = true; sim.powerDark = false;
      sim.emitSound('breaker_on', p, { caption: 'The breaker slams home: the lights come on' });
      const b = sim.entities.find(e => e.kind === 'breaker');
      sim.noise(b.cell, 40, 'breaker', { strength: 12, label: 'the breaker' });
      // restoring the lights draws the Hunter
      for (const cr of sim.creatures) { cr.wake(sim, 'the lights came on'); if (cr.setPath(sim, b.cell)) cr.enter(sim, 'investigate', 'drawn by the breaker'); }
      sim.emit({ type: 'power', on: true });
    },
    circuit() {
      sim.flags.circuit = sim.flags.circuit === 'cameras' ? 'shutters' : 'cameras';
      sim.emitSound('camera_switch', sim.player, { source: 'player', caption: `Power to the ${sim.flags.circuit}` });
      sim.message(sim.flags.circuit === 'cameras' ? 'Camera circuit live. General lighting stays on.' : 'Shutter controls live. The cameras go dark.');
    },
    raise(cell) {
      L.open[cell] = 1;
      sim.emitSound('shutter_raise', L.center(cell), { caption: 'The shutter rattles up — loudly' });
      sim.noise(cell, 13, 'shutter', { strength: 8, label: 'the shutter' });
      sim.emit({ type: 'open', cell });
      sim.feature.onOpen?.(cell, 'shutter');
    },
    updatePeek(dt, pressed) {
      const p = sim.player;
      if (!p.peek?.camera) return false;
      if (pressed.has('interact')) {
        sim.flags.feed++;
        if (sim.flags.feed >= def.cameras.length) { sim.endPeek(); sim.emitSound('camera_off', p, { source: 'player' }); }
        else { p.peek = feedView(sim.flags.feed); sim.emitSound('camera_switch', p, { source: 'player' }); }
        return true;
      }
      if (sim.flags.circuit !== 'cameras') { sim.endPeek(); return true; }
      return false;
    },
  });
});

// ---------------- Flooded Cistern ----------------
registerFeatures('cistern', sim => {
  const L = sim.level;
  const sluices = [];
  for (let id = 0; id < L.size; id++) if (L.type[id] === T.SHUTTER) sluices.push(id);
  let drainT = 0;
  return common(sim, {
    interaction(here, front) {
      const pump = sim.entities.find(e => e.kind === 'pump' && (e.cell === here || e.cell === front));
      if (pump && !sim.flags.pumping && !sim.flags.drained) return { label: 'Start the pump (wakes the Lurker)', run: () => this.start(pump) };
      return null;
    },
    start(pump) {
      sim.flags.pumping = true; drainT = 0;
      sim.emitSound('pump_start', L.center(pump.cell), { caption: 'The pump coughs and starts thumping' });
      sim.noise(pump.cell, 30, 'pump', { strength: 11, label: 'the pump' });
      for (const cr of sim.creatures) if (cr.kind === 'lurker') { cr.wake(sim, 'the pump woke it'); if (cr.setPath(sim, pump.cell)) cr.enter(sim, 'investigate', 'drawn by the pump'); }
    },
    update(dt) {
      if (!sim.flags.pumping) return;
      drainT += dt;
      if (drainT >= (L.meta.def.pump?.drainTime ?? 6)) {
        sim.flags.pumping = false; sim.flags.drained = true;
        sim.emitSound('pump_stop', sim.player, { caption: 'The pump stops. The basin has drained.' });
        sim.emitSound('cistern_drain', sim.player, {});
        for (const s of sluices) { L.open[s] = 1; sim.emit({ type: 'open', cell: s }); }
        sim.emitSound('sluice_open', L.center(sluices[0] ?? sim.player.cell), { caption: 'A sluice gate grinds open: a shorter way' });
        sim.emit({ type: 'drained' });
      }
    },
  });
});

// ---------------- Bell Tower ----------------
registerFeatures('tower', sim => {
  const L = sim.level;
  const ladder = [...L.links].find(([, ls]) => ls.some(l => l.kind === 'ladder'));
  const ladderTop = ladder ? (L.xyf(ladder[0])[2] > L.xyf(ladder[1][0].to)[2] ? ladder[0] : ladder[1][0].to) : -1;
  const ladderBottom = ladder ? (ladderTop === ladder[0] ? ladder[1][0].to : ladder[0]) : -1;
  let metalT = 18 + sim.rng('metal').next() * 15, breathT = 0;
  const habits = sim.startModel.tower ?? { ladderEscapes: [], bluffs: 0 };
  sim.flags.towerHabits = habits;
  return common(sim, {
    ladderTop, ladderBottom,
    interaction(here, front) {
      const bell = sim.entities.find(e => e.kind === 'bell' && (e.cell === here || e.cell === front));
      if (bell && !bell.taken) return { label: 'Ring the bell (one use: it calls a creature up)', run: () => this.ring(bell) };
      const cage = sim.entities.find(e => e.kind === 'cage' && (e.cell === here || e.cell === front));
      if (cage && !cage.taken) return { label: 'Release the empty cage down the shaft (one use)', run: () => this.cage(cage) };
      return null;
    },
    ring(bell) {
      bell.taken = true;
      sim.flags.bellT = sim.t;
      sim.emitSound('tower_bell', L.center(bell.cell), { caption: 'The great bell booms through the tower' });
      sim.emitSound('tower_rope', sim.player, { source: 'player' });
      sim.noise(bell.cell, 60, 'bell', { strength: 14, label: 'the bell' });
      sim.flags.rangBell = true;
      for (const cr of sim.creatures) {
        cr.wake(sim, 'the bell');
        if (cr.state === 'stakeout') continue;   // a creature waiting under the ladder ignores it
        if (cr.setPath(sim, bell.cell)) cr.enter(sim, 'investigate', 'climbs toward the bell');
      }
    },
    // the one-use empty cage: a descent sequence that sounds like you going down the ladder
    cage(cage) {
      cage.taken = true;
      sim.flags.cageT = sim.t;
      const landing = ladderBottom;
      for (let i = 0; i < 5; i++) (sim.timers ??= []).push({ t: 0.5 + i * 0.7, fn: () => sim.emitSound('climb_ladder', L.center(ladderTop >= 0 ? ladderTop : cage.cell), { caption: i === 0 ? 'The cage clanks down the ladder shaft — it sounds like someone descending' : null, volume: 0.9 }) });
      (sim.timers ??= []).push({ t: 4, fn: () => sim.emitSound('stone_impact', L.center(landing), { caption: 'Something lands at the bottom of the ladder' }) });
      // after repeated empty descents the creature waits for corroboration (BFL-001)
      const credible = habits.bluffs < 2 || (sim.flags.bellT != null && sim.t - sim.flags.bellT < 25) || this.lanternNearLanding(landing);
      (sim.timers ??= []).push({ t: 4, fn: () => {
        if (credible) {
          sim.noise(landing, 40, 'descent', { strength: 12, label: 'someone at the ladder foot' });
          for (const cr of sim.creatures) { cr.wake(sim, 'the descent'); if (cr.setPath(sim, landing)) cr.enter(sim, 'investigate', 'runs to the cage landing'); }
          sim.flags.bluffWorked = true;
        } else {
          sim.caption('Nothing answers below. It has heard empty descents before and waits for more.', 'hint');
          sim.flags.bluffIgnored = true;
        }
      } });
      sim.flags.bluffUsed = true;
    },
    lanternNearLanding(landing) {
      const l = sim.player.lantern;
      if (!l.lit || l.spot < 0) return false;
      const a = L.xyf(l.spot), b = L.xyf(landing);
      return a[2] === b[2] && Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) <= 3;
    },
    // CAM-001: after two recent escapes by ladder, wait below it instead of following the bell
    considerTrap(cr) {
      if (ladderBottom < 0 || cr.stakeoutDone) return false;
      const recent = habits.ladderEscapes.filter(x => x).length;
      const weight = recent >= 2 ? 1 : 0;
      if (!weight || !sim.keyTaken) return false;
      if (sim.creatures.some(o => o !== cr && o.state === 'stakeout')) return false;
      const path = astar(L, cr.cell, ladderBottom, { agent: { kind: 'creature' } });
      if (!path) return false;
      cr.stakeoutDone = true;
      const decision = { t: sim.t, creature: cr.kind, kind: 'stakeout', strategic: true, target: ladderBottom, reason: 'waits below the maintenance ladder: you used it on your last escapes', probs: [], trail: [], player: { x: sim.player.x, z: sim.player.z, f: sim.player.f, cell: sim.player.cell }, at: { x: cr.x, z: cr.z, f: cr.f, cell: cr.cell }, fork: null, forecastAvailable: false };
      cr.startAmbush(sim, { spot: ladderBottom, path, hold: 30, reason: decision.reason, turn: -1, from: -1 }, 'stakeout');
      sim.rec.decision(decision); sim.emit({ type: 'decision', decision });
      sim.flags.stakeout = true;
      return true;
    },
    update(dt) {
      // loose metal false alarms after the key: environmental, not creatures
      if (sim.keyTaken) {
        metalT -= dt;
        if (metalT <= 0) {
          metalT = 20 + sim.rng('metal').next() * 20;
          const r = sim.rng('metal');
          const p = sim.player;
          sim.emitSound('tower_loose_metal', { x: p.x + (r.next() - 0.5) * 8, z: p.z + (r.next() - 0.5) * 8, f: p.f }, { caption: 'Loose metal clanks in the wind' });
        }
      }
      // CAM-002: an audible breathing warning from below when a creature waits at the ladder foot
      breathT -= dt;
      if (sim.player.cell === ladderTop && breathT <= 0 && sim.creatures.some(c => c.state === 'stakeout' && c.cell === ladderBottom)) {
        breathT = 3;
        sim.emitSound('monster_ambush_breath', L.center(ladderBottom), { caption: 'Heavy breathing from the bottom of the ladder', volume: 1 });
      }
    },
    onClimb(link) {
      if (link.kind === 'ladder' && sim.keyTaken) sim.flags.ladderEscape = true;
    },
  });
});

// ---------------- Iron Foundry ----------------
registerFeatures('foundry', sim => {
  const L = sim.level, def = L.meta.def;
  let progress = 0, winding = false, ratchet = 0;
  sim.flags.lift = 0;
  if (def.mirror) sim.player.inv.mirror = 1;
  let mirror = null;   // {cell, look:[x,y], yaw}
  return common(sim, {
    interaction(here, front) {
      const crank = sim.entities.find(e => e.kind === 'crank' && (e.cell === here || e.cell === front));
      if (crank) {
        if (progress >= def.lift.crankTime) return { label: 'The lift is wound: step onto it to escape', run: () => {} };
        return winding ? { label: 'Let go of the crank (drops the platform: loud, resets)', run: () => this.drop(crank) } : { label: `Wind the lift crank (${Math.floor(progress)} / ${def.lift.crankTime} s)`, run: () => { winding = true; this.crankCell = crank.cell; sim.emitSound('lift_crank', L.center(crank.cell), { caption: 'The crank ratchets' }); } };
      }
      if (mirror && (here === mirror.cell || front === mirror.cell)) return { label: 'Retrieve the inspection mirror', run: () => this.retrieve() };
      return null;
    },
    drop(crank) {
      winding = false; progress = 0; sim.flags.lift = 0;
      sim.emitSound('lift_drop', L.center(crank.cell), { caption: 'The lift platform crashes to the bottom' });
      sim.noise(crank.cell, 24, 'lift', { strength: 12, label: 'the lift crashing down' });
    },
    exitBlocked() {
      if (progress < def.lift.crankTime) { sim.message(`The exit lift is not wound (${Math.floor(progress)} / ${def.lift.crankTime} s at the crank)`); return true; }
      return false;
    },
    update(dt) {
      if (winding) {
        if (sim.player.cell !== this.crankCell || sim.player.hidden) { winding = false; sim.caption('You left the crank: the lift stops winding'); }
        else {
          progress = Math.min(def.lift.crankTime, progress + dt);
          sim.flags.lift = progress / def.lift.crankTime;
          ratchet -= dt;
          if (ratchet <= 0) { ratchet = 1.4; sim.emitSound('lift_crank', L.center(this.crankCell), { volume: 0.6 }); sim.noise(this.crankCell, 8, 'crank', { strength: 6, label: 'the crank' }); }
          if (progress >= def.lift.crankTime) { winding = false; sim.emitSound('breaker_on', L.center(this.crankCell), { caption: 'The lift locks at the top: ready' }); }
        }
      }
      // a creature close to the active mirror investigates its glint
      if (mirror && sim.player.peek?.mirror) for (const cr of sim.creatures) {
        if (!cr.awake || cr.f !== L.xyf(mirror.cell)[2] || cr.state === 'chase') continue;
        const c = L.center(mirror.cell);
        if (Math.hypot(cr.x - c.x, cr.z - c.z) < 4 && cr.state !== 'investigate') { if (cr.setPath(sim, mirror.cell)) cr.enter(sim, 'investigate', 'a glint caught its eye'); }
      }
    },
    // FND-003: place at the next clear corner in the facing direction; use from a nearby tile
    mirror() {
      const p = sim.player;
      if (p.peek?.mirror) { sim.endPeek(); return; }
      if (mirror) {
        const [mx, my, mf] = L.xyf(mirror.cell), [px, py, pf] = L.xyf(p.cell);
        if (mf === pf && Math.abs(mx - px) + Math.abs(my - py) <= 1) {
          const c = L.center(mirror.cell);
          sim.startPeek({ x: c.x, z: c.z, y: 1.1, yaw: mirror.yaw, pitch: -0.05, f: mf, label: 'Mirror view — V to step back', mirror: true });
          return;
        }
        sim.message('Stand next to the mirror to look into it, or retrieve it from its tile (E)');
        return;
      }
      if (!p.inv.mirror) { sim.message('No inspection mirror'); return; }
      const fx = -Math.sin(p.yaw), fz = -Math.cos(p.yaw);
      const d = DIRS.reduce((b, v) => (v[0] * fx + v[1] * fz > b[0] * fx + b[1] * fz ? v : b));
      let [x, y, f] = L.xyf(p.cell);
      for (let i = 0; i < 8; i++) {
        const nx = x + d[0], ny = y + d[1];
        if (!L.walkable(L.id(nx, ny, f))) break;
        x = nx; y = ny;
        const side = [[d[1], -d[0]], [-d[1], d[0]]].find(([sx, sy]) => L.walkable(L.id(x + sx, y + sy, f)));
        if (side) {
          const cell = L.id(x, y, f), c = L.center(cell);
          mirror = { cell, yaw: yawTo(c.x, c.z, c.x + side[0], c.z + side[1]) };
          p.inv.mirror = 0; sim.flags.mirrorOut = true;
          sim.emitSound('wedge_place', c, { source: 'player', caption: 'You set the mirror at the corner' });
          sim.emit({ type: 'mirror', cell, yaw: mirror.yaw });
          sim.flags.mirrorPlaced = cell;
          return;
        }
      }
      sim.message('No clear corner ahead to set the mirror');
    },
    retrieve() {
      if (sim.player.peek?.mirror) sim.endPeek();
      mirror = null; sim.player.inv.mirror = 1; sim.flags.mirrorOut = false;
      sim.emitSound('pickup_generic', sim.player, { source: 'player' });
      sim.emit({ type: 'mirror', cell: -1 });
      sim.flags.mirrorPlaced = null;
    },
    get mirrorState() { return mirror; },
  });
});

// generated dungeons in the campaign or workshop get notes and relays too
registerFeatures('dungeon', sim => common(sim, {}));

// ---------------- Service Wing rescue (BFL-006) ----------------
// The survivor follows or waits on command, cannot squeeze through the narrow cut-through or
// climb ladders, limps loudly, and is lost if a creature reaches them.
import { featureFactory } from './features.js';
registerFeatures('rescue', sim => {
  const base = featureFactory('service')(sim);
  const L = sim.level;
  const start = sim.level.meta.survivorCell;
  const c0 = L.center(start);
  // slumped facing the open floor beside them (not a wall), until the explorer comes near
  const open = L.neighbors(start).map(n => n.to ?? n).find(n => L.walkable(n) && L.xyf(n)[2] === c0.f);
  const oc = open != null ? L.center(open) : null;
  const sv = sim.survivor = { x: c0.x, z: c0.z, f: c0.f, cell: start, found: false, follow: false, path: [], limpT: 0, yaw: oc ? Math.atan2(-(oc.x - c0.x), -(oc.z - c0.z)) : 0 };
  const SPEED = 1.45;
  const repath = () => {
    const goal = sim.player.cell;
    const path = astar(L, sv.cell, goal, { agent: { kind: 'survivor' } });
    sv.path = path ? path.slice(1, -1) : [];
  };
  let repathT = 0;
  return Object.assign({}, base, {
    interaction(here, front) {
      const near = Math.hypot(sv.x - sim.player.x, sv.z - sim.player.z) < 1.6 && sv.f === sim.player.f;
      if (near) return sv.follow ? { label: 'Signal the survivor to wait here', run: () => this.signal(false) } : { label: sv.found ? 'Signal the survivor to follow you' : 'Help the wounded survivor up', run: () => this.signal(true) };
      return base.interaction(here, front);
    },
    signal(follow) {
      sv.found = true; sv.follow = follow; sim.flags.survivorFollowing = follow; sim.flags.survivorFound = true;
      sim.emitSound('ui_select', sim.player, { source: 'player', caption: follow ? '"I\'m with you. Go slow."' : '"I\'ll wait. Don\'t be long."' });
      if (follow) repath();
    },
    exitBlocked() {
      if (!sv.found || Math.hypot(sv.x - sim.player.x, sv.z - sim.player.z) > 2.5 || sv.f !== sim.player.f) { sim.message('Bring the survivor with you to the exit'); return true; }
      return base.exitBlocked?.() ?? false;
    },
    update(dt) {
      base.update(dt);
      const pdx = sim.player.x - sv.x, pdz = sim.player.z - sv.z;
      if (!sv.path.length && sim.player.f === sv.f && Math.hypot(pdx, pdz) < 4) {   // looks up at the explorer
        const want = Math.atan2(-pdx, -pdz), d = ((want - sv.yaw + Math.PI * 3) % (Math.PI * 2)) - Math.PI;
        sv.yaw += d * Math.min(1, dt * 4);
      }
      if (sv.follow) {
        repathT -= dt;
        if (repathT <= 0) { repathT = 0.6; repath(); }
        const next = sv.path[0];
        if (next != null && Math.hypot(sv.x - sim.player.x, sv.z - sim.player.z) > 1.3) {
          const t = L.center(next);
          const dx = t.x - sv.x, dz = t.z - sv.z, d = Math.hypot(dx, dz);
          const step = Math.min(d, SPEED * dt);
          if (d > 1e-3) { sv.x += dx / d * step; sv.z += dz / d * step; sv.yaw = Math.atan2(-dx, -dz); }
          if (d < 0.08) { sv.cell = next; sv.f = t.f; sv.path.shift(); }
          // the limp is loud enough to draw the creature
          sv.limpT -= dt;
          if (sv.limpT <= 0) { sv.limpT = 1.1; sim.emitSound('step_walk_steel', sv, { volume: 0.9, caption: null }); sim.noise(sv.cell, 7, 'limp', { strength: 5, label: "the survivor's limp" }); }
        }
      }
      // a creature reaching the survivor ends the mission unless the explorer stands with them
      for (const cr of sim.creatures) {
        if (sim.outcome || cr.f !== sv.f || !cr.awake) continue;
        if (Math.hypot(cr.x - sv.x, cr.z - sv.z) < 0.75) {
          const guarded = Math.hypot(sim.player.x - sv.x, sim.player.z - sv.z) < 1.2;
          if (guarded) { cr.startRetreat?.(sim); sim.caption('You shove the survivor behind you — it backs off, for now'); }
          else { sim.flags.survivorLost = true; sim.capture(cr, 'reached the survivor'); }
        }
      }
    },
  });
});

// ---------------- two-player operator mission (FND-004) ----------------
// The operator cycles live camera views, works the transfer gate and can send an intercom
// warning that the creature also hears. The explorer must cross the gate and escape with the key.
registerFeatures('coop', sim => {
  const base = featureFactory('service')(sim);
  const L = sim.level, def = L.meta.def;
  const gate = L.meta.coopGate;
  const gx = L.xyf(gate);
  const cams = [...def.cameras, [gx[0] + 1, gx[1], 0]].map(c => aimCamera(L, c));
  const op = sim.operator = { cam: 0, intercomT: 0, cams, gateOpen: false };
  return Object.assign({}, base, {
    interaction(here, front) {
      if (front === gate && L.open[gate] !== 1) return { label: 'The transfer gate is shut: the operator controls it', run: () => {} };
      const r = base.interaction(here, front);
      if (r && /shutter/i.test(r.label) && (here === gate || front === gate)) return null;
      return r;
    },
    operatorView() {
      const [x, y, f, yaw] = cams[op.cam % cams.length];
      return { x: x + 0.5, z: y + 0.5, y: f * 3.4 + 1.95, yaw, pitch: -0.35, f, label: `Camera ${op.cam % cams.length + 1} of ${cams.length}` };
    },
    operator(code) {
      if (code === 'ArrowRight') op.cam = (op.cam + 1) % cams.length;
      if (code === 'ArrowLeft') op.cam = (op.cam + cams.length - 1) % cams.length;
      if (code === 'ArrowUp') {
        op.gateOpen = !op.gateOpen; L.open[gate] = op.gateOpen ? 1 : 0;
        sim.emitSound('shutter_raise', L.center(gate), { caption: op.gateOpen ? 'Operator: transfer gate up' : 'Operator: transfer gate down' });
        sim.noise(gate, 9, 'gate', { strength: 6, label: 'the transfer gate' });
        sim.emit({ type: 'open', cell: gate });
      }
      if (code === 'ArrowDown' && op.intercomT <= 0) {
        op.intercomT = 8;
        const [x, y, f] = cams[op.cam % cams.length];
        const cell = L.id(x, y, f);
        const at = L.walkable(cell) ? cell : L.openSides(cell)[0] ?? sim.player.cell;
        sim.emitSound('camera_switch', L.center(at), { caption: 'Intercom: "Careful — it\'s close!" (the creature hears it too)' });
        sim.noise(at, 12, 'intercom', { strength: 8, label: 'the intercom' });
      }
    },
    exitBlocked() {
      if (!sim.flags.crossedGate) { sim.message('Cross the operator\'s transfer gate first'); return true; }
      return base.exitBlocked?.() ?? false;
    },
    enterCell(cell) { if (cell === gate) sim.flags.crossedGate = true; base.enterCell?.(cell); },
    update(dt) { base.update(dt); op.intercomT = Math.max(0, op.intercomT - dt); },
  });
});
