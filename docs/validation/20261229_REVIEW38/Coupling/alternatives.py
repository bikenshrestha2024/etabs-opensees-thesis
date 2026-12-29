"""Cage sensitivity at fixed demand. Test only, no assignment to solver."""
import os,csv,gzip,math,sys
from pathlib import Path
if not __debug__:raise RuntimeError("Enable assertions")
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:os.nice(15)
folder=Path(sys.argv[1])
suffix='42' if '--42' in sys.argv else ''
def save(name,records):
    with (folder/(name+'.csv')).open('x',newline='',encoding='utf8')as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]),lineterminator='\n');w.writeheader();w.writerows(records)
def load(name):
    with gzip.open(folder/(name+'.csv.gz'),'rt')as f:return list(csv.DictReader(f))
cases=load('ActionEnvelope')
hinges=load('Hinges'+suffix)
assert len(cases)==35000 and len(hinges)==(4200 if suffix else 4000)
si,co,pi=math.sin,math.cos,math.pi
bands=[];results=[]
for lo,hi,base,alt in [
    (1,10,(10,36,27.1,132,348),(12,36,25.2)),
    (11,17,(8,36,math.degrees(math.atan(.5)),143,297),(10,36,26.5)),
    (18,24,(6,36,29,136,208),(8,36,27)),
    (25,25,(10,32,9.6,134,344),(12,32,9.4))]:
    for label,fy,(n,d,angle) in [('P36 cage',550,base[:3]),('Fe500 sensitivity',500,alt)]:
        a=math.radians(angle)
        area=n*pi*d*d/4
        if fy==500:
            # Two columns, n/2 rows, 12 mm outer links, clear gap d.
            width=24+3*d
            height=24+d+2*d*(n//2-1)
            L=54*d
        else:
            width,height=base[3:]
            L=None
        cover=750-1000*math.tan(a)-height/(2*co(a))
        shear=1.74*fy*area*si(a)/1000
        axial=1.74*fy*area*co(a)/1000
        shared=dict(cage=label,low=lo,high=hi)
        bands.append(dict(**shared,n_each=n,db_mm=d,fy_MPa=fy,angle_deg=angle,area_mm2=area,
            width_mm=width,height_mm=height,face_reserve_mm=cover,skin_55_each_gap_mm=(272.5-40-12-32-width)/2,
            straight_x1p5_mm=L,pier_end_reserve_mm=2000-L*co(a)-height*si(a)/2 if L else None,
            roof_reserve_mm=cover-L*si(a)if L and lo==25 else None,Vd_kN=shear,Nd_projection_kN=axial))
        linear=[r for r in cases if lo<=int(r['storey'])<=hi]
        dynamic=[r for r in hinges if lo<=int(r['storey'])<=hi]
        for method in ['Gravity','ESM_SLS','ESM_ULS','MRSM_SLS','MRSM_ULS','P36_NLTHA']:
            if method=='P36_NLTHA':
                sample=dynamic
                def use(r):return .87*(float(r['axial_kN'])/axial+float(r['V_kN'])/shear)
                if fy==550:
                    assert all(math.isclose(float(r['bound_N_V_nominal']),use(r),rel_tol=1e-7)for r in sample)
            else:
                sample=[r for r in linear if r['method']==method]
                def use(r):return float(r['P_kN'])/axial+max(float(r['V_kN']),2*float(r['M_kNm'])/2)/shear
                if fy==550:
                    assert all(math.isclose(float(r['ratio']),use(r),rel_tol=1e-7)for r in sample)
            for layout in sorted({r['layout']for r in sample}):
                selected=[r for r in sample if r['layout']==layout]
                peak=max(selected,key=use)
                results.append(dict(**shared,layout=layout,method=method,case=peak.get('case',peak.get('run')),beam=peak['beam'],storey=peak['storey'],
                    cut=peak.get('cut','mid'),upper=use(peak),over=sum(use(r)>1 for r in selected),rows=len(selected),
                    basis='nominal independent N and V peaks only' if method=='P36_NLTHA' else 'independent P V M design bound'))
assert len(results)==336
if not suffix:save('Bands',bands)
save('OptionUse'+suffix,results)
for label in ['P36 cage','Fe500 sensitivity']:
    for method in ['ESM_ULS','MRSM_ULS','P36_NLTHA']:
        sel=[r for r in results if r['method']==method and r['cage']==label]
        print(label,method,max(r['upper'] for r in sel),sum(r['over'] for r in sel))
