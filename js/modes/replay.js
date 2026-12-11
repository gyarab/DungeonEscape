// Map replay (REP-002) and the 3D hunt clip with the Monster's Mind (FND-006, REP-007, REP-008).
import * as THREE from '../../vendor/three.module.js';
import { registerMode, modes } from '../modes.js';
import { drawFloor } from '../ui/mapdraw.js';
import { FLOOR_H } from '../core/grid.js';

const NAMES = { hunter: 'The Hunter', lurker: 'The Lurker', keeper: 'The Keeper', stalker: 'The Stalker' };
const COLORS = { hunter: 0xe03a20, lurker: 0xa050e0, keeper: 0x9ad040 };
const LABELS = { hunter: ['Hunter', '#ff9a80'], lurker: ['Lurker', '#d0a0ff'], keeper: ['Keeper', '#c8f080'] };
const EVENT_TEXT = {
  noise: e => `Noise: ${e.noise}`, key: () => 'Key taken', hide: () => 'Hid', check: e => `${NAMES[e.creature] ?? 'A creature'} checks a hiding place${e.occupied ? ' — occupied!' : ''}`,
  spotted: e => `${NAMES[e.creature]} spots the explorer`, heard: e => `${NAMES[e.creature]} hears ${e.noise}`, capture: e => `${NAMES[e.creature]} catches the explorer`,
  ambushHold: e => `${NAMES[e.creature]} settles into an ambush`, gate: () => 'Gate trap drops', collapse: () => 'Collapse', climb: e => `Explorer climbs the ${e.link}`,
  stone: () => 'Stone lands', item: e => `Uses ${e.item}`,
};
const fmt = s => { const m = Math.floor(Math.max(0, s) / 60), r = Math.max(0, s) - m * 60; return `${m}:${r.toFixed(1).padStart(4, '0')}`; };

// the frame at or just before t
function frameAt(frames, t) {
  let lo = 0, hi = frames.length - 1;
  while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (frames[mid].t <= t) lo = mid; else hi = mid - 1; }
  return frames[lo];
}
function lerpFrame(frames, t) {
  const a = frameAt(frames, t), i = frames.indexOf(a), b = frames[i + 1];
  if (!b || b.t === a.t) return a;
  const k = Math.min(1, (t - a.t) / (b.t - a.t));
  const L = (u, v) => u + (v - u) * k;
  return {
    t, p: a.p[2] === b.p[2] ? [L(a.p[0], b.p[0]), L(a.p[1], b.p[1]), a.p[2], a.p[3], a.p[4]] : a.p,
    c: a.c.map((c, j) => (b.c[j] && b.c[j][2] === c[2] ? [L(c[0], b.c[j][0]), L(c[1], b.c[j][1]), ...c.slice(2)] : c)),
  };
}
const decisionAt = (decisions, t, win = 4) => [...decisions].reverse().find(d => d.t <= t && t - d.t <= win);

function mindText(d) {
  if (!d) return [];
  const lines = [`${NAMES[d.creature] ?? 'Creature'}: ${d.reason}`];
  if (!d.forecastAvailable) lines.push('No player route forecast for this decision: not enough location evidence.');
  else if (d.probs?.length) lines.push((d.target >= 0 && d.kind === 'ambush' ? 'Odds at the fork before the ambush: ' : 'Your next move, as it predicted: ') + d.probs.map(o => `${o.label} ${Math.round(o.p * 100)}%`).join(' · '));
  return lines;
}

