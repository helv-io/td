import test, { before, after } from "node:test";
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { mkdtempSync, rmSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createApp } from "./app.mjs";
import { googleVerifier, TokenError, KeysUnavailable } from "./google.mjs";
import { openStore } from "./store.mjs";
import { fakeGoogle, listen, CLIENT_ID } from "./testing.mjs";
import { cleanDoc } from "../web/merge3.js";

const quiet = { warn() {}, error(e) { if (e instanceof Error) throw e; } };
let google, store, server, url, dir;

before(async () => {
  google = await fakeGoogle();
  dir = mkdtempSync(join(tmpdir(), "td-"));
  store = openStore(join(dir, "td.sqlite"));
  server = createServer(createApp({ clientId: CLIENT_ID, store, verifyToken: googleVerifier({ clientId: CLIENT_ID, certsUrl: google.url }), log: quiet }));
  url = await listen(server);
});
after(() => { server.closeAllConnections(); server.close(); google.close(); store.close(); rmSync(dir, { recursive: true }); });

// A browser with its own cookie jar.
function client(base = url) {
  const c = { cookie: "", device: `dev${Math.random().toString(36).slice(2, 12)}`, seq: 0, epoch: null, base: null, user: null };
  c.call = async (path, body, headers = {}) => {
    const res = await fetch(base + path, {
      method: body === undefined ? "GET" : "POST",
      headers: { ...(body === undefined ? {} : { "content-type": "application/json" }), ...(c.cookie ? { cookie: c.cookie } : {}), ...headers },
      body: body === undefined ? undefined : typeof body === "string" ? body : JSON.stringify(body),
    });
    const set = res.headers.get("set-cookie");
    if (set) c.cookie = /Max-Age=0/.test(set) ? "" : set.split(";")[0];
    return { status: res.status, headers: res.headers, body: await res.json() };
  };
  c.signIn = async (sub = "1001") => { const r = await c.call("/api/auth/google", { credential: google.token({ sub }) }); c.user = r.body.user; return r; };
  c.request = (doc) => ({ account: c.user.id, device: c.device, seq: ++c.seq, epoch: c.epoch, base: c.base, doc: cleanDoc(doc) });
  c.sync = async (doc) => { const r = await c.call("/api/sync", c.request(doc)); assert.equal(r.status, 200); c.epoch = r.body.epoch; c.base = r.body.doc; return r.body.doc; };
  return c;
}

test("ID tokens are checked", async () => {
  const g = await fakeGoogle();
  let skew = 0;
  const verify = googleVerifier({ clientId: CLIENT_ID, certsUrl: g.url, now: () => Date.now() + skew });
  const t = Math.floor(Date.now() / 1000);
  assert.equal((await verify(g.token())).sub, "1001");
  assert.equal((await verify(g.token({ iss: "accounts.google.com" }))).sub, "1001");
  assert.equal(g.fetches, 1, "keys are cached");
  const [h, , s] = g.token().split(".");
  const forged = `${h}.${Buffer.from(JSON.stringify({ iss: "accounts.google.com", aud: CLIENT_ID, sub: "2", exp: t + 99 })).toString("base64url")}.${s}`;
  const bad = [
    undefined, "", "a.b", "a.b.c", forged,
    g.token({}, { key: g.other() }),
    g.token({}, { head: { alg: "none" } }),
    g.token({}, { head: { alg: "HS256" } }),
    g.token({}, { head: { kid: "unknown" } }),
    g.token({ iss: "https://evil.example" }),
    g.token({ aud: "someone-else" }),
    g.token({ aud: [CLIENT_ID, "x"] }),
    g.token({ exp: t - 600 }),
    g.token({ exp: undefined }),
    g.token({ iat: t + 3600 }),
    g.token({ sub: "" }),
  ];
  for (const tok of bad) await assert.rejects(verify(tok), TokenError);
  assert.equal(g.fetches, 1, "unknown keys do not hammer Google");
  // Google rotates its keys
  g.rotate(); skew = 120_000;
  assert.equal((await verify(g.token())).sub, "1001");
  assert.equal(g.fetches, 2);
  // held keys survive an outage
  g.down = true; skew = 7200_000;
  assert.equal((await verify(g.token({ exp: t + 9000 }))).sub, "1001");
  await assert.rejects(googleVerifier({ clientId: CLIENT_ID, certsUrl: g.url })(g.token()), KeysUnavailable);
  g.close();
});

