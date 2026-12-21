"""One Undo list (Andy's card 17:22 Dec 20, thread "Find what in the app could be unified": "One Undo list in the
footer"). Every app-wide thing that can be taken back is listed here, newest first, and stays until it is undone,
instead of an Undo button that vanished from the footer after a few seconds. Nothing new is stored to make an entry:
each kind already keeps its own undo file, and this module reads those files and calls each kind's own undo.

Kinds: deleted songs (engine.remove_songs), Rescan this folder (engine.rescan_start), Teach Scan lessons
(learner), racks sent to Live (rack), export renames (export), a reset of Scan's numbers (earn.reset) and
Set-all songs sent back to Check (engine.easy_redo). Undone entries stay in the list, greyed, so he can see it worked.
A song's own versions are not here: the page lists them from /api/song/history and Go back uses the version.
"""
from __future__ import annotations

import re
import time
from pathlib import Path

import engine as E

DONE = E.STATE / "undo-done.json"  # ids undone through this list where the kind's own file doesn't say so
KEEP_DAYS = 30
MAX = 40


def _stamp_t(stamp: str) -> float:
    try:
        return time.mktime(time.strptime(stamp[:15], "%Y%m%d-%H%M%S"))
    except ValueError:
        return 0.0


def _pl(n: int, w: str) -> str:
    return f"{n} {w}{'' if n == 1 else 's'}"


def _folder(rels: list) -> str:
    """The folder these songs share, by its own name ('R&B'), or '' when they span the library."""
    parts = [Path(r).parent.parts for r in rels if r]
    if not parts:
        return ""
    common = []
    for xs in zip(*parts):
        if len(set(xs)) != 1:
            break
        common.append(xs[0])
    return common[-1] if common else ""


def _song(rel: str) -> str:
    return Path(rel).stem


def _removed() -> list:
    d = E.STATE / "removed"
    out = []
    for f in list(d.glob("removed-*.json")) + list(d.glob("removed-*.json.undone")) if d.exists() else []:
        m = re.match(r"removed-([0-9-]+)\.json(\.undone)?$", f.name)
        if not m:
            continue
        log = E._read(f, {}) or {}
        songs = [x.get("rel", "") for x in log.get("songs") or []]
        what = f"Deleted {_song(songs[0])}" if len(songs) == 1 else f"Deleted {_pl(len(songs), 'song')}"
        out.append({"id": f"remove:{m.group(1)}", "kind": "remove", "at": _stamp_t(m.group(1)), "what": what + " (to the Trash)",
                    "undone": bool(m.group(2)), "how": "The files come back out of the Trash, with their tests and answers."})
    return out


def _rescans() -> list:
    out = []
    fs = [(f, False) for f in (E.STATE / "undo" / E.RESCAN_UNDO).glob("*/songs.json")]
    fs += [(f, True) for f in (E.app_home() / "Undo" / E.MD_REDO_UNDO).glob("*/songs.json")]  # the overnight redo
    for f, redo in fs:
        stamp = f.parent.name
        back = E._read(f, []) or []
        rels = [b.get("rel", "") for b in back]
        fo = _folder(rels)
        out.append({"id": f"rescan:{stamp}", "kind": "rescan", "at": _stamp_t(stamp),
                    "what": (f"Redo with the newer Beat This ({_pl(len(rels), 'song')})" if redo
                             else f"Rescan{' ' + fo if fo else ''} ({_pl(len(rels), 'song')})"),
                    "how": "Every song of that rescan goes back as it was: grid, warp and markers."})
    return out


def _lessons() -> list:
    import learner
    out = []
    for ls in learner.lessons():
        if not ls.get("applied") or not (ls.get("use") or ls.get("changed")):
            continue  # a lesson that changed nothing has nothing to take back
        try:
            at = time.mktime(time.strptime(ls["at"], "%Y-%m-%d %H:%M:%S"))
        except (KeyError, ValueError):
            at = 0.0
        n = ls.get("changed") or 0
        out.append({"id": f"lesson:{ls['id']}", "kind": "lesson", "at": at, "undone": bool(ls.get("undone")),
                    "what": f"Teach Scan lesson {ls['id']}" + (f" ({_pl(n, 'song')} moved)" if n else ""),
                    "how": "Scan goes back to its old numbers" + (", and the songs it moved go back unless you changed them since." if n else ".")})
    return out


def _sent() -> list:
    import rack as RK
    out = []
    for x in RK.sent()[-20:]:
        if not Path(x["path"]).exists():
            continue
        out.append({"id": f"sent:{x['path']}", "kind": "sent", "at": float(x.get("at") or 0),
                    "what": f"Sent {_song(x['rel'])} to Live", "how": "Its rack comes back out of Live's folder. The song stays set."})
    return out


