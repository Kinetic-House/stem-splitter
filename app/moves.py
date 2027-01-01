"""One move diary (architecture review Dec 24 2026, idea 5; Andy "Let's explore idea 5" + "Can we also give each
song its own history?", card 06:05 UTC: one timeline). Every time the app moves or renames a song's files (filing a
download, setting a spare copy aside, the [Key BPM] name after Scan, the (ful) name at export) it writes one line
here, so a song can be followed through all its names, and Undo puts back the song's files from wherever they are
now, not from where they were when the step happened.

A line: {"n": line number, "at": time, "op": one step for one song, "kind": filed | set aside | named | ful | undone,
"a": old path, "b": new path, "song": True for the full song (its stems and .asd ride along under the same op),
"got": the download's own time (filed only), "orig": where the original went when a FLAC copy was made (filed only),
"of": the op an "undone" line took back}. Old steps from before the diary keep their own undo files (filing.undo
follows the song through later names by asking where() here).
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from pathlib import Path

import engine as E

_LOCK = threading.RLock()


def diary() -> Path:
    return E.STATE / "moves.jsonl"
WORD = {"filed": "Filed", "set aside": "Set aside", "named": "Renamed", "ful": "Renamed at export", "undone": "Put back"}


def new_op(kind: str) -> str:
    return f"{kind.replace(' ', '-')}:{time.strftime('%Y%m%d-%H%M%S')}:{uuid.uuid4().hex[:6]}"


def note(op: str, kind: str, a, b, song: bool = True, **more):
    """Write one move. Never fails the move itself: a diary that can't be written only loses history."""
    row = {"at": round(time.time(), 3), "op": op, "kind": kind, "a": str(a), "b": str(b), "song": bool(song)}
    row.update({k: (str(v) if isinstance(v, Path) else v) for k, v in more.items() if v is not None})
    try:
        with _LOCK:
            diary().parent.mkdir(parents=True, exist_ok=True)
            with diary().open("a") as f:
                f.write(json.dumps(row) + "\n")
    except OSError as e:
        E._log(f"move diary: not written ({e})")


def lines() -> list:
    out = []
    with _LOCK:
        try:
            text = diary().read_text()
        except OSError:
            return out
    for i, ln in enumerate(text.splitlines()):
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        r["n"] = i
        out.append(r)
    return out


def where(path, rows: list | None = None) -> Path:
    """Where a file the app moved is now: follows it through every later move."""
    rows = lines() if rows is None else rows
    p, pos = str(path), -1
    while True:
        nxt = next((r for r in rows if r["n"] > pos and r["a"] == p), None)
        if not nxt:
            return Path(p)
        p, pos = nxt["b"], nxt["n"]


def chain(song: Path, rows: list | None = None) -> list:
    """The full song's own moves, oldest first, walking back from its name now."""
    rows = lines() if rows is None else rows
    out, p, pos = [], str(song), len(rows) and rows[-1]["n"] + 1
    while True:
        hit = next((r for r in reversed(rows) if r["n"] < pos and r.get("song") and r["b"] == p), None)
        if not hit:
            return out[::-1]
        out.append(hit)
        p, pos = hit["a"], hit["n"]


def _undone(rows: list) -> set:
    return {r.get("of") for r in rows if r["kind"] == "undone"}


def _place(p: str) -> str:
    """'2020's › Electronic › BVNQUET › Singles' for a library path (app/layout.py reads it), the download folder's
    own words otherwise."""
    path = Path(p)
    try:
        rel = path.relative_to(E.ROOT)
    except ValueError:
        return " › ".join(path.parent.parts[-3:])
    import layout as L
    w = L.where(rel)
    got = [w[k] for k in ("era", "genre", "artist", "album") if w.get(k)]
    return " › ".join(got if w.get("era") else rel.parent.parts) or "the library"


