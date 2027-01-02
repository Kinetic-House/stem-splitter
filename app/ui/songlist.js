// ---------- One song list for Downloads, Library and Exports ----------
// Andy's grill Dec 24 00:56-02:16 UTC (thread "Design a look for Ableton tag values"), replacing the Dec 23 own blocks:
// - ONE set of columns on every tab; the tabs only filter the songs:
//   Status | ▶ | Song · Artist | BPM  Key  Chords  Genre  Drums  Time | Date Modified
// - Status is pinned left, Song · Artist hugs it, the tag block (everything that ends up a Live tag) sits in the
//   middle of the list, Date Modified is pinned right. No shaded block, no Era / Vocals / Progress / Quality /
//   Soulseek folder / Rack name columns (Era stays a Live tag; the rest is in the Status words or on hover).
// - Tags look like Live tags: small grey boxes. Key, each part's chords and Genre get a coloured edge (DESIGN.md §1):
//   major keys blue, minor keys red; chords one box per part in that part's colour (names, numbers on hover);
//   Genre in its soft colour. BPM and Drums plain boxes, Time plain words.
// - Sharps and flats are drawn with real music signs (Bravura Text); what's stored, named or tagged keeps # and b.
// - The Status heading still brings one status to the top per click (Dec 23); every heading sorts and resizes.
const SL_GAP = 6;        // .lrow column-gap
const SL_PICK = 6;       // the picked mark at the row's left
const SL_PLAY_W = 28;    // the ▶ column (its 20 px button centred, clear of the song name: Andy Dec 24)
const SL_SONG_MIN = 200; // Song · Artist never gets narrower than this
const SL_LEFT = ['status', 'tick', 'scan', 'test'];  // scan: Lab only (tests.js scanCellHtml)
const SL_TAGS = ['bpm', 'key', 'chords', 'genre', 'drums', 'feel', 'sure'];  // sure: Library only, how sure Scan is of one part (Andy Jan 1 2027)
const SL_LOOK_HIDES = ['status', 'scan', 'test', 'date', ...SL_TAGS];  // a Lab checklist (tests.js lookRun) shows only tick, song and What to look for
const SL_HEAD = { status: 'Status', tick: '', look: 'What to look for', scan: 'Scan', test: 'Test', bpm: 'BPM', key: 'Key', feel: 'Time', chords: 'Chords', drums: 'Drums', genre: 'Genre', date: 'Date Modified' };
const SL_TIP = { tick: 'Checked\nClick: sort by it', look: 'What to look for in each song\nHover a row: all of it', test: 'Test\nWhich Check test the song is part of', bpm: 'Live tag Tempo', key: 'Live tag Key\nBlue major, red minor', chords: 'Live tags Chords and Chord names\nOne box per part, in the part’s colour\nHover a box: its chords\nScroll sideways: see more\nRight-click: switch what the row shows',
  genre: 'Live tag Genre', drums: 'Live tag Groove', feel: 'Live tag Time', date: 'Date modified\nThe song’s last change: downloaded, filed, scanned, set or exported\nHover a date: which' };
// The status words of the Library and Exports lists, in one place (Dec 24 architecture review idea 2): libStatus
// (tray.js), the Exports list (shell.js), the main button (maingo.js) and the status menu all use these.
const ST = { ready: 'Ready', notScanned: 'Not scanned', oldScan: 'Old scan', set: 'Set', exporting: 'Exporting', exported: 'Exported', problem: 'Problem' };
// One look per status word, on all three tabs (Andy's grill Dec 24 19:47-20:30, thread "Unify the status words and
// colours", docs/DESIGN.md §37):
//   wait = orange: your move, the tab's orange button does it (Filed in R&B, Needs a genre, Not scanned, Set on Exports…)
//   busy = the app is at work: the word fills grey to white over the step's usual time and pulses (holds at 95%)
//   done = finished, nothing to do: a green icon and no word (Set ✓, Exported ↑)
//   bad  = rose: a broken file;   everything else plain grey
// Hovering says what the song waits on (first line), then its details (Andy 20:11). Clicking a word does nothing:
// only the orange button runs steps (Andy's card 20:26).
const ST_BUSY_S = { Downloading: 90, 'Waiting in line': 30, Splitting: 150, Exporting: 20 };  // usual seconds per song
const ST_DONE_IC = { Set: 'check', Exported: 'exp' };
const ST_BAD = new Set(['Damaged', 'Couldn’t file', ST.problem]);
const ST_WAIT = { downloads: ['Filing is off', 'Needs a genre', 'Not lossless'], home: [ST.notScanned, ST.oldScan], export: [ST.set] };
function stLook(tab, word) { tab = slTab(tab);
  if (ST_BAD.has(word)) return 'bad';
  if (ST_WAIT[tab].includes(word) || (tab === 'downloads' && /^Filed\b/.test(word))) return 'wait';
  if (ST_BUSY_S[word]) return 'busy';
  if (ST_DONE_IC[word] && !(tab === 'export' && word === ST.set)) return 'done';
  return 'plain'; }
// what the song waits on: the first line of its hover
const ST_SAYS = { Downloading: 'Soulseek is downloading it', 'Waiting in line': 'The app files it next', Splitting: 'The app is splitting it',
  'Filing is off': 'Waiting for you: turn on File downloads in Settings', 'Needs a genre': 'Waiting for you: pick a genre',
  'Not lossless': 'Waiting for you: find a lossless copy', Damaged: 'Broken file: get a new copy', 'Couldn’t file': 'Couldn’t file it',
  [ST.notScanned]: 'Waiting for you: press Scan', [ST.oldScan]: 'Waiting for you: press Rescan', [ST.ready]: 'Scanned · Check it when you like',
  [ST.exporting]: 'The app is sending it to Live', [ST.exported]: 'Exported · in Live, nothing to do', [ST.problem]: 'Problem: open it to see what’s wrong' };
function stSays(tab, word) { tab = slTab(tab);
  if (word === ST.set) return tab === 'export' ? 'Waiting for you: press Export' : 'Set · finished, nothing to do';
  if (/^Filed\b/.test(word)) return 'Waiting for you: press Split and scan';
  return ST_SAYS[word] || word; }
