"""What counts as a pickup, in one place (Dec 22 architecture review idea 4).

Andy's card 09:38 UTC Dec 21: music before Bar 1 of 2 bars or less is a pickup; longer is an Intro (or, warping by
hand, counted back on Scan's beats). Andy Dec 22: a "lead-in" and a pickup are the same thing; the app says pickup. Andy's card Dec 22: "2 bars" reaches half a beat further, so a 2-bar
pickup that starts on the "and" before the bar line is still a pickup.

Three places use it: Scan's Bar 1 guess (engine.scan_bar1: a Tonal pickup before the drums is skipped), the parts
guess (songformer.to_parts: no part before Bar 1) and warping by hand (app/ui/hand.js handPickupMarks, which gets
these numbers from the page, server.py injects PICKUP). The short pickup on the "and" just before Bar 1
(engine.find_pickup, the Pickup marker) is a different thing and keeps its own numbers.

    is_pickup(lead_beats, bar=4)   # True for 0 < lead <= 1 bar + half a beat (Andy Dec 26: longer = Intro)
    longest(bar=4)                 # that limit in beats
    lead_beats(first_t, bar1_t, beats, spb=None)   # how long the music before Bar 1 is, in ITS OWN beats

Andy Dec 22: "music before bar 1 could be slower or faster bpm than the rest of the song", so its length is counted
in the beats Scan heard there (the beat tracker follows its tempo), not at the song's tempo. Only when Scan heard
fewer than 2 beats there (free time, a single note) is it counted at the song's tempo. app/ui/hand.js pickupBeats is
the same count for the page (tests/test_pickup.py runs both on the same songs).
"""
from __future__ import annotations

import numpy as np

BARS = 1          # Andy 02:28 UTC Dec 26: "any music before bar 1 longer than 4 beats is treated as intro" (was 2 bars, card 09:38 Dec 21)
SLACK = 0.5       # beats: Andy's card Dec 22, a 2-bar pickup may start on the "and" before
LEAD_STEMS = ("drm", "ton", "vox")  # warping by hand: the hits of the first stem with MIN_HITS before Bar 1
MIN_HITS = 3      # 1-2 stray drum hits (Heartbreaker 7.62 s) don't beat a sung pickup


def bars() -> float:
    """Settings › Bar 1 guess › "Pickup up to" (default 1 bar, Andy Dec 26)."""
    try:
        import stepset
        return float(stepset.val("pickupBars", float(BARS)))
    except Exception:  # noqa: BLE001
        return float(BARS)


def longest(bar: float = 4) -> float:
    return bars() * float(bar) + SLACK


def is_pickup(lead_beats: float, bar: float = 4) -> bool:
    return 0 < float(lead_beats) <= longest(bar)


def for_page() -> dict:
    return {"bars": bars(), "slack": SLACK, "stems": list(LEAD_STEMS), "minHits": MIN_HITS}


def lead_beats(first_t: float, bar1_t: float, beats, spb: float | None = None) -> float:
    """Beats from the first note (first_t, s) to Bar 1 (bar1_t, s), counted on Scan's heard beats."""
    first_t, bar1_t = float(first_t), float(bar1_t)
    if bar1_t <= first_t:
        return 0.0
    bt = np.sort(np.asarray(beats if beats is not None else [], float))
    if spb is None:  # the song's own beat after Bar 1
        after = bt[bt >= bar1_t - 0.05][:17]
        d = np.diff(after) if len(after) > 2 else np.diff(bt)
        spb = float(np.median(d)) if len(d) else 0.5
    inside = bt[(bt > first_t + 0.02) & (bt < bar1_t - 0.02)]
    if len(inside) < 2 or len(bt) < 2:
        return (bar1_t - first_t) / float(spb)

    def at(t):  # beat number of time t on the heard beats, carried on at the end beats' spacing
        if t <= bt[0]:
            return (t - bt[0]) / (bt[1] - bt[0])
        if t >= bt[-1]:
            return len(bt) - 1 + (t - bt[-1]) / (bt[-1] - bt[-2])
        return float(np.interp(t, bt, np.arange(len(bt))))
    return float(at(bar1_t) - at(first_t))
