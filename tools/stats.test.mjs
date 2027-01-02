// Checks what the tower panel tells the player about every tower and level.
// usage: node --test tools/stats.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { towerSheet, BANNER, BARRACKS } from "../web/stats3.js";
import { ROSTER_TOWERS } from "../web/roster.js";
import { UPGRADES } from "../web/campdefs.js";
import { perkIndex } from "../web/progress3.js";

const sel = (kind, tier, o = {}) => {
  const t = ROSTER_TOWERS[kind].tiers, d = t[tier];
  return { kind, tier, rank: 0, mode: 0, sell: 40, buff: 0, off: 0, damage: d.dmg || 0, range: d.range, cooldown: d.cd,
    upgrade: tier < 2 ? t[tier + 1].cost : 0, specA: tier === 2 ? t[3].cost : 0, specB: tier === 2 ? t[4].cost : 0, ...o };
};
const kit = (...keys) => keys.reduce((q, k) => { const u = perkIndex[k]; if (u < 30) q.lo |= 1 << u; else q.hi |= 1 << (u - 30); return q; }, { lo: 0, hi: 0 });
const clean = (s) => assert.doesNotMatch(JSON.stringify(s), /NaN|undefined|Infinity|null%|\d\.\d{3,}s/);

test("every tower and level reads cleanly", () => {
  ROSTER_TOWERS.forEach((t, kind) => t.tiers.forEach((_, tier) => {
    const s = towerSheet(sel(kind, tier), null);
    clean(s);
    assert.equal(s.main.length, 3, `${t.name} ${tier}`);
    for (const r of s.main) {
      assert.ok(r.say && r.text, `${t.name} ${r.key}`);
      assert.ok(existsSync(new URL(`../web${r.icon}`, import.meta.url)), r.icon);
    }
    assert.equal(s.state, tier < 2 ? "up" : tier === 2 ? "fork" : "max");
    assert.equal(s.rallies, kind === BARRACKS);
    assert.equal(s.aims, kind !== BANNER && kind !== BARRACKS);
    if (s.next) assert.ok(s.next.changes.length > 0);
    for (const c of s.specs) assert.ok(c.gist && c.blurb && c.changes.length > 0, c.name);
  }));
});

test("the next step is told with its direction", () => {
  const s = towerSheet(sel(0, 0), null);
  const dmg = s.next.changes.find((c) => c.key === "dmg"), rate = s.next.changes.find((c) => c.key === "rate");
  assert.deepEqual([dmg.from, dmg.to, dmg.good], ["11", "17", true]);
  assert.ok(rate.good, "a shorter reload is better");
  assert.equal(s.next.range, ROSTER_TOWERS[0].tiers[1].range);
  const slow = towerSheet(sel(0, 2), null).specs[0].changes.find((c) => c.key === "rate");
  assert.equal(slow.good, false);
});

test("what a tower enjoys carries into the preview", () => {
  const d = ROSTER_TOWERS[2].tiers;
  const s = towerSheet(sel(2, 0, { damage: d[0].dmg * 1.5, buff: 0.5 }), null);
  assert.equal(s.main[0].text, `${Math.round(d[0].dmg * 1.5)}`);
  assert.equal(s.next.changes.find((c) => c.key === "dmg").to, `${Math.round(d[1].dmg * 1.5)}`);
  assert.equal(s.buff, 0.5);
  const off = towerSheet(sel(2, 0, { buff: 0.5, off: 2.2 }), null);
  assert.deepEqual([off.off, off.buff], [3, 0]);
});

test("runs lock, train and count veterans", () => {
  const run = { specs: false };
  const shut = towerSheet(sel(0, 2, { specA: 0, specB: 0 }), run);
  assert.equal(shut.state, "locked");
  assert.match(shut.why, /Charter/);
  assert.match(towerSheet(sel(0, 2, { specA: 0, specB: 0 }), { quest: kit() }).why, /Armory/);
  const d = ROSTER_TOWERS[2].tiers[3];
  const vet = towerSheet(sel(2, 3, { rank: 2, upgrade: 300, damage: d.dmg * 1.24 }), run);
  assert.equal(vet.state, "train");
  assert.match(vet.veteran, /Veteran 2: \+24%/);
  assert.equal(vet.next.changes.find((c) => c.key === "dmg").to, `${Math.round(d.dmg * 1.36)}`);
  assert.equal(towerSheet(sel(BANNER, 3), run).state, "max");
});

test("armory perks show in the sheet", () => {
  const all = { quest: kit(...UPGRADES.map((u) => u.key)) };
  const b = ROSTER_TOWERS[BARRACKS].tiers[0];
  const s = towerSheet(sel(BARRACKS, 0, { damage: b.dmg * 1.5 }), all);
  assert.equal(s.rows.find((r) => r.key === "hp").text, `${Math.round(b.hp * 1.5)}`);
  assert.equal(s.rows.find((r) => r.key === "squad").text, "4");
  assert.ok(s.perks.length > 0);
  for (const p of s.perks) assert.ok(existsSync(new URL(`../web/ui/v3/camp/${p.key}.webp`, import.meta.url)), p.key);
  assert.ok(towerSheet(sel(6, 0), all).tags.includes("Hits flyers"));
  ROSTER_TOWERS.forEach((t, kind) => t.tiers.forEach((_, tier) => clean(towerSheet(sel(kind, tier), all))));
});
