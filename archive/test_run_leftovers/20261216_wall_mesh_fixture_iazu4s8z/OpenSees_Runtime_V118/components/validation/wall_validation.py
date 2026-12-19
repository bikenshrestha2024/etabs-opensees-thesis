"""Wall validation workbench. Numerical verification is distinct from experiment validation.
Run in a separate process: OpenSees wipe() destroys the current domain.
"""
from pathlib import Path
import argparse, ast, csv, hashlib, json, math, sys, time
from datetime import datetime
ROOT=Path(__file__).resolve().parents[2]
WALL_CASE = 'WALL_VALIDATION'
ROUTES = ('both', 'kolozvari2023', 'lu2015')
SOURCES={
 'kolozvari2023':{'doi':'https://doi.org/10.1016/j.engstruct.2023.116700','documentation':'https://kkolozvari.github.io/E-SFI-MVLEM-3D/','specimens':['SD-06-00','SD-06-45'],'status':'PENDING_EXPERIMENTAL_REPRODUCTION','note':'Author documentation has response figures, not a complete machine-readable specimen/data package. PEER 2015 material card is NOT these specimens.'},
 'lu2015':{'doi':'https://doi.org/10.1016/j.finel.2015.01.006','documentation':'https://openseespydoc.readthedocs.io/en/latest/src/RCshearwall.html','repository':'https://github.com/zhuminjie/OpenSeesPyDoc/tree/master/pyExamples','note':'Published OpenSeesPy conversion with boundary reinforcement, N-m units. Not the project core.'},
 'regularization':{'url':'https://peer.berkeley.edu/sites/default/files/publications/peer_2024_11_final.pdf','note':'Stokley and Lowes: flexure-controlled walls; review mesh and softening regularization before transfer.'}}
CHECKS={
 'formulation_and_native_commands':'Native creation and actual solver return codes',
 'units_and_density':'Stress/force/length/mass conversion; self-weight counted once',
 'material_monotonic_and_cyclic':'Concrete tension/compression, steel reversal, FSAM panel response',
 'axial_equilibrium':'Applied gravity versus support reaction',
 'rigid_body_and_orientation':'Rigid translation/rotation, local axes and reversed panel ordering',
 'elastic_bending_and_shear':'Independent analytical patch tests and deformation partition',
 'cyclic_experiment':'Signed envelope, unloading/reloading, pinching, residual displacement, energy per cycle',
 'mesh_objectivity':'Mesh and macro-fiber refinement with fracture-energy regularization',
 'biaxial_and_torsion':'Nonplanar shared corners, 0/45/90 degree loading and torsion',
 'openings_and_coupling':'Actual openings, coupling members and corner connectivity',
 'out_of_plane_and_instability':'Out-of-plane bending/buckling and geometric nonlinearity applicability',
 'dynamic_convergence':'Time-step refinement, convergence recovery, mass and damping sensitivity',
 'independent_validation':'Different specimen than calibration; applicable axial-load/aspect/detail range',
 'building_transfer':'Actual unconfined core reinforcement/materials and gravity/modal checks'}

def write_csv(path,rows):
 """Write rows to a CSV file. [REF docs/source/components/validation/wall_validation.py.md (software rule; no external source)]"""
 if not rows:return
 with Path(path).open('w',newline='',encoding='utf-8-sig') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def analysis(o,step):
 """Configure an OpenSees static analysis with load control. [REF OpenSees static analysis commands (constraints/numberer/system/test/algorithm/integrator)]"""
 o.constraints('Transformation');o.numberer('RCM');o.system('UmfPack')
 o.test('NormDispIncr',1e-9,80);o.algorithm('Newton');o.integrator('LoadControl',step);o.analysis('Static')

def _finite_response(value, label):
 """Reject nonfinite native response before it enters accepted history."""
 if not math.isfinite(value):
  raise ValueError('Nonfinite wall diagnostic response: '+label)
 return value


def _append_response(out, filename, rows, displacement, shear):
 """Retain earlier finite rows, never append a nonfinite native sample."""
 try:
  row=dict(displacement_m=_finite_response(displacement,'displacement_m'),
           base_shear_kN=_finite_response(shear,'base_shear_kN'))
 except ValueError:
  write_csv(out/filename,rows)
  raise
 rows.append(row)


