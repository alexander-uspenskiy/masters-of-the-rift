// Runs the game and its rooms on this computer, for friends on the same network: node server/local.mjs [port]
import { createServer } from 'node:http'; import { createHash, randomInt } from 'node:crypto'; import { readFile, writeFile, mkdir, rm, rename } from 'node:fs/promises'; import { join, extname, normalize } from 'node:path'; import { networkInterfaces } from 'node:os'; import { fileURLToPath } from 'node:url';
import { Room } from './room.js';
const ROOT = fileURLToPath(new URL('../web', import.meta.url)), KEEP = fileURLToPath(new URL('../build/rooms', import.meta.url)), PORT = +(process.argv[2] || 8787), LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ', MAX_ROOMS = 50, IDLE = 14 * 864e5;
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.wasm': 'application/wasm', '.jpg': 'image/jpeg', '.png': 'image/png', '.mp3': 'audio/mpeg', '.wav': 'audio/wav' };
const module = await WebAssembly.compile(await readFile(join(ROOT, 'rift.wasm'))), rooms = new Map(); await mkdir(KEEP, { recursive: true });
const writing = new Map(), save = (code, text) => { const busy = writing.has(code); writing.set(code, text); if (busy) return; (async () => { const f = join(KEEP, code + '.json'); while (writing.get(code) != null) { const t = writing.get(code); writing.set(code, null); await writeFile(f + '.new', t, { mode: 0o600 }); await rename(f + '.new', f); } writing.delete(code); })().catch(e => { writing.delete(code); console.error('could not save room', code, e.message); }); };
async function find(code) { if (!/^[A-Z]{6}$/.test(code)) return null; if (rooms.has(code)) return rooms.get(code); const text = await readFile(join(KEEP, code + '.json'), 'utf8').catch(() => null); if (!text) return null; const room = await Room.wake(text, module, t => save(code, t)); if (!rooms.has(code)) rooms.set(code, room); return rooms.get(code); }
function make() { let code; do code = Array.from({ length: 6 }, () => LETTERS[randomInt(LETTERS.length)]).join(''); while (rooms.has(code)); const room = new Room(code, module, t => save(code, t)); rooms.set(code, room); return room; }

const server = createServer(async (q, a) => {
  try {
    const path = normalize(decodeURIComponent(new URL(q.url, 'http://x').pathname)), file = join(ROOT, path === '/' ? 'index.html' : path); if (!file.startsWith(ROOT + '/')) throw 0;
    let body = await readFile(file); if (path === '/' || path === '/index.html') body = body.toString().replace('name="rooms" content=""', 'name="rooms" content="."');
    a.writeHead(200, { 'content-type': TYPES[extname(file)] || 'application/octet-stream', 'cache-control': 'no-cache' }).end(body);
  } catch { a.writeHead(404).end('Not found'); }
});

// Just enough of the WebSocket protocol (RFC 6455) for short text messages.
const LIMIT = 16384, frame = (op, data) => { const n = data.length, h = n < 126 ? Buffer.from([128 | op, n]) : n < 65536 ? Buffer.from([128 | op, 126, n >> 8, n & 255]) : (() => { const b = Buffer.alloc(10); b[0] = 128 | op; b[1] = 127; b.writeBigUInt64BE(BigInt(n), 2); return b; })(); return Buffer.concat([h, data]); };
server.on('upgrade', (q, s) => {
  const key = q.headers['sec-websocket-key'], from = q.headers.origin; if (q.url !== '/table' || !key || (from && new URL(from).host !== q.headers.host)) return s.destroy();
  s.write(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${createHash('sha1').update(key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64')}\r\n\r\n`); s.setNoDelay(true);
  let buf = Buffer.alloc(0), text = [], size = 0, room = null, spare = 60, last = Date.now(), chain = Promise.resolve(), queued = 0, gone = false;
  const line = { seat: -1, alive: true, send(o) { if (!s.destroyed) s.write(frame(1, Buffer.from(JSON.stringify(o)))); }, close() { if (!s.destroyed) s.end(frame(8, Buffer.alloc(0))); }, ping() { if (!this.alive) return s.destroy(); this.alive = false; if (!s.destroyed) s.write(frame(9, Buffer.alloc(0))); } }; lines.add(line);
  const hear = async raw => {
    const now = Date.now(); spare = Math.min(60, spare + (now - last) * .05); last = now; if (--spare < 0) await new Promise(r => setTimeout(r, -spare * 20)); let m; try { m = JSON.parse(raw); } catch { return s.destroy(); } if (!m || typeof m !== 'object') return s.destroy();
    if (!room) { if (m.t === 'make') { if (rooms.size >= MAX_ROOMS) { line.send({ t: 'no', text: 'This server is full. Try again later.' }); return line.close(); } room = make(); } else if (m.t === 'join') room = await find(String(m.code)); if (gone) return; if (!room) { line.send({ t: 'no', text: 'There is no room with that code.', forget: true }); return line.close(); } const i = room.join(line, m.name, m.token); line.seat = i; if (i < 0) room = null; return; }
    if (line.seat >= 0) await room.hear(line.seat, m);
  };
  s.on('data', d => {
    buf = Buffer.concat([buf, d]);
    for (;;) {
      if (buf.length < 2) return; const fin = buf[0] & 128, op = buf[0] & 15; let n = buf[1] & 127, at = 2; if (!(buf[1] & 128)) return s.destroy(); if (n === 126) { if (buf.length < 4) return; n = buf.readUInt16BE(2); at = 4; } else if (n === 127) return s.destroy();
      if (n > LIMIT) return s.destroy(); if (buf.length < at + 4 + n) return; const mask = buf.subarray(at, at + 4), data = Buffer.from(buf.subarray(at + 4, at + 4 + n)); for (let i = 0; i < n; i++) data[i] ^= mask[i & 3]; buf = buf.subarray(at + 4 + n);
      if (op === 8) return line.close(); if (op === 9) { s.write(frame(10, data)); continue; } if (op === 10) { line.alive = true; continue; } if (op > 1) return s.destroy();
      line.alive = true; text.push(data); size += n; if (size > LIMIT) return s.destroy(); if (!fin) continue; const raw = Buffer.concat(text).toString(); text = []; size = 0; if (++queued > 200) return s.destroy(); chain = chain.then(() => { queued--; return hear(raw); }).catch(e => { console.error('room fault', e); s.destroy(); });
    }
  });
  s.on('close', () => { gone = true; lines.delete(line); room?.leave(line); }); s.on('error', () => s.destroy());
});
const lines = new Set(); setInterval(() => { for (const l of lines) l.ping(); }, 20000);
setInterval(() => { for (const [code, r] of rooms) try { r.tick(); if (!r.lines.size && Date.now() - r.touched > (r.started ? IDLE : 36e5)) { rooms.delete(code); rm(join(KEEP, code + '.json'), { force: true }); } } catch (e) { console.error('room', code, e); } }, 1000);
server.listen(PORT, () => { console.log(`Masters of the Rift with rooms: http://localhost:${PORT}`); for (const n of Object.values(networkInterfaces()).flat()) if (n.family === 'IPv4' && !n.internal) console.log(`Friends on this network: http://${n.address}:${PORT}`); });
