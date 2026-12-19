"""Export: the step that renames a finished song's stems to their final names, writes Live's browser tags, gives the
full song its " (ful)" ending, and undoes all of that (ADR 0088, split out of engine.py 2026-12-14).

Everything here renames files on Andy's drive, so it is kept in one place behind one guard: start_export only ever
renames the songs it is handed (Andy 2026-12-13 04:33: an export sent with no song list renamed every finished song
on the drive; see docs/adr and the export-safety notes). Every rename is logged under STATE/exports for undo_export.

The rest of the app reaches the song's marks, tray row and settings through engine (E).
"""
from __future__ import annotations

import json
import re
import shutil  # noqa: F401
import subprocess
import threading
import time
from pathlib import Path

import engine as E

NO_SONGS = "Export needs the songs to rename (the open folder's); nothing was renamed"


def _parse_full(stem: str):
    s = re.sub(r" \(ful\)$", "", stem)
    m = re.match(r"^([A-G][#b]?m?) - (?:(\d+(?:\.\d+)?) - )?(.*)$", s)
    if m:
        key, rest = m[1], m[3]
    else:
        m = re.match(r"^(.*) - ([A-G][#b]?m?)$", s)
        key, rest = (m[2], m[1]) if m else ("", s)
    m = re.match(r"^\d+(?:\.\d+)?_([A-G][#b]?m?) (.*)$", rest)
    if m:
        key, rest = key or m[1], m[2]
    artist, _, title = rest.partition(" - ")
    if not title:
        artist, title = "", rest
    return key, artist.strip(), title.strip()


def _bpm(song: Path):
    from warpmap import song_tempo  # the most-used tempo when the song changes tempo (Andy 05:56 Dec 18)
    g = E.read_asd(song) or {}
    return song_tempo(g.get("markers") or [])


def format_name(key, bpm, artist, title, tag, s=None, offset="", clash=""):
    from stemsplit import naming
    s = s or E.settings()
    ks = s.get("nKey", "A#m")
    if key:
        if ks == "A#min":
            key = naming.normalise_key(key, "long")
        elif ks == "Bbm":
            flats = {"A#": "Bb", "C#": "Db", "D#": "Eb", "F#": "Gb", "G#": "Ab"}
            root = key[:2] if len(key) > 1 and key[1] == "#" else key[:1]
            key = flats.get(root, root) + key[len(root):]
        elif ks.startswith("Camelot"):
            key = camelot(key)
        else:
            key = naming.normalise_key(key, "short")
    b = "" if bpm is None else (f"{bpm:.2f}" if s.get("nBpm", "").startswith("2") else str(int(round(bpm))))
    if s.get("nArt", "").startswith("Plain"):
        artist = naming.plain_part(artist, artist=True) if artist else ""
        title = naming.plain_part(title) if title else title
    kb = {"BPM_Key": f"{b or 'x'}_{key or 'x'}", "Key_BPM": f"{key or 'x'}_{b or 'x'}"}
    order = s.get("nOrder", "BPM_Key Artist - Song (tag)")
    body = f"{artist} - {title}" if artist else title
    extra = "".join(" " + x for x in (clash, offset if s.get("nOff", "").startswith("On") else "") if x)
    if order.startswith("BPM_Key"):
        return f"{kb['BPM_Key']} {body}{extra} ({tag})"
    if order.startswith("Key_BPM"):
        return f"{kb['Key_BPM']} {body}{extra} ({tag})"
    if order == "Artist - Song - BPM_Key (tag)":
        return f"{body} - {kb['BPM_Key']}{extra} ({tag})"
    if order == "Artist - Song - Key_BPM (tag)":
        return f"{body} - {kb['Key_BPM']}{extra} ({tag})"
    return f"{body}{' - ' + key if key else ''}{extra} ({tag})"


