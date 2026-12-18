"""Song Drum Racks for Ableton Live 13 (Andy 2026-12-16, thread "Export each song as a Drum Rack", mockup v21).

Racks are the app's only export. Each song has its own rack layout (16 pads, Live's order: pad 0 = bottom left,
note 36); songs without one start from the Default rack. A pad holds up to 4 slots; a slot is a part name
("Chorus" = every Chorus in the song), one repeat ("Chorus 2"), "Fills" (every fill) or one fill ("Fill 2").

In Live each pad is Andy's own pad (app/rack_template.adg, saved from his Live 13 beta):
  pad > Instrument Rack (knobs) > which-one rack (one chain per repeat) > stem rack (Full, Drums, Tonal, Vocal) > Simpler
Knob 1 is named by the section type and picks the repeat (only when the pad has more than one); the last knob is
Stems (1-127 across the four stems). Unused macro knobs are hidden. Every Simpler starts on its repeat's 1 and runs
on to the end of the song (Gate: hold to play).
Stem settings (per rack, one set for all pads): volume dB, high-pass Hz (Clean circuit, 24 dB, 0 = off), warp mode,
Gate/Trigger and Priority (a priority stem gets a bigger share of the Stems knob and hard edges, no crossfade).
"""
import copy
import gzip
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import engine as E

TEMPLATE = Path(__file__).resolve().parent / "rack_template.adg"
STEMS = ["ful", "drm", "ton", "vox"]
CHAIN = {"Full": "ful", "Drums": "drm", "Tonal": "ton", "Vocal": "vox"}
WARP = {"Beats": 0, "Tones": 1, "Texture": 2, "Re-Pitch": 3, "Complex": 4, "Complex Pro": 6}
PADS = 16
MAX_SLOTS = 4
FADE = 18  # Stems knob crossfade width between two stems that aren't priority (Andy's template: 16-22)
DEFAULT_STEM = {"vol": -12.0, "hp": 0, "warp": "Complex Pro", "play": "Gate", "prio": False}
DEFAULT_RACK = {
    "pads": [["Intro", "Outro"], ["Verse"], ["Pre"], ["Chorus"], ["Post"], ["Bridge"], ["Break", "Instrumental"], ["Fills"]]
    + [[] for _ in range(8)],
    "stems": {"ful": dict(DEFAULT_STEM, prio=True), "drm": dict(DEFAULT_STEM, warp="Beats"), "ton": dict(DEFAULT_STEM), "vox": dict(DEFAULT_STEM)},
}
DEFAULT_EXPORT = {"rackFolder": "", "rackTags": "On", "rackMissing": "Empty"}


# ---------- layouts ----------
def clean(rack: dict | None) -> dict:
    """A rack as the page sends it, made safe: 16 pads of at most 4 text slots, all 4 stems' settings."""
    rack = rack if isinstance(rack, dict) else {}
    pads = list(rack.get("pads") or [])[:PADS]
    pads = [[str(s)[:40] for s in (p or [])[:MAX_SLOTS] if str(s).strip()] for p in pads] + [[] for _ in range(PADS - len(pads))]
    st = {}
    for t in STEMS:
        o = dict(DEFAULT_RACK["stems"][t]); o.update((rack.get("stems") or {}).get(t) or {})
        o["vol"] = max(-70.0, min(6.0, float(o.get("vol") or 0)))
        o["hp"] = max(0, min(2000, int(float(o.get("hp") or 0))))
        o["warp"] = o["warp"] if o.get("warp") in WARP else DEFAULT_STEM["warp"]
        o["play"] = "Trigger" if o.get("play") == "Trigger" else "Gate"
        o["prio"] = bool(o.get("prio"))
        st[t] = o
    return {"pads": pads, "stems": st}


def default_rack() -> dict:
    return clean(E.settings().get("rackDefault") or DEFAULT_RACK)


def rack_of(rel: str) -> dict:
    """{"rack": this song's rack, "own": True if the song has its own, "default": the Default rack}"""
    d = default_rack()
    own = E.mark_of(E.rel_to_path(rel)).get("rack")
    return {"rack": clean(own) if own else d, "own": bool(own), "default": d}