def _why_not(r: dict, rows: list) -> str | None:
    """Why this step of a song can't be taken back, or None."""
    cur = where(r["b"], rows)
    if not cur.exists():
        return "its file isn't where the app left it"
    if r["kind"] == "filed":
        if not r.get("song"):
            return None
        if [f for f in E._song_files(cur) if f.suffix.lower() in (".flac", ".wav") and f != cur]:
            return "it's split already, so its stems would be left behind"
        if E.mark_of(cur).get("confirmed"):
            return "it's set, so it stays in the library"
    if Path(r["a"]).exists():
        return f"something else is called {Path(r['a']).name} now"
    return None


def timeline(rel: str) -> dict:
    """Andy card 06:05 UTC Dec 24 (one timeline): the song's whole life, newest first: downloaded, filed, split,
    scanned and every edit (the notebook's versions), renamed, set, exported. Lines that can be taken back say how:
    "back" (a saved version, Go back) or "undo" (a move of its files)."""
    song = E.rel_to_path(rel)
    rows = lines()
    gone = _undone(rows)
    out = []
    ch = chain(song, rows)
    newest_open = next((r["op"] for r in reversed(ch) if r["kind"] != "undone" and r["op"] not in gone), None)
    for r in ch:
        name = Path(r["b"]).stem
        if r["kind"] == "filed":
            if r.get("got"):
                out.append({"at": float(r["got"]), "who": "File", "what": f"Downloaded · {_place(r['a'])}"})
            what = f"Filed in {_place(r['b'])}" + (" (a FLAC copy; the original is kept)" if r.get("orig") else "")
        elif r["kind"] == "undone":
            what = f"Put back as “{name}”"
        elif r["kind"] == "set aside":
            what = "Set aside: a better copy came"
        else:
            what = f"{WORD.get(r['kind'], 'Moved')} to “{name}”"
        row = {"at": float(r["at"]), "who": "File", "what": what, "op": r["op"]}
        if r["kind"] != "undone":
            if r["op"] in gone:
                row["undone"] = True
            else:
                why = _why_not(r, rows) if r["op"] == newest_open or r["kind"] == "filed" else None
                row.update({"undo": not why, "why": why} if why else {"undo": True})
        out.append(row)
    stems = [f for f in E._song_files(song) if f.suffix.lower() in (".flac", ".wav") and f != song] if song.exists() else []
    if stems:
        names = {"drm": "drums", "ton": "tonal", "vox": "vocals", "bas": "bass", "fill": "fills"}
        kinds = []
        for f in stems:
            t = f.stem.rsplit("(", 1)[-1].rstrip(")")
            if t != "ful" and names.get(t, t) not in kinds:
                kinds.append(names.get(t, t))
        at = min(f.stat().st_mtime for f in stems)
        out.append({"at": at, "who": "File", "what": "Split into " + ", ".join(kinds) if kinds else "Split"})
    try:
        import rack as RK
        for x in RK.sent():
            if x.get("rel") == rel:
                out.append({"at": float(x.get("at") or 0), "who": "File", "what": "Sent to Live (rack)",
                            "uid": f"sent:{x['path']}" if Path(x["path"]).exists() else None})
    except Exception:  # noqa: BLE001  a song's racks are a nice-to-have here
        pass
    h = E.song_history(rel)
    for r in h["rows"]:
        try:
            at = time.mktime(time.strptime(str(r["at"])[:19], "%Y-%m-%d %H:%M:%S"))
        except (TypeError, ValueError):
            at = 0.0
        out.append({"at": at, "who": {"andy": "You", "learner": "Teach Scan"}.get(r["by"], "Scan" if r["by"] == "app" else r["by"]),
                    "what": ", ".join(r.get("what") or []) or "changed", "i": r["i"], "now": r["i"] == h["now"]})
    out.sort(key=lambda x: -x["at"])
    return {"rel": rel, "rows": out[:80], "now": h["now"]}


