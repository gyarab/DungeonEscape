// Floor themes, difficulty presets and the Daily Challenge pairing (MAP-001, MAP-005).
export const THEMES = {
  'castle-cellar':      { name: 'Castle Cellar',      wall: 'wall',        floor: 'floor',       fog: 0x151718, sky: 0xa6adb7, ground: 0x4d3e35, warmth: 0xffbd89, density: .145, centre: 'castle-table', style: 'castle', hide: 'wardrobe', props: ['crypt-barrel', 'real-barrel', 'crypt-basket', 'castle-chair', 'crypt-vase'], mount: 'crypt-torch', stone: 0x4a4038, ceiling: 0x2f2925 },
  'underground-shrine': { name: 'Underground Shrine', wall: 'crypt-wall',  floor: 'crypt-floor', fog: 0x142222, sky: 0x8dbbb3, ground: 0x293b3a, warmth: 0xffac70, density: .18, centre: 'under-altar', style: 'shrine', hide: 'crypt-wardrobe', props: ['under-pillar', 'under-box', 'crypt-vase', 'under-ornament'], mount: 'under-ornament', stone: 0x2b3534, ceiling: 0x1c2423 },
  'dungeon':            { name: 'Dungeon',            wall: 'crypt-wall',  floor: 'crypt-floor', fog: 0x131e20, sky: 0x83acae, ground: 0x263b32, warmth: 0xf3bc83, density: .16, centre: 'crypt-table', style: 'crypt', hide: 'crypt-wardrobe', props: ['crypt-barrel', 'crypt-basket', 'boulder', 'skeleton', 'crypt-bonfire'], mount: 'crypt-torch', stone: 0x353b37, ceiling: 0x202523 },
  'catacombs':          { name: 'Catacombs',          wall: 'crypt-wall',  floor: 'crypt-floor', fog: 0x161719, sky: 0x8b9fb7, ground: 0x393234, warmth: 0xeec296, density: .17, centre: 'tomb', style: 'crypt', hide: 'crypt-wardrobe', props: ['skeleton', 'crypt-vase', 'boulder', 'under-pillar'], mount: 'crypt-torch', stone: 0x3a3634, ceiling: 0x232021 },
  'sacrificial-hall':   { name: 'Sacrificial Hall',   wall: 'wall',        floor: 'floor',       fog: 0x231915, sky: 0xaa968d, ground: 0x4a2d25, warmth: 0xffac80, density: .159, centre: 'under-altar', style: 'castle', hide: 'wardrobe', props: ['crypt-bonfire', 'skeleton', 'crypt-vase', 'real-barrel'], mount: 'crypt-torch', stone: 0x4a3530, ceiling: 0x2a1d1a },
  'ritual-cave':        { name: 'Ritual Cave',        wall: 'crypt-wall',  floor: 'crypt-floor', fog: 0x26191d, sky: 0xa591b4, ground: 0x43324a, warmth: 0xff9c70, density: .19, centre: null, style: 'cave', hide: 'crypt-wardrobe', props: ['boulder', 'crypt-bonfire', 'skeleton', 'under-ornament'], mount: 'crypt-torch', stone: 0x3b3036, ceiling: 0x221a1f },
  'castle-crypt':       { name: 'Castle Crypt',       wall: 'wall',        floor: 'crypt-floor', fog: 0x131820, sky: 0x8d9eba, ground: 0x352c3d, warmth: 0xffc18b, density: .16, centre: 'tomb', style: 'castle', hide: 'wardrobe', props: ['crypt-vase', 'castle-chair', 'crypt-barrel', 'skeleton'], mount: 'crypt-torch', stone: 0x3b3a40, ceiling: 0x22232a },
  'ashen-catacombs':    { name: 'Ashen Catacombs',    wall: 'crypt-wall',  floor: 'crypt-floor', fog: 0x1e2122, sky: 0xa8afae, ground: 0x434536, warmth: 0xffc698, density: .19, centre: 'crypt-table', style: 'crypt', hide: 'crypt-wardrobe', props: ['crypt-bonfire', 'boulder', 'skeleton', 'crypt-basket'], mount: 'crypt-torch', stone: 0x3f403a, ceiling: 0x262724 },
  'service':            { name: 'Service Wing',       wall: 'service-concrete', floor: 'service-tile', fog: 0x121b1c, sky: 0x83aaa4, ground: 0x533c31, warmth: 0xe8c096, density: .13, centre: null, style: 'industrial', hide: 'service-locker', props: ['service-pipe', 'service-vent'], mount: 'service-lamp', stone: 0x3d4440, ceiling: 0x262b29 },
  'cistern':            { name: 'Flooded Cistern',    wall: 'crypt-wall',  floor: 'crypt-floor', fog: 0x142726, sky: 0x85beb1, ground: 0x3f4b39, warmth: 0xffd099, density: .095, centre: null, style: 'cistern', hide: 'crypt-wardrobe', props: ['crypt-barrel', 'boulder'], mount: 'crypt-torch', stone: 0x2e3a38, ceiling: 0x1b2524 },
  'tower':              { name: 'Bell Tower',         wall: 'wall',        floor: 'floor',       fog: 0x161719, sky: 0x9aa3b0, ground: 0x3d3430, warmth: 0xffbd89, density: .13, centre: null, style: 'castle', hide: 'wardrobe', props: ['crypt-barrel', 'castle-chair', 'crypt-basket'], mount: 'crypt-torch', stone: 0x45403b, ceiling: 0x2b2622 },
  'foundry':            { name: 'Iron Foundry',       wall: 'service-concrete', floor: 'service-tile', fog: 0x1c1512, sky: 0xb09a88, ground: 0x4a3320, warmth: 0xffb070, density: .12, centre: null, style: 'foundry', hide: 'service-locker', props: ['service-pipe', 'crypt-barrel'], mount: 'service-lamp', stone: 0x3a3430, ceiling: 0x221d1a },
};

export const DIFFICULTIES = {
  cellar:    { id: 'cellar', name: 'Cellar Echoes', size: 8, creatures: ['hunter'], pace: 0.9, learning: 0.7, themes: ['castle-cellar', 'underground-shrine'], seed: 1101 },
  dark:      { id: 'dark', name: 'Hunt in the Dark', size: 9, creatures: ['hunter', 'lurker'], pace: 1.0, learning: 1.0, themes: ['dungeon', 'catacombs'], seed: 2207 },
  remembers: { id: 'remembers', name: 'The Dungeon Remembers', size: 10, creatures: ['hunter', 'lurker', 'hunter'], pace: 1.12, learning: 1.35, themes: ['sacrificial-hall', 'ritual-cave'], seed: 3301 },
};
export const DAILY = { difficulty: 'dark', themes: ['castle-crypt', 'ashen-catacombs'] };

export function dailySeed(date = new Date()) {
  const y = date.getFullYear(), m = date.getMonth() + 1, d = date.getDate();
  return { key: `${y}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`, seed: y * 10000 + m * 100 + d };
}
