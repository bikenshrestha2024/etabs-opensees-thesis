"""Two confined strips per end, aligned with Fe550 inclined groups. [REF Plate/README.md]"""
from wall import here,read,save,register,detail,need,np,area,sqrt,radians,cos,sin,rd,json,defaultdict
from functools import lru_cache
from math import floor
p=77.
theta=radians(26.56505117707799)
c=cos(theta);s=sin(theta)
x_pitch=p/s
z_pitch=p/c
x_first=47.
y_core=227.
hoop=14.
cell=x_pitch+hoop
# Each cage is a separate rectangle with bars 30 mm in from the outside corners.
# The two hooks are tested as possible envelopes at the same closure corner.
def hook(t):
    x=3*t-2.5*t/sqrt(2);y=6*t-x;L=max(6*t,65)/sqrt(2)
    return np.array([[x,y],[y,x]])[:,None,:]+np.linspace(0,L,91)[None,:,None]

@lru_cache(None)
def mesh(level,m,roll=0):
    d=detail(level)
    if d['pitch_mm']!=p:raise ValueError('Re-evaluate tie alignment for changed diagonal mark')
    n=d['bars_per_diagonal']//2
    diagonal=(np.arange(n)-(n-1)/2)*p
    window=(diagonal[1:]+diagonal[:-1])/2
    step=d['link_pitch_mm']
    # Straight sections are checked analytically. Check hook tails separately by sampling.
    clear=[];hook_rows=[];return_rows=[];phases=[]
    vertical_y=np.array([30,y_core-30])
    diagonal_y=y_core/2+np.array([-p/2,p/2])
    sample=hook(hoop)
    lift=(sample[:,:,0]-7)*sin(radians(roll))
    lift[0]=0
    sample[1,:,0]=7+(sample[1,:,0]-7)*cos(radians(roll))
    for sign in (-1,1):
        # Along-bar origin at x=0, y=group centre, z=mid-depth + sign*500.
        axial=x_first/c+sign*.5*window
        phase=(axial+step/2-sign*3.875*(np.arange(n-1)-(n-2)/2))%step
        phases.append(' '.join(f'{x:.6f}'for x in phase))
        for bay in range(m):
            left=x_first+bay*x_pitch;dz=(-1)**bay*8.
            # All link planes that meet this inclined stack in either leg.
            z=sign*.5*left+window[0]/c+dz+np.arange(-2,n+2)*z_pitch
            for x in [left,left+x_pitch]:
                v=z*c-sign*x*s
                u=x*c+sign*s*z
                ii=np.argmin(abs(v[:,None]-window),axis=1)
                for i,j in enumerate(ii):
                    if abs(v[i]-window[j])<=10:
                        long_gap=np.min(abs(v[i]-diagonal))-(36+hoop)/2
                        link_gap=abs((u[i]-phase[j]+step/2)%step-step/2)-(12+hoop)/2
                        clear.append((long_gap,link_gap))
            for z0 in z:
                # A closed single cell has four possible closure corners. Each end has a 135-degree tail.
                # Distances to diagonal bar axes use v,y. Best of four orientations at each plane.
                best=-1e5;best_return=-1e5
                for reverse in (False,True):
                    xt=left-hoop/2+(cell-sample[:,:,0] if reverse else sample[:,:,0])
                    for turn in (False,True):
                        yt=y_core-sample[:,:,1] if turn else sample[:,:,1]
                        zt=z0+lift*sign*(-1 if reverse else 1)
                        v=zt*c-sign*xt*s
                        u=xt*c+sign*zt*s
                        dv=np.min(abs(v[:,:,None]-diagonal),axis=2)
                        dy=np.min(abs(yt[:,:,None]-diagonal_y),axis=2)
                        g=np.min(np.hypot(dv,dy))-(hoop+36)/2
                        dx=np.min(abs(xt[:,:,None]-np.array([left-hoop/2+30,left-hoop/2+cell-30])),axis=2)
                        dy2=np.min(abs(yt[:,:,None]-vertical_y),axis=2)
                        side=np.min(np.hypot(dx,dy2))-(hoop+20)/2
                        # Euclidean distance to the series of rounded rectangular rings.
                        ax=abs((u[:,:,None]-phase+step/2)%step-step/2)
                        qv=abs(v[:,:,None]-window)-35.5
                        qy=abs(yt[:,:,None]-y_core/2)-35.5
                        signed=np.hypot(np.maximum(0,qv),np.maximum(0,qy))+np.minimum(0,np.maximum(qv,qy))-30
                        ring=np.min(np.hypot(ax,signed))-(hoop+12)/2
                        best=max(best,min(g,side,ring))
                        best_return=max(best_return,side)
                hook_rows.append(best)
                return_rows.append(best_return)
    # Global A_g is taken on the extended end. No credit for diagonal or P36 core.
    length=x_pitch*m+hoop
    ash=rd.rc.link_area(z_pitch,y_core,(length+80)*600,2*length*y_core,45,550)
    return dict(bays_per_leaf=m,db_mm=20,bars_at_each_end=m*8,end_area_mm2=m*8*area(20),hoop_mm=hoop,
         vertical_pitch_mm=z_pitch,stagger_mm=16,closed_width_mm=cell,closed_depth_mm=y_core,
         boundary_extent_mm=length+80,transverse_stations_mm=' '.join(f'{x_first+j*x_pitch:.4f}' for j in range(m+1)),
         diagonal_link_phase_plus_mm=phases[1],diagonal_link_phase_minus_mm=phases[0],
         Ash_mm2=ash,Ash_use=ash/area(hoop),spacing_use=z_pitch/min(100,8*20,600/4),
         min_leg_bar_mm=min(x for x,_ in clear),min_leg_hoop_mm=min(y for _,y in clear),
         min_parallel_bar_to_cage_mm=(y_core-d['group_width_mm'])/2-40,
         min_jamb_pair_gap_mm=2*(30-hoop/2)-20,
         free_to_plate_mm=282-40-y_core,tail_to_jamb_bar_mm=min(return_rows),
         best_corner_tail_mm=min(hook_rows),tail_collisions=sum(v<0 for v in hook_rows),checked_planes=len(hook_rows),
         crossings=len(clear),status='HOLD')

