'use strict';
// The page is split into several script files (ui/*.js). Start-up work that needs functions from a later file waits for
// all of them with whenReady (a setTimeout 0 can run between two script files).
const whenReady = (fn) => (document.readyState === 'loading' ? addEventListener('DOMContentLoaded', fn) : setTimeout(fn, 0));
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
// One date look everywhere (Andy Dec 24), made shorter by his card Dec 26 (UI/UX Pro Max audit item 9, replacing "never
// Today / Yesterday"): "Today 5:06 PM", "Yesterday 5:06 PM", "Dec 24 5:06 PM", and the year only for another year
// ("Dec 24, 2025 5:06 PM"). Takes ms, a Date or a date string.
function fmtDay(t) { const now = new Date(), d0 = new Date(now.getFullYear(), now.getMonth(), now.getDate()), dt = new Date(t.getFullYear(), t.getMonth(), t.getDate()), n = Math.round((d0 - dt) / 864e5);
  return n === 0 ? 'Today' : n === 1 ? 'Yesterday' : t.getFullYear() === now.getFullYear() ? FD_MD.format(t) : FD_DAY.format(t); }
function fmtDate(x) { const t = x instanceof Date ? x : new Date(x); if (isNaN(t)) return '';
  return `${fmtDay(t)} ${FD_TIME.format(t)}`; }
// Date column (Library/Downloads/Exports rows): same words, the hour padded with a figure space (a digit's width) so the times line up
function fmtDateCol(x) { const t = x instanceof Date ? x : new Date(x); if (isNaN(t)) return '';
  return `${fmtDay(t)} ${FD_TIME.format(t).padStart(8, '\u2007')}`; }
// one formatter each, made once: toLocale…String with options builds a new one per call (0.13 ms, half of drawing a
// Library row; Dec 24 "make sure the library can be scrolled through to the bottom smoothly")
const FD_DAY = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', year: 'numeric' }), FD_MD = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric' }), FD_TIME = new Intl.DateTimeFormat('en-US', { hour: 'numeric', minute: '2-digit' });
// Andy 06:33 Dec 16: while something saves, the waveform greys out (clicks blocked) and says what's saving; a failure shows briefly
const SAVING = [];
function savingSet() { busyPaint(); const ww = document.getElementById('wavewrap'); if (!ww) return; let o = document.getElementById('saveov');
  if (!SAVING.length) { if (o) o.remove(); return; } if (!o) { o = document.createElement('div'); o.id = 'saveov'; o.setAttribute('role', 'status'); ww.append(o); } o.textContent = SAVING[SAVING.length - 1]; }
async function withSaving(label, fn) { SAVING.push(label); savingSet();
  try { return await fn(); } catch (x) { toast(`${label.replace('…', '')} didn't work: ${x.message}`, 3000); throw x; } finally { SAVING.splice(SAVING.lastIndexOf(label), 1); savingSet(); } }
function savingWrap(name, label) { const f = globalThis[name]; if (typeof f !== 'function') return; globalThis[name] = function (...a) { const l = label(...a); return l ? withSaving(l, () => f.apply(this, a)) : f.apply(this, a); }; }
addEventListener('DOMContentLoaded', () => setTimeout(() => {
  savingWrap('saveSong', (silent, auto, noReload, draft) => (auto ? null : draft ? 'Saving this step…' : 'Saving the song…'));  // not the quiet auto-save
  savingWrap('saveGroove', () => (S.tgroove && S.tgDirty ? 'Saving the drum groove…' : null));
  savingWrap('tfKeep', () => (S.tf ? 'Saving tempo + time, redrawing the grid…' : null));
  savingWrap('trainConfirm', () => 'Setting the song…'); }, 0));
// Andy 21:21 Dec 20: "when the app is doing any processing or loading, signify me somehow". ONE busy sign for the whole app:
// a turning ring + what it's doing, at the right end of the footer (like Live's status bar), and the mouse shows the busy arrow.
// Every server call, audio load and save goes through it. Background checks (the 2-second tray poll, the Lab's 5-second refresh)
// pass quiet so the sign never flickers on its own. It shows only past 200 ms, so a quick answer doesn't flash.
const BUSY = new Map(); let busyN = 0, busyT = 0, busyOn = false;
function busyStart(label) { const id = ++busyN; BUSY.set(id, label); busyPaint(); return () => { if (BUSY.delete(id)) busyPaint(); }; }
async function busyWith(label, fn) { const done = busyStart(label); try { return await fn(); } finally { done(); } }
function busyLabel() { if (SAVING.length) return SAVING[SAVING.length - 1].replace(/…$/, ''); let l = ''; for (const v of BUSY.values()) l = v; return l; }
function busyPaint() { clearTimeout(busyT); const l = busyLabel();
  if (busyOn) busyT = setTimeout(() => busyShow(busyLabel()), l ? 0 : 150);  // a chain of calls keeps one steady sign
  else if (l) busyT = setTimeout(() => busyShow(busyLabel()), 200); }
// a label the page can be used through (Play works while the beats are found)
const BUSY_SOFT = 'Finding the beats';
function busyShow(l) { busyOn = !!l; let b = document.getElementById('busy');
  if (!b) { const fb = document.getElementById('footbar'); if (!fb) return; b = document.createElement('span'); b.id = 'busy'; b.setAttribute('role', 'status'); b.setAttribute('aria-live', 'polite'); b.innerHTML = '<i class="bring" aria-hidden="true"></i><span class="btx"></span>'; fb.insertBefore(b, document.getElementById('statusmsg')); }  /* Andy Dec 23: the busy sign sits at the left with the notes */
  b.hidden = !l; if (l) b.querySelector('.btx').textContent = l + '…'; }
// what the sign says for a server call; a call the list doesn't know says Loading (asks) or Working (changes)
const BUSY_WORDS = [[/^\/api\/tests\/next/, 'Making the test'], [/^\/api\/tests\/rename/, 'Renaming the test'], [/^\/api\/library|^\/api\/ls\b|^\/api\/tree/, 'Loading songs'], [/^\/api\/song\/save|^\/api\/song\/lock|^\/api\/train\/(finish|step)/, 'Saving the song'],
  [/^\/api\/song(\?|$)/, 'Loading the song'], [/^\/api\/song\/(lane|stem)/, 'Loading the stems'], [/^\/api\/tests|^\/api\/tuning|^\/api\/scoreboard/, 'Loading the Lab'],
  [/^\/api\/(rack|preset)/, 'Loading the rack'], [/^\/api\/export/, 'Getting the export ready'], [/^\/api\/(cut|sections|questions)/, 'Working out the parts'],
  [/^\/api\/undo/, 'Loading the undo list'], [/^\/api\/settings/, 'Loading Preferences'], [/^\/api\/songs\/remove/, 'Removing songs']];
// Andy 22:33 Dec 22: calls that send a request but only read (the Export tab's rack/settings, a song's parts and chords) say what they load, never "Saving"
const BUSY_READS = [[/^\/api\/(rack|rack\/names|rack\/sent|preset)$/, 'Loading the rack'], [/^\/api\/export-batch$/, 'Loading the export list'],
  [/^\/api\/song\/(parts|chords)$/, 'Loading the parts'], [/^\/api\/song\/heard/, 'Loading what Scan heard']];
function busyWords(path, body) { const rd = BUSY_READS.find(([re]) => re.test(path)); if (rd) return path === '/api/export-batch' && body && body.rels ? 'Saving the export list' : rd[1];
  const w = BUSY_WORDS.find(([re]) => re.test(path)); return w ? (body !== undefined && w[1].startsWith('Loading') ? 'Saving' : w[1]) : body !== undefined ? 'Working' : 'Loading'; }