CAMELOT = {"Abm": "1A", "G#m": "1A", "B": "1B", "Ebm": "2A", "D#m": "2A", "F#": "2B", "Gb": "2B", "Bbm": "3A", "A#m": "3A",
           "Db": "3B", "C#": "3B", "Fm": "4A", "Ab": "4B", "G#": "4B", "Cm": "5A", "Eb": "5B", "D#": "5B", "Gm": "6A",
           "Bb": "6B", "A#": "6B", "Dm": "7A", "F": "7B", "Am": "8A", "C": "8B", "Em": "9A", "G": "9B", "Bm": "10A",
           "D": "10B", "F#m": "11A", "Gbm": "11A", "A": "11B", "C#m": "12A", "Dbm": "12A", "E": "12B"}


def camelot(key):
    return CAMELOT.get(key, key)


def _offset(stem_f: Path, song: Path):
    """Signed beat offset of a vox/ton stem's first sound from the nearest downbeat (ADR 0061)."""
    e = {x["stem"]: x for x in E._read(E._aps().undo_dir(song.parent) / "warp-stems.json", [])}.get(stem_f.name)
    g = E.read_asd(song)
    if not e or e.get("first_sound") is None or not g or "markers" not in g:
        return ""
    if len(g["markers"]) < 2:
        return ""
    from warpmap import WarpMap
    b1 = WarpMap(g["markers"]).beat(float(e["first_sound"])) % 4
    b1 = round(b1 * 2) / 2 % 4
    return E._fp().offset_tag(b1)


def export_plan(rels, answers):
    s = E.settings()
    plan, taken = [], set()
    for r in rels:
        song = E.rel_to_path(r)
        key, artist, title = _parse_full(song.stem)
        _m = E.mark_of(song)  # Andy's pick wins; else Mixed In Key (the priority, Andy 2026-12-12)
        key = (_m.get("key") if _m.get("key_by_andy") else None) or key or _m.get("key")
        bpm = _bpm(song)
        items = [(E.stem_path(song, t), t) for t in E.TYPES]
        if answers.get("full") == "yes":
            items.append((song, "ful"))
        for f, tag in items:
            if not f or "Silent stems" in str(f.parent):
                continue
            if tag == "fill":
                pos = E.mark_of(song).get("fill_pos")
                off = E._fp().offset_tag(float(pos) % 4) if pos is not None else ""
            else:
                off = _offset(f, song) if tag in ("vox", "ton") else ""  # (tonA)/(tonB) start on their own 1
            base = format_name(key, bpm, artist, title, tag, s, off)
            n, k = base, 1
            while (f.parent / (n + f.suffix)).exists() and (f.parent / (n + f.suffix)) != f or (f.parent / (n + f.suffix)) in taken:
                k += 1
                n = format_name(key, bpm, artist, title, tag, s, off, clash={"V2": f"V{k}", "Alt 2": f"Alt {k}"}.get(s.get("nClash", "V2"), f"({k})"))
            new = f.parent / (n + f.suffix)
            taken.add(new)
            if new != f:
                plan.append({"from": str(f), "to": str(new), "song": r, "tag": tag, "key": key})
    return plan


def rename_full(song: Path, undo: Path) -> Path | None:
    """Andy 2026-12-11: once a song's stems are exported, the full song ends in " (ful)". Its .asd moves with it, and
    everything the app keeps under the old name (marks, beat cache, ledger, tray, links to renamed stems, teaching
    and group lists) follows, so the song stays linked to its stems. Logged for undo."""
    if song.stem.endswith(E.FUL) or not song.exists():
        return None
    return _move_song(song, song.with_name(song.stem + E.FUL + song.suffix), undo)


def _move_song(song: Path, new: Path, undo: Path) -> Path | None:
    """Rename a full song and move everything the app keeps under its name (rename_full, and its undo)."""
    if new.exists() or not song.exists():
        E._log(f"skip (name taken or gone): {new.name}")
        return None
    with E.LOCK:
        aps = E._aps()
        song.rename(new)
        moved = [[str(song), str(new)]]
        a, b = song.with_name(song.name + ".asd"), new.with_name(new.name + ".asd")
        if a.exists():
            a.rename(b); moved.append([str(a), str(b)])
        log = E._read(undo, []); log += moved; E._write(undo, log)
        E._nb().moved(song, new)  # marks and grid live in the notebook, found by sound: only the index moves
        lf, led = aps._asd_ledger(song.parent)
        if song.name in led:
            led[new.name] = led.pop(song.name); lf.write_text(json.dumps(led, indent=1))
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
    import testruns
    import train
    train.rename(old_rel, new_rel)  # the song's Learn progress and its test-run place follow the new name
    testruns.rename(old_rel, new_rel)
    return new


