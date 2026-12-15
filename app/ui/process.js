// Process panel (Andy 2026-12-15 03:13-03:42, thread "Unify training mode and library tabs").
// Training was its own mode (the 4 Train tab changed the whole screen) and the library header held the steps, so it was
// hard to tell when he was training or just browsing. Now:
// - A thin icon strip on the left edge, like Live's browser: folder = Folders, lightbulb = Process. Click the lit icon
//   again to fold the panel away. Pads are hidden for now (Andy 03:38: "remove pads for now, we'll come back to that").
// - Process holds the whole flow for the open folder: 1 Listen, 2 Quick check, 3 Train, 4 Export, Problems, with counts.
//   Picking a step sorts its songs to the top of the library (tinted); the library itself always shows the whole folder.
// - Under the picked step sit its tools: Start scan, Confirm all, the Train checklist for the open song (Start, Parts,
//   Loops + fills, Drums, each with how sure the app is), Export / Cut, the damaged list.
// - Tuning is unified in: each Train step carries its finder's score (click it for the kinds of song), and Learning +
//   Scoreboard sit at the bottom. The old pop-out (setup questions, Learn this, lessons, Fix similar) docks in here too.
// Andy 04:42-04:43: Quick check + Train merge into Learn, so three steps: 1 Listen, 2 Learn, 3 Export (+ Problems)
const PSTEPS = [['listen', 'Listen'], ['answer', 'Learn'], ['ready', 'Export']];
S.corner = localStorage.getItem('stemapp.corner') || 'folders';
S.cornerFold = localStorage.getItem('stemapp.cornerFold') === '1';
const LSTRIP = `<div id="lstrip" role="tablist" aria-orientation="vertical" aria-label="Left panel">
  <button class="lsi" data-corner="folders" role="tab" title="Folders" aria-label="Folders"><svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 5.5h5l2 2h8v8.5h-15z"/></svg></button>
  <button class="lsi" data-corner="process" data-pstep="listen" role="tab" title="Listen: scan the songs" aria-label="Listen"><svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3.5 12.5V11a6.5 6.5 0 0 1 13 0v1.5"/><path d="M3.5 12.5h2.5v4.5h-2.5zM14 12.5h2.5v4.5H14z"/></svg></button>
  <button class="lsi" data-corner="process" data-pstep="answer" role="tab" title="Learn: check the songs, teach the app" aria-label="Learn"><svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 2.5a5 5 0 0 0-3 9v2.5h6v-2.5a5 5 0 0 0-3-9zM7.5 16.5h5M8.5 18.5h3"/></svg></button>
  <button class="lsi" data-corner="process" data-pstep="ready" role="tab" title="Export: write the finished songs for Live" aria-label="Export"><svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8.5 4.5h-4v11h11v-4"/><path d="M11.5 3.5h5v5M16.5 3.5L9.5 10.5"/></svg></button>
  <button class="lsi lprob" data-corner="process" data-pstep="problems" role="tab" title="Problems" aria-label="Problems" style="display:none"><svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 3l7.5 13h-15z"/><path d="M10 8v3.5M10 13.8v.2"/></svg><b class="lbadge"></b></button></div>`;
