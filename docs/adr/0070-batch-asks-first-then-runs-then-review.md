# 0070 A batch asks its questions first, runs unattended, then each song can be adjusted

Date: 2026-12-11 · Decided by: Andy

## Decision

Pressing Start extracting on the prep tray opens a short set of questions, one at a time, before anything runs:

1. Where drum clips start: the Drop (1.1.1), the Intro, or the first drum hit's downbeat.
2. Where vocal and tonal clips start: the first downbeat of their first sound, the Drop, or the Intro.
3. A pickup just before the 1: start on the next 1, or on the pickup's bar. The audio stays in the file either way.
4. Felt tempo: auto per song, half, normal or double.
5. Drum fills into their own (fill) files: yes or no.
6. Loop brace from the Drop: 8, 4 or 16 bars, or none.

A summary screen lists the answers; tapping one goes back to it. The answers default to the folder's preset.

The whole batch then runs without stopping, using the suggested Drops. After it finishes, Andy opens any song in the track view and changes its Drop, Intro, full-song warp or stem starts. A change rewrites only that song.

This replaces ADR 0068's mid-run "Andy confirms Drops" stop. The clips are written with the suggested Drop and rewritten if Andy changes it.

## Unsure flags (Andy, 03:47)

After the batch, the app flags every song it was unsure about. The prep tray shows ⚑ and the reason, and an "Unsure" filter lists only those songs. Confirm & next jumps to the next flagged song. A flag clears when Andy confirms the song.

Flags are raised when:
- density is flat, so there is no clear Drop;
- the density finder and the beat finder's bar 1 disagree by more than a bar;
- the tempo at the Drop is more than 3% off the whole-song tempo, or sits near a ÷2/×2 fold;
- a stem is silent, or more than 12 dB under the folder;
- the song needed more than 1 drift marker per 8 bars.

## No backing vocal stems (Andy, 03:51)

The app makes no backing vocal (bgv) stems: stems are drm, vox and ton (plus fill). The bgv question, the Split option and the karaoke model are removed.

## Export asks tagging questions (Andy, 03:54)

Rename and tags are an Export batch step at the end, after review. It asks its own questions first, one at a time:
1. Write Live browser tags?
2. Which tags?
3. Vocal type on vox stems?
4. What to do when the app is unsure of a tag (one shared Other tag, or none)?
5. Write FLAC file tags too (keep Mixed In Key's, or replace them)?
6. Export or hold back songs still flagged as unsure?

Then the step renames the files with their .asd, and writes tags with Live closed. Tags go on after the rename, because Live keys them by file name. Export never touches the warp.
