"""Audit the U700 evidence independently of the current working directory."""
from pathlib import Path
import csv, math
from collections import Counter
base=Path(__file__).resolve().parent

def read(name):
    with (base/name).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

def verify():
    active=read('Build/Weights.csv')
    ids={r['layout']:r['model_sha256'] for r in active}
    assert len(set(ids.values()))==len(ids)==len(active)==7
    jobs=read('Build/Jobs.csv')
    assert len(jobs)==91 and len({(j['layout'],j['stage']) for j in jobs})==91
    assert all(r['status']=='DONE' and ids[r['layout']]==r['model_sha256'] for r in jobs)
    assert max(abs(float(r['residual_kN'])) for r in active)<1e-4
    p=read('Build/Periods.csv')
    assert len(p)==len({(r['layout'],r['state'],r['axis']) for r in p})==28
    for r in p:
        assert math.isclose(float(r['used_s']),min(float(r['cap_s']),float(r['rayleigh_s'])),abs_tol=1e-6)
        assert float(r['mass_pct'])>=90 and r['ESM_eligible']==str(r['state']=='SLS')
    cases=read('Build/Spectrum.csv')
    assert len(cases)==84 and all(float(r['corrected_CQC_pct'])<.001 and ids[r['layout']]==r['model_sha256'] for r in cases)
    assert len(read('Build/Modal.csv'))==3360
    for name,n in [('Ends/FreshSources.csv',343),('Frame/U700All/Sources.csv',7),('Views/U700/Manifest.csv',7)]:
        data=read(name)
        assert len(data)==n and all(ids[r['layout']]==r['model_sha256'] for r in data)
    a=read('Plate/AngleHeaders.csv')
    assert len(a)==700 and {r['layout'] for r in a if float(r['initial_use'])>1}=={'M5'}
    assert len([r for r in a if float(r['initial_use'])>1])==4
    assert len(read('Plate/AngleJambs.csv'))==200
    assert len(read('Build/JointBands.csv'))==1100
    for name,n,flags in [('BeamCages',1786,116),('ColumnCages',450,10)]:
        items=read('Build/'+name+'.csv')
        assert len(items)==n and sum(bool(r['reason']) for r in items)==flags
    frames=read('Frame/U700All/Trials.csv')
    assert len(frames)==6 and all(int(r['failed_C'])>0 for r in frames)
    assert sum(float(r['mid_margin_mm'])<0 for r in read('Ends/Alternatives.csv'))==2
    print('U700 identifiers, loads, periods, modal cases, detailing and failure ledger verified. HOLD.')

if __name__=='__main__':
    assert __debug__
    verify()
