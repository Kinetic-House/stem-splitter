'use strict';
// ---------- library ----------
async function loadTree() {
  const t = await api('/api/tree');
  S.tree = t.folders; S.online = t.online; S.rootName = t.root;
  if (!t.online) { $('#crumbs').innerHTML = '<span class="empty">The drive isn\'t connected: ' + esc(t.root) + '</span>'; return; }
  if (!S.tree.some((f) => f.rel === S.folder)) S.folder = '';
  renderTree(); await openFolder(S.folder);
}
function renderTree() {
  const parts = S.folder ? S.folder.split('/') : [];
  const crumbs = [['Volumes', null], [S.rootName.split('/').slice(-2, -1)[0] || '', null], [S.rootName.split('/').pop(), '']].concat(parts.map((p, i) => [p, parts.slice(0, i + 1).join('/')]));
  const W = (S.watch || {}).folders || [], on = W.includes(S.folder);
  $('#crumbs').innerHTML = crumbs.map(([n, rel], i) => `<button ${rel === null ? 'disabled' : `data-rel="${esc(rel)}"`}>${esc(n)}</button>${i < crumbs.length - 1 ? '<span style="color:#666">›</span>' : ''}`).join('')
    + (on ? '<span class="cwatch" title="Watching this folder: new songs dropped in start by themselves (⋯ menu to stop)">' + ic('eye', 12) + '</span>' : '');
}
// Rescan + Watch folder moved from the top bar into the library's ⋯ menu (Andy 04:07)
async function rescanDrive() { status('Refreshing folders…', 2000); const keep = S.folder; await loadTree(); status(keep && keep !== S.folder ? 'Folders refreshed · the open folder moved' : 'Folders refreshed'); }
// Andy 15:42 Dec 18: in Check only the test's songs are read; leaving Check reads the whole folder (setTab)
// Andy 17:54 Dec 20 ("make switching library lists feel faster"): every list read is kept (LIB_KEPT). Going back to a
// list shows the kept one at once (shown(), before the server answers) and the fresh one replaces it when it comes;
// the rows only redraw when something changed (renderTray's key). 4,067 songs took 3 s to come back, up to 28 s.
const LIB_KEPT = new Map();  // 'folder|run id' -> { songs, bytes }
function libRun() { return S.tab === 'learn' && S.panel === 'tests' && !S.checkMine && typeof testsShownRun === 'function' && S.tests ? testsShownRun() : null; }
function libKept(rel) { const run = libRun(); return LIB_KEPT.get(rel + '|' + (run ? run.id : '')) || null; }
async function libFetch(rel, shown) {
  let run = null;
  if (S.tab === 'learn' && S.panel === 'tests' && !S.checkMine && typeof testsShownRun === 'function') {
    if (!S.tests) { try { S.tests = await api('/api/tests'); S.testsAt = Date.now(); } catch (x) { /* the whole folder then */ } }
    run = testsShownRun();
  }
  const k = rel + '|' + (run ? run.id : ''), kept = LIB_KEPT.get(k);
  if (kept && S.folder === rel) { S.lib = kept.songs; S.libBytes = kept.bytes; S.libOnly = !!run; if (shown) shown(); }
  const L = await api('/api/library?rel=' + encodeURIComponent(rel) + (run ? '&run=' + run.id : ''));
  LIB_KEPT.set(k, { songs: L.songs, bytes: L.bytes ?? (kept && kept.bytes) });
  if (S.folder === rel) { S.lib = L.songs; S.libBytes = L.bytes ?? (kept && kept.bytes); S.libOnly = !!run; }
}
async function openFolder(rel) {
  if (S.song && !songInFolder(S.song, rel)) { if (hasMoves() && S.info) { leaveAsk(null); S.leave.folder = rel; return; } closeSong(); }
  S.folder = rel; localStorage.setItem('folder', rel); S.picked = []; S.anchor = null;
  if (rel != null && !(typeof isTestFolder === 'function' && isTestFolder(String(rel).split('/').pop()))) { S.homeFolder = rel; localStorage.setItem('stemapp.homeFolder', rel); }  // audit Dec 17b: Home goes back here after Tests opened a test folder
  // Andy 15:40 Dec 14: a Fix similar box or tray drop-down from the old folder stayed open (and stuck) after switching folders
  if (typeof fixClose === 'function' && S.fixOpen) fixClose(); S.fixHidden = null; S.tuning = null; S.drop = null; S.learnKey = null; if (typeof learnTray === 'function') learnTray();
  renderTree();
  S.lfilter = null; S.lorder = null; S.lsort = null;  // a new folder opens on its own best step (Andy 06:2x Dec 15: a paused scan made New R&B open on Listen)
  const kept = rel != null ? libKept(rel) : null;  // a folder seen before shows its kept list at once
  S.lib = kept ? kept.songs : []; S.libBytes = kept ? kept.bytes : null; S.libOnly = false; S.ticked = new Set(); S.libLoading = rel != null && !kept; listChanged(); renderTray();
  if (kept) setTimeout(openTopSong, 0);
  const r = await api('/api/ls?rel=' + encodeURIComponent(rel));
  S.files = r.files; renderFiles();
  if (rel != null) { try { await libFetch(rel, () => { if (S.folder === rel && S.libLoading) { S.libLoading = false; listChanged(); renderTray(); } }); } catch (x) { status(x.message); } }
  S.libLoading = false; listChanged(); renderTray();
  if (S.folder === rel) setTimeout(openTopSong, 0);  // after the start-up reopen of his last song (shell.js), which wins
}
// Andy 15:21 Dec 17 (audit 9): the bottom half is never empty: open the lit row, else the top song of the list, without playing it
function openTopSong() { if (S.song || S.tab === 'learn' || typeof openSong !== 'function') return; const rr = (S.rowRels || []).filter((x) => (S.lib || []).some((d) => d.rel === x));  // rows of THIS folder's list only
  const r = S.libRel && rr.includes(S.libRel) ? S.libRel : rr[0]; if (r) { setLibSel(r); openSong(r); } }
