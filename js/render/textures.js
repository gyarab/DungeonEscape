// Procedural fallback textures (TECH-001, MAP-005): used for every slot that has no finished
// owner model yet, and when the models folder is missing. Small canvases, generated once.
import * as THREE from '../../vendor/three.module.js';

const cache = new Map();
function rng(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
function canvas(size) { const c = document.createElement('canvas'); c.width = c.height = size; return c; }
function noiseFill(ctx, size, base, amount, r) {
  const img = ctx.getImageData(0, 0, size, size);
  for (let i = 0; i < img.data.length; i += 4) {
    const n = (r() - 0.5) * amount;
    img.data[i] = Math.max(0, Math.min(255, img.data[i] + n));
    img.data[i + 1] = Math.max(0, Math.min(255, img.data[i + 1] + n));
    img.data[i + 2] = Math.max(0, Math.min(255, img.data[i + 2] + n));
  }
  ctx.putImageData(img, 0, 0);
  void base;
}
const hex = (c, k = 1) => { const col = new THREE.Color(c).multiplyScalar(k); return `rgb(${col.r * 255 | 0},${col.g * 255 | 0},${col.b * 255 | 0})`; };

function make(kind, color, seed = 1) {
  const size = 256, c = canvas(size), ctx = c.getContext('2d'), r = rng(seed);
  ctx.fillStyle = hex(color); ctx.fillRect(0, 0, size, size);
  if (kind === 'blocks' || kind === 'brick') {
    const rows = kind === 'brick' ? 8 : 4, rh = size / rows;
    for (let y = 0; y < rows; y++) {
      const cols = kind === 'brick' ? 4 : 2 + (y % 2);
      const off = (y % 2) * (size / cols / 2);
      for (let x = -1; x < cols + 1; x++) {
        const k = 0.75 + r() * 0.5;
        ctx.fillStyle = hex(color, k);
        ctx.fillRect(x * size / cols + off + 2, y * rh + 2, size / cols - 4, rh - 4);
      }
    }
    ctx.fillStyle = 'rgba(0,0,0,0.35)';
    for (let y = 0; y <= rows; y++) ctx.fillRect(0, y * rh - 1, size, 3);
  } else if (kind === 'flags') {
    const n = 3;
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
      ctx.fillStyle = hex(color, 0.75 + r() * 0.45);
      ctx.fillRect(x * size / n + 3, y * size / n + 3, size / n - 6, size / n - 6);
    }
  } else if (kind === 'planks') {
    for (let x = 0; x < 6; x++) { ctx.fillStyle = hex(color, 0.7 + r() * 0.5); ctx.fillRect(x * size / 6 + 1, 0, size / 6 - 2, size); }
    ctx.strokeStyle = 'rgba(0,0,0,0.25)';
    for (let i = 0; i < 40; i++) { ctx.beginPath(); const x = r() * size; ctx.moveTo(x, 0); ctx.bezierCurveTo(x + 6, size / 3, x - 6, size * 2 / 3, x, size); ctx.stroke(); }
  } else if (kind === 'metal') {
    for (let i = 0; i < 30; i++) { ctx.fillStyle = `rgba(${90 + r() * 60 | 0},${40 + r() * 30 | 0},20,${0.08 + r() * 0.15})`; ctx.beginPath(); ctx.arc(r() * size, r() * size, 4 + r() * 24, 0, 7); ctx.fill(); }
  } else if (kind === 'concrete') {
    ctx.fillStyle = hex(0x2f4a3a); ctx.fillRect(0, size * 0.55, size, size * 0.45);
    ctx.fillStyle = 'rgba(0,0,0,0.3)'; ctx.fillRect(0, size * 0.55 - 2, size, 4);
  } else if (kind === 'tiles') {
    const n = 8;
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { ctx.fillStyle = hex(color, 0.8 + r() * 0.35); ctx.fillRect(x * size / n + 1, y * size / n + 1, size / n - 2, size / n - 2); }
  } else if (kind === 'cave') {
    for (let i = 0; i < 80; i++) { ctx.fillStyle = hex(color, 0.6 + r() * 0.7); ctx.beginPath(); ctx.ellipse(r() * size, r() * size, 10 + r() * 40, 6 + r() * 20, r() * 3, 0, 7); ctx.fill(); }
  }
  noiseFill(ctx, size, color, 26, r);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = 4;
  return t;
}

export function proceduralMaterial(kind, color, opts = {}) {
  const key = `${kind}:${color}:${opts.seed ?? 1}:${opts.rough ?? .92}`;
  if (cache.has(key)) return cache.get(key);
  const m = new THREE.MeshStandardMaterial({ map: make(kind, color, opts.seed ?? 1), roughness: opts.rough ?? .92, metalness: 0, side: opts.side ?? THREE.FrontSide });
  cache.set(key, m);
  return m;
}
export function plain(color, rough = .93, extra = {}) {
  const key = `plain:${color}:${rough}:${JSON.stringify(extra)}`;
  if (!cache.has(key)) cache.set(key, new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: 0, ...extra }));
  return cache.get(key);
}
// Wall and floor fallbacks per theme style
export function styleMaterials(theme) {
  const wallKind = theme.style === 'industrial' || theme.style === 'foundry' ? 'concrete' : theme.style === 'castle' ? 'brick' : theme.style === 'cave' ? 'cave' : 'blocks';
  const floorKind = theme.style === 'industrial' || theme.style === 'foundry' ? 'tiles' : theme.style === 'cave' ? 'cave' : 'flags';
  return {
    wall: proceduralMaterial(wallKind, theme.stone, { seed: 3 }),
    floor: proceduralMaterial(floorKind, new THREE.Color(theme.stone).multiplyScalar(0.8).getHex(), { seed: 5 }),
    ceiling: proceduralMaterial(wallKind === 'brick' ? 'blocks' : wallKind, theme.ceiling, { seed: 7 }),
  };
}
export function disposeTextures() {
  for (const m of cache.values()) { m.map?.dispose(); m.dispose(); }
  cache.clear();
}
