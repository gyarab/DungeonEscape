// The Keeper's Route campaign (CAM-003, BFL-003, BFL-005), the evidence wall (CAM-005),
// contracts (REP-004) and the expedition (REP-005), plus the extras menu.
import { registerMode, modes } from '../modes.js';
import { CREATURE_NAMES } from '../ai/creature.js';
import { buildSideMap, SIDE_MAPS, mergeSite } from '../maps/sidemaps.js';
import { sideConfig } from './side.js';
import { progress } from '../progress.js';
import { drawFloor } from '../ui/mapdraw.js';
import { storage } from '../core/storage.js';

export const CHAPTERS = [
  { id: 'tower', title: 'I. The Bell Tower', map: 'tower', text: 'The keeper\'s route begins where the last escapee left a note: at the top of the tower.' },
  { id: 'service', title: 'II. The Service Wing', map: 'service', text: 'The second escapee came through the service halls. The breaker still works.' },
  { id: 'cistern', title: 'III. The Flooded Cistern', map: 'cistern', text: 'The third went under, through the water. The pump still thumps when started.' },
  { id: 'blackout', title: 'IV. The Blackout', legs: ['service', 'cistern', 'tower'], text: 'The power fails. Return through all three sites in the dark, your torch unlit at the start of each leg, back to the Bell Tower.' },
];
const HABIT_NAMES = { earlySprint: 'Sprints early', hiding: 'Hides', doubleBack: 'Doubles back', gear: 'Uses decoys and wedges', saving: 'Saves gear', sprintShare: 'Runs a lot', decoyUse: 'Uses decoys', wedgeUse: 'Uses wedges' };

// ---------------- evidence (CAM-005), recorded after every ordinary run ----------------
registerMode('recordEvidence', (res, sim, cfg) => {
  const c = progress.campaign();
  const map = sim.level.meta.map;
  for (const n of sim.flags.notes ?? []) if (!c.notes.includes(n)) c.notes.push(n);
  if (res.outcome === 'escape' && sim.flags.relic && !c.relics.includes(sim.flags.relic)) {
    c.relics.push(sim.flags.relic);
    if (new Set(c.relics).size >= 2) progress.unlockMode('archivist');
  }
  // broad habits blend toward this run (transferred across chapters)
  const h = sim.runRecord().habits;
  for (const [k, v] of Object.entries(h)) c.habits[k] = (c.habits[k] ?? 0) * 0.7 + v * 0.3;
  for (const d of sim.rec.decisions.filter(d => d.kind === 'stakeout' || d.kind === 'ambush').slice(0, 3)) {
    c.encounters.push({
      map, mapName: SIDE_MAPS[map]?.name ?? 'Dungeon', mapKey: sim.level.meta.mapKey, chapter: cfg.chapter ?? null, date: new Date().toISOString().slice(0, 10),
      kind: d.trap ?? d.kind, creature: d.creature, reason: d.reason, target: d.target, at: d.at, player: d.player, t: d.t,
      route: res.trail.slice(-300), outcome: res.outcome,
      bypassed: d.kind === 'stakeout' && map === 'tower' && res.outcome === 'escape' && !sim.flags.ladderEscape,
      seed: sim.level.meta.seed, difficulty: cfg.difficulty, layout: sim.level.meta.layout,
    });
  }
  progress.saveCampaign(c);
});

function levelFor(e) {
  if (SIDE_MAPS[e.map]) return buildSideMap(e.map);
  return null;
}

