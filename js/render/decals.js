// Floor and wall decals: claw marks (AI-008), locker scratches (AI-004), wet footprints (FND-002)
// and water ripples (MAP-003).
import * as THREE from '../../vendor/three.module.js';

function scratchTexture(pale) {
  const c = document.createElement('canvas'); c.width = c.height = 128;
  const x = c.getContext('2d');
  x.strokeStyle = pale ? 'rgba(235,225,205,0.95)' : 'rgba(150,150,145,0.75)';
  x.lineCap = 'round';
  for (let i = 0; i < 4; i++) {
    x.lineWidth = 3 + (i % 2);
    x.beginPath(); x.moveTo(30 + i * 18, 14 + i * 3); x.quadraticCurveTo(50 + i * 16, 64, 34 + i * 20, 116 - i * 4); x.stroke();
  }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
function printTexture() {
  const c = document.createElement('canvas'); c.width = c.height = 64;
  const x = c.getContext('2d'); x.fillStyle = 'rgba(10,20,22,0.7)';
  x.beginPath(); x.ellipse(32, 22, 9, 14, 0, 0, 7); x.fill(); x.beginPath(); x.ellipse(32, 48, 7, 9, 0, 0, 7); x.fill();
  return new THREE.CanvasTexture(c);
}

export class Decals {
  constructor(parent, level) {
    this.parent = parent; this.level = level;
    this.group = new THREE.Group(); parent.add(this.group);
    this.old = new THREE.MeshBasicMaterial({ map: scratchTexture(false), transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 });
    this.fresh = new THREE.MeshStandardMaterial({ map: scratchTexture(true), transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, emissive: 0x222018, roughness: 1 });
    this.printMat = new THREE.MeshBasicMaterial({ map: printTexture(), transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 });
    this.markMeshes = []; this.scratchMeshes = []; this.prints = new Map(); this.ripples = [];
  }
  plane(mat, size = 0.7) { return new THREE.Mesh(new THREE.PlaneGeometry(size, size), mat); }
  marks(sim) {
    for (const m of this.markMeshes) this.group.remove(m);
    this.markMeshes = [];
    const lvl = sim.level;
    for (const mark of sim.marks) {
      const c = lvl.center(mark.cell);
      const mat = mark.kind === 'fresh' ? this.fresh : this.old;
      const floor = this.plane(mat, 0.8);
      floor.rotation.x = -Math.PI / 2; floor.rotation.z = (mark.cell % 7) * 0.4;
      floor.position.set(c.x, c.f * 3.4 + 0.012, c.z);
      this.group.add(floor); this.markMeshes.push(floor);
      // and on the nearest wall
      const [x, y, f] = lvl.xyf(mark.cell);
      for (const [dx, dz, yaw] of [[1, 0, -Math.PI / 2], [-1, 0, Math.PI / 2], [0, 1, Math.PI], [0, -1, 0]]) {
        const n = lvl.id(x + dx, y + dz, f);
        if (lvl.walkable(n)) continue;
        const wall = this.plane(mat, 0.7);
        wall.position.set(c.x + dx * 0.495, f * 3.4 + 1.1, c.z + dz * 0.495);
        wall.rotation.y = yaw + Math.PI;
        this.group.add(wall); this.markMeshes.push(wall);
        break;
      }
    }
  }
  scratches(level, checked) {
    for (const m of this.scratchMeshes) this.group.remove(m);
    this.scratchMeshes = [];
    for (const hide of level.hides) {
      if (!checked[hide.index]) continue;
      const c = level.center(hide.id), e = level.center(hide.entrance);
      const dx = e.x - c.x, dz = e.z - c.z;
      const s = this.plane(this.old, 0.5);
      s.position.set(c.x + dx * 0.3, c.f * 3.4 + 1.25, c.z + dz * 0.3);
      s.rotation.y = Math.atan2(dx, dz);
      this.group.add(s); this.scratchMeshes.push(s);
    }
  }
  ripple(ev) {
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.05, 0.08, 20), new THREE.MeshBasicMaterial({ color: 0x8fb8b0, transparent: true, opacity: 0.6, depthWrite: false }));
    ring.rotation.x = -Math.PI / 2;
    ring.position.set(ev.x, ev.f * 3.4 - 0.05, ev.z);
    this.group.add(ring);
    this.ripples.push({ ring, t: 0 });
  }
  update(dt, sim) {
    // ripples are revealed by the lantern only: fade unless the explorer's light is near
    for (const r of this.ripples) {
      r.t += dt;
      r.ring.scale.setScalar(1 + r.t * 6);
      const d = Math.hypot(r.ring.position.x - sim.player.x, r.ring.position.z - sim.player.z);
      const seen = sim.player.lantern.lit && d < 7;
      r.ring.material.opacity = Math.max(0, 0.6 - r.t * 0.4) * (seen ? 1 : 0);
    }
    this.ripples = this.ripples.filter(r => { if (r.t > 1.6) { this.group.remove(r.ring); r.ring.geometry.dispose(); r.ring.material.dispose(); return false; } return true; });
    // footprints
    const live = new Set();
    for (const pr of sim.prints) {
      live.add(pr.cell);
      if (!this.prints.has(pr.cell)) {
        const m = this.plane(this.printMat, 0.3);
        m.rotation.x = -Math.PI / 2; m.rotation.z = -pr.yaw;
        m.position.set(pr.x, pr.f * 3.4 + 0.013, pr.z);
        this.group.add(m); this.prints.set(pr.cell, m);
      }
      this.prints.get(pr.cell).material.opacity = Math.max(0, 1 - (sim.t - pr.t) / 40);
    }
    for (const [cell, m] of this.prints) if (!live.has(cell)) { this.group.remove(m); this.prints.delete(cell); }
  }
}