def esfi(out,element='E_SFI_MVLEM_3D'):
 """PEER-2015-material numerical smoke test of the 2023 element, NOT SD-06 validation. [REF R02 Kolozvari 2023 E-SFI-MVLEM-3D; R01 PEER 2015/12 materials (numerical smoke test, not SD-06 validation)]"""
 import openseespy.opensees as o
 from Define_Section_V109 import define_wall_reference_materials
 o.wipe();o.model('basic','-ndm',3,'-ndf',6)
 for tag,xyz in [(1,(0,0,0)),(2,(1.2,0,0)),(3,(1.2,0,.3)),(4,(0,0,.3))]:o.node(tag,*xyz)
 for n in (1,2):o.fix(n,1,1,1,1,1,1)
 for n in (3,4):o.fix(n,0,1,0,1,0,1);o.mass(n,10,10,10,0,0,0)
 define_wall_reference_materials(o,'kN-m')
 o.element(element,1,1,2,3,4,5,'-thick',*[.15]*5,'-width',*[.24]*5,'-mat',*[906]*5,'-CoR',.4,'-ThickMod',.63,'-Poisson',.25,'-Density',0.)
 o.timeSeries('Linear',1);o.pattern('Plain',1,1)
 for n in (3,4):o.load(n,0,0,-300,0,0,0)
 analysis(o,.1);code=o.analyze(10);o.reactions();reaction=sum(o.nodeReaction(n,3) for n in (1,2))
 if code:raise RuntimeError(element+' gravity failed: '+str(code))
 _finite_response(reaction,'gravity reaction')
 o.loadConst('-time',0);o.wipeAnalysis()
 o.timeSeries('Path',2,'-dt',.005,'-values',*[.01*math.sin(i*.1) for i in range(101)])
 o.pattern('UniformExcitation',2,1,'-accel',2)
 o.constraints('Plain');o.numberer('RCM');o.system('UmfPack');o.test('NormDispIncr',1e-9,40);o.algorithm('Newton');o.integrator('Newmark',.5,.25);o.analysis('Transient')
 rows=[]
 for i in range(10):
  if o.analyze(1,.005):
   write_csv(out/'esfi_numerical_history.csv',rows)
   raise RuntimeError(element+' transient increment did not converge; partial finite rows retained')
  o.reactions()
  _append_response(out,'esfi_numerical_history.csv',rows,o.nodeDisp(3,1),-sum(o.nodeReaction(n,1) for n in (1,2)))
 write_csv(out/'esfi_numerical_history.csv',rows)
 o.wipe()
 return {'status':'NUMERICAL_SMOKE_COMPLETED','gravity_relative_error':abs(reaction-600)/600,'history_rows':len(rows),'material_scope':'PEER 2015 RW-A15-P10-S78 web card; not Kolozvari 2023 SD-06 or project calibration','boundary_scope':'Single restrained patch; not a core corner/biaxial benchmark','loading':'0.05 s low-amplitude synthetic acceleration in m/s2; not earthquake validation'}

def _read_lu_sources(*names):
 """Read the registered specimen bytes before use.

 CRLF checkouts are matched against the LF digest. Callers receive the
 original bytes for parsing and exact run fingerprints.
 [REF docs/source/components/validation/wall_validation.py.md]
 """
 source_dir=ROOT/'wall_validation_sources'
 manifest_bytes=(source_dir/'SOURCE_MANIFEST.json').read_bytes()
 records=json.loads(manifest_bytes.decode('utf-8-sig'))
 if not isinstance(records,list) or not all(isinstance(row,dict) for row in records):
  raise ValueError('Lu source manifest requires an array of records')
 sources={}
 for name in names:
  matches=[row for row in records if row.get('file')==name]
  if len(matches)!=1:
   raise ValueError('Lu source manifest requires exactly one record for '+name)
  raw=(source_dir/name).read_bytes()
  digest=hashlib.sha256(raw.replace(b'\r\n',b'\n')).hexdigest()
  if digest!=matches[0].get('checkout_lf_sha256'):
   raise ValueError('Lu specimen checkout SHA-256 mismatch: '+name)
  sources[name]=raw
 return sources,hashlib.sha256(manifest_bytes).hexdigest()


