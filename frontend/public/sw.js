const CACHE_NAME = "blackbox-shell-v2";
const SHELL_URLS = ["/", "/offline"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_URLS))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((key) => key !== CACHE_NAME)
          .map((key) => caches.delete(key))
      )
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const { request } = event;

  // Skip non-GET and API requests
  if (request.method !== "GET" || request.url.includes("/api/")) {
    return;
  }

  // Network-first for navigation, cache-first for static assets
  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request).catch(() => caches.match("/") || caches.match("/offline"))
    );
  } else if (
    request.destination === "style" ||
    request.destination === "script" ||
    request.destination === "font"
  ) {
    const networkFetch = fetch(request).then((response) => {
      if (!response.ok) return response;
      const clone = response.clone();
      caches.open(CACHE_NAME).then((cache) => cache.put(request, clone));
      return response;
    });

    event.respondWith(
      caches.match(request).then(
        (cached) => {
          event.waitUntil(networkFetch.catch(() => undefined));
          return cached || networkFetch;
        }
      )
    );
  }
});
