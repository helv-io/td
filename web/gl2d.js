// Minimal WebGL2 sprite batcher for the painted battlefield.
// Colours are premultiplied, so alpha and additive quads share one batch:
// an additive quad writes zero alpha.

const SPRITE_VS = `#version 300 es
layout(location=0) in vec2 aPos;
layout(location=1) in vec2 aUv;
layout(location=2) in vec4 aCol;
layout(location=3) in vec4 aFx;
uniform vec2 uView;
out vec2 vUv; out vec4 vCol; out vec4 vFx; flat out float vTint; flat out float vAlt;
void main(){
  // u shifted by 2 samples the sheet of 3D creatures
  vAlt=step(1.5,aUv.x);
  vUv=vec2(aUv.x-2.0*vAlt,aUv.y); vCol=aCol; vFx=aFx; vTint=aFx.z;
  vec2 p=aPos/uView*2.0-1.0;
  gl_Position=vec4(p.x,-p.y,0.0,1.0);
}`;

// aFx: x = white flash, y = additive mix, z = status tint, w = silhouette mix.
// The tint packs a palette index in the integer part and strength in the rest.
export const TINT = { FROST: 0, BURN: 1, VENOM: 2, RAGE: 3, HOLY: 4, ASH: 5, ARCANE: 6, MEND: 7 };
export const tint = (i, k) => (k > 0 ? i + Math.min(k, 0.99) : 0);
const SPRITE_FS = `#version 300 es
precision highp float;
uniform sampler2D uTex, uAlt;
uniform vec3 uGrade;
uniform float uRim;
in vec2 vUv; in vec4 vCol; in vec4 vFx; flat in float vTint; flat in float vAlt;
out vec4 o;
const vec3 TINTS[8]=vec3[8](vec3(0.45,0.78,1.0),vec3(1.0,0.5,0.15),vec3(0.5,0.95,0.2),vec3(1.0,0.25,0.12),
  vec3(1.0,0.9,0.55),vec3(0.42,0.4,0.42),vec3(0.75,0.45,1.0),vec3(0.6,1.0,0.6));
void main(){
  vec4 t;
  vec2 gx=dFdx(vUv), gy=dFdy(vUv);
  if(vAlt>0.5){
    t=textureLod(uAlt,vUv,0.0);
    if(t.a<0.98 && vFx.w<0.5){
      // a dark warm rim, as the painted sprites have
      vec2 e=vec2(uRim);
      float r=max(max(textureLod(uAlt,vUv+vec2(e.x,0.0),0.0).a,textureLod(uAlt,vUv-vec2(e.x,0.0),0.0).a),
                  max(textureLod(uAlt,vUv+vec2(0.0,e.y),0.0).a,textureLod(uAlt,vUv-vec2(0.0,e.y),0.0).a));
      r*=0.7*(1.0-t.a);
      t+=vec4(vec3(0.13,0.08,0.06)*r,r);
    }
  } else t=textureGrad(uTex,vUv,gx,gy);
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
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src);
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

const STRIDE = 12;
const MAXQ = 8192;

export class Batch {
  constructor(gl) {
    this.gl = gl;
    this.prog = program(gl, SPRITE_VS, SPRITE_FS);
    this.data = new Float32Array(MAXQ * 4 * STRIDE);
    this.n = 0;
    this.tex = null;
    this.calls = 0;
    this.grade = [1, 1, 1];
    this.view = [1, 1];
    this.alt = null; this.rim = 0;
    this.vao = gl.createVertexArray();
    gl.bindVertexArray(this.vao);
    this.vbo = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.vbo);
    gl.bufferData(gl.ARRAY_BUFFER, this.data.byteLength, gl.DYNAMIC_DRAW);
    const sizes = [2, 2, 4, 4];
    let off = 0;
    sizes.forEach((s, i) => {
      gl.enableVertexAttribArray(i);
      gl.vertexAttribPointer(i, s, gl.FLOAT, false, STRIDE * 4, off * 4);
      off += s;
    });
    const idx = new Uint16Array(MAXQ * 6);
    for (let i = 0; i < MAXQ; i++) idx.set([i * 4, i * 4 + 1, i * 4 + 2, i * 4, i * 4 + 2, i * 4 + 3], i * 6);
    const ibo = gl.createBuffer();
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ibo);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, idx, gl.STATIC_DRAW);
    gl.bindVertexArray(null);
  }

  begin(w, h) {
    this.view[0] = w; this.view[1] = h;
    this.calls = 0;
    this.n = 0;
  }

  use(tex) {
    if (tex !== this.tex) { this.flush(); this.tex = tex; }
  }

  vert(o, x, y, u, v, s) {
    const d = this.data;
    d[o] = x; d[o + 1] = y; d[o + 2] = u; d[o + 3] = v;
    d[o + 4] = s.r; d[o + 5] = s.g; d[o + 6] = s.b; d[o + 7] = s.a;
    d[o + 8] = s.flash; d[o + 9] = s.add; d[o + 10] = s.frost; d[o + 11] = s.sil;
  }

  // corners: top-left, top-right, bottom-right, bottom-left
  quad(x0, y0, x1, y1, x2, y2, x3, y3, u0, v0, u1, v1, s) {
    if (this.n >= MAXQ) this.flush();
    const o = this.n++ * 4 * STRIDE;
    this.vert(o, x0, y0, u0, v0, s);
    this.vert(o + STRIDE, x1, y1, u1, v0, s);
    this.vert(o + STRIDE * 2, x2, y2, u1, v1, s);
    this.vert(o + STRIDE * 3, x3, y3, u0, v1, s);
  }

  flush() {
    if (!this.n) return;
    const gl = this.gl;
    gl.useProgram(this.prog.p);
    gl.uniform2f(this.prog.u.uView, this.view[0], this.view[1]);
    gl.uniform3f(this.prog.u.uGrade, this.grade[0], this.grade[1], this.grade[2]);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, this.tex);
    gl.uniform1i(this.prog.u.uTex, 0);
    gl.activeTexture(gl.TEXTURE1);
    gl.bindTexture(gl.TEXTURE_2D, this.alt || this.tex);
    gl.uniform1i(this.prog.u.uAlt, 1);
    gl.uniform1f(this.prog.u.uRim, this.rim);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindVertexArray(this.vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.vbo);
    gl.bufferSubData(gl.ARRAY_BUFFER, 0, this.data, 0, this.n * 4 * STRIDE);
    gl.drawElements(gl.TRIANGLES, this.n * 6, gl.UNSIGNED_SHORT, 0);
    gl.bindVertexArray(null);
    this.n = 0;
    this.calls++;
  }
}
