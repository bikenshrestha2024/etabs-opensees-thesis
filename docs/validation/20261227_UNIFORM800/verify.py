"""Audit the U800 evidence independently of the current working directory."""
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
    for name,n in [('Ends/FreshSources.csv',343),('Frame/U800All/Sources.csv',7),('Views/U800/Manifest.csv',7)]:
        data=read(name)
        assert len(data)==n and all(ids[r['layout']]==r['model_sha256'] for r in data)
    for name,n in [('Panels',2450),('Braces',296),('PierSizing',1575)]:
        data=read('Build/'+name+'.csv')
        assert len(data)==n and all(r['model_sha256']==ids[r['layout']] and float(r['use'])<=1 and not r['reason'] for r in data)
    assert sum(float(r['is_shear_use'])>1 for r in data)==80
    assert sum(float(r['length_over_thickness'])<4 for r in data)==700
    assert all(float(r['net_mm'])==564 and float(r['plate_mm'])==36 for r in data)
    for name,n,flags in [('BeamCages',1786,24),('ColumnCages',450,10)]:
        items=read('Build/'+name+'.csv')
        assert len(items)==n and sum(bool(r['reason']) for r in items)==flags
    assert len(read('Frame/U800All/Trials.csv'))==10
    for option,label in [('Balance','Balanced'),('Face','Near')]:
        prefix='Frame/'+option+'/'
        row,=read(prefix+'Result.csv')
        assert row['status']=='HOLD' and row['geometric_clashes']=='804' and row['cross_conflicts']=='900'
        assert all(int(row[k+'flags'])==0 for k in 'BCJ')
        assert max(float(row['maxC']),float(row['maxB']),float(row['peak_tau'])/4)<1
        for what,n in [('Beams',1786),('Columns',450),('Joints',900),('Ends',48)]:
            assert len(read(prefix+label+what+'.csv'))==n
        assert read(prefix+'Sources.csv')==read('Frame/U800All/Sources.csv')
    f=read('Frame/Balance/CornerFace.csv')
    assert sum(float(r['tau_505_MPa'])>4 for r in f)==24
    assert len({r['beam'] for r in f if float(r['tau_505_MPa'])>4})==12
    for m in ids:
        for name,n in [('Headers',100),('Piers',225),('Sources',49)]:
            a=read('Plate/U800_'+m+'_'+name+'.csv')
            assert len(a)==n and all((r.get('sha') or r.get('model_sha256'))==ids[m] for r in a)
            if name=='Headers':assert max(float(r['use']) for r in a)<1
    assert len(read('Plate/Closures.csv'))==76 and all(float(r['two_short_mm'])>0 for r in read('Plate/Closures.csv'))
    assert len(read('Plate/Jambs.csv'))==200
    assert len(read('Build/Slip.csv'))==5400
    check=read('Build/SlipOpenSees.csv')
    assert len(check)==48 and all(float(r['balance_kN'])<1e-6 and float(r['error_mm'])<1e-7 for r in check)
    assert sum(int(r['slab_openings']) for r in read('Ends/TwoLevels.csv') if r['spread']=='balanced')==240
    print('U800 loads, periods, modal equilibrium, common schedules, clearance and delivery limits verified. HOLD.')

if __name__=='__main__':
    assert __debug__
    verify()
