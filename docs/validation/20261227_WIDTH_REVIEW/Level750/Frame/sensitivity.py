"""Illustrative Fe550 interaction on the same signed load tuples, never used for design."""
from design import CAGES,rc,points,save
from itertools import combinations,product
import math
import numpy as np
from types import SimpleNamespace

def sensitivity(a,m,columns,folder):
    source=CAGES[-1]
    steel={(x,y,40 if abs(x)==abs(y) else d) for x,y,d in points(source)}
    steel.update((x,y,40)for x,y in product((-374,374),repeat=2))
    steel=sorted(steel)
    assert len(steel)==60 and sum(db==36 for x,y,db in steel)==8
    assert min(math.hypot(x-u,y-v)-(d+e)/2-max(40,1.5*max(d,e)) for (x,y,d),(u,v,e) in combinations(steel,2))>=0
    alt=SimpleNamespace(area=sum(rc.bar_area(db) for x,y,db in steel))
    assert .04<alt.area/1300**2<=.044
    curve=rc.interaction(1300,1300,[(650+y,rc.bar_area(db))for x,y,db in steel],45,550)
    rows=[]
    for r in columns:
        if r['cage']!=source.name:continue
        vals,cases=a.bending_sets(m[r['segment']],[0,4,5])
        use=rc.column_use(alt,-vals[:,0],vals[:,1],vals[:,2],size=1300,edge=56,fck=45,fy=550,height_mm=3800,curve=curve)
        i=int(np.argmax(use))
        rows.append(dict(column=r['column'],storey=r['storey'],x_m=r['x_m'],y_m=r['y_m'],adopted_ratio=r['steel_ratio'],
            adopted_biaxial=r['bending_use'],adopted_case=r['case'],sensitivity_limit=.044,trial_ratio=alt.area/1300**2,
            trial_biaxial=use[i],trial_case=a.names[cases[i]],trial_N_kN=-vals[i,0],trial_My_kNm=vals[i,1],trial_Mz_kNm=vals[i,2],
            status='INTERACTION_ONLY_ABOVE_4_PERCENT_NOT_ADOPTED'))
    if rows:
        save(folder/'ColumnSensitivity.csv',rows)
        print('4.4% cap sensitivity, 52x40+8x36 D substitutions only',len(rows),alt.area/1300**2,max(r['trial_biaxial']for r in rows),flush=True)