// ---------------- 2D map replay ----------------
registerMode('replay', (app, res, sim, opts = {}) => {
  const { el } = app.ui;
  const lvl = sim.level;
  let frames = res.replay.frames, events = res.replay.events;
  let decisions = res.decisions ?? [];
  const jump = opts.jump === 'ambush' && res.firstAmbush;
  if (jump) { frames = res.firstAmbush.frames?.length ? res.firstAmbush.frames : frames; decisions = [res.firstAmbush]; }
  if (!frames.length) { app.toast('Nothing recorded to replay'); return; }
  const t0 = frames[0].t, t1 = frames[frames.length - 1].t;
  const canvases = [], ctxs = [];
  for (let f = 0; f < lvl.floors; f++) { const c = el('canvas', { width: 480, height: 480 }); canvases.push(el('figure', {}, c, el('figcaption', {}, lvl.floorNames[f] ?? `Floor ${f + 1}`))); ctxs.push(c.getContext('2d')); }
  const scrub = el('input', { type: 'range', class: 'scrub', min: 0, max: 1000, value: jump ? 1000 : 0 });
  const time = el('span', {}), info = el('div', { class: 'note', style: 'min-height:3.6em' });
  let playing = !jump, t = jump ? t1 : t0, last = performance.now(), raf = 0;
  const playBtn = el('button', { onclick: () => { playing = !playing; if (t >= t1) t = t0; playBtn.textContent = playing ? 'Pause' : 'Play'; } }, playing ? 'Pause' : 'Play');
  scrub.addEventListener('input', () => { playing = false; playBtn.textContent = 'Play'; t = t0 + (t1 - t0) * scrub.value / 1000; });
  const draw = () => {
    const fr = lerpFrame(frames, t);
    const d = decisionAt(decisions, t, jump ? 1e9 : 5);
    const recent = events.filter(e => e.t <= t && t - e.t < 2.5 && EVENT_TEXT[e.kind] && (e.kind !== 'noise' || e.weight));
    for (let f = 0; f < lvl.floors; f++) {
      const g = drawFloor(ctxs[f], lvl, f, {
        player: { x: fr.p[0], z: fr.p[1], f: fr.p[2], yaw: fr.p[3] }, creatures: fr.c.map(c => ({ x: c[0], z: c[1], f: c[2], kind: c[7], awake: c[6], goal: c[5] })), creatureGoals: true,
        route: res.trail?.slice(-400), forecast: d?.trail, target: d?.target >= 0 ? d.target : null,
        checks: events.filter(e => e.kind === 'check' && e.t <= t).map(e => ({ cell: e.cell, occupied: e.occupied })),
      });
      // ripples for meaningful sounds and events on this floor
      const ctx = ctxs[f];
      for (const e of recent) {
        if (e.f !== f || e.x == null) continue;
        const age = (t - e.t) / 2.5;
        ctx.strokeStyle = e.kind === 'capture' ? `rgba(255,40,30,${1 - age})` : `rgba(255,220,140,${1 - age})`;
        ctx.lineWidth = 2; ctx.beginPath();
        ctx.arc(g.ox + e.x * g.s, g.oy + e.z * g.s, g.s * (0.5 + age * (e.radius ? Math.min(e.radius, 8) : 2)), 0, 7); ctx.stroke();
      }
    }
    time.textContent = `${fmt(t - t0)} / ${fmt(t1 - t0)}`;
    info.replaceChildren(...[...mindText(d), ...recent.map(e => EVENT_TEXT[e.kind](e))].slice(0, 5).map(x => el('div', {}, x)));
    scrub.value = Math.round(1000 * (t - t0) / Math.max(0.01, t1 - t0));
  };
  const loop = now => {
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    if (playing) { t = Math.min(t1, t + dt); if (t >= t1) { playing = false; playBtn.textContent = 'Play'; } }
    draw();
    if (document.body.contains(scrub)) raf = requestAnimationFrame(loop);
  };
  app.screen(
    el('h2', {}, jump ? 'First ambush decision' : res.outcome === 'capture' ? 'Map replay: the last 20 seconds' : 'Map replay'),
    el('p', { class: 'note' }, 'Blue: you and your route. Red/purple: creatures with dashed lines to where they were heading. Orange dashes: the route the creature predicted. Crosshair: its chosen ambush spot.'),
    el('div', { class: 'row' }, playBtn, time, el('button', { onclick: () => { cancelAnimationFrame(raf); app.report.show(res, sim, app.run); } }, 'Back to results')),
    scrub, info, el('div', { class: 'maps' }, ...canvases),
  );
  raf = requestAnimationFrame(loop);
});

