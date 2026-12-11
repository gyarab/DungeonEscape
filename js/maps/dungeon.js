// Seeded two-floor dungeon generator (CORE-001, MAP-006, TECH-003).
// Layout 1 is the original room-less maze; layout 2 adds furnished rooms. Both draw the maze
// from the same stream so layout 1 still rebuilds older challenge codes exactly.
import { Level, T } from '../core/grid.js';
import { streams } from '../core/rng.js';
import { THEMES, DIFFICULTIES } from './themes.js';

export const LATEST_LAYOUT = 2;
const ROOM_SIZES = [[3, 3], [5, 3], [3, 5], [5, 5]];

export function generateDungeon({ seed, difficulty = 'dark', layout = LATEST_LAYOUT, themes = null } = {}) {
  const preset = DIFFICULTIES[difficulty] ?? DIFFICULTIES.dark;
  const mazeCells = preset.size;
  const W = mazeCells * 2 + 1, H = mazeCells * 2 + 1, F = 2;
  for (let attempt = 0; attempt < 40; attempt++) {
    const rs = streams(`${seed}:${difficulty}:${attempt}`);
    const level = tryBuild(rs, W, H, F, layout, preset);
    if (level) {
      level.meta.seed = seed; level.meta.difficulty = difficulty; level.meta.layout = layout;
      level.meta.attempt = attempt; level.meta.map = 'dungeon';
      level.meta.themes = themes ?? preset.themes;
      level.floorNames = level.meta.themes.map(t => THEMES[t]?.name ?? t);
      level.meta.mapKey = `dungeon:${difficulty}:${seed}:L${layout}`;
      return level;
    }
  }
  throw new Error('dungeon generation failed for seed ' + seed);
}

