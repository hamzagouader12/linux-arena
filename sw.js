/* Linux Arena — Service Worker
 * Offline shell + font caching.
 * - Navigations: network-first (always fresh app shell when online)
 * - Same-origin static assets: stale-while-revalidate
 * - Google Fonts: cache-first
 * - Firebase/Firestore/Storage API traffic: never intercepted
 */
const CACHE = 'linux-arena-v3';
const CORE_ASSETS = ['/', '/index.html', '/manifest.webmanifest', '/icon.svg'];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE)
      .then((cache) => cache.addAll(CORE_ASSETS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

async function networkFirstNavigation(request) {
  const cache = await caches.open(CACHE);
  try {
    const fresh = await fetch(request);
    cache.put('/index.html', fresh.clone()).catch(() => {});
    return fresh;
  } catch (err) {
    return (await cache.match('/index.html')) || (await cache.match('/')) || Response.error();
  }
}

async function staleWhileRevalidate(request) {
  const cache = await caches.open(CACHE);
  const cached = await cache.match(request);
  const network = fetch(request)
    .then((response) => {
      if (response && response.status === 200) cache.put(request, response.clone()).catch(() => {});
      return response;
    })
    .catch(() => cached);
  return cached || network;
}

async function cacheFirst(request) {
  const cache = await caches.open(CACHE);
  const cached = await cache.match(request);
  if (cached) return cached;
  const response = await fetch(request);
  if (response && (response.status === 200 || response.type === 'opaque')) {
    cache.put(request, response.clone()).catch(() => {});
  }
  return response;
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  let url;
  try {
    url = new URL(request.url);
  } catch (_) {
    return;
  }

  // Never touch Firebase backend traffic (Firestore, Auth, Storage, SDK modules)
  if (/googleapis\.com|gstatic\.com\/firebasejs|firebaseio\.com|firebasestorage\.app/.test(url.hostname)) {
    return;
  }

  if (url.origin === self.location.origin) {
    if (request.mode === 'navigate' || url.pathname === '/' || url.pathname === '/index.html') {
      event.respondWith(networkFirstNavigation(request));
      return;
    }
    event.respondWith(staleWhileRevalidate(request));
    return;
  }

  if (/fonts\.(googleapis|gstatic)\.com/.test(url.hostname)) {
    event.respondWith(cacheFirst(request));
  }
});
