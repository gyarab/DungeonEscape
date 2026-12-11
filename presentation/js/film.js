/* global gsap */
// Dungeon Escape, the film. One GSAP master timeline drives everything: the captions and the
// footage are DOM tweens, and the map is a canvas drawn as a pure function of the timeline's time,
// so any second can be opened directly (?t=42) and scrubbed. Every dungeon, route, creature path
// and number on screen comes from data/film.json, which tools/export-data.mjs writes from the
// real game code. No numbers are typed in here.

const DUR = 228;
const SCENES = [0, 17, 40, 54, 76, 100, 122, 146, 160, 186, 197, 212];
const BONE = '#e8dcc4', GOLD = '#d8a830', BLOOD = '#a2301e', BLOODL = '#cf4630', FLAME = '#f6a93b', STONE = '#7d684f', WOOD = '#a26c33';

const $ = s => document.querySelector(s);
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const seg = (t, a, b) => clamp((t - a) / (b - a));
const lerp = (a, b, u) => a + (b - a) * u;
const eo = gsap.parseEase('power3.out'), eio = gsap.parseEase('power3.inOut');
const pct = v => Math.round(v * 100) + ' %';
const num = n => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ' ');

// ---------------------------------------------------------------- loading: nothing shows until all of it is here
const CLIP_NAMES = ['exit', 'hook', 'key', 'start', 'torch', 'mind', 'montage'];
async function loadClip(name) {
  const blob = await (await fetch(`media/${name}.mp4`)).blob();
  const v = document.createElement('video');
  v.muted = true; v.playsInline = true; v.preload = 'auto'; v.disablePictureInPicture = true;
  v.className = 'clip'; v.id = 'v-' + name; v._s = [];
  $('#clips').append(v);
  await new Promise((ok, no) => {
    v.addEventListener('canplaythrough', ok, { once: true });
    v.addEventListener('error', () => no(new Error('clip ' + name)), { once: true });
    v.src = URL.createObjectURL(blob);
  });
  return v;
}
const [D, clipList] = await Promise.all([
  fetch('data/film.json').then(r => r.json()),
  Promise.all(CLIP_NAMES.map(loadClip)),
  document.fonts.load('600 66px Vollkorn', 'Příšeřě 0123'), document.fonts.load('700 148px Vollkorn', 'Dungeon'),
]);
const V = Object.fromEntries(CLIP_NAMES.map((n, i) => [n, clipList[i]]));

// ---------------------------------------------------------------- the dungeon plan
const L = D.level, W = L.w, H = L.h, C = 44, FW = W * C;
const GEO = { c: C, ox: [74, 74 + FW + 100], oy: 40 };
const at = (f, x, z) => [GEO.ox[f] + x * C, GEO.oy + z * C];           // metres on a floor -> stage pixels
const cellAt = (lv, f, x, y) => (x < 0 || y < 0 || x >= lv.w || y >= lv.h) ? '#' : lv.floors[f][y][x];
const solid = c => c === '#' || c === ' ' || c === 'X';
const idx = (f, x, y) => (f * H + y) * W + x;
const A = D.attempts, R0 = A[0], R1 = A[1];
const P = {
  spawn: at(L.spawn[2], L.spawn[0] + .5, L.spawn[1] + .5), exit: at(L.exit[2], L.exit[0] + .5, L.exit[1] + .5),
  key: at(L.key[2], L.key[0] + .5, L.key[1] + .5), snd: at(D.noise.from[2], D.noise.from[0] + .5, D.noise.from[1] + .5),
  split: at(D.routes.split.cell[2], D.routes.split.cell[0] + .5, D.routes.split.cell[1] + .5),
};

// Torchlight does not pass through rock: a cell is lit only with a clear line to the flame.
function los(f, x0, z0, x1, z1) {
  const n = Math.ceil(Math.hypot(x1 - x0, z1 - z0) / 0.3);
  for (let i = 1; i < n; i++) { const u = i / n; if (solid(cellAt(L, f, Math.floor(lerp(x0, x1, u)), Math.floor(lerp(z0, z1, u))))) return false; }
  return true;
}
// For each run: the moment every cell was first lit by the explorer's torch (what they have seen so far).
function buildSeen(samples) {
  const s = new Float32Array(2 * W * H).fill(1e9);
  for (const [t, px, pz, pf] of samples) {
    const cx = Math.floor(px), cy = Math.floor(pz);
    for (let y = cy - 3; y <= cy + 3; y++) for (let x = cx - 3; x <= cx + 3; x++) {
      if (x < 0 || y < 0 || x >= W || y >= H) continue;
      const i = idx(pf, x, y);
      if (s[i] < 1e9 || Math.hypot(x + .5 - px, y + .5 - pz) > 3.3) continue;
      if (los(pf, px, pz, x + .5, y + .5)) s[i] = t;
    }
  }
  return s;
}
const SEEN = [buildSeen(R0.samples), buildSeen(R1.samples)];

// A run's state at any replay time: explorer and creatures, interpolated between samples.
function state(run, rt) {
  const S = A[run].samples; let lo = 0, hi = S.length - 1;
  rt = clamp(rt, S[0][0], S[hi][0]);
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (S[m][0] <= rt) lo = m; else hi = m; }
  const a = S[lo], b = S[hi], u = b[0] > a[0] ? (rt - a[0]) / (b[0] - a[0]) : 0;
  const mix = (o) => (a[o + 2] === b[o + 2] ? { x: lerp(a[o], b[o], u), z: lerp(a[o + 1], b[o + 1], u), f: a[o + 2] } : { x: a[o], z: a[o + 1], f: a[o + 2] });
  const out = mix(1); out.creatures = [];
  for (let o = 4; o < a.length; o += 4) { const c = mix(o); c.state = a[o + 3]; out.creatures.push(c); }
  return out;
}
// When run 0 walks through the first split on the way back (the turn the creatures learn first).
const SPLIT_T = (() => { const [sx, sy, sf] = D.routes.split.cell; for (const s of R0.samples) if (s[0] > R0.keyTime && s[3] === sf && Math.floor(s[1]) === sx && Math.floor(s[2]) === sy) return s[0]; return R0.keyTime + 2; })();
// A straight "shortcut" from the start towards the ladder: where it first meets rock (for the leaderboard check).
const CHEAT = (() => { const a = [L.spawn[0] + .5, L.spawn[1] + .5], b = [L.ladder[0][0] + .5, L.ladder[0][1] + .5], f = L.spawn[2]; for (let u = 0; u <= 1; u += 0.002) { const x = lerp(a[0], b[0], u), y = lerp(a[1], b[1], u); if (solid(cellAt(L, f, Math.floor(x), Math.floor(y)))) return { f, a, hit: [x, y] }; } return { f, a, hit: b }; })();
const path = cells => cells.map(([x, y, f]) => ({ x: x + .5, z: y + .5, f, i: idx(f, x, y) }));
const CROWD = (() => { const k = path(D.routes.toKey), a = path(D.routes.a), b = path(D.routes.b); return Array.from({ length: 36 }, (_, i) => ({ pts: k.concat(i % 10 < 7 ? a : b), viaA: i % 10 < 7, start: 197.8 + ((i * 7) % 36) / 36 * 4, })); })();
const SPLIT_I = idx(D.routes.split.cell[2], D.routes.split.cell[0], D.routes.split.cell[1]);

