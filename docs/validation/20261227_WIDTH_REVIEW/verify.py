"""Verify the common schedules, model identities and comparison tables before reporting.
Successful validation certifies consistency only. No time histories are authorized here.
"""
from pathlib import Path
import csv, math, hashlib, argparse
from collections import Counter

root = Path(__file__).resolve().parent
base = root if (root / "Level750").is_dir() else root.parent
widths = (750, 800)
names = [f'M{i}' for i in range(7)]

def read(w, key):
    with (base/f'Level{w}'/(key+'.csv')).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def peak(rows, k):
    return max(float(r[k]) for r in rows)

def near(a,b):
    assert math.isclose(float(a),float(b),rel_tol=1e-9,abs_tol=1e-5),(a,b)

def sha(path):
    with path.open('rb') as fh:
        return hashlib.file_digest(fh,'sha256').hexdigest()

def verify(w, native=False):
    folder = base/f'Level{w}'
    def load(name,n=None):
        data=read(w,name)
        if n is not None:
            assert len(data)==n, (name,n,len(data))
        for a in data:
            if 'model_sha256' in a:
                assert a['model_sha256']==hashes[a['layout']], (name,a['layout'])
        return data
    weights=read(w,'Build/Weights')
    assert [a['layout'] for a in weights]==names
    hashes={a['layout']:a['model_sha256'] for a in weights}
    assert len(set(hashes.values()))==7
    for a in weights:
        near(a['reactions_kN'],a['full_D_L_kN'])
        near(a['live_kN'],46800)
        near(a['level25_roof_kN'],720)
        near(a['level25_other_kN'],0)
        near(a['model_D_03L_kN'],float(a['dead_kN'])+24*480*4*.30)
    comp=load('Build/Components',7)
    for a,r in zip(weights,comp,strict=True):
        assert a['layout']==r['layout']
        near(a['dead_kN'],float(r['total_self_kN'])+25*(1044+1440))
        near(r['Studs_kN'],570.826343)
    assignments=load('Build/Assignments',175)
    assert len({(r['layout'],r['level']) for r in assignments})==175
    for r in assignments:
        top=r['level']=='25'
        for key,v in zip(['line_wall','finish','partition','occupied','roof','factored_live_for_mass'],
                         [1044,720,720,0 if top else 1920,720 if top else 0,0 if top else 576]):
            near(r[key+'_kN'],v)
    assert all(r['status']=='PASS' for r in load('Build/Paths',42))
    jobs=load('Build/Jobs',91)
    assert len({(r['layout'],r['stage']) for r in jobs if r['status']=='DONE'})==91
    factors=load('Build/AppliedFactors',343)
    assert Counter(r['layout'] for r in factors)==dict.fromkeys(names,49)
    for a in load('Build/Periods',28):
        assert (a['ESM_eligible']=='True') == (a['state']=='SLS')
        near(a['used_s'], min(float(a['rayleigh_s']),float(a['cap_s'])))
        near(a['cap_s'],1.25*float(a['empirical_s']))
    spectrum=load('Build/Spectrum',84)
    assert peak(spectrum,'corrected_CQC_pct')<.001
    assert len(load('Build/Modal'))==3360
    for key,n in [('Build/Braces',296),('Build/Panels',2450),('Build/PierSizing',1575),
                  ('Frame/Sources',7),('Plate/Identity',7),('Plate/ShortSegments',700),
                  ('Plate/Headers',700),('Plate/Routes',200),('Frame/Columns',450),('Frame/Joints',900)]:
        load(key,n)
    for a in load('Plate/Evidence'):
        assert a['sha256']==sha(folder/'Plate'/a['file']),a['file']
    for a in load('Plate/Identity'):
        near(a['beam_mm'],w)
    frame=load('Frame/Result',1)[0]
    beams=load('Frame/Beams',1786)
    assert len({(a['beam'],a['zone']) for a in beams})==1786
    near(frame['maxB'],peak(beams,'use'))
    near(frame['peak_tau'],peak(beams,'tau_MPa'))
    assert int(frame['Bflags'])==sum(bool(a['reason']) for a in beams)
    assert float(frame['max_steel_ratio'])<=.04
    ends={r['check']:r for r in load('Ends/Checks')}
    for key,src in [('gravity_net_30','ColumnContact'),('all_six_full','WallContact')]:
        a=ends[key]
        details=load('Ends/'+src,int(a['count']))
        near(a['peak'],peak(details,key))
        assert int(a['exceed'])==sum(float(v[key])>1 for v in details)
    views=load(f'Views/U{w}/Manifest',7)
    assert sum(int(a['ifc_objects']) for a in views)==15076
    for a in views:
        name=a['layout']
        assert a['ordinary_beams']=='750' and a['columns']=='450' and a['coupling_beams']=='100'
        if native:
            files=folder/f'Views/U{w}'/name
            for suffix in ('ifc','osmodel','ospj'):
                file,=files.glob('*.'+suffix)
                assert sha(file)==a[suffix+'_sha256'],file
    def compare(name):
        with (root/(name+'.csv')).open(encoding='utf-8-sig') as f:
            return [r for r in csv.DictReader(f) if int(r['width_mm'])==w]
    for r in compare('DirectionInputs'):
        assert hashes[r['layout']]==r['model_sha256']
    families={r['family']:r for r in compare('ColumnSummary')
              if r['layout']==r['state']==r['axis']=='ALL'}
    assert int(families['ALL']['exceeds'])==int(frame['Cflags'])
    assert families['ESM']['exceeds']==families['ALL']['exceeds']=='10'
    assert all(families[k]['exceeds']=='0' for k in ['GRAVITY','MRSM','FRAME25'])
    near(families['ALL']['peak_use'],frame['maxC_biaxial'])
    count=Counter(a['branch'] for a in compare('BeamDrivers'))
    assert count=={'SUPPORT':int(frame['Bflags']),'BOTH_MAX':int(frame['max_pull_flags'])}
    print(w,'verified',len(jobs),'stages',len(beams),'zones. NLTHA HOLD.')
    return weights,comp

def main():
    if not __debug__:raise ValueError('Enable assertions')
    cli=argparse.ArgumentParser()
    cli.add_argument('--native',action='store_true',help='Also verify the 42 exported IFC and Studio files')
    args=cli.parse_args()
    (a,p),(b,q)=[verify(w,args.native) for w in widths]
    assert len({row['model_sha256'] for row in a+b})==14
    for s,t,i,j in zip(a,b,p,q,strict=True):
        diff=float(j['Beams_kN'])-float(i['Beams_kN'])
        near(diff,4608.01394375)
        for k in ('dead_kN','active_Table5_kN','full_D_L_kN'):
            near(float(t[k])-float(s[k]),diff)
        for k in ('Columns','Wall_concrete','Slabs','Coupling_beams','P36','CHS','Studs','Receiver','Device_host_reserve'):
            near(i[k+'_kN'],j[k+'_kN'])
    print('Independent model hashes and equal non-beam component weights verified.')

if __name__=='__main__':
    main()
