import * as THREE from "three";
import { GLTFLoader } from "./vendor/addons/loaders/GLTFLoader.js";
import { clone as cloneSkinned } from "./vendor/addons/utils/SkeletonUtils.js";

const COLS = 16;
const ROWS = 10;
const SPAN = 1.02;
const loader = new GLTFLoader();
const cache = new Map();

function loadGLB(url) {
  if (!cache.has(url)) {
    cache.set(url, new Promise((resolve, reject) => loader.load(url, resolve, undefined, reject)));
  }
  return cache.get(url);
}

function pathish(t) { return t === 1 || t === 4 || t === 5; }

function pathMask(tiles, c, r) {
  const at = (x, y) => (x < 0 || y < 0 || x >= COLS || y >= ROWS ? 0 : tiles[y * COLS + x]);
  let m = 0;
  if (pathish(at(c, r - 1))) m |= 1;
  if (pathish(at(c + 1, r))) m |= 2;
  if (pathish(at(c, r + 1))) m |= 4;
  if (pathish(at(c - 1, r))) m |= 8;
  return m;
}

function pathPiece(mask) {
  if (mask === 5) return { file: "tile-straight.glb", rot: 0 };
  if (mask === 10) return { file: "tile-straight.glb", rot: Math.PI / 2 };
  if (mask === 6) return { file: "tile-corner-round.glb", rot: 0 };
  if (mask === 9) return { file: "tile-corner-round.glb", rot: Math.PI / 2 };
  if (mask === 3) return { file: "tile-corner-round.glb", rot: Math.PI };
  if (mask === 12) return { file: "tile-corner-round.glb", rot: -Math.PI / 2 };
  return { file: "tile-straight.glb", rot: 0 };
}

function orderPath(tiles) {
  const key = (c, r) => `${c},${r}`;
  const cells = [];
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) if (pathish(tiles[r * COLS + c])) cells.push([c, r]);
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
  return out.map(([c, r]) => ({ x: (c + 0.5) * SPAN, z: (r + 0.5) * SPAN }));
}

export class MapPreview {
  constructor() {
    this.renderer = new THREE.WebGLRenderer({ antialias: false, alpha: false, powerPreference: "low-power" });
    this.renderer.setPixelRatio(1);
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.maps = [];
    this.running = false;
    this.focus = 0;
    this.simKind = -1;
    this.sim = null;
  }

  async load(map, tiles) {
    if (this.maps[map]) return this.maps[map];
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(map === 2 ? "#d5e4f2" : map === 1 ? "#e7c48a" : "#8ebfe0");
    scene.add(new THREE.HemisphereLight("#ffe6c2", "#3d5a40", 1.05));
    const sun = new THREE.DirectionalLight("#ffd2a0", 1.35);
    sun.position.set(-8, 12, 6);
    scene.add(sun);
    const grass = map === 2 ? "/models/kenney/snow-tile.glb" : "/models/kenney/tile.glb";
    const pre = map === 2 ? "snow-" : "";
    const grassGltf = await loadGLB(grass);
    const grassMesh = grassGltf.scene.getObjectByProperty("isMesh", true);
    const grassCells = [];
    const pathBuckets = new Map();
    for (let r = 0; r < ROWS; r++) {
      for (let c = 0; c < COLS; c++) {
        const t = tiles[r * COLS + c];
        const cell = { x: (c + 0.5) * SPAN, z: (r + 0.5) * SPAN, rot: 0 };
        if (pathish(t)) {
          const piece = pathPiece(pathMask(tiles, c, r));
          const file = `/models/kenney/${pre}${piece.file}`;
          if (!pathBuckets.has(file)) pathBuckets.set(file, []);
          pathBuckets.get(file).push({ ...cell, rot: piece.rot });
        } else grassCells.push(cell);
        if (t === 6 || t === 3) {
          const file = t === 3 ? "rock_largeA.glb" : map === 1 ? "cactus_tall.glb" : map === 2 ? "tree_pineTallA.glb" : "tree_oak.glb";
          const prop = (await loadGLB(`/models/nature/${file}`)).scene.clone(true);
          prop.position.set(cell.x, 0, cell.z);
          prop.scale.setScalar(0.9);
          scene.add(prop);
        }
      }
    }
    const stamp = (mesh, cells) => {
      if (!mesh || !cells.length) return;
      const inst = new THREE.InstancedMesh(mesh.geometry, mesh.material, cells.length);
      const dummy = new THREE.Object3D();
      cells.forEach((cell, i) => {
        dummy.position.set(cell.x, 0, cell.z);
        dummy.rotation.set(0, cell.rot || 0, 0);
        dummy.updateMatrix();
        inst.setMatrixAt(i, dummy.matrix);
      });
      scene.add(inst);
    };
    stamp(grassMesh, grassCells);
    for (const [file, cells] of pathBuckets) {
      try {
        const mesh = (await loadGLB(file)).scene.getObjectByProperty("isMesh", true);
        stamp(mesh, cells);
      } catch {
        const mesh = (await loadGLB(`/models/kenney/${pre}tile-straight.glb`)).scene.getObjectByProperty("isMesh", true);
        stamp(mesh, cells);
      }
    }
    const route = orderPath(tiles);
    const runner = await loadGLB("/models/enemies/runner.glb");
    const walkers = [0, 0.45].map((offset) => {
      const root = cloneSkinned(runner.scene);
      root.scale.setScalar(0.7);
      const mixer = new THREE.AnimationMixer(root);
      const clip = runner.animations.find((a) => a.name === "Walk") || runner.animations[0];
      if (clip) mixer.clipAction(clip).play();
      scene.add(root);
      return { root, mixer, offset };
    });
    const camera = new THREE.PerspectiveCamera(38, 16 / 9, 0.1, 80);
    const view = { yaw: 0.7, pitch: 0.85, dist: 18, tiles, route, walkers, scene, camera, t: 0 };
    this.maps[map] = view;
    return view;
  }

