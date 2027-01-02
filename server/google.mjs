// Verifies Google ID tokens: an RS256 signature by one of Google's published
// keys, Google as issuer, this game's client id as audience, and a live expiry.
import { createPublicKey, verify } from "node:crypto";

export const GOOGLE_CERTS = "https://www.googleapis.com/oauth2/v3/certs";
const ISSUERS = new Set(["accounts.google.com", "https://accounts.google.com"]);
const SKEW = 60; // seconds of clock difference tolerated
const REFETCH_GAP = 60_000;

export class TokenError extends Error {}
export class KeysUnavailable extends Error {}

const part = (s) => {
  try {
    const v = JSON.parse(Buffer.from(s, "base64url").toString("utf8"));
    if (v && typeof v === "object" && !Array.isArray(v)) return v;
  } catch { /* reported below */ }
  throw new TokenError("malformed token");
};

export function googleVerifier({ clientId, certsUrl = GOOGLE_CERTS, now = Date.now }) {
  let keys = new Map(), fetchedAt = -Infinity, freshUntil = 0, loading = null;

  async function load() {
    const res = await fetch(certsUrl, { signal: AbortSignal.timeout(8000) });
    if (!res.ok) throw new Error(`certs answered ${res.status}`);
    const body = await res.json();
    const next = new Map();
    for (const k of body.keys || []) {
      if (k.kty !== "RSA" || !k.kid || (k.alg && k.alg !== "RS256") || (k.use && k.use !== "sig")) continue;
      next.set(k.kid, createPublicKey({ key: { kty: "RSA", n: k.n, e: k.e }, format: "jwk" }));
    }
    if (!next.size) throw new Error("certs held no keys");
    const age = Number(/max-age=(\d+)/.exec(res.headers.get("cache-control") || "")?.[1] || 3600);
    keys = next;
    freshUntil = now() + Math.min(Math.max(age, 60), 86400) * 1000;
  }
  function refresh() {
    loading ||= load().catch((err) => { throw new KeysUnavailable(err.message); }).finally(() => { fetchedAt = now(); loading = null; });
    return loading;
  }
  async function keyFor(kid) {
    const mayFetch = loading || now() - fetchedAt >= (keys.size ? REFETCH_GAP : 5000);
    if (now() >= freshUntil && mayFetch) {
      // keys already held outlive a short outage
      try { await refresh(); } catch (err) { if (!keys.size) throw err; }
    } else if (!keys.has(kid) && mayFetch) {
      try { await refresh(); } catch (err) { if (!keys.size) throw err; }
    }
    if (!keys.size) throw new KeysUnavailable("no signing keys");
    return keys.get(kid);
  }

  return async function verifyToken(token) {
    if (typeof token !== "string" || token.length > 8192) throw new TokenError("malformed token");
    const bits = token.split(".");
    if (bits.length !== 3 || !bits.every((b) => /^[\w-]+$/.test(b))) throw new TokenError("malformed token");
    const head = part(bits[0]), claims = part(bits[1]);
    if (head.alg !== "RS256" || typeof head.kid !== "string") throw new TokenError("unsupported token");
    const key = await keyFor(head.kid);
    if (!key) throw new TokenError("unknown signing key");
    if (!verify("RSA-SHA256", Buffer.from(`${bits[0]}.${bits[1]}`), key, Buffer.from(bits[2], "base64url"))) throw new TokenError("bad signature");
    const t = now() / 1000;
    if (!ISSUERS.has(claims.iss)) throw new TokenError("wrong issuer");
    if (claims.aud !== clientId) throw new TokenError("wrong audience");
    if (!Number.isFinite(claims.exp) || claims.exp + SKEW < t) throw new TokenError("expired token");
    if (Number.isFinite(claims.iat) && claims.iat - 300 > t) throw new TokenError("token from the future");
    if (typeof claims.sub !== "string" || !claims.sub || claims.sub.length > 255) throw new TokenError("no subject");
    return claims;
  };
}
