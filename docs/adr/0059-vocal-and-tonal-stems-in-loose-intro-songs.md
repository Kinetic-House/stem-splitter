# 0059 Vocal and tonal stems in loose-intro songs

Date: 2026-12-10. Decided by Andy after hearing Golden Lady's regrid.

In a song whose 1 sits where the drums enter (ADR 0058, a loose intro such as a free piano opening):

- **Drum stem:** the clip starts on 1.1.1, the first downbeat where the drums start.
- **Vocal and tonal stems:** the first warp marker sits at the stem's first sound above -40 dBFS (Andy changed it from -20 on 2026-12-10), snapped to the
  nearest beat counted back from the drop at the first section's tempo. Bars keep their place, so that first sound
  can land on beat 2, 3 or 4 of bar 1 (an upbeat start). The clip starts there.
- The **second warp marker** is the drop: the first downbeat where the drums start in the full song. Later markers
  follow the full song's grid.

Andy never needs a song's stems to line up with each other when pulled in together, so each stem only needs its own
grid to be right. Songs whose intro already grooves keep ADR 0058's rule unchanged.

Browser preview (Andy, same day): no silence is added. The clip starts on its first sound, so Live's synced
preview (which starts a clip on the next bar) plays that first sound on the 1; Andy accepted that. pad_to_bar() stays
in the proof tool, unused, in case this changes.

Open: whether the snap is to quarter beats or 8ths, and what songs with no drums at all do.

Bleed (Andy, 20:51): the first sound must hold above -40 dB for at least 250 ms, with at least 1 s of sound in the 3 s from there (an isolated burst is a separation artifact; a short pickup that leads into singing still counts), and be no more than 20 dB below the
full mix at that moment; quieter sound is treated as bleed from other instruments and skipped.
