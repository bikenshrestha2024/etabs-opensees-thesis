"""Geometry-only screen, vertical coordinates measured below a common beam top.
[REF tools/preview50_sizing/README.md]
"""
import os,sys,math,gzip,json,collections,itertools,csv
from pathlib import Path
from functools import lru_cache
if not __debug__:raise RuntimeError('Assertions required')
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name]='1'
import psutil
if os.name=='nt':psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:os.nice(15)
sys.path.insert(0,str(Path.cwd()))
from tools.preview50_sizing import replay as rp,cages
import numpy as np
out,dest=map(Path,sys.argv[1:3])
refs=out/'Study33/Cages'
sources=rp.read(out/'Study37/Span/Sources.csv')
assert len(sources)==7
@lru_cache(None)
def offsets(top,bottom,other):
    # Limit three side rows to a +/-100 mm band on a 2.5 mm grid.
    nominal=np.array([293.75,587.5,881.25])
    space=[]
    for x in nominal:
        allowed=[v for v in np.arange(195.,982.,2.5) if abs(v-x)<=100 and top+55<=v<=bottom-55 and
                 all(abs(v-z)>=25+10+d/2 for z,d in other)]
        assert allowed,(top,bottom,other)
        space.append(allowed)
    pts=np.array(list(itertools.product(*space)))
    delta=np.diff(np.column_stack((np.full(len(pts),top),pts,np.full(len(pts),bottom))),axis=1)
    pts=pts[((delta>=55)&(delta<=300)).all(axis=1)]
    assert len(pts),(top,bottom,other)
    # Minimize the largest side-row change then centroid movement and total shift.
    err=abs(pts-nominal)
    k=np.lexsort((err.sum(1),abs(pts.sum(1)-nominal.sum()),err.max(1)))[0]
    return list(pts[k])
def resolve(s):
    rp.guard()
    m=s['layout']
    frame=refs/m/'FrameSections.json.gz'
    path=out/'Study28/Preview50/Cases'/m/'OpenSees_Complete_Model_Data_V118.json'
    assert rp.sha(frame)==s['frame'] and rp.sha(path)==s['model']
    fr=json.loads(gzip.decompress(frame.read_bytes()))
    p=json.loads(path.read_bytes())
    assert fr['layout']==m and fr['trial']=='F'
    sel={i['beam'] for i in fr['beams'] if i['width_mm']==1250 and i['clear_m']==4.7}
    assert len(sel)==36 and not sel.intersection(['287','295','321','331'])
    ends=collections.defaultdict(list)
    pos={}
    changed=set()
    for r in fr['beams']:
        if r['zone']=='MIDDLE':continue
        idx=0 if r['zone']=='START'else -1
        seg=p['frames'][r['segments'][idx]]
        key=r['beam'],r['zone'];n=seg['nodes'][idx]
        ends[n].append((key,seg['basis'][0].index(1),r))
        if key[0] in sel:
            changed.add(key)
            r['depth_mm']=1175
            r['width_mm']=1175
        else:
            pos[key]=fr['beam_bar_centres_mm']['_'.join(key)]
    cols={p['frames'][r['segment']]['nodes'][1]:r for r in fr['columns']}
    routes=[]; hold={}
    for n,group in ends.items():
        targets=sorted((w for w in group if w[0] in changed),key=lambda z:z[2]['inward_mm'])
        if not targets:continue
        cage=cols[n]['cage']
        assert cage in ('A','B')
        for key,axis,r in targets:
            assert r['top']==r['bottom']==[5,40,1] and r['side']==[3,20]
            # For each axis, place five symmetric bars in the column cage openings.
            co=[abs((y,-x)[1-axis]) for x,y,d in cols[n]['section_bar_centres_mm']]
            candidates=[]
            for t in range(80,527):
                if min(abs(t-x) for x in co)>=78:candidates.append(t)
            a,b=min(((i,j)for i,j in itertools.combinations(candidates,2) if j-i>=80),key=lambda q:abs(q[0]-263.25)+abs(q[1]-526.5))
            # Keep the side bars near the outside face.
            side=max(range(510,537),key=lambda t:(min(abs(t-x) for x in co),t))
            top=61+r['inward_mm']
            original=1175-top
            other=set()
            for k,d,q in group:
                if k in pos and d!=axis:
                    other.update((q['depth_mm']/2-z,diam)for _,z,diam in pos[k])
            assert all(abs(top-v)>=25+20+d/2 for v,d in other)
            bottom=next(v for v in range(original,original-101,-1) if all(abs(v-z)>=25+20+d/2 for z,d in other))
            yy=offsets(top,bottom,tuple(sorted(other)))
            bars=[(y,587.5-z,40)for y in (-b,-a,0,a,b) for z in (top,bottom)]+[(y,587.5-z,20)for y in (-side,side)for z in yy]
            hold[key]=[(y,587.5-original if d==40 and z<0 else z,d) for y,z,d in bars]
            pos[key]=bars
            assert min(587.5-max(abs(y),abs(z))-d/2 for y,z,d in bars)>=41
            gap=min(math.dist(x[:2],y[:2])-(x[2]+y[2])/2 for x,y in itertools.combinations(bars,2))
            assert gap>=40
            routes.append(dict(node=n,beam=key[0],end=key[1],axis='XY'[axis],column=cage,
                inner_mm=a,outer_mm=b,top_mm=top,bottom_mm=bottom,bottom_lift_mm=original-bottom,
                side_offset_mm=side,row1_mm=yy[0],row2_mm=yy[1],row3_mm=yy[2],within_gap_mm=gap))
    assert len(routes)==len(changed)==72
    same=cages._joint_screen(p,fr,{**pos,**hold},changed)
    test=cages._joint_screen(p,fr,pos,changed)
    assert len(same)==len(test)==136
    for a,b in zip(same,test):
        assert a['node']==b['node'] and a['beam']==b['beam'] and a['object']==b['object']
        b['hold_main_top_flush_mm']=a['top_flush_gap_mm']
        b.pop('review')
    return routes,test
prior=None
for s in sources:
    found=resolve(s)
    if prior is None:prior=found
    assert found==prior
    print(s['layout'],flush=True)
dest.mkdir(parents=True,exist_ok=True)
routes,test=prior
rp.save(dest/'Routes.csv',routes)
rp.save(dest/'Pairs.csv',test)
print(collections.Counter((r['bottom_lift_mm'],r['column'])for r in routes))
for kind in ['Column below','Crossing beam']:
    for k in ('hold_main_top_flush_mm','top_flush_gap_mm','centre_gap_mm'):
        v=[r[k]for r in test if r['other']==kind]
        print(kind,k,min(v),sum(g<0 for g in v),sum(g<25 for g in v))
