// ---------- Downloads: every song still on its way, from Soulseek to Set ----------
// Andy's grill, Dec 23 2026 (thread "Add Downloads, Library, Exports tabs"):
// - Three word tabs at the top left: Downloads | Library | Exports. Lab lives in the ⋯ menu.
// - Soulseek's finished downloads rename and file themselves (on open, then ~30 s after each finishes), split and scan.
// - This tab is one Finder-style tree: "Still downloading" first, then "Needs a genre" (right-click picks one, it files
//   at once), then the songs in the folders they were filed into. Each song: 6 dots + one word for its step.
//   A song leaves when he sets it. Older songs Scan hasn't heard with Beat This show here too, waiting.
// - The left panel counts each step; clicking a step shows only those songs. Clicking a song opens it below.
S.dl = null; S.dlStep = localStorage.getItem('stemapp.dlStep') || '';
S.dlOpen = (() => { try { return new Set(JSON.parse(localStorage.getItem('stemapp.dlOpen') || '[]')); } catch (x) { return new Set(); } })();
S.dlShut = (() => { try { return new Set(JSON.parse(localStorage.getItem('stemapp.dlShut') || '[]')); } catch (x) { return new Set(); } })();
const DL_KEEP = () => { localStorage.setItem('stemapp.dlOpen', JSON.stringify([...S.dlOpen])); localStorage.setItem('stemapp.dlShut', JSON.stringify([...S.dlShut])); };
const DL_STEP_KEY = ['coming', 'downloaded', 'renamed', 'split', 'scanned', 'set'];

