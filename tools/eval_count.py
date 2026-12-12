"""ADR 0075 item 7, read-only: count health for every finished song in the tray (from the beat cache) against its
current pile. Nothing is written.

usage: python tools/eval_count.py ["<rel prefix>"]   (repo root, warp venv)"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import engine as E  # noqa: E402

prefix = sys.argv[1] if len(sys.argv) > 1 else ""
tab, why, n = Counter(), Counter(), 0
bars, threes = Counter(), []
for x in E.tray():
    if x.get("st") != "done" or (prefix and not x["rel"].startswith(prefix)):
        continue
    try:
        c = E._cached_beats(E.rel_to_path(x["rel"]))
    except Exception:  # noqa: BLE001
        c = None
    if c is None:
        continue
    h = E.count_health(c[0], c[1], c[2])
    try:
        bc = E.bar_count(E.rel_to_path(x["rel"]), c[0])
    except Exception:  # noqa: BLE001
        bc = {"count": None}
    bars[bc["count"]] += 1
    if bc["count"] == "threes":
        threes.append((x["rel"].split("/")[-1][:50], bc.get("bpm"), h["bpb"], x.get("pile")))
    n += 1
    tab[(x.get("pile") or "-", h["healthy"])] += 1
    if not h["healthy"]:
        why[h["why"]] += 1
print(f"{n} songs with beats")
for pile in ("easy", "check", "hard", "-"):
    print(f"  {pile:6s} healthy {tab[(pile, True)]:4d}   not healthy {tab[(pile, False)]:4d}")
print("Not healthy because:", dict(why.most_common()))
print("Bar count:", dict(bars))
print(f"Heard in threes: {len(threes)} ({sum(1 for t in threes if (t[1] or 0) >= 120)} at 120+ BPM get the 12/8 question)")
for t in sorted(threes):
    print(f"  {t[0]:50s} {t[1]:6.1f} BPM  Beat This bar {t[2]}  {t[3]}")
