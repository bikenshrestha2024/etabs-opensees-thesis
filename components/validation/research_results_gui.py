"""View portable component result folders, including pre-existing OR157 runs."""
from pathlib import Path
import json,csv,os,sys,subprocess,math
from components.validation.component_baselines import (
 ROOT, MODELS, SUMMARY, create_component_run, inspect_component_run, managed_results,
)

def latest(project=None):
 """Find the latest saved run. [REF docs/source/components/validation/research_results_gui.py.md]"""
 managed=next(managed_results(project),None)
 if managed is not None:return managed
 roots=[ROOT/'Research_Components/results',ROOT/'results',ROOT.parent/'OR157/results',ROOT.parent/'Outrigger_Research_Basis_V157/results']
 candidates=[f.parent for root in roots for f in root.glob('Components_*/'+SUMMARY)]
 return max(candidates,key=lambda p:p.stat().st_mtime) if candidates else ROOT/'results'

def _result_layout(folder):
 """Accept a managed case root or results subfolder, and flat historical runs."""
 run=folder.parent if folder.name=='02_RESULTS' else folder
 if inspect_component_run(run):return run/'02_RESULTS',run/'01_LOGS'
 return folder,folder

def _saved_run_summary(path):
 """Preserve report browsing when an older run has no readable batch summary."""
 try:
  data=json.loads(path.read_text(encoding='utf-8-sig'))
  if not isinstance(data,dict):raise ValueError('Invalid run summary')
 except FileNotFoundError:
  return {},''
 except (OSError,ValueError) as exc:
  return {},' | Run summary unavailable: '+str(exc)
 return data,''
def _read_component_curve(path):
 """Read finite plotted channels without retaining CSV row dictionaries.
 [REF docs/source/components/validation/research_results_gui.py.md]
 """
 x=[];y=[];times=[];measured=[]
 with path.open(encoding='utf-8-sig',newline='') as stream:
  reader=csv.DictReader(stream);fields=reader.fieldnames or []
  axis='time_s' if 'time_s' in fields else 'step'
  if len(fields)!=len(set(fields)) or not {'x','y',axis}.issubset(fields):
   raise ValueError('Invalid response CSV header')
  has_measured='measured_y' in fields
  for row in reader:
   if None in row or any(v is None for v in row.values()):raise ValueError(f'Invalid response CSV row {reader.line_num}')
   values=[float(row[key]) for key in ('x','y',axis)]
   if has_measured:values.append(float(row['measured_y']))
   if not all(math.isfinite(v) for v in values):raise ValueError(f'Nonfinite response CSV row {reader.line_num}')
   x.append(values[0]);y.append(values[1]);times.append(values[2])
   if has_measured:measured.append(values[3])
 if not x:raise ValueError('Empty response CSV')
 return x,y,times,measured,axis