  placeCamera(view, aspect = 16 / 9) {
    const cp = Math.cos(view.pitch);
    view.camera.aspect = aspect;
    view.camera.position.set(
      8.16 + Math.sin(view.yaw) * cp * view.dist,
      0.4 + Math.sin(view.pitch) * view.dist,
      5.1 + Math.cos(view.yaw) * cp * view.dist
    );
    view.camera.lookAt(8.16, 0.2, 5.1);
    view.camera.updateProjectionMatrix();
  }

  draw(view, canvas) {
    this.placeCamera(view, canvas.width / Math.max(1, canvas.height));
    this.renderer.setSize(canvas.width, canvas.height, false);
    this.renderer.render(view.scene, view.camera);
    const ctx = canvas.getContext("2d");
    ctx.drawImage(this.renderer.domElement, 0, 0, canvas.width, canvas.height);
  }

  tick(dt) {
    for (const view of this.maps) {
      if (!view) continue;
      if (!view.held) view.yaw += dt * 0.18;
      view.t += dt * 1.4;
      for (const walker of view.walkers) {
        if (view.route.length < 2) continue;
        const u = (view.t * 0.08 + walker.offset) % 1;
        const f = u * (view.route.length - 1);
        const i = Math.floor(f);
        const a = view.route[i];
        const b = view.route[Math.min(view.route.length - 1, i + 1)];
        const k = f - i;
        walker.root.position.set(a.x + (b.x - a.x) * k, 0.05, a.z + (b.z - a.z) * k);
        walker.root.rotation.y = Math.atan2(b.x - a.x, b.z - a.z);
        walker.mixer.update(dt);
      }
    }
  }

  hitTile(view, canvas, clientX, clientY) {
    this.placeCamera(view);
    const rect = canvas.getBoundingClientRect();
    const ndc = new THREE.Vector2(
      ((clientX - rect.left) / rect.width) * 2 - 1,
      -((clientY - rect.top) / rect.height) * 2 + 1
    );
    const ray = new THREE.Raycaster();
    ray.setFromCamera(ndc, view.camera);
    const hit = new THREE.Vector3();
    if (!ray.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0, 1, 0), 0), hit)) return null;
    return {
      col: Math.max(0, Math.min(15, Math.floor(hit.x / SPAN))),
      row: Math.max(0, Math.min(9, Math.floor(hit.z / SPAN))),
    };
  }

  setSim(view, kind, col, row, range) {
    if (view.mark) view.scene.remove(view.mark);
    const mark = new THREE.Group();
    const radius = (range / 64) * SPAN;
    const x = (col + 0.5) * SPAN;
    const z = (row + 0.5) * SPAN;
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(radius * 0.9, radius, 40),
      new THREE.MeshBasicMaterial({ color: "#f0d36a", side: THREE.DoubleSide })
    );
    ring.rotation.x = -Math.PI / 2;
    ring.position.set(x, 0.12, z);
    mark.add(ring);
    for (const p of view.route) {
      if (Math.hypot(p.x - x, p.z - z) > radius) continue;
      const dot = new THREE.Mesh(new THREE.CircleGeometry(0.26, 10), new THREE.MeshBasicMaterial({ color: "#ffe08a" }));
      dot.rotation.x = -Math.PI / 2;
      dot.position.set(p.x, 0.1, p.z);
      mark.add(dot);
    }
    view.mark = mark;
    view.scene.add(mark);
    this.sim = { kind, col, row };
  }
}
