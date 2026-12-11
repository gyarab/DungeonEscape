// Cloudflare Worker for balatrobot.com: serves the game's static files and the small API of
// "The Dungeon Remembers Everyone" (EVR-001), stored in the D1 database bound as DB.
// Schema: worker/schema.sql. Deploy: bash tools/deploy.sh
import { handleEveryone } from '../js/share/everyone.js';

// D1 store: one row per week holds the shared model and counters. Writes are optimistic: the
// update applies only if nobody else changed the row since it was read.
function d1Store(db) {
  return {
    async get(week) {
      const row = await db.prepare('SELECT data FROM weeks WHERE week = ?').bind(week).first();
      return row ? JSON.parse(row.data) : null;
    },
    async put(r, prevRuns) {
      const res = await db.prepare(
        `INSERT INTO weeks (week, runs, data, updated) VALUES (?1, ?2, ?3, ?4)
         ON CONFLICT(week) DO UPDATE SET runs = ?2, data = ?3, updated = ?4 WHERE weeks.runs = ?5`,
      ).bind(r.week, r.runs, JSON.stringify(r), Date.now(), prevRuns).run();
      return res.meta.changes === 1;
    },
    // rate limit per scrambled network address; old entries are swept now and then
    async hit(key, limit, windowS) {
      const now = Math.floor(Date.now() / 1000);
      const row = await db.prepare('SELECT COUNT(*) AS n FROM hits WHERE k = ? AND t > ?').bind(key, now - windowS).first();
      if ((row?.n ?? 0) >= limit) return false;
      await db.prepare('INSERT INTO hits (k, t) VALUES (?, ?)').bind(key, now).run();
      if (Math.random() < 0.05) await db.prepare('DELETE FROM hits WHERE t < ?').bind(now - 2 * 86400).run();
      return true;
    },
  };
}

// the network address is only ever stored scrambled with a secret salt
async function clientKey(request, env) {
  const ip = request.headers.get('CF-Connecting-IP') ?? 'unknown';
  const data = new TextEncoder().encode(`${env.EVERYONE_SALT ?? 'dev'}:${ip}`);
  const hash = await crypto.subtle.digest('SHA-256', data);
  return [...new Uint8Array(hash)].slice(0, 12).map(b => b.toString(16).padStart(2, '0')).join('');
}

const headers = { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' };

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (!url.pathname.startsWith('/api/')) return env.ASSETS.fetch(request);
    if (request.method === 'POST' && !(request.headers.get('Content-Type') ?? '').includes('application/json')) {
      return new Response(JSON.stringify({ error: 'expected JSON' }), { status: 415, headers });
    }
    try {
      const body = request.method === 'POST' ? await request.text() : null;
      const res = await handleEveryone({ method: request.method, path: url.pathname, body, client: await clientKey(request, env) }, d1Store(env.DB));
      return new Response(JSON.stringify(res.data), { status: res.status, headers });
    } catch (e) {
      return new Response(JSON.stringify({ error: 'server error' }), { status: 500, headers });
    }
  },
};
