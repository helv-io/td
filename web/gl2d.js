// WebGL2 helpers and a batcher for flat quads: marks laid on the ground,
// glows and smoke facing the camera, and the bars and numbers over the view.
// Colours are premultiplied, so alpha and additive quads share one batch:
// an additive quad writes zero alpha.

const VS = `#version 300 es
layout(location=0) in vec3 aPos;
layout(location=1) in vec2 aUv;
layout(location=2) in vec4 aCol;
layout(location=3) in vec4 aFx;
uniform mat4 uVP;
out vec2 vUv; out vec4 vCol; out vec4 vFx; flat out float vTint;
void main(){ vUv=aUv; vCol=aCol; vFx=aFx; vTint=aFx.z; gl_Position=uVP*vec4(aPos,1.0); }`;

// aFx: x = white flash, y = additive mix, z = status tint, w = silhouette mix.
// The tint packs a palette index in the integer part and strength in the rest.
export const TINT = { FROST: 0, BURN: 1, VENOM: 2, RAGE: 3, HOLY: 4, ASH: 5, ARCANE: 6, MEND: 7 };
export const tint = (i, k) => (k > 0 ? i + Math.min(k, 0.99) : 0);
export const TINT_RGB = [[0.45, 0.78, 1.0], [1.0, 0.5, 0.15], [0.5, 0.95, 0.2], [1.0, 0.25, 0.12], [1.0, 0.9, 0.55], [0.42, 0.4, 0.42], [0.75, 0.45, 1.0], [0.6, 1.0, 0.6]];
// The same tint as [r, g, b, strength].
export const tintOf = (t) => (t > 0 ? [...TINT_RGB[Math.floor(t)], t % 1] : null);

const FS = `#version 300 es
precision highp float;
uniform sampler2D uTex;
uniform vec3 uGrade;
in vec2 vUv; in vec4 vCol; in vec4 vFx; flat in float vTint;
out vec4 o;
const vec3 TINTS[8]=vec3[8](vec3(0.45,0.78,1.0),vec3(1.0,0.5,0.15),vec3(0.5,0.95,0.2),vec3(1.0,0.25,0.12),
  vec3(1.0,0.9,0.55),vec3(0.42,0.4,0.42),vec3(0.75,0.45,1.0),vec3(0.6,1.0,0.6));
void main(){
  vec4 t=texture(uTex,vUv);
  float a=t.a*vCol.a;
  if(a<0.004) discard;
  vec3 c=t.rgb*vCol.rgb;
  float l=dot(c,vec3(0.3,0.59,0.11));
  if(vTint>0.0) c=mix(c,TINTS[int(vTint)]*(0.4*t.a+l*0.9),fract(vTint));
  c=mix(c*uGrade,c,vFx.y);
  c=mix(c,vec3(1.0,0.93,0.8)*(t.a),vFx.x);
  c=mix(c,vCol.rgb*t.a,vFx.w);
  o=vec4(c*vCol.a,a*(1.0-vFx.y));
}`;

export function program(gl, vs, fs) {
  const make = (type, src) => {
    const s = gl.createShader(type);
    gl.shaderSource(s, src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  };
  const p = gl.createProgram();
  gl.attachShader(p, make(gl.VERTEX_SHADER, vs));
  gl.attachShader(p, make(gl.FRAGMENT_SHADER, fs));
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
  const u = {};
  const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
  for (let i = 0; i < n; i++) {
    const name = gl.getActiveUniform(p, i).name.replace(/\[0\]$/, "");
    u[name] = gl.getUniformLocation(p, name);
  }
  return { p, u };
}

export function texture(gl, src, { mip = true, repeat = false } = {}) {
  const t = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, t);
  if (src.raw) {
    // opaque pixels straight from memory
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, src.w, src.h, 0, gl.RGBA, gl.UNSIGNED_BYTE, src.raw);
  } else {
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src);
  }
  const wrap = repeat ? gl.REPEAT : gl.CLAMP_TO_EDGE;
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, wrap);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, wrap);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  if (mip) {
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
  } else gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  return t;
}

const STRIDE = 13;
const MAXQ = 16000;

