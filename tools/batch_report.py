"""Test-batch report (Andy 2026-12-13): how good the app's first run is on a folder, and what answering fixed.

    python tools/batch_report.py snapshot "Test Motown 20"   # right after the batch finishes, before answering
    python tools/batch_report.py report   "Test Motown 20"   # any time after; writes a Markdown report

Read-only on the songs: it reads the app's tray, marks, questions and answer key, and writes only under
STATE/test-reports/. Run it with the app's Python (warp/.venv) from the repo root.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import engine as E  # noqa: E402
import questions as Q  # noqa: E402

OUT = E.STATE / "test-reports"
FIELDS = ("drop", "section", "intro", "intro_time", "intro_kind", "intro_note", "notes", "note_tags", "pickup_time", "pickup", "meter", "restarts", "confirmed", "locked")


def _slug(prefix):
    return "".join(c if c.isalnum() else "-" for c in prefix).strip("-")


def _songs(prefix):
    p = prefix.rstrip("/") + "/"
    return [x for x in E.tray() if x["rel"].startswith(p)]


def _mark(rel):
    s = E.rel_to_path(rel)
    return E.load_marks(s.parent).get(s.stem, {})


def _sec(v):
    return v[1] if isinstance(v, list) and len(v) > 1 else v


def _one(x):
    m = _mark(x["rel"])
    out = {k: m.get(k) for k in FIELDS}
    out["section"] = _sec(out["section"])
    out.update(st=x.get("st"), pile=x.get("pile") or (("check" if x.get("flags") else "easy") if x.get("st") == "done" else None), why=x.get("pile_why") or x.get("flags") or [],
               questions=Q.open_topics(x), key=x.get("key") or m.get("key"), bpm=x.get("bpm"), opening=x.get("opening"),
               steps=x.get("steps"))
    return out


def snapshot(prefix):
    OUT.mkdir(parents=True, exist_ok=True)
    data = {x["rel"]: _one(x) for x in _songs(prefix)}
    f = OUT / f"{_slug(prefix)}-first.json"
    f.write_text(json.dumps({"at": time.strftime("%Y-%m-%d %H:%M"), "songs": data}, indent=1))
    print(f"first run of {len(data)} songs kept in {f}")


def _t(v):
    return "-" if v is None else f"{float(v):.2f}" if isinstance(v, (int, float)) else str(v)


def report(prefix):
    f = OUT / f"{_slug(prefix)}-first.json"
    if not f.exists():
        sys.exit("no snapshot yet: run `snapshot` right after the batch finishes")
    snap = json.loads(f.read_text()); first, t0 = snap["songs"], snap["at"]
    p = prefix.rstrip("/") + "/"
    q = Q._load()
    answers, learned = {}, []
    for pre, types in q.items():
        for tk, t in types.items():
            for rel, a in (t.get("answers") or {}).items():
                if rel.startswith(p) and (a.get("at") or "") >= t0:  # only answers given after the first run
                    answers.setdefault(rel, []).append((tk.split(":")[-1], a.get("pick"), a.get("value"), a.get("at")))
            if any(r.startswith(p) for r in t.get("rels") or []) and (t.get("result") or t.get("note")):
                learned.append((tk, t.get("status"), (t.get("result") or {}).get("said"), t.get("note"),
                                len((t.get("result") or {}).get("changes") or [])))
    key = E._read(E.ANSWERS, {}) if hasattr(E, "ANSWERS") else {}
    now = {x["rel"]: (x, _one(x)) for x in _songs(prefix)}
    rows, n = [], {"songs": 0, "drop_kept": 0, "drop_moved": 0, "sec_kept": 0, "sec_moved": 0, "by_fix": 0, "untouched": 0}
    piles = {}
    for rel, a in sorted(first.items()):
        x, b = now.get(rel, ({}, {}))
        n["songs"] += 1
        moved = lambda k: a.get(k) is not None and b.get(k) is not None and abs(float(a[k]) - float(b[k])) > 0.05  # noqa: E731
        dm, sm = moved("drop"), moved("section")
        who = "you" if rel in answers or ((key.get(rel) or {}).get("at") or "") >= t0 else \
            "Fix them" if x.get("auto") else "-"
        if who == "Fix them":
            n["by_fix"] += 1
        if who == "-" and not (dm or sm):
            n["untouched"] += 1
        n["drop_moved" if dm else "drop_kept"] += 1
        n["sec_moved" if sm else "sec_kept"] += 1
        pl = a.get("pile") or "-"
        piles.setdefault(pl, [0, 0])
        piles[pl][0] += 1
        piles[pl][1] += int(dm)
        name = Path(rel).stem
        rows.append(f"| {name} | {a.get('opening') or '-'} | {pl} | {'; '.join(a.get('why') or []) or '-'} | "
                    f"{', '.join(a.get('questions') or []) or '-'} | {_t(a.get('drop'))} → {_t(b.get('drop'))} | "
                    f"{_t(a.get('section'))} → {_t(b.get('section'))} | {_t(a.get('meter'))} → {_t(b.get('meter'))} | "
                    f"{_t(a.get('key'))} → {_t(b.get('key'))} | "
                    f"{'; '.join(f'{t}={pk}' + (f' ({_t(v)})' if isinstance(v, (int, float)) else '') for t, pk, v, _ in answers.get(rel, [])) or '-'} | "
                    f"{who} | {'yes' if b.get('confirmed') else 'no'} |")
    L = [f"# First-run report: {prefix}", "", f"Written {time.strftime('%Y-%m-%d %H:%M')}. First run kept "
         f"{json.loads(f.read_text())['at']}. Times in seconds; a → b = first run → now.", "",
         "## Summary", "",
         f"- Songs: {n['songs']}. Drop kept {n['drop_kept']}, moved {n['drop_moved']}. Section kept {n['sec_kept']}, moved {n['sec_moved']}.",
         f"- Changed by Fix them (not answered): {n['by_fix']}. Not touched at all: {n['untouched']}.",
         "- By pile (songs, Drops later moved): " + ", ".join(f"{k} {v[0]} ({v[1]} moved)" for k, v in sorted(piles.items())), ""]
    if learned:
        L += ["## What the app learned from the answers", ""]
        L += [f"- {tk} ({st}): {said or note or '-'}" + (f" · would change {nc} songs" if nc else "") for tk, st, said, note, nc in learned]
        L += [""]
    L += ["## Per song", "", "| Song | Opening | Pile | Why | Questions | Drop | Section | Count | Key | Your answers | Changed by | Confirmed |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"] + rows
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"{_slug(prefix)}-report.md"
    out.write_text("\n".join(L) + "\n")
    print(out)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("snapshot", "report"):
        sys.exit(__doc__)
    {"snapshot": snapshot, "report": report}[sys.argv[1]](sys.argv[2])