def lu(out,full=False):
 """Run checked official model construction; replace unchecked original solver loop. [REF components/validation/wall_validation.py SOURCES lu2015 (Lu 2015 doi:10.1016/j.finel.2015.01.006; OpenSeesPyDoc RCshearwall)]"""
 model_name='RCshearwall.py'
 protocol_name='RCshearwall_Load_input.txt'
 names=(model_name,protocol_name) if full else (model_name,)
 sources,manifest_sha256=_read_lu_sources(*names)
 source=ROOT/'wall_validation_sources'/model_name
 source_bytes=sources[model_name]
 tree=ast.parse(source_bytes.decode('utf-8-sig'))
 targets=[.0001,-.0001,0.]
 protocol_sha256=None
 if full:
  protocol_bytes=sources[protocol_name]
  targets=[float(x) for x in protocol_bytes.decode('utf-8-sig').split()]
  protocol_sha256=hashlib.sha256(protocol_bytes).hexdigest()
 if not targets or not all(math.isfinite(target) for target in targets):
  raise ValueError('Lu protocol requires nonempty finite displacement targets')
 import openseespy.opensees as o
 allowed={'wipe','model','nDMaterial','uniaxialMaterial','section','node','element','fixY'}
 # Only execute literal model-definition calls; no imports, file writes, plotting or original unchecked analyses.
 env={name:getattr(o,name) for name in allowed};env['ShellType']='ShellNLDKGQ'
 for node in tree.body:
  if isinstance(node,ast.Expr) and isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Name) and node.value.func.id in allowed:
   exec(compile(ast.Module(body=[node],type_ignores=[]),str(source),'exec'),{'__builtins__':{}},env)
 o.timeSeries('Linear',1);o.pattern('Plain',1,1);o.load(53,0,-246000,0,0,0,0)
 analysis(o,.1);o.test('NormDispIncr',1e-4,200);o.algorithm('BFGS','-count',100);code=o.analyze(10);o.reactions();reaction=sum(o.nodeReaction(n,2) for n in range(1,6))
 if code:raise RuntimeError('Lu specimen gravity failed: '+str(code))
 _finite_response(reaction,'gravity reaction')
 o.loadConst('-time',0);o.wipeAnalysis();o.timeSeries('Linear',2);o.pattern('Plain',2,2);o.load(53,1,0,0,0,0,0)
 o.constraints('Penalty',1e20,1e20);o.numberer('RCM');o.system('BandGeneral');o.test('NormDispIncr',1e-5,1000);o.algorithm('KrylovNewton');o.integrator('DisplacementControl',53,1,1e-5);o.analysis('Static')
 rows=[dict(displacement_m=_finite_response(o.nodeDisp(53,1),'initial displacement_m'),base_shear_kN=0.)]
 for target in targets:
  for _ in range(10000):
   remaining=target-o.nodeDisp(53,1)
   if abs(remaining)<1e-10:break
   o.integrator('DisplacementControl',53,1,math.copysign(min(abs(remaining),1e-5),remaining))
   if o.analyze(1):
    write_csv(out/'lu_numerical_history.csv',rows)
    raise RuntimeError('Lu cyclic increment failed at '+str(o.nodeDisp(53,1))+' m; partial converged rows retained')
   o.reactions()
   _append_response(out,'lu_numerical_history.csv',rows,o.nodeDisp(53,1),-sum(o.nodeReaction(n,1) for n in range(1,6))/1000)
  else:
   # The last permitted successful step can itself reach the target.
   if abs(target-rows[-1]['displacement_m'])>=1e-10:
    write_csv(out/'lu_numerical_history.csv',rows)
    raise RuntimeError('Target step bound exceeded; partial finite rows retained')
 write_csv(out/'lu_numerical_history.csv',rows);o.wipe()
 return {'status':'CYCLIC_RUN_COMPLETED' if full else 'NUMERICAL_SMOKE_COMPLETED','gravity_relative_error':abs(reaction-246000)/246000,'history_rows':len(rows),'experimental_validation':'NOT_ACCEPTED: needs protocol alignment, metric review and independent validation','native_units':'N,m,s; outputs converted to kN,m','source_sha256':hashlib.sha256(source_bytes).hexdigest(),'protocol_sha256':protocol_sha256,'source_manifest_sha256':manifest_sha256,'boundary_scope':'Official specimen includes special boundary reinforcement. Do not copy into unconfined core.'}

