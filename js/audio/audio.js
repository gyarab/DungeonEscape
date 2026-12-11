// Web Audio mixer (UX-004, SND-001, BFL-008). Plays the owner's approved recordings from
// sounds/<id>/ by checklist ID, and a lightweight synthesized placeholder for any ID that has
// no approved recording yet, so a newly approved sound plays without code changes.
// Positional cues keep distance falloff and stereo pan; sounds from another floor are muffled.

const ALIASES = { claw_scratch: ['claw_scratch', 'locker_check'], tower_bell: ['tower_bell_deeper', 'tower_bell'], pickup_bronze_key: ['pickup_key'], monster_step_water: ['monster_step_water', 'step_water'] };
const MAP_BEDS = { dungeon: null, service: 'ambience_service_off', cistern: 'ambience_cistern', tower: 'ambience_tower', foundry: 'ambience_service_on' };
const THEME_BEDS = { 'castle-cellar': 'ambience_cellar', 'underground-shrine': 'ambience_cave', dungeon: 'ambience_dungeon', catacombs: 'ambience_dungeon', 'sacrificial-hall': 'ambience_dungeon', 'ritual-cave': 'ambience_cave', 'castle-crypt': 'ambience_cellar', 'ashen-catacombs': 'ambience_cave' };

// Mixer channels (UX-004): every cue goes to one, each with its own level under the master volume.
export const CHANNELS = [
  ['creatures', 'Creatures'], ['steps', 'Your footsteps'], ['effects', 'World effects'],
  ['ambience', 'Ambience'], ['music', 'Music'], ['ui', 'Interface'],
];
export const DEFAULT_MIX = Object.fromEntries(CHANNELS.map(([k]) => [k, 1]));
// a cue for each channel, played when its slider is let go
export const CHANNEL_SAMPLES = { creatures: 'monster_growl', steps: 'step_walk_stone', effects: 'door_wood', ambience: null, music: null, ui: 'ui_select' };
export function channelFor(id, opts = {}) {
  if (opts.source === 'ui' || /^(ui_|achievement)/.test(id)) return 'ui';
  if (opts.source === 'creature' || /^(hunter|lurker|keeper|monster|stalker)_|^(capture|claw_scratch|imitation_decoy)$/.test(id)) return 'creatures';
  if (opts.source === 'player' && /^(step_|stamina_breath)/.test(id)) return 'steps';
  return 'effects';
}
const LOOP_CHANNELS = { menu_loop: 'music', danger_loop: 'music' };

export class Audio {
  constructor() {
    this.ctx = null; this.library = { sounds: {} };
    this.buffers = new Map(); this.loading = new Map();
    this.lastVariant = new Map();
    this.volume = 0.8;
    this.mix = { ...DEFAULT_MIX };
    this.loops = new Map();
    this.listener = { x: 0, z: 0, f: 0, yaw: 0 };
  }
  // must be called from a user gesture
  async unlock() {
    if (!this.ctx) {
      const AC = globalThis.AudioContext || globalThis.webkitAudioContext;
      if (!AC) return;
      this.ctx = new AC();
      this.master = this.ctx.createGain(); this.master.gain.value = this.volume; this.master.connect(this.ctx.destination);
      this.channels = {};
      for (const [k] of CHANNELS) { const g = this.ctx.createGain(); g.gain.value = this.mix[k] ?? 1; g.connect(this.master); this.channels[k] = g; }
      this.sfx = this.channels.effects;
      this.beds = this.ctx.createGain(); this.beds.gain.value = 0.55; this.beds.connect(this.channels.ambience);
      try { const r = await fetch('sounds/library.json', { cache: 'no-cache' }); if (r.ok) this.library = await r.json(); } catch { /* synth only */ }
    }
    if (this.ctx.state === 'suspended') await this.ctx.resume().catch(() => {});
  }
  setVolume(v) { this.volume = v; if (this.master) this.master.gain.value = v; }
  setMix(mix = {}) {
    this.mix = { ...DEFAULT_MIX, ...mix };
    if (this.channels) for (const [k, g] of Object.entries(this.channels)) g.gain.setTargetAtTime(this.mix[k] ?? 1, this.ctx.currentTime, 0.03);
  }
  has(id) { return Boolean(this.library.sounds?.[id]); }
  resolve(id) {
    for (const cand of ALIASES[id] ?? [id]) if (this.has(cand)) return cand;
    return null;
  }
  async buffer(id, file) {
    const key = id + '/' + file;
    if (this.buffers.has(key)) return this.buffers.get(key);
    if (!this.loading.has(key)) {
      const v = this.library.sounds[id].version;
      this.loading.set(key, fetch(`sounds/${id}/${file}?v=${v}`).then(r => r.arrayBuffer()).then(b => this.ctx.decodeAudioData(b)).then(buf => { this.buffers.set(key, buf); return buf; }).catch(() => null));
    }
    return this.loading.get(key);
  }
  preload(ids) { if (!this.ctx) return; for (const id of ids) { const r = this.resolve(id); if (r) for (const f of this.library.sounds[r].files) this.buffer(r, f); } }

