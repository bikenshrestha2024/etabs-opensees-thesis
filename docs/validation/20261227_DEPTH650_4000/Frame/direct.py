from levels import floor_number
"""Fe550 common end schedules. Orientation and competing beam strengths governed by node."""
from design import *
from dataclasses import replace
from collections import defaultdict
S=('START','END')
WALL_F12=(65,130)
def wall(x,y):return x in (6,12,18) and y in (6,12)
def properties(q,i):
    x,y=q['xy'][i]
    axis=q['axis']
    floor=floor_number(q['z'])
    if not q.get('layout_has_braces',True):
        return 65*axis,12 if wall(x,y) else 7 if y in (0,18) else 8
    if floor not in (12,13,25):
        shift=65*axis
    elif wall(x,y):
        shift=WALL_F12[0]*axis if floor==12 else 65*(1-axis)
    elif y in (6,12):shift=65*axis
    else:shift=65*(1-axis)
    tracks=12 if wall(x,y) else 7 if y in (0,18) else 8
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
    width=z["width"]
    v=max(z['V'],z['pull'])
    low=max((1.05*max(q['V'],q['pull'])+(1600./q['width'])*q['T'])/(4.*q['width']/1000)for q in z["stations"])
    faces=[replace(f,extra=pitch-f.diameter-max(25,f.diameter)) if f.layers==2 and pitch else f
           for f in menu(shift,tracks,dual,small,width)]
    faces=[f for f in faces if (relax or depth(f)>=low) and f.area<=.025*width*depth(f)]
    def keep(a):
        return [f for f in faces if max(0.,a-200)/.46<=f.area<=max(3950,a*3.35)]
    hits=[]
    for h,s in itertools.product(keep(z['A']),keep(z['B'])):
        if s.area<h.area/2:continue
        mu=strength(h,s,width)
        if any(strength(h,s,q['width'])<q['A']for q in z['stations']):continue
        mv=strength(s,h,width)
        if any(strength(s,h,q['width'])<q['B']for q in z['stations']):continue
        cost=(h.count+s.count)+(h.area+s.area)/4500+1.5*(h.layers+s.layers-2)+.6*(h.diameter!=s.diameter)
        cost+=25*max(0,max(max(q['A']/strength(h,s,q['width']),q['B']/strength(s,h,q['width']))for q in z['stations'])-.985)
        hits.append((h,s,mu,mv,cost))
    return sorted(hits,key=lambda x:x[-1])

def use(x,z):
    h,s,mu,mv,cost=x
    width=z["width"]
    mu,mv=strength(h,s,width),strength(s,h,width)
    cap=(4.*width/1000*min(depth(h),depth(s))-(1600./width)*z['T'])/1.05-z['gravity']
    return h,s,mu,mv,cap,max(z['A']/mu,z['B']/mv),cost

def zone(x):
    width=min(v["width"]for v in x)
    return dict(width=width,stations=x,A=max(v['A'] for v in x),B=max(v['B'] for v in x),
        V=0,pull=max((1.05*max(v['V'],v['pull'])+(1600./width)*v['T'])/1.05 for v in x),T=0.)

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
                    pitch=WALL_F12[1] if kk[1]==12 and floor_number(item['z'])==12 else 130
                    delta=edge if kk[0]==0 else 0
                    opts[node]=options(z,kk[0]-delta,kk[1],dual,small,pitch+delta,relax)
                    # Joined ends share a common cage. Check the minimum steel of the wider span too.
                    widest=max(t["zone"][S[idx]]["width"] for t,idx in peers)
                    if widest>z["width"]:
                        opts[node]=[o for o in opts[node]if all(f.area>=rc.beam_minimum_ratio(45,550)*widest*depth(f) for f in o[:2])]
                    if relax:
                        # No shear-feasible route was found. Keep low-excess, low-overstrength
                        # and low-cost candidates for the diagnostic schedule.
                        def risk(o):
                            score=0.
                            for member,pos in peers:
                                here=member['zone'][S[pos]]
                                other=member['zone'][S[1-pos]]
                                width=here["width"]
                                shear=1.4*max(o[2]+other['B'],o[3]+other['A'])/member['L']
                                req=(1.05*max(here['V'],here['pull'],shear+here['gravity'])+(1600./width)*here['T'])/(4.*width/1000)
                                score+=max(0.,req/min(depth(o[0]),depth(o[1]))-1)
                            return score*1.e6+o[-1]
                        original=opts[node]
                        opts[node]=list(dict.fromkeys(sorted(original,key=risk)[:80]+
                            sorted(original,key=lambda o:o[2]+o[3])[:32]+original[:24]))
                    if not relax:
                        for t,idx in peers:
                            here=t['zone'][S[idx]]
                            opposite=t['zone'][S[1-idx]]
                            opts[node]=[o for o in opts[node]if use(o,here)[4]>=1.4*max(use(o,here)[2]+opposite['B'],use(o,here)[3]+opposite['A'])/t['L']-1.e-8]
            if any(not v for v in opts.values()):continue
            left,idx=chain[0]
            dp=[(v,v[-1],{})for v in opts[key(left,idx)]]
            for item,i in chain:
                z1=item['zone'][S[i]];z2=item['zone'][S[1-i]]
                best={}
                if not dp:break
                rights=opts[key(item,1-i)]
                # Sweep prior states in cost order. The cheapest possible middle
                # bars bound all remaining costs, since penalties are nonnegative.
                # Keep the original rank for ties so the schedule is reproducible.
                middle_list=mids.get(item['beam'])
                if middle_list is not None and not middle_list:
                    dp=[]
                    break
                floor_cost=middle_list[0][-1] if middle_list else 0.
                ranked=sorted(enumerate(dp),key=lambda q:q[1][1])
                lefts=[(rank,use(u,z1),cost,path)for rank,(u,cost,path)in ranked]
                best_rank={}
                for v in rights:
                    y=use(v,z2)
                    for rank,x,cost,path in lefts:
                        total=cost+y[-1]
                        if v in best and total+floor_cost>best[v][1]:break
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
                            width=item["zone"]["START"]["width"]
                            ratios=[(1.05*max(item['zone'][z]['V'],item['zone'][z]['pull'],sway+item['zone'][z]['gravity'])+(1600./width)*item['zone'][z]['T'])/(4.*width/1000*min(depth(mv[0]),depth(mv[1]))) for z,mv in selected.items()]
                            total+=1.e6*sum(max(0,u-1)for u in ratios)+1.e4*sum(u>1 for u in ratios)
                        if v not in best or (total,rank)<(best[v][1],best_rank[v]):
                            best[v]=(v,total,path|{item['beam']:selected})
                            best_rank[v]=rank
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
