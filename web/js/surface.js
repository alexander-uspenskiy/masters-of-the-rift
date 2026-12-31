// Standing on a colony. The ground comes from the world's biome and seed; everything built on it comes from the
// player's view, so towers, factories, silos and the ship on the slip change as the numbers do.
import { V, M, hex, NOISE } from './gl.js';
import { HUES } from './galaxy.js';

const SPACE = 999, NONE = 99, SIZE = 150, GRID = 190, YARD = [-17, 12], WORKS = [17, 9], clamp = (x, a, b) => Math.max(a, Math.min(b, x)), smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
// Per biome: low, middle and high ground, sky overhead, sky at the horizon, haze, liquid (0 none, 1 water, 2 lava, 3 acid, 4 ice), its level, greenery, relief.
const LAND = [
  { g: [[.10, .17, .05], [.17, .22, .08], [.36, .33, .29]], sky: [.10, .26, .62], air: [.62, .72, .80], haze: .011, sea: 1, level: -1.1, green: .8, rough: 1 },
  { g: [[.50, .44, .29], [.16, .23, .09], [.34, .32, .28]], sky: [.08, .28, .66], air: [.62, .78, .86], haze: .010, sea: 1, level: -.35, green: .6, rough: .8 },
  { g: [[.05, .12, .03], [.08, .17, .04], [.20, .22, .12]], sky: [.16, .32, .42], air: [.55, .68, .55], haze: .017, sea: 1, level: -1.2, green: 1.5, rough: 1 },
  { g: [[.26, .18, .09], [.34, .25, .13], [.42, .34, .24]], sky: [.20, .32, .52], air: [.78, .66, .50], haze: .012, sea: 0, level: -9, green: .22, rough: 1.1 },
  { g: [[.55, .36, .17], [.62, .43, .21], [.50, .31, .16]], sky: [.28, .36, .50], air: [.92, .72, .46], haze: .014, sea: 0, level: -9, green: .05, rough: 1.2 },
  { g: [[.15, .145, .14], [.22, .21, .20], [.32, .31, .30]], sky: [.004, .006, .014], air: [.05, .055, .07], haze: .002, sea: 0, level: -9, green: 0, rough: 1.5 },
  { g: [[.55, .62, .70], [.70, .76, .82], [.42, .42, .44]], sky: [.24, .38, .58], air: [.76, .82, .88], haze: .016, sea: 4, level: -1.0, green: .12, rough: 1.2 },
  { g: [[.07, .045, .04], [.12, .075, .06], [.19, .12, .10]], sky: [.10, .035, .03], air: [.62, .22, .08], haze: .018, sea: 2, level: -1.0, green: 0, rough: 1.6 },
  { g: [[.16, .19, .05], [.24, .27, .08], [.30, .31, .15]], sky: [.20, .27, .06], air: [.58, .62, .20], haze: .026, sea: 3, level: -1.0, green: 0, rough: 1 },
  { g: [[.17, .09, .19], [.27, .16, .27], [.40, .28, .34]], sky: [.09, .04, .17], air: [.50, .26, .56], haze: .013, sea: 0, level: -9, green: 0, rough: 1.4 },
  { g: [[.05, .055, .07], [.09, .085, .08], [.20, .17, .13]], sky: [.02, .025, .05], air: [.42, .30, .16], haze: .012, sea: 0, level: -9, green: 0, rough: .6 },
];
const AIR = `uniform vec3 sun,sunC,sky,airC;uniform float time,smog,haze;
vec3 heaven(vec3 d){float y=max(d.y,0.);vec3 c=mix(airC,sky,pow(y,.42));float s=max(dot(d,sun),0.);c+=sunC*(pow(s,6.)*.10+pow(s,60.)*.35);return mix(c,vec3(.30,.23,.14),smog*.7*exp(-y*3.5));}
vec3 veil(vec3 c,vec3 p,vec3 e){vec3 v=p-e;float l=length(v);return mix(c,heaven(normalize(vec3(v.x,max(v.y,0.)*.3,v.z))),1.-exp(-max(l-14.,0.)*(haze*.55+smog*.011)));}`;
const SKY = `in vec2 u;out vec4 o;uniform mat3 R;uniform vec2 F;uniform float cover;${NOISE}${AIR}
void main(){vec3 d=normalize(R*vec3(u*F,-1.));vec3 c=heaven(d);float thin=clamp(1.-dot(sky,vec3(1.))*2.2,0.,1.);
 if(thin>0.)for(int k=0;k<2;k++){vec3 g=d*(120.+float(k)*130.),i=floor(g);float r=h31(i+float(k)*7.);if(r>.982){float m=length(fract(g)-.5);c+=vec3(.9,.95,1.)*smoothstep(.22,.0,m)*(r-.982)*70.*thin;}}
 if(cover>0.&&d.y>.015){vec2 q=d.xz/(d.y+.09)*1.1;float n=fbm(vec3(q+time*.012,3.),6);float m=smoothstep(.62-cover*.2,.86-cover*.12,n);float l=fbm(vec3(q+time*.012+sun.xz*.12,3.),4);vec3 w=mix(airC*1.25+sunC*.14,airC*.55,clamp((l-.42)*2.2,0.,1.));c=mix(c,w,m*smoothstep(.015,.2,d.y)*.85);}
 float s=dot(d,sun);c+=sunC*(smoothstep(.99955,.9998,s)*22.+pow(max(s,0.),900.)*3.);o=vec4(c,1.);}`;
