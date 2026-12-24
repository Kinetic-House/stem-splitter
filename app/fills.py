"""Fills by where they start in the bar (ADR 0076, Andy 2026-12-12 21:26-22:17).

Only a fill INTO A NEW PART counts (Andy 23:45 UTC Dec 23): the busier last bar(s) before a part, from the 16th it
starts on to the part's 1 (into_parts). Q's "every fill" list (one_per_kind=False) still sees them all. A fill's type is the beat it starts on
(the 1, 2, 3 or 4) or "off" when it starts off the beat (an "and" or a 16th). A drum pickup into the Drop with more
than one hit is also a fill, however short. At most one fill of each type per song: the cleanest one (the fewest
other instruments playing under it) is kept. A clear fill is one more vote for where a 1 lands (the Drop).

Everything here reads the saved listening (STATE/hear), so it's cheap enough for the batch.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

import engine as E

# The ONE place the file names are spelled (item 3 is still open with Andy). kind -> stem tag in "(tag)".
FILL_NAMES = {"1": "fill1", "2": "fill2", "3": "fill3", "4": "fill4", "off": "fill16"}


def fill_tag(kind: str) -> str:
    return FILL_NAMES.get(str(kind), "fill")


def kind_of(start16: int) -> str:
    """The type from the 16th of the bar the fill starts on (0..15)."""
    j = int(start16) % 16
    return str(j // 4 + 1) if j % 4 == 0 else "off"


def drum16(drm: Path, downs) -> np.ndarray:
    """Drum level at each 16th of each bar (n bars x 16), from the saved listening (no decode)."""
    d = np.asarray(downs, float)
    if len(d) < 3:
        return np.zeros((0, 16))
    edges = np.concatenate([np.linspace(a, b, 17)[:-1] for a, b in zip(d[:-1], d[1:])] + [d[-1:]])
    lv = np.asarray(E._hear().levels(drm, edges), float)
    n = len(d) - 1
    return lv[: n * 16].reshape(n, 16)


def _clean(song: Path, t0: float, t1: float) -> float:
    """How much else plays under the fill (tonal + vocal against the drums, each against its own groove level).
    Lower is cleaner."""
    other = 0.0
    for tag in ("ton", "vox"):
        f = E.stem_path(song, tag)
        if f and "Silent stems" not in str(f.parent):
            other += float(E._hear().levels(f, [t0, t1])[0])
    f = E.stem_path(song, "drm")
    drm = float(E._hear().levels(f, [t0, t1])[0]) if f else 1.0
    return round(other / max(drm, 0.05), 4)


def into_parts(cands: list, part_starts, downs, reach: float = 0.5) -> list:
    """Only the fills that lead into a new part (Andy 23:45 UTC Dec 23): the busier last bar or two before a part,
    from the 16th it starts on to that part's 1. A fill that lands within `reach` of a bar of the part's start is
    moved to end exactly on it; any other fill is dropped. Of two fills into the same part the busier one stays."""
    d = np.asarray(downs, float)
    if not len(d) or not part_starts:
        return []
    bar = float(np.median(np.diff(d))) if len(d) > 1 else 2.0
    best = {}
    for p in sorted(float(x) for x in part_starts):
        one = float(d[int(np.argmin(abs(d - p)))])  # the part's 1
        for c in cands:
            if abs(float(c["t"][1]) - one) <= reach * bar and float(c["t"][0]) < one:
                c = dict(c, t=[c["t"][0], round(one, 3)])
                if one not in best or c["dev"] > best[one]["dev"]:
                    best[one] = c
    return sorted(best.values(), key=lambda c: c["t"][0])


def groove_repeats(fills: list, downs, run: int = 4) -> list:
    """Drops "fills" that come back at the same spot every 1, 2 or 4 bars, 4+ times in a row: that's the groove's own
    turnaround, not a fill (Genius of Love, Dec 21: 31 such "fills", one every two bars, so Q left them all unwarped)."""
    d = np.asarray(downs, float)
    if len(fills) < run or len(d) < 2:
        return fills
    bar = float(np.median(np.diff(d)))

    def at(f):
        t = float(f["t"][0])
        i = int(np.searchsorted(d, t, side="right")) - 1
        return (i, (t - d[i]) / bar if i >= 0 else 0.0)
    pos = [at(f) for f in fills]
    drop, i = set(), 0
    while i < len(fills):
        j = i
        while j + 1 < len(fills) and (pos[j + 1][0] - pos[j][0]) in (1, 2, 4) and abs(pos[j + 1][1] - pos[j][1]) < 0.3:
            j += 1
        if j - i + 1 >= run:
            drop.update(range(i, j + 1))
        i = j + 1
    return [f for k, f in enumerate(fills) if k not in drop]


def find(song: Path, beats, downs, drop_t, prm=None, part_starts=None, one_per_kind=True) -> list:
    """Every fill the drums play, one per type (the cleanest). Returns [{t: [start, landing 1], kind, dev, clean}]
    sorted by time. prm = the fill finder's numbers (tuning.current(song)["fill"])."""
    if prm is None:
        import tuning
        prm = tuning.current(song)["fill"]
    import stepset
    if not prm.get("on", 1) or drop_t is None or not stepset.on("fillsOn"):  # Settings › Fills On/Off
        return []
    if one_per_kind and not stepset.on("fillsOnePerKind"):
        one_per_kind = False
    drm = E.stem_path(song, "drm")
    if not drm or "Silent stems" in str(drm.parent):
        return []
    d = np.asarray(downs, float)
    R = drum16(drm, d)
    if len(R) < 6:
        return []
    ref = np.median(R[len(R) // 3:], axis=0) + 1e-9
    ratio = float(prm.get("ratio", 0.8))
    lo, hi = int(prm.get("shortest", 1)), int(prm.get("longest", 4))
    k_drop = int(np.argmin(abs(d - drop_t)))
    cands = []

    def at(k, strict=True):
        if k < 1 or k - 1 >= len(R) or k >= len(d):
            return None
        row = R[k - 1]
        for n in [x for x in (4, 2, 1) if lo <= x <= hi]:
            s = 16 - 4 * n
            if np.mean(row[s:]) < 0.5 * np.mean(ref[s:]):  # real drums play it, not a gap or bleed (Andy 04:45)
                continue
            dev = float(np.mean(np.maximum(row[s:] - ref[s:], 0)) / np.mean(ref[s:]))
            prev = R[k - 2] if k >= 2 else ref
            head = float(np.mean(np.abs(row[:s] - ref[:s])) / np.mean(ref[:s])) if s else float(np.mean(np.abs(prev - ref)) / np.mean(ref))
            nxt = float(np.mean(np.abs(R[k][s:] - ref[s:])) / np.mean(ref[s:])) if k < len(R) else 0.0
            if dev >= ratio and (not strict or (head < dev / 2 and nxt < dev / 2)):
                # where it really starts: the first 16th from a beat before the tail that is clearly busier
                j = s
                for jj in range(max(0, s - 3), 16):
                    if row[jj] >= (1 + ratio) * ref[jj]:
                        j = jj
                        break
                return dev, j
        return None
    for k in range(1, len(d) - 4):  # not in the last bars (outro)
        r = at(k, strict=(k != k_drop))  # before the Drop the bar's start may be an intro, not the groove
        if r:
            dev, j = r
            t0 = float(d[k - 1] + (d[k] - d[k - 1]) * j / 16)
            cands.append({"t": [round(t0, 3), round(float(d[k]), 3)], "kind": kind_of(j), "dev": round(dev, 3)})
    import stepset
    if part_starts and stepset.on("fillsNewPart"):  # Andy 23:45 UTC Dec 23 (pipeline grill): ONLY fills into a new part
        cands = into_parts(cands + [c for c in long_fills(R, ref, d, ratio, cands, most=2)], part_starts, d)
    if not one_per_kind:  # Andy 05:20 Dec 21: every fill the drums play (Q leaves them all unwarped)
        return groove_repeats(sorted(cands + long_fills(R, ref, d, ratio, cands), key=lambda c: c["t"][0]), d)
    for c in cands:
        try:
            c["clean"] = _clean(song, *c["t"])
        except Exception:  # noqa: BLE001
            c["clean"] = 9.0
    best = {}
    for c in cands:  # one of each type: the cleanest (item 5)
        if c["kind"] not in best or c["clean"] < best[c["kind"]]["clean"]:
            best[c["kind"]] = c
    return sorted(best.values(), key=lambda c: c["t"][0])


def merge(found: list, mine: list) -> list:
    """Andy 08:05 Dec 15: every fill he marks is kept, several of one type too. An app fill goes only when he removed
    it (a removed entry at its spot), one of his overlaps it, or (older saves, his fills without "many") he has a fill
    of the same type, which used to replace the app's."""
    mine = mine or []
    keep = [f for f in mine if not f.get("removed")]
    gone = [f for f in mine if f.get("removed")]
    legacy = {str(f["kind"]) for f in keep if not f.get("many")}
    over = lambda a, b: float(a["t"][0]) < float(b["t"][1]) - 1e-3 and float(b["t"][0]) < float(a["t"][1]) - 1e-3  # noqa: E731
    out = list(keep)
    for f in found or []:
        if str(f["kind"]) in legacy or any(abs(float(f["t"][0]) - float(g["t"][0])) <= 0.1 for g in gone) or any(over(f, g) for g in keep):
            continue
        out.append(f)
    return sorted(out, key=lambda f: float(f["t"][0]))


def tags_for(fills: list) -> list:
    """(tag, fill) in time order: the first fill of a type is "fill3", later ones "fill3 2", "fill3 3"."""
    seen, out = {}, []
    for f in sorted(fills or [], key=lambda f: float(f["t"][0])):
        k = str(f["kind"]); seen[k] = seen.get(k, 0) + 1
        out.append((fill_tag(k) + (f" {seen[k]}" if seen[k] > 1 else ""), f))
    return out


# ---------- pins on the full song's warp (items 7, 9) ----------
def _onset_near(song: Path, t: float, reach: float = 0.06):
    """The drum hit nearest t (from the 10 ms drum level): the frame where it rises most."""
    f = E.stem_path(song, "drm")
    if not f:
        return t
    e = np.asarray(E._hear().env(f), float)
    i0, i1 = max(1, int((t - reach) / 0.01)), min(len(e) - 1, int((t + reach) / 0.01) + 1)
    if i1 <= i0:
        return t
    rise = np.diff(e[i0 - 1:i1])
    k = int(np.argmax(rise))
    return float((i0 + k) * 0.01) if rise[k] > 0 else t


def pins(song: Path, fills: list) -> list:
    """Warp markers to add on the full song: each kept fill's first hit on the closest beat (or 16th for an
    off-beat fill). Returns [[beat, time]]."""
    g = E.read_asd(song)
    if not g or len(g.get("markers") or []) < 2:
        return []
    mk = g["markers"]
    from warpmap import WarpMap
    beat_at = WarpMap(mk).beat
    out = []
    for f in fills or []:
        hit = _onset_near(song, float(f["t"][0]))
        step = 4 if str(f.get("kind")) == "off" else 1  # 16ths for an off-beat fill, else the beat
        out.append([round(beat_at(hit) * step) / step, round(hit, 4)])
    return out


def add_pins(song: Path, new: list) -> int:
    """Put the pins on the full song's warp map (only that map; stems inherit it). Skips a pin that sits on an
    existing marker's beat or would cross a neighbour. Returns how many were added."""
    g = E.read_asd(song)
    if not g or not new:
        return 0
    mk = [[float(b), float(t)] for b, t in g["markers"]]
    n = 0
    for b, t in sorted(new):
        if any(abs(b - x[0]) < 0.12 or abs(t - x[1]) < 0.02 for x in mk):
            continue
        lo = max((x for x in mk if x[0] < b), default=None, key=lambda x: x[0])
        hi = min((x for x in mk if x[0] > b), default=None, key=lambda x: x[0])
        if (lo and t <= lo[1]) or (hi and t >= hi[1]):
            continue
        mk.append([b, t])
        mk.sort()
        n += 1
    if n:
        import shutil
        import time as _t
        asd = song.with_name(song.name + ".asd")
        bk = E._aps().undo_dir(song.parent) / "asd-history"
        bk.mkdir(exist_ok=True)
        shutil.copy2(asd, bk / f"{song.name}.{int(_t.time())}.asd")
        E._fp().write_one(song, mk, "ComplexPro", *E.ful_range(song, mk), clip=E.clip_settings(song.parent, song.stem, "ful"))
    return n


def long_fills(R, ref, d, ratio: float = 0.8, short=(), most: int = 8) -> list:
    """Fills of a whole bar or more (Andy 05:38 Dec 21, "long fills": The Song Is Over's 5-bar fill slipped past the
    1-4 beat finder). A run of 1..`most` bars, each busier than the groove by `ratio` (the same yardstick as a short
    fill) or clearly off its pattern, with the groove back in the bar after it. Runs a short fill already covers are
    left to it. R = drum energy per 16th per bar (drum16), ref = the groove bar, d = downbeats (s)."""
    import numpy as np
    R = np.asarray(R, float)
    ref = np.asarray(ref, float)
    m = float(np.mean(ref)) or 1e-9
    busy = [float(np.mean(np.maximum(r - ref, 0)) / m) for r in R]
    off = [float(np.mean(np.abs(r - ref)) / m) for r in R]
    usual = float(np.median(off)) if off else 0.0
    loud = [float(np.mean(r)) >= 0.5 * m for r in R]  # real drums play it (not a drumless intro or a break)
    wild = [loud[k] and (busy[k] >= ratio or off[k] >= max(2 * usual, ratio)) for k in range(len(R))]
    out, k = [], 0
    while k < len(R):
        if not wild[k] or (k > 0 and wild[k - 1]):
            k += 1
            continue
        j = k
        while j + 1 < len(R) and wild[j + 1]:
            j += 1
        back = j + 1 < len(R) and off[j + 1] <= max(1.5 * usual, ratio / 2)  # the groove comes back after it
        if back and 1 <= j - k + 1 <= most and k > 0 and j + 1 < len(d):
            t0, t1 = float(d[k]), float(d[j + 1])
            if not any(c["t"][0] >= t0 - 0.05 and c["t"][1] <= t1 + 0.05 for c in short):
                out.append({"t": [round(t0, 3), round(t1, 3)], "kind": "long", "bars": j - k + 1,
                            "dev": round(float(np.mean(busy[k:j + 1])), 3)})
        k = j + 1
    # Andy 05:45 Dec 21 (The Song Is Over, 1:32-1:44): in a song that builds up, the groove of its busy second half hides
    # a fill early on, so each bar is also measured against the 8 bars before it (how far they stray from the groove)
    n = len(R)
    k = 1
    while k < n:
        base = [off[i] for i in range(max(0, k - 8), k) if loud[i]]
        if len(base) < 4 or not loud[k]:
            k += 1
            continue
        u = float(np.median(base))
        thr = max(1.3 * u, u + 0.08)
        if off[k] < thr:
            k += 1
            continue
        j = k
        while j + 1 < n and loud[j + 1] and off[j + 1] >= thr:
            j += 1
        back = j + 1 < n and off[j + 1] <= max(1.25 * u, u + 0.08)
        if back and j - k + 1 <= most and j + 1 < len(d):
            t0, t1 = float(d[k]), float(d[j + 1])
            inside = [c for c in out if c["t"][0] >= t0 - 0.05 and c["t"][1] <= t1 + 0.05]  # a longer run wins
            out = [c for c in out if c not in inside]
            if not any(c["t"][0] < t1 - 0.05 and c["t"][1] > t0 + 0.05 for c in list(short) + out):
                out.append({"t": [round(t0, 3), round(t1, 3)], "kind": "long", "bars": j - k + 1,
                            "dev": round(float(np.mean(busy[k:j + 1])), 3)})
        k = j + 1
    return sorted(out, key=lambda c: c["t"][0])
