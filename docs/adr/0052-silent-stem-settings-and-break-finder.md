# 0052. Settings for what counts as silent, and an optional break finder

Date: 2026-12-10

## Status

Accepted. Amended by ADR 0055 (bleed is advisory, not a silence check).

## Decision

Silent stems go to `_Silent stems to check` and are never deleted. What counts as silent is set in Settings (per
preset), with three checks:

| Check | Default |
|---|---|
| Bars with real sound | silent if fewer than 2 bars rise above -20 dB (the same level as the silence trim) |
| Overall loudness | silent if the whole stem is below -40 LUFS |
| Bleed | silent if over 80% of what's there is leakage from other parts |

- How the checks combine is also a setting: any one (default), two of three, or all three.
- The defaults are fixed starting points, and Andy tunes them at each test review.

**Break finder** (a setting, off by default): when it's on, sections where one part plays alone in the original
(e.g. a drum break) are cut from the full song, bar-aligned and warped, and saved as their own files tagged `(brk)`.
