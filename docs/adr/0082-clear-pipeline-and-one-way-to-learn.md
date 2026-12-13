# 0082 A clear pipeline: one button, one way to learn, default first

Date: 2026-12-13 · Decided by: Andy (04:31-04:54 UTC, grilling on cards in the thread "Make the app's pipeline clear while answering")

Reference: Ableton Live 12. Code read at 49d70ed (`app/index.html` `learnTray`, `#savewrap`, `S.drag111`;
`app/engine.py` `record_answer`, `export_plan`; `app/questions.py`). Nothing in the app was changed by this ADR;
the build goes to the app thread. Builds on ADR 0081 and the teach-first design (memory teach-first-folder).

Mockup: project files `app-mockups/pipeline-clear-2026-12-13.png`, copy in `docs/adr/img/`.

## Where things stood

Andy, answering Test Motown 20 E: Save sitting beside Confirm is confusing; it's unclear what the app is learning
and how many are left; the Drop turns yellow while dragged; "Export names" means nothing; the whole pipeline is
unclear about what it's doing and learning.

- `#savewrap` (Save + ▾) appears on any unsaved change. Confirm also saves, so on an unanswered song Save did half
  of Confirm.
- Dragging the Drop drew an orange "1.1.1" preview (`S.drag111`) while the real black flag stayed put until release.
- The tray said only "Teaching Drops on cold-start songs · 1 of 5 answered".
- Save/Confirm kept Drop, Section and Intro in the answer key (Pickup not kept). Only Drop and Section learned
  (per song type, every 5 answers); fills learned every 5 dragged regions; Intro was kept but unused.
- "Export names" = the final rename of every stem and .asd to the naming rule.

## Decision

### Song header

1. **One button that changes its name.** (04:33) An unanswered song shows `Confirm ›` only. A song already
   confirmed and then changed shows `Save` (with ▾ = what changed / Revert) in the same place. Never both.
2. **Dragging the Drop moves the black Drop flag itself.** (04:36) No orange preview copy. It still snaps to
   hits within 6 px (⌥ = free), and the grid still rebuilds only on Confirm (03:19 rule).

### One way to learn (04:38-04:47)

3. **Default first.** (04:43-04:44) Every song type starts on the default numbers. A lesson opens for a type only
   where the default trips up: when Andy has moved the same marker on 2 songs of that type. Fix them is offered
   only if the learned numbers beat the default on his answers.
4. **One learning path for every marker.** (04:42 "one by one") Drop, Section, Intro, Pickup, fills, tonA and
   tonB all use the same lesson: 5 songs of a type, then the Fix them box. Every marker on a confirmed song is
   kept in the answer key from now on, **Pickup included** (new: `record_answer` stores `pickup`). Markers are
   switched on one at a time: Drop and fills now; Section, then Pickup, then Intro, each only after it beats the
   old finder in an offline test (marker-logic picks 04:15).
5. **Set any marker you hear.** (04:38) Andy may place every marker on the songs he's answering; they all count.

### The Analyze tray

6. **Steps** (04:47; teach-first trimmed to 1 check song per type):
   1. Listen to the folder (Start + before-run questions, as ADR 0081)
   2. Check 1 song per type: one song per type on the default. Right = that type keeps the default; a moved
      marker opens that type's lesson (4 more songs), as the 02:43 teach-first pick.
   3. Set all
   4. Answer the unsure songs
   5. Fix similar songs
   6. Finish the folder: Find tonA/tonB loops, Check keys
7. **Each finished step keeps one grey result line** (04:48), e.g. `✓ Listen · 20 songs, 4 song types`,
   `✓ Check 1 song per type · 3 right on the default · Drum intro missed → lesson`, `✓ Set all · 20 songs marked · 6 unsure`.
8. **The lesson says what it's learning and the payoff** (04:37):
   "Learning where the Drop is on songs that start with drums. **1 of 5 answered.** At 5 it can fix 4 more songs like this."
9. **Every lesson in the folder is listed** (04:40) under it: "2 lessons left", done ones ticked
   (`✓ Drop · band from the start (default is right)`, `▸ Drop · drum intro 1 of 5`, `Tempo · quiet intro 0 of 5`).
