// Shared games: the door (make or join a room), the waiting room, and the line to the table.
import { core } from './core.js';
import { store } from './store.js';
import { $, esc } from './ui.js';
import { art } from './files.js';

const face = r => art('portrait_' + r.id), CLOCKS = [[0, 'No limit'], [120, '2 minutes'], [300, '5 minutes'], [900, '15 minutes'], [86400, 'A day']];
/** Where rooms live: empty when this copy of the game has no room server, "." for the server that sent the page. */
const where = () => { const a = document.querySelector('meta[name=rooms]')?.content || ''; return a === '.' ? location.origin.replace(/^http/, 'ws') + '/table' : a; };
const secret = () => [...crypto.getRandomValues(new Uint8Array(16))].map(b => b.toString(16).padStart(2, '0')).join('');

/** One seat at a remote table. Has the same `view` and `send` as the game on this machine. */
class Table {
  constructor(url, hello, on) { this.url = url; this.hello = hello; this.on = on; this.view = null; this.seat = 0; this.n = 0; this.asks = new Map(); this.tries = 0; this.dial(); }
  dial() {
    const ws = this.ws = new WebSocket(this.url); let open = false;
    ws.onopen = () => { open = true; ws.send(JSON.stringify(this.hello)); };
    ws.onmessage = e => { const m = JSON.parse(e.data); if (m.t === 'reply') { this.asks.get(m.n)?.(m.r); this.asks.delete(m.n); return; } if (m.t === 'room') { this.tries = 0; this.hello = { t: 'join', code: m.code, name: this.hello.name, token: this.hello.token }; } if (m.t === 'view') { this.view = m.view; this.seat = m.view.me; this.due = m.left == null ? 0 : performance.now() + m.left * 1000; if (m.brief) core.borrow(m.brief); } if (m.t === 'no') this.shut = true; this.on(m); };
    ws.onclose = () => {
      for (const done of this.asks.values()) done({ ok: false, text: 'The line dropped. Try that again.' }); this.asks.clear(); if (this.shut) return;
      // Come back by ourselves: the seat is kept, and a bot minds it meanwhile.
      this.on({ t: 'lost', first: !open && !this.tries }); if (!open && !this.tries) { this.shut = true; return; } setTimeout(() => { if (!this.shut) this.dial(); }, Math.min(8000, 500 * 2 ** this.tries++));
    };
  }
  tell(m) { if (this.ws.readyState === 1) this.ws.send(JSON.stringify(m)); }
  send(cmd) { return new Promise(done => { if (this.ws.readyState !== 1) return done({ ok: false, text: 'Reconnecting to the table…' }); this.asks.set(++this.n, done); this.tell({ t: 'cmd', n: this.n, cmd }); }); }
  close() { this.shut = true; this.ws.close(); }
}

export class Rooms {
  constructor(ui) { this.ui = ui; this.address = where(); this.line = null; this.info = null; }
  get kept() { try { return JSON.parse(store.get('rift.room') || 'null'); } catch { return null; } }
  names(list) { const s = this.info?.seats || []; return list.map(i => s[i]?.name || 'a rival').join(' and '); }

  door(problem = '') {
    const m = $('#menu'), k = this.kept, name = store.get('rift.name') || ''; m.hidden = false; m.className = 'setup';
    m.innerHTML = `<div class="in door"><h2>Play with friends</h2><p>Make a room and share its code, or join one. Up to four players, and bots can take any free seat.</p>${problem ? `<p class="bad" role="alert">${esc(problem)}</p>` : ''}
    <label><span class="cap">Your name</span><input type="text" id="myname" maxlength="20" autocomplete="nickname" value="${esc(name)}" placeholder="Commander"></label>
    <div class="row"><button class="primary" data-do="makeRoom">Make a room</button>${k ? `<button data-do="backToRoom">Back to room ${esc(k.code)}</button>` : ''}</div>
    <label><span class="cap">Room code</span><input type="text" id="code" maxlength="6" autocomplete="off" spellcheck="false" placeholder="ABCDEF"></label>
    <div class="row"><button data-do="joinRoom">Join</button><button data-do="front">Back</button></div></div>`;
  }
  dial(hello) { this.line?.close(); const name = $('#myname')?.value.trim() || 'Commander'; store.set('rift.name', name); this.sat = false; this.line = new Table(this.address, { ...hello, name }, m => this.hear(m)); }
  make() { this.dial({ t: 'make', token: secret() }); }
  join() { const code = $('#code').value.trim().toUpperCase(); if (code.length !== 6) return this.door('A room code has six letters.'); const k = this.kept; this.dial({ t: 'join', code, token: k?.code === code ? k.token : secret() }); }
  back() { const k = this.kept; if (k) this.dial({ t: 'join', code: k.code, token: k.token }); }
  leave() { this.line?.close(); this.line = this.info = null; core.table = null; this.sat = false; clearInterval(this.beat); }
  tell(d) { this.line?.tell({ t: d.t, seat: d.seat == null ? undefined : +d.seat, key: d.k, value: d.v == null ? undefined : +d.v }); }
  async copy(b) { try { await navigator.clipboard.writeText(this.info.code); b.textContent = 'Copied'; } catch { this.ui.toast(`The code is ${this.info.code}.`); } }

