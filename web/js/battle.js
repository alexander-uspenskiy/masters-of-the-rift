// Plays the core's battle beats as a 3D scene. The core decides everything; this only shows it.
import { V, M, hex } from './gl.js';
import { HUES } from './galaxy.js';
import { audio } from './audio.js';
import { esc } from './ui.js';

const S = 1.55, CAP = [18, 11, 7, 4], GAP = [2.1, 3.6, 6.2, 10.5], SIZE = [2.3, 2, 1.65, 1.35];
const world = (x, y) => [(x - 50) * S, 0, (y - 30) * S];
const rnd = (a = 1, b) => b === undefined ? Math.random() * a : a + Math.random() * (b - a);
const ball = r => { const a = rnd(6.283), z = rnd(-1, 1), k = Math.sqrt(1 - z * z) * r; return [Math.cos(a) * k, z * r, Math.sin(a) * k]; };
const clamp = (x, a, b) => Math.max(a, Math.min(b, x)), ease = t => t < .5 ? 2 * t * t : 1 - (2 - 2 * t) ** 2 / 2;
// Weapon looks, by weapon id in the rule book.
const LOOK = [
  { c: [6, .7, .5], w: .09, d: .16, s: 'laser' }, { c: [3, 1.7, .7], sz: .5, s: 'missile_launch' }, { c: [4, 1.6, .5], sz: .5, s: 'cannon' }, { c: [.7, 2.6, 6], w: .12, d: .2, s: 'laser' },
  { c: [3, 2, 1], sz: .5, s: 'missile_launch' }, { c: [1, 6, 1.6], w: .15, d: .22, s: 'laser' }, { c: [1.5, 3, 4], sz: .6, s: 'missile_launch' }, { c: [6, 3, .6], w: .22, d: .42, s: 'heavy_beam' },
  { c: [3.5, 1, 6], sz: 1.25, s: 'torpedo' }, { c: [5, 1, 5], sz: .8, s: 'cannon' }, { c: [6, .9, 4.5], w: .17, d: .26, s: 'heavy_beam' }, { c: [4, 3.4, 1], sz: .4, s: 'missile_launch' }, { c: [3, 1, 7], w: .32, d: .5, s: 'heavy_beam' },
  { c: [1.2, 3.4, 5], sz: .3, s: 'missile_launch' }, { c: [.5, 3.2, 2.6], w: .5, d: 1.5, s: 'shield_hit' },
];
export const RANKS = ['Recruits', 'Seasoned', 'Veteran', 'Elite'];

export class BattleScene {
  constructor(R, layer) { this.R = R; this.layer = layer; this.active = false; this.on = {}; this.speed = 1; this.stacks = []; this.sel = null; }
  start(b, v, rules, colors) {
    this.b = b; this.v = v; this.rules = rules; this.colors = colors; this.active = true; this.layer.hidden = false; this.layer.replaceChildren(); this.clock = 0; this.queue = []; this.parts = []; this.bolts = []; this.shields = []; this.salvos = new Map(); this.debris = []; this.pods = []; this.shake = 0; this.busy = false; this.sel = null;
    this.cam = { at: [0, 0, 0], dist: 74, yaw: .5, pitch: .36, user: 0 }; this.intro = 0; this.flashAll = 0;
    const star = v.stars[b.star], hue = HUES[star.hue]; this.star = star; this.sunC = V.mul(hue, 1.35); this.seed = b.star; this.neb = ['nebula_a', 'nebula_b', 'nebula_c'][b.star % 3]; this.sunDir = V.norm([-.45 + (b.star % 5) * .1, .42, b.star % 2 ? .75 : -.65]);
    this.rocks = Array.from({ length: 46 }, (_, i) => ({ p: [rnd(-150, 150), rnd(-46, -9), rnd(-120, 120)], s: rnd(.5, 3.4), r: rnd(6), v: rnd(-.12, .12), m: 'rock' + (1 + i % 3) }));
    this.stacks = b.stacks.map((s, i) => this.makeStack(s, i));
    // Everyone drops out of warp.
    this.stacks.forEach((s, i) => { if (!s.planet) { s.arrive = .25 + i * .14 + s.side * .3; this.at(s.arrive, () => { this.warpFlash(s); audio.play('warp', { gain: .5, pan: s.side ? .5 : -.5, gap: .1 }); }); } });
    audio.ambience('battle');
  }
  stop() { this.active = false; this.layer.hidden = true; this.layer.replaceChildren(); this.stacks = []; }
  makeStack(s, i) {
    const p = world(s.x, s.y), shown = s.planet ? Math.min(s.count, 6) : Math.min(s.count, CAP[s.hull]), el = document.createElement('div');
    el.className = 'stack ' + (s.owner === this.v.me ? 'mine' : 'foe'); el.dataset.stack = i; el.style.setProperty('--c', s.owner === 99 ? '#d9b45a' : this.colors[s.owner]); this.layer.append(el);
    const o = { ...s, i, p, from: p, to: p, yaw: s.side ? Math.PI : 0, face: s.side ? Math.PI : 0, heading: s.side ? Math.PI : 0, shown0: Math.max(shown, 1), ships: [], el, flash: 0, throttle: .4, arrive: 0, team: s.owner === 99 ? [.55, .38, .1] : hex(this.colors[s.owner]) };
    const big = s.model === 'warden' ? 1.35 : s.model === 'leviathan' ? 1.5 : SIZE[s.hull];
    for (let k = 0; k < shown; k++) o.ships.push({ off: this.slot(s, k, shown), scale: s.planet ? 1.7 : big, ph: rnd(6), dead: 0, roll: 0 });
    this.label(o); return o;
  }
  slot(s, k, n) {
    if (s.planet) { const a = (k - (n - 1) / 2) * 7.5; return [Math.abs(a) * .35, Math.sin(k * 2.1) * 2.5, a]; }
    if (n === 1) return [0, 0, 0]; const g = GAP[s.hull], r = Math.ceil(k / 2), side = k % 2 ? 1 : -1; return [-r * g * .75, Math.sin(k * 1.9) * g * .28, side * r * g * .62];
  }
  label(o) {
    const hp = clamp(o.count ? ((o.count - 1) * o.hp + o.top) / (o.start * o.hp || 1) : 0, 0, 1);
    o.el.innerHTML = `<b>${esc(o.name)}</b>${o.rank ? `<em class="rank" title="${RANKS[o.rank]} crew">${'★'.repeat(o.rank)}</em>` : ''}<i>${o.planet ? o.count + (o.count === 1 ? ' base' : ' bases') : o.start > 1 || o.owner !== 99 ? '×' + o.count : Math.ceil(o.top)}</i><s><u style="width:${(hp * 100).toFixed(0)}%"></u></s>`;
  }
  at(t, f) { this.queue.push({ t: this.clock + t, f }); }
  pan(p) { return clamp(p[0] / 80, -1, 1); }

