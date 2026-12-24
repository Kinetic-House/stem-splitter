// ---------- Downloads: every song still on its way, from Soulseek to Set ----------
// Andy's grill, Dec 23 2026 (thread "Add Downloads, Library, Exports tabs"):
// - Three word tabs at the top left: Downloads | Library | Exports. Lab lives in the ⋯ menu.
// - Soulseek's finished downloads rename and file themselves (on open, then ~30 s after each finishes), split and scan.
// - Grill 2 (05:06-05:44): the tab is one wide list with a Status column (below). Problem files go to Stem App/Problems.
S.dl = null; S.dlStep = localStorage.getItem('stemapp.dlStep') || '';
// Andy's grill 2 (Dec 23 05:06-05:44): no left step panel. One plain list, columns Song · Artist · Where · Status;
// the status words are Downloading > Processing (filing and splitting) > Completed (filed and split) and Problem.
// A song leaves once Beat This has scanned it (Ready): it is in the Library then.
async function dlLoad(quiet) {
  try { S.dl = await api('/api/downloads'); } catch (x) { if (!quiet) status(x.message, 4000); return; }
  if (S.panel === 'downloads') { dlRender(); if (typeof shellRender === 'function') shellRender(); }
}
// Andy 22:41 Dec 23: the app looks at Soulseek's folder on open (and every 15 s); right-click the Downloads tab to look now
document.addEventListener('contextmenu', (e) => { const b = e.target.closest && e.target.closest('[data-rp="downloads"]'); if (!b) return; e.preventDefault();
  showCtx([['Refresh <span class="mut">look at Soulseek\'s folder now</span>', async () => { status('Looking at Soulseek\'s folder…', 2000); await api('/api/downloads/refresh', {}, true).catch(() => null); setTimeout(() => dlLoad(true), 1500); }]], e); });
const DL_ORDER = { Downloading: 0, Processing: 1, Completed: 2, Problem: 3 };
function downloadsHtml() { return '<div class="rpbody"></div>'; }
// Andy's grill Dec 23 19:26-20:03 (thread "Unify the Downloads, Library and Exports song lists"): the same list as the
// Library (songlist.js). Own block: Status, Progress (words, no %), Quality ("FLAC 16 · 44.1k", orange Not lossless),
// Soulseek folder. No status buttons: process order, the Status heading brings one status to the top.
S.dlSort = null;
const dlVal = (r, k) => k === 'title' ? fold(r.title || '') : k === 'artist' ? fold(r.artist || '') || '~' : k === 'status' ? DL_ORDER[r.status] : k === 'prog' ? dlProg(r) || '~'
  : k === 'qual' ? r.quality || '~' : k === 'from' ? r.from || '~' : k === 'era' ? (r.rel && libEra(r.rel)) || '~' : k === 'genre' ? (r.rel && libGenre(r.rel)) || '~' : k === 'date' ? -(r.mtime || 0) : '';
