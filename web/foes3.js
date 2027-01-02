// Rigged 3D creatures. Reads the glTF files built by tools/models/build.py,
// bakes their skeletal clips into a texture of bone matrices, and draws
// every creature on the field with GPU skinning, one instanced call per kind.

// ---------------------------------------------------------------- glTF
const TYPES = { 5120: Int8Array, 5121: Uint8Array, 5122: Int16Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array };
const SIZES = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };
const NORM = { 5120: 127, 5121: 255, 5122: 32767, 5123: 65535 };
const FPS = 24;

function readGlb(buf) {
  const dv = new DataView(buf);
  if (dv.getUint32(0, true) !== 0x46546c67) throw new Error("not a glb");
  const jl = dv.getUint32(12, true);
  const json = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 20, jl)));
  const bin = 20 + jl + 8;
  const view = (i) => { const v = json.bufferViews[i]; return new Uint8Array(buf, bin + (v.byteOffset || 0), v.byteLength); };
  const read = (i) => {
    const a = json.accessors[i], v = json.bufferViews[a.bufferView], T = TYPES[a.componentType], n = SIZES[a.type];
    const off = bin + (v.byteOffset || 0) + (a.byteOffset || 0), stride = v.byteStride || n * T.BYTES_PER_ELEMENT;
    let out;
    if (stride === n * T.BYTES_PER_ELEMENT) out = new T(buf.slice(off, off + a.count * stride));
    else {
      const per = stride / T.BYTES_PER_ELEMENT, all = new T(buf.slice(off, off + (a.count - 1) * stride + n * T.BYTES_PER_ELEMENT));
      out = new T(a.count * n);
      for (let k = 0; k < a.count; k++) for (let c = 0; c < n; c++) out[k * n + c] = all[k * per + c];
    }
    if (a.normalized && NORM[a.componentType]) {
      const k = 1 / NORM[a.componentType], f = new Float32Array(out.length);
      for (let j = 0; j < out.length; j++) f[j] = Math.max(-1, out[j] * k);
      return f;
    }
    return out;
  };
  return { json, view, read };
}

// 3x4 row-major matrices
function trs(o, t, q, s) {
  const [x, y, z, w] = q;
  o[0] = (1 - 2 * (y * y + z * z)) * s[0]; o[1] = 2 * (x * y - z * w) * s[1]; o[2] = 2 * (x * z + y * w) * s[2]; o[3] = t[0];
  o[4] = 2 * (x * y + z * w) * s[0]; o[5] = (1 - 2 * (x * x + z * z)) * s[1]; o[6] = 2 * (y * z - x * w) * s[2]; o[7] = t[1];
  o[8] = 2 * (x * z - y * w) * s[0]; o[9] = 2 * (y * z + x * w) * s[1]; o[10] = (1 - 2 * (x * x + y * y)) * s[2]; o[11] = t[2];
  return o;
}
function mul(o, a, b) {
  for (let r = 0; r < 12; r += 4) {
    const a0 = a[r], a1 = a[r + 1], a2 = a[r + 2], a3 = a[r + 3];
    o[r] = a0 * b[0] + a1 * b[4] + a2 * b[8];
    o[r + 1] = a0 * b[1] + a1 * b[5] + a2 * b[9];
    o[r + 2] = a0 * b[2] + a1 * b[6] + a2 * b[10];
    o[r + 3] = a0 * b[3] + a1 * b[7] + a2 * b[11] + a3;
  }
  return o;
}

function sampleTrack(tr, t, out) {
  const { times, vals, n, step } = tr, last = times.length - 1;
  // frames are baked in order, so the search resumes where it stopped
  let i = tr.i || 0;
  if (times[i] > t) i = 0;
  while (i < last && times[i + 1] <= t) i++;
  tr.i = i;
  const j = Math.min(last, i + 1);
  const u = step || j === i ? 0 : Math.min(1, Math.max(0, (t - times[i]) / (times[j] - times[i])));
  let sign = 1;
  if (n === 4) { let d = 0; for (let k = 0; k < 4; k++) d += vals[i * 4 + k] * vals[j * 4 + k]; if (d < 0) sign = -1; }
  for (let k = 0; k < n; k++) out[k] = vals[i * n + k] * (1 - u) + vals[j * n + k] * u * sign;
  if (n === 4) { const l = Math.hypot(out[0], out[1], out[2], out[3]) || 1; for (let k = 0; k < 4; k++) out[k] /= l; }
  return out;
}

