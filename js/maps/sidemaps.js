// Hand-built side maps (MAP-002, MAP-003, MAP-004, FND-001). Each floor is an ASCII plan;
// the same letter at the same place on two floors joins them (S stair, H ladder).
//   # wall   . floor   D door   ~ water   = raised walkway   g dry grate   S stair   H ladder
//   w hiding place (entrance: the open neighbour)   X exit   @ spawn   K gold key   L locked door
//   $ secret wall   B barricade   N narrow cut-through   Z shutter / sluice   o blocked centrepiece
//   space: void (outside)
// Entities on floor cells: f fuse  b breaker  t terminal  c camera  p pump  e bell  n note
//   v vault  r relay  G observation grille  C cage  m mirror  k lift crank  O oil  s stones
//   h Hunter lair  u Lurker lair  P speed potion  I invisibility potion  M map  R survivor  l lever  y bronze key
import { Level, T } from '../core/grid.js';

const TILE = { '#': T.WALL, '.': T.FLOOR, D: T.DOOR, '~': T.WATER, '=': T.WALKWAY, g: T.GRATE, S: T.STAIR, H: T.LADDER, X: T.EXIT, L: T.LOCKED, $: T.SECRET, B: T.BARRICADE, N: T.NARROW, Z: T.SHUTTER, o: T.BLOCK, ' ': T.VOID };
const ENTITY = { f: 'fuse', b: 'breaker', t: 'terminal', c: 'camera', p: 'pump', e: 'bell', n: 'note', v: 'vault', r: 'relay', G: 'grille', C: 'cage', m: 'mirror', k: 'crank', O: 'oil', s: 'stones', P: 'potionSpeed', I: 'potionInvis', M: 'mapReveal', R: 'survivor', l: 'lever', y: 'bronzeKey', K: 'key' };