  /** Queue one round's beats; resolves when the last effect has landed. */
  round(b) {
    this.busy = true; const lands = new Map(); b.stacks.forEach((s, i) => { const o = this.stacks[i]; o.stance = s.stance; if (s.fx || s.fy) o.heading = Math.atan2(-s.fy, s.fx); }); for (const e of b.beats) if (e.act === 'Hit') lands.set(e.a, rnd(.8, 1.15)); const beats = b.beats, fires = beats.filter(e => ['Fire', 'Launch', 'Bomb'].includes(e.act)).length; let k = 0, end = 1.7; const step = Math.min(.42, 2.3 / Math.max(fires, 1)); let last = .5;
    for (const e of beats) {
      if (e.act === 'Move') { const s = this.stacks[e.a]; this.at(0, () => { s.from = s.p; s.to = world(e.x, e.y); s.t = 0; const d = V.sub(s.to, s.from); if (V.len(d) > 1.5) s.face = ['Retreat', 'Flank'].includes(s.stance) || Math.abs(d[0]) > 3 && (d[0] < 0) !== !!s.side ? Math.atan2(-d[2], d[0]) : Math.atan2(-d[2] * .5, s.side ? -Math.abs(d[0]) - 4 : Math.abs(d[0]) + 4); s.throttle = 1.5; }); }
      else if (e.act === 'Fly') this.at(0, () => this.fly(e.a, world(e.x, e.y), 1.6));
      else if (e.act === 'Hit') { const T = lands.get(e.a); this.at(0, () => this.fly(e.a, null, T)); this.at(T, () => this.impact(e)); last = Math.max(last, T); }
      else if (e.act === 'Fire') { last = .55 + step * k++; this.at(last, () => this.fire(e)); }
      else if (e.act === 'Launch') { last = .55 + step * k++; this.at(last, () => this.launch(e)); }
      else if (e.act === 'Bomb') { last = .55 + step * k++; this.at(last, () => this.bomb(e)); }
      else if (e.act === 'Guard') { const T = lands.get(e.b) ?? 1; this.at(Math.max(0, T - .6), () => this.guard(e)); }
      else if (e.act === 'Pull') this.at(last + .25, () => this.pull(e));
      else if (e.act === 'Board') { last = Math.max(last, .55 + step * k) + .35; this.at(last, () => this.board(e)); last += .9; }
      else if (e.act === 'Die') this.at(last + .55, () => this.finish(e.a));
      else if (e.act === 'Flee') this.at(1.5, () => this.flee(e.a));
      else if (e.act === 'Fix') this.at(2.4, () => { const s = this.stacks[e.a]; for (const q of s.ships) for (let n = 0; n < 6; n++) this.part({ p: V.add(this.shipPos(s, q), ball(1.2)), v: ball(.6), life: .7, size: .3, col: [.3, 2.4, 1] }); });
      end = Math.max(end, last + 1.05);
    }
    // Snap bookkeeping to the core's truth at the end of the round.
    this.at(end, () => { b.stacks.forEach((s, i) => { const o = this.stacks[i]; Object.assign(o, { count: s.count, top: s.top, stance: s.stance, gone: s.gone, aim: s.aim, guns: s.guns, lame: s.lame, marines: s.marines }); this.trim(o); this.label(o); }); if (b.over) this.wrecks(b); this.b = b; this.busy = false; this.on.done?.(b); });
  }
  live(s) { const a = s.ships.filter(q => !q.dead && !q.drift); return a.length ? a : s.ships; }
  shipPos(s, q) { if (q.drift) return q.drift; const wv = s.stance === 'Evade' && !s.planet ? 1.3 / (1 + s.hull * .4) : 0, wt = this.clock * 2.1 + q.ph; const c = Math.cos(s.yaw), n = Math.sin(s.yaw), o = q.off; return [s.p[0] + o[0] * c + o[2] * n, s.p[1] + o[1] + Math.sin(this.clock * .8 + q.ph) * .12 + Math.sin(wt * 1.3) * wv, s.p[2] - o[0] * n + o[2] * c + Math.cos(wt) * wv]; }
  mat(s, q) { return M.trs(this.shipPos(s, q), s.yaw, q.pitch || 0, (q.roll || 0) + (s.bank || 0), q.scale); }
  modelOf(s) { return s.planet ? 'starbase' : s.model; }
  gun(s, q) { const m = this.R.mesh[this.modelOf(s)], g = m?.guns; return M.at(this.mat(s, q), g?.length ? g[Math.random() * g.length | 0] : [1, 0, 0]); }
  mark(s) { const L = this.live(s); if (!L.length) return V.add(s.p, ball(3)); const q = L[Math.random() * L.length | 0], r = (this.R.mesh[this.modelOf(s)]?.radius || 1) * q.scale; return V.add(this.shipPos(s, q), V.mul(ball(1), r * .4)); }

