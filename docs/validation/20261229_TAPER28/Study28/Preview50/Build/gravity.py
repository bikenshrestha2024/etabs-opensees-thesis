"""Read the delivered selective-width ledger without solving. Verify the three different gravity bases."""
from pathlib import Path
import sys,csv,json
sys.path.insert(0,str(Path.cwd()))
from components.ui.opensees_studio_case import load_case
from components.nbc105 import linear_foundation_combinations as lin
def save(path,rows):
    with path.open('w',encoding='utf8',newline='')as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
from components.nonlinear_time_history.wall_steel_plates import of_piers
from components.nbc105.linear_combination_schedule import _patterns
def inspect(case):
    p=case.payload;folder=case.root
    cfg=json.loads((folder/'OpenSees_Complete_Model_Config_V118.json').read_bytes())
    assert cfg['outrigger_layout']['variant']==folder.name
    assert len(p['supports'])==76 and len(p['diaphragms'])==25
    from components.model.common_sections import _widths
    widths=_widths(cfg)
    beams=[f for f in p['frames'] if f['category']=='BEAM']
    assert len(beams)==3300 and {str(f['object']) for f in beams}==set(widths)
    for f in beams:
        w=widths[str(f['object'])]/1000;d=cfg['beam_depths_mm'][str(f['object'])]/1000
        assert (f['physical_width_m'],f['physical_depth_m'])==(w,d)
        for key,val in [('A',d*w),('Iy',w*d**3/12),('Iz',d*w**3/12)]:
            assert abs(f['properties'][key]-val)<1.e-9
    for kind,count,dims in [('COLUMN',450,(1.3,1.3))]:
        members=[r for r in p['frames'] if r['category']==kind]
        assert len(members)==count and {(r['physical_width_m'],r['physical_depth_m'])for r in members}=={dims}
        assert all(abs(r['properties']['A']-dims[0]*dims[1])<1.e-9 for r in members)
    live=p['unfactored_patterns']
    comp={k:sum(-v[2] for v in x.values()) for k,x in live.items()}
    kind=_patterns(live,cfg,{})
    assert kind['Live']=='OTHER_LIVE' and kind['Roof Live']=='ROOF_LIVE' and all(v=='DEAD' for k,v in kind.items() if k not in ('Live','Roof Live')),kind
    D=sum(v for k,v in comp.items() if kind[k]=='DEAD');other=comp['Live'];L=other+comp['Roof Live']
    assert abs(other-46080)<1.e-6 and abs(L-46800)<1.e-6
    assert abs(D+.3*other-p['total_downward_load_kN'])<1e-6
    ref=sum(comp[k]*v for k,v in lin._capacity_gravity_factors(p,cfg).items())
    assert abs(ref-(D+.5*L))<1e-6
    with (folder/'NBC105_ESM_Story_Weights_Assembled_V118.csv').open(encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==25
    assert float(rows[-1]['other_live_load_kN'])==0 and abs(float(rows[-1]['roof_live_load_kN_ignored'])-720)<1e-6
    assert all(abs(float(r['other_live_load_kN'])-1920.)<1e-6 and float(r['roof_live_load_kN_ignored'])==0 for r in rows[:-1])
    actual=sum(float(r['dead_load_kN'])+.6*float(r['storage_live_load_kN'])+.3*float(r['other_live_load_kN']) for r in rows)
    plates=of_piers(p,case.model_sha256)
    assert {v[0]for v in plates.values()}=={36.,40.,45.,50.,55.}
    return dict(layout=folder.name,model_sha256=case.model_sha256,dead_kN=D,live_kN=L,full_D_L_kN=D+L,capacity_D_halfL_kN=ref,
         model_D_03L_kN=D+.3*other,active_Table5_kN=actual,removed_at_base_kN=D+.3*other-actual,level25_other_kN=float(rows[-1]['other_live_load_kN']),
         level25_roof_kN=float(rows[-1]['roof_live_load_kN_ignored']),plated_piers=len(plates))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    study,dest=map(Path,sys.argv[1:])
    rows=[]
    for i in range(7):
        r=inspect(load_case(study/f'M{i}'));rows.append(r);print(r,flush=True)
    save(dest/'SourceWeights.csv',sorted(rows,key=lambda r:r['layout']))
