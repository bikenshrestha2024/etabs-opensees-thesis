"""Period of NBC 105:2025 straight in OpenSeesPy, without project code, on 32 supports.

    python direct_period.py <record.json> <split> [result.json]

``record.json`` comes from record_commands.py. ``split`` 1 is the present mesh, 2 and 3 cut every panel 2x2 and 3x3.
Clauses, NBC 105:2025: 4.1.2 and Table 4-1 (printed pp. 22-24), 4.2 (p. 27), 5.1.1-5.1.3 (pp. 28-30), 5.2 (p. 30),
6.1-6.3 (pp. 38-39).
"""
import json,math,sys,time
from collections import defaultdict
import openseespy.opensees as ops
rec=json.load(open(sys.argv[1])); n=int(sys.argv[2]); state='SLS' if 'SLS' in sys.argv[1] else 'ULS'; t0=time.time(); g=9.81
C=rec['calls']; by=defaultdict(list)
for c in C: by[c[0]].append(c[1:])
N={c[0]:tuple(c[1:4]) for c in by['node']}; masters=rec['masters']; H=[N[m][2] for m in masters]
gone=set(); el={}
for c in C:
    if c[0]=='remove': el.pop(c[2])
    if c[0]=='element': el[c[2]]=c[1:]
fixed=[c for c in by['fix'] if c[0] not in masters]; assert sorted(c[0] for c in fixed)==rec['supports'] and len(fixed)==32
# ---------- refinement: every shell n x n, every continuous frame n pieces, nodes shared by position
key=lambda p:tuple(round(v,6) for v in p); at={key(p):k for k,p in N.items() if k not in masters}; nxt=[max(N)+1000]
def node(p):
    k=key(p)
    if k not in at: at[k]=nxt[0]; N[nxt[0]]=tuple(p); nxt[0]+=1
    return at[k]
lerp=lambda a,b,t:tuple(x+(y-x)*t for x,y in zip(a,b))
shells=[]; frames=[]; whole={}; ties=[]; hang=set(); owner={}
for e in el.values():
    if e[0]=='ASDEmbeddedNodeElement': ties.append(e); hang.add(e[2])
for e in el.values():
    if e[0]=='ShellMITC4':
        q=[N[k] for k in e[2:6]]; flat=max(p[2] for p in q)-min(p[2] for p in q)<1e-6
        grid=[[node(lerp(lerp(q[0],q[1],i/n),lerp(q[3],q[2],i/n),j/n)) for i in range(n+1)] for j in range(n+1)]
        for j in range(n):
            for i in range(n): shells.append(([grid[j][i],grid[j][i+1],grid[j+1][i+1],grid[j+1][i]],e[6],flat))
        if n>1 and not flat:
            ring=[(e[2],e[3],grid[0]),(e[3],e[4],[r[-1] for r in grid]),(e[5],e[4],grid[-1]),(e[2],e[5],[r[0] for r in grid])]
            for a,b,line in ring:
                if a in hang or b in hang: owner.update({k:1 for k in line[1:-1]})
    elif e[0]=='elasticBeamColumn':
        a,b=e[2],e[3]; m=1 if any(e[k] for k in (-3,-1)) else n
        line=[node(lerp(N[a],N[b],i/m)) for i in range(m+1)]; whole[e[1]]=(len(frames)+1,len(frames)+m,a,b); frames+= [([line[i],line[i+1]],e[4:]) for i in range(m)]
# a wall node inside another panel's edge is tied to that panel, as in the present model
edges=defaultdict(list)
for s,(q,_,flat) in enumerate(shells):
    for i in range(4): edges[frozenset((q[i],q[(i+1)%4]))].append(s)
box=defaultdict(list); touch=defaultdict(list)
for s,(q,_,_) in enumerate(shells):
    for i in q: touch[i].append(s)
def cell(p): return tuple(int(math.floor(v/1.0)) for v in p)
for ed in edges:
    a,b=(N[k] for k in ed); steps=int(max(abs(x-y) for x,y in zip(a,b))/.5)+2
    for c in {cell(lerp(a,b,i/steps)) for i in range(steps+1)}: box[c].append(ed)
