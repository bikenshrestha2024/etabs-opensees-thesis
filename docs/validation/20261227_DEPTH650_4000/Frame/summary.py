"""Compact layout-by-layout maxima and zone status with provenance and bar-width checks."""
from audit import HERE,read,write
from collections import defaultdict
import argparse,json

def report(folder):
    families=read(folder,'LoadFamilies')
    schedules=read(folder,'Beams')
    columns=read(folder,'Columns')
    joints=read(folder,'Joints')
    by_width=defaultdict(list)
    from forces import width_map,depth_map
    widths,depths=width_map(),depth_map()
    info={r['beam']:r for r in read(folder,'SpanWidths')}
    assert len(info)==750 and len(columns)==450 and len(joints)==900
    for k,r in info.items():
        assert int(r['width_mm'])==widths[k] and int(r['depth_mm'])==depths[k]
        by_width[int(r['width_mm']),int(r['depth_mm'])].append(r)
    for r in schedules:
        assert int(r['width_mm'])==int(info[r['beam']]['width_mm'])
    per_width=[]
    for (w,D),rows in sorted(by_width.items()):
        subset=[r for r in schedules if int(r['width_mm'])==w and int(r['depth_mm'])==D]
        peak=max(rows,key=lambda r:float(r['stress_use']))
        stress=sorted(float(r['stress_use'])for r in rows)
        per_width.append(dict(branch=folder.relative_to(HERE).as_posix(),width_mm=w,depth_mm=D,
                spans=len(rows),zones=len(subset),apexes=sum(r['role']=='apex'for r in rows),
                adjacent_other=sum(r['role']=='other_brace_adjacent' for r in rows),
                zone_flags=sum(float(r['use'])>1 or bool(r['reason']) for r in subset),
                shear_flags=sum(float(r['tau_MPa'])>4 for r in subset),
                upper_shear_flags=sum(float(r['max_pull_tau_MPa'])>4 for r in subset),
                peak_shear_use=float(peak['stress_use']),peak_beam=peak['beam'],
                critical_floor=peak['storey'],critical_zone=peak['shear_zone'],cause=peak['shear_cause'],
                below_50=sum(u<.50 for u in stress),above_95=sum(u>.95 for u in stress),
                peak_flexure=max(float(r['flexure'])for r in subset)))
    result,=read(folder,'Result')
    assert sum(r['zone_flags']for r in per_width)==int(result['Bflags'])
    by_layout=[]
    for receipt in read(folder,'Sources'):
        name=receipt['layout']
        rows=[r for r in families if r['layout']==name]
        assert len(rows)==7 and sum(int(r['action_sets'])for r in rows)==41
        v=dict(branch=folder.relative_to(HERE).as_posix(),layout=name,model_sha256=receipt['model_sha256'],
               actions=41,spans=750,columns=450)
        for key in ('beam_flexure','beam_direct_MPa','column_PM','column_V_kN','beam_T_kNm','column_T_kNm'):
            peak=max(rows,key=lambda r:float(r[key]))
            for suffix in ('','_id','_storey','_zone','_action'):
                v[key+suffix]=peak[key+suffix]
        by_layout.append(v)
    return by_layout,per_width

if __name__=='__main__':
    assert __debug__
    p=argparse.ArgumentParser()
    p.add_argument('branches',nargs='+')
    args=p.parse_args()
    all_l,all_w=[],[]
    for name in args.branches:
        l,w=report(HERE/name)
        all_l.extend(l)
        all_w.extend(w)
    write(HERE/'FrameLayouts.csv',all_l)
    write(HERE/'FrameWidths.csv',all_w)
    print(len(all_l),'layout summaries and',len(all_w),'width groups')
