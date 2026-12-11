// Persistent local progression (TECH-004, REP-003, REP-004, CAM-003, CAM-005). Everything goes
// through the guarded storage, so a blocked or full storage leaves the game playable.
import { storage } from './core/storage.js';
import { emptyModel } from './ai/memory.js';

export const DEFAULT_SETTINGS = {
  sensitivity: 1, volume: 0.8, brightness: 1, learningRate: 1, retention: 0.82, stalker: false,
  captions: true, reducedMotion: false, loadout: ['decoy', 'wedge'], difficulty: 'dark', layout: 2, noMap: false,
  mix: { creatures: 1, steps: 1, effects: 1, ambience: 1, music: 1, ui: 1 },   // sound mixer channels
};

export const progress = {
  settings() { return { ...DEFAULT_SETTINGS, ...(storage.read('settings') ?? {}) }; },
  saveSettings(s) { storage.write('settings', s); },

  // learned models: ordinary saves, campaign memory and challenge attempts are kept apart
  modelKey(mapKey, scope = 'main') { return `model:${scope}:${mapKey}`; },
  loadModel(mapKey, scope = 'main') { return storage.read(this.modelKey(mapKey, scope)) ?? emptyModel(mapKey); },
  saveModel(model, scope = 'main') {
    if (scope === 'challenge' || scope === 'tutorial') return;   // isolated, never saved over ordinary models
    storage.write(this.modelKey(model.mapKey, scope), model);
  },
  resetModels() { for (const k of storage.keys()) if (k.startsWith('model:')) storage.remove(k); },

  seed(difficulty, fallback) { return storage.read('seeds')?.[difficulty] ?? fallback; },
  setSeed(difficulty, seed) { const s = storage.read('seeds') ?? {}; s[difficulty] = seed; storage.write('seeds', s); },

  tutorial() { return storage.read('tutorial') ?? { intro: false, practice: false }; },
  setTutorial(t) { storage.write('tutorial', t); },

  // five fastest local escapes per map or difficulty
  records(board) { return storage.read('records')?.[board] ?? []; },
  addRecord(board, time, extra = {}) {
    const all = storage.read('records') ?? {};
    const list = all[board] ?? [];
    list.push({ time, date: new Date().toISOString().slice(0, 10), ...extra });
    list.sort((a, b) => a.time - b.time);
    all[board] = list.slice(0, 5);
    storage.write('records', all);
    return all[board].findIndex(r => r.time === time) ;
  },
  // daily boards: the latest 14 recorded days
  daily() { return storage.read('daily') ?? {}; },
  addDaily(key, entry) {
    const d = this.daily();
    const prev = d[key];
    if (!prev || (entry.escaped && (!prev.escaped || entry.time < prev.time))) d[key] = entry;
    const keys = Object.keys(d).sort().slice(-14);
    storage.write('daily', Object.fromEntries(keys.map(k => [k, d[k]])));
  },

  achievements() { return new Set(storage.read('achievements') ?? []); },
  unlock(id) {
    const a = this.achievements();
    if (a.has(id)) return false;
    a.add(id); storage.write('achievements', [...a]);
    return true;
  },
  contracts() { return storage.read('contracts') ?? {}; },
  completeContract(id, time) {
    const c = this.contracts();
    const prev = c[id];
    c[id] = { done: true, count: (prev?.count ?? 0) + 1, best: Math.min(prev?.best ?? Infinity, time), date: new Date().toISOString().slice(0, 10) };
    storage.write('contracts', c);
  },

  campaign() {
    return storage.read('campaign') ?? { chapter: 0, completed: [], relics: [], notes: [], sites: {}, habits: {}, encounters: [], legs: 0 };
  },
  saveCampaign(c) {
    c.encounters = (c.encounters ?? []).slice(-24);   // bounded history of learned trap encounters
    storage.write('campaign', c);
  },
  expedition() { return storage.read('expedition') ?? { best: [] }; },
  saveExpedition(e) { storage.write('expedition', e); },
  workshop() { return storage.read('workshop') ?? { drafts: {}, unlocked: {} }; },
  saveWorkshop(w) { storage.write('workshop', w); },
  unlocks() { return storage.read('unlocks') ?? {}; },
  unlockMode(id) { const u = this.unlocks(); u[id] = true; storage.write('unlocks', u); },
  get storageOk() { return storage.available; },
};
