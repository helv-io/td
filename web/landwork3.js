// Shapes and paints the land of a preview away from the page, so that the
// menus keep moving. kit3.js expects a document; canvases and images are
// stood in for here.
const unwrap = (s) => (s && s.bitmap) || s;
self.document = {
  createElement() {
    const c = new OffscreenCanvas(1, 1), get = c.getContext.bind(c);
    c.getContext = (k, o) => {
      const g = get(k, o);
      if (g && !g.wrapped) { const draw = g.drawImage.bind(g); g.drawImage = (s, ...a) => draw(unwrap(s), ...a); g.wrapped = true; }
      return g;
    };
    return c;
  },
};
self.Image = class {
  set src(url) {
    fetch(url).then((r) => { if (!r.ok) throw new Error(url); return r.blob(); }).then((b) => createImageBitmap(b))
      .then((b) => { this.bitmap = b; this.width = b.width; this.height = b.height; this.onload?.(); }, () => this.onerror?.());
  }
};

const ready = Promise.all([import("./land3.js"), import("./kit3.js")]);

self.onmessage = async ({ data: { id, layout, name, detail, scale } }) => {
  try {
    const [L, K] = await ready;
    const land = L.shapeLand(layout, name, { detail });
    const paint = await K.paintLand(land, scale);
    const grid = (g) => ({ cell: g.cell, w: g.w, h: g.h, a: g.a, grid: true });
    // everything plain goes back; what is worked out by functions is rebuilt there
    const plain = {}, moved = [];
    for (const [k, v] of Object.entries(land)) {
      if (typeof v === "function" || k === "look" || k === "spec") continue;
      if (v instanceof L.Grid) { plain[k] = grid(v); moved.push(v.a.buffer); } else plain[k] = v;
    }
    // the lie of the water and of the far country, sampled
    const water = new L.Grid(16).each((x, y) => land.waterAt(x, y));
    const A = L.AREA, cx = A.x + A.w / 2, cz = A.y + A.h / 2, N = 96, R = 4.6 * Math.max(A.w, A.h) / 2;
    const outer = new Float32Array(N * N);
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) outer[j * N + i] = land.outer(cx + ((i / (N - 1)) * 2 - 1) * R, cz + ((j / (N - 1)) * 2 - 1) * R);
    // Plain pixels go back. Some browsers show the ground of an earlier land
    // when bitmaps of the same size are uploaded one after another.
    const raw = (w, h, d) => { const a = new Uint8Array(d.buffer, d.byteOffset, d.length); moved.push(a.buffer); return { w, h, raw: a }; };
    const tex = {};
    for (const k of ["cliff", "woods", "water"]) { const t = paint.tex[k]; tex[k] = raw(t.w, t.h, t.d.slice()); }
    const c = paint.image, image = raw(c.width, c.height, c.getContext("2d").getImageData(0, 0, c.width, c.height).data);
    const out = {
      ...plain, spec: { pools: land.spec.pools, seed: land.spec.seed }, water: grid(water), outer: { a: outer, n: N, cx, cz, r: R },
    };
    self.postMessage({ id, land: out, paint: { ...paint, image, tex } }, [...new Set(moved), water.a.buffer, outer.buffer]);
  } catch (err) {
    self.postMessage({ id, error: String(err?.message || err) });
  }
};
