// A small WebGL2 renderer: HDR target, bloom, PBR-ish ships, procedural planets, particles, beams.
import { file } from './files.js';
export const V = {
  add: (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]], sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]],
  mul: (a, k) => [a[0] * k, a[1] * k, a[2] * k], dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  len: a => Math.hypot(a[0], a[1], a[2]), norm(a) { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; },
  mix: (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t],
  dist: (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]),
};
export const M = {
  mul(a, b) { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3]; return o; },
  persp(fov, asp, n, f) { const t = 1 / Math.tan(fov / 2); return new Float32Array([t / asp, 0, 0, 0, 0, t, 0, 0, 0, 0, (f + n) / (n - f), -1, 0, 0, 2 * f * n / (n - f), 0]); },
  look(e, c, u) { const z = V.norm(V.sub(e, c)), x = V.norm(V.cross(u, z)), y = V.cross(z, x); return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -V.dot(x, e), -V.dot(y, e), -V.dot(z, e), 1]); },
  /** Yaw about +Y, then pitch about local Z, roll about local X. */
  trs(p, yaw, pitch, roll, s) {
    const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch), cr = Math.cos(roll), sr = Math.sin(roll);
    const X = [cy * cp, sp, -sy * cp], Y = [-cy * sp * cr + sy * sr, cp * cr, sy * sp * cr + cy * sr], Z = V.cross(X, Y);
    return new Float32Array([X[0] * s, X[1] * s, X[2] * s, 0, Y[0] * s, Y[1] * s, Y[2] * s, 0, Z[0] * s, Z[1] * s, Z[2] * s, 0, p[0], p[1], p[2], 1]);
  },
  at: (m, p) => [m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12], m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13], m[2] * p[0] + m[6] * p[1] + m[10] * p[2] + m[14]],
};
export const hex = (h, k = 1) => [1, 3, 5].map(i => (parseInt(h.slice(i, i + 2), 16) / 255) ** 2.2 * k);

export const NOISE = `
float h31(vec3 p){p=fract(p*vec3(.1031,.11369,.13787));p+=dot(p,p.yzx+19.19);return fract((p.x+p.y)*p.z);}
float vn(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*f*(f*(f*6.-15.)+10.);
 return mix(mix(mix(h31(i),h31(i+vec3(1,0,0)),f.x),mix(h31(i+vec3(0,1,0)),h31(i+vec3(1,1,0)),f.x),f.y),
  mix(mix(h31(i+vec3(0,0,1)),h31(i+vec3(1,0,1)),f.x),mix(h31(i+vec3(0,1,1)),h31(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fbm(vec3 p,int o){float s=0.,a=.5;for(int i=0;i<o;i++){s+=a*vn(p);p=p*2.03+vec3(17.1,3.7,9.2);a*=.5;}return s;}`;

