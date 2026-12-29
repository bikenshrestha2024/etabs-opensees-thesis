"""Read-only verification. Pass the Extract folder or use the folder containing this script."""
from pathlib import Path
import sys, collections, csv, gzip, math, hashlib
if not __debug__:
    raise RuntimeError('Enable assertions')
base=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent

pub=base.parents[2]/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_41'
def table(path):
    return path if path.exists() else pub/path.name

def rows(name):
    with table(base/(name+'.csv')).open(encoding='utf-8-sig',newline='') as fp:
        return list(csv.DictReader(fp))
def near(a,b):
    assert math.isclose(float(a),float(b),rel_tol=2e-6,abs_tol=1e-7),(a,b)

files=rows('Preserved')
assert {f['file']for f in files}=={'Windows.csv','Sources.csv','ReviewChecks.csv'}
for f in files:
    path=table(base/f['file'])
    prefix=path.read_bytes()[:int(f['preserved_bytes'])]
    assert hashlib.sha256(prefix).hexdigest()==f['preserved_sha256']
    assert len(rows(path.stem))==int(f['total'])==int(f['added'])+int(f['previous_rows'])
windows=rows('Windows')
sources=rows('Sources')
assert len(windows)==len(sources)==43
assert set(w['run']for w in windows)==set(s['run']for s in sources)
assert len({(w['earthquake'],w['direction'],w['layout'],w['part'])for w in windows})==43
run=windows[-1]['run']
assert run=='M0_Kocaeli_XY_ULS_1798546066635852400_17256'
assert all(windows[-1][x]==sources[-1][x]for x in ('run','model_sha256','inputs_sha256','archive_sha256'))
assert all(int(sources[-1][x])==val for x,val in [('signed_states',376),('accepted_states',3074),('plate_channels',6)])
checks=rows('ReviewChecks')
fresh=rows('NewChecks')
assert len(checks)==1911 and checks[1884:]==fresh and len(fresh)==27
assert all(r['run']==run and r['method']=='NLTHA' for r in fresh)
assert collections.Counter(r['status'] for r in fresh)=={'WITHIN':17,'REVIEW':7,'N/A':2,'NO DATA':1}
assert len([r for r in checks if r['status']=='OVER'])==1
r={x['key']:x for x in fresh}
assert len(r)==27 and r['wall_bars_concrete']['ratio']==''
peaks=rows('PeakLedger')
assert len({t['cut']for t in peaks})==len(peaks)==375
for t in peaks:
    assert t['basis']=='Simultaneous recorder' and t['run']==run
    total,plate,rc,link=[float(t[x+'_kN'])for x in ('total','plate','rc','link')]
    assert 2.125<=float(t['peak_record_s'])<=9.625001
    assert abs(total-plate-rc-link)<1e-4
    near(t['plate_fraction'],plate/total)
    near(t['dc36'],abs(total)*1.3/(.9*.6*345*36*float(t['width_m'])))
    near(t['old_dc55'],float(t['dc36'])*36/55)
peak=max(peaks,key=lambda t:float(t['dc36']))
assert [peak]==rows('Governing') and peak['cut']=='Y12_Z4-8_X6-12@4'
near(peak['dc36'],r['wall_shear_pier']['ratio'])
near(peak['peak_record_s'],r['wall_shear_pier']['time_s'])
with gzip.open(base/'BeamStrains.csv.gz','rt',encoding='utf-8-sig',newline='')as fp:
    beam=list(csv.DictReader(fp))
assert len(beam)==len(set(x['element']for x in beam))==3300
for x in beam:
    near(x['yield_ratio'],abs(float(x['signed_peak_strain']))/float(x['yield_strain']))
by_beam={}
for x in beam:
    by_beam[x['member']]=max(by_beam.get(x['member'],0),float(x['yield_ratio']))
assert len(rows('BeamPeaks'))==len(by_beam)==750
for x in rows('BeamPeaks'):
    near(x['yield_ratio'],by_beam[x['member']])
near(max(by_beam.values()),r['beam_yield']['ratio'])
assert sum(v>=1 for v in by_beam.values())==641
assert sum(float(x['yield_ratio'])>=1 for x in beam)==1255
print('Verified byte-preserved prefixes, 43 windows, 1,911 checks, 375 simultaneous cut peaks and 3,300 beam segments.')

