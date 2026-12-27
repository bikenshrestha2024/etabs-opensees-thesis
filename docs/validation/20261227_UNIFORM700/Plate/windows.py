"""Regular horizontal-tie passages, fixed planes, optimistic outer geometry."""
from transfer import d,old,here,read,save,np,need
from math import pi,sin,cos,radians
from collections import defaultdict

def stations():
    rows=read(old/'Header_actions.csv')
    ties=read(here/'Jambs.csv')
    by=defaultdict(list)
    for r in rows:by[r['beam']].append(r)
    result=[]
    for key,case in by.items():
        k=int(case[0]['storey'])
        V,N=np.array([[float(t['shear_or_2M_kN']),float(t['axial_kN'])] for t in case]).T
        a=np.radians(np.arange(1,35.001,.05))
        c,s=np.cos(a),np.sin(a)
        needs=1000*(V[:,None]/s+N[:,None]/c)/(1.74*500)
        req=needs.max(axis=0)
        for dt in sorted({8,16 if k<=5 else 12}):
            for gap in (25,15):
                options=[]
                for db in (16,20,22,25,28,32,36,40):
                    # Optimistically ignore corner bend and end tolerance.
                    pitch=db+max(25,db)
                    cols=1+(147-16-db)//pitch
                    bars=np.maximum(4,np.ceil(req/d.area(db)))
                    n=np.ceil(bars/cols)
                    skip=db+dt+2*gap
                    # Adjacent merged obstruction at fixed x >100 -> each pair needs a passage.
                    if skip+pitch<=100: continue
                    H=16+db+(n-1)*np.maximum(pitch,skip)
                    reach=54*db*c+H*s
                    cover=750-1000*s/c-H/(2*c)-(54*db*s if k==25 else 0)
                    # Fixed station repeating windows must permit at least one tie every 100.
                    margin=np.minimum.reduce([cover-40,1942-reach,100*c-skip])
                    for ix in [np.argmax(margin)]:
                        options.append((float(margin[ix]),db,cols,int(n[ix]),np.degrees(a[ix]),H[ix],cover[ix],reach[ix],100*c[ix]-skip))
                best=max(options)
                r=case[np.argmax(needs[:,np.argmin(abs(np.degrees(a)-best[4]))])]
                result.append(dict(beam=key,storey=k,case=r['combo'],layout=r['layout'],tie=dt,gap=gap,
                       triggered_ends=sum(t['required']=='True' for t in ties if t['header']==key),
                       best_min_margin=best[0],db=best[1],columns=best[2],rows=best[3],angle=best[4],height=best[5],
                       cover=best[6],reach=best[7],pitch_margin=best[8],candidate=best[0]>=0,release='HOLD'))
    save('Slots',result)
    for gap in (25,15):
        for trial in (True,False):
            group=[r for r in result if r['gap']==gap and (r['tie']==8)==trial]
            print(gap,trial,sum(t['candidate'] for t in group),sum(t['triggered_ends'] for t in group if t['candidate']))
            print([(t['storey'],t['db'],round(t['angle'],2),round(t['best_min_margin'],2)) for t in group[::4][:6]])
if __name__=='__main__':
    stations()
