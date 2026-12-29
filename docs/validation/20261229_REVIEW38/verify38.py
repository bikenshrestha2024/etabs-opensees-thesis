"""Check archived Review 38 evidence without importing a solver. Run from repository root."""
import collections
import csv
import gzip
import hashlib
import math
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

if not __debug__:
    raise RuntimeError("Do not disable assertions")

here = Path(__file__).resolve().parent
root = here.parents[2]
pub = root / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_38"


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def data(name):
    return read(pub / (name + ".csv"))


def compressed(name):
    with gzip.open(here / (name + ".csv.gz"), "rt", encoding="utf-8-sig", newline="") as s:
        yield from csv.DictReader(s)


def near(a, b, eps=1e-7):
    assert math.isclose(float(a),float(b),rel_tol=eps,abs_tol=eps), (a,b)



def coverage():
    windows=data('Windows')
    assert len(windows)==len({r['run']for r in windows})==len({r['archive_sha256'] for r in windows})==42
    assert len({(r['layout'],r['earthquake'],r['direction'])for r in windows})==42
    assert all(len(r['archive_sha256'])==64 and r['archive_url'].endswith('.zip')for r in windows)
    hashes={r['run']:r['model_sha256'] for r in windows}
    assert len(set(hashes.values()))==7
    for n in ('Coverage','PanelAudit','CriticalPier','Governing','BeamWindows','Headers'):
        a=data(n)
        assert len(a)==42 and {r['run']for r in a}==hashes.keys()
    for r in data('PanelAudit'):
        assert int(r['pairs'])==3200 and int(r['piers'])==225 and int(r['strips'])==16000
        near(float(r['net_RC_mm'])+float(r['steel_mm']),600)
        assert hashes[r['run']]==r['model_sha256']
    checks=data('ReviewChecks')
    assert len(checks)==1884 and len(data('Sizing'))==2786
    assert len({tuple(r[k]for k in 'layout method member check run key object storey'.split())for r in checks})==1884
    for r in checks:
        if r['method']=='NLTHA':assert hashes[r['run']]==r['model_sha256']
        if r['status']in ('N/A','NO DATA'):assert not r['ratio']
        elif r['role']=='Screen':assert (float(r['ratio'])>1)==(r['status']=='OVER')
    over,=[r for r in checks if r['status']=='OVER']
    assert over['run'].startswith('M5_Gorkha_XY') and over['key']=='wall_shear_pier'
    near(over['ratio'],1.0518206368)
    group=data('AllMembers')
    assert len(group)==len({(r['layout'],r['member'])for r in group})==49
    assert [sum(int(r[k])for r in group)for k in ('within','exceeded','missing','absent','above_ref')]==[808,1,49,36,380]
    assert len(data('MethodStatus'))==294 and all(r['uniform55']in ('UNSOLVED','ABSENT') for r in data('MethodStatus'))
    assert len(data('Holds'))==36 and all(r['status']=='HOLD' for r in data('Holds'))
    assert sum(r['status']=='OVER'and r['model']=='Preview50'for r in data('Sizing'))==19
    assert len(data('ElasticSetup'))==28
    for r in data('ElasticSetup'):
        assert int(r['modes'])==96 and float(r['mass_pct'])>=90
        assert r['eligible_ESM']==('False'if r['state']=='ULS'else'True')
    print('42 unique archives, 134,400 analytical pairs, 1,884 checks, 49 summaries, separate methods verified.')

