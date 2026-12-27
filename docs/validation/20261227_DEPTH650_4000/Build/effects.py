"""Compare the complete design changes. This comparison does not isolate the effect of height."""
import csv
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def read(path):
    with path.open(encoding='utf-8-sig')as fp:
        rows=list(csv.DictReader(fp))
        by={(r['layout'],r['state'],r['axis']):r for r in rows}
        assert len(by)==len(rows)==28
        return by
new=read(root/'Build/Comparison.csv')
rows=[]
for study in ('U900_4000','Selective650_4000'):
    old=read(root.parent/study/'Build/Comparison.csv')
    for k,r in sorted(new.items()):
        a=old[k]
        assert a['model_sha256']!=r['model_sha256']
        row=dict(layout=k[0],state=k[1],axis=k[2],reference=study,model_sha256=r['model_sha256'],reference_sha256=a['model_sha256'])
        for name in ('active_weight_kN','T1_s','rayleigh_s','used_s','ESM_kN','spectral_shear_kN','spectral_drift_pct','theta'):
            row['reference_'+name]=float(a[name])
            row['current_'+name]=float(r[name])
            row['change_percent_'+name]=100*(float(r[name])/float(a[name])-1)
        rows.append(row)
with (root/'Build/Effects.csv').open('w',encoding='utf8',newline='')as f:
    w=csv.DictWriter(f,rows[0],lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
for key in ('T1_s','spectral_drift_pct','spectral_shear_kN','active_weight_kN'):
    x=[r['change_percent_'+key] for r in rows if r['state']=='ULS' and r['reference']=='Selective650_4000']
    print(key,min(x),max(x))
