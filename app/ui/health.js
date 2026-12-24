'use strict';
// ---------- the library health button: a percent top right, a slide-out on hover ----------
// Andy's grill Dec 24 2026 (thread "Design an overview button with a slide-out", docs/DESIGN.md §36):
// - top right, just left of the orange main button; it shows a PERCENT: songs scanned with no problems, of every song
// - the slide-out's big number is the COUNT of scanned songs with no problems, the percent under it (Andy 14:08)
// - rest the mouse on it and the slide-out opens: Needs you (problems) > Running now > Songs by step > Finished
// - every job shows, in the app or not (filing, cloud scans report into Stem App/Logs/jobs.json: app/jobs.py)
// - click a line: that tab opens with those songs on top (the Status menu's pick, songlist.js slStPick)
// - each Running now line has a ✕ that stops that job (Andy 14:57); Export finishes on its own
// - the orange dot = something new since he last looked (a job finished, more problems); hovering clears it
// The numbers come from the server (app/health.py) so they cover the whole library, not the open folder.
S.health = null;
let HL_TIMER = 0, HL_CLOSE = 0, HL_LOADING = false;
const HL_POLL = 30000, HL_POLL_OPEN = 3000;  // 3 s only while the slide-out is open (a Scan rewrites songs all night)
function hlSeen() { try { return JSON.parse(localStorage.getItem('stemapp.healthSeen') || 'null'); } catch (_) { return null; } }
function hlMark(h = S.health) { if (!h) return; localStorage.setItem('stemapp.healthSeen', JSON.stringify({ end: hlLastEnd(h), problems: hlProblems(h) })); }
const hlLastEnd = (h) => Math.max(0, ...(h.finished || []).map((f) => f.end || 0));
const hlProblems = (h) => (h.needs || []).reduce((n, r) => n + r.n, 0);
// something new since he last looked; the first time ever, nothing is "new"
function hlNews(h = S.health) { if (!h) return false; const s = hlSeen(); if (!s) { hlMark(h); return false; }
  return hlLastEnd(h) > (s.end || 0) + 0.5 || hlProblems(h) > (s.problems || 0); }
const hlNum = (n) => Number(n || 0).toLocaleString('en-US');
function hlTime(sec) { if (!sec) return ''; const t = new Date(sec * 1000), now = new Date();
  return t.toDateString() === now.toDateString() ? FD_TIME.format(t) : fmtDate(t); }
function hlLeft(r) { if (!r.start || !r.total || !r.done) return ''; const per = (Date.now() / 1000 - r.start) / r.done, m = Math.round(per * (r.total - r.done) / 60);
  return m < 1 ? 'under a minute left' : m < 90 ? `about ${m} min left` : `about ${Math.round(m / 60)} h left`; }
function hlBtnHtml(h) {
  const pct = h ? h.pct + '%' : '…', tip = h ? `Library health · ${hlNum(h.healthy)} of ${hlNum(h.total)} songs scanned with no problems` : 'Library health';
  return `<span class="hlpct">${pct}</span>${hlNews(h) ? '<i class="hldot" aria-hidden="true"></i>' : ''}<span class="sr">${esc(tip)}</span>`;
}
function hlRow(r, cls = '') { return `<button class="hlrow ${cls}" data-hltab="${esc(r.tab)}" data-hlst="${esc(r.status)}" title="Show these songs on ${r.tab === 'home' ? 'the Library' : r.tab === 'downloads' ? 'Downloads' : 'Exports'}"><span>${esc(r.label)}</span><b>${hlNum(r.n)}</b></button>`; }
function hlPanelHtml(h) {
  if (!h) return '<div class="hlmut">Loading…</div>';
  const out = [`<div class="hlbig"><span>${hlNum(h.healthy)}</span> songs scanned</div><div class="hlmut">${h.pct}% of ${hlNum(h.total)} songs</div>`];
  if ((h.needs || []).length) out.push('<div class="hls">Needs you</div>' + h.needs.map((r) => hlRow(r, r.look === 'bad' ? 'prob bad' : 'prob')).join(''));
  out.push('<div class="hls">Running now</div>' + ((h.running || []).length ? h.running.map((r) => {
    const pct = r.total ? Math.round(100 * Math.min(r.done, r.total) / r.total) : 0, of = r.total ? ` ${hlNum(Math.min(r.done + 1, r.total))} of ${hlNum(r.total)}` : '';
    const more = hlLeft(r) || (r.start ? 'since ' + hlTime(r.start) : '');
    const x = r.kind === 'export' ? '' : r.stopping ? '<span class="hlmut">Stopping…</span>' : `<button class="hlstop" data-hlstop="${esc(r.id)}" title="Stop this job" aria-label="Stop ${esc(r.label)}">${ICX}</button>`;
    return `<div class="hljob"><div class="hljobt"><span><b>${esc(r.label)}</b>${of}${r.song ? ' · ' + esc(r.song) : ''}</span>${x}</div>${r.total ? `<div class="hlbar run"><i style="width:${pct}%"></i></div>` : ''}${more ? `<div class="hlmut">${esc(more)}</div>` : ''}</div>`; }).join('')
    : '<div class="hlnone">Nothing running</div>'));
  out.push('<div class="hls">Songs by step</div><div class="hlsteps">' + (h.steps || []).filter((r) => r.n).map((r) => hlRow(r)).join('') + '</div>');  // quiet, two columns (Andy 14:49)
  if ((h.finished || []).length) out.push('<div class="hls">Finished</div>' + h.finished.map((f) =>
    `<div class="hlrow fin ${f.error ? 'prob' : ''}" title="${esc(f.error || '')}"><span>${esc(f.label)}${f.n ? ' · ' + hlNum(f.n) + ' song' + (f.n === 1 ? '' : 's') : ''}${f.error ? ' · ' + esc(f.error) : ''}</span><span class="hlmut">${esc(hlTime(f.end))}</span></div>`).join(''));
  return out.join('');
}
function hlRender() {
  const b = $('#hlbtn'); if (!b) return; const h = S.health, bh = hlBtnHtml(h);
  if (b.dataset.h !== bh) { b.dataset.h = bh; b.innerHTML = bh; }
  b.title = h ? `Library health · ${hlNum(h.healthy)} of ${hlNum(h.total)} songs scanned with no problems` : 'Library health';
  const p = $('#hlpanel'); if (p && !p.hidden) { const ph = hlPanelHtml(h); if (p.dataset.h !== ph) { p.dataset.h = ph; p.innerHTML = ph; } }
}
async function hlLoad() { if (HL_LOADING) return; HL_LOADING = true;
  try { S.health = await api('/api/health', undefined, true); } catch (_) { /* the next poll tries again */ }
  HL_LOADING = false; if (hlOpen()) hlMark(); hlRender(); }
