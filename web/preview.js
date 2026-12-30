import * as THREE from "three";
import { GLTFLoader } from "./vendor/addons/loaders/GLTFLoader.js";
import { clone as cloneSkinned } from "./vendor/addons/utils/SkeletonUtils.js";
import { buildRoadMesh } from "./road.js";
import { makeRangeOverlay, pulseRange, makeBuildGrid, paintBuildGrid, setBuildGridTarget, fadeBuildGrid } from "./overlay.js";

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
    const skyTop = map === 2 ? "#9ec4e4" : map === 1 ? "#8eb7d8" : "#7eb7e6";
    const skyHorizon = map === 2 ? "#e8f0f6" : map === 1 ? "#f0c98a" : "#f0c27a";
    const skyBot = map === 2 ? "#f4f7fb" : map === 1 ? "#f6e2b8" : "#f6d7a8";
    const skyCanvas = document.createElement("canvas");
    skyCanvas.width = 4;
    skyCanvas.height = 256;
    const skyCtx = skyCanvas.getContext("2d");
    const grad = skyCtx.createLinearGradient(0, 0, 0, 256);
    grad.addColorStop(0, skyTop);
    grad.addColorStop(0.48, skyHorizon);
    grad.addColorStop(1, skyBot);
    skyCtx.fillStyle = grad;
    skyCtx.fillRect(0, 0, 4, 256);
    const skyTex = new THREE.CanvasTexture(skyCanvas);
    skyTex.colorSpace = THREE.SRGBColorSpace;
    scene.background = new THREE.Color(skyHorizon);
    const sky = new THREE.Mesh(
      new THREE.SphereGeometry(70, 24, 16),
      new THREE.MeshBasicMaterial({ map: skyTex, side: THREE.BackSide, fog: false, depthWrite: false })
    );
    scene.add(sky);
    scene.userData.sky = sky;
    scene.fog = new THREE.Fog(skyHorizon, 24, 62);
    scene.add(new THREE.HemisphereLight("#ffe6c2", "#3d5a40", 1.05));
    const sun = new THREE.DirectionalLight("#ffd2a0", 1.15);
    sun.position.set(-8, 12, 6);
    scene.add(sun);
    const grassColor = map === 2 ? "#e7eef4" : map === 1 ? "#d2ae6a" : "#6faf45";
    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(COLS * SPAN, ROWS * SPAN),
      new THREE.MeshStandardMaterial({ color: grassColor, roughness: 0.95 })
    );
    ground.rotation.x = -Math.PI / 2;
    ground.position.set(COLS * SPAN * 0.5, 0, ROWS * SPAN * 0.5);
    scene.add(ground);
    const cliffColor = map === 2 ? "#c5d0da" : map === 1 ? "#b08968" : "#8d7a68";
    const cliff = new THREE.Mesh(
      new THREE.CylinderGeometry(1, 0.58, 3.1, 28),
      new THREE.MeshStandardMaterial({ color: cliffColor, roughness: 0.96 })
    );
    cliff.scale.set(COLS * SPAN * 0.49, 1.15, ROWS * SPAN * 0.55);
    cliff.position.set(COLS * SPAN * 0.5, -1.95, ROWS * SPAN * 0.5);
    scene.add(cliff);
    const lip = new THREE.Mesh(
      new THREE.RingGeometry(1, 1.06, 28),
      new THREE.MeshStandardMaterial({ color: cliffColor, roughness: 1, side: THREE.DoubleSide })
    );
    lip.rotation.x = -Math.PI / 2;
    lip.scale.set(COLS * SPAN * 0.5, ROWS * SPAN * 0.56, 1);
    lip.position.set(COLS * SPAN * 0.5, -0.02, ROWS * SPAN * 0.5);
    scene.add(lip);
    const water = new THREE.Mesh(
      new THREE.CircleGeometry(56, 40),
      new THREE.MeshLambertMaterial({ color: "#2c7eae" })
    );
    water.rotation.x = -Math.PI / 2;
    water.position.set(COLS * SPAN * 0.5, -2.35, ROWS * SPAN * 0.5);
    scene.add(water);
    for (let r = 0; r < ROWS; r++) {
      for (let c = 0; c < COLS; c++) {
        const t = tiles[r * COLS + c];
        const cell = { x: (c + 0.5) * SPAN, z: (r + 0.5) * SPAN, rot: 0 };
        if (t === 6 || t === 3) {
          const file = t === 3 ? "rock_largeA.glb" : map === 1 ? "cactus_tall.glb" : map === 2 ? "tree_pineTallA.glb" : "tree_oak.glb";
          const prop = (await loadGLB(`/models/nature/${file}`)).scene.clone(true);
          prop.position.set(cell.x, 0, cell.z);
          prop.scale.setScalar(0.9);
          scene.add(prop);
        }
      }
    }
    const road = buildRoadMesh(tiles, SPAN, map);
    if (road.mesh) scene.add(road.mesh);
    const route = road.route;
    const cells = road.cells;
    const runner = await loadGLB("/models/enemies/runner.glb");
    const walkers = [0, 0.45].map((offset) => {
      const root = cloneSkinned(runner.scene);
      root.updateMatrixWorld(true);
      const box = new THREE.Box3().setFromObject(root);
      const size = box.getSize(new THREE.Vector3());
      const footprint = Math.max(size.x, size.z, 0.001);
      root.scale.setScalar((0.5 * SPAN) / footprint);
      root.updateMatrixWorld(true);
      const grounded = new THREE.Box3().setFromObject(root);
      const mixer = new THREE.AnimationMixer(root);
      const clip = runner.animations.find((a) => a.name === "Walk") || runner.animations[0];
      if (clip) mixer.clipAction(clip).play();
      scene.add(root);
      return { root, mixer, offset, foot: -grounded.min.y };
    });
    const camera = new THREE.PerspectiveCamera(38, 16 / 9, 0.1, 80);
    const grid = makeBuildGrid(SPAN, COLS, ROWS, () => 0.02);
    paintBuildGrid(grid, tiles, []);
    scene.add(grid);
    const view = { yaw: 0.62, pitch: 0.52, dist: 18.5, tiles, route, cells, walkers, scene, camera, sky, grid, t: 0 };
    this.maps[map] = view;
    return view;
  }

  placeCamera(view, aspect = 16 / 9) {
    const cp = Math.cos(view.pitch);
    const fit = aspect < 1 ? 1.62 : aspect > 1.6 ? 1.18 : 1.08;
    const dist = view.dist * fit;
    view.camera.aspect = aspect;
    view.camera.position.set(
      8.16 + Math.sin(view.yaw) * cp * dist,
      0.4 + Math.sin(view.pitch) * dist,
      5.1 + Math.cos(view.yaw) * cp * dist
    );
    view.camera.lookAt(8.16, 0.2, 5.1);
    view.camera.updateProjectionMatrix();
    if (view.sky) view.sky.position.copy(view.camera.position);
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
      if (!view || view.asleep) continue;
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
        walker.root.position.set(a.x + (b.x - a.x) * k, walker.foot || 0, a.z + (b.z - a.z) * k);
        walker.root.rotation.y = Math.atan2(b.x - a.x, b.z - a.z);
        walker.mixer.update(dt);
      }
      pulseRange(view.mark, view.t);
      for (const sim of view.sims || []) pulseRange(sim.mark, view.t);
      const ranging = !!(view.draft || (view.sims && view.sims.length));
      setBuildGridTarget(view.grid, ranging);
      fadeBuildGrid(view.grid, dt);
      if (ranging) paintBuildGrid(view.grid, view.tiles, [...(view.sims || []), view.draft].filter(Boolean));
    }
  }

  hitTile(view, canvas, clientX, clientY) {
    this.placeCamera(view, canvas.clientWidth / Math.max(1, canvas.clientHeight));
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

  centerTile(view, canvas) {
    const rect = canvas.getBoundingClientRect();
    return this.hitTile(view, canvas, rect.left + rect.width / 2, rect.top + rect.height / 2) || { col: 8, row: 5 };
  }

  dropNode(view, node) {
    if (node) view.scene.remove(node);
  }

  clearDraft(view) {
    this.dropNode(view, view.draft?.mark);
    this.dropNode(view, view.draft?.ghost);
    view.draft = null;
    view.mark = null;
    view.ghost = null;
  }

  commitDraft(view) {
    if (!view?.draft) return;
    view.sims = view.sims || [];
    view.sims.push(view.draft);
    view.draft = null;
    view.mark = null;
    view.ghost = null;
  }

  clearSims(view) {
    if (!view) return;
    this.clearDraft(view);
    for (const sim of view.sims || []) {
      this.dropNode(view, sim.mark);
      this.dropNode(view, sim.ghost);
    }
    view.sims = [];
    this.sim = null;
    this.simKind = -1;
  }

  moveDraft(view, col, row, range) {
    if (!view?.draft) return;
    if (view.draft.col === col && view.draft.row === row) return;
    view.draft.col = col;
    view.draft.row = row;
    if (view.draft.ghost) view.draft.ghost.position.set((col + 0.5) * SPAN, 0.02, (row + 0.5) * SPAN);
    this.dropNode(view, view.draft.mark);
    const mark = makeRangeOverlay(col, row, range, view.tiles, SPAN, () => 0.02);
    view.draft.mark = mark;
    view.mark = mark;
    view.scene.add(mark);
    this.sim = { kind: view.draft.kind, col, row };
  }

  async setDraft(view, kind, col, row, range) {
    view.sims = view.sims || [];
    const token = (view.simToken || 0) + 1;
    view.simToken = token;
    this.clearDraft(view);
    const mark = makeRangeOverlay(col, row, range, view.tiles, SPAN, () => 0.02);
    view.mark = mark;
    view.scene.add(mark);
    const root = new THREE.Group();
    const marker = new THREE.Mesh(
      new THREE.CylinderGeometry(0.28, 0.34, 0.72, 12),
      new THREE.MeshStandardMaterial({ color: "#f0d36a", transparent: true, opacity: 0.88, emissive: "#c9a227", emissiveIntensity: 0.35 })
    );
    marker.position.y = 0.38;
    const baseFile = kind === 1 ? "tower-square-bottom-a.glb" : "tower-round-bottom-a.glb";
    const base = (await loadGLB(`/models/kenney/${baseFile}`)).scene.clone(true);
    const weapon = ["weapon-turret.glb", "weapon-cannon.glb", "detail-crystal.glb", "weapon-ballista.glb", "wood-structure-high.glb"][kind];
    const gun = (await loadGLB(`/models/kenney/${weapon}`)).scene.clone(true);
    gun.position.y = 1.05;
    root.add(marker, base, gun);
    root.scale.setScalar(0.86);
    root.position.set((col + 0.5) * SPAN, 0.02, (row + 0.5) * SPAN);
    root.traverse((o) => {
      if (o.isMesh && o.material) {
        o.material = o.material.clone();
        o.material.transparent = true;
        o.material.opacity = 0.96;
      }
    });
    if (view.simToken !== token) {
      view.scene.remove(root);
      view.scene.remove(mark);
      return;
    }
    view.ghost = root;
    view.scene.add(root);
    view.draft = { kind, col, row, mark, ghost: root };
    this.sim = { kind, col, row };
    this.simKind = kind;
  }

  async setSim(view, kind, col, row, range) {
    return this.setDraft(view, kind, col, row, range);
  }
}
