"""Identify failed zones whose retained shear criterion cannot be repaired with bars alone."""
import math
from audit import read,write,close

def summary(folder):
    beams=read(folder,'Beams')
    index={(r['beam'],r['zone']):r for r in beams}
    by_zone={(r['beam'],r['zone']):r for r in read(folder,'CriticalDepth')if r['branch']=='SUPPORT'}
    assert set(index)==set(by_zone)
    warnings=[]
    for key,r in index.items():
        if float(r['use'])<=1 and not r['reason']:continue
        item=by_zone[key]
        minimum=float(item['minimum_sway_kN'])
        lower=float(item['minimum_required_d_mm'])
        b=float(r['width_mm'])
        D=float(r['depth_mm'])
        actual=min(float(r[t+'_d_mm']) for t in ('top','bottom'))
        start,end=[index[r['beam'],z]for z in ('START','END')]
        balance=[(float(start[a+'_demand_kNm'])+float(end[c+'_demand_kNm']),start[a+'_case'],end[c+'_case'])
                 for a,c in [('hog','sag'),('sag','hog')]]
        bound=max(balance)
        close(minimum,1.4*bound[0]/float(r['sway_m']))
        demand={'analysis':float(r['analysis_kN']),'capacity_floor':minimum+float(r['gravity_kN']),
                'nominal_imbalance':float(r['pull_kN'])}
        V=1.05*max(demand.values())
        T=float(r['T_kNm'])
        close(lower,(V+1600*T/b)*1000/(4*b))
        def least_width(d):
            return (V+math.sqrt(V**2+4*.004*d*1600*T))/(2*.004*d)
        # D-45 is an optimistic bound. The project starts at 20 mm diameter
        # and at least 37 mm to the outside of a longitudinal bar.
        assert actual<=D-45+1.e-9
        warnings.append(dict(beam=r['beam'],zone=r['zone'],storey=r['storey'],width_mm=b,depth_mm=D,
            provided_effective_mm=actual,stress_MPa=float(r['tau_MPa']),
            minimum_effective_mm=lower,optimistic_MPa=4*lower/D,
            exceeds_full_depth=lower>D,exceeds_project_max_d=lower>D-45,
            min_width_at_gross_depth_mm=least_width(D),min_width_at_current_d_mm=least_width(actual),
            governing_lower_bound=max(demand,key=demand.get),start_combination=bound[1],end_combination=bound[2],
            capacity_shear_lower_bound_kN=demand['capacity_floor'],V_including_factor_kN=V,
            T_kNm=T,assumption='UNCHANGED_ACTIONS_AND_SHEAR_RULE'))
    if warnings:write(folder/'BarLimits.csv',warnings)
    tens=[r for r in read(folder,'Columns')if float(r['N_kN'])<0 and float(r['bending_use'])>1]
    all_columns=[]
    for r in tens:
        force=-float(r['N_kN'])
        moments=[abs(float(r[k])) for k in ('My_kNm','Mz_kNm')]
        cap=0.87*550*.04*1300**2/1000.
        ideal=.65*max(cap-force,0.)
        all_columns.append(dict(column=r['column'],storey=r['storey'],case=r['case'],tension_kN=force,
            major_demand_kNm=max(moments),pure_tension_kN=cap,ideal_major_upper_bound_kNm=ideal,
            exceeds_even_ideal_limit=force>cap or max(moments)>ideal,ratio=float(r['bending_use']),
            rule='4_PERCENT_SYMMETRIC_STEEL',anchorage='HOLD'))
    if all_columns:write(folder/'TensileLimits.csv',all_columns)
    return dict(branch=folder.parent.name+'/'+folder.name,beam_flags=len(warnings),
        flagged_spans=len({r['beam']for r in warnings}),above_gross_depth=sum(r['exceeds_full_depth']for r in warnings),
        spans_above_gross_depth=len({r['beam']for r in warnings if r['exceeds_full_depth']}),
        above_effective_limit=sum(r['exceeds_project_max_d']for r in warnings),
        worst_minimum_d_mm=max([r['minimum_effective_mm']for r in warnings],default=''),
        tension_columns=len(tens),over_ideal_4pct=sum(r['exceeds_even_ideal_limit']for r in all_columns))
