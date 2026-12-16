// Process: the folder's steps, Export settings and Scores (Andy 2026-12-15 03:13-03:42, thread "Unify training mode and library tabs").
// The left icon strip and left panel that used to hold this are gone (ADR 0095, Andy 23:23 Dec 15): the tabs on top
// (Home · Learn · Export, shell.js) own the screen, and the one live element here, #proc, holds only what the bottom
// panel shows: Export's settings (Export tab) and the scoreboard (Learn › Scores). shell.js moves #proc into the bottom
// panel's slot; between visits it waits in a hidden holder. The steps (S.lfilter) and their counts (S.pcnt) still live here.
const PSTEPS = [['listen', 'Listen'], ['answer', 'Learn'], ['ready', 'Export']];
function parkEl(el) { let h = $('#tphold'); if (!h) { h = document.createElement('div'); h.id = 'tphold'; h.hidden = true; document.body.appendChild(h); } if (el && el.parentElement !== h) h.appendChild(el); return h; }
function procInit() {
  if ($('#proc')) return;
  const pr = document.createElement('div'); pr.id = 'proc'; pr.setAttribute('aria-label', 'Process'); parkEl(pr);
  pr.addEventListener('click', procClick); pr.addEventListener('change', (e) => { if (e.target.closest('#trainpanel') && typeof trainPanelChange === 'function') trainPanelChange(e); });
  // the pop-out (setup questions, Learn this, lessons, Fix similar) docks inside Process
  const tc = $('#traycol'); if (tc) { tc.classList.add('docked'); S.traycolEl = tc; }
  if (typeof setPadsOpen === 'function' && S.padsOpen) setPadsOpen(false);
  // hooks into the other screens (hooks.js; order 20, after train.js)
  if (typeof loadTuning === 'function') onAfter('loadTuning', 'process', 20, () => { procRender(true); if (typeof trainOn === 'function' && trainOn()) trainPanel(); });
  onAfter('renderTray', 'process', 20, () => procRender());
  // keep the opened song's row in view as the list re-sorts
  onAfter('openSong', 'process', 20, (r, rel) => { const row = rel && rel === S.song && rowEl(rel); if (row) row.scrollIntoView({ block: 'nearest' }); });
  procRender(true);
}

// ---------- how sure the app is, per Train step (Tuning, unified in: Andy 03:30) ----------
const PMARKERS = { 0: ['drop', 'intro'], 2: ['parts', 'section'], 3: ['fills'] };
function pSure(i) {  // [right, of] over the step's finders, from the scoreboard (Drums: the training score)
  if (i === 1) { const v = ((S.train && S.train.score) || {}).drums; return v || [0, 0]; }
  const T = S.tuning, mks = PMARKERS[i]; if (!T || !T.rows || !mks) return [0, 0];
  const rows = T.rows.filter((r) => mks.includes(r.marker)); return [rows.reduce((a, x) => a + x.right, 0), rows.reduce((a, x) => a + x.of, 0)]; }

// the step the panel shows (Andy 04:03: steps are tabs across the top; the panel is the whole step; opens on the step you're on)
function pCur() { const ok = PSTEPS.map((p) => p[0]).concat('problems');
  if (ok.includes(S.lfilter)) return S.lfilter;
  const k = S.song && typeof stepKeyOf === 'function' ? stepKeyOf(S.song) : null, c = S.pcnt || {};
  if (!k && (S.libLoading || !(S.lib || []).length)) return 'answer';  // counts not in yet: don't lock in a step
  // a running scan shows Listen; otherwise Learn first, a paused scan's waiting songs don't take over the folder
  const pick = k || (S.job && S.job.running && c.listen ? 'listen' : ['answer', 'ready', 'listen'].find((x) => c[x])) || 'answer';
  S.lfilter = pick; listChanged(); setTimeout(() => renderTray(), 0); return pick; }
