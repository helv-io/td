import test from "node:test";
import assert from "node:assert/strict";
import { STAGES, UPGRADES, ECON } from "../web/campdefs.js";
import * as P from "../web/progress3.js";
import { cleanDoc, merge, sameDoc, hasProgress } from "../web/merge3.js";

// A player on one device, using the game's own bookkeeping.
function player(doc) {
  const d = cleanDoc(doc);
  const p = P.clean(d.campaign);
  return {
    p, d,
    win(stage, stars = 3, variant = 0, pay = 50) { P.settle(p, { stage, variant, cleared: 6, stars, renown: pay }, true); return this; },
    lose(stage, pay = 20) { P.settle(p, { stage, variant: 0, cleared: 3, stars: 0, renown: pay }, false); return this; },
    buy(key) { assert.ok(P.buy(p, P.perkIndex[key]), `can buy ${key}`); return this; },
    reset() { const g = p.gen + 1; Object.assign(p, P.clean({ gen: g })); return this; },
    get doc() { return cleanDoc({ ...d, campaign: p }); },
  };
}
const cost = (k) => UPGRADES[P.perkIndex[k]].cost;
const first = (i, stars = 3) => STAGES[i].pay[0][1] + stars * ECON.star;

test("junk becomes an empty record", () => {
  for (const junk of [null, 7, "x", [], { campaign: 3, run: [], flags: "tower", settings: { shake: { on: "yes" } } }]) {
    assert.ok(sameDoc(cleanDoc(junk), cleanDoc(null)));
  }
  const d = cleanDoc({ campaign: { stars: { wheatfield: 99, nowhere: 2 }, earned: 1e300, owned: ["mark", "mark", "bogus"], fresh: ["t:mage"] }, run: { wave: -4, score: 1.9 }, quick: { stars: { "greenvale.1": 2, "x.1": 3 } }, flags: ["book", "nope"] });
  assert.deepEqual(d.campaign.stars, { wheatfield: 3 });
  assert.equal(d.campaign.earned, 1e9);
  assert.deepEqual(d.campaign.owned, ["mark"]);
  assert.equal(d.campaign.fresh, undefined);
  assert.deepEqual(d.run, { wave: 0, score: 1, runs: 0 });
  assert.deepEqual(d.quick.stars, { "greenvale.1": 2 });
  assert.deepEqual(d.flags, ["book"]);
  assert.ok(!hasProgress(cleanDoc({ flags: ["hint"] })));
});

test("one device at a time carries its progress over exactly", () => {
  const a = player().win(0).win(1).buy("mark");
  const s1 = merge(null, null, a.doc);
  assert.deepEqual(s1, a.doc);
  const b = player(s1).win(2, 2).lose(3).buy("chest");
  const s2 = merge(s1, s1, b.doc);
  assert.deepEqual(s2, b.doc);
  // the idle device catches up
  assert.deepEqual(merge(s2, s1, a.doc), s2);
});

test("progress made on two devices at once adds up", () => {
  const base = player().win(0).win(1).doc;
  const a = player(base).lose(2, 30).buy("mark");
  const b = player(base).win(2, 2, 0, 60).buy("chest");
  const m = merge(merge(base, base, a.doc), base, b.doc).campaign;
  assert.equal(m.earned, base.campaign.earned + 30 + 60 + first(2, 2));
  assert.equal(m.spent, cost("mark") + cost("chest"));
  assert.equal(m.stats.plays, 4);
  assert.equal(m.stats.wins, 3);
  assert.equal(m.stars[STAGES[2].key], 2);
  assert.deepEqual(new Set(m.owned), new Set(["mark", "chest"]));
});

test("the same first clear and the same purchase count once", () => {
  const base = player().win(0).doc;
  const a = player(base).win(1, 2).win(0, 0, 1).buy("mark");
  const b = player(base).win(1, 3).win(0, 0, 1).buy("mark");
  const m = merge(merge(base, base, a.doc), base, b.doc).campaign;
  assert.equal(m.earned, base.campaign.earned + 200 + first(1, 3) + STAGES[0].pay[1][1]);
  assert.equal(m.spent, cost("mark"));
  assert.equal(m.stars[STAGES[1].key], 3);
  assert.deepEqual(m.heroic, [STAGES[0].key]);
});

test("renown spent twice over leaves no debt", () => {
  const base = cleanDoc({ campaign: { earned: 150, stats: { plays: 1 } } });
  const a = player(base).buy("mark"), b = player(base).buy("chest");
  const m = merge(merge(base, base, a.doc), base, b.doc).campaign;
  assert.equal(m.owned.length, 2);
  assert.equal(m.spent, 150);
});

