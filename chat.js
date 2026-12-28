// 💬 The conversation of one agent: what you said, what it said and did, live, and the answers it waits for.
// Read from the agent's own transcript; looking at it uses no tokens.
(() => {
  let C = null;                                          // the open chat: {id, sig, items, asks, sent, more, el, timer}
  // the last conversations, kept in this page only: going back to one shows it at once, then only what is new is asked
  const KEPT = new Map(), KEEP = 12;
  function keepChat(me){
    KEPT.delete(me.id);
    if (me.more) return;                                 // the long version is asked again
    KEPT.set(me.id, {sig: me.sig, items: me.items, cut: me.cut, loaded: true});
    if (KEPT.size > KEEP) KEPT.delete(KEPT.keys().next().value);
  }
  const smallPic = url => DATA?.remote ? url + '&small=1' : url;      // the phone gets small pictures; a tap opens the original
  const agent = id => (DATA?.projects || []).flatMap(p => p.agents).find(a => a.id === id);
  const ICON = {read:'📖', edit:'✏️', test:'🧪', git:'🌿', cmd:'💻', sub:'🐝', out:'📨', tool:'🔧', ask:'✋'};
  const day = t => new Date(t * 1000).toLocaleDateString(LANG === 'ro' ? 'ro-RO' : 'en-GB', {weekday:'long', day:'numeric', month:'long'});
  const clock = t => hhmm(t * 1000);

  const plain = s => s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&amp;/g, '&');       // esc() undone: paintCode escapes again
  // A small part of Markdown. Everything is escaped first, so a message can never become a page.
  function md(src){
    const codes = [], keepCode = html => `\u0001${codes.push(html) - 1}\u0002`;
    const s = esc(String(src).replace(/[\u0001\u0002]/g, ''))
      .replace(/^[ \t]*```[ \t]*([\w+#.-]*)[^\n]*\n([\s\S]*?)(?:^[ \t]*```[ \t]*$|$(?![\s\S]))/gm, (_, lang, c) => '\n' + keepCode(`<pre class="k-box"><code>${paintCode(plain(c.replace(/\n$/, '')), lang)}</code><button class="k-copy">${rt('Copiază','Copy')}</button></pre>`) + '\n')
      .replace(/`([^`\n]+)`/g, (_, c) => keepCode(`<code>${c}</code>`));
    const inline = x => x
      .replace(/\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)/g, (_, label, url) => keepCode(`<a href="${url}" target="_blank" rel="noopener noreferrer">${label}</a>`))
      .replace(/https?:\/\/[^\s<\u0001]+[^\s<\u0001.,;:!?)*]/g, url => keepCode(`<a href="${url}" target="_blank" rel="noopener noreferrer">${url}</a>`))
      .replace(/\*\*([^\n]+?)\*\*/g, '<b>$1</b>').replace(/(^|[\s(])\*([^\s*][^*\n]*)\*(?=$|[\s).,;:!?])/g, '$1<i>$2</i>');
    const out = [], lines = s.split('\n');
    let para = [];
    const flush = () => { if (para.length) out.push(`<p>${para.map(inline).join('<br>')}</p>`); para = []; };
    for (let i = 0; i < lines.length; i++){
      const l = lines[i], h = l.match(/^#{1,6}\s+(.*)/), li = l.match(/^(\s*)([-*•]|\d+[.)])\s+(.*)/);
      if (!l.trim()) flush();
      else if (/^\u0001\d+\u0002$/.test(l.trim()) && codes[+l.trim().slice(1, -1)].startsWith('<pre')){ flush(); out.push(l.trim()); }
      else if (h){ flush(); out.push(`<h5>${inline(h[1])}</h5>`); }
      else if (/^\s*([-*_])\1{2,}\s*$/.test(l)){ flush(); out.push('<hr>'); }
      else if (li){ flush(); out.push(`<div class="li" style="margin-left:${Math.min(li[1].length, 8) * 7}px"><span>${/\d/.test(li[2]) ? li[2] : '•'}</span><div>${inline(li[3])}</div></div>`); }
      else if (/^\s*\|.*\|\s*$/.test(l) && /^\s*\|[\s:|-]+\|\s*$/.test(lines[i + 1] || '')){
        flush();
        const cells = r => r.trim().slice(1, -1).split('|').map(c => inline(c.trim()));
        const head = cells(l), rows = [];
        for (i += 2; i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i]); i++) rows.push(cells(lines[i]));
        i--;
        out.push(`<div class="tbl"><table><tr>${head.map(c => `<th>${c}</th>`).join('')}</tr>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join('')}</tr>`).join('')}</table></div>`);
      }
      else para.push(l.replace(/^&gt;\s?/, ''));
    }
    flush();
    let html = out.join('');
    for (let n = 0; n < 3 && html.includes('\u0001'); n++) html = html.replace(/\u0001(\d+)\u0002/g, (_, k) => codes[k]);
    return html;
  }

  function stepsHtml(it, last){
    const n = it.steps.reduce((s, x) => s + (x.n || 1), 0), bad = it.steps.filter(x => x.ok === false && !x.refused).length, end = it.steps[it.steps.length - 1];
    const of = k => it.steps.filter(x => x.kind === k).reduce((s, x) => s + (x.n || 1), 0);
    const parts = Object.keys(ICON).filter(of).map(k => `${ICON[k]} ${of(k)}`).join('  ');
    const live = last && agent(C.id)?.status === 'working';
    return `<details class="c-steps" data-k="${it.t}"><summary><span class="c-ic">${live ? '<i class="c-spin"></i>' : bad ? '⚠️' : '✓'}</span>
      <span class="c-what">${live ? `${ICON[end.kind] || '🔧'} ${esc(end.text)}` : `${n} ${n === 1 ? rt('pas','step') : LANG === 'ro' && (n % 100 > 19 || n % 100 === 0) ? 'de pași' : rt('pași','steps')}`}</span><small>${parts}</small></summary>
      ${it.steps.map(x => `<div class="c-step ${x.ok === false ? 'bad' : ''}"><span>${ICON[x.kind] || '🔧'}</span><div><b>${esc(x.text)}</b>${x.n > 1 ? ` <small>×${x.n}</small>` : ''}
        ${x.detail && x.detail !== x.text ? `<code>${esc(x.detail)}</code>` : ''}${x.refused ? `<em>${rt('Ai refuzat','You said no')}</em>` : x.error ? `<em>${esc(x.error)}</em>` : ''}</div>
        <small>${clock(x.t)}</small></div>`).join('')}</details>`;
  }

  function itemHtml(it, last){
    const tm = `<small class="c-tm">${clock(it.t)}</small>`;
    if (it.k === 'me') { const m = split(it.text); return `<div class="c-me" data-t="${it.t}">${filesHtml(m.files)}${esc(m.text)}${tm}</div>`; }
    if (it.k === 'agent') return `<div class="c-ai" data-t="${it.t}">${md(it.text)}${tm}</div>`;
    if (it.k === 'other') return `<details class="c-other" data-k="${it.t}" data-t="${it.t}"><summary>📨 <b>${esc(it.who)}</b> ${esc(it.text.replace(/\s+/g, ' ').slice(0, 120))}</summary><div>${md(it.text)}</div></details>`;
    if (it.k === 'steps') return stepsHtml(it, last);
    if (it.k === 'files') return sentHtml(it);
    if (it.k === 'compact') return `<div class="c-line">${rt('Conversația a fost rezumată aici','The conversation was summarised here')}</div>`;
    if (it.k === 'ask') return `<div class="c-asked">🙋 ${it.questions.map(q => { const v = (it.answers || {})[q];
      return `<div><span>${esc(q)}</span><b>${v ? '✅ ' + esc(v) : it.refused ? '⛔ ' + rt('Refuzat','Refused') : it.answers ? '—' : '…'}</b></div>`; }).join('')}</div>`;
    return '';
  }

  // the files of a message: only their names are shown, the agent gets the paths
  const FILES = {};                                      // chosen, not sent yet, per agent: [{name, ref, url, err}]
  const PIC = /\.(png|jpe?g|gif|webp)$/i;
  function split(text){
    const m = String(text).match(/(?:^|\n)\[[^\]\n]+\]\n((?:- [^\n]*[\\/]attachments[\\/][^\n]+\n?)+)\s*$/);
    if (!m) return {text, files:[]};
    return {text: text.slice(0, m.index).trim(), files: m[1].trim().split('\n').map(l => l.trim().split(/[\\/]/).slice(-2).join('/'))};
  }
  const filesHtml = refs => refs.length ? `<div class="c-files">${refs.map(r => { const url = '/api/attachment?f=' + encodeURIComponent(r), name = r.split('/')[1].slice(13);
    return `<a href="${esc(url)}" ${PIC.test(name) ? `data-pic="${esc(name)}" ` : ''}target="_blank" rel="noopener">${PIC.test(name) ? `<img loading="lazy" src="${esc(smallPic(url))}" alt="${esc(name)}">` : `📄 ${esc(name)}`}</a>`; }).join('')}</div>` : '';

  // 🖼️ what the agent sent you: pictures in the conversation, other files to save
  const size = n => n >= 1048576 ? (n / 1048576).toFixed(1).replace('.', LANG === 'ro' ? ',' : '.') + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB';
  function sentHtml(it){
    const raw = (f, n) => `/api/sent?sid=${encodeURIComponent(C.id)}&id=${encodeURIComponent(it.id)}&n=${n}&v=${f.v}`, url = (f, n) => esc(raw(f, n));
    const all = it.files.map((f, n) => ({f, n})), pics = all.filter(x => !x.f.gone && PIC.test(x.f.name)), rest = all.filter(x => !pics.includes(x));
    return `<div class="c-sent" data-t="${it.t}">${pics.length ? `<div class="c-pics${pics.length === 1 ? ' one' : ''}">${pics.map(({f, n}) =>
        `<a href="${url(f, n)}" data-pic="${esc(f.name)}" target="_blank" rel="noopener"><img loading="lazy" src="${esc(smallPic(raw(f, n)))}" alt="${esc(f.name)}"></a>`).join('')}</div>` : ''}
      ${rest.map(({f, n}) => f.gone ? `<div class="c-file">📄 <span>${esc(f.name)}</span><small>${rt('nu mai e pe calculator','no longer on the computer')}</small></div>`
        : `<a class="c-file" href="${url(f, n)}" download="${esc(f.name)}">📄 <span>${esc(f.name)}</span><small>${size(f.size)} ⬇</small></a>`).join('')}
      ${it.text ? md(it.text) : ''}<small class="c-tm">${clock(it.t)}</small></div>`;
  }
  // a picture on the whole screen; Back, Escape or ✕ returns to the conversation
  function view(links, n){
    document.querySelectorAll('.modal-bg').forEach(x => x.remove());
    pushLayer();
    const m = document.createElement('div');
    m.className = 'modal-bg c-view';
    m.setAttribute('role', 'dialog'); m.setAttribute('aria-label', rt('Poză','Picture'));
    m.innerHTML = `<header><span></span><a class="ibtn" download aria-label="${rt('Salvează','Save')}" title="${rt('Salvează','Save')}">⬇</a><button class="ibtn" data-x aria-label="${rt('Închide','Close')}">✕</button></header>
      <div class="c-stage"><img alt=""></div>${links.length > 1 ? `<button class="c-go" data-go="-1" aria-label="${rt('Poza dinainte','Previous picture')}">‹</button><button class="c-go" data-go="1" aria-label="${rt('Poza următoare','Next picture')}">›</button>` : ''}`;
    document.body.appendChild(m);
    const img = m.querySelector('img'), stage = m.querySelector('.c-stage'), save = m.querySelector('a');
    const show = k => { n = (k + links.length) % links.length; m.classList.remove('big'); img.src = save.href = links[n].url; img.alt = save.download = links[n].name;
      m.querySelector('span').textContent = (links.length > 1 ? `${n + 1}/${links.length} · ` : '') + links[n].name; };
    const close = () => { m.remove(); document.removeEventListener('keydown', key, true); dropLayer(); };
    const key = e => { if (!m.isConnected) return document.removeEventListener('keydown', key, true);
      if (e.key === 'Escape'){ e.stopImmediatePropagation(); close(); } else if (links.length > 1 && /^Arrow(Left|Right)$/.test(e.key)) show(n + (e.key === 'ArrowLeft' ? -1 : 1)); };
    document.addEventListener('keydown', key, true);
    m.querySelector('[data-x]').onclick = close;
    m.querySelectorAll('[data-go]').forEach(b => b.onclick = () => show(n + +b.dataset.go));
    img.onclick = e => { const r = img.getBoundingClientRect(), x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;      // closer, around the place you touched
      if (m.classList.toggle('big')){ stage.scrollLeft = x * stage.scrollWidth - stage.clientWidth / 2; stage.scrollTop = y * stage.scrollHeight - stage.clientHeight / 2; } };
    stage.onclick = e => { if (e.target === stage) close(); };
    let x0 = null;
    stage.ontouchstart = e => { x0 = e.touches.length === 1 && !m.classList.contains('big') ? e.touches[0].clientX : null; };
    stage.ontouchend = e => { const d = x0 === null ? 0 : e.changedTouches[0].clientX - x0; x0 = null; if (links.length > 1 && Math.abs(d) > 50) show(n + (d < 0 ? 1 : -1)); };
    show(n);
    m.querySelector('[data-x]').focus();
  }

  async function smaller(file){                          // a phone's photo: big enough to read, without the place it was taken
    if (!/^image\/(jpeg|png|webp|heic|heif)$/.test(file.type)) return file;
    let url;
    try{
      const img = new Image();
      img.src = url = URL.createObjectURL(file);
      await img.decode();
      const k = Math.min(1, 2000 / Math.max(img.naturalWidth, img.naturalHeight));
      if (file.type === 'image/png' && k === 1 && file.size < 3e6) return file;
      const c = document.createElement('canvas');
      c.width = Math.round(img.naturalWidth * k); c.height = Math.round(img.naturalHeight * k);
      const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(img, 0, 0, c.width, c.height);
      const b = await new Promise(r => c.toBlob(r, 'image/jpeg', .88));
      return b ? new File([b], file.name.replace(/\.\w+$/, '') + '.jpg', {type:'image/jpeg'}) : file;
    }catch{ return file; }
    finally{ if (url) URL.revokeObjectURL(url); }
  }
  async function attach(list){
    const id = C.id, mine = FILES[id] = FILES[id] || [];
    for (const raw of [...list]){
      if (mine.length >= 10){ toast({ok:false, info:rt('Cel mult 10 fișiere la un mesaj.','10 files per message at most.')}); break; }
      const f = {name: raw.name || 'file'};
      mine.push(f); paintFiles();
      (async () => {
        try{
          const file = await smaller(raw);
          if (file.size > 20 * 1024 * 1024) f.err = rt('peste 20 MB','over 20 MB');
          else if (!file.size) f.err = rt('fișier gol','empty file');
          else {
            if (/^image\//.test(file.type)) f.url = URL.createObjectURL(file);
            const r = await fetch(`/api/upload?sid=${encodeURIComponent(id)}&name=${encodeURIComponent(file.name || 'file')}`,
              {method:'POST', headers:{'Content-Type':'application/octet-stream'}, body:file});
            const d = r.ok ? await r.json() : {};
            if (d.ok) f.ref = d.ref; else f.err = r.status === 404 ? rt('repornește BuzzzHub','restart BuzzzHub') : d.msg ? resultText(d) : rt('nu s-a încărcat','not uploaded');
          }
        }catch{ f.err = rt('nu s-a încărcat','not uploaded'); }
        if (C?.id === id) paintFiles();
      })();
    }
  }
  function paintFiles(){
    const mine = FILES[C.id] || [], tray = C.el.querySelector('.c-tray');
    tray.innerHTML = mine.map((f, n) => `<div class="${f.err ? 'bad' : ''}">${f.url ? `<img src="${f.url}" alt="">` : '📄'}<span>${esc(f.name)}${f.err ? `<em>${esc(f.err)}</em>` : ''}</span>${f.ref || f.err ? '' : '<i class="c-spin"></i>'}
      <button data-n="${n}" aria-label="${rt('Scoate','Remove')} ${esc(f.name)}">✕</button></div>`).join('');
    tray.querySelectorAll('button').forEach(b => b.onclick = () => { mine.splice(+b.dataset.n, 1); paintFiles(); });
  }

  const norm = s => String(s).replace(/\s+/g, ' ').trim();
  function paintList(){
    const list = C.el.querySelector('.c-list'), open = new Set([...list.querySelectorAll('details[open]')].map(d => d.dataset.k));
    const end = list.scrollHeight - list.scrollTop - list.clientHeight < 90, first = !C.painted;
    const fromEnd = list.scrollHeight - list.scrollTop;
    // a message of yours stays "sending" or "sent" until the agent has really read it
    const seen = C.items.filter(i => i.k === 'me');
    C.sent = C.sent.filter(s => { const k = seen.findIndex(i => i.t > s.t - 5 && !i.used && (s.text.length >= 6000 && split(i.text).files.some(f => f.endsWith('-message.txt'))       // a long text went as a file
      || norm(split(i.text).text) === norm(s.text) && split(i.text).files.join() === s.files.join())); if (k >= 0) seen[k].used = true; return k < 0; });
    let d = '';
    list.innerHTML = (C.cut && !C.more ? `<button class="sleep c-more">${rt('Arată mesajele mai vechi','Show older messages')}</button>` : C.cut ? `<div class="c-line">${rt('Mesajele și mai vechi rămân în fișierul conversației','Even older messages stay in the conversation file')}</div>` : '')
      + C.items.map((it, n) => { const now = day(it.t), sep = now !== d ? `<div class="c-line">${now}</div>` : ''; d = now; return sep + itemHtml(it, n === C.items.length - 1); }).join('')
      + (C.items.length || !C.loaded ? '' : `<div class="c-line">${rt('Nicio conversație încă. Scrie primul mesaj.','No conversation yet. Write the first message.')}</div>`)
      + C.sent.map(s => `<div class="c-me c-wait ${s.err ? 'c-err' : ''}">${filesHtml(s.files)}${esc(s.text)}<small class="c-tm">${s.err ? '⚠️ ' + esc(s.err) + (s.dir ? `<br><button class="send c-trust" style="margin-top:8px">${rt('Am încredere, trimite','I trust it, send')}</button>` : '') : s.ok ? '✓ ' + rt('trimis; îl citește la pasul următor','sent; it reads it at the next step') : rt('se trimite…','sending…')}</small></div>`).join('');
    list.querySelectorAll('details').forEach(x => { if (open.has(x.dataset.k)) x.open = true; });
    const more = list.querySelector('.c-more'), dir = C.sent.find(s => s.dir)?.dir;
    list.querySelectorAll('.c-trust').forEach(b => b.onclick = () => { C.trust = dir; send(); });
    if (more) more.onclick = () => { C.more = true; C.sig = ''; more.disabled = true; more.textContent = '…'; pull(); };
    if (first || end) list.scrollTop = list.scrollHeight;
    else if (C.grew){ list.scrollTop = list.scrollHeight - fromEnd; C.grew = false; }
    C.painted = C.loaded;
    if (C.find && C.loaded){                               // opened from the search: that message, not the end
      const hit = [...list.querySelectorAll('[data-t]')].find(x => Math.abs(+x.dataset.t - C.find) < 2);
      if (hit || C.hadMore){
        C.find = 0;
        if (hit){ if (hit.tagName === 'DETAILS') hit.open = true; hit.scrollIntoView({block:'center'}); hit.classList.add('c-hit'); }
        else toast({ok:false, info:rt('Mesajul e mai vechi decât partea arătată aici.','The message is older than what is shown here.')});
      }
    }
    jump();
  }
  function jump(){
    const l = C.el.querySelector('.c-list');
    if (!l.clientHeight) return;
    const under = l.scrollHeight - l.scrollTop - l.clientHeight;
    C.stick = under < 90;
    C.el.querySelector('.c-down').hidden = under < 250;
  }
  function toEnd(){ const l = C.el.querySelector('.c-list'); l.scrollTop = l.scrollHeight; }

  function paintHead(){
    const a = agent(C.id);
    if (!a) return;
    C.el.querySelector('.c-name').innerHTML = `<b>${esc(a.title)}</b><small>${esc(projName(a.project))}</small>`;
    C.el.querySelector('.c-pill').innerHTML = pill(a);
    const busy = a.status === 'working' && !C.asks.length;
    C.el.querySelector('.c-now').innerHTML = busy ? `<i class="c-spin"></i> ${esc(activity(a))}` : a.asks && !C.asks.length
      ? '✋ ' + rt('Te așteaptă în fereastra lui de pe calculator.','It waits for you in its own window on the computer.') : '';
    const box = C.el.querySelector('.c-box textarea');
    box.disabled = !!a.wsl;
    box.placeholder = a.wsl ? rt('Agenților din WSL nu le poți scrie de aici.','You cannot write to WSL agents from here.') : a.running ? rt('Scrie-i agentului…','Write to the agent…') : rt('Doarme. Scrie-i și îl trezești.','Asleep. Write to it to wake it up.');
  }

  function paintAsks(){                                   // only when they change: what you were typing must stay
    const key = C.asks.map(r => r.id).join(), box = C.el.querySelector('.c-asks');
    if (C.askKey === key) return;
    C.askKey = key;
    box.innerHTML = '';
    C.asks.forEach(r => {
      const el = document.createElement('div');
      el.className = 'c-ask';
      el.innerHTML = `<h4>${askTitle(r)}</h4>` + askBody(r);
      box.appendChild(el);
      askBind(el, r, res => { if (!C) return; if (res.ok) C.asks = C.asks.filter(x => x.id !== r.id); C.askKey = null; paintAsks(); paintHead(); pull(); });
    });
    const l = C.el.querySelector('.c-list');
    if (key) l.scrollTop = l.scrollHeight;
  }

  async function pull(){
    const me = C;
    if (!me || me.busy) return;
    me.busy = true;
    const stop = me.stop = new AbortController(), timer = setTimeout(() => stop.abort(), me.more ? 60000 : 15000);      // a hung request must not hold the chat
    try{
      const more = me.more, r = await fetch(`/api/chat?sid=${encodeURIComponent(me.id)}&sig=${encodeURIComponent(me.sig)}${more ? '&more=1' : ''}`, {cache:'no-store', signal: stop.signal});
      if (r.status === 401) return location.reload();     // this phone was disconnected: the pairing page
      const d = r.ok ? await r.json() : {ok:false, old:r.status === 404};
      if (C !== me) return;
      me.el.classList.remove('c-off');
      if (!d.ok){
        if (!me.loaded || d.old) me.el.querySelector('.c-list').innerHTML = `<div class="c-line">${d.old ? rt('Repornește BuzzzHub pe calculator: chatul are nevoie de versiunea nouă.','Restart BuzzzHub on the computer: the chat needs the new version.') : rt('Nu găsesc conversația acestui agent.','I cannot find the conversation of this agent.')}</div>`;
        return;
      }
      me.asks = d.asks || [];
      const first = !me.loaded;
      if (!d.same && more === me.more){ me.grew = more && !me.hadMore; me.hadMore = more; me.sig = d.sig; me.items = d.items; me.cut = d.cut; me.loaded = true; keepChat(me); }
      const st = agent(me.id)?.status;
      if (!d.same || first || st !== me.st){ me.st = st; paintList(); }
      paintHead(); paintAsks();
    }catch(e){ if (C === me) me.el.classList.add('c-off'); }
    finally{ clearTimeout(timer); me.busy = false; if (C === me && me.more && !me.hadMore) setTimeout(pull, 0); }
  }

  async function send(){
    if (EAR){ const at = C; await hush(); if (C !== at) return; }          // the last words go too
    const me = C, box = me.el.querySelector('.c-box textarea'), text = box.value.trim(), a = agent(me.id);
    const mine = FILES[me.id] || [], ready = mine.filter(f => f.ref);
    if (!text && !ready.length || !a || a.wsl) return;
    const by = text.match(/^\/(?:btw|side)(?:\s+([\s\S]*))?$/i);          // the same words as in the programs themselves
    if (by && ['claude', 'codex'].includes(a.engine)){ box.value = ''; DRAFT[me.id] = ''; grow(box); return aside(me.id, (by[1] || '').trim()); }
    if (mine.some(f => !f.ref && !f.err)) return toast({ok:false, info:rt('Fișierele se încarcă încă. Așteaptă o clipă.','The files are still uploading. Wait a moment.')});
    if (text.length > 50000) return toast({ok:false, info:rt('Mesajul e prea lung (maximum 50.000 de caractere).','The message is too long (50,000 characters at most).')});
    const who = agentAccount(a);
    if (who.warn && !confirm(who.text + '\n' + rt('Continui cu această sesiune?','Continue with this session?'))) return;
    const s = {text, files: ready.map(f => f.ref), t: Date.now() / 1000};
    FILES[me.id] = []; paintFiles();
    me.sent = me.sent.filter(x => !x.err); me.sent.push(s); box.value = ''; DRAFT[me.id] = ''; grow(box);
    paintList();
    const l = me.el.querySelector('.c-list'); l.scrollTop = l.scrollHeight;
    const r = await post('/api/send', {id: me.id, text, ...(s.files.length ? {files: s.files} : {}), ...(me.trust ? {trust: me.trust} : {})});
    me.trust = '';
    if (r.ok) s.ok = true;
    else { FILES[me.id] = ready.concat(FILES[me.id]); if (C === me) paintFiles(); s.err = resultText(r) || rt('Nu s-a trimis','Not sent'); s.dir = trustDir(r); if (!DRAFT[me.id]){ DRAFT[me.id] = text; if (C === me && !box.value){ box.value = text; grow(box); } } }
    if (C === me){ paintList(); pull(); } else if (!r.ok) toast(r);
  }
  const grow = box => { if (!box.offsetParent){ box.style.height = ''; return; } box.style.height = 'auto'; box.style.height = Math.min(box.scrollHeight + 2, 160) + 'px'; };

  function fit(){                                         // above the phone's keyboard
    const v = window.visualViewport;
    if (C?.host) return;
    if (!C || !v || !matchMedia('(max-width:720px)').matches) return C && (C.el.style.cssText = '');
    const l = C.el.querySelector('.c-list'), end = l.scrollHeight - l.scrollTop - l.clientHeight < 90;
    C.el.style.height = v.height + 'px'; C.el.style.top = v.offsetTop + 'px';
    if (end) l.scrollTop = l.scrollHeight;
  }

  // 🎤 you speak, the words appear in the box; it listens until you tap again, and nothing is sent until you press Send.
  // The browser ends a recognition by itself at a pause, or hangs: each one is only a piece, and the next starts at once.
  const VOICE = window.SpeechRecognition || window.webkitSpeechRecognition, QUIET = 60000, STUCK = 20000;
  let EAR = null;
  const earLang = () => store.get('voiceLang') || (LANG === 'ro' ? 'ro' : 'en');
  const join = (a, b) => a && b ? a.replace(/\s*$/, ' ') + b : a || b;
  // Chrome on Android can repeat in each result all it heard before
  const heard = list => [...list].map(r => r[0].transcript.trim()).reduce((all, t) => t.toLowerCase().startsWith(all.toLowerCase()) ? t : join(all, t), '');

  function dictate(box, b){
    if (EAR) return hush();
    if (!store.get('voiceOk')){
      if (!confirm(rt('Vocea o transformă în text browserul telefonului, de obicei pe serverele Google sau Apple. BuzzzHub primește doar textul. Continui?','Your phone’s browser turns speech into text, usually on Google’s or Apple’s servers. BuzzzHub gets only the text. Continue?'))) return;
      store.set('voiceOk', '1');
    }
    const me = EAR = {box, b, base: box.value, piece:'', last: Date.now(), beat: Date.now(), bad:0, done:[]};
    b.setAttribute('aria-pressed', 'true');
    navigator.wakeLock?.request('screen').then(w => { if (EAR === me) me.wake = w; else w.release(); }).catch(() => {});
    me.timer = setInterval(() => {
      if (Date.now() - me.last > QUIET){ endEar(me); toast({ok:true, info:rt('Nu te-am mai auzit de un minut, așa că am oprit microfonul.','I have not heard you for a minute, so I turned the microphone off.')}); }
      else if (Date.now() - me.beat > STUCK) again(me);
    }, 1000);
    hear(me); paintEar();
  }
  function hear(me){
    const r = me.rec = new VOICE(), mine = () => EAR === me && me.rec === r, alive = () => { me.beat = Date.now(); };
    r.lang = earLang() === 'ro' ? 'ro-RO' : 'en-US'; r.interimResults = true; r.continuous = !/Android/i.test(navigator.userAgent);
    alive();
    r.onstart = r.onspeechstart = alive;
    r.onresult = e => {
      const t = mine() && heard(e.results);
      if (!t) return;                                      // an empty last result must not wipe the words
      me.piece = t; me.bad = 0; me.last = Date.now(); alive(); write(me);
    };
    r.onerror = e => {
      if (!mine() || e.error === 'no-speech') return;
      if (['aborted', 'network', 'audio-capture'].includes(e.error) && ++me.bad < 4) return;     // onend tries again
      endEar(me);
      toast({ok:false, info: ['not-allowed', 'service-not-allowed'].includes(e.error) ? rt('Telefonul nu dă voie la microfon.','The phone does not allow the microphone.')
        : e.error === 'language-not-supported' ? rt('Telefonul nu știe să dicteze în limba asta.','The phone cannot take dictation in this language.')
        : rt('Dictarea s-a oprit. Textul de până acum e în căsuță.','Dictation stopped. The text so far is in the box.')});
    };
    r.onend = () => { if (!mine()) return; if (me.stopping) endEar(me); else { keep(me); setTimeout(() => { if (mine()) hear(me); }, 120 + me.bad * 400); } };
    try{ r.start(); }catch{ r.onerror({error:'aborted'}); r.onend(); }
  }
  const write = me => { me.box.value = join(me.base, me.piece); me.box.oninput(); me.box.scrollTop = me.box.scrollHeight; };
  const keep = me => { me.base = join(me.base, me.piece); me.piece = ''; };
  const drop = me => { const r = me.rec; me.rec = null; try{ r?.abort(); }catch{} };
  function again(me){ keep(me); drop(me); hear(me); }        // it hangs, or the language changed
  function endEar(me){
    if (EAR !== me) return;
    EAR = null; keep(me); clearInterval(me.timer); drop(me);
    me.wake?.release().catch(() => {});
    me.b.setAttribute('aria-pressed', 'false'); paintEar();
    me.done.forEach(f => f());
  }
  function hush(){                                         // a moment for the last words; a second tap ends it at once
    const me = EAR;
    if (me.stopping){ endEar(me); return Promise.resolve(); }
    me.stopping = true; paintEar();
    const p = new Promise(ok => me.done.push(ok));
    setTimeout(() => endEar(me), 1500);
    try{ me.rec.stop(); }catch{ endEar(me); }
    return p;
  }
  function paintEar(){
    const n = C?.el.querySelector('.c-ear'), l = C?.el.querySelector('.c-lang'), ro = earLang() === 'ro';
    if (!l) return;
    l.textContent = ro ? 'RO' : 'EN';
    l.setAttribute('aria-label', ro ? rt('Dictezi în română. Schimbă în engleză','You dictate in Romanian. Change to English') : rt('Dictezi în engleză. Schimbă în română','You dictate in English. Change to Romanian'));
    n.hidden = !EAR;
    n.textContent = !EAR ? '' : EAR.stopping ? rt('Termin de scris…','Writing the last words…') : (ro ? rt('Ascult în română','Listening in Romanian') : rt('Ascult în engleză','Listening in English')) + rt('. Poți face pauze. Apasă 🎤 când ai terminat.','. Pauses are fine. Tap 🎤 when you are done.');
  }

  window.openChat = (id, find, host) => {                 // host: a place inside a page, instead of a window of its own
    const a = agent(id);
    if (!a) return;
    if (C) closeChat();
    if (!host) pushLayer();
    const el = document.createElement('section');
    el.className = host ? 'chat in' : 'chat';
    el.setAttribute('role', host ? 'region' : 'dialog'); el.setAttribute('aria-label', rt('Chat cu agentul','Chat with the agent'));
    el.innerHTML = `<header class="c-head"><button class="ibtn c-back" aria-label="${rt('Înapoi','Back')}">←</button><div class="c-name"></div><span class="c-pill"></span>
        <button class="ibtn c-rw" title="${rt('Verifică munca','Check the work')}" aria-label="${rt('Verifică munca','Check the work')}">🔍</button>
        <button class="ibtn c-info" title="${rt('Detaliile agentului','Agent details')}" aria-label="${rt('Detaliile agentului','Agent details')}">ⓘ</button></header>
      <div class="c-offline">${rt('Fără legătură cu calculatorul. Încerc din nou…','No connection to the computer. Trying again…')}</div>
      <div class="c-list"><div class="c-line">${rt('Se încarcă…','Loading…')}</div></div>
      <footer class="c-foot"><button class="c-down" hidden aria-label="${rt('La ultimul mesaj','To the last message')}">↓</button><div class="c-asks"></div><div class="c-now"></div>
        <div class="c-quick"><button class="psec c-hear" title="${rt('Ascultă unde a ajuns și ultimul lui răspuns','Listen to how it stands and its last answer')}">🔊 ${rt('Ascultă','Listen')}</button>${!a.wsl && ['claude', 'codex'].includes(a.engine) ? `<button class="psec c-btw" title="${rt('Întreabă-l ceva fără să-l întrerupi. Nu intră în conversația lui.','Ask it something without interrupting. It does not go into its conversation.')}">💬 ${rt('Întreabă separat','Ask aside')}${a.btw?.n ? ' · ' + a.btw.n : ''}</button>` : ''}${quickCommands().map(([label, text], n) => `<button class="psec" data-q="${n}" title="${esc(text)}">${label}</button>`).join('')}</div>
        <div class="c-tray"></div><div class="c-ear" role="status" hidden></div><div class="c-box"><input type="file" multiple hidden><button class="ibtn c-clip" title="${rt('Atașează poze sau fișiere','Attach pictures or files')}" aria-label="${rt('Atașează poze sau fișiere','Attach pictures or files')}">📎</button><textarea rows="1"></textarea>${VOICE && DATA.remote ? `<button class="ibtn c-lang"></button><button class="ibtn c-mic" aria-pressed="false" title="${rt('Dictează','Dictate')}" aria-label="${rt('Dictează','Dictate')}">🎤</button>` : ''}<button class="send c-send" aria-label="${rt('Trimite','Send')}">↑</button></div></footer>`;
    (host || document.body).appendChild(el);
    if (!host) document.body.classList.add('chatting');
    const box = el.querySelector('.c-box textarea');
    C = {id, el, host, sig:'', items:[], asks:(DATA.asks || []).filter(r => r.sid === id), sent:[], more:!!find, find, askKey:null, ...(find ? {} : KEPT.get(id))};
    box.value = DRAFT[id] || '';
    paintHead(); paintAsks(); paintFiles(); grow(box); fit();
    if (C.loaded){ C.st = a.status; paintList(); }
    el.querySelector('.c-hear').onclick = () => { if (EAR) endEar(EAR); listenTo({sid: id}, agent(id)?.title || ''); };
    const by = el.querySelector('.c-btw');
    if (by) by.onclick = () => { if (EAR) endEar(EAR); aside(id); };
    const mic = el.querySelector('.c-mic');
    if (mic){
      mic.onclick = () => dictate(box, mic);
      el.querySelector('.c-lang').onclick = () => { store.set('voiceLang', earLang() === 'ro' ? 'en' : 'ro'); if (EAR && !EAR.stopping) again(EAR); paintEar(); };
      paintEar();
    }
    const pick = el.querySelector('input[type=file]'), clip = el.querySelector('.c-clip');
    clip.disabled = !!a.wsl;
    clip.onclick = () => pick.click();
    pick.onchange = () => { attach(pick.files); pick.value = ''; };
    box.onpaste = e => { if (e.clipboardData?.files.length && !a.wsl){ e.preventDefault(); attach(e.clipboardData.files); } };
    el.ondragover = e => { if (e.dataTransfer?.types.includes('Files')) e.preventDefault(); };
    el.ondrop = e => { if (e.dataTransfer?.files.length && !a.wsl){ e.preventDefault(); attach(e.dataTransfer.files); } };
    box.oninput = e => { if (e && EAR){ EAR.base = box.value; EAR.piece = ''; if (!EAR.stopping){ drop(EAR); hear(EAR); } } DRAFT[id] = box.value; grow(box); };
    box.onkeydown = e => { if (e.key === 'Enter' && !e.isComposing && (e.ctrlKey || e.metaKey || !e.shiftKey && matchMedia('(pointer:fine)').matches)){ e.preventDefault(); send(); } };
    el.querySelector('.c-send').onclick = send;
    el.querySelector('.c-back').onclick = () => { closeChat(); render(); dropLayer(); };
    el.querySelector('.c-rw').onclick = () => reviewModal(id);
    el.querySelector('.c-info').onclick = () => { SEL = id; LASTRES = null; closeChat(); renderPanel(); };
    el.querySelector('.c-list').onscroll = jump;
    el.querySelector('.c-list').addEventListener('load', () => { if (C?.el === el && C.stick) toEnd(); }, true);      // a picture arrived: the end moved
    el.querySelector('.c-list').onclick = e => {
      const a = e.target.closest('a[data-pic]');
      if (!a || e.ctrlKey || e.metaKey || e.shiftKey) return;
      e.preventDefault();
      const all = [...a.parentNode.querySelectorAll('a[data-pic]')];
      view(all.map(x => ({url: x.href, name: x.dataset.pic})), all.indexOf(a));
    };
    el.querySelector('.c-down').onclick = () => { const l = el.querySelector('.c-list'); l.scrollTop = l.scrollHeight; };
    el.querySelectorAll('[data-q]').forEach(b => b.onclick = () => { box.value = quickCommands()[b.dataset.q][1]; DRAFT[id] = box.value; grow(box); });
    C.timer = setInterval(() => { if (!document.hidden && !host?.hidden) pull(); }, 3000);
    if (matchMedia('(pointer:fine)').matches) box.focus();
    pull();
  };
  window.closeChat = () => { if (!C) return; if (EAR) endEar(EAR); clearInterval(C.timer); C.stop?.abort(); C.el.remove(); C = null; document.body.classList.remove('chatting'); };
  window.chatFollow = copied => { const to = C && copied[C.id]; if (to && !agent(C.id) && agent(to)) C.host ? window.studio?.open(to) : openChat(to); };
  window.chatShown = () => { if (!C?.host) return; grow(C.el.querySelector('.c-box textarea')); if (C.stick) toEnd(); pull(); };
  window.chatMd = md;

  // 💬 side questions (/btw): answered from a copy of the conversation, kept only by BuzzzHub
  async function aside(id, now){
    const a = agent(id);
    if (!a) return;
    const ctx = a.usage?.context, age = a.cache_age;
    const m = modal('💬 ' + rt('Întrebări laterale','Side questions') + ' · ' + esc(a.title), `<div class="c-asides"><div class="c-line">${rt('Se încarcă…','Loading…')}</div></div>
      <textarea id="btw-q" rows="2" maxlength="4000" placeholder="${rt('Ce vrei să știi despre munca lui?','What do you want to know about its work?')}" aria-label="${rt('Întrebarea','Question')}"></textarea>
      <p class="note">${rt('Agentul lucrează mai departe și nu vede întrebarea. Răspunsul vine doar din ce e deja în conversație.','The agent goes on working and does not see the question. The answer comes only from what is already in the conversation.')}
      ${ctx ? rt(`Conversația se recitește: cam ${fmtTok(ctx)} tokeni`,`The conversation is read again: about ${fmtTok(ctx)} tokens`) + (a.engine !== 'claude' ? '.' : age != null && age < 3300 ? rt(', de obicei în mare parte din cache, deci ieftin.',', usually mostly from the cache, so cheap.') : rt('. A trecut mult de la ultimul lui pas, deci nu mai sunt în cache și costă mai mult.','. Its last step was long ago, so they are no longer in the cache and cost more.')) : ''}</p>
      <div class="c-asidego"><button class="sleep" data-wipe hidden>${rt('Șterge toate','Delete all')}</button><button class="term" data-ask>${rt('Întreabă','Ask')}</button></div>`);
    const list = m.querySelector('.c-asides'), box = m.querySelector('#btw-q'), go = m.querySelector('[data-ask]'), wipe = m.querySelector('[data-wipe]');
    let sig = '', timer;
    const again = async () => {
      clearTimeout(timer);
      if (!m.isConnected) return;
      let d;
      try{ const r = await fetch('/api/btw?sid=' + encodeURIComponent(id), {cache:'no-store'}); d = r.ok ? await r.json() : {ok:false}; }catch{ timer = setTimeout(again, 4000); return; }
      if (!m.isConnected) return;
      if (!d.ok){ list.innerHTML = `<div class="c-line">${rt('Repornește BuzzzHub pe calculator: întrebările laterale au nevoie de versiunea nouă.','Restart BuzzzHub on the computer: side questions need the new version.')}</div>`; go.disabled = true; return; }
      const busy = d.rows.some(r => r.state === 'running'), s = JSON.stringify(d.rows);
      go.disabled = busy; wipe.hidden = !d.rows.some(r => r.state !== 'running');
      if (s !== sig){
        sig = s;
        list.innerHTML = d.rows.map(r => `<div class="c-me">${esc(r.q)}<small class="c-tm">${clock(r.t)}</small></div>` + (r.state === 'running' ? `<div class="c-line"><i class="c-spin"></i> ${rt('Caută în conversație…','Looking through the conversation…')}</div>`
          : r.state === 'done' ? `<div class="c-ai">${md(r.a)}${r.read || r.new ? `<small class="c-tm">${fmtTok(r.new || 0)} ${rt('tokeni noi','new tokens')} · ${fmtTok(r.read || 0)} ${rt('din cache','from the cache')}</small>` : ''}</div>`
          : `<div class="c-line">⚠️ ${esc(r.a) || rt('S-a întrerupt. Întreabă din nou.','It was interrupted. Ask again.')}</div>`)).join('')
          || `<div class="c-line">${rt('Încă nicio întrebare. Exemple: „De ce ai ales așa?”, „Ce a mai rămas?”','No questions yet. For example: “Why did you do it this way?”, “What is left?”')}</div>`;
        list.scrollTop = list.scrollHeight;
      }
      if (busy) timer = setTimeout(again, 1500);
    };
    const ask = async text => {
      if (go.disabled || !text) return box.focus();
      const who = agentAccount(a);
      if (who.warn && !confirm(who.text + '\n' + rt('Continui cu această sesiune?','Continue with this session?'))) return;
      go.disabled = true; m.querySelector('.mres').innerHTML = '';
      const r = await manage({op:'btw', id, text});
      if (r.ok) box.value = ''; else { box.value = text; go.disabled = false; m.querySelector('.mres').innerHTML = `<div class="res err">⚠️ ${esc(resultText(r))}</div>`; }
      again();
    };
    go.onclick = () => ask(box.value.trim());
    box.onkeydown = e => { if (e.key === 'Enter' && !e.isComposing && (e.ctrlKey || e.metaKey || !e.shiftKey && matchMedia('(pointer:fine)').matches)){ e.preventDefault(); ask(box.value.trim()); } };
    wipe.onclick = async () => { if (!confirm(rt('Ștergi întrebările laterale ale acestui agent? Conversația lui rămâne.','Delete the side questions of this agent? Its conversation stays.'))) return; await manage({op:'btw_forget', id}); again(); };
    if (now){ box.value = now; ask(now); } else again();
  }
  window.askAside = aside;

  // 🔊 the progress as a voice message: made on the computer, played here also with the screen off
  const clip = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  window.listenTo = async (what, title) => {
    const m = modal('🔊 ' + esc(title), `<div class="c-player"><div class="c-line">${rt('Pregătesc sunetul…','Preparing the sound…')}</div></div>`);
    const body = m.querySelector('.c-player'), gone = () => !m.isConnected;
    let d;
    try{ d = await (await fetch('/api/listen?' + new URLSearchParams({...what, lang: LANG}), {cache:'no-store'})).json(); }catch{}
    if (gone()) return;
    if (!d?.ok){ body.innerHTML = `<div class="c-line">${rt('Nu am putut pregăti sumarul. Dacă ai actualizat BuzzzHub, repornește-l.','I could not prepare the summary. If you have just updated BuzzzHub, restart it.')}</div>`; return; }
    let blob = null;
    if (d.ref) try{
      const r = await fetch('/api/sound?f=' + d.ref);
      if (r.ok) blob = new Blob([await r.arrayBuffer()], {type: d.ref.endsWith('.mp3') ? 'audio/mpeg' : 'audio/wav'});
    }catch{}
    if (gone()) return;
    const p = blob ? soundOf(blob) : voiceOf(d.text, d.lang);
    body.innerHTML = `<div class="c-bar"><i></i></div><small class="c-at"></small>
      <div class="c-keys"><button class="ibtn" data-by="-15" aria-label="${rt('Înapoi','Back')}">⏪</button><button class="send c-play"></button><button class="ibtn" data-by="15" aria-label="${rt('Înainte','Forward')}">⏩</button><button class="ibtn c-rate" aria-label="${rt('Viteză','Speed')}"></button></div>
      ${!p ? `<p class="note">${rt('Nu am o voce pentru limba asta. Citește textul de mai jos.','I have no voice for this language. Read the text below.')}</p>` : p.spoken ? `<p class="note">${rt('Citește vocea acestui dispozitiv. Ține ecranul aprins.','Read by the voice of this device. Keep the screen on.')}</p>` : ''}
      <div class="c-words"></div>`;
    body.querySelector('.c-words').textContent = d.text;
    if (!p){ body.querySelectorAll('.c-bar,.c-at,.c-keys').forEach(x => x.remove()); return; }
    const play = body.querySelector('.c-play'), rate = body.querySelector('.c-rate'), bar = body.querySelector('.c-bar'), RATES = [1, 1.25, 1.5];
    const speed = () => RATES.includes(+store.get('hearRate')) ? +store.get('hearRate') : 1;
    const paint = () => {
      if (gone()) return end();
      play.textContent = p.on() ? '⏸' : '▶'; play.setAttribute('aria-label', p.on() ? rt('Pauză','Pause') : rt('Pornește','Play'));
      bar.firstChild.style.width = 100 * p.at() + '%'; body.querySelector('.c-at').textContent = p.label();
      rate.textContent = String(speed()).replace('.', LANG === 'ro' ? ',' : '.') + '×';
    };
    const timer = setInterval(paint, 300), out = new MutationObserver(() => { if (gone()) end(); });
    const end = () => { clearInterval(timer); out.disconnect(); p.end(); if ('mediaSession' in navigator) navigator.mediaSession.metadata = null; };
    out.observe(document.body, {childList:true});
    play.onclick = () => { p.on() ? p.pause() : p.play(); paint(); };
    body.querySelectorAll('[data-by]').forEach(b => b.onclick = () => { p.by(+b.dataset.by); paint(); });
    bar.onclick = e => { const r = bar.getBoundingClientRect(); p.to((e.clientX - r.left) / r.width); paint(); };
    rate.onclick = () => { store.set('hearRate', RATES[(RATES.indexOf(speed()) + 1) % RATES.length]); p.rate(speed()); paint(); };
    if ('mediaSession' in navigator && !p.spoken){        // the name on the car's screen, and its buttons
      navigator.mediaSession.metadata = new MediaMetadata({title, artist: 'BuzzzHub'});
      for (const [k, f] of [['seekbackward', () => p.by(-15)], ['seekforward', () => p.by(15)]]) try{ navigator.mediaSession.setActionHandler(k, f); }catch{}
    }
    p.rate(speed()); p.play(); paint();
  };
  function soundOf(blob){
    const url = URL.createObjectURL(blob), a = new Audio(url), len = () => isFinite(a.duration) ? a.duration : 0;
    const to = s => { a.currentTime = Math.max(0, Math.min(len(), s)); };
    return {on: () => !a.paused, play: () => a.play().catch(() => {}), pause: () => a.pause(), by: s => to(a.currentTime + s), to: k => to(k * len()),
      rate: r => { a.defaultPlaybackRate = a.playbackRate = r; }, at: () => len() ? a.currentTime / len() : 0, label: () => `${clip(a.currentTime)} / ${clip(len())}`,
      end: () => { a.pause(); a.removeAttribute('src'); URL.revokeObjectURL(url); }};
  }
  function voiceOf(text, lang){                            // no voice on the computer: this device reads it, one sentence at a time
    const S = window.speechSynthesis, parts = text.match(/[^.!?…\n]+[.!?…]*/g)?.map(x => x.trim()).filter(Boolean) || [];
    if (!S || !parts.length) return null;
    let n = 0, on = false, r = 1, turn = 0;
    const go = () => {
      const me = ++turn; S.cancel();
      if (n >= parts.length){ on = false; n = 0; return; }
      const u = new SpeechSynthesisUtterance(parts[n]);
      u.lang = lang === 'ro' ? 'ro-RO' : 'en-US'; u.rate = r;
      u.onend = () => { if (on && me === turn){ n++; go(); } };
      u.onerror = () => { if (me === turn) on = false; };
      S.speak(u);
    };
    const move = k => { n = Math.max(0, Math.min(parts.length - 1, k)); if (on) go(); };
    return {spoken: true, on: () => on, play: () => { on = true; go(); }, pause: () => { on = false; turn++; S.cancel(); }, by: s => move(n + Math.sign(s)),
      to: k => move(Math.floor(k * parts.length)), rate: x => { r = x; if (on) go(); }, at: () => n / parts.length, label: () => `${n + 1} / ${parts.length}`, end: () => { on = false; turn++; S.cancel(); }};
  }
  document.addEventListener('visibilitychange', () => { if (!document.hidden) pull(); else if (EAR) endEar(EAR); });
  document.addEventListener('keydown', e => {              // before the page's own Escape, which would close the panel under it
    if (e.key === 'Escape' && C && !C.host && !document.querySelector('.modal-bg')){ e.stopImmediatePropagation(); closeChat(); render(); dropLayer(); }
  }, true);
  window.visualViewport?.addEventListener('resize', fit);
  window.visualViewport?.addEventListener('scroll', fit);
})();