function procRender(force) {
  const pr = $('#proc'); if (!pr) return;
  // a song Claude loaded for training (say a drum groove) belongs in Learn until its asked steps are done; that is only
  // known once the training data is in, so load it with the folder (the installer saw Learn 18 / Export 2 flip to 20 / 0)
  if (S.folder != null && !S.train && !S.trainLoading && typeof trainLoad === 'function') { S.trainLoading = true; trainLoad().finally(() => { S.trainLoading = false; listChanged(); renderTray(); }); }
  if (S.lib && typeof stepKeyOf === 'function') { S.pcnt = { listen: 0, easy: 0, answer: 0, ready: 0, problems: 0 }; for (const d of S.lib) S.pcnt[stepKeyOf(d.rel)]++; }
  pCur();  // settles the step (S.lfilter) when none is picked yet
  // only what the bottom panel shows: the scoreboard (Learn › Scores) or Export's settings
  const body = S.folder == null ? '' : S.lhist ? learnHist() : S.tab === 'export' ? procExport() : '';
  const h = `<div class="pdock"></div><div class="pbody">${body}</div>`;
  const key = h + '|' + JSON.stringify([S.psOpen || {}, S.lhist, S.boardOpen || {}, S.lessonOpen || {}]); if (!force && key === S.procKey) return procAttach(); S.procKey = key;
  const fo = document.activeElement && pr.contains(document.activeElement) && document.activeElement.dataset.xp;  // keep focus on an Export setting while it redraws
  parkEl(); for (const el of [S.tpEl, S.traycolEl]) if (el && pr.contains(el)) parkEl(el);  // keep the live parts while the panel redraws
  const sc = pr.scrollTop; pr.innerHTML = h; procAttach(); pr.scrollTop = sc; if (fo) { const el = pr.querySelector(`[data-xp="${fo}"]`); if (el) el.focus(); }
}
function procAttach() {  // the live parts (Train checklist, docked pop-out) are kept as elements and moved into their slots
  const pr = $('#proc'); if (!pr) return;
  const slot = pr.querySelector('.ptslot'), tp = S.tpEl || (slot && typeof tpanelEl === 'function' ? tpanelEl() : null); if (slot && tp && tp.parentElement !== slot) slot.appendChild(tp);
  if (tp && !slot && tp.parentElement && tp.parentElement.id !== 'tphold') { parkEl(tp); }
  const dk = pr.querySelector('.pdock'), tc = S.traycolEl; if (dk && tc && tc.parentElement !== dk) dk.appendChild(tc);
}
async function procClick(e) {
  if (e.target.closest('#trainpanel')) return;  // the Train checklist has its own clicks
  if (e.target.closest('#traycol')) return;      // so does the docked pop-out
  const ps = e.target.closest('[data-psure]'); if (ps) { const i = ps.dataset.psure; S.psOpen = Object.assign({}, S.psOpen, { [i]: !(S.psOpen || {})[i] }); if (typeof trainPanel === 'function') trainPanel(); return procRender(true); }
  if (e.target.closest('.tuning')) { await tuneClick(e); if (typeof trainPanel === 'function') trainPanel(); return procRender(true); }
  const lh = e.target.closest('[data-lhist]'); if (lh) { S.lhist = lh.dataset.lhist === '1'; if (S.lhist && !S.tuning && typeof loadTuning === 'function') loadTuning(); return procRender(true); }
  if (e.target.closest('#lnnow')) { await learnerClick(e); return procRender(true); }
  const xa = e.target.closest('[data-xall]'); if (xa) { S.batchAll = xa.dataset.xall === '1'; localStorage.setItem('stemapp.batchAll', S.batchAll ? '1' : '0'); procRender(true); return shellRender(true); }
  const xs = e.target.closest('[data-xp][data-v]'); if (xs) return xpSet(xs.dataset.xp, xs.dataset.v);
  if (e.target.closest('#xpexport')) return xpExport();
}
// ⌘1-⌘3 switch the tabs (Home · Learn · Export; was the steps of the left panel)
addEventListener('keydown', (e) => { if (!(e.metaKey || e.ctrlKey) || e.altKey || e.shiftKey || !/^[1-3]$/.test(e.key) || typeof S === 'undefined' || !S.libActive || e.target.matches('textarea') || typeof setTab !== 'function') return;
  e.preventDefault(); e.stopImmediatePropagation(); setTab(['home', 'learn', 'export'][+e.key - 1]); }, true);

