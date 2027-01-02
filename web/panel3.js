// The tower panel: a slim strip with the essentials that unfolds for the
// rest. One press upgrades or specializes; pointing at an action previews
// it; selling takes a short hold.
import { towerSheet, MODES, MODE_NOTES } from "./stats3.js";
import { bindHold } from "./hold3.js";

const $ = (id) => document.getElementById(id);
const COIN = "/ui/v3/icon-coin.webp", LOCK = "/ui/v3/camp/lock.webp";
const pct = (v) => `${Math.round(v * 100)}%`;
const img = (src, cls = "") => `<img ${cls ? `class="${cls}" ` : ""}src="${src}" alt="" draggable="false">`;
const text = (el, v) => { v = String(v); if (el.textContent !== v) el.textContent = v; };
const attr = (el, k, v) => { if (v == null) { if (el.hasAttribute(k)) el.removeAttribute(k); } else if (el.getAttribute(k) !== String(v)) el.setAttribute(k, v); };
const hide = (el, on) => { if (el.hidden !== on) el.hidden = on; };
const html = (el, v) => { if (el._html !== v) { el._html = v; el.innerHTML = v; return true; } return false; };

let H = null, ui = null, hold = null;
let sheet = null, key = "", who = -1, gold = 0, price = 0, refund = 0, mode = 0;
let open = false, peek = "", forkAt = 0, taught = 0, taughtTimer = 0, keyed = false, looked = false, dwell = 0, mouse = false;

// h: { upgrade, spec, sell, refuse, sfx, pic, changed, cancel }
export function buildPanel(h) {
  H = h;
  const root = $("inspect");
  ui = {
    root, art: $("inspect-art"), name: $("inspect-name"), tier: $("inspect-tier"), state: $("inspect-state"), stats: $("inspect-stats"),
    more: $("btn-more"), body: $("inspect-more"), head: root.querySelector(".inspect-head"), acts: root.querySelector(".inspect-acts"),
    aim: $("btn-aim"), rally: $("btn-rally"), up: $("btn-upgrade"), sell: $("btn-sell"), fork: $("fork"), next: $("inspect-next"), say: $("inspect-say"),
  };
  ui.fork.innerHTML = [1, 2].map((b) => `<button class="fork-pick" type="button" data-branch="${b}" data-peek="spec${b}"><img class="fork-art" alt=""><span class="fork-copy"><strong></strong><span class="fork-blurb"></span></span><span class="btn-cost"><img src="${COIN}" alt=""><b></b></span></button>`).join("");
  ui.picks = [...ui.fork.children];
  ui.up.dataset.peek = "up";
  ui.sell.dataset.peek = "sell";

  ui.more.onclick = () => fold(!open);
  ui.head.addEventListener("click", (ev) => { if (!ev.target.closest("button")) fold(!open); });

  ui.up.onclick = () => {
    if (!sheet) return;
    if (sheet.state === "locked") { H.refuse(sheet.why); return; }
    if (sheet.state === "max") return;
    H.upgrade();
  };
  for (const b of ui.picks) b.onclick = () => {
    // the press that raised the tower here must not choose for the player,
    // nor one held down only to look
    if (!sheet || performance.now() - forkAt < 400 || looked) { looked = false; return; }
    const s = sheet.specs[+b.dataset.branch - 1];
    if (!s) return;
    if (!s.cost) { H.refuse("Unlock this specialization in the Armory."); return; }
    H.spec(s.branch);
  };
  hold = bindHold(root, {
    start: () => look("sell"),
    stop: () => { if (!ui.sell.matches(":hover") || matchMedia("(hover: none)").matches) look(""); },
    tap: () => {
      taught = performance.now();
      H.sfx("click");
      ui.say.textContent = `Hold to sell for ${refund} gold.`;
      look("sell");
      clearTimeout(taughtTimer);
      taughtTimer = setTimeout(() => { taught = 0; if (peek === "sell" && !hold.busy) look(""); }, 1600);
    },
    done: () => { look(""); H.sell(); },
  });

  // pointing at an action, focusing it or pressing it previews what it does
  const of = (t) => t?.closest?.("[data-peek]")?.dataset.peek || "";
  root.addEventListener("pointerover", (ev) => { if (ev.pointerType === "mouse") look(of(ev.target)); });
  root.addEventListener("pointerleave", (ev) => { if (ev.pointerType === "mouse" && !hold.busy) look(""); });
  root.addEventListener("keydown", () => { keyed = true; looked = false; }, true);
  root.addEventListener("pointerdown", (ev) => {
    keyed = false; looked = false; clearTimeout(dwell); mouse = ev.pointerType === "mouse";
    const what = of(ev.target);
    if (ev.pointerType === "mouse" || !what) return;
    look(what);
    // a long press on a choice only looks: letting go commits nothing
    if (what.startsWith("spec")) dwell = setTimeout(() => {
      looked = true;
      if (!ahead()) return;
      fold(true);
      const sec = ui.body.querySelector(`[data-for="${what}"]`);
      if (sec) ui.body.scrollTop = sec.offsetTop - ui.body.offsetTop - 6;
    }, 380);
  }, true);
  const lift = (ev) => {
    clearTimeout(dwell);
    if (ev.pointerType === "mouse" || hold.busy) return;
    const mine = peek;
    setTimeout(() => { if (!taught && !hold.busy && peek === mine) look(""); }, looked ? 2400 : 0);
  };
  root.addEventListener("pointerup", lift);
  root.addEventListener("pointercancel", lift);
  root.addEventListener("focusin", (ev) => { if (ev.target.matches(":focus-visible")) look(of(ev.target)); });
  root.addEventListener("focusout", () => { if (!hold.busy) look(""); });
  root.addEventListener("contextmenu", (ev) => { ev.preventDefault(); if (mouse) { look(""); H.cancel?.(); } });
}

