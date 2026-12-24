"""Every long job, in the app or not, in one log (Andy's grill Dec 24 2026, thread "Design an overview button with a
slide-out"): the library health button's slide-out shows what is running now and the last jobs that finished.

The log is one small file, Stem App/Logs/jobs.json, so tools that run outside the app (catalog filing, the cloud
scan's Mac steps) report into the same place:

    import jobs
    with jobs.run("filing", "Filing Motown"):
        ...

The app's own job (engine.JOB: Scan, split, export, key checks) is watched by a thread (watch_app) that writes a
Finished line when it ends. A tool that dies without saying so is noticed by its process id and shown as stopped.
"""
from __future__ import annotations

import contextlib
import json
import os
import threading
import time
import uuid
from pathlib import Path

KEEP = 20   # finished jobs kept in the file
SHOW = 5    # finished jobs the slide-out shows (Andy's card 14:06 Dec 24)
_LOCK = threading.Lock()


def _file() -> Path:
    """Stem App/Logs/jobs.json, found the way engine.app_home does (without importing the app: modal_app.py and the
    tools report here too)."""
    if os.environ.get("STEMAPP_HOME"):
        home = Path(os.environ["STEMAPP_HOME"])
    else:
        home = Path(os.environ.get("STEMAPP_ROOT", "/Volumes/Andy 4TB/Music Stems")).parent / "Stem App"
    return home / "Logs" / "jobs.json"


def _read() -> dict:
    try:
        d = json.loads(_file().read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(d: dict) -> None:
    f = _file()
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_name(f".jobs-{os.getpid()}.tmp")
        tmp.write_text(json.dumps(d, indent=1))
        tmp.replace(f)
    except OSError:
        pass


def _change(fn) -> dict:
    with _LOCK:
        d = _read()
        d.setdefault("running", {})
        d.setdefault("finished", [])
        fn(d)
        d["finished"] = d["finished"][-KEEP:]
        _write(d)
        return d


def start(kind: str, label: str, total: int = 0, pid: int | None = None) -> str:
    """A job begins. kind: scan, split, export, filing, cloud, …; label: what Andy reads ("Filing Motown")."""
    jid = uuid.uuid4().hex[:10]
    row = {"kind": kind, "label": label, "start": time.time(), "pid": pid or os.getpid(), "done": 0, "total": total, "song": ""}
    _change(lambda d: d["running"].__setitem__(jid, row))
    return jid


def update(jid: str, done: int | None = None, total: int | None = None, song: str | None = None) -> None:
    def f(d):
        r = d["running"].get(jid)
        if r is None:
            return
        for k, v in (("done", done), ("total", total), ("song", song)):
            if v is not None:
                r[k] = v
    _change(f)


def finish(jid: str, error: str | None = None, n: int | None = None) -> None:
    def f(d):
        r = d["running"].pop(jid, None)
        if r is None:
            return
        d["finished"].append({"kind": r["kind"], "label": r["label"], "start": r["start"], "end": time.time(),
                              "n": r.get("done") if n is None else n, "error": error})
    _change(f)


def add_finished(kind: str, label: str, start_t: float, n: int | None = None, error: str | None = None) -> None:
    _change(lambda d: d["finished"].append({"kind": kind, "label": label, "start": start_t, "end": time.time(), "n": n, "error": error}))


@contextlib.contextmanager
def run(kind: str, label: str, total: int = 0):
    """with jobs.run("filing", "Filing Motown") as jid: … (jobs.update(jid, done=…) as it goes)"""
    jid = start(kind, label, total)
    try:
        yield jid
    except BaseException as e:  # noqa: BLE001
        finish(jid, error=("Stopped by you" if isinstance(e, KeyboardInterrupt) else f"{type(e).__name__}: {e}")[:160])
        raise
    finish(jid)


def stop(jid: str) -> dict:
    """The ✕ on a Running now line (Andy 14:57 Dec 24): the app's own job stops the way the footer's ✕ does; a tool
    outside the app gets Ctrl-C (SIGINT), so its `with jobs.run(...)` writes "Stopped" and it ends tidily."""
    import signal
    if jid == "app":
        import engine as E
        return E.stop_job()
    r = (_read().get("running") or {}).get(jid)
    if not r:
        return {"ok": False, "why": "that job already ended"}
    try:
        os.kill(int(r["pid"]), signal.SIGINT)
    except (OSError, ValueError, TypeError) as e:
        return {"ok": False, "why": f"couldn't stop it ({e})"}
    return {"ok": True}


def _alive(pid) -> bool:
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, ValueError, TypeError):
        return False


# ---------- the app's own job ----------
_APP = {"seen": False, "start": 0.0, "kind": "", "label": "", "total": 0, "done": 0}


def app_label(j: dict) -> str:
    """The same verbs as the footer (ui/tray.js jobLine)."""
    k, step = j.get("kind") or "", j.get("step") or ""
    if k == "export":
        return "Export"
    if k == "keys":
        return "Key check"
    if k == "group":
        return "Grouping"
    if k == "sections":
        return "Cutting loops"
    if any(w in step.lower() for w in ("split", "modal", "upload")):
        return "Split and scan"
    return "Scan"


def _app_tick() -> None:
    import engine as E
    j = E.job()
    if j.get("running"):
        if not _APP["seen"]:
            _APP.update(seen=True, start=time.time(), kind=j.get("kind") or "scan", label=app_label(j))
        elif _APP["label"] == "Scan" and app_label(j) == "Split and scan":
            _APP["label"] = "Split and scan"
        _APP.update(total=j.get("total") or 0, done=j.get("done") or 0)
    elif _APP["seen"]:
        err = j.get("error")
        stopped = any("Stopped." in ln for ln in (j.get("log") or [])[-3:])
        add_finished(_APP["kind"] or "scan", _APP["label"], _APP["start"], n=_APP["done"],
                     error=(err[:160] if err else "Stopped by you" if stopped else None))
        _APP.update(seen=False)


def watch_app(every: float = 2.0) -> None:
    def loop():
        while True:
            try:
                _app_tick()
            except Exception:  # noqa: BLE001
                pass
            time.sleep(every)
    threading.Thread(target=loop, name="jobs-watch", daemon=True).start()


def view() -> dict:
    """{running: [...], finished: [... newest first, SHOW of them]}. Tools whose process is gone move to Finished."""
    import engine as E
    d = _read()
    dead = [k for k, r in (d.get("running") or {}).items() if r.get("pid") != os.getpid() and not _alive(r.get("pid"))]
    if dead:
        def f(dd):
            for k in dead:
                r = dd["running"].pop(k, None)
                if r:
                    dd["finished"].append({"kind": r["kind"], "label": r["label"], "start": r["start"], "end": time.time(),
                                           "n": r.get("done"), "error": "Stopped unexpectedly"})
        d = _change(f)
    running = [dict(r, id=k) for k, r in (d.get("running") or {}).items()]
    j = E.job()
    if j.get("running"):
        running.insert(0, {"id": "app", "kind": j.get("kind") or "scan", "label": app_label(j), "start": _APP["start"] or None,
                           "done": j.get("done") or 0, "total": j.get("total") or 0, "song": j.get("song") or "", "step": j.get("step") or "",
                           "stopping": j.get("step") == "Stopping"})
    fin = sorted(d.get("finished") or [], key=lambda r: r.get("end") or 0, reverse=True)[:SHOW]
    return {"running": running, "finished": fin}
