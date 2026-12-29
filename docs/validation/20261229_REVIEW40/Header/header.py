"""Offline, solver-free TBI header receipt guard. Run from a fresh process with -B.
The adapter checks cache and scalar data only. It never makes or substitutes seismic demand.
"""
from __future__ import annotations
import argparse, hashlib, json, math, os, sys
from pathlib import Path

TBI = dict(limit_state="ULS",soil="C",Z=.35,I=1.,rmu=3.5,omegau=1.4,omegas=1.2,damping=.05)
GEOMETRY = dict(depth_m=1.5,tw_m=.6,ln_m=2.,fck_mpa=45.)
SWITCHES = {"OPENSEES_SUPPORT_CASE":"PHYSICAL_32","OPENSEES_SEISMIC_MASS_POLICY":"SOURCE_DISTRIBUTED",
            "OPENSEES_GRAVITY_PROFILE":"SEISMIC_SOURCE","OPENSEES_LINTEL_HINGE_STIFFNESS":"20",
            "OPENSEES_LINTEL_HINGE_PINCHING":"TESTED","OPENSEES_LINTEL_FY_MPA":"550"}
SOURCE = "OpenSees elastic modal response spectrum on the converted coupling-beam model (CQC)"

def check(condition, msg):
    if not condition: raise ValueError(msg)

def read(path):
    return json.loads(Path(path).read_bytes())

def digest(path):
    with Path(path).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def finite(x):
    return type(x) in (int,float) and math.isfinite(x)

def close(x, y):
    return finite(x) and math.isclose(x,y,rel_tol=1e-8,abs_tol=1e-8)

def check_plan(plan):
    required=dict(level='NONLINEAR_RC',limit_state='ULS',coupling_beams='HINGE',hinge_pinching='TESTED',
                  hinge_stiffness=20.,reinforcement='DESIGNED',beam_axial=1e-5,host_policy='REPLACE')
    for k,v in required.items():check(plan.get(k)==v,'Plan mismatch: '+k)
    return required

def model(folder, *, archive=False):
    from components.model import lintel_beam_hinge as lh
    from components.model.lintel_demand_opensees import lintel_geometry
    from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout
    folder=Path(folder).resolve()
    ident=lh.model_identity(folder)
    config=read(folder/'OpenSees_Complete_Model_Config_V118.json')
    study=config['member_scope']['study']
    check(study==('Depth650_4000' if archive else 'U55R39'),'Unexpected model study')
    if not archive:
        for event in ('Gorkha','LomaPrieta'):
            check_plan(read(folder.parents[1]/'Inputs'/folder.name/(event+'.json'))['plan'])
        manifest=read(folder.parents[1]/'Build'/('Built'+folder.name+'.json'))
        check((manifest['model_sha256'],manifest['config_sha256'])==(ident['model_data_sha256'],ident['model_config_sha256']),'Build identity mismatch')
    payload=read(folder/lh.DATA_FILENAME)
    objects=lh.lintel_objects()
    geo=lintel_geometry(payload,objects)
    check(geo==GEOMETRY,'Only 600 x 1500 mm M45, 2 m clear, is supported')
    baseline=lh.lintel_beam_hinge_plan(payload,'TBI',False,model_dir=folder)
    openings=node_derived_pier_layout(payload,ident['model_data_sha256'])['openings']
    names={}
    for op in openings:
        cells=[payload['shells'][j] for j in op['header_shell_indices']]
        key=str(cells[0]['object'])
        check(all(str(s['object'])==key and not s['properties'].get('steel_plate_m') for s in cells),'Inconsistent or plated header')
        check(key not in names and baseline[key]['fy_mpa']==550 and baseline[key]['basis']=='TBI','Duplicate or wrong header grade')
        names[key]=op['id']
    check(len(set(names.values()))==len(objects)==100 and set(names)==set(objects)==set(baseline),'Opening map mismatch')
    file=folder/'07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/Coupling_Beam_Demand'/(
        'ULS_TBI_'+ident['model_data_sha256'][:12]+'_'+ident['model_config_sha256'][:12]+'.json')
    return folder,ident,payload,names,file

