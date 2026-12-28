"""Read-only verification of the 17-window P36 snapshot and separate Taper17 trials."""
import csv, gzip, hashlib, io, json, math, zipfile
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parent
book=root.parents[2]/"REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TAPER17_M0_FVD"
def read(f):
    with f.open(encoding='utf-8-sig',newline='') as s:return list(csv.DictReader(s))
def verify():
    if not __debug__:raise RuntimeError('Assertions required')
    windows=read(book/'Windows.csv')
    identities={w['layout']:w['model_sha256'] for w in windows}
    assert len(windows)==17 and len(identities)==7 and all(len(w['archive_sha256'])==64 for w in windows)
    rows=read(root/'Study20/MethodChecks17.csv')
    assert len(rows)==1121
    for x in rows:
        assert identities[x['layout']]==x['model_sha256']
        if x['status'] in ('NO DATA','N/A'):
            assert not x['ratio']
            continue
        r=float(x['ratio'])
        assert 0<=r<math.inf and (r>1)==(x['status'] in ('REVIEW','OVER'))
        if x['demand'] and x['capacity']:
            assert math.isclose(r,abs(float(x['demand']))/float(x['capacity']),rel_tol=.00002,abs_tol=1.e-7)
    assert len([x for x in rows if x['method']=='NLTHA' and x['status']=='REVIEW'])==195
    with gzip.open(root/'Trace20/BeamStrains.csv.gz','rt',encoding='utf-8-sig')as data:
        counts=Counter()
        for t in csv.DictReader(data):
            assert math.isclose(float(t['yield_ratio']),abs(float(t['signed_peak_strain']))/float(t['yield_strain']),rel_tol=2.e-6)
            counts[t['run']]+=1
    assert counts=={w['run']:3300 for w in windows}
    for p in (root/'Taper17').glob('*.zip'):
        with zipfile.ZipFile(p)as z:
            assert z.testzip() is None
            if 'Manifest.json' in z.namelist():
                meta=json.loads(z.read('Manifest.json'))
                for k,v in meta['sha256'].items():assert hashlib.sha256(z.read(k)).hexdigest()==v
    for row in read(book/'Taper17_ULS.csv'):
        assert row['model_sha256']!=identities[row['layout']]
        with zipfile.ZipFile(root/'Taper17'/(row['layout']+'_ULS_spectra.zip'))as z:
            data=json.loads(z.read('MRSM_Results_V132.json'))[row['case']]
        assert data['model_sha256']==row['model_sha256']
        assert data['mass_participation_percent']==float(row['mass_pct'])>=90
        assert math.isclose(float(row['scaled_kN']),data['scaled_modal_base_shear_kN'])
        assert math.isclose(float(row['drift_pct']),100*max(x['design_drift_ratio']for x in data['stories']))
    assert len(read(book/'FVD_splits.csv'))==4091
    assert [int(t['beam_over'])for t in read(book/'Taper17_Trial.csv')]==[2,0,0,2,0,0,0]
    for p in list(book.glob('*.xlsx'))+list(book.glob('*.docx')):
        with zipfile.ZipFile(p)as z:assert z.testzip() is None
    print('Verified 1,121 method checks, 56,100 beam strain envelopes, seven trials, two ULS spectra sets and 4,091 device schedules.')
if __name__=='__main__':verify()
