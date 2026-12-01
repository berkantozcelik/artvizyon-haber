// Artvizyon Haber service worker: her zaman önce ağ, ağ yoksa önbellek (eski haber göstermez).
const CACHE_NAME = "av-v2";

self.addEventListener("install", () => self.skipWaiting());

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET" || new URL(req.url).origin !== self.location.origin) return;
  event.respondWith(
    fetch(req)
      .then((res) => {
        if (res.ok) {
          const kopya = res.clone();
          caches.open(CACHE_NAME).then((c) => c.put(req, kopya));
        }
        return res;
      })
      .catch(() => caches.match(req))
  );
});
