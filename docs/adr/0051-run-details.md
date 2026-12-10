# 0051. Run details: inputs, stems, queue, undo, uploads, sleep

Date: 2026-12-10

## Status

Accepted.

## Decision

- **No MIK key**: those songs are held back and listed as "needs MIK"; the rest of the folder runs.
- **Hand-saved warps**: a full song that already has an `.asd` Andy saved keeps it as-is (backed up first), and it is
  the grid its stems copy. The app warps only songs without one.
- **Stems**: every genre gets drums, vocals and tonal (bass, guitar, piano and the rest all in tonal), plus the full
  song.
- **Model**: the separation model can be swapped in Settings per preset. BS-RoFormer (the current one) is the default.
  Changing the model counts as a rule change, so it needs a new test run (ADR 0044).
- **Queue**: several folders can be queued. Each still needs its own test OK, and approved folders run back to back.
- **Undo**: one Undo button per folder restores it to how it was before the run (names, duplicate moves, `.asd`
  backups) and removes the stems the run made. There is no per-step undo.
- **Test review player**: a player in the page plays each test song with its stems (solo/mute), a click on the grid,
  and the bar markers. It is the same player the warp fixer uses (ADR 0047). A toggle switches between waveform and
  spectrogram.
- **Modal uploads**: how long uploads are kept is a setting: deleted once stems are verified (default), 30 days, or
  forever. The page shows how much Modal storage is in use.
- **Sleep and drive**: the M1 stays awake during a run (the screen may sleep). If the 4TB disconnects, the run pauses,
  sends a notification and resumes by itself when the drive is back.
- **Time estimate**: before a run, the page estimates how long the folder will take. During the run it shows progress
  and time remaining. The estimate uses the M1's specs, other software running, upload speed, Modal GPUs, Beat This,
  and the folder's file count and sizes, and it corrects itself from the run's measured speed.
