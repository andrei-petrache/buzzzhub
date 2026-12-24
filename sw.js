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
