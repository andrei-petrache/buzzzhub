// The page of one agent on a wide screen: the other agents beside it, its conversation in the middle, and in tabs what it
// changed, the files of its folder and its steps. Studio (studio.js) opens and paints it; a narrow screen keeps the chat.
window.createDesk = ({roster, i, L, button, brand, tag, agents, scope, fresh, see, act, finished, tasksOf}) => {
  const e = esc, el = document.createElement('div');
  el.id = 'desk'; el.hidden = true;
  el.innerHTML = `<aside class="d-list" aria-label="${L('Agenți','Agents')}"><div class="d-find">${i('search', 15)}<input type="search" autocomplete="off" aria-label="${L('Caută un agent','Find an agent')}" placeholder="${L('Caută un agent…','Find an agent…')}"></div><div class="d-rows"></div></aside>
    <section class="d-main"><header class="d-head"></header><nav class="d-tabs" role="tablist"></nav><div class="d-body"></div></section>`;
  const $$ = s => el.querySelector(s), body = $$('.d-body');
  const TABS = ['chat', 'changes', 'git', 'files', 'steps'];
  let id = null, tab = 'chat', find = 0, panes = {}, busy = false, lang = LANG;
  const names = () => ({chat: L('Conversație','Conversation'), changes: L('Modificări','Changes'), git: 'Git', files: L('Fișiere','Files'), steps: L('Pași','Steps')});
  const put = (node, html) => {                           // only when it changed; the button you were on keeps the focus
    if (node._html === html) return;
    const at = node.contains(document.activeElement) ? document.activeElement.dataset.act : null, top = node.scrollTop;
    node.innerHTML = node._html = html; node.scrollTop = top;
    if (at) [...node.querySelectorAll('[data-act]')].find(x => x.dataset.act === at)?.focus({preventScroll: true});
  };
  const clean = s => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

  const groups = () => roster.groups(roster.here().filter(a => roster.match(a, $$('.d-find input').value)), id);
  const order = () => groups().flatMap(g => g[2]);
  function paintList(){
    put($$('.d-rows'), groups().map(([k, name, list]) => `<h4>${name} <span>${list.length}</span></h4>` + list.map(a => {
      const m = a.asks || a.status === 'stuck' ? 0 : a.status === 'working' ? 1 : k === 'new' || k === 'pin' && a.id !== id && fresh(a) && finished([a]).length ? 2 : 3;
      return button('agent:' + a.id, `${brand(a)}<span class="s-copy"><b>${e(a.title)}</b><small>${e(projName(a.project))}</small></span><i class="d-mark m${m}"></i>${m === 1 ? '' : `<small class="d-ago">${ago(a.age)}</small>`}`, 'd-row' + (a.id === id ? ' chosen' : ''), a.title);
    }).join('')).join('') || `<p class="d-none">${L('Niciun agent cu numele ăsta.','No agent with that name.')}</p>`);
  }
  function paintHead(a){
    const model = [modelName(a.model), a.effort].filter(Boolean).join(' · '), ctx = a.usage?.context, mine = tasksOf(a.id)[0];
    put($$('.d-head'), `${brand(a)}<div class="d-name"><h1>${e(a.title)}</h1><p><span>${e(projName(a.project))}</span>${model ? `<span>${e(model)}</span>` : ''}${a.profile ? `<span>${e(a.profile)}</span>` : ''}${ctx ? `<span title="${L('Cât recitește la fiecare mesaj','What it reads again with every message')}">${Math.round(ctx / 1000)}k context</span>` : ''}</p></div>${mine && mine.state !== 'review' ? button('task:' + mine.id, i('board', 14) + `<span>${e(mine.title)}</span>`, 'd-task', L('Sarcina lui: ','Its task: ') + mine.title) : ''}
      ${tag(a)}<span class="ro-do">${button((a.pin ? 'ro-unpin:' : 'ro-pin:') + a.id, i('pin', 16), a.pin ? 'on' : '', a.pin ? L('Nu mai fixa','Unpin') : L('Fixează sus','Pin to the top'))}${a.away ? button('ro-back:' + a.id, i('back', 16), 'on', L('Scoate din arhivă','Take out of the archive')) : a.status === 'working' || a.asks ? '' : button('ro-away:' + a.id, i('archive', 16), '', L('Arhivează: dispare din listă până spune ceva nou','Archive: out of the list until it says something new'))}</span><div class="d-do">${mine?.state === 'review' ? button('task-done:' + mine.id, i('check') + L('Sarcină finalizată','Task done'), 's-primary', mine.title) : ''}${DATA.remote || a.wsl ? '' : button('desk-term', i('terminal') + (a.running && a.mode === 'terminal' ? L('Arată fereastra','Show window') : 'Terminal'), 's-button', L('Deschide-l într-o fereastră de terminal','Open it in a terminal window'))}
      ${a.running && !a.wsl && (a.engine === 'claude' || !a.engine || a.mode === 'background') ? button('desk-sleep', i('moon') + L('Culcă','Sleep'), 's-button', L('Oprește-l până îi scrii din nou. Conversația rămâne.','Stop it until you write again. The conversation stays.')) : ''}
      ${button('desk-more', i('sliders') + L('Setări','Settings'), 's-button', L('Model, cont, mutare, consum, detalii','Model, account, move, usage, details'))}</div>`);
    put($$('.d-tabs'), TABS.map((k, n) => `<button role="tab" data-act="desk-tab:${k}" aria-selected="${k === tab}" title="Alt+${n + 1}" class="${k === tab ? 'chosen' : ''}">${i({chat: 'chat', changes: 'diff', git: 'branch', files: 'folder', steps: 'clock'}[k], 15)}${names()[k]}</button>`).join(''));
  }

  function show(){
    let pane = panes[tab];
    if (!pane){
      pane = panes[tab] = document.createElement('div');
      pane.className = 'd-pane d-' + tab; pane.setAttribute('role', 'tabpanel'); pane.setAttribute('aria-label', names()[tab]);
      body.appendChild(pane);
      if (tab === 'chat'){ openChat(id, find, pane); find = 0; }
      else if (tab === 'changes') reviewModal(id, undefined, pane);
      else if (tab === 'git'){ pane.classList.add('git'); gitPane(pane, {sid: id}); }
      else if (tab === 'steps') timelineModal(id, pane);
      else filesPane(pane, id);
    }
    Object.entries(panes).forEach(([k, p]) => p.hidden = k !== tab);
    if (tab === 'chat') chatShown?.();
  }

  // 📁 the folders where it works: a list you can filter, one file at a time, and a line you can bring into the message
  async function filesPane(pane, sid){
    pane.innerHTML = `<div class="f-side"><div class="f-top"></div><div class="d-find">${i('search', 15)}<input type="search" autocomplete="off" aria-label="${L('Caută un fișier','Find a file')}" placeholder="${L('Caută un fișier…','Find a file…')}"></div><div class="f-tree"><p class="d-none">${L('Se citește…','Reading…')}</p></div></div><div class="f-view"><p class="d-none">${L('Alege un fișier din listă.','Choose a file from the list.')}</p></div>`;
    const top = pane.querySelector('.f-top'), tree = pane.querySelector('.f-tree'), view = pane.querySelector('.f-view'), box = pane.querySelector('input');
    const ask = q => fetch('/api/files?' + new URLSearchParams({sid, ...q}), {cache: 'no-store'}).then(r => r.json()).catch(() => ({ok: false}));
    const say = (node, text) => { node.innerHTML = `<p class="d-none">${text}</p>`; };
    const got = await ask({});
    if (!pane.isConnected) return;
    if (!got.ok || !got.roots.length) return say(tree, got.ok ? L('Agentul nu are un folder de proiect: a pornit din folderul tău de acasă sau folderul lui nu mai există.','This agent has no project folder: it began in your home folder, or its folder is no longer there.') : L('Fișierele nu pot fi citite acum.','The files cannot be read right now.'));
    let root = got.roots[0].folder, list = [], cut = false, at = '';
    const open = new Set();
    const drawTree = () => {
      const q = clean(box.value.trim()), y = tree.scrollTop;
      if (q){
        const hits = list.filter(f => q.split(/\s+/).every(w => clean(f).includes(w))).sort((a, b) => clean(b.split('/').pop()).includes(q) - clean(a.split('/').pop()).includes(q) || a.length - b.length);
        tree.innerHTML = hits.slice(0, 200).map(f => `<button data-f="${e(f)}" class="f-hit ${f === at ? 'chosen' : ''}"><b>${e(f.split('/').pop())}</b><small>${e(f.split('/').slice(0, -1).join('/'))}</small></button>`).join('') + (hits.length > 200 ? `<p class="d-none">+${hits.length - 200}</p>` : '') || `<p class="d-none">${L('Niciun fișier.','No file.')}</p>`;
      } else {
        const branch = {};
        list.forEach(f => { let n = branch; const parts = f.split('/'); parts.slice(0, -1).forEach(p => n = (n['/' + p] ||= {})); n[parts.at(-1)] = f; });
        const draw = (n, path, deep) => Object.entries(n).sort(([a], [b]) => (b[0] === '/') - (a[0] === '/') || a.localeCompare(b)).map(([k, v]) => {
          if (typeof v === 'string') return `<button data-f="${e(v)}" style="--n:${deep}" class="${v === at ? 'chosen' : ''}">${i('file', 14)}<span>${e(k)}</span></button>`;
          const here = path + k, on = open.has(here);
          return `<button data-d="${e(here)}" style="--n:${deep}" aria-expanded="${on}" class="f-dir">${i('right', 12)}<span>${e(k.slice(1))}</span></button>` + (on ? draw(v, here, deep + 1) : '');
        }).join('');
        tree.innerHTML = draw(branch, '', 0) + (cut ? `<p class="d-none">${L('Proiect mare: se văd primele 8.000 de fișiere.','A large project: the first 8,000 files are shown.')}</p>` : '') || `<p class="d-none">${L('Folderul e gol.','The folder is empty.')}</p>`;
      }
      tree.scrollTop = y;
    };
    const read = async () => {
      say(tree, L('Se citește…','Reading…'));
      const r = await ask({folder: root});
      if (!pane.isConnected) return;
      if (!r.ok) return say(tree, L('Folderul nu poate fi citit acum.','The folder cannot be read right now.'));
      list = r.files; cut = r.cut; drawTree();
    };
    const drawTop = () => {
      top.innerHTML = got.roots.length > 1 ? `<select aria-label="${L('Folderul','Folder')}">${got.roots.map(r => `<option value="${e(r.folder)}" ${r.folder === root ? 'selected' : ''}>${e(r.name)}${r.branch ? ' · ' + e(r.branch) : ''}</option>`).join('')}</select>`
        : `<b title="${e(root)}">${e(got.roots[0].name)}</b>${got.roots[0].branch ? `<small>${e(got.roots[0].branch)}</small>` : ''}`;
      const s = top.querySelector('select');
      if (s) s.onchange = () => { root = s.value; at = ''; open.clear(); say(view, L('Alege un fișier din listă.','Choose a file from the list.')); read(); };
    };
    const load1 = async f => {
      at = f; drawTree();
      say(view, L('Se citește…','Reading…'));
      const from = root, x = await ask({folder: root, file: f});
      if (!pane.isConnected || at !== f || root !== from) return;
      const url = '/api/picture?' + new URLSearchParams({sid, folder: root, file: f});
      const why = !x.ok ? L('Fișierul nu poate fi citit acum.','This file cannot be read right now.') : x.hidden ? L('Conținutul e ascuns: după nume, fișierul poate conține parole sau chei.','The content is hidden: by its name, the file may hold passwords or keys.')
        : x.binary ? L('Fișier care nu e text.','Not a text file.') : '';
      view.innerHTML = `<header><b>${e(f)}</b>${x.text !== undefined && !why ? `<button class="s-button" data-copy>${i('copy', 14)}${L('Copiază','Copy')}</button>` : ''}<button class="s-button" data-ref>${i('chat', 14)}${L('Pune în mesaj','Add to message')}</button></header>`
        + (why ? `<p class="d-none">${why}</p>` : x.picture ? `<div class="f-pic"><img src="${e(url)}" alt="${e(f)}"></div>`
          : `<div class="f-code"><pre class="f-num" aria-hidden="true">${x.text.split('\n').map((_, n) => `<i data-n="${n + 1}">${n + 1}</i>`).join('')}</pre><pre class="k-code"><code>${paintCode(x.text, f)}\n</code></pre></div>${x.cut ? `<p class="d-none">${L('Fișier mare: se vede doar începutul.','A large file: only its beginning is shown.')}</p>` : ''}`);
      const refer = n => { mention(f + (n ? ':' + n : '')); };
      view.querySelector('[data-ref]').onclick = () => refer(0);
      const c = view.querySelector('[data-copy]'), num = view.querySelector('.f-num');
      if (c) c.onclick = () => copyText(x.text);
      if (num){ num.title = L('Apasă pe un număr ca să pui linia în mesaj','Click a number to add that line to the message'); num.onclick = ev => { if (ev.target.dataset.n) refer(ev.target.dataset.n); }; }
    };
    tree.onclick = ev => {
      const b = ev.target.closest('button');
      if (!b) return;
      if (b.dataset.f) return load1(b.dataset.f);
      open.has(b.dataset.d) ? open.delete(b.dataset.d) : open.add(b.dataset.d); drawTree();
    };
    let wait;
    box.oninput = () => { clearTimeout(wait); wait = setTimeout(drawTree, 90); };
    box.onkeydown = ev => { if (ev.key === 'Enter') tree.querySelector('[data-f]')?.click(); };
    drawTop(); read();
  }
  function mention(what){                                 // a file or a line, brought into the message you are writing
    const box = panes.chat?.querySelector('.c-box textarea');
    if (box){ box.value = (box.value ? box.value.replace(/\s*$/, ' ') : '') + '`' + what + '` '; box.oninput(); }
    else DRAFT[id] = (DRAFT[id] ? DRAFT[id].replace(/\s*$/, ' ') : '') + '`' + what + '` ';
    go('chat'); panes.chat.querySelector('.c-box textarea')?.focus();
  }

  function go(k){
    if (!TABS.includes(k)) return;
    if (k === tab && k !== 'chat' && panes[k]){ panes[k].remove(); delete panes[k]; }       // pressed again: read again
    tab = k; const a = agents().find(x => x.id === id);
    if (a) paintHead(a);
    show();
  }
  async function doing(path, data){
    if (busy) return;
    busy = true;
    try { toast(await post(path, data)); } finally { busy = false; }
    load();
  }
  $$('.d-find input').oninput = paintList;
  $$('.d-find input').onkeydown = ev => { if (ev.key === 'Enter'){ const a = order()[0]; if (a) act('agent:' + a.id); } if (ev.key === 'Escape'){ ev.target.value = ''; paintList(); } };

  return {
    el, order, tabs: TABS, get id(){ return id; }, get tab(){ return tab; },
    open(next, more = {}){
      el.hidden = false;                                  // sizes can be measured only when it is shown
      if (more.at) find = more.at;
      if (next !== id || more.at){
        this.clear();
        if (next !== id) tab = 'chat';
        id = next;
      }
      if (more.tab || more.at) tab = more.tab || 'chat';
      this.paint(); show();
      el.querySelector('.d-row.chosen')?.scrollIntoView({block: 'nearest'});
    },
    paint(){
      const a = agents().find(x => x.id === id);
      if (!a) return false;
      if (!document.hidden && tab === 'chat' && fresh(a)) see(a);     // you are looking at it: nothing here is new
      if (lang !== LANG){                                 // the other language: everything is written again
        lang = LANG; this.clear(); show();
        const f = $$('.d-find input'); f.placeholder = L('Caută un agent…','Find an agent…'); f.setAttribute('aria-label', L('Caută un agent','Find an agent'));
      }
      paintList(); paintHead(a);
      return true;
    },
    close(){ this.clear(); id = null; },
    clear(){ closeChat(); Object.values(panes).forEach(p => p.remove()); panes = {}; },
    go,
    move(by){ const all = order(), k = all.findIndex(a => a.id === id), a = all[(k + by + all.length) % all.length]; if (a) act('agent:' + a.id); },
    act(key, arg){
      const a = agents().find(x => x.id === id);
      if (!a) return;
      if (key === 'desk-tab') return go(arg);
      if (key === 'desk-more'){ SEL = id; LASTRES = null; pushLayer(); renderPanel(); return; }
      if (key === 'desk-term') return doing('/api/open', {id, text: ''});
      if (key === 'desk-sleep'){
        if (a.status === 'working' && !confirm(t('sleep_confirm', {t: a.title, where: t(a.mode === 'background' ? 'sleep_bg' : 'sleep_term'), warn: t('sleep_warn')}))) return;
        return doing('/api/sleep', {id});
      }
    },
  };
};
