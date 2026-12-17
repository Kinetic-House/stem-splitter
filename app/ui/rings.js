'use strict';
// Shared bits of the bottom panels: song counts per folder (Home's step bars) and Learn › Scores ("What the app has
// learned"). The left panels' rings, keys and pinned buttons that used to live here went with the left panel (ADR 0095).
const RC = { green: tok('ring-done'), orange: tok('needs'), blue: '#4aa3e0', grey: '#5a5a5a', red: '#e05a4a', amber: '#e0904a', purple: '#9a7fd0' };
const pfoot = (inner, k = '') => `<div class="pfoot" ${k ? `data-pf="${k}"` : ''}>${inner}</div>`;
const rcap = (t) => `<div class="rcap">${t}</div>`;
const songName = (rel) => esc(String(rel).split('/').pop().replace(/\.(flac|wav)$/i, '').replace(/ \(ful\)$/, ''));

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
// "What the app has learned" (Andy 09:37-09:39: clicking the Learn ring opens it; ‹ Learn goes back)
function spark(pts, col) { if (!pts || pts.length < 2) return '<svg width="64" height="16"></svg>'; const ys = pts.map((p) => (p[2] ? p[1] / p[2] : 0)), W = 64, H = 16;
  const xy = ys.map((y, i) => [(W * i / (ys.length - 1)).toFixed(1), (H - 2 - (H - 4) * y).toFixed(1)]);
  return `<svg width="${W}" height="${H}" aria-hidden="true"><polyline points="${xy.map((p) => p.join(',')).join(' ')}" fill="none" stroke="${col}" stroke-width="1.5"/><circle cx="${xy[xy.length - 1][0]}" cy="${xy[xy.length - 1][1]}" r="2" fill="${col}"/></svg>`; }
function learnHist() { const T = S.tuning, B = T && T.board, L = T && T.learner, c = learnCounts();
  let h = `<div class="rhd"><button class="tlink" data-lhist="0">‹ Learn</button><b>What the app has learned</b></div>`;
  if (!T) { if (S.folder != null && typeof loadTuning === 'function') loadTuning(); return h + '<div class="trsub">Loading…</div>'; }
  h += `<div class="trsub" style="margin:0 2px 6px">From your ${c.done} learned song${c.done === 1 ? '' : 's'} here${B && B.songs ? ` and ${B.songs} answers across the library` : ''}.</div><div class="tuning">`;
  if (B) { h += `<div class="rhd2">${rcap('Scores over time')}<button class="tlink" id="bdcheck" ${B.running ? 'disabled' : ''} title="Runs every finder again on all your answers (nothing on your songs changes). Takes a while.">${B.running ? 'Checking…' : 'Check now'}</button></div>`;
    for (const mk of BOARD_ORDER) { const x = (B.markers || {})[mk]; if (!x) continue; const pct = x.of ? Math.round(100 * x.right / x.of) : null, col = pct == null ? '#777' : pct >= 80 ? RC.green : pct >= 40 ? RC.orange : RC.red, open = (S.boardOpen || {})[mk], wrong = x.wrong || [];
      h += `<div class="turow rsc" data-bdmk="${mk}" title="${x.of ? `${x.right} right of ${x.of} · ${x.bar} within a bar` : 'no answers yet'}${wrong.length ? ' · click for the songs it gets wrong' : ''}"><span class="tulab">${esc(x.name)}</span>${spark(((B.trend || {})[mk]) || [], col)}<span class="rpct">${pct == null ? '–' : pct + '%'}</span><span class="rof">${x.of ? `${x.right}/${x.of}` : ''}</span></div>`;
      if (open && wrong.length) h += `<div class="tukind">${wrong.map((r) => `<div class="bdsong" data-bdrel="${esc(r)}">${songName(r)}</div>`).join('')}</div>`; } }
  h += laneRowsHtml();
  if (L) h += rcap('Lessons') + learnerHtml(L).replace(/<button class="tb" id="lnnow"[^>]*>[^<]*<\/button>/, '');
  const pre = (S.folder || '').replace(/\/?$/, '/'), bulk = S.bulkSet || new Set(), taught = (S.tray || []).filter((x) => x.reviewed && x.reviewed_at && x.rel.startsWith(pre) && !bulk.has(x.rel)).sort((a, b) => b.reviewed_at - a.reviewed_at);
  if (taught.length) h += rcap('Songs you taught') + taught.slice(0, S.taughtAll ? 400 : 6).map((x) => `<div class="bdsong" data-bdrel="${esc(x.rel)}">${songName(x.rel)}</div>`).join('') + (taught.length > 6 && !S.taughtAll ? `<button class="tlink" data-taughtall>Show all ${taught.length}</button>` : '');
  // Fix songs (was in the ⋯ menu; Andy 23:35 Dec 15: inside Scores)
  const tc = toolCounts(), pl = (n) => `${n} song${n === 1 ? '' : 's'}`;
  h += rcap('Fix songs') + `<div class="fixtools">`
    + `<button class="tlink" data-fix="update" ${tc.run || !tc.old ? 'disabled' : ''} title="Songs saved with older finders get today's Groove, parts and warp (old warps are kept; confirmed songs never change)">Update ${pl(tc.old)} to today's Groove</button>`
    + `<button class="tlink" data-fix="keys" ${tc.run || !tc.fin ? 'disabled' : ''} title="Read the keys again (names change only at Export)">Check keys (${pl(tc.fin)})</button>`
    + `<button class="tlink" data-fix="piles" ${tc.run || !tc.unsorted ? 'disabled' : ''} title="Songs finished before the piles go into Easy / Check / Hard">Sort ${pl(tc.unsorted)} into piles</button></div>`;
  const run = L && L.run && L.run.running;
  return h + '</div>' + pfoot(`<button class="tb go" id="lnnow" ${run ? 'disabled' : ''} title="Learn from all your answers now (checks every change on the scoreboard; only the ones that help go in)">${run ? 'Learning…' : 'Learn now'}</button>`); }
