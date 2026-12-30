const VERSION = "td-v2.0.0";
const CACHE = `td-cache-${VERSION}`;
const PRECACHE = [
  "/",
  "/index.html",
  "/styles.css",
  "/game.js",
  "/render3d.js",
  "/vendor/three.module.js",
  "/ui/logo.png",
  "/ui/panel.png",
  "/assets/keyart.jpg",
  "/td.wasm",
  "/manifest.webmanifest",
  "/favicon.ico",
  "/icons/icon-192.png",
  "/icons/icon-512.png",
  "/icons/icon-512-maskable.png",
  "/icons/apple-touch-icon.png",
  "/icons/favicon-32.png",
  "/assets/atlas.png",
  "/assets/atlas.webp",
  "/assets/logo.png",
  "/assets/map-0.png",
  "/assets/map-1.png",
  "/assets/map-2.png",
  "/assets/panel.png",
  "/assets/button.png",
  "/assets/splash.png",
  "/assets/screenshot-desktop.png",
  "/assets/screenshot-mobile.png",
  "/assets/audio/click.ogg",
  "/assets/audio/place.ogg",
  "/assets/audio/upgrade.ogg",
  "/assets/audio/sell.ogg",
  "/assets/audio/wave.ogg",
  "/assets/audio/leak.ogg",
  "/assets/audio/death.ogg",
  "/assets/audio/win.ogg",
  "/assets/audio/lose.ogg",
  "/assets/audio/bolt.ogg",
  "/assets/audio/mortar.ogg",
  "/assets/audio/frost.ogg",
  "/assets/audio/lance.ogg",
  "/assets/audio/hit.ogg",
  "/assets/audio/boom.ogg",
  "/assets/audio/invalid.ogg",
  "/assets/audio/music.ogg",
  "/assets/audio/menu.ogg",
  "/assets/audio/battle.ogg",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(PRECACHE)));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())
  );
});

self.addEventListener("message", (event) => {
  if (event.data === "skipWaiting") self.skipWaiting();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  event.respondWith(
    caches.match(req).then((hit) => {
      const fetched = fetch(req).then((res) => {
        const copy = res.clone();
        caches.open(CACHE).then((cache) => cache.put(req, copy));
        return res;
      }).catch(() => hit);
      return hit || fetched;
    })
  );
});
