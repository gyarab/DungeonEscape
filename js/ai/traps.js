// Habit traps and imitated gear (CAM-001, CAM-002). Each trap comes from a recurring habit,
// has a tell the player can notice and an alternate route, holds for a finite time, and loses
// weight when the player changes behaviour (trainTraps).
import { astar } from '../core/pathfind.js';

export const TRAP = { lockerMin: 2.2, doubleBackMin: 0.35, hold: 18, imitationEvery: [32, 55], imitationRange: 14 };

const weight = (model, kind) => model.traps?.[kind] ?? 1;

export function considerTraps(sim, cr) {
  const m = sim.startModel, L = sim.level, p = sim.player;
  if ((m.runs ?? 0) < 2 || cr.trapDone || sim.creatures.some(o => o !== cr && o.trap)) return false;
  // a familiar locker: wait outside it instead of checking it
  const hideEntries = Object.entries(m.hides ?? {}).sort((a, b) => b[1] - a[1]);
  if (hideEntries.length && hideEntries[0][1] * weight(m, 'locker') >= TRAP.lockerMin && !p.hidden) {
    const hide = L.hides[+hideEntries[0][0]];
    const near = hide && Math.abs(L.xyf(hide.entrance)[0] - L.xyf(p.cell)[0]) + Math.abs(L.xyf(hide.entrance)[1] - L.xyf(p.cell)[1]) <= 10 && L.xyf(hide.entrance)[2] === p.f;
    if (near && start(sim, cr, 'locker', hide.entrance, 'waits outside your usual hiding place')) return true;
  }
  // a player who doubles back: watch the return route behind them
  if (sim.keyTaken && (m.habits?.doubleBack ?? 0) * weight(m, 'return') >= TRAP.doubleBackMin) {
    const trail = sim.rec.trail.filter(s => s.t >= sim.keyTime).map(s => s.cell);
    const back = trail[Math.max(0, trail.length - 8)];
    if (back != null && back !== p.cell && start(sim, cr, 'return', back, 'watches the way back: you often double back')) return true;
  }
  return false;
}

function start(sim, cr, kind, spot, reason) {
  const path = astar(sim.level, cr.cell, spot, { agent: { kind: 'creature' } });
  if (!path || path.length < 2) return false;
  cr.trapDone = true; cr.trap = kind;
  const p = sim.player;
  const decision = { t: sim.t, creature: cr.kind, creatureId: cr.id, kind: 'stakeout', trap: kind, strategic: true, target: spot, reason, probs: [], trail: [], forecastAvailable: false, player: { x: p.x, z: p.z, f: p.f, cell: p.cell }, at: { x: cr.x, z: cr.z, f: cr.f, cell: cr.cell }, fork: null, runIndex: sim.options.runIndex };
  cr.startAmbush(sim, { spot, path, hold: TRAP.hold, reason, turn: -1, from: -1 }, 'stakeout');
  sim.rec.decision(decision); sim.emit({ type: 'decision', decision });
  (sim.flags.traps ??= []).push({ kind, creature: cr.kind, t: sim.t, spot, caught: false });
  return true;
}

// tells: breathing near the familiar locker, claw scratches on the return route
export function trapTells(sim, dt) {
  for (const cr of sim.creatures) {
    if (!cr.trap || cr.state !== 'stakeout' || !cr.settled) continue;
    cr.tellT = (cr.tellT ?? 0) - dt;
    if (cr.tellT > 0) continue;
    cr.tellT = 5;
    const d = Math.abs(cr.x - sim.player.x) + Math.abs(cr.z - sim.player.z);
    if (cr.f !== sim.player.f || d > 12) continue;
    if (cr.trap === 'locker') sim.emitSound('monster_ambush_breath', cr, { caption: 'Slow breathing beside your usual hiding place' });
    if (cr.trap === 'return') sim.emitSound('claw_scratch', cr, { caption: 'Claws scrape stone behind you, on the way you came' });
  }
  for (const cr of sim.creatures) if (cr.trap && cr.state !== 'stakeout' && cr.state !== 'ambush' && cr.state !== 'chase') cr.trap = null;
}

// imitated gear: plays from the creature's position with an audible flaw, no AI lure event
export function imitations(sim, dt) {
  const h = sim.startModel.habits ?? {};
  const decoy = h.decoyUse ?? 0, wedge = h.wedgeUse ?? 0;
  if ((sim.startModel.runs ?? 0) < 2 || Math.max(decoy, wedge) < 0.25) return;
  const r = sim.rng('imitate');
  for (const cr of sim.creatures) {
    if (!cr.awake || cr.state === 'chase') continue;
    cr.imitateT ??= TRAP.imitationEvery[0] + r.next() * (TRAP.imitationEvery[1] - TRAP.imitationEvery[0]);
    cr.imitateT -= dt;
    if (cr.imitateT > 0) continue;
    cr.imitateT = TRAP.imitationEvery[0] + r.next() * (TRAP.imitationEvery[1] - TRAP.imitationEvery[0]);
    if (cr.f !== sim.player.f || Math.hypot(cr.x - sim.player.x, cr.z - sim.player.z) > TRAP.imitationRange) continue;
    const kind = decoy >= wedge ? 'imitation_decoy' : 'false_latch';
    sim.emitSound(kind, cr, { caption: kind === 'imitation_decoy' ? 'Tick-tick… tick-tick: a decoy, but the rhythm stumbles' : 'A latch clicks — and scrapes a second time' });
    sim.rec.event(sim.t, { kind: 'imitation', sound: kind, creature: cr.kind, x: cr.x, z: cr.z, f: cr.f });
    sim.flags.imitations = (sim.flags.imitations ?? 0) + 1;
  }
}

// changed behaviour reduces a trap's weight; a trap that catches the player keeps it
export function trainTraps(model, traps = [], outcome) {
  if (!traps.length) return;
  model.traps ??= {};
  for (const t of traps) {
    const w = model.traps[t.kind] ?? 1;
    model.traps[t.kind] = t.caught ? Math.min(1.5, w * 1.1) : Math.max(0.2, w * (outcome === 'escape' ? 0.6 : 0.85));
  }
}
