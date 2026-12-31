// Records a saved battle from the real game, frame by frame on a stepped clock, so nothing is dropped.
// Also writes <out dir>/sounds.json: [frame, sound, loudness, side] for every sound the game plays.
// node tools/trailer/capture.mjs <save.json> <out dir> [rounds] [zoom] [yaw] [fps]
import { spawn } from 'node:child_process'; import { createServer } from 'node:http'; import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'; import { tmpdir } from 'node:os'; import { extname, join, normalize } from 'node:path';
const [save, out, rounds = 2, zoom = .8, yaw = .5, fps = 24] = process.argv.slice(2), web = join(import.meta.dirname, '../../web'), W = 1920, H = 1080; mkdirSync(out, { recursive: true });
const type = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.wasm': 'application/wasm', '.png': 'image/png', '.jpg': 'image/jpeg' };
const srv = createServer((q, r) => { try { const p = decodeURIComponent(q.url.split('?')[0]); r.setHeader('content-type', type[extname(p)] || (p === '/' ? 'text/html' : 'application/octet-stream')); r.end(p === '/__save' ? readFileSync(save) : readFileSync(join(web, normalize(p === '/' ? '/index.html' : p)))); } catch { r.statusCode = 404; r.end(); } }); await new Promise(k => srv.listen(0, '127.0.0.1', k));
const prof = mkdtempSync(join(tmpdir(), 'mor-cap-')), p = spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${prof}`, '--use-angle=metal', '--hide-scrollbars', '--mute-audio', '--no-first-run', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const url = await new Promise((ok, no) => { let s = ''; p.stderr.on('data', d => { s += d; const m = s.match(/ws:\/\/\S+/); if (m) ok(m[0]); }); setTimeout(() => no(new Error(s)), 15000); });
const tab = (await (await fetch(`http://127.0.0.1:${new URL(url).port}/json`)).json()).find(x => x.type === 'page'), ws = new WebSocket(tab.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const wait = new Map(), log = []; ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id) { wait.get(m.id)(m); wait.delete(m.id); } else if (m.method === 'Runtime.exceptionThrown') log.push(m.params.exceptionDetails.exception?.description); };
const cmd = (method, params = {}) => new Promise(r => { wait.set(++id, r); ws.send(JSON.stringify({ id, method, params })); }), run = async x => { const r = await cmd('Runtime.evaluate', { expression: `(async()=>{${x}})()`, awaitPromise: true, returnByValue: true }); if (r.result.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description); return r.result.result.value; };
await cmd('Page.enable'); await cmd('Runtime.enable'); await cmd('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
await cmd('Page.addScriptToEvaluateOnNewDocument', { source: `{const raf=requestAnimationFrame.bind(window);let q=[],now=0,held=false;window.requestAnimationFrame=f=>held?q.push(f):raf(t=>{if(held)q.push(f);else{now=t;f(t)}});window.__hold=()=>{held=true};window.__step=ms=>{now+=ms;const c=q;q=[];c.forEach(f=>f(now))}}` });
try {
  await cmd('Page.navigate', { url: `http://127.0.0.1:${srv.address().port}/` }); await new Promise(r => setTimeout(r, 1500));
  await run(`for(let i=0;i<200&&!window.rift;i++)await new Promise(r=>setTimeout(r,100));rift.game.load(await(await fetch('/__save')).text());rift.battle.cam.zoom=${zoom};rift.battle.cam.yaw=${yaw};await new Promise(r=>setTimeout(r,600));__hold();await new Promise(r=>setTimeout(r,100))`);
  for (let i = 0; i < 80; i++) await run(`__step(33)`);
  // The same rule as audio.play for sounds that follow each other too closely, on the stepped clock.
  await run(`const { audio } = await import('/js/audio.js'); window.__snd = []; window.__frame = 0; const last = {}; audio.play = (name, { gain = 1, pan = 0, gap = .04, delay = 0 } = {}) => { const t = __frame / ${fps} + delay; if (t - (last[name] ?? -9) < gap) return; last[name] = t; __snd.push([+(t * ${fps}).toFixed(2), name, gain, +pan.toFixed(2)]); }`);
  let n = 0; for (let r = 0; r < rounds && !await run(`return rift.battle.b.over`); r++) {
    await run(`rift.ui.fight()`); const from = n;
    for (let i = 0; i < fps * 6; i++) { await run(`__frame = ${n}; __step(${1000 / fps})`); const s = await cmd('Page.captureScreenshot', { format: 'jpeg', quality: 96, optimizeForSpeed: true }); writeFileSync(join(out, `${String(n++).padStart(4, '0')}.jpg`), Buffer.from(s.result.data, 'base64')); if (i > fps * 2 && !await run(`return rift.battle.busy`)) break; }
    console.log('round', r + 1, 'frames', from, n - 1);
  }
  writeFileSync(join(out, 'sounds.json'), JSON.stringify(await run(`return __snd`)));
  console.log('errors', log.length, log[0] || '');
} finally { const gone = new Promise(r => p.on('exit', r)); p.kill(); await gone; srv.close(); rmSync(prof, { recursive: true, force: true }); }
process.exit(0);
