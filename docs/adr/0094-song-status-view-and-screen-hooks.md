# 0094: One song status, one view, and screen hooks

Date: 2026-12-15 (architecture review #2, ideas 1-3; Andy: "do 1, 2, and 3 and do test in between")

## Decision

Three modules now sit under the Home · Learn · Export screens (`app/ui/`, loaded first):

- **`status.js`: song status.** `statusOf(tray row, Learn record, check)` is the only place that decides where a song
  is: `state`, `stage`, `step` (listen / answer / ready / problems), `learned`, `finished`, `exported`, `toExport`,
  `problem`, `leftOpen`. `songStatus(rel)` and `statusCounts()` read it for the app. `songState`, `stageOf`,
  `stepKeyOf`, `isFinished`, `exportRels`, `learnCounts`, the Home folder bars, the tab lines and every ring call it.
  Before, there were at least 5 separate rules and the counts disagreed (Export 14 over a tab of 6; 2 vs 4).
- **`view.js`: one view.** The open tab owns the song list: `viewList()` is the only writer of the list's filter,
  order and sort, `viewSync()` puts the tab's list back before the list draws, and `listChanged()` replaces 45 hand
  resets of `S.trayKey`. `learnActive()` replaces the old filter/corner checks: Learn asks only when the Learn tab is open
  on a song that still needs learning. A finished song opened from Home no longer flips Learn's list to Export order.
- **`hooks.js`: screen hooks.** A screen adds to another screen's function with `onBefore` / `onFilter` / `onAfter`
  and a fixed order (10 train, 20 process, 30 the frame, 40 rails), instead of wrapping the global. The 34 wraps are
  now about 50 named handlers. `hookList()` shows them. A handler that throws is logged with its name, and the next
  one still runs.

## Rule for new code

Don't write `fn = function () { … old.apply … }`. Register a hook. Don't work out a song's step or finished state
in place: call `songStatus(rel)`. Don't write `S.lfilter` / `S.lorder` / `S.lsort` / `S.trayKey`: call `viewList` or
`listChanged`.

## Checked

`tools/ui_smoke/run.sh` builds a pretend 6-song library on :8771, runs the 14 status rules (`status.test.js`), then
clicks through Home, Learn and Export in a headless browser (34 checks). It was run before the work and after each of
the 3 steps, passing three runs in a row each time. It also found and fixed one crash on the way: Export opened
straight after a reload, before its settings had loaded.
