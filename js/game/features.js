// Map-specific mechanics plug into the simulation through one object per map.
// The generated dungeon needs none; side maps register theirs in ./sidefeatures.js.
const registry = {};
export function registerFeatures(map, factory) { registry[map] = factory; }
export function features(sim) {
  const f = registry[sim.level.meta.map];
  return f ? f(sim) : {};
}
export function featureFactory(map) { return registry[map]; }