const api = (path, body, quiet) => (body && path === '/api/song/key' ? withSaving('Saving key…', () => api0(path, body)) : quiet ? api0(path, body) : busyWith(busyWords(path, body), () => api0(path, body)));
const api0 = async (path, body) => {
  if (body !== undefined && body && body.rel && /^\/api\/song\/save/.test(path)) { if (rowInfo[body.rel]) rowInfo[body.rel].stale = true; delete pvInfo[body.rel]; }
  if (body !== undefined && !/^\/api\/(scan-rows|song\/save|questions\/answer|cut\/predict|sections|song\/key|song\/chord-guess)/.test(path)) { for (const k in preInfo) delete preInfo[k]; for (const k in prePred) delete prePred[k]; for (const k in rowInfo) rowInfo[k].stale = true; for (const k in pvInfo) delete pvInfo[k]; } // a fix or setting may change other songs
  const r = await fetch(path, body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Stem-App': '1' }, body: JSON.stringify(body) });
  const j = await r.json().catch(() => ({ error: 'bad reply (' + r.status + ')' }));
  if (!r.ok || j.error) throw new Error(j.error || r.statusText);
  return j;
};
// Andy 01:42 Dec 25: "update the screen immediately, send the request in the background, and roll back with a message if it fails".
// One way for every toggle, switch, pick and small save: apply() changes the screen now, send() saves behind it with no busy sign,
// and if the save fails undo() puts the screen back and a waveform pop-up says so. Set (#nextbtn) has worked this way since Dec 15.
// key names the thing changed: a newer change to it wins, so an older failure never undoes the newer one (it sends the whole value).
// Returns { ok, r, latest }: r = the server's answer, latest = no newer change to the same thing since.
const OPT_SEQ = new Map();
async function optimistic(key, what, apply, send, undo) {
  const n = (OPT_SEQ.get(key) || 0) + 1; OPT_SEQ.set(key, n);
  apply();
  try { const r = await send(); return { ok: true, r, latest: OPT_SEQ.get(key) === n }; }
  catch (x) { if (OPT_SEQ.get(key) !== n) return { ok: false, latest: false };
    try { undo(); } catch (y) { /* the screen moved on (another song opened) */ }
    toast(`${what} didn't save, so it's back as it was. ${x.message}`, 5000); return { ok: false, latest: true, error: x }; } }
// put back only the keys one change touched (other changes made since stay)
function putBack(now, before, keys) { const o = Object.assign({}, now); for (const k of keys) { if (before && k in before) o[k] = before[k]; else delete o[k]; } return o; }
let toastT = 0;
// Andy 07:18 Dec 17: every helper note shows at the lower centre of the waveform (bottom centre of the window when no song is open)
function toastShow(t) { t.style.display = 'block'; const cv = $('#cv'), r = cv && cv.offsetParent ? cv.getBoundingClientRect() : null;
  if (r && r.width > 0) { t.style.left = (r.left + r.width / 2) + 'px'; t.style.top = 'auto'; t.style.bottom = Math.max(8, innerHeight - r.bottom + 16) + 'px'; }
  else { t.style.left = '50%'; t.style.top = 'auto'; t.style.bottom = '16px'; } }
// Andy 2026-12-17 23:43: two kinds of note. A note about the open song = toast(), the "waveform pop-up" (Andy's name, 08:12 Dec 18): a dark note over the waveform,
// white words, its tip (3rd argument) only shows while the mouse is on the note, and it stays a little longer (2.5-6 s, held while hovered).
// An app-wide note (folders, scans, export, Push, presets) = status(): the strip along the bottom, like Live's status bar.
function toastHide() { $('#toast').style.display = 'none'; }
function toastTime(ms) { clearTimeout(toastT); toastT = setTimeout(() => { if ($('#toast').matches(':hover')) return toastTime(1200); toastHide(); }, ms); }
function toast(msg, ms = 4000, tip = '') { if (S.partNo && !/^Intro is always/.test(msg)) return;  /* a refused part change: the caller toast stays quiet */
  const t = $('#toast'); t.textContent = msg; t.classList.toggle('hastip', !!tip); if (tip) { const i = document.createElement('span'); i.className = 'tip'; i.textContent = tip; t.append(i); }
  toastShow(t); toastTime(Math.max(2500, Math.min(6000, ms * 1.5))); }
// Andy 23:56 Dec 22 ("why is this staying at the footer?"): a footer note clears after its time (ms, else 8 s); a newer note restarts the clock
let statusT = 0;
function status(msg, ms) { const s = $('#statusmsg'); if (!s) return toast(msg, ms); const t = String(msg).replace(/(?<!\.)\.$/, ''); s.textContent = t; statusShow();
  clearTimeout(statusT); statusT = setTimeout(function clear() { if (s.textContent !== t) return; if (s.matches(':hover')) { statusT = setTimeout(clear, 1500); return; } s.textContent = ''; }, Math.max(2500, ms || 8000)); }  /* one footer style: no full stop at the end (Andy 00:04 Dec 18: shorter footer words) */
function statusShow() { const s = $('#statusmsg'); s.classList.remove('fresh'); void s.offsetWidth; s.classList.add('fresh'); document.body.classList.add('stat'); }

// One colour table (DESIGN.md section 1): every stem, part and marker colour is a token in the :root block of app.css.
// The page uses them as var(--x); the canvas drawing and the Push LEDs read the same values here. Change a colour there, never here.
const tok = (n) => getComputedStyle(document.documentElement).getPropertyValue('--' + n).trim();
const FONT = tok('font') || 'system-ui';
if (document.fonts) Promise.all([...document.fonts].map((f) => f.load().catch(() => {}))).then(() => { if (typeof draw === 'function') draw(); });  /* the waveform's words redraw once DM Sans has loaded */
const LANE_A = tok('lane-a') || '#4d4d4d', LANE_B = tok('lane-b') || '#464646', PICKED = tok('picked') || '#748890';  /* waveform bars (Live 12 clip view) */  /* --font in app.css: DM Sans, bundled (Andy 2026-12-18) */
/* One look for every single-point Scan guess on the wave (Groove, Intro, a part start, a question's other
   guess): a faint dashed ink line and its name in an empty thin-lined box, no colour, no "?" (Andy 2026-12-17). on = the one picked (white line). */
function guessLine(g, x, H, name, on, y0) { g.save(); g.strokeStyle = tok('ink') || '#1e1e1e'; g.lineWidth = 1; g.globalAlpha = on ? 1 : 0.6; g.setLineDash([3, 3]);
  g.beginPath(); g.moveTo(x, y0 || 0); g.lineTo(x, H); g.stroke(); g.setLineDash([]); g.globalAlpha = 1;
  // its name sits in the same empty box as a guessed block on the parts bar: thin dark line all round, grey words (Andy 23:0x Dec 17)
  if (!name) { g.restore(); return; }  // a Bar 1 guess has no name box: its outlined 1 sits on the ruler
  g.font = `400 12px ${FONT}`; const tw = Math.ceil(g.measureText(name).width) + 12, top = 26;
  g.strokeStyle = on ? (tok('block-pick') || '#fff') : (tok('block-line') || '#111'); g.lineWidth = on ? 2 : 1;
  if (on) g.strokeRect(x + 1, top + 1, tw - 2, 16); else g.strokeRect(x + 0.5 - (x % 1 ? 0 : 0), top + 0.5, tw - 1, 17);
  g.fillStyle = tok('guess-text') || '#b0b0b0'; g.textBaseline = 'middle'; g.fillText(name, x + 6, top + 9.5); g.restore(); }
const LABC = { drop: tok('mark-drop'), intro: tok('mark-intro'), section: tok('mark-section') }; // warp marker label colours (Andy 2026-12-11)
// song parts (Andy 2026-12-13 18:23-18:58): every part start gets a named tab; the part after The One is the Section
// The part types come from the server's one table (app/parttypes.py), put in the page as PART_TYPES: names in menu order,
// number keys (` Intro, 2 Verse ... 9 Outro), short chip names, numbered or not, and which must be first or last.
const PART_NAMES = PART_TYPES.map((t) => t.name);
const PART_TYPE = Object.fromEntries(PART_TYPES.map((t) => [t.name, t]));
const partForKey = (k) => (PART_TYPES.find((t) => t.key === k) || {}).name;
const PARTC = Object.fromEntries(PART_NAMES.map((n) => [n, tok('part-' + n.toLowerCase())]));  /* Andy 07:23 Dec 15: neighbours far apart (Verse cyan / Pre violet, Chorus magenta / Post orange, Instrumental pale lavender / Break grey) */  // DESIGN.md §1 (ADR 0085): all read with black text, none next to a stem colour  /* Andy 08:13 Dec 16: Intro is tan (was white) so it never looks like the white picked edge */
// one colour per pad/part everywhere: pads, Settings › Drum rack, the part menu and the chord card (walkthrough Dec 24 #4);
// a fill pad takes the waveform's fill colour
const padColour = (name) => PARTC[name] || (/^Fill/.test(name || '') ? tok('fill-label') : '');
const inkOn = (hex) => { const n = parseInt(String(hex || '#888').slice(1), 16), l = 0.299 * ((n >> 16) & 255) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255); return l < 110 ? '#fff' : '#111'; };
function partMenuItems(at, e) { return barMenuItems(BAR_FUL, at, e); }  // one menu for every bar (bars.js, Andy 2:37 PM Dec 17)
// ---- chords on each part (Andy 19:34-19:38 Dec 16: letters in the app, a part in another key shows its key) ----
function loadChords(rel) { return api('/api/song/chords', { rel }).then((r) => { if (S.song !== rel) return; S.chords = Object.assign({ rel }, r); draw(); }).catch(() => {}); }
function chordOf(p) { return S.chords && S.chords.rel === S.song ? (S.chords.parts || []).find((q) => Math.abs(q.b - p.b) < 0.01) : null; }
// Andy 15:27 Dec 17 (audit 13): part blocks show only their name; the full chord list shows on hover
/* What found a Scan guess, for its hover tip (Andy 05:24 Dec 18): the guess's own "src" key, else its kind's default
   (older saves). The words come from the server (app/sources.py), so a new tool only adds its key there. */
