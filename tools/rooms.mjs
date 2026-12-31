// node tools/rooms.mjs. Two people fight each other in a room; one lets the clock run out; one vanishes. Room logic directly, with a fake clock.
import { readFileSync } from 'node:fs'; import { Room } from '../server/room.js'; const mod=await WebAssembly.compile(readFileSync(new URL('../web/rift.wasm',import.meta.url)));
const out=[],T=(n,c,x='')=>out.push((c?'ok   ':'FAIL ')+n+' '+x);let now=1e12;
const room=new Room('TEST',mod);const L=[0,1].map(()=>({got:{},replies:[],send(m){if(m.t==='reply')this.replies.push(m.r);else this.got[m.t]=m},close(){this.closed=true}}));
room.join(L[0],'Ann','a'.repeat(32),now);room.join(L[1],'Bo','b'.repeat(32),now);room.hear(0,{t:'set',key:'clock',value:120},now);room.hear(0,{t:'start'},now);await new Promise(r=>setTimeout(r,1500));T('started',room.started);
const V=i=>L[i].got.view.view,say=(i,cmd)=>{room.hear(i,{t:'cmd',n:1,cmd},now);return L[i].replies.at(-1)};
// stage war and a meeting
const g=JSON.parse(room.core.save()),s=g.stars[0];g.bonds.forEach(b=>{if(b.a+b.b===1)b.treaty='War'});g.fleets=g.fleets.filter(f=>f.owner>1);const warship=e=>g.empires[e].designs.map((d,k)=>k===1?10:0);g.fleets.push({id:901,owner:0,x:s.x,y:s.y,at:0,dest:999,ships:warship(0),xp:[]},{id:902,owner:1,x:s.x,y:s.y,at:0,dest:999,ships:warship(1),xp:[]});g.next_id=950;
T('stage loads',room.core.restore(JSON.stringify(g)));room.changed(now);
say(0,{EndTurn:{turn:V(0).turn}});T('waits for the second',V(0).turn===1&&V(0).phase!=='Battle');say(1,{EndTurn:{turn:V(0).turn}});T('both see the battle',!!V(0).battle&&!!V(1).battle,V(0).phase);
const r0=V(0).battle?.round;const ordersOf=i=>V(i).battle.stacks.map((s,k)=>[s,k]).filter(([s])=>s.owner===i&&s.count&&!s.gone).map(([,k])=>({stack:k,stance:'Engage',aim:999}));const a1=say(0,{Round:{orders:ordersOf(0)}});T('round waits for both',V(0).battle.round===r0,JSON.stringify(a1)?.slice(0,120));const a2=say(1,{Round:{orders:ordersOf(1)}});T('round runs when both ready',V(0).battle.round===r0+1,JSON.stringify(a2)?.slice(0,80));
T('same battle for both',JSON.stringify(V(0).battle.stacks.map(s=>s.count))===JSON.stringify(V(1).battle.stacks.map(s=>s.count)));
// Bo stops answering: the clock moves on
say(0,{Round:{orders:ordersOf(0)}});const r1=V(0).battle.round;now+=89e3;room.tick(now);T('not before 90 s',V(0).battle.round===r1);now+=2e3;room.tick(now);T('clock ends the round',!V(0).battle||V(0).battle.round>r1||V(0).battle.over,`round ${V(0).battle?.round}`);
for(let k=0;k<60&&V(0).battle;k++){now+=91e3;room.tick(now)}T('battle finishes on the clock alone',!V(0).battle,`turn ${V(0).turn}`);
const t=V(0).turn;now+=121e3;room.tick(now);T('turn clock ends a turn',V(0).turn===t+1||!!V(0).battle);
// Bo leaves
for(let k=0;k<30&&V(0).battle;k++){now+=91e3;room.tick(now)}room.leave(L[1],now);const t2=V(0).turn;now+=61e3;room.tick(now);say(0,{EndTurn:{turn:V(0).turn}});T('computer plays for an absent player',V(0).turn===t2+1||!!V(0).battle,`turn ${V(0).turn}`);
const b2={...L[1],replies:[],got:{},send:L[1].send,close(){}};L[1]=b2;room.join(b2,'Bo','b'.repeat(32),now);for(let k=0;k<30&&V(0).battle;k++){now+=91e3;room.tick(now)}const t3=V(0).turn;say(0,{EndTurn:{turn:V(0).turn}});T('back in the seat, awaited again',V(0).turn===t3&&!!b2.got.view);
console.log(out.join('\n'));process.exit(out.some(l=>l.startsWith('FAIL'))?1:0)
