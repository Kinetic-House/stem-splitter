"""Each song's drums as a MIDI file next to its drum stem (Andy 20:10 UTC Dec 17, thread "Name rhythm types for drum
parts and tags": "1 and 2" = learn grooves from MIDI beats, and save the drums as MIDI as we go).

The kick / snare / hat hits Scan heard in each drum part, on General MIDI drum notes (kick 36, snare 38, closed hat
42) on channel 10, at the song's tempo. The file starts on the first whole bar with drums; a "Bar 1" marker sits on
the song's bar 1 (where Live's 1.1.1 is) and each drum part's start has a marker with its rhythm name.
"""
from __future__ import annotations

import math
import struct
from pathlib import Path

PPQ = 480
NOTE = {"kick": 36, "snare": 38, "hat": 42}
VEL = {"kick": 110, "snare": 105, "hat": 80}


def _vlq(n: int) -> bytes:
    n = max(0, int(n))
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(out))


def _meta(kind: int, data: bytes) -> bytes:
    return bytes([0xFF, kind]) + _vlq(len(data)) + data


def midi_bytes(hits: list, bpm: float, markers: list, name: str = "Drums") -> bytes:
    """hits: [(beat from the file's start, "kick"|"snare"|"hat")]; markers: [(beat, text)]. One track, format 0."""
    ev = [(0, 0, _meta(0x03, name.encode("utf-8")[:120])),
          (0, 0, _meta(0x51, struct.pack(">I", round(60_000_000 / max(20.0, float(bpm))))[1:])),
          (0, 0, _meta(0x58, bytes([4, 2, 24, 8])))]
    for b, text in markers:
        ev.append((round(b * PPQ), 1, _meta(0x06, str(text).encode("utf-8")[:120])))
    step = PPQ // 4
    for b, kind in hits:
        t, n = round(b * PPQ), NOTE[kind]
        ev.append((t, 3, bytes([0x99, n, VEL[kind]])))
        ev.append((t + step // 2, 2, bytes([0x89, n, 0])))
    ev.sort(key=lambda e: (e[0], e[1]))
    trk, last = b"", 0
    for t, _, data in ev:
        trk += _vlq(t - last) + data
        last = t
    trk += _vlq(0) + _meta(0x2F, b"")
    return b"MThd" + struct.pack(">IHHH", 6, 0, 1, PPQ) + b"MTrk" + struct.pack(">I", len(trk)) + trk


def song_midi(rel: str) -> tuple[bytes, int] | None:
    """(the song's drum MIDI, number of hits), or None when Scan heard no drums."""
    import engine as E
    import lanes as LN
    s = E.rel_to_path(rel)
    raw = LN._cached(rel, "drums", LN._drums)
    bm = E._beat_map(s)
    if not raw or not bm:
        return None
    to_b, _ = bm
    m = E.mark_of(s)
    bar1 = float(to_b(float(m.get("drop")))) if m.get("drop") is not None else 0.0
    rel_b = [(float(to_b(t)) - bar1, k) for x in raw for k in NOTE for t in (x.get("hits") or {}).get(k, [])]
    if not rel_b:
        return None
    first = 4 * math.floor(min(b for b, _ in rel_b) / 4 + 1e-6)  # the file starts on a whole bar
    names = {round(x["b0"], 3): x for x in LN.drum_lane(rel)["blocks"]}
    marks = [(-first, "Bar 1")] + [(b0 - bar1 - first, f"{x['name']} {x['letter']}") for b0, x in sorted(names.items())
                                   if b0 - bar1 - first >= 0]
    bpm = float(raw[0].get("bpm") or 120.0)
    return midi_bytes([(b - first, k) for b, k in rel_b if b - first >= 0], bpm, marks, s.stem), len(rel_b)


def write_for(rel: str, drm_stem: Path) -> Path | None:
    """Writes "<drum stem name>.mid" next to the drum stem; returns it, or None with no drums heard."""
    got = song_midi(rel)
    if not got:
        return None
    out = drm_stem.with_suffix(".mid")
    out.write_bytes(got[0])
    return out
