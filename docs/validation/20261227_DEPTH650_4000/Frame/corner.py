from levels import floor_number
"""Separate wall-junction congestion test. Solve the full support-specific and upper-reaction checks."""
from run import *
from unittest.mock import patch
import audit
import shutil

def target(q,i):
    x,y=q['xy'][i]
    return x in (6,18) and y in (6,12) and floor_number(q['z'])in (13,25)

def outer(q):
    return q['axis']==(0 if floor_number(q['z'])==13 else 1)

def route(data,original=direct.route):
    props,options=direct.properties,direct.options
    def special(q,i):
        if target(q,i):
            return (0,10014) if outer(q) else (50,10009)
        return props(q,i)
    def menu(z,shift,tracks,dual,small,pitch=130,relax=False):
        if tracks<10000:return options(z,shift,tracks,dual,small,pitch,relax)
        out=tracks==10014
        candidates=options(z,shift,tracks-10000,dual if out else False,True if out else small,130,False)
        return [row for row in candidates if all((f.diameter==25 if out else f.diameter<=40)for f in row[:2])]
    with patch.object(direct,'properties',special),patch.object(direct,'options',menu):
        # The max reaction controls selection. Restore local shear for the independent checks.
        picks=original(data,local=False,allow_exceedance=False)
    if not all(picks.values()):
        print("Narrow Ø25 only corner layout not feasible. Use mixed corner bars and audit actual gaps.",flush=True)
        picks=original(data,local=False,allow_exceedance=True)
    for q in data:direct.adjusted(q,True)
    return picks

def detail(branch):
    data=json.loads((branch/'Demand.json').read_bytes())
    zones={(r['beam'],r['zone']):r for r in audit.read(branch,'Beams')}
    rows=[]
    for q in data:
        for i,z in enumerate(('START','END')):
            if not target(q,i):continue
            r=zones[q['beam'],z]
            assert all(float(r[face+'_diameter_mm'])<=40 for face in ('top','bottom'))
            rows.append(dict(node=q['nodes'][i],beam=q['beam'],end=z,floor=r['storey'],axis='XY'[q['axis']],
                priority='outer' if float(r['inward_mm'])<=0 else 'inward',shift_mm=r['inward_mm'],top_dia=r['top_diameter_mm'],
                top_outer=r['top_outer'],top_inner=r['top_inner'],bottom_dia=r['bottom_diameter_mm'],
                bottom_outer=r['bottom_outer'],bottom_inner=r['bottom_inner'],
                current_max_MPa=r['max_pull_tau_MPa'],current_local_MPa=r['tau_MPa'],
                links=r['links'],tie_mm=r['tie_mm'],pitch_mm=r['pitch_mm']))
    assert len(rows)==16
    f.save(branch/'CornerDetails.csv',rows)
