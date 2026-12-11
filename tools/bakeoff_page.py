"""Write listen.html into a bake-off folder: pick a song, then flip A/B with one key while it keeps playing.

usage: python3 tools/bakeoff_page.py "/Volumes/Andy 4TB/Music Stems/Test 3/_Bakeoff 2026-12-10"
Re-run after more songs finish. Open listen.html in Safari or Chrome (both play FLAC).
"""
import json, sys, urllib.parse
from pathlib import Path

AUDIO_EXT = {".flac", ".wav", ".aif", ".aiff", ".mp3", ".m4a"}
# (row label, [(file stem, button label), ...])
ROWS = [
    ("Vocals", [("Original (vox)", "Original"), ("A (vox)", "A  current"), ("B (vox)", "B  Leap Xe")]),
    ("Tonal", [("Original (ton)", "Original"), ("A (ton)", "A  current"), ("B (ton)", "B  residual")]),
    ("Lead / backing", [("B (lead)", "Lead"), ("B (backing)", "Backing")]),
    ("Drums", [("Original (drm)", "Original"), ("A (drm)", "SW")]),
]

PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Stem bake-off</title>
<style>
body{font:15px/1.45 -apple-system,system-ui,sans-serif;max-width:760px;margin:2rem auto;padding:0 1rem;color:#1d1d1f;background:#f5f5f7}
select{font:inherit;width:100%;padding:.4rem;margin:.6rem 0 1rem}
.row{background:#fff;border:1px solid #ddd;border-radius:10px;padding:.8rem 1rem;margin:.6rem 0;display:flex;gap:.6rem;align-items:center}
.row b{flex:1}
button{font:inherit;padding:.45rem .9rem;border:1px solid #bbb;border-radius:8px;background:#fff;cursor:pointer;min-width:7.5rem}
button.on{background:#0071e3;color:#fff;border-color:#0071e3}
#bar{display:flex;gap:.6rem;align-items:center;margin:1rem 0}
#pos{flex:1} #t{font-variant-numeric:tabular-nums;color:#555;min-width:6rem;text-align:right}
.hint{color:#666;font-size:13px}
</style></head><body>
<h1>Stem bake-off</h1>
<p class="hint">Original = the app's normal split (trimmed, named). A = same SW model, untrimmed. B = new (Leap Xe vocals; tonal = mix minus Leap vocals minus SW drums).
Click any button to hear that stem from the same spot. Keys: space play/pause, 1-9 pick a button in order, ← → skip 5 s.</p>
<select id="song"></select>
<div id="bar"><button id="play">Play</button><input id="pos" type="range" min="0" max="1000" value="0"><span id="t">0:00</span></div>
<div id="rows"></div>
<script>
const SONGS=__SONGS__, ROWS=__ROWS__;
const sel=document.getElementById('song'), rows=document.getElementById('rows'), pos=document.getElementById('pos'), t=document.getElementById('t'), playBtn=document.getElementById('play');
let players={}, cur=null, playing=false;
SONGS.forEach((s,i)=>sel.add(new Option(s.name,i)));
function fmt(x){x=Math.floor(x||0);return Math.floor(x/60)+':'+String(x%60).padStart(2,'0')}
function load(i){
  Object.values(players).forEach(a=>{a.pause();a.removeAttribute('src');a.load()});
  players={}; rows.innerHTML=''; const s=SONGS[i];
  const add=(key,src,label,row)=>{const a=new Audio(src);a.preload='auto';players[key]=a;
    const b=document.createElement('button');b.textContent=label;b.dataset.k=key;b.onclick=()=>pick(key);row.appendChild(b)};
  if(s.mix){const r=document.createElement('div');r.className='row';r.innerHTML='<b>Original mix</b>';add('mix',s.mix,'Mix',r);rows.appendChild(r)}
  ROWS.forEach(([label,btns])=>{const r=document.createElement('div');r.className='row';r.innerHTML='<b>'+label+'</b>';
    btns.forEach(([k,l])=>{if(s.files[k])add(k,s.files[k],l,r)});rows.appendChild(r)});
  cur=null; pick(Object.keys(players)[0]);
}
function pick(k){
  const t0=cur?players[cur].currentTime:0; if(cur)players[cur].pause();
  cur=k; const a=players[k]; a.currentTime=t0; if(playing)a.play();
  document.querySelectorAll('#rows button').forEach(b=>b.classList.toggle('on',b.dataset.k===k));
}
function toggle(){playing=!playing;playBtn.textContent=playing?'Pause':'Play';playing?players[cur].play():players[cur].pause()}
playBtn.onclick=toggle; sel.onchange=()=>load(sel.value);
pos.oninput=()=>{const a=players[cur];if(a.duration)a.currentTime=pos.value/1000*a.duration};
setInterval(()=>{const a=cur&&players[cur];if(a&&a.duration){pos.value=a.currentTime/a.duration*1000;t.textContent=fmt(a.currentTime)+' / '+fmt(a.duration)}},200);
document.onkeydown=e=>{if(e.target.tagName==='SELECT')return;
  if(e.code==='Space'){e.preventDefault();toggle()}
  else if(/^[1-9]$/.test(e.key)){const b=document.querySelectorAll('#rows button')[e.key-1];if(b)b.click()}
  else if(e.key==='ArrowLeft'||e.key==='ArrowRight'){players[cur].currentTime+=e.key==='ArrowLeft'?-5:5}};
load(0);
</script></body></html>"""


def songs(folder: Path):
    originals = {p.stem: p for p in folder.parent.iterdir() if p.suffix.lower() in AUDIO_EXT}
    out = []
    for d in sorted(p for p in folder.iterdir() if p.is_dir() and not p.name.startswith("_")):
        files = {f.stem: urllib.parse.quote(f"{d.name}/{f.name}") for f in d.glob("*.flac")}
        if not files:
            continue
        mix = originals.get(d.name)
        out.append({"name": d.name, "files": files, "mix": urllib.parse.quote(f"../{mix.name}") if mix else None})
    return out


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    found = songs(folder)
    assert found, f"no finished songs in {folder}"
    html = PAGE.replace("__SONGS__", json.dumps(found)).replace("__ROWS__", json.dumps(ROWS))
    (folder / "listen.html").write_text(html)
    print(f"{len(found)} songs -> {folder / 'listen.html'}")