function tryBuild(rs, W, H, F, layout, preset) {
  const level = new Level(W, H, F);
  const maze = rs.get('maze');
  // 1. a perfect maze per floor (recursive backtracker on odd cells)
  for (let f = 0; f < F; f++) carveMaze(level, f, maze);
  // 2. braid: open extra walls for loops
  const braid = rs.get('braid');
  for (let f = 0; f < F; f++) addLoops(level, f, braid, 0.11);

  // 3. spawn and exit on floor 0: a dead end near the border
  const ends = deadEnds(level, 0);
  if (!ends.length) return null;
  const place = rs.get('place');
  const exitCell = place.pick(ends);
  const [ex, ey] = level.xyf(exitCell);
  const spawn = level.openSides(exitCell)[0];
  // 4. vertical links: a stair and a ladder shaft in matching cells, far apart
  const d0 = level.distances(spawn);
  const linkCandidates = oddCells(level, 0).filter(id => {
    const [x, y] = level.xyf(id);
    return d0[id] >= 6 && id !== spawn && id !== exitCell && Math.abs(x - ex) + Math.abs(y - ey) > 4;
  });
  if (linkCandidates.length < 4) return null;
  place.shuffle(linkCandidates);
  const stairBottom = linkCandidates[0];
  let ladderBottom = -1, best = -1;
  for (const c of linkCandidates.slice(1, 40)) {
    const [ax, ay] = level.xyf(stairBottom), [bx, by] = level.xyf(c);
    const sep = Math.abs(ax - bx) + Math.abs(ay - by);
    if (sep > best) { best = sep; ladderBottom = c; }
  }
  if (best < Math.floor(W * 0.6)) return null;
  const top = id => { const [x, y] = level.xyf(id); return level.id(x, y, 1); };
  const stairTop = top(stairBottom), ladderTop = top(ladderBottom);
  const reserved = new Set([spawn, exitCell, stairBottom, stairTop, ladderBottom, ladderTop]);

  // 5. rooms (layout 2 only), from their own stream so layout 1 is untouched
  const rooms = [];
  if (layout >= 2) {
    const rr = rs.get('rooms');
    for (let f = 0; f < F; f++) placeRooms(level, f, rr, reserved, rooms);
  }
  level.type[exitCell] = T.EXIT;
  level.type[stairBottom] = T.STAIR; level.type[stairTop] = T.STAIR;
  level.type[ladderBottom] = T.LADDER; level.type[ladderTop] = T.LADDER;
  level.addLink(stairBottom, stairTop, 'stair', 5);
  level.addLink(ladderBottom, ladderTop, 'ladder', 6);

  // 6. key on floor 1: far from spawn, reachable by two genuinely different escapes
  const ds = level.distances(spawn);
  const dExit = level.distances(exitCell);
  const viaStair = level.distances(stairTop), viaLadder = level.distances(ladderTop);
  const toExitStair = dExit[stairBottom], toExitLadder = dExit[ladderBottom];
  const maxD = Math.max(...[...ds].filter(Number.isFinite));
  let key = -1, keyScore = -Infinity;
  for (const id of level.walkableCells(1)) {
    if (reserved.has(id) || level.type[id] !== T.FLOOR || inRoom(rooms, level, id)) continue;
    if (ds[id] < maxD * 0.5) continue;
    const a = viaStair[id] + toExitStair, b = viaLadder[id] + toExitLadder;
    if (!Number.isFinite(a) || !Number.isFinite(b)) continue;
    const balance = Math.min(a, b) / Math.max(a, b);
    const score = ds[id] * 0.6 + balance * 25 + place.next() * 3;
    if (score > keyScore) { keyScore = score; key = id; }
  }
  if (key < 0 || ds[key] < 18) return null;
  reserved.add(key);

  // 7. hiding places and decoration alcoves (thick wall cells beside a corridor)
  const hr = rs.get('hides');
  for (let f = 0; f < F; f++) {
    for (const [id, entrance] of pickAlcoves(level, f, hr, 5, reserved, rooms)) level.addHide(id, entrance, 'wardrobe');
    for (const [id, entrance] of pickAlcoves(level, f, hr, 5, reserved, rooms)) {
      level.marks.set(id, { alcove: true, entrance });
    }
  }

  // 8. optional shortcuts: bronze-key door and a lever-opened secret passage
  const sr = rs.get('shortcuts');
  const entities = [{ kind: 'key', cell: key }];
  // room doorways get wooden doors (wedges work in them, closed doors block sight)
  for (const r of rooms) for (const d of roomDoors(level, r)) if (level.type[d.cell] === T.FLOOR && !reserved.has(d.cell)) level.type[d.cell] = T.DOOR;
  const locked = pickShortcut(level, sr, reserved, 1);
  if (locked) {
    level.type[locked.wall] = T.LOCKED;
    const bronze = pickFloorCell(level, sr, reserved, rooms, 1, c => ds[c] > 8);
    if (bronze >= 0) { entities.push({ kind: 'bronzeKey', cell: bronze }); reserved.add(bronze); }
    entities.push({ kind: 'lockedDoor', cell: locked.wall });
  }
  const secret = pickShortcut(level, sr, reserved, 0);
  if (secret) {
    level.type[secret.wall] = T.SECRET;
    // lever a few steps from one side of the secret wall
    const dl = level.distances(secret.a);
    const near = level.walkableCells(0).filter(c => dl[c] >= 1 && dl[c] <= 4 && !reserved.has(c) && level.type[c] === T.FLOOR);
    const lever = near.length ? sr.pick(near) : secret.a;
    entities.push({ kind: 'lever', cell: lever, target: secret.wall });
    entities.push({ kind: 'secretWall', cell: secret.wall });
    reserved.add(lever);
  }

  // 9. loot: oil, stones, potions, map fragment, gate trap
  const lr = rs.get('loot');
  const loot = [['oil', 1], ['oil', 0], ['oil', 1], ['stones', 0], ['stones', 1], ['stones', 0],
    ['potionSpeed', 1], ['potionInvis', 0], ['mapReveal', 1], ['gateTrap', 1], ['gateTrap', 0]];
  for (const [kind, f] of loot) {
    const c = pickFloorCell(level, lr, reserved, kind === 'gateTrap' ? rooms : [], f, kind === 'gateTrap' ? (id => level.openSides(id).length === 2) : null);
    if (c < 0) continue;
    reserved.add(c);
    if (kind === 'gateTrap') { level.type[c] = T.GATE; level.open[c] = 1; }
    entities.push({ kind, cell: c });
  }

  // 10. seeded events: drafts that snuff the lantern, a collapse that leaves rubble
  const er = rs.get('events');
  const events = [];
  for (const f of [0, 1]) {
    const c = pickFloorCell(level, er, reserved, rooms, f, null);
    if (c >= 0) events.push({ kind: 'draft', cell: c, radius: 1.5 });
  }
  const collapse = pickCollapse(level, er, reserved, spawn, key, exitCell);
  if (collapse >= 0) events.push({ kind: 'collapse', cell: collapse, after: 25 + er.int(40) });

  // 11. validate: spawn, key and exit mutually reachable with optional shortcuts locked
  if (!validate(level, spawn, key, exitCell)) return null;

  level.meta.spawn = spawn; level.meta.exit = exitCell;
  level.meta.spawnYaw = yawToward(level, spawn, exitCell) + Math.PI;
  level.meta.links = { stair: [stairBottom, stairTop], ladder: [ladderBottom, ladderTop] };
  level.meta.rooms = rooms;
  level.meta.entities = entities;
  level.meta.events = events;
  level.meta.keyCell = key;
  assignRegions(level);
  return level;
}

