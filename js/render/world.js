// The 3D view of a level (TECH-002, MAP-005, ART-001, ART-002). Builds instanced wall, floor
// and ceiling chunks per floor, props, doors, hiding fixtures and creatures, then follows the
// simulation each frame. Every owner model has a procedural fallback.
import * as THREE from '../../vendor/three.module.js';
import { T, FLOOR_H, WALL_H } from '../core/grid.js';
import { THEMES } from '../maps/themes.js';
import { loadManifest, loadModel, hasModel, disposeAll } from './assets.js';
import { styleMaterials, plain, proceduralMaterial, disposeTextures } from './textures.js';
import { TorchView } from './torch.js';
import { CreatureView } from './creatures.js';
import { Decals } from './decals.js';

const DIRS = [{ dx: 1, dz: 0, yaw: -Math.PI / 2 }, { dx: -1, dz: 0, yaw: Math.PI / 2 }, { dx: 0, dz: 1, yaw: Math.PI }, { dx: 0, dz: -1, yaw: 0 }];
const CHUNK = 8;
const OPEN_TYPES = new Set([T.FLOOR, T.DOOR, T.WATER, T.GRATE, T.STAIR, T.LADDER, T.HIDE, T.BLOCK, T.LOCKED, T.SECRET, T.RUBBLE, T.GATE, T.SHUTTER, T.EXIT, T.BARRICADE, T.NARROW, T.WALKWAY]);
const PICKUP_MODELS = { key: 'key', bronzeKey: 'key-bronze', oil: 'oil-flask', stones: 'stone-throw', potionSpeed: 'potion-speed', potionInvis: 'potion-invisible', mapReveal: 'map-fragment', fuse: 'service-fuse', mirror: 'inspection-mirror', relic: 'castle-candle', serviceKey: 'service-key' };
const FIXTURES = {
  breaker: { model: 'service-breaker', wall: true, y: 0.9, size: [0.4, 0.5, 0.15], color: 0x5a6068 },
  terminal: { model: 'service-terminal', wall: true, size: [0.6, 1.1, 0.4], color: 0x3a4048, light: 0x60c0a0 },
  camera: { model: 'service-camera', wall: true, hang: true, size: [0.2, 0.15, 0.3], color: 0x2a2a2a },
  pump: { model: 'cistern-pump', size: [0.8, 1.2, 0.8], color: 0x4a3a2a },
  bell: { model: 'tower-bell', hang: true, shape: 'cyl', open: true, size: [0.9, 0.8, 0.9], color: 0x8a6a2a, metal: 0.9, rough: 0.35 },
  cage: { model: 'maintenance-cage', size: [0.7, 1.2, 0.7], color: 0x3a3530, bars: true, metal: 0.6 },
  crank: { model: 'foundry-crank', size: [0.57, 1.04, 0.48], color: 0x50463a },
  vault: { model: 'archive-vault', wall: true, size: [0.8, 1.4, 0.3], color: 0x403a34, bars: true },
  relay: { model: 'archive-relay', wall: true, y: 0.6, size: [0.5, 0.8, 0.3], color: 0x34383c, light: 0x5080ff, glow: 0x203060 },
  grille: { model: 'observation-grille', wall: true, y: 1.2, size: [0.5, 0.35, 0.06], color: 0x2c2c2c, bars: true, metal: 0.7 },
  note: { model: 'field-log', wall: true, y: 1.1, size: [0.3, 0.2, 0.02], color: 0xc8b890 },
};
const PICKUP_COLORS = { key: 0xd8a830, bronzeKey: 0x8a5a2a, oil: 0x5a4020, stones: 0x777770, potionSpeed: 0xc04a20, potionInvis: 0x4060c0, mapReveal: 0xc8b890, fuse: 0x707a80, mirror: 0x9aa0a8, relic: 0xc0a060 };

