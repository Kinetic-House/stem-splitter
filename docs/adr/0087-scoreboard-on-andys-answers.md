# 0087: One scoreboard scores every marker finder on Andy's answers

Date: 2026-12-14. Andy's picks (thread "Score the marker finders on your answers", 05:32-05:38 UTC).

## Decision
- `app/scoreboard.py` scores every finder the app has for each marker (The One, next part, Intro, Pickup, tempo,
  part starts + names, fills, loops) on the songs where Andy set that marker by hand: answer key for the first five,
  parts_by_andy / fill_checked / sec_by_andy / loops by him for the rest. Songs without audio on disk are left out.
- Right = the same beat as his (bakeoff tolerance: a third of a beat, at most 0.15 s); "within a bar" is shown as a
  second number. Tempo right = the same tempo within 3% (half or double is wrong). Parts need the right name; loops
  the same start (unordered). Intro, Pickup, fills and parts also count "extra": one added where he has none.
- Each marker is scored on its own: later markers are found from HIS earlier ones (next part from his One).
- "today" runs the same code as the batch: `engine.place_one` (taken out of `_drop_and_clips`, writes nothing),
  `find_section`, `_intro_spot`, `pickup_spot` (taken out of `_auto_pickup`), `parts.find`, `fills.find`,
  `find_loops`. Tempo is scored from the record (the oldest grid in the song's notebook history), never re-tracked.
- Scoring writes nothing: `dry()` swaps every save for a scratch copy. It runs in its own process (Check now in the
  Tuning drop-down starts `scoreboard.py check`), because the swap is process-wide.
- Gate: a finder change goes in only if its marker's score (right minus extra) goes up and no other marker's goes
  down (`scoreboard.gate`); songs it broke are listed to hear. Per marker the best finder places it; another stays
  only as a faint second guess if it is right where the best is wrong (`second_guess`); the rest are removed.