def compare(reference,simulation,out):
 """Compare signed peaks/whole-path work without unsafe cyclic displacement interpolation. [REF components/validation/wall_validation.py CHECKS cyclic_experiment (signed peaks and work; no external source)]"""
 def read(p):
  with Path(p).open(encoding='utf-8-sig') as f:r=list(csv.DictReader(f))
  data=[(float(x['displacement_m']),float(x['base_shear_kN'])) for x in r]
  if len(data)<2 or not all(math.isfinite(v) for row in data for v in row):raise ValueError('At least two finite samples required')
  return data
 a,b=read(reference),read(simulation)
 def metrics(r):return dict(positive_peak_kN=max(y for x,y in r),negative_peak_kN=min(y for x,y in r),net_path_work_kNm=sum(.5*(r[i][1]+r[i-1][1])*(r[i][0]-r[i-1][0]) for i in range(1,len(r))),final_displacement_m=r[-1][0],max_displacement_m=max(x for x,y in r),min_displacement_m=min(x for x,y in r))
 result={'reference':metrics(a),'simulation':metrics(b),'status':'METRICS_ONLY_NO_ACCEPTANCE','note':'Whole-path signed work is not dissipated cycle energy unless the path closes. Match protocol, sign, range and cycles before judging errors. No universal tolerance assumed.'}
 from components.inputs.output_contract import refuse_source_overwrite
 target=Path(out)/'comparison.json'
 refuse_source_overwrite(target,(reference,simulation))
 payload=json.dumps(result,indent=2,allow_nan=False)
 with target.open('x',encoding='utf-8') as stream:
  stream.write(payload)
 return result

def new_run_directory(root):
 """Allocate an isolated local diagnostic run under the historical output root.

 [REF docs/source/components/validation/wall_validation.py.md]
 """
 from tempfile import mkdtemp
 from components.inputs.export_mirror import require_unlinked_export_path
 parent=require_unlinked_export_path(Path(root)/'RUNS')
 parent.mkdir(parents=True,exist_ok=True)
 return Path(mkdtemp(prefix='Run_',dir=parent))

def _lu_plot_reference():
 """Read the published two-column mm/kN curve for the optional visual overlay."""
 name='RCshearwall_TestOutput.txt'
 sources,manifest_sha256=_read_lu_sources(name)
 raw=sources[name]
 values=[tuple(map(float,line.split())) for line in raw.decode('utf-8-sig').splitlines() if line.strip()]
 if len(values)<2 or any(len(row)!=2 or not all(map(math.isfinite,row)) for row in values):
  raise ValueError('Lu plot reference requires at least two finite displacement/shear pairs')
 return values,hashlib.sha256(raw).hexdigest(),manifest_sha256