export class World {
  constructor(canvas, settings) {
    this.canvas = canvas;
    this.settings = settings;
    const mobile = matchMedia('(pointer: coarse)').matches;
    this.mobile = mobile;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: !mobile, powerPreference: 'high-performance', preserveDrawingBuffer: false });
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.pixelCap = mobile ? 1.25 : 1.6;     // capped pixel ratio (TECH-002)
    this.renderer.setPixelRatio(Math.min(devicePixelRatio || 1, this.pixelCap));
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(72, 1, 0.035, 40);
    this.camera.rotation.order = 'YXZ';
    this.scene.add(this.camera);
    this.hemi = new THREE.HemisphereLight(0xa6adb7, 0x4d3e35, 0.67);
    this.scene.add(this.hemi);
    this.fill = new THREE.DirectionalLight(0x809ca5, 0.25);
    this.fill.position.set(-3, 7, 4);
    this.scene.add(this.fill);
    // the explorer's light: driven by the held torch's flame (ART-002)
    this.playerLight = new THREE.PointLight(0xffbd89, 17, 10, 1.7);
    this.playerLight.position.set(0.22, -0.15, -0.10);
    this.camera.add(this.playerLight);
    this.floors = [];
    this.dynamic = [];
    this.time = 0;
    this.shake = 0;
    this.resize();
    addEventListener('resize', () => this.resize());
  }
  endSplit() { this.split = null; if (this.opCamera) { this.scene.remove(this.opCamera); this.opCamera = null; } this.resize(); }
  // adaptive resolution on phones (TECH-002, UX-005): drop the pixel ratio when frames run slow,
  // win it back when there is headroom. Checked every two seconds so it never flickers.
  adapt(dt) {
    const a = this.adaptive ??= { t: 0, n: 0, sum: 0, ratio: Math.min(devicePixelRatio || 1, this.pixelCap) };
    a.t += dt; a.n++; a.sum += dt;
    if (a.t < 2) return;
    const avg = a.sum / a.n; a.t = a.sum = a.n = 0;
    const cap = Math.min(devicePixelRatio || 1, this.pixelCap);
    let r = a.ratio;
    if (avg > 1 / 40 && r > 0.6) r = Math.max(0.6, r - 0.15);
    else if (avg < 1 / 56 && r < cap) r = Math.min(cap, r + 0.1);
    if (r !== a.ratio) { a.ratio = r; this.renderer.setPixelRatio(r); this.resize(); }
  }
  resize() {
    const w = this.canvas.clientWidth || innerWidth, h = this.canvas.clientHeight || innerHeight;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
  }

  async build(level, sim) {
    this.clear();
    await loadManifest();
    this.level = level; this.sim = sim;
    this.root = new THREE.Group();
    this.scene.add(this.root);
    const themes = (level.meta.themes ?? ['dungeon']).map(t => THEMES[t] ?? THEMES.dungeon);
    this.themes = themes;
    this.floorThemes = [];
    for (let f = 0; f < level.floors; f++) {
      const theme = themes[Math.min(f, themes.length - 1)];
      this.floorThemes.push(theme);
      const group = new THREE.Group();
      group.position.y = f * FLOOR_H;
      this.root.add(group);
      this.floors.push(group);
      await this.buildFloor(level, f, theme, group);
    }
    this.doors = new Map();
    await this.buildMechanisms(level);
    await this.buildEntities(sim);
    this.creatureViews = await Promise.all(sim.creatures.map(c => CreatureView.create(c, this.root)));
    this.survivorView = null;
    if (sim.survivor) {
      const m = await loadModel('worker');
      const g = new THREE.Group();
      if (m) g.add(new THREE.Mesh(m.whole, m.material));
      else { const b = new THREE.Mesh(new THREE.CapsuleGeometry(0.2, 1.1, 4, 8), plain(0x6a5a40)); b.position.y = 0.75; g.add(b); }
      this.root.add(g); this.survivorView = g;
    }
    this.torch = await TorchView.create(this, sim);
    this.decals = new Decals(this.root, level);
    this.decals.scratches(level, sim.model.checked ?? {});
    this.applyTheme(sim.player.f);
  }

  applyTheme(f) {
    const th = this.floorThemes[f] ?? this.floorThemes[0];
    const b = this.settings.brightness ?? 1;
    const dark = this.sim?.powerDark ? 0.55 : 1;
    this.scene.background = new THREE.Color(th.fog);
    this.scene.fog = new THREE.FogExp2(th.fog, th.density * (this.sim?.level.meta.lightsOn ? 0.7 : 1));
    this.hemi.color.setHex(th.sky); this.hemi.groundColor.setHex(th.ground);
    this.hemi.intensity = 0.67 * b * dark * (this.sim?.level.meta.lightsOn ? 1.6 : 1);
    this.playerLight.color.setHex(th.warmth);
    this.currentTheme = f;
  }

  open(level, id) { return OPEN_TYPES.has(level.type[id]) || level.marks.get(id)?.alcove; }

  async buildFloor(level, f, theme, group) {
    const mats = styleMaterials(theme);
    const wallModel = await loadModel(theme.wall);
    const floorModel = await loadModel(theme.floor);
    const wallGeo = wallModel?.whole ?? new THREE.BoxGeometry(0.997, WALL_H, 0.075);
    const wallMat = wallModel?.material ?? mats.wall;
    // the owner's mixable wall variants (-b, -c) share the panel slot
    const variants = [];
    if (wallModel) for (const suffix of ['-b', '-c']) if (hasModel(theme.wall + suffix)) { const v = await loadModel(theme.wall + suffix); if (v) variants.push(v); }
    const ceilModel = theme.ceilingModel && hasModel(theme.ceilingModel) ? await loadModel(theme.ceilingModel) : null;
    const floorGeo = floorModel?.whole ?? (() => { const g = new THREE.BoxGeometry(0.997, 0.045, 0.997); g.translate(0, -0.0325, 0); return g; })();
    const floorMat = floorModel?.material ?? mats.floor;
    let ceilGeo = new THREE.PlaneGeometry(1.02, 1.02); ceilGeo.rotateX(Math.PI / 2);
    let ceilMat = mats.ceiling;
    if (ceilModel) {
      // a ceiling tile is modelled face up: turn it over so its face hangs down at the ceiling
      ceilGeo = ceilModel.whole.clone(); ceilGeo.rotateX(Math.PI); ceilGeo.computeBoundingBox(); ceilGeo.translate(0, -ceilGeo.boundingBox.min.y, 0);
      ceilMat = ceilModel.material;
    }
    // dark rock behind the panels (diagonal corners too), so a gap between uneven panels shows rock, not sky
    const blockGeo = new THREE.BoxGeometry(0.84, WALL_H + 0.3, 0.84);
    const blockMat = plain(0x120f0d);
    // dark backing just above the ceiling tiles hides gaps between them and at the wall tops
    const backGeo = new THREE.PlaneGeometry(1.2, 1.2).rotateX(Math.PI / 2);
    // uneven organic panels (cave rock) overlap their neighbours more
    const organic = theme.style === 'cave';
    const panelW = organic ? 1.12 : 1.03, panelH = organic ? 1.04 : 1;
    const chunks = new Map();
    const chunk = (x, y) => {
      const k = `${Math.floor(x / CHUNK)},${Math.floor(y / CHUNK)}`;
      if (!chunks.has(k)) chunks.set(k, { walls: [], floors: [], ceils: [], backs: [], blocks: [], water: [] });
      return chunks.get(k);
    };
    const m = new THREE.Matrix4(), q = new THREE.Quaternion(), s = new THREE.Vector3(), p = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0);
    const filled = new Set();
    const links = level.meta.links ?? {};
    const shaftBottom = new Set(), shaftTop = new Set();
    for (const [a, b] of Object.values(links)) { const [lo, hi] = level.xyf(a)[2] < level.xyf(b)[2] ? [a, b] : [b, a]; shaftBottom.add(lo); shaftTop.add(hi); }
    for (const [a, list] of level.links) for (const l of list) { if (level.xyf(l.to)[2] > level.xyf(a)[2]) { shaftBottom.add(a); shaftTop.add(l.to); } }
    for (let y = 0; y < level.h; y++) for (let x = 0; x < level.w; x++) {
      const id = level.id(x, y, f);
      if (!this.open(level, id) || level.type[id] === T.VOID) continue;
      const ch = chunk(x, y);
      const t = level.type[id];
      if (!shaftTop.has(id)) {
        if (t === T.WATER) ch.water.push([x, y]);
        else ch.floors.push(m.compose(p.set(x + 0.5, 0, y + 0.5), q.identity(), s.set(1.03, 1, 1.03)).clone());
      }
      if (!shaftBottom.has(id)) {
        ch.ceils.push(m.compose(p.set(x + 0.5, WALL_H - 0.004, y + 0.5), q.identity(), s.set(1.09, 1, 1.09)).clone());   // overlaps the wall tops: no seam
        ch.backs.push(new THREE.Matrix4().makeTranslation(x + 0.5, WALL_H + 0.06, y + 0.5));
      }
      // rock blocks on every closed neighbour, diagonals included (inside corners)
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
        if (!dx && !dy) continue;
        const nx = x + dx, ny = y + dy;
        const n = level.inside(nx, ny, f) ? level.id(nx, ny, f) : -1;
        const key = n >= 0 ? n : `${nx},${ny}`;
        if ((n >= 0 && this.open(level, n)) || filled.has(key)) continue;
        filled.add(key);
        ch.blocks.push(new THREE.Matrix4().makeTranslation(nx + 0.5, (WALL_H + 0.3) / 2 - 0.05, ny + 0.5));
      }
      for (const d of DIRS) {
        const nx = x + d.dx, ny = y + d.dz;
        const n = level.inside(nx, ny, f) ? level.id(nx, ny, f) : -1;
        if (n >= 0 && this.open(level, n)) continue;
        // panel sits in front of the rock block, overlapping its neighbours; ends stretch at outside corners
        const sideX = -d.dz, sideZ = d.dx;
        let extA = 0, extB = 0;
        for (const [sign, set] of [[1, v => (extA = v)], [-1, v => (extB = v)]]) {
          const sx = x + sideX * sign, sz = y + sideZ * sign;
          const side = level.inside(sx, sz, f) ? level.id(sx, sz, f) : -1;
          const diag = level.inside(sx + d.dx, sz + d.dz, f) ? level.id(sx + d.dx, sz + d.dz, f) : -1;
          if (side >= 0 && this.open(level, side) && diag >= 0 && this.open(level, diag)) set(0.085);
        }
        const width = panelW + extA + extB, shift = (extA - extB) / 2;
        q.setFromAxisAngle(up, d.yaw);
        const off = 0.54;
        p.set(x + 0.5 + d.dx * off + sideX * shift, WALL_H / 2, y + 0.5 + d.dz * off + sideZ * shift);
        ch.walls.push(m.compose(p, q, s.set(width / 1.0, panelH, 1)).clone());
      }
    }
    const waterMat = new THREE.MeshStandardMaterial({ color: 0x0d1d1c, roughness: 0.08, metalness: 0, transparent: true, opacity: 0.86 });
    const bedMat = plain(0x1b2220);
    for (const ch of chunks.values()) {
      // spread wall panels over the base model and its variants by a stable hash of position
      const wallSets = [[[], wallGeo, wallMat], ...variants.map(v => [[], v.whole, v.material])];
      for (const mx of ch.walls) { const e = mx.elements; const h = Math.abs(Math.floor(e[12] * 7.31 + e[14] * 3.17 + e[13])) % (variants.length * 2 + 2); wallSets[h < 2 ? 0 : 1 + ((h - 2) >> 1)][0].push(mx); }
      for (const [list, geo, mat] of [...wallSets, [ch.floors, floorGeo, floorMat], [ch.ceils, ceilGeo, ceilMat], [ch.backs, backGeo, blockMat], [ch.blocks, blockGeo, blockMat]]) {
        if (!list.length) continue;
        const im = new THREE.InstancedMesh(geo, mat, list.length);
        list.forEach((mx, i) => im.setMatrixAt(i, mx));
        im.computeBoundingSphere();
        if (list === ch.ceils || list === ch.backs) im.userData.ceiling = true;
        if (geo === ceilGeo) im.userData.ceiling = true;
        group.add(im);
      }
      if (ch.water.length) {
        const bed = new THREE.InstancedMesh(new THREE.BoxGeometry(1.02, 0.05, 1.02), bedMat, ch.water.length);
        const surf = new THREE.InstancedMesh(new THREE.PlaneGeometry(1.02, 1.02).rotateX(-Math.PI / 2), waterMat, ch.water.length);
        ch.water.forEach(([x, y], i) => {
          bed.setMatrixAt(i, new THREE.Matrix4().makeTranslation(x + 0.5, -0.3, y + 0.5));
          surf.setMatrixAt(i, new THREE.Matrix4().makeTranslation(x + 0.5, -0.06, y + 0.5));
        });
        bed.computeBoundingSphere(); surf.computeBoundingSphere();
        surf.userData.water = true;
        group.add(bed, surf);
        (this.waterMeshes ??= []).push(surf);
      }
    }
    // stair and ladder shafts
    for (const id of shaftBottom) if (level.xyf(id)[2] === f) group.add(await this.shaft(level, id, theme, mats));
    // rooms: centrepiece, table items, chairs and wall props (MAP-006)
    for (const r of (level.meta.rooms ?? []).filter(r => r.f === f)) await this.furnishRoom(level, r, theme, group);
    // decoration alcoves and hiding fixtures
    const rr = mulberry(level.meta.seed ?? 1, f);
    for (const [id, mark] of level.marks) {
      if (level.xyf(id)[2] !== f || !mark.alcove) continue;
      const prop = theme.props[Math.floor(rr() * theme.props.length)];
      const obj = await this.prop(prop, rr);
      if (obj) { const [x, y] = level.xyf(id); const [ex, ey] = level.xyf(mark.entrance); obj.position.set(x + 0.5 - (ex - x) * 0.12, 0.01, y + 0.5 - (ey - y) * 0.12); obj.rotation.y = Math.atan2(ex - x, ey - y); group.add(obj); }
    }
    for (const hide of level.hides) {
      if (level.xyf(hide.id)[2] !== f) continue;
      group.add(await this.hideFixture(level, hide, theme));
    }
    for (const d of level.meta.def?.decor ?? []) if (d.at[2] === f) { const obj = await this.decor(level, d); if (obj) group.add(obj); }
    // tube lights under the ceiling of a lamp-lit theme, along the corridors (glow only; they flicker)
    if (theme.lamp) {
      const strip = hasModel('plant-striplight') ? await loadModel('plant-striplight') : null;
      if (strip) for (let y = 1; y < level.h - 1; y++) for (let x = 1; x < level.w - 1; x++) {
        const id = level.id(x, y, f);
        if (!level.walkable(id) || level.type[id] === T.STAIR || level.type[id] === T.LADDER || (x * 5 + y * 11 + f * 3) % 9 !== 0) continue;
        const alongX = this.open(level, level.id(x - 1, y, f)) || this.open(level, level.id(x + 1, y, f));
        const m = new THREE.Mesh(strip.whole, strip.material.clone());
        m.position.set(x + 0.5, WALL_H - strip.height - 0.02, y + 0.5);
        m.rotation.y = alongX ? 0 : Math.PI / 2;
        group.add(m);
        (this.flickerLamps ??= []).push({ mesh: m, f, x: x + 0.5, z: y + 0.5, kind: 'tube', seed: x * 13 + y * 7 + f * 31 });
      }
    }
    // wall-mounted torches (only the nearest few carry real lights)
    this.wallTorches ??= [];
    let count = 0;
    for (let y = 1; y < level.h - 1; y++) for (let x = 1; x < level.w - 1; x++) {
      const id = level.id(x, y, f);
      if (level.type[id] !== T.FLOOR || (x * 7 + y * 13 + f * 5) % 23 !== 0) continue;
      const d = DIRS.find(d => !this.open(level, level.id(x + d.dx, y + d.dz, f)));
      if (!d) continue;
      this.wallTorches.push({ x: x + 0.5 + d.dx * 0.47, z: y + 0.5 + d.dz * 0.47, f, yaw: d.yaw + Math.PI, out: new THREE.Vector3(-d.dx, 0, -d.dz), lamp: theme.lamp && hasModel(theme.lamp) ? theme.lamp : null, cx: x + 0.5, cz: y + 0.5, dx: d.dx, dz: d.dz });
      count++;
    }
    void count;
  }

  async shaft(level, id, theme, mats) {
    const g = new THREE.Group();
    const [x, y] = level.xyf(id);
    const isLadder = level.type[id] === T.LADDER;
    // shaft walls between the two floors
    // faced into the shaft and drawn from both sides, so a climber sees them (they used to face outward)
    const stone = mats.shaftWall ??= Object.assign(mats.wall.clone(), { side: THREE.DoubleSide });
    for (const d of DIRS) {
      const wall = new THREE.Mesh(new THREE.PlaneGeometry(1.02, FLOOR_H - WALL_H + 0.12), stone);
      wall.position.set(x + 0.5 + d.dx * 0.5, WALL_H + (FLOOR_H - WALL_H) / 2, y + 0.5 + d.dz * 0.5);
      wall.rotation.y = d.yaw;
      g.add(wall);
    }
    if (isLadder) {
      const model = await loadModel(level.meta.ladderModel ?? 'ladder-wood');
      const side = DIRS.find(d => !this.open(level, level.id(x + d.dx, y + d.dz, level.xyf(id)[2]))) ?? DIRS[0];
      for (let i = 0; i < 4; i++) {
        const piece = model ? new THREE.Mesh(model.whole, model.material) : this.procLadder();
        piece.position.set(x + 0.5 + side.dx * 0.42, i * 0.95, y + 0.5 + side.dz * 0.42);
        piece.rotation.y = side.yaw;
        g.add(piece);
      }
    } else {
      // spiral stone steps around a post
      const stepMat = mats.floor, post = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, FLOOR_H, 8), plain(0x3a3430));
      post.position.set(x + 0.5, FLOOR_H / 2, y + 0.5); g.add(post);
      const steps = 14;
      for (let i = 0; i < steps; i++) {
        const step = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.06, 0.2), stepMat);
        const a = i / steps * Math.PI * 2;
        step.position.set(x + 0.5 + Math.cos(a) * 0.27, (i + 1) / steps * FLOOR_H - 0.03, y + 0.5 + Math.sin(a) * 0.27);
        step.rotation.y = -a;
        g.add(step);
      }
    }
    return g;
  }
  procLadder() {
    const g = new THREE.Group(), wood = plain(0x3a2a1a);
    for (const sx of [-0.2, 0.2]) { const r = new THREE.Mesh(new THREE.BoxGeometry(0.04, 1, 0.04), wood); r.position.set(sx, 0.5, 0); g.add(r); }
    for (let i = 0; i < 4; i++) { const r = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.03, 0.03), wood); r.position.set(0, 0.12 + i * 0.25, 0); g.add(r); }
    g.rotation.y = Math.PI / 2;
    const w = new THREE.Group(); w.add(g); return w;
  }

  // a side map's set piece: on a blocked cell or the floor, or against the nearest wall
  async decor(level, d) {
    const model = await loadModel(d.model);
    if (!model) return null;
    const [x, y, f] = d.at;
    const g = new THREE.Group();
    g.add(new THREE.Mesh(model.whole, model.material));
    const wallD = d.wall ? DIRS.find(w => !this.open(level, level.id(x + w.dx, y + w.dz, f))) : null;
    if (wallD) {
      const back = 0.5 - (model.depth ?? 0.3) / 2 - 0.01;
      g.position.set(x + 0.5 + wallD.dx * back, model.info?.fixedAt ?? 0, y + 0.5 + wallD.dz * back);
      g.rotation.y = Math.atan2(-wallD.dx, -wallD.dz);
    } else {
      g.position.set(x + 0.5, 0, y + 0.5);
      g.rotation.y = d.yaw ?? 0;
    }
    return g;
  }

  async prop(name, rr = Math.random) {
    const model = name ? await loadModel(name) : null;
    if (model) {
      const g = new THREE.Group();
      g.add(new THREE.Mesh(model.whole, model.material));
      g.userData.model = model;
      return g;
    }
    // procedural stand-ins
    const g = new THREE.Group();
    const wood = plain(0x2a1e14), stone = plain(0x4a4440);
    if (name?.includes('barrel')) { const b = new THREE.Mesh(new THREE.CylinderGeometry(0.27, 0.27, 0.82, 12), wood); b.position.y = 0.41; g.add(b); }
    else if (name?.includes('pillar')) { const b = new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.17, 2.0, 10), stone); b.position.y = 1; g.add(b); }
    else if (name === 'boulder') { const b = new THREE.Mesh(new THREE.DodecahedronGeometry(0.3), plain(0x3a3e44)); b.position.y = 0.22; b.scale.y = 0.7; g.add(b); }
    else { const b = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.4, 0.4), name?.includes('vase') ? stone : wood); b.position.y = 0.2; b.rotation.y = rr() * 3; g.add(b); }
    return g;
  }

  async furnishRoom(level, r, theme, group) {
    const [cx, cy] = level.xyf(r.centre);
    const centreName = theme.centre && hasModel(theme.centre) ? theme.centre : null;
    let centre;
    if (centreName) centre = await this.prop(centreName);
    else {
      centre = new THREE.Group();
      if (theme.style === 'castle' || theme.style === 'crypt') {
        // procedural table on castle and crypt floors
        const wood = plain(0x22170f);
        const top = new THREE.Mesh(new THREE.BoxGeometry(0.75, 0.06, 0.6), wood); top.position.y = 0.72; centre.add(top);
        for (const [lx, lz] of [[-0.32, -0.25], [0.32, -0.25], [-0.32, 0.25], [0.32, 0.25]]) { const leg = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.7, 0.06), wood); leg.position.set(lx, 0.35, lz); centre.add(leg); }
      } else {
        const plinth = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.85, 0.55), plain(0x3d3a38)); plinth.position.y = 0.425; centre.add(plinth);
      }
    }
    centre.position.set(cx + 0.5, 0, cy + 0.5);
    group.add(centre);
    const isTable = !centreName || centreName.includes('table');
    if (isTable && (theme.style === 'castle' || theme.style === 'crypt')) {
      const h = centreName ? (await loadModel(centreName))?.height ?? 0.72 : 0.75;
      for (const [name, ox] of [['castle-candle', -0.15], ['castle-bottle', 0.14]]) {
        const it = await this.prop(name);
        if (it) { it.position.set(cx + 0.5 + ox, h, cy + 0.5 + 0.05); if (!it.userData.model) it.scale.setScalar(0.25); group.add(it); }
      }
      // chairs drawn up from the open cells beside the table
      for (const d of DIRS.slice(0, 2)) {
        const n = level.id(cx + d.dx, cy + d.dz, r.f);
        if (!level.walkable(n)) continue;
        const chair = await this.prop('castle-chair');
        if (chair) { chair.position.set(cx + 0.5 + d.dx * 0.62, 0, cy + 0.5 + d.dz * 0.62); chair.rotation.y = Math.atan2(-d.dx, -d.dz); if (!chair.userData.model) chair.scale.set(0.8, 1.6, 0.8); group.add(chair); }
      }
    }
    // other props against the room walls, about one wall cell in two, never before a doorway
    const doorCells = new Set();
    for (let y = r.y - 1; y <= r.y + r.h; y++) for (let x = r.x - 1; x <= r.x + r.w; x++) {
      if (x >= r.x && x < r.x + r.w && y >= r.y && y < r.y + r.h) continue;
      const id = level.id(x, y, r.f);
      if (level.walkable(id) || level.type[id] === T.DOOR) doorCells.add(`${x},${y}`);
    }
    const rr = mulberry(r.x * 31 + r.y * 17, r.f);
    let k = 0;
    for (let y = r.y; y < r.y + r.h; y++) for (let x = r.x; x < r.x + r.w; x++) {
      const edge = DIRS.find(d => { const nx = x + d.dx, ny = y + d.dz; return nx < r.x || ny < r.y || nx >= r.x + r.w || ny >= r.y + r.h; });
      if (!edge || level.type[level.id(x, y, r.f)] === T.BLOCK) continue;
      const nearDoor = DIRS.some(d => doorCells.has(`${x + d.dx},${y + d.dz}`));
      if (nearDoor || (k++ % 2)) continue;
      const name = theme.props[Math.floor(rr() * theme.props.length)];
      if (name === 'under-ornament' || name === 'crypt-bonfire') continue;
      const obj = await this.prop(name, rr);
      if (!obj) continue;
      const depth = obj.userData.model?.depth ?? 0.45;
      obj.position.set(x + 0.5 + edge.dx * (0.48 - depth / 2), 0.005, y + 0.5 + edge.dz * (0.48 - depth / 2));
      obj.rotation.y = Math.atan2(-edge.dx, -edge.dz);
      group.add(obj);
    }
  }

  async hideFixture(level, hide, theme) {
    const name = level.meta.hideModel ?? theme.hide;
    const model = await loadModel(name);
    const g = new THREE.Group();
    const [x, y] = level.xyf(hide.id), [ex, ey] = level.xyf(hide.entrance);
    const dx = ex - x, dz = ey - y;
    let doors = [];
    let depth = 0.5;
    if (model) {
      depth = model.depth;
      const parts = model.parts;
      if (parts.body) g.add(new THREE.Mesh(parts.body.geometry, model.material)); else g.add(new THREE.Mesh(model.whole, model.material));
      for (const key of ['door-l', 'door-r']) {
        const part = parts[key];
        if (!part) continue;
        const pivot = new THREE.Group();
        pivot.position.copy(part.pivot);
        pivot.add(new THREE.Mesh(part.geometry, model.material));
        pivot.userData.sign = key === 'door-l' ? -1 : 1;
        g.add(pivot); doors.push(pivot);
      }
    } else {
      const wood = plain(theme.style === 'industrial' ? 0x34443c : 0x241912);
      const body = new THREE.Mesh(new THREE.BoxGeometry(0.86, 1.94, 0.5), wood); body.position.y = 0.97; g.add(body);
      const slats = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.04, 0.02), plain(0x0a0807)); slats.position.set(0, 1.6, 0.26); g.add(slats);
    }
    g.position.set(x + 0.5 + dx * (0.5 - depth / 2 - 0.02) * -1 + dx * 0.0, 0, y + 0.5 - dz * (0.5 - depth / 2 - 0.02));
    // front faces the entrance, toward the approach (CORE-003)
    g.rotation.y = Math.atan2(dx, dz);
    g.userData = { hide, doors, open: 0 };
    (this.hideViews ??= new Map()).set(hide.index, g);
    return g;
  }

  async buildMechanisms(level) {
    for (let id = 0; id < level.size; id++) {
      const t = level.type[id];
      if (![T.DOOR, T.LOCKED, T.SECRET, T.SHUTTER, T.BARRICADE, T.GATE, T.EXIT].includes(t)) continue;
      const [x, y, f] = level.xyf(id);
      const group = this.floors[f];
      const theme = this.floorThemes[f];
      // passage axis: the door spans between rock. Count rock on each axis; on a tie, the axis
      // whose both ends are open is the passage
      const rock = (dx, dz) => !level.inside(x + dx, y + dz, f) || !this.open(level, level.id(x + dx, y + dz, f));
      const rockX = rock(-1, 0) + rock(1, 0), rockZ = rock(0, -1) + rock(0, 1);
      const alongZ = rockX !== rockZ ? rockX > rockZ : !rock(0, -1) && !rock(0, 1);
      const yaw = alongZ ? 0 : Math.PI / 2;
      const holder = new THREE.Group();
      holder.position.set(x + 0.5, 0, y + 0.5);
      holder.rotation.y = yaw;
      group.add(holder);
      let view = { holder, type: t, open: level.open[id], anim: level.open[id] };
      if (t === T.DOOR || t === T.LOCKED) {
        const name = theme.door && hasModel(theme.door) ? theme.door : theme.style === 'industrial' || theme.style === 'foundry' ? 'service-door' : 'door-wood';
        const model = await loadModel(name);
        if (model?.parts?.leaf) {
          if (model.parts.frame) holder.add(new THREE.Mesh(model.parts.frame.geometry, model.material));
          const pivot = new THREE.Group(); pivot.position.copy(model.parts.leaf.pivot);
          pivot.add(new THREE.Mesh(model.parts.leaf.geometry, model.material));
          if (model.parts.wheel) {   // the bulkhead door's wheel turns on its spindle as the door opens
            const wheel = new THREE.Group(); wheel.position.copy(model.parts.wheel.pivot).sub(model.parts.leaf.pivot);
            wheel.add(new THREE.Mesh(model.parts.wheel.geometry, model.material));
            pivot.add(wheel); view.wheel = wheel;
          }
          holder.add(pivot); view.leaf = pivot;
        } else {
          const pivot = new THREE.Group(); pivot.position.set(-0.45, 0, 0);
          const leaf = new THREE.Mesh(new THREE.BoxGeometry(0.9, 2.04, 0.07), proceduralMaterial('planks', 0x3a281a, { seed: 9 }));
          leaf.position.set(0.45, 1.02, 0); pivot.add(leaf); holder.add(pivot); view.leaf = pivot;
        }
        if (t === T.LOCKED) {
          const lock = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.14, 0.1), plain(0x8a5a2a, 0.5));
          lock.position.set(0.3, 1.05, 0.06); (view.leaf ?? holder).add(lock);
        }
      } else if (t === T.SECRET) {
        const slab = new THREE.Mesh(new THREE.BoxGeometry(1, WALL_H, 0.9), styleMaterials(theme).wall);
        slab.position.y = WALL_H / 2; holder.add(slab); view.slab = slab;
      } else if (t === T.SHUTTER) {
        // the operator's transfer gate (FND-004) uses its own model when the owner made one
        const gateName = level.meta.coopGate === id && hasModel('transfer-gate') ? 'transfer-gate' : 'service-shutter';
        const model = await loadModel(gateName);
        const moving = model?.parts?.curtain ?? model?.parts?.gate;
        if (moving) {
          if (model.parts.frame) holder.add(new THREE.Mesh(model.parts.frame.geometry, model.material));
          const c = new THREE.Group(); c.position.copy(moving.pivot); c.add(new THREE.Mesh(moving.geometry, model.material));
          holder.add(c); view.curtain = c;
        } else {
          const c = new THREE.Mesh(new THREE.BoxGeometry(0.95, 2.05, 0.06), proceduralMaterial('metal', 0x5a5f58)); c.position.y = 1.02; holder.add(c); view.curtain = c;
        }
      } else if (t === T.BARRICADE) {
        const intact = await loadModel('barricade'), fallen = await loadModel('barricade-collapsed');
        if (intact) { const m = new THREE.Mesh(intact.whole, intact.material); holder.add(m); view.planks = [m]; }
        else {
          const wood = proceduralMaterial('planks', 0x3a281a, { seed: 4 });
          for (let i = 0; i < 4; i++) { const plank = new THREE.Mesh(new THREE.BoxGeometry(1, 0.16, 0.06), wood); plank.position.set(0, 0.4 + i * 0.42, 0); plank.rotation.z = (i % 2 ? 0.25 : -0.2); holder.add(plank); }
          view.planks = holder.children.slice();
        }
        if (fallen) { const m = new THREE.Mesh(fallen.whole, fallen.material); holder.add(m); view.remains = m; m.visible = level.open[id] === 1; }
      } else if (t === T.GATE) {
        const model = await loadModel('portcullis');
        const plate = await loadModel('trap-plate');
        if (plate) { const pm = new THREE.Mesh(plate.whole, plate.material); pm.position.y = 0.005; holder.add(pm); }
        if (model?.parts?.gate) {
          if (model.parts.frame) holder.add(new THREE.Mesh(model.parts.frame.geometry, model.material));
          const gte = new THREE.Group(); gte.position.copy(model.parts.gate.pivot); gte.add(new THREE.Mesh(model.parts.gate.geometry, model.material));
          holder.add(gte); view.gate = gte;
        } else {
          const gte = new THREE.Group();
          for (let i = -2; i <= 2; i++) { const bar = new THREE.Mesh(new THREE.BoxGeometry(0.04, 2, 0.04), plain(0x2a2a2a, 0.6)); bar.position.set(i * 0.2, 1, 0); gte.add(bar); }
          holder.add(gte); view.gate = gte;
        }
        view.gateRest = view.gate.position.y;
      } else if (t === T.EXIT) {
        const arch = await loadModel('stone-arch');
        if (arch) holder.add(new THREE.Mesh(arch.whole, arch.material));
        const glow = new THREE.Mesh(new THREE.PlaneGeometry(0.85, 1.95), new THREE.MeshBasicMaterial({ color: 0x9fc4d8, fog: false }));
        // light from outside at the far end of the exit
        const ex = level.meta.spawn >= 0 ? level.xyf(level.meta.spawn) : [x, y + 1];
        const toward = new THREE.Vector3(x - ex[0], 0, y - ex[1]).normalize();
        glow.position.set(x + 0.5 + toward.x * 0.45, 1, y + 0.5 + toward.z * 0.45);
        glow.lookAt(x + 0.5 - toward.x, 1, y + 0.5 - toward.z);
        group.add(glow);
        const light = new THREE.PointLight(0x9fc4d8, 3, 5, 1.6); light.position.copy(glow.position); light.position.y = 1.4; group.add(light);
        view.light = light;
      }
      this.doors.set(id, view);
    }
  }

  async buildEntities(sim) {
    this.entityViews = new Map();
    this.mirrorModel = sim.player.inv.mirror ? await loadModel('inspection-mirror') : null;
    for (const e of sim.entities) {
      const [x, y, f] = this.level.xyf(e.cell);
      const group = this.floors[f];
      let obj = null;
      if (e.kind === 'lever') {
        const model = await loadModel('gate-lever');
        obj = new THREE.Group();
        const d = DIRS.find(d => !this.open(this.level, this.level.id(x + d.dx, y + d.dz, f))) ?? DIRS[0];
        if (model?.parts?.lever) {
          if (model.parts.mount) obj.add(new THREE.Mesh(model.parts.mount.geometry, model.material));
          const pv = new THREE.Group(); pv.position.copy(model.parts.lever.pivot); pv.add(new THREE.Mesh(model.parts.lever.geometry, model.material)); obj.add(pv); obj.userData.handle = pv;
        } else {
          const base = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.3, 0.06), plain(0x333333)); obj.add(base);
          const pv = new THREE.Group(); const h = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.35), plain(0x5a3a20)); h.position.y = 0.17; pv.add(h); obj.add(pv); obj.userData.handle = pv;
        }
        obj.position.set(x + 0.5 + d.dx * 0.44, 0.95, y + 0.5 + d.dz * 0.44);
        obj.rotation.y = d.yaw + Math.PI;
      } else if (PICKUP_MODELS[e.kind] || e.model) {
        const th = this.floorThemes[f] ?? {};
        const name = e.model ?? (e.kind === 'key' && th.key && hasModel(th.key) ? th.key : PICKUP_MODELS[e.kind]);
        const model = name ? await loadModel(name) : null;
        obj = new THREE.Group();
        if (model) obj.add(new THREE.Mesh(model.whole, model.material));
        else {
          const m = new THREE.Mesh(e.kind === 'key' ? new THREE.TorusGeometry(0.06, 0.018, 6, 12) : new THREE.BoxGeometry(0.12, 0.16, 0.12), plain(PICKUP_COLORS[e.kind] ?? 0xaaaaaa, 0.5, { emissive: PICKUP_COLORS[e.kind] ?? 0, emissiveIntensity: 0.25 }));
          obj.add(m);
        }
        obj.position.set(x + 0.5, e.kind === 'note' ? 1.2 : 1.0, y + 0.5);
        obj.userData.spin = e.kind !== 'note';
        if (e.kind === 'key') { const glow = new THREE.PointLight(0xffc860, 0.6, 2.2, 2); glow.position.y = 0.1; obj.add(glow); }
      }
      else if (FIXTURES[e.kind]) obj = await this.buildFixture(e, x, y, f);
      if (obj) { group.add(obj); this.entityViews.set(e.id, obj); }
    }
    // remains left at a campaign site by earlier visits (BFL-003)
    const snapped = (this.level.meta.remains ?? []).some(r => r.kind === 'wedge') ? await loadModel('door-wedge-snapped') : null;
    for (const r of this.level.meta.remains ?? []) {
      if (r.kind !== 'wedge' || !snapped) continue;
      const [x, y, f] = this.level.xyf(r.cell);
      const m = new THREE.Mesh(snapped.whole, snapped.material);
      m.position.set(x + 0.32, 0.01, y + 0.62); m.rotation.y = (x * 7 + y * 3) % 6;
      this.floors[f].add(m);
    }
  }

  // Side-map machinery (MAP-002..004, FND-001, BFL-002, BFL-004, CAM-004): owner models where
  // they exist, otherwise simple stand-ins; wall-mounted pieces face out from the nearest wall.
  async buildFixture(e, x, y, f) {
    const spec = FIXTURES[e.kind];
    const obj = new THREE.Group();
    const model = spec.model ? await loadModel(spec.model) : null;
    if (model) {
      const m = new THREE.Mesh(model.whole, model.material);
      obj.add(m);
      if (model.emissive) obj.userData.emissive = model.emissive;
    } else {
      const [w, h, d] = spec.size;
      const m = new THREE.Mesh(spec.shape === 'cyl' ? new THREE.CylinderGeometry(w / 2, w / 2 * 1.15, h, 14, 1, spec.open ?? false) : new THREE.BoxGeometry(w, h, d), plain(spec.color, spec.rough ?? 0.6, { metalness: spec.metal ?? 0.3, emissive: spec.glow ?? 0, emissiveIntensity: spec.glow ? 0.6 : 0 }));
      m.position.y = h / 2;
      obj.add(m);
      if (spec.bars) for (let i = -2; i <= 2; i++) { const b = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, h * 0.9, 5), plain(0x2a2a2a, 0.5, { metalness: 0.7 })); b.position.set(i * w / 5, h / 2, d / 2 + 0.01); obj.add(b); }
    }
    if (spec.light) { const l = new THREE.PointLight(spec.light, 0.35, 2.5, 2); l.position.set(0, (spec.size?.[1] ?? 0.4) + 0.1, 0.15); obj.add(l); }
    const wallD = spec.wall ? DIRS.find(d => !this.open(this.level, this.level.id(x + d.dx, y + d.dz, f))) : null;
    if (wallD) { obj.position.set(x + 0.5 + wallD.dx * 0.42, spec.y ?? 0, y + 0.5 + wallD.dz * 0.42); obj.rotation.y = wallD.yaw + Math.PI; }
    else obj.position.set(x + 0.5, spec.y ?? 0, y + 0.5);
    if (spec.hang) obj.position.y = WALL_H - (spec.size?.[1] ?? 0.5) - 0.05;
    return obj;
  }

  placeMirror(ev) {
    if (this.mirrorView) { this.mirrorView.parent?.remove(this.mirrorView); this.mirrorView = null; }
    if (ev.cell < 0) return;
    const [x, y, f] = this.level.xyf(ev.cell);
    const g = new THREE.Group();
    const model = this.mirrorModel;
    if (model) g.add(new THREE.Mesh(model.whole, model.material));
    else {
      const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 1.0, 6), plain(0x3a3a3a, 0.4, { metalness: 0.8 })); pole.position.y = 0.5; g.add(pole);
      const glass = new THREE.Mesh(new THREE.CircleGeometry(0.11, 18), new THREE.MeshStandardMaterial({ color: 0xc8d0d8, roughness: 0.05, metalness: 1, side: THREE.DoubleSide })); glass.position.y = 1.05; glass.rotation.y = Math.PI / 4; g.add(glass);
    }
    g.position.set(x + 0.5, 0, y + 0.5); g.rotation.y = ev.yaw;
    this.floors[f].add(g);
    this.mirrorView = g;
  }

  // ---------------- per frame ----------------
  update(dt, sim, view = {}) {
    this.time += dt;
    const p = sim.player;
    // camera
    let bob = 0;
    if (p.moving && !this.settings.reducedMotion) bob = Math.sin(this.time * (p.sprinting ? 13 : 9)) * (p.sprinting ? 0.035 : 0.02);
    const peek = p.peek;
    if (peek) {
      this.camera.position.set(peek.x, p.y + peek.y, peek.z);
      this.camera.rotation.set(peek.pitch ?? -0.1, peek.yaw, 0);
    } else {
      this.camera.position.set(p.x, p.y + 1.48 + bob, p.z);
      this.camera.rotation.set(p.pitch, p.yaw, 0);
    }
    if (this.shake > 0 && !this.settings.reducedMotion) {
      this.shake = Math.max(0, this.shake - dt);
      this.camera.rotation.z = (Math.random() - 0.5) * this.shake * 0.04;
    }
    // visibility by floor
    const near = new Set([p.f]);
    if (p.climb) { near.add(sim.level.xyf(p.climb.to)[2]); near.add(p.climb.fromF); }
    if (sim.level.links.has(p.cell)) for (const l of sim.level.links.get(p.cell)) near.add(sim.level.xyf(l.to)[2]);
    if (peek?.f != null) near.add(peek.f);
    this.floors.forEach((g, f) => { g.visible = near.has(f); });
    if (this.currentTheme !== (peek?.f ?? p.f)) this.applyTheme(peek?.f ?? p.f);
    // doors and mechanisms
    for (const [id, v] of this.doors) {
      const target = sim.level.open[id] === 1 ? 1 : 0;
      v.anim += (target - v.anim) * Math.min(1, dt * 5);
      if (v.leaf) v.leaf.rotation.y = -v.anim * 1.7;
      if (v.wheel) v.wheel.rotation.z = v.anim * 7;   // spun open before the leaf swings
      if (v.slab) { v.slab.position.y = WALL_H / 2 - v.anim * (WALL_H - 0.02); v.slab.visible = v.anim < 0.98; }
      if (v.curtain) v.curtain.position.y = (v.curtainRest ??= v.curtain.position.y) + v.anim * 1.8;
      if (v.planks) { for (const pl of v.planks) pl.visible = target === 0; if (v.remains) v.remains.visible = target !== 0; }
      if (v.gate) v.gate.position.y = v.gateRest + (sim.level.open[id] === 1 ? 1.9 : 0) * 1 - (sim.level.open[id] === 1 ? 0 : 0);
      if (v.light) v.light.intensity = sim.player.hasKey ? 4 + Math.sin(this.time * 3) * 0.6 : 2.2;
      if (sim.level.type[id] === T.RUBBLE && !v.rubble) this.addRubble(id, v);
    }
    // entities
    for (const e of sim.entities) {
      const obj = this.entityViews.get(e.id);
      if (!obj) continue;
      if (e.kind === 'lever') { if (obj.userData.handle) obj.userData.handle.rotation.x += ((e.taken ? 1.1 : -0.5) - obj.userData.handle.rotation.x) * Math.min(1, dt * 6); continue; }
      obj.visible = !e.taken;
      if (obj.userData.spin) { obj.rotation.y += dt * 0.9; obj.position.y = 1 + Math.sin(this.time * 2 + e.id) * 0.03; }
    }
    // hiding fixtures: doors swing when the player gets in or out
    if (this.hideViews) for (const g of this.hideViews.values()) {
      const target = (g.userData.flash ?? 0) > 0 ? 1 : 0;
      g.userData.flash = Math.max(0, (g.userData.flash ?? 0) - dt);
      g.userData.open += (target - g.userData.open) * Math.min(1, dt * 8);
      for (const d of g.userData.doors) d.rotation.y = d.userData.sign * -g.userData.open * 1.2;
    }
    // creatures
    this.creatureViews.forEach((cv, i) => { if (sim.creatures[i]) cv?.update(dt, sim.creatures[i], sim, near); });
    if (this.survivorView && sim.survivor) {
      const sv = sim.survivor, g = this.survivorView;
      g.visible = near.has(sv.f);
      g.position.set(sv.x, sv.f * FLOOR_H + (sv.found ? 0 : -0.0), sv.z); g.rotation.y = sv.yaw;
      g.rotation.z = sv.found ? Math.sin(this.time * 5) * 0.05 * (sv.follow ? 1 : 0) : 0;   // a limping sway
    }
    // torch, decals, wall torches
    this.torch?.update(dt, sim, this);
    this.decals?.update(dt, sim, near);
    if (this.waterMeshes) for (const w of this.waterMeshes) w.material.opacity = sim.flags.drained ? 0 : 0.86;
    if (this.split) this.renderSplit(this.split(), sim);
    else this.renderer.render(this.scene, this.camera);
  }

  // local split screen (FND-004): explorer on the left, the operator's camera on the right
  renderSplit(v, sim) {
    const r = this.renderer, size = r.getSize(new THREE.Vector2());
    const w = Math.floor(size.x / 2), h = size.y;
    if (!this.opCamera) {
      this.opCamera = new THREE.PerspectiveCamera(70, 1, 0.05, 40);
      this.opLight = new THREE.PointLight(0xc8e0ff, 14, 14, 1.4);   // the camera's own floodlight
      this.opCamera.add(this.opLight);
      this.scene.add(this.opCamera);
    }
    this.opLight.visible = true;
    r.setScissorTest(true);
    this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
    r.setViewport(0, 0, w, h); r.setScissor(0, 0, w, h); r.render(this.scene, this.camera);
    const was = this.floors.map(g => g.visible);
    this.floors.forEach((g, f) => { g.visible = f === v.f; });
    this.creatureViews.forEach(cv => { if (cv) cv.group.visible = true; });
    this.opCamera.aspect = w / h; this.opCamera.updateProjectionMatrix();
    this.opCamera.position.set(v.x, v.y, v.z); this.opCamera.rotation.set(v.pitch, v.yaw, 0, 'YXZ');
    const torch = this.torch?.hand; const tv = torch?.visible; if (torch) torch.visible = false;
    r.setViewport(w, 0, size.x - w, h); r.setScissor(w, 0, size.x - w, h); r.render(this.scene, this.opCamera);
    if (torch) torch.visible = tv;
    this.opLight.visible = false;
    this.floors.forEach((g, f) => { g.visible = was[f]; });
    r.setScissorTest(false); r.setViewport(0, 0, size.x, size.y);
  }

  addRubble(id, v) {
    v.rubble = true;
    loadModel('boulder').then(model => {
      const obj = model ? new THREE.Mesh(model.whole, model.material) : new THREE.Mesh(new THREE.DodecahedronGeometry(0.45), plain(0x3a3e44));
      obj.scale.set(1.3, 1.6, 1.3);
      v.holder.add(obj);
    });
  }

  flashHide(index) { const g = this.hideViews?.get(index); if (g) g.userData.flash = 0.6; }

  // also add rubble for cells that collapse but had no mechanism view
  onEvent(ev, sim) {
    if (ev.type === 'rubble' && !this.doors.has(ev.cell)) {
      const [x, y, f] = sim.level.xyf(ev.cell);
      const holder = new THREE.Group(); holder.position.set(x + 0.5, 0, y + 0.5); this.floors[f].add(holder);
      const v = { holder, type: T.RUBBLE }; this.doors.set(ev.cell, v); this.addRubble(ev.cell, v);
    }
    if (ev.type === 'hide') { const h = sim.player.hidden ?? this.lastHide; if (h) this.flashHide(h.index); this.lastHide = sim.player.hidden; }
    if (ev.type === 'scratch') this.decals?.scratches(sim.level, sim.model.checked ?? {});
    if (ev.type === 'marks') this.decals?.marks(sim);
    if (ev.type === 'ripple') this.decals?.ripple(ev);
    if (ev.type === 'lantern' || ev.type === 'lanternSpot') this.torch?.onEvent(ev, sim, this);
    if (ev.type === 'sound' && ev.id === 'monster_spotted') this.shake = 0.5;
    if (ev.type === 'mirror') this.placeMirror(ev);
    if (ev.type === 'power') this.currentTheme = null;   // re-apply lighting with the power on
  }

  // tutorial beacon (UX-003): a soft light column marking where to go next; null removes it
  setBeacon(level, cell) {
    if (this.beacon) { this.beacon.parent?.remove(this.beacon); this.beacon.traverse(o => { o.geometry?.dispose?.(); o.material?.dispose?.(); }); this.beacon = null; }
    if (cell == null || cell < 0 || !level) return;
    const c = level.center(cell), g = new THREE.Group();
    const glow = new THREE.MeshBasicMaterial({ color: 0xffd27a, transparent: true, opacity: 0.16, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide });
    const column = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.3, 2.0, 24, 1, true), glow);
    column.position.y = 1.0; g.add(column);
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.26, 0.42, 36).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xffd27a, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false }));
    ring.position.y = 0.03; g.add(ring);
    g.userData = { column, ring };   // no light: adding one recompiles every shader
    const parent = this.floors[c.f];
    g.position.set(c.x, parent ? 0 : c.f * FLOOR_H, c.z);   // floor groups already sit at their height
    (parent ?? this.root).add(g);
    this.beacon = g;
  }
  pulseBeacon(t) {
    const b = this.beacon?.userData; if (!b) return;
    const k = 0.5 + 0.5 * Math.sin(t * 3);
    b.column.material.opacity = 0.1 + 0.12 * k; b.ring.material.opacity = 0.35 + 0.35 * k;
    b.ring.scale.setScalar(1 + 0.15 * k);
  }
  clear() {
    this.setBeacon(null, null);
    if (this.root) {
      this.scene.remove(this.root);
      this.root.traverse(o => { if (o.isInstancedMesh) o.dispose(); if (o.geometry && !o.userData.shared) o.geometry.dispose?.(); });
    }
    this.torch?.dispose();
    this.floors = []; this.waterMeshes = null; this.hideViews = null; this.wallTorches = []; this.flickerLamps = [];
    this.root = null;
  }
  // dispose of per-level resources between runs (TECH-002)
  disposeLevel() { this.clear(); disposeAll(); disposeTextures(); this.renderer.renderLists.dispose(); }
}

function mulberry(seed, salt) {
  let s = (seed * 2654435761 + salt * 97) >>> 0;
  return () => { let t = (s = (s + 0x6d2b79f5) >>> 0); t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
