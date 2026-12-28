// 🎨 Colours for code: comments, texts, numbers and keywords. One small pass over the raw text; every piece is escaped
// on its own, so code can never become part of the page.
(() => {
  const KIND = {py:'py', python:'py', rb:'py', sh:'sh', bash:'sh', zsh:'sh', shell:'sh', console:'sh', ps1:'sh', powershell:'sh', yml:'sh', yaml:'sh', toml:'sh', ini:'sh', dockerfile:'sh',
    js:'c', jsx:'c', ts:'c', tsx:'c', mjs:'c', cjs:'c', javascript:'c', typescript:'c', json:'c', jsonc:'c', java:'c', kt:'c', kts:'c', swift:'c', go:'c', rs:'c', rust:'c', c:'c', h:'c', cpp:'c', hpp:'c', cs:'c', csharp:'c', php:'c', dart:'c', scala:'c', gradle:'c',
    css:'css', scss:'css', less:'css', html:'x', htm:'x', xml:'x', svg:'x', vue:'x', svelte:'x', sql:'sql', lua:'sql', diff:'diff', patch:'diff'};
  const WORDS = {
    py: 'and as assert async await break class continue def del elif else end except False finally for from global if import in is lambda None nonlocal not or pass raise return self True try unless while with yield',
    sh: 'case do done elif else esac exit export fi for function if in local param return then true false null while',
    c: 'abstract as async await boolean break case catch class const continue default defer delete do else enum export extends extern false final finally fn for from func function go if impl implements import in instanceof int interface internal let long loop match mod mut namespace new nil null of override package private protected public pub readonly return self static string struct super switch this throw throws trait true try type typeof undefined use using val var virtual void when where while yield',
    sql: 'add all alter and as asc begin between by case commit constraint create default delete desc distinct drop else end exists false foreign from function group having if in index inner insert into is join key left like limit local nil not null on or order outer primary references return right rollback select set table then true union unique update values view when where while with',
    css: '', x: '', diff: ''};
  const SETS = Object.fromEntries(Object.entries(WORDS).map(([k, v]) => [k, new Set(v.split(' '))]));
  const TEXTS = `"(?:\\\\.|[^"\\\\\\n])*"|'(?:\\\\.|[^'\\\\\\n])*'`, NUMBER = '\\b(?:0x[\\da-f]+|\\d[\\d_]*(?:\\.\\d+)?(?:e[+-]?\\d+)?)\\b', NAME = '[A-Za-z_$][\\w$]*';
  // group 1: comment, 2: text, 3: number, 4: name
  const RULES = Object.fromEntries(Object.entries({
    py: `(#[^\\n]*)|("""[\\s\\S]*?(?:"""|$)|'''[\\s\\S]*?(?:'''|$)|${TEXTS})|(${NUMBER})|(${NAME})`,
    sh: `((?:^|\\s)#[^\\n]*)|(${TEXTS})|(${NUMBER})|(${NAME})`,
    c: `(\\/\\/[^\\n]*|\\/\\*[\\s\\S]*?(?:\\*\\/|$))|(\`(?:\\\\[\\s\\S]|[^\`\\\\])*\`|${TEXTS})|(${NUMBER})|(${NAME})`,
    sql: `(--[^\\n]*|\\/\\*[\\s\\S]*?(?:\\*\\/|$))|(${TEXTS})|(${NUMBER})|(${NAME})`,
    css: `(\\/\\*[\\s\\S]*?(?:\\*\\/|$))|(${TEXTS}|#[\\da-f]{3,8}\\b)|(-?\\b\\d+(?:\\.\\d+)?(?:[a-z]+|%)?)|((?:--)?[a-z][\\w-]*(?=\\s*:))`,
    x: `(<!--[\\s\\S]*?(?:-->|$))|(=\\s*"[^"]*"|=\\s*'[^']*')|(?!)()|(<\\/?[A-Za-z][\\w:-]*|\\/?>)`,
  }).map(([k, v]) => [k, new RegExp(v, k === 'sql' || k === 'css' ? 'gim' : 'gm')]));
  const kindOf = name => { const s = String(name || '').toLowerCase().split(/[\\/]/).pop(); return KIND[s] || KIND[s.split('.').pop()] || ''; };

  // name: a language ("python") or a file name ("server.py"); an unknown one stays plain
  window.paintCode = (text, name) => {
    const kind = kindOf(name), src = String(text ?? '');
    if (kind === 'diff') return src.split('\n').map(l => { const c = /^\+(?!\+\+)/.test(l) ? 'add' : /^-(?!--)/.test(l) ? 'del' : /^@@/.test(l) ? 'kc' : ''; return c ? `<span class="${c}">${esc(l)}</span>` : esc(l); }).join('\n');
    if (!kind || src.length > 400000) return esc(src);
    const words = SETS[kind];
    let out = '', at = 0;
    for (const m of src.matchAll(RULES[kind])){
      const c = m[1] ? 'kc' : m[2] ? 'ks' : m[3] ? 'kn' : m[4] && (kind === 'css' || kind === 'x' || words.has(kind === 'sql' ? m[4].toLowerCase() : m[4])) ? 'kw' : '';
      if (!c) continue;
      out += esc(src.slice(at, m.index)) + `<span class="${c}">${esc(m[0])}</span>`;
      at = m.index + m[0].length;
    }
    return out + esc(src.slice(at));
  };

  window.copyText = async text => {
    try { await navigator.clipboard.writeText(text); }
    catch {                                              // a page that is not on https or localhost
      const x = document.createElement('textarea'); x.value = text; x.style.cssText = 'position:fixed;opacity:0'; document.body.appendChild(x); x.select();
      try { document.execCommand('copy'); } finally { x.remove(); }
    }
    toast({ok:true, info:rt('Copiat','Copied')});
  };
  document.addEventListener('click', e => {
    const b = e.target.closest?.('.k-copy');
    if (b){ e.stopPropagation(); copyText(b.parentNode.querySelector('code').textContent); }
  }, true);
})();
