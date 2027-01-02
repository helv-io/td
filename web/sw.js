// Keeps the game playable offline.
const VERSION = "td-v3.1.0";
const CACHE = `td-cache-${VERSION}`;
// Audio outlives releases: each file's address carries a hash of its content.
const AUDIO = "td-audio";
// written by tools/precache.py
const PRECACHE = [
  "/",
  "/account3.js",
  "/anim3.js",
  "/art3.js",
  "/audio3.js",
  "/battle3.js",
  "/board.js",
  "/book3.css",
  "/book3.js",
  "/camp3.js",
  "/campdefs.js",
  "/diorama3.js",
  "/field3.js",
  "/foes3.js",
  "/game.js",
  "/gl2d.js",
  "/kit3.js",
  "/legal.css",
  "/manifest.webmanifest",
  "/menu3.js",
  "/merge3.js",
  "/meteor3.js",
  "/painted.js",
  "/preview3.js",
  "/privacy.html",
  "/progress3.js",
  "/rig3.js",
  "/roster.js",
  "/run3.js",
  "/show3.js",
  "/sound3.js",
  "/splash3.css",
  "/splash3.js",
  "/styles.css",
  "/sync3.js",
  "/td.wasm",
  "/terms.html",
  "/ui3.js",
  "/wire3.js",
  "/assets/audio/fx/sfx.json",
  "/assets/audio/music/music.json",
  "/assets/v3/atlas.json",
  "/assets/v3/atlas.webp",
  "/assets/v3/dio/back-mere.webp",
  "/assets/v3/dio/back-ridge.webp",
  "/assets/v3/dio/back-vale.webp",
  "/assets/v3/dio/dio.json",
  "/assets/v3/dio/ground-mere.webp",
  "/assets/v3/dio/ground-ridge.webp",
  "/assets/v3/dio/ground-vale.webp",
  "/assets/v3/dio/side-mere.webp",
  "/assets/v3/dio/side-ridge.webp",
  "/assets/v3/dio/side-vale.webp",
  "/assets/v3/foes/bat.glb",
  "/assets/v3/foes/berserker.glb",
  "/assets/v3/foes/caravan.glb",
  "/assets/v3/foes/dio_crystal.glb",
  "/assets/v3/foes/dio_fence.glb",
  "/assets/v3/foes/dio_gate.glb",
  "/assets/v3/foes/dio_maple.glb",
  "/assets/v3/foes/dio_oak.glb",
  "/assets/v3/foes/dio_pine.glb",
  "/assets/v3/foes/dio_rocks.glb",
  "/assets/v3/foes/dio_snowpine.glb",
  "/assets/v3/foes/dio_tower.glb",
  "/assets/v3/foes/dragon.glb",
  "/assets/v3/foes/goblin.glb",
  "/assets/v3/foes/guard.glb",
  "/assets/v3/foes/knight.glb",
  "/assets/v3/foes/necro.glb",
  "/assets/v3/foes/orc.glb",
  "/assets/v3/foes/paladin.glb",
  "/assets/v3/foes/ram.glb",
  "/assets/v3/foes/shaman.glb",
  "/assets/v3/foes/shield.glb",
  "/assets/v3/foes/skeleton.glb",
  "/assets/v3/foes/soldier.glb",
  "/assets/v3/foes/troll.glb",
  "/assets/v3/foes/warg.glb",
  "/assets/v3/foes/wyvern.glb",
  "/assets/v3/frostmere-lo.webp",
  "/assets/v3/frostmere-water.png",
  "/assets/v3/frostmere.webp",
  "/assets/v3/greenvale-lo.webp",
  "/assets/v3/greenvale-water.png",
  "/assets/v3/greenvale.webp",
  "/assets/v3/icons/alchemist.webp",
  "/assets/v3/icons/archer.webp",
  "/assets/v3/icons/ballista.webp",
  "/assets/v3/icons/banner.webp",
  "/assets/v3/icons/barracks.webp",
  "/assets/v3/icons/catapult.webp",
  "/assets/v3/icons/mage.webp",
  "/assets/v3/ironridge-lo.webp",
  "/assets/v3/ironridge-water.png",
  "/assets/v3/ironridge.webp",
  "/assets/v3/kit/auto.png",
  "/assets/v3/kit/kit.json",
  "/assets/v3/kit/props.webp",
  "/assets/v3/kit/strips.webp",
  "/assets/v3/kit/terrain.webp",
  "/assets/v3/kit/winter.webp",
  "/assets/v3/realm/armory.webp",
  "/assets/v3/realm/chronicle.webp",
  "/assets/v3/realm/legend.webp",
  "/assets/v3/realm/mode-campaign.webp",
  "/assets/v3/realm/mode-run.webp",
  "/assets/v3/realm/reveal.webp",
  "/assets/v3/realm/stages/barrow.webp",
  "/assets/v3/realm/stages/emberloop.webp",
  "/assets/v3/realm/stages/frostmere.webp",
  "/assets/v3/realm/stages/greenvale.webp",
  "/assets/v3/realm/stages/howling.webp",
  "/assets/v3/realm/stages/ironridge.webp",
  "/assets/v3/realm/stages/millrace.webp",
  "/assets/v3/realm/stages/mistfall.webp",
  "/assets/v3/realm/stages/rimewood.webp",
  "/assets/v3/realm/stages/twincuts.webp",
  "/assets/v3/realm/stages/wheatfield.webp",
  "/assets/v3/realm/stages/wolfden.webp",
  "/assets/v3/realm/world.webp",
  "/assets/v3/title-tall.webp",
  "/assets/v3/title.webp",
  "/fonts/grenze.woff2",
  "/icons/v3/apple-touch-icon.png",
  "/icons/v3/favicon.ico",
  "/icons/v3/icon-192.png",
  "/icons/v3/icon-512-maskable.png",
  "/icons/v3/icon-512.png",
  "/ui/v3/booncard.webp",
  "/ui/v3/boons/anvil.webp",
  "/ui/v3/boons/arrows.webp",
  "/ui/v3/boons/chalice.webp",
  "/ui/v3/boons/clover.webp",
  "/ui/v3/boons/crystal.webp",
  "/ui/v3/boons/hammer.webp",
  "/ui/v3/boons/horn.webp",
  "/ui/v3/boons/hourglass.webp",
  "/ui/v3/boons/lantern.webp",
  "/ui/v3/boons/purse.webp",
  "/ui/v3/boons/scale.webp",
  "/ui/v3/boons/scroll.webp",
  "/ui/v3/boons/shield.webp",
  "/ui/v3/boons/spyglass.webp",
  "/ui/v3/boons/sword.webp",
  "/ui/v3/boons/vial.webp",
  "/ui/v3/camp/aegis.webp",
  "/ui/v3/camp/again.webp",
  "/ui/v3/camp/armory.webp",
  "/ui/v3/camp/back.webp",
  "/ui/v3/camp/bane.webp",
  "/ui/v3/camp/boss-done.webp",
  "/ui/v3/camp/boss-open.webp",
  "/ui/v3/camp/boss.webp",
  "/ui/v3/camp/btn-blue.webp",
  "/ui/v3/camp/btn-red.webp",
  "/ui/v3/camp/btn-wood.webp",
  "/ui/v3/camp/bulwark.webp",
  "/ui/v3/camp/chest.webp",
  "/ui/v3/camp/cluster.webp",
  "/ui/v3/camp/comets.webp",
  "/ui/v3/camp/crater.webp",
  "/ui/v3/camp/crown.webp",
  "/ui/v3/camp/dice.webp",
  "/ui/v3/camp/dove.webp",
  "/ui/v3/camp/drums.webp",
  "/ui/v3/camp/easel.webp",
  "/ui/v3/camp/echo.webp",
  "/ui/v3/camp/execute.webp",
  "/ui/v3/camp/flak.webp",
  "/ui/v3/camp/gear.webp",
  "/ui/v3/camp/guest.webp",
  "/ui/v3/camp/herald.webp",
  "/ui/v3/camp/heroic.webp",
  "/ui/v3/camp/iron.webp",
  "/ui/v3/camp/key.webp",
  "/ui/v3/camp/knight.webp",
  "/ui/v3/camp/laurel.webp",
  "/ui/v3/camp/lens.webp",
  "/ui/v3/camp/letter.webp",
  "/ui/v3/camp/lock.webp",
  "/ui/v3/camp/lute.webp",
  "/ui/v3/camp/map.webp",
  "/ui/v3/camp/mark.webp",
  "/ui/v3/camp/node-done.webp",
  "/ui/v3/camp/node-legend.webp",
  "/ui/v3/camp/node-locked.webp",
  "/ui/v3/camp/node-open.webp",
  "/ui/v3/camp/panel.webp",
  "/ui/v3/camp/quake.webp",
  "/ui/v3/camp/rays.webp",
  "/ui/v3/camp/recruit.webp",
  "/ui/v3/camp/renown.webp",
  "/ui/v3/camp/ribbon-red.webp",
  "/ui/v3/camp/shield.webp",
  "/ui/v3/camp/skewer.webp",
  "/ui/v3/camp/snare.webp",
  "/ui/v3/camp/star-off.webp",
  "/ui/v3/camp/star.webp",
  "/ui/v3/camp/twin.webp",
  "/ui/v3/camp/wildfire.webp",
  "/ui/v3/card.webp",
  "/ui/v3/icon-book.webp",
  "/ui/v3/icon-cancel.webp",
  "/ui/v3/icon-check.webp",
  "/ui/v3/icon-coin.webp",
  "/ui/v3/icon-fast.webp",
  "/ui/v3/icon-guard.webp",
  "/ui/v3/icon-heart.webp",
  "/ui/v3/icon-meteor.webp",
  "/ui/v3/icon-pause.webp",
  "/ui/v3/icon-play.webp",
  "/ui/v3/icon-rally.webp",
  "/ui/v3/icon-sell.webp",
  "/ui/v3/icon-speaker.webp",
  "/ui/v3/icon-target.webp",
  "/ui/v3/icon-upgrade.webp",
  "/ui/v3/icon-wave.webp",
  "/ui/v3/logo.webp",
  "/ui/v3/plaque.webp",
  "/ui/v3/ribbon.webp",
  "/ui/v3/round.webp",
  "/ui/v3/splash/banner-glint.webp",
  "/ui/v3/splash/banner-wings.webp",
  "/ui/v3/splash/banner.webp",
  "/ui/v3/splash/boss-glint.webp",
  "/ui/v3/splash/boss-wings.webp",
  "/ui/v3/splash/boss.webp",
  "/ui/v3/splash/champ-glint.webp",
  "/ui/v3/splash/champ-wings.webp",
  "/ui/v3/splash/champ.webp",
  "/ui/v3/splash/digits.webp",
  "/ui/v3/splash/fire.webp",
  "/ui/v3/splash/ribbon-boss.webp",
  "/ui/v3/splash/ribbon.webp",
  "/ui/v3/splash/spark.webp",
  "/ui/v3/view/expand.webp",
  "/ui/v3/view/minus.webp",
  "/ui/v3/view/next.webp",
  "/ui/v3/view/plus.webp",
  "/ui/v3/view/reset.webp",
  "/ui/v3/view/shrink.webp",
  "/ui/v3/weather-fog.webp",
  "/ui/v3/weather-gale.webp",
  "/ui/v3/weather-moon.webp",
  "/ui/v3/weather-rain.webp",
];

