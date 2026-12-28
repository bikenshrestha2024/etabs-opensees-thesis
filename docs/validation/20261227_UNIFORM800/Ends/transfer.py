"""U800 local reactions and preliminary load-path bounds. No building solution."""
from trial import OUT,read,write,G,S,T,C,check,RADIUS,BOX_AREA,TF,TW,SEAT
from math import hypot,sqrt
from collections import defaultdict
from itertools import product

# x inward from near foot. z positive up. kN and mm.
def group(a,b,q):
    H=(b-a)*G
    V=-(a+b)*S
    left=V/2+890*H/4400
    right=V-left
    check(abs(2200*(left-right)-890*H)<1.e-6,'unbalanced beam')
    net=a*S+left
    check(abs(net+b*S+right)<1.e-8,'vertical imbalance')
    h0=G*a+q*H
    # Moment about the floor node. The lower toe is on its working line.
    m0=2910*q*H-800*left
    upper=(m0-912*h0)/(2470-912)
    lower=h0-upper
    check(abs(m0-2470*upper-912*lower)<1.e-6,'bearing couple')
    return dict(near_kN=a,far_kN=b,share=q,upper_kN=upper,lower_kN=lower,V_kN=net,H_kN=h0,
        moment_kNm=m0/1000,seat_kN=left,force_at_toe_kN=a*S)

def capacity(loads):
    return [group(a,b,q) for a,b,q in product(loads,loads,(0,.5,1))]

def plate(rows):
    # Boundary line stress at a vertical interface. No share of existing force in P36 reserved.
    out=[]
    for base,height in ((0,2300),(0,3800),(-600,4400),(-1200,5000)):
        for share in (0,.5,1):
            for r in rows:
                if r['share']!=share:continue
                H,V=r['H_kN'],r['V_kN']
                M=r['moment_kNm']*1000-H*(base+height/2)
                sigma=abs(H)/height+6*abs(M)/height**2
                flow=abs(V)/height
                stress=hypot(sigma,sqrt(3)*flow)*1000/36
                out.append(dict(start_z_mm=base,depth_mm=height,normal_kN_mm=sigma,shear_kN_mm=flow,
                    moment_at_seam_kNm=M/1000,stress_MPa=stress,index=stress/310.5,**r))
    return out

