import * as THREE from "three";
import { GLTFLoader } from "./vendor/addons/loaders/GLTFLoader.js";
import { clone as cloneSkinned } from "./vendor/addons/utils/SkeletonUtils.js";
import { mergeGeometries } from "./vendor/addons/utils/BufferGeometryUtils.js";
import { buildRoadMesh, cellCenters, orderPathCells } from "./road.js";
import { makeRangeOverlay, pulseRange, makeBuildGrid, paintBuildGrid, setBuildGridTarget, fadeBuildGrid } from "./overlay.js";
import { EffectComposer } from "./vendor/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "./vendor/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "./vendor/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "./vendor/addons/postprocessing/OutputPass.js";

const COLS = 16;
const ROWS = 10;
const SPAN = 1.02;
const ENEMY_FOOTPRINT = [0.5, 0.9, 0.55, 0.7, 0.7, 1.3];
const TOWER_FOOTPRINT = 0.72;

function measureSize(root) {
  root.updateMatrixWorld(true);
  root.traverse((o) => {
    if (o.isSkinnedMesh && o.skeleton) o.skeleton.update();
  });
  return new THREE.Box3().setFromObject(root).getSize(new THREE.Vector3());
}

function normalizeFootprint(root, tiles, label) {
  const size = measureSize(root);
  const footprint = Math.max(size.x, size.z, 0.001);
  root.scale.multiplyScalar((tiles * SPAN) / footprint);
  const after = measureSize(root);
  const got = Math.max(after.x, after.z) / SPAN;
  if (!(got > tiles * 0.7 && got < tiles * 1.4)) {
    const msg = `${label} footprint ${got.toFixed(2)} tiles, expected about ${tiles}`;
    console.error(msg);
    if (typeof location !== "undefined" && new URLSearchParams(location.search).has("debug")) throw new Error(msg);
  }
  return got;
}

function seatOnGround(root) {
  root.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(root);
  root.position.y -= box.min.y;
}

function cliffNoise(x, z) {
  const n = Math.sin(x * 12.9898 + z * 78.233) * 43758.5453;
  return n - Math.floor(n);
}

function buildCliffSkirt(map) {
  const grass = new THREE.Color(map === 2 ? "#d5e2ea" : map === 1 ? "#c4a15c" : "#6faf45");
  const tint = new THREE.Color(map === 2 ? "#b7c2ca" : map === 1 ? "#c49262" : "#a67b58");
  const deep = new THREE.Color(map === 2 ? "#6a7882" : map === 1 ? "#6a4630" : "#5a3d2c");
  const w = COLS * SPAN;
  const d = ROWS * SPAN;
  const inset = 0.0;
  const samples = [];
  const edge = (x0, z0, x1, z1, nx, nz, count) => {
    for (let i = 0; i < count; i++) {
      const t = i / count;
      samples.push({ x: x0 + (x1 - x0) * t, z: z0 + (z1 - z0) * t, nx, nz });
    }
  };
  edge(inset, inset, w - inset, inset, 0, -1, 64);
  edge(w - inset, inset, w - inset, d - inset, 1, 0, 40);
  edge(w - inset, d - inset, inset, d - inset, 0, 1, 64);
  edge(inset, d - inset, inset, inset, -1, 0, 40);
  const rings = 10;
  const positions = [];
  const colors = [];
  const indices = [];
  for (let r = 0; r <= rings; r++) {
    const v = r / rings;
    for (let i = 0; i < samples.length; i++) {
      const s = samples[i];
      const n = cliffNoise(s.x * 1.7 + r * 0.4, s.z * 1.3);
      const n2 = cliffNoise(s.z * 2.1, s.x * 1.2 + r);
      const facet = Math.floor(n * 5) / 5;
      const stack = r === 0 ? 0.18 : 0.08 + facet * 0.42 + (r % 2) * 0.08;
      const y = r === 0 ? 0.04 : -0.12 - v * (3.35 + n2 * 0.25);
      positions.push(s.x + s.nx * stack, y, s.z + s.nz * stack);
      if (r === 0) colors.push(grass.r * 0.95, grass.g * 0.95, grass.b * 0.95);
      else {
        const shade = 0.78 + facet * 0.28 - v * 0.16;
        const col = tint.clone().lerp(deep, Math.min(1, v * 0.75));
        colors.push(col.r * shade, col.g * shade, col.b * shade);
      }
    }
  }
  const cols = samples.length;
  for (let r = 0; r < rings; r++) {
    for (let i = 0; i < cols; i++) {
      const a = r * cols + i;
      const b = r * cols + ((i + 1) % cols);
      const c = (r + 1) * cols + i;
      const d = (r + 1) * cols + ((i + 1) % cols);
      indices.push(a, c, b, b, c, d);
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geo.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
  geo.setIndex(indices);
  geo.computeVertexNormals();
  const mesh = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({
    vertexColors: true,
    roughness: 0.95,
    metalness: 0.02,
  }));
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  mesh.name = "cliff-skirt";
  return mesh;
}
const loader = new GLTFLoader();
const cache = new Map();

function loadGLB(url) {
  if (!cache.has(url)) {
    cache.set(url, new Promise((resolve, reject) => {
      loader.load(url, (gltf) => resolve(gltf), undefined, reject);
    }));
  }
  return cache.get(url);
}

function firstMesh(gltf) {
  let found = null;
  gltf.scene.updateMatrixWorld(true);
  gltf.scene.traverse((o) => {
    if (!found && o.isMesh) found = o;
  });
  return found;
}

function cloneScene(gltf, shadows = true) {
  const root = gltf.scene.clone(true);
  root.traverse((o) => {
    if (o.isMesh) {
      o.castShadow = shadows;
      o.receiveShadow = true;
      if (o.material) {
        o.material = o.material.clone();
        if ("metalness" in o.material) o.material.metalness = 0.05;
        if ("roughness" in o.material) o.material.roughness = 0.86;
      }
    }
  });
  return root;
}

function pathish(t) {
  return t === 1 || t === 4 || t === 5;
}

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
  const bits = [1, 2, 4, 8].filter((b) => mask & b).length;
  if (bits === 4) return { file: "tile-crossing.glb", rot: 0 };
  if (bits === 3) {
    if (!(mask & 1)) return { file: "tile-split.glb", rot: 0 };
    if (!(mask & 2)) return { file: "tile-split.glb", rot: Math.PI / 2 };
    if (!(mask & 4)) return { file: "tile-split.glb", rot: Math.PI };
    return { file: "tile-split.glb", rot: -Math.PI / 2 };
  }
  if (mask === 5) return { file: "tile-straight.glb", rot: 0 };
  if (mask === 10) return { file: "tile-straight.glb", rot: Math.PI / 2 };
  // Corner rotation 0 connects +X and +Z. Choose the turn from the two linked sides.
  if (mask === 6) return { file: "tile-corner-round.glb", rot: 0 };
  if (mask === 9) return { file: "tile-corner-round.glb", rot: Math.PI / 2 };
  if (mask === 3) return { file: "tile-corner-round.glb", rot: Math.PI };
  if (mask === 12) return { file: "tile-corner-round.glb", rot: -Math.PI / 2 };
  if (mask === 1) return { file: "tile-end-round.glb", rot: 0 };
  if (mask === 8) return { file: "tile-end-round.glb", rot: Math.PI / 2 };
  if (mask === 4) return { file: "tile-end-round.glb", rot: Math.PI };
  if (mask === 2) return { file: "tile-end-round.glb", rot: -Math.PI / 2 };
  return { file: "tile-straight.glb", rot: 0 };
}

