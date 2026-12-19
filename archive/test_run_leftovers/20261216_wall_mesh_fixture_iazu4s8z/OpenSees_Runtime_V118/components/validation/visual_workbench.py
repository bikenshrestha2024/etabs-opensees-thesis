"""Visual workbench launches native tests in a fresh process, never wipes the building domain."""
from pathlib import Path
import csv,json,subprocess,sys,threading,webbrowser
ROOT=Path(__file__).resolve().parents[2]
STEPS='''1. Choose a material/device and read its source and parameter basis. Default coupons are illustrative; the FVD nonlinear example is documented, not your device.
2. Run native numerical diagnostics in a separate process. CSV histories, graphs, parameter cards and elapsed times are retained in a timestamped folder.
3. Concrete01: compare the virgin compression envelope with the independent piecewise equation; inspect unloading and zero tensile strength. No concrete tensile-cracking validation is implied.
4. Steel02: verify initial modulus, then inspect reversals and transition curvature. The default a1/a3=0 excludes isotropic growth; actual cyclic steel tests are required to calibrate it.
5. FVD: inspect displacement/force loops for the documented nonlinear Maxwell example. The alpha=1 auxiliary case checks Fdot+(K/C)F=K*udot against a closed-form solution. Inspect motion-enforcement error and time-step sensitivity; a refined step need not reduce penalty-dominated error.
6. BRB: inspect force-extension converted from the Steel02 core. This assumes uniform yielding length; it is not whole-brace effective stiffness, compression-overstrength, low-cycle fatigue or casing-buckling validation.
7. Walls: open the dedicated wall workbench for E-SFI and Lu routes. Short native diagnostics are not SD-06 experimental reproduction. SFI-MVLEM-3D (2021) and E-SFI-MVLEM-3D (2023) are distinct formulations.
8. Import independent measured CSV data only with matching units, protocol, axes and specimen provenance. Compare the same ordered loading path; do not sort cyclic data by displacement. Metrics have no automatic code acceptance threshold.
9. Review monotonic/cyclic response, mesh/time-step sensitivity, axial-load dependence, energy, fatigue, boundary/corner compatibility and independent specimen validation before building transfer. Nothing here automatically approves nonlinear readiness.'''

def read(path):
 """Read a CSV file into rows of floats. [REF docs/source/components/validation/visual_workbench.py.md (software rule; no external source)]"""
 with Path(path).open(encoding='utf-8-sig') as f:return [{k:float(v) for k,v in r.items()} for r in csv.DictReader(f)]

def reference_metrics(sim, reference):
    """Compare aligned finite response histories without granting acceptance.

    Step IDs must match and increase strictly; x may reverse during cycling.
    Differences and RMSE retain the original x and y units, respectively.
    No resampling, sorting, or experimental acceptance is performed.
    [REF docs/source/components/validation/visual_workbench.py.md (software rule)]
    """
    import math

    if len(sim) != len(reference):
        raise ValueError('Reference must use the same ordered sample count; resampling/alignment needs explicit engineering review.')
    if not sim:
        raise ValueError('Reference and simulation require nonempty histories')
    finite = math.isfinite
    previous = -math.inf
    x_max = y_scale = 0.0
    for a, b in zip(sim, reference):
        step, x, y = a['step'], a['x'], a['y']
        ref_step, ref_x, ref_y = b['step'], b['x'], b['y']
        if not (finite(step) and finite(x) and finite(y)
                and finite(ref_step) and finite(ref_x) and finite(ref_y)):
            raise ValueError('Reference and simulation require finite step,x,y')
        if step != ref_step:
            raise ValueError('Protocol step identifiers differ; do not compare different cyclic branches.')
        if step <= previous:
            raise ValueError('Protocol step identifiers must be strictly increasing')
        previous = step
        dx, dy = abs(x - ref_x), abs(y - ref_y)
        if not (finite(dx) and finite(dy)):
            raise ValueError('Reference comparison has a nonfinite residual')
        if dx > x_max:
            x_max = dx
        if dy > y_scale:
            y_scale = dy
    # Scale before squaring to avoid overflow or underflow of the squared residuals.
    rms = 0.0 if y_scale == 0.0 else y_scale * math.sqrt(
        math.fsum(((a['y'] - b['y']) / y_scale) ** 2
                  for a, b in zip(sim, reference)) / len(sim))
    return dict(status='METRICS_ONLY_NOT_VALIDATED',
                x_max_absolute_difference=x_max, y_RMSE=rms,
                note='Identical row/step IDs are not proof of matching physical protocols. Confirm units, loading, specimen and measurement uncertainties. No universal acceptance tolerance.')