def seats():
    reg=register()
    data=read(here.parent/'Build/PierSizing.csv')
    need(len(data)==1575 and all(reg[r['layout']]==r['model_sha256'] and float(r['rebar_MPa'])==550 for r in data),'PierSizing or grade')
    by=defaultdict(list)
    for r in data:by[r['pier']].append(r)
    out=[]
    for r in read(here/'CommonBoundaries.csv'):
        if int(r['seats'])==0:continue
        group=by[r['pier']]
        need(len({u['layout']for u in group})==len(group)==7,'pier sizing coverage')
        if r['net_trigger']!='True':continue
        key=r['pier']
        floor=int(r['floor'])
        width=int(float(group[0]['length_mm']))
        def req(row):
            n,d=json.loads(row['end_bars'] or '[0,0]')
            return n*area(d)
        worst=max(group,key=req)
        need(req(worst)>0,'source bars')
        proposal=mesh(floor,3 if width==2000 else 5)
        for seat in ([10000,14000] if width==4000 else ([8000] if key.endswith('X6-8') else [16000])):
            supplied=proposal['end_area_mm2']
            percent=supplied/(.2*width*600)*100
            # Transparent axial screen for the original 0.2lw, use only bars inside that length.
            x=[x_first+x_pitch*i+a for i in range(proposal['bays_per_leaf'])for a in (23,x_pitch-23)]
            retained=4*sum(j+10<=.2*width for j in x)*area(20)
            out.append(dict(pier=key,floor=floor,station_mm=seat,source=worst['layout'],model_sha256=worst['model_sha256'],
                   gross_trigger=r['gross_trigger'],nominal_width_mm=.2*width,required_from_schedule_mm2=req(worst),
                   full_area_use=req(worst)/supplied,inside_width_mm2=retained,inside_width_use=req(worst)/retained,
                   percent_nominal=percent,percent_extended=supplied/(proposal['boundary_extent_mm']*600)*100,**proposal))
    save('Jambs',out)
    print(len(out),'seats',max(r['Ash_use']for r in out),'link steel',max(r['inside_width_use']for r in out),
          'nominal-zone steel',sum(r['inside_width_use']>1 for r in out),'over',sum(r['tail_collisions']for r in out),'tail flags')
if __name__=='__main__':seats()