registerMode('evidence', (app, from = 'menu') => {
  const { el } = app.ui;
  const c = progress.campaign();
  const back = () => from === 'pause' ? app.pause() : from === 'results' ? app.report.show(app.lastResults, app.sim, app.run) : app.title();
  const notes = c.notes.map(m => el('li', {}, `${SIDE_MAPS[m]?.name ?? m}: ${SIDE_MAPS[m]?.notes?.[0] ?? ''}`));
  const relics = c.relics.map(m => el('li', {}, `Relic of the ${SIDE_MAPS[m]?.name ?? m} escapee`));
  const habits = Object.entries(c.habits).filter(([, v]) => v > 0.02).sort((a, b) => b[1] - a[1]).map(([k, v]) => el('div', { class: 'habit' }, el('span', {}, HABIT_NAMES[k] ?? k), el('i', { style: `width:${Math.round(Math.min(1, v) * 160)}px` })));
  const viewer = el('div', {});
  const encounters = [...c.encounters].reverse().map(e => el('button', { onclick: () => show(e) }, `${e.mapName}: ${e.creature} ${e.kind}`, el('small', {}, `${e.date} · ${e.outcome === 'escape' ? 'escaped' : 'caught'}${e.bypassed ? ' · bypassed the ladder stakeout' : ''}`)));
  const show = e => {
    const L = levelFor(e);
    if (!L) { viewer.replaceChildren(el('p', { class: 'note' }, `${e.reason} (generated dungeon; the floor map is shown in that run's report)`)); return; }
    const f = e.at?.f ?? 0;
    const cv = el('canvas', { width: 420, height: 420 });
    drawFloor(cv.getContext('2d'), L, f, { route: e.route, target: e.target >= 0 ? e.target : null, player: e.player, creatures: [{ ...e.at, kind: e.creature, awake: true }], label: L.floorNames[f] });
    viewer.replaceChildren(el('h3', {}, `${CREATURE_NAMES[e.creature] ?? 'The Hunter'}: ${e.reason}`), el('p', {}, `${e.outcome === 'escape' ? 'The attempt ended in an escape' : 'The attempt ended in a capture'}${e.bypassed ? ', bypassing the ladder stakeout' : ''}.`), cv,
      el('p', { class: 'note' }, 'Blue line: your actual route. Crosshair: its target. Dots: where you and the creature were when it decided.'));
  };
  app.screen(
    el('h2', {}, 'Evidence wall'),
    el('h3', {}, 'Maintenance notes'), notes.length ? el('ul', {}, ...notes) : el('p', { class: 'note' }, 'None yet. Read notes on the side maps with E.'),
    el('h3', {}, 'Archive relics'), relics.length ? el('ul', {}, ...relics) : el('p', { class: 'note' }, 'None yet. Break open a vault after taking the key and escape with its relic.'),
    el('h3', {}, 'What the creatures think you do'), habits.length ? el('div', { class: 'habits' }, ...habits) : el('p', { class: 'note' }, 'No habits learned yet.'),
    el('h3', {}, 'Learned trap encounters'), encounters.length ? el('div', { class: 'menu' }, ...encounters) : el('p', { class: 'note' }, 'No ambushes or traps recorded yet.'),
    viewer,
    el('div', { class: 'row' }, el('button', { onclick: back }, 'Back')),
  );
});

// ---------------- campaign ----------------
function campaignConfig(chapter, leg = 0) {
  const c = progress.campaign();
  const ch = CHAPTERS[chapter];
  const map = ch.legs ? ch.legs[leg] : ch.map;
  const blackout = Boolean(ch.legs);
  const cfg = sideConfig(map, { scope: 'campaign', site: c.sites[map], chapter: ch.id });
  const lvl = cfg.level;
  if (blackout) { lvl.meta.dark = true; lvl.meta.lanternUnlit = true; lvl.meta.blackout = true; lvl.floorNames = lvl.floorNames.map(n => `${n} (blackout)`); }
  cfg.options = { lanternUnlit: blackout };
  cfg.onStart = sim => {
    // general habits travel between chapters; paths and ladder knowledge stay with the site
    for (const [k, v] of Object.entries(c.habits)) if ((sim.startModel.habits[k] ?? 0) < v) sim.startModel.habits[k] = v;
    if (blackout) sim.caption(`The Blackout, leg ${leg + 1} of 3: ${SIDE_MAPS[map].name}. Your torch is out.`, 'hint');
  };
  cfg.onEnd = (res, sim) => {
    const cc = progress.campaign();
    cc.sites[map] = mergeSite(cc.sites[map], { ...res.siteChanges, relaySpent: Boolean(sim.flags.relayUsed) });
    if (res.outcome === 'escape') {
      if (blackout && leg < 2) cc.blackoutLeg = leg + 1;
      else {
        if (!cc.completed.includes(ch.id)) cc.completed.push(ch.id);
        cc.chapter = Math.max(cc.chapter, chapter + 1);
        if (blackout) cc.blackoutLeg = 0;
        if (ch.id === 'service') progress.unlockMode('rescue');
      }
    }
    progress.saveCampaign(cc);
  };
  cfg.extraSummary = res => {
    const { el } = window.app.ui;
    if (res.outcome !== 'escape') return el('p', { class: 'note' }, blackout ? `Leg ${leg + 1} will restart. Progress through the earlier legs is saved.` : 'The chapter will restart. The creatures remember this attempt.');
    return el('p', {}, blackout && leg < 2 ? `Leg ${leg + 1} of 3 done. Next: ${SIDE_MAPS[ch.legs[leg + 1]].name}.` : `${ch.title} complete.`);
  };
  cfg.retry = app => {
    const cc = progress.campaign();
    const nextLeg = blackout ? (cc.blackoutLeg ?? 0) : 0;
    app.startRun(campaignConfig(chapter, nextLeg));
  };
  return cfg;
}