const GROUND = [`layout(location=0)in vec3 p;layout(location=1)in vec3 n;uniform mat4 VP;out vec3 wp,N;void main(){wp=p;N=n;gl_Position=VP*vec4(p,1);}`,
  `in vec3 wp,N;out vec4 o;uniform vec3 eye,g0,g1,g2,lush,team;uniform float green,city,seed,sea,level,night;uniform int liquid;${NOISE}${AIR}
void main(){float a=fbm(vec3(wp.xz*.16,seed),5),b=fbm(vec3(wp.xz*1.3,seed+4.),4),f=vn(vec3(wp.xz*9.,2.));
 vec3 n=normalize(N+vec3(b-.5,0.,f-.5)*.35);float slope=1.-N.y;
 vec3 c=mix(g0,g1,smoothstep(.35,.62,a+wp.y*.03));c=mix(c,g2,clamp(smoothstep(.10,.32,slope)+smoothstep(5.,13.,wp.y+b*4.),0.,1.));
 c=mix(c,lush*(.6+.8*b),green*smoothstep(.36,.56,a+.12)*(1.-smoothstep(.12,.3,slope))*(1.-smoothstep(5.,10.,wp.y)));c*=.72+.5*b+.12*f;
 if(liquid>0)c=mix(c,c*.45,smoothstep(level+.7,level+.05,wp.y));
 float r=length(wp.xz);vec3 em=vec3(0);float paved=smoothstep(city+.8,city-.8,r+(a-.5)*3.);
 if(paved>0.){vec2 q=wp.xz/2.35;vec2 w=abs(fract(q)-.5);float road=smoothstep(.40,.43,max(w.x,w.y));vec3 pv=mix(vec3(.13,.135,.15),vec3(.055,.058,.065),road)*(.8+.4*f);
  float line=road*smoothstep(.492,.497,max(w.x,w.y));pv+=line*.12;c=mix(c,pv,paved*.92);em+=vec3(1.,.72,.36)*line*paved*(.35+night)*.9;em+=team*smoothstep(.35,0.,abs(r-city))*.25*paved;}
 float d=max(dot(n,sun),0.);vec3 l=c*(d*sunC*1.05+heaven(vec3(0,1,0))*.32+airC*.16+.012);
 o=vec4(veil(l+em,wp,eye),1.);}`];
const SEA = [`layout(location=0)in vec2 q;uniform mat4 VP;uniform float level;out vec3 wp;void main(){wp=vec3(q.x*260.,level,q.y*260.);gl_Position=VP*vec4(wp,1);}`,
  `in vec3 wp;out vec4 o;uniform vec3 eye;uniform int liquid;${NOISE}${AIR}
void main(){vec3 E=normalize(eye-wp);float t=time*.35;vec2 p=wp.xz*.7;float e=.05,k=liquid==4?.02:.16;float h=fbm(vec3(p,t),4),hx=fbm(vec3(p+vec2(e,0),t),4),hz=fbm(vec3(p+vec2(0,e),t),4);
 vec3 n=normalize(vec3(-(hx-h)/e*k,1.,-(hz-h)/e*k));vec3 r=reflect(-E,n);r.y=abs(r.y);float fr=.03+.97*pow(1.-max(dot(n,E),0.),5.);
 vec3 c=liquid==1?vec3(.01,.07,.10):liquid==3?vec3(.20,.30,.02):liquid==4?vec3(.42,.55,.66):vec3(.05,.02,.015);float gl=pow(max(dot(r,sun),0.),liquid==4?40.:260.);
 vec3 l=mix(c*(.4+.6*max(sun.y,0.))*(1.+heaven(vec3(0,1,0))),heaven(r),fr*(liquid==2?.15:.85))+sunC*gl*(liquid==2?.1:3.);
 if(liquid==2){float v=fbm(vec3(wp.xz*.35,time*.05),5);float cr=smoothstep(.09,.0,abs(v-.5));l+=vec3(4.2,.85,.08)*(cr+.12);}if(liquid==3)l+=vec3(.12,.2,.0);
 o=vec4(veil(l,wp,eye),1.);}`];
