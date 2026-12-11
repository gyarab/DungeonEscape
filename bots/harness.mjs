#!/usr/bin/env node
// Headless bot harness (QA-008, QA-012). Runs the production grid, collision, pathfinding,
// creatures, counter-plans and learning on committed seeds, with bots that keep habits.
//   node bots/harness.mjs [--bots=route,hide,switch] [--attempts=9] [--difficulty=dark|all]
//        [--seeds=1,2] [--rate=1] [--retention=0.82] [--captures=both|on|off] [--json]
import { generateDungeon } from '../js/maps/dungeon.js';
import { Sim } from '../js/game/sim.js';
import { Pilot } from './pilot.js';
import { astar } from '../js/core/pathfind.js';
import { emptyModel, train, odds, scoreTrail, decisionsFromTrail } from '../js/ai/memory.js';
import { DIFFICULTIES } from '../js/maps/themes.js';
import { pickSeeds, routesFor } from './routes.js';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

export function runAttempt({ level, model, bot, attempt, difficulty, captures, routes, hide, opts = {} }) {
  const d = DIFFICULTIES[difficulty];
  const sim = new Sim({ level, model: JSON.parse(JSON.stringify(model)), difficulty, loadout: ['decoy', 'wedge'], options: { creatures: d.creatures, pace: d.pace, captures, runIndex: model.runs } });
  const pilot = new Pilot(sim);
  const L = sim.level;
  const escape = bot === 'switch' && attempt >= 4 ? routes.b : routes.a;
  const plan = [{ route: routes.toKey }, ...(bot === 'hide' && hide ? [{ hide }] : []), { route: escape }];
  let step = 0, hideT = 0;
  const m = { encounters: 0, waitingBranch: { a: 0, b: 0 }, reachAfterKey: null };
  const aSet = new Set(routes.a), bSet = new Set(routes.b);
  const startStep = () => {
    const s = plan[step];
    if (!s) return;
    if (s.route) { const i = s.route.indexOf(sim.player.cell); pilot.go(s.route[s.route.length - 1], { route: i >= 0 ? s.route.slice(i) : null }); if (!pilot.route.length) pilot.go(s.route[s.route.length - 1]); }
    if (s.hide) pilot.go(s.hide.entrance);
  };
  startStep();
  const seenWaiting = new Set();
  while (!sim.outcome && sim.t < (opts.maxT ?? 420)) {
    const s = plan[step];
    let input = pilot.input();
    if (s?.hide) {
      if (sim.player.hidden) { hideT += 0.05; input = { pressed: new Set(hideT > 6 ? ['interact'] : []) }; if (hideT > 6) { step++; hideT = 0; } }
      else if (pilot.done && sim.player.cell === s.hide.entrance) {
        const c = L.center(s.hide.id);
        input = { yaw: Math.atan2(-(c.x - sim.player.x), -(c.z - sim.player.z)), pressed: new Set(['interact']) };
      }
    } else if (pilot.done && s) { step++; startStep(); }
    if (!sim.player.hidden && plan[step]?.route && pilot.done && step < plan.length) startStep();
    sim.update(0.05, input); sim.out.length = 0;
    if (s?.hide && !sim.player.hidden && step < plan.length && plan[step] !== s) startStep();
    // measurements after the key
    if (sim.keyTaken) {
      for (const c of sim.creatures) {
        const d2 = Math.hypot(c.x - sim.player.x, c.z - sim.player.z);
        if (c.f === sim.player.f && d2 < 3 && m.reachAfterKey == null) m.reachAfterKey = sim.t - sim.keyTime;
        if ((c.state === 'ambush') && c.settled && c.plan) {
          const key = c.id + ':' + c.plan.spot;
          if (!seenWaiting.has(key)) { seenWaiting.add(key); if (aSet.has(c.plan.spot)) m.waitingBranch.a++; else if (bSet.has(c.plan.spot)) m.waitingBranch.b++; }
          if (c.f === sim.player.f && d2 < 2.5 && !seenWaiting.has('enc' + key)) { seenWaiting.add('enc' + key); m.encounters++; }
        }
      }
    }
  }
  const run = sim.runRecord();
  const res = sim.results();
  // turn odds at the first split between the two escapes, from the pre-run model
  const split = routes.split;
  let splitOdds = null;
  if (split) {
    const o = odds(model, L, split.prev, split.cell, 'escape');
    const taken = escape === routes.a ? split.a : split.b;
    splitOdds = o.find(x => x.next === taken)?.p ?? 0;
  }
  const score = scoreTrail(model, L, run.trail, run.keyTime, 4);
  const plans = sim.rec.decisions.filter(d => d.kind === 'ambush');
  const onRoute = plans.filter(p => new Set(escape).has(p.target)).length;
  return {
    attempt, bot, outcome: sim.outcome ?? 'timeout', time: +sim.t.toFixed(1), splitOdds: splitOdds == null ? null : +splitOdds.toFixed(3),
    accuracy: +score.accuracy.toFixed(3), nextMove: +score.nextMove.toFixed(3), plans: plans.length, plansOnRoute: onRoute,
    reachAfterKey: m.reachAfterKey == null ? null : +m.reachAfterKey.toFixed(1), encounters: m.encounters, waitingBranch: m.waitingBranch,
    contacts: sim.stats.contacts, lockerChecks: res.lockerChecks.length, checkedOccupied: res.lockerChecks.filter(c => c.occupied).length,
    progress: progress(sim, routes, escape), route: escape === routes.a ? 'A' : 'B', run, sim,
  };
}
function progress(sim, routes, escape) {
  if (sim.outcome === 'escape') return 1;
  if (!sim.keyTaken) return 0;
  const i = escape.indexOf(sim.player.cell);
  return +(0.5 + 0.5 * Math.max(0, i) / escape.length).toFixed(2);
}