const stSeen = new Map();  // song|word -> when this page first saw it busy: the fill runs from there
// a fresh row starts its fill where the song really is (set here, not in the row's html, so the lists don't redraw for it)
function stFillSync() { for (const e of document.querySelectorAll('.stfill:not([data-on])')) { const t = stSeen.get(e.dataset.stk) || Date.now();
  e.style.animationDelay = `-${((Date.now() - t) / 1000).toFixed(1)}s, 0s`; e.dataset.on = '1'; } }
// an orange dot on a tab whose list has songs waiting on you (Andy's card 20:24 Dec 24)
function stTabWaits(tab) {
  if (tab === 'downloads') return ((S.dl && S.dl.rows) || []).some((r) => typeof dlWord === 'function' && stLook('downloads', dlWord(r)) === 'wait');
  if (tab === 'home') return (S.lib || []).some((d) => !d.locked && (d.unscanned || d.oldscan) && stLook('home', libStatus(d)) === 'wait');
  if (tab === 'export') return typeof unsentRels === 'function' && unsentRels().length > 0;
  return false; }
function stTabDots() { for (const b of document.querySelectorAll('.rptabs [data-rp]')) { const on = stTabWaits(b.dataset.rp), d = b.querySelector('.tabdot');
  if (on && !d) b.insertAdjacentHTML('beforeend', '<i class="tabdot" aria-hidden="true"></i>'); else if (!on && d) d.remove();
  const l = b.getAttribute('aria-label').replace(/ · songs wait for you$/, ''); b.setAttribute('aria-label', on ? `${l} · songs wait for you` : l); } }
setInterval(stFillSync, 250); setInterval(stTabDots, 2000);
// Scan's quiet "not sure" mark (Andy's card Dec 27 23:22 UTC, DESIGN.md §37): a small grey ? after Ready on a song where
// Scan's two listens disagreed. It asks nothing (grey, never orange, no tab dot); the hover says why.
const stUnsureTip = (why) => `Scan wasn’t sure of the tempo or Bar 1: ${why}\nNothing to do unless it sounds off`;
function stCellHtml(tab, word, details, rel, unsure) {
  const look = stLook(tab, word), q = unsure && look === 'plain';
  const tip = [stSays(tab, word), q ? stUnsureTip(unsure) : '', ...(details || [])].filter(Boolean).join('\n');
  let inner = esc(word) + (q ? '<i class="st-q" aria-hidden="true">?</i><span class="sr"> · Scan wasn’t sure</span>' : '');
  if (look === 'done') inner = `${ic(ST_DONE_IC[word], 16)}<span class="sr">${esc(word)}</span>`;
  else if (look === 'busy') { const k = `${rel || ''}|${word}`; if (!stSeen.has(k)) stSeen.set(k, Date.now());
    inner = `<span class="stfill" data-stk="${esc(k)}" style="--stdur:${ST_BUSY_S[word]}s">${esc(word)}</span>`; }
  return `<span class="c-status st-${word.toLowerCase().replace(/[^a-z]+/g, '-')} st-${look}" title="${esc(tip)}">${inner}</span>`; }
// process order per tab (Problem last). Downloads' order comes from the server with its rows (downloads.STATUS).
const SL_ORDER = { home: [ST.ready, ST.notScanned, ST.oldScan, ST.set, ST.exporting, ST.exported, ST.problem], export: [ST.set, ST.exporting, ST.exported] };
const slOrder = (tab) => tab === 'downloads' ? ((S.dl && S.dl.statuses) || []) : SL_ORDER[tab] || [];
const slTab = (t) => (t === 'downloads' || t === 'export' ? t : 'home');
const slShown = (ks, hidden) => ks.filter((k) => !hidden.includes(k));
// the tag block's width, gaps included
function slTagsW(c, hidden = []) { const ks = slShown(SL_TAGS, hidden); return ks.reduce((n, k) => n + c[k], 0) + SL_GAP * Math.max(0, ks.length - 1); }
// everything left of Song · Artist (pick mark, Status, Scan, ▶), with the gap after each
function slLeftW(c, hidden = []) { return SL_PICK + SL_GAP + slShown(SL_LEFT, hidden).reduce((n, k) => n + c[k] + SL_GAP, 0) + SL_PLAY_W + SL_GAP; }
// grid columns: pick | Status [Scan] | ▶ | Song (wide enough that the tag block's middle is the list's middle) | tags | spare | Date
// Chords grows by half of the list's spare width past the first 400 px (Andy's audit pick 1, Dec 25): on the big monitor
// it shows more part boxes instead of leaving a gap before Date Modified, while the M1 window keeps nearly today's widths. Song · Artist gives up half of that, so the tag block stays centred.
function slCols(tab, c, hidden = []) {
  if (!hidden.includes('look')) return `${SL_PICK}px ${c.tick}px ${SL_PLAY_W}px clamp(${SL_SONG_MIN}px,30%,420px) minmax(0,1fr) 0px`;  // the checklist: the text gets the room
  const ch = !hidden.includes('chords'), xtra = `max(0px,(100% - ${slMinW(tab, c, hidden) + 400}px) * 0.5)`;
  const song = `max(${SL_SONG_MIN}px,calc(50% - ${Math.round(slLeftW(c, hidden) + SL_GAP + slTagsW(c, hidden) / 2)}px${ch ? ` - ${xtra} / 2` : ''}))`;
  return [SL_PICK + 'px'].concat(slShown(SL_LEFT, hidden).map((k) => c[k] + 'px'), [SL_PLAY_W + 'px', song], slShown(SL_TAGS, hidden).map((k) => k === 'chords' ? `calc(${c[k]}px + ${xtra})` : c[k] + 'px'),
    ['minmax(0,1fr)'], hidden.includes('date') ? [] : [c.date + 'px']).join(' ');
}
function slMinW(tab, c, hidden = []) { if (!hidden.includes('look')) return 13 + SL_PICK + c.tick + SL_PLAY_W + SL_SONG_MIN * 2 + SL_GAP * 5;
  return 13 + slLeftW(c, hidden) + SL_SONG_MIN + SL_GAP + slTagsW(c, hidden) + SL_GAP * 2 + (hidden.includes('date') ? 0 : c.date); }
