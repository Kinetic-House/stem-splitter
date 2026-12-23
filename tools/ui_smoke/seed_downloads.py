# Seed a pretend Soulseek folder (2 filed-ready songs, one with no genre, one still downloading) and one older song
# Scan heard with the old Beat This, for downloads.test.js (Andy's grill Dec 23). Usage: python3 seed_downloads.py <sandbox>
import os, sys, time, json, numpy as np, soundfile as sf
from pathlib import Path
SB = Path(sys.argv[1]); now = time.time()
def song(p, tags, old=True):
    p.parent.mkdir(parents=True, exist_ok=True)
    sr = 22050; t = np.arange(sr * 8) / sr; x = (0.2 * np.sin(2 * np.pi * 220 * t)).astype("float32")
    sf.write(str(p), np.stack([x, x], 1), sr, format="FLAC")
    from mutagen.flac import FLAC
    f = FLAC(str(p))
    for k, v in tags.items(): f[k] = v
    f.save()
    if old: os.utime(p, (now - 120, now - 120))
c = SB / "Soulseek" / "complete"
song(c / "soulfan77" / "Marvin Gaye - What's Going On (1971) [FLAC]" / "07 - Inner City Blues.flac", {"artist": "Marvin Gaye", "title": "Inner City Blues", "album": "What's Going On", "date": "1971", "genre": "Soul"})
song(c / "soulfan77" / "Marvin Gaye - What's Going On (1971) [FLAC]" / "05 - Mercy Mercy Me.flac", {"artist": "Marvin Gaye", "title": "Mercy Mercy Me", "album": "What's Going On", "date": "1971", "genre": "Soul"})
song(c / "vinylhead" / "Steely Dan - Aja" / "03 - Peg.flac", {"artist": "Steely Dan", "title": "Peg", "album": "Aja", "date": "1977", "genre": "Rock"})
song(c / "digger" / "Unknown Band - Demo" / "01 - Lost Tape.flac", {"artist": "Zzyzx Unknown Band", "title": "Lost Tape", "album": "Demo", "date": "1974"})
inc = SB / "Soulseek" / "incomplete"; inc.mkdir(parents=True, exist_ok=True)
(inc / "INCOMPLETE123 04 - Use Me.flac").write_bytes(b"\0" * 1000)
song(c / "vinylhead" / "Shuggie Otis - Inspiration Information" / "02 - Strawberry Letter 23.flac", {"artist": "Shuggie Otis", "title": "Strawberry Letter 23", "genre": "Soul"}, old=False)
s = SB / "state" / "settings.json"; d = json.loads(s.read_text()) if s.exists() else {}
d["downloads"] = str(c); d["downloadsIncomplete"] = str(inc); d["autoFile"] = True; s.write_text(json.dumps(d))
t = SB / "state" / "tray.json"; rows = json.loads(t.read_text())
for x in rows:
    if "When I Think Of You" in x["rel"]: x["beats_by"] = "beat_this"
t.write_text(json.dumps(rows))
