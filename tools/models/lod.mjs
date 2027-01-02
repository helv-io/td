// Adds lighter index lists to built models, for hordes and shadows on the
// battlefield. They share the model's vertices and are listed in the mesh's
// extras as `lod`. Run it again after rebuilding a model.
// usage: node tools/models/lod.mjs web/assets/v3/foes/*.glb
// Dev-only tool: needs the meshoptimizer package.
import fs from "node:fs";
import { MeshoptSimplifier as S } from "meshoptimizer";
import { parseModel } from "../../web/foes3.js";

await S.ready;
const LEVELS = [[0.45, 0.02], [0.2, 0.06]];

for (const path of process.argv.slice(2)) {
  const raw = fs.readFileSync(path);
  const jl = raw.readUInt32LE(12);
  const J = JSON.parse(raw.subarray(20, 20 + jl).toString());
  let bin = raw.subarray(28 + jl);
  const mesh = J.meshes[0];
  // drop what an earlier run added; it always comes last
  if (mesh.extras?.lod) {
    const first = J.accessors[mesh.extras.lod[0]].bufferView;
    bin = bin.subarray(0, J.bufferViews[first].byteOffset);
    J.accessors.length = mesh.extras.lod[0]; J.bufferViews.length = first;
    delete mesh.extras.lod;
  }
  const m = parseModel(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength));
  const n = m.pos.length / 3, idx = Uint32Array.from(m.index);
  // keep texture seams and joints apart
  const A = new Float32Array(n * 6);
  for (let i = 0; i < n; i++) {
    A.set([m.nrm[i * 3], m.nrm[i * 3 + 1], m.nrm[i * 3 + 2], m.uv[i * 2], m.uv[i * 2 + 1], (m.joints[i * 4] % 7) / 7], i * 6);
  }
  const parts = [bin], lod = [];
  let off = bin.length;
  const report = [idx.length / 3];
  for (const [share, err] of LEVELS) {
    const want = Math.floor((idx.length * share) / 3) * 3;
    let [out] = S.simplifyWithAttributes(idx, m.pos, 3, A, 6, [0.4, 0.4, 0.4, 1, 1, 0.5], null, want, err, ["Prune"]);
    if (out.length > want * 1.5) [out] = S.simplifyWithAttributes(idx, m.pos, 3, A, 6, [0.3, 0.3, 0.3, 0.6, 0.6, 0.5], null, want, err * 1.5, ["Prune", "Permissive"]);
    const wide = m.index instanceof Uint32Array;
    const arr = wide ? out : Uint16Array.from(out);
    const bytes = Buffer.from(arr.buffer, arr.byteOffset, arr.byteLength);
    J.bufferViews.push({ buffer: 0, byteOffset: off, byteLength: bytes.length, target: 34963 });
    J.accessors.push({ bufferView: J.bufferViews.length - 1, componentType: wide ? 5125 : 5123, count: out.length, type: "SCALAR" });
    lod.push(J.accessors.length - 1);
    const pad = Buffer.alloc((4 - (bytes.length % 4)) % 4);
    parts.push(bytes, pad); off += bytes.length + pad.length;
    report.push(out.length / 3);
  }
  mesh.extras = { ...mesh.extras, lod };
  J.buffers[0].byteLength = off;
  let js = Buffer.from(JSON.stringify(J));
  js = Buffer.concat([js, Buffer.alloc((4 - (js.length % 4)) % 4, 32)]);
  const head = Buffer.alloc(20), bh = Buffer.alloc(8);
  head.writeUInt32LE(0x46546c67, 0); head.writeUInt32LE(2, 4); head.writeUInt32LE(28 + js.length + off, 8);
  head.writeUInt32LE(js.length, 12); head.writeUInt32LE(0x4e4f534a, 16);
  bh.writeUInt32LE(off, 0); bh.writeUInt32LE(0x004e4942, 4);
  fs.writeFileSync(path, Buffer.concat([head, js, bh, ...parts]));
  console.log(path.split("/").pop(), report.join(" "));
}
