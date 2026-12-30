"""Put a checklist of every set song in the Lab, with what to look for in each (Andy 01:56 UTC Dec 30 2026: "can you make
these into a checklist in the lab with what to look for in a column?").

It reads the songs' own parts as they are now, holds them against Andy's part rules (parttypes.RULES) and makes one review
round (testruns.review_run) through the running app. No song is written. Songs in the Trash, Removed songs or a set-aside
folder are left out.

    set_checklist.py [--round "Your parts, with singing"] [--confirmed "Artist - Song" …] [--note "Artist - Song=text" …]
                     [--grid "Artist - Song=text" …] [--make] [--url http://localhost:8770]

--round: a finished round whose songs start ticked. --confirmed: more songs that start ticked. --grid: where a song's beat grid seems to slip,
first in its text. Without --make it only prints
the list. Order: something looks off, Scan's guesses, his own older ones, then the ticked ones.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
BAR = 4.0
OUT = re.compile(r"(^|/)(\.Trash|\.Trashes|Removed songs)(/|$)|\(set aside\)", re.I)
TOUCH = ("Verse", "Chorus", "Pre", "Post", "Bridge", "Outro", "Intro")


def bar(b: float) -> str:
    """A beat from Bar 1 as the ruler writes it (12.5 = halfway into bar 12)."""
    return f"{round(b / BAR + 1, 2):g}"


def look(parts: list, end: float | None) -> tuple[list, list]:
    """What looks off against the rules (clear), and what to listen for (soft). parts: [{b, name}], end: the song's last beat."""
    ps = sorted(parts, key=lambda p: p["b"])
    past = [p for p in ps if end is not None and p["b"] >= end - 0.01]
    ps = [p for p in ps if p not in past]
    if ps and not ps[-1].get("name"):  # a last part with no name is only where the last part ends
        ps = ps[:-1]
    clear, soft = [], []
    if past:
        clear.append(f"{len(past)} old part{'s' if len(past) > 1 else ''} past the end of the song: right-click the last part to remove {'them' if len(past) > 1 else 'it'}")
    for i, p in enumerate(ps):
        n = p.get("name")
        nx = ps[i + 1]["b"] if i + 1 < len(ps) else end
        long = None if nx is None else (nx - p["b"]) / BAR
        if not n:
            clear.append(f"The part at {bar(p['b'])} has no name")
        elif long is not None and long < 0.13:
            clear.append(f"{n} and {ps[i + 1].get('name') or 'the next part'} both sit on bar {bar(p['b'])}" if i + 1 < len(ps) else f"{n} at {bar(p['b'])} has no length")
        elif n == "Post" and long is not None and long < 3.99:
            clear.append(f"Post at {bar(p['b'])} is only {round(long, 2):g} bar{'' if long == 1 else 's'} (a Post is 4 or more)")
    runs = []
    for p in ps:
        if runs and runs[-1][0].get("name") == p.get("name"):
            runs[-1].append(p)
        else:
            runs.append([p])
    bridges = [r for r in runs if r[0].get("name") == "Bridge"]
    if len(bridges) > 1:
        clear.append(f"Bridge comes back at {' and '.join(bar(r[0]['b']) for r in bridges[1:])} (a Bridge is heard once)")
    for r in runs:
        if len(r) > 1 and r[0].get("name") in TOUCH:
            soft.append(f"{r[0]['name']} {', '.join(bar(p['b']) for p in r)} touch: one part, unless the band clearly comes in or drops out")
    if len(soft) > 1:  # the rule once, not on every run
        rule = ": one part, unless the band clearly comes in or drops out"
        soft = [s.replace(rule, "") for s in soft[:-1]] + [soft[-1]]
    return clear, soft


def said(clear: list, soft: list, whose: str) -> str:
    head = {"scan": "Scan’s guess", "both": "Yours and Scan’s", "you": ""}[whose]
    body = ". ".join(clear + soft) or ("nothing stands out" if head else "Nothing stands out")
    return f"{head}: {body}" if head else body


def end_beat(path: Path) -> float | None:
    import soundfile as sf
    from warpmap import WarpMap
    try:
        w = WarpMap.of(path)
        i = sf.info(str(path))
        return float(w.beat(i.frames / i.samplerate)) if w else None
    except Exception:  # noqa: BLE001
        return None


