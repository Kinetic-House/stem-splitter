"""Tiny tag reader (FLAC vorbis comments, MP3 ID3v2, M4A ilst) so no mutagen is needed."""
import struct
def _flac(f):
    if f.read(4)!=b'fLaC': return {}
    while True:
        h=f.read(4)
        if len(h)<4: return {}
        last=h[0]&0x80; t=h[0]&0x7f; n=int.from_bytes(h[1:],'big')
        if t==4:
            d=f.read(n); o=0
            vl=struct.unpack_from('<I',d,o)[0]; o+=4+vl
            cnt=struct.unpack_from('<I',d,o)[0]; o+=4; out={}
            for _ in range(cnt):
                l=struct.unpack_from('<I',d,o)[0]; o+=4
                kv=d[o:o+l].decode('utf8','replace'); o+=l
                if '=' in kv:
                    k,v=kv.split('=',1); out.setdefault(k.lower(),v)
            return out
        f.seek(n,1)
        if last: return {}
def _syncsafe(b): return (b[0]<<21)|(b[1]<<14)|(b[2]<<7)|b[3]
def _dec(b):
    if not b: return ''
    enc,b=b[0],b[1:]
    try:
        if enc==0: s=b.decode('latin1')
        elif enc==1: s=b.decode('utf-16')
        elif enc==2: s=b.decode('utf-16-be')
        else: s=b.decode('utf8')
    except Exception: s=b.decode('latin1','replace')
    return s.split('\x00')[0].strip()
def _id3(f):
    h=f.read(10)
    if h[:3]!=b'ID3': return {}
    ver=h[3]; size=_syncsafe(h[6:10]); d=f.read(size); o=0; out={}
    want={b'TPE1':'artist',b'TIT2':'title',b'TP1':'artist',b'TT2':'title'}
    while o<len(d)-10:
        if ver==2:
            fid=d[o:o+3]; n=int.from_bytes(d[o+3:o+6],'big'); o+=6
        else:
            fid=d[o:o+4]; n=_syncsafe(d[o+4:o+8]) if ver==4 else int.from_bytes(d[o+4:o+8],'big'); o+=10
        if not fid.strip(b'\x00') or n<=0: break
        if fid in want: out.setdefault(want[fid],_dec(d[o:o+n]))
        o+=n
    return out
def _m4a(f):
    data=f.read(8_000_000); out={}
    for tag,name in ((b'\xa9ART','artist'),(b'\xa9nam','title')):
        i=data.find(tag+b'\x00\x00')
        i=data.find(tag)
        while i!=-1:
            j=data.find(b'data',i,i+40)
            if j!=-1:
                n=int.from_bytes(data[j-4:j],'big'); out[name]=data[j+12:j-4+n].decode('utf8','replace'); break
            i=data.find(tag,i+1)
    return out
def read(path):
    try:
        with open(path,'rb') as f:
            s=str(path).lower()
            if s.endswith('.flac'): d=_flac(f)
            elif s.endswith('.mp3'): d=_id3(f)
            elif s.endswith('.m4a'): d=_m4a(f)
            else: d={}
        return d.get('artist') or None, d.get('title') or None
    except Exception:
        return None, None