export function yawToward(level, from, to) {
  const a = level.center(from), b = level.center(to);
  return Math.atan2(-(b.x - a.x), -(b.z - a.z));
}

function oddCells(level, f) {
  const out = [];
  for (let y = 1; y < level.h; y += 2) for (let x = 1; x < level.w; x += 2) out.push(level.id(x, y, f));
  return out;
}

function carveMaze(level, f, rng) {
  const mw = (level.w - 1) / 2, mh = (level.h - 1) / 2;
  const seen = new Uint8Array(mw * mh);
  const stack = [[rng.int(mw), rng.int(mh)]];
  seen[stack[0][1] * mw + stack[0][0]] = 1;
  level.set(stack[0][0] * 2 + 1, stack[0][1] * 2 + 1, f, T.FLOOR);
  while (stack.length) {
    const [cx, cy] = stack[stack.length - 1];
    const options = [];
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const nx = cx + dx, ny = cy + dy;
      if (nx >= 0 && ny >= 0 && nx < mw && ny < mh && !seen[ny * mw + nx]) options.push([nx, ny, dx, dy]);
    }
    if (!options.length) { stack.pop(); continue; }
    const [nx, ny, dx, dy] = rng.pick(options);
    seen[ny * mw + nx] = 1;
    level.set(cx * 2 + 1 + dx, cy * 2 + 1 + dy, f, T.FLOOR);
    level.set(nx * 2 + 1, ny * 2 + 1, f, T.FLOOR);
    stack.push([nx, ny]);
  }
}

function addLoops(level, f, rng, fraction) {
  const walls = [];
  for (let y = 1; y < level.h - 1; y++) for (let x = 1; x < level.w - 1; x++) {
    if (level.get(x, y, f) !== T.WALL || (x % 2) === (y % 2)) continue;
    const horizontal = x % 2 === 0;
    const a = horizontal ? level.get(x - 1, y, f) : level.get(x, y - 1, f);
    const b = horizontal ? level.get(x + 1, y, f) : level.get(x, y + 1, f);
    if (a !== T.WALL && b !== T.WALL) walls.push([x, y]);
  }
  rng.shuffle(walls);
  // dead ends first, so loops remove the worst cul-de-sacs
  const count = Math.round(walls.length * fraction);
  for (const [x, y] of walls.slice(0, count)) level.set(x, y, f, T.FLOOR);
}

function deadEnds(level, f) {
  return oddCells(level, f).filter(id => level.type[id] === T.FLOOR && level.openSides(id).length === 1);
}

