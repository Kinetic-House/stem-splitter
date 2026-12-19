# Second plan review (2026-12-10)

A cold, independent read of `APP-PLAN.md`, ADR 0043-0055 and the first review (`PLAN-REVIEW.md`), looking for what
the first review missed. Review only: no code changed, nothing on the 4TB touched, the format proof not started.

Besides the repo, I read AbleKit's README and its write-up of the `.asd` format, Ableton forum posts on where Live
keeps tags, and Modal's budget docs. Where a point rests on one of those, it says so.

## Verdict

**The plan is sound. Go ahead with step 1 (the format proof), with the additions below.** The order is right: the
riskiest bet is tested first, there is a fallback, nothing is ever deleted, and the warp plan (not the `.asd`) is the
master record.

The first review covered the obvious risks well. What it missed is mostly about **what happens after the files are
written**: Live quietly overwriting them, tags not showing, late renames, and Andy moving things by hand. None of
these change the design. Seven of them should be settled before release 1 is built, and most are just extra lines in
the proof.

## Risks the first review missed, ranked

| # | Risk, in plain words | Fix |
|---|---|---|
| 1 | **Live silently replaces any `.asd` it doesn't like, and the warp is gone.** AbleKit's author saw this: a file Live rejects is re-analysed and overwritten with no message. If a Live update changes the format, Live could wipe warps folder by folder as Andy browses, and he would only notice by ear. The first review's "re-run the proof after updates" relies on remembering to. | Turn off Live's automatic updates. Add a **Check library** button that compares every `.asd` with the hash ledger and rewrites the ones Live replaced. In the proof, try marking app-written `.asd` files read-only and see if Live copes. Keep a copy of the warp plans on the drive beside each folder: today the only copy would be the database on the M1's internal disk. |
| 2 | **Tags may not show up.** Live's browser shows its own index, not the tag files in each folder. AbleKit's README says the tag files "can lag behind it, sometimes indefinitely". Writing with Live closed (the first review's fix) doesn't prove Live will pick them up, especially for files Live has already indexed. | In the proof, tag files Live has **already** browsed, change the tags a second time, and do it on a folder of a few hundred files, not five. AbleKit can read Live's index, so the app can check tags landed instead of Andy eyeballing it. |
| 3 | **Wrong tag spellings leave permanent junk in Live's browser.** Live's key tag is `Key\|A♯` plus `Key\|Minor`, not `A#m`. Anything spelled differently becomes a new tag that stays until removed by hand. The same goes for every new tag group (Feel, Era, Fidelity...). | One fixed tag list in the app, checked against the tags Live already knows before anything is written. The test review shows "new tags this run will create" for Andy's OK. |
| 4 | **Tags are tied to the file name, and the plan renames after tagging.** Live's tag file lists samples by name, so a rename orphans the tags. Related gap: fixing a listen-list song after the run can change its BPM, which changes its name, its stems' names, their `.asd` names and their tag entries. The plan only says the warps are rewritten. | Tag **after** rename (or use AbleKit's tag `Rename`). Write down that a listen-list fix that changes BPM or feel renames the song and its stems and carries `.asd` and tags along, as one undoable step. |
| 5 | **Renaming files Andy has already used in Live sets breaks those sets** (samples show as missing). This bites on listen-list fixes and on every release 2 "Update". | AbleKit can find the sets that use a file and repoint them (with a backup). Use it for any rename of an existing file, or at least warn with the list of sets. |
| 6 | **MP3 is the weakest path, weaker than the first review said.** Live's `.asd` for MP3s carries a number nobody understands (non-zero on 10 of 14 MP3s the author measured), so a from-scratch `.asd` for an MP3 is a guess. And MP3 songs give MP3 stems, which is a second lossy encode plus the encoder delay. | Test at least 3 MP3s from different encoders in the proof. Ask Andy whether MP3 songs may give **FLAC stems** (better quality, no delay problem, but it changes his "same type as the source" rule). If MP3 full songs don't hold up, let Live save just those. |
| 7 | **A stale `.asd` is silent.** Live never notices when a file's audio changed under its `.asd`. If anything outside the app touches a stem (the older trim scripts, a tag editor, Mixed In Key re-writing tags, a hand edit), the warp is wrong and nothing says so. | The app never writes into an audio file after its `.asd` exists. Check library (risk 1) also flags any file whose size no longer matches what its `.asd` recorded. Retire the old trim tools for app-run folders. |
| 8 | **Andy reorganises the drive by hand, and folders have vanished mid-project before.** State keyed by path goes stale, and a whole-folder Undo could act on the wrong files or fail halfway. | Recognise files by audio fingerprint and size, not only by path. Before any Undo or Update, re-scan and show plainly what moved or is missing; never guess. |
| 9 | **Disk space and backup.** Stems are 24-bit, so three stems can take several times the space of the song. Nothing checks free space. The 4TB is the only master, and AbleKit's own README says to back up before writing. | The test review shows the folder's projected size (measured from the test songs) against free space. Confirm a backup of the folder exists before the first real run. |
| 10 | **Different Live versions on Andy's three Macs.** These files are Live 12 only; AbleKit says Live 11 and earlier are unchecked. An older Live browsing the drive may ignore or overwrite them. | Confirm every Mac that opens the library runs the same Live 12.x. The app logs the version it last proved against. |
| 11 | **The proof has no pass marks and is too small.** "Closely enough" isn't a number, and 5 clean songs won't hit the edge cases. | Write the pass marks first (for example: grid within 2 ms of a Live-saved copy; no audible flams at ±20%). Add to the 5 songs: a title with an accent, `#` and `&` (Mac file-name encoding is a real trap here); a song over 6:20 (Live changes how it draws the waveform above that length); a mono file; a 48 kHz file; a low-confidence song (Live **crashes** on a saved clip with fewer than two markers, so "1.1.1 only" must still write two); a file Live already indexed. |
| 12 | **Running it without Claude.** The goal is that Andy drives it alone, but the plan doesn't say how the app starts, how he learns what went wrong, or how it gets fixed when Modal, Python or Live changes. | A double-click launcher. Errors in plain words with what to do. An "Export report" button that bundles logs for a Claude thread. Also have the page accept commands only from itself: any website open in the browser can otherwise poke a local app. |
| 13 | **The cost cap is the app's own sum.** If the app's estimate is off or it crashes mid-run, nothing else stops the spend. Project notes also put December at about $74 of the $75 cap already. | Set Modal's own workspace budget (it has a hard monthly cap) as the backstop. Check the month's real spend before the first run. |

Smaller points:

- **A cheap safety net for drums.** If our transients turn out poor, Beats mode can preserve fixed 1/16 notes instead
  of transients. Test it in the proof as plan B before falling all the way back to Live saving.
- **An automatic line-up check.** After each split, add the stems together and compare with the song. It catches
  shifted, cut-short or damaged stems before their markers are copied, and it measures the MP3 delay per file.
- **Don't port AbleKit's writer** (ADR 0046 leaves that open). The library already refuses files that would crash
  Live. Wrap it; don't rewrite it.
- AbleKit is 10 weeks old, has one author and was tested on one Windows library. That matches the first review's
  risk 1. It is under active work (last commit 2026-12-06), which is good, but it also means the pinned copy will
  fall behind quickly; note which fixes the pin includes.

## Overbuilt

- **Release 3, the full Live-style warp editor.** It rebuilds something Live already does well, and hand-saved warps
  are already respected. Build it only if the release 1 fixer proves too slow on a real listen list.
- **The time estimate** that weighs the M1's specs and other running software. Measured speed from the first few
  songs gives the same answer.
- **Preset editor page, spectrogram, break finder.** Fine where they sit in release 2, but each should wait until
  Andy asks for it after real runs. The rules changed daily this week; a settings file is cheaper to change than a
  settings page.

## Missing

In short, from the table: Check library (1, 7), tag order and late renames (4), set relinking (5), a space check and
backup (9), pass marks for the proof (11), a launcher and error reports (12). One more: the test review should show
the **share of songs heading for the listen list**. If a folder is going to put a third of its songs there, Andy
should know before he presses OK.

## Suggested changes (for Andy to decide)

1. Add to the format proof: the extra test files and pass marks (11), the tag tests (2, 3), 3 MP3s (6), read-only
   `.asd` (1), Beats fixed-grid plan B.
2. Add to release 1: Check library; tag after rename; rename on listen-list fixes; space check; warp plans copied to
   the drive; launcher and plain errors; Modal's own budget.
3. Decide: FLAC stems for MP3 songs, yes or no.
4. Confirm: same Live 12 on every Mac, Live auto-update off, a backup before the first real run.
5. Release 2: recognise files by fingerprint (8) and relink Live sets on rename (5) before any Update is offered.
6. Make release 3 conditional.