function procInit() {
  const lc = $('#lcorner'); if (!lc || $('#lstrip')) return;
  lc.insertAdjacentHTML('beforebegin', LSTRIP);
  const cr = $('#crumbs'); if (cr) lc.prepend(cr);  // the folder path heads the left panel (Andy 04:07); the top bar is gone
  const pr = document.createElement('div'); pr.id = 'proc'; pr.setAttribute('aria-label', 'Process'); lc.appendChild(pr);
  pr.addEventListener('click', procClick); pr.addEventListener('change', (e) => { if (e.target.closest('#trainpanel') && typeof trainPanelChange === 'function') trainPanelChange(e); });
  // the pop-out (setup questions, Learn this, lessons, Fix similar) docks inside Process
  const tc = $('#traycol'); if (tc) { tc.classList.add('docked'); S.traycolEl = tc; }
  if (typeof setPadsOpen === 'function' && S.padsOpen) setPadsOpen(false);
  if (typeof loadTuning === 'function') { const lt = loadTuning; loadTuning = async function () { const r = await lt.apply(this, arguments); procRender(true); if (typeof trainOn === 'function' && trainOn()) trainPanel(); return r; }; }
  const rt = renderTray; renderTray = function () { const r = rt.apply(this, arguments); try { procRender(); } catch (x) { console.error(x); } return r; };
  const ln = learnTray; learnTray = function () { const r = ln.apply(this, arguments); try { if (dropOpen() && (S.corner !== 'process' || S.cornerFold)) setCorner('process', 'show'); } catch (x) { console.error(x); } return r; };
  // opening a song turns the panel to that song's step, and keeps the row in view as the library re-sorts
  const os = openSong; openSong = async function (rel) { const r = await os.apply(this, arguments);
    // Andy 04:34 (tapped): the panel follows the song's step; the library keeps its order and just highlights the row
    try { const k = rel && stepKeyOf(rel); if (k && k !== S.lfilter) { if (!S.lorder) S.lorder = S.lfilter; S.lfilter = k; S.trayKey = null; renderTray(); procRender(true); }
      const row = rel && rowEl(rel); if (row) row.scrollIntoView({ block: 'nearest' }); } catch (x) { console.error(x); }
    return r; };
  setCorner(S.corner, 'init');
}
function setCorner(k, how) {  // how: 'click' (the lit icon again folds the panel), 'show' (open it), 'init' (as saved)
  if (how === 'click') S.cornerFold = k === S.corner ? !S.cornerFold : false; else if (how === 'show') S.cornerFold = false;
  S.corner = k; localStorage.setItem('stemapp.corner', k); localStorage.setItem('stemapp.cornerFold', S.cornerFold ? '1' : '0');
  const lc = $('#lcorner'); lc.classList.toggle('proc', k === 'process'); lc.classList.toggle('fold', S.cornerFold);
  const vs = document.querySelector('.vsplit[data-k="treeW"]'); if (vs) vs.style.display = S.cornerFold ? 'none' : '';
  stripLit();
  if (k === 'process' && !S.tuning && S.folder != null && typeof loadTuning === 'function') loadTuning();
  if (typeof applySizes === 'function') applySizes(); procRender(true); if (typeof fitCols === 'function') fitCols(); if (typeof drawMinis === 'function') drawMinis();
  // UX audit Dec 15: Learn's question strip, keys and row cells follow the panel, so redraw them when it changes
  if (how !== 'init' && S.folder != null && typeof renderTray === 'function') { S.trayKey = null; renderTray(); if (S.full && typeof draw === 'function') draw(); if (S.info && typeof updateHdr === 'function') updateHdr(); }
}
/* Andy 09:21 Dec 15: Listen, Learn (lightbulb), Export and Problems are their own icons on the left strip, like Folders.
   The lit icon again folds the panel; the big step numbers at the top of the panel are gone. */
function stripLit() { const cur = S.corner === 'process' && typeof pCur === 'function' && S.folder ? pCur() : null, c = S.pcnt || {};
  document.querySelectorAll('#lstrip .lsi').forEach((b) => { const on = !S.cornerFold && b.dataset.corner === S.corner && (!b.dataset.pstep || b.dataset.pstep === cur); b.classList.toggle('on', on); b.setAttribute('aria-selected', on); });
  const pb = $('#lstrip .lprob'); if (pb) { const n = c.problems || 0; pb.style.display = !n && cur !== 'problems' ? 'none' : ''; pb.querySelector('.lbadge').textContent = n || ''; pb.title = `Problems: ${n} song${n === 1 ? '' : 's'} that failed or are damaged`; } }
document.addEventListener('click', (e) => { const b = e.target.closest('#lstrip .lsi'); if (!b) return; const k = b.dataset.pstep;
  if (!k) return setCorner(b.dataset.corner, 'click');
  if (S.corner === 'process' && !S.cornerFold && typeof pCur === 'function' && pCur() === k) return setCorner('process', 'click');  // lit icon again: fold
  if (S.corner !== 'process' || S.cornerFold) setCorner('process', 'show'); pickStep(k); });

// ---------- how sure the app is, per Train step (Tuning, unified in: Andy 03:30) ----------
const PMARKERS = { 0: ['drop', 'intro'], 2: ['parts', 'section'], 3: ['fills'] };
function pSure(i) {  // [right, of] over the step's finders, from the scoreboard (Drums: the training score)
  if (i === 1) { const v = ((S.train && S.train.score) || {}).drums; return v || [0, 0]; }
  const T = S.tuning, mks = PMARKERS[i]; if (!T || !T.rows || !mks) return [0, 0];
  const rows = T.rows.filter((r) => mks.includes(r.marker)); return [rows.reduce((a, x) => a + x.right, 0), rows.reduce((a, x) => a + x.of, 0)]; }

