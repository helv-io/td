import * as THREE from "three";
import { GLTFLoader } from "./vendor/addons/loaders/GLTFLoader.js";
import { clone as cloneSkinned } from "./vendor/addons/utils/SkeletonUtils.js";
import { mergeGeometries } from "./vendor/addons/utils/BufferGeometryUtils.js";
import { EffectComposer } from "./vendor/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "./vendor/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "./vendor/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "./vendor/addons/postprocessing/OutputPass.js";

const COLS = 16;
const ROWS = 10;
const SPAN = 1.02;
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
  const color = map === 2 ? "#e7eef4" : map === 1 ? "#d2ae6a" : "#6aa344";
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
  sprite.scale.set(0.72, 0.1, 1);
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
  canvas.width = 96;
  canvas.height = 96;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setSize(96, 96, false);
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
  const url = canvas.toDataURL("image/png");
  renderer.dispose();
  return url;
}

export class Board {
  constructor(canvas) {
    this.canvas = canvas;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, powerPreference: "high-performance" });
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
      new THREE.MeshStandardMaterial({ color: "#9fe7ff", emissive: "#4aa0c8", emissiveIntensity: 0.5 }),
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
    const dpr = q === "low" ? 1 : q === "medium" ? Math.min(devicePixelRatio, phone ? 1.15 : 1.35) : Math.min(devicePixelRatio, 1.5);
    this.renderer.setPixelRatio(dpr);
    this.renderer.shadowMap.enabled = q !== "low";
    if (this.bloom) this.bloom.enabled = q === "high";
    if (this.sun) {
      this.sun.castShadow = q !== "low";
      const size = q === "high" ? 1024 : 512;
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
    const fit = Math.max(distH, distV) * (aspect < 0.75 ? 0.92 : aspect > 1.7 ? 0.62 : 0.74);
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

  heightAt(c, r, tiles) {
    const t = tiles[r * COLS + c];
    if (pathish(t)) return 0;
    return 0.04 + ((c * 5 + r * 3) % 5) * 0.035;
  }

  async buildMap(tiles, map) {
    disposeGroup(this.board);
    this.occluders = [];
    this.pathPoints = [];
    this.tiles = tiles;
    const flowers = [];
    const rocks = [];
    const bushes = [];
    const pathMat = new THREE.MeshStandardMaterial({
      color: map === 2 ? "#d9c7a4" : map === 1 ? "#c49658" : "#b8884c",
      roughness: 1,
    });
    const linkGeo = new THREE.BoxGeometry(SPAN * 1.02, 0.06, 0.62);
    const padGeo = new THREE.CircleGeometry(0.58, 14);
    const pathGeos = [];
    const stamp = (geo, x, y, z, rotY = 0) => {
      const g = geo.clone();
      const m = new THREE.Matrix4();
      const q = new THREE.Quaternion().setFromEuler(geo === padGeo ? new THREE.Euler(-Math.PI / 2, 0, 0) : new THREE.Euler(0, rotY, 0));
      m.compose(new THREE.Vector3(x, y, z), q, new THREE.Vector3(1, 1, 1));
      g.applyMatrix4(m);
      pathGeos.push(g);
    };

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
          stamp(padGeo, x, 0.22, z);
          const mask = pathMask(tiles, c, r);
          if (mask & 2) stamp(linkGeo, x + SPAN * 0.5, 0.21, z, 0);
          if (mask & 4) stamp(linkGeo, x, 0.21, z + SPAN * 0.5, Math.PI / 2);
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

    if (pathGeos.length) {
      const merged = mergeGeometries(pathGeos, false);
      const pathMesh = new THREE.Mesh(merged, pathMat);
      pathMesh.receiveShadow = true;
      this.board.add(pathMesh);
    }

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

    const cliffColor = map === 2 ? "#c5d0da" : map === 1 ? "#b08968" : "#8d7a68";
    const body = new THREE.Mesh(
      new THREE.BoxGeometry(COLS * SPAN + 0.2, 2.1, ROWS * SPAN + 0.2),
      new THREE.MeshStandardMaterial({ color: cliffColor, roughness: 0.95 })
    );
    body.position.set(COLS * SPAN * 0.5, -1.15, ROWS * SPAN * 0.5);
    body.receiveShadow = true;
    body.castShadow = true;
    this.board.add(body);

    const cliff = await loadGLB("/models/nature/cliff_block_rock.glb");
    const rim = [];
    for (let c = 0; c < COLS; c++) {
      rim.push({ x: (c + 0.5) * SPAN, y: -1.15, z: -0.7, scale: 1.05, rot: 0 });
      rim.push({ x: (c + 0.5) * SPAN, y: -1.15, z: ROWS * SPAN + 0.7, scale: 1.05, rot: Math.PI });
    }
    for (let r = 0; r < ROWS; r++) {
      rim.push({ x: -0.7, y: -1.15, z: (r + 0.5) * SPAN, scale: 1.05, rot: Math.PI / 2 });
      rim.push({ x: COLS * SPAN + 0.7, y: -1.15, z: (r + 0.5) * SPAN, scale: 1.05, rot: -Math.PI / 2 });
    }
    const cliffMesh = firstMesh(cliff);
    if (cliffMesh) {
      const mat = cliffMesh.material.clone();
      if ("metalness" in mat) mat.metalness = 0.04;
      if ("roughness" in mat) mat.roughness = 0.9;
      if (map === 1 && mat.color) mat.color.offsetHSL(0.04, 0.1, -0.02);
      if (map === 2 && mat.color) mat.color.offsetHSL(0.05, -0.2, 0.12);
      const inst = new THREE.InstancedMesh(cliffMesh.geometry, mat, rim.length);
      inst.castShadow = true;
      inst.receiveShadow = true;
      const dummy = new THREE.Object3D();
      rim.forEach((cell, i) => {
        const h = 1.45 + ((cell.x * 3 + cell.z * 5) % 4) * 0.28;
        dummy.position.set(cell.x, cell.y, cell.z);
        dummy.rotation.set(0, cell.rot, 0);
        dummy.scale.set(1.2, h, 1.2);
        dummy.updateMatrix();
        inst.setMatrixAt(i, dummy.matrix);
      });
      this.board.add(inst);
    }

    const fallModel = cloneScene(await loadGLB("/models/kenney/tile-river-waterfall.glb"));
    fallModel.position.set(COLS * SPAN - 0.4, -1.6, ROWS * SPAN + 0.2);
    fallModel.scale.setScalar(1.3);
    this.board.add(fallModel);
    const fall = new THREE.Mesh(
      new THREE.PlaneGeometry(1.3, 2.6),
      new THREE.MeshStandardMaterial({ color: "#e7f7ff", transparent: true, opacity: 0.78, roughness: 0.15, metalness: 0.05 })
    );
    fall.position.set(COLS * SPAN - 0.2, -1.5, ROWS * SPAN + 0.85);
    this.waterfall = fall;
    this.board.add(fall);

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
        const scale = e.kind === 5 ? 1.9 : e.kind === 1 ? 1.45 : 1.2;
        root.scale.setScalar(scale);
        const tint = ["#3f8f3a", "#8a5a3a", "#6a4a78", "#7dcc62", "#d7e7f2", "#8d3d32"][e.kind] || "#ffffff";
        root.traverse((o) => {
          if (o.isMesh && o.material && o.material.color) {
            o.material = o.material.clone();
            o.material.color.lerp(new THREE.Color(tint), 0.28);
          }
        });
        const bar = healthSprite();
        this.scene.add(bar);
        const sil = cloneSkinned(root);
        sil.traverse((o) => {
          if (o.isMesh) {
            o.material = new THREE.MeshBasicMaterial({
              color: "#fff4d2", transparent: true, opacity: 0, depthTest: false, depthWrite: false,
            });
            o.renderOrder = 3;
          }
        });
        actor = { root, mixer, sil, bar, kind: e.kind, flying };
        this.scene.add(root, sil);
        this.enemies[e.id] = actor;
      }
      const nx = e.x * SPAN;
      const nz = e.y * SPAN;
      if (actor.prev) {
        const dx = nx - actor.prev.x;
        const dz = nz - actor.prev.z;
        if (dx * dx + dz * dz > 0.00001) actor.root.rotation.y = Math.atan2(dx, dz);
      }
      actor.prev = { x: nx, z: nz };
      const y = actor.flying ? 0.85 : 0.06;
      actor.root.position.set(nx, y, nz);
      actor.sil.position.copy(actor.root.position);
      actor.bar.position.set(nx, y + (e.kind === 5 ? 2.6 : 1.7), nz);
      paintHealth(actor.bar, e.hp, e.max);
      actor.sil.rotation.y = actor.root.rotation.y;
      actor.mixer.update(dt * (e.slow > 0 ? 0.55 : 1));
      const flash = e.flash > 0;
      actor.root.traverse((o) => {
        if (o.isMesh && o.material && o.material.emissive) o.material.emissive.set(flash ? "#fff4d0" : "#000000");
      });
    }
    this.enemies.forEach((actor, id) => {
      if (!actor || seenE.has(id)) return;
      this.scene.remove(actor.root, actor.sil, actor.bar);
      this.enemies[id] = null;
    });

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
      actor.root.scale.setScalar(0.48 * pop);
      actor.root.position.set(t.x * SPAN, 0.02, t.y * SPAN);
      if (actor.turret) actor.turret.rotation.y = -t.angle;
    }
    for (const [id, actor] of this.towers) {
      if (!seenT.has(id)) {
        this.scene.remove(actor.root);
        this.towers.delete(id);
      }
    }

    const shots = world.shots || [];
    while (this.shots.length < shots.length) {
      const mesh = new THREE.Mesh(this.shotGeo, this.shotMats[0]);
      this.scene.add(mesh);
      this.shots.push(mesh);
    }
    this.shots.forEach((mesh, i) => {
      const s = shots[i];
      mesh.visible = !!s;
      if (!s) return;
      mesh.material = this.shotMats[s.kind] || this.shotMats[0];
      const x = s.x * SPAN;
      const z = s.y * SPAN;
      mesh.position.set(x, 0.85, z);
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
    for (let i = shots.length; i < this.trails.length; i++) if (this.trails[i]) this.trails[i].visible = false;
  }

  spawnDust(x, z) {
    for (let i = 0; i < 8; i++) {
      const puff = new THREE.Mesh(
        new THREE.SphereGeometry(0.12, 6, 6),
        new THREE.MeshBasicMaterial({ color: "#d8c3a0", transparent: true, opacity: 0.7 })
      );
      puff.position.set(x + (Math.random() - 0.5) * 0.6, 0.15, z + (Math.random() - 0.5) * 0.6);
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
    root.scale.setScalar(0.48);
    return { root, turret, kind: t.kind, tier: t.tier };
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
    return (px - ox) ** 2 + (pz - oz) ** 2 < 0.38;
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
    world.enemies.forEach((e) => {
      const actor = this.enemies[e.id];
      if (!actor) return;
      let covered = false;
      for (const obj of this.occluders) {
        if (this.blocks(cam, e.x * SPAN, e.y * SPAN, obj.position.x, obj.position.z)) covered = true;
      }
      actor.sil.traverse((o) => {
        if (o.isMesh) o.material.opacity = covered ? 0.28 : 0;
      });
    });
    return hidden;
  }

  groundHit(clientX, clientY) {
    const rect = this.canvas.getBoundingClientRect();
    const ndc = new THREE.Vector2(
      ((clientX - rect.left) / rect.width) * 2 - 1,
      -((clientY - rect.top) / rect.height) * 2 + 1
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
      }
    }
    if (this.water) this.water.position.y = -1.85 + Math.sin(performance.now() / 900) * 0.04;
    if (this.sky) this.sky.position.copy(this.camera.position);
    if (this.waterfall) this.waterfall.material.opacity = 0.62 + Math.sin(performance.now() / 180) * 0.1;
    window.__draws = this.renderer.info.render.calls;
    if (this.quality === "high" && this.composer) this.composer.render();
    else this.renderer.render(this.scene, this.camera);
    this.frames++;
    this.fpsTime += dt;
    if (this.fpsTime >= 0.5) {
      this.fps = this.frames / this.fpsTime;
      this.frames = 0;
      this.fpsTime = 0;
      if (this.fps < 48 && this.quality === "high") this.setQuality("medium");
      else if (this.fps < 40 && this.quality === "medium") this.setQuality("low");
    }
  }

  screenOf(col, row) {
    const v = new THREE.Vector3((col + 0.5) * SPAN, 0.8, (row + 0.5) * SPAN).project(this.camera);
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
    if (this.cover) {
      this.scene.remove(this.cover);
      this.cover = null;
    }
  }

  showRange(col, row, range, tiles) {
    if (this.ring) this.scene.remove(this.ring);
    if (this.cover) this.scene.remove(this.cover);
    this.ring = null;
    this.cover = null;
    const radius = (range / 64) * SPAN;
    const x = (col + 0.5) * SPAN;
    const z = (row + 0.5) * SPAN;
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(radius * 0.96, radius, 48),
      new THREE.MeshBasicMaterial({ color: "#f0d36a", transparent: true, opacity: 0.85, side: THREE.DoubleSide })
    );
    ring.rotation.x = -Math.PI / 2;
    ring.position.set(x, 0.08, z);
    this.ring = ring;
    this.scene.add(ring);
    const cover = new THREE.Group();
    for (let r = 0; r < ROWS; r++) {
      for (let c = 0; c < COLS; c++) {
        if (!pathish(tiles[r * COLS + c])) continue;
        const px = (c + 0.5) * SPAN;
        const pz = (r + 0.5) * SPAN;
        if (Math.hypot(px - x, pz - z) > radius) continue;
        const mark = new THREE.Mesh(
          new THREE.CircleGeometry(0.28, 12),
          new THREE.MeshBasicMaterial({ color: "#ffe08a", transparent: true, opacity: 0.55 })
        );
        mark.rotation.x = -Math.PI / 2;
        mark.position.set(px, 0.07, pz);
        cover.add(mark);
      }
    }
    this.cover = cover;
    this.scene.add(cover);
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
  camera.position.set(6, 4.2, 7);
  camera.lookAt(0, 0.4, 0);
  scene.add(new THREE.HemisphereLight("#ffe6c2", "#4d6a45", 1.1));
  const sun = new THREE.DirectionalLight("#ffd2a0", 1.5);
  sun.position.set(-4, 8, 3);
  scene.add(sun);
  const ground = new THREE.Mesh(new THREE.CylinderGeometry(3.4, 3.8, 0.8, 18), new THREE.MeshStandardMaterial({ color: "#6aa344", roughness: 0.9 }));
  ground.position.y = -0.4;
  scene.add(ground);
  const tower = cloneScene(await loadGLB("/models/kenney/tower-round-bottom-a.glb"));
  tower.scale.setScalar(0.55);
  tower.position.set(-0.6, 0, 0.2);
  scene.add(tower);
  const tree = cloneScene(await loadGLB("/models/nature/tree_oak.glb"));
  tree.position.set(1.3, 0, -0.4);
  scene.add(tree);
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

export async function towerIcon(kind) {
  const canvas = document.createElement("canvas");
  canvas.width = 96;
  canvas.height = 96;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setSize(96, 96, false);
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
  const weapon = ["weapon-turret.glb", "weapon-cannon.glb", "detail-crystal.glb", "weapon-ballista.glb", "wood-structure-high.glb"][kind];
  const gun = cloneScene(await loadGLB(`/models/kenney/${weapon}`));
  const baseBox = new THREE.Box3().setFromObject(base);
  const gunBox = new THREE.Box3().setFromObject(gun);
  gun.position.y = baseBox.max.y - gunBox.min.y;
  root.add(base, gun);
  root.scale.setScalar(0.42);
  scene.add(root);
  renderer.render(scene, camera);
  const url = canvas.toDataURL("image/png");
  renderer.dispose();
  return url;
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
