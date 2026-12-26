"""Build reproducible candidate schedules and test the independently regenerated baseline. [REF README.md]"""
from pathlib import Path
import json,csv,collections,math,sys
d=Path(__file__).resolve().parent
def read(tag):
    return json.loads((d/('calc_'+tag+'.json')).read_bytes())
def save(name, rows):
    with (d/name).open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
def bars(x):
    n,db,l=x
    return f"{n}T{db:g} / {l}L"
def hoop(x):
    h=x['hoops']
    return f"{h['legs']}T{h['hoop_mm']:g}@{h['spacing_mm']:g}"
def gap(b):
    t=41
    # Count is the total for this face. The two-layer options divide equally.
    return min((b['width_mm']-2*t-n/l*db)/(n/l-1)-max(25,db) for n,db,l in (b['top'],b['bottom']))
def rows(name):
    return list(csv.DictReader((d/name).open(encoding='utf8')))
def evaluate():
    assert len(rows('Source.csv'))==7 and sum(int(r['folders']) for r in rows('Source.csv'))==343
    results=[]
    flags=[]
    s=read('saved')
    for label in ['Scenarios','Extended','Bounds','Uniform']:
        for x in rows(label+'.csv'):
            tag=x['scenario']
            a=read(tag)
            b,c,j=a['beams'],a['columns'],a['joints']
            assert len(b)==1786 and len({(r['beam'],r['zone']) for r in b})==1786 and len(c)==450 and len(j)==900
            assert len({r['beam'] for r in b})==750 and all(r['span_m']==6. for r in b)
            assert min(map(gap,b))>=-1.e-6
            assert sum(1 for r in b if 'apex_node' in r)==56
            for r in b:
                de=min(r['depth_mm']-41-dm/2-(ly-1)*(dm+max(25,dm))/2 for _,dm,ly in [r['top'],r['bottom']])
                v=max(r['V_analysis_kN'],r['V_capacity_kN'],r.get('V_brace_pull_kN',0))*float(x['shear_factor'])
                stress=(v+1600*r['T_kNm']/r['width_mm'])*1000/(r['width_mm']*de)
                assert abs(stress-r['hoops']['stress_MPa'])<1.e-7
            assert int(x['M_fail'])==sum(r['bending_use']>1 for r in b)
            assert int(x['V_fail'])==sum(r['hoops']['stress_MPa']>r['hoops']['stress_limit_MPa'] or r['hoops']['provided_mm2_per_m']<r['hoops']['needed_mm2_per_m'] for r in b)
            assert int(x['column_fail'])==sum(bool(r['reason']) or r['use']>1 for r in c)
            assert int(x['joint_fail'])==sum(r['joint_steel_needed_mm2']>r['joint_steel_provided_mm2'] for r in j)
            assert int(x['scwb_fail'])==sum(r['ratio']<=r['needed'] and not r['roof'] for r in j)
            for k in ('beams','columns'):
                for r in a[k]:
                    if not r['reason'] and r['use']<=1:continue
                    flags.append(dict(scenario=tag,member=k,id=r.get('column',r.get('beam')),zone=r.get('zone',''),level=round(r['z_m']/3.8) if k=='beams' else r['storey'],reason=r['reason'],ratio=r['use'],stress_MPa=r['hoops']['stress_MPa'],V_capacity_kN=r['V_capacity_kN'],V_brace_pull_kN=r.get('V_brace_pull_kN',''),case_of_flexural_demand=r['case']))
            results.append(dict(**x,wide_beams=len({r['beam'] for r in b if r['width_mm']>550}),max_width=max(r['width_mm'] for r in b),min_col=min(r['size_mm'] for r in c),max_col=max(r['size_mm'] for r in c),max_shear_stress=max(r['hoops']['stress_MPa'] for r in b),pull_peak=max(r.get('brace_pull_use',0)for r in b),pull30_peak=max(r.get('brace_pull_code_use',0)for r in b),top_bottom_diff=sum((r['top'],r['bottom'])!=(o['top'],o['bottom'])for r,o in zip(b,s['beams'])),hoop_diff=sum(hoop(r)!=hoop(o)for r,o in zip(b,s['beams'])),col_max_pct=max(r['steel_ratio'] for r in c)*100))
    save('Sensitivity.csv',results)
    save('Flags.csv',flags)
    return results
def schedule(tag):
    a=read(tag)
    s=read('saved')
    beams=[]
    for r,o in zip(a['beams'],s['beams'],strict=True):
        assert (r['beam'],r['zone'])==(o['beam'],o['zone'])
        beams.append(dict(beam=r['beam'],level=round(r['z_m']/3.8),zone=r['zone'],width_mm=r['width_mm'],depth_mm=r['depth_mm'],top=bars(r['top']),bottom=bars(r['bottom']),side_each_face=f"{r['side'][0]}T{r['side'][1]:g}",hoops=hoop(r),changed_bars=r['top']!=o['top'] or r['bottom']!=o['bottom'],changed_hoops=hoop(r)!=hoop(o),M_unscaled=max(r['use_hogging'],r['use_sagging']),M_adjusted=r['bending_use'],V_hoop_use=r['hoops']['use'],stress_MPa=r['hoops']['stress_MPa'],brace_pull_use=r.get('brace_pull_use',''),brace_pull_030=r.get('brace_pull_code_use',''),uncapped_use=r['full_rule_use'],min_gap_excess_mm=round(gap(r),3),hogging_kNm=r['M_hogging_kNm'],sagging_kNm=r['M_sagging_kNm'],Tmax_kNm=r['T_kNm'],Mr_hogging_kNm=r['Mr_hogging_kNm'],Mr_sagging_kNm=r['Mr_sagging_kNm'],V_analysis_kN=r['V_analysis_kN'],V_capacity_kN=r['V_capacity_kN'],V_brace_pull_kN=r.get('V_brace_pull_kN',''),case_max_abs_M=r['case']))
    save('Beams_'+tag+'.csv',beams)
    save('Columns_'+tag+'.csv',[dict(column=r['column'],level=r['storey'],size=r['size_mm'],bars=r['bars'],db=r['bar_mm'],bundle=r['bundle'],corner_bars=r['corner_bars'],hoops=hoop(r),middle_mm=r['hoops']['middle_spacing_mm'],ratio=r['use'],steel_pct=100*r['steel_ratio'],governing=r['case'])for r in a['columns']])
    save('Joints_'+tag+'.csv',a['joints'])
if __name__=='__main__':
    summary=evaluate()
    for tag in sys.argv[1:]:
        check=next(x for x in summary if x['scenario']==tag)
        assert all(int(check[k])==0 for k in ('beam_fail','column_fail','joint_fail','scwb_fail'))
        print(tag,check)
        schedule(tag)
