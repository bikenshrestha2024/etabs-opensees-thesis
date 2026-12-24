"""Floor weight of NBC 105:2025 5.2 (printed p. 30): present lumping against the exact cut at the mid-heights.

    python floor_weights.py <folder with M0 to M6>

Run it beside the results of direct_period.py, named d_<layout>_<state>_1.json.
"""
import json,math,sys
R=sys.argv[1]
def cs(T): return 2.5 if T<=1 else 2.5/T
def Cd(T,s): return cs(T)*.35/(3.5*1.4) if s=='ULS' else .2*cs(T)*.35/1.2
for m in ('M0','M3','M5','M6'):
    d=json.load(open(f'{R}/{m}/OpenSees_Complete_Model_Data_V118.json',encoding='utf-8-sig')); N={int(k):v for k,v in d['nodes'].items()}
    H=[g['master_xyz'][2] for g in d['diaphragms']]; Z=[0.]+H; cut=[(a+b)/2 for a,b in zip(Z,H)]; b=d['etabs_beam_weight_audit']; kb=b['selected_beam_weight_kN']/b['gross_beam_weight_kN']
    def share(z0,z1):
        if z1-z0<1e-9: return {next((i for i,c in enumerate(cut) if z0<c-1e-9),len(cut)):1.}
        e=[-9e9]+cut+[9e9]; return {i:x/(z1-z0) for i in range(len(Z)) if (x:=min(z1,e[i+1])-max(z0,e[i]))>1e-9}
    W=[0.]*len(Z)
    for s in d['shells']:
        p=s['properties']; z=[N[n][2] for n in s['nodes']]
        for i,f in share(min(z),max(z)).items(): W[i]+=p['weight']*p['thickness']*s['area']*f
    for s in d['frames']:
        p=s['properties']; z=sorted(N[n][2] for n in s['nodes'])
        for i,f in share(*z).items(): W[i]+=p['weight']*p['A']*s['length']*f*(kb if s['category']=='BEAM' else 1)
    for name,v in d['unfactored_patterns'].items():
        if name=='Self Weight': continue
        for n,l in v.items():
            x=abs(l if isinstance(l,(int,float)) else l[2] if len(l)>2 else l[0]); W[next(i for i,h in enumerate(Z) if abs(h-N[int(n)][2])<1e-6)]+=x*(.3 if name=='Live' else 1.)
    exact=W[1:]; assert abs(sum(W)-(d['total_downward_load_kN']))<30,(sum(W),d['total_downward_load_kN'])
    for s in ('ULS','SLS'):
        r=json.load(open(f'd_{m}_{s}_1.json')); out=[]
        for a in 'XY':
            u=r[a]['u']; T=[]
            for w in (r['W'],exact):
                k=1+(r[a]['emp']-.5)/2; q=[x*h**k for x,h in zip(w,H)]; V=Cd(r[a]['emp'],s)*sum(w); F=[V*x/sum(q) for x in q]
                # displacements are kept in shape and scaled with the work of the new forces, a first-order estimate
                F0=[Cd(r[a]['emp'],s)*sum(r['W'])*x/sum(y*h**k for y,h in zip(r['W'],H)) for x in (y*h**k for y,h in zip(r['W'],H))]
                f=sum(x*y for x,y in zip(F,u))/sum(x*y for x,y in zip(F0,u)); T.append(2*math.pi*math.sqrt(sum(x*(f*y)**2 for x,y in zip(w,u))/(9.81*sum(x*f*y for x,y in zip(F,u)))))
            t=[min(x,r[a]['limit']) for x in T]; out.append(f"{a}: T {T[0]:.4f} -> {T[1]:.4f} V {Cd(t[0],s)*sum(r['W']):,.0f} -> {Cd(t[1],s)*sum(exact):,.0f} |")
        print(m,s,*out)
    print('   W present',round(sum(r['W']),1),'exact',round(sum(exact),1),f"({(sum(r['W'])/sum(exact)-1)*100:+.2f}%)",'floor 1',round(r['W'][0]),round(exact[0]),'floor 2',round(r['W'][1]),round(exact[1]),'roof',round(r['W'][-1]),round(exact[-1]))
