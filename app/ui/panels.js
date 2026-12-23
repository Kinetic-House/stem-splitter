'use strict';
// ---------- questions before a batch / an export (ADR 0070) ----------
const QS = {
  start: [  // Andy 03:34: no preset question; a new folder starts from everything learned so far (answers.from = 'all')
  ],
  _old: [
    ['from', 'Start from which preset?', 'A preset holds felt tempo, grid and Scan’s beat numbers. This folder gets its own copy. The closest folder is pre-selected.', [['default', 'Default']]],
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
  if (A.mode === 'start' && last) {  // Andy 18:47 Dec 18 (thread "Unify the Scan, Check and Test screens"): a short box, warnings only when they apply
    const v = S.preview, run = v && v.run != null ? v.run : n, none = !!v && v.run === 0, bits = [];
    if (v) { if (v.stems) bits.push(`${v.stems} have stems`); if (v.split) bits.push(`${v.split} to split on Modal: about $${v.cost.toFixed(2)}`); else bits.push('no cloud cost'); }
    box.innerHTML = `<div class="q">${none ? 'Nothing to scan' : `Scan ${run} song${run === 1 ? '' : 's'}?`}</div>
      <div class="help">Scan guesses Bar 1, parts, drums, chords and key. Songs already scanned are skipped.</div>
      ${none ? '' : `<div class="help mut">${esc(bits.concat('Check them afterwards in the Lab tab').join(' · '))}</div>`}
      ${v && v.damaged ? `<div class="help" style="color:#ff9b9b">${ic('xc', 12)} ${v.damaged} broken: skipped</div>` : ''}
      ${v && v.done ? `<div class="help" style="color:#ffd27a">${v.done} already done: left as they are (right-click the folder › Rescan redoes the out-of-date ones).</div>` : ''}
      ${v && v.redo ? `<div class="help" style="color:#ffd27a">${ic('redo', 12)} ${v.redo} already warped: run again from scratch${v.rescan ? ' (backed up: right-click the folder › Undo last rescan)' : ''}</div>` : ''}
      <div style="display:flex;gap:8px;margin-top:14px;align-items:center"><div style="flex:1"></div><button class="tb" data-a="cancel">Cancel</button>
      <button class="tb primary" data-a="next" style="min-height:30px;padding:0 14px" ${none ? 'disabled' : ''}>Scan</button></div>`;
    box.querySelector('[data-a="next"]').focus(); return;
  }
  box.innerHTML = `<div class="cap">${A.mode === 'start' ? 'Before listening' : 'Rename the files'} · ${n} song${n === 1 ? '' : 's'} · ${Math.min(A.i + 1, Q.length + 1)} of ${Q.length + 1}</div>
    <div class="prog"><div style="width:${Math.round((A.i + 1) / (Q.length + 1) * 100)}%"></div></div>
    <div class="q">${esc(last ? (A.mode === 'start' ? 'Ready to run' : 'Rename the files?') : cur[1])}</div>
    <div class="help">${esc(last ? (A.mode === 'start' ? 'The scan runs by itself and suggests Bar 1 for every song. Afterwards Check on the Lab tab walks you through each song, one question at a time. Teach Scan then learns from your checks and shows whether that is helping.' : 'Renames the stems with their .asd, adds (ful) to the end of each full song\'s name, then writes tags. Nothing changes the warp. Undo rename puts every name back.') : cur[2])}</div>
    ${last && A.mode === 'export' ? `<div class="help" style="line-height:1.6;color:#ddd">${(S.renPrev || []).map((e) => `${esc(e.from)}<br><span class="mut">→</span> <b>${esc(e.to)}</b>`).join('<br>') || '<span class="mut">Working out the new names…</span>'}</div>` : ''}
    ${last && A.mode === 'start' && S.preview ? (() => { const v = S.preview; return `<div class="help" style="line-height:1.7;color:#ddd">${v.songs} song${v.songs === 1 ? '' : 's'}<br>
      ${v.stems ? `${ic('check', 12)} ${v.stems} have stems: reused (no cloud cost)<br>` : ''}${v.warped && !v.redo ? `${ic('check', 12)} ${v.warped} warped: warps kept<br>` : ''}
      ${v.damaged ? `<span style="color:#ff9b9b">${ic('xc', 12)} ${v.damaged} broken: skipped</span><br>` : ''}
      ${v.done ? `<span style="color:#ffd27a">${v.done} already done: left as they are (right-click the folder › Rescan redoes the out-of-date ones).</span><br>` : ''}
      ${v.redo ? `<span style="color:#ffd27a">${ic('redo', 12)} ${v.redo} already warped: run again from scratch${v.rescan ? ' (backed up: right-click the folder › Undo last rescan)' : ''}</span><br>` : ''}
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
  ['nOrder', 'Order', ['Artist - Song (tag)', 'BPM_Key Artist - Song (tag)', 'Key_BPM Artist - Song (tag)', 'Artist - Song - BPM_Key (tag)', 'Artist - Song - Key_BPM (tag)', 'Artist - Song - Key (tag)']],
  ['nKey', 'Key style', ['A#m', 'A#min', 'Bbm', 'Camelot (3A)']], ['nBpm', 'BPM', ['Whole (118)', '2 decimals (117.86)']],
  ['nOff', 'Beat offset', ['On (+1)', 'Off']], ['nClash', 'Duplicates', ['V2', 'Alt 2', '(2)']],
  ['nArt', 'Artist names', ['Plain (no apostrophes/accents)', 'Keep as tagged']]];
function nameExample(s) {
  const key = s.nKey === 'A#min' ? 'A#min' : s.nKey === 'Bbm' ? 'Bbm' : s.nKey.startsWith('Camelot') ? '3A' : 'A#m';
  const b = (s.nBpm || '').startsWith('2') ? '117.86' : '118', a = (s.nArt || '').startsWith('Plain') ? 'Dangelo' : "D'Angelo";
  const one = (tag, x) => { const o = s.nOrder || ''; const body = a + ' - Brown Sugar';
    const extra = x; if (o === 'Artist - Song (tag)') return `${body}${extra} (${tag})`; if (o.startsWith('BPM_Key')) return `${b}_${key} ${body}${extra} (${tag})`; if (o.startsWith('Key_BPM')) return `${key}_${b} ${body}${extra} (${tag})`;
    if (o === 'Artist - Song - BPM_Key (tag)') return `${body} - ${b}_${key}${extra} (${tag})`; if (o === 'Artist - Song - Key_BPM (tag)') return `${body} - ${key}_${b}${extra} (${tag})`; return `${body} - ${key}${extra} (${tag})`; };
  const clash = s.nClash === '(2)' ? ' (2)' : ' ' + s.nClash;
  return [one('drm', ''), one('vox', (s.nOff || '').startsWith('On') ? ' +1' : ''), one('ton', ''), one('ton', clash)].join('\n');
}
// ---------- Beat finder: tunable numbers, scored live against the songs Andy teaches it with ----------
const TUNE_LABELS = { drop: ['Bar 1', { kick: 'Kick', bass: 'Bass', other: 'Keys, guitars, horns', drm: 'Whole kit', dens: 'Whole band' }],
  intro: ['Intro', { sim: 'Sounds like the main part', run: 'Lasts at least', loud: 'Loud enough', spread: 'Tempo steady within' }],
  fill: ['Drum fill', { on: 'Find drum fills', ratio: 'Busier than a normal bar by', shortest: 'Fill is at least', longest: 'Fill is at most' }] };
const TUNE_HINTS = { drop: 'Where the whole band kicks in (vocals ignored): each part\'s level vs the main part. Bar 1 too early? Turn up. Too late? Turn down.',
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
function presetLater() { clearTimeout(preT); preT = setTimeout(async () => { const n = S.pre.name; const r = await api('/api/preset/save', { name: n, params: S.pre.params, folder: curFolder() }); if (S.pre && S.pre.name === n) { S.pre.score = r.score; renderSettings(); } }, 400); }
// Andy's grill Dec 23 (thread "Unify the app's settings into one menu"): ONE Settings window (⌘,) holds every setting,
// ordered like the songs travel: App (General) on top, then the Process pages Downloads › Library › Scan › Exports.
// Scan and the Exports page's Clips are this folder's preset (the "uses" row); the rest is app-wide.
const PREF_SECS = [['general', 'General'], ['downloads', 'Downloads'], ['library', 'Library'], ['scan', 'Scan'], ['exports', 'Exports']];
const PREF_FOLDER = new Set(['scan', 'exports']);  // pages with a folder preset section
const PREF_OLD = { beat: 'scan', grid: 'scan', stems: 'exports', pickup: 'exports', folders: 'library', clips: 'exports', rack: 'exports', names: 'downloads', waveform: 'general' };  // pages renamed or merged (Dec 15, Dec 18, Dec 23)
const prefSec = () => { const k = S.prefSec || localStorage.getItem('prefSec') || 'general'; return PREF_OLD[k] || (PREF_SECS.some(([x]) => x === k) ? k : 'general'); };
// the page Settings opens on: the one for the tab on screen (Andy's grill Dec 23)
const PREF_FOR_TAB = { downloads: 'downloads', home: 'library', export: 'exports' };
function showPrefSec() { const k = prefSec(), st = $('#settings'); st.querySelectorAll('.pbody>.card').forEach((c) => c.classList.toggle('on', c.dataset.sec === k)); st.querySelectorAll('.pnb').forEach((b) => { const on = b.dataset.psec === k; b.classList.toggle('on', on); b.setAttribute('aria-current', on ? 'page' : 'false'); }); const pb = st.querySelector('.pbody'); if (pb) pb.scrollTop = 0; }
function prefsLoad(force) { if (S.prefsV && !force) return; api('/api/prefs', {}).then((r) => { S.prefsV = r; if (S.settingsOpen) renderSettings(); }).catch(() => {}); }
// Renaming blocks (Settings › Downloads): the file name and folder blocks, in Andy's order; Song is always the last folder
const NAME_BLOCKS = ['Artist', 'Song', 'Tempo', 'Key', 'Year', 'Album'], FOLDER_BLOCKS = ['Era', 'Genre', 'Artist', 'Album'];
const nameBlocks = (s) => (Array.isArray(s.fBlocks) && s.fBlocks.length ? s.fBlocks : ['Artist', 'Song']).filter((b) => NAME_BLOCKS.includes(b));
const folderBlocks = (s) => (Array.isArray(s.fFolders) ? s.fFolders : FOLDER_BLOCKS).filter((b) => FOLDER_BLOCKS.includes(b));
// the example under each row: Al Green's Love and Happiness, as it would be filed today
const EX_SONG = { Artist: 'Al Green', Song: 'Love and Happiness', Tempo: '98', Key: 'G#m', Year: '1972', Album: "I'm Still in Love with You", Era: "70's", Genre: 'R&B' };
function exampleName(s) { const plain = String(s.fArt || '').startsWith('Plain'), v = (b) => b === 'Artist' && plain ? EX_SONG.Artist.replace(/[’'`]/g, '') : EX_SONG[b];
  const bl = nameBlocks(s); const got = bl.map(v); if (!bl.includes('Song')) got.push(EX_SONG.Song); return got.join(' - ') + ' (drm).flac'; }
function exampleFolders(s) { return folderBlocks(s).map((b) => b === 'Album' ? `${EX_SONG.Album} (${EX_SONG.Year})` : EX_SONG[b]).concat(EX_SONG.Song).join(' › '); }
function blockRow(kind, label, blocks, all, sepr, fixedEnd) {
  const lbl = (b) => kind === 'f' && b === 'Album' ? 'Album (year)' : b;
  const chips = blocks.map((b) => `<span class="blk" draggable="true" data-blk="${kind}:${b}" title="Drag to move · × to take out">${esc(lbl(b))}<button class="blkx" data-blkx="${kind}:${b}" aria-label="Take out ${esc(lbl(b))}">${ic('x', 10)}</button></span>`);
  if (fixedEnd) chips.push(`<span class="blk fixed" title="Always last: each song has its own folder, its stems beside it">${fixedEnd}</span>`);
  const add = all.filter((b) => !blocks.includes(b)).map((b) => `<button class="blkadd" data-blkadd="${kind}:${b}">+ ${esc(lbl(b))}</button>`).join('');
  return `<div class="blkrow"><span class="blkl">${label}</span><div class="blkbox" data-blkbox="${kind}">${chips.join(`<span class="blksep">${sepr}</span>`)}${kind === 'n' ? `<span class="blk fixed" title="The stem's tag: (ful), (drm), (ton), (vox)">(stem)</span>` : ''}</div></div>
    ${add ? `<div class="blkadds">${add}</div>` : ''}`;
}
// one switch, Live style: two buttons side by side, the lit one is the setting (Andy's grill Dec 23)
const onoff = (attr, on, a = 'On', b = 'Off') => `<span class="seg" role="group">${[[a, true], [b, false]].map(([t, v]) => `<button type="button" ${attr}="${v ? 'on' : 'off'}" class="${on === v ? 'on' : ''}" aria-pressed="${on === v}">${t}</button>`).join('')}</span>`;
const shortPath = (p) => String(p || '').split('/').filter(Boolean).slice(-2).join(' › ') || 'not set';
function renderSettings() {
  const s = S.settings, P = S.pre; if (!P) return;
  const pr = P.params, ps = pr.settings || (pr.settings = {}), V = S.prefsV || {}; prefsLoad();
  const sel = (k, opts, v) => `<select class="sel" data-k="${k}">${opts.map((o) => `<option ${String(o) === String(v) ? 'selected' : ''}>${esc(o)}</option>`).join('')}</select>`;
  const psel = (k, opts, v) => `<select class="sel" data-p="${k}">${opts.map((o) => `<option ${String(o) === String(v) ? 'selected' : ''}>${esc(o)}</option>`).join('')}</select>`;
  const fname = esc((P.folder || 'Music Stems').split('/').pop());
  const w = S.watch || {}, root = (S.rootName || '').replace(/\/$/, ''), wpath = w.home ? root + '/' + w.home : root;
  const used = P.name && !P.name.startsWith('Folder: ') ? 'Saved preset' : P.name ? 'Used by ' + (P.folders.length ? P.folders.join(', ') : 'no folder yet') : 'Used by folders without their own preset';
  if (!S.rkExp) { S.rkExp = {}; api('/api/rack', {}).then((r) => { S.rkExp = r.export || {}; if (S.settingsOpen) renderSettings(); }).catch(() => {}); }
  const X = S.rkExp;
  const usel = (k, opts, v, u) => { const o = opts.includes(+v) ? opts : opts.concat(+v).sort((a, b) => a - b); return `<select class="sel" data-p="${k}">${o.map((n) => `<option value="${n}" ${+v === n ? 'selected' : ''}>${n} ${u}</option>`).join('')}</select>`; };
  const pct = (k, v) => `<select class="sel" data-p="${k}">${[0, 25, 50, 75, 100].map((n) => `<option value="${n}" ${+v === n ? 'selected' : ''}>${n}%</option>`).join('')}</select>`;
  const MS = [5, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100];
  const stemB = (t) => `<b style="color:${TXTC[t] || TAGC[t] || COLORS[t]}">(${t})</b>`;
  const folder = (label, path, act, btn = 'Change…') => `<div class="plab"><span>${label}</span><span class="pwatch"><span class="mut" title="${esc(path || '')}">${esc(shortPath(path))}</span><button class="tb" data-pfold="${act}">${btn}</button></span></div>`;
  // this folder's preset: "<Section> for this folder: New R&B ... uses [Default]" (Scan page top, Clips under Exports)
  const presetHead = (title) => `<div class="psect"><span class="pst">${title}</span><span class="psf" title="${esc(used)}">for this folder: ${fname}</span><span style="flex:1"></span>
      <span class="mut">uses</span><select class="sel" data-presetpick title="${esc(used)}">${P.options.map(([v, l]) => `<option value="${esc(v)}" ${v === P.name ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>
      <button class="tb" data-preset="saveas" title="Keep these settings as a named preset, e.g. Motown soul. Any folder can start from it or use it.">Save as…</button>
      ${P.name && !P.name.startsWith('Folder: ') ? '<button class="tb" data-preset="del" title="Delete this preset (folders keep their copies)">Delete</button>' : ''}
      ${P.folder != null && P.name !== 'Folder: ' + (P.folder || 'Music Stems') ? `<button class="tb" data-preset="use" title="Give ${fname} a copy of this preset. Done songs change only when you rescan the folder.">Use for ${fname}</button>` : ''}</div>`;
  const genres = V.genres || ['R&B', 'Pop', 'Rock', 'Electronic', 'Hip Hop'];
  const lookOn = (k) => s[k] !== 'Off';
  $('#settings').innerHTML = `<div class="phead"><b>Settings</b><span style="flex:1"></span><button class="tb" id="setclose" aria-label="Close">${ic('x')}</button></div>
    <div class="prefs"><nav class="pnav" aria-label="Settings pages">${PREF_SECS.map(([k, l]) => (k === 'general' ? '<div class="pscope">App</div>' : k === 'downloads' ? '<div class="pscope">Process</div>' : '') + `<button class="pnb ${prefSec() === k ? 'on' : ''}" data-psec="${k}">${l}</button>`).join('')}</nav><div class="pbody">
    <div class="card" data-sec="general"><h3>General</h3>
      <label>Scroll speed${sel('scrollSpeed', ['Slow', 'Medium', 'Fast'], s.scrollSpeed || 'Slow')}</label><p>How far a mouse or trackpad swipe moves the waveform.</p>
      <h4>Runs by itself</h4>
      <div class="plab">File downloads${onoff('data-autofile', !!V.autoFile)}</div><p>On: Soulseek's finished downloads are renamed and filed into Music Stems by themselves. Off: they stay in Soulseek's folder.</p>
      <div class="plab">Split and scan new songs${onoff('data-autonew', !!V.autoNew)}</div><p>On: new songs (filed downloads and songs dropped in the watched folder) are split and scanned straight away. Off: they wait for you to press Scan.</p>
      <h4>Speed</h4>
      <label>Songs at once${sel('parallel', ['1', '2', '3', '4'], String(s.parallel || 2))}</label><p>Songs scanned side by side. Each needs ~1.5 GB; the app waits if memory runs low. 2 is safe on 16 GB with Live open.</p>
      <div class="plab">Split as songs land${onoff('data-stream', s.streamSplit === true || s.streamSplit === 'On')}</div><p>On: each song is split as soon as it passes Check, and scanned when its stems are back. Off: songs go up in groups of 20.</p></div>
    <div class="card" data-sec="downloads"><h3>Downloads</h3>
      ${folder('Downloading folder', V.incomplete, 'incomplete')}<p>Where Soulseek keeps songs still coming in. The app never touches them.</p>
      ${folder('Completed folder', V.complete, 'complete')}<p>Where Soulseek puts finished songs. They file from here.</p>
      ${V.complete && V.found === false ? '<div class="pwarn">Can’t find this folder. Pick the one Soulseek saves finished songs in.</div>' : ''}
      <h4>Filing</h4>
      <div class="plab">Fake FLAC check${onoff('data-lossless', s.losslessCheck !== 'Off')}</div><p>A FLAC made from an MP3 has its top end cut off like a wall. On: those go to Stem App › Problems › Not lossless instead of the library.</p>
      <div class="plab plrow"><span>Genres</span><div class="gchips">${genres.map((g) => `<span class="gchip">${esc(g)}<button data-genrex="${esc(g)}" aria-label="Take ${esc(g)} off the list" title="Take off the list">${ic('x', 10)}</button></span>`).join('')}<button class="blkadd" data-genreadd>+ Genre</button></div></div><p>The genre folders new songs file into. A song whose genre isn't on the list waits under "Needs a genre".</p>
      <div class="plab"><span>Look up years on</span><span class="ptogs">${[['lookDiscogs', 'Discogs'], ['lookDeezer', 'Deezer']].map(([k, t]) => `<button type="button" class="ptog ${lookOn(k) ? 'on' : ''}" data-look="${k}" aria-pressed="${lookOn(k)}">${t}</button>`).join('')}</span></div><p>When a file doesn't say its year and album, the app asks these. Both off: only the file info and answers it already has.</p>
      ${lookOn('lookDiscogs') ? `<label><span>Discogs key</span><input class="sel pkey" type="password" data-discogs autocomplete="off" spellcheck="false" placeholder="${V.hasDiscogsKey ? 'Saved · type to replace' : 'Paste your Discogs key'}"></label><p>Your personal Discogs token. Kept only on your drive (Stem App › Catalog).</p>` : ''}
      <h4>Renaming</h4><p class="keep pnote">For new downloads only: songs already in the library keep their names.</p>
      ${blockRow('n', 'File name', nameBlocks(s), NAME_BLOCKS, '–')}
      <div class="pex"><span class="pexl">Example</span>${ic('wave', 14)}<span>${esc(exampleName(s))}</span></div>
      ${blockRow('f', 'Folders', folderBlocks(s), FOLDER_BLOCKS, '›', 'Song')}
      <div class="pex"><span class="pexl">Example</span>${ic('fold', 14)}<span>${esc(exampleFolders(s))}</span></div>
      <label>Duplicates${sel('fClash', ['V2', 'Alt 2', '(2)'], s.fClash || 'V2')}</label><p>What goes after a second copy's name, e.g. Love and Happiness V2.</p>
      <label>Artist names${sel('fArt', ['Keep as tagged', 'Plain (no apostrophes/accents)'], s.fArt || 'Keep as tagged')}</label></div>
    <div class="card" data-sec="library"><h3>Library</h3>
      ${folder('Music Stems folder', V.root || root, 'root', 'Show in Finder')}<p>Where every filed song lives. Moving it is a job for the setup, not this window.</p>
      ${folder('Watched folder', wpath, 'watch')}<p>Songs dropped here are picked up as new songs.</p></div>
    <div class="card" data-sec="scan">${presetHead('Scan')}
      <label>Let the band drift up to${usel('settings.driftMs', MS, ps.driftMs ?? 30, 'ms')}</label><p>Past that, the bar's 1 gets a warp marker (for live drummers).</p>
      <label>Felt tempo<select class="sel" data-p="settings.answers.feel">${[['auto', 'As it feels'], ['half', 'Always half time']].map(([v, t]) => `<option value="${v}" ${((ps.answers || {}).feel || 'auto') === v ? 'selected' : ''}>${t}</option>`).join('')}</select></label>
      <h4>Flag a song when</h4>
      <label>The grid misses the drums by${usel('settings.offDrumsMs', MS, ps.offDrumsMs ?? 20, 'ms')}</label><p>Catches songs that would flam against a click.</p>
      <label>A stem is quieter than usual by${usel('settings.gainWarnDb', [20, 24, 30], Math.max(20, ps.gainWarnDb ?? 20), 'dB')}</label><p>Vs the same stem in this folder's other songs (near-empty stems).</p></div>
    <div class="card" data-sec="exports"><h3>Exports</h3>
      <label><span>Racks folder</span><input class="sel prk" data-rkx="rackFolder" value="${esc(X.rackFolder || '')}" spellcheck="false" placeholder="Stem App"></label><p>Racks go here, in the same era/genre folders as Music Stems.</p>
      <div class="plab"><span>Live tags</span>${onoff('data-rkseg="rackTags"', (X.rackTags || 'On') === 'On')}</div>
      <label><span>Missing part</span><select class="sel" data-rkx="rackMissing">${['Empty', 'Next', 'Hide'].map((v) => `<option ${(X.rackMissing || 'Empty') === v ? 'selected' : ''}>${v}</option>`).join('')}</select></label><p>When a pad's part isn't in a song: leave the pad empty, use the next part, or hide the pad.</p>
      <div class="pdiv">${presetHead('Clips')}</div>
      <h4>Launch</h4>
      ${['ful', 'drm', 'ton', 'vox', 'fill'].map((t) => `<label><span>${stemB(t)}</span>${psel('settings.launch.' + t, LAUNCH, (ps.launch || {})[t] || (t === 'fill' ? 'Gate' : 'Trigger'))}</label>`).join('')}
      <h4>Playing</h4>
      <label>Quantize${psel('settings.quant', QUANT, ps.quant || 'Global')}</label>
      <label>Velocity${pct('settings.velocity', ps.velocity ?? 0)}</label><p>How much a hit's strength changes the clip's volume in Live. A song's own Velocity from the song view still wins.</p>
      <h4>Fills</h4>
      <label>Fill quantize${psel('settings.fillQuant', QUANT, ps.fillQuant || 'None')}</label>
      <label>Fill velocity${pct('settings.fillVelocity', ps.fillVelocity ?? 100)}</label></div>
  </div></div>`;
  // help lines become an ⓘ on their setting (hover to read), so the panel shows only the settings (Andy 2026-12-12)
  $('#settings').querySelectorAll('.card p:not(.keep)').forEach((p) => {
    let t = p.previousElementSibling; while (t && !/^(LABEL|H3|H4)$/.test(t.tagName) && !t.classList.contains('plab')) t = t.previousElementSibling;
    if (!t) return;
    let i = t.querySelector('.tipi');
    if (!i) { i = document.createElement('span'); i.className = 'tipi'; i.innerHTML = ic('info', 12); i.dataset.tip = '';
      if (t.tagName === 'LABEL' || t.classList.contains('plab')) {  // keep the label's text and its ⓘ together as the label's first flex item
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
document.addEventListener('pointerdown', () => { const b = $('#tipbox'); if (b) b.style.display = 'none'; }, true);  // a click or drag hides it
/* the same tip box tells what found each of Scan's guess blocks (data-gtip, Andy 05:24 Dec 18), at once, under the block */
document.addEventListener('mouseover', (e) => { const i = e.target.closest && e.target.closest('.tipi,[data-gtip]'), b = $('#tipbox'); if (!i) { b.style.display = 'none'; return; }
  b.textContent = i.dataset.gtip || i.dataset.tip; b.style.display = 'block'; const r = (i.dataset.gtip ? e.target : i).getBoundingClientRect(), w = b.offsetWidth, h = b.offsetHeight;
  b.style.left = Math.max(6, Math.min(innerWidth - w - 6, r.left - 10)) + 'px'; b.style.top = (r.bottom + 6 + h > innerHeight ? r.top - h - 6 : r.bottom + 6) + 'px'; });
$('#settings').addEventListener('change', async (e) => {
  const el = e.target;
  if (el.dataset.presetpick != null) return openPanel(el.value);
  if (el.dataset.discogs != null) { const v = el.value.trim(); if (!v) return; try { await api('/api/discogs/key', { key: v }); status('Discogs key saved on your drive', 3000); } catch (x) { return status(x.message, 5000); } return prefsLoad(true); }
  if (el.dataset.p) { const v = el.type === 'checkbox' ? (el.checked ? 1 : 0) : /^-?\d+(\.\d+)?$/.test(el.value) ? +el.value : el.value; setPre(el.dataset.p, v); presetLater(); return; }
  if (el.dataset.rkx) { const k = el.dataset.rkx, v = el.value.trim(); S.rkExp = Object.assign({}, S.rkExp, { [k]: v }); try { await api('/api/settings', { [k]: v }); } catch (x) { status(x.message, 4000); } S.namesKey = null; if (typeof shellRender === 'function') shellRender(true); return; }
  const k = el.dataset.k; if (!k) return;
  const v = /^-?\d+$/.test(el.value) ? +el.value : el.value;
  S.settings[k] = v; S.settings = await api('/api/settings', S.settings); renderSettings(); listChanged(); renderTray();
});
// one setting changed from a switch or a block row: saved at once, the window redrawn
async function setSetting(o) { try { S.settings = await api('/api/settings', o); } catch (x) { return status(x.message, 4000); } renderSettings(); }
async function settingsClick(e) {
  const t = e.target.closest('button'); if (!t) return false; const d = t.dataset;
  if (d.autofile) { const on = d.autofile === 'on'; try { await api('/api/downloads/auto', { on }); } catch (x) { status(x.message, 4000); } status(on ? 'Finished downloads now rename and file themselves' : 'Downloads stay in Soulseek’s folder', 3500); prefsLoad(true); if (typeof dlLoad === 'function') dlLoad(true); return true; }
  if (d.autonew) { const on = d.autonew === 'on'; try { await api('/api/auto-new', { on }); } catch (x) { status(x.message, 4000); } status(on ? 'New songs split and scan by themselves' : 'New songs wait for you to press Scan', 3500); S.settings = await api('/api/settings'); prefsLoad(true); return true; }
  if (d.stream) { await setSetting({ streamSplit: d.stream === 'on' }); return true; }
  if (d.lossless) { await setSetting({ losslessCheck: d.lossless === 'on' ? 'On' : 'Off' }); return true; }
  if (d.look) { await setSetting({ [d.look]: S.settings[d.look] === 'Off' ? 'On' : 'Off' }); return true; }
  if (d.rkseg) { const k = d.rkseg, v = t.textContent.trim(); S.rkExp = Object.assign({}, S.rkExp, { [k]: v }); try { await api('/api/settings', { [k]: v }); } catch (x) { status(x.message, 4000); } renderSettings(); return true; }
  if (d.pfold) { const k = d.pfold;
    if (k === 'watch') { if (typeof shAct === 'function') await shAct('pick'); renderSettings(); return true; }
    if (k === 'root') { try { await api('/api/reveal', { rel: '' }); } catch (x) { status(x.message, 4000); } return true; }
    status('Pick the folder in the Mac window…', 4000);
    try { const r = await api('/api/downloads/folder', { which: k }); if (!r.cancelled) status(k === 'complete' ? 'Completed folder set' : 'Downloading folder set', 3000); } catch (x) { status(x.message, 5000); }
    prefsLoad(true); if (typeof dlLoad === 'function') dlLoad(true); return true; }
  const G = () => (S.prefsV && S.prefsV.genres) || [];
  if (d.genrex) { const g = G().filter((x) => x !== d.genrex); if (!g.length) { status('Keep at least one genre', 3000); return true; }
    if (!(await askBox(`Take <b>${esc(d.genrex)}</b> off the list?`, 'Take it off', 'Enter', 'Songs already filed stay where they are. New songs of that genre wait under “Needs a genre”.'))) return true;
    await setSetting({ genres: g }); prefsLoad(true); return true; }
  if (d.genreadd != null) { const n = ((await typeBox('Add a genre', '', 'Add', 'e.g. World')) || '').trim(); if (!n) return true;
    if (G().some((x) => x.toLowerCase() === n.toLowerCase())) { status(`${n} is already on the list`, 3000); return true; }
    await setSetting({ genres: G().concat(n) }); prefsLoad(true); return true; }
  if (d.blkx || d.blkadd) { const [kind, b] = (d.blkx || d.blkadd).split(':'), s0 = S.settings, key = kind === 'n' ? 'fBlocks' : 'fFolders';
    let L = kind === 'n' ? nameBlocks(s0) : folderBlocks(s0);
    if (d.blkx) { if (kind === 'n' && b === 'Song') { status('A file always says which song it is', 3000); return true; } L = L.filter((x) => x !== b); }
    else L = L.concat(b);
    await setSetting({ [key]: L }); return true; }
  return false;
}
// the renaming blocks move by dragging one onto another (no drag dots: the whole block is the handle, Andy 18:53)
let blkDrag = null;
$('#settings').addEventListener('dragstart', (e) => { const b = e.target.closest && e.target.closest('[data-blk]'); if (!b) return; blkDrag = b.dataset.blk; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', blkDrag); b.classList.add('drag'); });
$('#settings').addEventListener('dragend', (e) => { blkDrag = null; $('#settings').querySelectorAll('.blk.drag,.blk.over').forEach((x) => x.classList.remove('drag', 'over')); });
$('#settings').addEventListener('dragover', (e) => { const b = e.target.closest && e.target.closest('[data-blk]'); if (!b || !blkDrag || b.dataset.blk.split(':')[0] !== blkDrag.split(':')[0]) return; e.preventDefault(); $('#settings').querySelectorAll('.blk.over').forEach((x) => x !== b && x.classList.remove('over')); b.classList.add('over'); });
$('#settings').addEventListener('drop', async (e) => { const b = e.target.closest && e.target.closest('[data-blk]'); if (!b || !blkDrag) return; e.preventDefault();
  const [kind, from] = blkDrag.split(':'), to = b.dataset.blk.split(':')[1]; if (b.dataset.blk.split(':')[0] !== kind || from === to) return;
  const key = kind === 'n' ? 'fBlocks' : 'fFolders', L = (kind === 'n' ? nameBlocks(S.settings) : folderBlocks(S.settings)).slice(), i = L.indexOf(from), j = L.indexOf(to);
  L.splice(i, 1); L.splice(j, 0, from); blkDrag = null; await setSetting({ [key]: L }); });
$('#settings').addEventListener('click', async (e) => {
  if (await settingsClick(e)) return;
  if (e.target.closest('[data-preset="saveas"]')) { const n = await typeBox('Name this preset', '', 'Save', 'e.g. Motown soul'); if (!n) return;
    if ((S.pre.options || []).some(([v]) => v === n.trim()) && !(await askBox(`<b>${esc(n.trim())}</b> already exists. Replace it?`, 'Replace', 'Enter'))) return;
    try { S.pre = await api('/api/preset/saveas', { new: n.trim(), params: S.pre.params, folder: curFolder() }); renderSettings(); status(`Saved preset "${n.trim()}".`); } catch (x) { status(String(x.message || x), 5000); } return; }
  if (e.target.closest('[data-preset="del"]')) { const n = S.pre.name; if (!(await askBox(`Delete the preset <b>${esc(n)}</b>?`, 'Delete', 'Enter', 'Folders keep their copies.'))) return;
    S.pre = await api('/api/preset/delete', { name: n, folder: curFolder() }); renderSettings(); status(`Deleted "${n}".`); return; }
  if (e.target.closest('[data-preset="use"]')) { const f = curFolder(), n = S.pre.name, fn = (f || 'Music Stems').split('/').pop();
    if (!(await askBox(`Use <b>${esc(n ? n.replace(/^Folder: /, '') : 'Default')}</b> for ${esc(fn)}?`, 'Use it', 'Enter', `${esc(fn)} gets its own copy, replacing its current settings. Done songs change only when you rescan the folder.`))) return;
    S.pre = await api('/api/preset/use', { name: n, folder: f }); renderSettings(); status(`${fn}: copy of "${n ? n.replace(/^Folder: /, '') : 'Default'}"`); return; }
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.psec) { S.prefSec = b.dataset.psec; localStorage.setItem('prefSec', S.prefSec); return showPrefSec(); }
  if (b.id === 'setclose') return COG.click();
  if (b.dataset.open) return openSong(b.dataset.open);
});
// Settings opens on the page for the tab on screen (Downloads, Library, Exports); a link to a page (data-pref) wins
COG.onclick = async (page) => { S.settingsOpen = !S.settingsOpen;
  if (S.settingsOpen) { const k = typeof page === 'string' ? page : PREF_FOR_TAB[S.panel]; if (k) { S.prefSec = k; localStorage.setItem('prefSec', k); } prefsLoad(true); await openPanel(); } $('#settings').style.display = S.settingsOpen ? 'flex' : 'none'; COG.classList.toggle('on', S.settingsOpen); };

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

// a "Settings › <page>" link anywhere outside the panel (the Downloads list's notes) opens that page
document.addEventListener('click', (e) => { const pf = e.target.closest && e.target.closest('[data-pref]'); if (!pf || pf.closest('#rpanel')) return;
  S.prefSec = pf.dataset.pref; localStorage.setItem('prefSec', pf.dataset.pref); if (!S.settingsOpen) COG.onclick(pf.dataset.pref); else showPrefSec(); });
