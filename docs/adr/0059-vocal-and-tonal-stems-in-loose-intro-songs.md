# 0059 Vocal and tonal stems in loose-intro songs

Date: 2026-12-10. Decided by Andy after hearing Golden Lady's regrid.

In a song whose 1 sits where the drums enter (ADR 0058, a loose intro such as a free piano opening):

- **Drum stem:** the clip starts on 1.1.1, the first downbeat where the drums start.
- **Vocal and tonal stems:** the first warp marker sits at the stem's first sound above -20 dBFS, snapped to the
  nearest beat counted back from the drop at the first section's tempo. Bars keep their place, so that first sound
  can land on beat 2, 3 or 4 of bar 1 (an upbeat start). The clip starts there.
- The **second warp marker** is the drop: the first downbeat where the drums start in the full song. Later markers
  follow the full song's grid.

Andy never needs a song's stems to line up with each other when pulled in together, so each stem only needs its own
grid to be right. Songs whose intro already grooves keep ADR 0058's rule unchanged.

Browser preview (Andy, same day): Live's synced preview starts a clip's start marker on the next bar, so a clip
starting on an upbeat would land its first sound on the 1. Every clip therefore starts on 1.1.1: the file is padded
with silence back to the downbeat of the bar its first sound falls in, and the first sound sits on its own beat or
sub-beat inside bar 1. The beat-offset tag in the name (ADR 0061) still says where the sound begins.

Open: whether the snap is to quarter beats or 8ths, and what songs with no drums at all do.
