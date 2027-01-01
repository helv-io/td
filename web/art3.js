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
    bridge: [750, 345, 95, 45],
    lair: [90, 230],
    hearths: [[470, 120], [350, 150]],
    // playfield ellipse used to settle the surround into shade
    field: [640, 370, 640, 360],
  },
};

// size: footprint width in core pixels per tier. muzzle: launch height as a
// fraction of sprite height above the anchor.
export const TOWER_ART = [
  { key: "archer", name: "Archer", size: [66, 68, 80], muzzle: 0.62, glow: null },
  { key: "catapult", name: "Catapult", size: [88, 86, 92], muzzle: 0.75, glow: [null, null, [1.0, 0.55, 0.2, 0.12, 0.95]] },
  { key: "mage", name: "Frost Mage", size: [70, 74, 82], muzzle: 0.85, glow: [[0.35, 0.8, 1.0, 0, 0.82], [0.35, 0.8, 1.0, 0, 0.95], [0.35, 0.8, 1.0, 0, 0.85]] },
  { key: "ballista", name: "Ballista", size: [74, 72, 90], muzzle: 0.8, glow: null },
  { key: "banner", name: "War Banner", size: [42, 66, 80], muzzle: 0.5, glow: [[1.0, 0.8, 0.4, 0.1, 0.8], [1.0, 0.8, 0.4, 0.05, 0.7], [1.0, 0.75, 0.35, 0, 0.7]] },
];

// h: sprite height in core pixels. gait: steps per 100 px.
export const ENEMY_ART = [
  { key: "goblin", name: "Goblin", h: 44, gait: 7, bob: 3.2 },
  { key: "orc", name: "Orc Brute", h: 64, gait: 4, bob: 2.6 },
  { key: "bat", name: "Dire Bat", h: 35, gait: 9, bob: 4, fly: 46, flap: 1 },
  { key: "skeleton", name: "Bone Knight", h: 55, gait: 5, bob: 2.6 },
  { key: "shaman", name: "Shaman", h: 55, gait: 5, bob: 2.2, aura: [0.55, 1.0, 0.45] },
  { key: "dragon", name: "Red Dragon", h: 123, gait: 2.4, bob: 4, flap: 0.35, boss: true },
];
export const MINION_ART = { key: "minion", name: "Skeleton", h: 37, gait: 8, bob: 3 };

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
