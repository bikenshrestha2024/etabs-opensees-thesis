"""Wall validation GUI; native solver runs in a child process."""
from pathlib import Path
import subprocess,sys,tkinter as tk
from tkinter import ttk,messagebox
ROOT=Path(__file__).resolve().parent


def _log_tail(path, max_bytes=24000):
 """Bound Tk diagnostic output; the original full log stays on disk."""
 with path.open('rb') as stream:
  size=stream.seek(0,2)
  stream.seek(max(0,size-max_bytes))
  return ('[Earlier log omitted; see run.log]\n' if size>max_bytes else '')+stream.read(max_bytes).decode('utf-8',errors='replace')


def launch(parent=None):
 """Open the wall diagnostics interface. [REF docs/programs/07_WALL_VALIDATION.md]"""
 win=tk.Toplevel(parent) if parent else tk.Tk();win.title('Wall validation: Kolozvari 2023 / Lu 2015');win.geometry('1000x700')
 route=tk.StringVar(value='both');full=tk.BooleanVar(value=False)
 bar=ttk.Frame(win);bar.pack(fill='x')
 ttk.Label(bar,text='Route').pack(side='left');ttk.Combobox(bar,textvariable=route,values=['both','kolozvari2023','lu2015'],state='readonly').pack(side='left')
 ttk.Checkbutton(bar,text='Full Lu cyclic protocol (longer run)',variable=full).pack(side='left')
 ttk.Label(win,text='Numerical verification is not specimen validation or building design approval. Project boundary detailing requires source verification; specimen properties are not project properties.',wraplength=950).pack(fill='x')
 text=tk.Text(win,wrap='word');scroll=ttk.Scrollbar(win,command=text.yview);text.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');text.pack(fill='both',expand=True)
 historical=ROOT/'Wall_Validation_Results';output=historical;state={'process':None,'stream':None}
 def load():
  f=output/'wall_validation.json'
  text.delete('1.0','end')
  try:content=f.read_text(encoding='utf-8') if f.is_file() else 'No report for this directory. See WALL_VALIDATION_V147.md.'
  except (OSError,UnicodeError) as exc:content='Cannot read report: '+str(exc)
  text.insert('end',('Historical report: ' if output==historical else 'Current run: ')+str(output)+'\n\n'+content)
 def poll():
  p=state['process']
  if p.poll() is None:win.after(500,poll);return
  try:
   state['stream'].close()
   load()
   text.insert('end','\nProcess exit '+str(p.returncode)+' (inspect per-route status; not engineering approval)\n')
   try:text.insert('end',_log_tail(output/'run.log'))
   except OSError as exc:text.insert('end','Cannot read run log: '+str(exc))
  finally:
   state.update(process=None,stream=None)
   button.configure(state='normal')
 def run():
  nonlocal output
  if state['process'] is not None:return
  from components.validation.wall_validation import new_run_directory
  stream=None
  try:
   output=new_run_directory(historical)
   cmd=[sys.executable,'-u',str(ROOT/'components/validation/wall_validation.py'),'--output',str(output),'--route',route.get()]
   if full.get():cmd.append('--full-lu-cyclic')
   stream=(output/'run.log').open('x',encoding='utf8')
   state['process']=subprocess.Popen(cmd,stdout=stream,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
   state['stream']=stream
  except Exception as exc:
   if stream is not None:stream.close()
   messagebox.showerror('Wall diagnostics could not start',str(exc),parent=win);return
  button.configure(state='disabled');text.delete('1.0','end');text.insert('end','Running selected diagnostics: '+str(output)+'\n');poll()
 def close():
  if state['process'] is not None:
   messagebox.showwarning('Wall diagnostics running','Keep this window open until the isolated run finishes. Its log remains local.',parent=win)
   return
  win.destroy()
 win.protocol('WM_DELETE_WINDOW',close)
 button=ttk.Button(bar,text='Run diagnostics',command=run);button.pack(side='left')
 ttk.Button(bar,text='Load report',command=load).pack(side='left')
 ttk.Button(bar,text='Open output folder',command=lambda:__import__('os').startfile(output)).pack(side='left')
 load()
 if not parent:win.mainloop()
 return win
if __name__=='__main__':launch()
