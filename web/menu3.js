// Menus around every mode: settings, Quick Play, the menu inside a battle and
// the screen that closes a Quick Play battle or a run. camp3.js hosts them.
import { setting, setSetting } from "./sync3.js";
import { accountShown, accountLabel, signedIn } from "./account3.js";

export const VERSION = "3.0.0";
export const MAPS = ["Greenvale", "Ironridge", "Frostmere"];
const MAP_LINES = ["One winding road over a river bridge.", "Two mine roads meet at a gorge bridge.", "A frozen crossroads. Flyers cross the lake."];
const DIFFS = ["Easy", "Normal", "Hard"];
// gold and lives by difficulty, as in battle.blood; Ironridge adds 40 gold
const DIFF_KIT = [[320, 25], [270, 20], [250, 18]];
export const QUALITIES = [["low", "Low"], ["medium", "Medium"], ["high", "High"]];

export const DEEDS = [
  { id: "tower", label: "First tower", text: "Build a tower", icon: "/assets/v3/icons/archer.webp" },
  { id: "hold", label: "First hold", text: "Win a battle", icon: "/ui/v3/camp/shield.webp" },
  { id: "stars", label: "Three stars", text: "Earn three stars in one battle", icon: "/ui/v3/camp/star.webp" },
  { id: "meteor", label: "Skyfall", text: "Cast Meteor", icon: "/ui/v3/icon-meteor.webp" },
  { id: "guard", label: "Second wind", text: "Call Guard", icon: "/ui/v3/icon-guard.webp" },
  { id: "endless", label: "Endless", text: "Reach wave 25", icon: "/ui/v3/boons/hourglass.webp" },
  { id: "book", label: "Field notes", text: "Build every tower and meet every monster", icon: "/ui/v3/icon-book.webp" },
];
const read = (k) => { try { return localStorage.getItem(k); } catch { return null; } };
const write = (k, v) => { try { localStorage.setItem(k, v); } catch { /* storage is full or blocked */ } };
export const deedDone = (id) => read(`td.ach.${id}`) === "1";
export const quickStars = (map, diff) => Math.max(0, Math.min(3, Number(read(`td.stars.${map}.${diff}`)) || 0));
export const starsFor = (lives) => (lives >= 15 ? 3 : lives >= 8 ? 2 : 1);
const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

