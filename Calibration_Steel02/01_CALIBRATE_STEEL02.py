"""Reproducible specimen-specific deterministic Steel02 calibration; not project approval."""
from pathlib import Path
import json,csv,time,hashlib,datetime
import numpy as np
from scipy.optimize import least_squares
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
ROOT=Path(__file__).resolve().parent

def load_coupon(data_dir):
 """Read the pinned coupon histories and verify their declared Git blob identities.

 [REF Calibration_Steel02/data/provenance.json]
 Permit only CRLF checkout conversion that reconstructs the declared blob.
 """
 data_dir=Path(data_dir)
 sources=json.loads((data_dir/'provenance.json').read_text(encoding='utf-8-sig'))
 verified={}
 for name in ('stress.1.coords','calDataField.csv','matTestAllParamsReadStrain.tcl'):
  raw=(data_dir/name).read_bytes();expected=sources[name]['git_blob_sha']
  def blob_sha(content):return hashlib.sha1(f'blob {len(content)}\0'.encode('ascii')+content).hexdigest()
  canonical=raw if blob_sha(raw)==expected else raw.replace(b'\r\n',b'\n')
  if blob_sha(canonical)!=expected:raise ValueError('Coupon source fingerprint mismatch: '+name)
  verified[name]=canonical
 def numeric(name):
  values=np.array([float(token) for token in verified[name].decode('utf-8').replace(',',' ').split()])
  if len(values)!=342 or not np.isfinite(values).all():raise ValueError('Expected 342 finite coupon samples: '+name)
  return values
 return numeric('stress.1.coords'),numeric('calDataField.csv'),sources

def predict(p,strains):
 """Run one ordered Steel02 history in an isolated native domain, stress MPa.
 [REF Calibration_Steel02/data/matTestAllParamsReadStrain.tcl]
 """
 import openseespy.opensees as ops
 fy,E,b,cr1,cr2,a1,a3=p
 if not np.isfinite(p).all() or not len(strains) or not np.isfinite(strains).all():
  raise ValueError('Finite parameters and nonempty finite strain history required')
 ops.wipe()
 try:
  ops.uniaxialMaterial('Steel02',1,fy,E,b,20.,cr1,cr2,a1,1.,a3,1.,0.)
  ops.testUniaxialMaterial(1);ops.setStrain(0.)
  result=[]
  for i,e in enumerate(strains):
   ops.setStrain(float(e));value=ops.getStress()
   if not np.isfinite(value):raise ValueError('Nonfinite native stress at sample '+str(i))
   result.append(value)
  return np.asarray(result)
 finally:ops.wipe()

def metrics(pred,obs):
 """Return finite stress residual metrics for equal nonempty arrays (MPa).
 [REF Calibration_Steel02/README.md]
 """
 pred=np.asarray(pred);obs=np.asarray(obs)
 if pred.ndim!=1 or pred.shape!=obs.shape or not pred.size or not (np.isfinite(pred).all() and np.isfinite(obs).all()):
  raise ValueError('Metrics require equal nonempty finite one-dimensional histories')
 r=pred-obs
 return dict(RMSE_MPa=float(np.sqrt(np.mean(r*r))),MAE_MPa=float(np.mean(abs(r))),max_absolute_error_MPa=float(max(abs(r))),n=len(r))

def fit_coupon(strain,stress):
 """Fit the ordered training prefix; replay the whole history only after fitting.
 [REF Calibration_Steel02/README.md; data/matTestAllParamsReadStrain.tcl]
 Bounds, scaling, starts and tolerances are the existing repository choices,
 not published universal properties. Native stress has no future-strain input.
 """
 strain=np.asarray(strain);stress=np.asarray(stress)
 if strain.shape!=(342,) or stress.shape!=(342,) or not (np.isfinite(strain).all() and np.isfinite(stress).all()):
  raise ValueError('Expected 342 finite ordered strain/stress samples')
 n=int(len(strain)*.75);low=np.array([300,150000,0,.001,.001,0,0]);high=np.array([700,250000,.2,.999,.2,.1,.1]);scale=np.array([500,200000,.02,1,.15,.02,.02]);initial=np.array([500,200000,.01,.925,.15,.01,.01]);fits=[];attempts=[]
 training_strain=strain[:n];training_stress=stress[:n]
 for b in [.01,.03]:
  x=initial.copy();x[2]=b
  fit=least_squares(lambda z:(predict(z*scale,training_strain)-training_stress)/500,x/scale,bounds=(low/scale,high/scale),max_nfev=1200,ftol=1e-9,xtol=1e-9,gtol=1e-9)
  valid=bool(fit.success and np.isfinite(fit.cost) and np.isfinite(fit.x).all())
  attempts.append(dict(initial_b=b,success=bool(fit.success),eligible=valid,cost=float(fit.cost) if np.isfinite(fit.cost) else None,nfev=int(fit.nfev),message=str(fit.message)))
  if valid:fits.append(fit)
  print('fit',fit.cost,fit.nfev,'eligible',valid,flush=True)
 if not fits:raise RuntimeError('No successful finite Steel02 optimizer result: '+json.dumps(attempts))
 fit=min(fits,key=lambda f:f.cost);params=fit.x*scale;pred=predict(params,strain)
 return params,pred,fit,n,attempts

