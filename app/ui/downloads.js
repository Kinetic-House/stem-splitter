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
const DL_ORDER = { Downloading: 0, Processing: 1, Completed: 2, Problem: 3 };
function downloadsHtml() { return '<div class="rpbody"></div>'; }
function dlTreeHtml() {
  const d = S.dl; if (!d || d.loading) return '<div class="hnote">Looking at Soulseek’s folder and the library… (a minute or two after the app starts)</div>';
  const c = d.counts || {}, f = S.dlStep && DL_ORDER[S.dlStep] != null ? S.dlStep : '';
  const chip = (k, l, n) => `<button class="dlchip ${f === k ? 'on' : ''}" data-dlstep="${k}" title="${k ? 'Show only: ' + l : 'Show every song on its way'}">${l} <span class="q">${(n || 0).toLocaleString()}</span></button>`;
  const all = (d.rows || []).length, where = d.complete.split('/').filter(Boolean).slice(-2).join(' › ');
  const bar = `<div class="dlbar">${chip('', 'All', all)}${(d.statuses || []).map((k) => chip(k, k, c[k])).join('')}<span class="dlwhere ${d.found ? '' : 'bad'}" title="${esc(d.complete)}">${d.found ? `Soulseek folder: ${esc(where)}` : `Can’t find Soulseek’s folder (${esc(where)}). <button class="xlink" data-pref="downloads">Set it in Settings › Downloads</button>`}${d.auto ? '' : ' · filing is off (<button class="xlink" data-pref="general">turn it on in Settings</button>)'}</span></div>`;
  const rows = (d.rows || []).filter((r) => !f || r.status === f).map((r, i) => [r, i]).sort((x, y) => (DL_ORDER[x[0].status] - DL_ORDER[y[0].status]) || x[1] - y[1]).map((p) => p[0]);
  const head = `<div class="dlrow dlcols dlhead"><span>Song</span><span>Artist</span><span>Where</span><span>Status</span><span></span></div>`;
  const out = rows.slice(0, 3000).map((r) => {
    const song = r.rel ? `data-dlrel="${esc(r.rel)}"` : '', needs = r.needs ? `data-dlneeds="${esc(r.path)}"` : '';
    const tip = r.needs ? 'Needs a genre: right-click to pick one' : (r.path || r.rel || '');
    return `<div class="dlrow dlcols ${r.rel ? 'song' : ''} ${r.needs ? 'needs' : ''} ${r.rel && S.song === r.rel ? 'cur' : ''}" ${song} ${needs} title="${esc(tip)}"><span>${esc(r.title)}</span><span class="ar">${esc(r.artist)}</span><span class="wh">${esc(r.where)}</span><span class="st-${r.status.toLowerCase()}">${esc(r.status)}</span><span class="why">${esc(r.needs ? 'needs a genre · right-click' : r.why || '')}</span></div>`; });
  if (!out.length) out.push(`<div class="hnote">${f ? 'No songs at this step.' : 'Nothing on its way. New Soulseek downloads show up here.'}</div>`);
  else if (rows.length > 3000) out.push(`<div class="hnote">And ${(rows.length - 3000).toLocaleString()} more. Pick a status above to see them.</div>`);
  return `<div class="dltop">${bar}${head}</div>` + out.join('');
}
function dlRender() {
  const panes = $('#panes'); if (!panes) return; let v = $('#dlview');
  if (!v) { v = document.createElement('div'); v.id = 'dlview'; v.setAttribute('aria-label', 'Songs on their way'); panes.append(v);
    v.addEventListener('click', dlClick); v.addEventListener('contextmenu', dlMenu); }
  if (S.panel !== 'downloads') return;
  const h = dlTreeHtml(); if (v.dataset.h !== h) { const st = v.scrollTop; v.dataset.h = h; v.innerHTML = h; v.scrollTop = st; }
}
function dlClick(e) {
  const c = e.target.closest('[data-dlstep]'); if (c) { S.dlStep = c.dataset.dlstep; localStorage.setItem('stemapp.dlStep', S.dlStep); return dlRender(); }
  const s = e.target.closest('[data-dlrel]'); if (s) { openSong(s.dataset.dlrel); setTimeout(dlRender, 0); }
}
function dlMenu(e) {
  const r = e.target.closest('[data-dlneeds]'); if (!r) return; e.preventDefault();
  const path = r.dataset.dlneeds, items = ((S.dl || {}).genres || []).map((g) => [esc(g), async () => {
    status(`Filing as ${g}…`, 3000);
    try { const out = await api('/api/downloads/genre', { path, genre: g }); const row = (out.songs || [])[0];
      status(row && row.step === 'filed' ? `Filed in ${row.era} › ${row.genre}` : `Not filed: ${(row && row.skipped) || 'unknown'}`, 5000); } catch (x) { status(x.message, 5000); }
    dlLoad(true); }]);
  showCtx([[`<span class="mut">File as…</span>`, () => {}], null, ...items], e);
}
function dlInit() { setInterval(() => { if (S.panel === 'downloads' && !document.hidden) dlLoad(true); }, 5000); onAfter('buildTrack', 'downloads', 40, () => { if (S.panel === 'downloads') dlRender(); }); }