def host(p,me):
    c=cell(p); out=[]
    for dx in(-1,0,1):
        for dy in(-1,0,1):
            for dz in(-1,0,1):
                for ed in box.get((c[0]+dx,c[1]+dy,c[2]+dz),()):
                    if me in ed: continue
                    a,b=(N[k] for k in ed); L=math.dist(a,b)
                    if abs(math.dist(a,p)+math.dist(p,b)-L)<1e-7*max(L,1): out.append(ed)
    return out
if n==1: links=[(e[2:e.index('-K')],e[-1]) for e in ties]
else:
    links=[]; K=ties[0][-1]
    for k in sorted(hang|set(owner)):
        eds=[ed for ed in set(map(frozenset,host(N[k],k)))]
        level=any(abs(N[k][2]-h)<1e-6 for h in H)
        eds=[(ed,s) for ed in eds for s in edges[ed] if shells[s][2]==level]
        if not eds: continue
        ed,s=min(eds,key=lambda x:(math.dist(*(N[i] for i in x[0])),x[1])); a,b=ed
        third=next(i for i in shells[s][0] if i not in ed and any(frozenset((i,j)) in edges and s in edges[frozenset((i,j))] for j in ed))
        tie=[k,a,b,third]
        if not level:       # an upright host needs the four-node tie (OpenSees TRI_3D_U drops z); the fourth node carries no load
            sub=lambda i:[x-y for x,y in zip(N[i],N[a])]; u,v=sub(b),sub(third)
            nrm=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]; vol=lambda i:sum(x*y for x,y in zip(nrm,sub(i)))
            fourth=max((i for m in (a,b,k) for q in touch[m] for i in shells[q][0] if i!=k),key=lambda i:(abs(vol(i)),-i)); assert abs(vol(fourth))>1e-3
            tie=[k,a,b,third,fourth] if vol(fourth)>0 else [k,b,a,third,fourth]
        links.append((tie,K))
# ---------- plain OpenSeesPy model
ops.wipe(); ops.model('basic','-ndm',3,'-ndf',6)
for k,p in N.items(): ops.node(k,*p)
for c in by['fix']: ops.fix(*c)
level=defaultdict(list)
for k,p in N.items():
    if k not in masters: level[round(p[2],5)].append(k)
for m in masters: ops.rigidDiaphragm(3,m,*level[round(N[m][2],5)])
for c in by['section']: ops.section(*c)
trans={}; tag=1
for c in by['geomTransf']: trans[c[1]]=c
for q,a in frames:
    c=trans[a[6]]; ops.geomTransf('Linear',tag,*c[2:]); ops.element('elasticBeamColumn',tag,*q,*a[:6],tag,*a[7:]); tag+=1
for q,sec,_ in shells: ops.element('ShellMITC4',tag,*q,sec); tag+=1
for q,K in links: ops.element('ASDEmbeddedNodeElement',tag,*q[:4],*map(str,q[4:]),'-K',K); tag+=1
print(f'{state} split {n}: nodes {len(N)}, shells {len(shells)}, frames {len(frames)}, ties {len(links)}, fixed supports {len(fixed)}',flush=True)
# ---------- lumped floor weight, NBC 5.2: between the mid-heights of adjacent storeys
mass={c[0]:c[1:4] for c in by['mass']}; mid=[(a+b)/2 for a,b in zip([0]+H,H)]
def lump(rule):
    W=[0.]*len(H)
    for k,m in mass.items():
        z=N[k][2]; i=max(sum(z>=c-1e-7 for c in mid)-1,0 if rule=='design' else -1)
        if i>=0: W[i]+=(m[0] if rule=='design' else m[2])*9.81
    return W
def cs(T): return 2.5 if T<=1 else 2.5/T if T<=4 else 2.5*4/T**2          # Eq. 4.1(2), Table 4-1, soil C, static method (Ta = 0)
s=rec['site']; Z,I=s['Z'],s['I']
def Cd(T): return cs(T)*Z*I/(s['rmu']*s['omegau']) if state=='ULS' else .2*cs(T)*Z*I/s['omegas']      # 6.1(1), 4.2(1), 6.1(2)
def forces(W,T):
    V=Cd(T)*sum(W); k=1 if T<=.5 else 2 if T>=2.5 else 1+(T-.5)/2; q=[w*h**k for w,h in zip(W,H)]; return [V*x/sum(q) for x in q]   # 6.2(1), 6.3(1)