// ---------------- 3D hunt clip ----------------
const PANEL_W = 640, PANEL_H = 480;
class ClipRenderer {
  constructor(world, level) {
    this.world = world; this.level = level;
    this.camera = new THREE.PerspectiveCamera(42, PANEL_W / PANEL_H, 0.5, 120);
    this.resize(PANEL_W);
    this.markers = new THREE.Group();
    world.scene.add(this.markers);
    const mk = (color, r) => { const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, 0.12, 20), new THREE.MeshBasicMaterial({ color, fog: false })); const ring = new THREE.Mesh(new THREE.RingGeometry(r * 1.3, r * 1.6, 24).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color, fog: false, side: THREE.DoubleSide })); m.add(ring); return m; };
    this.player = mk(0x60c0ff, 0.32);
    this.creatures = [];
    this.target3 = new THREE.Mesh(new THREE.RingGeometry(0.35, 0.5, 4).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xff3020, fog: false, side: THREE.DoubleSide }));
    this.markers.add(this.player, this.target3);
    this.mk = mk;
    this.saved = { fog: world.scene.fog, ceilings: [] };
    world.root?.traverse(o => { if (o.userData?.ceiling) { this.saved.ceilings.push(o); o.visible = false; } });
    world.scene.fog = null;
    this.light = new THREE.Group();
    this.light.add(new THREE.AmbientLight(0xfff0e0, 4.5));
    this.saved.exposure = world.renderer.toneMappingExposure;
    world.renderer.toneMappingExposure = 2.3;
    const sun = new THREE.DirectionalLight(0xffffff, 4); sun.position.set(0.3, 1, 0.5); this.light.add(sun, sun.target);
    world.scene.add(this.light);
  }
  resize(w) {
    if (this.pw === w) return;
    this.target?.dispose();
    this.pw = Math.round(w);
    this.target = new THREE.WebGLRenderTarget(this.pw, PANEL_H, { samples: 0 });
    this.pixels = new Uint8Array(this.pw * PANEL_H * 4);
    this.camera.aspect = this.pw / PANEL_H; this.camera.updateProjectionMatrix();
  }
  // render one floor panel fitted around the given points and read back its finished pixels
  panel(f, pts, img) {
    const w = this.world, L = this.level, PW = this.pw, aspect = PW / PANEL_H;
    w.floors.forEach((g, i) => { g.visible = i === f; });
    w.creatureViews?.forEach(cv => { if (cv) cv.group.visible = cv.group.userData.f === f; });
    this.markers.children.forEach(m => { m.visible = m.userData.on !== false && m.userData.f === f; });
    let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
    for (const p of pts) { minX = Math.min(minX, p.x); maxX = Math.max(maxX, p.x); minZ = Math.min(minZ, p.z); maxZ = Math.max(maxZ, p.z); }
    if (!pts.length) { minX = 0; maxX = L.w; minZ = 0; maxZ = L.h; }
    const cx = (minX + maxX) / 2, cz = (minZ + maxZ) / 2;
    const spanX = Math.max(10, (maxX - minX) + 6), spanZ = Math.max(10, (maxZ - minZ) + 6);
    const tan = Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2));
    const h = Math.max(spanZ / 2 / tan, spanX / 2 / tan / aspect) + 1;
    const y = f * FLOOR_H;
    this.camera.position.set(cx, y + h, cz + h * 0.12);
    this.camera.lookAt(cx, y, cz);
    this.camera.updateMatrixWorld();
    const r = w.renderer;
    r.setRenderTarget(this.target);
    r.render(w.scene, this.camera);
    r.readRenderTargetPixels(this.target, 0, 0, PW, PANEL_H, this.pixels);
    r.setRenderTarget(null);
    // flip rows into the ImageData
    const row = PW * 4;
    for (let yy = 0; yy < PANEL_H; yy++) img.data.set(this.pixels.subarray((PANEL_H - 1 - yy) * row, (PANEL_H - yy) * row), yy * row);
    return img;
  }
  project(x, y, z) {
    const v = new THREE.Vector3(x, y, z).project(this.camera);
    return [(v.x + 1) / 2 * this.pw, (1 - v.y) / 2 * PANEL_H, v.z < 1];
  }
  dispose() {
    const w = this.world;
    w.scene.remove(this.markers); w.scene.remove(this.light); this.light.traverse(o => o.dispose?.());
    w.scene.fog = this.saved.fog; w.renderer.toneMappingExposure = this.saved.exposure;
    for (const o of this.saved.ceilings) o.visible = true;
    this.target.dispose();
    this.markers.traverse(o => { o.geometry?.dispose(); o.material?.dispose(); });
  }
}

