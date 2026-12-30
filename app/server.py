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
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine as E  # noqa: E402
import tuning as TU  # noqa: E402

PORT = int(os.environ.get("STEMAPP_PORT", "8770"))
HERE = Path(__file__).resolve().parent



_GONE = (ConnectionResetError, BrokenPipeError, ConnectionAbortedError)


def warm_up():
    """Andy 17:09 Dec 24 ("why does loading songs take so long when reloading app?"): right after a restart the first
    Lab list took 8 s, the training list 4 s and each era's song list up to 0.5 s, and a reloaded page waits for them
    before it reopens his song. The server works them out once in the background as it starts, so the page finds
    them kept. Read-only: the same answers the page asks for, nothing saved."""
    import time
    import testruns
    import train
    t0 = time.time()
    steps = [("tree", E.tree), ("tray", E.tray_view),
             ("the Library list", lambda: E.library("")),  # the Library tab is the whole library (Andy 17:40 Dec 24)
             ("health", lambda: __import__("health").view()),  # the health button's % (took ~7 min after a restart)
             ("tests", testruns.view), ("train", lambda: train.view(""))]
    try:  # then every top folder's song list (the rows are shared with the Library's, so these are quick)
        tops = [f["rel"] for f in E.tree()["folders"] if f.get("depth") == 1]
    except Exception:  # noqa: BLE001
        tops = []
    steps += [(f"song list {rel}", lambda rel=rel: E.library(rel)) for rel in tops]
    for name, fn in steps:
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            E._log(f"Warm-up: {name} failed ({e})")
    print(f"Warm-up done in {time.time() - t0:.1f} s ({len(tops)} folders)", flush=True)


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

    def _asked(self, path, rel):
        import apart
        apart.LAST.append(f"{path} {Path(str(rel)).stem}")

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
        if q.get("rel"):
            self._asked(u.path, q["rel"])
        try:
            if u.path in ("/", "/index.html"):
                import parttypes
                import pickup
                b = (HERE / "index.html").read_bytes().replace(b'<script src="ui/icons.js">',  # the part-type table and the pickup rule, before any screen reads them
                    b"<script>const PART_TYPES = " + json.dumps(parttypes.for_page()).encode() + b"; const PICKUP = "
                    + json.dumps(pickup.for_page()).encode() + b';</script>\n<script src="ui/icons.js">', 1)
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
            elif u.path.startswith("/ui/") and re.fullmatch(r"/ui/[a-z0-9_-]+\.(js|css|woff2)", u.path):  # the page's screens (idea 5)
                f = HERE / u.path[1:]
                if not f.is_file():
                    return self.send_error(404)
                b = f.read_bytes()
                self.send_response(200)
                if f.suffix == ".woff2":  # the bundled DM Sans font (never changes, so it may be cached)
                    self.send_header("Content-Type", "font/woff2")
                    self.send_header("Cache-Control", "max-age=86400")
                else:
                    self.send_header("Content-Type", ("text/javascript" if f.suffix == ".js" else "text/css") + "; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
            elif u.path == "/api/tree":
                self._json(E.tree(fresh=q.get("fresh") == "1"))
            elif u.path == "/api/library":
                self._json(E.library(q.get("rel", ""), int(q["run"]) if q.get("run") else None))
            elif u.path == "/api/downloads":  # the Downloads tab (Andy's grill Dec 23)
                import downloads
                self._json(downloads.view())
            elif u.path == "/api/health":  # the library health button and its slide-out (Andy's grill Dec 24)
                import health
                self._json(health.view())
            elif u.path == "/api/songs-under":
                self._json({"rels": E.songs_under(q.get("rel", ""))})
            elif u.path == "/api/check-later":  # the songs he flagged "Check later"
                import flags
                self._json({"songs": flags.check_later()})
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
            elif u.path == "/api/song/timeline":  # idea 5 (Andy card 06:05 Dec 24): the song's whole life, one timeline
                import moves
                self._json(moves.timeline(q["rel"]))
            elif u.path == "/api/song/version":  # one earlier version, to look at (locked)
                self._json(E.song_version(q["rel"], int(q["i"])))
            elif u.path == "/api/checksongs":
                self._json({"check": E.check_songs(q.get("folder", ""))})
            elif u.path == "/api/outline/fine":  # the song view's quick outline while the audio unpacks (Andy Dec 24)
                import outline as OL
                self._json(OL.fine(E.rel_to_path(q["rel"])))
            elif u.path == "/api/song/tagwords":  # the Tags pop-up's suggestions (Andy's grill Dec 24)
                import songtags
                self._json({k: songtags.words(k) for k in songtags.KINDS})
            elif u.path == "/api/song/heard":  # what Scan heard (slow part of a song's details)
                E.page_busy()
                self._json(E.heard(q["rel"]))
            elif u.path == "/api/song":
                E.page_busy()
                self._json(E.song_info(q["rel"], compute_beats=q.get("fast") != "1"))
            elif u.path == "/api/settings":
                self._json(E.settings_for_page())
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
        self.send_header("X-Audio-Sig", f"{size}-{int(p.stat().st_mtime)}")  # the page re-reads a cached song when this changes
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
        if isinstance(body, dict) and body.get("rel"):
            self._asked(u.path, body["rel"])
        E._WHO.v = "andy"  # changes made from the page are Andy's (song notebooks keep who changed what)
        try:
            if u.path == "/api/tray/add":
                self._json({"tray": E.tray_add(body.get("rels", []))})
            elif u.path == "/api/songs/remove":  # Andy 05:42 Dec 18: delete from everywhere (files to the Trash, with Undo)
                self._json(E.remove_songs(list(body.get("rels") or [])))
            elif u.path == "/api/songs/remove/preview":  # Andy 05:42 Dec 18: the confirm box lists what goes
                self._json(E.remove_preview(list(body.get("rels") or [])))
            elif u.path == "/api/undo/list":  # the one Undo list in the footer (Andy's card 17:22 Dec 20)
                import undolog
                self._json({"items": undolog.items()})
            elif u.path == "/api/undo/run":
                import undolog
                self._json(undolog.undo(str(body["id"])))
            elif u.path == "/api/song/moveback":  # Undo on a file step of the song's timeline (move diary, idea 5)
                import moves
                self._json(moves.undo_song(str(body["rel"]), str(body["op"])))
            elif u.path == "/api/batch":
                fo, rels = (body.get("folder") or "").strip("/"), body.get("rels") or []
                if not fo or not rels or any(not r.startswith(fo + "/") for r in rels):  # Andy 05:23: only the folder open in the library runs
                    raise ValueError("Open the folder in the library first; Start only runs the open folder's songs")
                ans = body.get("answers")
                if ans is None:  # Rescan this folder (Dec 20): no questions, the last run's answers (never "start from" a preset again)
                    ans = E.last_answers()
                E.start_batch(ans, rels, "all" if body.get("rescan") == "all" else bool(body.get("rescan")))
                self._json({"ok": True})
            elif u.path == "/api/scan-songs":  # the main button: Split and scan / Scan N songs (Andy's grill Dec 24)
                self._json(E.scan_songs(body.get("rels") or []))
            elif u.path == "/api/md-redo":  # Andy Dec 21: overnight redo with md_beat_this; runs only when he says go
                self._json(E.md_redo_start() if body.get("go") else {"n": len(E.md_redo_rels())})
            elif u.path == "/api/rescan/plan":  # Andy 2026-12-16 08:07: right-click a folder > Rescan this folder
                self._json(E.rescan_plan(body.get("prefix") or ""))
            elif u.path == "/api/jobs/stop":  # the ✕ on a Running now line of the health slide-out (Andy Dec 24)
                import jobs
                self._json(jobs.stop(str(body.get("id") or "")))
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
            elif u.path == "/api/rack/sent":  # Andy 2026-12-18: Set sends to Live; the Export tab lists what went
                import rack as RK
                self._json(RK.sent_view(body.get("prefix") or ""))
            elif u.path == "/api/rack/send":
                import rack as RK
                self._json(RK.send_now(body.get("rels") or []))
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
            elif u.path == "/api/song/grid-undo":
                self._json(E.grid_undo(body["rel"], body.get("n", 1)))
            elif u.path == "/api/song/save":
                ed = dict(body.get("edit") or {})
                if ed.get("lane_cuts"):  # the stem bars' starts wait for Set too (Andy 19:43 Dec 17); save_song writes
                    import lanes  # them and keeps them on their audio (onaudio)
                    lanes.check_cuts(ed["lane_cuts"])  # a bad name refuses the whole save, before anything is written
                self._json(E.save_song(body["rel"], ed))
            elif u.path == "/api/settings":
                E.save_settings(body)
                self._json(E.settings_for_page())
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
            elif u.path == "/api/tests/parts":  # Andy 2026-12-22: a Parts test on songs already checked for Beats + Bar 1
                import testruns
                try:
                    self._json(testruns.parts_run(body.get("runs"), body.get("rels"), body.get("name")))
                except ValueError as e:
                    self._json({"error": str(e)}, 400)
            elif u.path == "/api/tests/chords":  # a round that asks only chords (Andy 04:20 UTC Dec 29)
                import testruns
                try:
                    self._json(testruns.chords_run(body.get("rels") or [], body.get("name") or "Chords test"))
                except ValueError as e:
                    self._json({"error": str(e)}, 400)
            elif u.path == "/api/tests/review":  # his finished songs walked again; asks "parts" = only their parts (Dec 29)
                import testruns
                try:
                    self._json(testruns.review_run(body.get("rels") or [], body.get("name") or "Check again", body.get("what") or "", body.get("asks") or "", body.get("look"), body.get("seen")))
                except ValueError as e:
                    self._json({"error": str(e)}, 400)
            elif u.path == "/api/song/parts-save":  # a parts-only review round's change: the parts and nothing else (Dec 29)
                try:
                    self._json(E.save_parts(body["rel"], body.get("parts") or []))
                except ValueError as e:
                    self._json({"error": str(e)}, 400)
            elif u.path == "/api/tests/seen":  # a review round: he looked at this song (Dec 28)
                import testruns
                try:
                    self._json(testruns.review_seen(body["run"], body["rel"], body.get("seen", True)))
                except ValueError as e:
                    self._json({"error": str(e)}, 400)
            elif u.path == "/api/song/parts-keep":  # Scan's parts guess kept for the score when he walks the parts
                self._json({"parts": E.keep_part_guess(body["rel"], body.get("parts"))})
            elif u.path == "/api/tests/next":  # the Tests tab: make the next test run
                import testruns
                try:
                    self._json(testruns.next_run(int(body.get("n") or testruns.RUN_SIZE), body.get("name"), body.get("for"), bool(body.get("scan")),
                                                 "intro" if body.get("kind") == "intro" else None))
                except ValueError as e:
                    self._json({"error": str(e)}, 400)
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
            elif u.path == "/api/learner/undo":  # ADR 0089: Undo this lesson
                import learner
                self._json(learner.undo(int(body["id"])))
            elif u.path == "/api/song/parts":
                self._json(E.song_parts(body["rel"], bool(body.get("again")), markers=body.get("markers")))
            elif u.path == "/api/song/chords":  # Andy 19:34 Dec 16: chords on each part (letters), keys the song uses
                self._json(E.song_chords(body["rel"]))
            elif u.path == "/api/song/lane":  # Andy 21:04 Dec 16: the Lane for the drum / vocal stem
                import lanes
                self._json(lanes.lane(body["rel"], body.get("stem") or "drm"))
            elif u.path == "/api/song/chord-guess":  # the stretch he highlighted on Tonal: Scan's best chords for it (Dec 29)
                import lanes
                self._json({"chords": lanes.span_chords(body["rel"], float(body["b0"]), float(body["b1"]))})
            elif u.path == "/api/song/lane-section":  # Enter on a section in a Lane step (Andy 21:35)
                import lanes
                self._json(lanes.section_done(body["rel"], body["stem"], float(body["b0"]), bool(body.get("draft", True))))
            elif u.path == "/api/song/lane-commit":  # the step is saved: drafts become his answers
                import lanes
                self._json(lanes.commit(body["rel"], body["stem"]))
            elif u.path == "/api/song/score":  # the selected song's score, top right (Andy 21:44-21:51)
                import lanes
                self._json(lanes.song_score(body["rel"], body.get("parts")))
            elif u.path == "/api/song/part-chords":  # Andy 19:38 Dec 16: right-click a part, type its chords
                self._json(E.set_part_chords(body["rel"], float(body["b"]), body.get("chords", "")))
            elif u.path == "/api/song/checked":
                self._json(E.set_checked(body["rel"], body.get("what", "fills"), body.get("on", True)))
            elif u.path == "/api/grids-ahead":  # Andy 18:14 Dec 21: the next Check song's beat grid, found before he gets there
                self._json(E.grids_ahead(body.get("rels", []), first=bool(body.get("first"))))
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
                # Andy's grill Dec 23: one tempo + time box; the time sets the old feel too (12/8, 6/8 = the triplet
                # grid at the big beat; a shuffle is a Groove name now). The tempo comes as the song's tempo edit.
                kw = {"time": t_}
                fl = E.mark_of(s_).get("feel")
                if t_ in ("12/8", "6/8"):
                    kw["feel"] = "slow128"
                elif fl in ("slow128", "in3"):
                    kw["feel"] = "straight"
                E.save_mark(s_, **kw)
                if body.get("answer"):  # picked in the box: a Beats answer, like a feel pick was (Andy's card 23:51 Dec 19)
                    try:
                        import train as TR_
                        TR_.mark_checked(body["rel"], {0})
                    except Exception:  # noqa: BLE001
                        pass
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
                try:  # Andy's card 23:51 Dec 19: a feel he picks is a Beats answer, in Check or not
                    import train as TR_
                    TR_.mark_checked(body["rel"], {0})
                except Exception:  # noqa: BLE001
                    pass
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
            elif u.path == "/api/song/intro":  # Andy 06:37: he notes what kind of intro a song has (and a free note)
                s_ = E.rel_to_path(body["rel"]); k_ = body.get("kind")
                if k_ is not None and k_ not in E.INTRO_KINDS:
                    raise ValueError("unknown intro type")
                kw = {"intro_kind": k_} if "kind" in body else {}
                if "note" in body:
                    kw["intro_note"] = (body.get("note") or "").strip()[:300] or None
                E.save_mark(s_, **kw)
                self._json({"ok": True, "kinds": E.INTRO_KINDS})
            elif u.path == "/api/song/flag":  # highlight + right-click > Flag as… (Andy 23:46 Dec 23)
                import flags
                self._json({"andy_flags": flags.add(body["rel"], body["t0"], body["t1"], body["kind"])})
            elif u.path == "/api/song/unflag":
                import flags
                self._json({"andy_flags": flags.remove(body["rel"], int(body["i"]))})
            elif u.path == "/api/song/cut":  # right-click > Live version / Alternate cut / Studio version (Andy Dec 27)
                import cuts
                self._json(cuts.pick(body["rel"], body.get("kind")))
            elif u.path == "/api/song/tags":  # the Tags pop-up in the waveform header (Andy's grill Dec 24)
                import songtags
                self._json(songtags.save(body["rel"], body["kind"], body.get("vals") or []))
            elif u.path == "/api/song/key":
                import keys
                self._json(keys.pick(body["rel"], body["key"]))
            elif u.path == "/api/keycheck":
                import keys
                self._json(keys.start(body.get("rels")))
            elif u.path == "/api/export-batch":
                self._json(E.export_batch(body.get("rels")))
            elif u.path == "/api/downloads/refresh":  # right-click the Downloads tab > Refresh
                import downloads
                self._json(downloads.refresh())
            elif u.path == "/api/downloads/genre":  # right-click a song under "Needs a genre"
                import downloads
                self._json(downloads.pick_genre(str(body["path"]), str(body["genre"])))
            elif u.path == "/api/downloads/auto":  # ⋯ > File downloads by themselves
                import downloads
                self._json(downloads.set_auto(bool(body.get("on"))))
            elif u.path == "/api/downloads/folder":  # Settings > Downloads > Completed / Downloading folder
                import downloads
                self._json(downloads.pick_folder(str(body.get("which") or "complete")))
            elif u.path == "/api/prefs":  # the Settings window's folders and switches
                import downloads
                self._json(downloads.prefs())
            elif u.path == "/api/auto-new":  # Settings > General > Split and scan new songs (one switch)
                import downloads
                self._json(downloads.set_auto_new(bool(body.get("on"))))
            elif u.path == "/api/discogs/key":  # Settings > Downloads > Discogs key (saved on the drive only)
                import downloads
                self._json(downloads.set_discogs_key(str(body.get("key") or "")))
            elif u.path == "/api/home/pick":
                self._json(E.pick_home())
            elif u.path == "/api/reveal":
                self._json(E.reveal(body["rel"]))
            else:
                self.send_error(404)
        except Exception as e:  # noqa: BLE001
            self._err(e, 400 if isinstance(e, (ValueError, RuntimeError)) else 500)


if __name__ == "__main__":
    print(f"Stem app on http://localhost:{PORT}  (library: {E.ROOT})")
    srv = Server(("127.0.0.1", PORT), H)
    try:  # settings are the same for every song now: the old folder presets are copied once to Stem App/Old presets
        E.copy_old_presets()
    except Exception as e:  # noqa: BLE001
        E._log(f"Couldn't copy the old presets ({e})")
    E.recover()  # songs left mid-run go back to waiting; nothing restarts by itself
    import rack as _RK
    _RK.start_tag_loop()  # racks sent while Live was open get their tags once it's closed
    import jobs
    jobs.watch_app()  # the app's own jobs go into the one job log (health button, Andy's grill Dec 24)
    import apart
    apart.ON = True  # chords, lanes and beats heard for an opened song run in a helper process
    apart.watch()
    E.start_watch()  # watched folders: new songs join the tray and start by themselves
    import downloads
    downloads.migrate_settings()  # the merged "Split and scan new songs" switch starts Off (Andy, Dec 23)
    downloads.start_loop()  # Soulseek's finished downloads file themselves on open and as they finish (Andy Dec 23)
    threading.Thread(target=warm_up, daemon=True).start()
    srv.serve_forever()
