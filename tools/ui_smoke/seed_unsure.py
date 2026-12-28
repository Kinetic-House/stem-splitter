# Mark one Ready song as one Scan wasn't sure of, and one checked song with the same answer (which must show no mark),
# for unsure.test.js (Andy's card Dec 27: a quiet "unsure" mark). Run before the server starts, with its STEMAPP_* env.
# Usage: python3 seed_unsure.py   (prints the two songs)
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app"))
import engine as E  # noqa: E402
L = E.library("")
rows = [x for x in (L.get("songs") if isinstance(L, dict) else L) if isinstance(x, dict) and x.get("rel") and not x.get("head")]
free = [x for x in rows if not x.get("set") and not x.get("unscanned") and not x.get("oldscan")]
sv = {"sure": False, "agree": 0.31, "why": "two listens heard two tempos (95 and 127)", "moved": 0}
a, b = free[0]["rel"], free[1]["rel"]
E.save_mark(E.rel_to_path(a), scan_sure=sv)
E.save_mark(E.rel_to_path(b), scan_sure=sv, confirmed=True)
print(json.dumps({"unsure": a, "checked": b}))
