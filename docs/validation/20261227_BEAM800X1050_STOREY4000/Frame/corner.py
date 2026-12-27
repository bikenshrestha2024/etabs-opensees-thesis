"""Separate wall-junction congestion test. Solve the full support-specific and upper-reaction checks."""
from run import *
from unittest.mock import patch
import audit
import shutil

def target(q,i):
    x,y=q['xy'][i]
    return x in (6,18) and y in (6,12) and round(q['z']/4.)in (13,25)

def outer(q):
    return q['axis']==(0 if round(q['z']/4.)==13 else 1)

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
    for q in data:direct.adjusted(q,True)
    return picks

def check(name):
    data=json.loads((HERE/'Common'/name/'Demand.json').read_bytes())
    for q in data:
        direct.adjusted(q,False)
        for i,zone in enumerate(('START','END')):
            if not target(q,i):continue
            isouter=outer(q)
            rows=direct.options(q['zone'][zone],0 if isouter else 50,14 if isouter else 9,isouter,True,130,False)
            rows=[r for r in rows if not isouter or all(f.diameter==25 for f in r[:2])]
            print(q['beam'],zone,'OUT'if isouter else 'IN',len(rows),[(v.count,v.diameter,v.outer)for v in rows[0][:2]]if rows else None)

def main():
    configure()
    dest=HERE/'Corner25'
    dest.mkdir(exist_ok=True)
    rec=f.inputs(STUDY,f.LAYOUTS)
    f.save(dest/'Geometry.csv',rec)
    parts=f.gather(STUDY,f.LAYOUTS,dest/'Inputs')
    sources=audit.read(dest/'Inputs','Sources')
    assert sources==audit.read(HERE/'Common/Inputs','Sources')
    out=[]
    for name in ('DirectPull','YieldCap'):
        print('Testing',name,flush=True)
        branch=dest/name
        with patch.object(direct,'route',route):
            design(parts,branch,sources)
        data=json.loads((branch/'Demand.json').read_bytes())
        zones={(r['beam'],r['zone']):r for r in audit.read(branch,'Beams')}
        old={(r['beam'],r['zone']):r for r in audit.read(HERE/'Common'/name,'Beams')}
        detail=[]
        for q in data:
            for i,z in enumerate(('START','END')):
                if not target(q,i):continue
                r=zones[q['beam'],z]
                previous=old[q['beam'],z]
                assert float(r['inward_mm'])==(0 if outer(q)else 50)
                for face in ('top','bottom'):
                    assert float(r[face+'_diameter_mm'])<= (25 if outer(q)else 40)
                detail.append(dict(node=q['nodes'][i],beam=q['beam'],end=z,floor=r['storey'],axis='XY'[q['axis']],
                    priority='outer' if outer(q)else 'inward',shift_mm=r['inward_mm'],top_dia=r['top_diameter_mm'],
                    top_outer=r['top_outer'],top_inner=r['top_inner'],bottom_dia=r['bottom_diameter_mm'],
                    bottom_outer=r['bottom_outer'],bottom_inner=r['bottom_inner'],
                    previous_max_MPa=previous['max_pull_tau_MPa'],current_max_MPa=r['max_pull_tau_MPa'],
                    current_local_MPa=r['tau_MPa'],links=r['links'],tie_mm=r['tie_mm'],pitch_mm=r['pitch_mm']))
        assert len(detail)==16
        f.save(branch/'CornerDetails.csv',detail)
        out.append(audit.audit(branch,False))
        f.save(dest/'Audit.csv',out)
if __name__=='__main__':
    import sys
    if '--check' in sys.argv:
        for n in ('DirectPull','YieldCap'):check(n)
    else:main()
