'use strict';
// One look for every left panel (Andy 2026-12-15 09:27-09:52, thread "Unify the Process panels"): a big ring split by
// colour at the top with a key under it (click a name to jump the library to those songs), the panel's own list in the
// middle, and one orange button pinned at the bottom. Folders, Listen, Learn, Export and Problems all follow it.
const RC = { green: '#5fbf6a', orange: '#ffa529', blue: '#4aa3e0', grey: '#5a5a5a', red: '#e05a4a', amber: '#e0904a', purple: '#9a7fd0' };
function bigRing(segs, top, sub, attrs = '', tip = '') {
  const R = 56, C = 2 * Math.PI * R, tot = segs.reduce((a, s) => a + (s[0] || 0), 0), live = segs.filter((s) => s[0] > 0).length, gap = live > 1 ? 3 : 0;
  let off = 0, arcs = '';
  for (const [n, col] of segs) { if (!(n > 0) || !tot) continue; const len = C * n / tot, d = Math.max(len - gap, 1.5);
    arcs += `<circle cx="66" cy="66" r="${R}" fill="none" stroke="${col}" stroke-width="8" stroke-dasharray="${d.toFixed(1)} ${C.toFixed(1)}" stroke-dashoffset="${(-off).toFixed(1)}" transform="rotate(-90 66 66)"/>`; off += len; }
  return `<div class="bring" ${attrs} ${tip ? `title="${esc(tip)}"` : ''}><svg width="132" height="132" viewBox="0 0 132 132" aria-hidden="true"><circle cx="66" cy="66" r="${R}" fill="none" stroke="#333" stroke-width="8"/>${arcs}<text x="66" y="66" text-anchor="middle" class="brt">${esc(String(top))}</text><text x="66" y="86" text-anchor="middle" class="brs">${esc(sub)}</text></svg></div>`; }
// rows: [colour, count, name, jump (data attribute string or ''), tip]
function ringKey(rows) { return `<div class="rkey">${rows.map(([col, n, l, j, tip]) => `<${j ? 'button' : 'div'} class="rk ${j ? '' : 'static'}" ${j || ''} ${tip ? `title="${esc(tip)}"` : ''}><i style="background:${col}"></i><span>${l}</span><b>${typeof n === 'number' ? n.toLocaleString() : n}</b></${j ? 'button' : 'div'}>`).join('')}</div>`; }
const pfoot = (inner, k = '') => `<div class="pfoot" ${k ? `data-pf="${k}"` : ''}>${inner}</div>`;
const rcap = (t) => `<div class="rcap">${t}</div>`;
const songName = (rel) => esc(String(rel).split('/').pop().replace(/\.(flac|wav)$/i, '').replace(/ \(ful\)$/, ''));

// ---------- jumping the library (the key's names) ----------
const RJUMP = {
  listenWait: (x) => !x || ['waiting', 'queued'].includes(x.st), listenRun: (x) => x && x.st === 'running', scanned: (x) => x && x.st === 'done',
  ready: (x) => x && !x.exported && stageOf(x) === 'ready', exported: (x) => x && x.exported,
  failed: (x) => songState(x) === 'failed', damaged: (x) => songState(x) === 'damaged', nobeat: (x) => songState(x) === 'nobeat',
};
function rJump(step, kind) {
  if (step && S.lfilter !== step) { S.lfilter = step; S.lorder = step; S.lsort = null; S.trayKey = null; renderTray(); procRender(true); } else { S.lorder = step || S.lorder; S.lsort = null; S.trayKey = null; renderTray(); }
  const f = RJUMP[kind], row = f && rowEl(listRels().find((rel) => f(trayOf(rel))));
  if (!kind) return; if (!row) return toast('No songs there.', 1500);
  row.scrollIntoView({ block: 'start', behavior: 'smooth' }); row.classList.add('tflash'); setTimeout(() => row.classList.remove('tflash'), 900);
}
document.addEventListener('click', (e) => { const j = e.target.closest('[data-rjump]'); if (!j) return; e.stopPropagation(); const [step, kind] = j.dataset.rjump.split('|');
  if (S.corner !== 'process' || S.cornerFold) setCorner('process', 'show'); rJump(step, kind); }, true);
function flashRow(rel) { const row = rowEl(rel); if (!row) return toast('That song isn\'t in the open folder\'s list.', 2000); row.scrollIntoView({ block: 'center', behavior: 'smooth' }); row.classList.add('tflash'); setTimeout(() => row.classList.remove('tflash'), 900); }
document.addEventListener('click', (e) => { const j = e.target.closest('[data-rrow]'); if (j) { e.stopPropagation(); flashRow(j.dataset.rrow); } }, true);

