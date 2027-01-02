// Decoders for the snapshots written by wire3.blood. Positions arrive in
// tiles (64 simulation units) except events, which stay in simulation units.

export const FOE = { WALK: 0, FIGHT: 1, WINDUP: 2, CAST: 3, BONES: 4, RISE: 5 };
export const FLAG = { BURN: 1, VENOM: 2, FROZEN: 4, STUN: 8, SHRED: 16, HASTE: 32, SWING: 64, REGEN: 128 };
export const ABILITY = { HEAL: 1, RAISE: 2, RAM: 3, ROAR: 4, BREATH: 5, RAGE: 6 };
export const EV = {
  HIT: 1, BLOCK: 2, BLAST: 3, DEATH: 4, ZAP: 5, MELEE: 6, CLAW: 7, HEAL: 8, RAISE: 9, RAM: 10, ROAR: 11,
  BREATH: 12, RAGE: 13, FREEZE: 14, COLLAPSE: 15, RISE: 16, FALLEN: 17, MEND: 18, COIN: 19, INTERRUPT: 20,
  WARD: 21, FIRE: 22, LEAK: 23, CRIT: 24, LOOT: 25, CHEST: 26, CARAVAN: 27, GATE: 28, PERK: 29,
};
export const ACT = { SPEC: 14, RALLY: 15, CHOOSE: 16, CHEST: 17, KIT_LO: 18, KIT_HI: 19, CLEARED: 26 };
// Cues pushed by the simulation, see defs.blood.
export const SFX = { 1: "click", 2: "place", 3: "upgrade", 4: "sell", 5: "wave", 6: "spec", 7: "cleared", 8: "rally", 9: "meteor", 10: "invalid" };
export const CARAVAN = 13, OFFER_TOWER = 100, GEN_MAP = 100, QUEST_MAP = 300, CHAMPION = 16;
export const questId = (stage, variant = 0) => QUEST_MAP + stage * 4 + variant;
export const SEG = { NONE: 0, STRAIGHT: 1, CURVE: 2, TEE: 3, CROSS: 4, END: 5, BRIDGE: 6 };
export const TER = { GRASS: 0, DIRT: 1, STONE: 2, WATER: 3, CLIFF: 4, WOODS: 5 };

function reader(bytes, o) {
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  return {
    u8: () => bytes[o++],
    u16: () => { const x = v.getUint16(o, true); o += 2; return x; },
    u32: () => { const x = v.getUint32(o, true); o += 4; return x; },
    i32: () => { const x = v.getInt32(o, true); o += 4; return x; },
    f32: () => { const x = v.getFloat32(o, true); o += 4; return x; },
    skip: (n) => { o += n; },
  };
}

const layouts = new Map();

// The static description of a generated map, in core pixels.
function readGen({ u8, u16 }) {
  const px = () => (u16() - 16384) / 8;
  const g = { biome: u8(), depth: u8(), cols: u8(), rows: u8(), road: u8(), river: u8(), cells: [] };
  for (let i = 0; i < g.cols * g.rows; i++) g.cells.push({ c: i % g.cols, r: (i / g.cols) | 0, road: u8(), river: u8(), seg: u8(), x: px(), y: px() });
  g.ter = { w: u8(), h: u8(), cell: u8(), oy: px() };
  g.ter.at = new Uint8Array(g.ter.w * g.ter.h);
  for (let i = 0; i < g.ter.at.length; i++) g.ter.at[i] = u8();
  g.stretches = [];
  for (let n = u8(); n--;) { const s = []; for (let k = u16(); k--;) s.push([px(), px()]); g.stretches.push(s); }
  g.stream = [];
  for (let n = u16(); n--;) g.stream.push([px(), px()]);
  g.props = [];
  for (let n = u16(); n--;) g.props.push({ kind: u8(), x: px(), y: px(), s: u8() / 100 });
  return g;
}

export const newWorld = () => ({ map: 0, enemies: [], towers: [], shots: [], floats: [], layout: null });