def live_running():
    return subprocess.run(["pgrep", "-x", "Live"], capture_output=True).returncode == 0


def start_export(answers: dict, rels: list | None = None):
    """The guard (ee13067, Andy 2026-12-13): only the songs handed in are ever renamed, never "every finished song"."""
    if not rels:
        raise ValueError(NO_SONGS)
    with E.LOCK:
        if E.JOB["running"]:
            raise RuntimeError("a run is already going")
        if answers.get("live") == "yes" and live_running():
            raise RuntimeError("Close Ableton Live first: tags can only be written with Live closed")
        E.JOB.update(running=True, log=[], step="Rename", song="", done=0, total=len(rels), error=None, kind="export")
    threading.Thread(target=_run_export, args=(rels, answers), daemon=True).start()


def refresh_clips(song: Path):
    """Andy 2026-12-15 04:53: the Export step holds the batch's Live settings (clip starts, launch, quantize, loop,
    levels), and he can change them after a song was confirmed. So right before the rename every song's .asd files
    are written again from today's settings (same warp map; a song's own choices from the waveform still win)."""
    g = E.read_asd(song)
    mk = (g or {}).get("markers") or []
    if len(mk) >= 2:
        E._fp().write_one(song, mk, "ComplexPro", *E.ful_range(song, mk), clip=E.clip_settings(song.parent, song.stem, "ful"))
        E._ledger_mark(song, song.name, song.with_name(song.name + ".asd"))
    E.clips(song, E.folder_answers(song.parent))


def _run_export(rels, answers):
    try:
        for r in rels:  # the Live settings first, then the cut files, then the names
            s = E.rel_to_path(r)
            E.JOB.update(step="Clip settings", song=s.name)
            try:
                refresh_clips(s)
            except Exception as e:  # noqa: BLE001
                E._log(f"{s.name}: clip settings not refreshed ({e})")
            if answers.get("cut") == "yes":
                x = E.tray_row(r, {})
                m = E.mark_of(s)
                if not x.get("fills_open") and (m.get("fills") or m.get("loops")):
                    E.JOB.update(step="Cutting fills and loops")
                    try:
                        E.cut_regions(s)
                    except Exception as e:  # noqa: BLE001
                        E._log(f"{s.name}: fills and loops not cut ({e})")
        plan = export_plan(rels, answers)
        undo = E.STATE / "exports" / f"export-{time.strftime('%Y%m%d-%H%M%S')}.json"
        done = []
        for e in plan:
            a, b = Path(e["from"]), Path(e["to"])
            E.JOB.update(step="Rename", song=b.name)
            if b.exists():
                E._log(f"skip (name taken): {b.name}")
                continue
            a.rename(b)
            moved = [[str(a), str(b)]]
            asd_a, asd_b = a.with_name(a.name + ".asd"), b.with_name(b.name + ".asd")
            if asd_a.exists():
                asd_a.rename(asd_b)
                moved.append([str(asd_a), str(asd_b)])
            done += moved
            E._write(undo, done)
            with E.LOCK:
                rn = E.renamed()
                if e["tag"] != "ful":
                    rn.setdefault(str(E.rel_to_path(e["song"])), {})[e["tag"]] = str(b)
                E._write(E.STATE / "renamed.json", rn)
        E._log(f"renamed {len([d for d in done if not d[0].endswith('.asd')])} files (undo: {undo.name})")
        if answers.get("live") == "yes":
            E.JOB.update(step="Live tags", song="")
            _tags(plan, answers)
        if DRUM_MIDI:
            _drum_midi(rels, undo.with_name(undo.stem + "-mid.json"))
        ful_undo = undo.with_name(undo.stem + "-ful.json")
        for r in rels:
            E.tray_update(r, exported=True)
            E.tray_step(r, "name", "ok")
            try:  # Andy card 21:50 Dec 19: exporting to Live moves the song's Date Modified
                E.save_mark(E.rel_to_path(r), exported_at=time.strftime("%Y-%m-%d %H:%M:%S"))
            except Exception as e:  # noqa: BLE001
                E._log(f"{r}: export date not kept ({e})")
            if answers.get("full") != "yes":  # Andy 2026-12-11: after its stems export, the full song ends in (ful)
                rename_full(E.rel_to_path(r), ful_undo)
            E.JOB["done"] += 1
        E._log("Export finished.")
    except Exception as e:  # noqa: BLE001
        E.JOB["error"] = f"{type(e).__name__}: {e}"
        E._log("STOPPED: " + E.JOB["error"])
    finally:
        E.JOB["running"] = False


