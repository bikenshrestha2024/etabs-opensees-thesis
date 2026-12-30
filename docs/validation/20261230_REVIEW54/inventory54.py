"""Review archived assignments. [REF docs/source/docs/validation/20261230_REVIEW54/inventory54.py.md]"""
import hashlib
import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'20261230_REVIEW53'))
from coupling53 import rev, root, rows, read, out, check

q = out/'Study54/Review'
plates = {x['job']:x for x in rows(q/'Plate54.csv')}
data = []
for w in rows(rev/'REVIEW_52/Windows.csv'):
    if w['variant']=='Critical':
        continue
    f = root(w)/'NONLINEAR_RC'/w['axis']/'Nonlinear_Member_Inventory.json'
    inv = read(f)
    p = plates[w['job']]
    counts = {x['category']:x['nonlinear'] for x in inv['members']}
    check(all(x['elements']==x['nonlinear'] for x in inv['members']) and
          len(counts)==6 and not inv['problems'], w['job'])
    check(inv['other_elements']['ASDShellQ4']==int(p['pairs'])==3200,w['job'])
    data.append(dict(job=w['job'],layout=w['layout'],series=w['variant'],motion=w['event']+' '+w['axis'],
                     EA=inv['beam_axial']['ratio'],beam=counts['BEAM'],column=counts['COLUMN'],
                     wall=counts['WALL'],plate=p['pairs'],hinge=counts['COUPLING BEAM'],
                     brace=counts['STEEL BRACE'],FVD=counts['DAMPER'],elastic_arms=p['rc_arms'],
                     embedded=p['embedded'],sha256=hashlib.sha256(f.read_bytes()).hexdigest()))
check(len(data)==59,len(data))
pd.DataFrame(data).to_csv(q/'Inventory54.csv',index=False,lineterminator='\n')
