"""Frozen signed actions, checking biaxial strength only. No change to model or final design."""
from design import *
from types import SimpleNamespace

def trial(a,m,columns):
    geometry=[]
    trials={}
    for size in (1300,1350,1400):
        entries=set(points(CAGES[-1]))
        if size>1300:entries.update((x,y,40)for x,y in itertools.product((-374,374),repeat=2))
        def expand(x):return x if abs(x)==145 else x+math.copysign((size-1300)/2,x)
        bars=sorted((expand(x),expand(y),40 if size==1400 else db)for x,y,db in entries)
        assert min(math.hypot(x-u,y-v)-(d+e)/2-max(40,1.5*max(d,e)) for (x,y,d),(u,v,e) in itertools.combinations(bars,2))>=0
        assert max(max(abs(x),abs(y))+db/2 for x,y,db in bars)==size/2-56
        tracks=sorted(y for x,y,db in bars if x==size/2-76)
        assert max(np.diff(tracks))+10<=300
        cg=SimpleNamespace(area=sum(rc.bar_area(db)for x,y,db in bars))
        assert cg.area/size**2<=.04
        curve=rc.interaction(size,size,[(size/2+y,rc.bar_area(db))for x,y,db in bars],45,550)
        trials[size]=(cg,curve)
        geometry.extend(dict(size_mm=size,x_mm=x,y_mm=y,bar_mm=d,ratio=cg.area/size**2,scope='INTERACTION_ONLY')for x,y,d in bars)
    rows=[]
    for r in columns:
        if r['cage']!='D':continue
        values,where=a.bending_sets(m[r['segment']],[0,4,5])
        for size,(cg,curve) in trials.items():
            def use(scale):
                return rc.column_use(cg,-scale*values[:,0],scale*values[:,1],scale*values[:,2],
                    size=size,edge=56,fck=45,fy=550,height_mm=3800,curve=curve)
            envelope=use(1.)
            i=int(np.argmax(envelope))
            if size==1300:assert abs(envelope[i]-r['bending_use'])<1.e-8
            low=high=1.
            if envelope[i]>1:
                low=0.
                for _ in range(20):
                    mid=(low+high)/2
                    if use(mid).max()<=1.:low=mid
                    else:high=mid
            rows.append(dict(column=r['column'],storey=r['storey'],size_mm=size,ratio=cg.area/size**2,
                 case=a.names[where[i]],N_kN=-values[i,0],My_kNm=values[i,1],Mz_kNm=values[i,2],use=envelope[i],
                 all_action_factor=low,minimum_uniform_reduction_percent=100*(1-low),scope='INTERACTION_ONLY'))
    if not rows:
        print('No D positions for the frozen-action column sensitivity.')
        return
    save(root/'ColumnSizing.csv',rows)
    save(root/'ColumnSizingCoordinates.csv',geometry)
    for size in trials:
        values=[x for x in rows if x['size_mm']==size]
        print(size,len(values),values[0]['ratio'],max(x['use']for x in values),sum(x['use']>1 for x in values),min(x['all_action_factor']for x in values),flush=True)