// Parses a model and bakes its clips. Free of WebGL, so tests can run it.
export function parseModel(buf) {
  const { json, view, read } = readGlb(buf);
  const nodes = json.nodes, skin = json.skins[0];
  const meta = JSON.parse(nodes.find((n) => n.extras?.td).extras.td);
  const parent = new Array(nodes.length).fill(-1);
  nodes.forEach((n, i) => (n.children || []).forEach((c) => { parent[c] = i; }));
  const order = [];
  const visit = (i) => { order.push(i); (nodes[i].children || []).forEach(visit); };
  json.scenes[json.scene || 0].nodes.forEach(visit);
  const ibm = read(skin.inverseBindMatrices), nb = skin.joints.length;
  const inv = skin.joints.map((_, b) => { const m = ibm.subarray(b * 16, b * 16 + 16); return [m[0], m[4], m[8], m[12], m[1], m[5], m[9], m[13], m[2], m[6], m[10], m[14]]; });
  const byName = Object.fromEntries(skin.joints.map((j, b) => [nodes[j].name, b]));

  const clips = {};
  let rows = 0;
  for (const an of json.animations) {
    const c = { ...meta.clips[an.name], name: an.name };
    c.n = Math.max(2, Math.round(c.dur * FPS)) + 1;
    c.row = rows; rows += c.n;
    c.tracks = {};
    for (const ch of an.channels) {
      const s = an.samplers[ch.sampler], path = ch.target.path;
      (c.tracks[ch.target.node] ||= {})[path] = { times: read(s.input), vals: read(s.output), n: path === "rotation" ? 4 : 3, step: s.interpolation === "STEP" };
    }
    clips[an.name] = c;
  }
  const bones = new Float32Array(rows * nb * 12);
  const G = nodes.map(() => new Float32Array(12)), L = new Float32Array(12), O = new Float32Array(12);
  const T3 = [0, 0, 0], R4 = [0, 0, 0, 1], S3 = [1, 1, 1], I3 = [0, 0, 0], I4 = [0, 0, 0, 1], O3 = [1, 1, 1];
  for (const c of Object.values(clips)) {
    for (let f = 0; f < c.n; f++) {
      const t = (f / (c.n - 1)) * c.dur;
      for (const i of order) {
        const nd = nodes[i], tr = c.tracks[i];
        const T = tr?.translation ? sampleTrack(tr.translation, t, T3) : nd.translation || I3;
        const R = tr?.rotation ? sampleTrack(tr.rotation, t, R4) : nd.rotation || I4;
        const S = tr?.scale ? sampleTrack(tr.scale, t, S3) : nd.scale || O3;
        trs(L, T, R, S);
        if (parent[i] >= 0) mul(G[i], G[parent[i]], L); else G[i].set(L);
      }
      for (let b = 0; b < nb; b++) {
        bones.set(mul(O, G[skin.joints[b]], inv[b]), ((c.row + f) * nb + b) * 12);
      }
    }
    delete c.tracks;
  }
  const prim = json.meshes[0].primitives[0], A = prim.attributes;
  const upper = new Float32Array(nb);
  for (const [k, v] of Object.entries(meta.upper || {})) if (k in byName) upper[byName[k]] = v;
  // Points are offsets from a joint along the model's own axes. Carried
  // back into the rest pose, they follow the same matrices as the skin.
  const points = {};
  for (const [k, p] of Object.entries(meta.points || {})) {
    const b = byName[p.bone], m = inv[b];
    points[k] = { b, at: m && p.at.map((v, i) => v - (m[i] * m[3] + m[4 + i] * m[7] + m[8 + i] * m[11])) };
  }
  const img = json.images[0];
  return {
    ...meta, clips, nb, rows, bones, upper, points,
    pos: read(A.POSITION), nrm: read(A.NORMAL), uv: read(A.TEXCOORD_0), joints: read(A.JOINTS_0), weights: read(A.WEIGHTS_0),
    finish: A._FINISH ? read(A._FINISH) : null, finishN: A._FINISH ? SIZES[json.accessors[A._FINISH].type] : 3, index: read(prim.indices),
    image: { bytes: view(img.bufferView), type: img.mimeType },
  };
}

// The (fractional) row of the bone texture for time u in 0..1 of a clip.
export function rowOf(model, name, u) {
  const c = model.clips[name] || model.clips.idle;
  u = c.loop ? u - Math.floor(u) : Math.min(1, Math.max(0, u));
  return c.row + Math.min(c.n - 1 - 1e-3, u * (c.n - 1));
}

// Where a named point of the model is at a row, in model space.
export function pointAt(model, name, row) {
  const p = model.points[name];
  if (!p) return [0, model.height * 0.6, 0];
  const m = model.bones, o = (Math.round(row) * model.nb + p.b) * 12, [x, y, z] = p.at;
  return [m[o] * x + m[o + 1] * y + m[o + 2] * z + m[o + 3], m[o + 4] * x + m[o + 5] * y + m[o + 6] * z + m[o + 7], m[o + 8] * x + m[o + 9] * y + m[o + 10] * z + m[o + 11]];
}

// Bounds of a model in one baked frame: [[x0, y0, z0], [x1, y1, z1]].
export function extentAt(model, row) {
  const m = model, b = m.bones, r = Math.round(row), n = m.pos.length / 3, step = Math.max(1, Math.floor(n / 1500));
  const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity], p = [0, 0, 0];
  for (let i = 0; i < n; i += step) {
    p[0] = p[1] = p[2] = 0;
    const x = m.pos[i * 3], y = m.pos[i * 3 + 1], z = m.pos[i * 3 + 2];
    for (let j = 0; j < 4; j++) {
      const w = m.weights[i * 4 + j]; if (!w) continue;
      const o = (r * m.nb + m.joints[i * 4 + j]) * 12;
      p[0] += w * (b[o] * x + b[o + 1] * y + b[o + 2] * z + b[o + 3]);
      p[1] += w * (b[o + 4] * x + b[o + 5] * y + b[o + 6] * z + b[o + 7]);
      p[2] += w * (b[o + 8] * x + b[o + 9] * y + b[o + 10] * z + b[o + 11]);
    }
    for (let k = 0; k < 3; k++) { if (p[k] < lo[k]) lo[k] = p[k]; if (p[k] > hi[k]) hi[k] = p[k]; }
  }
  return [lo, hi];
}

const loading = new Map();
const modelUrl = (key) => `/assets/v3/foes/${key}.glb`;
export function loadModel(key, url = modelUrl(key)) {
  if (!loading.has(url)) {
    const p = fetch(url).then((r) => { if (!r.ok) throw new Error(`could not load ${url}`); return r.arrayBuffer(); }).then(async (buf) => {
      const m = parseModel(buf);
      m.key = key;
      const blob = new Blob([m.image.bytes], { type: m.image.type });
      m.image = null;
      m.bitmap = await createImageBitmap(blob, { premultiplyAlpha: "none", colorSpaceConversion: "none" }).catch(() => createImageBitmap(blob));
      return m;
    });
    p.catch(() => loading.delete(url));
    loading.set(url, p);
  }
  return loading.get(url);
}