// ---------- Folders ----------
// finished = confirmed (waiting for Export or exported), in progress = scanned or scanning but not finished, not started = no
// tray row yet. Worked out from the whole tray (every folder) plus the songs the drive tree counted.
function folderStats() {
  const key = (S.tray || []).length + '|' + (S.trayV || '') + '|' + (S.tree || []).length; if (S.fsKey === key && S.fstats) return S.fstats;
  const tree = S.tree || [], refs = tree.filter((f) => f.depth === 0 && f.rel !== '').map((f) => f.rel), isRef = (r) => refs.some((q) => r === q || r.startsWith(q + '/'));
  const st = {}, get = (f) => (st[f] = st[f] || { n: 0, fin: 0, prog: 0 });
  for (const x of S.tray || []) { const k = x.st === 'done' && stageOf(x) === 'ready' ? 'fin' : 'prog', ps = x.rel.split('/'); ps.pop();
    if (!isRef(x.rel)) get('')[k]++; for (let i = 1; i <= ps.length; i++) get(ps.slice(0, i).join('/'))[k]++; }
  for (const f of tree) { const under = (g) => f.rel === '' ? !isRef(g.rel) : g.rel === f.rel || g.rel.startsWith(f.rel + '/'), n = tree.filter(under).reduce((a, g) => a + (g.n || 0), 0), s = get(f.rel); s.n = Math.max(n, s.fin + s.prog); }
  S.fsKey = key; S.fstats = st; return st; }
function folderRender() {
  const lc = $('#lcorner'); if (!lc) return; let fh = $('#fhead'), ff = $('#ffoot');
  if (!fh) { fh = document.createElement('div'); fh.id = 'fhead'; const tr = $('#tree'); tr.parentElement.insertBefore(fh, tr); ff = document.createElement('div'); ff.id = 'ffoot'; tr.after(ff);
    ff.addEventListener('click', (e) => { if (e.target.closest('#frescan')) rescanDrive(); }); }
  if (!S.tree || !S.tray) return; const st = folderStats(), all = st[''] || { n: 0, fin: 0, prog: 0 }, not = Math.max(0, all.n - all.fin - all.prog);
  const fold = (S.folder || '').split('/').pop() || 'the library', tip = (w) => `${w} · click to show them in ${fold}`;
  const h = bigRing([[all.fin, RC.green], [all.prog, RC.orange], [not, RC.grey]], all.fin.toLocaleString(), `of ${all.n.toLocaleString()} finished`, '', 'Every song on the drive: finished = set in Learn (waiting for Export or exported)')
    + ringKey([[RC.green, all.fin, 'Finished', 'data-rjump="ready|ready"', tip('Set in Learn')], [RC.orange, all.prog, 'In progress', 'data-rjump="answer|"', tip('Scanned, still to learn')], [RC.grey, not, 'Not started', 'data-rjump="listen|listenWait"', tip('Not scanned yet')]])
    + rcap('Library');
  if (fh.innerHTML !== h) fh.innerHTML = h;
  // each folder row: songs · % finished
  for (const b of document.querySelectorAll('#tree .frow')) { const s = st[b.dataset.rel]; let c = b.querySelector('.fcnt'); if (!c) { c = document.createElement('span'); c.className = 'fcnt'; b.appendChild(c); }
    const t = s && s.n ? `${s.n.toLocaleString()} · ${Math.round(100 * s.fin / s.n)}%` : ''; if (c.textContent !== t) c.textContent = t; b.title = s && s.n ? `${s.n} songs · ${s.fin} finished · ${s.prog} in progress` : b.title; }
  const fb = pfoot('<button class="tb go" id="frescan" title="Look for new or renamed folders and songs on the drive">Rescan drive</button>'); if (ff.innerHTML !== fb) ff.innerHTML = fb;
}