const SRC = {
  sky: [`out vec2 u;void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2)*2.-1.;u=p;gl_Position=vec4(p,.99999,1);}`,
  `in vec2 u;out vec4 o;uniform mat3 R;uniform vec2 F;uniform sampler2D T;uniform float gain,time;uniform vec3 sun,sunC;${NOISE}
  void main(){vec3 d=normalize(R*vec3(u*F,-1.));vec2 q=vec2(atan(d.z,d.x)/6.2831853+.5,acos(clamp(d.y,-1.,1.))/3.14159265);
  vec2 dx=dFdx(q),dy=dFdy(q);if(abs(dx.x)>.5)dx.x=0.;if(abs(dy.x)>.5)dy.x=0.;
  vec3 c=pow(textureGrad(T,q,dx,dy).rgb,vec3(2.2))*gain;
  for(int k=0;k<3;k++){float s=90.+float(k)*110.;vec3 g=d*s,i=floor(g);float r=h31(i+float(k)*7.);if(r>.985){vec3 f=fract(g)-.5;
   vec3 off=(vec3(h31(i+1.3),h31(i+5.1),h31(i+9.7))-.5)*.6;float m=length(f-off);float tw=.75+.25*sin(time*(1.+r*3.)+r*900.);
   vec3 tint=mix(vec3(1.,.72,.5),vec3(.6,.8,1.),h31(i+2.));c+=tint*tw*smoothstep(.16,.0,m)*(r-.985)*90.;}}
  float s=max(dot(d,sun),0.);c+=sunC*(pow(s,2600.)*30.+pow(s,220.)*1.2+pow(s,14.)*.12);
  o=vec4(c,1);}`],
  ship: [`layout(location=0)in vec3 p;layout(location=1)in vec3 n;layout(location=2)in vec4 c;layout(location=3)in vec4 m;
  uniform mat4 VP,W;out vec3 wp,wn,op,on;out vec4 C,S;void main(){vec4 q=W*vec4(p,1);wp=q.xyz;wn=mat3(W)*n;op=p;on=n;C=c;S=m;gl_Position=VP*q;}`,
  `in vec3 wp,wn,op,on;in vec4 C,S;out vec4 o;uniform vec3 eye,sun,sunC,amb,team;uniform sampler2D H;uniform float det,flash,dead,glow,ghost;${NOISE}
  void main(){float edge=0.;if(dead>0.){float n=fbm(op*5.,4);if(n<dead*1.1-.05)discard;edge=smoothstep(.09,0.,n-(dead*1.1-.05));}
  vec3 N=normalize(wn),E=normalize(eye-wp),L=sun,h=normalize(E+L);vec3 b=abs(on);b/=b.x+b.y+b.z;
  vec3 t=texture(H,op.zy*det).rgb*b.x+texture(H,op.xz*det).rgb*b.y+texture(H,op.xy*det).rgb*b.z;
  vec3 a=pow(C.rgb,vec3(2.2));a=mix(a,team*(.35+a),S.a*.85);a*=(.72+.5*t.g)*(1.-.55*t.r);
  float met=S.r,ro=clamp(S.g+(t.b-.5)*.35,.12,1.),ao=S.b;
  float nl=max(dot(N,L),0.),nv=max(dot(N,E),1e-3),nh=max(dot(N,h),0.);
  float A=ro*ro,D=A*A/(3.1416*pow(nh*nh*(A*A-1.)+1.,2.)),k=(ro+1.)*(ro+1.)/8.,G=1./((nl*(1.-k)+k)*(nv*(1.-k)+k)*4.);
  vec3 F0=mix(vec3(.04),a,met),F=F0+(1.-F0)*pow(1.-max(dot(E,h),0.),5.);
  vec3 c=(a*(1.-met)/3.1416+F*min(D*G,24.))*nl*sunC*3.;
  float up=N.y*.5+.5;vec3 rf=reflect(-E,N);
  c+=ao*(a*(1.-met*.7)*amb*(.4+.6*up)+F0*amb*(1.2-ro)*(1.+rf.y)*.9);
  c+=amb*pow(1.-nv,3.)*.9*ao;
  float e=C.a;c+=pow(C.rgb,vec3(2.2))*e*7.*glow;
  c+=vec3(1.,.55,.25)*flash*(.3+pow(1.-nv,2.)*2.);c+=vec3(4.,1.4,.3)*edge*3.;
  o=vec4(c,1.);if(ghost>0.)o=vec4(mix(c,team*2.,.4)*ghost,ghost);}`],
  planet: [`layout(location=0)in vec3 p;uniform mat4 VP;uniform vec3 at;uniform float rad;out vec3 n,wp;void main(){n=p;wp=at+p*rad;gl_Position=VP*vec4(wp,1);}`,
  `in vec3 n,wp;out vec4 o;uniform vec3 eye,sun,sunC,atmC;uniform float spin,seed,time,city,shell,air;uniform int kind;${NOISE}
  vec3 ramp(float h,vec3 a,vec3 b,vec3 c,vec3 d){return h<.33?mix(a,b,h/.33):h<.66?mix(b,c,(h-.33)/.33):mix(c,d,(h-.66)/.34);}
  void main(){vec3 N=normalize(n),E=normalize(eye-wp);float nv=dot(N,E);
  if(shell>0.){float r=pow(clamp(1.-abs(nv),0.,1.),shell>1.5?2.:3.2);float l=clamp(dot(N,sun)*.6+.45,0.,1.);
   float rim=smoothstep(0.,.35,abs(nv));o=vec4(atmC*rim*(1.-abs(nv))*l*2.2*air,0.);return;}
  float cs=cos(spin),sn=sin(spin);vec3 p=vec3(N.x*cs-N.z*sn,N.y,N.x*sn+N.z*cs);vec3 q=p*2.1+seed*13.7;
  float w=fbm(q*1.3+4.,4);float h=fbm(q+w*1.1,6);float eps=.012;vec3 tx=normalize(cross(p,vec3(.01,1,.02))),ty=cross(p,tx);
  float hx=fbm((p+tx*eps)*2.1+seed*13.7+w*1.1,6),hy=fbm((p+ty*eps)*2.1+seed*13.7+w*1.1,6);
  float lat=abs(p.y);float hh=smoothstep(.28,.72,h);vec3 c;float sea=0.,cloud=0.,bump=1.;vec3 em=vec3(0);
  if(kind<=2){float lvl=kind==0?.47:kind==1?.6:.4;sea=smoothstep(lvl+.012,lvl-.012,h);float m=fbm(q*2.7+9.,4);
   vec3 g=kind==2?mix(vec3(.02,.10,.02),vec3(.07,.16,.03),m):mix(vec3(.05,.12,.03),vec3(.26,.21,.10),smoothstep(.4,.62,m));
   vec3 land=mix(g,vec3(.34,.30,.27),smoothstep(lvl+.12,lvl+.24,h));vec3 wat=mix(vec3(.004,.02,.07),vec3(.01,.10,.16),smoothstep(lvl-.14,lvl,h));
   c=mix(land,wat,sea);float ice=smoothstep(.80,.88,lat+(m-.5)*.25);c=mix(c,vec3(.8,.86,.92),ice);sea*=1.-ice;cloud=.95;bump=1.-sea;}
  else if(kind==3){c=ramp(hh,vec3(.16,.10,.05),vec3(.30,.20,.09),vec3(.22,.19,.08),vec3(.45,.36,.24));cloud=.45;}
  else if(kind==4){float d=sin((p.y*22.+w*9.))*.5+.5;c=mix(vec3(.42,.24,.09),vec3(.62,.42,.19),d*.5+hh*.5);cloud=.2;}
  else if(kind==5){c=ramp(hh,vec3(.10,.095,.09),vec3(.2,.19,.18),vec3(.28,.26,.25),vec3(.42,.4,.38));vec3 g=q*3.,i=floor(g);
   float cr=1.;for(int a=-1;a<=1;a++)for(int b=-1;b<=1;b++)for(int d=-1;d<=1;d++){vec3 s=i+vec3(a,b,d);vec3 z=s+vec3(h31(s),h31(s+3.),h31(s+7.));cr=min(cr,length(g-z)/(.3+.5*h31(s+11.)));}
   c*=mix(.45,1.,smoothstep(.55,.95,cr))*(1.+.5*smoothstep(.12,0.,abs(cr-1.)));}
  else if(kind==6){c=ramp(hh,vec3(.30,.38,.48),vec3(.55,.63,.72),vec3(.78,.84,.9),vec3(.36,.34,.33));cloud=.5;}
  else if(kind==7){float cr=abs(fbm(q*2.6+w*2.,5)-.5);c=mix(vec3(.05,.035,.03),vec3(.14,.08,.06),hh);float l=smoothstep(.05,.0,cr);em=vec3(3.2,.62,.06)*l*(.7+.3*sin(time*.7+h*30.));cloud=.15;}
  else if(kind==8){c=ramp(hh,vec3(.10,.16,.03),vec3(.27,.32,.05),vec3(.42,.42,.12),vec3(.2,.26,.06));cloud=1.3;}
  else if(kind==9){c=ramp(hh,vec3(.12,.05,.16),vec3(.25,.12,.26),vec3(.36,.2,.22),vec3(.5,.36,.4));em=vec3(.5,.12,1.1)*pow(max(0.,1.-abs(h-.5)*9.),3.);cloud=.3;}
  else {vec3 g=p*7.;float cell=fbm(g+w*3.,5);c=mix(vec3(.02,.022,.03),vec3(.12,.10,.075),hh);float ln=smoothstep(.02,.0,abs(fract(cell*9.)-.5)-.0);em=vec3(1.5,.85,.25)*ln*.9*(.6+.4*sin(time*.5+cell*40.));cloud=.1;}
  vec3 nb=normalize(N-( (hx-h)*(tx.x*vec3(cs,0,-sn)+tx.y*vec3(0,1,0)+tx.z*vec3(sn,0,cs))+(hy-h)*(ty.x*vec3(cs,0,-sn)+ty.y*vec3(0,1,0)+ty.z*vec3(sn,0,cs)))/eps*.09*bump);
  float raw=dot(N,sun),nl=clamp(dot(nb,sun),0.,1.)*smoothstep(-.08,.12,raw);
  float cl=0.;if(cloud>0.){vec3 z=p*2.6+vec3(time*.006,0,seed*3.);float cw=fbm(z+fbm(z*2.,3)*1.6,5);cl=smoothstep(.52,.72,cw+(cloud-1.)*.12)*min(cloud,1.);}
  vec3 col=c*nl*sunC*1.15+c*.012;vec3 hv=normalize(sun+E);col+=sea*sunC*pow(max(dot(N,hv),0.),60.)*.45*step(0.,raw);
  float night=smoothstep(.12,-.18,raw);
  if(city>0.){float m=vn(p*24.+3.)*.6+vn(p*52.)*.4;float g=smoothstep(.62,.8,m*(.75+city*.35))*(1.-sea)*smoothstep(.95,.7,lat);em+=vec3(1.7,1.05,.45)*g*night*1.6;}
  vec3 cc=(kind==8?vec3(.55,.6,.2):vec3(.86))*clamp(raw*1.1+.08,0.,1.)*sunC*.95;col=mix(col,cc,cl*.9);col+=em*(1.-cl*.8);
  col+=atmC*pow(1.-clamp(nv,0.,1.),3.)*clamp(raw*.9+.25,0.,1.)*1.1*air;o=vec4(col,1);}`],
  sprite: [`layout(location=0)in vec2 q;layout(location=1)in vec4 p;layout(location=2)in vec4 c;layout(location=3)in vec2 r;
  uniform mat4 VP;uniform vec3 X,Y;out vec2 u;out vec4 C;flat out float f;void main(){float a=cos(r.x),b=sin(r.x);vec2 k=vec2(q.x*a-q.y*b,q.x*b+q.y*a)*p.w;u=q;C=c;f=r.y;gl_Position=VP*vec4(p.xyz+X*k.x+Y*k.y,1);}`,
  `in vec2 u;in vec4 C;flat in float f;out vec4 o;uniform sampler2D S;void main(){float d=length(u);
  if(f<15.5){vec2 g=vec2(mod(f,4.),floor(f/4.));vec4 t=texture(S,(g+u*.48+.5)/4.);float a=t.a;o=vec4(C.rgb*t.rgb*a,a*C.a);}
  else if(f<16.5){float g=max(0.,1.-d);o=vec4(C.rgb*(g*g*g+pow(g,9.)*2.),0.);}
  else if(f<17.5){float g=smoothstep(.085,.02,abs(d-.8));o=vec4(C.rgb*g,0.);}
  else if(f<18.5){float g=max(0.,1.-d);float k=pow(g,5.)*1.6+max(0.,.02/(abs(u.x)*7.+.02)*pow(max(0.,1.-abs(u.y)),6.)-.08)*.5+max(0.,.02/(abs(u.y)*7.+.02)*pow(max(0.,1.-abs(u.x)),6.)-.08)*.5;
   float core=smoothstep(.17,.10,d);o=vec4(C.rgb*k+mix(C.rgb,vec3(1.),.75)*core*2.2,0.);}
  else {float s=d*9.-atan(u.y,u.x)*2.;float g=max(0.,1.-d);o=vec4(C.rgb*(g*g*(.5+.5*sin(s))+smoothstep(.1,0.,abs(d-.24))*3.),smoothstep(.24,.2,d));}
  }`],
  beam: [`layout(location=0)in vec2 q;layout(location=1)in vec4 a;layout(location=2)in vec4 b;layout(location=3)in vec4 c;
  uniform mat4 VP;uniform vec3 eye;out vec2 u;out vec4 C;out float L;void main(){vec3 A=a.xyz,B=b.xyz,D=B-A;float t=q.x*.5+.5;vec3 p=A+D*t;vec3 s=normalize(cross(D,eye-p))*a.w;L=length(D);u=vec2(t,q.y);C=c;gl_Position=VP*vec4(p+s*q.y,1);}`,
  `in vec2 u;in vec4 C;in float L;out vec4 o;uniform float time;void main(){float v=abs(u.y);float e=smoothstep(0.,.04,u.x)*smoothstep(1.,.96,u.x);
  if(C.a<0.){float d=step(.5,fract(u.x*L*-C.a-time*.6));o=vec4(C.rgb*d*smoothstep(1.,.2,v),0.);return;}
  float g=pow(1.-v,3.)*.6+smoothstep(.22,.05,v)*2.2;g*=.85+.15*sin(u.x*L*3.-time*60.);o=vec4((C.rgb*g+vec3(1.)*smoothstep(.12,0.,v)*length(C.rgb)*.5)*mix(1.,e,.7)*C.a,0.);}`],
  shield: [`layout(location=0)in vec3 p;uniform mat4 VP;uniform vec3 at;uniform vec3 rad;out vec3 n,wp;void main(){n=p;wp=at+p*rad;gl_Position=VP*vec4(wp,1);}`,
  `in vec3 n,wp;out vec4 o;uniform vec3 eye,col,hit;uniform float t;void main(){vec3 N=normalize(n);float f=pow(1.-abs(dot(N,normalize(eye-wp))),2.);
  float d=distance(N,hit);float ring=smoothstep(.22,0.,abs(d-t*2.));vec3 g=abs(fract(N*9.)-.5);float hexy=smoothstep(.42,.5,max(g.x,max(g.y,g.z)));
  float k=(1.-t)*(ring*(.6+hexy)+f*.35+exp(-d*5.)*1.4*(1.-t));o=vec4(col*k*1.6,0.);}`],
  land: [`layout(location=0)in vec2 q;uniform mat4 VP;uniform vec4 box;out vec2 w;void main(){w=mix(box.xy,box.zw,q*.5+.5);gl_Position=VP*vec4(w.x,0.,w.y,1);}`,
  `in vec2 w;out vec4 o;uniform vec4 S[64];uniform int N;uniform vec3 K[4];uniform float fuel,time;uniform vec4 pick;void main(){float f[4];f[0]=0.;f[1]=0.;f[2]=0.;f[3]=0.;float near=1e9;
  for(int i=0;i<N;i++){float d=distance(w,S[i].xy);int k=int(S[i].z);if(k<4){float r=S[i].w;f[k]+=exp(-d*d/(r*r));}if(S[i].z>=100.||(S[i].z==pick.w))near=min(near,d);}
  float a=0.,b=0.;int m=0;for(int k=0;k<4;k++){if(f[k]>a){b=a;a=f[k];m=k;}else if(f[k]>b)b=f[k];}
  vec3 c=vec3(0);float v=a-b*.98;float in_=smoothstep(.30,.36,v);float fw=fwidth(v)*1.6;float line=smoothstep(fw,0.,abs(v-.33));
  vec3 T=K[m];float hatch=.6+.4*step(.5,fract((w.x+w.y)*2.));c+=T*in_*.045*hatch+T*line*.75*step(.3,a);
  vec2 g=abs(fract(w/2.-.5)-.5)/fwidth(w/2.);c+=vec3(.05,.07,.12)*(1.-min(min(g.x,g.y),1.))*.16;
  if(fuel>0.){float q=abs(near-fuel);float l=smoothstep(fwidth(near)*1.6,0.,q)*step(.4,fract(atan(w.y-pick.y,w.x-pick.x)*14.));c+=vec3(.9,.75,.4)*l*.6;c*=near>fuel?.55:1.;}
  o=vec4(c,0.);}`],
  down: [null, `in vec2 u;out vec4 o;uniform sampler2D T;uniform vec2 px;uniform float cut;void main(){vec2 v=u*.5+.5;vec3 c=texture(T,v).rgb*.25;
  c+=(texture(T,v+px*vec2(1,1)).rgb+texture(T,v+px*vec2(-1,1)).rgb+texture(T,v+px*vec2(1,-1)).rgb+texture(T,v-px).rgb)*.125;
  c+=(texture(T,v+px*vec2(2,0)).rgb+texture(T,v-px*vec2(2,0)).rgb+texture(T,v+px*vec2(0,2)).rgb+texture(T,v-px*vec2(0,2)).rgb)*.0625;
  if(cut>0.){float l=max(c.r,max(c.g,c.b));c*=max(l-cut,0.)/max(l,1e-4);c=min(c,vec3(40.));}o=vec4(c,1);}`],
  up: [null, `in vec2 u;out vec4 o;uniform sampler2D T;uniform vec2 px;void main(){vec2 v=u*.5+.5;vec3 c=vec3(0);for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++)c+=texture(T,v+px*vec2(i,j)).rgb*float((2-abs(i))*(2-abs(j)));o=vec4(c/16.,1);}`],
  final: [null, `in vec2 u;out vec4 o;uniform sampler2D T,B;uniform float time,bloom,expo,fade,warp,fringe;void main(){vec2 v=u*.5+.5,d=u*(.0012*fringe+warp*.02)*dot(u,u);
  vec3 c=vec3(texture(T,v+d).r,texture(T,v).g,texture(T,v-d).b)+texture(B,v).rgb*bloom;c*=expo;c=c*(2.51*c+.03)/(c*(2.43*c+.59)+.14);c=pow(clamp(c,0.,1.),vec3(1./2.2));
  c*=1.-.32*pow(dot(u,u)*.5,1.6);float g=fract(sin(dot(gl_FragCoord.xy+time,vec2(12.98,78.23)))*43758.5);o=vec4((c+(g-.5)*.018)*fade,1);}`],
};
const HEAD = '#version 300 es\nprecision highp float;precision highp int;\n';