// Fetches and prepares models one at a time while the menus idle, so that
// the first battle opens sooner.
export async function warmModels(keys) {
  for (const k of keys) {
    await new Promise((r) => (window.requestIdleCallback ? requestIdleCallback(r, { timeout: 1500 }) : setTimeout(r, 120)));
    frameOf(await loadModel(k));
  }
}

// ---------------------------------------------------------------- drawing
const SKIN = `#version 300 es
precision highp float;
precision highp int;
layout(location=0) in vec3 aPos;
layout(location=1) in vec3 aNrm;
layout(location=2) in vec2 aUv;
layout(location=3) in vec4 aJoint;
layout(location=4) in vec4 aWeight;
layout(location=5) in vec3 aFinish;
layout(location=9) in vec4 iPose;   // row a, row b, weight of b, weight of the hit row
layout(location=10) in vec4 iFx;    // hit row, dissolve, roll, aspect
uniform highp sampler2D uBones;
uniform float uUpper[64];
mat3x4 boneAt(int b, float row){
  int r=int(row); float f=row-float(r); int x=b*3;
  return mat3x4(mix(texelFetch(uBones,ivec2(x,r),0),texelFetch(uBones,ivec2(x,r+1),0),f),
                mix(texelFetch(uBones,ivec2(x+1,r),0),texelFetch(uBones,ivec2(x+1,r+1),0),f),
                mix(texelFetch(uBones,ivec2(x+2,r),0),texelFetch(uBones,ivec2(x+2,r+1),0),f));
}
mat3x4 posed(int b){
  mat3x4 m=boneAt(b,iPose.x);
  if(iPose.z>0.001) m=m*(1.0-iPose.z)+boneAt(b,iPose.y)*iPose.z;
  float h=iPose.w*uUpper[b];
  if(h>0.001) m=m*(1.0-h)+boneAt(b,iFx.x)*h;
  return m;
}
mat3x4 skin(){
  mat3x4 m=posed(int(aJoint.x))*aWeight.x;
  if(aWeight.y>0.0) m+=posed(int(aJoint.y))*aWeight.y;
  if(aWeight.z>0.0) m+=posed(int(aJoint.z))*aWeight.z;
  if(aWeight.w>0.0) m+=posed(int(aJoint.w))*aWeight.w;
  return m;
}
`;

const VS = `${SKIN}
layout(location=6) in vec4 iCell;   // centre and half size of the cell, in clip space
layout(location=7) in vec4 iView;   // x, y offset of the origin and scale, in cell units; w = depth range
layout(location=8) in vec4 iRot;    // cos, sin of yaw; cos, sin of pitch
out vec2 vUv; out vec3 vN; out vec3 vFin; out vec3 vRest; out vec4 vClip; out float vDis; out float vH;
void main(){
  mat3x4 m=skin();
  vec3 p=vec4(aPos,1.0)*m;
  vec3 n=vec4(aNrm,0.0)*m;
  vH=p.y;
  // bank about the forward axis, turn about the vertical, then tilt the view
  float cr=cos(iFx.z), sr=sin(iFx.z);
  mat2 R=mat2(cr,sr,-sr,cr); p.xy=R*p.xy; n.xy=R*n.xy;
  mat3 Y=mat3(iRot.x,0.0,-iRot.y, 0.0,1.0,0.0, iRot.y,0.0,iRot.x);
  mat3 X=mat3(1.0,0.0,0.0, 0.0,iRot.z,iRot.w, 0.0,-iRot.w,iRot.z);
  p=X*(Y*p); n=X*(Y*n);
  vec2 c=iView.xy+p.xy*iView.z*vec2(iFx.w,1.0);
  vClip=vec4(c,0.0,1.0);
  gl_Position=vec4(iCell.xy+c*iCell.zw,-p.z/iView.w,1.0);
  vUv=aUv; vN=n; vFin=aFinish; vRest=aPos; vDis=iFx.y;
}`;

const PAINT = `#version 300 es
precision highp float;
uniform sampler2D uTex;
uniform float uUnit;
float hash(vec3 p){ p=fract(p*0.3183099+0.1); p*=17.0; return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); }
float vnoise(vec3 x){
  vec3 i=floor(x), f=fract(x); f=f*f*(3.0-2.0*f);
  return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x),mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),
             mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x),mix(hash(i+vec3(0,1,1)),hash(i+vec3(1,1,1)),f.x),f.y),f.z);
}
// Gouache-like light: a warm key, cool sky above, earth bounce below.
// up is the world's vertical and back the direction of the cool rim.
vec3 paint(vec3 base, vec3 n, vec3 fin, vec3 L, vec3 V, vec3 up, vec3 back, vec3 key, float sun){
  float metal=fin.x, gloss=fin.y, glow=fin.z;
  float d=dot(n,L);
  float wrap=clamp((d+0.3)/1.3,0.0,1.0);
  float lit=mix(wrap*wrap*(3.0-2.0*wrap),smoothstep(0.38,0.62,wrap),0.45)*sun;
  float h=dot(n,up);
  vec3 amb=mix(vec3(0.46,0.34,0.30),vec3(0.52,0.55,0.74),h*0.5+0.5);
  // shadows keep their colour, as in gouache
  vec3 shadeC=base*amb*1.05; shadeC=mix(vec3(dot(shadeC,vec3(0.33))),shadeC,1.25);
  vec3 col=mix(shadeC,base*key*1.12+base*amb*0.25,lit);
  vec3 H=normalize(L+V);
  float sp=pow(max(dot(n,H),0.0),mix(8.0,48.0,gloss))*sun;
  if(metal>0.01){
    vec3 r=reflect(-V,n);
    float ry=dot(r,up);
    float env=smoothstep(-0.6,0.8,ry);
    float hor=1.0-smoothstep(0.0,0.25,abs(ry+0.05));
    vec3 mc=base*(0.30+env*0.95+lit*0.45)+base*hor*0.25+mix(base,vec3(1.0,0.97,0.9),0.65)*sp*1.6;
    col=mix(col,mc,metal*0.85);
  }
  col+=vec3(1.0,0.95,0.85)*sp*gloss*0.4*(1.0-metal);
  float rim=pow(1.0-clamp(dot(n,V),0.0,1.0),2.5);
  col+=rim*smoothstep(-0.1,0.7,dot(n,back))*vec3(0.6,0.7,1.0)*(0.25+base*0.6)*0.8;
  col+=rim*smoothstep(0.0,0.8,d)*vec3(0.5,0.36,0.18)*0.6*sun;
  return mix(col,min(base*1.3+0.1,vec3(1.0)),glow);
}
vec3 dissolve(vec3 col, vec3 rest, float h, float dis, vec3 edge){
  if(dis<=0.0) return col;
  float k=vnoise(rest/uUnit*9.0)*0.65+vnoise(rest/uUnit*23.0)*0.35;
  k=k*0.75+clamp(h/uUnit,0.0,1.0)*0.25;
  float e=k-(dis*1.15-0.08);
  if(e<0.0) discard;
  return mix(edge*1.2,col,smoothstep(0.0,0.09,e));
}
`;

