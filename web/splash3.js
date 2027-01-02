// The splash that opens every wave: a painted crest with the wave's number,
// a darker one when a dragon comes, and a crowned one for the last wave of
// a battle. The art is prepared by tools/art/splash.py.
import { ROSTER_FOES } from "./roster.js";
import { STAGES } from "./campdefs.js";
import { bossWave } from "./sound3.js";
import { setting } from "./sync3.js";

const STORY = 0, HEROIC = 1;
const DRAGON = ROSTER_FOES.findIndex((f) => f.boss);

// ---------- what a wave is ----------
// The champion that leads the last wave of a campaign stage, as
// quest_champ in campaign.blood has it, or -1.
export function championOf(hud) {
  const q = hud.quest, s = q && STAGES[q.stage];
  if (!s || !hud.maxWave || hud.wave !== hud.maxWave) return -1;
  return q.variant === HEROIC || (q.variant === STORY && !s.boss) ? s.warlord : -1;
}

// How the wave that just began is announced. `foes` counts each kind in it,
// as hud.preview did before it began; without it the usual rule decides.
export function waveSplash(hud, foes) {
  const wave = hud.wave, max = hud.maxWave || 0, last = max > 0 && wave === max;
  const known = foes?.some(Boolean) ? foes : null;
  const lead = known ? known.findIndex((n, i) => n > 0 && ROSTER_FOES[i]?.boss) : bossWave(hud) ? DRAGON : -1;
  const count = max ? `Wave ${wave} of ${max}` : `Wave ${wave}`;
  const out = (kind, line, note = "", said = line) => ({ wave, max, kind, line, note, say: [count, note, said].filter(Boolean).join(". "), sting: kind === "boss" ? "splash_boss" : "splash" });
  if (lead >= 0) {
    const n = known ? known[lead] : 1, name = ROSTER_FOES[lead].name;
    const line = n > 1 ? `${n} ${name}s` : `The ${name}`;
    return out("boss", line, last ? "Final wave" : "", `Boss wave. ${line}`);
  }
  const champ = championOf(hud);
  if (champ >= 0 && (!known || known[champ] > 0)) return out("champ", `Champion ${ROSTER_FOES[champ].name}`, "Final wave");
  if (last) return out("champ", "Final wave");
  return out("wave", max ? `of ${max}` : "", "", "");
}

// Follows the HUD of one battle and tells when a wave begins.
export class WaveWatch {
  constructor() { this.reset(); }
  reset() { this.active = false; this.next = 0; this.foes = null; }
  // The splash of a wave that began since the last look, or null.
  see(hud) {
    const active = !!hud.waveActive;
    // only a wave getting underway counts: the number alone may be set by hand
    const began = active && !this.active && hud.wave > 0 && hud.phase === 0;
    const s = began ? waveSplash(hud, this.next === hud.wave ? this.foes : null) : null;
    this.active = active;
    // the preview always describes the wave after this one
    if (this.next !== hud.wave + 1 || !this.foes || this.foes.some((n, i) => n !== hud.preview[i])) {
      this.next = hud.wave + 1; this.foes = hud.preview.slice();
    }
    return s;
  }
}

// ---------- art ----------
// Per crest: its art, its shape, the calm field for lettering as
// [left, top, right, bottom] in fractions, and how long it stays in ms.
const ART = {
  wave: { frame: "/ui/v3/splash/banner.webp", wings: "/ui/v3/splash/banner-wings.webp", glint: "/ui/v3/splash/banner-glint.webp", ribbon: "/ui/v3/splash/ribbon.webp", glow: "", field: [0.325, 0.34, 0.675, 0.765], ms: 2100, hit: 270 },
  champ: { frame: "/ui/v3/splash/champ.webp", wings: "/ui/v3/splash/champ-wings.webp", glint: "/ui/v3/splash/champ-glint.webp", ribbon: "/ui/v3/splash/ribbon.webp", glow: "/ui/v3/camp/rays.webp", field: [0.318, 0.35, 0.682, 0.77], ms: 2600, hit: 270 },
  boss: { frame: "/ui/v3/splash/boss.webp", wings: "/ui/v3/splash/boss-wings.webp", glint: "/ui/v3/splash/boss-glint.webp", ribbon: "/ui/v3/splash/ribbon-boss.webp", glow: "/ui/v3/splash/fire.webp", field: [0.325, 0.375, 0.675, 0.685], ms: 3100, hit: 400 },
};
// digits.webp: a row of backings, then gilded and ember faces.
const DIGITS = { src: "/ui/v3/splash/digits.webp", cap: 128, pad: 24, top: 24, h: 196, adv: [118, 93, 106, 97, 110, 101, 107, 95, 103, 107], track: 5 };
const SPARK = "/ui/v3/splash/spark.webp";

