// Draws the country of a battlefield: sky, terrain, water and scenery, lit
// by one sun with soft shadows, drifting cloud shade, lamps, dusk and
// weather. land3.js shapes it and kit3.js paints its ground.
import { compile } from "./foes3.js";
import { texture } from "./gl2d.js";
import { PROP_GLSL, PACKS, loadPack } from "./props3.js";
import { AREA, UNIT, BULK, TREES } from "./land3.js";
import { lookAt, ortho, mul4, norm } from "./cam3.js";

export const SUN = norm([-0.55, 0.72, -0.42]);
const MAX_LAMPS = 12;

// Light shared by everything in the scene.
const COMMON = `
uniform vec3 uSun, uKey, uShade, uHaze, uEye;
uniform vec4 uAir;      // dusk, gloom, time, detail
uniform vec4 uSky;      // fog, blood moon, rain, gale
uniform vec4 uArea;     // x, z, 1/w, 1/h of the painted land
uniform vec4 uLamp[${MAX_LAMPS}];
uniform vec4 uLampCol[${MAX_LAMPS}];
uniform int uLamps;
uniform sampler2D uNoise;
uniform highp sampler2DShadow uShadow, uShadow2;
uniform mat4 uLightVP, uLightVP2;
uniform vec2 uTexel;
float nz(vec2 p){ return texture(uNoise,p).r; }
float shadowIn(highp sampler2DShadow s, mat4 M, vec3 w, float t){
  vec3 q=(M*vec4(w,1.0)).xyz*0.5+0.5; q.z-=0.0015;
  if(q.x<0.0||q.x>1.0||q.y<0.0||q.y>1.0||q.z>1.0) return 1.0;
  if(uAir.w<0.5) return texture(s,q);
  if(uAir.w<0.9) return 0.5*(texture(s,q+vec3(t*0.8,t*0.5,0.0))+texture(s,q-vec3(t*0.8,t*0.5,0.0)));
  return 0.25*(texture(s,q+vec3(t,t*0.4,0.0))+texture(s,q+vec3(-t*0.4,t,0.0))+texture(s,q+vec3(-t,-t*0.4,0.0))+texture(s,q+vec3(t*0.4,-t,0.0)));
}
float stillSun(vec3 w, vec3 n){ return shadowIn(uShadow,uLightVP,w+n*3.0,uTexel.x*1.3); }
float movingSun(vec3 w, vec3 n){ return uTexel.y>0.0?shadowIn(uShadow2,uLightVP2,w+n*2.0,uTexel.y*1.3):1.0; }
vec3 lamps(vec3 w, vec3 n){
  vec3 s=vec3(0.0);
  for(int i=0;i<${MAX_LAMPS};i++){
    if(i>=uLamps) break;
    vec3 l=uLamp[i].xyz-w; float d=length(l*vec3(1.0,0.8,1.0));
    float r=clamp(1.0-d/uLamp[i].w,0.0,1.0);
    if(r>0.0) s+=uLampCol[i].rgb*(r*r*uLampCol[i].w*(0.55+0.45*max(dot(n,l/max(length(l),1.0)),0.0)));
  }
  return s;
}
// dusk, weather and the gloom of a falling meteor
vec3 grade(vec3 col, float k){
  float l=dot(col,vec3(0.3,0.59,0.11));
  float dusk=uAir.x*k;
  col=mix(col,mix(vec3(l),col,0.75)*vec3(0.42,0.46,0.82)+vec3(0.03,0.025,0.08),dusk);
  if(uSky.y>0.0) col=mix(col,mix(vec3(l),col,0.55)*vec3(0.98,0.5,0.56)+vec3(0.06,0.0,0.03),uSky.y*0.75*k);
  if(uSky.z>0.0) col=mix(col,mix(vec3(l),col,0.65)*vec3(0.7,0.78,0.92),uSky.z*k);
  if(uSky.w>0.0) col=mix(col,mix(vec3(l),col,0.85)*vec3(0.9,0.95,1.02),uSky.w*k);
  if(uAir.y>0.0) col=mix(col,mix(vec3(l),col,0.6)*vec3(0.42,0.36,0.52)+vec3(0.03,0.01,0.03),uAir.y*k);
  return col;
}
vec3 hazeCol(){ return grade(uHaze,1.0); }
float outside(vec2 p){ return length((p-vec2(640.0,380.0))/vec2(700.0,420.0)); }
// the surround settles into shade and then into haze
vec3 air(vec3 col, vec3 w){
  float e=outside(w.xz);
  float o=smoothstep(0.95,1.7,e);
  float l=dot(col,vec3(0.3,0.59,0.11));
  col=mix(col,mix(vec3(l),col,0.8)*vec3(0.78,0.82,0.9),o*0.7);
  vec3 hz=hazeCol();
  if(uSky.x>0.0){
    float m=nz(w.xz*0.0009+vec2(uAir.z*0.012,uAir.z*0.003))*0.6+nz(w.xz*0.0021+vec2(-uAir.z*0.008,uAir.z*0.01))*0.4;
    float fog=uSky.x*(0.2+0.5*smoothstep(0.35,0.75,m)+0.2*smoothstep(0.5,1.1,e))*(1.0-smoothstep(40.0,220.0,w.y)*0.5);
    col=mix(col,mix(vec3(0.82,0.86,0.9),vec3(0.36,0.4,0.58),uAir.x),min(fog,0.75));
  }
  float far=smoothstep(1.5,3.6,e)*0.85+smoothstep(1800.0,4200.0,length(w-uEye))*0.5;
  return mix(col,hz,clamp(far,0.0,0.92));
}
float clouds(vec2 p){
  if(uAir.w<0.5) return 1.0;
  float t=uAir.z;
  float c=nz(p*0.00055+vec2(t*0.006,t*0.002))*0.65+nz(p*0.0013+vec2(t*0.011,0.0))*0.35;
  return 1.0-smoothstep(0.5,0.7,c)*0.16;
}
`;