function grassMaterial(map) {
  const color = map === 2 ? "#e7eef4" : map === 1 ? "#d2ae6a" : "#6faf45";
  const mat = new THREE.MeshStandardMaterial({ color, roughness: 0.94, metalness: 0 });
  mat.onBeforeCompile = (shader) => {
    shader.vertexShader = "varying vec3 vWorld;\n" + shader.vertexShader.replace(
      "#include <worldpos_vertex>",
      "#include <worldpos_vertex>\nvWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;"
    );
    shader.fragmentShader = "varying vec3 vWorld;\n" + shader.fragmentShader.replace(
      "#include <color_fragment>",
      `#include <color_fragment>
       float n = sin(vWorld.x * 2.7) * cos(vWorld.z * 2.2) + sin(vWorld.x * 6.4 + vWorld.z * 4.8) * 0.45;
       diffuseColor.rgb *= 0.9 + n * 0.07;
       diffuseColor.g += n * 0.015;`
    );
  };
  return mat;
}

function ditherMaterial(material) {
  material.transparent = true;
  material.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader.replace(
      "#include <dithering_fragment>",
      `#include <dithering_fragment>
       if (opacity < 0.98) {
         float d = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453);
         if (d > opacity) discard;
       }`
    );
  };
  material.customProgramCacheKey = () => "dither";
  return material;
}

function makeSky() {
  const canvas = document.createElement("canvas");
  canvas.width = 4;
  canvas.height = 256;
  const ctx = canvas.getContext("2d");
  const g = ctx.createLinearGradient(0, 0, 0, 256);
  g.addColorStop(0, "#7eb7e6");
  g.addColorStop(0.45, "#f0c27a");
  g.addColorStop(1, "#f6d7a8");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 4, 256);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function healthSprite() {
  const canvas = document.createElement("canvas");
  canvas.width = 64;
  canvas.height = 10;
  const tex = new THREE.CanvasTexture(canvas);
  const mat = new THREE.SpriteMaterial({ map: tex, depthTest: false });
  const sprite = new THREE.Sprite(mat);
  sprite.scale.set(0.38, 0.038, 1);
  sprite.renderOrder = 4;
  sprite.userData.canvas = canvas;
  sprite.userData.tex = tex;
  return sprite;
}

function paintHealth(sprite, hp, max) {
  const canvas = sprite.userData.canvas;
  const ctx = canvas.getContext("2d");
  const t = Math.max(0, Math.min(1, hp / Math.max(1, max)));
  ctx.clearRect(0, 0, 64, 10);
  ctx.fillStyle = "#2a1a12";
  ctx.fillRect(0, 0, 64, 10);
  ctx.fillStyle = t > 0.45 ? "#6dcc62" : t > 0.2 ? "#e0b24a" : "#d4533e";
  ctx.fillRect(1, 1, 62 * t, 8);
  sprite.userData.tex.needsUpdate = true;
}

function disposeGroup(group) {
  group.traverse((o) => {
    if (o.isMesh && o.material && o.material.userData && o.material.userData.owned) o.material.dispose();
  });
  group.clear();
}

export async function towerIcon(kind) {
  const canvas = document.createElement("canvas");
  canvas.width = 288;
  canvas.height = 288;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setSize(288, 288, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 20);
  camera.position.set(2.2, 1.8, 2.6);
  camera.lookAt(0, 0.7, 0);
  scene.add(new THREE.HemisphereLight("#ffe6c2", "#3d5a40", 1.2));
  const sun = new THREE.DirectionalLight("#ffd2a0", 1.3);
  sun.position.set(-2, 4, 2);
  scene.add(sun);
  const root = new THREE.Group();
  const base = cloneScene(await loadGLB(`/models/kenney/${kind === 1 ? "tower-square-bottom-a.glb" : "tower-round-bottom-a.glb"}`));
  const weaponName = ["weapon-turret.glb", "weapon-cannon.glb", "detail-crystal.glb", "weapon-ballista.glb", "wood-structure-high.glb"][kind];
  const gun = cloneScene(await loadGLB(`/models/kenney/${weaponName}`));
  const baseBox = new THREE.Box3().setFromObject(base);
  const gunBox = new THREE.Box3().setFromObject(gun);
  gun.position.y = baseBox.max.y - gunBox.min.y;
  root.add(base, gun);
  scene.add(root);
  const box = new THREE.Box3().setFromObject(root);
  const size = box.getSize(new THREE.Vector3());
  const center = box.getCenter(new THREE.Vector3());
  root.position.sub(center);
  const span = Math.max(size.x, size.y, size.z, 0.5);
  camera.position.set(span * 1.15, span * 0.95, span * 1.25);
  camera.lookAt(0, 0, 0);
  renderer.render(scene, camera);
  const url = centerGlyph(canvas);
  renderer.dispose();
  return url;
}

function centerGlyph(source) {
  const copy = document.createElement("canvas");
  copy.width = source.width;
  copy.height = source.height;
  const ctx = copy.getContext("2d");
  ctx.drawImage(source, 0, 0);
  const { width, height } = copy;
  const pixels = ctx.getImageData(0, 0, width, height).data;
  let minX = width, minY = height, maxX = 0, maxY = 0;
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      if (pixels[(y * width + x) * 4 + 3] < 12) continue;
      if (x < minX) minX = x;
      if (y < minY) minY = y;
      if (x > maxX) maxX = x;
      if (y > maxY) maxY = y;
    }
  }
  if (maxX < minX) return source.toDataURL("image/png");
  const glyphW = maxX - minX + 1;
  const glyphH = maxY - minY + 1;
  const out = document.createElement("canvas");
  out.width = 288;
  out.height = 288;
  const scale = (288 * 0.92) / Math.max(glyphW, glyphH);
  const dw = glyphW * scale;
  const dh = glyphH * scale;
  out.getContext("2d").drawImage(copy, minX, minY, glyphW, glyphH, (288 - dw) / 2, (288 - dh) / 2, dw, dh);
  return out.toDataURL("image/png");
}

