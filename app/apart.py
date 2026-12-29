"""The server's own listening runs in a helper process (Dec 28 2026: Andy's Mac froze; its low-memory report from an hour
earlier showed this server at 13.8 GB of 16; a reading 40 minutes after the restart: 5.4 GB of graphics memory held by torch after
20 minutes of opening songs, and `ps` showed only 1 GB of it).

Most listening already runs in worker processes that are replaced after a few songs. A few steps still ran inside the
server when a song was opened: the chord model (torch on the Mac's GPU, 5 models), the vocal and drum lanes, and the beat
tracker for a song without a grid. What those libraries keep is never handed back while the process lives, and the server
lives for days. Here they run in ONE helper that ends after TASKS calls or MAX_MB, or once nobody has asked for IDLE seconds, so its
memory goes back to the Mac.

call(name, *args) runs "module.function". Only the running server uses the helper (server.py sets ON); tools, tests and
the workers themselves run it in place, as before.

watch() also writes the server's memory to the log each time it passes another GB, with what the page last asked for, so
if it still grows the log says where."""
from __future__ import annotations

import collections
import importlib
import os
import sys
import threading
import time

import engine as E

ON = False
TASKS, IDLE, LIMIT_S, MAX_MB = 8, 180, 600, 2500
SMALL = {"chords.lv_span"}  # a few seconds of sound: doesn't count as a song (MAX_MB still ends the helper)
LAST: collections.deque = collections.deque(maxlen=8)  # the page's last requests (server.py)
_EX: dict = {"ex": None, "n": 0, "busy": 0, "at": 0.0, "mb": 0}
_LOCK = threading.Lock()


def _run(name: str, args: tuple):
    mod, fn = name.split(".")
    return getattr(importlib.import_module(mod), fn)(*args)


def _helped(name: str, args: tuple):
    """In the helper: the answer, and the memory it holds after giving back what torch keeps for the next song."""
    out = _run(name, args)
    torch = sys.modules.get("torch")
    if torch is not None:
        try:
            if torch.backends.mps.is_available():
                torch.mps.empty_cache()
        except Exception:  # noqa: BLE001  (memory only: the answer is right either way)
            pass
    return out, memory_mb() or 0


def _pool():
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    return ProcessPoolExecutor(1, mp_context=mp.get_context("spawn"), initializer=E._worker_init, initargs=(str(E.ROOT), str(E.STATE)))


def _take(small: bool = False):
    with _LOCK:
        if _EX["ex"] is None or _EX["n"] >= TASKS or _EX["mb"] > MAX_MB:
            old = _EX["ex"]
            _EX.update(ex=_pool(), n=0, mb=0)
            if old is not None:
                old.shutdown(wait=False)  # ends by itself once the song it is on is done
        _EX.update(n=_EX["n"] + (0 if small else 1), busy=_EX["busy"] + 1)
        return _EX["ex"]


def _drop(ex):
    with _LOCK:
        if _EX["ex"] is ex:
            _EX["ex"] = None
    E._stop_pool(ex)


def call(name: str, *args):
    if not ON:
        return _run(name, args)
    from concurrent.futures import CancelledError, TimeoutError as Late
    from concurrent.futures.process import BrokenProcessPool
    ex = _take(name in SMALL)
    try:
        out, mb = ex.submit(_helped, name, args).result(timeout=LIMIT_S)
        with _LOCK:
            if _EX["ex"] is ex:
                _EX["mb"] = mb
        return out
    except (BrokenProcessPool, CancelledError):
        _drop(ex)
        E._log(f"{name}: the listening helper stopped; listening in the app instead")
        return _run(name, args)
    except Late:
        _drop(ex)
        raise RuntimeError(f"{name} took over {LIMIT_S // 60} minutes") from None
    finally:
        with _LOCK:
            _EX.update(busy=_EX["busy"] - 1, at=time.time())


def rest(now: float | None = None) -> bool:
    """End the helper when nobody has asked for a while. True when it ended one."""
    with _LOCK:
        ex = _EX["ex"]
        if ex is None or _EX["busy"] or (now or time.time()) - _EX["at"] < IDLE:
            return False
        _EX["ex"] = None
    ex.shutdown(wait=False)
    return True


def memory_mb() -> int | None:
    """This process's memory as Activity Monitor counts it, graphics memory included (the resident size `ps` gives leaves
    that out: 1 GB shown, 7.5 GB used)."""
    try:
        if sys.platform == "darwin":
            import ctypes
            buf = (ctypes.c_uint64 * 64)()  # rusage_info_v0: a 16-byte id, then 8-byte counts; the 8th is phys_footprint
            if ctypes.CDLL("/usr/lib/libproc.dylib").proc_pid_rusage(os.getpid(), 0, ctypes.byref(buf)):
                return None
            return buf[2 + 7] >> 20
        import resource
        with open("/proc/self/statm") as f:
            return int(f.read().split()[1]) * resource.getpagesize() >> 20
    except (OSError, ValueError, AttributeError):
        return None


def note(mb: int | None, said: int) -> int:
    """Log the server's memory when it passes another GB. Returns the GB said so far."""
    gb = (mb or 0) // 1024
    if gb > said:
        E._log(f"The app's server uses {mb / 1024:.1f} GB of memory. Last asked for: {', '.join(LAST)}")
    return max(gb, said) if mb is None or gb >= said - 1 else gb  # it came down by 2 GB: say it again if it climbs back


def watch(every: float = 30):
    def loop():
        said = 0
        while True:
            time.sleep(every)
            try:
                rest()
                said = note(memory_mb(), said)
            except Exception as e:  # noqa: BLE001
                E._log(f"Memory watch: {e}")
    threading.Thread(target=loop, daemon=True, name="memory-watch").start()
