// Creature state machine (AI-001, AI-002, AI-004, AI-005, CORE-003).
// States: dormant, patrol, investigate, chase, search, check (a hiding place), ambush,
// retreat (Stalker), area (short wait in the most likely area), stakeout (CAM-001), held.
import { astar } from '../core/pathfind.js';
import { soundDistance } from '../core/noise.js';
import { T, FLOOR_H } from '../core/grid.js';
import { planAmbush, likelyArea, PLAN, relativeLabel } from './plan.js';
import { odds } from './memory.js';

export const KINDS = {
  hunter: { walk: 1.85, chase: 3.35, sight: 15, dark: 7, hearMin: 0, horizon: 6, ambushWill: 0.55, step: 'hunter_step', stepLen: 0.72, eye: 'hunter' },
  lurker: { walk: 1.35, chase: 2.95, sight: 13, dark: 6, hearMin: 6, horizon: 9, ambushWill: 0.9, step: 'lurker_step', stepLen: 0.62, eye: 'lurker' },
  // the power plant's Keeper: half-blind behind a gas mask with one dead lens (short sight, a narrow
  // view), but it hears far (noises carry 40% further for it); its dragged pipe scrapes as it walks
  keeper: { walk: 1.6, chase: 3.1, sight: 9, dark: 4.5, hearMin: 0, horizon: 8, ambushWill: 0.75, step: 'keeper_step', stepLen: 0.7, eye: 'keeper', hear: 1.4, cone: 0.85 },
};
export const CREATURE_NAMES = { hunter: 'The Hunter', lurker: 'The Lurker', keeper: 'The Keeper', stalker: 'The Stalker' };

let nextId = 1;
export const HURRY = 1.45;

export class Creature {
  constructor(kind, cell, level, opts = {}) {
    this.id = opts.id ?? nextId++;
    this.kind = kind;
    this.k = KINDS[kind];
    this.pace = opts.pace ?? 1;
    this.cell = cell;
    const c = level.center(cell);
    this.x = c.x; this.z = c.z; this.f = c.f; this.y = c.f * FLOOR_H;
    this.yaw = 0;
    this.state = 'dormant';
    this.path = []; this.goal = -1;
    this.timer = 0; this.hold = 0;
    this.lastSeen = null; this.lastHeard = null;
    this.plan = null; this.planCooldown = 0;
    this.stepAcc = 0; this.breathT = 0;
    this.climb = null; this.pause = 0; this.pauseReason = '';
    this.retreatCooldown = 0; this.spotted = false;
    this.checking = null; this.checked = new Set();
    this.reason = 'asleep';
    this.awake = false;
    this.leadT = -99;
    this.home = cell;
    this.forcedDoors = new Set();
  }

  get speed() {
    // hurrying to an intercept is faster than a patrol, slower than a chase
    const base = this.state === 'chase' ? this.k.chase : (this.state === 'ambush' || this.state === 'stakeout') && !this.settled ? this.k.walk * HURRY : this.k.walk;
    return base * this.pace;
  }

  wake(sim, why = 'the key was taken') {
    if (this.awake) return;
    this.awake = true;
    this.state = 'patrol';
    this.reason = why;
    sim.emitSound('monster_wake', this, { caption: `${this.name} wakes with a roar`, volume: 1 });
  }
  get name() { return CREATURE_NAMES[this.kind] ?? 'The Hunter'; }

  setPath(sim, goal, opts = {}) {
    if (goal < 0) return false;
    if (goal === this.cell) { this.path = []; this.goal = goal; return true; }
    const path = astar(sim.level, this.cell, goal, { agent: { kind: 'creature' }, maxExpand: 9000, ...opts });
    if (!path) return false;
    this.path = path.slice(1); this.goal = goal;
    return true;
  }

