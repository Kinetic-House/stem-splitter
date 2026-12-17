'use strict';
// ---------- prep tray ----------
const tray = $('#tray');
const COG = document.getElementById('cog');
// ADR 0080: library search. One box, built once so typing survives the list's redraws; not saved across reloads.
const fold = (t) => String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const SEARCH = (() => { const w = document.createElement('span'); w.id = 'lsearch';
  w.innerHTML = `<svg aria-hidden="true" width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="6.5" cy="6.5" r="4.8"/><path d="M10.2 10.2L15 15"/></svg><input id="lsq" type="search" placeholder="Search…" aria-label="Search this folder (⌘F)" title="Artist, title, key or tag in this folder (⌘F). Esc clears." autocomplete="off" spellcheck="false"><button id="lsx" aria-label="Clear search" title="Clear (Esc)">✕</button>`;
  const q = w.querySelector('input'), x = w.querySelector('button');
  const upd = () => { S.lq = q.value; x.style.visibility = q.value ? 'visible' : 'hidden'; renderTray(); };
  q.addEventListener('input', upd); x.addEventListener('click', () => { q.value = ''; upd(); q.focus(); });
  q.addEventListener('keydown', (e) => { e.stopPropagation();
    if (e.key === 'Escape') { e.preventDefault(); if (q.value) { q.value = ''; upd(); } else q.blur(); }
    else if (e.key === 'ArrowDown') { e.preventDefault(); const r = listRels()[0]; q.blur(); if (r) { setPanel($('#lib')); setLibSel(r); } }
    else if (e.key === 'Enter') e.preventDefault(); });
  x.style.visibility = 'hidden'; return w; })();