  fire(e) {
    const a = this.stacks[e.a], b = this.stacks[e.b], L = LOOK[e.w], n = clamp(Math.ceil(Math.sqrt(e.n) * 1.6), 1, 16), hit = Math.round(n * e.hits / Math.max(e.n, 1)); if (e.hits && !hit) void 0;
    for (let i = 0; i < n; i++) this.at(i * .045 + rnd(.03), () => {
      const L2 = this.live(a), q = L2[i % Math.max(L2.length, 1)]; if (!q) return; const p = this.gun(a, q), on = i < Math.max(hit, e.hits ? 1 : 0); let t = this.mark(b);
      if (!on) t = V.add(V.add(t, ball(5)), V.mul(V.norm(V.sub(t, p)), 40));
      this.bolts.push({ a: p, b: t, w: L.w * (a.hull > 1 ? 1.7 : 1), c: L.c, t: 0, d: L.d }); this.part({ p, v: [0, 0, 0], life: .16, size: L.w * 14, col: V.mul(L.c, .5) });
      audio.play(L.s, { gain: .35, pan: this.pan(p), gap: .05, rate: a.hull > 1 ? .8 : 1.1 });
      if (on) this.strike(b, t, p, L.c, e.dmg / n);
    });
    this.at(n * .045 + .12, () => this.hurt(b, e));
  }
  strike(b, t, from, col, dmg) {
    const q = this.live(b).reduce((m, s) => V.dist(this.shipPos(b, s), t) < V.dist(this.shipPos(b, m), t) ? s : m, this.live(b)[0]);
    if (b.shield > 0 && q && !b.planet) { const at = this.shipPos(b, q), r = (this.R.mesh[this.modelOf(b)]?.radius || 1) * q.scale * 1.12; this.shields.push({ s: b, q, r: [r, r * .7, r], hit: V.norm(V.sub(from, at)), c: V.mix(b.team, [.4, .8, 1.6], .5), t: 0 }); audio.play('shield_hit', { gain: .25, pan: this.pan(t), gap: .12 }); }
    this.part({ p: t, v: [0, 0, 0], life: .22, size: 1.1 + Math.min(dmg * .03, 2), col: V.mul(col, .7) }); for (let i = 0; i < 5; i++) this.part({ p: t, v: ball(rnd(4, 12)), life: rnd(.2, .5), size: .07, col: [5, 2.4, .8], spark: 1 }); b.flash = Math.min(b.flash + .25, .8);
  }
  hurt(b, e) {
    if (!e.kills && !e.dmg) return; if (e.lame) this.cripple(b, e.lame); if (e.kills) { b.count = Math.max(0, b.count - e.kills); this.trim(b); } this.label(b);
    if (e.dmg >= 1) { const d = document.createElement('span'); d.className = 'dmg'; d.textContent = e.kills ? `−${e.kills}${e.lame ? ` (${e.lame} disabled)` : ''}` : Math.round(e.dmg); b.el.append(d); setTimeout(() => d.remove(), 1100 / this.speed); }
  }
  /** Blow up displayed ships until the display matches the count. */
  trim(b) {
    const want = b.gone ? 0 : b.count <= 0 ? 0 : Math.max(1, Math.ceil(b.count / b.start * b.shown0)); const L = b.ships.filter(q => !q.dead && !q.drift);
    for (let i = 0; i < L.length - want; i++) { const q = L[L.length - 1 - i]; q.dead = .001; this.at(i * .13, () => this.explode(this.shipPos(b, q), [1.6, 3, 6.5, 12][b.hull] * (b.planet ? .6 : 1), b.hull)); }
  }
  note(s, text, good) { const d = document.createElement('span'); d.className = 'dmg say' + (good ? ' good' : ''); d.textContent = text; s.el.append(d); setTimeout(() => d.remove(), 2100 / this.speed); }
  /** Beaten but not destroyed: some displayed ships go dark and drift. */
  cripple(b, n) { const L = this.live(b).filter(q => !q.dead && !q.drift), k = Math.min(L.length, Math.max(1, Math.round(n / b.start * b.shown0))); for (let i = 0; i < k; i++) { const q = L[L.length - 1 - i]; q.drift = this.shipPos(b, q); q.dv = ball(.35); q.dr = rnd(-.25, .25); this.part({ p: q.drift, v: [0, 0, 0], life: .5, size: 3 + b.hull, col: [2, 3, 5] }); this.puff(q.drift, 1, 4); } }
  /** Interceptors rise to meet a salvo and pick missiles out of it. */
  guard(e) {
    const a = this.stacks[e.a], s = this.salvos.get(e.b); if (!s) return; const L = this.live(a), n = clamp(Math.ceil(Math.sqrt(e.n) * 1.4), 1, 14), down = Math.min(s.ms.length - (e.hits < e.n ? 1 : 0), Math.round(s.ms.length * Math.min(1, e.hits / Math.max(s.n, 1))));
    for (let i = 0; i < n; i++) this.at(i * .03, () => { const q = L[i % Math.max(L.length, 1)], m = s.ms[i % Math.max(s.ms.length, 1)]; if (!q || !m) return; const p = this.gun(a, q); this.pods.push({ p, a: p, to: () => m.p, t: 0, T: .3, col: LOOK[13].c, small: 1 }); audio.play('missile_launch', { gain: .18, pan: this.pan(p), gap: .07, rate: 1.7 }); });
    this.at(.34, () => { for (let i = 0; i < down; i++) { const m = s.ms.pop(); if (!m) break; this.part({ p: m.p, v: [0, 0, 0], life: .3, size: 1.6, col: [4, 3, 1.6] }); this.puff(m.p, .7, 3); audio.play('explosion_small', { gain: .22, pan: this.pan(m.p), gap: .05, rate: 1.4 }); } this.note(a, `${e.hits} missile${e.hits === 1 ? '' : 's'} stopped`, a.owner === this.v.me); });
  }
  pull(e) { const a = this.stacks[e.a], b = this.stacks[e.b], L = this.live(a), q = L[0]; if (!q || b.gone) return; const n = Math.min(L.length, 3); for (let i = 0; i < n; i++) this.bolts.push({ a: this.gun(a, L[i]), b: this.mark(b), w: .42, c: V.mul(LOOK[14].c, .6), t: 0, d: 1.4 }); audio.play('shield_hit', { gain: .3, pan: this.pan(b.p), rate: .6 }); }
  /** Marines cross in pods; a taken ship changes colours and pulls out of the line. */
  board(e) {
    const a = this.stacks[e.a], b = this.stacks[e.b], L = this.live(a), q = b.ships.find(x => x.drift && !x.dead && !x.taken), to = q ? q.drift : b.p, n = clamp(Math.ceil(Math.sqrt(e.n)), 2, 8);
    for (let i = 0; i < n; i++) this.at(i * .06, () => { const s = L[i % Math.max(L.length, 1)], p = s ? this.gun(a, s) : a.p; this.pods.push({ p, a: p, to: () => V.add(to, V.mul(ball(1), .4)), t: 0, T: .8, col: V.mul(a.team, 5), mesh: 'transport' }); }); if (q) this.bolts.push({ a: a.p, b: to, w: .5, c: V.mul(LOOK[14].c, .6), t: 0, d: 1.3 });
    this.at(.9, () => { for (let i = 0; i < 10; i++) this.part({ p: V.add(to, ball(.8)), v: ball(3), life: rnd(.2, .6), size: .08, col: [5, 3, 1], spark: 1 }); audio.play(e.kills ? 'ui_confirm' : 'explosion_small', { gain: .5, pan: this.pan(to), rate: .8 }); this.note(b, e.kills ? 'Ship captured' : 'Boarders beaten back', (e.kills > 0) === (a.owner === this.v.me)); if (q && e.kills) { q.taken = a.team; q.dv = [a.side ? 5 : -5, .6, 0]; q.dr = 0; this.part({ p: to, v: [0, 0, 0], life: 1, size: 1, grow: 7, col: V.mul(a.team, 5), kind: 17 }); } });
  }
  /** After the last shot, the loser's drifting ships are blown up. */
  wrecks(b) { this.stacks.forEach(s => { if (s.side !== b.winner) for (const q of s.ships) if (q.drift && !q.dead && !q.taken) { q.dead = .001; this.at(rnd(.8), () => this.explode(q.drift, [1.6, 3, 6.5, 12][s.hull], s.hull)); } }); }
  finish(i) { const s = this.stacks[i]; s.count = 0; this.trim(s); this.label(s); }
  flee(i) { const s = this.stacks[i]; if (s.gone) return; this.warpFlash(s); audio.play('warp', { gain: .6, pan: this.pan(s.p) }); s.gone = true; s.ships.forEach(q => q.dead = 9); }
  warpFlash(s) { const g = .55 / Math.sqrt(Math.max(s.ships.length, 1)) / (1 + s.hull * .5); for (const q of s.ships) { const p = this.shipPos(s, q), r = GAP[s.hull] * .8, d = [Math.cos(s.yaw), 0, -Math.sin(s.yaw)]; this.part({ p, v: [0, 0, 0], life: .5, size: r * 1.3, col: V.mul([1.2, 2, 5], g) }); this.part({ p, v: [0, 0, 0], life: .6, size: r * .4, grow: r * 3, col: V.mul([.6, 1.1, 2.6], g), kind: 17 }); this.bolts.push({ a: V.sub(p, V.mul(d, 46)), b: p, w: Math.min(r * .08, .4), c: V.mul([.8, 1.6, 4], g), t: 0, d: .45 }); } }

