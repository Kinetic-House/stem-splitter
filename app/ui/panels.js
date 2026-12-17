'use strict';
// ---------- questions before a batch / an export (ADR 0070) ----------
const QS = {
  start: [  // Andy 03:34: no preset question; a new folder starts from everything learned so far (answers.from = 'all')
  ],
  _old: [
    ['from', 'Start from which preset?', 'A preset holds clip starts, felt tempo, grid and Scan’s beat numbers. This folder gets its own copy. The closest folder is pre-selected.', [['default', 'Default']]],
  ],
  export: [
    ['live', 'Write Live browser tags?', 'Close Live first. Tags (Key, e.g. Key|A#m, and stem type) go on after the rename.', [['yes', 'Yes'], ['no', 'No']]],
    ['flagged', 'Songs still flagged unsure?', '', [['hold', 'Hold them back'], ['export', 'Export them anyway']]],
  ],
};
let A = { mode: 'start', i: 0, ans: {} };
async function ask(mode) {
  A = { mode, i: 0, ans: JSON.parse(localStorage.getItem('ans-' + mode) || '{}') };
  if (mode === 'start') {  // Audit Dec 16: was asked in the old process panel's tray (Andy 03:35 Dec 13), which the v21 layout hides, so Scan N new showed nothing: now the pop-up box
    A.ans.from = 'all'; A.inTray = false;
    try { S.preview = await api('/api/batch/preview', { rels: S.startList || [], rescan: !!S.startList && S.startList === S.rescanList ? (S.rescanAll ? 'all' : true) : false }); } catch (x) { S.preview = null; }
  }
  if (mode === 'export') { S.renPrev = null; api('/api/export/preview', { rels: exportRels().slice(0, 12), answers: A.ans }).then((r) => { S.renPrev = r.examples; if ($('#overlay').style.display === 'flex') renderAsk(); }).catch(() => {}); }
  $('#overlay').style.display = 'flex'; renderAsk();
}
function renderAsk() {
  const Q = QS[A.mode], last = A.i >= Q.length, val = (q) => A.ans[q[0]] || q[3][0][0];
  const n = A.mode === 'start' ? (S.startList || []).length : exportRels().length;
  const cur = Q[Math.min(A.i, Q.length - 1)];
  const box = A.mode === 'start' && A.inTray ? $('#trask') : $('#dialog'); if (!box) return;
  box.innerHTML = `<div class="cap">${A.mode === 'start' ? 'Before listening' : 'Rename the files'} · ${n} song${n === 1 ? '' : 's'} · ${Math.min(A.i + 1, Q.length + 1)} of ${Q.length + 1}</div>
    <div class="prog"><div style="width:${Math.round((A.i + 1) / (Q.length + 1) * 100)}%"></div></div>
    <div class="q">${esc(last ? (A.mode === 'start' ? 'Ready to run' : 'Rename the files?') : cur[1])}</div>
    <div class="help">${esc(last ? (A.mode === 'start' ? 'The scan runs by itself and suggests Bar 1 for every song. Afterwards Check (the lightbulb) walks you through each song, one question at a time. Every 5 songs you set, Scan learns from them and shows whether that is helping.' : 'Renames the stems with their .asd, adds (ful) to the end of each full song\'s name, then writes tags. Nothing changes the warp. Undo rename puts every name back.') : cur[2])}</div>
    ${last && A.mode === 'export' ? `<div class="help" style="line-height:1.6;color:#ddd">${(S.renPrev || []).map((e) => `${esc(e.from)}<br><span class="mut">→</span> <b>${esc(e.to)}</b>`).join('<br>') || '<span class="mut">Working out the new names…</span>'}</div>` : ''}
    ${last && A.mode === 'start' && S.preview ? (() => { const v = S.preview; return `<div class="help" style="line-height:1.7;color:#ddd">${v.songs} song${v.songs === 1 ? '' : 's'}<br>
      ${v.stems ? `${ic('check', 12)} ${v.stems} have stems: reused (no cloud cost)<br>` : ''}${v.warped && !v.redo ? `${ic('check', 12)} ${v.warped} warped: warps kept<br>` : ''}
      ${v.damaged ? `<span style="color:#ff9b9b">${ic('xc', 12)} ${v.damaged} broken: skipped</span><br>` : ''}
      ${v.done ? `<span style="color:#ffd27a">${v.done} already done: left as they are (Re-run in Settings redoes them).</span><br>` : ''}
      ${v.redo ? `<span style="color:#ffd27a">${ic('redo', 12)} ${v.redo} already warped: run again from scratch${v.rescan ? ' (backed up: right-click the folder › Undo last rescan)' : ', old warps deleted (Keep finished songs is Off)'}</span><br>` : ''}
      ${v.run === 0 ? '<b style="color:#ff9b9b">Nothing to run: all picked songs are done.</b><br>' : ''}
      ${v.split ? `${v.split} to split on Modal: about $${v.cost.toFixed(2)}<br>` : ''}
      <span class="mut">Every file is fully decoded first; broken ones are set aside under Replace these files.</span></div>`; })() : ''}
    <div>${last ? Q.map((q, k) => `<button class="opt" data-goto="${k}">${esc(q[1].replace('?', ''))}: <b>${esc(q[3].find((o) => o[0] === val(q))[1])}</b></button>`).join('')
      : cur[3].map(([v, l]) => `<button class="opt ${val(cur) === v ? 'on' : ''}" data-v="${v}">${esc(l)}</button>`).join('')}</div>
    <div style="display:flex;gap:8px;margin-top:14px;align-items:center"><button class="tb" data-a="cancel">Cancel</button><div style="flex:1"></div>
    <button class="tb" data-a="back" ${A.i === 0 ? 'hidden' : ''}>Back</button>
    <button class="tb primary" data-a="next" style="min-height:30px;padding:0 14px" ${last && A.mode === 'start' && S.preview && S.preview.run === 0 ? 'disabled' : ''}>${last ? (A.mode === 'start' ? 'Start scan' : 'Rename') : 'Next'}</button></div>`;
  box.querySelector('[data-a="next"]').focus();
}
$('#dialog').addEventListener('click', (e) => askClick(e));
async function askClick(e) {
  const b = e.target.closest('button'); if (!b) return;
  const Q = QS[A.mode];
  if (b.dataset.v) { A.ans[Q[A.i][0]] = b.dataset.v; A.i++; return renderAsk(); }
  if (b.dataset.goto) { A.i = +b.dataset.goto; return renderAsk(); }
  if (b.dataset.a === 'cancel') { S.rescanList = null; $('#overlay').style.display = 'none'; if (A.inTray) { A.inTray = false; S.learnKey = null; learnTray(); } return; }
  if (b.dataset.a === 'back') { A.i = Math.max(0, A.i - 1); return renderAsk(); }
  if (b.dataset.a === 'next') {
    if (A.i < Q.length) { A.ans[Q[A.i][0]] = A.ans[Q[A.i][0]] || Q[A.i][3][0][0]; A.i++; return renderAsk(); }
    localStorage.setItem('ans-' + A.mode, JSON.stringify(A.ans));
    try { await api(A.mode === 'start' ? '/api/batch' : '/api/export', A.mode === 'start' ? { answers: A.ans, rels: S.startList, folder: S.startList && S.startList === S.rescanList && S.rescanFolder ? S.rescanFolder : S.folder, rescan: !!S.startList && S.startList === S.rescanList ? (S.rescanAll ? 'all' : true) : false } : { answers: A.ans, rels: exportRels() }); $('#overlay').style.display = 'none'; A.inTray = false; S.learnKey = null; if (S.rescanList) { S.rescanList = null; listChanged(); } refreshTray(); }
    catch (x) { status(x.message, 7000); }
  }
}

