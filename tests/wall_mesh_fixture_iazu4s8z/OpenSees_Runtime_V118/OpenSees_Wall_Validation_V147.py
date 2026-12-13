"""Wall validation GUI; native solver runs in a child process."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
ROOT=Path(__file__).resolve().parent


def _log_tail(path, max_bytes=24000):
 """Bound Tk diagnostic output; the original full log stays on disk."""
 with path.open('rb') as stream:
  size=stream.seek(0,2)
  stream.seek(max(0,size-max_bytes))
  return ('[Earlier log omitted; see run.log]\n' if size>max_bytes else '')+stream.read(max_bytes).decode('utf-8',errors='replace')


def _saved_report(folder):
 """Find a flat or managed wall report without following linked paths."""
 from components.inputs.export_mirror import require_unlinked_export_path

 folder=require_unlinked_export_path(folder)
 for path in (folder/'02_RESULTS'/'wall_validation.json', folder/'wall_validation.json'):
  path=require_unlinked_export_path(path)
  if path.is_file():return path
 raise FileNotFoundError('No wall_validation.json found in '+str(folder))


def launch(parent=None):
 """Open the wall diagnostics interface. [REF docs/programs/07_WALL_VALIDATION.md]"""
 from components.validation.wall_validation import create_wall_run, finish_wall_worker, start_wall_worker

 win=tk.Toplevel(parent) if parent else tk.Tk();win.title('Wall validation: Kolozvari 2023 / Lu 2015');win.geometry('1000x700')
 route=tk.StringVar(value='both');full=tk.BooleanVar(value=False)
 bar=ttk.Frame(win);bar.pack(fill='x')
 ttk.Label(bar,text='Route').pack(side='left');ttk.Combobox(bar,textvariable=route,values=['both','kolozvari2023','lu2015'],state='readonly').pack(side='left')
 ttk.Checkbutton(bar,text='Full Lu cyclic protocol (longer run)',variable=full).pack(side='left')
 ttk.Label(win,text='Numerical verification is not specimen validation or building design approval. Project boundary detailing requires source verification; specimen properties are not project properties.',wraplength=950).pack(fill='x')
 text=tk.Text(win,wrap='word');scroll=ttk.Scrollbar(win,command=text.yview);text.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');text.pack(fill='both',expand=True)
 historical=ROOT/'Wall_Validation_Results';output=historical;label='Historical report';state={'process':None}
 def load():
  text.delete('1.0','end')
  try:content=_saved_report(output).read_text(encoding='utf-8-sig')
  except (OSError,ValueError) as exc:content='Cannot read report: '+str(exc)
  text.insert('end',label+': '+str(output)+'\n\n'+content)
 def browse():
  nonlocal output,label
  if state['process'] is not None:return
  selected=filedialog.askdirectory(parent=win,title='Select a wall results folder')
  if not selected:return
  try:_saved_report(selected)
  except (OSError,ValueError) as exc:
   messagebox.showerror('Wall report',str(exc),parent=win);return
  output=Path(selected);label='Saved report';load()
 def poll():
  p=state['process']
  if p.poll() is None:win.after(500,poll);return
  try:
   load()
   try:
    code=finish_wall_worker(output,p.returncode)
    text.insert('end','\nProcess exit '+str(code)+' (inspect per-route status; not engineering approval)\n')
   except (OSError,ValueError) as exc:text.insert('end','Cannot finalize run manifest: '+str(exc)+'\n')
   try:text.insert('end',_log_tail(output/'01_LOGS'/'run.log'))
   except OSError as exc:text.insert('end','Cannot read run log: '+str(exc))
  finally:
   state['process']=None
   button.configure(state='normal')
 def run():
  nonlocal output,label
  if state['process'] is not None:return
  try:
   output=create_wall_run()
   state['process']=start_wall_worker(output,route.get(),full.get())
  except Exception as exc:
   messagebox.showerror('Wall diagnostics could not start',str(exc),parent=win);return
  label='Current run';button.configure(state='disabled');text.delete('1.0','end');text.insert('end','Running selected diagnostics: '+str(output)+'\n');poll()
 def close():
  if state['process'] is not None:
   messagebox.showwarning('Wall diagnostics running','Keep this window open until the isolated run finishes. Its log remains local.',parent=win)
   return
  win.destroy()
 win.protocol('WM_DELETE_WINDOW',close)
 button=ttk.Button(bar,text='Run diagnostics',command=run);button.pack(side='left')
 ttk.Button(bar,text='Load report',command=load).pack(side='left')
 ttk.Button(bar,text='Open saved report',command=browse).pack(side='left')
 ttk.Button(bar,text='Open output folder',command=lambda:__import__('os').startfile(output)).pack(side='left')
 load()
 if not parent:win.mainloop()
 return win
if __name__=='__main__':launch()
