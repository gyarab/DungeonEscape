// Creature views: the owner's Hunter and Lurker models with a procedural gait, or a procedural
// figure when the models are missing. Sized against the player (MAP-005).
// Jointed models (thigh > shin > foot, upper arm > forearm > hand) are rigged bone by bone; older
// whole-limb models and the fallback figure swing rigid limbs. Either way the body's height comes
// from the legs' geometry each frame, so the longer (standing) leg's foot stays on the floor while
// the other knee folds through its swing. On top: a lean into the chase, hip sway and twist, elbows
// pumping, claws reaching for the player, a real crouch in ambush, looking around while searching,
// climbing hand over hand with knees and elbows, and a lunge on a capture.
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
    v.limbs = {}; v.joints = {};
    // the rig pivots at the hips and carries the bounce, lean, sway and twist; the inner group
    // holds the figure at its normal height below that pivot; the group places and turns it all
    v.rig = new THREE.Group();
    v.group.add(v.rig);
    const inner = new THREE.Group();
    v.rig.add(inner);
    if (model) {
      const parts = model.parts;
      if (parts.body && parts['leg-l-thigh'] && parts['arm-l-upper']) {
        // bones: each one a group at its joint, inside its parent bone, its mesh inside it
        const body = new THREE.Mesh(parts.body.geometry, model.material); body.position.copy(parts.body.pivot); inner.add(body);
        const made = {};
        for (const side of ['l', 'r']) for (const k of [`arm-${side}-upper`, `arm-${side}-fore`, `arm-${side}-hand`, `leg-${side}-thigh`, `leg-${side}-shin`, `leg-${side}-foot`]) {
          const P = parts[k]; if (!P) continue;
          const g = new THREE.Group(), par = made[P.parent];
          g.position.copy(P.pivot); if (par) g.position.sub(parts[P.parent].pivot);
          g.add(new THREE.Mesh(P.geometry, model.material));
          (par ?? inner).add(g); made[k] = g;
        }
        for (const side of ['l', 'r']) {
          v.limbs[`arm-${side}`] = made[`arm-${side}-upper`]; v.limbs[`leg-${side}`] = made[`leg-${side}-thigh`];
          v.joints[`arm-${side}`] = [made[`arm-${side}-fore`], made[`arm-${side}-hand`]];
          v.joints[`leg-${side}`] = [made[`leg-${side}-shin`], made[`leg-${side}-foot`]];
        }
        // bone lengths and resting angles (forward positive; models face +z): these figures stand
        // with bent legs, the knee well in front of the hip and the shin slanting back
        // (left and right legs are measured apart: the Hunter's are built differently)
        const hipRef = parts['leg-l-thigh'].pivot.y;
        const measure = side => {
          const H = parts[`leg-${side}-thigh`].pivot, K = parts[`leg-${side}-shin`].pivot, A = parts[`leg-${side}-foot`].pivot;
          const fg = parts[`leg-${side}-foot`].geometry; fg.computeBoundingBox();
          return {
            thigh: Math.hypot(H.y - K.y, K.z - H.z), shin: Math.hypot(K.y - A.y, A.z - K.z),
            t0: Math.atan2(K.z - H.z, H.y - K.y), s0: Math.atan2(A.z - K.z, K.y - A.y),
            top: hipRef - H.y, sole: -fg.boundingBox.min.y,   // hip below the reference; ankle above the sole
            toe: Math.max(0.05, fg.boundingBox.max.z),        // ankle to the tip of the toes
          };
        };
        v.legs = { l: measure('l'), r: measure('r') };
      } else if (parts.body) {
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
    // (the Keeper: one live lens in its gas mask, a dirty yellow-green, head thrust forward)
    const eyeColor = { hunter: 0xff5020, keeper: 0xb8f060 }[cr.kind] ?? 0xe8f0ff;
    v.eyes = new THREE.PointLight(eyeColor, 0.35, 2.5, 2);
    if (cr.kind === 'keeper') v.eyes.position.set(0.06, 1.58, 0.32);
    else v.eyes.position.set(0, 1.7, cr.kind === 'hunter' ? 0.25 : 0.2);
    inner.add(v.eyes);
    // hip height (for keeping the standing foot down) and which way "forward" bends this figure
    v.hip = Math.max(0.5, v.limbs['leg-l']?.position.y ?? 0.85);
    if (!v.legs) { const rigid = { thigh: v.hip, shin: 0, t0: 0, s0: 0, top: 0, sole: 0 }; v.legs = { l: rigid, r: rigid }; }   // one straight bone hip to floor
    inner.position.y = -v.hip; v.rig.position.y = v.hip; v.inner = inner;
    v.fwd = v.turn ? 1 : -1;
    v.gait = GAITS[cr.kind] ?? GAITS.hunter;
    v._v = new THREE.Vector3();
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

    // Angles below are "forward" angles: a thigh or upper arm swung forward is positive, a knee
    // or elbow bent is positive. toRot() turns them into this figure's rotation about x.
    const J = this.joints, LG = this.legs;
    let aL = 0, aR = 0, kL = 0, kR = 0, sL = 0, sR = 0, eL = 0, eR = 0, wL = 0, wR = 0, sway = 0, twist = 0, toeL = 0, toeR = 0;
    let onFloor = true;
    if (climbing) {
      // hand over hand: arms reach up alternately with the elbows working, knees come up to step
      this.climbT += dt * 5.5;
      const c = Math.sin(this.climbT);
      sL = 2.5 + 0.35 * c; sR = 2.5 - 0.35 * c;
      eL = 0.35 + 0.45 * (1 - c) / 2; eR = 0.35 + 0.45 * (1 + c) / 2;
      aL = 0.5 + 0.45 * c; aR = 0.5 - 0.45 * c;
      kL = 0.8 + 0.6 * c; kR = 0.8 - 0.6 * c;
      this.lean = ease(this.lean, 0.05, 6);
      onFloor = false;
    } else {
      this.phase += spd * dt * G.stride;
      const ph = this.phase;
      const amp = lerp(G.walkAmp, G.runAmp, run) * going;
      aL = amp * Math.sin(ph); aR = -aL;
      // the knee folds as the leg swings through (peak just after the foot leaves the floor) and
      // gives a little under the standing leg; more of both when running
      const kSwing = lerp(G.kneeWalk, G.kneeRun, run) * going, kStand = G.kneeBase + 0.12 * run * going;
      kL = kStand + kSwing * Math.max(0, Math.cos(ph - 0.6)) ** 1.5;
      kR = kStand + kSwing * Math.max(0, Math.cos(ph + Math.PI - 0.6)) ** 1.5;
      // heel lifts as the standing leg trails behind (toe-off)
      toeL = 0.35 * going * Math.max(0, -Math.sin(ph)) * Math.max(0, -Math.cos(ph));
      toeR = 0.35 * going * Math.max(0, Math.sin(ph)) * Math.max(0, Math.cos(ph));
      // arms counter-swing; elbows bend more as the arm comes forward and far more in a chase
      const arm = lerp(G.armWalk, G.armRun, run) * going;
      sL = -Math.sin(ph) * arm; sR = -sL;
      const eBase = G.elbowBase + G.elbowRun * run;
      eL = eBase + 0.35 * Math.max(0, sL); eR = eBase + 0.35 * Math.max(0, sR);
      // hands trail the swing a little
      wL = 0.12 * going * Math.sin(ph - 0.8); wR = -wL;
      sway = G.sway * going * Math.sin(ph);
      twist = G.twist * going * Math.sin(ph);
      // lean into the run; hunched base posture; lean over a capture
      this.lean = ease(this.lean, G.hunch + G.runLean * run + (waiting && going < 0.3 ? 0.08 : 0) + (lunging ? 0.35 : 0), 5);
    }
    // claws out when the explorer is within reach, and on a capture: arms come up and forward,
    // elbows nearly straight, wrists cocked back so the claws point at you, fingers twitching
    this.reach = ease(this.reach, lunging || near < 2.2 ? 1 : 0, lunging ? 14 : 6);
    if (this.reach > 0.01) {
      const r = this.reach;
      sL = lerp(sL, 0.95 + 0.12 * Math.sin(t * 9), r); sR = lerp(sR, 0.95 - 0.12 * Math.sin(t * 9 + 1), r);
      eL = lerp(eL, 0.2 + 0.1 * Math.sin(t * 7), r); eR = lerp(eR, 0.2 - 0.1 * Math.sin(t * 7 + 2), r);
      wL = lerp(wL, -0.45 + 0.15 * Math.sin(t * 13), r); wR = lerp(wR, -0.45 + 0.15 * Math.sin(t * 13 + 1.3), r);
    }
    // the Keeper drags a pipe in its right hand: that arm hangs back and low, barely swinging, and
    // only the left hand reaches for you
    if (G.pipe && !climbing) {
      sR = -0.18 + 0.05 * Math.sin(this.phase) * going; eR = 0.1; wR = 0.12;
      if (this.reach > 0.01) { sL = lerp(sL, 1.1 + 0.1 * Math.sin(t * 6), this.reach); eL = lerp(eL, 0.15, this.reach); }
    }
    // a real crouch while lying in wait: thighs forward, knees bent twice as far, feet flat
    this.crouch = ease(this.crouch, waiting && going < 0.3 ? 1 : 0, 3);
    const ca = 0.42 * this.crouch * (LG.l.shin > 0 ? 1 : 0.25);
    aL += ca; aR += ca; kL += 2 * ca; kR += 2 * ca;
    // standing still while searching: look around
    this.look = ease(this.look, searching && going < 0.4 ? 1 : 0, 2);
    const breathe = Math.sin(t * (waiting ? 1.6 : 2.2)) * (1 - going);

    // body height from the legs: the longer leg stands on the floor (each bone's angle is its
    // resting angle plus the swing; the shin also loses the knee bend)
    let drop = 0;
    if (onFloor && !J['leg-l']) {
      // how far below the hip reference each sole is; the deeper one is on the floor
      const depth = (g, a, k) => g.top + g.thigh * Math.cos(g.t0 + a) + g.shin * Math.cos(g.s0 + a - k) + g.sole;
      drop = Math.max(depth(LG.l, aL, kL), depth(LG.r, aR, kR)) - Math.max(depth(LG.l, 0, 0), depth(LG.r, 0, 0));
    }
    const toRot = a => -f * a;
    // thighs keep their angle against the vertical whatever the body's lean (or they dig in)
    if (L['leg-l']) L['leg-l'].rotation.x = toRot(aL) - f * this.lean;
    if (L['leg-r']) L['leg-r'].rotation.x = toRot(aR) - f * this.lean;
    // knee bends the shin back; the foot undoes the leg's angle so it stays flat, heel up at toe-off
    if (J['leg-l']) { J['leg-l'][0].rotation.x = toRot(-kL); J['leg-l'][1].rotation.x = toRot(kL - aL - toeL); }
    if (J['leg-r']) { J['leg-r'][0].rotation.x = toRot(-kR); J['leg-r'][1].rotation.x = toRot(kR - aR - toeR); }
    if (L['arm-l']) L['arm-l'].rotation.x = toRot(sL);
    if (L['arm-r']) L['arm-r'].rotation.x = toRot(sR);
    if (J['arm-l']) { J['arm-l'][0].rotation.x = toRot(eL); J['arm-l'][1].rotation.x = toRot(wL); }
    if (J['arm-r']) { J['arm-r'][0].rotation.x = toRot(eR); J['arm-r'][1].rotation.x = toRot(wR); }
    // arms splay a little when reaching; hang in otherwise
    if (L['arm-l']) L['arm-l'].rotation.z = 0.1 * this.reach;
    if (L['arm-r']) L['arm-r'].rotation.z = -0.1 * this.reach;
    rig.position.y = this.hip + drop + breathe * 0.008;
    rig.rotation.x = f * this.lean;
    rig.rotation.z = sway + Math.sin(t * 0.7) * 0.015 * (1 - going);   // idle weight shift
    rig.rotation.y = twist + this.look * 0.45 * Math.sin(t * 1.2);
    rig.scale.y = 1 + breathe * 0.01 * (waiting ? 1.4 : 1);
    if (onFloor && J['leg-l']) {
      // jointed: pose first, then measure where the soles ended up and stand the lower one on the
      // floor (exact under any lean, sway, twist or crouch)
      rig.position.y = this.hip;
      g.updateMatrixWorld(true);
      // a foot rolling onto its toes (toe-off) reaches lower by the toe's length times the roll
      const lowY = (side, toe) => { const ft = J[`leg-${side}`][1], lg = this.legs[side]; this._v.setFromMatrixPosition(ft.matrixWorld); g.worldToLocal(this._v); return this._v.y - lg.sole * Math.cos(toe) - lg.toe * Math.sin(toe); };
      rig.position.y += -Math.min(lowY('l', toeL), lowY('r', toeR)) + breathe * 0.004;
    }
    this.eyes.intensity = cr.awake ? (cr.state === 'chase' ? 0.7 + 0.25 * Math.sin(t * 14) : 0.4) : 0.05;
  }
}