const SL_NOSCAN = ['tick', 'scan', 'test', 'look', 'sure'];  // Downloads and Exports have no Lab columns
// Downloads and Exports also hide a tag column that's empty for every song in the list, as the Library does (tray.js
// fitCols): songs not split yet have no BPM, key, chords, groove or time (UI/UX Pro Max audit Dec 26, item 5)
const SL_HAS = { bpm: (d) => !!(d && d.bpm), key: (d) => !!(d && d.key), chords: (d) => !!(d && (d.chords || (d.cparts || []).length)), drums: (d) => !!(d && d.drums),
  feel: (d, rel) => { const x = typeof trayOf === 'function' && rel ? trayOf(rel) : null; return !!(x && x.time); } };
S.slHide = {};
function slHidden(tab, rows) { const h = SL_NOSCAN.concat(Object.keys(SL_HAS).filter((k) => !rows.some((r) => SL_HAS[k](libItem(r.rel), r.rel)))); S.slHide[tab] = h; return h; }
const slHideCls = (h) => h.map((k) => 'h-' + k).join(' ');
function slVars(tab, c, hidden) { return `--cols:${slCols(tab, c, hidden)};--minw:${slMinW(tab, c, hidden)}px`; }
// Status heading: "Status" in process order, or "Status: Set" while that status is on top
S.stTop = JSON.parse(localStorage.getItem('stemapp.stTop') || '{}');
function slStTop(tab) { const t = S.stTop[slTab(tab)]; return slOrder(slTab(tab)).includes(t) ? t : ''; }
function slStCycle(tab) { const o = slOrder(slTab(tab)).slice(1), i = o.indexOf(slStTop(tab)); S.stTop[slTab(tab)] = i + 1 < o.length ? o[i + 1] : '';  // the first step is on top already
  localStorage.setItem('stemapp.stTop', JSON.stringify(S.stTop)); }
// right-click the Status heading: a menu of every status on this tab; pick one to bring it to the top (Andy Dec 24)
function slStPick(tab, st) { S.stTop[slTab(tab)] = st; localStorage.setItem('stemapp.stTop', JSON.stringify(S.stTop));
  if (tab === 'downloads') { S.dlSort = null; return dlRender(); }
  if (tab === 'export') { S.xSort = null; return xvRender(); }
  S.lsort = null; S.trayKey = null; listChanged(); renderTray(); }
function slStMenu(tab, e) { const o = slOrder(tab), top = slStTop(tab), mark = (on) => on ? '✓ ' : '&nbsp;&nbsp;&nbsp;';
  showCtx([['Statuses · pick one to show first', null], ...o.map((s) => [mark(s === top || (!top && s === o[0])) + esc(s), () => {
    if (tab === 'home' && S.panel !== 'home') setTab('home');  // open the Library (the same call a tab click makes), then show that status first
    slStPick(tab, s === o[0] ? '' : s); }])], e); }
const slTabOf = () => slTab(S.panel);  // a Status heading belongs to the list on show: the open tab's
document.addEventListener('contextmenu', (e) => { const h = e.target.closest && e.target.closest('[data-sthd]'); if (!h) return; e.preventDefault(); e.stopPropagation(); slStMenu(slTabOf(h), e); }, true);
// the status menu opens when he clicks the Library tab while it is already open (audit pick 10, Andy Dec 25: "do 10-17";
// it used to open on a 0.5 s hover, Dec 24, and dropped over the song names whenever the mouse rested there)
let slStWasHome = false, slStWasOpen = false;
document.addEventListener('pointerdown', (e) => { slStWasHome = !!(e.target.closest && e.target.closest('[data-rp="home"]')) && S.tab === 'home'; slStWasOpen = slStWasHome && $('#ctx').style.display === 'block'; }, true);
document.addEventListener('click', (e) => { const h = e.target.closest && e.target.closest('[data-rp="home"]'); if (!h || !slStWasHome) return; slStWasHome = false;
  if (slStWasOpen || $('#ctx').style.display === 'block') { $('#ctx').style.display = 'none'; return; }
  const r = h.getBoundingClientRect(); setTimeout(() => slStMenu('home', { clientX: r.left, clientY: r.bottom + 2 }), 0); });
// Chords column: swipe sideways (or Shift + wheel) with the mouse over it and every row's chords slide together; up/down still scrolls the list (Andy Dec 24)
S.chScroll = 0;
document.addEventListener('scroll', (e) => { const el = e.target; if (!el || !el.classList || !el.classList.contains('c-chords') || el.scrollLeft === S.chScroll) return;
  S.chScroll = el.scrollLeft; slChSync(); }, true);
