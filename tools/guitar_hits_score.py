"""Do more Tonal hits help the songs with hardly any drums? (hits.song_hits; Andy Dec 28, Flawed Mangoes - Obsession.)

Never touches a song or notebook: it uses scan_score.py's rows and reads each Tonal stem (plain arithmetic, no listening
model; note starts not found before are kept in the app's hits cache, as opening the song would). For each way of picking hits, on Andy's checked songs:
  low     share of the clear low notes (8 dB up in the low band) with a hit within 50 ms
  reach   share of HIS beats with a hit within 30 ms (what he can snap a marker to)
  gap     longest stretch of the song with no hit (s)
  markers the warp Scan would set at his tempo and Bar 1, against his (warp_score.judge)
  bar1    Scan's Bar 1 within 50 ms of his

  python tools/guitar_hits_score.py SCORE.json[.gz] [--out OUT.json]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

import warp_score as W  # puts app/ on the path
import engine as E
import hits as H
import timing_board as TB
from warpmap import WarpMap

WAYS = {"today": None, "beats": (None, True), "low 4 dB": (4, False), "low 6 dB": (6, False), "low 4 + beats": (4, True),
        "low 6 + beats": (6, True), "low 8 + beats": (8, True)}


def ways_of(song: Path, beats: list, drm: list, dur: float) -> tuple[dict, list, list]:
    """{way: the band's hits}, the clear low notes, and the stretches with no drums."""
    raw, low_raw = E.stem_hits(song, "ton") or [], E.stem_hits(song, "ton", band=E.LOW_TONAL) or []
    strict = [] if not drm else H.clear_attacks(song, hits=raw)
    clear = H.clear_attacks(song, hits=raw, rise=H.CLEAR_DB_DRUMLESS)
    low = {n: H.low_notes(song, n, low_raw) for n in (4, 6, 8)}
    spans = H.drumless_spans(drm, dur) if drm else [(0.0, dur)]
    out = {}
    for name, way in WAYS.items():
        ton = (strict if drm else clear) if way is None else H.join(clear, low[way[0]] if way[0] else [])
        if way and way[1]:
            ton = H.tonal_rule(ton, raw, beats)
        out[name] = sorted(list(drm) + [t for t in ton if any(a <= t < z for a, z in spans)])
    return out, low[8], spans


def drums_of(row: dict) -> list:
    """The song's drum hits: scan_score's own rows keep them under hits, the trimmed ones as drm_hits. Neither = an old
    row, which can't tell a song with no drums from one never asked."""
    if "drm_hits" in row:
        return row["drm_hits"] or []
    return row["hits"]["drm"] or []


def share(at, hits, win) -> float | None:
    h = np.asarray(hits, float)
    return float(np.mean([len(h) > 0 and np.abs(h - t).min() <= win for t in at])) if len(at) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("score")
    ap.add_argument("--out")
    ap.add_argument("--song", action="append", default=[], help="only print one song's hits, by its path in the library")
    a = ap.parse_args()
    for rel in a.song:
        song = E.rel_to_path(rel)
        import soundfile as sf
        dur, (b, d, _) = sf.info(str(song)).duration, E.beats_for(song)
        drm = H.song_hits(song, b, d)["drm"]
        hits, low, spans = ways_of(song, [float(x) for x in b], drm, dur)
        print(f"{song.name}: {len(b)} beats, {len(drm)} drum hits, {len(low)} clear low notes")
        for name, h in hits.items():
            print(f"  {name:<14} hits {len(h):5d} | low {100 * (share(low, h, .05) or 0):3.0f}% | beats with a hit {100 * (share(b, h, .03) or 0):3.0f}% | gap {np.diff(np.r_[0, h, dur]).max():5.1f} s")
    if a.song:
        return
    got, skipped = [], []
    for r in map(TB.fenced, W.load(a.score)["rows"]):
        ht = TB.his_tempo(r)
        if r.get("his_drop") is None or not ht or W.judge(r, W.straight(r, r["his_drop"], ht)) is None:
            continue
        song, drm = E.rel_to_path(r["rel"]), drums_of(r)
        if not H.few_drums(drm, r["beats"]):
            continue  # nothing changes on songs with drums
        if not E.stem_path(song, "ton"):
            skipped.append(r["rel"])
            continue
        hits, low, spans = ways_of(song, r["beats"], drm, r["dur"])
        his = WarpMap(sorted((float(b), float(t)) for b, t in r["asd_markers"]))
        k = np.arange(0, np.floor(his.beat(r["dur"] - 1)) + 1)
        t = [x for x in his.time(k + np.round(his.beat(r["his_drop"]))) if any(s <= x < z for s, z in spans)]
        low = [x for x in low if any(s <= x < z for s, z in spans)]
        st = TB.tempo_of(r["beats"])
        x = {"rel": r["rel"], "nodrums": not drm, "tempo_ok": bool(st and abs(st / ht - 1) <= TB.TEMPO_TOL), "ways": {}}
        for name, h in hits.items():
            edge = np.r_[0, h, r["dur"]]
            b1 = E.scan_bar1(song, r["beats"], r["downs"], firsts=dict(r.get("firsts") or {}), hits=list(h) or None)
            x["ways"][name] = {"n": len(h), "reach": share(t, h, 0.03), "low": share(low, h, 0.05),
                               "gap": float(np.diff(edge).max()),
                               "markers": W.judge(r, W.warp({**r, "band_hits": list(h), "drm_hits": drm}, r["his_drop"], ht)),
                               "bar1": b1, "bar1_ok": b1 is not None and abs(b1 - r["his_drop"]) <= 0.05}
        got.append(x)
    print(f"{len(got)} songs, {len(skipped)} skipped (no Tonal stem)")
    for label, rows in (("no drums", [x for x in got if x["nodrums"]]), ("a few drum hits", [x for x in got if not x["nodrums"]])):
        print(f"\n{label}: {len(rows)} songs, {sum(x['tempo_ok'] for x in rows)} at his tempo")
        for name in WAYS:
            q = [x["ways"][name] for x in rows]
            if not q:
                continue
            f = [x["ways"][name]["markers"] for x in rows if x["tempo_ok"] and x["ways"][name]["markers"]]
            print(f"  {name:<13} hits {np.median([y['n'] for y in q]):5.0f} | low {100 * np.mean([y['low'] for y in q if y['low'] is not None] or [0]):3.0f}% | reach {100 * np.mean([y['reach'] for y in q if y['reach'] is not None] or [0]):3.0f}%"
                  f" | gap {np.median([y['gap'] for y in q]):5.1f} s | markers {sum(m['ok'] for m in f)}/{len(f)} near {100 * np.mean([m['near'] for m in f] or [0]):3.0f}%"
                  f" | bar1 {sum(y['bar1_ok'] for y in q)}/{len(q)}")
        for name in list(WAYS)[1:]:
            for what in ("bar1_ok", "markers"):
                ok = lambda y: y[what] if what == "bar1_ok" else bool(y[what] and y[what]["ok"])  # noqa: E731
                up = [x["rel"].rsplit("/", 1)[-1] for x in rows if ok(x["ways"][name]) and not ok(x["ways"]["today"])]
                dn = [x["rel"].rsplit("/", 1)[-1] for x in rows if not ok(x["ways"][name]) and ok(x["ways"]["today"])]
                if up or dn:
                    print(f"  {name}, {what}: gained {up} lost {dn}")
    if a.out:
        Path(a.out).write_text(json.dumps(got, indent=1))


if __name__ == "__main__":
    main()
