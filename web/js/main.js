// Boot, the frame loop, and the flow between map, battle and endings.
import { core } from './core.js';
import { Renderer } from './gl.js';
import { Galaxy } from './galaxy.js';
import { BattleScene } from './battle.js';
import { audio } from './audio.js';
import { store } from './store.js';
import { UI, $ } from './ui.js';

const SHOW = new Set(['start', 'contact', 'war', 'peace', 'throne', 'event', 'council', 'tech', 'win', 'loss', 'spy']);
const game = {
  v: null, fighting: false, busy: false,
  start(setup) { if (!core.start(setup)) return ui.toast('That game could not be created.', true); this.enter(); },
  load(text) { if (!core.restore(text)) return false; this.enter(); return true; },
  enter() { this.fighting = false; battle.stop(); $('#command').hidden = true; ui.close(); ui.sel = null; galaxy.sel = null; galaxy.v = null; this.refresh(); galaxy.show(true); audio.ambience('galaxy'); this.settle(); this.store(); },
  toMenu() { galaxy.show(false); battle.stop(); this.fighting = false; $('#command').hidden = true; ui.front(); },
  /** Save soon after any order, and at once if the page is closing. */
  later() { clearTimeout(this.timer); this.timer = setTimeout(() => this.store(), 250); },
  store() { clearTimeout(this.timer); this.timer = 0; if (!store.set('rift.save', core.save()) && !this.warned) { this.warned = true; ui.toast('This browser is not keeping saves. Use Help, then Save to a file.', true); } },
  refresh() { this.v = core.view(); galaxy.setView(this.v, this.v.empires.map(e => core.rules.races[e.race].color)); ui.draw(); this.later(); },
  endTurn() {
    this.busy = true; audio.play('turn_end', { gain: .5 });
    // Let the button repaint before the core works.
    requestAnimationFrame(() => setTimeout(() => { try { const r = core.send({ EndTurn: { turn: this.v.turn } }); if (!r.ok) ui.toast(r.text, true); this.refresh(); this.settle(); this.store(); } finally { this.busy = false; } }));
  },
  /** Whatever the core is waiting for next: a battle, an ending, or orders. */
  settle() {
    const v = this.v;
    if (v.phase === 'Battle' && v.battle) return this.openBattle(v.battle);
    if (this.fighting) { this.fighting = false; battle.stop(); $('#command').hidden = true; galaxy.show(true); audio.ambience('galaxy'); ui.draw(); }
    if (v.phase === 'Over') return ui.ending();
    const cards = v.news.filter(n => SHOW.has(n.kind) && !(n.kind === 'tech' && v.news.filter(q => q.kind === 'tech').indexOf(n) > 0)); if (cards.length) ui.announce(cards); if (v.proposals.length && v.phase !== 'Over') ui.toast('A rival has sent us a proposal.');
  },
  openBattle(b) { ui.close(); this.fighting = true; galaxy.show(false); ui.orders = {}; ui.auto = false; ui.draw(); battle.start(b, this.v, core.rules, this.v.empires.map(e => core.rules.races[e.race].color)); audio.play('alert_war', { gain: .6 }); ui.battleBar(); },
  fightRound(orders) {
    if (battle.busy) return; const over = battle.b.over; const r = core.send({ Round: { orders } }); if (!r.ok) { ui.toast(r.text, true); }
    this.v = core.view(); if (over || !r.ok) { const next = this.v; this.refresh(); this.store(); void next; return this.settle(); }
    battle.round(this.v.battle); ui.battleBar();
  },
  skipBattle() { const r = core.send({ AutoBattle: { retreat: false } }); if (!r.ok) return ui.toast(r.text, true); this.v = core.view(); battle.queue = []; const b = this.v.battle; battle.salvos.clear(); b.stacks.forEach((s, i) => { const o = battle.stacks[i]; Object.assign(o, { count: s.count, top: s.top, gone: s.gone }); battle.trim(o); battle.label(o); }); battle.b = b; battle.busy = false; ui.battleBar(); },
};
let R, galaxy, battle, ui;

async function boot() {
  const say = t => { $('#boot').textContent = t; };
  try {
    await core.load('rift.wasm'); R = new Renderer($('#gl'));
    say('Charting the Rift…'); await Promise.all([['nebula_a', 'nebula_a'], ['nebula_b', 'nebula_b'], ['nebula_c', 'nebula_c'], ['hull', 'hull'], ['smoke', 'smoke']].map(([n, f]) => R.loadTexture(n, `assets/tex/${f}.png`)));
    say('Launching fleets…'); const names = ['terran', 'vrakh', 'syllith', 'aethari'].flatMap(r => ['small', 'medium', 'large', 'huge'].map(h => `${r}_${h}`)).concat(['colony', 'transport', 'starbase', 'warden', 'pirate', 'leviathan', 'missile', 'rock1', 'rock2', 'rock3']);
    await Promise.all(names.map(n => R.loadMesh(n, `assets/models/${n}.mrm`)));
  } catch (e) { console.error(e); say(`The game could not start: ${e.message}`); return; }
  game.galaxy = galaxy = new Galaxy(R, $('#map')); game.battle = battle = new BattleScene(R, $('#arena')); ui = new UI(game); const el = $('#gl');
  galaxy.bind(el); battle.bind(el); galaxy.on.pick = (p, b) => ui.pick(p, b); battle.on.pick = i => ui.battlePick(i);
  $('#map').addEventListener('click', e => { const b = e.target.closest('.fleet'); if (b) ui.pick({ fleet: +b.dataset.fleet }); }); $('#arena').addEventListener('click', e => { const b = e.target.closest('.stack'); if (b) ui.battlePick(+b.dataset.stack); });
  battle.on.done = b => { ui.battleBar(); if (ui.auto && !b.over) ui.fight(); };
  addEventListener('pagehide', () => { if (game.timer) game.store(); });
  ui.front(); window.rift = { game, core, ui, battle, galaxy, R }; let last = performance.now(), slow = 0, scale = Math.min(devicePixelRatio, 2);
  const loop = now => {
    requestAnimationFrame(loop); const dt = Math.min((now - last) / 1000, .1), t = now / 1000; last = now; if (!$('#menu').hidden) return;
    // Step resolution down on machines that cannot keep up.
    slow = slow * .97 + (dt > .03 ? .03 : 0); if (slow > .8 && scale > 1 && !document.hidden) { scale = Math.max(1, scale - .25); slow = 0; }
    R.resize(scale); R.begin(t); if (game.fighting) battle.frame(t, dt); else galaxy.frame(t, dt); R.end(); ui.frame(t);
  };
  requestAnimationFrame(loop);
}
boot();
