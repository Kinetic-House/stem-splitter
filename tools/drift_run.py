"""The drift run: scanned songs whose tempo wanders off the straight grid the page draws get warp markers.

Andy Dec 31 2026, after The Alchemist's snare left the grid at bar 21: "do this for all the songs that have been scanned
if you detect tempo change warp them".

  python tools/drift_run.py plan [--out PLAN.json] [--rel REL]     which songs drift, before and after on paper (reads only)
  python tools/drift_run.py truth SCORE.json[.gz]                  the same markers against Andy's own warps (reads only)
  python tools/drift_run.py write PLAN.json [--songs N] [--write]  dry unless --write
  python tools/library_run.py undo RUN_FOLDER [--rel REL] [--write]

A song is taken only when library_run says it isn't Andy's (his, checked, in a Check round, a saved warp: never) and it has
no markers yet. It gets "scan_warp" in its notebook, as a library run writes it: no .asd, never Set. Bar 1 and the tempo
stay as the page shows them. A song Scan never called sure keeps, or gets, the unsure mark.

Left alone and listed: a stretch at another tempo altogether (over FAR off and not simply half or double; when it only comes
in the second half, as The Alchemist's slow ending, the song is warped up to there), and a song the markers don't clearly help.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE.parent / "app"), str(HERE)) if p not in sys.path]
import scanwarp  # noqa: E402
from warpmap import WarpMap  # noqa: E402

OFF = 0.040     # s: a stretch this far off the grid is one Andy sees (the snare at bar 21 was 45 ms early)
STRETCH = 16    # beats: 4 bars
HEARD = 6       # beats with a hit under them, for a stretch to count
FAR = 1.25      # a stretch this much slower or faster is another tempo
HALF = 0.12     # this near half or double, the listener only counted every second or every half beat: the count holds
SHIFT = 0.010   # s: a steady song's drums this far behind or ahead of its grid by the same amount all song (ESC, Dec 31)
MOST = 0.5      # another tempo only after this much of the song (a slow ending): warped up to there
TAKE = {None, "done by a run", "hard: tempo jump or odd tempo", "hard: tempo moves"}
MOVES = "the tempo moves in this song"


# ---------- what the page draws ----------
def steady_tempo(beats) -> float | None:
    """hand.js steadyTempo: the exact tempo of a song played to one, else None."""
    b = np.sort(np.asarray(beats, float))
    n = len(b)
    if n < 48:
        return None
    g, c = float(np.median(np.diff(b))), 0.0
    if g <= 0:
        return None
    line = lambda k, t: tuple(float(x) for x in np.polyfit(k, t, 1))  # noqa: E731
    for _ in range(2):
        k = np.r_[0, np.cumsum(np.maximum(0, np.floor(np.diff(b) / g + 0.5)))]
        g, c = line(k, b)
        if g <= 0:
            return None
    o = b - (g * k + c)
    on = np.abs(o - np.median(o)) < 0.05
    if on.sum() < 0.8 * n:
        return None
    g, c = line(k[on], b[on])
    e = b - (g * k + c)
    if g <= 0 or (np.abs(e) <= 0.030).sum() < 0.9 * n:
        return None
    part = np.floor(k / 16)
    if any((part == p).sum() >= 6 and abs(np.median(e[part == p])) > 0.030 for p in np.unique(part)):
        return None
    bpm = 60 / g
    w = float(np.floor(bpm + 0.5))
    return w if abs(bpm / w - 1) * (b[-1] - b[0]) < 0.03 else float(np.floor(bpm * 100 + 0.5) / 100)


def page_beat(beats) -> float:
    """song.js beatLen: seconds per beat of the straight grid."""
    st = steady_tempo(beats)
    if st:
        return 60 / st
    d = np.diff(np.sort(np.asarray(beats, float)))
    mid = float(np.sort(d)[len(d) // 2])
    return float(d[np.abs(d / mid - 1) <= 0.08].mean()) if mid > 0 else 0.0


def straight(beats, bar1: float) -> list:
    """song.js startWarp for a song with no markers."""
    b, spb = sorted(map(float, beats)), page_beat(beats)
    n = max(4, int(np.floor((b[-1] - bar1) / spb + 0.5)))
    return [[0.0, round(bar1, 4)], [float(n), round(bar1 + n * spb, 4)]]


# ---------- how far off ----------
def played(beats, hits, bar1: float, main: float, fills=()) -> list:
    """[[beat, seconds]]: Scan's beats from Bar 1 on that have a hit under them, on that hit, counted by the listener."""
    soft: set = set()
    got = scanwarp._count(sorted(map(float, beats)), sorted(map(float, hits)), bar1, main, [f for f in fills if f[1] > f[0]], soft)
    return [m for m in got if m[0] not in soft]


