'use strict';
// ---------- the main button: one orange button at the top right, the next step for the tab's songs ----------
// Andy's grill Dec 24 2026 (thread "Design a main button for each tab", 12 questions, docs/DESIGN.md §35):
// - one button, top right of the top bar just left of ⋯, the same spot on every tab (Lab too)
// - Downloads "Split and scan N songs" (one trip; songs needing him, Needs a genre / Not lossless, are skipped)
// - Library "Scan N songs" while any wait for Scan, then "Check N songs" (top of the list down, as he sorted it)
// - while checking: orange "Stop checking · 2 of 5" (Esc works too); the corner lightbulb is gone
// - Exports "Export N songs", then a small "Export N songs to Live?" Cancel / Export under the button
// - Lab "Check next test song" (the Check button in the test box is gone)
// - picked songs: the button does only those ("Check 2 picked songs"); none picked = every song waiting
// - busy or nothing to do: grey with words ("Scanning 2 of 3…", "Nothing to split"); no keyboard key
S.checkList = null;  // the Library songs "Check N songs" walks, top of the list down (null = Check's own order)
// Dec 24 architecture review idea 5: the button is a plain function of one snapshot of the app (mgSnap), so its rules
// are tested in node without a browser (tools/ui_smoke/maingo.unit.js). mgSnap is the only part that reads S and the
// other files' state.
function mgSnap() {
  const lib = S.lib || [], by = (w) => lib.filter((d) => libStatus(d) === w).map((d) => d.rel), r = typeof testRun === 'function' ? testRun() : null;
  return { panel: S.panel, tab: S.tab, busy: !!(S.job && S.job.running), job: S.job || {}, ticked: S.ticked, rowRels: S.rowRels || [],
    checkList: S.checkList, song: S.song, checkMine: !!S.checkMine, testRun: r ? { done: r.done.length, n: r.rels.length } : null,
    notScanned: by(ST.notScanned), oldScan: by(ST.oldScan), ready: by(ST.ready), dlSplit: mgDlRels(), unsent: typeof unsentRels === 'function' ? unsentRels() : [],
    exporting: ((S.sentV || {}).queue || []).length };
}
const mgN = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;
function mgPick(rels, t = S.ticked) { if (!t || !t.size) return null; const p = rels.filter((r) => t.has(r)); return p.length ? p : null; }
function mgJobWords(j = S.job || {}) { if (!j.total) return 'Working…'; return `Scanning ${Math.min((j.done || 0) + 1, j.total)} of ${j.total}…`; }
// the shown order of the Library (rowRels: as sorted on screen), then any song not drawn yet
function mgOrder(rels, rowRels = S.rowRels || []) { const ix = new Map(rowRels.map((r, i) => [r, i])); return rels.map((r, i) => [r, i]).sort((a, b) => (ix.get(a[0]) ?? 1e9 + a[1]) - (ix.get(b[0]) ?? 1e9 + b[1])).map((x) => x[0]); }
function mgLibRels(word) { return (S.lib || []).filter((d) => libStatus(d) === word).map((d) => d.rel); }
// Downloads: filed songs waiting for their split and scan (not the ones still downloading, filing, or needing him)
function mgDlRels() { return ((S.dl && S.dl.rows) || []).filter((r) => r.rel && r.next === 'split').map((r) => r.rel); }  // the server names each row's next step (downloads.py)
function mgCheckPos(L = S.checkList || [], song = S.song) { const i = L.indexOf(song); return [i < 0 ? 1 : i + 1, L.length]; }
// what the button says and does now, from a snapshot: { label, go (a function, or null = grey), tip }
function mgState(x = mgSnap()) {
  const learn = x.tab === 'learn', pick = (rels) => mgPick(rels, x.ticked);
  if (x.panel === 'tests') {
    if (learn) { const r = x.testRun; return { label: r && !x.checkMine ? `Stop checking · ${Math.min(r.done + 1, r.n)} of ${r.n}` : 'Stop checking', go: mgStop, tip: 'Leave Check (Esc)' }; }
    return { label: 'Check next test song', go: () => testsLearn(), tip: 'Next test song\nTempo, Bar 1, then the end of the song' };
  }
  if (learn) { const [i, n] = mgCheckPos(x.checkList || [], x.song); return { label: x.checkList ? `Stop checking · ${i} of ${n}` : 'Stop checking', go: mgStop, tip: 'Leave Check (Esc)' }; }
  if (x.panel === 'downloads') {
    const all = x.dlSplit, p = pick(all), rels = p || all;
    if (x.busy) return { label: mgJobWords(x.job), go: null, tip: 'Splitting and scanning: progress in the footer' };
    if (!rels.length) return { label: 'Nothing to split', go: null, tip: 'New Soulseek downloads show up here once filed' };
    return { label: `Split and scan ${mgN(rels.length, p ? 'picked song' : 'song')}`, go: () => mgStart(rels), tip: 'Split and scan\nSplits each song into Drums, Tonal and Vocals and scans it\nIt lands in the Library ready to check, songs that need you are left out' };
  }
  if (x.panel === 'export') {
    const all = x.unsent, p = pick(all), rels = p || all, q = x.exporting;
    if (q) return { label: `Exporting ${mgN(q, 'song')}…`, go: null, tip: 'Writing the racks into Live’s folder' };
    if (!rels.length) return { label: 'Nothing to export', go: null, tip: 'Set a song in the Library and it shows up here' };
    return { label: `Export ${mgN(rels.length, p ? 'picked song' : 'song')}`, go: () => mgAskExport(rels), tip: 'Write these songs’ racks into Live’s folder' };
  }
  // Library: Scan first while any song waits for it, then Check
  // Andy's card 17:15 Dec 24 (unify idea 2): Rescan lives here now: songs with an out-of-date scan (Old scan) are
  // scanned again with the new ones; the old scan is backed up first (undo in History)
  const old = new Set(x.oldScan || []), nsAll = x.notScanned.concat(x.oldScan || []), rdAll = x.ready, pk = pick(nsAll.concat(rdAll));
  const ns = pk ? nsAll.filter((r) => pk.includes(r)) : nsAll, rd = pk ? rdAll.filter((r) => pk.includes(r)) : rdAll, w = (n) => mgN(n, pk ? 'picked song' : 'song');
  if (ns.length) {
    if (x.busy) return { label: mgJobWords(x.job), go: null, tip: 'Scanning: progress in the footer' };
    const nOld = ns.filter((r) => old.has(r)).length, nNew = ns.length - nOld;
    const label = !nOld ? `Scan ${w(ns.length)}` : !nNew ? `Rescan ${w(nOld)}` : `Scan ${w(ns.length)} · ${nOld} old`;
    return { label, go: () => mgRescanAsk(nOld, ns), tip: 'Scan guesses tempo, Bar 1, parts, drums, chords and key' + (nOld ? `\n${nOld} with an old scan: done again, the old scan backed up (undo in History)` : '') };
  }
  if (rd.length) return { label: `Check ${w(rd.length)}`, go: () => mgCheck(mgOrder(rd, x.rowRels)), tip: 'Go through these songs one by one, top of the list down' };
  return { label: 'Nothing to check', go: null, tip: 'Scanned songs show up here as Ready' };
}
let MG = null;
function mgRender() {
  const b = $('#rpgo'); if (!b) return; MG = mgState();
  if (b.textContent !== MG.label) b.textContent = MG.label;
  b.hidden = false; b.disabled = !MG.go; b.title = MG.tip || ''; b.removeAttribute('aria-pressed'); b.classList.remove('lit');
  if (!MG.go) mgAskClose();
}
// one press, no questions (Andy's card 06:23 Dec 24); only Export asks first
async function mgStart(rels) { if (MG_GOING) return; MG_GOING = true;
  try { const r = await api('/api/scan-songs', { rels }); status(r.n ? `Scanning ${mgN(r.n, 'song')}…` : 'Nothing to scan · already done or yours', 4000); if (typeof undoListRefresh === 'function') undoListRefresh(); }
  catch (x) { status(x.message, 6000); }
  MG_GOING = false; if (typeof refreshTray === 'function') refreshTray(); mgRender(); }
