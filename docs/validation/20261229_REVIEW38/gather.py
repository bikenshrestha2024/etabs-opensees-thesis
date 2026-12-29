from pathlib import Path
import csv,io,json,sys,subprocess
h=Path('../outputs/Study38')
base=h.parent/'Study37/P36'; dest=h/'P36'
dest.mkdir(exist_ok=True)
for f in ['assemble.py','beam_strains.py','member_checks.py','LinearChecks.csv','M6_Loma_Prieta_Axial_replay.csv','WallM5.csv','WallSamples.csv','refresh.py']:
    raw=(base/f).read_bytes()
    if f in ['refresh.py','assemble.py']:
        raw=raw.replace(b'Study36/P36',b'Study37/P36').replace(b'=="Study37"',b'=="Study38"').replace(b'39-window',b'40-window').replace(b'len(old)==39',b'len(old)==40').replace(b'len(frozen)==40',b'len(frozen)==42')
        # Dispatcher suspended. Only admit the two independently verified completions.
        for v,cond in [('j',"!='DONE'"),('job','!="DONE"')]:
            a=f"if {v}['status']{cond}:continue" if v=='j' else 'if job["status"]!="DONE":continue'
            b=a.replace(':continue',f' and ({v}.get("layout") not in ("M5","M6") or {v}.get("direction")!="YX" or {v}.get("pair")!="Chi-Chi" or {v}.get("status")!="RUNNING"):continue')
            raw=raw.replace(a.encode(),b.encode())
    if (dest/f).exists():assert raw==(dest/f).read_bytes()
    else:(dest/f).write_bytes(raw)
def rows(f):
    with f.open(encoding='utf-8-sig',newline='') as s:return list(csv.DictReader(s))
frozen=rows(base/'Frozen.csv')
for r in rows(h/'Extra.csv'):
    label='window_04_'+r['layout']
    pub=h.parent/'Depth650_4000/Build/Published'/(label+'.json')
    r.update(archive_sha256=json.loads(pub.read_bytes())['archive']['sha256']if pub.exists()else '',label=label)
    frozen.append({k:r[k] for k in frozen[0]})
with (dest/'Frozen.csv').open('w',encoding='utf8',newline='')as fp:
    w=csv.DictWriter(fp,fieldnames=list(frozen[0]),lineterminator='\n')
    w.writeheader();w.writerows(frozen)
subprocess.run([sys.executable,'-B','-X','utf8',str(dest/'refresh.py'),*sys.argv[1:]],check=True)
