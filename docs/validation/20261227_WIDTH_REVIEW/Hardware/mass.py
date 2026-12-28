"""Geometric quantity takeoff. Arc collar, fillet and tolerances excluded. [REF Plate/README.md]"""
import csv,json
from pathlib import Path
import numpy as np
from math import sin,cos,tan,pi,radians
here=Path(__file__).resolve().parent
ref=here.parents[1]/'Roof800'
def read(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(name,rows):
    with (here/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
def grid(key,k,w,details):
    h=3800 if w==6000 else 2300
    edges=() if w==6000 else ((0,w)if w==4000 else ((w,) if key.endswith('X6-8') else (0,)))
    if w==2000:xs=np.arange(460,1341,80)+(200 if edges==(0,) else 0)
    if w==4000:xs=np.r_[np.arange(1000,1801,80),np.arange(2200,3001,80)]
    if w==6000:xs=np.arange(1260,4741,120)
    z=np.arange(276,2025,76)if w!=6000 else np.arange(280,3521,120)
    sides=[]
    for face in (-1,1):
        a=np.ones((len(z),len(xs)),bool)
        for edge in edges:
            slope=face*(1 if edge==0 else -1)
            for m in (k-1,k):
                if not m:continue
                d=details[m];theta=radians(float(d['angle_deg']))
                dx=np.abs(xs-edge)
                zline=(m-k+1)*3800-750+slope*(1000+dx)*tan(theta)
                norm=np.abs(z[:,None]-zline)*cos(theta)
                a&=~((dx<=float(d['seat_projection_mm'])+41)&(norm<=float(d['group_height_mm'])/2+41))
        sides.append(a)
    return xs,z,np.stack(sides)
def run():
    props={int(r['floor']):r for r in read(ref/'Plate/Details.csv')}
    vol=pi/4*(19**2*150+32**2*10)/1e9
    g=9.81
    rows=[];masks=[]
    for panel in read(ref/'Plate/Masks.csv'):
        key=panel['pier'];k=int(panel['floor']);w=int(panel['width_mm']);h=int(panel['height_mm'])
        xs,z,a=grid(key,k,w,props)
        side,zi,xi=a.nonzero()
        n=len(xi)
        x=xs[xi].mean();v=z[zi].mean()
        line,band,span=key.split('_');fixed=float(line[1:]);u=float(span[1:].split('-')[0])+x/1000
        X,Y=(u,fixed)if line[0]=='X' else (fixed,u)
        off=(int(a[1].sum())-int(a[0].sum()))/n*(18+(19**2*150*75+32**2*10*155)/(19**2*150+32**2*10))/1000
        if line[0]=='X':Y+=off
        else:X+=off
        Z=(k-1)*3.8+v/1000
        m=n*vol*7850;dc=n*vol*24992.618/g
        rows.append(dict(pier=key,floor=k,width_mm=w,height_mm=h,shanks=n,volume_m3=n*vol,
                      steel_kg=m,displaced_kg=dc,net_kg=m-dc,net_kN=(m-dc)*g/1000,x_mm=x,z_mm=v,
                      X_m=X,Y_m=Y,Z_m=Z,minus_count=int(a[0].sum()),plus_count=int(a[1].sum())))
        masks.append(dict(pier=key,x_mm=' '.join(map(str,xs)),z_mm=' '.join(map(str,z)),
              minus=' '.join(''.join(map(str,row.astype(int)))for row in a[0]),
              plus=' '.join(''.join(map(str,row.astype(int)))for row in a[1])))
    assert len(rows)==225
    save('Mass',rows);save('Grid',masks)
    print('totals',*[sum(r[x]for r in rows)for x in ['shanks','steel_kg','displaced_kg','net_kg','net_kN']])
    print(max(r['width_mm']*8.1972/(r['shanks']*62.199)for r in rows))
if __name__=='__main__':run()
