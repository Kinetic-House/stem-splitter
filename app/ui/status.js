// ---------- Song status: the one answer to "where is this song?" ----------
// Andy 2026-12-15 22:43 (architecture review idea 1): Home, Learn and Export each worked out "finished" their own way
// and their counts disagreed (Export 14 over a tab of 6; drop zone 2 vs list 4). Every count, ring, step bar, tab line
// and list filter reads from here. The rules live in statusOf(), a pure function (tests: tools/ui_smoke/status.test.js).
//
//   state  scan state: waiting | running | damaged | failed | nobeat | easy | answer | ready
//   stage  the pipeline stage: listen | problems | check | easy | answer | fills | loops | ready
//   step   the tab it waits on: listen | answer (Learn) | ready (Export) | problems
//   learned / finished   set in Learn (exported songs count too); Home lists these
//   exported             written out with final names
//   toExport             finished, scanned and not exported yet: what Export's "Add all" takes
//   problem              failed | damaged | nobeat, or null
//   leftOpen             left open mid-Learn (Learn's "Left open" list)

const PILE_OF = (x) => x && x.st === 'done' && !x.reviewed && !x.set ?  /* x.set = the Set button was pressed (audit Dec 17b: one rule for "set") */ (x.pile || ((x.flags || []).length ? 'check' : 'easy')) : null;
const DAMAGED = (x) => !!(x && x.st === 'failed' && (x.flags || []).some((f) => /damaged|can't decode|can't read/.test(f)));

// x: the song's tray row (or null), rec: its Learn record (or {}), check: is it a "first song of its kind" check song
function statusOf(x, rec, check) {
  rec = rec || {};
  let state;
  if (!x || ['waiting', 'queued'].includes(x.st)) state = 'waiting';
  else if (x.st === 'running') state = 'running';
  else if (DAMAGED(x)) state = 'damaged';
  else if (x.st === 'failed') state = 'failed';
  else { const pl = PILE_OF(x); state = pl === 'nobeat' ? 'nobeat' : pl ? (pl === 'easy' ? 'easy' : 'answer') : 'ready'; }  // ADR 0077: Hard + Check = To answer
  let stage;
  if (state === 'waiting' || state === 'running') stage = 'listen';
  else if (['failed', 'damaged', 'nobeat'].includes(state)) stage = 'problems';
  else if (check) stage = 'check';
  else if (state === 'easy' || state === 'answer') stage = state;
  else if (x.fills_open) stage = 'fills';
  else stage = 'ready';
  let step;
  if (stage === 'listen' || stage === 'problems') step = stage;
  else if (rec.left_open || ['check', 'answer', 'fills', 'easy'].includes(stage) || (rec.added && !rec.confirmed_at)) step = 'answer';
  else step = 'ready';
  const exported = !!(x && x.exported), learned = step === 'ready';
  return {
    state, stage, step, exported, learned, finished: learned || exported,
    toExport: !!(x && x.st === 'done') && !exported && stage === 'ready' && step === 'ready',
    problem: ['failed', 'damaged', 'nobeat'].includes(state) ? state : null,
    leftOpen: !!rec.left_open,
  };
}

// the app's own view of a song, by path (reads the tray, the Learn records and the check list)
// Lookups by song (Andy Dec 25 "add indexes ... every column we filter, search or sort by"): the Status word, filter
// and sort ask these once per row, so they're Sets rebuilt only when the app fetches a new list, not a scan of the list.
function relSet(slot, list, keep) { if (!S[slot] || S[slot + 'Of'] !== list) { S[slot + 'Of'] = list; S[slot] = new Set((list || []).filter(keep).map((x) => typeof x === 'string' ? x : x.rel)); } return S[slot]; }
function checkTodo(rel) { return relSet('checkTodoIx', S.checks, (c) => c.status === 'todo').has(rel); }  // open Check songs
function inSendQueue(rel) { return relSet('sendQIx', (S.sentV || {}).queue, () => true).has(rel); }  // songs being sent to Live
function songStatus(rel) {
  const x = typeof trayOf === 'function' ? trayOf(rel) : null, T = (S.train && S.train.songs) || {};
  const check = checkTodo(rel);  // ADR 0082 item 13
  return statusOf(x, T[rel], check);
}
// counts over a list of songs (the open folder's library by default)
function statusCounts(rels) {
  rels = rels || (S.lib || []).map((d) => d.rel);
  const c = { n: rels.length, waiting: 0, running: 0, scanned: 0, finished: 0, learned: 0, exported: 0, toExport: 0, problems: 0, learn: 0, leftOpen: 0 };
  for (const r of rels) { const s = songStatus(r);
    if (s.state === 'waiting') c.waiting++; else if (s.state === 'running') c.running++; else c.scanned++;
    if (s.finished) c.finished++; if (s.learned) c.learned++; if (s.exported) c.exported++; if (s.toExport) c.toExport++;
    if (s.problem) c.problems++; if (s.step === 'answer') c.learn++; if (s.leftOpen) c.leftOpen++; }
  return c;
}
if (typeof module !== 'undefined') module.exports = { statusOf };
