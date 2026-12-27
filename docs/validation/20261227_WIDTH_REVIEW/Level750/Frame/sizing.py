"""Beam-only sizing sensitivity. User-selected beam and column dimensions with frozen actions, no model writes."""
from design import *
import direct, design
import argparse,csv
from forces import receipt
from contextlib import ExitStack

def test(D,scale,local,selected=None,C=1300):
    data=json.loads((root/'Demand.json').read_bytes())
    if selected:
        data=[q for q in data if q['beam'] in selected]
    for q in data:
        resize_span(q,C)
        for z in q['zone'].values():
            incr=rc.torsion_moment(z['T'],750,D)-rc.torsion_moment(z['T'],750,1000)
            for k in ('A','B'):z[k]=scale*(z[k]+incr)
            for k in ('V','T'):z[k]*=scale
    @lru_cache(None)
    def dep(f):return depth(f)+D-1000.
    @lru_cache(None)
    def resistance(t,b):return float(rc.moment_capacity(rc.beam_curve(750,D,t,b,41,45,550),0))
    with ExitStack()as stack:
        for module in (direct,design):
            stack.enter_context(patch.object(module,'strength',resistance))
            stack.enter_context(patch.object(module,'depth',dep))
        menu.cache_clear()
        picks=direct.route(data,local=local,verbose=False,allow_exceedance=False)
        menu.cache_clear()
    rows=[]
    failed=[]
    for q in data:
        k=q['beam']
        layout=picks[k]
        if layout is None:
            failed.append(k)
            continue
        a,b=layout['START'],layout['END']
        sway=1.4*max(a[2]+b[3],a[3]+b[2])/q['L']
        for name,z in q['zone'].items():
            h,s,mh,ms,c,u,cost=layout[name]
            assert max(z['A']/mh,z['B']/ms)<=1
            assert all(rc.beam_minimum_ratio(45,550)*750*dep(f)<=f.area<=.025*750*dep(f)for f in(h,s))
            v=1.05*max(z['pull'],sway+z['gravity'],z['V'])
            stress=(v+(1600/750)*z['T'])*1.e3/(750*min(dep(h),dep(s)))
            args=dict(width=750,depth=D,edge=41+h.shift,fck=45,fy=550,hinge=name!='MIDDLE'or'apex'in q,
                      smallest_bar=min(h.diameter,s.diameter),tie_centre=31+max(h.shift,0))
            with patch.object(rc,'effective_depth',lambda D,f,e:dep(f)):
                links=rc.select_beam_hoops(v,z['T'],tension=h,opposite=s,**args)
                if h.shift<0:
                    lim=[rc._beam_hoop_limits(v,z['T'],tension=f,**args) for f in (h,s)]
                    rate=6*rc.bar_area(12)/75.
                    assert max(t[2] for t in lim)<=rate and max(t[3]for t in lim)<=rate/3 and min(t[4]for t in lim)>=75
            assert abs(stress-links['stress_MPa'])<1.e-7 and not links['reason']
            rows.append(dict(beam=k,zone=name,top=f'{h.outer}+{h.count-h.outer}x{h.diameter:g}',bottom=f'{s.outer}+{s.count-s.outer}x{s.diameter:g}',
                        shift=h.shift,flexure=u,stress_MPa=stress,sway_kN=sway))
    out=dict(study='Level750',width_mm=750,column_mm=C,branch='SUPPORT' if local else 'BOTH_MAX',depth_mm=D,action_factor=scale,
             spans=len(data),zones_routed=len(rows),missing_spans=len(failed),missing=' '.join(failed),
             peak_flexure=max((r['flexure']for r in rows),default=''),peak_stress_MPa=max((r['stress_MPa']for r in rows),default=''))
    print(out,flush=True)
    return out,rows


def resize_span(q,C):
    assert C in (1300,1350)
    delta=(C-1300)/2000.
    left,right=(0. if direct.wall(*coord) else delta for coord in q['xy'])
    if 'apex' in q:
        old=q['clear']
        P=q['force']
        base=(q['need']-P*q['left']*q['right']/old)*24/old**2
        assert base>=0
        q['left']-=left
        q['right']-=right
        clear=q['left']+q['right']
        assert abs(old-left-right-clear)<1.e-7
        q['need']=P*q['left']*q['right']/clear+base*clear**2/24
        for z in q['zone'].values():
            z['pull']=P*max(q['left'],q['right'])/clear+base
    q['clear']-=left+right
    q['L']-=left+right
    expected=(4.7,5.05) if C==1300 else (4.65,5.025)
    assert min(abs(q['L']-v)for v in expected)<1.e-7

def check_files():
    study=root.parent/'U750'
    with (root/'Sources.csv').open(encoding='utf8')as log:
        rows=list(csv.DictReader(log))
    assert len(rows)==7 and sum(int(r['folders'])for r in rows)==343
    for r in rows:
        path=study/r['layout']/'OpenSees_Complete_Model_Data_V118.json'
        assert r['config_sha256']==receipt(study,r['layout'],json.loads(path.read_bytes()),r['model_sha256'])

def run():
    parser=argparse.ArgumentParser(description='Frozen-action beam sensitivity only')
    parser.add_argument('--column-mm',type=int,choices=(1300,1350),default=1300)
    parser.add_argument('--depths',type=int,nargs='+',default=[1025,1050,1075,1100,1125,1150,1175,1200,1225,1250])
    parser.add_argument('--support',action='store_true',help='Use support-specific pull. Default applies larger pull to both ends.')
    args=parser.parse_args()
    if not __debug__:raise RuntimeError('Enable assertions')
    assert all(1000<=v<=1400 for v in args.depths)
    check_files()
    branch='SUPPORT' if args.support else 'BOTH_MAX'
    tag=branch+'_C'+str(args.column_mm)
    summary=[]
    for D in sorted(set(args.depths)):
        r,rows=test(D,1.,args.support,C=args.column_mm)
        summary.append(r)
        save(root/('Depth_'+tag+'.csv'),summary)
        if not r['missing_spans']:
            assert len(rows)==1786
            save(root/('Size_'+tag+'_'+str(D)+'.csv'),rows)
            break
if __name__=='__main__':run()
