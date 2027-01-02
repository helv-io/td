// The account dialog: Sign in with Google, what the account holds, and how
// sync stands. Also the small badges that open it from the menus.
import { STAGES, UPGRADES } from "./campdefs.js";
import { ROSTER_TOWERS } from "./roster.js";
import { DEED_IDS } from "./deeds3.js";
import * as P from "./progress3.js";
import * as S from "./sync3.js";
import { fold, resetFolds, holdAttrs } from "./fold3.js";

const ic = (n) => `/ui/v3/camp/${n}.webp`;
const img = (src, cls = "") => `<img ${cls ? `class="${cls}" ` : ""}src="${src}" alt="" draggable="false">`;
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const button = (act, label, kind = "blue", extra = "") => `<button type="button" class="c-btn c-${kind}" data-act="${act}" ${extra}><span>${label}</span></button>`;
const CHECK = "/ui/v3/icon-check.webp", HOURGLASS = "/ui/v3/boons/hourglass.webp", FOG = "/ui/v3/weather-fog.webp", WARN = "/ui/v3/icon-cancel.webp";

const face = (a, cls = "", pip = "") => `<span class="acct-face ${cls}">${img(ic(a.user ? "knight" : "guest"))}${pip ? img(pip, "acct-pip") : ""}</span>`;
// Status icons must be at hand when the connection drops.
export const warmAccount = () => { for (const s of [CHECK, HOURGLASS, FOG, WARN, ic("dove"), ic("key"), ic("knight"), ic("guest")]) new Image().src = s; };

const nameOf = (u) => u.name || u.email?.split("@")[0] || "Commander";
const firstName = (u) => nameOf(u).split(/\s+/)[0];

function ago(at) {
  const m = Math.floor((Date.now() - at) / 60000);
  if (!at) return "";
  if (m < 1) return "just now";
  if (m < 60) return `${m} min ago`;
  if (m < 1440) return `${Math.floor(m / 60)} h ago`;
  const d = Math.floor(m / 1440);
  return d === 1 ? "yesterday" : `${d} days ago`;
}

// [tone, icon, short, long, detail]
function standing(a) {
  const last = a.at ? `Last synced ${ago(a.at)}.` : "Not synced yet.";
  switch (a.status) {
    case "synced": return ["good", CHECK, "Synced", "Progress synced", `The same on all your devices. Checked ${ago(a.at)}.`];
    case "syncing": case "joining": return ["busy", ic("dove"), "Syncing", "Syncing...", "Sending word between your devices."];
    case "waiting": return ["busy", ic("dove"), "Saving", "Saving...", "New progress is on its way."];
    case "offline": return ["warn", FOG, "Offline", "Offline", `Keep playing, it syncs later. ${last}`];
    case "error": return ["warn", HOURGLASS, "Retrying", "Sync delayed", `Trying again soon. ${last}`];
    case "expired": return ["bad", ic("key"), "Sign in again", "Signed out", "Sign in again to keep syncing. Progress on this device is safe."];
    case "outdated": return ["bad", WARN, "Update needed", "Update needed", "A newer version of the game is out. Reload to keep syncing."];
    default: return ["out", ic("key"), "Guest", "", ""];
  }
}

// ---------- badges ----------
export const accountShown = () => S.account().available;
export const signedIn = () => { const a = S.account(); return a.available && !!a.user; };

// The plaque on mode select.
export function accountChip() {
  const a = S.account();
  if (!a.available) return "";
  const [tone, icon, short] = standing(a);
  if (!a.user) return `<button type="button" class="acct-chip out" data-act="account" aria-label="Sign in to sync progress">${face(a)}<span class="acct-who"><strong>Sign in</strong><small>Sync your progress</small></span></button>`;
  return `<button type="button" class="acct-chip ${tone}" data-act="account" aria-label="Account: ${esc(nameOf(a.user))}. ${short}">${face(a, "", icon)}<span class="acct-who"><strong>${esc(firstName(a.user))}</strong><small>${short}</small></span></button>`;
}
// The round button on the overworld.
export function accountButton() {
  const a = S.account();
  if (!a.available) return "";
  const [tone, icon, short] = standing(a);
  const label = a.user ? `Account. ${short}` : "Sign in";
  return `<button type="button" class="c-round acct-round ${tone}" data-act="account" aria-label="${label}" data-hint="${label}"><span class="c-round-frame">${face(a)}</span>${a.user ? img(icon, "acct-pip") : ""}</button>`;
}
// A line under the spoils of a battle.
export function accountLine() {
  const a = S.account();
  if (!a.available || !a.user) return "";
  const [tone, icon, , long] = standing(a);
  const text = a.status === "offline" ? "Saved on this device. Syncs when online." : a.status === "synced" ? "Synced to your account" : long;
  return `<p class="acct-line ${tone}" role="status">${img(icon)}${text}</p>`;
}
export function accountLabel() {
  const a = S.account();
  return a.user ? `Account: ${firstName(a.user)}` : "Sign in";
}