def _exports() -> list:
    d = E.STATE / "exports"
    out = []
    for f in list(d.glob("export-*.json")) + list(d.glob("export-*.undone")) if d.exists() else []:
        m = re.match(r"export-(\d{8}-\d{6})\.(json|undone)$", f.name)
        if not m:
            continue
        moves = E._read(f, []) or []
        ful = E._read(d / f"export-{m.group(1)}-ful.{m.group(2)}", []) or []
        n = len(moves) + len(ful)
        if not n:
            continue
        out.append({"id": f"export:{m.group(1)}", "kind": "export", "at": _stamp_t(m.group(1)),
                    "what": f"Export renamed {_pl(n, 'file')}", "undone": m.group(2) == "undone", "how": "Stems, .asd and (ful) names go back to how they were."})
    return out


def _resets() -> list:
    import earn
    out = []
    for f in earn.UNDO_DIR.glob("*.json") if earn.UNDO_DIR.exists() else []:
        u = E._read(f, {}) or {}
        out.append({"id": f"reset:{f.stem}", "kind": "reset", "at": _stamp_t(f.stem),
                    "what": f"Reset Scan's {u.get('marker', '')} numbers for {str(u.get('kind', '')).split('|')[0] or 'a song type'}",
                    "how": "Scan's numbers and score for it come back."})
    return out


def _easy() -> list:
    d = E.STATE / "undo" / "easy-redo"
    out = []
    for f in d.glob("*.json") if d.exists() else []:
        rels = E._read(f, []) or []
        if rels:
            out.append({"id": f"easy:{f.stem}", "kind": "easy", "at": _stamp_t(f.stem),
                        "what": f"{_pl(len(rels), 'Set-all song')} back in Check", "how": "Those songs go back to set."})
    return out


SOURCES = (_removed, _rescans, _lessons, _sent, _exports, _resets, _easy)


def items() -> list:
    """Everything app-wide that can be taken back, newest first (the last 30 days, at most 40)."""
    done = set(E._read(DONE, []) or [])
    rows = []
    for src in SOURCES:
        try:
            rows += src()
        except Exception as e:  # noqa: BLE001  one broken kind must not hide the others
            E._log(f"undo list: {src.__name__} skipped ({e})")
    old = time.time() - KEEP_DAYS * 86400
    rows = [dict(r, undone=bool(r.get("undone") or r["id"] in done)) for r in rows if r["at"] >= old]
    rows.sort(key=lambda r: -r["at"])
    return rows[:MAX]


def undo(item_id: str) -> dict:
    """Take one entry back with its kind's own undo, then mark it undone."""
    kind, _, ref = str(item_id).partition(":")
    if not ref:
        raise ValueError("unknown undo")
    if any(r["id"] == item_id and r["undone"] for r in items()):
        raise ValueError("Already undone")
    if kind == "remove":
        r = E.undo_remove(ref)
        said = f"Put back {_pl(r.get('songs', 0), 'song')}" + (f" ({_pl(r['missing'], 'file')} no longer in the Trash)" if r.get("missing") else "")
    elif kind == "rescan":
        r = E.undo_rescan(ref)
        said = f"Put back {_pl(r.get('n', 0), 'song')} as they were before the rescan"
    elif kind == "lesson":
        import learner
        r = learner.undo(int(ref))
        said = "Lesson undone" + (f": {_pl(r['back'], 'song')} put back" if r.get("back") else "") + (f", {r['left']} left as you changed {'it' if r['left'] == 1 else 'them'}" if r.get("left") else "")
    elif kind == "sent":
        import rack as RK
        r = RK.undo_sent(ref)
        said = f"{_song(r['rel'])}: rack taken back out of Live's folder"
    elif kind == "export":
        import export
        r = export.undo_export(ref)
        said = f"Put back {_pl(int(r.get('files', 0)) + int(r.get('full_songs', 0)), 'name')}"
    elif kind == "reset":
        import earn
        r = earn.reset_undo(ref)
        if r.get("error"):
            raise ValueError(r["error"])
        said = "Scan's numbers put back"
    elif kind == "easy":
        r = E.easy_redo(undo=ref)
        said = f"Put {_pl(r.get('n', 0), 'song')} back as set"
    else:
        raise ValueError("unknown undo")
    done = [x for x in (E._read(DONE, []) or []) if isinstance(x, str)]
    if item_id not in done:
        E._write(DONE, (done + [item_id])[-500:])
    E._log(f"Undo list: {said}")
    return {"ok": True, "said": said}
