import sys, runpy
__import__("os").environ.setdefault("STEMAPP_CUTS", "offline")  # no Deezer lookups (app/cuts.py)
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2] / "app"))
import engine as E
real_asd = E.read_asd
def fake_asd(audio):
    from pathlib import Path
    a = Path(audio)
    if __import__("os").environ.get("ASDTOOL") and a.with_name(a.name + ".asd").exists(): return real_asd(a)  # saved by the test itself (fake_asdtool.py)
    if a.suffix.lower() != ".flac" or __import__("os").environ.get("SANDBOX_NO_ASD"): return None  # NO_ASD: songs Scan only listened to (Dec 21)
    b = 0.6; return {"markers": [[-8, 0.0], [0, 8*b], [140, 8*b + 140*b]], "start": 0}
E.read_asd = fake_asd
if __import__("os").environ.get("SANDBOX_CHORDS"): import chords; chords.lv_ready = lambda: True  # its readings are saved by seed_chords.py
if __name__ == "__main__":  # its helper processes import this file too
    sys.argv = ["server.py"]
    runpy.run_path(str(__import__("pathlib").Path(__file__).resolve().parents[2] / "app" / "server.py"), run_name="__main__")
