/* Daily Alpha: service worker. Guarda a página principal para abrir mais depressa e sem rede,
   e mostra as notificações dos alertas de preço. Nunca guarda pedidos à /api. */
const CACHE = 'da-v1';
const CORE = ['/', '/site.webmanifest', '/icon-192.png', '/icon-512.png', '/apple-touch-icon.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(CORE)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const req = e.request, url = new URL(req.url);
  if (req.method !== 'GET' || url.origin !== location.origin || url.pathname.startsWith('/api/')) return;
  if (req.mode === 'navigate') {
    // rede primeiro; sem rede, a última versão guardada
    e.respondWith(fetch(req).then(r => {
      if (r.ok && url.pathname === '/') { const c = r.clone(); caches.open(CACHE).then(x => x.put('/', c)); }
      return r;
    }).catch(() => caches.match(req).then(r => r || caches.match('/'))));
    return;
  }
  if (CORE.includes(url.pathname)) e.respondWith(caches.match(req).then(r => r || fetch(req)));
});

self.addEventListener('push', e => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (_) { d = { body: e.data && e.data.text() }; }
  e.waitUntil(self.registration.showNotification(d.title || 'Daily Alpha', {
    body: d.body || '', icon: '/icon-192.png', badge: '/icon-192.png', tag: d.tag || 'da-alerta', data: { url: d.url || '/' }
  }));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const url = (e.notification.data && e.notification.data.url) || '/';
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(cs => {
    for (const c of cs) { if ('focus' in c) { c.navigate(url); return c.focus(); } }
    return self.clients.openWindow(url);
  }));
});