export function runBot({ seed, difficulty, bot, attempts = 9, captures = true, rate = 1, retention = 0.82 }) {
  const level = generateDungeon({ seed, difficulty });
  const routes = routesFor(level);
  const hide = bot === 'hide' ? routes.hide : null;
  let model = emptyModel(level.meta.mapKey);
  const out = [];
  for (let a = 0; a < attempts; a++) {
    const r = runAttempt({ level, model, bot, attempt: a, difficulty, captures, routes, hide });
    model = JSON.parse(JSON.stringify(model));
    if (r.sim.model.checked) model.checked = r.sim.model.checked;
    train(model, level, r.run, { rate: rate * DIFFICULTIES[difficulty].learning, retention });
    delete r.run; delete r.sim;
    out.push(r);
  }
  return { seed, difficulty, bot, captures, attempts: out, hidePref: hide ? model.hides[hide.index] ?? 0 : null, model };
}

export function summary(res) {
  const rows = res.attempts;
  const avg = (k, from, to) => { const v = rows.slice(from, to).map(r => r[k]).filter(x => x != null); return v.length ? +(v.reduce((a, b) => a + b, 0) / v.length).toFixed(3) : null; };
  return {
    seed: res.seed, difficulty: res.difficulty, bot: res.bot, capturesOn: res.captures,
    splitOdds: rows.map(r => r.splitOdds), accuracy: rows.map(r => r.accuracy),
    early: { splitOdds: avg('splitOdds', 0, 1), accuracy: avg('accuracy', 0, 1) },
    learned: { splitOdds: avg('splitOdds', 2, 4), accuracy: avg('accuracy', 2, 4) },
    afterSwitch: { splitOdds: avg('splitOdds', 4, 6), accuracy: avg('accuracy', 4, 6) },
    late: { splitOdds: avg('splitOdds', 7, 9), accuracy: avg('accuracy', 7, 9) },
    plans: rows.map(r => r.plans), plansOnRoute: rows.map(r => r.plansOnRoute), encounters: rows.map(r => r.encounters),
    reachAfterKey: rows.map(r => r.reachAfterKey), waitingBranch: rows.map(r => `${r.waitingBranch.a}/${r.waitingBranch.b}`),
    escapes: rows.filter(r => r.outcome === 'escape').length, captured: rows.filter(r => r.outcome === 'capture').length,
    contacts: rows.map(r => r.contacts), lockerChecks: rows.map(r => r.lockerChecks), checkedOccupied: rows.map(r => r.checkedOccupied),
    progress: rows.map(r => r.progress), hidePref: res.hidePref,
  };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const args = Object.fromEntries(process.argv.slice(2).map(a => { const [k, v] = a.replace(/^--/, '').split('='); return [k, v ?? true]; }));
  const bots = String(args.bots ?? 'route,hide,switch').split(',');
  const diffs = args.difficulty === 'all' || !args.difficulty ? Object.keys(DIFFICULTIES) : String(args.difficulty).split(',');
  const capModes = args.captures === 'on' ? [true] : args.captures === 'off' ? [false] : [false, true];
  const results = [];
  for (const difficulty of diffs) {
    const seeds = args.seeds ? String(args.seeds).split(',').map(Number) : pickSeeds(difficulty).slice(0, Number(args.count ?? 3));
    for (const seed of seeds) for (const bot of bots) for (const captures of capModes) {
      const s = summary(runBot({ seed, difficulty, bot, captures, attempts: Number(args.attempts ?? 9), rate: Number(args.rate ?? 1), retention: Number(args.retention ?? 0.82) }));
      results.push(s);
      if (!args.json) {
        console.log(`\n${difficulty} seed ${seed} · ${bot} bot · captures ${captures ? 'on' : 'off'}`);
        console.log(`  split odds   ${s.splitOdds.map(v => v == null ? '–' : v.toFixed(2)).join(' ')}`);
        console.log(`  4-step acc.  ${s.accuracy.map(v => v.toFixed(2)).join(' ')}`);
        console.log(`  ambush plans ${s.plans.join(' ')}   on route ${s.plansOnRoute.join(' ')}   waiting A/B ${s.waitingBranch.join(' ')}`);
        console.log(`  walked into a waiting creature ${s.encounters.join(' ')}   reach after key ${s.reachAfterKey.map(v => v ?? '–').join(' ')}`);
        console.log(`  locker checks ${s.lockerChecks.join(' ')} (occupied ${s.checkedOccupied.join(' ')})${s.hidePref != null ? `   hide preference ${s.hidePref.toFixed(2)}` : ''}`);
        console.log(`  escapes ${s.escapes}  captures ${s.captured}  contacts ${s.contacts.join(' ')}  progress ${s.progress.join(' ')}`);
      }
    }
  }
  if (args.json) console.log(JSON.stringify(results, null, 1));
  if (args.out) fs.writeFileSync(args.out, JSON.stringify(results, null, 1));
}