function guessSrc(kind, x) { const s = (S.info && S.info.sources) || {}, w = s.words || {}, d = s.default || {}; return w[(x && x.src) || d[kind]] || w[d[kind]] || ''; }
const partSrcKind = (b) => b < -0.01 ? 'intro' : Math.abs(b) <= 0.01 ? 'bar1' : 'parts';  // as app/sources.py part_src
function guessTip(name, kind, x, how) { const w = guessSrc(kind, x); return `${name ? name + ' · ' : ''}Scan's guess${w ? '\n' + w : ''}${how ? '\n\n' + how : ''}`; }
function chordTitle(p, lab) { const c = chordOf(p); return c && c.letters.length ? `${lab}${c.key ? ` (${c.key})` : ''} · ${c.letters.join(' ')}` : ''; }
function chordBox(b, lab) { let el = $('#chordbox'); if (!el) { el = document.createElement('div'); el.id = 'chordbox'; document.body.appendChild(el); }
  const c = chordOf({ b }) || { letters: [] }, rel = S.song;
  el.innerHTML = `<label>Chords of ${esc(lab || 'this part')}<input type="text" spellcheck="false" placeholder="e.g. Am F C G" value="${esc(c.by === 'andy' ? c.letters.join(' ') : '')}"></label><small>Type them in order, one per change. Enter saves, Esc cancels. Empty + Enter goes back to the app's.</small>`;
  const r = $('#partsband').getBoundingClientRect(); el.style.display = 'block'; el.style.left = Math.max(8, Math.min(r.left + 40, innerWidth - 340)) + 'px'; el.style.top = (r.top + 30) + 'px';
  const inp = el.querySelector('input'); inp.focus(); inp.select();
  const close = () => { el.style.display = 'none'; document.removeEventListener('pointerdown', out, true); };
  const out = (e) => { if (!el.contains(e.target)) close(); };
  document.addEventListener('pointerdown', out, true);
  inp.onkeydown = (k) => { k.stopPropagation(); if (k.key === 'Escape') { k.preventDefault(); close(); }
    if (k.key === 'Enter') { k.preventDefault(); api('/api/song/part-chords', { rel, b, chords: inp.value }).then((r2) => { close(); if (S.song !== rel) return; S.chords = Object.assign({ rel }, r2); draw(); toast(inp.value.trim() ? 'Chords saved' : "Back to the app's chords", 1000); }).catch((x) => toast(x.message, 2000)); } }; }
// ---- the parts bar follows the picked stem (Andy 21:04-21:15 UTC Dec 16) ----
// Full: parts as always. Tonal: every chord where it changes. Drums: groove name + letter per part. Vocals: Male /
// Female / Group per part. Blocks take their part's colour; where the stem is silent there is no block.
const SB = { ton: null, busy: {} };
// Andy 21:55 Dec 16: in Learn a Lane fix is a draft until the step is saved; outside Learn it saves at once
const laneDraft = () => typeof railsOn === 'function' && railsOn();
function sbPut(k, rel, r) { SB[k] = { rel, v: r.blocks, scan: r.scan || null, names: r.names, ok: r.ok || [], sections: r.sections || [], draft: !!r.draft, cuts: r.cuts || null }; if (S.song === rel) draw(); return SB[k]; }  // rails and Results follow it with hooks
function stemBarKind() { if (typeof tPartsOnly === 'function' && (tPartsOnly() || (tPartsToo() && S.tstep === 2))) return null;  /* the Parts test keeps the parts bar whatever stem plays (Andy 2026-12-22) */
  return S.warp && ['ton', 'drm', 'vox'].includes(S.clip) ? S.clip : null; }
function stemBarLoad(k, rel = S.song) { return api('/api/song/lane', { rel, stem: k }).then((r) => sbPut(k, rel, r)); }
function stemBarData(k) { const d = SB[k]; if (d && d.rel === S.song) return typeof sbView === 'function' ? sbView(k, d) : d.v;  // his unsaved starts first (stembar.js)
  if (!SB.busy[k + S.song]) { const rel = S.song; SB.busy[k + rel] = 1; stemBarLoad(k, rel).catch(() => {}).finally(() => { delete SB.busy[k + rel]; }); }
  return null; }
const sbOk = (k, b0) => { const d = SB[k]; return !!(d && d.rel === S.song && (d.ok || []).some((o) => Math.abs(+o - b0) < 1e-6)); };
const sbSection = (k, b) => { const d = SB[k]; return d && d.rel === S.song ? (d.sections || []).find((p) => p.b0 <= b + 1e-6 && b < p.b1 - 1e-6) || null : null; };
function partAtBeat(ps, b) { let p = null; for (const q of ps) if (q.b <= b + 1e-6) p = q; return p; }
function stemBarDraw(W) { const pb = $('#partsband'), k = stemBarKind(); if (!pb) return; pb.classList.toggle('stembar', !!k); if (!k) return;
  pb.querySelectorAll('.pt').forEach((el) => el.remove()); const v = stemBarData(k), ps = partsNow(); if (!v) return;
  let h = ''; v.forEach((x, i) => { const a = beatToX(x.b0, W), z = beatToX(x.b1, W); if (z < 0 || a > W) return; const p = partAtBeat(ps, x.b0), w = Math.max(2, Math.round(z) - Math.round(a));
    const lab = k === 'ton' ? x.chord : x.label, guess = x.by !== 'andy'  /* chords too: every stem's Scan guesses share the one guess look (Andy 2026-12-17) */, sec = sbSection(k, x.b0), done = !!(sec && sbOk(k, sec.b0));
    const pk = typeof sbPicked === 'function' && sbPicked(), on = !!(pk && Math.abs(pk.b - x.b0) < 1e-3);  /* Andy 07:23 Dec 17: one colour per stem */
    h += `<span class="sb${x.by === 'andy' ? ' mine' : ''}${guess && !done && !on ? ' guess' : ''}${done ? ' done' : ''}${on ? ' picked' : ''}" data-i="${i}" ${guess && !done ? `data-gtip="${esc(guessTip(lab, k, x))}"` : `title="${esc(lab)}${x.by === 'andy' ? ` (yours${x.app && x.app !== lab ? `, the Scan said ${esc(x.app)}` : ''})` : ''}${done ? ' · section checked' : ''}\nClick: pick it${k === 'ton' && S.chordSnd ? ' and hear it' : ''}\nDrag an edge: move it\nDouble-click: start a new one\nRight-click: change it"`} style="left:${Math.round(a)}px;width:${w + 1}px;${a < 0 ? `padding-left:${Math.round(3 - a)}px;` : ''}background:${typeof SBCOL !== 'undefined' ? SBCOL[k] : '#bbb'}">${w >= 14 ? esc(lab) : ''}</span>`; });
  pb.insertAdjacentHTML('afterbegin', h); }
