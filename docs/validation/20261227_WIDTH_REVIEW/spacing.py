"""Recheck stored U800 beam links for the larger support reaction at each end.
Only reduce longitudinal tie spacing. Keep link diameter, legs, cover, bar
centroids, capacity shear and 1.05 allowance. Do not infer anchorage compliance.
Run with the repository as working directory. All inputs are published.
"""
import sys,csv,math
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path.cwd()))
from direct_frame import links
from system import local,write,near
from directions import rc,rd
def run():
    rd.FY=550.
    assert rc.STIRRUP_FY_LIMIT==415 and rc.table_20(45)==4 and rc.OVERSTRENGTH==1.4
    rows=local('Offset/U800/Beams')
    original=local('Offset_FamiliesFlags')
    warnings={(r['beam'],r['zone']) for r in original if float(r['max_pull_links'])>1.00000001}
    assert len(rows)==1786 and len(warnings)==20
    cases={}
    for r in original:
        key=r['beam'],r['zone']
        cases[key]=max(cases.get(key,0.),float(r['max_pull_links']))
    result=[]
    for r in rows:
        key=r['beam'],r['zone']
        hinge=r['zone']!='MIDDLE' or float(r['max_pull_kN'])>0.
        action=1.05*max(float(r[k]) for k in ('analysis_kN','capacity_kN','max_pull_kN'))
        t=float(r['T_kNm'])
        d=min(float(r[k+'_d_mm'])for k in ('top','bottom'))
        tau=(action+1.6*t/.8)*1000/(800*d)
        near(tau,r['max_pull_tau_MPa'])
        old=float(r['pitch_mm'])
        def use(x):return links(dict(r,pitch_mm=x),action,t,hinge)
        prior=use(old)
        assert prior+1e-7>=cases.get(key,0.)
        spacing=next((p for p in [old,100,90,80,75,70,65,60,55,50] if p<=old and use(p)<=1+1e-9),old)
        if prior<=1+1e-9 and tau<=4:continue
        # 25 mm is a preliminary working clearance only. Check placement and concrete consolidation separately.
        assert spacing-float(r['tie_mm'])>=25
        result.append(dict(beam=r['beam'],zone=r['zone'],storey=r['storey'],legs=r['links'],
            tie_mm=r['tie_mm'],current_pitch_mm=old,proposed_pitch_mm=spacing,current_link_use=prior,
            proposed_link_use=use(spacing),same_layout_flag=int(key in warnings),action_kN=action,
            torque_kNm=t,effective_mm=d,upper_MPa=tau,required_d_mm=tau*d/4,
            status='SECTION_HOLD' if tau>4 else 'LINK_HOLD' if use(spacing)>1+1e-9 else 'AREA_AND_PITCH_ONLY'))
    assert warnings<={(r['beam'],r['zone'])for r in result}
    assert sum(r['upper_MPa']>4 for r in result)==8
    write('Spacing',result)
    print('Rows, categories and maximum ratio after changing spacing',len(result),Counter(r['status']for r in result),max(r['proposed_link_use'] for r in result))
    print(Counter((r['storey'],r['legs'],r['tie_mm'],r['current_pitch_mm'],r['proposed_pitch_mm'])for r in result))
if __name__=='__main__':run()
