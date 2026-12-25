// The Tags pop-up (Andy's grill Dec 24): a Tags button at the right of the waveform header opens a small panel where he
// adds a song's Instruments, Vocals and Mood. Each box suggests a starter list (songtags.py STARTER); a word he types
// that isn't on it joins the list. Every pick is saved at once and goes to Live as a tag (Instrument|Horns …).
// Genre and Era show read-only: they come from the song's folder.
const ST_KINDS = [['instruments', 'Instruments'], ['vocals', 'Vocals'], ['mood', 'Mood']];
function stWords(v) { if (!v) return []; if (typeof v === 'string') return [v]; return v.map((x) => Array.isArray(x) ? x[1] || x[0] : x).filter(Boolean); }
function stBtnHtml() { return `<button class="tb q" id="tagsbtn" title="Song tags\nInstruments, vocals and mood, sent to Live as tags\nClick: edit them" aria-haspopup="dialog">Tags</button>`; }
async function stWordsLoad() { if (!S.tagWords) { try { S.tagWords = await api0('/api/song/tagwords'); } catch (x) { S.tagWords = {}; } } return S.tagWords; }
function stClose() { const p = $('#stpop'); if (p) p.remove(); const b = $('#tagsbtn'); if (b) b.classList.remove('on'); S.stOpen = false; }
function stRowHtml(kind, label, vals) {
  return `<div class="st-row" data-kind="${kind}"><span class="st-lab">${label}</span><span class="st-vals">${vals.map((v) => `<span class="tg st-tg">${esc(v)}<button class="st-x" data-x="${esc(v)}" aria-label="Remove ${esc(v)}" title="Remove">×</button></span>`).join('')}`
    + `<input class="st-in" data-kind="${kind}" placeholder="+ Add" aria-label="Add ${label.toLowerCase()}" autocomplete="off" spellcheck="false"></span></div>`; }
function stRender() { const p = $('#stpop'); if (!p || !S.info) return; const m = S.info.mark || {}, rel = S.song;
  const g = typeof libGenre === 'function' ? libGenre(rel) : '', e = typeof libEra === 'function' ? libEra(rel) : '';
  const ro = (lab, v) => v ? `<div class="st-row"><span class="st-lab">${lab}</span><span class="st-vals"><span class="tg">${esc(v)}</span><span class="st-ro">from its folder</span></span></div>` : '';
  p.innerHTML = `<div class="st-h">Song tags</div>${ST_KINDS.map(([k, l]) => stRowHtml(k, l, stWords(m[k]))).join('')}${ro('Genre', g)}${ro('Era', e)}<div class="st-sug" hidden></div>`; }
async function stOpen() {
  if (S.stOpen) return stClose(); const b = $('#tagsbtn'); if (!b || !S.info) return;
  S.stOpen = true; b.classList.add('on'); await stWordsLoad();
  const p = document.createElement('div'); p.id = 'stpop'; p.setAttribute('role', 'dialog'); p.setAttribute('aria-label', 'Song tags'); document.body.append(p); stRender();
  const r = b.getBoundingClientRect(); p.style.top = (r.bottom + 4) + 'px'; p.style.left = Math.max(8, Math.min(r.right - p.offsetWidth, innerWidth - p.offsetWidth - 8)) + 'px';
  const f = p.querySelector('.st-in'); if (f) { S.stQuiet = true; f.focus(); S.stQuiet = false; } }  // ready to type, but no list over the other rows until he types, clicks or presses ↓ (walkthrough Dec 24)
// Andy 01:42 Dec 25: a tag shows at once, the save runs behind; a failed save takes it back off with a waveform pop-up
async function stSave(kind, vals) {
  if (typeof isLocked === 'function' && isLocked()) return toast(VER_MSG, 3000, VER_TIP);
  const rel = S.song, info = S.info, before = (info.mark || {})[kind];
  const row = (mark) => { const d = typeof libItem === 'function' ? libItem(rel) : null;  // the Library row's hover follows at once
    if (d) { if (kind === 'instruments') d.inst = d.inst_all = stWords(mark.instruments); if (kind === 'vocals') d.vocals = stWords(mark.vocals).join(', ') || null; if (kind === 'mood') d.mood = stWords(mark.mood); } };
  const show = () => { row(info.mark); if (S.song !== rel || !$('#stpop')) return; stRender(); const i = $(`#stpop .st-in[data-kind="${kind}"]`); if (i) i.focus(); };
  const res = await optimistic(`tags:${rel}:${kind}`, 'That tag', () => { info.mark = Object.assign({}, info.mark, { [kind]: vals }); show(); },
    () => api0('/api/song/tags', { rel, kind, vals }), () => { info.mark = Object.assign({}, info.mark, { [kind]: before }); show(); });
  if (res.ok && res.latest && res.r) { info.mark = res.r.mark; S.tagWords = res.r.words; if (S.song === rel && $('#stpop')) { row(info.mark); const f = document.activeElement, keep = f && f.classList.contains('st-in') ? [f.dataset.kind, f.value] : null;
    stRender(); if (keep) { const i = $(`#stpop .st-in[data-kind="${keep[0]}"]`); if (i) { i.value = keep[1]; i.focus(); } } } else row(info.mark); } }