registerMode('campaignMenu', app => {
  const { el } = app.ui;
  const c = progress.campaign();
  app.screen(
    el('h2', {}, "The Keeper's Route"),
    el('p', {}, 'Follow three earlier escapees through the Bell Tower, the Service Wing and the Flooded Cistern, then return through all of them in the dark. The creatures carry your general habits from chapter to chapter; what you change at a site stays changed.'),
    el('div', { class: 'menu' }, ...CHAPTERS.map((ch, i) => {
      const open = i <= c.chapter;
      const done = c.completed.includes(ch.id);
      const sub = !open ? 'Locked: finish the previous chapter' : `${done ? 'Completed · replay' : 'Play'}${ch.legs && c.blackoutLeg ? ` · leg ${c.blackoutLeg + 1} of 3` : ''} — ${ch.text}`;
      return el('button', { disabled: !open, class: open && !done ? 'primary' : '', onclick: () => open && window.app.startRun(campaignConfig(i, ch.legs ? (c.blackoutLeg ?? 0) : 0)) }, ch.title, el('small', {}, sub));
    })),
    el('div', { class: 'row' },
      el('button', { onclick: () => modes.evidence(app, 'menu') }, 'Evidence wall'),
      el('button', { onclick: () => { if (confirm('Restart the campaign? Chapters, site changes and campaign creature memory are cleared. Relics and notes stay on the evidence wall.')) { const old = progress.campaign(); progress.saveCampaign({ ...progress.campaign(), chapter: 0, completed: [], sites: {}, blackoutLeg: 0, relics: old.relics, notes: old.notes }); for (const k of storage.keys()) if (k.startsWith('model:campaign:')) storage.remove(k); modes.campaignMenu(app); } } }, 'Restart campaign'),
      el('button', { onclick: () => app.title() }, 'Back')),
  );
});

// ---------------- contracts (REP-004) ----------------
export const CONTRACTS = {
  lightsOut: { name: 'Lights Out', map: 'cistern', text: 'Escape the Flooded Cistern without ever lighting your torch.', options: { lanternUnlit: true }, check: (res) => res.outcome === 'escape' && !res.flags.litEver },
  wrongLanding: { name: 'Wrong Landing', map: 'tower', text: 'Pull the Bell Tower creature toward the bell, then leave by the maintenance ladder.', check: res => res.outcome === 'escape' && res.flags.rangBell && res.flags.ladderEscape },
  holdBreath: { name: 'Hold Your Breath', map: 'service', text: 'Survive a creature checking the locker you are hiding in, then escape.', check: res => res.outcome === 'escape' && res.hideSurvived },
  archivist: { name: 'The Archivist', map: 'foundry', locked: () => !progress.unlocks().archivist, text: 'Unlocked by two relics. Escape the Iron Foundry with a vault relic after tripping the archive relay.', check: res => res.outcome === 'escape' && res.flags.relic && res.flags.relayUsed },
};
function contractConfig(id) {
  const k = CONTRACTS[id];
  const cfg = sideConfig(k.map, { scope: 'main', contract: id });
  cfg.kind = 'contract';
  cfg.options = k.options ?? {};
  cfg.objective = sim => `${k.name}: ${k.text}`;
  cfg.onEnd = res => { if (k.check(res)) progress.completeContract(id, res.time); };
  cfg.extraSummary = res => { const { el } = window.app.ui; return el('p', {}, k.check(res) ? `Contract complete: ${k.name}.` : `Contract not met: ${k.text}`); };
  cfg.retry = app => app.startRun(contractConfig(id));
  return cfg;
}