const hlOpen = () => { const p = $('#hlpanel'); return !!(p && !p.hidden); };
function hlTick() { clearTimeout(HL_TIMER); HL_TIMER = setTimeout(async () => { await hlLoad(); hlTick(); }, hlOpen() ? HL_POLL_OPEN : HL_POLL); }
function hlShow() { clearTimeout(HL_CLOSE); const p = $('#hlpanel'), b = $('#hlbtn'); if (!p || !b) return;
  if (p.hidden) { const r = b.getBoundingClientRect(); p.style.top = (r.bottom + 4) + 'px'; p.hidden = false; b.classList.add('on'); b.setAttribute('aria-expanded', 'true');
    p.dataset.h = ''; hlMark(); hlRender(); hlLoad(); hlTick(); } }
function hlHide(now) { clearTimeout(HL_CLOSE); const go = () => { const p = $('#hlpanel'), b = $('#hlbtn'); if (!p) return; p.hidden = true; if (b) { b.classList.remove('on'); b.setAttribute('aria-expanded', 'false'); } hlRender(); };
  if (now) go(); else HL_CLOSE = setTimeout(go, 250); }
// click a line: open that tab with those songs on top, the way the Status menu does it (songlist.js slStMenu)
function hlGo(tab, st) { hlHide(true); if (S.tab === 'learn') return status('Leave Check first (Esc)', 3000);
  if (S.panel !== tab) setTab(tab);
  const o = slOrder(tab); slStPick(tab, o[0] === st ? '' : st); }
function hlInit() {
  const go = $('#rpgo'); if (!go) return requestAnimationFrame(hlInit); if ($('#hlbtn')) return;
  go.insertAdjacentHTML('beforebegin', '<button id="hlbtn" class="rpico" aria-haspopup="dialog" aria-expanded="false" aria-label="Library health"></button>');
  document.body.insertAdjacentHTML('beforeend', '<div id="hlpanel" role="dialog" aria-label="Library health" hidden></div>');
  const b = $('#hlbtn'), p = $('#hlpanel');
  let hovAt = 0;  // when the mouse opened it: a click right after (the natural move) keeps it open (walkthrough Dec 24 #1)
  for (const el of [b, p]) { el.addEventListener('mouseenter', () => { if (!hlOpen()) hovAt = Date.now(); hlShow(); }); el.addEventListener('mouseleave', () => hlHide()); }
  b.addEventListener('click', () => (hlOpen() && Date.now() - hovAt > 1500 ? hlHide(true) : hlShow()));  // a click (or the keyboard) opens it too; a later click closes it
  b.addEventListener('focus', hlShow);
  p.addEventListener('click', async (e) => { const s = e.target.closest('[data-hlstop]'); if (!s) return; e.stopPropagation();  // the ✕ stops that job (Andy 14:57)
    s.replaceWith(Object.assign(document.createElement('span'), { className: 'hlmut', textContent: 'Stopping…' }));
    try { const r = await api('/api/jobs/stop', { id: s.dataset.hlstop }); if (!r.ok) status(r.why || 'Nothing to stop', 4000); } catch (x) { status(x.message, 4000); }
    if (typeof refreshTray === 'function') refreshTray(); hlLoad(); });
  p.addEventListener('click', (e) => { const r = e.target.closest('[data-hltab]'); if (r) hlGo(r.dataset.hltab, r.dataset.hlst); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && hlOpen()) hlHide(true); });
  // the main button is placed absolutely and its width follows its words, so the percent keeps just left of it
  const place = () => { const tb = go.parentElement, gr = go.getBoundingClientRect(); if (!gr.width) return;
    b.style.right = Math.round(tb.getBoundingClientRect().right - gr.left + 4) + 'px'; };
  new ResizeObserver(place).observe(go); window.addEventListener('resize', place); place();
  hlRender(); hlLoad(); hlTick();
}
hlInit();