export class Board {
  constructor(canvas) {
    this.canvas = canvas;
    const startDpr = Math.min(devicePixelRatio || 1, 1.5);
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: startDpr <= 1.25, alpha: false, powerPreference: "high-performance" });
    this.pixelCap = startDpr;
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color("#8ebfe0");
    const sky = new THREE.Mesh(
      new THREE.SphereGeometry(70, 24, 16),
      new THREE.MeshBasicMaterial({ map: makeSky(), side: THREE.BackSide, fog: false, depthWrite: false })
    );
    this.scene.add(sky);
    this.sky = sky;
    this.scene.fog = new THREE.Fog("#f0c48a", 28, 64);
    this.camera = new THREE.PerspectiveCamera(40, 1, 0.1, 140);
    this.target = new THREE.Vector3(8.16, 0.2, 5.1);
    this.yaw = 0.62;
    this.pitch = 0.78;
    this.dist = 20;
    this.goal = { yaw: 0.62, pitch: 0.78, dist: 20, tx: 8.16, tz: 5.1 };
    this.vel = { tx: 0, tz: 0 };
    this.dragging = false;
    this.userZoomed = false;
    this.quality = matchMedia("(max-width: 820px)").matches ? "medium" : "high";
    this.board = new THREE.Group();
    this.scene.add(this.board);
    this.occluders = [];
    this.pathPoints = [];
    this.enemies = [];
    this.towers = new Map();
    this.shots = [];
    this.trails = [];
    this.dust = [];
    this.nums = [];
    this.mist = [];
    this.shake = 0;
    this.shakeAge = 0;
    this.shakeEnabled = true;
    this.fps = 60;
    this.frames = 0;
    this.fpsTime = 0;
    this.ready = this.boot();
  }

  async boot() {
    const hemi = new THREE.HemisphereLight("#ffe6c2", "#4d6a45", 0.95);
    const sun = new THREE.DirectionalLight("#ffd2a0", 1.7);
    sun.position.set(-12, 18, 7);
    sun.castShadow = true;
    sun.shadow.mapSize.set(512, 512);
    sun.shadow.camera.near = 2;
    sun.shadow.camera.far = 48;
    sun.shadow.camera.left = -14;
    sun.shadow.camera.right = 14;
    sun.shadow.camera.top = 12;
    sun.shadow.camera.bottom = -12;
    sun.shadow.bias = -0.0008;
    this.scene.add(hemi, sun);
    this.sun = sun;

    const water = new THREE.Mesh(
      new THREE.CircleGeometry(34, 40),
      new THREE.MeshStandardMaterial({ color: "#2c7eae", roughness: 0.22, metalness: 0.18, transparent: true, opacity: 0.94 })
    );
    water.rotation.x = -Math.PI / 2;
    water.position.set(8.16, -1.85, 5.1);
    this.water = water;
    this.scene.add(water);

    this.clouds = new THREE.Group();
    const cloudMat = new THREE.MeshBasicMaterial({ color: "#fff7ec", transparent: true, opacity: 0.62, depthWrite: false });
    for (let i = 0; i < 7; i++) {
      const puff = new THREE.Mesh(new THREE.SphereGeometry(1.5, 8, 6), cloudMat);
      puff.scale.set(1.5 + (i % 3) * 0.25, 0.45, 0.9);
      puff.position.set(-10 + i * 6.4, 14 + (i % 2), -16 + (i % 3) * 4);
      this.clouds.add(puff);
    }
    this.scene.add(this.clouds);

    const names = [
      "tile.glb", "tile-straight.glb", "tile-corner-round.glb", "tile-end-round.glb", "tile-crossing.glb", "tile-split.glb",
      "snow-tile.glb", "snow-tile-straight.glb", "snow-tile-corner-round.glb", "snow-tile-end-round.glb",
      "snow-tile-crossing.glb", "snow-tile-split.glb",
      "tower-round-bottom-a.glb", "tower-round-middle-a.glb", "tower-round-roof-a.glb", "tower-square-bottom-a.glb",
      "tower-square-middle-b.glb", "tower-round-crystals.glb", "weapon-turret.glb", "weapon-cannon.glb",
      "weapon-ballista.glb", "wood-structure-high.glb", "detail-crystal.glb",
    ];
    await Promise.all(names.map((n) => loadGLB(`/models/kenney/${n}`)));
    await Promise.all([
      "tree_oak.glb", "tree_default.glb", "tree_fat.glb", "tree_detailed.glb", "tree_pineDefaultA.glb", "tree_pineTallA.glb", "tree_pineRoundA.glb", "tree_palmTall.glb",
      "cactus_tall.glb", "rock_largeA.glb", "rock_largeB.glb", "rock_smallA.glb", "rock_smallB.glb",
      "cliff_block_rock.glb", "cliff_large_rock.glb", "plant_bush.glb", "plant_bushDetailed.glb",
      "flower_redA.glb", "flower_yellowA.glb", "flower_purpleA.glb", "flower_purpleB.glb",
    ].map((n) => loadGLB(`/models/nature/${n}`)));
    this.enemyGltf = await Promise.all(
      ["runner", "brute", "wisp", "splitter", "mender", "boss"].map((n) => loadGLB(`/models/enemies/${n}.glb`))
    );

    this.shotGeo = new THREE.SphereGeometry(0.08, 8, 8);
    this.shotMats = [
      new THREE.MeshStandardMaterial({ color: "#f2e2b0", emissive: "#c9a24a", emissiveIntensity: 0.4 }),
      new THREE.MeshStandardMaterial({ color: "#3a3a3a" }),
      new THREE.MeshStandardMaterial({ color: "#b7d7e4", emissive: "#4aa0c8", emissiveIntensity: 0.16 }),
      new THREE.MeshStandardMaterial({ color: "#f0d48a" }),
      new THREE.MeshStandardMaterial({ color: "#d7b56a" }),
    ];

    this.composer = new EffectComposer(this.renderer);
    this.composer.addPass(new RenderPass(this.scene, this.camera));
    this.bloom = new UnrealBloomPass(new THREE.Vector2(1, 1), 0.16, 0.55, 0.88);
    this.composer.addPass(this.bloom);
    this.composer.addPass(new OutputPass());
    this.setQuality(this.quality);
  }

  setQuality(q) {
    this.quality = q;
    const phone = matchMedia("(max-width: 820px)").matches;
    const dpr = q === "low" ? 1 : q === "medium" ? Math.min(this.pixelCap, phone ? 1.15 : 1.35) : this.pixelCap;
    this.renderer.setPixelRatio(Math.min(1.5, dpr));
    this.renderer.shadowMap.enabled = q !== "low";
    if (this.bloom) this.bloom.enabled = q === "high";
    if (this.sun) {
      this.sun.castShadow = q !== "low";
      const size = q === "high" ? 512 : 256;
      this.sun.shadow.mapSize.set(size, size);
    }
    this.resize();
  }

  fitDistance() {
    const aspect = this.camera.aspect || 1;
    const spanW = COLS * SPAN;
    const spanD = ROWS * SPAN;
    const vFov = THREE.MathUtils.degToRad(this.camera.fov);
    const hFov = 2 * Math.atan(Math.tan(vFov / 2) * aspect);
    const distH = (spanW * 0.72) / Math.tan(hFov / 2);
    const distV = (spanD * 0.92) / Math.tan(vFov / 2);
    const fit = Math.max(distH, distV) * (aspect < 0.75 ? 0.78 : aspect > 1.7 ? 0.52 : 0.64);
    return Math.max(14, Math.min(40, fit));
  }

  resize() {
    const w = this.canvas.clientWidth || window.innerWidth;
    const h = this.canvas.clientHeight || window.innerHeight;
    this.renderer.setSize(w, h, false);
    if (this.composer) this.composer.setSize(w, h);
    this.camera.aspect = w / Math.max(1, h);
    this.camera.updateProjectionMatrix();
    if (!this.userZoomed) this.goal.dist = this.fitDistance();
  }

  async addInstances(file, cells) {
    if (!cells.length) return;
    const gltf = await loadGLB(file);
    const mesh = firstMesh(gltf);
    if (!mesh) return;
    const geo = mesh.geometry;
    const mat = mesh.material.clone();
    if ("metalness" in mat) mat.metalness = 0.05;
    if ("roughness" in mat) mat.roughness = 0.86;
    const inst = new THREE.InstancedMesh(geo, mat, cells.length);
    inst.castShadow = false;
    inst.receiveShadow = true;
    const dummy = new THREE.Object3D();
    cells.forEach((cell, i) => {
      dummy.position.set(cell.x, cell.y || 0, cell.z);
      dummy.rotation.set(0, cell.rot || 0, 0);
      dummy.scale.setScalar(cell.scale || 1);
      dummy.updateMatrix();
      inst.setMatrixAt(i, dummy.matrix);
    });
    inst.instanceMatrix.needsUpdate = true;
    this.board.add(inst);
  }

  async addCliffBlocks(map) {
    const rocks = [];
    const w = COLS * SPAN;
    const d = ROWS * SPAN;
    const pushEdge = (x0, z0, x1, z1, nx, nz, count) => {
      for (let i = 0; i < count; i++) {
        const t = (i + 0.5) / count;
        const n = cliffNoise(x0 + (x1 - x0) * t * 1.4, z0 + (z1 - z0) * t * 1.4);
        rocks.push({
          x: x0 + (x1 - x0) * t + nx * 0.08,
          y: -1.15 - n * 0.45,
          z: z0 + (z1 - z0) * t + nz * 0.08,
          scale: 0.7 + n * 0.3,
          rot: Math.atan2(nx, nz) + n,
        });
      }
    };
    pushEdge(0.4, -0.05, w - 0.4, -0.05, 0, -1, 10);
    pushEdge(w + 0.05, 0.4, w + 0.05, d - 0.4, 1, 0, 6);
    pushEdge(w - 0.4, d + 0.05, 0.4, d + 0.05, 0, 1, 10);
    pushEdge(-0.05, d - 0.4, -0.05, 0.4, -1, 0, 6);
    await this.addInstances("/models/nature/rock_largeA.glb", rocks.filter((_, i) => i % 2 === 0));
    await this.addInstances("/models/nature/rock_largeB.glb", rocks.filter((_, i) => i % 2 === 1));
  }

  heightAt(c, r, tiles) {
    const t = tiles[r * COLS + c];
    if (pathish(t)) return 0;
    return 0.02 + ((c * 5 + r * 3) % 5) * 0.012;
  }

  async buildMap(tiles, map) {
    disposeGroup(this.board);
    this.occluders = [];
    this.pathPoints = [];
    this.tiles = tiles;
    const flowers = [];
    const rocks = [];
    const bushes = [];
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(COLS * SPAN, ROWS * SPAN, COLS * 2, ROWS * 2), grassMaterial(map));
    ground.rotation.x = -Math.PI / 2;
    ground.position.set(COLS * SPAN * 0.5, 0, ROWS * SPAN * 0.5);
    ground.receiveShadow = true;
    const pos = ground.geometry.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i) + COLS * SPAN * 0.5;
      const z = pos.getY(i) + ROWS * SPAN * 0.5;
      const c = Math.max(0, Math.min(COLS - 1, Math.floor(x / SPAN)));
      const r = Math.max(0, Math.min(ROWS - 1, Math.floor(z / SPAN)));
      pos.setZ(i, this.heightAt(c, r, tiles));
    }
    ground.geometry.computeVertexNormals();
    this.board.add(ground);

    for (let r = 0; r < ROWS; r++) {
      for (let c = 0; c < COLS; c++) {
        const t = tiles[r * COLS + c];
        const x = (c + 0.5) * SPAN;
        const z = (r + 0.5) * SPAN;
        const y = this.heightAt(c, r, tiles);
        if (pathish(t)) {
          this.pathPoints.push({ x, z });
        } else if (t === 0) {
          const n = (c * 7 + r * 11) % 9;
          if (n === 0) flowers.push({ x: x + 0.22, y: y, z: z - 0.18, scale: 0.55, file: ["flower_redA.glb", "flower_yellowA.glb", "flower_purpleA.glb", "flower_purpleB.glb"][(c + r) % 4] });
          if (n === 3) rocks.push({ x: x - 0.24, y: y, z: z + 0.16, scale: 0.45, file: (c + r) % 2 ? "rock_smallA.glb" : "rock_smallB.glb" });
          if (n === 5) bushes.push({ x: x + 0.18, y: y, z: z + 0.2, scale: 0.5, file: (c % 2) ? "plant_bush.glb" : "plant_bushDetailed.glb" });
        }
        if (t === 6 || t === 3) {
          const decor = await this.makeDecor(t, map, c, r);
          decor.position.set(x, y, z);
          this.board.add(decor);
          this.occluders.push(decor);
        }
      }
    }

    const road = buildRoadMesh(tiles, SPAN, map);
    if (road.mesh) this.board.add(road.mesh);
    this.pathPoints = cellCenters(orderPathCells(tiles), SPAN);
    this.heightAtWorld = (x, z) => {
      const c = Math.max(0, Math.min(COLS - 1, Math.floor(x / SPAN)));
      const r = Math.max(0, Math.min(ROWS - 1, Math.floor(z / SPAN)));
      return this.heightAt(c, r, tiles);
    };
    if (this.grid) this.scene.remove(this.grid);
    this.grid = makeBuildGrid(SPAN, COLS, ROWS, this.heightAtWorld);
    paintBuildGrid(this.grid, tiles, []);
    this.scene.add(this.grid);

    const flowerBuckets = new Map();
    for (const f of flowers) {
      if (!flowerBuckets.has(f.file)) flowerBuckets.set(f.file, []);
      flowerBuckets.get(f.file).push(f);
    }
    for (const [file, cells] of flowerBuckets) await this.addInstances(`/models/nature/${file}`, cells);
    const rockBuckets = new Map();
    for (const f of rocks) {
      if (!rockBuckets.has(f.file)) rockBuckets.set(f.file, []);
      rockBuckets.get(f.file).push(f);
    }
    for (const [file, cells] of rockBuckets) await this.addInstances(`/models/nature/${file}`, cells);
    const bushBuckets = new Map();
    for (const f of bushes) {
      if (!bushBuckets.has(f.file)) bushBuckets.set(f.file, []);
      bushBuckets.get(f.file).push(f);
    }
    for (const [file, cells] of bushBuckets) await this.addInstances(`/models/nature/${file}`, cells);

    this.board.add(buildCliffSkirt(map));
    await this.addCliffBlocks(map);
    await this.addGates(tiles, map);

    const fallModel = cloneScene(await loadGLB("/models/kenney/tile-river-waterfall.glb"));
    fallModel.position.set(COLS * SPAN * 0.72, -2.05, ROWS * SPAN + 0.42);
    fallModel.rotation.y = Math.PI;
    fallModel.scale.setScalar(1.35);
    this.board.add(fallModel);
    const fallModel2 = cloneScene(await loadGLB("/models/kenney/tile-river-waterfall.glb"));
    fallModel2.position.set(-0.38, -2.15, ROWS * SPAN * 0.38);
    fallModel2.rotation.y = Math.PI / 2;
    fallModel2.scale.setScalar(1.15);
    this.board.add(fallModel2);
    this.waterfall = null;
    this.waterfall2 = null;
    this.mist = [];
    for (let i = 0; i < 6; i++) {
      const puff = new THREE.Mesh(
        new THREE.SphereGeometry(0.28, 8, 6),
        new THREE.MeshBasicMaterial({ color: "#f4fbff", transparent: true, opacity: 0.35, depthWrite: false })
      );
      puff.position.set(COLS * SPAN * 0.38 + (i - 2.5) * 0.28, -2.6, ROWS * SPAN + 0.85);
      puff.userData.base = puff.position.y;
      this.board.add(puff);
      this.mist.push(puff);
    }

    this.userZoomed = false;
    this.goal.tx = COLS * SPAN * 0.5;
    this.goal.tz = ROWS * SPAN * 0.5;
    this.resize();
  }

  async makeDecor(tile, map, c, r) {
    let file = "tree_oak.glb";
    if (tile === 3) file = "rock_largeA.glb";
    else if (map === 1) file = (c + r) % 2 ? "cactus_tall.glb" : "tree_palmTall.glb";
    else if (map === 2) file = ["tree_pineTallA.glb", "tree_pineDefaultA.glb", "tree_pineRoundA.glb"][(c + r) % 3];
    else file = ["tree_oak.glb", "tree_default.glb", "tree_fat.glb", "tree_detailed.glb"][(c * 3 + r) % 4];
    if (tile === 3) file = (c + r) % 2 ? "rock_largeA.glb" : "rock_largeB.glb";
    const gltf = await loadGLB(`/models/nature/${file}`);
    const obj = cloneScene(gltf);
    obj.traverse((o) => {
      if (o.isMesh && o.material) {
        o.material.userData.owned = true;
        ditherMaterial(o.material);
      }
    });
    obj.scale.setScalar(tile === 3 ? 0.9 : 1.25);
    obj.userData.fade = 1;
    return obj;
  }

  async sync(world, dt) {
    await this.ready;
    const seenE = new Set();
    for (const e of world.enemies) {
      seenE.add(e.id);
      let actor = this.enemies[e.id];
      if (!actor) {
        const gltf = this.enemyGltf[e.kind] || this.enemyGltf[0];
        const root = cloneSkinned(gltf.scene);
        root.traverse((o) => {
          if (o.isMesh) {
            o.castShadow = true;
            o.receiveShadow = true;
          }
        });
        const mixer = new THREE.AnimationMixer(root);
        const flying = e.kind === 2 || e.kind === 5;
        const clipName = e.kind === 5 ? "Dragon_Flying" : e.kind === 2 ? "Bat_Flying" : "Walk";
        const clip = THREE.AnimationClip.findByName(gltf.animations, clipName) || gltf.animations[0];
        if (clip) mixer.clipAction(clip).play();
        root.scale.setScalar(1);
        normalizeFootprint(root, ENEMY_FOOTPRINT[e.kind] || 0.6, `enemy ${e.kind}`);
        seatOnGround(root);
        const tint = ["#3f8f3a", "#8a5a3a", "#6a4a78", "#7dcc62", "#d7e7f2", "#8d3d32"][e.kind] || "#ffffff";
        root.traverse((o) => {
          if (!o.isMesh || !o.material) return;
          const src = Array.isArray(o.material) ? o.material[0] : o.material;
          const mat = src.clone();
          if (mat.map) {
            mat.map = src.map;
            mat.color.set("#ffffff");
          } else if (mat.color) {
            mat.color.lerp(new THREE.Color(tint), 0.35);
          }
          if ("metalness" in mat) mat.metalness = 0.04;
          if ("roughness" in mat) mat.roughness = 0.78;
          o.material = mat;
          o.frustumCulled = true;
        });
        const bar = healthSprite();
        this.scene.add(bar);
        let shadow = null;
        if (flying) {
          shadow = new THREE.Mesh(
            new THREE.CircleGeometry(SPAN * (ENEMY_FOOTPRINT[e.kind] || 0.55) * 0.42, 18),
            new THREE.MeshBasicMaterial({ color: "#1a120c", transparent: true, opacity: 0.28, depthWrite: false })
          );
          shadow.rotation.x = -Math.PI / 2;
          this.scene.add(shadow);
        }
        actor = { root, mixer, bar, shadow, kind: e.kind, flying, foot: root.position.y };
        this.scene.add(root);
        this.enemies[e.id] = actor;
      }
      const nx = (e.rx ?? e.x) * SPAN;
      const nz = (e.ry ?? e.y) * SPAN;
      if (actor.prev) {
        const dx = nx - actor.prev.x;
        const dz = nz - actor.prev.z;
        if (dx * dx + dz * dz > 0.00001) actor.root.rotation.y = Math.atan2(dx, dz);
      }
      actor.prev = { x: nx, z: nz };
      const y = (actor.flying ? SPAN * 0.6 : 0.02) + (actor.foot || 0);
      actor.root.position.set(nx, y, nz);
      if (actor.shadow) actor.shadow.position.set(nx, 0.03, nz);
      actor.bar.position.set(nx, y + (e.kind === 5 ? 1.15 : 0.62), nz);
      actor.bar.userData.baseY = actor.bar.position.y;
      paintHealth(actor.bar, e.hp, e.max);
      actor.mixer.update(dt * (e.slow > 0 ? 0.7 : 1));
      const flash = e.flash > 0;
      const ice = new THREE.Color("#c5e4f2");
      actor.root.traverse((o) => {
        if (!o.isMesh || !o.material) return;
        if (o.material.color) {
          if (!o.userData.baseColor) o.userData.baseColor = o.material.color.clone();
          o.material.color.copy(o.userData.baseColor);
          if (e.slow > 0) o.material.color.lerp(ice, 0.28);
        }
        if (o.material.emissive) o.material.emissive.set(flash ? "#fff4d0" : e.slow > 0 ? "#163040" : "#000000");
      });
    }
    this.enemies.forEach((actor, id) => {
      if (!actor || seenE.has(id)) return;
      this.scene.remove(actor.root, actor.bar);
      if (actor.shadow) this.scene.remove(actor.shadow);
      this.enemies[id] = null;
    });
    const bars = this.enemies.filter(Boolean).map((actor) => actor.bar).sort((a, b) => a.position.x - b.position.x || a.position.z - b.position.z);
    for (let i = 0; i < bars.length; i++) {
      bars[i].position.y = bars[i].userData.baseY || bars[i].position.y;
      for (let j = 0; j < i; j++) {
        const dx = bars[i].position.x - bars[j].position.x;
        const dz = bars[i].position.z - bars[j].position.z;
        if (dx * dx + dz * dz < 0.55 && Math.abs(bars[i].position.y - bars[j].position.y) < 0.08) {
          bars[i].position.y = bars[j].position.y + 0.08;
        }
      }
    }

    const seenT = new Set();
    for (const t of world.towers) {
      seenT.add(t.id);
      let actor = this.towers.get(t.id);
      if (!actor || actor.tier !== t.tier || actor.kind !== t.kind) {
        if (actor) this.scene.remove(actor.root);
        actor = await this.makeTower(t);
        actor.born = performance.now();
        this.towers.set(t.id, actor);
        this.scene.add(actor.root);
        this.spawnDust(t.x * SPAN, t.y * SPAN);
      }
      const age = (performance.now() - (actor.born || 0)) / 1000;
      const pop = age < 0.35 ? 0.35 + 0.65 * Math.min(1, age / 0.35) : 1;
      actor.root.scale.setScalar((actor.fit || 1) * pop);
      actor.root.position.set(t.x * SPAN, actor.seat || 0.02, t.y * SPAN);
      if (actor.turret) actor.turret.rotation.y = -t.angle;
    }
    for (const [id, actor] of this.towers) {
      if (!seenT.has(id)) {
        this.scene.remove(actor.root);
        this.towers.delete(id);
      }
    }

    const shots = world.shots || [];
    if (!this.shotMesh) {
      this.shotMesh = new THREE.InstancedMesh(this.shotGeo, this.shotMats[0], 64);
      this.shotMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      this.shotMesh.frustumCulled = false;
      this.scene.add(this.shotMesh);
      this.shotDummy = new THREE.Object3D();
    }
    this.shotMesh.count = Math.min(64, shots.length);
    shots.forEach((s, i) => {
      if (i >= 64) return;
      const x = s.x * SPAN;
      const z = s.y * SPAN;
      this.shotDummy.position.set(x, 0.85, z);
      this.shotDummy.updateMatrix();
      this.shotMesh.setMatrixAt(i, this.shotDummy.matrix);
      const mesh = { position: this.shotDummy.position };
      if (!this.trails[i]) {
        const trail = new THREE.Mesh(
          new THREE.CylinderGeometry(0.03, 0.03, 1, 5),
          new THREE.MeshBasicMaterial({ color: "#ffe7a8", transparent: true, opacity: 0.7 })
        );
        this.scene.add(trail);
        this.trails[i] = trail;
      }
      const trail = this.trails[i];
      trail.visible = true;
      const tx = s.tx * SPAN;
      const tz = s.ty * SPAN;
      const dx = tx - x;
      const dz = tz - z;
      const len = Math.max(0.2, Math.hypot(dx, dz) * 0.35);
      trail.scale.set(1, len, 1);
      trail.position.set(x - dx * 0.08, 0.85, z - dz * 0.08);
      trail.lookAt(tx, 0.85, tz);
      trail.rotateX(Math.PI / 2);
    });
    if (this.shotMesh) this.shotMesh.instanceMatrix.needsUpdate = true;
    for (let i = shots.length; i < this.trails.length; i++) if (this.trails[i]) this.trails[i].visible = false;
    this.syncParticles(world.particles || []);
    this.syncFloats(world.floats || []);
  }

  syncParticles(particles) {
    if (!this.sparkGeo) {
      this.sparkGeo = new THREE.SphereGeometry(0.07, 6, 5);
      this.sparkMats = ["#ffe08a", "#f0c070", "#ff8a3a", "#9ad7ff", "#fff4c8", "#c5e8f6", "#c9a36a"].map((color) => (
        new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.9, depthWrite: false })
      ));
      this.sparks = [];
    }
    while (this.sparks.length < particles.length) {
      const mesh = new THREE.Mesh(this.sparkGeo, this.sparkMats[0]);
      this.scene.add(mesh);
      this.sparks.push(mesh);
    }
    this.sparks.forEach((mesh, i) => {
      const p = particles[i];
      mesh.visible = !!p;
      if (!p) return;
      mesh.material = this.sparkMats[p.kind] || this.sparkMats[0];
      mesh.position.set(p.x * SPAN, 0.35 + p.life * 0.4, p.y * SPAN);
      const s = (p.kind === 5 ? 0.22 : Math.max(0.35, (p.size || 4) / 8)) * Math.max(0.2, p.life * 2);
      mesh.scale.setScalar(s);
      mesh.material.opacity = Math.max(0.15, Math.min(0.95, p.life * 2));
    });
  }

  syncFloats(floats) {
    while (this.nums.length < floats.length) {
      const canvas = document.createElement("canvas");
      canvas.width = 128;
      canvas.height = 64;
      const tex = new THREE.CanvasTexture(canvas);
      const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false }));
      sprite.scale.set(1.1, 0.55, 1);
      sprite.userData.canvas = canvas;
      this.scene.add(sprite);
      this.nums.push(sprite);
    }
    floats.forEach((f, i) => {
      const sprite = this.nums[i];
      const canvas = sprite.userData.canvas;
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, 128, 64);
      ctx.font = "700 36px Nunito, sans-serif";
      ctx.textAlign = "center";
      ctx.fillStyle = f.kind === 1 ? "#ffe08a" : "#fff6e4";
      ctx.strokeStyle = "#3a2414";
      ctx.lineWidth = 6;
      const label = `${f.value}`;
      ctx.strokeText(label, 64, 44);
      ctx.fillText(label, 64, 44);
      sprite.material.map.needsUpdate = true;
      sprite.visible = true;
      sprite.position.set(f.x * SPAN, 1.3 + (1 - f.life) * 0.8, f.y * SPAN);
      sprite.material.opacity = Math.max(0, Math.min(1, f.life * 2));
    });
    for (let i = floats.length; i < this.nums.length; i++) this.nums[i].visible = false;
  }

  setShake(amount) {
    if (!this.shakeEnabled) {
      this.shake = 0;
      this.shakeAge = 0;
      return;
    }
    const next = Math.min(0.04, Math.max(0, amount || 0));
    if (next > this.shake) {
      this.shake = next;
      this.shakeAge = 0;
    }
  }

  spawnDust(x, z) {
    if (!this.dustGeo) {
      this.dustGeo = new THREE.SphereGeometry(0.12, 6, 6);
      this.dustMat = new THREE.MeshBasicMaterial({ color: "#d8c3a0", transparent: true, opacity: 0.7 });
    }
    for (let i = 0; i < 8; i++) {
      let puff = this.dustPool?.pop();
      if (!puff) puff = new THREE.Mesh(this.dustGeo, this.dustMat.clone());
      puff.visible = true;
      puff.position.set(x + (Math.random() - 0.5) * 0.6, 0.15, z + (Math.random() - 0.5) * 0.6);
      puff.scale.setScalar(1);
      puff.material.opacity = 0.7;
      puff.userData.life = 0.45;
      this.scene.add(puff);
      this.dust.push(puff);
    }
  }

  async makeTower(t) {
    const root = new THREE.Group();
    const baseFile = t.kind === 1 ? "tower-square-bottom-a.glb" : "tower-round-bottom-a.glb";
    root.add(cloneScene(await loadGLB(`/models/kenney/${baseFile}`)));
    if (t.tier >= 1) {
      const mid = cloneScene(await loadGLB(`/models/kenney/${t.kind === 1 ? "tower-square-middle-b.glb" : "tower-round-middle-a.glb"}`));
      mid.position.y = 1.05;
      root.add(mid);
    }
    if (t.tier >= 2) {
      const topName = t.kind === 2 ? "tower-round-crystals.glb" : "tower-round-roof-a.glb";
      const top = cloneScene(await loadGLB(`/models/kenney/${topName}`));
      top.position.y = 2.05;
      root.add(top);
    }
    const weaponName = ["weapon-turret.glb", "weapon-cannon.glb", "detail-crystal.glb", "weapon-ballista.glb", "wood-structure-high.glb"][t.kind];
    const turret = cloneScene(await loadGLB(`/models/kenney/${weaponName}`));
    turret.position.y = 1.15 + t.tier * 0.72;
    root.add(turret);
    root.scale.setScalar(1);
    normalizeFootprint(root, TOWER_FOOTPRINT, `tower ${t.kind}`);
    seatOnGround(root);
    return { root, turret, kind: t.kind, tier: t.tier, fit: root.scale.x, seat: root.position.y };
  }

  async addGates(tiles, map) {
    const cells = orderPathCells(tiles);
    if (cells.length < 2) return;
    const place = async (cell, toward, file, scaleTiles) => {
      const gltf = await loadGLB(`/models/kenney/${file}`);
      const root = cloneScene(gltf);
      root.scale.setScalar(1);
      normalizeFootprint(root, scaleTiles, file);
      seatOnGround(root);
      const x = (cell[0] + 0.5) * SPAN;
      const z = (cell[1] + 0.5) * SPAN;
      root.position.x = x;
      root.position.z = z;
      root.rotation.y = Math.atan2(toward[0] - cell[0], toward[1] - cell[1]);
      this.board.add(root);
    };
    const spawnFile = map === 2 ? "snow-tile-spawn.glb" : "tile-spawn.glb";
    const gateFile = map === 2 ? "snow-wood-structure.glb" : "wood-structure-high.glb";
    await place(cells[0], cells[1], spawnFile, 0.95);
    await place(cells[cells.length - 1], cells[cells.length - 2], gateFile, 0.9);
  }

  clampTarget() {
    this.goal.tx = Math.max(1.5, Math.min(COLS * SPAN - 1.5, this.goal.tx));
    this.goal.tz = Math.max(1.2, Math.min(ROWS * SPAN - 1.2, this.goal.tz));
    this.goal.pitch = Math.max(0.48, Math.min(1.22, this.goal.pitch));
    this.goal.dist = Math.max(9, Math.min(38, this.goal.dist));
  }

  nudgePan(dx, dz) {
    this.goal.tx += dx;
    this.goal.tz += dz;
    this.clampTarget();
  }

  placeCamera() {
    const cp = Math.cos(this.pitch);
    this.camera.position.set(
      this.target.x + Math.sin(this.yaw) * cp * this.dist,
      this.target.y + Math.sin(this.pitch) * this.dist,
      this.target.z + Math.cos(this.yaw) * cp * this.dist
    );
    this.camera.lookAt(this.target);
    this.camera.updateMatrixWorld();
  }

  snapCamera() {
    this.yaw = this.goal.yaw;
    this.pitch = this.goal.pitch;
    this.dist = this.goal.dist;
    this.target.x = this.goal.tx;
    this.target.z = this.goal.tz;
    this.placeCamera();
  }

  panWorld(dx, dz) {
    this.goal.tx += dx;
    this.goal.tz += dz;
    this.clampTarget();
    this.target.x = this.goal.tx;
    this.target.z = this.goal.tz;
    this.placeCamera();
  }

  groundWorld(clientX, clientY) {
    const hit = this.groundHit(clientX, clientY);
    if (!hit) return null;
    return { x: hit.x * SPAN, z: hit.z * SPAN };
  }

  fling(vx, vz) {
    const speed = Math.hypot(vx, vz);
    const cap = 18;
    const scale = speed > cap ? cap / speed : 1;
    this.vel.tx = vx * scale;
    this.vel.tz = vz * scale;
  }

  updateCamera(dt) {
    if (!this.dragging && Math.hypot(this.vel.tx, this.vel.tz) > 0.02) {
      this.goal.tx += this.vel.tx * dt;
      this.goal.tz += this.vel.tz * dt;
      const damp = Math.pow(0.08, dt);
      this.vel.tx *= damp;
      this.vel.tz *= damp;
      this.clampTarget();
    }
    const k = this.dragging ? 1 : 1 - Math.pow(0.0008, dt);
    this.yaw += (this.goal.yaw - this.yaw) * k;
    this.pitch += (this.goal.pitch - this.pitch) * k;
    this.dist += (this.goal.dist - this.dist) * k;
    this.target.x += (this.goal.tx - this.target.x) * k;
    this.target.z += (this.goal.tz - this.target.z) * k;
    this.placeCamera();
    if (this.shakeEnabled && this.shake > 0.002 && this.shakeAge < 0.15) {
      this.shakeAge += dt;
      const fade = Math.max(0, 1 - this.shakeAge / 0.15);
      const amp = this.shake * fade;
      this.camera.position.x += (Math.random() - 0.5) * amp;
      this.camera.position.y += (Math.random() - 0.5) * amp * 0.35;
      this.shake *= Math.pow(0.0008, dt);
    } else {
      this.shake = 0;
      this.shakeAge = 0;
    }
  }

  blocks(cam, tx, tz, ox, oz) {
    const vx = tx - cam.x;
    const vz = tz - cam.z;
    const wx = ox - cam.x;
    const wz = oz - cam.z;
    const vv = vx * vx + vz * vz;
    const u = vv > 0 ? (wx * vx + wz * vz) / vv : 0;
    if (u < 0.08 || u > 0.96) return false;
    const px = cam.x + vx * u;
    const pz = cam.z + vz * u;
    return (px - ox) ** 2 + (pz - oz) ** 2 < 0.85;
  }

  fadeOccluders(world) {
    const cam = this.camera.position;
    const hidden = new Set();
    for (const obj of this.occluders) {
      let hide = false;
      for (const e of world.enemies) {
        if (this.blocks(cam, e.x * SPAN, e.y * SPAN, obj.position.x, obj.position.z)) hide = true;
      }
      if (!hide) {
        for (const p of this.pathPoints) {
          const near = (p.x - obj.position.x) ** 2 + (p.z - obj.position.z) ** 2 < 1.3;
          if (near && this.blocks(cam, p.x, p.z, obj.position.x, obj.position.z)) { hide = true; break; }
        }
      }
      const want = hide ? 0.16 : 1;
      obj.userData.fade += (want - obj.userData.fade) * 0.22;
      obj.traverse((o) => {
        if (o.isMesh && o.material) {
          o.material.opacity = obj.userData.fade;
          o.material.depthWrite = obj.userData.fade > 0.55;
        }
      });
    }
    return hidden;
  }

  groundHit(clientX, clientY) {
    const rect = this.canvas.getBoundingClientRect();
    const cssX = clientX - rect.left;
    const cssY = clientY - rect.top;
    const ndc = new THREE.Vector2(
      (cssX / Math.max(1, rect.width)) * 2 - 1,
      -(cssY / Math.max(1, rect.height)) * 2 + 1
    );
    const ray = new THREE.Raycaster();
    ray.setFromCamera(ndc, this.camera);
    const plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
    const hit = new THREE.Vector3();
    if (!ray.ray.intersectPlane(plane, hit)) return null;
    return { x: hit.x / SPAN, z: hit.z / SPAN, col: Math.floor(hit.x / SPAN), row: Math.floor(hit.z / SPAN) };
  }

  render(dt, world) {
    this.updateCamera(dt);
    if (world) this.fadeOccluders(world);
    for (let i = this.dust.length - 1; i >= 0; i--) {
      const puff = this.dust[i];
      puff.userData.life -= dt;
      puff.position.y += dt * 0.6;
      puff.material.opacity = Math.max(0, puff.userData.life * 1.4);
      puff.scale.addScalar(dt * 1.4);
      if (puff.userData.life <= 0) {
        this.scene.remove(puff);
        this.dust.splice(i, 1);
        this.dustPool = this.dustPool || [];
        this.dustPool.push(puff);
      }
    }
    if (this.water) this.water.position.y = -1.85 + Math.sin(performance.now() / 900) * 0.04;
    if (this.sky) this.sky.position.copy(this.camera.position);
    if (this.waterfall) this.waterfall.material.opacity = 0.62 + Math.sin(performance.now() / 180) * 0.1;
    if (this.waterfall2) this.waterfall2.material.opacity = 0.5 + Math.sin(performance.now() / 160 + 1) * 0.12;
    const mistT = performance.now() / 700;
    for (let i = 0; i < this.mist.length; i++) {
      const puff = this.mist[i];
      puff.position.y = puff.userData.base + Math.sin(mistT + i) * 0.18;
      puff.material.opacity = 0.22 + Math.sin(mistT * 1.4 + i) * 0.1;
    }
    if (this.clouds) this.clouds.position.x = Math.sin(performance.now() / 8000) * 1.4;
    const sway = performance.now() / 1000;
    for (const obj of this.occluders) obj.rotation.z = Math.sin(sway * 1.15 + obj.position.x) * 0.025;
    pulseRange(this.ring, sway);
    fadeBuildGrid(this.grid, dt);
    window.__draws = this.renderer.info.render.calls;
    if (this.quality === "high" && this.composer) this.composer.render();
    else this.renderer.render(this.scene, this.camera);
    this.frames++;
    this.fpsTime += dt;
    if (this.fpsTime >= 0.5) {
      this.fps = this.frames / this.fpsTime;
      this.frames = 0;
      this.fpsTime = 0;
      if (this.fps < 50 && this.quality === "high") this.setQuality("medium");
      else if (this.fps < 42 && this.quality === "medium") this.setQuality("low");
      else if (this.fps > 58 && this.quality === "low") this.setQuality("medium");
      else if (this.fps > 58 && this.quality === "medium" && !matchMedia("(max-width: 820px)").matches) this.setQuality("high");
      if (this.fps < 45) this.renderer.setPixelRatio(Math.max(1, this.renderer.getPixelRatio() * 0.9));
      else if (this.fps > 58) this.renderer.setPixelRatio(Math.min(this.pixelCap, this.renderer.getPixelRatio() * 1.04));
    }
  }

  screenOf(col, row) {
    const v = new THREE.Vector3((col + 0.5) * SPAN, 0.02, (row + 0.5) * SPAN).project(this.camera);
    const rect = this.canvas.getBoundingClientRect();
    return {
      x: (v.x * 0.5 + 0.5) * rect.width + rect.left,
      y: (-v.y * 0.5 + 0.5) * rect.height + rect.top,
    };
  }

  clearMarks() {
    this.rangeKey = "";
    if (this.ghost) {
      this.scene.remove(this.ghost);
      this.ghost = null;
    }
    if (this.ring) {
      this.scene.remove(this.ring);
      this.ring = null;
    }
    setBuildGridTarget(this.grid, false);
  }

  setBuildGrid(on) {
    setBuildGridTarget(this.grid, on);
  }

  syncBuildGrid(tiles, towers) {
    paintBuildGrid(this.grid, tiles, towers);
  }

  showRange(col, row, range, tiles) {
    if (this.ring) this.scene.remove(this.ring);
    const heightAt = this.heightAtWorld || (() => 0.02);
    this.ring = makeRangeOverlay(col, row, range, tiles, SPAN, heightAt);
    this.scene.add(this.ring);
  }

  async setGhost(kind, col, row, valid, range, tiles) {
    this.showRange(col, row, range, tiles);
    const root = new THREE.Group();
    const base = cloneScene(await loadGLB(`/models/kenney/${kind === 1 ? "tower-square-bottom-a.glb" : "tower-round-bottom-a.glb"}`));
    const weapon = ["weapon-turret.glb", "weapon-cannon.glb", "detail-crystal.glb", "weapon-ballista.glb", "wood-structure-high.glb"][kind];
    const gun = cloneScene(await loadGLB(`/models/kenney/${weapon}`));
    gun.position.y = 1.05;
    root.add(base, gun);
    root.scale.setScalar(0.48);
    root.position.set((col + 0.5) * SPAN, 0.02, (row + 0.5) * SPAN);
    const tint = new THREE.Color(valid ? "#7dcc62" : "#d4533e");
    root.traverse((o) => {
      if (o.isMesh && o.material) {
        o.material = o.material.clone();
        o.material.transparent = true;
        o.material.opacity = 0.72;
        if (o.material.color) o.material.color.lerp(tint, 0.55);
        if (o.material.emissive) o.material.emissive.copy(tint);
      }
    });
    if (this.ghost) this.scene.remove(this.ghost);
    this.ghost = root;
    this.scene.add(root);
  }
}

