// Interface sounds and ambience baked by tools/bake; weapons, explosions, fanfares and music made by tools/music.
import { store } from './store.js';
const files = ['ui_click', 'ui_open', 'ui_confirm', 'ui_error', 'turn_end', 'research_done', 'colony_founded', 'fanfare_contact', 'alert_war', 'laser', 'heavy_beam', 'cannon', 'missile_launch', 'torpedo', 'explosion_small', 'explosion_big', 'shield_hit', 'warp', 'victory', 'defeat', 'ambient_galaxy', 'ambient_battle'];
// Sounds with more than one recording, so that a volley does not repeat itself: laser, laser_2, laser_3.
const takes = { laser: 3, heavy_beam: 2, cannon: 2, missile_launch: 2, explosion_small: 3, explosion_big: 2, shield_hit: 2 };
// Played at their own pitch, in tune with the music. Everything else varies a little each time.
const tuned = ['victory', 'colony_founded', 'fanfare_contact'];
// What plays in each scene: the music, or the quiet bed until the music has arrived.
const scenes = { galaxy: ['music_explore', 'ambient_galaxy'], contact: ['music_contact', 'ambient_galaxy'], battle: ['music_battle', 'ambient_battle'] };
// Seconds where each piece starts to loop and how long the loop is, as tools/music/loop.py prints them.
const loops = { music_explore: [18, 89.5215], music_contact: [8, 77.9977], music_battle: [22, 72.181] };
let ctx, master, music, loop, loopName, wanted, muted = store.get('rift.mute') === '1';
const buf = {}, last = {}, left = {};
export const audio = {
  get muted() { return muted; },
  /** Browsers allow sound only after a gesture, so this runs on the first click. */
  async wake() {
    if (ctx) return; ctx = new AudioContext(); master = ctx.createGain(); master.gain.value = muted ? 0 : .7; music = ctx.createGain(); music.gain.value = .5;
    // Slow enough not to bend the waves of deep bass, which would crackle on loud hits, with room left above it.
    const lim = ctx.createDynamicsCompressor(), out = ctx.createGain(); for (const [k, v] of Object.entries({ threshold: -12, knee: 12, ratio: 4, attack: .03, release: .6 })) lim[k].value = v;
    out.gain.value = .8; master.connect(lim).connect(out).connect(ctx.destination); music.connect(master);
    await Promise.all(files.flatMap(f => [f, ...Array.from({ length: (takes[f] || 1) - 1 }, (_, i) => `${f}_${i + 2}`)]).map(async f => { try { buf[f] = await ctx.decodeAudioData(await (await fetch(`assets/audio/${f}.wav`)).arrayBuffer()); } catch (e) { console.warn('audio', f, e); } }));
    if (wanted) this.ambience(wanted);
    for (const n of ['music_explore', 'music_battle', 'music_contact']) try { buf[n] = await ctx.decodeAudioData(await (await fetch(`assets/audio/${n}.mp3`)).arrayBuffer()); if (wanted) this.ambience(wanted); } catch (e) { console.warn('audio', n, e); }
  },
  play(name, { gain = 1, pan = 0, rate = 1, gap = .04, delay = 0 } = {}) {
    if (!ctx || !buf[name] || muted) return; const t = ctx.currentTime + delay; if (t - (last[name] ?? -9) < gap) return; last[name] = t;
    const s = ctx.createBufferSource(), g = ctx.createGain(), p = ctx.createStereoPanner(); const k = Math.floor(Math.random() * (takes[name] || 1)); s.buffer = buf[k ? `${name}_${k + 1}` : name] || buf[name]; s.playbackRate.value = rate * (tuned.includes(name) ? 1 : .95 + Math.random() * .1); g.gain.value = gain; p.pan.value = Math.max(-1, Math.min(1, pan)); s.connect(g).connect(p).connect(master); s.start(t);
  },
  /** Set the scene: 'galaxy', 'contact' or 'battle'. Music fades across and later goes on from where it stopped. */
  ambience(scene) {
    wanted = scene; if (!ctx) return; const name = scenes[scene].find(n => buf[n]); if (!name || loopName === name) return;
    const t = ctx.currentTime, b = buf[name], [a, len] = loops[name] || [0, b.duration];
    if (loop) { loop.g.gain.cancelScheduledValues(t); loop.g.gain.setValueAtTime(loop.g.gain.value, t); loop.g.gain.linearRampToValueAtTime(0, t + 1.5); loop.s.stop(t + 1.6); const p = loop.from + t - loop.at; left[loopName] = p < loop.a ? p : loop.a + (p - loop.a) % loop.len; }
    const s = ctx.createBufferSource(), g = ctx.createGain(), from = scene === 'battle' ? 0 : left[name] || 0; s.buffer = b; s.loop = true; s.loopStart = a; s.loopEnd = a + len;
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(1, t + (scene === 'battle' ? .4 : 2)); s.connect(g).connect(music); s.start(t, from); loop = { s, g, at: t, from, a, len }; loopName = name;
  },
  toggle() { muted = !muted; store.set('rift.mute', muted ? '1' : '0'); if (master) master.gain.value = muted ? 0 : .7; return muted; },
};
