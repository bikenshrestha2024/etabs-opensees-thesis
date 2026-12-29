"""Archive completed M1 combination files while later stages continue independently."""
import zipfile
from audit29 import *
label='M1'
folder=trial/'Cases'/label/'05_MRSM/RUNS/LINEAR_FOUNDATION_ULS'
build=read(trial/'Build/BuiltM1.json')
files=sorted(folder.rglob('Linear_Combination_Source.json'))
assert len(files)==16 and len({sha(p)for p in files})==1
s=read(files[0])
assert s['model_sha256']==build['model_sha256'] and s['config_sha256']==build['config']
assert s['modal']['modes']==s['modal']['modes_recovered']==96
assert s['limit_state']=='ULS' and s['method']=='MRSM' and s['wall_concrete']=='BESIDE_PLATE'
assert s['modal']['highest_frequency_hz']<33 and min(s['modal']['mass_percent'].values())>=90
assert len(set(s['physical_supports']))==32
checks=[]
with zipfile.ZipFile(evidence/'M1_ULS_Forces.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=4)as z:
    assert not any(t in files[0].read_bytes()for t in (b'C:',b'D:',b'Users/'))
    z.write(files[0],'Source.json')
    for f in files:
        file,=f.parent.glob('MRSM*.csv')
        name=file.stem;resp=rows(file)
        assert len(resp)==33 and {r['support_tag']for r in resp}==set(map(str,s['physical_supports']))|{'GLOBAL_RESULTANT'}
        assert all(r['combination']==name for r in resp)
        assert all(math.isfinite(float(r[c]))for r in resp for c in list(r)[2:8])
        z.write(file,name+'/Supports.csv')
        row=dict(layout='M1',combination=name,modes=96,UX=s['modal']['mass_percent']['X'],UY=s['modal']['mass_percent']['Y'],support_sha256=sha(file))
        for item,tag,keys in [('Native_Wall_Section_Actions.csv','walls',('member','z_low_m','z_high_m','cut')),
                              ('Native_Member_Component_Envelopes.csv','frames',('tag','cut'))]:
            p=f.parent/item
            a=rows(p)
            assert len(a)>0 and len({tuple(r[k]for k in keys)for r in a})==len(a)
            assert all(r['combination']==name and r['scope']=='CQC_COMPONENT_ENVELOPE_NOT_CONCURRENT' for r in a)
            assert all(math.isfinite(float(r[k]))for r in a for k in list(r)[-6:])
            z.write(p,name+'/'+item)
            row.update({tag:len(a),tag+'_sha256':sha(p)})
        checks.append(row)
write(dest/'M1Combinations.csv',checks)
print('M1',len(checks),checks[0]['frames'],checks[0]['walls'])
