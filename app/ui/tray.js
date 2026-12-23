'use strict';
// ---------- prep tray ----------
const tray = $('#tray');
const COG = document.getElementById('cog');
// ADR 0080: library search. One box, built once so typing survives the list's redraws; not saved across reloads.
const fold = (t) => String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const SEARCH = (() => { const w = document.createElement('span'); w.id = 'lsearch';
  w.innerHTML = `${ic('search', 12)}<input id="lsq" type="search" placeholder="Search…" aria-label="Search this folder (⌘F)" title="Artist, title, key or tag in this folder (⌘F). Esc clears." autocomplete="off" spellcheck="false"><button id="lsx" aria-label="Clear search" title="Clear (Esc)">✕</button>`;
  const q = w.querySelector('input'), x = w.querySelector('button');
  const upd = () => { S.lq = q.value; x.style.visibility = q.value ? 'visible' : 'hidden'; renderTray(); if (S.panel === 'downloads' && typeof dlRender === 'function') dlRender(); if (S.panel === 'export' && typeof xvRender === 'function') xvRender(); };  // the search box searches the tab you're on (Dec 23)
  q.addEventListener('input', upd); x.addEventListener('click', () => { q.value = ''; upd(); q.focus(); });
  q.addEventListener('keydown', (e) => { e.stopPropagation();
    if (e.key === 'Escape') { e.preventDefault(); if (q.value) { q.value = ''; upd(); } else q.blur(); }
    else if (e.key === 'ArrowDown') { e.preventDefault(); const r = listRels()[0]; q.blur(); if (r) { setPanel($('#lib')); setLibSel(r); } }
    else if (e.key === 'Enter') e.preventDefault(); });
  x.style.visibility = 'hidden'; return w; })();