// ---------- Listen ----------
function listenPanel() {
  const lib = S.lib || [], pre = (S.folder || '').replace(/\/?$/, '/'), run = S.job && S.job.running;
  let scanned = 0, now = 0, wait = 0; for (const d of lib) { const x = trayOf(d.rel); if (x && x.st === 'running') now++; else if (!x || ['waiting', 'queued'].includes(x.st)) wait++; else scanned++; }
  const n = startRels().length;
  let h = bigRing([[scanned, RC.green], [now, RC.blue], [wait, RC.grey]], scanned, `of ${lib.length} scanned`)
    + ringKey([[RC.green, scanned, 'Scanned', 'data-rjump="answer|scanned"', 'Songs the app has listened to'], [RC.blue, now, 'Scanning now', now ? 'data-rjump="listen|listenRun"' : '', 'Being scanned right now'], [RC.grey, wait, 'Waiting', wait ? 'data-rjump="listen|listenWait"' : '', 'Not scanned yet']]);
  const j = S.job || {};
  h += `<div class="rnote">${run ? `${esc(j.step || 'Scanning')} ${j.song ? esc(qName(j.song)) : ''}` : wait ? `Paused · ${wait} waiting` : lib.length ? 'Every song here is scanned.' : ''}</div>`;
  const fin = (S.tray || []).filter((x) => x.done_at && x.rel.startsWith(pre)).sort((a, b) => b.done_at - a.done_at).slice(0, 5);
  if (fin.length) h += rcap('Just finished') + fin.map((x) => { const p = songState(x), w = { easy: ['Easy', RC.green], answer: ['Check', RC.orange], nobeat: ['No beat', RC.purple], ready: ['Done', RC.green] }[p] || [p, '#999'];
    return `<button class="rrow" data-rrow="${esc(x.rel)}"><span>${songName(x.rel)}</span><b style="color:${w[1]}">${w[0]}</b></button>`; }).join('');
  h += `<button class="tlink rset" data-rsettings title="Songs at once, splitting, the finder and grid settings">Scan settings in ⚙</button>`;
  h += pfoot(run ? '<button class="tb go" id="pjobstop" title="Pause the scan; Start scan carries on later">Pause scan</button>'
    : `<button class="tb go" id="plstart" ${n ? '' : 'disabled'} title="Asks a few setup questions, then listens to every waiting song here">${scanned ? 'Carry on scan' : 'Start scan'}${n ? ` (${n})` : ''}</button>`);
  return h; }
document.addEventListener('click', (e) => { if (!e.target.closest('[data-rsettings]')) return; S.prefSec = 'beat'; localStorage.setItem('prefSec', 'beat'); if (!S.settingsOpen && typeof COG !== 'undefined') COG.onclick(); else if (typeof showPrefSec === 'function') showPrefSec(); });

// ---------- Learn ----------
function learnCounts() { const lib = S.lib || [], T = (S.train && S.train.songs) || {};
  let done = 0, ans = 0; for (const d of lib) { const k = stepKeyOf(d.rel); if (k === 'ready') done++; else if (k === 'answer') ans++; }
  const open = lib.filter((d) => (T[d.rel] || {}).left_open).length, sure = Math.min(typeof learnSureRels === 'function' ? learnSureRels().length : 0, Math.max(0, ans - open));
  return { done, open, sure, fresh: Math.max(0, ans - open - sure) }; }
function learnHead() { const c = learnCounts(), tot = c.done + c.open + c.sure + c.fresh, run = S.job && S.job.running, bulk = (S.tcounts || [])[2] || 0;
  const nReady = Object.values((S.qs && S.qs.types) || {}).filter((y) => y.status === 'result').length;
  return bigRing([[c.done, RC.green], [c.open, RC.orange], [c.sure, RC.blue], [c.fresh, RC.grey]], c.done, `of ${tot} learned`, 'data-lhist="1" role="button" tabindex="0"', 'What the app has learned: its scores over time, lessons and the songs you taught')
    + ringKey([[RC.green, c.done, 'Learned', 'data-rjump="ready|ready"', 'Songs you set. Click to jump the library there.'], [RC.orange, c.open, 'Started', 'data-tjump="open"', 'Songs you left half done (answers kept). Click to jump there.'],
      [RC.blue, c.sure, 'App is sure, just check', 'data-tjump="sure"', 'The app is sure of every line: open one and press Enter. Click to jump there.'], [RC.grey, c.fresh, 'Not started', 'data-tjump="todo"', 'First of each kind, then the most lines to check. Click to jump there.']])
    + `<div class="rlinks">${c.sure && !run ? `<button class="tlink" id="confirmsure" title="Confirms every song the app is sure of on every line, at once. Quicker, but these don't teach the app (only one-by-one Confirms do).">Confirm all ${c.sure} sure</button>` : ''}${bulk ? `<button class="tlink" id="easyredo" ${run ? 'disabled' : ''} title="Songs you passed with Confirm all come back (unlocked) into Learn, so you can check them one by one. Undo after.">↺ Bring back ${bulk} Confirm-all</button>` : ''}${nReady ? `<button class="tlink amber" id="ptfix" title="A lesson is ready: see what it would change">Fix similar · ${nReady} ready</button>` : ''}</div>`; }
