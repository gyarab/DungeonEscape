#!/usr/bin/env node
// Converts the owner's finished ClaudeTextures models and approved ClaudeSounds takes into the
// runtime folders models/ and sounds/, with generated manifests (ART-001, SND-001, REPO-005).
//   node tools/sync-assets.mjs [--settle=180] [--force]
// A model ships when its PROGRESS.md row is not in progress, its mesh and colour/normal/
// roughness maps exist and its files have not changed for --settle seconds. A model that is no
// longer finished is withdrawn. Sounds ship when their review is approved.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { readStatus, newestMtime } from './lib/progress.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const args = Object.fromEntries(process.argv.slice(2).map(a => { const [k, v] = a.replace(/^--/, '').split('='); return [k, v ?? true]; }));
const SETTLE = Number(args.settle ?? 180) * 1000;
const FORCE = Boolean(args.force);
const TEX = path.join(root, 'ClaudeTextures'), SND = path.join(root, 'ClaudeSounds');
const MODELS = path.join(root, 'models'), SOUNDS = path.join(root, 'sounds');
const now = Date.now();
const log = (...a) => console.log(...a);

const hashFiles = files => { const h = crypto.createHash('sha1'); for (const f of files) h.update(fs.readFileSync(f)); return h.digest('hex').slice(0, 10); };

// ---------- preview page rules (placement table, glowing set, fixtures) ----------
function previewRules() {
  const file = path.join(TEX, 'preview', 'preview.js');
  const rules = { placement: {}, glowing: [], fixedAt: {}, floats: [], wallMounts: [] };
  if (!fs.existsSync(file)) return rules;
  const src = fs.readFileSync(file, 'utf8');
  const grab = (name, open, close) => {
    const at = src.indexOf(name);
    if (at < 0) return null;
    const start = src.indexOf(open, at);
    let depth = 0;
    for (let i = start; i < src.length; i++) {
      if (src[i] === open) depth++;
      else if (src[i] === close && --depth === 0) return src.slice(start, i + 1);
    }
    return null;
  };
  try { rules.placement = new Function('Math', 'return ' + grab('const placement=', '{', '}'))(Math); } catch (e) { log('placement table not read:', e.message); }
  try { rules.fixedAt = new Function('return ' + grab('const fixedAt=', '{', '}'))(); } catch { /* optional */ }
  for (const [key, name] of [['glowing', 'const glowing=new Set('], ['floats', 'const floats=new Set('], ['wallMounts', 'const wallMounts=new Set(']]) {
    try { rules[key] = new Function('return ' + grab(name, '[', ']'))(); } catch { /* optional */ }
  }
  return rules;
}

// ---------- OBJ to compact binary mesh ----------
function parseObj(text) {
  const v = [], vt = [], vn = [];
  const pos = [], uv = [], nor = [];
  for (const line of text.split('\n')) {
    const s = line.trim();
    if (s.startsWith('v ')) v.push(s.slice(2).trim().split(/\s+/).map(Number));
    else if (s.startsWith('vt ')) vt.push(s.slice(3).trim().split(/\s+/).map(Number));
    else if (s.startsWith('vn ')) vn.push(s.slice(3).trim().split(/\s+/).map(Number));
    else if (s.startsWith('f ')) {
      const verts = s.slice(2).trim().split(/\s+/).map(t => t.split('/').map(x => (x ? parseInt(x, 10) : 0)));
      for (let i = 1; i < verts.length - 1; i++) for (const vv of [verts[0], verts[i], verts[i + 1]]) {
        const [a, b, c] = vv;
        const P = v[a > 0 ? a - 1 : v.length + a], U = b ? vt[b > 0 ? b - 1 : vt.length + b] : [0, 0], N = c ? vn[c > 0 ? c - 1 : vn.length + c] : [0, 1, 0];
        pos.push(P[0], P[1], P[2]); uv.push(U[0], U[1]); nor.push(N[0], N[1], N[2]);
      }
    }
  }
  return { pos, uv, nor, count: pos.length / 3 };
}
function writeMesh(parts, out) {
  const header = { format: 'DEM1', parts: parts.map(p => ({ name: p.name, count: p.mesh.count, pivot: p.pivot ?? null, ...(p.parent ? { parent: p.parent } : {}) })) };
  let json = Buffer.from(JSON.stringify(header));
  const pad = (4 - (json.length % 4)) % 4;
  json = Buffer.concat([json, Buffer.alloc(pad, 32)]);
  const chunks = [Buffer.from('DEM1'), Buffer.alloc(4), json];
  chunks[1].writeUInt32LE(json.length);
  for (const p of parts) {
    const m = p.mesh;
    chunks.push(Buffer.from(new Float32Array(m.pos).buffer));
    const n = new Int8Array(Math.ceil(m.count * 3 / 4) * 4);
    for (let i = 0; i < m.nor.length; i++) n[i] = Math.max(-127, Math.min(127, Math.round(m.nor[i] * 127)));
    chunks.push(Buffer.from(n.buffer));
    chunks.push(Buffer.from(new Float32Array(m.uv).buffer));
  }
  fs.writeFileSync(out, Buffer.concat(chunks));
}
function toWebp(src, dst, max = 1024, quality = 82) {
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', src, '-vf', `scale='min(${max},iw)':-1`, '-c:v', 'libwebp', '-quality', String(quality), dst]);
}

