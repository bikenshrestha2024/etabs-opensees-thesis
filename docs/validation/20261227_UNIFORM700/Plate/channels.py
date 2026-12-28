"""Hot rolled end channels alongside the remaining Ø19 shanks. Local checks only."""
from transfer import here,d,np,math,Q,P,read,save,need,Counter,defaultdict,lru_cache
from math import sin,cos,tan,radians,hypot,sqrt

headers=read(here/'Headers.csv')
def exclusion(row):
    line,_,span=row['pier'].split('_')
    lo,hi=[int(float(z)*1000) for z in span[1:].split('-')]
    floor=int(row['floor'])
    for r in headers:
        plane,_,gap=r['beam'].split('_')
        k=int(r['floor'])
        if plane!=line or k not in (floor-1,floor):continue
        a,b=[int(float(z)*1000) for z in gap[3:].split('-')]
        if b!=lo and a!=hi:continue
        angle=radians(float(r['alpha_deg']))
        sign=1 if k==floor-1 else -1
        yield 0 if b==lo else hi-lo,(k-floor+1)*3800-750+sign*1000*tan(angle),float(r['axis_extension']),(1 if b==lo else -1)*cos(angle),sign*sin(angle),float(r['outer_height'])/2

def outside(x,z,envelope):
    # Project bounding rectangle including 6 mm weld allowance and 25 mm reserve.
    for a,b,L,c,s,h in envelope:
        u=(x-a)*c+(z-b)*s
        v=(z-b)*c-(x-a)*s
        du=33.5*abs(c)+66*abs(s)+25
        dv=33.5*abs(s)+66*abs(c)+25
        if -du<=u<=L+du and abs(v)<=h+dv:return False
    return True

def geometry(r):
    w=int(r['width'])
    X,Z=[list(map(int,r[q].split())) for q in ('x','z')]
    omit={tuple(map(int,t.split('/'))) for t in r['omit'].split()}
    studs={(x,z) for x in X for z in Z}-omit
    env=list(exclusion(r))
    channels=[]
    for ix,x in enumerate(X):
        if ix%2:continue
        if min(x,w-x)<w*.2+58.5 or (w==4000 and abs(x-2000)<360):continue
        for z in (min(Z)+60,max(Z)-60):
            if outside(x,z,env):
                channels.append((x,z))
                studs={t for t in studs if not (t[0]==x and abs(t[1]-z)<66+16+25)}
    need(all(y-x>=80 for x,y in zip(X,X[1:])),'pitch')
    # 33.5 mm including weld envelope + 16 mm head + 25 mm reserve < 80 mm.
    dist=[(x,z) for x,z in sorted(studs)]
    def centres(seq):return ' '.join(f'{x}/{z}' for x,z in sorted(seq))
    mask=dict(pier=r['pier'],width=w,channels_per_face=centres(channels),studs_both=2*len(studs),
              removed_per_face=centres(({(x,z) for x in X for z in Z}-omit)-studs),release='HOLD')
    points=Counter((z,False) for x,z in dist)+Counter((z,True) for x,z in channels)
    return mask,tuple((z,t,n*2) for (z,t),n in sorted(points.items()))

@lru_cache(None)
def solve(w,points,m,k,stiff):
    z=np.unique([a for a,b,c in points])
    index=np.searchsorted(z,[a for a,b,c in points])
    channel=np.array([b for a,b,c in points])
    stiffness=k*np.where(channel,stiff,1.)
    count=np.array([c for a,b,c in points])
    gs=w*36*200/2.6
    gc=w*564*33.54102*m/2.4
    D=np.diff(np.eye(len(z)),axis=0)
    A=(gs*gc/(gs+gc))*(D.T@(D/np.diff(z)[:,None]))
    b=np.zeros(len(z))
    b[0]=P*w*gs/(gs+gc)
    b[-1]=P*w*gc/(gs+gc)
    u=np.linalg.solve(A+np.diag(np.bincount(index,weights=stiffness*count)),b)
    q=stiffness*u[index]
    need(abs(count@q-P*w)<1e-6 and min(q)>0,'balance')
    return float(q[~channel].max()),float(max(q[channel],default=0))

def main():
    trials=[]
    masks=[]
    for r in read(here/'Masks.csv'):
        if r['kind']!='intact':continue
        g,pts=geometry(r)
        masks.append(g)
        w=int(r['width'])
        c=2*len(g['channels_per_face'].split())
        for multiplier in (1,3,6):
            probes=[solve(w,pts,e,k,multiplier) for e in (.5,.7) for k in (25,100,400)]
            sh=max(a for a,b in probes)
            ch=max(b for a,b in probes)
            for fc in (30,36):
                # Channel projection 120, flange width 55, flange 9, web 7, length 120.
                nominal=.3*(9+7*.5)*120*sqrt(fc*33541.02)/1000
                reduced=.75*.75*nominal
                fillet=2*.75*.6*.49*.707*6*120
                trials.append(dict(pier=r['pier'],width=w,channels=c,studs=g['studs_both'],fc_cylinder=fc,
                        K_channel_over_stud=multiplier,upper=P*w,uniform_index=P*w/(g['studs_both']*Q+c*reduced),
                        stud_index=sh/Q,channel_index=ch/reduced,nominal_channel_kN=nominal,
                        weld_resistance_kN=fillet,weld_development=nominal/fillet,
                        max_index=max(sh/Q,ch/reduced),eccentricity_moment_kNm=.06*nominal,release='HOLD'))
    save('Channels',trials)
    save('EndGrid',masks)
    for mult in (1,3,6):
        for width in (2000,4000,6000):
            q=[t for t in trials if t['K_channel_over_stud']==mult and t['width']==width and t['fc_cylinder']==30]
            print(mult,width,sum(t['channels'] for t in q),*[round(max(r[k] for r in q),4) for k in ('uniform_index','stud_index','channel_index','weld_development')])
if __name__=='__main__':main()
