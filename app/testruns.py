"""Test runs: the Tests tab (Andy 2026-12-16 16:30-17:00, thread "Show test folders clearly in Home").

Every song Andy sets in Learn is a test: the app's own guess from the scan (the notebook's app_guess) against his
answer. A test run is a LIST of songs left where they are (no copies). Learn puts the open run's songs on top of the
library with a lightbulb, and the Tests tab shows each run with how many are done and the live score.

STATE/test-runs.json: {"runs": [{"id": 1, "name": "Test Mixed 4", "made": "2026-12-16 10:32", "rels": [...]}]}
The first run is the "Test Mixed 4" folder built that morning (36 songs). A song in a run gets a Learn record with
"test": <run id>, so Confirm stamps confirmed_at on it and train.score() can score it.
"""
from __future__ import annotations

import json
import threading
import time

import engine as E
import status
import train

FILE = E.STATE / "test-runs.json"
SEED_FOLDER = "Test Mixed 4"
RUN_SIZE = 50  # Andy 04:11 Dec 18: a fresh test of ~50 songs, spread across his folders
# Andy 04:28-04:30 Dec 18: name each test after what it is for, with a one-line overview. The Dec 18 plan: set songs
# score ready-made AI tools (SongFormer, Beat This, a listening model for drums, chords and key) before anything learns.
AI_NAME = "AI tools test"
AI_FOR = ("Scores the AI tools on Bar 1, parts, drums (grooves and fills), chords and key. "
          "Set each song under today's rules; nothing learns from these songs.")
SEED_FOR = "The first test (Dec 16): songs set under the old rules. Kept for its old scores."
REVIEW = "review"  # a round over his own finished answers (review_run)
CHORDS = "chords"  # a round that asks only the chords, part by part (chords_run)
APART = ("parts", REVIEW, CHORDS)  # runs that never merge into the one Check test
_LOCK = threading.Lock()


def _read() -> dict:
    try:
        d = json.loads(FILE.read_text())
        return d if isinstance(d, dict) and isinstance(d.get("runs"), list) else {"runs": []}
    except (OSError, ValueError):
        return {"runs": []}


def _write(d: dict):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1))
    tmp.replace(FILE)


def rename(old_rel: str, new_rel: str):
    """A song renamed by Export (or its undo) keeps its place in every run."""
    with _LOCK:
        d = _read()
        hit = False
        for run in d["runs"]:
            if old_rel in run.get("rels", []):
                run["rels"] = [new_rel if r == old_rel else r for r in run["rels"]]
                if run.get("seen"):
                    run["seen"] = [new_rel if r == old_rel else r for r in run["seen"]]
                if old_rel in (run.get("look") or {}):
                    run["look"][new_rel] = run["look"].pop(old_rel)
                hit = True
        if hit:
            _write(d)


def _tag(rels: list, run_id: int):
    """Give each song a Learn record that names its run. Records he already has keep their answers and progress."""
    with train._LOCK:
        d = train._read()
        for r in rels:
            train._rec(d, r)["test"] = int(run_id)
        train._write(d)


def _seed(d: dict, tray: list) -> bool:
    """The first run: the songs of the Test Mixed 4 folder, once it has been scanned."""
    if d["runs"]:
        return False
    pre = SEED_FOLDER + "/"
    rels = sorted(x["rel"] for x in tray if x.get("rel", "").startswith(pre) and "/Stems/" not in x["rel"])
    if not rels:
        return False
    d["runs"].append({"id": 1, "name": SEED_FOLDER, "made": time.strftime("%Y-%m-%d %H:%M"), "rels": rels})
    _tag(rels, 1)
    return True


def _done(x: dict | None, rec: dict) -> bool:
    """Set, by the same rule as the page (status.py = ui/status.js): a song reopened (Left open, or Scan learns from
    it again) is not done until it is set again (Andy, Dec 17)."""
    return status.status_of(x, rec)["finished"]


