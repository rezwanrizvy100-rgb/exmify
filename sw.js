// Makes EXMIFY installable and shows a friendly page when there is no internet.
// Exam data is never cached: papers, answers and timers always come from the server.
const CACHE = 'exmify-offline-v1';

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.add('/offline.html')).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener('fetch', (event) => {
  if (event.request.mode !== 'navigate') return;
  event.respondWith(fetch(event.request).catch(() => caches.match('/offline.html')));
});

// Recall notifications, also when EXMIFY is closed.
self.addEventListener('push', (event) => {
  const data = event.data ? event.data.json() : {};
  event.waitUntil(self.registration.showNotification(data.title || 'EXMIFY', {
    body: data.body, icon: '/assets/app/icon-192.png', tag: 'exmify-recall', data: { url: data.url || '/study.html' },
  }));
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  event.waitUntil(self.clients.openWindow(event.notification.data?.url || '/study.html'));
});
