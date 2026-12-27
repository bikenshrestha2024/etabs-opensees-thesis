"""Reassess fixed 235303 pier actions. Use from the project root with the current study as argument."""
import sys, csv
from collections import defaultdict
from pathlib import Path
from math import pi
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(Path.cwd()))
sys.path.insert(0,str(Path('docs/validation/20261227_JOINTS_AND_PILOT/Cages').resolve()))
import diagonal_fit as d
from components.nbc105 import reinforcement_design as rd, combination_checks as checks
from components.linear_time_history.member_check import pier_history, deciding
from components.ui.opensees_studio_case import load_case
from components.model.common_sections import CURRENT_STUDY

def _out(name,rows):
    with (HERE/name).open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def _candidate(row,tag):
    z=row['end_zone_mm']
    count=int(z/400)
    d.need(row['end_bars']==[count*12,32.] and row['net_mm']==564 and z==.2*row['length_mm'],'base row')
    bars={'saved':[32]*6,'mix':[36,32,36,32,36],'large':[36]*5,'target':[32,36,32,36,32]}[tag]
    area=2*count*sum(d.area(q) for q in bars)
    frac=area/(600*z)
    steel=2*area+row['web_ratio']*600*(row['length_mm']-2*z)
    strength=(.4*45*(564*z-area)+.67*500*area)/1e3
    if tag=='saved':
        d.need(abs(strength-row['end_zone_strength_kN'])<1e-6 and abs(steel-row['vertical_steel_mm2'])<1e-6,'nonmatching area')
    return dict(row,end_ratio=frac,vertical_steel_mm2=steel,end_zone_strength_kN=strength)

def _main():
    study=Path(sys.argv[1]).resolve()
    d.need(study.name==CURRENT_STUDY,'noncurrent')
    design=d.gather(study)
    base=[r for r in design['walls'] if r['end_ratio']>.04]
    d.need(len(base)==45,'boundary count')
    layouts=[]
    data=[]
    headers=[]
    lookup={r['beam']:r for r in design['coupling_beams']}
    for i in range(7):
        name=f'M{i}'
        case=load_case(study/name)
        folders=rd.design_folders(case.root,case.model_sha256)
        actions=rd.Actions(folders)
        members=defaultdict(list)
        for index,t in enumerate(actions.walls):
            if t['kind']=='PIER':
                members[t['member']].append(index)
        hist=pier_history(case)
        d.need(hist is not None and len(hist.own)==8,'history')
        names=[hist.actions.names[ii[0]].split(' | ')[0] for ii in hist.own]
        for at,t in enumerate(actions.walls):
            if t['kind']!='COUPLING_BEAM':
                continue
            row=lookup[t['member']]
            k=round((row['z_m']+1.5)/3.8)
            angle=16.6 if k<=9 else 19.5 if k<25 else 7.75
            n=5 if k<=9 else 4
            v,N=rd.diagonal_forces(np.abs(actions.wall_g[:,at])+np.abs(actions.wall_e[:,at]),row['span_m'])
            need=rd.rc.diagonal_steel_mm2(v,N,fy=500,angle_deg=angle)
            saved=rd.rc.diagonal_steel_mm2(v,N,fy=500,angle_deg=row['diagonal_angle_deg'])
            ix=np.unravel_index(need.argmax(),need.shape)
            headers.append(dict(layout=name,beam=t['member'],storey=k,angle=angle,combo=actions.names[ix[0]],face=ix[1],
                                shear_or_2M_kN=v[ix],axial_kN=N[ix],area_mm2=4*n*d.area(32),
                                use=float(need.max())/(4*n*d.area(32)),saved_area_required=saved.max(),release='HOLD'))
        for tag in ('saved','mix','large','target'):
            each=[]
            for old in base:
                r=_candidate(old,tag)
                key=r['pier']
                uses=checks.pier_uses(r,actions,members[key])
                history=checks.pier_uses(r,hist.actions,hist.places[key])
                record=np.array([history[at].max() for at in hist.own])
                d.need(np.isfinite(uses).all() and np.isfinite(record).all(),'finite')
                ratio=100*r['end_ratio']
                each.append(dict(layout=name,trial=tag,pier=key,storey=round(old['z_m']/3.8)+1,area_end_mm2=ratio*.01*600*r['end_zone_mm'],
                    gross_pct=ratio,net_pct=ratio*600/564,practical=ratio<=4,study=ratio<=4.4,within_numeric_limits=.8<=ratio<=6,
                    compression_bound=r['end_zone_push_kN']/r['end_zone_strength_kN'],joint=r['joint_steel_needed_mm2']/r['vertical_steel_mm2'],
                    static=float(uses.max()),combination=actions.names[uses.argmax()],elastic_decision=float(deciding(record[None,:])[0]),
                    elastic_peak=float(record.max()),elastic_record=names[record.argmax()],all_events_above_one=int((record>1).sum()),release='HOLD'))
            data.extend(each)
            layouts.append(dict(layout=name,trial=tag,folders=len(folders),cases=len(actions.names),piers=len(each),events=len(names),
                gross_pct=each[0]['gross_pct'],net_pct=each[0]['net_pct'],
                **{v:max(r[v] for r in each) for v in ('compression_bound','joint','static','elastic_decision','elastic_peak')},
                static_over=sum(r['static']>1 for r in each),elastic_mean_over=sum(r['elastic_decision']>1 for r in each),
                elastic_any_over=sum(r['elastic_peak']>1 for r in each),release='HOLD'))
        print(name,len(folders),len(actions.names),len(hist.own),max(t['static'] for t in each),flush=True)
    for tag in ('saved','mix','large','target'):
        part=[r for r in layouts if r['trial']==tag]
        print(tag,*(round(max(r[k] for r in part),5) for k in ('gross_pct','net_pct','compression_bound','joint','static','elastic_decision','elastic_peak')),sum(r['elastic_any_over'] for r in part))
    d.need(len(headers)==700 and all(abs(max(x['saved_area_required'] for x in headers if x['beam']==k)-v['diagonal_needed_mm2'])<1e-5 for k,v in lookup.items()),'diagonal replay')
    print('Actual peak',max(t['use'] for t in headers))
    _out('Header_actions.csv',headers)
    _out('Cages.csv',data)
    _out('Summary.csv',layouts)

if __name__=='__main__':
    _main()
