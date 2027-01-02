// The campaign overworld as a 3D diorama. tools/art/realm.py raises its
// relief from the painted map; here it is lit, dressed with scenery and
// brought to life. The stage buttons of camp3.js stay as they are and are
// carried over their places in the world every frame.
import { compile, Skinner, Actor, loadModel, turnTo } from "./foes3.js";
import { Batch, texture } from "./gl2d.js";
import { PROP_GLSL } from "./props3.js";
import { lookAt, ortho, mul4, norm } from "./cam3.js";
import { Solids } from "./solids3.js";
import { loadImage } from "./art3.js";
import { STAGES } from "./campdefs.js";
import { loadCrafted, noiseCanvas } from "./craft3.js";
import { RealmCam, SITES, WAYS, LAST, MARCH, wayStones, frontierOf, veilEdge, marchAt, restAt, along, toWorld, nodeUnit, nodeScale,
  readRelief, sampler, qualityFor, pixelRatio, BUDGET, orbitBy, wheelBy, twoFingers, moveFingers, viewKey, dragGround, zoomToward, ease, upright } from "./mapview3.js";

const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
const rand = (a = 0, b = 1) => a + Math.random() * (b - a);
function seeded(s) { return () => ((s = (s * 16807) % 2147483647) / 2147483647); }

const SUN = norm([-0.62, 0.68, 0.38]);
const KEY = [1.14, 1.02, 0.86], SHADE = [0.56, 0.58, 0.8], HAZE = [0.8, 0.84, 0.9];
const HERO = "guard", HERO_H = 50;
const LAMPS = 8;

// ---------------------------------------------------------------- shaders
const COMMON = `
uniform vec3 uSun, uKey, uShade, uHaze, uEye;
uniform vec4 uAir;    // time, detail, veil edge, unused
uniform vec4 uArea;   // x, z, 1/w, 1/h
uniform vec4 uLamp[${LAMPS}];
uniform vec3 uLampCol[${LAMPS}];
uniform sampler2D uNoise;
uniform highp sampler2DShadow uShadow;
uniform mat4 uLightVP;
uniform float uTexel;
float nz(vec2 p){ return texture(uNoise,p).r; }
float sunAt(vec3 w, vec3 n){
  vec3 q=(uLightVP*vec4(w+n*2.5,1.0)).xyz*0.5+0.5; q.z-=0.0012;
  if(q.x<0.0||q.x>1.0||q.y<0.0||q.y>1.0||q.z>1.0) return 1.0;
  if(uAir.y<0.5) return texture(uShadow,q);
  float t=uTexel*1.4;
  return 0.25*(texture(uShadow,q+vec3(t,t*0.4,0.0))+texture(uShadow,q+vec3(-t*0.4,t,0.0))+texture(uShadow,q+vec3(-t,-t*0.4,0.0))+texture(uShadow,q+vec3(t*0.4,-t,0.0)));
}
float cloudShade(vec2 p){
  if(uAir.y<0.5) return 1.0;
  float t=uAir.x;
  float c=nz(p*0.0007+vec2(-t*0.006,t*0.002))*0.7+texture(uNoise,p*0.0017+vec2(-t*0.01,0.0)).g*0.3;
  return 1.0-smoothstep(0.52,0.72,c)*0.2;
}
vec3 lamps(vec3 w){
  vec3 s=vec3(0.0);
  for(int i=0;i<${LAMPS};i++){
    if(uLamp[i].w<=0.0) continue;
    float r=clamp(1.0-length((uLamp[i].xyz-w)*vec3(1.0,0.8,1.0))/uLamp[i].w,0.0,1.0);
    s+=uLampCol[i]*r*r;
  }
  return s;
}
// the light of each country: golden in the west, ember on the ridge, cold in the east
vec3 country(float x){
  vec3 c=mix(vec3(1.06,1.02,0.92),vec3(1.08,0.97,0.9),smoothstep(380.0,560.0,x));
  return mix(c,vec3(0.95,0.99,1.08),smoothstep(860.0,1000.0,x));
}
float veilAt(vec3 w){
  float e=uAir.z+(nz(w.xz*0.002+vec2(uAir.x*0.004,0.0))-0.5)*160.0;
  return smoothstep(e-50.0,e+150.0,w.x);
}
vec3 air(vec3 col, vec3 w){
  float v=veilAt(w);
  if(v>0.0){
    float l=dot(col,vec3(0.3,0.59,0.11));
    float m=nz(w.xz*0.003+vec2(uAir.x*0.01,uAir.x*0.004));
    vec3 dim=mix(vec3(l),col,0.55)*vec3(0.6,0.6,0.8)+vec3(0.02,0.02,0.06);
    dim=mix(dim,vec3(0.4,0.41,0.56),smoothstep(0.45,0.85,m)*0.3*(1.0-smoothstep(60.0,220.0,w.y)));
    col=mix(col,dim,v*0.8);
  }
  vec2 o=max(abs(w.xz-vec2(640.0,500.0))-vec2(660.0,420.0),0.0);
  float far=smoothstep(0.0,560.0,length(o))*(w.z<500.0?0.4:0.8)+smoothstep(2600.0,4600.0,length(w-uEye))*0.4;
  far=max(far,smoothstep(880.0,1250.0,abs(w.x-640.0))*0.9);
  vec3 hz=mix(uHaze*vec3(1.08,1.0,0.88),uHaze*vec3(0.92,0.97,1.08),smoothstep(200.0,1100.0,w.x));
  return mix(col,hz,clamp(far,0.0,0.9));
}
`;
const FIGURE = `${COMMON}
float figureSun(vec3 w, vec3 n){ return sunAt(w,n); }
vec3 sceneLight(vec3 col, vec3 base, vec3 w, vec3 n, float glow){ return col*1.06+lamps(w)*(0.2+base*0.6)*0.5; }`;

const FULL_VS = `#version 300 es
out vec2 vP;
void main(){ vec2 p=vec2((gl_VertexID<<1)&2, gl_VertexID&2)*2.0-1.0; vP=p; gl_Position=vec4(p,0.9999,1.0); }`;
const SKY_FS = `#version 300 es
precision highp float;
in vec2 vP; out vec4 o; uniform vec3 uHaze; uniform float uShift;
void main(){
  float x=vP.x*0.5+0.5+uShift;
  vec3 hz=mix(uHaze*vec3(1.08,1.0,0.88),uHaze*vec3(0.92,0.97,1.08),clamp(x,0.0,1.0));
  vec3 c=mix(hz,vec3(0.45,0.62,0.88),smoothstep(0.3,1.3,vP.y));
  c+=vec3(1.0,0.8,0.5)*exp(-length(vP-vec2(-0.9,1.0))*1.6)*0.35;
  o=vec4(c,1.0);
}`;
// Warm light from the upper left and a soft vignette.
const GRADE_FS = `#version 300 es
precision highp float;
in vec2 vP; out vec4 o; uniform float uAsp;
void main(){
  float r=length(vP*vec2(0.9,1.0));
  float v=smoothstep(0.75,1.5,r)*0.38;
  float g=exp(-length((vP-vec2(-1.0,1.05))*vec2(uAsp*0.6,1.0))*1.5)*0.22;
  o=vec4(vec3(0.06,0.04,0.08)*v+vec3(1.0,0.78,0.45)*g,v);
}`;

const LAND_VS = `#version 300 es
layout(location=0) in vec3 aPos; layout(location=1) in vec3 aNrm; layout(location=2) in vec4 aMask;
uniform mat4 uVP;
out vec3 vW; out vec3 vN; out vec4 vM;
void main(){ vW=aPos; vN=aNrm; vM=aMask; gl_Position=uVP*vec4(aPos,1.0); }`;
const LAND_FS = `#version 300 es
precision highp float;
${COMMON}
uniform sampler2D uMap, uRock;
in vec3 vW; in vec3 vN; in vec4 vM; out vec4 o;
float rockAt(vec2 p){ return textureGrad(uRock,vec2(0.004+fract(p.x)*0.492,p.y),dFdx(p)*vec2(0.5,1.0),dFdy(p)*vec2(0.5,1.0)).r; }
void main(){
  vec3 n=normalize(vN);
  vec2 uv=(vW.xz-uArea.xy)*uArea.zw;
  vec3 base=texture(uMap,clamp(uv,0.001,0.999)).rgb;
  float snow=vM.y, grain=nz(vW.xz*0.03);
  // past the rim of the painted ground
  vec2 out_=max(max(-uv,uv-1.0),0.0);
  if(out_.x+out_.y>0.0){
    vec3 wild=mix(mix(vec3(0.36,0.45,0.2),vec3(0.5,0.4,0.22),smoothstep(420.0,520.0,vW.x)),vec3(0.82,0.87,0.96),snow);
    base=mix(base,wild*(0.8+0.4*nz(vW.xz*0.004)),smoothstep(0.0,0.03,out_.x+out_.y));
  }
  float steep=smoothstep(0.86,0.62,n.y+(grain-0.5)*0.2);
  if(steep>0.0){
    vec2 b=abs(n.xz); b=b*b; b=b*b/(b.x*b.x+b.y*b.y+1e-4);
    vec2 s=vec2(1.0/150.0,1.0/130.0);
    float r=rockAt(vec2(vW.z,-vW.y)*s)*b.x+rockAt(vec2(vW.x,-vW.y)*s)*b.y;
    float ridge=smoothstep(420.0,520.0,vW.x)*(1.0-smoothstep(880.0,960.0,vW.x))*(1.0-smoothstep(130.0,200.0,vW.y));
    vec3 tint=mix(mix(vec3(0.6,0.55,0.5),vec3(0.7,0.4,0.27),ridge),vec3(0.5,0.55,0.7),max(snow,smoothstep(110.0,180.0,vW.y)));
    vec3 rock=tint*(0.55+r*0.95);
    rock=mix(rock,vec3(0.9,0.93,1.0),snow*smoothstep(0.5,0.75,n.y+(r-0.5)*0.6)*0.8);
    base=mix(base,rock,steep*0.9);
  }
  float d=dot(n,uSun);
  float relief=clamp(1.0+(d-uSun.y)*1.25,0.5,1.3);
  float sun=sunAt(vW,n);
  vec3 lit=base*mix(vec3(1.0),uKey,0.6)*relief*cloudShade(vW.xz);
  vec3 sh=base*mix(uShade,vec3(0.62,0.7,0.95),snow*0.7)*(0.85+0.25*clamp(relief,0.5,1.2));
  vec3 col=mix(sh,lit,sun)*country(vW.x);
  col+=lamps(vW)*(0.25+base*1.1);
  o=vec4(air(col,vW),1.0);
}`;

