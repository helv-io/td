// Progress and sessions in one SQLite file. Accounts are keyed by the `sub`
// of the Google account; no name or email address is stored.
import { createHash, randomBytes } from "node:crypto";
import { DatabaseSync } from "node:sqlite";
import { cleanDoc, merge, sameDoc, SCHEMA } from "../web/merge3.js";

const DAY = 86400_000;
const MAX_SESSIONS = 20, MAX_DEVICES = 50;
const hash = (s) => createHash("sha256").update(s).digest("base64url");

export class SchemaError extends Error {}

export function openStore(path, { sessionDays = 180, now = Date.now } = {}) {
  const db = new DatabaseSync(path);
  // A rollback journal keeps the database in a single file between writes.
  db.exec(`
    PRAGMA busy_timeout = 5000;
    PRAGMA journal_mode = DELETE;
    PRAGMA synchronous = FULL;
    PRAGMA secure_delete = ON;
    CREATE TABLE IF NOT EXISTS accounts (
      sub TEXT PRIMARY KEY, epoch TEXT NOT NULL, doc TEXT NOT NULL,
      created INTEGER NOT NULL, updated INTEGER NOT NULL
    ) STRICT;
    CREATE TABLE IF NOT EXISTS sessions (
      token TEXT PRIMARY KEY, sub TEXT NOT NULL, expires INTEGER NOT NULL
    ) STRICT;
    CREATE INDEX IF NOT EXISTS sessions_sub ON sessions (sub);
    CREATE TABLE IF NOT EXISTS devices (
      sub TEXT NOT NULL, device TEXT NOT NULL, seq INTEGER NOT NULL, seen INTEGER NOT NULL,
      PRIMARY KEY (sub, device)
    ) STRICT;
    PRAGMA user_version = 1;
  `);
  const q = (sql) => db.prepare(sql);
  const S = {
    addSession: q("INSERT INTO sessions (token, sub, expires) VALUES (?, ?, ?)"),
    session: q("SELECT sub, expires FROM sessions WHERE token = ?"),
    renew: q("UPDATE sessions SET expires = ? WHERE token = ?"),
    drop: q("DELETE FROM sessions WHERE token = ?"),
    sweep: q("DELETE FROM sessions WHERE expires <= ?"),
    trimSessions: q("DELETE FROM sessions WHERE sub = ?1 AND token NOT IN (SELECT token FROM sessions WHERE sub = ?1 ORDER BY expires DESC, rowid DESC LIMIT ?2)"),
    account: q("SELECT epoch, doc, updated FROM accounts WHERE sub = ?"),
    addAccount: q("INSERT INTO accounts (sub, epoch, doc, created, updated) VALUES (?1, ?2, ?3, ?4, ?4)"),
    putAccount: q("UPDATE accounts SET doc = ?, updated = ? WHERE sub = ?"),
    device: q("SELECT seq FROM devices WHERE sub = ? AND device = ?"),
    putDevice: q("INSERT INTO devices (sub, device, seq, seen) VALUES (?, ?, ?, ?) ON CONFLICT (sub, device) DO UPDATE SET seq = excluded.seq, seen = excluded.seen"),
    dropAccount: ["accounts", "sessions", "devices"].map((t) => q(`DELETE FROM ${t} WHERE sub = ?`)),
    trimDevices: q("DELETE FROM devices WHERE sub = ?1 AND device NOT IN (SELECT device FROM devices WHERE sub = ?1 ORDER BY seen DESC, rowid DESC LIMIT ?2)"),
  };
  const life = sessionDays * DAY;
  const tx = (fn) => {
    db.exec("BEGIN IMMEDIATE");
    try { const out = fn(); db.exec("COMMIT"); return out; } catch (err) { db.exec("ROLLBACK"); throw err; }
  };

  return {
    openSession(sub) {
      const token = randomBytes(32).toString("base64url");
      tx(() => {
        S.sweep.run(now());
        S.addSession.run(hash(token), sub, now() + life);
        S.trimSessions.run(sub, MAX_SESSIONS);
      });
      return token;
    },
    // The account behind a session token. Use extends the session.
    session(token) {
      if (!token) return null;
      const id = hash(token), row = S.session.get(id), t = now();
      if (!row || row.expires <= t) return null;
      const renewed = row.expires - t < life - Math.min(DAY, life / 2);
      if (renewed) S.renew.run(t + life, id);
      return { sub: row.sub, renewed };
    },
    closeSession(token) { if (token) S.drop.run(hash(token)); },
    read(sub) {
      const row = S.account.get(sub);
      return row ? { epoch: row.epoch, doc: cleanDoc(JSON.parse(row.doc)), updated: row.updated } : null;
    },
    // Applies one device's changes. `seq` rises with every request a device
    // makes, so a request sent twice is applied once.
    sync(sub, { device, seq, epoch, base, doc }) {
      return tx(() => {
        const t = now(), row = S.account.get(sub);
        const local = cleanDoc(doc);
        // a clock running ahead must not pin a setting
        for (const s of Object.values(local.settings)) s.at = Math.min(s.at, t);
        for (const id of Object.keys(local.deeds.got)) local.deeds.got[id] = Math.min(local.deeds.got[id], t);
        let out, id = row?.epoch, updated = row?.updated ?? t;
        if (!row) {
          id = randomBytes(9).toString("base64url");
          out = merge(null, null, local);
          out.campaign.gen = local.campaign.gen;
          S.addAccount.run(sub, id, JSON.stringify(out), t);
        } else {
          const raw = JSON.parse(row.doc);
          if (raw.v > SCHEMA) throw new SchemaError("stored progress is newer than this server");
          const held = cleanDoc(raw);
          const last = S.device.get(sub, device)?.seq ?? 0;
          if (seq <= last) return { epoch: id, doc: held, updated };
          // a base from a store that has since been replaced proves nothing
          out = merge(held, base && epoch === id ? base : null, local);
          if (!sameDoc(out, held)) { S.putAccount.run(JSON.stringify(out), t, sub); updated = t; }
        }
        S.putDevice.run(sub, device, seq, t);
        S.trimDevices.run(sub, MAX_DEVICES);
        return { epoch: id, doc: out, updated };
      });
    },
    // Erases everything kept for an account and signs out all its devices.
    forget(sub) { tx(() => { for (const d of S.dropAccount) d.run(sub); }); },
    ping() { q("SELECT 1").get(); },
    close() { db.close(); },
  };
}