def run(out,route='both',full=False,*,figure_dir=None):
 """Run the selected wall validation routes and write the report files. [REF components/validation/wall_validation.py SOURCES and CHECKS (R01/R02 wall benchmarks; numerical verification only)]"""
 from components.inputs.export_mirror import require_unlinked_export_path
 if route not in ROUTES:
  raise ValueError('Unknown wall validation route: '+str(route))
 out=require_unlinked_export_path(out).resolve()
 out.mkdir(parents=True,exist_ok=True)
 figure=require_unlinked_export_path((out if figure_dir is None else Path(figure_dir))/'wall_diagnostics.png')
 # A wall result directory belongs to exactly one attempt, including failures.
 artifacts=('wall_validation.json','validation_matrix.csv','wall_diagnostics.png',
            'esfi_numerical_history.csv','lu_numerical_history.csv')
 for path in (*(out/name for name in artifacts), figure):
  if path.exists() or path.is_symlink():
   raise FileExistsError('Refusing to overwrite wall-validation evidence: '+str(path))
 # Exclusive creation prevents concurrent callers from sharing a fresh directory.
 with (out/'.wall_validation_run').open('x',encoding='utf8') as stream:
  json.dump({'route':route,'full_lu_cyclic':full},stream)
 start=time.perf_counter()
 report={'started_at':datetime.now().astimezone().isoformat(),'sources':SOURCES,'checks':{k:{'status':'NOT_EVALUATED','required_evidence':v} for k,v in CHECKS.items()},'routes':{},'project_design_approval':False}
 for name,func in [('kolozvari2023',esfi),('lu2015',lambda p:lu(p,full))]:
  if route not in ('both',name):continue
  case_start=time.perf_counter()
  try:report['routes'][name]=func(out)
  except Exception as exc:
   import traceback
   traceback.print_exc()
   report['routes'][name]={'status':'FAILED','error':str(exc)}
  report['routes'][name]['elapsed_s']=time.perf_counter()-case_start
 completed=[value for value in report['routes'].values()
            if value['status'] in ('NUMERICAL_SMOKE_COMPLETED','CYCLIC_RUN_COMPLETED')]
 report['diagnostic_status']='COMPLETED_NUMERICAL_ONLY' if len(completed)==len(report['routes']) else 'FAILED_OR_PARTIAL'
 report['checks']['formulation_and_native_commands']={'status':'PARTIAL' if completed else 'NOT_EVALUATED','required_evidence':'See per-route native run results. Creation/convergence alone is not physical validation.'}
 measured=any('gravity_relative_error' in value for value in completed)
 report['checks']['axial_equilibrium']={'status':'MEASURED_NOT_ACCEPTED' if measured else 'NOT_EVALUATED','required_evidence':'Per-route gravity relative error is reported for completed diagnostics. Set project acceptance criteria separately.'}
 report['elapsed_s']=time.perf_counter()-start
 report['scope']='Numerical diagnostics and validation plan only. Not all checks implemented or passed; project wall remains uncalibrated.'
 reference_values=[]
 if route in ('both','lu2015'):
  try:
   values,reference_sha,manifest_sha=_lu_plot_reference()
   route_manifest_sha=report['routes']['lu2015'].get('source_manifest_sha256')
   if route_manifest_sha is not None and route_manifest_sha!=manifest_sha:
    raise ValueError('Lu source manifest changed before reading the visual overlay')
  except (OSError,ValueError) as exc:
   report['lu_plot_reference']={'status':'UNAVAILABLE','reason':str(exc)}
  else:
   reference_values=values
   report['lu_plot_reference']={'status':'AVAILABLE_FOR_VISUAL_OVERLAY','sha256':reference_sha,
                                'source_manifest_sha256':manifest_sha}
 from components.inputs.output_contract import atomic_json
 atomic_json(out/'wall_validation.json',report)
 write_csv(out/'validation_matrix.csv',[dict(check=k,**v) for k,v in report['checks'].items()])
 import matplotlib;matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 fig,axes=plt.subplots(1,2,figsize=(11,4.5))
 for ax,name,route_key,title in zip(axes,('esfi','lu'),('kolozvari2023','lu2015'),
                                   ('E-SFI: PEER material patch','Lu: official boundary specimen'),strict=True):
  outcome=report['routes'].get(route_key)
  if outcome is None:
   ax.set_title(title+'\nNot run')
   ax.set_axis_off()
   continue
  failed=outcome['status']=='FAILED'
  f=out/(name+'_numerical_history.csv')
  if f.exists():
   with f.open(encoding='utf-8-sig') as s:rows=list(csv.DictReader(s))
   label=f'Partial numerical response ({len(rows)} samples)' if failed else 'Numerical response'
   ax.plot([1000*float(r['displacement_m']) for r in rows],[float(r['base_shear_kN']) for r in rows],label=label)
  elif failed:
   ax.text(.03,.87,'No saved numerical history',transform=ax.transAxes,va='top')
  if name=='lu' and reference_values:
   x,y=zip(*reference_values)
   ax.plot(x,y,color='gray',alpha=.6,label='Published test, mm/kN')
  elif name=='lu' and report.get('lu_plot_reference',{}).get('status')=='UNAVAILABLE':
   ax.text(.03,.97,'Published reference unavailable',transform=ax.transAxes,va='top')
  if ax.lines:ax.legend()
  if failed:title+='\nFailed — see route report'
  ax.set(title=title,xlabel='Displacement (mm)',ylabel='Base shear (kN)');ax.grid()
 try:
  fig.tight_layout();fig.savefig(figure,dpi=140)
 finally:
  plt.close(fig)
 print(json.dumps(report['routes'],indent=2),flush=True);return report

def create_wall_run(project=None):
 """Allocate a managed validation case. [REF docs/source/components/validation/wall_validation.py.md]"""
 from components.inputs.output_contract import create_case_run
 from components.inputs.output_layout import existing_export_root

 owner = existing_export_root(project if project is not None else ROOT)
 return create_case_run(owner, 'SOFTWARE_DIAGNOSTICS', WALL_CASE, state='SOURCE_ONLY')


