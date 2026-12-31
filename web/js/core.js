// Bridge to the Blood core (rift.wasm). JSON in, JSON out; one live game per core.
const enc = new TextEncoder(), dec = new TextDecoder();
/** The page makes one core; a server makes one for each room. */
export function createCore() {
let module, x, cap = 0, out = 0, game = 0n;

function boot() {
  x = new WebAssembly.Instance(module, {}).exports;
  x.__wasm_call_ctors?.();
  cap = 1 << 20;
  out = x.blood_alloc(cap, 16) >>> 0;
  game = 0n;
}

function lend(text, f) {
  const b = enc.encode(text), p = x.blood_alloc(Math.max(b.length, 1), 16) >>> 0;
  new Uint8Array(x.memory.buffer, p, b.length).set(b);
  try { return f(p, b.length); } finally { x.blood_free(p, Math.max(b.length, 1)); }
}

/** Run an export that fills the shared buffer, growing it when the answer is longer. */
function pull(f) {
  let n = f(out, cap) >>> 0;
  if (n > cap) {
    x.blood_free(out, cap);
    cap = n * 2;
    out = x.blood_alloc(cap, 16) >>> 0;
    n = f(out, cap) >>> 0;
  }
  return dec.decode(new Uint8Array(x.memory.buffer, out, n));
}

return {
  rules: null, seat: 0,
  /** From an address, or from a module compiled earlier. */
  async load(from) {
    module = from instanceof WebAssembly.Module ? from : await WebAssembly.compile(await (await fetch(from)).arrayBuffer());
    boot();
    this.rules = JSON.parse(pull((o, c) => x.rift_rules(o, c)));
  },
  start(setup) {
    if (game) x.rift_free(game);
    game = lend(JSON.stringify(setup), (p, n) => x.rift_new(p, n));
    return !!game;
  },
  restore(text) {
    const before = game ? this.save() : null, old = game;
    try {
      const h = lend(text, (p, n) => x.rift_load(p, n)); if (!h) return false;
      // Draw it once before trusting it: a file can parse and still describe an impossible game.
      game = h; this.view(); if (old) x.rift_free(old); return true;
    } catch (e) {
      console.warn('unreadable save', e); boot(); if (before) game = lend(before, (p, n) => x.rift_load(p, n)); return false;
    }
  },
  save: () => pull((o, c) => x.rift_save(game, o, c)),
  view() { return JSON.parse(pull((o, c) => x.rift_view(game, this.seat, o, c))); },
  /** Send an order. A trap poisons the instance, so rebuild it from the last save. */
  send(cmd) {
    const text = JSON.stringify(cmd);
    const single = 'Round' in cmd || 'AutoBattle' in cmd || 'EndTurn' in cmd;
    const before = single ? this.save() : null;
    try {
      // The reply cannot outgrow the buffer, so the order runs exactly once.
      return JSON.parse(lend(text, (p, n) => dec.decode(new Uint8Array(x.memory.buffer, out, x.rift_cmd(game, this.seat, p, n, out, cap) >>> 0))));
    } catch (e) {
      console.error('core trap', text, e);
      if (before) { boot(); this.restore(before); }
      return { ok: false, text: 'The simulation hit a fault and was rolled back.' };
    }
  },
  draft(ask) { return JSON.parse(lend(JSON.stringify(ask), (p, n) => pull((o, c) => x.rift_draft(game, this.seat, p, n, o, c)))); },
  /** What a player's own machine needs to price ship designs, and nothing more. */
  brief(seat) { return pull((o, c) => x.rift_brief(game, seat, o, c)); },
  borrow(text) { const h = lend(text, (p, n) => x.rift_load(p, n)); if (!h) return false; if (game) x.rift_free(game); game = h; return true; },
  /** The computer plays an empty chair until its owner returns. */
  away(seat, on) { x.rift_away(game, seat, on ? 1 : 0); },
};
}

const local = createCore();
/** The game on screen: played on this machine, or at a table somewhere else. */
export const core = {
  table: null, get rules() { return local.rules; }, load: from => local.load(from), start: s => local.start(s), restore: t => local.restore(t), save: () => local.save(),
  borrow: t => local.borrow(t), draft(ask) { local.seat = this.table ? this.table.seat : 0; return local.draft(ask); },
  view() { return this.table ? this.table.view : local.view(); },
  /** From a table the answer arrives later, so always await it. */
  send(cmd) { return this.table ? this.table.send(cmd) : local.send(cmd); },
  get seat() { return local.seat; }, set seat(n) { local.seat = n; },
};
