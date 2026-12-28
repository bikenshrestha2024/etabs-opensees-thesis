"""Supplemental calculations for the pressure columns under held forces.

Column D still governs the main checks. H uses <=4.4% solely as a sensitivity.
NBC 105:2025 Annex A §4.2.2(c) requires <=4.0% for ordinary frame columns.
No variants change the registered model. No anchorage or clearance credit.
"""
import argparse
import math
from unittest.mock import patch
import biaxial as b
from audit import HERE,read,write
from options import cages,section_trials
from levels import H

def evaluation(side,bars,r):
    X,Y,db=b.np.asarray(bars).T
    area=b.np.pi*db**2/4.
    n,my,mz=map(float,(r['N_kN'],r['My_kNm'],r['Mz_kNm']))
    assert n<0
    # New dimensions and bar vectors must not reuse a previous section cache.
    with patch.multiple(b,SIDE=float(side),HALF=side/2.,D=bars,X=X,Y=Y,DB=db,AREA=area,
                        NMIN=-area.sum()*b.rc.STEEL_FACTOR*b.FY/1000.):
        q=b.compare.__wrapped__(n,my,mz)
        phi=math.radians(q['axis_angle_deg'])
        depth=q['neutral_axis_mm']
        raw=b.state(depth,phi,768)
        integral=b.state(depth,phi)
        errN=abs(raw[0]-n)
        errM=float(b.np.linalg.norm(raw[1:]-integral[1:]))
        assert errN<2 and errM<1.5,(errN,errM)
        return q|dict(area_mesh_768_N_error_kN=errN,area_mesh_768_M_error_kNm=errM)

def compare_variants(folder):
    vectors=read(folder,'AllTensionVectors')
    originals={r['column']:r for r in read(folder,'Columns')if r['cage']=='D'and float(r['bending_use'])>1 and float(r['N_kN'])<0}
    if not originals:return
    variants=[v for v in cages() if v[0] in ('D','H')]+list(section_trials())
    rows=[]
    for tag,bars,c,curve in variants:
        size=getattr(c,'side',1300)
        ratio=c.area/size**2
        assert (tag=='H')==(ratio>.04) and ratio<=.044
        assert {(x,y,db)for x,y,db in bars}=={(-y,x,db)for x,y,db in bars}
        for row in vectors:
            col=originals[row['column']]
            q=evaluation(size,bars,row)
            n,my,mz=map(float,(row['N_kN'],row['My_kNm'],row['Mz_kNm']))
            retained=float(b.rc.column_use(c,n,my,mz,size=size,edge=56,fck=45,fy=550,height_mm=H(col['storey']),curve=curve))
            if tag=='D':
                assert math.isclose(retained,float(row['retained_ratio']),rel_tol=1.e-8)
                assert math.isclose(float(row['simultaneous_ratio']),q['simultaneous_ratio'],rel_tol=1.e-8)
            rows.append(dict(layout=row['layout'],column=col['column'],storey=col['storey'],case=row['case'],end=row['end'],
                option=tag,size_mm=size,steel_mm2=c.area,rho=ratio,within_NBC_column_limit=ratio<=.04,
                N_kN=n,My_kNm=my,Mz_kNm=mz,linear_biaxial_ratio=retained,**q,tension_anchorage='HOLD',
                status='OUTSIDE_NBC_COLUMN_LIMIT'if ratio>.04 else 'HELD_ACTIONS_ONLY'))
    write(folder/'TensionVariants.csv',rows)
    for name in dict.fromkeys(v['option'] for v in rows):
        options=[r for r in rows if r['option']==name]
        print(name,options[0]['rho'],max(r['linear_biaxial_ratio']for r in options),
              max(r['simultaneous_ratio']for r in options),len(options),len(originals),flush=True)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('folder')
    opts=cli.parse_args()
    compare_variants(HERE/opts.folder)
