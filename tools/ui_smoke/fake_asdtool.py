#!/usr/bin/env python3
"""A pretend asdtool for the sandbox (ASDTOOL=this file): "write" keeps the job as plain JSON in the .asd, "read" gives it
back, so a test can save a song's warp and open it again. The files are not Live's; never point the app at this."""
import json
import sys
from pathlib import Path

cmd, arg = sys.argv[1], (sys.argv[2:] or [""])[0]
if cmd == "write":
    j = json.loads(Path(arg).read_text())
    keep = {k: j.get(k) for k in ("markers", "mode", "clip_start_beat", "clip_end_beat", "loop_on")}
    Path(j["out"]).write_text(json.dumps(keep))
    out = {"ok": True}
elif cmd == "read":
    j = json.loads(Path(arg).read_text())
    out = {"ok": True, "default_clip_saved": True, "markers": j["markers"], "warp": {"Mode": j["mode"]},
           "clip": {"LoopStart": j["clip_start_beat"], "LoopEnd": j["clip_end_beat"], "LoopOn": bool(j["loop_on"])}}
else:
    out = {"ok": True, "keywords": [], "entries": []}
print(json.dumps(out))
