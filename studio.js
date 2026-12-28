function startStudio(){
  const root=document.documentElement;
  root.dataset.studio=store.get('studioMode')==='light'?'light':'dark';
  const icons={
    refresh:'M20 5v6h-6 M4 19v-6h6 M20 11a8 8 0 0 0-15-3 M4 13a8 8 0 0 0 15 3',
    home:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
    agents:'M4 7h16v13H4z M12 7V3 M10 3h4 M8 12v2 M16 12v2 M1 12v4 M23 12v4 M10 17h4',
    board:'M3 4h18v16H3z M9 4v16 M15 4v16 M5.5 8h1 M11.5 8h1 M17.5 8h1',
    inbox:'M3 13l3-9h12l3 9v7H3z M3 13h5l2 3h4l2-3h5',
    chart:'M4 20V10 M10 20V4 M16 20V8 M22 20V14',
    plus:'M12 5v14 M5 12h14', search:'M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0 M16 16l6 6',
    arrow:'M4 12h15m-6-6 6 6-6 6', right:'M9 5l7 7-7 7',close:'M6 6l12 12M6 18L18 6',
    route:'M4 6h11a3 3 0 1 1 0 6H9a3 3 0 1 0 0 6h11 M17 15l3 3-3 3',
    chat:'M20 3H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h3v3l5-3h8a2 2 0 0 0 2-2V5a2 2 0 0 0-2-2z M7 9h10M7 13h6',
    folder:'M2 5h8l2 3h10v12H2z', sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0 M12 1v2m0 18v2M1 12h2m18 0h2M4 4l1.5 1.5M18.5 18.5L20 20M4 20l1.5-1.5M18.5 5.5L20 4',
    pulse:'M2 12h5l3-8 4 16 3-8h5', check:'M4 12l5 5L20 6',
    alert:'M12 3L2 20h20z M12 9v4m0 3v.2',
    bolt:'M14 2L4 14h7l-1 8 10-13h-7z', menu:'M3 6h18M3 12h18M3 18h18',
    clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M12 6v6l4 2',
    edit:'M4 16L17 3l4 4L8 20l-5 1z M14 6l4 4',
    classic:'M3 4h18v16H3z M3 9h18 M9 9v11', more:'M5 12h.2M12 12h.2M19 12h.2',
    automation:'M13 2L4 14h7l-1 8 10-13h-8z',
    stack:'M2 7l10-5 10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5',
    play:'M7 4l13 8-13 8z', stop:'M5 5h14v14H5z',
    terminal:'M3 4h18v16H3z M7 9l3 3-3 3 M12 15h5', moon:'M20 14A8.5 8.5 0 0 1 10 4a8.5 8.5 0 1 0 10 10z',
    sliders:'M4 7h9 M17 7h3 M4 17h3 M11 17h9 M15 5v4 M9 15v4', diff:'M6 3h9l4 4v14H6z M12.5 9v6 M9.5 12h6 M9.5 18h6',
    file:'M6 3h8l5 5v13H6z M14 3v5h5', copy:'M9 9h11v11H9z M5 15H4V4h11v1'
  };
  const i=(name,size=17)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[name]}"/></svg>`;
  const bee=`<svg width="35" height="36" viewBox="0 0 40 40" fill="none" aria-hidden="true"><path d="M20 1 37 10.5v19L20 39 3 29.5v-19Z" fill="#b5a2ff"/><path d="M19 20C2 22 10 5 16 13zm2 0C38 22 30 5 24 13Z" fill="#211935"/><path stroke="#211935" stroke-width="3" stroke-linecap="round" d="M15 23h10m-8 5h6M19 32h2"/></svg>`;
  const L=rt, e=esc;
  let page=PROJ?'agents':'home',filter='all',stale=false,AGENT=null;
  PROJ=PROJ==='*'?null:PROJ;
  const before=history.state||{};                        // the page was read again: stay where you were
  if(before.page&&before.page in pages()){page=before.page;filter=before.filter||'all';}
  else if(before.page==='agent'&&before.agent&&wide()){page='agent';AGENT=before.agent;}
  // ← every page goes in the browser history, so the phone's Back button walks back through them
  const where=(depth=0)=>({page,proj:PROJ,filter,depth,agent:page==='agent'?AGENT:null});
  keep(where(before.page?before.depth||0:0),true);
  const remember=()=>{const s=history.state||{};if(s.page!==page||s.proj!==PROJ||s.filter!==filter||page==='agent'&&s.agent!==AGENT)keep(where((s.depth||0)+1));};
  window.studioPop=s=>{
    if(!s||!s.page||(s.page===page&&(s.proj||null)===PROJ&&(s.filter||'all')===filter&&(page!=='agent'||s.agent===AGENT)))return;   // a window closed: the page stays
    page=s.page;AGENT=s.agent||AGENT;PROJ=s.proj&&projects().includes(s.proj)?s.proj:null;filter=s.filter||'all';save();
    shell.classList.remove('menu');window.scrollTo(0,0);paint();
  };
  function wide(){return innerWidth>=1000;}              // room for the page of one agent
  function pages(){return {home:L('Panou general','Overview'),inbox:L('De verificat','Inbox'),board:L('Sarcini','Tasks'),agents:L('Agenți','Agents'),chart:L('Consum','Usage'),automation:L('Automatizări','Automations'),route:L('Conturi AI','AI accounts')};}
  const stages=()=>({todo:L('De făcut','To do'),doing:L('În lucru','In progress'),review:L('De verificat','Review'),done:L('Finalizat','Done')});
  const states=()=>({working:L('Lucrează','Working'),waiting:L('Așteaptă','Waiting'),stuck:L('Blocat','Blocked'),sleeping:L('În repaus','Idle')});
  const agents=()=>DATA.projects.flatMap(p=>p.agents), scope=()=>agents().filter(a=>!PROJ||a.project===PROJ);
  const projects=()=>DATA.projects.map(p=>p.name);
  const tasks=()=>Array.isArray(DATA.tasks)?DATA.tasks:[];
  const short=(s,n)=>s?.length>n?s.slice(0,n-1)+'…':s||'';
  const time=ts=>new Date(ts*1000).toLocaleTimeString(LANG==='ro'?'ro-RO':'en-GB',{hour:'2-digit',minute:'2-digit'});
  const dot=(color='var(--s-ok)')=>`<i class="s-dot" style="background:${color}"></i>`;
  const button=(act,body,cls='',title='')=>`<button class="${cls}" data-act="${e(act)}" ${title?`title="${e(title)}" aria-label="${e(title)}"`:''}>${body}</button>`;
  const tag=(a)=>a.asks?`<span class="s-tag asks">${dot('currentColor')}${L('Așteaptă răspuns','Needs you')}</span>`:`<span class="s-tag ${a.status}">${dot('currentColor')}${states()[a.status]||e(a.status)}</span>`;
  const brand=a=>isOther(a)?`<span class="s-engine other" title="${e(engName(a.engine))}">${e({opencode:'OC',gemini:'Ge',qwen:'Qw',copilot:'Co'}[a.engine]||a.engine.slice(0,2))}</span>`:`<span class="s-engine ${a.engine==='codex'?'cx':''}" title="${e(a.engine)}">${a.engine==='codex'?i('stack',17):'<svg width="18" height="18" viewBox="0 0 20 20">'+Array.from({length:12},(_,k)=>`<path d="M10 7V1.6" transform="rotate(${30*k} 10 10)" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>`).join('')+'</svg>'}</span>`;
  const shell=document.createElement('div');shell.id='studio';
  document.body.insertBefore(shell,$('#main'));
  shell.innerHTML=`<div id="s-side"></div><div id="s-top"></div><div id="s-body"></div><button id="s-shade" data-act="dismiss" aria-label="Close"></button>`;
  const field=(id,html)=>{
    const node=$(id);
    if(node._html===html)return;
    const prev=node.contains(document.activeElement)?document.activeElement.dataset.act:null;
    const scroll=[...node.querySelectorAll('[data-scroll]')].map(x=>[x.scrollTop,x.scrollLeft]);
    node.innerHTML=html;node._html=html;
    node.querySelectorAll('[data-scroll]').forEach((x,k)=>{if(scroll[k]){x.scrollTop=scroll[k][0];x.scrollLeft=scroll[k][1];}});
    if(prev)[...node.querySelectorAll('[data-act]')].find(x=>x.dataset.act===prev)?.focus({preventScroll:true});
  };
  // at work, but nothing written for 20 minutes, by it or by a sub-agent: maybe a long command, maybe stopped
  const quiet=a=>a.running&&a.status==='working'&&a.age>1200&&!a.subagents.some(s=>!s.done&&s.age<1200);
  let seen={};try{seen=JSON.parse(store.get('seen')||'{}')||{};}catch(e){}
  const finished=list=>list.filter(a=>!a.asks&&a.last_text&&a.age<43200&&(a.status==='waiting'||a.status==='sleeping')).sort((a,b)=>a.age-b.age);
  const fresh=a=>!(seen[a.id]>=Math.floor(a.mtime));
  function see(a){                                       // you opened it: its last answer is no longer new
    seen[a.id]=Math.floor(a.mtime);
    seen=Object.fromEntries(Object.entries(seen).sort((x,y)=>y[1]-x[1]).slice(0,300));store.set('seen',JSON.stringify(seen));
  }
  function done(list){
    const all=finished(list),n=all.filter(fresh).length,top=[...all.filter(fresh),...all.filter(a=>!fresh(a))].slice(0,5);
    return all.length?`<section class="s-card">${head(L('Au terminat','Finished')+(n?` <span class="s-num">${n} ${L(n===1?'nou':'noi','new')}</span>`:''),'filter:waiting',L('Vezi toți','View all'))}
      ${top.map(a=>button('agent:'+a.id,`${brand(a)}<span class="s-copy"><b>${fresh(a)?dot('var(--s-gold)')+' ':''}${e(a.title)}</b><small>${e(short(a.last_text.replace(/[*_`#>|]+/g,'').replace(/\s+/g,' ').trim(),220))}</small></span><span class="s-rnum"><small>${ago(a.age)}</small></span>${i('right',14)}`,'s-issue',a.title)).join('')}</section>`:'';
  }
  const gits={};                                         // project -> {at, repos}: asked only while its page is open
  function repo(){
    const g=gits[PROJ]||(gits[PROJ]={at:0});
    if(Date.now()-g.at>20000){
      const name=PROJ;g.at=Date.now();
      fetch('/api/git?project='+encodeURIComponent(name),{cache:'no-store'}).then(r=>r.json()).then(r=>{g.repos=r.repos||[];if(PROJ===name&&page==='home')paint();}).catch(()=>{g.repos=g.repos||[];});
    }
    if(!g.repos)return `<section class="s-card">${head('Git')}${empty(L('Se citește…','Reading…'))}</section>`;
    if(!g.repos.length)return '';
    return `<section class="s-card">${head('Git')}${g.repos.map(r=>`<details class="s-repo" data-keep="${e(r.folder)}" ${g.open?.has(r.folder)?'open':''}><summary>
        <span class="s-copy"><b>${e(r.name)}${r.main?'':' · worktree'}</b><small>${e(r.branch)}${r.agents.length?' · '+e(r.agents.slice(0,3).join(', '))+(r.agents.length>3?' +'+(r.agents.length-3):''):''}</small></span>
        ${r.conflicts?`<span class="s-tag stuck">${r.conflicts} ${L('conflicte','conflicts')}</span>`:''}<span class="s-tag ${r.changed?'asks':''}">${r.changed?r.changed+' '+L(r.changed===1?'fișier nesalvat în Git':'fișiere nesalvate în Git',r.changed===1?'uncommitted file':'uncommitted files'):L('curat','clean')}</span>
        ${r.ahead?`<span class="s-tag working">↑ ${r.ahead}</span>`:''}${r.behind?`<span class="s-tag stuck">↓ ${r.behind}</span>`:''}</summary>
        ${r.files.length?`<pre>${r.files.map(([s,f])=>e(s.padEnd(3)+f)).join('\n')}${r.changed>r.files.length?'\n… +'+(r.changed-r.files.length):''}</pre>`:''}
        ${r.commits.map(c=>`<div class="s-commit"><code>${e(c.id)}</code><span>${e(c.text)}</span><small>${ago(DATA.now-c.t)}</small></div>`).join('')}</details>`).join('')}
      <p class="s-foot">↑ ${L('netrimise pe server','not pushed')} · ↓ ${L('de adus; doar ce știe Git local, fără să întrebe serverul','to pull; only what the local Git knows, the server is not asked')}</p></section>`;
  }
  function issues(list){
    const hits=[];
    DATA.projects.forEach((p,k)=>{
      if((PROJ&&p.name!==PROJ)||p.name==='@other')return;
      const rates=p.agents.map(a=>a.usage?.minute?.burn||0),total=rates.reduce((x,y)=>x+y,0);
      if(total>=limit()&&rates.every(v=>v<limit()))hits.push({act:'focus:'+k,title:p.name,
        detail:fmtTok(total)+L(' tokeni/min cumulat pe proiect',' tokens/min across the project'),
        icon:'bolt',level:total>=2*limit()?0:1});
    });
    for(const o of DATA.overlaps||[]){
      const who=o.agents.map(x=>agents().find(a=>a.id===x.sid)).filter(Boolean);
      if(who.length>1&&who.some(a=>list.includes(a)))hits.push({act:'overlap:'+DATA.overlaps.indexOf(o),level:1,icon:'alert',age:DATA.now-o.t,
        title:L('Același fișier, doi agenți','Same file, two agents')+' · '+o.file.split(/[\\/]/).pop(),
        detail:who.map(a=>a.title).join(' / ')+' · '+ago(DATA.now-o.t)});
    }
    for(const a of list){
      const m=a.usage?.minute||{},acc=agentAccount(a);
      let label,icon='alert',level=1;
      if(a.ask)continue;                                  // its requests are listed below, one row each
      if(a.status==='stuck'){label=activity(a);level=0;}
      else if(looping(m)){label=L('Eroare repetată','Repeated error')+' × '+m.loop.n;level=0;}
      else if(m.burn>=limit()){label=fmtTok(m.burn)+' '+L('tokeni / min','tokens / min');icon='bolt';}
      else if(quiet(a)){label=L('Fără activitate de ','No activity for ')+Math.round(a.age/60)+' min · '+activity(a);icon='clock';}
      else if(a.review?.state==='done'){label=L('Verificarea e gata: ','Review ready: ')+(a.review.by||'');icon='check';level=2;}
      else if(a.running&&acc.warn){label=acc.text;}
      if(label)hits.push({act:'agent:'+a.id,title:a.title,detail:label,icon,level,age:a.age});
    }
    const known=new Set(agents().map(a=>a.id));
    for(const r of DATA.asks||[]){
      const a=list.find(x=>x.id===r.sid);
      if(!a&&(PROJ||known.has(r.sid)))continue;
      hits.push({act:'ask:'+r.id,title:a?a.title:'Agent #'+r.sid.slice(0,6),age:DATA.now-r.t,detail:'✋ '+(r.sub?subName(a,r)+' · ':'')+(r.kind==='approval'?L('Cere permisiunea · răspunde aici','Asks for permission · answer here'):L('Te întreabă · răspunde aici','Asks you · answer here')),icon:'alert',level:-1});
    }
    for(const p of DATA.profiles||[]){
      if(p.paused||PROJ&&!list.some(a=>a.profile===p.name||a.cwd===p.folder))continue;
      if(p.left!=null&&p.left<=p.reserve)hits.push({act:'router',title:p.name,detail:`${Math.round(p.left)}% ${L('rămas','left')} · ${L('rezervă','reserve')} ${p.reserve}%`,icon:'bolt',level:1});
      else if(p.account?.kind==='off')hits.push({act:'router',title:p.name,detail:L('Autentificare necesară','Sign-in needed'),icon:'alert',level:1});
    }
    for(const t of tasks()){
      const a=t.state==='doing'&&list.find(x=>x.id===t.agent);
      if(a&&!a.asks&&['waiting','sleeping'].includes(a.status)&&a.mtime>t.updated)
        hits.push({act:'task:'+t.id,title:t.title,detail:a.title+' '+L('s-a oprit. E gata sarcina?','has stopped. Is the task done?'),icon:'board',level:2});
    }
    for(const t of tasks())if(t.state==='review'&&(!PROJ||t.project===PROJ))hits.push({act:'task:'+t.id,title:t.title,detail:L('Verifică sarcina','Review task'),icon:'board',level:2});
    return hits.sort((a,b)=>a.level-b.level||(b.age||0)-(a.age||0));
  }
  function navigation(n){
    const names=pages();
    const nav=Object.keys(names).map(k=>button('page:'+k,i(k)+names[k]+(k==='inbox'&&n?`<b>${n}</b>`:''),'s-nav '+(page===k||k==='agents'&&page==='agent'?'chosen':''),names[k])).join('');
    field('#s-side',`<div class="s-brand">${bee}<strong>BuzzzHub</strong></div>
      <div class="s-mini">${L('Spațiu de lucru','Workspace')}</div>${nav}
      <div class="s-mini s-project-head">${L('Proiecte','Projects')}${button('project-new',i('plus',15),'',L('Proiect nou','New project'))}</div>
      <div class="s-projects" data-scroll>
        ${button('all',i('folder')+L('Toate proiectele','All projects'),'s-nav '+(!PROJ?'scope':''))}
        ${DATA.projects.map((p,k)=>button('project:'+k,`<i style="background:${/^#[0-9a-f]{6}$/i.test(p.color)?p.color:'#9188dd'}"></i><span>${e(projName(p.name))}</span><small>${p.agents.length}</small>`,'s-nav '+(p.name===PROJ?'scope':''),projName(p.name))).join('')}
      </div>
      <div class="s-base">${button('local',i('chat')+L('Asistent local','Local assistant')+'<small>Ollama</small>','s-nav','Ollama')}
      ${button('hive',i('classic')+L('Stupul · vedere 3D','The Hive · 3D view'),'s-nav','Hive')}
      <div class="s-bottom">${button('lang',LANG.toUpperCase(),'','RO / EN')}${button('theme',i('sun'),' ',L('Schimbă tema','Theme'))}${button('options',i('more',20),'',L('Opțiuni','Options'))}</div></div>`);
    field('#s-top',`<div class="s-crumb">${button('menu',i('menu'),'s-menu',L('Meniu','Menu'))}${page!=='home'||PROJ?button('back',`<span style="display:inline-flex;transform:rotate(180deg)">${i('right',16)}</span>`,'s-back',L('Înapoi','Back')):''}${i('folder',16)}<span>${e(PROJ?projName(PROJ):L('Toate proiectele','All projects'))}</span>${i('right',13)}<b>${page==='agent'?e(agents().find(a=>a.id===AGENT)?.title||''):names[page]}</b></div>
      ${button('search',i('search')+`<span>${L('Caută sau execută…','Search or run a command…')}</span><kbd>Ctrl K</kbd>`,'s-search','Ctrl K')}
      <span class="s-live">${dot(stale?'#e46565':undefined)}${stale?'Offline':'Live'}</span>
      ${button('router',i('route')+L('Orchestrator','Router'),'s-button')}`);
  }
  function heading(title,sub,extra=''){
    return `<div class="s-heading"><div><h1>${e(title)}</h1><p>${e(sub)}</p></div><div class="s-actions">${extra}</div></div>`;
  }
  const empty=txt=>`<div class="s-empty">${e(txt)}</div>`;
  const head=(title,act='',label='')=>`<div class="s-head"><h2>${title}</h2>${act?button(act,label+i('arrow',15),'s-link'):''}</div>`;
  const metric=(icon,label,val,act,color)=>button(act,`<div class="s-meter-top"><span style="color:${color}">${i(icon,18)}</span>${label}</div><strong>${val}</strong>${i('right',15)}`,'s-metric');
  function queue(hits,max){
    return `<section class="s-card">${head(L('De verificat','Needs attention')+` <span class="s-num">${hits.length}</span>`,max?'page:inbox':'',L('Vezi tot','View all'))}
      ${hits.length?hits.slice(0,max||hits.length).map(x=>button(x.act,`<span class="s-reason lev${x.level}">${i(x.icon)}</span><span class="s-copy"><b>${e(x.title)}</b><small>${e(x.detail)}</small></span>${i('right',16)}`,'s-issue',x.title+' · '+x.detail)).join(''):empty(L('Nu sunt blocaje sau decizii în așteptare.','No pending decisions or blockers.'))}</section>`;
  }
  function chart(list){
    const kind=a=>isOther(a)?2:a.engine==='codex'?1:0,names=['Claude','Codex',L('Alte programe','Other programs')];
    const all=Array.from({length:24},(_,j)=>list.reduce((v,a)=>{v[kind(a)]+=a.usage?.spark?.[j]||0;return v;},[0,0,0]));
    const shown=[0,1,2].filter(k=>k<2||all.some(r=>r[2])),bins=all.map(r=>shown.map(k=>r[k]));
    const max=Math.max(1,...bins.map(r=>r.reduce((a,b)=>a+b))),now=DATA.now||Date.now()/1000;
    const legend=shown.map(k=>`<span>${dot(['var(--s-purple)','var(--s-cyan)','var(--s-gold)'][k])}${names[k]} <b>${fmtTok(bins.reduce((v,r)=>v+r[k],0))}</b></span>`).join('');
    return `<section class="s-card s-chart">${head(L('Consum de tokeni','Token usage'),page==='chart'?'classic-usage':'page:chart',L('Detalii','Details'))}
      <div class="s-legend">${legend}<span>24 h</span></div>
      <div class="s-plot">${[1,.5,0].map(n=>`<div class="s-gridline" style="top:${(1-n)*100}%"><span>${fmtTok(max===1?0:max*n)}</span></div>`).join('')}
      ${bins.map((r,k)=>{const hour=time(Math.floor((now-(23-k)*3600)/3600)*3600);return `<button data-act="hour:${k}" class="s-bar" aria-label="${hour} ${r.map((v,n)=>names[n]+' '+v).join(', ')}">${r.map(v=>`<div style="height:${100*v/max}%"></div>`).join('')}<span>${hour}${r.map((v,n)=>`<br>${names[n]} ${fmtTok(v)}`).join('')}</span><small>${k%4===0||k===23?hour:''}</small></button>`;}).join('')}</div></section>`;
  }
  let refreshing=false;
  async function refreshLimits(){
    if(refreshing)return;
    refreshing=true;paint();
    try{
      const r=await manage({op:'refresh_limits'});
      await load();
      toast({ok:r.ok,info:r.busy?L('Actualizare în curs','Refresh in progress'):
        r.ok?L('Conturi actualizate','Accounts refreshed')+' '+r.updated+'/'+r.total:
        L('Limitele nu au putut fi actualizate','Could not refresh limits')});
    }finally{refreshing=false;paint();}
  }
  function accounts(){                 // the cards are filled in by updateMe(), so that a form being written is not redrawn
    return `<div id="me-list"></div><div class="s-actions" style="margin:16px 0 8px;flex-wrap:wrap">${button('refreshLimits',i('refresh',15)+L('Citește limitele acum','Read the limits now'),'s-button')}
      ${DATA.remote?'':button('me-add',i('plus',15)+L('Adaugă cont Claude sau ChatGPT','Add a Claude or ChatGPT account'),'s-button')}${button('me-programs',i('stack',15)+L('Alte programe și modele','Other programs and models'),'s-button')}</div>
      <div class="s-foot">${L('Limitele vin de la programul oficial al fiecărui cont, la circa 5 minute, fără tokeni. Costul și data plății le scrii tu și rămân pe calculatorul acesta.','The limits come from the official program of each account, about every 5 minutes, with no tokens. You write the price and the payment date, and they stay on this computer.')}</div>`;
  }
  function capacity(){
    const label=refreshing?L('Se actualizează…','Refreshing…'):L('Actualizează limitele','Refresh limits');
    const refresh=`<button class="s-link s-refresh" data-act="refreshLimits" aria-label="${label}" title="${label}" ${refreshing?'disabled':''}>${i('refresh',15)}</button>`;
    return `<section class="s-card">${head(L('Limite conturi','Account limits')+refresh,'page:route',L('Toate','View all'))}
      ${(DATA.profiles||[]).map((p,k)=>`<div class="s-account"><div class="s-line">${brand(p)}<span class="s-copy"><b>${e(p.name)}</b><small>${e(loginLabel(p))}</small></span>${button('router',i('route',16),'s-link',L('Configurare','Configure'))}</div>
      ${(p.windows?.monthly&&!p.windows.primary&&!p.windows.secondary?['monthly']:['primary','secondary']).map(key=>{const w=p.windows?.[key],label={primary:L('5 ore','5 hours'),secondary:L('7 zile','7 days'),monthly:L('30 zile','30 days')}[key];return `<div class="s-gauge"><span>${label}</span><div class="${w?'':'s-missing'}"><i style="width:${w?w.used:0}%;background:${w?.used>=90?'var(--s-red)':w?.used>=70?'var(--s-gold)':'var(--s-cyan)'}"></i></div><b>${w?Math.round(w.used)+'%'+(w.stale?'*':''):'—'}</b></div>`;}).join('')}</div>`).join('')||empty(L('Niciun profil disponibil','No profiles available'))}
      <div class="s-foot">${L('Consum · * raport vechi · — fără date','Used · * stale report · — unavailable')}</div></section>`;
  }
  function modelLine(a){
    const format=p=>[p.model||L('Model necunoscut','Unknown model'),p.effort||L('efort necunoscut','unknown effort')].join(' · ');
    const current=format(a);
    const next=a.pending&&format({...a,...a.pending});
    return `<small class="s-model">${e(current)}</small>`+
      (next&&next!==current?`<small class="s-model s-next">${L('La pornire','Next start')} → ${e(next)}</small>`:'');
  }
  const opened=new Set();            // agents whose sub-agents are shown in the list
  function subs(a){
    const x=subInfo(a);if(!x.n)return '';
    const on=opened.has(a.id),top=x.list.slice(0,8);
    return button('subs:'+a.id,`${on?'▾':'▸'} ${x.text}`,'s-subs',on?L('Ascunde sub-agenții','Hide the sub-agents'):L('Arată sub-agenții','Show the sub-agents'))+
      (on?`<div class="s-sublist">${subRows(top,true)}${x.n>top.length?button('allsubs:'+a.id,L('Vezi mai mulți','See more')+i('arrow',15),'s-link'):''}</div>`:'');
  }
  function rows(list,fresh=false){
    return list.length?`<div class="s-rows">${list.map(a=>'<div class="s-arow">'+button('agent:'+a.id,`${brand(a)}<span class="s-copy"><b>${e(a.title)}</b><small>${e(projName(a.project))} · ${e(a.profile||a.engine)}</small>${modelLine(a)}</span>${tag(a)}${gauge(a)}<span class="s-rnum">${fresh?(a.usage?.day?.fresh==null?'—':fmtTok(a.usage.day.fresh)):fmtTok(a.usage?.day?.tok||0)}<small>${fresh?L('noi · 24 h','new · 24h'):'24 h'}</small></span>${i('right',14)}`,'s-agent',a.title+' · '+agentAccount(a).text+' · '+activity(a))+subs(a)+'</div>').join('')}</div>`:empty(L('Niciun agent în această selecție.','No agents in this selection.'));}
  const spents={};                                       // project ('' = all side by side) -> {at, d}: asked only while its card is shown
  let spanBy=['day','week','month'].includes(store.get('spentBy'))?store.get('spentBy'):'day';
  const both=v=>v[0]+v[1];
  function spentData(){
    const key=PROJ||'',g=spents[key]||(spents[key]={at:0});
    if(Date.now()-g.at>60000){
      g.at=Date.now();
      fetch('/api/spent'+(PROJ?'?project='+encodeURIComponent(PROJ):''),{cache:'no-store'}).then(r=>r.ok?r.json():null)
        .then(r=>{if(r?.ok)g.d=r;else g.off=true;if((PROJ||'')===key&&(page==='home'||page==='chart'))paint();}).catch(()=>{g.off=true;});
    }
    return g;
  }
  const calendar=(day,opt)=>new Date(day+'T12:00:00').toLocaleDateString(LANG==='ro'?'ro-RO':'en-GB',opt);
  function spentBins(d){                                 // the last 30 days, 12 weeks (from Monday) or 12 months, with the empty ones
    const iso=x=>`${x.getFullYear()}-${String(x.getMonth()+1).padStart(2,'0')}-${String(x.getDate()).padStart(2,'0')}`;
    const start=day=>{const x=new Date(day+'T12:00:00');if(spanBy==='week')x.setDate(x.getDate()-(x.getDay()+6)%7);if(spanBy==='month')x.setDate(1);return x;};
    const bins=new Map(),at=start(d.today);
    for(let n=spanBy==='day'?30:12;n--;){bins.set(iso(at),[0,0,0]);spanBy==='month'?at.setMonth(at.getMonth()-1):at.setDate(at.getDate()-(spanBy==='week'?7:1));}
    for(const [day,v] of Object.entries(d.days)){const b=bins.get(iso(start(day)));if(b)v.forEach((x,k)=>b[k]+=x);}
    return [...bins].reverse();
  }
  function spent(){
    const g=spentData(),d=g.d,title=L('Tokeni consumați de proiect','Tokens used by the project');
    if(!d)return `<section class="s-card">${head(title)}${empty(g.off?L('Nu am putut citi consumul. Dacă ai actualizat BuzzzHub, repornește-l.','The usage could not be read. If you have just updated BuzzzHub, restart it.'):L('Se adună…','Adding up…'))}</section>`;
    if(!d.first)return `<section class="s-card">${head(title)}${empty(L('Încă nimic.','Nothing yet.'))}</section>`;
    const bins=spentBins(d),max=Math.max(1,...bins.map(([,v])=>both(v))),every=spanBy==='day'?7:spanBy==='week'?3:2,all=both(d.total);
    const name=day=>spanBy==='month'?calendar(day,{month:'short'}):calendar(day,{day:'numeric',month:'short'});
    const tile=(label,v)=>`<div><small>${label}</small><strong>${fmtTok(both(v))}</strong><small>${fmtTok(v[0])} ${L('noi','new')}</small></div>`;
    return `<section class="s-card s-spent">${head(title)}
      <div class="s-sums">${tile(L('Azi','Today'),d.today_sum)}${tile(L('7 zile','7 days'),d.week)}${tile(L('Luna asta','This month'),d.month)}${tile('Total',d.total)}</div>
      <div class="s-chips">${[['day',L('Zile','Days')],['week',L('Săptămâni','Weeks')],['month',L('Luni','Months')]].map(([k,v])=>button('spent-by:'+k,v,spanBy===k?'chosen':'')).join('')}</div>
      <div class="s-plot">${[1,.5,0].map(n=>`<div class="s-gridline" style="top:${(1-n)*100}%"><span>${fmtTok(max===1?0:max*n)}</span></div>`).join('')}
      ${bins.map(([day,v],k)=>`<button class="s-bar" aria-label="${name(day)} ${fmtTok(both(v))}"><div style="height:${100*both(v)/max}%"></div><span>${name(day)}<br>${fmtTok(both(v))} · ${fmtTok(v[0])} ${L('noi','new')}</span><small>${(bins.length-1-k)%every===0?name(day):''}</small></button>`).join('')}</div>
      ${d.agents.map(a=>{const body=`<span class="s-copy"><b>${e(a.title||L('Agent care nu mai e pe disc','Agent no longer on disk')+' · '+a.sid.slice(0,6))}</b><small>${fmtTok(both(a.sum))} · ${all?Math.round(100*both(a.sum)/all):0}%</small></span>`;return agents().some(x=>x.id===a.sid)?button('agent:'+a.sid,body+i('right',14),'s-issue',a.title||''):`<div class="s-issue s-event">${body}</div>`;}).join('')}
      <p class="s-foot">${L('Din ','Since ')}${calendar(d.first,{day:'numeric',month:'long',year:'numeric'})}, ${d.n} ${L(d.n===1?'agent':'agenți',d.n===1?'agent':'agents')}. ${L('Totalul include contextul recitit din cache la fiecare pas, care e mult mai ieftin; „noi” sunt restul.','The total includes the context read again from the cache at every step, which is much cheaper; “new” is the rest.')}
      ${d.total[2]?L('La prețul public al API-ului, partea Claude ar fi cam ','At the public API price the Claude part would be about ')+fmtUsd(d.total[2])+L('. E doar o comparație: abonamentul nu se plătește pe tokeni.','. Only a comparison: a subscription is not paid per token.'):''}</p></section>`;
  }
  function spentAll(){
    const g=spentData(),d=g.d;
    if(!d?.projects?.length)return '';
    return `<section class="s-card s-spent">${head(L('Tokeni pe proiect · din ','Tokens per project · since ')+calendar(d.first,{day:'numeric',month:'short',year:'numeric'}))}
      <div class="s-table" role="table"><div role="row"><span role="columnheader">${L('Proiect','Project')}</span>${[L('7 zile','7 days'),L('Luna asta','This month'),'Total'].map(x=>`<span role="columnheader">${x}</span>`).join('')}</div>
      ${d.projects.map(p=>{const k=projects().indexOf(p.name);return `<div role="row"><span role="cell">${k<0?e(projName(p.name)):button('project:'+k,e(projName(p.name)),'s-link')}</span>${[p.week,p.month,p.total].map(v=>`<span role="cell">${fmtTok(both(v))}</span>`).join('')}</div>`;}).join('')}</div>
      <p class="s-foot">${L('Cu tot cu contextul recitit din cache. Apasă un proiect pentru zile, săptămâni și luni.','Including the context read again from the cache. Open a project for days, weeks and months.')}</p></section>`;
  }
  function efficiency(){
    const projects=DATA.projects.map((p,k)=>{
      let fresh=0,cache=0,unknown=0,loops=0;
      for(const a of p.agents){
        const d=a.usage?.day;
        if(d?.tok && d.fresh==null)unknown+=d.tok;
        fresh+=d?.fresh||0;cache+=d?.cached||0;
        if(a.usage?.minute?.loop)loops++;
      }
      return {p,k,fresh,cache,unknown,loops};
    }).filter(x=>!PROJ||x.p.name===PROJ).sort((a,b)=>b.loops-a.loops||b.fresh-a.fresh);
    return `<section class="s-card">${head(L('Eficiență pe proiect · 24 h','Project efficiency · 24h'))}
      ${projects.map(({p,k,fresh,cache,unknown,loops})=>button('focus:'+k,`<b>${e(projName(p.name))}</b>
      <span>${fmtTok(fresh)} ${L('noi','new')} · ${fmtTok(cache)} cache${unknown?' · '+fmtTok(unknown)+L(' fără detalii',' unclassified'):''}</span>
      <span>${loops?'⚠ '+loops+L(' în buclă',' looping'):L('Detalii','Details')} →</span>`,'s-auto-row')).join('')}
      ${DATA.hub_usage?.msgs?`<p class="s-foot">🐝 ${L('BuzzzHub însuși, pentru mesajele duse agenților porniți','BuzzzHub itself, for messages carried to running agents')} (${L('ultimele','last')} ${e($('#days').value)} ${L('zile','days')}): ${DATA.hub_usage.msgs} ${L('mesaje','messages')} · ${fmtTok(DATA.hub_usage.tok)} ${L('tokeni','tokens')} Haiku · ≈ ${fmtUsd(DATA.hub_usage.cost)}. ${L('Restul aplicației nu folosește tokeni.','Watching uses no tokens.')}</p>`:''}
      <p class="s-foot">${L('Tokenii noi includ scrierile în cache. Verifică întâi buclele și agenții cu multe intrări noi.','New tokens include cache writes. Review loops and high fresh input first.')}</p></section>`;
  }
  function mcpPanel(){
    if(!DATA.mcp?.length)return '';
    return `<section class="s-card">${head('MCP · '+L('Acces la instrumente','Tool access'))}
      <p class="s-foot">${L('Comutatoarele controlează accesul prin BuzzzHub. Reconectează clientul după activare.','Switches control access through BuzzzHub. Reconnect the client after enabling.')}</p>
      ${DATA.mcp.map(r=>`<div class="s-auto-row"><b>${e(r.server)} · ${e(r.client)}</b>
        <span>${r.checked?(r.ok?r.tools.length+L(' instrumente',' tools'):L('Eroare','Error')):L('Neverificat','Not checked')} · ${r.calls} / 24h</span>
        ${button('mcp:'+r.client+':'+r.server+':'+Number(!r.enabled),r.enabled?L('Dezactivează','Disable'):L('Activează','Enable'),'s-button')}</div>`).join('')}</section>`;
  }
  function schedPanel(){
    const list=DATA.schedules||[];
    const stamp=t=>new Date(t*1000).toLocaleString(LANG==='ro'?'ro-RO':'en-GB',{weekday:'short',hour:'2-digit',minute:'2-digit'});
    return `<section class="s-card">${head('⏰ '+L('Sarcini programate','Scheduled tasks'),'sched',L('Gestionează','Manage'))}
      ${list.map(s=>{const last=(s.runs||[]).slice(-1)[0];
        return `<div class="s-auto-row"><b>${s.on?'':'⏸ '}${e(s.name)}</b><span>${schedWhen(s)} · ${e(s.project||L('fără proiect','no project'))}</span>
        <span>${last?dot(last.ok?'var(--s-cyan)':'var(--s-red)')+' '+stamp(last.t)+(last.ok?'':' · '+e(last.msg)):s.next?L('următoarea: ','next: ')+stamp(s.next):'—'}</span></div>`;}).join('')
        ||empty(L('Nicio sarcină programată. Un agent pornește singur la ora aleasă, cu fișa proiectului, pe contul cu cea mai multă limită.','No scheduled tasks. An agent starts by itself at the chosen time, with the project card, on the account with the most limit left.'))}
      <div style="margin:10px 0 6px">${button('sched-new',i('plus')+L('Sarcină programată','Scheduled task'),'s-button')}</div></section>`;
  }
  function phonePanel(){
    const p=DATA.phone;
    if(!p)return '';
    return `<section class="s-card">${head('📱 '+L('Telefon','Phone'),'phone',L('Gestionează','Manage'))}
      <div class="s-event">${dot(p.on?'var(--s-cyan)':'var(--s-gold)')} ${p.on?L('Acces pornit · ','Access on · ')+e(p.host)+' · '+p.devices.length+L(' conectate',' connected'):L('Acces oprit','Access off')}</div>
      <p class="s-foot">${L('Vezi agenții și scrie-le de pe telefon, prin rețeaua ta privată Tailscale.','See your agents and write to them from your phone, through your private Tailscale network.')}</p>
      <div class="s-event">${dot(DATA.ask_windows?'var(--s-cyan)':'var(--s-gold)')} ${DATA.ask_windows?L('Aprobări din terminal: pornite','Approvals from terminals: on'):L('Aprobări din terminal: oprite','Approvals from terminals: off')}</div>
      <div style="margin:10px 0 6px">${button('ask-windows',L('Aprobări din terminal','Approvals from terminals'),'s-button')}</div></section>`;
  }
  // n8n and its Telegram bot: shown while n8n runs, or when you ask for them in the options
  const n8n=()=>store.get('n8n')?store.get('n8n')==='1':!!DATA.automation?.online;
  function automations(){
    const a=DATA.automation||{},events=a.events||[];
    const stamp=t=>t?new Date(t*1000).toLocaleString(LANG==='ro'?'ro-RO':'en-GB'):'—';
    const names={burn:L('Consum rapid','Token spike'),loop:L('Erori repetate','Repeated errors'),quota:L('Limită cont','Account quota')};
    const online=a.checked&&DATA.now-a.checked<75&&a.online;
    return heading(L('Automatizări','Automations'),L('Toate proiectele · verificări locale fără tokeni AI','All projects · local checks without AI tokens'),button('page:chart',i('chart')+L('Eficiență','Efficiency'),'s-button'))+
    (n8n()?`<div class="s-stack"><section class="s-card">${head('BuzzzHub → n8n','page:inbox',L('Alerte','Alerts'))}
    <div class="s-event">${dot(online?'var(--s-cyan)':'var(--s-gold)')} n8n · ${!a.checked?L('Neverificat','Not checked'):online?L('Disponibil','Online'):L('Indisponibil','Offline')} · ${stamp(a.checked)}</div>
    <div class="s-event">Webhook · ${a.configured?L('Configurat','Configured'):L('Neconfirmat','Unverified')}</div>
    <p class="s-foot">${L('Acceptarea de către n8n nu confirmă livrarea în Telegram.','Acceptance by n8n does not confirm Telegram delivery.')}</p></section>
    <section class="s-card">${head(L('Comenzi Telegram','Telegram commands'),'page:board',L('Sarcini','Tasks'))}
    <div class="s-event">${dot(a.bot?'var(--s-cyan)':'var(--s-gold)')} ${a.bot?L('Bot conectat','Bot connected'):L('Conexiune neconfirmată','Connection unconfirmed')} · ${a.enabled?L('Comenzi activate','Commands enabled'):L('Comenzi inactive','Commands disabled')}</div>
    <div class="s-event">/status · /limite · /proiecte · /raport</div>
    <div class="s-event">/task · ${L('Creează o sarcină de verificat','Create a task for review')}</div>
    <p class="s-foot">${L('Comenzile necesită conexiunea botului. Sarcinile nu pornesc agenți automat.','Commands require a connected bot. Tasks do not start agents automatically.')}</p></section></div>`:'')+schedPanel()+phonePanel()+mcpPanel()+(n8n()?`<section class="s-card">${head(L('Activitate recentă','Recent activity'))}
    ${events.map(r=>`<div class="s-auto-row"><b>${e(names[r.kind]||'/'+r.kind)}</b><span>${stamp(r.at)}</span><span>${dot(r.ok?'var(--s-cyan)':'var(--s-red)')} ${r.ok?(names[r.kind]?L('Acceptată de n8n','Accepted by n8n'):L('Procesată','Processed')):L('Eșuată','Failed')}</span></div>`).join('')||empty(L('Nu există încă evenimente înregistrate.','No events recorded yet.'))}</section>`:'');
  }
  function content(){
    const list=scope(), hits=issues(list), items=tasks().filter(t=>!PROJ||t.project===PROJ);
    const order=['stuck','working','waiting','sleeping'];
    list.sort((a,b)=>order.indexOf(a.status)-order.indexOf(b.status)||a.age-b.age);
    const c=counts(list),names=pages();
    navigation(hits.length);
    const newTask=button('task-new',i('plus')+L('Sarcină nouă','New task'),'s-primary');
    const newAgent=button('agent-new',i('agents')+L('Agent nou','New agent'),'s-button');
    const headingText=PROJ?projName(PROJ):names[page];
    const sub=PROJ?names[page]+' · '+list.length+L(' agenți',' agents'):DATA.projects.length+L(' proiecte',' projects')+'  /  '+list.length+L(' agenți',' agents');
    const edit=PROJ&&PROJ!=='@other'?button('edit',i('edit'),'s-button',L('Editează proiect','Edit project'))+button('pmsg',i('chat')+L('Mesaj','Message'),'s-button',L('Mesaj către proiect','Message the project')):'';
    const title=heading(headingText,sub,edit+(['home','inbox','agents'].includes(page)?button('listen','🔊 '+L('Ascultă','Listen'),'s-button',L('Ascultă progresul agenților','Listen to the progress of the agents')):'')+(page==='home'||page==='inbox'?button('briefing',i('pulse')+L('Rezumat live','Live briefing'),'s-button'):newAgent)+newTask);
    const stats=`<div class="s-metrics">${metric('pulse',L('În lucru','Working'),c.working,'filter:working','var(--s-cyan)')}${metric('inbox',L('De verificat','Needs attention'),hits.length,'page:inbox','var(--s-gold)')}${metric('board',L('Sarcini deschise','Open tasks'),items.filter(t=>t.state!=='done').length,'page:board','var(--s-purple)')}${metric('bolt',L('Tokeni · 24 h','Tokens · 24h'),fmtTok(list.reduce((v,a)=>v+(a.usage?.day?.tok||0),0)),'page:chart','var(--s-blue)')}</div>`;
    if(page==='automation')return automations();
    const busy=list.filter(a=>a.status==='working');
    if(page==='home')return title+stats+`<div class="s-stack"><div>${queue(hits,5)}${done(list)}${PROJ?repo()+spent():''}<section class="s-card">${head(L('Lucrează acum','Working now'),'page:agents',L('Toți agenții','All agents'))}${busy.length?rows(busy.slice(0,8)):empty(L('Niciun agent nu lucrează acum.','No agent is working now.'))}</section></div><div>${chart(list)}${capacity()}</div></div>`;
    if(page==='board')return title+board(items);
    if(page==='route')return heading(names.route,L('Planuri, limite, costuri și plăți','Plans, limits, prices and payments'))+accounts();
    if(page==='inbox')return title+queue(hits)+`<section class="s-card">${head(L('Istoric global','Global history'),'router',L('Setări alerte','Alert settings'))}${(DATA.alerts?.history||[]).map(a=>`<div class="s-event">${time(a.at)} · ${e(alertText(a))}</div>`).join('')||empty(L('Nicio alertă recentă.','No recent alerts.'))}</section>`;
    if(page==='chart')return title+stats+(PROJ?spent():spentAll())+efficiency()+chart(list)+`<section class="s-card">${head(L('Tokeni noi pe agent · 24 h','Fresh tokens per agent · 24h'))}${rows(list.sort((a,b)=>(b.usage?.day?.fresh??-1)-(a.usage?.day?.fresh??-1)),true)}</section>`;
    return title+`<section class="s-card"><div class="s-chips">${Object.entries({all:L('Toți','All'),...states()}).map(([k,v])=>button('filter:'+k,v+' '+(k==='all'?list.length:c[k]),filter===k?'chosen':'')).join('')}</div>${rows(list.filter(a=>filter==='all'||a.status===filter))}</section>`;
  }

  function board(items){
    if(DATA.tasks===null)return empty(L('Fișierul de sarcini nu poate fi citit.','Task storage unavailable.'));
    return `<div class="s-board" data-scroll>${Object.entries(stages()).map(([k,name],index)=>{
      const col=items.filter(t=>t.state===k).sort((a,b)=>a.priority.localeCompare(b.priority)||b.updated-a.updated);
      return `<section class="s-lane"><div class="s-head">${dot(['#9299ac','var(--s-blue)','var(--s-gold)','var(--s-cyan)'][index])}<h2>${name} · ${col.length}</h2>${button('new:'+k,i('plus'),'s-link',L('Adaugă','Add'))}</div>
        ${col.map(t=>{const a=agents().find(x=>x.id===t.agent);return `<article class="s-ticket">${button('task:'+t.id,`<small>${t.priority==='high'?'↑ '+L('Prioritar','High')+' · ':''}${e(t.project?projName(t.project):'Inbox')}</small><b>${e(t.title)}</b><span>${e(short(t.body,100))}</span>`,'s-ticket-main')}
        <div class="s-actions">${button('draft:'+t.id,i('chat',14)+e(short(a?.title||L('Atribuie','Assign'),18)),'s-link',L('Pregătește mesaj','Prepare message'))}
        ${index<3?button('next:'+t.id,i('arrow',15),'s-link',Object.values(stages())[index+1]):''}</div></article>`;}).join('')||button('new:'+k,i('plus')+L('Adaugă sarcină','Add task'),'s-add')}</section>`;
    }).join('')}</div>`;
  }
  async function persist(data){
    const res=await manage({op:'board',...data});
    if(res.ok){DATA.tasks=[...tasks().filter(t=>t.id!==res.task.id),res.task];paint();}
    return {ok:res.ok,info:res.ok?L('Sarcină salvată','Task saved'):res.error==='conflict'?L('Sarcina a fost modificată. Redeschide-o înainte de salvare.','Task changed. Reopen before saving.'):L('Verifică titlul și stocarea locală.','Check title and storage.')};
  }
  function editor(task={}){
    const project=task.project??PROJ??'';
    const opts=(map,value)=>Object.entries(map).map(([k,v])=>`<option value="${e(k)}" ${value===k?'selected':''}>${e(v)}</option>`).join('');
    const form=modal(task.id?L('Editează sarcina','Edit task'):L('Sarcină nouă','New task'),`
      <label>${L('Titlu','Title')}</label><input id="st-title" maxlength="140" value="${e(task.title)}">
      <label>${L('Obiectiv și criterii de verificare','Goal and acceptance criteria')}</label><textarea rows="5" id="st-body" maxlength="20000">${e(task.body)}</textarea>
      <label>${L('Proiect','Project')}</label><select id="st-project">${opts(Object.fromEntries(['',...new Set([...projects(),project])].map(p=>[p,p?projName(p):L('Fără proiect','Unassigned')])),project)}</select>
      <label>Agent</label><select id="st-agent"></select>
      <div class="s-pair"><div><label>${L('Stare','Status')}</label><select id="st-state">${opts(stages(),task.state||'todo')}</select></div>
      <div><label>${L('Prioritate','Priority')}</label><select id="st-priority">${opts({normal:L('Normală','Normal'),high:L('Ridicată','High')},task.priority)}</select></div></div>
      <p class="note">${L('Salvarea nu trimite mesaje. Starea sarcinii se schimbă manual.','Saving does not send messages. Update progress manually.')}</p>`,
      m=>persist({id:task.id,revision:task.revision,...Object.fromEntries(['title','body','project','agent','state','priority'].map(k=>[k,val(m,'st-'+k)]))}));
    const picker=form.querySelector('#st-project');
    picker.onchange=()=>{
      const available=agents().filter(a=>!a.wsl&&(!picker.value||a.project===picker.value)).map(a=>[a.id,a.title+' · '+a.engine]);
      if(task.agent&&task.project===picker.value&&!available.some(row=>row[0]===task.agent))available.push([task.agent,L('Agent în afara perioadei','Outside time window')]);
      $('#st-agent').innerHTML=opts(Object.fromEntries([['',L('Neatribuit','Unassigned')],...available]),task.agent);
    };picker.onchange();
  }
  function openAgent(id,task,at){
    const a=agents().find(x=>x.id===id);
    if(!a)return;
    if(task&&DRAFT[id]?.trim()){toast({ok:false,info:L('Există deja o ciornă. Am păstrat-o.','Existing draft preserved.')});return;}
    if(task)DRAFT[id]=[task.title,task.body].filter(Boolean).join('\n\n');
    see(a);
    if(wide()){                                          // the page of the agent; the panel of settings closes
      if(SEL){SEL=null;$('#panel').classList.remove('open');dropLayer();}
      page='agent';AGENT=id;desk.open(id,{at});remember();return paint();
    }
    openChat(id,at);                                     // an agent is first of all a conversation
  }
  function search(){
    const m=modal(L('Căutare și comenzi','Search and commands'),`<input autocomplete="off" placeholder="${L('Proiect, agent, sarcină sau ce s-a spus…','Project, agent, task or what was said…')}"><div id="s-list"></div>`);
    const input=m.querySelector('input'), list=m.querySelector('#s-list');
    const choices=[['task-new',L('Sarcină nouă','New task'),'plus'],['agent-new',L('Agent nou','New agent'),'agents'],['router',L('Orchestrator','Router'),'route'],['local','Ollama','chat'],
      ...Object.entries(pages()).map(([k,v])=>['page:'+k,v,k]),
      ...projects().map((p,k)=>['project:'+k,projName(p),'folder']),
      ...agents().map(a=>['agent:'+a.id,a.title+' · '+projName(a.project),'agents']),
      ...tasks().map(t=>['task:'+t.id,t.title,'board'])];
    let cursor=0,timer=0,said='',asked='';
    const mark=s=>e(s).replace(/\u0001/g,'<mark>').replace(/\u0002/g,'</mark>');
    const ask=async q=>{
      let r;try{r=await(await fetch('/api/search?q='+encodeURIComponent(q),{cache:'no-store'})).json();}catch{r={ok:false};}
      if(!m.isConnected||input.value.trim()!==q)return;
      const hits=r.hits||[];
      said=`<h4 class="s-said">${L('În conversații','In conversations')}${r.reading?' · '+L('încă citesc','still reading')+` ${r.reading[0]}/${r.reading[1]}`:''}</h4>`+(hits.map(h=>
        `<button data-act="said:${e(h.sid)}@${h.t}" ${agents().some(a=>a.id===h.sid)?'':'disabled'}><span class="s-hit"><b>${e(h.title||L('Agent în afara perioadei','Agent outside the time window'))}</b> <small>${h.me?L('tu','you')+' · ':''}${new Date(h.t*1000).toLocaleDateString(LANG==='ro'?'ro-RO':'en-GB',{day:'numeric',month:'short'})} ${time(h.t)}</small><span>${mark(h.text)}</span></span></button>`).join('')
        ||`<p class="note">${r.ok===false?L('Căutarea în conversații are nevoie de BuzzzHub repornit.','Searching conversations needs BuzzzHub restarted.'):L('Nimic în conversații.','Nothing in conversations.')}</p>`);
      const at=cursor;show();cursor=0;if(at)list.querySelectorAll('button')[0]?.classList.add('focus');
      if(r.reading)timer=setTimeout(()=>ask(q),1500);
    };
    const show=()=>{const q=input.value.trim();
      list.innerHTML=(choices.filter(x=>clean(x[1]).includes(clean(q))).slice(0,said?8:40).map(([k,v,icon])=>button(k,i(icon)+e(v))).join('')||(said?'':empty(L('Niciun rezultat','No matches'))))+said;
      list.querySelector('button')?.classList.add('focus');};
    const clean=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
    input.oninput=()=>{
      cursor=0;clearTimeout(timer);
      const q=input.value.trim();
      if(q.length<3)said='';else if(q!==asked)timer=setTimeout(()=>ask(q),350);
      asked=q;show();list.scrollTop=0;
    };
    list.onclick=ev=>{const b=ev.target.closest('button');if(b){m.querySelector('[data-x]').click();act(b.dataset.act);}};
    input.onkeydown=ev=>{
      const buttons=list.querySelectorAll('button:not([disabled])');if(!buttons.length)return;
      if(ev.key==='Enter')return buttons[cursor].click();
      if(['ArrowDown','ArrowUp'].includes(ev.key)){ev.preventDefault();buttons[cursor].classList.remove('focus');cursor=(cursor+(ev.key==='ArrowDown'?1:-1)+buttons.length)%buttons.length;buttons[cursor].classList.add('focus');buttons[cursor].scrollIntoView({block:'nearest'});}
    };input.oninput();
  }
  function options(){
    const m=modal(L('Opțiuni','Options'),`<label>${L('Perioada sesiunilor','Session history')}</label><select id="st-days">${$('#days').innerHTML}</select>
      <div id="s-list">${DATA.remote?button('push',i('inbox')+L('Notificări pe acest telefon','Notifications on this phone')):''}${DATA.automation?button('n8n',i('automation')+(n8n()?L('Ascunde n8n și Telegram','Hide n8n and Telegram'):L('Arată n8n și Telegram','Show n8n and Telegram'))):''}${button('restart',i('route')+L('Repornește BuzzzHub','Restart BuzzzHub'))}${button('trash',i('folder')+L('Elemente șterse','Trash'))}${button('classic-usage',i('chart')+L('Raport detaliat','Detailed report'))}${button('classic-map',i('route')+L('Harta mesajelor','Message map'))}${button('classic-workshop',i('agents')+L('Atelier animat','Animated workshop'))}</div>`);
    $('#st-days').value=$('#days').value;
    $('#st-days').onchange=ev=>{$('#days').value=ev.target.value;$('#days').onchange();};
    m.querySelectorAll('[data-act]').forEach(b=>b.onclick=()=>{m.querySelector('[data-x]').click();act(b.dataset.act);});
  }
  function inspect(title,options,caption){
    const m=modal(e(title),`<p class="note">${e(caption)}</p><div id="s-list">${options.map(([a,label])=>button('agent:'+a.id,brand(a)+e(a.title)+' · '+e(label))).join('')||empty(L('Nu există activitate înregistrată.','No recorded activity.'))}</div>`);
    m.querySelectorAll('[data-act]').forEach(b=>b.onclick=()=>{m.querySelector('[data-x]').click();act(b.dataset.act);});
  }
  function briefing(){
    const list=scope(),hits=issues(list),open=tasks().filter(t=>t.state!=='done'&&(!PROJ||t.project===PROJ));
    const top=list.slice().sort((a,b)=>(b.usage?.day?.tok||0)-(a.usage?.day?.tok||0))[0];
    const facts=[(PROJ?projName(PROJ):L('Toate proiectele','All projects'))+' · '+time(DATA.now),
      list.length+L(' agenți, ',' agents, ')+counts(list).working+L(' în lucru.',' working.'),
      hits.length+L(' situații de verificat.',' items needing attention.'),
      ...hits.slice(0,6).map(x=>'• '+x.title+' — '+x.detail),
      open.length+L(' sarcini deschise, ',' open tasks, ')+open.filter(t=>!t.agent).length+L(' neatribuite.',' unassigned.'),
      ...open.slice().sort((a,b)=>a.priority.localeCompare(b.priority)).slice(0,4).map(t=>'• '+t.title+' · '+stages()[t.state])];
    if(top?.usage?.day?.tok)facts.push(L('Cel mai mare consum în 24 h · ','Highest 24h usage · ')+top.title+' · '+fmtTok(top.usage.day.tok));
    const m=modal(L('Rezumat live','Live briefing'),`<div class="s-summary">${e(facts.join('\n'))}</div>
      <p class="note">${L('Calculat local, fără tokeni. Verifică textul înainte de trimitere.','Calculated locally without tokens. Review before sending.')}</p>
      <div id="s-list">${button('ask',i('chat')+L('Pregătește planul în Ollama','Draft a plan in Ollama'))}${button('track',i('board')+L('Creează sarcină din rezumat','Create task from briefing'))}</div>`);
    m.querySelector('[data-act=track]').onclick=()=>{m.querySelector('[data-x]').click();editor({body:facts.join('\n').slice(0,20000)});};
    m.querySelector('[data-act=ask]').onclick=()=>{
      m.querySelector('[data-x]').click();$('#local-ai').click();
      const box=$('#lc-text');
      if(!box||box.value.trim()){toast({ok:false,info:L('Ciorna existentă a fost păstrată.','Existing draft preserved.')});return;}
      box.value=(L('Propune următorii trei pași, în ordinea riscului. Folosește doar informațiile de mai jos.','Prioritize the next three steps using only the facts below.')+'\n'+facts.join('\n')).slice(0,5000);
      box.oninput();box.focus();
    };
  }
  function act(code){
    if(code==='refreshLimits')return refreshLimits();
    if(code.startsWith('mcp:')){
      const [,client,server,on]=code.split(':');
      return manage({op:'mcp_toggle',client,server,enabled:on==='1'}).then(r=>r.ok?load():toast({ok:false,info:L('Modificare eșuată','Change failed')}));
    }
    const [key,arg]=code.split(':'),task=tasks().find(t=>t.id===arg);
    if(key==='menu'){shell.classList.toggle('menu');return;}
    shell.classList.remove('menu');
    if(key==='dismiss'){SEL=null;$('#panel').classList.remove('open');dropLayer();return;}
    if(key==='back')return history.state?.depth>0?history.back():act('page:home');
    if(DATA.remote&&(['local','trash','edit'].includes(key)||key.startsWith('classic')))return toast({ok:false,msg:'phone_no',p:{}});
    if(key==='spent-by'){spanBy=arg;store.set('spentBy',arg);return paint();}
    if(key==='listen')return listenTo(PROJ?{project:PROJ}:{},PROJ?projName(PROJ):L('Progresul agenților','Progress of the agents'));
    if(key==='router')return DATA.remote?act('page:route'):$('#router').click();
    if(key==='me-add'){$('#router').click();return editProfile(null);}
    if(key==='me-programs')return programsModal();
    if(key==='phone')return phoneSettings();
    if(key==='ask-windows')return askWindows();
    if(key==='local')return $('#local-ai').click();
    if(key==='briefing')return briefing();
    if(key==='sched')return schedList();
    if(key==='ask')return askModal(arg);
    if(key==='pmsg')return projectMessage(PROJ);
    if(key==='sched-new')return schedForm();
    if(key==='hour'){
      const k=Number(arg),ts=Math.floor(DATA.now/3600-23+k)*3600;
      const series=scope().map(a=>[a,a.usage?.spark?.[k]||0]).filter(x=>x[1]).sort((a,b)=>b[1]-a[1]);
      const total=series.reduce((s,x)=>s+x[1],0);
      return inspect(time(ts)+' – '+time(Math.min(ts+3600,DATA.now)),series.map(([a,n])=>[a,fmtTok(n)+' · '+Math.round(100*n/total)+'%']),fmtTok(total)+L(' tokeni, inclusiv citirile din cache',' tokens, including cache reads'));
    }
    if(key==='overlap'){
      const o=(DATA.overlaps||[])[Number(arg)];
      if(!o)return;
      return inspect(o.file.split(/[\\/]/).pop(),o.agents.map(x=>[agents().find(a=>a.id===x.sid),ago(DATA.now-x.t)]).filter(x=>x[0]).map(([a,when])=>[a,when+(a.branch?' · '+a.branch:'')]),
        o.file+' · '+L('Acești agenți au schimbat acest fișier la mai puțin de o oră unul de altul. Poate fi o predare normală; dacă nu, spune-i unuia să aștepte. Schimbările făcute prin comenzi nu se văd aici.','These agents changed this file less than an hour apart. It may be a normal handover; if not, tell one of them to wait. Changes made by commands are not seen here.'));
    }
    if(key==='agent-new')return agentForm(PROJ);
    if(key==='project-new')return projectForm();
    if(key==='edit')return projectForm(DATA.projects.find(p=>p.name===PROJ));
    if(key==='n8n'){store.set('n8n',n8n()?'0':'1');page='automation';remember();return paint();}
    if(key==='agent')return openAgent(arg);
    if(key.startsWith('desk-'))return desk.act(key,arg);
    if(key==='subs'){opened.has(arg)?opened.delete(arg):opened.add(arg);return paint();}
    if(key==='allsubs'){PSECS.add('subs');openAgent(arg);if(page!=='agent')closeChat();SEL=arg;LASTRES=null;pushLayer();return renderPanel();}
    if(key==='task-new'||key==='new')return editor({state:arg});
    if(key==='task'&&task)return editor(task);
    if(key==='draft'&&task)return agents().some(a=>a.id===task.agent&&!a.wsl&&(!task.project||a.project===task.project))?openAgent(task.agent,task):editor(task);
    if(key==='next'&&task){const keys=Object.keys(stages());return persist({id:arg,revision:task.revision,state:keys[keys.indexOf(task.state)+1]}).then(toast);}
    if(key==='lang')return setLang(LANG==='en'?'ro':'en');
    if(key==='theme'){root.dataset.studio=root.dataset.studio==='dark'?'light':'dark';store.set('studioMode',root.dataset.studio);return;}
    if(key==='options')return options();
    if(key==='push')return pushSettings();
    if(key==='restart')return restartApp();
    if(key==='said'){const [sid,t]=arg.split('@');return openAgent(sid,null,+t);}
    if(key==='trash')return trashModal();
    if(key==='search')return search();
    if(key==='hive'){location.href='?hive';return;}
    if(key.startsWith('classic')){
      const tab=key.split('-')[1];
      location.href='?classic=1'+(tab?'#p='+encodeURIComponent(PROJ||'*')+'&tab='+tab:'');return;
    }
    filter='all';
    if(key==='page'){page=arg;if(page==='automation'){PROJ=null;save();}}
    if(key==='project'||key==='all'){PROJ=key==='all'?null:projects()[Number(arg)];if(key==='project'||['route','automation'].includes(page))page='home';save();}
    if(key==='focus'){PROJ=DATA.projects[Number(arg)].name;page='chart';save();}
    if(key==='filter'){filter=arg;page='agents';}
    remember();window.scrollTo(0,0);paint();
  }
  shell.addEventListener('toggle',ev=>{                  // an opened repository stays open when the page is drawn again
    const g=gits[PROJ],k=ev.target.dataset?.keep;
    if(g&&k){g.open=g.open||new Set();ev.target.open?g.open.add(k):g.open.delete(k);}
  },true);
  const desk=createDesk({i,L,button,brand,tag,agents,scope,fresh,see,act,finished});
  shell.appendChild(desk.el);
  shell.onclick=ev=>{const b=ev.target.closest('[data-act]');if(b&&DATA)act(b.dataset.act);};
  document.addEventListener('keydown',ev=>{
    if(ev.key==='Escape')shell.classList.remove('menu');
    if(!DATA||document.querySelector('.modal-bg'))return;
    if((ev.ctrlKey||ev.metaKey)&&ev.key.toLowerCase()==='k'){ev.preventDefault();return search();}      // also while you write
    if(page==='agent'&&ev.altKey&&!ev.ctrlKey&&!ev.metaKey){
      if(ev.key==='ArrowDown'||ev.key==='ArrowUp'){ev.preventDefault();desk.move(ev.key==='ArrowDown'?1:-1);}
      else if(/^Digit[1-4]$/.test(ev.code)){ev.preventDefault();desk.go(desk.tabs[ev.code.slice(5)-1]);}
    }
  });
  function paint(){
    if(PROJ&&!projects().includes(PROJ))PROJ=null;
    if(page==='agent'&&!agents().some(a=>a.id===AGENT))page='agents';            // moved, deleted or outside the period
    const at=page==='agent';
    shell.classList.toggle('desk',at);document.body.classList.toggle('at-desk',at);desk.el.hidden=!at;
    if(at){navigation(issues(scope()).length);if(desk.id!==AGENT)desk.open(AGENT);else desk.paint();return;}
    if(desk.id)desk.close();
    field('#s-body',content());
    if(page==='route')updateMe();
  }
  $('#s-body').innerHTML='<div class="s-empty">BuzzzHub · '+L('Se încarcă…','Loading…')+'</div>';
  return {paint(){stale=false;paint();},open(id){act('agent:'+id);},fromChat(project,text){editor({project:project||'',body:text.slice(0,20000)});},
    offline(){stale=true;$('#s-top')._html=null;const el=$('.s-live');if(el)el.textContent='Offline';else $('#s-body').innerHTML=empty(t('server_down'));}};
}
