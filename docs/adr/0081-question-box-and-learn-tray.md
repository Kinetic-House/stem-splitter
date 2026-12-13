# 0081 A cleaner question box, and a learn tray that's always open

Date: 2026-12-13 · Decided by: Andy (02:44-02:56 UTC, grilling on cards in the thread "Clean up the question box")

Reference: Ableton Live 12's flat controls. Code read at bc2b568 (`app/index.html` `qBarHtml`, `#songbar`, the fix tray).
Nothing in the app was changed by this ADR; the build goes to the app thread. It builds on ADR 0077 (one To answer
list) and the teach-first folder flow being settled in the app thread.

Mockups: project files `app-mockups/question-box-clean-2026-12-13.png` (before/after) and
`app-mockups/learn-tray-states-2026-12-13.png` (the tray's four stages). Copies in `docs/adr/img/`.

## Where things stood

The song view's top row ended with one amber pill and two more controls:
`Grooving intro ●●●○○ · ● Tempo? [A] [B] +1` then `🔒` then `Confirm ›`. The footer above read
`1 file to replace · 12 songs to answer · next: <song>  Open ›`. Andy: "make this cleaner".

## Decision

### The question strip

1. **Song type and learning dots leave the box.** They move to the learn tray (below). (02:44)
2. **The red/amber "how unsure" dot leaves the box.** It stays only in the To answer list. (02:46)
3. **"+1" becomes "1 of 2" in front of the question.** A song with one question shows nothing extra. (02:46)
4. **The padlock moves next to the song name**, left of the title. (02:47)
5. **Tempo and key buttons say the answer**: `98  49`, `C#m  E`. (02:47)
6. **Drop and Section have no buttons: the markers are the answer.** (02:55) The song opens with the Drop (or
   Section) marker already on the app's best guess (02:55); the other guess shows as a faint flag. Drag the marker
   if it's wrong. Confirm takes whatever is on the song. Replaces A / B / Neither and the "drag, then That's it"
   step. For learning, Confirm with the marker untouched counts as agreeing with the guess; a move counts as his
   own spot.
7. **Question and Confirm are one strip**, Confirm last, a thin divider between: (02:48)
   `1 of 2  Tempo?  [98] [49] │ Confirm ›` · `2 of 2  Drop?  drag the Drop if it's wrong │ Confirm ›`.
   A song with no question shows Confirm alone.
8. **Amber only while a question waits.** (02:48) Once answered the strip turns grey and says what happened,
   e.g. `Drop  moved 4 bars later ✓` or the tempo picked, lit. No question: no strip colour at all.

### Footer

9. **The footer line goes.** Its Open button is dropped (02:49); "N songs to answer · next: <song>" moves into the
   learn tray (02:49), and so does "1 file to replace" (item 14, 02:57).

### The learn tray (always open, right of the library)

10. **The tray is always showing**, not only when a fix is ready, including as soon as a new folder is scanned.
    (02:44, 02:53)
11. **While answering it shows the type being learned and what it has noticed so far**: (02:45)
    `12 songs to answer · Next: <song>` / `Learning Grooving intro · Drop ●●●○○ 2 more answers` /
    `So far you picked the band over the singer 3 of 3:` and the songs behind that. At 5 answers it becomes the
    Fix them box (ADR 0077 as amended 01:56).
12. **Song titles in the tray are clickable** (02:51): the song opens in the waveform showing what the note means
    for it (his marker and the other guess flagged; in the fix box, the current and the fixed spot, as today).
    The Next title opens that song.
13. **Four stages for a new folder** (02:53), following the teach-first flow:
    1. *Listening*: `142 of 310 songs`, a progress bar, song types found so far with counts. Nothing written yet.
    2. *Teach*: teaching songs left; each big type with its songs (✓ done, ▸ current, the one it's sure of marked),
       learned types with one check song.
    3. *Learned*: per type `Matches your marks 2 of 5 → 5 of 5`, then one `Set all 310 songs` button.
    4. *To answer*: as in 11.
14. **The tray's top line always shows where the whole folder stands** (02:57), above whatever stage it is in:
    `310 songs · 220 confirmed · 12 to answer · 1 to replace`. During Listening the counts that don't exist yet
    are left out. "To replace" links to the Problems tab.

## Notes for the build

- Keys: 1/2 still play/pick tempo and key choices. For Drop/Section, keys 1/2 can play the marker spot and the faint
  guess (listening only); Enter confirms.
- Remove from the box: `.qlearn`, `.pdot`, `#qneither`, `#qdrag`, the `+N` hint. Move `#lockbtn` before the song
  name. Footer: drop its Open button.
- The tray's teach/listen stages depend on the app thread's teach-first build; this ADR only fixes their look.

## Amendment, 03:09-03:14 UTC: make the tray readable

Andy, looking at the live tray: "this doesn't feel user friendly". Replaces items 11, 13 and 14's look
(mockup `app-mockups/learn-tray-steps-2026-12-13.png`, copy in `docs/adr/img/`).

15. **Top: one big number, details under.** Big `12 to answer`, then small grey `of 20 songs · 7 easy · 1 file to replace`.
    The separate status line and the second "12 songs to answer" heading go. (03:12)
16. **Up next**: a tiny grey "Up next" label, then the song title alone on its own line (cut with … if long), the
    whole line clickable, no underline. (03:12)
17. **Learning line in plain words, no dots**: `Teaching Drops on cold-start songs` then `1 of 5 answered`. The
    "At 5 answers it shows…" sentence goes. (03:13)
18. **Step by step** (03:12, OK 03:14): the tray is a numbered checklist of the folder:
    1 Listen to the folder · 2 Mark the teaching songs · 3 Set all · 4 Answer the unsure songs ·
    5 Check what it learned, then Fix them. Done steps show ✓ in grey; future steps are grey with their number;
    only the current step is open (orange number, faint amber background) and holds its details (Up next,
    the learning line, the "so far you picked…" songs, or the stage's own content from item 13).
    Folders that skipped the teach stages (older folders) show steps 1-3 as ✓.
