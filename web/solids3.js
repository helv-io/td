// Small solid things in flight: arrows, bolts, boulders, flasks, shards,
// coins, debris and the meteor, along with the shells that carry light
// (shield domes, pillars, shockwaves, fireballs). Each shape is built here
// once and drawn instanced, in the battlefield and on the diorama alike.
import { compile } from "./foes3.js";

const TAU = Math.PI * 2;
const norm = (v) => { const l = Math.hypot(v[0], v[1], v[2]) || 1; return [v[0] / l, v[1] / l, v[2] / l]; };
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const hex = (h) => [((h >> 16) & 255) / 255, ((h >> 8) & 255) / 255, (h & 255) / 255];
function rng(s) { return () => ((s = (s * 16807) % 2147483647) / 2147483647); }

// Collects triangles: position, normal, colour, glow.
class Build {
  constructor() { this.v = []; }
  vert(p, n, c, g) { this.v.push(p[0], p[1], p[2], n[0], n[1], n[2], c[0], c[1], c[2], g); }
  tri(a, b, c, col, g = 0, out = null) {
    let n = norm(cross(sub(b, a), sub(c, a)));
    if (out) { const m = [(a[0] + b[0] + c[0]) / 3 - out[0], (a[1] + b[1] + c[1]) / 3 - out[1], (a[2] + b[2] + c[2]) / 3 - out[2]]; if (n[0] * m[0] + n[1] * m[1] + n[2] * m[2] < 0) { [b, c] = [c, b]; n = n.map((x) => -x); } }
    this.vert(a, n, col, g); this.vert(b, n, col, g); this.vert(c, n, col, g);
    return this;
  }
  quad(a, b, c, d, col, g, out) { return this.tri(a, b, c, col, g, out).tri(a, c, d, col, g, out); }
  // profile [[r, z], ...] turned about +z
  lathe(prof, seg, col, g = 0, smooth = true, jit = null) {
    const P = (i, j) => { const a = (j / seg) * TAU, [r, z] = prof[i], k = jit ? jit(i, j % seg) : 1; return [Math.cos(a) * r * k, Math.sin(a) * r * k, z]; };
    for (let i = 0; i < prof.length - 1; i++) {
      const c = typeof col === "function" ? col(i) : col, gl = typeof g === "function" ? g(i) : g;
      const dr = prof[i + 1][0] - prof[i][0], dz = prof[i + 1][1] - prof[i][1];
      const N = (j) => { const a = (j / seg) * TAU; return norm([Math.cos(a) * dz, Math.sin(a) * dz, -dr]); };
      for (let j = 0; j < seg; j++) {
        const a = P(i, j), b = P(i, j + 1), cc = P(i + 1, j + 1), d = P(i + 1, j);
        if (smooth) { this.vert(a, N(j), c, gl); this.vert(b, N(j + 1), c, gl); this.vert(cc, N(j + 1), c, gl); this.vert(a, N(j), c, gl); this.vert(cc, N(j + 1), c, gl); this.vert(d, N(j), c, gl); }
        else { const mid = [0, 0, (prof[i][1] + prof[i + 1][1]) / 2]; if (prof[i][0] > 0) this.tri(a, b, cc, c, gl, mid); if (prof[i + 1][0] > 0) this.tri(a, cc, d, c, gl, mid); }
      }
    }
    return this;
  }
  box(c, h, col, g = 0) {
    const P = (x, y, z) => [c[0] + x * h[0], c[1] + y * h[1], c[2] + z * h[2]];
    for (const [a, b, d, e] of [[[1, -1, -1], [1, 1, -1], [1, 1, 1], [1, -1, 1]], [[-1, -1, -1], [-1, 1, -1], [-1, 1, 1], [-1, -1, 1]], [[-1, 1, -1], [1, 1, -1], [1, 1, 1], [-1, 1, 1]],
      [[-1, -1, -1], [1, -1, -1], [1, -1, 1], [-1, -1, 1]], [[-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], [[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1]]]) this.quad(P(...a), P(...b), P(...d), P(...e), col, g, c);
    return this;
  }
  // an icosphere, lumpy by `rough`
  ball(r, div, col, { rough = 0, seed = 3, g = 0, smooth = false, s = [1, 1, 1], c = [0, 0, 0], half = false } = {}) {
    const t = (1 + Math.sqrt(5)) / 2;
    let V = [[-1, t, 0], [1, t, 0], [-1, -t, 0], [1, -t, 0], [0, -1, t], [0, 1, t], [0, -1, -t], [0, 1, -t], [t, 0, -1], [t, 0, 1], [-t, 0, -1], [-t, 0, 1]].map(norm);
    let F = [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]];
    for (let d = 0; d < div; d++) {
      const mid = new Map(), M = (a, b) => { const k = a < b ? a * 9999 + b : b * 9999 + a; if (!mid.has(k)) { mid.set(k, V.length); V.push(norm([0, 1, 2].map((i) => V[a][i] + V[b][i]))); } return mid.get(k); };
      F = F.flatMap(([a, b, e]) => { const x = M(a, b), y = M(b, e), z = M(e, a); return [[a, x, z], [b, y, x], [e, z, y], [x, y, z]]; });
    }
    const R = rng(seed), K = V.map(() => 1 + (R() - 0.5) * 2 * rough);
    const P = (i) => [0, 1, 2].map((k) => c[k] + V[i][k] * r * K[i] * s[k]);
    F.forEach((f, i) => {
      if (half && f.every((q) => V[q][1] < -0.01)) return;
      const cc = typeof col === "function" ? col(R(), i) : col;
      if (smooth) for (const q of f) this.vert(P(q), V[q], cc, g);
      else this.tri(P(f[0]), P(f[1]), P(f[2]), cc, g, c);
    });
    return this;
  }
  // turns what was built about z to stand along y
  upright() {
    for (let i = 0; i < this.v.length; i += 10) for (const o of [0, 3]) { const y = this.v[i + o + 1], z = this.v[i + o + 2]; this.v[i + o + 1] = z; this.v[i + o + 2] = -y; }
    return this;
  }
  fins(n, z0, z1, r0, r1, col, g = 0) {
    for (let i = 0; i < n; i++) {
      const a = (i / n) * TAU + 0.5, c = Math.cos(a), s = Math.sin(a), P = (r, z) => [c * r, s * r, z];
      this.quad(P(r0, z0), P(r1, z0 - (z1 - z0) * 0.15), P(r1 * 0.8, z0 + (z1 - z0) * 0.6), P(r0, z1), col, g);
    }
    return this;
  }
}