def save_rack(rel: str | None, rack: dict | None, as_default: bool = False, reset: bool = False) -> dict:
    """as_default: the rack becomes the Default (songs without their own follow it). Otherwise it is the song's own
    rack; reset drops the song's own rack so it follows the Default again."""
    if as_default:
        E.save_settings({"rackDefault": clean(rack)})
    elif rel:
        E.save_mark(E.rel_to_path(rel), rack=None if reset else clean(rack))
    return rack_of(rel) if rel else {"default": default_rack()}


def export_settings() -> dict:
    s = E.settings()
    out = {k: s.get(k) or v for k, v in DEFAULT_EXPORT.items()}
    if not out["rackFolder"]:
        out["rackFolder"] = str(E.ROOT.parent / "Stem Racks")
    return out


# ---------- a song's parts and what each pad holds ----------
def song_parts(mark: dict, beat_at=None) -> list:
    """[(label, name, beat from The One)] in song order: parts as partLabels() names them, then fills."""
    import parttypes
    ps = sorted([p for p in (mark.get("parts") or []) if isinstance(p, dict) and p.get("name")], key=lambda p: p["b"])
    out = [(lab, p["name"], float(p["b"])) for p, lab in zip(ps, parttypes.labels([p["name"] for p in ps]))]  # Outro unnumbered too
    fills = sorted([f for f in (mark.get("fills") or []) if isinstance(f, dict) and not f.get("removed") and f.get("t")], key=lambda f: f["t"][0])
    for i, f in enumerate(fills):
        b = beat_at(float(f["t"][0])) if beat_at else None
        out.append((f"Fill {i + 1}", "Fills", b))
    return out


def resolve(rack: dict, parts: list, missing: str = "Empty") -> list:
    """Each pad's repeats [(label, beat)], from its slots. missing: Empty (pad left empty), Next (an empty pad takes
    the next part in song order that no pad holds), Hide (pads close up so no gap is left)."""
    by_label = {lb: (lb, b) for lb, nm, b in parts}
    out = []
    for slots in rack["pads"]:
        got = []
        for s in slots:
            hits = [(lb, b) for lb, nm, b in parts if nm == s] if s in {nm for _, nm, _ in parts} else ([by_label[s]] if s in by_label else [])
            got += [h for h in hits if h not in got]
        out.append(got)
    if missing == "Next":
        used = {lb for g in out for lb, _ in g}
        spare = [(lb, b) for lb, nm, b in parts if lb not in used and nm != "Fills"]
        for i, slots in enumerate(rack["pads"]):
            if slots and not out[i] and spare:
                out[i] = [spare.pop(0)]
    if missing == "Hide":
        full = [g for g in out if g]
        out = full + [[] for _ in range(PADS - len(full))]
    return out


def zones(stems: dict) -> dict:
    """The Stems knob's zone per stem, Full Drums Tonal Vocal left to right: (Min, Max, CrossfadeMin, CrossfadeMax).
    A priority stem gets 1.5x the share and a hard edge; two other stems side by side crossfade (FADE wide)."""
    w = [1.5 if stems[t]["prio"] else 1.0 for t in STEMS]
    edges = [0]
    for x in w:
        edges.append(edges[-1] + 128 * x / sum(w))
    edges = [round(e) for e in edges]
    out = {}
    for i, t in enumerate(STEMS):
        lo, hi = edges[i], edges[i + 1] - 1
        fi = fo = 0
        if i > 0 and not stems[t]["prio"] and not stems[STEMS[i - 1]]["prio"]:
            fi = FADE // 2
        if i < 3 and not stems[t]["prio"] and not stems[STEMS[i + 1]]["prio"]:
            fo = FADE // 2
        mn, mx = max(0, lo - fi), min(127, hi + fo)
        out[t] = (mn, mx, min(mx, lo + fi), max(mn, hi - fo))
    return out


# ---------- the .adg ----------
def _audio_info(p: Path):
    try:
        import soundfile as sf
        i = sf.info(str(p)); return int(i.samplerate), int(i.frames)
    except Exception:  # noqa: BLE001  (FLAC header: sample rate + frames)
        si = open(p, "rb").read(42)[8:42]; v = int.from_bytes(si[10:18], "big")
        return v >> 44, v & ((1 << 36) - 1)


