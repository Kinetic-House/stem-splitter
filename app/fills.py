"""Fills by where they start in the bar (ADR 0076, Andy 2026-12-12 21:26-22:17).

Every drum fill in the song is a candidate, not only the one before the Drop. A fill's type is the beat it starts on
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


# Andy 18:55: a fill lands at most this many bars before a part start (low, high), else it must stand out by
# this many times the fill threshold (tools/fills_board.py compares variants on the scoreboard).
# Dec 14: 2.0 -> 1.5 (frozen copy, 118 answered fills): 106 -> 107 right (Walk Away Renee back), nothing lost, no new extras.
PART_GATE = (-0.1, 1.1, 1.5)


def find(song: Path, beats, downs, drop_t, prm=None, pickup_t=None, part_starts=None) -> list:
    """Every fill the drums play, one per type (the cleanest). Returns [{t: [start, landing 1], kind, dev, clean,
    pickup}] sorted by time. prm = the fill finder's numbers (tuning.current(song)["fill"])."""
    if prm is None:
        import tuning
        prm = tuning.current(song)["fill"]
    if not prm.get("on", 1) or drop_t is None:
        return []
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
            cands.append({"t": [round(t0, 3), round(float(d[k]), 3)], "kind": kind_of(j), "dev": round(dev, 3), "pickup": False})
    # a drum pickup into the Drop with more than one hit is a fill too, however short (items 1-2)
    if pickup_t is not None and 0 < k_drop < len(R) + 1 and pickup_t < drop_t:
        row = R[k_drop - 1]
        a, b = float(d[k_drop - 1]), float(d[k_drop])
        j0 = int(np.clip(round((pickup_t - a) / max(b - a, 1e-6) * 16), 0, 15))
        hits = int(np.sum(row[j0:] >= 0.5 * np.max(ref)))
        if hits >= 2 and not any(abs(c["t"][1] - b) < 0.05 for c in cands):
            cands.append({"t": [round(float(pickup_t), 3), round(b, 3)], "kind": kind_of(j0), "dev": 0.0, "pickup": True})
    if part_starts:  # Andy 18:55: fills mainly in the 2 bars just before each new part; elsewhere only if it really stands out
        ps = np.asarray(sorted(part_starts), float)
        bar = float(np.median(np.diff(d))) if len(d) > 1 else 2.0
        lo_b, hi_b, big = PART_GATE
        cands = [c for c in cands if c.get("pickup") or c["dev"] >= big * ratio
                 or np.any((ps - float(c["t"][1]) >= lo_b * bar) & (ps - float(c["t"][1]) <= hi_b * bar))]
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


def lands_on(fills: list, t: float, tol: float) -> bool:
    """A clear fill lands on this 1 (one more vote for the Drop, item 6)."""
    return any(abs(float(f["t"][1]) - float(t)) <= tol and not f.get("pickup") for f in fills or [])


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


def pins(song: Path, fills: list, loops: dict) -> list:
    """Warp markers to add on the full song: each kept fill's first hit on the closest beat (or 16th for an
    off-beat fill), and the 1 at both ends of each tonA/tonB loop. Returns [[beat, time]]."""
    g = E.read_asd(song)
    if not g or len(g.get("markers") or []) < 2:
        return []
    mk = g["markers"]
    bs = np.array([x[0] for x in mk], float)
    ts = np.array([x[1] for x in mk], float)
    beat_at = lambda t: float(np.interp(t, ts, bs, left=bs[0] + (t - ts[0]) * (bs[1] - bs[0]) / (ts[1] - ts[0]),  # noqa: E731
                                        right=bs[-1] + (t - ts[-1]) * (bs[-1] - bs[-2]) / (ts[-1] - ts[-2])))
    time_at = lambda b: float(np.interp(b, bs, ts, left=ts[0] + (b - bs[0]) * (ts[1] - ts[0]) / (bs[1] - bs[0]),  # noqa: E731
                                        right=ts[-1] + (b - bs[-1]) * (ts[-1] - ts[-2]) / (bs[-1] - bs[-2])))
    out = []
    for f in fills or []:
        hit = _onset_near(song, float(f["t"][0]))
        step = 4 if str(f.get("kind")) == "off" else 1  # 16ths for an off-beat fill, else the beat
        out.append([round(beat_at(hit) * step) / step, round(hit, 4)])
    for v in (loops or {}).values():
        if not v:
            continue
        for b in (float(v[0]), float(v[1])):
            b = round(b / 4) * 4
            out.append([b, round(_onset_near(song, time_at(b), 0.04), 4)])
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
