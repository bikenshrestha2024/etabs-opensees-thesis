"""Projected head/cage interference. No FE analysis or model edit. Units mm, MPa, kN."""
import argparse, math, csv, os, hashlib, io
from collections import defaultdict
from pathlib import Path
if not __debug__:raise RuntimeError('Assertions required')
if os.name=='nt':
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
elif hasattr(os,'nice'):os.nice(15)
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('dest',type=Path)
p.add_argument('--cage',type=Path,default=Path('../outputs/Study39/Coupling/Revised.csv'))
p.add_argument('--offset',action='store_true',help='Redistribute by offsetting the positive face vertically')
p.add_argument('--verify',action='store_true',help='Compare with an existing output directory without writing')
a=p.parse_args()
sources=[]
def rows(f):
    b=f.read_bytes().replace(b'\r\n',b'\n')
    sources.append(dict(path=f.as_posix(),sha256_lf=hashlib.sha256(b).hexdigest()))
    return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def save(name,items):
    path=a.dest/(name+'.csv')
    if a.verify:
        with path.open(encoding='utf8',newline='') as f:
            assert list(csv.DictReader(f))==[{k:str(v)for k,v in x.items()}for x in items],name
        return
    with path.open('x',encoding='utf8',newline='')as f:
        w=csv.DictWriter(f,list(items[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(items)
def key(pier,k):
    line,_,span=pier.split('_')
    return line,int(k),span
old={key(r['pier'],r['floor']):r for r in rows(Path('docs/validation/20261227_BEAM800X1050_STOREY4000/Plate/GridAudit.csv'))}
s=rows(Path('REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_38/Stability.csv'))
assert len(old)==len(s)==225
bands={}
for r in rows(a.cage):
    if r['option']!='D1800_R1600':continue
    for k in range(int(r['low']),int(r['high'])+1):
        assert k not in bands
        bands[k]=int(r['depth']),int(r['height']),float(r['degrees']),int(r['straight_mm'])
assert set(bands)==set(range(1,26))
steel=.75*.65*450*math.pi*19**2/4000
expected=.6*1.1*345*55/1000
# Bound the full angle interval by enlarging the conditional exclusion.
# |d/dtheta (z cos(theta) - x sin(theta))| <= hypot(z,x) with theta in radians.
def boxes(k,H,edges):
    for e,sign in edges:
        for j,end in [(k-1,0),(k,H)]:
            if not j:continue
            dep,height,ang,straight=bands[j]
            s,c=math.sin(math.radians(ang)),math.cos(math.radians(ang))
            reach=straight*c+height/2*s
            yield e,sign,end-dep/2,s,c,reach,height/2,math.hypot(straight,height/2)
delta=math.radians(.1)
def gap(face,x,z,obstacles):
    available=1e6
    for e,sign,origin,s,c,reach,half,rad in obstacles:
        dx=abs(x-e)
        h=z-origin
        l=1000+dx
        g=max(dx-reach-rad*delta,abs(h*c-face*sign*l*s)-half-delta*math.hypot(l,h))-16
        available=min(available,g)
    return available
def distances(pts,w,H):
    xv=defaultdict(list)
    zv=defaultdict(list)
    for x,z in pts:
        xv[z].append(x)
        zv[x].append(z)
    mx=mz=big=small=0
    for horizontal,m in [(True,xv),(False,zv)]:
        for v in m.values():
            v.sort()
            for l,r in zip(v,v[1:]):
                d=r-l
                if horizontal:mx=max(mx,d)
                else:mz=max(mz,d)
                big+=int(d>608)
                small+=int(d<100)
    return mx,mz,big,small,max(max(min(v),H-max(v))for v in zv.values()),max(max(min(v),w-max(v))for v in xv.values())
def old_mask(g):
    x=list(map(int,g['x_candidates_mm'].split()))
    z=list(map(int,g['z_candidates_mm'].split()))
    m={f:{(i,j)for j,l in zip(z,g[n].split()) for i,c in zip(x,l) if c=='1'}for f,n in [(-1,'minus_face'),(1,'plus_face')]}
    assert sum(map(len,m.values()))==int(g['shanks'])
    return m
def axis(lo,hi,pitch):
    return list(range(lo+(hi-lo)%pitch//2,hi+1,pitch))
def test(candidate,g,w,H,k,edges):
    band=H-(bands[k][0] if edges else 0)
    lim=H if candidate.startswith('Extended') or a.offset else band
    pitch=int(candidate.replace('Offset','')) if a.offset else (80 if candidate.endswith('80') else 100)
    offset=pitch//2 if a.offset and w<6000 else 0
    if candidate=='Archived':
        trial=old_mask(g)
    else:
        if w==6000:
            # Preserve older 6 m grid on these piers without diagonal headers.
            trial=old_mask(g)
        else:
            # Keep the 400/800 mm end exclusions, plus 50 mm. Preserve 400 mm central reserve.
            groups=[(450,1550)] if w==2000 else [(850,1800),(2200,3150)]
            xx=[x for lo,hi in groups for x in axis(lo,hi,pitch)]
            zz=axis(250,lim-250-offset,pitch)
            trial={f:{(x,z+(offset if f==1 else 0))for x in xx for z in zz}for f in (-1,1)}
    obs=list(boxes(k,H,edges))
    both=trial[1]|trial[-1]
    available={f:{(x,z):gap(f,x,z,obs) for x,z in both}for f in (-1,1)}
    keep={f:{p for p in trial[f] if available[f][p]>25} for f in (-1,1)}
    # For sites obstructed at one face, only retain a head at the unobstructed face.
    # Never count one head as two, and report same-face and projected pitches separately.
    n=sum(map(len,keep.values()))
    n0=sum(map(len,trial.values()))
    hits=sum(available[f][p]<=0 for f in trial for p in trial[f])
    cut=n0-n
    per=list(map(max,zip(*(distances(v,w,H)for v in keep.values()))))
    combined=keep[1]|keep[-1]
    supplementary={}
    if a.offset:
        hole=max((min(abs(zz-z) for xx,zz in keep[f] if xx==x) for f in trial for x,z in trial[f]-keep[f]),default=0)
        supplementary['longest_void_mm']=hole
        # Pair elevations across faces. Bound actual projected distances including the full offset.
        combined=keep[-1]|{(x,z-offset)for x,z in keep[1]}
    mx,mz,big,small,vertical,horiz=distances(combined,w,H)
    if offset:
        mx=math.hypot(mx,offset)
        mz+=offset
        vertical+=offset
        if mx>608 or mz>608:big+=1
    gmin=min(available[f][p]for f in keep for p in keep[f])
    assert gmin>25 and n==len(keep[1]|keep[-1])+len(keep[1]&keep[-1])
    assert all(0<x<w and 0<z<H for x,z in combined)
    change=sum(z>band for pts in keep.values() for x,z in pts)
    if pitch>=100 and candidate!='Archived':
        assert per[3]==0
    return dict(initial=n0,overlap=hits,removed=cut,N=n,single_face_sites=len(keep[1]^keep[-1]),
      **supplementary,sites_in_header_band=change,gap_bound_mm=gmin if edges else '',
      same_x_mm=per[0],same_z_mm=per[1],same_max_pairs_gt608=per[2],same_max_pairs_lt100=per[3],
      same_end_z_mm=per[4],same_end_x_mm=per[5],either_x_mm=mx,either_z_mm=mz,
      either_pairs_gt608=big,either_end_z_mm=vertical,either_end_x_mm=horiz,upper_plate_kN=expected*w,
      steel_sum_kN=n*steel,dc_upper=expected*w/(n*steel),min_count=math.ceil(expected*w/steel),
      missing_for_upper=max(0,math.ceil(expected*w/steel)-n),
      limit_MPa=n*steel*1000/(545*w),decision='HOLD'),keep
options=['Archived','Reserved100','Extended100','Extended80']
if a.offset:options=[f'Offset{i}'for i in (100,105,110,115,120)]
masks=[]
for item in s:
    k=int(item['storey'])
    key0=key(item['pier'],k)
    g=old[key0]
    w=int(float(item['L_mm']))
    H=int(item['H_mm'])
    assert H==(3800 if k in (13,25) else 4000) and w==int(g['width_mm'])
    edges=[] if w==6000 else [(0,1),(w,-1)] if w==4000 else [(w,-1)] if item['pier'].endswith('_X6-8') else [(0,1)]
    for candidate in options:
        r,keep=test(candidate,g,w,H,k,edges)
        masks.append(dict(option=candidate,storey=k,pier=item['pier'],width_mm=w,height_mm=H,**r))
summary=[]
for c in options:
    grp=[r for r in masks if r['option']==c]
    worst=max(grp,key=lambda r:r['dc_upper'])
    tot={v:sum(r[v]for r in grp)for v in ('initial','overlap','removed','N','sites_in_header_band','single_face_sites')}
    assert tot['N']+tot['removed']==tot['initial'] and len(grp)==225
    stats={v:max(r[v]for r in grp)for v in ('same_x_mm','same_z_mm','same_end_z_mm','either_x_mm','either_z_mm','either_end_z_mm')}
    if a.offset:stats["longest_void_mm"]=max(r["longest_void_mm"]for r in grp)
    summary.append(dict(option=c,**tot,**stats,
       same_flags=sum(r['same_max_pairs_gt608']>0 for r in grp),
       either_flags=sum(r['either_pairs_gt608']>0 for r in grp),
       below100=sum(r['same_max_pairs_lt100']>0 for r in grp),
       above_upper=sum(r['dc_upper']>1 for r in grp),peak=worst['dc_upper'],pier=worst['pier'],
       minimum_gap_bound_mm=min(r['gap_bound_mm'] for r in grp if r['gap_bound_mm']!=''),
       steel_kg=tot['N']*math.pi/4*(19**2*150+32**2*10)*7850/1e9,decision='HOLD'))
    print(c,tot['N'],summary[-1]['peak'])
if not a.verify:a.dest.mkdir(exist_ok=False,parents=True)
save('Options',summary)
save('Locations',masks)
save('Receipts',sources)