function slChSync() { document.querySelectorAll('.lrow:not(.lhead)>.c-chords').forEach((c) => { if (c.scrollLeft !== S.chScroll) c.scrollLeft = S.chScroll; }); }
new MutationObserver(() => { if (S.chScroll) slChSync(); }).observe(document.body, { childList: true, subtree: true });  // rows drawn while scrolling the list start at the same place
// rank of a status in the list: the picked status first, then process order
function slStRank(tab, st) { const o = slOrder(slTab(tab)), top = slStTop(tab), i = o.indexOf(st); return st === top ? -1 : i < 0 ? o.length : i; }
// header cells: ar(k) = the sort arrow for column k; every column is drawn, a hidden one is hidden by the list's h-<key> class
function slHeadHtml(tab, ar, hidden = []) {
  const top = slStTop(tab), grip = (k) => `<i class="colgrip" data-col="${k}" title="Drag: resize"></i>`;
  const hd = (k) => k === 'status'
    ? `<span class="c-status sthd" data-sthd="1" style="position:relative" title="Status${top ? `: ${esc(top)} on top` : ''}\nClick: bring the next status to the top">${top ? `<b>${esc(top)}</b> ${ic('up', 10)}` : 'Status'}${grip('status')}</span>`
    : k === 'sure' ? sureHeadHtml(ar, grip)
    : `<span class="c-${k}" data-sort="${k}"${k === 'chords' ? ' data-chhd="1"' : ''} style="position:relative" title="${esc(SL_TIP[k] || '')}">${SL_HEAD[k]}${ar(k)}${k === 'tick' || k === 'look' ? '' : grip(k)}</span>`;
  return `<div class="lrow lhead"><span></span>${SL_LEFT.map(hd).join('')}<span class="pvh" title="Play"></span><span class="c-song"><span data-sort="title" class="sh2">Song${ar('title')}</span> · <span data-sort="artist" class="sh2">Artist${ar('artist')}</span></span>${SL_TAGS.map(hd).join('')}${hd('look')}<span class="c-spare"></span><span class="c-date" data-sort="date" style="position:relative" title="${esc(SL_TIP.date)}">${SL_HEAD.date}${ar('date')}</span></div>`;
}
// a sort arrow like the Library's (Date: first click = newest first)
function slArrow(sort) { return (k) => sort && sort[0] === k ? ((sort[1] > 0) !== (k === 'date') ? ' ' + ic('up', 10) : ' ' + ic('down', 10)) : ''; }
function slSortNext(sort, k) { return sort && sort[0] === k ? (sort[1] > 0 ? [k, -1] : null) : [k, 1]; }
// sort rows: a picked column wins; otherwise status (picked one on top, then process order), list order kept within
// Sort index (Andy Dec 25 "add indexes ... every column we sort by"): each row's sort value is worked out ONCE per sort
// and kept beside the row, instead of again inside every comparison (~50,000 for 4,000 songs). Ties keep list order.
function slCmp(va, vb) { return typeof va === 'number' && typeof vb === 'number' ? va - vb : String(va).localeCompare(String(vb)); }
function slKeyed(rows, val, dir = 1) { return rows.map((r, i) => [val(r), i, r]).sort((a, b) => slCmp(a[0], b[0]) * dir || a[1] - b[1]).map((p) => p[2]); }
function slSort(tab, rows, sort, val, status) {
  if (sort) { const [k, dir] = sort; return slKeyed(rows, (r) => val(r, k), dir); }
  return slKeyed(rows, (r) => slStRank(tab, status(r)) + (r.unsure && !r.locked ? 0.5 : 0));  // within a status, the songs Scan wasn't sure of come after the ones it was
}
// a tag column's sort value from a Library song (d) or just its place in Music Stems (rel)
function slTagVal(d, rel, k) { const x = typeof trayOf === 'function' ? trayOf(rel) : null;
  return k === 'bpm' ? (d && d.bpm ? +d.bpm : 1e9) : k === 'key' ? (d && d.key) || '~' : k === 'chords' ? (d && (d.chords || '')) || '~' : k === 'drums' ? (d && d.drums) || '~'
    : k === 'feel' ? (x && x.time) || '~' : k === 'genre' ? libGenre(rel || '') || '~' : ''; }
