import csv, sys
from pathlib import Path
import numpy as np
old,new=map(Path,sys.argv[1:3])
def rows(p): return list(csv.DictReader(p.open(encoding='utf-8-sig',newline='')))
for f in sorted(old.glob('*.csv')):
    g=new/f.name
    if not g.is_file(): print('MISSING',f.name); continue
    x,y=rows(f),rows(g); assert len(x)==len(y),(f.name,len(x),len(y)); worst=('-',0.,0.)
    for k in (x[0] if x else ()):
        try: u=np.array([float(r[k]) for r in x]); v=np.array([float(r[k]) for r in y])
        except (KeyError,ValueError): continue
        m=np.abs(u).max(); d=np.abs(u-v).max()
        if m and d/m>worst[1]: worst=(k,d/m,d)
    print(f'{f.name}: column {worst[0]}, relative {worst[1]:.1e}, absolute {worst[2]:.1e}')
