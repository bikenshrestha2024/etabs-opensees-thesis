"""Read corrected weights and emit receiver checks only. No in-place solver changes."""
import csv
from pathlib import Path
OUT=Path(__file__).resolve().parent
BASE=OUT.parent
if BASE.name not in ('Level750','Level800'):
    raise RuntimeError('Place the receiver scripts in ../outputs/Level750/Ends or ../outputs/Level800/Ends')
WIDTH=int(BASE.name[-3:])
STUDY=BASE/f'U{WIDTH}'
H=3.8
SIDE=H-.140-1.5/2
HEAD=H-1.-.050-.590/2
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def save(p,r):
    assert r and p not in ('Mass','Summary') and p.isalnum()
    with (OUT/(p+'.csv')).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,r[0],lineterminator='\n')
        w.writeheader()
        w.writerows(r)
