// Art tables for the painted v3 battlefield. Coordinates are pixels of the
// 1280x720 core of each map painting.

export const PAINTED_MAPS = {
  0: {
    id: "greenvale",
    scale: 0.8, // simulation units per core pixel
    core: [1280, 720],
    top: 400, // painted surround above and below the core
    bottom: 400,
    focus: [640, 372],
    portraitFocus: [345, 372],
    torches: [[986, 215], [1036, 237]],
    windows: [[1018, 222, 1.0], [1018, 183, 0.5], [460, 98, 0.7], [483, 95, 0.6], [352, 110, 0.6]],
    chimneys: [[482, 22]],
    mills: [[352, 85, 112]],
    falls: [[760, 85, 26, 40]],
    mist: [[762, 124]],
    bridges: [[750, 345, 95, 45]],
    lairs: [[90, 230]],
    hearths: [[470, 120], [350, 150]],
    // playfield ellipse used to settle the surround into shade
    field: [640, 370, 640, 360],
  },
  1: {
    id: "ironridge",
    scale: 0.8,
    core: [1280, 720],
    top: 400,
    bottom: 400,
    focus: [640, 372],
    portraitFocus: [360, 372],
    torches: [[1009, 207], [1048, 224], [252, 113], [288, 118], [110, 320], [148, 325]],
    windows: [[1032, 214, 1.1], [1033, 182, 0.5], [885, 124, 1.6], [462, 164, 1.0]],
    chimneys: [[886, 8], [472, 104]],
    mills: [],
    falls: [],
    mist: [],
    // open forges that throw embers and light by day
    forges: [[885, 126, 1.0], [462, 166, 0.7]],
    bridges: [[630, 392, 100, 45]],
    lairs: [[270, 120], [135, 330]],
    hearths: [[885, 160], [462, 190]],
    field: [640, 370, 660, 370],
    leaf: [1.0, 0.45, 0.18],
    leaves: 0.6,
    smoke: [0.62, 0.58, 0.58],
  },
  2: {
    id: "frostmere",
    scale: 0.8,
    core: [1280, 720],
    top: 400,
    bottom: 400,
    focus: [640, 372],
    portraitFocus: [930, 372],
    torches: [[254, 196], [293, 215]],
    windows: [[276, 208, 1.1], [277, 173, 0.5], [1086, 192, 0.7], [1126, 170, 0.5], [1150, 565, 0.7], [1184, 538, 0.5]],
    chimneys: [[1112, 122], [1169, 488]],
    mills: [],
    falls: [[525, 70, 44, 48]],
    mist: [[525, 122]],
    // cold crystal light
    glows: [[45, 205, 0.9], [65, 515, 1.0], [1250, 450, 1.0], [1090, 675, 1.0]],
    bridges: [[505, 322, 85, 45]],
    lairs: [[1210, 340]],
    hearths: [[1105, 215], [1165, 590]],
    field: [640, 370, 660, 370],
    snow: true,
    sun: [0.85, 0.92, 1.0],
    key: [0.05, 0.05, 0.04],
    plot: [0.86, 0.92, 1.08],
  },
};

const ARCANE = [0.72, 0.4, 1.0], FROST = [0.4, 0.8, 1.0], STORM = [1.0, 0.85, 0.3], FIRE = [1.0, 0.55, 0.18];
const VENOM = [0.5, 1.0, 0.25], GOLD = [1.0, 0.8, 0.4], HOLY = [1.0, 0.92, 0.6];
export const TINTS = { ARCANE, FROST, STORM, FIRE, VENOM, GOLD, HOLY };

