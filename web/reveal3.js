// The live tower of the unlock reveal. One shared offscreen WebGL canvas
// draws it rising, idling, loosing now and then and slowly turning, and
// rig3.js lays the picture on the reveal's 2D canvas.
import { Skinner, compile, loadModel } from "./foes3.js";
import { TOWER_ART } from "./art3.js";
import { towerKey } from "./tower3.js";
import { TOWER_SCALE as K, BANNER, BARRACKS, makeKeep, aimAt } from "./volley3.js";
import { makeHost, chains } from "./host3.js";

const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const norm = (v) => { const l = Math.hypot(v[0], v[1], v[2]) || 1; return [v[0] / l, v[1] / l, v[2] / l]; };
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const PITCH = 0.3, FOV = 0.42, SPIN = 0.32;

// Lit as on the battlefield. Nothing shows below the ground it rises from.
const SCENE = `
uniform vec3 uEye, uSun, uKey;
float figureSun(vec3 w, vec3 n){ return 1.0; }
vec3 sceneLight(vec3 col, vec3 base, vec3 w, vec3 n, float glow){ if(w.y < -2.0) discard; return col; }`;
const FULL_VS = `#version 300 es
out vec2 vUv;
void main(){ vec2 p=vec2((gl_VertexID<<1)&2, gl_VertexID&2); vUv=p; gl_Position=vec4(p*2.0-1.0,0.0,1.0); }`;
// Light added over nothing has no alpha of its own, and a 2D canvas would
// drop it. Give it just enough, and fade toward the edges of the picture.
const OUT_FS = `#version 300 es
precision highp float;
uniform sampler2D uTex; in vec2 vUv; out vec4 o;
void main(){
  vec4 c=texture(uTex,vUv);
  float m=max(c.r,max(c.g,c.b));
  vec2 e=min(vUv,1.0-vUv);
  float f=smoothstep(0.0,0.12,min(e.x,e.y));
  o=vec4(c.rgb,max(c.a,m))*f;
}`;

let V = null, failed = false;
const seen = new WeakMap();

function make(atlas) {
  const low = matchMedia("(pointer: coarse)").matches;
  const c = document.createElement("canvas");
  const gl = c.getContext("webgl2", { antialias: false, alpha: true, premultipliedAlpha: true, preserveDrawingBuffer: true, depth: false, stencil: false });
  if (!gl) throw new Error("WebGL2 unavailable");
  const v = { c, gl, low, skin: new Skinner(gl, true, SCENE), out: compile(gl, FULL_VS, OUT_FS), W: 0, H: 0, show: null, used: performance.now() };
  const H = (v.host = makeHost({ gl, atlas, quality: low ? "medium" : "high" })), { launch, blast } = H;
  // seen this close, hurled stones and their blasts are kept smaller
  H.launch = (t, o) => { const m = launch.call(H, t, o); if (t?.def.lob) m.small = 0.7; return m; };
  H.blast = (kind, level, x, y, r) => blast.call(H, kind, level, x, y, r * 0.6);
  c.addEventListener("webglcontextlost", () => { if (V === v) drop(); });
  // give the memory back once the reveal is over
  v.timer = setInterval(() => { if (V === v && performance.now() - v.used > 3000 && !v.on?.isConnected) drop(); else if (V === v && performance.now() - v.used > 30000) drop(); }, 2000);
  return v;
}
function drop() {
  if (!V) return;
  const v = V; V = null;
  clearInterval(v.timer);
  v.gl.getExtension("WEBGL_lose_context")?.loseContext();
}

function size(v, W, H) {
  if (v.W === W && v.H === H) return;
  const gl = v.gl;
  if (v.fb) { for (const f of [v.fb, v.ms]) gl.deleteFramebuffer(f); for (const r of v.rb) gl.deleteRenderbuffer(r); gl.deleteTexture(v.tex); }
  v.W = v.c.width = W; v.H = v.c.height = H;
  const n = Math.min(4, gl.getParameter(gl.MAX_SAMPLES));
  v.ms = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, v.ms);
  v.rb = [[gl.RGBA8, gl.COLOR_ATTACHMENT0], [gl.DEPTH_COMPONENT24, gl.DEPTH_ATTACHMENT]].map(([f, a]) => {
    const r = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, r);
    gl.renderbufferStorageMultisample(gl.RENDERBUFFER, n, f, W, H); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, a, gl.RENDERBUFFER, r);
    return r;
  });
  v.tex = gl.createTexture(); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, v.tex);
  gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, W, H);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  v.fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, v.fb);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, v.tex, 0);
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
}

