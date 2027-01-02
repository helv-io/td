import test from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createApp } from "./app.mjs";
import { googleVerifier } from "./google.mjs";
import { openStore } from "./store.mjs";
import { fakeGoogle, listen, CLIENT_ID } from "./testing.mjs";
import { cleanDoc, merge, sameDoc, SCHEMA, ACHIEVEMENTS, MAP_KEYS } from "../web/merge3.js";
import { DEED_IDS, TALLIES, BESTS, MARKS } from "../web/deeds3.js";
import { STAGES, UPGRADES } from "../web/campdefs.js";
import { ROSTER_TOWERS, ROSTER_FOES } from "../web/roster.js";

const doc = (deeds, more = {}) => cleanDoc({ ...more, deeds });
const none = { got: {}, tally: {}, best: {}, marks: [] };

test("junk achievements are dropped", () => {
  for (const junk of [null, 3, "x", [], { got: [], tally: 5, marks: "a" }]) assert.deepEqual(doc(junk).deeds, none);
  const d = doc({ got: { vale: 1500.7, ridge: -1, mere: "soon", nope: 5, hold: 0, __proto__: 4 }, tally: { kills: 12.9, gold: 1e20, nope: 3, fire: -2 }, best: { wave: 30, kills: 4 }, marks: [MARKS[1], "nope", MARKS[0], MARKS[1]] });
  assert.deepEqual(d.deeds, { got: { hold: 0, vale: 1500 }, tally: { kills: 12, gold: 1e9 }, best: { wave: 30 }, marks: [MARKS[0], MARKS[1]] });
  assert.deepEqual(cleanDoc(JSON.parse('{"deeds":{"got":{"__proto__":{"vale":1},"constructor":5}}}')).deeds, none);
});

test("old saves keep their achievements", () => {
  const old = { v: 1, flags: ["tower", "endless", "hint"], run: { wave: 26, runs: 2 } };
  const d = cleanDoc(old);
  assert.equal(d.v, SCHEMA);
  assert.equal(SCHEMA, 1, "older clients can still sync");
  assert.deepEqual(d.deeds.got, { tower: 0, endless: 0 });
  assert.deepEqual(d.flags, ["tower", "endless", "hint"]);
  // and older clients still see the first seven
  assert.deepEqual(doc({ got: { guard: 50, vale: 60 } }).flags, ["guard"]);
});

test("unlocks are unioned and the earliest date wins", () => {
  const a = doc({ got: { vale: 200, ridge: 300, hold: 0 } }), b = doc({ got: { vale: 100, mere: 400, hold: 500 } });
  const want = { hold: 500, vale: 100, ridge: 300, mere: 400 };
  assert.deepEqual(merge(a, null, b).deeds.got, want);
  assert.deepEqual(merge(b, null, a).deeds.got, want);
  assert.deepEqual(merge(a, a, b).deeds.got, want);
  // an unlock is never taken back
  assert.deepEqual(merge(a, a, doc(none)).deeds.got, a.deeds.got);
});

test("tallies add up, bests keep the higher and marks are unioned", () => {
  const base = doc({ tally: { kills: 100 }, best: { wave: 20 }, marks: [MARKS[0]] });
  const a = doc({ tally: { kills: 150, gold: 10 }, best: { wave: 25, streak: 8 }, marks: [MARKS[0], MARKS[2]] });
  const b = doc({ tally: { kills: 130, gold: 5 }, best: { wave: 22, streak: 12 }, marks: [MARKS[1]] });
  const m = merge(merge(base, base, a), base, b);
  assert.deepEqual(m.deeds, { got: {}, tally: { kills: 180, gold: 15 }, best: { wave: 25, streak: 12 }, marks: MARKS.slice(0, 3) });
  assert.deepEqual(merge(m, m, m), m);
  assert.deepEqual(merge(m, null, null), m);
  assert.ok(sameDoc(cleanDoc(JSON.parse(JSON.stringify(m))), m));
  // a campaign reset leaves achievements alone
  assert.deepEqual(merge(m, m, { ...m, campaign: { gen: 1 } }).deeds, m.deeds);
});

test("an older client takes nothing away", () => {
  const held = doc({ got: { vale: 100, tower: 90 }, tally: { kills: 40 } });
  const { deeds, ...old } = held;
  const sent = { ...old, flags: ["tower", "meteor"], run: { wave: 9, score: 1, runs: 1 } };
  const m = merge(held, old, sent);
  assert.deepEqual(m.deeds, { ...deeds, got: { meteor: 0, tower: 90, vale: 100 } });
  // the same device, updated, with a base from before
  const up = merge(m, old, doc({ tally: { kills: 7 } }, { flags: ["tower"] }));
  assert.equal(up.deeds.tally.kills, 47);
});

