"""SongFormer's parts for the app (Andy's parts grill, 2026-12-22). Run with the app's python (warp/.venv) on the Mac.

  list  [--runs 1,2,3] [--out songs.json]   songs to run SongFormer on: the runs' songs (his tested songs) plus every
                                            song whose parts he set himself (to score it). Prints rel + audio path.
  import results.json                       results.json = {rel: [[start s, end s, label], ...]}: kept in
                                            STATE/songformer (one file a song); only songs without his parts show them
  score [--out score.json]                  on the songs where he set parts: SongFormer's parts (on his bars, the
                                            app's rules) vs his, line by line: right = same bar and same name
  parts-test --runs 1,2,3                   make the Parts test in the Lab on the runs' songs (not set, no parts of his)

SongFormer itself runs outside the app (its own venv, MPS); this tool only reads and writes its segments.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402
import partscore  # noqa: E402
import songformer as SF  # noqa: E402


def _runs(ids):
    import testruns
    want = {int(x) for x in ids.split(",")} if ids else None
    return [r for r in testruns._read()["runs"] if want is None or r["id"] in want]


def his_parts_songs() -> list:
    out = []
    for x in E.tray():
        rel = x.get("rel")
        if not rel or "/Stems/" in rel:
            continue
        try:
            m = E.mark_of(E.rel_to_path(rel)) or {}
        except Exception:  # noqa: BLE001
            continue
        if m.get("parts_by_andy") and any(p.get("by") == "andy" or "by" not in p for p in m.get("parts") or []):
            out.append(rel)
    return out


def cmd_list(a):
    rels = [r for run in _runs(a.runs) for r in run.get("rels") or []] if a.runs else []
    rels = list(dict.fromkeys(rels + his_parts_songs()))
    songs = [{"rel": r, "path": str(E.rel_to_path(r)), "done": SF.load(r) is not None} for r in rels]
    txt = json.dumps(songs, indent=1)
    if a.out:
        Path(a.out).write_text(txt)
    print(f"{len(songs)} songs ({sum(s['done'] for s in songs)} already have SongFormer's parts)")
    if not a.out:
        print(txt)


def cmd_import(a):
    d = json.loads(Path(a.file).read_text())
    n = 0
    for rel, segs in d.items():
        if isinstance(segs, dict):
            segs = segs.get("segments") or []
        SF.save(rel, [(s[0], s[1], s[2]) for s in segs])
        n += 1
    print(f"kept SongFormer's parts for {n} songs in {SF.DIR}")


def cmd_score(a):
    rows, right, of = [], 0, 0
    for rel in his_parts_songs():
        s = E.rel_to_path(rel)
        sf = SF.parts_for(s, rel)
        if sf is None:
            continue
        m = E.mark_of(s) or {}
        c = partscore.for_song(s, m.get("parts") or [], sf)
        right += c["right"]
        of += c["of"]
        rows.append({"rel": rel, "right": c["right"], "of": c["of"],
                     "fixes": [b["tip"] for b in c["boxes"] if b["s"] == "fix"]})
    rows.sort(key=lambda r: r["right"] / max(1, r["of"]))
    out = {"songs": len(rows), "right": right, "of": of, "rows": rows}
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1))
    print(f"SongFormer on {len(rows)} songs with his parts: {right} of {of} part lines right (same bar, same name)")
    for r in rows[:15]:
        print(f"  {r['right']}/{r['of']}  {r['rel']}")


def cmd_parts_test(a):
    import testruns
    out = testruns.parts_run([int(x) for x in a.runs.split(",")])
    print(f"Parts test made: {len(out['rels'])} songs (run {out['id']})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list"); p.add_argument("--runs"); p.add_argument("--out"); p.set_defaults(f=cmd_list)
    p = sub.add_parser("import"); p.add_argument("file"); p.set_defaults(f=cmd_import)
    p = sub.add_parser("score"); p.add_argument("--out"); p.set_defaults(f=cmd_score)
    p = sub.add_parser("parts-test"); p.add_argument("--runs", required=True); p.set_defaults(f=cmd_parts_test)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
