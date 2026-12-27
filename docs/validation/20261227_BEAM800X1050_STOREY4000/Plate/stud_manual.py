"""Catalog comparison only. No changes to model geometry, loads, or design strengths."""
import csv,math
from pathlib import Path
here=Path(__file__).resolve().parent
def read(name):
    with (here/(name+'.csv')).open(encoding='utf-8-sig') as stream:
        return list(csv.DictReader(stream))
def write(name,rows):
    with (here/(name+'.csv')).open('w',newline='',encoding='utf8')as stream:
        w=csv.DictWriter(stream,fieldnames=rows[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
def gaps(coordinate,bits):
    a=[x for x,b in zip(coordinate,bits,strict=True) if b=='1']
    return [b-a for a,b in zip(a,a[1:])]
checks=[]
for r in read("GridAudit"):
    x=list(map(int,r['x_candidates_mm'].split()))
    z=list(map(int,r['z_candidates_mm'].split()))
    assert min(gaps(x,"1"*len(x)))>=76 and min(gaps(z,"1"*len(z)))>=76
    # Off-grid diagonal pairs are at least sqrt(76^2+76^2)>100.
    for side in ('minus_face','plus_face'):
        bits=r[side].split()
        assert len(bits)==len(z)
        dx=[d for row in bits for d in gaps(x,row)]
        dz=[d for col in zip(*bits,strict=True) for d in gaps(z,col)]
        assert dx and dz
        checks.append(dict(pier=r['pier'],face=side,n=sum(row.count("1")for row in bits),
                x_min_mm=min(dx),z_min_mm=min(dz),x_max_interior_mm=max(dx),z_max_interior_mm=max(dz),
                x_lt_100=sum(d<100 for d in dx),z_lt_100=sum(d<100 for d in dz),
                x_gt_608=sum(d>608 for d in dx),z_gt_608=sum(d>608 for d in dz),status='HOLD'))
n=sum(r['n']for r in checks)
assert n==239320 and len(checks)==450
write('StudPitchAudit',checks)
for key in ['x_lt_100','z_lt_100','x_gt_608','z_gt_608']:
    print(key,'pairs',sum(r[key]for r in checks),'panels',len({r['pier']for r in checks if r[key]}))
print('geometric extrema',min(r['z_min_mm']for r in checks),min(r['x_min_mm']for r in checks),max(r['x_max_interior_mm']for r in checks),max(r['z_max_interior_mm']for r in checks))
A=math.pi*19**2/4
V=lambda h:(A*(h-10)+math.pi*32**2/4*10)*1e-9
steel=7850
net=lambda v: n*v*(steel*9.81e-3-24.992618)
orig=net(V(160))
assert math.isclose(orig,sum(float(r['net_kN'])for r in read('Mass')))
peak=max(float(r['peak_shank_kN'])for r in read('Contact'))
options=[]
for label,h,mass in (('assigned_geometry',160,steel*V(160)),('150_ideal_geometry',150,steel*V(150)),
                     ('017-0010-001_catalog_proxy',150,.3836),('017-0011-001_catalog_proxy',175,.4393)):
    calc=net(mass/steel)
    options.append(dict(option=label,installed_mm=h,shank_below_head_mm=h-10,head_tip_to_exposed_wall_mm=282-h,
            h_over_d=h/19,isolated_pitch_threshold_mm=3*h,mass_per_stud_kg=mass,total_kg=mass*n,
            net_kN_proxy=calc,delta_kN_proxy=calc-orig,half_shank_contact_mm=(h-10)*.5,
            peak_bearing_half_shank=peak*1e3/(.45*45*19*(h-10)*.5),status='HOLD'))
    print(label, *(round(options[-1][k],6)for k in ('mass_per_stud_kg','total_kg','net_kN_proxy','delta_kN_proxy','peak_bearing_half_shank')))
write('StudProductOptions',options)
print('conditional AISC steel',.75*.65*.45*A,.75*.75*.45*A)
