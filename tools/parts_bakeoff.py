"""All-In-One vs SongFormer on the songs whose parts Andy walked (build order step 4, his grill pick Q9, 23:31 UTC
Dec 23: test both on the Parts-test songs, keep the winner; the parts add-on comes at ~100 checked songs).
Run with the app's python (warp/.venv) on the Mac.

  list OUT                  OUT/songs.json: his walked-parts songs (the Parts test + parts he set himself)
  (then)  modal run modal_app.py::structure --songs OUT/songs.json     both models on the same full songs, on Modal
  score OUT                 each model's parts (on his bars, the app's own rules: songformer.to_parts) vs his, line by
                            line (right = same bar, same name). Writes OUT/score.json and prints the totals.

Both models get the same audio and the same rules after them, so only the model differs. Nothing in the app changes.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "app"), str(Path(__file__).resolve().parent)]
import engine as E  # noqa: E402

MODELS = ("songformer", "allin1")


def his_songs() -> list:
    """Songs whose parts are his: walked in Check (the Parts test) or set by him."""
    import hiswork
    import train
    from songformer_parts import his_parts_songs
    T = train._read()["songs"]
    walked = [r for r in T if hiswork.Work(None, T[r]).walked("parts")]
    return list(dict.fromkeys(walked + his_parts_songs()))


def cmd_list(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    songs = []
    for r in his_songs():
        p = E.rel_to_path(r)
        if p.exists() and (E.mark_of(p) or {}).get("parts"):
            songs.append({"rel": r, "path": str(p)})
    (out / "songs.json").write_text(json.dumps(songs, indent=1))
    print(f"{len(songs)} songs with his parts -> {out / 'songs.json'}")


def score(song: Path, rel: str, segs_by_model: dict) -> dict:
    import partscore
    import songformer as SF
    his = (E.mark_of(song) or {}).get("parts") or []
    row = {"rel": rel}
    for k, segs in segs_by_model.items():
        if not isinstance(segs, list):
            row[k] = {"error": str(segs)[:200]}
            continue
        guess = SF.parts_for(song, rel, [tuple(x) for x in segs])
        if guess is None:
            row[k] = {"error": "no warp"}
            continue
        c = partscore.for_song(song, his, guess)
        row[k] = {"right": c["right"], "of": c["of"], "fixes": [b["tip"] for b in c["boxes"] if b["s"] == "fix"]}
    return row


def cmd_score(a):
    out = Path(a.out)
    got = {k: json.loads((out / f"{k}.json").read_text()) for k in MODELS if (out / f"{k}.json").exists()}
    rows = []
    for x in json.loads((out / "songs.json").read_text()):
        segs = {k: got[k].get(x["rel"], "not run") for k in got}
        rows.append(score(Path(x["path"]), x["rel"], segs))
    tot = {k: [sum(r[k].get("right", 0) for r in rows if k in r), sum(r[k].get("of", 0) for r in rows if k in r)] for k in got}
    wins = {k: sum(1 for r in rows if all(r.get(k, {}).get("right", -1) > r.get(o, {}).get("right", -1) for o in got if o != k)) for k in got}
    (out / "score.json").write_text(json.dumps({"total": tot, "wins": wins, "rows": rows}, indent=1))
    for k, (rt, of) in tot.items():
        print(f"{k}: {rt} of {of} part lines right ({100 * rt / max(1, of):.0f}%), better on {wins[k]} of {len(rows)} songs")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list").add_argument("out")
    sub.add_parser("score").add_argument("out")
    a = ap.parse_args()
    {"list": cmd_list, "score": cmd_score}[a.cmd](a)


if __name__ == "__main__":
    main()