// ---------- models ----------
function syncModels() {
  const status = readStatus(root);
  const rules = previewRules();
  const manifestFile = path.join(MODELS, 'manifest.json');
  const old = fs.existsSync(manifestFile) ? JSON.parse(fs.readFileSync(manifestFile, 'utf8')) : { models: {} };
  const models = {};
  fs.mkdirSync(MODELS, { recursive: true });
  const shipped = [], waiting = [], withdrawn = [];
  for (const name of fs.readdirSync(TEX).sort()) {
    const dir = path.join(TEX, name);
    if (!fs.statSync(dir).isDirectory() || name.startsWith('_') || name === 'preview') continue;
    const s = status.get(name);
    const need = ['color', 'normal', 'roughness'].map(m => path.join(dir, `${name}-${m}.png`));
    const obj = path.join(dir, `${name}.obj`);
    const complete = fs.existsSync(obj) && need.every(f => fs.existsSync(f));
    const settled = FORCE || now - newestMtime(dir) > SETTLE;
    if (!s || !s.finished || !complete || !settled) {
      const why = !s ? 'not in the status table' : !s.finished ? 'in progress' : !complete ? 'files missing' : 'files still changing';
      if (old.models[name] && settled && !(s && s.finished && complete)) withdrawn.push(name);
      else if (old.models[name] && !settled) { models[name] = old.models[name]; waiting.push(`${name} (kept, ${why})`); continue; }
      else waiting.push(`${name} (${why})`);
      continue;
    }
    const sources = [obj, ...need];
    const emissive = path.join(dir, `${name}-emissive.png`);
    if (fs.existsSync(emissive)) sources.push(emissive);
    const partsJson = path.join(dir, `${name}-parts.json`);
    const partFiles = fs.existsSync(partsJson) ? Object.keys(JSON.parse(fs.readFileSync(partsJson, 'utf8'))) : [];
    for (const p of partFiles) { const f = path.join(dir, `${name}-${p}.obj`); if (fs.existsSync(f)) sources.push(f); }
    if (fs.existsSync(partsJson)) sources.push(partsJson);
    const version = hashFiles(sources);
    const outDir = path.join(MODELS, name);
    const entry = {
      source: `ClaudeTextures/${name}/`, use: USES[name] ?? 'scenery', state: s.state, script: s.script,
      license: "Owner's original work (ClaudeTextures), public", version,
      placement: rules.placement[name] ?? null, glowing: rules.glowing.includes(name), fixedAt: rules.fixedAt[name] ?? null,
      float: rules.floats.includes(name), wallMount: rules.wallMounts.includes(name),
      files: { mesh: `${name}.bin`, color: `${name}-color.webp`, normal: `${name}-normal.webp`, roughness: `${name}-roughness.webp` },
    };
    if (fs.existsSync(emissive)) entry.files.emissive = `${name}-emissive.webp`;
    if (old.models[name]?.version === version && fs.existsSync(path.join(outDir, entry.files.mesh))) {
      models[name] = { ...old.models[name], ...entry };
      continue;
    }
    fs.rmSync(outDir, { recursive: true, force: true });
    fs.mkdirSync(outDir, { recursive: true });
    const parts = [{ name: 'whole', mesh: parseObj(fs.readFileSync(obj, 'utf8')) }];
    if (partFiles.length) {
      const pivots = JSON.parse(fs.readFileSync(partsJson, 'utf8'));
      for (const p of partFiles) {
        const f = path.join(dir, `${name}-${p}.obj`);
        if (fs.existsSync(f)) parts.push({ name: p, mesh: parseObj(fs.readFileSync(f, 'utf8')), pivot: pivots[p]?.pivot ?? pivots[p], parent: pivots[p]?.parent });
      }
    }
    writeMesh(parts, path.join(outDir, entry.files.mesh));
    entry.triangles = parts[0].mesh.count / 3;
    entry.parts = parts.slice(1).map(p => p.name);
    const max = name === 'hunter' || name === 'lurker' ? 2048 : 1024;
    toWebp(need[0], path.join(outDir, entry.files.color), max, 84);
    toWebp(need[1], path.join(outDir, entry.files.normal), max, 90);
    toWebp(need[2], path.join(outDir, entry.files.roughness), Math.min(max, 1024), 78);
    if (entry.files.emissive) toWebp(emissive, path.join(outDir, entry.files.emissive), 1024, 82);
    models[name] = entry;
    shipped.push(name);
  }
  for (const name of Object.keys(old.models)) if (!models[name] && !withdrawn.includes(name)) withdrawn.push(name);
  for (const name of withdrawn) fs.rmSync(path.join(MODELS, name), { recursive: true, force: true });
  const version = crypto.createHash('sha1').update(JSON.stringify(Object.entries(models).map(([k, v]) => [k, v.version]))).digest('hex').slice(0, 10);
  fs.writeFileSync(manifestFile, JSON.stringify({ generated: 'tools/sync-assets.mjs', version, models }, null, 1) + '\n');
  // the torch fire effect, copied unchanged from the preview page (ART-002)
  const fire = path.join(TEX, 'preview', 'fire.js');
  if (fs.existsSync(fire)) fs.copyFileSync(fire, path.join(root, 'js', 'render', 'fire.js'));
  log(`models: ${Object.keys(models).length} live, ${shipped.length} converted, ${withdrawn.length} withdrawn, ${waiting.length} waiting`);
  if (shipped.length) log('  converted:', shipped.join(', '));
  if (withdrawn.length) log('  withdrawn:', withdrawn.join(', '));
  if (waiting.length) log('  waiting:', waiting.join(', '));
  return models;
}