def reserve_output(output=None):
 """Reserve a fresh run; the GUI may already own its single log file.
 [REF Calibration_Steel02/README.md] Never overwrite bundled evidence.
 """
 from components.inputs.output_layout import material_lab_destination
 from components.inputs.output_contract import reserve_fresh_calibration_directory
 out=Path(output) if output else material_lab_destination(None,'steel02_calibration',repository_root=ROOT.parent)/datetime.datetime.now().strftime('Run_%Y%m%d_%H%M%S_%f')
 return reserve_fresh_calibration_directory(out,allowed_logs=('Calibration_Run.log',))

def run(output=None):
 """Calibrate the bundled source and publish a new result, never approve a project.
 [REF Calibration_Steel02/README.md]
 """
 start=time.perf_counter();strain,stress,sources=load_coupon(ROOT/'data')
 out=reserve_output(output)
 params,pred,fit,n,attempts=fit_coupon(strain,stress)
 keys=['Fy_MPa','E_MPa','b','cR1','cR2','a1','a3'];card=dict(model='Steel02',specimen='SimCenter qfem-0019 published single coupon',status='EXPERIMENTAL DATA FIT - PROJECT TRANSFER NOT APPROVED',parameters=dict(zip(keys,map(float,params))),fixed_parameters=dict(R0=20.,a2=1.,a4=1.,sigInit=0.),training=metrics(pred[:n],stress[:n]),withheld_tail=metrics(pred[n:],stress[n:]),full_history=metrics(pred,stress),training_samples=n,withheld_samples=len(strain)-n,validation_scope='Withheld temporal tail of SAME coupon, conditioned on prior loading. Not independent specimen validation. No Fe415/Fe500/Fe550 grade equivalence established.',optimizer=dict(method='bounded nonlinear least squares, two starts',success=bool(fit.success),message=str(fit.message),nfev=int(fit.nfev),attempts=attempts,training_prefix_only=True),elapsed_s=time.perf_counter()-start,sources=sources,documentation='https://nheri-simcenter.github.io/quoFEM-Documentation/common/user_manual/examples/desktop/qfem-0019/README.html',units='Stress MPa, strain dimensionless; structural stress kN/m2 = MPa * 1000')
 with (out/'Steel02_Comparison.csv').open('w',newline='',encoding='utf-8-sig') as f:
  w=csv.writer(f);w.writerow(['step','strain','measured_MPa','predicted_MPa','residual_MPa','subset'])
  for i,(e,y,z) in enumerate(zip(strain,stress,pred)):w.writerow([i,e,y,z,z-y,'training' if i<n else 'withheld_tail'])
 fig=Figure(figsize=(12,8),layout='constrained');FigureCanvasAgg(fig);a=fig.subplots(2,2)
 a[0,0].plot(strain,stress,label='Measured',color='black');a[0,0].plot(strain,pred,label='Steel02 fitted',alpha=.75);a[0,0].set(xlabel='Strain',ylabel='Stress (MPa)',title='Experimental coupon cyclic response');a[0,0].legend()
 a[0,1].plot(stress,label='Measured');a[0,1].plot(pred,label='Predicted');a[0,1].axvline(n,color='black',ls='--',label='Withheld tail starts');a[0,1].set(xlabel='Ordered sample',ylabel='Stress (MPa)');a[0,1].legend()
 a[1,0].plot(pred-stress);a[1,0].axvline(n,color='black',ls='--');a[1,0].set(xlabel='Ordered sample',ylabel='Residual (MPa)')
 a[1,1].scatter(stress[:n],pred[:n],s=9,label='Training');a[1,1].scatter(stress[n:],pred[n:],s=9,label='Withheld tail');a[1,1].plot([-750,750],[-750,750],'k--');a[1,1].set(xlabel='Measured (MPa)',ylabel='Predicted (MPa)');a[1,1].legend()
 for ax in a.flat:ax.grid(alpha=.2)
 fig.savefig(out/'Steel02_Experimental_Fit.png',dpi=160)
 # Regenerate the application card and workbook at the selected output location.
 from components.validation.grade_cards import simulate
 with (out/'protocol.csv').open('w',newline='') as f:
  w=csv.writer(f);w.writerow(['strain']);w.writerows([[float(e)] for e in strain])
 cp=card['parameters'];fp=card['fixed_parameters'];application=dict(model='Steel02',grade='SimCenter single coupon - calibrated',status=card['status'],parameters=dict(Fy_MPa=cp['Fy_MPa'],E_MPa=cp['E_MPa'],b=cp['b'],R0=fp['R0'],cR1=cp['cR1'],cR2=cp['cR2'],a1=cp['a1'],a2=fp['a2'],a3=cp['a3'],a4=fp['a4']),protocol_csv=str((out/'protocol.csv').resolve()),project_transfer_approved=False)
 (out/'Steel02_Application_Card.json').write_text(json.dumps(application,indent=2),encoding='utf8');simulate(application,out/'Native_Curve_Export')
 # Publish the completion report only after binding all requested exports.
 from components.inputs.output_contract import atomic_json
 from components.validation.steel_calibration_results import (
  REPORT_NAME, RESULT_SCHEMA, calibration_artifact_hashes,
 )
 card['schema']=RESULT_SCHEMA
 card['artifact_sha256']=calibration_artifact_hashes(out)
 atomic_json(out/REPORT_NAME,card)
 print(json.dumps(card,indent=2,allow_nan=False));return card
if __name__=='__main__':
 import argparse,sys
 sys.path.insert(0,str(ROOT.parent))
 parser=argparse.ArgumentParser();parser.add_argument('--output');args=parser.parse_args();run(args.output)
