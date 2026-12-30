// Proves the multiplayer groundwork: two human seats on one core, simultaneous turns, private views,
// and a second core fed the same order log ending in the same state.
import { readFileSync } from 'node:fs'; import assert from 'node:assert';
globalThis.fetch = async p => new Response(readFileSync(p), { headers: { 'content-type': 'application/wasm' } });
const wasm = new URL('../web/rift.wasm', import.meta.url).pathname, A = (await import('../web/js/core.js?a')).core, B = (await import('../web/js/core.js?b')).core; await A.load(wasm); await B.load(wasm);
const setup = { seed: 42, level: 2, race: 0, rivals: 3, stars: 36, humans: [1] }; assert(A.start(setup) && B.start(setup));
const log = [], say = (seat, cmd) => { A.seat = seat; const r = A.send(cmd); if (r.ok) log.push([seat, cmd]); return r; }, view = s => { A.seat = s; return A.view(); };
const seats = view(0).empires.map((e, i) => i).filter(i => view(i).me === i); let waited = 0;
for (let t = 0; t < 60; t++) {
  let v = view(0); if (v.phase === 'Battle') { const s = view(0).battle?.sides.includes(0) ? 0 : 1; for (const q of [s, 1 - s]) say(q, { AutoBattle: { retreat: false } }); for (const q of [s, 1 - s]) say(q, { Round: { orders: [] } }); continue; } if (v.phase === 'Over') break;
  for (const s of [0, 1]) { const w = view(s); w.fields.forEach((f, k) => { if (f.aim === 999 && f.options.length) say(s, { Aim: { field: k, tech: f.options[0] } }); }); }
  const turn = v.turn; assert(say(0, { EndTurn: { turn } }).ok); if (view(0).turn === turn) waited++; say(1, { EndTurn: { turn } });
}
assert(waited > 20, 'the turn must wait for both players'); const p0 = view(0), p1 = view(1); assert(p0.stars.some((s, i) => s.known !== p1.stars[i].known), 'views are private');
for (const [s, c] of log) { B.seat = s; assert(B.send(c).ok); } assert.equal(B.save(), A.save()); console.log(`ok: turn ${p0.turn}, waited for player two ${waited} times, ${log.length} orders replayed to an identical state`);