def _interp(m, x, a, b):
    m = sorted(m, key=lambda q: q[a])
    for p0, p1 in zip(m, m[1:]):
        if p0[a] <= x <= p1[a]:
            return p0[b] + (x - p0[a]) * (p1[b] - p0[b]) / ((p1[a] - p0[a]) or 1e-9)
    p0, p1 = (m[0], m[1]) if x < m[0][a] else (m[-2], m[-1])
    return p0[b] + (x - p0[a]) * (p1[b] - p0[b]) / ((p1[a] - p0[a]) or 1e-9)


def _set(el, path, v):
    x = el.find(path)
    if x is not None:
        x.set("Value", str(v))


def _macros(dev, names: list, keymidi: dict | None = None):
    """Name the knobs in use, show only those, every knob back to 0; keymidi {knob: parent knob} re-points a mapping."""
    for k in range(16):
        nm = dev.find(f"MacroDisplayNames.{k}")
        if nm is not None:
            nm.set("Value", names[k] if k < len(names) else f"Macro {k + 1}")
        _set(dev, f"MacroControls/MacroControls.{k}/Manual", 0)
    for k, parent in (keymidi or {}).items():
        _set(dev, f"MacroControls/MacroControls.{k}/KeyMidi/NoteOrController", parent)
    _set(dev, "NumVisibleMacroControls", max(1, len(names)))
    _set(dev, "ChainSelector/Timeable/Manual", 0)


def zero_offset(files: dict, info: dict, tags: list, beat: float, win=0.001, ctx=0.005) -> float:
    """Andy 20:33 Dec 18: a pad's start nudges by under 1 ms (returned as seconds) to where the stems it plays are all closest
    to the zero line, so a pad hit doesn't click. Each file is read at its own time for this beat and scaled by its own
    loudness. The parts on screen stay on the beat; only the pad's start time in the rack moves. 0.0 when nothing is readable."""
    import numpy as np
    import soundfile as sf
    ws = []
    for t in tags:
        try:
            sr, _, mk = info[t]
            t0 = _interp(mk, beat, 0, 1)
            with sf.SoundFile(str(files[t])) as fh:
                a = max(0, int((t0 - ctx) * sr)); fh.seek(a)
                y = fh.read(int(2 * ctx * sr), always_2d=True)
        except Exception:  # noqa: BLE001
            continue
        if not len(y):
            continue
        y = y.mean(axis=1); sc = float(np.sqrt(np.mean(y ** 2)))
        if sc >= 1e-5:
            ws.append((y / sc, sr, (a / sr) - t0))
    if not ws:
        return 0.0
    cand = np.arange(-win, win + 1e-9, 1 / 96000)
    cost = np.zeros(len(cand))
    for y, sr, off in ws:
        cost += np.abs(np.interp(cand, off + np.arange(len(y)) / sr, y))
    return float(cand[int(np.argmin(cost + 1e-4 * np.abs(cand) / win))])


def _simpler(adp, f: Path, info, beat: float, st: dict, dz: float = 0.0):
    sr, frames, mk = info
    s0 = max(0, int(round((_interp(mk, beat, 0, 1) + dz) * sr))); end = frames - 1
    sim = adp.find(".//OriginalSimpler")
    part = sim.find(".//MultiSamplePart")
    _set(part, "Name", f.stem)
    _set(part, "SampleStart", s0); _set(part, "SampleEnd", end)
    for lp in ("SustainLoop", "ReleaseLoop"):
        _set(part, lp + "/Start", s0); _set(part, lp + "/End", end)
    ref = part.find("SampleRef")
    for fr in ref.iter("FileRef"):
        _set(fr, "Path", str(f)); _set(fr, "OriginalFileSize", f.stat().st_size); _set(fr, "OriginalCrc", 0)
        _set(fr, "RelativePath", ""); _set(fr, "RelativePathType", 0)
    for bc in ref.iter("BrowserContentPath"):
        bc.set("Value", "")
    _set(ref, "LastModDate", int(f.stat().st_mtime)); _set(ref, "DefaultDuration", frames); _set(ref, "DefaultSampleRate", sr)
    wp = part.find("SampleWarpProperties")
    _set(wp, "WarpMode", WARP[st["warp"]]); _set(wp, "IsWarped", "true")
    wm = wp.find("WarpMarkers"); keep = copy.deepcopy(wm.find("WarpMarker"))
    for w in list(wm):
        wm.remove(w)
    shift = -min(b for b, _ in mk) if min(b for b, _ in mk) < 0 else 0
    for j, (b, s) in enumerate(sorted(mk)):
        w = copy.deepcopy(keep); w.set("Id", str(j)); w.set("SecTime", repr(float(s))); w.set("BeatTime", repr(float(b) + shift)); wm.append(w)
    _set(sim, "VolumeAndPan/Volume/Manual", st["vol"])
    flt = sim.find("Filter/Slot/Value/SimplerFilter")
    if flt is not None:
        hp = st["hp"] > 0
        _set(flt, "Type/Manual", 1 if hp else 0); _set(flt, "CircuitLpHp/Manual", 0); _set(flt, "Slope/Manual", "true")
        _set(flt, "Freq/Manual", st["hp"] if hp else 22000)
    # Gate = Classic (plays while held); Trigger = One-Shot that plays on after the pad is let go
    _set(sim, "Globals/PlaybackMode", 1 if st["play"] == "Trigger" else 0)
    _set(sim, "VolumeAndPan/OneShotEnvelope/SustainMode/Manual", 0 if st["play"] == "Trigger" else 1)


