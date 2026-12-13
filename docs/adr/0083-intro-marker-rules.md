# 0083 The Intro marker: where it goes, how it's found, and its own slot beside the Pickup

Date: 2026-12-13 · Decided by: Andy (06:13-06:19 UTC, grilling on cards in the thread "Solidify how the Intro finder works")

Code read at 37de723 (`app/engine.py` `_auto_intro`, `_intro_full_kit`, `_intro_bar1`, `_auto_pickup`, `pin_intro`,
`_pre_checks`; `tools/app_steps.py` `find_groove`; `app/index.html` `introBeat`, `labelMarker`, pads). Nothing in
the app was changed by this ADR; the build goes to the app thread. Replaces the Dec 12 05:15 Intro rule
("only a steady groove or chord progression without the full drum kit; a loose intro gets no Intro").

## Where things stood

- **One slot for two markers.** A song's mark holds `intro` = `"downbeat"` or `"pickup"` with one `intro_time` /
  `intro_beat`. So a song has an Intro OR a Pickup, never both; `_auto_pickup` skips any song that already has an
  Intro. Andy marked both on Sho' You Right (Pickup 0.73 s, Intro 2.54 s) and A Change Is Gonna Come.
- **The Intro finder rarely fires.** `_auto_intro` runs the Drop's groove finder (`find_groove`: 16 bars in a row
  that look like the song's main groove, sim 0.7) and puts an Intro on that bar's 1 only when it lands more than a
  bar before the Drop. Then `_intro_full_kit` throws it out if kick and snare play on half the intro bars. An intro
  rarely looks like the main groove, so most of Andy's marked Intros (Car Wash 0.13 s, Our Theme 0.33 s, Practice
  What You Preach 0.45 s, You Done Lost 1.04 s) get none.
- The finder rounds the Intro to a whole number of bars before the Drop.
- `_intro_bar1` ("band from bar 1 = Intro") is dead code: `band_bar1` is always False since the 06:00 Drop rule.
- The Intro is used as a pinned warp marker (`pin_intro`), as the first point when the grid is rebuilt from marks
  (`feel.fit_marks`), and as a clip-start choice ("On the Intro" for drums / vocal+tonal).

## Decision

1. **Where the Intro goes.** (06:13) Everything that plays before the Drop is the intro.
   - If the intro has any chord progression or rhythm (a beat, a riff, a drum pattern, handclaps), the Intro goes
     on its **first 1**.
   - If it has neither (a loose swell, free-time playing, talking with no beat), the Intro goes **where the sound
     starts**.
2. **Loose start, then a beat.** (06:15) When an intro starts loose and a beat or chords then kick in, the Intro goes
   on the first 1 where the beat/chords start. The loose part stays in the file before it, like a lead-in. The
   sound-start Intro is only for intros that are loose all the way to the Drop.
3. **Drum intros count.** (06:15) The drummer playing the full kit alone before the band is a rhythm intro and gets
   an Intro on its first 1. The full-kit veto (`_intro_full_kit`) goes. The Drop stays where the band lands
   (kick + bass + others, ADR Drop definition).
4. **At least 2 bars.** (06:17) Something before the Drop counts as an Intro only when it lasts 2 bars or more.
   One bar or less is a fill (or a Pickup when it only starts in the bar's last beats).
5. **Odd lengths keep the real first hit.** (06:18) The Intro sits on the intro's real first hit, on its beat, not
   rounded to a whole number of bars before the Drop. If the intro is, say, 4 and a half bars, the extra half bar is
   kept and the bar count restarts at the Drop (as in ADR 0078's moving 1). Grid rebuild from marks
   (`fit_marks`) must accept a non-whole-bar gap between Intro and Drop in that case instead of stretching the tempo.
6. **Intro and Pickup are separate.** (06:14) A song can have both. The Pickup leads into whichever comes first: the
   Intro's first 1, or the Drop when there's no Intro. `_auto_pickup` listens to the bar before the Intro (or the
   Drop) and no longer skips songs with an Intro.
7. **No "Intro?" question.** (06:19) The app places its best Intro on the waveform and the pad; Andy drags it when
   it's wrong. Questions stay Drop, Section, tempo/feel and key. Intro answers are still kept on Confirm and learned
   later (ADR 0082: one marker at a time after an offline test).
8. Band from the start (after any Pickup): no Intro. The Drop is on that groove's first 1 (Dec 12 06:00 rule).

## Build notes for the app thread

- **Data:** split the slot: `intro_time` / `intro_beat` / `intro_how` for the Intro, and new `pickup_time` /
  `pickup_beat` / `pickup_how` for the Pickup. Migrate old marks: `intro == "pickup"` -> pickup fields. Keep reading
  the old shape. `record_answer` keeps both (ADR 0082 item 4 already has `pickup`). UI: `introBeat()`, `labelMarker`,
  `markLabel`, the pads (Intro W? / Pickup), the marker menu and `removeMarker` handle two markers. Both are pinned
  warp markers; two pins must not cross (Pickup before Intro before Drop).
- **Finder (replaces `_auto_intro` + `_intro_full_kit`, delete `_intro_bar1`):**
  1. Intro span = first sound (any stem over its start level, ADR Preset 1 levels) to the Drop. Under 2 bars of
     sound before the Drop -> no Intro.
  2. Find the first point in that span where something keeps time: a steady beat in the drum stem (Beat This beats
     with steady gaps + drum onsets on them) OR a repeating pattern / chord change in the tonal stem (the hear
     cache's chords and bar patterns repeating every 1-4 bars). That point's nearest beat = the Intro, snapped to
     the real hit (no rounding to whole bars before the Drop).
  3. If nothing in the span keeps time, the Intro = the first sound.
  4. If the time-keeping start is less than 2 bars before the Drop, use rule 3 only when the loose part itself is 2+
     bars; otherwise no Intro.
- **Pickup:** run `_auto_pickup` against the Intro's 1 when there is one (bar before the Intro), else the Drop.
- **Grid:** `straight_before_drop` and `fit_marks` should respect a non-whole-bar Intro (rule 5).
- **Test before install:** the marked songs with an Intro (Car Wash, Our Theme, Practice What You Preach, You Done
  Lost Your Good Thing Now, Sho' You Right, A Change Is Gonna Come, Never Never Gonna Give Ya Up) and the Test
  Motown 20 E / Test New RnB 20 answers: report how many Intros land within a beat of Andy's, old vs new, and that
  no Drop moved.