def offs(mk: list, on: list, main: float) -> dict:
    """The played beats against the grid mk: share within 10, 20 and 40 ms, and every 4 bars' middle offset (ms, + = late)."""
    if not on:
        return {"n": 0, "w10": 0.0, "w20": 0.0, "w40": 0.0, "worst": 0.0, "bad": []}
    k, t = np.array(on, float).T
    e = (WarpMap(mk).beat(t) - k) * main
    out = []
    for a in np.arange(0, k[-1] + 1, STRETCH):
        q = e[(k >= a) & (k < a + STRETCH)]
        if len(q) >= HEARD:
            out.append((int(a // 4) + 1, float(np.median(q))))
    bad = [[bar, round(x * 1000)] for bar, x in out if abs(x) > OFF]
    return {"n": len(k), "w10": round(float(np.mean(np.abs(e) <= 0.01)), 3), "w20": round(float(np.mean(np.abs(e) <= 0.02)), 3), "w40": round(float(np.mean(np.abs(e) <= 0.04)), 3),
            "worst": round(max((abs(x) for _, x in out), default=0) * 1000), "bad": bad}


def far(beats, bar1: float, main: float) -> tuple[str, float] | None:
    """The first stretch of 8 gaps at another tempo: (why this song can't be followed past it by one count, where it starts)."""
    b = np.array([t for t in sorted(map(float, beats)) if t >= bar1 - 0.05])
    d = np.diff(b)
    if len(d) < 8:
        return "too few beats", 0.0
    g = d / main
    for q in (0.5, 2):
        g = np.where(np.abs(d / main / q - 1) <= HALF, g / q, g)
    r = np.array([np.median(g[i:i + 8]) for i in range(len(g) - 7)])
    if max(r.max(), 1 / r.min()) <= FAR:
        return None
    i = int(np.argmax(np.maximum(r, 1 / r) > FAR))
    j = min(i + 8, len(r) - 1)  # the tempo it goes to, not the first step there
    t = float(b[i + 3])  # 5 of the 8 gaps are at it
    return f"another tempo: about {60 / main / r[j]:.0f} instead of {60 / main:.0f} BPM at {int(t // 60)}:{int(t % 60):02d}", t


def shift(beats, bar1: float, on: list, main: float, now: dict) -> dict | None:
    """A song at one steady tempo whose Bar 1 sits on a hit a little off the main groove: the straight grid moved onto the
    groove. Only counted and listed ("shift"); write() leaves it alone."""
    if not steady_tempo(beats) or not on:
        return None
    k, t = np.array(on, float).T
    by = float(np.median((WarpMap(straight(beats, bar1)).beat(t) - k) * main))
    if abs(by) < SHIFT:
        return None
    z = offs(straight(beats, bar1 + by), on, main)
    return {"what": "shift", "by": round(by * 1000, 1), "then": z} if z["w10"] >= now["w10"] + 0.2 and not z["bad"] else None


def judge(beats, hits: dict, bar1: float, dur: float, fills=(), loose: bool = False, drm_all=None) -> dict:
    """One song on paper: the straight grid, the markers, and whether to write them."""
    import sure as SU
    ful = hits.get("ful") or []
    bpm = SU.steady_tempo(sorted(beats), 0.08)
    out = {"bar1": round(float(bar1), 4), "bpm": round(bpm, 3), "trust": round(scanwarp.on_hits(beats, hits, bar1), 3), "markers": []}
    on = played(beats, ful, bar1, 60 / bpm, fills)
    line = straight(beats, bar1)
    out["now"] = offs(line, on, 60 / bpm)
    if out["now"]["n"] < 32:
        return {**out, "what": "too few hits"}
    if not out["now"]["bad"]:
        return {**out, **(shift(beats, bar1, on, 60 / bpm, out["now"]) or {"what": "on the grid"})}
    w = far(beats, bar1, 60 / bpm)
    if w:
        out["why"] = w[0]
        if w[1] - bar1 < MOST * (max(beats) - bar1):
            return {**out, "what": "left"}
        out["until"], beats = round(w[1], 2), [t for t in beats if t < w[1]]  # the straight grid goes on from there
        on = played(beats, ful, bar1, 60 / bpm, fills)
        out["now"] = offs(line, on, 60 / bpm)
        if not out["now"]["bad"]:
            return {**out, "what": "left"}
    mk = scanwarp.markers(beats, hits, bar1, dur, bpm, fills, loose, drm_all)
    if len(mk) < 3 or any(z[0] <= a[0] or z[1] <= a[1] for a, z in zip(mk, mk[1:])):
        return {**out, "what": "left", "why": "no clean markers"}
    out["then"] = offs(mk, on, 60 / bpm)
    a, z = out["now"], out["then"]
    if z["bad"] or z["w40"] < a["w40"] or z["w20"] < a["w20"]:
        return {**out, "what": "left", "why": "the markers don't clearly help"}
    return {**out, "what": "warp", "markers": mk}


# ---------- the library ----------
def hear(rel: str) -> dict:
    """What judge() needs of a song of the library, from what the app already heard."""
    import engine as E
    import fills as FL
    import hits as H
    import soundfile as sf
    song = E.rel_to_path(rel)
    b, d, _ = E._nb().grid(song)
    m, sh = E.mark_of(song), H.song_hits(song, b, d)
    one = (m.get("scan_warp") or {}).get("bar1")
    if one is None:
        one = E.scan_bar1(song, b, d, hits=sh.get("clear", sh["ful"]))
    if one is None:
        return {"bar1": None}
    fl = [f["t"] for f in FL.find(song, b, d, float(d[0]) if len(d) else None, one_per_kind=False)]
    keep = {k: [round(float(t), 4) for t in sh.get(k) or []] for k in ("ful", "drm", "ton", "vox")}
    return {"b": [float(x) for x in b], "hits": keep, "bar1": float(one), "dur": sf.info(str(song)).duration, "fills": [[float(x) for x in f] for f in fl],
            "loose": bool(E.loose_song(song, b)), "drm_all": [float(t) for t in E.stem_hits(song, "drm") or []]}


def look(got: dict) -> dict:
    """judge() on what hear() returned."""
    if got["bar1"] is None:
        return {"what": "left", "why": "no Bar 1 found"}
    b = got["b"]
    return {**judge(b, got["hits"], got["bar1"], got["dur"], got["fills"], got["loose"], got["drm_all"]), "beats": [len(b), round(b[0], 4), round(b[-1], 4)]}


def plan(rels, hands, say=print, heard: Path | None = None) -> dict:
    """heard: a file (a line per song) that keeps what hear() found, so a stopped plan goes on where it was and a changed
    rule is judged again without hearing."""
    import engine as E
    rows, left, had = [], {}, {}
    if heard and heard.exists():
        had = {(x["rel"], x["at"]): x["got"] for x in map(json.loads, heard.read_text().splitlines())}
    for i, rel in enumerate(rels):
        w = hands.why_not(rel)
        m = E.mark_of(E.rel_to_path(rel)) if w in TAKE else {}
        if w in TAKE and (m.get("scan_warp") or {}).get("markers"):
            w = "has Scan's markers"
        if w not in TAKE:
            left[w] = left.get(w, 0) + 1
            continue
        sv = m.get("scan_sure") or {}
        kind = (w or "new").replace("hard: ", "") if w != "done by a run" else "sure, no markers" if m.get("scan_warp") else "unsure"
        try:
            at = E._nb().position(E.rel_to_path(rel))
            got = had.get((rel, at))
            if got is None:
                got = hear(rel)
                if heard:
                    with heard.open("a") as f:
                        f.write(json.dumps({"rel": rel, "at": at, "got": got}) + "\n")
            rows.append({"rel": rel, "kind": kind, "at": at, "was_why": sv.get("why"), **look(got)})
        except Exception as e:  # noqa: BLE001  one bad song never ends the run
            rows.append({"rel": rel, "kind": kind, "what": "error", "why": f"{type(e).__name__}: {e}"[:200]})
        if i % 200 == 199:
            say(f"{i + 1} looked at, {len(rows)} judged")
    return {"rows": rows, "left out": left}


def fields_for(row: dict, m: dict) -> dict:
    """What goes into the song's notebook."""
    import engine as E
    import library_run as LR
    sv = dict(m.get("scan_sure") or {"sure": False, "why": MOVES, "run": LR.RUN_V})
    if sv.get("why", "").endswith("so no warp markers"):
        sv["why"] = "many beats have no hit under them, so check the warp markers"
    out = {"scan_sure": sv, "scan_warp": {k: row[k] for k in ("bar1", "bpm", "trust", "markers", "beats")}}
    if m.get("drop") is None or abs(float(m["drop"]) - row["bar1"]) > 0.005:
        out.update(drop=row["bar1"], drop_how=E.BAR1_GUESS_HOW, confirmed=False)
    return out


def keep(row: dict, hands, folder: Path) -> str | None:
    """Save one song. Returns why it was left alone instead, or None."""
    import engine as E
    import library_run as LR
    song, nb = E.rel_to_path(row["rel"]), E._nb()
    nb._STAMP["t"] = 0.0  # look now, not a second later, whether the app has written
    w, m = hands.why_not(row["rel"]), E.mark_of(song)
    if w not in TAKE:
        return w
    if (m.get("scan_warp") or {}).get("markers"):
        return "has Scan's markers"
    g = nb.grid(song)
    if nb.position(song) != row["at"] or [len(g[0]), round(float(g[0][0]), 4), round(float(g[0][-1]), 4)] != row["beats"]:
        return "changed since the plan"
    sid = nb.id_of(song)
    f = nb._doc_file(sid)
    (folder / "before").mkdir(parents=True, exist_ok=True)
    shutil.copy2(f, folder / "before" / f.name)
    nb.update(song, by="app", why="library run", **fields_for(row, m))
    LR.line(folder, {"rel": row["rel"], "sid": sid, "at": row["at"], "end": nb.position(song), "what": row["kind"], "markers": len(row["markers"]),
                     "now": row["now"], "then": row["then"]})
    return None


def write(rows: list, hands, folder: Path, songs: int | None, do: bool, say=print) -> dict:
    import engine as E
    import library_run as LR
    rows = [r for r in rows if r["what"] == "warp"]
    if not do:
        say(f"would warp {len(rows[:songs])} songs")
        return {}
    was, left, errs, done = LR.prints(E._nb()), {}, [], 0
    for r in rows:
        if songs is not None and done >= songs or (folder / "STOP").exists():
            break
        try:
            w = keep(r, hands, folder)
        except Exception as e:  # noqa: BLE001
            errs.append([r["rel"], f"{type(e).__name__}: {e}"[:200]])
            if len(errs) >= 5:
                break
            continue
        if w:
            left[w] = left.get(w, 0) + 1
        else:
            done += 1
    mine, now = {x["sid"] for x in LR.lines(folder)}, LR.prints(E._nb())
    rep = {"folder": str(folder), "warped": done, "left alone": left, "errors": errs,
           "other notebooks changed": sorted(k for k in set(was) | set(now) if was.get(k) != now.get(k) and k not in mine)}
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "report.json").write_text(json.dumps(rep, indent=1))
    return rep


# ---------- against his warps ----------
def truth(rows: list) -> list:
    """Songs he warped, as if nobody had: from his Bar 1, does the straight grid or do the markers land nearer his warp?"""
    import warp_score as WS
    out = []
    for r in rows:
        if r.get("his_drop") is None or len(r.get("beats") or []) < 48 or not r.get("band_hits"):
            continue
        j = judge(r["beats"], {"ful": r["band_hits"], "drm": r.get("drm_hits")}, float(r["his_drop"]), r["dur"], loose=WS.is_loose(r))
        a = WS.judge(r, straight(r["beats"], float(r["his_drop"])))
        z = WS.judge(r, j["markers"]) if j["markers"] else None
        if a:
            out.append({"rel": r["rel"], "what": j["what"], "why": j.get("why"), "trust": j["trust"], "straight": a, "markers": z})
    return out


def summary(rows: list) -> dict:
    t: dict = {}
    for r in rows:
        k = t.setdefault(r["kind"], {})
        w = r["what"] if r["what"] != "left" else "left: " + r["why"].split(":")[0]
        k[w] = k.get(w, 0) + 1
    return t


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", choices=("plan", "truth", "write"))
    ap.add_argument("file", nargs="?", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--rel")
    ap.add_argument("--songs", type=int)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.do == "truth":
        import warp_score as WS
        got = [x for x in truth(WS.load(a.file)["rows"])]
        for lo, hi in ((0, 0.5), (0.5, 0.7), (0.7, 0.9), (0.9, 1.01), (0, 1.01)):
            q = [x for x in got if x["markers"] and lo <= x["trust"] < hi]
            if q:
                n = lambda k: np.mean([x[k]["near"] for x in q])  # noqa: E731
                better = sum(x["markers"]["near"] > x["straight"]["near"] + 0.02 for x in q)
                worse = sum(x["markers"]["near"] < x["straight"]["near"] - 0.02 for x in q)
                print(f"trust {lo:.1f}-{min(hi, 1):.1f}: {len(q):>3} songs | within 30 ms of his: straight {n('straight'):.0%}, markers {n('markers'):.0%} | better {better}, worse {worse}")
        if a.out:
            a.out.write_text(json.dumps(got))
        return
    import engine as E
    import library_run as LR
    E._nb().flush = lambda *x, **k: None  # looking songs up must not rewrite the notebook index the open app is using
    hands = LR.Hands()
    if a.do == "plan":
        rels = [a.rel] if a.rel else [r for r, x in hands.tray.items() if x.get("st") == "done"]
        got = plan(rels, hands, say=lambda s: print(s, flush=True), heard=a.out and a.out.with_suffix(".heard.jsonl"))
        if a.out:
            a.out.write_text(json.dumps(got))
        print(json.dumps({"songs": summary(got["rows"]), "left out": got["left out"]}, indent=1))
        return
    folder = E.STATE / "undo" / "library-run" / (time.strftime("%Y%m%d-%H%M%S") + "-drift")
    print(json.dumps(write(json.loads(a.file.read_text())["rows"], hands, folder, a.songs, a.write), indent=1))


if __name__ == "__main__":
    main()
