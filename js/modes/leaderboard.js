// Leaderboards (LB-001): the screen on the title menu, and the "post your time" card on the
// report after an escape on a shared layout (today's Daily, this week's shared dungeon, a side map).
// The server replays the run before it accepts the time; see js/share/leaderboard.js.
import { registerMode, modes } from '../modes.js';
import { storage } from '../core/storage.js';
import { SIDE_MAPS } from '../maps/sidemaps.js';
import { dailySeed } from '../maps/themes.js';
import { weekKey } from '../share/everyone.js';
import { boardFor, boardName, cleanName, submission } from '../share/leaderboard.js';

const API = 'api/leaderboard';
const fmt = s => `${Math.floor(s / 60)}:${(s % 60).toFixed(2).padStart(5, '0')}`;

// a random id for this browser, so a better time replaces your own entry (no account, no name kept)
function playerId() {
  let id = storage.read('lbPlayer');
  if (!/^[a-f0-9]{16,32}$/.test(id ?? '')) {
    const b = new Uint8Array(12); crypto.getRandomValues(b);
    id = [...b].map(x => x.toString(16).padStart(2, '0')).join('');
    storage.write('lbPlayer', id);
  }
  return id;
}

async function fetchBoard(board) {
  try {
    const r = await fetch(`${API}?board=${encodeURIComponent(board)}`);
    const data = await r.json();
    return r.ok ? data : { error: data.error ?? 'unavailable' };
  } catch { return { error: 'no connection' }; }
}

function table(el, data, mine) {
  if (data.error) return el('p', { class: 'note' }, data.error === 'no connection' ? 'The leaderboards need a connection to balatrobot.com.' : `Not available: ${data.error}.`);
  if (!data.top.length) return el('p', { class: 'note' }, 'No times yet. Escape here and post yours to take first place.');
  return el('table', { class: 'board' },
    el('thead', {}, el('tr', {}, el('th', {}, '#'), el('th', {}, 'Explorer'), el('th', {}, 'Time'))),
    el('tbody', {}, ...data.top.map(r => el('tr', { class: mine && r.name === mine.name && Math.abs(r.time - mine.time) < 0.005 ? 'mine' : '' },
      el('td', {}, String(r.rank)), el('td', {}, r.name), el('td', {}, fmt(r.time))))),
    el('caption', {}, `${data.total} explorer${data.total === 1 ? '' : 's'} on this board`));
}

export function boardList() {
  return [
    [`daily:${dailySeed().key}`, "Today's Daily Challenge"],
    [`everyone:${weekKey()}`, "This week's shared dungeon"],
    ...Object.entries(SIDE_MAPS).map(([id, def]) => [`map:${id}`, def.name]),
  ];
}

registerMode('leaderboards', async (app, pick) => {
  const { el } = app.ui;
  const list = boardList();
  const board = pick ?? list[0][0];
  const body = el('div', {}, el('p', { class: 'note' }, 'Loading…'));
  app.screen(
    el('h2', {}, 'Leaderboards'),
    el('p', { class: 'note' }, 'Fastest escapes on the layouts every player shares. Every time is checked against the run itself before it counts. Post yours from the report after an escape.'),
    el('div', { class: 'row tabs' }, ...list.map(([b, label]) => el('button', { class: b === board ? 'primary' : '', onclick: () => modes.leaderboards(app, b) }, label))),
    body,
    el('div', { class: 'row' }, el('button', { onclick: () => app.title() }, 'Back')),
  );
  const data = await fetchBoard(board);
  body.replaceChildren(el('h3', {}, boardName(board)), table(el, data, storage.read(`lbMine:${board}`)));
});

// the report card after an escape; null when the run is not on a leaderboard
export function leaderboardCard(app, res, sim, cfg) {
  const board = res.outcome === 'escape' ? boardFor(cfg) : null;
  if (!board) return null;
  const { el } = app.ui;
  const input = el('input', { type: 'text', maxlength: 16, placeholder: 'Nickname', value: storage.read('lbName') ?? '', 'aria-label': 'Nickname for the leaderboard' });
  const status = el('p', { class: 'note' }, `Your time ${fmt(sim.t)} on ${boardName(board)}. Only your nickname and the time are shown.`);
  const button = el('button', { class: 'primary' }, 'Post my time');
  const card = el('div', { class: 'card leaderboard-post' }, el('h3', {}, 'Leaderboard'), status, el('div', { class: 'row' }, input, button));
  const payload = submission(sim, board, '', playerId());   // taken now: the sim is gone after the report
  button.addEventListener('click', async () => {
    const name = cleanName(input.value);
    if (!name) { status.textContent = 'Pick a nickname of 2 to 16 letters or digits.'; return; }
    storage.write('lbName', name);
    button.disabled = true; status.textContent = 'Checking your run…';
    try {
      const r = await fetch(API, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...payload, name }) });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) { status.textContent = d.error ?? 'The leaderboard did not take this time.'; button.disabled = false; return; }
      storage.write(`lbMine:${board}`, { name, time: d.best });
      status.replaceChildren(d.improved ? `Posted: rank ${d.rank} of ${d.total} with ${fmt(d.time)}. ` : `Your best stays ${fmt(d.best)} (rank ${d.rank} of ${d.total}). `,
        el('a', { href: '#', onclick: e => { e.preventDefault(); modes.leaderboards(app, board); } }, 'See the board'));
      button.remove(); input.remove();
    } catch { status.textContent = 'No connection to the leaderboard.'; button.disabled = false; }
  });
  return card;
}