function placeRooms(level, f, rng, reserved, rooms) {
  const want = 2 + rng.int(2);
  const mine = [];
  for (let tries = 0; tries < 200 && mine.length < want; tries++) {
    const [rw, rh] = rng.pick(ROOM_SIZES);
    const x0 = 1 + 2 * rng.int((level.w - 1 - rw) / 2 + 1), y0 = 1 + 2 * rng.int((level.h - 1 - rh) / 2 + 1);
    if (x0 + rw > level.w - 1 || y0 + rh > level.h - 1) continue;
    // a corridor's width apart from other rooms on this floor
    if (mine.some(r => x0 < r.x + r.w + 2 && x0 + rw + 2 > r.x && y0 < r.y + r.h + 2 && y0 + rh + 2 > r.y)) continue;
    // never covering the start or a stair or ladder shaft, nor touching them
    let clash = false;
    for (const id of reserved) {
      const [x, y, rf] = level.xyf(id);
      if (rf === f && x >= x0 - 1 && x <= x0 + rw && y >= y0 - 1 && y <= y0 + rh) clash = true;
      // also keep the matching cell on the other floor clear (shafts pass through)
      if (rf !== f && x >= x0 - 1 && x <= x0 + rw && y >= y0 - 1 && y <= y0 + rh && (level.type[id] === T.STAIR || level.type[id] === T.LADDER)) clash = true;
    }
    if (clash) continue;
    mine.push({ x: x0, y: y0, w: rw, h: rh, f });
  }
  for (const r of mine) {
    for (let y = r.y; y < r.y + r.h; y++) for (let x = r.x; x < r.x + r.w; x++) level.set(x, y, r.f, T.FLOOR);
    // exits: openings in the border ring
    const doors = roomDoors(level, r);
    const sides = new Set(doors.map(d => d.side));
    if (doors.length < 2 || sides.size < 2) {
      // open a doorway on another side toward the nearest corridor cell
      const options = [];
      for (const side of ['n', 's', 'w', 'e']) {
        if (sides.has(side)) continue;
        for (const [wx, wy, ox, oy] of borderWalls(r, side)) {
          if (!level.inside(ox, oy, r.f) || ox <= 0 || oy <= 0 || ox >= level.w - 1 || oy >= level.h - 1) continue;
          if (level.get(ox, oy, r.f) !== T.WALL) options.push([wx, wy, side]);
        }
      }
      if (options.length) { const [wx, wy] = rng.pick(options); level.set(wx, wy, r.f, T.FLOOR); }
    }
    // waist-high centrepiece in the middle cell: stops walking, not sight
    const mx = r.x + (r.w >> 1), my = r.y + (r.h >> 1);
    r.centre = level.id(mx, my, r.f);
    level.set(mx, my, r.f, T.BLOCK);
    rooms.push(r);
  }
}

function borderWalls(r, side) {
  const out = [];
  if (side === 'n' || side === 's') {
    const wy = side === 'n' ? r.y - 1 : r.y + r.h, oy = side === 'n' ? r.y - 2 : r.y + r.h + 1;
    for (let x = r.x; x < r.x + r.w; x += 2) out.push([x, wy, x, oy]);
  } else {
    const wx = side === 'w' ? r.x - 1 : r.x + r.w, ox = side === 'w' ? r.x - 2 : r.x + r.w + 1;
    for (let y = r.y; y < r.y + r.h; y += 2) out.push([wx, y, ox, y]);
  }
  return out;
}

export function roomDoors(level, r) {
  const doors = [];
  for (const side of ['n', 's', 'w', 'e']) for (const [wx, wy] of borderWalls(r, side)) {
    if (level.inside(wx, wy, r.f) && level.get(wx, wy, r.f) !== T.WALL) doors.push({ side, cell: level.id(wx, wy, r.f) });
  }
  return doors;
}

function inRoom(rooms, level, id) {
  const [x, y, f] = level.xyf(id);
  return rooms.some(r => r.f === f && x >= r.x && x < r.x + r.w && y >= r.y && y < r.y + r.h);
}

