"""Verify the published M5 coupling comparison without loading any solver."""
import csv
import hashlib
import json
import math
from pathlib import Path
import sys
import zipfile
from xml.etree import ElementTree as ET

if not __debug__:
    raise RuntimeError("Enable assertions to verify archived evidence")
here = Path(__file__).resolve().parent
root = here.parents[2]
sys.path.insert(0, str(root))
from components.ui.plate_batch import coupling_rows

dest = root/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/M5_CQC_40'
def read(name):
    with (dest/name).open(encoding='utf-8-sig') as stream:
        return list(csv.DictReader(stream))

def near(a, b):
    assert math.isclose(float(a), float(b), rel_tol=1e-8, abs_tol=1e-9), (a, b)

def check():
    ids = ['C36R40', 'L5R40', 'U55R39']
    inputs = [coupling_rows(None, key) for key in ids]
    assert all(len(t)==100 for t in inputs)
    archive = read('M5_Axes.csv')
    pairs = read('M5_Openings.csv')
    assert len(archive)==300 and len(pairs)==100
    with zipfile.ZipFile(dest/'Depth650_M5_Coupling_40.docx') as z:
        assert z.testzip() is None
        word = z.read('word/document.xml').decode()
        assert all(f"{raw[0]['vu_kN']:,.2f}" in word for raw in inputs)
    with zipfile.ZipFile(dest/'Depth650_M5_Coupling_40.xlsx') as z:
        assert z.testzip() is None
        sheets = [ET.fromstring(z.read('xl/worksheets/sheet%d.xml'%i)) for i in range(1,5)]
        assert not any(t.findall(".//{*}c[@t='e']") for t in sheets)
        assert sum(len(t.findall(".//{*}f")) for t in sheets)==603
    def cached(sheet, ref):
        node = sheets[sheet].find(".//{*}c[@r='%s']"%ref)
        assert node.find("{*}f") is not None
        return float(node.findtext("{*}v"))
    for i, raw in enumerate(inputs):
        info = json.loads((here/(ids[i]+'-receipt.json')).read_bytes())
        assert hashlib.sha256((here/(ids[i]+'.json')).read_bytes()).hexdigest()==info['receipt_sha256']
        near(cached(0, 'J'+str(i+6)), raw[0]['vu_kN']/inputs[0][0]['vu_kN']-1)
        for b, row in enumerate(raw):
            index = 100*i+b
            r = archive[index]
            assert r['beam']==row['object'] and r['axis']==row['governing_axis']
            assert r['bay']==row['bay'] and 'Story'+r['storey']==row['story']
            for k in 'XY':
                near(r[k+'_kN'],row['v_'+k+'_kN'])
            near(cached(2,'I'+str(index+6)), row['vu_kN'])
            near(r['peak_kN'], row['vu_kN'])
    by = [{v['object']:v['vu_kN'] for v in records} for records in inputs]
    assert len(set(r['beam'] for r in pairs))==100
    for j, row in enumerate(pairs,6):
        a, b, c = [m[row['beam']] for m in by]
        for tag,v in zip(('C36_kN','L5_kN','U55_kN'),(a,b,c)):
            near(row[tag], v)
        for k, tag, expected in zip('HIJ', ('L5_vs_C36','U55_vs_C36','L5_vs_U55'), (b/a-1,c/a-1,b/c-1)):
            near(row[tag], expected)
            near(cached(1,k+str(j)), expected)
    print('Verified 300 axis pairs, 100 opening comparisons, 603 Excel formula caches and three Word peaks.')

if __name__=='__main__':
    check()