const FS = `${PAINT}
in vec2 vUv; in vec3 vN; in vec3 vFin; in vec3 vRest; in vec4 vClip; in float vDis; in float vH;
out vec4 o;
void main(){
  vec2 c=vClip.xy;
  if(abs(c.x)>1.0||abs(c.y)>1.0) discard;
  vec3 base=texture(uTex,vUv).rgb;
  vec3 n=normalize(vN); if(!gl_FrontFacing) n=-n;
  vec3 col=paint(base,n,vFin,normalize(vec3(-0.55,0.72,0.45)),vec3(0.0,0.0,1.0),vec3(0.0,1.0,0.0),normalize(vec3(0.85,0.45,-0.25)),vec3(1.12,1.0,0.84),1.0);
  o=vec4(dissolve(col,vRest,vH,vDis,vec3(1.0,0.62,0.25)),1.0);
}`;

// The same creatures standing in a scene of their own, for the compendium.
const WORLD_VS = `${SKIN}
layout(location=6) in vec4 iAt;     // position, scale
layout(location=7) in vec4 iTurn;   // cos, sin of yaw; cos, sin of lean
layout(location=8) in vec4 iTint;   // colour, amount
layout(location=11) in vec4 iMore;  // flash, cover, edge colour packed
uniform mat4 uVP;
invariant gl_Position;
out vec2 vUv; out vec3 vN; out vec3 vFin; out vec3 vRest; out vec3 vW; out float vH;
flat out vec4 vTint; flat out vec4 vMore; flat out float vDis;
void main(){
  mat3x4 m=skin();
  vec3 p=vec4(aPos,1.0)*m;
  vec3 n=vec4(aNrm,0.0)*m;
  vH=p.y;
  float cr=cos(iFx.z), sr=sin(iFx.z);
  mat2 R=mat2(cr,sr,-sr,cr); p.xy=R*p.xy; n.xy=R*n.xy;
  // lean forward about the side axis
  mat2 P=mat2(iTurn.z,iTurn.w,-iTurn.w,iTurn.z); p.zy=P*p.zy; n.zy=P*n.zy;
  mat3 Y=mat3(iTurn.x,0.0,-iTurn.y, 0.0,1.0,0.0, iTurn.y,0.0,iTurn.x);
  vW=iAt.xyz+(Y*p)*iAt.w;
  vN=Y*n;
  gl_Position=uVP*vec4(vW,1.0);
  vUv=aUv; vFin=aFinish; vRest=aPos; vDis=iFx.y; vTint=iTint; vMore=iMore;
}`;

// Soft shadows from one sun, shared with the ground of the scene.
export const SHADOW_GLSL = `
uniform highp sampler2DShadow uShadow;
uniform mat4 uLightVP;
uniform float uTexel;
float sunlight(vec3 w, vec3 n){
  vec4 s=uLightVP*vec4(w+n*0.045,1.0);
  vec3 q=s.xyz*0.5+0.5; q.z-=0.002;
  if(q.x<0.0||q.x>1.0||q.y<0.0||q.y>1.0) return 1.0;
  float t=uTexel*1.2;
  return 0.25*(texture(uShadow,q+vec3(t,t*0.4,0.0))+texture(uShadow,q+vec3(-t*0.4,t,0.0))+texture(uShadow,q+vec3(-t,-t*0.4,0.0))+texture(uShadow,q+vec3(t*0.4,-t,0.0)));
}`;

const WORLD_FS = `${PAINT}${SHADOW_GLSL}
uniform vec3 uEye, uSun, uBack, uKey, uAmb;
uniform vec4 uLamp[3]; uniform vec3 uLampCol[3];
in vec2 vUv; in vec3 vN; in vec3 vFin; in vec3 vRest; in vec3 vW; in float vH;
flat in vec4 vTint; flat in vec4 vMore; flat in float vDis;
out vec4 o;
void main(){
  vec3 base=texture(uTex,vUv).rgb;
  vec3 n=normalize(vN); if(!gl_FrontFacing) n=-n;
  vec3 V=normalize(uEye-vW);
  float sun=mix(0.35,1.0,sunlight(vW,n));
  vec3 col=paint(base,n,vFin,uSun,V,vec3(0.0,1.0,0.0),uBack,uKey,sun)*uAmb;
  for(int i=0;i<3;i++){
    if(uLamp[i].w<=0.0) continue;
    vec3 l=uLamp[i].xyz-vW; float d=length(l);
    float k=clamp(1.0-d/uLamp[i].w,0.0,1.0);
    col+=uLampCol[i]*k*k*(0.35+0.65*max(dot(n,l/max(d,0.001)),0.0))*(0.3+base);
  }
  float l=dot(col,vec3(0.3,0.59,0.11));
  col=mix(col,vTint.rgb*(0.35+l*1.1),vTint.a);
  col=mix(col,vec3(1.0,0.93,0.8),vMore.x);
  vec3 edge=vMore.z<0.5?vec3(1.0,0.62,0.25):vMore.z<1.5?vec3(0.75,0.4,1.0):vec3(1.0,0.9,0.55);
  o=vec4(dissolve(col,vRest,vH,vDis,edge)*vMore.y,vMore.y);
}`;