export async function startDiorama(canvas) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.25));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 40);
  camera.position.set(5.2, 3.4, 6.2);
  camera.lookAt(0, 0.2, 0);
  scene.add(new THREE.HemisphereLight("#ffe6c2", "#4d6a45", 1.1));
  const sun = new THREE.DirectionalLight("#ffd2a0", 1.5);
  sun.position.set(-4, 8, 3);
  scene.add(sun);
  const ground = new THREE.Mesh(new THREE.CylinderGeometry(3.4, 2.2, 1.6, 22), new THREE.MeshStandardMaterial({ color: "#6aa344", roughness: 0.9 }));
  ground.position.y = -0.8;
  scene.add(ground);
  const cliff = cloneScene(await loadGLB("/models/nature/cliff_large_rock.glb"));
  cliff.position.set(0.1, -1.5, 2.2);
  cliff.scale.setScalar(1.8);
  scene.add(cliff);
  const tower = cloneScene(await loadGLB("/models/kenney/tower-round-bottom-a.glb"));
  tower.scale.setScalar(0.7);
  tower.position.set(-0.7, 0, 0.15);
  scene.add(tower);
  const gun = cloneScene(await loadGLB("/models/kenney/weapon-turret.glb"));
  gun.scale.setScalar(0.7);
  gun.position.set(-0.7, 0.85, 0.15);
  scene.add(gun);
  const tree = cloneScene(await loadGLB("/models/nature/tree_oak.glb"));
  tree.position.set(1.35, 0, -0.35);
  tree.scale.setScalar(1.15);
  scene.add(tree);
  const pine = cloneScene(await loadGLB("/models/nature/tree_pineTallA.glb"));
  pine.position.set(-1.6, 0, -0.8);
  scene.add(pine);
  const resize = () => {
    const w = canvas.clientWidth || window.innerWidth;
    const h = canvas.clientHeight || window.innerHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / Math.max(1, h);
    camera.updateProjectionMatrix();
  };
  resize();
  window.addEventListener("resize", resize);
  const clock = new THREE.Clock();
  const tick = () => {
    if (canvas.dataset.stop) return;
    const t = clock.getElapsedTime();
    camera.position.x = Math.sin(t * 0.15) * 7;
    camera.position.z = Math.cos(t * 0.15) * 7;
    camera.lookAt(0, 0.3, 0);
    renderer.render(scene, camera);
    requestAnimationFrame(tick);
  };
  tick();
}

