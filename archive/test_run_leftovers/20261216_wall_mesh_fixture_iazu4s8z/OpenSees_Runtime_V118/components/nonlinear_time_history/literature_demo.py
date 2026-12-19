"""Published RC portal parameters, kN-m-s adaptation; educational nonlinear demo.
Source: OpenSees Example 3.1 + OpenSeesPy RCFrameEarthquake.
Not the selected ETABS building and not an NBC design acceptance analysis.
[REF OpenSees documentation: primer Example 3.1 and OpenSeesPy RCFrameEarthquake (published RC portal parameters)]
"""
from components.nbc105.constants import GRAVITY_M_S2
from contextlib import ExitStack
from pathlib import Path
import json,csv,math,time,re,datetime,hashlib
import traceback
import numpy as np
KIP=4.4482216152605;INCH=.0254;KSI=KIP/INCH**2;G=GRAVITY_M_S2
SOURCES=[
 'https://github.com/OpenSees/OpenSees/blob/master/EXAMPLES/ExamplePython/Example3.1.py',
 'https://openseespydoc.readthedocs.io/en/latest/src/RCFrameEarthquake.html',
 'https://github.com/bikenshrestha2024/OpenSeesPy-Official-Structural-Examples/blob/main/Reinforced%20Concrete%20Frame%20Earthquake%20Analysis/EQ_analysis.ipynb']
PROFILE=dict(status='LITERATURE_TEACHING_EXAMPLE_NOT_PROJECT_CALIBRATION',units='kN, m, s; stresses kN/m2',
 span_m=360*INCH,height_m=144*INCH,width_m=15*INCH,depth_m=24*INCH,cover_m=1.5*INCH,
 core_Concrete01=[-6*KSI,-.004,-5*KSI,-.014],cover_Concrete01=[-5*KSI,-.002,0.,-.006],
 steel_Steel01=[60*KSI,30000*KSI,.01],bar_area_m2=.6*INCH**2,bars=8,
 gravity_per_roof_node_kN=180*KIP,beam_A_m2=360*INCH**2,beam_E_kN_m2=4030*KSI,beam_I_m4=8640*INCH**4,
 lobatto_points=5,betaKcomm_s=.000625,newmark_gamma=.5,newmark_beta=.25,sources=SOURCES,
 notes='Source numerical teaching parameters, not material-code defaults. Standard g used consistently for mass and motion; all source inch/kip quantities converted once. Elastic beam retained as in source. No strain limit is interpreted as NBC acceptance.')

_RUN_MARKER = '.literature_demo_run'
_MANAGED_CASE = 'LITERATURE_PORTAL'
_PROFILE_FILE = 'Literature_RC_Profile.json'
_HISTORY_FILES = ('elastic_initial_tangent_history.csv', 'nonlinear_fiber_history.csv')
_CASE_FILES = (*_HISTORY_FILES, 'elastic_initial_tangent_summary.json', 'nonlinear_fiber_summary.json')
_COMPARISON_FILE = 'Demo_Comparison.json'
_FIGURE_FILES = ('RC_Linear_Nonlinear_Comparison.png', 'RC_Linear_Nonlinear_Comparison.pdf')
_LOG_FILE = 'Demo_Run.log'
_SUITE_FILES = (*_FIGURE_FILES, _LOG_FILE, _COMPARISON_FILE)


def _source_script():
    return Path(globals().get('_component_source', __file__)).resolve()


def _demo_output_folder(path):
    from components.inputs.export_mirror import require_unlinked_export_path

    folder = require_unlinked_export_path(path).resolve()
    if folder.is_relative_to(_source_script().parents[2] / 'benchmarks'):
        raise ValueError('Choose an output folder outside the read-only benchmark input directory.')
    return folder

def _parse_motion(text):
    """Parse a finite AT2 record without dropping invalid body tokens."""
    m=re.search(r'NPTS\s*=\s*(\d+).*?DT\s*=\s*([.\dEe+-]+)',text)
    if not m:raise ValueError('Expected AT2 NPTS / DT header')
    n=int(m[1]);record_dt=float(m[2])
    if n<2 or not math.isfinite(record_dt) or record_dt<=0:
        raise ValueError('AT2 requires at least two samples and a finite positive DT')
    body=text[m.end():].lstrip()
    if body.startswith('SEC'):body=body[3:]
    # The bundled historical record terminates with this exact final line.
    body=re.sub(r'(?m)^\*\*\* End Data \*\*\*[^\S\n]*\s*\Z','',body)
    vals=np.asarray([float(v.replace('D','E').replace('d','e')) for v in body.split()])
    if len(vals)!=n:raise ValueError(f'Header NPTS {n}, numeric values {len(vals)}')
    if not np.isfinite(vals).all() or not math.isfinite((n-1)*record_dt):
        raise ValueError('AT2 samples and duration must be finite')
    return record_dt,vals

