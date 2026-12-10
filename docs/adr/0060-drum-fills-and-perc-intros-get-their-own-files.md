# 0060 Drum fills and percussion intros get their own files

Date: 2026-12-10. Decided by Andy.

The drum stem always starts on 1.1.1, the first downbeat of the kit (ADR 0059). What sounds before that is cut off
into its own file instead of being lost or left ahead of the 1:

- **(fill):** the drum stem starts on an upbeat, such as a fill leading into the first downbeat. The pickup becomes
  `... (fill)`.
- **(perc):** the drum stem opens with percussion and no kick drum (hats, shakers, congas). That intro becomes
  `... (perc)`, and the main `(drm)` stem starts on the first downbeat where the kick comes in.

Update (Andy, same day): the main `(drm)` stem starts at **the drop, where the bass comes in on the 1** (the full
track's low end jumps). Every drums-only bar before it is `(perc)`, kick or not; a busy bar leading into the drop, or
a lead-in under about a bar, is `(fill)`. A song can have several pieces, e.g. James Brown "Take Some Leave Some":
perc, then fill, then drm. Bar lines always come from the full track's grid.

Warp (Andy, same day): every (fill) and (perc) file gets the full song's warp map, cut to its piece and shifted by
the cut, in Beats mode with dense transients, so it plays on the same grid as the (drm) stem when dragged in. A
piece that starts on an upbeat gets its first marker at its first sound, snapped to the nearest 8th, keeping its
place in the bar (like ADR 0059), and its name carries the beat offset (ADR 0061), e.g. `... -1 (fill)`.

Browser preview (Andy, same day): Live's synced preview starts a clip's start marker on the next bar, so a clip
starting on an upbeat would land its first sound on the 1. Every clip therefore starts on 1.1.1: the file is padded
with silence back to the downbeat of the bar its first sound falls in, and the first sound sits on its own beat or
sub-beat inside bar 1. The beat-offset tag in the name (ADR 0061) still says where the sound begins.

How the first proof found them (tools/format_proof.py `drumsplit`): first drum sound above -20 dBFS; kick onsets from the
band below 120 Hz; main start = first downbeat at or after the first kick. Anything before it is a perc intro when it
has no kick and lasts at least about a bar, otherwise a fill.

Open (asked one at a time): naming and BPM/key in the name, minimum length, and how the split files are warped.
