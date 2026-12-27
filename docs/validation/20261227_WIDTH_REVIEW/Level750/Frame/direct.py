"""Fe550 common end schedules. Orientation and competing beam strengths governed by node."""
from design import *
from dataclasses import replace
from collections import defaultdict
S=('START','END')
WALL_F12=(41,82)
def wall(x,y):return x in (6,12,18) and y in (6,12)
def properties(q,i):
    x,y=q['xy'][i]
    axis=q['axis']
    floor=round(q['z']/3.8)
    if floor not in (12,13,25):
        shift=65*axis
    elif wall(x,y):
        shift=WALL_F12[0]*axis if floor==12 else 65*(1-axis)
    elif y in (6,12):shift=65*axis
    else:shift=65*(1-axis)
    tracks=12 if wall(x,y) else (7 if floor<=13 else 6) if y in (0,18) and floor<=14 else 8
    return shift,tracks
def key(q,i):return q['nodes'][i],q['axis']

def adjusted(q,local):
    for zone,z in q['zone'].items():
        z.setdefault('max_pull',z['pull'])
        z['pull']=z['max_pull']
        if not local or zone=='MIDDLE' or not z['pull']:continue
        arm=q['right'if zone=='START'else 'left']
        z['pull']-=q['force']*(max(q['left'],q['right'])-arm)/q['clear']

def options(z,shift,tracks,dual,small,pitch=130,relax=False):
    # 130 mm step for two traversing directions. Fixed 41 mm allowance at the concrete face.
    v=max(z['V'],z['pull'])
    low=(1.05*v+(1.6/.75)*z['T'])/3.0
    faces=[replace(f,extra=pitch-f.diameter-max(25,f.diameter)) if f.layers==2 else f
           for f in menu(shift,tracks,dual,small)]
    faces=[f for f in faces if (relax or depth(f)>=low) and f.area<=.025*750*depth(f)
           and not (tracks==8 and f.diameter==40 and f.outer>6)]
    def keep(a):
        return [f for f in faces if max(0.,a-200)/.46<=f.area<=max(3950,a*3.35)]
    hits=[]
    for h,s in itertools.product(keep(z['A']),keep(z['B'])):
        if s.area<h.area/2:continue
        mu=strength(h,s)
        if mu<z['A']:continue
        mv=strength(s,h)
        if mv<z['B']:continue
        cost=(h.count+s.count)+(h.area+s.area)/4500+1.5*(h.layers+s.layers-2)+.6*(h.diameter!=s.diameter)
        cost+=25*max(0,max(z['A']/mu,z['B']/mv)-.985)
        hits.append((h,s,mu,mv,cost))
    return sorted(hits,key=lambda x:x[-1])

def use(x,z):
    h,s,mu,mv,cost=x
    cap=(3.0*min(depth(h),depth(s))-(1.6/.75)*z['T'])/1.05-z['gravity']
    return h,s,mu,mv,cap,max(z['A']/mu,z['B']/mv),cost

def zone(x):
    return dict(A=max(v['A'] for v in x),B=max(v['B'] for v in x),
        V=0,pull=max((1.05*max(v['V'],v['pull'])+(1.6/.75)*v['T'])/1.05 for v in x),T=0.)