// Fills `world` from a snapshot, reusing its entries from frame to frame.
export function readWorld(bytes, world) {
  if (bytes.byteLength < 8) return null;
  const R = reader(bytes, 0);
  const { u8, u16, u32, f32, skip } = R;
  if (u32() !== 0x33574454) return null;
  const list = (key, n, read) => {
    const out = (world[key] ||= []);
    out.length = n;
    for (let i = 0; i < n; i++) read((out[i] ||= {}));
  };
  world.map = u32();
  list("enemies", u16(), (e) => { e.id = u8(); e.kind = u8(); e.x = f32(); e.y = f32(); e.dist = f32(); e.hp = f32(); e.max = f32(); e.flash = f32(); e.slow = f32(); });
  list("towers", u16(), (t) => { t.id = u8(); t.kind = u8(); t.tier = u8(); t.col = u8(); t.row = u8(); t.x = f32(); t.y = f32(); t.angle = f32(); });
  list("shots", u16(), (s) => { s.kind = u8(); s.x = f32(); s.y = f32(); s.tx = f32(); s.ty = f32(); });
  list("floats", u16(), (f) => { f.kind = u8(); f.x = f32(); f.y = f32(); f.value = u32(); f.life = f32(); });
  const seed = u32(), key = `${world.map}:${seed}`;
  let layout = layouts.get(key);
  const fresh = !layout;
  if (fresh) layout = { key, seed, path: [], plots: [], lanes: [], sky: [], gen: null };
  const line = (out) => {
    const n = u16();
    if (!fresh) { skip(n * 8); return out; }
    for (let i = 0; i < n; i++) out.push([f32(), f32()]);
    return out;
  };
  line(layout.path);
  const nq = u16();
  if (!fresh) skip(nq * 10);
  else for (let i = 0; i < nq; i++) layout.plots.push({ col: u8(), row: u8(), x: f32(), y: f32() });
  if (fresh) layout.lanes.push(layout.path);
  for (let n = u8(); n--;) line(fresh ? (layout.lanes[layout.lanes.length] = []) : null);
  line(layout.sky);
  const ng = u32();
  if (ng) { if (fresh) layout.gen = { ...readGen(R), seed }; else skip(ng); }
  if (fresh) layouts.set(key, layout);
  world.layout = layout;
  world.time = f32();
  world.ward = f32();
  for (const e of world.enemies) {
    e.uid = u16(); e.state = u8(); e.flags = u8(); e.ability = u8(); e.phase = u8();
    e.aim = u8(); e.blocker = u8(); e.timer = f32(); e.lane = u8();
    const x = u8(); e.affix = x & 127; e.marked = !!(x & 128);
  }
  for (const t of world.towers) {
    t.off = f32(); t.cd = f32(); t.rx = f32(); t.ry = f32(); t.buff = f32(); t.range = f32(); t.rank = u8();
  }
  for (const s of world.shots) {
    s.uid = u16(); s.level = u8();
    const f = u8(); s.air = !!(f & 1); s.freeze = !!(f & 2); s.shard = !!(f & 4); s.mark = !!(f & 8);
    s.sx = f32(); s.sy = f32(); s.t = f32(); s.dur = f32();
  }
  list("soldiers", u16(), (s) => {
    s.id = u8(); s.level = u8();
    const f = u8(); s.state = f & 3; s.swing = !!(f & 4); s.face = f & 8 ? -1 : 1;
    s.x = f32(); s.y = f32(); s.hp = f32();
  });
  list("zones", u16(), (z) => { z.id = u8(); z.kind = u8(); z.x = f32(); z.y = f32(); z.r = f32(); z.t = f32(); z.life = f32(); });
  list("events", u16(), (e) => { e.seq = u32(); e.kind = u8(); e.arg = u8(); e.x = f32(); e.y = f32(); e.x2 = f32(); e.y2 = f32(); e.v = f32(); });
  return world;
}

export const newHud = () => ({
  gold: 0, lives: 0, wave: 0, maxWave: 0, phase: 0, speed: 1, paused: 0, waveActive: 0, countdown: 0,
  selectedKind: -1, selectedTower: -1, map: 0, diff: 0, kills: 0, leaked: 0, shake: 0,
  preview: [], costs: [], hasSel: 0, run: null, quest: null,
  sel: { kind: 0, tier: 0, mode: 0, upgrade: 0, sell: 0, damage: 0, range: 0, cooldown: 0 },
});

export function readHud(bytes, hud) {
  const { u8, u32, i32, f32, skip } = reader(bytes, 0);
  hud.gold = u32(); hud.lives = u32(); hud.wave = u32(); hud.maxWave = u32();
  hud.phase = u8(); hud.speed = u8(); hud.paused = u8(); hud.waveActive = u8();
  hud.countdown = f32(); hud.selectedKind = i32(); hud.selectedTower = i32();
  skip(9); // hovered cell
  hud.map = u32(); hud.diff = u32(); hud.kills = u32(); hud.leaked = u32(); hud.shake = f32();
  hud.hasSel = u8();
  if (hud.hasSel) {
    const s = hud.sel;
    s.kind = u8(); s.tier = u8(); s.mode = u8(); s.upgrade = u32(); s.sell = u32();
    s.damage = f32(); s.range = f32(); s.cooldown = f32();
  }
  const nt = u8();
  hud.costs.length = nt;
  for (let i = 0; i < nt; i++) hud.costs[i] = u32();
  const ne = u8();
  hud.preview.length = ne;
  for (let i = 0; i < ne; i++) hud.preview[i] = u8();
  hud.sel.specA = u32(); hud.sel.specB = u32();
  hud.sel.buff = f32(); hud.sel.off = f32();
  hud.gates = u8(); hud.sel.rank = u8(); hud.maxLives = u32();
  const mode = u8();
  if (!mode) { hud.run = null; hud.quest = null; return hud; }
  const r = (hud.run ||= {});
  r.unlocked = u32(); r.specs = !!u8(); r.weather = u8(); r.elites = u8(); r.open = u8(); r.caravan = !!u8();
  r.score = u32(); r.purse = u32();
  r.offer = []; for (let n = u8(); n--;) r.offer.push(u8());
  r.taken = []; for (let n = u8(); n--;) r.taken.push(u8());
  const on = u8(), x = f32(), y = f32(), t = f32();
  r.chest = on ? { x, y, t } : null;
  if (mode < 2) { hud.quest = r.quest = null; return hud; }
  const q = (hud.quest = r.quest = r.quest || {});
  q.stage = u8(); q.variant = u8(); q.lo = u32(); q.hi = u32();
  q.charges = u8(); q.maxCharges = u8(); q.recharge = f32(); q.guardCost = u8(); q.guardWait = f32();
  q.boss = !!u8(); q.cleared = u8(); q.stars = u8(); q.renown = u32();
  return hud;
}
