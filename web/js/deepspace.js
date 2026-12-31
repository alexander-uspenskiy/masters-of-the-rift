// The deep background of the star map: nebulas baked once per galaxy, crisp stars and far galaxies drawn live.
import { V, NOISE } from './gl.js';

const CUBE = `const int FACES=6;vec3 face(int f,vec2 p){return normalize(f==0?vec3(1,-p.y,-p.x):f==1?vec3(-1,-p.y,p.x):f==2?vec3(p.x,1,p.y):f==3?vec3(p.x,-1,-p.y):f==4?vec3(p.x,-p.y,1):vec3(-p.x,-p.y,-1));}`;
const PROGRAMS = {
  // One tile of one cube face. Colours are stored as square roots to keep the dark end smooth.
  nebula: [null, `out vec4 o;uniform float size,seed;uniform int side;uniform vec3 A,B,C,band;${NOISE}${CUBE}
  float ridge(vec3 p,int n){float s=0.,a=.5;for(int i=0;i<n;i++){float v=1.-abs(vn(p)*2.-1.);s+=a*v*v;p=p*2.07+vec3(5.3,11.9,3.1);a*=.52;}return s;}
  void main(){vec3 d=face(side,gl_FragCoord.xy/size*2.-1.);vec3 p=d*1.75+vec3(seed*7.3,seed*3.1,seed*5.7);
  vec3 q=vec3(fbm(p,5),fbm(p+vec3(5.2,1.3,8.1),5),fbm(p+vec3(9.7,4.4,2.6),5))-.48;
  float n=fbm(p*1.15+q*2.6,7);float e=dot(d,band)+q.x*.35;float river=exp(-e*e*14.);
  float body=smoothstep(.36,.72,n+river*.08);float thread=ridge(p*5.6+q*3.4,6);float fil=ridge(p*2.1+q*2.2,7);float fine=fbm(p*7.+q*5.,5);
  float dust=smoothstep(.43,.66,fbm(p*2.6-q*3.1+3.7,7))*(.35+.65*river);
  vec3 c=mix(A,B,smoothstep(-.10,.13,q.y));c=mix(c,C,smoothstep(.02,.20,q.z)*.85);
  float lit=body*(.13+1.0*pow(fil,2.2)+.75*pow(thread,3.2)*fil)*(.45+1.1*fine);
  vec3 s=c*lit;s+=mix(c,vec3(1.,.93,.85),.35)*pow(body*fil,3.)*(.7+1.3*thread);
  s+=mix(vec3(.34,.36,.50),vec3(.55,.42,.32),smoothstep(.3,.7,fine))*river*(.05+.17*fine*fine);
  s+=A*.018;s*=1.-.88*dust;
  // Star clouds too far away to resolve.
  float g=h31(floor(d*size*.55)+seed);s+=vec3(.8,.87,1.)*pow(g,26.)*river*(1.-dust)*.32;
  o=vec4(sqrt(clamp(s*.75,0.,1.)),1);}`],
  space: [null, `in vec2 u;out vec4 o;uniform mat3 R;uniform vec2 F;uniform vec3 shift;uniform samplerCube C;uniform float gain,time,pix;${NOISE}
  void main(){vec3 d=normalize(normalize(R*vec3(u*F,-1.))+shift);vec3 c=texture(C,d).rgb;c*=c*gain;float cloud=clamp(max(c.r,max(c.g,c.b))*2.5,0.,1.);
  for(int k=0;k<4;k++){float s=k==0?26.:k==1?62.:k==2?120.:215.;vec3 i=floor(d*s);float r=h31(i+float(k)*7.7);float cut=k==0?.90:k==1?.90:k==2?.86-.1*cloud:.80-.2*cloud;if(r<cut)continue;
   vec3 P=i+.5+(vec3(h31(i+1.3),h31(i+5.1),h31(i+9.7))-.5)*.7;P=normalize(P);float m=(r-cut)/(1.-cut);
   // Skip a star whose disc would be sliced by its cell, so that none is ever cut in half.
   float rad=(k==0?.95+.55*m*m:k==1?.75+.35*m:.60+.2*m);vec3 z=abs(P*s-i-.5);if(max(z.x,max(z.y,z.z))>.5-rad*3.*pix*s)continue;
   float t=h31(i+2.9);vec3 tint=t<.18?vec3(1.,.55,.33):t<.36?vec3(1.,.82,.55):t<.68?vec3(1.,.97,.92):vec3(.58,.75,1.);
   vec3 v=P-d;float x=length(v)/(pix*rad);float tw=.88+.12*sin(time*(.6+m*1.7)+r*900.);
   c+=tint*tw*(k==0?.38+.75*m*m:k==1?.24+.36*m:k==2?.13+.2*m:.07+.12*m)*exp(-x*x*.9);}
  o=vec4(c,1);}`],
  galaxy: [`layout(location=0)in vec2 q;uniform mat4 VP;uniform vec3 at,X,Y;out vec2 u;void main(){u=q;gl_Position=VP*vec4(at+X*q.x+Y*q.y,1);gl_Position.z=gl_Position.w*.99998;}`,
  `in vec2 u;out vec4 o;uniform float seed,tilt,wind,arms,gain;uniform int kind;uniform vec3 hot,cool;${NOISE}
  void main(){float edge=smoothstep(1.,.62,length(u));vec3 c;
  if(kind==1){float r=length(u*vec2(1.,1./tilt));c=hot*(exp(-r*7.)*.9+.06/(r*r*40.+.05)*.6)*edge;}
  else if(kind==2){float y=abs(u.y);float h=.030+.045*exp(-u.x*u.x*22.);float n=fbm(vec3(u.x*9.,u.y*42.,seed),5);
   float disc=exp(-y/h)*exp(-abs(u.x)*3.4);float bulge=exp(-length(u*vec2(1.,1.5))*13.);float lane=smoothstep(.020+.012*n,.004,abs(u.y+.006+(n-.5)*.03))*smoothstep(.75,.1,abs(u.x));
   c=(mix(cool,hot,exp(-abs(u.x)*7.))*disc*(.5+n)*1.1+hot*bulge*1.3)*(1.-.86*lane)*edge;}
  else{vec2 v=vec2(u.x,u.y/tilt);float r=length(v);float a=atan(v.y,v.x);float n=fbm(vec3(v*5.5,seed),6),m=fbm(vec3(v*15.,seed+4.),5);
   float ph=arms*(a-wind*log(r+.045))+(n-.5)*3.1;float w=.5+.5*cos(ph);float arm=pow(w,2.6);float lane=pow(.5+.5*cos(ph+1.15),7.);
   float disc=exp(-r*3.1);float core=exp(-r*r*150.)*1.5+exp(-r*13.)*1.0;
   c=mix(hot,cool,smoothstep(.03,.38,r))*disc*(.13+1.55*arm*(.25+1.25*m*m*2.));
   c*=1.-.72*lane*smoothstep(.05,.14,r)*(.4+n);
   float knot=smoothstep(.62,.80,fbm(vec3(v*24.,seed+9.),4))*arm*smoothstep(.1,.2,r);c+=vec3(1.,.28,.42)*knot*disc*2.4;
   float sp=h31(vec3(floor(v*150.),seed));c+=cool*smoothstep(.975,1.,sp)*arm*disc*1.7;c+=hot*core;c*=edge*smoothstep(1.,.55,r);}
  o=vec4(c*gain,0.);}`],
  // A sun: a sharp, boiling disc, a thin bright rim, a tight corona and fine spikes.
  sun: [`layout(location=0)in vec2 q;layout(location=1)in vec4 p;layout(location=2)in vec4 c;layout(location=3)in vec2 r;
  uniform mat4 VP;uniform vec3 X,Y;out vec2 u;out vec4 C;flat out vec2 s;void main(){u=q*8.;C=c;s=r;gl_Position=VP*vec4(p.xyz+(X*q.x+Y*q.y)*p.w*8.,1);}`,
  `in vec2 u;in vec4 C;flat in vec2 s;out vec4 o;uniform float time;${NOISE}
  void main(){float d=length(u),w=max(fwidth(d),1e-4);float disc=smoothstep(1.+w*.7,1.-w*.7,d);vec3 c=vec3(0);float lum=C.a;
  if(d<1.+w){float z=sqrt(max(0.,1.-d*d));vec3 n=vec3(u,z);float g=fbm(n*3.6+vec3(s.x*9.,time*.10,time*.06),5);float f=fbm(n*9.+vec3(time*.14,s.x*5.,0.),4);
   float limb=.42+.58*z;float spot=smoothstep(.34,.26,g);vec3 hot=mix(C.rgb,vec3(1.,.97,.90),.10+.42*z*z*z);
   float near=smoothstep(.16,.045,w);float gr=mix(.78,.30+.70*smoothstep(.22,.72,g*.65+f*.35),near);c=mix(C.rgb*C.rgb*.9,hot,gr*.75+.25*z)*limb*(.55+.75*gr)*(1.-spot*.35*near)*1.5*lum;c+=C.rgb*pow(1.-z,2.5)*.6*lum;}
  float x=max(d-1.,0.);float an=atan(u.y,u.x);float fl=.75+.5*vn(vec3(cos(an)*2.6+s.x*3.,sin(an)*2.6,time*.22));
  vec3 halo=C.rgb*(exp(-x*2.7)*.62*fl+exp(-x*.85)*.10)*lum;
  vec2 b=abs(u);float sp=exp(-b.x/max(w*.8,.035))*exp(-b.y*.95/s.y)+exp(-b.y/max(w*.8,.035))*exp(-b.x*.95/s.y);halo+=mix(C.rgb,vec3(1),.45)*sp*.75*lum*step(.01,s.y);
  halo*=smoothstep(8.,5.,d);o=vec4(mix(halo,c,disc),disc);}`],
};