// Starts a showing of one tower.
function begin(v, kind, level) {
  const key = towerKey(TOWER_ART[kind].key, level), s = { key, kind, level, t: null, age: 0, waited: 0, side: 1, next: 1.1, fade: 1 };
  v.show = s; v.host.reset(); v.host.towers = new Map();
  const go = (m) => {
    if (v.show !== s || V !== v) return;
    v.skin.evict(new Set([m])); v.skin.upload(m);
    const t = (s.t = v.host.enlistKeep(makeKeep(kind, level, 0, 0, m, -0.5)));
    t.gap = 2.4; t.range = 70;
    const [lo, hi] = m.body || m.bounds;
    s.top = Math.max(m.height, hi[1]) * K;
    s.rad = clamp(Math.max(hi[0] - lo[0], hi[2] - lo[2]) * 0.5, 0.45, 1.0) * K;
    // a model that comes late joins in where the still stood
    if (s.waited > 0.7) { s.fade = 0; v.host.sparkle(t, false); }
    else v.host.raiseFx(t, "build", 0.85);
    v.host.towers.set(0, t);
  };
  loadModel(key).then(go).catch(() => { s.lost = true; });
  return s;
}

function volley(v, s) {
  const H = v.host, t = s.t, d = t.def;
  if (t.kind === BANNER || t.kind === BARRACKS) { H.cheer(t, true); return; }
  const R = s.reach, side = s.side;
  const lob = d.lob, n = chains(t) ? 3 : Math.max(1, d.volley);
  // with little room at the sides, shots come forward across the dais
  const fore = Math.max(0, s.rad * 1.9 - R) + R * 0.25;
  const marks = Array.from({ length: n }, (_, i) => ({ x: side * R * (1 - i * 0.12), y: fore + R * (i * 0.22 - (n > 1 ? 0.15 : 0)), h: lob ? 6 : s.top * (0.3 + i * 0.12) }));
  s.aim = marks[0];
  t.keep.volley(() => {
    if (chains(t)) H.storm(t, marks);
    else H.fire(t, marks, null, { dur: lob ? 0.7 : 0.32 });
    if (d.burst > 1) for (let i = 1; i < d.burst; i++) H.after(i * 0.16, () => H.fire(t, marks, null, { dur: 0.32 }));
    s.rest = 0.9;
  });
}

function step(v, s, dt) {
  const H = v.host, t = s.t;
  s.age += dt; s.fade = Math.min(1, s.fade + dt * 4);
  if (!t.keep.busy) {
    // turning slows while a shot is loosed
    const busy = t.keep.shot >= 0;
    t.yaw += SPIN * dt * (busy ? 0.35 : 1);
    if (s.aim) aimAt(t, s.aim.x, s.aim.y, s.aim.h);
    if (s.rest > 0 && (s.rest -= dt) <= 0) { s.aim = null; t.keep.tiltGoal = 0; }
    if ((s.next -= dt) <= 0 && !busy) { s.side = -s.side; volley(v, s); s.next = Math.max(3.2, t.keep.fireLen + 1.6); }
  }
  H.stepKeep(t, dt, dt);
  H.step(dt);
}

// A camera that puts the tower's foot on row `gy` of a W by H picture, at
// `px` pixels per unit.
function camera(W, H, gy, px) {
  const d = H / 2 / Math.tan(FOV / 2) / px;
  const eye = [0, Math.sin(PITCH) * d, Math.cos(PITCH) * d];
  const f = norm([-eye[0], -eye[1], -eye[2]]), r = norm(cross(f, [0, 1, 0])), u = cross(r, f);
  const view = [r[0], u[0], -f[0], 0, r[1], u[1], -f[1], 0, r[2], u[2], -f[2], 0, -dot(r, eye), -dot(u, eye), dot(f, eye), 1];
  const q = 1 / Math.tan(FOV / 2), n = d * 0.3, far = d * 3, oy = 1 - (gy / H) * 2;
  const P = [q / (W / H), 0, 0, 0, 0, q, 0, 0, 0, -oy, (far + n) / (n - far), -1, 0, 0, (2 * far * n) / (n - far), 0];
  const vp = new Float32Array(16);
  for (let c = 0; c < 4; c++) for (let i = 0; i < 4; i++) vp[c * 4 + i] = P[i] * view[c * 4] + P[4 + i] * view[c * 4 + 1] + P[8 + i] * view[c * 4 + 2] + P[12 + i] * view[c * 4 + 3];
  return { vp, eye, view: { r, u, f }, focal: H / 2 / Math.tan(FOV / 2) };
}