const DEPTH_FS = `#version 300 es
precision mediump float;
flat in float vDis; flat in vec4 vMore;
void main(){ if(vDis>0.6) discard; }`;

export function compile(gl, vs, fs) {
  const p = gl.createProgram();
  for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
    const s = gl.createShader(type);
    gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    gl.attachShader(p, s);
  }
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
  const u = {};
  for (let i = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS) - 1; i >= 0; i--) {
    const name = gl.getActiveUniform(p, i).name.replace(/\[0\]$/, "");
    u[name] = gl.getUniformLocation(p, name);
  }
  return { p, u };
}

// Draws skinned creatures into whatever framebuffer is bound. With `world`
// they stand in a 3D scene; otherwise each fills a cell of a sheet.
export class Skinner {
  constructor(gl, world = false) {
    this.gl = gl;
    this.INST = world ? 24 : 20;
    this.prog = world ? compile(gl, WORLD_VS, WORLD_FS) : compile(gl, VS, FS);
    if (world) this.depth = compile(gl, WORLD_VS, DEPTH_FS);
    this.gpu = new Map();
    this.queue = new Map();
    this.calls = 0; this.tris = 0;
  }

  upload(m) {
    let g = this.gpu.get(m);
    if (g) return g;
    const gl = this.gl, INST = this.INST;
    g = { vao: gl.createVertexArray(), count: m.index.length, type: m.index instanceof Uint32Array ? gl.UNSIGNED_INT : gl.UNSIGNED_SHORT, bufs: [] };
    gl.bindVertexArray(g.vao);
    const nv = m.pos.length / 3;
    // one interleaved vertex: pos3 nrm3 uv2 fin3 w4 (floats) + joints
    const F = 15, data = new Float32Array(nv * F);
    for (let i = 0; i < nv; i++) {
      const o = i * F;
      data.set(m.pos.subarray(i * 3, i * 3 + 3), o); data.set(m.nrm.subarray(i * 3, i * 3 + 3), o + 3);
      data.set(m.uv.subarray(i * 2, i * 2 + 2), o + 6);
      if (m.finish) data.set(m.finish.subarray(i * m.finishN, i * m.finishN + 3), o + 8); else data[o + 9] = 0.1;
      data.set(m.weights.subarray(i * 4, i * 4 + 4), o + 11);
    }
    const buf = (target, arr, usage = gl.STATIC_DRAW) => { const b = gl.createBuffer(); gl.bindBuffer(target, b); gl.bufferData(target, arr, usage); g.bufs.push(b); return b; };
    buf(gl.ARRAY_BUFFER, data);
    for (const [loc, n, off] of [[0, 3, 0], [1, 3, 3], [2, 2, 6], [5, 3, 8], [4, 4, 11]]) { gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, n, gl.FLOAT, false, F * 4, off * 4); }
    buf(gl.ARRAY_BUFFER, Uint8Array.from(m.joints));
    gl.enableVertexAttribArray(3); gl.vertexAttribPointer(3, 4, gl.UNSIGNED_BYTE, false, 4, 0);
    buf(gl.ELEMENT_ARRAY_BUFFER, m.index instanceof Uint32Array ? m.index : Uint16Array.from(m.index));
    g.cap = 16;
    g.inst = buf(gl.ARRAY_BUFFER, g.cap * INST * 4, gl.DYNAMIC_DRAW);
    for (let i = 0; i < INST / 4; i++) { gl.enableVertexAttribArray(6 + i); gl.vertexAttribPointer(6 + i, 4, gl.FLOAT, false, INST * 4, i * 16); gl.vertexAttribDivisor(6 + i, 1); }
    gl.bindVertexArray(null);