// ---------------------------------------------------------------- canvas primitives
const cv = $('#map'), g = cv.getContext('2d', { alpha: false });
let CAM = [960, 540, 1];
const CAM_KEYS = (() => {
  const full = [960, 540, 1], z1 = 1.9, z2 = 2.4, z3 = 2.1;
  const snd = [P.snd[0], P.snd[1] + 110 / z1, z1], spl = [P.split[0] + 70, P.split[1] + 90 / z2, z2];
  const hid = [GEO.ox[1] + 9.5 * C, GEO.oy + 17 * C + 130 / z3, z3];
  return [[0, full], [54.6, full], [57.2, snd], [75.6, snd], [77.6, spl], [99.3, spl], [101.3, full], [168.2, full], [169.6, hid], [176.4, hid], [177.8, full], [DUR, full]];
})();
function setCam(t) {
  let i = 0; while (i < CAM_KEYS.length - 2 && CAM_KEYS[i + 1][0] <= t) i++;
  const [t0, a] = CAM_KEYS[i], [t1, b] = CAM_KEYS[i + 1], u = eio(seg(t, t0, t1));
  CAM = [lerp(a[0], b[0], u), lerp(a[1], b[1], u), lerp(a[2], b[2], u)];
  world();
}
const world = () => g.setTransform(CAM[2], 0, 0, CAM[2], 960 - CAM[0] * CAM[2], 540 - CAM[1] * CAM[2]);
const screen = () => g.setTransform(1, 0, 0, 1, 0, 0);
const scr = (px, py) => [(px - CAM[0]) * CAM[2] + 960, (py - CAM[1]) * CAM[2] + 540];
const hash = (x, y) => { const n = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return n - Math.floor(n); };

