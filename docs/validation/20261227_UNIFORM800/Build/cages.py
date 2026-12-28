"""Joint routing envelope for the unrelaxed, common Fe500/0.30 trial."""
import sys,csv,json
from pathlib import Path
from collections import defaultdict
from itertools import product
from math import pi
import hashlib
sys.path.insert(0,str(Path.cwd()))
from components.nbc105 import reinforcement_design as rd
from components.nbc105.rc_section_design import Face

def out(p,rows):
    with p.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def review(study,frame,folder):
    be,co,jo=json.loads((frame/'Raw/Bars300.json').read_bytes())
    assert len(be)==1786 and len(co)==450 and sum(len(r['segments']) for r in be)==3300
    model=study/'M0/OpenSees_Complete_Model_Data_V118.json'
    raw=model.read_bytes()
    reg=list(csv.DictReader((frame/'Sources.csv').open(encoding='utf-8-sig')))
    assert len(reg)==7 and {v['layout']for v in reg}=={'M'+str(i)for i in range(7)}
    for v in reg:
        path=study/v['layout']/model.name
        with path.open('rb')as f:
            assert hashlib.file_digest(f,'sha256').hexdigest()==v['model_sha256']
        assert int(v['folders'])==49 and int(v['groups'])==41
    d=json.loads(raw)
    edge=rd.COVER['BEAM']+rd.HOOP_ALLOWANCE
    assert edge==41 and rd.COVER['COLUMN']==40
    joints=defaultdict(lambda:defaultdict(list))
    beams=[];cols=[]
    for r in be:
        i,j=r['segments'][0],r['segments'][-1]
        first,last=d['frames'][i],d['frames'][j]
        assert str(first['object'])==str(last['object'])==r['beam']
        a=first['nodes'][0]
        b=last['nodes'][1]
        nodes=[d['nodes'][str(n)] for n in (a,b)]
        direction='X' if abs(nodes[1][0]-nodes[0][0])>1e-6 else 'Y'
        z=round(r['z_m']/3.8)
        assert r['width_mm']==800 and r['depth_mm']==1000
        assert r['fck_MPa']==45 and abs(r['z_m']-z*3.8)<1e-6
        assert first['category']==last['category']=='BEAM'
        assert first['physical_width_m']==.8 and first['physical_depth_m']==1.
        label=dict(floor=z,beam=r['beam'],axis=direction,zone=r['zone'],case=r['case'])
        details={}
        for side in ['top','bottom']:
            n,db,layers=r[side]
            lines=[y for y,A in Face(n,db,layers).positions(edge)]
            assert n%layers==0
            count=n//layers
            gap=(800-2*edge-count*db)/(count-1)
            details[side]=f'{n}T{db:g} in {layers}'
            details[side+'_free_mm']=gap
            details[side+'_margin_mm']=gap-max(db,25.)
            for end,is_end in [(a,first['start']<1.e-8),(b,abs(last['end']-r['span_m'])<1.e-8)]:
                if is_end:
                    joints[end][direction,side].append((r['beam'],db,lines))
        hoop=r['hoops']
        beams.append(dict(**label,**details,side_each=f"{r['side'][0]}T{r['side'][1]:g}",legs=hoop['legs'],
                          link_mm=hoop['hoop_mm'],pitch_mm=hoop['spacing_mm'],tau_MPa=hoop['stress_MPa'],
                          use=r['use'],reason=r['reason'],status='HOLD'))
    for r in co:
        assert r['size_mm']==1300 and r['fck_MPa']==45 and r['longitudinal_fy_MPa']==500
        assert d['frames'][r['segment']]['category']=='COLUMN'
        assert str(d['frames'][r['segment']]['object'])==r['column']
        assert 4*((r['bars_per_side']-1)*r['bundle']+r['corner_bars'])==r['bars']
        assert abs(pi*r['bar_mm']**2/4*r['bars']/1300**2-r['steel_ratio'])<1e-8
        h=r['hoops']
        cols.append(dict(floor=r['storey'],column=r['column'],x_m=r['x_m'],y_m=r['y_m'],bars=r['bars'],
                         db_mm=r['bar_mm'],bars_per_side=r['bars_per_side'],bundle=r['bundle'],corner=r['corner_bars'],
                         rho_pct=100*r['steel_ratio'],ties_mm=h['hoop_mm'],legs=h['legs'],pitch_mm=h['spacing_mm'],
                         middle_mm=h['middle_spacing_mm'],confined_mm=h['confined_length_mm'],use=r['use'],
                         case=r['case'],reason=r['reason'],status='HOLD'))
    conflicts=[]
    for n,groups in joints.items():
        if not groups['X','top'] or not groups['Y','top']:continue
        x,y,z=d['nodes'][str(n)]
        for side in ['top','bottom']:
            items=[]
            for (xb,dx,px),(yb,dy,py) in product(groups['X',side],groups['Y',side]):
                clear=min(abs(u-v)-(dx+dy)/2 for u,v in product(px,py))
                needed=max(0.,max(px)+dx/2+max(dx,dy,25.)+dy/2-min(py))
                items.append((needed,clear,xb,yb))
            need,clear,xb,yb=max(items)
            conflicts.append(dict(node=n,x_m=x,y_m=y,floor=round(z/3.8),face=side,X_beam=xb,Y_beam=yb,
                      nominal_min_mm=min(v[1] for v in items),Y_shift_trial_mm=need,
                      status='IF_BOTH_THROUGH_RECHECK_DEPTH_AND_ANCHORAGE'))
    assert all(min(r['top_margin_mm'],r['bottom_margin_mm'])>=-1e-8 for r in beams)
    assert len(jo)==900 and len({j['node'] for j in jo})==450
    assert len({r['beam'] for r in beams})==750
    assert len({r['column'] for r in cols})==450
    for label,rows in [('BeamCages',beams),('ColumnCages',cols),('JointBands',conflicts)]:
        out(folder/(label+'.csv'),rows)
        print(label,len(rows))
    print('Envelope shift',max(r['Y_shift_trial_mm'] for r in conflicts))
if __name__=='__main__':
    assert __debug__
    review(*map(Path,sys.argv[1:]))