  // Positional routing: gain by distance, pan by direction, low-pass across floors
  route(opts) {
    const ctx = this.ctx;
    const gain = ctx.createGain(), pan = ctx.createStereoPanner ? ctx.createStereoPanner() : null, lp = ctx.createBiquadFilter();
    lp.type = 'lowpass'; lp.frequency.value = 18000;
    let g = opts.volume ?? 1;
    if (opts.x != null && opts.source !== 'player' && opts.source !== 'ui') {
      const L = this.listener;
      const dx = opts.x - L.x, dz = opts.z - L.z, d = Math.hypot(dx, dz);
      const floors = Math.abs((opts.f ?? 0) - L.f);
      g *= 1 / (1 + Math.pow(d / 3.2, 1.6));
      if (floors) { g *= 0.55; lp.frequency.value = (opts.f ?? 0) < L.f ? 650 : 1400; }   // below: heavily muffled
      if (pan) {
        // listener faces -z rotated by yaw; right vector = (cos yaw, -sin yaw)
        const rx = Math.cos(L.yaw), rz = -Math.sin(L.yaw);
        pan.pan.value = d > 0.2 ? Math.max(-1, Math.min(1, (dx * rx + dz * rz) / d)) : 0;
      }
    }
    gain.gain.value = g;
    gain.connect(lp); if (pan) { lp.connect(pan); pan.connect(opts.bus ?? this.sfx); } else lp.connect(opts.bus ?? this.sfx);
    return gain;
  }

  play(id, opts = {}) {
    if (!this.ctx || this.ctx.state !== 'running') return;
    const real = this.resolve(id) ?? (opts.fallback ? this.resolve(opts.fallback) : null);
    const out = this.route({ ...opts, bus: opts.bus ?? this.channels?.[channelFor(id, opts)] });
    if (!real) { synth(this.ctx, id, out, opts); return; }
    const entry = this.library.sounds[real];
    const files = entry.files;
    // a different variation on each repeat
    let i = Math.floor(Math.random() * files.length);
    if (files.length > 1 && i === this.lastVariant.get(real)) i = (i + 1) % files.length;
    this.lastVariant.set(real, i);
    this.buffer(real, files[i]).then(buf => {
      if (!buf) { synth(this.ctx, id, out, opts); return; }
      const src = this.ctx.createBufferSource();
      src.buffer = buf;
      if (entry.kind === 'steps' || id.includes('step')) src.playbackRate.value = 0.94 + Math.random() * 0.12;
      if (opts.rate) src.playbackRate.value *= opts.rate;
      src.connect(out); src.start();
    });
  }

