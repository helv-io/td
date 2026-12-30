import * as THREE from "three";

const COLS = 16;
const ROWS = 10;

function pathish(t) {
  return t === 1 || t === 4 || t === 5;
}

export function orderPathCells(tiles) {
  const key = (c, r) => `${c},${r}`;
  const cells = [];
  for (let r = 0; r < ROWS; r++) {
    for (let c = 0; c < COLS; c++) if (pathish(tiles[r * COLS + c])) cells.push([c, r]);
  }
  const start = cells.find(([c, r]) => tiles[r * COLS + c] === 4) || cells[0];
  if (!start) return [];
  const seen = new Set([key(start[0], start[1])]);
  const out = [start];
  let cur = start;
  while (out.length < cells.length) {
    const next = cells.find(([c, r]) => !seen.has(key(c, r)) && Math.abs(c - cur[0]) + Math.abs(r - cur[1]) === 1);
    if (!next) break;
    seen.add(key(next[0], next[1]));
    out.push(next);
    cur = next;
  }
  return out;
}

export function cellCenters(cells, span) {
  return cells.map(([c, r]) => ({ x: (c + 0.5) * span, z: (r + 0.5) * span }));
}

function collapseCorners(points) {
  if (points.length < 3) return points.map((p) => ({ ...p }));
  const out = [{ ...points[0] }];
  for (let i = 1; i < points.length - 1; i++) {
    const a = out[out.length - 1];
    const b = points[i];
    const c = points[i + 1];
    const cross = (b.x - a.x) * (c.z - b.z) - (b.z - a.z) * (c.x - b.x);
    if (Math.abs(cross) > 1e-5) out.push({ ...b });
  }
  out.push({ ...points[points.length - 1] });
  return out;
}

export function filletCenterline(points, radius) {
  const pts = collapseCorners(points);
  if (pts.length < 2) return pts;
  const out = [{ ...pts[0] }];
  for (let i = 1; i < pts.length - 1; i++) {
    const prev = pts[i - 1];
    const cur = pts[i];
    const next = pts[i + 1];
    let ix = cur.x - prev.x;
    let iz = cur.z - prev.z;
    let ox = next.x - cur.x;
    let oz = next.z - cur.z;
    const il = Math.hypot(ix, iz) || 1;
    const ol = Math.hypot(ox, oz) || 1;
    ix /= il;
    iz /= il;
    ox /= ol;
    oz /= ol;
    const turn = Math.acos(Math.max(-1, Math.min(1, ix * ox + iz * oz)));
    if (turn < 0.04) {
      out.push({ ...cur });
      continue;
    }
    const interior = Math.PI - turn;
    let tanLen = radius / Math.max(0.08, Math.tan(interior / 2));
    const maxTan = Math.min(il, ol) * 0.48;
    if (tanLen > maxTan) tanLen = maxTan;
    const r = tanLen * Math.tan(interior / 2);
    const start = { x: cur.x - ix * tanLen, z: cur.z - iz * tanLen };
    const end = { x: cur.x + ox * tanLen, z: cur.z + oz * tanLen };
    const cross = ix * oz - iz * ox;
    const side = cross >= 0 ? 1 : -1;
    const cx = start.x + (-iz) * side * r;
    const cz = start.z + ix * side * r;
    const a0 = Math.atan2(start.z - cz, start.x - cx);
    let a1 = Math.atan2(end.z - cz, end.x - cx);
    let delta = a1 - a0;
    if (side > 0 && delta < 0) delta += Math.PI * 2;
    if (side < 0 && delta > 0) delta -= Math.PI * 2;
    const steps = Math.max(5, Math.ceil(Math.abs(delta) / 0.18));
    out.push(start);
    for (let s = 1; s < steps; s++) {
      const a = a0 + delta * (s / steps);
      out.push({ x: cx + Math.cos(a) * r, z: cz + Math.sin(a) * r });
    }
    out.push(end);
  }
  out.push({ ...pts[pts.length - 1] });
  return out;
}

