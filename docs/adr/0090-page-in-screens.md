# 0090: The app page is split into screens

Date: 2026-12-14 (review idea 5)

## Decision

`app/index.html` held one 3,400-line script and all the CSS (420 KB). It is now the page's markup plus:

- `app/ui/app.css`: all styles.
- `app/ui/*.js`, loaded in this order, each a plain script sharing one global scope as before:
  `core.js` (shared helpers, state, library rows), `library.js` (folders), `tray.js` (Analyze tray, questions, search),
  `panels.js` (settings, Tuning, window sizes), `song.js` (song view, waveform, pads pane, context menus),
  `playback.js` (audio, minis, click track), `edit.js` (lock/Confirm, revert, undo, loops button), `push.js` (Ableton Push).
- The server serves `/ui/<name>.js|css` with no caching.

Nothing visible changes. Start-up work that needs a function from a later file waits with `whenReady` (core.js):
a `setTimeout(…, 0)` can run between two script files.

## Checked

Old and new pages side by side on the same fake library (Playwright): page at load, a folder's rows, the song bar,
History, Tuning and Settings text identical; no page errors.

## Also settled the same day (queued jobs while Andy was away)

- Next part: kept as is. It already is the parts finder's first part after The One (one finder). Taking away the
  4/8-bar lean scored worse on a frozen copy (Next part 22 -> 11, refit 13/19; parts 37 -> 24-28), since 25 of
  Andy's 42 next parts are a multiple of 4 bars. About 6 of his sit between bar lines, out of any finder's reach.
- Fills: `fills.PART_GATE` 2.0 -> 1.5 (106 -> 107 of 118, nothing lost, no new extras).
