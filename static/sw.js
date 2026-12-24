const CACHE_NAME = 'wx-auth-cache-v1';
const STATIC_FILES = [
  '/auth',
  '/dashboard',
  '/static/manifest.json'
];

// Install: cache static assets
self.addEventListener('install', (event) => {
  self.skipWaiting();
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(STATIC_FILES);
    })
  );
});

// Activate: clean old caches
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames.filter((name) => name !== CACHE_NAME).map((name) => caches.delete(name))
      );
    })
  );
});

// Fetch: network-first for API, cache-first for static
self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);

  // API requests: network only
  if (url.pathname.startsWith('/api/') || url.pathname === '/login' || url.pathname === '/verify_card') {
    event.respondWith(fetch(event.request).catch(() => {
      return new Response(JSON.stringify({ success: false, message: '离线' }), {
        headers: { 'Content-Type': 'application/json' }
      });
    }));
    return;
  }

  // Page/navigation requests: network first, fallback to cache
  if (event.request.mode === 'navigate') {
    event.respondWith(
      fetch(event.request).catch(() => {
        return caches.match('/dashboard');
      })
    );
    return;
  }

  // Everything else: cache first
  event.respondWith(
    caches.match(event.request).then((cached) => {
      return cached || fetch(event.request);
    })
  );
});