// audit pick 4 (Dec 25): a right-clicked row (or anything else a menu is for) is outlined while its menu is open, so it's
// clear which song the menu acts on; the outline goes when the menu closes, however it closes
function ctxMark(el) { document.querySelectorAll('.ctxfor').forEach((x) => x.classList.remove('ctxfor')); if (el) el.classList.add('ctxfor'); }
new MutationObserver(() => { if ($('#ctx').style.display !== 'block') ctxMark(null); }).observe(document.getElementById('ctx') || document.body, { attributes: true, attributeFilter: ['style'] });
function showCtx(items, e) { while (items.length && !items[items.length - 1]) items.pop(); const mnu = $('#ctx'); mnu.className = ''; mnu.innerHTML = items.map((it, i) => !it ? '<hr>' : it[1] == null ? `<div class="ctxh">${it[0]}</div>` : `<button data-i="${i}">${it[0]}</button>`).join('');  // [words, null] = a small heading
  mnu.style.display = 'block'; mnu.style.left = Math.min(e.clientX, innerWidth - 240) + 'px'; mnu.style.top = Math.max(4, Math.min(e.clientY, innerHeight - mnu.offsetHeight - 8)) + 'px';
  mnu.onclick = (ev) => { const b = ev.target.closest('button'); if (!b) return; mnu.style.display = 'none'; items[+b.dataset.i][1](); }; }
function partsNow() { const p = (S.edit && S.edit.parts) || (S.info && S.info.mark && S.info.mark.parts) || []; return p.slice().sort((a, b) => a.b - b.b); }
// Andy 2026-12-13 18:00 local: no separate Intro marker; the Intro PART's start is the Intro (clip "From: Intro", grid pin,
// Intro? question). An Intro part before The One sets it; no such part = no Intro.
function syncIntro(ps) { return;  // Andy 07:36 Dec 16: the Intro part no longer writes an Intro mark (clips start from sections; old intro_time stays as training data)
  if (!S.warp) return; const ip = ps.find((p) => p.name === 'Intro' && p.b < 0.01), m = M();  // Andy 06:34 Dec 16: an Intro ON the Groove counts (a part that starts on the beat)
  if (ip) { const t = +secAt(ip.b).toFixed(4); if (m.intro_time == null || m.intro === 'none' || m.intro === 'pickup' || Math.abs(+m.intro_time - t) > 0.005) { S.edit.intro = 'downbeat'; S.edit.intro_time = t; } }
  else if (m.intro && m.intro !== 'none' && m.intro !== 'pickup' && m.intro_time != null) { S.edit.intro = 'none'; S.edit.intro_time = null; } }
/* Andy 21:15: stem icons on each part: lit = that stem starts at this part; click to tick/untick (replaces the Start/End rows) */
/* DESIGN.md §5: stem icons (waveform, drum, keyboard, mic), see-through, at the right edge of parts / loops / fills blocks */
const STEM_SVG = { ful: IC.ful, drm: IC.drm, ton: IC.ton, vox: IC.vox };  // Live style: audio clip, snare drum, piano keys, mic (Andy 2026-12-17)
function stemIcon(t, cls, title, data) { return `<i class="si ${cls}" ${data || ''} title="${esc(title || t)}"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" ${IC_ATTR}>${STEM_SVG[t] || ''}</svg></i>`; }
function stemIcons(lit, mk) { const tags = ['ful', 'drm', 'ton', 'vox'].filter((t) => clipTags().includes(t)); return '<span class="sis">' + tags.map((t) => { const on = lit.has(t), d = mk(t, on); return d === null ? '' : stemIcon(t, on ? 'on' : 'ghost', d.title, d.data); }).join('') + '</span>'; }
// a new loop's length in Live bars from the room the part has: 8, 4 or what fits; a waltz: 6 or 3 (24 or 12 beats, Andy's grill Dec 23)
function loopBars(len) { if (typeof waltzOn === 'function' && waltzOn()) return len >= 6 ? 6 : 3; return len >= 8 ? 8 : len >= 4 ? 4 : Math.max(1, Math.round(len)); }
function partAt(b) { const ps = partsNow(); let k = -1; ps.forEach((p, i) => { if (p.b <= b + 0.01) k = i; }); return k; }
function partAfter(b) { const ps = partsNow(); return ps.findIndex((p) => p.b >= b - 0.01); }
/* loops with the same start and length are one block; the icons say which stems it is cut from */
function bandItems() { const ps = partsNow(), labs = partLabels(ps), out = { loops: [], fills: [] }, col = (k) => (k >= 0 ? PARTC[ps[k].name] : null) || '#a0a0a0';
  const bl = barLen(), groups = {};
  loopsNow().forEach((l, i) => { const k = l.b + ':' + (+l.bars || 8); (groups[k] = groups[k] || { kind: 'loop', idx: [], b0: +l.b, b1: +l.b + bl * (+l.bars || 8), stems: new Set(), part: l.part }).idx.push(i); groups[k].stems.add(l.stem || 'ful'); });
  for (const g of Object.values(groups)) { const k = partAt(g.b0); g.c = col(k); g.label = g.part || (k >= 0 ? labs[k] : 'Loop'); g.id = 'L' + g.idx[0]; out.loops.push(g); }
  for (const rg of regions()) { if (rg.id[0] === 'f') { const k = partAfter(rg.b1); out.fills.push({ kind: 'fill', id: rg.id, b0: rg.b0, b1: rg.b1, stems: new Set(['drm']), c: col(k), label: stemBarKind() === 'drm' ? 'Fill' : 'Fill → ' + (k >= 0 ? labs[k] : 'end'), into: k >= 0 ? labs[k] : 'the end', guess: rg.guess, src: rg.src }); } }  // Andy 22:05 Dec 17: on the Drums parts bar a fill is a block like any other part, named just "Fill"
  for (const k of ['loops', 'fills']) out[k] = out[k].filter((g) => g.b0 != null && g.b1 != null && isFinite(g.b0) && isFinite(g.b1));
  return out; }
/* Andy 22:13: stem icons show only where the full name fits beside them; otherwise only on hover */
const iconsFar = () => S.span > barLen() * 16;  // Andy 22:15 (card): more than 16 bars on screen = no stem icons at all; zoom in to see and tick them
const nameW = (t) => { const c = nameW.c || (nameW.c = document.createElement('canvas').getContext('2d')); c.font = `400 12px ${FONT}`; return c.measureText(t).width; };
function renderBands(W) { const lb = $('#loopband'), fb = $('#fillband'); if (!lb || !fb) return;
  const it = S.warp && S.info ? bandItems() : { loops: [], fills: [] }; S.bandItems = it;
  const blk = (g, k) => { const a = beatToX(g.b0, W), z = beatToX(g.b1, W); if (z < 0 || a > W) return '';
    const icons = stemIcons(g.stems, (t, on) => g.kind !== 'loop' ? (on ? { title: 'Fills are cut from the drums' } : null)
      : { title: on ? `Cut from ${t}\nClick: drop ${t}` : `Click: also cut this loop from ${t}`, data: `data-st="${t}"` });
    const wd = Math.max(4, Math.round(z) - Math.round(a)) + (g.kind === 'fill' && stemBarKind() === 'drm' ? 1 : 0) /* on the Drums bar a fill reaches 1px under the next block: one shared edge line */, ni = g.kind === 'loop' ? Math.max(g.stems.size, 1) : 1, vis = Math.min(z, W) - Math.max(a, 0), showI = vis > nameW(g.label) + 14 + ni * 18, padL = Math.max(4, Math.round(-a) + 4);  /* name and icons stay in view when a block runs off either side */
    return `<span class="pt${S.selRegion === g.id ? ' picked' : ''}${g.guess ? ' guess' : ''}${iconsFar() ? ' far' : showI ? '' : ' tight'}" data-k="${k}" style="left:${Math.round(a)}px;width:${wd}px;top:${g.lane * 22}px;height:22px;bottom:auto;padding-left:${padL}px;padding-right:${(showI && !iconsFar() ? ni * 18 + 6 : 4) + Math.max(0, Math.round(z) - W)}px;background:${g.c}" ${g.guess ? `data-gtip="${esc(guessTip(g.kind === 'fill' ? 'Fill into ' + g.into : g.label, g.kind === 'fill' ? 'fills' : 'parts', g))}"` : `title="${esc(g.kind === 'fill' ? 'Fill into ' + g.into : g.label)} · ${fmtBeat(g.b0)}\nClick: play it\nDrag: move it\nDrag an edge: resize it\nRight-click: remove it"`}><b class="fl">${esc(g.label)}</b>${icons.replace('<span class="sis"', `<span class="sis" style="right:${Math.max(0, Math.round(z) - W) + 3}px"`)}</span>`; };
  /* blocks that overlap (loops of different stems) stack into extra rows; the band grows to fit */
  const lanes = (list) => { const ends = []; for (const g of list.slice().sort((p, q) => p.b0 - q.b0)) { let l = ends.findIndex((e) => e <= g.b0 + 1e-6); if (l < 0) { l = ends.length; ends.push(0); } ends[l] = g.b1; g.lane = l; } return Math.max(1, ends.length); };
  lb.style.height = lanes(it.loops) * 22 + 'px'; lanes(it.fills);  // the fill band's size is set in draw (full wave height)
  const put = (el, h) => { if (el._h !== h) { el._h = h; el.innerHTML = h; } };  // only when it changed, so a block under the mouse isn't swapped mid-click
  put(lb, it.loops.map(blk).join('')); put(fb, it.fills.map(blk).join('')); }
