// The tasks in Studio: four columns, a card for each task, and the window that gives a task to an agent.
// The server moves a task by itself while its agent works (board.py); only the user says that it is done.
window.createBoard = ({i, L, button, brand, tag, agents, tasks, projects, dot, short, empty, paint, see, changes}) => {
  const e = esc, KEYS = ['todo', 'doing', 'review', 'done'], SHOWN = 10;
  let all = false, lane = '', held = null;
  const stages = () => ({todo: L('De făcut','To do'), doing: L('În lucru','In progress'), review: L('De verificat','Review'), done: L('Finalizat','Done')});
  const plain = s => (s || '').replace(/[*_`#>|]+/g, '').replace(/\s+/g, ' ').trim();
  const agentOf = t => t.agent && agents().find(a => a.id === t.agent);

  function who(t){                                         // the agent of a task and what it does now
    const a = agentOf(t);
    if (!t.agent) return '';
    if (!a) return `<p class="b-gone">${t.state === 'doing' && DATA.now - (t.sent || 0) < 180 ? L('Agentul pornește…','The agent is starting…') : L('Agentul lui nu e în lista de acum.','Its agent is not in the list right now.')}</p>`;
    return button('agent:' + a.id, `${brand(a)}<span>${e(a.title)}</span>${t.state === 'done' ? '' : tag(a)}`, 'b-agent', L('Deschide agentul','Open the agent'))
      + (t.state === 'review' && a.last_text ? `<p class="b-said">${e(short(plain(a.last_text), 170))}</p>` : '');
  }
  function card(t){
    const a = agentOf(t), start = button('task-start:' + t.id, i('play', 14) + L('Pornește','Start'), 's-button'), done = button('task-done:' + t.id, i('check', 14) + L('Finalizat','Done'), 's-button');
    const act = t.state === 'todo' ? start : t.state === 'doing' ? (t.agent ? '' : start + done)
      : t.state === 'review' ? (a ? button('task-diff:' + t.id, i('diff', 14) + L('Modificări','Changes'), 's-button') : '') + done : '';
    const small = [t.priority === 'high' ? `<em>↑ ${L('Prioritar','High')}</em>` : '', PROJ ? '' : e(t.project ? projName(t.project) : L('Fără proiect','No project'))].filter(Boolean).join(' · ');
    return `<article class="s-ticket" draggable="true" data-task="${e(t.id)}"><div class="s-ticket-main" role="button" tabindex="0" data-act="task:${e(t.id)}">${small ? `<small>${small}</small>` : ''}<b>${e(t.title)}</b>${t.body && t.state !== 'done' ? `<span>${e(short(plain(t.body), 100))}</span>` : ''}</div>
      ${who(t)}${t.branch && t.state !== 'done' ? `<code class="b-branch" title="${L('Lucrează într-o copie separată, pe ramura asta','It works in a separate copy, on this branch')}">${e(t.branch)}</code>` : ''}${act ? `<div class="s-actions">${act}</div>` : ''}</article>`;
  }
  function html(items){
    if (DATA.tasks === null) return empty(L('Fișierul de sarcini nu poate fi citit.','Task storage unavailable.'));
    const names = stages(), cols = Object.fromEntries(KEYS.map(k => [k, items.filter(t => t.state === k).sort((a, b) => k === 'done' ? b.updated - a.updated : a.priority.localeCompare(b.priority) || b.updated - a.updated)]));
    const on = lane || ['review', 'doing', 'todo'].find(k => cols[k].length) || 'todo';
    const tone = ['#9299ac', 'var(--s-blue)', 'var(--s-gold)', 'var(--s-cyan)'];
    return `<div class="b-lanes">${KEYS.map(k => button('board-lane:' + k, `${names[k]} <b>${cols[k].length}</b>`, k === on ? 'chosen' : '')).join('')}</div>
      <div class="s-board" data-scroll>${KEYS.map((k, n) => {
        const list = k === 'done' && !all ? cols[k].slice(0, SHOWN) : cols[k], rest = cols[k].length - list.length;
        return `<section class="s-lane ${k === on ? 'on' : ''}" data-lane="${k}"><div class="s-head">${dot(tone[n])}<h2>${names[k]} · ${cols[k].length}</h2>${k === 'done' ? '' : button('new:' + k, i('plus'), 's-link', L('Adaugă','Add'))}</div>
          ${list.map(card).join('') || (k === 'todo' ? button('new:' + k, i('plus') + L('Adaugă sarcină','Add task'), 's-add') : `<p class="b-none">${{doing: L('Pornește o sarcină și o vezi aici cât timp lucrează agentul.','Start a task and it stays here while its agent works.'), review: L('Aici ajung singure sarcinile când agentul termină.','Tasks come here by themselves when their agent has finished.'), done: L('Nimic încă.','Nothing yet.')}[k]}</p>`)}
          ${rest ? button('board-all', '+' + rest, 's-add', L('Arată toate','Show all')) : ''}</section>`;
      }).join('')}</div>`;
  }

  async function save(data){
    const res = await manage({op: 'board', ...data});
    if (res.ok){ DATA.tasks = [...tasks().filter(t => t.id !== (res.deleted || res.task.id)), ...(res.task ? [res.task] : [])]; paint(); }
    return {ok: res.ok, task: res.task, msg: res.msg, p: res.p, info: res.ok ? (res.deleted ? L('Sarcină ștearsă','Task deleted') : L('Sarcină salvată','Task saved')) : res.error === 'conflict' ? L('Sarcina s-a schimbat între timp. Redeschide-o și încearcă din nou.','The task has changed meanwhile. Open it again and retry.') : L('Verifică titlul și stocarea locală.','Check the title and the storage.')};
  }
  async function move(t, state){
    if (!t || t.state === state) return;
    const r = await save({id: t.id, revision: t.revision, state});
    if (!r.ok) toast(r);
  }

  const opts = (rows, value) => rows.map(([k, v]) => `<option value="${e(k)}" ${value === k ? 'selected' : ''}>${e(v)}</option>`).join('');
  const team = project => agents().filter(a => !a.wsl && (!project || a.project === project)).map(a => [a.id, a.title + (project ? '' : ' · ' + projName(a.project))]);
  const FIELDS = ['title', 'body', 'project', 'agent', 'state', 'priority'];

  function editor(task = {}){
    const old = {title: task.title || '', body: task.body || '', project: task.project ?? PROJ ?? '', agent: task.agent || '', state: task.state || 'todo', priority: task.priority || 'normal'};
    const names = ['', ...new Set([...projects().filter(p => p !== '@other'), old.project].filter(Boolean))];
    const send = async m => {                              // only what you changed: the agent may have moved it meanwhile
      const now = Object.fromEntries(FIELDS.map(k => [k, val(m, 'st-' + k)]));
      return save(task.id ? {id: task.id, revision: task.revision, ...Object.fromEntries(FIELDS.filter(k => now[k] !== old[k]).map(k => [k, now[k]]))} : now);
    };
    const m = modal(task.id ? L('Sarcină','Task') : L('Sarcină nouă','New task'), `
      <label>${L('Titlu','Title')}</label><input id="st-title" maxlength="140" value="${e(old.title)}">
      <label>${L('Ce trebuie făcut și cum verifici că e gata','What to do, and how you will check that it is done')}</label><textarea rows="6" id="st-body" maxlength="20000">${e(old.body)}</textarea>
      <div class="s-pair"><div><label>${L('Proiect','Project')}</label><select id="st-project">${opts(names.map(p => [p, p ? projName(p) : L('Fără proiect','No project')]), old.project)}</select></div>
      <div><label>Agent</label><select id="st-agent"></select></div></div>
      <div class="s-pair"><div><label>${L('Stare','Status')}</label><select id="st-state">${opts(Object.entries(stages()), old.state)}</select></div>
      <div><label>${L('Prioritate','Priority')}</label><select id="st-priority">${opts([['normal', L('Normală','Normal')], ['high', L('Ridicată','High')]], old.priority)}</select></div></div>
      <p class="note">${L('Salvarea nu trimite nimic. Agentul primește sarcina când apeși Pornește; ea trece singură la „De verificat” când agentul termină.','Saving sends nothing. The agent gets the task when you press Start; it moves to Review by itself when the agent has finished.')}</p>`, send);
    const pick = m.querySelector('#st-project');
    pick.onchange = () => {
      const list = team(pick.value);
      if (old.agent && old.project === pick.value && !list.some(x => x[0] === old.agent)) list.push([old.agent, L('Agent în afara perioadei','Outside the period')]);
      m.querySelector('#st-agent').innerHTML = opts([['', L('Neatribuit','Unassigned')], ...list], old.agent);
    };
    pick.onchange();
    const foot = m.querySelector('.mbtns'), add = (html, run) => { foot.insertAdjacentHTML('afterbegin', html); foot.firstElementChild.onclick = run; };
    if (old.state === 'todo' || old.state === 'doing' && !old.agent) add(`<button class="sleep b-go">▶ ${L('Salvează și pornește','Save and start')}</button>`, async () => {
      const r = await send(m);
      if (!r.ok) return m.querySelector('.mres').innerHTML = `<div class="res err">⚠️ ${e(resultText(r))}</div>`;
      m.querySelector('[data-x]').click(); start(r.task);
    });
    if (task.id) add(`<button class="sleep b-del">${L('Șterge','Delete')}</button>`, async ev => {
      const b = ev.currentTarget;
      if (!b.dataset.sure){ b.dataset.sure = 1; b.textContent = L('Sigur? Șterge','Sure? Delete'); return; }
      const r = await save({id: task.id, revision: task.revision, delete: true});
      if (r.ok) m.querySelector('[data-x]').click();
      toast(r);
    });
  }

  // ▶ who gets it: chosen every time, and the text can still be changed
  function start(t){
    const known = projects().filter(p => p !== '@other'), project = known.includes(t.project) ? t.project : '';
    const way = (k, title, note, on) => `<label class="radio b-way"><input type="radio" name="b-where" value="${k}" ${on ? 'checked' : ''}><span><b>${title}</b><small data-note="${k}">${note}</small></span></label>`;
    const m = modal(`▶ ${e(t.title)}`, `
      ${project ? '' : `<label>${L('Proiect','Project')}</label><select id="b-project">${opts(known.map(p => [p, projName(p)]), known[0])}</select>`}
      <div class="b-ways">${way('new', L('Agent nou, în folderul proiectului','A new agent, in the project folder'), '…', !t.agent)}
      ${way('copy', L('Agent nou, într-o copie separată','A new agent, in a separate copy'), '…')}
      ${way('agent', L('Un agent pe care îl ai','An agent that you have'), L('Primește sarcina ca mesaj și păstrează ce știe deja.','It gets the task as a message and keeps what it already knows.'), !!t.agent)}</div>
      <div id="b-have" hidden><label>Agent</label><select id="b-agent"></select></div>
      <details id="b-new"><summary>${L('Program, cont și model','Program, account and model')}</summary>${engineFields().join('')}</details>
      <label>${L('Ce primește agentul','What the agent gets')}</label><textarea id="b-text" rows="6" maxlength="20000">${e([t.title, t.body].filter(Boolean).join('\n\n'))}</textarea>`,
      (m, trust) => manage({op: 'task_start', trust, id: t.id, revision: t.revision, where: where(), project: name(), agent: val(m, 'b-agent'), text: val(m, 'b-text'),
        engine: val(m, 'f-engine') || 'claude', account: val(m, 'f-account'), model: val(m, 'f-model'), effort: val(m, 'f-effort')}), L('Pornește','Start'));
    const where = () => (m.querySelector('[name=b-where]:checked') || {}).value, name = () => project || val(m, 'b-project');
    const note = (k, text) => { m.querySelector(`[data-note="${k}"]`).textContent = text; };
    const usable = (k, yes) => { const r = m.querySelector(`[value="${k}"]`); r.disabled = !yes; r.closest('label').classList.toggle('off', !yes); if (!yes && r.checked) m.querySelector('[name=b-where]:not(:disabled)').checked = true; };
    const show = () => { m.querySelector('#b-have').hidden = where() !== 'agent'; m.querySelector('#b-new').hidden = where() === 'agent'; };
    const look = async () => {
      const p = name(), list = team(p);
      m.querySelector('#b-agent').innerHTML = opts(list.map(([id, title]) => { const a = agents().find(x => x.id === id); return [id, title + (a.asks ? ' · ' + L('așteaptă răspuns','needs you') : a.status === 'working' ? ' · ' + L('lucrează acum','working now') : '')]; }), t.agent);
      usable('agent', list.length); show();
      const r = await fetch('/api/task?' + new URLSearchParams({project: p}), {cache: 'no-store'}).then(r => r.json()).catch(() => ({}));
      if (!m.isConnected || p !== name()) return;
      note('new', r.folder ? r.folder + (r.new ? ' · ' + L('se creează acum','made now') : '') : '');
      usable('copy', r.git); show();
      note('copy', r.git ? L(`Are ramura lui și nu se încurcă cu alți agenți. Începe de la ultimul commit de pe ${r.git.branch}`, `It has its own branch, out of the way of other agents. It begins from the last commit on ${r.git.branch}`)
        + (r.git.changed ? L(`; ${r.git.changed} fișiere nesalvate în Git nu ajung acolo.`, `; ${r.git.changed} uncommitted files are not in it.`) : '.') + L(' Nici cele ignorate de Git, ca .env.',' Nor are files that Git ignores, such as .env.')
        : L('Folderul proiectului nu are Git sau nu are niciun commit.','The project folder has no Git, or no commit yet.'));
    };
    engineWire(m);
    m.querySelectorAll('[name=b-where]').forEach(r => r.onchange = show);
    const p = m.querySelector('#b-project');
    if (p) p.onchange = look;
    look();
  }

  function act(key, arg){
    const t = tasks().find(x => x.id === arg);
    if (key === 'new' || key === 'task-new') return editor({state: KEYS.includes(arg) ? arg : 'todo'});
    if (key === 'board-all'){ all = true; return paint(); }
    if (key === 'board-lane'){ lane = arg; return paint(); }
    if (!t) return;
    if (key === 'task') return editor(t);
    if (key === 'task-start') return start(t);
    if (key === 'task-done') return move(t, 'done');
    if (key === 'task-diff'){ see(agentOf(t)); return changes(t.agent); }
  }

  function drag(root){                                     // a card dragged into another column
    const over = node => root.querySelectorAll('.s-lane').forEach(x => x.classList.toggle('over', x === node));
    const end = () => { if (!held) return; held = null; over(null); root.querySelector('.held')?.classList.remove('held'); paint(); };
    root.addEventListener('dragstart', ev => {
      const c = ev.target.closest?.('.s-ticket');
      if (!c) return;
      held = c.dataset.task; ev.dataTransfer.effectAllowed = 'move'; ev.dataTransfer.setData('text/plain', c.querySelector('b').textContent);
      setTimeout(() => c.classList.add('held'));
    });
    root.addEventListener('dragover', ev => { const x = held && ev.target.closest('.s-lane'); if (held) over(x || null); if (x) ev.preventDefault(); });
    root.addEventListener('drop', ev => { const x = held && ev.target.closest('.s-lane'); if (!x) return; ev.preventDefault(); const t = tasks().find(y => y.id === held); end(); move(t, x.dataset.lane); });
    root.addEventListener('dragend', end);
    root.addEventListener('keydown', ev => { if (ev.key === 'Enter' && ev.target.matches('[role=button][data-act]')){ ev.preventDefault(); ev.target.click(); } });
  }
  return {html, act, editor, drag, stages, get held(){ return held; }, of: id => tasks().filter(t => t.agent === id && (t.state === 'doing' || t.state === 'review'))};
};