function render(v, s) {
  const { gl, host: H, skin } = v, cam = s.cam;
  H.cam.vp = cam.vp; H.cam.eye = cam.eye; H.cam.view = cam.view; H.cam.focal = cam.focal;
  gl.bindFramebuffer(gl.FRAMEBUFFER, v.ms);
  gl.viewport(0, 0, v.W, v.H);
  gl.clearColor(0, 0, 0, 0); gl.depthMask(true); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  const sun = norm([-0.55, 0.75, 0.5]), key = [1.14, 1.02, 0.86];
  H.begin();
  H.flat("fx-shadow", 0, 0, s.t.half * 3.2, H.style(0.08, 0.04, 0.02, 0.45 * Math.min(1, s.age * 3)));
  H.drawKeepGlow(s.t);
  H.fill();
  H.under.flush();
  H.placeKeep(s.t, skin);
  skin.draw(skin.prog, (u) => {
    gl.uniformMatrix4fv(u.uVP, false, cam.vp);
    gl.uniform3fv(u.uSun, sun); gl.uniform3fv(u.uKey, key); gl.uniform3fv(u.uEye, cam.eye);
    gl.uniform3fv(u.uBack, norm([0.85, 0.45, -0.4])); gl.uniform3f(u.uAmb, 1, 1, 1);
  });
  const env = { vp: cam.vp, sun, eye: cam.eye, key, amb: [1, 1, 1] };
  H.solids.draw(env); H.aloft.flush(); H.solids.draw(env, true);
  gl.bindFramebuffer(gl.READ_FRAMEBUFFER, v.ms); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, v.fb);
  gl.blitFramebuffer(0, 0, v.W, v.H, 0, 0, v.W, v.H, gl.COLOR_BUFFER_BIT, gl.NEAREST);
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST);
  gl.useProgram(v.out.p);
  gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, v.tex); gl.uniform1i(v.out.u.uTex, 0);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
}

// The reveal drops and squashes its picture as it lands. The live tower
// rises by itself, so that motion is taken back out. Returns the scale of
// the canvas and the point the picture rests on.
function rest(g, pose) {
  const M = g.getTransform();
  if (!pose.room) return { k: Math.hypot(M.a, M.b), M: null };
  const k = (M.a + M.d) / 2;
  return { k, M: [k, 0, 0, k, M.e, M.f + (pose.drop || 0) * k], S: pose.room };
}

// Draws the live tower in place of the still. False while it cannot.
export function draw(g, atlas, kind, level, x, y, sc, pose, b) {
  if (failed) return false;
  const now = performance.now();
  let R = seen.get(g.canvas);
  try {
    if (!V) { loadModel(towerKey(TOWER_ART[kind].key, level)).catch(() => {}); V = make(atlas); }
    if (!R || R.kind !== kind || R.level !== level || V.show !== R.s) {
      R = { kind, level, s: begin(V, kind, level), last: now };
      seen.set(g.canvas, R);
    }
    const s = R.s, dt = clamp((now - R.last) / 1000, 0, 0.05);
    R.last = now;
    V.used = now; V.on = g.canvas;
    if (!s.t) { s.waited += dt; return false; }

    const bw = b.w * sc, bh = b.h * sc, cx = x + ((b.x0 + b.x1) / 2) * sc;
    const P = rest(g, pose);
    // fit the turning tower into the room the still was given
    const S = P.S || Math.max(bw, bh), room = P.S ? { w: S * 1.15, h: S * 1.08 } : { w: Math.max(bw, bh * 0.8), h: Math.max(bh, bw * 0.8) };
    const tall = s.top * Math.cos(PITCH) + s.rad * Math.sin(PITCH) * 1.6, wide = s.rad * 2;
    const fit = Math.min(room.h / tall, room.w / wide);
    const ground = P.S ? -S * 0.04 : y + b.y1 * sc - s.rad * Math.sin(PITCH) * 0.8 * fit;
    // room about it for shots and light
    const seenHalf = P.M ? Math.min(P.M[4], g.canvas.width - P.M[4]) / P.k : Infinity;
    const half = clamp(seenHalf, S * 0.75, S * 1.2), up = S * 1.7, down = S * 0.5;
    const res = Math.min(P.k, (V.low ? 512 : 800) / Math.max(half * 2, up + down));
    const W = Math.max(16, Math.round((half * 2 * res) / 8) * 8), Hh = Math.max(16, Math.round(((up + down) * res) / 8) * 8);
    size(V, W, Hh);
    const kx = W / (half * 2), ky = Hh / (up + down);
    if (!s.cam || s.cam.W !== W || s.cam.H !== Hh) { s.cam = Object.assign(camera(W, Hh, up * ky, fit * kx), { W, H: Hh }); s.reach = Math.min(S * 0.74, seenHalf * 0.78) / fit; }
    step(V, s, dt);
    render(V, s);
    g.save();
    if (P.M) { g.setTransform(...P.M); g.globalAlpha = 1; }
    if (s.fade < 1) {
      const sp = atlas.sprites[s.key], a = g.globalAlpha;
      g.globalAlpha = a * (1 - s.fade);
      g.drawImage(atlas.image, sp.x, sp.y, sp.w, sp.h, x + b.x0 * sc, y + b.y0 * sc, bw, bh);
      g.globalAlpha = a * s.fade;
    }
    g.drawImage(V.c, cx - half, ground - up, half * 2, up + down);
    g.restore();
    return true;
  } catch (err) {
    console.warn("reveal", err);
    failed = true; drop();
    return false;
  }
}
