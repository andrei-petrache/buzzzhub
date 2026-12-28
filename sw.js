// Opens BuzzzHub also when the way to the computer is slow or closed: the last page is kept on the phone, only the page
// itself, never your data or conversations. A phone that is no longer paired gets the pairing page, and the copy goes.
self.addEventListener('fetch', ev => {
  const u = new URL(ev.request.url);
  if (ev.request.mode !== 'navigate' || u.origin !== location.origin || u.pathname !== '/') return;
  const fresh = (async () => {
    const r = await fetch('/', {cache:'no-cache', credentials:'same-origin'}), box = await caches.open('page');
    if (r.ok) await (r.headers.get('X-BuzzzHub-Build') ? box.put('/', r.clone()) : box.delete('/'));
    return r;
  })();
  ev.waitUntil(fresh.catch(() => {}));
  ev.respondWith((async () => {
    const kept = await (await caches.open('page')).match('/');
    if (!kept) return fresh;
    return Promise.race([fresh.then(r => r.status < 500 ? r : kept, () => kept), new Promise(ok => setTimeout(ok, 1500, kept))]);
  })());
});
// Shows BuzzzHub's notifications on the phone. The push itself is empty: the text is asked from your computer.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', ev => ev.waitUntil(self.clients.claim()));
self.addEventListener('push', ev => ev.waitUntil((async () => {
  let list = [];
  try{
    const stop = new AbortController(), t = setTimeout(() => stop.abort(), 8000);
    const r = await fetch('/api/push_news', {cache:'no-store', signal:stop.signal});
    clearTimeout(t);
    if (r.ok) list = (await r.json()).news || [];
  }catch{ /* the computer cannot be reached from here: say only that something happened */ }
  if (!list.length) list = [{key:'news', title:'BuzzzHub', sid:'', body:/^ro/.test(navigator.language) ? 'Ai o noutate de la agenți.' : 'Something new from your agents.'}];
  await Promise.all(list.map(n => self.registration.showNotification(n.title, {body:n.body, tag:n.key, renotify:true, icon:'/buzzzhub.png', badge:'/buzzzhub.png', data:{sid:n.sid}})));
})()));
self.addEventListener('notificationclick', ev => {
  ev.notification.close();
  const sid = ev.notification.data?.sid || '';
  ev.waitUntil((async () => {
    const open = (await self.clients.matchAll({type:'window', includeUncontrolled:true}))[0];
    if (open){ try{ await open.focus(); }catch{ /* some browsers refuse */ } return open.postMessage({chat:sid}); }
    return self.clients.openWindow('/' + (sid ? '#chat=' + sid : ''));
  })());
});