def launch(parent,folder=None,*,project=None):
 """Open the integrated component results window. [REF docs/source/components/validation/research_results_gui.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
 import tkinter as tk
 from tkinter import ttk,filedialog,messagebox
 from matplotlib.figure import Figure
 from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg,NavigationToolbar2Tk
 win=tk.Toplevel(parent);win.title('Integrated component results - V159');win.geometry('1200x850')
 selected=tk.StringVar(value=str(folder or latest(project)));bar=ttk.Frame(win);bar.pack(fill='x');ttk.Label(bar,text='Saved run folder').pack(side='left');ttk.Entry(bar,textvariable=selected).pack(side='left',fill='x',expand=True)
 status=tk.StringVar();ttk.Label(win,textvariable=status,wraplength=1150).pack(fill='x');ttk.Label(win,text='Native numerical baselines, not experimental or project validation. SFI tab reports the actual formulation: the supplied baseline uses E_SFI_MVLEM_3D.',wraplength=1150).pack(fill='x')
 book=ttk.Notebook(win);book.pack(fill='both',expand=True);panels={}
 for model in MODELS:
  frame=ttk.Frame(book);book.add(frame,text=model);actions=ttk.Frame(frame);actions.pack(fill='x');tabs=ttk.Notebook(frame);tabs.pack(fill='both',expand=True);plot=ttk.Frame(tabs);details=ttk.Frame(tabs);tabs.add(plot,text='Response graphs');tabs.add(details,text='Parameters / sources / report / log')
  text=tk.Text(details,wrap='none');ys=ttk.Scrollbar(details,command=text.yview);xs=ttk.Scrollbar(details,orient='horizontal',command=text.xview);text.configure(yscrollcommand=ys.set,xscrollcommand=xs.set);ys.pack(side='right',fill='y');xs.pack(side='bottom',fill='x');text.pack(fill='both',expand=True)
  fig=Figure(figsize=(11,6),layout='constrained');canvas=FigureCanvasTkAgg(fig,master=plot);canvas.get_tk_widget().pack(fill='both',expand=True);NavigationToolbar2Tk(canvas,plot)
  panel=dict(fig=fig,canvas=canvas,text=text,path=None,model=model);panels[model]=panel
  def open_file(name,p=panel):
   if p['path'] and (p['path']/name).exists():os.startfile(str(p['path']/name))
   else:messagebox.showinfo('Output unavailable','No '+name+' in the selected result.',parent=win)
  ttk.Button(actions,text='Open Excel',command=lambda p=panel:open_file('Parameter_Study.xlsx',p)).pack(side='left');ttk.Button(actions,text='Open CSV',command=lambda p=panel:open_file('response.csv',p)).pack(side='left');ttk.Button(actions,text='Open PNG',command=lambda p=panel:open_file('response.png',p)).pack(side='left')
  def animate(p=panel):
   if not p.get('curve_valid') or not p['path'] or not(p['path']/'response.csv').exists():return
   from components.validation.visual_workbench import playback
   force=p['model'] in ('BRB','FVD','SFI_MVLEM_3D');playback(win,p['path']/'response.csv','Displacement (m)' if force else 'Strain','Force (kN)' if force else 'Stress (MPa)',p['model'])
  ttk.Button(actions,text='Animate / export GIF',command=animate).pack(side='left')
  ttk.Button(actions,text='Copy report / log',command=lambda p=panel:(win.clipboard_clear(),win.clipboard_append(p['text'].get('1.0','end')))).pack(side='left')
 def load(folder=None):
  if folder:selected.set(str(folder))
  base,logs=_result_layout(Path(selected.get()).expanduser());count=0;failures=0
  summary,summary_note=_saved_run_summary(base/SUMMARY)
  for model,p in panels.items():
   # Resolve relative to the selected run, never stale absolute paths in the summary.
   path=base/model;p['path']=path;p['curve_valid']=False;p['fig'].clear();text=p['text'];text.delete('1.0','end')
   report=path/'report.json';failure=path/'failure.json';data={};completed=False
   outcome=summary.get(model,{})
   failed=isinstance(outcome,dict) and (outcome.get('status')=='FAILED' or outcome.get('exit_code',0)!=0)
   try:
    if failed:text.insert('end','FAILED WORKER\n'+json.dumps(outcome,indent=2)+'\n')
    if failure.exists():
     failed=True;text.insert('end','FAILED\n'+failure.read_text(encoding='utf-8-sig'))
    elif report.exists():
     data=json.loads(report.read_text(encoding='utf-8-sig'))
     if not isinstance(data,dict) or not isinstance(data.get('input',{}),dict):raise ValueError('Invalid component report object')
     report_status=data.get('status')
     failed=failed or report_status=='FAILED'
     reported_complete=report_status in ('NUMERICAL_PARAMETER_STUDY','EXPERIMENTAL_COMPARISON')
     if report_status!='FAILED' and (not reported_complete or data.get('input',{}).get('model')!=model):
      raise ValueError('Component report must identify the requested model and a completed study status')
     completed=reported_complete and not failed
     text.insert('end',json.dumps(data,indent=2))
    else:text.insert('end','No completed report for '+model+' in this folder.\n')
    log=logs/(model+'.log')
    if not log.exists():log=path/'run.log'
    if log.exists():text.insert('end','\n\nRUN LOG\n'+log.read_text(encoding='utf8',errors='replace'))
    curve=path/'response.csv'
    if curve.exists():
     x,y,times,measured,axis=_read_component_curve(curve)
     force=model in ('FVD','BRB','SFI_MVLEM_3D');unit='kN' if force else 'MPa';a=p['fig'].add_subplot(121);b=p['fig'].add_subplot(122);a.plot(x,y,label='Native response');b.plot(times,y,label='Native response')
     if measured:a.plot(x,measured,label='Measured')
     a.set(xlabel='Displacement (m)' if force else 'Strain',ylabel=unit,title='Recorded response path');b.set(xlabel='Time (s)' if axis=='time_s' else 'Ordered sample',ylabel=unit,title='Response history');a.grid(alpha=.2);b.grid(alpha=.2);a.legend()
     if model=='SFI_MVLEM_3D':a.ticklabel_format(axis='x',style='sci',scilimits=(0,0))
     actual=data.get('input',{}).get('wall_formulation',model) if model=='SFI_MVLEM_3D' else model
     p['fig'].suptitle(str(actual)+(' - numerical research baseline' if completed else ' - partial or unverified response'))
     p['curve_valid']=True
    elif completed:raise ValueError('Completed report has no response CSV')
    else:p['fig'].add_subplot().text(.1,.5,'No response CSV. Inspect report/log or select another run.')
   except (OSError,ValueError,TypeError,KeyError,csv.Error) as exc:
    failed=True;completed=False;p['curve_valid']=False;p['fig'].clear()
    text.insert('end','\nINVALID RESULT: '+str(exc));p['fig'].add_subplot().text(.1,.5,'Invalid result. Inspect report/log.')
   count+=int(completed and not failed);failures+=int(failed)
   p['canvas'].draw_idle()
  status.set(str(count)+' completed component reports; '+str(failures)+' failed or invalid | '+str(base)+summary_note);return count
 def browse():
  path=filedialog.askdirectory(parent=win,title='Select a component run or its 02_RESULTS folder')
  if path:load(path)
 ttk.Button(bar,text='Load existing run...',command=browse).pack(side='left');ttk.Button(bar,text='Refresh',command=load).pack(side='left')
 def run():
  from components.inputs.output_contract import record_case_status
  out=None
  try:
   out=create_component_run(project)
   log=out/'01_LOGS'/'Native_Batch.log'
   with log.open('x',encoding='utf8') as stream:
    cmd=[sys.executable,'-u','-m','components.validation.component_baselines','--run-dir',str(out)]
    proc=subprocess.Popen(cmd,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  except Exception as exc:
   if out is not None:
    record_case_status(out,'FAILED',message='Component batch process could not start.')
   status.set('FAILED TO START: '+str(exc));return
  runbutton.configure(state='disabled');status.set('Running eight component baselines; local log: '+str(log))
  def poll():
   rc=proc.poll()
   if rc is None:
    win.after(250,poll);return
   try:
    if (out/'02_RESULTS'/SUMMARY).is_file():load(out)
    else:
     case=inspect_component_run(out)
     if case and case['solver_status'] in ('CREATED','RUNNING'):
      record_case_status(out,'FAILED',message='Component batch exited before publishing a summary.')
     status.set('No completed run summary; local log: '+str(log))
    if rc:status.set('FAILED COMPONENT RUN (exit '+str(rc)+'); inspect reports and '+str(log))
   except Exception as exc:status.set('RESULT LOAD ERROR: '+str(exc)+' | '+str(log))
   finally:runbutton.configure(state='normal')
  win.after(250,poll)
 runbutton=ttk.Button(bar,text='Run new baselines',command=run);runbutton.pack(side='left');load();win._results_load=load;win._results_panels=panels;return win

def main(folder=None):
 """Start the results window in its own Tk root. [REF docs/source/components/validation/research_results_gui.py.md (software rule; no external source)]"""
 import tkinter as tk
 root=tk.Tk();root.withdraw();win=launch(root,folder);win.protocol('WM_DELETE_WINDOW',root.destroy)
 if os.environ.get('OPENSEES_RESULTS_GUI_SMOKE')=='1':root.after(1000,root.destroy)
 root.mainloop()
