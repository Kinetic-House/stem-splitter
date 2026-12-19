# 0093 Learn on rails

Date: 2026-12-15 (Andy, grill 09:54-10:30 UTC, thread "Put the Learn steps on rails")

## Context

Learn showed a whole checklist per step, the library stayed live, and any song or tool could be opened in any order.
Andy wanted the steps "on rails": no distractions, nothing out of order, the quickest path to good answers.

## Decision

`app/ui/rails.js` (loaded before `train.js` so its keys come first; it wraps the other screens' functions after they load):

- **Locked song + focus.** While Learn is open (`railsOn()`), the library, the other left icons and the song bar's
  other tools dim; opening another song is refused unless the app itself moves on (Set this song, Skip, Leave open).
  Esc saves a draft and leaves Learn; the lightbulb reopens the same song at the same question (localStorage
  `stemapp.railsPos`).
- **One question at a time.** Each question zooms to its spot and loops 2 bars before to 2 bars after. Enter = yes,
  next; a fix (drag or key) restarts the loop on the new spot once the mouse is up; Shift+Enter goes back. Lines the
  app is sure of are skipped, except a fixed ~1 in 10 spot check (hash of song + line).
- **Start:** The One, tempo + feel (1/2/3 switch the click; T taps pick between the app's tempo choices; taps far from
  all of them flag the song), the Intro (plays the opening, ` where it starts, near The One = on The One; with under
  2 bars before The One it moves into the Parts play-through), the key only when the key check is unsure (each choice's
  chord plays over the loop).
- **Parts:** one play-through from The One, click on, whole song in view. 2-8 tap parts, leaning back to a bar's 1
  (1 beat early to 2 beats late, close calls to the 1 before). F = a fill into that 1 (its start read from the drum
  stem in the bar before). D = the grid is pulled onto the nearest drum hit at that 1 (checked in the review). → (a
  setting, on by default) jumps to 2 bars before the next likely change (the app's part guesses + loudness jumps);
  "Show likely-change marks" (off by default) draws them. Enter ends the play-through early. Then a review loops each
  tapped part, fill and drift mark: a number renames, Enter next. The app's own untouched parts are cleared first, so
  only his taps count.
- **Drums** (only when asked) starts its count-in + take by itself.
- **Skip asks why:** Not now (to the end of the list, `skipped_at`), Bad file (Problems as damaged), No beat.
  `POST /api/train/skip` (`train.skip`).
- **Order:** runs of 5 songs of one kind (`kindOf`) back to back, then the app's usual order; skipped songs last.
- **Every 10 songs set:** a score check (The One, Tempo, Intro, Parts, Fills before → now), Keep going / Stop.
- The last step never sets a song by itself: when nothing is left to ask, it says so and waits for Enter.

## Consequences

The old per-step question bar is replaced while Learn is open; Leave open (O), ⌘Enter and the step rings still work.
Settings `railsSkip` and `railsTicks` live in ⚙ > Folders > Learn (app-wide).

## Live tempo follows the drummer (Andy, 15:17 UTC Dec 15)

Loose songs (feel Live tempo, picked or because the count is unsteady) get a warp marker on every beat with a kick or snare (Andy 15:29: "lined up to their nearest beat") plus every bar's 1,
walked along the beat tracker so it follows the drummer, each nudged onto the drum attack within 40 ms. No bar
is skipped for "no clear hit". In Learn, the tempo question does it on opening (or key 4 = Live tempo) and shows
the old grid as dashed lines; 1-3 put the old grid back. The server does the same whenever it writes the grid.