  launch(e) {
    const a = this.stacks[e.a], L = LOOK[e.w], n = clamp(Math.ceil(Math.sqrt(e.n) * 1.5), 1, 14), ms = []; const live = this.live(a);
    for (let i = 0; i < n; i++) { const q = live[i % Math.max(live.length, 1)], p = q ? this.gun(a, q) : a.p; ms.push({ p, o: V.mul(ball(1), rnd(1.5, 5)), v: ball(1), lag: i * .05 }); }
    this.salvos.set(e.hits, { ms, n: e.n, w: e.w, to: e.b, L, a: V.add(a.p, [a.side ? -4 : 4, 0, 0]), b: V.add(V.mix(a.p, this.stacks[e.b].p, .13), [0, 1, 0]), t: 0, T: 1.4 }); audio.play(L.s, { gain: .5, pan: this.pan(a.p), gap: .08 });
  }
  fly(id, to, T) { const s = this.salvos.get(id); if (s) { s.a = s.c || s.a; s.b = to; s.t = 0; s.T = T; } }
  impact(e) {
    const s = this.salvos.get(e.a), b = this.stacks[e.b], L = LOOK[e.w]; if (!s) return; this.salvos.delete(e.a); const good = e.hits > 0;
    if (!e.n) return; s.ms.forEach((m, i) => this.at(i * .035, () => { const p = good ? this.mark(b) : V.add(m.p, ball(4)), k = (L.sz || .5) * 3; this.part({ p, v: [0, 0, 0], life: .3, size: k * 1.4, col: V.mul(L.c, .9) }); this.puff(p, k * .45, 3); audio.play('explosion_small', { gain: .35, pan: this.pan(p), gap: .06 }); if (good) this.strike(b, p, m.p, L.c, e.dmg / s.ms.length); })); this.at(s.ms.length * .035 + .05, () => { this.hurt(b, e); this.shake += Math.min(e.dmg * .003, .4); });
  }
  bomb(e) {
    const a = this.stacks[e.a], w = this.stacks[e.b], L = LOOK[e.w], n = clamp(Math.ceil(Math.sqrt(e.n)), 2, 14), c = this.planetAt(), R = this.planetR;
    for (let i = 0; i < n; i++) this.at(i * .07, () => { const q = this.live(a)[0]; if (!q) return; const p = this.gun(a, q), d = V.norm(V.add(V.sub(p, c), V.mul(ball(1), R * .5))), t = w.count > 0 && w.ships.length ? this.mark(w) : V.add(c, V.mul(d, R * 1.002)); this.parts.push({ p, v: V.mul(V.sub(t, p), 1 / .8), life: .8, age: 0, size: L.sz * 1.4, col: L.c, kind: 16, a: 0, rot: 0 }); this.at(.8, () => { this.part({ p: t, v: [0, 0, 0], life: .7, size: 6, col: [6, 3, 1.2] }); this.part({ p: t, v: [0, 0, 0], life: 1.1, size: .6, grow: 7, col: [2.4, 1, .4], kind: 17 }); this.puff(t, 1.6, 4); audio.play('explosion_big', { gain: .4, pan: .6, gap: .15 }); this.shake += .12; }); }); this.at(1.1, () => this.hurt(w, e));
  }