10. **What this song teaches** (closed on the recommended option after Andy's "Ok" 04:50): a line under the
    lesson, updating as markers are placed: "This song teaches: Drop, Fill · Saved for later: Intro, Pickup".

### Renaming

11. **Renaming is NOT a pipeline step.** (04:54 "that's a separate feature") It leaves step 6 and lives in the
    tray's ⋯ menu as "Rename the files". When used, it first shows 3 example before → after names, e.g.
    `Superstition (drm) → 100_Ebm Stevie Wonder - Superstition (drm)`, then Rename and Undo (04:47).

### Feel label (04:55-04:59)

12. **Each song gets a second label, its feel**, beside its start type (04:58): Straight 4, Swung/shuffle,
    Slow 12/8, In 3, Live tempo (drifting drummer). Shown as e.g. "Drum intro · Shuffle". The feel sets up the
    grid; the start type sets the markers; each learns on its own (a feel lesson tunes the grid, a start-type
    lesson tunes markers). Why: in the 04:28 offline test 10 of 14 Drop misses came from the grid (12/8 and blues
    with no beat near the Drop, wrong 1), which marker lessons can't fix. Detect feel from what the app already
    hears (ADR 0075/0078 count and 1-moved checks, swing, tempo drift).
13. **The check songs cover both labels** (04:59): step 2 picks the fewest songs that cover every start type AND
    every feel in the folder (one shuffle drum-intro song checks both). It plays with the click on. A wrong grid
    opens that feel's lesson; a wrong marker opens that start type's lesson. The step's result line names both,
    e.g. "✓ Check songs · 4 songs · Shuffle grid off → lesson".
14. **Lessons carry over to new folders** (05:01). A new folder starts with everything learned so far; that
    start type's or feel's check song tests the carried lesson, and if it's wrong the new folder gets its own.
15. **Fixing a wrong label** (05:01, both): the song header shows `Drum intro · Shuffle`, and each word is
    clickable to pick the right one from a short list (grid or markers redo on Confirm). When the app is unsure,
    the question strip also asks, e.g. `Feel?  Straight  Shuffle  12/8`.
16. **Library: two sortable columns, Start and Feel** (05:02).

### Amendment: one number, optional tools (Andy 06:02-06:07 UTC)

Andy: "it says 3 to answer then 0 of 5... for what?" and everything after answering "should feel optional and
equal". Mockup `app-mockups/analyze-tray-optional-2026-12-13.png` (copy in `docs/adr/img/`). Replaces items 6
(steps 5-6), 8, 9 and 10 where they differ.

17. **One number while answering** (06:03). Step 4 lists the songs to answer, each with its question
    (`▸ One Sweet Day V2 · Tempo?`, `Car Wash · Drop?`), ticked ✓ as answered. Under the open song, one plain line:
    "Your answer also teaches the tempo on drum-intro songs." No "of 5", no "kept/moved" counts, no separate
    "This song teaches" line (markers saved for later can be named on the same line: "· Intro, Pickup saved for later").
18. **Numbered steps end at "Answer the unsure songs"** (06:03). Below them, under a small "Any time, in any
    order" label, equal optional buttons: **Fix similar songs · Find loops · Check keys**, each showing ✓ once used.
    Rename stays in the ⋯ menu (item 11).
19. **Lessons live behind Fix similar songs** (06:04). No lesson list while answering. The button turns amber,
    "Fix similar songs · 1 ready", when a lesson is ready; clicking it shows the lessons and what each would fix
    (the existing Fix box).
20. **The optional row shows from Set all onward** (06:07), usable while songs are still left to answer.
21. **Balanced layout** (06:09, mockup `app-mockups/analyze-tray-balanced-2026-12-13.png`): the song list is a
    3-column grid: a narrow ✓/▸ column, song names all starting on the same line, questions right-aligned (a
    ticked song shows its answered topic in grey). The teaching line is short ("Also teaches: tempo on drum-intro
    songs"), one line, lined up under the song names. The "Any time" buttons sit at the very bottom of the panel,
    full width, same size, stacked.

## Consequences

- Teach-first's "5 teaching songs per big type" is replaced by 1 check song per type on the default; the
  "Mark the teaching songs" step becomes "Check 1 song per type".
- Grid accuracy (the grid-first work picked 04:28) gets a home in the same lesson flow via feel lessons.
- Fewer lessons overall: types the default already gets right never ask for teaching (the 04:28 offline test
  found the default about as good as learned numbers on 33 songs).
- The answer key grows a `pickup` field; Intro/Pickup/Section lessons stay off until their offline tests pass.