def _marks(rel: str, rec: dict) -> dict:
    """What Scan got right on one set song, for the library's Scan column (Andy 01:52 Dec 18):
    {"one"|"intro"|"parts"|"drums": "ok" | "fix" | None (not scored on this song)}."""
    sc = train.score({rel: {**rec, "confirmed_at": 1}})
    return {k: (None if not o else "ok" if r == o else "fix") for k, (r, o) in ((k, sc[k]) for k in ("beats", "one", "intro", "parts", "drums"))}


_VIEW: dict = {}


def _sig():
    def mt(f):
        try:
            return f.stat().st_mtime_ns
        except OSError:
            return None
    return (mt(FILE), mt(E.STATE / "tray.json"), mt(train.FILE), E._nb().stamp())


def view() -> dict:
    """Every run, newest first: songs, done, the live score; "current" is the newest run not finished yet.
    Kept until the runs, the run list, the answers or a notebook change (Andy 17:54 Dec 20: Lab took 5 s to open)."""
    k = _sig()
    if _VIEW.get("sig") == k:
        out = _VIEW["out"]
    else:
        out = _view()
        _VIEW.update(sig=k, out=out)  # a write meanwhile (or by _view itself) just means one more rebuild
    _ahead(out)
    return out


def _ahead(out: dict):
    """Andy 18:14 Dec 21: the open test's songs get their beat grids found in the background, so none of them takes
    ~20 s to open in Check (engine.grids_ahead; the songs already looked at are skipped at once)."""
    run = next((r for r in out.get("runs") or [] if r["id"] == out.get("current")), None)
    if run:
        try:
            E.grids_ahead([r for r in run["rels"] if r not in set(run["done"])])
        except Exception:  # noqa: BLE001
            pass