  // Loops: level bed, danger, lantern flame, pump
  loop(name, id, level, opts = {}) {
    if (!this.ctx) return;
    let l = this.loops.get(name);
    if (!l || l.id !== id) {
      if (l) this.stopLoop(name);
      const gain = this.ctx.createGain(); gain.gain.value = 0;
      const ch = LOOP_CHANNELS[id] ?? (name === 'bed' ? null : 'effects');
      gain.connect(opts.bus ?? (ch ? this.channels[ch] : this.beds));
      l = { id, gain, src: null };
      this.loops.set(name, l);
      const real = id ? this.resolve(id) : null;
      if (real) {
        this.buffer(real, this.library.sounds[real].files[0]).then(buf => {
          if (!buf || this.loops.get(name) !== l) return;
          const src = this.ctx.createBufferSource(); src.buffer = buf; src.loop = true; src.connect(gain); src.start(); l.src = src;
        });
      } else if (id) {
        l.src = synthLoop(this.ctx, id, gain);
      }
    }
    l.gain.gain.setTargetAtTime(level, this.ctx.currentTime, 0.25);
  }
  stopLoop(name) {
    const l = this.loops.get(name);
    if (!l) return;
    try { l.src?.stop(); } catch { /* not started */ }
    l.gain.disconnect();
    this.loops.delete(name);
  }
  stopAll() { for (const k of [...this.loops.keys()]) this.stopLoop(k); }

  bedFor(level) {
    const m = level.meta.map;
    if (m === 'service' && level.meta.lightsOn) return 'ambience_service_on';
    return MAP_BEDS[m] ?? THEME_BEDS[level.meta.themes?.[0]] ?? 'ambience_dungeon';
  }
}

