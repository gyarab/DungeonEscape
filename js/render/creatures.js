// Creature views: the owner's Hunter and Lurker models with limb parts swung for walking, or a
// procedural figure when the models are missing. Sized against the player (MAP-005).
import * as THREE from '../../vendor/three.module.js';
import { loadModel } from './assets.js';
import { plain } from './textures.js';

export class CreatureView {
  static async create(cr, parent) {
    const v = new CreatureView();
    v.kind = cr.kind;
    v.group = new THREE.Group();
    parent.add(v.group);
    const model = await loadModel(cr.kind);
    v.limbs = {};
    if (model) {
      const parts = model.parts;
      if (parts.body) {
        v.group.add(new THREE.Mesh(parts.body.geometry, model.material));
        for (const k of ['arm-l', 'arm-r', 'leg-l', 'leg-r']) {
          if (!parts[k]) continue;
          const pv = new THREE.Group(); pv.position.copy(parts[k].pivot);
          pv.add(new THREE.Mesh(parts[k].geometry, model.material));
          v.group.add(pv); v.limbs[k] = pv;
        }
      } else v.group.add(new THREE.Mesh(model.whole, model.material));
      // models face +Z; the sim's yaw points -Z forward
      v.turn = Math.PI;
    } else {
      const skin = plain(cr.kind === 'hunter' ? 0x2a1410 : 0x38423e, 0.8);
      const body = new THREE.Mesh(new THREE.CapsuleGeometry(0.22, 0.9, 4, 8), skin); body.position.y = 1.0; v.group.add(body);
      const head = new THREE.Mesh(new THREE.SphereGeometry(0.17, 10, 8), cr.kind === 'hunter' ? plain(0xc8b890) : plain(0x7a6a50)); head.position.y = 1.72; v.group.add(head);
      for (const [k, x, y, h] of [['arm-l', 0.3, 1.45, 0.75], ['arm-r', -0.3, 1.45, 0.75], ['leg-l', 0.12, 0.85, 0.85], ['leg-r', -0.12, 0.85, 0.85]]) {
        const pv = new THREE.Group(); pv.position.set(x, y, 0);
        const limb = new THREE.Mesh(new THREE.CapsuleGeometry(0.06, h, 3, 6), skin); limb.position.y = -h / 2; pv.add(limb);
        v.group.add(pv); v.limbs[k] = pv;
      }
      v.turn = 0;
    }
    // eyes: two small points, orange-red for the Hunter, cold white for the Lurker
    const eyeColor = cr.kind === 'hunter' ? 0xff5020 : 0xe8f0ff;
    v.eyes = new THREE.PointLight(eyeColor, 0.35, 2.5, 2);
    v.eyes.position.set(0, 1.7, cr.kind === 'hunter' ? 0.25 : 0.2);
    v.group.add(v.eyes);
    v.phase = 0; v.prev = null;
    return v;
  }
  update(dt, cr, sim, nearFloors) {
    const g = this.group;
    g.visible = nearFloors.has(cr.f) || Boolean(cr.climb);
    g.position.set(cr.x, cr.y, cr.z);
    g.rotation.y = cr.yaw + this.turn;
    const moved = this.prev ? Math.hypot(cr.x - this.prev.x, cr.z - this.prev.z) : 0;
    this.prev = { x: cr.x, z: cr.z };
    const speed = moved / Math.max(dt, 1e-3);
    this.phase += speed * dt * 4.2;
    const swing = Math.min(0.6, speed * 0.18) * Math.sin(this.phase);
    const L = this.limbs;
    if (L['leg-l']) L['leg-l'].rotation.x = swing;
    if (L['leg-r']) L['leg-r'].rotation.x = -swing;
    if (L['arm-l']) L['arm-l'].rotation.x = -swing * 0.7;
    if (L['arm-r']) L['arm-r'].rotation.x = swing * 0.7;
    // waiting creatures breathe: a slow rise of the shoulders
    const waiting = cr.state === 'ambush' || cr.state === 'stakeout' || cr.state === 'area';
    g.scale.y = 1 + (waiting ? Math.sin(performance.now() / 600) * 0.012 : 0);
    this.eyes.intensity = cr.awake ? (cr.state === 'chase' ? 0.8 : 0.4) : 0.05;
  }
}
