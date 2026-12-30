// Sound effects and ambience baked by tools/bake.
import { store } from './store.js';
const files = ['ui_click', 'ui_open', 'ui_confirm', 'ui_error', 'turn_end', 'research_done', 'colony_founded', 'fanfare_contact', 'alert_war', 'laser', 'heavy_beam', 'cannon', 'missile_launch', 'torpedo', 'explosion_small', 'explosion_big', 'shield_hit', 'warp', 'victory', 'defeat', 'ambient_galaxy', 'ambient_battle'];
let ctx, master, music, loop, loopName, wanted, muted = store.get('rift.mute') === '1';
const buf = {}, last = {};
export const audio = {
  get muted() { return muted; },
  /** Browsers allow sound only after a gesture, so this runs on the first click. */
  async wake() {
    if (ctx) return; ctx = new AudioContext(); master = ctx.createGain(); master.gain.value = muted ? 0 : .7; music = ctx.createGain(); music.gain.value = .5;
    const lim = ctx.createDynamicsCompressor(); master.connect(lim).connect(ctx.destination); music.connect(master);
    await Promise.all(files.map(async f => { try { buf[f] = await ctx.decodeAudioData(await (await fetch(`assets/audio/${f}.wav`)).arrayBuffer()); } catch (e) { console.warn('audio', f, e); } }));
    if (wanted) this.ambience(wanted);
  },
  play(name, { gain = 1, pan = 0, rate = 1, gap = .04, delay = 0 } = {}) {
    if (!ctx || !buf[name] || muted) return; const t = ctx.currentTime + delay; if (t - (last[name] ?? -9) < gap) return; last[name] = t;
    const s = ctx.createBufferSource(), g = ctx.createGain(), p = ctx.createStereoPanner(); s.buffer = buf[name]; s.playbackRate.value = rate * (.95 + Math.random() * .1); g.gain.value = gain; p.pan.value = Math.max(-1, Math.min(1, pan)); s.connect(g).connect(p).connect(master); s.start(t);
  },
  ambience(name) {
    wanted = name; if (!ctx || !buf[name] || loopName === name) return; const t = ctx.currentTime;
    if (loop) { loop.g.gain.linearRampToValueAtTime(0, t + 1.5); loop.s.stop(t + 1.6); }
    const s = ctx.createBufferSource(), g = ctx.createGain(); s.buffer = buf[name]; s.loop = true; g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(1, t + 2); s.connect(g).connect(music); s.start(); loop = { s, g }; loopName = name;
  },
  toggle() { muted = !muted; store.set('rift.mute', muted ? '1' : '0'); if (master) master.gain.value = muted ? 0 : .7; return muted; },
};
