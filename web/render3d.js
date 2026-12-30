import * as THREE from "three";
import { GLTFLoader } from "./vendor/addons/loaders/GLTFLoader.js";
import { clone as cloneSkinned } from "./vendor/addons/utils/SkeletonUtils.js";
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

function cloneScene(gltf, scale = 1) {
  const root = gltf.scene.clone(true);
  root.scale.multiplyScalar(scale);
  root.traverse((o) => {
    if (o.isMesh) {
      o.castShadow = true;
      o.receiveShadow = true;
      if (o.material) o.material = o.material.clone();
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
  if (mask === 3) return { file: "tile-corner-square.glb", rot: 0 };
  if (mask === 6) return { file: "tile-corner-square.glb", rot: Math.PI / 2 };
  if (mask === 12) return { file: "tile-corner-square.glb", rot: Math.PI };
  if (mask === 9) return { file: "tile-corner-square.glb", rot: -Math.PI / 2 };
  if (mask === 1 || mask === 4) return { file: "tile-end.glb", rot: mask === 1 ? 0 : Math.PI };
  if (mask === 2 || mask === 8) return { file: "tile-end.glb", rot: mask === 2 ? Math.PI / 2 : -Math.PI / 2 };
  return { file: "tile-straight.glb", rot: 0 };
}

export class Board {
  constructor(canvas) {
    this.canvas = canvas;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color("#f0b15a");
    this.scene.fog = new THREE.Fog("#f0b15a", 28, 62);
    this.camera = new THREE.PerspectiveCamera(42, 1, 0.1, 120);
    this.target = new THREE.Vector3(8.2, 0, 5.1);
    this.yaw = 0.7;
    this.pitch = 0.92;
    this.dist = 24;
    this.goal = { yaw: 0.55, pitch: 0.95, dist: 24, tx: 8.2, tz: 5.1 };
    this.quality = "high";
    this.board = new THREE.Group();
    this.actors = new THREE.Group();
    this.scene.add(this.board, this.actors);
    this.occluders = [];
    this.enemies = [];
    this.towers = new Map();
    this.mixers = [];
    this.clock = new THREE.Clock();
    this.fps = 60;
    this.frames = 0;
    this.fpsTime = 0;
    this.ready = this.boot();
  }

  async boot() {
    const hemi = new THREE.HemisphereLight("#ffe2b0", "#3d5a40", 0.85);
    const sun = new THREE.DirectionalLight("#ffd19a", 1.55);
    sun.position.set(-10, 16, 8);
    sun.castShadow = true;
    sun.shadow.mapSize.set(1024, 1024);
    sun.shadow.camera.left = -16;
    sun.shadow.camera.right = 16;
    sun.shadow.camera.top = 16;
    sun.shadow.camera.bottom = -16;
    this.scene.add(hemi, sun);
    this.sun = sun;

    const water = new THREE.Mesh(
      new THREE.CircleGeometry(28, 48),
      new THREE.MeshStandardMaterial({ color: "#2f7eae", roughness: 0.25, metalness: 0.15, transparent: true, opacity: 0.92 })
    );
    water.rotation.x = -Math.PI / 2;
    water.position.set(8.2, -1.3, 5.1);
    this.water = water;
    this.scene.add(water);

    const names = [
      "tile.glb", "tile-straight.glb", "tile-corner-square.glb", "tile-end.glb", "tile-crossing.glb", "tile-split.glb",
      "tile-spawn.glb", "snow-tile.glb", "snow-tile-straight.glb", "snow-tile-corner-square.glb", "snow-tile-end.glb",
      "snow-tile-crossing.glb", "snow-tile-split.glb", "snow-tile-spawn.glb",
      "tower-round-bottom-a.glb", "tower-round-middle-a.glb", "tower-round-roof-a.glb", "tower-square-bottom-a.glb",
      "tower-square-middle-b.glb", "tower-round-crystals.glb", "weapon-turret.glb", "weapon-cannon.glb",
      "weapon-ballista.glb", "weapon-catapult.glb", "wood-structure-high.glb", "detail-crystal.glb",
    ];
    await Promise.all(names.map((n) => loadGLB(`/models/kenney/${n}`)));
    await Promise.all([
      "tree_oak.glb", "tree_default.glb", "tree_pineDefaultA.glb", "tree_pineTallA.glb", "tree_palmTall.glb",
      "cactus_tall.glb", "rock_largeA.glb", "cliff_block_rock.glb", "cliff_large_rock.glb", "plant_bush.glb",
    ].map((n) => loadGLB(`/models/nature/${n}`)));
    this.enemyGltf = await Promise.all(
      ["runner", "brute", "wisp", "splitter", "mender", "boss"].map((n) => loadGLB(`/models/enemies/${n}.glb`))
    );

    this.composer = new EffectComposer(this.renderer);
    this.composer.addPass(new RenderPass(this.scene, this.camera));
    this.bloom = new UnrealBloomPass(new THREE.Vector2(1, 1), 0.22, 0.6, 0.85);
    this.composer.addPass(this.bloom);
    this.composer.addPass(new OutputPass());
    this.resize();
  }

  setQuality(q) {
    this.quality = q;
    const dpr = q === "low" ? 1 : q === "medium" ? 1.25 : Math.min(devicePixelRatio, 1.75);
    this.renderer.setPixelRatio(dpr);
    this.renderer.shadowMap.enabled = q !== "low";
    this.bloom.enabled = q === "high";
    this.resize();
  }

  resize() {
    const w = this.canvas.clientWidth || window.innerWidth;
    const h = this.canvas.clientHeight || window.innerHeight;
    this.renderer.setSize(w, h, false);
    if (this.composer) this.composer.setSize(w, h);
    if (this.camera.aspect < 0.8) this.goal.dist = Math.max(this.goal.dist, 26);
    else this.goal.dist = Math.max(this.goal.dist, 20);
    this.camera.aspect = w / Math.max(1, h);
    this.camera.updateProjectionMatrix();
  }

  prefix(map) {
    return map === 2 ? "snow-" : "";
  }

  async buildMap(tiles, map) {
    this.board.clear();
    this.occluders = [];
    const pre = this.prefix(map);
    const grassName = map === 2 ? "snow-tile.glb" : "tile.glb";
    const grass = await loadGLB(`/models/kenney/${grassName}`);
    for (let r = 0; r < ROWS; r++) {
      for (let c = 0; c < COLS; c++) {
        const t = tiles[r * COLS + c];
        let obj;
        if (pathish(t)) {
          const piece = pathPiece(pathMask(tiles, c, r));
          const file = map === 2 ? `snow-${piece.file}` : piece.file;
          const gltf = await loadGLB(`/models/kenney/${file}`);
          obj = cloneScene(gltf);
          obj.rotation.y = piece.rot;
        } else {
          obj = cloneScene(grass);
          if (map === 1) obj.traverse((o) => { if (o.isMesh && o.material && o.material.color) o.material.color.offsetHSL(0.08, 0.05, 0.04); });
        }
        obj.position.set((c + 0.5) * SPAN, 0, (r + 0.5) * SPAN);
        this.board.add(obj);
        if (t === 6 || t === 3) {
          const decor = await this.makeDecor(t, map, c, r);
          decor.position.set((c + 0.5) * SPAN, 0, (r + 0.5) * SPAN);
          this.board.add(decor);
          this.occluders.push(decor);
        }
      }
    }
    const cliff = await loadGLB("/models/nature/cliff_large_rock.glb");
    for (let c = -1; c <= COLS; c++) {
      for (const r of [-1, ROWS]) {
        const rock = cloneScene(cliff);
        rock.position.set((c + 0.5) * SPAN, -1.4, (r + 0.5) * SPAN);
        rock.scale.set(0.7, 0.28, 0.7);
        this.board.add(rock);
      }
    }
    for (let r = 0; r < ROWS; r++) {
      for (const c of [-1, COLS]) {
        const rock = cloneScene(cliff);
        rock.position.set((c + 0.5) * SPAN, -1.4, (r + 0.5) * SPAN);
        rock.scale.set(0.7, 0.28, 0.7);
        this.board.add(rock);
      }
    }
  }

  async makeDecor(tile, map, c, r) {
    let file = "tree_oak.glb";
    if (tile === 3) file = "rock_largeA.glb";
    else if (map === 1) file = (c + r) % 2 ? "cactus_tall.glb" : "tree_palmTall.glb";
    else if (map === 2) file = (c + r) % 2 ? "tree_pineTallA.glb" : "tree_pineDefaultA.glb";
    else file = (c + r) % 2 ? "tree_oak.glb" : "tree_default.glb";
    const gltf = await loadGLB(`/models/nature/${file}`);
    const obj = cloneScene(gltf);
    obj.scale.setScalar(tile === 3 ? 0.7 : 0.85);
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
        const clip = THREE.AnimationClip.findByName(gltf.animations, e.kind === 2 || e.kind === 5 ? (e.kind === 5 ? "Dragon_Flying" : "Bat_Flying") : "Walk")
          || gltf.animations[0];
        if (clip) mixer.clipAction(clip).play();
        const scale = e.kind === 5 ? 0.7 : e.kind === 1 ? 0.55 : 0.48;
        root.scale.setScalar(scale);
        const sil = cloneSkinned(root);
        sil.traverse((o) => {
          if (o.isMesh) {
            o.material = new THREE.MeshBasicMaterial({ color: "#1a120c", transparent: true, opacity: 0.0, depthTest: false });
            o.renderOrder = 2;
          }
        });
        actor = { root, mixer, sil, kind: e.kind };
        this.scene.add(root, sil);
        this.enemies[e.id] = actor;
        this.mixers.push(mixer);
      }
      const nx = e.x, nz = e.y;
      if (actor.prev) actor.root.rotation.y = Math.atan2(nx - actor.prev.x, nz - actor.prev.z);
      actor.prev = { x: nx, z: nz };
      actor.root.position.set(nx * SPAN, e.kind === 2 || e.kind === 5 ? 0.7 : 0.04, nz * SPAN);
      actor.sil.position.copy(actor.root.position);
      actor.sil.rotation.y = e.yaw;
      actor.mixer.update(dt);
      if (e.flash > 0) {
        actor.root.traverse((o) => { if (o.isMesh && o.material && o.material.emissive) o.material.emissive.set("#fff2c8"); });
      }
    }
    this.enemies.forEach((actor, id) => {
      if (!actor || seenE.has(id)) return;
      this.scene.remove(actor.root, actor.sil);
      this.enemies[id] = null;
    });

    const seenT = new Set();
    for (const t of world.towers) {
      seenT.add(t.id);
      let actor = this.towers.get(t.id);
      if (!actor || actor.tier !== t.tier || actor.kind !== t.kind) {
        if (actor) this.scene.remove(actor.root);
        actor = await this.makeTower(t);
        this.towers.set(t.id, actor);
        this.scene.add(actor.root);
      }
      actor.root.position.set(t.x * SPAN, 0, t.y * SPAN);
      if (actor.turret) actor.turret.rotation.y = -t.angle;
    }
    for (const [id, actor] of this.towers) {
      if (!seenT.has(id)) {
        this.scene.remove(actor.root);
        this.towers.delete(id);
      }
    }
  }

  async makeTower(t) {
    const root = new THREE.Group();
    const baseFile = t.kind === 1 ? "tower-square-bottom-a.glb" : "tower-round-bottom-a.glb";
    const base = cloneScene(await loadGLB(`/models/kenney/${baseFile}`));
    root.add(base);
    if (t.tier >= 1) {
      const mid = cloneScene(await loadGLB(`/models/kenney/${t.kind === 1 ? "tower-square-middle-b.glb" : "tower-round-middle-a.glb"}`));
      mid.position.y = 1.1;
      root.add(mid);
    }
    if (t.tier >= 2) {
      const top = cloneScene(await loadGLB(`/models/kenney/${t.kind === 2 ? "tower-round-crystals.glb" : "tower-round-roof-a.glb"}`));
      top.position.y = 2.1;
      root.add(top);
    }
    const weaponName = ["weapon-turret.glb", "weapon-cannon.glb", "detail-crystal.glb", "weapon-ballista.glb", "wood-structure-high.glb"][t.kind];
    const turret = cloneScene(await loadGLB(`/models/kenney/${weaponName}`));
    turret.position.y = 1.2 + t.tier * 0.7;
    root.add(turret);
    root.scale.setScalar(0.85);
    return { root, turret, kind: t.kind, tier: t.tier };
  }

  updateCamera(dt) {
    const k = 1 - Math.pow(0.001, dt);
    this.yaw += (this.goal.yaw - this.yaw) * k;
    this.pitch += (this.goal.pitch - this.pitch) * k;
    this.dist += (this.goal.dist - this.dist) * k;
    this.target.x += (this.goal.tx - this.target.x) * k;
    this.target.z += (this.goal.tz - this.target.z) * k;
    this.pitch = Math.max(0.45, Math.min(1.25, this.pitch));
    this.dist = Math.max(8, Math.min(32, this.dist));
    const cp = Math.cos(this.pitch);
    this.camera.position.set(
      this.target.x + Math.sin(this.yaw) * cp * this.dist,
      this.target.y + Math.sin(this.pitch) * this.dist,
      this.target.z + Math.cos(this.yaw) * cp * this.dist
    );
    this.camera.lookAt(this.target);
  }

  fadeOccluders(world) {
    const cam = this.camera.position;
    for (const obj of this.occluders) {
      let hide = false;
      for (const e of world.enemies) {
        const ex = e.x, ez = e.y;
        const ox = obj.position.x, oz = obj.position.z;
        const vx = ex - cam.x, vz = ez - cam.z;
        const wx = ox - cam.x, wz = oz - cam.z;
        const vv = vx * vx + vz * vz;
        const t = vv > 0 ? (wx * vx + wz * vz) / vv : 0;
        if (t > 0.05 && t < 0.98) {
          const px = cam.x + vx * t, pz = cam.z + vz * t;
          if ((px - ox) ** 2 + (pz - oz) ** 2 < 0.55) hide = true;
        }
      }
      const want = hide ? 0.18 : 1;
      obj.userData.fade += (want - obj.userData.fade) * 0.2;
      obj.traverse((o) => {
        if (o.isMesh && o.material) {
          o.material.transparent = obj.userData.fade < 0.98;
          o.material.opacity = obj.userData.fade;
          o.material.depthWrite = obj.userData.fade > 0.9;
        }
      });
    }
    this.enemies.forEach((actor) => {
      if (!actor) return;
      actor.sil.traverse((o) => {
        if (o.isMesh) o.material.opacity = 0.0;
      });
    });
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
    if (this.water) this.water.material.opacity = 0.88 + Math.sin(performance.now() / 700) * 0.04;
    if (this.quality === "high") this.composer.render();
    else this.renderer.render(this.scene, this.camera);
    this.frames++;
    this.fpsTime += dt;
    if (this.fpsTime >= 0.5) {
      this.fps = this.frames / this.fpsTime;
      this.frames = 0;
      this.fpsTime = 0;
      if (this.fps < 42 && this.quality === "high") this.setQuality("medium");
      else if (this.fps < 36 && this.quality === "medium") this.setQuality("low");
    }
  }
}