def _put(cur: Path, to: Path, song: bool):
    """Move one file back. A library song moves through the app's own move path (marks, tray, lists follow)."""
    import placement as P
    to.parent.mkdir(parents=True, exist_ok=True)
    inside = E.ROOT in to.parents and E.ROOT in cur.parents
    if song and inside and cur.suffix.lower() != ".asd":
        if rename(cur, to, kind="undone", diary=False) is None:  # the diary is the record: no extra undo file
            raise ValueError(f"couldn't move {cur.name} back")
        return
    P.move_file(cur, to)
    if song:
        E._nb().moved(cur, to)


def _tidy(d: Path):
    """Folders a step made go when the undo leaves them with nothing in them."""
    import filing
    stop = (E.ROOT, filing.originals_dir(), E.app_home(), E.set_aside_dir())
    while d not in stop and E.app_home().parent in d.parents and d.exists() and not any(
            x for x in d.iterdir() if not x.name.startswith("._") and x.name != ".DS_Store"):
        for x in d.iterdir():
            x.unlink()
        d.rmdir()
        d = d.parent


def take_back(op: str, rows: list | None = None) -> dict:
    """Undo one step of one song (all its files), wherever they are now. Says why when it can't."""
    rows = lines() if rows is None else rows
    if op in _undone(rows):
        raise ValueError("Already undone")
    mine = [r for r in rows if r["op"] == op]
    if not mine:
        raise ValueError("no such step")
    for r in mine:
        why = _why_not(r, rows)
        if why and r.get("song"):
            raise ValueError(f"Can't undo: {why}")
    back = new_op("undone")
    first = None
    with E.LOCK:
        for r in sorted(mine, key=lambda r: (r.get("song", False), -r["n"])):  # stems and .asd first, the song last
            cur, to = where(r["b"], rows), Path(r["a"])
            if r.get("orig"):  # a FLAC copy was made from an MP3 etc.: the original comes back, the copy goes
                orig = where(r["orig"], rows)
                if orig.exists() and not to.exists():
                    to.parent.mkdir(parents=True, exist_ok=True)
                    import placement as P
                    P.move_file(orig, to)
                    E._nb().moved(cur, to)
                    cur.unlink(missing_ok=True)
                    note(back, "undone", cur, to, song=True, of=op)
                    _tidy(cur.parent), _tidy(orig.parent)
                    first = to
                continue
            if not cur.exists() or to.exists():
                continue
            _put(cur, to, r.get("song", False))
            note(back, "undone", cur, to, song=r.get("song", False), of=op)
            _tidy(cur.parent)
            if r.get("song"):
                first = to
    E._log(f"Put back: {Path(first).name if first else op}")
    out = {"ok": True, "said": f"Put back as {Path(first).stem}" if first else "Put back"}
    if first is not None:
        try:
            out["rel"] = E.path_to_rel(first)
        except ValueError:
            out["rel"] = None  # back out of the library (a download goes back to its folder)
    return out


def undo_song(rel: str, op: str) -> dict:
    """Undo a song's step from its timeline. Later steps of that song are taken back first, newest first, so an older
    step (Filed) comes back even after Scan renamed it."""
    rows = lines()
    gone = _undone(rows)
    ch = [r for r in chain(E.rel_to_path(rel), rows) if r["kind"] != "undone" and r["op"] not in gone]
    ops = list(dict.fromkeys(r["op"] for r in ch))
    if op not in ops:
        raise ValueError("no such step for this song")
    later = ops[ops.index(op):][::-1]
    for o in later:  # check the whole way back before moving anything
        for r in rows:
            if r["op"] == o and r.get("song"):
                why = _why_not(r, rows)
                if why:
                    raise ValueError(f"Can't undo: {why}")
    out = {}
    for o in later:
        out = take_back(o)
    return out


