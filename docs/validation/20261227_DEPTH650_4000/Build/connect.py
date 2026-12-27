"""Local launcher. Review opens the saved report without creating any analysis folders."""
import os,sys,argparse,subprocess,webbrowser
from pathlib import Path
from studios import generate, cases, m, load_case, beam_project
from components.ui.opensees_studio_run_all import saved_results,remember_study,linear_study
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['plan','gui','openseespy','tcl','3d','verify','pin'],nargs='?',default='plan')
    p.add_argument('model',choices=['M'+str(i) for i in range(7)],nargs='?',default='M5')
    args=p.parse_args()
    plan=saved_results(cases)
    if args.action=='plan':
        if not webbrowser.open(plan.as_uri()+'?model='+args.model):raise SystemExit(str(plan))
    elif args.action=='verify':
        linear_study(cases)
        generate(False)
    elif args.action in ('pin','gui'):
        remember_study(cases)
        if linear_study()[0]!=cases:raise ValueError('Incorrect GUI selection')
        print('Saved layouts, main GUI and both Studios',m.name,flush=True)
        if args.action=='gui':subprocess.run([sys.executable,'-B','01_MAIN_GUI.py'],check=True)
    elif args.action=='3d':
        subprocess.run([sys.executable,'-B','-m','components.ui.progress_board',str(cases)],check=True)
    else:
        path=beam_project(load_case(cases/args.model),args.action)
        subprocess.run([sys.executable,'-B','-m','components.ui.opensees_studio',str(path),'--detach'],check=True)
if __name__=='__main__':main()
