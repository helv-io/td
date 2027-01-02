// Art tables for the 3D battlefield. Coordinates are pixels of the 1280x720
// core of each map.

// Hero maps. heroes3.js describes their country.
export const PAINTED_MAPS = {
  0: { id: "greenvale", scale: 0.8, core: [1280, 720] }, // scale: simulation units per core pixel
  1: { id: "ironridge", scale: 0.8, core: [1280, 720] },
  2: { id: "frostmere", scale: 0.8, core: [1280, 720] },
};

const ARCANE = [0.72, 0.4, 1.0], FROST = [0.4, 0.8, 1.0], STORM = [1.0, 0.85, 0.3], FIRE = [1.0, 0.55, 0.18];
const VENOM = [0.5, 1.0, 0.25], GOLD = [1.0, 0.8, 0.4], HOLY = [1.0, 0.92, 0.6];
export const TINTS = { ARCANE, FROST, STORM, FIRE, VENOM, GOLD, HOLY };

// One entry per tower family, in roster order. The models are built by
// tools/models/build.py. Each level (three tiers, then the two
// specializations) may give:
//   col    colour of its light
//   orbit  how many motes circle its muzzle
//   leaves, mist, arcs, rays   what drifts or shines about it
const lit = (col, more) => ({ col, ...more });
export const TOWER_ART = [
  { key: "archer", levels: [{}, {}, {}, { leaves: true }, lit(VENOM)] },
  { key: "catapult", levels: [{}, {}, {}, {}, lit(FIRE)] },
  { key: "mage", levels: [lit(ARCANE), lit(ARCANE, { orbit: 2 }), lit(ARCANE, { orbit: 3 }), lit(FROST, { mist: true, orbit: 3 }), lit(STORM, { arcs: true, orbit: 3 })] },
  { key: "ballista", levels: [{}, {}, {}, {}, {}] },
  { key: "banner", levels: [lit(GOLD), lit(GOLD), lit(GOLD), lit(GOLD, { rays: true }), lit(GOLD)] },
  { key: "barracks", levels: [{}, {}, {}, lit(HOLY, { rays: true }), lit(FIRE)] },
  { key: "alchemist", levels: [lit(FIRE), lit(FIRE), lit(FIRE), lit(VENOM), lit(FIRE)] },
];

// The creatures are rigged 3D models built by tools/models/build.py.
// h: height on screen in core pixels, for bars and effects.
// size: core pixels that the model's own `height` spans, when not h.
// move: walk | stomp | gallop | glide | roll | flap | soar | dragon
export const ENEMY_ART = [
  { key: "goblin", h: 46, move: "walk" },
  { key: "orc", h: 68, move: "stomp" },
  { key: "bat", h: 40, size: 36, fly: 62, move: "flap" },
  { key: "knight", h: 66, size: 62, move: "stomp", metal: true },
  { key: "shaman", h: 60, move: "walk", aura: [0.55, 1.0, 0.45] },
  { key: "dragon", h: 120, size: 112, move: "dragon", boss: true },
  { key: "warg", h: 44, move: "gallop" },
  { key: "shield", h: 60, move: "walk" },
  { key: "wyvern", h: 64, size: 50, fly: 84, move: "soar" },
  { key: "ram", h: 74, size: 62, move: "roll" },
  { key: "necro", h: 70, size: 62, move: "glide", aura: [0.75, 0.4, 1.0], melt: true },
  { key: "skeleton", h: 52, move: "walk", bones: true },
  { key: "troll", h: 92, size: 80, move: "stomp", runes: [0.35, 0.85, 1.0] },
];
// Endless run extras, numbered after the roster.
export const LOOT_ART = [{ key: "caravan", h: 62, size: 56, move: "roll", loot: true }];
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
const SOLDIER = { key: "soldier", h: 44, move: "walk" };
const GUARD = { key: "guard", h: 50, move: "walk", metal: true };
export const SOLDIER_ART = [
  SOLDIER, { ...GUARD, h: 47 }, GUARD,
  { key: "paladin", h: 55, move: "walk", metal: true, aura: HOLY },
  { key: "berserker", h: 53, move: "walk" },
];
export const MODEL_KEYS = [...new Set([...ENEMY_ART, ...LOOT_ART, ...SOLDIER_ART].map((a) => a.key))];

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
