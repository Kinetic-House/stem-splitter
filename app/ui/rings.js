'use strict';
// Shared bits of the bottom panels: song counts per folder (Home's step bars). The left panels'
// rings, keys and pinned buttons that used to live here went with the left panel (ADR 0095).
const pfoot = (inner, k = '') => `<div class="pfoot" ${k ? `data-pf="${k}"` : ''}>${inner}</div>`;

// ---------- Folders ----------
// finished = confirmed (waiting for Export or exported), in progress = scanned or scanning but not finished, not started = no
// tray row yet. Worked out from the whole tray (every folder) plus the songs the drive tree counted.
function folderStats() {
  const key = (S.tray || []).length + '|' + (S.trayV || '') + '|' + (S.tree || []).length; if (S.fsKey === key && S.fstats) return S.fstats;
  const tree = S.tree || [], refs = tree.filter((f) => f.depth === 0 && f.rel !== '').map((f) => f.rel), isRef = (r) => refs.some((q) => r === q || r.startsWith(q + '/'));
  const st = {}, get = (f) => (st[f] = st[f] || { n: 0, fin: 0, prog: 0 });
  for (const x of S.tray || []) { const k = x.st === 'done' && songStatus(x.rel).learned ? 'fin' : 'prog', ps = x.rel.split('/'); ps.pop();
    if (!isRef(x.rel)) get('')[k]++; for (let i = 1; i <= ps.length; i++) get(ps.slice(0, i).join('/'))[k]++; }
  for (const f of tree) { const under = (g) => f.rel === '' ? !isRef(g.rel) : g.rel === f.rel || g.rel.startsWith(f.rel + '/'), n = tree.filter(under).reduce((a, g) => a + (g.n || 0), 0), s = get(f.rel); s.n = Math.max(n, s.fin + s.prog); }
  S.fsKey = key; S.fstats = st; return st; }

// ---------- Learn ----------
function learnCounts() {
  const c = statusCounts(), done = c.learned, ans = c.learn, open = c.leftOpen,  /* rules: status.js */ sure = Math.min(typeof learnSureRels === 'function' ? learnSureRels().length : 0, Math.max(0, ans - open));
  return { done, open, sure, fresh: Math.max(0, ans - open - sure) }; }
// The scoreboard that used to follow here (What Scan learned, Lanes, Fix songs) went with the Scores page (Andy's card
// 04:13 Dec 20): the scores live on the Lab tab (tests.js), Fix songs in the folder right-click (shell.js).
