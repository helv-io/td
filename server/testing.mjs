// A stand-in for Google, for tests: signs ID tokens with a throwaway key and
// serves the matching public key.
import { generateKeyPairSync, sign } from "node:crypto";
import { createServer } from "node:http";

export const CLIENT_ID = "test-client.apps.googleusercontent.com";

export const listen = (server) => new Promise((r) => server.listen(0, "127.0.0.1", () => r(`http://127.0.0.1:${server.address().port}`)));

export async function fakeGoogle() {
  const make = (kid) => {
    const { publicKey, privateKey } = generateKeyPairSync("rsa", { modulusLength: 2048 });
    return { kid, privateKey, jwk: { ...publicKey.export({ format: "jwk" }), kid, alg: "RS256", use: "sig" } };
  };
  const g = { key: make("k1"), fetches: 0, down: false };
  const server = createServer((req, res) => {
    g.fetches++;
    if (g.down) { res.writeHead(500).end(); return; }
    res.writeHead(200, { "content-type": "application/json", "cache-control": "public, max-age=3600" });
    res.end(JSON.stringify({ keys: [g.key.jwk] }));
  });
  g.url = await listen(server);
  g.rotate = () => { g.key = make(`${g.key.kid}x`); };
  g.other = () => make(g.key.kid);
  g.token = (claims = {}, { key = g.key, head = {} } = {}) => {
    const t = Math.floor(Date.now() / 1000);
    const enc = (o) => Buffer.from(JSON.stringify(o)).toString("base64url");
    const body = `${enc({ alg: "RS256", kid: key.kid, typ: "JWT", ...head })}.${enc({ iss: "https://accounts.google.com", aud: CLIENT_ID, sub: "1001", iat: t, exp: t + 3600, name: "Test Knight", email: "knight@example.com", ...claims })}`;
    return `${body}.${sign("RSA-SHA256", Buffer.from(body), key.privateKey).toString("base64url")}`;
  };
  g.close = () => { server.closeAllConnections(); server.close(); };
  return g;
}