test("sign in, sync across two devices, sign out", async () => {
  const phone = client(), desk = client();
  const probe = await phone.call("/api/session");
  assert.deepEqual(probe.body, { clientId: CLIENT_ID, account: null, schema: 1 });
  assert.equal(probe.headers.get("cache-control"), "no-store");
  assert.equal((await phone.call("/api/sync", {})).status, 401);

  const r = await phone.signIn();
  assert.equal(r.status, 200);
  assert.equal(r.body.user.name, "Test Knight");
  const cookie = r.headers.get("set-cookie");
  assert.match(cookie, /HttpOnly/); assert.match(cookie, /SameSite=Lax/); assert.doesNotMatch(cookie, /Secure/);
  assert.equal((await phone.call("/api/session")).body.account, phone.user.id);

  await phone.sync({ campaign: { stars: { wheatfield: 2 }, earned: 200, stats: { plays: 1, wins: 1 } } });
  await desk.signIn();
  const joined = await desk.sync({ campaign: { stars: { wheatfield: 3 }, earned: 150, stats: { plays: 1, wins: 1 } }, run: { wave: 9, score: 500, runs: 1 } });
  assert.equal(joined.campaign.stars.wheatfield, 3);
  assert.equal(joined.campaign.stats.plays, 2);
  assert.deepEqual(await phone.sync(phone.base), joined);

  // another account sees none of it
  const other = client();
  await other.signIn("2002");
  assert.deepEqual(await other.sync({}), cleanDoc(null));
  assert.equal((await other.call("/api/sync", { ...other.request({}), account: phone.user.id })).status, 409);

  const kept = phone.cookie;
  assert.equal((await phone.call("/api/auth/logout", {})).status, 200);
  phone.cookie = kept;
  assert.equal((await phone.call("/api/sync", phone.request({}))).status, 401);
  assert.equal((await desk.call("/api/session")).body.account, desk.user.id);
});

test("deleting an account erases it everywhere", async () => {
  const a = client(), b = client(), other = client();
  await a.signIn("erase-me-7007"); await b.signIn("erase-me-7007"); await other.signIn("8008");
  await a.sync({ run: { runs: 4 } }); await b.sync({}); await other.sync({ run: { runs: 2 } });
  assert.equal((await client().call("/api/account/delete", { account: a.user.id })).status, 401);
  assert.equal((await a.call("/api/account/delete", { account: other.user.id })).status, 409);
  assert.equal((await a.call("/api/account/delete", { account: a.user.id }, { "sec-fetch-site": "cross-site" })).status, 403);
  assert.ok(readFileSync(join(dir, "td.sqlite")).includes("erase-me-7007"));
  assert.equal((await a.call("/api/account/delete", { account: a.user.id })).status, 200);
  assert.equal(a.cookie, "");
  assert.equal(store.read("erase-me-7007"), null);
  assert.ok(!readFileSync(join(dir, "td.sqlite")).includes("erase-me-7007"), "nothing of it stays in the file");
  assert.equal((await b.call("/api/sync", b.request({ run: { runs: 5 } }))).status, 401);
  assert.equal(store.read("erase-me-7007"), null);
  assert.equal((await other.sync(other.base)).run.runs, 2);
  const again = client();
  await again.signIn("erase-me-7007");
  assert.equal((await again.sync({})).run.runs, 0);
});

test("a repeated request is applied once", async () => {
  const c = client();
  await c.signIn("3003");
  await c.sync({ run: { runs: 1 } });
  const req = c.request({ run: { runs: 2 } });
  assert.equal((await c.call("/api/sync", req)).body.doc.run.runs, 2);
  assert.equal((await c.call("/api/sync", req)).body.doc.run.runs, 2);
});