// The plan of a level: each open cell is a stone tile whose brightness is whatever light falls on it,
// with a bone line wherever it meets rock. Unlit cells are simply not there.
function drawLevel(lv, geo, bright, tint = STONE) {
  const s = geo.c;
  for (let f = 0; f < Math.min(2, lv.floors.length); f++) for (let y = 0; y < lv.h; y++) for (let x = 0; x < lv.w; x++) {
    const c = lv.floors[f][y][x]; if (solid(c)) continue;
    const b = Math.min(1, bright(f, x, y)); if (b <= 0.012) continue;
    const px = geo.ox[f] + x * s, py = geo.oy + y * s;
    g.globalAlpha = b * (0.86 + 0.14 * hash(x + f * 31, y));
    g.fillStyle = tint; g.fillRect(px, py, s + .6, s + .6);
    const wl = solid(cellAt(lv, f, x - 1, y)), wr = solid(cellAt(lv, f, x + 1, y)), wu = solid(cellAt(lv, f, x, y - 1)), wd = solid(cellAt(lv, f, x, y + 1));
    g.globalAlpha = b;
    if (c === 'D' || c === 'K' || c === 'G') { g.fillStyle = c === 'G' ? BONE : WOOD; if (wl && wr) g.fillRect(px + 2, py + s * .4, s - 4, s * .2); else g.fillRect(px + s * .4, py + 2, s * .2, s - 4); if (c === 'K') { g.fillStyle = GOLD; g.fillRect(px + s * .42, py + s * .42, s * .16, s * .16); } }
    else if (c === 'B') { g.fillStyle = '#000'; g.globalAlpha = b * .5; g.fillRect(px + s * .2, py + s * .2, s * .6, s * .6); }
    else if (c === 'H') { g.fillStyle = WOOD; g.fillRect(px + s * .17, py + s * .25, s * .66, s * .5); g.fillStyle = '#000'; g.globalAlpha = b * .6; g.fillRect(px + s * .485, py + s * .25, s * .03, s * .5); }
    else if (c === 'S' || c === 'L') { g.fillStyle = BONE; g.globalAlpha = b * .8; for (let k = 0; k < 4; k++) g.fillRect(px + s * .2, py + s * (.2 + k * .18), s * .6, s * .06); if (c === 'L') { g.fillRect(px + s * .2, py + s * .16, s * .06, s * .68); g.fillRect(px + s * .74, py + s * .16, s * .06, s * .68); } }
    else if (c === 'E') { g.fillStyle = GOLD; g.globalAlpha = Math.max(b, .5) * .5; g.fillRect(px, py, s, s); }
    g.globalAlpha = Math.min(1, b * 1.1); g.fillStyle = BONE;
    if (wl) g.fillRect(px - 1, py - 1, 2, s + 2); if (wr) g.fillRect(px + s - 1, py - 1, 2, s + 2);
    if (wu) g.fillRect(px - 1, py - 1, s + 2, 2); if (wd) g.fillRect(px - 1, py + s - 1, s + 2, 2);
  }
  g.globalAlpha = 1;
}
function torchCells(tor) {
  const m = new Map(); if (!tor || tor.i <= 0) return m;
  const cx = Math.floor(tor.x), cy = Math.floor(tor.z), R = Math.ceil(tor.r);
  for (let y = cy - R; y <= cy + R; y++) for (let x = cx - R; x <= cx + R; x++) {
    if (solid(cellAt(L, tor.f, x, y))) continue;
    const d = Math.hypot(x + .5 - tor.x, y + .5 - tor.z); if (d >= tor.r || !los(tor.f, tor.x, tor.z, x + .5, y + .5)) continue;
    m.set(idx(tor.f, x, y), tor.i * (1 - d / tor.r) ** 1.15);
  }
  return m;
}
// o: base [floor 0, floor 1], seen + rt + mem (what a run has already lit), torch {x,z,f,r,i}, alpha, tint, mul(f,x,y)
function drawMap(o) {
  const tc = torchCells(o.torch), base = o.base ?? [0, 0], a = o.alpha ?? 1;
  drawLevel(L, GEO, (f, x, y) => {
    const i = idx(f, x, y); let b = base[f];
    if (o.seen && o.seen[i] <= o.rt) b = Math.max(b, o.mem ?? .46);
    if (o.extra) b += o.extra[i] ?? 0;
    b += tc.get(i) ?? 0;
    return b * a * (o.mul ? o.mul(f, x, y) : 1);
  }, o.tint);
}
function flameDot(x, z, f, i = 1, t = 0, r = 150) {
  if (i <= 0) return; const [px, py] = at(f, x, z), rr = r * (0.95 + 0.05 * Math.sin(t * 11) * Math.sin(t * 4.3));
  const gr = g.createRadialGradient(px, py, 0, px, py, rr); gr.addColorStop(0, 'rgba(246,169,59,.36)'); gr.addColorStop(1, 'rgba(246,169,59,0)');
  g.globalCompositeOperation = 'lighter'; g.globalAlpha = i; g.fillStyle = gr; g.fillRect(px - rr, py - rr, rr * 2, rr * 2);
  g.globalCompositeOperation = 'source-over'; g.fillStyle = '#ffdc9a'; g.beginPath(); g.arc(px, py, 7, 0, 7); g.fill(); g.globalAlpha = 1;
}
function creatureDot(x, z, f, a = 1, hot = false, t = 0) {
  if (a <= 0) return; const [px, py] = at(f, x, z);
  g.globalAlpha = a * .45; g.strokeStyle = BLOODL; g.lineWidth = 2.5; g.beginPath(); g.arc(px, py, hot ? 14 + 3 * Math.sin(t * 9) : 13, 0, 7); g.stroke();
  g.globalAlpha = a; g.fillStyle = BLOODL; g.beginPath(); g.arc(px, py, 8, 0, 7); g.fill(); g.globalAlpha = 1;
}
// The path a run (o = 1) or one of its creatures (o = 4, 8, ...) walked between two replay times.
function trail(run, o, a, b, color, alpha, width) {
  if (b <= a || alpha <= 0) return; const S = A[run].samples;
  g.strokeStyle = color; g.globalAlpha = alpha; g.lineWidth = width; g.lineJoin = g.lineCap = 'round'; g.beginPath();
  let pf = -1;
  for (const s of S) { if (s[0] < a) continue; if (s[0] > b) break; const [x, y] = at(s[o + 2], s[o], s[o + 1]); if (s[o + 2] !== pf) { g.moveTo(x, y); pf = s[o + 2]; } else g.lineTo(x, y); }
  const e = state(run, b), q = o === 1 ? e : e.creatures[(o - 4) / 4]; if (q.f === pf) g.lineTo(...at(q.f, q.x, q.z));
  g.stroke(); g.globalAlpha = 1;
}
function keyMark(a) {
  if (a <= 0) return; const [x, y] = P.key; g.globalAlpha = a; g.strokeStyle = GOLD; g.lineWidth = 3.5; g.lineCap = 'round';
  g.beginPath(); g.arc(x - 7, y, 6, 0, 7); g.moveTo(x - 1, y); g.lineTo(x + 14, y); g.moveTo(x + 9, y); g.lineTo(x + 9, y + 6); g.moveTo(x + 14, y); g.lineTo(x + 14, y + 7); g.stroke(); g.globalAlpha = 1;
}
function exitMark(a) {
  if (a <= 0) return; const [x, y] = P.exit; g.globalAlpha = a; g.strokeStyle = GOLD; g.lineWidth = 3;
  g.beginPath(); g.moveTo(x - 10, y + 14); g.lineTo(x - 10, y - 2); g.arc(x, y - 2, 10, Math.PI, 0); g.lineTo(x + 10, y + 14); g.stroke(); g.globalAlpha = 1;
}
// Scratched tally marks, five to a bundle: how the film draws the creatures' memory.
function claws(x, y, n, s, color, alpha, shown = n) {
  g.strokeStyle = color; g.lineCap = 'round'; g.lineWidth = s * .2;
  for (let i = 0; i < n; i++) {
    const k = i % 5, gx = x + Math.floor(i / 5) * s * 3.5, u = clamp(shown - i); if (u <= 0) break;
    g.globalAlpha = alpha; g.beginPath();
    if (k < 4) { const sx = gx + k * s * .62; g.moveTo(sx + s * .2, y - s); g.lineTo(lerp(sx + s * .2, sx - s * .2, u), lerp(y - s, y + s, u)); }
    else { g.moveTo(gx - s * .55, y + s * .5); g.lineTo(lerp(gx - s * .55, gx + s * 2.4, u), lerp(y + s * .5, y - s * .5, u)); }
    g.stroke();
  }
  g.globalAlpha = 1;
}
function text(str, x, y, size, color, alpha = 1, align = 'left', weight = 600) {
  if (alpha <= 0) return; g.globalAlpha = alpha; g.fillStyle = color; g.font = `${weight} ${size}px Vollkorn, Georgia, serif`; g.textAlign = align; g.textBaseline = 'middle'; g.fillText(str, x, y); g.globalAlpha = 1;
}