  hear(m) {
    if (m.t === 'no') { const out = this.sat; this.leave(); if (m.forget) store.set('rift.room', ''); if (out) this.ui.g.toMenu(); return this.door(m.text); }
    if (m.t === 'say') return this.ui.toast(m.text, m.bad);
    if (m.t === 'lost') { if (m.first) { this.leave(); return this.door('The room server cannot be reached. Try again in a moment.'); } return this.ui.toast('Connection lost. Reconnecting…', true); }
    if (m.t === 'room') { this.info = m; store.set('rift.room', JSON.stringify({ code: m.code, token: this.line.hello.token })); if (!m.started) this.lobby(); else if (this.sat && !this.ui.g.fighting && this.ui.v) this.ui.draw(); return; }
    if (m.t === 'view') { if (!this.sat) { this.sat = true; this.ui.g.sit(this.line); clearInterval(this.beat); this.beat = setInterval(() => this.clock(), 500); } else this.ui.g.arrive(); }
  }

  lobby() {
    const m = $('#menu'), I = this.info, R = core.rules, host = I.you === I.host, say = (t, d, label, c = '') => `<button class="${c}" data-do="room" data-t="${t}" ${Object.entries(d).map(([k, v]) => `data-${k}="${v}"`).join(' ')}>${label}</button>`;
    const pick = (k, list) => `<div class="seg">${list.map(([v, t]) => host ? say('set', { k, v }, t, I[k] === v ? 'on' : '') : I[k] === v ? `<button class="on" disabled>${t}</button>` : '').join('')}</div>`, filled = I.seats.filter(s => s.kind !== 'open').length;
    m.hidden = false; m.className = 'setup'; $('#hud').hidden = $('#panel').hidden = true;
    m.innerHTML = `<div class="in"><div class="row"><h2 class="grow">Room <span class="code">${esc(I.code)}</span></h2><button data-do="copyCode">Copy code</button><button data-do="leaveRoom">Leave</button></div><p>${host ? 'Send the code to your friends. Add bots to any free seat, then start.' : 'The host starts the game when everyone is ready.'}</p>
    <div class="races">${I.seats.map((s, i) => { const r = R.races[i], me = i === I.you; return `<div class="race seat ${s.kind} ${me ? 'on' : ''}" style="--c:${r.color}"><img src="${face(r)}" alt="${esc(r.leader)}"><div><h3>${r.name}</h3><span class="mute">${s.kind === 'open' ? 'Free seat' : s.kind === 'bot' ? 'Bot' : `${esc(s.name)}${me ? ' (you)' : ''}${i === I.host ? ', host' : ''}${s.here ? '' : ', away'}`}</span><ul>${r.traits.map(t => `<li>${t}</li>`).join('')}</ul><div class="row">${s.kind === 'human' ? (host && !me ? say('clear', { seat: i }, 'Remove') : '') : `${say('sit', { seat: i }, 'Play this race')}${host ? (s.kind === 'bot' ? say('clear', { seat: i }, 'Remove bot') : say('bot', { seat: i }, 'Add bot')) : ''}`}</div></div></div>`; }).join('')}</div>
    <div class="opts lobby"><div><span class="cap">Bots: ${R.levels[I.level].text}</span>${pick('level', R.levels.map((l, i) => [i, l.name]))}</div><div><span class="cap">Galaxy</span>${pick('stars', [[24, 'Small'], [36, 'Medium'], [50, 'Large']])}</div><div><span class="cap">Time for a turn</span>${pick('clock', CLOCKS)}</div>${host ? `<div class="row"><button class="primary" data-do="room" data-t="start" ${filled < 2 ? 'disabled' : ''}>${filled < 2 ? 'Needs two seats' : 'Start'}</button></div>` : ''}</div></div>`;
  }
  /** Who is at the table, shown under the top bar. */
  strip() {
    if (!core.table || !this.info) return ''; const v = this.ui.v;
    return `<div class="table"><span class="mute">Room ${esc(this.info.code)}</span>${this.info.seats.map((s, i) => `<span class="${s.kind} ${v.waiting.includes(i) ? 'busy' : ''}" style="--c:${core.rules.races[v.empires[i].race].color}">${s.kind === 'bot' ? 'Bot' : esc(s.name)}${s.kind === 'human' && !s.here ? ' (bot playing)' : i === v.me ? ' (you)' : ''}</span>`).join('')}<b id="clock"></b></div>`;
  }
  clock() { const el = $('#clock'); if (!el || !this.line) return; const s = this.line.due ? Math.max(0, Math.ceil((this.line.due - performance.now()) / 1000)) : 0; el.textContent = !s ? '' : s > 5400 ? `${Math.round(s / 3600)} h left` : `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; el.classList.toggle('bad', s > 0 && s < 20); }
}