test("a base from a lost store restores the whole record", async () => {
  const c = client();
  await c.signIn("4004");
  c.epoch = "gone"; c.base = cleanDoc({ run: { runs: 5, wave: 20 } });
  assert.equal((await c.sync({ run: { runs: 6, wave: 20 } })).run.runs, 6);
});

test("bad requests are refused", async () => {
  const c = client();
  assert.equal((await c.call("/api/auth/google", { credential: "nope" })).status, 401);
  await c.signIn("5005");
  const ok = c.request({});
  assert.equal((await c.call("/api/sync", "{")).status, 400);
  assert.equal((await c.call("/api/sync", "[]")).status, 400);
  assert.equal((await c.call("/api/sync", { ...ok, seq: 0 })).status, 400);
  assert.equal((await c.call("/api/sync", { ...ok, device: "x" })).status, 400);
  assert.equal((await c.call("/api/sync", { ...ok, doc: 5 })).status, 400);
  assert.equal((await c.call("/api/sync", { ...ok, doc: { v: 99 } })).status, 426);
  assert.equal((await c.call("/api/sync", { ...ok, pad: "x".repeat(70000) })).status, 413);
  assert.equal((await c.call("/api/sync", ok, { "content-type": "text/plain" })).status, 415);
  assert.equal((await c.call("/api/sync", ok, { "sec-fetch-site": "cross-site" })).status, 403);
  assert.equal((await c.call("/api/sync", ok, { origin: "https://evil.example" })).status, 403);
  assert.equal((await c.call("/api/sync", ok, { origin: url })).status, 200);
  assert.equal((await c.call("/api/nothing")).status, 404);
  assert.equal((await c.call("/api/sync")).status, 404);
});

test("cookies are Secure behind https", async () => {
  const r = await client().call("/api/auth/google", { credential: google.token() }, { origin: "https://td.example", "sec-fetch-site": "same-origin" });
  assert.match(r.headers.get("set-cookie"), /; Secure/);
  const r2 = await client().call("/api/auth/google", { credential: google.token() }, { "x-forwarded-proto": "https" });
  assert.match(r2.headers.get("set-cookie"), /; Secure/);
});

test("progress survives a restart and sessions expire", () => {
  const path = join(dir, "keep.sqlite");
  let t = 1_000_000;
  const open = () => openStore(path, { sessionDays: 10, now: () => t });
  let s = open();
  const token = s.openSession("77");
  s.sync("77", { device: "device-1", seq: 1, doc: cleanDoc({ run: { runs: 3 }, settings: { shake: { on: false, at: 9e12 } } }) });
  s.close();
  assert.ok(!readFileSync(path).includes(token), "session tokens are stored hashed");
  s = open();
  assert.equal(s.read("77").doc.run.runs, 3);
  assert.equal(s.read("77").doc.settings.shake.at, t);
  assert.deepEqual(s.session(token), { sub: "77", renewed: false });
  t += 5 * 86400_000;
  assert.deepEqual(s.session(token), { sub: "77", renewed: true });
  t += 9 * 86400_000;
  assert.ok(s.session(token));
  t += 11 * 86400_000;
  assert.equal(s.session(token), null);
  const many = Array.from({ length: 25 }, () => s.openSession("77"));
  assert.equal(s.session(many[0]), null);
  assert.ok(s.session(many[24]));
  s.close();
});

test("without a client id sign-in is off, and floods are slowed", async () => {
  const off = createServer(createApp());
  const c = client(await listen(off));
  assert.deepEqual((await c.call("/api/session")).body, { clientId: null, account: null });
  assert.equal((await c.call("/api/auth/google", { credential: "x" })).status, 404);
  assert.equal((await c.call("/api/health")).status, 200);
  const tight = createServer(createApp({ clientId: CLIENT_ID, store, verifyToken: googleVerifier({ clientId: CLIENT_ID, certsUrl: google.url }), log: quiet, limits: { signIn: 1, sync: 1 } }));
  const at = await listen(tight), d = client(at);
  await d.signIn("6006");
  assert.equal((await client(at).signIn()).status, 429);
  await d.sync({});
  assert.equal((await d.call("/api/sync", d.request({}))).status, 429);
  for (const s of [off, tight]) { s.closeAllConnections(); s.close(); }
});