// "What the app has learned" (Andy 09:37-09:39: clicking the Learn ring opens it; ‹ Learn goes back)
function spark(pts, col) { if (!pts || pts.length < 2) return '<svg width="64" height="16"></svg>'; const ys = pts.map((p) => (p[2] ? p[1] / p[2] : 0)), W = 64, H = 16;
  const xy = ys.map((y, i) => [(W * i / (ys.length - 1)).toFixed(1), (H - 2 - (H - 4) * y).toFixed(1)]);
  return `<svg width="${W}" height="${H}" aria-hidden="true"><polyline points="${xy.map((p) => p.join(',')).join(' ')}" fill="none" stroke="${col}" stroke-width="1.5"/><circle cx="${xy[xy.length - 1][0]}" cy="${xy[xy.length - 1][1]}" r="2" fill="${col}"/></svg>`; }
function learnHist() { const T = S.tuning, B = T && T.board, L = T && T.learner, c = learnCounts();
  let h = `<div class="rhd"><button class="tlink" data-lhist="0">‹ Learn</button><b>What the app has learned</b></div>`;
  if (!T) { if (S.folder && typeof loadTuning === 'function') loadTuning(); return h + '<div class="trsub">Loading…</div>'; }
  h += `<div class="trsub" style="margin:0 2px 6px">From your ${c.done} learned song${c.done === 1 ? '' : 's'} here${B && B.songs ? ` and ${B.songs} answers across the library` : ''}.</div><div class="tuning">`;
  if (B) { h += `<div class="rhd2">${rcap('Scores over time')}<button class="tlink" id="bdcheck" ${B.running ? 'disabled' : ''} title="Runs every finder again on all your answers (nothing on your songs changes). Takes a while.">${B.running ? 'Checking…' : 'Check now'}</button></div>`;
    for (const mk of BOARD_ORDER) { const x = (B.markers || {})[mk]; if (!x) continue; const pct = x.of ? Math.round(100 * x.right / x.of) : null, col = pct == null ? '#777' : pct >= 80 ? RC.green : pct >= 40 ? RC.orange : RC.red, open = (S.boardOpen || {})[mk], wrong = x.wrong || [];
      h += `<div class="turow rsc" data-bdmk="${mk}" title="${x.of ? `${x.right} right of ${x.of} · ${x.bar} within a bar` : 'no answers yet'}${wrong.length ? ' · click for the songs it gets wrong' : ''}"><span class="tulab">${esc(x.name)}</span>${spark(((B.trend || {})[mk]) || [], col)}<span class="rpct">${pct == null ? '–' : pct + '%'}</span><span class="rof">${x.of ? `${x.right}/${x.of}` : ''}</span></div>`;
      if (open && wrong.length) h += `<div class="tukind">${wrong.map((r) => `<div class="bdsong" data-bdrel="${esc(r)}">${songName(r)}</div>`).join('')}</div>`; } }
  if (L) h += rcap('Lessons') + learnerHtml(L).replace(/<button class="tb" id="lnnow"[^>]*>[^<]*<\/button>/, '');
  const pre = (S.folder || '').replace(/\/?$/, '/'), bulk = S.bulkSet || new Set(), taught = (S.tray || []).filter((x) => x.reviewed && x.reviewed_at && x.rel.startsWith(pre) && !bulk.has(x.rel)).sort((a, b) => b.reviewed_at - a.reviewed_at);
  if (taught.length) h += rcap('Songs you taught') + taught.slice(0, S.taughtAll ? 400 : 6).map((x) => `<div class="bdsong" data-bdrel="${esc(x.rel)}">${songName(x.rel)}</div>`).join('') + (taught.length > 6 && !S.taughtAll ? `<button class="tlink" data-taughtall>Show all ${taught.length}</button>` : '');
  const run = L && L.run && L.run.running;
  return h + '</div>' + pfoot(`<button class="tb go" id="lnnow" ${run ? 'disabled' : ''} title="Learn from all your answers now (checks every change on the scoreboard; only the ones that help go in)">${run ? 'Learning…' : 'Learn now'}</button>`); }