function fold(on, quiet) {
  if (open === on) return;
  open = on;
  ui.root.classList.toggle("open", on);
  hide(ui.body, !on);
  const say = on ? "Hide details" : "Show details";
  attr(ui.more, "aria-expanded", on); attr(ui.more, "aria-label", say); attr(ui.more, "data-hint", say);
  if (on) { paintBody(); ui.body.scrollTop = 0; }
  if (!quiet) { H.sfx(on ? "page" : "back"); paintStats(); H.changed(); }
}

function look(what) {
  if (what === peek) return;
  if (what !== "sell") taught = 0;
  peek = what;
  if (!sheet) return;
  paintStats();
  for (const el of ui.body.querySelectorAll("[data-for]")) el.classList.toggle("lit", el.dataset.for === peek);
}

// The change being previewed, if any.
function ahead() {
  if (!sheet) return null;
  if (peek === "up") return sheet.next;
  if (peek.startsWith("spec")) return sheet.specs[+peek[4] - 1] || null;
  return null;
}
// The range to draw on the field while previewing, or 0.
export function previewRange() {
  const a = ahead() || (open && sheet?.next) || null;
  return a && sheet.kind !== 5 ? a.range : 0;
}

export function closePanel() {
  if (!ui || who < 0) return;
  who = -1; key = ""; sheet = null; peek = ""; taught = 0; looked = false;
  clearTimeout(taughtTimer); clearTimeout(dwell);
  hold.cancel();
  fold(false, true);
  ui.root.classList.remove("peeking", "selling", "choosing");
}

// The least room the panel can work in.
export function panelMin() {
  if (!ui) return null;
  const r = ui.root, s = getComputedStyle(r);
  const frame = parseFloat(s.paddingTop) + parseFloat(s.paddingBottom) + parseFloat(s.borderTopWidth) + parseFloat(s.borderBottomWidth);
  const base = Math.ceil(frame + ui.head.offsetHeight + (ui.acts.offsetHeight || ui.fork.offsetHeight) + (parseFloat(s.rowGap) || 0) * 2 + 4);
  const more = (n) => (open ? base + n : r.offsetHeight);
  return { width: 290, bare: more(40), height: more(84), fair: more(120) };
}

const delta = (c) => `<li class="${c.good ? "good" : "bad"}"><span>${c.label}</span><b>${c.from ? `<s>${c.from}</s><i aria-hidden="true"></i><span class="unseen"> to </span>` : "<em>New</em>"}${c.to}</b></li>`;
const spoken = (a) => [...a.changes.map((c) => (c.from ? `${c.label} ${c.from} to ${c.to}` : `${c.label} ${c.to}`)), ...a.gains].join(", ");

function paintStats() {
  const a = ahead(), selling = peek === "sell";
  ui.root.classList.toggle("peeking", !!a);
  ui.root.classList.toggle("selling", selling);
  let out;
  if (selling) {
    out = `<li class="note sell">${img("/ui/v3/icon-sell.webp")}<span>${hold.busy ? "Keep holding" : "Hold to sell"} for <b>${refund}</b> gold</span></li>`;
  } else if (sheet.off && !a) {
    out = `<li class="note off">${img("/ui/v3/camp/boss.webp")}<span>Out of action <b>${sheet.off}s</b></span></li>`;
  } else {
    out = sheet.main.map((r) => {
      const c = a?.changes.find((q) => q.key === r.key);
      const cls = c ? (c.good ? "good" : "bad") : sheet.buff && (r.key === "dmg" || r.key === "rate") ? "buffed" : "";
      return `<li class="${cls}" data-stat="${r.key}">${img(r.icon)}<b aria-hidden="true">${c ? c.to : r.text}</b><span class="unseen">${r.say}</span></li>`;
    }).join("");
  }
  html(ui.stats, out);
  // while a choice is previewed its name takes the title's place
  const spec = a?.branch ? a : null;
  text(ui.name, spec ? spec.name : sheet.name);
  ui.root.classList.toggle("choosing", !!spec);
  ui.root.classList.toggle("long", (spec || sheet).name.length > 11);
  for (const b of ui.picks) b.classList.toggle("lit", !!spec && +b.dataset.branch === spec.branch);
  paintState();
}

