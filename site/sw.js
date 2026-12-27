// The newest page from the web; after 2 seconds or without internet the saved copy. The news list itself is kept by the page.
const C = "qa-live-2";
self.addEventListener("install", e => { self.skipWaiting(); e.waitUntil(caches.open(C).then(c => c.addAll(["./", "manifest.webmanifest", "icon-192.png"].map(u => new Request(u, { cache: "reload" }))))); });
self.addEventListener("activate", e => e.waitUntil((async () => {
  const old = (await caches.keys()).filter(k => k.startsWith("qa-live-") && k !== C);
  await Promise.all(old.map(k => caches.delete(k)));
  await clients.claim();
  if (old.length) for (const w of await clients.matchAll({ type: "window" })) w.navigate(w.url).catch(() => {}); // an older page is open: show the new one
})()));
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || u.pathname.endsWith("/live.json")) return;
  e.respondWith(caches.open(C).then(async c => {
    const old = await c.match(e.request, { ignoreSearch: true });
    const net = fetch(e.request.url, { cache: "no-cache" }).then(r => { if (r.ok) c.put(e.request, r.clone()); return r; });
    if (!old) return net;
    e.waitUntil(net.catch(() => {}));
    return Promise.race([net.then(r => r.ok ? r : old, () => old), new Promise(r => setTimeout(() => r(old), 2000))]);
  }));
});