  part(o) { if (this.parts.length < 3600) this.parts.push({ age: 0, kind: 16, a: 0, rot: rnd(6), ...o }); }
  puff(p, k, n) { for (let i = 0; i < n; i++) { const u = rnd(.5, 1.1); this.part({ p: V.add(p, ball(k * .4)), v: ball(k * .9), life: u, size: k * rnd(.6, 1), grow: k * 1.4, fire: 1, col: [6, 2.6, .8], kind: Math.random() * 16 | 0, a: 1, vr: rnd(-1, 1) }); } }
  explode(p, k, hull) {
    this.shake += [.1, .25, .7, 1.4][hull]; this.part({ p, v: [0, 0, 0], life: .28 + hull * .1, size: k * 3.2, col: [7, 5.2, 3.4] }); this.part({ p, v: [0, 0, 0], life: .9 + hull * .25, size: k * 1.6, col: [3, 1, .3] }); this.puff(p, k * .75, 7 + hull * 5);
    this.part({ p, v: [0, 0, 0], life: .7 + hull * .3, size: k * .3, grow: k * (3 + hull), col: hull > 1 ? [1.4, 2, 4] : [2.6, 1.4, .6], kind: 17 });
    for (let i = 0; i < 18 + hull * 22; i++) this.part({ p, v: ball(rnd(k * 2, k * 7)), life: rnd(.4, 1.3), size: .06 + k * .012, col: [7, 3, .9], spark: 1, drag: 1.2 });
    for (let i = 0; i < 3 + hull * 4 && this.debris.length < 70; i++) this.debris.push({ p, v: ball(rnd(k * .5, k * 2)), r: rnd(6), vr: rnd(-4, 4), s: rnd(.06, .16) * k, age: 0, m: 'rock' + (1 + i % 3) });
    if (hull > 1) for (let i = 0; i < 4 + hull; i++) this.at(rnd(.1, 1), () => { const q = V.add(p, ball(k * .8)); this.puff(q, k * .4, 4); this.part({ p: q, v: [0, 0, 0], life: .25, size: k * 1.3, col: [6, 3.4, 1.6] }); audio.play('explosion_small', { gain: .4, pan: this.pan(q), gap: .05 }); });
    audio.play(hull > 1 ? 'explosion_big' : 'explosion_small', { gain: .4 + hull * .15, pan: this.pan(p), gap: .06, rate: 1.1 - hull * .08 });
  }

