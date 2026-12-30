// Save files: a good one restores exactly; damaged ones are refused and leave the current game untouched.
import { readFileSync } from 'node:fs'; import assert from 'node:assert';
globalThis.fetch = async p => new Response(readFileSync(p), { headers: { 'content-type': 'application/wasm' } });
const { core } = await import('../web/js/core.js'); await core.load(new URL('../web/rift.wasm', import.meta.url).pathname); console.warn = () => {};
const next = () => { const v = core.view(); if (v.phase === 'Battle') { core.send({ AutoBattle: { retreat: false } }); core.send({ Round: { orders: [] } }); } else core.send({ EndTurn: { turn: v.turn } }); };
core.start({ seed: 9, level: 2, race: 2, rivals: 3, stars: 36 }); for (let i = 0; i < 40; i++) next(); const good = core.save();
for (let i = 0; i < 5; i++) next(); assert(core.restore(good)); assert.equal(core.save(), good);
let refused = 0; const bad = ['', '{}', 'null', '[]', '{"turn":5}', good.slice(0, good.length / 2), good + 'x', 'hello', ...Array.from({ length: 200 }, (_, i) => good.slice(0, 1 + i * 331 % good.length))];
for (const b of bad) { if (!core.restore(b)) refused++; assert.equal(core.save(), good, 'the current game must survive a bad file'); } assert.equal(refused, bad.length);
// Parses, but the insides are wrong: refused, or accepted and still able to draw. Never a crash.
let odd = 0; for (const edit of [g => g.stars = [], g => g.empires = [], g => g.designs = [], g => { g.stars[0].owner = 50; }, g => { g.fleets.forEach(f => f.at = 500); }, g => { g.empires.forEach(e => e.race = 77); }, g => { g.bonds = []; }]) {
  const g = JSON.parse(good); edit(g); if (core.restore(JSON.stringify(g))) core.view(); else { odd++; assert.equal(core.save(), good); } assert(core.restore(good));
}
assert(odd > 0);
console.log(`ok: exact restore, ${refused} damaged files and ${odd} of 7 impossible games refused`);