def _view() -> dict:
    tray = E.tray_view()  # the rows as the page sees them (fills_open, set): done here = done on the page (status.py)
    with _LOCK:
        d = _read()
        if _seed(d, tray):
            _write(d)
        if _name_old(d):
            _write(d)
    by = {x["rel"]: x for x in tray if x.get("rel")}
    T = train._read()["songs"]
    out = []
    for run in reversed(d["runs"]):
        rels = [r for r in run["rels"] if r in by]  # a song removed from the library leaves its run
        if run.get("kind") == REVIEW:  # his own answers looked at again: done = he pressed Enter on it here
            rels = [r for r in rels if _here(r)]
            seen = set(run.get("seen") or [])
            out.append({"id": run["id"], "name": run["name"], "for": run.get("for", ""), "made": run.get("made"), "rels": rels,
                        "kind": REVIEW, "asks": run.get("asks", ""), "look": {r: t for r, t in (run.get("look") or {}).items() if r in rels}, "done": [r for r in rels if r in seen], "bar1": [], "score": {}, "marks": {},
                        "rounds": [{"name": run["name"], "rels": rels}]})
            continue
        if run.get("kind") == CHORDS:  # done once he walked its chords in this round, or set it (his Beats, Bar 1, Parts: an earlier round)
            rels = [r for r in rels if _here(r)]
            seen = set(run.get("seen") or [])
            out.append({"id": run["id"], "name": run["name"], "for": run.get("for", ""), "made": run.get("made"), "rels": rels,
                        "kind": CHORDS, "done": [r for r in rels if r in seen or (E.mark_of(E.rel_to_path(r)) or {}).get("locked")], "bar1": [], "score": {}, "marks": {},
                        "rounds": [{"name": run["name"], "rels": rels}]})
            continue
        if run.get("kind") == "parts":  # a Parts test: a song is done once he walked its parts (Andy 2026-12-22)
            pd = [r for r in rels if _parts_done(T.get(r) or {})]
            sc = train.score({r: {k: v for k, v in (T.get(r) or {}).items() if k != "confirmed_at"} for r in pd})
            out.append({"id": run["id"], "name": run["name"], "for": run.get("for", ""), "made": run.get("made"), "rels": rels,
                        "kind": "parts", "done": pd, "bar1": [], "score": {k: sc[k] for k in ("beats", "one", "intro", "parts", "drums", "part_lines")},
                        "marks": {r: {"beats": None, "one": None, "intro": None, "drums": None,
                                      "parts": (lambda v: None if not v[1] else "ok" if v[0] == v[1] else "fix")(
                                          train.score({r: {k: v for k, v in (T.get(r) or {}).items() if k != "confirmed_at"}})["part_lines"])}
                                  for r in pd}})
            continue
        asks = run.get("asks") == "parts"  # Beats, Bar 1 and then Parts: checked once its parts were walked too
        done = [r for r in rels if _done(by.get(r), T.get(r) or {})]
        sc = train.score({r: {**(T.get(r) or {}), "confirmed_at": 1} for r in done})  # set any way (padlock, Confirm) counts
        # Andy 16:33 Dec 18 (warp first): a song whose Bar 1 he checked counts for Bar 1 before it is set
        import hiswork
        b1 = [r for r in rels if r not in done and (lambda w: w.ticked("bar1") or w.walked("bar1") or w.walked("beats"))(hiswork.Work(None, T.get(r)))
              and (not asks or _parts_done(T.get(r) or {}))]
        s1 = train.score({r: {k: v for k, v in (T.get(r) or {}).items() if k != "confirmed_at"} for r in b1})
        for k in ("beats", "one") + (("parts",) if asks else ()):  # Beats + Bar 1 checked, not set (Andy 16:33 Dec 18, Beats 23:49 Dec 19)
            sc[k] = [sc[k][0] + s1[k][0], sc[k][1] + s1[k][1]]
        marks = {r: _marks(r, T.get(r) or {}) for r in done}
        for r in b1:
            o = train.score({r: {k: v for k, v in (T.get(r) or {}).items() if k != "confirmed_at"}})
            mk = lambda v: None if not v[1] else "ok" if v[0] == v[1] else "fix"  # noqa: E731
            marks[r] = {"beats": mk(o["beats"]), "one": mk(o["one"]), "intro": None, "parts": mk(o["parts"]) if asks else None, "drums": None}
        out.append({"id": run["id"], "name": run["name"], "for": run.get("for", ""), "made": run.get("made"), "rels": rels,
                    "done": done, "bar1": b1, "score": {k: sc[k] for k in ("beats", "one", "intro", "parts", "drums")},
                    "marks": marks, "parts": rels if asks else []})
    out = _one_test(out)
    cur = next((r["id"] for r in out if r.get("kind") != "parts" and len(r["done"]) < len(r["rels"])), None)
    return {"runs": out, "current": cur, "size": RUN_SIZE}


ONE_NAME = "Check test"


def _here(rel: str) -> bool:
    """Andy 16:32 Dec 27 ("buggy"): the 36 Test Mixed 4 songs at the end of the Check test were deleted from the drive,
    so Check stalled on them (the audio can't be opened). A test lists only songs still on the drive; test-runs.json
    keeps them, so a song that comes back shows again."""
    try:
        return E.rel_to_path(rel).exists()
    except Exception:  # noqa: BLE001
        return False


