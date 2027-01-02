// Starts the progress service behind nginx. Configured by environment:
//   GOOGLE_CLIENT_ID  OAuth web client id. Empty turns sign-in off.
//   DATA_DIR          Directory holding td.sqlite. Defaults to /data.
//   SESSION_DAYS      Days a device stays signed in without visiting. 180.
import { createServer } from "node:http";
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { createApp } from "./app.mjs";
import { googleVerifier } from "./google.mjs";
import { openStore } from "./store.mjs";

const env = (k) => (process.env[k] || "").trim();
const clientId = env("GOOGLE_CLIENT_ID");
const dir = env("DATA_DIR") || "/data";
const days = env("SESSION_DAYS") ? Number(env("SESSION_DAYS")) : 180;

function fail(msg) { console.error(`td: ${msg}`); process.exit(1); }
if (!(days >= 1 && days <= 400)) fail("SESSION_DAYS must be a number from 1 to 400");
if (clientId && !clientId.endsWith(".apps.googleusercontent.com")) console.warn("td: GOOGLE_CLIENT_ID does not look like a Google OAuth client id (it should end in .apps.googleusercontent.com)");

let store = null;
if (clientId) {
  try {
    mkdirSync(dir, { recursive: true });
    store = openStore(join(dir, "td.sqlite"), { sessionDays: days });
  } catch (err) {
    fail(`cannot open the database in ${dir}: ${err.message}. Mount a writable volume there.`);
  }
}

const server = createServer(createApp({ clientId, store, sessionDays: days, verifyToken: clientId ? googleVerifier({ clientId }) : null }));
server.requestTimeout = 15000;
server.headersTimeout = 10000;
server.keepAliveTimeout = 65000;
server.on("error", (err) => fail(err.message));
server.listen(3000, "127.0.0.1", () => {
  console.log(clientId ? `td: sign-in is on, progress is kept in ${join(dir, "td.sqlite")}` : "td: GOOGLE_CLIENT_ID is not set, sign-in is off");
});

for (const sig of ["SIGTERM", "SIGINT"]) process.on(sig, () => {
  server.close(() => { store?.close(); process.exit(0); });
  server.closeIdleConnections();
  setTimeout(() => process.exit(0), 3000).unref();
});