def verify_raw(context, path):
    from components.model import lintel_beam_hinge as lh
    from components.model.input_identity import input_identity
    folder,ident,payload,names,_=context
    path=Path(path)
    if not path.is_file():raise FileNotFoundError('Missing dedicated TBI receipt: '+str(path))
    raw=read(path)
    check(raw.get('source')==SOURCE and raw.get('geometry')==GEOMETRY and raw.get('spectrum_config')==TBI,'Demand source, spectrum or geometry mismatch')
    check(raw.get('input_identity')==input_identity(payload),'Input identity mismatch')
    check(all(raw.get(k)==v for k,v in ident.items()),'Stale model/config hash')
    lh.validate_modal_demand(raw,model_dir=folder,basis='TBI',limit_state='ULS',support_case='PHYSICAL_32',mass_policy='SOURCE_DISTRIBUTED')
    n=raw['nmodes']
    check(type(n)is int and len(raw['periods_s'])==n==raw['modal_static_solves'] and all(finite(t)and t>0 for t in raw['periods_s']),'Incomplete modal solve')
    check(all(1<=raw['first_mode_at_90_percent'][a]<=n for a in 'XY'),'Invalid 90% mode index')
    objects=lh.lintel_objects()
    check(len(raw['lintels'])==100 and {str(r['object']) for r in raw['lintels']}==set(names),'Incomplete or duplicate receipt')
    for r in raw['lintels']:
        obj=objects[str(r['object'])]
        check((r['story'],r['bay'])==(obj['story'],obj['bay']),'Receipt locations mismatch')
        x,y=r['v_X_kN'],r['v_Y_kN']
        check(finite(x)and finite(y)and min(x,y)>=0 and max(x,y)>0,'Invalid axis forces')
        check(r['governing_axis'] in ('X','Y')and close(r['v_'+r['governing_axis']+'_kN'],max(x,y))and close(r['vu_kN'],max(x,y))and 'elastic_vu_kN'not in r,'Expected unmodified CQC demand')
    return raw

def cached_only(case,limit_state,site=None):
    """Drop-in replacement for coupling_demand in an isolated process. No solve on failure."""
    check(limit_state=='ULS'and all(TBI.get(k)==v for k,v in (site or {}).items() if k!='basis'),'Site or state mismatch')
    context=model(case.root)
    _,ident,_,_,path=context
    check(case.model_sha256==ident['model_data_sha256'] and case.config_sha256==ident['model_config_sha256'],'Case mismatch')
    verify_raw(context,path)
    return path