  // ---------------- perception ----------------
  canSee(sim) {
    const p = sim.player;
    if (p.hidden || p.invisT > 0 || p.climb || this.climb) return false;
    if (p.f !== this.f) return false;
    const dx = p.x - this.x, dz = p.z - this.z;
    const d = Math.hypot(dx, dz);
    const lit = sim.lightAtPlayer();
    let range = lit ? this.k.sight : this.k.dark;
    if (p.sneaking) range *= 0.75;
    if (sim.powerDark) range *= 0.85;
    if (d > range) return false;
    if (d > 1.8) {
      const ang = Math.atan2(-dx, -dz);
      let diff = Math.abs(((ang - this.yaw + Math.PI * 3) % (Math.PI * 2)) - Math.PI);
      if (diff > (this.k.cone ?? 1.25)) return false;
    }
    return sim.level.sight(this.x, this.z, p.x, p.z, p.f);
  }

  hear(sim, noises) {
    let best = null;
    for (const n of noises) {
      if (n.imitation) continue;            // an imitation makes no AI lure event (CAM-002)
      if (n.by === this.id) continue;
      const hearK = this.k.hear ?? 1;   // the Keeper hears further
      const d = soundDistance(sim.level, n.cell, this.cell, n.radius * hearK);
      if (!Number.isFinite(d)) continue;
      const strength = n.strength - d * 0.5 / hearK;
      if (strength < this.k.hearMin && (this.state === 'ambush' || this.state === 'stakeout')) continue;
      if (!best || strength > best.strength) best = { ...n, d, strength };
    }
    return best;
  }

  // ---------------- update ----------------
  update(dt, sim) {
    if (this.climb) { this.updateClimb(dt, sim); return; }
    if (this.pause > 0) { this.pause -= dt; if (this.pause <= 0) this.pauseReason = ''; return; }
    this.retreatCooldown -= dt; this.planCooldown -= dt;
    if (!this.awake) { this.breathe(dt, sim, 5.5); return; }

    const sees = this.canSee(sim);
    const heard = this.hear(sim, sim.freshNoises);
    if (sees) {
      const was = this.lastSeen;
      this.lastSeen = { cell: sim.player.cell, t: sim.t, x: sim.player.x, z: sim.player.z };
      if (!this.spotted && sim.t - (was?.t ?? -99) > 4) {
        sim.onSpotted(this);
      }
      this.spotted = true;
      const dist = Math.hypot(sim.player.x - this.x, sim.player.z - this.z);
      // Stalker: back away from a distant sighting, hold, then resume (AI-002)
      if (sim.stalker && dist > 5.5 && this.retreatCooldown <= 0 && this.state !== 'chase' && this.state !== 'retreat') {
        this.startRetreat(sim); return;
      }
      if (this.state === 'ambush' || this.state === 'stakeout') {
        // strong close-range evidence interrupts the ambush (AI-005)
        if (dist < 7) this.interrupt(sim, 'saw the explorer close by');
        else { this.face(sim.player.x, sim.player.z); this.breathe(dt, sim, 3); return; }
      }
      if (this.state !== 'retreat') this.enter(sim, 'chase', 'sees the explorer');
    } else if (this.spotted && this.state === 'chase' && sim.t - (this.lastSeen?.t ?? 0) > 0.6) {
      this.spotted = false;
      this.enter(sim, 'search', 'lost sight, searching the last known place');
    }
    if (heard && this.state !== 'chase' && this.state !== 'retreat') this.onHeard(sim, heard);

    switch (this.state) {
      case 'chase': this.doChase(dt, sim); break;
      case 'investigate': this.doInvestigate(dt, sim); break;
      case 'search': this.doSearch(dt, sim); break;
      case 'check': this.doCheck(dt, sim); break;
      case 'ambush': case 'stakeout': this.doAmbush(dt, sim); break;
      case 'area': this.doArea(dt, sim); break;
      case 'retreat': this.doRetreat(dt, sim); break;
      default: this.doPatrol(dt, sim);
    }
    this.considerHides(dt, sim);
    this.considerPlan(sim);
  }

