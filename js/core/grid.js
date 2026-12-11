// The layered grid is the authority for movement, collision, wall placement, pathfinding,
// sight, hearing and learning (TECH-003). One cell is one metre square; floors are stacked
// with real vertical separation and joined by stair or ladder links between matching cells.

export const CELL = 1;            // metres per cell
export const FLOOR_H = 3.4;       // vertical distance between floors
export const WALL_H = 2.12;       // wall and ceiling height

export const T = Object.freeze({
  WALL: 0, FLOOR: 1, DOOR: 2, WATER: 3, GRATE: 4, STAIR: 5, LADDER: 6, HIDE: 7, BLOCK: 8,
  LOCKED: 9, SECRET: 10, RUBBLE: 11, GATE: 12, SHUTTER: 13, EXIT: 14, BARRICADE: 15,
  NARROW: 16, WALKWAY: 17, VOID: 18,
});
export const TYPE_NAMES = Object.fromEntries(Object.entries(T).map(([k, v]) => [v, k.toLowerCase()]));

const DIRS = [[1, 0], [0, 1], [-1, 0], [0, -1]];
export const DIR_NAMES = ['east', 'south', 'west', 'north'];

// the escape key's name: most maps have the gold key, a map may name its own (the plant key)
export const keyName = level => level?.meta?.def?.keyName ?? 'gold key';

export class Level {
  constructor(w, h, floors, fill = T.WALL) {
    this.w = w; this.h = h; this.floors = floors;
    this.size = w * h * floors;
    this.type = new Uint8Array(this.size).fill(fill);
    this.open = new Uint8Array(this.size);     // doors, shutters, secret walls: 1 = open
    this.wedge = new Float32Array(this.size);  // seconds a wedge holds a forced door
    this.links = new Map();                    // id -> [{to, kind, cost}]
    this.hides = [];                           // {id, entrance, kind, facing}
    this.hideAt = new Map();                   // id -> hide
    this.marks = new Map();                    // misc per-cell tags (region names, notes...)
    this.regions = new Map();                  // id -> region name
    this.floorNames = [];
    this.meta = {};
  }
  id(x, y, f = 0) { return (f * this.h + y) * this.w + x; }
  xyf(id) {
    const per = this.w * this.h;
    const f = Math.floor(id / per), r = id - f * per;
    return [r % this.w, Math.floor(r / this.w), f];
  }
  inside(x, y, f = 0) { return x >= 0 && y >= 0 && x < this.w && y < this.h && f >= 0 && f < this.floors; }
  get(x, y, f = 0) { return this.inside(x, y, f) ? this.type[this.id(x, y, f)] : T.WALL; }
  set(x, y, f, t) { if (this.inside(x, y, f)) this.type[this.id(x, y, f)] = t; }
  center(id) { const [x, y, f] = this.xyf(id); return { x: x + 0.5, z: y + 0.5, f }; }
  cellAt(x, z, f) {
    const cx = Math.floor(x), cy = Math.floor(z);
    return this.inside(cx, cy, f) ? this.id(cx, cy, f) : -1;
  }

  // Can an agent stand in this cell? agent: {kind:'player'|'creature'|'survivor'}
  walkable(id, agent = null) {
    if (id < 0 || id >= this.size) return false;
    const t = this.type[id];
    switch (t) {
      case T.FLOOR: case T.WATER: case T.GRATE: case T.STAIR: case T.LADDER: case T.GATE:
      case T.EXIT: case T.WALKWAY: return true;
      case T.NARROW: return !agent || agent.kind !== 'survivor';
      case T.DOOR: return true;                        // doors swing open for anyone
      case T.LOCKED: case T.SHUTTER: case T.SECRET: return this.open[id] === 1;
      case T.BARRICADE: return this.open[id] === 1;    // dropped barricade = new passage
      default: return false;
    }
  }
  // Blocks sight? Centrepieces (BLOCK) stop walking but not sight.
  opaque(id) {
    if (id < 0 || id >= this.size) return true;
    const t = this.type[id];
    if (t === T.WALL || t === T.HIDE || t === T.RUBBLE || t === T.VOID) return true;
    if (t === T.DOOR) return this.open[id] !== 1;
    if (t === T.LOCKED || t === T.SHUTTER || t === T.SECRET || t === T.BARRICADE) return this.open[id] !== 1;
    return false;
  }
  // Solid for collision (walls, closed things, centrepieces). Doors are solid while closed
  // for physics; the player opens them by walking into them (handled by the sim).
  solid(id, agent = null) {
    if (id < 0 || id >= this.size) return true;
    if (this.type[id] === T.DOOR) return this.open[id] !== 1;
    return !this.walkable(id, agent);
  }

  addLink(a, b, kind, cost = 4) {
    if (!this.links.has(a)) this.links.set(a, []);
    if (!this.links.has(b)) this.links.set(b, []);
    this.links.get(a).push({ to: b, kind, cost });
    this.links.get(b).push({ to: a, kind, cost });
  }
  addHide(id, entrance, kind = 'alcove') {
    const [x, y] = this.xyf(id), [ex, ey] = this.xyf(entrance);
    const hide = { id, entrance, kind, facing: Math.atan2(ex - x, ey - y), index: this.hides.length };
    this.type[id] = T.HIDE;
    this.hides.push(hide); this.hideAt.set(id, hide);
    return hide;
  }

