"""Stage the current confinement schedule, then open the actual Studio NLTHA form."""
from pathlib import Path
import sys, csv, os, json, time, argparse, shutil, hashlib
sys.path.insert(0,str(Path.cwd()))
from components.model import common_sections
from components.nbc105 import reinforcement_design as bars
from components.nonlinear_time_history import depth650_sections as reinforcement, damped_outrigger as runner
from components.ui import studio_damped_nltha as gui, opensees_studio_inputs as inputs
from components.ui.opensees_studio_case import load_case
from components.ui.studio_device_workflow import _receipt
from components.inputs.output_contract import atomic_json

base=Path(__file__).resolve().parents[1]
root=base/'Cases'
def read(path):
    return json.loads(path.read_bytes())

def stage():
    evidence=[]
    if gui.live_queues(root):
        raise RuntimeError('Queue already active. Leave its inputs unchanged.')
    expected=read(base/'ResearchBasis.json')['model_hashes']
    for name in sorted(expected):
        case=load_case(root/name)
        common_sections.require_current(case.root)
        if not case.can_launch_analyses or case.model_sha256!=expected[name]:
            raise RuntimeError('Invalid model '+name)
        detail=reinforcement.build_design(case,base)
        zones=runner._depth650_boundaries(case,case.payload,detail)
        if len(zones['panels'])!=1150 or len(zones['pier_coverage'])!=225:
            raise ValueError(name+' pier assignments')
        devices=[]
        plan=runner.make_plan(event="Loma Prieta",orientation="XY",level="NONLINEAR_RC",limit_state="ULS",
            peak_window=True,reinforcement="DESIGNED",tolerance=1.e-7,dt_s=.0025)
        if name in ('M2','M4','M6'):
            devices=runner._nominated_quick_devices(case,read(_receipt(case)),plan)
        old=bars.latest_design(case.root,case.model_sha256)
        canonical=json.dumps(detail,separators=(',',':'),allow_nan=False)
        if old is None or read(old)!=json.loads(canonical):
            folder=case.root/'09_SOFTWARE_DIAGNOSTICS'/bars.STATE/str(time.time_ns())
            folder.mkdir(exist_ok=False,parents=True)
            atomic_json(folder/bars.DESIGN,detail)
        saved=bars.latest_design(case.root,case.model_sha256)
        if not saved or read(saved)!=json.loads(canonical):
            raise ValueError('Design did not round trip: '+name)
        if name in ('M0','M2'):
            # Reuse only a modal demand from the very same model and config. The runner
            # validates identities, support, mass and geometry again before installation.
            key=f'ULS_{runner.HINGE_BASIS}_{case.model_sha256[:12]}_{case.config_sha256[:12]}.json'
            src=runner.runs_folder(base/'Smoke/S'/name)/'Coupling_Beam_Demand'/key
            dst=runner.runs_folder(case.root)/'Coupling_Beam_Demand'/key
            if src.is_file() and not dst.exists():
                dst.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(src,dst)
        row=dict(layout=name,model_sha256=case.model_sha256,config_sha256=case.config_sha256,
                 design_sha256=hashlib.sha256(saved.read_bytes()).hexdigest(),beam_spans=len(set(v['beam'] for v in detail['beams'])),
                 column_storeys=len(detail['columns']),piers=len(detail['walls']),boundary_panels=len(zones['panels']),
                 coupling_beams=len(detail['coupling_beams']),brace_count=len(detail['braces']),devices=len(devices),
                 steel_MPa=detail['steel_fy_MPa'],approval=detail['approved'])
        print(name,row['beam_spans'],row['column_storeys'],row['piers'],row['coupling_beams'],row['brace_count'],row['devices'],flush=True)
        evidence.append(row)
    with (base/'Build/InstalledDesigns.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(evidence[0]))
        w.writeheader()
        w.writerows(evidence)

TITLE = 'OpenSees Studio  |  Depth650   •   M0–M6 and trials   •   NLTHA   •   Active time'


def _focus_studio():
    """Repeated Windows shortcuts return to the existing integrated form."""
    if sys.platform != 'win32':
        return False
    import ctypes
    from ctypes import wintypes
    api = ctypes.WinDLL('user32')
    api.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    api.FindWindowW.restype = wintypes.HWND
    handle = api.FindWindowW('TkTopLevel', TITLE)
    if not handle:
        return False
    api.IsIconic.argtypes = api.SetForegroundWindow.argtypes = [wintypes.HWND]
    api.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    if api.IsIconic(handle):
        api.ShowWindow(handle, 9)  # SW_RESTORE
    api.SetForegroundWindow(handle)
    return True


def _publisher_live():
    import psutil
    try:
        marker = read(base/'Build/Publisher.json')
        return abs(psutil.Process(marker['pid']).create_time() - marker['started']) < 1
    except psutil.AccessDenied:
        return True
    except (psutil.NoSuchProcess, OSError, KeyError, TypeError, ValueError):
        return False


def publish_finished():
    """Keep the existing publisher when the user reopens Studio."""
    import subprocess
    with (base/'Build/Publisher.log').open('ab') as log:
        subprocess.Popen([sys.executable,'-u','-B',str(base/'Build/results_archive.py'),'watch'],cwd=Path.cwd(),stdout=log,
                         stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))

