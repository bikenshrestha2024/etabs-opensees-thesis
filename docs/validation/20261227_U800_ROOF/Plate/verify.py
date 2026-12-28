"""Independent integrity controls after the seven model replay. [REF Plate/README.md]"""
from wall import read,here,register,area,sqrt
from math import isclose
from collections import Counter

def verify():
    reg=register()
    for name,count in [('Headers',700),('Stress',700),('Openings',200),('Alternates',1400),('Piers',1575),('Exchange',1575),
                       ('Jambs',76),('CommonBoundaries',225),('Sources',343),('Masks',225),('Transfer',900),
                       ('Slip',5400),('Buckling',225),('Trimmers',36),('Details',25)]:
        r=read(here/(name+'.csv'))
        assert len(r)==count,name
        if 'layout' in r[0]:
            assert all(reg[x['layout']]==x['model_sha256']for x in r)
        if 'status' in r[0]:assert {x['status']for x in r}=={'HOLD'} if name!='Buckling' else {'REVIEW'}=={x['status'] for x in r}
    masks=read(here/'Masks.csv')
    studs={}
    for m in masks:
        z=m['z_candidates_mm'].split()
        x=m['x_candidates_mm'].split()
        a,b=[m[f+'_face'].split()for f in ('plus','minus')]
        assert len(z)==len(a)==len(b)
        assert all(len(u)==len(x) for u in a+b)
        slots=[i.count('1')+j.count('1') for i,j in zip(a,b)]
        assert sum(slots)==int(m['shanks'])
        assert [n for n in slots if n]==list(map(int,m['shanks_per_row'].split()))
        studs[m['pier']]=sum(slots)
    shear=.75*.65*.45*area(19)
    for r in read(here/'Exchange.csv'):
        assert int(r['shanks'])==studs[r['pier']]
        assert isclose(float(r['peak_shank_kN'])/shear,float(r['shear_use']))
    plastic=read(here/'Slip.csv')
    assert len({(r['pier'],r['path'],r['RC_MPa'],r['Ec_ratio'],r['K_kN_mm'])for r in plastic})==5400
    assert all(int(r['count'])==studs[r['pier']]and float(r['residual_kN'])<1e-6 for r in plastic)
    walls=read(here/'CommonBoundaries.csv')
    b=Counter({r['pier']:int(r['seats'])for r in walls if r['net_trigger']=='True'and int(r['seats'])})
    jumps=read(here/'Jambs.csv')
    assert Counter(r['pier'] for r in jumps)==b
    assert all(float(r['inside_width_use'])<=1 and float(r['Ash_use'])<=1 for r in jumps)
    assert all(float(r['min_leg_bar_mm'])>0 and float(r['min_leg_hoop_mm'])>0 and int(r['tail_collisions'])>0 for r in jumps)
    for r in read(here/'Trimmers.csv'):
        assert isclose(float(r['each_end_kN']),float(r['edge_span_mm'])*(.6*1.1*.345*36+.564*int(r['RC_active_MPa']))/2)
    stress=read(here/'Stress.csv')
    print('Jambs',len(jumps),'studs',sum(studs.values()),'header gross threshold',sum(r['diagonal_on_gross']=='True'for r in stress),
         'wall comparison over',sum(r['above_wall_reference']=='True' for r in stress),'MPa',max(float(r['gross_MPa'])for r in stress))
    print('Verified row coverage and formula controls. Detail remains on hold.')
if __name__=='__main__':
    assert __debug__
    verify()
