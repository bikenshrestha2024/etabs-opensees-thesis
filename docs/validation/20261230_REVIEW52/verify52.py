"""Verify the archived Review 52 results offline without a solver.
[REF docs/source/docs/validation/20261230_REVIEW52/verify52.py.md]
"""
import csv
import hashlib
import json
import math
from pathlib import Path
import zipfile
from xml.etree import ElementTree as ET

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
BASE=ROOT/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_52'


def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def table(name):
    return read(BASE/(name+'.csv'))


def check():
    if not __debug__:
        raise RuntimeError('Verification requires assertions')
    manifest=read(HERE/'Evidence.csv')
    assert len(manifest)==len({r['path'] for r in manifest})
    for r in manifest:
        p=ROOT/r['path']
        assert p.resolve().is_relative_to(ROOT) and sha(p)==r['sha256'] and p.stat().st_size==int(r['bytes']),p
    index=[r for r in read(ROOT/'REPORTS/INDEX.csv') if (ROOT/'REPORTS'/r['file']).parent==BASE]
    assert len(index)==len(list(BASE.iterdir()))==len({r['file'] for r in index})
    assert all(sha(ROOT/'REPORTS'/r['file'])==r['sha256'] for r in index)
    windows=table('Windows')
    assert len(windows)==len({w['job'] for w in windows})==62
    assert [w['layout'] for w in windows if w['status']=='Interrupted. Excluded']==['M2','M4','M6']
    assert all(not w['screens'] and not w['finished_sha256'] for w in windows if w['variant']=='Critical')
    closed=[w for w in windows if w['variant']!='Critical']
    assert len(closed)==59 and sum(w['status']=='Closed interval' for w in closed)==57
    assert all(w['archive_status']=='Local release receipt' for w in closed)
    for k in ('archive_sha256','inputs_sha256','excel_sha256','word_sha256'):
        assert len({w[k] for w in closed})==59 and all(len(w[k])==64 for w in closed)
    proof=json.loads(next((HERE/'Archive').glob('*.verified.json')).read_bytes())
    b21,=[r for r in windows if r['variant']=='B21']
    assert proof['sha256']==b21['archive_sha256'] and proof['bytes']==389559058 and proof['read_back_utc']
    for field in ('word','excel'):
        assert sha(ROOT/'REPORTS'/b21[field])==b21[field+'_sha256']
    assert len(table('Sizing52'))==10 and len(table('BeamLevels'))==25
    assert sum(int(r['checks'])for r in table('BeamLevels'))==12446
    assert max(float(r['use'])for r in table('BeamLevels'))==float(table('BeamLevels')[24]['use'])<1
    rec=table('Receivers')
    assert len({r['beam'] for r in rec})==len(rec)==56
    assert sum(int(r['zones75']) for r in rec)==74 and sum(float(r['clear_m'])==4.7 for r in rec)==36
    for size in (20,21):
        assert all(float(r[f'use{size}_30'])<=1.00000001 and float(r[f'use{size}_0'])>1 for r in rec)
    assert len(table('ClosedRuns'))==1 and len(table('ClosedChecks'))==38
    checks=table('Members')
    assert len(checks)==len({(r['key'],r['storey'],r['member']) for r in checks})==25659
    assert len(table('B21Cuts'))==375
    actions=table('WallActions')
    assert len(actions)==len({(r['cuts_sha256'],r['storey']) for r in actions})==225
    assert all(abs(sum(float(r[k])for k in ('rc_share','steel_share','link_share'))-1)<1e-8 for r in actions)
    assert max(float(r['max_closure_kN'])for r in actions)<2e-11
    for key, val in [('reference',1.6433334),('grid_ref',.8695639),('grid_stress',.9918758)]:
        assert abs(max(float(r[key])for r in actions)-val)<1e-6
    assert [float(r['grid_mm']) for r in table('WallLevels52')]==[80,70,65,55,55,40,40]+[36]*18
    assert [sum(int(r[k])for r in table('Reviewed52'))for k in ['states','screens','over','refs']]==[23972,180,0,104]
    assert sum(int(r['samples'])*int(r['ends']) for r in table('ColumnSummary52'))==2595600
    assert sum(int(r['columns_over'])for r in table('BaseAxial52'))==121
    assert max(max(float(r[k]) for k in ['sample_max','upper_bound','axial_ref'])
               for r in table('BaseOptions52') if r['size_mm']=='1700')<1
    assert len(table('Interfaces52'))==8
    i,=[r for r in table('Interfaces52') if r['study']=='OutriggerBeamsB21']
    assert i['model_sha256']==b21['model_sha256'] and i['devices']=='0'
    with zipfile.ZipFile(BASE/'B21_M5_Studio_Revit.zip') as z:
        assert z.testzip() is None
        for k in ('ifc','OpenSeesPy','Tcl'):
            assert hashlib.sha256(z.read(i[k+'_file'])).hexdigest()==i[k+'_sha256']
    for file in [*BASE.glob('*.xlsx'),*BASE.glob('*.docx')]:
        with zipfile.ZipFile(file) as z:
            assert z.testzip() is None
            if file.suffix=='.xlsx':
                for name in z.namelist():
                    if name.startswith('xl/worksheets/sheet') and name.endswith('.xml'):
                        assert b' t="e"' not in z.read(name), (file,name)
                if file.stem=='Depth650_Review_52':
                    s=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
                    for cell,v in [('C15',.996605),('C16',1.6433334),('E16',.9918758),('C23',2643.651658)]:
                        x=s.find(f".//{{*}}c[@r='{cell}']/{{*}}v")
                        assert x is not None and math.isclose(float(x.text),v,abs_tol=1e-5),cell
            else:
                text=''.join(ET.fromstring(z.read('word/document.xml')).itertext())
                assert '41.785' in text and '49.285' in text and 'first 7.5 s' not in text
    print(f'Review 52 verified • {len(index)} reports • {len(manifest)} evidence files • 59 closed histories')


if __name__=='__main__':
    check()