def walls():
    ids=set()
    counts=collections.Counter()
    peaks=collections.defaultdict(float)
    for r in compressed('Wall/PeakLedger'):
        key=r['run'],r['cut']
        assert key not in ids
        ids.add(key)
        counts[r['basis']]+=1
        v=float(r['total_kN'])
        if r['rc_kN']:
            near(v,sum(float(r[k])for k in ('rc_kN','plate_kN','link_kN')))
            near(float(r['plate_kN'])/v,r['plate_fraction'])
        else:assert not r['link_kN']
        if r['basis']=='Envelope only':assert not r['plate_kN']and not r['plate_fraction']
        a,b=map(int,r['cut'].split('_')[-1].split('@')[0][1:].split('-'))
        ratio=abs(v)*1.3/(.9*.6*345*36*(b-a))
        peaks[r['run']]=max(peaks[r['run']],ratio)
    assert len(ids)==15750
    assert counts=={'Simultaneous recorder':1500,'Matched saved state':1048,'RC and link inseparable':756,'Envelope only':12446}
    for w in data('Governing'):
        near(w['dc36'],peaks[w['run']])
        near(w['old_dc55'],peaks[w['run']]*36/55)
    m,=[r for r in data('CriticalPier')if r['run'].startswith('M5_Gorkha_XY')]
    assert m['basis']=='Envelope only' and not m['plate_fraction']
    near(m['peak_record_s'],47.4575)
    near(m['total_kN'],32558.54144705252)
    near(float(m['plate_fraction_max'])*float(m['total_kN']),16933.27078883)
    near(m['old_dc55'],0.68846441681)
    near(1-(.8*6*545*.62*math.sqrt(45))/float(m['total_kN']),.6658274714)
    for s in data('Thickness'):
        t,f,L,T=map(float,(s[k] for k in ('thickness_mm','Fy_assumed_MPa','L_m','P36_kN')))
        near(s['old_dc'],1.3*T/(.54*f*t*L))
        near(s['share_needed'],max(0,1-.8*L*(600-t)*.62*math.sqrt(45)/T))
    for row in data('Stability'):
        assert min(float(row[k])for k in ('rhoV_gross','rhoH_gross'))>=.0025
        assert float(row['max_pitch_mm'])<=450 and float(row['skin55_mm'])>=100
        L,H=sorted([float(row['L_mm']),float(row['H_mm'])])
        near(row['elastic55_MPa'],(5.34+4*(L/H)**2)*math.pi**2*200000/10.92*(55/L)**2)
    near(min(float(row['elastic55_MPa']) for row in data('Stability')),243.2522824137)
    print('15,750 signed cuts and envelopes verified. M5 Gorkha XY split unavailable. No 55 mm result inferred.')

def system():
    pairs=list(compressed('Wall/Mapping'))
    assert len(pairs)==len({(r['profile'],r['layout'],r['pier'])for r in pairs})==6300
    for r in pairs:near(float(r['plate_mm'])+2*float(r['skin_mm']),600)
    for f in data('Revit'):
        near(f['uniform55_m3'],float(f['delta_m3'])+float(f['steel_m3']))
    assert len(data('Receivers'))==280 and len(data('IFC'))==28
    assert all(r['decision']=='HOLD'for r in data('Receivers'))
    assert sum(int(r['yielded'])for r in data('Headers'))==2916
    near(max(float(r['rotation_ratio'])for r in data('Headers')),.420899,1e-6)
    v=data('HeaderMethods')
    near(max(float(r['peak_signed']) for r in v if r['method']=='ESM_ULS'),.986193,1e-6)
    near(max(float(r['ratio']) for r in v if r['method']=='MRSM_ULS'),.980459,1e-6)
    assert sum(int(r['leg_windows'])for r in data('Braces'))==1776
    assert sum(int(r['legs'])for r in data('FVD'))==480
    assert len(read(here/'Devices/Pair/Apex.csv'))==240
    y=[r for r in data('Matches')if (r['layout'],r['reference'])==('M6','M5')]
    assert len(y)==6 and [sum(float(r[k+'_change_pct'])<0 for r in y)for k in ('edge','pier','base','relative_accel')]==[4,5,6,2]
    x,z=data('DeviceOptions')[0:3:2]
    assert float(z['Cd13'])+float(z['Cd25'])==10400 and float(z['level13_factored_kN'])>float(x['level13_factored_kN'])and float(z['max_factored_kN'])<float(x['max_factored_kN'])
    i=next(r for r in data('BraceOptions')if r['t_mm']=='22')
    assert min(float(i[k])for k in ('R1168_stress','Shift55_stress'))>1
    print('IFC assignment map, coupling, brace and damper comparisons verified.')

def files():
    entries=read(here/'Evidence.csv')
    assert len(entries)==len({r['path']for r in entries})
    for row in entries:
        f=root/row['path']
        assert len(f.read_bytes())==int(row['bytes'])and hashlib.sha256(f.read_bytes()).hexdigest()==row['sha256'],f
    for ext in ('docx','xlsx'):
        with zipfile.ZipFile(pub/('Depth650_Review_38.'+ext))as z:
            assert z.testzip() is None
            if ext=='docx':
                assert b'55 mm' in z.read('word/document.xml')
            else:
                sheets=[ET.fromstring(z.read(n))for n in z.namelist() if n.startswith('xl/worksheets/sheet') and n.endswith('.xml')]
                assert len(sheets)==24,len(sheets)
                assert sum(len(s.findall('.//{*}f'))for s in sheets)==90
                assert all(not s.findall(".//{*}c[@t='e']") for s in sheets)
                for i,r in enumerate(data('Thickness'),6):
                    near(ET.fromstring(z.read('xl/worksheets/sheet7.xml')).find(".//{*}c[@r='J%d']/{*}v"%i).text,r['old_dc'])
    print(len(entries),'file hashes and Office package integrity verified.')
if __name__=='__main__':
    coverage()
    walls()
    system()
    files()
