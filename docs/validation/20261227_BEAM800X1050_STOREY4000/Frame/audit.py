"""Read existing frame schedules and evaluate transparent fixed-force bounds.
No OpenSees call, no change to the selected cages and no replacement of the full checks.
"""
import argparse, csv, hashlib, json, math
from pathlib import Path

HERE=Path(__file__).resolve().parent
LAYOUTS=('M0','M1','M3','M5')
BRANCHES=('Direct','DirectPull','AnnexB','YieldCap')
PULLS=(
    ('nominal_30',1.,.30),
    ('expected_110_30',1.10,.30),
    ('expected_125_30',1.25,.30),
    ('nominal_0',1.,0.),
    ('expected_110_0',1.10,0.),
    ('receiver_30',1.375,.30/1.1),
    ('receiver_0',1.375,0.),
)

def read(folder,name):
    with (folder/(name+'.csv')).open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))

def write(path,rows):
    assert rows
    with path.open('w',encoding='utf8',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def close(a,b):
    assert math.isclose(float(a),float(b),abs_tol=1.e-7),(a,b)

def tension_side(tension,moment):
    """Minimum square width (mm) even with the most favourable possible lever arm."""
    assert tension>0 and moment>=0
    need=lambda size:.87*550*.04*size*size/1000.-tension
    lo,hi=0.,1300.
    while need(hi)*hi/2000.<moment:
        hi*=2.
    for _ in range(60):
        mid=.5*(lo+hi)
        if need(mid)*mid/2000.>=moment:hi=mid
        else:lo=mid
    close(need(hi)*hi/2000.,moment)
    return hi

def section_screen(row,upper):
    # Solve 0.004 d b^2 - V b - 1600 T = 0 for b in mm, d in mm, kN and kNm.
    v=1.05*max(float(row[m])for m in ('analysis_kN','capacity_kN','max_pull_kN' if upper else 'pull_kN'))
    d=min(float(row[k+'_d_mm']) for k in ('top','bottom'))
    torsion=float(row['T_kNm'])
    b=(v+math.sqrt(v*v+4*.004*d*1600*torsion))/(2*.004*d)
    required=(v+2*torsion)/3.2
    close(row['max_pull_tau_MPa' if upper else 'tau_MPa'],4*required/d)
    close((v+1600*torsion/b)*1000/(b*d),4.)
    return dict(beam=row['beam'],zone=row['zone'],floor=row['storey'],envelope='BOTH_MAX'if upper else 'SUPPORT',
                V_kN=v,T_kNm=torsion,d_mm=d,shear_use=required/d,d_required_at_800_mm=required,
                b_required_at_current_d_mm=b,h_required_at_current_bar_offset_mm=1050+required-d,
                over_4_MPa=required>d)

def tension_bound(c):
    # Uniform tension at the 4% upper bound has zero moment for symmetric steel.
    # A loss of tensile steel stress or added concrete compression can mobilise
    # no more than 0.65 m about either centroidal axis for this 1.3 m square.
    t=-float(c['N_kN'])
    if t<=0:return None
    cap=.87*550*.04*1300**2/1000.
    moment=.65*max(0,cap-t)
    my,mz=map(lambda k:abs(float(c[k])),('My_kNm','Mz_kNm'))
    return dict(column=c['column'],storey=c['storey'],case=c['case'],
                tension_kN=t,abs_My_kNm=my,abs_Mz_kNm=mz,
                steel_limit_mm2=67600,steel_stress_MPa=.87*550,
                pure_tension_bound_kN=cap,one_axis_bound_kNm=moment,
                over_one_axis_bound=t>cap or max(my,mz)>moment,
                over_project_linear_bound=t>cap or my+mz>moment,
                minimum_steel_one_axis_mm2=1000*(t+max(my,mz)/.65)/(.87*550),
                minimum_steel_linear_mm2=1000*(t+(my+mz)/.65)/(.87*550),
                lower_square_side_one_axis_mm=tension_side(t,max(my,mz)),
                lower_square_side_linear_mm=tension_side(t,my+mz),
                actual_cage_use=c['bending_use'],reason=c['reason'])

def sweep(q,by_zone):
    """Sensitivity of the current beam to a larger vertical unbalance.
    Compare reactions and the existing beam flexure mechanism. No elastic redistribution.
    """
    l,r,L=q['left'],q['right'],q['clear']
    close(l+r,L)
    pull=q['force']
    close(pull,.7*345*1e3*math.pi*(.4064-.020)*.020*.8)
    simple=(q['need']-pull*l*r/L)*24/L**2
    b=q['beam']
    start,middle,end=(by_zone[(b,k)]for k in ('START','MIDDLE','END'))
    mr=float(middle['sag_resistance_kNm'])+(float(start['hog_resistance_kNm'])*r+float(end['hog_resistance_kNm'])*l)/L
    for tag,ry,res in PULLS:
        unbalance=pull*ry*(1-res)/.70
        moment=unbalance*l*r/L+simple*L**2/24
        both=simple+unbalance*max(l,r)/L
        for row,arm in ((start,r),(middle,max(l,r)),(end,l)):
            local=simple+unbalance*arm/L
            d=min(float(row[k+'_d_mm']) for k in ('top','bottom'))
            v=max(float(row[k+'_kN'])for k in ('analysis','capacity'))
            t=float(row['T_kNm'])
            req=(1.05*max(v,local)+2*t)/3.2
            upper=(1.05*max(v,both)+2*t)/3.2
            if tag=='nominal_30':
                close(row['pull_kN'],local)
                close(row['max_pull_kN'],both)
                close(row['tau_MPa'],4*req/d)
                close(row['max_pull_tau_MPa'],4*upper/d)
            yield dict(variant=tag,tension_to_nominal=ry,residual_to_tension=res,beam=b,zone=row['zone'],
                       storey=row['storey'],apex=q['apex'],unbalance_kN=unbalance,local_plus_gravity_kN=local,
                       both_plus_gravity_kN=both,d_mm=d,local_required_d_mm=req,both_required_d_mm=upper,
                       local_MPa=4*req/d,both_MPa=4*upper/d,local_above_limit=req>d,
                       both_above_limit=upper>d,local_over_1005=req>1005,both_over_1005=upper>1005,
                       local_over_full_depth=req>1050,both_over_full_depth=upper>1050,
                       mechanism_demand_kNm=moment,mechanism_resistance_kNm=mr,mechanism_use=moment/mr)

def audit(folder,base):
    refs=read(folder,'Sources')
    assert refs==read(folder.parent/'Inputs','Sources')
    names=['M0'] if base else list(LAYOUTS)
    assert [r['layout'] for r in refs]==names
    pins={r['layout']:r['model_sha256']for r in read(folder.parent,'Geometry')}
    weights={r['layout']:r['model_sha256']for r in read(HERE.parent/'Build','Weights')}
    for r in refs:
        layout=r['layout']
        assert pins[layout]==r['model_sha256']==weights[layout]
        assert int(r['groups'])==41 and int(r['folders'])==49
        error=float(r['error_kN'])
        relative=error/min(float(r['quarter_x_kN']),float(r['quarter_y_kN']))
        assert 0<=error<=1.e-6 and 0<=relative<=1.e-10
        assert math.isclose(relative,float(r['relative_error_bound']),abs_tol=1.e-18)
        assert (error<1.e-7)==(r['old_absolute_check']=='True')
        with (folder.parent/'Inputs'/(layout+'_quarter.npz')).open('rb')as stream:
            assert hashlib.file_digest(stream,'sha256').hexdigest()==r['quarter_sha256']
    assert len(read(folder,'Actions'))==41*len(names)
    result,=read(folder,'Result')
    assert result['layouts'].split()==names and result['approved']=='False'
    beams,columns,joints,links,ties=[read(folder,k) for k in ('Beams','Columns','Joints','BeamLinks','ColumnConfinement')]
    demands=json.loads((folder/'Demand.json').read_bytes())
    zones={(r['beam'],r['zone']):r for r in beams}
    assert len(demands)==len({r['beam']for r in beams})==750
    assert len(zones)==len(links)==len(beams)==sum(len(q['zone'])for q in demands)
    assert len(columns)==len(ties)==450 and len(joints)==900
    assert all(int(r['width_mm'])==800 and int(r['depth_mm'])==1050 for r in beams)
    assert all(float(r['size_mm'])==1300 and float(r['steel_ratio'])<=.04 for r in columns)
    assert all(float(r['clear_mm'])==2950 and float(r['lo_each_end_mm'])==1300 for r in ties)
    assert len(read(folder,'WallEnds'))==500
    for r in beams:
        d=min(float(r[k+'_d_mm']) for k in ('top','bottom'))
        for k,s in (('pull_kN','tau_MPa'),('max_pull_kN','max_pull_tau_MPa')):
            v=max(float(r[m])for m in ('analysis_kN','capacity_kN',k))
            close(r[s],(1.05*v+2*float(r['T_kNm']))/.8/d)
    flagged=lambda r:bool(r['reason']) or float(r['use'])>1
    assert sum(map(flagged,beams))==int(result['Bflags'])
    assert sum(map(flagged,columns))==int(result['Cflags'])
    assert sum(r['joint_shear']=='FAIL' or r['strong_column']=='FAIL'for r in joints)==int(result['Jflags'])
    adj=sorted(set(float(r['brace_factor']) for r in columns if float(r['brace_factor'])>1))
    if folder.name in ('Direct','DirectPull'): assert not adj
    elif folder.name=='AnnexB': assert adj==[2.75]
    else: assert adj and max(adj)<=2.75
    limits=[]
    for upper in (False,True):
        ranked=sorted([section_screen(r,upper)for r in beams],key=lambda x:-x['shear_use'])
        limits.extend(r for i,r in enumerate(ranked)if i<25 or r['over_4_MPa'])
    write(folder/'ShearBounds.csv',limits)
    detail=[t for c in columns if (t:=tension_bound(c))]
    if detail:write(folder/'TensionBounds.csv',detail)
    unbalance=[v for q in demands if 'apex' in q for v in sweep(q,zones)]
    assert len(unbalance)==(0 if folder.name=='Direct'else 56*3*len(PULLS))
    if unbalance:
        for r in read(HERE.parent/'Ends','Bearing'):
            close(r['tension_limit_kN'],1.375*.345*math.pi*20*(406.4-20))
            close(r['compression_limit_kN'],1.25*.345*math.pi*20*(406.4-20))
        write(folder/'PullSensitivity.csv',unbalance)
        comparisons=[]
        for name,ry,res in PULLS:
            records=[v for v in unbalance if v['variant']==name]
            comparisons.append(dict(variant=name,tension_to_nominal=ry,residual_to_tension=res,unbalance_kN=records[0]['unbalance_kN'],
                local_peak_MPa=max(v['local_MPa']for v in records),both_peak_MPa=max(v['both_MPa']for v in records),
                local_over_4=sum(v['local_above_limit']for v in records),both_over_4=sum(v['both_above_limit']for v in records),
                local_over_1005=sum(v['local_over_1005']for v in records),both_over_1005=sum(v['both_over_1005']for v in records),
                local_over_full_depth=sum(v['local_over_full_depth']for v in records),both_over_full_depth=sum(v['both_over_full_depth']for v in records),
                mechanism_flags=len({v['beam'] for v in records if v['mechanism_use']>1.}),peak_mechanism_use=max(v['mechanism_use']for v in records)))
        write(folder/'PullBounds.csv',comparisons)
    return dict(study=folder.parent.name,branch=folder.name,
                adjacency=' '.join(str(x)for x in adj) or '1.0',
                beam_zones=len(beams),beam_flags=result['Bflags'],column_flags=result['Cflags'],
                joint_flags=result['Jflags'],peak_beam_use=result['maxB'],peak_column_use=result['maxC'],
                peak_MPa=result['peak_tau'],upper_flags=result['max_pull_flags'],peak_upper_MPa=result['max_pull_peak_MPa'],
                min_column_beam_ratio=result['min_ratio'],max_column_steel_ratio=result['max_steel_ratio'],
                over_one_axis_bound=sum(r['over_one_axis_bound']for r in detail),
                over_project_linear_bound=sum(r['over_project_linear_bound']for r in detail),
                column_screen_failures=sum(r['printed_minima']!='True' for r in ties),
                beam_link_spacing_failures=sum(r['spacing_ok']!='True'for r in links),
                projected_lane_shortfalls=result['below_25'],projected_crossing_shortfalls=result['cross_under25'],
                projected_wall_shortfalls=result['wall_under25'],terminal_faces_on_hold=result['wall_terminal_faces_on_hold'],
                status='HOLD')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run with assertions enabled')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--m0',action='store_true')
    args=parser.parse_args()
    output=HERE/('Base' if args.m0 else 'Common')
    results=[audit(output/v,args.m0)for v in (('Direct',)if args.m0 else BRANCHES)]
    write(output/'Audit.csv',results)
    for r in results:print(r)