W=lump('design'); emp=[.075/math.sqrt(a)*H[-1]**.75 for a in (rec['aw']['X'],rec['aw']['Y'])]               # 5.1(2)
step=[0]
def solve(loads):
    step[0]+=1; k=step[0]; ops.timeSeries('Rectangular',k,k-.5,k+.5); ops.pattern('Plain',k,k)
    for nd,v in loads.items(): ops.load(nd,*v)
    if k==1:
        ops.constraints('Transformation'); ops.numberer('RCM'); ops.system('UmfPack'); ops.algorithm('Linear','-factorOnce'); ops.integrator('LoadControl',1.); ops.analysis('Static')
    if ops.analyze(1): raise SystemExit('solve failed')
out=dict(state=state,split=n,W=W,H=H)
for d,ax in enumerate('XY'):
    F=forces(W,emp[d]); solve({m:[F[i] if j==d else 0. for j in range(6)] for i,m in enumerate(masters)})
    ops.reactions(); R=sum(ops.nodeReaction(c[0],d+1) for c in fixed); assert abs(R+sum(F))<1e-5*sum(F),(R,sum(F))
    u=[ops.nodeDisp(m,d+1) for m in masters]; tw=max(abs(ops.nodeDisp(m,6)) for m in masters)
    T=2*math.pi*math.sqrt(sum(w*x*x for w,x in zip(W,u))/(g*sum(f*x for f,x in zip(F,u)))); use=min(T,1.25*emp[d])                        # 5.1(1), 5.1.3
    act={}
    for t,(p1,p2,a,b) in whole.items():
        f1,f2=ops.eleForce(p1),ops.eleForce(p2); up=abs(N[a][2]-N[b][2]); run=math.hypot(N[a][0]-N[b][0],N[a][1]-N[b][1])
        kind='column' if run<1e-6 else 'beam' if up<1e-6 else 'brace'
        act[t]=[kind,round(min(N[a][2],N[b][2]),3),abs(f1[d]) if kind=='column' else abs(f1[2]),max(math.hypot(*f1[3:5]),math.hypot(*f2[9:11])),max(abs(f1[2]),abs(f1[d]))]
    out['act'+ax]=act; low=[x for x in act.values() if x[0]=='column' and x[1]<1e-6]; share=sum(x[2] for x in low)/sum(F)
    print(f'  {ax}: ground-storey columns carry {share*100:.1f} % of the base shear',flush=True)
    full={k:[ops.nodeDisp(k,j) for j in (1,2,3)] for k in mass}; q=None
    for it in range(3 if n==1 else 0):          # inverse iteration on the distributed nodal masses = natural period of the same model
        P={k:[mass[k][j]*full[k][j] if j<2 else 0. for j in range(3)]+[0.]*3 for k in mass}
        P={k:v for k,v in P.items() if any(v)}; solve(P); new={k:[ops.nodeDisp(k,j) for j in (1,2,3)] for k in mass}
        w2=sum(P[k][j]*new[k][j] for k in P for j in (0,1))/sum(mass[k][j]*new[k][j]**2 for k in mass for j in (0,1)); q=2*math.pi/math.sqrt(w2)
        big=max(abs(v[d]) for v in new.values()); full={k:[x/big for x in v] for k,v in new.items()}
    out[ax]=dict(T=T,emp=emp[d],limit=1.25*emp[d],used=use,V=Cd(use)*sum(W),u=u,twist=tw,natural=q)
    print(f'  {ax}: Rayleigh {T:.4f} s | empirical {emp[d]:.4f} | 1.25x {1.25*emp[d]:.4f} | used {use:.4f} s | V {Cd(use)*sum(W):,.0f} kN | roof {u[-1]*1000:.2f} mm | natural {q and round(q,4)} s | twist {tw:.1e}',flush=True)
print(f'  W {sum(W):,.1f} kN, roof {W[-1]:,.1f} | seconds {time.time()-t0:.0f}'); json.dump(out,open(sys.argv[3],'w')) if len(sys.argv)>3 else None
