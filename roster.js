// The list of agents in Studio: groups by what they need from you, a search, an order, pinned and archived agents, and
// one action for several of them at once. The page of an agent (desk.js) shows the same groups beside it.
window.createRoster = ({i, L, button, brand, tag, scope, states, fresh, see, finished, row, field, projects, paint}) => {
  const e = esc, clean = s => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const picked = new Set();
  let q = '', picking = false, from = null, order = store.get('agentOrder') || 'need';
  const here = () => scope().filter(a => !a.away), away = () => scope().filter(a => a.away);
  const match = (a, what) => !what || clean([a.title, projName(a.project), a.profile, a.engine_name || a.engine, a.model, a.branch].filter(Boolean).join(' ')).includes(what);
  const orders = () => ({need: L('Ce așteaptă de la tine','What needs you'), recent: L('Cei mai recenți','Most recent'), name: L('Nume','Name'), tokens: L('Tokeni · 24 h','Tokens · 24h'), context: L('Mărimea contextului','Context size')});

  // [key, title, agents]: who waits for you is always first; an open agent does not count as a new answer
  function groups(list, open){
    const done = new Set(finished(list).filter(fresh).map(a => a.id)), out = {ask: [], pin: [], work: [], new: [], rest: []};
    list.forEach(a => out[a.asks || a.status === 'stuck' ? 'ask' : a.pin ? 'pin' : a.status === 'working' ? 'work' : done.has(a.id) && a.id !== open ? 'new' : 'rest'].push(a));
    ['ask', 'new', 'rest'].forEach(k => out[k].sort((a, b) => a.age - b.age));
    ['pin', 'work'].forEach(k => out[k].sort((a, b) => a.title.localeCompare(b.title)));       // these must not jump around
    const names = {ask: L('Te așteaptă','Need you'), pin: L('Fixați','Pinned'), work: L('Lucrează','Working'), new: L('Răspunsuri noi','New answers'), rest: L('Ceilalți','Others')};
    return Object.keys(out).filter(k => out[k].length).map(k => [k, names[k], out[k]]);
  }
  function shown(filter){                                 // the groups of the page, after the filter and the search
    const list = (filter === 'away' ? away() : here()).filter(a => (['all', 'away'].includes(filter) || a.status === filter) && match(a, clean(q.trim())));
    if (filter === 'away') return [['away', '', list.sort((a, b) => a.age - b.age)]];
    if (order === 'need') return groups(list);
    const by = {recent: (a, b) => a.age - b.age, name: (a, b) => a.title.localeCompare(b.title), tokens: (a, b) => (b.usage?.day?.tok || 0) - (a.usage?.day?.tok || 0), context: (a, b) => (b.usage?.context || 0) - (a.usage?.context || 0)}[order] || (() => 0);
    return [['flat', '', list.sort((a, b) => !!b.pin - !!a.pin || by(a, b))]];
  }
  const line = a => row(a, picking ? {act: 'ro-pick:' + a.id, on: picked.has(a.id)} : null, picking ? '' : `<span class="ro-do">${a.away ? button('ro-back:' + a.id, i('back', 16), '', L('Scoate din arhivă','Take out of the archive'))
    : button((a.pin ? 'ro-unpin:' : 'ro-pin:') + a.id, i('pin', 16), a.pin ? 'on' : '', a.pin ? L('Nu mai fixa','Unpin') : L('Fixează sus','Pin to the top')) + (a.status === 'working' || a.asks ? '' : button('ro-away:' + a.id, i('archive', 16), '', L('Arhivează: dispare din listă până spune ceva nou','Archive: out of the list until it says something new')))}</span>`);

  function draw(node, title, filter){                     // node: the page. The search box is never drawn again while you type
    field(node, `<div id="ro-head"></div><section class="s-card ro"><div class="ro-bar"><label class="d-find">${i('search', 15)}<input id="ro-q" type="search" autocomplete="off" aria-label="${L('Caută un agent','Find an agent')}" placeholder="${L('Nume, proiect, model, cont, ramură…','Name, project, model, account, branch…')}"></label>
      <select id="ro-order" aria-label="${L('Ordine','Order')}">${Object.entries(orders()).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select></div><div id="ro-chips"></div><div id="ro-list"></div></section><div id="ro-act"></div>`);
    const list = here(), gone = away().length, sets = shown(filter), all = sets.flatMap(g => g[2]);
    [...picked].forEach(id => { if (!scope().some(a => a.id === id)) picked.delete(id); });
    field('#ro-head', title);
    field('#ro-chips', `<div class="s-chips">${Object.entries({all: L('Toți','All'), ...states()}).map(([k, v]) => button('filter:' + k, v + ' ' + (k === 'all' ? list.length : list.filter(a => a.status === k).length), filter === k ? 'chosen' : '')).join('')}${gone || filter === 'away' ? button('filter:away', i('archive', 14) + L('Arhivați','Archived') + ' ' + gone, filter === 'away' ? 'chosen' : '') : ''}
      ${button('ro-mode', i('check', 14) + (picking ? L('Gata','Done') : L('Alege mai mulți','Select several')), 'ro-mode' + (picking ? ' chosen' : ''))}</div>`);
    field('#ro-list', (filter === 'away' ? `<p class="s-foot">${L('Arhivarea nu oprește și nu șterge nimic. Un agent revine singur în listă când lucrează, te așteaptă sau spune ceva nou.','Archiving stops and deletes nothing. An agent comes back to the list by itself when it works, needs you or says something new.')}</p>` : '')
      + (all.length ? sets.map(([k, name, a]) => (name ? `<h3 class="ro-h">${name} <span>${a.length}</span>${k === 'new' && !picking ? button('ro-seen', L('Marchează ca văzute','Mark as seen'), 's-link') : ''}</h3>` : '') + `<div class="s-rows">${a.map(line).join('')}</div>`).join('')
        : `<div class="s-empty">${q.trim() ? L('Niciun agent nu se potrivește.','No agent matches.') : L('Niciun agent în această selecție.','No agents in this selection.')}</div>`));
    const n = picked.size, whole = all.length && all.every(a => picked.has(a.id)), mine = scope().filter(a => picked.has(a.id));
    field('#ro-act', picking ? `<div class="ro-act" role="toolbar"><b>${n === 1 ? L('1 ales','1 selected') : L(n + ' aleși', n + ' selected')}</b>${button('ro-all', whole ? L('Niciunul','None') : L('Toți cei din listă','All in the list'), 's-button')}
      ${n ? (mine.some(a => !a.pin && !a.away) ? button('ro-many:pin', i('pin', 15) + L('Fixează','Pin'), 's-button') : '') + (mine.some(a => a.pin) ? button('ro-many:unpin', i('pin', 15) + L('Nu mai fixa','Unpin'), 's-button') : '')
        + (mine.some(a => !a.away) ? button('ro-many:away', i('archive', 15) + L('Arhivează','Archive'), 's-button') : '') + (mine.some(a => a.away) ? button('ro-many:back', i('back', 15) + L('Scoate din arhivă','Unarchive'), 's-button') : '')
        + (mine.some(sleeps) ? button('ro-sleep', i('moon', 15) + L('Culcă…','Sleep…'), 's-button') : '') + button('ro-move', i('folder', 15) + L('Mută în proiect…','Move to project…'), 's-button') : ''}</div>` : '');
    const box = document.querySelector('#ro-q'), pick = document.querySelector('#ro-order');
    if (box.value !== q) box.value = q;
    if (pick.value !== order) pick.value = order;
    box.oninput = () => { q = box.value; paint(); };
    pick.onchange = () => { order = pick.value; store.set('agentOrder', order); paint(); };
  }
  const sleeps = a => a.running && !a.wsl && (a.engine === 'claude' || !a.engine || a.mode === 'background');
  async function mark(ids, what){
    const r = await manage({op: 'agent_mark', ids, mark: what});
    if (r.ok) scope().filter(a => ids.includes(a.id)).forEach(a => { if (what === 'pin' || what === 'unpin'){ a.pin = what === 'pin'; if (a.pin) a.away = false; } });      // seen at once; the rest with the next reading
    toast(r); await load(); paint();
    return r;
  }
  const leave = () => { picking = false; picked.clear(); from = null; };
  async function each(list, one){                         // one after another; what failed is said by name
    const bad = [];
    for (const a of list){ const r = await one(a).catch(() => ({ok: false})); if (!r?.ok) bad.push(a.title + (r?.msg ? ': ' + resultText(r) : '')); }
    load();
    return bad;
  }
  const told = (bad, m, n) => { if (!bad.length){ leave(); paint(); toast({ok: true, msg: 'many_done', p: {n}}); return {ok: true}; } return {ok: false, msg: 'many_failed', p: {n: n - bad.length, list: bad.slice(0, 5).join(' · ')}}; };
  const names = list => `<div class="g-list">${list.map(a => `<div class="ro-name"><b>${e(a.title)}</b><small>${e(projName(a.project))}</small>${tag(a)}</div>`).join('')}</div>`;

  function act(key, arg, ev, filter){
    if (['ro-pin', 'ro-unpin', 'ro-away', 'ro-back'].includes(key)) return mark([arg], key.slice(3));
    if (key === 'ro-seen'){ (groups(here()).find(g => g[0] === 'new')?.[2] || []).filter(a => match(a, clean(q.trim()))).forEach(see); return paint(); }
    if (key === 'ro-mode'){ picking ? leave() : picking = true; return paint(); }
    const all = shown(filter).flatMap(g => g[2]).map(a => a.id);
    if (key === 'ro-all'){ const whole = all.every(id => picked.has(id)); all.forEach(id => whole ? picked.delete(id) : picked.add(id)); return paint(); }
    if (key === 'ro-pick'){
      const on = !picked.has(arg), x = all.indexOf(from), y = all.indexOf(arg);
      (ev?.shiftKey && x >= 0 ? all.slice(Math.min(x, y), Math.max(x, y) + 1) : [arg]).forEach(id => on ? picked.add(id) : picked.delete(id));
      from = arg; return paint();
    }
    const mine = scope().filter(a => picked.has(a.id));
    if (key === 'ro-many') return mark(mine.map(a => a.id), arg).then(r => { if (r.ok){ leave(); paint(); } });
    if (key === 'ro-sleep'){
      const list = mine.filter(sleeps), busy = list.filter(a => a.status === 'working').length;
      return modal(L('Îi culci pe aceștia?','Put these to sleep?'), names(list) + (busy ? `<p class="g-warn">${L(`Lucrează acum: ${busy}. Ce fac în clipa asta se întrerupe.`, `Working now: ${busy}. What they are doing right now is interrupted.`)}</p>` : '')
        + `<p class="note">${L('Conversațiile rămân. Îi trezești cu un mesaj.','The conversations stay. A message wakes them.')}</p>`, async m => told(await each(list, a => post('/api/sleep', {id: a.id})), m, list.length), L('Culcă-i','Sleep'));
    }
    if (key === 'ro-move') return modal(L('Îi muți în alt proiect?','Move them to another project?'), names(mine) + `<label>${L('Proiect','Project')}</label><select id="ro-to">${projects().map(p => `<option value="${e(p)}">${e(projName(p))}</option>`).join('')}</select>
      <p class="note">${L('Se schimbă doar proiectul sub care apar în BuzzzHub. Folderele și conversațiile rămân unde sunt.','Only the project they are shown under changes in BuzzzHub. Folders and conversations stay where they are.')}</p>`, async m => told(await each(mine, a => post('/api/assign', {id: a.id, project: val(m, 'ro-to')})), m, mine.length), L('Mută-i','Move'));
  }
  return {draw, act, groups, here, match: (a, what) => match(a, clean(what.trim())), mark};
};
