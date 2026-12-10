// Офлайн-кеш. Змініть VERSION після кожного оновлення файлів.
const VERSION = "rozm-v4";
const CORE = ["./", "index.html", "manifest.webmanifest", "icons/icon.svg", "icons/icon-180.png", "icons/icon-192.png", "icons/icon-512.png", "voice/index.json"];
// cache:"reload" — беремо свіжі файли з мережі, а не з HTTP-кешу браузера
self.addEventListener("install", e => {
  e.waitUntil(caches.open(VERSION).then(c => Promise.all(CORE.map(f => fetch(new Request(f, { cache: "reload" })).then(r => r.ok && c.put(f, r)).catch(() => {})))));
  self.skipWaiting();
});
self.addEventListener("activate", e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== VERSION).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
const put = (req, res) => { if (res && res.ok) { const copy = res.clone(); caches.open(VERSION).then(c => c.put(req, copy)); } return res; };
self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET" || new URL(req.url).origin !== location.origin) return;
  const fresh = req.mode === "navigate" || req.url.endsWith("index.json");
  if (fresh) {
    // сторінка і список голосів: спершу мережа, без мережі — кеш
    e.respondWith(fetch(req, { cache: "no-cache" }).then(r => put(req, r)).catch(() => caches.match(req, { ignoreSearch: true }).then(r => r || caches.match("index.html"))));
  } else {
    e.respondWith(caches.match(req, { ignoreSearch: true }).then(r => r || fetch(req).then(res => put(req, res))));
  }
});