const WATER_VS = `#version 300 es
layout(location=0) in vec3 aPos; layout(location=1) in vec2 aW; // depth, flow
uniform mat4 uVP;
out vec3 vW; out vec2 vF;
void main(){ vW=aPos; vF=aW; gl_Position=uVP*vec4(aPos,1.0); }`;
const WATER_FS = `#version 300 es
precision highp float;
${COMMON}
uniform sampler2D uRock;
in vec3 vW; in vec2 vF; out vec4 o;
void main(){
  float t=uAir.x, depth=vF.x, flow=vF.y;
  float ice=step(900.0,vW.x), gorge=step(400.0,vW.x)*(1.0-ice);
  vec2 p=vW.xz;
  vec2 mv=mix(vec2(t*3.0,t*1.5),vec2(0.0,t*22.0),flow);
  vec2 q=p-mv;
  vec2 tq=q/160.0; vec3 tex=textureGrad(uRock,vec2(0.504+fract(tq.x)*0.492,tq.y),dFdx(tq)*vec2(0.5,1.0),dFdy(tq)*vec2(0.5,1.0)).rgb;
  float n1=nz(vec2(q.x*0.02,q.y*mix(0.02,0.01,flow)));
  float n2=texture(uNoise,vec2((p.x+t*4.0)*0.045,(p.y-mv.y*0.7)*mix(0.045,0.022,flow))).g;
  vec3 deep=mix(mix(vec3(0.1,0.48,0.62),vec3(0.06,0.3,0.5),gorge),vec3(0.1,0.42,0.78),ice);
  vec3 shallow=mix(vec3(0.36,0.78,0.78),vec3(0.45,0.75,0.95),ice);
  vec3 col=mix(shallow,deep,smoothstep(0.1,0.9,depth));
  col=mix(col,tex*mix(vec3(0.9,1.05,1.1),vec3(0.7,0.95,1.3),ice),0.3);
  col*=0.9+0.2*n1;
  float glint=smoothstep(0.66,0.74,n1*0.55+n2*0.6);
  col+=vec3(0.85,0.97,1.0)*glint*mix(0.25,0.15,ice);
  float foam=smoothstep(0.32,0.08,depth+(n2-0.5)*0.35+sin(t*1.5+p.x*0.05)*0.04);
  foam=max(foam,flow*smoothstep(0.7,0.85,n2)*0.5);
  col=mix(col,vec3(0.94,0.98,1.0),foam*mix(0.6,0.3,ice));
  if(ice>0.5) col=mix(col,vec3(0.8,0.9,1.0),smoothstep(0.4,0.15,depth+(n1-0.5)*0.5)*0.8);
  vec3 V=normalize(uEye-vW);
  col=mix(col,uHaze,pow(1.0-max(V.y,0.0),3.0)*0.45);
  float sun=sunAt(vW,vec3(0,1,0));
  col*=mix(uShade*1.15,vec3(1.05),sun)*cloudShade(p);
  col+=lamps(vW)*0.5;
  float a=smoothstep(0.0,0.1,depth);
  o=vec4(air(col,vW)*a,a);
}`;

const PROP_VS = `#version 300 es
layout(location=0) in vec3 aPos; layout(location=1) in vec3 aNrm; layout(location=2) in vec2 aUv; layout(location=3) in vec4 aCol; layout(location=4) in vec4 aFx;
layout(location=5) in vec4 iAt;   // position, scale
layout(location=6) in vec4 iRot;  // cos, sin of yaw; cos, sin of spin
layout(location=7) in vec4 iCol;  // tint, snow
layout(location=8) in vec4 iMore; // stretch y, glow, fade, keep (unveiled)
uniform mat4 uVP; uniform float uTime, uWind;
out vec2 vUv; out vec3 vN; out vec3 vW; out vec3 vC; out vec4 vFx; flat out vec4 vI;
void main(){
  vec3 p=aPos*vec3(1.0,iMore.x,1.0), n=aNrm;
  mat2 S=mat2(iRot.z,iRot.w,-iRot.w,iRot.z); p.xy=S*p.xy; n.xy=S*n.xy;
  mat3 Y=mat3(iRot.x,0.0,-iRot.y, 0.0,1.0,0.0, iRot.y,0.0,iRot.x);
  vec3 w=iAt.xyz+(Y*p)*iAt.w;
  if(aFx.x>0.0){
    float ph=iAt.x*0.02+iAt.z*0.027;
    float s=aFx.x*uWind*iAt.w*0.09;
    w.x+=(sin(uTime*1.4+ph)+0.4*sin(uTime*3.3+ph*3.0+aPos.y*4.0))*s;
    w.z+=cos(uTime*1.1+ph*1.7)*s*0.6;
  }
  vW=w; vN=Y*n; vUv=aUv; vC=aCol.rgb*iCol.rgb; vFx=aFx; vI=vec4(iCol.a,iMore.yzw);
  gl_Position=uVP*vec4(w,1.0);
}`;
const PROP_FS = `#version 300 es
precision highp float;
${COMMON}${PROP_GLSL}
uniform sampler2D uTex;
in vec2 vUv; in vec3 vN; in vec3 vW; in vec3 vC; in vec4 vFx; flat in vec4 vI; out vec4 o;
void main(){
  vec4 t=texture(uTex,vUv);
  if(t.a<0.5) discard;
  if(vI.z<0.99 && fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(0.06711056,0.00583715))))>=vI.z) discard;
  vec3 n=normalize(vN); if(!gl_FrontFacing && vFx.z<0.5) n=-n;
  vec3 base=t.rgb*vC, V=normalize(uEye-vW);
  if(vI.w>0.1 && vI.w<0.5){
    // far peaks: vC.r is ridge, vC.g height up the peak
    float k=nz(vec2(vW.x+vW.z,vW.y*1.6)*0.012), k2=texture(uNoise,vec2(vW.x-vW.z,vW.y)*0.04).g;
    vec3 nn=normalize(n+vec3(k-0.5,0.0,k2-0.5)*0.4);
    float alt=vC.g, gully=1.0-vC.r;
    float snow=smoothstep(0.5,0.58,alt*0.85+gully*0.4+(nn.y-0.6)*0.7+(k-0.5)*0.25-0.04);
    vec3 rock=mix(vec3(0.4,0.4,0.52),vec3(0.6,0.55,0.62),k2);
    vec3 alb=mix(rock,vec3(0.97,0.98,1.0),snow);
    float d=dot(nn,normalize(vec3(-0.8,0.55,0.25)));
    float l=smoothstep(-0.05,0.45,d);
    vec3 c=mix(alb*vec3(0.42,0.5,0.78),alb*vec3(1.12,1.02,0.92),l);
    vec3 mist=mix(vec3(0.95,0.86,0.72),vec3(0.76,0.84,0.98),smoothstep(100.0,900.0,vW.x));
    c=mix(c,mist,0.06+0.5*(1.0-smoothstep(0.0,0.35,alt))+smoothstep(-80.0,-300.0,vW.z)*0.25);
    c=mix(c,vec3(dot(c,vec3(0.33)))*vec3(0.62,0.62,0.82),veilAt(vW)*0.7);
    o=vec4(c,1.0); return;
  }
  float sun=mix(0.3,1.0,sunAt(vW+n*3.0,n));
  vec4 fx=vFx; fx.y=clamp(fx.y+vI.y,0.0,1.0);
  vec3 col=propLight(base,n,fx,uSun,V,uKey,sun,vI.x)*cloudShade(vW.xz)*country(vW.x);
  col+=lamps(vW)*(0.2+base*0.9)*(1.0-fx.y);
  o=vec4(vI.w>0.5?col:air(col,vW),1.0);
}`;
const PROP_DEPTH_FS = `#version 300 es
precision mediump float;
uniform sampler2D uTex; in vec2 vUv;
void main(){ if(texture(uTex,vUv).a<0.5) discard; }`;
const DEPTH_VS = `#version 300 es
layout(location=0) in vec3 aPos; uniform mat4 uVP;
void main(){ gl_Position=uVP*vec4(aPos,1.0); }`;
const DEPTH_FS = `#version 300 es
precision mediump float; void main(){}`;

// Clouds: heaps of soft puffs.
const CLOUD_VS = `#version 300 es
layout(location=0) in vec3 aPos;
layout(location=1) in vec4 iAt; layout(location=2) in vec4 iCol; layout(location=3) in vec4 iMore; // squash, base height, size
uniform mat4 uVP;
out vec3 vW; out vec3 vN; out vec4 vC; out float vH;
void main(){
  vec3 s=vec3(1.0,iMore.x,1.0);
  vec3 p=aPos*s;
  if(p.y<0.0) p.y*=0.55;
  vW=iAt.xyz+p*iAt.w; vN=normalize(aPos/s); vC=iCol; vH=(vW.y-iMore.y)/iMore.z;
  gl_Position=uVP*vec4(vW,1.0);
}`;
const CLOUD_FS = `#version 300 es
precision highp float;
uniform vec3 uSun, uEye; uniform sampler2D uNoise; uniform float uTime, uPass;
in vec3 vW; in vec3 vN; in vec4 vC; in float vH; out vec4 o;
void main(){
  vec3 n=normalize(vN), V=normalize(uEye-vW);
  float k=texture(uNoise,vW.xz*0.006+vW.y*0.004+uTime*0.01).r;
  float f=dot(n,V);
  float a=smoothstep(0.05,0.75,f+(k-0.5)*0.5);
  if(uPass<0.5){ if(a<0.35) discard; o=vec4(0.0); return; }
  float d=clamp(dot(n,uSun)*0.5+0.5+(k-0.5)*0.3,0.0,1.0);
  float l=smoothstep(0.25,0.85,d*0.7+clamp(vH,0.0,1.0)*0.4);
  vec3 col=mix(vec3(0.7,0.74,0.9),vec3(1.05,1.01,0.95),l)*vC.rgb;
  col+=vec3(0.12,0.08,0.03)*pow(1.0-max(f,0.0),2.0)*d;
  a*=vC.a;
  o=vec4(col*a,a);
}`;

// Birds with jointed wings.
const BIRD_VS = `#version 300 es
layout(location=0) in vec3 aPos; layout(location=1) in float aPart;
layout(location=2) in vec4 iAt; layout(location=3) in vec4 iRot; // cos, sin yaw; flap; bank
uniform mat4 uVP;
out float vL;
void main(){
  vec3 p=aPos; float s=sign(p.x), x=abs(p.x);
  if(aPart>0.5){
    float a1=sin(iRot.z)*0.7, a2=sin(iRot.z-0.9)*0.6;
    float inner=min(x,0.45), outer=max(x-0.45,0.0);
    vec2 e=vec2(cos(a1),sin(a1))*inner;
    e+=vec2(cos(a1+a2),sin(a1+a2))*outer;
    p.x=e.x*s; p.y+=e.y;
  }
  float cb=cos(iRot.w), sb=sin(iRot.w); p.xy=mat2(cb,sb,-sb,cb)*p.xy;
  mat3 Y=mat3(iRot.x,0.0,-iRot.y, 0.0,1.0,0.0, iRot.y,0.0,iRot.x);
  vL=0.75+0.25*step(0.5,aPart)+p.y*0.3;
  gl_Position=uVP*vec4(iAt.xyz+(Y*p)*iAt.w,1.0);
}`;
const BIRD_FS = `#version 300 es
precision mediump float; in float vL; out vec4 o; uniform vec3 uCol;
void main(){ o=vec4(uCol*vL,1.0); }`;