// `ui` lends the shared pieces and the dialog host of camp3.js.
export function buildMenus(ui) {
  const { H, ic, img, stars, round, button, ribbon, closeBtn, onAct, screens } = ui;
  const legal = `<p class="c-legal"><span>v${VERSION}</span><a href="/privacy" target="_blank" rel="opener">Privacy</a><a href="/terms" target="_blank" rel="opener">Terms</a></p>`;
  const seg = (act, cur, opts, label) => `<div class="c-seg" role="group" aria-label="${label}">${opts.map(([v, name]) => `<button type="button" data-act="${act}" data-v="${v}" class="${v === cur ? "on" : ""}" aria-pressed="${v === cur}">${name}</button>`).join("")}</div>`;
  const toggle = (name, icon, label, sub, on = setting(name), off = false) => `<button type="button" class="c-switch${on ? " on" : ""}" id="opt-${name}" role="switch" aria-checked="${on}" data-act="flip" data-v="${name}"${off ? ' aria-disabled="true"' : ""}>
    ${img(icon)}<span class="c-switch-copy"><b>${label}</b>${sub ? `<small>${sub}</small>` : ""}</span><i aria-hidden="true"></i></button>`;
  const slider = (name, icon, label) => `<label class="c-slider">${img(icon)}<b>${label}</b><input type="range" id="opt-${name}" data-level="${name}" min="0" max="100" step="5" value="${setting(name)}" style="--f:${setting(name)}%"><output>${setting(name)}</output></label>`;

  // ---------- settings ----------
  let sure = false, wiped = false, inBattle = false;
  function settingsHtml() {
    const calm = ui.still(), got = DEEDS.filter((d) => deedDone(d.id)).length;
    return `<div class="c-panel set-panel${setting("sound") ? "" : " hushed"}">${closeBtn}
      <div class="stage-head">${ribbon("Settings")}</div>
      <div class="set-main">
        <section><h3>Sound</h3>
          ${toggle("sound", "/ui/v3/icon-speaker.webp", "Sound", "")}
          ${slider("music", ic("lute"), "Music")}
          ${slider("effects", ic("herald"), "Effects")}
        </section>
        <section><h3>Display</h3>
          ${toggle("shake", ic("quake"), "Screen shake", calm ? "Off while your device reduces motion" : "", calm ? false : setting("shake"), calm)}
          <div class="set-quality">${img(ic("easel"))}<b>Graphics</b>${seg("quality", H.quality(), QUALITIES, "Graphics")}</div>
        </section>
        <div class="set-more">
          ${!inBattle && accountShown() ? button("set-account", `${img(ic(signedIn() ? "knight" : "key"))}<em>${esc(accountLabel())}</em>`, "wood", 'id="btn-account"') : ""}
          ${H.canInstall() ? button("install", `${img("/ui/v3/icon-upgrade.webp")}Install`, "wood") : ""}
          ${inBattle ? "" : button("reset", wiped ? "Campaign reset" : sure ? (signedIn() ? "Erase on every device?" : "Erase all progress?") : "Reset campaign", sure ? "red" : "wood", `id="btn-reset"${sure ? " data-sure" : ""}`)}
        </div>
      </div>
      <section class="set-deeds"><h3>Achievements <span>${got}/${DEEDS.length}</span></h3>
        <ul id="achievements">${DEEDS.map((d) => `<li class="${deedDone(d.id) ? "got" : ""}">${img(d.icon)}<span><b>${d.label}</b>${d.text}</span>${deedDone(d.id) ? img("/ui/v3/icon-check.webp", "got-mark") : ""}</li>`).join("")}</ul>
      </section>
      <footer class="set-foot">${legal}${button("close", "Done", "blue c-go", 'id="btn-settings-close"')}</footer>
    </div>`;
  }
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  function repaintSettings() {
    const held = document.activeElement, key = held?.id ? `#${held.id}` : held?.dataset?.act ? `[data-act="${held.dataset.act}"]${held.dataset.v ? `[data-v="${held.dataset.v}"]` : ""}` : "";
    ui.repaintDialog();
    if (key) screens.dialog.querySelector(key)?.focus({ preventScroll: true });
  }
  function openSettings(battle = null) {
    sure = wiped = false; inBattle = !!battle;
    ui.openDialog("settings", "Settings", settingsHtml);
    if (battle) ui.onClosed(() => { if (inBattle) battle(); });
  }
  screens.dialog.addEventListener("input", (ev) => {
    const name = ev.target.dataset?.level;
    if (!name) return;
    const v = +ev.target.value;
    ev.target.style.setProperty("--f", `${v}%`);
    ev.target.nextElementSibling.textContent = v;
    if (!setting("sound") && v > 0) { setSetting("sound", true); const s = screens.dialog.querySelector("#opt-sound"); s.classList.add("on"); s.setAttribute("aria-checked", "true"); screens.dialog.querySelector(".set-panel").classList.remove("hushed"); }
    H.level(name, v);
  });
  screens.dialog.addEventListener("change", (ev) => {
    const name = ev.target.dataset?.level;
    if (!name) return;
    setSetting(name, +ev.target.value);
    H.settingsChanged();
    if (name === "effects") H.sfx("coins");
  });
  onAct.flip = (b) => {
    const name = b.dataset.v;
    if (b.getAttribute("aria-disabled")) { H.sfx("invalid"); return; }
    setSetting(name, !setting(name));
    H.settingsChanged();
    H.sfx("toggle");
    if (name === "endless") paintQuick(); else repaintSettings();
  };
  onAct.quality = (b) => { H.setQuality(b.dataset.v); repaintSettings(); };
  onAct.reset = () => {
    if (wiped) return;
    if (!sure) { sure = true; repaintSettings(); return; }
    sure = false; wiped = true;
    ui.resetCampaign();
    repaintSettings();
  };
  onAct["set-account"] = () => { ui.closeDialog(); ui.openAccount(); };
  onAct.install = () => { H.install(); ui.closeDialog(); };

  // ---------- quick play ----------
  const kept = read("td.quickdiff");
  const quick = { map: 0, diff: ["0", "1", "2"].includes(kept) ? +kept : 1 };
  let raf = 0, then = 0;
  const total = () => MAPS.reduce((n, _, m) => n + [0, 1, 2].reduce((k, d) => k + quickStars(m, d), 0), 0);

  function openQuick(map) {
    if (map != null && !ui.quickLock(map)) quick.map = map;
    if (ui.quickLock(quick.map)) quick.map = 0;
    ui.show("quick");
    screens.quick.innerHTML = `<div class="modes-sky"></div>
      <header class="c-top">${round("back", ic("back"), "Back")}<div class="c-title"><strong>Quick Play</strong><small>Every tower, twenty waves</small></div><div class="c-purse"></div>${round("settings", ic("gear"), "Settings", 'id="btn-settings"')}</header>
      <div class="quick-inner">
        <div class="quick-row" role="radiogroup" aria-label="Map">${MAPS.map((name, m) => `<div class="quick-card" data-map="${m}" style="--i:${m}">
          <button type="button" class="quick-pick" data-act="qmap" data-v="${m}" role="radio"><span class="quick-art"><canvas class="map-live" data-map="${m}" width="480" height="270"></canvas><span class="quick-lock">${img(ic("lock"))}</span></span>
          <span class="quick-copy"><strong>${name}</strong><span class="quick-line"></span><span class="quick-stars"></span></span></button>
          ${round("qscout", ic("lens"), `Scout ${name}`, `data-v="${m}"`)}</div>`).join("")}</div>
        <div class="c-panel quick-bar"></div>
      </div>`;
    paintQuick();
    for (let m = 0; m < MAPS.length; m++) H.preview(m);
    cancelAnimationFrame(raf); then = performance.now();
    raf = requestAnimationFrame(drawQuick);
  }
  function paintQuick() {
    if (screens.quick.hidden) return;
    const endless = setting("endless");
    screens.quick.querySelector(".c-purse").innerHTML = `<span class="c-chip" title="Stars won on every difficulty" aria-label="${total()} of 27 stars">${img(ic("star"))}<b>${total()}</b><small>/27</small></span>`;
    screens.quick.querySelector(".c-title small").textContent = endless ? "Every tower, endless waves" : "Every tower, twenty waves";
    screens.quick.querySelectorAll(".quick-card").forEach((card) => {
      const m = +card.dataset.map, why = ui.quickLock(m), on = m === quick.map;
      card.classList.toggle("on", on); card.classList.toggle("quick-locked", !!why);
      const pick = card.querySelector(".quick-pick");
      pick.setAttribute("aria-checked", on);
      if (why) pick.setAttribute("aria-disabled", "true"); else pick.removeAttribute("aria-disabled");
      card.querySelector(".quick-line").textContent = why || MAP_LINES[m];
      card.querySelector(".quick-stars").innerHTML = stars(quickStars(m, quick.diff));
      card.querySelector(".c-round").hidden = !!why;
    });
    const [gold, lives] = DIFF_KIT[quick.diff];
    const bar = screens.quick.querySelector(".quick-bar"), held = bar.contains(document.activeElement) ? document.activeElement : null;
    const key = held && `[data-act="${held.dataset.act}"]${held.dataset.v ? `[data-v="${held.dataset.v}"]` : ""}`;
    bar.innerHTML = `<div class="quick-diff">${seg("qdiff", quick.diff, DIFFS.map((d, i) => [i, d]), "Difficulty")}
        <ul class="c-facts"><li>${img("/ui/v3/icon-coin.webp")}<span>${gold + (quick.map === 1 ? 40 : 0)} gold</span></li><li>${img("/ui/v3/icon-heart.webp")}<span>${lives} lives</span></li></ul></div>
      ${toggle("endless", "/ui/v3/boons/hourglass.webp", "Endless", "No last wave")}
      ${button("qgo", "Battle", "blue c-go", 'id="btn-map-play"')}`;
    if (key) bar.querySelector(key)?.focus({ preventScroll: true });
  }
  function drawQuick(t) {
    if (screens.quick.hidden) return;
    const dt = Math.min(0.05, Math.max(0, (t - then) / 1000)); then = t;
    H.drawPreviews(dt, [...screens.quick.querySelectorAll(".map-live")]);
    raf = requestAnimationFrame(drawQuick);
  }
  onAct.qmap = (b, ev) => {
    const m = +b.dataset.v;
    if (ui.quickLock(m)) { H.sfx("invalid"); b.classList.remove("nope"); void b.offsetWidth; b.classList.add("nope"); return; }
    if (m === quick.map && ev?.detail > 1) { onAct.qgo(); return; }
    quick.map = m; H.sfx("select"); paintQuick();
  };
  onAct.qdiff = (b) => { quick.diff = +b.dataset.v; write("td.quickdiff", String(quick.diff)); paintQuick(); };
  onAct.qscout = (b) => { quick.map = +b.dataset.v; paintQuick(); H.scout(+b.dataset.v); };
  onAct.qgo = () => {
    if (ui.quickLock(quick.map)) return;
    H.sfx("march");
    ui.hideCamp();
    H.start(quick.map, quick.diff);
  };

  // ---------- inside a battle ----------
  // o: { title, sub, leave, leaveNote, restart, hold, release, quit, again }
  let menu = null;
  function openBattleMenu(o) {
    menu = { ...o, ask: "", gone: false };
    const me = menu;
    o.hold();
    const paint = () => {
      if (me.ask) {
        const quit = me.ask === "quit";
        return `<div class="c-panel ask-panel"><h2>${quit ? `${o.leave}?` : `${o.restart}?`}</h2>
          <p class="c-lede">${quit ? o.leaveNote : o.restartNote}</p>
          <div class="c-row">${button("m-stay", "Stay", "blue c-go")}${button(quit ? "m-quit" : "m-again", quit ? o.leave : o.restart, "red")}</div></div>`;
      }
      return `<div class="c-panel menu-panel">${closeBtn}<div class="stage-head">${ribbon("Paused")}</div>
        <p class="c-lede"><b>${o.title}</b></p><p class="c-sub">${o.sub}</p>
        <div class="menu-acts">
          ${button("close", `${img("/ui/v3/icon-play.webp")}Resume`, "blue c-go")}
          ${button("m-settings", `${img(ic("gear"))}Settings`, "wood")}
          ${o.restart ? button("m-restart", `${img(ic("again"))}${o.restart}`, "wood") : ""}
          ${button("m-leave", `${img(ic("back"))}${o.leave}`, "red")}
        </div>
        <p class="menu-keys">${[["1-7", "towers"], ["U", "upgrade"], ["Enter", "wave"], ["Space", "pause"], ["M", "meteor"], ["G", "guard"]].map(([k, t]) => `<span><kbd>${k}</kbd> ${t}</span>`).join("")}</p></div>`;
    };
    const open = () => {
      ui.openDialog("battle-menu", "Battle menu", paint);
      ui.onClosed(() => { if (!me.gone && !me.away) me.release(); });
    };
    me.open = open;
    me.paint = () => { ui.repaintDialog(); screens.dialog.querySelector(".c-go")?.focus({ preventScroll: true }); };
    open();
  }
  const done = (fn) => { menu.gone = true; ui.closeDialog(); fn(); };
  onAct["m-settings"] = () => { const me = menu; me.away = true; ui.closeDialog(); me.away = false; openSettings(me.open); };
  onAct["m-stay"] = () => { menu.ask = ""; menu.paint(); };
  onAct["m-leave"] = () => { if (menu.leaveNote) { menu.ask = "quit"; menu.paint(); } else done(menu.quit); };
  onAct["m-restart"] = () => { if (menu.restartNote) { menu.ask = "again"; menu.paint(); } else done(menu.again); };
  onAct["m-quit"] = () => done(menu.quit);
  onAct["m-again"] = () => done(menu.again);

  // ---------- the end of a battle ----------
  const cell = (n, label) => `<span><b>${n}</b>${label}</span>`;
  const share = () => button("share", `${img(ic("letter"))}Share`, "wood", 'id="btn-share"');
  const acts = (home, again) => {
    const leave = (fn) => () => { screens.spoils.hidden = true; fn(); };
    onAct.home = leave(home); onAct.again = leave(again); onAct.share = () => H.share();
  };

  // r: { won, stars, best, home, again }
  function quickEnds(hud, r) {
    const name = MAPS[hud.map] || MAPS[0], endless = !hud.maxWave, held = r.won ? hud.wave : Math.max(0, hud.wave - 1);
    const title = r.won ? "Victory" : endless ? `Fell on wave ${hud.wave}` : "Defeat";
    const sub = r.won ? `${name} holds on ${DIFFS[hud.diff]}. ${plural(hud.lives, "life", "lives")} kept.` : endless ? `${name} held for ${plural(held, "wave")}.` : `${held} of ${hud.maxWave} cleared at ${name}.`;
    acts(r.home, r.again);
    ui.showSpoils(r.won ? "won" : "lost", title, r.won ? stars(r.stars, "huge") : `<div class="spoils-crest">${img(ic(endless ? "laurel" : "boss"))}</div>`, `
      <p class="c-lede">${sub}</p>
      <div class="run-stats">${cell(held, held === 1 ? "wave held" : "waves held")}${cell(hud.kills, "foes slain")}${cell(hud.leaked, "broke through")}</div>
      ${r.won && r.stars < 3 ? `<p class="c-sub">Keep 15 lives for three stars.</p>` : r.best ? `<p class="c-sub">A new best on ${DIFFS[hud.diff]}.</p>` : ""}`,
    `${button("home", "Maps", r.won ? "blue c-go" : "wood", 'id="btn-banner-maps"')}${share()}${button("again", r.won ? "Play again" : "Retry", r.won ? "wood" : "blue c-go", 'id="btn-again"')}`,
    r.won ? r.stars : 0);
  }
  // r: { best, top, record, seed, home, again }
  function runEnds(hud, r) {
    acts(r.home, r.again);
    ui.showSpoils(r.record ? "won" : "lost", `Fell on wave ${hud.wave}`, `<div class="spoils-crest">${img(ic(r.record ? "crown" : "laurel"))}</div>`, `
      <p class="c-lede" id="banner-tally">${r.record ? "A new best!" : `Best: wave ${r.best}.`} Seed ${r.seed}.</p>
      <div class="run-stats">${cell(hud.run.score, "score")}${cell(hud.kills, "foes slain")}${cell(r.top, "best score")}</div>`,
    `${button("home", "Menu", "wood", 'id="btn-banner-maps"')}${share()}${button("again", "New run", "blue c-go", 'id="btn-again"')}`, 0);
  }

  return {
    openSettings, openQuick, openBattleMenu, quickEnds, runEnds,
    repaint() { paintQuick(); if (!screens.dialog.hidden && screens.dialog.matches(".settings") && !document.activeElement?.matches?.("input[type=range]")) repaintSettings(); },
  };
}