TYPE_TAG = {"drm": "Drums", "vox": "Vocals", "ton": "Tonal", "fill": "Drum Fill", "ful": "Full Song"}


def _tags(plan, answers):
    """Live browser tags (ADR 0062: one key tag like Key|A#m), written after the rename with Live closed."""
    import tempfile
    if live_running():
        raise RuntimeError("Live was opened during the export; tags not written. Close Live and export again.")
    by_folder, chord_kw, groove_kw = {}, {}, {}
    for e in plan:
        to = Path(e["to"])
        kw = []
        if e["key"]:
            kw.append(f"Key|{e['key']}")
        kw.append(f"Stem|{TYPE_TAG.get(e['tag'], e['tag'])}")
        if e.get("song"):  # chord tags (Andy 19:35 Dec 16); every file gets every tag (Andy 08:03 Dec 18)
            if e["song"] not in chord_kw:
                chord_kw[e["song"]] = E.chord_tags(e["song"])
            kw += [k for k in chord_kw[e["song"]] if k not in kw]
        if e.get("song"):  # Time / Feel / Groove / Tempo (grooves.py): on every file, stems and fills too (Andy 08:03 Dec 18)
            if e["song"] not in groove_kw:
                groove_kw[e["song"]] = rhythm_tags(e["song"])
            kw += [k for k in groove_kw[e["song"]][1] if k not in kw]
            for m in E.mark_of(E.rel_to_path(e["song"])).get("mood") or []:  # Mood and Parts as on the rack (Andy 08:03 Dec 18)
                if f"Mood|{m}" not in kw:
                    kw.append(f"Mood|{m}")
            for nm in sorted({p.get("name") for p in E.mark_of(E.rel_to_path(e["song"])).get("parts") or [] if isinstance(p, dict) and p.get("name")}):
                if f"Parts|{nm}" not in kw:
                    kw.append(f"Parts|{nm}")
        by_folder.setdefault(str(to.parent), []).append({"file": to.name, "keywords": kw})
    for folder, assigns in by_folder.items():
        with tempfile.TemporaryDirectory() as td:
            jp = Path(td) / "tags.json"
            jp.write_text(json.dumps({"folder": folder, "assignments": assigns}, ensure_ascii=False))
            res = E._fp().tool("tags", jp)
        E._log(f"tagged {res.get('files_tagged')} files in {Path(folder).name}")


def rhythm_tags(rel: str) -> tuple[list, list]:
    """(Time + Tempo, the whole set: Time, Tempo, Feel and one Groove per rhythm). Since Andy 08:03 UTC Dec 18 every
    file and every rack gets the whole set ([1]); [0] is kept for callers that want only the common pair."""
    import grooves as G
    import rack
    song = E.rel_to_path(rel)
    m = E.mark_of(song)
    feel = E.song_feel(E.tray_row(rel, {}) or {}, m)
    try:
        tempo = G.tempo_tag(rack._tempo(rel))
    except Exception:  # noqa: BLE001
        tempo = None
    common = [f"Time|{G.time_sig(m, feel)}"] + ([tempo] if tempo else [])
    fw = G.feel_word(feel)
    return common, common + ([f"Feel|{fw}"] if fw else []) + groove_tags(rel)


def groove_tags(rel: str) -> list:
    """Groove|<name> for every rhythm on the song's Drums bar (his names, else Scan's), in order of first use."""
    import lanes as LN
    try:
        names = [x.get("name") for x in LN.lane(rel, "drm").get("blocks") or []]
    except Exception:  # noqa: BLE001  no drum stem or it can't be read
        return []
    return list(dict.fromkeys(f"Groove|{n}" for n in names if n))