registerMode('clip', (app, res, sim, cfg) => {
  const { el } = app.ui;
  const clip = res.clip;
  if (!clip?.frames?.length || !app.world.root) { app.toast('No clip recorded'); return; }
  const lvl = sim.level, frames = clip.frames;
  const t0 = frames[0].t, t1 = frames[frames.length - 1].t, dur = Math.max(0.1, t1 - t0);
  const speed = Math.max(1, dur / 45);
  const decisions = [...(res.firstDecision && !res.decisions.includes(res.firstDecision) ? [res.firstDecision] : []), ...(res.decisions ?? [])].filter(d => d.t >= t0 - 0.5);
  const canvas = el('canvas', { width: PANEL_W, height: PANEL_H + 120 });
  const ctx = canvas.getContext('2d');
  const panelCanvas = document.createElement('canvas'); panelCanvas.height = PANEL_H;
  const pctx = panelCanvas.getContext('2d');
  const imgs = {};
  const cr3 = new ClipRenderer(app.world, lvl);
  let mind = true, playing = true, t = t0, last = performance.now(), raf = 0, ended = false, stopAt = null;
  const scrub = el('input', { type: 'range', class: 'scrub', min: 0, max: 1000, value: 0 });
  const playBtn = el('button', { onclick: () => { playing = !playing; if (t >= t1) { t = t0; ended = false; } playBtn.textContent = playing ? 'Pause' : 'Play'; } }, 'Pause');
  const mindBtn = el('button', { onclick: () => { mind = !mind; mindBtn.textContent = `Monster's Mind: ${mind ? 'on' : 'off'}`; } }, "Monster's Mind: on");
  const decBtns = decisions.slice(0, 12).map((d, i) => el('button', { onclick: () => { t = Math.max(t0, d.t); playing = false; playBtn.textContent = 'Play'; stopAt = d; } }, `${fmt(d.t - t0)} ${d.creature} ${d.kind}${i === 0 && d === res.firstDecision ? ' (first)' : ''}`));
  scrub.addEventListener('input', () => { playing = false; playBtn.textContent = 'Play'; t = t0 + dur * scrub.value / 1000; ended = false; stopAt = null; });
  const C = sim.creatures.map(c => { const m = cr3.mk(COLORS[c.kind] ?? 0xe03a20, 0.36); cr3.markers.add(m); return m; });
  app.world.creatureViews?.forEach((cv, i) => { if (cv) cv.group.userData.f = 0; });

  const drawFrame = () => {
    const fr = lerpFrame(frames, t);
    const d = mind ? (stopAt ?? decisionAt(decisions, t, 3 * speed)) : null;
    // place creature views and markers
    const P = { x: fr.p[0], z: fr.p[1], f: fr.p[2] };
    cr3.player.position.set(P.x, P.f * FLOOR_H + 0.1, P.z); cr3.player.userData.f = P.f;
    const awake = [];
    fr.c.forEach((c, i) => {
      const cv = app.world.creatureViews?.[i];
      if (cv) { cv.group.position.set(c[0], c[2] * FLOOR_H, c[1]); cv.group.rotation.y = c[3]; cv.group.userData.f = c[2]; }
      C[i].position.set(c[0], c[2] * FLOOR_H + 0.1, c[1]); C[i].userData.f = c[2]; C[i].userData.on = Boolean(c[6]);
      if (c[6]) awake.push({ x: c[0], z: c[1], f: c[2], kind: c[7], state: c[4], goal: c[5], i });
    });
    if (d && d.target >= 0) { const tc = lvl.center(d.target); cr3.target3.position.set(tc.x, tc.f * FLOOR_H + 0.08, tc.z); cr3.target3.userData.f = tc.f; cr3.target3.userData.on = true; } else cr3.target3.userData.on = false;
    // floors to show: the explorer's and each awake creature's, side by side
    const floors = [...new Set([P.f, ...awake.map(a => a.f)])].sort();
    const n = floors.length, pw = PANEL_W / n;
    ctx.fillStyle = '#000'; ctx.fillRect(0, 0, canvas.width, canvas.height);
    floors.forEach((f, k) => {
      const pts = [P, ...awake].filter(a => a.f === f);
      if (d && d.target >= 0 && lvl.xyf(d.target)[2] === f) { const tc = lvl.center(d.target); pts.push({ x: tc.x, z: tc.z }); }
      cr3.resize(pw);
      if (panelCanvas.width !== cr3.pw) panelCanvas.width = cr3.pw;
      const img = (imgs[cr3.pw] ??= pctx.createImageData(cr3.pw, PANEL_H));
      cr3.panel(f, pts, img);
      pctx.putImageData(img, 0, 0);
      // markers labels and decision overlay, drawn after the pixel copy
      pctx.font = 'bold 16px Georgia'; pctx.textAlign = 'center';
      const label = (x, z, text, color) => { const [sx, sy, vis] = cr3.project(x, f * FLOOR_H + 1.6, z); if (!vis) return; pctx.fillStyle = 'rgba(0,0,0,.65)'; const w = pctx.measureText(text).width + 10; pctx.fillRect(sx - w / 2, sy - 18, w, 22); pctx.fillStyle = color; pctx.fillText(text, sx, sy - 2); };
      // the explorer's route so far, and the creature's predicted route when the Mind is on
      const poly = (pts2, color, dash) => {
        pctx.strokeStyle = color; pctx.lineWidth = 3; pctx.setLineDash(dash ?? []); pctx.beginPath();
        let started = false;
        for (const q of pts2) { const [sx, sy] = cr3.project(q.x, f * FLOOR_H + 0.15, q.z); if (!started) { pctx.moveTo(sx, sy); started = true; } else pctx.lineTo(sx, sy); }
        pctx.stroke(); pctx.setLineDash([]);
      };
      poly(frames.filter(q => q.t <= t && q.p[2] === f).map(q => ({ x: q.p[0], z: q.p[1] })), 'rgba(110,190,255,.85)');
      if (d?.trail?.length) poly(d.trail.filter(c => lvl.xyf(c)[2] === f).map(c => lvl.center(c)), 'rgba(255,130,60,.9)', [8, 6]);
      if (P.f === f) label(P.x, P.z, 'Explorer', '#9ad8ff');
      for (const a of awake) if (a.f === f) label(a.x, a.z, ...(LABELS[a.kind] ?? LABELS.hunter));
      if (d && d.target >= 0 && lvl.xyf(d.target)[2] === f) { const tc = lvl.center(d.target); label(tc.x, tc.z, 'destination', '#ffb090'); }
      pctx.textAlign = 'left';
      // copy the finished panel onto the clip canvas, fitted into its slot
      ctx.drawImage(panelCanvas, k * pw, 0, pw, PANEL_H);
      if (k) { ctx.fillStyle = '#000'; ctx.fillRect(k * pw - 1, 0, 2, PANEL_H); }
      ctx.fillStyle = 'rgba(0,0,0,.7)'; ctx.fillRect(k * pw, 0, pw, 24);
      ctx.fillStyle = '#e8dcc4'; ctx.font = '15px Georgia'; ctx.fillText(lvl.floorNames[f] ?? `Floor ${f + 1}`, k * pw + 8, 17);
    });
    // footer: time, speed, decision text (kept clear of the panels)
    ctx.fillStyle = '#0b0907'; ctx.fillRect(0, PANEL_H, canvas.width, 120);
    ctx.fillStyle = '#e8dcc4'; ctx.font = '15px Georgia';
    ctx.fillText(`${fmt(t - t0)} / ${fmt(dur)}   ×${speed.toFixed(1)}${clip.kind === 'moment' ? '   (the key was never taken: the most significant moment)' : ''}`, 10, PANEL_H + 22);
    const lines = d ? mindText(d) : mind ? ['Monster\'s Mind: no decision at this moment'] : [];
    ctx.font = '17px Georgia';
    lines.slice(0, 3).forEach((l, i) => wrap(ctx, l, 10, PANEL_H + 48 + i * 24, canvas.width - 20));
    if (ended) {
      ctx.fillStyle = 'rgba(0,0,0,.78)'; ctx.fillRect(0, 0, canvas.width, PANEL_H);
      ctx.fillStyle = '#e8dcc4'; ctx.textAlign = 'center'; ctx.font = '34px Georgia';
      ctx.fillText(res.outcome === 'escape' ? 'Escaped' : 'Caught', canvas.width / 2, PANEL_H / 2 - 10);
      ctx.font = '18px Georgia'; ctx.fillText(`${fmt(res.time)} · ${lvl.meta.def?.name ?? 'Dungeon'} · attempt ${res.runIndex + 1}`, canvas.width / 2, PANEL_H / 2 + 24);
      ctx.textAlign = 'left';
    }
    scrub.value = Math.round(1000 * (t - t0) / dur);
  };
  const loop = now => {
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    if (playing && !ended) { t = Math.min(t1, t + dt * speed); stopAt = null; if (t >= t1) ended = true; }
    drawFrame();
    if (document.body.contains(canvas)) raf = requestAnimationFrame(loop); else cleanup();
  };
  let cleaned = false;
  const cleanup = () => { if (cleaned) return; cleaned = true; cancelAnimationFrame(raf); cr3.dispose(); app.world.floors.forEach(g => { g.visible = true; }); };
  const canRecord = typeof MediaRecorder !== 'undefined' && canvas.captureStream;
  const exportBtn = canRecord ? el('button', { onclick: () => exportVideo() }, 'Export video', el('small', {}, 'The whole clip, recorded locally')) : el('span', { class: 'note' }, 'Video export is not supported in this browser; live playback still works.');
  const exportVideo = () => {
    const types = ['video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm', 'video/mp4'];
    const type = types.find(x => MediaRecorder.isTypeSupported?.(x));
    if (!type) { app.toast('No supported video format'); return; }
    const rec = new MediaRecorder(canvas.captureStream(30), { mimeType: type, videoBitsPerSecond: 4e6 });
    const chunks = [];
    rec.ondataavailable = e => e.data.size && chunks.push(e.data);
    rec.onstop = () => { const blob = new Blob(chunks, { type }); download(blob, `hunt-clip.${type.includes('mp4') ? 'mp4' : 'webm'}`); exportBtn.disabled = false; };
    t = t0; ended = false; playing = true; stopAt = null; playBtn.textContent = 'Pause'; exportBtn.disabled = true;
    rec.start();
    const watch = setInterval(() => { if (ended) { clearInterval(watch); setTimeout(() => rec.stop(), 1500); } }, 100);
    app.toast('Recording the clip…');
  };
  const extra = [];
  if (res.challengeCode) extra.push(el('button', { onclick: () => download(new Blob([res.challengeCode], { type: 'text/plain' }), 'challenge-code.txt') }, 'Download challenge code'));
  app.screen(
    el('h2', {}, '3D hunt clip'),
    el('div', { class: 'row' }, playBtn, mindBtn, exportBtn, ...extra, el('button', { onclick: () => { cleanup(); app.report.show(res, sim, cfg); } }, 'Back to results')),
    el('div', { class: 'clip' }, canvas), scrub,
    decBtns.length ? el('div', { class: 'row' }, el('span', { class: 'note' }, 'Pause at a decision:'), ...decBtns) : el('p', { class: 'note' }, 'No creature decisions were recorded in this clip.'),
  );
  raf = requestAnimationFrame(loop);
});

function wrap(ctx, text, x, y, w) {
  const words = text.split(' '); let line = '';
  for (const word of words) { const t2 = line ? line + ' ' + word : word; if (ctx.measureText(t2).width > w && line) { ctx.fillText(line, x, y); line = word; y += 20; } else line = t2; }
  ctx.fillText(line, x, y);
}
export function download(blob, name) {
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name;
  document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);
}
