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
const PSTEPS = [['listen', 'Listen'], ['easy', 'Quick check'], ['answer', 'Train'], ['ready', 'Export']];
S.corner = localStorage.getItem('stemapp.corner') || 'folders';
S.cornerFold = localStorage.getItem('stemapp.cornerFold') === '1';
const LSTRIP = `<div id="lstrip" role="tablist" aria-orientation="vertical" aria-label="Left panel">
  <button class="lsi" data-corner="folders" role="tab" title="Folders" aria-label="Folders"><svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 5.5h5l2 2h8v8.5h-15z"/></svg></button>
  <button class="lsi" data-corner="process" role="tab" title="Process: steps, training and how sure the app is" aria-label="Process"><svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 2.5a5 5 0 0 0-3 9v2.5h6v-2.5a5 5 0 0 0-3-9zM7.5 16.5h5M8.5 18.5h3"/></svg></button></div>`;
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
    try { const k = rel && stepKeyOf(rel); if (k && k !== S.lfilter) { S.lfilter = k; S.trayKey = null; renderTray(); procRender(true);
      const row = tray.querySelector(`.lrow[data-rel="${CSS.escape(rel)}"]`); if (row) row.scrollIntoView({ block: 'nearest' }); } } catch (x) { console.error(x); }
    return r; };
  setCorner(S.corner, 'init');
}
function setCorner(k, how) {  // how: 'click' (the lit icon again folds the panel), 'show' (open it), 'init' (as saved)
  if (how === 'click') S.cornerFold = k === S.corner ? !S.cornerFold : false; else if (how === 'show') S.cornerFold = false;
  S.corner = k; localStorage.setItem('stemapp.corner', k); localStorage.setItem('stemapp.cornerFold', S.cornerFold ? '1' : '0');
  const lc = $('#lcorner'); lc.classList.toggle('proc', k === 'process'); lc.classList.toggle('fold', S.cornerFold);
  const vs = document.querySelector('.vsplit[data-k="treeW"]'); if (vs) vs.style.display = S.cornerFold ? 'none' : '';
  document.querySelectorAll('#lstrip .lsi').forEach((b) => { const on = b.dataset.corner === k && !S.cornerFold; b.classList.toggle('on', on); b.setAttribute('aria-selected', on); });
  if (k === 'process' && !S.tuning && S.folder && typeof loadTuning === 'function') loadTuning();
  if (typeof applySizes === 'function') applySizes(); procRender(true); if (typeof fitCols === 'function') fitCols(); if (typeof drawMinis === 'function') drawMinis();
}
document.addEventListener('click', (e) => { const b = e.target.closest('#lstrip .lsi'); if (b) setCorner(b.dataset.corner, 'click'); });

// ---------- how sure the app is, per Train step (Tuning, unified in: Andy 03:30) ----------
const PMARKERS = { 0: ['drop', 'intro', 'pickup'], 2: ['parts', 'section'], 3: ['fills'] };
function pSure(i) {  // [right, of] over the step's finders, from the scoreboard (Drums: the training score)
  if (i === 1) { const v = ((S.train && S.train.score) || {}).drums; return v || [0, 0]; }
  const T = S.tuning, mks = PMARKERS[i]; if (!T || !T.rows || !mks) return [0, 0];
  const rows = T.rows.filter((r) => mks.includes(r.marker)); return [rows.reduce((a, x) => a + x.right, 0), rows.reduce((a, x) => a + x.of, 0)]; }
function pSureBar(i) { const [r, o] = pSure(i), pct = o ? Math.round(100 * r / o) : 0, open = (S.psOpen || {})[i];
  return `<span class="psure" data-psure="${i}" title="How sure the app is at this step: ${o ? `${r} right of your last ${o} answers` : 'no answers scored yet'}${PMARKERS[i] ? ' · click for each kind of song' : ''}"><span class="tubar"><i style="width:${pct}%;background:${pct >= 80 ? '#e0e0e0' : '#ffa529'}"></i></span>${PMARKERS[i] ? `<span class="psa">${open ? '▾' : '▸'}</span>` : ''}</span>`; }
function pSureRows(i) { if (!(S.psOpen || {})[i] || !PMARKERS[i] || typeof tuneRowsHtml !== 'function') return '';
  if (!S.tuning) { loadTuning(); return '<div class="trsub">Loading…</div>'; } return `<div class="tuning psrows">${tuneRowsHtml(PMARKERS[i])}</div>`; }