  get planetR() { return 34 + this.star.size * .06; }
  planetAt() { const w = world(94, 30); return [w[0] + this.planetR + 9, -9, 0]; }
  bind(el) {
    let d = null, moved = 0; el.addEventListener('pointerdown', e => { if (!this.active) return; d = [e.clientX, e.clientY]; moved = 0; el.setPointerCapture(e.pointerId); });
    el.addEventListener('pointermove', e => { if (!this.active || !d) return; const x = e.clientX - d[0], y = e.clientY - d[1]; moved += Math.abs(x) + Math.abs(y); this.cam.yaw -= x * .006; this.cam.pitch = clamp(this.cam.pitch + y * .005, -.15, 1.4); this.cam.user = 14; d = [e.clientX, e.clientY]; });
    el.addEventListener('pointerup', e => { if (this.active && d && moved < 6) this.on.pick?.(this.pick(e.clientX, e.clientY)); d = null; });
    el.addEventListener('wheel', e => { if (!this.active) return; e.preventDefault(); this.cam.zoom = clamp((this.cam.zoom || 1) * Math.exp(clamp(e.deltaY, -80, 80) * .002), .22, 2.2); }, { passive: false });
  }
  pick(x, y) { let best = null, near = 60; this.stacks.forEach((s, i) => { if (s.gone || (!s.count && !s.planet)) return; const p = this.R.project(s.p); if (p) { const d = Math.hypot(p[0] - x, p[1] - y); if (d < near) { near = d; best = i; } } }); return best; }