// ---------------------------------------------------------------- meshes
// Fine over the country of the road, coarser toward the rim.
function landMesh(R, step) {
  const pickIdx = (n, o, lo, hi) => { const out = []; for (let i = 0; i < n - 1;) { out.push(i); const v = o + i * R.cell; i += v > lo && v < hi ? step : step * 3; } out.push(n - 1); return out; };
  const I_ = pickIdx(R.w, R.x0, -40, 1320), J_ = pickIdx(R.h, R.z0, 60, 960), w = I_.length, h = J_.length, F = 10;
  const H = (i, j) => R.height[clamp(j, 0, R.h - 1) * R.w + clamp(i, 0, R.w - 1)];
  const V = [], I = [];
  const push = (x, y, z, n, o) => V.push(x, y, z, n[0], n[1], n[2], R.masks[o * 4] / 255, R.masks[o * 4 + 1] / 255, R.masks[o * 4 + 2] / 255, R.masks[o * 4 + 3] / 255);
  for (const j of J_) for (const i of I_) push(R.x0 + i * R.cell, H(i, j), R.z0 + j * R.cell, norm([H(i - 1, j) - H(i + 1, j), 2 * R.cell, H(i, j - 1) - H(i, j + 1)]), j * R.w + i);
  for (let j = 0; j < h - 1; j++) for (let i = 0; i < w - 1; i++) { const a = j * w + i; I.push(a, a + w, a + 1, a + 1, a + w, a + w + 1); }
  // the country runs on past the rim into the haze
  const rim = [];
  for (let i = 0; i < w - 1; i++) rim.push([i, 0]);
  for (let j = 0; j < h - 1; j++) rim.push([w - 1, j]);
  for (let i = w - 1; i > 0; i--) rim.push([i, h - 1]);
  for (let j = h - 1; j > 0; j--) rim.push([0, j]);
  const cx = R.x0 + ((R.w - 1) * R.cell) / 2, cz = R.z0 + ((R.h - 1) * R.cell) / 2;
  let prev = rim.map(([i, j]) => j * w + i);
  for (const k of [1.3, 2.2, 4]) {
    const cur = rim.map(([i, j]) => {
      const v = (j * w + i) * F, x = cx + (V[v] - cx) * k, z = cz + (V[v + 2] - cz) * k;
      push(x, Math.max(V[v + 1], 4) * (k > 2 ? 0.5 : 0.9), z, [0, 1, 0], J_[j] * R.w + I_[i]);
      return V.length / F - 1;
    });
    for (let i = 0; i < rim.length; i++) { const j = (i + 1) % rim.length; I.push(prev[i], prev[j], cur[i], prev[j], cur[j], cur[i]); }
    prev = cur;
  }
  return { v: new Float32Array(V), i: new Uint32Array(I) };
}
function waterMesh(R) {
  const V = [], I = [], idx = new Map(), [lo, hi, split] = R.water;
  const level = (x) => (x > split ? hi : lo);
  const vert = (i, j) => {
    const o = j * R.w + i;
    if (idx.has(o)) return idx.get(o);
    const x = R.x0 + i * R.cell, z = R.z0 + j * R.cell, y = level(x);
    V.push(x, y, z, clamp((y - R.height[o]) / 10, -0.5, 1), R.masks[o * 4 + 3] / 255);
    idx.set(o, V.length / 5 - 1);
    return V.length / 5 - 1;
  };
  const wet = (i, j) => R.masks[(j * R.w + i) * 4] > 0;
  for (let j = 0; j < R.h - 1; j++) for (let i = 0; i < R.w - 1; i++) {
    if (!(wet(i, j) || wet(i + 1, j) || wet(i, j + 1) || wet(i + 1, j + 1))) continue;
    const a = vert(i, j), b = vert(i + 1, j), c = vert(i, j + 1), d = vert(i + 1, j + 1);
    I.push(a, c, b, b, c, d);
  }
  return { v: new Float32Array(V), i: new Uint32Array(I) };
}
function ball(div = 2) {
  const t = (1 + Math.sqrt(5)) / 2;
  let V = [[-1, t, 0], [1, t, 0], [-1, -t, 0], [1, -t, 0], [0, -1, t], [0, 1, t], [0, -1, -t], [0, 1, -t], [t, 0, -1], [t, 0, 1], [-t, 0, -1], [-t, 0, 1]].map(norm);
  let F = [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 2, 6], [3, 4, 2], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]];
  for (let d = 0; d < div; d++) {
    const mid = new Map(), M = (a, b) => { const k = a < b ? a * 9999 + b : b * 9999 + a; if (!mid.has(k)) { mid.set(k, V.length); V.push(norm([0, 1, 2].map((i) => V[a][i] + V[b][i]))); } return mid.get(k); };
    F = F.flatMap(([a, b, e]) => { const x = M(a, b), y = M(b, e), z = M(e, a); return [[a, x, z], [b, y, x], [e, z, y], [x, y, z]]; });
  }
  return { v: new Float32Array(V.flat()), i: new Uint32Array(F.flat()) };
}
function birdMesh() {
  const V = [], tri = (a, b, c, k) => { for (const p of [a, b, c]) V.push(p[0], p[1], p[2], k); };
  const nose = [0, 0, 0.42], tail = [0, 0, -0.3], top = [0, 0.08, 0.05], bot = [0, -0.08, 0.05];
  for (const s of [1, -1]) {
    const side = [s * 0.08, 0, 0.05];
    tri(nose, top, side, 0); tri(nose, side, bot, 0); tri(tail, side, top, 0); tri(tail, bot, side, 0);
    tri([0, 0, -0.2], [s * 0.14, 0, -0.5], [0, 0, -0.45], 0);
    const P = (x, z) => [s * x, 0.02, z];
    tri(P(0.05, 0.16), P(0.45, 0.2), P(0.45, -0.1), 1); tri(P(0.05, 0.16), P(0.45, -0.1), P(0.05, -0.14), 1);
    tri(P(0.45, 0.2), P(1.0, -0.12), P(0.45, -0.1), 1); tri(P(0.45, -0.1), P(1.0, -0.12), P(0.7, -0.16), 1);
  }
  return new Float32Array(V);
}

// Soft marks for light, shade and smoke.
function glowAtlas() {
  const c = document.createElement("canvas"); c.width = 512; c.height = 128;
  const g = c.getContext("2d"), R = seeded(5);
  const rad = (x, y, r, stops) => { const gr = g.createRadialGradient(x, y, 0, x, y, r); for (const [o, a] of stops) gr.addColorStop(o, `rgba(255,255,255,${a})`); g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2); };
  rad(64, 64, 62, [[0, 1], [0.25, 0.55], [0.6, 0.15], [1, 0]]);
  rad(192, 64, 62, [[0, 0], [0.7, 0], [0.86, 1], [1, 0]]);
  for (let i = 0; i < 14; i++) { const a = R() * 6.28, d = R() * 24; rad(320 + Math.cos(a) * d, 64 + Math.sin(a) * d, 22 + R() * 16, [[0, 0.4], [1, 0]]); }
  rad(448, 64, 62, [[0, 1], [0.55, 0.9], [1, 0]]);
  const cell = (i) => ({ u0: (i * 128 + 1) / 512, u1: (i * 128 + 127) / 512, v0: 1 / 128, v1: 127 / 128 });
  return { c, S: { glow: cell(0), ring: cell(1), puff: cell(2), dot: cell(3) } };
}

const INST = 16;
const TREE = /oak|birch|grove|maple|pine|^far_/;
const SMALL = /flowers|tuft|reeds|sheaves|frostshrub|lilies|pebble|sign|barrels/;
const ALIAS = { far_gold: ["far_maple", [1.15, 1.3, 0.8]], far_grove: ["far_oak", [0.85, 0.95, 1.0]], watch: ["turret", [1, 1, 1]] };

// ---------------------------------------------------------------- the diorama
class Realm {
  constructor(root, host, R, imgs, scenery, quality) {
    this.root = root; this.host = host; this.R = R; this.quality = quality; this.B = BUDGET[quality];
    const c = (this.canvas = document.createElement("canvas"));
    c.className = "realm-gl"; c.setAttribute("aria-hidden", "true");
    const coarse = matchMedia("(pointer: coarse)").matches;
    const gl = (this.gl = c.getContext("webgl2", { antialias: !coarse && quality !== "low", alpha: false, powerPreference: "high-performance" }));
    if (!gl) throw new Error("WebGL2 unavailable");
    this.calmQ = matchMedia("(prefers-reduced-motion: reduce)");
    this.calm = this.calmQ.matches;
    this.time = 20; this.raf = 0; this.on = false; this.dirty = true; this.ease = 1; this.slow = 0;
    this.n = -1; this.march = null; this.veil = 2400; this.walked = -1;

    this.ground = sampler(R);
    this.snowAt = sampler(R, R.masks, 4, 1);
    this.wetAt = sampler(R, R.masks, 4, 0);
    const b = R.bridge;
    this.walk = (x, z) => {
      const a = (x - b.x) * b.dx + (z - b.z) * b.dz;
      if (Math.abs(a) < b.len / 2 && Math.abs(-(x - b.x) * b.dz + (z - b.z) * b.dx) < 30) { const q = a / (b.len / 2); return Math.max(this.ground(x, z), b.y + b.rise * (1 - q * q)); }
      return this.ground(x, z);
    };
    this.surface = (x, z) => Math.max(this.walk(x, z), x > R.water[2] ? R.water[1] : R.water[0]);

    this.cam = new RealmCam();
    // the eye rides over a smoothed lie of the land
    this.cam.ground = (x, z) => { let s = 0; for (const [i, j] of [[0, 0], [120, 0], [-120, 0], [0, 120], [0, -120]]) s += clamp(this.ground(x + i, z + j), 0, 80); return s / 5; };

    this.init(imgs, scenery);
    this.mount();
    loadModel(HERO).then((m) => { this.hero = { m, actor: new Actor(m), x: 0, z: 0, yaw: 0, cheer: -1 }; this.placeHero(); this.dirty = true; this.kick(); }).catch(() => {});
  }

