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
const mgN = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;
function mgPick(rels) { const t = S.ticked; if (!t || !t.size) return null; const p = rels.filter((r) => t.has(r)); return p.length ? p : null; }
function mgJobWords() { const j = S.job || {}; if (!j.total) return 'Working…'; return `Scanning ${Math.min((j.done || 0) + 1, j.total)} of ${j.total}…`; }
// the shown order of the Library (S.rowRels: as sorted on screen), then any song not drawn yet
function mgOrder(rels) { const ix = new Map((S.rowRels || []).map((r, i) => [r, i])); return rels.map((r, i) => [r, i]).sort((a, b) => (ix.get(a[0]) ?? 1e9 + a[1]) - (ix.get(b[0]) ?? 1e9 + b[1])).map((x) => x[0]); }
function mgLibRels(word) { return (S.lib || []).filter((d) => libStatus(d) === word).map((d) => d.rel); }
// Downloads: filed songs waiting for their split and scan (not the ones still downloading, filing, or needing him)
function mgDlRels() { return ((S.dl && S.dl.rows) || []).filter((r) => r.rel && r.next === 'split').map((r) => r.rel); }  // the server names each row's next step (downloads.py)
function mgCheckPos() { const L = S.checkList || [], i = L.indexOf(S.song); return [i < 0 ? 1 : i + 1, L.length]; }
// what the button says and does now: { label, go (a function, or null = grey), tip }
function mgState() {
  const busy = !!(S.job && S.job.running), learn = S.tab === 'learn';
  if (S.panel === 'tests') {
    if (learn) { const r = typeof testRun === 'function' && testRun(); return { label: r && !S.checkMine ? `Stop checking · ${Math.min(r.done.length + 1, r.rels.length)} of ${r.rels.length}` : 'Stop checking', go: mgStop, tip: 'Leave Check (Esc)' }; }
    return { label: 'Check next test song', go: () => testsLearn(), tip: 'Open the next test song: tempo, Bar 1, then the end of the song' };
  }
  if (learn) { const [i, n] = mgCheckPos(); return { label: S.checkList ? `Stop checking · ${i} of ${n}` : 'Stop checking', go: mgStop, tip: 'Leave Check (Esc)' }; }
  if (S.panel === 'downloads') {
    const all = mgDlRels(), p = mgPick(all), rels = p || all;
    if (busy) return { label: mgJobWords(), go: null, tip: 'Splitting and scanning: progress in the footer' };
    if (!rels.length) return { label: 'Nothing to split', go: null, tip: 'New Soulseek downloads show up here once filed' };
    return { label: `Split and scan ${mgN(rels.length, p ? 'picked song' : 'song')}`, go: () => mgStart(rels), tip: 'Splits each song into Drums, Tonal and Vocals and scans it; it lands in the Library ready to check. Songs that need you are left out.' };
  }
  if (S.panel === 'export') {
    const all = typeof unsentRels === 'function' ? unsentRels() : [], p = mgPick(all), rels = p || all, q = ((S.sentV || {}).queue || []).length;
    if (q) return { label: `Exporting ${mgN(q, 'song')}…`, go: null, tip: 'Writing the racks into Live’s folder' };
    if (!rels.length) return { label: 'Nothing to export', go: null, tip: 'Set a song in the Library and it shows up here' };
    return { label: `Export ${mgN(rels.length, p ? 'picked song' : 'song')}`, go: () => mgAskExport(rels), tip: 'Write these songs’ racks into Live’s folder' };
  }
  // Library: Scan first while any song waits for it, then Check
  const nsAll = mgLibRels(ST.notScanned), rdAll = mgLibRels(ST.ready), pk = mgPick(nsAll.concat(rdAll));
  const ns = pk ? nsAll.filter((r) => pk.includes(r)) : nsAll, rd = pk ? rdAll.filter((r) => pk.includes(r)) : rdAll, w = (n) => mgN(n, pk ? 'picked song' : 'song');
  if (ns.length) {
    if (busy) return { label: mgJobWords(), go: null, tip: 'Scanning: progress in the footer' };
    return { label: `Scan ${w(ns.length)}`, go: () => mgStart(ns), tip: 'Scan guesses tempo, Bar 1, parts, drums, chords and key' };
  }
  if (rd.length) return { label: `Check ${w(rd.length)}`, go: () => mgCheck(mgOrder(rd)), tip: 'Go through these songs one by one, top of the list down' };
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
function mgCheck(rels) { if (!rels.length) return; S.checkList = rels.slice(); openInLearn(rels[0]); setTimeout(mgRender, 0); }
function mgStop() { S.checkList = null; return shAct('learnoff'); }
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
