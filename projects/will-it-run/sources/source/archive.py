"""archive.py: file the Will It Run? production in OpenGGF-Media (text sources in Git, footage as catalog rows)."""
import csv,hashlib,json,re,shutil
from pathlib import Path
W=Path('/home/farrell/code/projects/OpenGGF-Media/.worktrees/ai-will-it-run'); D=Path('/mnt/LinuxBulk/Media/Project-Captures/OGGF/will-it-run-showcase-2026-12-27')
P=W/'projects/will-it-run'; ID='will-it-run'; ROOT='will-it-run/showcase'; C=W/'catalog'
shutil.rmtree(P,ignore_errors=True); (P/'sources').mkdir(parents=True)
OUT=('PACKET.md','deliver.py','SHA256SUMS','x.txt','bluesky.txt','discord.txt','facebook.txt')
text=[f for f in sorted(D.rglob('*')) if f.is_file() and f!=D/'copy/will-it-run.toml' and f.suffix in ('.py','.sh','.toml','.keys','.txt','.cfg','.json','.md','.svg') and f.name not in OUT]
src=[]
for f in text:
    rel=f.relative_to(D); q=P/'sources'/rel; q.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(f,q); b=q.read_bytes()
    src.append(dict(path=str(q.relative_to(W)),root=ROOT,original_path=str(rel),bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),snapshot='byte-copy'))
kinds={'.mp4':'finished film','.wav':'game audio stem or render','.csv':'capture state log'}
rows=[]; seqs={}
for f in sorted(D.rglob('*')):
    if not f.is_file() or f in text or f.name in OUT or f.relative_to(D).parts[0]=='copy': continue
    rel=f.relative_to(D)
    if f.parent.name=='frames': s=seqs.setdefault(str(rel.parent),[0,0]); s[0]+=f.stat().st_size; s[1]+=1; continue
    k=kinds.get(f.suffix) or ('thumbnail' if rel.parts[0]=='thumbnails' else 'check sheet' if 'checks' in rel.parts else 'extracted status-bar face')
    rows.append([ID,ROOT,str(rel),k,f.stat().st_size,1])
rows+=[[ID,ROOT,k+'/*.png','capture frame sequence',b,n] for k,(b,n) in sorted(seqs.items())]
films='\n'.join(f'| `{n}` | `{hashlib.sha256((D/n).read_bytes()).hexdigest()}` |' for n in ('will-it-run-16x9.mp4','will-it-run-9x16.mp4'))
(P/'README.md').write_text(f'''# Will It Run? mod showcase

A 70.9-second showcase of *Will It Run?*, the example mod that plays Doom inside OpenGGF. It was approved by
the project owner on 24 December 2026 and is public on YouTube: [16:9](https://youtu.be/TqnMw2omJNw) and
[9:16](https://youtube.com/shorts/_qlNxI79zio). Produced by Claude Opus 5.6.

The film answers one question. A comment by @Redz-f3d asks "Podrá correr doom?" over Emerald Hill, the picture melts
into Doom, and the same moment comes back with Sonic. The rest shows Doom as a mod, one of the shareware WAD's own
demos, the Sonic look being switched on, five zones, the shotgun made from an old OpenGGF sound bug, and the Death Egg.

| File (external) | SHA-256 |
| --- | --- |
{films}

Both are 60 fps with 4,254 frames, -15.1 LUFS and -1.9 dBTP. Sound was checked by measurement.

## Rebuild

- [`gen.py`](sources/source/gen.py) places every shot on the beat and writes [`will-it-run.toml`](sources/source/spec/will-it-run.toml).
  [`house_style.py`](sources/source/hs/house_style.py) renders that file, and [`verify_wir.py`](sources/source/hs/verify_wir.py)
  compares the result with the takes. [`finish.sh`](sources/source/finish.sh) runs the render and both checks; its last step calls the script left out below.
- [`wir_thumbs.py`](sources/source/hs/wir_thumbs.py) makes the six covers and [`mkcopy.py`](sources/source/mkcopy.py) the copy.
- [`cap2.sh`](sources/source/cap2.sh) and [`take2.sh`](sources/source/take2.sh) record a take, one picture per tick, with
  the effects on their own track. The scripted input is in [`routes`](sources/source/routes).
- The house style also needs `tools/media/promo_kit.py` from the engine repository and the Fira Sans fonts.
- Paths in these files are the ones used during production.

## Takes

| Prefix | Mod commit | Shows |
| --- | --- | --- |
| `t-` | before `01f6b1975f` | Doom's own look, and the Emerald Hill opening |
| `u-` | `01f6b1975f` | the Sonic look with Sonic's dirt and hurt pictures |
| `x-` | `1f574a73bd` | the same, with fallen Egg Robos in place of Doom's dead marines |

The `x-` takes, and one earlier take, came from a copy of the mod with its automatic 50 Hz detection removed. That
detection reads the wall clock, so a slow capture could switch to PAL speed and drift out of time. The gameplay and
sound are otherwise the same: [`cmp.py`](sources/source/cmp.py) and [`cmpx.py`](sources/source/cmpx.py) compare the sets.

## Not included

The upload packet and the script that wrote it are internal and are left out. The footage, music, ROMs, the Doom shareware WAD, fonts and pictures taken from the games stay outside Git. The catalog
lists where the external files are. Doom belongs to id Software, and Sonic the Hedgehog belongs to Sega.
''')
b=(P/'README.md').read_bytes(); src.append(dict(path='projects/will-it-run/README.md',root='will-it-run/archive',original_path='README.md',bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),snapshot='authored in this archive'))
def dump(n,f):
    p=C/n; raw=p.read_text(); d=f(json.loads(raw)); ind=len(re.search(r'\n( +)',raw).group(1)); p.write_text(json.dumps(d,indent=ind,ensure_ascii='\\u' in raw)+('\n' if raw.endswith('\n') else ''))
dump('roots.json',lambda d:[r for r in d if not r['id'].startswith(ID+'/')]+[dict(id=ROOT,original=str(D),archive='projects/will-it-run/sources'),dict(id=ID+'/archive',original='(authored in this archive)',archive='projects/will-it-run')])
dump('sources.json',lambda d:[r for r in d if not r['root'].startswith(ID+'/')]+src)
dump('projects.json',lambda d:[r for r in d if r['id']!=ID]+[dict(id=ID,title='Will It Run? mod showcase: Doom inside OpenGGF',notes='Published on YouTube December 2026; 70.9 s in 16:9 and 9:16; sound measured only',source_files=len(src),catalog_entries=len(rows))])
a=C/'assets.csv'; nl='\n'
keep=[l for l in a.read_bytes().splitlines(keepends=True) if not l.startswith(ID.encode()+b',')]
import io; o=io.StringIO(); csv.writer(o,lineterminator=nl).writerows(rows); a.write_bytes(b''.join(keep)+o.getvalue().encode())
r=W/'README.md'; s=r.read_text(); n=len(json.loads((C/'projects.json').read_text())); ns=len(json.loads((C/'sources.json').read_text()))
s=re.sub(r'\*\*\d+ production groups · [\d,]+ preserved source files',f'**{n} production groups · {ns:,} preserved source files',s)
s='\n'.join(l for l in s.split('\n') if '(projects/will-it-run/)' not in l).replace('| --- | ---: | ---: |\n',f'| --- | ---: | ---: |\n| [Will It Run? mod showcase: Doom inside OpenGGF](projects/will-it-run/) | {len(src)} | {len(rows)} |\n',1); r.write_text(s)
print(len(src),'sources',len(rows),'assets')
