"""Trace the meaning of each governing ratio to the latest reinforcement source files."""
from pathlib import Path
from collections import Counter
import hashlib
import csv
import math
import json
import sys

sys.path.insert(0,str(Path.cwd()))
from components.model.common_sections import CURRENT_STUDY
from components.model.support_case_contract import select_support_case
from components.nbc105.reinforcement_design import brace_strengths
from components.shared.shell_actions import FLOOR_SHELL


def save(dest, records):
    with dest.open('w',encoding='utf8',newline='') as f:
        h=csv.DictWriter(f,fieldnames=list(records[0]),lineterminator='\n')
        h.writeheader()
        h.writerows(records)


def checked(path, sha):
    contents=path.read_bytes()
    if hashlib.sha256(contents).hexdigest()!=sha:
        raise ValueError('Refresh the trial manifest before checking '+path.name)
    return json.loads(contents)


def trace(root, out):
    if root.name!=CURRENT_STUDY or FLOOR_SHELL!='ShellDKGQ':
        raise ValueError('Study changed')
    ref=json.loads(Path('docs/validation/20261227_JOINTS_AND_PILOT/source.json').read_bytes())
    layouts=[]
    bars=[]
    use=[]
    for i in range(7):
        m='M'+str(i)
        base=root/m
        shas=ref['models'][m]
        payload=checked(base/'OpenSees_Complete_Model_Data_V118.json',shas[0])
        cfg=checked(base/'OpenSees_Complete_Model_Config_V118.json',shas[1])
        last=max((base/'09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN').glob('*/Reinforcement_Design.json'))
        if last.parent.name!=ref['schedule']:
            raise ValueError('Newer design found')
        report=checked(last,shas[2])
        bc=select_support_case(payload,{},'PHYSICAL_32')
        dg=payload['diaphragms']
        membership=Counter(int(k) for g in dg for k in g['slave_node_tags'])
        cells=[s for s in payload['shells'] if s['category']=='FLOOR']
        floor={int(n) for s in cells for n in s['nodes']}
        if (len(dg)!=25 or not all(membership[n]==1 for n in floor)
            or max(membership.values())!=1 or not all(math.isclose(
                payload['nodes'][str(n)][2],g['master_xyz'][2],abs_tol=1e-6)
                for g in dg for n in g['slave_node_tags'])
            or not all(abs(s['properties']['thickness']-.14)<1e-8 for s in cells)):
            raise ValueError('Check diaphragm or floor membership in '+m)
        for a,id_col in [('beams','beam'),('columns','column'),('coupling_beams','beam'),
                         ('walls','pier'),('braces','brace'),('slabs','slab')]:
            data=report[a]
            if not data:
                if a!='braces' or m not in ['M0','M2']:
                    raise ValueError('Missing '+a)
                continue
            r=max(data,key=lambda r:r['use'])
            use.append(dict(schedule=m,group=a,count=len(data),example=r[id_col],
                            z_m=r.get('z_m',''),peak=r['use'],basis='layout' if a=='braces' else 'common',
                            above_95=sum(t['use']>.95 for t in data),above_99=sum(t['use']>.99 for t in data),
                            uncapped_over=sum((t.get('full_rule_use') or 0)>1 for t in data) if a in ('beams','columns') else ''))
        for r in report['braces']:
            long=r['slenderness']*r['length_m']/r['effective_length_m']
            area=math.pi*386.4*20
            t,v=brace_strengths(area,r['slenderness'],345,r['buckling_alpha'])
            t2,v2=brace_strengths(area,long,345,r['buckling_alpha'])
            if not math.isclose(v,r['buckling_kN'],rel_tol=1e-6):
                raise ValueError('Buckling mismatch')
            bars.append(dict(layout=m,brace=r['brace'],compression_kN=r['compression_kN'],tension_kN=r['tension_kN'],
                             face_m=r['effective_length_m'],workpoints_m=r['length_m'],tension_R_kN=t,
                             face_R_kN=v,workpoint_R_kN=v2,face_compression_ratio=r['compression_kN']/v,
                             workpoint_compression_ratio=r['compression_kN']/v2,tension_ratio=r['tension_kN']/t))
        slab=max(report['slabs'],key=lambda s:s['use'])
        side,strip=max(slab['strips'].items(),key=lambda a:a[1]['needed_mm2_m']/a[1]['provided_mm2_m'])
        if not math.isclose(slab['use'],strip['needed_mm2_m']/strip['provided_mm2_m']):
            raise ValueError('Slab controller changed')
        layouts.append(dict(layout=m,source_restraints=bc['source_restraint_count'],physical=bc['selected_restraint_count'],
            diaphragms=len(dg),plane_nodes=len(membership),slab_nodes=len(floor),slab_elements=len(cells),
            slab_objects=len(set(s['object'] for s in cells)),EI_ULS=cfg['slab_bending_factor'],EI_SLS=cfg['slab_bending_factor_sls'],
            slab=slab['slab'],strip=side,As_required=strip['needed_mm2_m'],As_provided=strip['provided_mm2_m'],
            design_approved=report['approved'],steel_legs=len(report['braces'])))
    for file, rows in [('Controls',use),('Length',bars),('Identity',layouts)]:
        save(out/(file+'.csv'),rows)


if __name__=='__main__':
    trace(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