const WOOD = hex(0x9a6a3a), DARKWOOD = hex(0x5e3c20), STEEL = hex(0xc8ccd4), IRON = hex(0x3c3e48), WHITE = [1, 1, 1];
const vary = (c, k = 0.18) => (r) => c.map((v) => v * (1 - k + r * 2 * k));

// Shapes are one unit long (along +z, the way they fly) or one unit across.
const SHAPES = {
  arrow: () => new Build().lathe([[0.022, -0.5], [0.022, 0.32]], 4, hex(0xc89a60)).lathe([[0, 0.28], [0.075, 0.3], [0, 0.52]], 4, STEEL, 0.15, false).fins(3, -0.5, -0.26, 0.02, 0.1, hex(0xf4ecd8), 0.1),
  bolt: () => new Build().lathe([[0, -0.5], [0.04, -0.5], [0.04, 0.25]], 5, WOOD).lathe([[0, 0.2], [0.11, 0.26], [0, 0.55]], 4, STEEL, 0.2, false).fins(4, -0.5, -0.28, 0.03, 0.13, hex(0xb83a2a)),
  lance: () => new Build().lathe([[0, -0.5], [0.04, -0.5], [0.045, 0.2]], 5, hex(0x4a3a30)).lathe([[0, 0.15], [0.13, 0.2], [0.07, 0.3], [0, 0.6]], 4, hex(0xf0c050), 0.4, false).fins(4, -0.5, -0.22, 0.03, 0.16, hex(0x8a1c14)),
  rock: () => new Build().ball(0.5, 1, vary(hex(0x8c8478)), { rough: 0.2, seed: 7, s: [1, 0.9, 1.05] }),
  chip: () => new Build().ball(0.5, 0, vary(hex(0x8a8074), 0.25), { rough: 0.35, seed: 11, s: [1, 0.75, 0.9] }),
  bomb: () => new Build().ball(0.5, 1, hex(0x2e2c34), { smooth: true }).lathe([[0.52, -0.08], [0.52, 0.08]], 10, hex(0xff7a20), 1).lathe([[0.14, 0.42], [0.12, 0.6], [0, 0.6]], 6, IRON),
  flask: () => new Build().lathe([[0, -0.5], [0.3, -0.42], [0.42, -0.15], [0.32, 0.1], [0.13, 0.25], [0.13, 0.4]], 8, WHITE, 0.75).lathe([[0.15, 0.38], [0.15, 0.52], [0, 0.52]], 6, WOOD).upright(),
  pot: () => new Build().lathe([[0, -0.45], [0.28, -0.42], [0.45, -0.1], [0.36, 0.22], [0.2, 0.32], [0.26, 0.42], [0, 0.4]], 8, (i) => (i === 2 ? hex(0xffa030) : hex(0xa85a30)), (i) => (i === 2 || i === 5 ? 1 : 0)).upright(),
  shard: () => new Build().lathe([[0, -0.5], [0.16, -0.1], [0.13, 0.15], [0, 0.5]], 5, WHITE, 0.55, false),
  gem: () => new Build().lathe([[0, -0.5], [0.4, 0], [0, 0.5]], 4, WHITE, 0.8, false),
  orb: () => new Build().ball(0.5, 1, WHITE, { smooth: true, g: 1 }),
  spike: () => {
    const b = new Build(), R = rng(5);
    const one = (x, z, r, h, lx, lz) => {
      const o = b.v.length;
      b.lathe([[r, 0], [r * 0.8, h * 0.6], [0, h]], 5, (i) => (i ? hex(0xc8ecff) : hex(0x6cb4f0)), 0.35, false);
      for (let i = o; i < b.v.length; i += 10) {
        const px = b.v[i], py = b.v[i + 2], pz = -b.v[i + 1], nx = b.v[i + 3], ny = b.v[i + 5], nz = -b.v[i + 4];
        b.v[i] = x + px + lx * py; b.v[i + 1] = py; b.v[i + 2] = z + pz + lz * py; b.v[i + 3] = nx; b.v[i + 4] = ny; b.v[i + 5] = nz;
      }
    };
    one(0, 0, 0.2, 1, 0.05, 0);
    for (let i = 0; i < 4; i++) { const a = i * 1.7 + R(); one(Math.cos(a) * 0.2, Math.sin(a) * 0.2, 0.13, 0.45 + R() * 0.25, Math.cos(a) * 0.5, Math.sin(a) * 0.5); }
    return b;
  },
  crag: () => {
    const b = SHAPES.spike();
    for (let i = 0; i < b.v.length; i += 10) { const l = b.v[i + 6]; b.v[i + 6] = l * 0.75; b.v[i + 7] = l * 0.66; b.v[i + 8] = l * 0.56; b.v[i + 9] = 0; }
    return b;
  },
  plank: () => new Build().box([0, 0, 0], [0.12, 0.04, 0.5], WOOD).box([0, 0.045, 0.3], [0.13, 0.01, 0.04], DARKWOOD),
  bone: () => new Build().lathe([[0.07, -0.4], [0.07, 0.4]], 4, hex(0xe8dcc0)).ball(0.14, 0, hex(0xe8dcc0), { c: [0, 0, 0.42] }).ball(0.14, 0, hex(0xe8dcc0), { c: [0, 0, -0.42] }),
  coin: () => new Build().lathe([[0, -0.08], [0.5, -0.08], [0.5, 0.08], [0, 0.08]], 8, (i) => (i === 1 ? hex(0xc88a1c) : hex(0xffd24a)), 0.45, false),
  block: () => new Build().box([0, 0, 0], [0.5, 0.3, 0.32], hex(0x9a9288)),
  leaf: () => new Build().quad([0, 0, -0.5], [0.28, 0.06, 0], [0, 0, 0.5], [-0.28, 0.06, 0], WHITE, 0.2),
  meteor: () => new Build().ball(0.5, 2, vary(hex(0x4a3430), 0.3), { rough: 0.16, seed: 21 }),
  ember: () => new Build().ball(0.5, 1, vary(hex(0x4a3830), 0.3), { rough: 0.28, seed: 4, s: [1, 0.8, 0.9] }),
  // a bird: body and two wings, flapped by the shader
  bird: () => {
    const b = new Build(), c = hex(0x3a3038);
    b.lathe([[0, -0.3], [0.07, 0], [0, 0.3]], 4, c, 0, false);
    for (const s of [-1, 1]) { b.tri([0, 0, 0.12], [s * 0.5, 0, -0.05], [0, 0, -0.12], c); b.tri([s * 0.5, 0, -0.05], [s * 0.25, 0, 0.14], [0, 0, 0.12], c); }
    return b;
  },
  star: () => {
    const b = new Build(), c = hex(0xffcc40), P = (i) => { const a = (i / 10) * TAU, r = i % 2 ? 0.22 : 0.5; return [Math.sin(a) * r, Math.cos(a) * r, 0]; };
    for (let i = 0; i < 10; i++) { b.tri(P(i), P(i + 1), [0, 0, 0.14], c, 0.6, [0, 0, 0]); b.tri(P(i), P(i + 1), [0, 0, -0.14], c, 0.6, [0, 0, 0]); }
    return b;
  },
  // a chevron lying flat, pointing along +z
  chev: () => {
    const b = new Build();
    for (const s of [-1, 1]) {
      const a = [0, 0.12, 0.6], t = [s * 0.75, 0.12, -0.4], u = [s * 0.75, 0.12, -0.75], v = [0, 0.12, 0.2], dn = (p) => [p[0], 0, p[2]];
      b.quad(a, t, u, v, WHITE, 0.7, [s * 0.3, -1, 0]);
      b.quad(dn(a), dn(t), t, a, [0.6, 0.6, 0.6], 0.5, [s * 0.3, 0.06, -0.1]);
      b.quad(dn(v), dn(u), u, v, [0.6, 0.6, 0.6], 0.5, [s * 0.3, 0.06, 0.2]);
    }
    return b;
  },
  // the heaped rim of a crater, one unit in radius
  crater: () => {
    // clods of earth heaped about the rim
    const R = rng(9), b = new Build();
    for (let i = 0; i < 26; i++) {
      const a = (i / 26) * TAU + R() * 0.2, r = 0.95 + R() * 0.25, s = 0.07 + R() * 0.1;
      b.ball(s, 1, vary(hex(0x5a4636), 0.18), { rough: 0.25, seed: 3 + i, s: [1.3, 0.6, 1.2], c: [Math.cos(a) * r, 0.0, Math.sin(a) * r] });
    }
    return b;
  },
  // shells for light
  flame: () => new Build().lathe([[0.55, 0], [1, 0.18], [0.85, 0.42], [0.45, 0.7], [0, 1]], 8, WHITE).upright(),
  beam: () => new Build().lathe([[1, 0], [1, 0.5], [1, 1]], 10, WHITE),
  torus: () => {
    const b = new Build(), N = 32, M = 6, P = (i, j) => { const a = (i / N) * TAU, c = (j / M) * TAU, n = [Math.cos(a) * Math.cos(c), Math.sin(c), Math.sin(a) * Math.cos(c)]; return [[Math.cos(a) + n[0] * 0.035, n[1] * 0.035, Math.sin(a) + n[2] * 0.035], n]; };
    for (let i = 0; i < N; i++) for (let j = 0; j < M; j++) for (const [x, y] of [[i, j], [i + 1, j], [i + 1, j + 1], [i, j], [i + 1, j + 1], [i, j + 1]]) { const [p, n] = P(x, y); b.vert(p, n, WHITE, 0); }
    return b;
  },
  tail: () => new Build().lathe([[1, 0], [0.8, 0.3], [0.4, 0.7], [0, 1]], 10, WHITE),
  dome: () => new Build().ball(1, 2, WHITE, { smooth: true, half: true }),
  sphere: () => new Build().ball(1, 2, WHITE, { smooth: true }),
  pillar: () => new Build().lathe([[1, 0], [0.9, 0.5], [0.75, 1]], 16, WHITE).upright(),
  hoop: () => new Build().lathe([[1, 0], [0.97, 0.5], [0.9, 1]], 40, WHITE).upright(),
  cone: () => new Build().lathe([[0.08, 0], [0.5, 0.4], [1, 1]], 12, WHITE),
  // a crescent swept about y, for sword strokes
  arc: () => {
    const b = new Build(), N = 12;
    const P = (i, k) => { const u = i / N, a = (u - 0.5) * 2.4, w = Math.sin(u * Math.PI) * 0.35 * k; return [Math.sin(a) * (1 - w), 0, Math.cos(a) * (1 - w)]; };
    for (let i = 0; i < N; i++) {
      const q = [[i, 0], [i + 1, 0], [i + 1, 1], [i, 0], [i + 1, 1], [i, 1]];
      for (const [j, k] of q) b.vert(P(j, k), [0, 1, 0], [j / N, k, 0], 0);
    }
    return b;
  },
};
// how each light shell is shaded
const SHELL = { dome: 1, sphere: 2, pillar: 3, hoop: 4, cone: 5, arc: 6, flame: 7, beam: 8, torus: 9, tail: 11 };