def verify_scalar(context,raw,design_path,strength_path=None):
    """Verify the exact native transformation. No output written. Existing strength file optional."""
    from components.nonlinear_time_history.designed_reinforcement import coupling_beam_demand
    from components.model import lintel_beam_hinge as lh
    from components.sections.coupling_beam_hinge import hinge_material
    from components.sections.lintel_diagonal_design import hinge_for_demand
    folder,ident,payload,names,_=context
    des=read(design_path)
    check(des['model_sha256']==ident['model_data_sha256']and des['config_sha256']==ident['model_config_sha256'],'Stale design')
    check(des['steel_fy_MPa']==550 and len(des['coupling_beams'])==100,'Missing Fe550 scalar design')
    combos=set(des['combinations'])
    check(len(combos)==len(des['combinations'])==49 and 'ULS_GRAVITY' in combos and all(sum(k.startswith(m+'_')for k in combos)==n for m,n in [('ESM_ULS',16),('MRSM_ULS',16),('ESM_SLS',8),('MRSM_SLS',8)]),'Design coverage mismatch')
    schedule={s['beam']:s for s in des['coupling_beams']}
    check(set(schedule)==set(names.values()),'Schedule/opening mismatch')
    scalar=coupling_beam_demand(des,payload,raw)
    if strength_path is not None:check(read(strength_path)==scalar,'Native transformed receipt mismatch')
    base=lh.lintel_beam_hinge_plan(payload,'TBI',False,model_dir=folder)
    realized=lh.lintel_beam_hinge_plan(payload,'TBI',True,model_dir=folder,limit_state='ULS',support_case='PHYSICAL_32',mass_policy='SOURCE_DISTRIBUTED',demand_path=strength_path)if strength_path else None
    limits=[]
    for row in scalar['lintels']:
        key=str(row['object']);s=schedule[names[key]];p=base[key]
        check((s['fck_MPa'],s['span_m'],s['depth_m'],s['thickness_m'])==(45,2,1.5,.6),'Schedule section mismatch')
        n,db=s['diagonal_bars'];angle=s['diagonal_angle_deg']
        check(type(n)is int and n>=4 and 8<=db<=40 and 0<angle<90,'Invalid diagonal data')
        area=n*math.pi*db*db/4;vn=2*.55*area*math.sin(math.radians(angle))
        check(close(s['diagonal_provided_mm2'],area)and close(row['vu_kN'],.87*vn),'Strength and assigned bars differ')
        hv=hinge_for_demand(vu_kN=row['vu_kN'],fck_mpa=45,fy_mpa=550,alpha_deg=angle,e_kpa=p['e_kpa'],nu=p['nu'],basis='TBI',rigidity=20.,ln_m=2.,depth_m=1.5,tw_m=.6)
        pts=hv['backbone']['points']
        check(close(pts[0][1],vn)and close(pts[0][0]*20*hv['k_beam_kN_per_m'],vn),'Scalar mismatch')
        typ,args=hinge_material(pts,'TESTED')
        check(typ=='Pinching4' and close(args[0],vn),'Pinching mismatch')
        if realized:
            actual=realized[key]
            check(close(actual['vn_kN'],vn) and close(actual['backbone']['points'][0][0],pts[0][0]),'Runtime scalar mismatch')
            check(hinge_material(actual['backbone']['points'],'TESTED')[0]=='Pinching4','Wrong runtime material')
        limits.append(vn)
    return {'objects':len(limits),'Vn_range_kN':[min(limits),max(limits)],'runtime_strength_checked':bool(realized),'bars_verified_for_scalar_only':True}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--engine',type=Path,required=True)
    parser.add_argument('--case',type=Path,required=True)
    parser.add_argument('--archive',action='store_true')
    parser.add_argument('--design',type=Path)
    parser.add_argument('--strength',type=Path)
    options=parser.parse_args()
    if os.name=='nt':
        import psutil
        psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    else:os.nice(15)
    for key in ['OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS']:os.environ[key]='1'
    os.environ.update(SWITCHES)
    sys.path.insert(0,str(options.engine.resolve()))
    from components.model import lintel_beam_hinge as lh
    check(Path(lh.__file__).resolve().is_relative_to(options.engine.resolve()),'Imported wrong engine')
    ctx=model(options.case,archive=options.archive)
    folder,ident,_,names,path=ctx
    summary=dict(case=folder.name,archive=options.archive,identity=ident,geometry=GEOMETRY,objects=len(names),TBI=True,fy_MPa=550,
                 cache_file=path.name,scope='NO_SOLVES_NO_DISPATCH_NOT_APPROVAL')
    if not path.exists():
        print(json.dumps(dict(summary,status='HOLD_MISSING_TBI_RECEIPT'),indent=2))
        return 2
    raw=verify_raw(ctx,path)
    summary.update(demand_sha256=digest(path),modes=raw['nmodes'],mass=raw['effective_modal_mass_ratio'])
    if options.design is None:
        print(json.dumps(dict(summary,status='HOLD_MISSING_DESIGN'),indent=2))
        return 2
    summary.update(verify_scalar(ctx,raw,options.design,options.strength))
    summary.update(design_sha256=digest(options.design),status='ARCHIVE_CHECK_ONLY'if options.archive else 'SCALAR_CHECK_ONLY')
    print(json.dumps(summary,indent=2))
    return 0

if __name__=='__main__':sys.exit(main())