def launch(start):
    if _focus_studio():
        return
    if start and gui.live_queues(root):
        start = False
    import tkinter as tk
    from tkinter import ttk,messagebox
    with (base/'Build/InstalledDesigns.csv').open(encoding='utf8') as f:
        rows=list(csv.DictReader(f))
    if [r['layout'] for r in rows]!=[f'M{i}' for i in range(7)]:raise ValueError('Missing layouts')
    linked={}
    for row in rows:
        c=load_case(root/row['layout'])
        if (c.model_sha256!=row['model_sha256'] or c.config_sha256!=row['config_sha256']
            or hashlib.sha256(bars.latest_design(c.root,c.model_sha256).read_bytes()).hexdigest()!=row['design_sha256']):
            raise ValueError('Stale schedule '+row['layout'])
        linked[row['layout']]=dict(root=c.root,identity=inputs._identity(c))
    if _focus_studio():
        return
    win=tk.Tk()
    win.title(TITLE)
    win.geometry('1320x860')
    if not start:
        win.state('zoomed')
    tab=ttk.Frame(win,padding=10)
    tab.pack(fill='both',expand=True)
    def guarded(fn):
        def invoke():
            try:return fn()
            except Exception as exc:messagebox.showerror('OpenSees Studio',str(exc),parent=win)
        return invoke
    ttk.Label(tab,text='Published quick checks   ·   19 intervals × 7 layouts   ·   Fe550 and P36   ·   Proposed dampers for numerical screening only').pack(anchor='w')
    if not start and not _publisher_live():
        publish_finished()
    gui.build_tab(tab,load_case(root/'M0'),lambda:linked,guarded,launch_verified_quick=start,monitor_quick=not start)
    def describe():
        def widgets(frame):
            for child in frame.winfo_children():
                yield child
                yield from widgets(child)
        all_fields=list(widgets(tab))
        table=next(x for x in all_fields if isinstance(x,ttk.Treeview) and 'Case' in x['columns'])
        records=[table.set(i) for i in table.get_children()]
        print(tab.nametowidget("timing.pace").cget("text"),flush=True)
        print("Controls",*[x.cget("text") for x in all_fields if isinstance(x,ttk.Button)
                            and x.cget("text").startswith(("Hibernate","Pause","Resume"))],flush=True)
        for row in records:
            if row['Status']=='RUNNING':
                print('Live row',*(row[k] for k in ('Case','Pair','Dir','Time s','Drift X %','Drift Y %','Vx kN','Vy kN','Wall/pier','Hinge rad','Pace','Left h')),flush=True)
        print('Visible rows',len(records),'active',sum(r['Status']=='RUNNING' for r in records),
              'waiting',sum(r['Status'].startswith('WAITING') for r in records),flush=True)
    win.after(1200,describe)
    win.after(7200,describe)
    win.after(12600,describe)
    print('GUI started', 'requested queue' if start else 'monitor', flush=True)
    win.mainloop()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['stage','start','monitor','observe'])
    args=parser.parse_args()
    if args.action=='stage':stage()
    else:launch(args.action=='start')  # Legacy observe shortcut opens the same form.
