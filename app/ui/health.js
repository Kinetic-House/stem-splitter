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
  const need = !!(h && (h.needs || []).length);  // green only when nothing waits on Andy (UI/UX Pro Max audit Dec 26, item 1)
  return `<span class="hlpct${need ? ' need' : ''}">${pct}</span>${hlNews(h) ? '<i class="hldot" aria-hidden="true"></i>' : ''}<span class="sr">${esc(tip)}</span>`;
}
function hlRow(r, cls = '') { return `<button class="hlrow ${cls}" data-hltab="${esc(r.tab)}" data-hlst="${esc(r.status)}" title="Show these songs on ${r.tab === 'home' ? 'the Library' : r.tab === 'downloads' ? 'Downloads' : 'Exports'}"><span>${esc(r.label)}</span><b>${hlNum(r.n)}</b></button>`; }
function hlPanelHtml(h) {
  if (S.hlView === 'lab') return hlLabHtml();
  if (!h) return '<div class="hlmut">Loading…</div>';
  const out = [`<div class="hlbig${(h.needs || []).length ? ' need' : ''}"><span>${hlNum(h.healthy)}</span> songs scanned</div><div class="hlmut">${h.pct}% of ${hlNum(h.total)} songs</div>`];
  if ((h.needs || []).length) out.push('<div class="hls">Needs you</div>' + h.needs.map((r) => hlRow(r, r.look === 'bad' ? 'prob bad' : 'prob')).join(''));
  out.push(hlLabBtn());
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

// ---------- Lab inside the pop-up (Andy 14:36-14:37 Chicago Dec 24, thread "Find a better place for the Library health button") ----------
// The health pop-up stays as it is, with a Lab button. The Lab button turns the same pop-up into the Lab: songs to check,
// the test's name (switch, rename, make the next), "Scan right so far" and, clicking a score, how Scan finds it. Going
// into the Lab also shows the test songs in the list (the Lab view, a wide list like the Library) and the orange button
// checks the next one. Back returns to health. There is no Lab panel on the left any more, and no Lab item in ⋯.
S.hlView = 'health'; S.hlStep = null;
function hlLabBtn() { if (typeof testsLoad === 'function') testsLoad(false, true);
  const run = typeof testsShownRun === 'function' ? testsShownRun() : null, cur = typeof testRun === 'function' ? testRun() : null;
  const left = cur ? cur.rels.filter((r) => !testDone(r)).length : 0, on = S.panel === 'tests';
  const what = !S.tests ? '' : cur ? (left ? `${hlNum(left)} to check` : 'all checked') : run ? `${run.done.length} of ${run.rels.length} checked` : 'no test yet';
  return `<button class="hlrow hllab${on ? ' on' : ''}" data-hllab title="The Lab: check test songs, see how often Scan is right"><span>Lab</span><span class="hlmut">${esc(what)} ${ICHEV}</span></button>`; }
const ICHEV = '<svg width="8" height="8" viewBox="0 0 8 8" aria-hidden="true"><path d="M2.5 1l3 3-3 3" fill="none" stroke="currentColor" stroke-width="1.3"/></svg>';
function hlLabHtml() {
  const back = (to, l) => `<button class="hlback" data-hlback="${to}">${ic('left', 12)}<span>${l}</span></button>`;
  if (typeof testsHtml !== 'function') return back('health', 'Library health');
  if (S.hlStep && typeof STEP_INFO !== 'undefined' && STEP_INFO[S.hlStep]) {  // a score's "how Scan finds it" page, in the pop-up
    const body = stepHtml(S.hlStep, testsShownRun()).replace(/<button class="tback"[^]*?<\/button>/, '');
    return back('lab', 'Lab') + `<div class="hllabin">${body}</div>`; }
  const saved = [S.stepOpen, S.tab]; S.stepOpen = null; if (S.tab === 'learn') S.tab = S.panel;  // the full test view, not the slim one Check shows
  let body = testsHtml(); [S.stepOpen, S.tab] = saved;
  body = body.replace(/data-step="/g, 'data-hlstep="');
  return back('health', 'Library health') + `<div class="hllabin">${body}</div>`; }
function hlEnterLab() { if (S.tab === 'learn' || S.panel === 'tests') return;
  const tr = $('#tray'); S.hlBefore = { panel: S.panel, song: S.song, top: tr ? tr.scrollTop : 0 };  // where the list was, for Back
  setTab('tests'); }
// Andy 14:38 Dec 24: the Lab's Back arrow leaves the Lab (and Check, if he's checking) and puts the list back where it was
function hlLeaveLab() { const b = S.hlBefore || { panel: 'home' }; S.hlBefore = null;
  const back = () => { if (S.panel === 'tests') setTab(b.panel && b.panel !== 'tests' ? b.panel : 'home');
    setTimeout(() => { if (b.song && b.song !== S.song && (S.lib || []).some((d) => d.rel === b.song) && typeof openSong === 'function') { if (typeof setLibSel === 'function') setLibSel(b.song); openSong(b.song); }
      const tr = $('#tray'); if (tr && b.top) tr.scrollTop = b.top; }, 300); };
  if (S.tab !== 'learn') return back();
  mgStop(); let n = 0; const wait = setInterval(() => { if (S.tab !== 'learn') { clearInterval(wait); back(); } else if (++n > 600) clearInterval(wait); }, 100); }  // leaving Check can ask first
function hlRender() {
  const b = $('#hlbtn'); if (!b) return; const h = S.health, bh = hlBtnHtml(h);
  if (b.dataset.h !== bh) { b.dataset.h = bh; b.innerHTML = bh; }
  b.removeAttribute('title');  // no black tip over its own pop-up (Andy 14:35 Dec 24); the words stay for screen readers
  const p = $('#hlpanel'); if (p) { p.classList.toggle('lab', S.hlView === 'lab'); p.classList.toggle('check', S.hlView === 'check'); } if (S.hlView === 'check') return;  // Check's own panel lives in it (hlCheckSync)
  if (p && !p.hidden) { const ph = hlPanelHtml(h); if (p.dataset.h !== ph) { p.dataset.h = ph; p.innerHTML = ph; } }
}
async function hlLoad() { if (HL_LOADING) return; HL_LOADING = true;
  try { S.health = await api('/api/health', undefined, true); } catch (_) { /* the next poll tries again */ }
  HL_LOADING = false; if (hlOpen()) hlMark(); hlRender(); }
const hlOpen = () => { const p = $('#hlpanel'); return !!(p && !p.hidden); };
function hlTick() { clearTimeout(HL_TIMER); HL_TIMER = setTimeout(async () => { await hlLoad(); hlTick(); }, hlOpen() ? HL_POLL_OPEN : HL_POLL); }
function hlShow() { clearTimeout(HL_CLOSE); const p = $('#hlpanel'), b = $('#hlbtn'); if (!p || !b) return;
  if (p.hidden) { S.hlView = S.tab === 'learn' ? 'check' : S.panel === 'tests' ? 'lab' : 'health'; S.hlStep = null; const r = b.getBoundingClientRect(); p.style.top = (r.bottom + 4) + 'px'; p.hidden = false; b.classList.add('on'); b.setAttribute('aria-expanded', 'true');
    p.dataset.h = ''; hlMark(); hlRender(); hlLoad(); hlTick(); } }
// the Lab's test menu, the name box and the ask box sit outside the pop-up: it stays open while one is up (Andy Dec 24)
const hlBusy = () => { const c = $('#ctx'), a = document.activeElement, p = $('#hlpanel'), b = $('#hlbtn');
  return (c && c.style.display === 'block') || !!$('#askbox') || !!(a && a.closest && a.closest('#hlpanel .tren')) || !!(p && p.matches(':hover')) || !!(b && b.matches(':hover')); };
// while he checks it stays open (Andy's card Dec 26)
function hlHide(now) { clearTimeout(HL_CLOSE); if (S.tab === 'learn') return; if (!now && S.hlView === 'lab' && hlBusy()) { HL_CLOSE = setTimeout(() => hlHide(), 400); return; } const go = () => { const p = $('#hlpanel'), b = $('#hlbtn'); if (!p) return; p.hidden = true; if (b) { b.classList.remove('on'); b.setAttribute('aria-expanded', 'false'); } hlRender(); };
  if (now) go(); else HL_CLOSE = setTimeout(go, 250); }
// ---------- Check inside the pop-up (Andy 14:30-14:38 Chicago Dec 26, thread "Move Check into the health slide-out") ----------
// "Check next test song" opens Check in this pop-up, not the left panel: it stays open, top right, until he stops or
// finishes, and the song list runs full width. The left panel's #rptop (the test line, this song's steps, the question
// and the next-test box) moves in here whole, so Check draws exactly as before; a stand-in keeps the left panel's shape.
// Wider, without the song name line (the song bar has it), so it ends above the waveform on his M1 screen (Andy's card).
function hlCheckSync() { const p = $('#hlpanel'), b = $('#hlbtn'), top = $('#rptop'); if (!p || !b || !top) return;
  const inPop = !!top.closest('#hlpanel');
  if (S.tab === 'learn') {
    if (!inPop) { top.insertAdjacentHTML('beforebegin', '<div id="rptophome" aria-hidden="true"></div>'); p.innerHTML = ''; p.dataset.h = ''; p.append(top); }
    S.hlView = 'check'; S.hlStep = null; clearTimeout(HL_CLOSE);
    const r = b.getBoundingClientRect(); p.style.top = (r.bottom + 4) + 'px';
    if (p.hidden) { p.hidden = false; b.classList.add('on'); b.setAttribute('aria-expanded', 'true'); hlTick(); }
    p.setAttribute('aria-label', 'Check'); p.classList.add('check'); p.classList.remove('lab'); if (typeof rpFit === 'function') rpFit(); return; }
  if (!inPop) return;
  const home = $('#rptophome'); if (home) home.replaceWith(top); else { const rp = $('#rpanel'), bot = $('#rpbot'); if (rp) rp.insertBefore(top, bot); }
  p.setAttribute('aria-label', 'Library health'); p.classList.remove('check'); p.dataset.h = '';
  S.hlView = S.panel === 'tests' ? 'lab' : 'health'; if (typeof rpFit === 'function') rpFit(); hlRender();
  if (!p.matches(':hover') && !b.matches(':hover')) hlHide(true); }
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
  // opened from the keyboard, it closes once the keyboard moves on (UI/UX Pro Max audit Dec 26, item 2); a click on the pop-up's blank space keeps it
  for (const el of [b, p]) el.addEventListener('focusout', (e) => { const t = e.relatedTarget; if (t && (b.contains(t) || p.contains(t))) return; if (b.matches(':hover') || p.matches(':hover') || (S.hlView === 'lab' && hlBusy())) return; hlHide(true); });
  p.addEventListener('click', async (e) => { const s = e.target.closest('[data-hlstop]'); if (!s) return; e.stopPropagation();  // the ✕ stops that job (Andy 14:57)
    s.replaceWith(Object.assign(document.createElement('span'), { className: 'hlmut', textContent: 'Stopping…' }));
    try { const r = await api('/api/jobs/stop', { id: s.dataset.hlstop }); if (!r.ok) status(r.why || 'Nothing to stop', 4000); } catch (x) { status(x.message, 4000); }
    if (typeof refreshTray === 'function') refreshTray(); hlLoad(); });
  p.addEventListener('click', (e) => { const r = e.target.closest('[data-hltab]'); if (r) hlGo(r.dataset.hltab, r.dataset.hlst); });
  p.addEventListener('click', (e) => {  // the Lab inside the pop-up: in, a score's page, back
    const v = (view, step = null) => { e.stopPropagation(); S.hlView = view; S.hlStep = step; p.dataset.h = ''; hlRender(); };
    if (e.target.closest('[data-hllab]')) { hlEnterLab(); return v('lab'); }
    const st = e.target.closest('[data-hlstep]'); if (st) return v('lab', st.dataset.hlstep || null);
    const bk = e.target.closest('[data-hlback]'); if (bk) { if (bk.dataset.hlback === 'health') hlLeaveLab(); return v(bk.dataset.hlback); } });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && hlOpen()) hlHide(true); });
  // the main button is placed absolutely and its width follows its words, so the percent keeps just left of it
  const place = () => { const tb = go.parentElement, gr = go.getBoundingClientRect(); if (!gr.width) return;
    b.style.right = Math.round(tb.getBoundingClientRect().right - gr.left + 12) + 'px'; };  // room from the orange button (Andy 14:35 Dec 24)
  new ResizeObserver(place).observe(go); window.addEventListener('resize', place); place();
  if (typeof onAfter === 'function') onAfter('shellRender', 'health', 40, () => { hlCheckSync(); if (hlOpen() && S.hlView === 'lab') hlRender(); });  // a new check, a renamed test
  hlRender(); hlLoad(); hlTick();
}
hlInit();
