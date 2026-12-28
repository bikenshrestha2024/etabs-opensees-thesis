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

def publish_finished():
    """Put every finished run on GitHub while the queue works. A second program ends at once."""
    import subprocess
    with (base/'Build/Publisher.log').open('ab') as log:
        subprocess.Popen([sys.executable,'-u','-B',str(base/'Build/results_archive.py'),'watch'],cwd=Path.cwd(),stdout=log,
                         stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))

def launch(start, *, observer=False):
    if observer and start:
        raise ValueError('The observer cannot start a run.')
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
    win=tk.Tk()
    win.title('OpenSees Studio  |  Depth650   •   M0–M6   •   Damped outrigger NLTHA')
    win.geometry('1320x860')
    if observer:
        win.title('OpenSees Studio  |  Depth650   •   Active time   •   Read-only monitor')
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
    if not start:
        if not observer:
            publish_finished()
        import queue_pace
        from components.ui.studio_hibernate import add_hibernate_button
        toolbar = ttk.Frame(tab)
        toolbar.pack(fill='x')
        if not observer:
            sleep_button = add_hibernate_button(toolbar)
            sleep_button.pack(side='right',padx=6)
            print("Power control:",sleep_button.cget('text'),flush=True)
        else:
            ttk.Label(toolbar,text='Read only  ·  Use the original Studio for controls',foreground='#09576b').pack(side='right')
        display = tk.StringVar(value='Reading the current batch…')
        ttk.Label(toolbar,textvariable=display,foreground='#09576b',wraplength=1080).pack(side='left',anchor='w')
        def update_pace():
            try:
                report = queue_pace.summary(root/'Nonlinear_Queue')
                folder = root/'Nonlinear_Queue'/report['batch']
                counts = report['counts']
                state = read(folder/'Status.json')
                age = time.time() - state['updated']
                text = (f"Quick checks    {counts.get('DONE',0)}/133 complete    ·    "
                        f"{counts.get('RUNNING',0)} running    ·    {counts.get('WAITING',0)} waiting    ·    "
                        f"{counts.get('FAILED',0)} failed")
                if report['status'] != 'RUNNING':
                    text += '    ·    '+report['status']
                    if (folder/'NorthridgeGate.json').is_file():
                        text += '    ·    Full Northridge '+read(folder/'NorthridgeGate.json')['status']
                elif state.get('held') or (folder/'HOLD').exists() or any(r['stage']=='paused' for r in report['active']):
                    text += '    ·    Solver paused'
                elif age > 90:
                    text += '    ·    No recent supervisor update'
                elif 'motion_s_per_hour' in report:
                    text += (f"    ·    {report['motion_s_per_hour']:.1f} s motion/hour"
                             f"    ·    ~{report['transient_days_at_current_pace']:.1f} active days left at this pace")
                else:
                    note = next((r['timing_note'] for r in report['active'] if r.get('timing_note')), 'Measuring pace')
                    text += '    ·    ' + note
                if report['status']=='RUNNING' and (folder/'Parallel.json').is_file():
                    limit = read(folder/'Parallel.json')
                    if limit.get('batch')==folder.name:
                        started = {r['layout'] for r in report['active'] if r['stage'] in ('transient','paused')}
                        started.update(r['layout'] for r in state['jobs'] if r['status']=='DONE')
                        text += f"    ·    {len(started)}/7 layouts started    ·    up to {limit['workers']} if resources allow"
                text += f"    ·    {shutil.disk_usage(root).free/2**30:.1f} GiB free"
                archived = sum(1 for _ in (base/'Build/Published').glob('window_*.json'))
                display.set(text+f'    ·    {archived} windows on GitHub')
            except (ValueError, KeyError, OSError, TypeError) as exc:
                display.set('Quick check timing unavailable — '+str(exc)[:95])
            win.after(30000,update_pace)
        update_pace()
    gui.build_tab(tab,load_case(root/'M0'),lambda:linked,guarded,launch_verified_quick=start,monitor_quick=not start,observer=observer)
    def describe():
        def widgets(frame):
            for child in frame.winfo_children():
                yield child
                yield from widgets(child)
        all_fields=list(widgets(tab))
        table=next(x for x in all_fields if isinstance(x,ttk.Treeview) and 'Case' in x['columns'])
        records=[table.set(i) for i in table.get_children()]
        if not start: print(display.get(),flush=True)
        for row in records:
            if row['Status']=='RUNNING':
                print('Live row',*(row[k] for k in ('Case','Pair','Dir','Time s','Drift X %','Drift Y %','Vx kN','Vy kN','Wall/pier','Hinge rad','Pace','Left h')),flush=True)
        print('Visible rows',len(records),'active',sum(r['Status']=='RUNNING' for r in records),
              'waiting',sum(r['Status'].startswith('WAITING') for r in records),flush=True)
    win.after(1200,describe)
    win.after(7200,describe)
    win.after(12600,describe)
    print('GUI started', 'requested queue' if start else ('observer' if observer else 'monitor'), flush=True)
    win.mainloop()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['stage','start','monitor','observe'])
    args=parser.parse_args()
    if args.action=='stage':stage()
    else:launch(args.action=='start',observer=args.action=='observe')