// ---------- sounds ----------
function syncSounds() {
  const manifestFile = path.join(SND, 'manifest.json');
  const libFile = path.join(SOUNDS, 'library.json');
  const old = fs.existsSync(libFile) ? JSON.parse(fs.readFileSync(libFile, 'utf8')) : { sounds: {} };
  const out = {};
  if (!fs.existsSync(manifestFile)) { log('sounds: no ClaudeSounds/manifest.json'); return out; }
  const m = JSON.parse(fs.readFileSync(manifestFile, 'utf8'));
  fs.mkdirSync(SOUNDS, { recursive: true });
  let changed = 0, waiting = [];
  for (const s of m.sounds) {
    const r = s.review ?? {};
    if (r.status !== 'approved') { waiting.push(`${s.id} (${r.status ?? 'not reviewed'})`); continue; }
    const takes = s.takes ?? [];
    const takeNo = t => Number(String(t).replace(/^.*_t/, '').replace(/^t/, ''));
    const usable = (r.usable ?? []).map(takeNo), bad = new Set((r.not_usable ?? []).map(takeNo));
    const best = r.best ? takeNo(r.best) : null;
    let chosen = usable.length ? usable : best ? [best] : [];
    chosen = chosen.filter(t => !bad.has(t));
    const loop = s.kind === 'loop';
    if (loop) chosen = best && !bad.has(best) ? [best] : chosen.slice(0, 1);
    const files = [];
    for (const take of takes) for (const v of take) {
      if (!chosen.includes(v.take)) continue;
      const src = path.join(SND, v.ogg);
      if (fs.existsSync(src)) files.push(src);
    }
    if (!files.length) { waiting.push(`${s.id} (no usable files)`); continue; }
    const settled = FORCE || files.every(f => now - fs.statSync(f).mtimeMs > SETTLE);
    if (!settled) { if (old.sounds[s.id]) out[s.id] = old.sounds[s.id]; waiting.push(`${s.id} (files still changing)`); continue; }
    const version = hashFiles(files);
    const dir = path.join(SOUNDS, s.id);
    const entry = { kind: s.kind, loop, purpose: s.purpose, takes: chosen, version, files: files.map(f => path.basename(f)), source: `ClaudeSounds/ogg/${s.id}/`, license: m.licence, notes: r.notes || '' };
    if (old.sounds[s.id]?.version !== version || !fs.existsSync(dir)) {
      fs.rmSync(dir, { recursive: true, force: true });
      fs.mkdirSync(dir, { recursive: true });
      for (const f of files) fs.copyFileSync(f, path.join(dir, path.basename(f)));
      changed++;
    }
    out[s.id] = entry;
  }
  // cues with no recording yet, designed from the approved recordings (tools/design-sounds.py);
  // an approved recording of the same ID above always wins
  const designedDir = path.join(root, 'sounds-designed');
  const designedFile = path.join(designedDir, 'manifest.json');
  let designed = 0;
  if (fs.existsSync(designedFile)) {
    for (const [id, d] of Object.entries(JSON.parse(fs.readFileSync(designedFile, 'utf8')).sounds ?? {})) {
      if (out[id]) continue;
      const files = d.files.map(f => path.join(designedDir, id, f)).filter(f => fs.existsSync(f));
      if (!files.length) continue;
      const version = hashFiles(files), dir = path.join(SOUNDS, id);
      if (old.sounds[id]?.version !== version || !fs.existsSync(dir)) {
        fs.rmSync(dir, { recursive: true, force: true });
        fs.mkdirSync(dir, { recursive: true });
        for (const f of files) fs.copyFileSync(f, path.join(dir, path.basename(f)));
        changed++;
      }
      out[id] = { kind: d.kind, loop: false, purpose: d.purpose, takes: ['designed'], version, files: files.map(f => path.basename(f)), source: `sounds-designed/${id}/`, license: m.licence, notes: d.notes ?? '' };
      designed++;
      waiting = waiting.filter(w => !w.startsWith(id + ' '));
    }
  }
  if (designed) log(`sounds: ${designed} designed cues stand in for missing recordings`);
  for (const id of Object.keys(old.sounds)) if (!out[id]) fs.rmSync(path.join(SOUNDS, id), { recursive: true, force: true });
  const version = crypto.createHash('sha1').update(JSON.stringify(Object.entries(out).map(([k, v]) => [k, v.version]))).digest('hex').slice(0, 10);
  fs.writeFileSync(libFile, JSON.stringify({ generated: 'tools/sync-assets.mjs', version, sounds: out }, null, 1) + '\n');
  log(`sounds: ${Object.keys(out).length} live, ${changed} copied, ${waiting.length} waiting${waiting.length ? ': ' + waiting.join(', ') : ''}`);
  return out;
}