// Buildings: instances of a few solids. a: place and turn, b: size and birth time, c: colour and lights, d: style and phase.
const BUILT = [`layout(location=0)in vec3 p;layout(location=1)in vec3 n;layout(location=2)in vec4 a;layout(location=3)in vec4 b;layout(location=4)in vec4 c;layout(location=5)in vec2 d;
 uniform mat4 VP;uniform float time,shade;uniform vec3 sun;out vec3 wp,N,L,S;out vec4 C;flat out vec2 D;
 void main(){float g=smoothstep(0.,1.,clamp((time-b.w)/1.6,0.,1.));vec3 q=p*b.xyz;q.y*=g;float s=sin(a.w),k=cos(a.w);wp=vec3(q.x*k+q.z*s,q.y,-q.x*s+q.z*k)+a.xyz;vec3 m=n/b.xyz;N=normalize(vec3(m.x*k+m.z*s,m.y,-m.x*s+m.z*k));
 if(shade>0.){float h=max(wp.y-.06,0.);wp.xz-=sun.xz/max(sun.y,.18)*h;wp.y=.05;}L=vec3(q.x,q.y,q.z);S=n;C=c;D=d;gl_Position=VP*vec4(wp,1);}`,
  `in vec3 wp,N,L,S;in vec4 C;flat in vec2 D;out vec4 o;uniform vec3 eye;uniform float shade,night;${NOISE}${AIR}
void main(){if(shade>0.){o=vec4(0.,0.,0.,.42*exp(-length(wp-eye)*.012));return;}
 vec3 n=normalize(N),E=normalize(eye-wp),c=C.rgb,em=vec3(0);float side=1.-smoothstep(.5,.8,abs(n.y)),u=abs(S.x)>abs(S.z)?L.z:L.x;
 if(D.x<.5){vec2 g=vec2(u*3.6,L.y*3.4),i=floor(g),f=fract(g);float w=step(.16,f.x)*step(f.x,.84)*step(.24,f.y)*step(f.y,.80)*side;float on=step(1.-C.a*(.35+.5*night),h31(vec3(i,D.y)));c=mix(c,vec3(.03,.04,.055),w*.85);em=mix(vec3(1.,.70,.36),vec3(.7,.86,1.),step(.72,h31(vec3(i.yx,D.y+3.))))*w*on*(.30+1.5*night);}
 else if(D.x<1.5){float p=step(.5,fract(u*2.4))*side;c*=.82+.3*p;float b=smoothstep(.06,.02,abs(fract(L.y*.9)-.5))*side;em=vec3(1.,.42,.10)*b*C.a*(.35+night);}
 else if(D.x<2.5){vec3 g=abs(fract(L*3.)-.5);c*=.7+.6*smoothstep(.45,.5,max(g.x,g.z));em=C.rgb*C.a*(.10+.5*night);}
 else if(D.x<3.5){c*=.6+.8*vn(wp*2.6);}
 else em=C.rgb*C.a;
 float dl=max(dot(n,sun),0.),fr=pow(1.-max(dot(n,E),0.),4.),ao=mix(.55,1.,smoothstep(0.,1.2,L.y));vec3 h=normalize(sun+E);
 vec3 l=c*(dl*sunC*1.05+(heaven(vec3(0,1,0))*.32+airC*.2)*ao*(.6+.4*n.y)+.012)+heaven(reflect(-E,n)*vec3(1,sign(1.),1))*fr*.35*step(D.x,2.5)+sunC*pow(max(dot(n,h),0.),60.)*.3*step(D.x,2.5);
 o=vec4(veil(l+em,wp,eye),1.);}`];
const DOME = [`layout(location=0)in vec3 p;uniform mat4 VP;uniform float rad;out vec3 n,wp;void main(){n=p;wp=p*rad*vec3(1.,.62,1.);gl_Position=VP*vec4(wp,1);}`,
  `in vec3 n,wp;out vec4 o;uniform vec3 eye;uniform float time,power;void main(){if(wp.y<0.)discard;float f=pow(1.-abs(dot(normalize(n),normalize(eye-wp))),2.5);vec3 g=abs(fract(n*11.)-.5);float h=smoothstep(.44,.5,max(g.x,max(g.y,g.z)));float w=.7+.3*sin(n.y*18.-time*1.6);o=vec4(vec3(.25,.65,1.4)*(f*.4+h*.018*w)*power,0.);}`];