  enter(sim, state, reason) {
    if (this.state === state && this.reason === reason) return;
    const prev = this.state;
    this.state = state; this.reason = reason; this.timer = 0;
    if (state !== 'ambush' && state !== 'stakeout') this.plan = state === 'chase' ? null : this.plan;
    sim.onCreatureState(this, prev, state, reason);
  }

  interrupt(sim, why) {
    this.plan = null; this.hold = 0;
    this.enter(sim, 'chase', why);
  }

  onHeard(sim, n) {
    if (this.state === 'ambush' || this.state === 'stakeout') {
      // only strong close evidence breaks the commitment; the Lurker ignores weak lures
      if (n.d <= 4 && n.strength >= 6) this.interrupt(sim, 'heard the explorer right beside it');
      else if (n.kind === 'vault' || n.kind === 'relay') this.interrupt(sim, 'a loud crash released its commitment');
      return;
    }
    if (this.kind === 'lurker' && n.strength < this.k.hearMin && this.state !== 'patrol') return;
    if (sim.t - this.leadT < 0.8 && this.lastHeard && this.lastHeard.strength > n.strength) return;
    this.lastHeard = { cell: n.cell, t: sim.t, strength: n.strength, kind: n.kind };
    this.leadT = sim.t;
    if (this.setPath(sim, n.cell)) {
      this.enter(sim, 'investigate', `heard ${n.label ?? n.kind}`);
      sim.onHeard(this, n);
    }
  }

  // ---------------- behaviours ----------------
  doPatrol(dt, sim) {
    if (!this.path.length) {
      const rng = sim.rng('ai:' + this.id);
      let goal = -1;
      const hot = sim.hotspots;
      if (hot.length && rng.chance(0.55)) goal = hot[rng.int(Math.min(hot.length, 6))][0];
      if (goal < 0 || !sim.level.walkable(goal, { kind: 'creature' })) goal = rng.pick(sim.patrolCells);
      this.setPath(sim, goal);
      this.reason = 'patrols';
    }
    this.move(dt, sim);
  }

  doChase(dt, sim) {
    this.timer += dt;
    const target = this.lastSeen?.cell ?? sim.player.cell;
    if (this.goal !== target || (this.timer % 0.3) < dt) this.setPath(sim, target);
    if (!this.path.length && this.lastSeen) {
      // in the last known cell: move straight at the explorer if visible
      this.face(sim.player.x, sim.player.z);
      if (this.canSee(sim)) this.stepToward(dt, sim.player.x, sim.player.z, sim);
    }
    this.move(dt, sim);
  }

  doInvestigate(dt, sim) {
    if (this.path.length) { this.move(dt, sim); return; }
    this.timer += dt;
    this.yaw += dt * 1.6;
    if (this.timer > 2.5) this.enter(sim, 'search', 'found nothing at the sound, searching');
  }

  doSearch(dt, sim) {
    this.timer += dt;
    if (!this.path.length) {
      const rng = sim.rng('ai:' + this.id);
      const origin = this.lastSeen?.cell ?? this.lastHeard?.cell ?? this.cell;
      // familiar hiding spots first (AI-004)
      const hide = sim.pickHideToCheck(this, origin);
      if (hide && !this.checked.has(hide.index)) {
        if (this.setPath(sim, hide.entrance)) { this.checking = hide; this.enter(sim, 'check', 'checks a familiar hiding spot'); return; }
      }
      const near = sim.cellsNear(origin, 5);
      if (near.length) this.setPath(sim, rng.pick(near));
    }
    this.move(dt, sim);
    if (this.timer > 14) { this.checked.clear(); this.enter(sim, 'patrol', 'gave up the search'); }
  }

  doCheck(dt, sim) {
    if (this.path.length) { this.move(dt, sim); return; }
    const hide = this.checking;
    if (!hide) { this.enter(sim, 'search', 'searching'); return; }
    if (this.timer === 0) {
      const c = sim.level.center(hide.id);
      this.face(c.x, c.z);
      sim.onHideCheckStart(this, hide);
    }
    this.timer += dt;
    if (this.timer >= 1.5) {
      this.checked.add(hide.index);
      const found = sim.resolveHideCheck(this, hide);
      this.checking = null;
      if (!found) this.enter(sim, 'search', 'the spot was empty');
    }
  }

