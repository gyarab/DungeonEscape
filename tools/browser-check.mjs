#!/usr/bin/env node
// Headless browser check (QA-007): launches Chrome with the preview server, runs a script of
// page actions, collects console errors and saves screenshots. No dependencies: it speaks the
// DevTools protocol over Node's built-in WebSocket.
//   node tools/browser-check.mjs [--steps=steps.json] [--out=shots] [--size=1280x720] [--touch] [--dpr=1] [--url=https://...]
// Steps: {wait:ms} {eval:js, print:label} {key:code, hold:ms} {shot:name}
//   {tap:[x,y]} a finger tap   {drag:[x1,y1,x2,y2], ms:600, hold:ms} a finger drag (held at the end for hold ms)
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const args = Object.fromEntries(process.argv.slice(2).map(a => { const [k, v] = a.replace(/^--/, '').split('='); return [k, v ?? true]; }));
const out = path.resolve(root, args.out ?? 'shots');
fs.mkdirSync(out, { recursive: true });
const [W, H] = String(args.size ?? '1280x720').split('x').map(Number);
const port = 8000 + Math.floor(Math.random() * 900);
const chromeBin = args.chrome ?? ['/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'].find(f => fs.existsSync(f));
const steps = args.steps ? JSON.parse(fs.readFileSync(args.steps, 'utf8')) : [
  { wait: 1500 }, { shot: 'title' },
  { eval: 'app.startStandard()' }, { wait: 6000 }, { shot: 'run-start' },
];

const server = spawn(process.execPath, [path.join(root, 'tools/serve.mjs'), `--port=${port}`], { stdio: 'ignore' });
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'de-chrome-'));
const dbg = 9222 + Math.floor(Math.random() * 500);
const chrome = spawn(chromeBin, ['--headless=new', `--remote-debugging-port=${dbg}`, `--user-data-dir=${profile}`, '--no-first-run', '--no-sandbox',
  '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', `--window-size=${W},${H}`, '--autoplay-policy=no-user-gesture-required', 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const errors = [], logs = [];
let ws, id = 0;
const pending = new Map();
const send = (method, params = {}) => new Promise((resolve, reject) => { const i = ++id; pending.set(i, { resolve, reject }); ws.send(JSON.stringify({ id: i, method, params })); });
try {
  let target;
  for (let i = 0; i < 50 && !target; i++) { await sleep(200); try { const list = await (await fetch(`http://127.0.0.1:${dbg}/json`)).json(); target = list.find(t => t.type === 'page'); } catch { /* starting */ } }
  ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise(r => ws.addEventListener('open', r));
  ws.addEventListener('message', m => {
    const msg = JSON.parse(m.data);
    if (msg.id && pending.has(msg.id)) { const p = pending.get(msg.id); pending.delete(msg.id); msg.error ? p.reject(new Error(msg.error.message)) : p.resolve(msg.result); }
    if (msg.method === 'Runtime.consoleAPICalled') { const text = msg.params.args.map(a => a.value ?? a.description ?? '').join(' '); (msg.params.type === 'error' ? errors : logs).push(text); }
    if (msg.method === 'Runtime.exceptionThrown') errors.push(msg.params.exceptionDetails.exception?.description ?? msg.params.exceptionDetails.text);
    if (msg.method === 'Log.entryAdded' && msg.params.entry.level === 'error') errors.push(msg.params.entry.text + ' ' + (msg.params.entry.url ?? ''));
  });
  await send('Runtime.enable'); await send('Log.enable'); await send('Page.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: Number(args.dpr ?? 1), mobile: Boolean(args.touch) });
  if (args.touch) await send('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 });
  if (args.blockStorage) await send('Page.addScriptToEvaluateOnNewDocument', { source: "Object.defineProperty(window,'localStorage',{get(){throw new Error('blocked')}});" });
  await send('Page.navigate', { url: args.url ?? `http://127.0.0.1:${port}/${args.query ?? ''}` });   // --url checks a deployed copy
  for (const s of steps) {
    if (s.wait) await sleep(s.wait);
    if (s.eval) {
      const r = await send('Runtime.evaluate', { expression: s.eval, awaitPromise: true, returnByValue: true });
      if (r.exceptionDetails) errors.push('eval: ' + (r.exceptionDetails.exception?.description ?? r.exceptionDetails.text));
      else if (s.print) console.log(s.print + ':', JSON.stringify(r.result.value));
    }
    if (s.key) for (const type of ['keyDown', 'keyUp']) { await send('Input.dispatchKeyEvent', { type, code: s.key, key: s.keyName ?? s.key }); if (type === 'keyDown' && s.hold) await sleep(s.hold); }
    if (s.tap) {
      const [x, y] = s.tap;
      await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y, id: 1 }] });
      await sleep(s.ms ?? 60);
      await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    }
    if (s.drag) {
      const [x1, y1, x2, y2] = s.drag, n = 12, ms = s.ms ?? 600;
      await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: x1, y: y1, id: 2 }] });
      for (let i = 1; i <= n; i++) { await sleep(ms / n); await send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x1 + (x2 - x1) * i / n, y: y1 + (y2 - y1) * i / n, id: 2 }] }); }
      if (s.hold) await sleep(s.hold);
      await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    }
    if (s.shot) {
      const r = await send('Page.captureScreenshot', { format: 'png' });
      fs.writeFileSync(path.join(out, s.shot + '.png'), Buffer.from(r.data, 'base64'));
      console.log('shot', path.join(out, s.shot + '.png'));
    }
  }
} catch (e) { errors.push('harness: ' + e.message); }
finally {
  try { ws?.close(); } catch { /* closed */ }
  chrome.kill('SIGKILL'); server.kill();
  await sleep(400);
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch { /* chrome still closing */ }
}
const fatal = errors.filter(e => !/favicon|AudioContext was not allowed/.test(e));
console.log(fatal.length ? 'CONSOLE ERRORS:\n  ' + fatal.join('\n  ') : 'console: no errors');
if (args.logs) console.log('logs:\n  ' + logs.join('\n  '));
process.exit(fatal.length ? 1 : 0);