function bandHit(e) { const el = e.target.closest('.pt'), it = S.bandItems; if (!el || !it) return null; const g = (e.currentTarget.id === 'loopband' ? it.loops : it.fills)[+el.dataset.k]; return g ? [g, el] : null; }
function bandEdge(e, el) { const r = el.getBoundingClientRect(); return e.clientX - r.left < 6 ? 0 : r.right - e.clientX < 6 ? 1 : 2; }
function moveItem(g, b0, b1) { if (g.kind === 'loop') { g.idx.forEach((i) => setRegion('L' + i, b0, b1)); return g.id; } return setRegion(g.id, b0, b1); }
function onBandDown(e) { if (e.button !== 0) return; const hit = bandHit(e); if (!hit) return; const [g, el] = hit, host = e.currentTarget, ic = e.target.closest('.si[data-st]');
  e.preventDefault(); if (ic) return toggleLoopStem(g, ic.dataset.st);
  const wz = typeof waltzOn === 'function' && waltzOn(), edge = bandEdge(e, el), loop = g.kind !== 'fill', bl = wz ? WALTZ_LOOP : barLen(), su = wz ? 3 : bl, start = xToBeat(e.clientX, host);  // a waltz: loops 12 beats long, on its 1s (Andy's grill Dec 23)
  // Andy 01:49: a loop must be able to start on a part that starts mid-bar: loops snap to the nearest bar line OR part start (⌘ = the grid)
  const snLoop = (b) => { if (e.metaKey || e.ctrlKey) return snapGrid(b); const c = [Math.round(b / su) * su, ...partsNow().filter((p) => p.name).map((p) => p.b)]; return c.reduce((x, y) => (Math.abs(y - b) < Math.abs(x - b) ? y : x)); };
  const half = (b) => Math.round(b * 2) / 2, sn = (b) => loop ? snLoop(b) : half(b), minLen = loop ? bl : 0.5,  /* Andy 22:14 Dec 17: fills move and resize only by half a beat */ wb = (n) => Math.max(1, Math.round(n / bl)) * bl;
  S.sel = 'rg'; S.selRegion = g.id; host.setPointerCapture(e.pointerId); let moved = false, id = g.id;
  const mv = (m) => { if (moved) creepDrag(m, mv); const b = xToBeat(m.clientX, host); let n = [g.b0, g.b1];
    if (loop) { if (edge === 0) { const a = sn(b); n = [a, a + wb(g.b1 - a)]; } else if (edge === 1) n[1] = g.b0 + wb(b - g.b0); else { const a = sn(g.b0 + b - start); n = [a, a + (g.b1 - g.b0)]; } }  // loops stay whole bars long
    else if (edge === 0) n[0] = Math.min(sn(b), g.b1 - minLen); else if (edge === 1) n[1] = Math.max(sn(b), g.b0 + minLen); else { const d = loop ? snapGrid(b - start) : half(b - start); n = [g.b0 + d, g.b1 + d]; }
    if (Math.abs(m.clientX - e.clientX) < 3 && !moved) return; moved = true;
    id = moveItem(Object.assign({}, g, { id }), n[0], n[1]); S.selRegion = id; S.selRange = null; draw(); updateHdr(); };
  const up = () => { host.removeEventListener('pointermove', mv); host.removeEventListener('pointerup', up);
    if (!moved) { S.selRange = [g.b0, g.b1]; S.cursor = g.b0; draw(); updateHdr(); play(null, secAt(g.b0)); } };  // a click plays just it, cycling
  host.addEventListener('pointermove', mv); host.addEventListener('pointerup', up); draw(); updateHdr(); }
function onBandHover(e) { if (e.buttons) return; const hit = bandHit(e); e.currentTarget.style.cursor = !hit || e.target.closest('.si') ? '' : bandEdge(e, hit[1]) < 2 ? 'ew-resize' : 'grab'; }
function toggleLoopStem(g, t) { if (g.kind !== 'loop') return; const ls = loopsNow().slice(), have = g.idx.find((i) => (ls[i].stem || 'ful') === t);
  if (have != null) { ls.splice(have, 1); setLoops(ls); if (g.idx.length === 1) S.selRegion = null; else S.selRegion = 'L' + g.idx.filter((i) => i !== have).map((i) => (i > have ? i - 1 : i))[0]; toast(`${g.label}: no ${t} loop now`, 1500); }
  else { ls.push(Object.assign({}, ls[g.idx[0]], { stem: t, by: 'andy' })); if (setLoops(ls, ls.length - 1) === false) return; toast(`${g.label}: also cut from ${t}`, 1500); }
  draw(); updateHdr(); }
// Andy 2026-12-14 06:10 (cards): move a part's start by dragging the line between two parts (snaps to the grid, ⌘ = any spot),
// or click a part to pick it and nudge with ← → (PART_NUDGE_SHIFT_BAR: plain = bar, ⇧ = beat, like the Push). Double-click the band = a new
// part on the nearest grid line with a row of names to click (or type the first letters). The first part and The One's part don't move here.
const PART_NUDGE_SHIFT_BAR = false;  // false: plain ← → = 1 bar, ⇧ = 1 beat (the Push's hold part + ◀ ▶ way)
function partUndo() { if (S.info) { const n = snapNow(); if (S.undo[S.undo.length - 1] !== n) S.undo.push(n); S.redo = []; } }  // the pointer/key auto-undo may record the same state: keep one step
// Andy 05:30-05:37 Dec 15: no parts band. The waveform is washed in each part's colour (the app's unchecked guesses much fainter, name + "?"),
// the name sits top-left, a start moves by dragging its colour line in the bottom half (or highlight + its number), double-click picks a part.
const partGuess = (p) => !!p && p.by !== 'andy' && !(typeof isSet === 'function' && isSet());  // each part says whose it is (partowner.py, Dec 22)
const partEndX = (W) => (soundBeats() ? beatToX(soundBeats()[3], W) : W + 20);  // the last part ends where the sound ends
// Andy 07:45-07:51 Dec 16: each set part gets a 2 px border in its own colour around the whole part, growing inward, running up over
// the warp strip and the bar numbers. Where two parts meet there is ONE shared line: the colour of the picked part, else the part
// that's playing, else the part that starts there.
function partEdges(W) { if (!S.info || !S.warp) return []; const ps = partsNow(), set = (k) => k >= 0 && k < ps.length && ps[k].name && !partGuess(ps[k]);
  let act = S.sel === 'part' && S.selPart != null ? S.selPart : -1;
  if (act < 0 && S.playing && S.playBeat != null) ps.forEach((p, k) => { if (p.b <= S.playBeat + 1e-6) act = k; });
  const col = (k) => PARTC[ps[k].name] || '#ccc', out = [];
  ps.forEach((p, i) => { if (!set(i)) return; const a = beatToX(p.b, W), z = i + 1 < ps.length ? beatToX(ps[i + 1].b, W) : partEndX(W); if (z < 0 || a > W) return;
    const L = Math.round(a), R = Math.round(z), shared = set(i + 1);
    out.push({ L, R, c: col(i), picked: S.sel === 'part' && S.selPart === i, nextJoin: shared, join: set(i - 1), left: set(i - 1) && act === i - 1 ? col(i - 1) : col(i), right: shared ? null : col(i) }); });
  return out; }
