"""Read member checks without launching OpenSees. Keep the controlling IDs with each floor envelope."""
import argparse
from collections import Counter
from levels import H,LEVELS
from audit import HERE, read, write

def compile_storeys(root):
    bb, cc, jj = (read(root, key) for key in ('Beams','Columns','Joints'))
    links = (root / 'EnvelopeLinks.csv').is_file()
    both = {(q['beam'],q['zone']): q for q in read(root, 'EnvelopeLinks')} if links else {}
    if links:
        assert len(both)==len(bb)
    def peak(rows,key):
        return max(rows, key=lambda r:float(r[key]))
    def bars(row,side):
        return f"{row[side+'_outer']}+{row[side+'_inner']} Ø{row[side+'_diameter_mm']}"
    summaries=[]
    for level in range(1,26):
        beams=[r for r in bb if int(r['storey'])==level]
        columns=[r for r in cc if int(r['storey'])==level]
        joints=[r for r in jj if abs(float(r['z_m'])-LEVELS[level])<1.e-6]
        spans={b['beam'] for b in beams}
        assert (len(spans),len(columns),len(joints))==(30,18,36)
        b=peak(beams,'use')
        m=peak(beams,'flexure')
        s=peak(beams,'max_pull_tau_MPa')
        c=peak(columns,'use')
        cages=Counter(q['cage'] for q in columns)
        j=max(joints,key=lambda q:float(q['joint_shear_kN'])/float(q['joint_strength_kN']))
        ss=[q for q in joints if q['roof']=='False']
        assert len(ss)==36*(level!=25)
        entry=dict(branch=root.name,storey=level,floor_z_m=LEVELS[level],storey_mm=H(level),
            beams=len(spans),zones=len(beams),
            beam_id=b['beam'],zone=b['zone'],support_use=b['use'],outer_inner_top=bars(b,'top'),
            outer_inner_bottom=bars(b,'bottom'),beam_flexure=m['flexure'],flexure_beam=m['beam'],flexure_zone=m['zone'],
            upper_stress_MPa=s['max_pull_tau_MPa'],stress_beam=s['beam'],stress_zone=s['zone'],
            upper_links_required=both[s['beam'],s['zone']]['required_mm2_per_m'] if links else '',
            upper_links_provided=both[s['beam'],s['zone']]['provided_mm2_per_m'] if links else '',
            columns=len(columns),column_id=c['column'],column_use=c['use'],column_cage=c['cage'],
            max_column_rho=peak(columns,'steel_ratio')['steel_ratio'],
            cage_A=cages['A'],cage_B=cages['B'],cage_C=cages['C'],cage_D=cages['D'],
            joints=len(joints),joint_node=j['node'],joint_dir=j['direction'],
            joint_shear_over_concrete=float(j['joint_shear_kN'])/float(j['joint_strength_kN']),
            joints_requiring_steel=sum(float(v['joint_steel_needed_mm2'])>0 for v in joints),
            joint_max_extra_requirement_mm2=max(float(v['joint_steel_needed_mm2'])for v in joints),
            joint_max_extra_over_provided=max(float(v['joint_steel_needed_mm2'])/float(v['joint_steel_provided_mm2'])for v in joints),
            min_SCWB=min((float(q['ratio'])for q in ss),default='ROOF_EXCLUDED'),
            beam_flags=sum(bool(q['reason'])or float(q['use'])>1 for q in beams),
            column_flags=sum(bool(q['reason'])or float(q['use'])>1 for q in columns),
            joint_flags=sum(q['joint_shear']=='FAIL'or q['strong_column']=='FAIL'for q in joints))
        summaries.append(entry)
    result,=read(root,'Result')
    for k,q in zip(('Bflags','Cflags','Jflags'),('beam_flags','column_flags','joint_flags'),strict=True):
        assert sum(s[q] for s in summaries)==int(result[k])
    assert sum(s['zones']for s in summaries)==len(bb)
    write(root/'Storeys.csv',summaries)
    print(root, '25 storeys and 750 beams summarized')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('branches',nargs='+',choices=('Base/Direct','Common/Direct','Common/AnnexB','Detail/AnnexB','Corner25/DirectPull','Corner25/YieldCap'))
    for name in parser.parse_args().branches:
        compile_storeys(HERE/name)