/** Value noise on the ground plane, for shaping the land. */
function land(seed) {
  const h = (x, z) => { const n = Math.sin(x * 127.1 + z * 311.7 + seed * 17.3) * 43758.5453; return n - Math.floor(n); };
  const v = (x, z) => { const i = Math.floor(x), k = Math.floor(z), f = x - i, g = z - k, a = f * f * (3 - 2 * f), b = g * g * (3 - 2 * g); return (h(i, k) * (1 - a) + h(i + 1, k) * a) * (1 - b) + (h(i, k + 1) * (1 - a) + h(i + 1, k + 1) * a) * b; };
  return (x, z) => { let s = 0, a = .5; for (let o = 0; o < 5; o++) { s += a * v(x, z); x = x * 2.03 + 11.7; z = z * 2.03 + 5.1; a *= .5; } return s; };
}

export class Surface {
  constructor(R) { this.R = R; this.star = null; this.seen = new Map(); this.cam = { yaw: .7, pitch: .24, dist: 44 }; this.on = {}; }
  get active() { return this.star != null; }
  make() {
    const R = this.R, gl = R.gl; this.ready = true; R.add('s_sky', null, SKY); R.add('s_ground', ...GROUND); R.add('s_sea', ...SEA); R.add('s_built', ...BUILT); R.add('s_dome', ...DOME);
    const solid = (p, n) => { const vao = gl.createVertexArray(), put = (d, i, k) => { gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(d), gl.STATIC_DRAW); gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, k, gl.FLOAT, false, 0, 0); }; gl.bindVertexArray(vao); put(p, 0, 3); put(n, 1, 3); const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf); [[2, 4, 0], [3, 4, 16], [4, 4, 32], [5, 2, 48]].forEach(([i, k, o]) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, k, gl.FLOAT, false, 56, o); gl.vertexAttribDivisor(i, 1); }); gl.bindVertexArray(null); return { vao, buf, v: p.length / 3, n: 0 }; };
    /** A turned solid: rings of radius and height, `k` sides, flat or smooth. */
    const turned = (rings, k, flat) => { const p = [], n = [], at = (r, y, a) => [Math.cos(a) * r, y, Math.sin(a) * r]; for (let j = 0; j + 1 < rings.length; j++) for (let i = 0; i < k; i++) { const [r0, y0] = rings[j], [r1, y1] = rings[j + 1], a = i / k * 6.2832 + .7854, b = (i + 1) / k * 6.2832 + .7854, q = [at(r0, y0, a), at(r1, y1, a), at(r1, y1, b), at(r0, y0, a), at(r1, y1, b), at(r0, y0, b)], t = V.norm([y1 - y0, r0 - r1, 0]), m = c => [Math.cos(c) * t[0], t[1], Math.sin(c) * t[0]], N = flat ? Array(6).fill(m((a + b) / 2)) : [a, a, b, a, b, b].map(m); q.forEach((x, z) => { p.push(...x); n.push(...N[z]); }); } return solid(p, n); };
    const arc = []; for (let i = 0; i <= 8; i++) { const a = i / 8 * Math.PI / 2; arc.push([Math.cos(a) * .5, Math.sin(a)]); }
    this.kit = { box: turned([[.7071, 0], [.7071, 1], [0, 1]], 4, true), tube: turned([[.5, 0], [.5, 1], [0, 1]], 18), spike: turned([[.5, 0], [.42, .3], [.2, .72], [0, 1]], 6, true), dome: turned(arc, 20), gem: turned([[.38, 0], [.5, .25], [.34, .82], [0, 1]], 6, true), tree: turned([[.09, 0], [.09, .22], [.5, .2], [.26, .62], [0, 1]], 6), stack: turned([[.5, 0], [.32, .55], [.36, 1], [0, 1]], 14) };
    this.ground = { vao: gl.createVertexArray(), p: gl.createBuffer(), i: gl.createBuffer(), n: 0 };
  }
  open(i, v) { if (!this.ready) this.make(); this.star = i; this.cam.yaw = .7; this.cam.dist = 42; this.cam.pitch = .24; this.shape(i, v.stars[i]); this.key = ''; this.update(v, true); }
  close() { this.star = null; }
  shape(i, s) {
    const L = this.L = LAND[s.throne ? 10 : s.biome], f = land(i * 3.7 + 1), F = this.height = (x, z) => { const r = Math.hypot(x, z), flat = smooth(23, 40, r), n = f(x * .045 + 40, z * .045 + 40) - .47, hills = smooth(48, 130, r); return flat * (n * 13 * L.rough + (f(x * .16, z * .16) - .5) * 2.2) + hills * Math.max(0, f(x * .022 + 9, z * .022 + 9) - .36) * 62 * L.rough; };
    const g = this.R.gl, P = new Float32Array((GRID + 1) ** 2 * 6), at = (a, b) => { const u = a / GRID * 2 - 1, w = b / GRID * 2 - 1; return [u * (.35 + .65 * u * u) * SIZE, w * (.35 + .65 * w * w) * SIZE]; }; let k = 0;
    for (let b = 0; b <= GRID; b++) for (let a = 0; a <= GRID; a++) { const [x, z] = at(a, b), y = F(x, z), e = .4, n = V.norm([F(x - e, z) - F(x + e, z), 2 * e, F(x, z - e) - F(x, z + e)]); P.set([x, y, z, ...n], k); k += 6; }
    const ix = new Uint32Array(GRID * GRID * 6); k = 0; for (let b = 0; b < GRID; b++) for (let a = 0; a < GRID; a++) { const q = b * (GRID + 1) + a, r = q + GRID + 1; ix.set([q, r, q + 1, q + 1, r, r + 1], k); k += 6; }
    g.bindVertexArray(this.ground.vao); g.bindBuffer(g.ARRAY_BUFFER, this.ground.p); g.bufferData(g.ARRAY_BUFFER, P, g.STATIC_DRAW); g.enableVertexAttribArray(0); g.vertexAttribPointer(0, 3, g.FLOAT, false, 24, 0); g.enableVertexAttribArray(1); g.vertexAttribPointer(1, 3, g.FLOAT, false, 24, 12); g.bindBuffer(g.ELEMENT_ARRAY_BUFFER, this.ground.i); g.bufferData(g.ELEMENT_ARRAY_BUFFER, ix, g.STATIC_DRAW); g.bindVertexArray(null); this.ground.n = ix.length;
  }
  /** Lay out everything the view says is there. New things rise out of the ground; what was already seen just stands. */
  update(v, first) {
    if (this.star == null) return; const i = this.star, s = v.stars[i]; this.v = v; this.s = s; const m = s.mine, own = s.owner !== NONE, e = own ? v.empires[s.owner] : null, race = e ? e.race : 0;
    const d = m && v.designs[m.build], building = !!(m && (m.alloc[0] > 0 || m.done > 1)), T = { homes: own && s.pop ? clamp(Math.ceil(s.pop / 2.1), 1, 74) : 0, works: own ? clamp(Math.ceil(s.fac / 6), 0, 56) : 0, silos: clamp(Math.floor(s.bases), 0, 18), labs: m ? clamp(Math.round(m.research / 9), 0, 9) : 0, yard: building ? 1 : 0 };
    this.terra = clamp((m ? m.terra : 0) / 55, 0, 1); this.smog = m ? clamp(m.waste / 40 + (m.net * m.alloc[3] / 100 + .3 < m.clean ? .25 : 0), 0, 1) : 0; this.T = T; this.job = building && d ? { hull: d.hull, done: clamp(m.done / d.cost, .02, 1), model: d.special === 'Colony' ? 'colony' : `${['terran', 'vrakh', 'syllith', 'aethari'][race]}_${['small', 'medium', 'large', 'huge'][d.hull]}` } : null;
    this.team = e ? hex(this.on.color(s.owner)) : [.3, .3, .3]; this.shieldOn = own ? s.pshield : 0; this.fleets = v.fleets.filter(f => f.at === i && f.dest === SPACE).slice(0, 4);
    const key = JSON.stringify([T, this.terra.toFixed(2), race, s.owner]); if (key === this.key) return; this.key = key;
    const was = this.seen.get(i) || new Map(), now = new Map(), sets = {}, R = this.R; for (const k in this.kit) sets[k] = [];
    const H = (a, b = 0) => { const n = Math.sin((a + 1) * 91.7 + b * 47.3 + i * 13.1) * 43758.5453; return n - Math.floor(n); }; let late = 0;
    const put = (id, kind, x, z, size, col, lit = 0, style = 1, turn = 0, y = null) => { let born = was.get(id); if (born == null) born = first && !this.seen.has(i) ? -9 : R.time + .15 + Math.min(late++ * .05, 2.5); now.set(id, born); sets[kind].push(x, y ?? Math.max(0, this.height(x, z)) - .05, z, turn, ...size, born, ...col, lit, style, H(id.length, late) * 50); };
    const tint = (c, k = .12) => V.mix(c, this.team, k), wall = [[.24, .27, .32], [.17, .11, .09], [.22, .22, .13], [.27, .24, .36]][race], form = ['box', 'spike', 'dome', 'gem'][race];
    // Homes spiral out from the centre, tallest in the middle.
    for (let k = 0; k < T.homes; k++) { const r = 1.9 + Math.sqrt(k) * 1.28, a = k * 2.39996, gx = Math.round(Math.cos(a) * r / 2.35) * 2.35, gz = Math.round(Math.sin(a) * r / 2.35) * 2.35, x = Math.cos(a) * r, z = Math.sin(a) * r, tall = (1.2 + 6.4 * Math.exp(-r * r / 34) * (.35 + Math.min(s.pop, 160) / 130)) * (.65 + .7 * H(k)), w = .95 + .55 * H(k, 2); void gx; void gz; put(`h${k}`, race === 2 && k % 3 === 0 ? 'tube' : form, x, z, race === 2 ? [w * 1.5, tall * .55, w * 1.5] : race === 1 ? [w * 1.35, tall * 1.25, w * 1.35] : [w, tall, w * (.8 + .4 * H(k, 5))], tint(V.mul(wall, .75 + .5 * H(k, 3)), .1), .85, 0, race === 0 ? 0 : H(k, 4) * 6); if (race === 0 && tall > 4) put(`m${k}`, 'tube', x, z, [.07, 1.6, .07], [.6, .6, .65], 0, 1, 0, tall); }
    // Factory rows with cooling towers.
    for (let k = 0; k < T.works; k++) { const c = k % 8, q = Math.floor(k / 8), x = WORKS[0] - 7 + c * 2.0 + q * .4, z = WORKS[1] - 9 + q * 2.6, b = 0.7 + .7 * H(k, 7); if (Math.hypot(x, z) < 1.9 + Math.sqrt(T.homes) * 1.28 + 1) { /* The town has grown this far: build upward behind it instead. */ } const X = x + Math.max(0, Math.sqrt(T.homes) * 1.28 - 5) * .8; put(`f${k}`, 'box', X, z, [1.7, b, 2.0], tint([.15, .14, .14], .08), .7, 1); if (k % 2 === 0) put(`c${k}`, 'stack', X + .35, z - .4, [.62, b + 1.7 + H(k, 9), .62], [.22, .20, .19], .3, 1); }
    this.stacks = []; for (let k = 0; k < sets.stack.length; k += 14) this.stacks.push([sets.stack[k], sets.stack[k + 1] + sets.stack[k + 5], sets.stack[k + 2]]);
    // The shipyard: a slip between gantries.
    if (T.yard) { const [x, z] = YARD, L = 5 + (this.job.hull) * 1.1; put('y0', 'box', x, z, [L * 2.1, .25, 7.4], [.16, .17, .2], 0, 1); for (let k = -1; k <= 1; k++) for (const q of [-1, 1]) { put(`y${k}${q}`, 'box', x + k * L * .8, z + q * 3.3, [.35, 6.2, .35], [.62, .40, .10], .4, 1); } for (let k = -1; k <= 1; k++) put(`yb${k}`, 'box', x + k * L * .8, z, [.4, .4, 7.2], [.62, .40, .10], .6, 1, 0, 6); put('yc', 'box', x - L * 1.25, z + 4.6, [2.6, 2.2, 1.8], tint([.4, .42, .46], .2), .8, 0); }
    // Research domes, then missile silos on the outer ring.
    for (let k = 0; k < T.labs; k++) { const x = -5 - (k % 3) * 3.4, z = -14.5 - Math.floor(k / 3) * 3.6; put(`l${k}`, 'dome', x, z, [2.5, 1.35, 2.5], [.26, .46, .72], .8, 2); put(`lb${k}`, 'tube', x, z, [2.8, .35, 2.8], [.4, .42, .46], 0, 1); }
    for (let k = 0; k < T.silos; k++) { const a = 2.3 + k * .31, r = 24.5 + (k % 2) * 2.2, x = Math.cos(a) * r, z = Math.sin(a) * r, y = Math.max(0, this.height(x, z)); put(`b${k}`, 'tube', x, z, [2.1, .5, 2.1], [.25, .27, .29], .5, 1, 0, y); put(`bm${k}`, 'spike', x, z, [.62, 2.5, .62], tint([.75, .74, .7], .25), 0, 1, 0, y + .3); }
    if (s.throne) for (let k = 0; k < 90; k++) { const a = H(k) * 6.28, r = 26 + H(k, 3) * 80, x = Math.cos(a) * r, z = Math.sin(a) * r; put(`o${k}`, 'gem', x, z, [2.2 + 3 * H(k, 5), 8 + 34 * H(k, 6) ** 2, 2.2 + 3 * H(k, 5)], [.05, .05, .06], .5, 0, H(k, 8) * 6); }
    // Terraforming spreads forests, even where nothing could live.
    const green = Math.min(1.6, this.L.green + this.terra * (this.L.green > .5 ? .5 : 1)), sea = this.sea(); for (let k = 0; k < green * 1500; k++) { const a = H(k, 21) * 6.283, r = 17 + 62 * H(k, 22) ** .8, x = Math.cos(a) * r, z = Math.sin(a) * r, y = this.height(x, z); if (y < sea.level + .3 || y > 9 || Math.hypot(x - WORKS[0], z - WORKS[1]) < 13 || Math.hypot(x - YARD[0], z - YARD[1]) < 11 || (r < 29 && T.silos && Math.atan2(z, x) > 2)) continue; const w = .5 + .45 * H(k, 24); put(`t${k}`, 'tree', x, z, [w, .8 + 1.0 * H(k, 25), w], V.mix([.035, .10, .03], [.11, .16, .04], H(k, 26)), 0, 3, H(k, 27) * 6); }
    const gl = R.gl; for (const k in this.kit) { const q = this.kit[k]; q.n = sets[k].length / 14; gl.bindBuffer(gl.ARRAY_BUFFER, q.buf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(sets[k]), gl.DYNAMIC_DRAW); } this.seen.set(i, now);
  }
  /** Terraforming thaws ice and fills dry basins once it is well under way. */
  sea() { const L = this.L, t = this.terra; if (L.sea === 4 && t > .3 || L.sea === 3 && t > .7) return { kind: 1, level: L.level }; if (!L.sea && t > .35 && L !== LAND[10]) return { kind: 1, level: -2.6 + t * 1.5 }; return { kind: L.sea, level: L.level }; }
  bind(el) {
    let d = null; el.addEventListener('pointerdown', e => { if (this.active) { d = [e.clientX, e.clientY]; el.setPointerCapture(e.pointerId); this.idle = -8; } }); el.addEventListener('pointerup', () => { d = null; }); el.addEventListener('pointercancel', () => { d = null; });
    el.addEventListener('pointermove', e => { if (!this.active) return; el.style.cursor = d ? 'grabbing' : 'grab'; if (!d) return; this.cam.yaw -= (e.clientX - d[0]) * .005; this.cam.pitch = clamp(this.cam.pitch + (e.clientY - d[1]) * .004, .07, 1.2); this.idle = -8; d = [e.clientX, e.clientY]; });
    el.addEventListener('wheel', e => { if (this.active) { e.preventDefault(); this.cam.dist = clamp(this.cam.dist * Math.exp(clamp(e.deltaY, -80, 80) * .002), 16, 80); } }, { passive: false });
  }
  frame(t, dt) {
    const R = this.R, gl = R.gl, L = this.L, c = this.cam, s = this.s; this.idle = (this.idle || 0) + dt; if (this.idle > 0) c.yaw += dt * .025;
    // A slow day: low sun, dusk, then a short night full of lit windows.
    const day = t * .045 + .6 + this.star, up = .24 + .62 * Math.sin(day), az = -.45 + .5 * Math.sin(day * .37), sun = V.norm([Math.cos(az), Math.max(up, .07), Math.sin(az)]), light = smooth(-.24, .12, up), night = 1 - light, warm = 1 - smooth(.05, .4, up), hue = HUES[s.hue] || [1, 1, 1];
    const g = Math.min(1, this.terra), earth = LAND[0], mixed = (a, b, k) => V.mix(a, b, g * k), dim = .05 + .5 * light, sky = V.mul(mixed(L.sky, earth.sky, L.green > .5 ? 0 : .6), dim), air = V.mul(V.mix(mixed(L.air, earth.air, L.green > .5 ? 0 : .55), [.95, .52, .28], warm * .45 * light * (L.haze > .005 ? 1 : .1)), dim), sunC = V.mul(V.mix(hue, [1, .55, .28], warm * .6), 1.75 * light), sea = this.sea();
    const at = [0, 2.2, 0], cp = Math.cos(c.pitch), eye = [at[0] + Math.sin(c.yaw) * cp * c.dist, at[1] + Math.sin(c.pitch) * c.dist, at[2] + Math.cos(c.yaw) * cp * c.dist]; eye[1] = Math.max(eye[1], this.height(eye[0], eye[2]) + 1.6, sea.level + 1.4);
    // Shift the city left of the open side panel.
    const side = V.norm(V.cross(V.sub(at, eye), [0, 1, 0])), off = R.canvas.clientWidth > 900 ? c.dist * .13 : 0; R.camera(V.add(eye, V.mul(side, off)), V.add(at, V.mul(side, off)), .8, .25, 420); R.fringe = 0; R.sun = sun; R.sunC = V.mul(sunC, .6); R.amb = V.add(V.mul(sky, .3), V.mul(air, .3));
    const W = { VP: R.VP, eye: R.eye, sun, sunC, sky, airC: air, time: t, smog: this.smog, haze: L.haze, night };
    gl.depthMask(false); gl.bindVertexArray(R.empty); R.use('s_sky', { ...W, R: R.R, F: R.F, cover: L.haze < .005 ? g * .7 : .55 + this.smog * .4 }); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.depthMask(true); gl.disable(gl.CULL_FACE);
    const n = this.T.homes, city = n ? 3.2 + Math.sqrt(n) * 1.34 : 0, [g0, g1, g2] = L.g; R.use('s_ground', { ...W, g0: mixed(g0, earth.g[0], .5), g1: mixed(g1, earth.g[1], .6), g2, lush: [.07, .15, .035], team: this.team, green: clamp(L.green * .75 + g * .9, 0, 1), city, seed: this.star * 1.7, level: sea.level, liquid: sea.kind }); gl.bindVertexArray(this.ground.vao); gl.drawElements(gl.TRIANGLES, this.ground.n, gl.UNSIGNED_INT, 0);
    if (sea.kind) { R.use('s_sea', { ...W, level: sea.level, liquid: sea.kind }); gl.bindVertexArray(R.plane); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); }
    const draw = (shade, skip) => { R.use('s_built', { ...W, shade }); for (const k in this.kit) { const q = this.kit[k]; if (!q.n || k === skip) continue; gl.bindVertexArray(q.vao); gl.drawArraysInstanced(gl.TRIANGLES, 0, q.v, q.n); } };
    // Shadows fall on the flat city ground; the depth test keeps overlapping ones from doubling.
    if (light > .15 && sun[1] > .1) { gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthFunc(gl.LESS); draw(1, 'tree'); gl.disable(gl.BLEND); }
    draw(0); gl.enable(gl.CULL_FACE);
    if (this.job) { const m = R.mesh[this.job.model]; if (m) { const k = (4.4 + this.job.hull * 1.2) / m.radius * .8, p = [YARD[0], 2.7, YARD[1]]; R.ship(this.job.model, M.trs(p, 0, 0, 0, k), { team: this.team, det: .5, dead: 1 - this.job.done * .94 - .03, glow: .3 }); if (Math.random() < dt * 14) this.spark = { p: V.add(p, [(Math.random() - .5) * 7, Math.random() * 2 - .5, (Math.random() - .5) * 3]), t: .22 }; if (this.spark?.t > 0) { this.spark.t -= dt; R.sprite(this.spark.p, .5 + Math.random() * .7, [2.4, 3.4, 6]); } } }
    // Chimney smoke, thicker when the world is dirty.
    this.stacks.forEach((q, k) => { for (let j = 0; j < 5; j++) { const u = (t * .13 + j / 5 + k * .37) % 1, b = 1 - u, w = .16 + this.smog * .4; R.sprite([q[0] + u * u * 3.2, q[1] + u * 4.6, q[2] + Math.sin(k + u * 3) * .4], .35 + u * 1.7, V.mul(V.mix(air, [.12, .10, .08], .35 + this.smog * .5), b * w), b * w, k + u * 2, (k * 5 + j) % 16); } });
    if (night > .1) for (let k = 0; k < this.T.silos; k++) { const a = 2.3 + k * .31, r = 24.5 + (k % 2) * 2.2; R.sprite([Math.cos(a) * r, Math.max(0, this.height(Math.cos(a) * r, Math.sin(a) * r)) + 3, Math.sin(a) * r], .5, V.mul([4, .4, .2], night * (.5 + .5 * Math.sin(t * 2 + k)))); }
    // Our ships overhead, and traffic between town and orbit.
    this.fleets.forEach((f, k) => { const e = this.v.empires[f.owner], race = ['terran', 'vrakh', 'syllith', 'aethari'][e.race]; let hull = 0; f.ships.forEach((q, j) => { if (q) hull = Math.max(hull, f.owner === this.v.me ? this.v.designs[j].hull : j); }); const id = `${race}_${['small', 'medium', 'large', 'huge'][hull]}`, m = R.mesh[id]; if (m) R.ship(id, M.trs([-22 + k * 17, 17 + k * 3, -34 - k * 8], .5 + t * .01, 0, 0, (3.2 + hull * 1.5) / m.radius), { team: hex(this.on.color(f.owner)), det: .4, glow: 1.2 }); });
    if (n > 3) for (let k = 0; k < Math.min(6, 1 + n / 12); k++) { const u = (t * .06 + k * .29) % 1, a = k * 2.1, p = [Math.cos(a) * (3 + u * 34), 3 + u * u * 34, Math.sin(a) * (3 + u * 34)]; if (R.mesh.transport) R.ship('transport', M.trs(p, -a, .5 * u, 0, .55 / R.mesh.transport.radius), { team: this.team, det: 1, glow: 2 }); R.sprite(p, .6, [1.4, 2.2, 4]); }
    R.flush(); if (this.shieldOn) R.soft(() => { R.use('s_dome', { VP: R.VP, eye: R.eye, time: t, rad: 34, power: .4 + this.shieldOn * .04 }); gl.bindVertexArray(R.sphere.vao); gl.drawElements(gl.TRIANGLES, R.sphere.n, gl.UNSIGNED_INT, 0); });
  }
}
