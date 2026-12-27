"""One isolated 8- or 48-step confined-RC numerical diagnostic. Never launches a full run.
Use from the repository root with Python -B. All public model and bar inputs are checked.
Demand caches belong to this process's dedicated immutable source copies. Private matched
Northridge waveforms never leave the local Pair folder.
"""
import argparse,sys,shutil,os,time,json,math
from pathlib import Path
from contextlib import contextmanager
from startup import ROOT,STUDY,EVENT,DT,rd,sha,rows,require,save,pair,inspect,drv,_receipt,load_case
from components.ui import opensees_studio_case as sc
from components.model.damper_hosts import trial_hosts
from components.nbc105 import reinforcement_design as rdg
from components.nonlinear_time_history import designed_reinforcement as dr
import cages
from components.nonlinear_time_history.thesis_quality import STRICT_CONVERGENCE_TOLERANCE
os.environ['OPENSEES_LINTEL_FY_MPA']='550'

def copy_inputs(c,name):
    target=ROOT/'S'/name
    target.mkdir(parents=True,exist_ok=True)
    def copy(src):
        dest=target/src.relative_to(c.root)
        require(src.is_file() and not src.is_symlink() and dest.resolve().is_relative_to(target),'Input boundary '+str(src))
        if not dest.exists():
            dest.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(src,dest)
        require(sha(dest)==sha(src),'Input changed '+src.name)
    required=(*sc.REQUIRED_SOURCE_FILES,*sc._ROLE_SCRIPTS.values(),sc._RUNTIME_ENTRY,sc._MANIFEST,
            'Outrigger_Layout.json','OpenSees_Complete_Element_Map_V118.json',
            'OpenSees_Complete_Story_Masters_V118.csv','NBC105_ESM_Story_Weights_Assembled_V118.csv',
            'OpenSees_Model_Readiness_Template_V116.json')
    for f in required:copy(c.root/f)
    for f in (sc._REBUILD_MARKER,sc.IMPORT_COMPLETION):
        if (c.root/f).is_file():copy(c.root/f)
    if name=='M2':copy(_receipt(c))
    case=load_case(target)
    require(case.can_launch_analyses and case.model_sha256==c.model_sha256 and case.config_sha256==c.config_sha256,'Staged model identity')
    hosts=trial_hosts(case.root,case.model_sha256,case.config_sha256,rd(case.config_path))
    require(len(hosts)==(20 if name=='M2' else 0),'Host inventory')
    return case

@contextmanager
def exact_sections(case,detail):
    # Inject only the non-uniform frame cage geometry into the legacy section interface.
    # No changes to constitutive laws, convergence checks, design summary or solver flags.
    from components.model import lintel_beam_hinge as lintel
    from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout
    layout=node_derived_pier_layout(case.payload,case.model_sha256)
    by_name={r['beam']:r for r in detail['coupling_beams']}
    diagonal={str(case.payload['shells'][r['header_shell_indices'][0]]['object']):by_name[r['id']] for r in layout['openings']}
    old=(dr.beam_section,dr.column_section,rdg.FY)
    original=lintel.lintel_beam_hinge_plan
    old_alpha=os.environ.get('OPENSEES_LINTEL_ALPHA_DEG')
    def by_floor(data,basis,with_demand=True,**options):
        if not with_demand:return original(data,basis,with_demand=False,**options)
        # The project entry point takes one angle per call. Generate each group with the
        # unmodified entry point, and select the assigned row by header ID, never by strength.
        out={}
        for angle in sorted({r['diagonal_angle_deg']for r in diagonal.values()}):
            os.environ['OPENSEES_LINTEL_ALPHA_DEG']=str(angle)
            for key,row in original(data,basis,with_demand=True,**options).items():
                assigned=diagonal[key]
                if assigned['diagonal_angle_deg']!=angle:continue
                vn=2*assigned['diagonal_provided_mm2']*.550*math.sin(math.radians(angle))
                require(row['fy_mpa']==550 and row['alpha_deg']==angle and math.isclose(row['vn_kN'],vn),'Hinge strength mismatch')
                out[key]=row
        require(set(out)==set(diagonal) and len(out)==100,'Hinge inventory')
        return {key:out[key] for key in lintel.lintel_objects()}
    try:
        dr.beam_section,dr.column_section,rdg.FY=cages.beam,cages.column,550.
        lintel.lintel_beam_hinge_plan=by_floor
        yield
    finally:
        lintel.lintel_beam_hinge_plan=original
        if old_alpha is None:os.environ.pop('OPENSEES_LINTEL_ALPHA_DEG',None)
        else:os.environ['OPENSEES_LINTEL_ALPHA_DEG']=old_alpha
        dr.beam_section,dr.column_section,rdg.FY=old

def check_scope(c,devices,detail):
    from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout
    layout=node_derived_pier_layout(c.payload,c.model_sha256)
    require({q['id'] for q in layout['piers']}=={q['pier'] for q in detail['walls']},'Pier mapping')
    require({q['id'] for q in layout['openings']}=={q['beam'] for q in detail['coupling_beams']},'Coupling mapping')
    plated={i for p in layout['piers'] for i in p['source_shell_indices']}
    require(len(plated)==3200 and plated=={i for i,q in enumerate(c.payload['shells'])if q['properties'].get('steel_plate_m')==.036},'Plate placement')
    for k in ['beams','columns','joints','coupling_beams']:
        require(detail['summary'][k]['not_satisfied']==0,'Check member screen: '+k)
    print('Verified 3,750 RC frame segments, 225 plated piers, 100 explicit coupling beams and',len(devices),'nonlinear devices',flush=True)
    print('Wall flags kept as reported:',detail['summary']['walls'],flush=True)

