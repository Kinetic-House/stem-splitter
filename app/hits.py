"""Hits: where a sound starts, for the grey triangles over the waveform, snapping, Q and Scan's Bar 1 guess.

Andy's rules (grill "Settle the rules for how Scan works", Dec 21 02:12-02:26 UTC):
- Drums: kick and snare are the hits. Hi-hats (and other cymbal / shaker hits) count only where no kick or snare
  plays within a bar, so a hats-only intro still has hits.
- No drums: the whole Tonal stem, but only the instrument that repeats in that stretch (a picked guitar figure, a
  piano riff): the Tonal stem is heard in pitch ranges and the range whose attacks come back bar after bar wins.
  Nothing repeats (a free-time intro) = no hits there.
- What shows follows the stem he picked (one grey triangle): Full = the band's hits (drums, the repeating Tonal
  instrument where no drums play), Drums = the drum hits, Tonal = the repeating instrument, Vocals = sung words.
  Snapping and Q always follow the band, never the singer.
Every list is found once per song and saved with the stems' hit caches (engine.stem_hits)."""
from __future__ import annotations

import bisect
import hashlib
import json
from pathlib import Path

import numpy as np

import engine as E

VERSION = 5
TONAL_RANGES = ((40, 150), (150, 400), (400, 1000), (1000, 2500), (2500, 6000))
REPEAT_MIN = 0.35   # how alike neighbouring bars' attack patterns must be for an instrument to count as repeating
WINDOW_BARS = 8     # the repeating instrument is picked per 8 bars, so it can change from verse to chorus
DRUMLESS = (2.0, 3)  # drums are quiet where fewer than 3 drum hits fall within 2 s either side (warpmap.fill_quiet)


def _cache(song: Path, what: str, make):
    f = E.stem_path(song, "drm") or E.stem_path(song, "ton") or song
    try:
        st = Path(f).stat()
        sig = f"{song}|{f}|{st.st_size}|{int(st.st_mtime)}"
    except OSError:
        sig = str(song)
    d = E._hear()._dir().parent / "hits"
    d.mkdir(parents=True, exist_ok=True)
    cf = d / (hashlib.sha1(f"{sig}|{what}|v{VERSION}".encode()).hexdigest()[:20] + ".json")
    try:
        return json.loads(cf.read_text())
    except Exception:  # noqa: BLE001
        pass
    out = make()
    E._write_bytes(cf, json.dumps(out).encode())
    return out


def _bar_len(beats) -> float:
    b = np.asarray(beats, float)
    return 4 * float(np.median(np.diff(b))) if len(b) > 2 else 2.0


def drum_kinds(song: Path) -> dict | None:
    """Every Drums-stem hit (spectral flux, its exact start) sorted into kick, snare or other (hats, cymbals,
    shakers) by the cheap sorter's sound bands. None when the song has no Drums stem."""
    def make():
        f = E.stem_path(song, "drm")
        if not f or "Silent stems" in str(f):
            return None
        allh = E.stem_hits(song, "drm") or []
        import soundfile as sf
        import drums as D
        dur = sf.info(str(f)).duration
        try:
            k = D._sorter(song, Path(f), 0.0, dur) or {}
        except Exception as e:  # noqa: BLE001
            E._log(f"{song.name}: drum sorter skipped ({e}); every drum hit counts")
            k = {}
        lab = sorted([(x, "kick") for x in k.get("kick", [])] + [(x, "snare") for x in k.get("snare", [])]
                     + [(x, "other") for x in k.get("hat", [])])
        ts = [x for x, _ in lab]
        out = {"kick": [], "snare": [], "other": []}
        for t in allh:  # each flux hit takes the kind of the sorter's nearest peak (its frames sit ~23 ms before flux's time, ~35 ms before the transient)
            i = bisect.bisect_left(ts, t)
            js = [j for j in (i - 1, i) if 0 <= j < len(ts) and abs(ts[j] - t) <= 0.05]
            kind = lab[min(js, key=lambda j: abs(ts[j] - t))][1] if js else "other"
            out[kind].append(t)
        if not k:  # no sorter: every hit is a main hit (the old way)
            out = {"kick": list(allh), "snare": [], "other": []}
        return out
    return _cache(song, "drumkinds", make)


def drum_rule(kinds: dict | None, bar: float, beats=None, win: float = 0.06) -> list:
    """Kick and snare, plus the other drum hits only where no kick or snare plays within a bar (Andy 02:26 Dec 21).
    With beats: a beat that no kick or snare lands on (within `win` s) also takes the other drum hit nearest it, so
    songs carried by sleigh bells, wood blocks or light percussion (God Only Knows, Dec 21) get a mark on every beat."""
    if not kinds:
        return []
    main = sorted(kinds.get("kick", []) + kinds.get("snare", []))
    oth = sorted(kinds.get("other", []))
    keep = {t for t in oth if bisect.bisect_right(main, t + bar) - bisect.bisect_left(main, t - bar) == 0}
    for b in beats or []:
        if bisect.bisect_right(main, b + win) - bisect.bisect_left(main, b - win):
            continue
        lo, hi = bisect.bisect_left(oth, b - win), bisect.bisect_right(oth, b + win)
        if hi > lo:
            keep.add(min(oth[lo:hi], key=lambda t: abs(t - b)))
    return sorted(main + list(keep))