def _motion_snapshot(path):
    """Bind both comparison histories to the same source bytes and digest."""
    raw=Path(path).read_bytes()
    dt,acc=_parse_motion(raw.decode('utf-8-sig'))
    acc.setflags(write=False)
    return dt,acc,hashlib.sha256(raw).hexdigest()

def motion(path):
    """[REF OpenSees documentation: primer Example 3.1; OpenSeesPy RCFrameEarthquake]"""
    return _parse_motion(Path(path).read_text(encoding='utf-8-sig'))

def column_section(ops,elastic=False):
    """[REF OpenSees documentation: primer Example 3.1; OpenSeesPy RCFrameEarthquake]"""
    q=PROFILE;y=q['depth_m']/2;z=q['width_m']/2;c=q['cover_m'];patches=[(1,10,1,c-y,c-z,y-c,z-c),(2,10,1,-y,z-c,y,z),(2,10,1,-y,-z,y,c-z),(2,2,1,-y,c-z,c-y,z-c),(2,2,1,y-c,c-z,y,z-c)]
    bars=[(yy,zz) for yy,count in [(y-c,3),(0.,2),(c-y,3)] for zz in np.linspace(z-c,c-z,count)]
    ea=0.;ei=0.
    if not elastic:
        ops.uniaxialMaterial('Concrete01',1,*q['core_Concrete01']);ops.uniaxialMaterial('Concrete01',2,*q['cover_Concrete01']);ops.uniaxialMaterial('Steel01',3,*q['steel_Steel01']);ops.section('Fiber',1)
    for mat,ny,nz,y0,z0,yf,zf in patches:
        if not elastic:ops.patch('rect',mat,ny,nz,y0,z0,yf,zf)
        e=2*q['core_Concrete01'][0]/q['core_Concrete01'][1] if mat==1 else 2*q['cover_Concrete01'][0]/q['cover_Concrete01'][1]
        area=(yf-y0)*(zf-z0)/(ny*nz)
        for yy in y0+(np.arange(ny)+.5)*(yf-y0)/ny:
            ea+=e*area*nz;ei+=e*area*nz*yy*yy
    for yy,zz in bars:
        if not elastic:ops.fiber(yy,zz,q['bar_area_m2'],3)
        ea+=q['steel_Steel01'][1]*q['bar_area_m2'];ei+=q['steel_Steel01'][1]*q['bar_area_m2']*yy*yy
    return ea,ei

def build(elastic=False):
    """[REF OpenSees documentation: primer Example 3.1; OpenSeesPy RCFrameEarthquake]"""
    import openseespy.opensees as ops
    ops.wipe()
    try:
        return _build_portal(ops, elastic)
    except BaseException:
        ops.wipe()
        raise