    // premultiplying would corrupt the fourth column of every matrix
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
    gl.activeTexture(gl.TEXTURE0);
    g.bones = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, g.bones);
    // one spare row so that the last frame may be read in pairs
    const rows = new Float32Array((m.rows + 1) * m.nb * 12);
    rows.set(m.bones); rows.set(m.bones.subarray((m.rows - 1) * m.nb * 12), m.rows * m.nb * 12);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, m.nb * 3, m.rows + 1, 0, gl.RGBA, gl.FLOAT, rows);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    g.tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, g.tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, m.bitmap);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    g.upper = new Float32Array(64); g.upper.set(m.upper.subarray(0, 64));
    this.gpu.set(m, g);
    return g;
  }

  slot(m) {
    const INST = this.INST;
    let q = this.queue.get(m);
    if (!q) this.queue.set(m, (q = { d: new Float32Array(INST * 16), n: 0, sent: false }));
    if ((q.n + 1) * INST > q.d.length) { const d = new Float32Array(q.d.length * 2); d.set(q.d); q.d = d; }
    q.at = q.n++ * INST; q.sent = false;
    return q;
  }

  // o: { cell:[cx,cy,hw,hh], x, y, s, depth, yaw, pitch, a, b, w, hit, hitRow, dis, roll }
  push(m, o) {
    const q = this.slot(m), d = q.d, i = q.at, c = o.cell;
    d[i] = c[0]; d[i + 1] = c[1]; d[i + 2] = c[2]; d[i + 3] = c[3];
    d[i + 4] = o.x; d[i + 5] = o.y; d[i + 6] = o.s; d[i + 7] = o.depth;
    d[i + 8] = Math.cos(o.yaw); d[i + 9] = Math.sin(o.yaw); d[i + 10] = Math.cos(o.pitch); d[i + 11] = Math.sin(o.pitch);
    d[i + 12] = o.a; d[i + 13] = o.b ?? o.a; d[i + 14] = o.w || 0; d[i + 15] = o.hit || 0;
    d[i + 16] = o.hitRow || 0; d[i + 17] = o.dis || 0; d[i + 18] = o.roll || 0; d[i + 19] = o.aspect || 1;
  }

  // o: { x, y, z, s, yaw, lean, roll, a, b, w, hit, hitRow, dis, tint:[r,g,b,k], flash, cover, edge }
  place(m, o) {
    const q = this.slot(m), d = q.d, i = q.at, t = o.tint, lean = o.lean || 0;
    d[i] = o.x; d[i + 1] = o.y; d[i + 2] = o.z; d[i + 3] = o.s;
    d[i + 4] = Math.cos(o.yaw); d[i + 5] = Math.sin(o.yaw); d[i + 6] = Math.cos(lean); d[i + 7] = Math.sin(lean);
    if (t) { d[i + 8] = t[0]; d[i + 9] = t[1]; d[i + 10] = t[2]; d[i + 11] = t[3]; } else d[i + 11] = 0;
    d[i + 12] = o.a; d[i + 13] = o.b ?? o.a; d[i + 14] = o.w || 0; d[i + 15] = o.hit || 0;
    d[i + 16] = o.hitRow || 0; d[i + 17] = o.dis || 0; d[i + 18] = o.roll || 0; d[i + 19] = 0;
    d[i + 20] = o.flash || 0; d[i + 21] = o.cover ?? 1; d[i + 22] = o.edge || 0; d[i + 23] = 0;
  }

  // Draws what was queued. `setup(u)` fills the uniforms of a world pass;
  // `keep` leaves the queue for another pass.
  draw(prog = this.prog, setup = null, keep = false, glass = false) {
    const gl = this.gl, u = prog.u, INST = this.INST;
    this.calls = 0; this.tris = 0;
    gl.useProgram(prog.p);
    gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.depthMask(!glass);
    if (glass) { gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); } else gl.disable(gl.BLEND);
    gl.disable(gl.CULL_FACE);
    gl.uniform1i(u.uTex ?? null, 0); gl.uniform1i(u.uBones, 1);
    if (setup) setup(u);
    for (const [m, q] of this.queue) {
      if (!q.n) continue;
      const g = this.upload(m);
      gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, g.bones);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, g.tex);
      gl.uniform1fv(u.uUpper, g.upper);
      if (u.uUnit) gl.uniform1f(u.uUnit, m.height);
      gl.bindVertexArray(g.vao);
      if (!q.sent) {
        gl.bindBuffer(gl.ARRAY_BUFFER, g.inst);
        if (q.n > g.cap) { g.cap = q.d.length / INST; gl.bufferData(gl.ARRAY_BUFFER, g.cap * INST * 4, gl.DYNAMIC_DRAW); }
        gl.bufferSubData(gl.ARRAY_BUFFER, 0, q.d, 0, q.n * INST);
        q.sent = true;
      }
      gl.drawElementsInstanced(gl.TRIANGLES, g.count, g.type, 0, q.n);
      this.calls++; this.tris += (g.count / 3) * q.n;
      if (!keep) q.n = 0;
    }
    gl.bindVertexArray(null);
    gl.disable(gl.DEPTH_TEST);
    if (glass) { gl.depthMask(true); gl.disable(gl.BLEND); }
  }

  // Draws what was queued see-through: depth first, so only the nearest
  // surface of each is blended in.
  drawGlass(setup) {
    const gl = this.gl;
    gl.colorMask(false, false, false, false);
    this.draw(this.depth, setup, true);
    gl.colorMask(true, true, true, true);
    this.draw(this.prog, setup, false, true);
  }

  // Frees what the GPU holds of every model but those in `keep`.
  evict(keep) {
    const gl = this.gl;
    for (const [m, g] of this.gpu) {
      if (keep.has(m)) continue;
      g.bufs.forEach((b) => gl.deleteBuffer(b));
      gl.deleteVertexArray(g.vao); gl.deleteTexture(g.bones); gl.deleteTexture(g.tex);
      this.gpu.delete(m); this.queue.delete(m);
    }
  }
}

// ---------------------------------------------------------------- posing
const TAU = Math.PI * 2;
export const turnTo = (a, b, k) => { let d = (b - a) % TAU; if (d > Math.PI) d -= TAU; if (d < -Math.PI) d += TAU; return a + d * k; };

