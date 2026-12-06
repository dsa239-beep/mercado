// Cache offline do app: o shell (index, manifesto, ícone) fica disponível sem internet.
// Os preços (data/precos.json) sempre vêm da rede; sem rede, usa a última cópia.
const CACHE = 'mercado-app-v1';
const SHELL = ['./', './index.html', './manifest.webmanifest', './icone.svg'];
self.addEventListener('install', e => e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL))));
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k))))));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  const url = new URL(e.request.url);
  if (url.pathname.includes('/data/')) {
    e.respondWith(fetch(e.request, { cache: 'no-store' }).catch(() => caches.match(e.request)));
    return;
  }
  e.respondWith(caches.match(e.request).then(r => r || fetch(e.request)));
});
