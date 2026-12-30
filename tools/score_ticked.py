"""How right are Scan's parts on the songs ticked in a Lab checklist (Andy 05:08 UTC Dec 30 2026: "can you rescore against the
69 song we have now?"). Reads only: saved parts, saved warps, saved beat lists and the parts AI's saved guesses. It never
listens to a song and writes nothing (--json FILE writes the songs it used, for another score on the same set).

    score_ticked.py [--round "Set songs: sections"] [--old "Your parts, with singing"] [--json FILE] [-v]

Right bar: a part of his that Scan starts on the same bar line (within 0.3 bar). Bar + name: with the same name too. Parts
with the same name that touch count as one on both sides. Parts past the end of the file are left out. A second copy of a
song is left out. A song renamed since the parts AI heard it is found by title and length.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[0] / "app"), str(HERE)]
from set_checklist import fold, song_name  # noqa: E402

TOL = 0.3
KEY = re.compile(r"\s+-\s+[A-G][#b]?m?$")


def join(parts: list) -> list:
    """[(bar, name)] with touching parts of one name as one."""
    out = []
    for p in sorted(parts, key=lambda p: p["b"]):
        if p.get("name") and not (out and out[-1][1] == p["name"]):
            out.append((p["b"] / 4 + 1, p["name"]))
    return out


def compare(his: list, scan: list) -> dict:
    """Counts for one song: his parts, right bar, right bar + name, and per name of his what Scan called it."""
    by = collections.defaultdict(collections.Counter)
    bar = both = 0
    for b, n in his:
        near = [y for c, y in sorted(scan, key=lambda q: abs(q[0] - b)) if abs(c - b) <= TOL]
        bar += bool(near)
        both += n in near
        by[n][n if n in near else near[0] if near else "missed"] += 1
    return {"n": len(his), "scan": len(scan), "bar": bar, "both": both, "by": by}


def title(rel: str) -> str:
    return fold(KEY.sub("", song_name(rel)))


OLD = re.compile(r"^(?:[A-G][#b]?m?\s+-\s+\d+(?:\.\d+)?\s+-\s+|\d+(?:\.\d+)?_[A-G][#b]?m?\s+)")  # "Am - 120.00 - ", "118_A#m "
TAIL = re.compile(r"\s*[(\[](?:ful|full|drm|ton|vox|stereo mix|single version|original version)[)\]]", re.I)
SMALL = {"the", "a", "of", "and", "feat", "ft"}


def words(rel: str) -> tuple[set, set]:
    """(artist words, title words) of a file name, old names too: "Am - 120.00 - Artist - Song - C (ful).flac"."""
    n = OLD.sub("", KEY.sub("", TAIL.sub("", song_name(rel))))
    artist, _, song = n.partition(" - ")
    return set(fold(artist).split()) - SMALL, set(fold(KEY.sub("", song) or artist).split()) - SMALL


def same_song(rel: str, dur: float, saved: list):
    """The saved guess of a renamed song: as long to within 2.5 s, a word of the artist in common, and every title word of
    the shorter name in the longer one ("Because of You" was "All Because of You"). saved: [(rel, segments)]."""
    a, t = words(rel)
    hits = []
    for r, segs in saved:
        b, u = words(r)
        if segs and a & b and t & u and (t <= u or u <= t) and abs(segs[-1][1] - dur) < 2.5:
            hits.append((abs(segs[-1][1] - dur), r, segs))
    return min(hits, default=None, key=lambda h: h[0])


def one_copy(rels: list) -> tuple[list, list]:
    """(the songs with each title once, the copies left out). The first one stays."""
    seen, keep, out = set(), [], []
    for r in rels:
        (out if title(r) in seen else keep).append(r)
        seen.add(title(r))
    return keep, out


def show(name: str, rows: list):
    n, bar, both = (sum(r[k] for r in rows) for k in ("n", "bar", "both"))
    if n:
        print(f"{name}: {len(rows)} songs, {n} parts, right bar {bar} ({100 * bar / n:.0f}%), bar + name {both} ({100 * both / n:.0f}%), Scan drew {sum(r['scan'] for r in rows)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--round", default="Set songs: sections")
    ap.add_argument("--old", default="Your parts, with singing")
    ap.add_argument("--json", default="")
    ap.add_argument("--was", nargs="*", default=[], help='"Artist - Song=Old Artist - Old Song": a new name the words can\'t match')
    ap.add_argument("-v", action="store_true")
    a = ap.parse_args()
    import engine as E
    import nosing
    import songformer as SF
    import soundfile as sf
    import testruns
    from warpmap import WarpMap

    def saved_beats(song):  # never listen
        g = E._cached_beats(song)
        if g is None:
            raise LookupError("no saved beats")
        return g
    E.beats_for = saved_beats
    runs = testruns._read()["runs"]
    run = next(r for r in reversed(runs) if r["name"] == a.round)
    old = {r for x in runs if x["name"] == a.old for r in x["rels"]}
    ticked = [r for r in run["rels"] if r in set(run.get("seen") or [])]
    keep, copies = one_copy(ticked)
    was = {fold(x.split("=", 1)[0]): "x/" + x.split("=", 1)[1] + ".flac" for x in a.was}
    ai = []
    for f in SF.DIR.glob("*.json"):
        try:
            d = json.loads(f.read_text())
            ai.append((d["rel"], [(float(x), float(y), str(n)) for x, y, n in d["segments"]]))
        except (OSError, ValueError, KeyError, TypeError):
            pass
    rows, none, used = [], [], []
    for rel in keep:
        p = E.rel_to_path(rel)
        try:
            i = sf.info(str(p))
            dur, w = i.frames / i.samplerate, WarpMap.of(p)
        except Exception as e:  # noqa: BLE001
            none.append((rel, f"can't read: {e}"))
            continue
        parts = (E.mark_of(p) or {}).get("parts") or []
        used.append({"rel": rel, "parts": parts, "drop": (E.mark_of(p) or {}).get("drop"), "round26": rel in old})
        if w is None or not any(x.get("name") for x in parts):
            none.append((rel, "no saved warp" if w is None else "no parts of his"))
            continue
        end, segs, how = float(w.beat(dur)), None, "own"
        if nosing.load(rel) is None and SF.load(rel) is None:
            hit = same_song(was.get(title(rel), rel), dur, ai)
            if hit:
                segs, how = hit[2], f"was {song_name(hit[1])}, {hit[0]:.1f} s off"
            else:
                none.append((rel, "no saved guess"))
                continue
        elif nosing.load(rel) is not None:
            how = "no singing"
        g = SF.parts_for(p, rel, segs=segs) or []
        his, scan = (join([x for x in q if x["b"] < end - 0.01]) for q in (parts, g))
        rows.append({"rel": rel, "how": how, "old": rel in old, "his": his, "q": scan, **compare(his, scan)})
    print(len(ticked), "ticked,", len(copies), "copies left out,", len(rows), "scored,", len(none), "not scored")
    for r in copies:
        print("COPY", r)
    for r, why in none:
        print("NOT SCORED", r, "|", why)
    show("ALL", rows)
    show("The 40-song round", [r for r in rows if r["old"]])
    show("The others", [r for r in rows if not r["old"]])
    show("With singing", [r for r in rows if r["how"] != "no singing"])
    show("No singing", [r for r in rows if r["how"] == "no singing"])
    by = collections.defaultdict(collections.Counter)
    for r in rows:
        for n, c in r["by"].items():
            by[n].update(c)
    for n, c in sorted(by.items(), key=lambda x: -sum(x[1].values())):
        t = sum(c.values())
        print(f"{n}: {t}, right bar {t - c['missed']} ({100 * (t - c['missed']) / t:.0f}%), bar + name {c[n]} ({100 * c[n] / t:.0f}%)", dict(c))
    for r in rows:
        print(f"{song_name(r['rel'])} | {r['how']}{' | round 26' if r['old'] else ''} | his {r['n']} scan {r['scan']} bar {r['bar']} both {r['both']}")
        if a.v:
            for k, q in (("H", r["his"]), ("S", r["q"])):
                print("  ", k, " ".join(f"{b:g}{n[:3]}" for b, n in q))
    if a.json:
        Path(a.json).write_text(json.dumps(used, indent=1))


if __name__ == "__main__":
    main()