// One entry per tower family, in roster order. Each level (three tiers, then
// the two specializations) gives:
//   size   footprint width in core pixels
//   at     launch point, as a fraction of the sprite
//   glow   [u, v, radius] lights in the level colour
//   fire   [u, v, size] open flames
//   smoke  [u, v] chimneys
//   fizz   [u, v] bubbling vats
//   sway   [from, to] vertical band that moves like cloth or leaves
//   rig    moving siege engine, see rig3.js
export const TOWER_ART = [
  { key: "archer", levels: [
    { size: 66, at: [0.5, 0.32] },
    { size: 68, at: [0.5, 0.38] },
    { size: 80, at: [0.5, 0.4] },
    { size: 84, at: [0.5, 0.38], sway: [0, 0.3], leaves: true },
    { size: 84, at: [0.5, 0.42], col: VENOM, glow: [[0.42, 0.46, 26]], fizz: [[0.42, 0.45]] },
  ] },
  { key: "catapult", levels: [
    { size: 84, rig: { type: "catapult", at: [0.45, 0.5], body: "r-cat0", arm: "r-arm0", w: 0.68 } },
    { size: 84, rig: { type: "catapult", at: [0.5, 0.3], body: "r-cat1", arm: "r-arm1", w: 0.66 } },
    { size: 90, rig: { type: "catapult", at: [0.5, 0.29], body: "r-cat2", arm: "r-arm2", w: 0.66 } },
    { size: 100, rig: { type: "trebuchet", at: [0.5, 0.1], w: 1.0 } },
    { size: 94, col: FIRE, glow: [[0.5, 0.2, 30]], rig: { type: "gun", at: [0.5, 0.34], body: "r-gun", pivot: [0.45, 0.88], tip: [0.8, 0.24], w: 0.6 } },
  ] },
  { key: "mage", levels: [
    { size: 70, at: [0.5, 0.32], col: ARCANE, glow: [[0.5, 0.33, 30]], orbit: 2 },
    { size: 74, at: [0.52, 0.1], col: ARCANE, glow: [[0.52, 0.11, 24], [0.33, 0.68, 18]], orbit: 2 },
    { size: 82, at: [0.5, 0.2], col: ARCANE, glow: [[0.5, 0.2, 36], [0.41, 0.66, 16]], orbit: 3 },
    { size: 88, at: [0.5, 0.25], col: FROST, glow: [[0.5, 0.25, 44]], orbit: 4, mist: true },
    { size: 82, at: [0.5, 0.35], col: STORM, glow: [[0.5, 0.35, 32]], arcs: true },
  ] },
  { key: "ballista", levels: [
    { size: 74, rig: { type: "gun", at: [0.5, 0.33], body: "r-bal0", pivot: [0.42, 0.9], tip: [0.95, 0.7], w: 0.85 } },
    { size: 72, rig: { type: "gun", at: [0.5, 0.28], body: "r-bal1", pivot: [0.42, 0.9], tip: [0.95, 0.74], w: 0.88 } },
    { size: 90, rig: { type: "gun", at: [0.5, 0.22], body: "r-bal2", pivot: [0.42, 0.9], tip: [0.95, 0.74], w: 0.78 } },
    { size: 90, rig: { type: "gun", at: [0.52, 0.24], body: "r-bal3", pivot: [0.46, 0.9], tip: [0.97, 0.78], w: 1.05 } },
    { size: 90, rig: { type: "gun", at: [0.5, 0.27], body: "r-bal4", pivot: [0.57, 0.92], tip: [0.9, 0.4], w: 0.85 } },
  ] },
  { key: "banner", levels: [
    { size: 42, col: GOLD, glow: [[0.6, 0.3, 24]], sway: [0.1, 0.5] },
    { size: 66, col: GOLD, glow: [[0.55, 0.35, 26]], sway: [0.15, 0.6] },
    { size: 80, col: GOLD, glow: [[0.5, 0.4, 28]], sway: [0.18, 0.65], fire: [[0.14, 0.7, 9], [0.68, 0.79, 9]] },
    { size: 90, col: GOLD, glow: [[0.5, 0.4, 40], [0.5, 0.08, 22]], sway: [0.2, 0.6], rays: true },
    { size: 92, col: GOLD, glow: [[0.42, 0.8, 34]], sway: [0, 0.16], coins: [0.4, 0.78] },
  ] },
  { key: "barracks", levels: [
    { size: 84 },
    { size: 86 },
    { size: 90 },
    { size: 92, col: HOLY, glow: [[0.35, 0.55, 26], [0.5, 0.22, 30]], rays: true },
    { size: 96, col: FIRE, glow: [[0.3, 0.8, 30]], fire: [[0.07, 0.7, 10], [0.53, 0.9, 10]] },
  ] },
  { key: "alchemist", levels: [
    { size: 76, at: [0.5, 0.36], col: FIRE, glow: [[0.5, 0.4, 30]], fizz: [[0.5, 0.36]], fire: [[0.5, 0.64, 10]] },
    { size: 80, at: [0.5, 0.3], col: FIRE, glow: [[0.32, 0.74, 22], [0.68, 0.8, 18]], smoke: [[0.7, 0.05]] },
    { size: 88, at: [0.5, 0.3], col: FIRE, glow: [[0.33, 0.58, 20], [0.72, 0.68, 26]], smoke: [[0.26, 0.1], [0.77, 0.17]], fizz: [[0.33, 0.56]] },
    { size: 94, at: [0.5, 0.3], col: VENOM, glow: [[0.68, 0.52, 28], [0.5, 0.22, 22], [0.3, 0.47, 16]], smoke: [[0.32, 0.04]], fizz: [[0.68, 0.5]] },
    { size: 94, at: [0.82, 0.42], col: FIRE, glow: [[0.68, 0.64, 32], [0.25, 0.72, 16]], smoke: [[0.46, 0.03]], fire: [[0.68, 0.68, 12]] },
  ] },
];

