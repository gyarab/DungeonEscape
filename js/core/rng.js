// Seeded random streams (TECH-003). Every random choice in generation, loot, events and AI
// draws from a named stream, so two attempts differ only through what the player does.

export function hashString(text) {
  let h = 2166136261 >>> 0;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 16777619) >>> 0;
  }
  return h >>> 0;
}

export class Rng {
  constructor(seed) { this.state = (seed >>> 0) || 0x9e3779b9; }
  next() { // mulberry32
    let t = (this.state = (this.state + 0x6d2b79f5) >>> 0);
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }
  int(n) { return Math.floor(this.next() * n); }
  range(a, b) { return a + this.next() * (b - a); }
  chance(p) { return this.next() < p; }
  pick(list) { return list[this.int(list.length)]; }
  shuffle(list) {
    for (let i = list.length - 1; i > 0; i--) {
      const j = this.int(i + 1);
      [list[i], list[j]] = [list[j], list[i]];
    }
    return list;
  }
}

// Independent stream per purpose: streams(seed).get('loot') always gives the same sequence.
export function streams(seed) {
  const cache = new Map();
  return {
    seed,
    get(name) {
      if (!cache.has(name)) cache.set(name, new Rng(hashString(`${seed}:${name}`)));
      return cache.get(name);
    },
    fresh(name) { return new Rng(hashString(`${seed}:${name}`)); },
  };
}
