// Loads the converted owner models from models/ (ART-001) and fits them with the same rules and
// material settings as the ClaudeTextures preview page. Missing models resolve to null, so the
// renderer falls back to procedural scenery (TECH-001).
import * as THREE from '../../vendor/three.module.js';
import { PLACEMENT, EXACT, isWall, isFloor, GLOWING } from './fit.js';

let manifest = null;
const cache = new Map();
const texLoader = new THREE.TextureLoader();

export async function loadManifest() {
  if (manifest) return manifest;
  try {
    const r = await fetch('models/manifest.json', { cache: 'no-cache' });
    manifest = r.ok ? await r.json() : { models: {} };
  } catch { manifest = { models: {} }; }
  return manifest;
}
export const hasModel = name => Boolean(manifest?.models?.[name]);
export const modelInfo = name => manifest?.models?.[name] ?? null;

function parseMesh(buffer) {
  const dv = new DataView(buffer);
  const magic = String.fromCharCode(dv.getUint8(0), dv.getUint8(1), dv.getUint8(2), dv.getUint8(3));
  if (magic !== 'DEM1') throw new Error('bad mesh');
  const len = dv.getUint32(4, true);
  const header = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 8, len)));
  let off = 8 + len;
  const parts = [];
  for (const p of header.parts) {
    const n = p.count;
    const pos = new Float32Array(buffer.slice(off, off + n * 12)); off += n * 12;
    const nb = Math.ceil(n * 3 / 4) * 4;
    const nor8 = new Int8Array(buffer.slice(off, off + nb)); off += nb;
    const uv = new Float32Array(buffer.slice(off, off + n * 8)); off += n * 8;
    const nor = new Float32Array(n * 3);
    for (let i = 0; i < n * 3; i++) nor[i] = nor8[i] / 127;
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
    g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
    parts.push({ name: p.name, geometry: g, pivot: p.pivot, parent: p.parent });
  }
  return parts;
}

function texture(url, srgb) {
  return new Promise(resolve => {
    texLoader.load(url, t => { if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; resolve(t); }, undefined, () => resolve(null));
  });
}

// Returns {whole: geometry, parts: {name: {geometry, pivot}}, material, emissive, width, height, depth} or null
export function loadModel(name, opts = {}) {
  const key = name + (opts.box ? JSON.stringify(opts.box) : '');
  if (cache.has(key)) return cache.get(key);
  const info = modelInfo(name);
  if (!info) { cache.set(key, Promise.resolve(null)); return cache.get(key); }
  const base = `models/${name}/`, v = `?v=${info.version}`;
  const p = (async () => {
    try {
      const [buf, map, normalMap, roughnessMap, emissive] = await Promise.all([
        fetch(base + info.files.mesh + v).then(r => { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); }),
        texture(base + info.files.color + v, true), texture(base + info.files.normal + v, false), texture(base + info.files.roughness + v, false),
        info.files.emissive ? texture(base + info.files.emissive + v, true) : Promise.resolve(null),
      ]);
      // the preview page's material: standard, roughness .93, double sided
      const material = new THREE.MeshStandardMaterial({ map, normalMap, roughnessMap, roughness: .93, side: THREE.DoubleSide });
      if (emissive && (info.glowing || GLOWING.has(name))) { material.emissiveMap = emissive; material.emissive = new THREE.Color(1, 1, 1); material.emissiveIntensity = 1; }
      const parts = parseMesh(buf);
      const [w, h, d, heading = 0] = opts.box ?? info.placement ?? PLACEMENT[name] ?? [1, 1, 1];
      const exact = EXACT(name);
      const whole = parts[0].geometry;
      // fitting transform computed on the whole model, applied to every part the same way
      if (heading) for (const p of parts) p.geometry.rotateY(heading);
      if (name === 'skeleton') for (const p of parts) p.geometry.rotateX(-Math.PI / 2);
      whole.computeBoundingBox();
      const box = whole.boundingBox, size = box.getSize(new THREE.Vector3()), center = box.getCenter(new THREE.Vector3());
      const ratio = Math.min(w / size.x, h / size.y, d / size.z);
      const sx = exact ? w / size.x : ratio, sy = exact ? h / size.y : ratio, sz = exact ? d / size.z : ratio;
      const lift = exact ? (isFloor(name) ? -.01 : isWall(name) ? 0 : h / 2) : (name === 'key' || name === 'service-key' || info.float ? 0 : size.y * ratio / 2);
      const out = { name, material, emissive, parts: {}, width: size.x * sx, height: size.y * sy, depth: size.z * sz, info };
      for (const p of parts) {
        const g = p.geometry;
        if (p.name === 'whole' || !p.pivot) {
          g.translate(-center.x, -center.y, -center.z);
          g.scale(sx, sy, sz);
          g.translate(0, lift, 0);
          g.computeBoundingSphere();
          if (p.name === 'whole') out.whole = g; else out.parts[p.name] = { geometry: g, pivot: new THREE.Vector3() };
          continue;
        }
        // a moving part is exported around its own pivot; its pivot is given in the whole
        // model's coordinates. Keep the geometry around the origin (rotation and scale only)
        // and place the pivot with the whole model's full transform.
        g.scale(sx, sy, sz);
        g.computeBoundingSphere();
        const v3 = new THREE.Vector3(...p.pivot);
        if (heading) v3.applyAxisAngle(new THREE.Vector3(0, 1, 0), heading);
        if (name === 'skeleton') v3.applyAxisAngle(new THREE.Vector3(1, 0, 0), -Math.PI / 2);
        v3.sub(center).multiply(new THREE.Vector3(sx, sy, sz)); v3.y += lift;
        out.parts[p.name] = { geometry: g, pivot: v3, parent: p.parent };
      }
      return out;
    } catch (e) {
      console.warn('model unavailable, using procedural scenery:', name, e.message);
      return null;
    }
  })();
  cache.set(key, p);
  return p;
}

export function disposeAll() {
  for (const p of cache.values()) p.then(m => {
    if (!m) return;
    m.whole?.dispose();
    for (const part of Object.values(m.parts)) part.geometry.dispose();
    for (const t of ['map', 'normalMap', 'roughnessMap', 'emissiveMap']) m.material[t]?.dispose();
    m.material.dispose();
  });
  cache.clear();
}