function paintState() {
  const s = sheet;
  let cls = "", v = "";
  if (s.off) { cls = ""; }
  else if (s.buff) { cls = "buff"; v = `${img("/ui/v3/icon-rally.webp")}+${pct(s.buff)}<span class="unseen"> from a War Banner</span>`; }
  else if (s.rank) { cls = "rank"; v = `${img("/ui/v3/camp/laurel.webp")}${s.rank}<span class="unseen"> veteran ranks</span>`; }
  hide(ui.state, !v);
  if (ui.state.className !== cls) ui.state.className = cls;
  html(ui.state, v);
}

function paintBody() {
  if (!open || !sheet) return;
  const s = sheet, parts = [];
  // the choice at hand leads
  for (const c of s.specs) {
    parts.push(`<section class="spec${c.cost ? "" : " shut"}" data-for="spec${c.branch}"><h4><span>${c.name}</span><span class="cost">${c.cost ? `${img(COIN)}${c.cost}` : `${img(LOCK)}Armory`}</span></h4>
      <p>${c.blurb}</p><ul class="rows">${c.changes.slice(0, 6).map(delta).join("")}</ul>${c.gains.length ? `<ul class="tags">${c.gains.map((t) => `<li>${t}</li>`).join("")}</ul>` : ""}</section>`);
  }
  if (!s.specs.length) parts.push(`<p class="about">${s.about}</p>`);
  if (s.off) parts.push(`<p class="line off">${img("/ui/v3/camp/boss.webp")}Out of action. Guard brings it back at once.</p>`);
  else if (s.buff) parts.push(`<p class="line buff">${img("/ui/v3/icon-rally.webp")}War Banner nearby: +${pct(s.buff)} damage</p>`);
  if (s.veteran) parts.push(`<p class="line rank">${img("/ui/v3/camp/laurel.webp")}${s.veteran}</p>`);
  parts.push(`<ul class="tags">${s.tags.map((t) => `<li>${t}</li>`).join("")}</ul>`);

  // every stat, beside what the next step makes of it
  const extra = s.rows.filter((r) => !r.main);
  if (s.next) {
    const rows = s.rows.map((r) => s.next.changes.find((c) => c.key === r.key) || { ...r, from: "", to: r.text, same: true });
    parts.push(`<section data-for="up"><h4><span>${s.state === "train" ? "Next training" : `Tier ${s.tier + 2}`}</span><span class="cost">${img(COIN)}${s.next.cost}</span></h4>
      <ul class="rows">${rows.map((c) => (c.same ? `<li><span>${c.label}</span><b>${c.to}</b></li>` : delta(c))).join("")}</ul></section>`);
  } else if (extra.length) {
    parts.push(`<ul class="rows">${extra.map((r) => `<li><span>${r.label}</span><b>${r.text}</b></li>`).join("")}</ul>`);
  }
  if (s.aims) parts.push(`<p class="line">${img("/ui/v3/icon-target.webp")}<span>Targets ${MODE_NOTES[mode] || MODE_NOTES[0]}</span></p>`);
  for (const p of s.perks) parts.push(`<p class="line perk">${img(`/ui/v3/camp/${p.key}.webp`)}<span><b>${p.name}.</b> ${p.text}</span></p>`);
  if (s.state === "locked") parts.push(`<p class="line">${img(LOCK)}<span>${s.why}</span></p>`);
  if (s.state === "max") parts.push(`<p class="line">${img("/ui/v3/camp/crown.webp")}<span>Fully upgraded</span></p>`);
  if (html(ui.body, parts.join(""))) for (const el of ui.body.querySelectorAll("[data-for]")) el.classList.toggle("lit", el.dataset.for === peek);
}