export const SIDE_MAPS = {
  service: {
    // lockers set into the rock beside the corridor, entered from the corridor (they used to block it)
    hideEntries: { '12,1,0': [13, 1], '18,8,0': [18, 9], '6,10,0': [6, 11] },
    name: 'Service Wing', theme: 'service', surface: 'steel', dark: true, creatures: ['hunter'], hideModel: 'service-locker', hideKind: 'locker',
    floors: [[
      '#######################',
      '#X@...D.....w..t......#',
      '#.###.#####.#.####.##.#',
      '#.#f#.#...#...#..#..#.#',
      '#.#.#.#.#.#####.##.##.#',
      '#...B...#..b..#.......#',
      '###.#####.###.#.#####.#',
      '#c..#...Z...#.....#.n.#',
      '#.#.#.#.#.#.####.#w.#.#',
      '#.#...#...#..G.#....#.#',
      '#.####w.#.####.##.###.#',
      '#.......#..r....N...K.#',
      '#.#.#####.###.#.#.###.#',
      '#.#..h....#...#...#y..#',
      '#######################',
    ]],
    notes: ['Maintenance log, Service Wing: "The breaker takes one circuit at a time. Cameras or shutters — never both. The last keeper left by the shutter and came back by the tower."'],
    grille: { look: [13, 7], yaw: -Math.PI / 2 },
    cameras: [[1, 7, 0, 0.6], [19, 9, 0, -2.4]],
  },
  cistern: {
    // lockers set into the rock beside the corridor, entered from the corridor (they used to block it)
    hideEntries: { '13,12,0': [13, 13] },
    name: 'Flooded Cistern', theme: 'cistern', surface: 'damp', damp: true, creatures: ['lurker'], prints: true, keyKeepsAsleep: false,
    floors: [[
      '#######################',
      '#X@..#.......#....n...#',
      '#.##.#.#####.#.######.#',
      '#.w#...#~~~~~~~~~~~#..#',
      '#.##.###~=========~#.##',
      '#....#~~~=~~~~~~~=~#..#',
      '###.##~p~=~~~o~~~=~~~.#',
      '#...Z~~~~=~~~~~~~=~#..#',
      '#.#.#~~~~=========~#.##',
      '#.#.#~~~~~~~~~~~~~~#..#',
      '#.#.######Z####.####.##',
      '#.#..G...#...#.....u..#',
      '#.####.#.#.#.w.###.##.#',
      '#..r...#...#...v#..K..#',
      '#######################',
    ]],
    notes: ['Cistern ledger: "Drain the basin and the sluice lets you through the short way. The Lurker sleeps under the pump house. It always hears the pump."'],
    grille: { look: [10, 5], yaw: Math.PI },
    pump: { drainTime: 6 },
  },
  tower: {
    // lockers set into the rock beside the corridor, entered from the corridor (they used to block it)
    hideEntries: { '8,8,0': [8, 9], '11,4,1': [11, 5], '12,8,2': [12, 9] },
    name: 'Bell Tower', theme: 'tower', surface: 'stone', creatures: ['hunter'], stalker: true,
    floorNames: ['Tower Entrance', 'Clock Landing', 'Belfry'],
    floors: [
      [
        '###############',
        '#X@....#.....H ',
        '#.###..#.###.# ',
        '#.#w#..D...#.# ',
        '#.#.#.##.#.#.# ',
        '#...#...S#...# ',
        '###.###.##.#.# ',
        '#.....B....#.# ',
        '#.###.##w#.#.# ',
        '#..h..........#',
        '###############',
      ],
      [
        '###############',
        '#.....#......# ',
        '#.###.#.####.# ',
        '#.#n#...#..#.# ',
        '#.#.#####..w.# ',
        '#...#...S....# ',
        '#.#.#.#.##.#.# ',
        '#.#...#..G.#.# ',
        '#.#####.####.# ',
        '#.....S......# ',
        '###############',
      ],
      [
        '###############',
        '#....e..#....H ',
        '#.###.#.#.##.# ',
        '#.#K#.#...#..# ',
        '#.#.#.#####.## ',
        '#...#...C...v# ',
        '#.#####.###.## ',
        '#.....#.#r.... ',
        '###.#.#.#.##w. ',
        '#.....S....... ',
        '###############',
      ],
    ],
    notes: ['Bell keeper\'s note: "Ring the bell and it climbs to you. Take the outside ladder while it climbs. It has learned the ladder before — listen below before you go down."'],
    grille: { look: [8, 5], yaw: Math.PI / 2, floor: 0 },
  },
  foundry: {
    name: 'Iron Foundry', theme: 'foundry', surface: 'steel', creatures: ['hunter'], prints: true, mirror: true,
    floorNames: ['Casting Floor', 'Steel Gallery'],
    floors: [
      [
        '#######################',
        '#X....k..#...........##',
        '#@~~~~...#.####.###..##',
        '#.~~~~.ggg.#oo#.#w#..##',
        '#.~~w~.g.#.#oo#.#.#..##',
        '#.~~~~.g.#.####...#..##',
        '#.......S#......#.#.S.#',
        '###.######.###.##.#.#.#',
        '#n....~~~....#.....#..#',
        '#.###.~~~.##.#####.#.##',
        '#..G#.......h#..K..m..#',
        '#######################',
      ],
      [
        '#######################',
        '#      ######         #',
        '#      #...v#         #',
        '#      #.##.#         #',
        '#      #r##.#         #',
        '#      #....=======   #',
        '#       S##.#     =.S #',
        '#         #.#     =.. #',
        '#         #.=======.  #',
        '#         #.#      .  #',
        '#         #u#      .w #',
        '#######################',
      ],
    ],
    notes: ['Foundry shift card: "Thirty seconds on the crank and the lift locks. Let go and it falls — they all hear that. Dry your boots on the grates or it follows your prints. The archivist kept the last relic up in the gallery."'],
    grille: { look: [12, 8], yaw: 0 },
    lift: { crankTime: 30 },
  },
  plant: {
    name: 'Power Plant', keyName: 'plant key', theme: 'plant', surface: 'steel', creatures: ['hunter', 'keeper'],
    floorNames: ['Turbine Hall', 'Reactor Gallery'],
    floors: [
      [
        '#######################',
        '#X@......#............#',
        '#.#####..#.ooo...ooo..#',
        '#.#...#..#.ooo...ooo..#',
        '#.#.#.#..D............w',
        '#...#.#..#.ooo...ooo..#',
        '###.#.####.ooo...ooo..#',
        '#...#....#............#',
        '#.#####..###########.##',
        'w.....#......#.....H..#',
        '#..n..D..S...#..h..#..#',
        '#######################',
      ],
      [
        '#######################',
        '#######...............#',
        '#######.oo.##.oo.####.#',
        '#######.oo.##.oo.#..#.#',
        '#######....##....#K.D.#',
        '#######.##....##.####.#',
        '#######.#w.oo..#......#',
        '#######.#..oo..#.####.#',
        '#######...........w#..#',
        '#########.######..#H..#',
        '#########S..u.....#...#',
        '#######################',
      ],
    ],
    notes: ['Shift log, turbine hall: "The gallery lamps keep failing again. Whatever is left of Novak still walks the gallery in his suit, dragging that pipe. He cannot see much through the mask any more, but he hears every step on the steel."'],
    // set pieces: generator banks on the hall floor, the reactor bank upstairs, consoles and gear by the walls
    decor: [
      {at: [11, 2, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [12, 2, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [13, 2, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [17, 2, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [18, 2, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [19, 2, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [11, 3, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [12, 3, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [13, 3, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [17, 3, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [18, 3, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [19, 3, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [11, 5, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [12, 5, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [13, 5, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [17, 5, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [18, 5, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [19, 5, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [11, 6, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [12, 6, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [13, 6, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [17, 6, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [18, 6, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [19, 6, 0], model: 'plant-generator', yaw: 1.5708},
      {at: [8, 2, 1], model: 'plant-reactor'},
      {at: [9, 2, 1], model: 'plant-reactor'},
      {at: [14, 2, 1], model: 'plant-reactor'},
      {at: [15, 2, 1], model: 'plant-reactor'},
      {at: [8, 3, 1], model: 'plant-reactor'},
      {at: [9, 3, 1], model: 'plant-reactor'},
      {at: [14, 3, 1], model: 'plant-reactor'},
      {at: [15, 3, 1], model: 'plant-reactor'},
      {at: [11, 6, 1], model: 'plant-reactor'},
      {at: [12, 6, 1], model: 'plant-reactor'},
      {at: [11, 7, 1], model: 'plant-reactor'},
      {at: [12, 7, 1], model: 'plant-reactor'},
      {at: [7, 1, 0], model: 'plant-console', wall: true},
      {at: [14, 1, 0], model: 'plant-console', wall: true},
      {at: [21, 7, 0], model: 'plant-vessel', wall: true},
      {at: [15, 7, 0], model: 'plant-pipe-bundle', wall: true},
      {at: [10, 1, 0], model: 'plant-extinguisher', wall: true},
      {at: [1, 3, 0], model: 'plant-hazard-sign', wall: true},
      {at: [4, 9, 0], model: 'plant-drum'},
      {at: [2, 10, 0], model: 'plant-box'},
      {at: [11, 9, 0], model: 'plant-tank', wall: true},
      {at: [17, 9, 0], model: 'plant-table', wall: true},
      {at: [7, 1, 1], model: 'plant-hazard-sign', wall: true},
      {at: [12, 5, 1], model: 'plant-console', wall: true},
      {at: [16, 1, 1], model: 'plant-vessel', wall: true},
      {at: [21, 3, 1], model: 'plant-pipe-bundle', wall: true},
      {at: [19, 3, 1], model: 'plant-warhead', wall: true},
      {at: [16, 8, 1], model: 'plant-drum'},
      {at: [13, 10, 1], model: 'plant-box'},
      {at: [10, 8, 1], model: 'plant-extinguisher', wall: true},
      {at: [21, 10, 1], model: 'plant-tank', wall: true},
    ],
  },
};

export function buildSideMap(id, opts = {}) {
  const def = opts.def ?? SIDE_MAPS[id];
  const F = def.floors.length, H = def.floors[0].length, W = Math.max(...def.floors.flat().map(r => r.length));
  const level = new Level(W, H, F);
  const entities = [], spawns = { hunter: [], lurker: [] };
  spawns.keeper = spawns.lurker;   // the Keeper takes the second lair (u) on maps where it walks
  let spawn = -1, exit = -1, key = -1;
  const hideChars = [];
  for (let f = 0; f < F; f++) for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const ch = def.floors[f][y][x] ?? ' ';
    const id = level.id(x, y, f);
    if (TILE[ch] != null) level.type[id] = TILE[ch];
    else level.type[id] = T.FLOOR;
    if (ch === '@') spawn = id;
    if (ch === 'X') exit = id;
    if (ch === 'w') { level.type[id] = T.WALL; hideChars.push(id); }
    if (ch === 'h') spawns.hunter.push(id);
    if (ch === 'u') spawns.lurker.push(id);
    if (ENTITY[ch]) { entities.push({ kind: ENTITY[ch], cell: id }); if (ch === 'K') key = id; }
  }
  // links: matching S or H cells on different floors
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    for (const [ch, kind, cost] of [['S', 'stair', 5], ['H', 'ladder', 6]]) {
      const fs = [];
      for (let f = 0; f < F; f++) if ((def.floors[f][y][x] ?? ' ') === ch) fs.push(f);
      if (kind === 'stair') for (let i = 0; i + 1 < fs.length; i++) level.addLink(level.id(x, y, fs[i]), level.id(x, y, fs[i + 1]), kind, cost);
      else if (fs.length >= 2) level.addLink(level.id(x, y, fs[0]), level.id(x, y, fs[fs.length - 1]), kind, cost * (fs[fs.length - 1] - fs[0]));
    }
  }
  for (const id of hideChars) {
    const [x, y, f] = level.xyf(id);
    const open = [[1, 0], [-1, 0], [0, 1], [0, -1]].map(([dx, dy]) => level.id(x + dx, y + dy, f)).filter(n => level.walkable(n));
    const want = def.hideEntries?.[`${x},${y},${f}`];
    const entrance = want ? level.id(want[0], want[1], f) : open[0];
    if (entrance != null) level.addHide(id, entrance, def.hideKind ?? 'wardrobe');
  }
  // the stair pairs in the plans include the upper landing; mark shaft cells so the renderer
  // knows which is the bottom
  const links = {};
  for (const [a, list] of level.links) for (const l of list) if (level.xyf(l.to)[2] > level.xyf(a)[2]) (links[l.kind] ??= []).push([a, l.to]);
  const theme = def.theme;
  Object.assign(level.meta, {
    map: id, mapKey: `map:${id}`, seed: 7000 + Object.keys(SIDE_MAPS).indexOf(id), spawn, exit, keyCell: key,
    spawnYaw: 0, themes: Array(F).fill(theme), entities, events: [], rooms: [], links: { stair: links.stair?.[0] ?? [], ladder: links.ladder?.[0] ?? [] },
    surface: def.surface, damp: def.damp, dark: def.dark, prints: def.prints, hideModel: def.hideModel, def,
    creatureSpawns: (def.creatures ?? []).map(k => spawns[k]?.shift() ?? -1),
    ladderModel: id === 'tower' || id === 'foundry' || id === 'plant' ? 'ladder-iron' : 'ladder-wood',
  });
  level.floorNames = def.floorNames ?? [def.name];
  // spawn faces the open way out of the start
  const open = level.openSides(spawn).filter(n => n !== exit);
  if (open.length) { const a = level.center(spawn), b = level.center(open[0]); level.meta.spawnYaw = Math.atan2(-(b.x - a.x), -(b.z - a.z)); }
  for (let id2 = 0; id2 < level.size; id2++) {
    const [x, y] = level.xyf(id2);
    level.regions.set(id2, `${level.xyf(id2)[2]}:${y < H / 2 ? 'north' : 'south'}-${x < W / 2 ? 'west' : 'east'}`);
  }
  if (opts.site) applySiteState(level, opts.site);
  if (opts.workshop) applyWorkshop(level, opts.workshop);
  return level;
}

// ---------------- Challenge Workshop (FND-005) ----------------
export const WORKSHOP_ITEMS = ['stones', 'oil', 'potionSpeed', 'potionInvis', 'mapReveal'];
export const WORKSHOP_HABITS = {
  ladder: { name: 'Waits under the ladder', maps: ['tower', 'foundry'] },
  locker: { name: 'Checks the favourite hiding place' },
  doubleBack: { name: 'Watches the way back' },
  decoy: { name: 'Imitates decoys' },
};
const LOOSE = new Set(['stones', 'oil', 'potionSpeed', 'potionInvis', 'mapReveal']);
// cells a creator may use: open dry floor, not a mechanism, link, spawn, exit or lair
export function workshopCells(level) {
  const protectedCells = new Set([level.meta.spawn, level.meta.exit, ...level.meta.creatureSpawns, ...level.links.keys()]);
  for (const e of level.meta.entities) if (!LOOSE.has(e.kind) && e.kind !== 'key') protectedCells.add(e.cell);
  for (const h of level.hides) protectedCells.add(h.entrance);
  const d = level.distances(level.meta.spawn);
  const ok = new Set();
  for (let id = 0; id < level.size; id++) if (level.type[id] === T.FLOOR && !protectedCells.has(id) && Number.isFinite(d[id])) ok.add(id);
  return ok;
}
export function validateWorkshop(level, w) {
  const ok = workshopCells(level);
  if (!ok.has(w.key)) return 'The key must sit on an open floor tile away from mechanisms.';
  if (!Array.isArray(w.items) || w.items.length !== 2) return 'Place exactly two tools.';
  for (const it of w.items) {
    if (!WORKSHOP_ITEMS.includes(it.kind)) return `Unknown tool ${it.kind}.`;
    if (!ok.has(it.cell)) return 'Tools must sit on open floor tiles away from mechanisms.';
    if (it.cell === w.key) return 'A tool cannot share the key tile.';
  }
  if (w.items[0].cell === w.items[1].cell) return 'The two tools need different tiles.';
  if (w.habit && !WORKSHOP_HABITS[w.habit]) return 'Unknown habit.';
  if (w.habit && WORKSHOP_HABITS[w.habit].maps && !WORKSHOP_HABITS[w.habit].maps.includes(level.meta.map)) return 'That habit does not fit this map.';
  return null;
}
function applyWorkshop(level, w) {
  const err = validateWorkshop(level, w);
  if (err) throw new Error(err);
  level.meta.entities = level.meta.entities.filter(e => !LOOSE.has(e.kind) && e.kind !== 'key');
  level.meta.entities.push({ kind: 'key', cell: w.key }, ...w.items.map(it => ({ kind: it.kind, cell: it.cell })));
  level.meta.keyCell = w.key;
  level.meta.mapKey = `workshop:${level.meta.map}`;
  level.meta.workshop = w;
}
// the creature a recipient faces: one known habit, already learned
export function workshopModel(level, habit, emptyModel) {
  const m = emptyModel(level.meta.mapKey);
  m.runs = 3;
  if (habit === 'ladder') m.tower = { ladderEscapes: [true, true], bluffs: 0 };
  if (habit === 'locker' && level.hides.length) m.hides[level.hides[0].index] = 5;
  if (habit === 'doubleBack') m.habits.doubleBack = 0.9;
  if (habit === 'decoy') m.habits.decoyUse = 0.9;
  return m;
}

// Campaign changes a player made earlier at a site persist (BFL-003): broken wedges, forced
// vaults, dropped barricades and opened shortcuts.
export function applySiteState(level, site) {
  for (const c of site.opened ?? []) level.open[c] = 1;
  for (const c of site.barricades ?? []) level.open[c] = 1;     // stays a gap, drawn as remains
  level.meta.site = site;
  level.meta.remains = [...(site.barricades ?? []).map(cell => ({ cell, kind: 'barricade' })), ...(site.wedges ?? []).map(cell => ({ cell, kind: 'wedge' })), ...(site.vaults ?? []).map(cell => ({ cell, kind: 'vault' }))];
}
export function mergeSite(site = {}, ch = {}) {
  const u = (a, b) => [...new Set([...(a ?? []), ...(b ?? [])])];
  return { opened: u(site.opened, ch.opened), barricades: u(site.barricades, ch.barricades), wedges: u(site.wedges, ch.wedges), vaults: u(site.vaults, ch.vaults), relaySpent: Boolean(site.relaySpent || ch.relaySpent) };
}