  // ---------- setup ----------
  init(imgs, { packs, have }) {
    const gl = this.gl, R = this.R, low = this.quality === "low";
    this.P = {
      sky: compile(gl, FULL_VS, SKY_FS), grade: compile(gl, FULL_VS, GRADE_FS), land: compile(gl, LAND_VS, LAND_FS), water: compile(gl, WATER_VS, WATER_FS),
      prop: compile(gl, PROP_VS, PROP_FS), propD: compile(gl, PROP_VS, PROP_DEPTH_FS), depth: compile(gl, DEPTH_VS, DEPTH_FS),
      cloud: compile(gl, CLOUD_VS, CLOUD_FS), bird: compile(gl, BIRD_VS, BIRD_FS),
    };
    this.noise = texture(gl, noiseCanvas(128), { repeat: true });
    let land = imgs.land;
    if (low) { const c = document.createElement("canvas"); c.width = land.width >> 1; c.height = land.height >> 1; c.getContext("2d").drawImage(land, 0, 0, c.width, c.height); land = c; }
    this.mapTex = texture(gl, land);
    const an = gl.getExtension("EXT_texture_filter_anisotropic");
    if (an && !low) gl.texParameterf(gl.TEXTURE_2D, an.TEXTURE_MAX_ANISOTROPY_EXT, 4);
    this.rockTex = texture(gl, imgs.rock, { repeat: true });
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    const A = glowAtlas(); this.S = A.S; this.glowTex = texture(gl, A.c);
    this.under = new Batch(gl); this.aloft = new Batch(gl);
    this.st = { r: 1, g: 1, b: 1, a: 1, flash: 0, add: 0, frost: 0, sil: 0 };
    this.skin = new Skinner(gl, true, FIGURE);
    this.solids = new Solids(gl);
    this.landM = this.mesh(landMesh(R, low ? 2 : 1), [3, 3, 4]);
    this.waterM = this.mesh(waterMesh(R), [3, 2]);

    // scenery
    this.models = {};
    for (const pk of packs) {
      const tex = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, pk.bitmap);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      for (const m of Object.values(pk.props)) this.models[m.name] = { m, tex, gpu: null };
    }
    this.kinds = new Map(); this.marks = []; this.spinners = []; this.loose = new Map();
    const rnd = seeded(99);
    const add = (k, x, y, z, s, yaw, col = [1, 1, 1], o = {}) => {
      let M = this.models[k];
      if (!M) return null;
      let K = this.kinds.get(k);
      if (!K) this.kinds.set(k, (K = { M, list: [], data: null }));
      const [lo, hi] = M.m.box, S = R.unit * s;
      const it = { k, x, y, z, S, c: Math.cos(yaw), n: Math.sin(yaw), yaw, col, snow: this.snowAt(x, z) / 255, sy: 1, glow: 0, fade: 1, keep: 0, spin: 0,
        r: Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) * S * 0.6 + 10, my: y + ((lo[1] + hi[1]) / 2) * S, ...o };
      K.list.push(it);
      return it;
    };
    let t = 0, pk = 0;
    for (const p of R.props) {
      let k = p.k, col = [1, 1, 1];
      if (k.startsWith("peak")) { add(k, p.x, p.y, p.z, p.s, p.yaw, [1, 1, 1], { sy: R.peaks[pk++] || 1, snow: 0, cast: false, keep: 0.25 }); continue; }
      const tree = TREE.test(k);
      if (tree && k.startsWith("far_") && ((t++ * 0.618) % 1) > this.B.trees) continue;
      if (low && SMALL.test(k)) continue;
      // the modelled woods stand in for the kinds only made here
      if (ALIAS[k] && have.has(ALIAS[k][0]) && !have.has(k)) [k, col] = ALIAS[k];
      if (tree) { const v = 0.88 + rnd() * 0.22, w = (rnd() - 0.5) * 0.12; col = [col[0] * v * (1 + w), col[1] * v, col[2] * v * (1 - w)]; }
      if (/cliff|crag|rocks|boulder/.test(k) && p.x > 440 && p.x < 930 && p.y < 120) col = [1.12, 0.82, 0.7];
      const it = add(k, p.x, p.y, p.z, p.s * (tree && this.B.trees < 1 ? 1.12 : 1), p.yaw, col, { cast: !SMALL.test(k) });
      if (!it) continue;
      if (k === "citadel") it.snow = 0.35;
      for (const [name, at] of Object.entries(this.models[k].m.at || {})) {
        const kind = name.replace(/\d+$/, ""), w = this.place(it, at);
        if (kind === "hub") { const s = add("sails", w[0], w[1], w[2], p.s, p.yaw, [1, 1, 1], { cast: true }); if (s) this.spinners.push(s); }
        else this.marks.push({ kind, x: w[0], y: w[1], z: w[2], of: k, s: p.s });
      }
    }
    this.sites = SITES.map(([x, z], i) => ({ x, z, y: this.walk(x, z), i }));
    for (const K of this.kinds.values()) K.data = new Float32Array(K.list.length * INST);

    this.stones = wayStones().map((L) => L.map((s) => ({ ...s, y: this.walk(s.x, s.z) })));

    // shadows of what stands still
    const c = [640, 40, 450], V = lookAt(c.map((v, i) => v + SUN[i] * 2500), c);
    this.lightVP = mul4(ortho(1050, 800, 4200), V.m);
    this.shadow(this.B.shadow);

    // clouds
    this.cloudM = this.instanced(ball(this.quality === "high" ? 2 : 1), 3, 64);
    this.clouds = [];
    const cr = seeded(4);
    const lanes = [[-60, 300], [80, 250], [1180, 230], [1320, 260], [20, 330], [1100, 200], [560, 340], [300, 320]];
    for (let i = 0; i < this.B.clouds; i++) {
      const [z, y] = lanes[i % lanes.length], size = 50 + cr() * 40, puffs = [];
      const n = low ? 4 : 6;
      for (let k = 0; k < n; k++) { const u = k / (n - 1) - 0.5; puffs.push([u * size * 2.6 + (cr() - 0.5) * 20, (1 - Math.abs(u) * 1.6) * size * 0.35 + cr() * 10, (cr() - 0.5) * size * 0.8, size * (0.75 - Math.abs(u) * 0.6) * (0.8 + cr() * 0.4)]); }
      this.clouds.push({ x: -500 + ((i + cr() * 0.6) / this.B.clouds) * 2300, y: y + (z > 200 && z < 1000 ? 120 : 0), z: z + (cr() - 0.5) * 80, size, puffs, v: 6 + cr() * 6, high: z > 200 && z < 1000 });
    }
    // birds
    const bm = birdMesh();
    this.birdM = this.instanced({ v: bm }, 2, 16, [3, 1]);
    this.flocks = [{ cx: 330, cz: 520, r: 190, y: 190, n: 5, a: 0, v: 0.16 }, { cx: 760, cz: 420, r: 150, y: 230, n: 3, a: 2, v: -0.2 }, { cx: 1100, cz: 560, r: 160, y: 210, n: 3, a: 4, v: 0.14 }].slice(0, low ? 1 : 3);

    this.motes = [];
    for (let i = 0; i < 150 * this.B.motes; i++) this.motes.push({ x: rand(-50, 1330), z: rand(150, 950), h: rand(0, 160), p: rand(0, 6.28), s: rand(0.6, 1.4) });
    this.puffs = []; this.sparks = []; this.emit = 0;
    this.lampBuf = new Float32Array(LAMPS * 4); this.lampCol = new Float32Array(LAMPS * 3);
    const cit = R.props.find((p) => p.k === "citadel");
    this.citadel = cit ? { x: cit.x - Math.sin(cit.yaw) * 60, y: cit.y, z: cit.z - Math.cos(cit.yaw) * 60 } : null;
  }
  place(it, at) { const x = at[0] * it.S, z = at[2] * it.S; return [it.x + x * it.c + z * it.n, it.y + at[1] * it.S, it.z - x * it.n + z * it.c]; }

  mesh(M, layout) {
    const gl = this.gl, vao = gl.createVertexArray(), stride = layout.reduce((a, b) => a + b, 0) * 4;
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, M.v, gl.STATIC_DRAW);
    let off = 0;
    layout.forEach((n, i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, stride, off); off += n * 4; });
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, M.i, gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    return { vao, n: M.i.length };
  }
  instanced(M, slots, cap, layout = [3]) {
    const gl = this.gl, vao = gl.createVertexArray(), stride = layout.reduce((a, b) => a + b, 0);
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, M.v, gl.STATIC_DRAW);
    let off = 0;
    layout.forEach((n, i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, stride * 4, off * 4); off += n; });
    if (M.i) { gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, M.i, gl.STATIC_DRAW); }
    const buf = gl.createBuffer(), data = new Float32Array(cap * slots * 4);
    gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, data.byteLength, gl.DYNAMIC_DRAW);
    for (let i = 0; i < slots; i++) { const l = layout.length + i; gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, 4, gl.FLOAT, false, slots * 16, i * 16); gl.vertexAttribDivisor(l, 1); }
    gl.bindVertexArray(null);
    return { vao, buf, data, cap, n: M.i ? M.i.length : M.v.length / stride };
  }
  gpu(M) {
    if (M.gpu) return M.gpu;
    const gl = this.gl, m = M.m, g = (M.gpu = { vao: gl.createVertexArray(), cap: 0, type: m.index instanceof Uint32Array ? gl.UNSIGNED_INT : gl.UNSIGNED_SHORT });
    gl.bindVertexArray(g.vao);
    const att = (loc, arr, n, type, nrm, stride = 0) => { gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, arr, gl.STATIC_DRAW); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, n, type, nrm, stride, 0); };
    att(0, m.pos, 3, gl.FLOAT, false); att(1, m.nrm, 3, gl.BYTE, true, 4); att(2, m.uv, 2, gl.UNSIGNED_SHORT, true); att(3, m.col, 4, gl.UNSIGNED_BYTE, true); att(4, m.fx, 4, gl.UNSIGNED_BYTE, true);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, m.index, gl.STATIC_DRAW);
    g.inst = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, g.inst);
    for (let i = 0; i < 4; i++) { gl.enableVertexAttribArray(5 + i); gl.vertexAttribPointer(5 + i, 4, gl.FLOAT, false, INST * 4, i * 16); gl.vertexAttribDivisor(5 + i, 1); }
    gl.bindVertexArray(null);
    return g;
  }
  fill(d, o, it) {
    d[o] = it.x; d[o + 1] = it.y; d[o + 2] = it.z; d[o + 3] = it.S;
    d[o + 4] = it.c; d[o + 5] = it.n; d[o + 6] = Math.cos(it.spin); d[o + 7] = Math.sin(it.spin);
    d[o + 8] = it.col[0]; d[o + 9] = it.col[1]; d[o + 10] = it.col[2]; d[o + 11] = it.snow;
    d[o + 12] = it.sy; d[o + 13] = it.glow; d[o + 14] = it.fade; d[o + 15] = it.keep;
  }
  drawKind(M, data, n) {
    if (!n) return;
    const gl = this.gl, g = this.gpu(M);
    gl.bindVertexArray(g.vao); gl.bindBuffer(gl.ARRAY_BUFFER, g.inst);
    if (n > g.cap) { g.cap = Math.max(n, 8); gl.bufferData(gl.ARRAY_BUFFER, g.cap * INST * 4, gl.DYNAMIC_DRAW); }
    gl.bufferSubData(gl.ARRAY_BUFFER, 0, data, 0, n * INST);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, M.tex);
    gl.drawElementsInstanced(gl.TRIANGLES, M.m.index.length, g.type, 0, n);
    this.calls++; this.tris += (M.m.index.length / 3) * n;
  }
  put(k, x, y, z, S, col, glow = 0, sy = 1, yaw = 0) {
    const M = this.models[k]; if (!M) return;
    let L = this.loose.get(k);
    if (!L) this.loose.set(k, (L = { M, data: new Float32Array(INST * 256), n: 0 }));
    if ((L.n + 1) * INST > L.data.length) { const d = new Float32Array(L.data.length * 2); d.set(L.data); L.data = d; }
    const d = L.data, o = L.n++ * INST;
    d[o] = x; d[o + 1] = y; d[o + 2] = z; d[o + 3] = S; d[o + 4] = Math.cos(yaw); d[o + 5] = Math.sin(yaw); d[o + 6] = 1; d[o + 7] = 0;
    d[o + 8] = col[0]; d[o + 9] = col[1]; d[o + 10] = col[2]; d[o + 11] = 0; d[o + 12] = sy; d[o + 13] = glow; d[o + 14] = 1; d[o + 15] = 1;
  }
  shadow(size) {
    const gl = this.gl, tex = (this.sm = gl.createTexture());
    this.smSize = size;
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, size, size);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    const fb = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, tex, 0);
    gl.drawBuffers([gl.NONE]); gl.readBuffer(gl.NONE);
    gl.viewport(0, 0, size, size);
    gl.depthMask(true); gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.disable(gl.CULL_FACE);
    gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(2, 4);
    gl.useProgram(this.P.depth.p); gl.uniformMatrix4fv(this.P.depth.u.uVP, false, this.lightVP);
    gl.bindVertexArray(this.landM.vao); gl.drawElements(gl.TRIANGLES, this.landM.n, gl.UNSIGNED_INT, 0);
    const u = this.P.propD.u;
    gl.useProgram(this.P.propD.p); gl.uniformMatrix4fv(u.uVP, false, this.lightVP); gl.uniform1f(u.uWind, 0); gl.uniform1i(u.uTex, 0);
    for (const K of this.kinds.values()) { let n = 0; for (const it of K.list) if (it.cast) this.fill(K.data, n++ * INST, it); this.drawKind(K.M, K.data, n); }
    gl.disable(gl.POLYGON_OFFSET_FILL);
    gl.bindVertexArray(null); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.deleteFramebuffer(fb);
  }

  // ---------- page ----------
  mount() {
    // a fresh copy of the view leaves the handlers of the flat map behind
    const root = this.root;
    this.flatView = root.querySelector(".realm-view");
    this.view = this.flatView.cloneNode(true);
    this.flatView.replaceWith(this.view);
    this.layer = this.view.querySelector(".realm-nodes");
    const btn = (this.resetBtn = document.createElement("button"));
    btn.type = "button"; btn.className = "c-round realm-reset"; btn.id = "realm-reset"; btn.hidden = true;
    btn.setAttribute("aria-label", "Reset view"); btn.dataset.hint = "Reset view";
    btn.innerHTML = `<span class="c-round-frame"><img src="/ui/v3/view/reset.webp" alt="" draggable="false"></span>`;
    btn.onclick = (ev) => { ev.stopPropagation(); this.host.sfx?.("click"); this.cam.glideTo(this.cam.home, 0.8, this.calm); this.kick(); };
    this.view.prepend(this.canvas);
    this.view.after(btn);
    this.root.classList.add("realm3d");
    this.ac = new AbortController();
    const sig = { signal: this.ac.signal };
    this.canvas.addEventListener("webglcontextlost", (ev) => { ev.preventDefault(); this.fail(); }, sig);
    this.repaint = new MutationObserver(() => { this.sync(); this.adopt(); });
    this.repaint.observe(this.layer, { childList: true });
    this.watch = new MutationObserver(() => { if (this.root.hidden) this.stop(); });
    this.watch.observe(this.root, { attributes: true, attributeFilter: ["hidden"] });
    addEventListener("resize", () => { if (this.on) { this.resize(); this.kick(); } }, sig);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) this.kick(); }, sig);
    this.calmQ.addEventListener?.("change", () => { this.calm = this.calmQ.matches; if (this.calm) this.arrive(); this.dirty = true; this.kick(); }, sig);
    this.bindInput(sig);
    this.adopt();
  }
  fail() {
    if (this.dead) return;
    this.dispose();
    this.host.fail?.();
  }
  dispose() {
    this.dead = true; this.stop(); this.ac.abort(); this.watch.disconnect(); this.repaint.disconnect();
    this.canvas.remove(); this.resetBtn.remove(); this.view.replaceWith(this.flatView);
    this.root.classList.remove("realm3d", "realm3d-wait");
    this.gl.getExtension("WEBGL_lose_context")?.loseContext();
  }

  adopt() {
    this.nodes = [...this.layer.querySelectorAll(".node")].map((el) => {
      const i = el.dataset.i !== undefined ? +el.dataset.i : LAST;
      return { el, s: this.sites[i], x: NaN, y: NaN, k: 0, z: 0, off: null };
    });
    if (this.march) for (const n of this.nodes) if (n.s.i === this.march.to) n.el.classList.add("await");
    this.dirty = true;
    this.placeNodes();
    this.kick();
  }
  placeNodes() {
    const cam = this.cam, P = [0, 0, 0];
    for (const n of this.nodes || []) {
      cam.project(n.s.x, n.s.y + 2, n.s.z, P);
      const k = Math.round(nodeScale(cam, P[2]) * 100) / 100, x = Math.round(P[0] * 2) / 2, y = Math.round(P[1] * 2) / 2;
      const off = P[2] <= 0 || x < -120 || x > cam.W + 120 || y < -80 || y > cam.H + 160;
      if (off !== n.off) { n.off = off; n.el.classList.toggle("away", off); }
      if (off) continue;
      if (x !== n.x || y !== n.y) { n.x = x; n.y = y; n.el.style.setProperty("--x", `${x}px`); n.el.style.setProperty("--y", `${y}px`); }
      if (k !== n.k) { n.k = k; n.el.style.setProperty("--k", k); }
      const z = clamp(Math.round(800 - P[2] / 8), 1, 890);
      if (z !== n.z) { n.z = z; n.el.style.zIndex = z; }
    }
  }

  resize() {
    const W = this.view.clientWidth || innerWidth, H = this.view.clientHeight || innerHeight, cam = this.cam;
    const k = pixelRatio(this.quality, devicePixelRatio, W, H) * this.ease;
    const cw = Math.round(W * k), ch = Math.round(H * k);
    if (this.canvas.width !== cw || this.canvas.height !== ch) { this.canvas.width = cw; this.canvas.height = ch; }
    if (W !== this.W || H !== this.H) {
      const home = !this.W || !cam.away, turned = this.W && upright(W, H) !== upright(this.W, this.H);
      this.W = W; this.H = H;
      cam.resize(W, H);
      this.layer.style.setProperty("--u", `${nodeUnit(W, H)}px`);
      cam.home = cam.homeFor(SITES[frontierOf(Math.max(0, this.n))]);
      if (home || turned) cam.reset(true); else { cam.limit(); cam.snap(); }
    }
    this.dirty = true;
    this.placeNodes();
  }

  // ---------- progress ----------
  sync() {
    const { n } = this.host.state();
    if (n === this.n) return;
    const first = this.n < 0;
    this.n = n;
    this.cam.home = this.cam.homeFor(SITES[frontierOf(n)]);
    if (!this.march || this.march.to !== n) {
      this.march = null; this.veil = veilEdge(n); this.placeHero();
      if (!first && this.on) this.cam.glideTo(this.cam.home, 0.8, this.calm);
    }
    this.dirty = true; this.kick();
  }
  placeHero() {
    const h = this.hero; if (!h) return;
    if (this.march) { this.stepHero(0); return; }
    const r = this.rest();
    h.x = r.x; h.z = r.z; h.yaw = this.restYaw(r);
    h.actor.show("idle", 0.2, 0);
  }
  rest() {
    if (this.restFor?.n !== this.n) {
      const fits = (x, z, cx, cz) => this.wetAt(x, z) < 5 && Math.abs(this.walk(x, z) - this.walk(cx, cz)) < 14 && Math.abs(this.ground(x, z) - this.walk(x, z)) < 1
        && !this.R.props.some((p) => !SMALL.test(p.k) && !p.k.startsWith("peak") && (Math.hypot(p.x - x, p.z - z) < (TREE.test(p.k) ? 24 : 22) * Math.max(0.6, p.s)
          || (TREE.test(p.k) && Math.abs(p.x - x) < 22 && p.z > z && p.z - z < 50)));
      this.restFor = { n: this.n, at: restAt(Math.max(0, this.n), fits) };
    }
    return this.restFor.at;
  }
  // At rest the hero half turns to the viewer.
  restYaw(r) { return turnTo(Math.atan2(r.dx, r.dy), 0, 0.6); }

  start() {
    if (this.dead) return;
    const st = this.host.state();
    const fresh = st.opened > 0 && st.opened === st.n && this.walked !== st.opened;
    this.on = true;
    if (st.opened <= 0) this.walked = -1;
    this.march = null;
    for (const n of this.nodes) n.el.classList.remove("await");
    this.n = st.n;
    this.resize();
    const cam = this.cam;
    cam.home = cam.homeFor(SITES[frontierOf(st.n)]);
    this.veil = veilEdge(st.n);
    if (fresh && !this.calm) {
      this.walked = st.opened;
      this.march = { to: st.n, way: WAYS[st.n - 1], t: 0, from: veilEdge(st.n - 1), goal: veilEdge(st.n) };
      this.veil = this.march.from;
      for (const n of this.nodes) if (n.s.i === st.n) n.el.classList.add("await");
      cam.glideTo(cam.homeFor(SITES[st.n === LAST ? 8 : st.n - 1]), 0, true);
      cam.glideTo(cam.home, MARCH.wait + MARCH.walk);
    } else {
      if (fresh) this.walked = st.opened;
      const at = st.focus ? toWorld(st.focus) : null;
      const to = at ? cam.homeFor(at) : cam.home;
      if (this.calm || (this.seen === st.n && at)) cam.glideTo(to, 0, true);
      else {
        // sweep in over the country
        cam.glideTo({ ...to, zoom: to.zoom * 1.18, pitch: to.pitch + 0.1, yaw: -0.12 }, 0, true);
        cam.glideTo(to, 1.3);
      }
    }
    this.seen = st.n;
    this.placeHero();
    this.adopt();
    this.last = performance.now();
    this.frame(this.last);
    this.root.classList.remove("realm3d-wait");
    this.kick();
  }
  stop() { this.on = false; cancelAnimationFrame(this.raf); this.raf = 0; this.held?.clear(); }
  kick() { if (this.on && !this.raf && !this.dead) { this.last = this.last && performance.now() - this.last < 200 ? this.last : performance.now(); this.raf = requestAnimationFrame((t) => this.loop(t)); } }
  loop(now) {
    this.raf = 0;
    if (!this.on || this.root.hidden || document.hidden) return;
    // behind a dialog or the compendium the view rests
    const covered = this.host.covered?.();
    const gap = covered ? 250 : 1000 / this.B.fps - 4;
    if (now - this.last < gap && !this.dirty) { this.raf = requestAnimationFrame((t) => this.loop(t)); return; }
    if (covered === 2 && !this.dirty) { this.last = now; this.raf = requestAnimationFrame((t) => this.loop(t)); return; }
    const raw = (now - this.last) / 1000;
    this.last = now;
    // the march waits for the dialog over it to close
    if (this.march && covered && this.march.t < MARCH.wait) { this.march.held = true; this.cam.glide = null; }
    else if (this.march?.held) { this.march.held = false; this.cam.glideTo(this.cam.home, MARCH.wait + MARCH.walk); }
    const busy = this.frame(now, clamp(raw, 0, 0.05));
    this.govern(raw);
    if (busy || !this.calm) this.raf = requestAnimationFrame((t) => this.loop(t));
  }
  govern(raw) {
    if (this.calm || this.host.locked || raw > 0.5 || this.ease < 0.65) return;
    this.slow = this.slow * 0.97 + (raw > (this.B.fps < 60 ? 0.06 : 0.042) ? 0.03 : 0);
    if (this.slow > 0.75) { this.slow = 0; this.ease *= 0.85; this.resize(); }
  }
  frame(now, dt = 0) {
    const moved = this.cam.step(dt, this.calm);
    const away = this.cam.away;
    if (this.resetBtn.hidden === away) this.resetBtn.hidden = !away;
    if (this.calm && !moved && !this.dirty) return false;
    this.dirty = false;
    const sdt = this.calm ? 0 : dt;
    this.time += sdt;
    this.update(sdt);
    this.render();
    this.placeNodes();
    return moved;
  }

  arrive() {
    if (!this.march) return;
    const s = this.sites[this.march.to];
    this.veil = this.march.goal; this.march = null;
    for (const n of this.nodes) if (n.el.classList.contains("await")) { n.el.classList.remove("await"); n.el.classList.add("arrived"); }
    if (this.calm) { this.placeHero(); return; }
    this.host.sfx?.("ready");
    const col = s.i === LAST ? [1, 0.5, 0.25] : [1, 0.82, 0.4];
    this.burst = { s, t: 0, col };
    for (let i = 0; i < 26; i++) { const a = rand(0, 6.28), v = rand(20, 70); this.sparks.push({ x: s.x, y: s.y + 10, z: s.z, vx: Math.cos(a) * v, vy: rand(40, 110), vz: Math.sin(a) * v, age: 0, life: rand(0.7, 1.3), col }); }
    if (this.hero) this.hero.cheer = 0;
  }
  stepHero(dt) {
    const h = this.hero, M = this.march;
    if (M) {
      M.t += M.held ? 0 : dt;
      const m = marchAt(M.t, M.way.len);
      M.d = m.d; M.u = m.u;
      this.veil = lerp(M.from, Math.min(M.goal, 1500), ease((M.t - MARCH.wait) / (MARCH.walk + 0.2)));
      if (h) {
        const p = along(M.way, m.d), q = along(M.way, m.d + 12), moved = Math.hypot(p.x - h.x, p.y - h.z);
        h.x = p.x; h.z = p.y;
        const goal = Math.atan2(q.x - p.x, q.y - p.y);
        h.yaw = dt ? turnTo(h.yaw, goal, Math.min(1, dt * 10)) : goal;
        const w = h.actor.info("walk");
        if (m.walking) h.actor.play("walk", dt, clamp((moved / Math.max(dt, 1e-3)) * w.dur / ((w.stride || 1) * HERO_H), 0.8, 2.2), 0.15);
        else h.actor.play("idle", dt);
        if (m.walking && Math.random() < dt * 30) this.sparks.push({ x: h.x + rand(-6, 6), y: this.walk(h.x, h.z) + rand(4, 20), z: h.z + rand(-6, 6), vx: 0, vy: rand(10, 30), vz: 0, age: 0, life: 0.8, col: [1, 0.8, 0.4] });
      }
      if (m.done) this.arrive();
    } else if (h) {
      const r = this.rest(), dx = r.x - h.x, dz = r.z - h.z, d = Math.hypot(dx, dz);
      if (d > 1 && dt > 0) {
        const st = Math.min(d, 80 * dt);
        h.x += (dx / d) * st; h.z += (dz / d) * st;
        h.yaw = turnTo(h.yaw, Math.atan2(dx, dz), Math.min(1, dt * 10));
        h.actor.play("walk", dt, 1.6, 0.1); h.actor.step(dt);
        return;
      }
      h.yaw = turnTo(h.yaw, this.restYaw(r), Math.min(1, dt * 4));
      if (h.cheer >= 0) { h.cheer += dt; if (h.actor.play("attack", dt, 0.9, 0.12) >= 1) h.cheer = -1; }
      else h.actor.play("idle", dt, 1, 0.25);
    }
    h?.actor.step(dt);
  }

  update(dt) {
    this.stepHero(dt);
    for (const s of this.spinners) s.spin -= dt * 0.9;
    for (const c of this.clouds) { c.x += c.v * dt; if (c.x > 1900) c.x = -600; }
    for (const f of this.flocks) f.a += f.v * dt;
    if (this.burst && (this.burst.t += dt) > 1.4) this.burst = null;
    for (const s of this.sparks) { s.age += dt; s.x += s.vx * dt; s.y += s.vy * dt; s.z += s.vz * dt; s.vy -= 60 * dt; s.vx *= 0.97; s.vz *= 0.97; }
    this.sparks = this.sparks.filter((s) => s.age < s.life);
    // chimney smoke
    this.emit += dt * this.B.motes;
    while (this.emit > 0.25) {
      this.emit -= 0.25;
      for (const m of this.marks) if (m.kind === "smoke" && Math.random() < 0.5) this.puffs.push({ x: m.x, y: m.y, z: m.z, age: 0, life: rand(3, 4.5), dark: m.of === "forge" || m.of === "furnace", r: rand(0, 6) });
      if (this.citadel && Math.random() < 0.6) this.puffs.push({ x: this.citadel.x + rand(-20, 30), y: this.citadel.y + 150, z: this.citadel.z - 20, age: 0, life: 6, dark: true, big: true, r: rand(0, 6) });
    }
    for (const p of this.puffs) { p.age += dt; p.x += (p.big ? 12 : 6) * dt; p.y += (p.big ? 16 : 11) * dt; }
    this.puffs = this.puffs.filter((p) => p.age < p.life);
  }

  // ---------- drawing ----------
  style(r, g, b, a, add = 0) { const s = this.st; s.r = r; s.g = g; s.b = b; s.a = a; s.add = add; return s; }
  flat(sp, x, y, z, r, st) { this.under.span(x, y, z, r, 0, 0, 0, 0, -r, this.S[sp], st); }
  glow(sp, x, y, z, r, st, ry = r, rot = 0) {
    const { r: R, u: U, f: F } = this.cam.view, k = Math.min(r * 0.7, 60), c = Math.cos(rot), s = Math.sin(rot);
    this.aloft.span(x - F[0] * k, y - F[1] * k, z - F[2] * k, (R[0] * c + U[0] * s) * r, (R[1] * c + U[1] * s) * r, (R[2] * c + U[2] * s) * r,
      (U[0] * c - R[0] * s) * ry, (U[1] * c - R[1] * s) * ry, (U[2] * c - R[2] * s) * ry, this.S[sp], st);
  }
  common(u) {
    const gl = this.gl, R = this.R, cam = this.cam;
    if (u.uVP) gl.uniformMatrix4fv(u.uVP, false, cam.vp);
    gl.uniform3fv(u.uSun, SUN); gl.uniform3fv(u.uEye, cam.eye);
    if (u.uKey) gl.uniform3fv(u.uKey, KEY);
    if (u.uShade) gl.uniform3fv(u.uShade, SHADE);
    if (u.uHaze) gl.uniform3fv(u.uHaze, HAZE);
    if (u.uAir) gl.uniform4f(u.uAir, this.time, this.quality === "low" ? 0 : 1, this.veil, 0);
    if (u.uArea) gl.uniform4f(u.uArea, R.x0, R.z0, 1 / ((R.w - 1) * R.cell), 1 / ((R.h - 1) * R.cell));
    if (u.uLamp) { gl.uniform4fv(u.uLamp, this.lampBuf); gl.uniform3fv(u.uLampCol, this.lampCol); }
    gl.activeTexture(gl.TEXTURE4); gl.bindTexture(gl.TEXTURE_2D, this.noise); gl.uniform1i(u.uNoise ?? null, 4);
    gl.activeTexture(gl.TEXTURE5); gl.bindTexture(gl.TEXTURE_2D, this.sm); gl.uniform1i(u.uShadow ?? null, 5);
    gl.activeTexture(gl.TEXTURE0);
    if (u.uLightVP) gl.uniformMatrix4fv(u.uLightVP, false, this.lightVP);
    if (u.uTexel) gl.uniform1f(u.uTexel, 1 / this.smSize);
  }
  light() {
    const T = this.time, L = [], fl = 0.85 + Math.sin(T * 9) * 0.08 + Math.sin(T * 5.3) * 0.07;
    const f = this.sites[frontierOf(Math.max(0, this.n))];
    if (!this.march) L.push([f.x, f.y + 30, f.z, 120, f.i === LAST ? [0.9, 0.35, 0.15] : [0.6, 0.42, 0.16], 0.8 + Math.sin(T * 3) * 0.2]);
    if (this.march && this.hero) L.push([this.hero.x, this.walk(this.hero.x, this.hero.z) + 30, this.hero.z, 110, [0.9, 0.65, 0.25], 1]);
    if (this.citadel) L.push([this.citadel.x - 20, this.citadel.y + 50, this.citadel.z + 50, 190, [0.9, 0.25, 0.1], fl]);
    const cr = this.marks.filter((m) => m.kind === "glow" && m.s > 1.5).slice(0, 3);
    for (const m of cr) L.push([m.x, m.y + 10, m.z, 90, [0.15, 0.4, 0.8], 0.6 + Math.sin(T * 1.7 + m.x) * 0.2]);
    for (const m of this.marks) if (m.kind === "forge" || (m.kind === "light" && m.of === "castle")) L.push([m.x, m.y + 20, m.z, 90, [0.6, 0.36, 0.14], fl * 0.7]);
    this.lampBuf.fill(0);
    L.slice(0, this.quality === "low" ? 4 : LAMPS).forEach(([x, y, z, r, c, k], i) => { this.lampBuf.set([x, y, z, r], i * 4); this.lampCol.set([c[0] * k, c[1] * k, c[2] * k], i * 3); });
  }

  gather() {
    const T = this.time, S = this.solids, n = Math.max(0, this.n), M = this.march, cam = this.cam;
    for (const B of [this.under, this.aloft]) { B.begin(); B.space(cam.vp, true); B.use(this.glowTex); }

    // the road of progress
    const DONE = [1, 0.9, 0.62], NEXT = [1, 0.8, 0.36], TODO = [0.42, 0.34, 0.3];
    this.stones.forEach((L, i) => {
      const walked = i < n, next = i === n - 1, legend = i === LAST - 1;
      if (legend && !walked) return;
      const len = WAYS[i].len, upto = M && next ? M.d || 0 : Infinity;
      for (const s of L) {
        if (!walked || s.d > upto) { if (!legend) this.put("waystone", s.x, s.y, s.z, 5, TODO, -0.8, 0.8); continue; }
        const wave = next ? Math.max(0, Math.sin(s.d * 0.035 - T * 4)) : 0;
        const pop = M && next ? clamp((upto - s.d) / 30, 0, 1) : 1, hop = Math.sin(pop * Math.PI) * 10;
        const col = legend ? [1, 0.55, 0.35] : next ? [1, 0.8 + wave * 0.2, 0.36 + wave * 0.4] : DONE;
        this.put("waystone", s.x, s.y + 0.5 + hop + wave * 3, s.z, (next ? 7.5 + wave * 2.5 : 6.5) * (0.4 + 0.6 * pop), col, next ? 0.2 + wave * 0.3 : -0.1, 1.5);
      }
      if (next && !this.calm) {
        const d = M ? upto : (T * 110) % (len + 80);
        if (d <= len) { const p = along(WAYS[i], d), y = this.walk(p.x, p.y); this.glow("glow", p.x, y + 8, p.y, 30, this.style(1, 0.8, 0.4, 0.7, 1)); if (!M) S.stand("gem", p.x, y + 12, p.y, 9, 9, NEXT, { yaw: T * 5, glow: 1 }); }
      }
    });

    // the sites
    for (const s of this.sites) {
      const open = s.i === n && !M, done = s.i < n, red = s.i === LAST;
      const c = red ? [1, 0.42, 0.2] : [1, 0.78, 0.36], big = red || STAGES[s.i].boss ? 1.25 : 1;
      if (open) {
        const pulse = 0.8 + Math.sin(T * 3) * 0.2, w = (T * 0.55) % 1;
        this.flat("glow", s.x, s.y + 5, s.z, 75 * big, this.style(c[0], c[1], c[2], 0.6 * pulse, 1));
        this.flat("ring", s.x, s.y + 5, s.z, (34 + w * 40) * big, this.style(c[0], c[1], c[2], (1 - w) * 0.9, 1));
        S.stand("pillar", s.x, s.y, s.z, 22 * big, 130, c, { a: 0.22 * pulse, time: T, seed: s.i });
        for (let k = 0; k < 3; k++) { const a = T * 1.6 + k * 2.09; S.tumble("gem", s.x + Math.cos(a) * 36 * big, s.y + 14 + Math.sin(T * 2 + k) * 5, s.z + Math.sin(a) * 36 * big, 7, T * 3 + k, k + 1, c, { glow: 1 }); }
      } else if (done) this.flat("glow", s.x, s.y + 5, s.z, 50 * big, this.style(0.45, 0.65, 1, 0.3, 1));
      else if (red) this.flat("glow", s.x, s.y + 5, s.z, 60, this.style(1, 0.3, 0.15, 0.25 + Math.sin(T * 2) * 0.08, 1));
    }
    if (this.burst) {
      const { s, t, col } = this.burst, u = t / 1.4;
      S.stand("hoop", s.x, s.y, s.z, 20 + 90 * (1 - (1 - u) ** 3), 26 * (1 - u), col, { a: (1 - u) * 0.7, seed: 2 });
      S.stand("pillar", s.x, s.y, s.z, 30, 240, col, { a: (1 - u) * 0.5, time: t, seed: 3 });
      this.glow("glow", s.x, s.y + 30, s.z, 100, this.style(col[0], col[1], col[2], (1 - u) * 0.35, 1));
    }
    for (const s of this.sparks) this.glow("glow", s.x, s.y, s.z, 7, this.style(s.col[0], s.col[1], s.col[2], 1 - s.age / s.life, 1));

    // lights of the country
    for (const m of this.marks) {
      const dim = 1 - 0.6 * clamp((m.x - this.veil) / 150, 0, 1), f = 0.85 + Math.sin(T * 12 + m.x) * 0.1 + Math.sin(T * 7 + m.z) * 0.07;
      if (m.kind === "torch") { S.stand("flame", m.x, m.y - 1, m.z, 4 * m.s + 1, (13 * m.s + 3) * f, [1, 0.6, 0.2], { seed: m.x * 0.01, time: T, a: dim }); this.glow("glow", m.x, m.y + 6, m.z, 22 * f, this.style(1, 0.55, 0.18, 0.45 * dim, 1)); }
      else if (m.kind === "glow") this.glow("glow", m.x, m.y + 6, m.z, 26 * m.s, this.style(0.3, 0.65, 1, (0.28 + Math.sin(T * 1.6 + m.x) * 0.1) * dim, 1));
      else if (m.kind === "forge") this.glow("glow", m.x, m.y, m.z, 34 * f, this.style(1, 0.5, 0.15, 0.5 * dim, 1));
      else if (m.kind === "window") this.glow("glow", m.x, m.y, m.z, 16, m.of === "citadel" ? this.style(1, 0.3, 0.12, 0.6 * dim, 1) : this.style(1, 0.7, 0.3, 0.35 * dim, 1));
    }
    if (this.citadel) {
      const c = this.citadel, dim = 1 - 0.5 * clamp((c.x - this.veil) / 150, 0, 1);
      this.glow("glow", c.x + 20, c.y + 170, c.z - 30, 150, this.style(1, 0.25, 0.12, (0.3 + Math.sin(T * 1.3) * 0.08) * dim, 1));
    }
    for (const p of this.puffs) {
      const u = p.age / p.life, a = Math.sin(u * Math.PI) * (p.big ? 0.4 : 0.35), r = (p.big ? 30 : 7) * (1 + u * 2.5);
      this.glow("puff", p.x, p.y, p.z, r, p.big ? this.style(0.3, 0.16, 0.16, a) : p.dark ? this.style(0.55, 0.5, 0.5, a) : this.style(0.95, 0.93, 0.9, a), r, p.r + u);
    }

    // motes over the vale, leaves on the ridge, snow on the mere
    if (!this.calm) for (const m of this.motes) {
      const zone = m.x < 460 ? 0 : m.x < 915 ? 1 : 2, t = T * m.s + m.p * 10;
      const h = zone === 0 ? 15 + ((m.h + t * 4) % 90) : 170 - ((m.h + t * (zone === 1 ? 12 : 20)) % 170);
      const x = m.x + ((t * (zone ? 10 : 4)) % 120) + Math.sin(t + m.p) * 8, z = m.z + Math.cos(t * 0.7 + m.p) * 6, y = this.surface(x, z) + h;
      const fade = clamp(Math.min(h, 170 - h) / 20, 0, 1);
      if (zone === 2) this.glow("dot", x, y, z, 2.2 * m.s, this.style(1, 1, 1, 0.9 * fade));
      else if (zone === 1) { if (m.p < 4) S.tumble("leaf", x, y, z, 7 * m.s * fade, t * 3, m.p, m.p > 2 ? [1, 0.45, 0.15] : [1, 0.7, 0.2]); }
      else if (m.p < 3.5) this.glow("glow", x, y, z, 6, this.style(1, 0.9, 0.6, (0.4 + Math.sin(t * 2) * 0.3) * clamp(Math.min(h - 15, 105 - h) / 15, 0, 1), 1));
    }

    // mist lying over the veiled lands
    if (this.veil < 1400) for (let i = 0; i < 14; i++) {
      const x = this.veil + 60 + ((i * 137.5) % 700) + Math.sin(T * 0.1 + i) * 30, z = 200 + ((i * 211) % 700);
      if (x > 1500) continue;
      this.glow("puff", x, this.surface(x, z) + 50, z, 190, this.style(0.5, 0.5, 0.66, 0.16), 90, i);
    }

    const h = this.hero;
    if (h) {
      const y = this.walk(h.x, h.z);
      this.flat("glow", h.x + 6, y + 3, h.z - 3, 24, this.style(0.08, 0.05, 0.1, 0.7));
      this.flat("glow", h.x + 4, y + 2, h.z - 2, 16, this.style(0.08, 0.05, 0.1, 0.6));
      const top = Math.min(y + 8, Math.max(y, this.walk(h.x + 14, h.z), this.walk(h.x - 14, h.z), this.walk(h.x, h.z + 14), this.walk(h.x, h.z - 14)));
      this.flat("ring", h.x, top + 3, h.z, 20, this.style(0.55, 0.75, 1, 0.7, 0.6));
    }
  }

  render() {
    const gl = this.gl, cam = this.cam, P = this.P, T = this.time, W = this.canvas.width, H = this.canvas.height;
    this.calls = 0; this.tris = 0;
    this.light();
    this.gather();
    gl.viewport(0, 0, W, H);
    gl.disable(gl.BLEND); gl.disable(gl.CULL_FACE); gl.depthMask(true);
    gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL);
    const bind = (u, i, t, name) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(u[name], i); };

    let u = P.land.u;
    gl.useProgram(P.land.p); this.common(u);
    bind(u, 0, this.mapTex, "uMap"); bind(u, 1, this.rockTex, "uRock");
    gl.bindVertexArray(this.landM.vao); gl.drawElements(gl.TRIANGLES, this.landM.n, gl.UNSIGNED_INT, 0);
    this.calls++; this.tris += this.landM.n / 3;

    u = P.sky.u; gl.useProgram(P.sky.p);
    gl.uniform3fv(u.uHaze, HAZE); gl.uniform1f(u.uShift, (cam.at[0] - 640) / 1280);
    gl.bindVertexArray(null); gl.drawArrays(gl.TRIANGLES, 0, 3);

    u = P.prop.u; gl.useProgram(P.prop.p); this.common(u);
    gl.uniform1i(u.uTex, 0); gl.uniform1f(u.uTime, T); gl.uniform1f(u.uWind, this.calm ? 0 : 1);
    const m = cam.vp, planes = [[m[3] + m[0], m[7] + m[4], m[11] + m[8], m[15] + m[12]], [m[3] - m[0], m[7] - m[4], m[11] - m[8], m[15] - m[12]], [m[3] + m[1], m[7] + m[5], m[11] + m[9], m[15] + m[13]], [m[3] - m[1], m[7] - m[5], m[11] - m[9], m[15] - m[13]]]
      .map((p) => { const l = Math.hypot(p[0], p[1], p[2]); return p.map((v) => v / l); });
    for (const K of this.kinds.values()) {
      let n = 0;
      for (const it of K.list) {
        let vis = true;
        for (let i = 0; i < 4; i++) { const p = planes[i]; if (p[0] * it.x + p[1] * it.my + p[2] * it.z + p[3] < -it.r) { vis = false; break; } }
        if (vis) this.fill(K.data, n++ * INST, it);
      }
      this.drawKind(K.M, K.data, n);
    }
    for (const L of this.loose.values()) { this.drawKind(L.M, L.data, L.n); L.n = 0; }

    u = P.water.u; gl.useProgram(P.water.p); this.common(u);
    bind(u, 0, this.rockTex, "uRock");
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.bindVertexArray(this.waterM.vao); gl.drawElements(gl.TRIANGLES, this.waterM.n, gl.UNSIGNED_INT, 0);
    gl.disable(gl.BLEND); gl.bindVertexArray(null);
    this.calls++; this.tris += this.waterM.n / 3;

    this.under.flush();
    const h = this.hero;
    if (h) {
      const back = norm([cam.view.r[0] * 0.8 + cam.view.f[0] * 0.5, 0.5, cam.view.r[2] * 0.8 + cam.view.f[2] * 0.5]);
      this.skin.place(h.m, { ...h.actor.pose(), x: h.x, y: this.walk(h.x, h.z), z: h.z, s: HERO_H / h.m.height, yaw: h.yaw, dis: this.march?.to === LAST ? 1 - clamp(this.march.t / 0.5, 0, 1) : 0, edge: 2 });
      this.skin.draw(this.skin.ghost, (q) => { gl.uniformMatrix4fv(q.uVP, false, cam.vp); gl.uniform3f(q.uGhost, 0.5, 0.7, 1); }, true, true, { func: gl.GREATER, lighter: 2 });
      this.skin.draw(this.skin.prog, (q) => { this.common(q); gl.uniform3fv(q.uBack, back); gl.uniform3f(q.uAmb, 1, 1, 1); });
      this.calls += 2; this.tris += this.skin.tris;
    }
    const env = { vp: cam.vp, sun: SUN, eye: cam.eye, key: KEY, amb: [1, 1, 1] };
    this.solids.draw(env);
    this.drawBirds();
    this.aloft.flush();
    this.solids.draw(env, true);
    this.drawClouds();
    this.calls += this.solids.calls; this.tris += this.solids.tris;

    gl.useProgram(P.grade.p); gl.uniform1f(P.grade.u.uAsp, W / H);
    gl.disable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.bindVertexArray(null); gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.disable(gl.BLEND);
  }

  drawBirds() {
    if (this.calm) return;
    const gl = this.gl, B = this.birdM, u = this.P.bird.u;
    let n = 0;
    for (const f of this.flocks) for (let i = 0; i < f.n; i++) {
      const dir = Math.sign(f.v), a = f.a - dir * Math.ceil(i / 2) * 0.12, r = f.r + (i % 2 ? 1 : -1) * Math.ceil(i / 2) * 16;
      const x = f.cx + Math.cos(a) * r, z = f.cz + Math.sin(a) * r * 0.7, yaw = Math.atan2(-Math.sin(a) * dir, Math.cos(a) * 0.7 * dir);
      // flap a while, then glide
      const t = this.time + i * 0.7 + f.cx, beat = Math.sin(t * 0.8) > -0.2 ? t * 9 : 0.3;
      B.data.set([x, f.y + Math.sin(t * 0.9) * 8 + i * 3, z, 15, Math.cos(yaw), Math.sin(yaw), beat, -dir * 0.35], n++ * 8);
    }
    gl.useProgram(this.P.bird.p); gl.uniformMatrix4fv(u.uVP, false, this.cam.vp); gl.uniform3f(u.uCol, 0.3, 0.24, 0.24);
    gl.enable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE); gl.disable(gl.BLEND);
    gl.bindVertexArray(B.vao); gl.bindBuffer(gl.ARRAY_BUFFER, B.buf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, B.data, 0, n * 8);
    gl.drawArraysInstanced(gl.TRIANGLES, 0, B.n, n);
    gl.bindVertexArray(null); this.calls++;
  }

  drawClouds() {
    const gl = this.gl, C = this.cloudM, u = this.P.cloud.u, cam = this.cam;
    // clouds thin out as the eye comes close, and over the middle of the view
    const near = clamp((cam.now.zoom - 0.6) / 0.4, 0.25, 1);
    const list = [...this.clouds].sort((a, b) => Math.hypot(b.x - cam.eye[0], b.z - cam.eye[2]) - Math.hypot(a.x - cam.eye[0], a.z - cam.eye[2]));
    let n = 0;
    for (const c of list) {
      const edge = clamp(Math.min(c.x + 600, 1900 - c.x) / 300, 0, 1), v = clamp((c.x - this.veil) / 200, 0, 1);
      const a = (c.high ? 0.5 : 0.85) * edge * near;
      if (a < 0.03) continue;
      const col = [lerp(1, 0.62, v), lerp(1, 0.62, v), lerp(1, 0.78, v)];
      for (const [x, y, z, r] of c.puffs) { if (n >= C.cap) break; C.data.set([c.x + x, c.y + y, c.z + z, r, col[0], col[1], col[2], a, 0.8, c.y - c.size * 0.3, c.size, 0], n++ * 12); }
    }
    if (!n) return;
    gl.useProgram(this.P.cloud.p);
    gl.uniformMatrix4fv(u.uVP, false, cam.vp); gl.uniform3fv(u.uSun, SUN); gl.uniform3fv(u.uEye, cam.eye); gl.uniform1f(u.uTime, this.time);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.noise); gl.uniform1i(u.uNoise, 0);
    gl.bindVertexArray(C.vao); gl.bindBuffer(gl.ARRAY_BUFFER, C.buf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, C.data, 0, n * 12);
    gl.enable(gl.DEPTH_TEST); gl.enable(gl.CULL_FACE);
    // depth of the cores first, so that each cloud shows one soft skin
    gl.uniform1f(u.uPass, 0); gl.colorMask(false, false, false, false); gl.depthMask(true);
    gl.drawElementsInstanced(gl.TRIANGLES, C.n, gl.UNSIGNED_INT, 0, n);
    gl.colorMask(true, true, true, true); gl.depthMask(false);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.uniform1f(u.uPass, 1);
    gl.drawElementsInstanced(gl.TRIANGLES, C.n, gl.UNSIGNED_INT, 0, n);
    gl.depthMask(true); gl.disable(gl.CULL_FACE); gl.disable(gl.BLEND); gl.bindVertexArray(null);
    this.calls += 2; this.tris += (C.n / 3) * n * 2;
  }

  // ---------- hands ----------
  bindInput(sig) {
    const view = this.view, cam = this.cam, pts = (this.held = new Map());
    let down = null, moved = false, multi = false, two = null, orbit = false, fling = { x: 0, z: 0, t: 0 }, swallow = false;
    const on = (el, type, fn, o = {}) => el.addEventListener(type, fn, { ...sig, ...o });
    const grab = (id) => { try { view.setPointerCapture(id); } catch { /* synthetic */ } };

    on(view, "pointerdown", (ev) => {
      swallow = false;
      pts.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
      if (pts.size === 1) {
        moved = multi = false;
        down = { x: ev.clientX, y: ev.clientY, type: ev.pointerType };
        orbit = ev.button === 1 || ev.button === 2 || ev.shiftKey || ev.ctrlKey || ev.altKey;
        if (ev.button === 1) ev.preventDefault();
        if (orbit) grab(ev.pointerId);
      } else { multi = moved = true; two = pts.size === 2 ? twoFingers(...pts.values()) : null; for (const id of pts.keys()) grab(id); }
      cam.stop();
      fling = { x: 0, z: 0, t: performance.now() };
    });
    on(view, "pointermove", (ev) => {
      const p = pts.get(ev.pointerId);
      if (!p) return;
      const px = p.x, py = p.y, now = performance.now(), dt = Math.max(0.008, (now - fling.t) / 1000);
      if (pts.size === 1) {
        if (!moved) {
          if (Math.hypot(ev.clientX - down.x, ev.clientY - down.y) < (down.type === "mouse" ? 5 : 9)) return;
          moved = true; grab(ev.pointerId); view.classList.add("grab");
          cam.glide = null; Object.assign(cam.goal, cam.now);
        }
        cam.held = true;
        p.x = ev.clientX; p.y = ev.clientY;
        if (orbit) { const [a, b] = orbitBy(p.x - px, p.y - py); cam.turn(a * 0.7, b * 0.8); cam.snap(); }
        else {
          const [dx, dz] = dragGround(cam, px, py, p.x, p.y);
          fling = { x: fling.x * 0.4 + (dx / dt) * 0.6, z: fling.z * 0.4 + (dz / dt) * 0.6, t: now };
        }
      } else {
        p.x = ev.clientX; p.y = ev.clientY;
        if (pts.size !== 2 || !two) return;
        cam.held = true; cam.glide = null;
        moveFingers(cam, two, ...pts.values());
      }
      this.dirty = true; this.placeNodes(); this.kick();
    });
    const end = (ev) => {
      if (!pts.delete(ev.pointerId)) return;
      two = null;
      if (pts.size) return;
      cam.held = false; view.classList.remove("grab");
      if (moved) {
        swallow = true; setTimeout(() => { swallow = false; }, 0);
        if (!orbit && !multi && !this.calm && performance.now() - fling.t < 90) cam.fling(fling.x, fling.z);
        this.dirty = true; this.kick();
      }
    };
    on(view, "pointerup", end);
    on(view, "pointercancel", end);
    // a press that ends off the view without capture
    on(window, "pointerup", (ev) => { if (pts.has(ev.pointerId) && !view.contains(ev.target)) end(ev); }, { capture: true });
    on(view, "click", (ev) => { if (swallow) { swallow = false; ev.stopPropagation(); ev.preventDefault(); } }, { capture: true });
    on(view, "wheel", (ev) => {
      ev.preventDefault();
      // a sideways swipe on a trackpad pans
      if (Math.abs(ev.deltaX) > Math.abs(ev.deltaY) && !ev.ctrlKey) cam.slide(ev.deltaX / cam.scale, 0);
      else zoomToward(cam, wheelBy(ev.deltaY, ev.deltaMode, ev.ctrlKey), ev.clientX, ev.clientY);
      this.kick();
    }, { passive: false });
    on(view, "contextmenu", (ev) => ev.preventDefault());
    on(view, "focusin", (ev) => {
      const el = ev.target.closest?.(".node");
      view.scrollLeft = view.scrollTop = 0;
      if (!el || !el.matches(":focus-visible")) return;
      const n = this.nodes.find((q) => q.el === el);
      if (n && cam.reveal(n.s.x, n.s.y, n.s.z, this.calm)) { this.dirty = true; this.kick(); }
    });
    view.addEventListener("scroll", () => { view.scrollLeft = view.scrollTop = 0; }, sig);
    on(window, "keydown", (ev) => {
      if (!this.on || this.root.hidden || ev.ctrlKey || ev.metaKey || ev.altKey || this.host.covered?.()) return;
      const k = ev.key.length === 1 ? ev.key.toLowerCase() : ev.key;
      if (viewKey(cam, k, ev.shiftKey, 0.35, this.calm)) { ev.preventDefault(); this.dirty = true; this.kick(); }
    }, { capture: true });
  }
}