// ---------- the panel ----------
function procTools(k) {
  const run = S.job && S.job.running, c = S.pcnt || {};
  if (k === 'listen') { const n = startRels().length; return run ? '<div class="ptools"><button class="tb" id="pjobstop" title="Pause the scan; Start scan carries on later">Pause scan</button></div>'
    : `<div class="ptools"><button class="tb ${n ? 'go' : ''}" id="plstart" ${n ? '' : 'disabled'} title="Asks a few setup questions, then listens to every waiting song here">Start scan${n ? ` (${n})` : ''}</button></div>`; }
  if (k === 'easy') return `<div class="ptools">${c.easy && !run ? `<button class="tb go" id="confirmeasy" title="Confirms every Quick check song at once. Skim or preview a few first. Their fills and loops then wait in Train (Loops + fills).">Confirm all (${c.easy})</button>` : ''}${!run ? '<button class="tb" id="easyredo" title="Songs you passed with Confirm all come back (unlocked), so you can check them one by one. Undo after.">↺ Bring back Confirm-all songs</button>' : ''}${S.easyScore && S.easyScore.of ? `<div class="trsub">Quick check was right on ${S.easyScore.right} of ${S.easyScore.of} songs you marked</div>` : ''}</div>`;
  if (k === 'ready') { const ex = exportRels().length, cut = (S.lib || []).filter((d) => (trayOf(d.rel) || {}).cut_ready).length;
    return `<div class="ptools"><button class="tb go" id="ptexport" ${run || !ex ? 'disabled' : ''} title="Write out the finished songs with their final names (asks first, shows examples)">Export${ex ? ` (${ex})` : ''}</button><button class="tb" id="ptcut" ${cut && !run ? '' : 'disabled'} title="${cut ? 'Cut the fill and loop files of every confirmed song whose fills and loops are checked' : 'Nothing to cut yet: check the fills and loops in Train first'}">Cut fills + loops${cut ? ` (${cut})` : ''}</button></div>`; }
  if (k === 'problems') { const dm = (S.lib || []).filter((d) => isDamaged(trayOf(d.rel))).length; return dm ? `<div class="ptools"><button class="tb" id="pdamaged" title="A list of the damaged files to find fresh copies of">Download damaged list (${dm})</button></div>` : ''; }
  return '';
}
const PDESC = { listen: 'Songs the app hasn\'t listened to yet. Start scan finds the tempo, grid and markers.',
  easy: 'Songs the app is sure about. Skim or play a few, then Confirm all.',
  answer: 'Songs the app is unsure about: go through Start, Parts, Loops + fills and Drums.',
  ready: 'Finished songs, waiting to be written out with their final names.',
  problems: 'Songs that failed or have damaged files.' };
const PEMPTY = { listen: 'Every song here has been listened to. New songs dropped into the folder show up here.',
  easy: 'No songs the app is sure about right now.', ready: 'Nothing finished to export yet. Songs land here after Train.',
  problems: 'No problems.' };
// the step the panel shows (Andy 04:03: steps are tabs across the top; the panel is the whole step; opens on the step you're on)
function pCur() { const ok = PSTEPS.map((p) => p[0]).concat('problems');
  if (ok.includes(S.lfilter)) return S.lfilter;
  const k = S.song && typeof stepKeyOf === 'function' ? stepKeyOf(S.song) : null, c = S.pcnt || {};
  const pick = k || ['answer', 'easy', 'listen', 'ready'].find((x) => c[x]) || 'listen';
  S.lfilter = pick; S.trayKey = null; setTimeout(() => renderTray(), 0); return pick; }
