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

export function makeBuildGrid(span, cols, rows) {
  const pts = [];
  const w = cols * span;
  const d = rows * span;
  for (let c = 0; c <= cols; c++) {
    pts.push(c * span, 0.04, 0, c * span, 0.04, d);
  }
  for (let r = 0; r <= rows; r++) {
    pts.push(0, 0.04, r * span, w, 0.04, r * span);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
  const grid = new THREE.LineSegments(geo, new THREE.LineBasicMaterial({
    color: "#f4e2b0",
    transparent: true,
    opacity: 0.28,
    depthTest: false,
  }));
  grid.renderOrder = 18;
  grid.visible = false;
  return grid;
}
