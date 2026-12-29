"""Check archived Review 39 evidence without importing a solver. Run from repository root."""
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
pub = root / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_39"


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
import copy


def check_devices(devices):
    controls = collections.Counter()
    seen = set()
    for row in devices:
        key = row["layout"], row["frame"]
        assert key not in seen, key
        seen.add(key)
        controls[row["layout"], int(row["storey"])] += 1
        assert row["policy"] == "REPLACE"
        near(row["Cd"], 5200)
        near(row["alpha"], .4)
        near(row["K_kN_m"], 362478.46104403114)
    assert controls == {("M2",13):20, ("M4",13):20, ("M6",13):20, ("M6",25):20}


def check_input(a):
    assert a['columns_mm']==[1300,1300] and a['hardware_mass'] is False
    assert len(a['plate_by_object_mm'])==275 and set(a['plate_by_object_mm'].values())=={55}
    assert len(set(a['unplated']))==100 and not set(a['unplated']).intersection(a['plate_by_object_mm'])
    assert a['brace']=='CHS_IS800_PIN_V1' and sum(a['storey_heights_mm'])==99600
    b=a['beam_widths_mm']
    d=a['beam_depths_mm']
    assert len(b)==750 and b.keys()==d.keys()
    assert {k for k in b if b[k]==1168}=={'287','295','321','331'}
    assert all(b[k]==d[k] for k in b if b[k]>=1168)
    assert list(b.values()).count(1175)==36 and list(b.values()).count(1250)==16
    assert len(a['tests'])==2
    for t in a['tests']:
        plan=t['plan']
        assert not t['enable'] and not t['match']['eligible']
        assert plan['cd']==(5200 if t['match']['FVD'] else None)
        assert plan['alpha']==(.4 if t['match']['FVD'] else None)
        assert plan['host_policy']=='REPLACE' and plan['orientation']=='XY'
        assert plan['damping_percent']==2.5 and plan['beam_axial']==.00001
        assert plan['dt_s']==.0025 and plan['tolerance']==1e-7


def reject(check,obj):
    try:
        check(obj)
    except AssertionError:
        return
    raise AssertionError("Negative control incorrectly accepted")


def geometry():
    records=json.loads(gzip.decompress((here/'AssignmentInputs.json.gz').read_bytes()))
    assembled={r['layout']:r for r in data('Assembled')}
    assert len(records)==len(assembled)==len(set(r['model_sha256']for r in assembled.values()))==7
    assert len(data('Readiness'))==len(data('Pairs'))==14
    assert len({(r['layout'],r['event']) for r in data('Pairs')})==14
    assert all(r['readiness']=='HOLD' and r['solver_started']=='False'for r in data('Readiness'))
    m={(r['layout'],r['event'],r['component']):r['content_hash'] for r in data('Motions')}
    assert len(m)==112 and len(set(m.values()))==16
    for a in records:
        check_input(a)
        case=a['layout']
        s=assembled[case]
        assert a['model_sha256']==s['model_sha256'] and a['config_sha256']==s['config_sha256']
        assert s['stage']=='ASSEMBLED ONLY' and s['linked']=='16'
        near(float(s['dead_kN'])-float(s['old_dead_kN']),2011.81425715412)
        for t in a['tests']:
            match=t['match']
            assert match['config_sha256']==s['staged_sha256']
            assert all(match[c]==m[case,match['event'],c]for c in 'AB')
            assert match['FVD']==int(s['FVD']) and match['layout']==case
    check_devices(data('Devices'))
    split=data('Devices')
    split[-1]['Cd']='5030'
    reject(check_devices,split)
    reject(check_devices,data('Devices')[:-1])
    reject(check_devices,data('Devices')+[data('Devices')[0]])
    bad=copy.deepcopy(records[-1])
    bad['plate_by_object_mm']['1']=36
    reject(check_input,bad)
    bad=copy.deepcopy(records[-1])
    bad['tests'][0]['enable']=True
    reject(check_input,bad)
    assert len(data('ReceiverIFC'))==392 and len(data('PlateGeometry'))==225
    with zipfile.ZipFile(here/'U55R39_IFC.zip') as z:
        assert z.testzip() is None and len(z.namelist())==9
        assert z.read('IFC39.csv')==(pub/'IFC39.csv').read_bytes()
        for t in data('IFC39'):
            blob=z.read(t['file'])
            assert hashlib.sha256(blob).hexdigest()==t['sha256']
            assert blob.count(b'IFCPLATE(')==blob.count(b'IFCWALL(')==225
            assert t['model_sha256']==assembled[t['layout']]['model_sha256']
    print('Seven exports, 14 held pairs, 80 devices, 112 links, seven IFCs and five negative tests verified.')


