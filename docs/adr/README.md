# Architecture Decision Records

One file per decision, named `NNNN-short-title.md`. Each records context, the decision, and its consequences.

## One app (2026-12-10)

0043 browser page on the M1 · 0044 test run first · 0045 unattended through rename · 0046 app writes .asd ·
0047 warp fixer in the page · 0048 settings presets and rule versions · 0049 cost cap and Mac notifications ·
0050 Stems subfolder, true duplicates, browser tags · 0051 run details · 0052 silent settings, break finder ·
0053 one tempo range and feel · 0054 analysis tags · 0055 review changes adopted · 0056 model per stem type · 0057 second review adopted, FLAC/WAV in, FLAC out · 0058 anchor the grid where the drums enter · 0059 vocal and tonal stems in loose-intro songs · 0060 drum fills and perc intros get their own files · 0061 beat-offset tag in vox/ton names · 0062 one key tag (A#m) · 0063 watch folder linked to Live's Places · 0064 trim full songs in place before the grid · 0065 Beat This for tempo, MIK for key · 0066 the drop is where the steady groove starts. Build plan: docs/APP-PLAN.md.
- [0067](0067-track-view-like-live.md) Track view: close copy of Live's Clip View; Drop, Intro, Fill markers
- [0068](0068-four-step-pipeline-trim-off.md) Four-step pipeline (Grid, Split, Clips, Name); Trim off by default
- [0069](0069-full-song-warp-map-is-never-changed.md) The full song's warp map is never changed by the pipeline
- [0070](0070-batch-asks-first-then-runs-then-review.md) A batch asks its questions first, runs unattended, then each song can be adjusted
- [0074](0074-app-asks-questions-per-song-type.md) After a batch, the app asks a few questions per song type (A/B listen) to tune itself
- [0075](0075-count-first-then-markers.md) Get the count right first (bar count, the 1, count health for the piles); the markers hang off it
- [0076](0076-fills-named-by-start-beat.md) A drum pickup with more than one hit is also a Fill; fills are named by the beat they start on, one of each type per song, cleanest kept; a fill votes for the 1 and its first hit is pinned to the grid on the full song
- [0077](0077-one-to-answer-list.md) One "To answer" list replaces Hard, Check and Questions; every unsure song asks its own question, a fix box every 5 answers per type
- [0078](0078-songs-in-3-and-a-moving-1.md) Songs in 3 and a 1 that moves: one count question with three answers, waltzes in 3 in the app and Live, triplet grid for 12/8, "1 moved?" asked with a Restart marker, steady tempo
- [0079](0079-waveform-feel.md) The waveform's feel: plain pointer, calm Magic Mouse scrolling, warp markers only in the top strip, a click while playing jumps there, Follow, sections lit only when picked, % only near the marker, edge creep
- [0080](0080-library-search.md) A search box in the library: far left of the top bar, open folder only, matches artist/title/key/tags, stays on your tab, ⌘F, kept across folders
- [0081](0081-question-box-and-learn-tray.md) A cleaner question box (one strip with Confirm, amber only while waiting, "1 of 2", markers are the Drop/Section answer) and an always-open learn tray (listen, teach, Set all, to answer)
- [0086](0086-one-notebook-per-song.md) One notebook per song on the 4TB (Stem App/Notebooks), found by sound: marks, grid, answers and every change kept; identical copies share; a new copy carries answers only if it lines up
- [0087](0087-scoreboard-on-andys-answers.md): one scoreboard scores every marker finder on Andy's answers
- [0088](0088-export-in-its-own-module.md): Export (rename, tags, (ful), undo) in its own module, behind its guard
- [0089](0089-one-learner.md): one learner for the whole library, every 5 Confirms, judged by the scoreboard (Helping / Neutral / Making it worse), song history with locked earlier versions, padlock = Confirm
- [0090](0090-page-in-screens.md): app page split into ui/app.css + 8 scripts (no visible change); Next part kept; fills part-start gate softer
- [0091](0091-lessons-judged-on-held-out-songs.md): a lesson is scored on songs it did not learn from (4 piles), needs 8 answers of a kind and a held-out gain of 2 to switch
- [0092](0092-answers-without-audio-are-scored.md): answers on trashed test songs are scored from saved listening + old grids (The One, next part; Intro/Pickup only if answered since 13 Dec)
