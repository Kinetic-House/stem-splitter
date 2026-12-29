'use strict';
// The app's frame (Andy 2026-12-15 16:53-17:47, thread "Make the bottom panel follow the left bar", Andy "ok build it").
// Mockups: app-mockups/bottom-panels-2026-12-15/hifi-*.png and home-*.png in the project files.
// - No left rail or left panel: the song list is always full width. Three tabs sit centred in a bar at the top of the
//   window (Home · Learn · Export), each with a thin progress line; Home carries a red problem count.
// - The volume and metronome buttons sit at the top bar's right end; hovering one pops a vertical slider.
// - The folder path heads the song list and starts at the folder the app watches (set with the Mac's folder picker).
// - One bar heads the bottom panel: padlock + song name on the left, play/stop/key/feel centred, the tab's counts and
//   its orange button on the right.
// - Home: listen to the finished songs (only they are listed and play); double-click a song to open it in Learn.
//   Below: the watched folder and its subfolders, problems grouped by what's wrong, and the folder's settings.
// - Learn: every song, the waveform, and the question in a bubble that points at what it asks about.
// - Export: a batch built by dragging songs from the list (only while Export is open); it empties as songs go out.
// The old left panel's code still runs hidden: Export's settings and the scoreboard are its panels, moved in here.
// Andy 2026-12-16 04:34 (thread "Export each song as a Drum Rack", mockup export-panel-v21, "ok build this"):
// - No tabs in the top bar: just the path and search. Volume and metronome sit in the song bar, left of play/stop.
// - A right panel (420 px, full height) has a Home | Export toggle and an orange button: a lightbulb on Home (starts
//   Learn; lit while learning) and Export on Export (writes the batch's racks). Its top half (level with the
//   library/waveform split): Home = the folder tree with counts, Change folder…, Rescan drive, problems; Export = the
//   drop zone tray + Settings ▾ + Export N racks. Its bottom half: the open song's rack (rack.js).
// - The waveform is always the bottom of the window; picking a song in the list opens it there in every mode.
// S.tab is still the mode ('home' | 'export' | 'learn'); S.panel is which half of the toggle is showing.
S.panel = ['export', 'tests', 'downloads'].includes(localStorage.getItem('stemapp.panel')) ? localStorage.getItem('stemapp.panel') : 'home';  // Andy 16:33 Dec 16: Home | Tests | Export
S.tab = ['home', 'tests', 'learn', 'export', 'downloads'].includes(localStorage.getItem('stemapp.tab')) ? localStorage.getItem('stemapp.tab') : 'home';  // Andy v21: the app opens on Home; the lightbulb starts Learn
S.batch = (() => { try { return JSON.parse(localStorage.getItem('stemapp.batch') || '[]'); } catch (x) { return []; } })();
S.batchAll = localStorage.getItem('stemapp.batchAll') === '1';
const homeRel = () => ((S.watch || {}).home || '');
const saveBatch = () => { localStorage.setItem('stemapp.batch', JSON.stringify(S.batch)); api('/api/export-batch', { rels: S.batch }).catch(() => {}); };  // kept on the server too, so any window has it (Andy 18:45)
function batchLoad() { api('/api/export-batch', {}).then((r) => { const srv = (r && r.rels) || [];
  if (!srv.length && S.batch.length) return saveBatch();  // the batch from before it lived on the server moves up once
  if (JSON.stringify(srv) !== JSON.stringify(S.batch)) { S.batch = srv; localStorage.setItem('stemapp.batch', JSON.stringify(srv)); S.namesKey = null; shellRender(true); } }).catch(() => {}); }
