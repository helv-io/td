// Guards that no seed reaches the player, and that the developer address
// `?seed=123&depth=&diff=` still opens the run it names.
// usage: node --test tools/seed.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { runFromQuery, runShortcut, newSeed } from "../web/run3.js";
import * as run3 from "../web/run3.js";
import { GEN_MAP } from "../web/wire3.js";

const web = new URL("../web/", import.meta.url);
const read = (f) => readFileSync(new URL(f, web), "utf8");
const files = (ext) => readdirSync(web).filter((f) => f.endsWith(ext));
const SEED = /seed/i;

// Every string in a script: { text, holes } where holes are the `${}` bodies.
function strings(src) {
  const out = [];
  let i = 0, prev = "";
  const code = (stop) => {
    let depth = 0;
    while (i < src.length) {
      const c = src[i], d = src[i + 1];
      if (c === "/" && d === "/") { while (i < src.length && src[i] !== "\n") i++; continue; }
      if (c === "/" && d === "*") { i = src.indexOf("*/", i + 2) + 2; continue; }
      if (c === '"' || c === "'") { out.push({ text: quoted(c), holes: [] }); prev = "a"; continue; }
      if (c === "`") { i++; out.push(template()); prev = "a"; continue; }
      if (c === "/" && (prev === "" || /[(,=:[!&|?{};+\-*%<>~^]/.test(prev) || /\b(return|of|in|typeof|case)$/.test(src.slice(Math.max(0, i - 12), i).trimEnd()))) {
        i++;
        let cls = false;
        while (i < src.length && (cls || src[i] !== "/") && src[i] !== "\n") {
          if (src[i] === "\\") i++;
          else if (src[i] === "[") cls = true;
          else if (src[i] === "]") cls = false;
          i++;
        }
        i++; prev = "a"; continue;
      }
      if (c === "{") depth++;
      if (c === "}") { if (stop && !depth) return; depth--; }
      if (!/\s/.test(c)) prev = c;
      i++;
    }
  };
  const quoted = (q) => {
    let s = "";
    for (i++; i < src.length && src[i] !== q; i++) { if (src[i] === "\\") i++; s += src[i]; }
    i++;
    return s;
  };
  const template = () => {
    let text = "";
    const holes = [];
    while (i < src.length && src[i] !== "`") {
      if (src[i] === "\\") { text += src[i + 1]; i += 2; }
      else if (src[i] === "$" && src[i + 1] === "{") {
        i += 2;
        const from = i;
        prev = "";
        code(true);
        holes.push(src.slice(from, i));
        text += " ";
        i++;
      } else text += src[i++];
    }
    i++;
    return { text, holes };
  };
  code(false);
  return out;
}

// The only places a script may name the seed in a string.
const ALLOWED = {
  "run3.js": (s) => s.text === "seed", // reads the developer parameter
  "game.js": (s) => s.text === "seed", // writes it back to the address bar
};
// Scripts that write the interface are held strictly. Renderers and plumbing
// may use seeds of their own in keys and shaders; there only words a player
// could read count.
const STRICT = /^(game|camp3|menu3|run3|account3|ui3|splash3|panel3|stats3|float3|fold3|hold3|roster|campdefs|book3|deeds3|deedbook3|hands3|preview3|deedkeep3)\.js$/;
const prose = (t) => /\bseeds?\b/i.test(t) && (/\bSeed\b/.test(t) || /[a-z] [a-z]/i.test(t)) && !/[;{}=]|uniform|float/.test(t);

test("the string reader sees copy and skips comments", () => {
  const got = strings('// "Seed"\nconst a = /["\']/g, b = `x ${c ? `Seed ${d.seed}` : "y"} z`; /* \'seed\' */ f(\'w\');');
  assert.deepEqual(got.map((s) => s.text).sort(), ["Seed  ", "w", "x   z", "y"]);
  assert.ok(got.some((s) => s.holes.includes("d.seed")));
  assert.ok(prose("New seed each try") && prose("Seed  ") && !prose("uSeed") && !prose("uniform float seed;"));
});

test("no script puts a seed on screen", () => {
  for (const f of files(".js")) {
    const src = read(f), all = strings(src);
    if (!STRICT.test(f)) {
      for (const s of all) assert.ok(!prose(s.text), `${f} shows a seed: "${s.text.slice(0, 80)}"`);
      continue;
    }
    for (const s of all) {
      const hit = SEED.test(s.text) || s.holes.some((h) => SEED.test(h.replace(/(["'`])(?:\\.|(?!\1).)*\1/g, "")));
      if (hit) assert.ok(ALLOWED[f]?.(s), `${f} shows a seed: "${s.text.slice(0, 80)}" ${s.holes.join(" | ").slice(0, 80)}`);
    }
    assert.doesNotMatch(src, /(textContent|innerText|innerHTML|title|placeholder)\s*=\s*[^;\n]*\bseed\b/i, `${f} writes a seed to the page`);
    assert.doesNotMatch(src, /run-seed|rdice|runUrl/, `${f} still holds the seed controls`);
  }
});

test("pages, styles and the manifest hold no seed", () => {
  for (const f of [...files(".html"), ...files(".css"), "manifest.webmanifest"]) assert.doesNotMatch(read(f), SEED, f);
  for (const s of JSON.parse(read("manifest.webmanifest")).shortcuts) assert.equal(runFromQuery(new URL(s.url, "https://td.test").searchParams), null, s.name);
});

test("sharing carries the plain address", () => {
  const src = read("game.js"), from = src.indexOf("async function shareGame"), share = src.slice(from, src.indexOf("\n}\n", from));
  assert.match(share, /url: location\.origin \+ "\/"/);
  assert.doesNotMatch(share, /data\.url\s*=|seed|search|href/i);
  assert.equal(run3.runUrl, undefined);
});

test("the developer parameter still works", () => {
  const q = (s) => runFromQuery(new URLSearchParams(s));
  assert.equal(q(""), null);
  assert.equal(q("?map=1&depth=3"), null);
  assert.deepEqual(q("?seed=123"), { seed: 123, map: GEN_MAP, diff: 1 });
  assert.deepEqual(q("?seed=123&depth=6&diff=2"), { seed: 123, map: GEN_MAP + 6, diff: 2 });
  assert.deepEqual(q("?seed=7&depth=99&diff=-4"), { seed: 7, map: GEN_MAP + 20, diff: 0 });
  assert.deepEqual(q("?seed=7&depth=x&diff=0"), { seed: 7, map: GEN_MAP, diff: 0 });
  assert.equal(q("?seed=4294967297").seed, 1);
  // words hash the same way every time
  assert.equal(q("?seed=dragon").seed, q("?seed=dragon").seed);
  assert.notEqual(q("?seed=dragon").seed, q("?seed=wyvern").seed);
  assert.equal(q("?seed=a").seed, 0xe40c292c);
  // an empty one rolls a fresh seed
  for (const s of ["?seed=", "?seed", "?seed=%20"]) {
    const r = q(s);
    assert.ok(Number.isInteger(r.seed) && r.seed >= 1 && r.seed <= 999999, s);
    assert.deepEqual([r.map, r.diff], [GEN_MAP, 1]);
  }
  assert.ok(new Set(Array.from({ length: 20 }, newSeed)).size > 1);
  // and the game writes it back into the address bar
  const game = read("game.js");
  assert.match(game, /runFromQuery\(/);
  assert.match(game, /direct\.seed/);
  assert.match(game, /url\.searchParams\.set\("seed", seed\)/);
  assert.match(game, /history\.replaceState\(null, "", url\)/);
});

test("the app shortcut starts a fresh run", () => {
  const s = JSON.parse(read("manifest.webmanifest")).shortcuts.find((s) => /run/i.test(s.name));
  const r = runShortcut(new URL(s.url, "https://td.test").searchParams);
  assert.deepEqual([r.map, r.diff], [GEN_MAP, 1]);
  assert.equal(runShortcut(new URLSearchParams("?seed=4")), null);
});