function pickedBox(e) { return { l: e.L - (e.join ? 1 : 0), r: e.nextJoin ? e.R - 1 : e.R - 2 }; }
function partRulerEdges(W) { let h = '', top = ''; for (const e of partEdges(W)) { h += `<i style="position:absolute;top:0;bottom:0;left:${e.L - (e.join ? 1 : 0)}px;width:2px;background:${e.left}"></i>`; if (e.right) h += `<i style="position:absolute;top:0;bottom:0;left:${e.R - 2}px;width:2px;background:${e.right}"></i>`;
    if (e.picked) { const k = pickedBox(e); for (const [x, c] of [[k.l, '#fff'], [k.r, '#fff'], [k.l + 2, e.c], [k.r - 2, e.c]]) top += `<i style="position:absolute;top:0;bottom:0;left:${x}px;width:2px;background:${c}"></i>`; } } return h + top; }  // picked outline last, on top
function partTints(g, W, H) { if (!S.info || !S.warp) return;  /* Andy 04:08 Dec 17: like Live 12, no colour wash on the waveform; only the picked part is highlighted, Live's blue-grey behind the dark wave */
  const q = S.sel === 'part' && typeof pickedSpan === 'function' ? pickedSpan() : null; if (!q) return;
  const a = beatToX(q.a, W), z = beatToX(q.z, W); if (z < 0 || a > W) return; g.save(); g.fillStyle = PICKED; g.fillRect(Math.max(0, a), WARP_LANE, Math.min(W, z) - Math.max(0, a), H - WARP_LANE); g.restore(); }
// Andy 06:28 Dec 15: each part's length, large, in a box in the bottom half of the part (just the number, Andy 06:29)
function partLens(g, W, H) { if (!S.info || !S.warp) return; const ps = partsNow(), endB = S.full ? beatAt(S.full.dur) : S.p0 + S.span; g.save();
  ps.forEach((p, i) => { if (!p.name) return; const gs = partGuess(p); if (gs) return; const e = i + 1 < ps.length ? ps[i + 1].b : endB, a = beatToX(p.b, W), z = beatToX(e, W);
    const l = Math.max(0, a), r = Math.min(W, z); if (z - a < 50) return; const n = barsBeats(e - p.b).split(' ')[0];
    /* Andy 2026-12-15 15:59 (thread "Grill the app's balance and layout"): small, at the bottom edge of the part, so the middle of the wave stays clear */
    const fs = 16, y = H - 4 - fs * 0.65;  /* Andy 08:12 Dec 16: larger bar count (was 11) */ g.font = `400 ${fs}px ${FONT}`; g.textBaseline = 'middle'; g.textAlign = 'left';  // measured in the font it's drawn in (Andy 06:53: number clipped by its box)
    const nw = g.measureText(n).width, pad = 4, bw = nw + pad * 2, tot = bw;  // Andy 06:29: just the number
    const x = Math.max(l, a) + 6; if (x + tot > r - 2 || x > W) return; g.globalAlpha = gs ? 0.35 : 1;
    /* Andy 16:24 Dec 17 (thread "Tidy the app's lines, edges and order"): plain light numbers, no box, regular weight */
    g.fillStyle = (partLens.ink ||= tok('grey-200')); g.font = `400 ${fs}px ${FONT}`; g.textBaseline = 'alphabetic'; g.fillText(n, x + pad, y + fs * 0.36); });
  g.restore(); }
function pickPartAt(b) { const ps = partsNow(); let i = -1; ps.forEach((p, k) => { if (p.b <= b + 0.001) i = k; }); if (i < 0) return;
  S.sel = 'part'; S.selPart = i; S.cursor = ps[i].b;  /* Andy 08:17 Dec 15: while playing, picking a part only selects it; playback carries on */ draw(); updateHdr(); }
function partEdgeAt(e) { const el = e.target.closest('.pt'); if (!el || e.target.closest('.si[data-st]')) return -1; const r = el.getBoundingClientRect(), i = +el.dataset.pi, ps = partsNow();
  const k = e.clientX - r.left < 7 ? i : r.right - e.clientX < 7 ? i + 1 : -1;
  if (k === ps.length && ps[k - 1] && ps[k - 1].name) return k;  // Andy 06:16 Dec 16: the last part's right edge drags from its name block too
  return k >= 0 && ps[k] && Math.abs(ps[k].b) > 0.01 ? k : -1; }
/* Andy 06:16 Dec 16: a part's name block resizes from either edge (start = moves where it starts, end = moves where the next
   one starts). The edge shows a resize cursor and a white bar on that side of the block. */
function onPartsHover(e) { if (e.buttons) return; const k = S.warp && !S.locked ? partEdgeAt(e) : -1, lab = e.target.closest('.pt>b'), el = e.target.closest('.pt');
  e.currentTarget.style.cursor = k >= 0 ? 'ew-resize' : '';
  document.querySelectorAll('#partsband .pt>b.edgeL,#partsband .pt>b.edgeR').forEach((b) => { b.classList.remove('edgeL', 'edgeR'); b.style.cursor = ''; });
  if (lab && k >= 0) { lab.style.cursor = 'ew-resize'; lab.classList.add(k === +el.dataset.pi ? 'edgeL' : 'edgeR'); } }
// Full's parts bar on the shared bar editor (bars.js): edge drags, the last part's end, body drags, ← →, double-click, name row
function onPartsDown(e) { if (e.button !== 0 || !S.warp || S.locked) return; const ed = e.target.closest('.pedge'), i = ed ? +ed.dataset.pi : partEdgeAt(e);
  if (i < 0) return barBodyDrag(e, BAR_FUL, { overOut: (m) => typeof rkDragHover === 'function' && rkDragHover(m),  // Andy 2026-12-16: or onto a Song rack pad
    out: (m, b) => { const ps = partsNow(), k = barAt(ps, b); return typeof rkDropAt === 'function' && k >= 0 && rkDropAt(m, partLabels(ps)[k]); } });
  const ps = partsNow(); if (i < ps.length) return barEdgeDrag(e, BAR_FUL, ps[i].b);
  /* Andy 08:53 Dec 15: drag the last part's right edge: a blank space starts there; dragged back to the end of the sound, it goes */
  const last = ps.filter((p) => p.name).pop(); if (last) barEdgeDrag(e, BAR_FUL, barEndBeat(ps, barAt(ps, last.b))); }
function nudgePart(i, d) { const p = partsNow()[i]; if (!p || !S.warp) return false; BAR_FUL.pick(p.b); return barNudge(BAR_FUL, d); }
function onPartsDbl(e) { if (!S.warp || e.target.closest('.si[data-st]')) return; e.preventDefault(); if (S.locked) return toast(VER_MSG, 3000, VER_TIP);
  const host = $('#partsband'), raw = xToBeat(e.clientX, host); barAdd(BAR_FUL, barBeat(raw), e.clientX, host.getBoundingClientRect().bottom); }
// Andy 2026-12-14 00:27-00:29 local (cards): number keys 1-8 = the part types in name-row order (4 = Chorus).
// With a selection: the selection becomes that part (its start AND end; the part after it starts at the selection's end
// with the name it had there). Otherwise it works at the play line: renames a part starting there, else starts one there.
// The question's guesses moved to the A / B keys (Andy 00:30; while a question is up, A no longer plays the loop1 pad).
function selToPart(a, b, nm) {
  /* Andy 2026-12-22 05:03: naming a highlight Intro never moves Bar 1 (parts and Bar 1 are independent; replaces Dec 15's
     "where the intro highlight ends is Bar 1") */
  const ps0 = partsNow(), bl = barLen();
  // Andy 2026-12-22 06:03 "put a section over guesses, sometimes it doesn't let me and jumps around": his highlight replaces
  // every part under it (Bar 1 is no exception now); the part under its end carries on after it (an Outro over an Outro is just one Outro);
  // a GUESSED Intro left after his part, or a guessed Outro left before one, becomes Instrumental instead of blocking him
  const atEnd = ps0.filter((p) => p.b <= b + 0.01).pop(), keep = ps0.filter((p) => (p.b < a - 0.01 && (nm !== 'Intro' || (p.name && p.name !== 'Intro' && (p.by === 'andy' || (typeof tPartsAgain === 'function' && tPartsAgain()))))) || p.b > b + 0.01);  // the Intro is first: Scan's guesses before it go, his own parts stay and setParts says no (Andy 20:14 UTC Dec 29)
  let out = keep.filter((p) => Math.abs(p.b - a) > 0.01 && Math.abs(p.b - b) > 0.01).concat([{ b: a, name: nm, by: 'andy' }]);
  const endP = ps0.find((p) => Math.abs(p.b - b) < 0.01);
  if (endP) out.push(endP); else if (atEnd && !(atEnd.name === nm && (PART_TYPE[nm] || {}).place === 'last') && b < beatAt(S.full.dur) - bl / 2) out.push(atEnd.by === 'andy' ? { b, name: atEnd.name, by: 'andy' } : { ...atEnd, b });  // a guess carried on stays Scan's (so a guessed Intro there becomes Instrumental, not a block)
  out.sort((x, y) => x.b - y.b);
  out = out.map((p, i) => { const t = PART_TYPE[p.name], mine = p.by === 'andy'; if (!t || mine) return p;
    const off = t.place === 'first' ? i > 0 : t.place === 'last' && out.slice(i + 1).some((q) => q.name); return off ? { ...p, name: 'Instrumental' } : p; });
  partUndo(); if (setParts(out) === false) return; if (typeof rlPartsEdited === 'function') rlPartsEdited(); S.selRange = null; S.sel = 'part'; S.selPart = partsNow().findIndex((p) => Math.abs(p.b - a) < 0.01);
  const L = Math.round((b - a) / bl * 10) / 10; draw(); updateHdr(); toast(`${nm}: ${fmtBeat(a)} to ${fmtBeat(b)} (${L} bar${L === 1 ? '' : 's'})`, 1500); }
