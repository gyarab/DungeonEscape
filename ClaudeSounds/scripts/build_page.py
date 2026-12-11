"""Write ClaudeSounds/index.html from manifest.json (data is inlined so the page also opens from disk)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
manifest = json.loads((ROOT / "manifest.json").read_text())
ROUND = sys.argv[1] if len(sys.argv) > 1 else "full set"
GROUPS = ["Test set (reviewed)", "Player and equipment", "Creatures and hiding", "Dungeon mechanisms and events", "Ambience and interface"]
for s in manifest["sounds"]:
    if not s.get("group"):
        s["group"] = GROUPS[0]
# Cache-busting: the same file name is reused when a sound is redone, and the local server sends no
# Cache-Control, so browsers could keep playing the old take. Add each file's write time to its URL.
for s in manifest["sounds"]:
    # Bumps whenever a sound is regenerated, so marks left in the browser from an older round are cleared.
    s["page_version"] = len(s.get("review_history", []))
    for t in s["takes"]:
        for r in t:
            for k in ("ogg", "spectrogram", "file"):
                f = ROOT / r[k]
                if f.exists():
                    r[k] = f"{r[k]}?v={int(f.stat().st_mtime)}"
data = json.dumps(manifest).replace("</", "<\\/")

PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Dungeon Escape · sound review</title>
<style>
:root{--bg:#121110;--panel:#1b1a18;--line:#2e2b27;--text:#e6e1d8;--dim:#9a9389;--amber:#d9a441;--green:#7fb069;--red:#c8553d}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:15px/1.45 system-ui,sans-serif}
header{position:sticky;top:0;z-index:5;background:#121110ee;backdrop-filter:blur(6px);border-bottom:1px solid var(--line);padding:10px 20px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
header h1{font-size:17px;margin:0 10px 0 0;font-weight:600}
header .grow{flex:1}
button{background:#2a2723;color:var(--text);border:1px solid #3a3631;border-radius:6px;padding:5px 10px;font:inherit;font-size:14px;cursor:pointer}
button:hover{border-color:var(--amber)}
button.primary{background:var(--amber);color:#1a1408;border-color:var(--amber);font-weight:600}
button.on{border-color:var(--amber);color:var(--amber)}
main{max-width:1180px;margin:0 auto;padding:16px 20px 80px}
.intro{color:var(--dim);max-width:860px}
nav.toc{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:12px 16px;margin:14px 0;columns:3 260px;font-size:13px}
nav.toc h4{margin:6px 0 4px;font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:var(--dim);break-after:avoid}
nav.toc a{display:flex;gap:6px;color:var(--text);text-decoration:none;padding:1px 0;font-family:ui-monospace,monospace;font-size:12.5px}
nav.toc a:hover{color:var(--amber)}
nav.toc .dot{width:8px;height:8px;border-radius:50%;margin-top:5px;flex:none;background:#4a4640}
nav.toc .dot.done{background:var(--green)} nav.toc .dot.part{background:var(--amber)} nav.toc .dot.appr{background:#4f7a3f}
h2.group{font-size:13px;text-transform:uppercase;letter-spacing:.08em;color:var(--amber);margin:34px 0 0}
section.sound{background:var(--panel);border:1px solid var(--line);border-radius:10px;margin:14px 0;padding:14px 18px}
section.sound.approved{border-color:#33452b}
section.sound h3.id{margin:0;font-size:18px;font-family:ui-monospace,monospace;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.meta{color:var(--dim);font-size:13px;margin:3px 0 8px}
.prompt{font-size:12.5px;color:var(--dim);font-style:italic}
.take{border-top:1px solid var(--line);padding:12px 0 4px;display:grid;grid-template-columns:minmax(260px,340px) 1fr;gap:16px}
.take.best{background:linear-gradient(90deg,#d9a44114,transparent 60%)}
.take.recorded-bad{opacity:.55}
.take h4{margin:0 0 6px;font-size:15px;font-family:ui-monospace,monospace;display:flex;gap:6px;align-items:center;flex-wrap:wrap}
.badge{font-size:11px;padding:1px 6px;border-radius:9px;background:#2a2723;color:var(--dim);font-family:system-ui;font-weight:400}
.badge.warn{background:#4a2a1f;color:#f0b49f}
.badge.ok{background:#25331f;color:#a9d48f}
.controls,.vars{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0}
.vars .v{display:flex;align-items:center;gap:3px}
.vars .v.rej button:first-child{text-decoration:line-through;opacity:.5}
table.m{border-collapse:collapse;font-size:12px;color:var(--dim);margin-top:6px}
table.m td{padding:1px 10px 1px 0}
table.m td:nth-child(2n){color:var(--text);font-variant-numeric:tabular-nums}
img.spec{width:100%;max-width:760px;border-radius:4px;display:block;background:#000;min-height:60px}
textarea{width:100%;min-height:46px;background:#14130f;color:var(--text);border:1px solid var(--line);border-radius:6px;padding:7px;font:inherit;font-size:14px;resize:vertical}
label.best{display:inline-flex;gap:5px;align-items:center;cursor:pointer;font-size:14px}
.rate{display:flex;gap:4px}
.rate button.good.on{border-color:var(--green);color:var(--green)}
.rate button.bad.on{border-color:var(--red);color:var(--red)}
.small{font-size:12px;color:var(--dim)}
.recorded{font-size:13px;color:#a9d48f;margin:4px 0}
a{color:var(--amber)}
details.more summary{cursor:pointer;color:var(--dim);font-size:13px;margin-top:6px}
#out{position:fixed;inset:auto 20px 20px auto;width:min(560px,90vw);background:var(--panel);border:1px solid var(--amber);border-radius:10px;padding:12px;display:none;z-index:9}
#out textarea{min-height:240px;font-family:ui-monospace,monospace;font-size:12px}
.status{font-size:13px;color:var(--green)}
.hidden{display:none!important}
@media (max-width:760px){.take{grid-template-columns:1fr}}
</style>
</head>
<body>
<header>
  <h1>Sound review · __ROUND__</h1>
  <label class="small">Volume <input id="vol" type="range" min="0" max="1" step="0.01" value="0.8"></label>
  <span class="small">Show</span>
  <button data-filter="todo" class="on">To review</button><button data-filter="all">All</button><button data-filter="approved">Approved</button>
  <span class="grow"></span>
  <span class="status" id="status"></span>
  <span class="small" id="progress"></span>
  <button id="stop">Stop</button>
  <button class="primary" id="copy">Copy notes for Claude</button>
</header>
<main>
<p class="intro">Every sound from <code>SOUND_CHECKLIST.md</code>, plus the redone door. Each sound has three takes. Frequent sounds (footsteps, creature steps, stone landings, decoy ticks, ambush breaths) have 4–5 variations per take, and <b>Play sequence</b> plays them in random order at the pace the game uses. Loops play gaplessly with <b>Loop</b>, and <b>Hear seam</b> starts 4&nbsp;s before the loop point. Mark one best take per sound and rate takes ✓/✗. You can also strike out single variations with the ✗ beside them and write notes. Everything is saved in this browser. Press <b>Copy notes for Claude</b> any time and paste the text into the chat. Sounds you approved in the test rounds are under <b>Approved</b>.</p>
<nav class="toc" id="toc"></nav>
<div id="list"></div>
<p class="small">Files: <code>wav/</code> masters (48 kHz, 24-bit), <code>ogg/</code> for the game, <code>spectro/</code> spectrograms, <code>manifest.json</code> with prompts, seeds, processing, checks, licence and your recorded reviews.</p>
</main>
<div id="out"><div class="small" style="margin-bottom:6px">Copied to the clipboard. If it wasn't, copy it from here:</div><textarea id="outtext" readonly></textarea><div style="text-align:right;margin-top:6px"><button id="closeout">Close</button></div></div>
<script>
const M = __DATA__, GROUPS = __GROUPS__;
const KEY = 'dungeon-sound-review-v2';
const S = JSON.parse(localStorage.getItem(KEY) || '{}');
const save = () => { localStorage.setItem(KEY, JSON.stringify(S)); flash('Saved'); updateToc(); };
let flashT; function flash(t){const s=document.getElementById('status');s.textContent=t;clearTimeout(flashT);flashT=setTimeout(()=>s.textContent='',1200);}
const st = id => (S[id] ||= {});
// Marks are kept per sound version: a redone sound reuses its id and take names, so older marks would carry over.
for (const s of M.sounds) {
  const v = s.page_version || 0;
  if (S[s.id] && (S[s.id]._v || 0) === v) continue;
  for (const k of Object.keys(S)) if (k === s.id || k.startsWith(s.id + '_t')) delete S[k];
  S[s.id] = {_v: v};
}
localStorage.setItem(KEY, JSON.stringify(S));
const approved = s => s.review && s.review.status === 'approved';

// ---- audio: Web Audio when served over http, <audio> fallback from disk
let ctx, gain, webAudio = location.protocol.startsWith('http');
const buffers = {}, playing = new Set(), timers = new Set();
function ac(){ if(!ctx){ ctx = new AudioContext(); gain = ctx.createGain(); gain.gain.value = +vol.value; gain.connect(ctx.destination);} if(ctx.state==='suspended') ctx.resume(); return ctx; }
async function buf(url){ if(!buffers[url]){ const r = await fetch(url); buffers[url] = await ac().decodeAudioData(await r.arrayBuffer()); } return buffers[url]; }
function stopAll(){ for(const p of playing){ try{p.stop ? p.stop() : (p.pause(), p.currentTime=0);}catch{} } playing.clear(); timers.forEach(clearTimeout); timers.clear(); document.querySelectorAll('button.on[data-toggle]').forEach(b=>b.classList.remove('on')); }
async function play(url, {loop=false, offset=0, when=0}={}){
  if(webAudio){
    try{
      const b = await buf(url), src = ac().createBufferSource();
      src.buffer = b; src.loop = loop; src.connect(gain);
      src.start(ctx.currentTime + when, Math.max(0, offset < 0 ? b.duration + offset : offset));
      playing.add(src); src.onended = () => playing.delete(src); return src;
    }catch(e){ webAudio = false; }
  }
  const a = new Audio(url); a.volume = +vol.value; a.loop = loop;
  if(offset) a.addEventListener('loadedmetadata', () => { a.currentTime = offset < 0 ? a.duration + offset : offset; }, {once:true});
  const t = setTimeout(() => a.play(), when*1000); timers.add(t); playing.add(a); a.onended = () => playing.delete(a); return a;
}
vol.oninput = () => { if(gain) gain.gain.value = +vol.value; playing.forEach(p => { if(p.volume !== undefined) p.volume = +vol.value; }); };
document.getElementById('stop').onclick = stopAll;
document.addEventListener('keydown', e => { if(e.key === 'Escape') stopAll(); });

const el = (tag, attrs={}, ...kids) => { const e = document.createElement(tag); for(const [k,v] of Object.entries(attrs)){ if(k.startsWith('on')) e[k]=v; else if(v!==false && v!=null) e.setAttribute(k, v===true?'':v); } e.append(...kids.flat().filter(k=>k!=null)); return e; };
const fmt = (v, d=1) => v == null ? '–' : (+v).toFixed(d);

function metrics(c){
  const rows = [['length', fmt(c.seconds,2)+' s'], ['channels', c.channels===1?'mono':'stereo'], ['loudness', fmt(c.lufs)+' LUFS'], ['true peak', fmt(c.true_peak_dbtp)+' dBTP'],
    ['decay to −40 dB', fmt(c['decay_to_-40db_ms'],0)+' ms'], ['clipped', c.clipped_samples]];
  if(c.seam_jump_vs_mean_step != null) rows.push(['seam jump', c.seam_jump_percentile != null ? 'above '+fmt(c.seam_jump_percentile,0)+'% of steps' : fmt(c.seam_jump_vs_mean_step,2)+'× avg'], ['seam level', fmt(c.seam_level_change_db,1)+' dB']);
  if(c.stereo_correlation != null) rows.push(['stereo corr.', fmt(c.stereo_correlation,2)]);
  const t = el('table',{class:'m'}); for(let i=0;i<rows.length;i+=2){ t.append(el('tr',{}, el('td',{},rows[i][0]), el('td',{},String(rows[i][1])), rows[i+1]?el('td',{},rows[i+1][0]):null, rows[i+1]?el('td',{},String(rows[i+1][1])):null)); }
  return t;
}
function rateButtons(id){
  const s = st(id), wrap = el('span',{class:'rate'});
  const mk = (val, cls, txt, title) => { const b = el('button',{class:cls+(s.rating===val?' on':''), title}, txt); b.onclick = () => { s.rating = s.rating===val ? undefined : val; wrap.querySelectorAll('button').forEach(x=>x.classList.remove('on')); if(s.rating) b.classList.add('on'); save(); }; return b; };
  wrap.append(mk('good','good','✓','Usable'), mk('bad','bad','✗','Not usable')); return wrap;
}
function notes(id, ph){ const t = el('textarea',{placeholder:ph}); t.value = st(id).note || ''; t.oninput = () => { st(id).note = t.value; save(); }; return t; }

function takeView(sound, take, prompts, sec){
  const first = take[0], tid = `${sound.id}_t${first.take}`, tshort = 't'+first.take, rv = sound.review;
  const cls = ['take'];
  if(st(sound.id).best===tid || (!st(sound.id).best && rv?.best===tid)) cls.push('best');
  if(rv?.not_usable?.includes(tshort)) cls.push('recorded-bad');
  const div = el('div',{class:cls.join(' '), 'data-tid':tid});
  const radio = el('input',{type:'radio', name:'best-'+sound.id, checked:(st(sound.id).best||rv?.best)===tid});
  radio.onchange = () => { st(sound.id).best = tid; sec.querySelectorAll('.take').forEach(t => t.classList.toggle('best', t.dataset.tid===tid)); save(); };
  const warn = [...new Set(take.flatMap(r => r.warnings||[]))];
  const pi = prompts.indexOf(first.prompt), pname = (sound.prompt_names||{})[first.prompt];
  const recorded = rv ? (rv.best===tid ? 'your best' : rv.usable?.includes(tshort) ? 'you: usable' : rv.not_usable?.includes(tshort) ? 'you: not usable' : null) : null;
  const seed = Array.isArray(first.seed) ? 'seeds '+first.seed.join('+') : 'seed '+first.seed;
  const left = el('div',{},
    el('h4',{}, `take ${first.take}`, prompts.length>1?el('span',{class:'badge'}, pname || 'prompt '+String.fromCharCode(65+pi)):null, el('span',{class:'badge'},seed),
      recorded?el('span',{class:'badge '+(recorded==='you: not usable'?'warn':'ok')},recorded):null, warn.length?el('span',{class:'badge warn', title:warn.join('\n')}, warn.length+' warning'+(warn.length>1?'s':'')):null),
    el('div',{class:'controls'}, el('label',{class:'best'}, radio, 'Best take'), rateButtons(tid)));
  const ctr = el('div',{class:'controls'});
  if(sound.kind === 'loop'){
    const lp = el('button',{'data-toggle':''}, '⟳ Loop'); lp.onclick = async () => { const was = lp.classList.contains('on'); stopAll(); if(!was){ lp.classList.add('on'); await play(first.ogg,{loop:true}); } };
    const seam = el('button',{'data-toggle':''}, '⟳ Hear seam'); seam.onclick = async () => { const was = seam.classList.contains('on'); stopAll(); if(!was){ seam.classList.add('on'); await play(first.ogg,{loop:true, offset:-4}); } };
    ctr.append(lp, seam); left.append(ctr);
  } else if(take.length > 1){
    const pitched = take.some(r => r.label);
    if(!pitched){
      const cad = sound.cadence || (sound.kind==='steps' ? 0.52 : 0.6);
      const seq = el('button',{}, '▶ Play sequence');
      seq.onclick = () => { stopAll(); const ok = take.filter(r => !st(`${tid}_v${r.variation}`).rejected); const pool = ok.length?ok:take; let t=0, last=-1; for(let i=0;i<10;i++){ let k; do { k = Math.floor(Math.random()*pool.length); } while(pool.length>1 && k===last); last=k; play(pool[k].ogg,{when:t}); t += cad*(0.94+Math.random()*0.12); } };
      ctr.append(seq);
    }
    const vars = el('div',{class:'vars'});
    for(const r of take){
      const vid = `${tid}_v${r.variation}`, v = el('span',{class:'v'+(st(vid).rejected?' rej':'')});
      const pb = el('button',{title:`${r.checks.seconds}s, ${r.checks.lufs} LUFS`}, '▶ ' + (r.label || 'v'+r.variation)); pb.onclick = () => { if(r.label) stopAll(); play(r.ogg); };
      const xb = el('button',{title:'Strike out this variation'}, '✗'); xb.onclick = () => { st(vid).rejected = !st(vid).rejected; v.classList.toggle('rej', st(vid).rejected); save(); };
      v.append(pb, xb); vars.append(v);
    }
    left.append(ctr, vars);
  } else {
    const pb = el('button',{}, '▶ Play'); pb.onclick = () => { stopAll(); play(first.ogg); };
    ctr.append(pb); left.append(ctr);
  }
  left.append(metrics(first.checks));
  if(warn.length) left.append(el('div',{class:'small', style:'color:#f0b49f'}, warn.join('; ')));
  const det = el('details',{class:'more'}, el('summary',{}, 'Files, prompt and processing'),
    el('div',{class:'small'}, ...take.map((r,i) => [i?' · ':'', el('a',{href:r.file, download:''}, r.file.split('/').pop().split('?')[0])])),
    el('div',{class:'small', style:'margin-top:4px'}, first.processing),
    first.parts ? el('div',{class:'small', style:'margin-top:4px'}, 'Parts: ' + first.parts.map(p => `${p.role} (seed ${p.seed})`).join(' + ')) : null);
  left.append(det);
  const right = el('div',{}, el('img',{class:'spec', src:first.spectrogram, alt:`Spectrogram of ${tid}`, loading:'lazy'}),
    take.length > 1 ? el('div',{class:'small'}, 'Spectrogram of ' + (first.label || 'variation 1')) : null,
    el('div',{style:'margin-top:8px'}, notes(tid, `Notes on ${tid}`)));
  div.append(left, right);
  return div;
}

function soundStatus(s){
  if(approved(s)) return 'appr';
  const x = st(s.id), any = x.best || x.note || s.takes.some(t => { const y = S[`${s.id}_t${t[0].take}`]; return y && (y.rating || y.note); });
  return x.best ? 'done' : any ? 'part' : '';
}
function updateToc(){
  document.querySelectorAll('nav.toc a').forEach(a => { const s = M.sounds.find(x => x.id === a.dataset.id); a.querySelector('.dot').className = 'dot ' + soundStatus(s); });
  const todo = M.sounds.filter(s => !approved(s));
  document.getElementById('progress').textContent = `${todo.filter(s => st(s.id).best).length}/${todo.length} have a best take`;
}

function render(){
  const list = document.getElementById('list'), toc = document.getElementById('toc');
  for(const g of GROUPS){
    const sounds = M.sounds.filter(s => s.group === g);
    if(!sounds.length) continue;
    toc.append(el('h4',{}, g), ...sounds.map(s => el('a',{href:'#'+s.id, 'data-id':s.id, 'data-approved':approved(s)?'1':''}, el('span',{class:'dot'}), s.id)));
    const gh = el('h2',{class:'group', 'data-group':g}, g); list.append(gh);
    for(const sound of sounds){
      const sec = el('section',{class:'sound'+(approved(sound)?' approved':''), id:sound.id, 'data-approved':approved(sound)?'1':''});
      const prompts = [...new Set(sound.takes.flat().map(r => r.prompt))];
      const rv = sound.review;
      sec.append(el('h3',{class:'id'}, sound.id, rv ? el('span',{class:'badge ok'}, rv.status === 'approved' ? 'approved '+rv.date : rv.status) : null,
          el('span',{class:'badge'}, `${sound.takes.length} takes`)),
        el('div',{class:'meta'}, `${sound.purpose} · ${sound.kind} · ${sound.channels===1?'mono':'stereo'} · target ${sound.target_lufs} LUFS`));
      if(rv) sec.append(el('div',{class:'recorded'}, 'Your review: ' + [rv.best ? 'best '+rv.best.split('_').pop() : null, rv.usable?.length ? 'usable '+rv.usable.join(', ') : null, rv.not_usable?.length ? 'not usable '+rv.not_usable.join(', ') : null, rv.notes || null].filter(Boolean).join(' · ')));
      sec.append(el('details',{class:'more'}, el('summary',{}, prompts.length > 1 ? `${prompts.length} prompts` : 'Prompt'),
        ...prompts.map((p,i) => el('div',{class:'prompt'}, (prompts.length>1?`${(sound.prompt_names||{})[p] || String.fromCharCode(65+i)}: `:'') + p))));
      if(sound.rejected_candidates?.length) sec.append(el('div',{class:'small'}, `${sound.rejected_candidates.length} candidate(s) skipped by the automatic checks: ` + sound.rejected_candidates.map(r => r.reason).join('; ')));
      if(!sound.takes.length) sec.append(el('div',{class:'small', style:'color:#f0b49f'}, 'No candidate passed the checks yet.'));
      sec.append(el('div',{style:'margin:8px 0 2px'}, notes(sound.id, `Notes on ${sound.id} overall`)));
      sound.takes.forEach(take => sec.append(takeView(sound, take, prompts, sec)));
      list.append(sec);
    }
  }
  updateToc();
}
function applyFilter(f){
  document.querySelectorAll('[data-filter]').forEach(b => b.classList.toggle('on', b.dataset.filter === f));
  document.querySelectorAll('section.sound, nav.toc a').forEach(e => e.classList.toggle('hidden', f === 'todo' ? !!e.dataset.approved : f === 'approved' ? !e.dataset.approved : false));
  document.querySelectorAll('h2.group').forEach(h => { const any = [...document.querySelectorAll('section.sound')].some(s => !s.classList.contains('hidden') && M.sounds.find(x => x.id === s.id).group === h.dataset.group); h.classList.toggle('hidden', !any); });
  document.querySelectorAll('nav.toc h4').forEach(h => { let n = h.nextElementSibling, any = false; while(n && n.tagName === 'A'){ if(!n.classList.contains('hidden')) any = true; n = n.nextElementSibling; } h.classList.toggle('hidden', !any); });
  localStorage.setItem(KEY+'-filter', f);
}
document.querySelectorAll('[data-filter]').forEach(b => b.onclick = () => applyFilter(b.dataset.filter));

function report(){
  const lines = ['Sound review notes (__ROUND__)', ''];
  for(const sound of M.sounds){
    const s = st(sound.id), takeLines = [];
    for(const take of sound.takes){
      const tid = `${sound.id}_t${take[0].take}`, t = st(tid), bits = [];
      if(t.rating) bits.push(t.rating === 'good' ? 'usable' : 'not usable');
      if(take.length > 1){ const rej = take.filter(r => st(`${tid}_v${r.variation}`).rejected).map(r => r.label || 'v'+r.variation); if(rej.length) bits.push('struck: '+rej.join(', ')); }
      if(t.note) bits.push(t.note.trim().replace(/\n+/g,' / '));
      const pname = (sound.prompt_names||{})[take[0].prompt];
      if(bits.length) takeLines.push(`  ${tid}${pname ? ' ('+pname+')' : ''}: ${bits.join(' — ')}`);
    }
    if(!s.best && !s.note && !takeLines.length) continue;
    lines.push(`${sound.id}: best = ${s.best || 'not chosen'}`);
    if(s.note) lines.push(`  overall: ${s.note.trim().replace(/\n+/g,' / ')}`);
    lines.push(...takeLines, '');
  }
  const untouched = M.sounds.filter(x => !approved(x) && soundStatus(x) === '').map(x => x.id);
  if(untouched.length) lines.push(`Not reviewed yet: ${untouched.join(', ')}`);
  return lines.join('\n');
}
document.getElementById('copy').onclick = async () => {
  const text = report(), ta = document.getElementById('outtext');
  ta.value = text; document.getElementById('out').style.display = 'block';
  try { await navigator.clipboard.writeText(text); flash('Copied'); }
  catch { ta.select(); try { document.execCommand('copy'); flash('Copied'); } catch {} }
};
document.getElementById('closeout').onclick = () => document.getElementById('out').style.display = 'none';
render();
applyFilter(localStorage.getItem(KEY+'-filter') || 'todo');
</script>
</body>
</html>
"""
html = PAGE.replace("__DATA__", data).replace("__GROUPS__", json.dumps(GROUPS)).replace("__ROUND__", ROUND)
(ROOT / "index.html").write_text(html)
print("wrote", ROOT / "index.html", f"({len(manifest['sounds'])} sounds)")