def _build_portal(ops, elastic):
    """Assemble the teaching portal and solve its gravity and modal state."""
    q=PROFILE;ops.model('basic','-ndm',2,'-ndf',3)
    for tag,x,y in [(1,0,0),(2,q['span_m'],0),(3,0,q['height_m']),(4,q['span_m'],q['height_m'])]:ops.node(tag,x,y)
    for n in (1,2):ops.fix(n,1,1,1)
    ea,ei=column_section(ops,elastic);ops.geomTransf('PDelta',1);ops.geomTransf('Linear',2)
    if not elastic:ops.beamIntegration('Lobatto',1,1,q['lobatto_points'])
    for e,i,j in [(1,1,3),(2,2,4)]:
        if elastic:ops.element('elasticBeamColumn',e,i,j,ea,1.,ei,1)
        else:ops.element('forceBeamColumn',e,i,j,1,1,'-iter',30,1e-12)
    ops.element('elasticBeamColumn',3,3,4,q['beam_A_m2'],q['beam_E_kN_m2'],q['beam_I_m4'],2)
    ops.timeSeries('Linear',1);ops.pattern('Plain',1,1)
    for n in (3,4):ops.load(n,0.,-q['gravity_per_roof_node_kN'],0.)
    ops.constraints('Plain');ops.numberer('RCM');ops.system('BandGeneral');ops.test('NormDispIncr',1e-11,40);ops.algorithm('Newton');ops.integrator('LoadControl',.1);ops.analysis('Static')
    if ops.analyze(10):raise RuntimeError('Benchmark gravity did not converge')
    ops.reactions();vertical=sum(ops.nodeReaction(n,2) for n in (1,2));expected=2*q['gravity_per_roof_node_kN']
    if abs(vertical-expected)>1e-6*expected:raise RuntimeError('Benchmark gravity equilibrium failed')
    ops.loadConst('-time',0.)
    for n in (3,4):ops.mass(n,q['gravity_per_roof_node_kN']/G,q['gravity_per_roof_node_kN']/G,0.)
    periods=[2*math.pi/math.sqrt(v) for v in ops.eigen('-fullGenLapack',2)]
    return ops,periods,vertical

def single(record,out,elastic=False,dt=.0025,factor=1.,log=print,*,record_data=None):
    """[REF OpenSees documentation: primer Example 3.1; OpenSeesPy RCFrameEarthquake]"""
    start=time.perf_counter();out=Path(out);out.mkdir(parents=True,exist_ok=True);record_dt,acc,record_sha=_motion_snapshot(record) if record_data is None else record_data
    if not math.isfinite(factor) or factor<=0:raise ValueError('Motion scale factor must be finite and positive')
    if not math.isfinite(dt) or dt<=0:raise ValueError('Demo dt must be finite and positive')
    ops,periods,gravity=build(elastic)
    try:
        return _run_built_case(ops,periods,gravity,record,out,elastic,dt,factor,log,
                               record_dt,acc,record_sha,start)
    finally:
        ops.wipe()

