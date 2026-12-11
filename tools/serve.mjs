#!/usr/bin/env node
// Optional local preview server (QA-009). Binds to loopback by default and serves only the
// runtime files; the ClaudeTextures and ClaudeSounds source folders are never served.
//   node tools/serve.mjs [--port=8080]            loopback only
//   node tools/serve.mjs --host=192.168.1.20      explicit LAN bind address for same-Wi-Fi play
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { handleEveryone, memoryStore } from '../js/share/everyone.js';
import { handleLeaderboard, memoryLeaderboard } from '../js/share/leaderboard.js';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const args = Object.fromEntries(process.argv.slice(2).map(a => { const [k, v] = a.replace(/^--/, '').split('='); return [k, v ?? true]; }));
const port = Number(args.port ?? 8080);
const host = args.host && args.host !== true ? args.host : '127.0.0.1';
if (args.host === true || host === '0.0.0.0' && !args.yes) {
  console.error('LAN mode needs an explicit bind address, e.g. --host=192.168.1.20 (use --host=0.0.0.0 --yes for every interface).');
  process.exit(1);
}
const ALLOWED = [/^\/$/, /^\/index\.html$/, /^\/css\/[\w.-]+\.css$/, /^\/js\/[\w./-]+\.js$/, /^\/vendor\/[\w.-]+\.(js|txt)$/, /^\/models\/manifest\.json$/, /^\/models\/[\w-]+\/[\w.-]+\.(bin|webp)$/, /^\/sounds\/library\.json$/, /^\/sounds\/[\w-]+\/[\w.-]+\.ogg$/, /^\/favicon\.ico$/, /^\/presentation\/$/, /^\/presentation2\/$/, /^\/presentation2\/index\.html$/, /^\/presentation2\/(img|fonts)\/[\w.-]+\.(jpg|woff2)$/, /^\/presentation\/(index\.html|film\.css)$/, /^\/presentation\/(js|data|media|fonts|vendor)\/[\w.-]+\.(js|json|mp4|woff2)$/];
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css', '.json': 'application/json', '.webp': 'image/webp', '.bin': 'application/octet-stream', '.ogg': 'audio/ogg', '.txt': 'text/plain', '.mp4': 'video/mp4', '.woff2': 'font/woff2', '.jpg': 'image/jpeg' };
// "The Dungeon Remembers Everyone" API, kept in memory for local play and tests (EVR-001);
// on balatrobot.com the Cloudflare Worker serves the same API from its database
const everyone = memoryStore();
const boards = memoryLeaderboard();   // leaderboards (LB-001), in memory locally
const server = http.createServer((req, res) => {
  let url;
  try { url = decodeURIComponent(new URL(req.url, 'http://x').pathname); } catch { res.writeHead(400).end(); return; }
  if (url.startsWith('/api/')) {
    let body = '';
    req.on('data', d => { body += d; if (body.length > 130000) req.destroy(); });
    req.on('end', async () => {
      const client = req.socket.remoteAddress ?? 'local', post = req.method === 'POST' ? body : null;
      const r = url === '/api/leaderboard'
        ? await handleLeaderboard({ method: req.method, query: Object.fromEntries(new URL(req.url, 'http://x').searchParams), body: post, client }, boards)
        : await handleEveryone({ method: req.method, path: url, body: post, client }, everyone);
      res.writeHead(r.status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' }).end(JSON.stringify(r.data));
    });
    return;
  }
  if (url.includes('..') || !ALLOWED.some(r => r.test(url))) { res.writeHead(404).end('Not found'); return; }
  const file = path.join(root, url.endsWith('/') ? url + 'index.html' : url);
  fs.stat(file, (err, st) => {
    if (err || !st.isFile()) { res.writeHead(404).end('Not found'); return; }
    res.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] ?? 'application/octet-stream', 'Content-Length': st.size, 'Cache-Control': 'no-cache' });
    fs.createReadStream(file).pipe(res);
  });
});
server.listen(port, host, () => console.log(`Dungeon Escape on http://${host}:${port}/  (Ctrl+C to stop)`));