// ---------- Google's button ----------
let gis = null, gisFor = "";
function loadGoogle(clientId) {
  gis ||= new Promise((resolve, reject) => {
    const s = document.createElement("script");
    const fail = () => { clearTimeout(t); s.remove(); gis = null; reject(new Error("google")); };
    const t = setTimeout(fail, 12000);
    s.src = "https://accounts.google.com/gsi/client";
    s.async = true;
    s.onload = () => { clearTimeout(t); if (window.google?.accounts?.id) resolve(window.google.accounts.id); else fail(); };
    s.onerror = fail;
    document.head.append(s);
  });
  return gis.then((id) => {
    if (gisFor !== clientId) {
      id.initialize({ client_id: clientId, callback: (r) => onCredential(r.credential), ux_mode: "popup", auto_select: false, itp_support: true });
      gisFor = clientId;
    }
    return id;
  });
}

const WHY = {
  offline: "No connection. Try again when you are online.",
  bad_token: "Google could not confirm that sign-in. Try again.",
  google_unreachable: "Google sign-in is not answering right now. Try again soon.",
  slow_down: "Too many attempts. Wait a minute and try again.",
  storage: "This browser blocks storage, so it cannot stay signed in.",
  held: "That is a different account. Sign out here first to switch.",
  expired: "Sign in again to delete your data.",
};

// ---------- dialog ----------
let erased = false, manual = false, view = null, H = null, problem = "", asking = "", leaving = false, clock = 0, drawn = "", nudged = false;

async function onCredential(credential) {
  problem = ""; asking = ""; erased = false;
  const why = await S.signIn(credential);
  if (why && why !== "busy") { problem = WHY[why] || "Sign-in failed. Try again."; H?.sfx("invalid"); }
  else if (!why) { H?.sfx("achieve"); H?.buzz(20); }
  paintAccount();
  if (!why) view?.root.querySelector(".c-go")?.focus({ preventScroll: true });
}

function ledger() {
  const d = S.readLocal(), c = P.clean(d.campaign), n = P.cleared(c);
  const deeds = Object.keys(d.deeds.got).length;
  const cell = (icon, value, of, label) => `<li>${img(icon)}<span><b>${value}${of ? `<small>/${of}</small>` : ""}</b>${label}</span></li>`;
  return fold("ledger", "acct-record", `Your record <span>${n}/${STAGES.length} stages</span>`, `<ul class="acct-ledger">
    ${cell(ic("map"), n, STAGES.length, "Stages cleared")}
    ${cell(ic("star"), P.totalStars(c), P.MAX_STARS, "Stars")}
    ${cell(ic("armory"), c.owned.length, UPGRADES.length, "Upgrades")}
    ${cell(ic("renown"), P.renown(c), 0, "Renown")}
    ${cell("/ui/v3/icon-wave.webp", c.stats.wins, 0, c.stats.wins === 1 ? "Battle won" : "Battles won")}
    ${c.stats.legendTries ? cell(ic("crown"), c.stats.legendWins, 0, "Legendary wins") : cell("/assets/v3/icons/mage.webp", P.towersOwned(c).size, ROSTER_TOWERS.length, "Towers")}
    ${cell(ic("laurel"), d.run.wave, 0, "Best run wave")}
    ${cell("/ui/v3/boons/chalice.webp", deeds, DEED_IDS.length, "Achievements")}
  </ul>`);
}

const legal = `<p class="c-legal"><a href="/privacy" target="_blank" rel="opener">Privacy</a><a href="/terms" target="_blank" rel="opener">Terms</a></p>`;