def _run_built_case(ops,periods,gravity,record,out,elastic,dt,factor,log,record_dt,acc,record_sha,start):
    """Integrate the isolated portal and publish only a finite completed history."""
    maxdt=min(record_dt,.01,periods[0]/100.)
    if dt>maxdt+1e-12 or dt<=0:raise ValueError(f'Demo dt must be positive and <= {maxdt:g} s; modal-period screen, not full NBC suite certification')
    ops.timeSeries('Path',2,'-dt',record_dt,'-values',*acc.tolist(),'-factor',G*factor);ops.pattern('UniformExcitation',2,1,'-accel',2)
    ops.rayleigh(0.,0.,0.,PROFILE['betaKcomm_s']);ops.wipeAnalysis();ops.constraints('Plain');ops.numberer('RCM');ops.system('BandGeneral');ops.test('NormDispIncr',1e-10,40);ops.algorithm('Newton');ops.integrator('Newmark',.5,.25);ops.analysis('Transient')
    rows=[];fallbacks=0;end=(len(acc)-1)*record_dt;label='elastic_initial_tangent' if elastic else 'nonlinear_fiber';last=-1
    # Reuse the identical record time grid for every captured response.
    # [REF docs/source/components/nonlinear_time_history/literature_demo.py.md]
    record_times=np.arange(len(acc))*record_dt
    def capture(t):
        f=[ops.eleForce(e) for e in (1,2)];restoring=sum(float(v[0]) for v in f);ug=float(np.interp(t,record_times,acc))*G*factor
        row=dict(time_s=t,ground_accel_m_s2=ug,roof_ux_m=ops.nodeDisp(3,1),roof_uy_m=ops.nodeDisp(3,2),roof_rz_rad=ops.nodeDisp(3,3),roof_relative_ax_m_s2=ops.nodeAccel(3,1),roof_absolute_ax_m_s2=ops.nodeAccel(3,1)+ug,restoring_base_shear_kN=restoring,drift_ratio=ops.nodeDisp(3,1)/PROFILE['height_m'])
        row.update(roof4_ux_m=ops.nodeDisp(4,1),roof4_uy_m=ops.nodeDisp(4,2),roof4_rz_rad=ops.nodeDisp(4,3))
        if not elastic:
            steel=ops.eleResponse(1,'section',1,'fiber',PROFILE['depth_m']/2-PROFILE['cover_m'],0.,3,'stressStrain')
            concrete=ops.eleResponse(1,'section',1,'fiber',PROFILE['depth_m']/2-PROFILE['cover_m']-.001,0.,1,'stressStrain')
            row.update(steel_stress_MPa=steel[0]/1000,steel_strain=steel[1],core_stress_MPa=concrete[0]/1000,core_strain=concrete[1])
        for field,value in row.items():
            if not math.isfinite(value):
                raise RuntimeError(f'{label}: Nonfinite {field} at {t:g} s')
        rows.append(row)

    current=float(ops.getTime())
    if current!=0.:
        raise RuntimeError(f'{label}: native initial time is {current:g} s; expected 0 s')
    capture(current)
    while current<end-1e-10:
        h=min(dt,end-current);ok=ops.analyze(1,h)
        if ok:
            if float(ops.getTime())!=current:
                raise RuntimeError(f'{label}: native clock changed after a failed increment at {current:g} s')
            fallbacks+=1;ops.algorithm('NewtonLineSearch');ops.test('NormDispIncr',1e-10,100);ok=ops.analyze(1,h);ops.algorithm('Newton');ops.test('NormDispIncr',1e-10,40)
        if ok:raise RuntimeError(f'{label}: convergence failure at {ops.getTime():g}s; no completion claimed')
        reached=float(ops.getTime())
        if reached<=current or not math.isclose(reached,current+h,rel_tol=0.,abs_tol=min(1e-10,h*.01)):
            raise RuntimeError(f'{label}: native clock did not reach the prescribed time {current+h:g} s')
        current=reached
        capture(current);pct=int(current/end*10)
        if pct!=last:last=pct;log(f'[{label}] {current:.2f}/{end:.2f} s')
    if len(rows)<2 or not math.isclose(current,end,rel_tol=0.,abs_tol=1e-10):
        raise RuntimeError(f'{label}: native history did not reach the record duration {end:g} s')
    with (out/(label+'_history.csv')).open('w',newline='',encoding='utf-8-sig') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    summary=dict(label=label,status='COMPLETED_DEMONSTRATION_NOT_DESIGN_ACCEPTANCE',duration_s=end,dt_s=dt,periods_initial_s=periods,gravity_reactions_kN=gravity,peak_roof_displacement_m=max(abs(r['roof_ux_m']) for r in rows),peak_drift_ratio=max(abs(r['drift_ratio']) for r in rows),record_scale_factor=factor,unit_conversion_g_to_m_s2=G,total_Path_factor=G*factor,fallback_steps=fallbacks,elapsed_s=time.perf_counter()-start,rows=len(rows),source_record=str(record),source_record_sha256=record_sha,betaKcomm_s=PROFILE['betaKcomm_s'],initial_modal_damping_ratios=[PROFILE['betaKcomm_s']*math.pi/t for t in periods])
    if not elastic:summary.update(peak_steel_strain=max(abs(r['steel_strain']) for r in rows),steel_yield_strain=PROFILE['steel_Steel01'][0]/PROFILE['steel_Steel01'][1],peak_core_compressive_strain=min(r['core_strain'] for r in rows))
    (out/(label+'_summary.json')).write_text(json.dumps(summary,indent=2,allow_nan=False),encoding='utf-8');return rows,summary

def figure(linear,nonlinear):
    """[REF OpenSees documentation: primer Example 3.1; OpenSeesPy RCFrameEarthquake]"""
    from matplotlib.figure import Figure
    fig=Figure(figsize=(12,8),layout='constrained');ax=fig.subplots(2,2)
    for rows,name in [(linear,'Elastic initial tangent'),(nonlinear,'Nonlinear fibers')]:
        ax[0,0].plot([r['time_s'] for r in rows],[r['roof_ux_m']*1000 for r in rows],label=name,lw=.8)
        ax[0,1].plot([r['roof_ux_m']*1000 for r in rows],[-r['restoring_base_shear_kN'] for r in rows],label=name,lw=.6)
    ax[1,0].plot([r['steel_strain'] for r in nonlinear],[r['steel_stress_MPa'] for r in nonlinear],lw=.7)
    ax[1,1].plot([r['core_strain'] for r in nonlinear],[r['core_stress_MPa'] for r in nonlinear],lw=.7)
    for a in ax.flat:a.grid(alpha=.25)
    ax[0,0].set(xlabel='Time (s)',ylabel='Roof Ux (mm)',title='Same earthquake and initial-section tangent baseline');ax[0,0].legend()
    ax[0,1].set(xlabel='Roof Ux (mm)',ylabel='Lateral restoring action (kN)',title='Force-displacement paths; P-Delta retained');ax[0,1].legend()
    ax[1,0].set(xlabel='Bar strain',ylabel='Steel stress (MPa)',title='Left column base, selected longitudinal fiber')
    ax[1,1].set(xlabel='Core strain',ylabel='Core stress (MPa)',title='Left column base, selected concrete fiber')
    fig.suptitle('Published RC portal teaching model - not your ETABS building / no design PASS')
    return fig