// Plays clips on one creature, crossfading whenever the clip changes.
export class Actor {
  constructor(model) {
    this.m = model;
    this.clip = "idle"; this.u = 0;
    this.from = 0; this.fade = 1; this.fadeLen = 0.15;
    this.flinch = -1; this.flinchK = 1;
    this.out = { a: 0, b: 0, w: 0, hit: 0, hitRow: 0 };
  }
  has(c) { return !!this.m.clips[c]; }
  info(c = this.clip) { return this.m.clips[c] || this.m.clips.idle; }
  get row() { return rowOf(this.m, this.clip, this.u); }
  // Shows clip `c` at u. A change of clip, or `cut`, blends from what was shown.
  show(c, u, fade = 0.15, cut = false) {
    if (!this.m.clips[c]) c = "idle";
    if (c !== this.clip || cut) {
      this.from = this.fade < 0.5 ? this.from : this.row;
      this.fade = fade > 0 ? 0 : 1; this.fadeLen = fade || 1;
      this.clip = c;
    }
    this.u = u;
  }
  play(c, dt, rate = 1, fade = 0.15) {
    const i = this.info(c);
    const u = c === this.clip ? this.u + (dt * rate) / i.dur : 0;
    this.show(c, i.loop ? u - Math.floor(u) : Math.min(1, u), fade);
    return this.u;
  }
  react(k = 1) { if (this.flinch < 0 || this.flinch > 0.5) { this.flinch = 0; this.flinchK = k; } }
  step(dt) {
    if (this.fade < 1) this.fade = Math.min(1, this.fade + dt / this.fadeLen);
    if (this.flinch >= 0) { this.flinch += dt / this.info("hit").dur; if (this.flinch >= 1) this.flinch = -1; }
  }
  pose() {
    const o = this.out, r = this.row;
    if (this.fade < 1) { const f = this.fade * this.fade * (3 - 2 * this.fade); o.a = this.from; o.b = r; o.w = Math.max(0.002, f); }
    else { o.a = r; o.b = r; o.w = 0; }
    if (this.flinch >= 0 && this.has("hit")) { o.hitRow = rowOf(this.m, "hit", this.flinch); o.hit = this.flinchK * Math.min(1, this.flinch * 8, (1 - this.flinch) * 4); }
    else o.hit = 0;
    return o;
  }
  copy() { const c = Object.assign(new Actor(this.m), this); c.out = { ...this.out }; return c; }
}

// ---------------------------------------------------------------- the crowd
// Every creature in view is drawn into its own cell of an offscreen sheet.
// The battlefield then lays those cells among its sprites, so creatures sort
// with towers and take the same shadows, tints and fades.
export class Crowd {
  constructor(gl, size = 2048) {
    this.gl = gl;
    this.skin = new Skinner(gl);
    this.models = {};
    this.items = [];
    this.shared = new Map();
    this.kept = new Map();
    this.share = 0;
    this.turn = 0;
    this.bands = 1;
    this.dealt = 0;
    this.size = size;
    this.tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, this.tex);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, size, size);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    this.fb = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, this.tex, 0);
    const r = gl.createRenderbuffer();
    gl.bindRenderbuffer(gl.RENDERBUFFER, r);
    gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT16, size, size);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, r);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  }

  async load(keys) {
    await Promise.all(keys.map(async (k) => { const m = await loadModel(k); frameOf(m); this.skin.upload(m); this.models[k] = m; }));
  }

  // `share`: 0 draws every creature, 1 and 2 let look-alikes share.
  begin(share = 0) { this.items.length = 0; this.shared.clear(); this.share = share; }

  // Queues a creature. `px` is device pixels per model unit. Returns the
  // cell, filled in by render(). In a horde, creatures of one kind heading
  // the same way march in a few files (`o.same` = [clip, file, u]); each
  // file is drawn once and shared. `o.who` names the creature across frames.
  add(m, px, o) {
    if (this.share && o.same) {
      let [clip, file, u] = o.same;
      const coarse = this.share > 1, n = coarse ? 4 : 8, loop = m.clips[clip]?.loop;
      if (coarse) { if (loop) { u -= file / 3; file %= 2; u += file / 2; } else { file = Math.round(file / 2) * 2; u = file / 14; } }
      const dir = (((Math.round((o.yaw / TAU) * n) * (DIRS / n)) % DIRS) + DIRS) % DIRS;
      const key = `${m.key}/${clip}/${dir}/${file}`;
      let it = this.shared.get(key);
      if (!it) {
        const yaw = (dir / DIRS) * TAU;
        it = { m, px, id: key, o: { yaw, pitch: o.pitch, wide: o.wide, a: rowOf(m, clip, u) }, F: boxOf(m, yaw, o.wide) };
        this.shared.set(key, it); this.items.push(it);
      }
      it.px = Math.max(it.px, px);
      return { src: it };
    }
    const it = { m, px, o, id: o.who, F: boxOf(m, o.yaw, o.wide) };
    it.src = it;
    this.items.push(it);
    return it;
  }

  tris() { let n = 0; for (const it of this.items) n += it.m.index.length / 3; return n; }

  // Draws the queued creatures. With `every` above 1 the sheet is split
  // into that many bands and one band is redrawn each frame; the others
  // keep what they showed.
  render(limit = 1, every = 1) {
    const gl = this.gl, N = this.size, items = this.items;
    if (!items.length) { this.skin.calls = this.skin.tris = 0; return; }
    for (const it of items) it.k = Math.min(it.px * limit, 900 / Math.max(it.F.w, it.F.h));
    let fresh = every !== this.bands || every === 1;
    this.bands = every;
    this.turn = (this.turn + 1) % every;
    const H = Math.floor(N / every);
    let bands, kept;
    for (;;) {
      bands = Array.from({ length: every }, () => []);
      kept = new Map();
      for (const it of items) {
        const old = fresh || it.id === undefined ? null : this.kept.get(it.id);
        if (old && old.m === it.m) {
          it.band = old.band;
          if (it.band !== this.turn) it.held = old; else bands[it.band].push(it);
        } else {
          // newcomers join the band drawn now
          it.band = fresh ? this.dealt++ % every : this.turn;
          bands[it.band].push(it);
        }
        if (every > 1 && it.id !== undefined) kept.set(it.id, it);
      }
      // deal the cells out evenly again when one band has grown heavy
      if (fresh || bands[this.turn].length < (items.length / every) * 1.6 + 6) break;
      fresh = true;
      for (const it of items) it.held = null;
    }
    for (const it of items) if (it.held) { const o = it.held; it.F = o.F; it.u0 = o.u0; it.u1 = o.u1; it.v0 = o.v0; it.v1 = o.v1; it.held = null; }
    this.kept = kept;
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.fb);
    gl.viewport(0, 0, N, N);
    gl.clearColor(0, 0, 0, 0); gl.depthMask(true);
    gl.enable(gl.SCISSOR_TEST);
    bands.forEach((list, b) => {
      if (!fresh && b !== this.turn) return;
      const used = pack(list, N, H, b * H);
      this.used = used;
      gl.scissor(0, b * H, N, every > 1 ? H : used);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      for (const it of list) {
        const F = it.F, o = it.o;
        o.cell = [((it.cx + it.cw / 2) / N) * 2 - 1, ((it.cy + it.ch / 2) / N) * 2 - 1, it.cw / N, it.ch / N];
        // cell units span -1..1 on both axes; keep pixels square through the aspect
        o.s = 2 / F.h; o.aspect = F.h / F.w; o.x = -((F.x0 + F.x1) / 2) * o.s * o.aspect; o.y = -((F.y0 + F.y1) / 2) * o.s; o.depth = F.r * 1.5;
        this.skin.push(it.m, o);
        it.u0 = it.cx / N; it.u1 = (it.cx + it.cw) / N; it.v0 = (it.cy + it.ch) / N; it.v1 = it.cy / N;
      }
    });
    gl.disable(gl.SCISSOR_TEST);
    this.skin.draw();
    // the depth is of no further use, which spares tiled GPUs a write
    gl.invalidateFramebuffer(gl.FRAMEBUFFER, [gl.DEPTH_ATTACHMENT]);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  }
}