/* Andy 06:10 Dec 16: click the waveform while it plays, then a number = that part starts where you CLICKED (playback
   carries on). The click spot holds for 2 bars of play; after that, or with no click, a key lands at the playhead. */
function tapSpot() { const c = S.tapClick; if (S.playing && S.playBeat != null) return c != null && S.playBeat >= c - 0.25 && S.playBeat < c + 2 * barLen() ? { b: c, click: true } : { b: S.playBeat };
  return S.cursor == null ? null : { b: S.cursor }; }
addEventListener('keydown', () => { S.ptLastClick = null; }, true);  // a key between two clicks means they weren't a double-click
addEventListener('keydown', (e) => {
  if (!/^[1-9`\\]$/.test(e.key) || e.metaKey || e.ctrlKey || e.altKey || !S.info || !S.warp || S.pv || S.libActive || e.target.matches('input,select,textarea') || $('#overlay').style.display === 'flex') return;
  if (e.key === '\\' && !S.locked && typeof handFlagKey === 'function' && handFlagKey()) { e.preventDefault(); e.stopImmediatePropagation(); return; }  // on an orange flag Enter jumped to: Scan's right (Andy's card 18:12 Dec 21), whatever stem is picked
  if (typeof trainOn === 'function' && trainOn() && S.tstep === 1 && /^[1-5]$/.test(e.key)) return;  // the Drums step keeps 1-5 for its rows
  if (stemBarKind()) return;  // Andy 19:46 Dec 17: on a Drums / Tonal / Vocals bar the numbers are that bar's names (stembar.js)
  // Andy 2026-12-22: 1-8 = Intro, Verse, Pre, Chorus, Post, Bridge, Instrumental, Outro. 1 no longer sets Bar 1 (drag the
  // ruler's 1); \ on an orange flag takes Scan's 1
  const nm = partForKey(e.key), sr = S.selRange && S.selRange[1] - S.selRange[0] > 0.01 ? S.selRange : null; if (!nm) return;
  e.preventDefault(); e.stopImmediatePropagation(); if (S.locked) return toast(VER_MSG, 3000, VER_TIP);
  if (sr) return selToPart(sr[0], sr[1], nm);
  // Andy 00:42: a number always works at the PLAY LINE (a part starting there is renamed, else a new part starts there).
  // Clicking a part parks the line on its start, so click + number still renames it; while playing it's where you are now.
  const ts = tapSpot(); if (!ts) return toast('Set the play line or select bars first.');
  const b = S.playing && !ts.click ? Math.round(ts.b) : ts.click ? ts.b : snapGrid(ts.b), ps = partsNow().filter((p) => nm !== 'Intro' || p.name !== 'Intro' || Math.abs(p.b - b) < 0.01), k = ps.findIndex((p) => Math.abs(p.b - b) < 0.01); partUndo();  // ` moves the one Intro to the line, like 1 moves Bar 1
  if (setParts(k >= 0 ? ps.map((p, j) => (j === k ? { ...p, name: nm, by: 'andy' } : p)) : ps.concat([{ b, name: nm, by: 'andy' }])) === false) return;
  const i = partsNow().findIndex((p) => Math.abs(p.b - b) < 0.01); S.sel = 'part'; S.selPart = i; draw(); updateHdr();
  toast(k >= 0 ? `${partLabels(partsNow())[i]}` : `${nm} starts at ${fmtBeat(b)}`, 1200);
}, true);
/* Andy 08:00 Dec 15: F sets a drum fill the way the number keys set parts: a highlight + F = that fill (a picked fill is
   re-set to the highlight); no highlight = a fill from the play line to the next bar's 1 (playing: where you are now). */
addEventListener('keydown', (e) => {
  if ((e.key !== 'f' && e.key !== 'F') || e.metaKey || e.ctrlKey || e.altKey || e.shiftKey || !S.info || !S.warp || S.pv || e.target.matches('input,select,textarea') || $('#overlay').style.display === 'flex') return;
  e.preventDefault(); e.stopImmediatePropagation(); makeFill();
}, true);
// Andy 08:03 Dec 18: a fill is also set from the waveform's right-click menu on a highlight (song.js onWaveMenu)
function makeFill() {
  if (isLocked()) return toast(VER_MSG, 3000, VER_TIP);
  const bl = barLen(), sr = S.selRange && S.selRange[1] - S.selRange[0] > 0.01 ? S.selRange : null, picked = S.sel === 'rg' && S.selRegion && S.selRegion[0] === 'f' ? S.selRegion : null;
  let a0, a1; if (sr) { a0 = sr[0]; a1 = sr[1]; } else { const at = S.playing && S.playBeat != null ? S.playBeat : S.cursor; if (at == null) return toast('Highlight the fill or set the play line first', 3000, 'Drag on the waveform or click it, then press F.'); a0 = snapGrid(at); a1 = (Math.floor(a0 / bl + 1e-6) + 1) * bl; }
  partUndo(); const nid = setRegion(picked || 'fnew', a0, a1); S.sel = 'rg'; S.selRegion = nid; S.selRange = null; draw(); updateHdr();
  toast(`${picked ? 'Fill moved' : 'Fill'}: ${fmtBeat(a0)} to ${fmtBeat(a1)}`, 1400);
}
// Andy 2026-12-14 00:43 local: click a part, loop or fill in the bands, then Delete (or right-click > Remove) takes it out.
function removePicked() { if (!S.warp) return false; if (S.locked) { toast(VER_MSG, 3000, VER_TIP); return true; }
  if (S.sel === 'part' && S.selPart != null) return partsNow()[S.selPart] ? barRemove(BAR_FUL) : false;  // Andy 00:44: a removed part leaves a blank space; Delete on a blank joins it
  if (S.sel === 'rg' && S.selRegion && S.selRegion[0] === 'L') { const g = ((S.bandItems || {}).loops || []).find((x) => x.id === S.selRegion && x.idx);
    if (!g) return false; partUndo(); setLoops(loopsNow().filter((_, i) => !g.idx.includes(i))); S.selRegion = null; S.selRange = null; S.sel = 'cursor'; unloopPlay(); draw(); updateHdr(); toast(`Removed ${g.label} loop${g.idx.length > 1 ? 's' : ''}`, 1200); return true; }
  return false; }
function onBandMenu(e) { e.preventDefault(); if (!S.info || !S.warp) return; const hit = bandHit(e), isLoop = e.currentTarget.id === 'loopband';
  if (hit) { const g = hit[0], rm = () => { if (g.kind === 'loop') setLoops(loopsNow().filter((_, i) => !g.idx.includes(i))); else setRegion(g.id, null); S.selRegion = null; S.selRange = null; unloopPlay(); draw(); updateHdr(); };
    return showCtx([[`Remove ${g.label}`, rm]], e); }  // Andy 22:17 Dec 17: no notes
  const ps = partsNow(), labs = partLabels(ps), b = xToBeat(e.clientX, e.currentTarget), bl = barLen(), items = [];
  if (isLoop) { const k = partAt(b); if (k >= 0) { const end = k + 1 < ps.length ? ps[k + 1].b : beatAt(S.full.dur), len = (end - ps[k].b) / bl, bars = loopBars(len), st = S.clip || 'ful';
      items.push([`Add a ${st} loop on ${labs[k]} (${bars} bar${bars === 1 ? '' : 's'})`, () => { const ls = loopsNow().concat([{ b: ps[k].b, bars, stem: st, part: labs[k], by: 'andy' }]); if (setLoops(ls, ls.length - 1) === false) return; draw(); updateHdr(); }]); } }
  else { const k = partAfter(b); if (k > 0) { const a1 = ps[k].b, a0 = a1 - bl; items.push([`Add a fill into ${labs[k]} (last bar before it)`, () => { S.selRegion = setRegion('fnew', a0, a1); S.sel = 'rg'; draw(); updateHdr(); }]); } }
  if (!items.length) items.push([isLoop ? 'Set Bar 1 and parts first' : 'No part after this point', () => {}]);
  showCtx(items, e); }
function partLabels(ps) { const n = {}; return ps.map((p) => { if (!p.name) return ''; n[p.name] = (n[p.name] || 0) + 1; return (PART_TYPE[p.name] || { numbered: true }).numbered ? `${p.name} ${n[p.name]}` : p.name; }); }  // same rule as parttypes.labels
// parts that start at or after the end of the file (left there by an old grid): the view can't scroll to them
function partsPast(ps) { const end = S.warp && S.full && S.full.dur ? beatAt(S.full.dur) : null; return end == null ? [] : ps.filter((p) => p.b >= end - 0.01); }
function pastGone(gone) { toast(`Removed ${pastWord(gone)} past the end of the song`, 3500, `⌘Z brings ${gone.length === 1 ? 'it' : 'them'} back.`); }
const pastWord = (gone) => `${gone.length} old part${gone.length === 1 ? '' : 's'}`;
function setParts(ps) { ps = ps.slice().sort((a, b) => a.b - b.b);
  { const b0 = S.warp && S.full ? beatAt(0) : null; if (b0 != null) ps = ps.map((p, i) => (i === 0 && p.b < b0 - 0.001 ? { ...p, b: Math.ceil(b0 * 2 - 1e-6) / 2 } : p)); }  // Dec 15: no part (the Intro) starts before the file does
  ps = ps.reduce((o, p) => { const q = o[o.length - 1]; if (q && Math.abs(q.b - p.b) < 0.01) { if (!!p.name >= !!q.name) o[o.length - 1] = p; } else o.push(p); return o; }, []);  // Dec 15: one part per beat (a blank left on a named start stacked up), named wins
  // Andy 01:03 UTC Dec 30: old parts past the end of the file can't be seen or reached, so they never refuse an Outro: his Outro clears them
  if (partsPast(ps).some((p) => p.name) && ps.some((p) => (PART_TYPE[p.name] || {}).place === 'last' && !partsPast([p]).length)) { const gone = partsPast(ps); ps = ps.filter((p) => !gone.includes(p)); setTimeout(() => pastGone(gone), 0); }
  { const bad = ps.find((p, i) => { const t = PART_TYPE[p.name]; return !!t && (t.place === 'first' ? i > 0 : t.place === 'last' && ps.slice(i + 1).some((q) => q.name)); });  // Intro always first (Andy 2026-12-14), Outro always last (2026-12-17): parttypes.misplaced
    if (bad) { const t = PART_TYPE[bad.name]; toast(t.place === 'last' ? `${t.name} is always the last part` : `The ${t.name} is always the first part`, 2600, t.place === 'last' ? `Press ${t.key} on the last part.` : 'Nothing changed: your parts before it stay.'); S.partNo = true; setTimeout(() => { S.partNo = false; }, 0); if (S.undo && S.undo.length) S.undo.pop(); return false; } }
  S.edit.parts = ps; S.edit.parts_mine = true; S.dirty = true;  /* he changed the parts himself (partowner.py) */ syncIntro(ps);
  const nx = ps.find((p) => p.b > 0); if (nx && S.warp) { const cur = M().section; if (!cur || Math.abs(+cur[0] - nx.b) > 0.01) S.edit.section = [nx.b, secAt(nx.b)]; }  // the part after the Groove pins the grid (old Section)
  draw(); updateHdr(); }
const COLORS = { ful: tok('ful-ink'), drm: tok('drm'), ton: tok('ton'), vox: tok('vox'), fill: tok('drm') }; // vox green (Andy 2026-12-11)
const TXTC = { ful: tok('ful-text'), drm: tok('drm-text') }; // text tints of the stem colours, 4.5:1 on the dark greys (Impeccable check 2026-12-12)
const TAGC = { ful: tok('ful'), drm: tok('drm'), ton: tok('ton'), vox: tok('vox') }; // saturated so they read against the greys (Andy 2026-12-11) // stem colours for flags and labels: ful blue, drm red, ton yellow, vox green
const S = {
  tree: [], folder: localStorage.getItem('folder') || '', libLoading: true, libErr: null, files: [],  // Loading… until the first list read (not "No songs waiting") picked: [], anchor: null,
  tray: [], job: {}, unsureOnly: false, settings: {}, settingsOpen: false,
  song: null, info: null, audio: {}, view: 'Layers', p0: 0, span: 30, sel: 'drop', playing: false,
  edit: {}, warp: null, dirty: false,
};
// The app's dark question box (Dec 20, thread "Find what in the app could be unified"): one question, an orange card
// (Enter) and Cancel (Esc). It owns the keyboard while open (hooks.js [data-keys]). Resolves true for the orange card.
function askBox(q, yes, yesSub, sub) { return new Promise((done) => {
  const old = $('#askbox'); if (old) old.remove();
  const el = document.createElement('div'); el.id = 'askbox'; el.className = 'waveask'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-label', q.replace(/<[^>]+>/g, ''));
  el.innerHTML = `<div class="la-box ab-box"><div class="la-q">${q}</div>${sub ? `<div class="ab-sub">${sub}</div>` : ''}<div class="la-b"><button class="la-card pri" id="ab-yes"><b>${yes}</b><span>${yesSub || 'Enter'}</span></button><button class="la-card" id="ab-no"><b>Cancel</b><span>Esc</span></button></div></div>`;
  const end = (v) => { el.remove(); done(v); };
  el.onclick = (e) => { const b = e.target.closest('button'); if (b) end(b.id === 'ab-yes'); else if (e.target === el) end(false); };
  el.dataset.keys = ''; el._keys = (e) => { if (e.key === 'Escape') { e.preventDefault(); end(false); } else if (e.key === 'Enter' && !e.repeat) { e.preventDefault(); end(e.target.id !== 'ab-no'); } };
  document.body.appendChild(el); el.style.display = 'flex'; el.querySelector('#ab-yes').focus(); }); }
// The same dark box with a typing line (Andy's card 17:45 Dec 20: no grey browser boxes anywhere): a chord, a preset's
// name. Resolves the typed words (trimmed), or null for Cancel / Esc / nothing typed.
function typeBox(q, value, yes, hint) { return new Promise((done) => {
  const old = $('#askbox'); if (old) old.remove();
  const el = document.createElement('div'); el.id = 'askbox'; el.className = 'waveask'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-label', q.replace(/<[^>]+>/g, ''));
  el.innerHTML = `<div class="la-box ab-box"><div class="la-q">${q}</div><input id="ab-in" class="ab-in" type="text" autocomplete="off" spellcheck="false" placeholder="${esc(hint || '')}" value="${esc(value || '')}"><div class="la-b"><button class="la-card pri" id="ab-yes"><b>${yes || 'OK'}</b><span>Enter</span></button><button class="la-card" id="ab-no"><b>Cancel</b><span>Esc</span></button></div></div>`;
  const inp = el.querySelector('#ab-in'), end = (ok) => { const v = inp.value.trim(); el.remove(); done(ok && v ? v : null); };
  el.onclick = (e) => { const b = e.target.closest('button'); if (b) end(b.id === 'ab-yes'); else if (e.target === el) end(false); };
  el.dataset.keys = ''; el._keys = (e) => { if (e.key === 'Escape') { e.preventDefault(); end(false); } else if (e.key === 'Enter' && !e.repeat) { e.preventDefault(); end(e.target.id !== 'ab-no'); } };
  document.body.appendChild(el); el.style.display = 'flex'; inp.focus(); inp.select(); }); }