const pics = {};
function pic(src) {
  if (!pics[src]) {
    const im = new Image();
    im.decoding = "async"; im.src = src;
    im.decode?.().catch(() => {});
    pics[src] = im;
  }
  return pics[src];
}
const ready = (src) => { const im = pic(src); return im.complete && im.naturalWidth > 0; };
function preload() {
  for (const a of Object.values(ART)) for (const k of ["frame", "wings", "glint", "ribbon", "glow"]) if (a[k]) pic(a[k]);
  pic(DIGITS.src); pic(SPARK);
}

// ---------- dom ----------
const watch = new WaveWatch();
let ui = null, live = null, anims = [], timers = [], holding = false;

const el = (tag, cls, parent) => { const e = document.createElement(tag); e.className = cls; parent?.append(e); return e; };
const image = (cls, parent) => { const e = el("img", cls, parent); e.alt = ""; e.draggable = false; return e; };

function build() {
  if (ui) return ui;
  const root = el("div", "");
  root.id = "splash"; root.hidden = true; root.setAttribute("aria-hidden", "true");
  const veil = el("div", "sp-veil", root);
  const embers = el("div", "sp-embers", root);
  const stage = el("div", "sp-stage", root);
  const move = el("div", "sp-move", stage);
  const glow = el("div", "sp-glow", move);
  const body = el("div", "sp-body", move);
  const left = image("sp-wing sp-left", body), right = image("sp-wing sp-right", body);
  const frame = image("sp-frame", body);
  const glint = el("div", "sp-glint", body), sweep = el("i", "", glint);
  const field = el("div", "sp-field", body), text = el("div", "sp-text", field);
  const words = el("div", "sp-words", text);
  const note = el("span", "sp-note", words);
  const word = el("span", "sp-word", words); word.textContent = "Wave";
  const num = el("div", "sp-num", text);
  const face = el("canvas", "", num);
  const shine = el("div", "sp-shine", num), shineIn = el("canvas", "", shine);
  const ribbon = el("div", "sp-ribbon", body), line = el("span", "", ribbon);
  const sparks = el("div", "sp-sparks", move);
  live = el("div", "");
  live.id = "splash-live"; live.setAttribute("role", "status"); live.setAttribute("aria-live", "polite"); live.setAttribute("aria-atomic", "true");
  const hud = document.getElementById("hud");
  if (hud) hud.before(root, live); else document.body.append(root, live);
  ui = { root, veil, embers, stage, move, glow, body, left, right, frame, glint, sweep, field, text, words, word, note, num, face, shine, shineIn, ribbon, line, sparks };
  return ui;
}