def _one_test(out: list) -> list:
    """Andy's card 22:58 UTC Dec 26 ("lets simplify this"): every beat test is ONE big Check test; the Parts test stays
    apart. Only the view merges them: test-runs.json keeps each run (so this can be undone), and his answers were always
    kept per song. The merged test takes the newest run's id, so "Add 50 more songs" (next_run) just grows it. Songs keep
    their runs' order, newest run first; checked = set or Beats + Bar 1 checked, as Check counts it (tests.js testDone)."""
    beat = [r for r in out if r.get("kind") not in APART]
    if not beat:
        return out
    seen, rels, done, marks = set(), [], [], {}
    score = {k: [0, 0] for k in beat[0]["score"]}
    for r in beat:  # newest first
        for x in r["rels"]:
            if x not in seen:
                seen.add(x)
                if _here(x):
                    rels.append(x)
        done += [x for x in r["done"] + r.get("bar1", []) if x not in done]
        marks.update(r.get("marks") or {})
        for k, v in r["score"].items():
            score[k] = [score[k][0] + v[0], score[k][1] + v[1]]
    here = set(rels)
    one = {"id": beat[0]["id"], "name": ONE_NAME, "for": "", "made": beat[-1].get("made"), "rels": rels,
           "done": done, "bar1": [], "score": score, "marks": marks, "runs": [r["id"] for r in beat],
           "parts": [x for r in beat for x in r.get("parts") or [] if x in here],  # these songs ask Parts after Bar 1
           # Andy 17:57 UTC Dec 27 ("how am i suppose to know which songs are for that check?"): each round's own name
           # and songs, newest first, so Check's top line can name the round the open song comes from
           "rounds": [{"name": r.get("name", ""), "rels": [x for x in r["rels"] if x in here]} for r in beat]}
    review = [r for r in out if r.get("kind") in (REVIEW, CHORDS)]  # an unfinished one comes before the Check test
    left = [r for r in review if len(r["done"]) < len(r["rels"])]
    return left + [one] + [r for r in out if r.get("kind") == "parts"] + [r for r in review if r not in left]


def rels_of(run_id: int) -> list:
    """A test's songs as the page sees it, for engine._library: the merged Check test (the newest beat run's id) holds
    every beat run's songs, newest run first (_one_test); any other id is that run's own list."""
    runs = _read()["runs"]
    beat = [r for r in reversed(runs) if r.get("kind") not in APART]
    if beat and beat[0]["id"] == run_id:
        return [x for x in dict.fromkeys(x for r in beat for x in r["rels"]) if _here(x)]
    return next((r["rels"] for r in runs if r["id"] == run_id), [])


def review_run(rels: list, name: str, what: str = "", asks: str = "", look: dict | None = None, seen: list | None = None) -> dict:
    """Andy 00:17 UTC Dec 28 ("can i go through these on my own and make sure they are the way i want them?"): songs he
    already set or checked, walked again with HIS tempo, Bar 1 and warp markers showing. The run only lists them: their
    Check records, scores and earlier runs stay as they are. Enter marks a song seen (review_seen); only a change saves.
    asks "parts" (Andy 07:25 UTC Dec 29, "a check for 40 songs with singing ... make sure i set them right"): only the
    parts are asked, one stop per part of his, and a change saves only them (engine.save_parts). The parts as they are now
    are copied to STATE/undo/parts-round-<id>.json first.
    look {rel: text} (Andy 01:56 UTC Dec 30, "a checklist in the lab with what to look for in a column") makes the round a
    checklist: the Lab lists its songs with a tick and that text; seen = the songs already ticked."""
    if asks not in ("", "parts"):
        raise ValueError("a review round asks everything or only parts")
    rels = [r for r in dict.fromkeys(rels) if _here(r)]
    if not rels:
        raise ValueError("None of these songs is on the drive.")
    with _LOCK:
        d = _read()
        rid = max([r["id"] for r in d["runs"]] or [0]) + 1
        if asks:
            was = {r: {k: v for k, v in (E.mark_of(E.rel_to_path(r)) or {}).items() if k.startswith("parts")} for r in rels}
            f = E.STATE / "undo" / f"parts-round-{rid}.json"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(was, ensure_ascii=False, indent=1))
        d["runs"].append({"id": rid, "name": _free_name(d, name), "for": what, "kind": REVIEW, **({"asks": asks} if asks else {}),
                          **({"look": {r: str(look.get(r) or "") for r in rels}} if look else {}),
                          "made": time.strftime("%Y-%m-%d %H:%M"), "rels": rels, "seen": [r for r in rels if r in set(seen or [])]})
        _write(d)
    return {"id": rid, "rels": rels}


