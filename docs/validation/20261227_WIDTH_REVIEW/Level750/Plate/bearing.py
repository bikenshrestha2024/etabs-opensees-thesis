"""A projected stud contact length sensitivity, supplementary screening. [REF Plate/README.md]"""
from wall import here,read,save,register,area,need,sqrt,defaultdict
from path import P,Q,T
from slip import solve

def run():
    masks={r['pier']:r for r in read(here/'Masks.csv')}
    exchange=read(here/'Exchange.csv')
    by=defaultdict(list)
    for r in exchange:by[r['pier']].append(r)
    data=[];control=[]
    need(len(by)==len(masks)==225,'pier coverage')
    for key,g in masks.items():
        w=int(g['width_mm']);h=int(g['height_mm'])
        lg=tuple(map(int,g['rows_mm'].split()))
        nn=tuple(map(int,g['shanks_per_row'].split()))
        n=sum(nn)
        # Unit bearing stress of 0.45 M45 is an explicit sensitivity, not certified capacity.
        rows=by[key]
        for r in rows:
            shank=float(r['peak_shank_kN'])
            req=shank*1e3/(.45*45*19)
            data.append(dict(layout=r['layout'],model_sha256=r['model_sha256'],pier=key,case=r['case'],V_kN=r['V_kN'],
                shank_kN=shank,required_contact_mm=req,effective_75pct_use=req/112.5,
                effective_50pct_use=req/75,exposed_cover_mm=122,head_net_mm2=area(32)-area(19),
                steel_tension_left_kN=r['remaining_steel_tension_kN'],status='REVIEW_CONCRETE'))
        peak=max(float(r['V_kN'])for r in rows)
        for mode,line in [('cut',peak/w),('RC_convention',.62*sqrt(45)*.8*.564),
                          ('RC_x1.5',.62*sqrt(45)*.8*.564*1.5),('steel_expected',P)]:
            for fraction in (.5,.75,1.0):
                contact=150*fraction
                cap=min(Q,.45*45*19*contact/1e3)
                ratio=w*line/(cap*n)
                ok=ratio<1
                cases=[solve(w,h,lg,nn,e,K,'exchange',0,cap,line)for e in (.5,.7)for K in (25,100,400)]if ok else []
                control.append(dict(pier=key,mode=mode,transfer_kN=w*line,contact_mm=contact,
                    shanks=n,shank_limit_kN=cap,collective_use=ratio,
                    peak_elastic=max((q['elastic_peak']for q in cases),default=''),
                    max_slip_mm=max((q['required_slip_mm']for q in cases),default=''),
                    max_beyond_cap_mm=max((q['post_cap_mm']for q in cases),default=''),
                    peak_clipped_force_kN=max((q['peak_shank_kN']for q in cases),default=''),
                    saturated_shanks=max((q['saturated']for q in cases),default=''),
                    residual_kN=max((q['residual_kN']for q in cases),default=''),
                    status='CONDITIONAL'if ok else 'NO_COLLECTIVE_EQUILIBRIUM'))
    save('Contact',data);save('Concrete',control)
    print('Peak contact at cut',max(r['required_contact_mm']for r in data))
    for fraction in (75,112.5,150):
        for mode in ('cut','RC_convention','RC_x1.5','steel_expected'):
            rows=[q for q in control if q['mode']==mode and q['contact_mm']==fraction]
            print(mode,fraction,max(q['collective_use']for q in rows),sum(q['collective_use']>=1 for q in rows),
                max((q['max_slip_mm']for q in rows if q['max_slip_mm']!=''),default=''))
if __name__=='__main__':run()
