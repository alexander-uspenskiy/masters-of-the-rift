// All panels and screens. Pure rendering from the view, plus one table of click handlers.
import { core } from './core.js';
import { audio } from './audio.js';
import { store } from './store.js';
import { Rooms } from './rooms.js';
import { Renderer, M, V, hex } from './gl.js';
import { RANKS } from './battle.js';
import { matters, hurdles } from './advisor.js';

import { art as pic } from './files.js';
export const $ = s => document.querySelector(s);
export const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const NONE = 99, SPACE = 999, fmt = n => n >= 10000 ? (n / 1000).toFixed(0) + 'k' : n >= 1000 ? (n / 1000).toFixed(1) + 'k' : n >= 100 || Number.isInteger(n) ? Math.round(n).toString() : n.toFixed(1);
const FIELDS = ['Computers', 'Construction', 'Force fields', 'Planetology', 'Propulsion', 'Weapons'], CH = ['Ships', 'Defence', 'Industry', 'Ecology', 'Research'], CC = ['#ff9f5a', '#6fb7ff', '#d8b36a', '#7fd6a0', '#c08bff'];
const POLICY = [[1, 'Balanced'], [2, 'Industry'], [3, 'Research'], [4, 'Shipyard'], [5, 'Defence']];
const MOOD = m => m < -60 ? 'Hateful' : m < -25 ? 'Hostile' : m < 5 ? 'Wary' : m < 30 ? 'Cordial' : m < 60 ? 'Friendly' : 'Devoted';
const TREATY = { Unmet: 'No contact', War: 'At war', Peace: 'No treaty', Pact: 'Non-aggression pact', Alliance: 'Alliance' };
const face = r => pic('portrait_' + r.id);

export class UI {
  constructor(game) { this.g = game; this.sel = null; this.screen = null; this.split = []; this.mode = null; this.talk = {}; this.draft = null; this.slot = 0; this.cards = []; this.setup = { race: 0, level: 2, rivals: 3, stars: 36 }; this.rooms = new Rooms(this); this.listen(); }
  get v() { return this.g.v; } get rp() { return this.v.stars.reduce((n, s) => n + (s.mine ? s.mine.research : 0), 0); } get R() { return core.rules; }
  color(i) { return this.R.races[this.v.empires[i].race].color; }