def read_saved_histories(folder):
    """Read the histories for graphing, gating managed runs on suite publication.

    [REF docs/source/components/nonlinear_time_history/literature_demo.py.md]
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_contract import inspect_case_manifest

    folder = require_unlinked_export_path(folder).resolve()
    run = folder.parent if folder.name == '02_RESULTS' else folder
    manifest_path = run / '00_INPUT_SOURCE' / 'CASE_MANIFEST.json'
    evidence = []
    if run.parent.name == _MANAGED_CASE or manifest_path.exists() or manifest_path.is_symlink():
        status = inspect_case_manifest(run, expected_stage='SOFTWARE_DIAGNOSTICS')
        if not status['valid'] or status['case_id'] != _MANAGED_CASE or status['solver_status'] != 'COMPLETED_SOLVER_ONLY':
            raise ValueError('Demo comparison is incomplete. Select a completed literature portal run.')
        folder = run / '02_RESULTS'
        report_path = run / '05_COMPARISONS' / _COMPARISON_FILE
        evidence = [run / '00_INPUT_SOURCE' / _PROFILE_FILE, run / '01_LOGS' / _LOG_FILE,
                    *(run / '04_FIGURES' / name for name in _FIGURE_FILES)]
    elif (folder / _RUN_MARKER).exists():
        report_path = folder / _COMPARISON_FILE
        evidence = [folder / name for name in (_PROFILE_FILE, *_SUITE_FILES[:-1])]
    if evidence:
        for path in (*evidence, report_path, *(folder / name for name in _CASE_FILES)):
            if not require_unlinked_export_path(path).is_file():
                raise ValueError(f'Demo comparison is incomplete. Missing {path.name}.')
        comparison = json.loads(report_path.read_text(encoding='utf-8'))
        if not isinstance(comparison, dict) or comparison.get('scope') != PROFILE['status']:
            raise ValueError('Demo comparison completion report is invalid.')
    histories = []
    for name in _HISTORY_FILES:
        with require_unlinked_export_path(folder / name).open(encoding='utf-8-sig', newline='') as stream:
            rows = [{key: float(value) for key, value in row.items()} for row in csv.DictReader(stream)]
        if not rows:
            raise ValueError(f'Demo history has no rows: {name}')
        histories.append(rows)
    return tuple(histories)


def run_suite(record,out,dt=.0025,factor=1.,log=print):
    """[REF OpenSees documentation: primer Example 3.1; OpenSeesPy RCFrameEarthquake]"""
    out = _demo_output_folder(out)
    for folder in (out, *out.parents):
        manifest = folder / '00_INPUT_SOURCE' / 'CASE_MANIFEST.json'
        if manifest.exists() or manifest.is_symlink():
            raise FileExistsError('Refusing flat output inside a managed demo run: ' + str(folder))
    out.mkdir(parents=True, exist_ok=True)
    for name in (_PROFILE_FILE, *_CASE_FILES, *_SUITE_FILES):
        if (out/name).exists() or (out/name).is_symlink():
            raise FileExistsError('Refusing to overwrite demo evidence: '+str(out/name))
    # Cooperative writers must reserve a fresh suite directory, even after failure.
    with (out/_RUN_MARKER).open('x',encoding='utf-8') as stream:
        stream.write('Isolated teaching run; not design acceptance\n')
    return _execute_suite(record, out, dt, factor, log)


def _execute_suite(record, out, dt, factor, log, *, live_log=None):
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.inputs.output_contract import atomic_json, stage_new_report_bundle

    managed = live_log is not None
    inputs = out / '00_INPUT_SOURCE' if managed else out
    results = out / '02_RESULTS' if managed else out
    record_data = _motion_snapshot(record)
    start = time.perf_counter()
    started = datetime.datetime.now().astimezone().isoformat()
    messages = []

    def notify(message):
        if managed:
            print(message, file=live_log, flush=True)
        else:
            messages.append(message)
        log(message)

    atomic_json(inputs / _PROFILE_FILE, PROFILE)
    linear, ls = single(record, results, True, dt, factor, notify, record_data=record_data)
    nonlinear, ns = single(record, results, False, dt, factor, notify, record_data=record_data)
    for path in (inputs / _PROFILE_FILE, *(results / name for name in _CASE_FILES)):
        if not require_unlinked_export_path(path).is_file():
            raise FileNotFoundError(f'Missing demo case output: {path.name}')
    with ExitStack() as stack:
        if managed:
            _, comparison = stack.enter_context(stage_new_report_bundle(out / '05_COMPARISONS', (_COMPARISON_FILE,)))
            _, figures = stack.enter_context(stage_new_report_bundle(out / '04_FIGURES', _FIGURE_FILES))
        else:
            _, comparison = stack.enter_context(stage_new_report_bundle(out, _SUITE_FILES))
            figures = comparison
        fig = figure(linear, nonlinear)
        fig.savefig(figures / _FIGURE_FILES[0], dpi=160)
        fig.savefig(figures / _FIGURE_FILES[1])
        result = dict(scope=PROFILE['status'], started=started,
                      finished=datetime.datetime.now().astimezone().isoformat(),
                      elapsed_s=time.perf_counter()-start, linear=ls, nonlinear=ns)
        elapsed = f'Elapsed: {result["elapsed_s"]:.3f} s'
        if managed:
            print(elapsed, file=live_log, flush=True)
        else:
            (comparison / _LOG_FILE).write_text('\n'.join(messages) + f'\n{elapsed}\n', encoding='utf-8')
        atomic_json(comparison / _COMPARISON_FILE, result)
    return result


def run_managed_suite(record, output_root, dt=.0025, factor=1., log=print):
    """Publish a portal comparison using the shared diagnostics layout.

    [REF docs/source/components/nonlinear_time_history/literature_demo.py.md]
    """
    from components.inputs.output_contract import create_case_run, record_case_status
    from components.inputs.output_layout import existing_export_root
    from components.shared.file_hashing import sha256_file

    owner = existing_export_root(_demo_output_folder(output_root))
    run = create_case_run(owner, 'SOFTWARE_DIAGNOSTICS', _MANAGED_CASE, state='SOURCE_ONLY',
                          source_script_sha256=sha256_file(_source_script()))
    record_case_status(run, 'RUNNING', message='Running the isolated literature portal benchmark.')
    log_path = run / '01_LOGS' / _LOG_FILE
    try:
        with log_path.open('x', encoding='utf-8') as stream:
            try:
                log(f'Portal diagnostics run: {run}')
                _execute_suite(record, run, dt, factor, log, live_log=stream)
            except (Exception, KeyboardInterrupt):
                traceback.print_exc(file=stream)
                raise
    except KeyboardInterrupt:
        record_case_status(run, 'INTERRUPTED', message=f'Portal interrupted. See {_LOG_FILE}.')
        raise
    except Exception:
        record_case_status(run, 'FAILED', message=f'Portal failed. See {_LOG_FILE}.')
        raise
    record_case_status(run, 'COMPLETED_SOLVER_ONLY', message='Both teaching histories and the comparison were saved.')
    return run


if __name__=='__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--record', required=True)
    output = parser.add_mutually_exclusive_group(required=True)
    output.add_argument('--output-root', type=Path, help='Existing owner for a standard diagnostics run')
    output.add_argument('--out', help='Fresh directory for the legacy flat output')
    parser.add_argument('--dt', type=float, default=.0025)
    parser.add_argument('--factor', type=float, default=1.)
    args = parser.parse_args()
    if args.output_root is not None:
        run = run_managed_suite(args.record, args.output_root, args.dt, args.factor)
        print(json.dumps({'run_dir': str(run)}))
    else:
        print(json.dumps(run_suite(args.record, args.out, args.dt, args.factor), indent=2))