function procRender(force) {
  const pr = $('#proc'); if (!pr) return; if (S.corner !== 'process' || S.cornerFold) { if (pr.innerHTML && !force) return; }
  // counts taken fresh here so the tab numbers always match the Train list (the installer saw Train 18 vs To train 20 once the training data had loaded)
  if (S.lib && typeof stepKeyOf === 'function') { S.pcnt = { listen: 0, easy: 0, answer: 0, ready: 0, problems: 0 }; for (const d of S.lib) S.pcnt[stepKeyOf(d.rel)]++; }
  const c = S.pcnt || {}, T = S.tuning, L = T && T.learner, B = T && T.board, nReady = Object.values((S.qs && S.qs.types) || {}).filter((y) => y.status === 'result').length;
  const folder = (S.folder || '').replace(/\/$/, '').split('/').pop();
  const cur = pCur(), tabs = PSTEPS.concat(c.problems || cur === 'problems' ? [['problems', 'Problems']] : []);
  const tabH = tabs.map(([k, l], n) => { const on = cur === k, cnt = c[k] || 0, bad = k === 'problems';
    const done = k === 'listen' && !cnt && (S.lib || []).length;  // big numbers (Andy 04:27): large thin numeral, name + count under it
    return `<button class="ptab ${on ? 'cur' : ''} ${bad ? 'bad' : ''} ${done ? 'done' : ''}" data-pstep="${k}" role="tab" aria-selected="${on}" title="${PDESC[k]}${bad ? '' : ` (⌘${n + 1})`}"><span class="pnum">${bad ? '!' : n + 1}</span><span class="psl">${bad ? 'Problems' : l}${done ? ' ✓' : ` <b class="${cnt && (k === 'easy' || k === 'answer') ? 'need' : ''}">${cnt}</b>`}</span></button>`; }).join('');
  const learn = `<div class="psep"></div><div class="pcap">How the app is learning</div><div class="tuning plearn">${T ? (T.error ? `<div class="trsub">Couldn't load: ${esc(T.error)}</div>` : (typeof learnerHtml === 'function' ? learnerHtml(L) : '') + (typeof boardHtml === 'function' ? boardHtml(B) : '')) : (S.folder ? '<div class="trsub">Loading…</div>' : '')}</div>`
    + `<div class="ptools"><button class="tb ${nReady ? 'amber' : ''}" id="ptfix" title="${nReady ? 'A lesson is ready: see what it would change' : 'Every lesson in this folder'}">Fix similar${nReady ? ` · ${nReady} ready` : ''}</button></div>`;
  const body = cur === 'answer' ? '<div class="ptslot"></div>' + learn
    : (c[cur] || 0) ? `<div class="pdesc">${PDESC[cur]} · <b>${c[cur]}</b> on top of the library</div>` + procTools(cur)
    : `<div class="pdesc">${PEMPTY[cur]}</div>` + (cur === 'easy' ? procTools(cur) : '');
  const h = !S.folder ? '<div class="trsub" style="padding:6px 2px">Pick a folder (folder icon, left) to see its steps.</div>'
    : `<div class="phead" title="${esc(S.folder || '')}">${esc(folder || 'Music Stems')}</div><div class="ptabs" role="tablist">${tabH}</div><div class="pbody">${body}</div><div class="pdock"></div>`;
  const key = h + '|' + JSON.stringify(S.psOpen || {}); if (!force && key === S.procKey) return procAttach(); S.procKey = key;
  let hold = $('#tphold'); if (!hold) { hold = document.createElement('div'); hold.id = 'tphold'; hold.style.display = 'none'; document.body.appendChild(hold); }
  for (const el of [S.tpEl, S.traycolEl]) if (el && pr.contains(el)) hold.appendChild(el);  // keep the live parts while the panel redraws
  const sc = pr.scrollTop; pr.innerHTML = h; procAttach(); pr.scrollTop = sc;
}
function procAttach() {  // the live parts (Train checklist, docked pop-out) are kept as elements and moved into their slots
  const pr = $('#proc'); if (!pr) return;
  const slot = pr.querySelector('.ptslot'), tp = S.tpEl || (slot && typeof tpanelEl === 'function' ? tpanelEl() : null); if (slot && tp && tp.parentElement !== slot) slot.appendChild(tp);
  if (tp && !slot && tp.parentElement && tp.parentElement.id !== 'tphold') { let h = $('#tphold'); if (!h) { h = document.createElement('div'); h.id = 'tphold'; h.style.display = 'none'; document.body.appendChild(h); } h.appendChild(tp); }
  const dk = pr.querySelector('.pdock'), tc = S.traycolEl; if (dk && tc && tc.parentElement !== dk) dk.appendChild(tc);
}
async function procClick(e) {
  if (e.target.closest('#trainpanel')) return;  // the Train checklist has its own clicks
  if (e.target.closest('#traycol')) return;      // so does the docked pop-out
  const ps = e.target.closest('[data-psure]'); if (ps) { const i = ps.dataset.psure; S.psOpen = Object.assign({}, S.psOpen, { [i]: !(S.psOpen || {})[i] }); if (typeof trainPanel === 'function') trainPanel(); return procRender(true); }
  if (e.target.closest('.tuning')) { await tuneClick(e); if (typeof trainPanel === 'function') trainPanel(); return procRender(true); }
  const st = e.target.closest('[data-pstep]'); if (st) { const k = st.dataset.pstep; if (S.lfilter === k) return; S.lfilter = k; S.trayKey = null; renderTray(); procRender(true); const b = tray.querySelector('.lbody'); if (b) b.scrollTop = 0; return; }
  const id = (e.target.closest('button') || {}).id;
  if (id === 'plstart') { if (A.inTray) { A.inTray = false; return setDrop(null); } S.startList = startRels(); S.drop = null; return ask('start'); }
  if (id === 'pjobstop') { try { const r = await api('/api/job/stop', {}); if (!r.ok) toast(r.why || 'Nothing to stop.', 4000); } catch (x) { toast(x.message, 4000); } return refreshTray(); }
  if (id === 'ptexport') return ask('export');
  if (id === 'ptcut') return cutRegions();
  if (id === 'pdamaged') { location.href = '/api/damaged.csv'; return; }
  if (id === 'ptfix') { if (S.fixOpen) return fixClose(); return openFix(); }
}
// ⌘1-⌘4 pick a step while the library is framed (was ⌘1-⌘7 for the old tabs)
addEventListener('keydown', (e) => { if (!(e.metaKey || e.ctrlKey) || e.altKey || e.shiftKey || !/^[1-4]$/.test(e.key) || typeof S === 'undefined' || !S.libActive || e.target.matches('textarea')) return;
  e.preventDefault(); e.stopImmediatePropagation(); S.lfilter = PSTEPS[+e.key - 1][0]; S.trayKey = null; renderTray(); procRender(true); if (S.corner !== 'process' || S.cornerFold) setCorner('process', 'show'); }, true);
whenReady(procInit);