// ---------- the panel ----------
function procTools(k) {
  const run = S.job && S.job.running, c = S.pcnt || {};
  if (k === 'listen') { const n = startRels().length; return run ? '<div class="ptools"><button class="tb" id="pjobstop" title="Pause the scan; Start scan carries on later">Pause scan</button></div>'
    : `<div class="ptools"><button class="tb ${n ? 'go' : ''}" id="plstart" ${n ? '' : 'disabled'} title="Asks a few setup questions, then listens to every waiting song here">${(c.answer || 0) + (c.ready || 0) ? 'Carry on scan' : 'Start scan'}${n ? ` (${n} not scanned yet)` : ''}</button></div>`; }
  if (k === 'answer') { const n = typeof learnSureRels === 'function' ? learnSureRels().length : 0;
    return `<div class="ptools">${n && !run ? `<button class="tb" id="confirmsure" title="Confirms every song the app is sure of on every line, at once. Quicker, but these don't teach the app (only one-by-one Confirms do).">Confirm all sure (${n})</button>` : ''}</div>`; }  // Bring back moved into Learn's Confirm tab (Andy 06:32)
  if (k === 'easy') return `<div class="ptools">${c.easy && !run ? `<button class="tb go" id="confirmeasy" title="Confirms every Quick check song at once. Skim or preview a few first. Their fills and loops then wait in Train (Loops + fills).">Confirm all (${c.easy})</button>` : ''}${!run ? '<button class="tb" id="easyredo" title="Songs you passed with Confirm all come back (unlocked), so you can check them one by one. Undo after.">↺ Bring back Confirm-all songs</button>' : ''}${S.easyScore && S.easyScore.of ? `<div class="trsub">Quick check was right on ${S.easyScore.right} of ${S.easyScore.of} songs you marked</div>` : ''}</div>`;
  if (k === 'ready') { const ex = exportRels().length, cut = (S.lib || []).filter((d) => (trayOf(d.rel) || {}).cut_ready).length;
    return `<div class="ptools"><button class="tb go" id="ptexport" ${run || !ex ? 'disabled' : ''} title="Write out the finished songs with their final names (asks first, shows examples)">Export${ex ? ` (${ex})` : ''}</button><button class="tb" id="ptcut" ${cut && !run ? '' : 'disabled'} title="${cut ? 'Cut the fill and loop files of every confirmed song whose fills and loops are checked' : 'Nothing to cut yet: check the fills and loops in Train first'}">Cut fills + loops${cut ? ` (${cut})` : ''}</button></div>`; }
  if (k === 'problems') { const dm = (S.lib || []).filter((d) => isDamaged(trayOf(d.rel))).length; return dm ? `<div class="ptools"><button class="tb" id="pdamaged" title="A list of the damaged files to find fresh copies of">Download damaged list (${dm})</button></div>` : ''; }
  return '';
}
const PDESC = { listen: 'Songs the app hasn\'t listened to yet. Start scan finds the tempo, grid and markers.',
  answer: 'Tick what\'s right, fix what isn\'t. Lines the app is sure of come pre-ticked, so Enter confirms them.',
  easy: 'Songs the app is sure about. Skim or play a few, then Confirm all.',
  ready: 'Confirmed songs, waiting to go out to Live. Everything that shapes the Live files is set here, for this folder.',
  problems: 'Songs that failed or have damaged files.' };
const PEMPTY = { listen: 'Every song here has been listened to. New songs dropped into the folder show up here.',
  answer: 'Nothing to learn here right now.', ready: 'Nothing confirmed to export yet. Songs land here after Learn.',
  problems: 'No problems.' };
// the step the panel shows (Andy 04:03: steps are tabs across the top; the panel is the whole step; opens on the step you're on)
function pCur() { const ok = PSTEPS.map((p) => p[0]).concat('problems');
  if (ok.includes(S.lfilter)) return S.lfilter;
  const k = S.song && typeof stepKeyOf === 'function' ? stepKeyOf(S.song) : null, c = S.pcnt || {};
  if (!k && (S.libLoading || !(S.lib || []).length)) return 'answer';  // counts not in yet: don't lock in a step
  // a running scan shows Listen; otherwise Learn first, a paused scan's waiting songs don't take over the folder
  const pick = k || (S.job && S.job.running && c.listen ? 'listen' : ['answer', 'ready', 'listen'].find((x) => c[x])) || 'answer';
  S.lfilter = pick; S.trayKey = null; setTimeout(() => renderTray(), 0); return pick; }