// ---------------------------------------------------------------- scenes drawn on the canvas
// 17-41: the first run, replayed. The torch reveals the plan; the key, the way back, and who was looking.
function sGame(t) {
  const a = eo(seg(t, 17.2, 18.6)), rt = seg(t, 18, 33.5) * R0.time, p = state(0, rt), rev = seg(t, 36.6, 39.4) * R0.time;
  setCam(t);
  drawMap({ seen: SEEN[0], rt, torch: { ...p, r: 3.5, i: .8 }, alpha: a });
  keyMark(rt < R0.keyTime ? a * .9 : 0); exitMark(a * .9);
  trail(0, 1, 0, rt, FLAME, .5 * a, 3);
  const cs = state(0, rev > 0 ? rev : rt).creatures;
  cs.forEach((c, i) => {
    if (rev > 0) { trail(0, 4 + i * 4, 0, rev, BLOODL, .75, 3); creatureDot(c.x, c.z, c.f, 1, c.state === 'chase', t); }
    else if (c.f === p.f && Math.hypot(c.x - p.x, c.z - p.z) < 3.5) creatureDot(c.x, c.z, c.f, a, false, t);
  });
  flameDot(p.x, p.z, p.f, a, t);
}
// 53-76: how far a footstep carries. A plain circle would pass through rock; the game floods along corridors.
function sSound(t) {
  const [sx, sy, sf] = D.noise.from, x = sx + .5, z = sy + .5;
  setCam(t);
  const b1 = lerp(.3, .5, seg(t, 54.6, 57)), b0 = lerp(.3, .2, seg(t, 54.6, 57));
  drawMap({ seen: SEEN[0], rt: 1e9, base: [b0, b1], torch: { x, z, f: sf, r: 3.5, i: .5 } });
  const [px, py] = at(sf, x, z);
  const cu = eo(seg(t, 60.1, 61.6)), ca = cu * (1 - seg(t, 63.7, 64.5));
  if (ca > 0) { g.globalAlpha = ca * .85; g.strokeStyle = BONE; g.lineWidth = 2.5; g.setLineDash([10, 9]); g.beginPath(); g.arc(px, py, D.noise.sprint.radius * C * cu, 0, 7); g.stroke(); g.setLineDash([]); g.globalAlpha = 1; }
  const flood = (set, t0, t1, speed) => { const fade = 1 - seg(t, t1, t1 + .5); if (t < t0 || fade <= 0) return; for (const [cx, cy, cf, d] of set.cells) { const u = seg(t - t0 - d / set.radius * speed, 0, .25); if (u <= 0) continue; const [qx, qy] = at(cf, cx, cy); g.globalAlpha = u * fade * lerp(.75, .22, d / set.radius); g.fillStyle = FLAME; g.fillRect(qx + 3, qy + 3, C - 6, C - 6); } g.globalAlpha = 1; };
  flood(D.noise.sprint, 64.5, 70.2, 2.2); flood(D.noise.sneak, 70.9, 75.3, .4);
  flameDot(x, z, sf, 1, t, 110);
}
// 76-100: the creatures tally which way the explorer turns at a junction; the tallies become odds.
function sLearn(t) {
  const PASS = [79, 84, 86.6], S = D.routes.split, sf = S.cell[2];
  setCam(t);
  drawMap({ base: [.2, .5] });
  let done = 0, live = null;
  PASS.forEach(p0 => { if (t >= p0 + 1.6) done++; else if (t >= p0) live = SPLIT_T + lerp(-3.4, 3.4, seg(t, p0, p0 + 1.6)); });
  const since = t - (done ? PASS[done - 1] + 1.6 : 0), mixu = done ? eo(seg(since, 0, .7)) : 1;
  const prev = A[Math.max(0, done - 1)].splitOddsBefore, cur = A[done].splitOddsBefore;
  const [cx, cy] = at(sf, S.cell[0] + .5, S.cell[1] + .5), fade = 1 - seg(t, 99.2, 99.9), labels = [];
  for (const o of cur) {
    const p = lerp(prev.find(q => q.to + '' === o.to + '')?.p ?? o.p, o.p, mixu), [ox, oy] = at(sf, o.to[0] + .5, o.to[1] + .5), dx = (ox - cx) / C, dy = (oy - cy) / C;
    g.globalAlpha = (.25 + .7 * p) * fade * seg(t, 77.4, 78.2); g.strokeStyle = FLAME; g.lineWidth = 2 + p * 15; g.lineCap = 'butt';
    g.beginPath(); g.moveTo(cx + dx * 12, cy + dy * 12); g.lineTo(cx + dx * 52, cy + dy * 52); g.stroke();
    g.fillStyle = FLAME; g.beginPath(); g.moveTo(cx + dx * 66, cy + dy * 66); g.lineTo(cx + dx * 50 - dy * (6 + p * 9), cy + dy * 50 + dx * (6 + p * 9)); g.lineTo(cx + dx * 50 + dy * (6 + p * 9), cy + dy * 50 - dx * (6 + p * 9)); g.fill();
    labels.push([pct(p), ...scr(cx + dx * 96, cy + dy * 96), p]);
    if (o.to + '' === S.a + '') { g.globalAlpha = 1; claws(ox + 40, oy + 30, 3, 13, BONE, fade, done - 1 + (done ? eo(seg(since, 0, .45)) : 0) + (done ? 0 : 0)); }
  }
  g.globalAlpha = 1;
  if (live !== null) { const p = state(0, live); trail(0, 1, live - 2.2, live, FLAME, .6, 3); flameDot(p.x, p.z, p.f, 1, t, 90); }
  screen();
  for (const [s, x, y, p] of labels) text(s, x, y, 38 + p * 34, BONE, fade * seg(t, 77.6, 78.4) * (.7 + .3 * p), 'center');
}
// 100-123: the second run on the same route. With the key taken the creatures set off to cut the way back.
function sAmbush(t) {
  const rt = lerp(20, R1.time, seg(t, 101.8, 113.8)), p = state(1, rt), dead = seg(t, 113.8, 114.5), dim = lerp(1, .3, seg(t, 114.8, 115.8)) * (1 - seg(t, 122, 122.8));
  setCam(t);
  drawMap({ seen: SEEN[1], rt, torch: { ...p, r: 3.5, i: .8 * (1 - dead) }, alpha: dim });
  keyMark(rt < R1.keyTime ? .9 : 0); exitMark(.9 * dim);
  const know = seg(rt, R1.keyTime, R1.keyTime + 1.1);
  if (know > 0) { // the way back the model expects: the route this explorer took before
    const r = D.routes.a, n = Math.floor(r.length * know); g.fillStyle = GOLD;
    for (let i = 1; i < n; i++) { const [x, y] = at(r[i][2], r[i][0] + .5, r[i][1] + .5); g.globalAlpha = .55 * dim; g.beginPath(); g.arc(x, y, 3.2, 0, 7); g.fill(); }
  }
  trail(1, 1, 0, rt, FLAME, .5 * dim, 3);
  p.creatures.forEach((c, i) => trail(1, 4 + i * 4, R1.keyTime, rt, BLOODL, .75 * dim, 3));
  for (const d of R1.decisions) {
    if (rt < d.t || !d.target) continue; const u = eo(seg(rt, d.t, d.t + .9)), [x, y] = at(d.target[2], d.target[0] + .5, d.target[1] + .5);
    g.globalAlpha = u * dim; g.strokeStyle = BLOODL; g.lineWidth = 4; g.lineCap = 'round'; g.beginPath(); g.moveTo(x - 11, y - 11); g.lineTo(x + 11, y + 11); g.moveTo(x + 11, y - 11); g.lineTo(x - 11, y + 11); g.stroke();
  }
  g.globalAlpha = 1;
  p.creatures.forEach(c => creatureDot(c.x, c.z, c.f, dim, c.state === 'chase', t));
  flameDot(p.x, p.z, p.f, (1 - dead) * dim, t);
  if (dead > 0) { const [x, y] = at(p.f, p.x, p.z); g.globalAlpha = (1 - seg(t, 113.8, 115)) * .9; g.strokeStyle = BLOODL; g.lineWidth = 3; g.beginPath(); g.arc(x, y, 14 + 40 * eo(seg(t, 113.8, 115)), 0, 7); g.stroke(); g.globalAlpha = dim; g.fillStyle = BONE; g.beginPath(); g.arc(x, y, 5, 0, 7); g.fill(); g.globalAlpha = 1; }
}
// 122-147: what the bots measure. Odds the creatures gave the turn the bot really took, attempt by attempt.
const HX = i => 330 + i * 157.5, HY = v => 800 - v * 600;
function sProof(t) {
  const hs = D.harness, hA = hs['remembers/route/off'].splitOdds, hB = hs['remembers/switch/off'].splitOdds, hC = hs['cellar/route/on'].splitOdds;
  const a = seg(t, 122.7, 123.5); screen();
  for (let i = 0; i < 9; i++) { g.globalAlpha = a * .5; g.fillStyle = BONE; g.fillRect(HX(i) - 1, 806, 2, 14); text(String(i + 1), HX(i), 848, 32, BONE, a * .6, 'center', 500); }
  text('pokus', HX(0) - 70, 848, 32, BONE, a * .6, 'right', 500);
  g.globalAlpha = a * .22; g.fillStyle = BONE; for (let x = HX(0); x < HX(8); x += 22) g.fillRect(x, HY(.5) - 1, 10, 2);
  text(pct(.5), HX(0) - 70, HY(.5), 32, BONE, a * .45, 'right', 500);
  const line = (v, from, u, color, alpha, w) => { // u = how many segments from `from` are drawn
    if (u <= 0 || alpha <= 0) return; g.globalAlpha = alpha * a; g.strokeStyle = color; g.fillStyle = color; g.lineWidth = w; g.lineJoin = g.lineCap = 'round';
    g.beginPath(); g.moveTo(HX(from), HY(v[from])); const full = Math.floor(u);
    for (let i = 1; i <= full; i++) g.lineTo(HX(from + i), HY(v[from + i]));
    const fr = u - full, hx = fr > 0 ? lerp(HX(from + full), HX(from + full + 1), fr) : HX(from + full), hy = fr > 0 ? lerp(HY(v[from + full]), HY(v[from + full + 1]), fr) : HY(v[from + full]);
    if (fr > 0) g.lineTo(hx, hy); g.stroke();
    for (let i = 0; i <= full; i++) { g.beginPath(); g.arc(HX(from + i), HY(v[from + i]), w + 2, 0, 7); g.fill(); }
    return [hx, hy];
  };
  const late = seg(t, 139.6, 140.2), uA = eio(seg(t, 123.6, 127.2)) * 8;
  line(hA, 0, uA, FLAME, lerp(1, .4, Math.max(seg(t, 129, 129.6), late)), 6);
  text(pct(hA[0]), HX(0) - 26, HY(hA[0]), 44, FLAME, a * seg(t, 123.5, 124) * lerp(1, .5, late), 'right');
  text(pct(hA[8]), HX(8) + 30, HY(hA[8]), 56, FLAME, seg(t, 127.1, 127.5) * lerp(1, .5, Math.max(seg(t, 129, 129.6), late)));
  const uB = eio(seg(t, 129.6, 130.7)) + eio(seg(t, 135, 138)) * 4;
  line(hB, 3, uB, GOLD, lerp(1, .4, late), 6);
  text(pct(hB[4]), HX(4), HY(hB[4]) + 52, 56, GOLD, seg(t, 130.6, 131) * lerp(1, .5, late), 'center');
  text(pct(hB[8]), HX(8) + 30, HY(hB[8]), 56, GOLD, seg(t, 137.9, 138.3) * lerp(1, .5, late));
  line(hC, 0, eio(seg(t, 140.2, 143.4)) * 8, BONE, 1, 6);
  text(pct(hC[8]), HX(5), HY(hC[5]) + 52, 56, BONE, seg(t, 143.3, 143.7), 'center');
}
// 159-168: creatures used to float over the floor. Now the standing foot stays planted while the other swings.
function sGait(t) {
  const a = seg(t, 159.5, 160.3) * (1 - seg(t, 167.9, 168.4)), FY = 760, plant = eio(seg(t, 164.1, 164.6)), hx = lerp(380, 1540, seg(t, 160, 168.4));
  screen();
  g.globalAlpha = a * .55; g.fillStyle = BONE; g.fillRect(240, FY, 1440, 3);
  const TH = 150, SH = 150, STR = 190, lift0 = 46 * (1 - plant), hipY = FY - 268 - lift0 - 6 * Math.sin(hx / STR * Math.PI) * plant;
  const leg = (off, alpha) => {
    const ph = ((hx / (2 * STR) + off) % 1 + 1) % 1; let rel, up = 0;
    if (ph < .6) rel = lerp(.6 * STR, -.6 * STR, ph / .6); else { const u = (ph - .6) / .4, e = u * u * (3 - 2 * u); rel = lerp(-.6 * STR, .6 * STR, e); up = Math.sin(Math.PI * u) * 44; }
    const drift = Math.sin(ph * Math.PI * 2) * 34;                       // floating: the feet only sway under the body
    const fx = hx + lerp(drift, rel, plant), fy = FY - 8 - lift0 - up * plant, d = Math.min(TH + SH - 1, Math.hypot(fx - hx, fy - hipY));
    const ux = (fx - hx) / d, uy = (fy - hipY) / d, h = Math.sqrt(Math.max(0, TH * TH - d * d / 4)), kx = hx + ux * d / 2 + uy * h, ky = hipY + uy * d / 2 - ux * h;
    if (lift0 > 1) { g.globalAlpha = a * .16 * (1 - plant); g.fillStyle = BONE; g.beginPath(); g.ellipse(fx + 18, FY + 2, 44, 5, 0, 0, 7); g.fill(); }
    g.globalAlpha = a * alpha; g.strokeStyle = BLOODL; g.lineWidth = 14; g.lineCap = g.lineJoin = 'round';
    g.beginPath(); g.moveTo(hx, hipY); g.lineTo(kx, ky); g.lineTo(fx, fy); g.lineTo(fx + 44, fy + 2 - up * .25 * plant); g.stroke();
  };
  leg(.5, .5); // far leg, dimmer
  g.globalAlpha = a; g.strokeStyle = BLOODL; g.lineWidth = 16; g.lineCap = 'round'; g.beginPath(); g.moveTo(hx, hipY); g.lineTo(hx + 34, hipY - 170); g.stroke();
  g.fillStyle = BLOODL; g.beginPath(); g.arc(hx + 46, hipY - 206, 26, 0, 7); g.fill();
  leg(0, 1);
  g.globalAlpha = 1;
}
// 168-187: two more fixes on the plan. Wardrobes that plugged corridors now sit in the rock; the
// leaderboard replays every run on the server and a line through rock fails.
function sFixMap(t) {
  const a = seg(t, 168.4, 169.1) * (1 - seg(t, 186, 186.6)), k = seg(t, 176.6, 177.8);
  setCam(t);
  drawMap({ base: [lerp(.22, .3, k), lerp(.5, .3, k)], alpha: a });
  const hides = L.hides.filter(h => h.cell[2] === 1 && h.cell[1] === 16), u = eio(seg(t, 172.4, 173.3)), wa = a * (1 - seg(t, 176.6, 177.4));
  if (wa > 0) {
    for (const h of hides) {
      const [nx, ny] = at(1, h.cell[0], h.cell[1]), [ex, ey] = at(1, h.entrance[0], h.entrance[1]);
      g.globalAlpha = 1; g.fillStyle = '#000'; g.fillRect(nx - 2, ny - 2, C + 4, C + 2);                // the plan's own niche, redrawn below
      g.globalAlpha = wa * .5 * u; g.fillStyle = STONE; g.fillRect(nx, ny, C, C);
      const x = lerp(ex, nx, u), y = lerp(ey, ny, u);
      g.globalAlpha = wa; g.fillStyle = WOOD; g.fillRect(x + C * .14, y + C * .2, C * .72, C * .6); g.fillStyle = '#000'; g.globalAlpha = wa * .6; g.fillRect(x + C * .485, y + C * .2, C * .03, C * .6);
      g.globalAlpha = wa * .8; g.strokeStyle = BONE; g.lineWidth = 1.5; g.strokeRect(x + C * .14, y + C * .2, C * .72, C * .6);
    }
    const stop = hides.reduce((m, h) => Math.min(m, h.entrance[0]), 99) - .55;
    const wx = t < 173.4 ? lerp(1.5, stop, eo(seg(t, 169.8, 171.6))) : lerp(stop, 15.5, eio(seg(t, 173.5, 176.2)));
    const [x0, y0] = at(1, 1.5, 17.5), [x1] = at(1, wx, 17.5);
    g.globalAlpha = wa * .7; g.strokeStyle = BLOODL; g.lineWidth = 3; g.lineCap = 'round'; g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y0); g.stroke(); g.globalAlpha = 1;
    creatureDot(wx, 17.5, 1, wa, false, t);
  }
  if (t > 177.6) {
    const rt = seg(t, 178.2, 180.6) * R0.time, cheat = eo(seg(t, 181.9, 182.9)), legit = lerp(.85, .35, seg(t, 181.6, 182.2));
    trail(0, 1, 0, rt, FLAME, legit * a, 3); keyMark(a * .9); exitMark(a * .9);
    const ring = ([x, y], on) => { if (on <= 0) return; g.globalAlpha = on * a * legit; g.strokeStyle = GOLD; g.lineWidth = 3; g.beginPath(); g.arc(x, y, 12 + 8 * eo(on), 0, 7); g.stroke(); g.globalAlpha = 1; };
    ring(P.spawn, seg(t, 178.2, 178.6)); ring(P.key, seg(rt, R0.keyTime, R0.keyTime + 4)); ring(P.exit, seg(t, 180.6, 181));
    if (cheat > 0) {
      const [x0, y0] = at(CHEAT.f, ...CHEAT.a), [x1, y1] = at(CHEAT.f, ...CHEAT.hit), hx = lerp(x0, x1, cheat), hy = lerp(y0, y1, cheat), hit = eo(seg(t, 182.85, 183.2));
      g.globalAlpha = a; g.strokeStyle = BLOODL; g.lineWidth = 4; g.lineCap = 'round'; g.beginPath(); g.moveTo(x0, y0); g.lineTo(hx, hy); g.stroke();
      if (hit > 0) { g.globalAlpha = a * hit; g.lineWidth = 6; g.beginPath(); g.moveTo(x1 - 16, y1 - 16); g.lineTo(x1 + 16, y1 + 16); g.moveTo(x1 + 16, y1 - 16); g.lineTo(x1 - 16, y1 + 16); g.stroke(); }
      g.globalAlpha = 1;
    }
  }
}
// 186-197: nobody drew these plans. Three other dungeons from the same generator sweep through.
function wave(lv, t, t0, t1, peak = .75) {
  const c = Math.floor(Math.min(44, 836 / lv.h)), fw = lv.w * c, geo = { c, ox: [910 - fw, 1010], oy: 40 + (836 - lv.h * c) / 2 };
  drawLevel(lv, geo, (f, x, y) => { const d = (x + y) / (lv.w + lv.h) * 1.3; return peak * seg(t - t0 - d, 0, .3) * (1 - seg(t - t1 - d, 0, .3)); });
}
function sMade(t) { screen(); D.gallery.forEach((lv, k) => wave(lv, t, 186.7 + k * 3.1, 186.7 + (k + 1) * 3.1 - (k === 2 ? -.2 : 0))); }
// 196-212: the shared weekly dungeon. Many explorers, one plan, one memory, wiped on Monday.
function sShared(t) {
  const a = seg(t, 196.9, 197.7); screen();
  if (t > 209.4) wave(D.gallery[2], t, 209.6, 211.6, .6);
  if (t < 209.6) {
    const wear = new Float32Array(2 * W * H); let na = 0, nb = 0; const dots = [];
    for (const e of CROWD) {
      const pr = seg(t, e.start, e.start + 5.8) * (e.pts.length - 1), n = Math.floor(pr);
      for (let k = 0; k <= n && pr > 0; k++) { wear[e.pts[k].i] += .028; if (e.pts[k].i === SPLIT_I && k > D.routes.toKey.length) { if (e.viaA) na++; else nb++; } }
      if (pr > 0 && pr < e.pts.length - 1) { const p = e.pts[n], q = e.pts[n + 1], u = pr - n; dots.push(p.f === q.f ? [lerp(p.x, q.x, u), lerp(p.z, q.z, u), p.f] : [p.x, p.z, p.f]); }
    }
    for (let i = 0; i < wear.length; i++) wear[i] = Math.min(.6, wear[i]);
    drawMap({ base: [.22, .22], extra: wear, alpha: a, mul: (f, x) => 1 - seg(t - 208 - (GEO.ox[f] + x * C) / 1920 * 1.1, 0, .35) });
    const wipe = 1 - seg(t, 208.3, 209.1);
    keyMark(a * .9 * wipe); exitMark(a * .9 * wipe);
    g.fillStyle = '#ffdc9a'; for (const [x, z, f] of dots) { const [px, py] = at(f, x, z); g.globalAlpha = .28; g.beginPath(); g.arc(px, py, 13, 0, 7); g.fill(); g.globalAlpha = 1; g.beginPath(); g.arc(px, py, 5, 0, 7); g.fill(); }
    const tally = (n, x, y) => { for (let k = 0; k * 5 < n; k++) claws(x, y + k * 40, Math.min(5, n - k * 5), 11, BONE, wipe); };
    tally(na, 938, 380); tally(nb, 938, 640);
  }
}
// 212-218: what is not built yet: playing the creature. The plan is lit from its side instead.
function sMonster(t) {
  const a = seg(t, 212, 212.8), rt = lerp(R1.keyTime - 2, R1.time, seg(t, 212.4, 217.6)), p = state(1, rt), h = p.creatures[0];
  setCam(t);
  drawMap({ base: [.22, .3], torch: { x: h.x, z: h.z, f: h.f, r: 5.5, i: 1 }, alpha: a, tint: '#8a4034' });
  trail(1, 1, rt - 7, rt, FLAME, .45 * a, 3);
  p.creatures.forEach((c, i) => { trail(1, 4 + i * 4, R1.keyTime - 2, rt, BLOODL, .7 * a, 3); creatureDot(c.x, c.z, c.f, a, true, t); });
  flameDot(p.x, p.z, p.f, a, t, 70);
}
const LAYERS = [[17, 40.95, sGame], [53.3, 76, sSound], [76, 100, sLearn], [100, 122.8, sAmbush], [122.6, 147, sProof], [159.1, 168.4, sGait], [168.4, 186.6, sFixMap], [186.6, 196.9, sMade], [196.9, 212, sShared], [212, 218.5, sMonster]];
const COVERED = [[0, 16.9], [40.95, 53.3], [146.95, 159.1], [218.45, DUR + 1]];   // footage fills the stage: skip the canvas
function draw(t) {
  if (COVERED.some(([a, b]) => t >= a && t < b)) return;
  screen(); g.globalAlpha = 1; g.globalCompositeOperation = 'source-over'; g.fillStyle = '#000'; g.fillRect(0, 0, 1920, 1080);
  for (const [a, b, fn] of LAYERS) if (t >= a && t < b) fn(t);
}