def _read_saved_report(out):
    """Check saved-run metadata and response paths before replacing plots.

    [REF docs/source/components/validation/visual_workbench.py.md (software rule)]
    """
    root = Path(out).resolve()
    report = json.loads((root / 'Validation_Report_V149.json').read_text(encoding='utf8'))
    if not isinstance(report, dict) or not isinstance(report.get('cases'), dict):
        raise ValueError('Saved report must contain a cases object')
    for name in ('Concrete01', 'Steel02', 'FVD', 'BRB'):
        case = report['cases'].get(name)
        if not isinstance(case, dict) or not isinstance(case.get('status'), str) or not case['status'].strip():
            raise ValueError(f'{name}: missing case or status')
        if case['status'] == 'FAILED':
            continue
        for key in ('x_label', 'y_label', 'parameter_basis'):
            if not isinstance(case.get(key), str) or not case[key].strip():
                raise ValueError(f'{name}: missing {key}')
        for key in ('parameters', 'checks'):
            if not isinstance(case.get(key), dict):
                raise ValueError(f'{name}: missing {key} object')
        files = case.get('files')
        if not isinstance(files, list) or not files:
            raise ValueError(f'{name}: missing response files')
        for filename in files:
            if not isinstance(filename, str) or not filename.strip():
                raise ValueError(f'{name}: invalid response filename')
            path = Path(filename)
            resolved = (root / path).resolve()
            if path.is_absolute() or not resolved.is_relative_to(root) or not resolved.is_file():
                raise ValueError(f'{name}: missing or out-of-folder response file: {filename}')
    return report


