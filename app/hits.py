"""Hits: where a sound starts, for the grey triangles over the waveform, snapping, Q and Scan's Bar 1 guess.

Andy's rules (grill "Settle the rules for how Scan works", Dec 21; REPLACED by the pipeline grill, Dec 23 22:41 UTC):
- Drums: kick and snare are the hits. Hi-hats and light percussion (cymbals, shakers, sleigh bells) only fill the
  beats that no kick or snare lands on, so a hats-only intro still gets a hit on each beat.
- Neither (no drums playing): a Tonal hit, but only on a clear attack (a strum, a piano chord, a bass note that
  jumps out of what was ringing before), never the soft swells of a held pad.
- Songs with hardly any drums (few_drums; Andy Dec 28, Flawed Mangoes - Obsession): a ringing or distorted guitar has few
  clear attacks, so the riff's low notes (low_notes) and the note nearest each empty beat (tonal_rule) are hits too.
- What shows follows the stem he picked (one grey triangle): Full = the band's hits (the drum hits, Tonal's clear
  attacks where no drums play), Drums = the drum hits, Tonal = its clear attacks, Vocals = sung words.
  Snapping and Q always follow the band, never the singer.
Every list is found once per song and saved with the stems' hit caches (engine.stem_hits)."""
from __future__ import annotations

import bisect
import hashlib
import json
from pathlib import Path

import numpy as np

import engine as E

VERSION = 6
CLEAR_DB = 9.0     # a clear Tonal attack: this much louder just after the hit than just before it
CLEAR_DB_DRUMLESS = 4.0  # Andy 19:19 UTC Dec 27 ("im not seeing any hit markers, use the tonal track"): with no drums
# at all, strummed guitar and piano rarely jump 9 dB (33 hits in Visions' 4 min); at 4 dB about one every 1-2 beats
LOW_DB = 6.0  # a low note starts: this much louder in the low band (low_notes)
SOFT_SPAN = 8.0  # the drums are quiet at least this long (soft_hits)
CHORD_K = 1.25   # how clear a chord change must be (chord_attacks): 1.0 showed 1.5 hits a beat and caught few more of his markers
CLEAR_FLOOR = 30.0  # ... and no more than this far under the stem's loud level (not a quiet ghost note)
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
    """Kick and snare, plus hats and light percussion only on the beats that no kick or snare lands on (within `win`
    s): each such beat takes the other drum hit nearest it (Andy 22:41 Dec 23; God Only Knows, Dec 21, gets a mark on
    every beat from its sleigh bells). With no beats yet: the other hits where no kick or snare plays within a bar."""
    if not kinds:
        return []
    main = sorted(kinds.get("kick", []) + kinds.get("snare", []))
    oth = sorted(kinds.get("other", []))
    if not beats:
        keep = {t for t in oth if bisect.bisect_right(main, t + bar) - bisect.bisect_left(main, t - bar) == 0}
        return sorted(main + list(keep))
    keep = set()
    for b in beats:
        if bisect.bisect_right(main, b + win) - bisect.bisect_left(main, b - win):
            continue
        lo, hi = bisect.bisect_left(oth, b - win), bisect.bisect_right(oth, b + win)
        if hi > lo:
            keep.add(min(oth[lo:hi], key=lambda t: abs(t - b)))
    return sorted(main + list(keep))


