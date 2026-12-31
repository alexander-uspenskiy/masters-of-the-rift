// One shared game: seats, bots, turns and the clock. Knows nothing about sockets or disks, so any host can run it.
import { createCore } from '../web/js/core.js';

const GRACE = 60_000, CLOCKS = [0, 120, 300, 900, 86400], NAME = s => String(s ?? '').replace(/[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202e]/g, '').trim().slice(0, 20) || 'Commander';
const open = () => ({ kind: 'open', name: '', token: '', here: false, left: 0 });

export class Room {
  /** `keep(text)` is called whenever the room is worth saving. */
  constructor(code, module, keep = () => {}) { this.code = code; this.module = module; this.keep = keep; this.seats = [open(), open(), open(), open()]; this.host = -1; this.level = 2; this.stars = 36; this.clock = 300; this.started = false; this.due = 0; this.lines = new Map(); this.core = null; this.sent = []; this.touched = Date.now(); }
  static async wake(text, module, keep) {
    const s = JSON.parse(text), room = new Room(s.code, module, keep); Object.assign(room, { seats: s.seats, host: s.host, level: s.level, stars: s.stars, clock: s.clock, started: s.started, due: s.due, touched: s.touched });
    for (const q of room.seats) if (q.kind === 'human') { q.here = false; q.left ||= Date.now(); }
    if (s.game) { await room.boot(); if (!room.core.restore(s.game)) throw new Error('unreadable room ' + s.code); } return room;
  }
  async boot() { this.core = createCore(); await this.core.load(this.module); }
  save() { const { code, seats, host, level, stars, clock, started, due, touched } = this; this.keep(JSON.stringify({ code, seats, host, level, stars, clock, started, due, touched, game: this.started ? this.core.save() : null })); }

  /** A line is `{ send(object), close() }`. Returns the seat, or -1 when turned away. */
  join(line, name, token, now = Date.now()) {
    if (!/^[0-9a-f]{32}$/.test(token || '')) return this.refuse(line, 'That invitation is not valid.');
    let i = this.seats.findIndex(s => s.kind === 'human' && s.token === token);
    if (i < 0) {
      if (this.started) return this.refuse(line, 'That game has already started.'); i = this.seats.findIndex(s => s.kind === 'open'); if (i < 0) return this.refuse(line, 'That room is full.');
      this.seats[i] = { ...open(), kind: 'human', token }; }
    // The same player in a second tab takes over from the first.
    const old = this.lines.get(i); if (old && old !== line) { old.send({ t: 'no', text: 'You opened this game somewhere else.' }); old.close(); }
    const s = this.seats[i]; s.name = NAME(name); s.here = true; s.left = 0; this.lines.set(i, line); if (this.host < 0 || !this.seats[this.host].here) this.host = i;
    if (this.started && !s.awake) { this.core.away(this.chair(i), false); s.awake = true; } this.sent[i] = null; this.changed(now); return i;
  }
  refuse(line, text) { line.send({ t: 'no', text, forget: true }); line.close(); return -1; }
  leave(line, now = Date.now()) {
    const i = [...this.lines].find(([, l]) => l === line)?.[0]; if (i == null) return; this.lines.delete(i); const s = this.seats[i]; s.here = false; s.left = now;
    if (this.host === i) { const next = this.seats.findIndex(q => q.kind === 'human' && q.here); if (next >= 0) this.host = next; } this.changed(now);
  }
  /** Seats are races; chairs are the core's numbers, which skip the open seats. */
  get filled() { return this.order || (this.started ? this.order = this.seats.map((s, i) => i).filter(i => this.seats[i].kind !== 'open') : []); }
  chair(i) { return this.filled.indexOf(i); }