export class Renderer {
  constructor(canvas, { lite = false } = {}) {
    this.canvas = canvas;
    const gl = this.gl = canvas.getContext('webgl2', { antialias: lite, alpha: lite, powerPreference: 'high-performance', premultipliedAlpha: true });
    if (!gl) throw new Error('This game needs WebGL 2.');
    this.lite = lite;
    this.hdr = !!gl.getExtension('EXT_color_buffer_float') && !lite;
    gl.getExtension('OES_texture_float_linear');
    this.P = {}; this.mesh = {}; this.tex = {}; this.size = [0, 0]; this.time = 0;
    const want = lite ? ['sky', 'ship', 'planet', 'sprite'] : Object.keys(SRC);
    for (const k of want) this.add(k, ...SRC[k]);
    this.empty = gl.createVertexArray();
    this.sphere = this.makeSphere(96, 64);
    this.quad = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    this.plane = gl.createVertexArray(); gl.bindVertexArray(this.plane); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    this.sprites = this.instances(10, 9000, [[1, 4], [2, 4], [3, 2]]);
    this.beams = this.instances(12, 3000, [[1, 4], [2, 4], [3, 4]]);
    this.sun = V.norm([-.5, .55, .45]); this.sunC = [1.25, 1.12, 1]; this.amb = [.16, .2, .32];
    this.expo = 1; this.bloom = .75; this.fade = 1; this.warp = 0; this.fringe = 1; this.skyGain = .8;
  }
  /** Without a vertex shader, the program covers the screen. */
  add(name, vs, fs) { this.P[name] = this.program(name, vs || SRC.sky[0], fs); }
  program(name, vs, fs) {
    const gl = this.gl, p = gl.createProgram();
    for (const [t, s] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      // The lite renderer has no final pass, so its shaders tone-map themselves.
      const lit = this.lite && t === gl.FRAGMENT_SHADER ? s.replace('void main(){', 'void main0(){') + 'void main(){main0();vec3 c=o.rgb;c=c*(2.51*c+.03)/(c*(2.43*c+.59)+.14);o.rgb=pow(clamp(c,0.,1.),vec3(1./2.2));}' : s;
      const h = gl.createShader(t); gl.shaderSource(h, HEAD + lit); gl.compileShader(h);
      if (!gl.getShaderParameter(h, gl.COMPILE_STATUS)) throw new Error(name + ': ' + gl.getShaderInfoLog(h));
      gl.attachShader(p, h);
    }
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(name + ': ' + gl.getProgramInfoLog(p));
    const u = {}, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
    for (let i = 0; i < n; i++) { const a = gl.getActiveUniform(p, i), k = a.name.replace('[0]', ''); u[k] = [gl.getUniformLocation(p, a.name), a.type]; }
    return { p, u };
  }
  use(name, vals) {
    const gl = this.gl, P = this.P[name]; gl.useProgram(P.p); this.cur = P; this.unit = 0; if (vals) this.set(vals); return this;
  }
  set(vals) {
    const gl = this.gl;
    for (const k in vals) {
      const e = this.cur.u[k]; if (!e) continue; const [l, t] = e, v = vals[k];
      if (t === gl.FLOAT) gl.uniform1f(l, v); else if (t === gl.INT) gl.uniform1i(l, v); else if (t === gl.FLOAT_VEC2) gl.uniform2fv(l, v);
      else if (t === gl.FLOAT_VEC3) gl.uniform3fv(l, v); else if (t === gl.FLOAT_VEC4) gl.uniform4fv(l, v);
      else if (t === gl.FLOAT_MAT4) gl.uniformMatrix4fv(l, false, v); else if (t === gl.FLOAT_MAT3) gl.uniformMatrix3fv(l, false, v);
      else if (t === gl.SAMPLER_CUBE) { gl.activeTexture(gl.TEXTURE0 + this.unit); gl.bindTexture(gl.TEXTURE_CUBE_MAP, v); gl.uniform1i(l, this.unit++); }
      else if (t === gl.SAMPLER_2D) { gl.activeTexture(gl.TEXTURE0 + this.unit); gl.bindTexture(gl.TEXTURE_2D, v || this.blank()); gl.uniform1i(l, this.unit++); }
    }
    return this;
  }
  blank() {
    if (!this._blank) { const gl = this.gl; this._blank = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, this._blank); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([60, 128, 128, 255])); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); }
    return this._blank;
  }
  instances(stride, max, attrs) {
    const gl = this.gl, vao = gl.createVertexArray(), buf = gl.createBuffer(); gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, stride * max * 4, gl.DYNAMIC_DRAW);
    let o = 0; for (const [i, n] of attrs) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, stride * 4, o * 4); gl.vertexAttribDivisor(i, 1); o += n; }
    return { vao, buf, data: new Float32Array(stride * max), n: 0, stride, max };
  }
  makeSphere(w, h) {
    const p = [], ix = []; for (let j = 0; j <= h; j++) for (let i = 0; i <= w; i++) { const a = i / w * Math.PI * 2, b = j / h * Math.PI; p.push(Math.sin(b) * Math.cos(a), Math.cos(b), Math.sin(b) * Math.sin(a)); }
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) { const a = j * (w + 1) + i, b = a + w + 1; ix.push(a, a + 1, b, b, a + 1, b + 1); }
    const gl = this.gl, vao = gl.createVertexArray(); gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(p), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(ix), gl.STATIC_DRAW);
    return { vao, n: ix.length };
  }
  async loadTexture(name, url) {
    const gl = this.gl, img = await createImageBitmap(await file(url), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
    const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img); gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); this.tex[name] = t;
  }
  async loadMesh(name, url) {
    if (this.mesh[name]) return this.mesh[name];
    const b = await (await file(url)).arrayBuffer(), d = new DataView(b);
    if (d.getUint32(0) !== 0x4d524d31) throw new Error('bad mesh ' + name);
    const nv = d.getUint32(4, true), ni = d.getUint32(8, true), nj = d.getUint32(12, true), gl = this.gl, vao = gl.createVertexArray();
    gl.bindVertexArray(vao); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Uint8Array(b, 16, nv * 32), gl.STATIC_DRAW);
    [[0, 3, gl.FLOAT, false, 0], [1, 3, gl.FLOAT, false, 12], [2, 4, gl.UNSIGNED_BYTE, true, 24], [3, 4, gl.UNSIGNED_BYTE, true, 28]].forEach(([i, n, t, z, o]) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, t, z, 32, o); });
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint8Array(b, 16 + nv * 32, ni * 4), gl.STATIC_DRAW); gl.bindVertexArray(null);
    const meta = JSON.parse(new TextDecoder().decode(new Uint8Array(b, 16 + nv * 32 + ni * 4, nj)));
    return this.mesh[name] = { vao, n: ni, ...meta };
  }
  resize(scale = Math.min(devicePixelRatio, 2)) {
    const gl = this.gl, w = Math.max(2, Math.round(this.canvas.clientWidth * scale)), h = Math.max(2, Math.round(this.canvas.clientHeight * scale));
    if (w === this.size[0] && h === this.size[1]) return;
    this.canvas.width = w; this.canvas.height = h; this.size = [w, h]; if (this.lite) return;
    const fmt = this.hdr ? gl.RGBA16F : gl.RGBA8, type = this.hdr ? gl.HALF_FLOAT : gl.UNSIGNED_BYTE;
    if (this.fb) { gl.deleteFramebuffer(this.fb.f); gl.deleteRenderbuffer(this.fb.c); gl.deleteRenderbuffer(this.fb.d); this.chain.forEach(c => { gl.deleteFramebuffer(c.f); gl.deleteTexture(c.t); }); }
    const samples = Math.min(4, gl.getParameter(gl.MAX_SAMPLES)), rb = f => { const r = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, r); gl.renderbufferStorageMultisample(gl.RENDERBUFFER, samples, f, w, h); return r; };
    const f = gl.createFramebuffer(), c = rb(fmt), d = rb(gl.DEPTH_COMPONENT24); gl.bindFramebuffer(gl.FRAMEBUFFER, f);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.RENDERBUFFER, c); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, d);
    this.fb = { f, c, d };
    this.chain = []; for (let i = 0; i < 7; i++) {
      const W = Math.max(2, w >> i), H = Math.max(2, h >> i), t = gl.createTexture(), F = gl.createFramebuffer(); gl.bindTexture(gl.TEXTURE_2D, t); gl.texStorage2D(gl.TEXTURE_2D, 1, fmt, W, H);
      for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
      gl.bindFramebuffer(gl.FRAMEBUFFER, F); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0); this.chain.push({ t, f: F, w: W, h: H });
    }
    void type;
  }
  camera(eye, at, fov = .8, near = .1, far = 900) {
    const asp = this.size[0] / this.size[1]; this.eye = eye; const v = M.look(eye, at, [0, 1, 0]); this.VP = M.mul(M.persp(fov, asp, near, far), v);
    this.X = [v[0], v[4], v[8]]; this.Y = [v[1], v[5], v[9]]; this.R = new Float32Array([v[0], v[4], v[8], v[1], v[5], v[9], v[2], v[6], v[10]]); this.F = [Math.tan(fov / 2) * asp, Math.tan(fov / 2)];
  }
  /** World to CSS pixels; null when behind the camera. */
  project(p) {
    const m = this.VP, w = m[3] * p[0] + m[7] * p[1] + m[11] * p[2] + m[15]; if (w <= 0) return null;
    return [((m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12]) / w * .5 + .5) * this.canvas.clientWidth, (.5 - (m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13]) / w * .5) * this.canvas.clientHeight, w];
  }
  /** Ray through a CSS pixel, hit against the plane y = 0. */
  ground(x, y) {
    const u = (x / this.canvas.clientWidth * 2 - 1) * this.F[0], v = (1 - y / this.canvas.clientHeight * 2) * this.F[1], R = this.R;
    const d = [R[0] * u + R[3] * v - R[6], R[1] * u + R[4] * v - R[7], R[2] * u + R[5] * v - R[8]]; if (d[1] >= -1e-4) return null; const t = -this.eye[1] / d[1]; return [this.eye[0] + d[0] * t, 0, this.eye[2] + d[2] * t];
  }
  begin(time) {
    const gl = this.gl; this.time = time; this.sprites.n = this.beams.n = 0;
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.lite ? null : this.fb.f); gl.viewport(0, 0, ...this.size); gl.clearColor(0, 0, 0, this.lite ? 0 : 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.disable(gl.BLEND); gl.enable(gl.CULL_FACE); gl.cullFace(gl.BACK); gl.frontFace(gl.CCW);
  }
  sky(tex) { const gl = this.gl; gl.depthMask(false); gl.bindVertexArray(this.empty); this.use('sky', { R: this.R, F: this.F, T: this.tex[tex], gain: this.skyGain, time: this.time, sun: this.sun, sunC: this.sunC }); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.depthMask(true); }
  ship(name, W, o = {}) {
    const m = this.mesh[name]; if (!m) return; const gl = this.gl;
    this.use('ship', { VP: this.VP, W, eye: this.eye, sun: this.sun, sunC: this.sunC, amb: this.amb, team: o.team || [.5, .5, .5], H: this.tex.hull, det: o.det || .5, flash: o.flash || 0, dead: o.dead || 0, glow: o.glow ?? 1, ghost: o.ghost || 0 });
    if (o.ghost) { gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); }
    gl.bindVertexArray(m.vao); gl.drawElements(gl.TRIANGLES, m.n, gl.UNSIGNED_INT, 0); if (o.ghost) gl.disable(gl.BLEND);
  }
  planet(at, rad, o) {
    const gl = this.gl, u = { VP: this.VP, at, rad, eye: this.eye, sun: this.sun, sunC: this.sunC, atmC: o.atm || [.3, .55, 1], spin: o.spin || 0, seed: o.seed || 0, time: this.time, city: o.city || 0, kind: o.kind, shell: 0, air: o.air ?? 1 };
    gl.bindVertexArray(this.sphere.vao); this.use('planet', u); gl.drawElements(gl.TRIANGLES, this.sphere.n, gl.UNSIGNED_INT, 0);
    if (u.air > 0) { gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); gl.depthMask(false); gl.cullFace(gl.FRONT); this.set({ shell: 1, rad: rad * 1.07 }); gl.drawElements(gl.TRIANGLES, this.sphere.n, gl.UNSIGNED_INT, 0); gl.cullFace(gl.BACK); gl.depthMask(true); gl.disable(gl.BLEND); }
  }
  soft(f) { const gl = this.gl; gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false); gl.disable(gl.CULL_FACE); f(); gl.enable(gl.CULL_FACE); gl.depthMask(true); gl.disable(gl.BLEND); }
  shield(at, rad, col, hit, t) { this.use('shield', { VP: this.VP, at, rad, eye: this.eye, col, hit, t }); const gl = this.gl; gl.bindVertexArray(this.sphere.vao); gl.drawElements(gl.TRIANGLES, this.sphere.n, gl.UNSIGNED_INT, 0); }
  land(u) { const gl = this.gl; this.use('land', { VP: this.VP, time: this.time, ...u }); gl.bindVertexArray(this.plane); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); }
  /** kind: 0..15 smoke frames, 16 glow, 17 ring, 18 star, 19 rift. alpha 0 = additive. */
  sprite(p, size, col, alpha = 0, rot = 0, kind = 16) { const s = this.sprites; if (s.n >= s.max) return; s.data.set([p[0], p[1], p[2], size, col[0], col[1], col[2], alpha, rot, kind], s.n++ * 10); }
  /** alpha < 0 draws a dashed line with that many dashes per unit. */
  beam(a, b, w, col, alpha = 1) { const s = this.beams; if (s.n >= s.max) return; s.data.set([a[0], a[1], a[2], w, b[0], b[1], b[2], 0, col[0], col[1], col[2], alpha], s.n++ * 12); }
  flush() {
    const gl = this.gl; this.soft(() => {
      for (const [k, s] of [['beam', this.beams], ['sprite', this.sprites]]) {
        if (!s.n || !this.P[k]) continue; gl.bindBuffer(gl.ARRAY_BUFFER, s.buf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, s.data, 0, s.n * s.stride);
        this.use(k, { VP: this.VP, X: this.X, Y: this.Y, eye: this.eye, time: this.time, S: this.tex.smoke }); gl.bindVertexArray(s.vao); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, s.n); s.n = 0;
      }
    });
  }
  end() {
    this.flush(); if (this.lite) return; const gl = this.gl, C = this.chain, [w, h] = this.size;
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, this.fb.f); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, C[0].f); gl.blitFramebuffer(0, 0, w, h, 0, 0, w, h, gl.COLOR_BUFFER_BIT, gl.NEAREST);
    gl.disable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE); gl.bindVertexArray(this.empty);
    const pass = (k, dst, u) => { gl.bindFramebuffer(gl.FRAMEBUFFER, dst ? dst.f : null); gl.viewport(0, 0, dst ? dst.w : w, dst ? dst.h : h); this.use(k, u); gl.drawArrays(gl.TRIANGLES, 0, 3); };
    for (let i = 1; i < C.length; i++) pass('down', C[i], { T: C[i - 1].t, px: [1 / C[i - 1].w, 1 / C[i - 1].h], cut: i === 1 ? .9 : 0 });
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); for (let i = C.length - 1; i > 1; i--) pass('up', C[i - 1], { T: C[i].t, px: [1 / C[i].w, 1 / C[i].h] }); gl.disable(gl.BLEND);
    pass('final', null, { T: C[0].t, B: C[1].t, time: this.time % 10, bloom: this.bloom * .3, expo: this.expo, fade: this.fade, warp: this.warp, fringe: this.fringe });
  }
}
