'use strict';
// ---------- questions before a batch / an export (ADR 0070) ----------
const QS = {
  start: [  // Andy 03:34: no preset question; a new folder starts from everything learned so far (answers.from = 'all')
  ],
  _old: [
    ['from', 'Start from which preset?', 'A preset is the whole recipe: where clips start, the pickup, felt tempo, grid and Beat finder numbers. This folder gets its own copy, and your fixes in review teach it. The closest folder is pre-selected.', [['default', 'Default']]],
  ],
  export: [
    ['live', 'Write Live browser tags?', 'Live must be closed: tags go on after the rename, because Live keys them by file name. Tags: Key (e.g. Key|A#m) and stem type.', [['yes', 'Yes'], ['no', 'No']]],
    ['flagged', 'Songs still flagged ⚑ unsure?', '', [['hold', 'Hold them back'], ['export', 'Export them anyway']]],
  ],
};
let A = { mode: 'start', i: 0, ans: {} };
async function ask(mode) {
  A = { mode, i: 0, ans: JSON.parse(localStorage.getItem('ans-' + mode) || '{}') };
  if (mode === 'start') {  // Andy 03:35: asked inside the learn tray's step 1, not in a pop-up
    A.ans.from = 'all'; A.inTray = true;
    try { S.preview = await api('/api/batch/preview', { rels: S.startList || [] }); } catch (x) { S.preview = null; }
    S.learnKey = null; learnTray(); return renderAsk();
  }
  if (mode === 'export') { S.renPrev = null; api('/api/export/preview', { rels: exportRels().slice(0, 12), answers: A.ans }).then((r) => { S.renPrev = r.examples; if ($('#overlay').style.display === 'flex') renderAsk(); }).catch(() => {}); }
  $('#overlay').style.display = 'flex'; renderAsk();
}
function renderAsk() {
  const Q = QS[A.mode], last = A.i >= Q.length, val = (q) => A.ans[q[0]] || q[3][0][0];
  const n = A.mode === 'start' ? (S.startList || []).length : exportRels().length;
  const cur = Q[Math.min(A.i, Q.length - 1)];
  const box = A.mode === 'start' && A.inTray ? $('#trask') : $('#dialog'); if (!box) return;
  box.innerHTML = `<div class="cap">${A.mode === 'start' ? 'Before listening' : 'Rename the files'} · ${n} songs · ${Math.min(A.i + 1, Q.length + 1)} of ${Q.length + 1}</div>
    <div class="prog"><div style="width:${Math.round((A.i + 1) / (Q.length + 1) * 100)}%"></div></div>
    <div class="q">${esc(last ? (A.mode === 'start' ? 'Ready to run' : 'Rename the files?') : cur[1])}</div>
    <div class="help">${esc(last ? (A.mode === 'start' ? 'The scan runs by itself and suggests The One for every song. Afterwards the Answer tab asks you about the ones it was unsure of. Every 5 songs you Confirm, the app learns from them and shows whether that is helping.' : 'Renames the stems with their .asd, adds (ful) to the end of each full song\'s name, then writes tags. Nothing changes the warp. Undo rename puts every name back.') : cur[2])}</div>
    ${last && A.mode === 'export' ? `<div class="help" style="line-height:1.6;color:#ddd">${(S.renPrev || []).map((e) => `${esc(e.from)}<br><span class="mut">→</span> <b>${esc(e.to)}</b>`).join('<br>') || '<span class="mut">Working out the new names…</span>'}</div>` : ''}
    ${last && A.mode === 'start' && S.preview ? (() => { const v = S.preview; return `<div class="help" style="line-height:1.7;color:#ddd">${v.songs} songs<br>
      ${v.stems ? `✓ ${v.stems} already have stems: reused (no Modal cost)<br>` : ''}${v.warped && !v.redo ? `✓ ${v.warped} already warped: your warps are kept<br>` : ''}
      ${v.damaged ? `<span style="color:#ff9b9b">✕ ${v.damaged} broken files: skipped (Replace these files)</span><br>` : ''}
      ${v.done ? `<span style="color:#ffd27a">${v.done} already done (stems and a warp): left as they are. To redo one, open it and change it, or use Re-run in Settings.</span><br>` : ''}
      ${v.redo ? `<span style="color:#ffd27a">↻ ${v.redo} already warped: run again: their old warps are deleted (Keep finished songs is Off)</span><br>` : ''}
      ${v.run === 0 ? '<b style="color:#ff9b9b">Nothing to run: every picked song is already done.</b><br>' : ''}
      ${v.split ? `${v.split} to split on Modal: about $${v.cost.toFixed(2)}<br>` : ''}
      <span class="mut">Every file is fully decoded first; broken ones are set aside under Replace these files.</span></div>`; })() : ''}
    <div>${last ? Q.map((q, k) => `<button class="opt" data-goto="${k}">${esc(q[1].replace('?', ''))}: <b>${esc(q[3].find((o) => o[0] === val(q))[1])}</b></button>`).join('')
      : cur[3].map(([v, l]) => `<button class="opt ${val(cur) === v ? 'on' : ''}" data-v="${v}">${esc(l)}</button>`).join('')}</div>
    <div style="display:flex;gap:8px;margin-top:14px;align-items:center"><button class="tb" data-a="cancel">Cancel</button><div style="flex:1"></div>
    <button class="tb" data-a="back" ${A.i === 0 ? 'hidden' : ''}>Back</button>
    <button class="tb primary" data-a="next" style="min-height:30px;padding:0 14px" ${last && A.mode === 'start' && S.preview && S.preview.run === 0 ? 'disabled' : ''}>${last ? (A.mode === 'start' ? 'Listen to the folder' : 'Rename') : 'Next'}</button></div>`;
  box.querySelector('[data-a="next"]').focus();
}
$('#dialog').addEventListener('click', (e) => askClick(e));
async function askClick(e) {
  const b = e.target.closest('button'); if (!b) return;
  const Q = QS[A.mode];
  if (b.dataset.v) { A.ans[Q[A.i][0]] = b.dataset.v; A.i++; return renderAsk(); }
  if (b.dataset.goto) { A.i = +b.dataset.goto; return renderAsk(); }
  if (b.dataset.a === 'cancel') { $('#overlay').style.display = 'none'; if (A.inTray) { A.inTray = false; S.learnKey = null; learnTray(); } return; }
  if (b.dataset.a === 'back') { A.i = Math.max(0, A.i - 1); return renderAsk(); }
  if (b.dataset.a === 'next') {
    if (A.i < Q.length) { A.ans[Q[A.i][0]] = A.ans[Q[A.i][0]] || Q[A.i][3][0][0]; A.i++; return renderAsk(); }
    localStorage.setItem('ans-' + A.mode, JSON.stringify(A.ans));
    try { await api(A.mode === 'start' ? '/api/batch' : '/api/export', A.mode === 'start' ? { answers: A.ans, rels: S.startList, folder: S.folder } : { answers: A.ans, rels: exportRels() }); $('#overlay').style.display = 'none'; A.inTray = false; S.learnKey = null; refreshTray(); }
    catch (x) { toast(x.message, 7000); }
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
const TUNE_LABELS = { drop: ['The One', { kick: 'Kick', bass: 'Bass', other: 'Keys, guitars, horns', drm: 'Whole kit', dens: 'Whole band' }],
  intro: ['Groove intro', { sim: 'Sounds like the groove', run: 'Lasts at least', loud: 'Loud enough', spread: 'Tempo steady within' }],
  start: ['Clip Starts + Pickup', { drm: 'Drums level dB', ton: 'Tonal level dB', vox: 'Vocal level dB', pickup: 'Pickup from beat' }],
  fill: ['Drum fill', { on: 'Find drum fills', ratio: 'Fill is busier than a normal bar by', shortest: 'Fill is at least', longest: 'Fill is at most' }] };
const TUNE_HINTS = { drop: 'Where the whole band kicks in, not the vocals. Each part must be at least this loud compared with the main groove. If Ones land too early (on a build or a fill), turn these up; if they land too late, turn them down.',
  intro: 'An intro that already grooves before The One (a drum break, a bass riff) gets an Intro marker. Turn these up for fewer Intros.',
  fill: 'A drum fill gets its own (fill) clip: the one leading into The One, or else the strongest one later in the song. Getting fills where there are none? Turn "busier by" up. Missing real fills? Turn it down. Teach sets these from the Fill boxes on your lessons (a lesson with no Fill box teaches "no fill here").' };
// how a Beat finder number reads to a musician: % of the groove, bars, or ± tempo
const tuneFmt = (fam, k, v) => fam === 'fill' && (k === 'shortest' || k === 'longest') ? `${v} beat${v == 1 ? '' : 's'}` : k === 'run' ? `${Math.round(v)} bars` : k === 'spread' ? `±${Math.round(v * 100)}%` : `${Math.round(v * 100)}%`;
const RULE_NAME = { drop: 'The One', intro: 'Intro', start_drm: 'drm Start', start_ton: 'ton Start', start_vox: 'vox Start', fill: 'Fill' };
// ADR 0089: the old teach-5-songs-per-group tuner panel (openTuner, spot checks, Apply to a group) was removed; the one learner learns from Confirms.
// ---------- one settings panel (ADR 0072): the shown preset's Beat finder numbers + Grid, Stems, Clips; Names app-wide ----------
const curFolder = () => (S.song ? S.song.split('/').slice(0, -1).join('/') : S.folder) || '';
async function openPanel(name) {
  S.pre = await api('/api/preset', name === undefined ? { folder: curFolder() } : { name, folder: curFolder() }); renderSettings();
}
let preT = 0;
function presetLater() { clearTimeout(preT); preT = setTimeout(async () => { const n = S.pre.name; const r = await api('/api/preset/save', { name: n, params: S.pre.params, folder: curFolder() }); if (S.pre && S.pre.name === n) { S.pre.score = r.score; S.pre.rerun = r.rerun; renderSettings(); } }, 400); }
// UI audit item 8 (Andy 20:52): a Live-style Preferences window, one section at a time, tabs on the left
const PREF_SECS = [['beat', 'Beat finder'], ['grid', 'Grid'], ['clips', 'Clips'], ['stems', 'Stems'], ['pickup', 'Pickup & loops'], ['names', 'Names'], ['folders', 'Folders']];
const prefSec = () => S.prefSec || localStorage.getItem('prefSec') || 'beat';
function showPrefSec() { const k = prefSec(); $('#settings').querySelectorAll('.pbody>.card').forEach((c) => c.classList.toggle('on', c.dataset.sec === k)); $('#settings').querySelectorAll('.pnb').forEach((b) => b.classList.toggle('on', b.dataset.psec === k)); }
function renderSettings() {
  const s = S.settings, P = S.pre; if (!P) return;
  const pr = P.params, ps = pr.settings || (pr.settings = {}), sc = P.score || { right: 0, of: 0, songs: [] };
  const sel = (k, opts, v) => `<select class="sel" data-k="${k}">${opts.map((o) => `<option ${String(o) === String(v) ? 'selected' : ''}>${esc(o)}</option>`).join('')}</select>`;
  const psel = (k, opts, v) => `<select class="sel" data-p="${k}">${opts.map((o) => `<option ${String(o) === String(v) ? 'selected' : ''}>${esc(o)}</option>`).join('')}</select>`;
  const num = (k, v, lo, hi) => `<input class="sel" type="number" min="${lo}" max="${hi}" step="1" data-p="${k}" value="${v}" style="width:58px">`;
  const slider = (fam, k) => { const rg = (P.ranges[fam] || {})[k] || [0, 1], lo = Math.min(...rg), hi = Math.max(...rg), st = fam === 'intro' && k === 'run' ? 1 : fam === 'start' && k !== 'pickup' ? 1 : (hi - lo) / 40;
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
      ${P.name && !P.name.startsWith('Folder: ') ? '<button class="tb" id="predel" title="Delete this saved preset. Folders using a copy of it keep their copy.">Delete</button>' : ''}
      ${P.folder != null && P.name !== 'Folder: ' + (P.folder || 'Music Stems') ? `<button class="tb go" id="preuse" title="Give ${esc((P.folder || 'Music Stems').split('/').pop())} a copy of this preset. Its songs keep their Ones until you re-run them.">Use for ${esc((P.folder || 'Music Stems').split('/').pop())}</button>` : ''}
      <span class="mut" style="font-size:12px">${P.name && !P.name.startsWith('Folder: ') ? 'Saved preset: a folder can start from it or use a copy' : P.name ? 'Used by ' + (P.folders.length ? P.folders.map(esc).join(', ') : 'no folder yet') : 'Used by folders without their own preset'}</span>
      <div style="flex:1"></div>
      ${P.rerun ? `<button class="tb go" id="prerun" title="Re-run The One, warp and clips of the open folder's unconfirmed songs with this preset (other folders are never touched). Songs you confirmed are never touched; old warps go to the history.">Re-run ${P.rerun} unconfirmed song${P.rerun === 1 ? '' : 's'} in ${esc((P.folder || '').split('/').pop())}</button>` : ''}
      <button class="tb" id="setclose" aria-label="Close">✕</button></div>
    <div class="prefs"><nav class="pnav" aria-label="Preferences sections">${PREF_SECS.map(([k, l], i) => (k === 'names' ? '<div class="pscope">App-wide</div>' : i === 0 ? '<div class="pscope">This folder</div>' : '') + `<button class="pnb ${prefSec() === k ? 'on' : ''}" data-psec="${k}">${l}</button>`).join('')}</nav><div class="pbody">
    <div class="card" data-sec="beat"><h3>Beat finder</h3><p>Finds where The One, Intro and Fill land. It sets its own numbers from the songs you confirm.</p>
      <p class="keep">One learner for the whole library: every 5 confirmed songs it tries better numbers and checks them on the scoreboard; only changes that help go in. See Tuning › Learning for every lesson, the songs it changed and Undo.</p></div>
    <div class="card" data-sec="grid"><h3>Grid</h3><p>Finds the beats and the tempo. Listens for the backbeat (snare on 2 and 4) to decide 70 vs 140 BPM and swing mix-ups.</p>
      <label>Warp markers${psel('settings.markerEvery', ['Drift only', 'Every 2 bars', 'Every bar', 'Every 8 bars'], ps.markerEvery || 'Every 2 bars')}</label><p>Pinned to the kick on the 1. Bars with no clear hit are skipped.</p>
      <label>Let the band drift up to<span>${num('settings.driftMs', ps.driftMs ?? 30, 5, 100)} ms</span></label><p>Then that bar's 1 gets its own warp marker. For live drummers who push and pull.</p>
      <label>Flag the song if the grid misses the drums by<span>${num('settings.offDrumsMs', ps.offDrumsMs ?? 20, 5, 100)} ms</span></label><p>So you only check songs that would sound flammed against a click.</p>
</div>
    <div class="card" data-sec="stems"><h3>Stems</h3><p>Drums, vocals and tonal (everything else), as FLAC. Every stem uses the full song's warp, so they stay locked together. Each stem's clip starts on the first bar where it gets louder than:</p>
      ${['drm', 'ton', 'vox'].map((t) => `<label><b style="color:${TXTC[t] || TAGC[t]}">(${t})</b><span>${num('start.' + t, pr.start[t], -60, -5)} dB</span></label>`).join('')}
      <label>Warn if a stem is quieter than usual by${psel('settings.gainWarnDb', [20, 24, 30], Math.max(20, ps.gainWarnDb ?? 20))}</label><p>dB, compared with the same stem in other songs in this folder. Only flags a stem that's really noticeably quiet (near empty).</p></div>
    <div class="card" data-sec="clips"><h3>Clips</h3>
      ${[['drm', 'Drum clips start', [['drop', 'On The One'], ['intro', 'On the Intro'], ['first', 'First hit\'s bar']]],
         ['vt', 'Vocal and tonal clips start', [['first', 'Their first note\'s bar'], ['drop', 'On The One'], ['intro', 'On the Intro']]],
         ...[['drm', 'Drums'], ['ton', 'Tonal'], ['vox', 'Vocals']].map(([t, nm]) => [`from_${t}`, `${nm} start at a part (overrides the above)`, [['', 'No, use the rule above']].concat(['Intro', 'Verse 1', 'Pre 1', 'Chorus 1', 'Verse 2', 'Chorus 2', 'Bridge 1', 'Instrumental 1'].map((x) => [`part:${x}`, x]))]),
         ['feel', 'Felt tempo', [['auto', 'As it feels'], ['half', 'Always half time']]]].map(([k, l, o]) => `<label>${l}<select class="sel" data-p="settings.answers.${k}">${o.map(([v, t]) => `<option value="${v}" ${((ps.answers || {})[k] || o[0][0]) === v ? 'selected' : ''}>${esc(t)}</option>`).join('')}</select></label>`).join('')}
      <label>Loop${psel('settings.loopOn', ['Off', 'On'], ps.loopOn || 'On')}</label>
      ${['ful', 'drm', 'ton', 'vox', 'fill'].map((t) => `<label><span>Launch <b style="color:${(TXTC[t] || TAGC[t] || COLORS[t])}">(${t})</b></span>${psel('settings.launch.' + t, LAUNCH, (ps.launch || {})[t] || (t === 'fill' ? 'Gate' : 'Trigger'))}</label>`).join('')}
      <label>Quantize${psel('settings.quant', QUANT, ps.quant || 'Global')}</label>
    </div>
    <div class="card" data-sec="pickup"><h3>Pickup &amp; loops</h3>
      <h4>Pickup</h4>
      <p>A lead-in before the 1: a drum pickup, a "Yeah!", a horn stab.</p>
      <p>The app finds it: a first sound on the &amp; of 3, beat 4 or the &amp; of 4 gets a Pickup marker there. Drag it if it's wrong.</p>
      <label>Clip starts<select class="sel" data-p="settings.answers.pick">${[['next', 'on the next 1'], ['bar', 'on the pickup\'s bar']].map(([v, t]) => `<option value="${v}" ${((ps.answers || {}).pick || 'next') === v ? 'selected' : ''}>${t}</option>`).join('')}</select></label>
      <p>On the next 1, the lead-in sits just before the clip. On the pickup's bar, you hear the lead-in when you launch it. Anything that starts earlier in the bar counts as a real intro bar.</p>
      <h4>Loops</h4>
      <label><span>Make <b style="color:${TAGC.ton || COLORS.ton}">(loop1)</b> <b style="color:${TAGC.ton || COLORS.ton}">(loop2)</b></span>${psel('settings.sections', ['Off', 'On'], ps.sections || 'On')}</label><p>Two loops of the tonal stem: A from the calmer part (often a verse), B from the busiest part (often a chorus or solo). Cut where the new part has fully taken over. Same clip settings as (ton), loop on.</p>
      <label>Loop length (bars)${psel('settings.sectionBars', ['4', '8', '16'], String(ps.sectionBars || 8))}</label></div>
    <div class="card" data-sec="names"><h3>Names <span class="mut" style="font-size:12px;font-weight:400">same for every folder</span></h3><p>Runs at Export, after review. .asd files move with the audio.</p>${NAME_Q.map(([k, l, o]) => `<label>${l}${sel(k, o, s[k])}</label>`).join('')}<div class="ex">${esc(nameExample(s))}</div>      <h4>Folders</h4>
    </div>
    <div class="card" data-sec="folders"><h3>Folders <span class="mut" style="font-size:12px;font-weight:400">same for every folder</span></h3>
      <label>Watched folders start${sel('watchStart', ['On', 'Off'], s.watchStart || 'On')}</label>
      <label>Pick up after a restart${sel('autoResume', ['On', 'Off'], s.autoResume || 'On')}</label>
      <label>Scroll speed${sel('scrollSpeed', ['Slow', 'Medium', 'Fast'], s.scrollSpeed || 'Slow')}</label><p>How far a swipe on the mouse or trackpad slides the waveform. Slow is about a third of the old speed (Magic Mouse).</p>
      <label>Songs at once${sel('parallel', ['1', '2', '3', '4'], String(s.parallel || 2))}</label><p>How many songs the batch listens to side by side (beats, The One, parts, key). More is faster but each needs about 1.5 GB; the app waits when the Mac runs short of memory. On the 16 GB Mac with Live open, 2 is the safe pick. 1 = one at a time.</p>
      <label>Split as songs land${sel('streamSplit', ['On', 'Off'], s.streamSplit === true || s.streamSplit === 'On' ? 'On' : 'Off')}</label><p>On: one cloud run for the whole batch. Each song is uploaded and split as soon as it passes Check (WAVs go up packed as FLAC, same sound), and its listening starts as soon as its stems are back. Off: songs go up in groups of 20.</p>
      <label>Keep finished songs${sel('keepDone', ['On', 'Off'], s.keepDone || 'On')}</label><p>On: Start skips songs that already have stems and a warp. Off: Start runs them again from the grid. Their old warp is deleted (no backup) and their The One is cleared.</p></div>
  </div>`;
  // help lines become an ⓘ on their setting (hover to read), so the panel shows only the settings (Andy 2026-12-12)
  $('#settings').querySelectorAll('.card p:not(.keep)').forEach((p) => {
    let t = p.previousElementSibling; while (t && !/^(LABEL|H3|H4)$/.test(t.tagName)) t = t.previousElementSibling;
    if (!t) return;
    let i = t.querySelector('.tipi');
    if (!i) { i = document.createElement('span'); i.className = 'tipi'; i.textContent = 'ⓘ'; i.dataset.tip = '';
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
  S.settings[k] = v; S.settings = await api('/api/settings', S.settings); renderSettings(); S.trayKey = null; renderTray();
});
$('#settings').addEventListener('click', async (e) => {
  if (e.target.closest('#presaveas')) { const n = prompt('Name this preset (e.g. Motown soul):', ''); if (!n || !n.trim()) return;
    if ((S.pre.options || []).some(([v]) => v === n.trim()) && !confirm(`"${n.trim()}" already exists. Replace it?`)) return;
    try { S.pre = await api('/api/preset/saveas', { new: n.trim(), params: S.pre.params, folder: curFolder() }); renderSettings(); toast(`Saved preset "${n.trim()}".`); } catch (x) { toast(String(x.message || x), 5000); } return; }
  if (e.target.closest('#predel')) { const n = S.pre.name; if (!confirm(`Delete the preset "${n}"? Folders using a copy of it keep their copy.`)) return;
    S.pre = await api('/api/preset/delete', { name: n, folder: curFolder() }); renderSettings(); toast(`Deleted "${n}".`); return; }
  if (e.target.closest('#preuse')) { const f = curFolder(), n = S.pre.name, fn = (f || 'Music Stems').split('/').pop();
    if (!confirm(`Use "${n ? n.replace(/^Folder: /, '') : 'Default'}" for ${fn}?\n\n${fn} gets its own copy (it replaces ${fn}'s current settings and numbers). Songs already done keep their Ones until you re-run them.`)) return;
    S.pre = await api('/api/preset/use', { name: n, folder: f }); renderSettings(); toast(`${fn} now uses a copy of "${n ? n.replace(/^Folder: /, '') : 'Default'}".`); return; }
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.psec) { S.prefSec = b.dataset.psec; localStorage.setItem('prefSec', S.prefSec); return showPrefSec(); }
  if (b.id === 'setclose') return COG.click();
  if (b.dataset.open) return openSong(b.dataset.open);
  if (b.id === 'prerun') { if (!confirm(`Re-run ${S.pre.rerun} unconfirmed song(s) with these settings? Songs you confirmed are left alone; old warps are kept in the history.`)) return;
    try { const r = await api('/api/preset/rerun', { name: S.pre.name, folder: curFolder() }); toast(`${r.rerun} song(s) re-running.`); refreshTray(); openPanel(S.pre.name); } catch (x) { toast(x.message); } }
});
COG.onclick = async () => { S.settingsOpen = !S.settingsOpen; if (S.settingsOpen) await openPanel(); $('#settings').style.display = S.settingsOpen ? 'flex' : 'none'; COG.classList.toggle('on', S.settingsOpen); };

// ---------- resizable panes ----------
const sizes = Object.assign({ treeW: 200, padsW: 360, procW: 300, filesW: 320, libH: 230 }, JSON.parse(localStorage.getItem('sizes') || '{}'));
// Andy 23:56: the library and the waveform keep the same share of the window as it's resized
function applySizes() { $('#lcorner').style.flexBasis = (S.padsOpen ? sizes.padsW : S.corner === 'process' ? sizes.procW : sizes.treeW) + 'px';  /* Process gets its own width (Andy 2026-12-15) */ if (typeof fitPads === 'function') setTimeout(fitPads, 0); if (sizes.libFrac) sizes.libH = Math.max(110, Math.round(sizes.libFrac * innerHeight));
  // Andy 04:54 Dec 15: the waveform can't grow so tall that the left panel and library get squashed: the top half keeps
  // at least 45% of the window (380 px on small screens), also when the window is resized
  const minTop = Math.min(innerHeight - 220, Math.max(380, Math.round(innerHeight * 0.45))); if (sizes.libH < minTop) sizes.libH = minTop;
  $('#panes').style.height = sizes.libH + 'px'; }
function dragSize(e, k, axis, min, max) {
  e.preventDefault(); const x0 = axis === 'x' ? e.clientX : e.clientY, v0 = sizes[k];
  const mv = (m) => { sizes[k] = Math.max(min, Math.min(max, v0 + ((axis === 'x' ? m.clientX : m.clientY) - x0))); if (k === 'libH') sizes.libFrac = sizes.libH / innerHeight; applySizes(); draw(); };
  const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); if (k === 'libH') sizes.libFrac = sizes.libH / innerHeight; localStorage.setItem('sizes', JSON.stringify(sizes)); };
  addEventListener('pointermove', mv); addEventListener('pointerup', up);
}
document.querySelectorAll('.vsplit').forEach((d) => d.addEventListener('pointerdown', (e) => dragSize(e, d.dataset.k === 'treeW' && S.padsOpen ? 'padsW' : d.dataset.k === 'treeW' && S.corner === 'process' ? 'procW' : d.dataset.k, 'x', d.dataset.k === 'treeW' ? (S.padsOpen || S.corner === 'process' ? 200 : 120) : 160, 900)));
$('#hsplit').addEventListener('pointerdown', (e) => dragSize(e, 'libH', 'y', 110, 2000));
if (!sizes.libFrac) sizes.libFrac = sizes.libH / innerHeight;
whenReady(fitWindow);
// Andy 23:55: below ~1100 px the folder list folds into a thin bar; its button slides it out, picking a folder folds it back
function fitWindow() { document.body.classList.toggle('narrow', innerWidth < 1100); if (innerWidth >= 1100) $('#tree').classList.remove('open'); applySizes(); fitCols(); }
addEventListener('resize', () => { clearTimeout(fitWindow.t); fitWindow.t = setTimeout(() => { fitWindow(); draw(); drawMinis(); }, 60); });
addEventListener('click', (e) => { if (e.target.closest('#treebtn')) { $('#tree').classList.toggle('open'); return; }
  if (document.body.classList.contains('narrow') && $('#tree').classList.contains('open') && (e.target.closest('#tree [data-rel]') || !e.target.closest('#tree'))) $('#tree').classList.remove('open'); });

