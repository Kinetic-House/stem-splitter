"""Copy tags (artist, title, and Mixed In Key's key/BPM/comment) from the source onto a stem (MP3 or FLAC)."""

from __future__ import annotations

from pathlib import Path

_EASY_KEYS = ("artist", "title", "album", "genre", "date", "bpm")


def _source_key_and_comment(source: Path) -> tuple[str | None, str | None]:
    import mutagen

    raw = mutagen.File(source)
    key = comment = None
    if raw and raw.tags:
        for frame in ("TKEY", "INITIALKEY", "initialkey", "----:com.apple.iTunes:initialkey"):
            if frame in raw.tags:
                v = raw.tags[frame]
                key = str(v.text[0] if hasattr(v, "text") else v[0])
                break
        for k in list(raw.tags.keys()):
            if k.startswith("COMM") and getattr(raw.tags[k], "text", None):
                comment = str(raw.tags[k].text[0])
                break
    return key, comment


def copy_tags(source: Path, stem: Path, label: str, trim: tuple[int, int] | None = None) -> None:
    try:
        import mutagen
        from mutagen.easyid3 import EasyID3
        from mutagen.flac import FLAC
        from mutagen.id3 import COMM, ID3, TKEY, TXXX, ID3NoHeaderError
    except ImportError:
        return
    try:
        easy_src = mutagen.File(source, easy=True)
        values = {k: easy_src.tags[k] for k in _EASY_KEYS if easy_src and easy_src.tags and easy_src.tags.get(k)}
        key, comment = _source_key_and_comment(source)
    except Exception:
        values, key, comment = {}, None, None
    trim_text = f"{trim[0]},{trim[1]}" if trim else None

    if stem.suffix.lower() in (".mp3", ".wav", ".aiff", ".aif"):  # all carry ID3 tags
        if stem.suffix.lower() == ".mp3":
            try:
                id3 = ID3(stem)
            except ID3NoHeaderError:
                id3 = ID3()
            target = None
        else:
            target = mutagen.File(stem)
            if target.tags is None:
                target.add_tags()
            id3 = target.tags
        for k, v in values.items():
            EasyID3.Set[k](id3, k, v)
        if key:
            id3.add(TKEY(encoding=3, text=key))
        if comment:
            id3.add(COMM(encoding=3, lang="eng", desc="", text=comment))
        id3.add(TXXX(encoding=3, desc="STEM", text=label))
        if trim_text:
            id3.add(TXXX(encoding=3, desc="STEMSPLIT_TRIM_SAMPLES", text=trim_text))
        if target is None:
            id3.save(stem)
        else:
            target.save()
    else:
        dest = FLAC(stem)
        for k, v in values.items():
            dest[k] = v
        if key:
            dest["initialkey"] = key
        if comment:
            dest["comment"] = comment
        dest["stem"] = label
        if trim_text:
            dest["stemsplit_trim_samples"] = trim_text
        dest.save()