const VS = `#version 300 es
layout(location=0) in vec3 aPos; layout(location=1) in vec3 aNrm; layout(location=2) in vec4 aCol;
layout(location=3) in vec4 iX; layout(location=4) in vec4 iY; layout(location=5) in vec4 iZ;
layout(location=6) in vec4 iCol; layout(location=7) in vec4 iFx; // glow, mode, seed, time
uniform mat4 uVP;
out vec3 vW; out vec3 vN; out vec3 vL; out vec4 vC; out vec4 vI; flat out vec4 vFx;
void main(){
  vec3 p=aPos;
  if(iFx.y>9.5 && iFx.y<10.5) p.y+=abs(p.x)*sin(iFx.w)*0.9;
  if(iFx.y>6.5 && iFx.y<7.5){ float k=p.y*p.y, t=iFx.w*9.0+iFx.z*20.0; p.x+=sin(t+p.y*4.0)*0.45*k; p.z+=cos(t*0.8+p.y*3.0)*0.4*k; p.xz*=1.0+0.15*sin(t*1.7+p.y*7.0); }
  if(iFx.y>1.5 && iFx.y<2.5){ // a fireball billows
    float t=iFx.w*2.0+iFx.z*13.0;
    p*=1.0+0.12*sin(p.x*3.0+t)+0.1*sin(p.y*4.0-t*1.3+p.z*2.5)+0.06*sin(p.z*6.0+p.x*4.0+t*1.7);
  }
  vec4 q=vec4(p,1.0);
  vW=vec3(dot(iX,q),dot(iY,q),dot(iZ,q));
  vN=vec3(dot(iX.xyz,aNrm),dot(iY.xyz,aNrm),dot(iZ.xyz,aNrm));
  vL=aPos; vC=aCol; vI=iCol; vFx=iFx;
  gl_Position=uVP*vec4(vW,1.0);
}`;
const FS = `#version 300 es
precision highp float;
uniform vec3 uSun, uEye, uKey, uAmb;
in vec3 vW; in vec3 vN; in vec3 vL; in vec4 vC; in vec4 vI; flat in vec4 vFx;
out vec4 o;
float h3(vec3 p){ p=fract(p*0.3183099+0.1); p*=17.0; return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); }
float vn(vec3 x){ vec3 i=floor(x), f=fract(x); f=f*f*(3.0-2.0*f);
  return mix(mix(mix(h3(i),h3(i+vec3(1,0,0)),f.x),mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),
             mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x),mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y),f.z); }
void main(){
  vec3 n=normalize(vN), V=normalize(uEye-vW);
  float mode=vFx.y;
  if(mode>0.5 && (mode<9.5 || mode>10.5)){
    float f=abs(dot(n,V)), a=0.0; vec3 c=vI.rgb; float t=vFx.w;
    if(mode<1.5){ // shield: bright at the rim, with drifting bands
      float band=0.5+0.5*sin(vL.y*14.0-t*3.0+vn(vL*4.0+t*0.5)*4.0);
      a=pow(1.0-f,2.2)*1.1+0.06+band*0.08*f;
    } else if(mode<2.5){ // fireball: billowing, eaten away as it ages
      if(dot(n,V)<0.0) discard;
      vec3 q=vL*2.0+vFx.z*7.0+vec3(0.0,-t*1.6,0.0);
      float k=vn(q)*0.65+vn(q*2.4)*0.35;
      float heat=clamp(f*0.75+0.25+(k-0.5)*1.5-vFx.x*1.15,0.0,1.0);
      vec3 soot=mix(vec3(0.2,0.15,0.14),c*vec3(0.5,0.2,0.12),0.4);
      c=mix(soot,c*vec3(0.95,0.42,0.2),smoothstep(0.08,0.32,heat));
      c=mix(c,vI.rgb,smoothstep(0.3,0.55,heat)); c=mix(c,vec3(1.0,0.94,0.74),smoothstep(0.66,0.95,heat));
      // the body holds together longer than its heat, cooling into smoke
      a=smoothstep(0.0,0.3,heat+0.3-vFx.x*0.45+(k-0.5)*0.7)*smoothstep(0.0,0.55,f+(k-0.5)*0.6);
      a*=mix(0.75,1.0,smoothstep(0.1,0.4,heat));
      o=vec4(c*a*vI.a*(1.0+0.25*smoothstep(0.5,1.0,heat)),a*vI.a*0.8); return;
    } else if(mode<3.5){ // pillar
      float s=vn(vec3(vL.x*5.0,vL.y*2.0-t*2.5,vL.z*5.0)+vFx.z);
      a=f*f*(1.0-vL.y)*(0.45+s*0.8)*smoothstep(0.0,0.08,vL.y);
    } else if(mode<4.5){ // shockwave wall
      float s=vn(vec3(vL.x*9.0,vL.y*2.0,vL.z*9.0)+vFx.z);
      a=(1.0-vL.y)*(1.0-vL.y)*(0.5+s)*(0.35+0.65*(1.0-f));
    } else if(mode<5.5){ // jet
      vec3 q=vec3(vL.xy*3.0,vL.z*4.0-t*7.0)+vFx.z;
      float k=vn(q)*0.65+vn(q*2.1)*0.35;
      float heat=clamp((1.0-vL.z)*0.8+f*0.45+(k-0.5)*1.3,0.0,1.0);
      c=mix(c*vec3(0.8,0.3,0.15),c,smoothstep(0.2,0.6,heat)); c=mix(c,vec3(1.0,0.95,0.75),smoothstep(0.65,1.0,heat));
      a=f*f*smoothstep(1.0,0.5,vL.z)*smoothstep(0.15,0.55,heat);
    } else if(mode>6.5){
      if(mode<7.5){ // flame
        float k=vn(vec3(vL.x*2.5,vL.y*3.0-t*5.0,vL.z*2.5)+vFx.z*9.0);
        float heat=clamp(f*1.1-vL.y*0.9+(k-0.5)*0.8+0.15,0.0,1.0);
        c=mix(c*vec3(0.9,0.4,0.25),c,smoothstep(0.15,0.5,heat)); c=mix(c,vec3(1.0,0.95,0.75),smoothstep(0.6,0.95,heat));
        a=smoothstep(0.08,0.5,heat)*smoothstep(0.0,0.12,vL.y);
        o=vec4(c*a*vI.a,a*vI.a*0.4); return;
      } else if(mode<8.5){ // beam
        float k=vn(vec3(vL.xy*2.0,vL.z*vFx.x*0.05-t*14.0)+vFx.z);
        a=f*f*(0.55+k*0.8)*smoothstep(0.0,0.04,vL.z);
        c=mix(c,vec3(1.0),smoothstep(0.75,1.0,f)*0.8);
      } else if(mode<9.5){ // ring
        a=f*f*0.75; c=mix(c,vec3(1.0),f*f*0.25);
      } else { // tail of fire behind a falling body
        vec3 q=vec3(vL.xy*2.5,vL.z*5.0-t*6.0)+vFx.z;
        float k=vn(q)*0.65+vn(q*2.2)*0.35;
        float heat=clamp((1.0-vL.z)*1.1+f*0.4+(k-0.5)*1.1-0.1,0.0,1.0);
        c=mix(c*vec3(0.75,0.25,0.12),c,smoothstep(0.15,0.55,heat)); c=mix(c,vec3(1.0,0.93,0.7),smoothstep(0.65,1.0,heat));
        a=smoothstep(0.05,0.5,heat)*smoothstep(0.0,0.6,f)*smoothstep(0.0,0.06,vL.z);
        o=vec4(c*a*vI.a,a*vI.a*0.55); return;
      }
    } else { // stroke
      float u=vC.r, k=vC.g, head=t*1.6;
      a=smoothstep(head-0.7,head,u)*step(u,head)*(1.0-k)*(1.0-k)*1.6;
      c=mix(c,vec3(1.0),(1.0-k)*0.5);
    }
    o=vec4(c*a*vI.a,0.0); return;
  }
  if(!gl_FrontFacing) n=-n;
  vec3 base=vC.rgb*vI.rgb;
  float d=clamp((dot(n,uSun)+0.3)/1.3,0.0,1.0);
  vec3 amb=mix(vec3(0.46,0.36,0.34),vec3(0.55,0.58,0.76),n.y*0.5+0.5);
  vec3 col=mix(base*amb,base*uKey*1.12+base*amb*0.25,smoothstep(0.2,0.8,d));
  col+=pow(max(dot(n,normalize(uSun+V)),0.0),24.0)*0.25;
  col*=uAmb;
  float g=max(vC.a,vFx.x);
  if(vFx.z>0.5){ // burning rock: veins of fire glow with vFx.x
    vec3 q=vL*5.0+vFx.w;
    float vein=1.0-abs(vn(q)*2.0-1.0);
    vein=max(vein,(1.0-abs(vn(q*2.1+3.0)*2.0-1.0))*0.93);
    float hot=smoothstep(0.9-vFx.x*0.3,0.98-vFx.x*0.12,vein);
    float rim=pow(1.0-clamp(dot(n,V),0.0,1.0),2.0);
    g=clamp(hot*min(1.0,vFx.x*1.6)+rim*vFx.x*0.6+vFx.x*0.12,0.0,1.0);
    vec3 fire=mix(vec3(1.0,0.28,0.05),vec3(1.0,0.8,0.4),smoothstep(0.88,1.0,vein)*vFx.x);
    col=mix(col,fire,g);
  } else col=mix(col,min(base*1.25+0.08,vec3(1.2)),g);
  o=vec4(col*vI.a,vI.a);
}`;