# Andy 21:54 UTC Dec 17: "lets not build exporting midi yet": the drum .mid next to the drum stem stays off until he asks
DRUM_MIDI = False


def _drum_midi(rels, log: Path):
    """Each song's drums as MIDI next to its drum stem (drummidi.py); the files made go in the export's log so its
    undo removes them."""
    import drummidi
    made = []
    for r in rels:
        song = E.rel_to_path(r)
        st = E.stem_path(song, "drm")
        if not st:
            continue
        E.JOB.update(step="Drum MIDI", song=song.name)
        try:
            out = drummidi.write_for(r, st)
        except Exception as e:  # noqa: BLE001
            E._log(f"{song.name}: drum MIDI not written ({type(e).__name__}: {e})")
            continue
        if out:
            made.append(str(out))
            E._write(log, made)
    if made:
        E._log(f"wrote {len(made)} drum MIDI files")


def undo_export(stamp: str) -> dict:
    """Undo one whole export (Andy 2026-12-13 04:33: a bare export renamed every finished song on the drive): the
    full songs' (ful) names first, with everything the app keeps under them, then the stems and their .asd."""
    d = E.STATE / "exports"
    main, ful = d / f"export-{stamp}.json", d / f"export-{stamp}-ful.json"
    if not main.exists():
        raise RuntimeError(f"no export log {main.name}")
    back_ful = 0
    mid = d / f"export-{stamp}-mid.json"
    if mid.exists():  # the drum MIDI files this export made (only those)
        for f in E._read(mid, []):
            if f.endswith(".mid") and Path(f).exists():
                Path(f).unlink()
        mid.rename(mid.with_suffix(".undone"))
    if ful.exists():
        relog = d / f"export-{stamp}-ful.undo.json"
        for a, b in reversed(E._read(ful, [])):
            if b.endswith(".asd"):
                continue
            if _move_song(Path(b), Path(a), relog):
                back_ful += 1
        ful.rename(ful.with_suffix(".undone"))
    moves = E._read(main, [])
    back = 0
    for a, b in reversed(moves):
        if Path(b).exists() and not Path(a).exists():
            Path(b).rename(a)
            back += 1
    main.rename(main.with_suffix(".undone"))
    olds = {b for _, b in moves}
    with E.LOCK:
        rn = E.renamed()
        for song, tags in list(rn.items()):
            for t, p in list(tags.items()):
                if p in olds:
                    del tags[t]
            if not tags:
                del rn[song]
        E._write(E.STATE / "renamed.json", rn)
        t = E.tray()
        for x in t:
            x["exported"] = False if x.get("exported") else x.get("exported", False)
        E._save_tray(t)
    E._log(f"Export {stamp} undone: {back_ful} full songs and {back} stem/.asd files put back")
    return {"full_songs": back_ful, "files": back}


def undo_last_export():
    """The newest export, whole: its (ful) names and its stems (undo_export)."""
    import re
    st = sorted({m.group(1) for f in (E.STATE / "exports").glob("export-*.json")
                 if (m := re.match(r"export-(\d{8}-\d{6})\.json$", f.name))})
    if st:
        return undo_export(st[-1])["files"]
    files = sorted((E.STATE / "exports").glob("export-*.json"))
    if not files:
        raise RuntimeError("nothing to undo")
    moves = E._read(files[-1], [])
    back = 0
    for a, b in reversed(moves):
        if Path(b).exists() and not Path(a).exists():
            Path(b).rename(a)
            back += 1
    files[-1].rename(files[-1].with_suffix(".undone"))
    with E.LOCK:
        rn = E.renamed()
        olds = {b: a for a, b in moves}
        for song, tags in list(rn.items()):
            for t, p in list(tags.items()):
                if p in olds:
                    del tags[t]
        E._write(E.STATE / "renamed.json", rn)
    for x in E.tray():
        if x.get("exported"):
            E.tray_update(x["rel"], exported=False)
    return back