// Paints the numeral and returns its width in cap heights.
function paintNumber(n, ember) {
  const D = DIGITS, sheet = pic(D.src), ds = [...String(n)].map(Number);
  const at = (d) => D.adv.slice(0, d).reduce((s, a) => s + a + 2 * D.pad, 0);
  const inner = ds.reduce((s, d) => s + D.adv[d] + D.track, -D.track);
  const W = inner + 2 * D.pad;
  for (const c of [ui.face, ui.shineIn]) { c.width = W; c.height = D.h; }
  const g = ui.face.getContext("2d"), h = ui.shineIn.getContext("2d");
  const row = (ctx, r) => {
    let x = 0;
    for (const d of ds) {
      const w = D.adv[d] + 2 * D.pad;
      ctx.drawImage(sheet, at(d), r * D.h, w, D.h, x, 0, w, D.h);
      x += D.adv[d] + D.track;
    }
  };
  row(g, 0); row(g, ember ? 2 : 1);
  // the light that runs over the faces
  row(h, 1);
  h.globalCompositeOperation = "source-in";
  h.fillStyle = ember ? "rgba(255,236,190,.85)" : "rgba(255,252,230,.8)";
  h.fillRect(0, 0, W, D.h);
  h.globalCompositeOperation = "source-over";
  const pc = (v, of) => `${(v / of * 100).toFixed(3)}%`;
  for (const c of [ui.face, ui.shine]) Object.assign(c.style, { left: pc(-D.pad, inner), top: pc(-D.top, D.cap), width: pc(W, inner), height: pc(D.h, D.cap) });
  return inner / D.cap;
}

let ruler = null;
function measure(str) {
  if (!ruler) { ruler = document.createElement("canvas").getContext("2d"); ruler.font = "700 100px Grenze, Georgia, serif"; }
  return ruler.measureText(str).width / 100;
}

// Sizes everything in hundredths of the crest's width.
function compose(s, art) {
  const u = ui, [x0, y0, x1, y1] = art.field;
  const sw = u.stage.offsetWidth || 600, ratio = u.stage.offsetHeight / sw || 0.5;
  // small screens keep their lettering readable
  const least = (px) => px / sw * 100;
  const fw = (x1 - x0) * 100, fh = (y1 - y0) * 100 * ratio;
  Object.assign(u.field.style, { left: `${x0 * 100}%`, top: `${y0 * 100}%`, width: `${fw}%`, height: `${(y1 - y0) * 100}%` });

  u.note.textContent = s.note; u.note.hidden = !s.note;
  u.words.classList.toggle("noted", !!s.note);
  const aspect = paintNumber(s.wave, s.kind === "boss");
  // cap height of the numeral, then the words beside it. Long numbers give
  // up more of their size than the words do.
  let cap = Math.min(fh * 0.74, 14);
  let word = 6.6, note = Math.max(2.7, least(11)), gap = 2.4;
  const span = () => Math.max(measure("Wave") * word, s.note ? (measure(s.note.toUpperCase()) + s.note.length * 0.1) * note : 0);
  const over = (span() + gap + aspect * cap) / fw;
  if (over > 1) {
    const k = Math.max(0.8, 1 / over ** 0.6);
    word *= k; note = Math.max(note * k, Math.min(note, least(11))); gap *= k;
    cap = Math.min(cap, (fw - span() - gap) / aspect);
  }
  const q = (v) => `${v.toFixed(2)}cqw`;
  u.num.style.width = q(aspect * cap); u.num.style.height = q(cap);
  u.word.style.fontSize = q(word); u.note.style.fontSize = q(note);
  u.text.style.gap = q(gap);

  u.ribbon.hidden = !s.line;
  u.line.textContent = s.line;
  if (s.line) {
    // long names shrink a little before the ribbon outgrows the crest
    const boss = s.kind === "boss", base = Math.max(boss ? 4.8 : 4.6, least(17));
    const size = Math.min(base, Math.min(50, innerWidth * 0.54 / sw * 100) / measure(s.line));
    u.line.style.fontSize = q(size);
    u.ribbon.style.setProperty("--sp-rh", q((boss ? 12.5 : 10.5) * Math.max(1, size / (boss ? 4.8 : 4.6))));
  }
}