let MG_GOING = false;
// Bug scan Dec 24 evening #6: one Scan setting change can make thousands of songs Old scan; a big rescan asks first
// (the old folder Rescan did). Up to MG_ASK_OVER old songs go at once, like before.
const MG_ASK_OVER = 20;
async function mgRescanAsk(nOld, rels) { if (nOld <= MG_ASK_OVER) return mgStart(rels);
  if (!(await askBox(`Rescan ${mgN(nOld, 'song')} with an old scan?`, 'Rescan', 'Enter', `Their grid, warp and Scan's guesses are done again${rels.length > nOld ? `, along with ${mgN(rels.length - nOld, 'new song')}` : ''}. Your set and checked songs are never touched.\n\nThe old scans are backed up first: undo in History.`))) return;
  return mgStart(rels); }
function mgCheck(rels) { if (!rels.length) return; S.checkList = rels.slice(); openInLearn(rels[0]); setTimeout(mgRender, 0); }
function mgStop() { return shAct('learnoff'); }  // learnoff ends the list (checkListEnd)
// Dec 24 architecture review idea 4: the ONE order for Check's next song, used by both Check paths (rails.js rlNext,
// train.js trainNextAfter): a Lab test run's list first (Andy 17:37 Dec 18: down the run, top to bottom), then the main
// button's "Check N songs" list (top of the list down, Andy's grill Dec 24), else that path's own order (own(cur)).
function checkNext(cur, own) {
  if (typeof testsOnly === 'function' && testsOnly()) return testNextRel(cur);
  if (S.checkList) return mgCheckNext(cur);
  return own ? own(cur) : null; }
