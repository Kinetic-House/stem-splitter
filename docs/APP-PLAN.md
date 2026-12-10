# Build plan: the stem pipeline as one app

Design: ADR 0043 to 0054 (2026-12-10). Steps run in this order; each ends with something Andy can try.

1. **Prove app-written `.asd` files (ADR 0046).** On 5 songs (full track + stems, drums in Beats mode), write `.asd`
   files with AbleKit from our planned warps and onset-detected transients, with no Live save. Include a stem that is
   trimmed, then re-trimmed, with its `.asd` rewritten from the full song's markers shifted by the cut. Andy opens them
   in Live 12: do they load, sit on the full song's grid, keep their markers, and stay unchanged after Live closes? If not, fall back
   to Live saving (16" as optional second worker) and revisit.
2. **Engine.** One resumable per-folder job (state file next to the folder) that chains the existing steps: health
   check, true-duplicate detection by audio (ADR 0050), downbeats, full-track warp plan, `.asd` write, upload + Modal
   split, stem warp + silence strip, rename, browser tags. Held-back no-MIK songs, hand-saved warps kept, silent checks (ADR 0052), feel detection
   and one 60-180 tempo range (ADR 0053), queue, whole-folder Undo, keep-awake and drive-drop pause/resume (ADR 0051).
   Every step keeps its undo log.
3. **Page, release 1.** Local browser page on the M1: pick folder, preset, test-song suggestions with swap, test review
   (results, duplicates, cost estimate, OK), run progress with time estimate, listen list, player with spectrogram toggle,
   Modal storage, macOS notifications, monthly cap (ADR 0044, 0045, 0049, 0051).
4. **Settings and presets.** Rule editor with genre presets and tag choice; each folder stores the rule set it ran
   with; Update offer with preview (ADR 0048).
5. **Warp fixer, release 1.** Waveform + click, drag the 1, tempo nudge, drift markers; writes `.asd`, re-derives stems
   (ADR 0047).
6. **Analysis tags** (ADR 0054) and the optional break finder (ADR 0052).
7. **Catalogue the existing library**, read-only (ADR 0048).
8. **First real run** on a new, not-yet-split folder (ADR 0050).
9. **Release 2:** full Live-style warp editor; then drop the Live check from the test run.

Not touched by this work: the Motown warp run in progress on the M1.
