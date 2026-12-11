// Placement boxes and fitting rules for the owner's models, copied from the ClaudeTextures
// preview page (which copied the game's own rules), so a model looks in the game the way it
// was judged there (ART-001). [width, height, depth, heading]
export const PLACEMENT = {
  wall: [.997, 2.12, .075, Math.PI / 2], floor: [.997, .045, .997],
  'crypt-wall': [.997, 2.12, .075, Math.PI / 2], 'crypt-floor': [.997, .045, .997],
  'service-concrete': [.997, 2.12, .075, Math.PI / 2], 'service-tile': [.997, .045, .997],
  'castle-table': [.68, .74, .57], 'castle-chair': [.49, .94, .49], 'castle-candle': [.075, .25, .075],
  'castle-bottle': [.085, .24, .085], 'crypt-barrel': [.58, .82, .58], 'crypt-basket': [.44, .38, .46],
  'crypt-vase': [.30, .54, .30], 'crypt-bonfire': [.58, .43, .58], 'crypt-wardrobe': [.86, 1.94, .5, Math.PI / 2],
  'crypt-table': [.62, .68, .55], 'crypt-torch': [.16, .4, .13], 'under-altar': [.65, .84, .48],
  'under-pillar': [.32, 2.01, .32], 'under-arch': [.95, 2.07, .20], 'under-ornament': [.25, .62, .08],
  'under-box': [.45, .36, .42], key: [.26, .26, .26], hunter: [.97, 1.90, .75], lurker: [.98, 1.97, .78], keeper: [.95, 1.96, .78],
  'service-locker': [.89, 1.96, .50], 'service-breaker': [.35, .42, .20], 'service-key': [.23, .24, .20],
  'service-door': [.93, 2.07, .15], wardrobe: [.88, 1.96, .5, Math.PI / 2], 'real-barrel': [.59, .86, .59],
  boulder: [.72, .44, .62], tomb: [.78, .53, .74], skeleton: [.76, .25, .74],
  'potion-speed': [.15, .28, .15], 'potion-invisible': [.15, .27, .15],
  'service-pipe': [.997, .13, .123], 'service-pipe-elbow': [.22, .22, .114], 'service-pipe-bracket': [.075, .122, .105],
  'service-lamp': [.58, .068, .22], 'service-fuse': [.036, .172, .034], 'service-sign': [.56, .164, .004],
  'service-camera': [.262, .231, .146], 'service-terminal': [.44, .581, .274], 'service-shutter': [.93, 2.07, .15],
  'service-shutter-box': [.18, .285, .12], 'service-vent': [.5, .3, .13],
};
// Models fitted exactly into their box (stretched); the rest keep their proportions.
export const EXACT = n => isWall(n) || isFloor(n) || n === 'hunter' || n === 'lurker' || n === 'keeper' || n.endsWith('wardrobe') || n === 'service-locker' || n === 'skeleton';
export const isWall = n => /(^|-)wall(-[a-z])?$/.test(n) || /^service-concrete(-[a-z])?$/.test(n);   // with the B and C variants
export const isFloor = n => /(^|-)(floor|ceiling)$/.test(n) || n === 'service-tile' || n === 'foundry-grating';
export const GLOWING = new Set(['potion-speed', 'potion-invisible', 'crypt-bonfire', 'hunter', 'lurker', 'keeper', 'service-lamp', 'service-terminal', 'service-shutter-box']);
export const BURNING = new Set(['crypt-torch']);

// Intended use of each slot, for the asset manifest (REPO-005)
export const USES = {
  'crypt-wall': 'dungeon and catacomb wall panels', wall: 'castle wall panels', 'crypt-floor': 'crypt floor tiles', floor: 'castle floor tiles',
  'crypt-barrel': 'alcove and room prop', 'real-barrel': 'alcove and room prop', 'crypt-torch': 'held torch and wall torches',
  'castle-table': 'room centrepiece (castle)', 'crypt-table': 'room centrepiece (crypt)', 'castle-chair': 'chairs drawn up to tables',
  'castle-bottle': 'table item', 'castle-candle': 'table item', 'crypt-vase': 'room prop', 'crypt-basket': 'room prop',
  'potion-speed': 'speed potion pickup', 'potion-invisible': 'invisibility potion pickup', wardrobe: 'hiding place (castle floors)',
  'crypt-wardrobe': 'hiding place (crypt floors)', 'under-pillar': 'shrine room prop', 'under-ornament': 'shrine wall decoration',
  'under-altar': 'room centrepiece (shrine, hall)', 'under-box': 'shrine prop', boulder: 'cave prop and collapse rubble', tomb: 'room centrepiece (catacombs, crypt)',
  skeleton: 'floor decoration', 'crypt-bonfire': 'fire pit prop', key: 'gold escape key', 'service-key': 'Service Wing key',
  'service-breaker': 'Service Wing breaker', 'service-locker': 'hiding locker (Service Wing, Foundry)', 'service-door': 'industrial door',
  'service-concrete': 'Service Wing walls', 'service-tile': 'Service Wing floor', 'service-ceiling': 'Service Wing ceiling', 'foundry-ceiling': 'Iron Foundry ceiling', 'foundry-wall': 'Iron Foundry walls', 'foundry-wall-b': 'Iron Foundry walls (variant)', hunter: 'the Hunter', lurker: 'the Lurker', keeper: 'the Keeper (power plant)',
  'service-pipe': 'wall pipe run', 'service-pipe-elbow': 'pipe elbow', 'service-pipe-bracket': 'pipe bracket', 'service-lamp': 'ceiling lamp',
  'service-fuse': 'fuse pickup', 'service-sign': 'wall sign', 'service-camera': 'security camera', 'service-terminal': 'camera terminal',
  'service-shutter': 'noisy shutter shortcut', 'service-shutter-box': 'shutter control box', 'service-vent': 'wall vent',
};