def clear_attacks(song: Path, hits=None, rise: float = CLEAR_DB, floor: float = CLEAR_FLOOR) -> list:
    """The Tonal stem's hits that are clear attacks: the 30 ms after the hit at least `rise` dB louder than the 50 ms
    before it, and within `floor` dB of the stem's loud level (its 95th-percentile 10 ms window)."""
    f = E.stem_path(song, "ton")
    if not f or "Silent stems" in str(f.parent):
        return []
    hits = sorted(E.stem_hits(song, "ton") or []) if hits is None else sorted(hits)
    if not hits:
        return []
    import soundfile as sf
    x, sr = sf.read(str(f), dtype="float32", always_2d=True)
    x = x.mean(1)
    w = max(1, int(0.01 * sr))
    n = len(x) // w
    if n < 4:
        return []
    db = 10 * np.log10((x[:n * w].reshape(n, w) ** 2).mean(1) + 1e-12)
    loud = float(np.percentile(db, 95))
    out = []
    for t in hits:
        i = int(t * sr) // w
        before, after = db[max(0, i - 6):max(0, i - 1)], db[i:i + 3]
        if not len(after):
            continue
        a = float(after.max())
        b = float(np.median(before)) if len(before) else -120.0
        if a - b >= rise and a >= loud - floor:
            out.append(float(t))
    return out


def attack(x, sr: int, t: float, back: float = 0.045, on: float = 0.03) -> float:
    """Where the sound of the hit at t starts: the first ms that rises over a quarter of the way to the hit's peak."""
    a = max(0, int((t - back) * sr))
    w = max(1, sr // 1000)
    seg = np.abs(x[a:int((t + on) * sr)])
    n = len(seg) // w
    if n < 20:
        return t
    env = seg[:n * w].reshape(n, w).max(1)
    p = int(np.argmax(env))
    low = float(np.median(env[:10]))
    if env[p] < 2 * low + 1e-4:
        return t
    i = p
    while i > 0 and env[i - 1] > low + 0.25 * (env[p] - low):
        i -= 1
    return a / sr + i * w / sr


def drum_starts(song: Path) -> dict:
    """{hit: where its sound starts} for every hit of the Drums stem (s). The hit finder marks a hit up to 10 ms early."""
    f, hits = E.stem_path(song, "drm"), E.stem_hits(song, "drm")
    if not f or not hits:
        return {}

    def make():
        import soundfile as sf
        x, sr = sf.read(str(f), dtype="float32", always_2d=True)
        x = x.mean(1)
        return [[round(float(t), 4), round(attack(x, sr, float(t)), 4)] for t in hits]
    return dict(map(tuple, _cache(song, "drumstarts1", make)))


def for_warp(song: Path, sh: dict) -> tuple:
    """song_hits as the warp uses them, and every drum hit: each drum hit at the start of its sound, so a marker sits on what
    Andy sees in the waveform. "clear", which Scan's Bar 1 goes by, is left as it is."""
    raw = E.stem_hits(song, "drm")
    try:
        at = drum_starts(song)
    except Exception as e:  # noqa: BLE001
        E._log(f"{song.name}: drum starts skipped ({e})")
        at = {}
    move = lambda ts: sorted({at.get(round(float(t), 4), float(t)) for t in ts})  # noqa: E731
    return {**sh, "ful": move(sh["ful"]), "drm": move(sh["drm"])}, None if raw is None else move(raw)


def few_drums(drm: list, beats) -> bool:
    """No drums, or so few hits (under one in 4 beats) that the band is what keeps time."""
    return len(drm) < max(1, len(beats)) / 4


def low_notes(song: Path, rise: float = LOW_DB, hits=None) -> list:
    """The Tonal stem's low notes (engine.LOW_TONAL, 40-300 Hz: the bass of a guitar riff or piano part) that start
    clearly: judged in the low band alone, where the notes ringing above can't hide them. The 80 ms after the start is at
    least `rise` dB louder than the 60 ms before it, and within CLEAR_FLOOR of the low band's loud level."""
    f = E.stem_path(song, "ton")
    if not f or "Silent stems" in str(f.parent):
        return []
    hits = sorted(E.stem_hits(song, "ton", band=E.LOW_TONAL) or []) if hits is None else sorted(hits)
    if not hits:
        return []
    import soundfile as sf
    from math import gcd
    from scipy.signal import butter, resample_poly, sosfilt
    x, sr = sf.read(str(f), dtype="float32", always_2d=True)
    r = 2000
    g = gcd(r, sr)
    x = resample_poly(x.mean(1), r // g, sr // g)
    x = sosfilt(butter(4, E.LOW_TONAL[:2], "bandpass", fs=r, output="sos"), x)
    w = r // 100
    n = len(x) // w
    if n < 10:
        return []
    p = np.convolve((x[:n * w].reshape(n, w) ** 2).mean(1), np.ones(3) / 3, "same")  # 30 ms: over two waves of the lowest E
    db = 10 * np.log10(p + 1e-12)
    loud = float(np.percentile(db, 95))
    out = []
    for t in hits:
        i = int(t * 100)
        before, after = db[max(0, i - 7):max(0, i - 1)], db[i:i + 9]
        if not len(after):
            continue
        a, b = float(after.max()), float(np.median(before)) if len(before) else -120.0
        if a - b >= rise and a >= loud - CLEAR_FLOOR:
            out.append(float(t))
    return out


def join(main: list, more: list, apart: float = 0.05) -> list:
    """main plus the hits of `more` that aren't the same sound as one of main (within `apart` s)."""
    main = sorted(main)
    return sorted(main + [t for t in more if bisect.bisect_right(main, t + apart) == bisect.bisect_left(main, t - apart)])


def chord_attacks(f, lo: float, hi: float, k: float = CHORD_K) -> list:
    """Where the chords change in a stretch of the Tonal stem, also when they barely get louder (soft keys, pads): new energy
    at 150-2000 Hz plus a change of the notes heard, each against its own loud moments in the stretch. A hit is a peak over k
    and over 1.5k times what goes on around it (2 s), at least 0.25 s from the next."""
    import librosa
    from scipy.ndimage import median_filter
    from scipy.signal import find_peaks
    sr, hop = 22050, 128
    fps = sr / hop
    y, _ = librosa.load(str(f), sr=sr, mono=True, offset=lo, duration=hi - lo)
    if len(y) < sr or float(np.abs(y).max()) < 1e-4:
        return []
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=hop))
    fr = librosa.fft_frequencies(sr=sr, n_fft=2048)
    band = np.log1p(100 * S[(fr >= 150) & (fr <= 2000)])
    fl = np.r_[np.zeros(4), np.maximum(0, band[:, 4:] - band[:, :-4]).sum(0)]
    ch = librosa.feature.chroma_stft(S=S ** 2, sr=sr, hop_length=hop)
    ch = ch / (ch.sum(0, keepdims=True) + 1e-9)
    nv = np.r_[np.zeros(8), np.abs(ch[:, 8:] - ch[:, :-8]).sum(0)]
    sc = fl / (np.percentile(fl, 95) + 1e-9) + nv / (np.percentile(nv, 95) + 1e-9)
    near = median_filter(sc, size=int(2 * fps), mode="nearest")
    at, _ = find_peaks(sc, height=np.maximum(k, 1.5 * k * near), distance=int(0.25 * fps))
    return [round(float(lo + i / fps), 4) for i in at]