addEventListener('keydown', (e) => { if ((e.metaKey || e.ctrlKey) && !e.altKey && !e.shiftKey && (e.key === 'f' || e.key === 'F')) { const q = SEARCH.querySelector('input'); if (!q.isConnected) return; e.preventDefault(); e.stopImmediatePropagation(); q.focus(); q.select(); } }, true);
function libMatch(d, words) { // every word must match somewhere; a key-shaped word (Am, C#m, Bb) matches the Key exactly or a whole word
  const keys = [d.key].concat(d.keys || []).filter(Boolean).map(fold), x = trayOf(d.rel);
  const hay = fold([d.artist, d.title, (d.tags || []).join(' '), d.chords, d.family, d.drums, d.vocals, d.era, FEELS[x && x.feel], (d.inst || []).join(' '), (d.inst_all || []).join(' ')].filter(Boolean).join(' ')), toks = hay.split(/[^a-z0-9#-]+/);
  return words.every((w) => /^[a-g][#b]?m?$/.test(w) ? keys.includes(w) || toks.includes(w) : hay.includes(w) || keys.includes(w)); }  // Dec 16: chords, drums, instruments, vocals, era and every key a song uses
function libShown() { if (typeof testsOnly === 'function' && testsOnly()) return [];  // Tests: the run's songs are listed in the Tests panel only (Andy 17:19 Dec 16)
  let lib = S.lib || []; const words = fold(S.lq).split(/\s+/).filter(Boolean);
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
  if (!rels.length) return toast('No songs in that folder.');
  const r = await api('/api/tray/add', { rels }); S.tray = r.tray; renderTray(); renderFiles(); toast(`${rels.length} song${rels.length > 1 ? 's' : ''} in the tray`);
}
function trayOf(rel) { return S.trayMap ? S.trayMap[rel] : S.tray.find((x) => x.rel === rel); }
const isDamaged = (x) => DAMAGED(x);
function songState(x) { return statusOf(x, null, false).state; }  // which scan state a song is in (rules: status.js)
const startable = (r) => { const x = trayOf(r); return !x || (['waiting', 'failed'].includes(x.st) || (x.st === 'done' && (S.settings || {}).keepDone === 'Off')) && !isDamaged(x); };
function startRels() { const lib = (S.lib || []).map((d) => d.rel); const t = libShown().map((d) => d.rel).filter((r) => (S.ticked || new Set()).has(r)); /* ticks count only on shown songs (ADR 0080) */ return (t.length ? t : lib).filter(startable); }
// Andy 2026-12-13 23:03 (library-unify.md): each song sits in ONE tab, the pipeline step it waits on
function stageOf(x) { return statusOf(x, null, !!(x && isCheckSong(x.rel))).stage; }  // rules: status.js
// Andy 2026-12-15 03:13-03:42 (thread "Unify training mode and library tabs"): the steps live in the left Process
// panel, not as library tabs. Five steps: Listen, Quick check, Train, Export, Problems. Check types, Fills and Loops
// fold into Train (a confirmed song with fills/loops still to check only has Train's Loops + fills step left).
// Andy 04:42 (thread "Unify training mode and library tabs"): Quick check and Train merge into ONE step, Learn. Every
// song gets the same checklist; lines the app is sure of come pre-ticked. The key stays 'answer' inside the code.
const PSTEP_NAME = { listen: 'Listen', easy: 'Learn', answer: 'Learn', ready: 'Export', problems: 'Problems' };
function stepKeyOf(rel) { return songStatus(rel).step; }  // rules: status.js
const STEP_RANK = { answer: 0, easy: 1, listen: 2, ready: 3, problems: 4 };
function stepColCell(d) { const k = stepKeyOf(d.rel), x = trayOf(d.rel), r = (S.train && S.train.songs && S.train.songs[d.rel]) || {};
  if (k === 'answer') { const first = x && isCheckSong(d.rel), o = typeof learnOpen === 'function' ? learnOpen(d.rel) : 0;
    return `<span class="sc stepc tr ${o ? '' : 'sure'}" title="Learn: ${o ? `${o} line${o === 1 ? '' : 's'} for you to check` : 'the app is sure of every line (Enter confirms)'}${first ? ' · first song of its kind: check it first' : ''}${r.left_open ? ' · left open' : ''}">${first ? '<span class="star">★</span> ' : ''}${r.left_open ? 'Left open' : o ? `Learn · ${o} to check` : 'Learn · sure'}</span>`; }
  if (k === 'ready') return `<span class="sc stepc" title="${x && x.exported ? 'Exported with final names' : 'Finished: waiting to be exported'}">${x && x.exported ? 'Exported' : 'Export'}</span>`;
  return `<span class="sc stepc ${k === 'problems' ? 'bad' : ''}">${PSTEP_NAME[k]}</span>`; }
// Andy 2026-12-15 16:13 (thread "Grill the app's balance and layout"): the row's mini waveform and the Step words go;
// each row has a play button (from The One) and four segments, Listen, Start, Parts, Export, with no words (hover says).
const PV_PLAY_SVG = '<svg width="10" height="10" viewBox="0 0 14 14" aria-hidden="true"><path d="M3 1.5v11l9.5-5.5z" fill="currentColor"/></svg>';
// ---------- the stage icon (Andy 22:08-22:17 Dec 16): one line icon per song, yellow = done, grey = not yet ----------
// grey clock = waiting for the scan · grey bulb = to learn (click: Learn just this song) · yellow lock = set, not
// training · yellow bulb = set and training · yellow arrow = exported. A click flips the yellow lock and bulb.
const STAGE_SVG = {
  wait: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  bulb: '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.6 10.8c.6.5 1 1.2 1 2V16h5.2v-.2c0-.8.4-1.5 1-2A6 6 0 0 0 12 3z"/>',
  out: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M12 3v12M7 8l5-5 5 5"/>',
  bad: '<circle cx="12" cy="12" r="9"/><path d="M12 7v6M12 16.5v.5"/>' };
function stageOf(d) { const k = stepKeyOf(d.rel), x = trayOf(d.rel);
  if (k === 'problems') return ['bad', 'bad', 'A problem: see Problems'];
  if (d.locked) { const left = (d.lanes_left || []).length ? ` · still to learn: ${(d.lanes_left || []).map((i) => ({ 1: 'Drums', 4: 'Chords', 5: 'Vocals' })[i]).join(', ')}` : '';
    if (x && x.exported) return ['out', 'on', 'Exported to Live' + left];
    return d.train ? ['bulb', 'on', 'Set and training the app · click: stop training on it' + left] : ['lock', 'on', 'Set, not training the app · click: send it to training' + left]; }
  if (k === 'listen') return ['wait', 'off', 'Waiting for the scan'];
  return ['bulb', 'off', 'To learn · click: Learn just this song']; }
function stageIcon(d) { const [ic, st, tip] = stageOf(d);
  return `<button class="stg ${st} ${ic}" data-stage="${esc(d.rel)}" title="${esc(tip)}" aria-label="${esc(tip)}"><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${STAGE_SVG[ic]}</svg></button>`; }
async function stageClick(rel) { const d = (S.lib || []).find((y) => y.rel === rel); if (!d) return; const [ic, st] = stageOf(d);
  if (st === 'off' && ic === 'bulb') { S.learnOnly = rel; return openInLearn(rel); }  // Andy 22:17: a grey bulb = Learn just this song
  if (ic === 'lock' || ic === 'bulb' || ic === 'out') { if (!d.locked) return;
    try { const r = await api('/api/song/train', { rel, on: !d.train }); d.train = r.train; renderTray(); if (S.song === rel && typeof showLock === 'function') showLock(); toast(r.train ? 'Training the app with this song' : 'Not training the app with this song', 1800); }
    catch (y) { toast(y.message, 3000); } } }
addEventListener('click', (e) => { const b = e.target.closest && e.target.closest('[data-stage]'); if (!b) return; e.preventDefault(); e.stopPropagation(); stageClick(b.dataset.stage); }, true);
function stepBar(d) { const k = stepKeyOf(d.rel), x = trayOf(d.rel), r = (S.train && S.train.songs && S.train.songs[d.rel]) || {}, dn = r.done || [];
  const sc = document.createElement('span'); sc.innerHTML = stepColCell(d); const words = sc.textContent.replace(/^[★\s]+/, '').trim(), tip = (sc.firstElementChild || {}).title || '';
  const listened = !['listen', 'problems'].includes(k), ready = k === 'ready', exported = !!(x && x.exported);
  const seg = [['Listen', listened], ['Start', ready || !!dn[0]], ['Parts', ready || !!dn[2]], ['Export', exported]];
  const cur = k === 'problems' ? 0 : seg.findIndex(([, ok]) => !ok);
  const cls = (i) => k === 'problems' && i === 0 ? 'bad' : seg[i][1] ? 'ok' : i === cur ? 'cur' : '';
  const all = tip && tip !== words ? `${words} · ${tip}` : words;
  return `<span class="sbar" role="img" aria-label="${esc(all)}" title="${esc(all)}">${seg.map(([n, ok], i) => `<i class="${cls(i)}" title="${n}: ${k === 'problems' && i === 0 ? 'problem' : ok ? 'done' : i === cur ? 'now' : 'not yet'} · ${esc(all)}"></i>`).join('')}</span>`; }
const STEP_NAME = { grid: 'Grid', stems: 'Stems', parts: 'Parts', one: 'Groove', fills: 'Fills', loops: 'Loops', export: 'Export' };
const TOPIC_COL = { tempo: 'grid', meter: 'grid', restart: 'grid', key: 'export', drop: 'one', section: 'parts', intro: 'parts', pickup: 'parts' };
function stepCell2(x, k) {
  const c = (cls, txt, tip, ask) => `<span class="sc ${cls}" title="${esc(tip)}"${ask ? ` data-ask="${ask}" data-rel="${esc(x.rel)}" role="button" tabindex="0"` : ''}>${txt}</span>`, nm = STEP_NAME[k];
  if (!x) return c('', '·', nm + ': not started');
  const st = songState(x), v = x.steps || {}, done = x.st === 'done';
  if (st === 'damaged') return k === 'grid' ? c('bad', '✕', "Damaged: can't decode the audio") : c('', '', '');
  if (st === 'nobeat') return k === 'grid' ? c('bad', '✕', 'No beat: set aside, no questions') : c('', '', '');
  if (st === 'failed') { const f = { grid: 'grid', stems: 'split', one: 'drop' }[k]; return (f && v[f] === 'failed') || (k === 'grid' && !['grid', 'split', 'drop'].some((q) => v[q] === 'failed')) ? c('bad', '✕', nm + ' failed: ' + (shortFlags(x.flags) || '')) : c('', '·', nm); }
  if (x.st === 'running') { const now = { grid: 'grid', stems: 'split', one: 'drop' }; const cur = ['grid', 'split', 'drop', 'clips'].find((q) => v[q] !== 'ok'); return now[k] === cur ? c('run', '●', nm + ': running now') : now[k] && v[now[k]] === 'ok' ? c('ok', '✓', nm + ': done') : c('', '·', nm + ': not yet'); }
  if (!done) return c('', '·', nm + ': not yet');
  const ts = x.reviewed ? [] : openTopics(x), mine = ts.filter((t) => TOPIC_COL[t] === k);
  if (k === 'one' && S.fixMap && S.fixMap[x.rel]) return c('fix', '→', 'Fix similar would: ' + fixMove(S.fixMap[x.rel]));
  if (mine.length) return c('ask', '?', qText(x) + ' · click to learn this kind', mine[0]);
  if (k === 'one' && isCheckSong(x.rel)) return c('ask', '?', 'Check song: Confirm if the Groove, parts and tempo are right · click to learn', 'drop');
  if (k === 'fills') return x.fills_open ? c('ask', '?', 'Fills to check: keep, drag or delete · click to learn', 'fills') : x.reviewed ? c('ok', '✓', 'Fills checked') : c('', '·', 'Fills: after you confirm');
  if (k === 'loops') return x.loops_open ? c('ask', '?', 'Loops to check', 'loops') : x.reviewed ? c('ok', '✓', 'Loops checked') : c('', '·', 'Loops: after you confirm');
  if (k === 'export') return x.exported ? c('ok', '✓', 'Exported with final names') : c('', '·', 'Not exported yet');
  if (k === 'stems') return v.split === 'ok' || done ? c('ok', '✓', 'Stems made') : c('', '·', 'Stems: not yet');
  return c('ok', '✓', nm + ': done' + (x.reviewed ? '' : ' (the app is sure)'));
}
function stepCell(x, k, raw) {
  const c = (cls, txt, tip) => raw ? [cls, txt, tip] : `<span class="sc ${cls}" title="${tip}">${txt}</span>`, name = { grid: 'Grid', split: 'Split', drop: 'Groove', clips: 'Clips', name: 'Name' }[k];
  if (!x) return c('', '·', name + ': not started');
  const v = (x.steps || {})[k];
  if (k === 'drop' && x.st === 'done' && !x.reviewed && openTopics(x).some((t) => t === 'drop' || t === 'section')) return c('chk', 'CHECK', 'Groove or next part: needs your answer'); // only when the question is about it
  if (k === 'name') return x.exported ? c('ok', '✓', 'Exported') : c('', '·', 'Not exported yet');
  if (v === 'ok') return c('ok', '✓', name + ': done');
  if (v === 'failed' || (x.st === 'failed' && !v && k === 'grid')) return c('bad', '✕', name + ': failed');
  if (x.st === 'running' && ['grid', 'split', 'drop', 'clips'].find((s) => (x.steps || {})[s] !== 'ok') === k) return c('run', '●', name + ': running now');  // only the step it's on now
  return c('', '·', name + ': not yet');
}
// Andy 2026-12-12 08:23-08:28: after the batch every song sits in Easy / Check / Hard (replaces ⚑ Unsure); saving moves it on
const pileOf = PILE_OF;
const unsure = (x) => ['hard', 'check'].includes(pileOf(x));
const oneTxt = (t) => String(t || '').replace(/\b[Tt]he (Drop|1\.1\.1|One)\b/g, 'Groove').replace(/(?<![\d.])1\.1\.1(?![\d.])/g, 'Groove').replace(/no clear (Groove|One)\b/g, 'no clear Groove').replace(/\bon Groove\b/g, 'on the Groove').replace(/'s One\b/g, "'s Groove");  // old flags said Drop / 1.1.1 / The One (Andy 04:48 Dec 16: "Groove")
const pileWhy = (x) => oneTxt((x.pile_why && x.pile_why.length ? x.pile_why : x.flags || []).join('; '));
// Andy 04:37 (tapped): each step's own order, the songs most useful to check or learn on top. A column sort is only a view;
// clicking the step again puts this order back, and "next song" after a Confirm follows it.
function stepOrder(k, rows, lib) {
  if (k === 'answer' && typeof trainRows === 'function') { const t = typeof learnAll === 'function' ? learnAll(lib) : trainRows(lib, 'todo'),  /* one list: open, to learn, Confirm all (Andy 09:17 Dec 15) */ ts = new Set(t.map((d) => d.rel)), all = t.concat(rows.filter((d) => !ts.has(d.rel))); return typeof testFirst === 'function' ? testFirst(all) : all; }  // the open test run's songs on top (Andy 16:40 Dec 16)
  if (k === 'listen') { const by = {}, out = []; for (const d of rows) { const f = d.rel.split('/').slice(0, -1).join('/'); (by[f] = by[f] || []).push(d); }  // the kind of song isn't known before listening:
    const fs = Object.values(by); for (let i = 0; out.length < rows.length; i++) for (const a of fs) if (a[i]) out.push(a[i]); return out; }  // take turns across subfolders so every genre gets heard early
  if (k === 'ready') return rows.map((d, i) => [d, i]).sort((a, b) => ((trayOf(a[0].rel) || {}).reviewed_at || 0) - ((trayOf(b[0].rel) || {}).reviewed_at || 0) || a[1] - b[1]).map((p) => p[0]);  // oldest confirmed first
  if (k === 'problems') { const rk = (d) => { const x = trayOf(d.rel); return isDamaged(x) ? 1 : x && x.st === 'failed' ? 0 : 2; }; return rows.map((d, i) => [d, i]).sort((a, b) => rk(a[0]) - rk(b[0]) || a[1] - b[1]).map((p) => p[0]); }  // failed, then damaged, then no beat
  return rows; }
// audit Dec 15 (Andy picked "build all 6"): a big folder used to put every row in the page (60k+ elements at 1,500
// songs: 2 s to open, slow scrolling). Past LIB_VIRT songs only the rows near the scroll position are drawn, with
// spacers above and below; scrolling swaps them. S.rowRels is always the whole list in order.
const LIB_VIRT = 300, LIB_RH = 30, LIB_BUF = 40;  // LIB_RH = .lrow min-height (--row-h in app.css, 30 px, border included; Andy 2026-12-17 "Medium")
// Andy 2026-12-15 16:03: no tint on the step's songs; one "Rest of the folder" line under them instead
function restFirst() { return false; }  // Dec 16: the stage headings replace the "Rest of the folder" line
// Thread "Make the library song list easier to read" (Andy 20:18-22:27 UTC Dec 16): rows sit under foldable headings by
// what needs doing; one Song column ("Title · Artist", artist first when sorted by artist); then BPM, Key (later keys
// "G → Ab"), Chords (family on hover), Feel, Drums, Instruments (families, exact list on hover), Vocals, Era.
// Start and Tags columns are gone; "relearned" is a small ↻ after the name. A column with nothing in it is hidden.
const LIB_GROUPS = [['learn', 'To learn'], ['ready', 'Ready to export'], ['listen', 'Waiting to listen'], ['done', 'Done'], ['problems', 'Problems']];
function libGroupOf(rel) { const k = stepKeyOf(rel), x = trayOf(rel); return k === 'answer' || k === 'easy' ? 'learn' : k === 'ready' ? (x && x.exported ? 'done' : 'ready') : k === 'listen' ? 'listen' : 'problems'; }
function libFolded() { return S.lfold || (S.lfold = new Set(JSON.parse(localStorage.getItem('stemapp.lfold') || '["done","problems"]'))); }
function libHeadHtml(h) { const shut = libFolded().has(h.head);
  return `<div class="lrow lgh ${h.need ? 'need' : ''}" data-head="${h.head}" role="presentation" title="${shut ? 'Show' : 'Hide'} these songs"><span class="car">${shut ? '▸' : '▾'}</span><span class="ghn">${esc(h.label)}</span><span class="ghc">${h.n}</span></div>`; }
const LIB_COLS = ['bpm', 'key', 'chords', 'feel', 'drums', 'inst', 'vocals', 'era'];
function libRowHtml(d, tick) { if (d.head) return libHeadHtml(d); const x = trayOf(d.rel), byArtist = S.lsort && S.lsort[0] === 'artist';
  const a = esc(d.artist || ''), t = esc(d.title || d.name), rl = d.relearned ? ` <span class="relrn" title="Lesson ${d.relearned} redid this song's markers (see 🕘 History)">↻</span>` : '';
  const name = byArtist ? `<b>${a}</b>${t ? `<span class="sart"> · ${t}</span>` : ''}` : `<b>${t}</b>${a ? `<span class="sart"> · ${a}</span>` : ''}`;
  const more = (d.keys || []).filter((k) => k && k !== d.key);
  return `<div class="lrow ${S.song === d.rel ? 'cur' : ''} ${S.libRel === d.rel ? 'lsel' : ''} ${S.pv && S.pv.rel === d.rel ? 'pvrow' : ''} ${tick.has(d.rel) ? 'picked' : ''}" role="option" aria-selected="${S.libRel === d.rel}" data-rel="${esc(d.rel)}" title="${esc(d.name)}"><span class="pkmark" aria-hidden="true"></span><span class="pvc"><button class="pvplay" data-pvplay="${esc(d.rel)}" aria-label="Play ${esc(d.title)} from the Groove" title="Play from the Groove · 1 / 2: previous / next part · Space or Esc stops">${PV_PLAY_SVG}</button></span><span class="lkcell">${stageIcon(d)}</span>`
    + `<span class="c-song">${name}${rl}</span>`
    + `<span class="c-bpm bpm">${d.bpm ? Math.round(+d.bpm) : ''}</span>`
    + `<span class="c-key" title="${more.length ? esc(`Changes key: ${[d.key].concat(more).join(' → ')}`) : ''}">${d.key ? `<span class="key">${esc(d.key)}</span>` : ''}${more.map((k) => ` <span class="kto">→ ${esc(k)}</span>`).join('')}</span>`
    + `<span class="c-chords" title="${esc(d.family || '')}">${esc(d.chords || '')}</span>`
    + `<span class="c-feel mut" title="The feel the grid is set up for">${esc(FEELS[x && x.feel] || '')}</span>`
    + `<span class="c-drums">${esc(d.drums || '')}</span>`
    + `<span class="c-inst" title="${esc((d.inst_all || []).join(', '))}">${esc((d.inst || []).join(' · '))}</span>`
    + `<span class="c-vocals">${esc(d.vocals || '')}</span>`
    + `<span class="c-era">${esc(d.era || '')}</span></div>`; }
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
  Object.assign(cnt, { listen: 0, check: 0, fills: 0, loops: 0 }); cnt.ready = 0; cnt.easy = 0; cnt.answer = 0;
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
  if (S.lsort) { const [k, dir] = S.lsort; const srt = (a, b) => { const sv = (d) => k === 'step' ? STEP_RANK[SK[d.rel]] : k === 'pile' ? pileRank(d) : k === 'feel' ? FEELS[(trayOf(d.rel) || {}).feel] || '~' : k === 'bpm' ? (d.bpm ? +d.bpm : 1e9) : k === 'inst' ? (d.inst || []).join(' ') || '~' : k === 'title' ? fold(d.title || d.name) : k === 'artist' ? fold(d.artist) || '~' : d[k] ?? '~', va = sv(a), vb = sv(b); return (typeof va === 'number' && typeof vb === 'number' ? va - vb : String(va).localeCompare(String(vb))) * dir; }; rows = topR.slice().sort(srt).concat(rest.slice().sort(srt)); }  // a header sort sorts within: the picked step's songs stay on top
  { const by = {}; for (const d of rows) (by[libGroupOf(d.rel)] = by[libGroupOf(d.rel)] || []).push(d);
    const fo = libFolded(), out = [];
    for (const [g, label] of LIB_GROUPS) { const rs = by[g]; if (!rs || !rs.length) continue;
      const rs2 = S.lsort ? rs : g === 'learn' ? stepOrder('answer', rs, lib) : g === 'listen' ? stepOrder('listen', rs, lib) : g === 'ready' ? stepOrder('ready', rs, lib) : g === 'problems' ? stepOrder('problems', rs, lib) : rs;
      out.push({ head: g, label, n: rs.length, need: g === 'learn' }); if (!fo.has(g)) out.push(...rs2); }
    rows = out; }
  const scanned = lib.some((d) => { const x = trayOf(d.rel); return x && ['done', 'failed'].includes(x.st); });
  const nStart = startRels().length, nTicked = lib.filter((d) => tick.has(d.rel)).length;
  /* DESIGN.md §8: real numbered step tabs. A finished step shows a grey ✓ for its number; the count is orange only when those songs need you; empty tabs stay put with a dim 0 */
  const STEPN = { listen: 1, check: 2, easy: 3, answer: 4, fills: 5, loops: 6, ready: 7 }, NEEDS = { easy: 1, answer: 1, fills: 1, loops: 1 };
  const TIP = { all: 'All: every song in this folder', listen: 'Listen: songs waiting to be scanned', check: 'Check types: one song per kind to check first', easy: 'Quick check: songs the app is sure of, then Confirm all', answer: 'Train: unsure songs, step by step', fills: 'Fills: check before cutting', loops: 'Loops: check before cutting', ready: 'Export: finished songs waiting', problems: 'Problems: damaged, failed or no beat' };
  const tab = (k, label, cls = '') => { if (k === 'problems' && !cnt[k] && F !== k) return ''; const n = cnt[k] || 0, num = STEPN[k], done = !n && scanned && (k === 'listen' || (k === 'check' && !!S.checks));  // a tick only once a scan has run here (review 2026-12-14)
    return `<button title="${esc(TIP[k] || '')}${num ? ` (⌘${num})` : ''}" class="ltab ${cls} ${F === k ? 'on' : ''} ${done ? 'done' : ''}" data-f="${k}" aria-pressed="${F === k}">${num ? `<i class="sn">${done ? '✓' : num}</i>` : ''}${label}${done ? '' : `<b class="${!n ? 'z' : NEEDS[k] ? 'need' : ''}">${n}</b>`}</button>`; };
  const sep = '<span class="lsep" aria-hidden="true">›</span>', T = (S.qs && S.qs.types) || {}, nReady = Object.keys(T).filter((k) => T[k].status === 'result').length;
  const key = JSON.stringify([S.fixOpen, S.lq, S.folder, F, S.lorder, S.lsort, S.qs && JSON.stringify([S.qs.busy, S.qs.order, S.easyScore]), JSON.stringify(cnt), scanned, rows.map((d) => d.head ? d.head + d.n : d.rel), rows.map((d) => d.head ? 0 : trayOf(d.rel)), rows.map((d) => d.head ? 0 : [d.locked, d.key, d.keys, d.bpm, d.chords, d.drums, d.inst, d.vocals, d.era, d.relearned, stepColCell(d)]), [...tick], run, S.libLoading]);
  // Audit Dec 15: opening a song used to rebuild every row (1.2 s on a 1,500-song folder); now only its row's look changes
  learnTray(); if (key === S.trayKey) { markCurRow(); return renderJob(); } S.trayKey = key; S.trayCur = S.song;
  const sc = tray.querySelector('.lbody'), top = sc ? sc.scrollTop : 0, oldMini = {};
  tray.querySelectorAll('canvas.mini').forEach((c) => { oldMini[c.dataset.mini] = c; });
  const why = (x) => { if (!x) return ''; if (isDamaged(x)) return '<span class="why bad" title="Can\'t decode the audio: find a fresh copy (Problems tab)">damaged file</span>'; if (x.st === 'failed') return `<span class="why bad">✕ ${esc(shortFlags(x.flags) || 'failed')}</span>`; if (x.pile === 'nobeat' && !x.reviewed) return `<span class="why" title="${esc((x.pile_why || [])[0] || '')}">no beat: set aside</span>`;
    const parts = []; { const fx = S.fixMap && S.fixMap[x.rel]; if (fx) parts.push(`<span class="why" style="color:#7fd17f" title="What Fix them would do">→ ${esc(fixMove(fx))}</span>`); }
    { const pl = pileOf(x); if (pl === 'hard' || pl === 'check') parts.push(`<span class="why"><span class="pdot ${pl}" title="${pl === 'hard' ? 'The app was very unsure' : 'The app was a little unsure'}"></span>${esc(qText(x))}</span>`); } if (x.auto) parts.push(`<span class="why fill" title="Re-fixed after you fixed ${esc(x.auto)}">auto</span>`); return parts.join(' '); };
  const ar = (k) => S.lsort && S.lsort[0] === k ? (S.lsort[1] > 0 ? ' ▲' : ' ▼') : '';
  const hd = (k, l) => `<span class="c-${k}" data-sort="${k}" style="position:relative">${l}${ar(k)}<i class="colgrip" data-col="${k}" title="Drag to resize"></i></span>`;
  const allOn = rows.length && rows.every((d) => tick.has(d.rel));
  // Andy 2026-12-12: one line per song. Columns resize by dragging a header edge (saved); Reason is always as wide as its
  // longest text in this list, and Artist/Title shrink (with …) when space runs short.
  const cw = colW();
  S.reasonW = 0;  // Andy 23:03: no Question column (hover the amber ? instead) /* Andy 02:10: capped (… + hover for longer), so the preview strip stays as wide as when searching */
  const cols = colsFor(cw);
  const lsq = SEARCH.querySelector('input'), lsFocus = document.activeElement === lsq, lsSel = [lsq.selectionStart, lsq.selectionEnd];
  tray.innerHTML = `<div id="tbar" style="display:flex;align-items:center;gap:10px;padding:9px 12px;flex-wrap:nowrap;position:relative">
    <span id="lsslot"></span><span class="mut" style="font-size:12px;white-space:nowrap">${""/* Andy 00:23 Dec 16: no "Learn songs on top (N)" / "No Export songs here" notes; only the put-back-order button */}${O !== 'all' && PSTEP_NAME[O] && S.inStep.size && S.lsort ? `<button class="ltab" id="lorderback" style="padding:0 4px" title="Put back the ${esc(PSTEP_NAME[O])} order (most useful on top)">${esc(PSTEP_NAME[O])} order</button>` : F === 'fix' ? 'Songs Fix similar would change on top' : ''}</span>${S.qs && S.qs.busy && S.qs.busy.running ? `<span class="mut" style="font-size:12px">${esc(S.qs.busy.step || 'Working')}${S.qs.busy.total ? ` (${S.qs.busy.done}/${S.qs.busy.total})` : ''}…</span>` : ''}
    <span id="libsize">${libSize()}</span><div style="flex:1"></div>
    ${nTicked ? `<span class="mut" style="font-size:12px">${nTicked} picked · <button class="ltab" id="untick" style="padding:0 4px" title="Unpick all (Esc)">clear</button></span>` : ''}
    
    <span id="actgrp" style="display:none"><button class="tb" id="startbtn" ${run || !nStart ? 'disabled' : ''} title="${nTicked ? 'Runs the picked songs that are waiting' : 'Runs every waiting song in this folder (subfolders too)'}">Start extracting${nStart ? ' (' + nStart + ')' : ''}</button>
</span></div>
    <div class="lbody" tabindex="0" role="listbox" aria-label="Songs: ↑ ↓ to move, Enter to open" style="flex:1 1 auto;overflow:auto;--cols:${cols};--minw:${colMin(cw)}px">
    <div class="lrow lhead"><span></span><span class="pvh" title="Play from the Groove (1 / 2: previous / next part, Space stops)"></span><span title="Where the song is: waiting for the scan, to learn, set, training, exported"></span><span class="c-song" style="position:relative"><span data-sort="title" class="sh2">Song${ar('title')}</span> · <span data-sort="artist" class="sh2">Artist${ar('artist')}</span><i class="colgrip" data-col="song" title="Drag to resize"></i></span>${hd('bpm', 'BPM')}${hd('key', 'Key')}${hd('chords', 'Chords')}${hd('feel', 'Feel')}${hd('drums', 'Drums')}${hd('inst', 'Instruments')}${hd('vocals', 'Vocals')}${hd('era', 'Era')}</div>
    ${S.libLoading ? '<div class="empty">Loading…</div>' : S.folder == null ? '<div class="empty">Pick a folder on the left. Then scan it in Listen (the headphones icon).</div>' : !rows.length ? (typeof testsOnly === 'function' && testsOnly() ? '<div class="empty">The test\'s songs are listed in the Tests panel on the right.</div>' : S.lq && S.lq.trim() ? `<div class="empty">No songs match "${esc(S.lq.trim())}" in this folder <button class="tb" id="lsclear">Clear</button></div>` : `<div class="empty">${F === 'all' ? 'No songs in this folder.' : F === 'listen' ? (scanned ? 'All songs scanned.' : 'No songs waiting.') : !scanned && cnt.listen ? 'Nothing yet: Start scan on the Listen tab.' : 'No songs waiting on this step.'}</div>`) : libRowsHtml(rows, tick)}</div>`;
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
function colNeed(c, h) { return 26 + PVC_W + STAGE_W + Math.min(200, c.song) + LIB_COLS.filter((k) => !h.includes(k)).reduce((n, k) => n + c[k] + 6, 0) + 6 * 4 + 16; }
function colMin(c) { return colNeed(c, colHidden()); }
// Andy 23:55: the preview strip takes the spare width and shrinks first (to 180 px); then Tags, Steps, BPM, Key hide in that order
const HIDE_ORDER = ['era', 'vocals', 'inst', 'drums', 'feel', 'chords'];  // narrow window: these hide first; Song, BPM and Key always stay (Andy 22:24 Dec 16 order)
function colHidden() { return S.colHide || []; }
function fitCols() {
  const body = tray.querySelector('.lbody'); if (!body) return; const c = colW(), W = body.clientWidth;
  // a column with nothing in it in this folder is hidden (Andy 22:27 Dec 16: Drums, Instruments, Vocals appear once their listeners fill them)
  const rows = (S.rowData || S.lib || []).filter((d) => !d.head), has = (f) => rows.some(f);
  const HAS = { chords: (d) => !!d.chords, feel: (d) => { const x = trayOf(d.rel); return !!(x && FEELS[x.feel]); }, drums: (d) => !!d.drums, inst: (d) => (d.inst || []).length, vocals: (d) => !!d.vocals, era: (d) => !!d.era };
  let h = Object.keys(HAS).filter((k) => !has(HAS[k]));
  for (const k of HIDE_ORDER) { if (colNeed(c, h) <= W) break; if (!h.includes(k)) h = h.concat(k); }
  if (JSON.stringify(h) !== JSON.stringify(colHidden())) S.colHide = h;
  for (const k of LIB_COLS) body.classList.toggle('h-' + k, h.includes(k));
  body.style.setProperty('--cols', colsFor(c)); body.style.setProperty('--minw', colNeed(c, h) + 'px');
}
const PVC_W = 30;  // ▶ only: the step bar went (Andy 22:17 Dec 16, the top-right panel shows the song's steps)
const STAGE_W = 28;  // the stage icon (Andy 22:08-22:17 Dec 16)
function colsFor(c) { const h = colHidden(); return ['6px', PVC_W + 'px', STAGE_W + 'px', `minmax(${Math.min(200, c.song)}px,${c.song}px)`].concat(LIB_COLS.filter((k) => !h.includes(k)).map((k) => c[k] + 'px'), ['minmax(0,1fr)']).join(' '); }  // spare width goes to the right end, so BPM and Key sit next to the name
// Short wording for the one-line Reason column; the full text is on hover
function shortFlags(f) { return (f || []).map((t) => oneTxt(t)
  .replace(/^tempo: tempo mismatch: beat this ([\d.]+) vs name ([\d.]+).*/i, (m, a, b) => `BPM ${(+a).toFixed(1)}, name ${(+b).toFixed(1)}`)
  .replace(/^tempo: /i, '').replace(/^finders disagree on the (Drop|1\.1\.1)$/i, 'Groove unsure').replace(/^(Drop|1\.1\.1) is a guess$/i, 'Groove guessed').replace(/^Drop\b/, 'Groove')
  .replace(/^tempo at (?:Drop|1\.1\.1) ([\d.]+) vs ([\d.]+)$/i, 'Groove tempo $1/$2').replace(/^lots of drift markers$/i, 'drifts')
  .replace(/^key: MIK (\S+) vs Keysh (\S+).*/i, 'key $1 or $2?')
  .replace(/^can't decode the audio.*/i, "damaged: can't decode audio").replace(/["']?\/(Volumes|Users)\/[^"']*["']?/g, '…')
  .replace(/^(.{70}).+/, '$1…')).join(' · '); }
function colW() { return Object.assign({ song: 400, bpm: 44, key: 76, chords: 74, feel: 64, drums: 84, inst: 190, vocals: 58, era: 44 }, S.colW || (S.colW = JSON.parse(localStorage.getItem('colW') || '{}'))); }
tray.addEventListener('pointerdown', (e) => {
  const g = e.target.closest('.colgrip'); if (!g) return; e.preventDefault(); e.stopPropagation();
  const k = g.dataset.col, x0 = e.clientX, w0 = colW()[k], body = tray.querySelector('.lbody');
  const mv = (m) => { S.colW[k] = Math.max(30, Math.min(800, w0 + m.clientX - x0)); const c = colW(); body.style.setProperty('--cols', colsFor(c)); body.style.setProperty('--minw', colMin(c) + 'px'); };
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
async function replaceSaved() { if (!confirm("Redo these songs with today's finders? Old warps are kept; confirmed songs don't change.")) return;
  const r = await api('/api/replace-saved', S.folder ? { prefix: S.folder.replace(/\/?$/, '/') } : {}); if (r.error) return toast(r.error, 5000); toast(`Updating ${r.n} songs…`, 5000); listChanged(); return refreshTray(); }
// The ⋯ menu's tools, now in the panels where they're used (Andy 23:35-23:40 Dec 15): Learn › Scores has the Fix songs
// group (Update to today's One, Check keys, Sort into piles), Export has Clear done songs, Home has Rescan drive and
// Watch, and Remove songs is on a picked song's right-click menu.
const inFolder = (x) => x.rel.startsWith(S.folder ? S.folder.replace(/\/?$/, '/') : '');
function toolCounts() { const tr = S.tray || [];
  return { run: !!(S.job && S.job.running), old: tr.filter((x) => x.saved_off && !x.reviewed && inFolder(x)).length, fin: tr.filter((x) => x.st === 'done' && inFolder(x)).length,
    unsorted: tr.filter((x) => x.st === 'done' && !x.reviewed && !x.pile && inFolder(x)).length }; }
async function checkKeys() { if (!confirm('Check keys of this folder\'s finished songs? ~5 s a song; names change only at Export.')) return;
  try { const rels = (S.tray || []).filter((x) => x.st === 'done' && inFolder(x)).map((x) => x.rel); if (!rels.length) return toast('No finished songs in this folder.');
    const r = await api('/api/keycheck', { rels });  /* audit Dec 15: only the open folder (it ran every finished song on the drive) */ toast(`Checking ${r.songs} keys. Unsure ones get ⚑.`, 5000); refreshTray(); } catch (x) { toast(x.message); } }
async function sortPiles() { const n = toolCounts().unsorted; if (!confirm(`Sort ${n} songs finished before the piles into Easy / Check / Hard? Warps and markers don't change.`)) return;
  try { const r = await api('/api/judge-piles', S.folder ? { prefix: S.folder.replace(/\/?$/, '/') } : {}); toast(`Sorting ${r.n} songs.`, 4000); refreshTray(); } catch (x) { toast(x.message); } }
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
  const so = e.target.closest('[data-sort]'); if (so) { const k = so.dataset.sort; S.lsort = S.lsort && S.lsort[0] === k ? (S.lsort[1] > 0 ? [k, -1] : null) : [k, 1]; listChanged(); return renderTray(); }
  if (id === 'untick') { S.ticked.clear(); listChanged(); return renderTray(); }
  if (id === 'startbtn') { S.startList = startRels(); return ask('start'); }
  { const q = e.target.closest('[data-ask]'); if (q) { e.stopPropagation(); return learnAsk(q.dataset.rel, q.dataset.ask); } }
  if (b && b.classList.contains('ldbtn')) { const row = b.closest('.lrow[data-rel]'); if (row) openSong(row.dataset.rel); return; }  // Andy 23:41: a click only selects; Load or Enter opens
});
async function removeSongs(only) {  // Andy 07:12: song + its stems out of the library, after a confirm; Undo puts them back. Returns true when removed
  const tk = [...(S.ticked || [])], rels = only ? [only] : tk.length ? tk : S.libRel ? [S.libRel] : S.song ? [S.song] : [];
  if (!rels.length) return toast('Select a song first.');
  const names = rels.map((r) => qName(r)), list = names.slice(0, 8).map((n) => '• ' + n).join('\n') + (names.length > 8 ? `\n…and ${names.length - 8} more` : '');
  if (!confirm(`Remove ${rels.length} song${rels.length === 1 ? '' : 's'} and ${rels.length === 1 ? 'its' : 'their'} stems from the library?\n\n${list}\n\nThey move to "Stem App/Removed songs" (not erased). Can undo.`)) return false;
  try { const r = await api('/api/songs/remove', { rels });
    if (S.song && rels.includes(S.song)) S.song = null; S.ticked = new Set(); listChanged();
    const t = $('#toast'); t.innerHTML = `Removed ${r.songs} song${r.songs === 1 ? '' : 's'} (${r.files} files). <button class="tb" id="rmundo">Undo</button>`; t.style.display = 'block'; clearTimeout(toastT); toastT = setTimeout(() => (t.style.display = 'none'), 12000);
    $('#rmundo').onclick = async () => { try { const u = await api('/api/songs/remove/undo', { stamp: r.stamp }); toast(`Put back ${u.songs} song${u.songs === 1 ? '' : 's'}.`); await openFolder(S.folder); } catch (y) { toast(y.message); } };
    await openFolder(S.folder); return true; } catch (x) { toast(x.message, 6000); return false; } }  // true: removed (Learn opens the next song)
function exportRels() { // only the songs the Export tab lists, in the open folder (a bare export renamed every done song on the drive;
  // 2026-12-14: it also counted every scanned song, so Export (895) sat over a tab listing 4). Rule: status.js toExport.
  const pre = (S.folder || '').replace(/\/?$/, '/'); return S.tray.filter((x) => (!S.folder || x.rel.startsWith(pre)) && songStatus(x.rel).toExport).map((x) => x.rel); }
const FEELS = { straight: 'Straight', swung: 'Shuffle', slow128: 'Triplet', in3: 'Triplet', nobeat: 'No beat' };  // Live tempo: its own switch (Tempo + feel menu, Learn key 4)  // Andy 02:13 Dec 15: In 3 + Slow 12/8 = Triplet
const START_TYPES = { full: 'Band from the start', drums: 'Drum intro', band: 'Band intro', quiet: 'Quiet intro', nodrums: 'No drums' };
// ADR 0084: more starts and feels, pickable as labels now (finders follow one at a time after an offline test)
const START_MORE = { leadin: 'Pickup / lead-in', countin: 'Count-in', acappella: 'A cappella intro', fadein: 'Fade-in / live crowd', djintro: 'DJ intro', build: 'Build and drop', spoken: 'Spoken / skit intro', freetime: 'Free-time intro' };
const FEEL_MORE = { mpc: 'Loose swing (MPC)', breakbeat: 'Breakbeat', halftime: 'Half-time', twostep: '2-step', dtbreaks: 'Double-time breaks', four: 'Four on the floor', onedrop: 'One-drop', latin: 'Latin / clave', tempochange: 'Tempo change' };
Object.assign(START_TYPES, START_MORE); Object.assign(FEELS, FEEL_MORE);
const moreHead = '<div class="ctxh" style="border-top:1px solid var(--line-row);margin-top:4px;padding-top:6px">More (a label for now; it helps teach a finder)</div>';
async function pickFeel(b) { const x = trayOf(S.song), cur = x && x.feel, m = $('#ctx');
  m.innerHTML = '<div class="ctxh">What\'s the feel?</div>' + Object.entries(FEELS).map(([k, l]) => (k === Object.keys(FEEL_MORE)[0] ? moreHead : '') + `<button data-fe="${k}">${k === cur ? '✓ ' : ''}${esc(k === 'nobeat' ? 'No beat: start everything at the first sound' : l)}</button>`).join('');
  const r = b.getBoundingClientRect(); m.style.left = r.left + 'px'; m.style.top = r.bottom + 4 + 'px'; m.style.display = 'block';
  m.onclick = async (e) => { const t = e.target.closest('[data-fe]'); if (!t) return; m.style.display = 'none'; m.onclick = null;
    try { const r = await api('/api/song/feel', { rel: S.song, feel: t.dataset.fe }); b.textContent = FEELS[t.dataset.fe]; if (x) x.feel = t.dataset.fe; toast(t.dataset.fe === 'nobeat' ? `No beat: clips start at the first sound (${r.song && r.song.first_sound != null ? r.song.first_sound.toFixed(2) + ' s' : ''}). Confirmed.` : r.recount ? `Feel: ${FEELS[t.dataset.fe]}. Grid re-counted that way.` : `Feel: ${FEELS[t.dataset.fe]}.`); if (t.dataset.fe === 'nobeat') { refreshTray(); refreshQs(); } listChanged(); if (r.recount) openSong(S.song); } catch (y) { toast(y.message); } }; }
const INTRO_KINDS = { musical: 'Musical', loose: 'Loose (no beat)', odd: 'Odd timing', pickup: 'Just a pickup', none: 'No intro' };
function introKindBtn() { if (!S.info || !S.info.mark) return ''; const m = S.info.mark, k = m.intro_kind;
  return `<span class="mut" style="margin:0 2px">·</span><button class="tb q" id="introkbtn" title="What kind of intro this song has, with an optional note (it helps the Intro finder learn)${m.intro_note ? ': ' + esc(m.intro_note) : ''}">${k ? 'Intro: ' + INTRO_KINDS[k] : 'Intro?'}${m.intro_note ? ' ✎' : ''}</button>`; }
async function pickIntroKind(b) { if (isLocked()) return toast(VER_MSG, 3000); const mk = S.info.mark || (S.info.mark = {}), cur = mk.intro_kind, m = $('#ctx'), rel = S.song;
  m.innerHTML = '<div class="ctxh">What kind of intro?</div>' + Object.entries(INTRO_KINDS).map(([k, l]) => `<button data-ik="${k}">${k === cur ? '✓ ' : ''}${esc(l)}</button>`).join('')
    + `<div style="padding:6px 8px 4px"><input id="iknote" placeholder="Note (optional), e.g. sax riff, then drums at bar 5" value="${esc(mk.intro_note || '')}" style="width:260px;background:#1e1e1e;color:#eee;border:1px solid var(--line-box);border-radius:3px;padding:3px 5px"></div><button data-ik="__note">Save note</button>`;
  const r = b.getBoundingClientRect(); m.style.left = r.left + 'px'; m.style.top = r.bottom + 4 + 'px'; m.style.display = 'block';
  const inp = $('#iknote'); inp.addEventListener('keydown', (e) => { e.stopPropagation(); if (e.key === 'Enter') m.querySelector('[data-ik="__note"]').click(); if (e.key === 'Escape') { m.style.display = 'none'; } });
  m.onclick = async (e) => { const t = e.target.closest('[data-ik]'); if (!t) return; const note = inp.value; m.style.display = 'none'; m.onclick = null;
    const body = { rel, note }; if (t.dataset.ik !== '__note') body.kind = t.dataset.ik;
    try { await api('/api/song/intro', body); if (body.kind) mk.intro_kind = body.kind; mk.intro_note = note.trim() || null;
      if (S.song === rel) b.outerHTML = introKindBtn().replace(/^<span[^>]*>·<\/span>/, '');
      toast(body.kind ? `Intro: ${INTRO_KINDS[body.kind]}${mk.intro_note ? ' (note saved)' : ''}` : 'Note saved'); } catch (y) { toast(y.message); } }; }
// Andy 07:14: a note on the song, or on any marker it has (kept with his answers, so the finders can learn from them)
function notesBtn() { if (!S.info) return ''; const n = (S.info.mark || {}).notes || {}, k = Object.keys(n).length;
  return `<button class="tb q" id="notesbtn" title="${k ? esc(Object.entries(n).map(([a, v]) => a + ': ' + v).join('\n')) : 'Add a note about the song or any marker'}">✎ Notes${k ? ' (' + k + ')' : ''}</button>`; }
function noteTargets() { const m = M(), t = [['song', 'Song']]; t.push(['drop', 'Groove']);
  if (introBeat() != null) t.push(['intro', 'Intro']);
  for (const g of regions()) t.push([g.id, ({ secA: 'loop1', secB: 'loop2' })[g.id] || (g.id[0] === 'f' ? 'Fill ' + g.id.slice(1) : g.id)]);
  const n = m.notes || {}; for (const k of Object.keys(n)) if (!t.some((x) => x[0] === k)) t.push([k, k]); return t; }
// Andy 08:33-08:36: notes live in each marker's right-click menu as one-tap tags + a text box (they only record, for training)
const MARKER_TAGS = ['Odd bar (extra or missing beats)', 'Time signature change', 'Drum fill', 'Tempo change', 'Break / stop', 'Key change', 'New section', 'Pickup / lead-in'];
const FILL_TAGS = ['Snare roll', 'Tom fill', 'Full-kit fill', 'Break / stop', 'Pickup into the Drop', 'Cymbal swell'];
const LOOP_TAGS = ['Verse', 'Pre', 'Chorus', 'Post', 'Bridge', 'Groove loop', 'Instrumental', 'Break', 'Has vocals bleeding']; // what part it is
const LOOP_WHY = ['Strong groove', 'Nice chords', 'Catchy riff / hook', 'Clean, no vocal', 'Loops smoothly', 'Unique sound'];  // Andy 11:02: why it's a good loop
const SONG_TAGS = ['Live recording', 'Tempo drifts', 'No real Drop', 'Interlude / skit', 'Odd time signature', 'Fades in or out'];
function warpNoteKey(k) { const lab = markLabel(k); return lab || ('w:' + (Math.round(S.warp[k][0] * 100) / 100)); }  // a plain marker is kept by its beat, which stays put when it's dragged
function noteOf(key) { const m = M(), t = ((m.note_tags || {})[key]) || [], n = ((m.notes || {})[key]) || ''; return { tags: t, text: n }; }
function noteHint(key) { const o = noteOf(key); return [o.tags.join(', '), o.text].filter(Boolean).join(' · '); }
function notePanel(key, title, tags, cx, cy, top = []) {  // top: the marker's own menu items (label, Remove) above the note
  const mk = S.info.mark || (S.info.mark = {}), rel = S.song, cur = noteOf(key), on = new Set(cur.tags), m = $('#ctx');
  m.innerHTML = top.map((it, i) => `<button data-ti="${i}">${it[0]}</button>`).join('') + (top.length ? '<hr>' : '') + `<div class="ctxh">${esc(title)}</div>` + tags.map((t) => `<button data-tag="${esc(t)}">${on.has(t) ? '☑' : '☐'} ${esc(t)}</button>`).join('') +
    `<div style="padding:4px 8px"><input data-ntext style="width:260px;background:#1e1e1e;color:#eee;border:1px solid var(--line-box);border-radius:3px;padding:3px 5px" value="${esc(cur.text)}" placeholder="anything else (optional)"></div><button data-nsave="1">Save note</button>`;
  m.style.display = 'block'; m.style.left = Math.min(cx, innerWidth - 300) + 'px'; m.style.top = Math.max(4, Math.min(cy, innerHeight - m.offsetHeight - 8)) + 'px';
  const inp = m.querySelector('[data-ntext]');
  const save = async () => { m.style.display = 'none'; m.onclick = null;
    try { const res = await api('/api/song/notes', { rel, notes: { [key]: inp.value }, tags: { [key]: [...on] } }); if (S.song === rel) { mk.notes = res.notes; mk.note_tags = res.tags; draw(); } toast(on.size || inp.value.trim() ? 'Note saved' : 'Note removed'); } catch (y) { toast(y.message); } };
  inp.addEventListener('keydown', (e) => { e.stopPropagation(); if (e.key === 'Enter') save(); if (e.key === 'Escape') m.style.display = 'none'; });
  m.onclick = (e) => { const b = e.target.closest('button'); if (!b) return; e.stopPropagation();
    if (b.dataset.ti != null) { m.style.display = 'none'; m.onclick = null; return top[+b.dataset.ti][1](); }
    if (b.dataset.tag) { const t = b.dataset.tag; if (on.has(t)) on.delete(t); else on.add(t); b.textContent = (on.has(t) ? '☑ ' : '☐ ') + t; inp.focus(); inp.setSelectionRange(inp.value.length, inp.value.length); return; }  // keep typing ready; Enter saves tags + text
    if (b.dataset.nsave) save(); };
  inp.focus(); inp.setSelectionRange(inp.value.length, inp.value.length); }
function pickNotes(b) { const mk = S.info.mark || (S.info.mark = {}), n = mk.notes || {}, m = $('#ctx'), rel = S.song;
  const inp = 'style="width:280px;background:#1e1e1e;color:#eee;border:1px solid var(--line-box);border-radius:3px;padding:3px 5px"';
  m.innerHTML = '<div class="ctxh">Notes</div>' + noteTargets().map(([k, l]) => `<label style="display:flex;gap:8px;align-items:center;padding:3px 8px"><span style="width:64px;color:#aaa">${esc(l)}</span><input data-nk="${esc(k)}" ${inp} value="${esc(n[k] || '')}" placeholder="${k === 'song' ? 'anything about the song' : 'about this marker'}"></label>`).join('') + '<button data-nsave="1">Save notes</button>';
  const r = b.getBoundingClientRect(); m.style.left = Math.min(r.left, innerWidth - 400) + 'px'; m.style.top = r.bottom + 4 + 'px'; m.style.display = 'block';
  const save = async () => { const notes = {}; m.querySelectorAll('[data-nk]').forEach((i) => { notes[i.dataset.nk] = i.value; }); m.style.display = 'none'; m.onclick = null;
    try { const res = await api('/api/song/notes', { rel, notes }); mk.notes = res.notes; if (S.song === rel) { const nb = $('#notesbtn'); if (nb) nb.outerHTML = notesBtn(); } toast('Notes saved'); } catch (y) { toast(y.message); } };
  m.querySelectorAll('[data-nk]').forEach((i) => i.addEventListener('keydown', (e) => { e.stopPropagation(); if (e.key === 'Enter') save(); if (e.key === 'Escape') m.style.display = 'none'; }));
  const first = m.querySelector('[data-nk]'); if (first) first.focus();
  m.onclick = (e) => { if (e.target.closest('[data-nsave]')) save(); }; }
async function pickType(b) { const x = trayOf(S.song), cur = x && x.opening, m = $('#ctx');
  m.innerHTML = '<div class="ctxh">How does it start?</div>' + Object.entries(START_TYPES).map(([k, l]) => (k === Object.keys(START_MORE)[0] ? moreHead : '') + `<button data-ty="${k}">${k === cur ? '✓ ' : ''}${esc(l)}</button>`).join('');
  const r = b.getBoundingClientRect(); m.style.left = r.left + 'px'; m.style.top = r.bottom + 4 + 'px'; m.style.display = 'block';
  m.onclick = async (e) => { const t = e.target.closest('[data-ty]'); if (!t) return; m.style.display = 'none'; m.onclick = null;
    try { await api('/api/song/type', { rel: S.song, type: t.dataset.ty }); b.textContent = START_TYPES[t.dataset.ty]; if (x) x.opening = t.dataset.ty; toast(`Start type: ${START_TYPES[t.dataset.ty]}. Its markers teach that lesson.`); refreshQs().then(() => { S.learnKey = null; learnTray(); }); } catch (y) { toast(y.message); } }; }
const TOPIC_WHAT = { drop: 'where the Groove is', section: 'where the next part starts', tempo: 'the tempo', feel: 'the tempo', count: 'the count', meter: 'the count', restart: 'where the 1 moves', key: 'the key' };
const KIND_WORDS = { full: 'songs where the band plays from the start', drums: 'songs that start with drums', band: 'songs that start with the band, no drums', quiet: 'songs with a quiet intro', nodrums: 'songs with no drums' };
function lessonWhat(tk) { const tp = String(tk).split(':')[1]; return TOPIC_WHAT[tp] || tp; }
function lessonKind(tk) { const op = String(tk).split(':')[0], y = S.qs && S.qs.types && S.qs.types[tk]; return KIND_WORDS[op] || (y ? String(y.label).split(' · ')[0].toLowerCase() : op + ' songs'); }
function lessonList(T, curTk) { // ADR 0082 item 9: every lesson in the folder, done ones ticked
  const ks = Object.keys(T || {}).filter((k) => !/^regions:/.test(k) && !/:key$/.test(k) && ((T[k].size || 0) + (T[k].answered || 0)) > 0);
  if (ks.length < 2) return ''; const per = 5, done = (y) => !(y.size || 0) && (y.answered || 0) > 0;
  ks.sort((a, b) => (done(T[a]) - done(T[b])) || ((T[b].size || 0) - (T[a].size || 0)));
  const left = ks.filter((k) => !done(T[k])).length, tp = (k) => ({ drop: 'Groove', section: 'Next part', intro: 'Intro', pickup: 'Pickup', tempo: 'Tempo', feel: 'Tempo', count: 'Count', meter: 'Count', restart: '1 moved' }[k.split(':')[1]] || k.split(':')[1]);
  const ty = (k) => START_TYPES[k.split(':')[0]] || String(T[k].label).split(' · ')[0].replace(/ songs?$/i, '');
  return `<div class="trlab">${left} lesson${left === 1 ? '' : 's'} left</div>` + ks.map((k) => { const y = T[k], got = Math.max(0, Math.min(per, (y.answered || 0) - ((y.next_at || per) - per)));
    return `<div class="trpick" style="${k === curTk ? 'color:#eee' : 'color:#888'}">${done(y) ? '✓' : k === curTk ? '▸' : '&nbsp;&nbsp;'} ${esc(tp(k))} · ${esc(ty(k).toLowerCase())}${done(y) ? '' : ` <span class="mut">${got} of ${per}</span>`}</div>`; }).join(''); }
// Andy 22:16-22:34 Dec 15: ONE top bar. The library bar's pieces join the top bar's right side (notes that apply, search,
// ⋯); the song count + size is the empty search box's hint ("Search 479 songs · 65.2 GB").
function topBarMerge() { const tb = tray.querySelector('#tbar'), tr = $('#tright'); if (!tb || !tr) return;
  const notes = [...tb.children].filter((el) => el.classList.contains('mut') && el.textContent.trim());
  // Andy 20:15 Dec 16: the folder path in the top-left is gone; the search box takes its place, bigger
  const tl = $('#tleft'); if (tl) { if (SEARCH.parentNode !== tl) tl.prepend(SEARCH); tr.replaceChildren(...notes); } else tr.replaceChildren(...notes, SEARCH); tb.classList.add('merged');
  const ls = libSize(), q = SEARCH.querySelector('input'); q.placeholder = ls ? 'Search ' + ls : 'Search…'; SEARCH.title = ls; }
document.addEventListener('click', (e) => { const b = e.target.closest('#tright button'); if (!b) return;
  if (b.id === 'untick') { S.ticked.clear(); listChanged(); renderTray(); } });
function libSize() { const lib = S.lib || [], b = S.libBytes; if (S.folder == null || !lib.length) return '';
  const size = b == null ? '' : b >= 1e12 ? (b / 1e12).toFixed(2) + ' TB' : b >= 1e9 ? (b / 1e9).toFixed(1) + ' GB' : Math.max(1, Math.round(b / 1e6)) + ' MB';
  return `${lib.length.toLocaleString()} song${lib.length === 1 ? '' : 's'}${size ? ' · ' + size : ''}`; } // Andy 03:44: library header, centre
function idleLine() { const e = $('#libsize'); if (e) e.textContent = libSize(); const q = $('#lsq'), ls = libSize(); if (q) q.placeholder = ls ? 'Search ' + ls : 'Search…'; return ''; } // ADR 0081: the folder status and what to answer next live in the learn tray
function renderJob() {
  const j = S.job || {};
  const pct = j.total ? Math.round(100 * j.done / j.total) : 0;
  const last = (j.log || []).slice(-1)[0] || '';
  const teach = false;  // ADR 0089: a batch never waits to be taught
  const batt = j.running && j.battery ? '<span style="color:#ff9b9b" title="The run stops if the battery dies; it picks up again when the app restarts">On battery: plug in the Mac</span>' : '';
  $('#jobline').innerHTML = teach ? `<span style="color:#7fd1ff">Waiting for you to teach: ${Object.entries(j.teach.groups).map(([g, v]) => esc(g) + ' (' + v.count + ')').join(', ')}. Beat finder › pick the group › mark 5 songs › Fit › Apply.</span>${batt}<div style="flex:1"></div><button class="tb" id="teachopen">Beat finder</button><button class="tb" id="teachgo" title="Run these groups' Ones with the current numbers">Continue without teaching</button><button class="tb" id="logbtn">Log</button>`
    : j.running ? `<span class="jtxt" style="color:#ffd27a" title="${esc(j.step + ' · ' + j.song)}">${esc(j.kind === 'export' ? 'Exporting' : j.kind === 'group' ? 'Grouping' : j.kind === 'keys' ? 'Checking keys' : j.kind === 'sections' ? 'Cutting loops' : /split|modal|upload/i.test(j.step || '') ? 'Extracting' : 'Analyzing')}${j.folder ? ' ' + esc(j.folder.split('/').pop()) : ''} · ${esc(j.step)} · ${esc(j.song)}</span>${j.folder && j.folder !== (S.folder || '').replace(/\/$/, '') ? `<button class="tb" id="jobopen" data-fo="${esc(j.folder)}" title="Open the folder this run is working on">Open folder</button>` : ''}${batt}<div class="bar"><div style="width:${pct}%"></div></div><span class="jcnt">${j.done}/${j.total}</span>${j.kind === 'export' ? '' : j.step === 'Stopping' ? '<span class="mut">Stopping…</span>' : '<button class="tb" id="jobstop" title="Stop now. Songs not finished go back to Waiting (nothing is left half written); Start picks them up." aria-label="Stop">✕</button>'}<div style="flex:1"></div><button class="tb" id="logbtn">Log</button>`
    : j.error ? `<span style="color:#ff9b9b">Stopped: ${esc(j.error)}</span><div style="flex:1"></div><button class="tb" id="logbtn">Log</button>`
    : j.refix ? `<span style="color:#a3a3a3">Re-fixed ${j.refix.n} song${j.refix.n === 1 ? '' : 's'} like ${esc(j.refix.lesson)}.</span><button class="tb" id="refixshow">Show</button><button class="tb" id="refixundo" title="Put those songs back as they were">Undo</button><div style="flex:1"></div><button class="tb" id="logbtn">Log</button>`
    : (j.log || []).length ? `<span${/\d+ failed/.test(last) ? ' style="color:#ffd27a"' : ''}>${esc(last)}</span>${/\d+ failed/.test(last) ? '<button class="tb" id="jobprob" title="Open the Problems tab: failed, damaged and no-beat songs">Show them</button>' : ''}<div style="flex:1"></div><button class="tb" id="logbtn">Log</button>${/undone|nothing to undo|Scan finished|Stopped\./.test((j.log || []).slice(-1)[0] || '') ? '' : '<button class="tb" id="undobtn" title="Put the last rename back: stems, .asd and (ful) names">Undo rename</button>'}` : idleLine();
  $('#log').textContent = (j.log || []).join('\n');
}
$('#jobline').addEventListener('click', async (e) => {
  if (e.target.id === 'openflag') return openSong(e.target.dataset.rel);
  if (e.target.closest('#jobstop')) { e.target.closest('#jobstop').disabled = true; try { const r = await api('/api/job/stop', {}); if (!r.ok) toast(r.why || 'Nothing to stop.', 4000); } catch (x) { toast(x.message, 4000); } return refreshTray(); }
  if (e.target.id === 'logbtn') { const l = $('#log'); l.style.display = l.style.display === 'block' ? 'none' : 'block'; l.scrollTop = 1e9; }
  if (e.target.id === 'jobprob') { S.lfilter = 'problems'; listChanged(); return renderTray(); }
  if (e.target.id === 'jobopen') { openFolder(e.target.dataset.fo); return; }
  if (e.target.id === 'teachgo') { if (confirm('Run untaught groups with the current numbers?')) { await api('/api/batch/continue', {}); refreshTray(); } return; }
  if (e.target.id === 'undobtn') { try { const r = await api('/api/undo-export', {}); toast(`Put back ${r.restored} names.`); refreshTray(); } catch (x) { toast(x.message); } }
});

// One "To answer" list (ADR 0077, Andy 2026-12-12 20:20-20:25, "build it" 22:03): every unsure song (old Hard and
// Check) asks its own question, shown in the list's Question column and in one bar above the waveform. 1/2/3 hear and
// pick, Enter goes to the song's next question; the Enter after the last one confirms and opens the next song. Every
// 5 answers of a song type the app stops with a fix box (what it learned, every song it would change, Fix them /
// Keep old). The list is sorted biggest song type first.
const qPrefix = () => (S.folder ? S.folder.replace(/\/?$/, '/') : '');
async function refreshQs() { try { S.qs = await api('/api/questions?prefix=' + encodeURIComponent(qPrefix())); S.checks = S.folder ? (await api('/api/checksongs?folder=' + encodeURIComponent(S.folder))).check : []; if ((S.lfilter || 'all') === 'easy') S.easyScore = await api('/api/easy-score?prefix=' + encodeURIComponent(qPrefix())); qNotes(); } catch (x) { /* older server */ } }
const qName = (r) => r.split('/').pop().replace(/\.(flac|wav)$/i, '').replace(/ - [A-G][#b]?m?( \(ful\))?$/, '');
const TOPICS_JS = ['meter', 'restart', 'tempo', 'drop', 'section', 'intro', 'pickup', 'key'];
function openTopics(x) { // same reading as the server's topics_of, minus what he already answered
  const so = x && S.qs && S.qs.open && S.qs.open[x.rel]; if (so) return so.filter((t) => !(x.asked || []).includes(t));  // the server's list knows which markers earned it (Andy 18:14)
  const got = new Set();
  for (let w of (x.pile_why || []).concat(x.flags || [])) { w = w.toLowerCase();
    if (w.includes('12/8') || w.includes('in 4 or in 3')) got.add('meter'); else if (w.startsWith('1 moved')) got.add('restart'); else if (w.startsWith('key')) got.add('key');
    else if (w.includes('tempo') || w.includes('70 or 140') || (w.includes('half') && w.includes('double'))) got.add('tempo');
    else if (w.startsWith('section')) got.add('section'); else if (w.includes('drop') || w.includes('1.1.1') || w.includes('the one') || w.includes('groove') || w.startsWith('count')) got.add('drop'); }
  return TOPICS_JS.filter((t) => got.has(t) && !(x.asked || []).includes(t));
}
function qText(x) { // the Question column: the song's first open question in plain words, "+N" for the rest
  const ts = openTopics(x); if (!ts.length) return pileWhy(x);
  const t = ts[0], d = (S.lib || []).find((y) => y.rel === x.rel) || {}, bpm = +d.bpm || 0;  // ADR 0081: the same words as the song view's strip
  const txt = t === 'meter' ? 'Feel: straight, shuffle, 12/8 or 3?' : t === 'restart' ? '1 moved?'
    : t === 'tempo' ? (bpm ? `Tempo: ${Math.round(bpm)} or ${Math.round(bpm >= 100 ? bpm / 2 : bpm * 2)}?` : 'Tempo?')
    : t === 'drop' ? 'Groove?' : t === 'section' ? 'Next part?' : t === 'intro' ? 'Intro?' : t === 'pickup' ? 'Pickup?' : 'Key?';
  return (ts.length > 1 ? `1 of ${ts.length} · ` : '') + txt;
}
function qNotes() { // "your answers kept the current settings": said once, no stop
  const T = (S.qs && S.qs.types) || {}, fresh = !S.qSeen;  // UI audit item 9: notes from before this page load don't toast again
  if (fresh) { try { S.qSeen = JSON.parse(localStorage.getItem('qSeen') || '{}'); } catch (x) { S.qSeen = {}; } }
  for (const [k, y] of Object.entries(T)) if (y.note && S.qSeen[k] !== y.note) { S.qSeen[k] = y.note; if (!fresh) toast(y.note, 5000); }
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
function qPos(q) { const x = trayOf(q.rel), done = ((x && x.asked) || []).filter((t) => t !== q.topic && ['drop', 'section', 'tempo', 'meter', 'restart', 'key'].includes(t)).length, tot = done + 1 + (q.left || 0);
  return tot > 1 ? `<span class="qof">${done + 1} of ${tot}</span>` : ''; }
async function qPlaceGuess() { // ADR 0081 item 6: a Section question opens with the marker on the app's best guess
  const q = S.q; if (!q || q.answered || q.topic !== 'section' || !S.full || q.rel !== S.song || qMarkT(q) != null || !(q.opts || []).length) return;
  const v = +q.opts[0], d = dropTime(), kb = Math.round((beatAt(v) - beatAt(d)) / barLen()) * barLen(); if (!(kb >= barLen())) return;
  S.edit.section = S.qGuessSec = [kb, v]; draw(); updateHdr(); } // the guess itself isn't a change to save; Confirm keeps it
function qMarkT(q) { if (q.topic === 'drop') return dropTime(); const sec = (S.edit && S.edit.section) || M().section || (S.info && S.info.mark && S.info.mark.section); return secTime(sec); }
const isCheckSong = (rel) => !!(S.checks || []).find((c) => c.rel === rel && c.status === 'todo');  // ADR 0082 item 13
function qBarHtml() {
  const q = S.q;
  if ((!q || q.rel !== S.song) && isCheckSong(S.song)) return `<span class="qask" title="A check song tests the default for its type. Play it with the click, fix what's wrong, then Enter."><b>Check:</b><span class="mut">Groove, parts and tempo right? Drag what's wrong, then Confirm</span></span>`;
  if (!q || q.rel !== S.song) return '';
  const short = q.topic === 'drop' ? 'Groove?' : q.topic === 'section' ? 'Next part?' : q.topic === 'intro' ? 'Intro?' : q.topic === 'pickup' ? 'Pickup?' : q.topic === 'tempo' ? 'Tempo?' : q.topic === 'meter' ? 'Feel?' : q.topic === 'restart' ? '1 moved?' : 'Key?';
  const tip = `${q.q}\nKeys 1 2${q.topic === 'drop' || q.topic === 'section' ? ' hear the marker and the other guess' : ' 3 hear, ⌘1 ⌘2 pick'} · Enter: ${q.left ? `next question (${q.left} more)` : 'confirm and open the next song'}`;
  if (q.answered) return `<span class="qask done"><b>${esc(q.answered.what || short.replace('?', ''))}</b><span>${esc(q.answered.say || q.answered.pick)} ✓</span></span>`;
  const L = 'ABCD', btn = (k, t, label, extra, tip) => `<button class="tb qpick ${S.qHeard === k ? 'on' : ''}" data-k="${k}" data-t="${t}" ${extra || ''} title="${tip}. Click${L.indexOf(k) < 2 ? ' or ' + k : ''} to hear it, ⌘-click or ⌘${L.indexOf(k) + 1} to pick it">${label}</button>`;
  let body = '';
  /* Andy 20:07: keep the strip short, the how-to and "also teaches" go on hover */
  const how = q.topic === 'drop' || q.topic === 'section' ? `Drag ${q.topic === 'drop' ? 'Groove' : 'the next part start'} if it's wrong, then Confirm.` : '';
  if (q.topic === 'meter') {
    body = btn('A', q.opts[0], 'Straight', 'data-rate="1"', `Straight 4 at ${q.bpm.toFixed(0)} BPM, bars of 4`)
      + btn('D', q.opts[0], 'Shuffle', 'data-rate="1"', `In 4 at ${q.bpm.toFixed(0)} BPM with a shuffle (same grid, labelled Swung)`)
      + btn('B', q.opts[0], 'Triplet', `data-rate="${1 / 3}"`, `Triplet feel (slow 12/8 or waltz): beat every 3rd click (${q.felt.toFixed(0)} BPM), 4/4 with triplets`);
  } else if (q.topic === 'restart') {
    body = btn('A', q.opts[0], 'Yes', 'data-rate="1"', `Yes: the count starts again at ${(+q.restart).toFixed(1)} s (drag the pink R to fix)`)
      + btn('B', q.opts[0], 'No', 'data-rate="1"', 'No: the count runs straight through');
  } else if (q.topic === 'tempo') {
    const alt = q.alt === 'half' ? q.bpm / 2 : q.bpm * 2, ra = q.alt === 'half' ? 0.5 : 2;
    body = btn('A', q.opts[0], q.bpm.toFixed(0), 'data-rate="1"', `${q.bpm.toFixed(0)} BPM`) + btn('B', q.opts[0], alt.toFixed(0), `data-rate="${ra}"`, `${alt.toFixed(0)} BPM`);
  } else body = (q.keys || []).map((k) => `<button class="tb qkey" data-qkey="${esc(k)}" title="${q.happy ? (/m$/.test(k) ? 'moody (minor)' : 'happy (major)') : esc(k)}">${esc(k)}</button>`).join('');
  // Andy 23:03: "Also teaches" lives here now (the right panel is gone); a learning run shows its count
  const tk = S.qs && S.qs.tk && S.qs.tk[q.rel], also = !tk || /:key$/.test(tk) ? '' : /:section$/.test(tk) ? 'Next part kept for a later lesson' : `Also teaches: ${lessonWhat(tk)} on ${lessonKind(tk)}`;
  const LR = S.learnRun, lr = LR ? `<span class="qlr" title="Learning run: ${esc(TOPIC_WORD[LR.topic] || LR.topic)} on ${esc(kindName(LR.kind))} songs. Confirm opens the next one like this.">🧠 ${LR.done.length + 1}</span>` : '';
  const full = [tip, how, also].filter(Boolean).join('\n');
  return `<span class="qask" title="${esc(full)}">${qPos(q)}<b style="cursor:help">${esc(short)}</b>${body}${lr}</span>`;
}
function qPlay(t, rate) {
  clearTimeout(S.qTimer); const was = S.click; S.clickRate = rate || 1; if (rate) S.click = true;
  play('ful', t); const dur = Math.max(1, secAt(beatAt(t) + 16) - t);
  S.qTimer = setTimeout(() => { stop(); S.clickRate = 1; S.clickBar = 0; S.click = was; }, dur * 1000);
}
async function qAnswer(pick, value, q = S.q, say) {
  const r = await api('/api/questions/answer', { rel: q.rel, pick, value, prefix: qPrefix(), topic: q.topic });
  if (r.error) return toast(r.error, 5000);
  if (!q.answered && q.topic !== 'key') q.answered_in_type = (q.answered_in_type || 0) + 1; // the dots fill at once
  q.answered = { pick, say: say || qSay(q, pick), what: { drop: 'Groove', section: 'Next part', intro: 'Intro', pickup: 'Pickup', tempo: 'Tempo', meter: 'Feel', restart: '1 moved', key: 'Key' }[q.topic] }; q.left = (r.left || []).length; if (S.song === q.rel) { S.qSeq = (S.qSeq || 0) + 1; S.q = q; } // a reload still on its way would show the old question again
  const x = trayOf(q.rel); if (x) x.asked = [...new Set([...(x.asked || []), q.topic])];
  if (r.learning) S.qLearning = r.learning;
  if (((q.topic === 'meter' && pick !== 'A') || q.topic === 'restart') && S.song === q.rel) await openSong(q.rel, true);  // re-gridded at the felt beat, or re-found in 3
  qSlot(); listChanged(); renderTray();
}
function qSay(q, pick) {
  if (q.topic === 'tempo') return (pick === 'B' ? (q.alt === 'half' ? q.bpm / 2 : q.bpm * 2) : q.bpm).toFixed(0) + ' BPM';
  if (q.topic === 'meter') return { A: 'straight 4', B: 'triplet', C: 'triplet', D: 'shuffle' }[pick] || pick;
  if (q.topic === 'restart') return pick === 'A' ? 'yes' : 'no'; return pick; }
async function qEnter() { // Enter: no pick yet = A (the app's guess); then the song's next question, or confirm + next song
  const q = S.q; if (!q) return;
  if (!q.answered && (q.topic === 'drop' || q.topic === 'section')) { // ADR 0081 item 6: whatever is on the song is the answer
    const v = qMarkT(q), i = (q.opts || []).findIndex((t) => Math.abs(+t - v) < 0.05), d = (beatAt(v) - beatAt(+q.opts[0])) / barLen(), nb = Math.round(Math.abs(d));
    const say = Math.abs(d) < 0.25 ? 'kept' : `moved ${Math.abs(d) < 1 ? 'less than a bar' : nb + ' bar' + (nb === 1 ? '' : 's')} ${d > 0 ? 'later' : 'earlier'}`;
    await qAnswer(i >= 0 ? 'ABC'[i] : 'drag', v, q, say); }
  else if (!q.answered && (q.topic === 'intro' || q.topic === 'pickup')) await qAnswer('A', null, q, 'checked');  // what's on the song is the answer; Confirm scores it
  else if (!q.answered) { const b = document.querySelector('.qpick[data-k="A"]'), k = document.querySelector('.qkey'); if (b) { b._pick = true; b.click(); await new Promise((r) => setTimeout(r, 400)); } else if (k) return toast('Pick the key first.'); }
  if (S.q && S.q.left) { await loadQ(q.rel); return reviewStart(q.rel); }
  $('#nextbtn') && $('#nextbtn').click();
}
// The fix box (ADR 0077 point 5): stops before the next song opens
async function fixWait() {
  for (let i = 0; i < 60; i++) { await refreshQs(); const T = (S.qs && S.qs.types) || {}; if (!Object.values(T).some((y) => y.status === 'learning')) break; if (i === 0) toast('Learning from your answers…', 3000); await new Promise((r) => setTimeout(r, 1000)); }
  S.qLearning = null; return S.qs && S.qs.fix;
}
// what Fix them would do to one song, in bars (Andy 01:55)
function fixMove(c) { const what = c.topic === 'section' ? 'Next part' : 'Groove', u = (v) => (typeof v === 'number' ? v.toFixed(2) + ' s' : v);
  if (c.old == null) return `${what} added`; if (c.bars == null) return `${u(c.old)} → ${u(c.new)}${c.unit ? ' ' + c.unit : ''}`;
  const b = Math.abs(c.bars), n = b < 1 ? 'less than a bar' : `${Math.round(b)} bar${Math.round(b) === 1 ? '' : 's'}`; return `${what} ${n} ${c.bars > 0 ? 'later' : 'earlier'}`; }
// ADR 0081: the learn tray is always open. Folder status on top; then what to answer next, the type being learned and
// what it has noticed so far. At 5 answers of a type it becomes the Fix them box (fixBox). Song names open the song.
async function cutRegions() { const pf = S.folder ? S.folder.replace(/\/?$/, '/') : ''; if (!confirm('Cut checked fills and loops of every confirmed song here?')) return;
  try { const r = await api('/api/cut-regions', { prefix: pf }); toast(`Cutting fills and loops for ${r.songs} songs.`, 4000); refreshTray(); } catch (x) { toast(x.message); } }
// UI audit item 6 (Andy 20:44-20:47): the Tuning tab, every finder's score per kind of song, with Ask 5 more / Reset learnings
const TUNE_ROWS = [['drop', 'Groove'], ['parts', 'Parts (starts and names)'], ['section', 'Next part after the Groove'], ['intro', 'Intro'], ['fills', 'Fills']];  // no Pickup row (Andy 2026-12-15)
const kindName = (k) => { const [o, f] = k.split('|'); return `${START_TYPES[o] || (o === 'other' ? 'Other start' : o)} · ${FEELS[f] || f}`; };
async function loadTuning() { try { S.tuning = await api('/api/tuning/overview?prefix=' + encodeURIComponent(qPrefix())); } catch (x) { S.tuning = { error: x.message }; } S.learnKey = null; learnTray(); }
function tuneState(right, of, quiet, need, last) { return quiet ? ['Quiet', 'q'] : of >= last ? ['Asking', 'a'] : ['Learning', 'l']; }
// one finder's rows (with its kinds of song when open); Process shows them on the Train step they belong to (Andy 2026-12-15)
function tuneRowsHtml(mks) { const T = S.tuning; if (!T || !T.rows) return ''; let h = '';
  const bar = (r, o) => `<span class="tubar" title="${r} right of the last ${o} answers"><i style="width:${o ? Math.round(100 * r / o) : 0}%;background:${o >= T.last && r >= T.need ? '#e0e0e0' : o >= T.last ? '#ffa529' : '#8fb4d8'}"></i></span>`;
  for (const [mk, lab] of TUNE_ROWS.filter((t) => mks.includes(t[0]))) { const rows = T.rows.filter((r) => r.marker === mk && (r.songs || r.of)), r = rows.reduce((a, x) => a + x.right, 0), o = rows.reduce((a, x) => a + x.of, 0);
    const nq = rows.filter((x) => x.quiet).length, st = !rows.length ? ['No songs yet', 'l'] : nq === rows.length ? ['Quiet', 'q'] : rows.some((x) => x.of >= T.last && !x.quiet) ? ['Asking', 'a'] : ['Learning', 'l'], open = (S.tuneOpen || {})[mk];
    h += `<div class="turow" data-tmk="${mk}"><span class="tuarr">${rows.length ? (open ? '▾' : '▸') : ''}</span><span class="tulab">${lab}</span>${bar(r, o)}<span class="tust ${st[1]}">${st[0]}${rows.length > 1 && nq && nq < rows.length ? ` ${nq}/${rows.length}` : ''}</span></div>`;
    if (open) h += rows.map((x) => { const s2 = tuneState(x.right, x.of, x.quiet, T.need, T.last);
      return `<div class="tukind"><div class="tukl"><span title="${x.songs} song${x.songs === 1 ? '' : 's'} of this kind here">${esc(x.label || kindName(x.kind))} <span class="mut">${x.songs}</span></span>${bar(x.right, x.of)}<span class="tust ${s2[1]}">${s2[0]} ${x.of ? x.right + '/' + x.of : ''}</span></div>`
        + `<div class="tukb">${mk !== 'fills' ? `<button class="tb" data-tuask="${esc(x.kind)}|${mk}" ${x.songs ? '' : 'disabled'} title="Puts 5 songs of this kind at the top of Train, asking about the ${esc(lab)}">Ask 5 more${x.forced ? ` · ${x.forced} waiting` : ''}</button>` : ''}`
        + `<button class="tb" data-tureset="${esc(x.kind)}|${mk}" ${x.of ? '' : 'disabled'} title="This kind's ${esc(lab)} goes back to the default tuning and its score clears, so it asks again. Confirmed songs never change. You can undo it.">Reset learnings</button></div></div>`; }).join(''); }
  return h; }
function tuningHtml() {
  const T = S.tuning; if (!T) { loadTuning(); return '<div class="trsub">Loading…</div>'; } if (T.error) return `<div class="trsub">Couldn't load the scores: ${esc(T.error)}</div>`;
  const bar = (r, o) => `<span class="tubar" title="${r} right of the last ${o} answers"><i style="width:${o ? Math.round(100 * r / o) : 0}%;background:${o >= T.last && r >= T.need ? '#e0e0e0' : o >= T.last ? '#ffa529' : '#8fb4d8'}"></i></span>`;
  let h = learnerHtml(T.learner) + boardHtml(T.board) + `<div class="trsub" style="margin-bottom:6px">How often each finder was right on your last ${T.last} songs of each kind. At ${T.need} of ${T.last} it goes Quiet (spot checks only).</div>`;
  h += tuneRowsHtml(TUNE_ROWS.map((t) => t[0]));
  h += `<div class="trsub" style="margin-top:8px">Tempo/feel, loops and key have no score yet; they ask when unsure.</div>`;
  return h;
}
// ADR 0089 (Andy 2026-12-14 08:40-09:07): one learner. Every 5 confirmed songs it tries what it can learn and checks
// each change on the scoreboard: Helping goes in by itself (unconfirmed songs redone, tagged relearned), Neutral and
// Making it worse are only shown. Each lesson lists the songs it changed and can be undone.
const VERDICT = { helping: ['Helping', '#9fd49f'], neutral: ['Neutral', '#b0b0b0'], worse: ['Making it worse', '#ff8a7a'] };
function learnerHtml(L) {
  if (!L) return '';
  const run = L.run || {};
  if (run.running && !S.learnPoll) S.learnPoll = setTimeout(() => { S.learnPoll = null; loadTuning(); }, 5000);
  let h = `<div class="trhead" style="display:flex;align-items:center;gap:8px;margin-bottom:4px"><b>Learning</b><span class="trsub">${run.running ? esc(run.step || 'Learning…') : `${Math.min(L.due, L.every)} of ${L.every} confirmed songs toward the next lesson`}</span>`
    + `<button class="tb" id="lnnow" style="margin-left:auto" ${run.running ? 'disabled' : ''} title="Learn from all your answers now (checks every change on the scoreboard; only Helping ones go in)">${run.running ? 'Learning…' : 'Learn now'}</button></div>`;
  if (run.error) h += `<div class="trsub" style="color:#ff8a7a">Last lesson stopped: ${esc(run.error)}</div>`;
  if (!(L.lessons || []).length) h += `<div class="trsub" style="margin-bottom:6px">No lessons yet. First one after ${L.every} more Confirms.</div>`;
  for (const ls of (L.lessons || []).slice(0, 5)) {
    const open = (S.lessonOpen || {})[ls.id];
    h += `<div class="turow" data-lnid="${ls.id}"><span class="tuarr">${ls.changed ? (open ? '▾' : '▸') : ''}</span><span class="tulab">Lesson ${ls.id} <span class="mut">${esc((ls.at || '').slice(5, 16))}</span></span>`
      + `<span class="trsub" style="margin-left:auto">${ls.undone ? 'undone' : ls.changed ? `Changed ${ls.changed} song${ls.changed === 1 ? '' : 's'}` : ls.applied ? 'no songs changed' : ''}</span></div>`;
    if (!(ls.results || []).length) h += `<div class="trsub" style="margin:-4px 0 4px 18px">Nothing new to try from your answers.</div>`;
    for (const r of ls.results || []) { const v = VERDICT[r.verdict] || VERDICT.neutral;
      h += `<div class="trsub" style="margin:-2px 0 2px 18px"><b style="color:${v[1]}">${v[0]}</b> · ${esc(r.label)}: ${esc(r.said || '')}${r.note ? ` (${esc(r.note)})` : ''}</div>`; }
    if (open) h += `<div class="tukind">${ls.changed && !ls.undone ? `<div class="tukb"><button class="tb" data-lnundo="${ls.id}" title="Puts back the old numbers and the songs it changed (unless you've edited them since)">Undo this lesson</button></div>` : ''}`
      + (ls.changes || []).map((c) => `<div class="bdsong" data-bdrel="${esc(c.rel)}" style="cursor:pointer;padding:1px 0">${esc(c.name)} <span class="mut">${esc({ one: 'Groove', next: 'Next part', loops: 'Loops', fills: 'Fills' }[c.marker] || c.marker)}</span></div>`).join('') + '</div>';
  }
  return h + '<div style="height:10px"></div>';
}
async function learnerClick(e) {
  if (e.target.closest('#lnnow')) { try { const x = await api('/api/learner/start', {}); toast(x.started ? 'Learning from your answers (only changes that help go in).' : `Not started: ${x.why}`, 5000); } catch (y) { toast(y.message); } setTimeout(loadTuning, 1500); return true; }
  const u = e.target.closest('[data-lnundo]'); if (u) { if (!confirm('Undo this lesson? Its numbers and the songs it changed go back (unless you\'ve edited them since).')) return true;
    try { const x = await api('/api/learner/undo', { id: +u.dataset.lnundo }); toast(`Undone: ${x.back} song${x.back === 1 ? '' : 's'} put back${x.left ? `, ${x.left} left as you made them` : ''}.`, 6000); refreshTray(); } catch (y) { toast(y.message); } loadTuning(); return true; }
  const r = e.target.closest('[data-lnid]'); if (r) { S.lessonOpen = Object.assign({}, S.lessonOpen, { [r.dataset.lnid]: !(S.lessonOpen || {})[r.dataset.lnid] }); S.learnKey = null; learnTray(); return true; }
  return false;
}
// ADR 0087 (Andy 2026-12-14 05:37): the scoreboard, every marker the app places scored on ALL his answers (same beat;
// within a bar as a second number). Check now re-scores in the background; a marker's wrong songs open on click.
const BOARD_ORDER = ['one', 'next', 'intro', 'tempo', 'parts', 'fills'];  // no Pickup / loop1-loop2 rows (Andy 2026-12-15)
function boardHtml(B) {
  if (!B) return '';
  const run = B.running;
  if (run && !S.boardPoll) S.boardPoll = setTimeout(() => { S.boardPoll = null; loadTuning(); }, 5000);
  const when = B.at ? `last checked ${esc(B.at.slice(5, 16))} on ${B.songs} songs` : 'not checked yet';
  let h = `<div class="trhead" style="display:flex;align-items:center;gap:8px;margin-bottom:4px"><b>Scoreboard</b><span class="trsub">${run ? `Checking… ${run.n ? run.i + ' of ' + run.n + ' songs' : ''}` : when}</span>`
    + `<button class="tb" id="bdcheck" style="margin-left:auto" ${run ? 'disabled' : ''} title="Runs every finder again on all your answers (nothing on your songs changes). Takes a while.">${run ? 'Checking…' : 'Check now'}</button></div>`;
  h += `<div class="trsub" style="margin-bottom:6px">Right = same beat as yours, on songs where you set it.</div>`;
  for (const mk of BOARD_ORDER) { const x = (B.markers || {})[mk]; if (!x) continue;
    const open = (S.boardOpen || {})[mk], wrong = x.wrong || [];
    const nums = x.of ? `${x.right}/${x.of} right · ${x.bar} within a bar${x.extra ? ` · ${x.extra} added you don't have` : ''}` : 'no answers yet';
    h += `<div class="turow" data-bdmk="${mk}"><span class="tuarr">${wrong.length ? (open ? '▾' : '▸') : ''}</span><span class="tulab">${esc(x.name)}</span>`
      + `<span class="tubar" title="${esc(nums)}"><i style="width:${x.of ? Math.round(100 * x.right / x.of) : 0}%;background:#e0e0e0"></i></span><span class="tust l">${x.of ? x.right + '/' + x.of : '–'}</span></div>`
      + (x.of ? `<div class="trsub" style="margin:-4px 0 4px 18px">${x.bar} within a bar${x.extra ? ` · ${x.extra} added where you have none` : ''}${x.best && x.best !== 'today' && x.best_right > x.right ? ` · ${esc(x.best)} finder gets ${x.best_right}` : ''}</div>` : '');
    if (open) h += `<div class="tukind"><div class="trsub">Wrong or added (click to open):</div>` + wrong.map((r) => `<div class="bdsong" data-bdrel="${esc(r)}" style="cursor:pointer;padding:1px 0">${esc(r.split('/').pop().replace(/\.(flac|wav)$/i, ''))}</div>`).join('') + '</div>';
  }
  return h + '<div style="height:10px"></div>';
}
async function boardClick(e) {
  const c = e.target.closest('#bdcheck'); if (c) { try { const x = await api('/api/scoreboard/check', {}); toast(x.started ? 'Checking finders against your answers (songs don\'t change).' : `Not started: ${x.why}`, 5000); } catch (y) { toast(y.message); } setTimeout(loadTuning, 1500); return true; }
  const r = e.target.closest('[data-bdmk]'); if (r) { S.boardOpen = Object.assign({}, S.boardOpen, { [r.dataset.bdmk]: !(S.boardOpen || {})[r.dataset.bdmk] }); S.learnKey = null; learnTray(); return true; }
  const o = e.target.closest('[data-bdrel]'); if (o) { openSong(o.dataset.bdrel); return true; }
  return false;
}
async function tuneClick(e) {
  if (await learnerClick(e)) return;
  if (await boardClick(e)) return;
  const r = e.target.closest('.turow'); if (r) { S.tuneOpen = Object.assign({}, S.tuneOpen, { [r.dataset.tmk]: !(S.tuneOpen || {})[r.dataset.tmk] }); S.learnKey = null; return learnTray(); }
  const a = e.target.closest('[data-tuask]'); if (a) { const [o, f, mk] = a.dataset.tuask.split('|');
    try { const x = await api('/api/tuning/ask', { prefix: qPrefix(), kind: o + '|' + f, marker: mk }); toast(x.songs.length ? `${x.songs.length} song${x.songs.length === 1 ? '' : 's'} added to the top of Train.` : 'No unconfirmed songs of this kind left.', 5000); await refreshQs(); listChanged(); renderTray(); loadTuning(); } catch (y) { toast(y.message); } return; }
  const z = e.target.closest('[data-tureset]'); if (z) { const [o, f, mk] = z.dataset.tureset.split('|'), lab = (TUNE_ROWS.find((t) => t[0] === mk) || [])[1];
    if (!confirm(`Reset what the app learned about the ${lab} on "${kindName(o + '|' + f)}" songs?\n\nScore and tuning go back to default so it asks again. Confirmed songs don't change. Can undo.`)) return;
    try { const x = await api('/api/tuning/reset', { prefix: qPrefix(), kind: o + '|' + f, marker: mk });
      const t = $('#toast'); t.innerHTML = `Reset the ${esc(lab)} for ${esc(kindName(o + '|' + f))}. <button class="tb" id="tuundo">Undo</button>`; t.style.display = 'block'; clearTimeout(toastT); toastT = setTimeout(() => (t.style.display = 'none'), 12000);
      $('#tuundo').onclick = async () => { try { await api('/api/tuning/undo', { stamp: x.undo }); toast('Put back.'); loadTuning(); refreshQs(); } catch (y) { toast(y.message); } };
      loadTuning(); refreshQs(); } catch (y) { toast(y.message); } }
}
// Andy 2026-12-13 23:03 (library-unify.md): no right panel. One drop-down over the list: Listen (setup questions / progress),
// 🧠 Tuning, a learning panel (from a song's amber ?), the lesson list, or a Fix similar box.
const TOPIC_MK = { drop: 'drop', section: 'section', intro: 'intro', pickup: 'pickup', fills: 'fills' };
const TOPIC_WORD = { drop: 'Groove', section: 'next part', intro: 'Intro', pickup: 'Pickup', tempo: 'tempo', meter: 'feel', restart: 'moved 1', key: 'key', fills: 'fills', loops: 'loops' };
const kindOf = (x) => `${(x && x.opening) || 'other'}|${(x && x.feel) || 'straight'}`;
const likeThis = (kind, topic) => (S.lib || []).filter((d) => { const x = trayOf(d.rel); return x && kindOf(x) === kind && (topic === 'fills' ? x.fills_open : topic === 'loops' ? x.loops_open : songState(x) === 'answer' && openTopics(x).includes(topic)); });
function dropOpen() { return !!(S.fixOpen || S.drop || (A.inTray && A.mode === 'start')); }
document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && dropOpen() && !S.fixOpen && !(e.target.matches && e.target.matches('input,textarea'))) { if (A.inTray) A.inTray = false; setDrop(null); } });
function setDrop(v) { S.drop = v; if (!v && A.inTray) { A.inTray = false; } S.learnKey = null; learnTray(); listChanged(); renderTray(); }
function learnHtml() {
  const L = S.learnFor || {}, x = trayOf(L.rel) || {}, kind = L.kind || kindOf(x), mk = TOPIC_MK[L.topic], word = TOPIC_WORD[L.topic] || L.topic, T = S.tuning;
  if (mk && !T) { loadTuning(); return '<div class="trsub">Loading…</div>'; }
  const row = mk && T && T.rows ? T.rows.find((r) => r.kind === kind && r.marker === mk) : null, need = (T && T.need) || 8, last = (T && T.last) || 10;
  const n = likeThis(kind, L.topic).length, run = S.learnRun && S.learnRun.kind === kind && S.learnRun.topic === L.topic;
  const right = row ? row.right : 0, of = row ? row.of : 0, pct = Math.round(100 * right / last), learned = row && (row.quiet || (of >= last && right >= need));
  const ready = Object.keys((S.qs && S.qs.types) || {}).filter((k) => S.qs.types[k].status === 'result');
  let h = `<div class="trsub">${esc(qName(L.rel))}</div><div class="lnq">${esc(L.topic === 'fills' ? 'Fills to check: keep, drag or delete' : L.topic === 'loops' ? 'Loops to check' : ({ drop: 'Groove?', section: 'Next part?', intro: 'Intro?', pickup: 'Pickup?', tempo: 'Tempo?', meter: 'Feel?', restart: '1 moved?', key: 'Key?' })[L.topic] || 'Needs you')}</div>`
    + `<div style="margin:8px 0 2px"><b>${esc(word.replace(/^./, (c) => c.toUpperCase()))}</b> on <b>${esc(kindName(kind))}</b> songs</div>`;
  h += mk ? `<div class="lnbar"><i style="width:${pct}%;background:${learned ? '#e0e0e0' : '#ffa529'}"></i><span>${right} of ${last} right${of < last ? ` (${of} answered)` : ''}</span></div>` : `<div class="trsub">No score for the ${esc(word)} yet: it asks when unsure.</div>`;
  h += `<div class="trsub">${n} song${n === 1 ? '' : 's'} like this still to answer${learned ? ' · this kind has learned it' : ` · it goes quiet at ${need} of ${last}`}</div>`;
  if (run) h += `<div class="trsub" style="color:#ffa529;margin-top:6px">Learning run on: ${S.learnRun.done.length} answered. Confirm opens the next one.</div>`;
  if (mk && right >= need && of >= need) h += `<div class="trsub" style="color:var(--needs);margin-top:6px">${right} of ${last} right: ready to fix the rest of this kind.</div>`;
  h += `<div class="trbtns" style="margin-top:10px">${run ? '<button class="tb" id="lnstop">Stop the run</button>' : `<button class="tb primary" id="lnstart" ${n ? '' : 'disabled'} title="Opens this and the other ${esc(kindName(kind))} songs with this question, in turn">Start learning this</button>`}`
    + (mk && mk !== 'fills' ? `<button class="tb" id="lntune" title="The Tuning panel, at this row">See tuning</button>` : '')
    + (ready.length ? `<button class="tb amber" id="lnfix">Fix similar · ${ready.length} ready</button>` : '') + `</div>`;
  return h;
}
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
  const title = { listen: A.inTray && A.mode === 'start' ? 'Scan setup' : 'Listen to the folder', tuning: 'Tuning', learn: 'Learn this', lessons: 'Fix similar songs' }[D] || '';
  let h = `<div class="trtop"><span class="trtitle">${title}</span><button class="tb" id="trclose" title="Close (Esc)" aria-label="Close">✕</button></div>`;
  if (D === 'tuning') h += '<div class="tuning">' + tuningHtml() + '</div>';
  else if (D === 'learn') h += learnHtml();
  else if (D === 'listen') h += listenHtml(lib, run);
  else if (D === 'lessons') { const T = (S.qs && S.qs.types) || {}; h += lessonList(T, null) || '<div class="trsub">No lessons yet: move the same marker on 2 songs of a kind.</div>'; }
  h = `<div class="trwrap">${h}</div>`;
  if (h === S.learnKey) return; S.learnKey = h; o.innerHTML = h;
  if (A.inTray && A.mode === 'start' && $('#trask')) renderAsk();
  o.onclick = async (e) => { if (e.target.closest('#trask')) return askClick(e);
    if (e.target.closest('#trclose')) { if (A.inTray) { A.inTray = false; } return setDrop(null); }
    if (e.target.closest('.tuning')) return tuneClick(e);
    const a = e.target.closest('.trsong'); if (a) { e.preventDefault(); if (S.pv) pvStop(); setLibSel(a.dataset.rel); return openSong(a.dataset.rel); }
    if (e.target.closest('#trstart')) { S.startList = startRels(); return ask('start'); }
    if (e.target.closest('#lnstart')) { const L = S.learnFor, x = trayOf(L.rel); S.learnRun = { kind: L.kind || kindOf(x), topic: L.topic, done: [] };
      if (['fills', 'loops'].includes(L.topic)) S.lfilter = L.topic; else if (songState(x) === 'answer') S.lfilter = 'answer'; listChanged(); renderTray(); S.learnKey = null; learnTray(); setLibSel(L.rel); return openSong(L.rel); }
    if (e.target.closest('#lnstop')) { S.learnRun = null; S.learnKey = null; return learnTray(); }
    if (e.target.closest('#lntune')) { const mk = TOPIC_MK[S.learnFor.topic]; S.tuneOpen = Object.assign({}, S.tuneOpen, { [mk]: true }); S.tuneAt = (S.learnFor.kind || kindOf(trayOf(S.learnFor.rel))) + '|' + mk; S.drop = 'tuning'; S.learnKey = null; learnTray(); renderTray();
      const el = $('#fixtray [data-tuask="' + CSS.escape(S.tuneAt) + '"]') || $('#fixtray [data-tureset="' + CSS.escape(S.tuneAt) + '"]'); if (el) { const k = el.closest('.tukind'); k.classList.add('hl'); k.scrollIntoView({ block: 'center' }); } return; }
    if (e.target.closest('#lnfix')) return openFix();
    if (e.target.closest('#trseefix')) { e.preventDefault(); const k = S.fixHidden; S.fixHidden = null; return fixBox(k); } };
}
function openFix() { const T = (S.qs && S.qs.types) || {}, k = Object.keys(T).find((x) => T[x].status === 'result'); localStorage.setItem(`used:${S.folder}:fix`, '1');
  if (k) { S.fixHidden = null; S.drop = null; return fixBox(k); } setDrop(S.drop === 'lessons' ? null : 'lessons'); }
function learnAsk(rel, topic) { const x = trayOf(rel); if (!x) return; S.learnFor = { rel, topic, kind: kindOf(x) }; if (S.fixOpen) fixClose(); S.tuning = null; setDrop('learn'); }
function fixClose() { const o = $('#fixtray'); o.onclick = null; S.fixOpen = null; S.learnKey = null; S.fixMap = null; if (S.lfilter === 'fix') S.lfilter = S.lfilterPrev || 'answer'; listChanged(); renderTray(); learnTray(); fitCols(); drawMinis(); if (S.full) draw(); }
function fixBox(tk, then) {
  const y = S.qs.types[tk], x = y.result || {}, unit = (v) => v == null ? '–' : typeof v === 'number' && x.topic !== 'tempo' ? v.toFixed(2) + ' s' : v + (x.topic === 'tempo' ? ' BPM' : '');
  const what = x.topic === 'section' ? 'Next part' : 'Groove', timed = x.topic === 'drop' || x.topic === 'section';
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
    return hd + `<div class="fxrow" style="display:flex;flex-wrap:wrap;gap:2px 6px;align-items:center;padding:3px 0;border-top:1px solid var(--line-row);${picks.has(i) ? '' : 'opacity:.7'}"><a href="#" class="fxopen" data-rel="${esc(c.rel)}" title="Open it in the waveform (green flag = where Fix them puts it)" style="flex:1 0 100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:inherit;text-decoration:none">${esc(qName(c.rel))}</a><span class="mut" style="flex:1" title="${tip}">${esc(mv(c))}</span>${picks.has(i) && typeof c.old === 'number' && x.topic !== 'tempo' ? `<button class="tb fxp" data-rel="${esc(c.rel)}" data-t="${c.old}" title="Hear it where it is now (${unit(c.old)})">▶ Now</button><button class="tb fxp go" data-rel="${esc(c.rel)}" data-t="${c.new}" title="Hear where it would go (${unit(c.new)})">▶ Fixed</button>` : picks.has(i) ? `<button class="tb fxp" data-rel="${esc(c.rel)}" title="Hear the song">▶</button>` : ''}</div>`; }).join('');
  // Andy 01:57: a tray at the right of the library, only while a fix is ready; it never stops the answering
  const o = $('#fixtray'), dg = o; S.fixOpen = tk; S.drop = null; if ($('#traycol')) $('#traycol').classList.add('open');
  dg.innerHTML = `<div>
    <h3><span>Learned: ${esc(String(y.label || '').replace(/ songs? · /, ' · '))}</span><button class="tb" id="fxhide" title="Hide (it comes back with See what it learned)" aria-label="Hide">✕</button></h3><div>${esc(String(x.said || '').replace(/^for [^:]+:\s*/i, '').replace(/^./, (c) => c.toUpperCase()))}</div>${helps}
    <div style="margin:10px 0 4px"><b>${ch.length}</b> song${ch.length === 1 ? '' : 's'} would change. Compare a few with ▶ Now / ▶ Fixed.</div>
    <div style="border:1px solid var(--line-box);border-radius:3px;padding:4px 8px;font-size:12px">${rows || '<span class="mut">No other songs of this type to change.</span>'}</div>
    <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:10px;position:sticky;bottom:-10px;background:#262626;padding:8px 0"><button class="tb" id="fxkeep">Keep old</button><button class="tb go" id="fxuse" title="Only songs you haven't confirmed change; old warps are kept. Confirmed songs never change.">Fix them</button></div></div>`;
  o.onclick = async (e) => {
    const fo = e.target.closest('.fxopen'); if (fo) { e.preventDefault(); if (S.pv) pvStop(); setLibSel(fo.dataset.rel); await openSong(fo.dataset.rel);
      const c = S.fixMap && S.fixMap[fo.dataset.rel]; if (c && S.song === c.rel && S.full && typeof c.new === 'number') { const bl = barLen(), a = beatAt(Math.min(c.old ?? c.new, c.new)), z = beatAt(Math.max(c.old ?? c.new, c.new)); S.followPaused = true; zoomTo(a - 2 * bl, z - a + 4 * bl); } // both spots on screen (Follow waits till the next Play)
      return; }
    const p = e.target.closest('.fxp'); if (p) { const at = p.dataset.t != null ? Math.max(0, +p.dataset.t - 2) : null;
      if (S.song === p.dataset.rel && S.full && at != null) { if (S.pv) pvStop(); return play('ful', at); } return at != null ? pvPlay(p.dataset.rel, 'ful', at) : pvPlay(p.dataset.rel, 'ful'); } // the open song plays in the waveform
    if (e.target.closest('#fxhide')) { S.fixHidden = tk; return fixClose(); }
    const use = e.target.closest('#fxuse'), keep = e.target.closest('#fxkeep'); if (!use && !keep) return;
    if (S.pv) pvStop();
    try { const r = await api('/api/questions/' + (use ? 'use' : 'keep'), { prefix: qPrefix(), key: tk }); if (r.error) toast(r.error, 5000); else if (use) toast(`Fixing ${r.n} songs…`, 4000); } catch (x) { toast(x.message || String(x), 5000); }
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
  if (q0.topic === 'drop') { if (k !== 'A' || Math.abs(v - dropTime()) > 0.02) { S.edit.drop = v; S.edit.regrid = true; S.dirty = true; S.cursor = null; await autoGrid(); S.cursor = 0; S.sel = 'drop'; draw(); updateHdr(); } }
  else if (q0.topic === 'section') { const d = dropTime(), kb = Math.round((beatAt(v) - beatAt(d)) / barLen()) * barLen(); if (kb < barLen()) return toast('That spot is less than a bar after the Groove.');
    S.edit.section = [kb, v]; S.dirty = true; draw(); updateHdr(); await autoGrid(); }
  else if (q0.topic === 'tempo' && k === 'B') { S.edit.half = q0.alt === 'half'; S.edit.regrid = true; S.dirty = true; await saveSong(true, true); }  // re-grid only: answering never confirms
  await qAnswer(k, q0.topic === 'tempo' || q0.topic === 'meter' ? k : q0.topic === 'restart' ? q0.restart : v, q0);
  if (q0.topic === 'drop' || q0.topic === 'section') reviewPlay(v);
  else if (pk.dataset.rate && !(q0.topic === 'meter' && k !== 'A') && q0.topic !== 'restart') { S.clickBar = +(pk.dataset.bar || 4); qPlay(v, +pk.dataset.rate); }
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
  if (!S.info || S.leave || S.pv ||  /* audit Dec 15: with the leave box up, Enter also pressed Next here (confirm + open a different song) */ e.metaKey || e.ctrlKey || e.altKey || e.target.matches('input,select,textarea') || $('#overlay').style.display === 'flex') return;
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
    if (Math.abs(t - dropTime()) > 0.02) { S.edit.drop = t; S.edit.regrid = true; S.dirty = true; S.cursor = null; await autoGrid(); S.cursor = 0; S.sel = 'drop'; draw(); updateHdr(); }
    reviewPlay(t); toast(`Groove on guess ${'AB'[ci]}. Enter confirms, opens the next.`, 2500);
  }
}, true);
let wasRunning = false, trayBusy = false;
let qsAt = 0, jobSig = '';
async function refreshTray(poll) {
  if (trayBusy) return; trayBusy = true; // a slow answer never stacks up more requests behind it
  try {
    // Dec 15 cleanup: the 2-second poll asks for the list only when it changed (it was 3,001 rows, 2 MB, every 2 s),
    // and the questions every 2 s only while a scan runs (else every 15 s). Calls after an action fetch everything.
    const r = await api('/api/tray' + (poll && S.trayV != null && S.tray ? '?v=' + S.trayV : ''));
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
        toast(`${fresh.length === 1 ? fresh[0].split('/').pop().replace(/\.(flac|wav)$/i, '') + ' is' : fresh.length + ' songs are'} ready to check while the rest run.`, 4000); } }
      S.finSeen = fin; }
    wasRunning = r.job.running; if (!r.job.running) S.finSeen = null;
  } catch (x) { /* server restarting */ } finally { trayBusy = false; }
}
whenReady(() => setInterval(() => refreshTray(true), 2000));


// a column sort is only a view (Andy 04:36): this puts the step's own order back
document.addEventListener('click', (e) => { if (!e.target.closest('#lorderback')) return; S.lsort = null; listChanged(); renderTray(); });
