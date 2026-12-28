'use strict';
// ---------- questions before a batch / an export (ADR 0070) ----------
const QS = {
  start: [  // Andy 03:34: no preset question; a new folder starts from everything learned so far (answers.from = 'all')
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
      ${v && v.done ? `<div class="help" style="color:#ffd27a">${v.done} already done: left as they are (out-of-date ones say Old scan; the orange Scan button redoes them).</div>` : ''}
      ${v && v.redo ? `<div class="help" style="color:#ffd27a">${ic('redo', 12)} ${v.redo} already warped: run again from scratch${v.rescan ? ' (backed up: undo in History)' : ''}</div>` : ''}
      <div style="display:flex;gap:8px;margin-top:14px;align-items:center"><div style="flex:1"></div><button class="tb" data-a="cancel">Cancel</button>
      <button class="tb primary" data-a="next" style="min-height:30px;padding:0 14px" ${none ? 'disabled' : ''}>Scan</button></div>`;
    box.querySelector('[data-a="next"]').focus(); return;
  }
  box.innerHTML = `<div class="cap">${A.mode === 'start' ? 'Before listening' : 'Rename the files'} · ${n} song${n === 1 ? '' : 's'} · ${Math.min(A.i + 1, Q.length + 1)} of ${Q.length + 1}</div>
    <div class="prog"><div style="width:${Math.round((A.i + 1) / (Q.length + 1) * 100)}%"></div></div>
    <div class="q">${esc(last ? (A.mode === 'start' ? 'Ready to run' : 'Rename the files?') : cur[1])}</div>
    <div class="help">${esc(last ? (A.mode === 'start' ? 'The scan runs by itself and suggests Bar 1 for every song. Afterwards the orange Check button walks you through each song, one question at a time.' : 'Renames the stems with their .asd, adds (ful) to the end of each full song\'s name, then writes tags. Nothing changes the warp. Undo rename puts every name back.') : cur[2])}</div>
    ${last && A.mode === 'export' ? `<div class="help" style="line-height:1.6;color:#ddd">${(S.renPrev || []).map((e) => `${esc(e.from)}<br><span class="mut">→</span> <b>${esc(e.to)}</b>`).join('<br>') || '<span class="mut">Working out the new names…</span>'}</div>` : ''}
    ${last && A.mode === 'start' && S.preview ? (() => { const v = S.preview; return `<div class="help" style="line-height:1.7;color:#ddd">${v.songs} song${v.songs === 1 ? '' : 's'}<br>
      ${v.stems ? `${ic('check', 12)} ${v.stems} have stems: reused (no cloud cost)<br>` : ''}${v.warped && !v.redo ? `${ic('check', 12)} ${v.warped} warped: warps kept<br>` : ''}
      ${v.damaged ? `<span style="color:#ff9b9b">${ic('xc', 12)} ${v.damaged} broken: skipped</span><br>` : ''}
      ${v.done ? `<span style="color:#ffd27a">${v.done} already done: left as they are (out-of-date ones say Old scan; the orange Scan button redoes them).</span><br>` : ''}
      ${v.redo ? `<span style="color:#ffd27a">${ic('redo', 12)} ${v.redo} already warped: run again from scratch${v.rescan ? ' (backed up: undo in History)' : ''}</span><br>` : ''}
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
// ---------- Beat finder: tunable numbers, scored live against the songs Andy teaches it with ----------
// how a Beat finder number reads to a musician: % of the groove, bars, or ± tempo
// ADR 0089: the old teach-5-songs-per-group tuner panel (openTuner, spot checks, Apply to a group) was removed; the one learner learns from Confirms.
// ---------- one settings panel (ADR 0072): the shown preset's Scan's beat numbers + Grid, Stems, Clips; Names app-wide ----------
// the folder the settings are for: Learn = the open song's folder; Home and Export = the folder on screen (Home says "<folder> settings")
async function openPanel() {  // one set of settings for every song (Andy's grill Dec 24): no folder preset to fetch
  try { S.settings = await api('/api/settings'); } catch (x) { /* keep what we have */ } S.labSc = undefined; renderSettings();
}
// Andy's grill Dec 24 (thread "Unify settings with the pipeline steps"): one page per step a song goes through, grouped
// App | Downloads | Library | Exports, each page the same shape: name + tool (+ On/Off), one line on what it does, the Lab
// score, then Model, Rules and Flags. Every setting has an ⓘ hint. Same settings for every song (no folder presets).
const PREF_GROUPS = [['App', [['general', 'General']]],
  ['Downloads', [['download', 'Download'], ['cuts', 'Live and alternate'], ['lossless', 'Lossless check'], ['rename', 'Rename and file'], ['split', 'Split']]],
  ['Library', [['beats', 'Beats and tempo'], ['bar1', 'Bar 1 guess'], ['hits', 'Hits'], ['key', 'Key'], ['chords', 'Chords'], ['marks', 'Problem marks'],
    ['parts', 'Parts'], ['groove', 'Drum groove names'], ['vocal', 'Vocal kind'], ['fills', 'Fills'], ['check', 'Check']]],
  ['Exports', [['export', 'Export'], ['rack', 'Drum rack'], ['clips', 'Clips']]]];
const PREF_SECS = PREF_GROUPS.flatMap(([, xs]) => xs);
const PREF_OLD = { beat: 'beats', grid: 'beats', scan: 'beats', stems: 'export', pickup: 'export', folders: 'general', library: 'beats', exports: 'export',
  downloads: 'download', names: 'rename', waveform: 'general' };  // pages renamed or merged (Dec 15, Dec 18, Dec 23, Dec 24)
const prefSec = () => { const k = S.prefSec || localStorage.getItem('prefSec') || 'general'; return PREF_OLD[k] || (PREF_SECS.some(([x]) => x === k) ? k : 'general'); };
// the page Settings opens on: the one for the tab on screen (Andy's grill Dec 23)
const PREF_FOR_TAB = { downloads: 'download', home: 'beats', export: 'export', tests: 'beats' };
// the Lab score shown beside each scored step (nav and page): the newest test with answers for it
const LAB_KEY = { beats: 'beats', bar1: 'one', parts: 'parts', groove: 'drums' };
function labScores() { if (S.labSc === undefined) { S.labSc = null; api('/api/tests').then((r) => { const out = {};
    for (const run of r.runs || []) for (const k of Object.values(LAB_KEY)) { const v = (run.score || {})[k]; if (!out[k] && v && v[1]) out[k] = v; }
    S.labSc = out; if (S.settingsOpen) renderSettings(); }).catch(() => { S.labSc = {}; }); }
  return S.labSc || {}; }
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
  const chips = blocks.map((b) => `<span class="blk" draggable="true" data-blk="${kind}:${b}" title="Drag: move it\n×: take it out">${esc(lbl(b))}<button class="blkx" data-blkx="${kind}:${b}" aria-label="Take out ${esc(lbl(b))}">${ic('x', 10)}</button></span>`);
  if (fixedEnd) chips.push(`<span class="blk fixed" title="Song folder (always last)\nEach song has its own folder, its stems beside it">${fixedEnd}</span>`);
  const add = all.filter((b) => !blocks.includes(b)).map((b) => `<button class="blkadd" data-blkadd="${kind}:${b}">+ ${esc(lbl(b))}</button>`).join('');
  return `<div class="blkrow"><span class="blkl">${label}</span><div class="blkbox" data-blkbox="${kind}">${chips.join(`<span class="blksep">${sepr}</span>`)}${kind === 'n' ? `<span class="blk fixed" title="The stem's tag: (ful), (drm), (ton), (vox)">(stem)</span>` : ''}</div></div>
    ${add ? `<div class="blkadds">${add}</div>` : ''}`;
}
// one switch, Live style: two buttons side by side, the lit one is the setting (Andy's grill Dec 23)
const onoff = (attr, on, a = 'On', b = 'Off') => `<span class="seg" role="group">${[[a, true], [b, false]].map(([t, v]) => `<button type="button" ${attr}="${v ? 'on' : 'off'}" class="${on === v ? 'on' : ''}" aria-pressed="${on === v}">${t}</button>`).join('')}</span>`;
const shortPath = (p) => String(p || '').split('/').filter(Boolean).slice(-2).join(' › ') || 'not set';
function renderSettings() {
  const s = S.settings || {}, V = S.prefsV || {}; prefsLoad();
  if (!S.rkExp) { S.rkExp = {}; api('/api/rack', {}).then((r) => { S.rkExp = r.export || {}; S.rkDef = r.default; if (S.settingsOpen) renderSettings(); }).catch(() => {}); }
  const X = S.rkExp, LS = labScores();
  const tip = (h) => h ? `<span class="tipi" data-tip="${esc(h)}">${ic('info', 12)}</span>` : '';
  const lab = (t, h) => `<span class="plt">${t}${tip(h)}</span>`;
  const isOn = (k, def = true) => s[k] === undefined || s[k] === null ? def : !(s[k] === false || s[k] === 'Off' || s[k] === 0);
  // a dropdown saved app-wide: opts = values or [value, words] pairs
  const sel = (k, opts, v) => `<select class="sel" data-k="${k}">${opts.map((o) => { const [val, t] = Array.isArray(o) ? o : [o, o]; return `<option value="${esc(val)}" ${String(val) === String(v) ? 'selected' : ''}>${esc(t)}</option>`; }).join('')}</select>`;
  const row = (t, h, ctl) => `<div class="plab">${lab(t, h)}${ctl}</div>`;
  const dd = (t, h, k, opts, v) => row(t, h, sel(k, opts, v));
  const sw = (t, h, k, def = true) => row(t, h, onoff(`data-sw="${k}"`, isOn(k, def)));
  const H = (t, h) => `<h4>${t}${tip(h)}</h4>`;
  const head = (t, tool, swk, def = true) => `<div class="psect"><span class="pst">${t}</span>${tool ? `<span class="psf">${tool}</span>` : ''}<span style="flex:1"></span>${swk ? onoff(`data-sw="${swk}"`, isOn(swk, def)) : ''}</div>`;
  const desc = (t) => `<p class="keep pdesc">${t}</p>`;
  const score = (step) => { const v = LS[LAB_KEY[step]]; return row('Lab score', 'How many of your checked Lab songs this step got right. Open Scores for the songs.',
    `<span class="pwatch"><span class="mut">${v ? `${v[0]} of ${v[1]} right` : 'not scored yet'}</span><button class="tb" data-scores>Open Scores</button></span>`); };
  const wanted = (step) => (s.addModels || []).filter((m) => m.step === step);
  const model = (step, cur, h, shared) => H('Model') + row('Model', h || 'The AI that does this step. + Add model takes a link to another model: it is tried on your Lab songs first, so you can compare scores before using it.',
    shared ? `<span class="pwatch"><span class="mut">${esc(cur)}</span></span>` : `<span class="pwatch"><select class="sel"><option>${esc(cur)}</option></select><button class="tb" data-addmodel="${step}">+ Add model…</button></span>`)
    + wanted(step).map((m) => `<div class="plab"><span class="plt mut">${esc(m.link)}</span><span class="pwatch"><span class="mut">waiting to be tried on your Lab songs</span><button class="tb" data-dropmodel="${esc(m.link)}">Remove</button></span></div>`).join('');
  const rules = (xs) => H('Rules') + xs.map(([t, k, h]) => sw(t, h, k)).join('');
  const folder = (t, h, path, act, btn = 'Change…') => row(t, h, `<span class="pwatch"><span class="mut" title="${esc(path || '')}">${esc(shortPath(path))}</span><button class="tb" data-pfold="${act}">${btn}</button></span>`);
  const togs = (xs) => `<span class="ptogs">${xs.map(([t, k, on]) => `<button type="button" class="ptog ${on ? 'on' : ''}" data-flip="${k}" aria-pressed="${!!on}">${t}</button>`).join('')}</span>`;
  const ms = (xs) => xs.map((n) => [n, `${n} ms`]);
  const genres = V.genres || ['R&B', 'Pop', 'Rock', 'Electronic', 'Hip Hop'];
  const lookOn = (k) => s[k] !== 'Off';
  const P = {};
  P.general = head('General') + desc('App-wide settings: where your music lives and where the heavy steps run.')
    + dd('Scroll speed', 'How far a mouse or trackpad swipe moves the waveform.', 'scrollSpeed', ['Slow', 'Medium', 'Fast'], s.scrollSpeed || 'Slow')
    + folder('Music Library', 'Where your finished, split and filed songs live.', V.root || S.rootName, 'root', 'Show in Finder')
    + H('Cloud GPU', 'The split runs on rented Modal GPUs. Each song uploads once.')
    + dd('GPU', 'L4 costs least per song. A10G and L40S are faster for more; A100 is fastest and costs most.', 'cloudGpu', [['T4', 'T4'], ['L4', 'L4 · cheapest per song'], ['A10G', 'A10G'], ['L40S', 'L40S'], ['A100', 'A100 · fastest']], s.cloudGpu || 'L4')
    + dd('GPUs at once', 'How many GPUs work at the same time. Your upload feeds about 4; more only cost money while they wait.', 'cloudMaxGpus', [1, 2, 4, 6, 8, 10, 15, 20], s.cloudMaxGpus || 4)
    + sw('Scan on the same trip', 'Beats, chords, parts, vocal kind and drum listening run on the GPU while the song is up there for its split. Off until the Lab check passes.', 'oneTrip', false)
    + dd('Keep GPUs warm', 'How long a GPU waits for the next song before it shuts down. Longer: no start-up wait between songs, a little more cost.', 'cloudKeepWarmS', [[0, 'Off'], [30, '30 s'], [60, '1 min'], [120, '2 min'], [300, '5 min']], s.cloudKeepWarmS ?? 60)
    + dd('Give up on a song after', 'A GPU job that runs longer than this stops, and the song goes to Problems.', 'cloudTimeoutMin', [5, 10, 15, 20, 30, 45, 60].map((n) => [n, `${n} min`]), s.cloudTimeoutMin || 15)
    + row('Spending', 'What Modal has charged, on your Modal account.', '<span class="pwatch"><button class="tb" data-modal>Open Modal</button></span>');
  P.download = head('Download', 'Soulseek') + desc('Watches your Soulseek folder: songs in “downloading” wait, songs in “completed” move on.') + H('Settings')
    + folder('Downloads folder', 'Your Soulseek folder. The app looks inside it for “downloading” and “completed”.', V.soulseek, 'soulseek')
    + (V.complete && V.found === false ? '<div class="pwarn">Can’t find the completed folder in it. Pick the folder Soulseek saves into.</div>' : '')
    + row('File downloads by themselves', 'Finished downloads are renamed and filed into Music Library without you pressing anything.', onoff('data-autofile', !!V.autoFile));
  P.cuts = head('Live and alternate', 'Names · Deezer · crowd noise', 'cutCheck') + desc('Runs before the file check. Marks live versions and alternate studio cuts; the song still files and scans as usual. A “?” is a guess: right-click the song to say what it is.')
    + rules([['Compare the length on Deezer', 'cutLength', 'A song as long as a live or alternate release, and not a studio one, gets a “?”.'],
      ['Listen for a crowd', 'cutCrowd', 'Applause at the start or end marks the song “Live?”. Electronic and Garage songs are skipped: their noise sweeps sound the same.']]);
  P.lossless = head('Lossless check', 'Wall + flicker test', 'losslessCheck') + desc('Catches FLACs made from MP3s. Those go to Stem App › Problems › Not lossless.') + score('lossless')
    + rules([['Wall and flicker must agree', 'lossBoth', 'Not lossless only when the top end is cut off like a wall AND flickers frame to frame. Off: a wall alone is enough.']]);
  P.rename = head('Rename and file', 'Discogs · Deezer') + desc('Gives each download a clean name and files it into Music Library by era, genre, artist and album.') + H('Settings')
    + `<div class="plab plrow">${lab('Genres', 'The genre folders new songs file into. A song whose genre isn’t on the list waits under “Needs a genre”.')}<div class="gchips">${genres.map((g) => `<span class="gchip">${esc(g)}<button data-genrex="${esc(g)}" aria-label="Take ${esc(g)} off the list" title="Take off the list">${ic('x', 10)}</button></span>`).join('')}<button class="blkadd" data-genreadd>+ Genre</button></div></div>`
    + row('Look up years on', 'When a file doesn’t say its year and album, the app asks these. Both off: only the file info and answers it already has.', `<span class="ptogs">${[['lookDiscogs', 'Discogs'], ['lookDeezer', 'Deezer']].map(([k, t]) => `<button type="button" class="ptog ${lookOn(k) ? 'on' : ''}" data-look="${k}" aria-pressed="${lookOn(k)}">${t}</button>`).join('')}</span>`)
    + (lookOn('lookDiscogs') ? row('Discogs key', 'Your personal Discogs token. Kept only on your drive (Stem App › Catalog).', `<input class="sel pkey" type="password" data-discogs autocomplete="off" spellcheck="false" placeholder="${V.hasDiscogsKey ? 'Saved · type to replace' : 'Paste your Discogs key'}">`) : '')
    + H('Renaming', 'For new downloads only: songs already in the library keep their names.')
    + blockRow('n', 'File name', nameBlocks(s), NAME_BLOCKS, '–')
    + `<div class="pex"><span class="pexl">Example</span>${ic('wave', 14)}<span>${esc(exampleName(s))}</span></div>`
    + blockRow('f', 'Folders', folderBlocks(s), FOLDER_BLOCKS, '›', 'Song')
    + `<div class="pex"><span class="pexl">Example</span>${ic('fold', 14)}<span>${esc(exampleFolders(s))}</span></div>`
    + dd('Duplicates', 'What goes after a second copy’s name, e.g. Love and Happiness V2.', 'fClash', ['V2', 'Alt 2', '(2)'], s.fClash || 'V2')
    + dd('Artist names', 'Plain takes out apostrophes and accents.', 'fArt', ['Keep as tagged', 'Plain (no apostrophes/accents)'], s.fArt || 'Keep as tagged')
    + rules([['Remixes go under the remixer', 'remixRule', 'A remix is named and filed under the remixer, in the remix’s year: 2010’s › Electronic › Kaytranada › Singles › Latch.']]);
  P.split = head('Split', 'BS-RoFormer') + desc('Splits each song into Drums, Tonal and Vocals, always the full song’s length.') + H('Settings')
    + row('Split and scan new songs by themselves', 'New songs (filed downloads, songs added to Music Library) are split and scanned straight away. Off: they wait for you to press Scan.', onoff('data-autonew', !!V.autoNew))
    + dd('Songs at once', 'Songs scanned side by side. Each needs ~1.5 GB; the app waits if memory runs low. 2 is safe on 16 GB with Live open.', 'parallel', ['1', '2', '3', '4'], String(s.parallel || 2))
    + row('Split as songs land', 'Each song splits as soon as it lands and is scanned when its stems are back. Off: songs go up in groups of 20.', onoff('data-stream', s.streamSplit === true || s.streamSplit === 'On'))
    + model('split', 'BS-RoFormer SW (6 parts)')
    + dd('Overlap', 'How many times each moment is heard and blended. Higher: smoother seams, slower and dearer.', 'splitOverlap', [[1, '1 · fast'], [2, '2 · normal'], [4, '4 · smoothest']], s.splitOverlap || 2)
    + row('Tonal is made of', 'Which of the model’s parts are mixed into your Tonal stem.', togs(['bass', 'other', 'guitar', 'piano'].map((p) => [p[0].toUpperCase() + p.slice(1), 'tonal:' + p, (s.splitTonal || ['bass', 'other', 'guitar', 'piano']).includes(p)])));
  P.beats = head('Beats and tempo', 'md_beat_this') + desc('Hears every beat and bar line, and the song’s tempo.') + score('beats')
    + model('beats', 'md_beat_this run 1') + dd('Listeners', 'How many copies of the model listen and vote. 1 = 12 s a song; 3 = 31 s a song, about the same score on your checks.', 'mdModels', [[1, '1 · 12 s a song'], [2, '2 · 22 s a song'], [3, '3 · 31 s a song']], s.mdModels || 1)
    + dd('Passes per listen', 'How many times each listen refines its beats. More: steadier, slower.', 'mdSteps', [2, 4, 8, 12, 16], s.mdSteps || 8)
    + H('Rules') + dd('Let the band drift up to', 'How far a live band may push or pull off the grid before that bar gets a warp marker.', 'driftMs', ms([5, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100]), s.driftMs ?? 30)
    + dd('Felt tempo', 'As it feels: the tempo you would tap. Always half time: slow songs get half the BPM.', 'answers.feel', [['auto', 'As it feels'], ['half', 'Always half time']], (s.answers || {}).feel || 'auto')
    + H('Flags') + dd('Grid misses the drums by', 'A flag goes under the waveform when the beats sit this far off the drum hits on average.', 'offDrumsMs', ms([5, 10, 15, 20, 25, 30, 40, 50]), s.offDrumsMs ?? 20);
  P.bar1 = head('Bar 1 guess', 'md_beat_this') + desc('Guesses Bar 1: the first bar line where the Drums or Tonal stem plays (vocals don’t count). You set the real one in Check.') + score('bar1')
    + model('bar1', 'md_beat_this · shared with Beats and tempo', 'Bar 1 uses the same listen as Beats and tempo. Change the model there.', true)
    + rules([['Start Bar 1 where the drums come in', 'bar1SkipPickup', 'Any music before the drums is an intro: Bar 1 is where the drums\u2019 beat starts. Songs with no drums start at the first note.'],
      ['Land on a hit', 'bar1Snap', 'The guess moves onto a band hit when one is within 70 ms.']])
    + dd('Pickup up to', 'Music before Bar 1 this short is a pickup. Longer is an Intro part, warped to the song’s tempo.', 'pickupBars', [[1, '1 bar'], [2, '2 bars'], [4, '4 bars']], s.pickupBars || 1);
  P.hits = head('Hits', 'Kick + snare finder') + desc('Marks the hits the grid lines up to: kick and snare first.') + score('hits')
    + rules([['Hats fill the gaps', 'hitsHats', 'Hats and light percussion mark the beats where no kick or snare plays.'],
      ['No drums: Tonal attacks', 'hitsTonal', 'Where the drums are quiet, clear Tonal attacks (a strum, a piano chord) count as hits.']]);
  P.key = head('Key', 'Keysh') + desc('Finds each song’s key. Keysh is the only key source.') + score('key')
    + rules([['Unsure: key the chords fit', 'keyChordFit', 'When Keysh is unsure and the chords don’t fit its key, the key becomes the one they fit. Keys you set never change.']]);
  P.chords = head('Chords', 'lv-chordia', 'chordsOn') + desc('Reads the chord in each bar from the Tonal stem.') + score('chords') + model('chords', 'lv-chordia');
  P.marks = head('Problem marks') + desc('Marks songs you must fix. A kind turned off shows as a note instead.') + score('marks')
    + H('Mark a song when') + [['Damaged file', 'markDamaged', 'The song or a stem won’t play all the way through.'],
      ['Trimmed stem', 'markTrimmed', 'A stem is shorter than the song, so its grid won’t line up.'],
      ['Missing stem', 'markMissing', 'A stem is silent where the song has that sound. Not marked for vocals on instrumentals or drums on drumless ballads.'],
      ['No beat', 'markNoBeat', 'Scan can’t hear a steady beat to grid.'],
      ['Unsure key', 'markKey', 'Keysh is unsure and the chords don’t settle it.']].map(([t, k, h]) => sw(t, h, k)).join('')
    + sw('Missing stem only if it had sound', 'On: a silent stem is a mark only when the song has that sound (not vocals on instrumentals, not drums on ballads).', 'missingOnlyIfSound')
    + dd('Quiet stem', 'A note goes on a stem this much quieter than the same stem in your other songs (a near-empty stem).', 'gainWarnDb', [[20, '20 dB'], [24, '24 dB'], [30, '30 dB']], Math.max(20, s.gainWarnDb ?? 20));
  P.parts = head('Parts', 'SongFormer', 'partsOn') + desc('Guesses Intro, Verse, Chorus and the other parts.') + score('parts') + model('parts', 'SongFormer')
    + H('Rules') + dd('Unsure start after', 'A part start that had to move more than this to reach a bar line is drawn orange.', 'partsUnsureBeats', [[0.5, '½ beat'], [1, '1 beat'], [2, '2 beats']], s.partsUnsureBeats || 1);
  P.groove = head('Drum groove names', 'Groove MIDI Dataset', 'grooveOn') + desc('Names each part’s drum groove: Rock, Motown, Funk, Four on the floor…') + score('groove')
    + model('groove', 'Pattern match (16 steps)')
    + row('Learn from', 'Written patterns (a few per name), the Groove MIDI Dataset (pro drummers labelled by style), and the drum parts you set yourself.', togs([['Written patterns', 'grooveWritten', isOn('grooveWritten')], ['Groove MIDI Dataset', 'grooveGmd', isOn('grooveGmd')], ['My set songs', 'grooveMine', isOn('grooveMine')]]))
    + sw('Drum listening model', 'Names grooves with the model that listens to the drum audio, instead of pattern matching. Off until it scores well on ~50 of your named songs.', 'drumModel', false);
  P.vocal = head('Vocal kind', 'Pitch + lead/backing model', 'vocalKindOn') + desc('Tags each Vocals part Male, Female or Stacked, plus BGV.') + score('vocal') + model('vocal', 'Pitch listener')
    + rules([['Lean on the artist’s sex', 'vocalSex', 'The main artist’s sex from MusicBrainz backs up what the pitch says.']]);
  P.fills = head('Fills', 'Busier-bar finder', 'fillsOn') + desc('Finds the busier ends of parts, kept as played, from the nearest 16th to the next part’s 1.') + score('fills') + model('fills', 'Busier-bar finder')
    + rules([['Only into a new part', 'fillsNewPart', 'A fill is only the last bar(s) before a new part starts.'], ['One fill of each kind', 'fillsOnePerKind', 'Keeps the cleanest fill of each kind per song.']]);
  const lsSel = (k, opts, v) => `<select class="sel" data-ls="${k}">${opts.map(([val, t]) => `<option value="${val}" ${String(val) === String(v) ? 'selected' : ''}>${t}</option>`).join('')}</select>`;
  P.check = head('Check', 'Signalsmith') + desc('Where you check tempo and Bar 1 by ear. Songs play warped. Changes apply to the next song you open.')
    + H('Model') + row('Model', 'The stretch that plays songs warped in the app.', '<span class="pwatch"><select class="sel"><option>Signalsmith Stretch</option></select></span>')
    + row('Quality', 'Best sounds closest to Live’s Complex Pro. Cheaper saves CPU on long sessions.', lsSel('stemapp.ssQuality', [['best', 'Best (more CPU)'], ['cheaper', 'Cheaper']], localStorage.getItem('stemapp.ssQuality') || 'best'))
    + H('Rules') + row('Drums play with', 'Same stretch keeps Drums glued to the Full song. Beats mode keeps hits sharp.', lsSel('stemapp.drumBeats', [['0', 'Same stretch'], ['1', 'Beats mode']], localStorage.getItem('stemapp.drumBeats') === '1' ? '1' : '0'))
    + row('Crossfade after an edit', 'A short fade where a re-warped piece meets the rest, so edits don’t click.', lsSel('stemapp.ssXfMs', [[10, '10 ms'], [20, '20 ms'], [30, '30 ms'], [50, '50 ms']], localStorage.getItem('stemapp.ssXfMs') || 30));
  P.export = head('Export', 'Ableton Live') + desc('Set locks a song when you finish checking it. Export sends set songs to Live as racks and clips.') + H('Settings')
    + row('Racks folder', 'Racks go here, in the same era/genre folders as Music Stems.', `<input class="sel prk" data-rkx="rackFolder" value="${esc(X.rackFolder || '')}" spellcheck="false" placeholder="Stem App">`)
    + row('Live tags', 'Every rack and file gets the song’s tags in Live’s browser.', onoff('data-rkseg="rackTags"', (X.rackTags || 'On') === 'On'))
    + row('Missing part', 'When a pad’s part isn’t in a song: leave the pad empty, use the next part, or hide the pad.', `<select class="sel" data-rkx="rackMissing">${['Empty', 'Next', 'Hide'].map((v) => `<option ${(X.rackMissing || 'Empty') === v ? 'selected' : ''}>${v}</option>`).join('')}</select>`);
  P.rack = head('Drum rack', 'Ableton Live') + desc('Each song goes to Live as a Drum Rack: one pad per part, holding Full, Drums, Tonal and Vocals.') + rackPage();
  const L = s.launch || {};
  const stemB = (t) => `<b style="color:${TXTC[t] || TAGC[t] || COLORS[t]}">(${t})</b>`;
  P.clips = head('Clips', 'Ableton Live') + desc('How each clip behaves in Live once the rack is there.')
    + H('Launch', 'Trigger: one press plays the clip on. Gate: it plays only while the pad is held.') + ['ful', 'drm', 'ton', 'vox', 'fill'].map((t) => row(stemB(t), '', sel('launch.' + t, LAUNCH, L[t] || (t === 'fill' ? 'Gate' : 'Trigger')))).join('')
    + H('Playing') + dd('Quantize', 'When a pad press starts the clip: Global follows your Live set.', 'quant', QUANT, s.quant || 'Global')
    + dd('Velocity', 'How much a hit’s strength changes the clip’s volume in Live. A song’s own Velocity from the song view still wins.', 'velocity', [0, 25, 50, 75, 100].map((n) => [n, n + '%']), s.velocity ?? 0)
    + H('Fills') + dd('Fill quantize', 'When a fill pad starts. None: right away, so fills can come in off the bar.', 'fillQuant', QUANT, s.fillQuant || 'None')
    + dd('Fill velocity', 'How much a hit’s strength changes a fill’s volume.', 'fillVelocity', [0, 25, 50, 75, 100].map((n) => [n, n + '%']), s.fillVelocity ?? 100);
  const cur = prefSec(), scoreTxt = (k) => { const v = LS[LAB_KEY[k]]; return v ? `${v[0]}/${v[1]}` : ''; };
  const STEP_ON = { cuts: 'cutCheck', lossless: 'losslessCheck', chords: 'chordsOn', parts: 'partsOn', groove: 'grooveOn', vocal: 'vocalKindOn', fills: 'fillsOn' };
  $('#settings').innerHTML = `<div class="phead"><b>Settings</b><span style="flex:1"></span><button class="tb" id="setclose" aria-label="Close">${ic('x')}</button></div>
    <div class="prefs"><nav class="pnav" aria-label="Settings pages">${PREF_GROUPS.map(([g, xs]) => `<div class="pscope">${g}</div>` + xs.map(([k, l]) => `<button class="pnb ${cur === k ? 'on' : ''} ${STEP_ON[k] && !isOn(STEP_ON[k]) ? 'off' : ''}" data-psec="${k}"><span>${l}</span><span class="pnsc">${scoreTxt(k)}</span></button>`).join('')).join('')}</nav><div class="pbody">
    ${PREF_SECS.map(([k]) => `<div class="card" data-sec="${k}">${P[k]}</div>`).join('')}
  </div></div>`;
  showPrefSec();
}
// Settings › Drum rack: the Default rack like a Push / Live Drum Rack: 16 pads in the part colours, bottom-left C1
function rackPage() {
  const R = S.rkDef || { pads: [], stems: {} }, tip = (h) => `<span class="tipi" data-tip="${esc(h)}">${ic('info', 12)}</span>`;
  const NOTES = ['C1', 'C#1', 'D1', 'D#1', 'E1', 'F1', 'F#1', 'G1', 'G#1', 'A1', 'A#1', 'B1', 'C2', 'C#2', 'D2', 'D#2'];
  const pad = (i) => { const p = (R.pads || [])[i] || [], first = p[0], c = first ? (padColour(first) || 'var(--grey-600)') : null;
    return `<div class="rkpad ${c ? '' : 'empty'}" style="${c ? `background:${c}` : ''}" title="${esc(p.join(' · ') || 'Empty pad')}"><span>${esc(p.join(' · '))}</span><small>${NOTES[i]}</small></div>`; };
  const grid = [12, 13, 14, 15, 8, 9, 10, 11, 4, 5, 6, 7, 0, 1, 2, 3].map(pad).join('');
  const WARP = ['Beats', 'Tones', 'Texture', 'Re-Pitch', 'Complex', 'Complex Pro'];
  const st = (t) => { const o = (R.stems || {})[t] || {}, opt = (k, xs, v) => `<select class="sel" data-rks="${t}:${k}">${xs.map(([val, l]) => `<option value="${val}" ${String(val) === String(v) ? 'selected' : ''}>${l}</option>`).join('')}</select>`;
    return `<div class="rkstem" style="--c:${TXTC[t] || COLORS[t]}"><b>(${t})</b>
      <label>Warp${opt('warp', WARP.map((w) => [w, w]), o.warp || 'Complex Pro')}</label>
      <label>Play${opt('play', [['Gate', 'Gate'], ['Trigger', 'Trigger']], o.play || 'Gate')}</label>
      <label>Volume${opt('vol', [0, -3, -6, -9, -12, -15, -18, -24].map((n) => [n, n + ' dB']), Math.round(o.vol ?? -12))}</label>
      <label>Low cut${opt('hp', [[0, 'Off'], [40, '40 Hz'], [80, '80 Hz'], [120, '120 Hz'], [200, '200 Hz']], o.hp || 0)}</label>
      <button type="button" class="ptog ${o.prio ? 'on' : ''}" data-rkprio="${t}" aria-pressed="${!!o.prio}">Priority</button></div>`; };
  return `<div class="rkwrap"><div class="rkgrid" title="Pad layout\nRight-click the pads in a song: change it">${grid}</div>
      <div class="rkside"><div class="rkknob"><svg width="64" height="64" viewBox="0 0 74 74" aria-hidden="true"><circle cx="37" cy="37" r="26" fill="var(--grey-850)"/><path d="M 18.6 55.4 A 26 26 0 1 1 55.4 55.4" fill="none" stroke="var(--grey-600)" stroke-width="5"/><path d="M 18.6 55.4 A 26 26 0 1 1 55.4 55.4" fill="none" stroke="var(--orange, #ff9b3d)" stroke-width="5"/><line x1="37" y1="37" x2="55" y2="55" stroke="var(--grey-0)" stroke-width="3" stroke-linecap="round"/></svg>
        <div><div>Blend${tip('One knob in Live turns every pad: Vocals, Tonal, Drums, then Full at the right end, where each song starts.')}</div><div class="mut">Vocals › Tonal › Drums › <b class="rkfull">Full</b></div></div></div>
        <div class="mut rkhint">Pad layout: right-click the pads in any song.${tip('“Use this pad layout for all songs” is in that menu too. Fill pads hold the Drums stem only and play while held (Gate).')}</div></div></div>
    <h4>Stems${tip('How each stem plays inside every pad. Priority: a bigger share of the Blend knob and hard edges, no crossfade. Low cut: rolls off the lows below that frequency.')}</h4>
    <div class="rkstems">${['ful', 'drm', 'ton', 'vox'].map(st).join('')}</div>`;
}
$('#settings').addEventListener('toggle', (e) => { if (e.target.id === 'finetune') S.fineOpen = e.target.open; }, true);
document.body.insertAdjacentHTML('beforeend', '<div id="tipbox"></div>');
document.addEventListener('pointerdown', () => tipHide(), true);  // a click or drag hides it
/* ONE black hover box for every tip in the app (Andy Dec 24, "make all hint and hover boxes black"):
   Preferences' ⓘ (.tipi), Scan's guess blocks (data-gtip, at once), the ? marks (.tq, data-tip) and every
   plain title="" (the browser's own light box can't be coloured, so the title moves to data-ttl while the
   mouse is on it and this box shows it instead, after a short wait). */
const TIP_WAIT = 450;
let tipEl = null, tipTimer = 0;
let tipMuted = [];  // the hovered tip's parents that have their own title: kept quiet so only ONE hint ever shows (Andy 17:13 Dec 24)
function tipMute(i) { for (let a = i && i.parentElement; a && a !== document.body; a = a.parentElement) if (a.hasAttribute('title')) { a.dataset.ttl = a.title; a.removeAttribute('title'); if (!tipMuted.includes(a)) tipMuted.push(a); } }
function tipHide() { clearTimeout(tipTimer); tipTimer = 0; const b = $('#tipbox'); if (b) b.style.display = 'none';
  for (const a of tipEl ? [tipEl, ...tipMuted] : tipMuted) { if (a.dataset.ttl != null && !a.hasAttribute('title')) a.setAttribute('title', a.dataset.ttl); delete a.dataset.ttl; }  // put them back so code that reads .title still works
  tipMuted = []; tipEl = null; }
function tipText(i) { const own = i.classList.contains('tipi') || i.classList.contains('tq'); return i.dataset.gtip || (own ? i.dataset.tip : i.dataset.ttl || i.dataset.tip) || ''; }
/* one wording format (Andy Dec 24): the first line names the thing (white), each next line is one action or fact (grey),
   actions as "Click: …", "Right-click: …", "Drag: …", the key in brackets, no full stops */
function tipShow(i, at) { const b = $('#tipbox'), t = tipText(i); if (!b || !t.trim()) return;
  const [head, ...rest] = t.split('\n'); b.replaceChildren(); const hd = document.createElement('span'); hd.className = 'tt'; hd.textContent = head; b.append(hd);
  if (rest.length) { const rd = document.createElement('span'); rd.className = 'td'; rd.textContent = rest.join('\n'); b.append(rd); } b.style.display = 'block';
  const r = (at || i).getBoundingClientRect(), w = b.offsetWidth, h = b.offsetHeight;
  b.style.left = Math.max(6, Math.min(innerWidth - w - 6, r.left - 10)) + 'px'; b.style.top = (r.bottom + 6 + h > innerHeight ? Math.max(6, r.top - h - 6) : r.bottom + 6) + 'px'; }
function tipFind(t) { return t && t.closest ? t.closest('.tipi,[data-gtip],.tq[data-tip],[title]') : null; }
function tipUnmute() { for (const a of tipMuted) { if (a.dataset.ttl != null && !a.hasAttribute('title')) a.setAttribute('title', a.dataset.ttl); delete a.dataset.ttl; } tipMuted = []; }
function tipOver(e) { if (tipMuted.length && !(tipEl && tipEl.contains(e.target))) tipUnmute();  // back on a parent: its own title counts again (bug scan Dec 24 evening #3)
  const i = tipFind(e.target);
  if (i === tipEl) { if (i && i.hasAttribute('title')) { i.dataset.ttl = i.title; i.removeAttribute('title'); if (tipTimer === 0 && $('#tipbox').style.display === 'block') tipShow(i); } return; }  // its title changed while hovered
  tipHide(); if (!i || i.closest('#tipbox')) return; tipEl = i; tipMute(i);
  if (i.hasAttribute('title')) { i.dataset.ttl = i.title; i.removeAttribute('title'); }
  if (i.dataset.card) return;  // the chord card (songlist.js) is its own black box: no second box on top
  const at = i.dataset.gtip ? e.target : i;
  if (i.dataset.gtip || i.classList.contains('tipi') || i.classList.contains('tq')) tipShow(i, at);
  else tipTimer = setTimeout(() => { tipTimer = 0; if (tipEl === i) tipShow(i); }, TIP_WAIT); }
document.addEventListener('mouseover', tipOver);
document.addEventListener('mousemove', () => { const i = tipEl; if (i) tipMute(i); if (i && i.hasAttribute('title')) { i.dataset.ttl = i.title; i.removeAttribute('title'); if (!tipTimer) tipShow(i); } }, { passive: true });  // a title rewritten while hovered (the tempo box) never gets the browser's box
document.addEventListener('focusin', (e) => { if (e.target.classList && e.target.classList.contains('tq')) { tipHide(); tipEl = e.target; tipShow(e.target); } });
document.addEventListener('focusout', (e) => { if (e.target === tipEl) tipHide(); });
document.addEventListener('mouseleave', tipHide); window.addEventListener('blur', tipHide); document.addEventListener('wheel', tipHide, { passive: true });
$('#settings').addEventListener('change', async (e) => {
  const el = e.target;
  if (el.dataset.discogs != null) { const v = el.value.trim(); if (!v) return; try { await api('/api/discogs/key', { key: v }); status('Discogs key saved', 3000); } catch (x) { return status(x.message, 5000); } return prefsLoad(true); }
  if (el.dataset.rkx) { setRkExp(el.dataset.rkx, el.value.trim()); return; }
  if (el.dataset.ls) { localStorage.setItem(el.dataset.ls, el.value); if (typeof wpRestart === 'function') wpRestart(); status('Applies to the next song you open', 3000); return; }
  if (el.dataset.rks) { const [t, f] = el.dataset.rks.split(':'), R = JSON.parse(JSON.stringify(S.rkDef || { pads: [], stems: {} }));
    (R.stems[t] = R.stems[t] || {})[f] = /^-?\d+(\.\d+)?$/.test(el.value) ? +el.value : el.value;
    return setRackDefault(R, 'That drum rack setting'); }
  const k = el.dataset.k; if (!k) return;
  const v = /^-?\d+(\.\d+)?$/.test(el.value) ? +el.value : el.value;
  // "answers.feel", "launch.ful": a key inside one of the settings (the rest of it is kept)
  const [k0, k1] = k.split('.'), o = k1 ? { [k0]: Object.assign({}, S.settings[k0] || {}, { [k1]: v }) } : { [k0]: v };
  await setSetting(o); listChanged(); renderTray();
});
// one setting changed from a switch or a block row: saved at once, the window redrawn
// (Andy 01:42 Dec 25: the switch flips at once, the save runs behind, a failed save flips it back with a waveform pop-up)
async function setSetting(o, what = 'That setting') { const keys = Object.keys(o), before = S.settings || {};
  const res = await optimistic('settings:' + keys.join(','), what, () => { S.settings = Object.assign({}, S.settings, o); renderSettings(); },
    () => api0('/api/settings', o), () => { S.settings = putBack(S.settings, before, keys); renderSettings(); });
  if (res.ok && res.latest && res.r) { S.settings = res.r; renderSettings(); } return res.ok; }
// a Live export setting (racks folder, Live tags, missing part): kept in S.rkExp, saved with the settings
async function setRkExp(k, v, redraw) { const before = S.rkExp || {};
  const show = redraw || (() => { renderSettings(); if (typeof shellRender === 'function') shellRender(true); });
  await optimistic('settings:' + k, 'That export setting', () => { S.rkExp = Object.assign({}, S.rkExp, { [k]: v }); S.namesKey = null; show(); },
    () => api0('/api/settings', { [k]: v }), () => { S.rkExp = putBack(S.rkExp, before, [k]); S.namesKey = null; show(true); }); }
// the drum rack used for all songs (Settings › Drum rack)
async function setRackDefault(R, what) { const before = S.rkDef;
  const res = await optimistic('rackdef', what, () => { S.rkDef = R; renderSettings(); }, () => api0('/api/rack/save', { rack: R, default: true }), () => { S.rkDef = before; renderSettings(); });
  if (res.ok && res.latest && res.r && res.r.default) { S.rkDef = res.r.default; renderSettings(); } }
// a switch kept in Preferences' own values (S.prefsV), saved on its own path
async function setPref(k, on, path, what, said) { const before = S.prefsV ? S.prefsV[k] : undefined;
  const res = await optimistic('pref:' + k, what, () => { S.prefsV = Object.assign({}, S.prefsV, { [k]: on }); renderSettings(); status(said, 3500); },
    () => api0(path, { on }), () => { S.prefsV = Object.assign({}, S.prefsV, { [k]: before }); renderSettings(); });
  if (res.ok && res.latest) prefsLoad(true); return res.ok; }
async function settingsClick(e) {
  const t = e.target.closest('button'); if (!t) return false; const d = t.dataset;
  if (d.autofile) { const on = d.autofile === 'on'; if (await setPref('autoFile', on, '/api/downloads/auto', 'Filing downloads by themselves', on ? 'Downloads file themselves' : 'Downloads stay in Soulseek') && typeof dlLoad === 'function') dlLoad(true); return true; }
  if (d.autonew) { const on = d.autonew === 'on'; if (await setPref('autoNew', on, '/api/auto-new', 'Splitting new songs by themselves', on ? 'New songs split and scan themselves' : 'New songs wait for Scan')) api0('/api/settings').then((r) => { S.settings = r; }).catch(() => {}); return true; }
  if (d.stream) { await setSetting({ streamSplit: d.stream === 'on' }); return true; }
  if (d.sw) { const on = t.textContent.trim() === 'On'; await setSetting({ [d.sw]: d.sw === 'losslessCheck' ? (on ? 'On' : 'Off') : on }); return true; }
  if (d.flip) { if (d.flip.startsWith('tonal:')) { const p = d.flip.slice(6), L = S.settings.splitTonal || ['bass', 'other', 'guitar', 'piano'];
      const n = L.includes(p) ? L.filter((x) => x !== p) : L.concat(p); if (!n.length) { status('Tonal needs at least one part', 3000); return true; } await setSetting({ splitTonal: n }); return true; }
    const s0 = S.settings[d.flip]; await setSetting({ [d.flip]: s0 === false || s0 === 'Off' }); return true; }
  if (d.addmodel) { const link = ((await typeBox('Add a model', '', 'Add', 'Its link, e.g. huggingface.co/…')) || '').trim(); if (!link) return true;
    if (await setSetting({ addModels: (S.settings.addModels || []).concat({ step: d.addmodel, link, at: Date.now() }) })) status('Saved. It is tried on your Lab songs before it can be used.', 4000); return true; }
  if (d.dropmodel) { await setSetting({ addModels: (S.settings.addModels || []).filter((m) => m.link !== d.dropmodel) }); return true; }
  if (d.scores != null) { COG.click(); if (typeof setTab === 'function') setTab('tests'); return true; }
  if (d.modal != null) { window.open('https://modal.com/settings/usage', '_blank', 'noopener'); return true; }
  if (d.rkprio) { const R = JSON.parse(JSON.stringify(S.rkDef || { pads: [], stems: {} })), o = R.stems[d.rkprio] = R.stems[d.rkprio] || {}; o.prio = !o.prio;
    await setRackDefault(R, 'Priority'); return true; }
  if (d.lossless) { await setSetting({ losslessCheck: d.lossless === 'on' ? 'On' : 'Off' }); return true; }
  if (d.look) { await setSetting({ [d.look]: S.settings[d.look] === 'Off' ? 'On' : 'Off' }); return true; }
  if (d.rkseg) { await setRkExp(d.rkseg, t.textContent.trim()); return true; }
  if (d.pfold) { const k = d.pfold;
    if (k === 'watch') { if (typeof shAct === 'function') await shAct('pick'); renderSettings(); return true; }
    if (k === 'root') { try { await api('/api/reveal', { rel: '' }); } catch (x) { status(x.message, 4000); } return true; }
    status('Pick the folder in the Mac window…', 4000);
    try { const r = await api('/api/downloads/folder', { which: k }); if (!r.cancelled) status('Downloads folder set', 3000); } catch (x) { status(x.message, 5000); }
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
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.psec) { S.prefSec = b.dataset.psec; localStorage.setItem('prefSec', S.prefSec); return showPrefSec(); }
  if (b.id === 'setclose') return COG.click();
  if (b.dataset.open) return openSong(b.dataset.open);
});
// Settings opens on the page for the tab on screen (Downloads, Library, Exports); a link to a page (data-pref) wins
COG.onclick = async (page) => { S.settingsOpen = !S.settingsOpen;
  if (S.settingsOpen) { const k = typeof page === 'string' ? page : PREF_FOR_TAB[S.panel]; if (k) { S.prefSec = k; localStorage.setItem('prefSec', k); } prefsLoad(true); await openPanel(); } $('#settings').style.display = S.settingsOpen ? 'flex' : 'none'; COG.classList.toggle('on', S.settingsOpen);
  // audit pick 11 (Dec 25): the keyboard goes into Settings when it opens (on the page it's showing) and back where it was when it closes
  const st = $('#settings'); st.setAttribute('role', 'dialog'); st.setAttribute('aria-modal', 'true'); st.setAttribute('aria-label', 'Settings');
  if (S.settingsOpen) { S.setFrom = document.activeElement; setTimeout(() => { if (!S.settingsOpen || st.contains(document.activeElement)) return; const f = st.querySelector('.pnb.on') || st.querySelector('button'); if (f) f.focus({ preventScroll: true }); }, 80); }
  else if (S.setFrom && S.setFrom.isConnected) { S.setFrom.focus({ preventScroll: true }); S.setFrom = null; } };
// audit pick 11: Tab and ⇧Tab go round inside the Settings window while it's open, never into the app behind it
document.addEventListener('keydown', (e) => { if (e.key !== 'Tab' || !S.settingsOpen) return; const st = $('#settings');
  const fs = [...st.querySelectorAll('button,select,input,textarea,a[href],[tabindex]:not([tabindex="-1"])')].filter((x) => !x.disabled && x.offsetParent !== null);
  if (!fs.length) return; const i = fs.indexOf(document.activeElement);
  if (i < 0 || (e.shiftKey && i === 0) || (!e.shiftKey && i === fs.length - 1)) { e.preventDefault(); (e.shiftKey ? fs[fs.length - 1] : fs[0]).focus(); } }, true);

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