def review_seen(run_id: int, rel: str, seen: bool = True) -> dict:
    """Enter on the last question of a review song: he has looked at it (and kept or changed his answer). The tick in a
    checklist's list does the same, and seen=False takes it off again."""
    with _LOCK:
        d = _read()
        run = next((r for r in d["runs"] if r["id"] == int(run_id) and r.get("kind") in (REVIEW, CHORDS)), None)
        if not run or rel not in run["rels"]:
            raise ValueError("This song is not in that round.")
        if (rel in run.setdefault("seen", [])) != bool(seen):
            run["seen"] = run["seen"] + [rel] if seen else [r for r in run["seen"] if r != rel]
            _write(d)
    return {"seen": len(run["seen"])}


def _parts_done(rec: dict) -> bool:
    import hiswork
    w = hiswork.Work(None, rec)
    return w.ticked("parts") or w.walked("parts")


def chords_run(rels: list, name: str = "Chords test", what: str = "") -> dict:
    """Andy 04:20 UTC Dec 29 ("what songs should i check for chords? can you make me a test?"): songs whose Beats, Bar 1 and
    Parts he already checked, walked again for their chords only, part by part, first in Check. A set song is refused (its
    chords are locked), and so is one whose parts he hasn't checked. Making the round writes nothing on the songs."""
    rels = list(dict.fromkeys(rels))
    T, bad = train._read()["songs"], []
    for r in rels:
        m = (E.mark_of(E.rel_to_path(r)) or {}) if _here(r) else None
        if m is None or m.get("locked") or not _parts_done(T.get(r) or {}):
            bad.append(r)
    if bad or not rels:
        raise ValueError("not ready for a Chords test: " + "; ".join(bad) if bad else "no songs")
    with _LOCK:
        d = _read()
        rid = max([r["id"] for r in d["runs"]] or [0]) + 1
        d["runs"].append({"id": rid, "name": _free_name(d, name), "for": what, "kind": CHORDS,
                          "made": time.strftime("%Y-%m-%d %H:%M"), "rels": rels, "seen": []})
        _write(d)
    return {"id": rid, "rels": rels}


PARTS_NAME = "Parts test"
PARTS_FOR = ("SongFormer's parts on your tested songs, snapped to your bars. Check stops on every part change: "
             "Enter keeps it, a number renames it, drag moves it. A part is right on the same bar with the same name.")


def parts_run(run_ids: list | None = None, rels: list | None = None, name: str | None = None) -> dict:
    """Andy 2026-12-22 (parts grill): a Parts test on songs he already checked for Beats and Bar 1 (the songs of the
    runs run_ids, or rels). Songs he set, or whose parts he set himself, stay out (they score SongFormer as they are).
    The songs keep their earlier runs' answers; this run only asks Parts."""
    with _LOCK:
        d = _read()
        if rels is None:
            ids = {int(i) for i in run_ids or []}
            rels = [r for run in d["runs"] if run["id"] in ids for r in run.get("rels") or []]
        T = train._read()["songs"]
        keep = []
        for r in dict.fromkeys(rels):
            try:
                m = E.mark_of(E.rel_to_path(r)) or {}
            except Exception:  # noqa: BLE001
                continue
            if m.get("locked") or m.get("confirmed") or m.get("parts_by_andy") or _parts_done(T.get(r) or {}):
                continue
            keep.append(r)
        if not keep:
            raise ValueError("No songs for a Parts test: every one is set or has your parts.")
        rid = max([r["id"] for r in d["runs"]] or [0]) + 1
        d["runs"].append({"id": rid, "name": _free_name(d, name or PARTS_NAME), "for": PARTS_FOR, "kind": "parts",
                          "made": time.strftime("%Y-%m-%d %H:%M"), "rels": keep})
        _write(d)
    return {"id": rid, "rels": keep, "view": view()}