  listen() {
    document.addEventListener('click', e => { audio.wake(); const b = e.target.closest('[data-do]'); if (!b || b.disabled) return; audio.play('ui_click', { gain: .5 }); this[b.dataset.do](b.dataset, b); });
    document.addEventListener('input', e => { const b = e.target.closest('[data-in]'); if (b) this[b.dataset.in](b.dataset, b, false); });
    document.addEventListener('change', e => { const b = e.target.closest('[data-in]'); if (b) this[b.dataset.in](b.dataset, b, true); });
    document.addEventListener('keydown', e => {
      if (document.querySelector('dialog[open]') || e.target.matches('input[type=text],select') || !$('#menu').hidden) return;
      if (e.key === 'Escape') { if (this.mode) { this.mode = null; this.drawPanel(); } else if (this.screen && this.screen !== 'end') this.close(); else if (this.g.ground.active) this.g.lift(); else this.deselect(); }
      else if (this.g.fighting) { if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); this.fight(); } }
      else if ((e.key === 'Enter' || e.key === ' ') && !e.target.matches('button')) { e.preventDefault(); if (this.screen === 'card') this.nextCard(); else if (!this.screen) this.endTurn(); }
      else { const k = { r: 'research', d: 'yard', p: 'diplomacy', e: 'empire', h: 'help' }[e.key]; if (k) this.open({ screen: k }); }
    });
  }
  toast(text, bad) { for (const t of $('#toast').children) if (t.textContent === text) t.remove(); const d = document.createElement('div'); d.textContent = text; if (bad) { d.className = 'bad'; audio.play('ui_error', { gain: .5 }); } $('#toast').append(d); setTimeout(() => d.remove(), 3400); }
  async say(cmd) { const r = await core.send(cmd); if (!r.ok) this.toast(r.text, true); this.g.refresh(); return r; }

  // ---- menus -----------------------------------------------------------
  front() {
    this.mood(false);
    const m = $('#menu'); m.hidden = false; m.className = 'title'; const saved = store.get('rift.save');
    m.innerHTML = `<div class="front"><h1>Masters of the Rift</h1><p>Four races. One dead empire's throne. Settle the dark, out-think your rivals, and command the fleets that decide it.</p><div class="col">${saved ? '<button class="primary" data-do="resume">Continue</button>' : ''}<button class="${saved ? '' : 'primary'}" data-do="choose">New game</button>${this.rooms.address ? '<button data-do="friends">Play with friends</button>' : ''}<button data-do="loadFile">Load from a file</button><button data-do="open" data-screen="help">How to play</button></div><small class="mute">Version ${document.querySelector('meta[name=version]').content} · © 2026 Alex Uspenskiy. All rights reserved.</small></div>`;
    $('#hud').hidden = $('#panel').hidden = true;
  }
  choose() {
    const m = $('#menu'), s = this.setup, L = this.R.levels[s.level]; m.className = 'setup';
    const seg = (k, list) => `<div class="seg">${list.map(([v, t]) => `<button data-do="opt" data-k="${k}" data-v="${v}" class="${s[k] == v ? 'on' : ''}">${t}</button>`).join('')}</div>`;
    m.innerHTML = `<div class="in"><h2>Who will you lead?</h2><div class="races">${this.R.races.map((r, i) => `<button class="race ${s.race === i ? 'on' : ''}" style="--c:${r.color}" data-do="opt" data-k="race" data-v="${i}"><img src="${face(r)}" alt="${esc(r.leader)}"><div><h3>${r.name}</h3><span class="mute">${r.leader}, ${r.title}</span><ul>${r.traits.map(t => `<li>${t}</li>`).join('')}</ul></div></button>`).join('')}</div>
    <p style="max-width:75ch;font-size:16px">${this.R.races[s.race].lore}</p>
    <div class="opts"><div><span class="cap">Difficulty: ${L.text}</span>${seg('level', this.R.levels.map((l, i) => [i, l.name]))}</div><div><span class="cap">Galaxy</span>${seg('stars', [[24, 'Small'], [36, 'Medium'], [50, 'Large']])}</div><div><span class="cap">Rivals</span>${seg('rivals', [[1, '1'], [2, '2'], [3, '3']])}</div><div><span class="cap">Seed (optional)</span><input type="number" id="seed" min="1" placeholder="Random"></div><div class="row"><button data-do="front">Back</button><button class="primary" data-do="begin">Begin</button></div></div></div>`;
  }
  friends() { this.rooms.door(); } makeRoom() { this.rooms.make(); } joinRoom() { this.rooms.join(); } backToRoom() { this.rooms.back(); } room(d) { this.rooms.tell(d); } leaveRoom() { this.rooms.leave(); this.front(); } copyCode(d, b) { this.rooms.copy(b); }
  opt(d) { const seed = $('#seed')?.value; this.setup[d.k] = +d.v; this.choose(); if (seed) $('#seed').value = seed; }
  begin() { const seed = +$('#seed').value || 1 + Math.floor(Math.random() * 1e9); this.g.start({ ...this.setup, seed: Math.floor(Math.abs(seed)) }); }
  resume() { if (!this.g.load(store.get('rift.save') || '')) this.toast('That save cannot be read.', true); }
  quit() { this.close(); this.g.toMenu(); }
  sound(d, b) { b.textContent = audio.toggle() ? 'Sound off' : 'Sound on'; }

  // ---- frame -----------------------------------------------------------
  draw() {
    const v = this.v; $('#menu').hidden = true; const me = v.empires[v.me], r = this.R.races[me.race]; document.documentElement.style.setProperty('--team', r.color); $('#hud').hidden = this.g.fighting; if (this.g.fighting) { $('#panel').hidden = true; return; }
    const log = []; v.news.forEach((n, i) => { const q = log.find(x => x.n.title === n.title); if (q) q.k++; else log.push({ n, i, k: 1 }); }); const spare = v.output * v.tax / 100 + v.trade, noAim = v.fields.some(f => f.aim === SPACE && f.options.length > 1);
    $('#hud').innerHTML = `<div class="top"><div class="who"><span></span>${r.name}</div>
      <div class="stat"><b>${v.turn}</b><small>Turn</small></div><div class="stat"><b>${fmt(Math.floor(v.bank))} <span class="${spare < 0 ? 'bad' : 'good'}" style="font-size:12px">${spare >= 0 ? '+' : ''}${fmt(spare)}</span></b><small>Credits</small></div><div class="stat"><b>${fmt(v.output)}</b><small>Output</small></div><div class="stat"><b>${fmt(this.rp)}</b><small>Research</small></div><div class="stat"><b>${me.colonies}</b><small>Colonies</small></div><div class="stat" title="Share of output left after fleet upkeep, spies, security, tax and bureaucracy"><b>${Math.round(v.keep * 100)}%</b><small>Efficiency</small></div>
      <nav><button data-do="open" data-screen="empire">Empire</button><button data-do="open" data-screen="research">Research${noAim ? ' •' : ''}</button><button data-do="open" data-screen="yard">Ships</button><button data-do="open" data-screen="diplomacy">Diplomacy${v.proposals.length ? ` (${v.proposals.length})` : ''}</button><button data-do="open" data-screen="help">Help</button></nav></div>
      <div class="log">${log.slice(-9).map(q => `<button class="${q.n.kind}" data-do="readNews" data-i="${q.i}">${esc(q.n.title)}${q.k > 1 ? ` ×${q.k}` : ''}</button>`).join('')}</div>
      ${this.rooms.strip()}<div class="turn">${v.council ? '<button data-do="council">The Council is voting</button>' : ''}<button class="primary" data-do="endTurn" ${this.waits() ? 'disabled' : ''}>${this.waits() || 'End turn'}</button></div><section id="advisor" aria-label="Advisor" aria-live="polite"></section>`;
    this.notes = matters(v, this.R); this.g.galaxy.mark(this.notes); this.drawAdvisor(); this.drawPanel(); if (this.screen && this.screen !== 'card' && this.screen !== 'end') this.render();
  }
  // ---- the advisor: one matter at a time, worst first ----------------------
  /** Matters not waved away. A suggestion stays away for ten turns, a danger until the next turn. */
  open_() { const v = this.v; if (this.hush?.for !== v.stars[0].name + v.me || v.turn < this.hush.seen) this.hush = { for: v.stars[0].name + v.me, m: new Map() }; this.hush.seen = v.turn; const here = this.sel?.star; return this.notes.filter(n => !(this.hush.m.get(n.id) > v.turn) && !(n.mark && n.star === here)); }
  drawAdvisor() {
    const el = $('#advisor'); if (!el) return; const list = this.open_(), n = list[this.at = Math.min(this.at || 0, Math.max(0, list.length - 1))]; el.className = n ? 'l' + n.level : 'calm';
    el.innerHTML = n ? `<span class="sign" aria-hidden="true">${['', 'i', '!', '!'][n.level]}</span><div class="say"><b>${esc(n.title)}</b><p>${esc(n.text)}</p></div><div class="acts">${n.act ? `<button class="on" data-do="advise">${esc(n.act.label)}</button>` : ''}${n.star != null ? `<button data-do="goto" data-i="${n.star}">Show me</button>` : ''}${list.length > 1 ? `<span class="pages"><button data-do="turnNote" data-d="-1" aria-label="Previous advice">‹</button><span class="num">${this.at + 1} / ${list.length}</span><button data-do="turnNote" data-d="1" aria-label="Next advice">›</button></span>` : ''}<button class="x" data-do="hushNote" aria-label="Dismiss this advice" title="Dismiss">×</button></div>` : `<p>${this.notes.some(q => q.level > 1) ? 'Nothing else needs you right now.' : 'All quiet. End the turn when you are ready.'}</p>`;
  }
  turnNote(d) { const n = this.open_().length; this.at = (this.at + +d.d + n) % n; this.drawAdvisor(); }
  hushNote() { const n = this.open_()[this.at]; if (n) this.hush.m.set(n.id, this.v.turn + (n.level === 1 ? 10 : 1)); this.drawAdvisor(); }
  advise() { const n = this.open_()[this.at]; if (n?.act) this.remedy(n.act); }
  /** Carry out a one-click remedy from the advisor or a planet's panel. */
  async remedy(a) {
    if (a.open) return this.open(a.open); if (a.council) return this.council(); if (a.settle != null) return this.settle({ i: a.settle });
    const list = a.order ? [a.order] : a.clean != null ? [{ Alloc: { star: a.clean, alloc: share(this.v.stars[a.clean].mine.alloc, 3, a.need) } }] : [{ Build: { star: a.yard, design: a.build } }, ...(this.v.stars[a.yard].mine.alloc[0] >= 25 ? [] : [{ Focus: { star: a.yard, focus: 4 } }])];
    for (const o of list) if (!(await this.say(o)).ok) return; audio.play('ui_confirm', { gain: .6 }); if (a.done) this.toast(a.done);
  }
  fix(d) { const n = this.notes.find(q => q.id === d.id); if (n?.act) this.remedy(n.act); }
  hurdle(d) { const h = hurdles(this.v, this.R, +d.i)[+d.k]; if (h?.act) this.remedy(h.act); }
  /** At a shared table: who we are waiting for, once our own part is done. */
  waits() { const v = this.v, w = core.table && v.waiting.filter(i => i !== v.me); return core.table && !v.waiting.includes(v.me) && v.phase !== 'Over' ? (w.length ? `Waiting for ${esc(this.rooms.names(w))}` : 'Resolving…') : ''; }
  endTurn() { if (this.screen || this.g.busy || this.waits()) return; $('.turn .primary')?.classList.add('busy'); this.mode = null; this.g.endTurn(); }
  readNews(d) { this.cards = [this.v.news[+d.i]]; this.nextCard(); }

  // ---- selection and side panel ----------------------------------------
  /** Walk on the selected world, step to our next one, or go back to the map. */
  land(d) { this.select({ star: +d.i }); this.g.land(+d.i); } lift() { this.g.lift(); }
  hop(d) { const L = this.v.stars.map((s, i) => i).filter(i => this.v.stars[i].mine), k = L.indexOf(this.g.ground.star); if (L.length) this.land({ i: L[(k + +d.d + L.length) % L.length] }); }
  deselect() { if (this.g.ground.active) this.g.lift(); this.sel = null; this.mode = null; this.g.galaxy.sel = null; this.drawPanel(); }
  async pick(p, btn) {
    const v = this.v; if (this.screen) return;
    if (!p) { if (!btn) this.deselect(); return; }
    if (p.star != null && this.mode?.kind === 'troops') { const m = this.mode; this.mode = null; const r = await this.say({ Troops: { from: m.from, to: p.star, n: m.n } }); if (r.ok) { this.toast(`${m.n} million troops are on their way to ${v.stars[p.star].name}.`); audio.play('warp', { gain: .4 }); } return; }
    const f = this.sel?.fleet != null && v.fleets.find(q => q.id === this.sel.fleet && q.owner === v.me && q.at !== SPACE);
    if (p.star != null && f && (f.at !== p.star || f.dest !== SPACE)) {
      if (!this.split.some(n => n)) return this.toast('Choose at least one ship to send.', true);
      const r = await this.say({ Move: { fleet: f.id, ships: this.split, dest: p.star } }); if (r.ok) { audio.play('ui_confirm', { gain: .5 }); this.sel = null; this.g.galaxy.sel = null; this.drawPanel(); } return;
    }
    if (p.fleet != null) return this.pickFleet(p.fleet); this.select({ star: p.star });
  }
  pickFleet(id) { const f = this.v.fleets.find(q => q.id === id); if (!f) return; this.split = f.ships.slice(); this.select({ fleet: id }); }
  select(s) { if (this.g.ground.active && s.star !== this.g.ground.star) this.g.lift(); this.sel = s; this.g.galaxy.sel = s; audio.play('ui_open', { gain: .3 }); this.drawPanel(); }
  drawPanel() {
    this.drawAdvisor();
    const p = $('#panel'), v = this.v; p.hidden = !this.sel || this.g.fighting; if (p.hidden) return; const top = p.scrollTop;
    const canvas = this.viewer(); let html, show;
    if (this.sel.fleet != null) { const f = v.fleets.find(q => q.id === this.sel.fleet); if (!f) return this.deselect(); html = this.fleetHtml(f); let hull = 0; f.ships.forEach((n, k) => { if (n) hull = Math.max(hull, f.owner === v.me ? v.designs[k].hull : k); }); show = { ship: `${this.R.races[v.empires[f.owner].race].id}_${['small', 'medium', 'large', 'huge'][hull]}`, team: this.color(f.owner) }; }
    else { const s = v.stars[this.sel.star]; html = this.starHtml(s, this.sel.star); show = { planet: s, i: this.sel.star }; }
    p.innerHTML = html; p.prepend(canvas); this.show = show; p.scrollTop = top; this.paintRanges(p);
  }
  paintRanges(p) { p.querySelectorAll('input[type=range]').forEach(r => r.style.setProperty('--p', (r.value - r.min) / (r.max - r.min || 1) * 100 + '%')); }
  starHtml(s, i) {
    const v = this.v, b = this.R.biomes[s.biome], own = s.owner !== NONE, x = '<button class="close" data-do="deselect" aria-label="Close">×</button>';
    const orbit = v.fleets.filter(f => f.at === i), dock = orbit.length ? `<div class="row">${orbit.map(f => `<button data-do="fleet" data-id="${f.id}" style="border-left:3px solid ${this.color(f.owner)}">Fleet of ${f.ships.reduce((a, n) => a + n, 0)}${f.dest !== SPACE ? ' (leaving)' : ''}</button>`).join('')}</div>` : '';
    if (!s.known) return `<header><div><h2>${own || s.throne ? esc(s.name) : 'Uncharted star'}</h2><span class="mute">${own ? `Held by ${esc(v.empires[s.owner].name)}` : s.throne ? 'The Throneworld of the Architects' : 'Send a ship to survey it.'}</span></div>${x}</header>${dock}<p class="hint">${s.reach.toFixed(1)} parsecs from our nearest world. Range is ${v.fuel}.</p>`;
    const tags = [s.rich > 1 && `Rich ×${s.rich.toFixed(1)}`, s.rich < 1 && 'Mineral poor', s.relic > 1 && `Architect ruins: research ×${s.relic}`, s.throne && 'Throneworld', s.guard && ['', 'The Warden stands guard', 'Corsair den', 'Leviathan nest'][s.guard], !s.mine && b.hostile > 0 && b.hostile < 9 && (v.lv[12] >= b.hostile ? 'Hostile, but we can live here' : 'Hostile: we cannot live here yet')].filter(Boolean);
    let h = `<header><div><h2>${esc(s.name)}</h2><span class="mute">${s.throne ? 'Architect megacity' : b.name}${s.size ? `, room for ${Math.round(s.mine ? s.mine.max_pop : s.size)} million` : ''}</span></div>${x}</header>${tags.length ? `<div class="tags">${tags.map(t => `<span>${t}</span>`).join('')}</div>` : ''}`;
    const down = this.g.ground.star === i, homes = v.stars.filter(q => q.mine).length; if (s.biome < 10 || s.throne) h += down ? `<div class="row"><button class="on grow" data-do="lift">Back to the map</button>${s.mine && homes > 1 ? '<button data-do="hop" data-d="-1" aria-label="Previous colony">‹</button><button data-do="hop" data-d="1" aria-label="Next colony">›</button>' : ''}</div>` : `<div class="row"><button class="grow" data-do="land" data-i="${i}">View the surface</button></div>`;
    if (!s.mine) {
      if (own) { const e = v.empires[s.owner], war = e.treaty === 'War'; h += `<dl class="kv"><dt>Held by</dt><dd style="color:${this.color(s.owner)}">${esc(e.name)}</dd>${s.live ? `<dt>Population</dt><dd>${fmt(s.pop)} million</dd><dt>Factories</dt><dd>${fmt(s.fac)}</dd><dt>Missile bases</dt><dd>${Math.floor(s.bases)}</dd><dt>Planetary shield</dt><dd>${s.pshield}</dd>` : '<dt>Status</dt><dd>Beyond our scanners</dd>'}</dl>${dock}`; if (war && orbit.some(f => f.owner === v.me && f.armed)) h += `<button class="danger" data-do="bombard" data-i="${i}">Bombard</button>`; h += `<p class="hint">${war ? 'Win the sky above it, then send troops from one of our worlds.' : 'We are not at war with them.'}</p>`; }
      else { const ark = orbit.some(f => f.owner === v.me && f.dest === SPACE && f.ships.some((n, k) => n && v.designs[k].special === 'Colony')); h += dock; h += ark && s.can_settle ? `<button class="primary" data-do="settle" data-i="${i}">Found a colony</button>` : `<p class="hint">${!s.size ? 'Nothing here can hold a colony.' : s.can_settle ? (s.reach <= v.fuel ? 'A colony ship could settle here.' : '') : ''}</p>`; const L = ark && s.can_settle ? [] : hurdles(v, this.R, i); if (L.length) h += `<span class="cap">To colonise it</span><ul class="needs">${L.map((q, k) => `<li class="${q.ok ? 'ok' : ''}"><span aria-hidden="true">${q.ok ? '✓' : '✗'}</span><div>${q.text}${q.act ? ` <button data-do="hurdle" data-i="${i}" data-k="${k}">${q.act.label}</button>` : ''}${q.who != null ? ` <button data-do="open" data-screen="diplomacy" data-arg="${q.who}">Talk to them</button>` : ''}</div></li>`).join('')}</ul>`; }
      return h;
    }
    const m = s.mine, d = v.designs[m.build], spend = k => m.net * m.alloc[k] / 100, fc = 10 - v.lv[4];
    const note = [m.alloc[0] ? `${m.rate >= 1 ? m.rate.toFixed(1) + ' per turn' : m.rate > 0 ? `${Math.ceil((1 - Math.min(m.done / d.cost, 1)) / m.rate)} turns` : ''} · ${esc(d.name)}` : 'Yard idle', m.alloc[1] ? `+${(spend(1) * s.rich / 55).toFixed(2)} bases a turn` : `${Math.floor(s.bases)} ${Math.floor(s.bases) === 1 ? 'base' : 'bases'}`, m.alloc[2] ? (m.max_fac - s.fac < .5 ? 'At the limit; surplus becomes credits' : `+${Math.min(spend(2) * s.rich / fc, m.max_fac - s.fac).toFixed(1)} factories`) : 'No construction', spend(3) + .3 < m.clean ? `<span class="bad">Polluting: needs ${Math.ceil(m.clean / m.net * 100)}%</span>` : 'Clean, growing', `${fmt(m.research)} research`];
    h += this.notes.filter(n => n.star === i && n.level > 1 && n.mark).map(n => `<div class="alarm l${n.level}"><b>${esc(n.title)}</b><p>${esc(n.text)}</p>${n.act ? `<button data-do="fix" data-id="${n.id}">${esc(n.act.label)}</button>` : ''}</div>`).join('');
    h += `<dl class="kv"><dt>Population</dt><dd>${fmt(s.pop)} / ${Math.round(m.max_pop)}</dd><dt>Factories</dt><dd>${fmt(s.fac)} / ${Math.round(m.max_fac)}</dd><dt>Output after upkeep</dt><dd>${fmt(m.net)}</dd><dt>Missile bases, shield</dt><dd>${Math.floor(s.bases)}, ${s.pshield}</dd>${m.plague ? `<dt class="bad">Plague</dt><dd class="bad">${m.plague} turns</dd>` : ''}</dl>`;
    h += `<span class="cap">Governor policy</span><div class="seg">${POLICY.map(([k, t]) => `<button data-do="policy" data-i="${i}" data-k="${k}" class="${m.focus === k ? 'on' : ''}">${t}</button>`).join('')}</div>`;
    h += CH.map((c, k) => `<div class="slide" style="--sc:${CC[k]}"><label for="s${k}">${c}</label><input id="s${k}" type="range" min="0" max="100" value="${m.alloc[k]}" data-in="spend" data-i="${i}" data-k="${k}"><output>${m.alloc[k]}%</output><small>${note[k]}</small></div>`).join('');
    h += `<div class="row"><select class="grow" data-in="build" data-i="${i}" aria-label="Ship to build">${v.designs.map((q, k) => q.active ? `<option value="${k}" ${k === m.build ? 'selected' : ''}>${esc(q.name)} (${fmt(q.cost)})</option>` : '').join('')}</select><button data-do="rush" data-i="${i}" ${v.bank < 1 ? 'disabled' : ''} title="Two credits buy one point of ship progress">Rush</button></div><div class="bar"><i style="width:${Math.min(100, m.done / d.cost * 100)}%"></i></div>${dock}`;
    const max = Math.floor(s.pop * .5); if (max >= 1) h += this.mode?.kind === 'troops' ? `<div class="slide" style="margin-top:12px"><label>Troops</label><input type="range" min="1" max="${max}" value="${Math.min(this.mode.n, max)}" data-in="troops"><output>${Math.min(this.mode.n, max)}</output><small>Now click the world to land on.</small></div><button data-do="cancelMode">Cancel</button>` : `<div class="row"><button data-do="muster" data-i="${i}" data-n="${Math.max(1, Math.floor(s.pop * .3))}">Send colonists or troops</button></div>`;
    return h;
  }
  fleetHtml(f) {
    const v = this.v, mine = f.owner === v.me, e = v.empires[f.owner], at = f.at !== SPACE ? v.stars[f.at] : null, x = '<button class="close" data-do="deselect" aria-label="Close">×</button>';
    let h = `<header><div><h2>${mine ? 'Our fleet' : esc(e.name) + ' fleet'}</h2><span class="mute">${f.dest !== SPACE ? `${at ? 'Leaving for' : 'Bound for'} ${mine || v.stars[f.dest].known ? esc(v.stars[f.dest].name) : 'an unknown star'}, ${f.eta} turn${f.eta > 1 ? 's' : ''}` : `In orbit at ${esc(at.name)}`}</span></div>${x}</header>`;
    if (!mine) return h + `<dl class="kv">${f.ships.map((n, k) => n ? `<dt>${this.R.hulls[k].name}</dt><dd>${n}</dd>` : '').join('')}<dt>Combat strength</dt><dd>${fmt(f.power)}</dd></dl>`;
    h += f.ships.map((n, k) => n ? `<div class="step"><span>${esc(v.designs[k].name)}${this.crew(f.xp[k])}</span><button data-do="step" data-k="${k}" data-d="-1">−</button><span class="num">${this.split[k] ?? 0} / ${n}</span><button data-do="step" data-k="${k}" data-d="1">+</button></div>` : '').join('');
    h += `<dl class="kv"><dt>Combat strength</dt><dd>${fmt(f.power)}</dd><dt>Speed</dt><dd>Warp ${f.warp}</dd></dl>`;
    if (at) { h += `<div class="seg"><button data-do="stepAll" data-n="1">All</button><button data-do="stepAll" data-n="0">None</button>${f.dest !== SPACE ? '<button data-do="recall">Cancel the order</button>' : ''}</div>`; const ark = f.dest === SPACE && f.ships.some((n, k) => n && v.designs[k].special === 'Colony'); if (ark && at.can_settle) h += `<button class="primary" data-do="settle" data-i="${f.at}">Found a colony</button>`; if (at.owner !== NONE && v.empires[at.owner].treaty === 'War' && f.armed) h += `<button class="danger" data-do="bombard" data-i="${f.at}">Bombard ${esc(at.name)}</button>`; h += '<p class="hint">Click a star inside the dashed line to send the chosen ships.</p>'; }
    return h;
  }
  /** Crew rank next to a ship's name, with progress in the tooltip. */
  crew(xp = 0) { const r = xp >= 80 ? 3 : xp >= 45 ? 2 : xp >= 20 ? 1 : 0, next = [20, 45, 80][r]; return `<small class="rank" title="${RANKS[r]} crew, experience ${Math.floor(xp)}${next ? ` of ${next} for ${RANKS[r + 1].toLowerCase()}` : ''}. Hard battles train crews; new ships dilute them.">${r ? ` ${'★'.repeat(r)} ${RANKS[r]}` : ' Recruits'}</small>`; }
  fleet(d) { this.pickFleet(+d.id); } recall() { const f = this.v.fleets.find(q => q.id === this.sel.fleet); this.say({ Move: { fleet: f.id, ships: f.ships, dest: f.at } }); }
  step(d) { const f = this.v.fleets.find(q => q.id === this.sel.fleet), k = +d.k; const big = f.ships[k] >= 20 ? 5 : 1; this.split[k] = Math.max(0, Math.min(f.ships[k], (this.split[k] || 0) + d.d * big)); this.drawPanel(); }
  stepAll(d) { const f = this.v.fleets.find(q => q.id === this.sel.fleet); this.split = f.ships.map(n => +d.n ? n : 0); this.drawPanel(); }
  async settle(d) { if ((await this.say({ Settle: { star: +d.i } })).ok) { audio.play('colony_founded', { gain: .8 }); this.select({ star: +d.i }); const n = this.v.news.at(-1); if (n) { this.cards = [n]; this.nextCard(); } } }
  async bombard(d) { if ((await this.say({ Bombard: { star: +d.i } })).ok) { audio.play('explosion_big'); this.toast('Bombs away.'); } }
  policy(d) { this.say({ Focus: { star: +d.i, focus: +d.k } }); } build(d, b, done) { if (done) this.say({ Build: { star: +d.i, design: +b.value } }); }
  async rush(d) { const s = this.v.stars[+d.i], q = this.v.designs[s.mine.build], need = Math.max(0, q.cost - s.mine.done) * 2, n = Math.floor(Math.min(this.v.bank, Math.ceil(need))); if (n < 1) return this.toast('Nothing left to buy; it launches next turn.'); if ((await this.say({ Rush: { star: +d.i, credits: n } })).ok) audio.play('ui_confirm', { gain: .6 }); }
  muster(d) { this.mode = { kind: 'troops', from: +d.i, n: +d.n }; this.drawPanel(); } troops(d, b) { this.mode.n = +b.value; b.nextElementSibling.textContent = b.value; b.style.setProperty('--p', (b.value - 1) / (b.max - 1 || 1) * 100 + '%'); } cancelMode() { this.mode = null; this.drawPanel(); }
  spend(d, b, done) { const m = this.v.stars[+d.i].mine, a = share(m.alloc, +d.k, +b.value); a.forEach((n, k) => { const r = $('#s' + k); r.value = n; r.style.setProperty('--p', n + '%'); r.nextElementSibling.textContent = n + '%'; }); if (done) this.say({ Alloc: { star: +d.i, alloc: a } }); }

  // ---- 3D viewer shared by the panel and the designer --------------------
  viewer() { if (!this.cv) { this.cv = document.createElement('canvas'); this.cv.setAttribute('aria-hidden', 'true'); } return this.cv; }
  async view3d(R) { this.lite = 'loading'; const L = new Renderer(this.cv, { lite: true }); await L.loadTexture('hull', 'assets/tex/hull.png'); L.meshBusy = new Set(); this.lite = L; void R; }
  frame(t) {
    if (!this.show || !this.cv?.isConnected || !this.cv.clientWidth) return; if (!this.lite) { this.view3d(); return; } const L = this.lite; if (L === 'loading') return;
    L.resize(); L.begin(t); const s = this.show; L.sun = V.norm([-.6, .45, .7]); L.sunC = [1.3, 1.2, 1.1]; L.amb = [.24, .27, .36];
    if (s.planet) { const p = s.planet; if (!p.known || p.biome > 9) { L.camera([0, 0, 4], [0, 0, 0], .6); return L.end(); } const wide = this.cv.clientWidth / this.cv.clientHeight; L.camera([0, .5, 4.4], [wide > 1.6 ? .0 : 0, -.12, 0], .55); L.planet([0, 0, 0], .95, { kind: p.throne ? 10 : p.biome, seed: s.i, spin: t * .08, city: p.owner !== NONE ? Math.min(1.1, .35 + p.pop / 120) : 0, atm: [[.3, .55, 1], [.3, .6, 1], [.4, .8, .6], [.9, .6, .4], [1, .7, .4], [.4, .4, .4], [.6, .8, 1], [1, .35, .12], [.6, .9, .2], [.7, .3, 1]][p.biome], air: p.biome === 5 ? .15 : .9 }); }
    else if (s.ship) { const m = L.mesh[s.ship]; if (!m) { if (!L.meshBusy.has(s.ship)) { L.meshBusy.add(s.ship); L.loadMesh(s.ship, `assets/models/${s.ship}.mrm`); } } else { L.camera([0, 1.0, 3.1], [0, -.05, 0], .6); L.ship(s.ship, M.trs([0, 0, 0], t * .35, 0, .06, 1.05 / m.radius), { team: hex(s.team), det: .8 / m.radius * 1.4, glow: .5 }); } }
    L.end();
  }

  // ---- big screens -------------------------------------------------------
  open(d) { this.screen = d.screen; this.arg = d.arg; if (d.screen === 'yard') { if (!this.v.designs[this.slot]?.name || this.v.designs[this.slot].prize) this.slot = 0; this.draft = clone(this.v.designs[this.slot]); this.price(); } audio.play('ui_open', { gain: .4 }); this.render(); }
  /** Uneasy music while we face another race, the galaxy's own otherwise. */
  mood(facing) { if (!this.g.fighting) audio.ambience(facing ? 'contact' : 'galaxy'); }
  close() { this.mood(false); this.screen = null; $('#modal').hidden = true; $('#modal').innerHTML = ''; this.cards = []; if (this.v && this.sel) this.drawPanel(); }
  render() { this.mood(this.screen === 'diplomacy'); const m = $('#modal'), old = m.querySelector('.sheet')?.scrollTop || 0; m.hidden = false; m.style.zIndex = $('#menu').hidden ? '' : 6; m.innerHTML = `<div class="sheet"><button class="x" data-do="close" aria-label="Close">×</button>${this['scr_' + this.screen]()}</div>`; m.querySelector('.sheet').scrollTop = old; this.paintRanges(m); if (this.screen === 'yard') { $('#ship3d').replaceWith(this.viewer()); this.show = { ship: `${this.R.races[this.v.empires[this.v.me].race].id}_${['small', 'medium', 'large', 'huge'][this.draft.hull]}`, team: this.color(this.v.me) }; } }
  scr_help() {
    return `<h2>How to play</h2><div class="split"><div><h3>Grow</h3><p>Select a world and press <b>View the surface</b> to see what has been built there. Every colony turns population and factories into output, and five sliders decide where it goes. Leave them to a governor policy, or drag them yourself. Keep ecology high enough to stay clean.</p><br><h3>Expand</h3><p>Your home yard starts on a colony ship. Send your scout and your first ark to nearby stars: green ◆ marks worlds you can settle now. Range grows with propulsion research and with each new colony.</p><br><h3>Research</h3><p>Each race can only discover part of the tree. The rest must be traded for, stolen or captured, so your neighbours matter.</p><br><h3>The advisor</h3><p>The bar at the bottom shows what needs you most, with a button that fixes it. Worlds in trouble are marked on the map.</p></div><div><h3>Fight</h3><p>Design ships, gather them, and send them at a star. Give each squadron a stance before every round, and click an enemy to focus fire. Flanking ships strike from behind, where shields are half as strong. Interceptor rockets shoot down missiles by themselves. Break the missile bases, then land troops from your own worlds.</p><br><h3>Board</h3><p>Any ground combat technology opens tractor beams. Ships with the Board stance disable enemies instead of destroying them, then send marines across. Win the battle and the ship is yours. A more advanced one may teach us its technology.</p><br><h3>Crews</h3><p>Hard battles train crews from recruits to elite: better aim, harder to hit, stronger boarders. New ships joining a fleet dilute its experience.</p><br><h3>Win</h3><p>Destroy every rival, or be elected Emperor by the Council, which first meets around turn 100. Winning needs two thirds of all votes, falling to a bare majority after turn 150. If a rival is elected you may refuse, and fight everyone.</p><br><h3>Keys</h3><p>Drag to move, right-drag to turn, wheel to zoom. Enter ends the turn. R research, D ships, P diplomacy, E empire, Esc closes.</p></div></div>${this.v ? '<div class="row"><button data-do="sound">' + (audio.muted ? 'Sound off' : 'Sound on') + '</button><button data-do="saveFile">Save to a file</button><button data-do="loadFile">Load from a file</button><button data-do="quit">Main menu</button></div>' : ''}`;
  }
  saveFile() { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([core.save()], { type: 'application/json' })); a.download = `rift-turn-${this.v.turn}.json`; a.click(); }
  /** Pick a save file and play it. Asks first when it would replace a game. */
  loadFile() {
    const f = document.createElement('input'); f.type = 'file'; f.accept = '.json,application/json';
    f.addEventListener('change', async () => {
      const file = f.files[0]; if (!file) return; if (file.size > 2e7) return this.toast('That is not a Masters of the Rift save.', true);
      const text = await file.text(); let turn; try { turn = JSON.parse(text).turn; } catch { /* Not JSON. */ }
      if (!(turn >= 1)) return this.toast('That is not a Masters of the Rift save.', true);
      if ((this.v || store.get('rift.save')) && !await this.ask('Load this save?', `It opens at turn ${turn} and replaces the game you have now.`, 'Load save')) return;
      this.toast(this.g.load(text) ? `Loaded turn ${this.v.turn}.` : 'That save is damaged and cannot be read.', !this.v || this.v.turn !== turn);
    });
    f.click();
  }
  scr_research() {
    const v = this.v, T = this.R.techs, sum = v.fields.reduce((a, f) => a + f.share, 0) || 1;
    return `<h2>Research <span class="mute" style="font-size:18px">${fmt(this.rp)} points a turn</span></h2><div class="fields">${v.fields.map((f, i) => { const rate = this.rp * f.share / sum, aim = f.aim !== SPACE ? T[f.aim] : null; return `<div class="field"><header><h3>${FIELDS[i]}</h3><span class="mute num">${fmt(rate)}</span></header><input type="range" min="0" max="60" value="${Math.min(f.share, 60)}" data-in="field" data-k="${i}" aria-label="${FIELDS[i]} share">${aim ? `<div class="bar"><i style="width:${Math.min(100, f.points / f.price * 100)}%"></i></div><small class="mute">${fmt(f.points)} of ${fmt(f.price)}${rate > 0 ? `, ${Math.max(1, Math.ceil((f.price - f.points) / rate))} turns` : ''}</small>` : f.options.length ? '<small class="brass">Choose a project</small>' : '<small class="mute">Nothing left to discover here</small>'}${f.options.map((o, n) => `<button class="opt ${o === f.aim ? 'on' : ''}" data-do="aim" data-f="${i}" data-t="${o}">${T[o].name} <span class="num" style="float:right">${fmt(f.prices[n])}</span><small>${T[o].text}</small></button>`).join('')}</div>`; }).join('')}</div><h3 style="margin-top:18px">Known technology</h3><div class="known">${T.map((t, i) => v.known[i] ? `<div title="${t.text}">${t.name}</div>` : '').join('') || 'None yet'}</div>`;
  }
  aim(d) { this.say({ Aim: { field: +d.f, tech: +d.t } }); } field(d, b, done) { b.style.setProperty('--p', b.value / .6 + '%'); if (done) { const f = this.v.fields.map(x => x.share); f[+d.k] = +b.value; this.say({ Fields: { focus: f } }); } }
  scr_empire() {
    const v = this.v, rows = v.stars.map((s, i) => [s, i]).filter(([s]) => s.mine).sort((a, b) => b[0].mine.gross - a[0].mine.gross), known = v.empires.map((e, i) => [e, i]).filter(([e]) => e.met && e.history.length > 1), top = Math.max(10, ...known.flatMap(([e]) => e.history)), n = Math.max(2, ...known.map(([e]) => e.history.length));
    return `<h2>${esc(v.empires[v.me].name)}</h2><div class="split wide"><div><table><tr><th>Colony</th><th>Population</th><th>Factories</th><th>Output</th><th>Bases</th><th>Policy</th><th>Building</th></tr>${rows.map(([s, i]) => `<tr class="go" data-do="goto" data-i="${i}"><td>${esc(s.name)}</td><td>${fmt(s.pop)}/${Math.round(s.mine.max_pop)}</td><td>${fmt(s.fac)}</td><td>${fmt(s.mine.net)}</td><td>${Math.floor(s.bases)}</td><td>${POLICY.find(p => p[0] === s.mine.focus)?.[1] || 'Manual'}</td><td>${s.mine.alloc[0] ? esc(v.designs[s.mine.build].name) : '–'}</td></tr>`).join('')}</table></div>
    <div><h3>Power</h3><svg viewBox="0 0 400 170" style="width:100%" role="img" aria-label="Score of each known empire over time">${known.map(([e, i]) => `<polyline fill="none" stroke="${this.color(i)}" stroke-width="2.2" points="${e.history.map((h, k) => `${(k / (n - 1) * 396 + 2).toFixed(1)},${(166 - h / top * 160).toFixed(1)}`).join(' ')}"/>`).join('')}</svg><div class="tags">${known.map(([e, i]) => `<span style="border-color:${this.color(i)}">${esc(e.name)} ${e.alive ? fmt(e.score) : 'gone'}</span>`).join('')}</div>
    <h3 style="margin-top:14px">Budget</h3><div class="slide"><label>Tax</label><input type="range" min="0" max="20" value="${v.tax}" data-in="budget" data-k="tax"><output>${v.tax}%</output><small>Turns output into credits for rush orders and gifts</small></div><div class="slide"><label>Security</label><input type="range" min="0" max="20" value="${v.security}" data-in="budget" data-k="security"><output>${v.security}%</output><small>Stops foreign spies</small></div>
    <dl class="kv"><dt>Fleet and base upkeep</dt><dd>${fmt(v.upkeep)}</dd><dt>Trade income</dt><dd>${fmt(v.trade)}</dd><dt>Efficiency</dt><dd>${Math.round(v.keep * 100)}%</dd></dl></div></div>`;
  }
  goto(d) { this.close(); this.g.lift(); this.g.galaxy.focus(+d.i); this.select({ star: +d.i }); }
  budget(d, b, done) { b.nextElementSibling.textContent = b.value + '%'; b.style.setProperty('--p', b.value * 5 + '%'); if (done) this.say({ Budget: { tax: this.v.tax, security: this.v.security, [d.k]: +b.value } }); }

  // ---- ship designer -----------------------------------------------------
  price() { const d = clone(this.draft); d.weapons = d.weapons.filter(w => w.n > 0); this.quote = core.draft({ design: d }); }
  scr_yard() {
    const v = this.v, d = this.draft, q = this.quote.design, W = this.R.weapons, know = v.arms, own = v.designs.map((x, k) => [x, k]).filter(([x]) => !x.prize && (x.name || x.active)), prizes = v.designs.map((x, k) => [x, k]).filter(([x, k]) => x.prize && v.counts[k]), blank = v.designs.findIndex(x => !x.name && !x.active && !x.prize), next = blank >= 0 ? blank : v.designs.length < 6 ? v.designs.length : -1, fresh = this.slot >= v.designs.length || this.slot === blank, over = q.used > q.space + .01;
    const pick = (k, label, max, min = 0) => `<div class="step"><span>${label}</span><button data-do="part" data-k="${k}" data-d="-1" ${d[k] <= min ? 'disabled' : ''}>−</button><span class="num">${d[k]} / ${max}</span><button data-do="part" data-k="${k}" data-d="1" ${d[k] >= max ? 'disabled' : ''}>+</button></div>`;
    const mounts = [0, 1, 2, 3].map(i => d.weapons[i] || { w: 0, n: 0 });
    return `<h2>Ship designs</h2><div class="yard"><div>${own.map(([x, k]) => `<button class="slot ${k === this.slot ? 'on' : ''}" data-do="pickSlot" data-k="${k}">${esc(x.name)}${x.active ? '' : ' (retired)'}<small>${this.R.hulls[x.hull].name}, ${v.counts[k]} in service</small></button>`).join('')}${next >= 0 ? `<button class="slot ${this.slot === next ? 'on' : ''}" data-do="pickSlot" data-k="${next}">New design<small>${6 - own.length} free</small></button>` : ''}${prizes.length ? `<span class="cap">Captured ships</span>${prizes.map(([x, k]) => `<div class="prize">${esc(x.name)}<small>${this.R.races[x.origin].name}, ${this.R.hulls[x.hull].name}, ${v.counts[k]} in service</small></div>`).join('')}<p class="hint">They fight for us, but our yards cannot build more.</p>` : ''}</div>
    <div><div id="ship3d"></div><div class="row"><input type="text" class="grow" maxlength="24" value="${esc(d.name)}" data-in="rename" aria-label="Design name" style="flex:1"></div><div class="seg">${this.R.hulls.map((h, k) => `<button data-do="hull" data-k="${k}" class="${d.hull === k ? 'on' : ''}">${h.name}</button>`).join('')}</div>
    <span class="cap">Design it for me</span><div class="seg">${['Warship', 'Missile', 'Bomber', v.arms[14] && 'Boarder', 'Colony', 'Scout'].filter(Boolean).map(r => `<button data-do="auto" data-r="${r}">${r}</button>`).join('')}</div>
    <table><tr><th>Weapon</th><th>Damage</th><th>Range</th><th>Count</th></tr>${mounts.map((m, i) => `<tr><td><select data-in="weapon" data-k="${i}" aria-label="Weapon ${i + 1}">${W.map((w, k) => know[k] ? `<option value="${k}" ${m.w === k ? 'selected' : ''}>${w.name}</option>` : '').join('')}</select></td><td>${W[m.w].kind === 'Guard' ? 'stops missiles' : W[m.w].kind === 'Tractor' ? 'boards ships' : W[m.w].lo === W[m.w].hi ? W[m.w].lo : W[m.w].lo + '–' + W[m.w].hi}</td><td>${W[m.w].kind === 'Bomb' ? 'orbit' : W[m.w].range}</td><td><button data-do="count" data-k="${i}" data-d="-1">−</button> <span class="num">${m.n}</span> <button data-do="count" data-k="${i}" data-d="1">+</button> <button data-do="count" data-k="${i}" data-d="99">Fill</button></td></tr>`).join('')}</table></div>
    <div>${pick('comp', 'Targeting', v.lv[0])}${pick('shield', 'Deflector', v.lv[8])}${pick('ecm', 'Decoys', v.lv[2])}${pick('armor', 'Armour', v.lv[5])}${pick('warp', 'Drive', v.lv[16], 1)}${pick('man', 'Manoeuvre', v.lv[17], 1)}
    <div class="row"><span class="grow">Module</span><select data-in="special">${[['None', 'None'], ['Colony', 'Colony landers'], ['Tanks', 'Reserve tanks (+3 range)']].map(([k, t]) => `<option value="${k}" ${d.special === k ? 'selected' : ''}>${t}</option>`).join('')}</select></div>
    <div class="bar" style="margin-top:12px"><i style="width:${Math.min(100, q.used / q.space * 100)}%;${over ? 'background:var(--bad)' : ''}"></i></div><dl class="kv"><dt>Space</dt><dd class="${over ? 'bad' : ''}">${Math.round(q.used)} / ${q.space}</dd><dt>Cost</dt><dd>${fmt(q.cost)}</dd><dt>Hull strength</dt><dd>${fmt(q.hp)}</dd><dt>Attack, dodge</dt><dd>${q.attack >= 0 ? '+' : ''}${q.attack}, ${q.dodge >= 0 ? '+' : ''}${q.dodge}</dd><dt>Firepower</dt><dd>${fmt(q.power)}</dd></dl>
    ${this.quote.fault ? `<p class="bad">${this.quote.fault}</p>` : ''}<button class="primary" data-do="lay" ${this.quote.fault ? 'disabled' : ''}>${fresh ? 'Add design' : 'Replace design'}</button>${this.slot < v.designs.length && v.counts[this.slot] ? `<p class="hint">Replacing it scraps the ${v.counts[this.slot]} in service.</p>` : ''}</div></div>`;
  }
  redraft() { this.price(); this.render(); }
  pickSlot(d) { this.slot = +d.k; this.draft = this.v.designs[this.slot]?.name ? clone(this.v.designs[this.slot]) : core.draft({ role: 'Warship', hull: 1 }).design; this.redraft(); }
  part(d) { this.draft[d.k] += +d.d; this.redraft(); } hull(d) { this.draft.hull = +d.k; this.redraft(); } rename(d, b) { this.draft.name = b.value; }
  auto(d) { this.draft = core.draft({ role: d.r, hull: this.draft.hull }).design; this.redraft(); } special(d, b, done) { if (done) { this.draft.special = b.value; this.redraft(); } }
  mount(k) { while (this.draft.weapons.length <= k) this.draft.weapons.push({ w: 0, n: 0 }); return this.draft.weapons[k]; }
  weapon(d, b, done) { if (done) { const m = this.mount(+d.k); m.w = +b.value; if (!m.n) m.n = 1; this.redraft(); } }
  count(d) { const m = this.mount(+d.k); if (d.d === '99') { m.n = 0; this.price(); const free = this.quote.design.space - this.quote.design.used; m.n = 1; this.price(); const each = free - (this.quote.design.space - this.quote.design.used); m.n = Math.max(0, Math.min(999, Math.floor(free / each + 1e-6))); } else { const big = m.n >= 20 ? 5 : 1; m.n = Math.max(0, Math.min(999, m.n + d.d * big)); } this.redraft(); }
  async lay() { const d = clone(this.draft); d.weapons = d.weapons.filter(w => w.n > 0); if ((await this.say({ Lay: { slot: this.slot, design: d } })).ok) { audio.play('ui_confirm'); this.draft = clone(this.v.designs[this.slot]); this.redraft(); } }

  // ---- diplomacy ---------------------------------------------------------
  scr_diplomacy() {
    const v = this.v, met = v.empires.map((e, i) => [e, i]).filter(([e, i]) => i !== v.me && e.met); if (!met.length) return '<h2>Diplomacy</h2><p>We have met no one yet. Explore, and expand toward the dark between the stars.</p>';
    let i = this.arg != null ? +this.arg : met[0][1]; if (!v.empires[i]?.met) i = met[0][1]; this.arg = i; const e = v.empires[i], r = this.R.races[e.race], T = this.R.techs, war = e.treaty === 'War', b = (t, o, on = true, c = '') => `<button class="${c}" data-do="deal" data-o='${JSON.stringify(o)}' ${on && e.alive ? '' : 'disabled'}>${t}</button>`;
    const asks = v.proposals.filter(p => p.from === i), gift = Math.max(10, Math.round(Math.min(v.bank, v.output * .5) / 10) * 10);
    return `<h2>Diplomacy</h2><div class="people">${met.map(([x, k]) => `<button style="--c:${this.color(k)}" class="${k === i ? 'on' : ''}" data-do="open" data-screen="diplomacy" data-arg="${k}"><img src="${face(this.R.races[x.race])}" alt=""><span>${esc(x.name)}<br><small>${x.alive ? TREATY[x.treaty] : 'Destroyed'}</small></span></button>`).join('')}</div>
    <div class="duo" style="--c:${this.color(i)}"><div><img class="face" src="${face(r)}" alt="${esc(r.leader)}"></div><div><h2>${r.leader}</h2><span class="mute">${r.title}. ${e.persona}, ${e.goal.toLowerCase()}.</span><blockquote>${esc(this.talk[i] || this.greet(e))}</blockquote>
    ${asks.map(p => `<div class="row" style="border:1px solid var(--brass);padding:9px 12px"><span class="grow">${esc(p.text)}</span><button class="on" data-do="reply" data-id="${p.id}" data-y="1">Accept</button><button data-do="reply" data-id="${p.id}" data-y="">Refuse</button></div>`).join('')}
    <span class="cap">${MOOD(e.mood)} (${e.mood})</span><div class="mood"><i style="left:${(e.mood + 100) / 2}%"></i></div>
    <div class="split"><div><dl class="kv"><dt>Relations</dt><dd>${TREATY[e.treaty]}</dd><dt>Strength against ours</dt><dd class="${e.might > 1.2 ? 'bad' : 'good'}">${e.might.toFixed(1)}×</dd><dt>Colonies</dt><dd>${e.colonies}</dd><dt>Trade treaty</dt><dd>${e.trade ? fmt(e.trade) + ' a turn' : 'None'}</dd><dt>At war with</dt><dd>${e.at_war_with.filter(q => v.empires[q].met).map(q => esc(v.empires[q].name)).join(', ') || 'No one'}</dd></dl></div>
    <div><span class="cap">Agents: share of our output</span><div class="slide"><label>Spies</label><input type="range" min="0" max="10" value="${e.spies}" data-in="spy" data-i="${i}"><output>${e.spies}%</output></div><div class="seg">${['Hide', 'Steal technology', 'Sabotage'].map((t, k) => `<button data-do="mission" data-i="${i}" data-k="${k}" class="${e.mission === k ? 'on' : ''}">${t}</button>`).join('')}</div></div></div>
    <div class="row">${war ? b('Offer peace', 'Peace') : b('Open trade', 'Trade', !e.trade) + b('Non-aggression pact', 'Pact', e.treaty === 'Peace') + b('Alliance', 'Alliance', e.treaty !== 'Alliance')}${b(`Give ${gift} credits`, { Gift: { credits: gift } }, v.bank >= gift)}${b('Demand 100 credits', { Tribute: { credits: 100 } })}${war ? '' : b('Cancel treaties', 'Cancel', !!e.trade || e.treaty !== 'Peace') + b('Declare war', 'War', true, 'danger')}</div>
    ${!war && e.theirs.length && e.ours.length ? `<div class="row"><span>Swap our</span><select id="give">${e.ours.map(t => `<option value="${t}">${T[t].name} (${T[t].level})</option>`).join('')}</select><span>for their</span><select id="want">${e.theirs.map(t => `<option value="${t}">${T[t].name} (${T[t].level})</option>`).join('')}</select><button data-do="swap" data-i="${i}">Propose</button></div>` : ''}</div></div>`;
  }
  greet(e) { return !e.alive ? '…' : e.treaty === 'War' ? 'Speak quickly. My gunners are not patient.' : e.treaty === 'Alliance' ? 'Friend. What do we face today?' : e.mood < -25 ? 'You again. State your business.' : e.mood > 25 ? 'It is always a pleasure. How may we help each other?' : 'We are listening.'; }
  /** Ask inside the game: browser pop-ups can be blocked when a site embeds us. Resolves true only on the confirm button. */
  ask(title, text, yes) {
    const d = document.createElement('dialog'); d.className = 'ask'; d.setAttribute('aria-labelledby', 'ask-title');
    d.innerHTML = `<form method="dialog"><h2 id="ask-title">${esc(title)}</h2><p>${esc(text)}</p><div class="row"><button value="no" autofocus>Cancel</button><button class="danger" value="yes">${esc(yes)}</button></div></form>`;
    document.body.append(d); d.showModal(); audio.play('ui_open', { gain: .4 });
    return new Promise(done => d.addEventListener('close', () => { d.remove(); done(d.returnValue === 'yes'); }));
  }
  async deal(d) {
    const o = JSON.parse(d.o), i = this.arg, e = this.v.empires[i];
    if (o === 'War') { const lose = [e.treaty !== 'Peace' && TREATY[e.treaty].toLowerCase(), e.trade && 'trade treaty'].filter(Boolean).join(' and '); if (!await this.ask(`Declare war on ${e.name}?`, lose ? `This ends our ${lose} with them.` : 'Their fleets will be free to attack our worlds.', 'Declare war')) return; }
    const r = await core.send({ Deal: { who: i, offer: o } }); if (!r.ok) this.toast(r.text, true); else { this.talk[i] = r.text.replace(/^(yes|no):/, ''); audio.play(o === 'War' ? 'alert_war' : r.text.startsWith('yes') ? 'ui_confirm' : 'ui_error', { gain: .6 }); } this.g.refresh(); }
  swap(d) { this.arg = +d.i; this.deal({ o: JSON.stringify({ Swap: { want: +$('#want').value, give: +$('#give').value } }) }); }
  reply(d) { this.say({ Answer: { id: +d.id, yes: !!d.y } }); } spy(d, b, done) { b.nextElementSibling.textContent = b.value + '%'; b.style.setProperty('--p', b.value * 10 + '%'); if (done) this.say({ Spy: { who: +d.i, pct: +b.value, mission: this.v.empires[+d.i].mission } }); } mission(d) { this.say({ Spy: { who: +d.i, pct: this.v.empires[+d.i].spies, mission: +d.k } }); }

  // ---- cards: news, council, endings ----------------------------------------
  announce(list) { this.cards = list; this.nextCard(); }
  card(html, art) { this.screen = 'card'; const m = $('#modal'); m.hidden = false; m.style.zIndex = ''; m.innerHTML = `<div class="sheet card ${art ? '' : 'bare'}">${art ? `<img src="${pic(art)}" alt="">` : ''}<div class="body">${html}</div></div>`; m.querySelector('.primary')?.focus(); }
  nextCard() {
    const n = this.cards.shift(); if (!n) { this.close(); return; } if (n.title === 'The Council convenes' && this.v.council) return this.council();
    const snd = { contact: 'fanfare_contact', war: 'alert_war', tech: 'research_done', colony: 'colony_founded', throne: 'fanfare_contact', event: 'ui_open', council: 'fanfare_contact' }[n.kind]; if (snd) audio.play(snd, { gain: .7 });
    this.mood(n.kind === 'contact');
    const f = n.kind === 'tech' ? this.v.fields.findIndex(q => this.R.techs[0] && q.aim === SPACE && q.options.length) : -1;
    this.card(`<h2>${esc(n.title)}</h2><p>${esc(n.text)}</p><div class="row"><button class="primary" data-do="nextCard">${this.cards.length ? 'Next' : 'Continue'}</button>${f >= 0 ? '<button data-do="open" data-screen="research">Choose the next project</button>' : ''}${n.star !== SPACE ? `<button data-do="goto" data-i="${n.star}">Show me</button>` : ''}${n.kind === 'contact' ? `<button data-do="open" data-screen="diplomacy" data-arg="${n.who}">Open a channel</button>` : ''}</div>`, n.art);
  }
  council() {
    const v = this.v, c = v.council; if (!c) return; const all = c.weight.reduce((a, b) => a + b, 0), who = i => `<button data-do="vote" data-i="${i}" class="${c.votes[v.me] === i ? 'on' : ''}" style="border-left:3px solid ${this.color(i)}">${esc(v.empires[i].name)} (${c.weight[i]} votes)</button>`;
    this.card(`<h2>Who shall be Emperor?</h2><p>${v.majority}% of ${all} votes wins the throne and ends the game. We hold ${c.weight[v.me]}. Votes are counted when you end the turn.</p><div class="row">${who(c.a)}${who(c.b)}<button data-do="vote" data-i="99" class="${c.votes[v.me] === 99 ? 'on' : ''}">Abstain</button></div><div class="row"><button class="primary" data-do="nextCard">Done</button></div>`, 'council');
  }
  async vote(d) { await this.say({ Vote: { who: +d.i } }); this.council(); }
  ending() {
    const v = this.v, won = v.winner === v.me, by = v.victory === 'council', w = v.empires[v.winner]; audio.play(won ? 'victory' : 'defeat'); 
    this.card(`<h2>${won ? (by ? 'Emperor of the Rift' : 'Master of the Rift') : by ? `${esc(w.name)} takes the throne` : 'Your race is gone'}</h2><p>${won ? (by ? 'The Council has bowed. Your banner flies over Aeon, and the long dark has a law again.' : 'No other flag remains. The galaxy is quiet, and it is yours.') : by ? 'The Council has chosen. You may kneel and be remembered kindly, or refuse and fight everyone.' : 'The last city has fallen silent. Others will write this history.'} Turn ${v.turn}, score ${fmt(v.empires[v.me].score)}.</p><div class="row"><button class="primary" data-do="quit">Main menu</button>${!won && by && !v.defied && !core.table ? '<button class="danger" data-do="defy">Defy the Emperor</button>' : ''}</div>`, won ? 'victory' : 'defeat'); this.screen = 'end';
  }
  async defy() { if ((await this.say({ Defy: { turn: this.v.turn } })).ok) { this.close(); audio.play('alert_war'); this.toast('The Final War has begun.'); } }

  // ---- battle command --------------------------------------------------------
  battleBar() {
    const b = this.g.battle.b, v = this.v, el = $('#command'); el.hidden = false; const busy = this.g.battle.busy, foe = b.sides.find(s => s !== v.me), side = b.sides.indexOf(v.me);
    const S = [['Engage', 'Engage', 'Close in and fire everything'], ['Flank', 'Flank', 'Circle behind them: better aim, and half their shield'], ['Evade', 'Evade', 'Weave: much harder to hit, but our own aim suffers'], ['Standoff', 'Stand off', 'Keep far away and use missiles'], ['Board', 'Board', 'Disable ships, hold them with tractor beams and send marines across'], ['Assault', 'Bomb', 'Head for the planet and bomb it'], ['Retreat', 'Retreat', 'Leave the battle']], can = (s, k) => k === 'Board' ? s.marines > 0 : k !== 'Assault' || (side === 0 && s.guns.some(g => this.R.weapons[g.w].kind === 'Bomb'));
    const units = b.stacks.map((s, i) => [s, i]).filter(([s]) => s.side === side && !s.planet);
    el.innerHTML = `<div class="bhead"><h2>${b.over ? (b.winner === side ? 'Victory' : 'Defeat') + ' at ' : 'Battle of '}${esc(v.stars[b.star].name)}</h2><span>${side === 0 ? 'We attack' : 'We defend against'} ${foe === NONE ? 'the guardians' : esc(v.empires[foe].name)}. Round ${b.round}</span></div>
    <div class="units">${units.map(([s, i]) => { const o = this.orders[i] || s; return `<div class="unit ${this.g.battle.sel === i ? 'on' : ''} ${!s.count || s.gone ? 'lost' : ''}" data-do="unit" data-i="${i}"><b>${esc(s.name)}</b> <span class="mute">${s.gone ? 'withdrew' : s.count ? '×' + s.count : 'lost'}${s.count && !s.gone ? `${s.rank ? `, ${RANKS[s.rank].toLowerCase()} crew` : ''}${s.marines ? `, ${s.marines} marines` : ''}` : ''}</span>${s.count && !s.gone ? `<div class="seg">${S.filter(([k]) => can(s, k)).map(([k, t, tip]) => `<button title="${tip}" data-do="stance" data-i="${i}" data-k="${k}" class="${o.stance === k ? 'on' : ''}">${t}</button>`).join('')}</div>` : ''}</div>`; }).join('') || '<span class="mute">Our missile bases fight on their own.</span>'}</div>
    <div class="row">${b.over ? `<button class="primary" data-do="fight" ${busy || this.waits() ? 'disabled' : ''}>${this.waits() || 'Continue'}</button>` : `<button data-do="speed">${this.g.battle.speed}× speed</button><button data-do="roll" class="${this.auto ? 'on' : ''}">Auto-fight</button><button data-do="skip">Skip to result</button><button class="danger" data-do="run">Retreat all</button><button class="primary" data-do="fight" ${busy || this.waits() ? 'disabled' : ''}>${this.waits() || 'Fight round'}</button>`}</div>`;
  }
  unit(d) { const i = +d.i, B = this.g.battle; B.sel = B.sel === i ? null : i; this.battleBar(); if (B.sel != null && !this.told) { this.told = 1; this.toast('Click an enemy to focus fire on it.'); } }
  stance(d) { const i = +d.i, s = this.g.battle.b.stacks[i], o = this.orders[i] || { stack: i, stance: s.stance, aim: s.aim }; o.stance = d.k; this.orders[i] = o; this.battleBar(); }
  battlePick(i) { const B = this.g.battle, me = this.v.me; if (i == null) { B.sel = null; return this.battleBar(); } const t = B.b.stacks[i]; if (t.owner === me && !t.planet) { B.sel = i; return this.battleBar(); } if (B.sel != null && t.owner !== me) { const s = B.b.stacks[B.sel], o = this.orders[B.sel] || { stack: B.sel, stance: s.stance, aim: s.aim }; o.aim = i; this.orders[B.sel] = o; B.stacks[B.sel].aim = i; audio.play('ui_confirm', { gain: .5 }); this.toast(`${s.name} will target ${t.name}.`); } }
  fight() { if (this.waits()) return; this.g.fightRound(Object.values(this.orders)); this.orders = {}; } speed() { const B = this.g.battle; B.speed = B.speed === 1 ? 2 : B.speed === 2 ? 4 : 1; this.battleBar(); } roll() { this.auto = !this.auto; this.battleBar(); if (this.auto && !this.g.battle.busy) this.fight(); }
  run() { const b = this.g.battle.b; b.stacks.forEach((s, i) => { if (s.owner === this.v.me && !s.planet && s.count && !s.gone) this.orders[i] = { stack: i, stance: 'Retreat', aim: SPACE }; }); this.battleBar(); if (!this.g.battle.busy) this.fight(); }
  skip() { this.g.skipBattle(); }
}
const clone = x => JSON.parse(JSON.stringify(x));
/** Set one share to `v` and scale the others so all still add to 100. Ecology (3) holds unless there is no room, so growth never pollutes by surprise. */
export function share(a, k, v) {
  if (k !== 3 && a[3]) { v = Math.min(v, 100 - a[3]); const b = a.slice(), eco = b[3]; b[3] = 0; const r = split(b, k, v, 100 - eco); r[3] = eco; return r; }
  return split(a, k, v, 100);
}
function split(a, k, v, total) {
  const rest = a.reduce((s, n, i) => i === k ? s : s + n, 0), left = total - v, out = a.map((n, i) => i === k ? v : rest ? Math.floor(n * left / rest) : 0);
  let lack = total - out.reduce((s, n) => s + n, 0); if (!rest) { out[k === 4 ? 2 : 4] += lack; return out; }
  for (let i = 0; lack > 0; i = (i + 1) % a.length) if (i !== k && a[i]) { out[i]++; lack--; } return out;
}
