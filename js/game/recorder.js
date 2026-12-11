// Run recording (AI-003, REP-002, REP-008, FND-006, AI-005).
// Keeps the trail for learning, a bounded 20 s capture replay, the whole escape leg (thinned,
// never truncated at the start), and a bounded decision history with the first strategic
// decision preserved separately.

export const REPLAY_SECONDS = 20;
export const ESCAPE_FRAME_CAP = 1500;
export const DECISION_CAP = 120;

export class Recorder {
  constructor() {
    this.trail = [];            // [{cell, t}] every cell entry, timestamped
    this.transitions = [];      // directed transitions [{from, to, t}]
    this.hides = [];            // hiding spot indices used
    this.hideLog = [];          // [{index, t}]
    this.regions = {};          // region -> seconds
    this.ring = [];             // recent frames for the capture replay
    this.ringEvents = [];
    this.escape = null;         // {frames, interval, events, start}
    this.decisions = [];        // bounded history
    this.firstDecision = null;  // first strategic decision, kept even after the history rolls
    this.firstAmbush = null;    // snapshot for the "jump to first ambush" button (REP-002)
    this.significant = null;    // most significant moment when the key was never taken
    this.frameT = 0;
    this.events = [];           // all meaningful events (bounded)
  }
  enter(cell, t) {
    const last = this.trail[this.trail.length - 1];
    if (last && last.cell === cell) return;
    if (last) this.transitions.push({ from: last.cell, to: cell, t });
    this.trail.push({ cell, t });
  }
  region(name, dt) { if (name) this.regions[name] = (this.regions[name] ?? 0) + dt; }
  hide(index, t) { this.hides.push(index); this.hideLog.push({ index, t }); }

  frame(t, frame) {
    this.ring.push(frame);
    while (this.ring.length && this.ring[0].t < t - REPLAY_SECONDS) this.ring.shift();
    if (this.escape) {
      const e = this.escape;
      if (t - e.lastT >= e.interval - 1e-6) {
        e.frames.push(frame); e.lastT = t;
        if (e.frames.length > ESCAPE_FRAME_CAP) {
          // thin the frame rate over the whole leg; never drop the start
          e.frames = e.frames.filter((_, i) => i % 2 === 0);
          e.interval *= 2;
        }
      }
    }
  }
  event(t, ev) {
    const e = { t, ...ev };
    this.ringEvents.push(e);
    while (this.ringEvents.length && this.ringEvents[0].t < t - REPLAY_SECONDS) this.ringEvents.shift();
    this.events.push(e);
    if (this.events.length > 600) this.events.splice(0, this.events.length - 600);
    if (this.escape) { this.escape.events.push(e); if (this.escape.events.length > 800) this.escape.events.splice(1, 1); }
    if (ev.weight && (!this.significant || ev.weight >= this.significant.weight)) this.significant = { t, weight: ev.weight, kind: ev.kind };
  }
  startEscape(t, frame) {
    this.escape = { start: t, frames: frame ? [frame] : [], interval: 0.1, lastT: t, events: [] };
  }
  decision(d) {
    this.decisions.push(d);
    if (this.decisions.length > DECISION_CAP) this.decisions.shift();
    if (!this.firstDecision && d.strategic) this.firstDecision = d;
    if (!this.firstAmbush && (d.kind === 'ambush' || d.kind === 'stakeout')) {
      this.firstAmbush = { ...d, frames: this.ring.slice(-30) };
    }
  }
  // Clip window: the whole escape leg, or a short window around the most significant moment
  clip(endT) {
    if (this.escape && this.escape.frames.length > 1) {
      return { frames: this.escape.frames, events: this.escape.events, start: this.escape.start, end: endT, kind: 'escape' };
    }
    const center = this.significant?.t ?? endT;
    const frames = this.ring.filter(f => Math.abs(f.t - center) <= 10);
    return { frames: frames.length > 1 ? frames : this.ring, events: this.ringEvents, start: frames[0]?.t ?? 0, end: endT, kind: 'moment' };
  }
}
