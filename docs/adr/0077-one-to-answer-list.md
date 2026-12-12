# 0077 One "To answer" list: every unsure song asks its own question

Date: 2026-12-12 · Decided by: Andy (20:20-20:25 UTC, grilling on cards; "write it up and build it" 22:03 UTC)

Changes: ADR 0074 (questions per song type) and the Easy/Check/Hard piles (memory note difficulty-piles), plus the
keypress review from the speed review (a8f1eb8, b7a35e0). Builds on ADR 0075 (count health decides Easy).

## Why

An unsure song showed three overlapping things: a Reason in the list ("Check: finders disagree"), A/B/C Drop
buttons in the song header, and, if it was one of the 5 picked for its type, a question bar with its own
Pick A / Pick B. Hard, Check and ❓ Questions were three tabs over much the same songs, and Enter confirmed in one
place but skipped to the next question in another. Andy found the Reason column and the Questions feature confusing
side by side.

## Decision

1. **One list.** Hard, Check and ❓ Questions merge into one **To answer** tab. Tabs read
   **To answer · Easy · Confirmed** (plus Waiting, Failed, Replace these files, Re-fixed and 🧠 Teach tray when they
   have songs). A red dot marks songs the app was very unsure about (old Hard), an amber dot a little (old Check).

2. **Every unsure song asks one question.** The Reason column is renamed **Question** and shows the song's first
   open question in plain words, e.g. "Drop: A or B?", "70 or 140?", "Section: A or B?", "Happy or moody?". More
   open questions show as "+N" ("70 or 140? +2"). Failed and damaged songs keep their note in that column.
   The A/B/C Drop and Section buttons in the song header and the separate question bar go; the question shows in
   one place on the open song (the bar above the waveform), the same wording as the list.

3. **Order: biggest song type first.** To answer is sorted by song type (ADR 0074: how it opens + what's unsure),
   biggest type first, so Andy's answers retune the most songs. Within a type, the most typical songs come first.

4. **Answering.** A song opens playing (with the click, 1 bar before guess A). 1/2/3 hear and pick A/B/C
   (Neither = drag the marker, still counts as an answer). Enter moves to the song's next question in order: tempo,
   Drop, Section, key. **The Enter after the last question confirms the song** (fills and tonA/tonB cut) and opens
   the next song in To answer, playing. Every answer goes into the answer key as a touched song, whether or not the
   song was one of a type's "5 to ask".

5. **The fix box.** When a type reaches 5 answers, the app **stops right then**, before the next song opens, and
   shows a box:
   - what it learned, in plain words, e.g. "You chose where the band comes in over where the singer comes in 4 of
     5 times, so drum-intro songs now trust the band";
   - how it helps: "your 5 answers right now 2 → with this 5";
   - **every** song it would change (name, old → new Drop bar), with **10 spread picks** to hear first:
     1 plays the old marker, 2 the new;
   - **Fix them / Keep old.** Never automatic. Fix them re-places markers and rewrites the .asd of unconfirmed songs
     of that type (old warps kept, undo); confirmed songs never change. Fixed songs are re-sorted: now-sure ones go
     to Easy, the rest stay in To answer.

6. **No round cap.** Every 5 more answers of a type bring the box back, but only if the new numbers get more of
   Andy's answers right than the ones in use. If nothing improves, he isn't stopped. (Replaces ADR 0074's "one more
   round of 5 if 10+ still unsure, then stop".)

7. **Easy is unchanged.** "Confirm all Easy" and "Easy was right on N of M songs you marked" stay.

## Replaces

- The Hard and Check tabs and the ❓ Questions tab (and its "Ask me questions" / type chips bar): the types are
  built automatically after the batch and sort To answer.
- ADR 0074 points 5 (5 songs per type asked), 6 (question bar + Next question ›; answering doesn't confirm),
  7 (result shown in the Questions tab) and 8 (one more round).
- The header A/B/C Drop/Section chips.

Kept from 0074: types, topic order (tempo before Drop, speed review), answers saved in the folder preset and
carried to new folders, Use it = Fix them semantics.