// The footprint of the crest at rest. On upright phones its wing tips may
// run off the screen, so only what shows counts.
let foot = null, moved = null;
function measureFoot() {
  const s = ui.stage.style;
  s.left = s.top = s.scale = "";
  const sw = ui.stage.offsetWidth || 600, sh = ui.stage.offsetHeight || sw / 2;
  let bottom = sh, wide = sw;
  if (!ui.ribbon.hidden) {
    bottom = Math.max(sh, ui.ribbon.offsetTop + ui.ribbon.offsetHeight);
    wide = Math.max(sw, ui.ribbon.offsetWidth);
  }
  // a little air for the crest settling in
  const air = Math.round(sh * 0.03), edge = innerWidth - 16;
  const width = Math.min(edge, Math.ceil(wide)), height = Math.ceil(bottom + air * 2);
  foot = { sw, sh, width, height, air, home: ui.stage.offsetTop };
  return { width, height };
}
function applyFoot(res, x, y, w, h) {
  const k = Math.min(1, w / foot.width, h / foot.height), s = ui.stage.style;
  const left = Math.round(x + w / 2 - (foot.sw * k) / 2), top = Math.round(y + foot.air * k);
  s.left = `${left}px`; s.top = `${top}px`;
  s.scale = k < 1 ? String(k) : "";
  ui.root.style.setProperty("--sp-x", `${Math.round(x + w / 2)}px`);
  ui.root.style.setProperty("--sp-mid", `${Math.round(y + h / 2)}px`);
}
// Hands the crest to whoever lays out the screen. `again` places it at once.
export function splashPiece(again) {
  const u = build();
  moved = again;
  u.root.setAttribute("data-laid", "");
  return { root: u.root, measure: measureFoot, apply: applyFoot, home: () => foot?.home || 0, leave: stop };
}

// ---------- motion ----------
const OUT = "cubic-bezier(.2,.8,.3,1)", IN = "cubic-bezier(.5,0,.8,.4)", SOFT = "cubic-bezier(.4,0,.3,1)";
function anim(e, frames, o) {
  const a = e.animate(frames, { fill: "both", easing: "linear", ...o });
  anims.push(a);
  return a;
}
// One track over the whole splash: [ms, props, easing to the next].
function track(e, ms, keys) {
  return anim(e, keys.map(([t, p, easing]) => ({ ...p, offset: Math.min(1, t / ms), easing: easing || "linear" })), { duration: ms });
}
const later = (fn, ms) => timers.push(setTimeout(fn, ms));

function stop() {
  for (const a of anims) a.cancel();
  for (const t of timers) clearTimeout(t);
  anims = []; timers = []; holding = false;
  if (ui) { ui.root.hidden = true; ui.embers.replaceChildren(); ui.sparks.replaceChildren(); }
}