function pickAlcoves(level, f, rng, count, reserved, rooms) {
  const options = [];
  for (let y = 1; y < level.h - 1; y++) for (let x = 1; x < level.w - 1; x++) {
    const id = level.id(x, y, f);
    if (level.type[id] !== T.WALL || level.marks.has(id)) continue;
    const open = [];
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const n = level.id(x + dx, y + dy, f);
      if (level.walkable(n) || level.type[n] === T.BLOCK) open.push(n);
    }
    if (open.length !== 1) continue;
    const entrance = open[0];
    if (level.type[entrance] !== T.FLOOR || reserved.has(entrance) || inRoom(rooms, level, entrance)) continue;
    // the cell behind must be wall too (alcove dug into a thick wall)
    const [exx, eyy] = level.xyf(entrance);
    const bx = x + (x - exx), by = y + (y - eyy);
    if (level.inside(bx, by, f) && level.walkable(level.id(bx, by, f))) continue;
    options.push([id, entrance]);
  }
  rng.shuffle(options);
  const chosen = [];
  for (const [id, entrance] of options) {
    const [x, y] = level.xyf(id);
    if (chosen.some(([c]) => { const [cx, cy] = level.xyf(c); return Math.abs(cx - x) + Math.abs(cy - y) < 5; })) continue;
    if (level.hideAt.has(id)) continue;
    chosen.push([id, entrance]);
    if (chosen.length >= count) break;
  }
  return chosen;
}

function pickShortcut(level, rng, reserved, f) {
  const options = [];
  for (let y = 2; y < level.h - 2; y++) for (let x = 2; x < level.w - 2; x++) {
    if ((x % 2) === (y % 2)) continue;
    const id = level.id(x, y, f);
    if (level.type[id] !== T.WALL || level.marks.has(id)) continue;
    const horizontal = x % 2 === 0;
    const a = horizontal ? level.id(x - 1, y, f) : level.id(x, y - 1, f);
    const b = horizontal ? level.id(x + 1, y, f) : level.id(x, y + 1, f);
    if (level.type[a] !== T.FLOOR || level.type[b] !== T.FLOOR) continue;
    // a wall with a cross wall either side, so it reads as a door in a corridor wall
    options.push({ wall: id, a, b });
  }
  rng.shuffle(options);
  for (const o of options.slice(0, 60)) {
    const d = level.distances(o.a);
    if (d[o.b] >= 12 && Number.isFinite(d[o.b])) return o;
  }
  return null;
}

function pickFloorCell(level, rng, reserved, rooms, f, test) {
  const cells = level.walkableCells(f).filter(c => level.type[c] === T.FLOOR && !reserved.has(c) && !(rooms.length && inRoom(rooms, level, c)) && (!test || test(c)));
  return cells.length ? rng.pick(cells) : -1;
}

function pickCollapse(level, rng, reserved, spawn, key, exit) {
  const cells = level.walkableCells().filter(c => level.type[c] === T.FLOOR && !reserved.has(c) && level.openSides(c).length === 2);
  rng.shuffle(cells);
  for (const c of cells.slice(0, 40)) {
    const save = level.type[c];
    level.type[c] = T.RUBBLE;
    const ok = validate(level, spawn, key, exit);
    level.type[c] = save;
    if (ok) return c;
  }
  return -1;
}

export function validate(level, spawn, key, exit) {
  const agent = { kind: 'player' };
  const ds = level.distances(spawn, agent);
  const dk = level.distances(key, agent);
  return Number.isFinite(ds[key]) && Number.isFinite(ds[exit]) && Number.isFinite(dk[exit]) && Number.isFinite(dk[spawn]);
}

function assignRegions(level) {
  // coarse regions for "time in regions": quarters per floor, rooms by name
  for (let id = 0; id < level.size; id++) {
    if (!level.walkable(id) && level.type[id] !== T.BLOCK) continue;
    const [x, y, f] = level.xyf(id);
    const qx = x < level.w / 2 ? 'west' : 'east', qy = y < level.h / 2 ? 'north' : 'south';
    level.regions.set(id, `${f}:${qy}-${qx}`);
  }
  for (const [i, r] of (level.meta.rooms ?? []).entries()) {
    for (let y = r.y; y < r.y + r.h; y++) for (let x = r.x; x < r.x + r.w; x++) level.regions.set(level.id(x, y, r.f), `${r.f}:room-${i}`);
  }
}
