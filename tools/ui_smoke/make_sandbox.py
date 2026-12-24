"""Builds a pretend library for the UI smoke test: 6 synthetic 100 BPM songs with stems, beats and parts, scanned and
waiting in Learn. Nothing here touches a real library. Run by run.sh."""
import os, sys, json
from pathlib import Path
import numpy as np, soundfile as sf
SB = Path(os.environ.get("SB", "/tmp/stemapp-sandbox"))
R = SB / "Music Stems"; S = SB / "state"
os.environ.update(STEMAPP_ROOT=str(R), STEMAPP_STATE=str(S), STEMAPP_HOME=str(SB / "Stem App"), STEMAPP_NOTEBOOKS=str(SB / "nb"))
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2] / "app"))
import engine as E
sr = int(os.environ.get("SANDBOX_SR", 22050)); bpm = 100.0; beat = 60/bpm
songs = [("Alina Baraz","Night and Morning","A#m"),("Alina Baraz","Electric Khalid","A#m"),("Ariana Grande","Break Up With Your Girlfriend Im Bored","Am"),("Billie Eilish","Getting Older","G"),("FKA twigs","Glass & Patron","F#m"),("Janet Jackson","When I Think Of You","C")]
d = R/"R&B"/"New R&B"; (d/"Stems").mkdir(parents=True, exist_ok=True)
(R/"Classic Rock & Pop"/"70's").mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(1)
dur = float(os.environ.get("SANDBOX_DUR", 90.0));  # SANDBOX_DUR/SANDBOX_SR: longer, real-rate songs for tools/ui_smoke/warpspeed.js
n = int(dur*sr); t = np.arange(n)/sr
rels=[]
for i,(a,ti,k) in enumerate(songs):
    base = f"{a} - {ti} - {k}"
    lead = 8*beat  # 2 bars intro
    kick = np.zeros(n)
    for bt in np.arange(lead, dur, beat):
        j=int(bt*sr); m=min(n,j+2000); kick[j:m]+=np.exp(-np.arange(m-j)/300)*np.sin(2*np.pi*60*np.arange(m-j)/sr)
    ton = np.zeros(n)  # a plucked chord on every beat from the start (Scan's Tonal hits are clear attacks only, Andy Dec 23)
    for bt in np.arange(0, dur, beat):
        j=int(bt*sr); m=min(n,j+int(beat*sr)); u=np.arange(m-j)/sr; ton[j:m]+=0.25*np.exp(-u*9)*np.sin(2*np.pi*(220+20*i)*u)
    vox = 0.15*np.sin(2*np.pi*440*t)*(t>lead+16*beat)
    full = (kick*0.8+ton+vox+0.02*rng.standard_normal(n)).astype(np.float32)
    for tag,x in [("drm",kick),("ton",ton),("vox",vox)]:
        sf.write(d/"Stems"/f"{base} ({tag}).flac", np.c_[x,x].astype(np.float32), sr)
    sf.write(d/f"{base}.flac", np.c_[full,full], sr)
    song = d/f"{base}.flac"
    b = np.arange(0, dur, beat); dn = b[::4]
    E.store_beats(song, b, dn, "", model="md_beat_this")
    rels.append(E.path_to_rel(song))
E.tray_add(rels)
for r in rels:
    try:
        E.save_mark(E.rel_to_path(r), drop=8*beat, intro="none", fills=[], meter="Straight 4",
             parts=[{"b":-8,"name":"Intro"},{"b":0,"name":"Pre"},{"b":16,"name":"Chorus"},{"b":48,"name":"Verse"}])
    except Exception as e: print("save", r, e)
    E.tray_update(r, st="done", beats_by="md_beat_this", scan_v=E.SCAN_VERSION, scan_sig=E.scan_sig(E.rel_to_path(r)))  # heard by md_beat_this (Check uses only those, Andy Dec 21), by today's Scan (else it says Old scan)
print(rels)