// gait character per creature: the Hunter runs you down leaning in, arms pumping; the Lurker
// lumbers, hunched, swaying heavily with a longer stride and dangling arms
const GAITS = {
  hunter: { stride: 4.4, walkAmp: 0.4, runAmp: 0.62, armWalk: 0.45, armRun: 0.75, sway: 0.045, twist: 0.08, hunch: 0.04, runLean: 0.24,
    kneeBase: 0.05, kneeWalk: 0.75, kneeRun: 1.35, elbowBase: 0.25, elbowRun: 0.5 },
  keeper: { stride: 3.8, walkAmp: 0.34, runAmp: 0.5, armWalk: 0.3, armRun: 0.6, sway: 0.07, twist: 0.05, hunch: 0.2, runLean: 0.2,
    kneeBase: 0.1, kneeWalk: 0.65, kneeRun: 1.1, elbowBase: 0.2, elbowRun: 0.5, pipe: true },
  lurker: { stride: 3.6, walkAmp: 0.32, runAmp: 0.5, armWalk: 0.22, armRun: 0.45, sway: 0.1, twist: 0.05, hunch: 0.16, runLean: 0.16,
    kneeBase: 0.14, kneeWalk: 0.6, kneeRun: 1.0, elbowBase: 0.12, elbowRun: 0.4 },
};
