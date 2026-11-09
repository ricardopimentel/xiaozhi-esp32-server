// Service Worker XiaoZhi Companion PWA
const CACHE_NAME = "companion-pwa-v65";
const PRECACHE_ASSETS = [
  "/app/",
  "/app/manifest.json",
  "/app/static/style.css",
  "/app/static/icons.js",
  "/app/static/faces_preview.js",
  "/app/static/rain-glass.svg",
  "/app/static/app.js",
  "/app/static/games.js",
  "/app/static/icon-192.png",
  "/app/static/icon-512.png"
];

self.addEventListener("install", (event) => {
  self.skipWaiting();
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE_ASSETS)).catch(() => {})
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))
      );
    }).then(() => self.clients.claim())
  );
});

// Interceptador fetch obrigatório para critérios de instalação PWA do Chrome/Android
self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET" || !event.request.url.startsWith("http")) {
    return;
  }
  // Nunca intercepta nem interfere em WebSockets ou endpoints REST da API
  if (event.request.url.includes("/ws/") || event.request.url.includes("/api/")) {
    return;
  }

  // Network first: sempre tenta pegar o conteúdo mais novo, com fallback transparente
  event.respondWith(
    fetch(event.request)
      .then((networkRes) => {
        if (networkRes && networkRes.status === 200 && networkRes.type === "basic") {
          const resClone = networkRes.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, resClone));
        }
        return networkRes;
      })
      .catch(() => caches.match(event.request))
  );
});
