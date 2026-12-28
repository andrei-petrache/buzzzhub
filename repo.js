// Git from Studio: what is not saved, what was not sent, and the buttons for a commit, a push, a pull request, bringing a
// separate copy back and removing it. The server (gitwork.py) does only what this page showed; before anything leaves the
// computer, a window says exactly what goes and where.
window.gitPane = async (host, at) => {                    // at: {sid} an agent, or {folder} one repository
  const L = rt, e = esc, mem = gitPane.mem ||= {}, live = () => host.isConnected;
  const ask = q => fetch('/api/repo?' + new URLSearchParams(q), {cache: 'no-store'}).then(r => r.json()).catch(() => ({ok: false}));
  const say = text => { host.innerHTML = `<p class="note">${text}</p>`; };
  const many = (n, one, few, en) => n + ' ' + (LANG === 'ro' ? (n === 1 ? one : (n % 100 > 19 || n && !(n % 100) ? 'de ' : '') + few) : en + (n === 1 ? '' : 's'));
  const nFiles = n => many(n, 'fișier', 'fișiere', 'file'), nCommits = n => many(n, 'commit', 'commituri', 'commit');
  const log = (list, n) => list.length && '<div>' + list.map(c => `<details class="rwf g-commit" data-c="${e(c.id)}"><summary><code>${e(c.id)}</code><span class="tx">${e(c.text)}</span><small>${ago(DATA.now - c.t)}</small></summary><div class="g-in"></div></details>`).join('') + (n > list.length ? `<p class="note">… +${n - list.length}</p>` : '') + '</div>';
  const KIND = {A: L('nou','new'), '?': L('nou','new'), D: L('șters','deleted'), R: L('redenumit','renamed'), U: 'conflict'};
  const fileRow = (f, k, tick) => `<details class="rwf" data-f="${k}"><summary>${tick === undefined ? '' : `<input type="checkbox" data-p="${k}" ${tick ? 'checked' : ''} aria-label="${e(f.path)}">`}<span class="tx">${f.old ? e(f.old) + ' → ' : ''}${e(f.path)}</span>
    <span class="rs">${f.hidden ? `<em class="bad">${L('parole?','passwords?')}</em>` : ''}${KIND[f.s] ? `<em>${KIND[f.s]}</em>` : ''}${f.add ? `<b class="ok">+${f.add}</b>` : ''}${f.del ? ` <b class="bad">−${f.del}</b>` : ''}</span></summary><div class="rwd"></div></details>`;
  const opens = (box, files, folder, commit) => box.querySelectorAll('[data-f]').forEach(d => d.ontoggle = async () => {
    const out = d.querySelector('.rwd'), f = files[d.dataset.f];
    if (!d.open || out.dataset.done) return;
    out.dataset.done = 1; out.innerHTML = `<p class="note">${L('Se citește…','Reading…')}</p>`;
    out.innerHTML = diffRows(await ask({folder, file: f.path, ...(commit ? {commit} : {})}), f.path);
  });

  let folder = at.folder, repos = [];
  if (!folder){
    say(L('Se citește…','Reading…'));
    repos = (await ask({sid: at.sid})).repos || [];
    if (!live()) return;
    if (!repos.length) return say(L('Niciun repository Git în folderele unde lucrează acest agent.','No Git repository in the folders where this agent works.'));
    folder = (repos.find(r => r.folder === mem.at?.[at.sid]) || repos[0]).folder;
  }

  async function draw(){
    const from = folder, s = await ask({folder});
    if (!live() || from !== folder) return;
    const pick = repos.length > 1 ? `<select class="g-pick" aria-label="${L('Repository','Repository')}">${repos.map(r => `<option value="${e(r.folder)}" ${r.folder === folder ? 'selected' : ''}>${e(r.name)} · ${e(r.branch)}${r.main ? '' : ' · ' + L('copie','copy')}</option>`).join('')}</select>` : '';
    const top = () => { const p = host.querySelector('.g-pick'); if (p) p.onchange = () => { folder = p.value; (mem.at ||= {})[at.sid] = folder; draw(); }; };
    if (!s.ok || s.wsl){
      host.innerHTML = pick + `<p class="note">${s.wsl ? L('Repository în WSL: aici doar se citește. Cere-i agentului să facă commit și să trimită.','A repository inside WSL: it is only read here. Ask the agent to commit and push.') : L('Folderul nu poate fi citit acum. Închide și deschide din nou.','The folder cannot be read right now. Close it and open it again.')}</p>`;
      return top();
    }
    const r = s.remote, b = s.back, m = mem[folder] ||= {off: {}, on: {}, text: null};
    const mine = (DATA.tasks || []).find(t => t.branch && t.branch === s.branch) || at.sid && (DATA.tasks || []).find(t => t.agent === at.sid && ['doing', 'review'].includes(t.state));
    if (m.text === null) m.text = mine ? mine.title : '';
    const ticked = f => f.hidden ? !!m.on[f.path] : !m.off[f.path];
    const can = s.branch && !s.doing;
    const stop = !s.branch ? L('Nu ești pe nicio ramură (detached HEAD). Cere-i agentului să treacă pe o ramură.','You are on no branch (detached HEAD). Ask the agent to switch to one.')
      : s.doing ? L(`Aici e un ${s.doing} început și neterminat. Cere-i agentului să-l termine.`, `A ${s.doing} was begun here and is not finished. Ask the agent to finish it.`) : '';
    const busy = s.agents.length ? L('Lucrează aici acum: ','Working here now: ') + e(s.agents.join(', ')) : '';
    host.innerHTML = `${pick}<div class="g-top"><b>${e(s.branch || s.head.slice(0, 7))}</b><span>${r ? '→ ' + e(r.url) : L('fără server','no server')}</span><button class="psec" data-g="again">⟳ ${L('Recitește','Read again')}</button></div>
      ${stop ? `<p class="g-warn">${e(stop)}</p>` : ''}${busy ? `<p class="note">${busy}</p>` : ''}
      <section><h4>${L('Nesalvate în Git','Not committed')} <i>${s.total}</i></h4>
        ${s.files.length ? `${s.files.length > 1 ? `<label class="g-all"><input type="checkbox" data-g="all"> ${L('Toate','All')}</label>` : ''}<div class="g-files">${s.files.map((f, k) => fileRow(f, k, ticked(f))).join('')}</div>
          ${s.total > s.files.length ? `<p class="note">${L(`Se văd primele ${s.files.length}. Restul le vezi după acest commit.`, `The first ${s.files.length} are shown. You see the rest after this commit.`)}</p>` : ''}
          ${s.files.some(f => f.hidden) ? `<p class="g-warn">${L('Fișierele cu „parole?” rămân nebifate. Nu le pune în Git dacă au parole sau chei.','Files marked “passwords?” are left out. Do not commit them if they hold passwords or keys.')}</p>` : ''}
          <textarea class="g-text" rows="3" maxlength="20000" placeholder="${L('Ce s-a schimbat și de ce','What changed, and why')}">${e(m.text)}</textarea>
          <p class="note">${s.who ? L('Autor: ','Author: ') + e(s.who) + '. ' : ''}${L('Un commit rămâne pe calculatorul tău până îl trimiți.','A commit stays on your computer until you send it.')}</p>
          <button class="term" data-g="commit" ${can ? '' : 'disabled'}></button>` : `<p class="note">${L('Nimic. Tot ce e în folder e deja în Git.','Nothing. Everything in the folder is already in Git.')}</p>`}</section>
      <section><h4>${L('Netrimise pe server','Not pushed')} <i>${r ? r.ahead : s.last.length}</i> <span class="g-seen"></span></h4>
        ${r ? log(r.commits, r.ahead) || `<p class="note">${L('Nimic de trimis.','Nothing to send.')}</p>` : `<p class="note">${L('Repository-ul nu are un server (remote).','This repository has no server (remote).')}</p>`}
        ${r?.behind ? `<p class="g-warn">${L(`Serverul are ${nCommits(r.behind)} pe care nu le ai.`, `The server has ${nCommits(r.behind)} that you do not have.`)}</p>` : ''}
        ${r ? `<div class="g-do">${r.ahead ? `<button class="term" data-g="push" ${can ? '' : 'disabled'}>↑ ${L('Trimite…','Push…')}</button>` : ''}<button class="sleep" data-g="pull" ${can ? '' : 'disabled'}>↓ ${L('Adu noutățile','Get what is new')}</button></div>` : ''}</section>
      <section class="g-pr" hidden></section>
      ${b ? `<section><h4>${L('Copie separată','Separate copy')} <i>${b.n}</i></h4><p class="note">${L('Proiectul e în','The project is in')} ${e(b.home)}, ${L('pe ramura','on the branch')} <b>${e(b.into)}</b>.</p>${b.n ? log(b.commits, b.n) : `<p class="note">${e(L(`Tot ce s-a făcut aici e deja în ${b.into}.`, `Everything done here is already in ${b.into}.`))}</p>`}
        <div class="g-do">${b.n ? `<button class="term" data-g="merge" ${can ? '' : 'disabled'}>⤵ ${L('Adu în','Bring into')} ${e(b.into)}…</button>` : ''}${b.copy ? `<button class="sleep" data-g="remove" ${can ? '' : 'disabled'}>${L('Șterge copia…','Remove the copy…')}</button>` : ''}</div></section>` : ''}
      <div class="g-res"></div>`;
    top();
    opens(host, s.files, folder);
    host.querySelectorAll('.g-commit').forEach(d => d.ontoggle = async () => {
      const box = d.querySelector('.g-in');
      if (!d.open || box.dataset.done) return;
      box.dataset.done = 1;
      const x = await ask({folder, commit: d.dataset.c});
      box.innerHTML = x.ok ? x.files.map((f, k) => fileRow(f, k)).join('') || `<p class="note">${L('Fără fișiere (unire).','No files (a merge).')}</p>` : `<p class="note">${L('Nu poate fi citit acum.','It cannot be read right now.')}</p>`;
      opens(box, x.files || [], folder, d.dataset.c);
    });
    const go = k => host.querySelector(`[data-g="${k}"]`), text = host.querySelector('.g-text'), all = go('all'), boxes = [...host.querySelectorAll('[data-p]')];
    const chosen = () => s.files.filter(ticked);
    const count = () => {
      const n = chosen().length, c = go('commit');
      if (c){ c.textContent = L(`Fă commit (${nFiles(n)})`, `Commit ${nFiles(n)}`); c.disabled = !can || !n || !text.value.trim(); }
      if (all){ all.checked = n === s.files.length; all.indeterminate = n > 0 && !all.checked; }
    };
    const set = (f, yes) => { if (f.hidden) m.on[f.path] = yes; else m.off[f.path] = !yes; };
    boxes.forEach(x => { x.onclick = ev => ev.stopPropagation(); x.onchange = () => { set(s.files[x.dataset.p], x.checked); count(); }; });
    if (all) all.onchange = () => { s.files.forEach(f => { if (!f.hidden || !all.checked) set(f, all.checked); }); boxes.forEach(x => x.checked = ticked(s.files[x.dataset.p])); count(); };
    if (text) text.oninput = () => { m.text = text.value; count(); };
    count();

    const seen = {folder, branch: s.branch, head: s.head}, act = (op, d) => manage({op, ...seen, ...d});
    const over = at.modal ? () => setTimeout(() => gitModal(at.sid ? {sid: at.sid} : {folder}), 0) : draw;       // a window took the place of this one
    const now = async (b, op, d) => {                       // without another window
      const old = b.textContent; b.disabled = true; b.textContent = L('Se lucrează…','Working…');
      const x = await act(op, d);
      if (x.ok){ toast(x); load(); return draw(), x; }
      if (!live()) return x;
      b.disabled = false; b.textContent = old;
      host.querySelector('.g-res').innerHTML = `<div class="res err">⚠️ ${e(resultText(x))}</div>`; host.querySelector('.g-res').scrollIntoView({block: 'nearest'});
      return x;
    };
    const sure = (title, body, label, op, d) => {           // the window that says what will happen; closing it changes nothing
      const w = modal(title, body, async w => { const x = await act(op, d ? d(w) : {}); if (x.ok) over(); return x; }, label);
      if (at.modal) w.querySelector('[data-x]').addEventListener('click', over);
      return w;
    };
    const line = (k, v) => `<div class="g-line"><span>${k}</span><b>${v}</b></div>`;
    let hub = null;
    const asked = r?.github ? ask({folder, hub: 1}) : null;       // asks GitHub, so it comes later
    const seenBy = () => hub?.seen === 'public' ? `<b class="bad">${L('PUBLIC: oricine îl poate citi','PUBLIC: anyone can read it')}</b>` : hub?.seen ? L('privat','private') : L('nu știu cine îl poate vedea','I do not know who can see it');
    if (go('commit')) go('commit').onclick = async ev => { const x = await now(ev.currentTarget, 'git_commit', {text: m.text, files: Object.fromEntries(chosen().map(f => [f.path, f.stamp]))}); if (x.ok) mem[folder] = {off: {}, on: {}, text: ''}; };
    go('again').onclick = draw;
    if (go('pull')) go('pull').onclick = ev => now(ev.currentTarget, 'git_pull');
    if (go('push')) go('push').onclick = async ev => { const b = ev.currentTarget; if (r.github && !hub){ b.disabled = true; hub = await Promise.race([asked, new Promise(ok => setTimeout(ok, 8000))]) || null; if (!live()) return; b.disabled = false; } sure('↑ ' + L('Trimiți asta?','Send this?'), `
      ${line(L('Pleacă','Goes'), nCommits(r.ahead) + ' · ' + nFiles(r.files))}${line(L('Unde','Where'), e(r.url))}${line(L('Ramura','Branch'), e(s.branch) + (r.there ? '' : ' · ' + L('nouă pe server','new on the server')))}${r.github ? line(L('Cine îl vede','Who can see it'), seenBy()) : ''}
      ${!s.base || s.branch === hub?.base ? `<p class="g-warn">${L('Asta e ramura principală a proiectului, nu una de lucru.','This is the main branch of the project, not a working one.')}</p>` : ''}
      ${r.secret.length ? `<p class="g-warn">${L('După nume, pot avea parole sau chei: ','By their names, these may hold passwords or keys: ')}<b>${e(r.secret.join(', '))}</b></p>` : ''}
      <div class="g-list">${r.commits.map(c => `<div class="s-commit"><code>${e(c.id)}</code><span>${e(c.text)}</span></div>`).join('')}${r.ahead > r.commits.length ? `<p class="note">… +${r.ahead - r.commits.length}</p>` : ''}</div>
      <p class="note">${L('Numele și emailul din commituri se văd și ele. Ce s-a trimis pe un repository public nu mai poate fi luat înapoi sigur.','The name and email in the commits are visible too. What was sent to a public repository cannot be surely taken back.')}</p>`, L('Trimite acum','Send now'), 'git_push', () => ({url: r.url, there: r.there})); };
    if (go('merge')) go('merge').onclick = () => sure('⤵ ' + L('Aduci asta în','Bring this into') + ' ' + e(b.into) + '?', `${line(L('Vine','Comes'), nCommits(b.n))}${line(L('Unde','Where'), e(b.home))}${line(L('Ramura','Branch'), e(s.branch) + ' → ' + e(b.into))}
      ${s.total ? `<p class="g-warn">${L(`Rămân în copie, fără commit: ${nFiles(s.total)}.`, `Left in the copy, not committed: ${nFiles(s.total)}.`)}</p>` : ''}${b.busy.length ? `<p class="g-warn">${L('Lucrează acolo acum: ','Working there now: ')}${e(b.busy.join(', '))}</p>` : ''}
      <p class="note">${L('Se întâmplă doar pe calculatorul tău. Dacă cele două nu se potrivesc, nu se schimbă nimic și îți spun ce fișiere.','This happens only on your computer. If the two do not fit together, nothing is changed and you are told which files.')}</p>`, L('Adu acum','Bring now'), 'git_merge', () => ({into: b.into}));
    if (go('remove')) go('remove').onclick = () => sure(L('Ștergi copia?','Remove the copy?'), `${line(L('Se șterge','Removed'), e(folder))}
      ${b.n ? `<p class="g-warn">${e(L(`Încă nu e în ${b.into}: ${nCommits(b.n)}. Rămâne pe ramura ${s.branch}.`, `Not in ${b.into} yet: ${nCommits(b.n)}. Kept on the branch ${s.branch}.`))}</p>` : `<p class="note">${L('Commiturile sunt deja în','Its commits are already in')} ${e(b.into)}.</p>`}
      ${b.left_n ? `<p class="g-warn">${L('Se șterg de tot, pentru că Git le ignoră: ','Gone for good, because Git ignores them: ')}<b>${e(b.left.join(', '))}${b.left_n > b.left.length ? ' +' + (b.left_n - b.left.length) : ''}</b></p>` : ''}
      <p class="note">${L('Agentul care a lucrat aici nu mai poate continua în acest folder.','The agent that worked here cannot go on in this folder.')}</p>`, L('Șterge copia','Remove the copy'), 'git_remove');

    if (!asked) return;
    hub = await asked;
    if (!live() || from !== folder) return;
    const badge = host.querySelector('.g-seen'), pr = host.querySelector('.g-pr');
    if (badge && hub.seen) badge.innerHTML = hub.seen === 'public' ? `<b class="bad">PUBLIC</b>` : L('privat','private');
    const base = s.base || hub.base;
    if (!pr || !base || base === s.branch) return;
    pr.hidden = false;
    pr.innerHTML = '<h4>Pull request</h4>' + (hub.pr ? `<p><a href="${e(hub.pr.url)}" target="_blank" rel="noopener">#${+hub.pr.number} ${e(hub.pr.title)}</a>${hub.pr.isDraft ? ' · ' + L('ciornă','draft') : ''}</p>`
      : hub.gh !== 'ok' ? `<p class="note">${hub.gh === 'missing' ? L('Pentru asta trebuie programul GitHub CLI (gh) pe calculator.','This needs the GitHub CLI (gh) on the computer.') : L('GitHub nu a răspuns prin gh. Verifică pe calculator: gh auth status.','GitHub did not answer through gh. Check on the computer: gh auth status.')}</p>`
      : !r.there || r.ahead ? `<p class="note">${L('Trimite întâi ramura.','Push the branch first.')}</p>` : `<div class="g-do"><button class="term" data-g="pr" ${can ? '' : 'disabled'}>${L('Deschide un pull request…','Open a pull request…')}</button></div>`);
    if (go('pr')) go('pr').onclick = () => sure(L('Deschizi un pull request?','Open a pull request?'), `${line(L('Unde','Where'), 'github.com/' + e(r.github))}${line(L('Ramura','Branch'), e(s.branch) + ' → ' + e(base))}${line(L('Cine îl vede','Who can see it'), seenBy())}
      <label>${L('Titlu','Title')}</label><input class="g-title" maxlength="250" value="${e(mine?.title || s.last[0]?.text || '')}"><label>${L('Descriere','Description')}</label><textarea class="g-body" rows="6" maxlength="20000">${e((b?.commits || []).map(c => '- ' + c.text).join('\n'))}</textarea>
      <label class="g-all"><input type="checkbox" class="g-draft" checked> ${L('Ciornă: nu e gata de unit','Draft: not ready to merge')}</label>`, L('Deschide-l','Open it'), 'git_pr', w => ({base, title: w.querySelector('.g-title').value, text: w.querySelector('.g-body').value, draft: w.querySelector('.g-draft').checked}));
  }
  say(L('Se citește…','Reading…'));
  draw();
};
window.gitModal = at => { const m = modal('Git', '<div class="git"></div>'); gitPane(m.querySelector('.git'), {...at, modal: true}); return m; };