function procRender(force) {
  if (typeof folderRender === 'function') folderRender();
  const pr = $('#proc'); if (!pr) return; if (S.corner !== 'process' || S.cornerFold) { if (pr.innerHTML && !force) return; }
  // counts taken fresh here so the tab numbers always match the Train list (the installer saw Train 18 vs To train 20 once the training data had loaded)
  // a song Claude loaded for training (say a drum groove) belongs in Learn until its asked steps are done; that is only
  // known once the training data is in, so load it with the folder (the installer saw Learn 18 / Export 2 flip to 20 / 0)
  if (S.folder != null && !S.train && !S.trainLoading && typeof trainLoad === 'function') { S.trainLoading = true; trainLoad().finally(() => { S.trainLoading = false; S.trayKey = null; renderTray(); }); }
  if (S.lib && typeof stepKeyOf === 'function') { S.pcnt = { listen: 0, easy: 0, answer: 0, ready: 0, problems: 0 }; for (const d of S.lib) S.pcnt[stepKeyOf(d.rel)]++; }
  const c = S.pcnt || {}, T = S.tuning, L = T && T.learner, B = T && T.board, nReady = Object.values((S.qs && S.qs.types) || {}).filter((y) => y.status === 'result').length;
  const folder = (S.folder || '').replace(/\/$/, '').split('/').pop();
  const cur = pCur(), tabs = PSTEPS.concat(c.problems || cur === 'problems' ? [['problems', 'Problems']] : []);
  const tabH = tabs.map(([k, l], n) => { const on = cur === k, cnt = c[k] || 0, bad = k === 'problems';
    const done = k === 'listen' && !cnt && (S.lib || []).length;  // big numbers (Andy 04:27): large thin numeral, name + count under it
    return `<button class="ptab ${on ? 'cur' : ''} ${bad ? 'bad' : ''} ${done ? 'done' : ''}" data-pstep="${k}" role="tab" aria-selected="${on}" title="${PDESC[k]}${bad ? '' : ` (⌘${n + 1})`}"><span class="pnum">${bad ? '!' : n + 1}</span><span class="psl">${bad ? 'Problems' : l}${done ? ' ✓' : ` <b class="${cnt && (k === 'easy' || k === 'answer') ? 'need' : ''}">${cnt}</b>`}</span></button>`; }).join('');
  // Andy 09:27-09:52 Dec 15 (left panels grill): every panel = coloured ring + key, its list, one orange button pinned at the bottom
  const NAME = { listen: 'Listen', answer: 'Learn', ready: 'Export', problems: 'Problems' };
  const body = cur === 'listen' ? listenPanel()
    : cur === 'answer' ? (S.lhist ? learnHist() : learnHead() + '<div class="ptslot"></div>' + pfoot('', 'answer'))
    : cur === 'ready' ? exportHead() + (c.ready || S.tab === 'export' ? procExport() : `<div class="pdesc">${PEMPTY.ready}</div>` + pfoot('<button class="tb go" disabled>Export</button>'))
    : cur === 'problems' ? problemsPanel()
    : `<div class="pdesc">${PEMPTY[cur] || ''}</div>`;
  const h = S.folder == null ? '<div class="trsub" style="padding:6px 2px">Pick a folder (folder icon, left) to see its steps.</div>'
    : `<div class="phead" title="${esc(S.folder || '')}">${NAME[cur] || ''} <span class="phf">· ${esc(folder || 'Music Stems')}</span></div><div class="ptabs" role="tablist" style="display:none">${tabH}</div><div class="pdock"></div><div class="pbody">${body}</div>`;
  const key = h + '|' + JSON.stringify([S.psOpen || {}, S.lhist, S.boardOpen || {}, S.lessonOpen || {}]); if (!force && key === S.procKey) return procAttach(); S.procKey = key;
  const fo = document.activeElement && pr.contains(document.activeElement) && document.activeElement.dataset.xp;  // keep focus on an Export setting while it redraws
  let hold = $('#tphold'); if (!hold) { hold = document.createElement('div'); hold.id = 'tphold'; hold.style.display = 'none'; document.body.appendChild(hold); }
  for (const el of [S.tpEl, S.traycolEl]) if (el && pr.contains(el)) hold.appendChild(el);  // keep the live parts while the panel redraws
  const sc = pr.scrollTop; pr.innerHTML = h; stripLit(); procAttach(); pr.scrollTop = sc; if (fo) { const el = pr.querySelector(`[data-xp="${fo}"]`); if (el) el.focus(); }
}
function procAttach() {  // the live parts (Train checklist, docked pop-out) are kept as elements and moved into their slots
  const pr = $('#proc'); if (!pr) return;
  const slot = pr.querySelector('.ptslot'), tp = S.tpEl || (slot && typeof tpanelEl === 'function' ? tpanelEl() : null); if (slot && tp && tp.parentElement !== slot) slot.appendChild(tp);
  if (tp && !slot && tp.parentElement && tp.parentElement.id !== 'tphold') { let h = $('#tphold'); if (!h) { h = document.createElement('div'); h.id = 'tphold'; h.style.display = 'none'; document.body.appendChild(h); } h.appendChild(tp); }
  const dk = pr.querySelector('.pdock'), tc = S.traycolEl; if (dk && tc && tc.parentElement !== dk) dk.appendChild(tc);
  if (typeof learnFoot === 'function') learnFoot();
}
async function procClick(e) {
  if (e.target.closest('#trainpanel')) return;  // the Train checklist has its own clicks
  if (e.target.closest('#traycol')) return;      // so does the docked pop-out
  const ps = e.target.closest('[data-psure]'); if (ps) { const i = ps.dataset.psure; S.psOpen = Object.assign({}, S.psOpen, { [i]: !(S.psOpen || {})[i] }); if (typeof trainPanel === 'function') trainPanel(); return procRender(true); }
  if (e.target.closest('.tuning')) { await tuneClick(e); if (typeof trainPanel === 'function') trainPanel(); return procRender(true); }
  const lh = e.target.closest('[data-lhist]'); if (lh) { S.lhist = lh.dataset.lhist === '1'; if (S.lhist && !S.tuning && typeof loadTuning === 'function') loadTuning(); return procRender(true); }
  const ta = e.target.closest('.pfoot [data-ta]'); if (ta) { const k = ta.dataset.ta;
    if (k === 'opennext') { const nx = trainNextAfter(null); if (nx) openSong(nx, false, true); else toast('No songs to learn in this folder.', 3000); return; }
    if (k === 'next') return trainEnter(true); if (k === 'confirm') return trainConfirm(); return; }
  if (e.target.closest('#lnnow')) { await learnerClick(e); return procRender(true); }
  const st = e.target.closest('[data-pstep]'); if (st) return pickStep(st.dataset.pstep);
  const xs = e.target.closest('[data-xp][data-v]'); if (xs) return xpSet(xs.dataset.xp, xs.dataset.v);
  if (e.target.closest('#xpexport')) return xpExport();
  const id = (e.target.closest('button') || {}).id;
  if (id === 'plstart') { if (A.inTray) { A.inTray = false; return setDrop(null); } S.startList = startRels(); S.drop = null; return ask('start'); }
  if (id === 'pjobstop') { try { const r = await api('/api/job/stop', {}); if (!r.ok) toast(r.why || 'Nothing to stop.', 4000); } catch (x) { toast(x.message, 4000); } return refreshTray(); }
  if (id === 'ptexport') return ask('export');
  if (id === 'confirmsure') { const rels = learnSureRels(); if (!rels.length) return; if (!confirm(`Confirm all ${rels.length} song${rels.length === 1 ? '' : 's'} the app is sure of? They don't teach the app (only one-by-one Confirms do).`)) return;
    try { await api('/api/confirm-easy', { rels }); toast(`Confirming ${rels.length} song${rels.length === 1 ? '' : 's'} in the background…`, 5000); } catch (x) { toast(x.message, 5000); } return setTimeout(refreshTray, 4000); }
  if (id === 'ptcut') return cutRegions();
  if (id === 'pretry') { const rels = (S.failedRels || []).filter(startable); if (!rels.length) return toast('Nothing to retry.', 2000); S.startList = rels; S.drop = null; return ask('start'); }
  if (id === 'pdamaged') { location.href = '/api/damaged.csv'; return; }
  if (id === 'ptfix') { if (S.fixOpen) return fixClose(); return openFix(); }
}
// ⌘1-⌘4 pick a step while the library is framed (was ⌘1-⌘7 for the old tabs)
addEventListener('keydown', (e) => { if (!(e.metaKey || e.ctrlKey) || e.altKey || e.shiftKey || !/^[1-3]$/.test(e.key) || typeof S === 'undefined' || !S.libActive || e.target.matches('textarea')) return;
  e.preventDefault(); e.stopImmediatePropagation(); if (S.corner !== 'process' || S.cornerFold) setCorner('process', 'show'); pickStep(PSTEPS[+e.key - 1][0]); }, true);
