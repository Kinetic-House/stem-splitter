# 0067 Track view: a close copy of Live's Clip View, with Drop, Intro and Fill markers

Status: accepted (Andy, 2026-12-11 01:39-02:02); awaiting his OK on the summary before building

## Decisions so far
- The app's track view looks as close as possible to Ableton Live's Clip View (grey waveform, bar ruler, yellow
  warp-marker flags, Live's fonts), so it feels like Live itself (01:39).
- 1.1.1 is the **Drop** (CONTEXT.md). The full song's clip starts there.
- The **Intro** is a labelled warp marker ("Intro" / "Pickup"), a real warp marker in the .asd, so Live shows it
  too (01:42).
- The drum stem's start is chosen per song: Intro or 1.1.1, default 1.1.1 (01:44). There is no "start on the Fill".
- **Fill**: Andy drags a Fill marker to where a fill starts; the app cuts from there to the next downbeat, or to a
  chosen number of beats after the mark, into its own `(fill)` file (01:43-01:44). Supersedes 23:26 "no perc" only
  in that fills are now marked by hand.
- The track view shows the full song only, no stem lanes (01:45).
- Order: trim -> grid -> split -> suggest Drop from the stems -> Andy confirms Drop/Intro/Fill -> the full song's
  warp is written and copied unchanged to all its stems; only each stem's clip start differs (01:47).
- Warp markers can be dragged in this view now, like in Live; every stem follows the edit (01:47). This brings part
  of the release-2 warp editor (ADR 0045) into release 1.
- Editing uses Live's gestures: double-click adds a warp marker, drag stretches between neighbours, Delete removes, Cmd-Z undoes (01:48).
- Playback is warped to a fixed tempo in the view, like Live with warp on, with the metronome (01:49). Needs a time-stretch engine in the page (e.g. a WASM stretcher); quality below Live's Complex Pro is accepted.
- Playback tempo: the song's own tempo at the Drop, in an editable tempo box like Live's transport (01:50).
- Functional, not creative (01:51): a warp marker Andy moves becomes a fixed anchor, and the app re-fits the rest of the song to it: beats are re-walked from his anchors (taking Beat This's beats and onsets near the new positions), and drift markers are recomputed between anchors. A marker moved a whole beat shifts the bar count after it consistently.
- Saved in each .asd too (01:57): loop brackets, gain, launch settings, warp mode (AbleKit's Clip holds loop, gain, transpose/detune, HiQ, Fade, colour and launch settings). Loop brace default: 8 bars from the Drop, bars 1-9 (01:59). Gain: a folder-level warning when a stem is far quieter than the same type's stems in the folder (not written into the file).
- Loop on/off, and the other clip settings, are app settings (Andy 20:00 CT: "whatever is set in the app"); loop default off with the brace ready.
- Launch settings: Live's defaults (Trigger, Global quantization, Legato off), except (fill) clips use Gate (Andy 20:01 CT).
- Live's ÷2 and ×2 buttons per song re-grid at half/double speed; the felt tempo in the name follows (02:01).
- Gain warning: a stem more than 12 dB under the median of its type in the folder is flagged in the view and on the listen list; clip gain is not changed (02:02).
- Warp mode menu per stem type (drm/ton/vox) in the view, defaults Beats / Complex Pro / Complex Pro, saved per song (02:02).