def response():
    f=read(here/'Coupling/Trace.csv')
    assert len({r['run']for r in f})==len(f)==42
    assert sum(int(r['signed'])for r in f)==12117 and sum(int(r['accepted'])for r in f)==101463
    assert sum(int(r['beam_states'])for r in f)==1211700
    q=data('HeaderComparison')
    assert len(q)==42 and {r['run'] for r in q}=={r['run']for r in f}
    near(max(float(i['archived_nominal'])for i in q),1.32201267)
    near(max(float(i['test_sample'])for i in q),.935724639)
    near(max(float(i['test_bound'])for i in q),.943381605)
    for r in q:
        near(r['test_sample'],float(r['trial_nominal'])/.87)
        assert float(r['test_sample'])<=float(r['test_bound'])+1e-7
    for r in data('CouplingBands'):
        near(float(r['bound_design'])*1.05,r['plus5pct'])
        assert float(r['plus5pct'])<1 and r['hook_detail']==r['plate_transfer']=='OPEN'
    assert len(data('PierScreens'))==84
    for r in data('PierScreens'):
        near(r['screen'],1.3*float(r['p36_kN'])/(.9*.6*345*float(r['t_mm'])*float(r['L_m'])))
    for r in data('M5Plate'):
        near(r['F5_45deg_full_dc'],float(r['action_project_kN'])/(.9*.42*55*6*float(r['Fy_assumed_MPa'])))
        assert float(r['F5_100mm_loss_dc'])>1
    h=read(here/'Receivers/Tables/Combined.csv')
    g=read(here/'Receivers/Tables/CrossAdjusted.csv')
    assert len(h)==100 and min(float(i['slot_gap_mm'])for i in h)>=26
    assert len(g)==72 and min(float(i['gap_mm'])for i in g)>=25
    for r in data('HookLength'):
        near(r['ldh_mm'],float(r['grade'])*float(r['diameter_mm'])/(4.85*math.sqrt(45)))
    assert len(data('Offset'))==5 and all(int(i['same_flags'])==150 for i in data('Offset'))
    assert len(data('Sizing'))==2786 and len(data('IFC'))==28
    assert len(data('Spectra'))==48 and len(data('Periods'))==42
    print('Signed samples, shear, coupling, receiver, spectrum and restraint checks verified.')


def packages():
    entries=read(here/'Evidence.csv')
    assert len(entries)==len({r['path']for r in entries})
    for row in entries:
        f=root/row['path']
        assert f.stat().st_size==int(row['bytes']) and hashlib.sha256(f.read_bytes()).hexdigest()==row['sha256'],f
    with zipfile.ZipFile(pub/'Depth650_Review_39.docx')as z:
        assert z.testzip() is None and b'55 mm' in z.read('word/document.xml')
    with zipfile.ZipFile(pub/'Depth650_Review_39.xlsx') as z:
        assert z.testzip() is None
        sheets=[ET.fromstring(z.read('xl/worksheets/sheet%d.xml'%i)) for i in range(1,22)]
        assert len(ET.fromstring(z.read('xl/workbook.xml')).findall('.//{*}sheet'))==21
        assert not any(s.findall(".//{*}c[@t='e']") for s in sheets)
        count=sum(len(s.findall('.//{*}f')) for s in sheets)
        assert count==10+84*3+8+42+len(data('HookLength'))*6+7,count
        for i,key,table in [(2,dict(F='H6_ideal_dc',G='F5_45deg_full_dc',H='F5_clear_needed_mm',I='F5_100mm_loss_dc',J='F5_200mm_loss_dc'),'M5Plate'),(3,dict(K='factored_kN',L='conditional_capacity_kN',M='screen'),'PierScreens'),(1,dict(K='plus5pct',M='section_I_factor'),'CouplingBands'),(4,dict(K='test_sample'),'HeaderComparison'),(5,dict(D='ldh_mm',F='actual_bare_margin_mm',G='seat_bare_margin_mm',H='actual_margin_with_25_gap_mm',I='seat_margin_with_25_gap_mm',J='projected_wall_face_needed_mm'),'HookLength'),(11,dict(H='delta_kN'),'Assembled')]:
            for n,r in enumerate(data(table),6):
                for c,k in key.items():
                    near(sheets[i].find(".//{*}c[@r='%s%d']/{*}v"%(c,n)).text,r[k],1e-6)
    print(len(entries),'hashes, Word and Excel with',count,'cached formula values verified.')


if __name__=='__main__':
    geometry()
    response()
    packages()
