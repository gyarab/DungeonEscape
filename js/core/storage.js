// Guarded browser storage (TECH-004). Reads and writes never throw: when the browser blocks
// storage or it is full, the game keeps going with in-memory state.

const memory = new Map();
let backend = null;
let failed = false;
try {
  if (typeof localStorage !== 'undefined') {
    const probe = '__de_probe__';
    localStorage.setItem(probe, '1');
    localStorage.removeItem(probe);
    backend = localStorage;
  }
} catch { backend = null; failed = true; }

const PREFIX = 'dungeon-escape:';

export const storage = {
  get available() { return Boolean(backend) && !failed; },
  get lastError() { return failed ? 'storage unavailable, progress is kept for this session only' : ''; },
  read(key, fallback = null) {
    const k = PREFIX + key;
    if (memory.has(k)) return structuredCloneSafe(memory.get(k));
    if (!backend) return fallback;
    try {
      const raw = backend.getItem(k);
      if (raw == null) return fallback;
      const value = JSON.parse(raw);
      memory.set(k, value);
      return structuredCloneSafe(value);
    } catch { return fallback; }
  },
  write(key, value) {
    const k = PREFIX + key;
    memory.set(k, structuredCloneSafe(value));
    if (!backend) return false;
    try { backend.setItem(k, JSON.stringify(value)); return true; }
    catch { failed = true; return false; }
  },
  remove(key) {
    const k = PREFIX + key;
    memory.delete(k);
    if (!backend) return;
    try { backend.removeItem(k); } catch { failed = true; }
  },
  keys() {
    const out = new Set([...memory.keys()].filter(k => k.startsWith(PREFIX)).map(k => k.slice(PREFIX.length)));
    if (backend) {
      try { for (let i = 0; i < backend.length; i++) { const k = backend.key(i); if (k?.startsWith(PREFIX)) out.add(k.slice(PREFIX.length)); } }
      catch { /* ignore */ }
    }
    return [...out];
  },
  // Test hook: simulate a browser that blocks storage
  _useBackend(b) { backend = b; failed = false; memory.clear(); },
};

function structuredCloneSafe(v) {
  if (v == null || typeof v !== 'object') return v;
  return JSON.parse(JSON.stringify(v));
}