// ---------- Export: every setting that shapes the Live files (Andy 04:47-04:53) ----------
// They are the open folder's own settings (the same ones as in the settings window); a change here sticks for the next
// batch. A song's own choice from the waveform (say a Gate launch on its drums) still wins. The .asd files are written
// again from these settings when Export runs, so a change after a Confirm still lands in Live.
function xpLoad() { if (S.xpLoading === S.folder) return; S.xpLoading = S.folder;
  api('/api/preset', { folder: S.folder || '' }).then((r) => { S.xpre = r; S.xpreFolder = S.folder; S.xpLoading = null; procRender(true); }).catch((x) => { S.xpLoading = null; toast(x.message, 4000); }); }
function xpGet(path) { let o = S.xpre && S.xpre.params;  /* the settings may not have loaded yet (Export opened straight after a reload) */ for (const k of path.split('.')) { if (o == null) return undefined; o = o[k]; } return o; }
async function xpSet(path, v) {
  if (!S.xpre) return; if (/^-?\d+(\.\d+)?$/.test(String(v)) && !/launch|quant|sectionBars/.test(path)) v = +v;
  const ks = path.split('.'); let o = S.xpre.params; ks.slice(0, -1).forEach((k) => { o = o[k] || (o[k] = {}); }); o[ks[ks.length - 1]] = v;
  S.xpPrevKey = null; procRender(true); clearTimeout(S.xpT);
  S.xpT = setTimeout(async () => { try {
    if (!S.xpre.name && S.folder) { const own = await api('/api/preset/use', { name: '', folder: S.folder }); S.xpre.name = own.name; }  // "save for this folder": the folder gets its own copy first
    const r = await api('/api/preset/save', { name: S.xpre.name, params: S.xpre.params, folder: S.folder || '' }); S.xpre.name = r.name; toast('Saved for this folder', 1200);
  } catch (x) { toast('Not saved: ' + x.message, 4000); } }, 400);
}
function xpRels() { const all = exportRels(), tk = S.ticked || new Set(); return xpGet('settings.export.which') === 'ticked' ? all.filter((r) => tk.has(r)) : all; }
function xpAnswers() { return { live: xpGet('settings.export.live') || 'no', cut: xpGet('settings.export.cut') || 'yes' }; }
function procExport() {
  if (!S.xpre || S.xpreFolder !== S.folder) { xpLoad(); return '<div class="trsub">Loading the settings…</div>'; }
  const g = xpGet, run = S.job && S.job.running, rels = xpRels(), all = exportRels().length, nT = exportRels().filter((r) => (S.ticked || new Set()).has(r)).length;
  const seg = (path, opts, v) => `<span class="pseg" role="group">${opts.map(([val, l]) => `<button class="${String(v) === String(val) ? 'on' : ''}" data-xp="${path}" data-v="${val}" aria-pressed="${String(v) === String(val)}">${l}</button>`).join('')}</span>`;
  const sel = (path, opts, v, title = '') => `<select class="sel xsel" data-xp="${path}" title="${esc(title)}">${opts.map((o) => { const [val, l] = Array.isArray(o) ? o : [o, o]; return `<option value="${esc(val)}" ${String(v) === String(val) ? 'selected' : ''}>${esc(l)}</option>`; }).join('')}</select>`;
  const A = g('settings.answers') || {}, la = g('settings.launch') || {}, st = g('start') || {};
  const DRM = [['drop', 'On The One'], ['intro', 'On the Intro'], ['first', 'First hit\'s bar']], VT = [['first', 'First note\'s bar'], ['drop', 'On The One'], ['intro', 'On the Intro']];
  const PARTS = [['', 'no']].concat(['Intro', 'Verse 1', 'Pre 1', 'Chorus 1', 'Verse 2', 'Chorus 2', 'Bridge 1', 'Instrumental 1'].map((x) => [`part:${x}`, x]));
  const tc = (t) => `<b class="xt" style="color:${(typeof TXTC !== 'undefined' && TXTC[t]) || (typeof COLORS !== 'undefined' && COLORS[t]) || '#ccc'}">${t}</b>`;
  const row = (t, start) => `${tc(t)}${start}${sel('settings.launch.' + t, LAUNCH, la[t] || (t === 'fill' ? 'Gate' : 'Trigger'), 'How the clip launches in Live')}`;
  const ans = xpAnswers(), pk = JSON.stringify([rels.slice(0, 3), g('settings.export'), S.settings && [S.settings.nOrder, S.settings.nKey, S.settings.nBpm, S.settings.nOff, S.settings.nClash, S.settings.nArt]]);
  if (rels.length && S.xpPrevKey !== pk) { S.xpPrevKey = pk; S.xpPrev = null; api('/api/export/preview', { rels: rels.slice(0, 3), answers: ans }).then((r) => { S.xpPrev = r.examples || []; procRender(true); }).catch(() => { S.xpPrev = []; procRender(true); }); }
  const names = !rels.length ? '<div class="trsub">No songs picked.</div>' : S.xpPrev == null ? '<div class="trsub">Working out the names…</div>'
    : S.xpPrev.length ? S.xpPrev.slice(0, 3).map((e) => `<div class="xname" title="${esc(e.from)}">${esc(String(e.to).split('/').pop())}</div>`).join('') : '<div class="trsub">These songs already have their final names.</div>';
  const lab = (o, v) => ((o.find((x) => String(x[0]) === String(v)) || [])[1] || v);
  const fold = (k, title, sum, inner) => `<details class="xfold" data-xf="${k}" ${(S.xpOpen || new Set()).has(k) ? 'open' : ''}><summary><b>${title}</b><span class="xsum">${sum}</span></summary><div class="xfb">${inner}</div></details>`;
  const sumSongs = S.tab === 'export' ? `Live tags ${ans.live === 'yes' ? 'on' : 'off'} · ${S.batchAll ? 'All songs' : 'Set songs only'}` : `${(g('settings.export.which') || 'all') === 'ticked' ? `Picked only (${nT})` : `All ${all} confirmed`} · Live tags ${ans.live === 'yes' ? 'on' : 'off'}`;
  const sumClips = `drm ${lab(DRM, A.drm || 'drop')} · ton/vox ${lab(VT, A.vt || 'first')} · Quantize ${g('settings.quant') || 'Global'}`;
  const sumLv = ['drm', 'ton', 'vox'].map((t) => `${t} ${st[t] ?? (t === 'drm' ? -20 : -40)}`).join(' · ') + ' dB';
  const sumLf = `Loop ${(g('settings.loopOn') || 'On') === 'On' ? 'on' : 'off'} · Cut fills ${ans.cut === 'yes' ? 'on' : 'off'}`;
  const sumNames = rels.length && (S.xpPrev || []).length ? esc(String(S.xpPrev[0].to).split('/').pop()) : 'Naming rule in ⚙ › Names';
  // Andy 16:05 Dec 15 (layout grill Q10): settings fold into one-line groups so the Export button never hides them
  return `<div class="xp">
    ${fold('songs', 'Songs', sumSongs, `
    ${S.tab === 'export' ? `<div class="xrow"><span title="Songs in the batch that aren't Set yet export too when this is All">Which songs export</span><span class="pseg" role="group">${[['1', 'All'], ['0', 'Set only']].map(([v, l]) => `<button class="${(S.batchAll ? '1' : '0') === v ? 'on' : ''}" data-xall="${v}" aria-pressed="${(S.batchAll ? '1' : '0') === v}">${l}</button>`).join('')}</span></div>` /* Andy 00:25 Dec 16: was the "Export unchecked too" tick box above the batch */
      : `<div class="xrow"><span>Which</span>${seg('settings.export.which', [['all', `All ${all} confirmed`], ['ticked', `Picked only (${nT})`]], g('settings.export.which') || 'all')}</div>`}
    <div class="xrow"><span title="Close Live first. Tags (Key, stem type) go on after the rename.">Live browser tags</span>${seg('settings.export.live', [['yes', 'On'], ['no', 'Off']], ans.live)}</div>
    `)}
    ${fold('clips', 'Clips', sumClips, `
    <div class="xgrid"><span></span><span class="xh">Starts</span><span class="xh">Launch</span>
      ${row('drm', sel('settings.answers.drm', DRM, A.drm || 'drop', 'Where drum clips start'))}
      ${row('ton', sel('settings.answers.vt', VT, A.vt || 'first', 'Where tonal and vocal clips start'))}
      ${row('vox', `<span class="xsame">same as ton</span>`)}
      ${row('ful', `<span class="xsame">from its warp</span>`)}
      ${row('fill', `<span class="xsame">on the fill</span>`)}</div>
    <div class="xsub" title="Overrides the start above, e.g. drums from Chorus 1">Start at a part instead</div><div class="xtrio">${['drm', 'ton', 'vox'].map((t) => `<label class="xcell">${tc(t)}${sel('settings.answers.from_' + t, PARTS, A['from_' + t] || '')}</label>`).join('')}</div>
    <div class="xrow"><span>Quantize</span>${sel('settings.quant', QUANT, g('settings.quant') || 'Global')}</div>
    `)}
    ${fold('levels', 'Levels', sumLv, `
    <div class="xsub" title="Clip volume each stem starts at in Live">Start levels (dB)</div><div class="xtrio">${['drm', 'ton', 'vox'].map((t) => `<label class="xcell">${tc(t)}<input class="sel xnum" type="number" min="-60" max="-5" step="1" data-xp="start.${t}" value="${st[t] ?? (t === 'drm' ? -20 : -40)}" aria-label="${t} start level in dB"></label>`).join('')}</div>
    `)}
    ${fold('lf', 'Loops + fills', sumLf, `
    <div class="xrow"><span>Loop</span>${seg('settings.loopOn', [['On', 'On'], ['Off', 'Off']], g('settings.loopOn') || 'On')}</div>
    <div class="xrow"><span title="Cuts checked fills and part loops before renaming">Cut fills</span>${seg('settings.export.cut', [['yes', 'On'], ['no', 'Off']], ans.cut)}</div>
    `)}
    ${fold('names', 'Names', sumNames, `<div class="xsub">Names${rels.length && (S.xpPrev || []).length ? ` <span class="xsame">first ${Math.min(3, S.xpPrev.length)} files</span>` : ''}</div>${names}
    <button class="xlink" data-xpnames title="Same naming for every folder">Naming rule (every folder) in ⚙ › Names</button>
    <div class="trsub">⚙ keeps the finder and grid settings: they change the markers, not the files.</div>`)}</div>`
    + pfoot(`<button class="tb go" id="xpexport" ${run || !rels.length ? 'disabled' : ''}>Export ${rels.length} song${rels.length === 1 ? '' : 's'}</button>`);
}
async function xpExport() {
  const rels = xpRels(), ans = xpAnswers(); if (!rels.length) return;
  if (!confirm(`Export ${rels.length} song${rels.length === 1 ? '' : 's'}? Writes clip settings, ${ans.cut === 'yes' ? 'cuts fills and loops, ' : ''}then renames${ans.live === 'yes' ? ' and tags (close Live first)' : ''}. Undo rename puts names back.`)) return;
  localStorage.setItem('ans-export', JSON.stringify(Object.assign(JSON.parse(localStorage.getItem('ans-export') || '{}'), ans)));
  try { await api('/api/export', { answers: ans, rels }); toast(`Exporting ${rels.length} song${rels.length === 1 ? '' : 's'}…`, 4000); } catch (x) { toast(x.message, 7000); } refreshTray();
}
document.addEventListener('change', (e) => { const el = e.target.closest && e.target.closest('#proc [data-xp]'); if (!el || el.dataset.v != null) return; xpSet(el.dataset.xp, el.value); });
document.addEventListener('click', (e) => { if (!e.target.closest('[data-xpnames]')) return; S.prefSec = 'names'; localStorage.setItem('prefSec', 'names'); if (!S.settingsOpen && typeof COG !== 'undefined') COG.onclick(); else if (typeof showPrefSec === 'function') showPrefSec(); });
whenReady(procInit);

document.addEventListener('toggle', (e) => { const d = e.target; if (!d.dataset || !d.dataset.xf) return; S.xpOpen = S.xpOpen || new Set(); if (d.open) S.xpOpen.add(d.dataset.xf); else S.xpOpen.delete(d.dataset.xf); }, true);