def _name_old(d: dict) -> bool:
    """Tests made before they had names: the first keeps its folder name; a later "Test run N" made for the AI tools
    (Dec 18, PR 242) takes the AI name. Andy can rename any test."""
    hit = False
    for run in d["runs"]:
        if run.get("for"):
            continue
        if run["id"] == 1:
            run["for"] = SEED_FOR
        else:
            if run["name"] == f"Test run {run['id']}":
                run["name"] = _free_name(d, AI_NAME)
            run["for"] = AI_FOR
        hit = True
    return hit


def _free_name(d: dict, base: str) -> str:
    names = {r["name"] for r in d["runs"]}
    if base not in names:
        return base
    k = 2
    while f"{base} {k}" in names:
        k += 1
    return f"{base} {k}"


def rename_run(run_id: int, name: str, what: str | None = None) -> dict:
    """Andy renames a test (and its one-line overview) by clicking its name on the Scan page."""
    name = " ".join(str(name or "").split())[:60]
    if not name:
        raise ValueError("A test needs a name.")
    with _LOCK:
        d = _read()
        run = next((r for r in d["runs"] if r["id"] == int(run_id)), None)
        if not run:
            raise ValueError("No such test.")
        run["name"] = name
        if what is not None:
            run["for"] = " ".join(str(what).split())[:240]
        _write(d)
    return view()


MISFIT = "grid won't line up"  # engine.stem_length_flags: a stem shorter or longer than the song (trimmed?)


def _misfit(x: dict) -> bool:
    """Andy 17:59 Dec 20: "skip songs that grids don't line up": a song whose stems aren't the song's length can't be
    checked fairly (its grid can't line up on them), so it never goes in a test."""
    return any(MISFIT in str(f) for f in (x.get("flags") or []))


def drop_misfits(run_id: int | None = None) -> list:
    """Take the songs whose grids can't line up out of a test (default: the newest). Returns the songs taken out."""
    tr = {x.get("rel"): x for x in E.tray()}
    with _LOCK:
        d = _read()
        if not d["runs"]:
            return []
        run = next((r for r in d["runs"] if r["id"] == run_id), None) if run_id is not None else d["runs"][-1]
        if not run:
            return []
        out = [r for r in run["rels"] if _misfit(tr.get(r) or {})]
        if out:
            run["rels"] = [r for r in run["rels"] if r not in out]
            run.setdefault("dropped", []).extend(out)
            _write(d)
    if out:
        with train._LOCK:
            t = train._read()
            for r in out:
                x = (t.get("songs") or {}).get(r)
                if x and x.get("test") == run["id"]:
                    x.pop("test", None)
            train._write(t)
    return out


def _candidates(tray: list, taken: set, md_only: bool = True) -> list:
    """Songs the scan has been through, with stems, never set (Andy 04:11 Dec 18: none of his set songs), with a beat,
    never in a run."""
    T = train._read()["songs"]
    try:
        answered = set(E.answer_key())
    except Exception:  # noqa: BLE001
        answered = set()
    out = []
    for x in tray:
        r = x.get("rel") or ""
        if (x.get("st") != "done" or x.get("reviewed") or x.get("pile") == "nobeat" or r in taken or r in answered or _misfit(x)
                or (T.get(r) or {}).get("confirmed_at") or (T.get(r) or {}).get("checked")  # checked anywhere: his answer already
                or "/Stems/" in r or r.startswith("@")
                or (md_only and not str(x.get("beats_by") or "").startswith("md"))):  # Andy 02:06 Dec 21: only songs md_beat_this heard
            # (a test that rescans its songs straight away re-tracks them with md_beat_this, so any song can go in)
            continue
        try:
            p = E.rel_to_path(r)
            if not E.song_status(p):
                continue  # no stems yet
            if E._his_work(r, E.mark_of(p) or {}, x, {}):  # Dec 21: set (confirmed/locked) in old tests, or his parts/fills
                continue
        except Exception:  # noqa: BLE001
            continue
        out.append(x)
    return out


