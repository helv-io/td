import * as THREE from "three";

const COLS = 16;
const ROWS = 10;

function pathish(t) {
  return t === 1 || t === 4 || t === 5;
}

function overlayMat(color, opacity) {
  return new THREE.MeshBasicMaterial({
    color,
    transparent: true,
    opacity,
    depthTest: false,
    depthWrite: false,
    side: THREE.DoubleSide,
    polygonOffset: true,
    polygonOffsetFactor: -4,
    polygonOffsetUnits: -4,
  });
}

function conform(geo, x, z, heightAt) {
  const pos = geo.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const lx = pos.getX(i);
    const ly = pos.getY(i);
    pos.setZ(i, heightAt(x + lx, z - ly) + 0.12);
  }
  pos.needsUpdate = true;
  geo.computeVertexNormals();
}

export function makeRangeOverlay(col, row, range, tiles, span, heightAt) {
  const radius = (range / 64) * span;
  const x = (col + 0.5) * span;
  const z = (row + 0.5) * span;
  const group = new THREE.Group();
  group.renderOrder = 30;

  const discGeo = new THREE.CircleGeometry(radius, 64);
  conform(discGeo, x, z, heightAt);
  const disc = new THREE.Mesh(discGeo, overlayMat("#f0d36a", 0.2));
  disc.rotation.x = -Math.PI / 2;
  disc.position.set(x, 0, z);
  disc.renderOrder = 30;
  group.add(disc);

  const edgeGeo = new THREE.RingGeometry(radius * 0.965, radius, 72);
  conform(edgeGeo, x, z, heightAt);
  const edge = new THREE.Mesh(edgeGeo, overlayMat("#fff1b0", 0.95));
  edge.rotation.x = -Math.PI / 2;
  edge.position.set(x, 0, z);
  edge.renderOrder = 31;
  group.add(edge);
  group.userData.edge = edge;

  for (let r = 0; r < ROWS; r++) {
    for (let c = 0; c < COLS; c++) {
      if (!pathish(tiles[r * COLS + c])) continue;
      const px = (c + 0.5) * span;
      const pz = (r + 0.5) * span;
      if (Math.hypot(px - x, pz - z) > radius) continue;
      const mark = new THREE.Mesh(new THREE.CircleGeometry(span * 0.42, 16), overlayMat("#ffd24a", 0.72));
      mark.rotation.x = -Math.PI / 2;
      mark.position.set(px, heightAt(px, pz) + 0.13, pz);
      mark.renderOrder = 32;
      group.add(mark);
    }
  }
  return group;
}

export function pulseRange(group, time) {
  const edge = group?.userData?.edge;
  if (!edge) return;
  edge.material.opacity = 0.62 + Math.sin(time * 4.2) * 0.3;
  const s = 1 + Math.sin(time * 4.2) * 0.012;
  edge.scale.set(s, s, 1);
}

export function makeBuildGrid(span, cols, rows, heightAt) {
  const geo = new THREE.PlaneGeometry(cols * span, rows * span, cols * 2, rows * 2);
  const pos = geo.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i) + cols * span * 0.5;
    const z = pos.getY(i) + rows * span * 0.5;
    pos.setZ(i, (heightAt ? heightAt(x, z) : 0.02) + 0.018);
  }
  pos.needsUpdate = true;
  geo.computeVertexNormals();
  const mask = new THREE.DataTexture(new Uint8Array(cols * rows * 4), cols, rows);
  mask.needsUpdate = true;
  mask.magFilter = THREE.NearestFilter;
  mask.minFilter = THREE.NearestFilter;
  const mat = new THREE.ShaderMaterial({
    transparent: true,
    depthTest: true,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -1,
    polygonOffsetUnits: -1,
    uniforms: {
      uMask: { value: mask },
      uOpacity: { value: 0 },
      uCols: { value: cols },
      uRows: { value: rows },
    },
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform sampler2D uMask;
      uniform float uOpacity;
      uniform float uCols;
      uniform float uRows;
      varying vec2 vUv;
      void main() {
        vec2 cell = vec2(vUv.x * uCols, vUv.y * uRows);
        vec2 id = floor(cell);
        vec2 f = fract(cell);
        float line = step(f.x, 0.045) + step(f.y, 0.045) + step(0.955, f.x) + step(0.955, f.y);
        line = clamp(line, 0.0, 1.0);
        float build = texture2D(uMask, (id + 0.5) / vec2(uCols, uRows)).r;
        vec3 ok = vec3(0.95, 0.86, 0.52);
        vec3 bad = vec3(0.72, 0.22, 0.18);
        vec3 col = mix(bad, ok, build);
        float fill = mix(0.10, 0.16, build);
        float alpha = (fill + line * 0.42) * uOpacity;
        if (alpha < 0.01) discard;
        gl_FragColor = vec4(col, alpha);
      }
    `,
  });
  const grid = new THREE.Mesh(geo, mat);
  grid.rotation.x = -Math.PI / 2;
  grid.position.set(cols * span * 0.5, 0, rows * span * 0.5);
  grid.renderOrder = 4;
  grid.visible = false;
  grid.frustumCulled = false;
  grid.userData.fade = 0;
  grid.userData.target = 0;
  grid.userData.mask = mask;
  grid.userData.cols = cols;
  grid.userData.rows = rows;
  return grid;
}

export function paintBuildGrid(grid, tiles, towers) {
  if (!grid?.userData?.mask) return;
  const cols = grid.userData.cols;
  const rows = grid.userData.rows;
  const data = grid.userData.mask.image.data;
  const occupied = new Set((towers || []).map((t) => t.row * cols + t.col));
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const i = r * cols + c;
      const tile = tiles ? tiles[i] : 0;
      const open = (tile === 0 || tile === 6) && !occupied.has(i);
      const o = i * 4;
      data[o] = open ? 255 : 0;
      data[o + 1] = 0;
      data[o + 2] = 0;
      data[o + 3] = 255;
    }
  }
  grid.userData.mask.needsUpdate = true;
}

export function setBuildGridTarget(grid, on) {
  if (!grid) return;
  grid.userData.target = on ? 1 : 0;
}

export function fadeBuildGrid(grid, dt) {
  if (!grid) return;
  const target = grid.userData.target || 0;
  const fade = grid.userData.fade || 0;
  const next = fade + (target - fade) * Math.min(1, dt * 8);
  grid.userData.fade = next;
  grid.material.uniforms.uOpacity.value = next;
  grid.visible = next > 0.02;
}