// ---------------------------------------------------------------- the master timeline
const tl = gsap.timeline({ paused: true, onUpdate: frame, onComplete: frame });
tl.to({}, { duration: DUR }, 0);

const CAPS = [
  [0.4, 4.1, 'První pokus: utekl jsem.'], [4.8, 7.5, 'Třetí pokus, stejná cesta.'], [9.9, 13, 'Zapamatovala si, kudy chodím.'], [13.5, 16.7, 'Dungeon Escape', 'big'],
  [17.9, 22.4, 'Vidíte jen tam, kam dosvítí pochodeň.'], [22.8, 26.6, 'Někde tu leží zlatý klíč.'], [27, 30.6, 'S ním zpátky k východu.'],
  [33.6, 36.3, `Venku za ${Math.round(R0.time)} sekund.`], [36.7, 39.8, 'Celou dobu mě ale někdo hledal.'],
  [40.7, 44.2, 'Běh je rychlý, ale hlasitý.'], [44.8, 48.5, 'Pochodeň jde zhasnout.'], [48.9, 53.2, 'Ve tmě vás uvidí zhruba z půlky dálky.'],
  [55.6, 59.7, 'Jak daleko je slyšet krok?'], [60.2, 64, 'Obyčejný kruh by prošel zdmi.'],
  [64.6, 70.2, `Zvuk proto běží chodbami: sprint ${D.noise.sprint.cells.length} políček.`], [70.8, 75.4, `Plížení jen ${D.noise.sneak.cells.length}.`],
  [76.6, 81, 'Na křižovatkách si příšery dělají čárky.'], [81.5, 86.2, `Po jednom průchodu: ${pct(A[1].splitOddsBefore[0].p)}, že půjdu stejně.`],
  [88.6, 92.5, `Po třech průchodech: ${pct(A[3].splitOddsBefore[0].p)}.`], [93, 99.3, 'Žádná neuronová síť. Jen počítání.'],
  [100.4, 106.4, 'Druhý pokus, stejná cesta.'], [107.1, 112.8, 'S klíčem v ruce už vědí, kudy poběžím.'],
  [114.1, 117.6, `Chycen ve ${Math.round(R1.time)}. sekundě.`], [118, 121.6, 'Hra pak ukáže, co si příšera myslela.'],
  [123, 128.6, `Bot jde devětkrát stejně: z ${Math.round(D.harness['remembers/route/off'].splitOdds[0] * 100)} na ${pct(D.harness['remembers/route/off'].splitOdds[8])}.`],
  [129.2, 134.6, `Když v půlce změní trasu, pád na ${pct(D.harness['remembers/switch/off'].splitOdds[4])}.`],
  [135, 139.4, `Po čtyřech dalších pokusech zpět na ${pct(D.harness['remembers/switch/off'].splitOdds[8])}.`],
  [140, 145.6, `Nejlehčí obtížnost se učí pomaleji: ${pct(D.harness['cellar/route/on'].splitOdds[8])}.`],
  [147.2, 151, `${D.counts.themes} prostředí, od sklepa po elektrárnu.`], [151.4, 155.2, `${D.counts.models} modelů a ${D.counts.sounds} zvuků.`], [155.6, 158.9, 'Běží v prohlížeči, i na telefonu.'],
  [160.6, 164, 'Příšery se nejdřív vznášely nad zemí.'], [164.5, 167.8, 'Teď stojná noha drží na podlaze.'],
  [169.3, 172.3, 'Skříně na schování ucpaly chodby.'], [172.8, 176.3, 'Teď jsou zapuštěné do skály.'],
  [177.9, 181.4, 'Žebříček: server si každý běh přehraje.'], [181.8, 185.7, 'Zkratka skrz zeď do tabulky neprojde.'],
  [186.9, 190.4, 'Celé je to vibecoding.'], [190.8, 196.2, `${num(D.counts.jsLines)} řádků kódu a ${D.counts.tests} testů. Ručně ani jeden.`],
  [197.6, 202, 'Každý týden jedno bludiště pro všechny.'], [202.4, 207, 'Příšery se učí ze všech hráčů najednou.'], [207.4, 211.6, 'V pondělí se paměť smaže a začíná se znovu.'],
  [212.6, 217.2, 'Co zatím chybí: zahrát si za příšeru.'], [218.9, 222.4, 'Do té doby zkuste utéct.'], [222.9, DUR + 1, 'balatrobot.com', 'big gold'],
];
for (const [a, b, str, cls] of CAPS) {
  const el = document.createElement('p'); el.className = 'cap ' + (cls ?? ''); el.textContent = str; $('#caps').append(el);
  tl.fromTo(el, { opacity: 0 }, { opacity: 1, duration: .22, ease: 'power2.out', immediateRender: false }, a);
  if (b < DUR) tl.to(el, { opacity: 0, duration: .16, ease: 'power2.out' }, b);
}