const dlProg = (r) => r.needs ? 'needs a genre' : r.status === 'Downloading' ? 'downloading' : r.why || '';
const dlOpens = (r) => !!r.rel && (r.status === 'Completed' || r.status === 'Processing');  // Andy 20:02: these open below for plain playback
function dlTreeHtml() {
  const d = S.dl; if (!d || d.loading) return '<div class="hnote">Looking at Soulseek’s folder and the library… (a minute or two after the app starts)</div>';
  const where = d.complete.split('/').filter(Boolean).slice(-2).join(' › '), c = colW();
  const rows = slSort('downloads', (d.rows || []).filter((r) => slMatch(r.title, r.artist, r.status, dlProg(r), r.quality, r.from, r.rel)).map((r) => Object.assign(r, { mtime: r.mtime > 1e12 ? r.mtime / 1e9 : r.mtime })), S.dlSort, dlVal, (r) => r.status);
  const out = rows.slice(0, 3000).map((r) => {
    const song = dlOpens(r) ? `data-dlrel="${esc(r.rel)}"` : '', needs = r.needs ? `data-dlneeds="${esc(r.path)}"` : '', fake = r.quality === 'Not lossless';
    const tip = r.needs ? 'Needs a genre: right-click to pick one' : dlOpens(r) ? `${r.rel} · click: play it below` : (r.path || r.rel || '');
    return `<div class="lrow ${dlOpens(r) ? 'song' : 'nosong'} ${r.needs ? 'needs' : ''} ${r.rel && S.song === r.rel ? 'cur' : ''}" ${song} ${needs}><span class="pkmark" aria-hidden="true"></span>`
      + `<span class="c-status st-${r.status.toLowerCase()}">${esc(r.status)}</span><span class="c-prog mut">${esc(dlProg(r))}${r.needs ? ' · right-click' : ''}</span>`
      + `<span class="c-qual ${fake ? 'fake' : 'mut'}">${esc(r.quality || '')}</span><span class="c-from mut" title="${esc(r.from || '')}">${esc(r.from || '')}</span>`
      + `<span class="pvc"></span>${slSongHtml(r.title, r.artist, tip)}${slTailHtml(r.rel, r.mtime, r.path || r.rel)}</div>`; });
  if (!out.length) out.push('<div class="hnote">Nothing on its way. New Soulseek downloads show up here.</div>');
  else if (rows.length > 3000) out.push(`<div class="hnote">And ${(rows.length - 3000).toLocaleString()} more. Sort by a column to see others.</div>`);
  // the Soulseek folder note (was in the status buttons row) is the footer now
  const foot = `<div class="xvfoot dlfoot"><span class="dlwhere ${d.found ? '' : 'bad'}" title="${esc(d.complete)}">${d.found ? `Soulseek folder: ${esc(where)}` : `Can’t find Soulseek’s folder (${esc(where)}). <button class="xlink" data-pref="downloads">Set it in Settings › Downloads</button>`}${d.auto ? '' : ' · filing is off (<button class="xlink" data-pref="general">turn it on in Settings</button>)'}</span><span class="mut">${(d.rows || []).length.toLocaleString()} songs</span></div>`;
  return `<div class="lbody slist" style="${slVars('downloads', c)}">${slHeadHtml('downloads', slArrow(S.dlSort))}${out.join('')}</div>${foot}`;
}
function dlRender() {
  const panes = $('#panes'); if (!panes) return; let v = $('#dlview');
  if (!v) { v = document.createElement('div'); v.id = 'dlview'; v.setAttribute('aria-label', 'Songs on their way'); panes.append(v);
    v.addEventListener('click', dlClick); v.addEventListener('contextmenu', dlMenu); slViewInit(v, 'downloads', () => { v.dataset.h = ''; dlRender(); }); }
  if (S.panel !== 'downloads') return;
  const h = dlTreeHtml(); if (v.dataset.h !== h) { const sc = v.querySelector('.lbody'), st = sc ? sc.scrollTop : 0, sl = sc ? sc.scrollLeft : 0; v.dataset.h = h; v.innerHTML = h; const nb = v.querySelector('.lbody'); if (nb) { nb.scrollTop = st; nb.scrollLeft = sl; } }
  if (typeof idleLine === 'function') idleLine();  // "Search N songs" counts this tab's songs
}
function dlClick(e) {
  if (S.gripUp && Date.now() - S.gripUp < 300) return;
  if (e.target.closest('[data-sthd]')) { slStCycle('downloads'); S.dlSort = null; return dlRender(); }
  const so = e.target.closest('.lhead [data-sort]'); if (so) { S.dlSort = slSortNext(S.dlSort, so.dataset.sort); return dlRender(); }
  const pf = e.target.closest('[data-pref]'); if (pf) return;  // panelClick opens Settings
  const s = e.target.closest('[data-dlrel]'); if (s) { openSong(s.dataset.dlrel, false, false, true); setTimeout(dlRender, 0); }
}
function dlMenu(e) {
  const r = e.target.closest('[data-dlneeds]'); if (!r) return; e.preventDefault();
  const path = r.dataset.dlneeds, items = ((S.dl || {}).genres || []).map((g) => [esc(g), async () => {
    status(`Filing into ${g}…`, 3000);
    try { const out = await api('/api/downloads/genre', { path, genre: g }); const row = (out.songs || [])[0];
      status(row && row.step === 'filed' ? `Filed · ${row.era} › ${row.genre}` : `Not filed · ${(row && row.skipped) || 'unknown'}`, 5000); } catch (x) { status(x.message, 5000); }
    dlLoad(true); }]);
  showCtx([[`<span class="mut">File as…</span>`, () => {}], null, ...items], e);
}
function dlInit() { setInterval(() => { if (S.panel === 'downloads' && !document.hidden) dlLoad(true); }, 5000); onAfter('buildTrack', 'downloads', 40, () => { if (S.panel === 'downloads') dlRender(); }); }
