"""Fills that vanish once parts exist (2026-12-14): the part-start gate in fills.find on the scoreboard.

Read-only (scoreboard.dry). One full scoreboard per variant of fills.PART_GATE (low, high bars before a part start;
how much a fill must stand out elsewhere), on the same answers:
  today   (-0.1, 1.1, 2.0)  lands on a part start or the bar before; elsewhere 2x the threshold
  2 bars  (-0.1, 2.1, 2.0)  "fills mainly in the 2 bars just before each new part" (Andy 18:55)
  softer  (-0.1, 1.1, 1.5)  elsewhere 1.5x the threshold
  both    (-0.1, 2.1, 1.5)
  no gate (-1e9, 1e9, 0)    the part starts don't filter fills at all
Usage (frozen copy env): python tools/fills_board.py
"""
import copy
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import fills as FL  # noqa: E402
import scoreboard as SB  # noqa: E402

VARIANTS = [("today", (-0.1, 1.1, 1.5)), ("old 2.0", (-0.1, 1.1, 2.0)), ("2 bars", (-0.1, 2.1, 2.0)),
            ("both", (-0.1, 2.1, 1.5)), ("no gate", (-1e9, 1e9, 0.0))]


def main():
    t0 = time.time()
    rows = SB.truths()
    boards = {}
    for name, g in VARIANTS:
        FL.PART_GATE = g
        boards[name] = SB.check(markers=("fills",), rows=copy.deepcopy(rows))
        x = SB.summary(boards[name])["fills"]
        print(f"{name:8s} {g}: Fills {x['right']}/{x['of']} right, {x['bar']} within a bar, {x['extra']} added ({time.time() - t0:.0f}s)", flush=True)
    FL.PART_GATE = VARIANTS[0][1]
    td = boards["today"]["markers"]["fills"]["finders"]["today"]["songs"]
    for name in boards:
        if name == "today":
            continue
        sg = boards[name]["markers"]["fills"]["finders"]["today"]["songs"]
        won = [r for r in sg if sg[r]["r"] > td.get(r, {}).get("r", 0)]
        lost = [r for r in sg if sg[r]["r"] < td.get(r, {}).get("r", 0)]
        more = [r for r in sg if sg[r]["x"] > td.get(r, {}).get("x", 0)]
        print(f"\n{name}: fixes {len(won)}, breaks {len(lost)}, adds extra on {len(more)}")
        for lab, rs in (("fixes", won), ("breaks", lost), ("extra", more)):
            for r in rs[:10]:
                print(f"  {lab}: {Path(r).stem[:60]}")


if __name__ == "__main__":
    main()