// ---------- settings (⚙) ----------
const NAME_Q = [
  ['nOrder', 'Order', ['BPM_Key Artist - Song (tag)', 'Key_BPM Artist - Song (tag)', 'Artist - Song - BPM_Key (tag)', 'Artist - Song - Key_BPM (tag)', 'Artist - Song - Key (tag)']],
  ['nKey', 'Key style', ['A#m', 'A#min', 'Bbm', 'Camelot (3A)']], ['nBpm', 'BPM', ['Whole (118)', '2 decimals (117.86)']],
  ['nOff', 'Beat offset', ['On (+1)', 'Off']], ['nClash', 'Duplicates', ['V2', 'Alt 2', '(2)']],
  ['nArt', 'Artist names', ['Plain (no apostrophes/accents)', 'Keep as tagged']]];
function nameExample(s) {
  const key = s.nKey === 'A#min' ? 'A#min' : s.nKey === 'Bbm' ? 'Bbm' : s.nKey.startsWith('Camelot') ? '3A' : 'A#m';
  const b = (s.nBpm || '').startsWith('2') ? '117.86' : '118', a = (s.nArt || '').startsWith('Plain') ? 'Dangelo' : "D'Angelo";
  const one = (tag, x) => { const o = s.nOrder || ''; const body = a + ' - Brown Sugar';
    const extra = x; if (o.startsWith('BPM_Key')) return `${b}_${key} ${body}${extra} (${tag})`; if (o.startsWith('Key_BPM')) return `${key}_${b} ${body}${extra} (${tag})`;
    if (o === 'Artist - Song - BPM_Key (tag)') return `${body} - ${b}_${key}${extra} (${tag})`; if (o === 'Artist - Song - Key_BPM (tag)') return `${body} - ${key}_${b}${extra} (${tag})`; return `${body} - ${key}${extra} (${tag})`; };
  const clash = s.nClash === '(2)' ? ' (2)' : ' ' + s.nClash;
  return [one('drm', ''), one('vox', (s.nOff || '').startsWith('On') ? ' +1' : ''), one('ton', ''), one('ton', clash)].join('\n');
}
// ---------- Beat finder: tunable numbers, scored live against the songs Andy teaches it with ----------
const TUNE_LABELS = { drop: ['Bar 1', { kick: 'Kick', bass: 'Bass', other: 'Keys, guitars, horns', drm: 'Whole kit', dens: 'Whole band' }],
  intro: ['Groove intro', { sim: 'Sounds like the groove', run: 'Lasts at least', loud: 'Loud enough', spread: 'Tempo steady within' }],
  start: ['Clip Starts', { drm: 'Drums level dB', ton: 'Tonal level dB', vox: 'Vocal level dB' }],
  fill: ['Drum fill', { on: 'Find drum fills', ratio: 'Busier than a normal bar by', shortest: 'Fill is at least', longest: 'Fill is at most' }] };