function guestTop() {
  const perk = (icon, head, text) => `<li>${img(icon)}<span><b>${head}</b>${text}</span></li>`;
  return `<h2>Keep your chronicle</h2>
    <p class="c-lede">Sign in and your progress follows you to every device.</p>
    <ul class="acct-perks">
      ${perk(ic("map"), "Campaign", "Stages, stars and challenges")}
      ${perk(ic("armory"), "Armory", "Unlocks, upgrades and renown")}
      ${perk(ic("laurel"), "Records", "Best runs and victories")}
      ${perk(ic("gear"), "Settings", "Sound, music and screen shake")}
    </ul>`;
}
function guestFoot(a) {
  const d = S.readLocal(), c = P.clean(d.campaign);
  const have = S.localHasProgress();
  const bits = [P.totalStars(c) && `${P.totalStars(c)} ${P.totalStars(c) === 1 ? "star" : "stars"}`, c.owned.length && `${c.owned.length} ${c.owned.length === 1 ? "upgrade" : "upgrades"}`, d.run.wave && `best run wave ${d.run.wave}`].filter(Boolean);
  return `${problem ? `<p class="acct-problem" role="alert">${problem}</p>` : ""}${erased ? `<p class="acct-erased" role="status">Your data was deleted from the server. Your progress stays on this device.</p>` : ""}
    <p class="c-sub">${have ? `Progress on this device${bits.length ? ` (${bits.join(", ")})` : ""} joins your account.` : "You can keep playing offline. Progress syncs when you reconnect."}</p>
    ${a.status === "joining" ? "" : `<button type="button" class="acct-link" data-act="close">Keep playing as guest</button>`}${legal}`;
}

function userTop(a) {
  const [tone, icon, , long, detail] = standing(a);
  const j = a.joined;
  // told in place, so the button stays under the finger
  const state = nudged && !asking && !leaving ? `<div class="acct-state warn" role="status">${img(ic("key"))}<span><b>Keep holding to sign out</b>${OUT_NOTE}</span></div>` : "";
  const hello = !j || asking ? "" : j.brought && j.found ? "This device's progress joined your account." : j.brought ? "This device's progress is now in your account." : j.found ? "Welcome back. Your progress is here." : "";
  return `<div class="acct-id">${face(a, "big")}<span><h2>${esc(nameOf(a.user))}</h2>${a.user.email ? `<p class="c-sub">${esc(a.user.email)}</p>` : ""}</span></div>
    ${state || `<div class="acct-state ${tone}" role="status">${img(icon)}<span><b>${long}</b>${hello && a.status === "synced" ? hello : detail}</span></div>`}
    ${ledger()}`;
}
const OUT_NOTE = "Your progress stays safe in your account. This device goes back to guest play.";
function userFoot(a) {
  const err = problem ? `<p class="acct-problem" role="alert">${problem}</p>` : "";
  if (asking === "lost") return `<div class="acct-ask"><p><b>Some progress has not synced.</b> Signing out now loses it.</p>
    <div class="c-row">${button("acct-stay", "Stay signed in", "blue c-go")}${button("acct-force", "Sign out anyway", "red")}</div></div>`;
  if (asking === "erase") return `<div class="acct-ask">${err}<p><b>Delete your data?</b> Everything kept for this account on the server is erased for good and every device is signed out. The progress on this device stays.</p>
    <div class="c-row">${button("acct-stay", "Keep it", "blue c-go")}${button("acct-erase-now", leaving ? "Deleting..." : "Delete", "red", leaving ? "disabled" : "")}</div></div>`;
  // signing out takes a hold; only losing progress asks first
  const out = leaving ? "disabled" : holdAttrs(OUT_NOTE);
  if (a.status === "expired") return `${err}<button type="button" class="acct-link" data-act="acct-out" ${out}>${leaving ? "Signing out..." : "Hold to sign out of this device"}</button>`;
  const main = a.status === "outdated" ? button("acct-reload", "Reload", "blue c-go") : button("acct-sync", `${img(ic("dove"))}Sync now`, "blue c-go");
  return `${err}<div class="c-row acct-acts">${button("acct-out", leaving ? "Signing out..." : "Sign out<small>Hold</small>", "wood", out)}${main}</div>
    <p class="c-legal"><a href="/privacy" target="_blank" rel="opener">Privacy</a><a href="/terms" target="_blank" rel="opener">Terms</a><button type="button" data-act="acct-erase">Delete my data</button></p>`;
}

function drawGoogle(a) {
  const slot = view.google, want = a.status === "out" || a.status === "expired";
  slot.hidden = !want && a.status !== "joining";
  view.wait.hidden = a.status !== "joining";
  view.btn.hidden = a.status === "joining";
  if (!want) { if (a.status !== "joining") { drawn = ""; view.btn.innerHTML = ""; } return; }
  if (drawn === a.clientId) return;
  drawn = a.clientId;
  const mine = view;
  mine.btn.innerHTML = `<span class="acct-loading">Summoning Google...</span>`;
  loadGoogle(a.clientId).then((id) => {
    if (view !== mine || drawn !== a.clientId) return;
    mine.btn.innerHTML = "";
    const width = Math.max(200, Math.min(300, Math.floor(mine.body.clientWidth || 280)));
    id.renderButton(mine.btn, { type: "standard", theme: "filled_black", size: "large", shape: "pill", text: "signin_with", logo_alignment: "left", width, locale: "en" });
  }, () => {
    if (view !== mine) return;
    drawn = "";
    mine.btn.innerHTML = `<p class="acct-problem">${navigator.onLine ? "Google sign-in could not load." : "You are offline. Connect to sign in."}</p>${button("acct-retry", "Try again", "wood")}`;
  });
}