export function showSplash(s) {
  const u = build(), art = ART[s.kind] || ART.wave;
  stop();
  live.textContent = s.say;
  const need = [art.frame, art.wings, DIGITS.src];
  if (!need.every(ready)) {
    // the art is still on its way: show it if it comes soon
    const t0 = performance.now(), mine = timers;
    Promise.all(need.map((src) => pic(src).decode())).then(() => { if (mine === timers && performance.now() - t0 < 800) showSplash(s); }, () => {});
    return;
  }
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const boss = s.kind === "boss", ms = art.ms, hit = art.hit;
  u.root.className = `sp-${s.kind}${calm ? " sp-calm" : ""}`;
  u.frame.src = art.frame; u.left.src = u.right.src = art.wings;
  u.glint.style.webkitMaskImage = u.glint.style.maskImage = `url("${art.glint}")`;
  u.ribbon.style.borderImageSource = `url("${art.ribbon}")`;
  u.glow.style.backgroundImage = art.glow ? `url("${art.glow}")` : "";
  u.root.hidden = false;
  u.stage.style.scale = "";
  compose(s, art);
  moved?.(u.root);
  if (u.root.hidden) return; // no room for it
  holding = true;
  const leave = ms - (boss ? 520 : 420);
  later(() => { holding = false; }, leave + 200);
  later(stop, ms + 30);

  if (calm) {
    track(u.root, ms, [[0, { opacity: 0 }], [300, { opacity: 1 }], [ms - 400, { opacity: 1 }], [ms, { opacity: 0 }]]);
    return;
  }

  const T = (x, y, sx, sy = sx, r = 0) => `translate(${x}%, ${y}%) rotate(${r}deg) scale(${sx}, ${sy})`;
  if (boss) {
    track(u.veil, ms, [[0, { opacity: 0 }, OUT], [hit, { opacity: 1 }], [leave - 100, { opacity: 1 }, SOFT], [ms, { opacity: 0 }]]);
    // the crest looms for a breath, then slams down
    track(u.move, ms, [
      [0, { opacity: 0, transform: T(0, 6, 2.1) }, OUT],
      [hit * 0.55, { opacity: 0.9, transform: T(0, 4, 1.75) }, "cubic-bezier(.7,0,1,.7)"],
      [hit, { opacity: 1, transform: T(0, 2, 1.07, 0.88) }, OUT],
      [hit + 110, { opacity: 1, transform: T(0, -1, 0.98, 1.03) }, SOFT],
      [hit + 240, { opacity: 1, transform: T(0, 0, 1) }],
      [leave, { opacity: 1, transform: T(0, -1.5, 1.025) }, IN],
      [ms, { opacity: 0, transform: T(0, -8, 1.12) }],
    ]);
    const jolt = [[0, 0, 0], [-1.6, 1.8, -0.6], [1.4, -1.4, 0.5], [-1, 1, -0.4], [0.7, -0.6, 0.3], [-0.4, 0.3, -0.2], [0, 0, 0]];
    if (setting("shake")) anim(u.body, jolt.map(([x, y, r]) => ({ transform: `translate(${x}%, ${y}%) rotate(${r}deg)` })), { duration: 420, delay: hit, fill: "none" });
    // fire bursts out from behind the crest and dies down to a smoulder
    track(u.glow, ms, [
      [0, { opacity: 0, transform: "scale(.4) rotate(-20deg)" }], [hit - 10, { opacity: 0, transform: "scale(.4) rotate(-20deg)" }, OUT],
      [hit + 120, { opacity: 0.85, transform: "scale(1.12) rotate(-8deg)" }, SOFT], [hit + 700, { opacity: 0.32, transform: "scale(1) rotate(0deg)" }, SOFT],
      [hit + 1500, { opacity: 0.42, transform: "scale(1.05) rotate(5deg)" }, SOFT], [leave, { opacity: 0.3, transform: "scale(1) rotate(9deg)" }], [ms, { opacity: 0, transform: "scale(1.2) rotate(12deg)" }],
    ]);
    for (const [w, d] of [[u.left, 1], [u.right, -1]]) {
      track(w, ms, [
        [0, { opacity: 0, transform: T(6 * d, 0, 0.3, 0.8, 22 * d) }], [hit, { opacity: 0, transform: T(6 * d, 0, 0.3, 0.8, 22 * d) }, OUT],
        [hit + 260, { opacity: 1, transform: T(-1 * d, -1, 1.06, 1.04, -5 * d) }, SOFT],
        [hit + 560, { opacity: 1, transform: T(0, 0, 1) }, SOFT],
        [hit + 1200, { opacity: 1, transform: T(0, 0, 1, 1.02, -2.5 * d) }, SOFT],
        [leave, { opacity: 1, transform: T(0, 0, 1, 1, 1 * d) }, IN],
        [ms, { opacity: 0, transform: T(5 * d, 0, 0.6, 0.9, 14 * d) }],
      ]);
    }
    embers(ms, hit);
  } else {
    track(u.veil, ms, [[0, { opacity: 0 }, OUT], [hit, { opacity: 1 }], [leave, { opacity: 1 }, SOFT], [ms, { opacity: 0 }]]);
    // dropped in with weight, settling on the drum
    track(u.move, ms, [
      [0, { opacity: 0, transform: T(0, -24, 0.7, 0.7) }, "cubic-bezier(.3,.3,.6,.8)"],
      [hit * 0.45, { opacity: 1, transform: T(0, -13, 0.88, 0.92) }, "cubic-bezier(.5,0,.9,.7)"],
      [hit, { opacity: 1, transform: T(0, 2.5, 1.05, 0.95) }, OUT],
      [hit + 130, { opacity: 1, transform: T(0, -1.2, 0.99, 1.015) }, SOFT],
      [hit + 280, { opacity: 1, transform: T(0, 0, 1) }, "linear"],
      [leave, { opacity: 1, transform: T(0, -1.5, 1.015) }, IN],
      [ms, { opacity: 0, transform: T(0, -12, 0.94) }],
    ]);
    track(u.glow, ms, [
      [0, { opacity: 0, transform: "scale(.6) rotate(0deg)" }, OUT], [hit + 200, { opacity: 0.9, transform: "scale(1) rotate(6deg)" }],
      [leave, { opacity: 0.7, transform: "scale(1.04) rotate(22deg)" }], [ms, { opacity: 0, transform: "scale(1.1) rotate(26deg)" }],
    ]);
    for (const [w, d] of [[u.left, 1], [u.right, -1]]) {
      track(w, ms, [
        [0, { opacity: 0, transform: T(6 * d, 0, 0.2, 0.75, -16 * d) }], [60, { opacity: 0, transform: T(6 * d, 0, 0.2, 0.75, -16 * d) }, OUT],
        [hit + 120, { opacity: 1, transform: T(-0.6 * d, 0, 1.07, 1, 4 * d) }, SOFT],
        [hit + 420, { opacity: 1, transform: T(0, 0, 1, 1, -1.5 * d) }, SOFT],
        [hit + 900, { opacity: 1, transform: T(0, 0, 1, 1.01, 1.2 * d) }, SOFT],
        [leave, { opacity: 1, transform: T(0, 0, 1, 1, -0.8 * d) }, IN],
        [ms, { opacity: 0, transform: T(5 * d, 0, 0.45, 0.85, -12 * d) }],
      ]);
    }
  }

  // the numeral stamps down on the beat
  const big = boss ? 2.1 : 1.7;
  track(u.num, ms, [
    [0, { opacity: 0, transform: `scale(${big})` }], [hit - 110, { opacity: 0, transform: `scale(${big})` }, IN],
    [hit + 30, { opacity: 1, transform: "scale(.92)" }, OUT], [hit + 170, { opacity: 1, transform: "scale(1.03)" }, SOFT],
    [hit + 300, { opacity: 1, transform: "scale(1)" }], [ms, { opacity: 1, transform: "scale(1)" }],
  ]);
  track(u.words, ms, [
    [0, { opacity: 0, transform: "translateX(18%)" }], [hit - 40, { opacity: 0, transform: "translateX(18%)" }, OUT],
    [hit + 260, { opacity: 1, transform: "translateX(0)" }], [ms, { opacity: 1, transform: "translateX(0)" }],
  ]);
  if (s.line) {
    const at = hit + (boss ? 220 : 120);
    track(u.ribbon, ms, [
      [0, { opacity: 0, transform: "translateY(-40%) scale(.3, .8)" }], [at, { opacity: 0, transform: "translateY(-40%) scale(.3, .8)" }, OUT],
      [at + 200, { opacity: 1, transform: "translateY(4%) scale(1.06, 1)" }, SOFT], [at + 360, { opacity: 1, transform: "translateY(0) scale(1)" }],
      [leave - 60, { opacity: 1, transform: "translateY(0) scale(1)" }, IN], [ms - 80, { opacity: 0, transform: "translateY(-30%) scale(.6, .9)" }], [ms, { opacity: 0, transform: "translateY(-30%) scale(.6, .9)" }],
    ]);
  }

  // a glint runs across the metal and the numeral
  const g0 = hit + 180, gl = boss ? 900 : 750;
  // the band is 30% of the crest wide and starts 10% left of it
  anim(u.sweep, [{ transform: "translateX(-60%) skewX(-20deg)" }, { transform: "translateX(330%) skewX(-20deg)" }], { duration: gl, delay: g0, easing: "cubic-bezier(.35,.2,.6,.9)" });
  const n0 = g0 + gl * 0.28, nl = gl * 0.5;
  anim(u.shine, [{ transform: "translateX(-100%)" }, { transform: "translateX(100%)" }], { duration: nl, delay: n0 });
  anim(u.shineIn, [{ transform: "translateX(100%)" }, { transform: "translateX(-100%)" }], { duration: nl, delay: n0 });
  if (!boss) sparks(g0 + gl * 0.3, s.kind === "champ");
}