  // Walkable neighbours with step cost: [{to, cost, link}]
  neighbors(id, agent = null, out = []) {
    out.length = 0;
    const [x, y, f] = this.xyf(id);
    for (const [dx, dy] of DIRS) {
      const nx = x + dx, ny = y + dy;
      if (!this.inside(nx, ny, f)) continue;
      const n = this.id(nx, ny, f);
      if (!this.walkable(n, agent)) continue;
      let cost = 1;
      const t = this.type[n];
      if (t === T.WATER) cost = agent?.kind === 'creature' ? 1.3 : 1.6;
      if (t === T.DOOR && this.open[n] !== 1) cost = 1.5;
      if (t === T.GATE && agent?.kind === 'creature' && this.open[n] === 1) cost = 3;
      out.push({ to: n, cost, link: null });
    }
    const links = this.links.get(id);
    if (links) for (const l of links) if (this.walkable(l.to, agent) && !(agent?.kind === 'survivor' && l.kind === 'ladder')) out.push({ to: l.to, cost: l.cost, link: l.kind });
    return out;
  }
  // Legal moves only along the grid (no links), used for junction detection
  openSides(id, agent = null) {
    const [x, y, f] = this.xyf(id);
    const sides = [];
    for (let d = 0; d < 4; d++) {
      const n = this.id(x + DIRS[d][0], y + DIRS[d][1], f);
      if (this.inside(x + DIRS[d][0], y + DIRS[d][1], f) && this.walkable(n, agent)) sides.push(n);
    }
    const links = this.links.get(id);
    if (links) for (const l of links) sides.push(l.to);
    return sides;
  }

  // Line of sight on one floor between two world points (x,z), cell-by-cell DDA.
  sight(ax, az, bx, bz, f) {
    let x = Math.floor(ax), y = Math.floor(az);
    const ex = Math.floor(bx), ey = Math.floor(bz);
    const dx = bx - ax, dz = bz - az;
    const stepX = dx > 0 ? 1 : -1, stepY = dz > 0 ? 1 : -1;
    const tdx = dx !== 0 ? Math.abs(1 / dx) : Infinity, tdy = dz !== 0 ? Math.abs(1 / dz) : Infinity;
    let tmx = dx !== 0 ? (dx > 0 ? (x + 1 - ax) : (ax - x)) * tdx : Infinity;
    let tmy = dz !== 0 ? (dz > 0 ? (y + 1 - az) : (az - y)) * tdy : Infinity;
    let guard = 0;
    while ((x !== ex || y !== ey) && guard++ < 256) {
      if (Math.abs(tmx - tmy) < 1e-9) {
        // passing exactly through a corner: blocked if both side cells are opaque
        const a = this.opaque(this.id(x + stepX, y, f)), b = this.opaque(this.id(x, y + stepY, f));
        if (a && b) return false;
        x += stepX; y += stepY; tmx += tdx; tmy += tdy;
      } else if (tmx < tmy) { x += stepX; tmx += tdx; } else { y += stepY; tmy += tdy; }
      if (!this.inside(x, y, f)) return false;
      if ((x !== ex || y !== ey) && this.opaque(this.id(x, y, f))) return false;
    }
    return true;
  }

  // Breadth-first distances (in moves, weighted) from a cell over legal routes
  distances(from, agent = null, limit = Infinity) {
    const dist = new Float32Array(this.size).fill(Infinity);
    if (from < 0) return dist;
    dist[from] = 0;
    // small binary heap
    const heap = [[0, from]];
    const nb = [];
    while (heap.length) {
      const [d, id] = heapPop(heap);
      if (d > dist[id] || d > limit) continue;
      for (const { to, cost } of this.neighbors(id, agent, nb)) {
        const nd = d + cost;
        if (nd < dist[to]) { dist[to] = nd; heapPush(heap, [nd, to]); }
      }
    }
    return dist;
  }
  walkableCells(f = null, agent = null) {
    const out = [];
    for (let id = 0; id < this.size; id++) if (this.walkable(id, agent) && (f == null || this.xyf(id)[2] === f)) out.push(id);
    return out;
  }
  clone() {
    const c = new Level(this.w, this.h, this.floors);
    c.type.set(this.type); c.open.set(this.open);
    for (const [k, v] of this.links) c.links.set(k, v.map(l => ({ ...l })));
    for (const h of this.hides) { const nh = { ...h }; c.hides.push(nh); c.hideAt.set(nh.id, nh); }
    c.regions = new Map(this.regions); c.marks = new Map(this.marks);
    c.floorNames = [...this.floorNames]; c.meta = JSON.parse(JSON.stringify(this.meta));
    return c;
  }
}

export function heapPush(h, item) {
  h.push(item);
  let i = h.length - 1;
  while (i > 0) {
    const p = (i - 1) >> 1;
    if (h[p][0] <= h[i][0]) break;
    [h[p], h[i]] = [h[i], h[p]]; i = p;
  }
}
export function heapPop(h) {
  const top = h[0], last = h.pop();
  if (h.length) {
    h[0] = last;
    let i = 0;
    for (;;) {
      const l = 2 * i + 1, r = l + 1;
      let m = i;
      if (l < h.length && h[l][0] < h[m][0]) m = l;
      if (r < h.length && h[r][0] < h[m][0]) m = r;
      if (m === i) break;
      [h[m], h[i]] = [h[i], h[m]]; i = m;
    }
  }
  return top;
}

export { DIRS };
