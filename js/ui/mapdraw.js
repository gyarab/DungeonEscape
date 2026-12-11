// Floor map drawing shared by the in-game map, the report, the replay and the evidence wall.
import { T } from '../core/grid.js';

export function drawFloor(ctx, level, f, o = {}) {
  const W = ctx.canvas.width, H = ctx.canvas.height;
  const s = Math.floor(Math.min(W / level.w, H / level.h));
  const ox = Math.floor((W - s * level.w) / 2), oy = Math.floor((H - s * level.h) / 2);
  ctx.fillStyle = '#0b0907'; ctx.fillRect(0, 0, W, H);
  const known = o.explored ? id => o.explored.has(id) || o.revealed?.has(id) : () => true;
  for (let y = 0; y < level.h; y++) for (let x = 0; x < level.w; x++) {
    const id = level.id(x, y, f);
    if (!known(id)) continue;
    const t = level.type[id];
    let c = null;
    if (level.walkable(id) || t === T.DOOR) c = t === T.WATER ? '#20403e' : t === T.WALKWAY || t === T.GRATE ? '#4a4a44' : '#5a5046';
    if (t === T.BLOCK) c = '#3a3028';
    if (t === T.HIDE) c = '#6a4a2a';
    if (t === T.LOCKED || t === T.SECRET || t === T.SHUTTER || t === T.BARRICADE) c = level.open[id] ? '#5a5046' : '#8a5a2a';
    if (t === T.RUBBLE) c = '#2a2420';
    if (t === T.STAIR) c = '#8a8070';
    if (t === T.LADDER) c = '#9a7a50';
    if (t === T.EXIT) c = '#6fa0b8';
    if (!c) continue;
    if (o.explored && o.revealed?.has(id) && !o.explored.has(id)) c = '#3a3530';
    ctx.fillStyle = c; ctx.fillRect(ox + x * s, oy + y * s, s, s);
  }
  const cx = id => ox + (level.xyf(id)[0] + 0.5) * s, cy = id => oy + (level.xyf(id)[1] + 0.5) * s;
  const onFloor = id => id >= 0 && level.xyf(id)[2] === f;
  if (o.traffic) {
    const max = Math.max(1, ...Object.values(o.traffic));
    for (const [id, n] of Object.entries(o.traffic)) if (onFloor(+id)) { ctx.fillStyle = `rgba(90,170,255,${0.15 + 0.6 * n / max})`; ctx.fillRect(ox + level.xyf(+id)[0] * s, oy + level.xyf(+id)[1] * s, s, s); }
  }
  if (o.predicted) {
    const max = Math.max(0.01, ...o.predicted.map(p => p.v));
    for (const p of o.predicted) if (onFloor(p.cell)) { ctx.strokeStyle = `rgba(255,90,40,${0.25 + 0.7 * p.v / max})`; ctx.lineWidth = Math.max(1, s / 5); ctx.strokeRect(ox + level.xyf(p.cell)[0] * s + 1, oy + level.xyf(p.cell)[1] * s + 1, s - 2, s - 2); }
  }
  const line = (cells, color, width) => {
    const pts = cells.filter(onFloor);
    if (pts.length < 2) return;
    ctx.strokeStyle = color; ctx.lineWidth = width; ctx.beginPath();
    pts.forEach((c, i) => (i ? ctx.lineTo(cx(c), cy(c)) : ctx.moveTo(cx(c), cy(c))));
    ctx.stroke();
  };
  if (o.route) line(o.route, 'rgba(120,200,255,.9)', Math.max(1.5, s / 4));
  if (o.forecast) { ctx.setLineDash([s / 2, s / 3]); line(o.forecast, 'rgba(255,120,60,.95)', Math.max(1.5, s / 4)); ctx.setLineDash([]); }
  if (o.rival) line(o.rival, 'rgba(200,160,255,.8)', Math.max(1, s / 5));
  const dot = (x, y, r, fill, stroke) => { ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.fillStyle = fill; ctx.fill(); if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = 1.5; ctx.stroke(); } };
  for (const h of o.holds ?? []) if (onFloor(h.cell)) { ctx.fillStyle = 'rgba(255,40,30,.85)'; ctx.fillRect(cx(h.cell) - s * 0.35, cy(h.cell) - s * 0.35, s * 0.7, s * 0.7); }
  for (const h of o.checks ?? []) if (onFloor(h.cell)) dot(cx(h.cell), cy(h.cell), s * 0.32, h.occupied ? '#ff3020' : '#d0a030', '#000');
  for (const m of o.marks ?? []) if (onFloor(m.cell)) { ctx.strokeStyle = m.kind === 'fresh' ? '#f0e8d8' : '#888'; ctx.lineWidth = 1.5; ctx.beginPath(); for (let k = -1; k <= 1; k++) { ctx.moveTo(cx(m.cell) + k * s * 0.2, cy(m.cell) - s * 0.3); ctx.lineTo(cx(m.cell) + k * s * 0.2 + s * 0.1, cy(m.cell) + s * 0.3); } ctx.stroke(); }
  if (o.target != null && onFloor(o.target)) { ctx.strokeStyle = '#ff5030'; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(cx(o.target), cy(o.target), s * 0.7, 0, 7); ctx.stroke(); ctx.beginPath(); ctx.moveTo(cx(o.target) - s, cy(o.target)); ctx.lineTo(cx(o.target) + s, cy(o.target)); ctx.moveTo(cx(o.target), cy(o.target) - s); ctx.lineTo(cx(o.target), cy(o.target) + s); ctx.stroke(); }
  for (const e of o.items ?? []) if (onFloor(e.cell)) dot(cx(e.cell), cy(e.cell), s * 0.25, e.kind === 'key' ? '#ffd040' : '#c0c0a0');
  const px = x => ox + x * s, pz = z => oy + z * s;
  for (const c of o.creatures ?? []) if (c.f === f && c.awake !== false) {
    dot(px(c.x), pz(c.z), Math.max(3, s * 0.42), c.kind === 'hunter' ? '#e03a20' : '#a050e0', '#000');
    if (o.creatureGoals && c.goal >= 0 && onFloor(c.goal)) { ctx.strokeStyle = 'rgba(255,80,60,.6)'; ctx.setLineDash([3, 3]); ctx.beginPath(); ctx.moveTo(px(c.x), pz(c.z)); ctx.lineTo(cx(c.goal), cy(c.goal)); ctx.stroke(); ctx.setLineDash([]); }
  }
  if (o.player && o.player.f === f) {
    const p = o.player;
    dot(px(p.x), pz(p.z), Math.max(3, s * 0.42), '#60c0ff', '#fff');
    if (p.yaw != null) { ctx.strokeStyle = '#fff'; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(px(p.x), pz(p.z)); ctx.lineTo(px(p.x - Math.sin(p.yaw) * 0.9), pz(p.z - Math.cos(p.yaw) * 0.9)); ctx.stroke(); }
  }
  if (o.label) { ctx.fillStyle = '#e8dcc4'; ctx.font = `${Math.max(11, W / 30)}px Georgia`; ctx.fillText(o.label, 6, Math.max(14, W / 24)); }
  return { s, ox, oy };
}
