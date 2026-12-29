// ---------- View: which tab is open, how its song list is ordered, and whether Learn is asking ----------
// Andy 2026-12-15 22:43 (architecture review idea 2): nine fields decided "which screen and which list am I in", written
// from 7 files; Learn being on was read off the old list filter, so opening a finished song from Home flipped the list
// to Export order inside the Learn tab. Now the tab owns the list: setTab() (shell.js) calls viewList(), and any other
// write is put back by viewSync() before the list draws. Learn asks only about a song that still needs learning.
const TAB_LIST = { home: ['ready', 'all'], downloads: ['ready', 'all'], tests: ['answer', 'answer'], learn: ['answer', 'answer'], export: ['ready', 'ready'] };  // Tests shows Learn's order: the test run on top  // [filter, order]
function viewList(filter, order, sort) { S.lfilter = filter; S.lorder = order === undefined ? filter : order; S.lsort = sort || null; S.trayKey = null; }
function listChanged() { S.trayKey = null; }  // the list's rows or order changed: draw it again
function viewSync() {  // true when it had to put the tab's list back
  const v = S.tab && TAB_LIST[S.tab]; if (!v || S.lfilter === 'fix') return false;  // "fix similar songs" shows its own list for a while
  if (S.lfilter === v[0] && S.lorder === v[1]) return false; viewList(v[0], v[1], S.lsort); return true; }
function learnActive() {  // the Learn tab is open on a song that still needs learning (or is about to open one)
  return S.folder != null && S.tab === 'learn' && (!S.song || songStatus(S.song).step === 'answer' || !!(typeof reviewing === 'function' && reviewing()) || !!(typeof tChordsOnly === 'function' && tChordsOnly())); }
