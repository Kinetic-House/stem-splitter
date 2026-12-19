// ---------- Results: the picked song's scan results (architecture idea 6, Dec 17 evening) ----------
// One owner for "Scan's guesses against your answers" on the picked song. Before, the judged score sat on S.songScore and four
// files read it (shell.js steps list, tests.js Results view, rack.js pad marks, bars.js Scan names), and rack.js also read the
// Results body class and tests.js's wvMine. Now every screen asks RES:
//   RES.of()            the picked song's judged steps (/api/song/score = lanes.song_score), or null while it loads (asks for it)
//   RES.box(step, b, near)  the judged box starting within near of beat b in that step (2 = Parts), or null
//   RES.marking()       pads are marked against Scan: Results showing, on a song whose parts he set or is setting
//   RES.load()          ask again, with his parts as they are now; whatever shows the score redraws (was scoreTop)
//   RES.render(force)   the Waveform | Results switch and the Results view (was wvRender)
//   RES.switchHtml()    the switch's two buttons, for the pads header
//
// The Results view (Andy 16:52-17:36 Dec 17, thread "Show song scan results in the waveform area"):
// - Only on the Tests tab, with a song picked and not while checking (Check always shows the waveform).
// - A two-icon switch at the right end of the pads' header (Andy 17:19): Waveform | Results. The pick is remembered; Tests opens on Results the first time.
// - Results fill the whole bottom right under the header (Andy 17:15): one row per Check step, what Scan guessed and whether he kept it (green),
//   fixed it (orange) or hasn't checked it yet (grey).
// - Andy 17:28: "whatever I update myself that would go on a pad updates the scan": the Parts row and the pads follow his part edits as he makes
//   them (before Set). The server judges them (partscore.py, the one rule): load() sends the parts as they are now.
const RES = (() => {
  let cur = null, timer = null, partsKey = null, view = localStorage.getItem('stemapp.wview') === 'wave' ? 'wave' : 'res';
  const scoring = () => S.tab === 'learn' || S.panel === 'tests';  // where the score shows: the Check steps list, or Tests
  // Andy 23:44 Dec 18 (thread "Simplify how Scan, Check and Teach work"): the Results view and its switch are gone; the Lab
  // tab's score bars, the Scores page and each row's tick carry the score. RES still feeds the Check steps list.
  const shown = () => false;
  const showing = () => shown() && view === 'res';
  const mine = () => { const m = (S.info && S.info.mark) || {}; return !!m.parts_by_andy || partsNow().some((p) => p.by === 'andy'); };

  function load() { const rel = S.song; if (!rel || !scoring()) return; clearTimeout(timer);
    timer = setTimeout(() => api('/api/song/score', { rel, parts: S.info && S.song === rel ? partsNow() : undefined }).then((r) => { timer = null; cur = r;
      if (S.song === rel && scoring()) { rpRender(); render(true); rkRender(); } }).catch(() => { timer = null; cur = { rel, none: true, steps: [] }; if (S.song === rel && scoring()) { rpRender(); render(true); rkRender(); } }), 250); }  // no score for this song: say so, never sit on Loading… (walkthrough Dec 18)
  function of() { const r = cur && cur.rel === S.song ? cur : null; if (!r && !timer) load(); return r; }
  function box(step, b, near = 0.01) { const r = cur && cur.rel === S.song ? cur : null, st = r && (r.steps || []).find((x) => x.step === step);
    return (st && (st.boxes || []).find((x) => x.b != null && Math.abs(x.b - b) < near)) || null; }
  const marking = () => showing() && !!S.info && mine();

  function switchHtml() { if (!shown()) return '';
    return `<span id="wvsw" role="tablist" aria-label="Waveform or scan results">${[['wave', 'wave', 'Waveform'], ['res', 'list', "Results: Scan's guesses against your answers"]].map(([k, i, t]) =>
      `<button class="tb ${k === view ? 'on' : ''}" data-wv="${k}" role="tab" aria-selected="${k === view}" title="${t}" aria-label="${t.split(':')[0]}">${ic(i, 16)}</button>`).join('')}</span>`; }
  const STEP = { Start: 'Bar 1' };
  function html(r) {
    if (!r) return `<div class="wvh"><b>Scan's guesses vs your answers</b></div><div class="wvnote">Loading…</div>`;
    if (r.none) return `<div class="wvh"><b>Scan's guesses vs your answers</b></div><div class="wvnote">No score for this song yet. Check it to see how Scan did.</div>`;
    let h = `<div class="wvh"><b>Scan's guesses vs your answers</b><span>${r.set ? 'Set' : 'Not set yet'}</span></div>`;
    const order = typeof TORDER !== 'undefined' ? TORDER : [0, 7, 2, 1, 4, 5];
    order.forEach((i) => { const st = r.steps.find((x) => x.step === i); if (!st || (i === 5 && typeof tTestSong === 'function' && tTestSong())) return;  /* a test song has no Vocals step (Andy 05:04 Dec 18) */ const ok = st.boxes.filter((b) => b.s === 'ok').length, fx = st.boxes.filter((b) => b.s === 'fix').length;
      const sum = st.none ? '<span class="td">no stem</span>' : ok + fx ? `<span class="${fx ? 'fx' : 'ok'}">${ok} of ${ok + fx} right</span>` : st.done ? '<span class="ok">done</span>' : '<span class="td">to check</span>';
      const chips = st.none ? '' : st.boxes.map((b) => `<i class="${b.s}">${esc(b.tip.replace(/ \(to check\)$/, '').replace(/: Scan right$/, ''))}</i>`).join('');
      h += `<div class="wvr"><span class="n">${esc(STEP[st.name] || st.name)}</span><span class="v">${sum}</span><span class="c">${chips}</span></div>`; });
    return h + '<div class="wvk"><span><i class="ok"></i>Scan was right</span><span><i class="fix"></i>you fixed it</span><span><i class="todo"></i>to check</span></div>';
  }
  function render(force) {
    document.body.classList.toggle('wvsw', shown());
    for (const b of document.querySelectorAll('#wvsw [data-wv]')) { const on = b.dataset.wv === view; b.classList.toggle('on', on); b.setAttribute('aria-selected', String(on)); }
    const on = showing(), tb = $('#tbody'); if (document.body.classList.contains('wvres') !== on) { document.body.classList.toggle('wvres', on); rkRender(); }  // pads mark Scan's guesses on Results
    let el = $('#resview'); if (!on || !tb) { if (el) el.hidden = true; return; }
    if (!el || el.parentElement !== tb) { el = document.createElement('div'); el.id = 'resview'; el.setAttribute('role', 'region'); el.setAttribute('aria-label', 'Scan results'); tb.append(el); }
    el.hidden = false;
    const h = html(of()); if (force || el.dataset.h !== h) { el.dataset.h = h; el.innerHTML = h; }
  }
  function init() {
    onAfter('buildTrack', 'results', 50, () => render(true));  // a new song: its results, and the switch's lit icon
    // his part edits show at once on Results: the Parts row and the pads (checked on draw, only when the parts changed)
    onAfter('draw', 'results', 50, () => { if (!showing()) return; const k = JSON.stringify(partsNow()); if (k !== partsKey) { partsKey = k; load(); } });
    onAfter('saveSong', 'results', 45, () => { if (shown()) setTimeout(load, 300); });  // the other rows follow a save
    onAfter('sbPut', 'results', 50, (r, k, rel) => { if (S.song === rel) load(); });  // a stem's answers changed: its row follows
    document.addEventListener('click', (e) => { const b = e.target.closest && e.target.closest('#wvsw [data-wv]'); if (!b) return; e.stopPropagation();
      view = b.dataset.wv; localStorage.setItem('stemapp.wview', view); render(true); if (view === 'wave') draw(); }, true);
    addEventListener('resize', () => render());
  }
  return { of, box, marking, load, render, switchHtml, init };
})();