// Footage. A clip never just fades in: it opens out of the point on the plan it was filmed at, and folds back into one.
const O = p => `${p[0]}px ${p[1]}px`, ZIN = { scale: 1, autoAlpha: 1, duration: .9, ease: 'power3.inOut', immediateRender: false }, ZOUT = { scale: .02, autoAlpha: 0, duration: .9, ease: 'power3.inOut' };
const show = (v, at_, off, dur, from, to) => v._s.push({ at: at_, off, dur, from, to });
show(V.exit, 0, 1.2, 4.4, 0, 4.4); show(V.hook, 4.4, 2.6, 6, 4.4, 18.1); show(V.key, 24.9, 0, 3.5, 24.8, 28.9);
show(V.start, 40, 0, 4.5, 40, 44.4); show(V.torch, 44.4, .2, 9.2, 44.4, 54.3); show(V.mind, 115.4, 0, 6.4, 115.3, 122);
show(V.montage, 146.5, 0, 12.5, 146, 160); show(V.exit, 218, 0, 7, 217.5, DUR + 1);
gsap.set(V.key, { transformOrigin: '0 0', x: 1180, y: 50, scale: .3 });
tl.set(V.exit, { autoAlpha: 1 }, 0).set(V.exit, { autoAlpha: 0 }, 4.4).set(V.hook, { autoAlpha: 1 }, 4.4)
  .to(V.hook, { opacity: .3, duration: .7, ease: 'power2.out' }, 12.9)
  .set(V.hook, { transformOrigin: O(P.spawn) }, 16.95).to(V.hook, { ...ZOUT, duration: 1.1 }, 17)
  .fromTo(V.key, { autoAlpha: 0, scale: .25 }, { autoAlpha: 1, scale: .3, duration: .3, ease: 'power3.out', immediateRender: false }, 24.8).to(V.key, { autoAlpha: 0, duration: .25, ease: 'power2.out' }, 28.6)
  .set(V.start, { transformOrigin: O(P.exit) }, 39.95).fromTo(V.start, { scale: .02, autoAlpha: 0 }, ZIN, 40)
  .set(V.start, { autoAlpha: 0 }, 44.4).set(V.torch, { autoAlpha: 1 }, 44.4)
  .set(V.torch, { transformOrigin: O(P.snd) }, 53.35).to(V.torch, ZOUT, 53.4)
  .fromTo(V.mind, { autoAlpha: 0, scale: .96 }, { autoAlpha: 1, scale: 1, duration: .35, ease: 'power3.out', immediateRender: false }, 115.3).to(V.mind, { autoAlpha: 0, duration: .3, ease: 'power2.out' }, 121.7)
  .set(V.montage, { transformOrigin: `${HX(8)}px ${HY(D.harness['remembers/route/off'].splitOdds[8])}px` }, 145.95).fromTo(V.montage, { scale: .02, autoAlpha: 0 }, ZIN, 146)
  .set(V.montage, { transformOrigin: '960px 560px' }, 159.1).to(V.montage, { ...ZOUT, duration: .8 }, 159.15)
  .set(V.exit, { transformOrigin: O(P.exit) }, 217.45).fromTo(V.exit, { scale: .02, autoAlpha: 0 }, ZIN, 217.5);

