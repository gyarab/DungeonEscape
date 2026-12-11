// The held torch (ART-002): a real flame from the ClaudeTextures fire effect (fire.js, copied
// unchanged) drives the explorer's light. Putting out: a gust with two sharp shakes of the
// hand, embers and smoke; lighting: three flint strikes, the third catches. A torch set down
// reappears in its current state without replaying an animation.
import * as THREE from '../../vendor/three.module.js';
import { loadModel } from './assets.js';
import { plain } from './textures.js';
import { FLOOR_H } from '../core/grid.js';

let fireModule = null;
async function fireLib() {
  if (!fireModule) fireModule = await import('./fire.js').catch(() => null);
  return fireModule;
}
const pulse = (t, at) => (t > at ? Math.exp(-(t - at) * 14) : 0);
const ease = (a, b, x) => { const k = Math.min(1, Math.max(0, (x - a) / (b - a))); return k * k * (3 - 2 * k); };

function torchMesh(model) {
  const g = new THREE.Group();
  if (model) g.add(new THREE.Mesh(model.whole, model.material));
  else {
    const stick = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.025, 0.36, 8), plain(0x2a1c10));
    stick.position.y = 0.18; g.add(stick);
    const head = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.028, 0.07, 8), plain(0x1a1410));
    head.position.y = 0.37; g.add(head);
  }
  return g;
}
function crown(model) {
  if (!model) return new THREE.Vector3(0, 0.39, 0);
  const at = model.whole.attributes.position;
  let sx = 0, sz = 0, n = 0;
  for (let i = 0; i < at.count; i++) if (at.getY(i) > model.height * 0.92) { sx += at.getX(i); sz += at.getZ(i); n++; }
  return new THREE.Vector3(n ? sx / n : 0, model.height * 0.935, n ? sz / n : 0);
}

export class TorchView {
  static async create(world, sim) {
    const v = new TorchView();
    await v.init(world, sim);
    return v;
  }
  async init(world, sim) {
    this.world = world;
    const model = await loadModel('crypt-torch');
    this.model = model;
    const lib = await fireLib();
    this.lib = lib;
    // in the hand, as on the preview page's held view
    this.hand = new THREE.Group();
    this.hand.scale.setScalar(0.87);
    this.hand.position.set(0.26, -0.27, -0.48);
    this.held = torchMesh(model);
    this.held.position.set(0, -0.29, 0.015);
    this.held.rotation.z = -0.15;
    this.hand.add(this.held);
    world.camera.add(this.hand);
    this.anchor = new THREE.Object3D();
    this.anchor.position.copy(crown(model));
    this.held.add(this.anchor);
    world.camera.updateMatrixWorld(true);
    const lit = sim.player.lantern.lit;
    if (lib) {
      const out = new THREE.Vector3(-0.8, 0, -0.25).transformDirection(world.camera.matrixWorld);
      this.fire = lib.createFire(THREE, { anchor: this.anchor, scene: world.scene, scale: 0.87, out, lead: 0.42, strength: 0, smokeSize: 0.7 });
      this.fire.setLit(lit);
      if (model?.material && model.emissive) this.ember = lib.emberMaterial(THREE, model.material, model.emissive);
    }
    this.level = lit ? 1 : 0;
    this.time = 0;
    // set-down torch on the floor with its own light
    this.ground = torchMesh(model);
    this.ground.visible = false;
    this.groundAnchor = new THREE.Object3D();
    this.groundAnchor.position.copy(crown(model));
    this.ground.add(this.groundAnchor);
    world.root.add(this.ground);
    if (lib) {
      this.groundFire = lib.createFire(THREE, { anchor: this.groundAnchor, scene: world.scene, scale: 1, out: new THREE.Vector3(0, 0, 1), lead: 0.05, strength: 6.5 });
      this.groundFire.setLit(false);
    }
    // a small pool of real flames for wall torches; the nearest ones carry them
    this.wall = [];
    if (lib) for (let i = 0; i < 3; i++) {
      const holder = new THREE.Group();   // the static wall torch model is already there; this only carries the flame
      const anchor = new THREE.Object3D(); anchor.position.copy(crown(model)); holder.add(anchor);
      holder.visible = false; world.root.add(holder);
      const fire = lib.createFire(THREE, { anchor, scene: world.scene, scale: 1, out: new THREE.Vector3(0, 0, 1), lead: 0.05, strength: 4.5 });
      fire.setLit(true);
      this.wall.push({ holder, fire, slot: -1 });
    }
    this.statics = [];
    for (const wt of world.wallTorches ?? []) {
      const m = torchMesh(model);
      m.position.set(wt.x, 1.17, wt.z);
      m.rotation.y = wt.yaw;
      world.floors[wt.f]?.add(m);
      this.statics.push(m);
    }
  }