  frame(t, real) {
    const R = this.R, dt = Math.min(real, .05) * this.speed, c = this.cam; this.clock += dt; this.intro += real;
    const due = this.queue.filter(q => q.t <= this.clock).sort((a, b) => a.t - b.t); this.queue = this.queue.filter(q => q.t > this.clock); due.forEach(q => q.f());
    // Follow the living.
    const all = this.stacks.filter(s => !s.gone && s.count > 0), ships = all.filter(s => !s.planet), A = ships.some(s => s.side) && ships.some(s => !s.side) ? ships : all; let mid = [0, 0, 0], wide = 30; if (A.length) { const lo = k => Math.min(...A.map(s => s.p[k])), hi = k => Math.max(...A.map(s => s.p[k])); mid = [(lo(0) + hi(0)) / 2, 0, (lo(2) + hi(2)) / 2]; wide = Math.max(26, ...A.map(s => V.dist(s.p, mid) + GAP[s.hull])); }
    mid[1] = -wide * .06; c.at = V.mix(c.at, mid, 1 - Math.exp(-real * 1.2)); const shape = clamp(R.canvas.clientWidth / Math.max(R.canvas.clientHeight, 1), .6, 1.8); c.want = clamp(wide * 1.32 / (.41 * shape), 40, 190); if (this.intro === real) { c.dist = c.want; c.at = mid; } c.dist += (c.want - c.dist) * (1 - Math.exp(-real * .9)); if ((c.user -= real) < 0) { c.yaw += real * .035; c.pitch += (.3 + .1 * Math.sin(t * .11) - c.pitch) * real * .25; }
    this.shake = Math.min(this.shake * Math.exp(-real * 5), 2.2); const k = this.shake * .5, D = c.dist * (c.zoom || 1) * (1 + Math.max(0, 1.4 - this.intro) * .5), cp = Math.cos(c.pitch);
    const eye = [c.at[0] + Math.sin(c.yaw) * cp * D + rnd(-k, k), c.at[1] + Math.sin(c.pitch) * D + rnd(-k, k), c.at[2] + Math.cos(c.yaw) * cp * D + rnd(-k, k)];
    R.camera(eye, c.at, .78, .3, 1200); R.sun = this.sunDir; R.sunC = this.sunC; R.amb = [[.17, .2, .34], [.32, .18, .16], [.14, .27, .24]][this.seed % 3]; R.skyGain = .95; R.fringe = 1; R.sky(this.neb);
    if (this.star.biome < 10) R.planet(this.planetAt(), this.planetR, { kind: this.star.throne ? 10 : this.star.biome, seed: this.seed, spin: this.clock * .008 + 1, city: this.star.owner === 99 ? 0 : clamp(this.star.pop / 90, .3, 1.1), atm: [[.3, .55, 1], [.3, .6, 1], [.4, .8, .6], [.9, .6, .4], [1, .7, .4], [.4, .4, .4], [.6, .8, 1], [1, .35, .12], [.6, .9, .2], [.7, .3, 1], [1, .7, .3]][this.star.biome], air: this.star.biome === 5 ? .15 : 1 });
    for (const r of this.rocks) R.ship(r.m, M.trs(r.p, r.r + this.clock * r.v, r.r * 2, this.clock * r.v * .7, r.s), { det: .7 });
    for (const s of this.stacks) this.drawStack(s, dt);
    for (const d of this.debris) { d.age += dt; d.p = V.add(d.p, V.mul(d.v, dt)); R.ship(d.m, M.trs(d.p, d.r + d.age * d.vr, d.age * d.vr * .6, 0, d.s), { det: 1, dead: clamp((d.age - 3) / 2, 0, 1), flash: Math.max(0, 1.4 - d.age * 1.3) }); } this.debris = this.debris.filter(d => d.age < 5);
    this.drawSalvos(dt);
    for (const d of this.pods) { d.t += dt / d.T; const g = d.to(), u = clamp(d.t, 0, 1), old = d.p; d.p = V.add(V.mix(d.a, g, u), [0, Math.sin(u * Math.PI) * 1.4, 0]); const h = V.norm(V.sub(d.p, old)); if (d.mesh) R.ship(d.mesh, M.trs(d.p, Math.atan2(-h[2], h[0]), 0, 0, .7 / (R.mesh[d.mesh]?.radius || 1)), { det: 1, team: V.mul(d.col, .2), glow: 1.6 }); R.sprite(d.p, d.small ? .5 : .8, d.col); if (Math.random() < dt * 50) this.part({ p: old, v: ball(.2), life: .5, size: .14, grow: .25, col: V.mul(d.col, .25) }); } this.pods = this.pods.filter(d => d.t < 1);
    for (const b of this.bolts) { b.t += dt; const u = b.t / b.d; if (u < 1) { const g = 1 - u * u; R.beam(b.a, b.b, b.w * (1 + g) * 2.4, V.mul(b.c, g)); R.sprite(b.b, b.w * 7 * g, V.mul(b.c, .6 * g)); } } this.bolts = this.bolts.filter(b => b.t < b.d);
    for (const p of this.parts) this.drawPart(p, dt); this.parts = this.parts.filter(p => p.age < p.life);
    R.soft(() => { for (const h of this.shields) { h.t += dt * 1.7; if (h.t < 1) R.shield(this.shipPos(h.s, h.q), h.r, h.c, h.hit, h.t); } }); this.shields = this.shields.filter(h => h.t < 1).slice(-40);
    this.labels();
  }
  drawStack(s, dt) {
    if (s.t !== undefined) { s.t += dt / 1.6; s.p = V.mix(s.from, s.to, ease(clamp(s.t, 0, 1))); if (s.t >= 1) { s.t = undefined; s.throttle = .45; if (s.stance !== 'Retreat') s.face = s.heading; } }
    let d = s.face - s.yaw; d = Math.atan2(Math.sin(d), Math.cos(d)); const turn = d * (1 - Math.exp(-dt * 2.6)); s.yaw += turn; s.bank = (s.bank || 0) * .94 - turn * 1.6 * .4; s.flash *= Math.exp(-dt * 5);
    const R = this.R, name = this.modelOf(s), m = R.mesh[name], age = this.clock - s.arrive; if (!m) return;
    for (const q of s.ships) {
      if (q.dead >= 1.05) continue; if (q.dead > 0) { q.dead += dt * (s.hull > 1 ? .5 : 1.1); q.roll += dt * .5; q.pitch = (q.pitch || 0) - dt * .12; }
      if (q.drift) { q.drift = V.add(q.drift, V.mul(q.dv, dt)); q.roll += q.dr * dt; q.pitch = (q.pitch || 0) + q.dr * dt * .6; if (q.taken) { q.age = (q.age || 0) + dt; q.dv = V.mul(q.dv, 1 + dt * .5); if (q.age > 5) q.dead = 9; } else if (Math.random() < dt * 5) this.part({ p: V.add(q.drift, ball(.8)), v: ball(2.5), life: .3, size: .06, col: [3, 4, 6], spark: 1 }); }
      if (age < 0) continue; const slide = Math.max(0, 1 - age / .4), p = this.shipPos(s, q), W = this.mat(s, q); if (slide > 0 && !s.planet) { W[12] += (s.side ? 1 : -1) * slide * slide * 60; }
      R.ship(name, W, { team: q.taken || s.team, det: [.8, .55, .35, .22][s.hull], flash: s.flash + (q.dead ? .5 : 0), dead: Math.min(q.dead, 1), glow: q.dead ? .3 + Math.random() : q.drift && !q.taken ? (Math.random() < .1 ? .5 : .04) : .8 + s.throttle * .4 });
      if (!q.dead && !(q.drift && !q.taken)) for (const e of (m.engines || [])) { const g = M.at(W, e), r = (e[3] || .1) * q.scale, c = this.glow(s), th = s.throttle * (.85 + Math.random() * .3), back = [-Math.cos(s.yaw), 0, Math.sin(s.yaw)]; R.sprite(g, r * 3.6 * (.6 + th * .5), V.mul(c, .36 * th + .14)); R.beam(g, V.add(g, V.mul(back, r * (5 + 16 * th))), r * 1.1, V.mul(c, .13 + th * .2)); }
      void p;
    }
  }
  glow(s) { const n = s.model; return n.startsWith('vrakh') || n === 'pirate' ? [5, 1.7, .5] : n.startsWith('syllith') || n === 'leviathan' ? [1.7, 4.4, .7] : n.startsWith('aethari') ? [3.2, 1.6, 5] : n === 'warden' ? [5, 3, .9] : [1.1, 2.4, 5]; }
  drawSalvos(dt) {
    const R = this.R; for (const s of this.salvos.values()) {
      s.t += dt; const u = clamp(s.t / s.T, 0, 1), goal = s.b || this.stacks[s.to].p, c = V.mix(s.a, goal, u), dir = V.norm(V.sub(goal, s.a)); s.c = c;
      s.ms.forEach((m, i) => {
        const w = this.clock * 1.6 + i * 2.4, want = V.add(V.sub(c, V.mul(dir, i * .5)), [m.o[0], m.o[1] + Math.sin(w) * .8, m.o[2] + Math.cos(w) * .8]), k = 1 - Math.exp(-dt * 7), old = m.p; m.p = V.mix(m.p, want, k); const h = V.norm(V.add(V.sub(m.p, old), V.mul(dir, .02)));
        if (s.w === 8) { R.sprite(m.p, 1.5, s.L.c, 0, this.clock * 5); R.sprite(m.p, .55, [6, 5, 7]); } else { const yaw = Math.atan2(-h[2], h[0]); R.ship('missile', M.trs(m.p, yaw, Math.asin(clamp(h[1], -1, 1)), w, 2.4), { det: 2, team: this.colors ? [.6, .3, .2] : 0 }); R.sprite(V.sub(m.p, V.mul(h, .5)), .5, s.L.c); }
        if (Math.random() < dt * 40) this.part({ p: V.sub(m.p, V.mul(h, .6)), v: ball(.25), life: s.w === 8 ? .5 : 1.1, size: .16, grow: .5, col: s.w === 8 ? V.mul(s.L.c, .4) : [.3, .27, .26], kind: s.w === 8 ? 16 : Math.random() * 16 | 0, a: s.w === 8 ? 0 : .5 });
      });
    }
  }
  drawPart(p, dt) {
    p.age += dt; const u = p.age / p.life; if (u >= 1) return; if (p.drag) p.v = V.mul(p.v, Math.exp(-dt * p.drag)); p.p = V.add(p.p, V.mul(p.v, dt)); const f = 1 - u, R = this.R;
    if (p.spark) { R.beam(V.sub(p.p, V.mul(p.v, .045)), p.p, p.size * (1 + f), V.mul(p.col, f * f)); return; }
    let col = V.mul(p.col, f * f), a = p.a; if (p.fire) { const h = Math.max(0, 1 - u * 1.9); col = V.add(V.mul([6, 2.3, .6], h * h), V.mul([.09, .075, .07], f)); a = f * Math.min(1, u * 4) * .8; col = V.mul(col, f); } else if (p.a) { col = V.mul(p.col, f); a = p.a * f; }
    R.sprite(p.p, p.size + (p.grow || 0) * (1 - f * f), col, a, p.rot + (p.vr || 0) * p.age, p.kind);
  }
  labels() {
    const placed = [];
    for (const s of this.stacks) {
      const p = this.R.project(V.add(s.p, [0, [2.4, 3.4, 5.4, 8][s.hull] + 1, 0])), off = s.gone || (!s.count && !s.planet) || this.clock < s.arrive || !p;
      s.el.style.display = off ? 'none' : ''; s.el.classList.toggle('on', this.sel === s.i); s.el.classList.toggle('aimed', this.sel != null && this.stacks[this.sel]?.aim === s.i); if (!off) placed.push({ el: s.el, x: p[0], y: p[1] });
    }
    // Lift a label clear of any it would cover.
    placed.sort((a, b) => b.y - a.y).forEach((a, i) => { for (let k = 0; k < i; k++) { const b = placed[k]; if (Math.abs(a.x - b.x) < 120 && Math.abs(a.y - b.y) < 34) { a.y = b.y - 34; k = -1; } } a.el.style.transform = `translate(-50%,-100%) translate(${a.x.toFixed(1)}px,${a.y.toFixed(1)}px)`; });
  }
}
