"""Integrity checks on the corrected receiver screening outputs, without rewriting any tables."""
import math,csv,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
def read(name):
    with (HERE/(name+'.csv')).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
def close(a,b):
    assert math.isclose(float(a),float(b),abs_tol=1e-7)
def run():
    assert __debug__
    digest=hashlib.sha256((HERE.parent/'Frame/Columns.csv').read_bytes()).hexdigest()
    coords=hashlib.sha256((HERE.parent/'Frame/ColumnCoordinates.csv').read_bytes()).hexdigest()
    ids=read('SourceFiles')
    assert len({(a['layout'],a['case']) for a in ids})==len(ids)==343
    frame=read('../Frame/Sources')
    assert len(frame)==7
    for a in frame:
        cases=[r for r in ids if r['layout']==a['layout']]
        assert len(cases)==49 and all(r['model_sha256']==a['model_sha256'] for r in cases)
        assert {r['wall'] for r in cases}=={'BESIDE_PLATE'}
    for name,count in [('WallContact',80),('ColumnContact',128),('ActiveBrace',296),('BayFit',188),('SeatRoot',30),
                       ('Fork',540),('PinContacts',252),('WallPorts',30),('Lighter',7)]:
        rows=read(name)
        assert len(rows)==count,(count,name,len(rows))
        assert all(r.get('decision',r.get('status'))=='HOLD' for r in rows)
    for r in read('Checks'):
        assert r['frame_register']==digest and r['coordinates']==coords
        assert HERE.parent.name=='Level'+r['width_mm']
        k=r['check']
        items=next(t for t in [read('ColumnContact'),read('WallContact'),read('ActiveBrace')] if k in t[0])
        values=[float(row[k]) for row in items if row[k]]
        close(r['peak'],max(values))
        assert int(r['count'])==len(values) and int(r['exceed'])==sum(x>1 for x in values)
    for r in read('MassLedger'):
        close(r['residual_kN'],0)
        layout=r['layout']
        lines=[a for a in read('LineWeights') if a['layout']==layout]
        for name,mode in [('CHS_lines_kN','CHS'),('FVD_placeholder_kN','FVD')]:
            close(r[name],sum(float(a['line_kN']) for a in lines if a['mode']==mode))
        close(r['stock_added_kN'],sum(float(a['added_kN']) for a in read('Mass') if a['layout']==layout))
    assert sum(float(r['old_roof_30'])>1 for r in read('Reconcile'))==28
    for r in read('Transverse'):
        f=[float(r['key'+str(i)+'_kN']) for i in range(4)]
        close(sum(f),r['Q_kN'])
        close(.14*(-f[0]-f[1]+f[2]+f[3]),r['Mz_at_post_kNm'])
        close(1.2*(f[0]-f[1]+f[2]-f[3]),r['Mx_at_post_kNm'])
    for r in read('BayFit'):
        assert float(r['beam_penetration_mm'])==0.
        close(r['gap_plus_mm'],425-int(HERE.parent.name[-3:])/2)
        close(r['gap_minus_mm'],425-int(HERE.parent.name[-3:])/2)
        close(r['gap_head_mm'],50.)
    print('343 combinations, 128 column stations, 80 wall arms, 296 CHS, mass and geometry registers verified. Engineering HOLD.')
if __name__=='__main__':run()