// h: height of the base pose in core pixels. gait: steps per 100 px.
// move: walk | stomp | gallop | glide | roll | flap | soar
// Poses: `<key>` moves, `<key>_1` winds up, `<key>_2` strikes.
export const ENEMY_ART = [
  { key: "goblin", h: 48, gait: 7, bob: 3.4, move: "walk", hop: 1 },
  { key: "orc", h: 70, gait: 4, bob: 2.6, move: "stomp" },
  { key: "bat", h: 42, gait: 9, bob: 4, fly: 46, move: "flap" },
  { key: "knight", h: 68, gait: 4, bob: 2.2, move: "stomp", metal: true },
  { key: "shaman", h: 62, gait: 5, bob: 2.2, move: "walk", aura: [0.55, 1.0, 0.45] },
  { key: "dragon", h: 141, gait: 2.4, bob: 4, move: "dragon", boss: true, mouth: [[0.78, 0.4], [0.66, 0.2], [0.84, 0.43], [0.77, 0.4]] },
  { key: "warg", h: 44, gait: 5, bob: 4, move: "gallop" },
  { key: "shield", h: 62, gait: 4.5, bob: 2, move: "walk" },
  { key: "wyvern", h: 77, gait: 5, bob: 6, fly: 62, move: "soar" },
  { key: "ram", h: 77, gait: 6, bob: 1, move: "roll" },
  { key: "necro", h: 70, gait: 3, bob: 2.5, move: "glide", aura: [0.75, 0.4, 1.0] },
  { key: "skeleton", h: 53, gait: 6, bob: 2.6, move: "walk", bones: true },
  { key: "troll", h: 92, gait: 3, bob: 3.4, move: "stomp", runes: [0.35, 0.85, 1.0] },
];
// Endless run extras, numbered after the roster.
export const LOOT_ART = [{ key: "caravan", h: 66, gait: 6, bob: 1.4, move: "roll", loot: true }];
export const foeArt = (kind) => ENEMY_ART[kind] || LOOT_ART[kind - ENEMY_ART.length] || ENEMY_ART[0];

// One colour and mark per elite affix, in AFFIXES order.
export const AFFIX_ART = [null,
  { col: [0.75, 0.85, 1.0], mark: "p-guard" },
  { col: [1.0, 0.85, 0.3], mark: "p-haste" },
  { col: [1.0, 0.45, 0.25], mark: "p-skull", grow: 1.3 },
  { col: [0.75, 0.45, 1.0], mark: "p-chill" },
  { col: [0.45, 1.0, 0.5], mark: "p-heal" },
  { col: [1.0, 0.65, 0.4], mark: "p-sun" },
];
// The champion that closes an ordinary campaign stage.
AFFIX_ART[16] = { col: [1.0, 0.78, 0.25], mark: "p-skull", champ: true };

// Barracks soldiers by barracks level.
const SOLDIER = { key: "soldier", h: 44, gait: 7, bob: 2.4, move: "walk" };
const GUARD = { key: "guard", h: 50, gait: 6, bob: 2.2, move: "walk", metal: true };
export const SOLDIER_ART = [
  SOLDIER, { ...GUARD, h: 46 }, GUARD,
  { key: "paladin", h: 55, gait: 5.5, bob: 2.2, move: "walk", metal: true, aura: HOLY },
  { key: "berserker", h: 53, gait: 6.5, bob: 3, move: "walk" },
];

export const towerIconUrl = (kind) => `/assets/v3/icons/${TOWER_ART[kind].key}.webp`;

let atlasPromise = null;
const images = new Map();

export function loadImage(url) {
  if (!images.has(url)) {
    images.set(url, new Promise((resolve, reject) => {
      const im = new Image();
      im.decoding = "async";
      im.onload = () => resolve(im);
      im.onerror = () => reject(new Error(`could not load ${url}`));
      im.src = url;
    }));
  }
  return images.get(url);
}

export function loadAtlas() {
  if (!atlasPromise) {
    atlasPromise = Promise.all([loadImage("/assets/v3/atlas.webp"), fetch("/assets/v3/atlas.json").then((r) => r.json())])
      .then(([image, man]) => {
        const [W, H] = man.size;
        const sprites = {};
        for (const [k, [x, y, w, h, ax, ay, bw]] of Object.entries(man.sprites)) {
          sprites[k] = { x, y, w, h, ax, ay, bw, u0: x / W, v0: y / H, u1: (x + w) / W, v1: (y + h) / H };
        }
        return { image, sprites };
      });
  }
  return atlasPromise;
}

export const mapUrl = (map, lo) => `/assets/v3/${PAINTED_MAPS[map].id}${lo ? "-lo" : ""}.webp`;
