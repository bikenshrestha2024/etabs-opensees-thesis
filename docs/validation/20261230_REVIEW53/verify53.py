"""Verify the indexed schedules, limits, references and Office data without a solver.
[REF docs/source/docs/validation/20261230_REVIEW53/verify53.py.md]
"""
from collections import Counter
import hashlib
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook

from exchange53 import PUBLIC, BASE, rows, mapping

HERE = Path(__file__).resolve().parent
SAVED = PUBLIC.parent / 'REVIEW_53'


def verify(folder=SAVED):
    def table(name):
        return rows(folder/(name+'.csv'))

    def peak(data, field):
        return max(float(r[field]) for r in data)

    def close(x, value):
        assert abs(float(x)-value) < 0.0000051, (x, value)

    if folder == SAVED:
        evidence = rows(HERE/'Evidence.csv')
        assert len(evidence) == len({r['path'] for r in evidence})
        for r in evidence:
            path = BASE/r['path']
            assert path.stat().st_size == int(r['bytes'])
            assert hashlib.sha256(path.read_bytes()).hexdigest() == r['sha256'], path
        index = BASE/'REPORTS/INDEX.csv'
        entries = [r for r in rows(index) if (index.parent/r['file']).parent == folder]
        assert len(entries) == len({r['file'] for r in entries}) == 24
        for row in entries:
            assert hashlib.sha256((index.parent/row['file']).read_bytes()).hexdigest() == row['sha256']
    options = table('ColumnBounds53')
    c = [x for x in options if x['option'] == '1400-56Ø40']
    assert len(c) == 9 and sum(int(x['i_all_states']) for x in c) == 431496
    close(peak(c,'i_max'),0.83581)
    close(peak(c,'j_bound'),0.82647)
    close(peak(options,'size_mm'),1400)
    assert peak(table('ColumnTies53'),'max_bar_mm') <= 40
    for option, low, high, bound in [('1400-56Ø40',2,12,0.81523),
                                      ('1300-40Ø40',13,14,0.98134), ('1300-24Ø40',15,25,0.92048)]:
        group = [x for x in table('ColumnFloor53') if x['option'] == option and low <= int(x['storey']) <= high]
        assert len(group) == high-low+1
        close(peak(group,'upper_bound'),bound)
    targets = [x for x in table('ColumnTargets53') if x['option'] == '1300-24Ø40' and x['storey'] == '25']
    for obj, ref in [('193',0.78028),('199',0.84085)]:
        close(peak([x for x in targets if x['column']==obj],'upper_bound'),ref)
    legs = table('PinEnds53')
    assert len(legs)==7 and sum(int(x['legs']) for x in legs)==636
    assert peak(legs,'max_diff_kNm') < 1e-8
    close(peak(legs,'foot_max_kNm'),0.058395)
    close(peak(legs,'middle_max_kNm'),660.0693)
    tubes = table('BraceOptions53')
    assert len(tubes)==27 and len(table('BraceSources53'))==82
    large, = [x for x in tubes if (x['diameter_mm'],x['wall_mm'])==('482.6','21')]
    close(large['tension_ref'],0.93731)
    close(large['compression_ref'],0.96532)
    assert large['B21_over30']=='56' and large['B21_over0']=='56'
    assert all(x['project0']=='None in grid' for x in tubes if x['reference_and_geometry_within']=='True')
    crossing = [r for r in table('ReceiverResidual53') if r['diameter_mm']=='482.6']
    close(peak(crossing,'peak30'),0.94735)
    close(peak(crossing,'peak0'),1.32980)
    assert len(table('ReceiverZones53'))==2016
    h = table('CouplingWindows')
    assert len(h)==len({x['job'] for x in h})==59
    assert Counter(x['variant'] for x in h)==dict(P36=48,Common=4,L5R40=3,Original=1,B21=1,EA1=2)
    m2, = [x for x in h if x['layout']=='M2' and x['variant']=='Common']
    close(m2['sampled_NVM'],1.47899)
    close(m2['turn_ratio'],0.19275)
    assert len(table('CouplingMembers'))==5900
    assert len(table('CouplingPitch'))==40
    linked = table('Exchange53')
    assert len(linked)==14488 and linked==[dict(row, storey=str(row['storey'])) for row in mapping(folder)]
    assert set(x['review'] for x in linked) <= set(x['id'] for x in table('Decision53'))
    assert {x['tag'] for x in linked if x['coupling_recorder']=='833'}=={'COUPLING-X12_Z58.3_gap14-16'}
    for ext in ['xlsx','docx']:
        with ZipFile(folder/f'Depth650_Review_53.{ext}') as z:
            assert z.testzip() is None and not any('vbaProject' in n for n in z.namelist())
    wb = load_workbook(folder/'Depth650_Review_53.xlsx', read_only=True, data_only=True)
    try:
        assert len(wb.sheetnames)==11
        sheet = wb['Decision']
        shown = list(sheet.iter_rows(min_row=6,max_row=19,min_col=2,max_col=7,values_only=True))
        assert shown==[tuple(r.values()) for r in table('Decision53')]
        for i,v in enumerate([0.835806,1.252842,1.375944,0.420899,1.531106],23):
            close(sheet[f'D{i}'].value,v)
        for page in wb:
            assert all(cell.data_type!='e' for line in page for cell in line)
    finally:
        wb.close()
    print('Verified Review 53. No new analysis or control writes.')


if __name__ == '__main__':
    verify()