  hear(i, m, now = Date.now()) {
    const s = this.seats[i], q = Number.isInteger(m.seat) ? this.seats[m.seat] : null, host = i === this.host; this.touched = now; if (!s || s.kind !== 'human') return;
    if (m.t === 'cmd') return this.order_(i, m, now); if (this.started) return;
    if (m.t === 'sit' && q && q.kind !== 'human') { this.seats[m.seat] = s; this.seats[i] = q; const line = this.lines.get(i); this.lines.delete(i); this.lines.set(m.seat, line); line.seat = m.seat; if (host) this.host = m.seat; return this.changed(now); }
    if (!host) return;
    if (m.t === 'bot' && q?.kind === 'open') this.seats[m.seat] = { ...open(), kind: 'bot', name: 'Bot' };
    else if (m.t === 'clear' && q && m.seat !== i) { const line = this.lines.get(m.seat); this.lines.delete(m.seat); this.seats[m.seat] = open(); if (line) { line.seat = -1; this.refuse(line, 'The host removed you from the room.'); } }
    else if (m.t === 'set' && m.key === 'level' && m.value >= 0 && m.value <= 4 && Number.isInteger(m.value)) this.level = m.value;
    else if (m.t === 'set' && m.key === 'stars' && [24, 36, 50].includes(m.value)) this.stars = m.value;
    else if (m.t === 'set' && m.key === 'clock' && CLOCKS.includes(m.value)) this.clock = m.value;
    else if (m.t === 'start') return this.start(now); else return;
    this.changed(now);
  }
  async start(now) {
    const taken = this.seats.map((s, i) => i).filter(i => this.seats[i].kind !== 'open'); if (taken.length < 2 || this.booting) return; this.booting = true; await this.boot();
    const seed = crypto.getRandomValues(new Uint32Array(1))[0] || 1; this.started = true; this.core.start({ seed, level: this.level, stars: this.stars, rivals: taken.length - 1, race: taken[0], seats: taken, humans: taken.filter(i => this.seats[i].kind === 'human') });
    for (const i of this.filled) this.seats[i].awake = true; this.wind(now); this.changed(now);
  }
  order_(i, m, now) {
    const reply = r => this.lines.get(i)?.send({ t: 'reply', n: m.n, r }); if (!this.started || !m.cmd || typeof m.cmd !== 'object') return reply({ ok: false, text: 'Not now.' });
    const before = this.stage(); this.core.seat = this.chair(i); const r = this.core.send(m.cmd); this.after(before, now); reply(r);
  }
  /** Changes whenever the table moves on, which restarts the clock. */
  stage() { const v = this.look(this.filled[0]); return `${v.turn} ${v.phase}` + (this.fight(v) || ''); }
  fight(v) { if (v.phase !== 'Battle') return ''; for (const i of this.filled) { const b = this.look(i).battle; if (b) return ` ${b.star} ${b.sides} ${b.round} ${b.over}`; } return ''; }
  look(i) { this.core.seat = this.chair(i); return this.core.view(); }
  after(before, now) { if (this.stage() !== before) this.wind(now); this.changed(now); }
  wind(now) { const v = this.look(this.filled[0]), cap = v.phase === 'Battle' ? Math.min(this.clock, 90) : this.clock; this.due = this.clock && v.phase !== 'Over' ? now + cap * 1000 : 0; }

  /** Call about once a second. Empty chairs go to the computer, and a slow turn ends by itself. */
  tick(now = Date.now()) {
    if (!this.started) return; const before = this.stage(); let moved = false;
    // In a game with day-long turns nobody is expected to stay connected.
    if (this.clock < 3600) for (const i of this.filled) { const s = this.seats[i]; if (s.kind === 'human' && s.awake && !s.here && now - s.left > GRACE) { s.awake = false; this.core.away(this.chair(i), true); moved = true; } }
    if (this.due && now >= this.due && this.lines.size) { const v = this.look(this.filled[0]); moved = true;
      for (const c of v.waiting) { const w = this.look(this.filled[c]); if (!w.waiting.includes(c)) continue; this.core.seat = c; if (this.stage() !== before) break; this.core.seat = c; this.core.send(w.phase === 'Battle' ? (w.battle?.over ? { Round: { orders: [] } } : { AutoBattle: { retreat: false } }) : { EndTurn: { turn: w.turn } }); }
      if (this.stage() === before) this.wind(now); }
    if (moved) this.after(before, now);
  }

  /** Tell everyone what changed. Each player gets only their own view. */
  changed(now) {
    this.touched = now; const seats = (this.started ? this.filled : [0, 1, 2, 3]).map(i => { const { kind, name, here } = this.seats[i]; return { kind, name, here }; }), at = i => this.started ? this.chair(i) : i;
    for (const [i, line] of this.lines) line.send({ t: 'room', code: this.code, seats, host: at(this.host), you: at(i), level: this.level, stars: this.stars, clock: this.clock, started: this.started });
    if (this.started) for (const [i, line] of this.lines) {
      const view = this.look(i), brief = this.core.brief(this.chair(i)), text = JSON.stringify(view), old = this.sent[i]; if (old && old.text === text && old.due === this.due) continue;
      this.sent[i] = { text, brief, due: this.due }; line.send({ t: 'view', view, left: this.due ? Math.max(0, (this.due - now) / 1000) : null, ...(old?.brief !== brief && { brief }) });
    }
    this.save();
  }
}