export async function portrait(canvas, kind, isEnemy) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setSize(canvas.width, canvas.height, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 20);
  camera.position.set(1.6, 1.3, 2.2);
  camera.lookAt(0, 0.6, 0);
  scene.add(new THREE.HemisphereLight("#ffe6c2", "#3d5a40", 1.1));
  const sun = new THREE.DirectionalLight("#ffd2a0", 1.4);
  sun.position.set(-2, 4, 2);
  scene.add(sun);
  let root;
  let mixer = null;
  if (isEnemy) {
    const names = ["runner", "brute", "wisp", "splitter", "mender", "boss"];
    const gltf = await loadGLB(`/models/enemies/${names[kind]}.glb`);
    root = cloneSkinned(gltf.scene);
    mixer = new THREE.AnimationMixer(root);
    const clip = gltf.animations.find((a) => /Walk|Flying|Idle/.test(a.name)) || gltf.animations[0];
    if (clip) mixer.clipAction(clip).play();
    root.scale.setScalar(kind === 5 ? 0.7 : 0.85);
  } else {
    root = new THREE.Group();
    const base = cloneScene(await loadGLB(`/models/kenney/${kind === 1 ? "tower-square-bottom-a.glb" : "tower-round-bottom-a.glb"}`));
    const weapon = ["weapon-turret.glb", "weapon-cannon.glb", "detail-crystal.glb", "weapon-ballista.glb", "wood-structure-high.glb"][kind];
    const gun = cloneScene(await loadGLB(`/models/kenney/${weapon}`));
    const baseBox = new THREE.Box3().setFromObject(base);
    const gunBox = new THREE.Box3().setFromObject(gun);
    gun.position.y = baseBox.max.y - gunBox.min.y;
    root.add(base, gun);
    root.scale.setScalar(0.42);
    root.position.y = -0.15;
  }
  scene.add(root);
  const clock = new THREE.Clock();
  let alive = true;
  const tick = () => {
    if (!alive) return;
    const dt = clock.getDelta();
    root.rotation.y += dt * 0.8;
    if (mixer) mixer.update(dt);
    renderer.render(scene, camera);
    requestAnimationFrame(tick);
  };
  tick();
  return () => { alive = false; renderer.dispose(); };
}