const USES = await import(path.join(root, 'js', 'render', 'fit.js')).then(m => m.USES).catch(() => ({}));
const models = syncModels();
const sounds = syncSounds();

// ---------- ASSETS.md (REPO-005) ----------
const lines = ['# Asset manifest', '', 'Generated by `tools/sync-assets.mjs`. Runtime copies only; the source libraries are never served.', '',
  '## Models (from ClaudeTextures)', '', '| Model | Use | Runtime output | State | License | Version |', '|---|---|---|---|---|---|'];
for (const [k, v] of Object.entries(models)) lines.push(`| ${k} | ${v.use} | models/${k}/ (${v.triangles ?? '?'} triangles) | ${v.state} | ${v.license} | ${v.version} |`);
lines.push('', '## Sounds (from ClaudeSounds)', '', '| Sound ID | Purpose | Runtime output | Takes | Version |', '|---|---|---|---|---|');
for (const [k, v] of Object.entries(sounds)) lines.push(`| ${k} | ${(v.purpose ?? '').replace(/\|/g, '/')} | sounds/${k}/ (${v.files.length} files) | ${v.takes.join(', ')} | ${v.version} |`);
lines.push('', 'Sound licence: ' + (Object.values(sounds)[0]?.license ?? 'see ClaudeSounds/manifest.json'), '',
  '## Third-party code', '', '| Package | Use | Runtime output | License |', '|---|---|---|---|',
  '| three.js r187 | 3D rendering | vendor/three.module.js, vendor/three.core.js | MIT (vendor/three-LICENSE.txt) |',
  '| three.js OBJLoader | not needed at runtime (models are converted offline); kept for the preview alias | vendor/OBJLoader.js | MIT |',
  '', 'Procedural textures, synthesized placeholder sounds and procedural scenery are generated at runtime by the game\'s own code.', '');
fs.writeFileSync(path.join(root, 'ASSETS.md'), lines.join('\n'));