def _wall_case(run_dir):
 from components.inputs.output_contract import inspect_case_manifest

 case = inspect_case_manifest(run_dir, expected_stage='SOFTWARE_DIAGNOSTICS')
 if not case['valid'] or case['case_id'] != WALL_CASE or case['state'] != 'SOURCE_ONLY':
  raise ValueError('Select a managed wall-validation run')
 return case


def run_managed(run_dir, route='both', full=False):
 """Run the worker in a fresh case. [REF docs/source/components/validation/wall_validation.py.md]"""
 from components.inputs.export_mirror import require_unlinked_export_path
 from components.inputs.output_contract import record_case_status

 if route not in ROUTES:
  raise ValueError('Unknown wall validation route: ' + str(route))
 run_dir = require_unlinked_export_path(run_dir)
 if _wall_case(run_dir)['solver_status'] != 'CREATED':
  raise ValueError('Select a fresh wall-validation run')
 (run_dir / '01_LOGS' / '.worker_started').touch(exist_ok=False)
 record_case_status(run_dir, 'RUNNING')
 try:
  report = run(run_dir / '02_RESULTS', route, full, figure_dir=run_dir / '04_FIGURES')
 except KeyboardInterrupt:
  record_case_status(run_dir, 'INTERRUPTED', message='Inspect the native log.')
  raise
 except Exception:
  record_case_status(run_dir, 'FAILED', message='Inspect the native log.')
  raise
 status = 'COMPLETED_SOLVER_ONLY' if report['diagnostic_status'] == 'COMPLETED_NUMERICAL_ONLY' else 'FAILED'
 record_case_status(run_dir, status, message='See the per-route wall_validation.json report.')
 return report


def start_wall_worker(run_dir, route, full):
 """Start the child and retain native output. [REF docs/source/components/validation/wall_validation.py.md]"""
 import subprocess

 from components.inputs.export_mirror import require_unlinked_export_path
 from components.inputs.output_contract import record_case_status

 run_dir = require_unlinked_export_path(run_dir)
 if _wall_case(run_dir)['solver_status'] != 'CREATED':
  raise ValueError('Select a fresh wall-validation run')
 command = [sys.executable, '-u', str(Path(__file__).resolve()), '--run-dir', str(run_dir), '--route', route]
 if full:
  command.append('--full-lu-cyclic')
 log = require_unlinked_export_path(run_dir / '01_LOGS' / 'run.log')
 with log.open('x', encoding='utf-8') as stream:
  try:
   return subprocess.Popen(command, stdout=stream, stderr=subprocess.STDOUT,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
  except OSError as exc:
   print(str(exc), file=stream)
   record_case_status(run_dir, 'FAILED', message='Wall worker could not start. Inspect run.log.')
   raise


def finish_wall_worker(run_dir, code):
 """Mark a premature worker exit. [REF docs/source/components/validation/wall_validation.py.md]"""
 from components.inputs.output_contract import record_case_status

 status = _wall_case(run_dir)['solver_status']
 if status in ('CREATED', 'RUNNING'):
  record_case_status(run_dir, 'FAILED', message=f'Worker exited with code {code} before finalizing the case.')
 return code if code or status == 'COMPLETED_SOLVER_ONLY' else 1


def main(argv=None):
 """Run selected wall diagnostics. [REF docs/source/components/validation/wall_validation.py.md]"""
 parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
 output = parser.add_mutually_exclusive_group()
 output.add_argument('--output', help='Fresh flat output directory for compatibility')
 output.add_argument('--project', help='Existing owner for a managed wall case (default: this checkout)')
 output.add_argument('--run-dir', help=argparse.SUPPRESS)
 parser.add_argument('--route', choices=ROUTES, default='both')
 parser.add_argument('--full-lu-cyclic', action='store_true')
 args = parser.parse_args(argv)
 if args.output:
  report = run(args.output, args.route, args.full_lu_cyclic)
 elif args.run_dir:
  report = run_managed(args.run_dir, args.route, args.full_lu_cyclic)
 else:
  run_dir = create_wall_run(args.project)
  print(f'Wall diagnostics: {run_dir}', flush=True)
  worker = start_wall_worker(run_dir, args.route, args.full_lu_cyclic)
  return finish_wall_worker(run_dir, worker.wait())
 return 0 if report['diagnostic_status'] == 'COMPLETED_NUMERICAL_ONLY' else 1


if __name__=='__main__':
 sys.path.insert(0,str(ROOT))
 sys.exit(main())
