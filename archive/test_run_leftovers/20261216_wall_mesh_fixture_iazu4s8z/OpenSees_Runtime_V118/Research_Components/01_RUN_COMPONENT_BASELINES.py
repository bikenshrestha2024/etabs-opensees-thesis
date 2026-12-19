"""Run isolated component baselines. This does not run or approve a building model."""
from pathlib import Path
import argparse,subprocess,sys,json,datetime
ROOT=Path(__file__).resolve().parent
def implementation_root():
 """Use the current repository implementation; retain standalone bundle support.
 [REF docs/programs/08_COMPONENT_RESULTS.md]
 """
 parent=ROOT.parent
 if (parent/'14_COMPONENT_RESULTS.py').is_file():
  if not (parent/'components/validation/parameter_studies.py').is_file():
   raise FileNotFoundError('Canonical parameter-study implementation missing')
  return parent
 return ROOT

if __name__=='__main__':
 owner=implementation_root()
 if owner!=ROOT:
  sys.path[:]=[entry for entry in sys.path if Path(entry).resolve()!=ROOT]
 sys.path.insert(0,str(owner))
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--no-gui',action='store_true')
 destination=parser.add_mutually_exclusive_group()
 destination.add_argument('--output',type=Path,help='Fresh component run directory in the legacy layout')
 destination.add_argument('--project',type=Path,help='Existing export for a managed component run')
 args=parser.parse_args()
 if owner!=ROOT and args.output is None:
  from components.validation.component_baselines import create_component_run, run_component_baselines
  run_dir=create_component_run(args.project)
  out=run_dir/'02_RESULTS';print('Results:',out,flush=True)
  results=run_component_baselines(run_dir)
 else:
  if args.project is not None:parser.error('--project requires the complete thesis checkout')
  out=args.output.expanduser().absolute() if args.output is not None else ROOT/'results'/datetime.datetime.now().strftime('Components_%Y%m%d_%H%M%S_%f')
  out.mkdir(parents=True,exist_ok=False)
  results={}
  for model in ('Concrete01','Concrete02','ConcreteCM','Steel02','SteelMPF','FVD','BRB','SFI_MVLEM_3D'):
   print('[START]',model,flush=True)
   run=subprocess.run([sys.executable,'-u','-m','components.validation.parameter_studies',str(ROOT/'cards'/(model+'.json')),str(out/model)],cwd=owner,capture_output=True,text=True,encoding='utf8',errors='replace')
   (out/(model+'.log')).write_text(run.stdout+run.stderr,encoding='utf8');results[model]=dict(exit_code=run.returncode,output=str(out/model));print('[COMPLETE]' if not run.returncode else '[FAILED]',model,flush=True)
  pending=out/'Run_Summary.json.partial'
  pending.write_text(json.dumps(results,indent=2),encoding='utf-8');pending.rename(out/'Run_Summary.json');print('Results:',out)

 if not args.no_gui:
  from components.validation.research_results_gui import main
  main(out)
 raise SystemExit(2 if any(item['exit_code']!=0 or item.get('status')=='FAILED' for item in results.values()) else 0)
