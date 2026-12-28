"""Read each analysis receipt and check the actual gravity factors independently."""
from pathlib import Path
from collections import Counter
import csv,json,sys

def audit(root, out):
    with (out/'Weights.csv').open(encoding="utf-8-sig") as f:
        models=list(csv.DictReader(f))
    rows=[]
    for m in models:
        name=m['layout']
        counts=Counter()
        for domain in ('03_ESM','05_MRSM'):
            for state in ('ULS','SLS'):
                p=root/name/domain/'RUNS'/('LINEAR_FOUNDATION_'+state)
                for fn in sorted(p.glob('*/*/02_RESULTS/*.json')):
                    key=fn.relative_to(p).parts[0]
                    if fn.stem!=key:continue
                    a=json.loads(fn.read_bytes())
                    assert a['model_sha256']==m['model_sha256'] and key==a['case'] and state==a['state']
                    tag='Gravity' if key=='ULS_GRAVITY' else 'Stability' if 'STABILITY' in key else 'Earthquake'
                    d,live,roof={'Gravity':(1.2,1.5,1.5),'Stability':(.9,0.,0.),'Earthquake':(1.,.3,0.)}[tag]
                    factors={k:d for k in ('Self Weight','Wall','Partition','Floor Finish')}
                    if live:factors['Live']=live
                    if roof:factors['Roof Live']=roof
                    assert a['load_pattern_factors']==factors, (name,key,a['load_pattern_factors'])
                    counts[tag]+=1
                    rows.append(dict(layout=name,model_sha256=m['model_sha256'],state=state,case=key,action=tag,
                        clause=a['clause'],dead_factor=d,ordinary_factor=live,roof_factor=roof,
                        vertical_kN=d*float(m['dead_kN'])+live*46080+roof*720,roof_contribution_kN=roof*720))
        assert counts=={'Gravity':1,'Stability':16,'Earthquake':32},counts
    assert len({(r['layout'],r['case']) for r in rows})==len(rows)==343
    with (out/'AppliedFactors.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    print('Gravity factors reconciled',len(rows))

if __name__=='__main__':
    if not __debug__:raise RuntimeError("Enable assertions")
    audit(*map(Path,sys.argv[1:]))