// v2 hid its update button behind the title screen, so players on v2 are
// moved over at once.
const fromV2 = async () => (await caches.keys()).some((k) => k.startsWith("td-cache-td-v2"));

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(PRECACHE.map((u) => new Request(u, { cache: "no-cache" }))))
    .then(async () => { if (await fromV2()) await self.skipWaiting(); }));
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const old = await fromV2();
    await Promise.all((await caches.keys()).filter((k) => k !== CACHE && k !== AUDIO).map((k) => caches.delete(k)));
    await self.clients.claim();
    // not awaited: the navigation waits for activation to finish
    if (old) for (const c of await self.clients.matchAll({ type: "window" })) c.navigate(c.url).catch(() => {});
  })());
});

const isAudio = (url) => url.pathname.startsWith("/assets/audio/") && /\.(ogg|m4a)$/.test(url.pathname);

async function audio(req) {
  const cache = await caches.open(AUDIO);
  const hit = await cache.match(req);
  if (hit) return hit;
  const res = await fetch(req);
  if (res.status === 200) await cache.put(req, res.clone()).catch(() => {});
  return res;
}

// Fetches the audio this browser plays, one file at a time, and drops the
// rest. `spare` leaves music to be kept as it is played.
async function keep(list, spare) {
  const want = new Set(list.map((u) => new URL(u, self.location.origin)).filter(isAudio).map((u) => u.href));
  const cache = await caches.open(AUDIO);
  for (const req of await cache.keys()) if (!want.has(req.url)) await cache.delete(req);
  for (const u of want) if (!spare || !u.includes("/audio/music/")) await audio(new Request(u)).catch(() => {});
}

self.addEventListener("message", (event) => {
  if (event.data === "skipWaiting") self.skipWaiting();
  else if (Array.isArray(event.data?.keep)) event.waitUntil(keep(event.data.keep, !!event.data.spare));
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  // accounts and sync always go to the network, and so does Google sign-in
  const url = new URL(req.url);
  if (url.origin !== self.location.origin || url.pathname.startsWith("/api/")) return;
  if (isAudio(url)) { event.respondWith(audio(req)); return; }
  // every other address of the game is the same page
  const legal = /^\/(privacy|terms)(\/|\.html)?$/.exec(url.pathname);
  const page = req.mode === "navigate" ? (legal ? `/${legal[1]}.html` : "/") : null;
  event.respondWith(caches.open(CACHE).then(async (cache) => {
    const key = page || req;
    const hit = await cache.match(key);
    const fetched = fetch(page || req).then((res) => {
      if (res.status === 200 && !res.redirected) cache.put(key, res.clone()).catch(() => {});
      return res;
    });
    if (!hit) return fetched;
    event.waitUntil(fetched.catch(() => {}));
    return hit;
  }));
});
