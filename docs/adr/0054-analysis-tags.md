# 0054. Analysis tags for sampling

Date: 2026-12-10

## Status

Accepted. Extends the Live browser tags of ADR 0050. Each one can be turned off in Settings.

## Decision

On by default:

| Tag | On | Values |
|---|---|---|
| Instrument | tonal stems | Piano, Guitar, Strings, Horns, Organ, Synth, Bass |
| Vocal type | vocal stems | Male, Female, Group, Rap (only these) |
| Tone | all stems | Dark, Warm, Bright |
| Fidelity | all stems | Lo-fi, Hi-fi |
| Width | all stems | Mono, Stereo |
| Swing | drum stems | Straight, Swung (swing % shown in the player) |
| Loopable | all stems | 1, 2, 4 and 8 bar stretches that loop without clicks (also shown in the player) |
| Era | song and stems | decade from the file's year tag, else looked up online; none if unknown |
| Feel | song and stems | Normal, Double-time, Half-time (ADR 0053) |

- Where the app is unsure about a stem's instruments or vocal type, it adds one shared **Other** tag, so Andy can
  search for all of those in Live's browser at once. Tags it is sure of are written plainly.
- Not included (Andy said no): energy/mood tags, clean intro/outro tags, a frequency-range tag, sung/language tags.