def _pattern(hits, downs, a: float, z: float, slots: int = 16):
    """Each bar between a and z as the set of 16th slots its attacks land on."""
    bars = []
    for i in range(len(downs) - 1):
        b0, b1 = downs[i], downs[i + 1]
        if b1 <= a or b0 >= z:
            continue
        lo, hi = bisect.bisect_left(hits, b0 - 0.02), bisect.bisect_left(hits, b1 - 0.02)
        bars.append({min(slots - 1, int(round((h - b0) / (b1 - b0) * slots))) for h in hits[lo:hi]})
    return bars


def repeat_score(bars) -> float:
    """How alike neighbouring bars are (0-1): the mean overlap of their attack slots. Bars with under 2 attacks
    count as 0 (a held chord isn't something to warp to)."""
    if len(bars) < 2:
        return 0.0
    sc = []
    for p, q in zip(bars[:-1], bars[1:]):
        sc.append(len(p & q) / len(p | q) if len(p) >= 2 and len(q) >= 2 else 0.0)
    return float(np.mean(sc))


def _downs(beats, downs) -> list:
    d = [float(x) for x in downs]
    if len(d) < 3:  # no downbeats: every 4th beat
        d = [float(x) for x in list(beats)[::4]]
    return d


def tonal_repeating(song: Path, beats, downs, spans) -> list:
    """The Tonal stem's hits inside each span, from the pitch range whose attacks repeat bar after bar there
    (picked per 8 bars). A span where nothing repeats gets none."""
    if not E.stem_path(song, "ton") or not spans:
        return []
    ranges = {}
    for lo, hi in TONAL_RANGES:
        try:
            ranges[(lo, hi)] = sorted(E.stem_hits(song, "ton", band=(lo, hi, 6)) or [])
        except Exception as e:  # noqa: BLE001
            E._log(f"{song.name}: Tonal {lo}-{hi} Hz hits skipped ({e})")
    if not ranges:
        return []
    d = _downs(beats, downs)
    bar = _bar_len(beats)
    out = []
    for a, z in spans:
        w0 = a
        while w0 < z - 0.5 * bar:
            w1 = min(z, w0 + WINDOW_BARS * bar)
            best, best_sc = None, REPEAT_MIN
            for rg, h in ranges.items():
                sc = repeat_score(_pattern(h, d, w0, w1))
                if sc > best_sc:
                    best, best_sc = rg, sc
            if best:
                h = ranges[best]
                out += h[bisect.bisect_left(h, w0):bisect.bisect_left(h, w1)]
            w0 = w1
    return sorted(set(out))


def drumless_spans(drums: list, dur: float, reach: float = DRUMLESS[0], few: int = DRUMLESS[1]):
    """Stretches of the song where the drums are quiet: fewer than `few` drum hits within `reach` s either side."""
    H = sorted(drums)
    step = 0.25
    quiet = []
    t = 0.0
    while t < dur:
        n = bisect.bisect_right(H, t + reach) - bisect.bisect_left(H, t - reach)
        quiet.append(n < few)
        t += step
    spans, start = [], None
    for i, q in enumerate(quiet + [False]):
        if q and start is None:
            start = i * step
        elif not q and start is not None:
            spans.append((start, i * step))
            start = None
    return [(a, z) for a, z in spans if z - a >= 1.0]


def song_hits(song: Path, beats=None, downs=None) -> dict:
    """{ful, drm, ton, vox}: the hits each stem shows. ful = drm's hits plus the repeating Tonal instrument where
    the drums are quiet (snapping and Q use ful, or drm/ton when that stem is picked)."""
    if beats is None:
        beats, downs, _ = E.beats_for(song)
    beats = [float(x) for x in beats]
    downs = [float(x) for x in (downs if downs is not None else [])]

    def make():
        import soundfile as sf
        dur = sf.info(str(song)).duration
        bar = _bar_len(beats)
        drm = drum_rule(drum_kinds(song), bar, beats)
        ton_whole = tonal_repeating(song, beats, downs, [(0.0, dur)])
        quiet = drumless_spans(drm, dur) if drm else [(0.0, dur)]
        ton_quiet = [t for t in ton_whole if any(a <= t < z for a, z in quiet)]
        try:
            vox = E.stem_hits(song, "vox") or []
        except Exception:  # noqa: BLE001
            vox = []
        return {"ful": sorted(drm + ton_quiet), "drm": drm, "ton": ton_whole, "vox": vox,
                "drumless": [[round(a, 2), round(z, 2)] for a, z in quiet]}
    key = hashlib.sha1(json.dumps([round(beats[0], 3) if beats else 0, len(beats), len(downs)]).encode()).hexdigest()[:8]
    return _cache(song, f"songhits-{key}", make)


def band_hits(song: Path, beats=None, downs=None) -> list:
    """The hits snapping, Q and Scan's Bar 1 guess use: the band's (Full's) hits."""
    try:
        return song_hits(song, beats, downs)["ful"]
    except Exception as e:  # noqa: BLE001
        E._log(f"{song.name}: hits skipped ({e})")
        return []