// What figures take from the scene. They keep more light than the ground
// at dusk so that they stay readable.
export const FIGURE_GLSL = `${COMMON}
float figureSun(vec3 w, vec3 n){ return stillSun(w,n); }
vec3 sceneLight(vec3 col, vec3 base, vec3 w, vec3 n, float glow){
  vec3 c=grade(col,0.55);
  c+=lamps(w,n)*(0.2+base*0.9)*0.7;
  return mix(c,col,glow*0.8);
}`;

const SKY_VS = `#version 300 es
out vec2 vP;
void main(){ vec2 p=vec2((gl_VertexID<<1)&2, gl_VertexID&2)*2.0-1.0; vP=p; gl_Position=vec4(p,0.9999,1.0); }`;
const SKY_FS = `#version 300 es
precision highp float;
${COMMON}
uniform vec3 uTop; uniform mat4 uInv;
in vec2 vP; out vec4 o;
void main(){
  vec4 a=uInv*vec4(vP,1.0,1.0); vec3 d=normalize(a.xyz/a.w-uEye);
  float h=clamp(d.y,0.0,1.0);
  vec3 c=mix(hazeCol(),grade(uTop,1.0),smoothstep(0.0,0.5,h));
  c+=vec3(1.0,0.8,0.5)*pow(max(dot(d,uSun),0.0),8.0)*0.25*(1.0-uAir.x);
  o=vec4(c,1.0);
}`;

const LAND_VS = `#version 300 es
layout(location=0) in vec3 aPos; layout(location=1) in vec4 aNrm;
uniform mat4 uVP;
out vec3 vW; out vec4 vN;
void main(){ vW=aPos; vN=aNrm; gl_Position=uVP*vec4(aPos,1.0); }`;
const LAND_FS = `#version 300 es
precision highp float;
${COMMON}
uniform sampler2D uMap, uRock, uTurf;
uniform vec3 uRockTint, uFar;
in vec3 vW; in vec4 vN; out vec4 o;
void main(){
  vec3 n=normalize(vN.xyz);
  vec2 uv=(vW.xz-uArea.xy)*uArea.zw;
  vec2 edge=min(uv,1.0-uv);
  float inside=smoothstep(0.0,0.06,min(edge.x,edge.y));
  vec3 base=texture(uMap,clamp(uv,0.001,0.999)).rgb;
  if(inside<1.0){
    vec3 turf=texture(uTurf,vW.xz/420.0).rgb;
    base=mix(mix(uFar,turf,0.6)*(0.8+0.4*nz(vW.xz*0.002)),base,inside);
  }
  // steep ground shows rock from the side
  float steep=smoothstep(0.78,0.55,n.y+(nz(vW.xz*0.02)-0.5)*0.15);
  if(steep>0.0){
    vec2 b=abs(n.xz); b=b*b/(b.x*b.x+b.y*b.y+1e-4);
    vec3 rock=(texture(uRock,vec2(vW.z,-vW.y)/190.0).rgb*b.x+texture(uRock,vec2(vW.x,-vW.y)/190.0).rgb*b.y)*uRockTint;
    base=mix(base,rock,steep);
  }
  float flat_=uSun.y;
  float d=dot(n,uSun);
  // level ground keeps its painted colour; slopes toward the sun warm up
  float relief=clamp(1.0+(d-flat_)*1.1,0.45,1.35);
  float sun=min(stillSun(vW,n),movingSun(vW,n));
  vec3 lit=base*mix(vec3(1.0),uKey,0.55)*relief*clouds(vW.xz);
  vec3 col=mix(base*uShade,lit,sun)*vN.w;
  col=grade(col,1.0);
  col+=lamps(vW,n)*(0.22+col*1.5);
  o=vec4(air(col,vW),1.0);
}`;