const isFinished = (rel) => songStatus(rel).finished;  // rules: status.js
const shortName = (rel) => String(rel || '').split('/').pop().replace(/\.(flac|wav)$/i, '').replace(/ \(ful\)$/, '').replace(/ - [A-G][#b]?m?$/, '').replace(/ - /, ' – ');
const ICON = {  // icons.js (Live style, Andy 2026-12-17)
  vol: ic('vol', 16), mute: ic('mute', 16), met: ic('met', 16), play: ic('play', 14), stop: ic('stop', 14),
  bulb: ic('bulb', 16), fold: ic('fold', 16), exp: ic('exp', 16), eye: ic('eye', 16),
};

// ---------- the frame ----------
function shellInit() {
  document.body.classList.add('shell');
  const main = document.querySelector('main');
  const tb = document.createElement('div'); tb.id = 'topbar';
  tb.innerHTML = `<div id="tleft"></div>
    <div id="tlev"><span id="tright"></span><i class="tdiv" aria-hidden="true"></i><span class="lvb" id="lvvol"><button class="tb" id="volbtn" aria-label="Volume: click to mute, ↑ ↓ to change" title="Volume\nClick: mute">${ICON.vol}</button><span class="lvpop"><b class="lvv"></b><input type="range" min="0" max="100" orient="vertical" data-shlv="pvVol" aria-label="Volume"></span></span>
    <span class="lvb" id="lvmet"><button class="tb" id="metbtn" aria-label="Metronome on or off (K), ↑ ↓ to change its level" aria-pressed="false" title="Metronome (K)">${ICON.met}</button><span class="lvpop"><b class="lvv"></b><input type="range" min="0" max="100" orient="vertical" data-shlv="pvClick" aria-label="Metronome level"></span></span>
    <span class="lvb" id="lvchd"><button class="tb" id="chdbtn" aria-label="Chord sound on or off, ↑ ↓ to change its level" aria-pressed="true" title="Chord sound">${ic('ton')}</button><span class="lvpop"><b class="lvv"></b><input type="range" min="0" max="100" orient="vertical" data-shlv="chordVol" aria-label="Chord sound level"></span></span></div>`;  // Andy 04:11 Dec 29: like the metronome button
  // the frame: right panel | [top bar + list + waveform] (Andy v21; mirrored 06:38 Dec 17: Home/Tests/Export + pads on the left edge)
  const frame = document.createElement('div'); frame.id = 'frame'; const lcol = document.createElement('div'); lcol.id = 'lcol';
  main.parentElement.insertBefore(frame, main); lcol.append(tb, main);
  const rp = document.createElement('aside'); rp.id = 'rpanel'; rp.setAttribute('aria-label', 'Downloads, Library, Exports and the song pads');  // audit pick 16 (Dec 25): today's names
  rp.innerHTML = `<div id="rphd"><span class="rptabs" role="tablist"></span><span style="flex:1"></span></div><div id="rptop"></div><div id="rpbot"></div>`;
  // Andy 19:38 Dec 23: the settings button sits at the very right of the top bar, as a gear (was ⋯ beside the tabs)
  tb.insertAdjacentHTML('beforeend', '<button id="rpgo" class="go xp" hidden></button>');  // Andy's grill Dec 24: the main button, top right left of ⋯ (maingo.js)
  tb.insertAdjacentHTML('beforeend', `<button id="rppref" class="rpico" title="More (⌘,)\nSettings, Refresh folders" aria-label="More: Settings, Refresh folders" aria-haspopup="menu" aria-expanded="false">${ic('more', 16)}</button>`);
  frame.append(rp, lcol); document.body.classList.toggle('padsfold', S.padsFold); requestAnimationFrame(padsFoldWidth);
  const fb = $('#footbar'); if (fb) { frame.after(fb); const sp = document.createElement('div'); sp.id = 'rpstrip'; sp.hidden = true; fb.prepend(sp); }  /* Andy 20:18 Dec 18: the Checking / Scan strip lives at the far left of the footer */  // Andy 23:44 Dec 17: app-wide notes + scan progress in a thin footer the full width of the window, like Live's status bar
  if (typeof applySizes === 'function') requestAnimationFrame(applySizes);  // Andy 06:37 Dec 16: the lower panel fits the rack's 2 rows (needs the panel's width)
  // the path heads the song list (it was moved into the left panel)
  const cr = $('#crumbs'), tl = tb.querySelector('#tleft'); if (cr && tl) tl.append(cr);  // Andy 22:22 Dec 15: one top bar, the path on its left
  // the bottom: one bar, then the tab's panel (Learn shows the waveform instead)
  const tr = $('#track'), bp = document.createElement('section'); bp.id = 'bpanel'; bp.className = 'pane'; bp.setAttribute('aria-label', 'Song: pads and waveform');  // audit pick 16
  bp.innerHTML = '<div id="ubar" class="ubar"></div><div id="bbody"></div>'; tr.after(bp);
  const st = document.createElement('span'); st.id = 'tstat'; st.setAttribute('aria-hidden', 'true'); S.tstatEl = st;
  // levels: one value each, shared with the song and the list preview
  for (const inp of tb.querySelectorAll('[data-shlv]')) { inp.value = S[inp.dataset.shlv]; inp.addEventListener('input', () => lvSet(inp.dataset.shlv, +inp.value)); }
  lvShow(); S.lvEls = [$('#lvvol'), $('#lvmet'), $('#lvchd')];
  // the sliders sit in hover pop-ups, so Tab skipped into a hidden slider and looked lost; the keyboard turns the level with
  // ↑/↓ on the button instead (UI/UX Pro Max audit Dec 26, item 3)
  for (const el of S.lvEls) { if (!el) continue; const inp = el.querySelector('[data-shlv]'); if (!inp) continue; inp.tabIndex = -1;
    el.querySelector('button').addEventListener('keydown', (e) => { if (e.key !== 'ArrowUp' && e.key !== 'ArrowDown') return; e.preventDefault(); e.stopPropagation();
      const k = inp.dataset.shlv; lvSet(k, Math.max(0, Math.min(100, (S[k] || 0) + (e.key === 'ArrowUp' ? 5 : -5)))); }); }
  document.addEventListener('click', (e) => { if (e.target.closest && e.target.closest('#volbtn,#metbtn,#chdbtn')) topClick(e); });  // they live in the song bar now
  bp.addEventListener('click', panelClick); rp.addEventListener('click', panelClick); rp.addEventListener('change', rpChange);
  rp.addEventListener('dragover', (e) => { if (S.panel === 'export' && e.target.closest('#xbatch,#rptop')) { e.preventDefault(); e.dataTransfer.dropEffect = 'copy'; const z = $('#xbatch'); if (z) z.classList.add('over'); } });
  rp.addEventListener('dragleave', (e) => { const z = $('#xbatch'); if (z && !$('#rptop').contains(e.relatedTarget)) z.classList.remove('over'); });
  rp.addEventListener('drop', batchDrop);
  batchLoad(); addEventListener('focus', batchLoad);
  rp.addEventListener('dblclick', (e) => { const r = e.target.closest('[data-brel]'); if (r) openInLearn(r.dataset.brel); });
  // the panel's top half ends level with the library/waveform split
  if (window.ResizeObserver) new ResizeObserver(rpFit).observe($('#lib')); addEventListener('resize', () => setTimeout(() => { padsFoldWidth(); rpFit(); sbCentre(); }, 70));
  wrapHooks();
  if (S.tab !== 'learn') S.tab = S.panel;
  setTab(S.tab, true);
  RES.init();
  if (typeof testsInit === 'function') testsInit();
  if (typeof dlInit === 'function') dlInit(); if (typeof mgInit === 'function') mgInit();
}
function rpFit() { const lib = $('#lib'), tb = $('#topbar'), hd = $('#rphd'), top = $('#rptop'); if (!lib || !tb || !hd || !top) return;
  const tall = !S.padsFold && S.stepOpen && S.panel === 'tests' && S.tab !== 'learn' && innerHeight >= 1000 ? Math.round(0.6 * innerHeight - $('#rphd').offsetHeight) : 0;  // Andy 20:28 Dec 18: a score bar's page gets a taller panel on a big monitor (the pads shrink)
  hd.style.height = tb.offsetHeight + 'px'; const h = Math.max(120, tall, lib.offsetHeight) + 'px', home = $('#rptophome');
  if (home) { top.style.height = ''; home.style.height = h; } else top.style.height = h;  // checking (Andy Dec 26): #rptop sits in the health pop-up at its own height; its stand-in keeps the left panel's shape
  if (typeof rkFit === 'function') rkFit(); }
function wrapHooks() {
  // hooks into the other screens (hooks.js; the frame is order 30: after train and process, before rails)
  // Home lists only the finished songs (Andy 17:44: "home is where user can listen to everything that is confirmed")
  // (Andy v21: Home lists the whole folder; picking a song opens it in the waveform below)
  onBefore('renderTray', 'shell', 30, () => { viewSync(); });
  onAfter('renderTray', 'shell', 30, () => { batchTidy(); shellRender();
    // Learn always has a song open (its list is locked while learning): where he left off, once the list, the test and his ticks are in
    if (S.tab === 'learn' && !S.song && !S.libLoading && (S.lib || []).length && S.autoOpenFor !== S.folder && S.train && (S.panel !== 'tests' || S.tests)) { S.autoOpenFor = S.folder; const first = checkResume(localStorage.getItem('stemapp.lastSong')); if (first) setTimeout(() => { if (!S.song) { setLibSel(first); openSong(first, false, true); } }, 0); } });
  // Andy 2026-12-16 05:26: the app reopens the last song he had (no autoplay); if it's gone, the first song in the list
  onAfter('renderTray', 'shell', 31, () => { if (S.reopened || S.song || S.tab === 'learn' || S.libLoading || !(S.lib || []).length) return; S.reopened = true;
    const last = localStorage.getItem('stemapp.lastSong'), rels = listRels(), rel = last && (S.lib || []).some((d) => d.rel === last) ? last : rels[0]; if (rel) setTimeout(() => { if (!S.song) openSong(rel); }, 0); });
  onAfter('renderTree', 'shell', 30, () => crumbsHome());
  onAfter('rkRender', 'shell', 30, () => sbIntoRack());  // Andy 16:43 Dec 17: save icon + song name on the left of the joined bar
  onAfter('buildTrack', 'shell', 30, () => { if (S.song) localStorage.setItem('stemapp.lastSong', S.song); songBarShape(); sbIntoRack(); lvIntoSongbar(); sbCentre(); if (typeof rkLoad === 'function') rkLoad(); if (S.tab === 'learn') setTimeout(() => { if (!$('#rlhint') && typeof rlHint === 'function') rlHint(null); }, 300); });  // a rebuilt waveform takes the done note with it
  onAfter('updateHdr', 'shell', 30, () => placeStat());
  onAfter('draw', 'shell', 30, () => { if (S.info) bubblePlace(); });
  // Esc in Learn used to fold over to the Folders panel: now it goes Home
  onAfter('railsLeave', 'shell', 30, () => { if (S.tab === 'learn') setTimeout(() => setTab(S.panel), 0); });
  // the song rack follows the open song and its parts
  onAfter('closeSong', 'shell', 30, () => { if (typeof rkLoad === 'function') setTimeout(() => rkLoad(), 0); });
  onAfter('setParts', 'shell', 30, () => { if (typeof rkRender === 'function') rkRender(); });
  onAfter('saveSong', 'shell', 30, () => { if (typeof rkRender === 'function') setTimeout(rkRender, 0); });
  // the old status line along the bottom shows only while a scan or export runs (or stopped with an error); Log and
  // Undo rename moved into Home's Problems and the Export batch (Andy 18:45)
  onAfter('renderJob', 'shell', 30, () => { const j = S.job || {}; document.body.classList.toggle('jobon', !!(j.running || j.error || j.refix)); });
  // the bar's ▶ ■ follow a preview started anywhere (a row's ▶ too)
  if (typeof pvMark === 'function') onAfter('pvMark', 'shell', 30, () => { if (S.tab !== 'learn') shellRender(); });
  // Learn's question: a bubble pointing at what it asks about (Andy 17:24-17:25), not a strip above the song bar
  onBefore('rlHint', 'shell', 30, (h) => ({ skip: true, value: shellHint(h) }));
  // Export writes the batch, not every confirmed song (the old panel's own button is hidden)
  onBefore('xpRels', 'shell', 30, () => ({ skip: true, value: batchGoing() }));
  // K and the metronome button stay in step
  if (typeof showClick === 'function') onAfter('showClick', 'shell', 30, () => lvShow());
  // dragging songs into the Export batch (only while Export is open: Andy 17:05)
  tray.addEventListener('mousedown', (e) => { const row = e.target.closest('.lrow[data-rel]'); if (row && (S.tab === 'export' || S.tab === 'home')) row.draggable = true; }, true);  // (Export open in the right panel)
  tray.addEventListener('dragstart', (e) => { const row = e.target.closest && e.target.closest('.lrow[data-rel]'); if (!row || (S.tab !== 'export' && S.tab !== 'home')) return;
    const tk = S.ticked || new Set(), rels = tk.has(row.dataset.rel) ? listRels().filter((r) => tk.has(r)) : [row.dataset.rel];
    e.dataTransfer.setData('text/plain', JSON.stringify({ batch: rels })); e.dataTransfer.effectAllowed = 'copy';
    const z = $('#xbatch'); if (z) z.classList.add('ready'); });
  tray.addEventListener('dragend', () => { const z = $('#xbatch'); if (z) z.classList.remove('ready', 'over'); const t = $('[data-rp="export"]'); if (t) t.classList.remove('over'); });
  // Andy's card Dec 24 17:15 (thread "Find parts of the app to unify", idea 1): songs go to Live ONLY from the orange
  // Export button on Exports (it asks first). Dropping a song on the Exports tab no longer sends it.
}
// the volume and metronome buttons sit in the song bar, just left of play/stop (Andy v21)
function lvIntoSongbar() { if (!S.lvEls) S.lvEls = [$('#lvvol'), $('#lvmet'), $('#lvchd')];  // kept by reference: a rebuilt song bar would drop them
  const tr = $('#trslot'), [v, m, c] = S.lvEls; if (!tr || !v || !m || !c) return; tr.before(v, m, c); lvShow(); }
function shellHint(h) { let el = $('#rlhint'); const ww = $('#wavewrap');
  if (!h && ww && S.tab === 'learn' && learnAllDone()) h = DONE_H;  // nothing left to learn here: say so (Andy 18:45)
  if (!h || !ww || S.tab !== 'learn') { if (el) el.remove(); for (const id of ['#rlflash']) { const x = $(id); if (x) x.remove(); } return; }
  if (!el || !el.classList.contains('bubble')) { if (el) el.remove(); el = document.createElement('div'); el.id = 'rlhint'; el.className = 'bubble'; }
  hintPlace(el);
  if (el.dataset.h !== h) { el.dataset.h = h; el.innerHTML = bubbleHtml(h); } bubblePlace(); }
// Andy 16:19 Dec 18 (thread "Move the pop-up questions into the Tests panel"): while checking, the question box sits in
// the left panel under the step it asks about (the "now" row of This song), and the "Next: … Continue / Stay" box takes
// the Checking button's place. Without the steps list (no panel room) they fall back to floating over the waveform.
function hintPlace(el) { const s = S.tab === 'learn' && $('#rptop .scsong'), ww = $('#wavewrap');
  if (s) { const cur = s.querySelector('.scrow.cur'); el.classList.add('inpanel');
    if (cur) { if (el.previousElementSibling !== cur) { cur.after(el); requestAnimationFrame(() => el.scrollIntoView({ block: 'nearest' })); } } else if (el.parentElement !== s || el.nextElementSibling) s.append(el); return; }
  el.classList.remove('inpanel'); if (ww && el.parentElement !== ww) ww.append(el); }
function batchPlace(el) { const t = $('#rptop .tcheck'), ww = $('#wavewrap');
  if (t) { t.style.display = 'none'; el.classList.add('inpanel'); if (el.previousElementSibling !== t) t.after(el); requestAnimationFrame(() => el.scrollIntoView({ block: 'nearest' })); return; }
  el.classList.remove('inpanel'); if (ww && el.parentElement !== ww) ww.append(el); }
// the left panel is rebuilt from HTML: the two boxes are lifted out first and put back after
function panelBoxesKeep(top) { return ['#rlhint', '#rlbatch'].map((q) => $(q)).filter((x) => x && top.contains(x)).map((x) => (x.remove(), x)); }
function panelBoxesBack(els) { for (const x of els) { if (x.id === 'rlhint') hintPlace(x); else if (RL.batchAsk) batchPlace(x); else ($('#wavewrap') || document.body).append(x); } }
function setTab(k, init) {
  const prev = S.tab; S.tab = k; localStorage.setItem('stemapp.tab', k); document.body.dataset.tab = k;
  // Andy's grill Dec 23 05:06-05:44: Downloads, Library and Exports are each one wide list (no left panel list); Lab and
  // Check keep the left panel
  document.body.classList.toggle('wide', WIDE_TABS.includes(k) || k === 'learn');  /* Andy Dec 26: Check runs in the health pop-up, so its list is wide too */ if (typeof fitCols === 'function') requestAnimationFrame(() => fitCols());
  if (k !== 'learn') { S.panel = k; localStorage.setItem('stemapp.panel', k); }
  // leaving a panel stops a song that can't play in the next one (Andy 17:07: only songs in each panel can play)
  if (!init && prev !== k) { if (S.playing && typeof stop === 'function' && (prev === 'learn' || k === 'learn')) stop(); }
  viewList(TAB_LIST[k][0], TAB_LIST[k][1]);
  if (k === 'downloads' && typeof dlLoad === 'function') { dlRender(); dlLoad(true); }
  if (!init && prev !== k && (k === 'downloads' || prev === 'downloads') && typeof padsFold === 'function') padsFold(k === 'downloads' || localStorage.getItem('stemapp.padsFold') === '1', true);
  if (k === 'export') xvRender();
  if (k === 'home' && S.folder !== '') openFolder('');  // the Library is the whole library (Era and Genre are columns)
  if (k !== 'learn' && typeof rlHint === 'function') rlHint(null);
  renderTray(); procRender(true);
  if (!init && k !== 'learn' && S.libOnly) reloadLib();  // Check read only its test's songs
  // Andy 02:47 Dec 17: the library lists the test run's songs on Tests, so open the folder that holds them when it isn't open
  if (k === 'tests' && typeof testsShownRun === 'function') { const run = testsShownRun(), f = run && run.rels.length ? testFolder(run) : null; if (f != null && !(S.lib || []).some((d) => run.rels.includes(d.rel))) openFolder(f); else if (!init) openTopSong(); }  // audit Dec 17b: a lit row with nothing open; open it (no play)
  // audit Dec 17b: Tests may have opened a test folder, which Home's tree hides; back on Home the library returns to the folder he was in
  let backHome = false;
  if (k === 'home' && !init && S.folder != null && typeof isTestFolder === 'function' && isTestFolder(String(S.folder).split('/').pop())) { const hf = S.homeFolder ?? localStorage.getItem('stemapp.homeFolder'); if (hf != null && hf !== S.folder) { openFolder(hf); backHome = true; } }
  // audit pick 3 (Dec 25): Downloads and Exports never keep showing a song that isn't in their list (Exports said "No set
  // songs yet" over a Library song's waveform): the bottom empties, and Exports then opens its own top song
  if (!init && prev !== k && (k === 'downloads' || k === 'export')) {
    const inList = (r) => !!document.querySelector(k === 'export' ? `#xview .lrow[data-rel="${CSS.escape(r)}"]` : `[data-dlrel="${CSS.escape(r)}"]`);
    if (S.song && !inList(S.song)) closeSong();
    const top = k === 'export' && !S.song && document.querySelector('#xview .lrow[data-rel]'); if (top) openSong(top.dataset.rel); }
  if (!init && !backHome && k !== 'learn' && k !== 'tests' && k !== 'downloads' && k !== 'export') openTopSong();  // audit Dec 17b + Andy 15:21 Dec 17: never a lit row, or an empty bottom half, with nothing open
  // Learn's questions come back where he left them (Esc set them aside: railsLeave)
  if (!init && typeof rlBody === 'function') { const was = S.railsOff; S.railsOff = false; rlBody();
    if (k === 'learn') { const last = was && rlLast(); if (last && last !== S.song) rlOpen(last); else setTimeout(rlResume, 0); } }
  if (k === 'learn' && !init && !S.song && S.stepTop) openSong(S.stepTop);
  if (k === 'learn' && S.song) { const sh = (n) => { const row = rowEl(S.song); if (row) row.scrollIntoView({ block: 'nearest' }); else if (n < 20) setTimeout(() => sh(n + 1), 150); }; setTimeout(() => { sh(0); if (S.full && typeof draw === 'function') draw(); }, 0); }
  shellRender(true);
}
// Andy 15:36 Dec 18: a reload in Check reopens the song he was on; if its Bar 1 is checked by now, the next one to check
// (it opened the list's top song, a test song whose Bar 1 he had already checked)
function checkResume(last) {
  const tests = typeof testsOnly === 'function' && testsOnly(), rels = listRels();
  const open = last && rels.includes(last) && (tests ? inTestRun(last) && !testDone(last) : stepKeyOf(last) === 'answer')  // the Check queue's own rule (tests.js);
  if (open) return last;
  return (tests ? testNextRel(null) : S.stepTop || trainNextAfter(null)) || rels.find((r) => stepKeyOf(r) === 'answer') || null;
}
function openInLearn(rel) {
  setTab('learn'); setLibSel(rel);
  // the first open after a reload can come before the song list is drawn: try again until its row exists
  const go = (n = 0) => { if (n && S.song && S.song !== rel) return; const row = rowEl(rel); if (row) row.scrollIntoView({ block: 'center' }); else if (n < 20) setTimeout(() => go(n + 1), 150); };
  go(); Promise.resolve(openSong(rel, false, true)).then(() => { if (S.song === rel) go(); });
}
function topClick(e) {
  if (e.target.closest('#volbtn')) { if (S.pvVol > 0) { S.volBefore = S.pvVol; lvSet('pvVol', 0); } else lvSet('pvVol', S.volBefore || 80); return; }
  if (e.target.closest('#metbtn')) { toggleClick(); lvShow(); }
  if (e.target.closest('#chdbtn')) { chordSndToggle(); lvShow(); }
}
function lvSet(k, v) {
  S[k] = v; localStorage.setItem('stemapp.' + k, String(v));
  if (k === 'pvVol') { if (S.pv && S.pv.a) S.pv.a.volume = v / 100; if (S.outG) S.outG.gain.value = v / 100; }
  if (k === 'pvClick') { S.clickVol = v; localStorage.setItem('stemapp.clickVol', String(v)); }
  if (k === 'chordVol') pianoLevel();
  document.querySelectorAll(`[data-lv="${k}"]`).forEach((x) => { x.value = v; });
  lvShow();
}
function lvShow() { const tb = $('#topbar'); if (!tb) return;
  for (const inp of (S.lvEls ? S.lvEls.flatMap((x) => [...x.querySelectorAll('[data-shlv]')]) : document.querySelectorAll('[data-shlv]'))) { const v = S[inp.dataset.shlv]; if (+inp.value !== v) inp.value = v; inp.closest('.lvpop').querySelector('.lvv').textContent = v; }
  const vb = S.lvEls ? S.lvEls[0].querySelector('#volbtn') : $('#volbtn'); if (vb) { const m = !S.pvVol; vb.innerHTML = m ? ICON.mute : ICON.vol; vb.classList.toggle('off', m); vb.title = m ? 'Muted\nClick: sound back on' : `Volume ${S.pvVol}\nClick: mute`; }
  const mb = S.lvEls ? S.lvEls[1].querySelector('#metbtn') : $('#metbtn'); if (mb) { mb.classList.toggle('on', !!S.click); mb.setAttribute('aria-pressed', String(!!S.click)); mb.title = `Metronome ${S.click ? 'on' : 'off'} (K)\nLevel ${S.pvClick}`; }
  const cb = S.lvEls ? S.lvEls[2].querySelector('#chdbtn') : $('#chdbtn'); if (cb) { cb.classList.toggle('on', !!S.chordSnd); cb.setAttribute('aria-pressed', String(!!S.chordSnd)); cb.title = `Chord sound ${S.chordSnd ? 'on' : 'off'}\nLevel ${S.chordVol}\n⌥Space: play the chord at the play line`; } }

// ---------- the path, from the watched folder down ----------
function crumbsHome() {
  const cr = $('#crumbs'); if (!cr || !S.tree) return;
  const home = homeRel(), cur = S.folder || '', under = !home || cur === home || cur.startsWith(home + '/');
  const base = under ? home : '', parts = cur && cur !== base ? cur.slice(base ? base.length + 1 : 0).split('/') : [];
  const homeName = home ? home.split('/').pop() : (S.rootName || '').split('/').pop() || 'Music Stems';
  const crumbs = [[homeName, base]].concat(parts.map((p, i) => [p, (base ? base + '/' : '') + parts.slice(0, i + 1).join('/')]));
  const kids = (S.tree || []).filter((f) => f.rel !== cur && (cur ? f.rel.startsWith(cur + '/') : f.rel) && !f.rel.slice(cur ? cur.length + 1 : 0).includes('/'));
  cr.innerHTML = crumbs.map(([n, rel], i) => `<button data-rel="${esc(rel)}" class="${i === crumbs.length - 1 ? 'cur' : ''}">${esc(n)}</button>${i < crumbs.length - 1 ? '<span class="csep">›</span>' : ''}`).join('')
    + (kids.length ? `<span class="cdrop"><button id="cdropbtn" aria-label="Subfolders" title="Open a subfolder" aria-expanded="false">${ic('down', 14)}</button><span id="cdmenu" role="menu">${kids.map((f) => `<button data-rel="${esc(f.rel)}" role="menuitem">${esc(f.name)}</button>`).join('')}</span></span>` : '');
}
document.addEventListener('click', (e) => { const b = e.target.closest('#cdropbtn'); const m = $('#cdmenu'); if (b && m) { const on = !m.classList.contains('open'); m.classList.toggle('open', on); b.setAttribute('aria-expanded', String(on)); e.stopPropagation(); return; } if (m && !e.target.closest('#cdmenu')) m.classList.remove('open'); }, true);

// ---------- the one bar ----------
// Learn: the song bar is shaped into it (padlock + name left, transport/key/feel centred, counts right).
// Home and Export: the same bar, playing the picked row (Home: finished songs, Export: the batch).
// Andy 16:43 Dec 17: the Song rack and waveform share one header bar; the song's save icon (padlock / Set tag) and its
// name sit on its left end, over the pads. Kept by reference: rkRender rebuilds the rack's strip, buildTrack the song bar.
// Andy 17:35 Dec 24: clicking the song's name in the waveform header jumps the Library list to that song's row
// Bug scan Dec 24 evening #2 + #4: a song not in the Library yet (a Downloads song still on its way) lights up in Downloads
// instead, and a song the search or the Status menu hides says so instead of doing nothing
function flashRow(row) { row.scrollIntoView({ block: 'center' }); row.classList.remove('lflash'); void row.offsetWidth; row.classList.add('lflash'); setTimeout(() => row.classList.remove('lflash'), 1400); }
document.addEventListener('click', (e) => { const n = e.target.closest && e.target.closest('#rksong .nm, #songbar .nm'); if (!n || !S.song) return;
  const inLib = S.tab === 'learn' || !!libItem(S.song);
  if (!inLib && S.tab === 'downloads') { const r = document.querySelector(`[data-dlrel="${CSS.escape(S.song)}"]`); if (r) flashRow(r.closest('.lrow') || r); else status('Not in this list yet', 3000); return; }
  if (!inLib) { status('Not in the Library yet · still on its way in Downloads', 4000); return; }
  if (S.tab === 'downloads' || S.tab === 'export') setTab('home');
  const go = (k = 0) => { const row = rowEl(S.song); if (row) flashRow(row); else if (k < 10) setTimeout(() => go(k + 1), 120); else status('Not shown in the list · the search or the Status menu hides it', 4000); };
  go(); });
function sbIntoRack() {
  const sb = $('#songbar'), lk = sb && sb.querySelector('#lockbtn'), nm = sb && sb.querySelector('.nm');
  if (lk && nm) S.sbEls = [padsFoldBtn(), lk.parentElement, nm]; else if (!sb) S.sbEls = null;
  // pads folded: the fold button, save icon and name go back to the song bar's left end (the waveform runs the full width)
  const left = S.padsFold && sb && sb.querySelector('.sbside.left'), slot = left || $('#rksong'); if (!slot) return;
  if (!S.sbEls) { slot.textContent = ''; slot.append(padsFoldBtn()); return; }
  if (S.sbEls.some((e, i) => slot.children[i] !== e)) { if (left) left.prepend(...S.sbEls); else slot.replaceChildren(...S.sbEls); }
}
// Andy 01:08 Dec 21: a button folds the pads away and the waveform runs the whole width of the window, left to right.
// The pick is remembered. ⌘⌥B toggles it too (Live's key for folding its browser).
S.padsFold = localStorage.getItem('stemapp.padsFold') === '1' || S.panel === 'downloads';
function padsFoldBtn() {
  let b = S.padsFoldEl; if (!b) { b = S.padsFoldEl = document.createElement('button'); b.id = 'padsfold'; b.className = 'tb'; b.addEventListener('click', (e) => { e.stopPropagation(); padsFold(!S.padsFold); }); }
  const t = S.padsFold ? 'Show the pads (⌘⌥B)' : 'Fold the pads away: the waveform fills the window (⌘⌥B)';
  if (b.dataset.on !== String(S.padsFold)) { b.dataset.on = String(S.padsFold); b.innerHTML = ic(S.padsFold ? 'padsout' : 'padsin', 16); b.title = t; b.setAttribute('aria-label', S.padsFold ? 'Show the pads' : 'Fold the pads'); b.setAttribute('aria-pressed', String(S.padsFold)); }
  return b;
}
function padsFoldWidth() { const rp = $('#rpanel'); if (rp) document.body.style.setProperty('--rpw', rp.offsetWidth + 'px'); }
// Andy's grill Dec 23 20:01 (Q9): on Downloads the pads always start closed; Library and Exports keep his last pick
// (a fold or unfold on Downloads isn't remembered)
function padsFold(on, nosave) {
  S.padsFold = !!on; if (!nosave && S.panel !== 'downloads') localStorage.setItem('stemapp.padsFold', on ? '1' : '0');
  padsFoldWidth(); document.body.classList.toggle('padsfold', S.padsFold); padsFoldBtn(); sbIntoRack();
  rpFit(); requestAnimationFrame(() => { sbCentre(); if (typeof draw === 'function' && S.info) draw(); });
}
addEventListener('keydown', (e) => { if (e.code === 'KeyB' && (e.metaKey || e.ctrlKey) && e.altKey && !e.shiftKey) { e.preventDefault(); padsFold(!S.padsFold); } });
// Andy 16:46 Dec 17 (bar grill Q1 + "center it from the bar counter"): the transport group is placed so the bar
// counter sits at the middle of the whole page, not of the waveform; it never slides under the song bar's left edge.
function sbCentre() {
  const sb = $('#songbar'), mid = $('#sbmid'), bc = $('#barctr'); if (!sb || !mid) return;
  if (!sb._ro && window.ResizeObserver) { sb._ro = new ResizeObserver(() => sbCentre()); sb._ro.observe(sb); }  // the pads panel's width moves the bar
  mid.style.transform = ''; const anchor = bc && bc.offsetParent ? bc : mid, a = anchor.getBoundingClientRect(), m = mid.getBoundingClientRect(), r = sb.getBoundingClientRect();
  const pad = parseFloat(getComputedStyle(sb).paddingLeft) || 0;
  let dx = innerWidth / 2 - (a.left + a.width / 2); dx = Math.max(dx, r.left + pad - m.left); dx = Math.min(dx, r.right - pad - m.right);
  if (Math.abs(dx) >= 1) mid.style.transform = `translateX(${Math.round(dx)}px)`;
  // the Tags side follows when the moved group would run into it (pads folded: "100 · 4/4Tags", walkthrough Dec 24 #3)
  const rs = sb.querySelector('.sbside.right'); if (rs) { rs.style.transform = ''; const gap = parseFloat(getComputedStyle(mid).gap) || 6, over = mid.getBoundingClientRect().right + gap - rs.getBoundingClientRect().left;
    if (over >= 1) rs.style.transform = `translateX(${Math.ceil(over)}px)`; }
}
function songBarShape() {
  const sb = $('#songbar'); if (!sb) return; sb.classList.add('ubar');
  const left = sb.querySelector('.sbside.left'), mid = $('#sbmid');
  if (left && mid && mid.parentElement === left) sb.insertBefore(mid, left.nextSibling);
  placeStat();
}
const WIDE_TABS = ['downloads', 'home', 'export', 'tests'];  // the Lab too: its numbers live in the health pop-up (Andy Dec 24)
function placeStat() { const el = S.tstatEl; if (!el) return; const host = $('#songbar'); if (host && el.parentElement !== host) host.append(el); }
function shellRender(force) {
  if (!$('#topbar')) return;
  placeStat();
  if (!S.song) { const em = $('#track > .empty'); if (em) { const dn = S.tab === 'learn' && learnAllDone(), h = dn ? `<div id="ldone">${doneHtml()}</div>` : 'Click a song to see its waveform.'; if (em.dataset.h !== h) { em.dataset.h = h; em.innerHTML = h; } } }
  if (S.tab === 'learn') { const hn = $('#rlhint'); if ((!hn || hn.dataset.h === DONE_H) && typeof rlHint === 'function') rlHint(null); }
  rpRender(force);
  if (S.panel === 'export' && S.tab === 'export') xvRender();
  // an empty Exports tab says it once, at the top: no empty rack or "Click a song" below (UI/UX Pro Max audit Dec 26, item 6)
  document.body.classList.toggle('xempty', S.panel === 'export' && S.xCount === 0 && !S.song);
}
// the right panel's header and top half (the bottom half is the song rack: rack.js)
// Andy 02:52 Dec 23: three word tabs, Downloads | Library | Exports; Andy's card 23:14 UTC Dec 26: the Lab (flask) is a
// fourth tab, always there (it was a row in the health pop-up)
// Andy 14:28 Dec 24: the three tabs are icons (tray-in arrow, shelf, tray-out arrow); the word shows on hover
function rpTabsHtml() { const t = [['downloads', 'Downloads', 'dl', '⌘1'], ['home', 'Library', 'lib', '⌘2'], ['export', 'Exports', 'exp', '⌘3'], ['tests', 'Lab', 'tests', '⌘4']];
  return t.map(([k, l, i, key]) => `<button data-rp="${k}" role="tab" aria-label="${l}" title="${l}${key ? ' (' + key + ')' : ''}${k === 'home' ? '\nClick again: pick which status comes first' : ''}">${ic(i, 16)}</button>`).join(''); }
function rpRender(force) {
  const rp = $('#rpanel'); if (!rp) return; stripRender(); const run = S.job && S.job.running, learn = S.tab === 'learn';
  const tabs = rp.querySelector('.rptabs'), th = rpTabsHtml(); if (tabs && tabs.dataset.h !== th) { tabs.dataset.h = th; tabs.innerHTML = th; if (typeof stTabDots === 'function') stTabDots(); }  // fresh tabs get their orange dots at once
  for (const b of rp.querySelectorAll('[data-rp]')) { const on = b.dataset.rp === S.panel; b.classList.toggle('on', on); b.setAttribute('aria-selected', String(on)); }
  document.body.classList.toggle('xsetopen', !!S.rpSetOpen && S.panel === 'export');  // Export settings use the left panel
  if (typeof mgRender === 'function') mgRender();  // the main button (maingo.js, Andy's grill Dec 24) replaces the corner bulb and Export arrow
  // Andy 16:59 Dec 17: on Tests the song's steps moved to the Results view over the waveform (results.js); the panel
  // keeps the test results, pinned to its bottom. While checking, the steps list stays on top as before.
  const top = $('#rptop'), body = learn ? (S.panel === 'tests' ? testsHtml() + songScoreHtml() : songScoreHtml()) :  // Andy 16:46 Dec 18: the whole test on top, this song (steps + question) at the bottom
    S.panel === 'tests' ? '' : S.panel === 'home' ? homeHtml() : S.panel === 'downloads' ? downloadsHtml() : exportHtml();
  RES.render();
  if (!force && top.dataset.h === body) return; if (top.contains(document.activeElement) && document.activeElement.matches('input')) return;  // not while he types a setting
  const kept = panelBoxesKeep(top); top.dataset.h = body; top.innerHTML = body; panelBoxesBack(kept);
}
// Andy 18:44 Dec 18 (thread "Unify the Scan, Check and Test screens"): ONE strip at the top of the left panel, on every tab,
// says what the app is doing now: "Scan is running: 3 of 6 · song" (Stop) and/or "Checking: AI tools test, song 3 of 36".
// Quiet when nothing runs. The footer keeps only notes and problems.
function stripHtml() {
  const j = S.job || {}, rows = [];
  // Andy Dec 23 (thread "Make the footer easier to read"): centred in the footer, "Scanning 3 of 6 · song", a thin ✕ stops it
  if (j.running) { const txt = jobLine(j), pct = j.total ? Math.round(100 * (j.done || 0) / j.total) : 0;
    rows.push(`<div class="strow"><span class="stx" title="${esc((j.folder ? j.folder.split('/').pop() + ' · ' : '') + (j.step || '') + ' · ' + (j.song || ''))}">${esc(txt)}</span>${j.folder && j.folder !== (S.folder || '').replace(/\/$/, '') ? `<button class="tlink" id="jobopen" data-fo="${esc(j.folder)}" title="Open the folder this run is working on">Open folder</button>` : ''}${j.kind === 'export' ? '' : j.step === 'Stopping' ? '<span class="mut">Stopping…</span>' : `<button class="stopx" data-sh="pause" title="Stop now\nUnfinished songs go back to Waiting, nothing half written\nStart picks them up" aria-label="Stop">${ICX}</button>`}<i class="stbar" style="width:${pct}%"></i></div>`); }
  if (S.tab === 'learn') { const r = S.panel === 'tests' && typeof testsShownRun === 'function' ? testsShownRun() : null;
    rows.push(`<div class="strow"><span class="stx">${S.checkMine ? 'Checking your songs' : r ? `Checking ${Math.min(r.rels.length, r.done.length + 1)} of ${r.rels.length} · ${esc(r.name)}` : 'Checking songs Scan isn’t sure of'}</span></div>`); }
  return rows.join('');
}
function stripRender() { const el = $('#rpstrip'); if (!el) return; const h = stripHtml(); if (el.dataset.h === h) return; el.dataset.h = h; el.innerHTML = h; el.hidden = !h; }
document.addEventListener('click', (e) => { const o = e.target.closest('#rpstrip #jobopen'); if (o) openFolder(o.dataset.fo); });

// ---------- Home ----------
function folderBars(rel) {  // [songs, listened, learned, exported] under a folder, from the whole tray (rules: status.js)
  const pre = rel ? rel + '/' : ''; let n = 0, sc = 0, le = 0, ex = 0;
  for (const x of S.tray || []) { if (pre && !x.rel.startsWith(pre)) continue; n++; const s = songStatus(x.rel); if (x.st === 'done') sc++; if (s.exported) ex++; if (x.st === 'done' && x.set) le++; }  // "N set" = songs with the Set button on, the same rule as the row icon (audit Dec 17b; was the Check progress, which moved with the open folder)
  const f = (S.tree || []).find((t) => t.rel === rel); let all = Math.max(n, f ? (S.fstats && S.fstats[rel] ? S.fstats[rel].n : 0) : 0);
  if (rel != null) { const kids = (S.tree || []).filter((t) => t.rel !== rel && (rel ? t.rel.startsWith(rel + '/') : t.rel) && !t.rel.slice(rel ? rel.length + 1 : 0).includes('/') && !isTestFolder(t.name));  // a folder holds at least what its subfolders hold (audit Dec 17b: R&B said 789, Old R&B alone 789)
    if (kids.length) all = Math.max(all, kids.reduce((a, k) => a + folderBars(k.rel)[0], 0)); }
  return [all || n, sc, le, ex]; }
const TREE_X = new Map();  // folder -> its subfolders shown (true) or hidden (false) by its arrow, over the usual open-path rule
function homeHtml() {  // Andy v21: the folder tree with song counts and how many are set; problems behind their count
  if (typeof folderStats === 'function') folderStats();
  const home = homeRel(), cur = S.folder || '', homeName = home ? home.split('/').pop() : (S.rootName || '').split('/').pop() || 'Music Stems';
  const kidsOf = (rel) => (S.tree || []).filter((f) => f.rel !== rel && (rel ? f.rel.startsWith(rel + '/') : f.rel) && !f.rel.slice(rel ? rel.length + 1 : 0).includes('/') && !isTestFolder(f.name));  // test folders show only on Tests (Andy 16:34 Dec 16)
  // Andy 22:33 Dec 22 (speed): the arrow shows or hides a folder's subfolders without opening (loading) it; the name opens it
  const open = (rel) => TREE_X.has(rel) ? TREE_X.get(rel) : rel === home || cur === rel || cur.startsWith(rel + '/');
  const row = (rel, name, d) => { const b = folderBars(rel), kids = kidsOf(rel), o = open(rel) && kids.length;
    return `<button class="rptr ${rel === cur ? 'cur' : ''}" data-open="${esc(rel)}" style="padding-left:${10 + d * 14}px" title="Open ${esc(name)}"><i ${kids.length ? `data-tx="${esc(rel)}" data-o="${o ? 1 : 0}" title="${o ? 'Hide' : 'Show'} the folders in ${esc(name)}"` : ''}>${kids.length ? ic(o ? 'down' : 'right', 12) : ''}</i><span class="nm">${esc(name)}</span><span class="n">${b[0].toLocaleString()}</span><span class="st ${b[2] ? 'ok' : ''}">${b[2] ? b[2].toLocaleString() + ' set' : ''}</span></button>`
      + (o ? kids.map((k) => row(k.rel, k.name, d + 1)).join('') : ''); };
  // problems, grouped by what's wrong, one fix per group (Andy 17:01)
  const g = { failed: [], damaged: [], nobeat: [] }; for (const d of S.lib || []) { const x = trayOf(d.rel), s = songState(x); if (g[s]) g[s].push(d.rel); }
  const run = S.job && S.job.running, N = g.failed.length + g.damaged.length + g.nobeat.length;
  const grp = (k, title, btn) => !g[k].length ? '' : `<div class="pgrp"><div class="pgh"><b>${title} · ${g[k].length}</b>${btn}</div>${g[k].slice(0, 8).map((r) => `<div class="pgs" data-brel="${esc(r)}" title="Double-click: open it in Check">${esc(shortName(r))}</div>`).join('')}${g[k].length > 8 ? `<div class="pgs mut">+${g[k].length - 8} more</div>` : ''}</div>`;
  const probs = `<div class="rpsub"><button class="tlink" data-sh="probs">‹ Folders</button><span style="flex:1"></span><button class="tlink" data-sh="log" title="What the last scan or export did, line by line">Scan log</button></div>${N ? grp('failed', 'Scan crashed', `<button class="tb" data-sh="retry" ${run ? 'disabled' : ''} title="Scan these songs again">Scan again</button>`)
    + grp('damaged', 'Damaged file', `<span><button class="tb" data-sh="reveal" title="Show the first one in Finder">Show in Finder</button> <button class="tb" data-sh="damaged" title="Damaged files to replace">List</button></span>`)
    + grp('nobeat', 'No steady beat', `<button class="tb" data-sh="nobeat" title="Open the first one in Check">Check it</button>`) : '<div class="hnote">No problems here.</div>'}`;
  return `<div class="rpbody">${S.showProb ? probs : '<div class="rptr rphead"><i></i><span class="nm">Folder</span><span class="n">Songs</span><span class="st"></span></div>' + row(home, homeName, 0)}</div>`;  // FOLDER heading lines folder rows up with song rows (Andy 2026-12-17)
}

// ---------- Export: the batch ----------
function batchView() { return S.batch.map((rel) => { const s = songStatus(rel); return { rel, st: s.exported ? 'exported' : s.learned ? 'ready' : 'unchecked' }; }); }
function batchGoing() { return batchView().filter((b) => b.st === 'ready' || (S.batchAll && b.st === 'unchecked')).map((b) => b.rel); }
function batchTidy() {  // the batch empties as it goes (Andy 17:00): exported songs leave it
  // an exported full song gets " (ful)" on its name, so its old path disappears from the list: that counts as gone out too
  const keep = S.batch.filter((r) => { const x = trayOf(r) || trayOf(r.replace(/(\.(flac|wav))$/i, ' (ful)$1')); return !(x && x.exported); }); if (keep.length !== S.batch.length) { S.batch = keep; saveBatch(); } }
function batchDrop(e) {
  if (S.tab !== 'export' || !e.target.closest('#xbatch')) return; e.preventDefault(); const z = $('#xbatch'); z.classList.remove('over', 'ready');
  let d; try { d = JSON.parse(e.dataTransfer.getData('text/plain') || '{}'); } catch (x) { return; } const rels = (d.batch || d.rels || []).filter((r) => !S.batch.includes(r));
  if (!rels.length) return status('Already in the batch', 1500);
  S.batch = S.batch.concat(rels); saveBatch(); S.namesKey = null; shellRender(true);
  const unc = rels.filter((r) => stepKeyOf(r) !== 'ready').length; status(`${rels.length} song${rels.length === 1 ? '' : 's'} in the batch${unc ? ` · ${unc} not checked yet` : ''}`, 2000); }
function batchNames() {  // what each song's rack will be called (Preferences > Names, the stems' rule)
  const rels = S.batch.slice(0, 60), key = JSON.stringify([rels, S.settings && [S.settings.nOrder, S.settings.nKey, S.settings.nBpm, S.settings.nOff, S.settings.nClash, S.settings.nArt]]); if (S.namesKey === key) return; S.namesKey = key; if (!rels.length) return;
  api('/api/rack/names', { rels }).then((r) => { S.names = r.names || {}; shellRender(true); }).catch(() => { S.names = {}; }); }
function rkExpLoad() { if (S.rkExp) return; S.rkExp = {}; api('/api/rack', {}).then((r) => { S.rkExp = r.export || {}; S.namesKey = null; shellRender(true); }).catch(() => {}); }
// Andy 02:56 Dec 18 (thread "Merge the app's steps into fewer"): Set sends the song to Live. No tray and no Export
// press: this tab lists the racks that went (newest first), with Undo, and sends set songs from before this change.
function sentLoad(force) { const now = Date.now(); if (!force && S.sentAt && now - S.sentAt < 4000) return; S.sentAt = now;
  api('/api/rack/sent', { prefix: S.folder || '' }).then((r) => { const k = JSON.stringify(r); if (k !== S.sentKey) { S.sentKey = k; const q0 = JSON.stringify((S.sentV || {}).queue || []); S.sentV = r; if (S.panel === 'export') shellRender(true); else if (q0 !== JSON.stringify(r.queue || []) && typeof renderTray === 'function') renderTray(); } }).catch(() => {}); }  // renderTray: the Library's Exporting status
function sentAgo(t) { return fmtDate(t * 1000); }
function unsentRels() { const V = S.sentV || {}, done = new Set([...(V.sent || []).map((x) => x.rel), ...(V.queue || [])]); return (S.lib || []).filter((d) => d.locked && !done.has(d.rel)).map((d) => d.rel); }
function exportHtml() {
  rkExpLoad(); sentLoad(); const V = S.sentV || { sent: [], queue: [] }, X = S.rkExp || {}, un = unsentRels();
  const seg = (k, opts) => `<span class="seg">${opts.map((o) => `<button data-xsv="${k}:${o}" class="${(X[k] || opts[0]) === o ? 'on' : ''}">${o}</button>`).join('')}</span>`;
  // Andy's grill Dec 23: the yellow arrow starts an export: it shows the rack settings, then asks before sending
  if (S.rpSetOpen) return `<div class="rpbody"><div class="rpset">
    <label class="rsr"><span>Folder</span><input data-xs="rackFolder" value="${esc(X.rackFolder || '')}" spellcheck="false" title="Racks go here, in the same era/genre folders as Music Stems"></label>
    <div class="rsr"><span>Live tags</span>${seg('rackTags', ['On', 'Off'])}</div>
    <div class="rsr"><span title="When a pad's part isn't in a song">Missing part</span>${seg('rackMissing', ['Empty', 'Next', 'Hide'])}</div>
    <div class="rsx"><button class="xlink" data-pref="exports">More in Settings › Exports</button></div>
    <div class="rsgo">${un.length ? `<span class="mut">Send ${un.length} set song${un.length === 1 ? '' : 's'} to Live?</span><button class="tb" data-sh="xset">Cancel</button><button class="tb go" data-sh="sendold">Send</button>` : '<span class="mut">No set songs waiting to go.</span><button class="tb" data-sh="xset">Done</button>'}</div></div></div>`;
  const wait = (x) => !x.tagged && V.tags;
  const row = (rel, when, st) => `<div class="xsrow ${S.song === rel ? 'cur' : ''}" data-brel="${esc(rel)}" title="${esc(shortName(rel))}\nClick: open it below">${st === 'q' ? `<span class="xsq">${ic('clock', 14)}</span>` : `<span class="xsa">${ICON.exp}</span>`}<span class="nm">${esc(shortName(rel))}</span><span class="mut">${esc(when)}</span></div>`;
  const rows = (V.queue || []).map((r) => row(r, 'sending…', 'q')).join('') + (V.sent || []).map((x) => row(x.rel, wait(x) ? (V.live_open ? 'tags wait: Live open' : 'tags next') : sentAgo(x.at))).join('');
  const nWait = (V.sent || []).filter(wait).length;
  return `<div class="rpbody"><div class="xshead">Sent to Live${(V.sent || []).length ? ` · ${(V.sent || []).length}` : ''}</div>
    ${rows ? `<div class="xslist">${rows}</div>` : '<div class="xsnone">Nothing sent yet. Songs only go to Live from here.</div>'}
    <p class="xsnote">Songs only go to Live when you press Send.${nWait && V.live_open ? ` Live tags go on ${nWait === 1 ? 'that rack' : `those ${nWait} racks`} once Live is closed.` : ''}</p>
    <div class="xsbtns">${un.length ? `<button class="tb" data-sh="sendold" title="Write the racks of these set songs into Live\'s folder">Send ${un.length} set song${un.length === 1 ? '' : 's'}</button>` : ''}</div></div>`;
}
// Andy's grill Dec 23: the Exports tab is one wide list (sent, sending, and set songs not sent yet), and a Library song
// dragged onto the Exports tab goes to Live at once (set songs only)
// Andy's grill Dec 23 19:26-20:03 (thread "Unify the Downloads, Library and Exports song lists"): the same list as the
// Library (songlist.js). Own block: Status, Rack name in Live, Live tags. Process order Set (not sent) > Sending > Exported.
S.xSort = null; S.xnames = {};
function xvNames(rels) {  // the rack names, 60 at a time (the server's cap), for the first 600 rows
  const miss = rels.filter((r) => !(r in S.xnames) && !(S.xnAsk || (S.xnAsk = new Set())).has(r)).slice(0, 600);
  for (let i = 0; i < miss.length; i += 60) { const part = miss.slice(i, i + 60); part.forEach((r) => S.xnAsk.add(r));
    api('/api/rack/names', { rels: part }).then((r) => { Object.assign(S.xnames, r.names || {}); xvRender(); }).catch(() => {}); } }
function xvHtml() {
  rkExpLoad(); sentLoad(); const V = S.sentV || { sent: [], queue: [] }, un = unsentRels(), c = colW();
  const nm = (rel) => { const d = libItem(rel); return d ? [d.title || d.name, d.artist || ''] : [shortName(rel), '']; };
  const tags = (x) => !x ? '' : !V.tags ? 'Live tags off' : x.tagged ? 'Live tags on' : V.live_open ? 'Live tags wait: Live is open' : 'Live tags go on next';
  // Andy's grill Dec 24 (01:57): Exports is the Library's set songs (Set > Exporting > Exported), same columns; every
  // set song shows here by itself, and the orange Export button is the one way to send them (Andy's card 17:15 Dec 24)
  const all = (V.queue || []).map((r) => ({ rel: r, st: ST.exporting, at: Date.now() / 1000 }))
    .concat((V.sent || []).map((x) => ({ rel: x.rel, st: ST.exported, at: x.at, x })), un.map((r) => ({ rel: r, st: ST.set, at: (libItem(r) || {}).mtime })));
  S.xCount = all.length; xvNames(all.map((r) => r.rel));
  const val = (r, k) => { const [t, a] = nm(r.rel); return k === 'title' ? fold(t) : k === 'artist' ? fold(a) || '~' : k === 'date' ? -(r.at || 0) : slTagVal(libItem(r.rel), r.rel, k); };
  const shown = slSort('export', all.filter((r) => srMatch(libItem(r.rel), { rel: r.rel, texts: [...nm(r.rel), r.st, S.xnames[r.rel]] })), S.xSort, val, (r) => r.st), hide = shown.length ? slHidden('export', shown) : SL_NOSCAN;
  const rows = shown.map((r) => { const [t, a] = nm(r.rel);
    return slRowHtml({ cls: `song ${S.song === r.rel ? 'cur' : ''}`, attrs: `data-brel="${esc(r.rel)}"`, tab: 'export', status: r.st,
      stTip: [r.st === ST.exported ? `Sent to Live ${sentAgo(r.at)}` : r.st === ST.set && r.at ? `Set ${fmtDate(r.at * 1000)}` : '', S.xnames[r.rel] ? `Rack in Live: ${S.xnames[r.rel]}` : '', tags(r.x)],
      rel: r.rel, play: true, title: t, artist: a, songTip: `${r.rel}\nClick: open it below`, d: libItem(r.rel), mtime: r.at,
      dateTip: r.at ? `${r.st} · ${fmtDate(r.at * 1000)}` : '' }); }).join('');
  // Andy's card 06:34 Dec 24: no bottom strip; the main button (top right) exports, the how-to shows only when the list is empty
  return `<div class="lbody slist ${slHideCls(hide)}" style="${slVars('export', c, hide)}">${slHeadHtml('export', slArrow(S.xSort), hide)}${rows || '<div class="hnote xvempty">No set songs yet. Set a song in the Library and it shows up here; the orange Export button sends it to Live.</div>'}</div>${slPickFoot('export') ? `<div class="xvfoot">${slPickFoot('export')}</div>` : ''}`;
}
function xvRender() {
  const panes = $('#panes'); if (!panes) return; let v = $('#xview');
  if (!v) { v = document.createElement('div'); v.id = 'xview'; v.setAttribute('aria-label', 'Songs sent to Live'); panes.append(v);
    slViewInit(v, 'export', () => { v.dataset.h = ''; xvRender(); });
    v.addEventListener('click', (e) => { if (S.gripUp && Date.now() - S.gripUp < 300) return;
      if (e.target.closest('[data-sthd]')) { slStCycle('export'); S.xSort = null; return xvRender(); }
      const so = e.target.closest('.lhead [data-sort]'); if (so) { S.xSort = slSortNext(S.xSort, so.dataset.sort); return xvRender(); }
      const r = e.target.closest('[data-brel]'); if (r) { openSong(r.dataset.brel); setTimeout(xvRender, 0); return; } const b = e.target.closest('[data-sh]'); if (b) shAct(b.dataset.sh); }); }
  if (S.panel !== 'export') return;
  const h = xvHtml(); if (v.dataset.h !== h) { const sc = v.querySelector('.lbody'), st = sc ? sc.scrollTop : 0, sl = sc ? sc.scrollLeft : 0; v.dataset.h = h; v.innerHTML = h; const nb = v.querySelector('.lbody'); if (nb) { nb.scrollTop = st; nb.scrollLeft = sl; } }
  if (typeof idleLine === 'function') idleLine();  // "Search N songs" counts this tab's songs
}
// "Era › Genre" from where a song sits in Music Stems (Era/Genre/Artist/Album/Song)
// Settings > Downloads > Renaming can reorder the folders, so the era is whichever of the first two looks like one
const ERA_RX = /^(\d0'?s|\d{4}'?s|Unknown( era)?)$/i;
function libEra(rel) { const p = String(rel).split('/'); return p.slice(0, 2).find((x, i) => i < p.length - 1 && ERA_RX.test(x)) || ''; }
function libGenre(rel) { const p = String(rel).split('/'); if (p.length < 2) return ''; const e = libEra(rel); if (!e) return p[0]; const i = p.indexOf(e); return i === 0 ? (p.length > 2 ? p[1] : '') : p[0]; }
function rpChange(e) { const t = e.target; if (!t.dataset || !t.dataset.xs) return;
  setRkExp(t.dataset.xs, t.value.trim(), (undone) => { batchNames(); if (undone) shellRender(true); }); }  // panels.js: saved behind, put back if it fails

// ---------- clicks ----------
async function panelClick(e) {
  const tx = e.target.closest('[data-tx]'); if (tx) { e.stopPropagation(); TREE_X.set(tx.dataset.tx, tx.dataset.o !== '1'); shellRender(true); return; }
  const op = e.target.closest('[data-open]'); if (op) { const r = op.dataset.open; for (const k of [...TREE_X.keys()]) if (r === k || r.startsWith(k + '/')) TREE_X.delete(k); return openFolder(r); }
  const pf = e.target.closest('[data-pref]'); if (pf) { S.prefSec = pf.dataset.pref; localStorage.setItem('prefSec', pf.dataset.pref); if (!S.settingsOpen) COG.onclick(pf.dataset.pref); else if (typeof showPrefSec === 'function') showPrefSec(); return; }
  const rpb = e.target.closest('[data-rp]'); if (rpb) { if (S.tab === 'learn' && rpb.dataset.rp === S.panel) return; return setTab(rpb.dataset.rp); }
  if (S.panel === 'tests' && typeof testsClick === 'function' && await testsClick(e)) return;
  const xv = e.target.closest('[data-xsv]'); if (xv) { const [k, v] = xv.dataset.xsv.split(':'); setRkExp(k, v, () => shellRender(true)); return; }
  const rm = e.target.closest('[data-xrm]'); if (rm) { S.batch = S.batch.filter((r) => r !== rm.dataset.xrm); saveBatch(); return shellRender(true); }
  const br = e.target.closest('.xbrow[data-brel], .xsrow[data-brel]'); if (br && !e.target.closest('button')) { setLibSel(br.dataset.brel); openSong(br.dataset.brel); return shellRender(true); }
  const b = e.target.closest('[data-sh]'); if (b) return shAct(b.dataset.sh);
}
document.addEventListener('click', (e) => { const b = e.target.closest('.tall [data-sh], #rlhint [data-sh], #ldone [data-sh]'); if (b) { e.stopPropagation(); shAct(b.dataset.sh); } }, true);
async function shAct(k) {
  const run = S.job && S.job.running;
  if (k === 'play') { const rel = (S.pv && S.pv.rel) || S.ubarRel; if (rel) return rowPlay(rel, 'ful'); return; }
  if (k === 'stop') { pvStop(); stop(); return shellRender(true); }
  if (k === 'scan') { if (A.inTray) { A.inTray = false; return setDrop(null); } S.startList = startRels(); S.drop = null; return ask('start'); }
  if (k === 'pause') { try { const r = await api('/api/job/stop', {}); if (!r.ok) status(r.why || 'Nothing to stop', 4000); } catch (x) { status(x.message, 4000); } return refreshTray(); }
  if (k === 'learn') return S.panel === 'tests' && typeof testsLearn === 'function' ? testsLearn() : setTab('learn');
  if (k === 'mine') { if (S.panel !== 'tests') setTab('tests'); return checkMine(); }  // Andy 23:32 Dec 18: one Check; his own songs come after the test, on the Lab tab
  if (k === 'learnoff') { checkListEnd(); S.checkMine = false; localStorage.removeItem('stemapp.checkMine'); if (typeof railsLeave === 'function' && typeof railsOn === 'function' && railsOn()) railsLeave(); return setTab(S.panel); }
  if (k === 'probs') { S.showProb = !S.showProb; return shellRender(true); }
  if (k === 'xset') { S.rpSetOpen = !S.rpSetOpen; return shellRender(true); }
  if (k === 'sendold') { const rels = unsentRels(); if (!rels.length) return; S.rpSetOpen = false; shellRender(true); try { const r = await api('/api/rack/send', { rels }); status(`Sending ${r.queued} song${r.queued === 1 ? '' : 's'} to Live…`, 3000); } catch (x) { status(x.message, 6000); } return sentLoad(true); }
  if (k === 'export') { const rels = batchGoing(); if (!rels.length || run || S.rkBusy) return;  // Andy v21: racks are the only export
    S.rkBusy = true; shellRender(true);
    try { const r = await api('/api/rack/export', { rels, settings: S.rkExp || {} }), ok = (r.done || []).map((d) => d.rel);
      S.batch = S.batch.filter((x) => !ok.includes(x)); saveBatch(); if (ok.length) S.rpSetOpen = false;  // back to the tray once racks are written
      const f = r.failed || []; status(`${ok.length} rack${ok.length === 1 ? '' : 's'} sent to Live${f.length ? ` · ${f.length} failed: ${logSong(f[0].rel).title}, ${f[0].why}` : ''}${r.note ? ' · ' + r.note : ''}`, f.length || r.note ? 9000 : 4000); }
    catch (x) { status(x.message, 7000); }
    S.rkBusy = false; return shellRender(true); }
  if (k === 'addall') { S.batch = S.batch.concat(exportRels().filter((r) => !S.batch.includes(r))); saveBatch(); S.namesKey = null; return shellRender(true); }
  if (k === 'rescan') return rescanDrive();
  if (k === 'pick') { status('Pick the folder in the Mac window…', 4000);
    try { const r = await api('/api/home/pick', {}); if (r.cancelled) return status('No change', 1200); S.watch = r; S.watchKey = null; status(`Watching ${r.home ? r.home.split('/').pop() : 'the whole library'}`, 4000); return openFolder(r.home || ''); }
    catch (x) { return status(x.message, 5000); } }
  if (k === 'retry') { const rels = (S.lib || []).map((d) => d.rel).filter((r) => songState(trayOf(r)) === 'failed').filter(startable); if (!rels.length) return status('Nothing to scan', 2000); S.startList = rels; S.drop = null; return ask('start'); }
  if (k === 'reveal') { const r = (S.lib || []).map((d) => d.rel).find((x) => songState(trayOf(x)) === 'damaged'); if (!r) return; try { await api('/api/reveal', { rel: r }); } catch (x) { status(x.message, 4000); } return; }
  if (k === 'toexport') return setTab('export');
  if (k === 'tohome') return setTab('home');
  if (k === 'log') { const l = $('#log'); l.style.display = l.style.display === 'block' ? 'none' : 'block'; l.scrollTop = 1e9; return; }
  if (k === 'damaged') { location.href = '/api/damaged.csv'; return; }
  if (k === 'nobeat') { const r = (S.lib || []).map((d) => d.rel).find((x) => songState(trayOf(x)) === 'nobeat'); if (r) openInLearn(r); return; }
}
// (Andy v21: Space plays the waveform in every mode; the old Home/Export preview bar is gone)

// ---------- Learn's bubble ----------
const DONE_H = '<span class="rldone"></span>';
function learnAllDone() { if (typeof trainRows !== 'function' || !(S.lib || []).length || S.libLoading) return false;
  if (S.song && !isSet() && typeof railsOn === 'function' && railsOn() && typeof rlQ === 'function' && rlQ()) return false;  // still asking about this song
  return !(typeof trainNextAfter === 'function' && trainNextAfter(S.song || null)); }  // and Learn has no next song to open
function doneHtml() { const go = exportRels().length;
  return `<div class="bq">Everything here is set</div><div class="bk"><span>${go ? `${go} song${go === 1 ? '' : 's'} ready to export` : 'Nothing waiting to export'}</span><span>New songs show up once scanned</span></div><div class="bf">${go ? '<button class="tb go" data-sh="toexport">Go to Export</button>' : ''}<button class="tb" data-sh="tohome">Home</button><span style="flex:1"></span></div>`; }
function bubbleHtml(h) {  // the strip's parts, laid out as the box: question, choices, fix line (hover), Next + Skip song
  if (h === DONE_H) return doneHtml();
  const d = document.createElement('div'); d.innerHTML = h;
  const q = d.querySelector('.rlhq'), ch = d.querySelector('.rlch'), fix = d.querySelector('.rlfix'), go = d.querySelector('.rlgo'), rule = d.querySelector('.rlrule');
  return `<div class="bq">${q ? q.innerHTML : ''}${fix ? `<div class="bfix">${fix.innerHTML}</div>` : ''}</div>${ch ? `<div class="bch">${ch.innerHTML}</div>` : ''}${rule ? `<div class="brule">${rule.innerHTML}</div>` : ''}<div class="bf">${go ? go.innerHTML : ''}</div>`;
}
function bubbleBeat() { if (typeof rlQ !== 'function') return null; const q = rlQ(); if (!q) return null;
  if (q.k === 'play' || q.k === 'drums' || q.k === 'done' || q.k === 'wait' || q.kind === 'none') return null;  // the play line shows where these are
  if (q.b != null) return q.b; if (q.k === 'intro' && typeof introBeat === 'function') { const ib = introBeat(); return ib != null ? ib : 0; }
  return 0; }  // Groove, tempo and key: at the Groove
// Andy 23:08 (thread "Simplify the Learn question box"): the box always sits top right of the waveform; it moves to the
// top left if it would cover the spot. Andy 23:29: no pointer line; 23:47: no dark overlay either, only the flash.
function bubbleLit() { if (typeof rlQ !== 'function' || typeof RL === 'undefined') return null; const q = rlQ(), at = bubbleBeat(); if (!q || at == null) return null;
  const bl = barLen(); if (q.kind === 'fill' && typeof rlFillNear === 'function') { const f = rlFillNear(q.b, 2 * bl); if (f) return [f.start - 0.25, f.end + 0.25]; }
  return [at - bl / 2, at + bl / 2]; }
function bubblePlace() {
  const el = $('#rlhint'), cv = $('#cv'), ww = $('#wavewrap'); if (!el || !cv || !ww || S.p0 == null || !S.span) return;
  const W = cv.clientWidth, off = cv.offsetLeft, top = cv.offsetTop, px = (b) => off + ((b - S.p0) / S.span) * W;
  const b = el.dataset.h === DONE_H ? null : bubbleBeat(), x = b == null ? null : px(b), seen = x != null && x >= off && x <= off + W;
  // Andy 05:31 Dec 18: the box docks at the bottom left of the library panel, just above the waveform's toolbar, so it
  // never covers the waveform (was top left over the waveform, Andy 06:44 Dec 17)
  const tr = $('#tray'), sb = $('#songbar'), tl = tr && tr.offsetParent ? tr.getBoundingClientRect() : null, st = sb ? sb.getBoundingClientRect() : null;
  if (el.classList.contains('inpanel')) { el.classList.remove('dock'); el.style.left = el.style.top = el.style.bottom = ''; }
  else if (tl && st) { el.classList.add('dock'); el.style.left = (tl.left + 12) + 'px'; el.style.top = 'auto'; el.style.bottom = (innerHeight - st.top + 12) + 'px'; }
  else { el.classList.remove('dock'); el.style.left = (off + 12) + 'px'; el.style.top = (top + 16) + 'px'; el.style.bottom = ''; }
  const lit = el.dataset.h === DONE_H ? null : bubbleLit();  // Andy 23:47: no dark overlay; only the flash below
  // Andy 23:44: on each new question the thing it asks about flashes 3 times: the line (The One, Intro, a part's start,
  // a warp flag) or the whole region (a fill)
  const q = typeof rlQ === 'function' ? rlQ() : null, reg = q && q.kind === 'fill' && typeof rlFillNear === 'function' ? rlFillNear(q.b, 2 * barLen()) : q && q.k === 'lane' ? { start: q.b, end: q.b1 } : null;
  let f = document.getElementById('rlflash'); if (!f) { f = document.createElement('div'); f.id = 'rlflash'; ww.append(f); }
  if (!lit || (!reg && !seen)) { f.style.display = 'none'; f.dataset.k = ''; return; }
  const a = reg ? Math.max(off, px(reg.start)) : x - 1.5, z = reg ? Math.min(off + W, px(reg.end)) : x + 1.5;
  f.style.display = ''; f.classList.toggle('reg', !!reg); f.style.left = a + 'px'; f.style.width = Math.max(3, z - a) + 'px'; f.style.top = top + 'px'; f.style.height = cv.offsetHeight + 'px';
  const k = [S.song, RL.step, RL.i, RL.review ? RL.review.i : '', q.k || q.kind].join('|');
  if (f.dataset.k !== k) { f.dataset.k = k; f.classList.remove('go'); void f.offsetWidth; f.classList.add('go'); }
}
whenReady(shellInit);


// Andy 2026-12-16 08:07: right-click a folder in the Home tree: Rescan this folder (Dec 20: only what's out of date,
// his songs kept, with an undo), Undo last rescan, Rescan drive (was in the ⋯ menu). Dec 20: and the Fix songs tools.
document.addEventListener('contextmenu', async (e) => { const row = e.target.closest && e.target.closest('#rptop .rptr[data-open]'); if (!row) return; e.preventDefault(); e.stopPropagation();
  const rel = row.dataset.open, run = S.job && S.job.running, nP = probCount();
  // Andy 08:15: the footer under the folder tree is gone; its buttons live here (Scan N new, Pause scan, problems, Change folder)
  const tail = [null, ['Refresh folders', () => rescanDrive()], ['Change folder…', () => shAct('pick')], [`Problems and scan log${nP ? ` (${nP})` : ''}`, () => { S.showProb = true; shellRender(true); }]];
  if (!rel) return showCtx((run ? [['Pause scan', () => shAct('pause')]] : []).concat(tail.slice(1)), e);
  const name = row.querySelector('.nm') ? row.querySelector('.nm').textContent : rel; let plan = null;
  try { plan = await api('/api/rescan/plan', { prefix: rel }); } catch (x) { return status(x.message, 4000); }
  const n = rescanRels(plan, false).length, nAll = rescanRels(plan, true).length, items = [];
  const nNew = rel === S.folder ? startRels().length : plan.new.length;  // the open folder counts like the old button (ticked songs, songs not listed yet)
  if (run) items.push(['Pause scan', () => shAct('pause')]); else if (nNew) items.push([`Scan ${nNew.toLocaleString()} new…`, () => scanNew(rel)]);
  items.push(run ? ['Rescan this folder (pause the scan first)', () => status('Can’t rescan · pause the scan first', 2500)] : [n ? `Rescan this folder (${n.toLocaleString()} out of date)…` : nAll ? 'Rescan this folder (all up to date)…' : 'Rescan this folder (nothing to rescan)', () => rescanFolder(rel, name, plan)]);
  items.push(...fixItems(rel));  // Fix songs, under Rescan (Andy's card 04:15 Dec 20)
  items.push(...tail);
  showCtx(items, e); }, true);
function probCount() { let n = 0; for (const d of S.lib || []) if (['failed', 'damaged', 'nobeat'].includes(songState(trayOf(d.rel)))) n++; return n; }
async function scanNew(rel) { if (S.folder !== rel) await openFolder(rel); if (S.folder !== rel) return; S.rescanList = null; S.startList = startRels(); S.drop = null; ask('start'); }
// Andy's card 07:25 Dec 20 (one smart Rescan): one pop-up that says what happens to each kind of song, then runs.
// Redoes only what's out of date (not scanned yet, scanned by an older Scan, scanned with other Scan settings); the box
// also takes the songs that are up to date. His songs (set, answered, Beats or Bar 1 checked) never change.
function rescanRels(plan, all) { return plan.new.concat(plan.older, plan.settings, all ? plan.fresh : []); }
async function rescanFolder(rel, name, plan) {
  if (!rescanRels(plan, true).length) return status(plan.kept ? `Nothing to rescan · all ${plan.kept.toLocaleString()} songs are set` : 'No songs here yet', 4000);
  let el = $('#rescanask'); if (el) el.remove(); { el = document.createElement('div'); el.id = 'rescanask'; el.className = 'waveask'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-label', 'Rescan this folder'); document.body.appendChild(el); }
  const pl = (k) => `${k.toLocaleString()} song${k === 1 ? '' : 's'}`, card = (id, t, sub, pri) => `<button class="la-card ${pri || ''}" id="${id}"><b>${t}</b><span>${sub}</span></button>`;
  const line = (k, what) => (k ? `<li><b>${pl(k)}</b> ${what}</li>` : '');
  const draw = () => { const all = !!el.dataset.all, n = rescanRels(plan, all).length;
    el.innerHTML = `<div class="la-box rs-box"><div class="la-q">Rescan <b>${esc(name)}</b>?</div><ul class="rs-list">
      ${line(plan.new.length, 'not scanned yet: scanned')}${line(plan.older.length, "scanned by an older Scan: today's Bar 1, grid, warp and markers")}
      ${line(plan.settings.length, 'scanned with other Scan settings: done again with this folder\'s settings')}
      ${!plan.new.length && !plan.older.length && !plan.settings.length ? '<li>Every song here is up to date.</li>' : ''}</ul>
      ${plan.fresh.length ? `<label class="rs-all"><input type="checkbox" id="rs-all" ${all ? 'checked' : ''}> Also redo the ${pl(plan.fresh.length)} already up to date (slower)</label>` : ''}
      <div class="rs-keep">${plan.kept ? `${pl(plan.kept)} you set, answered or checked never change${plan.kept === 1 ? 's' : ''}. ` : ''}Stems are reused. You can undo it in History.</div>
      <div class="la-b">${card('rs-go', n ? `Rescan ${pl(n)}` : 'Nothing to rescan', n ? 'Enter' : 'Tick the box to redo them', 'pri')}${card('rs-no', 'Cancel', 'Esc')}</div></div>`;
    const go = el.querySelector('#rs-go'); go.disabled = !n; (n ? go : el.querySelector('#rs-no')).focus(); };
  const close = () => el.remove();  // removed, not hidden: edit.js's Enter-to-Set waits while any .waveask exists
  const run = async () => { const rels = rescanRels(plan, !!el.dataset.all); if (!rels.length) return; close();
    if (S.folder !== rel) await openFolder(rel); if (S.folder !== rel) return;  // unsaved changes: the leave pop-up asks first
    try { await api('/api/batch', { rels, folder: rel, rescan: true }); status(`Rescanning ${pl(rels.length)}…`, 4000); undoListRefresh(); listChanged(); refreshTray(); } catch (x) { status(x.message, 5000); } };
  el.style.display = 'flex'; draw();
  el.onchange = (e) => { if (e.target.id === 'rs-all') { e.target.checked ? (el.dataset.all = '1') : delete el.dataset.all; draw(); } };
  el.onclick = (e) => { const b = e.target.closest('button'); if (b && b.id === 'rs-go') run(); else if ((b && b.id === 'rs-no') || e.target === el) close(); };
  el.dataset.keys = ''; el._keys = (e) => { if (e.key === 'Escape') { e.preventDefault(); close(); } else if (e.key === 'Enter' && !e.repeat) { e.preventDefault(); e.target.id === 'rs-no' ? close() : run(); } }; }  // hooks.js: no app shortcut under it
async function rescanSongs(rels) { if (S.job && S.job.running) return status('Can’t rescan · pause the scan first', 2500); rels = rels.filter((r) => { const x = trayOf(r); return !x || !['running', 'queued'].includes(x.st); }); if (!rels.length) return;
  const set = rels.filter((r) => (libItem(r) || {}).locked).length, one = rels.length === 1 ? shortName(rels[0]) : `${rels.length} songs`;
  if (!(await askBox(`Rescan ${esc(one)} from scratch?`, 'Rescan', 'Enter', `Grid, warp and markers are done again. Stems are reused (no splitting).${set ? `\n\n${set === rels.length && set === 1 ? 'This song is set' : `${set} of them are set`}: your markers on ${set === 1 ? 'it' : 'them'} are done again too (your answers stay saved).` : ''}\n\nYou can undo it in History.`))) return;
  if (railsOn && typeof railsOn === 'function' && railsOn() && rels.includes(S.song)) railsLeave();
  const dirs = rels.map((r) => r.split('/').slice(0, -1)); let cd = dirs[0] || []; dirs.forEach((d) => { let i = 0; while (i < cd.length && cd[i] === d[i]) i++; cd = cd.slice(0, i); });
  S.rescanFolder = cd.join('/');  // the songs' own folder: Start only runs inside one folder, without switching the library
  S.startList = S.rescanList = rels; S.rescanAll = true; S.drop = null; ask('start'); }

// ---------- Learn: the selected song's score, top right (Andy 21:44-21:51 Dec 16) ----------
// One row per Learn step, one box per guess: green = the app was right, orange = he fixed it (hover says what moved),
// grey = still to check. Lane fixes count as soon as the section is finished (drafts included).
function songScoreHtml() { const rel = S.song; if (!rel) return '<div class="scsong"><div class="trsub">Pick a song to see its score.</div></div>';
  const r = RES.of();
  const nm = songTitle(rel.split('/').pop()).replace(/\s*\((ful|drm|ton|vox)\)$/, '').replace(/ - /, ' – ');  // same name as the song bar (UI audit Dec 17)
  let h = `<div class="scsong"><div class="schd">This song</div><div class="scname" title="${esc(rel)}">${esc(nm)}</div>`;
  if (typeof tPartsAgain === 'function' && tPartsAgain()) return h + '<div class="scrow cur"><span class="scn">1</span><span class="scl">Your parts</span><span class="scv"><span class="td">now</span></span></div></div>';  // only his parts are asked
  if (!r) return h + '<div class="trsub">Loading…</div></div>';
  if (typeof tWarpOnly === 'function' && tWarpOnly() && typeof RL !== 'undefined' && RL.rel === rel) return h + warpRowsHtml(rel) + '</div>';
  const order = typeof TORDER !== 'undefined' ? TORDER : [0, 7, 2, 1, 4, 5];
  // Andy 01:59 Dec 18: one plain line per step, the same words as the song's Results view ("3 of 10 right"); the
  // one-box-per-marker detail lives only in Results (results.js)
  order.forEach((i, n) => { const st = r.steps.find((x) => x.step === i); if (!st || (i === 5 && typeof tTestSong === 'function' && tTestSong())) return; if (typeof tSkip === 'function' && tSkip(i) && !st.done && S.tstep !== i) return;  /* Andy 16:58 Dec 18 (compact panel): steps Check won't ask (warp first: only Beats + Bar 1 on test songs) aren't listed */  /* a test song has no Vocals step (Andy 05:04 Dec 18) */ const cur = S.tstep === i, cls = st.done ? 'ok' : cur ? 'cur' : st.none ? 'off' : '';
    const ok = st.boxes.filter((b) => b.s === 'ok').length, fx = st.boxes.filter((b) => b.s === 'fix').length;
    const sum = st.none ? '<span class="td">no stem</span>' : ok + fx ? `<span class="${fx ? 'fx' : 'ok'}">${ok} of ${ok + fx} right</span>` : st.done ? '<span class="ok">done</span>' : `<span class="td">${cur ? 'now' : 'to check'}</span>`;
    h += `<div class="scrow ${cls}"><span class="scn">${n + 1}</span><span class="scl">${esc(st.name === 'Start' ? 'Bar 1' : st.name)}</span><span class="scv">${sum}</span></div>`; });
  return h + '</div>'; }

// Andy's card 23:43 Dec 19: a Beats + Bar 1 check is three questions, one row each, in the order he works: the tempo,
// Bar 1, then whether the grid Bar 1 rebuilt is still on the beat at the end of the song.
const WARP_ROWS = [['count', 0, 'Tempo'], ['one', 7, 'Bar 1'], ['end', 7, 'Still on the beat at the end']];
function warpRowsHtml(rel) { const r = typeof trec === 'function' && !(typeof reviewing === 'function' && reviewing()) ? trec(rel) : { done: [] }, q = typeof rlQ === 'function' ? rlQ() : null;
  const rows = typeof tPartsToo === 'function' && tPartsToo() ? [...WARP_ROWS, ['pline', 2, 'Parts']] : WARP_ROWS;  // a round that asks Parts after Bar 1
  const at = q ? rows.findIndex(([k]) => k === q.k) : -1, si = S.tstep || 0;
  const pos = at >= 0 ? at : si === 2 ? 3 : r.done[7] ? 3 : si === 7 ? 1 : 0;
  return rows.map(([k, st, l], n) => { if (k === 'end' && typeof handOn === 'function' && handOn()) l = 'Warp onto the grid'; const done = n < pos || (st === 0 && r.done[0] && si === 7) || r.done[st === 2 ? 2 : 7], cur = !done && n === pos;
    return `<div class="scrow ${done ? 'ok' : cur ? 'cur' : ''}"><span class="scn">${n + 1}</span><span class="scl">${l}</span><span class="scv">${done ? '<span class="ok">done</span>' : `<span class="td">${cur ? 'now' : 'to check'}</span>`}</span></div>`; }).join(''); }

// Andy 23:30 Dec 17: the panel header's gear became ⋯, one menu holding the watched-folder settings and Preferences
// (it replaces the set-folder icon that sat next to it on Home, and Preferences > Folders' "Watched folders start").
// ⌘, still opens Preferences straight away.
function moreMenu(btn) {
  // Andy's grill Dec 23: every setting moved into the one Settings window; ⋯ keeps only actions
  const tk = (i) => `<span class="tk">${i ? ic(i, 12) : ''}</span>`;
  const items = [
    [`${tk('')}Settings…<span class="ky">⌘,</span>`, () => { if (!S.settingsOpen && typeof COG !== 'undefined') COG.onclick(); }],
    null,
    [`${tk('')}Refresh folders`, () => rescanDrive()],
    [`${tk('')}Check later…`, () => checkLaterMenu(btn)]];
  const r = btn.getBoundingClientRect(), m = $('#ctx'); showCtx(items, { clientX: r.left, clientY: r.bottom + 4 }); m.style.left = Math.max(4, r.right - m.offsetWidth) + 'px';  // opens under ⋯, right edges lined up
}
// Andy 23:46 Dec 23: songs he flagged "Check later" (highlight + right-click > Flag as…), newest first; a click opens one
async function checkLaterMenu(btn) {
  const r = await api('/api/check-later', undefined, true).catch(() => ({ songs: [] })), songs = r.songs || [];
  const items = songs.length ? [['Check later', null], ...songs.slice(0, 30).map((x) => [esc(x.name) + (x.spots.length > 1 ? ` <span class="mut">${x.spots.length} spots</span>` : ''), () => openSong(x.rel)])]
    : [['Nothing flagged Check later yet', null]];
  const b = btn.getBoundingClientRect(), m = $('#ctx'); showCtx(items, { clientX: b.left, clientY: b.bottom + 4 }); m.style.left = Math.max(4, b.right - m.offsetWidth) + 'px'; }
let moreWasOpen = false;  // a second click on ⋯ closes its menu (the pointerdown that closes menus runs first)
document.addEventListener('pointerdown', (e) => { if (e.target.closest && e.target.closest('#rppref')) moreWasOpen = $('#ctx').style.display === 'block'; }, true);
document.addEventListener('click', (e) => { const b = e.target.closest && e.target.closest('#rppref'); if (!b) return; if (moreWasOpen) { moreWasOpen = false; $('#ctx').style.display = 'none'; return; } moreMenu(b); });
addEventListener('keydown', (e) => { if (e.key === ',' && (e.metaKey || e.ctrlKey) && !e.altKey && typeof COG !== 'undefined') { e.preventDefault(); COG.onclick(); } });
// The search box sits dead centre of the window (Andy, Dec 24 2026, thread "Balance the app's layout and search bar":
// he picked the centred mock over lining it up with the Song · Artist column). The top bar starts right of the
// left panel, so the box is measured against the whole window, and kept clear of the tabs on the left.
const SEARCH_W = 380, SEARCH_W_CHIPS = 560;  // app.css #tleft #lsearch width; wider while it holds chips, still centred (search.js, Dec 25)
let searchAlignQ = 0;
function alignSearch() {
  searchAlignQ = 0; const tl = $('#tleft'); if (!tl || !tl.offsetParent) { setTimeout(alignSearchSoon, 200); return; }  // top bar not laid out yet
  const base = tl.offsetParent.getBoundingClientRect().left, mid = document.documentElement.getBoundingClientRect().width / 2;
  const w = S.lchips && S.lchips.length ? SEARCH_W_CHIPS : SEARCH_W, sx = Math.round(Math.max(8, mid - w / 2 - base)) + 'px';  // only touch the box when it moves
  if (!tl.classList.contains('centred')) tl.classList.add('centred');
  if (tl.style.getPropertyValue('--sx') !== sx) tl.style.setProperty('--sx', sx);
  if (tl.style.getPropertyValue('--sw') !== w + 'px') tl.style.setProperty('--sw', w + 'px');
}
const alignSearchSoon = () => { if (!searchAlignQ) searchAlignQ = requestAnimationFrame(alignSearch); };
addEventListener('resize', alignSearchSoon);
new ResizeObserver(alignSearchSoon).observe(document.body);
{ const tb = $('#topbar'); if (tb) new ResizeObserver(alignSearchSoon).observe(tb); }  // the top bar moves when the left panel changes width
alignSearchSoon();

// ---------- Tab key in screen order (UI/UX Pro Max audit Dec 26, item 3) ----------
// The left column (tabs, fold + Set, pads) comes first in the page, so Tab went tabs > fold + Set > search > list > song
// bar. Tab now walks the window as it looks: tabs, top bar, song list, fold + Set, song bar, pads, waveform, footer.
// Inside each area the page order stands; only the jump from one area to the next is steered.
const TAB_AREAS = ['#rphd', '#topbar', '#lib', '#rksong', '#songbar', '#rpbot', '#track', '#footbar'];
const tabArea = (el) => { for (let x = el; x && x !== document.body; x = x.parentElement) { const i = TAB_AREAS.findIndex((s) => x.matches(s)); if (i >= 0) return i; } return -1; };
const tabbable = (el) => el.tabIndex >= 0 && !el.disabled && !el.closest('[hidden],[inert]') && el.getClientRects().length > 0 && getComputedStyle(el).visibility === 'visible';
function tabStops(i) { const box = $(TAB_AREAS[i]); if (!box) return [];
  return [...box.querySelectorAll('a[href],button,input,select,textarea,[tabindex]')].filter((el) => tabArea(el) === i && tabbable(el)); }
document.addEventListener('keydown', (e) => {
  if (e.key !== 'Tab' || e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey || S.settingsOpen) return;
  const a = document.activeElement, i = a ? tabArea(a) : -1; if (i < 0) return;
  const here = tabStops(i), back = e.shiftKey; if (here.length && here[back ? 0 : here.length - 1] !== a) return;  // not the area's edge: the page order stands
  for (let j = i + (back ? -1 : 1); j >= 0 && j < TAB_AREAS.length; j += back ? -1 : 1) {
    const s = tabStops(j); if (s.length) { e.preventDefault(); s[back ? s.length - 1 : 0].focus(); return; } }
});
// keyboard mode: set by Tab, cleared by the mouse. The search box and the waveform show the white ring only then, so a
// click or Space never draws it (Andy Dec 18 21:31) but Tab always shows where you are (UI/UX Pro Max audit Dec 26, item 4)
addEventListener('keydown', (e) => { if (e.key === 'Tab') document.body.classList.add('kbd'); }, true);
addEventListener('pointerdown', () => document.body.classList.remove('kbd'), true);