// ---------------------------------------------------------------- entry
let assets = null;
function loadAssets() {
  return (assets ||= Promise.all([
    fetch("/assets/v3/realm/relief.bin").then((r) => { if (!r.ok) throw new Error("no relief"); return r.arrayBuffer(); }).then(readRelief),
    loadImage("/assets/v3/realm/land.webp"), loadImage("/assets/v3/realm/cliffs.webp"), loadCrafted(),
  ]).catch((err) => { assets = null; throw err; }));
}
export function warmRealm() {
  if (new URLSearchParams(location.search).has("flat")) return loadImage("/assets/v3/realm/world.webp").catch(() => null);
  return loadAssets().catch(() => null);
}

// host: { state() -> { n, opened, focus }, sfx(name), fail() }
// Resolves to { start, stop }, or null when the flat map must serve.
export async function openRealm3(root, host) {
  const q = new URLSearchParams(location.search);
  if (!window.WebGL2RenderingContext || q.has("flat")) return null;
  const chosen = () => { let c = null; try { c = localStorage.getItem("td.quality"); } catch { /* no storage */ } return qualityFor(c, matchMedia("(pointer: coarse)").matches, q.has("hq")); };
  const shown = (id) => { const e = document.getElementById(id); return !!e && !e.hidden; };
  const H = { ...host, locked: q.has("hq"), covered: () => (shown("compendium") ? 2 : shown("c-dialog") || shown("reveal") || shown("spoils") ? 1 : 0) };
  let data, R = null;
  const build = () => { const [relief, land, rock, scenery] = data; R = new Realm(root, { ...H, fail: () => { R = null; host.fail?.(); } }, relief, { land, rock }, scenery, chosen()); if (q.has("test")) window.__realm = R; };
  try {
    data = await loadAssets();
    build();
  } catch (err) { console.warn("realm", err); root.classList.remove("realm3d", "realm3d-wait"); return null; }
  const start = () => {
    try {
      if (R && R.quality !== chosen()) { R.dispose(); build(); }
      R?.start();
    } catch (err) { console.warn("realm", err); if (R) R.fail(); else host.fail?.(); }
  };
  // graphics chosen in Settings over the map take hold as Settings closes
  const dialog = document.getElementById("c-dialog");
  if (dialog) new MutationObserver(() => {
    if (!dialog.hidden || !R?.on || R.quality === chosen()) return;
    const was = { ...(R.cam.glide ? R.cam.glide.to : R.cam.goal) };
    start();
    if (R?.on) { R.cam.glideTo(was, 0, true); R.dirty = true; R.kick(); }
  }).observe(dialog, { attributes: true, attributeFilter: ["hidden"] });
  return {
    start,
    stop() { R?.stop(); },
  };
}