addEventListener('keydown', (e) => { if ((e.metaKey || e.ctrlKey) && !e.altKey && !e.shiftKey && (e.key === 'f' || e.key === 'F')) { const q = SEARCH.querySelector('input'); if (!q.isConnected) return; e.preventDefault(); e.stopImmediatePropagation(); q.focus(); q.select(); } }, true);
function libMatch(d, words) { // every word must match somewhere; a key-shaped word (Am, C#m, Bb) matches the Key exactly or a whole word
  const keys = [d.key].concat(d.keys || []).filter(Boolean).map(fold), x = trayOf(d.rel);
  const hay = fold([d.artist, d.title, (d.tags || []).join(' '), d.chords, d.family, d.drums, d.vocals, d.era, FEELS[x && x.feel], x && x.time, (d.inst || []).join(' '), (d.inst_all || []).join(' ')].filter(Boolean).join(' ')), toks = hay.split(/[^a-z0-9#-]+/);
  return words.every((w) => /^[a-g][#b]?m?$/.test(w) ? keys.includes(w) || toks.includes(w) : hay.includes(w) || keys.includes(w)); }  // Dec 16: chords, drums, instruments, vocals, era and every key a song uses
const exportOnly = () => S.panel === 'export' && S.tab !== 'learn';  // Andy 06:18 Dec 17: "when export tab open the library shows the songs that are set"
const plainLib = () => (typeof testsOnly === 'function' && testsOnly()) || exportOnly();  // one plain list, no To check / Ready to export headings
function libShown() { const words = fold(S.lq).split(/\s+/).filter(Boolean); let lib = S.lib || [];
  if (exportOnly()) { lib = lib.filter((d) => isFinished(d.rel)); return words.length ? lib.filter((d) => libMatch(d, words)) : lib; }
  if (typeof testsOnly === 'function' && testsOnly()) {  // Andy 02:47 Dec 17: "make the test songs show in the library" (replaces 17:19 Dec 16 empty library): the run's songs, in the run's order
    const by = new Map(lib.map((d) => [d.rel, d])); lib = testsShownRun().rels.map((r) => by.get(r)).filter(Boolean);
    return words.length ? lib.filter((d) => libMatch(d, words)) : lib; }
  if (S.tab === 'learn' && typeof learnAll === 'function') { const L = learnSet(lib); lib = lib.filter((d) => L.has(d.rel) || d.rel === S.song); }  // Andy 21:44 Dec 16: Learn lists only the songs that still need Learn
  return words.length ? lib.filter((d) => libMatch(d, words)) : lib; }
function learnSet(lib) { const c = S.learnSetC, now = Date.now();  // trainRows sorts the whole folder: keep it for a moment while the list redraws
  if (c && c.lib === lib && c.train === S.train && c.tray === S.tray && now - c.at < 3000) return c.set;
  const set = new Set(learnAll(lib).map((d) => d.rel)); S.learnSetC = { lib, train: S.train, tray: S.tray, at: now, set }; return set; }  // the Settings button lives in the song list's toolbar
tray.addEventListener('dragover', (e) => { e.preventDefault(); tray.classList.add('over'); });
tray.addEventListener('dragleave', () => tray.classList.remove('over'));
tray.addEventListener('drop', async (e) => {
  e.preventDefault(); tray.classList.remove('over');
  let d; try { d = JSON.parse(e.dataTransfer.getData('text/plain')); } catch (x) { return; }
  if (d.folder !== undefined) { const r = await api('/api/songs-under?rel=' + encodeURIComponent(d.folder)); trayAdd(r.rels); }
  else if (d.rels) trayAdd(d.rels);
});
async function trayAdd(rels) {
  if (!rels.length) return status('No songs in that folder');
  const r = await api('/api/tray/add', { rels }); S.tray = r.tray; renderTray(); renderFiles(); status(`${rels.length} song${rels.length > 1 ? 's' : ''} in the tray`);
}
function trayOf(rel) { return S.trayMap ? S.trayMap[rel] : S.tray.find((x) => x.rel === rel); }
const isDamaged = (x) => DAMAGED(x);
function songState(x) { return statusOf(x, null, false).state; }  // which scan state a song is in (rules: status.js)
const startable = (r) => { const x = trayOf(r); return !x || (['waiting', 'failed'].includes(x.st)) && !isDamaged(x); };
function startRels() { const lib = (S.lib || []).map((d) => d.rel); const t = libShown().map((d) => d.rel).filter((r) => (S.ticked || new Set()).has(r)); /* ticks count only on shown songs (ADR 0080) */ return (t.length ? t : lib).filter(startable); }
// Andy 2026-12-13 23:03 (library-unify.md): each song sits in ONE tab, the pipeline step it waits on
function stageOf(x) { return statusOf(x, null, !!(x && isCheckSong(x.rel))).stage; }  // rules: status.js
// Andy 2026-12-15 03:13-03:42 (thread "Unify training mode and library tabs"): the steps live in the left Process
// panel, not as library tabs. Five steps: Listen, Quick check, Train, Export, Problems. Check types, Fills and Loops
// fold into Train (a confirmed song with fills/loops still to check only has Train's Loops + fills step left).
// Andy 04:42 (thread "Unify training mode and library tabs"): Quick check and Train merge into ONE step, Learn. Every
// song gets the same checklist; lines the app is sure of come pre-ticked. The key stays 'answer' inside the code.
const PSTEP_NAME = { listen: 'Waiting', easy: 'Check', answer: 'Check', ready: 'Export', problems: 'Problems' };  // Dec 16 words (Andy's card 17:45 Dec 20: the last old ones)
function stepKeyOf(rel) { return songStatus(rel).step; }  // rules: status.js
const STEP_RANK = { answer: 0, easy: 1, listen: 2, ready: 3, problems: 4 };
function stepColCell(d) { const k = stepKeyOf(d.rel), x = trayOf(d.rel), r = (S.train && S.train.songs && S.train.songs[d.rel]) || {};
  if (k === 'answer') { const first = x && isCheckSong(d.rel), o = typeof learnOpen === 'function' ? learnOpen(d.rel) : 0;
    return `<span class="sc stepc tr ${o ? '' : 'sure'}" title="Check: ${o ? `${o} line${o === 1 ? '' : 's'} for you to check` : 'Scan is sure of every line (Enter sets)'}${first ? ' · first song of its kind: check it first' : ''}${r.left_open ? ' · left open' : ''}">${first ? '<span class="star">' + ic('star', 12) + '</span> ' : ''}${r.left_open ? 'Left open' : o ? `Check · ${o} to check` : 'Check · sure'}</span>`; }
  if (k === 'ready') return `<span class="sc stepc" title="${x && x.exported ? 'Exported with final names' : 'Finished: waiting to be exported'}">${x && x.exported ? 'Exported' : 'Export'}</span>`;
  return `<span class="sc stepc ${k === 'problems' ? 'bad' : ''}">${PSTEP_NAME[k]}</span>`; }
// Andy 2026-12-15 16:13 (thread "Grill the app's balance and layout"): the row's mini waveform and the Step words go;
// each row has a play button (from The One) and four segments, Listen, Start, Parts, Export, with no words (hover says).
const PV_PLAY_SVG = ic('play', 10);
// ---------- the stage icon (Andy 22:08-22:17 Dec 16): one line icon per song, yellow = done, grey = not yet ----------
// grey clock = waiting for the scan · grey bulb = to check (click: Check just this song) · yellow tick = Beats + Bar 1
// checked, not set (Andy 23:41 Dec 18) · yellow set icon = set
// (Andy 03:01 Dec 18: every set song teaches Scan, so no per-song bulb switch) · yellow arrow = exported.
const STAGE_SVG = { wait: IC.clock, lock: IC.save, bulb: IC.bulb, tick: IC.check, out: IC.exp, bad: IC.alert };  // icons.js (Live style)
function stageMark(d) { const k = stepKeyOf(d.rel), x = trayOf(d.rel);
  if (k === 'problems') return ['bad', 'bad', 'A problem: see Problems'];
  if (d.locked) { const left = (d.lanes_left || []).length ? ` · still to learn: ${(d.lanes_left || []).map((i) => ({ 1: 'Drums', 4: 'Chords', 5: 'Vocals' })[i]).join(', ')}` : '';
    if (x && x.exported) return ['out', 'on', 'Exported to Live' + left];
    return ['lock', 'on', 'Set · Scan learns from it' + left]; }
  if (k === 'listen') return ['wait', 'off', 'Waiting for the scan'];
  if (typeof testDone === 'function' && testDone(d.rel)) return ['tick', 'on', 'Checked: Beats and Bar 1 · not set (Scan can still improve the rest)'];  // Andy 23:41 Dec 18: a yellow tick = checked, not set
  return ['bulb', 'off', 'To check · click: Check just this song']; }
function stageIcon(d) { const [ic, st, tip] = stageMark(d);
  return `<button class="stg ${st} ${ic}" data-stage="${esc(d.rel)}" title="${esc(tip)}" aria-label="${esc(tip)}"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" ${IC_ATTR} aria-hidden="true">${STAGE_SVG[ic]}</svg></button>`; }
async function stageClick(rel) { const d = (S.lib || []).find((y) => y.rel === rel); if (!d) return; const [ic, st] = stageMark(d);
  if (st === 'off' && ic === 'bulb') { S.learnOnly = rel; return openInLearn(rel); }  // Andy 22:17: a grey bulb = Learn just this song
  if (d.locked) { setLibSel(rel); openSong(rel); } }  // a set song: just open it (no training switch since Andy 03:01 Dec 18)
addEventListener('click', (e) => { const b = e.target.closest && e.target.closest('[data-stage]'); if (!b) return; e.preventDefault(); e.stopPropagation(); stageClick(b.dataset.stage); }, true);
// Andy 2026-12-12 08:23-08:28: after the batch every song sits in Easy / Check / Hard (replaces ⚑ Unsure); saving moves it on
const pileOf = PILE_OF;
const unsure = (x) => ['hard', 'check'].includes(pileOf(x));
const oneTxt = (t) => String(t || '').replace(/\b[Tt]he (Drop|1\.1\.1|One)\b/g, 'Bar 1').replace(/(?<![\d.])1\.1\.1(?![\d.])/g, 'Bar 1').replace(/no clear (Groove|One)\b/g, 'no clear Bar 1').replace(/\bon Groove\b/g, 'on Bar 1').replace(/'s One\b/g, "'s Bar 1").replace(/\bGroove\b(?! (?:A|B|C|loop|intro|re-check)\b)/g, 'Bar 1');  /* Andy 03:16 Dec 17: the Groove is now "Bar 1" */  // old flags said Drop / 1.1.1 / The One (Andy 04:48 Dec 16: "Groove")
const pileWhy = (x) => oneTxt((x.pile_why && x.pile_why.length ? x.pile_why : x.flags || []).join('; '));
// Andy 04:37 (tapped): each step's own order, the songs most useful to check or learn on top. A column sort is only a view;
// clicking the step again puts this order back, and "next song" after a Confirm follows it.
function stepOrder(k, rows, lib) {
  if (k === 'answer' && typeof trainRows === 'function') { const t = typeof learnAll === 'function' ? learnAll(lib) : trainRows(lib, 'todo'),  /* one list: open, to learn, Confirm all (Andy 09:17 Dec 15) */ rs = new Set(rows.map((d) => d.rel)), t2 = t.filter((d) => rs.has(d.rel)) /* only this group's songs: a set song with lanes left to learn was listed twice (audit Dec 17b) */, ts = new Set(t2.map((d) => d.rel)), all = t2.concat(rows.filter((d) => !ts.has(d.rel))); return typeof testFirst === 'function' ? testFirst(all) : all; }  // the open test run's songs on top (Andy 16:40 Dec 16)
  if (k === 'listen') { const by = {}, out = []; for (const d of rows) { const f = d.rel.split('/').slice(0, -1).join('/'); (by[f] = by[f] || []).push(d); }  // the kind of song isn't known before listening:
    const fs = Object.values(by); for (let i = 0; out.length < rows.length; i++) for (const a of fs) if (a[i]) out.push(a[i]); return out; }  // take turns across subfolders so every genre gets heard early
  if (k === 'ready') return rows.map((d, i) => [d, i]).sort((a, b) => ((trayOf(a[0].rel) || {}).reviewed_at || 0) - ((trayOf(b[0].rel) || {}).reviewed_at || 0) || a[1] - b[1]).map((p) => p[0]);  // oldest confirmed first
  if (k === 'problems') { const rk = (d) => { const x = trayOf(d.rel); return isDamaged(x) ? 1 : x && x.st === 'failed' ? 0 : 2; }; return rows.map((d, i) => [d, i]).sort((a, b) => rk(a[0]) - rk(b[0]) || a[1] - b[1]).map((p) => p[0]); }  // failed, then damaged, then no beat
  return rows; }
// audit Dec 15 (Andy picked "build all 6"): a big folder used to put every row in the page (60k+ elements at 1,500
// songs: 2 s to open, slow scrolling). Past LIB_VIRT songs only the rows near the scroll position are drawn, with
// spacers above and below; scrolling swaps them. S.rowRels is always the whole list in order.
const LIB_VIRT = 300, LIB_RH = 30, LIB_BUF = 40;  // LIB_RH = .lrow min-height (--row-h in app.css, 30 px, border included; Andy 2026-12-17 "Medium")
// Thread "Make the library song list easier to read" (Andy 20:18-22:27 UTC Dec 16): rows sit under foldable headings by
// what needs doing; one Song column ("Title · Artist", artist first when sorted by artist); then BPM, Key (later keys
// "G → Ab"), Chords (family on hover), Feel, Drums, Instruments (families, exact list on hover), Vocals, Era.
// Start and Tags columns are gone; "relearned" is a small ↻ after the name. A column with nothing in it is hidden.
const LIB_GROUPS = [['learn', 'To check'], ['ready', 'Ready to export'], ['listen', 'Waiting to listen'], ['done', 'Done'], ['problems', 'Problems']];
function libGroupOf(rel) { const k = stepKeyOf(rel), x = trayOf(rel); return k === 'answer' || k === 'easy' ? 'learn' : k === 'ready' ? (x && x.exported ? 'done' : 'ready') : k === 'listen' ? 'listen' : 'problems'; }
function libFolded() { return S.lfold || (S.lfold = new Set(JSON.parse(localStorage.getItem('stemapp.lfold') || '["done","problems"]'))); }
function libHeadHtml(h) { const shut = libFolded().has(h.head);
  return `<div class="lrow lgh ${h.need ? 'need' : ''}" data-head="${h.head}" role="presentation" title="${shut ? 'Show' : 'Hide'} these songs"><span class="car">${ic(shut ? 'right' : 'down', 12)}</span><span class="ghn">${esc(h.label)}</span><span class="ghc">${h.n}</span></div>`; }
const LIB_COLS = ['status', 'scan', 'bpm', 'key', 'feel', 'chords', 'drums', 'vocals', 'era', 'genre', 'date'];  // songlist.js: own block (Status ... Vocals) | ▶ Song | Era Genre Date (Andy's grill Dec 23 19:26-20:03; Instruments on hover of the song)  // genre + status: Andy's grill Dec 23 (one wide Library list)  // scan: on Tests only (tests.js scanCellHtml)
// Andy's words (Dec 23 05:37-05:42): a Library song is Ready (scanned with Beat This, ready to check), Set, Exported,
// or has a Problem
function libStatus(d) { const k = stepKeyOf(d.rel), x = trayOf(d.rel); return k === 'problems' ? 'Problem' : d.locked ? (x && x.exported ? 'Exported' : 'Set') : 'Ready'; }
function libRowHtml(d, tick) { if (d.head) return libHeadHtml(d); const x = trayOf(d.rel), byArtist = S.lsort && S.lsort[0] === 'artist';
  const a = esc(d.artist || ''), t = esc(d.title || d.name), rl = d.relearned ? ` <span class="relrn" title="Redone when Scan learned (#${d.relearned})'s markers (see History)">${ic('redo', 11)}</span>` : '';
  const name = byArtist ? `<b>${a}</b>${t ? `<span class="sart"> · ${t}</span>` : ''}` : `<b>${t}</b>${a ? `<span class="sart"> · ${a}</span>` : ''}`;
  const more = (d.keys || []).filter((k) => k && k !== d.key);
  return `<div class="lrow ${S.song === d.rel ? 'cur' : ''} ${S.libRel === d.rel ? 'lsel' : ''} ${S.pv && S.pv.rel === d.rel ? 'pvrow' : ''} ${tick.has(d.rel) ? 'picked' : ''}" role="option" aria-selected="${S.libRel === d.rel}" data-rel="${esc(d.rel)}"><span class="pkmark" aria-hidden="true"></span>`
    + `<span class="c-status st-${libStatus(d).toLowerCase()}">${libStatus(d)}</span>`
    + `<span class="c-scan">${typeof scanCellHtml === 'function' ? scanCellHtml(d.rel) : ''}</span>`
    + `<span class="c-bpm bpm">${d.bpm ? Math.round(+d.bpm) : ''}</span>`
    + `<span class="c-key" title="${more.length ? esc(`Changes key: ${[d.key].concat(more).join(' → ')}`) : ''}">${d.key ? `<span class="key">${esc(d.key)}</span>` : ''}${more.map((k) => ` <span class="kto">→ ${esc(k)}</span>`).join('')}</span>`
    + `<span class="c-feel mut" title="Time signature (his pick, else Scan's guess)">${esc((x && x.feel === 'nobeat' ? FEELS.nobeat : x && x.time) || '')}</span>`  /* Andy's grill Dec 23: the Feel column shows the time signature */
    + `<span class="c-chords" title="${esc(d.family || '')}">${esc(d.chords || '')}</span>`
    + `<span class="c-drums">${esc(d.drums || '')}</span>`
    + `<span class="c-vocals">${esc(d.vocals || '')}</span>`
    + `<span class="pvc"><button class="pvplay" data-pvplay="${esc(d.rel)}" aria-label="Play ${esc(d.title)} from Bar 1" title="Play from Bar 1 · 1 / 2: previous / next part · Space or Esc stops">${PV_PLAY_SVG}</button></span>`
    + `<span class="c-song" title="${esc([d.name, (d.inst_all || d.inst || []).length ? 'Instruments: ' + (d.inst_all || d.inst).join(', ') : ''].filter(Boolean).join('\n'))}">${name}${rl}</span>`  /* Andy's grill Dec 23: Instruments only on hover of the song */
    + `<span class="c-era">${esc(d.era || libEra(d.rel))}</span>`
    + `<span class="c-genre">${esc(libGenre(d.rel))}</span>`
    + `<span class="c-date mut" title="${d.mtime ? esc([d.mwhy, new Date(d.mtime * 1000).toLocaleString()].filter(Boolean).join(' · ')) : ''}">${esc(finderDate(d.mtime))}</span></div>`; }
// Andy 16:16 Dec 18: "Date Modified" like Finder's: Today / Yesterday with the time, otherwise the date and time.
// Andy 21:35 Dec 19: the date is the song's last scan, Set or change (engine.last_change); hover says what changed
function finderDate(s, now = new Date()) { if (!s) return ''; const t = new Date(s * 1000), day = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const dd = Math.round((day(now) - day(t)) / 864e5), hm = t.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' });
  if (dd === 0) return `Today at ${hm}`; if (dd === 1) return `Yesterday at ${hm}`;
  return `${t.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })} at ${hm}`; }
function libWindow(n) { const b = tray.querySelector('.lbody'), top = b ? b.scrollTop : (S.vTop || 0), h = b ? b.clientHeight : 800;
  const s0 = Math.max(0, Math.floor(top / LIB_RH) - LIB_BUF); return [s0, Math.min(n, s0 + Math.ceil(h / LIB_RH) + 2 * LIB_BUF)]; }
function libRowsHtml(rows, tick) { S.rowRels = rows.filter((d) => !d.head).map((d) => d.rel); S.rowData = rows; S.rowTick = tick;
  if (rows.length <= LIB_VIRT) { S.vWin = null; return rows.map((d) => libRowHtml(d, tick)).join(''); }
  const [a, b] = S.vWin = libWindow(rows.length);
  return `<div class="lvpad" style="height:${a * LIB_RH}px"></div><div class="lvrows">${rows.slice(a, b).map((d) => libRowHtml(d, tick)).join('')}</div><div class="lvpad" style="height:${(rows.length - b) * LIB_RH}px"></div>`; }
// swap the drawn rows when the scroll position leaves the drawn window (or force=true)
function libShift(force) { if (!S.vWin || !S.rowData) return; const body = tray.querySelector('.lbody'), box = body && body.querySelector('.lvrows'); if (!box) return;
  const n = S.rowData.length, [a, b] = S.vWin, [a2, b2] = libWindow(n), first = Math.floor(body.scrollTop / LIB_RH), last = first + Math.ceil(body.clientHeight / LIB_RH);
  if (!force && first - a >= 10 && b - last >= 10) return;  // still well inside the drawn rows
  const oldMini = {}; box.querySelectorAll('canvas.mini').forEach((c) => { oldMini[c.dataset.mini] = c; });
  S.vWin = [a2, b2]; box.previousElementSibling.style.height = a2 * LIB_RH + 'px'; box.nextElementSibling.style.height = (n - b2) * LIB_RH + 'px';
  box.innerHTML = S.rowData.slice(a2, b2).map((d) => libRowHtml(d, S.rowTick || new Set())).join('');
  box.querySelectorAll('canvas.mini').forEach((c) => { const o = oldMini[c.dataset.mini]; if (o) { c.replaceWith(o); delete oldMini[c.dataset.mini]; } });
  for (const k in oldMini) miniIO.unobserve(oldMini[k]);
  S.trayCur = S.song; drawMinis(); scanRows(); }
// UX audit Dec 15: Tab reaches the song list; with nothing picked yet, the first song is picked (↑ ↓ then move, Enter opens)
tray.addEventListener('focusin', (e) => { if (!e.target.classList || !e.target.classList.contains('lbody') || (typeof libRel === 'function' && libRel())) return; const f = listRels()[0]; if (f) setLibSel(f); });
tray.addEventListener('scroll', (e) => { if (e.target.classList && e.target.classList.contains('lbody') && S.vWin) libShift(); }, true);
// the songs in list order (the whole list, drawn or not)
function listRels() { return S.rowRels && tray.querySelector('.lbody') ? S.rowRels : [...tray.querySelectorAll('.lrow[data-rel]')].map((r) => r.dataset.rel); }
// a song's row, scrolling the list so it is drawn first when it is off screen in a big folder
function rowEl(rel) { if (!rel) return null; let r = tray.querySelector(`.lrow[data-rel="${CSS.escape(rel)}"]`); if (r || !S.vWin || !S.rowRels) return r;
  const i = (S.rowData || []).findIndex((d) => d.rel === rel && !d.head), body = tray.querySelector('.lbody'); if (i < 0 || !body) return null;
  body.scrollTop = Math.max(0, i * LIB_RH - body.clientHeight / 2); libShift(true); return tray.querySelector(`.lrow[data-rel="${CSS.escape(rel)}"]`); }
function renderTray() {
  S.trayMap = Object.fromEntries(S.tray.map((x) => [x.rel, x]));
  const lib = libShown(), run = S.job.running, tick = S.ticked || (S.ticked = new Set());
  const cnt = { all: lib.length, waiting: 0, answer: 0, easy: 0, ready: 0, failed: 0, damaged: 0, nobeat: 0, running: 0, auto: 0, problems: 0 };
  cnt.fix = S.fixMap ? lib.filter((d) => S.fixMap[d.rel]).length : 0; if (!S.fixMap && S.lfilter === 'fix') S.lfilter = S.lfilterPrev || 'answer';
  Object.assign(cnt, { listen: 0, check: 0, fills: 0 }); cnt.ready = 0; cnt.easy = 0; cnt.answer = 0;
  lib.forEach((d) => { cnt[stageOf(trayOf(d.rel))]++; }); if (typeof trainRows === 'function') cnt.answer = trainRows(lib, 'todo').length;  // one tab per song: the tab numbers add up to All
  lib.forEach((d) => { const x = trayOf(d.rel); const ss = songState(x); if (!['easy', 'answer', 'ready'].includes(ss)) cnt[ss]++; if (x && x.auto) cnt.auto++; if (x && x.teachq) cnt.teachq++; if (x && x.cut_ready) cnt.cut = (cnt.cut || 0) + 1; });
  if (['hard', 'questions', 'check', 'fills', 'loops'].includes(S.lfilter)) S.lfilter = 'answer';  // Check types, Fills, Loops fold into Train (Andy 03:31-03:32)
  if (['failed', 'damaged'].includes(S.lfilter)) S.lfilter = 'problems';  // Andy 23:46: one Problems tab
  if (S.lfilter === 'easy') S.lfilter = 'answer'; if (S.lorder === 'easy') S.lorder = 'answer';  // Quick check is part of Learn now (Andy 04:42)
  if (S.lfilter === 'waiting') S.lfilter = 'listen'; if (S.lfilter === 'fix' && !S.fixOpen) S.lfilter = 'answer';
  const F = S.lfilter || 'all';
  // Andy 03:27: the library always shows the whole folder; picking a step in Process sorts that step's songs to the top (tinted)
  S.pcnt = { listen: 0, easy: 0, answer: 0, ready: 0, problems: 0 }; const SK = {}; lib.forEach((d) => { const k = stepKeyOf(d.rel); SK[d.rel] = k; S.pcnt[k]++; });
  // Andy 04:34-04:36: the library's order is the STEP he clicked (S.lorder), most useful on top; opening a song from another
  // step turns the panel (S.lfilter) but leaves the library's order alone, it only highlights the row
  if (!S.lorder || (S.lorder !== F && ['fix', 'auto'].includes(F))) S.lorder = F; const O = ['fix', 'auto'].includes(F) ? F : S.lorder;
  const inStep = (d) => O === 'fix' ? !!(S.fixMap && S.fixMap[d.rel]) : O === 'auto' ? !!(trayOf(d.rel) || {}).auto : O !== 'all' && SK[d.rel] === O;
  let topR = stepOrder(O, lib.filter(inStep), lib); const topS = new Set(topR.map((d) => d.rel)); let rest = lib.filter((d) => !topS.has(d.rel));  // Learn's Confirm tab brings confirmed songs up too
  S.inStep = new Set(topR.map((d) => d.rel)); S.stepTop = topR.length ? topR[0].rel : null;
  let rows = topR.concat(rest);
  const pileRank = (d) => { const x = trayOf(d.rel), p = pileOf(x); return p === 'hard' ? 0 : p === 'check' ? 1 : p === 'easy' ? 2 : x && x.reviewed ? 3 : 4; };  // Andy 2026-12-12 11:19: sort by pile
  if (S.lsort) { const [k, dir] = S.lsort; const srt = (a, b) => { const sv = (d) => k === 'step' ? STEP_RANK[SK[d.rel]] : k === 'pile' ? pileRank(d) : k === 'feel' ? (trayOf(d.rel) || {}).time || '~' : k === 'bpm' ? (d.bpm ? +d.bpm : 1e9) : k === 'date' ? -(d.mtime || 0) : k === 'scan' ? scanRank(d.rel) : k === 'inst' ? (d.inst || []).join(' ') || '~' : k === 'title' ? fold(d.title || d.name) : k === 'artist' ? fold(d.artist) || '~' : k === 'genre' ? libGenre(d.rel) || '~' : k === 'era' ? d.era || libEra(d.rel) || '~' : k === 'status' ? libStatus(d) : d[k] ?? '~', va = sv(a), vb = sv(b); return (typeof va === 'number' && typeof vb === 'number' ? va - vb : String(va).localeCompare(String(vb))) * dir; }; rows = plainLib() ? lib.slice().sort(srt) : topR.slice().sort(srt).concat(rest.slice().sort(srt)); }  // a header sort sorts within: the picked step's songs stay on top
  const plainTests = plainLib();  // Andy 06:01 Dec 17: on Tests the run's songs are one plain list in run order, no To check / Ready to export headings
  if (plainTests) { if (!S.lsort) rows = lib.slice(); }
  else { const by = {}; for (const d of rows) (by[libGroupOf(d.rel)] = by[libGroupOf(d.rel)] || []).push(d);
    const fo = libFolded(), out = [];
    for (const [g, label] of LIB_GROUPS) { const rs = by[g]; if (!rs || !rs.length) continue;
      const rs2 = S.lsort ? rs : g === 'learn' ? stepOrder('answer', rs, lib) : g === 'listen' ? stepOrder('listen', rs, lib) : g === 'ready' ? stepOrder('ready', rs, lib) : g === 'problems' ? stepOrder('problems', rs, lib) : rs;
      out.push(...rs2); }  /* Andy 16:23 Dec 17 (thread "Tidy the app's lines, edges and order"): no To check / Ready headings; one flat list per tab, stage order kept, the stage icon tells each song's stage */
    rows = out; if (!S.lsort) rows = slSort(S.tab, rows, null, null, libStatus); }  // Andy 19:44 Dec 23: process order (Ready > Set > Exported, Problem last); the Status heading brings one to the top
  const scanned = lib.some((d) => { const x = trayOf(d.rel); return x && ['done', 'failed'].includes(x.st); });
  const nStart = startRels().length, nTicked = lib.filter((d) => tick.has(d.rel)).length;
  /* DESIGN.md §8: real numbered step tabs. A finished step shows a grey ✓ for its number; the count is orange only when those songs need you; empty tabs stay put with a dim 0 */
  const STEPN = { listen: 1, check: 2, easy: 3, answer: 4, fills: 5, ready: 7 }, NEEDS = { easy: 1, answer: 1, fills: 1 };
  const TIP = { all: 'All: every song in this folder', listen: 'Waiting: songs not scanned yet', check: 'Check types: one song per kind to check first', easy: 'Quick check: songs Scan is sure of, then Set all', answer: 'Check: unsure songs, step by step', fills: 'Fills: check before cutting', ready: 'Export: finished songs waiting', problems: 'Problems: damaged, failed or no beat' };
  const tab = (k, label, cls = '') => { if (k === 'problems' && !cnt[k] && F !== k) return ''; const n = cnt[k] || 0, num = STEPN[k], done = !n && scanned && (k === 'listen' || (k === 'check' && !!S.checks));  // a tick only once a scan has run here (review 2026-12-14)
    return `<button title="${esc(TIP[k] || '')}${num ? ` (⌘${num})` : ''}" class="ltab ${cls} ${F === k ? 'on' : ''} ${done ? 'done' : ''}" data-f="${k}" aria-pressed="${F === k}">${num ? `<i class="sn">${done ? ic('check', 10) : num}</i>` : ''}${label}${done ? '' : `<b class="${!n ? 'z' : NEEDS[k] ? 'need' : ''}">${n}</b>`}</button>`; };
  const sep = '<span class="lsep" aria-hidden="true">›</span>', T = (S.qs && S.qs.types) || {}, nReady = Object.keys(T).filter((k) => T[k].status === 'result').length;
  const key = JSON.stringify([S.fixOpen, S.lq, S.folder, F, S.lorder, S.lsort, S.qs && JSON.stringify([S.qs.busy, S.qs.order, S.easyScore]), JSON.stringify(cnt), scanned, rows.map((d) => d.head ? d.head + d.n : d.rel), rows.map((d) => d.head ? 0 : trayOf(d.rel)), rows.map((d) => d.head ? 0 : [d.locked, d.key, d.keys, d.bpm, d.chords, d.drums, d.inst, d.vocals, d.era, d.mtime, d.mwhy, d.relearned, stepColCell(d)]), [...tick], run, S.libLoading]);
  // Audit Dec 15: opening a song used to rebuild every row (1.2 s on a 1,500-song folder); now only its row's look changes
  learnTray(); if (key === S.trayKey) { markCurRow(); return renderJob(); } S.trayKey = key; S.trayCur = S.song;
  const sc = tray.querySelector('.lbody'), top = sc ? sc.scrollTop : 0, oldMini = {};
  tray.querySelectorAll('canvas.mini').forEach((c) => { oldMini[c.dataset.mini] = c; });
  const why = (x) => { if (!x) return ''; if (isDamaged(x)) return '<span class="why bad" title="Can\'t decode the audio: find a fresh copy (Problems tab)">damaged file</span>'; if (x.st === 'failed') return `<span class="why bad">${ic('x', 12)} ${esc(shortFlags(x.flags) || 'failed')}</span>`; if (x.pile === 'nobeat' && !x.reviewed) return `<span class="why" title="${esc((x.pile_why || [])[0] || '')}">no beat: set aside</span>`;
    const parts = []; { const fx = S.fixMap && S.fixMap[x.rel]; if (fx) parts.push(`<span class="why" style="color:#7fd17f" title="What Fix them would do">→ ${esc(fixMove(fx))}</span>`); }
    { const pl = pileOf(x); if (pl === 'hard' || pl === 'check') parts.push(`<span class="why"><span class="pdot ${pl}" title="${pl === 'hard' ? 'Problem' : 'The app was a little unsure'}"></span>${esc(qText(x))}</span>`); } if (x.auto) parts.push(`<span class="why fill" title="Re-fixed after you fixed ${esc(x.auto)}">auto</span>`); return parts.join(' '); };
  const ar = (k) => S.lsort && S.lsort[0] === k ? ((S.lsort[1] > 0) !== (k === 'date') ? ' ' + ic('up', 10) : ' ' + ic('down', 10)) : '';  // Date: first click = newest first, arrow down like Finder
  const hd = (k, l) => `<span class="c-${k}" data-sort="${k}" style="position:relative">${l}${ar(k)}<i class="colgrip" data-col="${k}" title="Drag to resize"></i></span>`;
  const allOn = rows.length && rows.every((d) => tick.has(d.rel));
  // Andy 2026-12-12: one line per song. Columns resize by dragging a header edge (saved); Reason is always as wide as its
  // longest text in this list, and Artist/Title shrink (with …) when space runs short.
  const cw = colW();
  S.reasonW = 0;  // Andy 23:03: no Question column (hover the amber ? instead) /* Andy 02:10: capped (… + hover for longer), so the preview strip stays as wide as when searching */
  const cols = colsFor(cw);
  const lsq = SEARCH.querySelector('input'), lsFocus = document.activeElement === lsq, lsSel = [lsq.selectionStart, lsq.selectionEnd];
  tray.innerHTML = `<div id="tbar" style="display:flex;align-items:center;gap:10px;padding:9px 12px;flex-wrap:nowrap;position:relative">
    <span id="lsslot"></span><span class="mut" style="font-size:12px;white-space:nowrap">${""/* Andy 00:23 Dec 16: no "Songs to check on top (N)" / "No Export songs here" notes; only the put-back-order button */}${O !== 'all' && PSTEP_NAME[O] && S.inStep.size && S.lsort ? `<button class="ltab" id="lorderback" style="padding:0 4px" title="Put back the ${esc(PSTEP_NAME[O])} order (most useful on top)">${esc(PSTEP_NAME[O])} order</button>` : F === 'fix' ? 'Songs Fix similar would change on top' : ''}</span>${S.qs && S.qs.busy && S.qs.busy.running ? `<span class="mut" style="font-size:12px">${esc(S.qs.busy.step || 'Working')}${S.qs.busy.total ? ` (${S.qs.busy.done}/${S.qs.busy.total})` : ''}…</span>` : ''}
    <span id="libsize">${libSize()}</span><div style="flex:1"></div>
    ${nTicked ? `<span class="mut" style="font-size:12px">${nTicked} picked · <button class="ltab" id="untick" style="padding:0 4px" title="Unpick all (Esc)">clear</button></span>` : ''}
    
    <span id="actgrp" style="display:none"><button class="tb" id="startbtn" ${run || !nStart ? 'disabled' : ''} title="${nTicked ? 'Runs the picked songs that are waiting' : 'Runs every waiting song in this folder (subfolders too)'}">Start extracting${nStart ? ' (' + nStart + ')' : ''}</button>
</span></div>
    <div class="lbody" tabindex="0" role="listbox" aria-label="Songs: ↑ ↓ to move, Enter to open" style="flex:1 1 auto;overflow:auto;${slVars(S.tab, cw, colHidden())}">
    ${slHeadHtml(S.tab, ar, colHidden())}
    ${S.libLoading ? '<div class="empty">Loading…</div>' : S.folder == null ? '<div class="empty">Pick a folder on the left. Then right-click it > Scan new.</div>' : !rows.length ? (exportOnly() ? (S.lq && S.lq.trim() ? `<div class="empty">No set songs match "${esc(S.lq.trim())}" <button class="tb" id="lsclear">Clear</button></div>` : '<div class="empty">No set songs in this folder yet.</div>') : typeof testsOnly === 'function' && testsOnly() ? (S.lq && S.lq.trim() ? `<div class="empty">No test songs match "${esc(S.lq.trim())}" <button class="tb" id="lsclear">Clear</button></div>` : '<div class="empty">This test run\'s songs aren\'t in the library.</div>') : S.lq && S.lq.trim() ? `<div class="empty">No songs match "${esc(S.lq.trim())}" in this folder <button class="tb" id="lsclear">Clear</button></div>` : `<div class="empty">${F === 'all' ? 'No songs in this folder.' : F === 'listen' ? (scanned ? 'All songs scanned.' : 'No songs waiting.') : !scanned && cnt.listen ? 'Nothing yet: right-click the folder > Scan new.' : 'No songs waiting on this step.'}</div>`) : libRowsHtml(rows, tick)}</div>`;
  tray.querySelectorAll('canvas.mini').forEach((c) => { const o = oldMini[c.dataset.mini]; if (o) { c.replaceWith(o); delete oldMini[c.dataset.mini]; } });
  for (const k in oldMini) miniIO.unobserve(oldMini[k]);
  const nb = tray.querySelector('.lbody'); if (nb) nb.scrollTop = top;
  /* Andy 03:37: Settings lives in the learn tray now */
  const ls = tray.querySelector('#lsslot'); if (ls) ls.replaceWith(SEARCH);
  topBarMerge();
  { const tb = tray.querySelector('#tbar'), lt = tb && tb.querySelector('.ltabs'); for (const c of ['tight', 'tighter']) { if (lt && lt.scrollWidth > lt.clientWidth + 4) tb.classList.add(c); } }  // tabs never hide: squeeze the row before it would scroll
  if (lsFocus) { lsq.focus(); try { lsq.setSelectionRange(lsSel[0], lsSel[1]); } catch (x) {} } // typing survives the redraw
  const lc = tray.querySelector('#lsclear'); if (lc) lc.onclick = () => SEARCH.querySelector('#lsx').click();
  placeLoopsBtn(); fitCols();
  drawMinis(); scanRows();
  renderJob();
}
function markCurRow() {
  if (S.trayCur === S.song) return; const row = (rel) => rel ? tray.querySelector(`.lrow[data-rel="${CSS.escape(rel)}"]`) : null;
  for (const rel of [S.trayCur, S.song]) { const r = row(rel); if (r) { r.classList.toggle('cur', rel === S.song); } }
  S.trayCur = S.song; }
function colNeed(c, h) { return slMinW(S.tab, c, h); }
function colMin(c) { return colNeed(c, colHidden()); }
// Andy 23:55: the preview strip takes the spare width and shrinks first (to 180 px); then Tags, Steps, BPM, Key hide in that order
const HIDE_ORDER = ['date', 'era', 'genre'];  // Andy's grill Dec 23 19:33: the own block keeps its width (the song name never moves), so a narrow window hides shared columns first  // Dec 23: Era, Genre and Status matter more in the one wide list  // narrow window: these hide first; Song, BPM and Key always stay (Andy 22:24 Dec 16 order)
function colHidden() { return S.colHide || []; }
function fitCols() {
  const body = tray.querySelector('.lbody'); if (!body) return; const c = colW(), W = body.clientWidth;
  // a column with nothing in it in this folder is hidden (Andy 22:27 Dec 16: Drums, Instruments, Vocals appear once their listeners fill them)
  const rows = (S.rowData || S.lib || []).filter((d) => !d.head), has = (f) => rows.some(f);
  const HAS = { scan: (d) => typeof scanMarks === 'function' && !!scanMarks(d.rel), chords: (d) => !!d.chords, feel: (d) => { const x = trayOf(d.rel); return !!(x && (x.time || x.feel === 'nobeat')); }, drums: (d) => !!d.drums, vocals: (d) => !!d.vocals, era: (d) => !!d.era, date: (d) => !!d.mtime };
  let h = Object.keys(HAS).filter((k) => !has(HAS[k]));
  for (const k of HIDE_ORDER) { if (colNeed(c, h) <= W) break; if (!h.includes(k)) h = h.concat(k); }
  if (JSON.stringify(h) !== JSON.stringify(colHidden())) S.colHide = h;
  for (const k of LIB_COLS) body.classList.toggle('h-' + k, h.includes(k));
  body.style.setProperty('--cols', colsFor(c)); body.style.setProperty('--minw', colNeed(c, h) + 'px'); body.style.setProperty('--shadex', slShadeX(S.tab, c, h) + 'px');
}
const PVC_W = 30;  // ▶ only: the step bar went (Andy 22:17 Dec 16, the top-right panel shows the song's steps)
const STAGE_W = 28;  // the stage icon (Andy 22:08-22:17 Dec 16)
function colsFor(c) { return slCols(S.tab, c, colHidden()); }  // songlist.js: own block | ▶ | Song | Era Genre Date  // spare width goes to the right end, so BPM and Key sit next to the name
// Short wording for the one-line Reason column; the full text is on hover
function shortFlags(f) { return (f || []).map((t) => oneTxt(t)
  .replace(/^tempo: tempo mismatch: beat this ([\d.]+) vs name ([\d.]+).*/i, (m, a, b) => `BPM ${(+a).toFixed(1)}, name ${(+b).toFixed(1)}`)
  .replace(/^tempo: /i, '').replace(/^finders disagree on the (Drop|1\.1\.1)$/i, 'Bar 1 unsure').replace(/^(Drop|1\.1\.1) is a guess$/i, 'Bar 1 guessed').replace(/^Drop\b/, 'Bar 1')
  .replace(/^tempo at (?:Drop|1\.1\.1) ([\d.]+) vs ([\d.]+)$/i, 'Bar 1 tempo $1/$2').replace(/^lots of drift markers$/i, 'drifts')
  .replace(/^key: MIK (\S+) vs Keysh (\S+).*/i, 'key $1 or $2?').replace(/^key: Keysh unsure \([\d.]+\): (\S+) or (\S+)\?.*/i, 'key $1 or $2?')
  .replace(/^can't decode the audio.*/i, "damaged: can't decode audio").replace(/["']?\/(Volumes|Users)\/[^"']*["']?/g, '…')
  .replace(/^(.{70}).+/, '$1…')).join(' · '); }
function colW() { return Object.assign({ song: 400, scan: 76, bpm: 44, key: 76, chords: 74, feel: 48, drums: 84, inst: 190, vocals: 58, era: 60, genre: 110, status: 104, date: 150, prog: 150, qual: 110, from: 150, rack: 250, tags: 150 }, S.colW || (S.colW = JSON.parse(localStorage.getItem('colW') || '{}'))); }
tray.addEventListener('pointerdown', (e) => {
  const g = e.target.closest('.colgrip'); if (!g) return; e.preventDefault(); e.stopPropagation();
  const k = g.dataset.col, x0 = e.clientX, w0 = colW()[k], body = tray.querySelector('.lbody');
  const mv = (m) => { S.colW[k] = Math.max(30, Math.min(800, w0 + m.clientX - x0)); const c = colW(); body.style.setProperty('--cols', colsFor(c)); body.style.setProperty('--minw', colMin(c) + 'px'); body.style.setProperty('--shadex', slShadeX(S.tab, c, colHidden()) + 'px'); };
  const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); localStorage.setItem('colW', JSON.stringify(S.colW)); listChanged(); S.gripUp = Date.now(); };
  addEventListener('pointermove', mv); addEventListener('pointerup', up);
});
function placeLoopsBtn() { // the preview moved to the left (Andy 23:43): the loops button just sits at the start of the toolbar
  const btn = tray.querySelector('#loopsbtn'); if (btn) { btn.style.position = 'static'; btn.style.transform = 'none'; } return;
  const row = null;
  const bar = btn.parentElement.getBoundingClientRect(); // on the toolbar line, centred over the fill / tonA / tonB chips
  const pv = tray.querySelector('.lhead>.pvh .pvin'); if (!pv) return;
  const p = tray.querySelector('.lhead>.pvh').getBoundingClientRect(), a = { left: p.left }, b = { right: p.right };
  btn.style.left = ((a.left + b.right) / 2 - bar.left - btn.offsetWidth / 2) + 'px';
  const g = tray.querySelector('#actgrp'), rh = tray.querySelector('#reasonhd'); // Settings / Start / ⋯ centred above the Reason column (Andy 2026-12-12), never under the scissor
  if (g && rh) { g.style.marginRight = '0px'; const gr = g.getBoundingClientRect().right, sl = btn.getBoundingClientRect().left;
    const r = rh.getBoundingClientRect(), gw = g.getBoundingClientRect().width; // centred over Reason
    g.style.marginRight = Math.max(0, gr - (r.left + r.width / 2 + gw / 2), gr - sl + 10) + 'px';
    const gb = g.getBoundingClientRect(); btn.style.top = (gb.top + gb.height / 2 - bar.top) + 'px'; } }  // same line as Start, even when the toolbar wraps
// Fix songs (Andy's card 04:15 Dec 20; "Update to today's Bar 1" folded into Rescan, card 07:25, thread "Find what in the app could be unified"): on a folder's right-click menu,
// under Rescan this folder (was the Scores page). Each works on the folder that was right-clicked ('' = the whole drive).
const dirPre = (f) => (f ? f.replace(/\/?$/, '/') : '');
const inDir = (x, f) => x.rel.startsWith(dirPre(f));
function toolCounts(f = S.folder) { const tr = S.tray || [];
  return { run: !!(S.job && S.job.running), fin: tr.filter((x) => x.st === 'done' && inDir(x, f)).length,
    unsorted: tr.filter((x) => x.st === 'done' && !x.reviewed && !x.pile && inDir(x, f)).length }; }
async function checkKeys(f = S.folder) { if (!(await askBox('Check the keys of this folder\'s finished songs?', 'Check keys', 'Enter', 'About 5 s a song. Names change only at Export.'))) return;
  try { const rels = (S.tray || []).filter((x) => x.st === 'done' && inDir(x, f)).map((x) => x.rel); if (!rels.length) return status('No finished songs here');
    const r = await api('/api/keycheck', { rels });  /* audit Dec 15: only this folder (it ran every finished song on the drive) */ status(`Checking ${r.songs} keys…`, 5000); refreshTray(); } catch (x) { status(x.message); } }
async function sortPiles(f = S.folder) { const n = toolCounts(f).unsorted; if (!(await askBox(`Sort ${n} songs finished before the piles into Easy / Check / Hard?`, 'Sort them', 'Enter', 'Warps and markers don\'t change.'))) return;
  try { const r = await api('/api/judge-piles', f ? { prefix: dirPre(f) } : {}); status(`Sorting ${r.n} songs…`, 4000); refreshTray(); } catch (x) { status(x.message); } }
// the Fix songs items for a folder's right-click menu: only the ones with songs to fix, none while a scan runs
function fixItems(f) { const c = toolCounts(f), pl = (k) => `${k.toLocaleString()} song${k === 1 ? '' : 's'}`; if (c.run) return [];
  return [c.fin && [`Check keys (${pl(c.fin)})…`, () => checkKeys(f)],
    c.unsorted && [`Sort ${pl(c.unsorted)} into piles…`, () => sortPiles(f)]].filter(Boolean); }
document.addEventListener('input', (e) => { const k = e.target.dataset.lv; if (!k) return; S[k] = +e.target.value; localStorage.setItem('stemapp.' + k, S[k]);
  if (k === 'pvVol' && S.pv && S.pv.a.volume > 0) S.pv.a.volume = pvLevel(); });
tray.addEventListener('change', (e) => {
  const t = e.target; if (t.dataset.tick) { t.checked ? S.ticked.add(t.dataset.tick) : S.ticked.delete(t.dataset.tick); listChanged(); renderTray(); }
  if (t.id === 'tickall') { listRels().forEach((rel) => (t.checked ? S.ticked.add(rel) : S.ticked.delete(rel))); listChanged(); renderTray(); }
});
tray.addEventListener('click', async (e) => {
  if (e.target.closest('input')) return;
  const b = e.target.closest('button'), id = b && b.id;
  if (b && b.dataset.pv) { const row = b.closest('.lrow[data-rel]'); if (S.pv && S.pv.rel === row.dataset.rel && S.pv.tag === b.dataset.pv && !S.pv.a.paused) return pvStop(); return pvPlay(row.dataset.rel, b.dataset.pv); }
  if (b && b.dataset.f) { S.lfilter = b.dataset.f; listChanged(); return renderTray(); }
  if (e.target.closest('.colgrip') || Date.now() - (S.gripUp || 0) < 300) return;
  { const gh = e.target.closest('.lgh[data-head]'); if (gh) { const f = libFolded(), k = gh.dataset.head; f.has(k) ? f.delete(k) : f.add(k); localStorage.setItem('stemapp.lfold', JSON.stringify([...f])); listChanged(); S.trayKey = null; return renderTray(); } }
  if (e.target.closest('[data-sthd]') && e.target.closest('#tray')) { if (S.gripUp && Date.now() - S.gripUp < 300) return; slStCycle(S.tab); S.lsort = null; S.trayKey = null; listChanged(); return renderTray(); }  // Andy 19:47-19:48 Dec 23
  const so = e.target.closest('[data-sort]'); if (so) { const k = so.dataset.sort; S.lsort = S.lsort && S.lsort[0] === k ? (S.lsort[1] > 0 ? [k, -1] : null) : [k, 1]; listChanged(); return renderTray(); }
  if (id === 'untick') { S.ticked.clear(); listChanged(); return renderTray(); }
  if (id === 'startbtn') { S.startList = startRels(); return ask('start'); }
  if (b && b.classList.contains('ldbtn')) { const row = b.closest('.lrow[data-rel]'); if (row) openSong(row.dataset.rel); return; }  // Andy 23:41: a click only selects; Load or Enter opens
});
async function removeSongs(only) {  // Andy 05:42 Dec 18: "delete it from everywhere" ("both"): the song leaves the library, its tests,
  // its Check record and Scan's answers, and its files (song, stems, rack in Live) go to the Trash. A confirm lists what goes; Undo puts it all back.
  const tk = [...(S.ticked || [])], rels = only ? [only] : tk.length ? tk : S.libRel ? [S.libRel] : S.song ? [S.song] : [];
  if (!rels.length) return status('Pick a song first');
  let pv = null; try { pv = await api('/api/songs/remove/preview', { rels }); } catch (x) { return status(x.message, 6000), false; }
  const songs = pv.songs || []; if (!songs.length) return status('Song already gone', 4000), false;
  const pl = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;
  const line = (x) => { const bits = [x.stems ? pl(x.stems, 'stem') : 'no stems', x.rack ? 'rack in Live' : '', x.tests.length ? 'test ' + x.tests.join(', ') : '', x.set || x.checked ? 'your answers' : ''].filter(Boolean);
    return `• ${qName(x.rel)}\n    ${bits.join(' · ')}`; };
  const list = songs.slice(0, 6).map(line).join('\n') + (songs.length > 6 ? `\n…and ${songs.length - 6} more` : '');
  const one = songs.length === 1;
  if (!(await askBox(`Delete ${one ? 'this song' : songs.length + ' songs'} from everywhere?`, 'Delete', 'Enter', `${esc(list)}\n\n${one ? 'Its' : 'Their'} files go to the Trash. ${one ? 'It leaves' : 'They leave'} the library, tests and Scan's answers. You can undo it in History.`))) return false;
  try { const r = await api('/api/songs/remove', { rels: songs.map((x) => x.rel) });
    if (S.song && rels.includes(S.song)) S.song = null; S.ticked = new Set(); listChanged();
    status(`${pl(r.songs, 'song')} moved to the Trash`, 6000); undoListRefresh();
    if (typeof testsLoad === 'function') testsLoad(true);
    await openFolder(S.folder); return true; } catch (x) { status(x.message, 6000); return false; } }  // true: deleted (Learn opens the next song)
function exportRels() { // only the songs the Export tab lists, in the open folder (a bare export renamed every done song on the drive;
  // 2026-12-14: it also counted every scanned song, so Export (895) sat over a tab listing 4). Rule: status.js toExport.
  const pre = (S.folder || '').replace(/\/?$/, '/'); return S.tray.filter((x) => (!S.folder || x.rel.startsWith(pre)) && songStatus(x.rel).toExport).map((x) => x.rel); }
const FEELS = { straight: 'Straight', swung: 'Shuffle', slow128: 'Triplet', in3: 'Triplet', nobeat: 'No beat' };  // Live tempo: its own switch (Tempo + feel menu, Learn key 4)  // Andy 02:13 Dec 15: In 3 + Slow 12/8 = Triplet
const START_TYPES = { full: 'Band from the start', drums: 'Drum intro', band: 'Band intro', quiet: 'Quiet intro', nodrums: 'No drums' };
// ADR 0084: more starts and feels, pickable as labels now (finders follow one at a time after an offline test)
const START_MORE = { leadin: 'Pickup', countin: 'Count-in', acappella: 'A cappella intro', fadein: 'Fade-in / live crowd', djintro: 'DJ intro', build: 'Build and drop', spoken: 'Spoken / skit intro', freetime: 'Free-time intro' };
const FEEL_MORE = { mpc: 'Loose swing (MPC)', breakbeat: 'Breakbeat', halftime: 'Half-time', twostep: '2-step', dtbreaks: 'Double-time breaks', four: 'Four on the floor', onedrop: 'One-drop', latin: 'Latin / clave', tempochange: 'Tempo change' };
Object.assign(START_TYPES, START_MORE); Object.assign(FEELS, FEEL_MORE);
const moreHead = '<div class="ctxh" style="border-top:1px solid var(--line-row);margin-top:4px;padding-top:6px">More (a label for now; Scan learns from it)</div>';
async function pickFeel(b) { const x = trayOf(S.song), cur = x && x.feel, m = $('#ctx');
  m.innerHTML = '<div class="ctxh">What\'s the feel?</div>' + Object.entries(FEELS).map(([k, l]) => (k === Object.keys(FEEL_MORE)[0] ? moreHead : '') + `<button data-fe="${k}">${k === cur ? ic('check', 12) + ' ' : ''}${esc(k === 'nobeat' ? 'No beat: start everything at the first sound' : l)}</button>`).join('');
  const r = b.getBoundingClientRect(); m.style.left = r.left + 'px'; m.style.top = r.bottom + 4 + 'px'; m.style.display = 'block';
  m.onclick = async (e) => { const t = e.target.closest('[data-fe]'); if (!t) return; m.style.display = 'none'; m.onclick = null;
    try { const r = await api('/api/song/feel', { rel: S.song, feel: t.dataset.fe }); b.textContent = FEELS[t.dataset.fe]; if (x) x.feel = t.dataset.fe; toast(t.dataset.fe === 'nobeat' ? `No beat: clips start at the first sound (${r.song && r.song.first_sound != null ? r.song.first_sound.toFixed(2) + ' s' : ''}). Set.` : r.recount ? `Feel: ${FEELS[t.dataset.fe]}. Grid re-counted that way.` : `Feel: ${FEELS[t.dataset.fe]}.`); if (t.dataset.fe === 'nobeat') { refreshTray(); refreshQs(); } listChanged(); if (r.recount) openSong(S.song); } catch (y) { toast(y.message); } }; }
const INTRO_KINDS = { musical: 'Musical', loose: 'Loose (no beat)', odd: 'Odd timing', pickup: 'Just a pickup', none: 'No intro' };
function introKindBtn() { if (!S.info || !S.info.mark) return ''; const m = S.info.mark, k = m.intro_kind;
  return `<span class="mut" style="margin:0 2px">·</span><button class="tb q" id="introkbtn" title="What kind of intro this song has (Scan learns Intros from it)">${k ? 'Intro: ' + INTRO_KINDS[k] : 'Intro?'}</button>`; }
async function pickIntroKind(b) { if (isLocked()) return toast(VER_MSG, 3000, VER_TIP); const mk = S.info.mark || (S.info.mark = {}), cur = mk.intro_kind, m = $('#ctx'), rel = S.song;
  m.innerHTML = '<div class="ctxh">What kind of intro?</div>' + Object.entries(INTRO_KINDS).map(([k, l]) => `<button data-ik="${k}">${k === cur ? ic('check', 12) + ' ' : ''}${esc(l)}</button>`).join('');  // Andy 22:17 Dec 17: no note box
  const r = b.getBoundingClientRect(); m.style.left = r.left + 'px'; m.style.top = r.bottom + 4 + 'px'; m.style.display = 'block';
  m.onclick = async (e) => { const t = e.target.closest('[data-ik]'); if (!t) return; m.style.display = 'none'; m.onclick = null;
    const body = { rel, kind: t.dataset.ik };
    try { await api('/api/song/intro', body); mk.intro_kind = body.kind;
      if (S.song === rel) b.outerHTML = introKindBtn().replace(/^<span[^>]*>·<\/span>/, '');
      toast(`Intro: ${INTRO_KINDS[body.kind]}`); } catch (y) { toast(y.message); } }; }
async function pickType(b) { const x = trayOf(S.song), cur = x && x.opening, m = $('#ctx');
  m.innerHTML = '<div class="ctxh">How does it start?</div>' + Object.entries(START_TYPES).map(([k, l]) => (k === Object.keys(START_MORE)[0] ? moreHead : '') + `<button data-ty="${k}">${k === cur ? ic('check', 12) + ' ' : ''}${esc(l)}</button>`).join('');
  const r = b.getBoundingClientRect(); m.style.left = r.left + 'px'; m.style.top = r.bottom + 4 + 'px'; m.style.display = 'block';
  m.onclick = async (e) => { const t = e.target.closest('[data-ty]'); if (!t) return; m.style.display = 'none'; m.onclick = null;
    try { await api('/api/song/type', { rel: S.song, type: t.dataset.ty }); b.textContent = START_TYPES[t.dataset.ty]; if (x) x.opening = t.dataset.ty; toast(`Start type: ${START_TYPES[t.dataset.ty]}. Scan learns that kind from its markers.`); refreshQs().then(() => { S.learnKey = null; learnTray(); }); } catch (y) { toast(y.message); } }; }
const TOPIC_WHAT = { drop: 'where Bar 1 is', section: 'where the next part starts', tempo: 'the tempo', feel: 'the tempo', count: 'the count', meter: 'the count', key: 'the key' };
const KIND_WORDS = { full: 'songs where the band plays from the start', drums: 'songs that start with drums', band: 'songs that start with the band, no drums', quiet: 'songs with a quiet intro', nodrums: 'songs with no drums' };
function lessonWhat(tk) { const tp = String(tk).split(':')[1]; return TOPIC_WHAT[tp] || tp; }
function lessonKind(tk) { const op = String(tk).split(':')[0], y = S.qs && S.qs.types && S.qs.types[tk]; return KIND_WORDS[op] || (y ? String(y.label).split(' · ')[0].toLowerCase() : op + ' songs'); }
function lessonList(T, curTk) { // ADR 0082 item 9: every lesson in the folder, done ones ticked
  const ks = Object.keys(T || {}).filter((k) => !/^regions:/.test(k) && !/:key$/.test(k) && ((T[k].size || 0) + (T[k].answered || 0)) > 0);
  if (ks.length < 2) return ''; const per = 5, done = (y) => !(y.size || 0) && (y.answered || 0) > 0;
  ks.sort((a, b) => (done(T[a]) - done(T[b])) || ((T[b].size || 0) - (T[a].size || 0)));
  const left = ks.filter((k) => !done(T[k])).length, tp = (k) => ({ drop: 'Bar 1', section: 'Next part', intro: 'Intro', pickup: 'Pickup', tempo: 'Tempo', feel: 'Tempo', count: 'Count', meter: 'Count' }[k.split(':')[1]] || k.split(':')[1]);
  const ty = (k) => START_TYPES[k.split(':')[0]] || String(T[k].label).split(' · ')[0].replace(/ songs?$/i, '');
  return `<div class="trlab">${left} more to learn</div>` + ks.map((k) => { const y = T[k], got = Math.max(0, Math.min(per, (y.answered || 0) - ((y.next_at || per) - per)));
    return `<div class="trpick" style="${k === curTk ? 'color:#eee' : 'color:#888'}">${done(y) ? ic('check', 12) : k === curTk ? ic('right', 12) : '&nbsp;&nbsp;'} ${esc(tp(k))} · ${esc(ty(k).toLowerCase())}${done(y) ? '' : ` <span class="mut">${got} of ${per}</span>`}</div>`; }).join(''); }
// Andy 22:16-22:34 Dec 15: ONE top bar. The library bar's pieces join the top bar's right side (notes that apply, search,
// ⋯); the song count + size is the empty search box's hint ("Search 479 songs · 65.2 GB").
function topBarMerge() { const tb = tray.querySelector('#tbar'), tr = $('#tright'); if (!tb || !tr) return;
  const notes = [...tb.children].filter((el) => el.classList.contains('mut') && el.textContent.trim());
  // Andy 20:15 Dec 16: the folder path in the top-left is gone; the search box takes its place, bigger
  const tl = $('#tleft'); if (tl) { if (SEARCH.parentNode !== tl) tl.prepend(SEARCH); tr.replaceChildren(...notes); } else tr.replaceChildren(...notes, SEARCH); tb.classList.add('merged');
  const ls = libSize(), q = SEARCH.querySelector('input'); q.placeholder = ls ? 'Search ' + ls : 'Search…'; SEARCH.title = ls; }
document.addEventListener('click', (e) => { const b = e.target.closest('#tright button'); if (!b) return;
  if (b.id === 'untick') { S.ticked.clear(); listChanged(); renderTray(); } });
function libSize() { const n = typeof slCount === 'function' ? slCount() : null; if (n != null) return `${n.toLocaleString()} song${n === 1 ? '' : 's'}`;  // Downloads / Exports: that tab's songs
  const lib = S.lib || [], b = S.libBytes; if (S.folder == null || !lib.length) return '';
  const size = b == null ? '' : b >= 1e12 ? (b / 1e12).toFixed(2) + ' TB' : b >= 1e9 ? (b / 1e9).toFixed(1) + ' GB' : Math.max(1, Math.round(b / 1e6)) + ' MB';
  return `${lib.length.toLocaleString()} song${lib.length === 1 ? '' : 's'}${size ? ' · ' + size : ''}`; } // Andy 03:44: library header, centre
function idleLine() { const e = $('#libsize'); if (e) e.textContent = libSize(); const q = $('#lsq'), ls = libSize(); if (q) q.placeholder = ls ? 'Search ' + ls : 'Search…'; return ''; } // ADR 0081: the folder status and what to answer next live in the learn tray
// Andy 00:07 Dec 18: the footer says a running job in plain words, "Scanning 3 of 6 · Electric Khalid" (hover: folder, step, file)
function jobLine(j) { const verb = j.kind === 'export' ? 'Exporting' : j.kind === 'group' ? 'Grouping' : j.kind === 'keys' ? 'Checking keys' : j.kind === 'sections' ? 'Cutting loops' : /split|modal|upload/i.test(j.step || '') ? 'Splitting' : 'Scanning';
  const n = j.total ? ` ${Math.min(j.total, (j.done || 0) + 1)} of ${j.total}` : '', song = j.song ? logSong(j.song).title : '';
  return `${verb}${n}${song ? ' · ' + song : ''}`; }
// ---------- the footer (Andy's grill Dec 23, thread "Make the footer easier to read", DESIGN.md §34)
// Left: short notes and the busy sign, both fade. Centre: Scan / Check progress with a thin ✕ (shell.js stripHtml).
// Right, never moving: ⚠ N (songs that failed, opens a small list) and History (undo + what the app did, one list).
// Words: "Scanning 3 of 6 · song", "6 songs scanned", "Can't X · why", "Song · what went wrong".
const logBody = (line) => String(line || '').replace(/^\d{1,2}:\d\d(:\d\d)?\s+/, '').trim();
// a file name as the song: no tempo/key in front, no ending, "Title · Artist"
function logSong(fn) { let n = String(fn || '').trim().split('/').pop().replace(/\.(flac|wav|mp3|aiff?)$/i, '').replace(/ \((ful|drm|ton|vox)\)$/, '');
  n = n.replace(/^\d+(\.\d+)?(_[A-G][#b]?m?)?[\s_]*(-\s+)?/, '').replace(/ - [A-G][#b]?m?$/, '');
  const pr = n.split(' - '); return pr.length > 1 ? { title: pr.slice(1).join(' - '), artist: pr[0] } : { title: n, artist: '' }; }
const REASON = [[/beat grid ahead failed|grid failed/i, 'no beat grid'], [/warp failed/i, 'couldn’t warp'], [/can'?t decode|damaged|bad file/i, 'damaged file'],
  [/split failed/i, 'split failed'], [/scan failed/i, 'scan failed']];
function plainWhy(t) { for (const [re, w] of REASON) if (re.test(t)) return w; return t.replace(/\s*\([^()]*\)\s*$/, '').replace(/\.$/, '').replace(/^./, (c) => c.toLowerCase()); }
// a log line that is a song (or run) that went wrong, else null
function logProblem(line) { const t = logBody(line); if (/^Scan finished/.test(t)) return null;
  let m = t.match(/^skip (.+?): (.*)$/); if (m) return { file: m[1], ...logSong(m[1]), why: plainWhy(m[2]), line };
  m = t.match(/^STOPPED: (.*)$/); if (m) return { title: 'Scan stopped', artist: '', why: plainWhy(m[1]), line };
  m = t.match(/^Watch: scan failed/); if (m) return { title: 'New songs', artist: '', why: 'scan failed', line };
  m = t.match(/^split failed: (.*)$/); if (m) return { title: 'Split', artist: '', why: plainWhy(m[1]).slice(0, 80), line };
  m = t.match(/^(.+?\.(?:flac|wav|mp3|aiff?)): (.*\bfailed\b.*)$/i); if (m) return { file: m[1], ...logSong(m[1]), why: plainWhy(m[2]), line };
  return null; }
// a log line worth one plain line in History (and a fading note when it lands), else ''
function logHeadline(line) { const t = logBody(line); let m;
  if ((m = t.match(/^Scan finished: (\d+) done(?:, (\d+) failed)?/))) { const n = +m[1] + +(m[2] || 0); return `${n} song${n === 1 ? '' : 's'} scanned`; }
  if ((m = t.match(/^Stopped\. (\d+) song/))) return `Scan stopped · ${m[1]} waiting`;
  if (/^WARNING: the Mac is on battery/.test(t)) return 'On battery · plug in the Mac';
  if ((m = t.match(/^Watch: (\d+) new songs? added/))) return `${m[1]} new song${m[1] === '1' ? '' : 's'} added`;
  if ((m = t.match(/^Rescan: (\d+) songs? reset/))) return `${m[1]} song${m[1] === '1' ? '' : 's'} reset for a rescan`;
  if (/^Undid rescan/.test(t)) return 'Rescan undone';
  if ((m = t.match(/^Sorted (\d+) earlier songs: (.*)$/))) return `${m[1]} songs sorted · ${m[2]}`;
  if ((m = t.match(/^Confirmed (\d+) Easy/))) return `${m[1]} Easy song${m[1] === '1' ? '' : 's'} set`;
  if ((m = t.match(/^Sent (\d+) Set-all/))) return `${m[1]} song${m[1] === '1' ? '' : 's'} back in Check`;
  if ((m = t.match(/^([^:]+): (\d+) songs$/))) return `Scan started · ${m[1]}, ${m[2]} songs`;
  return ''; }
// what the old footer said for a line (kept for the tip on History rows)
function plainLog(line) { const p = logProblem(line); if (p) return `${p.title} · ${p.why}`; return logHeadline(line) || logBody(line).replace(/\s*\([^()]*\)\.?$/, '').replace(/\.$/, ''); }
// a log line's time today (or yesterday when it reads later than now)
function logAt(line) { const m = String(line || '').match(/^(\d{1,2}):(\d\d)(?::(\d\d))?/); if (!m) return 0; const d = new Date(); d.setHours(+m[1], +m[2], +(m[3] || 0), 0);
  if (d.getTime() > Date.now() + 60000) d.setDate(d.getDate() - 1); return d.getTime(); }
// problems Andy hasn't cleared yet (Clear remembers the lines, so a restart doesn't bring them back)
const PROB_KEY = 'stemapp.probCleared';
function probCleared() { try { return new Set(JSON.parse(localStorage.getItem(PROB_KEY) || '[]')); } catch (_) { return new Set(); } }
function problems() { const gone = probCleared(), seen = new Set(), out = [];
  for (const l of ((S.job || {}).log || [])) { if (gone.has(l)) continue; const p = logProblem(l); if (!p) continue; const k = p.title + '|' + p.why; if (seen.has(k)) continue; seen.add(k); out.push(p); }
  return out.reverse(); }
function probClear() { const all = [...probCleared(), ...((S.job || {}).log || []).filter((l) => logProblem(l))]; localStorage.setItem(PROB_KEY, JSON.stringify(all.slice(-500))); }
const ICX = '<svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>';
function footTail() { const n = problems().length;
  return (n ? `<button class="tb jprob" id="probbtn" title="${n} problem${n === 1 ? '' : 's'}" aria-label="${n} problem${n === 1 ? '' : 's'}" aria-haspopup="dialog">⚠ ${n}</button>` : '')
    + '<button class="tb" id="undolistbtn" title="What the app did, newest first; undo from here" aria-haspopup="dialog">History</button>'; }
let footSeen = null;  // the newest log line already shown as a note
function renderJob() {
  const j = S.job || {}, log = j.log || [], last = log[log.length - 1] || '';
  // a new finished line ("6 songs scanned") shows once as a note on the left and fades
  if (footSeen !== null && last !== footSeen) { const i = log.lastIndexOf(footSeen), fresh = (i < 0 ? log.slice(-1) : log.slice(i + 1)).map(logHeadline).filter(Boolean);  /* an old list never pours out */ if (fresh.length) status(fresh[fresh.length - 1], 6000); }
  footSeen = last;
  const batt = j.running && j.battery ? '<span class="jwarn" title="The run stops if the battery dies; it picks up again when the app restarts">On battery · plug in the Mac</span>' : '';
  const h = `${batt}<div style="flex:1"></div>${footTail()}`;
  if ($('#jobline').dataset.h !== h) { $('#jobline').dataset.h = h; $('#jobline').innerHTML = h; }
  $('#log').textContent = log.join('\n');
  if ($('#problist')) probListOpen();
  if (typeof stripRender === 'function') stripRender();
}
$('#jobline').addEventListener('click', (e) => {
  const t = e.target.closest('button'); if (!t) return;
  if (t.id === 'probbtn') { undoListClose(); return $('#problist') ? probListClose() : probListOpen(); }
  if (t.id === 'undolistbtn') { probListClose(); return $('#undolist') ? undoListClose() : undoListOpen(); }
});
addEventListener('keydown', (e) => { if (e.key === 'Escape' && $('#log').style.display === 'block' && !$('#undolist') && !$('#problist') && !$('#askbox')) { e.preventDefault(); e.stopImmediatePropagation(); logToggle(false); } }, true);
function logToggle(on) { const l = $('#log'); l.style.display = (on ?? l.style.display !== 'block') ? 'block' : 'none'; l.scrollTop = 1e9; }

// ---------- ⚠ N: songs that went wrong (Andy's cards 20:41-20:55 Dec 23): a small list above the button, song and a plain
// reason; clicking a song opens it; Clear empties the list (the lines stay in History and Full log).
function popBottom(el) { const ft = $('#footbar') || $('#jobline'); el.style.bottom = (ft ? Math.max(8, innerHeight - ft.getBoundingClientRect().top + 4) : 34) + 'px'; }
function probRel(p) { if (!p.file) return ''; const fn = p.file.split('/').pop(); const x = (S.tray || []).find((y) => y.rel.split('/').pop() === fn) || (S.lib || []).find((y) => y.rel.split('/').pop() === fn); return x ? x.rel : ''; }
function probListOpen() { const ps = problems(); if (!ps.length) return probListClose();
  let el = $('#problist'); if (!el) { el = document.createElement('div'); el.id = 'problist'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-label', 'Problems'); document.body.appendChild(el); }
  popBottom(el);
  const h = `<div class="uh">${ps.length} problem${ps.length === 1 ? '' : 's'}</div>` + ps.map((p) => { const rel = probRel(p);
    return `<div class="ur"><span class="uw" ${rel ? `data-prel="${esc(rel)}" title="Open this song"` : ''}>${esc(p.title)}${p.artist ? ` <span class="ua">· ${esc(p.artist)}</span>` : ''}</span><span class="ut" title="${esc(logBody(p.line))}">${esc(p.why)}</span></div>`; }).join('')
    + '<div class="ur uend"><button class="tb" id="probclear" title="Empty this list (the lines stay in History)">Clear</button></div>';
  if (el.dataset.h !== h) { el.dataset.h = h; el.innerHTML = h; } }
function probListClose() { const el = $('#problist'); if (el) el.remove(); }
document.addEventListener('click', (e) => { const el = $('#problist'); if (!el) return;
  if (!e.target.closest('#problist')) { if (!e.target.closest('#probbtn')) probListClose(); return; }
  if (e.target.closest('#probclear')) { probClear(); probListClose(); return renderJob(); }
  const s = e.target.closest('[data-prel]'); if (s) { probListClose(); return openSong(s.dataset.prel); } });
addEventListener('keydown', (e) => { if (e.key === 'Escape' && $('#problist')) { e.preventDefault(); e.stopImmediatePropagation(); probListClose(); } }, true);

// ---------- the one Undo list (Andy's card 17:22 Dec 20, thread "Find what in the app could be unified", DESIGN.md §32)
// Footer > Undo… opens it. Top: the open song (⌘Z still steps back through unsaved edits; Revert; every saved version
// with Go back, its name opens that version locked to listen). Below: everything app-wide that can be taken back
// (deleted songs, rescans, Teach Scan lessons, racks sent to Live, export renames, Scan resets), newest first, kept
// until undone. Nothing here vanishes after a few seconds; every Undo asks first in the dark box (askBox).
const undoWhen = (t) => { const d = new Date(t), now = new Date(); if (isNaN(d)) return '';
  return d.toDateString() === now.toDateString() ? d.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) : d.toLocaleDateString([], { month: 'short', day: 'numeric' }); };
const verAt = (a) => new Date(String(a || '').replace(' ', 'T'));
async function undoListOpen() {
  let el = $('#undolist'); if (!el) { el = document.createElement('div'); el.id = 'undolist'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-label', 'History'); document.body.appendChild(el); }
  const ft = $('#footbar') || $('#jobline'); el.style.bottom = (ft ? Math.max(8, innerHeight - ft.getBoundingClientRect().top + 4) : 34) + 'px';
  el.innerHTML = '<div class="unone">Loading…</div>';
  const rel = S.song, [H, A] = await Promise.all([rel ? api('/api/song/history?rel=' + encodeURIComponent(rel)).catch(() => null) : null, api('/api/undo/list', {}).catch((x) => ({ error: x.message }))]);
  if (!$('#undolist')) return;
  const row = (when, what, btn, cls, attrs) => `<div class="ur ${cls || ''}"><span class="ut">${esc(when)}</span><span class="uw" ${attrs || ''}>${what}</span>${btn || ''}</div>`;
  let h = '';
  if (rel) {
    h += `<div class="uh">${esc(shortName(rel))} · ⌘Z steps back</div>`;
    if (S.dirty || S.tf) h += row('now', 'Not saved yet', '<button class="tb" data-urevert="1" title="Throw away the unsaved changes">Revert</button>', 'chg');
    const rows = (H && H.rows) || [];
    h += rows.length ? rows.slice(0, 12).map((r) => { const now = r.i === H.now, what = `${esc(WHO_WORD[r.by] || r.by || '')}: ${esc((r.what || []).join(', ') || 'changed')}`;
      return row(undoWhen(verAt(r.at)), now ? `${what} <span class="unow">· now</span>` : what, now ? '' : `<button class="tb" data-uver="${r.i}" title="Make this version the song's current one (later ones stay here)">Go back</button>`, '', now ? '' : `data-look="${r.i}" title="Open this version to look and listen (locked)"`); }).join('')
      : '<div class="unone">No saved changes yet.</div>';
    h += '<div class="sep"></div>';
  }
  const items = (A && A.items) || [];
  // Andy 20:46-20:48 Dec 23: Undo… and Log are one History list: what can be taken back and what the app did (scans
  // started and done, songs that went wrong) in plain words, newest first; Full log… shows the computer's own lines
  const done = items.map((x) => ({ at: x.at * 1000, html: row(undoWhen(x.at * 1000), esc(x.what) + (x.undone ? ' <span class="unow">· undone</span>' : ''), x.undone ? '' : `<button class="tb" data-uid="${esc(x.id)}">Undo</button>`, x.undone ? 'done' : '') }));
  const said = [];
  for (const l of ((S.job || {}).log || []).slice(-400)) { const p = logProblem(l), hl = p ? '' : logHeadline(l); if (!p && !hl) continue;
    said.push({ at: logAt(l), html: row(undoWhen(logAt(l)), p ? `<span class="uwarn">${esc(p.title)} · ${esc(p.why)}</span>` : esc(hl), '', '', `title="${esc(logBody(l))}"`) }); }
  const all = done.concat(said.slice(-30)).sort((a, b) => b.at - a.at);
  h += '<div class="uh">Whole app</div>' + (A && A.error ? `<div class="unone">${esc(A.error)}</div>` : '') + (all.length ? all.map((x) => x.html).join('') : '<div class="unone">Nothing here yet</div>')
    + '<div class="ur uend"><button class="tb" id="fulllog" title="Every line the app wrote, with times and the computer’s own words">Full log…</button></div>';
  el.innerHTML = h; el._items = items;
}
function undoListClose() { const el = $('#undolist'); if (el) el.remove(); }
function undoListRefresh() { if ($('#undolist')) undoListOpen(); }
document.addEventListener('click', async (e) => {
  const el = $('#undolist'); if (!el) return;
  if (!e.target.closest('#undolist')) { if (!e.target.closest('#undolistbtn, #askbox')) undoListClose(); return; }
  if (e.target.closest('#fulllog')) { undoListClose(); return logToggle(true); }
  const rv = e.target.closest('[data-urevert]'); if (rv) { undoListClose(); return revertSong(); }
  const lk = e.target.closest('[data-look]'); if (lk) { undoListClose(); return openVersion(+lk.dataset.look); }
  const v = e.target.closest('[data-uver]'); if (v) { const rel = S.song; if (!rel) return;
    if (!(await askBox(`Go back to this version of ${esc(shortName(rel))}?`, 'Go back', 'Enter', 'It becomes the current one. The later versions stay in this list, so you can come back.'))) return;
    try { await api('/api/song/version/use', { rel, i: +v.dataset.uver }); S.dirty = false; await openSong(rel, true, true); refreshTray(); status('Went back', 4000); } catch (x) { status(x.message, 5000); }
    return undoListRefresh(); }
  const u = e.target.closest('[data-uid]'); if (!u) return; const x = (el._items || []).find((y) => y.id === u.dataset.uid); if (!x) return;
  if (!(await askBox(`Undo: ${esc(x.what)}?`, 'Undo', 'Enter', esc(x.how || '')))) return;
  u.disabled = true;
  try { const r = await api('/api/undo/run', { id: x.id }); status(r.said || 'Undone', 5000); listChanged(); await refreshTray(); if (typeof testsLoad === 'function') testsLoad(true); if (typeof loadTuning === 'function' && S.tuning) loadTuning(); if (S.song && !S.dirty) openSong(S.song, true, true); }
  catch (y) { status(y.message, 6000); }
  undoListRefresh();
});
addEventListener('keydown', (e) => { if (e.key === 'Escape' && $('#undolist') && !$('#askbox')) { e.preventDefault(); e.stopImmediatePropagation(); undoListClose(); } }, true);

// One "To answer" list (ADR 0077, Andy 2026-12-12 20:20-20:25, "build it" 22:03): every unsure song (old Hard and
// Check) asks its own question, shown in the list's Question column and in one bar above the waveform. 1/2/3 hear and
// pick, Enter goes to the song's next question; the Enter after the last one confirms and opens the next song. Every
// 5 answers of a song type the app stops with a fix box (what it learned, every song it would change, Fix them /
// Keep old). The list is sorted biggest song type first.
const qPrefix = () => (S.folder ? S.folder.replace(/\/?$/, '/') : '');
async function refreshQs() { try { S.qs = await api('/api/questions?prefix=' + encodeURIComponent(qPrefix()), undefined, true); S.checks = S.folder ? (await api('/api/checksongs?folder=' + encodeURIComponent(S.folder), undefined, true)).check : []; if ((S.lfilter || 'all') === 'easy') S.easyScore = await api('/api/easy-score?prefix=' + encodeURIComponent(qPrefix()), undefined, true); qNotes(); } catch (x) { /* older server */ } }
const qName = (r) => r.split('/').pop().replace(/\.(flac|wav)$/i, '').replace(/ - [A-G][#b]?m?( \(ful\))?$/, '');
const TOPICS_JS = ['meter', 'tempo', 'drop', 'section', 'intro', 'key'];
function openTopics(x) { // same reading as the server's topics_of, minus what he already answered
  const so = x && S.qs && S.qs.open && S.qs.open[x.rel]; if (so) return so.filter((t) => !(x.asked || []).includes(t));  // the server's list knows which markers earned it (Andy 18:14)
  const got = new Set();
  for (let w of (x.pile_why || []).concat(x.flags || [])) { w = w.toLowerCase();
    if (w.includes('12/8') || w.includes('in 4 or in 3')) got.add('meter'); else if (w.startsWith('key')) got.add('key');
    else if (w.includes('tempo') || w.includes('70 or 140') || (w.includes('half') && w.includes('double'))) got.add('tempo');
    else if (w.startsWith('section')) got.add('section'); else if (w.includes('drop') || w.includes('1.1.1') || w.includes('the one') || w.includes('groove') || w.startsWith('count')) got.add('drop'); }
  return TOPICS_JS.filter((t) => got.has(t) && !(x.asked || []).includes(t));
}
function qText(x) { // the Question column: the song's first open question in plain words, "+N" for the rest
  const ts = openTopics(x); if (!ts.length) return pileWhy(x);
  const t = ts[0], d = (S.lib || []).find((y) => y.rel === x.rel) || {}, bpm = +d.bpm || 0;  // ADR 0081: the same words as the song view's strip
  const txt = t === 'meter' ? 'Feel: straight, shuffle, 12/8 or 3?'
    : t === 'tempo' ? (bpm ? `Tempo: ${Math.round(bpm)} or ${Math.round(bpm >= 100 ? bpm / 2 : bpm * 2)}?` : 'Tempo?')
    : t === 'drop' ? 'Bar 1?' : t === 'section' ? 'Next part?' : t === 'intro' ? 'Intro?' : 'Key?';
  return (ts.length > 1 ? `1 of ${ts.length} · ` : '') + txt;
}
function qNotes() { // "your answers kept the current settings": said once, no stop
  const T = (S.qs && S.qs.types) || {}, fresh = !S.qSeen;  // UI audit item 9: notes from before this page load don't toast again
  if (fresh) { try { S.qSeen = JSON.parse(localStorage.getItem('qSeen') || '{}'); } catch (x) { S.qSeen = {}; } }
  for (const [k, y] of Object.entries(T)) if (y.note && S.qSeen[k] !== y.note) { S.qSeen[k] = y.note; if (!fresh) status(y.note, 5000); }
  try { localStorage.setItem('qSeen', JSON.stringify(S.qSeen)); } catch (x) { /* full */ }
}
async function loadQ(rel) { S.qHeard = null;
  S.q = null; S.qNeither = 0; const seq = S.qSeq = (S.qSeq || 0) + 1;
  if (unsure(trayOf(rel))) { try { const q = await api('/api/question?rel=' + encodeURIComponent(rel) + '&prefix=' + encodeURIComponent(qPrefix())); if (S.song === rel && q && q.topic && seq === S.qSeq) S.q = q; } catch (x) {} }
  await qPlaceGuess(); qSlot();
}
function qSlot() { const el = $('#qslot'); if (!el) return; el.innerHTML = qBarHtml(); const st = $('#qstrip'); if (st) { st.classList.toggle('ask', !!(S.q && S.q.rel === S.song && !S.q.answered)); st.classList.toggle('done', !!(S.q && S.q.rel === S.song && S.q.answered)); } }
// ADR 0081: one strip with Confirm. "1 of 2", the question, answers that say what they are; Drop/Section have no
// buttons (the marker is the answer, the other guess a faint flag). Amber while a question waits, grey once answered.
function qPos(q) { const x = trayOf(q.rel), done = ((x && x.asked) || []).filter((t) => t !== q.topic && ['drop', 'section', 'tempo', 'meter', 'key'].includes(t)).length, tot = done + 1 + (q.left || 0);
  return tot > 1 ? `<span class="qof">${done + 1} of ${tot}</span>` : ''; }
async function qPlaceGuess() { // ADR 0081 item 6: a Section question opens with the marker on the app's best guess
  const q = S.q; if (!q || q.answered || q.topic !== 'section' || !S.full || q.rel !== S.song || qMarkT(q) != null || !(q.opts || []).length) return;
  const v = +q.opts[0], d = dropTime(), kb = Math.round((beatAt(v) - beatAt(d)) / barLen()) * barLen(); if (!(kb >= barLen())) return;
  S.edit.section = S.qGuessSec = [kb, v]; draw(); updateHdr(); } // the guess itself isn't a change to save; Confirm keeps it
function qMarkT(q) { if (q.topic === 'drop') return dropTime(); const sec = (S.edit && S.edit.section) || M().section || (S.info && S.info.mark && S.info.mark.section); return secTime(sec); }
const isCheckSong = (rel) => !!(S.checks || []).find((c) => c.rel === rel && c.status === 'todo');  // ADR 0082 item 13
function qBarHtml() {
  const q = S.q;
  if ((!q || q.rel !== S.song) && isCheckSong(S.song)) return `<span class="qask" title="A check song tests the default for its type. Play it with the click, fix what's wrong, then Enter."><b>Check:</b><span class="mut">Bar 1, parts and tempo right? Drag what's wrong, then Set</span></span>`;
  if (!q || q.rel !== S.song) return '';
  const short = q.topic === 'drop' ? 'Bar 1?' : q.topic === 'section' ? 'Next part?' : q.topic === 'intro' ? 'Intro?' : q.topic === 'tempo' ? 'Tempo?' : q.topic === 'meter' ? 'Feel?' : 'Key?';
  const tip = `${q.q}\nKeys 1 2${q.topic === 'drop' || q.topic === 'section' ? ' hear the marker and the other guess' : ' 3 hear, ⌘1 ⌘2 pick'} · Enter: ${q.left ? `next question (${q.left} more)` : 'set and open the next song'}`;
  if (q.answered) return `<span class="qask done"><b>${esc(q.answered.what || short.replace('?', ''))}</b><span>${esc(q.answered.say || q.answered.pick)} ✓</span></span>`;
  const L = 'ABCD', btn = (k, t, label, extra, tip) => `<button class="tb qpick ${S.qHeard === k ? 'on' : ''}" data-k="${k}" data-t="${t}" ${extra || ''} title="${tip}. Click${L.indexOf(k) < 2 ? ' or ' + k : ''} to hear it, ⌘-click or ⌘${L.indexOf(k) + 1} to pick it">${label}</button>`;
  let body = '';
  /* Andy 20:07: keep the strip short, the how-to and "Scan also learns" go on hover */
  const how = q.topic === 'drop' || q.topic === 'section' ? `Drag ${q.topic === 'drop' ? 'Bar 1' : 'the next part start'} if it's wrong, then Set.` : '';
  if (q.topic === 'meter') {
    body = btn('A', q.opts[0], 'Straight', 'data-rate="1"', `Straight 4 at ${q.bpm.toFixed(0)} BPM, bars of 4`)
      + btn('D', q.opts[0], 'Shuffle', 'data-rate="1"', `In 4 at ${q.bpm.toFixed(0)} BPM with a shuffle (same grid, labelled Swung)`)
      + btn('B', q.opts[0], 'Triplet', `data-rate="${1 / 3}"`, `Triplet feel (slow 12/8 or waltz): beat every 3rd click (${q.felt.toFixed(0)} BPM), 4/4 with triplets`);
  } else if (q.topic === 'tempo') {
    const alt = q.alt === 'half' ? q.bpm / 2 : q.bpm * 2, ra = q.alt === 'half' ? 0.5 : 2;
    body = btn('A', q.opts[0], q.bpm.toFixed(0), 'data-rate="1"', `${q.bpm.toFixed(0)} BPM`) + btn('B', q.opts[0], alt.toFixed(0), `data-rate="${ra}"`, `${alt.toFixed(0)} BPM`);
  } else body = (q.keys || []).map((k) => `<button class="tb qkey" data-qkey="${esc(k)}" title="${q.happy ? (/m$/.test(k) ? 'moody (minor)' : 'happy (major)') : esc(k)}">${esc(k)}</button>`).join('');
  // Andy 23:03: "Scan also learns" lives here now (the right panel is gone); a learning run shows its count
  const tk = S.qs && S.qs.tk && S.qs.tk[q.rel], also = !tk || /:key$/.test(tk) ? '' : /:section$/.test(tk) ? 'Next part kept for Scan to learn later' : `Scan also learns: ${lessonWhat(tk)} on ${lessonKind(tk)}`;
  const full = [tip, how, also].filter(Boolean).join('\n');
  return `<span class="qask" title="${esc(full)}">${qPos(q)}<b style="cursor:help">${esc(short)}</b>${body}</span>`;
}
function qPlay(t, rate) {
  clearTimeout(S.qTimer); const was = S.click; S.clickRate = rate || 1; if (rate) S.click = true;
  play('ful', t); const dur = Math.max(1, secAt(beatAt(t) + 16) - t);
  S.qTimer = setTimeout(() => { stop(); S.clickRate = 1; S.clickBar = 0; S.click = was; }, dur * 1000);
}
async function qAnswer(pick, value, q = S.q, say) {
  const r = await api('/api/questions/answer', { rel: q.rel, pick, value, prefix: qPrefix(), topic: q.topic });
  if (r.error) return status(r.error, 5000);
  if (!q.answered && q.topic !== 'key') q.answered_in_type = (q.answered_in_type || 0) + 1; // the dots fill at once
  q.answered = { pick, say: say || qSay(q, pick), what: { drop: 'Bar 1', section: 'Next part', intro: 'Intro', pickup: 'Pickup', tempo: 'Tempo', meter: 'Feel', key: 'Key' }[q.topic] }; q.left = (r.left || []).length; if (S.song === q.rel) { S.qSeq = (S.qSeq || 0) + 1; S.q = q; } // a reload still on its way would show the old question again
  const x = trayOf(q.rel); if (x) x.asked = [...new Set([...(x.asked || []), q.topic])];
  if (r.learning) S.qLearning = r.learning;
  if (q.topic === 'meter' && pick !== 'A' && S.song === q.rel) await openSong(q.rel, true);  // re-gridded at the felt beat, or re-found in 3
  qSlot(); listChanged(); renderTray();
}
function qSay(q, pick) {
  if (q.topic === 'tempo') return (pick === 'B' ? (q.alt === 'half' ? q.bpm / 2 : q.bpm * 2) : q.bpm).toFixed(0) + ' BPM';
  if (q.topic === 'meter') return { A: 'straight 4', B: 'triplet', C: 'triplet', D: 'shuffle' }[pick] || pick;
  return pick; }
async function qEnter() { // Enter: no pick yet = A (the app's guess); then the song's next question, or confirm + next song
  const q = S.q; if (!q) return;
  if (!q.answered && (q.topic === 'drop' || q.topic === 'section')) { // ADR 0081 item 6: whatever is on the song is the answer
    const v = qMarkT(q), i = (q.opts || []).findIndex((t) => Math.abs(+t - v) < 0.05), d = (beatAt(v) - beatAt(+q.opts[0])) / barLen(), nb = Math.round(Math.abs(d));
    const say = Math.abs(d) < 0.25 ? 'kept' : `moved ${Math.abs(d) < 1 ? 'less than a bar' : nb + ' bar' + (nb === 1 ? '' : 's')} ${d > 0 ? 'later' : 'earlier'}`;
    await qAnswer(i >= 0 ? 'ABC'[i] : 'drag', v, q, say); }
  else if (!q.answered && q.topic === 'intro') await qAnswer('A', null, q, 'checked');  // what's on the song is the answer; Confirm scores it
  else if (!q.answered) { const b = document.querySelector('.qpick[data-k="A"]'), k = document.querySelector('.qkey'); if (b) { b._pick = true; b.click(); await new Promise((r) => setTimeout(r, 400)); } else if (k) return toast('Pick the key first.'); }
  if (S.q && S.q.left) { await loadQ(q.rel); return reviewStart(q.rel); }
  $('#nextbtn') && $('#nextbtn').click();
}
// The fix box (ADR 0077 point 5): stops before the next song opens
async function fixWait() {
  for (let i = 0; i < 60; i++) { await refreshQs(); const T = (S.qs && S.qs.types) || {}; if (!Object.values(T).some((y) => y.status === 'learning')) break; if (i === 0) status('Scan is learning…', 3000); await new Promise((r) => setTimeout(r, 1000)); }
  S.qLearning = null; return S.qs && S.qs.fix;
}
// what Fix them would do to one song, in bars (Andy 01:55)
function fixMove(c) { const what = c.topic === 'section' ? 'Next part' : 'Bar 1', u = (v) => (typeof v === 'number' ? v.toFixed(2) + ' s' : v);
  if (c.old == null) return `${what} added`; if (c.bars == null) return `${u(c.old)} → ${u(c.new)}${c.unit ? ' ' + c.unit : ''}`;
  const b = Math.abs(c.bars), n = b < 1 ? 'less than a bar' : `${Math.round(b)} bar${Math.round(b) === 1 ? '' : 's'}`; return `${what} ${n} ${c.bars > 0 ? 'later' : 'earlier'}`; }
// ADR 0081: the learn tray is always open. Folder status on top; then what to answer next, the type being learned and
// what it has noticed so far. At 5 answers of a type it becomes the Fix them box (fixBox). Song names open the song.
// UI audit item 6 (Andy 20:44-20:47): the Tuning tab, every finder's score per kind of song, with Ask 5 more / Reset learnings
const TUNE_ROWS = [['drop', 'Bar 1'], ['parts', 'Parts (starts and names)'], ['section', 'Next part after Bar 1'], ['intro', 'Intro'], ['fills', 'Fills']];  // no Pickup row (Andy 2026-12-15)
const kindName = (k) => { const [o, f] = k.split('|'); return `${START_TYPES[o] || (o === 'other' ? 'Other start' : o)} · ${FEELS[f] || f}`; };
async function loadTuning() { try { S.tuning = await api('/api/tuning/overview?prefix=' + encodeURIComponent(qPrefix())); } catch (x) { S.tuning = { error: x.message }; } S.learnKey = null; learnTray(); }
function tuneState(right, of, quiet, need, last) { return quiet ? ['Quiet', 'q'] : of >= last ? ['Asking', 'a'] : ['Learning', 'l']; }
// one finder's rows (with its kinds of song when open); Process shows them on the Train step they belong to (Andy 2026-12-15)
function tuneRowsHtml(mks) { const T = S.tuning; if (!T || !T.rows) return ''; let h = '';
  const bar = (r, o) => `<span class="tubar" title="${r} right of the last ${o} answers"><i style="width:${o ? Math.round(100 * r / o) : 0}%;background:${o >= T.last && r >= T.need ? '#e0e0e0' : o >= T.last ? '#ffa529' : '#8fb4d8'}"></i></span>`;
  for (const [mk, lab] of TUNE_ROWS.filter((t) => mks.includes(t[0]))) { const rows = T.rows.filter((r) => r.marker === mk && (r.songs || r.of)), r = rows.reduce((a, x) => a + x.right, 0), o = rows.reduce((a, x) => a + x.of, 0);
    const nq = rows.filter((x) => x.quiet).length, st = !rows.length ? ['No songs yet', 'l'] : nq === rows.length ? ['Quiet', 'q'] : rows.some((x) => x.of >= T.last && !x.quiet) ? ['Asking', 'a'] : ['Learning', 'l'], open = (S.tuneOpen || {})[mk];
    h += `<div class="turow" data-tmk="${mk}"><span class="tuarr">${rows.length ? ic(open ? 'down' : 'right', 12) : ''}</span><span class="tulab">${lab}</span>${bar(r, o)}<span class="tust ${st[1]}">${st[0]}${rows.length > 1 && nq && nq < rows.length ? ` ${nq}/${rows.length}` : ''}</span></div>`;
    if (open) h += rows.map((x) => { const s2 = tuneState(x.right, x.of, x.quiet, T.need, T.last);
      return `<div class="tukind"><div class="tukl"><span title="${x.songs} song${x.songs === 1 ? '' : 's'} of this kind here">${esc(x.label || kindName(x.kind))} <span class="mut">${x.songs}</span></span>${bar(x.right, x.of)}<span class="tust ${s2[1]}">${s2[0]} ${x.of ? x.right + '/' + x.of : ''}</span></div>`
        + `<div class="tukb">${mk !== 'fills' ? `<button class="tb" data-tuask="${esc(x.kind)}|${mk}" ${x.songs ? '' : 'disabled'} title="Puts 5 songs of this kind at the top of Check, asking about the ${esc(lab)}">Ask 5 more${x.forced ? ` · ${x.forced} waiting` : ''}</button>` : ''}`
        + `<button class="tb" data-tureset="${esc(x.kind)}|${mk}" ${x.of ? '' : 'disabled'} title="This kind's ${esc(lab)} goes back to Scan's default and its score clears, so it asks again. Set songs never change. You can undo it.">Reset learnings</button></div></div>`; }).join(''); }
  return h; }
function tuningHtml() {
  const T = S.tuning; if (!T) { loadTuning(); return '<div class="trsub">Loading…</div>'; } if (T.error) return `<div class="trsub">Couldn't load the scores: ${esc(T.error)}</div>`;
  const bar = (r, o) => `<span class="tubar" title="${r} right of the last ${o} answers"><i style="width:${o ? Math.round(100 * r / o) : 0}%;background:${o >= T.last && r >= T.need ? '#e0e0e0' : o >= T.last ? '#ffa529' : '#8fb4d8'}"></i></span>`;
  let h = boardHtml(T.board) + `<div class="trsub" style="margin-bottom:6px">How often Scan was right on your last ${T.last} songs of each kind. At ${T.need} of ${T.last} it goes Quiet (spot checks only).</div>`;
  h += tuneRowsHtml(TUNE_ROWS.map((t) => t[0]));
  h += `<div class="trsub" style="margin-top:8px">Tempo/feel, loops and key have no score yet; they ask when unsure.</div>`;
  return h;
}
// ADR 0089 (Andy 2026-12-14 08:40-09:07): one learner. Every 5 confirmed songs it tries what it can learn and checks
// each change on the scoreboard: Helping goes in by itself (unconfirmed songs redone, tagged relearned), Neutral and
// Making it worse are only shown. Each lesson lists the songs it changed and can be undone.
const BOARD_ORDER = ['one', 'next', 'intro', 'tempo', 'parts', 'fills'];  // no Pickup / loop1-loop2 rows (Andy 2026-12-15)
function boardHtml(B) {
  if (!B) return '';
  const run = B.running;
  if (run && !S.boardPoll) S.boardPoll = setTimeout(() => { S.boardPoll = null; loadTuning(); }, 5000);
  const when = B.at ? `last checked ${esc(B.at.slice(5, 16))} on ${B.songs} songs` : 'not checked yet';
  let h = `<div class="trhead" style="display:flex;align-items:center;gap:8px;margin-bottom:4px"><b>Scoreboard</b><span class="trsub">${run ? `Checking… ${run.n ? run.i + ' of ' + run.n + ' songs' : ''}` : when}</span>`
    + `<button class="tb" id="bdcheck" style="margin-left:auto" ${run ? 'disabled' : ''} title="Runs Scan again on all your answers (nothing on your songs changes). Takes a while.">${run ? 'Checking…' : 'Check now'}</button></div>`;
  h += `<div class="trsub" style="margin-bottom:6px">Right = same beat as yours, on songs where you set it.</div>`;
  for (const mk of BOARD_ORDER) { const x = (B.markers || {})[mk]; if (!x) continue;
    const open = (S.boardOpen || {})[mk], wrong = x.wrong || [];
    const nums = x.of ? `${x.right}/${x.of} right · ${x.bar} within a bar${x.extra ? ` · ${x.extra} added you don't have` : ''}` : 'no answers yet';
    h += `<div class="turow" data-bdmk="${mk}"><span class="tuarr">${wrong.length ? ic(open ? 'down' : 'right', 12) : ''}</span><span class="tulab">${esc(x.name)}</span>`
      + `<span class="tubar" title="${esc(nums)}"><i style="width:${x.of ? Math.round(100 * x.right / x.of) : 0}%;background:#e0e0e0"></i></span><span class="tust l">${x.of ? x.right + '/' + x.of : '–'}</span></div>`
      + (x.of ? `<div class="trsub" style="margin:-4px 0 4px 18px">${x.bar} within a bar${x.extra ? ` · ${x.extra} added where you have none` : ''}${x.best && x.best !== 'today' && x.best_right > x.right ? ` · Scan's ${esc(x.best)} way gets ${x.best_right}` : ''}</div>` : '');
    if (open) h += `<div class="tukind"><div class="trsub">Wrong or added (click to open):</div>` + wrong.map((r) => `<div class="bdsong" data-bdrel="${esc(r)}" style="cursor:pointer;padding:1px 0">${esc(r.split('/').pop().replace(/\.(flac|wav)$/i, ''))}</div>`).join('') + '</div>';
  }
  return h + '<div style="height:10px"></div>';
}
async function boardClick(e) {
  const c = e.target.closest('#bdcheck'); if (c) { try { const x = await api('/api/scoreboard/check', {}); status(x.started ? 'Scoring Scan…' : `Not started: ${x.why}`, 5000); } catch (y) { status(y.message); } setTimeout(loadTuning, 1500); return true; }
  const r = e.target.closest('[data-bdmk]'); if (r) { S.boardOpen = Object.assign({}, S.boardOpen, { [r.dataset.bdmk]: !(S.boardOpen || {})[r.dataset.bdmk] }); S.learnKey = null; learnTray(); return true; }
  const o = e.target.closest('[data-bdrel]'); if (o) { openSong(o.dataset.bdrel); return true; }
  return false;
}
async function tuneClick(e) {
  if (await boardClick(e)) return;
  const r = e.target.closest('.turow'); if (r) { S.tuneOpen = Object.assign({}, S.tuneOpen, { [r.dataset.tmk]: !(S.tuneOpen || {})[r.dataset.tmk] }); S.learnKey = null; return learnTray(); }
  const a = e.target.closest('[data-tuask]'); if (a) { const [o, f, mk] = a.dataset.tuask.split('|');
    try { const x = await api('/api/tuning/ask', { prefix: qPrefix(), kind: o + '|' + f, marker: mk }); status(x.songs.length ? `${x.songs.length} song${x.songs.length === 1 ? '' : 's'} added to Check` : 'No unset songs of this kind left', 5000); await refreshQs(); listChanged(); renderTray(); loadTuning(); } catch (y) { status(y.message); } return; }
  const z = e.target.closest('[data-tureset]'); if (z) { const [o, f, mk] = z.dataset.tureset.split('|'), lab = (TUNE_ROWS.find((t) => t[0] === mk) || [])[1];
    if (!(await askBox(`Reset what Scan learned about the ${esc(lab)} on <b>${esc(kindName(o + '|' + f))}</b> songs?`, 'Reset', 'Enter', 'Its score and settings go back to default so it asks again. Set songs don\'t change. You can undo it in History.'))) return;
    try { const x = await api('/api/tuning/reset', { prefix: qPrefix(), kind: o + '|' + f, marker: mk });
      status(`${lab[0].toUpperCase() + lab.slice(1)} reset · ${kindName(o + '|' + f)}`, 6000); undoListRefresh();
      loadTuning(); refreshQs(); } catch (y) { status(y.message); } }
}
// Andy 2026-12-13 23:03 (library-unify.md): no right panel. One drop-down over the list: Listen (setup questions / progress),
// Tuning, the lesson list, or a Fix similar box.
const kindOf = (x) => `${(x && x.opening) || 'other'}|${(x && x.feel) || 'straight'}`;
function dropOpen() { return !!(S.fixOpen || S.drop || (A.inTray && A.mode === 'start')); }
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && dropOpen() && !S.fixOpen && !(e.target.matches && e.target.matches('input,textarea'))) { if (A.inTray) A.inTray = false; setDrop(null); } });
function setDrop(v) { S.drop = v; if (!v && A.inTray) { A.inTray = false; } S.learnKey = null; learnTray(); listChanged(); renderTray(); }
function listenHtml(lib, run) {
  if (A.inTray && A.mode === 'start') return '<div id="trask"></div>';
  const st = lib.map((d) => songState(trayOf(d.rel))), n = (k) => st.filter((y) => y === k).length;
  if (run) return `<div class="trnote">${n('ready') + n('easy') + n('answer')} of ${lib.length} songs done${S.job.song ? `<div class="trsub" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(S.job.step || '')} ${esc(qName(S.job.song))}</div>` : ''}</div>`;
  const ns = startRels().length; return `<div class="trsub">${ns} song${ns === 1 ? '' : 's'} waiting${S.ticked && S.ticked.size ? ' (picked)' : ''}. A few setup questions, then it scans them all.</div><div class="trbtns"><button class="tb primary" id="trstart" ${ns ? '' : 'disabled'}>Listen to the folder</button></div>`;
}
function learnTray() {
  const o = $('#fixtray'), col = $('#traycol'); if (!o) return;
  if (col) { col.classList.toggle('open', dropOpen()); const tb = (tray.querySelector('#tbar:not(.merged)') || $('#topbar') || tray); if (dropOpen() && tb) { const r = tb.getBoundingClientRect(); col.style.top = Math.round(r.bottom + 4) + 'px'; col.style.right = Math.max(8, Math.round(innerWidth - r.right + 8)) + 'px'; col.style.maxHeight = Math.max(240, innerHeight - r.bottom - 20) + 'px'; } }
  if (S.fixOpen) return;
  if (A.inTray && A.mode === 'start' && $('#trask')) return;  // the before-run questions are on screen: don't redraw under them
  if (!dropOpen()) { if (o.innerHTML) { o.innerHTML = ''; S.learnKey = null; } return; }
  const lib = S.lib || [], run = S.job && S.job.running, D = A.inTray && A.mode === 'start' ? 'listen' : S.drop;
  const title = { listen: A.inTray && A.mode === 'start' ? 'Scan setup' : 'Listen to the folder', tuning: 'Tuning', lessons: 'Fix similar songs' }[D] || '';
  let h = `<div class="trtop"><span class="trtitle">${title}</span><button class="tb" id="trclose" title="Close (Esc)" aria-label="Close">${ic('x')}</button></div>`;
  if (D === 'tuning') h += '<div class="tuning">' + tuningHtml() + '</div>';
  else if (D === 'listen') h += listenHtml(lib, run);
  else if (D === 'lessons') { const T = (S.qs && S.qs.types) || {}; h += lessonList(T, null) || '<div class="trsub">Scan hasn’t learned yet: move the same marker on 2 songs of a kind.</div>'; }
  h = `<div class="trwrap">${h}</div>`;
  if (h === S.learnKey) return; S.learnKey = h; o.innerHTML = h;
  if (A.inTray && A.mode === 'start' && $('#trask')) renderAsk();
  o.onclick = async (e) => { if (e.target.closest('#trask')) return askClick(e);
    if (e.target.closest('#trclose')) { if (A.inTray) { A.inTray = false; } return setDrop(null); }
    if (e.target.closest('.tuning')) return tuneClick(e);
    const a = e.target.closest('.trsong'); if (a) { e.preventDefault(); if (S.pv) pvStop(); setLibSel(a.dataset.rel); return openSong(a.dataset.rel); }
    if (e.target.closest('#trstart')) { S.startList = startRels(); return ask('start'); }
    if (e.target.closest('#trseefix')) { e.preventDefault(); const k = S.fixHidden; S.fixHidden = null; return fixBox(k); } };
}
function fixClose() { const o = $('#fixtray'); o.onclick = null; S.fixOpen = null; S.learnKey = null; S.fixMap = null; if (S.lfilter === 'fix') S.lfilter = S.lfilterPrev || 'answer'; listChanged(); renderTray(); learnTray(); fitCols(); drawMinis(); if (S.full) draw(); }
function fixBox(tk, then) {
  const y = S.qs.types[tk], x = y.result || {}, unit = (v) => v == null ? '–' : typeof v === 'number' && x.topic !== 'tempo' ? v.toFixed(2) + ' s' : v + (x.topic === 'tempo' ? ' BPM' : '');
  const what = x.topic === 'section' ? 'Next part' : 'Bar 1', timed = x.topic === 'drop' || x.topic === 'section';
  // Andy 01:55: say it musically. Each move in the song's own bars, grouped by how far it goes.
  const mv = fixMove;
  const grp = (c) => !timed || c.bars == null ? 0 : Math.abs(c.bars) <= 1 ? 1 : Math.abs(c.bars) <= 8 ? 2 : 3;
  const GN = ['', 'A small nudge (a bar or less)', 'Moves 2 to 8 bars', 'Moves more than 8 bars'];
  (x.changes || []).forEach((c) => { c.topic = x.topic; });
  // Andy 02:03: see it too: the library lists the songs it would change with a green Fixed mark on each strip, and a click opens one in the waveform
  S.fixMap = Object.fromEntries((x.changes || []).map((c) => [c.rel, c])); if (S.lfilter !== 'fix') { S.lfilterPrev = S.lfilter; S.lfilter = 'fix'; } listChanged();
  const ch = (x.changes || []).slice().sort((a, b) => grp(a) - grp(b) || Math.abs(a.bars || 0) - Math.abs(b.bars || 0));
  const step = ch.length > 10 ? ch.length / 10 : 1, picks = new Set(Array.from({ length: Math.min(10, ch.length) }, (_, i) => Math.floor(i * step)));
  const helps = timed || x.topic === 'fill' || x.topic === 'loop' ? `<div style="margin-top:4px">Matches your ${x.topic === 'fill' || x.topic === 'loop' ? 'regions' : 'answers'}: <b>${x.now}</b> of ${x.n} now → <b>${x.new}</b> of ${x.n}</div>` : '';
  let last = -1; const rows = ch.map((c, i) => { const g = grp(c), hd = g !== last && GN[g] ? `<div class="mut" style="margin:8px 0 2px;font-size:12px;text-transform:uppercase;letter-spacing:.04em">${GN[g]} · ${ch.filter((d) => grp(d) === g).length}</div>` : ''; last = g;
    const tip = typeof c.old === 'number' ? `${unit(c.old)} → ${unit(c.new)}` : '';
    return hd + `<div class="fxrow" style="display:flex;flex-wrap:wrap;gap:2px 6px;align-items:center;padding:3px 0;border-top:1px solid var(--line-row);${picks.has(i) ? '' : 'opacity:.7'}"><a href="#" class="fxopen" data-rel="${esc(c.rel)}" title="Open it in the waveform (green flag = where Fix them puts it)" style="flex:1 0 100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:inherit;text-decoration:none">${esc(qName(c.rel))}</a><span class="mut" style="flex:1" title="${tip}">${esc(mv(c))}</span>${picks.has(i) && typeof c.old === 'number' && x.topic !== 'tempo' ? `<button class="tb fxp" data-rel="${esc(c.rel)}" data-t="${c.old}" title="Hear it where it is now (${unit(c.old)})">${ic('play', 10)} Now</button><button class="tb fxp go" data-rel="${esc(c.rel)}" data-t="${c.new}" title="Hear where it would go (${unit(c.new)})">${ic('play', 10)} Fixed</button>` : picks.has(i) ? `<button class="tb fxp" data-rel="${esc(c.rel)}" title="Hear the song">${ic('play', 10)}</button>` : ''}</div>`; }).join('');
  // Andy 01:57: a tray at the right of the library, only while a fix is ready; it never stops the answering
  const o = $('#fixtray'), dg = o; S.fixOpen = tk; S.drop = null; if ($('#traycol')) $('#traycol').classList.add('open');
  dg.innerHTML = `<div>
    <h3><span>Learned: ${esc(String(y.label || '').replace(/ songs? · /, ' · '))}</span><button class="tb" id="fxhide" title="Hide (it comes back with See what Scan learned)" aria-label="Hide">${ic('x')}</button></h3><div>${esc(String(x.said || '').replace(/^for [^:]+:\s*/i, '').replace(/^./, (c) => c.toUpperCase()))}</div>${helps}
    <div style="margin:10px 0 4px"><b>${ch.length}</b> song${ch.length === 1 ? '' : 's'} would change. Compare a few with Now / Fixed.</div>
    <div style="border:1px solid var(--line-box);border-radius:3px;padding:4px 8px;font-size:12px">${rows || '<span class="mut">No other songs of this type to change.</span>'}</div>
    <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:10px;position:sticky;bottom:-10px;background:#262626;padding:8px 0"><button class="tb" id="fxkeep">Keep old</button><button class="tb go" id="fxuse" title="Only songs you haven't set change; old warps are kept. Set songs never change.">Fix them</button></div></div>`;
  o.onclick = async (e) => {
    const fo = e.target.closest('.fxopen'); if (fo) { e.preventDefault(); if (S.pv) pvStop(); setLibSel(fo.dataset.rel); await openSong(fo.dataset.rel);
      const c = S.fixMap && S.fixMap[fo.dataset.rel]; if (c && S.song === c.rel && S.full && typeof c.new === 'number') { const bl = barLen(), a = beatAt(Math.min(c.old ?? c.new, c.new)), z = beatAt(Math.max(c.old ?? c.new, c.new)); S.followPaused = true; zoomTo(a - 2 * bl, z - a + 4 * bl); } // both spots on screen (Follow waits till the next Play)
      return; }
    const p = e.target.closest('.fxp'); if (p) { const at = p.dataset.t != null ? Math.max(0, +p.dataset.t - 2) : null;
      if (S.song === p.dataset.rel && S.full && at != null) { if (S.pv) pvStop(); return play('ful', at); } return at != null ? pvPlay(p.dataset.rel, 'ful', at) : pvPlay(p.dataset.rel, 'ful'); } // the open song plays in the waveform
    if (e.target.closest('#fxhide')) { S.fixHidden = tk; return fixClose(); }
    const use = e.target.closest('#fxuse'), keep = e.target.closest('#fxkeep'); if (!use && !keep) return;
    if (S.pv) pvStop();
    try { const r = await api('/api/questions/' + (use ? 'use' : 'keep'), { prefix: qPrefix(), key: tk }); if (r.error) status(r.error, 5000); else if (use) status(`Fixing ${r.n} songs…`, 4000); } catch (x) { status(x.message || String(x), 5000); }
    fixClose(); await refreshTray(); if (then) then();
  };
  renderTray(); fitCols(); drawMinis(); if (S.full) draw();
}
document.addEventListener('click', async (e) => {
  const t = e.target;
  if (!S.q) return;
  const kq = t.closest('.qkey'); if (kq) { const q0 = S.q; await api('/api/song/key', { rel: S.song, key: kq.dataset.qkey }); await qAnswer(kq.dataset.qkey, kq.dataset.qkey, q0); return openSong(S.song, true); }
  const pk = t.closest('.qpick'); if (!pk) return;
  if (!e.metaKey && !e.ctrlKey && !pk._pick) { S.qHeard = pk.dataset.k; qSlot(); // Andy 23:01: a tap only plays it; Cmd picks
    if (S.q.topic === 'drop' || S.q.topic === 'section') return reviewPlay(+pk.dataset.t); S.clickBar = +(pk.dataset.bar || 4); return qPlay(+pk.dataset.t, +(pk.dataset.rate || 1)); }
  pk._pick = false; stop(); clearTimeout(S.qTimer); const k = pk.dataset.k, v = +pk.dataset.t, q0 = S.q;
  if (q0.topic === 'drop') { if (k !== 'A' || Math.abs(v - dropTime()) > 0.02) { S.edit.drop = v; S.edit.regrid = true; S.edit.rebuild = true; S.dirty = true; S.cursor = null; await autoGrid(); S.cursor = 0; S.sel = 'drop'; draw(); updateHdr(); } }
  else if (q0.topic === 'section') { const d = dropTime(), kb = Math.round((beatAt(v) - beatAt(d)) / barLen()) * barLen(); if (kb < barLen()) return toast('That spot is less than a bar after Bar 1.');
    S.edit.section = [kb, v]; S.dirty = true; draw(); updateHdr(); await autoGrid(); }
  else if (q0.topic === 'tempo' && k === 'B') { S.edit.half = q0.alt === 'half'; S.edit.regrid = true; S.dirty = true; await saveSong(true, true); }  // re-grid only: answering never confirms
  await qAnswer(k, q0.topic === 'tempo' || q0.topic === 'meter' ? k : v, q0);
  if (q0.topic === 'drop' || q0.topic === 'section') reviewPlay(v);
  else if (pk.dataset.rate && !(q0.topic === 'meter' && k !== 'A')) { S.clickBar = +(pk.dataset.bar || 4); qPlay(v, +pk.dataset.rate); }
});

// Keypress answering (speed review + ADR 0077): an unsure song opens already playing, with the click, from 1 bar before
// guess A. 1/2/3 hear and pick; Enter goes on.
function reviewChoices() { const x = trayOf(S.song); return unsure(x) ? ((x.choices || []).length ? x.choices : [dropTime()]) : []; }
function reviewPlay(t) { stop(); clearTimeout(S.qTimer); if (!S.click) { S.click = true; S.clickAuto = true; showClick(); } play('ful', Math.max(0, secAt(beatAt(t) - 4))); }
function reviewStart(rel, park) {
  if (S.song !== rel || !S.full || S.playing || (S.fixMap && S.fixMap[rel])) return; // opened from the fix tray: stay on its two spots, ▶ Now / ▶ Fixed play them
  /* Andy 20:19: opening a song never starts it; park the play-from line a bar before the spot to check, Space plays it */
  const go = (t) => { if (!park) return reviewPlay(t); S.sel = 'cursor'; S.cursor = Math.max(beatAt(0), beatAt(t) - 4); draw(); updateHdr(); };
  if (S.q && !S.q.answered && S.q.opts && (S.q.topic === 'drop' || S.q.topic === 'section')) return go(qMarkT(S.q));
  const c = reviewChoices(); if (c.length && !S.q) go(dropTime());
}
addEventListener('keydown', (e) => {
  if (!(e.metaKey || e.ctrlKey) || !S.q || S.q.rel !== S.song || S.q.answered || !['1', '2', '3'].includes(e.key) || e.target.matches('input,select,textarea')) return;
  const b = document.querySelector(`#qslot .qpick[data-k="${'ABC'[+e.key - 1]}"]`); if (!b) return;
  e.preventDefault(); e.stopImmediatePropagation(); b._pick = true; b.click();
}, true);
addEventListener('keydown', async (e) => {
  if (!S.info || S.leave || S.pv || document.querySelector('#track .waveask') /* a question on the waveform answers its own Enter / Esc */ ||  /* audit Dec 15: with the leave box up, Enter also pressed Next here (confirm + open a different song) */ e.metaKey || e.ctrlKey || e.altKey || e.target.matches('input,select,textarea') || $('#overlay').style.display === 'flex') return;
  const k = e.key;
  if (S.q && S.q.rel === S.song) {
    if (k === 'Enter') { e.preventDefault(); return qEnter(); }
    const i = 'ab'.indexOf(k.toLowerCase()); if (i < 0 || k.length !== 1 || S.q.answered) return;  // Andy 2026-12-14: A / B hear the guesses (Neither = click); 1-8 set parts
    e.preventDefault(); e.stopImmediatePropagation();
    if (S.q.topic === 'key') { const b = document.querySelectorAll('.qkey')[i]; if (b) b.click(); return; }
    if (S.q.topic === 'drop' || S.q.topic === 'section') { const t = i === 0 ? qMarkT(S.q) : (qFlags()[i - 1] || [])[1]; if (t != null) reviewPlay(t); return; }
    const b = document.querySelector(`.qpick[data-k="${'ABC'[i]}"]`);
    if (b) b.click(); return;
  }
  const c = reviewChoices();
  if (k === 'Enter' && $('#nextbtn')) { e.preventDefault(); $('#nextbtn').click(); return; }
  const ci = k.length === 1 ? 'ab'.indexOf(k.toLowerCase()) : -1;
  if (ci >= 0 && c.length) {
    e.preventDefault(); e.stopImmediatePropagation(); const t = c[ci]; if (t == null) return toast(`There's no guess ${'AB'[ci]} on this song.`);
    if (Math.abs(t - dropTime()) > 0.02) { S.edit.drop = t; S.edit.regrid = true; S.edit.rebuild = true; S.dirty = true; S.cursor = null; await autoGrid(); S.cursor = 0; S.sel = 'drop'; draw(); updateHdr(); }
    reviewPlay(t); toast(`Bar 1 on guess ${'AB'[ci]}`, 2500, 'Enter sets it and opens the next song.');
  }
}, true);
let wasRunning = false, trayBusy = false;
let qsAt = 0, jobSig = '';
async function refreshTray(poll) {
  if (trayBusy) return; trayBusy = true; // a slow answer never stacks up more requests behind it
  try {
    // Dec 15 cleanup: the 2-second poll asks for the list only when it changed (it was 3,001 rows, 2 MB, every 2 s),
    // and the questions every 2 s only while a scan runs (else every 15 s). Calls after an action fetch everything.
    const r = await api('/api/tray' + (poll && S.trayV != null && S.tray ? '?v=' + S.trayV : ''), undefined, poll);  // the 2-second check stays quiet (no busy sign)
    const js = JSON.stringify(r.job), wk0 = JSON.stringify(r.watch);
    if (poll && r.same && !r.job.running && !wasRunning && js === jobSig && wk0 === S.watchKey && Date.now() - qsAt < 15000) return;
    jobSig = js; if (!poll || r.job.running || !r.same || Date.now() - qsAt >= 15000) { await refreshQs(); qsAt = Date.now(); }
    if (!r.same) { S.tray = r.tray; S.trayV = r.v; } S.job = r.job;
    let restale = false; for (const x of S.tray) { const R = rowInfo[x.rel]; if (!R) continue; const sg = JSON.stringify([x.st, x.pile, x.choices, x.sec_choices, x.auto, x.reviewed, x.asked, x.saved_off, x.steps]); if (R._sig && R._sig !== sg) { R.stale = true; restale = true; } R._sig = sg; } /* Andy 02:14: strips follow Fix them / batches / re-checks */ const wk = JSON.stringify(r.watch); if (wk !== S.watchKey) { S.watchKey = wk; S.watch = r.watch; renderTree(); } renderTray(); if (restale) scanRows(); /* the list may not rebuild, so fetch the changed strips here */
    if (wasRunning && !r.job.running) { openFolder(S.folder); if (S.song && !S.dirty) openSong(S.song, true); }
    // Andy 2026-12-12: a song is ready to open as soon as it finishes, without waiting for the whole batch
    else if (r.job.running) { const fin = new Set(S.tray.filter((x) => x.st === 'done' || x.st === 'failed').map((x) => x.rel)), prev = S.finSeen;
      if (prev) { const fresh = [...fin].filter((rel) => !prev.has(rel) && (trayOf(rel) || {}).st === 'done'); if ([...fin].some((rel) => !prev.has(rel))) reloadLib(); if (fresh.length) {  /* audit Dec 15: a failed song isn't "ready to check" */
        if (S.song && fresh.includes(S.song) && !S.dirty) openSong(S.song, true);
        status(fresh.length === 1 ? `Ready to check · ${logSong(fresh[0]).title}` : `${fresh.length} songs ready to check`, 4000); } }
      S.finSeen = fin; }
    wasRunning = r.job.running; if (!r.job.running) S.finSeen = null;
  } catch (x) { /* server restarting */ } finally { trayBusy = false; }
}
whenReady(() => setInterval(() => refreshTray(true), 2000));


// a column sort is only a view (Andy 04:36): this puts the step's own order back
document.addEventListener('click', (e) => { if (!e.target.closest('#lorderback')) return; S.lsort = null; listChanged(); renderTray(); });
