/* 🐝 The Hive: BuzzzHub as a living world. Every project is an island of honeycomb, every agent a robot bee that does
   on its cell what the real agent does right now. All of it comes from /api/state, zero tokens. Drawn by hive-gl.js. */
function startHive(){
  const canvas = document.createElement('canvas');
  const G = window.HiveGL && HiveGL(canvas);
  if (!G) return null;                                            // no WebGL2: index.html keeps the simple rooms
  const root = document.documentElement, L = rt, e = esc;
  root.dataset.studio = 'dark'; root.dataset.hive = '1';
  const calm = matchMedia('(prefers-reduced-motion:reduce)').matches;
  const box = document.createElement('div'); box.id = 'hive';
  canvas.id = 'h-gl'; canvas.setAttribute('aria-hidden', 'true');
  box.append(canvas);
  box.insertAdjacentHTML('beforeend', `<div id="h-labels" aria-hidden="true"></div>
    <div id="h-top"><div id="h-brand"></div><div id="h-pulse"></div><div id="h-tools"></div></div>
    <nav id="h-dock"></nav><div id="h-asks" role="status"></div><aside id="h-feed"></aside>
    <form id="h-say" autocomplete="off"></form><div id="h-pick" hidden></div><div id="h-load"><i></i><span>${L('Stupul se trezește…', 'The hive is waking up…')}</span></div>`);
  document.body.insertBefore(box, $('#main'));

  // ------------------------------------------------------------ small tools
  const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x)), mix = (a, b, k) => a + (b-a)*k;
  const ease = x => x < 0 ? 0 : x > 1 ? 1 : 1 - Math.pow(1-x, 3);
  const back = x => x <= 0 ? 0 : x >= 1 ? 1 : 1 + 2.4*Math.pow(x-1, 3) + 1.4*Math.pow(x-1, 2);
  const chase = (dt, k) => 1 - Math.exp(-dt*k);
  const lin = hex => [1, 3, 5].map(i => Math.pow(parseInt(hex.slice(i, i+2), 16)/255, 2.2));
  const colors = {}, rgb = hex => colors[hex] || (colors[hex] = lin(/^#[0-9a-f]{6}$/i.test(hex) ? hex : '#ac99ff'));
  const seedOf = s => (hashN(s, 7) % 1000)/1000;
  const short = (s, n) => (s = String(s || '')).length > n ? s.slice(0, n-1) + '…' : s;
  const svg = d => `<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
  const I = {back:'M15 5l-7 7 7 7', world:'M12 2l8.7 5v10L12 22l-8.7-5V7z M12 8l3.5 2v4L12 16l-3.5-2v-4z', film:'M3 6h12v12H3z M15 10l6-3v10l-6-3',
    sound:'M4 9v6h4l5 4V5L8 9z M16.5 8.5a5 5 0 0 1 0 7 M19 6a9 9 0 0 1 0 12', mute:'M4 9v6h4l5 4V5L8 9z M17 9l5 6m0-6l-5 6',
    plus:'M12 5v14M5 12h14', send:'M4 12l16-8-6 16-3-7z', down:'M6 9l6 6 6-6', list:'M4 6h16M4 12h16M4 18h10'};
  const STATE = {working:'#4fe3b1', waiting:'#7fb2ff', stuck:'#ff6b8a', sleeping:'#6d7192', ask:'#ffc24d'};
  const mood = a => a.asks ? 'ask' : a.status;
  const word = a => a.asks ? L('are nevoie de tine', 'needs you') : {working:L('lucrează', 'working'), waiting:L('te așteaptă', 'waiting for you'), stuck:L('s-a blocat', 'stuck'), sleeping:L('doarme', 'asleep')}[a.status];
  const isLead = a => /👑|\blider\b|\blead\b/i.test(a.title);
  const all = () => DATA.projects.flatMap(p => p.agents);
  const project = n => DATA.projects.find(p => p.name === n);
  const agent = id => all().find(a => a.id === id);

  // ------------------------------------------------------------ the sky follows your clock
  const SKY = [                                                    // hour, colours, stars
    [0,  {sun:[.42,.50,.95], sky:[.17,.19,.42], ground:[.05,.04,.10], fog:[.022,.024,.062], top:[.006,.008,.030], hor:[.040,.036,.105], glow:[.16,.12,.42], tint:[.42,.36,1.]}, 1],
    [6,  {sun:[1.25,.66,.52], sky:[.30,.24,.44], ground:[.11,.06,.10], fog:[.095,.052,.105], top:[.018,.022,.085], hor:[.26,.105,.135], glow:[.85,.34,.20], tint:[1.,.50,.55]}, .55],
    [10, {sun:[1.35,1.2,1.0], sky:[.34,.44,.66], ground:[.10,.10,.14], fog:[.055,.10,.18], top:[.020,.060,.17], hor:[.105,.20,.32], glow:[.42,.46,.52], tint:[.45,.75,1.]}, .25],
    [16, {sun:[1.4,1.12,.82], sky:[.34,.38,.60], ground:[.12,.09,.12], fog:[.075,.085,.155], top:[.022,.048,.15], hor:[.17,.17,.27], glow:[.62,.45,.36], tint:[.65,.68,1.]}, .3],
    [19, {sun:[1.3,.55,.46], sky:[.27,.19,.44], ground:[.12,.05,.11], fog:[.088,.036,.105], top:[.014,.014,.075], hor:[.27,.075,.155], glow:[.95,.27,.28], tint:[1.,.42,.72]}, .7],
    [22, {sun:[.45,.50,.95], sky:[.18,.19,.43], ground:[.05,.04,.10], fog:[.024,.024,.066], top:[.007,.008,.032], hor:[.046,.036,.11], glow:[.19,.12,.42], tint:[.45,.36,1.]}, 1]];
  function skyNow(){
    const d = new Date(), h = d.getHours() + d.getMinutes()/60; let i = SKY.length-1; while (SKY[i][0] > h) i--;
    const a = SKY[i], b = SKY[(i+1) % SKY.length], k = (h-a[0])/((b[0] || 24)-a[0]), c = {};
    for (const n in a[1]) c[n] = a[1][n].map((x, j) => mix(x, b[1][n][j], k));
    c.fog = c.fog.map(x => x*.42); c.sun = c.sun.map(x => x*.7 + .62); c.sky = c.sky.map(x => x*.8);
    return {colors:c, stars:mix(a[2], b[2], k)};
  }
  let SK = skyNow(); setInterval(() => SK = skyNow(), 60000);

  // ------------------------------------------------------------ the world: islands of hexagons around the core
  const CELL = 1.09, FLOOR = -2.7, BEDS = 10;                      // BEDS: sleeping bees shown per island, the rest are counted
  const world = {islands:new Map(), bees:new Map(), radius:12};
  const hexAt = (q, r) => [CELL*1.5*q, CELL*Math.sqrt(3)*(r+q/2)];
  function spiral(n){
    const out = [[0,0]], D = [[1,0],[0,1],[-1,1],[-1,0],[0,-1],[1,-1]];
    for (let k = 1; out.length < n; k++){ let q = 0, r = -k; for (let s = 0; s < 6; s++) for (let i = 0; i < k; i++){ out.push([-q || 0, -r || 0]); q += D[s][0]; r += D[s][1]; } }
    return out;
  }
  function arrange(now){
    const list = DATA.projects.filter(p => p.agents.length || p.name !== '@other'), placed = [[0, 0, 3.1]], keep = new Set();
    list.forEach((p, n) => {
      let s = world.islands.get(p.name);
      if (!s){ s = {name:p.name, x:0, z:0, slots:new Map(), born:now + .25 + n*.16, seed:seedOf(p.name), level:0, fresh:true}; world.islands.set(p.name, s); }
      const awake = p.agents.filter(a => a.status !== 'sleeping'), beds = p.agents.filter(a => a.status === 'sleeping').sort((a, b) => a.age-b.age);
      const show = [...awake, ...beds.slice(0, BEDS)], ids = new Set(show.map(a => a.id));
      for (const id of [...s.slots.keys()]) if (!ids.has(id)) s.slots.delete(id);
      for (const a of show) if (!s.slots.has(a.id)){ const taken = new Set(s.slots.values()); let k = 1; while (taken.has(k)) k++; s.slots.set(a.id, k); }
      const top = Math.max(0, ...s.slots.values()); let rings = 1; while (3*rings*(rings+1) < top) rings++;
      s.cells = spiral(1 + 3*rings*(rings+1)).map(([q, r], i) => ({i, p:hexAt(q, r), seed:seedOf(p.name + i)}));
      if (rings > 1){ const busy = new Set(s.slots.values()); s.cells = s.cells.filter(c => c.i <= 6 || busy.has(c.i) || c.seed > .55); }
      s.R = CELL*(1.75*rings + 1.05); s.color = rgb(p.color);
      let best = null;
      for (let d = 3.1 + s.R + .9; !best; d += .7) for (let k = 0; k < 40; k++){
        const a = -Math.PI/2 + .5 + n*2.399 + k*Math.PI/20, x = Math.cos(a)*d*1.18, z = Math.sin(a)*d*.92;
        if (placed.every(([px, pz, pr]) => Math.hypot(px-x, pz-z) > pr + s.R + .75)){ best = [x, z]; break; }
      }
      placed.push([...best, s.R]); [s.gx, s.gz] = best;
      if (s.fresh){ s.x = s.gx; s.z = s.gz; s.fresh = false; }
      s.day = p.agents.reduce((n, a) => n + (a.usage?.day?.tok || 0), 0); s.goal = clamp(Math.log10(1 + s.day/1e5)/3.4, .06, 1);
      keep.add(p.name);
      for (const a of show){
        let b = world.bees.get(a.id);
        if (!b){ b = {id:a.id, x:s.x, y:0, z:s.z, yaw:0, born:Math.max(now, s.born + .35 + s.slots.get(a.id)*.07), seed:seedOf(a.title), hop:0, wave:0, work:0, sleep:a.status === 'sleeping' ? 1 : 0}; world.bees.set(a.id, b); }
        b.a = a; b.island = s; b.slot = s.slots.get(a.id); b.mood = mood(a); b.color = rgb(hue(a.title)); b.glow = rgb(STATE[b.mood]); b.kind = kindOf(a);
        b.subs = a.subagents.filter(x => !x.done && x.age < 900).slice(0, 8);
      }
    });
    for (const n of [...world.islands.keys()]) if (!keep.has(n)) world.islands.delete(n);
    for (const [id, b] of [...world.bees]) if (!b.island.slots.has(id) || !world.islands.has(b.island.name)) world.bees.delete(id);
    world.radius = Math.max(...placed.map(([x, z, r]) => Math.hypot(x, z) + r), 7);
  }
  function kindOf(a){                                              // what its screen shows
    if (a.status !== 'working') return 'idle';
    const tl = currentTool(a); if (!tl) return a.subagents.some(s => !s.done && s.age < 120) ? 'crew' : 'think';
    return ['Agent', 'Workflow', 'Task'].includes(tl.tool) ? 'crew' : zone(a);         // terminal, desk, shelf, window, mail
  }

  // ------------------------------------------------------------ what happened since the last look: stream, comets, sparks
  const feed = [], comets = [], bursts = [], waves = []; let seen = null, clock = 0;
  const say = (kind, a, text, ts) => { feed.unshift({kind, id:a.id, who:a.title, hex:hue(a.title), text, ts}); feed.length = Math.min(feed.length, 40); };
  const wave = (x, z, s = 1) => { waves.push({x, z, t:clock, s}); if (waves.length > 6) waves.shift(); };
  const burst = (b, c, n = 40) => { if (b) bursts.push({b, c, n, t:clock}); };
  const named = n => [...world.bees.values()].find(b => b.a.title === n || (b.a.live_name && b.a.live_name === n));
  const comet = (from, to, c) => { if (to) comets.push({from, to, c:c || (from ? from.color : rgb('#ffc24d')), t:clock, d:2.1}); };
  function tell(a, f){ if (feed.find(x => x.id === a.id && x.raw === f.kind + f.text)) return; say(f.kind === 'tool' ? 'tool' : f.kind === 'you' ? 'you' : 'text', a, f.kind === 'tool' ? toolText(f.tool, f.text) : f.text, f.ts); feed[0].raw = f.kind + f.text; }
  function remember(a){ seen.st[a.id] = mood(a); seen.ts[a.id] = (a.feed || []).reduce((m, f) => f.ts > m ? f.ts : m, seen.ts[a.id] || ''); a.subagents.forEach(s => seen.sub[a.id + s.id] = 1); }
  function notice(){
    const agents = all(), since = s => Date.now() - Date.parse(s);
    if (!seen){
      seen = {st:{}, ts:{}, link:{}, sub:{}};
      agents.flatMap(a => (a.feed || []).slice(-4).map(f => ({a, f}))).filter(x => x.f.ts).sort((x, y) => Date.parse(x.f.ts) - Date.parse(y.f.ts)).slice(-14).forEach(({a, f}) => tell(a, f));
      agents.forEach(remember); (DATA.links || []).forEach(l => seen.link[l.from + '→' + l.to] = l.last); return;
    }
    for (const a of agents){
      const b = world.bees.get(a.id), was = seen.st[a.id], is = mood(a);
      (a.feed || []).filter(f => f.ts && f.ts > (seen.ts[a.id] || '')).slice(-3).forEach(f => { if (was !== undefined || since(f.ts) < 60000) tell(a, f); if (b) b.hop = 1; });
      if (was && was !== is){
        if (is === 'ask'){ say('ask', a, L('are nevoie de tine', 'needs you')); chime('ask'); if (b) wave(b.x, b.z, 1.6); }
        else if (was === 'working' && is === 'waiting'){ say('done', a, L('a terminat', 'is done')); burst(b, rgb('#ffd166'), 90); chime('done'); if (b) wave(b.x, b.z); }
        else if (was === 'sleeping'){ say('up', a, L('s-a trezit', 'woke up')); burst(b, rgb(hue(a.title))); }
        else if (is === 'stuck') say('ask', a, L('s-a blocat', 'got stuck'));
        else if (is === 'sleeping') say('zz', a, L('a adormit', 'fell asleep'));
      }
      if (was) a.subagents.filter(s => !s.done && !seen.sub[a.id + s.id]).forEach(s => { say('sub', a, short(s.description, 60)); burst(b, rgb('#4fe3b1'), 24); });
      remember(a);
    }
    for (const l of DATA.links || []){
      const k = l.from + '→' + l.to; if (!l.last || l.last === seen.link[k]) continue;
      if (since(l.last) < 180000){ comet(l.from === '@you' ? null : named(l.from), named(l.to)); chime('msg'); }
      seen.link[k] = l.last;
    }
  }

  // ------------------------------------------------------------ sound: off until you turn it on
  let audio = null, loud = store.get('hiveSound') === 'on';
  function chime(kind){
    if (!loud || document.hidden) return;
    try{
      audio = audio || new AudioContext(); const t0 = audio.currentTime;
      ({ask:[523, 659, 784, 1047], done:[659, 988], msg:[880]}[kind]).forEach((f, i) => {
        const o = audio.createOscillator(), g = audio.createGain(), at = t0 + i*.09; o.frequency.value = f; o.connect(g); g.connect(audio.destination);
        g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(.05, at+.012); g.gain.exponentialRampToValueAtTime(.0001, at+.7); o.start(at); o.stop(at+.75);
      });
    }catch{ /* no sound card */ }
  }

  // ------------------------------------------------------------ the camera
  const cam = {yaw:.55, pitch:.3, dist:70, x:0, y:0, z:0, sx:0, sy:0}, goal = {yaw:0, pitch:.72, dist:30, x:0, y:0, z:0};
  let touched = -99, focus = null, tour = false, tourAt = 0, hover = null, eyePos = [0, 10, 20];
  let feedOpen = innerWidth >= 760 && store.get('hiveFeed') !== 'off';
  const small = () => innerWidth <= 760;
  function overview(){
    focus = null; const r = world.radius, free = (innerWidth - (small() ? 0 : 232 + (feedOpen ? 292 : 0)))/innerHeight;
    Object.assign(goal, {x:0, y:0, z:r*.05, dist:clamp(r*2.12*Math.max(1, 1.2/free), 13, 95), pitch:small() ? .95 : .74});
  }
  const toIsland = s => { focus = s.name; Object.assign(goal, {x:s.gx, y:.3, z:s.gz, dist:s.R*(small() ? 5.6 : 3.7) + 2.5, pitch:.62}); };
  const toBee = b => { focus = b.island.name; Object.assign(goal, {x:b.x, y:.75, z:b.z, dist:small() ? 8.5 : 7.4, pitch:.34});      // from outside its island, so nothing stands in between
    goal.yaw = turnTo(goal.yaw, Math.atan2(b.x-b.island.x, b.z-b.island.z), 1); };
  const eyeOf = () => { const c = Math.cos(cam.pitch); return [cam.x + Math.sin(cam.yaw)*c*cam.dist, cam.y + Math.sin(cam.pitch)*cam.dist, cam.z + Math.cos(cam.yaw)*c*cam.dist]; };
  function moveCamera(dt){
    if (tour && clock > tourAt){
      tourAt = clock + 9; const w = [...world.bees.values()].filter(b => b.sleep < .5), hot = w.filter(b => b.mood === 'ask'), busy = w.filter(b => b.mood === 'working');
      const set = hot.length && Math.random() < .5 ? hot : busy.length ? busy : w;
      if (set.length && Math.random() > .18){ toBee(set[Math.random()*set.length|0]); goal.yaw += (Math.random()-.5)*2; goal.pitch = .22 + Math.random()*.4; goal.dist = 6 + Math.random()*5; } else overview();
      dock();
    }
    if (!calm){ if (tour) goal.yaw += dt*.075; else if (clock - touched > 14) goal.yaw += Math.sin(clock*.09)*dt*.018; }
    const k = chase(dt, tour ? 1.15 : 4.2); for (const n in goal) cam[n] += (goal[n]-cam[n])*k;
    const right = small() ? 0 : SEL ? 510 : feedOpen ? 292 : 0, left = small() || SEL && innerWidth < 1100 ? 0 : 232;
    cam.sx += ((left-right)/innerWidth - cam.sx)*chase(dt, 5); cam.sy += ((small() ? .02 : .05) - cam.sy)*chase(dt, 5);
  }

  // ------------------------------------------------------------ drawing
  const WHITE = [1,1,1], DARK = [.05,.052,.085], STEEL = [.32,.34,.46], GOLD = rgb('#ffc24d'), HONEY = [1,.55,.1], CREAM = [.62,.60,.70], WOOD = [.10,.10,.17];
  const {at, scale, rx, ry, rz, draw, spark} = G, spot = (x, y, z) => at(G.ident(), x, y, z);
  const lights = [], light = (x, y, z, c, k, fall = 1.1) => lights.push([x, y, z, c[0]*k*.62, c[1]*k*.62, c[2]*k*.62, fall]);

  function bee(m, b, t){                                           // origin at its feet, looking to +z
    const a = b.a, cx = a.engine === 'codex', z = b.sleep, w = b.work, s = b.seed, c = b.color, up = 1-z, shape = cx ? 'box' : 'ball';
    const f = t*(b.mood === 'ask' ? 5.2 : 2.1) + s*20, breath = Math.sin(f)*.02;
    const eye = z > .5 ? [.45,.5,.8] : b.mood === 'ask' ? [1,.72,.2] : b.mood === 'stuck' ? [1,.25,.38] : cx ? [.25,.95,1] : [.45,.95,1];
    const face = z > .5 ? 3 : b.mood === 'ask' ? 4 : b.mood === 'stuck' ? 2 : b.hop > .3 || b.mood === 'waiting' && Math.sin(t*.4+s*9) > .1 ? 1 : 0;
    const body = rx(at(m, 0, .36 + breath, -.10), .32 + z*.2);
    draw(shape, scale(body, .30, .285 + breath, .40), c, .08*up, 1);
    draw('cone', scale(rx(at(body, 0, -.02, -.36), -Math.PI/2), .07, .16, .07), DARK);
    draw('ball', scale(at(m, 0, .50, .06), .235, .17, .19), CREAM);                              // fluffy collar
    const tilt = b.mood === 'waiting' ? Math.sin(t*.9+s*9)*.13 : w*Math.sin(t*3.1+s*9)*.05;
    const h = rx(rz(at(m, 0, .80 + breath*1.6 - z*.12, .10 + z*.06), tilt + z*.22), w*.10 + z*.35);
    draw(shape, scale(h, .33, .29, .29), cx ? [.62,.68,.80] : CREAM);
    draw(shape, scale(at(h, 0, -.005, .115), .265, .205, .205), eye, z > .5 ? 1.2 : 3.2, 2, face, 0, s);
    for (const k of [-1, 1]){
      draw('ball', scale(at(h, k*.325, -.01, 0), .055, .095, .095), c, .5*up);                   // ear pads
      const an = rx(rz(at(h, k*.13, .25, .02), -k*(.34 + Math.sin(f*1.3+k)*.07)), .12 - z*.8);
      draw('tube', scale(an, .014, .24, .014), DARK); draw('ball', scale(at(an, 0, .26, 0), .045), z > .5 ? c : eye, z > .5 ? .1 : 2.6 + Math.sin(f*2)*1.2);
      const type = w*Math.sin(t*17 + k*1.6 + s*9)*.06, hi = b.mood === 'ask' ? 1 : k > 0 ? b.wave : 0;
      draw('ball', scale(at(m, k*(.27 + hi*.10), .42 + type + hi*(.46 + Math.sin(t*9)*.07), .20 - hi*.12 + w*.06), .072), CREAM);
      draw('ball', scale(at(m, k*(.25+hi*.05), .47+hi*.2, .12), .05, .06+hi*.10, .06), DARK);
      draw('ball', scale(at(m, k*.13, .06, .04), .085, .06, .12), DARK);
      if (z < .9){
        const flap = Math.sin(t*(w > .5 || b.hop > .1 || b.mood === 'ask' ? 46 : 9) + s*9)*(.25 + .3*w);
        const wing = rx(ry(rz(at(m, k*.10, .55, -.12), -k*(.95 + flap*.8)), k*.75), -.35);
        draw('quad', scale(at(wing, 0, .40, 0), .24, .42, 1), [.75,.85,1], 1.15, 11); draw('quad', scale(at(rz(wing, -k*.7), 0, .27, -.02), .17, .29, 1), [.75,.85,1], .8, 11);
      }
    }
    if (cx) draw('ring', scale(rz(h, .1), .37, .5, .37), [.2,.9,1], 1.2);
    if (isLead(a)){                                                  // the lead of a project wears the crown
      const cr = at(h, 0, .285, 0); draw('fat', scale(cr, .15, .22, .15), GOLD, .5);
      for (let i = 0; i < 5; i++){ const g = ry(cr, i*1.2566 + t*.4*up); draw('cone', scale(at(g, .15, .02, 0), .04, .13, .04), GOLD, .6); draw('ball', scale(at(g, .15, .16, 0), .022), [1,.3,.5], 2.5); }
    }
  }

  const HOLO = {terminal:[0,'#4fe3b1'], desk:[1,'#ac99ff'], shelf:[2,'#ffc24d'], window:[2,'#59c8ff'], mail:[3,'#ff8fc8'], think:[4,'#ac99ff'], crew:[1,'#4fe3b1']};
  function station(m, b, t){                                       // the desk, and what the agent does at it
    const w = b.work; if (w < .02) return;
    const [k, hex] = HOLO[b.kind] || HOLO.think, c = rgb(hex), s = back(w), y = .98 + Math.sin(t*1.3+b.seed*9)*.03;
    draw('box', scale(at(m, 0, .22*s, .60), .42, .022, .13), WOOD); draw('box', scale(at(m, 0, .245*s, .60), .36, .008, .09), c, 1.1);
    draw('tube', scale(at(m, 0, 0, .62), .035, .22*s, .035), STEEL);
    for (const [x, zz, yaw, sx, sy, d] of [[-.72, .50, .75, .40, .30, 0], [.76, .42, -.8, .30, .23, 3], [-.60, -.12, 1.1, .22, .17, 7]])
      draw('quad', scale(ry(at(m, x*s, y + d*.03 - .05, zz), yaw), sx*s, sy*s, 1), c, 1.25, 10, d ? (k + d) % 3 : k, 0, (b.seed + d*.31) % 1);
    if (b.kind === 'window') draw('ball', scale(ry(at(m, .66, 1.12, .34), t*.3), .27*s), rgb('#59c8ff'), 1.5, 13);
    if (b.kind === 'shelf') for (let i = 0; i < 5; i++) draw('box', scale(ry(at(m, .62, .06 + i*.075, .30), Math.sin(i*7+b.seed*9)*.4), .17, .034, .12), rgb(['#ff8f91','#ffc24d','#59daca','#89b5ff','#ac99ff'][i]), .15);
    if (b.kind === 'mail') draw('quad', scale(ry(at(m, .62, .98 + Math.sin(t*3)*.08, .40), -.5), .20*s, .15*s, 1), rgb('#ff8fc8'), 2.2, 10, 3, 0, .2);
    light(b.x, b.y + .95, b.z + .5, c, w, 1.5);
  }

  function decor(x, y, z, c, s, t){                                // small life on the empty cells
    const m = ry(spot(x, y, z), c.seed*6.28), k = (c.seed*97|0) % 4;
    if (k === 0) for (let i = 0; i < 3; i++){                        // crystals
      const a = i*2.1 + c.seed*9, r = .16 + i*.12; draw('gem', scale(rz(at(m, Math.cos(a)*r, .16, Math.sin(a)*r), .25*Math.cos(a)), .10 + .03*i, .30 - .05*i, .10 + .03*i), s.color, .55 + .25*Math.sin(t*.8+c.seed*20+i)); }
    else if (k === 1) for (let i = 0; i < 4; i++){                   // glowing flowers
      const a = i*1.7 + c.seed*7, r = .15 + .13*i, sw = Math.sin(t*1.1 + i + c.seed*9)*.10, f = rx(rz(at(m, Math.cos(a)*r, 0, Math.sin(a)*r), sw), sw*.6), h = .28 + .10*((i*3+1) % 3);
      draw('tube', scale(f, .012, h, .012), [.08,.34,.22]); const top = at(f, 0, h, 0), pc = i % 2 ? rgb('#ff8fc8') : rgb('#ac99ff');
      for (let j = 0; j < 5; j++) draw('ball', scale(at(ry(top, j*1.2566), .055, 0, 0), .05, .016, .034), pc, .55); draw('ball', scale(top, .032), GOLD, 1.8); }
    else if (k === 2){ draw('hex', scale(at(m, 0, .02, 0), .62, .10, .62), HONEY, .30, 5); draw('fat', scale(at(m, 0, .02, 0), .60, .55, .60), WOOD); }                             // a honey pond
    else { draw('tube', scale(m, .035, .52, .035), STEEL); draw('ball', scale(at(m, 0, .60, 0), .095), GOLD, 2.2 + Math.sin(t*2+c.seed*30)*.4); draw('ring', scale(rx(at(m, 0, .60, 0), .4), .17), GOLD, .9); }  // a lamp
  }

  function island(s, t, dt){
    const k = chase(dt, 2.2); s.x += (s.gx-s.x)*k; s.z += (s.gz-s.z)*k; s.level += (s.goal-s.level)*chase(dt, .8); s.y = Math.sin(t*.42 + s.seed*20)*.09;
    const by = new Map([...world.bees.values()].filter(b => b.island === s).map(b => [b.slot, b]));
    for (const c of s.cells){
      const rise = back((t - s.born - Math.hypot(...c.p)*.09)*1.35), b = by.get(c.i); if (rise < .02) continue;
      const x = s.x + c.p[0], z = s.z + c.p[1], y = s.y + (b ? -b.sleep*.22 : c.i ? -.16 - c.seed*.20 : 0) - (1-rise)*5, deep = 1 + c.seed*1.1 + (c.i ? 0 : .8);
      const hot = !b ? .16 : b.mood === 'ask' ? 1.8 + Math.sin(t*6)*.9 : SEL === b.id || hover === b.id ? 2 : b.sleep > .5 ? .22 : .95;
      draw('hex', scale(spot(x, y, z), .985, deep, .985), b ? b.glow : s.color, 0, 4, hot*rise, c.seed*9, c.seed);
      if (c.i === 0){                                                // the heart: a jar with the honey of the last 24 hours
        const m = spot(x, y, z), lv = .10 + s.level*1.15*ease((t-s.born)/3), work = [...by.values()].filter(b => b.work > .5).length;
        draw('tube', scale(m, .56, .10, .56), WOOD); draw('fat', scale(at(m, 0, .10, 0), .50, .4, .50), s.color, .9);
        draw('tube', scale(at(m, 0, .10, 0), .385, lv, .385), HONEY, .85, 5); draw('open', scale(at(m, 0, .10, 0), .43, 1.32, .43), [.7,.8,1], .8, 14);
        draw('hex', scale(at(m, 0, 1.52, 0), .50, .10, .50), s.color, .25, 6, 0, 0, s.seed); draw('thin', scale(ry(rx(at(m, 0, .78 + Math.sin(t*.8)*.18, 0), .16), t*.6), .62), s.color, 1.5);
        draw('ball', scale(at(m, 0, 1.62 + Math.sin(t*1.4)*.03, 0), .13), s.color, 2.2);
        light(x, y+1.1, z, [1,.62,.25], .75 + work*.18, .8); s.px = x; s.py = y; s.pz = z;
      } else if (!b && c.seed > .26) decor(x, y, z, c, s, t);
      if (b) place(b, x, y, z, t, dt);
    }
  }

  const turnTo = (a, b, k) => { let d = (b-a) % 6.2832; if (d > Math.PI) d -= 6.2832; if (d < -Math.PI) d += 6.2832; return a + d*k; };
  function place(b, x, y, z, t, dt){
    b.x = x; b.z = z; b.sleep += ((b.a.status === 'sleeping' ? 1 : 0)-b.sleep)*chase(dt, 2.5); b.work += ((b.mood === 'working' ? 1 : 0)-b.work)*chase(dt, 3);
    b.hop = Math.max(0, b.hop - dt*1.1); b.wave = clamp(b.wave + (b.mood === 'waiting' && Math.sin(t*.5 + b.seed*30) > .72 || hover === b.id ? 4 : -4)*dt);
    const pop = back((t-b.born)*1.6); if (pop < .02) return;
    const air = b.mood === 'ask' ? .30 + Math.abs(Math.sin(t*3.4))*.22 : b.work*(.10 + Math.sin(t*2.2 + b.seed*20)*.045) + Math.sin(b.hop*Math.PI)*.22;
    b.y = y + air + (1-pop)*3;                                       // it looks at you, or a little aside while it works
    b.yaw = turnTo(b.yaw, Math.atan2(eyePos[0]-x, eyePos[2]-z) + (b.work > .5 ? .42 + Math.sin(t*.35+b.seed*9)*.22 : Math.sin(t*.3+b.seed*9)*.12), chase(dt, 3.4)); b.px = x; b.py = b.y; b.pz = z;
    const shake = b.mood === 'stuck' && Math.sin(t*1.7) > .4 ? Math.sin(t*24)*.03 : 0, m = scale(ry(spot(x + shake, b.y, z), b.yaw), (1.02 - b.sleep*.22)*pop);
    if (b.sleep > .5){                                               // in its cocoon
      bee(m, b, t); draw('ball', scale(spot(x, y + .34, z), .74*pop), rgb('#ffb347'), .34, 14); draw('fat', scale(spot(x, y + .02, z), .66, .6, .66), WOOD);
      for (let i = 0; i < 3; i++){ const k = (t*.22 + i/3 + b.seed) % 1; spark(x + .25 + Math.sin(k*6+i)*.12, y + .8 + k*.9, z, .05 + k*.05, [.5,.6,1], (1-k)*k*2.2); }
      return;
    }
    station(scale(ry(spot(x, y, z), b.yaw), pop), b, t); bee(m, b, t);
    if (b.mood === 'waiting' && b.wave < .1){                        // a warm mug while it waits
      const c = at(m, .42, .42, .30); draw('tube', scale(c, .065, .11, .065), CREAM); draw('ring', scale(rx(at(c, .075, .055, 0), Math.PI/2), .04), CREAM);
      for (let i = 0; i < 3; i++){ const k = (t*.4 + i/3 + b.seed) % 1; spark(c[12] + Math.sin(k*7+i)*.04, c[13] + .16 + k*.35, c[14], .05 + k*.06, [.7,.75,.9], (1-k)*k*.8); } }
    if (b.mood === 'ask'){                                           // a beacon you see from anywhere
      const far = clamp((cam.dist-5)/22, .10, 1); draw('open', scale(spot(x, y, z), .62, 9, .62), GOLD, 1.3*far, 12); draw('open', scale(spot(x, y, z), .22, 13, .22), GOLD, 1.9*far, 12);
      for (let i = 0; i < 2; i++) draw('quad', scale(rx(spot(x, y + .04, z), -Math.PI/2), 2.3), GOLD, 2.2, 15, t*.55 + i*.5);
      light(x, y + 1.6, z, GOLD, 1.7, .7);
    }
    if (SEL === b.id || hover === b.id) draw('thin', scale(ry(spot(x, y + .05, z), t), .80), SEL === b.id ? WHITE : b.color, 1.8);
    b.subs.forEach((s, i) => {                                       // its helpers circle around it
      const a = t*.75 + i/b.subs.length*6.283, r = 1.02 + .12*Math.sin(t+i), sy = b.y + 1.15 + Math.sin(t*1.7 + i*2)*.16, c = rgb(hue(s.description || s.id));
      const d = scale(ry(spot(x + Math.cos(a)*r, sy, z + Math.sin(a)*r), -a), .34); draw('ball', scale(d, .34, .32, .42), c, .25, 1); draw('ball', scale(at(d, 0, .05, .36), .27), CREAM); draw('ball', scale(at(d, 0, .05, .44), .21), [.3,1,.8], 3, 2, 0, 0, i/9);
      for (const k of [-1, 1]) draw('quad', scale(at(rx(rz(at(d, k*.12, .2, -.05), -k*(.9 + Math.sin(t*50+i)*.3)), -.3), 0, .4, 0), .26, .42, 1), [.7,.9,1], 1.3, 11);
      for (let j = 1; j < 7; j++) spark(x + Math.cos(a-j*.09)*r, sy - j*.012, z + Math.sin(a-j*.09)*r, .06 - j*.006, c, .55 - j*.07);
    });
    const s = b.island;
    if (b.work > .5 && s.px !== undefined) for (let i = 0; i < 4; i++){   // what it makes flows into the island's jar
      const k = (t*.30 + i/4 + b.seed) % 1; spark(mix(x, s.px, k), y + .5 + Math.sin(k*Math.PI)*1.15 + k, mix(z, s.pz, k), .075, HONEY, Math.min(1, (1-k)*k*7)*1.1); }
  }

  function core(t){                                                // you, in the middle of it all
    const y = Math.sin(t*.5)*.06 - (1-back(t*.8))*4, P = rgb('#ac99ff'), c = (DATA.asks || []).length || all().some(a => a.asks) ? GOLD : P;
    for (const [q, w] of spiral(7)){ const [x, z] = hexAt(q, w), out = q || w; draw('hex', scale(spot(x, y - (out ? .10 : 0), z), .985, out ? 1.5 : 2.6, .985), P, 0, 4, out ? .55 : 1.3, x+z, .3); }
    for (let i = 0; i < 4; i++) draw('hex', scale(ry(spot(0, y + .34 + i*.40 + Math.sin(t*1.1+i)*.02, 0), t*.16*(i%2 ? 1 : -1)), .74 - i*.115, .27, .74 - i*.115), i % 2 ? GOLD : P, .5, 6, 0, 0, i*.27);
    draw('gem', scale(ry(spot(0, y + 2.45 + Math.sin(t*1.2)*.07, 0), t*.7), .30, .46, .30), c, 2.3);
    [[1.25, .5, .35], [1.55, -.36, -.5], [1.85, .27, .8]].forEach(([q, sp, tl]) => draw('thin', scale(rz(rx(ry(spot(0, y + 1.35, 0), t*sp), tl), tl*.5), q), c, 1.6));
    draw('open', scale(spot(0, y + 2.5, 0), .10, 14, .10), c, .9, 12); light(0, y + 2.6, 0, c, 2, .42);
  }

  function arc(A, B, k, h){ const u = 1-k, my = Math.max(A[1], B[1]) + h; return [u*u*A[0] + u*k*(A[0]+B[0]) + k*k*B[0], u*u*A[1] + 2*u*k*my + k*k*B[1], u*u*A[2] + u*k*(A[2]+B[2]) + k*k*B[2]]; }
  function particles(t){
    const R = world.radius*1.25, now = Date.now(), top = [0, 2.9, 0], head = b => b && b.px !== undefined ? [b.px, b.py + 1.05, b.pz] : null;
    for (let i = 0; i < 190; i++){ const a = i*2.399, r = Math.sqrt((i+.5)/190)*R, s = i*12.9898; spark(Math.cos(a+t*.008)*r + Math.sin(t*.3+s)*.6, -1.9 + ((i*.618) % 1)*6 + Math.sin(t*.4+s)*.5, Math.sin(a+t*.008)*r, .045 + .035*((i*.37) % 1), i % 3 ? SK.colors.tint : HONEY, .35 + .4*Math.sin(t*1.3+s)); }
    for (const l of (DATA.links || []).slice(0, 60)){               // who talks to whom: dotted arcs, brighter when recent
      const from = l.from === '@you' ? null : named(l.from), A = l.from === '@you' ? top : head(from), B = head(named(l.to)); if (!A || !B) continue;
      const old = (now - Date.parse(l.last))/60000, k0 = old < 15 ? .8 : old < 120 ? .32 : focus ? .12 : 0; if (!k0) continue;
      const d = Math.hypot(A[0]-B[0], A[2]-B[2]), n = Math.min(40, 8 + d*3.2|0), c = from ? from.color : GOLD;
      for (let i = 0; i < n; i++){ const k = (i/n + t*.035) % 1; spark(...arc(A, B, k, .8 + d*.42), .05, c, k0*Math.min(1, k*8, (1-k)*8)); }
    }
    for (let i = comets.length-1; i >= 0; i--){                      // a message on its way
      const q = comets[i], k = (t-q.t)/q.d, A = q.from ? head(q.from) : top, B = head(q.to);
      if (k >= 1 || !A || !B){ comets.splice(i, 1); if (k >= 1 && B){ q.to.hop = 1; burst(q.to, q.c, 46); wave(B[0], B[2], .7); } continue; }
      const h = 1 + Math.hypot(A[0]-B[0], A[2]-B[2])*.42, go = k*k*(3-2*k);
      for (let j = 0; j < 34 && go - j*.011 > 0; j++){ const p = arc(A, B, go - j*.011, h), w = Math.sin(j*2.1+t*9)*.012*j; spark(p[0]+w, p[1]+w*.6, p[2]-w, (j ? .24 : .52)*(1-j/36), j ? q.c : WHITE, (1-j/34)*(j ? 1 : 1.6)); }
      light(...arc(A, B, go, h), q.c, 2.4, .7);
    }
    for (let i = bursts.length-1; i >= 0; i--){
      const q = bursts[i], k = (t-q.t)/1.5; if (k >= 1 || q.b.px === undefined){ bursts.splice(i, 1); continue; }
      for (let j = 0; j < q.n; j++){ const a = j*2.399, u = ease(k)*(.5 + ((j*.618) % 1)*1.5), el = ((j*.377) % 1)*1.9;
        spark(q.b.px + Math.cos(a)*u, q.b.py + 1 + el*ease(k)*1.1 - k*k*1.6, q.b.pz + Math.sin(a)*u, .10*(1-k*.6), j % 3 ? q.c : WHITE, (1-k)*(1-k)*1.3); }
    }
  }

  // ------------------------------------------------------------ names and speech over the bees
  const tags = new Map(), labels = box.querySelector('#h-labels'); let tagsAt = 0, covered = [];
  function tagFor(key, cls, html, rank){
    let g = tags.get(key); if (!g){ g = {el:document.createElement('div')}; g.el.className = 'h-tag ' + cls; g.el.style.opacity = 0; labels.append(g.el); tags.set(key, g); }
    g.used = true; g.rank = rank; if (g.html !== html){ g.html = html; g.el.innerHTML = html; g.w = g.el.offsetWidth; g.h = g.el.offsetHeight; }
    return g;
  }
  function writeTags(){
    tags.forEach(g => g.used = false);
    for (const s of world.islands.values()){
      const p = project(s.name); if (!p) continue; const c = counts(p.agents);
      tagFor('p:' + s.name, 'isle', `<b>${e(p.emoji)} ${e(projName(p.name))}</b><small>${Object.entries(c).filter(([, n]) => n).map(([k, n]) => `<i style="color:${STATE[k]}">●</i> ${n}`).join('  ')}${s.day ? '  🍯 ' + fmtTok(s.day) : ''}</small>`, focus === s.name ? 2.5 : 1.5).s = s;
    }
    for (const b of world.bees.values()){
      const on = SEL === b.id || hover === b.id, z = b.a.status === 'sleeping'; if (z && !on && cam.dist > 9) continue;
      const full = on || b.mood === 'ask' || cam.dist < 17 && !z;
      const g = tagFor(b.id, 'bee', `<b><i style="background:${STATE[b.mood]}"></i>${e(short(b.a.title, 28))}</b>${full ? `<span>${e(short(speech(b.a), 64))}</span>` : ''}`, on ? 0 : {ask:.5, stuck:.7, working:1, waiting:2}[b.mood] || 4);
      g.b = b; g.el.classList.toggle('need', b.mood === 'ask');
    }
    for (const [k, g] of tags) if (!g.used){ g.el.remove(); tags.delete(k); }
  }
  function names(t){
    if (t > tagsAt){ tagsAt = t + .25; writeTags(); }                // the text four times a second, the place every frame
    const taken = [...covered];
    for (const g of [...tags.values()].sort((a, b) => a.rank-b.rank)){
      const o = g.b || g.s, R = g.b ? 0 : o.R + .1,        // an island's name lies at its shore, on your side
        p = o.px !== undefined && t > o.born + .6 && G.project(o.px + Math.sin(cam.yaw)*R, o.py + (g.b ? 1.42 : -1.1), o.pz + Math.cos(cam.yaw)*R); let show = !!p;
      if (show){
        const x = p[0]-g.w/2, y = p[1]-g.h, r = [x-5, y-3, x+g.w+5, y+g.h+3];
        if (p[0] < -40 || p[0] > innerWidth+40 || p[1] < 40 || p[1] > innerHeight-20) show = false;
        else if (g.rank && taken.some(q => r[0] < q[2] && r[2] > q[0] && r[1] < q[3] && r[3] > q[1])) show = false;
        else { taken.push(r); g.el.style.transform = `translate3d(${x.toFixed(1)}px,${y.toFixed(1)}px,0)`; }
      }
      if (g.show !== show){ g.show = show; g.el.style.opacity = show ? 1 : 0; }
    }
  }

  // ------------------------------------------------------------ the loop: smooth when you move, light when you don't
  let prev = 0, res = Math.min(devicePixelRatio || 1, 1.75)*(G.soft ? .5 : 1), slow = 0, count = 0, ready = false;
  function frame(ms){
    requestAnimationFrame(frame);
    const idle = clock - touched > 5 && clock > 5 && !tour && !comets.length && !bursts.length && Math.abs(goal.dist-cam.dist) < .05, gap = !document.hasFocus() ? 48 : idle || calm ? 30 : 0;
    if (!DATA || !ready || ms - prev < gap) return;
    const real = (ms-prev)/1000, dt = Math.min(real, .06); prev = ms; clock += dt;
    if (!gap && clock > 3){ count++; if (real > .030) slow++; if (count > 90){ if (slow > 55 && res > .55) res *= .85; slow = count = 0; } }   // a slow computer gets a coarser picture
    G.size(innerWidth*res, innerHeight*res); lights.length = 0; G.begin(); moveCamera(dt); eyePos = eyeOf();
    const t = clock; core(t); for (const s of world.islands.values()) island(s, t, dt); particles(t);
    const far = l => Math.hypot(l[0]-cam.x, l[2]-cam.z) - (l[3]+l[4]+l[5])*2; lights.sort((a, b) => far(a)-far(b));
    G.end({eye:eyePos, to:[cam.x, cam.y, cam.z], fov:.62, lens:[cam.sx, cam.sy], t, sun:[.55, .85, .5], colors:SK.colors, stars:SK.stars, lights, floorY:FLOOR,
      waves:waves.map(w => [w.x, w.z, clamp((t-w.t)/3.2), w.s]), tilt:small() ? 0 : clamp(1.25 - cam.dist/60)*.85, fade:ease(t/1.6), range:clamp(cam.dist*.75, 9, 46)});
    names(t);
  }

  // ------------------------------------------------------------ hands: mouse, touch, keys
  const touches = new Map(); let drag = null;
  function hit(x, y){
    let best = null, bd = 1e9;
    for (const b of world.bees.values()) if (b.px !== undefined){ const p = G.project(b.px, b.py + .5, b.pz), d = p && Math.hypot(p[0]-x, p[1]-y); if (p && d < Math.max(20, innerHeight*.94/p[2]) && d < bd){ bd = d; best = b; } }
    if (best) return {b:best};
    for (const s of world.islands.values()) if (s.px !== undefined){ const p = G.project(s.px, s.py + .7, s.pz); if (p && Math.hypot(p[0]-x, p[1]-y) < Math.max(26, innerHeight*1.1/p[2]*s.R)) return {s}; }
    return null;
  }
  function pan(dx, dy){ const k = cam.dist*.65/innerHeight, c = Math.cos(cam.yaw), s = Math.sin(cam.yaw), f = dy*k/Math.max(.35, Math.sin(cam.pitch)), m = world.radius*1.1; goal.x = clamp(goal.x - dx*k*c - f*s, -m, m); goal.z = clamp(goal.z + dx*k*s - f*c, -m, m); }
  const orbit = (dx, dy) => { goal.yaw -= dx*.0052; goal.pitch = clamp(goal.pitch + dy*.0042, .12, 1.45); };
  const zoom = k => goal.dist = clamp(goal.dist*k, 4.2, 100);
  const hands = () => { touched = clock; if (tour) setTour(false); };
  canvas.oncontextmenu = ev => ev.preventDefault();
  canvas.onpointerdown = ev => { canvas.setPointerCapture(ev.pointerId); touches.set(ev.pointerId, [ev.clientX, ev.clientY]); if (touches.size === 1) drag = {moved:0, turn:ev.button > 0 || ev.shiftKey}; hands(); closePick(); document.activeElement?.blur(); };
  canvas.onpointermove = ev => {
    const p = touches.get(ev.pointerId);
    if (!p || !drag){ const h = hit(ev.clientX, ev.clientY); hover = h?.b?.id || null; canvas.style.cursor = h ? 'pointer' : ''; return; }
    const dx = ev.clientX-p[0], dy = ev.clientY-p[1]; touched = clock;
    if (touches.size === 2){                                         // two fingers: pinch, turn, tilt
      const o = [...touches].find(([id]) => id !== ev.pointerId)[1], a = [p[0]-o[0], p[1]-o[1]], b = [ev.clientX-o[0], ev.clientY-o[1]], r = Math.atan2(b[1], b[0]) - Math.atan2(a[1], a[0]);
      zoom(clamp(Math.hypot(...a)/Math.max(20, Math.hypot(...b)), .8, 1.25)); if (Math.abs(r) < 1) goal.yaw += r; goal.pitch = clamp(goal.pitch + dy*.002, .12, 1.45); drag.moved = 99;
    } else { drag.moved += Math.abs(dx) + Math.abs(dy); if (drag.moved > 5) (drag.turn ? orbit : pan)(dx, dy); }
    touches.set(ev.pointerId, [ev.clientX, ev.clientY]);
  };
  canvas.onpointerup = canvas.onpointercancel = ev => {
    touches.delete(ev.pointerId); if (touches.size) return; const d = drag; drag = null;
    if (!d || d.moved > 5 || d.turn || ev.type !== 'pointerup') return;
    const h = hit(ev.clientX, ev.clientY); if (h?.b) pickBee(h.b.id); else if (h?.s) go(h.s.name); else if (SEL) closePanel();
  };
  canvas.onpointerleave = () => hover = null;
  canvas.ondblclick = ev => { if (!hit(ev.clientX, ev.clientY)) home(); };
  canvas.addEventListener('wheel', ev => { ev.preventDefault(); hands(); Math.abs(ev.deltaX) > Math.abs(ev.deltaY) ? orbit(-ev.deltaX*.6, 0) : zoom(Math.exp(clamp(ev.deltaY, -120, 120)*.0016)); }, {passive:false});
  document.addEventListener('keydown', ev => {
    if (!DATA || document.querySelector('.modal-bg') || ev.target.matches('input,textarea,select') || ev.ctrlKey || ev.metaKey || ev.altKey) return;
    const k = ev.key, isles = [...world.islands.keys()], [x, y] = {ArrowLeft:[60,0], ArrowRight:[-60,0], ArrowUp:[0,60], ArrowDown:[0,-60]}[k] || [];
    if (k === '/'){ ev.preventDefault(); field.focus(); } else if (k === '0' || k === 'Escape' || k === 'Home') home(); else if (isles[k-1]) go(isles[k-1]);
    else if (k === 't' || k === 'T') setTour(!tour); else if (k === '+' || k === '=') zoom(.8); else if (k === '-') zoom(1.25);
    else if (x !== undefined){ ev.preventDefault(); hands(); (ev.shiftKey ? orbit : pan)(x, y); }
  });

  // ------------------------------------------------------------ going places
  let to = null, held = false;                                       // who the message bar talks to; held = you chose
  function aim(){
    if (held && agent(to)) return; held = false; const list = all().filter(a => !a.wsl), sel = agent(SEL);
    to = (sel && !sel.wsl ? sel : null || focus && project(focus)?.agents.length && projectLead(focus) || list.find(a => isLead(a) && a.running) || list.find(a => a.running) || list[0])?.id || null;
  }
  function home(){ hands(); held = false; overview(); hud(); }
  function go(name){ hands(); held = false; const s = world.islands.get(name); if (s) toIsland(s); hud(); }
  function pickBee(id){
    const b = world.bees.get(id), a = agent(id), s = a && world.islands.get(a.project); if (!a) return; hands(); held = false;
    if (b) toBee(b); else if (s) toIsland(s); SEL = id; LASTRES = null; pushLayer(); renderPanel(); hud();
  }
  function closePanel(){ SEL = null; $('#panel').classList.remove('open'); dropLayer(); hud(); }
  function setTour(on){ tour = on; tourAt = 0; if (!on) goal.yaw = cam.yaw; tools(); }

  // ------------------------------------------------------------ the panes of glass over the world
  const put = (sel, html) => { const n = box.querySelector(sel); if (n._h === html) return; const f = n.contains(document.activeElement) && document.activeElement.dataset.do, y = n.scrollTop; n.innerHTML = html; n._h = html; n.scrollTop = y; if (f) n.querySelector(`[data-do="${CSS.escape(f)}"]`)?.focus(); };
  const btn = (act, body, title, cls = '') => `<button type="button" class="${cls}" data-do="${e(act)}"${title ? ` title="${e(title)}" aria-label="${e(title)}"` : ''}>${body}</button>`;
  function gauge(p){
    const used = Object.values(p.windows || {}).map(w => w?.used).filter(x => typeof x === 'number'); if (!used.length) return '';
    const left = clamp(100 - Math.max(...used), 0, 100), c = left < 15 ? STATE.stuck : left < 35 ? STATE.ask : STATE.working;
    return `<span class="h-gauge" title="${e(p.name + ' · ' + L('rămas ', 'left ') + Math.round(left) + '%')}"><svg width="30" height="30" viewBox="0 0 36 36" aria-hidden="true"><circle cx="18" cy="18" r="15" fill="none" stroke="#ffffff1c" stroke-width="3.4"/><circle cx="18" cy="18" r="15" fill="none" stroke="${c}" stroke-width="3.4" stroke-linecap="round" stroke-dasharray="${left*.942} 100" transform="rotate(-90 18 18)"/></svg><b>${Math.round(left)}</b></span>`;
  }
  function tools(){
    put('#h-brand', btn('studio', svg(I.back) + '<span>Studio</span>', L('Înapoi în Studio', 'Back to Studio')) + '<strong>Buzzz<em>Hub</em></strong>');
    put('#h-tools', (DATA?.profiles || []).slice(0, 4).map(gauge).join('') + btn('home', svg(I.world), L('Toată lumea (0)', 'The whole world (0)')) + btn('tour', svg(I.film), L('Tur automat (T)', 'Automatic tour (T)'), tour ? 'on' : '')
      + btn('sound', svg(loud ? I.sound : I.mute), L('Sunete', 'Sounds'), loud ? 'on' : '') + btn('feed', svg(I.list), L('Ce se întâmplă acum', 'What happens now'), feedOpen ? 'on' : '') + btn('lang', LANG.toUpperCase(), L('Schimbă limba', 'Change language')));
  }
  const rank = a => a.asks || a.status === 'stuck' ? 0 : a.status === 'working' ? 1 : a.status === 'waiting' ? 2 : 3;
  function dock(){
    if (!DATA) return; const c = counts(all());
    put('#h-dock', `<button type="button" data-do="home" class="${focus ? '' : 'on'}"><i>🐝</i><span>${L('Toată lumea', 'The whole world')}</span><b>${c.working + c.waiting + c.stuck}</b></button>` + [...world.islands.values()].map(s => {
      const p = project(s.name), k = counts(p.agents), n = p.agents.filter(a => a.asks).length, on = focus === s.name;
      return `<button type="button" data-do="go:${e(s.name)}" class="${on ? 'on' : ''}" style="--c:${/^#[0-9a-f]{6}$/i.test(p.color) ? p.color : '#ac99ff'}" aria-expanded="${on}"><i>${e(p.emoji)}</i><span>${e(projName(p.name))}</span>${n ? `<b class="need">${n}!</b>` : k.working ? `<b class="w">${k.working}</b>` : ''}</button>`
        + (on ? `<div class="h-crew">${p.agents.slice().sort((a, b) => rank(a)-rank(b) || a.age-b.age).slice(0, 14).map(a => btn('bee:' + a.id, `<i style="background:${STATE[mood(a)]}"></i><span>${e(short(a.title, 30))}</span>`, word(a), SEL === a.id ? 'on' : '')).join('')}${btn('new', svg(I.plus) + '<span>' + L('Agent nou', 'New agent') + '</span>', '', 'add')}</div>` : '');
    }).join(''));
  }
  function pulse(){
    const c = counts(all()), u = sumUsage(all()), bars = (u.spark || []).slice(-22), top = Math.max(1, ...bars), one = (hex, n, word, more = '') => `<span style="--c:${hex}"><b>${n}</b>${word}${more}</span>`;
    put('#h-pulse', one(STATE.working, c.working, L('lucrează', 'working')) + one(STATE.waiting, c.waiting, L('așteaptă', 'waiting')) + one(STATE.sleeping, c.sleeping, L('dorm', 'asleep'))
      + one(STATE.ask, fmtTok(u.hour?.tok || 0), L('tokeni/oră', 'tokens/hour'), `<svg width="66" height="20" viewBox="0 0 66 20" aria-hidden="true">${bars.map((v, i) => { const h = Math.max(1.5, v/top*20); return `<rect x="${i*3}" y="${20-h}" width="2" height="${h}" rx="1" fill="#ffc24d"/>`; }).join('')}</svg>`));
  }
  function asksBar(){
    const agents = all(), rows = (DATA.asks || []).map(q => ({id:q.id, a:agents.find(a => a.id === q.sid), text:(q.sub ? L('(un sub-agent) ', '(a sub-agent) ') : '') + (q.kind === 'question' ? L('îți pune o întrebare', 'has a question for you') : L('cere permisiunea: ', 'asks permission: ') + (q.tool || ''))}));
    agents.filter(a => a.asks && !rows.some(r => r.a === a)).forEach(a => rows.push({a, text:speech(a)}));
    put('#h-asks', rows.slice(0, 3).map(r => `<div><i>✋</i><p><b>${e(r.a?.title || 'Agent')}</b> ${e(r.text)}</p>${r.a ? btn('bee:' + r.a.id, L('Mergi la el', 'Go there')) : ''}${r.id ? btn('ask:' + r.id, L('Răspunde', 'Answer'), '', 'go') : ''}</div>`).join('') + (rows.length > 3 ? `<small>+${rows.length-3}</small>` : ''));
  }
  const ICON = {tool:'⚙️', text:'💬', you:'🙋', ask:'✋', done:'✅', up:'☀️', zz:'🌙', sub:'🐣'};
  function stream(){
    box.classList.toggle('no-feed', !feedOpen);
    put('#h-feed', `<h2>${L('Acum în stup', 'Now in the hive')}</h2><ol>${feed.slice(0, 16).map(f => `<li>${btn('bee:' + f.id, `<i style="--c:${f.hex}">${ICON[f.kind]}</i><p><b>${e(short(f.who, 26))}</b>${f.ts ? `<time>${hhmm(f.ts)}</time>` : ''}<span>${e(short(f.text, 96))}</span></p>`)}</li>`).join('') || `<li class="none">${L('Liniște. Nimeni nu lucrează acum.', 'Quiet. Nobody is working right now.')}</li>`}</ol>`);
  }

  // ------------------------------------------------------------ the message bar
  const form = box.querySelector('#h-say'), picker = box.querySelector('#h-pick'); let field, sending = false, choice = 0;
  function sayBar(){
    form.innerHTML = `<div class="h-quick">${quickCommands().map(([l], n) => `<button type="button" data-quick="${n}">${l}</button>`).join('')}</div>
      <div class="h-line"><button type="button" id="h-to" aria-haspopup="listbox"></button><textarea id="h-text" rows="1" maxlength="50000" aria-label="${L('Mesaj', 'Message')}"></textarea><button id="h-go" aria-label="${L('Trimite', 'Send')}" title="${L('Trimite', 'Send')} (Enter)">${svg(I.send)}</button></div>`;
    const text = field?.value || ''; field = form.querySelector('#h-text'); field.value = text;
    field.oninput = () => {
      field.style.height = 'auto'; field.style.height = Math.max(38, Math.min(132, field.scrollHeight)) + 'px'; form.classList.toggle('has', !!field.value.trim());
      const m = field.value.match(/^@(\S*)$/); if (m) openPick(m[1]); else closePick();
    };
    field.onkeydown = ev => {
      if (!picker.hidden && ['ArrowDown', 'ArrowUp', 'Enter', 'Tab'].includes(ev.key)){ ev.preventDefault(); movePick(ev.key); }
      else if (ev.key === 'Enter' && !ev.shiftKey && !ev.isComposing){ ev.preventDefault(); form.requestSubmit(); }
      else if (ev.key === 'Escape'){ ev.stopPropagation(); if (picker.hidden) field.blur(); else closePick(); }
    };
    form.querySelector('#h-to').onclick = () => { if (picker.hidden){ openPick(''); field.focus(); } else closePick(); };
    form.querySelectorAll('[data-quick]').forEach(b => b.onclick = () => { field.value = quickCommands()[b.dataset.quick][1]; field.oninput(); field.focus(); });
    field.oninput();
  }
  form.onsubmit = async ev => {
    ev.preventDefault(); const text = field.value.trim(), a = agent(to); if (!text || sending) return field.focus();
    if (!a) return toast({ok:false, info:L('Alege întâi un agent.', 'Choose an agent first.')});
    const who = agentAccount(a); if (who.warn && !confirm(who.text + '\n' + L('Continui cu această sesiune?', 'Continue with this session?'))) return;
    sending = true; form.classList.add('busy'); const b = world.bees.get(a.id); if (b && !SEL && !focus) toIsland(b.island);
    const r = await post('/api/send', {id:a.id, text}); sending = false; form.classList.remove('busy'); toast(r);
    if (r.ok){ comet(null, b); chime('msg'); say('you', a, text, new Date().toISOString()); if (field.value.trim() === text){ field.value = ''; field.oninput(); } } load();
  };
  function target(){
    aim(); const a = agent(to), n = form.querySelector('#h-to'), html = (a ? `<i style="background:${STATE[mood(a)]}"></i><span>${e(short(a.title, small() ? 11 : 24))}</span>` : `<span>${L('Alege agentul', 'Choose an agent')}</span>`) + svg(I.down);
    if (n._h !== html) n.innerHTML = n._h = html;
    field.placeholder = !a ? L('Nu ai încă agenți.', 'No agents yet.') : !a.running ? L('Doarme. Mesajul îl trezește.', 'Asleep. A message wakes it.') : small() ? L('Scrie-i…', 'Write…') : L('Scrie-i ceva…  @ alege alt agent', 'Write something…  @ picks another agent');
  }
  function openPick(q){
    q = q.toLowerCase(); const list = all().filter(a => !a.wsl && (a.title + ' ' + projName(a.project)).toLowerCase().includes(q)).sort((a, b) => !!b.running - !!a.running || a.age-b.age).slice(0, 9); choice = 0;
    picker.hidden = false; picker.innerHTML = list.map((a, i) => `<button type="button" data-id="${a.id}" class="${i ? '' : 'on'}"><i style="background:${STATE[mood(a)]}"></i><b>${e(short(a.title, 34))}</b><small>${e(project(a.project)?.emoji || '')} ${e(projName(a.project))} · ${word(a)}</small></button>`).join('') || `<p>${L('Niciun agent cu acest nume.', 'No agent with this name.')}</p>`;
    picker.querySelectorAll('button').forEach(b => b.onclick = () => choose(b.dataset.id));
  }
  function choose(id){ closePick(); if (/^@\S*$/.test(field.value)){ field.value = ''; field.oninput(); } const b = world.bees.get(id); if (b && !SEL) toBee(b); to = id; held = true; hud(); field.focus(); }
  function movePick(k){ const n = [...picker.querySelectorAll('button')]; if (!n.length) return; if (k === 'Enter' || k === 'Tab') return choose(n[choice].dataset.id); choice = (choice + (k === 'ArrowDown' ? 1 : n.length-1)) % n.length; n.forEach((b, i) => b.classList.toggle('on', i === choice)); }
  function closePick(){ picker.hidden = true; }

  function hud(){ if (!DATA) return; tools(); dock(); pulse(); asksBar(); stream(); target(); box.classList.toggle('panel-on', !!SEL);
    covered = [...box.querySelectorAll('#h-asks>div,#h-dock,#h-pulse,.h-quick,.h-line')].concat(feedOpen && !SEL ? box.querySelector('#h-feed') : []).map(n => n.getBoundingClientRect()).filter(r => r.width).map(r => [r.left, r.top, r.right, r.bottom]); }
  box.addEventListener('click', ev => {
    const b = ev.target.closest('[data-do]'); if (!b || !DATA) return; const k = b.dataset.do, n = k.indexOf(':'), cmd = n < 0 ? k : k.slice(0, n), arg = n < 0 ? '' : k.slice(n+1);
    ({studio(){ location.href = location.pathname; }, home, go(){ focus === arg ? home() : go(arg); }, bee(){ pickBee(arg); }, ask(){ askModal(arg); }, new(){ agentForm(focus); }, tour(){ setTour(!tour); },
      lang(){ setLang(LANG === 'ro' ? 'en' : 'ro'); sayBar(); tagsAt = 0; hud(); }, sound(){ loud = !loud; store.set('hiveSound', loud ? 'on' : 'off'); chime('done'); tools(); },
      feed(){ feedOpen = !feedOpen; store.set('hiveFeed', feedOpen ? 'on' : 'off'); hud(); }})[cmd]?.();
  });
  canvas.addEventListener('webglcontextlost', ev => { ev.preventDefault(); setTimeout(() => location.reload(), 1500); }, {once:true});

  sayBar(); requestAnimationFrame(frame);
  return {
    paint(){
      const first = !ready; arrange(clock); notice(); box.querySelector('#h-load').classList.remove('off');
      if (first){ ready = true; overview(); cam.dist = goal.dist*2.1; cam.yaw = goal.yaw + 1.1; box.classList.add('ready'); }
      hud();
    },
    offline(){ box.querySelector('#h-load').classList.add('off'); box.querySelector('#h-load span').textContent = L('BuzzzHub nu răspunde.', 'BuzzzHub does not answer.'); },
    fromChat(){}, home, go, pick:pickBee, cam, goal, world, comet, burst, named, G, quality:() => res, time:() => clock
  };
}
