"""Preview of ADR 0025/0026 renames and moves for Music Stems. Changes nothing on disk."""
import csv, os, re, sys, collections
from pathlib import Path
sys.path.insert(0, os.path.dirname(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from stemsplit import naming, rename

ROOT = Path(sys.argv[1]); OUT = Path(sys.argv[2])
AUDIO = {'.mp3','.wav','.flac','.m4a','.aiff','.aif'}
FLAT2SHARP = {'Db':'C#','Eb':'D#','Gb':'F#','Ab':'G#','Bb':'A#','Cb':'B','Fb':'E','E#':'F','B#':'C'}

def key(k):
    m = re.fullmatch(r'([A-G])([#b♯♭]?)(maj|min|m)?', k.strip())
    if not m: return None
    note = m.group(1) + m.group(2).replace('♯','#').replace('♭','b')
    note = FLAT2SHARP.get(note, note)
    return note + ('min' if m.group(3) in ('m','min') else 'maj')

FOLDERS = [  # old top-level path prefix -> new folder (first match wins)
    ('A Thousand Faces', 'Electronic/Indie Electronic'),
    ('Loukeman', 'Electronic/Indie Electronic'),
    ('Aphex Twin', 'Electronic/Jungle'), ('Jet Set Radio', 'Electronic/Jungle'),
    ('Jungle Fall', 'Electronic/Jungle'), ('Jungle', 'Electronic/Jungle'),
    ('Electronic/Trap', 'Electronic/Trap'), ('Electronic/Indie Electronic', 'Electronic/Indie Electronic'),
    ('Garage/2-Step', 'Garage/2-Step'), ('Garage/4 Floor', 'Garage/4 Floor'),
    ('Garage/Garage New', 'Garage/Garage New'), ('Garage/Garage Old', 'Garage/Garage Old'),
    ('Hip Hop/2000\'s', 'Hip Hop/2000\'s'), ('Motown', 'R&B/Motown'), ('Pop', 'Pop'),
    ('R&B/New R&B', 'R&B/New R&B'), ('R&B/Old R&B', 'R&B/Old R&B'),
]
def folder(rel_dir):
    for old, new in FOLDERS:
        if rel_dir == old or rel_dir.startswith(old + '/'):
            return new
    return None

TYPES = r'(?P<type>vocals|tonal|drums)(?P<sub> bass| other)?'
S0023 = re.compile(TYPES + r' \[(?:(?P<key>[^\]\s]+) - )?(?P<bpm>\d{2,3})\] (?P<rest>.+)$')
S0023_NOBPM = re.compile(TYPES + r' \[(?P<key>[A-G][#b]?m?)\] (?P<rest>.+)$')
OLD_LABEL = re.compile(r'^(?P<label>vocals|vocal|tonal|drums|bass|other|minus[_ ]drums|no[_ ]drums|instrumental|acapella)\s+(?P<rest>.+)$', re.I)

def full_name(path, rest_stem):
    """Full song: reuse the stem naming parser for MIK names (so full and stems match), else tags/filename."""
    p = naming.parse_source(Path(rest_stem + '.x'))
    if p:
        k, bpm, artist, title = p
        kk = key(k)
        if not kk:
            return None, 'Camelot or odd key: ' + k
        body = f'{artist} - {title}' if artist else title
        return f'full {kk} - {bpm} {body}', ('' if artist else 'no artist found')
    m = re.match(r'^([^_]+)_([^_]+)_(\d{1,2})_(.+)$', rest_stem)
    if m:
        a, t = rename.clean_part(m[1]), rename.strip_numbers(rename.clean_part(m[4]))
        return f'full {naming.first_artist(a)} - {t}', 'not scanned by Mixed In Key; artist and title from Artist_Album_NN_Title'
    pr = rename.propose(path)
    body = pr.new_name.rsplit('.', 1)[0] if pr.source != 'none' else rest_stem
    return f'full {body}', f'not scanned by Mixed In Key; {pr.confidence}: {pr.note}'.strip('; ')

def stem_name(n_stem):
    m = S0023.match(n_stem)
    if m:
        lead = m['type'] + (m['sub'] or '')
        if m['key']:
            kk = key(m['key'])
            if not kk: return None, 'odd key ' + m['key']
            return f"{lead} {kk} - {m['bpm']} {m['rest']}", ''
        return f"{lead} {m['bpm']} {m['rest']}", 'BPM but no key'
    m = S0023_NOBPM.match(n_stem)
    if m:
        lead = m['type'] + (m['sub'] or '')
        return f"{lead} {key(m['key'])} {m['rest']}", 'key but no BPM'
    m = OLD_LABEL.match(n_stem)
    if m:
        lab = m['label'].lower().replace('_', ' ')
        lead = {'bass':'tonal bass','other':'tonal other'}.get(lab) or naming.normalise_label(lab)
        rest = m['rest']
        p = naming.parse_source(Path(rest + '.x'))
        if p:
            k, bpm, artist, title = p
            kk = key(k)
            body = f'{artist} - {title}' if artist else title
            return f'{lead} {kk} - {bpm} {body}', 'old stem name' + ('' if artist else '; no artist found')
        return f"{lead} {rename._tidy(rest)}", 'old stem name, no key/BPM'
    return None, 'unrecognised stem'

rows = []
for dp, dns, fns in os.walk(ROOT):
    dns[:] = [d for d in dns if not d.startswith('.')]
    rel_dir = os.path.relpath(dp, ROOT); rel_dir = '' if rel_dir == '.' else rel_dir
    for fn in sorted(fns):
        if fn.startswith('.'): continue
        ext = os.path.splitext(fn)[1].lower()
        if ext not in AUDIO: continue
        stem = fn[:-len(ext)]
        dest = folder(rel_dir)
        is_stem = bool(re.match(r'(vocals|tonal|drums|bass|other|minus[_ ]drums|no[_ ]drums|instrumental|acapella)\b', stem, re.I))
        if is_stem:
            new, note = stem_name(stem); kind = 'stem'
        else:
            new, note = full_name(Path(dp) / fn, stem); kind = 'full'
        if new:
            new = re.sub(r'\s+', ' ', re.sub(r'[\\/:*?"<>|]', ' ', new)).strip()
        if rel_dir.startswith("R&B/Old R&B/90's-00's"):
            note = (note + '; ' if note else '') + "from 90's-00's album folder"
        rows.append(dict(kind=kind, old_folder=rel_dir, old_name=fn,
                         new_folder=dest or rel_dir, new_name=(new + ext if new else fn),
                         note=(note or '') + ('' if dest else '; NO FOLDER RULE, left in place') + ('' if new else '; NAME NOT CHANGED'),
                         asd=os.path.exists(os.path.join(dp, fn + '.asd'))))

# Clashes: macOS is case-insensitive, so compare casefolded.
seen = collections.defaultdict(int)
for r in rows:
    k = (r['new_folder'] + '/' + r['new_name']).casefold()
    seen[k] += 1
used = set(); counts = collections.Counter()
for r in rows:
    k = (r['new_folder'] + '/' + r['new_name']).casefold()
    if seen[k] > 1:
        base, ext = os.path.splitext(r['new_name']); n = 0; cand = r['new_name']
        while (r['new_folder'] + '/' + cand).casefold() in used:
            tag = 'Alt' if n == 0 else f'Alt {chr(ord("A") + n)}'
            cand = f'{base} ({tag}){ext}'; n += 1
        if cand != r['new_name']:
            r['note'] = (r['note'] + '; ' if r['note'] else '') + 'name clash, (Alt) added; maybe a duplicate'
        r['new_name'] = cand
    used.add((r['new_folder'] + '/' + r['new_name']).casefold())

with open(OUT, 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['type', 'current folder', 'current name', 'new folder', 'new name', 'has .asd', 'notes'])
    for r in rows:
        w.writerow([r['kind'], r['old_folder'], r['old_name'], r['new_folder'], r['new_name'], 'yes' if r['asd'] else '', r['note'].strip('; ')])
c = collections.Counter((r['kind'], 'note' if r['note'] else 'clean') for r in rows)
print(len(rows), c)
print(collections.Counter(r['new_folder'] for r in rows))
