"""Fixed-force sensitivity of the common opening cage at 4.000 m. No model changes."""
import math as m
from collections import defaultdict
from demand import rd,here,read,save,layouts,np,H
from mass import wall,profile
from plate_check import pier_inputs

A=lambda d:m.pi*d*d/4
def jamb():
    src=[r for r in read(here/'Anchorage.csv')if r['variant']=='R96']
    seats={(r['beam'],r['station_mm']):r for r in read(here/'Seats.csv')if r['variant']=='R96'}
    stud={}
    for g,w,h,x,z,mask in pier_inputs():
        if w==6000: continue
        left=int(g['pier'].split('_X')[-1].split('-')[0])*1000
        for edge in (left,left+w):
            if edge not in (6000,18000):
                stud[g['pier'],str(edge)]=min(abs(x[mask.any(axis=(0,1))]+left-edge))-16.
    hor=[];vert=[]
    for r in src:
        key=r['beam'],r['station_mm']
        meta=dict(beam=key[0],pier=r['pier'],station_mm=key[1],floor=r['floor'])
        reserve=float(seats[key]['face_reserved_mm'])
        for n in [16,17,18]:
            pitch=(1500-2*(40+12)-28)/(n-1)
            need=float(r['H_need_per_face_mm2'])
            hor.append(dict(**meta,D28_per_face=n,area_mm2=n*A(28),required_mm2=need,
               use=need/(n*A(28)),pitch_mm=pitch,clear_mm=pitch-28,
               trial_40db_mm=1120,face_reserved_mm=reserve,remaining_after_cover_link_D28_mm=reserve-40-12-28,
               status='HOLD'))
        base=800 if r['pier'].endswith('_X10-14')else 400
        req=float(r['V_total_need_mm2'])
        assert m.isclose(100*req/(base*600),float(r['V_nominal_pct']))
        # Equal paired bars by area only. Never credit displaced concrete or steel web as rebar.
        for width in ([400,450,500,525,550,575,600] if base==400 else [800]):
            for d in (25,28,32,36,40):
                n=max(3,m.ceil(req/(2*A(d))-1.e-10))
                As=2*n*A(d)
                pitch=(width-2*(40+12)-d)/(n-1)
                end=stud[r['pier'],key[1]]-width
                den=100*As/(width*564)
                clear=pitch-d
                stack=reserve-40-12-28-d
                vert.append(dict(**meta,zone_mm=width,need_mm2=req,d_mm=d,n_per_face=n,provided_mm2=As,
                        area_use=req/As,zone_min_4net_mm=As/(.04*564),zone_min_4p4net_mm=As/(.044*564),
                        gross_pct=100*As/(width*600),net_pct=den,clear_mm=clear,
                        gap_to_first_stud_head_mm=end,coincident_face_margin_mm=stack,
                        area_spacing_stud_screen=bool(den<=4 and clear>=max(d,25) and end>=25 and As>=req-1.e-6),
                        status='HOLD'))
    assert len(src)==len(seats)==200 and len(hor)==600 and len(vert)==4000
    save('HorizontalOptions',hor);save('VerticalOptions',vert)
    for n in (16,17,18):
        q=[r for r in hor if r['D28_per_face']==n]
        print(n,max(r['use']for r in q),sum(r['use']>1 for r in q),q[0]['clear_mm'])
    sel=[]
    for r in src:
        opt=[x for x in vert if x['beam']==r['beam']and x['station_mm']==r['station_mm']and x['area_spacing_stud_screen']]
        if not opt:continue
        sel.append(min(opt,key=lambda x:(x['zone_mm'],x['provided_mm2'],x['d_mm'])))
    print('Local geometry projections',len(sel))
    if sel:
        save('JambScreen',sel)
        print('max net, min clear, min head',max(r['net_pct']for r in sel),min(r['clear_mm']for r in sel),min(r['gap_to_first_stud_head_mm']for r in sel))
        print('coincident deficit',sum(r['coincident_face_margin_mm']<0 for r in sel),min(r['coincident_face_margin_mm']for r in sel))
        for r in sel[:5]:print(r['floor'],r['zone_mm'],r['n_per_face']*2,r['d_mm'],r['net_pct'])

