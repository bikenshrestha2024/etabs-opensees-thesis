"""Check archived Review 41 evidence without importing a solver. Run from repository root."""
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
pub = root / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_41"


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



import json
from collections import Counter


def run():
    sources, windows, checks, new = map(data, ('Sources','Windows','ReviewChecks','NewChecks'))
    for item in read(here/'Preserved.csv'):
        raw=(pub/item['file']).read_bytes()
        assert hashlib.sha256(raw[:int(item['preserved_bytes'])]).hexdigest()==item['preserved_sha256']
    assert len(sources)==len(windows)==43
    assert len(set(s['run'] for s in sources))==43
    assert {s['run'] for s in sources}=={w['run'] for w in windows}
    assert Counter(int(r['plate_channels']) for r in sources)=={6:35,3:2,1:6}
    assert len(checks)==1911 and new==checks[1884:] and len(data('Sizing'))==3163
    assert Counter(r['status'] for r in new)=={'WITHIN':17,'REVIEW':7,'NO DATA':1,'N/A':2}
    assert Counter(r['status'] for r in checks)['OVER']==1
    assert len(data('IFC'))==28
    s=sources[-1]
    assert s['earthquake']=='Kocaeli' and s['layout']=='M0' and s['direction']=='XY'
    assert s['signed_states']=='376' and s['accepted_states']=='3074'
    assert all(s[k]==windows[-1][k] for k in ['archive_sha256','run','inputs_sha256','model_sha256'])
    assert all(r['method']=='NLTHA' and r['model_sha256']==s['model_sha256'] and r['run']==s['run'] for r in new)
    assert len(data('Receipts'))==3
    runroot=root/'docs/validation/20261227_DEPTH650_4000'
    r=json.loads((runroot/'Build/Published/window_05_M0.json').read_bytes())
    assert r['archive']['member_sha256']==s['member_sha256']
    assert r['archive']['sha256']==s['archive_sha256']==data('Receipts')[0]['sha256']
    assert r['archive']['bytes']==int(data('Receipts')[0]['bytes'])
    vals=json.loads((runroot/'QuickResults/Runs/05_M0_Kocaeli_XY/Values.json').read_bytes())
    for item in data('Receipts'):
        assert item['url'].startswith('https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/')
        assert item['sha256'] in str(vals) and str(item['bytes']) in str(vals)
    ledger=read(here/'PeakLedger.csv')
    assert len(ledger)==len({r['cut']for r in ledger})==375
    for r in ledger:
        assert r['basis']=='Simultaneous recorder'
        near(sum(float(r[k])for k in ['rc_kN','link_kN','plate_kN']),r['total_kN'])
        near(float(r['plate_kN'])/float(r['total_kN']),r['plate_fraction'])
        near(1.3*abs(float(r['total_kN']))/(.9*.6*345*36*float(r['width_m'])),r['dc36'])
    assert max(ledger,key=lambda r:float(r['dc36']))==data('Governing')[0]
    cuts=list(compressed('SignedPeaks'))
    assert {r['cut']for r in cuts}=={r['cut']for r in ledger}
    for r in cuts:
        for t in ('36','55'):
            A=int(t)*int(r['width_mm'])
            v,n,m=(float(r[k+t]) for k in 'VNM')
            stress=math.sqrt((.9*345)**2-3*(v*1000/A)**2)
            near(abs(m)*4e6/(stress*A*int(r['width_mm']))+(1000*n/(stress*A))**2,r['ref'+t])
    fs=data('KocaeliXY')
    assert len(fs)==25
    for r in fs:
        subset=[u for u in cuts if u['storey']==r['storey']]
        assert len(subset)==15
        for key in ('whole36','web36','ref36','ref55'):
            near(max(float(i[key])for i in subset),r[key])
    old=read(pub.parent/'REVIEW_40/CaseStoreys.csv')
    assert len({(v['layout'],v['event'],v['axis']) for v in old+fs if v['ref36']})==37
    assert {int(q['storey'])for q in old+fs if float(q['ref36'] or 0)>1}==set(range(1,6))
    near(max(float(r['ref55' if int(r['storey'])<=5 else 'ref36'] or 0)for r in old+fs),.9644317849)
    beams=read(here/'BeamPeaks.csv')
    assert len(beams)==750 and sum(float(i['yield_ratio'])>=1 for i in beams)==641
    near(max(float(i['yield_ratio'])for i in beams),12.001214743)
    with zipfile.ZipFile(pub/'Depth650_Review_41.docx')as z:
        assert z.testzip() is None and b'46.06%' in z.read('word/document.xml')
    with zipfile.ZipFile(pub/'Depth650_Review_41.xlsx')as z:
        assert z.testzip() is None
        sheets=[ET.fromstring(z.read('xl/worksheets/sheet%d.xml'%i)) for i in range(1,5)]
        assert not any(t.findall(".//{*}c[@t='e']") for t in sheets)
        assert sum(len(s.findall('.//{*}f'))for s in sheets)==800
        for sheet,rr in zip(sheets[2:],(fs,ledger)):
            for j,r in enumerate(rr,6):
                if 'cut' in r: expected=[r['plate_fraction'],0]
                else: expected=[r['ref55' if j<=10 else 'ref36'],float(r['whole36'])*(36/55 if j<=10 else 1)]
                for k,value in zip('HI',expected):
                    near(sheet.find(".//{*}c[@r='%s%d']/{*}v"%(k,j)).text,value)
    for row in read(here/'Evidence.csv'):
        f=root/row['path']
        assert f.stat().st_size==int(row['bytes']) and hashlib.sha256(f.read_bytes()).hexdigest()==row['sha256'],f
    print('Verified 43 windows, 1,911 checks, 3,163 sizing rows, 375 simultaneous cut peaks, 800 Excel formulas and three asset records.')


if __name__=='__main__':
    run()