// Lays cells out in rows within a band of the sheet, shrinking all alike
// until they fit. Returns the height used.
function pack(items, W, H, top) {
  let area = 0;
  for (const it of items) area += (it.F.w * it.k + 6) * (it.F.h * it.k + 6);
  let fit = Math.min(1, Math.sqrt((W * H * 0.8) / (area || 1)));
  items.sort((a, b) => b.F.h * b.k - a.F.h * a.k);
  for (;; fit *= 0.85) {
    let x = 0, y = 0, rowH = 0, ok = true;
    for (const it of items) {
      it.cw = Math.max(8, Math.ceil(it.F.w * it.k * fit)); it.ch = Math.max(8, Math.ceil(it.F.h * it.k * fit));
      if (x + it.cw + 4 > W) { x = 0; y += rowH; rowH = 0; }
      if (y + it.ch + 4 > H) { ok = false; break; }
      it.cx = x + 2; it.cy = top + y + 2; x += it.cw + 4; rowH = Math.max(rowH, it.ch + 4);
    }
    if (ok) return y + rowH;
  }
}

export const PITCH = 0.5; // the view onto creatures on the battlefield, in radians

const DIRS = 16;
// Screen extents of a model seen from `pitch`, for each of DIRS headings,
// in model units: [x0, x1, y0, y1] about its origin.
export function frameOf(m, pitch = PITCH) {
  if (m.boxes) return m;
  const c = Math.cos(pitch), s = Math.sin(pitch), nv = m.pos.length / 3, stride = Math.max(1, Math.floor(nv / 400));
  const cloud = (names) => {
    const P = [];
    for (const n of names) {
      const C = m.clips[n]; if (!C) continue;
      for (let f = 0; f < C.n; f += Math.max(1, Math.floor(C.n / 6))) {
        for (let i = (f * 7) % stride; i < nv; i += stride) {
          let x = 0, y = 0, z = 0;
          const b = m.bones, px = m.pos[i * 3], py = m.pos[i * 3 + 1], pz = m.pos[i * 3 + 2];
          for (let j = 0; j < 4; j++) {
            const w = m.weights[i * 4 + j]; if (!w) continue;
            const o = ((C.row + f) * m.nb + m.joints[i * 4 + j]) * 12;
            x += w * (b[o] * px + b[o + 1] * py + b[o + 2] * pz + b[o + 3]);
            y += w * (b[o + 4] * px + b[o + 5] * py + b[o + 6] * pz + b[o + 7]);
            z += w * (b[o + 8] * px + b[o + 9] * py + b[o + 10] * pz + b[o + 11]);
          }
          P.push(x, y, z);
        }
      }
    }
    return P;
  };
  const boxes = (P) => {
    const pad = m.height * 0.08, out = [];
    for (let d = 0; d < DIRS; d++) {
      const a = (d / DIRS) * TAU, ca = Math.cos(a), sa = Math.sin(a);
      let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9, r = 0;
      for (let i = 0; i < P.length; i += 3) {
        const X = P[i] * ca + P[i + 2] * sa, Z = -P[i] * sa + P[i + 2] * ca, Y = P[i + 1] * c - Z * s;
        if (X < x0) x0 = X; if (X > x1) x1 = X; if (Y < y0) y0 = Y; if (Y > y1) y1 = Y;
        r = Math.max(r, Math.abs(Z) + Math.abs(P[i + 1]));
      }
      out.push({ x0: x0 - pad, x1: x1 + pad, y0: y0 - pad, y1: y1 + pad, w: x1 - x0 + 2 * pad, h: y1 - y0 + 2 * pad, r: r + pad });
    }
    return out;
  };
  const calm = cloud(["walk", "idle", "hit"]);
  m.boxes = boxes(calm);
  m.wideBoxes = boxes(calm.concat(cloud(Object.keys(m.clips).filter((k) => !["walk", "idle", "hit"].includes(k)))));
  return m;
}
export const boxOf = (m, yaw, wide) => (wide ? m.wideBoxes : m.boxes)[((Math.round((yaw / TAU) * DIRS) % DIRS) + DIRS) % DIRS];
