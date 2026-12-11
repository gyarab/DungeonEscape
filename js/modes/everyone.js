// The Dungeon Remembers Everyone (EVR-001): this week's shared dungeon. Everyone plays the same
// layout against one shared memory that every run teaches. Personal models are not touched.
import { registerMode, modes } from '../modes.js';
import { generateDungeon, LATEST_LAYOUT } from '../maps/dungeon.js';
import { DIFFICULTIES } from '../maps/themes.js';
import { relativeLabel } from '../ai/plan.js';
import { weekKey, weekSeed, contribution, EVERYONE_DIFFICULTY } from '../share/everyone.js';

const API = 'api/everyone';

async function fetchWeek() {
  const r = await fetch(API, { cache: 'no-store' });
  if (!r.ok) throw new Error(`server answered ${r.status}`);
  const data = await r.json();
  if (!data?.week || !data.model) throw new Error('unexpected answer');
  return data;
}

// What the crowd taught the creatures, in words
function crowdClue(model, level) {
  let best = null;
  for (const [k, nexts] of Object.entries(model.escape ?? {})) {
    const total = Object.values(nexts).reduce((a, b) => a + b, 0);
    const [n, v] = Object.entries(nexts).sort((a, b) => b[1] - a[1])[0] ?? [];
    if (n != null && total >= 1.5 && (!best || v > best.v)) best = { k, n: +n, v, p: v / total };
  }
  if (best) {
    const [prev, cell] = best.k.split('>').map(Number);
    const f = level.xyf(cell)[2];
    return `With the key, explorers turned ${relativeLabel(level, prev, cell, best.n)} at one junction on ${level.floorNames?.[f] ?? `floor ${f + 1}`} ${Math.round(best.p * 100)}% of the time. The creatures wait for everyone there.`;
  }
  const top = Object.entries(model.habits ?? {}).sort((a, b) => b[1] - a[1])[0];
  const text = { earlySprint: 'sprint early', hiding: 'hide', doubleBack: 'double back', gear: 'use decoys and wedges', saving: 'save their gear', sprintShare: 'run a lot', decoyUse: 'throw decoys', wedgeUse: 'wedge doors' };
  return top && top[1] > 0.05 ? `So far it has learned that explorers tend to ${text[top[0]] ?? top[0]}.` : 'It has not learned anything strong yet this week. Be one of the first to teach it.';
}

const fmt = s => s == null ? '—' : `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, '0')}`;

function levelFor(week) {
  const level = generateDungeon({ seed: weekSeed(week), difficulty: EVERYONE_DIFFICULTY, layout: LATEST_LAYOUT });
  level.meta.mapKey = `everyone:${week}`;
  return level;
}

registerMode('everyone', async app => {
  const { el } = app.ui;
  const status = el('p', { class: 'note' }, 'Asking the dungeon what it remembers…');
  app.screen(
    el('h2', {}, 'The Dungeon Remembers Everyone'),
    el('p', {}, 'One dungeon a week, the same for every player, and one memory shared by all of them. Every escape and every capture here teaches the creatures how people run this maze — they wait where the crowd goes. A new dungeon and a fresh memory arrive every Monday.'),
    status,
    el('div', { class: 'menu', id: 'everyone-actions' }, el('button', { onclick: () => app.title() }, 'Back')),
  );
  let data;
  try { data = await fetchWeek(); } catch (e) {
    status.textContent = `The shared dungeon can't be reached right now (${e.message}). It lives on balatrobot.com and needs a connection.`;
    status.className = 'warn-text';
    return;
  }
  if (data.week !== weekKey()) { status.textContent = 'Your device clock and the server disagree about the week. Check the date and time.'; status.className = 'warn-text'; return; }
  const level = levelFor(data.week);
  const d = DIFFICULTIES[EVERYONE_DIFFICULTY];
  status.replaceWith(
    el('div', { class: 'card' },
      el('p', {}, el('b', {}, `Week ${data.week.split('-W')[1]}`), ` · ${level.floorNames.join(' and ')} · ${d.name}`),
      el('p', {}, `${data.runs} run${data.runs === 1 ? '' : 's'} so far: ${data.escapes} escaped, ${data.captures} caught. Fastest escape ${fmt(data.best)}.`),
      el('p', {}, crowdClue(data.model, level)),
    ),
    el('p', { class: 'note' }, 'What your run adds: the turns you take at junctions, the hiding places you use, how long you spend in each area and a few habit numbers (running, hiding, gear). No name or account is stored; your network address is only used, scrambled, to limit how many runs one network can send. Your own creatures at home are not affected.'),
  );
  const actions = document.getElementById('everyone-actions');
  actions.prepend(el('button', { class: 'primary', onclick: () => start(app, data, level) }, 'Enter this week\'s dungeon', el('small', {}, 'Your run teaches everyone\'s creatures')));
});

function start(app, data, level) {
  const d = DIFFICULTIES[EVERYONE_DIFFICULTY];
  let sent = null;
  return app.startRun({
    kind: 'everyone', scope: 'everyone', level, model: data.model, difficulty: d.id,
    creatures: d.creatures, pace: d.pace, loadout: app.settings.loadout, stalker: app.settings.stalker,
    board: `everyone:${data.week}`,
    objective: sim => sim.player.hasKey ? 'Return to the marked exit' : 'Find the gold key · the creatures remember everyone',
    onEnd: (res, sim) => {
      sent = fetch(`${API}/run`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(contribution(sim, data.week)) })
        .then(async r => ({ ok: r.ok, data: await r.json().catch(() => ({})) }))
        .catch(() => ({ ok: false, data: { error: 'no connection' } }));
    },
    extraSummary: () => {
      const { el } = app.ui;
      const p = el('p', { class: 'card' }, 'Teaching the shared dungeon…');
      sent?.then(r => {
        p.textContent = r.ok
          ? `Your run is now part of the dungeon's memory: run ${r.data.you} this week (${r.data.escapes} escaped, ${r.data.captures} caught, fastest ${fmt(r.data.best)}).`
          : r.data.error === 'no connection' ? 'This run could not reach the shared dungeon, so it did not teach it.' : `The shared dungeon did not take this run: ${r.data.error ?? 'unknown reason'}.`;
      });
      return p;
    },
    retry: a => modes.everyone(a),
  });
}