export function paintAccount() {
  if (!view) return;
  const a = S.account();
  if (!a.available) { H.close(); return; }
  if (manual && a.user && a.status !== "expired") a.status = "syncing";
  const held = document.activeElement?.closest?.(".acct-panel [data-act]")?.dataset.act;
  const set = (el, html) => { if (el._html !== html) { el._html = html; el.innerHTML = html; } };
  const inside = !!a.user;
  view.root.classList.toggle("in", inside);
  view.root.classList.toggle("lapsed", a.status === "expired");
  view.root.classList.toggle("asking", inside && !!asking);
  set(view.top, inside ? userTop(a) : guestTop());
  set(view.foot, inside ? userFoot(a) : guestFoot(a));
  drawGoogle(a);
  if (held && !view.root.contains(document.activeElement)) (view.root.querySelector(`[data-act="${held}"]`) || view.root.querySelector(".c-go"))?.focus({ preventScroll: true });
}

async function leave(force) {
  if (leaving) return;
  leaving = true; paintAccount();
  const done = await S.signOut(force);
  leaving = false;
  if (done) { window.google?.accounts?.id?.disableAutoSelect?.(); asking = ""; problem = ""; }
  else asking = "lost";
  paintAccount();
  view?.root.querySelector(".c-go, .c-close")?.focus({ preventScroll: true });
}

async function erase() {
  if (leaving) return;
  leaving = true; problem = ""; paintAccount();
  const why = await S.deleteAccount();
  leaving = false; asking = "";
  if (why) problem = WHY[why] || "Your data could not be deleted. Try again.";
  else { erased = true; window.google?.accounts?.id?.disableAutoSelect?.(); }
  if (why && why !== "expired") asking = "erase";
  paintAccount();
  view?.root.querySelector(".c-go, .c-close")?.focus({ preventScroll: true });
}

export const accountActs = {
  "acct-erase": () => { asking = "erase"; problem = ""; paintAccount(); view.root.querySelector(".c-go")?.focus({ preventScroll: true }); },
  "acct-erase-now": () => erase(),
  "acct-sync": async () => {
    // let the player see that something happened
    manual = true; paintAccount();
    await Promise.all([S.syncNow(), new Promise((r) => setTimeout(r, 700))]);
    manual = false; paintAccount();
  },
  "acct-out": () => { nudged = false; problem = ""; leave(false); },
  "acct-stay": () => { asking = ""; problem = ""; paintAccount(); view.root.querySelector(".c-go, .c-close")?.focus({ preventScroll: true }); },
  "acct-force": () => leave(true),
  "acct-retry": () => paintAccount(),
  "acct-reload": () => H.reload(),
};

// What a short tap on a hold button in this dialog does.
export const accountHold = { tap: () => {
  nudged = true; paintAccount();
  clearTimeout(accountHold.t);
  accountHold.t = setTimeout(() => { nudged = false; paintAccount(); }, 4000);
} };

// Fills `host` with the dialog. Returns what to call when it closes.
export function mountAccount(host, handlers, chrome) {
  resetFolds();
  H = handlers; erased = false; problem = ""; asking = ""; drawn = ""; nudged = false;
  host.innerHTML = `<div class="c-panel acct-panel">${chrome}
    <div class="acct-art">${img("/assets/v3/realm/chronicle.webp")}<i></i></div>
    <div class="acct-body"><div class="acct-top"></div>
      <div class="acct-google" hidden><div class="acct-gbtn"></div><p class="acct-loading" role="status" hidden>${img(ic("dove"))}Opening your chronicle...</p></div>
      <div class="acct-foot"></div></div></div>`;
  const q = (s) => host.querySelector(s);
  view = { root: q(".acct-panel"), body: q(".acct-body"), top: q(".acct-top"), foot: q(".acct-foot"), google: q(".acct-google"), btn: q(".acct-gbtn"), wait: q(".acct-google > p") };
  host.hidden = false;
  paintAccount();
  clock = setInterval(paintAccount, 30000);
  const online = () => paintAccount();
  addEventListener("online", online);
  S.syncNow();
  return () => { clearInterval(clock); removeEventListener("online", online); view = null; S.forgetJoined(); };
}