def ledger_names(folder: Path, pairs) -> None:
    """The stems' lines in the folder's record of .asd files the app wrote follow the stems' new names."""
    import json
    f, led = E._aps()._asd_ledger(folder)
    n = {str(a.relative_to(folder)): str(b.relative_to(folder)) for a, b in pairs}
    if any(k in led for k in n):
        f.write_text(json.dumps({n.get(k, k): v for k, v in led.items()}, indent=1))


def rename(song: Path, new: Path, kind: str = "ful", op: str | None = None, undo: Path | None = None, diary: bool = True) -> Path | None:
    """THE way the app renames or moves a library song (Dec 24 architecture review idea 6): the files (song + .asd),
    then the move diary line (the one record of the rename, which History and Undo follow), then every store that keys
    the song by its path catches up: notebook index, .asd ledger, renamed.json, run list, teach list, groups, the
    parts AI's answer and other beat finders' beats (relfiles.py), Check progress and test runs. undo: an older step's own undo file that also wants the pair (export, key names); the
    diary needs none. diary=False only when the diary itself is putting a song back (take_back)."""
    if new.exists() or not song.exists():
        E._log(f"skip (name taken or gone): {new.name}")
        return None
    with E.LOCK:
        import json
        aps = E._aps()
        song.rename(new)
        moved = [[str(song), str(new)]]
        a, b = song.with_name(song.name + ".asd"), new.with_name(new.name + ".asd")
        if a.exists():
            a.rename(b); moved.append([str(a), str(b)])
        if undo is not None:
            log = E._read(undo, []); log += moved; E._write(undo, log)
        if diary:
            op = op or new_op(kind)
            for a2, b2 in moved:
                note(op, kind, a2, b2, song=not a2.endswith(".asd"))
        E._nb().moved(song, new)  # marks and grid live in the notebook, found by sound: only the index moves
        # the record of the .asd files the app wrote is kept per folder: a song that changes folder takes its own and its stems'
        # lines along, or the app takes its own warps for ones saved in Live (The Beach, Jan 1 2027)
        lf, led = aps._asd_ledger(song.parent)
        b0, b1 = E.base_name(song), E.base_name(new)
        mine = {k: new.name if k == song.name else k.replace(b0, b1, 1) for k in led
                if k == song.name or (new.parent != song.parent and Path(k).name.startswith(b0 + " ("))}
        if mine:
            lf2, led2 = (lf, led) if new.parent == song.parent else aps._asd_ledger(new.parent)
            for k, k2 in mine.items():
                led2[k2] = led.pop(k)
            lf2.parent.mkdir(parents=True, exist_ok=True)
            lf.write_text(json.dumps(led, indent=1))
            lf2.write_text(json.dumps(led2, indent=1))
        rn = E.renamed()
        if str(song) in rn:
            rn[str(new)] = rn.pop(str(song)); E._write(E.STATE / "renamed.json", rn)
        old_rel, new_rel = E.path_to_rel(song), E.path_to_rel(new)
        t = E.tray()
        for x in t:
            if x["rel"] == old_rel:
                x["rel"], x["name"] = new_rel, new.name
        E._save_tray(t)
        st = E.settings()
        if str(song) in (st.get("teach") or []):
            E.save_settings({"teach": [str(new) if p == str(song) else p for p in st["teach"]]})
        g = E._read(E.STATE / "groups.json", {})
        for v in g.values():
            if old_rel in v.get("songs", {}):
                v["songs"][new_rel] = v["songs"].pop(old_rel)
            for gg in (v.get("groups") or {}).values():
                gg["recommend"] = [new_rel if r == old_rel else r for r in gg.get("recommend", [])]
        E._write(E.STATE / "groups.json", g)
        import relfiles
        relfiles.moved(old_rel, new_rel)
    import testruns
    import train
    train.rename(old_rel, new_rel)  # the song's Learn progress and its test-run place follow the new name
    testruns.rename(old_rel, new_rel)
    return new
