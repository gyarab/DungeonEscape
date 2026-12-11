// Real-time check of a preview page (shot.sh uses fake time and cannot show animation).
// usage: node _lib/live.mjs <url>   -> prints the page title and any errors, writes rt1.png, rt2.png, rt3.png (0.6 s apart) in the current folder
import {spawn} from 'node:child_process';
import {writeFileSync, readdirSync} from 'node:fs';
import {homedir} from 'node:os';
const base=homedir()+'/.cache/ms-playwright/';
const dir=readdirSync(base).filter(d=>d.startsWith('chromium_headless_shell-')).sort().pop();
const chrome=spawn(base+dir+'/chrome-headless-shell-linux64/chrome-headless-shell',['--no-sandbox','--remote-debugging-port=9333','--window-size=960,600','--enable-unsafe-swiftshader','--use-angle=swiftshader','about:blank'],{stdio:'ignore'});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
await sleep(1500);
const tabs=await (await fetch('http://127.0.0.1:9333/json')).json();
const ws=new WebSocket(tabs[0].webSocketDebuggerUrl);
await new Promise(r=>ws.onopen=r);
let id=0; const pending=new Map(), log=[];
ws.onmessage=e=>{ const m=JSON.parse(e.data);
  if(m.id&&pending.has(m.id)){ pending.get(m.id)(m.result); pending.delete(m.id); }
  if(m.method==='Runtime.exceptionThrown') log.push('EXCEPTION '+(m.params.exceptionDetails.exception?.description||m.params.exceptionDetails.text).slice(0,300));
  if(m.method==='Runtime.consoleAPICalled'&&['error','warning'].includes(m.params.type)) log.push(m.params.type+' '+m.params.args.map(a=>a.value??a.description).join(' ').slice(0,200)); };
const send=(method,params={})=>new Promise(r=>{ pending.set(++id,r); ws.send(JSON.stringify({id,method,params})); });
await send('Runtime.enable'); await send('Page.enable');
await send('Page.navigate',{url:process.argv[2]});
const probe=`(()=>{const c=document.querySelector('canvas');return document.title})()`;
for(let i=0;i<40;i++){ await sleep(500); const t=(await send('Runtime.evaluate',{expression:'document.title'})).result.value; if(/^ready|^error/.test(t)) break; }
const shot=async n=>writeFileSync(n,Buffer.from((await send('Page.captureScreenshot',{format:'png'})).data,'base64'));
console.log('title:',(await send('Runtime.evaluate',{expression:'document.title'})).result.value);
await sleep(700); await shot('rt1.png'); await sleep(600); await shot('rt2.png'); await sleep(600); await shot('rt3.png');
console.log(log.length?log.join('\n'):'no errors or warnings');
ws.close(); chrome.kill();