const TUNE_HINTS = { drop: 'Where the whole band kicks in (vocals ignored): each part\'s level vs the main groove. Ones too early? Turn up. Too late? Turn down.',
  intro: 'A grooving intro (drum break, bass riff) gets an Intro marker. Turn up for fewer Intros.',
  fill: 'The fill into Bar 1 (or the strongest later one) gets its own (fill) clip. False fills? Turn "busier by" up. Missed fills? Turn it down.' };
// how a Beat finder number reads to a musician: % of the groove, bars, or ± tempo
const tuneFmt = (fam, k, v) => fam === 'fill' && (k === 'shortest' || k === 'longest') ? `${v} beat${v == 1 ? '' : 's'}` : k === 'run' ? `${Math.round(v)} bars` : k === 'spread' ? `±${Math.round(v * 100)}%` : `${Math.round(v * 100)}%`;
// ADR 0089: the old teach-5-songs-per-group tuner panel (openTuner, spot checks, Apply to a group) was removed; the one learner learns from Confirms.
// ---------- one settings panel (ADR 0072): the shown preset's Scan's beat numbers + Grid, Stems, Clips; Names app-wide ----------
// the folder the settings are for: Learn = the open song's folder; Home and Export = the folder on screen (Home says "<folder> settings")
const curFolder = () => (S.song && S.tab === 'learn' ? S.song.split('/').slice(0, -1).join('/') : S.folder) || '';
async function openPanel(name) {
  S.pre = await api('/api/preset', name === undefined ? { folder: curFolder() } : { name, folder: curFolder() }); renderSettings();
}
let preT = 0;
function presetLater() { clearTimeout(preT); preT = setTimeout(async () => { const n = S.pre.name; const r = await api('/api/preset/save', { name: n, params: S.pre.params, folder: curFolder() }); if (S.pre && S.pre.name === n) { S.pre.score = r.score; S.pre.rerun = r.rerun; renderSettings(); } }, 400); }
// UI audit item 8 (Andy 20:52): a Live-style Preferences window, one section at a time, tabs on the left
const PREF_SECS = [['beat', 'Scan: beats'], ['grid', 'Grid'], ['clips', 'Clips'], ['stems', 'Stems'], ['names', 'Names'], ['rack', 'Song rack'], ['folders', 'Folders']];
const prefSec = () => { const k = S.prefSec || localStorage.getItem('prefSec') || 'beat'; return k === 'pickup' ? 'clips' : k; };  // the Pickup section went with the Pickup (Andy 2026-12-15)
function showPrefSec() { const k = prefSec(); $('#settings').querySelectorAll('.pbody>.card').forEach((c) => c.classList.toggle('on', c.dataset.sec === k)); $('#settings').querySelectorAll('.pnb').forEach((b) => b.classList.toggle('on', b.dataset.psec === k)); }
function renderSettings() {
  const s = S.settings, P = S.pre; if (!P) return;
  const pr = P.params, ps = pr.settings || (pr.settings = {}), sc = P.score || { right: 0, of: 0, songs: [] };
  const sel = (k, opts, v) => `<select class="sel" data-k="${k}">${opts.map((o) => `<option ${String(o) === String(v) ? 'selected' : ''}>${esc(o)}</option>`).join('')}</select>`;
  const psel = (k, opts, v) => `<select class="sel" data-p="${k}">${opts.map((o) => `<option ${String(o) === String(v) ? 'selected' : ''}>${esc(o)}</option>`).join('')}</select>`;
  const num = (k, v, lo, hi) => `<input class="sel" type="number" min="${lo}" max="${hi}" step="1" data-p="${k}" value="${v}" style="width:58px">`;
  const slider = (fam, k) => { const rg = (P.ranges[fam] || {})[k] || [0, 1], lo = Math.min(...rg), hi = Math.max(...rg), st = fam === 'intro' && k === 'run' ? 1 : fam === 'start' ? 1 : (hi - lo) / 40;
    if (fam === 'fill' && k === 'on') return `<label>${TUNE_LABELS[fam][1][k]}<input type="checkbox" data-p="${fam}.${k}" ${pr[fam][k] ? 'checked' : ''}></label>`;
    if (fam === 'fill' && (k === 'shortest' || k === 'longest')) return `<label>${TUNE_LABELS[fam][1][k]}<select class="sel" data-p="${fam}.${k}">${[1, 2, 4].map((n) => `<option value="${n}" ${+(pr[fam][k] ?? (k === 'longest' ? 4 : 1)) === n ? 'selected' : ''}>${tuneFmt('fill', k, n)}</option>`).join('')}</select></label>`;
    return `<label title="${esc(fam + '.' + k)}">${TUNE_LABELS[fam][1][k]}<span style="display:flex;gap:4px;align-items:center"><input type="range" min="${lo}" max="${hi}" step="${st}" value="${pr[fam][k]}" data-p="${fam}.${k}" style="flex:1;min-width:0"><span class="v" data-fmt="${fam}.${k}" style="width:44px;text-align:right">${tuneFmt(fam, k, +pr[fam][k])}</span></span></label>`; };
  const fam = (f, keys) => `<h4>${TUNE_LABELS[f][0]}</h4>${TUNE_HINTS[f] ? `<p>${esc(TUNE_HINTS[f])}</p>` : ''}${keys.map((k) => slider(f, k)).join('')}`;
  const lessons = sc.songs.map((r) => { const v = Object.values(r.rules || {}); const ok = v.filter((x) => x.ok).length;
    return `<div style="display:flex;gap:6px;font-size:12px;padding:1px 0"><button class="ltab" data-open="${esc(r.rel)}" style="flex:1;text-align:left;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(r.song)}">${esc(r.song.replace(/\.(flac|wav)$/i, ''))}</button><span style="color:${ok === v.length ? '#e0e0e0' : '#ffd27a'}">${ok}/${v.length}</span></div>`; }).join('');
  $('#settings').innerHTML = `<div style="display:flex;gap:8px;align-items:center;padding:8px 10px 0;flex-wrap:wrap">
      <b style="font-size:14px">Preferences</b><span style="color:#999">Preset</span>
      <select class="sel" id="presetpick">${P.options.map(([v, l]) => `<option value="${esc(v)}" ${v === P.name ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>
      <button class="tb" id="presaveas" title="Keep these settings as a named preset, e.g. Motown soul. Any folder can start from it or use it.">Save as…</button>
      ${P.name && !P.name.startsWith('Folder: ') ? '<button class="tb" id="predel" title="Delete this preset (folders keep their copies)">Delete</button>' : ''}
      ${P.folder != null && P.name !== 'Folder: ' + (P.folder || 'Music Stems') ? `<button class="tb go" id="preuse" title="Give ${esc((P.folder || 'Music Stems').split('/').pop())} a copy of this preset. Done songs change only when re-run.">Use for ${esc((P.folder || 'Music Stems').split('/').pop())}</button>` : ''}
      <span class="mut" style="font-size:12px">${P.name && !P.name.startsWith('Folder: ') ? 'Saved preset' : P.name ? 'Used by ' + (P.folders.length ? P.folders.map(esc).join(', ') : 'no folder yet') : 'Used by folders without their own preset'}</span>
      <div style="flex:1"></div>
      ${P.rerun ? `<button class="tb go" id="prerun" title="Re-run this folder's unset songs with this preset. Set songs and other folders aren't touched; old warps go to History.">Re-run ${P.rerun} unconfirmed song${P.rerun === 1 ? '' : 's'} in ${esc((P.folder || '').split('/').pop())}</button>` : ''}
      <button class="tb" id="setclose" aria-label="Close">${ic('x')}</button></div>
    <div class="prefs"><nav class="pnav" aria-label="Preferences sections">${PREF_SECS.map(([k, l], i) => (k === 'names' ? '<div class="pscope">App-wide</div>' : i === 0 ? '<div class="pscope">This folder</div>' : '') + `<button class="pnb ${prefSec() === k ? 'on' : ''}" data-psec="${k}">${l}</button>`).join('')}</nav><div class="pbody">
    <div class="card" data-sec="beat"><h3>Scan: beats</h3><p>Finds Bar 1, Intro and fills. Tunes itself from your Confirms.</p>
      <p class="keep">Every 5 songs you set, Scan tries better numbers and keeps only what scores better. See and undo it in What Scan learned.</p></div>
    <div class="card" data-sec="grid"><h3>Grid</h3><p>Finds beats and tempo. The backbeat (snare on 2 and 4) decides 70 vs 140 BPM and swing.</p>
      <label>Warp markers${psel('settings.markerEvery', ['Drift only', 'Every 2 bars', 'Every bar', 'Every 8 bars'], ps.markerEvery || 'Every 2 bars')}</label><p>On the kick of the 1. Bars with no clear hit are skipped.</p>
      <label>Let the band drift up to<span>${num('settings.driftMs', ps.driftMs ?? 30, 5, 100)} ms</span></label><p>Past that, the bar's 1 gets a warp marker (for live drummers).</p>
      <label>Flag the song if the grid misses the drums by<span>${num('settings.offDrumsMs', ps.offDrumsMs ?? 20, 5, 100)} ms</span></label><p>Catches songs that would flam against a click.</p>
</div>
    <div class="card" data-sec="stems"><h3>Stems</h3><p>Drums, vocals and tonal (the rest), as FLAC, all on the full song's warp. A clip starts on the first bar louder than:</p>
      ${['drm', 'ton', 'vox'].map((t) => `<label><b style="color:${TXTC[t] || TAGC[t]}">(${t})</b><span>${num('start.' + t, pr.start[t], -60, -5)} dB</span></label>`).join('')}
      <label>Flag stems quieter than usual by${psel('settings.gainWarnDb', [20, 24, 30], Math.max(20, ps.gainWarnDb ?? 20))}</label><p>dB, vs the same stem in this folder's other songs (near-empty stems).</p></div>
    <div class="card" data-sec="clips"><h3>Clips</h3>
      ${[
         ['feel', 'Felt tempo', [['auto', 'As it feels'], ['half', 'Always half time']]]].map(([k, l, o]) => `<label>${l}<select class="sel" data-p="settings.answers.${k}">${o.map(([v, t]) => `<option value="${v}" ${((ps.answers || {})[k] || o[0][0]) === v ? 'selected' : ''}>${esc(t)}</option>`).join('')}</select></label>`).join('')}
      <label>Loop${psel('settings.loopOn', ['Off', 'On'], ps.loopOn || 'On')}</label>
      ${['ful', 'drm', 'ton', 'vox', 'fill'].map((t) => `<label><span>Launch <b style="color:${(TXTC[t] || TAGC[t] || COLORS[t])}">(${t})</b></span>${psel('settings.launch.' + t, LAUNCH, (ps.launch || {})[t] || (t === 'fill' ? 'Gate' : 'Trigger'))}</label>`).join('')}
      <label>Quantize${psel('settings.quant', QUANT, ps.quant || 'Global')}</label>
    </div>
    <div class="card" data-sec="names"><h3>Names <span class="mut" style="font-size:12px;font-weight:400">same for every folder</span></h3><p>Applied at Export. .asd files move with the audio.</p>${NAME_Q.map(([k, l, o]) => `<label>${l}${sel(k, o, s[k])}</label>`).join('')}<div class="ex">${esc(nameExample(s))}</div>      <h4>Folders</h4>
    </div>
    <div class="card" data-sec="rack"><h3>Song rack <span class="mut" style="font-size:12px;font-weight:400">pad layouts</span></h3><p>Each song can have its own pad layout. Songs without one use the shared layout.</p>
      <div class="rkprefs"><button class="tb" data-rk="setdef" ${S.rk && S.rk.rack ? '' : 'disabled'} title="Songs without their own layout start from this one">Use this song's pad layout for all songs</button>
      <button class="tb" data-rk="reset" ${S.rk && S.rk.own ? '' : 'disabled'} title="Drop this song's own layout: it follows the shared one again">Put this song back on the shared layout</button></div>
      <p>${S.rk ? (S.rk.own ? 'This song has its own layout.' : 'This song uses the shared layout.') : 'Open a song to change its layout.'}</p></div>
    <div class="card" data-sec="folders"><h3>Folders <span class="mut" style="font-size:12px;font-weight:400">same for every folder</span></h3>
      <label>Watched folders start${sel('watchStart', ['On', 'Off'], s.watchStart || 'On')}</label>
      <label>Pick up after a restart${sel('autoResume', ['On', 'Off'], s.autoResume || 'On')}</label>
      <label>Scroll speed${sel('scrollSpeed', ['Slow', 'Medium', 'Fast'], s.scrollSpeed || 'Slow')}</label><p>How far a mouse or trackpad swipe moves the waveform.</p>
      <label>Songs at once${sel('parallel', ['1', '2', '3', '4'], String(s.parallel || 2))}</label><p>Songs scanned side by side. Each needs ~1.5 GB; the app waits if memory runs low. 2 is safe on 16 GB with Live open.</p>
      <label>Split as songs land${sel('streamSplit', ['On', 'Off'], s.streamSplit === true || s.streamSplit === 'On' ? 'On' : 'Off')}</label><p>On: each song is split as soon as it passes Check, and scanned when its stems are back. Off: songs go up in groups of 20.</p>
      <label>Keep finished songs${sel('keepDone', ['On', 'Off'], s.keepDone || 'On')}</label><p>On: Start skips songs with stems and a warp. Off: Start redoes them, deleting their warp and Bar 1 (no backup).</p>
      <h4>Learn</h4>
      <label>→ skips to likely changes${sel('railsSkip', ['On', 'Off'], s.railsSkip || 'On')}</label><p>While you tap parts, → jumps to 2 bars before the next likely change.</p>
      <label>Show likely-change marks${sel('railsTicks', ['Off', 'On'], s.railsTicks || 'Off')}</label><p>Orange ticks at likely changes while you tap parts. Off so they don't sway you.</p></div>
  </div>`;
  // help lines become an ⓘ on their setting (hover to read), so the panel shows only the settings (Andy 2026-12-12)
  $('#settings').querySelectorAll('.card p:not(.keep)').forEach((p) => {
    let t = p.previousElementSibling; while (t && !/^(LABEL|H3|H4)$/.test(t.tagName)) t = t.previousElementSibling;
    if (!t) return;
    let i = t.querySelector('.tipi');
    if (!i) { i = document.createElement('span'); i.className = 'tipi'; i.innerHTML = ic('info', 12); i.dataset.tip = '';
      if (t.tagName === 'LABEL') {  // keep the label's text and its ⓘ together as the label's first flex item
        const w = document.createElement('span'), first = t.firstChild;
        if (first && first.nodeType === 3) { t.insertBefore(w, first); w.appendChild(first); } else if (first && first.tagName === 'SPAN' && !first.querySelector('input,select')) { t.insertBefore(w, first); w.appendChild(first); } else t.insertBefore(w, first);
        w.appendChild(i);
      } else t.appendChild(i); }
    i.dataset.tip = (i.dataset.tip ? i.dataset.tip + '\n\n' : '') + p.textContent.trim();
    p.remove();
  });
  showPrefSec();
}
function setPre(path, v) { const ks = path.split('.'); let o = S.pre.params; ks.slice(0, -1).forEach((k) => { o = o[k] || (o[k] = {}); }); o[ks[ks.length - 1]] = v; }
$('#settings').addEventListener('input', (e) => { const el = e.target; if (!el.dataset.p || el.type !== 'range') return; setPre(el.dataset.p, +el.value); const v = el.parentElement.querySelector('.v'); if (v) v.textContent = v.dataset.fmt ? tuneFmt(...v.dataset.fmt.split('.'), +el.value) : +(+el.value).toFixed(2); presetLater(); });
$('#settings').addEventListener('toggle', (e) => { if (e.target.id === 'finetune') S.fineOpen = e.target.open; }, true);
document.body.insertAdjacentHTML('beforeend', '<div id="tipbox"></div>');
document.addEventListener('mouseover', (e) => { const i = e.target.closest && e.target.closest('.tipi'), b = $('#tipbox'); if (!i) { b.style.display = 'none'; return; }
  b.textContent = i.dataset.tip; b.style.display = 'block'; const r = i.getBoundingClientRect(), w = b.offsetWidth, h = b.offsetHeight;
  b.style.left = Math.max(6, Math.min(innerWidth - w - 6, r.left - 10)) + 'px'; b.style.top = (r.bottom + 6 + h > innerHeight ? r.top - h - 6 : r.bottom + 6) + 'px'; });
$('#settings').addEventListener('change', async (e) => {
  const el = e.target;
  if (el.id === 'presetpick') return openPanel(el.value);
  if (el.dataset.p) { const v = el.type === 'checkbox' ? (el.checked ? 1 : 0) : /^-?\d+(\.\d+)?$/.test(el.value) ? +el.value : el.value; setPre(el.dataset.p, v); presetLater(); return; }
  const k = el.dataset.k; if (!k) return;
  const v = /^-?\d+$/.test(el.value) ? +el.value : el.value;
  S.settings[k] = v; S.settings = await api('/api/settings', S.settings); renderSettings(); listChanged(); renderTray();
});
$('#settings').addEventListener('click', async (e) => {
  if (e.target.closest('#presaveas')) { const n = prompt('Name this preset (e.g. Motown soul):', ''); if (!n || !n.trim()) return;
    if ((S.pre.options || []).some(([v]) => v === n.trim()) && !confirm(`"${n.trim()}" already exists. Replace it?`)) return;
    try { S.pre = await api('/api/preset/saveas', { new: n.trim(), params: S.pre.params, folder: curFolder() }); renderSettings(); status(`Saved preset "${n.trim()}".`); } catch (x) { status(String(x.message || x), 5000); } return; }
  if (e.target.closest('#predel')) { const n = S.pre.name; if (!confirm(`Delete preset "${n}"? Folders keep their copies.`)) return;
    S.pre = await api('/api/preset/delete', { name: n, folder: curFolder() }); renderSettings(); status(`Deleted "${n}".`); return; }
  if (e.target.closest('#preuse')) { const f = curFolder(), n = S.pre.name, fn = (f || 'Music Stems').split('/').pop();
    if (!confirm(`Use "${n ? n.replace(/^Folder: /, '') : 'Default'}" for ${fn}?\n\n${fn} gets its own copy, replacing its current settings. Done songs change only when re-run.`)) return;
    S.pre = await api('/api/preset/use', { name: n, folder: f }); renderSettings(); status(`${fn} now uses a copy of "${n ? n.replace(/^Folder: /, '') : 'Default'}".`); return; }
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.psec) { S.prefSec = b.dataset.psec; localStorage.setItem('prefSec', S.prefSec); return showPrefSec(); }
  if (b.id === 'setclose') return COG.click();
  if (b.dataset.open) return openSong(b.dataset.open);
  if (b.id === 'prerun') { if (!confirm(`Re-run ${S.pre.rerun} unset song(s) with these settings? Set songs aren't touched; old warps go to History.`)) return;
    try { const r = await api('/api/preset/rerun', { name: S.pre.name, folder: curFolder() }); status(`${r.rerun} song(s) re-running.`); refreshTray(); openPanel(S.pre.name); } catch (x) { status(x.message); } }
});
COG.onclick = async () => { S.settingsOpen = !S.settingsOpen; if (S.settingsOpen) await openPanel(); $('#settings').style.display = S.settingsOpen ? 'flex' : 'none'; COG.classList.toggle('on', S.settingsOpen); };