export function paintPanel(hud, rallying) {
  const sel = hud.sel, run = hud.run;
  const fresh = hud.selectedTower !== who;
  if (fresh) { closePanel(); who = hud.selectedTower; forkAt = 0; }
  const k = [sel.kind, sel.tier, sel.rank, sel.upgrade, sel.specA, sel.specB, sel.sell, sel.mode, sel.damage.toFixed(1), sel.range.toFixed(1), sel.cooldown.toFixed(3),
    sel.buff.toFixed(2), Math.ceil(Math.max(0, sel.off)), run ? +run.specs : "", run?.quest ? `${run.quest.lo}.${run.quest.hi}` : ""].join("|");
  gold = hud.gold;
  ui.rally.classList.toggle("active", !!rallying);
  ui.root.classList.toggle("rallying", !!rallying);
  if (k !== key || !ui.art.getAttribute("src")) {
    const was = sheet;
    key = k;
    sheet = towerSheet(sel, run);
    price = sel.upgrade; refund = sel.sell; mode = sel.mode;
    paint(was);
    H.changed();
  }
  ui.up.classList.toggle("poor", price > gold);
  ui.picks.forEach((b, i) => b.classList.toggle("poor", !!sheet.specs[i] && sheet.specs[i].cost > gold));
}

function paint(was) {
  const s = sheet, art = H.pic(s.kind, s.tier, 96);
  if (art) attr(ui.art, "src", art);
  attr(ui.tier, "aria-label", `Tier ${Math.min(4, s.tier + 1)} of 4`);
  html(ui.tier, [0, 1, 2, 3].map((i) => `<i class="${i <= s.tier ? "on" : ""}${i === 3 ? " spec" : ""}"></i>`).join(""));
  ui.root.classList.toggle("off", !!s.off);
  ui.root.classList.toggle("buffed", !!s.buff);

  hide(ui.aim, !s.aims); hide(ui.rally, !s.rallies);
  const m = MODES[mode] || "First";
  text(ui.aim.querySelector(".btn-label"), m);
  attr(ui.aim, "aria-label", `Target: ${m}`);
  attr(ui.aim, "data-hint", `Targets ${MODE_NOTES[mode] || MODE_NOTES[0]}. Press to change.`);

  const fork = s.state === "fork", dead = s.state === "locked" || s.state === "max";
  if (fork && was && was.state !== "fork") forkAt = performance.now();
  const held = ui.root.contains(document.activeElement) ? document.activeElement : null;
  hide(ui.up, fork); hide(ui.fork, !fork);
  ui.root.classList.toggle("forking", fork);
  if (held?.closest("[hidden]")) {
    // keep keyboard focus on the control that took its place
    const to = fork ? ui.picks.find((b, i) => s.specs[i].cost) : ui.up;
    if (keyed) to?.focus({ preventScroll: true }); else { held.blur(); peek = ""; }
  }

  ui.up.classList.toggle("locked", dead);
  ui.up.classList.toggle("maxed", s.state === "max");
  attr(ui.up.querySelector(".btn-lock"), "src", s.state === "max" ? "/ui/v3/camp/crown.webp" : LOCK);
  attr(ui.up, "aria-disabled", dead ? "true" : null);
  const cost = ui.up.querySelector(".btn-cost");
  hide(cost, dead);
  text(cost.lastElementChild, dead ? "" : price);
  const word = { locked: "Locked", max: "Max", train: "Train" }[s.state] || "Upgrade";
  text(ui.up.querySelector(".btn-label"), word);
  attr(ui.up, "aria-label", dead ? (s.state === "max" ? "Fully upgraded" : "Upgrade locked") : `${word} for ${price} gold`);
  text(ui.next, s.next ? spoken(s.next) : s.why);

  ui.picks.forEach((b, i) => {
    const c = s.specs[i];
    if (!c) return;
    const pic = H.pic(s.kind, c.level, 96);
    if (pic) attr(b.querySelector(".fork-art"), "src", pic);
    text(b.querySelector("strong"), c.name);
    text(b.querySelector(".fork-blurb"), c.gist);
    b.classList.toggle("wide", c.name.length > 12);
    text(b.querySelector(".btn-cost b"), c.cost || "Locked");
    attr(b.querySelector(".btn-cost img"), "src", c.cost ? COIN : LOCK);
    b.classList.toggle("shut", !c.cost);
    attr(b, "aria-disabled", c.cost ? null : "true");
    attr(b, "aria-label", c.cost ? `${c.name}, ${c.cost} gold. ${c.blurb}` : `${c.name}, locked. Unlock it in the Armory.`);
    const more = spoken({ changes: c.changes.filter((q) => !s.main.some((r) => r.key === q.key)).slice(0, 3), gains: c.gains });
    attr(b, "data-hint", !c.cost ? `${c.blurb} Unlock it in the Armory.` : more ? `${c.blurb} ${more}.` : c.blurb);
  });

  text(ui.sell.querySelector(".btn-cost b"), refund);
  attr(ui.sell, "aria-label", `Sell for ${refund} gold. Press and hold.`);
  paintStats();
  paintBody();
}