function checkListEnd() { S.checkList = null; }
// Check's next song while walking S.checkList: the next one down that is still Ready (set or skipped ones drop out)
function mgCheckNext(cur) { const L = S.checkList || [], i = L.indexOf(cur), lib = new Map((S.lib || []).map((d) => [d.rel, d]));
  for (const r of L.slice(i + 1).concat(L.slice(0, Math.max(i, 0)))) { const d = lib.get(r); if (r !== cur && d && libStatus(d) === ST.ready) return r; }
  return null; }
// Exports asks first (Andy's card 06:31 Dec 24): a small box under the button
function mgAskClose() { const el = $('#mgask'); if (el) el.remove(); }
function mgAskExport(rels) {
  mgAskClose(); const b = $('#rpgo'), el = document.createElement('div'); el.id = 'mgask'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-label', 'Export to Live');
  el.innerHTML = `<div class="mgq">Export ${mgN(rels.length, 'song')} to Live?</div><div class="mgb"><button class="tb" data-mg="no">Cancel</button><button class="tb go" data-mg="yes">Export</button></div>`;
  document.body.append(el); const r = b.getBoundingClientRect(); el.style.top = `${Math.round(r.bottom + 6)}px`; el.style.right = `${Math.round(innerWidth - r.right)}px`;
  el.querySelector('[data-mg="yes"]').focus();
  el.addEventListener('click', async (e) => { const k = e.target.closest('[data-mg]'); if (!k) return; mgAskClose(); if (k.dataset.mg !== 'yes') return;
    try { const out = await api('/api/rack/send', { rels }); status(`Exporting ${mgN(out.queued, 'song')} to Live…`, 3000); } catch (x) { status(x.message, 6000); }
    if (typeof sentLoad === 'function') sentLoad(true); mgRender(); });
}
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && $('#mgask')) { e.stopPropagation(); mgAskClose(); } }, true);
document.addEventListener('mousedown', (e) => { if ($('#mgask') && !e.target.closest('#mgask, #rpgo')) mgAskClose(); });
function mgInit() {
  const b = $('#rpgo'); if (!b) return;
  b.addEventListener('click', (e) => { e.stopPropagation(); const s = mgState(); if (s.go) s.go(); });
  setInterval(() => { if (!document.hidden) mgRender(); }, 700);  // job progress, downloads, ticks and sends all change its words
  mgRender();
}