  considerHides(dt, sim) {
    // passing an occupied hiding place: pass, investigate it, or later catch after a warning
    const p = sim.player;
    if (!p.hidden || this.state === 'check' || this.state === 'chase') return;
    const hide = p.hidden;
    if (this.cell !== hide.entrance) return;
    if (this.checked.has(hide.index)) return;
    this.checked.add(hide.index);
    const chance = sim.hideSuspicion(this, hide);
    if (sim.rng('hide:' + this.id).chance(chance)) {
      this.checking = hide; this.path = [];
      this.enter(sim, 'check', 'something about this spot');
    }
  }

  considerPlan(sim) {
    if (this.planCooldown > 0) return;
    if (!['patrol', 'search', 'investigate', 'area'].includes(this.state)) return;
    this.planCooldown = 3.5;
    sim.considerPlan(this);
  }

  startAmbush(sim, plan, state = 'ambush') {
    this.plan = plan;
    this.path = (plan.path ?? []).slice(1);
    this.goal = plan.spot;
    this.hold = plan.hold;
    this.settled = false;
    this.enter(sim, state, plan.reason);
  }

  doAmbush(dt, sim) {
    if (this.path.length) {
      this.move(dt, sim);
      // an intercept's hold runs from the start (it is timed against the explorer); a stakeout's from arrival
      if (this.state === 'ambush') this.hold -= dt; else this.travel = (this.travel ?? 0) + dt;
      if (this.hold < -PLAN.holdMax || this.travel > 45) { this.travel = 0; this.endAmbush(sim, 'took too long'); }
      return;
    }
    this.travel = 0;
    if (!this.settled) { this.settled = true; sim.onAmbushSettled(this); }
    this.hold -= dt;
    // face back toward the turn the explorer will come round
    if (this.plan?.turn >= 0) { const c = sim.level.center(this.plan.turn); this.face(c.x, c.z); }
    this.breathe(dt, sim, 2.4);
    if (this.hold <= 0) this.endAmbush(sim, 'the explorer did not come');
  }
  endAmbush(sim, why) {
    sim.onAmbushEnd(this, why);
    this.plan = null; this.settled = false;
    this.enter(sim, 'patrol', why);
    this.planCooldown = 2.5;
  }

  doArea(dt, sim) {
    if (this.path.length) { this.move(dt, sim); return; }
    this.timer += dt;
    this.breathe(dt, sim, 3.5);
    if (this.timer > (this.areaCommit ?? PLAN.areaCommit)) this.enter(sim, 'patrol', 'moves on');
  }

  startRetreat(sim) {
    const away = sim.retreatCell(this);
    this.retreatCooldown = 22;
    if (away < 0 || !this.setPath(sim, away)) { this.enter(sim, 'chase', 'sees the explorer'); return; }
    this.enter(sim, 'retreat', 'backs away into the dark');
    this.retreatHold = 2.4 + sim.rng('ai:' + this.id).next() * 1.5;
    sim.emitSound('stalker_retreat', this, { caption: `${this.name} backs away, footsteps receding` });
  }
  doRetreat(dt, sim) {
    if (this.path.length) { this.moveBackward(dt, sim); return; }
    this.timer += dt;
    this.breathe(dt, sim, 2);
    if (this.timer > this.retreatHold) {
      // resume the hunt or attempt an intercept
      if (!sim.considerPlan(this, true)) {
        if (this.lastSeen) { this.setPath(sim, this.lastSeen.cell); this.enter(sim, 'search', 'resumes the hunt'); }
        else this.enter(sim, 'patrol', 'resumes the hunt');
      }
    }
  }