// audit Dec 15: while a scan runs, each finished song used to call openFolder, which wiped the list (blank flash),
// the sort/filter and the ticked songs. This only refetches the rows and keeps everything else.
let libReloading = false;
async function reloadLib() { const rel = S.folder; if (rel == null || libReloading) return; libReloading = true;
  try { await libFetch(rel, () => { if (S.folder === rel) renderTray(); }); if (S.folder === rel) renderTray(); }
  catch (x) { /* server busy; the next finished song tries again */ } finally { libReloading = false; } }
function inTray(rel) { return S.tray.some((x) => x.rel === rel); }
function renderFiles() {
  const cap = S.picked.length > 1 ? `${S.picked.length} selected · drag into the tray` : `${S.files.length} songs · ⇧/⌘-click picks several`;
  $('#files').innerHTML = `<div class="cap" style="padding:6px 10px">${esc(cap)}</div>` + (S.files.length ? S.files.map((f) => {
    const t = inTray(f.rel);
    return `<div class="file ${S.picked.includes(f.rel) && S.picked.length > 1 ? 'picked' : ''} ${S.song === f.rel ? 'open' : ''}" draggable="true" data-rel="${esc(f.rel)}" title="Click to open · Shift-click or ⌘-click to pick several">
      <span style="color:#9a9a9a;display:inline-flex">${ic('ful', 12)}</span>
      <span class="nm">${esc(f.name)}</span><span class="tag ${f.status ? 'ok' : ''}">${esc(f.status || (t ? 'in tray' : ''))}</span>
      <button class="tb add" data-rel="${esc(f.rel)}" aria-label="Add to the prep tray" ${t ? 'disabled' : ''} style="min-height:22px">${ic(t ? 'check' : 'plus', 12)}</button></div>`;
  }).join('') : '<div class="empty">No FLAC or WAV songs in this folder.</div>');
}
 $('#crumbs').addEventListener('click', (e) => { const b = e.target.closest('[data-rel]'); if (b) openFolder(b.dataset.rel); });
$('#files').addEventListener('dragstart', (e) => {
  const r = e.target.closest('.file'); if (!r) return;
  const rels = S.picked.includes(r.dataset.rel) ? S.picked : [r.dataset.rel];
  e.dataTransfer.setData('text/plain', JSON.stringify({ rels })); e.dataTransfer.effectAllowed = 'copy';
});
$('#files').addEventListener('click', (e) => {
  const add = e.target.closest('.add'); const row = e.target.closest('.file');
  if (add) { const rels = S.picked.includes(add.dataset.rel) && S.picked.length > 1 ? S.picked : [add.dataset.rel]; trayAdd(rels); return; }
  if (!row) return; const rel = row.dataset.rel, names = S.files.map((f) => f.rel);
  if (e.shiftKey && S.anchor) { const a = names.indexOf(S.anchor), b = names.indexOf(rel); S.picked = names.slice(Math.min(a, b), Math.max(a, b) + 1); renderFiles(); return; }
  if (e.metaKey || e.ctrlKey) { S.picked = S.picked.includes(rel) ? S.picked.filter((x) => x !== rel) : S.picked.concat([rel]); S.anchor = rel; renderFiles(); return; }
  S.picked = [rel]; S.anchor = rel; openSong(rel);
});

