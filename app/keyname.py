"""Key and tempo in the file name (Andy, Dec 23 2026 23:04 UTC, replaces the 01:37 "tempo and key only in the file
info" rule): a song the app has a key and a tempo for is named "Artist - Song [Key BPM] (stem)", for example
"Al Green - Love and Happiness [G#m 98] (drm).flac", the full song "(ful)". A song without both keeps
"Artist - Song (stem)". Andy's card 23:05: new downloads get it too, right after their Scan finishes."""
from pathlib import Path

import engine as E
import songname

from songname import OLD_NAME, TAG  # noqa: F401  (the one song-name reader/writer)
from songname import plain as plain_base  # noqa: E402


def tempo_used(song: Path) -> int | None:
    """The whole-number tempo the song is named with: the one Andy set, else the warped song's tempo, else Scan's
    (md_beat_this's beats, most-used tempo when it changes). None when the app hasn't heard the song."""
    from warpmap import song_tempo
    t = E.song_bpm(song)
    if not t:
        g = E.read_asd(song) or {}
        t = song_tempo(g.get("markers") or [])
    if not t:
        try:
            gr = E._nb().grid(song)
        except Exception:  # noqa: BLE001
            gr = None
        b = list(gr[0]) if gr is not None else []
        if len(b) >= 8:
            t = song_tempo([(i, float(x)) for i, x in enumerate(b)])
    try:
        return int(float(t) + 0.5) if t else None
    except (TypeError, ValueError):
        return None


def tagged_base(song: Path, key: str | None = None, bpm: int | None = None) -> str:
    """ "Artist - Song [Key BPM]" when both are known, else "Artist - Song"."""
    base = plain_base(E.base_name(song))
    key = E.key_used(song) if key is None else key
    bpm = tempo_used(song) if bpm is None else bpm
    return songname.tagged(base, key, bpm)


def plan(song: Path) -> list:
    """The [old, new] renames for a song's files (full song, .asd, stems, sidecars), or [] when nothing changes or the
    song still has an old Mixed In Key name (those are renamed by the catalog, never here)."""
    if OLD_NAME.match(song.stem):
        return []
    old_base, new_base = E.base_name(song), tagged_base(song)
    if new_base == old_base:
        return []
    out = []
    for f in E._song_files(song):
        side = f.name.startswith("._")
        name = f.name[2:] if side else f.name
        if not name.startswith(old_base):
            continue
        out.append([f, f.with_name(("._" if side else "") + new_base + name[len(old_base):])])
    return out


def rename(song: Path, undo: Path) -> Path | None:
    """Give a song its [Key BPM] name. The full song moves through the app's move path (marks, tray, ledger, lists
    follow, logged in undo); its stems and their .asd follow by name. Returns the new full song, or None."""
    import export as X
    moves = plan(song)
    if not moves or any(new.exists() for _, new in moves):
        return None
    full = next((new for old, new in moves if old == song), None)
    import moves as diary
    op = diary.new_op("named")
    if full is None or X._move_song(song, full, undo, kind="named", op=op) is None:
        return None
    done = [[str(song), str(full)]]
    asd = song.with_name(song.name + ".asd")
    for old, new in moves:
        if old in (song, asd) or not old.exists():
            continue
        old.rename(new)
        done.append([str(old), str(new)])
        diary.note(op, "named", old, new, song=False)
    diary.ledger_names(full.parent, [(old, new) for old, new in moves if old not in (song, asd) and old.suffix == ".flac"])
    log = E._read(undo, [])
    log += [m for m in done[1:] if m not in log]
    E._write(undo, log)
    return full


def after_scan(song: Path) -> Path | None:
    """Called when Scan finishes a song: a new download gets its [Key BPM] name (setting keyNames, on by default).
    A set song is never renamed here (Andy's rule: set songs never change without him)."""
    try:
        if not E.settings().get("keyNames", True):
            return None
        mk = E.mark_of(song) or {}
        if mk.get("confirmed") or mk.get("locked"):
            return None
        import time
        undo = E.app_home() / "Logs" / "key-names" / f"undo-{time.strftime('%Y%m%d')}.json"
        undo.parent.mkdir(parents=True, exist_ok=True)
        new = rename(song, undo)
        if new is not None:
            E._log(f"{song.name}: named {new.name}")
        return new
    except Exception as e:  # noqa: BLE001  a name is never worth failing a scan
        E._log(f"{song.name}: [Key BPM] name skipped ({e})")
        return None