def folder_of(rel: str) -> str:
    """The genre folder a song sits in: the first folder under Music Stems."""
    return rel.split("/", 1)[0] if "/" in rel else ""


def _tempo_band(x: dict) -> str:
    """Slow / mid / fast from the BPM in the file name (slow songs are named at half-time)."""
    try:
        bpm = float(E.name_bpm(E.rel_to_path(x["rel"])) or 0)
    except Exception:  # noqa: BLE001
        bpm = 0.0
    return "?" if not bpm else "slow" if bpm < 95 else "mid" if bpm < 120 else "fast"


def _mix(items: list, n: int) -> list:
    """Up to n of items, taking turns across kinds (how it opens + feel + tempo band), in a fixed shuffled order."""
    import hashlib
    import earn
    by: dict[str, list] = {}
    for x in sorted(items, key=lambda x: hashlib.sha1(x["rel"].encode()).hexdigest()):
        try:
            k = earn.kind_of(x)
        except Exception:  # noqa: BLE001
            k = "other"
        by.setdefault(f"{k}|{_tempo_band(x)}", []).append(x)
    qs = sorted(by.values(), key=lambda q: -len(q))
    out, i = [], 0
    while len(out) < n and any(i < len(q) for q in qs):
        for q in qs:
            if i < len(q) and len(out) < n:
                out.append(q[i])
        i += 1
    return out


def intro_lead(x: dict, _logs: dict | None = None) -> float | None:
    """Beats of music before Scan's Bar 1 guess (Andy 00:51 UTC Dec 27, "a check test for songs the scan thinks are
    intros"): from the first sound of any stem (Drums, Tonal or Vocals, as Scan heard it) to Scan's parked Bar 1,
    counted on Scan's own beats (pickup.lead_beats). None when Scan has no guess or never heard the stems' starts.
    Reads only what Scan saved: the song's marks, its notebook grid and the folder's warp-stems log."""
    import pickup
    try:
        p = E.rel_to_path(x["rel"])
        m = E.mark_of(p) or {}
        if m.get("confirmed") or m.get("drop") is None:
            return None
        logs = _logs if _logs is not None else {}
        key = str(p.parent)
        if key not in logs:
            logs[key] = {e["stem"]: e for e in E._read(E._aps().undo_dir(p.parent) / "warp-stems.json", [])}
        log = logs[key]
        firsts = []
        for typ in ("drm", "ton", "vox"):
            f = E.stem_path(p, typ)
            t = (log.get(f.name) or {}).get("first_sound") if f and "Silent stems" not in str(f.parent) else None
            if t is not None:
                firsts.append(float(t))
        g = E._nb().grid(p)
        if not firsts or g is None:
            return None
        return pickup.lead_beats(min(firsts), float(m["drop"]), g[0])
    except Exception:  # noqa: BLE001
        return None


def pick(n: int = RUN_SIZE, md_only: bool = True, kind: str | None = None) -> list:
    """The next test (Andy 04:11 Dec 18, "Spread across your folders"): n songs shared out evenly across the genre
    folders (a folder with fewer songs gives all it has and the rest go to the others), and within each folder a mix
    of how songs open, their feel and their tempo. Not "least sure first" any more: the test should look like the
    library he samples from, so every new AI model is judged fairly."""
    tray = E.tray()
    taken = {r for run in _read()["runs"] for r in run["rels"]}
    by: dict[str, list] = {}
    cands = _candidates(tray, taken, md_only)
    if kind == "intro":  # Andy 00:51 UTC Dec 27: only songs where Scan hears an Intro (more than a pickup before its Bar 1)
        import pickup
        logs: dict = {}
        cands = [x for x in cands if (intro_lead(x, logs) or 0) > pickup.longest()]
    for x in cands:
        by.setdefault(folder_of(x["rel"]), []).append(x)
    if not by:
        return []
    share = {f: 0 for f in by}
    left = min(n, sum(len(v) for v in by.values()))
    while left > 0:  # deal one place at a time to folders that still have songs
        for f in sorted(by, key=lambda f: (share[f], f)):
            if left and share[f] < len(by[f]):
                share[f] += 1
                left -= 1
    out = []
    for f in sorted(by):
        out += [x["rel"] for x in _mix(by[f], share[f])]
    return out


