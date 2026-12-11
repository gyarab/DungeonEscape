#!/usr/bin/env node
// Dependency-free test runner (QA-007): node tests/run.mjs [filter]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const dir = path.dirname(fileURLToPath(import.meta.url));
const filter = process.argv[2] ?? '';
const tests = [];
globalThis.test = (name, fn) => tests.push({ name, fn });
for (const f of fs.readdirSync(dir).filter(f => f.endsWith('.test.mjs')).sort()) {
  if (filter && !f.includes(filter)) continue;
  await import(pathToFileURL(path.join(dir, f)));
}
let pass = 0, fail = 0;
const t0 = Date.now();
for (const t of tests) {
  const s = Date.now();
  try { await t.fn(); pass++; console.log(`ok   ${t.name} (${Date.now() - s} ms)`); }
  catch (e) { fail++; console.log(`FAIL ${t.name}\n     ${e.stack?.split('\n').slice(0, 3).join('\n     ')}`); }
}
console.log(`\n${pass} passed, ${fail} failed in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
process.exit(fail ? 1 : 0);
