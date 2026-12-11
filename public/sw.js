const CACHE_NAME = 'ramein-shell-v3';
const APP_SHELL = ['/', '/manifest.webmanifest', '/ramein.svg'];

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(APP_SHELL)));
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(
      keys.filter((key) => key.startsWith('ramein-shell-') && key !== CACHE_NAME)
        .map((key) => caches.delete(key)),
    )),
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== self.location.origin) return;
  // Never cache API responses or authenticated/private application data.
  if (url.pathname.startsWith('/api/')) return;

  // Always prefer the current production shell and hashed assets. Fall back
  // to the cached copy only when the network is unavailable.
  event.respondWith(fetch(request).then((response) => {
    if (response.ok && response.type === 'basic') {
      const copy = response.clone();
      const cacheKey = request.mode === 'navigate' ? '/' : request;
      void caches.open(CACHE_NAME).then((cache) => cache.put(cacheKey, copy));
    }
    return response;
  }).catch(async () => {
    const cacheKey = request.mode === 'navigate' ? '/' : request;
    return (await caches.match(cacheKey)) || Response.error();
  }));
});
