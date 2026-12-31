// Boot, the frame loop, and the flow between map, battle and endings.
import { core } from './core.js';
import { Renderer } from './gl.js';
import { Galaxy } from './galaxy.js';
import { BattleScene } from './battle.js';
import { audio } from './audio.js';
import { store } from './store.js';
import { UI, $ } from './ui.js';
import { Surface } from './surface.js';
import { keepArt } from './files.js';

const SHOW = new Set(['start', 'contact', 'war', 'peace', 'throne', 'event', 'council', 'tech', 'win', 'loss', 'spy']);
const game = {
  v: null, fighting: false, busy: false,
  start(setup) { if (!core.start(setup)) return ui.toast('That game could not be created.', true); this.enter(); },
  load(text) { if (!core.restore(text)) return false; this.enter(); return true; },
  enter() { ground.close(); ground.seen.clear(); this.fighting = false; battle.stop(); $('#command').hidden = true; ui.close(); ui.sel = null; galaxy.sel = null; galaxy.v = null; this.refresh(); galaxy.show(true); audio.ambience('galaxy'); this.settle(); this.store(); },
  /** Sit down at a shared table, or come back to it. */
  sit(table) { core.table = table; this.enter(); },
  /** The table sent a new view: play what happened, then show what is next. */
  arrive() {
    const was = this.v, v = core.view(), key = q => `${q.turn} ${q.phase} ${q.battle?.star} ${q.battle?.sides}`;
    if (this.fighting && v.battle && key(was) === key(v)) { this.v = v; return this.fought(v.battle); }
    this.refresh(); if (key(was) !== key(v)) { this.busy = false; this.settle(); }
  },
  /** Animate one round; jump straight to the result when several were fought at once. */
  fought(b) { const n = b.round - battle.b.round; if (n === 1 && !battle.busy) battle.round(b); else if (n > 0) this.jump(b); ui.battleBar(); },
  jump(b) { battle.queue = []; battle.salvos.clear(); b.stacks.forEach((s, i) => { const o = battle.stacks[i]; Object.assign(o, { count: s.count, top: s.top, gone: s.gone, stance: s.stance, lame: s.lame, marines: s.marines }); o.ships.forEach(q => { if (q.drift && !q.dead) q.dead = 9; }); battle.trim(o); battle.label(o); }); battle.b = b; battle.busy = false; },
  toMenu() { ground.close(); ui.rooms.leave(); galaxy.show(false); battle.stop(); this.fighting = false; $('#command').hidden = true; ui.front(); },
  /** Save soon after any order, and at once if the page is closing. */
  later() { if (core.table) return; clearTimeout(this.timer); this.timer = setTimeout(() => this.store(), 250); },
  store() { clearTimeout(this.timer); this.timer = 0; if (core.table) return; if (!store.set('rift.save', core.save()) && !this.warned) { this.warned = true; ui.toast('This browser is not keeping saves. Use Help, then Save to a file.', true); } },
  refresh() { this.v = core.view(); galaxy.setView(this.v, this.v.empires.map(e => core.rules.races[e.race].color)); ui.draw(); if (ground.active) ground.update(this.v); this.later(); },
  /** Go down to a world, or back up to the map. */
  land(i) { ground.open(i, this.v); galaxy.show(false); ui.draw(); }, lift() { if (!ground.active) return; ground.close(); galaxy.show(!this.fighting); if (this.v && !this.fighting) ui.draw(); },
  endTurn() {
    this.busy = true; audio.play('turn_end', { gain: .5 });
    // Let the button repaint before the core works.
    requestAnimationFrame(() => setTimeout(async () => { try { const r = await core.send({ EndTurn: { turn: this.v.turn } }); if (!r.ok) ui.toast(r.text, true); if (core.table) { if (!this.fighting) this.refresh(); return; } this.refresh(); this.settle(); this.store(); } finally { this.busy = false; } }));
  },
  /** Whatever the core is waiting for next: a battle, an ending, or orders. */
  settle() {
    const v = this.v;
    if (v.phase === 'Battle' && v.battle) return this.openBattle(v.battle);
    if (this.fighting) { this.fighting = false; battle.stop(); $('#command').hidden = true; galaxy.show(true); audio.ambience('galaxy'); ui.draw(); }
    if (v.phase === 'Over' || (core.table && !v.empires[v.me].alive)) return ui.ending();
    const cards = v.news.filter(n => SHOW.has(n.kind) && !(n.kind === 'tech' && v.news.filter(q => q.kind === 'tech').indexOf(n) > 0)); if (cards.length) ui.announce(cards); if (v.proposals.length && v.phase !== 'Over') ui.toast('A rival has sent us a proposal.');
  },
  openBattle(b) { ground.close(); ui.close(); this.fighting = true; galaxy.show(false); ui.orders = {}; ui.auto = false; ui.draw(); battle.start(b, this.v, core.rules, this.v.empires.map(e => core.rules.races[e.race].color)); audio.play('alert_war', { gain: .6 }); ui.battleBar(); },
  async fightRound(orders) {
    if (battle.busy) return; const over = battle.b.over; const r = await core.send({ Round: { orders } }); if (!r.ok) { ui.toast(r.text, true); }
    if (core.table) { if (this.fighting) ui.battleBar(); return; }
    this.v = core.view(); if (over || !r.ok) { const next = this.v; this.refresh(); this.store(); void next; return this.settle(); }
    battle.round(this.v.battle); ui.battleBar();
  },
  async skipBattle() { const r = await core.send({ AutoBattle: { retreat: false } }); if (!r.ok) return ui.toast(r.text, true); if (core.table) { if (this.fighting) ui.battleBar(); return; } this.v = core.view(); this.jump(this.v.battle); ui.battleBar(); },
};
let R, galaxy, battle, ui, ground;