def section_bpm_name(full_mk, beat: float, gap: float = 10.0) -> str:
    """Andy 06:47 Dec 18: when the section a pad plays sits more than 10 BPM away from the song's tempo, every Simpler
    in it is named that section's tempo, rounded ("110"). The warp already plays it at the song's tempo in Live; the
    name says how fast it really goes. "" = the section plays at the song's tempo (Simpler keeps no name)."""
    from warpmap import song_tempo, tempo_sections
    song = song_tempo(full_mk)
    if not song:
        return ""
    for sec in tempo_sections(full_mk):
        if sec["beats"] >= 16 and sec["b0"] - 1e-6 <= beat < sec["b1"] - 1e-6:
            return str(int(round(sec["bpm"]))) if abs(sec["bpm"] - song) > gap else ""
    return ""


def _stem_files(rel: str):
    song = E.rel_to_path(rel)
    files = {"ful": song}
    for t in STEMS[1:]:
        f = E.stem_path(song, t)
        if f:
            files[t] = f
    return song, files


def build(rel: str, rack: dict | None = None, missing: str = "Empty") -> tuple[bytes, list]:
    """The song's rack as .adg bytes, plus a report line per pad."""
    song, files = _stem_files(rel)
    mark = E.mark_of(song)
    rack = clean(rack or rack_of(rel)["rack"])
    info = {}
    for t, f in files.items():
        g = E.read_asd(f) or {}
        mk = [tuple(m[:2]) for m in (g.get("markers") or [])]
        if len(mk) < 2:
            if t == "ful":
                raise ValueError(f"{song.name}: no warp yet (set the song in Learn first)")
            continue
        sr, frames = _audio_info(f)
        info[t] = (sr, frames, mk)
    full_mk = info["ful"][2]
    pads = resolve(rack, song_parts(mark, lambda s: _interp(full_mk, s, 1, 0)), missing)
    if not any(pads):
        raise ValueError(f"{song.name}: no parts on any pad (mark the parts in Learn, or drag them onto pads)")
    zn = zones(rack["stems"])

    root = ET.parse(gzip.open(TEMPLATE)).getroot()
    top = root.find("GroupDevicePreset"); bp = top.find("BranchPresets")
    PAD = bp.find("DrumBranchPreset"); bp.remove(PAD)
    for b in list(bp):
        bp.remove(b)
    name = rack_name(rel)
    _set(top, "Device/DrumGroupDevice/UserName", name)
    _set(top, "Device/DrumGroupDevice/NumVisibleMacroControls", 1)
    wrap0 = PAD.find("DevicePresets/GroupDevicePreset")
    REP = wrap0.find("BranchPresets/InstrumentBranchPreset/DevicePresets/GroupDevicePreset/BranchPresets/InstrumentBranchPreset")
    report = []
    for i, reps in enumerate(pads):
        if not reps:
            continue
        types = []
        for lb, _ in reps:
            ty = re.sub(r" \d+$", "", lb)
            if ty not in types:
                types.append(ty)
        title = " or ".join(types)
        pad = copy.deepcopy(PAD); pad.set("Id", str(len(bp)))
        _set(pad, "Name", title if len(reps) == 1 else f"{title} x{len(reps)}")
        _set(pad, "ZoneSettings/ReceivingNote", 128 - (36 + i))  # Live stores the pad's note as 128 - note
        wrap = pad.find("DevicePresets/GroupDevicePreset"); wdev = wrap.find("Device/InstrumentGroupDevice")
        which = wrap.find("BranchPresets/InstrumentBranchPreset/DevicePresets/GroupDevicePreset")
        wh = which.find("Device/InstrumentGroupDevice"); wbp = which.find("BranchPresets")
        for b in list(wbp):
            wbp.remove(b)
        many = len(reps) > 1
        if many:  # knob 1 = which repeat (named by the section type), knob 2 = Stems
            _macros(wdev, [title, "Stems"]); _macros(wh, [title, "Stems"], {0: 0, 1: 1})
            sk = 1
        else:  # one repeat: Stems only, on knob 1
            _macros(wdev, ["Stems"]); _macros(wh, ["Stems"], {0: 0, 1: 0})
            sk = 1  # the stem racks follow the which rack's knob 2, which now follows the pad's knob 1
        n = len(reps)
        for j, (lb, beat) in enumerate(reps):
            ch = copy.deepcopy(REP); ch.set("Id", str(j)); _set(ch, "Name", lb)
            sec_name = section_bpm_name(full_mk, beat)  # Andy 06:47 Dec 18: "110" on a section 10+ BPM off the song
            lo, hi = j * 128 // n, (j + 1) * 128 // n - 1
            used = ["drm"] if (lb.startswith("Fill") and "drm" in info) else [t for t in info if t in CHAIN.values()]
            dz = zero_offset(files, info, used, beat)  # Andy 20:33 Dec 18: pad start on the zero line, under 1 ms
            for k, v in (("Min", lo), ("Max", hi), ("CrossfadeMin", lo), ("CrossfadeMax", hi)):
                _set(ch, f"BranchSelectorRange/{k}", v)
            stem = ch.find("DevicePresets/GroupDevicePreset"); sdev = stem.find("Device/InstrumentGroupDevice")
            _macros(sdev, ["Stems"], {0: sk})
            sbp = stem.find("BranchPresets")
            for sb in list(sbp):
                t = CHAIN.get(sb.find("Name").get("Value"))
                fill = lb.startswith("Fill")  # Andy 08:03-08:05 Dec 18: a fill pad is the drum stem only, from its start, Gate
                if t not in info or (fill and t != "drm"):  # no such stem file (silent/missing), or a fill's other stems: the chain goes
                    sbp.remove(sb); continue
                z = (0, 127, 0, 127) if fill else zn[t]
                for k, v in zip(("Min", "Max", "CrossfadeMin", "CrossfadeMax"), z):
                    _set(sb, f"BranchSelectorRange/{k}", v)
                st = dict(rack["stems"][t], play="Gate") if fill else rack["stems"][t]
                _simpler(sb.find("DevicePresets/AbletonDevicePreset"), files[t], info[t], beat, st, dz)
                _set(sb, "DevicePresets/AbletonDevicePreset/Device/OriginalSimpler/UserName", sec_name)
            wbp.append(ch)
        bp.append(pad)
        report.append(f"pad {i + 1}: {', '.join(lb for lb, _ in reps)}")
    xml = b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode").encode("utf-8")
    return gzip.compress(xml), report


