"""Per-bay fit for corrected models. Axis-aligned solid envelopes, mm and kN. See README.md."""
import math,json
from collections import defaultdict
from itertools import product
import numpy as np
from calculate import BASE,OUT,read,save,metadata,mech
from mass import HEAD,SIDE,STUDY,WIDTH

def overlap(s,c,support):
    """Signed fit at an upper floor. s and c are local envelope minima and maxima."""
    lo,hi,ids=support
    diff=np.maximum(s-hi,lo-c)
    gaps=np.linalg.norm(np.maximum(diff,0),axis=1)
    peak=np.argmax(np.min(np.minimum(c,hi)-np.maximum(s,lo),axis=1))
    return (float(min(gaps)), max(0.,float(np.min(np.minimum(c,hi[peak])-np.maximum(s,lo[peak])))),
        str(ids[np.argmin(gaps)]))
def fit(m,d,arms):
    """Under-slab assumption. Each upper beam and floor workline is at its upper face."""
    xyz={int(k):np.round(np.array(v[:3])*1000,3) for k,v in d['nodes'].items()}
    floor_beams=defaultdict(list)
    for f in d['frames']:
        if f['category']!='BEAM':continue
        assert f['physical_width_m']==WIDTH/1000 and f['physical_depth_m']==1.
        a,b=[xyz[n] for n in f['nodes']]
        assert a[2]==b[2] and sum(a[:2]==b[:2])==1
        w=np.where(a[:2]==b[:2],WIDTH/2,0.)
        floor_beams[a[2]].append((np.minimum(a,b)-np.r_[w,1000.],np.maximum(a,b)+np.r_[w,0.],f['object']))
    assert len(floor_beams)==25
    assert all(s['properties']['thickness']==.14 for s in d['shells'] if s['category']=='FLOOR')
    table=[]
    pairs=defaultdict(list)
    for a in arms:pairs[a['apex']].append(a)
    for node,ab in sorted(pairs.items()):
        assert len(ab)==2
        a,b=ab
        axis=next(i for i in range(2) if abs(xyz[a['foot']][i]-xyz[b['foot']][i])>0)
        pos=xyz[node]
        assert abs(xyz[a['foot']][axis]-xyz[b['foot']][axis])==6000
        assert np.allclose(.5*(xyz[a['upper']]+xyz[b['upper']]),pos)
        raw=floor_beams[pos[2]]
        supports=(np.array([q[0] for q in raw]),np.array([q[1] for q in raw]),[q[2] for q in raw])
        def check(x0,x1,y0,y1,z0,z1):
            s=pos+np.array([x0,y0,z0])[[axis,1-axis,2]]
            c=pos+np.array([x1,y1,z1])[[axis,1-axis,2]]
            return overlap(s,c,supports)
        top=1000*(SIDE-3.8)+750
        bot=top-1500
        htop=1000*(HEAD-3.8)+295
        assert abs(top+140)<1e-8 and abs(htop+1050)<1e-8
        plus=check(-2200,2200,425,725,bot,top)
        minus=check(-2200,2200,-725,-425,bot,top)
        head=check(-650,650,-425,425,htop-590,htop)
        walls=sum(p['role']=='Wall' for p in ab)
        table.append(dict(layout=m,apex=node,mode=a['mode'],axis='XY'[axis],level=int(round(pos[2]/3800)),
            foot_i=a['foot'],foot_j=b['foot'],wall_arms=walls,
            nearest_beam_plus=plus[2],nearest_beam_minus=minus[2],nearest_beam_head=head[2],
            gap_plus_mm=round(plus[0],4),gap_minus_mm=round(minus[0],4),gap_head_mm=round(head[0],4),
            beam_penetration_mm=round(max(plus[1],minus[1],head[1]),4),
            side_vs_slab_mm=round(-140-top,4),seat_above_support_mm=round(1000*SIDE-2775,4),
            heel_root_top_mm=round(1000*SIDE-440+280,4),
            seat_lateral_projection_gap_mm=575-390/2-WIDTH/2,
            wall_bracket_horizontal_mm=800-700 if walls else None,
            wall_bracket_transverse_mm=575-280 if walls else None,status='HOLD'))
    return table
def weld():
    """Force per side and conditional rectangular welded-root stress screen."""
    import seat
    out=[]
    # Interpret the inherited 390 by 560 seat as a solid section with a matching CJP.
    # This is not a weld group model, and the plate beneath may be much thinner.
    for mode,vals in [('CHS',(mech.T,-mech.C,-.54*mech.C,-.3*mech.C,0.)),('FVD',(5200.,-5200.,0.))]:
        for offset,k in product((-50,0,50),(.25,.5,1.,2.,4.)):
            controls=[]
            for a,b in product(vals,repeat=2):
                p=np.array([(b-a)*mech.G,-(a+b)*mech.S])
                arms=seat.supports(offset,k)[0]@p
                for j,(hx,mz,v,mx,my) in enumerate(arms):
                    v0=abs(v)/2+abs(my)/seat.L+1.5*(seat.BOX/2+(seat.CROSS+80)/4)*77.0085/77
                    w=abs(mz)/seat.L
                    h=abs(hx)+.05*v0
                    # Perpendicular normal, shear and torsion of the seat at the 440 eccentricity.
                    n=h*(1+6*440/560)/(390*560)+w*440/(560*390**2/6)
                    shear=1.5*math.hypot(v0,w)/(390*560)+abs(mx)/2/(.20*560*390**2)
                    norm=n/min(.9*.345,.75*.45)
                    tau=shear/min(.6*.345,.75*.6*.45)
                    vm=math.hypot(n,math.sqrt(3)*shear)/.3105
                    # Simple uniform shear-only lower bound over a four-sided perimeter fillet.
                    leg=math.hypot(v0,w)/(.75*.6*.55*.707*2*(390+560))
                    controls.append((vm,norm,tau,leg,a,b,j,h,v0,w,mx/2000))
            vm,_,_,_,a,b,j,h,v0,w,mx=max(controls)
            out.append(dict(mode=mode,offset_mm=offset,stiffness_ratio=k,arm_i_kN=a,arm_j_kN=b,side=j,
                H_bound_kN=h,V_bound_kN=v0,transverse_bound_kN=w,twist_kNm=mx,
                gross_equivalent=vm,normal_base_max=max(c[1] for c in controls),
                shear_base_max=max(c[2] for c in controls),
                shear_only_fillet_leg_lower_bound_mm=max(c[3] for c in controls),status='HOLD'))
    return out
def run(loaded=None):
    _,legs=loaded or metadata()
    bays=[]
    for i in range(1,7):
        m=f'M{i}'
        model=json.loads((STUDY/m/'OpenSees_Complete_Model_Data_V118.json').read_bytes())
        bays+=fit(m,model,[r for r in legs if r['layout']==m])
    assert len(bays)==188 and sum(r['wall_arms'] for r in bays)==80
    save('BayFit',bays)
    print('Bays',len(bays),sum(r['beam_penetration_mm']>0 for r in bays))
    for k in ['gap_plus_mm','gap_minus_mm','gap_head_mm','beam_penetration_mm']:
        print(k,min(r[k] for r in bays),max(r[k] for r in bays))
    w=weld();save('SeatRoot',w)
    for k in ['gross_equivalent','normal_base_max','shear_base_max','shear_only_fillet_leg_lower_bound_mm']:
        print(k,max(r[k] for r in w))
if __name__=='__main__':run()
