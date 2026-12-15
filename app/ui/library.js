'use strict';
// ---------- library ----------
async function loadTree() {
  const t = await api('/api/tree');
  S.tree = t.folders; S.online = t.online; S.rootName = t.root;
  if (!t.online) { $('#tree').innerHTML = '<div class="empty">The drive isn\'t connected:<br>' + esc(t.root) + '</div>'; return; }
  if (!S.tree.some((f) => f.rel === S.folder)) S.folder = '';
  renderTree(); await openFolder(S.folder);
}
const FOLDER_SVG = (c) => `<svg aria-hidden="true" width="14" height="14" viewBox="0 0 24 24" fill="${c}"><path d="M3 6a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>`;
function renderTree() {
  $('#tree').innerHTML = S.tree.map((f) => `<button class="frow ${f.rel === S.folder ? 'cur' : ''}" draggable="true" data-rel="${esc(f.rel)}" title="Show this folder's songs (subfolders included)" style="padding-left:${8 + f.depth * 14}px">${FOLDER_SVG(f.rel === S.folder ? '#e0e0e0' : '#8a8a8a')}<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(f.name)}</span></button>`).join('');
  const parts = S.folder ? S.folder.split('/') : [];
  const crumbs = [['Volumes', null], [S.rootName.split('/').slice(-2, -1)[0] || '', null], [S.rootName.split('/').pop(), '']].concat(parts.map((p, i) => [p, parts.slice(0, i + 1).join('/')]));
  const W = (S.watch || {}).folders || [], on = W.includes(S.folder);
  $('#crumbs').innerHTML = crumbs.map(([n, rel], i) => `<button ${rel === null ? 'disabled' : `data-rel="${esc(rel)}"`}>${esc(n)}</button>${i < crumbs.length - 1 ? '<span style="color:#666">›</span>' : ''}`).join('')
    + (on ? '<span class="cwatch" title="Watching this folder: new songs dropped in start by themselves (⋯ menu to stop)">◉</span>' : '');
}
// Rescan + Watch folder moved from the top bar into the library's ⋯ menu (Andy 04:07)
async function rescanDrive() { toast('Scanning the drive…', 2000); const keep = S.folder; await loadTree(); toast(keep && keep !== S.folder ? 'Rescanned. The open folder is gone or was renamed.' : 'Rescanned the drive.'); }
async function toggleWatch() { const on = !((S.watch || {}).folders || []).includes(S.folder); S.watch = await api('/api/watch', { rel: S.folder, on }); S.watchKey = null; renderTree(); toast(on ? `Watching ${S.folder}: new songs join the tray and start by themselves.` : `Stopped watching ${S.folder}.`); }
async function openFolder(rel) {
  if (S.song && !songInFolder(S.song, rel)) { if (S.dirty && S.info && !isLocked()) { leaveAsk(null); S.leave.folder = rel; return; } closeSong(); }
  S.folder = rel; localStorage.setItem('folder', rel); S.picked = []; S.anchor = null;
  // Andy 15:40 Dec 14: a Fix similar box or tray drop-down from the old folder stayed open (and stuck) after switching folders
  if (typeof fixClose === 'function' && S.fixOpen) fixClose(); S.fixHidden = null; S.learnFor = null; S.tuning = null; S.drop = null; S.learnKey = null; if (typeof learnTray === 'function') learnTray();
  renderTree();
  S.lfilter = null; S.lorder = null; S.lsort = null;  // a new folder opens on its own best step (Andy 06:2x Dec 15: a paused scan made New R&B open on Listen)
  S.lib = []; S.ticked = new Set(); S.libLoading = rel != null; S.trayKey = null; renderTray();
  const r = await api('/api/ls?rel=' + encodeURIComponent(rel));
  S.files = r.files; renderFiles();
  if (rel != null) { try { const L = await api('/api/library?rel=' + encodeURIComponent(rel)); if (S.folder === rel) { S.lib = L.songs; S.libBytes = L.bytes; } } catch (x) { toast(x.message); } }
  S.libLoading = false; S.trayKey = null; renderTray();
}
// audit Dec 15: while a scan runs, each finished song used to call openFolder, which wiped the list (blank flash),
// the sort/filter and the ticked songs. This only refetches the rows and keeps everything else.
let libReloading = false;
async function reloadLib() { const rel = S.folder; if (rel == null || libReloading) return; libReloading = true;
  try { const L = await api('/api/library?rel=' + encodeURIComponent(rel)); if (S.folder === rel) { S.lib = L.songs; S.libBytes = L.bytes; renderTray(); } }
  catch (x) { /* server busy; the next finished song tries again */ } finally { libReloading = false; } }
function inTray(rel) { return S.tray.some((x) => x.rel === rel); }
function renderFiles() {
  const cap = S.picked.length > 1 ? `${S.picked.length} selected · drag any of them into the tray` : `${S.files.length} songs · Shift-click or ⌘-click to pick several`;
  $('#files').innerHTML = `<div class="cap" style="padding:6px 10px">${esc(cap)}</div>` + (S.files.length ? S.files.map((f) => {
    const t = inTray(f.rel);
    return `<div class="file ${S.picked.includes(f.rel) && S.picked.length > 1 ? 'picked' : ''} ${S.song === f.rel ? 'open' : ''}" draggable="true" data-rel="${esc(f.rel)}" title="Click to open · Shift-click or ⌘-click to pick several">
      <svg aria-hidden="true" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="#9a9a9a" stroke-width="2"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg>
      <span class="nm">${esc(f.name)}</span><span class="tag ${f.status ? 'ok' : ''}">${esc(f.status || (t ? 'in tray' : ''))}</span>
      <button class="tb add" data-rel="${esc(f.rel)}" aria-label="Add to the prep tray" ${t ? 'disabled' : ''} style="min-height:22px">${t ? '✓' : '+'}</button></div>`;
  }).join('') : '<div class="empty">No FLAC or WAV songs in this folder.</div>');
}
$('#tree').addEventListener('click', (e) => { const b = e.target.closest('[data-rel]'); if (b) openFolder(b.dataset.rel); });
 $('#crumbs').addEventListener('click', (e) => { const b = e.target.closest('[data-rel]'); if (b) openFolder(b.dataset.rel); });
$('#tree').addEventListener('dragstart', (e) => { const b = e.target.closest('[data-rel]'); if (b) e.dataTransfer.setData('text/plain', JSON.stringify({ folder: b.dataset.rel })); });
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

