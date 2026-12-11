// Creature views: the owner's Hunter and Lurker models with a procedural gait, or a procedural
// figure when the models are missing. Sized against the player (MAP-005).
// The gait keeps the standing foot on the floor: legs are rigid from the hip, so the body dips by
// hip*(1-cos(swing)) each stride (otherwise it hovers mid-stride). On top: a lean into the chase,
// hip sway and twist, arms pumping or reaching for the player, crouching in ambush, looking
// around while searching, climbing hand over hand, and a lunge on a capture.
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
    // the rig pivots at the hips and carries the bounce, lean, sway and twist; the inner group
    // holds the figure at its normal height below that pivot; the group places and turns it all
    v.rig = new THREE.Group();
    v.group.add(v.rig);
    const inner = new THREE.Group();
    v.rig.add(inner);
    if (model) {
      const parts = model.parts;
      if (parts.body) {
        inner.add(new THREE.Mesh(parts.body.geometry, model.material));
        for (const k of ['arm-l', 'arm-r', 'leg-l', 'leg-r']) {
          if (!parts[k]) continue;
          const pv = new THREE.Group(); pv.position.copy(parts[k].pivot);
          pv.add(new THREE.Mesh(parts[k].geometry, model.material));
          inner.add(pv); v.limbs[k] = pv;
        }
      } else inner.add(new THREE.Mesh(model.whole, model.material));
      // models face +Z; the sim's yaw points -Z forward
      v.turn = Math.PI;
    } else {
      const skin = plain(cr.kind === 'hunter' ? 0x2a1410 : 0x38423e, 0.8);
      const body = new THREE.Mesh(new THREE.CapsuleGeometry(0.22, 0.9, 4, 8), skin); body.position.y = 1.0; inner.add(body);
      const head = new THREE.Mesh(new THREE.SphereGeometry(0.17, 10, 8), cr.kind === 'hunter' ? plain(0xc8b890) : plain(0x7a6a50)); head.position.y = 1.72; inner.add(head);
      for (const [k, x, y, h] of [['arm-l', 0.3, 1.45, 0.75], ['arm-r', -0.3, 1.45, 0.75], ['leg-l', 0.12, 0.85, 0.85], ['leg-r', -0.12, 0.85, 0.85]]) {
        const pv = new THREE.Group(); pv.position.set(x, y, 0);
        const limb = new THREE.Mesh(new THREE.CapsuleGeometry(0.06, h, 3, 6), skin); limb.position.y = -h / 2; pv.add(limb);
        inner.add(pv); v.limbs[k] = pv;
      }
      v.turn = 0;
    }
    // eyes: two small points, orange-red for the Hunter, cold white for the Lurker
    const eyeColor = cr.kind === 'hunter' ? 0xff5020 : 0xe8f0ff;
    v.eyes = new THREE.PointLight(eyeColor, 0.35, 2.5, 2);
    v.eyes.position.set(0, 1.7, cr.kind === 'hunter' ? 0.25 : 0.2);
    inner.add(v.eyes);
    // hip height (for keeping the standing foot down) and which way "forward" bends this figure
    v.hip = Math.max(0.5, v.limbs['leg-l']?.position.y ?? 0.85);
    inner.position.y = -v.hip; v.rig.position.y = v.hip; v.inner = inner;
    v.fwd = v.turn ? 1 : -1;
    v.gait = GAITS[cr.kind] ?? GAITS.hunter;
    v.phase = 0; v.prev = null; v.spd = 0; v.yaw = null; v.lean = 0; v.reach = 0; v.crouch = 0; v.look = 0; v.climbT = 0;
    return v;
  }
  update(dt, cr, sim, nearFloors) {
    const g = this.group, rig = this.rig, G = this.gait, L = this.limbs, f = this.fwd;
    const t = performance.now() / 1000;
    g.visible = nearFloors.has(cr.f) || Boolean(cr.climb);
    g.position.set(cr.x, cr.y, cr.z);
    // ease turns instead of snapping to the new heading
    const target = cr.yaw + this.turn;
    if (this.yaw == null) this.yaw = target;
    const dyaw = Math.atan2(Math.sin(target - this.yaw), Math.cos(target - this.yaw));
    this.yaw += dyaw * Math.min(1, dt * 10);
    g.rotation.y = this.yaw;
    // measured, smoothed ground speed (a teleport or floor change is not a stride)
    const moved = this.prev ? Math.hypot(cr.x - this.prev.x, cr.z - this.prev.z) : 0;
    this.prev = { x: cr.x, z: cr.z };
    const raw = moved > 1.5 ? 0 : moved / Math.max(dt, 1e-3);
    this.spd += (Math.min(8, raw) - this.spd) * Math.min(1, dt * 8);
    const spd = this.spd;
    const going = Math.min(1, spd / 0.5);                  // 0 standing .. 1 moving
    const run = Math.min(1, Math.max(0, (spd - 1.4) / 1.6)); // walk .. full chase
    const lerp = (a, b, k) => a + (b - a) * k;
    const ease = (cur, to, rate) => cur + (to - cur) * Math.min(1, dt * rate);

    const climbing = Boolean(cr.climb);
    const waiting = cr.state === 'ambush' || cr.state === 'stakeout' || cr.state === 'area';
    const searching = cr.state === 'search' || cr.state === 'investigate' || cr.state === 'check';
    const p = sim.player;
    const near = cr.state === 'chase' && p && p.f === cr.f ? Math.hypot(p.x - cr.x, p.z - cr.z) : 99;
    const lunging = sim.outcome === 'capture' && near < 2.5;

    let legL = 0, legR = 0, armL = 0, armR = 0, drop = 0, sway = 0, twist = 0;
    if (climbing) {
      // hand over hand: arms reach up alternately, legs step
      this.climbT += dt * 5.5;
      const c = Math.sin(this.climbT);
      armL = f * -(2.5 + 0.35 * c); armR = f * -(2.5 - 0.35 * c);
      legL = f * (0.55 + 0.45 * c); legR = f * (0.55 - 0.45 * c);
      this.lean = ease(this.lean, 0.05, 6);
    } else {
      this.phase += spd * dt * G.stride;
      const ph = this.phase;
      const amp = lerp(G.walkAmp, G.runAmp, run) * going;
      const th = amp * Math.sin(ph);
      legL = th; legR = -th;
      // the standing foot stays on the floor: the hip comes down as the legs spread
      drop = -this.hip * (1 - Math.cos(th));
      const arm = lerp(G.armWalk, G.armRun, run) * going;
      armL = -th / Math.max(amp, 1e-3) * arm; armR = -armL;
      sway = G.sway * going * Math.sin(ph);
      twist = G.twist * going * Math.sin(ph);
      // lean into the run; hunched base posture; crouch while lying in wait
      this.lean = ease(this.lean, G.hunch + G.runLean * run + (waiting && going < 0.3 ? 0.14 : 0) + (lunging ? 0.35 : 0), 5);
    }
    // claws out when the explorer is within reach, and on a capture
    this.reach = ease(this.reach, lunging || near < 2.2 ? 1 : 0, lunging ? 14 : 6);
    if (this.reach > 0.01) {
      const up = f * -0.95;
      armL = lerp(armL, up + 0.12 * Math.sin(t * 9), this.reach);
      armR = lerp(armR, up - 0.12 * Math.sin(t * 9 + 1), this.reach);
    }
    this.crouch = ease(this.crouch, waiting && going < 0.3 ? 1 : 0, 3);
    // standing still while searching: look around
    this.look = ease(this.look, searching && going < 0.4 ? 1 : 0, 2);
    const breathe = Math.sin(t * (waiting ? 1.6 : 2.2)) * (1 - going);

    // legs keep their angle against the vertical whatever the body's lean (or they dig in)
    if (L['leg-l']) L['leg-l'].rotation.x = legL - f * this.lean;
    if (L['leg-r']) L['leg-r'].rotation.x = legR - f * this.lean;
    if (L['arm-l']) L['arm-l'].rotation.x = armL;
    if (L['arm-r']) L['arm-r'].rotation.x = armR;
    // arms splay a little when reaching; hang in otherwise
    if (L['arm-l']) L['arm-l'].rotation.z = 0.1 * this.reach;
    if (L['arm-r']) L['arm-r'].rotation.z = -0.1 * this.reach;
    rig.position.y = this.hip + drop - 0.07 * this.crouch + breathe * 0.008;
    rig.rotation.x = f * this.lean;
    rig.rotation.z = sway + Math.sin(t * 0.7) * 0.015 * (1 - going);   // idle weight shift
    rig.rotation.y = twist + this.look * 0.45 * Math.sin(t * 1.2);
    rig.scale.y = 1 + breathe * 0.01 * (waiting ? 1.4 : 1);
    this.eyes.intensity = cr.awake ? (cr.state === 'chase' ? 0.7 + 0.25 * Math.sin(t * 14) : 0.4) : 0.05;
  }
}

// gait character per creature: the Hunter runs you down leaning in, arms pumping; the Lurker
// lumbers, hunched, swaying heavily with a longer stride and dangling arms
const GAITS = {
  hunter: { stride: 4.4, walkAmp: 0.4, runAmp: 0.62, armWalk: 0.45, armRun: 0.95, sway: 0.045, twist: 0.08, hunch: 0.04, runLean: 0.24 },
  lurker: { stride: 3.6, walkAmp: 0.32, runAmp: 0.5, armWalk: 0.22, armRun: 0.45, sway: 0.1, twist: 0.05, hunch: 0.16, runLean: 0.16 },
};