def angle():
    loc=defaultdict(list)
    for g,w,h,x,z,mask in pier_inputs():
        if w==6000: continue
        line,_,span=g['pier'].split('_')
        lo,hi=[int(s)*1000 for s in span[1:].split('-')]
        k=int(g['floor'])
        for sign,face in zip((-1,1),mask):
            zi,xi=face.nonzero()
            for edge in (lo,hi):
                if edge in (6000,18000):continue
                for level in (k-1,k):
                    if level<1:continue
                    gap=8 if edge in (8000,10000)else 14
                    beam=f"{line}_Z{(level*H-1500)/1000:g}_gap{gap}-{gap+2}"
                    loc[beam].append((sign*(1 if edge==lo else -1),abs(x[xi]+lo-edge),z[zi]+(k-1-level)*H+750))
    src={(r['layout'],r['beam']):r for r in read(here/'Headers.csv')if r['variant']=='R96'}
    result=[]
    for name in layouts:
        digest,={r['model_sha256'] for r in read(here/'Sources.csv')if r['layout']==name}
        folders=rd.design_folders(here.parent/'Cases'/name,digest)
        assert len(folders)==49
        a=rd.Actions(folders)
        demand=np.abs(a.wall_g)+np.abs(a.wall_e)
        for j,item in enumerate(a.walls):
            if item['kind']!='COUPLING_BEAM': continue
            beam=item['member'];r=src[name,beam]
            k=int(r['floor']);base=profile(k,'R96')
            V,N=rd.diagonal_forces(demand[:,j],2)
            for offset in (-.5,-.25,-.1,-.05,0,.05,.1,.15,.2,.25,.5):
                t=base['angle_deg']+offset
                d=wall.detail(k,(base['db_mm'],base['bars_per_diagonal']//2,t,base['pitch_mm'],(base['group_width_mm']-base['pitch_mm'])/2,base['link_pitch_mm']))
                need=rd.rc.diagonal_steel_mm2(V,N,fy=550,angle_deg=t)
                i,b=np.unravel_index(need.argmax(),need.shape)
                use=need[i,b]/d['As_mm2']
                if offset in (0,-.1):assert m.isclose(use,float(r['use' if offset==0 else 'use_minus_0p1_deg']))
                free=[];theta=m.radians(t)
                for sign,dx,z in loc[beam]:
                    axis=abs(z*m.cos(theta)-sign*(1000+dx)*m.sin(theta))
                    free.append(min(np.maximum(dx-d['seat_projection_mm'],axis-d['group_height_mm']/2)-16))
                cover=min(d['face_cover_mm'],d['roof_tip_cover_mm'] or 1e6)
                result.append(dict(layout=name,model_sha256=digest,beam=beam,floor=k,case=a.names[i],face=b,offset_deg=offset,
                            angle_deg=t,use=use,cover_mm=cover,staggered_margin_mm=d['seat_margin_mm'],head_gap_mm=min(free),
                            force_hold=bool(use>1),fit_hold=bool(cover<40 or d['seat_margin_mm']<0 or min(free)<25),status='HOLD'))
    assert len(result)==4400
    save('AngleOptions',result)
    for off in (-.25,-.1,-.05,0,.05,.1,.15,.2,.25):
        m0=[r for r in result if r['offset_deg']==off]
        q=[r for r in m0 if r['floor'] in (3,4,5)]
        print(off,'all over',sum(r['force_hold']for r in m0),'fit',sum(r['fit_hold']for r in m0),'L3-5',max(r['use']for r in q),min(r['cover_mm']for r in q),min(r['head_gap_mm']for r in q))
if __name__=='__main__':
    if not __debug__:raise ValueError('Run with assertions')
    jamb();angle()
