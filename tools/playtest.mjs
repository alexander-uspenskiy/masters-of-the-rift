// Plays the human seat through the same WASM and commands the browser uses.
//   node tools/playtest.mjs [games] [level] [first seed] [--big out.json]
import { readFileSync, writeFileSync } from 'node:fs';
const a = process.argv.slice(2), big = a.includes('--big') ? a.splice(a.indexOf('--big'), 2)[1] : null, [games = 12, level = 2, first = 1] = a.map(Number);
globalThis.fetch = async p => new Response(readFileSync(p), { headers: { 'content-type': 'application/wasm' } });
const { core } = await import('../web/js/core.js'); await core.load(new URL('../web/rift.wasm', import.meta.url).pathname);
const SPACE = 999, NONE = 99, refused = {}; let best = 0;
const say = c => { const r = core.send(c); if (!r.ok) { const k = Object.keys(c)[0] + ': ' + r.text; refused[k] = (refused[k] || 0) + 1; } return r; };
const role = (v, k) => v.designs[k].special === 'Colony' ? 'ark' : v.designs[k].weapons.length ? 'war' : 'scout';
const dist = (p, q) => Math.hypot(p.x - q.x, p.y - q.y);

function orders(v) {
  const mine = v.stars.map((s, i) => i).filter(i => v.stars[i].mine), S = v.stars, bound = new Set(v.fleets.filter(f => f.owner === v.me && f.dest !== SPACE).map(f => f.dest));
  v.fields.forEach((f, k) => { if (f.aim === SPACE && f.options.length) say({ Aim: { field: k, tech: f.options[v.turn % f.options.length] } }); });
  for (const p of v.proposals) say({ Answer: { id: p.id, yes: true } });
  if (v.turn % 25 === 0) for (const [slot, r, hull] of [[1, 'Warship', v.turn > 80 ? 2 : 1], [3, 'Bomber', v.turn > 80 ? 2 : 1]]) { const d = core.draft({ role: r, hull }); if (!d.fault && slot <= v.designs.length && !(v.counts[slot] > 12)) say({ Lay: { slot, design: d.design } }); }
  const targets = S.map((s, i) => i).filter(i => S[i].can_settle && S[i].reach <= v.fuel), arks = v.designs.findIndex((d, k) => role(v, k) === 'ark'), war = v.designs.findIndex((d, k) => d.active && role(v, k) === 'war');
  const enemy = v.empires.findIndex((e, i) => i !== v.me && e.met && e.treaty === 'War');
  if (enemy < 0 && v.turn > 90) { const e = v.empires.map((e, i) => [e, i]).filter(([e, i]) => i !== v.me && e.met && e.alive).sort((p, q) => p[0].might - q[0].might)[0]; if (e && e[0].might < .9) { if (e[0].treaty !== 'Peace') say({ Deal: { who: e[1], offer: 'Cancel' } }); say({ Deal: { who: e[1], offer: 'War' } }); } }
  if (enemy >= 0 && v.empires[enemy].might > 1.4 && v.turn % 10 === 0) say({ Deal: { who: enemy, offer: 'Peace' } });
  v.empires.forEach((e, i) => { if (i !== v.me && e.met && e.alive && e.treaty !== 'War' && !e.trade && v.turn % 8 === 0) say({ Deal: { who: i, offer: 'Trade' } }); });
  let need = Math.max(0, targets.length - v.designs.reduce((n, d, k) => n + (role(v, k) === 'ark' ? v.counts[k] : 0), 0));
  for (const i of mine.sort((p, q) => S[q].mine.net - S[p].mine.net)) { const m = S[i].mine, grown = m.max_fac - S[i].fac < 8, f = need > 0 && m.net > 25 ? 4 : !grown ? 2 : enemy >= 0 || i % 2 ? 4 : 3, b = need > 0 && m.net > 25 ? (need--, arks) : war; if (m.focus !== f) say({ Focus: { star: i, focus: f } }); if (b >= 0 && m.build !== b) say({ Build: { star: i, design: b } }); }
  const goal = enemy >= 0 ? S.map((s, i) => i).filter(i => S[i].owner === enemy && S[i].reach <= v.fuel).sort((p, q) => S[p].reach - S[q].reach)[0] : undefined;
  let force = 0; const taken = new Set();
  for (const f of v.fleets.filter(q => q.owner === v.me && q.at !== SPACE && q.dest === SPACE)) {
    const here = S[f.at]; let ships = f.ships.slice();
    if (ships.some((n, k) => n && role(v, k) === 'ark') && here.can_settle) { say({ Settle: { star: f.at } }); continue; }
    const go = (pred, spots) => { const n = ships.map((c, k) => c && role(v, k) === pred ? 1 : 0); if (!n.some(x => x)) return; const t = spots.filter(i => i !== f.at && !bound.has(i) && !taken.has(i) && S[i].reach <= (pred === 'scout' ? v.fuel + 3 : v.fuel)).sort((p, q) => dist(S[p], here) - dist(S[q], here))[0]; if (t !== undefined && say({ Move: { fleet: f.id, ships: n, dest: t } }).ok) { taken.add(t); ships = ships.map((c, k) => c - n[k]); } };
    go('ark', targets.filter(i => !S[i].guard)); go('scout', S.map((s, i) => i).filter(i => !S[i].known));
    const armed = ships.map((n, k) => role(v, k) === 'war' ? n : 0); force = armed.reduce((x, n) => x + n, 0);
    if (force > 5 && goal !== undefined && f.at !== goal) say({ Move: { fleet: f.id, ships: armed, dest: goal } });
    if (goal !== undefined && f.at === goal) { const from = mine.filter(i => S[i].pop > 40).sort((p, q) => dist(S[p], here) - dist(S[q], here)).slice(0, 3); for (const i of from) say({ Troops: { from: i, to: goal, n: Math.floor(S[i].pop * .4) } }); }
  }
}
export function play(seed, race, level, turns = 320, each) {
  core.start({ seed, level, race, rivals: 3, stars: 36 }); let v = core.view(), battles = 0, first = 0;
  for (let guard = 0; guard < 4000 && v.turn < turns; guard++) {
    if (v.phase === 'Over') break;
    if (v.phase === 'Battle') { battles++; first ||= v.turn; const n = v.battle.stacks.reduce((s, q) => s + (q.planet ? 0 : Math.min(q.count, 8) * (q.hull + 1)), 0), sides = v.battle.stacks.filter(q => q.count && !q.planet && q.guns.length); if (big && n > best && new Set(sides.map(q => q.side)).size > 1) { best = n; writeFileSync(big, core.save()); } if (!v.battle.over) say({ AutoBattle: { retreat: false } }); say({ Round: { orders: [] } }); v = core.view(); continue; }
    if (v.council) say({ Vote: { who: v.me } }); orders(v); each?.(v); say({ EndTurn: { turn: v.turn } }); v = core.view();
  }
  return { seed, race, turn: v.turn, colonies: v.empires[v.me].colonies, won: v.winner === v.me, lost: v.winner !== NONE && v.winner !== v.me, by: v.victory, battles, first };
}
const out = []; for (let i = 0; i < games; i++) out.push(play(first + i, i % 4, level)); console.table(out);
console.log(`level ${level}: won ${out.filter(o => o.won).length}, lost ${out.filter(o => o.lost).length}, open ${out.filter(o => !o.won && !o.lost).length}`, big ? `biggest battle ${best}` : '', refused);