document.addEventListener('click', (e) => { const t = e.target.closest('[data-taughtall]'); if (t) { S.taughtAll = true; procRender(true); } });
function learnFootHtml() {  // the pinned button under Learn: the same as the song bar's (Next / Set this song), or open the next song
  // UX audit Dec 15: nothing scanned yet = nothing to learn; send him to Listen instead of asking about a raw song
  const c = learnCounts(); if (!(c.open + c.sure + c.fresh)) return c.done ? '<button class="tb go" data-pgo="ready">Every song here is learned: go to Export</button>' : '<button class="tb go" data-pgo="listen">Nothing to learn yet: scan in Listen</button>';
  if (!S.song || !(S.info && S.infoRel === S.song) || (typeof tScanned === 'function' && !tScanned(S.song))) return '<button class="tb go" data-ta="opennext">Open the next song to learn</button>';
  const si = S.tstep || 0, last = typeof tNext === 'function' && tNext(si) == null;
  return `<button class="tb go" data-ta="${last ? 'confirm' : 'next'}" title="${last ? 'Set this song: saves everything you set, closes the padlock, teaches the app, opens the next song (Enter)' : 'Next step (Enter)'}">${last ? 'Set this song' : 'Next'} ↵</button>`; }
document.addEventListener('click', (e) => { const b = e.target.closest('[data-pgo]'); if (!b) return; const ic = document.querySelector(`#lstrip .lsi[data-pstep="${b.dataset.pgo}"]`); if (ic) ic.click(); });
function learnFoot() { const f = $('#proc .pfoot[data-pf="answer"]'); if (!f) return; const h = learnFootHtml(); if (f.innerHTML !== h) f.innerHTML = h; }

// ---------- Export ----------
function exportHead() { const lib = S.lib || []; let ex = 0, bad = 0; for (const d of lib) { const x = trayOf(d.rel); if (x && x.exported) ex++; else if (stepKeyOf(d.rel) === 'problems') bad++; }
  const ready = exportRels().length, not = Math.max(0, lib.length - ex - ready - bad);
  return bigRing([[ex, RC.green], [ready, RC.orange], [not, RC.grey]], ex, `of ${lib.length - bad} exported`)
    + ringKey([[RC.green, ex, 'Exported', ex ? 'data-rjump="ready|exported"' : '', 'Written out for Live with their final names'], [RC.orange, ready, 'Ready to export', ready ? 'data-rjump="ready|ready"' : '', 'Set in Learn, waiting for Export'], [RC.grey, not, 'Not learned yet', 'data-rjump="answer|"', 'Still to scan or learn']]); }

// ---------- Problems ----------
function problemsPanel() { const lib = S.lib || [], g = { failed: [], damaged: [], nobeat: [] };
  for (const d of lib) { const x = trayOf(d.rel), s = songState(x); if (g[s]) g[s].push(x); }
  const why = (x) => { const f = String((x.flags || [])[0] || ''); return /key/i.test(f) ? 'No key' : /damaged|decode|read/i.test(f) ? 'Replace file' : /warp/i.test(f) ? 'Warp failed' : /split/i.test(f) ? 'Split failed' : x.pile === 'nobeat' ? 'No beat' : f ? f.slice(0, 22) : 'Failed'; };
  const n = g.failed.length + g.damaged.length + g.nobeat.length;
  let h = bigRing([[g.failed.length, RC.red], [g.damaged.length, RC.amber], [g.nobeat.length, RC.purple]], n, `problem${n === 1 ? '' : 's'}`)
    + ringKey([[RC.red, g.failed.length, 'Failed', g.failed.length ? 'data-rjump="problems|failed"' : '', 'The scan stopped on these. Retry runs them again.'], [RC.amber, g.damaged.length, 'Damaged files', g.damaged.length ? 'data-rjump="problems|damaged"' : '', 'The audio can\'t be read: find fresh copies'], [RC.purple, g.nobeat.length, 'No beat', g.nobeat.length ? 'data-rjump="problems|nobeat"' : '', 'No steady beat: clips start at the first sound']]);
  for (const [k, l] of [['failed', 'Failed'], ['damaged', 'Damaged files'], ['nobeat', 'No beat']]) if (g[k].length) h += rcap(l) + g[k].slice(0, 60).map((x) => `<button class="rrow" data-rrow="${esc(x.rel)}" title="${esc((x.flags || []).join(' · '))}"><span>${songName(x.rel)}</span><b>${esc(why(x))}</b></button>`).join('');
  if (!n) h += '<div class="pdesc">No problems.</div>';
  const run = S.job && S.job.running, nf = g.failed.length;
  h += pfoot(nf ? `<button class="tb go" id="pretry" ${run ? 'disabled' : ''} title="Scan the failed songs again">Retry ${nf} failed</button>` : g.damaged.length ? `<button class="tb go" id="pdamaged" title="A list of the damaged files to find fresh copies of">Download damaged list (${g.damaged.length})</button>` : '<button class="tb go" disabled>Nothing to fix</button>');
  S.failedRels = g.failed.map((x) => x.rel); return h; }
