// Reads ClaudeTextures/PROGRESS.md and decides which models are finished (ART-001).
import fs from 'node:fs';
import path from 'node:path';

const UNFINISHED = /in progress|in-progress|\bwip\b|rework|sent back|withdrawn|not started|building/i;

// Returns Map name -> {state, finished, script}
export function readStatus(root) {
  const file = path.join(root, 'ClaudeTextures', 'PROGRESS.md');
  const out = new Map();
  if (!fs.existsSync(file)) return out;
  const text = fs.readFileSync(file, 'utf8');
  const start = text.indexOf('## Status');
  if (start < 0) return out;
  const folders = new Set(fs.readdirSync(path.join(root, 'ClaudeTextures')));
  for (const line of text.slice(start).split('\n')) {
    if (!line.startsWith('|') || /^\|\s*-/.test(line) || /\|\s*Model\s*\|/.test(line)) continue;
    const cells = line.split('|').slice(1, -1).map(s => s.trim());
    if (cells.length < 3) continue;
    const [names, script, state] = cells;
    // names like "crypt-floor, floor" or "wall (castle brick on a stone plinth)"
    const cleaned = names.replace(/\([^)]*\)/g, ' ');
    for (const raw of cleaned.split(/[,/]| and /)) {
      const name = raw.trim();
      if (!name || !folders.has(name)) continue;
      out.set(name, { state, script, finished: !UNFINISHED.test(state) });
    }
  }
  return out;
}

export function newestMtime(dir) {
  let newest = 0;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, entry.name);
    const t = entry.isDirectory() ? newestMtime(p) : fs.statSync(p).mtimeMs;
    if (t > newest) newest = t;
  }
  return newest;
}
