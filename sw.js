// Офлайн-кеш. Змініть VERSION після кожного оновлення файлів.
const VERSION = "rozm-v15";
const CORE = ["./", "index.html", "pics.js", "hints.js", "manifest.webmanifest", "icons/icon.svg", "icons/icon-180.png", "icons/icon-192.png", "icons/icon-512.png", "icons/icon-maskable-192.png", "icons/icon-maskable-512.png", "voice/index.json"];
// cache:"reload" — беремо свіжі файли з мережі, а не з HTTP-кешу браузера
self.addEventListener("install", e => {
  // Кешуємо все потрібне для роботи без інтернету й озвучення першого диктора.
  // Вибраного в налаштуваннях диктора застосунок докачує сам (warmVoice).
  const get = (c, f) => fetch(new Request(f, { cache: "reload" })).then(r => r.ok && c.put(f, r)).catch(() => {});
  e.waitUntil(caches.open(VERSION).then(c => Promise.all(CORE.map(f => get(c, f)))
    .then(() => fetch("voice/index.json", { cache: "reload" }).then(r => r.json()).then(v => {
      const sfx = v.rev ? "-" + v.rev : "";
      const files = v.voices.slice(0, 1).flatMap(x => v.phrases.map((_, i) => `voice/${x.id}/${i}${sfx}.mp3`));
      return Promise.all(files.map(f => get(c, f)));
    }).catch(() => {}))));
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