async function dlLoad(quiet) {
  try { S.dl = await api('/api/downloads'); } catch (x) { if (!quiet) status(x.message, 4000); return; }
  if (S.panel === 'downloads') { dlRender(); if (typeof shellRender === 'function') shellRender(); }
}
const dlName = (n) => String(n || '').replace(/^INCOMPLETE\d+\s*/i, '').replace(/\.[a-z0-9]{2,4}$/i, '').replace(/^\d{1,3}\s*[-.]\s*/, '');
function dlStepOf(s) { return DL_STEP_KEY[s.step] || 'downloaded'; }
function dlDots(i, set) { return `<span class="dldots" aria-hidden="true">${[0, 1, 2, 3, 4, 5].map((n) => `<i class="${set ? 's' : n < i ? 'd' : n === i ? 'n' : ''}"></i>`).join('')}</span>`; }
function dlCounts() {
  const d = S.dl || {}, c = { coming: (d.coming || []).length, needs: (d.needs || []).length, cant: (d.cant || []).length };
  for (const s of d.songs || []) { const k = dlStepOf(s); c[k] = (c[k] || 0) + 1; }
  c.downloaded = (c.downloaded || 0) + (d.got || []).length;
  return c;
}
// the left panel: one row per step with its count (click = only those songs)
function downloadsHtml() {
  const d = S.dl; if (!d) return '<div class="rpbody"><div class="hnote">Looking at Soulseek’s folder…</div></div>';
  const c = dlCounts(), all = (d.songs || []).length + c.coming + c.needs + c.cant + (d.got || []).length;
  const row = (k, label, n, i) => `<button class="rptr ${S.dlStep === k ? 'cur' : ''}" data-dlstep="${k}" title="${k ? 'Show only: ' + label : 'Show every song on its way'}"><i>${i == null ? '' : dlDots(i)}</i><span class="nm">${label}</span><span class="n">${(n || 0).toLocaleString()}</span><span class="st"></span></button>`;
  const where = d.complete.split('/').filter(Boolean).slice(-2).join(' › ');
  return `<div class="rpbody dlside"><div class="rptr rphead"><i></i><span class="nm">Step</span><span class="n">Songs</span><span class="st"></span></div>`
    + row('', 'Everything on its way', all)
    + row('coming', 'Downloading', c.coming, 0)
    + (c.needs ? row('needs', 'Needs a genre', c.needs, 1) : '')
    + (c.cant ? row('cant', 'Couldn’t file', c.cant, 1) : '')
    + row('downloaded', 'Downloaded', c.downloaded, 1)
    + row('renamed', 'Renamed and filed', c.renamed, 2)
    + row('split', 'Split', c.split, 3)
    + row('scanned', 'Scanned, ready to check', c.scanned, 4)
    + `<div class="dlwhere ${d.found ? '' : 'bad'}" title="${esc(d.complete)}">${d.found ? `Soulseek folder: ${esc(where)}` : `Can’t find Soulseek’s folder (${esc(where)}). Set it in ⋯`}</div>`
    + (d.auto ? '' : `<div class="dlwhere">Filing is off: songs stay in Soulseek’s folder. Turn it on in ⋯</div>`) + `</div>`;
}
// the song list's place: the tree
function dlTreeHtml() {
  const d = S.dl; if (!d) return '<div class="hnote">Looking at Soulseek’s folder…</div>';
  const f = S.dlStep, show = (k) => !f || f === k, out = [];
  const head = `<div class="dlrow dlhead"><span>Where it is · Song</span><span>Step</span></div>`;
  const grp = (key, name, items, rowFn) => { if (!items.length || !show(key)) return; const open = !S.dlShut.has('#' + key);
    out.push(`<div class="dlrow dlfold" data-dlfold="#${key}" data-o="${open ? 1 : 0}" style="--d:0"><span><i>${ic(open ? 'down' : 'right', 12)}</i>${esc(name)} <span class="q">${items.length}</span></span><span></span></div>`);
    if (open) for (const x of items) out.push(rowFn(x)); };
  grp('coming', 'Still downloading', d.coming || [], (x) => `<div class="dlrow" style="--d:1" title="${esc(x.path)}"><span>${esc(dlName(x.name))}</span><span>${dlDots(x.filing ? 1 : 0)}<span class="dlw">${x.filing ? 'Downloaded, filing next' : 'Downloading'}</span></span></div>`);
  dlGotTree(d.got || [], show('downloaded'), out);
  grp('needs', 'Needs a genre', d.needs || [], (x) => `<div class="dlrow needs" data-dlneeds="${esc(x.path)}" style="--d:1" title="Right-click to pick its genre"><span>${esc(dlName(x.name))} <span class="q">· ${esc(x.path.split('/').slice(-2, -1)[0] || '')}</span></span><span>${dlDots(1)}<span class="dlw">Needs a genre · right-click</span></span></div>`);
  grp('cant', 'Couldn’t file', d.cant || [], (x) => `<div class="dlrow" style="--d:1" title="${esc(x.path)}"><span>${esc(dlName(x.name))}</span><span>${dlDots(1)}<span class="dlw bad">${esc(x.why)}</span></span></div>`);
  // the filed songs, in their folders
  const songs = (d.songs || []).filter((s) => show(dlStepOf(s))), tree = { kids: new Map(), songs: [], n: 0, nNew: 0 };
  for (const s of songs) { const parts = s.rel.split('/'); let t = tree; t.n++; if (s.new) t.nNew++;
    for (const p of parts.slice(0, -1)) { if (!t.kids.has(p)) t.kids.set(p, { kids: new Map(), songs: [], n: 0, nNew: 0 }); t = t.kids.get(p); t.n++; if (s.new) t.nNew++; }
    t.songs.push(s); }
  const walk = (t, path, depth) => {
    const loose = [];
    for (const [name, k] of [...t.kids].sort((a, b) => (b[1].nNew - a[1].nNew) || a[0].localeCompare(b[0]))) {
      if (!k.kids.size && k.songs.length === 1 && k.songs[0].rel.split('/').pop().includes(name)) { loose.push(k.songs[0]); continue; }  // a song's own folder (Era/Genre/Artist/Album/Song): just the song
      const rel = path ? path + '/' + name : name, open = S.dlOpen.has(rel) || (k.nNew > 0 && !S.dlShut.has(rel));
      out.push(`<div class="dlrow dlfold" data-dlfold="${esc(rel)}" data-o="${open ? 1 : 0}" style="--d:${depth}"><span><i>${ic(open ? 'down' : 'right', 12)}</i>${esc(name)} <span class="q">${k.n.toLocaleString()}${k.nNew ? ` · ${k.nNew} new` : ''}</span></span><span></span></div>`);
      if (open) walk(k, rel, depth + 1); }
    for (const s of t.songs.concat(loose).sort((a, b) => a.rel.localeCompare(b.rel))) {
      const nm = s.rel.split('/').pop().replace(/\.(flac|wav)$/i, '').replace(/ \((ful)\)$/, '');
      out.push(`<div class="dlrow song ${S.song === s.rel ? 'cur' : ''}" data-dlrel="${esc(s.rel)}" style="--d:${depth}" title="${esc(s.rel)}"><span>${esc(nm)}${s.new ? '' : ' <span class="q">· waiting for your “scan”</span>'}</span><span>${dlDots(s.step)}<span class="dlw">${esc(s.word)}${s.running ? ' …' : ''}</span></span></div>`); } };
  walk(tree, '', 0);
  if (!out.length) out.push(`<div class="hnote">${f ? 'No songs at this step.' : 'Nothing on its way. New Soulseek downloads show up here.'}</div>`);
  return head + out.join('');
}
// Andy 04:24 Dec 23: "Downloaded" = what Soulseek has finished, in its own folders (album folders start shut)
function dlGotTree(got, on, out) {
  if (!got.length || !on) return;
  const open0 = !S.dlShut.has('#got');
  out.push(`<div class="dlrow dlfold" data-dlfold="#got" data-o="${open0 ? 1 : 0}" style="--d:0"><span><i>${ic(open0 ? 'down' : 'right', 12)}</i>Downloaded in Soulseek <span class="q">${got.length.toLocaleString()}</span></span><span></span></div>`);
  if (!open0) return;
  const tree = { kids: new Map(), files: [], n: 0 };
  for (const g of got) { const parts = g.rel.split('/'); let t = tree;
    for (const p of parts.slice(0, -1)) { if (!t.kids.has(p)) t.kids.set(p, { kids: new Map(), files: [], n: 0 }); t = t.kids.get(p); t.n++; }
    t.files.push(g); }
  const row = (g, depth) => `<div class="dlrow" style="--d:${depth}" title="${esc(g.path)}"><span>${esc(dlName(g.name))}</span><span>${dlDots(1)}<span class="dlw">Downloaded</span></span></div>`;
  const walk = (t, key, depth) => {
    for (const [name, k] of [...t.kids].sort((a, b) => a[0].localeCompare(b[0]))) {
      const rel = key + '/' + name, open = S.dlOpen.has(rel);
      out.push(`<div class="dlrow dlfold" data-dlfold="${esc(rel)}" data-o="${open ? 1 : 0}" style="--d:${depth}"><span><i>${ic(open ? 'down' : 'right', 12)}</i>${esc(name)} <span class="q">${k.n.toLocaleString()}</span></span><span></span></div>`);
      if (open) walk(k, rel, depth + 1); }
    for (const g of t.files.sort((a, b) => a.name.localeCompare(b.name))) out.push(row(g, depth)); };
  walk(tree, '#got', 1);
}
function dlRender() {
  const panes = $('#panes'); if (!panes) return; let v = $('#dlview');
  if (!v) { v = document.createElement('div'); v.id = 'dlview'; v.setAttribute('role', 'tree'); v.setAttribute('aria-label', 'Songs on their way'); panes.append(v);
    v.addEventListener('click', dlClick); v.addEventListener('contextmenu', dlMenu); }
  if (S.panel !== 'downloads') return;
  const h = dlTreeHtml(); if (v.dataset.h !== h) { const st = v.scrollTop; v.dataset.h = h; v.innerHTML = h; v.scrollTop = st; }
}
function dlClick(e) {
  const f = e.target.closest('[data-dlfold]'); if (f) { const k = f.dataset.dlfold, open = f.dataset.o === '1';
    if (open) { S.dlOpen.delete(k); S.dlShut.add(k); } else { S.dlShut.delete(k); if (!/^#[^/]*$/.test(k)) S.dlOpen.add(k); } DL_KEEP(); return dlRender(); }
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
function dlSideClick(e) { const b = e.target.closest('[data-dlstep]'); if (!b) return false; S.dlStep = b.dataset.dlstep; localStorage.setItem('stemapp.dlStep', S.dlStep); dlRender(); shellRender(true); return true; }
function dlInit() { setInterval(() => { if (S.panel === 'downloads' && !document.hidden) dlLoad(true); }, 5000); onAfter('buildTrack', 'downloads', 40, () => { if (S.panel === 'downloads') dlRender(); }); }