function stSugFor(inp) { const k = inp.dataset.kind, have = stWords((S.info.mark || {})[k]).map((w) => w.toLowerCase()), q = inp.value.trim().toLowerCase();
  const all = ((S.tagWords || {})[k] || []).filter((w) => !have.includes(w.toLowerCase()));
  const hit = q ? all.filter((w) => w.toLowerCase().startsWith(q)).concat(all.filter((w) => !w.toLowerCase().startsWith(q) && w.toLowerCase().includes(q))) : all;
  const out = hit.slice(0, 12); if (q && !all.concat(have).some((w) => w.toLowerCase() === q)) out.push({ add: inp.value.trim() }); return out; }
function stShowSug(inp) { const p = $('#stpop'), s = p && p.querySelector('.st-sug'); if (!s) return; const list = stSugFor(inp); S.stHi = 0;
  if (!list.length) { s.hidden = true; return; }
  s.innerHTML = list.map((w, i) => typeof w === 'string' ? `<button data-w="${esc(w)}" class="${i ? '' : 'hi'}">${esc(w)}</button>` : `<button data-w="${esc(w.add)}" class="${i ? '' : 'hi'}">Add “${esc(w.add)}”</button>`).join('');
  const r = inp.getBoundingClientRect(), pr = p.getBoundingClientRect(); s.style.top = (r.bottom - pr.top + 2) + 'px'; s.style.left = (r.left - pr.left) + 'px'; s.hidden = false; s.dataset.kind = inp.dataset.kind; }
function stAdd(kind, w) { if (!w) return; const cur = stWords((S.info.mark || {})[kind]); if (cur.some((x) => x.toLowerCase() === w.toLowerCase())) return; stSave(kind, cur.concat([w])); }
document.addEventListener('click', (e) => {
  if (e.target.closest('#tagsbtn')) { e.stopPropagation(); stOpen(); return; }
  const p = $('#stpop'); if (!p) return;
  if (!e.target.closest('#stpop')) { stClose(); return; }
  const x = e.target.closest('.st-x'); if (x) { const k = x.closest('.st-row').dataset.kind; stSave(k, stWords((S.info.mark || {})[k]).filter((w) => w !== x.dataset.x)); return; }
  const sb = e.target.closest('.st-sug button'); if (sb) { stAdd(sb.parentElement.dataset.kind, sb.dataset.w); return; }
}, true);
document.addEventListener('focusin', (e) => { if (!S.stQuiet && e.target.closest && e.target.closest('#stpop .st-in')) stShowSug(e.target); });
document.addEventListener('mousedown', (e) => { const i = e.target.closest && e.target.closest('#stpop .st-in'); if (i && document.activeElement === i) stShowSug(i); });  // a click on the box already in focus opens its list
document.addEventListener('input', (e) => { if (e.target.closest && e.target.closest('#stpop .st-in')) stShowSug(e.target); });
document.addEventListener('keydown', (e) => {
  const p = $('#stpop'); if (!p) return;
  if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); stClose(); return; }
  const inp = e.target.closest && e.target.closest('#stpop .st-in'); if (!inp) return;
  e.stopPropagation();  // typing in the box never plays, moves or sets the song
  const s = p.querySelector('.st-sug'), bs = s && !s.hidden ? [...s.querySelectorAll('button')] : [];
  if (e.key === 'ArrowDown' && !bs.length) { e.preventDefault(); stShowSug(inp); return; }
  if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && bs.length) { e.preventDefault(); S.stHi = (S.stHi + (e.key === 'ArrowDown' ? 1 : -1) + bs.length) % bs.length; bs.forEach((b, i) => b.classList.toggle('hi', i === S.stHi)); return; }
  if (e.key === 'Enter') { e.preventDefault(); const pick = bs[S.stHi] ? bs[S.stHi].dataset.w : inp.value.trim(); stAdd(inp.dataset.kind, pick); return; }
  if (e.key === 'Backspace' && !inp.value) { const cur = stWords((S.info.mark || {})[inp.dataset.kind]); if (cur.length) { e.preventDefault(); stSave(inp.dataset.kind, cur.slice(0, -1)); } }
}, true);
