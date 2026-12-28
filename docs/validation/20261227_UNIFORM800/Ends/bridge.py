"""Two-storey transfer sensitivity. Static geometry and bounds only."""
from trial import OUT,read,write,check,trace,np,json,Path,sys,product,T,C
from transfer import capacity
from math import sqrt,hypot
from collections import defaultdict
from functools import lru_cache

@lru_cache(None)
def probe(types, q, speed):
    arm=1900+912
    f=5200*speed**.4
    opts=[]
    for dx,dy,tag in types:
        pairs=capacity((f,-f,0) if tag=='FVD' else (T,-C,-.54*C,-.30*C,0))
        block=[]
        for i in pairs:
            if q=='balanced' and i['share']!=.5:continue
            h=i['H_kN']
            top=(i['moment_kNm']*1000+1900*h)/4370
            base=h-top
            check(abs(2470*top-1900*base-i['moment_kNm']*1000)<1e-6,'cantilever balance')
            block.append([top*dx,top*dy,base*dx,base*dy,i['V_kN'],i['force_at_toe_kN']])
        opts.append(np.array(block))
    def extremum(v):
        return max(sum(np.max(sign*(a@v)) for a in opts) for sign in (-1,1))
    upper=max(extremum(k) for k in np.eye(6)[:2])
    lower=max(extremum(k) for k in np.eye(6)[2:4])
    vertical=extremum(np.eye(6)[4])
    # Four-post box truss with ideal plane sections. Corner chord P=N/4 +/- Mx/4e +/- My/4e.
    chord=max(extremum(np.array([0.,0.,sx*arm/4000,sy*arm/4000,.25,0.])) for sx,sy in product([-1,1],repeat=2))
    b,t=320,55
    area=b*b-(b-2*t)**2
    modulus=(b**4-(b-2*t)**4)/(6*b)
    dead=4*area*4370*77e-9
    collar=(1600**2-1300**2)*560*77e-9
    rim=77e-9*(4*1250*380*130*2+(2140**2-2060**2)*760)+24.993e-9*4*1300*380*500
    stress=1000*vertical/(4*330*1250)
    return dict(H_at_minus1900_kN=lower,H_at_2470_kN=upper,
        required_fc_MPa=max(upper,lower)*1000/(1300*560*.65*.85),V_kN=vertical,
        four_face_30=stress/(.65*.85*30),two_face_30=stress*2/(.65*.85*30),
        key_shear_MPa=vertical*1000/(4*500*1300),lip_index=3*stress*(355**2-25**2)/130**2/310.5,
        truss_max_chord_kN=chord,truss_chord_index=chord*1000/(area*310.5),
        bare_posts_flexure=lower*arm*1000/(4*modulus*310.5),post_weight_kN=dead,
        lower_at_minus1900_kN=collar+rim)

def overlap(x,y,panel):
    # Separating-axis overlap of rectangular opening and each convex floor panel.
    poly=panel-[x,y]
    e=np.roll(poly,-1,axis=0)-poly
    for u,v in e:
        axis=np.array([v,-u])
        limit=185*np.abs(axis).sum()
        if limit and np.min(poly@axis)>=limit-1.e-6 or limit and np.max(poly@axis)<=-limit+1.e-6:return False
    return True

def main(root):
    out=[]
    legs=read(OUT/'Legs.csv')+read(OUT/'Devices.csv')
    for status in read(OUT/'Layouts.csv'):
        m=status['layout']
        source=root/m/'OpenSees_Complete_Model_Data_V118.json'
        check(trace(source)==status['trial_identity'],'U800 identity')
        data=json.loads(source.read_bytes())
        panels=defaultdict(list)
        for panel in data['shells']:
            if panel['category']!='FLOOR': continue
            p=np.array([data['nodes'][str(j)][:3] for j in panel['nodes']])*1000
            panels[round(p[0,2])].append(p[:,:2])
        nodes=defaultdict(list)
        for r in legs:
            if r['layout']==m and r['role']=='Column':nodes[r['foot']].append(r)
        for node,items in sorted(nodes.items()):
            types=tuple((float(r['dx']),float(r['dy']),'FVD' if 'Cd' in r else 'CHS') for r in items)
            x,y,z=[float(items[0][k])*1000 for k in ('x_m','y_m','z_m')]
            floor=panels[round(z)]
            check(floor,'missing slab')
            count=0
            for dx,dy in product([-1000,1000],repeat=2):
                p,q=x+dx,y+dy
                hit=any(overlap(p,q,r) for r in floor if min(r[:,0])<p+185 and max(r[:,0])>p-185 and
                        min(r[:,1])<q+185 and max(r[:,1])>q-185)
                count+=int(hit)
            for spread in ('balanced','variable'):
                out.append(dict(layout=m,node=node,z_mm=z,spread=spread,number_CHS=sum(j[2]=='CHS' for j in types),
                  number_FVD=sum(j[2]=='FVD' for j in types),slab_openings=count,**probe(types,spread,1.),status='HOLD'))
    write('TwoLevels',out)
    print('Column stations',len(out)//2,'slab conflicts',sum(i['slab_openings'] for i in out)//2)
if __name__=='__main__':main(Path(sys.argv[1]))
