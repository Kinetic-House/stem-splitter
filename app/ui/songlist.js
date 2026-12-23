// ---------- One song list look for Downloads, Library and Exports ----------
// Andy's grill Dec 23 19:26-20:03 UTC (thread "Unify the Downloads, Library and Exports song lists"):
// - Every tab: [the tab's own block] | ▶ | Song · Artist | Era | Genre | Date Modified.
// - The own block sits at the far left, Status first, and is the SAME WIDTH on every tab, so the song name never jumps
//   sideways when he switches tabs. The block has its own shade, no line or heading (Andy's pick: the shade his
//   mock showed, grey-750 on the list's grey-800, like Live's track headers).
//   Library: Status, BPM, Key, Time, Chords, Drums, Vocals (Instruments on hover of the song).
//   Downloads: Status, Progress, Quality, Soulseek folder. Exports: Status, Rack name in Live, Live tags.
// - No status buttons row. The list is in process order (earliest step on top, Problem last); each click on the Status
//   heading brings the next status to the top ("Status: Processing"), the rest stay in process order below.
// - Every heading sorts on click and resizes by dragging its edge, on every tab (one saved set of widths).
const SL_BLOCK_W = 540;  // the own block, gaps included (px)
const SL_GAP = 6;        // .lrow column-gap
const SL_OWN = {
  home: ['status', 'scan', 'bpm', 'key', 'feel', 'chords', 'drums', 'vocals'],
  downloads: ['status', 'prog', 'qual', 'from'],
  export: ['status', 'rack', 'tags'],
};
const SL_SHARED = ['era', 'genre', 'date'];
const SL_HEAD = { status: 'Status', scan: 'Scan', bpm: 'BPM', key: 'Key', feel: 'Time', chords: 'Chords', drums: 'Drums', vocals: 'Vocals',
  prog: 'Progress', qual: 'Quality', from: 'Soulseek folder', rack: 'Rack name in Live', tags: 'Live tags', era: 'Era', genre: 'Genre', date: 'Date Modified' };
const SL_TIP = { prog: 'What happens to it next', qual: 'Bit depth and sample rate. Orange: not really lossless', from: 'The folder Soulseek put it in',
  rack: 'What the rack is called in Live', tags: 'Live tags on the rack: on, or waiting (Live has to be closed)' };
// process order per tab (Problem last)
const SL_ORDER = { home: ['Ready', 'Set', 'Exported', 'Problem'], downloads: ['Downloading', 'Processing', 'Completed', 'Problem'], export: ['Set', 'Sending', 'Exported'] };
const slTab = (t) => (t === 'downloads' || t === 'export' ? t : 'home');
// the own block's widths: each column keeps its saved width, the last one takes what is left so the block adds up
function slBlock(tab, c, hidden = []) {
  const ks = SL_OWN[slTab(tab)].filter((k) => !hidden.includes(k)); if (!ks.length) return [];
  const fixed = ks.slice(0, -1).map((k) => [k, c[k]]), used = fixed.reduce((n, [, w]) => n + w + SL_GAP, 0);
  return fixed.concat([[ks[ks.length - 1], Math.max(40, SL_BLOCK_W - used)]]);
}
function slBlockW(tab, c, hidden) { const b = slBlock(tab, c, hidden); return b.reduce((n, [, w]) => n + w, 0) + SL_GAP * Math.max(0, b.length - 1); }
const SL_PLAY_W = 30;
// grid columns: pick mark | block | ▶ | Song · Artist | Era | Genre | Date | spare
function slCols(tab, c, hidden = []) {
  return ['6px'].concat(slBlock(tab, c, hidden).map(([, w]) => w + 'px'), [SL_PLAY_W + 'px', `minmax(${Math.min(200, c.song)}px,${c.song}px)`],
    SL_SHARED.filter((k) => !hidden.includes(k)).map((k) => c[k] + 'px'), ['minmax(0,1fr)']).join(' ');
}
// where the shade ends: row padding (5) + pick mark (6) + gap + block + half a gap
function slShadeX(tab, c, hidden) { return 5 + 6 + SL_GAP + slBlockW(tab, c, hidden) + SL_GAP / 2; }
function slMinW(tab, c, hidden = []) { return 26 + slShadeX(tab, c, hidden) + SL_PLAY_W + Math.min(200, c.song) + SL_SHARED.filter((k) => !hidden.includes(k)).reduce((n, k) => n + c[k] + SL_GAP, 0) + 16; }
function slVars(tab, c, hidden) { return `--cols:${slCols(tab, c, hidden)};--minw:${slMinW(tab, c, hidden)}px;--shadex:${slShadeX(tab, c, hidden)}px`; }
// Status heading: "Status" in process order, or "Status: Processing" while that status is on top
S.stTop = JSON.parse(localStorage.getItem('stemapp.stTop') || '{}');
function slStTop(tab) { const t = S.stTop[slTab(tab)]; return SL_ORDER[slTab(tab)].includes(t) ? t : ''; }
function slStCycle(tab) { const o = SL_ORDER[slTab(tab)].slice(1), i = o.indexOf(slStTop(tab)); S.stTop[slTab(tab)] = i + 1 < o.length ? o[i + 1] : '';  // the first step is on top already
  localStorage.setItem('stemapp.stTop', JSON.stringify(S.stTop)); }
