from pathlib import Path
import sys,collections,math,csv,json,gzip,hashlib,io
sys.path[:0]=[str(Path.cwd()),str(Path('../outputs/Study38').resolve())]
from partition import history,folder,save,rows,np,sha,h,rev
root=Path('../outputs/Study41')
target=Path(sys.argv[1])
r38=root/'Extract'
source=rows(r38/'Sources.csv')[-1:]
assert len({s['run']for s in source})==len(source)==1 and source[0]['earthquake']=='Kocaeli'
g={r['pier']:(int(r['storey']),int(float(r['width_m'])*1000))for r in rows(h/'Wall/Mapping.csv') if r['profile']=='P36'}
assert len(g)==225 and set(l for z,l in g.values())=={2000,4000,6000}
ix={r['run']:r for r in rows(r38/'ReviewChecks.csv')if r['key']=='plate_use'}
def evaluate(a,w,b):
    tau=abs(a[:,6])*1000/(w*b)
    left=1-3*(tau/(.9*345))**2
    assert left.min()>0
    sig=.9*345*np.sqrt(left)
    return np.abs(a[:,8])*4e6/(sig*b*w**2)+(a[:,7]*1000/(sig*b*w))**2
records=[];series=[];review=[]
for s in source:
    cuts,t,by=history(s,folder(s))
    group=collections.defaultdict(list)
    for c in cuts:
        name=c['pier'];key=name+'@'+format(c['z_m'],'g')
        z,w=g[name]
        a=by[key].astype(float)
        total=max(c['shear_kN'],key=abs)
        own=max(c['plate_shear_kN'],key=abs)
        cap=.9*.6*345*w*36/1000
        r=dict(layout=s['layout'],event=s['earthquake'],axis=s['direction'],storey=z,cut=key,width_mm=w,
          whole_peak_s=float(s['start_s'])+c['peak_shear_time_s'],total_kN=total,steel_peak_kN=own,
          whole36=abs(total)*1.3/cap,web36=abs(own)/cap,whole55=abs(total)*1.3/cap*36/55,web55=abs(own)/cap*36/55)
        for b in (36,55):
            y=str(b)
            if a.shape[1]>=9:
                check=evaluate(a,w,b);k=int(check.argmax())
                for tag,val in zip(['ref','s','V','N','M'],[check[k],t[k]+float(s['start_s']),*a[k,6:9]]):r[tag+y]=float(val)
            else:
                for tag in ['ref','s','V','N','M']:r[tag+y]=None
        group[z].append(r);records.append(r)
    assert len(group)==25 and len(cuts)==375
    for z,cc in sorted(group.items()):
        assert len(cc)==15
        sub={k:cc[0][k]for k in ['layout','event','axis','storey']}
        for tag in ('whole36','web36','ref36','ref55'):
            a=max(cc,key=lambda r:r[tag]or 0.)
            sub[tag]=a[tag];sub[tag+'_cut']=a['cut']if a[tag]!=None else ''
        series.append(sub)
    best=max(records[-375:],key=lambda r:r['ref36']or 0)
    old=ix[s['run']]
    if best['ref36']is None:assert old['status']=='NO DATA'
    else:assert abs(float(old['ratio'])-best['ref36'])<2.e-5,(s['run'],old['ratio'],best)
    review.append(dict(layout=s['layout'],event=s['earthquake'],axis=s['direction'],native=old['ratio'],recovered=best['ref36'],cut=old['object'],signed_states=len(t),channels=s['plate_channels']))
envelope=[]
for z in range(1,26):
    cc=[r for r in records if r['storey']==z]
    known=[r for r in cc if r['ref36'] is not None];assert len(cc)==len(known)==15
    line=dict(storey=z)
    for tag in ['whole36','web36','ref36','ref55']:
        a=max(known if tag.startswith('ref') else cc,key=lambda r:r[tag])
        line[tag]=a[tag];line[tag+'_case']=' '.join([a[k]for k in ['layout','event','axis','cut']])
    for tag in ['whole36','ref36','ref55']:
        line[tag+'_over']=sum((r[tag]or 0)>1 for r in cc)
    envelope.append(line)
print([(r['storey'],*[round(r[k],3)for k in ('whole36','web36','ref36','ref55')])for r in envelope],flush=True)
for n,rs in [('Storeys',envelope),('CaseStoreys',series),('Crosscheck',review)]:save(target/(n+'.csv'),rs)
o=io.StringIO();w=csv.DictWriter(o,fieldnames=list(records[0]),lineterminator='\n');w.writeheader();w.writerows(records)
with (target/'SignedPeaks.csv.gz').open('xb')as f:f.write(gzip.compress(o.getvalue().encode(),mtime=0))