# ---------- names, tags, export ----------
def _tempo(rel: str):
    from warpmap import song_tempo  # the most-used tempo when the song changes tempo (Andy 05:56 Dec 18)
    g = E.read_asd(E.rel_to_path(rel)) or {}
    return song_tempo(g.get("markers") or [])


def rack_name(rel: str) -> str:
    """The rack's file name follows Preferences > Names, the same rule as its stems, without the (drm) tag
    (Andy 15:24 Dec 17, audit 11: one naming rule for racks and stems)."""
    import export as X
    song = E.rel_to_path(rel)
    key, artist, title = X._parse_full(song.stem)
    mk = E.mark_of(song)
    key = (mk.get("key") if mk.get("key_by_andy") else None) or key or mk.get("key")
    out = X.format_name(key, _tempo(rel), artist, title or song.stem, "x")
    out = re.sub(r" \(x\)$", "", out)
    out = re.sub(r"[/:]", " ", out).strip() or song.stem
    return re.sub(r"\s+", " ", out)


def out_path(rel: str, st: dict | None = None) -> Path:
    st = st or export_settings()
    sub = Path(rel).parent
    return Path(st["rackFolder"]) / sub / (rack_name(rel) + ".adg")


def tags_of(rel: str) -> list:
    song = E.rel_to_path(rel)
    mk = E.mark_of(song)
    kw = []
    key = mk.get("key") if mk.get("key_by_andy") else None
    import export as X
    key = key or X._parse_full(song.stem)[0] or mk.get("key")
    if key:
        kw.append(f"Key|{key}")
    kw += [k for k in X.rhythm_tags(rel)[1] if k not in kw]  # Time, Tempo, Feel, Groove (same as the full song, Dec 17)
    for m in mk.get("mood") or []:
        kw.append(f"Mood|{m}")
    for nm in sorted({p.get("name") for p in mk.get("parts") or [] if isinstance(p, dict) and p.get("name")}):
        kw.append(f"Parts|{nm}")
    try:  # chord tags too: every song, stem and rack gets every tag (Andy 08:03 UTC Dec 18)
        kw += [k for k in E.chord_tags(rel) if k not in kw]
    except Exception:  # noqa: BLE001  no tonal stem or chords yet
        pass
    return kw