const WATER_VS = `#version 300 es
layout(location=0) in vec3 aPos; layout(location=1) in vec4 aFlow; // across, along, depth, fall
uniform mat4 uVP;
out vec3 vW; out vec4 vF;
void main(){ vW=aPos; vF=aFlow; gl_Position=uVP*vec4(aPos,1.0); }`;
const WATER_FS = `#version 300 es
precision highp float;
${COMMON}
uniform sampler2D uTex; uniform vec3 uDeep; uniform float uIce;
in vec3 vW; in vec4 vF; out vec4 o;
void main(){
  float t=uAir.z, fall=smoothstep(0.5,0.95,vF.w), churn=smoothstep(0.0,0.5,vF.w);
  vec2 q=vec2(vF.x,vF.y);
  float sp=26.0;
  vec3 tex=texture(uTex,vec2(q.x/110.0,(q.y-t*sp)/170.0)).rgb;
  float n1=nz(vec2(q.x*0.012,(q.y-t*sp*1.3)*0.008)), n2=nz(vec2(q.x*0.03+0.3,(q.y-t*sp*0.8)*0.02));
  float depth=vF.z;
  vec3 shallow=mix(uDeep,vec3(0.42,0.72,0.62),0.45);
  vec3 col=mix(shallow,uDeep*0.82,smoothstep(0.1,1.0,depth));
  col=mix(col,tex*vec3(0.85,0.95,1.0),0.25);
  col*=0.9+0.2*n1;
  // short ripples lying across the current
  float rip=nz(vec2(q.x*0.014+n1*0.3,(q.y-t*sp*1.2)*0.06));
  float glint=smoothstep(0.7,0.76,rip*0.75+n2*0.35)*smoothstep(0.2,0.6,depth);
  col+=vec3(0.8,0.95,1.0)*glint*0.22;
  // foam at the banks and in the falls
  float foam=smoothstep(0.3,0.08,depth+(n2-0.5)*0.35)*0.5;
  foam=max(foam,churn*smoothstep(0.75,0.35,rip*0.6+n1*0.5+(1.0-churn)*0.4)*0.7);
  if(fall>0.0){
    float st=nz(vec2(q.x*0.045,(q.y-t*170.0)*0.004))*0.6+nz(vec2(q.x*0.09+0.5,(q.y-t*230.0)*0.01))*0.4;
    vec3 sheet=mix(mix(uDeep,vec3(0.7,0.9,0.97),0.65),vec3(0.97,0.99,1.0),smoothstep(0.36,0.58,st));
    col=mix(col,sheet,fall); foam*=1.0-fall;
  }
  col=mix(col,vec3(0.93,0.97,1.0),foam);
  if(uIce>0.0) col=mix(col,vec3(0.8,0.9,0.98),smoothstep(0.45,0.2,depth+(n1-0.5)*0.3)*uIce*(1.0-fall));
  vec3 V=normalize(uEye-vW);
  float fr=pow(1.0-max(V.y,0.0),3.0);
  col=mix(col,uHaze,fr*0.35*(1.0-fall));
  float sun=min(stillSun(vW,vec3(0,1,0)),movingSun(vW,vec3(0,1,0)));
  col*=mix(mix(uShade*1.1,vec3(0.85,0.9,1.0),fall),vec3(1.0),sun);
  col=grade(col,1.0)+lamps(vW,vec3(0,1,0))*0.5;
  float al=smoothstep(0.0,0.15,depth)*mix(0.8,1.0,max(fall,smoothstep(0.1,0.6,depth)));
  o=vec4(air(col,vW)*al,al);
}`;

