# 0089 One learner, judged by the scoreboard

Date: 2026-12-14 (Andy, 08:40-09:07 UTC, thread "Make one learner from your answers")

## Context

The app learned from Andy in six places, each with its own store and its own idea of "better": the old
teach-5-songs-per-group tuner (tuning.py: groups, teaching songs, Fit, Apply), earn.py's rolling last-10 count,
the Drop number search (bakeoff), the learned Section finder (section_learn), the loop and fill lessons, and the
per-folder To answer lessons with a Use it tray (questions.py). Learned numbers lived in app-wide settings, in each
folder's preset and in group settings, so the same kind of song could be placed differently in two folders.

## Decision (Andy's picks)

1. **One learner, whole library, per kind of song** (08:41). Learned numbers live in one store,
   `STATE/learned.json` (`learner.py`): `kinds` (per opening: the Drop numbers and the per-type answers) and `all`
   (Section, loop and fill finder numbers). `engine.learned_for`, `tuning.current` and `questions.learned` read it.
   The first read seeds it from everything learned so far (app-wide settings plus every folder preset), so it
   starts where the app is (Andy 09:05); the old settings are kept in `STATE/learner/settings-before-one-learner.json`.
2. **Every 5 confirmed songs** (09:02) a lesson runs by itself (`questions.answer_confirmed` -> `learner.on_confirm`),
   not during a scan. "Learn now" in Tuning runs one at once.
3. **Judged by the scoreboard** (ADR 0087): the lesson fits each finder on all his answers, then scores today and
   each change on the very same answers in its own process. Verdict per change: **Helping** (its marker up,
   nothing else down), **Neutral**, **Making it worse**. All are shown (Tuning > Learning) (09:02).
4. **Switches by itself** when Helping (08:47): unconfirmed, unlocked songs it would move are redone, tagged
   `relearned` (library tag "↻ relearned"), and the change is in each song's history (by "learner"). Several
   Helping changes go in together only if together they still help; otherwise only the best one.
5. **Undo this lesson** (08:50): the learned numbers go back and every changed song goes back to before the lesson,
   unless Andy confirmed or edited it since (left as he made it, counted).
6. **Song history** (08:50-08:56): 🕘 in the song header lists every change (when, who, what). A line opens that
   version LOCKED (nothing moves; padlock shown). "Use this version" makes it current (later changes stay in the
   history); unlocking it does the same and opens it for editing; "Back to now" returns.
7. **Padlock = Confirm** (08:59): closed means confirmed and locked (and counts as one of his answers); opening it
   un-confirms the song until Confirm again. No lock-without-confirm. Learners never touch confirmed songs.
8. **Quiet / Asking from the same score** (09:01): earn.quiet reads the scoreboard (his last 10 answered songs of
   that kind, 8 right = quiet). earn.json's own count is no longer used.
9. **Old group teaching removed** (09:04): groups/teaching songs/Fit/Apply/spot checks, the batch's Teach step,
   the tuner panel and the preset Lessons/Re-fit are gone. groups.json is still read for the library's behaviour
   tags. Per-folder Drop/Section lessons and the fill/loop region lessons no longer start; the answer-count lessons
   (tempo feel, meter, 1 moved?) still run in questions.py and save into the one store.

## Consequences

- One place to read what the app has learned and one test of whether it got better.
- A folder preset no longer changes the finders' numbers (still holds Grid, Stems, Clips settings).
- Scoring a lesson takes a few minutes (one scoreboard check per change); songs are only written by the server
  after the lesson process has finished.
