"""Copy tags (artist, title, and Mixed In Key's key/BPM/energy) from the source onto a stem."""

from __future__ import annotations

from pathlib import Path

_EASY_KEYS = ("artist", "title", "album", "genre", "date", "bpm")


def copy_tags(source: Path, stem_flac: Path, label: str, trim: tuple[int, int] | None = None) -> None:
    try:
        import mutagen
        from mutagen.flac import FLAC
    except ImportError:
        return
    dest = FLAC(stem_flac)
    try:
        easy = mutagen.File(source, easy=True)
        if easy and easy.tags:
            for k in _EASY_KEYS:
                if easy.tags.get(k):
                    dest[k] = easy.tags[k]
        raw = mutagen.File(source)
        if raw and raw.tags:
            # Mixed In Key writes the key to TKEY (ID3) / INITIALKEY (Vorbis/MP4 freeform)
            # and energy to the comment field.
            for frame in ("TKEY", "INITIALKEY", "initialkey"):
                if frame in raw.tags:
                    v = raw.tags[frame]
                    dest["initialkey"] = str(v.text[0] if hasattr(v, "text") else v[0])
                    break
            for k in list(raw.tags.keys()):
                if k.startswith("COMM") and hasattr(raw.tags[k], "text") and raw.tags[k].text:
                    dest["comment"] = str(raw.tags[k].text[0])
                    break
    except Exception:
        pass
    dest["stem"] = label
    if trim:
        dest["stemsplit_trim_samples"] = f"{trim[0]},{trim[1]}"
    dest.save()