const PROP_VS = `#version 300 es
layout(location=0) in vec3 aPos; layout(location=1) in vec3 aNrm; layout(location=2) in vec2 aUv; layout(location=3) in vec4 aCol; layout(location=4) in vec4 aFx;
layout(location=5) in vec4 iAt;   // position, scale
layout(location=6) in vec4 iRot;  // cos, sin of yaw; stretch x, y
layout(location=7) in vec4 iCol;  // tint, fade
layout(location=8) in vec4 iSpin; // cos, sin of spin about z
uniform mat4 uVP; uniform float uTime, uWind;
out vec2 vUv; out vec3 vN; out vec3 vW; out vec4 vC; out vec4 vFx;
void main(){
  vec3 p=aPos*vec3(iRot.z,iRot.w,1.0), n=aNrm;
  mat2 S=mat2(iSpin.x,iSpin.y,-iSpin.y,iSpin.x); p.xy=S*p.xy; n.xy=S*n.xy;
  mat3 Y=mat3(iRot.x,0.0,-iRot.y, 0.0,1.0,0.0, iRot.y,0.0,iRot.x);
  vec3 w=iAt.xyz+(Y*p)*iAt.w;
  if(aFx.x>0.0){
    float ph=iAt.x*0.013+iAt.z*0.017;
    float s=aFx.x*uWind*iAt.w*0.1;
    w.x+=(sin(uTime*1.3+ph)+0.4*sin(uTime*3.1+ph*3.0+aPos.y*4.0))*s;
    w.z+=cos(uTime*1.1+ph*1.7)*s*0.6;
  }
  vW=w; vN=Y*n; vUv=aUv; vC=vec4(aCol.rgb*iCol.rgb,iCol.a); vFx=aFx;
  gl_Position=uVP*vec4(w,1.0);
}`;
const PROP_FS = `#version 300 es
precision highp float;
${COMMON}${PROP_GLSL}
uniform sampler2D uTex; uniform float uSnow;
in vec2 vUv; in vec3 vN; in vec3 vW; in vec4 vC; in vec4 vFx; out vec4 o;
void main(){
  vec4 t=texture(uTex,vUv);
  if(t.a<0.5) discard;
  if(vC.a<0.99){
    // screen-door fade for scenery in the way
    if(fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(0.06711056,0.00583715))))>=vC.a) discard;
  }
  vec3 n=normalize(vN); if(!gl_FrontFacing && vFx.z<0.5) n=-n;
  vec3 base=t.rgb*vC.rgb, V=normalize(uEye-vW);
  float sun=mix(0.25,1.0,stillSun(vW+n*4.0,n));
  vec3 col=propLight(base,n,vFx,uSun,V,uKey,sun,uSnow)*clouds(vW.xz);
  vec3 c=grade(col,1.0)+lamps(vW,n)*(0.2+base*1.2);
  c=mix(c,col,vFx.y*0.85);
  o=vec4(air(c,vW),1.0);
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

function invert(m) {
  const inv = new Float32Array(16), a = m;
  inv[0] = a[5] * a[10] * a[15] - a[5] * a[11] * a[14] - a[9] * a[6] * a[15] + a[9] * a[7] * a[14] + a[13] * a[6] * a[11] - a[13] * a[7] * a[10];
  inv[4] = -a[4] * a[10] * a[15] + a[4] * a[11] * a[14] + a[8] * a[6] * a[15] - a[8] * a[7] * a[14] - a[12] * a[6] * a[11] + a[12] * a[7] * a[10];
  inv[8] = a[4] * a[9] * a[15] - a[4] * a[11] * a[13] - a[8] * a[5] * a[15] + a[8] * a[7] * a[13] + a[12] * a[5] * a[11] - a[12] * a[7] * a[9];
  inv[12] = -a[4] * a[9] * a[14] + a[4] * a[10] * a[13] + a[8] * a[5] * a[14] - a[8] * a[6] * a[13] - a[12] * a[5] * a[10] + a[12] * a[6] * a[9];
  inv[1] = -a[1] * a[10] * a[15] + a[1] * a[11] * a[14] + a[9] * a[2] * a[15] - a[9] * a[3] * a[14] - a[13] * a[2] * a[11] + a[13] * a[3] * a[10];
  inv[5] = a[0] * a[10] * a[15] - a[0] * a[11] * a[14] - a[8] * a[2] * a[15] + a[8] * a[3] * a[14] + a[12] * a[2] * a[11] - a[12] * a[3] * a[10];
  inv[9] = -a[0] * a[9] * a[15] + a[0] * a[11] * a[13] + a[8] * a[1] * a[15] - a[8] * a[3] * a[13] - a[12] * a[1] * a[11] + a[12] * a[3] * a[9];
  inv[13] = a[0] * a[9] * a[14] - a[0] * a[10] * a[13] - a[8] * a[1] * a[14] + a[8] * a[2] * a[13] + a[12] * a[1] * a[10] - a[12] * a[2] * a[9];
  inv[2] = a[1] * a[6] * a[15] - a[1] * a[7] * a[14] - a[5] * a[2] * a[15] + a[5] * a[3] * a[14] + a[13] * a[2] * a[7] - a[13] * a[3] * a[6];
  inv[6] = -a[0] * a[6] * a[15] + a[0] * a[7] * a[14] + a[4] * a[2] * a[15] - a[4] * a[3] * a[14] - a[12] * a[2] * a[7] + a[12] * a[3] * a[6];
  inv[10] = a[0] * a[5] * a[15] - a[0] * a[7] * a[13] - a[4] * a[1] * a[15] + a[4] * a[3] * a[13] + a[12] * a[1] * a[7] - a[12] * a[3] * a[5];
  inv[14] = -a[0] * a[5] * a[14] + a[0] * a[6] * a[13] + a[4] * a[1] * a[14] - a[4] * a[2] * a[13] - a[12] * a[1] * a[6] + a[12] * a[2] * a[5];
  inv[3] = -a[1] * a[6] * a[11] + a[1] * a[7] * a[10] + a[5] * a[2] * a[11] - a[5] * a[3] * a[10] - a[9] * a[2] * a[7] + a[9] * a[3] * a[6];
  inv[7] = a[0] * a[6] * a[11] - a[0] * a[7] * a[10] - a[4] * a[2] * a[11] + a[4] * a[3] * a[10] + a[8] * a[2] * a[7] - a[8] * a[3] * a[6];
  inv[11] = -a[0] * a[5] * a[11] + a[0] * a[7] * a[9] + a[4] * a[1] * a[11] - a[4] * a[3] * a[9] - a[8] * a[1] * a[7] + a[8] * a[3] * a[5];
  inv[15] = a[0] * a[5] * a[10] - a[0] * a[6] * a[9] - a[4] * a[1] * a[10] + a[4] * a[2] * a[9] + a[8] * a[1] * a[6] - a[8] * a[2] * a[5];
  const det = 1 / (a[0] * inv[0] + a[1] * inv[4] + a[2] * inv[8] + a[3] * inv[12]);
  for (let i = 0; i < 16; i++) inv[i] *= det;
  return inv;
}

// ---------------------------------------------------------------- meshes
function landMesh(land, step) {
  const G = land.height, V = [], I = [];
  const w = Math.floor((G.w - 1) / step) + 1, h = Math.floor((G.h - 1) / step) + 1, c = G.cell * step;
  const H = (i, j) => G.a[Math.min(G.h - 1, Math.max(0, j * step)) * G.w + Math.min(G.w - 1, Math.max(0, i * step))];
  for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
    const y = H(i, j), n = norm([H(i - 1, j) - H(i + 1, j), 2 * c, H(i, j - 1) - H(i, j + 1)]);
    // hollows hold shade
    const r = 3, avg = (H(i - r, j) + H(i + r, j) + H(i, j - r) + H(i, j + r)) / 4;
    V.push(AREA.x + i * c, y, AREA.y + j * c, n[0], n[1], n[2], 1 - Math.min(0.35, Math.max(0, (avg - y) / 60)));
  }
  for (let j = 0; j < h - 1; j++) for (let i = 0; i < w - 1; i++) { const a = j * w + i; I.push(a, a + w, a + 1, a + 1, a + w, a + w + 1); }
  // the far country: rings spreading out from the rim of the grid
  const rim = [];
  const every = 4;
  for (let i = 0; i < w - 1; i += every) rim.push(i);
  for (let j = 0; j < h - 1; j += every) rim.push(j * w + w - 1);
  for (let i = w - 1; i > 0; i -= every) rim.push((h - 1) * w + i);
  for (let j = h - 1; j > 0; j -= every) rim.push(j * w);
  const cx = AREA.x + AREA.w / 2, cz = AREA.y + AREA.h / 2;
  let prev = rim;
  for (const k of [1.12, 1.3, 1.6, 2.1, 3, 4.5]) {
    const cur = rim.map((v) => {
      const x = cx + (V[v * 7] - cx) * k, z = cz + (V[v * 7 + 2] - cz) * k, y = land.outer(x, z);
      const n = norm([land.outer(x - 60, z) - land.outer(x + 60, z), 120, land.outer(x, z - 60) - land.outer(x, z + 60)]);
      V.push(x, y, z, n[0], n[1], n[2], 1);
      return V.length / 7 - 1;
    });
    for (let i = 0; i < rim.length; i++) { const j = (i + 1) % rim.length; I.push(prev[i], prev[j], cur[i], prev[j], cur[j], cur[i]); }
    prev = cur;
  }
  // a skirt hides cracks between the fine rim and the coarse one
  for (let i = 0; i < rim.length; i++) {
    const a = rim[i], b = rim[(i + 1) % rim.length], s = V.length / 7;
    for (const v of [a, b]) V.push(V[v * 7], V[v * 7 + 1] - 60, V[v * 7 + 2], 0, 1, 0, 0.8);
    I.push(a, s, b, b, s, s + 1);
  }
  return { v: new Float32Array(V), i: new Uint32Array(I) };
}

function waterMesh(land) {
  const V = [], I = [], R = land.ribbon;
  const depthAt = (x, z, h) => Math.max(0, Math.min(1, (h - land.ground(x, z)) / 10));
  const inside = (p) => p.x > AREA.x - 40 && p.x < AREA.x + AREA.w + 40 && p.y > AREA.y - 20 && p.y < AREA.y + AREA.h + 20;
  const pts = R.filter(inside);
  const cols = [-1.5, -1.15, -0.95, -0.7, -0.35, 0, 0.35, 0.7, 0.95, 1.15, 1.5];
  let run = 0;
  pts.forEach((p, i) => {
    const a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)];
    const L = Math.hypot(b.x - a.x, b.y - a.y) || 1, nx = -(b.y - a.y) / L, nz = (b.x - a.x) / L;
    if (i) run += Math.hypot(p.x - a.x, p.y - a.y, p.h - a.h);
    const fall = Math.min(1, Math.abs(b.h - a.h) / Math.max(2, L) * 0.8);
    const near = land.falls.reduce((s, f) => Math.max(s, p.u < f.u ? 1 - (f.u - p.u) / 30 : 1 - Math.max(0, p.u - f.u - 14) / 70), 0);
    const pinch = land.falls.reduce((s, f) => Math.max(s, 1 - Math.max(0, Math.abs(p.u - f.u + 8) - 22) / 30), 0);
    const o = V.length / 7;
    for (const c of cols) {
      const off = c * (p.w + 8), x = p.x + nx * off, z = p.y + nz * off;
      // a fall is a sheet as wide as the channel
      const sheet = Math.max(0, Math.min(1, (1.05 - Math.abs(c)) * 5));
      const d0 = depthAt(x, z, p.h), d = Math.abs(c) > 1.4 ? 0 : Math.min(Math.max(d0, fall), Math.min(1, sheet + 1 - pinch));
      V.push(x, p.h, z, off, run, d, Math.max(fall, near * 0.5) * sheet);
    }
    if (i) for (let k = 0; k < cols.length - 1; k++) { const q = o - cols.length + k; I.push(q, q + 1, q + cols.length, q + 1, q + cols.length + 1, q + cols.length); }
  });
  for (const [cx, cy, rx, ry] of land.spec.pools) {
    const h = -land.depth, n = 14, o = V.length / 7;
    for (let j = 0; j <= n; j++) for (let i = 0; i <= n; i++) {
      const x = cx + ((i / n) * 2 - 1) * rx * 1.25, z = cy + ((j / n) * 2 - 1) * ry * 1.25;
      V.push(x, h - 0.3, z, x, z * 0.3 + x * 0.1, depthAt(x, z, h), 0);
    }
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const q = o + j * (n + 1) + i; I.push(q, q + 1, q + n + 1, q + 1, q + n + 2, q + n + 1); }
  }
  return { v: new Float32Array(V), i: new Uint32Array(I) };
}

export function loadScenery() { return Promise.all(PACKS.map((k) => loadPack(k).catch((e) => { console.warn(e.message); return null; }))).then((l) => l.filter(Boolean)); }

const PINST = 16;

export class Scene {
  constructor(gl, noise) {
    this.gl = gl; this.noise = noise;
    this.sky = compile(gl, SKY_VS, SKY_FS);
    this.landP = compile(gl, LAND_VS, LAND_FS);
    this.waterP = compile(gl, WATER_VS, WATER_FS);
    this.propP = compile(gl, PROP_VS, PROP_FS);
    this.propD = compile(gl, PROP_VS, PROP_DEPTH_FS);
    this.depthP = compile(gl, DEPTH_VS, DEPTH_FS);
    this.models = {}; this.packs = [];
    this.lampBuf = new Float32Array(MAX_LAMPS * 4); this.lampCol = new Float32Array(MAX_LAMPS * 4); this.lamps = 0;
    this.owned = [];
    this.env = { eye: [0, 0, 0], vp: null, air: [0, 0, 0, 1], sky: [0, 0, 0, 0], wind: 1 };
    this.aniso = gl.getExtension("EXT_texture_filter_anisotropic");
    this.calls = 0; this.tris = 0;
  }

  use(packs) {
    const gl = this.gl;
    for (const pk of packs) {
      if (this.packs.includes(pk.key)) continue;
      this.packs.push(pk.key);
      const tex = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, pk.bitmap);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      for (const m of Object.values(pk.props)) this.models[m.name] = { m, tex, gpu: null };
    }
  }

  gpu(M) {
    if (M.gpu) return M.gpu;
    const gl = this.gl, m = M.m, g = (M.gpu = { vao: gl.createVertexArray(), cap: 0, type: m.index instanceof Uint32Array ? gl.UNSIGNED_INT : gl.UNSIGNED_SHORT });
    gl.bindVertexArray(g.vao);
    const att = (loc, arr, n, type, nrm, stride = 0) => { gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, arr, gl.STATIC_DRAW); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, n, type, nrm, stride, 0); };
    att(0, m.pos, 3, gl.FLOAT, false); att(1, m.nrm, 3, gl.BYTE, true, 4); att(2, m.uv, 2, gl.UNSIGNED_SHORT, true); att(3, m.col, 4, gl.UNSIGNED_BYTE, true); att(4, m.fx, 4, gl.UNSIGNED_BYTE, true);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, m.index, gl.STATIC_DRAW);
    g.inst = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, g.inst);
    for (let i = 0; i < 4; i++) { gl.enableVertexAttribArray(5 + i); gl.vertexAttribPointer(5 + i, 4, gl.FLOAT, false, PINST * 4, i * 16); gl.vertexAttribDivisor(5 + i, 1); }
    gl.bindVertexArray(null);
    return g;
  }

  mesh(M, layout) {
    const gl = this.gl, vao = gl.createVertexArray(), stride = layout.reduce((a, b) => a + b, 0) * 4;
    gl.bindVertexArray(vao);
    const vb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, vb); gl.bufferData(gl.ARRAY_BUFFER, M.v, gl.STATIC_DRAW);
    let off = 0;
    layout.forEach((n, i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, stride, off); off += n * 4; });
    const ib = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, M.i, gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    this.owned.push(() => { gl.deleteVertexArray(vao); gl.deleteBuffer(vb); gl.deleteBuffer(ib); });
    return { vao, n: M.i.length };
  }

  shadowMap(size) {
    const gl = this.gl, tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, size, size);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    const fb = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, tex, 0);
    gl.drawBuffers([gl.NONE]); gl.readBuffer(gl.NONE);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    this.owned.push(() => { gl.deleteTexture(tex); gl.deleteFramebuffer(fb); });
    return { tex, fb, size };
  }

  clear() { for (const f of this.owned) f(); this.owned = []; this.land = null; }

  // World position of a point given in a prop's own space.
  static place(p, at) {
    const s = UNIT * p.s, c = Math.cos(p.yaw), n = Math.sin(p.yaw), x = at[0] * (p.sx || 1) * s, z = at[2] * s;
    return [p.x + x * c + z * n, p.h + at[1] * (p.sy || 1) * s, p.y - x * n + z * c];
  }

  build(land, paint, quality) {
    const gl = this.gl, low = quality === "low";
    this.clear();
    this.land = land; this.look = land.look; this.quality = quality;
    this.ground = this.mesh(landMesh(land, low ? 2 : 1), [3, 4]);
    this.water = this.mesh(waterMesh(land), [3, 4]);
    const tex = (src, o) => { const t = texture(gl, src, o); this.owned.push(() => gl.deleteTexture(t)); return t; };
    this.mapTex = tex(paint.image);
    if (this.aniso && !low) gl.texParameterf(gl.TEXTURE_2D, this.aniso.TEXTURE_MAX_ANISOTROPY_EXT, 4);
    this.rockTex = tex(paint.tex.cliff.c, { repeat: true });
    this.turfTex = tex(paint.tex.woods.c, { repeat: true });
    this.waterTex = tex(paint.tex.water.c, { repeat: true });
    this.far = paint.far;

    // scenery by kind
    this.kinds = new Map(); this.marks = []; this.tall = []; this.spinners = [];
    const add = (p) => {
      const M = this.models[p.k];
      if (!M) return null;
      let K = this.kinds.get(p.k);
      if (!K) this.kinds.set(p.k, (K = { M, list: [], data: null, n: 0 }));
      const [lo, hi] = M.m.box, s = UNIT * p.s;
      const it = { ...p, S: s, c: Math.cos(p.yaw), n: Math.sin(p.yaw), fade: 1, top: hi[1] * s * (p.sy || 1), r: Math.max(hi[0] - lo[0], hi[2] - lo[2]) * s * 0.5, spin: 0 };
      it.mid = Scene.place(p, [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2]);
      it.bound = Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) * s * 0.5;
      const t = p.tint ?? 1, rock = p.rock ? this.look.rock : [1, 1, 1];
      it.col = p.col || [t * rock[0], t * rock[1], t * rock[2]];
      K.list.push(it);
      return it;
    };
    for (const p of land.props) {
      if (low && p.small) continue;
      const it = add(p);
      if (!it) continue;
      for (const [name, at] of Object.entries(this.models[p.k].m.at)) {
        const kind = name.replace(/\d+$/, ""), w = Scene.place(p, at);
        if (kind === "hub") { const s = add({ k: "sails", x: w[0], y: w[2], h: w[1], s: p.s, yaw: p.yaw, tint: 1 }); if (s) this.spinners.push(s); }
        else this.marks.push({ kind, x: w[0], h: w[1], y: w[2], of: p.k });
      }
      if (!p.outer && !p.bridge && !p.rock && it.top > 55 && land.out.at(p.x, p.y) < 260 && (TREES.has(p.k) || BULK[p.k] || p.k.startsWith("far_"))) this.tall.push(it);
    }
    for (const K of this.kinds.values()) K.data = new Float32Array(K.list.length * PINST);
    this.loose = new Map();

    // shadows of the land and its scenery never move
    const c = [640, 0, 360], V = lookAt(c.map((v, i) => v + SUN[i] * 2000), c);
    this.lightVP = mul4(ortho(1000, 500, 3600), V.m);
    this.lightVP2 = mul4(ortho(760, 500, 3600), V.m);
    this.sm = this.shadowMap(low ? 1024 : 2048);
    this.sm2 = low ? null : this.shadowMap(quality === "high" ? 2048 : 1024);
    this.bakeShadows();
  }

  fill(K, list) {
    const d = K.data; let o = 0;
    for (const it of list) {
      d[o] = it.x; d[o + 1] = it.h; d[o + 2] = it.y; d[o + 3] = it.S;
      d[o + 4] = it.c; d[o + 5] = it.n; d[o + 6] = it.sx || 1; d[o + 7] = it.sy || 1;
      d[o + 8] = it.col[0]; d[o + 9] = it.col[1]; d[o + 10] = it.col[2]; d[o + 11] = it.fade;
      d[o + 12] = Math.cos(it.spin); d[o + 13] = Math.sin(it.spin); d[o + 14] = 0; d[o + 15] = 0;
      o += PINST;
    }
    return o / PINST;
  }

  drawKind(M, data, n) {
    if (!n) return;
    const gl = this.gl, g = this.gpu(M);
    gl.bindVertexArray(g.vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, g.inst);
    if (n > g.cap) { g.cap = Math.max(n, 8); gl.bufferData(gl.ARRAY_BUFFER, g.cap * PINST * 4, gl.DYNAMIC_DRAW); }
    gl.bufferSubData(gl.ARRAY_BUFFER, 0, data, 0, n * PINST);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, M.tex);
    gl.drawElementsInstanced(gl.TRIANGLES, M.m.index.length, g.type, 0, n);
    this.calls++; this.tris += (M.m.index.length / 3) * n;
  }

  bakeShadows() {
    const gl = this.gl;
    gl.activeTexture(gl.TEXTURE5); gl.bindTexture(gl.TEXTURE_2D, null);
    gl.activeTexture(gl.TEXTURE6); gl.bindTexture(gl.TEXTURE_2D, null);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.sm.fb);
    gl.viewport(0, 0, this.sm.size, this.sm.size);
    gl.depthMask(true); gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.disable(gl.BLEND); gl.disable(gl.CULL_FACE);
    gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(2, 4);
    gl.useProgram(this.depthP.p); gl.uniformMatrix4fv(this.depthP.u.uVP, false, this.lightVP);
    gl.bindVertexArray(this.ground.vao); gl.drawElements(gl.TRIANGLES, this.ground.n, gl.UNSIGNED_INT, 0);
    const u = this.propD.u;
    gl.useProgram(this.propD.p); gl.uniformMatrix4fv(u.uVP, false, this.lightVP); gl.uniform1f(u.uWind, 0); gl.uniform1i(u.uTex, 0);
    for (const K of this.kinds.values()) this.drawKind(K.M, K.data, this.fill(K, K.list.filter((it) => !it.small && !it.outer)));
    gl.disable(gl.POLYGON_OFFSET_FILL);
    gl.bindVertexArray(null);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  }

  // Opens the shadow map of moving things; `fn(vp)` draws into it.
  castMoving(fn) {
    if (!this.sm2) return;
    const gl = this.gl;
    gl.activeTexture(gl.TEXTURE6); gl.bindTexture(gl.TEXTURE_2D, null);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.sm2.fb);
    gl.viewport(0, 0, this.sm2.size, this.sm2.size);
    gl.depthMask(true); gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1.5, 3);
    fn(this.lightVP2);
    gl.disable(gl.POLYGON_OFFSET_FILL);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  }

  // A piece of scenery placed for this frame only.
  put(k, x, h, y, s = 1, yaw = 0, col = [1, 1, 1], fade = 1, sy = 1) {
    const M = this.models[k];
    if (!M) return false;
    let L = this.loose.get(k);
    if (!L) this.loose.set(k, (L = { M, data: new Float32Array(PINST * 32), n: 0 }));
    if ((L.n + 1) * PINST > L.data.length) { const d = new Float32Array(L.data.length * 2); d.set(L.data); L.data = d; }
    L.data.set([x, h, y, UNIT * s, Math.cos(yaw), Math.sin(yaw), 1, sy, col[0], col[1], col[2], fade, 1, 0, 0, 0], L.n++ * PINST);
    return true;
  }

  lamp(x, h, y, r, i, c) {
    if (this.lamps >= MAX_LAMPS || i <= 0.01) return;
    const o = this.lamps++ * 4;
    this.lampBuf[o] = x; this.lampBuf[o + 1] = h; this.lampBuf[o + 2] = y; this.lampBuf[o + 3] = r;
    this.lampCol[o] = c[0]; this.lampCol[o + 1] = c[1]; this.lampCol[o + 2] = c[2]; this.lampCol[o + 3] = i;
  }

  // Fills the shared uniforms of a program.
  common(u) {
    const gl = this.gl, E = this.env, L = this.look;
    if (u.uVP) gl.uniformMatrix4fv(u.uVP, false, E.vp);
    gl.uniform3fv(u.uSun, SUN); gl.uniform3fv(u.uEye, E.eye);
    if (u.uKey) gl.uniform3fv(u.uKey, L.key);
    if (u.uShade) gl.uniform3fv(u.uShade, L.shade);
    if (u.uHaze) gl.uniform3fv(u.uHaze, L.haze);
    if (u.uAir) gl.uniform4fv(u.uAir, E.air);
    if (u.uSky) gl.uniform4fv(u.uSky, E.sky);
    if (u.uArea) gl.uniform4f(u.uArea, AREA.x, AREA.y, 1 / AREA.w, 1 / AREA.h);
    if (u.uLamps) { gl.uniform1i(u.uLamps, this.lamps); if (this.lamps) { gl.uniform4fv(u.uLamp, this.lampBuf); gl.uniform4fv(u.uLampCol, this.lampCol); } }
    gl.activeTexture(gl.TEXTURE4); gl.bindTexture(gl.TEXTURE_2D, this.noise); gl.uniform1i(u.uNoise ?? null, 4);
    gl.activeTexture(gl.TEXTURE5); gl.bindTexture(gl.TEXTURE_2D, this.sm.tex); gl.uniform1i(u.uShadow ?? null, 5);
    gl.activeTexture(gl.TEXTURE6); gl.bindTexture(gl.TEXTURE_2D, (this.sm2 || this.sm).tex); gl.uniform1i(u.uShadow2 ?? null, 6);
    gl.activeTexture(gl.TEXTURE0);
    if (u.uLightVP) gl.uniformMatrix4fv(u.uLightVP, false, this.lightVP);
    if (u.uLightVP2) gl.uniformMatrix4fv(u.uLightVP2, false, this.lightVP2);
    if (u.uTexel) gl.uniform2f(u.uTexel, 1 / this.sm.size, this.sm2 && this.moving ? 1 / this.sm2.size : 0);
  }

  // Scenery standing between the eye and the field thins out.
  // `open` also clears whatever stands before the open field, for views
  // turned away from home.
  occlude(cam, dt, focus, open = false) {
    const e = cam.eye, k = 1 - Math.exp(-dt * 8);
    for (const it of this.tall) {
      let hide = false;
      if (open && !it.mark) {
        const dx = it.mid[0] - e[0], dz = it.mid[2] - e[2], l = Math.hypot(dx, dz) || 1, h = it.h + it.top * 0.75;
        // where the line over its crown meets the ground
        const reach = Math.min(600, (h / Math.max(40, e[1] - h)) * l);
        for (const u of [0.5, 1]) {
          const gx = it.mid[0] + (dx / l) * reach * u, gz = it.mid[2] + (dz / l) * reach * u;
          if (gx > 0 && gx < 1280 && gz > 60 && gz < 700 && this.land.clear.at(gx, gz) < 20 && this.land.out.at(gx, gz) < -20) { hide = true; break; }
        }
      }
      if (!hide) for (const f of focus) {
        const dx = f[0] - e[0], dy = f[1] - e[1], dz = f[2] - e[2], L2 = dx * dx + dz * dz;
        const t = ((it.mid[0] - e[0]) * dx + (it.mid[2] - e[2]) * dz) / L2;
        if (t <= 0 || t >= 0.97) continue;
        const off = Math.hypot(it.mid[0] - e[0] - dx * t, it.mid[2] - e[2] - dz * t), y = e[1] + dy * t;
        if (off < it.r * 0.8 + (f[3] || 0) && y < it.h + it.top) { hide = true; break; }
      }
      it.fade += ((hide ? 0.25 : 1) - it.fade) * k;
      if (it.fade > 0.98 && !hide) it.fade = 1;
    }
  }

  draw(cam, dt) {
    const gl = this.gl, E = this.env, L = this.look;
    this.calls = 0; this.tris = 0;
    E.vp = cam.vp; E.eye = cam.eye;
    gl.disable(gl.BLEND); gl.disable(gl.CULL_FACE); gl.depthMask(true);
    gl.clear(gl.DEPTH_BUFFER_BIT);

    // ground
    let u = this.landP.u;
    gl.useProgram(this.landP.p); gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL);
    this.common(u);
    const bind = (i, t, name) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, t); gl.uniform1i(u[name], i); };
    bind(0, this.mapTex, "uMap"); bind(1, this.rockTex, "uRock"); bind(2, this.turfTex, "uTurf");
    gl.uniform3fv(u.uRockTint, L.rock); gl.uniform3fv(u.uFar, this.far);
    gl.bindVertexArray(this.ground.vao); gl.drawElements(gl.TRIANGLES, this.ground.n, gl.UNSIGNED_INT, 0);
    this.calls++; this.tris += this.ground.n / 3;

    // sky, only where nothing else was drawn
    if (cam.now.pitch < 1.0) {
      u = this.sky.u; gl.useProgram(this.sky.p); this.common(u);
      gl.uniform3fv(u.uTop, L.sky); gl.uniformMatrix4fv(u.uInv, false, invert(cam.vp));
      gl.bindVertexArray(null); gl.drawArrays(gl.TRIANGLES, 0, 3); this.calls++;
    }

    // scenery in view
    for (const s of this.spinners) s.spin -= dt * 0.8;
    u = this.propP.u; gl.useProgram(this.propP.p); this.common(u);
    gl.uniform1i(u.uTex, 0); gl.uniform1f(u.uTime, E.air[2]); gl.uniform1f(u.uWind, E.wind); gl.uniform1f(u.uSnow, L.snow ? 1 : 0);
    const m = cam.vp, planes = [[m[3] + m[0], m[7] + m[4], m[11] + m[8], m[15] + m[12]], [m[3] - m[0], m[7] - m[4], m[11] - m[8], m[15] - m[12]], [m[3] + m[1], m[7] + m[5], m[11] + m[9], m[15] + m[13]], [m[3] - m[1], m[7] - m[5], m[11] - m[9], m[15] - m[13]]]
      .map((p) => { const l = Math.hypot(p[0], p[1], p[2]); return p.map((v) => v / l); });
    const seen = [];
    for (const K of this.kinds.values()) {
      seen.length = 0;
      for (const it of K.list) {
        const [x, y, z] = it.mid, r = -it.bound;
        let vis = true;
        for (let i = 0; i < 4; i++) { const p = planes[i]; if (p[0] * x + p[1] * y + p[2] * z + p[3] < r) { vis = false; break; } }
        if (vis) seen.push(it);
      }
      this.drawKind(K.M, K.data, this.fill(K, seen));
    }
    for (const K of this.loose.values()) { this.drawKind(K.M, K.data, K.n); K.n = 0; }

    if (this.water.n) {
      u = this.waterP.u; gl.useProgram(this.waterP.p); this.common(u);
      bind(0, this.waterTex, "uTex");
      gl.uniform3fv(u.uDeep, L.water); gl.uniform1f(u.uIce, L.snow ? 1 : 0);
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      gl.bindVertexArray(this.water.vao); gl.drawElements(gl.TRIANGLES, this.water.n, gl.UNSIGNED_INT, 0);
      gl.disable(gl.BLEND);
      this.calls++; this.tris += this.water.n / 3;
    }
    gl.bindVertexArray(null); gl.disable(gl.DEPTH_TEST);
  }
}