test("a full record fits in one request", () => {
  const keys = STAGES.map((s) => s.key), big = 1e9;
  const full = cleanDoc({
    campaign: { gen: 99, stars: Object.fromEntries(keys.map((k) => [k, 3])), heroic: keys, iron: keys, earned: big, spent: big, owned: UPGRADES.map((u) => u.key), met: ROSTER_FOES.map((f) => f.key), stats: { plays: big, wins: big, legendTries: big, legendWins: big, legendBest: big } },
    run: { wave: big, score: big, runs: big },
    quick: { stars: Object.fromEntries(MAP_KEYS.flatMap((m) => [0, 1, 2].map((d) => [`${m}.${d}`, 3]))), wins: big },
    flags: [...ACHIEVEMENTS, "hint", "rangehint"],
    seen: { towers: ROSTER_TOWERS.map((t) => t.key), foes: ROSTER_FOES.map((f) => f.key) },
    deeds: { got: Object.fromEntries(DEED_IDS.map((id) => [id, 1.9e12])), tally: Object.fromEntries(TALLIES.map((k) => [k, big])), best: Object.fromEntries(BESTS.map((k) => [k, big])), marks: MARKS },
  });
  assert.equal(Object.keys(full.deeds.got).length, DEED_IDS.length);
  const body = JSON.stringify({ account: "x".repeat(22), device: "d".repeat(64), seq: 1e9, epoch: "e".repeat(12), base: full, doc: full });
  assert.ok(body.length < 32 * 1024, `${body.length} bytes, the limit is 64 KiB`);
});

test("achievements travel through the server", async () => {
  const google = await fakeGoogle(), dir = mkdtempSync(join(tmpdir(), "td-"));
  let now = 1.8e12;
  const store = openStore(join(dir, "td.sqlite"), { now: () => now });
  const server = createServer(createApp({ clientId: CLIENT_ID, store, verifyToken: googleVerifier({ clientId: CLIENT_ID, certsUrl: google.url }), log: { warn() {}, error(e) { throw e; } } }));
  const url = await listen(server);
  const client = async () => {
    const c = { cookie: "", device: `dev${Math.random().toString(36).slice(2, 12)}`, seq: 0, epoch: null, base: null };
    const call = async (path, body) => {
      const res = await fetch(url + path, { method: "POST", headers: { "content-type": "application/json", cookie: c.cookie }, body: JSON.stringify(body) });
      const set = res.headers.get("set-cookie");
      if (set) c.cookie = set.split(";")[0];
      assert.equal(res.status, 200);
      return res.json();
    };
    c.user = (await call("/api/auth/google", { credential: google.token({ sub: "deeds" }) })).user;
    c.request = (d) => ({ account: c.user.id, device: c.device, seq: ++c.seq, epoch: c.epoch, base: c.base, doc: d });
    c.send = async (req) => { const r = await call("/api/sync", req); c.epoch = r.epoch; c.base = r.doc; return r.doc; };
    c.sync = (d) => c.send(c.request(d));
    return c;
  };
  try {
    const phone = await client(), desk = await client();
    // a save from before achievements had dates
    await phone.sync({ v: SCHEMA, flags: ["tower"] });
    const first = await desk.sync(doc({ got: { vale: now - 5000 }, tally: { kills: 100 } }));
    assert.deepEqual(first.deeds.got, { vale: now - 5000, tower: 0 });
    await phone.sync(phone.base);
    const req = phone.request(doc({ got: { ...phone.base.deeds.got, ridge: now + 9e9 }, tally: { kills: 130 } }));
    await phone.send(req);
    const again = await phone.send(req);
    assert.equal(again.deeds.tally.kills, 130, "a repeated request counts once");
    assert.equal(again.deeds.got.ridge, now, "no unlock lies in the future");
    now += 1000;
    const both = await desk.sync(doc({ got: { ...desk.base.deeds.got, ridge: now - 3000, mere: now }, tally: { kills: 120 } }));
    assert.equal(both.deeds.tally.kills, 150);
    assert.equal(both.deeds.got.ridge, now - 3000);
    assert.deepEqual(store.read("deeds").doc.deeds, both.deeds);
  } finally {
    server.closeAllConnections(); server.close(); google.close(); store.close(); rmSync(dir, { recursive: true });
  }
});