// ---------- synthesized placeholders ----------
function noiseBuffer(ctx, seconds) {
  const b = ctx.createBuffer(1, Math.max(1, ctx.sampleRate * seconds | 0), ctx.sampleRate);
  const d = b.getChannelData(0);
  for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  return b;
}
function env(ctx, node, out, a, d, peak = 1) {
  const g = ctx.createGain(), t = ctx.currentTime;
  g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(peak, t + a); g.gain.exponentialRampToValueAtTime(0.0008, t + a + d);
  node.connect(g); g.connect(out);
  return t + a + d + 0.05;
}
function burst(ctx, out, { freq = 800, q = 1, a = 0.005, d = 0.12, peak = 0.6, type = 'bandpass', rate = 1 }) {
  const src = ctx.createBufferSource(); src.buffer = noiseBuffer(ctx, a + d + 0.1); src.playbackRate.value = rate;
  const f = ctx.createBiquadFilter(); f.type = type; f.frequency.value = freq; f.Q.value = q;
  src.connect(f); const end = env(ctx, f, out, a, d, peak); src.start(); src.stop(end);
}
function tone(ctx, out, { freq = 440, to = null, a = 0.01, d = 0.3, peak = 0.3, type = 'sine', delay = 0 }) {
  const o = ctx.createOscillator(); o.type = type; o.frequency.value = freq;
  const t = ctx.currentTime + delay;
  if (to) o.frequency.exponentialRampToValueAtTime(to, t + a + d);
  const g = ctx.createGain(); g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(peak, t + a); g.gain.exponentialRampToValueAtTime(0.0008, t + a + d);
  o.connect(g); g.connect(out); o.start(t); o.stop(t + a + d + 0.05);
}
export function synth(ctx, id, out, opts = {}) {
  const r = Math.random;
  // the Keeper (power plant): a rubber boot, the dragged pipe grinding on the floor, a respirator
  if (id === 'keeper_step') { burst(ctx, out, { freq: 220, q: 1, d: 0.12, peak: 0.6 }); burst(ctx, out, { freq: 1900 + r() * 500, q: 4, a: 0.02, d: 0.32, peak: 0.28 }); return; }
  if (id === 'keeper_alert') { burst(ctx, out, { freq: 1400, q: 0.8, a: 0.12, d: 0.6, peak: 0.45, type: 'lowpass' }); setTimeout(() => burst(ctx, out, { freq: 2600, q: 6, d: 0.06, peak: 0.35 }), 500); return; }
  if (id === 'keeper_intercept') { burst(ctx, out, { freq: 1700, q: 3, a: 0.1, d: 1.1, peak: 0.32 }); return; }
  if (id.includes('step')) {
    const heavy = id.startsWith('hunter') || id.startsWith('monster') ? 1 : 0, lurk = id.startsWith('lurker');
    const water = id.includes('water'), steel = id.includes('steel');
    burst(ctx, out, { freq: water ? 1200 : steel ? 2400 : heavy ? 180 : lurk ? 260 : 500 + r() * 200, q: steel ? 6 : 1.2, d: water ? 0.25 : lurk ? 0.22 : 0.09, peak: id.includes('sneak') ? 0.25 : 0.7 });
    if (heavy) tone(ctx, out, { freq: 70, to: 40, d: 0.15, peak: 0.4 });
    return;
  }
  if (id.endsWith('_alert')) {   // hearing cue: Hunter a sharp snort, Lurker a long wet click
    if (id.startsWith('hunter')) { burst(ctx, out, { freq: 900, q: 2, d: 0.18, peak: 0.6 }); tone(ctx, out, { freq: 160, to: 90, d: 0.35, peak: 0.3, type: 'sawtooth' }); }
    else { for (let i = 0; i < 3; i++) setTimeout(() => burst(ctx, out, { freq: 3200, q: 8, d: 0.05, peak: 0.5 }), i * 90); }
    return;
  }
  if (id.endsWith('_intercept')) {   // moving to cut you off: a rising growl / a dragging scrape
    if (id.startsWith('hunter')) tone(ctx, out, { freq: 70, to: 120, a: 0.1, d: 0.7, peak: 0.35, type: 'sawtooth' });
    else burst(ctx, out, { freq: 400, q: 0.7, a: 0.2, d: 0.9, peak: 0.35, type: 'lowpass' });
    return;
  }
  if (id.includes('breath')) { burst(ctx, out, { freq: 500, q: 0.6, a: 0.35, d: 0.8, peak: 0.35, type: 'lowpass' }); return; }
  if (id === 'imitation_decoy') { for (let i = 0; i < 4; i++) setTimeout(() => burst(ctx, out, { freq: 4200, q: 10, d: 0.03, peak: 0.6 }), i * (i === 2 ? 210 : 120)); return; }
  if (id === 'false_latch') { burst(ctx, out, { freq: 1800, q: 3, d: 0.15, peak: 0.6 }); setTimeout(() => burst(ctx, out, { freq: 1500, q: 3, d: 0.2, peak: 0.5 }), 260); return; }
  if (id.includes('bell')) { for (const f of [196, 392, 523]) tone(ctx, out, { freq: f, d: 3.5, peak: 0.25 }); return; }
  if (id.includes('crank') || id.includes('lift')) { burst(ctx, out, { freq: 300, q: 4, d: 0.2, peak: 0.5 }); return; }
  if (id.includes('impact') || id.includes('collapse') || id.includes('drop') || id.includes('crash') || id.includes('vault') || id.includes('relay')) {
    burst(ctx, out, { freq: 200, q: 0.5, a: 0.005, d: 1.2, peak: 0.9, type: 'lowpass' }); tone(ctx, out, { freq: 55, to: 30, d: 0.8, peak: 0.5 }); return;
  }
  if (id.includes('metal') || id.includes('rattle') || id.includes('check')) { for (let i = 0; i < 5; i++) setTimeout(() => burst(ctx, out, { freq: 2500 + r() * 1500, q: 9, d: 0.06, peak: 0.45 }), i * 70); return; }
  if (id.startsWith('ui_') || id === 'achievement') { tone(ctx, out, { freq: id === 'ui_error' ? 180 : 660, d: 0.12, peak: 0.15, type: 'triangle' }); return; }
  if (id.includes('intercom')) { tone(ctx, out, { freq: 900, d: 0.4, peak: 0.25, type: 'square' }); return; }
  burst(ctx, out, { freq: 900, q: 1, d: 0.15, peak: 0.4 });
}
function synthLoop(ctx, id, out) {
  const src = ctx.createBufferSource(); src.buffer = noiseBuffer(ctx, 2); src.loop = true;
  const f = ctx.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = id.includes('danger') ? 220 : id.includes('burn') ? 900 : id.includes('pump') ? 160 : 300;
  const g = ctx.createGain(); g.gain.value = id.includes('danger') ? 0.6 : 0.25;
  src.connect(f); f.connect(g); g.connect(out); src.start();
  return src;
}