// A few twinkles where the glint passes.
function sparks(at, champ) {
  const spots = champ ? [[23, 55, -120], [30, 30, -20], [50, 14, 140], [72, 31, 300], [77, 58, 400]] : [[20, 57, -120], [26, 32, -20], [50, 15, 140], [75, 32, 300], [80, 57, 400]];
  for (const [x, y, d] of spots) {
    const e = el("i", "", ui.sparks);
    e.style.left = `${x}%`; e.style.top = `${y}%`; e.style.backgroundImage = `url("${SPARK}")`;
    anim(e, [{ opacity: 0, transform: "scale(0) rotate(0deg)" }, { opacity: 1, transform: "scale(1) rotate(20deg)", offset: 0.35 }, { opacity: 0, transform: "scale(.2) rotate(50deg)" }], { duration: 560, delay: Math.max(0, at + d), easing: "ease-out" });
  }
}

// Embers burst from the crest as it lands and drift up over the field.
function embers(ms, hit) {
  const box = ui.stage.getBoundingClientRect(), W = innerWidth, H = innerHeight;
  const cx = box.left + box.width / 2, cy = box.top + box.height * 0.55;
  const n = Math.min(W, H) < 500 ? 28 : 44, rnd = (a, b) => a + Math.random() * (b - a);
  for (let i = 0; i < n; i++) {
    const e = el("i", "", ui.embers), burst = i < n * 0.35;
    const size = rnd(12, 28) * Math.max(0.75, Math.min(1.4, Math.min(W, H) / 720));
    e.style.width = e.style.height = `${size.toFixed(1)}px`;
    let x, y, keys, dur, delay;
    if (burst) {
      const a = rnd(0, Math.PI * 2), r0 = box.width * rnd(0.12, 0.25), r1 = box.width * rnd(0.4, 0.75);
      x = cx + Math.cos(a) * r0; y = cy + Math.sin(a) * r0 * 0.5;
      const dx = Math.cos(a) * (r1 - r0), dy = Math.sin(a) * (r1 - r0) * 0.6;
      dur = rnd(1000, 1800); delay = hit + rnd(0, 80);
      keys = [{ opacity: 0, transform: "translate(0,0) scale(1.3)", easing: "cubic-bezier(.1,.7,.3,1)" },
        { opacity: 1, transform: `translate(${dx * 0.7}px,${dy * 0.7}px) scale(1)`, offset: 0.3 },
        { opacity: 0, transform: `translate(${dx}px,${dy - 60}px) scale(.3)` }];
    } else {
      x = rnd(0.03, 0.97) * W; y = rnd(0.5, 1.05) * H;
      const rise = -rnd(0.25, 0.5) * H, sway = rnd(-60, 60);
      delay = rnd(100, 1500); dur = Math.min(rnd(1400, 2200), ms - delay);
      keys = [{ opacity: 0, transform: "translate(0,0) scale(.6)" },
        { opacity: 1, transform: `translate(${sway * 0.5}px,${rise * 0.25}px) scale(1)`, offset: 0.2 },
        { opacity: 0.8, transform: `translate(${-sway * 0.3}px,${rise * 0.65}px) scale(.8)`, offset: 0.65 },
        { opacity: 0, transform: `translate(${sway}px,${rise}px) scale(.3)` }];
    }
    e.style.left = `${(x - size / 2).toFixed(0)}px`; e.style.top = `${(y - size / 2).toFixed(0)}px`;
    anim(e, keys, { duration: dur, delay });
  }
}

// ---------- hooks for game.js ----------
// Call with every HUD refresh. `play(name)` sounds the sting.
export function watchSplash(hud, play) {
  if (!ui) { build(); preload(); }
  const s = watch.see(hud);
  if (!s) return;
  showSplash(s);
  play?.(s.sting);
}
// True while the splash holds the stage and lesser news should wait.
export const splashHolds = () => holding;
export function clearSplash() {
  stop();
  watch.reset();
  if (live) live.textContent = "";
  if (!ui) { build(); preload(); }
}