def _publish_reference_comparison(project, name, report, figure):
    """Save comparison-only evidence in a fresh run. [REF docs/source/components/validation/visual_workbench.py.md]"""
    from components.inputs.output_contract import create_case_run, record_case_status, stage_new_report_bundle
    from components.inputs.output_layout import existing_export_root

    root = existing_export_root(project if project is not None else ROOT)
    run = create_case_run(root, 'SOFTWARE_DIAGNOSTICS', 'MATERIAL_REFERENCE_COMPARISON', state='SOURCE_ONLY')
    png, summary = (name + '_Measured_Comparison.png', name + '_Measured_Comparison.json')
    try:
        with stage_new_report_bundle(run / '05_COMPARISONS', (png, summary),
                                     staging_filenames=('p.png', 'r.json')) as (out, staged):
            figure.savefig(staged / 'p.png', dpi=140)
            # Staging already provides the isolated write path.
            (staged / 'r.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    except Exception:
        record_case_status(run, 'FAILED', message='Material reference comparison publication failed.')
        raise
    record_case_status(run, 'INCOMPLETE', message='Reference metrics saved. Engineering review is pending.')
    return out


def playback(parent,file,xlabel,ylabel,title):
 """Open a window that plays back a recorded response curve. [REF docs/source/components/validation/visual_workbench.py.md (software rule; no external source)]"""
 return _playback_rows(parent,read(file),xlabel,ylabel,title)


def _playback_rows(parent,rows,xlabel,ylabel,title):
 """Display a loaded response without creating a source-side file. [REF docs/source/components/validation/visual_workbench.py.md]"""
 import tkinter as tk
 from tkinter import ttk,filedialog,messagebox
 from matplotlib.figure import Figure
 from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg,NavigationToolbar2Tk
 x=[r['x'] for r in rows];y=[r['y'] for r in rows];win=tk.Toplevel(parent);win.title('Recorded response playback - '+title);win.geometry('1000x700');bar=ttk.Frame(win);bar.pack(fill='x');status=tk.StringVar();ttk.Label(win,text='Recorded material/device response path. Protocol step is not earthquake time unless the CSV includes time_s. No building deformation is implied.',wraplength=950).pack(fill='x');fig=Figure(figsize=(10,6),layout='constrained');ax=fig.add_subplot();ax.plot(x,y,color='lightgray',label='Full recorded path');line,=ax.plot([],[],color='#bb2457',lw=2,label='Playback');dot,=ax.plot([],[],'o',color='#bb2457');ax.set(xlabel=xlabel,ylabel=ylabel,title=title);ax.legend();ax.grid(alpha=.2);canvas=FigureCanvasTkAgg(fig,master=win);canvas.get_tk_widget().pack(fill='both',expand=True);NavigationToolbar2Tk(canvas,win);ttk.Label(win,textvariable=status).pack(fill='x');active={'play':False,'index':0};slider=tk.DoubleVar()
 def show(i):
  i=max(0,min(int(i),len(rows)-1));active['index']=i;line.set_data(x[:i+1],y[:i+1]);dot.set_data([x[i]],[y[i]]);status.set('Sample '+str(i)+' | '+xlabel+'='+format(x[i],'.6g')+' | '+ylabel+'='+format(y[i],'.6g'));canvas.draw_idle()
 def tick():
  if not active['play'] or not win.winfo_exists():return
  i=active['index']+max(1,len(rows)//200)
  if i>=len(rows):active['play']=False;i=len(rows)-1
  slider.set(i);show(i)
  if active['play']:win.after(40,tick)
 def play():
  if active['play']:return
  if active['index']>=len(rows)-1:active['index']=0
  active['play']=True;tick()
 def pause():active['play']=False
 ttk.Button(bar,text='Play recorded path',command=play).pack(side='left');ttk.Button(bar,text='Pause',command=pause).pack(side='left');ttk.Scale(bar,from_=0,to=len(rows)-1,variable=slider,command=lambda v:show(float(v))).pack(side='left',fill='x',expand=True)
 def gif():
  target=filedialog.asksaveasfilename(parent=win,defaultextension='.gif',filetypes=[('GIF','*.gif')])
  if not target:return
  pause()
  try:
   from matplotlib.animation import FuncAnimation,PillowWriter
   indices=sorted(set(round(i*(len(rows)-1)/79) for i in range(80)))
   def update(i):line.set_data(x[:i+1],y[:i+1]);dot.set_data([x[i]],[y[i]]);return line,dot
   anim=FuncAnimation(fig,update,frames=indices,interval=50);anim.save(target,writer=PillowWriter(fps=20),dpi=85);status.set('Recorded-path GIF saved: '+target)
  except Exception as e:messagebox.showerror('GIF export',str(e),parent=win)
 ttk.Button(bar,text='Export GIF',command=gif).pack(side='left');show(0);win.protocol('WM_DELETE_WINDOW',lambda:(pause(),win.destroy()));return win

def _wall_plot_path(results):
    results = Path(results)
    if results.name == '02_RESULTS':
        managed = results.parent / '04_FIGURES' / 'Walls' / 'wall_diagnostics.png'
        if managed.is_file():
            return managed
    return results / 'Walls' / 'wall_diagnostics.png'


def launch(parent=None, folder=None):
 """Open the visual material workbench window. [REF docs/source/components/validation/visual_workbench.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
 import tkinter as tk
 from tkinter import ttk,messagebox,filedialog
 from components.inputs.output_contract import inspect_case_manifest, record_case_status
 from components.validation.visual_materials import SOURCES,figure,SCOPE,create_validation_run
 win=tk.Toplevel(parent) if parent else tk.Tk();win.title('Visual NLTHA materials - Concrete01/02/CM, Steel02/MPF, FVD, BRB, walls');win.geometry('1250x850');output=tk.StringVar(value=str(ROOT/'Material_Validation_Results_V149'));status=tk.StringVar(value=SCOPE);bar=ttk.Frame(win);bar.pack(fill='x');ttk.Entry(bar,textvariable=output,width=85).pack(side='left',fill='x',expand=True)
 def choose():
  f=filedialog.askdirectory(parent=win)
  if f:
   selected=Path(f)
   if (selected/'02_RESULTS'/'Validation_Report_V149.json').is_file():
    selected=selected/'02_RESULTS'
   output.set(str(selected));load()
 ttk.Button(bar,text='M30-M45 / Fe415-Fe550 cards + sources',command=lambda:__import__('components.validation.grade_cards',fromlist=['launch']).launch(win)).pack(side='left')
 ttk.Button(bar,text='Experimental Steel02 calibration',command=lambda:__import__('components.validation.steel_calibration_gui',fromlist=['launch']).launch(win)).pack(side='left')
 ttk.Button(bar,text='Open saved run folder',command=choose).pack(side='left');ttk.Label(win,textvariable=status,wraplength=1200).pack(fill='x');book=ttk.Notebook(win);book.pack(fill='both',expand=True);frames={}
 for name in ('Concrete01','Steel02','FVD','BRB','Walls','Steps and citations','Run log'):
  frame=ttk.Frame(book);book.add(frame,text=name);frames[name]=frame
 notes=tk.Text(frames['Steps and citations'],wrap='word');sy=ttk.Scrollbar(frames['Steps and citations'],command=notes.yview);notes.configure(yscrollcommand=sy.set);sy.pack(side='right',fill='y');notes.pack(fill='both',expand=True);notes.insert('end',STEPS+'\n\n'+json.dumps(SOURCES,indent=2));notes.configure(state='disabled')
 log=tk.Text(frames['Run log'],wrap='word');ls=ttk.Scrollbar(frames['Run log'],command=log.yview);log.configure(yscrollcommand=ls.set);ls.pack(side='right',fill='y');log.pack(fill='both',expand=True)
 # Additional catalog-backed material models share this original window.
 from components.validation.expanded_workbench_tabs import install_extra_tabs
 expanded_panels=install_extra_tabs(book,frames,win,output,status.set,project=folder)
 def append(text):log.insert('end',text);log.see('end')
 def load():
  from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg,NavigationToolbar2Tk
  out=Path(output.get());path=out/'Validation_Report_V149.json'
  if not path.exists():status.set('Run diagnostics, or select a saved folder containing Validation_Report_V149.json. Previous graphs, if any, are unchanged.');return
  try:
   report=_read_saved_report(out)
   # Parse and render every usable response before replacing any displayed case.
   figures={name:figure(out,name,report['cases'][name])
            for name in ('Concrete01','Steel02','FVD','BRB')
            if report['cases'][name]['status']!='FAILED'}
  except (OSError, ValueError, RuntimeError) as exc:
   status.set('SAVED REPORT ERROR: '+str(exc)+' | Previous graphs, if any, are unchanged.');return
  for name in ('Concrete01','Steel02','FVD','BRB'):
   frame=frames[name]
   for c in frame.winfo_children():c.destroy()
   case=report['cases'].get(name,{})
   if case.get('status')=='FAILED':ttk.Label(frame,text=case.get('error','Failed')).pack();continue
   controls=ttk.Frame(frame);controls.pack(fill='x');file=out/case['files'][-1]
   ttk.Button(controls,text='Animate recorded response / export GIF',command=lambda f=file,c=case,n=name:playback(win,f,c['x_label'],c['y_label'],n)).pack(side='left');ttk.Button(controls,text='Open official source',command=lambda n=name:webbrowser.open(SOURCES[n]['documentation'])).pack(side='left')
   def reference(f=file,c=case,n=name):
    csvfile=filedialog.askopenfilename(parent=win,title='Measured reference: step,x,y in matching units',filetypes=[('CSV','*.csv')])
    if not csvfile:return
    from tkinter.simpledialog import askstring
    citation=askstring('Reference provenance','Enter specimen ID, citation/data source and units:',parent=win)
    if not citation:return
    try:
     # Use the same input snapshot for metrics and the plotted histories.
     sim=read(f);ref=read(csvfile);result=reference_metrics(sim,ref);result.update(citation=citation,reference_file=csvfile,simulation_file=str(f))
     from matplotlib.figure import Figure
     from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
     fig=Figure(figsize=(9,6),layout='constrained');ax=fig.add_subplot();ax.plot([r['x'] for r in sim],[r['y'] for r in sim],label='Native simulation');ax.plot([r['x'] for r in ref],[r['y'] for r in ref],ls='--',label='Supplied measurement');ax.set(xlabel=c['x_label'],ylabel=c['y_label'],title=n+' | protocol/provenance review required');ax.legend();ax.grid(alpha=.2)
     saved=_publish_reference_comparison(folder,n,result,fig)
     panel=tk.Toplevel(win);panel.title('Measured reference overlay - no automatic acceptance');canvas=FigureCanvasTkAgg(fig,master=panel);canvas.get_tk_widget().pack(fill='both',expand=True);canvas.draw();messagebox.showinfo('Reference metrics',f'Saved to {saved}\n\n'+json.dumps(result,indent=2),parent=win)
    except Exception as e:messagebox.showerror('Reference alignment',str(e),parent=win)
   ttk.Button(controls,text='Compare independent measured CSV',command=reference).pack(side='left');ttk.Label(frame,text=json.dumps(case['parameters'])+' | '+json.dumps(case['checks']),wraplength=1150).pack(fill='x');canvas=FigureCanvasTkAgg(figures[name],master=frame);canvas.get_tk_widget().pack(fill='both',expand=True);NavigationToolbar2Tk(canvas,frame);canvas.draw()
  wallreport=report.get('original_SFI_2021',{})
  append('Original SFI patch status: '+json.dumps(wallreport)+'\n')
  status.set('Saved run: '+str(out)+' | elapsed '+str(report.get('elapsed_s'))+' s | '+SCOPE)
 wallframe=frames['Walls'];ttk.Label(wallframe,text='SFI-MVLEM-3D (2021) / E-SFI-MVLEM-3D (2023) and Lu layered-shell route. E-SFI and original SFI patch attempts are reported separately; original SFI may fail convergence and must not be labelled validated. Short diagnostics and full experimental reproduction have different status.',wraplength=1100).pack(fill='x',padx=10,pady=12)
 ttk.Button(wallframe,text='Open wall validation workbench / graphs / specimen sources',command=lambda:__import__('OpenSees_Wall_Validation_V147').launch(win)).pack(anchor='w',padx=10)
 def wall_plot():
  f=_wall_plot_path(output.get())
  if not f.exists():messagebox.showinfo('Wall diagnostics','Run all native diagnostics first.',parent=win);return
  from PIL import Image,ImageTk
  panel=tk.Toplevel(win);panel.title('Wall diagnostics - short numerical runs, not validation PASS');im=Image.open(f);im.thumbnail((1150,700));photo=ImageTk.PhotoImage(im);label=ttk.Label(panel,image=photo);label.image=photo;label.pack()
 ttk.Button(wallframe,text='Show latest E-SFI / Lu diagnostic graph',command=wall_plot).pack(anchor='w',padx=10,pady=8)
 def wall_play():
  out=Path(output.get())/'Walls';source=out/'esfi_numerical_history.csv'
  if not source.exists():messagebox.showinfo('Wall diagnostics','Run native wall diagnostics first.',parent=win);return
  with source.open(encoding='utf-8-sig') as f:rr=list(csv.DictReader(f))
  rows=[dict(step=i,x=float(r['displacement_m']),y=float(r['base_shear_kN'])) for i,r in enumerate(rr)]
  _playback_rows(win,rows,'Patch displacement (m)','Base shear (kN)','E-SFI short response - not wall deformation animation')
 ttk.Button(wallframe,text='Play recorded E-SFI response path',command=wall_play).pack(anchor='w',padx=10)
 def start():
  try:run_dir=create_validation_run(folder)
  except (OSError,ValueError,RuntimeError) as exc:status.set('Cannot prepare diagnostics: '+str(exc));return
  out=run_dir/'02_RESULTS';output.set(str(out));button.configure(state='disabled');book.select(frames['Run log'])
  def fail_unfinished(message):
   case=inspect_case_manifest(run_dir)
   if case['valid'] and case['solver_status'] in ('CREATED','RUNNING'):
    record_case_status(run_dir,'FAILED',message=message)
  def worker():
   try:
    with (run_dir/'01_LOGS'/'Native_Run.log').open('x',encoding='utf8') as stream:
     with subprocess.Popen([sys.executable,'-u',str(ROOT/'components/validation/visual_materials.py'),'--run-dir',str(run_dir),'--walls'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8',errors='replace',cwd=ROOT) as proc:
      for line in proc.stdout:stream.write(line);stream.flush();win.after(0,lambda line=line:append(line))
      rc=proc.wait()
    if rc:fail_unfinished('Native diagnostic process exited with status '+str(rc))
    def done():
     if output.get()==str(out):
      load();status.set('Native process exit '+str(rc)+'; inspect per-case status. '+SCOPE)
    win.after(0,done)
   except Exception as exc:
    problem=str(exc)
    try:fail_unfinished(problem)
    except Exception as status_error:problem+=' | Status update failed: '+str(status_error)
    win.after(0,lambda text=problem:status.set(text))
   finally:win.after(0,lambda:button.configure(state='normal'))
  try:threading.Thread(target=worker,daemon=True).start()
  except RuntimeError as exc:
   button.configure(state='normal');status.set('Cannot start diagnostics: '+str(exc));fail_unfinished(str(exc))
 button=ttk.Button(bar,text='Run all native diagnostics',command=start);button.pack(side='left');ttk.Button(bar,text='Refresh graphs',command=load).pack(side='left');ttk.Button(frames['Run log'],text='Copy log',command=lambda:(win.clipboard_clear(),win.clipboard_append(log.get('1.0','end-1c')))).pack(anchor='w');load();return win
