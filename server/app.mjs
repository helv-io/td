// The /api/ routes: sign in with a Google ID token, keep a session cookie,
// and merge progress.
import { createHash } from "node:crypto";
import { SCHEMA } from "../web/merge3.js";
import { TokenError, KeysUnavailable } from "./google.mjs";
import { SchemaError } from "./store.mjs";

const COOKIE = "td_session";
const MAX_BODY = 64 * 1024;

class HttpError extends Error {
  constructor(status, code) { super(code); this.status = status; this.code = code; }
}

// What the browser knows an account by.
const accountId = (sub) => createHash("sha256").update(`td:${sub}`).digest("base64url").slice(0, 22);
const text = (v, n) => (typeof v === "string" ? v.slice(0, n) : "");

function cookieOf(req) {
  for (const c of (req.headers.cookie || "").split(";")) {
    const [k, v] = c.trim().split("=");
    if (k === COOKIE && /^[\w-]{20,100}$/.test(v || "")) return v;
  }
  return "";
}

function originOf(req) {
  try { return req.headers.origin ? new URL(req.headers.origin) : null; } catch { return null; }
}

// Only this site's own pages may post. Browsers say where a request comes
// from in Sec-Fetch-Site, which survives proxies that rewrite Host.
function sameSite(req) {
  const site = req.headers["sec-fetch-site"];
  if (site) return site === "same-origin";
  if (!req.headers.origin) return true;
  const o = originOf(req);
  const hosts = [req.headers.host, req.headers["x-forwarded-host"]].filter(Boolean).map((h) => h.split(",")[0].trim());
  return !!o && hosts.includes(o.host);
}

function readBody(req) {
  if (!/^application\/json\b/i.test(req.headers["content-type"] || "")) throw new HttpError(415, "json_required");
  if (Number(req.headers["content-length"]) > MAX_BODY) throw new HttpError(413, "too_large");
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    req.on("data", (c) => {
      size += c.length;
      if (size > MAX_BODY) { reject(new HttpError(413, "too_large")); req.removeAllListeners("data"); req.resume(); return; }
      chunks.push(c);
    });
    req.on("error", reject);
    req.on("end", () => {
      try {
        const v = JSON.parse(Buffer.concat(chunks).toString("utf8"));
        if (v && typeof v === "object" && !Array.isArray(v)) resolve(v); else reject(new HttpError(400, "bad_request"));
      } catch { reject(new HttpError(400, "bad_request")); }
    });
  });
}

// Allows `max` calls per key in each window of `ms`.
function limiter(max, ms) {
  let hits = new Map(), until = 0;
  return (key) => {
    const t = Date.now();
    if (t >= until) { hits = new Map(); until = t + ms; }
    const n = (hits.get(key) || 0) + 1;
    hits.set(key, n);
    if (n > max) throw new HttpError(429, "slow_down");
  };
}

const isDoc = (d) => !!d && typeof d === "object" && !Array.isArray(d);

// Without a client id every route but the session probe answers 404.
export function createApp({ clientId = "", store = null, verifyToken = null, sessionDays = 180, log = console, limits = { signIn: 120, sync: 120 } } = {}) {
  const on = !!(clientId && store && verifyToken);
  // per minute: sign-ins overall, since clients share a proxy address, and syncs per account
  const signIns = limiter(limits.signIn, 60_000), syncs = limiter(limits.sync, 60_000);

  function setCookie(req, res, token) {
    const proto = String(req.headers["x-forwarded-proto"] || "").split(",")[0].trim();
    const secure = proto === "https" || originOf(req)?.protocol === "https:" || req.socket.encrypted;
    const age = token ? Math.floor(sessionDays * 86400) : 0;
    res.setHeader("Set-Cookie", `${COOKIE}=${token}; Path=/api/; Max-Age=${age}; HttpOnly; SameSite=Lax${secure ? "; Secure" : ""}`);
  }
  function signedIn(req, res) {
    const token = cookieOf(req), s = store.session(token);
    if (!s) { if (token) setCookie(req, res, ""); throw new HttpError(401, "signed_out"); }
    if (s.renewed) setCookie(req, res, token);
    return s.sub;
  }

  const routes = {
    "GET /api/health": () => { store?.ping(); return { ok: true }; },
    "GET /api/session": (req, res) => {
      if (!on) return { clientId: null, account: null };
      const token = cookieOf(req), s = store.session(token);
      if (s?.renewed) setCookie(req, res, token);
      else if (!s && token) setCookie(req, res, "");
      return { clientId, account: s ? accountId(s.sub) : null, schema: SCHEMA };
    },
    "POST /api/auth/google": async (req, res) => {
      const { credential } = await readBody(req);
      signIns("all");
      let claims;
      try { claims = await verifyToken(credential); } catch (err) {
        if (err instanceof TokenError) { log.warn(`sign-in refused: ${err.message}`); throw new HttpError(401, "bad_token"); }
        if (err instanceof KeysUnavailable) { log.error(`cannot fetch Google keys: ${err.message}`); throw new HttpError(503, "google_unreachable"); }
        throw err;
      }
      store.closeSession(cookieOf(req));
      setCookie(req, res, store.openSession(claims.sub));
      return { user: { id: accountId(claims.sub), name: text(claims.name || claims.given_name, 80), email: text(claims.email, 254) } };
    },
    "POST /api/auth/logout": async (req, res) => {
      await readBody(req);
      store.closeSession(cookieOf(req));
      setCookie(req, res, "");
      return { ok: true };
    },
    "POST /api/account/delete": async (req, res) => {
      const sub = signedIn(req, res);
      syncs(sub);
      const { account } = await readBody(req);
      if (account !== accountId(sub)) throw new HttpError(409, "other_account");
      store.forget(sub);
      setCookie(req, res, "");
      return { ok: true };
    },
    "POST /api/sync": async (req, res) => {
      const sub = signedIn(req, res);
      syncs(sub);
      const { account, device, seq, epoch, base, doc } = await readBody(req);
      // a tab left open on another account must not write into this one
      if (account !== accountId(sub)) throw new HttpError(409, "other_account");
      if (typeof device !== "string" || !/^[\w-]{8,64}$/.test(device) || !Number.isSafeInteger(seq) || seq < 1) throw new HttpError(400, "bad_request");
      if (!isDoc(doc) || (base != null && !isDoc(base))) throw new HttpError(400, "bad_request");
      if (doc.v !== SCHEMA || (base != null && base.v !== SCHEMA)) throw new HttpError(426, "outdated");
      try {
        return store.sync(sub, { device, seq, epoch: typeof epoch === "string" ? epoch : null, base: base ?? null, doc });
      } catch (err) {
        if (err instanceof SchemaError) throw new HttpError(503, "unavailable");
        throw err;
      }
    },
  };

  return async function handle(req, res) {
    const send = (status, body) => {
      const data = JSON.stringify(body);
      res.writeHead(status, { "Content-Type": "application/json; charset=utf-8", "Content-Length": Buffer.byteLength(data), "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" });
      res.end(data);
    };
    try {
      const path = (req.url || "").split("?")[0];
      const route = routes[`${req.method} ${path}`];
      if (!route || (!on && path !== "/api/health" && path !== "/api/session")) throw new HttpError(404, "not_found");
      if (req.method === "POST" && !sameSite(req)) throw new HttpError(403, "cross_site");
      send(200, await route(req, res));
    } catch (err) {
      if (err instanceof HttpError) {
        if (err.status === 413) res.setHeader("Connection", "close");
        send(err.status, { error: err.code });
      } else {
        log.error(err);
        send(500, { error: "server_error" });
      }
    }
  };
}