// ---------- keys and chords: one spelling for search, real music signs on screen ----------
// Andy 01:10 Dec 24: typing b or # still finds the song in the app (Bbm finds A#m) and in Live (tags keep # and b)
const SL_PC = { C: 0, 'C#': 1, Db: 1, D: 2, 'D#': 3, Eb: 3, E: 4, Fb: 4, 'E#': 5, F: 5, 'F#': 6, Gb: 6, G: 7, 'G#': 8, Ab: 8, A: 9, 'A#': 10, Bb: 10, B: 11, Cb: 11, 'B#': 0 };
// "bbm" / "a#m" / "Bb" -> one spelling ("a#m", "a#"); anything else unchanged
function keyFold(w) { const m = /^([a-g])([#b]?)(m?)$/i.exec(String(w || '')); if (!m) return String(w || '').toLowerCase();
  const pc = SL_PC[m[1].toUpperCase() + m[2]]; return pc == null ? String(w).toLowerCase() : ['c', 'c#', 'd', 'd#', 'e', 'f', 'f#', 'g', 'g#', 'a', 'a#', 'b'][pc] + m[3].toLowerCase(); }
// escaped text with ♯ / ♭ music signs: "A#m" -> A♯m, "Bb" -> B♭, numbers "b6" -> ♭6
function musicHtml(t) { return esc(String(t || '')).replace(/([A-G])#/g, '$1<span class="sg">\u266F</span>').replace(/([A-G])b(?![a-z])/g, '$1<span class="sg">\u266D</span>')
  .replace(/(^|[\s(-])b(?=\d)/g, '$1<span class="sg">\u266D</span>')
  .replace(/(\d)b(?=\d)/g, '$1<span class="sg">\u266D</span>').replace(/#(?=\d)/g, '<span class="sg">\u266F</span>'); }  // 7b9, 7#9 inside a chord (Dec 24)
// a part with more than 4 chords folds to its first progression (the loop before it repeats, else the first 4) + "…"; hover keeps the whole list (Andy Dec 24)
const SL_FOLD = 4;
function chordCap(t) { const s = String(t || ''), j = /\s/.test(s) ? ' ' : '-', a = s.split(/\s+|-/).filter(Boolean);
  if (a.length <= SL_FOLD) return s;
  let n = SL_FOLD; for (let p = 2; p * 2 <= a.length && p <= 8; p++) if (a.slice(0, p).every((c, i) => c === a[p + i])) { n = p; break; }
  return a.slice(0, n).join(j) + '\u2026'; }
// what a chord box shows on the row: simple (Cm, D), specific (Cdim, Dsus4, Fmaj7) or numbers (1-b6-b7); right-click the Chords heading to switch (Andy Dec 24)
const SL_CHMODES = [['simple', 'Simple chords: Cm, D'], ['specific', 'Specific chords: Cdim, Dsus4, Fmaj7'], ['numbers', 'Numbers: 1-\u266D6-\u266D7']];
S.chMode = localStorage.getItem('stemapp.chordMode') || 'simple'; if (!SL_CHMODES.some((m) => m[0] === S.chMode)) S.chMode = 'simple';
// "A#m7b5/E" -> "A#m", "Dsus4" -> "D", "Cmaj7" -> "C": root plus m when the triad is minor or smaller
const chordSimple = (c) => { const m = /^([A-G][#b]?)(.*?)(?:\/[A-G][#b]?)?$/.exec(c); if (!m) return c; return m[1] + (/^(m(?!aj)|dim)/.test(m[2]) ? 'm' : ''); };
const chordRow = (names, num) => S.chMode === 'numbers' && num ? num : S.chMode === 'simple' ? String(names || '').split(/\s+/).filter(Boolean).map(chordSimple).join(' ') : names;
function slChMenu(e) { showCtx([['Chords column shows', null], ...SL_CHMODES.map(([k, t]) => [(S.chMode === k ? '\u2713 ' : '&nbsp;&nbsp;&nbsp;') + esc(t), () => { S.chMode = k; localStorage.setItem('stemapp.chordMode', k);
  S.trayKey = null; if (typeof listChanged === 'function') listChanged(); renderTray(); if (typeof dlRender === 'function') dlRender(); if (typeof xvRender === 'function') xvRender(); }])], e); }
document.addEventListener('contextmenu', (e) => { const h = e.target.closest && e.target.closest('[data-chhd]'); if (!h) return; e.preventDefault(); e.stopPropagation(); slChMenu(e); }, true);
// hover a chord box: a small card, 4 chords to a row, each number exactly under its chord (Andy Dec 24)
const SL_DEG = ['1', 'b2', '2', 'b3', '3', '4', 'b5', '5', 'b6', '6', 'b7', '7'];
// a little piano under each chord: its notes lit, root position, two octaves from C (bass of a slash chord lit too)
const SL_IV = { '': [0, 4, 7], m: [0, 3, 7], dim: [0, 3, 6], aug: [0, 4, 8], sus2: [0, 2, 7], sus4: [0, 5, 7], sus: [0, 5, 7], 6: [0, 4, 7, 9], m6: [0, 3, 7, 9], 7: [0, 4, 7, 10], maj7: [0, 4, 7, 11], m7: [0, 3, 7, 10],
  mmaj7: [0, 3, 7, 11], m7b5: [0, 3, 6, 10], dim7: [0, 3, 6, 9], '7sus4': [0, 5, 7, 10], 9: [0, 4, 7, 10, 14], maj9: [0, 4, 7, 11, 14], m9: [0, 3, 7, 10, 14], add9: [0, 4, 7, 14] };
// any other chord spelled out: 9ths, 11ths, 13ths, altered notes (7#9, 7b9, 7#11, 7b13), add9/add11, 6/9 (walkthrough Dec 24 #5)
function chordIv(q) { if (SL_IV[q]) return SL_IV[q]; let r = String(q || '');
  const iv = new Set([0]), minor = /^(m(?!aj)|min|-)/.test(r), dim = /^dim|^°/.test(r), aug = /^(aug|\+)/.test(r);
  r = r.replace(/^(min|m(?!aj)|-|dim|°|aug|\+)/, '');
  const sus = /sus2/.test(r) ? 2 : /sus4?/.test(r) ? 5 : 0;
  if (sus) iv.add(sus); else iv.add(minor || dim ? 3 : 4);
  iv.add(dim || /b5/.test(r) ? 6 : aug || /#5/.test(r) ? 8 : 7);
  const ext = (r.match(/(?:maj|M|Δ)?(13|11|9|7)/) || [])[1], maj7 = /(maj|M|Δ)(7|9|11|13)/.test(r);
  if (ext && !/add/.test(r.slice(0, r.indexOf(ext))) && !/6\/?9/.test(r)) { iv.add(dim && ext === '7' ? 9 : maj7 ? 11 : 10); if (+ext >= 9) iv.add(14); if (ext === '11' || (ext === '13' && minor)) iv.add(17); if (+ext >= 13) iv.add(21); }  // a 13th leaves the 11th out (it clashes with the 3rd)
  if (/6/.test(r) && !/13|b6|#6/.test(r)) iv.add(9);
  if (/add9|6\/?9/.test(r)) iv.add(14); if (/add11|add4/.test(r)) iv.add(17);
  for (const [alt, n] of [['b9', 13], ['#9', 15], ['#11', 18], ['b13', 20]]) if (r.includes(alt)) { iv.add(n); if (alt.endsWith('9')) iv.delete(14); if (alt.endsWith('11')) iv.delete(17); if (alt.endsWith('13')) iv.delete(21); }
  if (/^5$/.test(r)) { iv.delete(3); iv.delete(4); }
  return /^[0-9a-zA-Z#b+°Δ\-/]*$/.test(q) ? [...iv] : null; }
function chordKeys(c) { const m = /^([A-G][#b]?)([^/]*)(?:\/([A-G][#b]?))?$/.exec(c || ''), iv = m && chordIv(m[2]); if (!iv || SL_PC[m[1]] == null) return null;
  const on = new Set(iv.map((i) => { let n = SL_PC[m[1]] + i; return n > 23 ? n - 12 : n; })); if (m[3] && SL_PC[m[3]] != null) on.add(SL_PC[m[3]]); return on; }
function pianoSvg(on) { const W = [0, 2, 4, 5, 7, 9, 11], kw = 6, h = 26; let w = '', k = '';
  for (let o = 0; o < 2; o++) { W.forEach((pc, i) => { w += `<rect class="${on.has(o * 12 + pc) ? 'on' : 'wk'}" x="${(o * 7 + i) * kw}" y="0" width="${kw}" height="${h}"/>`; });
    [[1, 0], [3, 1], [6, 3], [8, 4], [10, 5]].forEach(([pc, wi]) => { k += `<rect class="${on.has(o * 12 + pc) ? 'on bk' : 'bk'}" x="${(o * 7 + wi) * kw + kw * .66}" y="0" width="${kw * .62}" height="${h * .6}"/>`; }); }
  return `<svg class="chp" width="${14 * kw}" height="${h}" viewBox="0 0 ${14 * kw} ${h}">${w}${k}</svg>`; }
// Roman numeral from the song key: lower case for minor and diminished chords (Andy Dec 24: "roman numeral on top")
const SL_ROM = { 1: 'I', b2: '\u266DII', 2: 'II', b3: '\u266DIII', 3: 'III', 4: 'IV', b5: '\u266DV', 5: 'V', b6: '\u266DVI', 6: 'VI', b7: '\u266DVII', 7: 'VII' };
function chordRoman(c, key) { const r = /^([A-G][#b]?)([^/]*)/.exec(c || ''), k = /^([A-G][#b]?)/.exec(key || ''); if (!r || !k || SL_PC[r[1]] == null || SL_PC[k[1]] == null) return '';
  let n = SL_ROM[SL_DEG[((SL_PC[r[1]] - SL_PC[k[1]]) % 12 + 12) % 12]]; const q = r[2];
  if (/^(m(?!aj)|dim)/.test(q)) n = n.replace(/[IV]+$/, (x) => x.toLowerCase());
  return n + (/^dim/.test(q) ? '\u00B0' : /^m7b5/.test(q) ? '\u00F8' : /^aug/.test(q) ? '+' : ''); }
function slCardHtml(c) { const cs = String(c.c || '').split(/\s+/).filter(Boolean);
  return `<div class="cht">${c.n ? `<span${c.t ? ` style="color:${c.t}"` : ''}>${esc(c.n)}</span>` : ''}${c.n && c.k ? ' \u00B7 ' : ''}${c.k ? musicHtml(c.k) : ''}</div><div class="chg">${cs.map((x) => { const on = chordKeys(x);
    return `<span class="chc"><i>${esc(chordRoman(x, c.k))}</i><b>${musicHtml(x)}</b>${on ? pianoSvg(on) : ''}</span>`; }).join('')}</div>`; }
let slCard = null;
function slCardHide() { if (slCard) { slCard.remove(); slCard = null; } }
document.addEventListener('mouseover', (e) => { const b = e.target.closest && e.target.closest('.c-chords .tg[data-card]'); if (!b) return; if (b.contains(e.relatedTarget)) return; slCardHide();
  let c; try { c = JSON.parse(b.dataset.card); } catch (_) { return; }
  slCard = document.createElement('div'); slCard.className = 'chcard'; slCard.innerHTML = slCardHtml(c); document.body.appendChild(slCard);
  const r = b.getBoundingClientRect(), w = slCard.offsetWidth, h = slCard.offsetHeight;
  slCard.style.left = Math.max(4, Math.min(r.left, innerWidth - w - 4)) + 'px'; slCard.style.top = (r.bottom + 6 + h > innerHeight ? Math.max(4, r.top - h - 6) : r.bottom + 6) + 'px'; });
document.addEventListener('mouseout', (e) => { const b = e.target.closest && e.target.closest('.c-chords .tg[data-card]'); if (b && !b.contains(e.relatedTarget)) slCardHide(); });
document.addEventListener('scroll', slCardHide, true); document.addEventListener('contextmenu', slCardHide, true);
// ---------- how sure Scan is (Andy's cards Jan 1 2027, thread "Sort songs by Scan's confidence", DESIGN.md §42) ----------
// One column, one part of Scan at a time: its heading opens a menu of the parts, picking one sorts by it, least sure on
// top. Percents are Scan's own numbers (engine.sureness). Songs he set or checked, and songs with no number, are blank
// and stay last either way. Tempo and Bar 1 share one number: the second listen judges both at once.
const SURE = { beat: ['Tempo + Bar 1', 'Bar 1', 'How likely the count is right. Where Scan’s two listens agree, the 1 was on the right beat in 94 of 100 songs you checked, and on your exact Bar 1 in about 2 of 3'],
  warp: ['Warp', 'Warp', 'How many beats have a drum hit under them'], key: ['Key', 'Key', 'How sure the key listener is'],
  parts: ['Sections', 'Sections', 'How sure the sections listener is of the names it gave. From 73% about 3 bars in 4 are right, below that about half'] };
const SURE_LOW = 60;  // under this the number is drawn brighter
S.surePart = localStorage.getItem('stemapp.surePart');
const surePart = () => SURE[S.surePart] ? S.surePart : 'beat';
const sureOf = (d) => { const v = d && !d.locked && d.sure ? d.sure[surePart()] : null; return v == null ? null : v; };
const sureVal = (d, dir) => { const v = sureOf(d); return v == null ? dir * 1e9 : v; };  // no number: last, whichever way it's sorted
function sureCellHtml(d) { const v = sureOf(d); if (v == null) return '<span class="c-sure"></span>';
  return `<span class="c-sure${v < SURE_LOW ? ' low' : ''}" title="${esc(`${SURE[surePart()][0]}: Scan is ${v}% sure\n${SURE[surePart()][2]}`)}">${v}%</span>`; }
function sureHeadHtml(ar, grip) { const on = S.lsort && S.lsort[0] === 'sure';
  return `<span class="c-sure" style="position:relative" title="How sure Scan is\nClick: pick a part and sort by it"><button class="surehd" data-surehd="1" aria-haspopup="menu">Sure: ${SURE[surePart()][1]}${on ? ar('sure') : ' ' + ic('down', 10)}</button>${grip('sure')}</span>`; }
function sureSort(part, dir) { S.surePart = part; localStorage.setItem('stemapp.surePart', part); S.lsort = ['sure', dir]; S.trayKey = null; listChanged(); renderTray();
  const b = document.querySelector('#tray .lbody'); if (b) { b.scrollTop = 0; libShift(true); } }
function sureMenu(at) { const on = S.lsort && S.lsort[0] === 'sure', dir = on ? S.lsort[1] : 1, mark = (x) => x ? '✓ ' : '&nbsp;&nbsp;&nbsp;';
  const r = at.getBoundingClientRect();
  showCtx([['Sort by how sure Scan is of', null], ...Object.keys(SURE).map((k) => [mark(on && k === surePart()) + SURE[k][0], () => sureSort(k, dir)]), null,
    [mark(on && dir > 0) + 'Least sure first', () => sureSort(surePart(), 1)], [mark(on && dir < 0) + 'Most sure first', () => sureSort(surePart(), -1)]], { clientX: r.left, clientY: r.bottom + 2 }); }
let sureWasOpen = false;  // a second click on the heading closes its menu (the pointerdown that closes menus runs first, as on ⋯)
document.addEventListener('pointerdown', (e) => { const h = e.target.closest && e.target.closest('[data-surehd]'); sureWasOpen = !!h && $('#ctx').style.display === 'block'; }, true);
document.addEventListener('click', (e) => { const h = e.target.closest && e.target.closest('[data-surehd]'); if (!h) return; e.stopPropagation(); if (S.gripUp && Date.now() - S.gripUp < 300) return;
  if (sureWasOpen) { sureWasOpen = false; $('#ctx').style.display = 'none'; return; } sureMenu(h); }, true);
// Enter or Space on the heading opens it, and never reaches the open song (this file loads before the players' keys)
addEventListener('keydown', (e) => { const h = (e.key === 'Enter' || e.key === ' ') && e.target.closest && e.target.closest('[data-surehd]'); if (!h) return;
  e.preventDefault(); e.stopImmediatePropagation(); if (!e.repeat) { sureMenu(h); const b = $('#ctx button'); if (b) b.focus(); } }, true);
// ---------- tag boxes (DESIGN.md §1: --tag-*, --key-*, --genre-*, --part-*) ----------
const SL_GENRE = [[/garage/, 'garage'], [/r&b|rnb|soul|motown|funk|gospel/, 'rnb'], [/hip ?hop|rap/, 'hiphop'], [/electronic|house|techno|dance|disco/, 'electronic'],
  [/rock|indie|punk|metal/, 'rock'], [/world|reggae|latin|afro|brazil/, 'world'], [/pop/, 'pop']];
function genreTok(g) { const f = fold(g); const hit = SL_GENRE.find(([rx]) => rx.test(f)); return hit ? `var(--genre-${hit[1]})` : ''; }
function partTok(name) { const n = String(name || '').toLowerCase().replace(/[\s\d]+$/, ''); const k = /^pre/.test(n) ? 'pre' : /^post/.test(n) ? 'post' : /^inst/.test(n) ? 'instrumental' : n;
  return ['intro', 'verse', 'pre', 'chorus', 'post', 'bridge', 'instrumental', 'outro'].includes(k) ? `var(--part-${k})` : ''; }
const tagBox = (html, edge, tip, card) => `<span class="tg${edge ? ' edge' : ''}"${edge ? ` style="--edge:${edge}"` : ''}${tip ? ` title="${esc(tip)}"` : ''}${card ? ` data-card="${esc(JSON.stringify(card))}"` : ''}>${html}</span>`;
// the six tag cells of a song; d = its Library row (null for a download that isn't in the Library yet)
function slTagsHtml(d, rel) { const x = typeof trayOf === 'function' && rel ? trayOf(rel) : null, g = rel ? libGenre(rel) : '';
  const more = d ? (d.keys || []).filter((k) => k && k !== d.key) : [];
  const key = d && d.key ? tagBox(musicHtml(d.key), /m$/.test(d.key) ? 'var(--key-minor)' : 'var(--key-major)', more.length ? `Changes key: ${[d.key].concat(more).join(' → ')}` : (/m$/.test(d.key) ? 'Minor key' : 'Major key')) : '';
  const parts = d && (d.cparts || []).length ? d.cparts : null;
  const num = (t) => String(t || '').replace(/b(?=\d)/g, '\u266D');
  const chords = parts ? parts.map((p) => tagBox(musicHtml(chordCap(chordRow(p.c, p.num))), partTok(p.n), '', { n: p.n || '', c: p.c || '', k: d.key || '', t: partTok(p.n) })).join('')
    : d && d.chords ? tagBox(musicHtml(chordCap(chordRow(d.chords, ''))), '', '', { n: d.family || '', c: d.chords, k: d.key || '' }) : '';
  const time = (x && x.feel === 'nobeat' ? FEELS.nobeat : x && x.time) || '';
  return `<span class="c-bpm">${d && d.bpm ? tagBox(String(Math.round(+d.bpm))) : ''}</span><span class="c-key">${key}</span>`
    + `<span class="c-chords">${chords}</span><span class="c-genre">${g ? tagBox(esc(g), genreTok(g)) : ''}</span>`
    + `<span class="c-drums">${d && d.drums ? tagBox(esc(d.drums)) : ''}</span><span class="c-feel" title="Time signature">${esc(time)}</span>${sureCellHtml(d)}`; }
// the ▶ button: always there; lit on the row under the mouse; a pause sign on the song that's playing (Andy 02:16 Dec 24)
const slPlayHtml = (rel, title) => rel ? `<button class="pvplay" data-pvplay="${esc(rel)}" aria-label="Play ${esc(title || '')}" title="Play from Bar 1\nClick again, Space or Esc: stop">${ic('play', 10)}${ic('pause', 10)}</button>` : '';
// audit pick 2 (Dec 25): a name too long for the column ends in "…" and the hover box gives it in full
// Live / Alt cut (Andy Dec 27, app/cuts.py): a small tag right after the song's name; "?" = a guess from its length or a crowd
const cutHtml = (c) => c && c.label ? ` <span class="tg cut" title="${esc(`${c.sure ? '' : 'Maybe '}${c.kind === 'live' ? 'live version' : 'alternate cut'}\n${c.why}`.replace(/^./, (x) => x.toUpperCase()))}">${esc(c.label)}${c.sure ? '' : '?'}</span>` : '';
// right-click a song: say what it is; his answer wins over the app's and stays with the file
function cutMenu(rel) { const rels = S.ticked && S.ticked.has(rel) ? [...S.ticked] : [rel], c = (libItem(rel) || {}).cut, now = c ? c.kind : null, tk = (on) => on ? '✓ ' : '&nbsp;&nbsp;&nbsp;';
  return [[rels.length > 1 ? `These ${rels.length} songs are a…` : 'This song is a…', null], ...[[null, 'Studio version'], ['live', 'Live version'], ['alt', 'Alternate cut']].map(([k, t]) => [tk(rels.length === 1 && k === now && (!c || c.sure)) + t, () => cutSet(rels, k)]), null]; }
async function cutSet(rels, kind) { const items = rels.map(libItem).filter(Boolean), before = items.map((d) => d.cut), put = (d, c) => { d.cut = c; if (typeof SR_ENT !== 'undefined') SR_ENT.delete(d); };
  const show = () => { S.srVocab = null; S.trayKey = null; renderTray(); };
  return optimistic('cut:' + rels.join('|'), 'What the song is', () => { items.forEach((d) => put(d, kind ? { kind, sure: true, why: 'You marked it', label: kind === 'live' ? 'Live' : 'Alt cut', by: 'andy' } : null)); show(); },
    async () => { for (const rel of rels) await api0('/api/song/cut', { rel, kind }); return {}; }, () => { items.forEach((d, i) => put(d, before[i])); show(); }); }
const slSongHtml = (title, artist, tip, cut) => `<span class="c-song" title="${esc(tip || [title, artist].filter(Boolean).join(' · '))}"><b>${esc(title || '')}</b>${cutHtml(cut)}${artist ? `<span class="sart"> · ${esc(artist)}</span>` : ''}</span>`;
// one whole row for Downloads and Exports (the Library builds its own in tray.js libRowHtml, same cells)
function slRowHtml(o) {
  return `<div class="lrow ${o.cls || ''} ${o.rel && typeof pvNow === 'function' && pvNow() === o.rel ? 'pvrow' : ''} ${o.rel && slPicked(o.tab).has(o.rel) ? 'picked' : ''}" ${o.attrs || ''}${o.rel ? ` data-pvrow="${esc(o.rel)}"` : ''}><span class="pkmark" aria-hidden="true"></span>`
    + stCellHtml(o.tab, o.status, o.stTip, o.rel).replace('class="c-status ', `class="c-status ${o.stCls || ''} `)
    + `<span class="pvc">${o.play ? slPlayHtml(o.rel, o.title) : ''}</span>${slSongHtml(o.title, o.artist, o.songTip, o.cut || (o.d && o.d.cut))}${slTagsHtml(o.d, o.rel)}`
    + `<span class="c-spare"></span><span class="c-date"${o.dateTip ? ` title="${esc(o.dateTip)}"` : ''}>${esc(finderDate(o.mtime))}</span></div>`; }
function slCount() { return S.panel === 'downloads' ? ((S.dl || {}).rows || []).length || null : S.panel === 'export' ? S.xCount ?? null : null; }
// the Library row of a song (Downloads and Exports read their tags from it)
function libItem(rel) { if (S.libMapOf !== S.lib) { S.libMapOf = S.lib; S.libMap = Object.fromEntries((S.lib || []).map((d) => [d.rel, d])); } return rel ? (S.libMap || {})[rel] || null : null; }
// Shift-click = every song from the last one clicked to this one, Cmd/Ctrl-click = add or remove one, like Finder (Andy Dec 26).
// Downloads and Exports each keep their own picked songs; the count shows in the footer.
function slPicked(tab) { return (S.slPick || (S.slPick = {}))[tab] || (S.slPick[tab] = new Set()); }
function slPickFoot(tab) { const n = slPicked(tab).size; return n ? `<span class="slpick mut">${n.toLocaleString()} song${n === 1 ? '' : 's'} picked · <button class="xlink" data-slclear="${tab}">clear</button></span>` : ''; }
function slPickInit(el, tab, rerender) {
  el.addEventListener('mousedown', (e) => { if (e.shiftKey && e.target.closest('.lrow[data-pvrow]')) e.preventDefault(); }, true);
  el.addEventListener('click', (e) => {
    const c = e.target.closest('[data-slclear]'); if (c) { slPicked(tab).clear(); e.stopImmediatePropagation(); return rerender(); }
    const r = e.target.closest('.lrow[data-pvrow]'); if (!r || !(e.shiftKey || e.metaKey || e.ctrlKey) || e.target.closest('input,button,.colgrip')) return;
    e.stopImmediatePropagation(); e.preventDefault(); const rel = r.dataset.pvrow, pk = slPicked(tab), list = [...el.querySelectorAll('.lrow[data-pvrow]')].map((x) => x.dataset.pvrow);
    if (e.shiftKey) { const a = list.indexOf(S.slAnchor && S.slAnchor[tab] || rel), b = list.indexOf(rel); for (let i = Math.min(a < 0 ? b : a, b); i <= Math.max(a < 0 ? b : a, b); i++) pk.add(list[i]); }
    else { if (pk.has(rel)) pk.delete(rel); else pk.add(rel); (S.slAnchor || (S.slAnchor = {}))[tab] = rel; }
    rerender(); }, true);
  el.addEventListener('click', (e) => { const r = e.target.closest('.lrow[data-pvrow]'); if (r && !(e.shiftKey || e.metaKey || e.ctrlKey)) (S.slAnchor || (S.slAnchor = {}))[tab] = r.dataset.pvrow; }, true);
  addEventListener('keydown', (e) => { if (e.key !== 'Escape' || e.defaultPrevented || S.panel !== tab || !slPicked(tab).size || document.querySelector('.modal.open') || e.target.matches('input,textarea,select')) return; slPicked(tab).clear(); rerender(); });
}
// Downloads and Exports: drag a heading edge to resize (the Library has its own in tray.js), click to sort
function slViewInit(el, tab, rerender) {
  slPickInit(el, tab, rerender);
  el.addEventListener('pointerdown', (e) => {
    const g = e.target.closest('.colgrip'); if (!g) return; e.preventDefault(); e.stopPropagation();
    const k = g.dataset.col, x0 = e.clientX, w0 = colW()[k], body = el.querySelector('.lbody');
    const mv = (m) => { S.colW[k] = Math.max(30, Math.min(800, w0 + m.clientX - x0)); if (body) body.style.cssText = slVars(tab, colW(), S.slHide[tab] || SL_NOSCAN); };
    const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); localStorage.setItem('colW2', JSON.stringify(S.colW)); S.gripUp = Date.now(); rerender(); };
    addEventListener('pointermove', mv); addEventListener('pointerup', up);
  });
  // the ▶ on Downloads and Exports rows (the Library's is in playback.js)
  el.addEventListener('click', (e) => { const b = e.target.closest('.pvplay[data-pvplay]'); if (!b || typeof pvPlay !== 'function') return; e.stopImmediatePropagation(); const rel = b.dataset.pvplay;
    if (pvNow() === rel && (S.playing || !S.pv.a.paused)) { pvStop(); stop(); return; } if (tab !== 'downloads') return rowPlay(rel, 'ful');
    const row = b.closest('[data-dlrel]'); if (row) return rowPlay(rel, 'ful', true); pvPlay(rel, 'ful'); }, true);  // a Downloads song that can't open yet only previews
}