// Deep blue, rose and teal; each galaxy gets one of these.
const PALETTES = [
  [[.05, .13, .42], [.44, .09, .30], [.05, .36, .40]], [[.10, .07, .40], [.50, .17, .07], [.08, .26, .50]],
  [[.03, .20, .34], [.30, .08, .46], [.48, .27, .08]], [[.12, .06, .32], [.07, .30, .46], [.52, .12, .22]],
];
/** Star classes from hot blue to cool red: colour, and the range of sizes seen in it. */
const CLASSES = [[[.22, .42, 1], .155, .215], [[.55, .76, 1], .125, .175], [[1, .92, .70], .110, .150], [[1, .68, .20], .100, .150], [[1, .38, .08], .095, .190], [[1, .16, .06], .075, .230]];
const rnd = n => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
export const sunOf = (s, i) => { const k = CLASSES[s.hue], a = rnd(i * 3.7 + s.x * 1.3); return { color: k[0], rad: (k[1] + (k[2] - k[1]) * a) * (s.throne ? 1.35 : 1), seed: rnd(i + s.y), spike: s.hue < 2 ? 2.2 : s.hue < 4 ? 1.5 : .9 }; };

const SIZE = 1536, TILE = 512;
export class DeepSpace {
  constructor(R) { this.R = R; for (const k in PROGRAMS) R.add(k, ...PROGRAMS[k]); this.suns = R.instances(10, 256, [[1, 4], [2, 4], [3, 2]]); this.key = null; this.shown = 0; }
  /** Start baking the sky for this galaxy. The same galaxy always gets the same sky. */
  open(key) {
    if (key === this.key) return; this.key = key; this.step = 0; this.shown = 0; this.seed = rnd(key) * 40;
    const r = k => rnd(key * .37 + k * 9.1), gl = this.R.gl; this.palette = PALETTES[Math.floor(r(1) * PALETTES.length)]; this.band = V.norm([r(2) - .5, .12 + r(3) * .25, .5 + r(4) * .5]);
    if (!this.cube) {
      this.cube = gl.createTexture(); gl.bindTexture(gl.TEXTURE_CUBE_MAP, this.cube); gl.texStorage2D(gl.TEXTURE_CUBE_MAP, 1, gl.RGB10_A2, SIZE, SIZE);
      for (const p of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_CUBE_MAP, p, gl.LINEAR); this.target = gl.createFramebuffer();
    }
    // Far galaxies: two near enough to admire, then smaller and smaller ones. The first sits in the opening view.
    const place = (yaw, down) => [Math.sin(yaw) * Math.cos(down), -Math.sin(down), -Math.cos(yaw) * Math.cos(down)]; this.far = [];
    for (let k = 0, tries = 0; k < 26 && tries < 400; tries++) {
      const big = k < 3, n = tries * 5.3 + 20, dir = k === 0 ? place((r(10) > .4 ? -1 : .8) * (.38 + r(5) * .2), .80 + r(11) * .16) : k === 1 ? place(1.9 + r(6), .75) : place(r(n) * 6.283, .15 + r(n + 1) * 1.3), size = k === 0 ? .15 : big ? .11 : k < 9 ? .028 + r(n + 2) * .026 : .009 + r(n + 2) * .012;
      if (k > 1 && this.far.some(g => V.dist(g.dir, dir) < g.size + size + .10)) continue;
      const kind = k < 2 ? 0 : [0, 0, 1, 2, 0][Math.floor(r(n + 3) * 5)], turn = r(n + 4) * 6.283, x = V.norm(V.cross(dir, [.3, .2, .9])), y = V.cross(dir, x), c = Math.cos(turn), s = Math.sin(turn);
      this.far.push({ dir, size, kind, X: V.add(V.mul(x, c), V.mul(y, s)), Y: V.add(V.mul(x, -s), V.mul(y, c)), tilt: kind === 1 ? .6 + r(n + 5) * .4 : .38 + r(n + 5) * .5, wind: 2.1 + r(n + 6) * 1.3, arms: 2 + (r(n + 7) > .75 ? 1 : 0), seed: r(n + 8) * 50, gain: k === 0 ? .62 : big ? .55 : .75, warm: r(n + 9) }); k++;
    }
  }
  /** Bake one tile per frame, so that opening a map never freezes the page. */
  bake() {
    const per = SIZE / TILE, all = 6 * per * per; if (this.step >= all) return; const gl = this.R.gl, side = Math.floor(this.step / (per * per)), k = this.step % (per * per), back = gl.getParameter(gl.FRAMEBUFFER_BINDING);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.target); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_CUBE_MAP_POSITIVE_X + side, this.cube, 0);
    gl.viewport(0, 0, SIZE, SIZE); gl.enable(gl.SCISSOR_TEST); gl.scissor(k % per * TILE, Math.floor(k / per) * TILE, TILE, TILE); gl.disable(gl.DEPTH_TEST); gl.bindVertexArray(this.R.empty);
    const [A, B, C] = this.palette; this.R.use('nebula', { size: SIZE, seed: this.seed, side, A, B, C, band: this.band }); gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.disable(gl.SCISSOR_TEST); gl.enable(gl.DEPTH_TEST); gl.bindFramebuffer(gl.FRAMEBUFFER, back); gl.viewport(0, 0, ...this.R.size); this.step++;
  }
  /** `shift` turns the sky a little as the map moves, which reads as distance. */
  draw(shift, dt) {
    const R = this.R, gl = R.gl; this.bake(); this.bake(); if (this.step >= 6 * (SIZE / TILE) ** 2) this.shown = Math.min(1, this.shown + dt * 1.4);
    gl.depthMask(false); gl.bindVertexArray(R.empty); R.use('space', { R: R.R, F: R.F, shift, C: this.cube, gain: .62 * this.shown, time: R.time, pix: 2 * R.F[1] / R.size[1] * Math.max(1, R.size[1] / 1100) }); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.depthMask(true);
    R.soft(() => { gl.bindVertexArray(R.plane); for (const g of this.far) { const at = V.norm(V.sub(g.dir, shift)), D = 200; R.use('galaxy', { VP: R.VP, at: V.add(R.eye, V.mul(at, D)), X: V.mul(g.X, g.size * D), Y: V.mul(g.Y, g.size * D), seed: g.seed, tilt: g.tilt, wind: g.wind, arms: g.arms, kind: g.kind, gain: g.gain, hot: V.mix([1, .80, .52], [1, .62, .36], g.warm), cool: V.mix([.42, .62, 1], [.62, .58, 1], g.warm) }); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); } });
  }
  sun(p, rad, col, lum, seed, spike) { const s = this.suns; if (s.n >= s.max) return; s.data.set([p[0], p[1], p[2], rad, col[0], col[1], col[2], lum, seed, spike], s.n++ * 10); }
  flush() { const s = this.suns, R = this.R, gl = R.gl; if (!s.n) return; R.soft(() => { gl.bindBuffer(gl.ARRAY_BUFFER, s.buf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, s.data, 0, s.n * s.stride); R.use('sun', { VP: R.VP, X: R.X, Y: R.Y, time: R.time }); gl.bindVertexArray(s.vao); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, s.n); s.n = 0; }); }
}
