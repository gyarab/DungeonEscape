// A route-following pilot that drives the production simulation with ordinary inputs,
// as a player would: turn toward the next cell, walk, press E at stairs and ladders.
import { astar } from '../js/core/pathfind.js';

export class Pilot {
  constructor(sim) { this.sim = sim; this.route = []; this.i = 0; this.goal = -1; this.sprint = false; this.sneak = false; this.stuck = 0; this.lastCell = -1; }
  go(goal, opts = {}) {
    const s = this.sim;
    const path = opts.route ?? astar(s.level, s.player.cell, goal, { agent: { kind: 'player' }, penalty: opts.penalty, forbid: opts.forbid });
    this.route = path ?? []; this.i = 0; this.goal = goal;
    return Boolean(path);
  }
  get done() { return this.i >= this.route.length - 1 || !this.route.length; }
  input() {
    const s = this.sim, p = s.player, pressed = new Set();
    if (p.climb) return { pressed };
    if (this.done) return { pressed, forward: 0 };
    while (this.i < this.route.length - 1 && this.route[this.i] !== p.cell && this.route[this.i + 1] !== p.cell) {
      // drifted off the route: re-plan to the goal
      if (!this.go(this.goal)) return { pressed };
    }
    if (this.route[this.i + 1] === p.cell) this.i++;
    if (this.done) return { pressed };
    const next = this.route[this.i + 1];
    const [, , nf] = s.level.xyf(next);
    if (nf !== p.f) { pressed.add('interact'); return { pressed, forward: 0 }; }
    const c = s.level.center(next);
    // aim slightly ahead along the route so corners are rounded
    const yaw = Math.atan2(-(c.x - p.x), -(c.z - p.z));
    if (p.cell === this.lastCell) this.stuck += 1; else { this.stuck = 0; this.lastCell = p.cell; }
    return { pressed, yaw, forward: 1, sprint: this.sprint, sneak: this.sneak };
  }
}