// Andy 04:34-04:36: clicking a step sorts the library in that step's order (most useful on top), puts back the order if a
// column sort was on, and opens the step's top song (the leave pop-up asks first if the open song has unsaved changes),
// so the panel, the list and the waveform always show the same thing
function pickStep(k) {
  S.lfilter = k; S.lorder = k; S.lsort = null; S.trayKey = null; renderTray(); procRender(true); if (S.info && typeof updateHdr === 'function') updateHdr();  // UX audit Dec 15: the song bar follows the step (Export's name preview)
  const b = tray.querySelector('.lbody'); if (b) b.scrollTop = 0;
  const top = S.stepTop; if (top && top !== S.song && k !== 'listen') openSong(top);
}

// ---------- Export: every setting that shapes the Live files (Andy 04:47-04:53) ----------
// They are the open folder's own settings (the same ones as in the settings window); a change here sticks for the next
// batch. A song's own choice from the waveform (say a Gate launch on its drums) still wins. The .asd files are written
// again from these settings when Export runs, so a change after a Confirm still lands in Live.
function xpLoad() { if (S.xpLoading === S.folder) return; S.xpLoading = S.folder;
  api('/api/preset', { folder: S.folder || '' }).then((r) => { S.xpre = r; S.xpreFolder = S.folder; S.xpLoading = null; procRender(true); }).catch((x) => { S.xpLoading = null; toast(x.message, 4000); }); }