// ---------- resizable panes ----------
// Andy 14:44 Dec 15: the panels have fixed sizes, no drag handles: the left panel is the same width for Folders and
// Process, and the top half (left panel + library) keeps 45% of the window (at least 380 px)
const sizes = { padsW: 360, filesW: 320, libH: 340, libFrac: 0.40 };  // Andy 2026-12-16 v21: library about 40%, waveform 60%
// Andy 23:56: the library and the waveform keep the same share of the window as it's resized
function applySizes() { if (sizes.libFrac) sizes.libH = Math.max(110, Math.round(sizes.libFrac * innerHeight));
  // Andy 04:54 Dec 15: the waveform can't grow so tall that the left panel and library get squashed: the top half keeps
  // at least 45% of the window (380 px on small screens), also when the window is resized
  const minTop = Math.min(innerHeight - 220, Math.max(300, Math.round(innerHeight * 0.40))); if (sizes.libH < minTop) sizes.libH = minTop;
  // Andy 2026-12-15 15:55 (thread "Grill the app's balance and layout"): while learning, the song list shrinks to about
  // 3 rows and the waveform gets about 70% of the window (the list is locked in Learn anyway)
  if (typeof rkLowH === 'function' && rkLowH()) { const tb = $('#topbar'); sizes.libH = Math.max(sizes.libH, innerHeight - (tb ? tb.offsetHeight : 38) - rkLowH()); }
  // Andy 20:09 Dec 16: the bottom panel is the same height on Home, Tests and Export (Home's), also while learning
  // (replaces the Dec 15 15:55 smaller list in Learn)
  $('#panes').style.height = sizes.libH + 'px'; }
localStorage.removeItem('sizes');  // the old dragged sizes are no longer used
whenReady(fitWindow);
// below ~1100 px the page tightens up (body.narrow)
function fitWindow() { document.body.classList.toggle('narrow', innerWidth < 1100); applySizes(); fitCols(); }
addEventListener('resize', () => { clearTimeout(fitWindow.t); fitWindow.t = setTimeout(() => { fitWindow(); draw(); drawMinis(); }, 60); });