// Keep each clip's own clock on the timeline's: play along while it runs, seek exactly while paused or scrubbed.
function syncClips(t) {
  const running = tl.isActive() && !tl.paused();
  for (const v of clipList) {
    const e = v._s.find(s => t >= s.from - 1.5 && t <= s.to);
    if (!e) { if (!v.paused) v.pause(); continue; }
    const want = e.off + clamp(t - e.at, 0, e.dur - .05), live = running && t >= e.at && t < e.at + e.dur - .05;
    if (live) { if (v.paused) { v.currentTime = want; v.play().catch(() => {}); } else if (Math.abs(v.currentTime - want) > .3) v.currentTime = want; }
    else { if (!v.paused) v.pause(); if (!v.seeking && Math.abs(v.currentTime - want) > .04) v.currentTime = want; }
  }
}
for (const v of clipList) v.addEventListener('seeked', () => { if (tl.paused()) syncClips(tl.time()); });

const barFill = $('#bar i');
function frame() { const t = tl.time(); syncClips(t); draw(t); barFill.style.transform = `scaleX(${t / DUR})`; }

// ---------------------------------------------------------------- the only controls: space, arrows, the bar
const seek = t => { tl.time(clamp(t, 0, DUR)); frame(); };
const toggle = () => { if (tl.time() >= DUR - .05) { tl.time(0); tl.play(); } else tl.paused(!tl.paused()); frame(); };
addEventListener('keydown', e => {
  if (e.code === 'Space') { e.preventDefault(); toggle(); }
  else if (e.code === 'ArrowRight') { const n = SCENES.find(s => s > tl.time() + .05); seek(n ?? DUR); }
  else if (e.code === 'ArrowLeft') { const t = tl.time(), i = SCENES.findLastIndex(s => s <= t); seek(t - SCENES[i] > 1.5 ? SCENES[i] : SCENES[Math.max(0, i - 1)]); }
  else if (e.code === 'Home') seek(0);
});
const bar = $('#bar'); let wasPlaying = false;
const scrub = e => seek(e.clientX / innerWidth * DUR);
bar.addEventListener('pointerdown', e => { bar.setPointerCapture(e.pointerId); wasPlaying = !tl.paused(); tl.pause(); scrub(e); });
bar.addEventListener('pointermove', e => { if (bar.hasPointerCapture(e.pointerId)) scrub(e); });
bar.addEventListener('pointerup', e => { bar.releasePointerCapture(e.pointerId); if (wasPlaying && tl.time() < DUR) tl.play(); });
let idle; const wake = () => { document.body.classList.remove('idle'); clearTimeout(idle); idle = setTimeout(() => document.body.classList.add('idle'), 1800); };
addEventListener('pointermove', wake); wake();

const stage = $('#stage');
const fit = () => { stage.style.transform = `scale(${Math.min(innerWidth / 1920, innerHeight / 1080)})`; };
addEventListener('resize', fit); fit();

// ---------------------------------------------------------------- start
const q = new URLSearchParams(location.search), t0 = parseFloat(q.get('t'));
document.body.classList.add('ready');
if (Number.isFinite(t0)) { seek(t0); if (q.has('play')) tl.play(); }
else { seek(0); if (!matchMedia('(prefers-reduced-motion: reduce)').matches) tl.play(); }
// For checking any moment from a script: film.seek(42) then await film.settled().
window.film = { tl, seek, DUR, SCENES, settled: () => new Promise(ok => { const go = () => (clipList.every(v => !v.seeking && v.readyState >= 2) ? requestAnimationFrame(() => requestAnimationFrame(ok)) : setTimeout(go, 30)); go(); }) };