function resample(points, step) {
  if (points.length < 2) return points;
  const out = [{ ...points[0] }];
  let carry = 0;
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1];
    const b = points[i];
    const dx = b.x - a.x;
    const dz = b.z - a.z;
    const len = Math.hypot(dx, dz);
    if (len < 1e-5) continue;
    let dist = step - carry;
    while (dist < len) {
      const t = dist / len;
      out.push({ x: a.x + dx * t, z: a.z + dz * t });
      dist += step;
    }
    carry = len - (dist - step);
  }
  const last = points[points.length - 1];
  const tail = out[out.length - 1];
  if (Math.hypot(last.x - tail.x, last.z - tail.z) > 0.01) out.push({ ...last });
  return out;
}

function dirtTexture() {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 256;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#b8884c";
  ctx.fillRect(0, 0, 256, 256);
  for (let i = 0; i < 900; i++) {
    const x = (i * 47) % 256;
    const y = (i * 91) % 256;
    const shade = 120 + ((i * 13) % 50);
    ctx.fillStyle = `rgba(${shade + 40}, ${shade}, ${shade - 40}, 0.28)`;
    ctx.fillRect(x, y, 3 + (i % 4), 2 + (i % 3));
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

const dirtMap = { tex: null };

export function buildRoadMesh(tiles, span, map) {
  const cells = orderPathCells(tiles);
  const raw = cellCenters(cells, span);
  const line = resample(filletCenterline(raw, span * 0.5), 0.1);
  if (line.length < 2) return { mesh: null, route: line, cells: raw };

  const grass = map === 2 ? new THREE.Color("#d5e0e8") : map === 1 ? new THREE.Color("#c4a066") : new THREE.Color("#6aa344");
  const dirt = map === 2 ? new THREE.Color("#d9c7a4") : map === 1 ? new THREE.Color("#c49658") : new THREE.Color("#b8884c");
  const lanes = [
    { w: -0.62, y: 0.09, mix: 1 },
    { w: -0.46, y: 0.086, mix: 0.35 },
    { w: -0.34, y: 0.07, mix: 0 },
    { w: 0.34, y: 0.07, mix: 0 },
    { w: 0.46, y: 0.086, mix: 0.35 },
    { w: 0.62, y: 0.09, mix: 1 },
  ];
  const positions = [];
  const colors = [];
  const uvs = [];
  const indices = [];
  let dist = 0;
  for (let i = 0; i < line.length; i++) {
    const prev = line[Math.max(0, i - 1)];
    const next = line[Math.min(line.length - 1, i + 1)];
    let tx = next.x - prev.x;
    let tz = next.z - prev.z;
    const len = Math.hypot(tx, tz) || 1;
    tx /= len;
    tz /= len;
    const nx = -tz;
    const nz = tx;
    if (i > 0) dist += Math.hypot(line[i].x - line[i - 1].x, line[i].z - line[i - 1].z);
    for (const lane of lanes) {
      positions.push(line[i].x + nx * lane.w, lane.y, line[i].z + nz * lane.w);
      const col = dirt.clone().lerp(grass, lane.mix);
      colors.push(col.r, col.g, col.b);
      uvs.push(dist * 0.55, (lane.w + 0.62) / 1.24);
    }
  }
  const stride = lanes.length;
  for (let i = 0; i < line.length - 1; i++) {
    for (let k = 0; k < stride - 1; k++) {
      const a = i * stride + k;
      const b = a + 1;
      const c = a + stride;
      const d = c + 1;
      indices.push(a, c, b, b, c, d);
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geo.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
  geo.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
  geo.setIndex(indices);
  geo.computeVertexNormals();
  if (!dirtMap.tex) dirtMap.tex = dirtTexture();
  const mat = new THREE.MeshStandardMaterial({
    map: dirtMap.tex,
    vertexColors: true,
    roughness: 0.96,
    metalness: 0,
    side: THREE.DoubleSide,
  });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.receiveShadow = true;
  return { mesh, route: line, cells: raw };
}