document.addEventListener('click', (e) => { const t = e.target.closest('[data-taughtall]'); if (t) { S.taughtAll = true; procRender(true); } });
document.addEventListener('click', (e) => { const b = e.target.closest('[data-fix]'); if (!b || b.disabled) return; const k = b.dataset.fix; if (k === 'update') replaceSaved(); else if (k === 'keys') checkKeys(); else if (k === 'piles') sortPiles(); });

// ---------- Lanes (Andy 21:40-21:42 Dec 16): a row per Lane, "right N of M" on his finished sections, and its own Learn
// button. Learn re-tunes that Lane's reader on his checked sections and keeps it only if it scores better. Nothing learns
// by itself (a Set song or a lock never re-tunes anything).
const LANE_ROWS = [['chords', 'Chords'], ['drums', 'Drums'], ['vocals', 'Vocals']];
function laneRowsHtml() { const X = S.laneScores;
  if (!X && !S.laneScoresBusy) { S.laneScoresBusy = true; api('/api/lanes/scores').then((r) => { S.laneScores = r; }).catch(() => { S.laneScores = {}; }).finally(() => { S.laneScoresBusy = false; if (S.lhist) procRender(true); }); }
  let h = rcap('Lanes');
  for (const [k, nm] of LANE_ROWS) { const x = (X || {})[k] || {}, pct = x.of ? Math.round(100 * x.right / x.of) : null, col = pct == null ? '#777' : pct >= 80 ? RC.green : pct >= 40 ? RC.orange : RC.red, busy = (S.laneLearning || {})[k], last = (S.laneLearnt || {})[k];
    h += `<div class="turow rsc lanerow" title="${x.of ? `Scan was right on ${x.right} of ${x.of} ${nm.toLowerCase()} blocks in the parts you finished (${x.songs} training song${x.songs === 1 ? '' : 's'})` : 'Finish parts in the Learn steps first'}"><span class="tulab">${nm}</span><span class="rpct" style="color:${col}">${x.of ? `Scan right ${x.right} of ${x.of}` : '–'}</span>${last ? `<span class="trsub">${esc(last)}</span>` : ''}<span style="flex:1"></span><button class="tlink" data-lanelearn="${k}" ${busy || !x.of ? 'disabled' : ''} title="Re-tunes the ${nm.toLowerCase()} reader on your finished parts; kept only if it scores better">${busy ? 'Learning…' : 'Learn'}</button></div>`; }
  return h; }
document.addEventListener('click', async (e) => { const b = e.target.closest('[data-lanelearn]'); if (!b || b.disabled) return; e.preventDefault(); e.stopPropagation(); const k = b.dataset.lanelearn;
  S.laneLearning = Object.assign({}, S.laneLearning, { [k]: true }); procRender(true);
  try { const r = await api('/api/song/lane-learn', { lane: k }), pc = (v) => Math.round(100 * v) + '%';
    const msg = r.why ? r.why : r.kept ? `Kept: ${pc(r.before)} → ${pc(r.after)} right` : `Not kept: no better than ${pc(r.before)}`;
    S.laneLearnt = Object.assign({}, S.laneLearnt, { [k]: msg }); toast(msg, 3500); if (r.kept) { S.laneScores = null; if (typeof SB !== 'undefined') { SB.ton = SB.drm = SB.vox = null; } } }
  catch (y) { toast(y.message, 3000); }
  finally { S.laneLearning = Object.assign({}, S.laneLearning, { [k]: false }); procRender(true); } }, true);
