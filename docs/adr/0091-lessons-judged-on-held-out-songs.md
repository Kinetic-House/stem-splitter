# 0091: A lesson is judged on songs it did not learn from

Date: 2026-12-14 (Andy picked "Honest scoring first" from the app review, 16:06 UTC)

## Decision

Since ADR 0089 a lesson fitted each finder's numbers on all of Andy's answers and then scored those numbers on the
same answers. A fit always looks better on the songs it was fitted to, a kind of song was fitted from as few as 3
answers, and a gain of one song switched the finder and redid every unconfirmed song.

Now, in `app/learner.py`:

- His answers are dealt into `FOLDS` (4) piles by a hash of the song's path, the same pile every lesson.
- For each fit that finds something better, each pile is scored with numbers fitted on the other piles only
  (`_held_out`). A pile whose fit finds nothing better keeps today's numbers, so it scores as before.
- The gate (ADR 0087: the marker's score up, no other marker down) is applied to that held-out board.
- "Helping" needs a held-out gain of `MARGIN` (2) or more. Less is Neutral.
- A kind of song is fitted only from `MIN_SONGS` (8) answers; inside a pile's fit the floor is half that.
- The numbers that are switched to are still the ones fitted on all of his answers.

`app/scoreboard.py` gains `only(board, rels)` and `merge(boards)`, and each song's result keeps its within-a-bar
count (`b`) so a board can be cut and put back together.

## Cost

A lesson runs each fit 1 + `FOLDS` times. The scoring itself costs the same (each song is still scored once per
candidate). The fills fit is the slow one.

## Not done here

Answers whose audio is gone are still not scored (waiting on a count from the Mac).