def export_racks(rels: list, st: dict | None = None) -> dict:
    """Write each song's rack into the export folder (same decade/genre folders as Music Stems). Live tags after,
    only with Live closed."""
    st = dict(export_settings(), **(st or {}))
    done, failed, tagged = [], [], []
    for rel in rels or []:
        try:
            data, rep = build(rel, None, st.get("rackMissing") or "Empty")
            p = out_path(rel, st)
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_name(p.name + ".tmp"); tmp.write_bytes(data); tmp.replace(p)
            done.append({"rel": rel, "path": str(p), "pads": rep})
            E._log(f"rack: {p}")
        except Exception as e:  # noqa: BLE001  (one song's problem doesn't stop the rest)
            failed.append({"rel": rel, "why": f"{e}"})
    note = ""
    if done and st.get("rackTags") == "On":
        import export as X
        if X.live_running():
            note = "Live tags not written: Live is open. Close Live and export again to tag."
        else:
            try:
                _tag(done)
                tagged = [d["rel"] for d in done]
            except Exception as e:  # noqa: BLE001
                note = f"Live tags not written ({e})"
    for d in done:
        E.save_mark(E.rel_to_path(d["rel"]), rack_exported=d["path"])
    return {"done": done, "failed": failed, "tagged": len(tagged), "note": note}


def _tag(done: list):
    import tempfile
    by_folder = {}
    for d in done:
        p = Path(d["path"])
        by_folder.setdefault(str(p.parent), []).append({"file": p.name, "keywords": tags_of(d["rel"])})
    for folder, assigns in by_folder.items():
        with tempfile.TemporaryDirectory() as td:
            jp = Path(td) / "tags.json"
            jp.write_text(json.dumps({"folder": folder, "assignments": assigns}, ensure_ascii=False))
            E._fp().tool("tags", jp)


# ---------- Set sends the song to Live (Andy 2026-12-18 02:56, thread "Merge the app's steps into fewer") ----------
# Setting a song writes its rack straight away; no tray, no Export press. Live tags need Live closed, so a song set
# while Live is open gets its rack now and its tags the next time Live is closed (checked every 30 s).
import threading
import time

SENT = E.STATE / "rack-sent.json"   # newest last: {rel, path, at, tagged}
_SEND_LOCK = threading.Lock()
_SEND = {"queue": [], "thread": None}


def sent() -> list:
    return [x for x in E._read(SENT, []) if isinstance(x, dict) and x.get("rel")]


def _save_sent(rows: list):
    E._write(SENT, rows[-500:])


def send_on_set(rel: str):
    """Called on every Set: queue the song's rack. Unset songs, and the 'autoSend Off' setting, send nothing."""
    if E.settings().get("autoSend", "On") == "Off":
        return
    with _SEND_LOCK:
        if rel not in _SEND["queue"]:
            _SEND["queue"].append(rel)
        if not (_SEND["thread"] and _SEND["thread"].is_alive()):
            _SEND["thread"] = threading.Thread(target=_send_worker, daemon=True)
            _SEND["thread"].start()


