import { ok } from './assert.mjs';
import fs from 'node:fs';
import * as THREE from '../vendor/three.module.js';

// MAP-005 AI-001: the jointed Hunter and Lurker (thigh > shin > foot) stand, walk, chase and
// crouch with a sole on the floor: never floating, never sinking in. Their resting legs are bent
// and the Hunter's left and right legs differ, so this checks the real models from models/.
test('MAP-005: jointed creatures keep a sole on the floor walking, chasing and crouching', async () => {
  const root = new URL('../', import.meta.url);
  const realFetch = globalThis.fetch, realDoc = globalThis.document;
  globalThis.fetch = async u => { const b = fs.readFileSync(new URL(String(u).split('?')[0], root)); return { ok: true, status: 200, arrayBuffer: async () => b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), json: async () => JSON.parse(b) }; };
  // textures are skipped in Node: the image loader gets an image that fails to load
  globalThis.document = { createElementNS: () => { const l = {}; return { style: {}, addEventListener: (k, fn) => { l[k] = fn; }, removeEventListener() {}, set src(v) { setTimeout(() => l.error?.({}), 0); } }; } };
  try {
    const assets = await import('../js/render/assets.js');
    await assets.loadManifest();
    const { CreatureView } = await import('../js/render/creatures.js');
    const scene = new THREE.Scene();
    for (const kind of ['hunter', 'lurker', 'keeper']) {
      if (!assets.modelInfo(kind)?.parts?.includes('leg-l-thigh')) continue;
      for (const [pace, state] of [[0, 'patrol'], [1.2, 'patrol'], [3.2, 'chase'], [0, 'ambush']]) {
        const cr = { kind, x: 0, z: 0, y: 0, f: 0, yaw: 0, state, awake: true };
        const v = await CreatureView.create(cr, scene);
        ok(Object.keys(v.joints).length === 4, `${kind}: rigged with knees and elbows`);
        const sim = { player: { x: 50, z: 50, f: 0 }, outcome: null };
        let hi = -Infinity, lo = Infinity;
        for (let i = 0; i < 400; i++) {
          cr.x += pace / 60; v.update(1 / 60, cr, sim, new Set([0]));
          if (i < 150) continue;
          scene.updateMatrixWorld(true);
          const y = soles(v); hi = Math.max(hi, y); lo = Math.min(lo, y);
        }
        ok(hi < 0.02, `${kind} ${state} at ${pace} m/s: a sole stays down (rose ${hi.toFixed(3)} m)`);
        ok(lo > -0.03, `${kind} ${state} at ${pace} m/s: no sinking in (${lo.toFixed(3)} m)`);
      }
    }
  } finally { globalThis.fetch = realFetch; if (realDoc === undefined) delete globalThis.document; else globalThis.document = realDoc; }
});

function soles(v) {
  let low = Infinity; const p = new THREE.Vector3();
  for (const k of ['leg-l', 'leg-r']) v.limbs[k].traverse(o => {
    if (!o.isMesh) return;
    const pos = o.geometry.attributes.position;
    for (let j = 0; j < pos.count; j += 2) { p.fromBufferAttribute(pos, j).applyMatrix4(o.matrixWorld); low = Math.min(low, p.y); }
  });
  return low;
}
