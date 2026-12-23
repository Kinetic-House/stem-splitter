"""The short list of songs a catalog plan isn't sure about (Andy, Dec 23 2026: "will it be correct?").

    python tools/catalog_review.py <plan.json>     # writes <plan>-unsure.csv beside it, prints counts per reason

A song is on the list when its era or name could be wrong:
- the year came from a guess (today's folder, the artist's other songs) or from nowhere
- the years found disagree by 10+ years (a reissue, or MusicBrainz matched another song)
- only the file's own date gave a year (no original-date tag, nothing online)
- the artist or title still looks like a raw download name (track numbers, [WEB-FLAC], {…}, catalog numbers)
- the name and the file's own info disagree (the info wins), or there's no info and MusicBrainz doesn't know the name
- the stems don't line up, or it would get a V2 name
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

RAW = re.compile(r"^\d{1,3}[\s._-]|\[|\]|\{|\}|web-?flac|flac|320|kbps|\bcd\d|\b(?:disc|vinyl)\b|^\s*$", re.I)


def reasons(r: dict) -> list[str]:
    out = []
    frm = r.get("year_from")
    if frm in (None, "none", "today's folder", "artist's other songs"):
        out.append(f"era is a guess ({frm or 'no year found'})")
    ys = [v for v in (r.get("years") or {}).values() if v]
    if len(ys) > 1 and max(ys) - min(ys) >= 10:
        out.append("years found disagree: " + ", ".join(f"{k} {v}" for k, v in r["years"].items()))
    if frm == "file date" and len(ys) == 1:
        out.append("only the file's date gave a year")
    for k in ("artist", "title"):
        if RAW.search(r.get(k) or "") or (r.get(k) or "").startswith("Unknown"):
            out.append(f"{k} looks like a raw name: {r.get(k)!r}")
    if r.get("name_was") and r.get("name_from") == "sound (AcoustID)":
        out.append(f"name fixed by the sound: {r['artist']} - {r['title']}, name was {r['name_was']}")
    elif r.get("name_was"):
        out.append(f"name and file info disagree: file says {r['artist']} - {r['title']}, name was {r['name_was']}")
    if r.get("name_from") == "file name" and r.get("mb_found") is False:
        out.append("no file info and MusicBrainz doesn't know this name (garbled?)")
    if r.get("stems") not in (None, "ok", "no stems"):
        out.append("stems: " + r["stems"])
    if re.search(r" V\d+$", Path(r.get("to", "")).name):
        out.append("same song already planned: gets a V2 name")
    return out


def main(argv=None):
    plan = Path((argv or sys.argv[1:])[0])
    P = json.loads(plan.read_text())
    rows = [r for r in P["rows"] if not r.get("skip")]
    out = plan.with_name(plan.stem + "-unsure.csv")
    n = Counter()
    with open(out, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["now", "goes to", "era", "why it's on the list"])
        for r in rows:
            why = reasons(r)
            for x in why:
                n[x.split(":")[0].split(" (")[0]] += 1
            if why:
                w.writerow([r["song"], r["to"], r.get("era"), " | ".join(why)])
    unsure = sum(1 for r in rows if reasons(r))
    print(json.dumps({"songs": len(rows), "unsure": unsure, "reasons": n, "list": str(out),
                      "skipped": Counter(r["skip"] for r in P["rows"] if r.get("skip"))}, indent=1))


if __name__ == "__main__":
    main()