// rank of a status in the list: the picked status first, then process order
function slStRank(tab, st) { const o = SL_ORDER[slTab(tab)], top = slStTop(tab), i = o.indexOf(st); return st === top ? -1 : i < 0 ? o.length : i; }
// header cells: ar(k) = the sort arrow for column k; last block column has no grip (it takes what is left)
function slHeadHtml(tab, ar, hidden = []) {
  const blk = slBlock(tab, colW(), hidden).map(([k]) => k), last = blk[blk.length - 1], top = slStTop(tab);
  const hd = (k) => k === 'status'
    ? `<span class="c-status sthd" data-sthd="1" style="position:relative" title="${top ? `Status: ${esc(top)} on top. ` : ''}Click: bring the next status to the top (the rest stay in process order)">${top ? `<b>${esc(top)}</b> ${ic('up', 10)}` : 'Status'}${k === last ? '' : '<i class="colgrip" data-col="status" title="Drag to resize"></i>'}</span>`
    : `<span class="c-${k}" data-sort="${k}" style="position:relative" title="${esc(SL_TIP[k] || '')}">${SL_HEAD[k]}${ar(k)}${k === last ? '' : `<i class="colgrip" data-col="${k}" title="Drag to resize"></i>`}</span>`;
  return `<div class="lrow lhead"><span></span>${SL_OWN[slTab(tab)].map(hd).join('')}<span class="pvh" title="Play"></span><span class="c-song" style="position:relative"><span data-sort="title" class="sh2">Song${ar('title')}</span> · <span data-sort="artist" class="sh2">Artist${ar('artist')}</span><i class="colgrip" data-col="song" title="Drag to resize"></i></span>${SL_SHARED.map(hd).join('')}</div>`;
}
// a sort arrow like the Library's (Date: first click = newest first)
function slArrow(sort) { return (k) => sort && sort[0] === k ? ((sort[1] > 0) !== (k === 'date') ? ' ' + ic('up', 10) : ' ' + ic('down', 10)) : ''; }
function slSortNext(sort, k) { return sort && sort[0] === k ? (sort[1] > 0 ? [k, -1] : null) : [k, 1]; }
// sort rows: a picked column wins; otherwise status (picked one on top, then process order), list order kept within
function slSort(tab, rows, sort, val, status) {
  const ix = rows.map((r, i) => [r, i]);
  if (sort) { const [k, dir] = sort; ix.sort((a, b) => { const va = val(a[0], k), vb = val(b[0], k);
    return ((typeof va === 'number' && typeof vb === 'number' ? va - vb : String(va).localeCompare(String(vb))) * dir) || a[1] - b[1]; }); }
  else ix.sort((a, b) => slStRank(tab, status(a[0])) - slStRank(tab, status(b[0])) || a[1] - b[1]);
  return ix.map((p) => p[0]);
}
// the search box searches the tab you're on (fill-in told Andy 20:03 Dec 23): every word must be in one of the texts
function slMatch(...texts) { const q = fold(S.lq || '').trim(); if (!q) return true; const t = fold(texts.filter(Boolean).join(' ')); return q.split(/\s+/).every((w) => t.includes(w)); }
function slCount() { return S.panel === 'downloads' ? ((S.dl || {}).rows || []).length || null : S.panel === 'export' ? S.xCount ?? null : null; }
const slSongHtml = (title, artist, tip) => `<span class="c-song"${tip ? ` title="${esc(tip)}"` : ''}><b>${esc(title || '')}</b>${artist ? `<span class="sart"> · ${esc(artist)}</span>` : ''}</span>`;
// the shared right side of a row
function slTailHtml(rel, mtime, tip) { return `<span class="c-era">${esc(rel ? libEra(rel) : '')}</span><span class="c-genre">${esc(rel ? libGenre(rel) : '')}</span><span class="c-date mut" title="${esc(tip || (mtime ? new Date(mtime * 1000).toLocaleString() : ''))}">${esc(finderDate(mtime))}</span>`; }
// Downloads and Exports: drag a heading edge to resize (the Library has its own in tray.js), click to sort
function slViewInit(el, tab, rerender) {
  el.addEventListener('pointerdown', (e) => {
    const g = e.target.closest('.colgrip'); if (!g) return; e.preventDefault(); e.stopPropagation();
    const k = g.dataset.col, x0 = e.clientX, w0 = colW()[k], body = el.querySelector('.lbody');
    const mv = (m) => { S.colW[k] = Math.max(30, Math.min(800, w0 + m.clientX - x0)); if (body) body.style.cssText = slVars(tab, colW()); };
    const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); localStorage.setItem('colW', JSON.stringify(S.colW)); S.gripUp = Date.now(); rerender(); };
    addEventListener('pointermove', mv); addEventListener('pointerup', up);
  });
}