const INST = 20;

export class Solids {
  constructor(gl) {
    this.gl = gl;
    this.prog = compile(gl, VS, FS);
    this.kinds = {};
    this.calls = 0; this.tris = 0;
  }

  kind(name) {
    let k = this.kinds[name];
    if (k) return k;
    const gl = this.gl, v = new Float32Array(SHAPES[name]().v);
    k = this.kinds[name] = { name, vao: gl.createVertexArray(), count: v.length / 10, d: new Float32Array(INST * 32), n: 0, cap: 32, shell: SHELL[name] || 0 };
    gl.bindVertexArray(k.vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, v, gl.STATIC_DRAW);
    [[3, 0], [3, 3], [4, 6]].forEach(([n, o], i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, 40, o * 4); });
    k.buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, k.buf); gl.bufferData(gl.ARRAY_BUFFER, k.d.byteLength, gl.DYNAMIC_DRAW);
    for (let i = 0; i < 5; i++) { gl.enableVertexAttribArray(3 + i); gl.vertexAttribPointer(3 + i, 4, gl.FLOAT, false, INST * 4, i * 16); gl.vertexAttribDivisor(3 + i, 1); }
    gl.bindVertexArray(null);
    return k;
  }

  // Places a shape with axes X, Y, Z (already scaled) at p.
  raw(name, x, y, z, X, Y, Z, col, a, glow, seed, time) {
    const k = this.kind(name);
    if ((k.n + 1) * INST > k.d.length) { const d = new Float32Array(k.d.length * 2); d.set(k.d); k.d = d; }
    const d = k.d, i = k.n++ * INST;
    d[i] = X[0]; d[i + 1] = Y[0]; d[i + 2] = Z[0]; d[i + 3] = x;
    d[i + 4] = X[1]; d[i + 5] = Y[1]; d[i + 6] = Z[1]; d[i + 7] = y;
    d[i + 8] = X[2]; d[i + 9] = Y[2]; d[i + 10] = Z[2]; d[i + 11] = z;
    const c = col || WHITE;
    d[i + 12] = c[0]; d[i + 13] = c[1]; d[i + 14] = c[2]; d[i + 15] = a;
    d[i + 16] = glow; d[i + 17] = k.shell || (name === "bird" ? 10 : 0); d[i + 18] = seed; d[i + 19] = time;
  }

  // Flying along direction (dx, dy, dz), `len` long and `wide` times as thick.
  along(name, x, y, z, dx, dy, dz, len, col, { wide = 1, spin = 0, a = 1, glow = 0, seed = 0, time = 0, reach = len } = {}) {
    const f = norm([dx, dy, dz]);
    let r = cross(Math.abs(f[1]) > 0.98 ? [1, 0, 0] : [0, 1, 0], f); r = norm(r);
    let u = cross(f, r);
    if (spin) { const c = Math.cos(spin), s = Math.sin(spin); [r, u] = [r.map((v, i) => v * c + u[i] * s), u.map((v, i) => v * c - r[i] * s)]; }
    const w = len * wide;
    this.raw(name, x, y, z, r.map((v) => v * w), u.map((v) => v * w), f.map((v) => v * reach), col, a, glow, seed, time);
  }

  // Tumbling: turned by `t` about a fixed axis picked by `seed`.
  tumble(name, x, y, z, size, t, seed, col, { a = 1, glow = 0, burn = false } = {}) {
    const ax = norm([Math.sin(seed * 12.9) , 0.6 + Math.cos(seed * 7.1) * 0.5, Math.cos(seed * 3.7)]);
    const c = Math.cos(t), s = Math.sin(t), C = 1 - c, [i, j, k] = ax;
    this.raw(name, x, y, z,
      [(c + i * i * C) * size, (j * i * C + k * s) * size, (k * i * C - j * s) * size],
      [(i * j * C - k * s) * size, (c + j * j * C) * size, (k * j * C + i * s) * size],
      [(i * k * C + j * s) * size, (j * k * C - i * s) * size, (c + k * k * C) * size], col, a, glow, burn ? 1 : 0, burn ? seed * 3.1 : 0);
  }

  // Standing upright, `r` across the ground and `h` tall.
  stand(name, x, y, z, r, h, col, { yaw = 0, a = 1, glow = 0, seed = 0, time = 0 } = {}) {
    const c = Math.cos(yaw) * r, s = Math.sin(yaw) * r;
    this.raw(name, x, y, z, [c, 0, -s], [0, h, 0], [s, 0, c], col, a, glow, seed, time);
  }

  // A shell stretched from one point to another, `r` thick.
  between(name, a, b, r, col, o = {}) {
    const dx = b[0] - a[0], dy = b[1] - a[1], dz = b[2] - a[2], len = Math.hypot(dx, dy, dz) || 1;
    this.along(name, a[0], a[1], a[2], dx, dy, dz, r, col, { glow: len, ...o, reach: len });
  }

  // Draws the solid shapes, or with `light` the shells of light.
  draw(env, light = false) {
    const gl = this.gl, u = this.prog.u;
    if (!light) { this.calls = 0; this.tris = 0; }
    let on = false;
    for (const name in this.kinds) {
      const k = this.kinds[name];
      if (!k.n || !!k.shell !== light) continue;
      if (!on) {
        on = true; gl.useProgram(this.prog.p);
        gl.uniformMatrix4fv(u.uVP, false, env.vp); gl.uniform3fv(u.uSun, env.sun); gl.uniform3fv(u.uEye, env.eye);
        gl.uniform3fv(u.uKey, env.key); gl.uniform3fv(u.uAmb, env.amb);
        gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.disable(gl.CULL_FACE);
        gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(!light);
      }
      gl.bindVertexArray(k.vao); gl.bindBuffer(gl.ARRAY_BUFFER, k.buf);
      if (k.n > k.cap) { k.cap = k.d.length / INST; gl.bufferData(gl.ARRAY_BUFFER, k.d.byteLength, gl.DYNAMIC_DRAW); }
      gl.bufferSubData(gl.ARRAY_BUFFER, 0, k.d, 0, k.n * INST);
      gl.drawArraysInstanced(gl.TRIANGLES, 0, k.count, k.n);
      this.calls++; this.tris += (k.count / 3) * k.n;
      k.n = 0;
    }
    if (on) { gl.bindVertexArray(null); gl.depthMask(true); gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST); }
  }
}
