"""Stem app: one local page for the whole pipeline (ADR 0067-0070).

  cd ~/Documents/Stem\\ Extractor/one-app
  ~/Documents/Stem\\ Extractor/warp/.venv/bin/python app/server.py
  then open http://localhost:8770

Environment: STEMAPP_ROOT (library, default /Volumes/Andy 4TB/Music Stems), STEMAPP_STATE (app state on the internal
disk), STEMAPP_MODAL (modal binary used for the split), STEMAPP_PORT (default 8770).
Only answers on 127.0.0.1, and every POST must carry the page's own X-Stem-App header, so other web pages can't
drive it."""
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine as E  # noqa: E402
import tuning as TU  # noqa: E402

PORT = int(os.environ.get("STEMAPP_PORT", "8770"))
HERE = Path(__file__).resolve().parent


_GONE = (ConnectionResetError, BrokenPipeError, ConnectionAbortedError)


class Server(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        """A request the page gave up on (it clicked on to the next song) is not an error. Those filled the log with
        650 tracebacks (2.5 MB) by Dec 15, hiding real errors; real ones are still printed."""
        if isinstance(sys.exc_info()[1], _GONE):
            return
        super().handle_error(request, client_address)


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _err(self, e, code=400):
        if isinstance(e, _GONE):  # the page moved on before the answer was sent: nothing to tell it
            return
        self._json({"error": f"{e}" if isinstance(e, (ValueError, RuntimeError)) else f"{type(e).__name__}: {e}"}, code)

    def do_GET(self):
        E._WHO.v = "app"
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path in ("/", "/index.html"):
                import parttypes
                b = (HERE / "index.html").read_bytes().replace(b'<script src="ui/icons.js">',  # the part-type table, before any screen reads it
                    b"<script>const PART_TYPES = " + json.dumps(parttypes.for_page()).encode() + b';</script>\n<script src="ui/icons.js">', 1)
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
            elif u.path.startswith("/ui/") and re.fullmatch(r"/ui/[a-z0-9_-]+\.(js|css)", u.path):  # the page's screens (idea 5)
                f = HERE / u.path[1:]
                if not f.is_file():
                    return self.send_error(404)
                b = f.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", ("text/javascript" if f.suffix == ".js" else "text/css") + "; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
            elif u.path == "/api/tree":
                self._json(E.tree())
            elif u.path == "/api/ls":
                self._json(E.ls(q.get("rel", "")))
            elif u.path == "/api/library":
                self._json(E.library(q.get("rel", "")))
            elif u.path == "/api/songs-under":
                self._json({"rels": E.songs_under(q.get("rel", ""))})
            elif u.path == "/api/tray":
                v = E.tray_version()
                if q.get("v") == str(v):  # the page already has this list (Dec 15: 3,001 rows, 2 MB, every 2 s)
                    self._json({"same": True, "v": v, "job": E.job(), "watch": E.watch_state()})
                else:
                    self._json({"tray": E.tray_view(), "v": v, "job": E.job(), "watch": E.watch_state()})
            elif u.path == "/api/tuning/overview":
                import earn
                import learner
                import scoreboard
                self._json({**earn.overview(q.get("prefix", "")), "board": scoreboard.overview(), "learner": learner.overview()})
            elif u.path == "/api/tests":  # the Tests tab: test runs, done counts, live scores
                import testruns
                self._json(testruns.view())
            elif u.path == "/api/train":  # the 4-step training (replaces To answer)
                import train
                self._json(train.view(q.get("prefix", "")))
            elif u.path == "/api/train/guess":
                import train
                self._json(train.guess(q["rel"], q.get("source", "adtof"), q.get("drums") == "1"))
            elif u.path == "/api/song/history":  # ADR 0089: every change to a song, newest first
                self._json(E.song_history(q["rel"]))
            elif u.path == "/api/song/version":  # one earlier version, to look at (locked)
                self._json(E.song_version(q["rel"], int(q["i"])))
            elif u.path == "/api/checksongs":
                self._json({"check": E.check_songs(q.get("folder", ""))})
            elif u.path == "/api/song":
                E.page_busy()
                self._json(E.song_info(q["rel"], compute_beats=q.get("fast") != "1"))
            elif u.path == "/api/settings":
                self._json(E.settings())
            elif u.path == "/api/tuning":  # the finders' numbers (ADR 0089: learned; no teaching songs any more)
                self._json({"params": TU.current(), "teach": []})
            elif u.path == "/api/easy-score":
                self._json(E.easy_score(q.get("prefix", "")))
            elif u.path == "/api/questions":
                import questions as QU
                self._json(QU.state(q.get("prefix", "")))
            elif u.path == "/api/question":
                import questions as QU
                self._json(QU.question(q["rel"], q.get("prefix")) or {})
            elif u.path == "/api/damaged.csv":
                b = E.damaged_csv().encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="damaged songs.csv"')
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
            elif u.path == "/audio":
                E.page_busy()
                self._audio(E.rel_to_path(q["rel"]))
            else:
                self.send_error(404)
        except Exception as e:  # noqa: BLE001
            self._err(e, 500)

    def _audio(self, p: Path):
        size = p.stat().st_size
        rng = self.headers.get("Range")
        a, b = 0, size - 1
        if rng:
            m = re.match(r"bytes=(\d*)-(\d*)", rng)
            if m:
                a = int(m[1]) if m[1] else 0
                b = int(m[2]) if m[2] else size - 1
        b = min(b, size - 1)
        self.send_response(206 if rng else 200)
        self.send_header("Content-Type", "audio/flac" if p.suffix.lower() == ".flac" else "audio/wav")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(b - a + 1))
        if rng:
            self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        self.end_headers()
        with open(p, "rb") as f:
            f.seek(a)
            left = b - a + 1
            while left > 0:
                chunk = f.read(min(1 << 16, left))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    return
                left -= len(chunk)

    def do_POST(self):
        if self.headers.get("X-Stem-App") != "1":
            return self.send_error(403)
        u = urlparse(self.path)
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except json.JSONDecodeError:
            return self._err(ValueError("bad request"))
        E._WHO.v = "andy"  # changes made from the page are Andy's (song notebooks keep who changed what)
        try:
            if u.path == "/api/tray/add":
                self._json({"tray": E.tray_add(body.get("rels", []))})
            elif u.path == "/api/songs/remove":  # Andy 07:12: song + stems out of the library (moved, with Undo)
                self._json(E.remove_songs(list(body.get("rels") or [])))
            elif u.path == "/api/songs/remove/undo":
                self._json(E.undo_remove(str(body["stamp"])))
            elif u.path == "/api/batch":
                fo, rels = (body.get("folder") or "").strip("/"), body.get("rels") or []
                if not fo or not rels or any(not r.startswith(fo + "/") for r in rels):  # Andy 05:23: only the folder open in the library runs
                    raise ValueError("Open the folder in the library first; Start only runs the open folder's songs")
                E.start_batch(body.get("answers", {}), rels, "all" if body.get("rescan") == "all" else bool(body.get("rescan")))
                self._json({"ok": True})
            elif u.path == "/api/rescan/plan":  # Andy 2026-12-16 08:07: right-click a folder > Rescan this folder
                self._json(dict(E.rescan_plan(body.get("prefix") or ""), last=E.rescan_last()))
            elif u.path == "/api/rescan/undo":
                self._json(E.undo_rescan(str(body.get("stamp") or "")))
            elif u.path == "/api/job/stop":
                self._json(E.stop_job())
            elif u.path == "/api/rack":  # Song rack (Andy 2026-12-16 v21): the song's pads + the Default + export settings
                import rack as RK
                out_ = RK.rack_of(body["rel"]) if body.get("rel") else {"default": RK.default_rack()}
                out_["export"] = RK.export_settings()
                if body.get("rel"):
                    out_["name"] = RK.rack_name(body["rel"])
                self._json(out_)
            elif u.path == "/api/rack/save":
                import rack as RK
                self._json(RK.save_rack(body.get("rel"), body.get("rack"), bool(body.get("default")), bool(body.get("reset"))))
            elif u.path == "/api/rack/names":  # the export tray: what each song's rack will be called
                import rack as RK
                names_ = {}
                for r_ in (body.get("rels") or [])[:60]:
                    try:
                        names_[r_] = RK.rack_name(r_)
                    except Exception:  # noqa: BLE001
                        names_[r_] = ""
                self._json({"names": names_})
            elif u.path == "/api/rack/export":  # racks are the app's only export now
                import rack as RK
                if E.JOB.get("running"):
                    raise RuntimeError("Wait for the scan to finish first")
                self._json(RK.export_racks(body.get("rels") or [], body.get("settings")))
            elif u.path == "/api/export":
                import export
                export.start_export(body.get("answers", {}), body.get("rels"))  # refuses without songs (the guard)
                self._json({"ok": True})
            elif u.path == "/api/export/preview":  # ADR 0082 item 11: 3 example names before anything is renamed
                import export
                plan = export.export_plan(body.get("rels") or [], body.get("answers") or {})
                ex = [p_ for p_ in plan if Path(p_["from"]).name != Path(p_["to"]).name][:3]
                out_ = {"examples": [{"from": Path(p_["from"]).name, "to": Path(p_["to"]).name} for p_ in ex]}
                if body.get("per_song"):  # Export batch (Andy 17:09): each song's drum file name, as it will be written
                    names_ = {}
                    for r_ in body.get("rels") or []:
                        st_ = Path(r_).stem
                        mine = [p_ for p_ in plan if Path(p_["from"]).name.startswith(st_)]
                        pick_ = next((p_ for p_ in mine if "(drm)" in Path(p_["from"]).name), mine[0] if mine else None)
                        if pick_:
                            names_[r_] = Path(pick_["to"]).name
                    out_["names"] = names_
                self._json(out_)
            elif u.path == "/api/undo-export-stamp":
                import export
                self._json(export.undo_export(body["stamp"]))
            elif u.path == "/api/undo-export":
                import export
                self._json({"restored": export.undo_last_export()})
            elif u.path == "/api/song/grid-undo":
                self._json(E.grid_undo(body["rel"]))
            elif u.path == "/api/song/save":
                ed = dict(body.get("edit") or {})
                lc = ed.pop("lane_cuts", None)  # the stem bars' starts wait for Set too (Andy 19:43 Dec 17)
                if lc:
                    import lanes
                    lanes.check_cuts(lc)  # a bad name refuses the whole save, before anything is written
                r = E.save_song(body["rel"], ed)
                if lc:
                    for k, v in lc.items():
                        lanes.set_cuts(body["rel"], k, v, bool(ed.get("draft")))
                self._json(r)
            elif u.path == "/api/settings":
                self._json(E.save_settings(body))
            elif u.path == "/api/preset":
                self._json(TU.preset_get(body.get("folder"), body.get("name")))
            elif u.path == "/api/preset/save":
                self._json(TU.preset_save(body.get("name") or "", body["params"], body.get("folder")))
            elif u.path == "/api/preset/saveas":
                self._json(TU.preset_save_as(body.get("new") or "", body.get("params") or {}, body.get("folder")))
            elif u.path == "/api/preset/use":
                self._json(TU.preset_use(body.get("name") or "", body["folder"]))
            elif u.path == "/api/preset/delete":
                self._json(TU.preset_delete(body.get("name") or "", body.get("folder")))
            elif u.path == "/api/preset/rerun":
                self._json(TU.preset_rerun(body.get("name") or "", body.get("folder") or ""))
            elif u.path == "/api/batch/preview":
                self._json(E.batch_preview(body.get("rels") or [], bool(body.get("rescan"))))
            elif u.path == "/api/song/lock":  # ADR 0089: the padlock is Confirm (closed = confirmed)
                out = E.set_lock(body["rel"], body.get("on", True), body.get("train"))
                if body.get("on", True):
                    import questions
                    try:
                        questions.answer_confirmed(body["rel"])
                    except Exception as e:  # noqa: BLE001
                        E._log(f"padlock: questions not answered ({e})")
                self._json(out)
            elif u.path == "/api/tests/next":  # the Tests tab: make the next test run
                import testruns
                self._json(testruns.next_run(int(body.get("n") or testruns.RUN_SIZE)))
            elif u.path.startswith("/api/train/"):  # the 4-step training
                import train
                act = u.path.rsplit("/", 1)[1]
                if act == "step":
                    self._json(train.set_step(body["rel"], int(body["step"]), body.get("done"), body.get("at")))
                elif act == "finish":
                    self._json(train.finish(body["rel"], body["how"]))
                elif act == "add":
                    self._json(train.add(body.get("rels") or [], bool(body.get("on", True)), body.get("why"), body.get("steps")))
                elif act == "groove":
                    self._json(train.save_groove(body["rel"], body.get("groove") or {}))
                elif act == "skip":  # Learn on rails: Skip asks why (ADR 0093)
                    self._json(train.skip(body["rel"], body.get("why") or "later", body.get("note")))
                elif act == "nodrums":
                    self._json(train.no_drums(body["rel"], bool(body.get("on", True))))
                elif act == "import":
                    self._json(train.import_lab(body.get("files")))
                elif act == "redo":  # Andy 02:03 Dec 15: later steps' guesses follow his earlier answers
                    self._json(train.redo(body["rel"], body))
                else:
                    self.send_error(404)
            elif u.path == "/api/song/version/use":  # ADR 0089: Use this version
                self._json(E.song_use_version(body["rel"], int(body["i"])))
            elif u.path == "/api/learner/start":  # ADR 0089: learn now (also starts by itself every 5 Confirms)
                import learner
                self._json(learner.start())
            elif u.path == "/api/learner/undo":  # ADR 0089: Undo this lesson
                import learner
                self._json(learner.undo(int(body["id"])))
            elif u.path == "/api/song/parts":
                self._json(E.song_parts(body["rel"], bool(body.get("again"))))
            elif u.path == "/api/song/chords":  # Andy 19:34 Dec 16: chords on each part (letters), keys the song uses
                self._json(E.song_chords(body["rel"]))
            elif u.path == "/api/song/lane":  # Andy 21:04 Dec 16: the Lane for the drum / vocal stem
                import lanes
                self._json(lanes.lane(body["rel"], body.get("stem") or "drm"))
            elif u.path == "/api/song/lane-fix":  # draft: true in Learn (Andy 21:55: drafts until the step is saved)
                import lanes
                dr = bool(body.get("draft"))
                if body.get("stem") == "drm":
                    self._json(lanes.set_drum(body["rel"], float(body["b0"]), body.get("name"), dr))
                else:
                    self._json(lanes.cycle_vocal(body["rel"], float(body["b0"]), dr))
            elif u.path == "/api/song/lane-cuts":  # Andy 07:19 Dec 17: a stem's own starts (drag/add/remove like Full)
                import lanes
                self._json(lanes.set_cuts(body["rel"], body["stem"], body.get("cuts"), bool(body.get("draft"))))
            elif u.path == "/api/song/lane-section":  # Enter on a section in a Lane step (Andy 21:35)
                import lanes
                self._json(lanes.section_done(body["rel"], body["stem"], float(body["b0"]), bool(body.get("draft", True))))
            elif u.path == "/api/song/lane-commit":  # the step is saved: drafts become his answers
                import lanes
                self._json(lanes.commit(body["rel"], body["stem"]))
            elif u.path == "/api/lanes/scores":  # Scores: a row per Lane (Andy 21:42)
                import lanes
                self._json(lanes.scores())
            elif u.path == "/api/song/lane-learn":  # Scores: a Lane's Learn button (keeps it only if it scores better)
                import lanes
                self._json(lanes.learn(body["lane"]))
            elif u.path == "/api/song/score":  # the selected song's score, top right (Andy 21:44-21:51)
                import lanes
                self._json(lanes.song_score(body["rel"], body.get("parts")))
            elif u.path == "/api/song/train":  # the library's lightbulb: this set song trains the app or not (Andy 22:04)
                self._json(E.set_train(body["rel"], bool(body.get("on", True))))
            elif u.path == "/api/song/chord-block":
                b1 = body.get("b1")
                self._json(E.set_chord_block(body["rel"], float(body["b0"]), body.get("chord"), None if b1 is None else float(b1), bool(body.get("draft"))))
            elif u.path == "/api/song/part-chords":  # Andy 19:38 Dec 16: right-click a part, type its chords
                self._json(E.set_part_chords(body["rel"], float(body["b"]), body.get("chords", "")))
            elif u.path == "/api/song/checked":
                self._json(E.set_checked(body["rel"], body.get("what", "fills"), body.get("on", True)))
            elif u.path == "/api/scoreboard/check":  # ADR 0087: Check now (its own process; writes nothing to songs)
                import scoreboard
                self._json(scoreboard.start_check())
            elif u.path == "/api/tuning/ask":
                import earn
                self._json(earn.ask_more(body.get("prefix", ""), body["kind"], body["marker"], int(body.get("n", 5))))
            elif u.path == "/api/tuning/reset":
                import earn
                self._json(earn.reset(body.get("prefix", ""), body["kind"], body["marker"]))
            elif u.path == "/api/tuning/undo":
                import earn
                self._json(earn.reset_undo(body["stamp"]))
            elif u.path == "/api/song/restart":
                self._json(E.set_restart(body["rel"], body.get("t")))
            elif u.path == "/api/scan-rows":
                self._json(E.scan_rows(body.get("rels", [])))
            elif u.path == "/api/cut/predict":
                self._json(E.cut_predict(body["rel"]))
            elif u.path == "/api/confirm-easy":
                self._json(E.confirm_easy(body.get("rels", [])))
            elif u.path == "/api/easy-redo":
                self._json(E.easy_redo(body.get("prefix", ""), bool(body.get("dry")), body.get("undo")))
            elif u.path.startswith("/api/questions/"):
                import questions as QU
                act, pre = u.path.rsplit("/", 1)[1], body.get("prefix", "")
                if act == "answer":
                    self._json(QU.answer(body["rel"], body["pick"], body.get("value"), body.get("prefix"), body.get("topic")))
                elif act == "confirm":  # Andy 08:25: Confirm counts as the answer to the song's open questions
                    self._json(QU.answer_confirmed(body["rel"], body.get("prefix"), bool(body.get("tempo_changed"))))
                elif act in ("use", "keep"):
                    self._json(getattr(QU, act)(pre, body["key"]))
                else:
                    self._json({"error": "unknown"})
            elif u.path == "/api/replace-saved":
                import bakeoff
                self._json(bakeoff.replace_unconfirmed(body.get("prefix") or None, only_off=True, rels=body.get("rels"),
                                                       sample=int(body.get("sample") or 0)))
            elif u.path == "/api/judge-piles":
                self._json(E.judge_piles(body.get("rels") or None, prefix=body.get("prefix") or None,
                                                  force=bool(body.get("force"))))
            elif u.path == "/api/song/type":  # Andy 04:00: he can change a song's type when it's wrong
                s_ = E.rel_to_path(body["rel"]); t_ = body.get("type") or None
                if t_ is not None and t_ not in E.OPENINGS:
                    raise ValueError("unknown song type")
                E.save_mark(s_, type=t_); E.tray_update(body["rel"], opening=None)
                self._json({"ok": True, "types": E.OPENINGS})
            elif u.path == "/api/song/feel-guess":  # Andy 17:57 Dec 16: the feel heard again from a moved Groove (nothing saved)
                self._json(E.feel_from_groove(body["rel"], body.get("drop")))
            elif u.path == "/api/song/time":  # Andy 20:28 Dec 17: beats in a bar, a tag only (the grid stays 4/4)
                import grooves as G
                t_ = body.get("time") or None
                if t_ is not None and t_ not in G.TIMES:
                    raise ValueError("time is 4/4, 3/4, 6/8 or 12/8")
                s_ = E.rel_to_path(body["rel"])
                E.save_mark(s_, time=t_)
                self._json({"ok": True, "time": G.time_sig(E.mark_of(s_))})
            elif u.path == "/api/song/feel":  # ADR 0082 item 15: Andy picks the feel; the grid is redone on Confirm
                s_ = E.rel_to_path(body["rel"]); f_ = body.get("feel") or None
                f_ = "slow128" if f_ == "in3" else f_  # Andy 02:13 Dec 15: In 3 = Triplet
                lv = True if f_ == "live" else body.get("live")  # Andy 05:41 Dec 16: Live tempo = its own switch (old "live" feel = switch on)
                if lv is not None:
                    E.save_mark(s_, live=bool(lv))
                if f_ == "live" or "feel" not in body:
                    self._json({"ok": True, "feels": E.FEELS, "recount": False, "live": bool(lv)})
                    return
                if f_ is not None and f_ not in E.FEELS:
                    raise ValueError("unknown feel")
                if f_ == "nobeat":
                    self._json({"ok": True, "feels": E.FEELS, "recount": True, "song": E.set_nobeat(body["rel"])})
                    return
                mt = {"slow128": "12/8"}.get(f_)
                E.save_mark(s_, feel=f_)
                recount = False
                if mt:  # the same re-count as answering "in 4, slow 12/8 or 3?" (confirmed/locked songs are left alone)
                    import questions as QU
                    recount = bool(QU._remeter(body["rel"], mt))
                elif f_ in ("straight", "swung"):
                    E.save_mark(s_, meter="4")
                self._json({"ok": True, "feels": E.FEELS, "recount": recount})
            elif u.path == "/api/convert-in3":  # Andy 02:15 Dec 15: every In 3 song onto the 4/4 Triplet grid, with undo
                import questions as QU
                self._json(QU.convert_in3())
            elif u.path == "/api/song/notes":  # Andy 07:14: notes on the song or any marker, kept with his answers
                s_ = E.rel_to_path(body["rel"])
                cur = dict(E.mark_of(s_).get("notes") or {})
                for k, v in (body.get("notes") or {}).items():
                    v = (v or "").strip()[:500]
                    if v:
                        cur[str(k)[:20]] = v
                    else:
                        cur.pop(str(k)[:20], None)
                tg = dict(E.mark_of(s_).get("note_tags") or {})
                for k, v in (body.get("tags") or {}).items():  # Andy 08:33: one-tap tags per marker (they only record)
                    v = [str(x)[:40] for x in (v or [])][:12]
                    if v:
                        tg[str(k)[:20]] = v
                    else:
                        tg.pop(str(k)[:20], None)
                E.save_mark(s_, notes=cur or None, note_tags=tg or None)
                self._json({"ok": True, "notes": cur, "tags": tg})
            elif u.path == "/api/song/intro":  # Andy 06:37: he notes what kind of intro a song has (and a free note)
                s_ = E.rel_to_path(body["rel"]); k_ = body.get("kind")
                if k_ is not None and k_ not in E.INTRO_KINDS:
                    raise ValueError("unknown intro type")
                kw = {"intro_kind": k_} if "kind" in body else {}
                if "note" in body:
                    kw["intro_note"] = (body.get("note") or "").strip()[:300] or None
                E.save_mark(s_, **kw)
                self._json({"ok": True, "kinds": E.INTRO_KINDS})
            elif u.path == "/api/song/key":
                import keys
                self._json(keys.pick(body["rel"], body["key"]))
            elif u.path == "/api/keycheck":
                import keys
                self._json(keys.start(body.get("rels")))
            elif u.path == "/api/watch":
                self._json(E.set_watch(body["rel"], bool(body.get("on"))))
            elif u.path == "/api/export-batch":
                self._json(E.export_batch(body.get("rels")))
            elif u.path == "/api/home/pick":
                self._json(E.pick_home())
            elif u.path == "/api/reveal":
                self._json(E.reveal(body["rel"]))
            elif u.path == "/api/batch/continue":
                self._json(E.teach_continue())
            else:
                self.send_error(404)
        except Exception as e:  # noqa: BLE001
            self._err(e, 400 if isinstance(e, (ValueError, RuntimeError)) else 500)


if __name__ == "__main__":
    print(f"Stem app on http://localhost:{PORT}  (library: {E.ROOT})")
    srv = Server(("127.0.0.1", PORT), H)
    E.recover()  # songs left mid-run go back to waiting; an unfinished run starts again by itself
    E.start_watch()  # watched folders: new songs join the tray and start by themselves
    srv.serve_forever()