def route(data,local=True,verbose=True,allow_exceedance=True):
    grouped=defaultdict(list)
    for q in data:
        adjusted(q,local)
        for i in range(2):grouped[key(q,i)].append((q,i))
    chosen={}
    errors=[]
    for q in data:
        if q['beam'] in chosen:continue
        chain=[(q,0)]
        for end in (0,1):
            q0=q
            j=end
            while len(grouped[key(q0,j)])>1:
                (q0,k),= [v for v in grouped[key(q0,j)] if v[0]!=q0]
                if end:chain.append((q0,k))
                else:chain.insert(0,(q0,1-k))
                j=1-k
        mids={q['beam']:candidates(q['zone']['MIDDLE'],0,12,False,False,True) for q,i in chain if 'MIDDLE'in q['zone']}
        result=None
        for dual,small,edge,relax in [(False,False,0,False),(True,False,0,False),(True,True,0,False),
                                    (True,False,4,False),(True,True,4,False),(True,False,4,True)]:
            if relax and not allow_exceedance:break
            if relax:
                mids={t['beam']:candidates(t['zone']['MIDDLE'],-4,12,False,False,True,relax=True)
                      for t,idx in chain if 'MIDDLE'in t['zone']}
            opts={}
            for item,i in chain:
                for k in range(2):
                    node=key(item,k)
                    if node in opts:continue
                    peers=grouped[node]
                    z=zone([t['zone'][S[idx]]for t,idx in peers])
                    kk=properties(item,k)
                    assert all(properties(t,idx)==kk for t,idx in peers)
                    pitch=WALL_F12[1] if kk[1]==12 and round(item['z']/3.8)==12 else 130
                    delta=edge if kk[0]==0 else 0
                    opts[node]=options(z,kk[0]-delta,kk[1],dual,small,pitch+delta,relax)
                    if relax:
                        # No shear-feasible route was found. Keep low-excess, low-overstrength
                        # and low-cost candidates for the diagnostic schedule.
                        def risk(o):
                            score=0.
                            for member,pos in peers:
                                here=member['zone'][S[pos]]
                                other=member['zone'][S[1-pos]]
                                shear=1.4*max(o[2]+other['B'],o[3]+other['A'])/member['L']
                                req=(1.05*max(here['V'],here['pull'],shear+here['gravity'])+(1.6/.75)*here['T'])/3.
                                score+=max(0.,req/min(depth(o[0]),depth(o[1]))-1)
                            return score*1.e6+o[-1]
                        original=opts[node]
                        opts[node]=list(dict.fromkeys(sorted(original,key=risk)[:80]+
                            sorted(original,key=lambda o:o[2]+o[3])[:32]+original[:24]))
                    if not relax:
                        for t,idx in peers:
                            here=t['zone'][S[idx]]
                            opposite=t['zone'][S[1-idx]]
                            opts[node]=[o for o in opts[node]if use(o,here)[4]>=1.4*max(o[2]+opposite['B'],o[3]+opposite['A'])/t['L']-1.e-8]
            if any(not v for v in opts.values()):continue
            left,idx=chain[0]
            dp=[(v,v[-1],{})for v in opts[key(left,idx)]]
            for item,i in chain:
                z1=item['zone'][S[i]];z2=item['zone'][S[1-i]]
                best={}
                if not dp:break
                rights=opts[key(item,1-i)]
                for v in rights:
                    y=use(v,z2)
                    for u,cost,path in dp:
                        total=cost+y[-1]
                        if v in best and total>=best[v][1]:continue
                        x=use(u,z1)
                        sway=1.4*max(x[2]+y[3],x[3]+y[2])/item['L']
                        if not relax and min(x[4],y[4])<sway:continue
                        floor=.25*max(x[0].area,y[0].area)
                        if min(f.area for f in (x[0],x[1],y[0],y[1]))<floor:continue
                        selected={S[i]:x,S[1-i]:y}
                        if 'MIDDLE'in item['zone']:
                            need=0 if 'apex'not in item else item['need']-(selected['START'][2]*item['right']+selected['END'][2]*item['left'])/item['clear']
                            middle=next((mv for mv in mids[item['beam']]if (relax or mv[4]>=sway) and mv[3]>=need and min(mv[0].area,mv[1].area)>=floor),None)
                            if not middle:continue
                            selected['MIDDLE']=middle;total+=middle[-1]
                        if relax:
                            ratios=[(1.05*max(item['zone'][z]['V'],item['zone'][z]['pull'],sway+item['zone'][z]['gravity'])+(1.6/.75)*item['zone'][z]['T'])/(3.0*min(depth(mv[0]),depth(mv[1]))) for z,mv in selected.items()]
                            total+=1.e6*sum(max(0,u-1)for u in ratios)+1.e4*sum(u>1 for u in ratios)
                        if v not in best or total<best[v][1]:best[v]=(v,total,path|{item['beam']:selected})
                dp=list(best.values())
            if dp:
                if relax or edge:print('Exception search',[q['beam'] for q,i in chain],'edge saving',edge,'diagnostic selection',relax,flush=True)
                result=min(dp,key=lambda x:x[1])[2]
                chosen.update(result)
                break
        if result is None:
            if verbose:print('Failed at',[(r['beam'],r['xy']) for r,i in chain],flush=True)
            errors.extend(item['beam']for item,i in chain)
            for item,i in chain:chosen[item['beam']]=None
    print('Routes',len(chosen),'missing',len(errors),errors,flush=True)
    return chosen

if __name__=='__main__':
    q=json.loads((root/'Demand.json').read_bytes())
    if len(sys.argv)>1:q=[v for v in q if round(v['z']/3.8) in set(map(int,sys.argv[1:]))]
    route(q)