test("a reset wins over an older device", () => {
  const base = player().win(0).win(1).doc;
  const reset = merge(base, base, player(base).reset().win(0, 1).doc);
  assert.equal(reset.campaign.gen, 1);
  const stale = player(base).win(2).doc;
  assert.deepEqual(merge(reset, base, stale), reset);
  // two resets made apart merge with each other
  const other = player(base).reset().lose(0, 10).doc;
  const m = merge(reset, base, other).campaign;
  assert.equal(m.gen, 1);
  assert.equal(m.stats.plays, 2);
});

test("guest progress joins an account whatever was reset before", () => {
  const account = player({ campaign: { gen: 3 } }).win(0).win(1).doc;
  const guest = player().win(0, 1).doc;
  const m = merge(account, null, guest).campaign;
  assert.equal(m.gen, 3);
  assert.equal(m.stars.wheatfield, 3);
  assert.equal(m.earned, account.campaign.earned + 50);
  const again = merge(guest, null, account).campaign;
  assert.equal(again.gen, 0);
  assert.equal(again.stars.wolfden, 3);
});

test("records, unlocks and tallies outside the campaign", () => {
  const base = cleanDoc({ run: { wave: 10, score: 900, runs: 2 }, quick: { stars: { "greenvale.1": 2 }, wins: 1 }, flags: ["tower"] });
  const a = cleanDoc({ run: { wave: 14, score: 1000, runs: 3 }, quick: { stars: { "greenvale.1": 2, "ironridge.0": 1 }, wins: 2 }, flags: ["tower", "hold"], seen: { towers: ["archer"], foes: ["goblin"] } });
  const b = cleanDoc({ run: { wave: 12, score: 1500, runs: 4 }, quick: { stars: { "greenvale.1": 3 }, wins: 3 }, flags: ["tower", "hint"], seen: { towers: ["mage"] } });
  const m = merge(merge(base, base, a), base, b);
  assert.deepEqual(m.run, { wave: 14, score: 1500, runs: 5 });
  assert.deepEqual(m.quick, { stars: { "greenvale.1": 3, "ironridge.0": 1 }, wins: 4 });
  assert.deepEqual(m.flags, ["tower", "hold", "hint"]);
  assert.deepEqual(new Set(m.seen.towers), new Set(["archer", "mage"]));
  assert.deepEqual(m.seen.foes, ["goblin"]);
});

test("settings take the newer change", () => {
  const s = (settings) => cleanDoc({ settings });
  const base = s({ shake: { on: true, at: 100 } });
  const off = s({ shake: { on: false, at: 200 } });
  const on = s({ shake: { on: true, at: 300 }, endless: { on: true, at: 300 } });
  assert.deepEqual(merge(off, base, base).settings, off.settings);
  assert.deepEqual(merge(base, base, off).settings, off.settings);
  assert.deepEqual(merge(off, base, on).settings, on.settings);
  assert.deepEqual(merge(on, base, off).settings, on.settings);
  // the only change wins even from a slow clock
  const slow = s({ shake: { on: false, at: 50 } });
  assert.deepEqual(merge(base, base, slow).settings, slow.settings);
  // joining keeps the account's settings and adopts missing ones
  assert.deepEqual(merge(off, null, on).settings, { shake: off.settings.shake, endless: on.settings.endless });
});

test("volume levels sync like other settings", () => {
  const s = (settings) => cleanDoc({ settings });
  assert.deepEqual(s({ music: { on: 250, at: 1 }, effects: { on: -4, at: 1 }, shake: { on: 40, at: 1 } }).settings, { music: { on: 100, at: 1 }, effects: { on: 0, at: 1 } });
  assert.deepEqual(s({ music: { on: true, at: 1 }, effects: { on: "9", at: 1 } }).settings, {});
  const base = s({ music: { on: 60, at: 100 } }), low = s({ music: { on: 0, at: 200 } });
  assert.equal(merge(base, base, low).settings.music.on, 0);
  assert.equal(merge(low, base, base).settings.music.on, 0);
});

test("merging is stable", () => {
  const a = player().win(0).win(1).buy("mark").doc;
  const b = player(a).win(2).doc;
  const m = merge(a, a, b);
  assert.deepEqual(merge(m, m, m), m);
  assert.deepEqual(merge(m, null, null), m);
  assert.deepEqual(cleanDoc(JSON.parse(JSON.stringify(m))), m);
});