  breathe(dt, sim, every) {
    this.breathT -= dt;
    if (this.breathT <= 0) {
      this.breathT = every * (0.8 + Math.random() * 0.4);
      const settled = this.state === 'ambush' || this.state === 'stakeout' || this.state === 'area';
      sim.emitSound(settled ? 'monster_ambush_breath' : 'monster_breath', this, { caption: settled ? `${this.name} breathing, waiting` : null, volume: 0.7 });
    }
  }

  face(x, z) { this.yaw = Math.atan2(-(x - this.x), -(z - this.z)); }

  // ---------------- movement ----------------
  stepToward(dt, tx, tz, sim) {
    const dx = tx - this.x, dz = tz - this.z, d = Math.hypot(dx, dz);
    if (d < 0.05) return;
    const s = Math.min(d, this.speed * dt);
    this.x += dx / d * s; this.z += dz / d * s;
    this.track(sim, s);
  }

  move(dt, sim, backward = false) {
    let budget = this.speed * dt;
    while (budget > 0 && this.path.length) {
      const next = this.path[0];
      const lvl = sim.level;
      if (!lvl.walkable(next, { kind: 'creature' })) { this.path = []; break; }
      const [nx, ny, nf] = lvl.xyf(next);
      if (nf !== this.f) { this.startClimb(sim, next); return; }
      // doors, wedges and gate traps on the way
      if (sim.blockedFor(this, next)) return;
      const tx = nx + 0.5, tz = ny + 0.5;
      const dx = tx - this.x, dz = tz - this.z, d = Math.hypot(dx, dz);
      if (!backward && d > 0.01) this.yaw = Math.atan2(-dx, -dz);
      const slow = lvl.type[next] === T.WATER ? 0.8 : 1;
      if (d <= budget * slow) {
        this.x = tx; this.z = tz; budget -= d / slow;
        this.track(sim, d);
        this.path.shift();
        this.setCell(sim, next);
      } else {
        this.x += dx / d * budget * slow; this.z += dz / d * budget * slow;
        this.track(sim, budget * slow);
        budget = 0;
      }
    }
  }
  moveBackward(dt, sim) {
    const yaw = this.yaw; this.move(dt, sim, true); this.yaw = yaw;
  }
  setCell(sim, cell) {
    if (cell === this.cell) return;
    const prev = this.cell;
    this.cell = cell;
    sim.onCreatureCell(this, prev, cell);
  }
  track(sim, dist) {
    this.stepAcc += dist;
    if (this.stepAcc >= this.k.stepLen) {
      this.stepAcc = 0;
      sim.creatureStep(this);
    }
  }
  startClimb(sim, to) {
    const link = (sim.level.links.get(this.cell) ?? []).find(l => l.to === to);
    const time = (link?.kind === 'ladder' ? 3.2 : 2.6) / this.pace;
    this.climb = { from: this.cell, to, t: 0, time, kind: link?.kind ?? 'stair', fromF: this.f };
    sim.emitSound(link?.kind === 'ladder' ? 'climb_ladder' : 'climb_tower', this, { caption: `${this.name} climbing ${to > this.cell ? 'up' : 'down'}`, volume: 0.8 });
  }
  updateClimb(dt, sim) {
    const c = this.climb;
    c.t += dt;
    const [, , tf] = sim.level.xyf(c.to);
    const k = Math.min(1, c.t / c.time);
    this.y = (c.fromF + (tf - c.fromF) * k) * FLOOR_H;
    if (k >= 1) {
      this.climb = null;
      this.f = tf; this.y = tf * FLOOR_H;
      const ctr = sim.level.center(c.to);
      this.x = ctr.x; this.z = ctr.z;
      this.path.shift();
      this.setCell(sim, c.to);
    }
  }

  snapshot() {
    return { id: this.id, kind: this.kind, x: this.x, z: this.z, f: this.f, y: this.y, yaw: this.yaw, state: this.state, goal: this.goal, reason: this.reason, awake: this.awake };
  }
}

export { relativeLabel, odds };