export class Batch {
  constructor(gl) {
    this.gl = gl;
    this.prog = program(gl, VS, FS);
    this.data = new Float32Array(MAXQ * 4 * STRIDE);
    this.n = 0; this.tex = null; this.calls = 0;
    this.grade = [1, 1, 1];
    this.vp = new Float32Array(16); this.depth = false;
    this.vao = gl.createVertexArray();
    gl.bindVertexArray(this.vao);
    this.vbo = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.vbo);
    gl.bufferData(gl.ARRAY_BUFFER, this.data.byteLength, gl.DYNAMIC_DRAW);
    let off = 0;
    [3, 2, 4, 4].forEach((s, i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, s, gl.FLOAT, false, STRIDE * 4, off * 4); off += s; });
    const idx = new Uint16Array(MAXQ * 6);
    for (let i = 0; i < MAXQ; i++) idx.set([i * 4, i * 4 + 1, i * 4 + 2, i * 4, i * 4 + 2, i * 4 + 3], i * 6);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, idx, gl.STATIC_DRAW);
    gl.bindVertexArray(null);
  }

  begin() { this.calls = 0; this.n = 0; }
  // Quads from here on are placed by `vp`, hidden behind the scene if `depth`.
  space(vp, depth) { this.flush(); this.vp = vp; this.depth = depth; }
  // css pixels, y down
  screen(w, h) { this.space(new Float32Array([2 / w, 0, 0, 0, 0, -2 / h, 0, 0, 0, 0, 1, 0, -1, 1, 0, 1]), false); }
  use(tex) { if (tex !== this.tex) { this.flush(); this.tex = tex; } }

  vert(o, x, y, z, u, v, s) {
    const d = this.data;
    d[o] = x; d[o + 1] = y; d[o + 2] = z; d[o + 3] = u; d[o + 4] = v;
    d[o + 5] = s.r; d[o + 6] = s.g; d[o + 7] = s.b; d[o + 8] = s.a;
    d[o + 9] = s.flash; d[o + 10] = s.add; d[o + 11] = s.frost; d[o + 12] = s.sil;
  }
  // corners: top-left, top-right, bottom-right, bottom-left
  quad(x0, y0, x1, y1, x2, y2, x3, y3, u0, v0, u1, v1, s) {
    if (this.n >= MAXQ) this.flush();
    const o = this.n++ * 4 * STRIDE;
    this.vert(o, x0, y0, 0, u0, v0, s); this.vert(o + STRIDE, x1, y1, 0, u1, v0, s);
    this.vert(o + STRIDE * 2, x2, y2, 0, u1, v1, s); this.vert(o + STRIDE * 3, x3, y3, 0, u0, v1, s);
  }
  quad3(a, b, c, d, u0, v0, u1, v1, s) {
    if (this.n >= MAXQ) this.flush();
    const o = this.n++ * 4 * STRIDE;
    this.vert(o, a[0], a[1], a[2], u0, v0, s); this.vert(o + STRIDE, b[0], b[1], b[2], u1, v0, s);
    this.vert(o + STRIDE * 2, c[0], c[1], c[2], u1, v1, s); this.vert(o + STRIDE * 3, d[0], d[1], d[2], u0, v1, s);
  }
  // A quad about centre p spanning half axes r and u (u points to the top).
  span(px, py, pz, rx, ry, rz, ux, uy, uz, sp, s) {
    if (this.n >= MAXQ) this.flush();
    const o = this.n++ * 4 * STRIDE;
    this.vert(o, px - rx + ux, py - ry + uy, pz - rz + uz, sp.u0, sp.v0, s);
    this.vert(o + STRIDE, px + rx + ux, py + ry + uy, pz + rz + uz, sp.u1, sp.v0, s);
    this.vert(o + STRIDE * 2, px + rx - ux, py + ry - uy, pz + rz - uz, sp.u1, sp.v1, s);
    this.vert(o + STRIDE * 3, px - rx - ux, py - ry - uy, pz - rz - uz, sp.u0, sp.v1, s);
  }

  flush() {
    if (!this.n) return;
    const gl = this.gl, u = this.prog.u;
    gl.useProgram(this.prog.p);
    gl.uniformMatrix4fv(u.uVP, false, this.vp);
    gl.uniform3f(u.uGrade, this.grade[0], this.grade[1], this.grade[2]);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.tex); gl.uniform1i(u.uTex, 0);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    if (this.depth) { gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); } else gl.disable(gl.DEPTH_TEST);
    gl.depthMask(false); gl.disable(gl.CULL_FACE);
    gl.bindVertexArray(this.vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.vbo);
    gl.bufferSubData(gl.ARRAY_BUFFER, 0, this.data, 0, this.n * 4 * STRIDE);
    gl.drawElements(gl.TRIANGLES, this.n * 6, gl.UNSIGNED_SHORT, 0);
    gl.bindVertexArray(null);
    gl.depthMask(true); gl.disable(gl.DEPTH_TEST);
    this.n = 0; this.calls++;
  }
}