def stage_bars(case,detail):
    folder=case.root/'09_SOFTWARE_DIAGNOSTICS'/rdg.STATE
    dest=folder/str(time.time_ns())/rdg.DESIGN
    dest.parent.mkdir(exist_ok=False,parents=True)
    dest.write_text(json.dumps(detail,allow_nan=False,separators=(',',':')),encoding='utf8')
    require(rdg.latest_design(case.root,case.model_sha256)==dest,'Design input mismatch')
    return dest

def demand(case,devices):
    os.environ.update(OPENSEES_SUPPORT_CASE='PHYSICAL_32',OPENSEES_SEISMIC_MASS_POLICY='SOURCE_DISTRIBUTED',OPENSEES_GRAVITY_PROFILE='SEISMIC_SOURCE')
    path=drv.coupling_demand(case,'ULS')
    solved=rd(path)
    require(len(solved['lintels'])==100 and len(solved['damper_hosts']['frames'])==len(devices),'Coupling count or host policy')
    print('Coupling reference',sha(path),solved['geometry'],solved['spectrum_config'],flush=True)
    return path

def main(name,mode,base):
    import openseespy.opensees as ops
    from components.nonlinear_time_history import building_exploratory as runner
    tic=time.perf_counter()
    c,devices,info=inspect(name,solved=True)
    evidence,data=pair()
    # Keep the unamplified frame and brace-imbalance checks. The separate 2.75 comparison is informational.
    selection=rd(STUDY/'ResearchBasis.json')
    require(selection['model_hashes'][name]==c.model_sha256 and selection['frame_strength_screen']=='PASS','Research basis')
    require(selection['selection']=='Nominal/DirectPull' and selection['adjacent_RC_factor']==1.0,'Schedule')
    require(sha(STUDY/'Frame'/selection['selection']/'Recheck.json')==selection['section_schedule_sha256'],'Frame schedule changed')
    require(sha(STUDY/'Frame'/selection['selection']/'EnvelopeLinks.csv')==selection['links_sha256'],'Link schedule changed')
    require(sha(STUDY/'MemberChecks/Common.json')==selection['member_schedule_sha256'],'Wall schedule changed')
    require(not base and STRICT_CONVERGENCE_TOLERANCE==1.e-7,'Expected common M2 and project strict tolerance')
    SECONDS,steps,tol=(.12,48,STRICT_CONVERGENCE_TOLERANCE)
    require(drv.analysis_clock(*data,SECONDS,DT)==(DT,steps,SECONDS,39.96),'Clock')
    require(name in ('M0','M2') and not base,'Expected common M2 or baseline M0')
    plan=drv.make_plan(event=EVENT,orientation='XY',limit_state='ULS',duration_s=SECONDS,dt_s=DT,cd=5200. if devices else None,
        level='NONLINEAR_RC',reinforcement='DESIGNED',host_policy='REPLACE',damping_percent=2.5,modes=40,tolerance=tol,
        column_core='CONFINED',beam_core='CONFINED',wall_boundaries='ALL_ENDS',coupling_beams='HINGE',hinge_pinching='TESTED',beam_axial=1.e-5)
    require(plan['duration_s']==SECONDS and plan['dt_s']==DT and plan['start_s']==0 and not plan['peak_window'],'Duration')
    case=copy_inputs(c,name)
    print(name,case.model_sha256,'verified study clone',case.root,flush=True)
    if mode=='stage':return
    if mode=='demand':
        demand(case,devices)
        return
    detail=cages.merge(c,name,base=base)
    check_scope(c,devices,detail)
    if mode=='check':return
    require(mode in ('strict','run') and info['registered_stages']==13,'Wait for all 13 linear checks')
    d=demand(case,devices)
    bars=stage_bars(case,detail)
    target=ROOT/('RC'+name+'_'+str(time.time_ns()))
    target.mkdir(exist_ok=False)
    print('OUTPUT',target,flush=True)
    info.update(requested_s=SECONDS,orientation='XY',pair=evidence,level='NONLINEAR_RC',solver=ops.version(),
        scope=f'{steps} increments requested for research only. Material and connection qualification remains open.',
        limitation='RC uses E-SFI-MVLEM and separate P36 shells. The elastic wall edge mesh and constraints differ. No transfer equivalence claimed.',
        stage='Nominal/DirectPull',plan=plan,bar_sha256=sha(bars),source_demand_sha256=sha(d),section_adapter_sha256=sha(Path(cages.__file__)),
        solver_source_sha256=sha(Path(runner.__file__)),source_model=c.model_sha256,design_summary=detail['summary'],approved=False)
    save(target/'Evidence.json',info)
    os.chdir(target)
    with exact_sections(case,detail):
        result=drv.run_nonlinear_rc(case,plan,devices,data,target)
    save(target/'Partial.json',result)
    require(sha(c.model_path)==c.model_sha256 and sha(c.config_path)==c.config_sha256 and sha(bars)==info['bar_sha256'],'Changed during solve')
    elapsed=time.perf_counter()-tic
    save(target/'Elapsed.json',dict(elapsed_s=elapsed))
    print('RC solver returned',name,elapsed,flush=True)
    from read_rc import verify
    verify(target)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('layout',choices=['M0','M2'])
    parser.add_argument('--base',action='store_true')
    group=parser.add_mutually_exclusive_group(required=True)
    for mode in ['stage','demand','check','run','strict']:group.add_argument('--'+mode,action='store_const',const=mode,dest='mode')
    args=parser.parse_args()
    main(args.layout,args.mode,args.base)
