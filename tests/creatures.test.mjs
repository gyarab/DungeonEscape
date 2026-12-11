import { ok } from './assert.mjs';
import * as THREE from '../vendor/three.module.js';

// AI-001 MAP-005: creatures walk on the floor. Over a whole chase stride the lowest foot keeps its
// resting height (the old rigid-leg swing lifted both feet up to 14 cm: they seemed to levitate).
test('MAP-005: creature feet stay on the floor through walking and chasing strides', async () => {
  const realFetch = globalThis.fetch;
  globalThis.fetch = async () => { throw new Error('offline'); };   // no models in Node: the procedural figure
  try {
    const { CreatureView } = await import('../js/render/creatures.js');
    const scene = new THREE.Scene();
    for (const kind of ['hunter', 'lurker']) for (const pace of [1.2, 3.2]) {
      const cr = { kind, x: 0, z: 0, y: 0, f: 0, yaw: 0, state: pace > 2 ? 'chase' : 'patrol', awake: true };
      const v = await CreatureView.create(cr, scene);
      const sim = { player: { x: 50, z: 50, f: 0 }, outcome: null };
      const rest = (() => { scene.updateMatrixWorld(true); return lowest(v); })();
      let hi = -Infinity, lo = Infinity;
      for (let i = 0; i < 480; i++) {
        cr.x += pace / 60; v.update(1 / 60, cr, sim, new Set([0]));
        if (i < 120) continue;
        scene.updateMatrixWorld(true);
        const y = lowest(v); hi = Math.max(hi, y); lo = Math.min(lo, y);
      }
      ok(hi - rest < 0.02, `${kind} at ${pace} m/s: a foot stays down (rose ${(hi - rest).toFixed(3)} m)`);
      ok(rest - lo < 0.03, `${kind} at ${pace} m/s: feet do not sink in (sank ${(rest - lo).toFixed(3)} m)`);
    }
  } finally { globalThis.fetch = realFetch; }
});

function lowest(v) {
  let low = Infinity; const p = new THREE.Vector3();
  for (const k of ['leg-l', 'leg-r']) v.limbs[k].traverse(mesh => {   // the whole leg, every bone
    if (!mesh.isMesh) return;
    const pos = mesh.geometry.attributes.position;
    for (let j = 0; j < pos.count; j++) { p.fromBufferAttribute(pos, j).applyMatrix4(mesh.matrixWorld); low = Math.min(low, p.y); }
  });
  return low;
}
