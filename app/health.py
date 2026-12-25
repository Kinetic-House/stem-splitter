"""The library health button (Andy's grill Dec 24 2026, thread "Design an overview button with a slide-out",
docs/DESIGN.md §36): one percent at the top right, and a slide-out on hover.

- Health = songs Scan has done with no problem mark, out of every song in Music Stems (Andy's card 13:58).
- Slide-out, problems first (Andy 14:04): Needs you (problem kinds with songs) > Running now > Songs by step > Finished.
- Needs you = every ORANGE status (your move) + broken files in rose (Andy's card 20:28 Dec 24, thread "Unify the
  status words and colours"): Not scanned, Old scan, Set not exported, downloads waiting for Split and scan or for
  filing, Needs a genre, Not lossless. Each row carries look "wait" (orange) or "bad" (rose).
- Each line names the tab and status it opens (Andy's card 14:05: clicking a line opens those songs).
The Library statuses follow ui/tray.js libStatus (Problem > Exported / Exporting / Set > Not scanned > Ready).
"""
from __future__ import annotations

import engine as E
import jobs
import status as ST

# Downloads problem reasons (downloads.py "why") -> the words Andy reads
DL_PROBLEM = {"not lossless": "Not lossless", "damaged": "Damaged", "no genre": "Needs a genre"}
DL_WAIT = {"Not lossless", "Needs a genre"}  # problems Andy fixes himself: orange, not rose
DL_WAITING = {"filed, splitting next": "Waiting for Split and scan", "filing is off": "Filing is off"}
# Library problems lead with the list's own word, Problem, then the reason (audit pick 6, Andy Dec 25: the slide-out
# said "Damaged" while the song's row said "Problem")
LIB_PROBLEM = {"damaged": "Problem · damaged file", "failed": "Problem · Scan couldn't finish", "nobeat": "Problem · no beat found"}
# Andy's card Dec 24 17:15 (unify idea 3): the slide-out uses the same status words as the lists and their Status
# menus (songlist.js ST, downloads.STATUS, ui/downloads.js dlWord for problems), never words of its own
LIB_STEPS = ["Not scanned", "Old scan", "Ready", "Set", "Exporting", "Exported"]


def lib_status(d: dict, x: dict | None, sending: set) -> tuple[str, str | None]:
    """(status word, problem kind or None) for one Library song: the rules of ui/tray.js libStatus."""
    prob = ST.status_of(x)["problem"] if x else None
    if prob:
        return "Problem", prob
    if d.get("locked"):
        return ("Exported" if x and x.get("exported") else "Exporting" if d["rel"] in sending else "Set"), None
    return ("Old scan" if d.get("oldscan") else "Not scanned" if d.get("unscanned") else "Ready"), None


def _sending() -> set:
    try:
        import rack
        return set((rack.sent_view() or {}).get("queue") or [])
    except Exception:  # noqa: BLE001
        return set()


def view() -> dict:
    lib = E.library("").get("songs") or []
    trays = E.tray_map()  # kept until the run list changes (read only)
    sending = _sending()
    steps = {k: 0 for k in LIB_STEPS}
    needs: dict[tuple, dict] = {}

    def need(label: str, tab: str, status: str, look: str = "bad", n: int = 1):
        k = (label, tab)
        needs.setdefault(k, {"label": label, "n": 0, "tab": tab, "status": status, "look": look})["n"] += n

    for d in lib:
        st, prob = lib_status(d, trays.get(d["rel"]), sending)
        if prob:
            need(LIB_PROBLEM.get(prob, LIB_PROBLEM["failed"]), "home", "Problem")
        else:
            steps[st] += 1
    dl = {"Downloading": 0, "Processing": 0}
    try:
        import downloads
        # the last Downloads list while it's under 5 minutes old (working a fresh one out takes up to ~50 s on his Mac,
        # so the button's 30-second poll must not keep one running all the time); older, it asks for a fresh one
        import time
        v = downloads._VIEW["out"] if downloads._VIEW["out"] and time.time() - downloads._VIEW["at"] < 300 else downloads.view()
        for r in v.get("rows") or []:
            s = r.get("status")
            why = (r.get("why") or "").lower()
            if s == "Problem":
                w = DL_PROBLEM.get(why, "Couldn't file")
                need(w, "downloads", "Problem", "wait" if w in DL_WAIT else "bad")
            elif s == "Processing" and why in DL_WAITING:  # parked until Andy acts: orange in the list
                need(DL_WAITING[why], "downloads", "Processing", "wait")
            elif s in dl:
                dl[s] += 1
    except Exception:  # noqa: BLE001
        pass
    total = len(lib)
    healthy = steps["Old scan"] + steps["Ready"] + steps["Set"] + steps["Exporting"] + steps["Exported"]  # Old scan songs are scanned, just by an older Scan (bug scan Dec 24 evening #7)
    for label, tab, status in (("Not scanned", "home", "Not scanned"), ("Old scan", "home", "Old scan")):
        if steps[label]:
            need(label, tab, status, "wait", steps[label])
    if steps["Set"]:
        need("Set, not exported", "export", "Set", "wait", steps["Set"])
    step_rows = [{"label": "Downloading", "n": dl["Downloading"], "tab": "downloads", "status": "Downloading"},
                 {"label": "Processing", "n": dl["Processing"], "tab": "downloads", "status": "Processing"},
                 {"label": "Ready", "n": steps["Ready"], "tab": "home", "status": "Ready"},
                 {"label": "Exported", "n": steps["Exported"], "tab": "export", "status": "Exported"}]
    return {"total": total, "healthy": healthy, "pct": int(100 * healthy / total) if total else 0,
            "needs": sorted(needs.values(), key=lambda r: (r["look"] != "bad", -r["n"])), "steps": [r for r in step_rows if r["n"] or r["label"] != "Exporting"],
            **jobs.view()}
