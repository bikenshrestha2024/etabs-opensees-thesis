"""Frozen-demand comparisons for a single completed diagnostic. No design assignments."""
from pathlib import Path
import io,csv,json,hashlib,sys,math,gzip
import numpy as np
sys.path.insert(0,str(Path.cwd()))
from components.nbc105.reinforcement_design import brace_strengths
assert __debug__
here=Path(__file__).resolve().parent
base=Path.cwd().parent/'outputs/Study42'
name='L5R40_M5_Kocaeli_XY_ULS_1'
target=base/'Trials/Runs'/name
def read(f):return json.loads(f.read_bytes())
def rows(f):
    raw=f.read_bytes()
    if f.suffix=='.gz':raw=gzip.decompress(raw)
    return list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
def sha(f):
    with f.open('rb')as src:return hashlib.file_digest(src,'sha256').hexdigest()
done=read(target/'Finished.json')
folder=target/done['run']
assert sha(folder/'Completed.json')==done['completed_sha256'] and done['signed']['peak_matches']==375
data=folder/'NONLINEAR_RC/XY'
braces=read(data/'Buckling_Braces.json')['braces']
assert len(braces)==112 and len({(b['length_m'],b['fy_MPa'],b['K'],b['buckling_alpha'],b['width_m'],b['wall_m'])for b in braces})==1
b=braces[0]
assert (b['fy_MPa'],b['K'],b['buckling_alpha'],b['width_m'],b['wall_m'])==(345.,1.,.34,.4064,.02)
checks=rows(here/'Members'/name/'Details.csv.gz')
governing={r['key']:r for r in rows(here/'Members'/name/'Governing.csv')}
refs=[]
def add(group,choice,basis,values):
    use,where=max(values)
    refs.append(dict(family=group,alternative=choice,peak_ratio=use,above_count=sum(u>1 for u,_ in values),
                     quantity=len(values),location=where,basis=basis))
for t in (20,22,24,25):
    D=406.4
    d=D-2*t
    A=math.pi*(D**2-d**2)/4
    klr=1000*b['length_m']/(math.sqrt(D**2+d**2)/4)
    td,cd=brace_strengths(A,klr,345.,.34)
    for mode,cap in [('compression',cd),('tension',td)]:
        if t==20:assert math.isclose(cap,b['design_'+mode+'_kN'])
        values=[(float(r['demand'])/cap,r['object'])for r in checks if r['key']=='brace_design_'+mode]
        assert len(values)==112
        add('Brace '+mode,f'CHS 406.4 × {t}',f'K 1.0, KL/r {klr:.3f}, resistance {cap:.2f} kN',values)
header={r['object']:r for r in rows(base/'Adapter/L5R40/HeaderMap.csv')}
assert len(header)==100
for more in (0,2,4):
    values=[]
    for r in checks:
        if r['key']!='coupling_design_ref':continue
        group=header[r['object']]
        n=int(group['diagonal_count'])
        assert math.isclose(float(group['design_strength_kN']),float(r['capacity']))
        values.append((float(r['ratio'])*n/(n+more),r['object']))
    assert len(values)==100
    add('Coupling beam',f'+{more} bars per group','Area scaling at original angle and diameter. No extra capacity for confinement.',values)
cuts=rows(here/'CutCheck'/name/'Cuts.csv')
signed=folder/'SignedCuts'
rec=read(signed/'Receipt.json')
assert sha(signed/'Actions.f64')==rec['data_sha256']==done['signed']['data_sha256']
history=np.memmap(signed/'Actions.f64',dtype='<f8',mode='r',shape=(rec['states'],9001))[:,1:].reshape(-1,375,24)
for thick in (55,65,70,75,80):
    values=[]
    for i,r in enumerate(cuts):
        pier,z=rec['cuts'][i]
        assert r['cut']==f'{pier}@{z:g}'
        T=thick if int(r['storey'])<=3 else float(r['plate_mm'])
        L=float(r['length_mm'])
        V,N,M=history[:,i,6:9].T
        fm=.9*345
        tau=V*1e3/(T*L)
        assert (3*tau**2<fm**2).all()
        sigma=np.sqrt(fm**2-3*tau**2)
        index=max(np.max(abs(tau)/(.6*fm)),np.max((N*1e3/(T*L*sigma))**2+abs(M)*4e6/(T*L**2*sigma)))
        if thick==55:assert math.isclose(index,float(r['NMV_reference']),abs_tol=1e-10)
        values.append((index,r['cut']))
    add('Plate interaction',f'{thick} mm at S1–3','S4–5 stay 55 mm. S6–25 stay 36 mm. All accepted plate actions fixed.',values)
    add('Concrete stress',f'{thick} mm at S1–3','Fixed RC shear applied to the changed net concrete area.',[
        (float(r['RC_stress_reference'])*(545/(600-thick) if int(r['storey'])<=3 else 1.),r['cut']) for r in cuts])
for b in (1300,1450,1550,1650,1700):
    values=[(float(r['demand'])*1000/(.40*45*b*b),r['object']) for r in checks if r['key']=='column_axial']
    assert len(values)==450
    add('Column axial',f'{b} × {b} mm','Area reference only. No change to reinforcement, mass or combined N–M demand.',values)
for r in refs:print(r['family'],r['alternative'],round(r['peak_ratio'],5),r['above_count'])
with (here/'Sensitivity45.csv').open('x',encoding='utf-8',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(refs[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(refs)