def results():
    steel=read(OUT/'Legs.csv')
    fvd=read(OUT/'Devices.csv')
    sections=read(OUT/'Crosshead.csv')
    layouts=read(OUT/'Layouts.csv')
    nodes=defaultdict(list)
    for r in steel+fvd:nodes[r['layout'],r['foot']].append(r)
    probe=capacity((T,-C,-.54*C,-.30*C,0))
    write('Equilibrium',probe)
    envelopes=[]
    walls=[]
    for speed in (0.,.25,.5,1.):
        check(all(float(i['Cd'])==5200 and float(i['alpha'])==.4 for i in fvd),'device inputs')
        force=5200*speed**.4
        fluid=capacity((force,-force,0))
        for label,z in [('CHS',probe),('FVD',fluid)]:
            if label=='CHS' and speed:continue
            for r in plate(z):
                walls.append(dict(port=label,velocity_m_s=speed if label=='FVD' else None,**r))
        for (m,node),legs in nodes.items():
            types=['FVD' if 'Cd' in r else 'CHS' for r in legs]
            if speed and 'FVD' not in types: continue
            dirs=[(float(i['dx']),float(i['dy'])) for i in legs]
            check(len(set(dirs))==len(dirs) and len({r['role'] for r in legs})==1,'ports')
            wall=legs[0]['role']=='Wall'
            for case in ('balanced','variable'):
                # Aggregate independent port bounds. Retain correlation between a and b inside each port.
                opts=[probe if mode=='CHS' else fluid for mode in types]
                if case=='balanced':opts=[[r for r in group if r['share']==.5] for group in opts]
                def bound(key,axis=None):
                    worst=0
                    for sign in (-1,1):
                        maximum=sum(max(sign*r[key]*(1 if axis is None else d[axis]) for r in group)
                                    for d,group in zip(dirs,opts))
                        worst=max(worst,maximum)
                    return worst
                lower=max(bound('lower_kN',i) for i in (0,1))
                upper=max(bound('upper_kN',i) for i in (0,1))
                net=bound('V_kN')
                toe=bound('force_at_toe_kN')
                # Corbel wraps 245 out. Deduct 25 at both edges of the 1,300 x 245 pad.
                area=4*1250*195
                axial=net*1000/area
                bending=3*axial*(220**2-25**2)/110**2
                # 40 mm surround, four sides. Compression projected normal to ledge.
                wrap=net*1000/(4*1250*40)
                shear=net*1000/(4*1300*150)
                envelopes.append(dict(layout=m,foot=node,upper=legs[0]['upper'],port_type=legs[0]['role'],
                     CHS=types.count('CHS'),FVD=types.count('FVD'),shared=len(set(types))==2,
                     dashpot_m_s=speed if 'FVD' in types else None,device_kN=force if 'FVD' in types else None,
                     spread=case,lower_H_kN=lower,upper_H_kN=upper,vertical_net_kN=net,lower_vertical_only_kN=toe,
                     lateral_pads_required_fc_MPa=None if wall else 1000*max(lower,upper)/(1300*560*.65*.85),
                     pad_MPa=None if wall else axial,bearing_30=None if wall else axial/(.65*.85*30),
                     bearing_35=None if wall else axial/(.65*.85*35),
                     one_face_35=None if wall else 4*axial/(.65*.85*35),
                     lip_bending_index=None if wall else bending/310.5,wrap_axial_index=None if wall else wrap/310.5,
                     nominal_key_direct_shear_MPa=None if wall else shear,
                     tie_area_500_mm2=None if wall else net*1e3/(.87*500),
                     decision='HOLD'))
    write('NodeBounds',envelopes)
    write('WallTransfer',walls)
    # Four corner strips of 130 x 240 are a trial bridge between rings.
    # Sizes form a minimum component ledger, excluding damper hardware unless reserved explicitly.
    unit=77e-9
    collar=unit*560*((1600**2-1300**2)+(1440**2-1300**2))
    strap=unit*4*130*240*(2160-1192)
    key=unit*(4*1250*245*110*2+(1870**2-1790**2)*370)+24.993e-9*4*1300*245*150
    rows=[]
    for m in layouts:
        layout=m['layout']
        for label in ('Heavy','Thin','Revised'):
            values=[i for i in sections if i['option']==label]
            per=float(values[0]['weight_4400_kN'])
            for include in (False,True):
                if include and int(m['FVD_reserved'])==0:continue
                seats=[legs for (name,_),legs in nodes.items() if name==layout and (include or any('Cd' not in r for r in legs))]
                nc=sum(1 for g in seats if g[0]['role']=='Column')
                nw=len(seats)-nc
                bays=(int(m['CHS'])+(int(m['FVD_reserved']) if include else 0))/2
                # Column seat blanks are already inside the 150 band. Wall seats extend 300 to 800.
                # The two inward seat blanks on orthogonal returns share one 390 x 390 corner.
                banks=[[r for r in g if include or 'Cd' not in r] for g in seats if g[0]['role']=='Wall']
                corners=sum(len(g)==2 for g in banks)
                seat=unit*560*(2*390*500*sum(map(len,banks))-390**2*corners)
                wt=per*bays+nc*(collar+strap+key)+seat
                tw,tf=float(values[0]['tw']),float(values[0]['tf'])
                extra=2*1600*(300*1500-(300-2*tw)*(1500-2*tf))*unit*bays
                rows.append(dict(layout=layout,option=label,FVD_equal_receiver_budget=include,bays=bays,
                 column_pairs=nc,wall_pairs=nw,corner_intersections=corners,spans_kN=per*bays,bands_kN=nc*collar,straps_kN=nc*strap,
                 key_steel_RC_kN=nc*key,seat_blank_kN=seat,subtotal_kN=wt,subtotal_t=wt/9.80665,
                 extra_if_6000_kN=extra,untrimmed_6000_subtotal_kN=wt+extra,
                 peak_box=max(float(i['box_index']) for i in values),decision='HOLD'))
    write('Weight',rows)
    print('Node bounds',len(envelopes),'vertical',max(i['vertical_net_kN'] for i in envelopes))
    print('Minimum collar-key clearance mm',(1790*G-RADIUS)/S-935)
if __name__=='__main__':results()