async function boot() {
  const say = t => { $('#boot').textContent = t; };
  try {
    await core.load('rift.wasm'); R = new Renderer($('#gl'));
    say('Charting the Rift…'); await Promise.all([['nebula_a', 'nebula_a'], ['nebula_b', 'nebula_b'], ['nebula_c', 'nebula_c'], ['hull', 'hull'], ['smoke', 'smoke']].map(([n, f]) => R.loadTexture(n, `assets/tex/${f}.png`)));
    say('Launching fleets…'); const names = ['terran', 'vrakh', 'syllith', 'aethari'].flatMap(r => ['small', 'medium', 'large', 'huge'].map(h => `${r}_${h}`)).concat(['colony', 'transport', 'starbase', 'warden', 'pirate', 'leviathan', 'missile', 'rock1', 'rock2', 'rock3']);
    await Promise.all(names.map(n => R.loadMesh(n, `assets/models/${n}.mrm`)));
  } catch (e) { console.error(e); say(`The game could not start: ${e.message}`); return; }
  game.galaxy = galaxy = new Galaxy(R, $('#map')); game.battle = battle = new BattleScene(R, $('#arena')); game.ground = ground = new Surface(R); ui = new UI(game); ground.on.color = i => ui.color(i); const el = $('#gl');
  galaxy.bind(el); battle.bind(el); ground.bind(el); galaxy.on.pick = (p, b) => ui.pick(p, b); battle.on.pick = i => ui.battlePick(i);
  $('#map').addEventListener('click', e => { const b = e.target.closest('.fleet'); if (b) ui.pick({ fleet: +b.dataset.fleet }); }); $('#arena').addEventListener('click', e => { const b = e.target.closest('.stack'); if (b) ui.battlePick(+b.dataset.stack); });
  battle.on.done = b => { ui.battleBar(); if (ui.auto && !b.over) ui.fight(); };
  addEventListener('pagehide', () => { if (game.timer) game.store(); });
  ui.front(); keepArt(core.rules.races.map(r => 'portrait_' + r.id)); window.rift = { game, core, ui, battle, galaxy, ground, R }; let last = performance.now(), slow = 0, scale = Math.min(devicePixelRatio, 2);
  const loop = now => {
    requestAnimationFrame(loop); const dt = Math.min((now - last) / 1000, .1), t = now / 1000; last = now; if (!$('#menu').hidden) return;
    // Step resolution down on machines that cannot keep up.
    slow = slow * .97 + (dt > .03 ? .03 : 0); if (slow > .8 && scale > 1 && !document.hidden) { scale = Math.max(1, scale - .25); slow = 0; }
    R.resize(scale); R.begin(t); if (game.fighting) battle.frame(t, dt); else if (ground.active) ground.frame(t, dt); else galaxy.frame(t, dt); R.end(); ui.frame(t);
  };
  requestAnimationFrame(loop);
}
boot();