def soft_hits(song: Path, sh: dict, dur: float | None = None) -> list:
    """The soft Tonal hits of a song WITH drums, where its drums are quiet for 8 s or more: clear attacks at the gentler
    drumless level plus every chord change (Andy 00:27 UTC Jan 2 2027, Drift by Alina Baraz: about 50 chords before the
    drums, 5 hits shown). For his eye and for snapping a marker he drags; Scan's Bar 1, its warp and Q keep to song_hits.
    On 197 of his own markers in such stretches: 22% had a hit within 30 ms, 59% with these."""
    f = E.stem_path(song, "ton")
    if not f or "Silent stems" in str(Path(f).parent) or not sh.get("drm"):
        return []
    spans = [(a, z) for a, z in sh.get("drumless") or [] if z - a >= SOFT_SPAN]
    if not spans:
        return []

    def make():
        inside = lambda t: any(a <= t < z for a, z in spans)  # noqa: E731
        clear = [t for t in clear_attacks(song, rise=CLEAR_DB_DRUMLESS) if inside(t)]
        return join(clear, [t for a, z in spans for t in chord_attacks(f, a, z)])
    key = hashlib.sha1(json.dumps(spans).encode()).hexdigest()[:8]
    return _cache(song, f"soft1-{key}", make)


def tonal_rule(clear: list, raw: list, beats, win: float = 0.06, half: bool = False) -> list:
    """Tonal's clear attacks, plus the note nearest each beat that no clear attack lands on (within `win` s): on a
    ringing or distorted guitar hardly any note is clearly louder than the one before it (Andy 07:22 UTC Dec 28,
    Obsession: 70 of 1,121 notes kept, gaps of 17 s). The same rule hats follow for drums. half: the "and"s too."""
    clear, raw = sorted(clear), sorted(raw)
    at = [float(b) for b in (beats if beats is not None else [])]
    if half:
        at = sorted(at + [(a + z) / 2 for a, z in zip(at, at[1:])])
    keep = set()
    for b in at:
        if bisect.bisect_right(clear, b + win) > bisect.bisect_left(clear, b - win):
            continue
        near = raw[bisect.bisect_left(raw, b - win):bisect.bisect_right(raw, b + win)]
        if near:
            keep.add(min(near, key=lambda t: abs(t - b)))
    return sorted(set(clear) | keep)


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
    """{ful, drm, ton, vox}: the hits each stem shows. ful = drm's hits plus Tonal's clear attacks where the drums
    are quiet (snapping and Q use ful, or drm/ton when that stem is picked)."""
    if beats is None:
        beats, downs, _ = E.beats_for(song)
    beats = [float(x) for x in beats]
    downs = [float(x) for x in (downs if downs is not None else [])]

    import stepset
    hats, tonal = stepset.on("hitsHats"), stepset.on("hitsTonal")

    kinds = drum_kinds(song)
    if kinds and not hats:  # Settings › Hits › "Hats fill the gaps" Off: kick and snare only
        kinds = {**kinds, "other": []}
    drm = drum_rule(kinds, _bar_len(beats), beats)
    few = few_drums(drm, beats)

    def make():
        import soundfile as sf
        dur = sf.info(str(song)).duration
        ton_whole = clear_attacks(song, rise=CLEAR_DB_DRUMLESS if few else CLEAR_DB)
        clear = ton_whole
        if few:
            ton_whole = tonal_rule(join(ton_whole, low_notes(song)), E.stem_hits(song, "ton") or [], beats)
        quiet = drumless_spans(drm, dur) if drm else [(0.0, dur)]
        # Settings "No drums: Tonal attacks"
        in_quiet = lambda ts: [t for t in ts if any(a <= t < z for a, z in quiet)] if tonal else []  # noqa: E731
        try:
            vox = E.stem_hits(song, "vox") or []
        except Exception:  # noqa: BLE001
            vox = []
        return {"ful": sorted(drm + in_quiet(ton_whole)), "clear": sorted(drm + in_quiet(clear)), "drm": drm, "ton": ton_whole, "vox": vox,
                "drumless": [[round(a, 2), round(z, 2)] for a, z in quiet]}
    key = hashlib.sha1(json.dumps([round(beats[0], 3) if beats else 0, len(beats), len(downs)]).encode()).hexdigest()[:8]
    return _cache(song, f"songhits{3 if few else 2}-{key}" + ("" if hats and tonal else f"-{int(hats)}{int(tonal)}"), make)


def band_hits(song: Path, beats=None, downs=None) -> list:
    """The hits Scan's own guesses land on (Bar 1's snap): the drums and Tonal's clear attacks only. The softer notes that
    song_hits adds on songs with hardly any drums are for Andy's eye, snapping and Q: a 1 that landed on one moved up to
    43 ms off his (Visions, Dec 28)."""
    try:
        sh = song_hits(song, beats, downs)
        return sh.get("clear", sh["ful"])
    except Exception as e:  # noqa: BLE001
        E._log(f"{song.name}: hits skipped ({e})")
        return []