// ---------------- expedition (REP-005) ----------------
const STAGES = ['service', 'cistern', 'tower'];
function expeditionConfig(state) {
  const map = STAGES[state.stage];
  const cfg = sideConfig(map, { scope: 'main' });
  cfg.kind = 'expedition';
  cfg.options = { oil: state.oil, inventory: state.inv };
  cfg.objective = sim => `Expedition stage ${state.stage + 1} of 3 · ${sim.player.hasKey ? 'return to the exit' : 'find the gold key'} · total ${window.app.ui.fmtTime(state.total + sim.t)}`;
  cfg.onEnd = (res, sim) => {
    if (res.outcome !== 'escape') { state.failed = true; return; }
    state.total += res.time;
    state.oil = sim.player.oil;
    state.inv = { stones: sim.player.inv.stones, decoy: sim.player.inv.decoy, wedge: sim.player.inv.wedge, spareOil: sim.player.inv.spareOil, potionSpeed: sim.player.inv.potionSpeed, potionInvis: sim.player.inv.potionInvis };
    state.stage++;
    if (state.stage >= STAGES.length) {
      const e = progress.expedition();
      e.best = [...(e.best ?? []), { time: state.total, date: new Date().toISOString().slice(0, 10) }].sort((a, b) => a.time - b.time).slice(0, 5);
      progress.saveExpedition(e);
      state.done = true;
    }
  };
  cfg.extraSummary = res => {
    const { el, fmtTime } = window.app.ui;
    if (state.failed) return el('p', {}, 'Caught. The expedition restarts at stage one.');
    if (state.done) return el('p', {}, `Expedition complete in ${fmtTime(state.total)} (combined).`);
    return el('p', {}, `Stage done. Combined time ${fmtTime(state.total)}. Next: ${SIDE_MAPS[STAGES[state.stage]].name}.`);
  };
  cfg.retry = app => state.failed || state.done ? modes.expedition(app) : intermission(app, state);
  return cfg;
}
function intermission(app, state) {
  const { el } = app.ui;
  const pick = what => {
    if (what === 'oil') state.oil = Math.min(100, state.oil + 45);
    else state.inv[what] = (state.inv[what] ?? 0) + 1;
    app.startRun(expeditionConfig(state));
  };
  app.screen(
    el('h2', {}, `Intermission before ${SIDE_MAPS[STAGES[state.stage]].name}`),
    el('p', {}, `Torch oil ${Math.round(state.oil)} · stones ${state.inv.stones ?? 0} · decoys ${state.inv.decoy ?? 0} · wedges ${state.inv.wedge ?? 0}. Choose one:`),
    el('div', { class: 'menu' },
      el('button', { onclick: () => pick('oil') }, 'Refill the torch (+45 oil)'),
      el('button', { onclick: () => pick('decoy') }, 'A fresh wind-up decoy'),
      el('button', { onclick: () => pick('wedge') }, 'A fresh door wedge')),
  );
}
registerMode('expedition', app => {
  const { el, fmtTime } = app.ui;
  const best = progress.expedition().best ?? [];
  app.screen(
    el('h2', {}, 'Expedition'),
    el('p', {}, 'Service Wing, Flooded Cistern and Bell Tower back to back. Torch oil and tools carry over; between stages choose a refill or a fresh tool. A capture sends you back to stage one. Combined times are kept separately from the single maps.'),
    best.length ? el('ol', {}, ...best.map(b => el('li', {}, `${fmtTime(b.time)} · ${b.date}`))) : el('p', { class: 'note' }, 'No completed expeditions yet.'),
    el('div', { class: 'row' }, el('button', { class: 'primary', onclick: () => app.startRun(expeditionConfig({ stage: 0, total: 0, oil: 80, inv: { stones: 2, decoy: 1, wedge: 1 } })) }, 'Start the expedition'), el('button', { onclick: () => modes.extrasMenu(app) }, 'Back')),
  );
});

// ---------------- extras ----------------
registerMode('extrasMenu', app => {
  const { el, fmtTime } = app.ui;
  const done = progress.contracts();
  const u = progress.unlocks();
  app.screen(
    el('h2', {}, 'Contracts, expedition and more'),
    el('h3', {}, 'Contracts'), el('p', { class: 'note' }, 'Completion records are kept apart from speed records.'),
    el('div', { class: 'menu' }, ...Object.entries(CONTRACTS).map(([id, k]) => {
      const locked = k.locked?.();
      return el('button', { disabled: locked, onclick: () => !locked && app.startRun(contractConfig(id)) }, k.name, el('small', {}, locked ? 'Locked: escape with relics from two different sites' : `${k.text}${done[id] ? ` · done ×${done[id].count}, best ${fmtTime(done[id].best)}` : ''}`));
    })),
    el('h3', {}, 'More'),
    el('div', { class: 'menu' },
      el('button', { onclick: () => modes.expedition(app) }, 'Expedition', el('small', {}, 'Three maps back to back, gear carries over')),
      el('button', { disabled: !u.rescue, onclick: () => u.rescue && modes.rescue?.(app) }, 'Service Wing rescue', el('small', {}, u.rescue ? 'Guide a wounded survivor out' : "Unlocks after chapter II of The Keeper's Route")),
      el('button', { onclick: () => modes.coop?.(app) }, 'Two-player operator mission', el('small', {}, 'One explorer, one operator on the cameras and gate')),
      el('button', { onclick: () => modes.workshop?.(app) }, 'Challenge Workshop', el('small', {}, 'Move the key and tools, pick a habit, share the code'))),
    el('div', { class: 'row' }, el('button', { onclick: () => app.title() }, 'Back')),
  );
});