BEATS_NAME = "Beats + Bar 1 test"
BEATS_FOR = ("Scores Scan's tempo, feel, warp markers and Bar 1 on songs scanned fresh, so its beat guesses are kept "
             "(Andy 03:03 Dec 20).")


INTRO_FOR = "Songs where Scan hears more than 4 beats of music before its Bar 1, for learning where you put Bar 1 after an intro."


def list_run(rels: list, name: str, what: str = "", parts: bool = False, behind: int | None = None) -> dict:
    """A round of exactly these songs at the front of the Check test (Andy 10:16 UTC Dec 28: 8 no-drum songs he hasn't
    touched). They open like any test song, with Scan's tempo, Bar 1 and Q's grid, and nothing is written on them until he
    saves. Songs he has worked on, or that are in a round already, are refused.
    parts: Check asks each song's Parts too, right after Bar 1 (Andy 22:46 UTC Dec 28, songs with no singing).
    behind: a round's id; the new one comes after it in Check instead of first."""
    rels = list(dict.fromkeys(rels))
    T, bad = train._read()["songs"], []
    with _LOCK:
        d = _read()
        taken = {r for run in d["runs"] for r in run["rels"]}
        for r in rels:
            import hiswork
            m = E.mark_of(E.rel_to_path(r)) if _here(r) else None
            if m is None or r in taken or r in T or hiswork.Work(m, None).keeps:
                bad.append(r)
        if bad or not rels:
            raise ValueError("not a fresh song on the drive: " + "; ".join(bad) if bad else "no songs")
        rid = max([r["id"] for r in d["runs"]] or [0]) + 1
        run = {"id": rid, "name": _free_name(d, name), "for": what, "made": time.strftime("%Y-%m-%d %H:%M"), "rels": rels}
        if parts:
            run["asks"] = "parts"
        at = next((i for i, r in enumerate(d["runs"]) if r["id"] == behind), len(d["runs"]))  # Check walks the last one first
        d["runs"].insert(at, run)
        _write(d)
    _tag(rels, rid)
    return {"id": rid, "rels": rels}


def next_run(n: int = RUN_SIZE, name: str | None = None, what: str | None = None, scan: bool = False,
             kind: str | None = None) -> dict:
    """Make the next run. Andy 04:11 Dec 18: a fresh test may start while an older one is unfinished (Test Mixed 4);
    the newest unfinished run is the current one, and the older one keeps what was done.
    scan: rescan its songs straight away with today's Scan (Andy 03:03 Dec 20, "New test": songs scanned before Dec 19
    kept no tempo / feel / warp-marker guesses, so their Beats can't score). The rescan has an undo, like any rescan."""
    rels = pick(int(n), md_only=not scan, kind=kind)  # a test rescanned straight away re-tracks its songs with md_beat_this, so any song can go in
    if not rels:
        raise ValueError("No intro songs left to add: none of the unchecked songs has more than 4 beats before Scan's Bar 1."
                         if kind == "intro" else "No songs left to test: every scanned song is set or already in a run.")
    with _LOCK:
        d = _read()
        rid = max([r["id"] for r in d["runs"]] or [0]) + 1
        run = {"id": rid, "name": _free_name(d, name or AI_NAME), "for": what or (INTRO_FOR if kind == "intro" else AI_FOR),
               "made": time.strftime("%Y-%m-%d %H:%M"), "rels": rels}
        if kind:
            run["pick"] = kind
        d["runs"].append(run)
        _write(d)
    _tag(rels, rid)
    if scan:
        E.start_batch(E.last_answers(), rels, True)
    return view()