  onEvent(ev, sim, world) {
    if (!this.fire) return;
    if (ev.type === 'lantern') {
      if (ev.held === false || !sim.player.lantern.held) { this.groundFire?.[ev.lit ? 'ignite' : 'extinguish'](new THREE.Vector3(1, 0, 0)); return; }
      world.camera.updateMatrixWorld(true);
      if (ev.lit) this.fire.ignite();
      else this.fire.extinguish(new THREE.Vector3(-1, 0, 0).transformDirection(world.camera.matrixWorld));
    }
    if (ev.type === 'lanternSpot') {
      const lit = sim.player.lantern.lit;
      if (ev.cell >= 0) {
        const c = sim.level.center(ev.cell);
        this.ground.position.set(c.x + 0.25, c.f * FLOOR_H, c.z + 0.25);
        this.ground.rotation.z = 0.25;
        this.ground.visible = true;
        this.groundFire?.setLit(lit);
        this.hand.visible = false;
        this.fire.setLit(false);
      } else {
        this.ground.visible = false;
        this.groundFire?.setLit(false);
        this.hand.visible = true;
        this.fire.setLit(lit);   // reappears in its current state, no animation
      }
    }
  }

  pose(reduced) {
    const fire = this.fire;
    let x = 0.26, y = -0.27 + Math.sin(this.time * 2.8) * 0.004, turn = -0.15, tip = 0;
    if (!reduced && fire) {
      const clock = fire.clock;
      if (fire.state === 'lighting') {
        const t = clock - fire.lead, lift = ease(0, 0.38, clock) * (1 - ease(fire.lead + 1.4, fire.lead + 2.2, clock));
        const knock = pulse(t, 0) + pulse(t, 0.33) + pulse(t, 0.66);
        x -= 0.06 * lift; y -= 0.03 * lift + 0.012 * knock; turn += 0.5 * lift - 0.07 * knock; tip = -0.28 * lift;
      } else if (fire.state === 'dying') {
        // two sharp shakes that whip the flame off, keeping the head in view
        const swing = clock < 0.14 ? ease(0, 0.14, clock) : clock < 0.3 ? 1 - 0.3 * ease(0.14, 0.3, clock) : clock < 0.46 ? 0.7 + 0.3 * ease(0.3, 0.46, clock) : 1 - ease(0.46, 0.92, clock);
        y -= 0.05 * swing; turn -= 0.7 * swing; tip = 0.25 * swing;
      }
    }
    this.hand.position.set(x, y, -0.48);
    this.held.rotation.set(tip, 0, turn);
  }

  update(dt, sim, world) {
    this.time += dt;
    const p = sim.player;
    const b = world.settings.brightness ?? 1;
    this.hand.visible = p.lantern.held && !p.hidden && !p.peek;
    this.pose(world.settings.reducedMotion);
    const h = world.renderer.domElement.height;
    if (this.fire) {
      this.fire.update(dt, world.camera, h);
      this.ember?.set(this.fire.ember, this.time);
      this.level = p.lantern.held ? this.fire.level : 0;
      this.fire.exposure = Math.min(1, this.fire.level);
    } else this.level += ((p.lantern.lit && p.lantern.held ? 1 : 0) - this.level) * Math.min(1, dt * 4);
    this.groundFire?.update(dt, world.camera, h);
    // held: the flame is the player's light (17 x level)
    const base = sim.level.meta.lightsOn ? 4 : 0;
    world.playerLight.intensity = 17 * b * this.level + base * b;
    // wall torch flames on the nearest statics
    if (this.wall.length && world.wallTorches?.length) {
      const near = world.wallTorches.map((wt, i) => [i, wt.f === p.f ? Math.hypot(wt.x - p.x, wt.z - p.z) : 99]).sort((a, b2) => a[1] - b2[1]).slice(0, this.wall.length);
      near.forEach(([i, d], k) => {
        const slot = this.wall[k];
        const wt = world.wallTorches[i];
        if (d > 14) { slot.holder.visible = false; slot.fire.light.visible = false; return; }
        if (slot.slot !== i) {
          slot.slot = i;
          slot.holder.position.set(wt.x, wt.f * FLOOR_H + 1.17, wt.z);
          slot.holder.rotation.y = wt.yaw;
          slot.fire.setLit(true);
        }
        slot.holder.visible = true; slot.fire.light.visible = true;
        slot.fire.update(dt, world.camera, h);
      });
    }
  }
  dispose() {
    this.hand?.parent?.remove(this.hand);
  }
}