function xpGet(path) { let o = S.xpre && S.xpre.params;  /* the settings may not have loaded yet (Export opened straight after a reload) */ for (const k of path.split('.')) { if (o == null) return undefined; o = o[k]; } return o; }
async function xpSet(path, v) {
  if (!S.xpre) return; if (/^-?\d+(\.\d+)?$/.test(String(v)) && !/launch|quant|sectionBars/.test(path)) v = +v;
  const ks = path.split('.'); let o = S.xpre.params; ks.slice(0, -1).forEach((k) => { o = o[k] || (o[k] = {}); }); o[ks[ks.length - 1]] = v;
  S.xpPrevKey = null; procRender(true); clearTimeout(S.xpT);
  S.xpT = setTimeout(async () => { try {
    if (!S.xpre.name && S.folder) { const own = await api('/api/preset/use', { name: '', folder: S.folder }); S.xpre.name = own.name; }  // "save for this folder": the folder gets its own copy first
    const r = await api('/api/preset/save', { name: S.xpre.name, params: S.xpre.params, folder: S.folder || '' }); S.xpre.name = r.name; toast('Saved for this folder', 1200);
  } catch (x) { toast('Not saved: ' + x.message, 4000); } }, 400);
}
function xpRels() { const all = exportRels(), tk = S.ticked || new Set(); return xpGet('settings.export.which') === 'ticked' ? all.filter((r) => tk.has(r)) : all; }
function xpAnswers() { return { live: xpGet('settings.export.live') || 'no', cut: xpGet('settings.export.cut') || 'yes' }; }
function procExport() {
  if (!S.xpre || S.xpreFolder !== S.folder) { xpLoad(); return '<div class="trsub">Loading the settings…</div>'; }
  const g = xpGet, run = S.job && S.job.running, rels = xpRels(), all = exportRels().length, nT = exportRels().filter((r) => (S.ticked || new Set()).has(r)).length;
  const seg = (path, opts, v) => `<span class="pseg" role="group">${opts.map(([val, l]) => `<button class="${String(v) === String(val) ? 'on' : ''}" data-xp="${path}" data-v="${val}" aria-pressed="${String(v) === String(val)}">${l}</button>`).join('')}</span>`;
  const sel = (path, opts, v, title = '') => `<select class="sel xsel" data-xp="${path}" title="${esc(title)}">${opts.map((o) => { const [val, l] = Array.isArray(o) ? o : [o, o]; return `<option value="${esc(val)}" ${String(v) === String(val) ? 'selected' : ''}>${esc(l)}</option>`; }).join('')}</select>`;
  const A = g('settings.answers') || {}, la = g('settings.launch') || {}, st = g('start') || {};
  const DRM = [['drop', 'On The One'], ['intro', 'On the Intro'], ['first', 'First hit\'s bar']], VT = [['first', 'First note\'s bar'], ['drop', 'On The One'], ['intro', 'On the Intro']];
  const PARTS = [['', 'no']].concat(['Intro', 'Verse 1', 'Pre 1', 'Chorus 1', 'Verse 2', 'Chorus 2', 'Bridge 1', 'Instrumental 1'].map((x) => [`part:${x}`, x]));
  const tc = (t) => `<b class="xt" style="color:${(typeof TXTC !== 'undefined' && TXTC[t]) || (typeof COLORS !== 'undefined' && COLORS[t]) || '#ccc'}">${t}</b>`;
  const row = (t, start) => `${tc(t)}${start}${sel('settings.launch.' + t, LAUNCH, la[t] || (t === 'fill' ? 'Gate' : 'Trigger'), 'How the clip launches in Live')}`;
  const ans = xpAnswers(), pk = JSON.stringify([rels.slice(0, 3), g('settings.export'), S.settings && [S.settings.nOrder, S.settings.nKey, S.settings.nBpm, S.settings.nOff, S.settings.nClash, S.settings.nArt]]);
  if (rels.length && S.xpPrevKey !== pk) { S.xpPrevKey = pk; S.xpPrev = null; api('/api/export/preview', { rels: rels.slice(0, 3), answers: ans }).then((r) => { S.xpPrev = r.examples || []; procRender(true); }).catch(() => { S.xpPrev = []; procRender(true); }); }
  const names = !rels.length ? '<div class="trsub">No songs picked.</div>' : S.xpPrev == null ? '<div class="trsub">Working out the names…</div>'
    : S.xpPrev.length ? S.xpPrev.slice(0, 3).map((e) => `<div class="xname" title="${esc(e.from)}">${esc(String(e.to).split('/').pop())}</div>`).join('') : '<div class="trsub">These songs already have their final names.</div>';
  const lab = (o, v) => ((o.find((x) => String(x[0]) === String(v)) || [])[1] || v);
  const fold = (k, title, sum, inner) => `<details class="xfold" data-xf="${k}" ${(S.xpOpen || new Set()).has(k) ? 'open' : ''}><summary><b>${title}</b><span class="xsum">${sum}</span></summary><div class="xfb">${inner}</div></details>`;
  const sumSongs = S.tab === 'export' ? `Live tags ${ans.live === 'yes' ? 'on' : 'off'}` : `${(g('settings.export.which') || 'all') === 'ticked' ? `Picked only (${nT})` : `All ${all} confirmed`} · Live tags ${ans.live === 'yes' ? 'on' : 'off'}`;
  const sumClips = `drm ${lab(DRM, A.drm || 'drop')} · ton/vox ${lab(VT, A.vt || 'first')} · Quantize ${g('settings.quant') || 'Global'}`;
  const sumLv = ['drm', 'ton', 'vox'].map((t) => `${t} ${st[t] ?? (t === 'drm' ? -20 : -40)}`).join(' · ') + ' dB';
  const sumLf = `Loop ${(g('settings.loopOn') || 'On') === 'On' ? 'on' : 'off'} · Cut fills ${ans.cut === 'yes' ? 'on' : 'off'}`;
  const sumNames = rels.length && (S.xpPrev || []).length ? esc(String(S.xpPrev[0].to).split('/').pop()) : 'Naming rule in ⚙ › Names';
  // Andy 16:05 Dec 15 (layout grill Q10): settings fold into one-line groups so the Export button never hides them
  return `<div class="xp">
    ${fold('songs', 'Songs', sumSongs, `
    <div class="xrow"><span>Which</span>${seg('settings.export.which', [['all', `All ${all} confirmed`], ['ticked', `Picked only (${nT})`]], g('settings.export.which') || 'all')}</div>
    <div class="xrow"><span title="Live must be closed: tags go on after the rename (Key, e.g. Key|A#m, and stem type)">Live browser tags</span>${seg('settings.export.live', [['yes', 'On'], ['no', 'Off']], ans.live)}</div>
    `)}
    ${fold('clips', 'Clips', sumClips, `
    <div class="xgrid"><span></span><span class="xh">Starts</span><span class="xh">Launch</span>
      ${row('drm', sel('settings.answers.drm', DRM, A.drm || 'drop', 'Where drum clips start'))}
      ${row('ton', sel('settings.answers.vt', VT, A.vt || 'first', 'Where tonal and vocal clips start (one setting for both)'))}
      ${row('vox', `<span class="xsame">same as ton</span>`)}
      ${row('ful', `<span class="xsame">from its warp</span>`)}
      ${row('fill', `<span class="xsame">on the fill</span>`)}</div>
    <div class="xsub" title="Overrides the start above for that stem, e.g. drums from Chorus 1">Start at a part instead</div><div class="xtrio">${['drm', 'ton', 'vox'].map((t) => `<label class="xcell">${tc(t)}${sel('settings.answers.from_' + t, PARTS, A['from_' + t] || '')}</label>`).join('')}</div>
    <div class="xrow"><span>Quantize</span>${sel('settings.quant', QUANT, g('settings.quant') || 'Global')}</div>
    `)}
    ${fold('levels', 'Levels', sumLv, `
    <div class="xsub" title="Clip volume each stem starts at in Live">Start levels (dB)</div><div class="xtrio">${['drm', 'ton', 'vox'].map((t) => `<label class="xcell">${tc(t)}<input class="sel xnum" type="number" min="-60" max="-5" step="1" data-xp="start.${t}" value="${st[t] ?? (t === 'drm' ? -20 : -40)}" aria-label="${t} start level in dB"></label>`).join('')}</div>
    `)}
    ${fold('lf', 'Loops + fills', sumLf, `
    <div class="xrow"><span>Loop</span>${seg('settings.loopOn', [['On', 'On'], ['Off', 'Off']], g('settings.loopOn') || 'On')}</div>
    <div class="xrow"><span title="Cuts the fill files (and any part loops) of each song whose fills are checked, before the names change">Cut fills</span>${seg('settings.export.cut', [['yes', 'On'], ['no', 'Off']], ans.cut)}</div>
    `)}
    ${fold('names', 'Names', sumNames, `<div class="xsub">Names${rels.length && (S.xpPrev || []).length ? ` <span class="xsame">first ${Math.min(3, S.xpPrev.length)} files</span>` : ''}</div>${names}
    <button class="xlink" data-xpnames title="The naming rule is the same for every folder">Naming rule (every folder) in ⚙ › Names</button>
    <div class="trsub">⚙ keeps the finder and grid settings: they change the markers, not the files.</div>`)}</div>`
    + pfoot(`<button class="tb go" id="xpexport" ${run || !rels.length ? 'disabled' : ''}>Export ${rels.length} song${rels.length === 1 ? '' : 's'}</button>`);
}
async function xpExport() {
  const rels = xpRels(), ans = xpAnswers(); if (!rels.length) return;
  if (!confirm(`Export ${rels.length} song${rels.length === 1 ? '' : 's'}? Clip settings are written again, ${ans.cut === 'yes' ? 'fills and loops cut, ' : ''}then the files get their final names${ans.live === 'yes' ? ' and Live tags (close Live first)' : ''}. Undo rename puts every name back.`)) return;
  localStorage.setItem('ans-export', JSON.stringify(Object.assign(JSON.parse(localStorage.getItem('ans-export') || '{}'), ans)));
  try { await api('/api/export', { answers: ans, rels }); toast(`Exporting ${rels.length} song${rels.length === 1 ? '' : 's'}…`, 4000); } catch (x) { toast(x.message, 7000); } refreshTray();
}
document.addEventListener('change', (e) => { const el = e.target.closest && e.target.closest('#proc [data-xp]'); if (!el || el.dataset.v != null) return; xpSet(el.dataset.xp, el.value); });
document.addEventListener('click', (e) => { if (!e.target.closest('[data-xpnames]')) return; S.prefSec = 'names'; localStorage.setItem('prefSec', 'names'); if (!S.settingsOpen && typeof COG !== 'undefined') COG.onclick(); else if (typeof showPrefSec === 'function') showPrefSec(); });
whenReady(procInit);

document.addEventListener('toggle', (e) => { const d = e.target; if (!d.dataset || !d.dataset.xf) return; S.xpOpen = S.xpOpen || new Set(); if (d.open) S.xpOpen.add(d.dataset.xf); else S.xpOpen.delete(d.dataset.xf); }, true);