def send_now(rels: list) -> dict:
    """Send these set songs (the Export tab's 'Send N set songs' for songs set before Set sent them)."""
    n = 0
    for r in rels or []:
        if E.mark_of(E.rel_to_path(r)).get("confirmed"):
            send_on_set(r)
            n += 1
    return {"queued": n}


def _send_worker():
    time.sleep(1.5)  # the Set's own writes land first
    while True:
        with _SEND_LOCK:
            if not _SEND["queue"]:
                break
            rel = _SEND["queue"].pop(0)
        try:
            if not E.mark_of(E.rel_to_path(rel)).get("confirmed"):
                continue  # unset again before it went
            st = dict(export_settings(), rackTags="Off")  # tags in their own step below (they need Live closed)
            r = export_racks([rel], st)
            if r["failed"]:
                E._log(f"rack not sent: {Path(rel).stem}: {r['failed'][0]['why']}")
                continue
            d = r["done"][0]
            with _SEND_LOCK:
                rows = [x for x in sent() if x["rel"] != rel]
                rows.append({"rel": rel, "path": d["path"], "at": time.time(), "tagged": export_settings().get("rackTags") != "On"})
                _save_sent(rows)
            E._log(f"sent to Live: {Path(d['path']).name}")
        except Exception as e:  # noqa: BLE001
            E._log(f"rack not sent: {Path(rel).stem}: {e}")
    tag_waiting()


def tag_waiting() -> int:
    """Tag the sent racks still waiting for their Live tags, if Live is closed. Returns how many are still waiting."""
    import export as X
    with _SEND_LOCK:
        rows = sent()
    todo = [x for x in rows if not x.get("tagged") and Path(x["path"]).exists()]
    if not todo:
        return 0
    if export_settings().get("rackTags") != "On":
        for x in todo:
            x["tagged"] = True
    elif X.live_running():
        return len(todo)
    else:
        try:
            _tag([{"rel": x["rel"], "path": x["path"]} for x in todo])
            for x in todo:
                x["tagged"] = True
            E._log(f"Live tags written on {len(todo)} rack{'s' if len(todo) != 1 else ''}")
        except Exception as e:  # noqa: BLE001
            if str(e) != _SEND.get("tag_err"):  # the loop retries every 30 s: say it once, not every time
                E._log(f"Live tags not written ({e})")
            _SEND["tag_err"] = str(e)
            return len(todo)
        _SEND["tag_err"] = None
    with _SEND_LOCK:
        cur = {x["rel"]: x for x in sent()}
        for x in todo:
            if x["rel"] in cur and cur[x["rel"]]["path"] == x["path"]:
                cur[x["rel"]]["tagged"] = True
        _save_sent(list(cur.values()))
    return 0


def _tag_loop():
    while True:
        time.sleep(30)
        try:
            tag_waiting()
        except Exception as e:  # noqa: BLE001
            E._log(f"Live tags: {e}")


def start_tag_loop():
    threading.Thread(target=_tag_loop, daemon=True).start()


def sent_view(prefix: str = "") -> dict:
    """The Export tab: songs sent to Live (newest first) and whether their tags are on."""
    import export as X
    rows = [x for x in reversed(sent()) if x["rel"].startswith(prefix) and Path(x["path"]).exists()]
    with _SEND_LOCK:
        q = list(_SEND["queue"])
    return {"sent": rows[:200], "queue": q, "live_open": X.live_running(), "tags": export_settings().get("rackTags") == "On"}


def undo_last_sent() -> dict:
    """Take the newest sent rack out of Live's folder (the song stays set)."""
    with _SEND_LOCK:
        rows = sent()
        if not rows:
            raise RuntimeError("Nothing sent to undo")
        x = rows.pop()
        p = Path(x["path"])
        if p.exists():
            p.unlink()
        _save_sent(rows)
    try:
        E.save_mark(E.rel_to_path(x["rel"]), rack_exported=None)
    except Exception:  # noqa: BLE001
        pass
    E._log(f"rack taken back: {p.name}")
    return {"rel": x["rel"], "path": str(p)}
