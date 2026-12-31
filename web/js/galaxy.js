// The star map: glowing stars, living borders, fleets in flight.
import { V, M, hex } from './gl.js';
import { esc } from './ui.js';
import { DeepSpace, sunOf } from './deepspace.js';
export const HUES = [[.55, .7, 1], [.8, .9, 1], [1, .96, .82], [1, .85, .5], [1, .62, .3], [1, .38, .22]];
const NONE = 99, SPACE = 999;

export class Galaxy {
  constructor(R, layer) {
    this.R = R; this.layer = layer; this.cam = { at: [15, 0, 10], dist: 34, yaw: 0, pitch: 1.02 }; this.goal = null;
    this.sel = null; this.hover = -1; this.labels = []; this.badges = new Map(); this.on = {}; this.active = false; this.fx = []; this.deep = new DeepSpace(R);
  }
  setView(v, colors) {
    const first = !this.v || this.v.width !== v.width || this.v.stars.length !== v.stars.length || this.v.stars[0].name !== v.stars[0].name;
    this.v = v; this.colors = colors; this.K = new Float32Array(12);
    v.empires.forEach((e, i) => this.K.set(hex(colors[i]), i * 3));
    if (first) {
      this.deep.open(v.stars.reduce((n, s) => (n * 31 + Math.round(s.x * 97 + s.y * 131)) % 99991, 7)); this.suns = v.stars.map(sunOf);
      this.layer.replaceChildren(); this.badges.clear();
      this.labels = v.stars.map((s, i) => { const d = document.createElement('div'); d.className = 'star'; d.dataset.star = i; this.layer.append(d); return d; });
      const home = v.stars.find(s => s.mine) || v.stars[0]; this.cam.at = [home.x, 0, home.y]; this.cam.dist = 17; this.cam.yaw = 0;
    }
    v.stars.forEach((s, i) => {
      const d = this.labels[i], own = s.owner !== NONE, tag = s.mine ? Math.round(s.pop) : own && s.live ? Math.round(s.pop) : '';
      d.innerHTML = `<b>${s.known || own || s.throne ? esc(s.name) : '·'}</b>${tag !== '' ? `<i>${tag}</i>` : ''}${s.guard ? '<em>☠</em>' : ''}${s.can_settle && s.reach <= v.fuel ? '<u>◆</u>' : ''}`;
      d.style.color = own ? colors[s.owner] : ''; d.classList.toggle('dim', !s.known && !own);
    });
    const live = new Set();
    for (const f of v.fleets) {
      live.add(f.id); let b = this.badges.get(f.id);
      if (!b) { b = document.createElement('button'); b.className = 'fleet'; b.dataset.fleet = f.id; this.layer.append(b); this.badges.set(f.id, b); }
      b.textContent = f.ships.reduce((a, n) => a + n, 0); b.style.setProperty('--c', colors[f.owner]); b.classList.toggle('foe', v.empires[f.owner].treaty === 'War' && f.owner !== v.me);
      b.title = `${v.empires[f.owner].name} fleet`;
    }
    for (const [id, b] of this.badges) if (!live.has(id)) { b.remove(); this.badges.delete(id); }
  }
  /** Short warnings under the names of worlds that need attention. */
  mark(notes) { this.labels.forEach(d => d.querySelector('.mark')?.remove()); for (const n of notes) if (n.mark && !this.labels[n.star].querySelector('.mark')) { const q = document.createElement('span'); q.className = 'mark l' + n.level; q.textContent = n.mark; this.labels[n.star].append(q); } }
  focus(i, dist) { const s = this.v.stars[i]; this.goal = { at: [s.x, 0, s.y], dist: dist || Math.min(this.cam.dist, 16) }; }
  fleetPos(f) {
    if (f.at !== SPACE) {
      const s = this.v.stars[f.at], here = this.v.fleets.filter(o => o.at === f.at), k = here.findIndex(o => o.id === f.id), a = -.6 + k * .85;
      return [s.x + Math.cos(a) * .62, .18, s.y + Math.sin(a) * .62];
    }
    return [f.x, .2, f.y];
  }
  pick(x, y) {
    let best = null, near = 26;
    for (const f of this.v.fleets) { const p = this.R.project(this.fleetPos(f)); if (p) { const d = Math.hypot(p[0] - x, p[1] - y); if (d < near - 8) { near = d + 8; best = { fleet: f.id }; } } }
    this.v.stars.forEach((s, i) => { const p = this.R.project([s.x, 0, s.y]); if (p) { const d = Math.hypot(p[0] - x, p[1] - y); if (d < near) { near = d; best = { star: i }; } } });
    return best;
  }
  bind(el) {
    let down = null, moved = 0; const pts = new Map();
    el.addEventListener('pointerdown', e => { if (!this.active) return; pts.set(e.pointerId, [e.clientX, e.clientY]); down = { x: e.clientX, y: e.clientY, b: e.button || (e.shiftKey ? 2 : 0) }; moved = 0; this.goal = null; el.setPointerCapture(e.pointerId); });
    el.addEventListener('pointermove', e => {
      if (!this.active) return;
      if (!down) { const p = this.pick(e.clientX, e.clientY); this.hover = p?.star ?? -1; el.style.cursor = p ? 'pointer' : 'grab'; return; }
      const dx = e.clientX - down.x, dy = e.clientY - down.y; moved += Math.abs(dx) + Math.abs(dy); const c = this.cam;
      if (pts.size === 2) { const [a, b] = [...pts.values()], d0 = Math.hypot(a[0] - b[0], a[1] - b[1]); pts.set(e.pointerId, [e.clientX, e.clientY]); const [p, q] = [...pts.values()]; c.dist = clamp(c.dist * d0 / Math.max(20, Math.hypot(p[0] - q[0], p[1] - q[1])), 5, 60); }
      else if (down.b) { c.yaw -= dx * .005; c.pitch = clamp(c.pitch + dy * .004, .35, 1.45); }
      else { const a = this.R.ground(down.x, down.y), b = this.R.ground(e.clientX, e.clientY); if (a && b) { const lim = this.v; c.at = [clamp(c.at[0] + a[0] - b[0], 0, lim.width), 0, clamp(c.at[2] + a[2] - b[2], 0, lim.height)]; } }
      down.x = e.clientX; down.y = e.clientY;
    });
    const up = e => { pts.delete(e.pointerId); if (this.active && down && moved < 6) { const p = this.pick(e.clientX, e.clientY); this.on.pick?.(p, down.b); } if (!pts.size) down = null; };
    el.addEventListener('pointerup', up); el.addEventListener('pointercancel', e => { pts.delete(e.pointerId); down = null; });
    el.addEventListener('wheel', e => { if (!this.active) return; e.preventDefault(); this.goal = null; const c = this.cam, g = this.R.ground(e.clientX, e.clientY), k = Math.exp(clamp(e.deltaY, -80, 80) * .0022), d = clamp(c.dist * k, 5, 60); if (g) c.at = V.mix(g, c.at, d / c.dist); c.dist = d; }, { passive: false });
    el.addEventListener('contextmenu', e => e.preventDefault());
  }
  show(on) { this.active = on; this.layer.hidden = !on; }
  frame(t, dt) {
    const R = this.R, v = this.v, c = this.cam; if (!v) return;
    if (this.goal) { const k = 1 - Math.exp(-dt * 5); c.at = V.mix(c.at, this.goal.at, k); c.dist += (this.goal.dist - c.dist) * k; if (V.dist(c.at, this.goal.at) < .02) this.goal = null; }
    const cp = Math.cos(c.pitch), eye = [c.at[0] + Math.sin(c.yaw) * cp * c.dist, Math.sin(c.pitch) * c.dist, c.at[2] + Math.cos(c.yaw) * cp * c.dist];
    R.camera(eye, c.at, .72, .1, 400); R.sun = V.norm([.35, .8, .4]); R.sunC = [1.1, 1.05, 1]; R.amb = [.2, .24, .36]; R.fringe = 0; this.deep.draw([(c.at[0] - v.width / 2) * .011, 0, (c.at[2] - v.height / 2) * .011], dt);
    const S = new Float32Array(256); v.stars.forEach((s, i) => S.set([s.x, s.y, s.owner, s.owner === NONE ? 1 : 1.35 + Math.min(s.pop || 40, 150) / 190], i * 4));
    const f = this.sel?.fleet != null ? v.fleets.find(q => q.id === this.sel.fleet && q.owner === v.me) : null, ss = f || (this.sel?.star != null ? v.stars[this.sel.star] : v.stars[0]);
    const tanks = f && f.ships.every((n, k) => !n || v.designs[k].special === 'Tanks');
    R.soft(() => R.land({ box: [-6, -6, v.width + 6, v.height + 6], S, N: v.stars.length, K: this.K, fuel: f ? v.fuel + (tanks ? 3 : 0) : 0, pick: [ss.x, ss.y, 0, v.me] }));
    v.stars.forEach((s, i) => {
      const p = [s.x, 0, s.y], sun = this.suns[i], lit = s.known || s.owner !== NONE;
      if (s.throne) { R.sprite(p, 1.25, [1.6, 1.1, .45], .9, t * .15, 19); R.sprite(p, 2.6, [.35, .2, .6]); }
      // Never let a far-off sun shrink below a few pixels.
      this.deep.sun(p, Math.max(sun.rad, c.dist * .0032), sun.color, lit ? 1 : .62, sun.seed, lit ? sun.spike : .6);
      if (s.owner !== NONE) R.sprite(p, .52, V.mul(hex(this.colors[s.owner]), 1.5), 0, 0, 17);
      if (this.sel?.star === i || this.hover === i) R.sprite(p, .74 + .04 * Math.sin(t * 4), this.sel?.star === i ? [2.2, 1.9, 1.1] : [.7, .7, .8], 0, 0, 17);
      if (c.dist < 15 && s.known && s.biome < 10) { const a = t * .12 + i * 2.1; R.planet([s.x + Math.cos(a) * .42, .05, s.y + Math.sin(a) * .42], .06 + s.size * .0004, { kind: s.throne ? 10 : s.biome, seed: i, spin: t * .2, city: s.owner !== NONE ? .8 : 0, air: s.biome < 5 ? .8 : .2 }); }
    });
    this.deep.flush();
    for (const q of v.fleets) {
      const p = this.fleetPos(q), e = v.empires[q.owner], all = ['terran', 'vrakh', 'syllith', 'aethari'];
      let hull = 0, race = all[e.race]; q.ships.forEach((n, k) => { const d = q.owner === v.me && v.designs[k], h = d ? d.hull : k; if (n && h >= hull) { hull = h; race = all[d && d.prize ? d.origin : e.race]; } });
      const m = R.mesh[`${race}_${['small', 'medium', 'large', 'huge'][hull]}`]; let yaw = .6; const team = hex(this.colors[q.owner]);
      if (q.dest !== SPACE) { const d = v.stars[q.dest], a = [d.x, .1, d.y]; yaw = Math.atan2(-(d.y - p[2]), d.x - p[0]); R.beam([p[0], .1, p[2]], a, .035, V.mul(team, q.owner === v.me ? 1.6 : .9), -3); }
      const sc = (.3 + hull * .05) / (m?.radius || 1), at = [p[0], p[1] + .02 * Math.sin(t * 1.5 + q.id), p[2]];
      if (m) R.ship(`${race}_${['small', 'medium', 'large', 'huge'][hull]}`, M.trs(at, yaw, 0, 0, sc), { team, det: .3, glow: 1.4 });
      if (this.sel?.fleet === q.id) R.sprite(at, .42, [2.2, 1.9, 1.1], 0, 0, 17);
    }
    for (const q of v.convoys) {
      const d = v.stars[q.dest], yaw = Math.atan2(-(d.y - q.y), d.x - q.x), team = hex(this.colors[q.owner]);
      R.beam([q.x, .1, q.y], [d.x, .1, d.y], .03, V.mul(team, .8), -5); R.ship('transport', M.trs([q.x, .15, q.y], yaw, 0, 0, .2 / (R.mesh.transport?.radius || 1)), { team, det: .4 });
    }
    // HTML labels ride on top.
    const W = R.canvas.clientWidth, H = R.canvas.clientHeight, small = c.dist > 30;
    v.stars.forEach((s, i) => { const p = R.project([s.x, 0, s.y]), d = this.labels[i]; if (!p || p[0] < -50 || p[1] < -30 || p[0] > W + 50 || p[1] > H + 30) { d.style.display = 'none'; return; } d.style.display = ''; d.style.transform = `translate(-50%,0) translate(${p[0].toFixed(1)}px,${(p[1] + 300 / c.dist + 4).toFixed(1)}px)`; d.classList.toggle('small', small); });
    for (const q of v.fleets) { const p = R.project(this.fleetPos(q)), b = this.badges.get(q.id); if (!b) continue; b.style.display = p ? '' : 'none'; if (p) b.style.transform = `translate(6px,-22px) translate(${p[0].toFixed(1)}px,${p[1].toFixed(1)}px)`; b.classList.toggle('on', this.sel?.fleet === q.id); }
  }
}
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