def song_name(rel: str) -> str:
    n = re.sub(r"\s*(\[[^\]]*\])?\s*(\((ful|full)\))?\.\w+$", "", rel.rsplit("/", 1)[-1])
    return re.sub(r"\s*\[[^\]]*\]$", "", n)


def fold(s: str) -> str:
    return re.sub(r"[^\w]+", " ", s.replace("’", "'").lower()).strip()


def build(songs: list, ticked: set, notes: dict, grids: dict | None = None) -> list:
    """songs: [(rel, mark, end beat)] -> [(rel, text, ticked)] in the checklist's order. A song in grids (where its beat grid
    seems to slip) is never ticked beforehand."""
    out = []
    for rel, m, end in songs:
        nm, ps = fold(song_name(rel)), m.get("parts") or []
        named = [p for p in ps if p.get("name")]
        mine = sum(p.get("by") == "andy" for p in named)
        clear, soft = look(ps, end) if ps else (["No sections yet"], [])
        clear += [notes[nm]] if nm in notes else []
        done = rel in ticked or nm in ticked
        whose = "you" if done or not ps or mine == len(named) else "both" if mine else "scan"
        if done:
            text, rank = "You checked it already", 3
        else:
            text, rank = said(clear, soft, whose), 0 if clear else 1 if whose == "scan" else 2
        if done and not (m.get("confirmed") or m.get("locked")):
            text += ". Not marked Set in the app"
        if grids and nm in grids:
            text = f"Grid: {grids[nm]}. " + ("You checked its sections already" if done else text)
            rank, done = 0, False
        out.append((rank, fold(song_name(rel).removeprefix("The ")), rel, text, done))
    return [(rel, text, done) for _, _, rel, text, done in sorted(out)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", default="Set songs: sections")
    ap.add_argument("--round", default="")
    ap.add_argument("--confirmed", nargs="*", default=[])
    ap.add_argument("--note", nargs="*", default=[])
    ap.add_argument("--grid", nargs="*", default=[])
    ap.add_argument("--url", default="http://localhost:8770")
    ap.add_argument("--make", action="store_true")
    a = ap.parse_args()
    import engine as E
    import testruns
    again = next((r["rels"] for r in testruns._read()["runs"] if a.round and r["name"] == a.round), [])
    if a.round and not again:
        sys.exit(f"no round named {a.round}")
    songs = []
    for x in E.tray():
        rel = x.get("rel") or ""
        if not rel or OUT.search(rel) or "/Stems/" in rel or not testruns._here(rel):
            continue
        p = E.rel_to_path(rel)
        m = E.mark_of(p) or {}
        if m.get("confirmed") or m.get("locked") or rel in again:
            songs.append((rel, m, end_beat(p)))
    names = {fold(song_name(r)) for r, _, _ in songs}
    conf = {fold(c) for c in a.confirmed}
    notes, grids = ({fold(n.split("=", 1)[0]): n.split("=", 1)[1] for n in l} for l in (a.note, a.grid))
    for miss in sorted((conf | set(notes) | set(grids)) - names):
        print("NOT FOUND:", miss)
    rows = build(songs, set(again) | conf, notes, grids)
    for rel, text, done in rows:
        print("x" if done else "-", song_name(rel), "|", text)
    print(len(rows), "songs,", sum(d for *_, d in rows), "ticked,", sum(e is None for *_, e in songs), "with no known end")
    if a.make:
        if any(r["name"].startswith(a.name) for r in testruns._read()["runs"]):
            sys.exit(f"a round named {a.name} is there already")
        body = {"rels": [r for r, _, _ in rows], "name": a.name, "asks": "parts", "look": {r: t for r, t, _ in rows}, "seen": [r for r, _, d in rows if d]}
        q = urllib.request.Request(a.url + "/api/tests/review", json.dumps(body).encode(), {"Content-Type": "application/json", "X-Stem-App": "1"})
        print(urllib.request.urlopen(q, timeout=120).read().decode()[:80])


if __name__ == "__main__":
    main()
