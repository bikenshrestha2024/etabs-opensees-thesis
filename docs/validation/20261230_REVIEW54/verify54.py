"""Offline checks. [REF docs/source/docs/validation/20261230_REVIEW54/verify54.py.md]"""
import csv
import hashlib
import sys
from pathlib import Path
from zipfile import ZipFile
from openpyxl import load_workbook

here = Path(__file__).resolve().parent
repo = here.parents[2]
rev = repo/'REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_54'


def rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def verify(q):
    def data(name):
        return rows(q/(name+'.csv'))

    def near(x,y):
        assert abs(float(x)-y)<0.0000051,(x,y)

    if q==rev:
        evidence = rows(here/'Evidence.csv')
        assert len(evidence)==len({i['path'] for i in evidence})
        for i in evidence:
            path = repo/i['path']
            assert path.stat().st_size==int(i['bytes']) and sha(path)==i['sha256'],str(path)
        ix = [x for x in rows(repo/'REPORTS/INDEX.csv') if '/REVIEW_54/' in x['file']]
        assert len(ix)==len(list(rev.iterdir()))==len({i['file'] for i in ix})
        for x in ix:
            assert sha(repo/'REPORTS'/x['file'])==x['sha256']
    assert len(data('Decision54'))==12
    assert len({(x['model'],x['guid']) for x in data('Exchange54')})==14488
    c = data('AxialSchedule54')
    assert [int(i['storey']) for i in c]==list(range(1,26))
    assert all(float(i['size_mm'])<=1400 and float(i['bar_mm'])<=40 for i in c)
    near(max(float(i['ref040_plus']) for i in c),.95409)
    near(max(float(i['pmm_002_plus']) for i in c),.94555)
    a = [x for x in data('ReceiverBox54') if x['mode']=='Offset' and float(x['H_share'])==1
         and x['case']=='Zero' and float(x['width_mm'])==950 and float(x['flange_mm'])==90
         and float(x['web_mm'])==60]
    assert len(a)==2 and all(int(i['over_beams'])==0 for i in a)
    near(max(float(i['peak']) for i in a),.933225)
    assert len(data('ReceiverRC54'))==224 and min(float(i['uniform1150_lower']) for i in data('ReceiverRC54'))>1
    assert len(data('SteelWindows'))==177
    near(float(data('SteelSections')[-1]['bound_max']),.97953)
    x = next(i for i in data('SteelTransfer') if i['option']=='I1200' and i['bw_mm']=='600' and i['fc_MPa']=='36')
    near(float(x['Vbe_kN'])/float(x['seat_kN']),1.48609)
    inv = data('Inventory54')
    assert len(inv)==len({i['job'] for i in inv})==59
    p = data('Plate54')
    assert len(p)==59 and sum(int(i['pairs']) for i in p)==188800
    assert len(data('BeyondElastic54'))==sum(int(i['outside']) for i in p)==903
    assert all(i['channel']=='eps22' for i in data('BeyondElastic54'))
    assert sum(int(i['outside']) for i in p if i['low55']=='640')==31
    b = data('Balance54')
    assert len(b)==len({(x['job'],x['cut']) for x in b})==3375
    assert all(max(float(x['err_kN']),float(x['err_kNm']))<2e-10 for x in b)
    near(next(x['plate_signed'] for x in b if 'T1_M2' in x['job'] and x['cut']=='0'),.96213)
    trace = data('Trace54')
    with ZipFile(q/'Curves54.zip') as z:
        assert z.testzip() is None
        assert len(z.namelist())==len(set(z.namelist()))==600
        assert {x['path'] for x in trace}==set(z.namelist())
        for path in z.namelist():
            xs = [x for x in trace if x['path']==path]
            with z.open(path) as f:
                header = f.readline().decode().strip().split(',')
                assert header[:2]==['elapsed_s','record_s']
                assert [x['channel'] for x in xs]==header[2:]
                n = sum(1 for _ in f)
                assert all(n==int(x['points']) for x in xs)
    for ext in ('docx','xlsx'):
        f = q/('Depth650_Review_54.'+ext)
        with ZipFile(f) as z:
            assert z.testzip() is None
            assert sum('/media/' in p and p.endswith('.png') for p in z.namelist())==6
    wb = load_workbook(f,read_only=True,data_only=True)
    assert len(wb.sheetnames)==26
    for j,val in enumerate([.95409,.94555,.933225,.97953,1.48609,903],22):
        near(wb['Decision'][f'D{j}'].value,val)
    for sheet in wb:
        for line in sheet.rows:
            assert all(cell.data_type!='e' for cell in line),sheet.title
    wb.close()
    print('Checked 59 windows, 600 traces, 3375 cuts, 25 storeys, 14488 model links and both reports.')


if __name__=='__main__':
    verify(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else rev)
