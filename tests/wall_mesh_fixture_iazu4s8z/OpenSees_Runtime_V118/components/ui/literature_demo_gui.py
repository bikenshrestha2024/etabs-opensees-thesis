"""Run an isolated literature teaching model; never changes building readiness."""
from pathlib import Path


def _runtime_repo_root():
    """Actual project root under both direct imports and root exec facades.

    Root compatibility facades execute component source with __file__ still
    naming the facade. Their _component_source points to the real module.
    """
    return Path(globals().get("_component_source", __file__)).resolve().parents[2]
import json,sys,subprocess,threading,queue,math

def launch(parent):
    """Open the literature RC portal demo window with record and output controls. [REF docs/source/components/ui/literature_demo_gui.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    root=_runtime_repo_root();win=tk.Toplevel(parent);win.title('Literature nonlinear direct integration - isolated RC portal');win.geometry('1120x780')
    ttk.Label(win,text='PUBLISHED TEACHING MODEL - separate from your ETABS building',font=('Segoe UI',13,'bold')).pack(anchor='w',padx=10,pady=8)
    ttk.Label(win,text='Concrete01 core/cover + Steel01 bars, forceBeamColumn columns, P-Delta, elastic beam, gravity preload, Newmark 0.5/0.25 and Newton iterations. Motion g is converted once by g = 9.81 m/s2 (NBC 105:2025 p. 7). No building-readiness approval or design PASS is created.',wraplength=1050).pack(anchor='w',padx=10)
    record=tk.StringVar(value=str(root/'benchmarks/elCentro.at2'));out=tk.StringVar(value=str(root));dt=tk.StringVar(value='.0025');factor=tk.StringVar(value='1.0')
    inputs=ttk.Frame(win,padding=10);inputs.pack(fill='x');inputs.columnconfigure(1,weight=1)
    for i,(label,var,mode) in enumerate([('Recorded AT2 motion',record,'file'),('Demo output owner',out,'dir')]):
        ttk.Label(inputs,text=label).grid(row=i,column=0,sticky='w');ttk.Entry(inputs,textvariable=var).grid(row=i,column=1,sticky='ew')
        def choose(var=var,mode=mode):
            p=filedialog.askdirectory(parent=win) if mode=='dir' else filedialog.askopenfilename(parent=win,filetypes=[('AT2 records','*.at2 *.AT2')])
            if p:var.set(p)
        ttk.Button(inputs,text='Browse',command=choose).grid(row=i,column=2)
    bar=ttk.Frame(win);bar.pack(fill='x',padx=10);ttk.Label(bar,text='Integration dt (s)').pack(side='left');ttk.Entry(bar,textvariable=dt,width=8).pack(side='left');ttk.Label(bar,text='Motion scale (separate from units)').pack(side='left');ttk.Entry(bar,textvariable=factor,width=8).pack(side='left')
    status=tk.StringVar(value='Ready. The bundled El Centro record is not spectrum-matched for your Nepal site.');ttk.Label(win,textvariable=status,wraplength=1050).pack(anchor='w',padx=10,pady=5)
    log=tk.Text(win,height=20,wrap='word');log.pack(fill='both',expand=True,padx=10);messages=queue.Queue();state={'running':False,'last_run':None,'selection':None}
    def run():
        if state['running']:return
        try:
            step=float(dt.get());scale=float(factor.get())
            if not math.isfinite(step) or step<=0 or not math.isfinite(scale) or scale<=0:
                raise ValueError('Finite positive integration step and motion scale required')
            if not out.get().strip():raise ValueError('Select a demo output folder')
            selected=out.get()
        except Exception as e:messagebox.showerror('Demo input',str(e),parent=win);return
        state['running']=True;button.configure(state='disabled');status.set('Running isolated benchmark in a separate process.')
        args=[sys.executable,'-u',str(root/'OpenSees_Literature_Demo_V137.py'),'--record',record.get(),
              '--output-root',selected,'--dt',str(step),'--factor',str(scale)]
        def worker():
            try:
                folder = None
                with subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace') as proc:
                    for line in proc.stdout:
                        if line.startswith('{"run_dir": '):
                            folder = json.loads(line)['run_dir']
                        else:
                            messages.put(('line',line))
                messages.put(('done',(proc.returncode,folder,selected)))
            except Exception as e:messages.put(('error',str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def poll():
        try:
            while True:
                kind,value=messages.get_nowait()
                if kind=='line':log.insert('end',value);log.see('end')
                else:
                    state['running']=False;button.configure(state='normal')
                    if kind=='done':
                        rc,folder,selection=value
                        if rc==0 and folder:
                            state.update(last_run=folder,selection=selection)
                            status.set('Demo completed: '+folder+' | no design acceptance implied.')
                            show_results(win,folder)
                        elif rc==0:
                            status.set('Demo process finished without a run path. Check the activity log.')
                        else:
                            status.set(f'Demo failed (exit {rc}). Check the activity log for the diagnostics path.')
                    else:status.set('Demo failed: '+str(value))
        except queue.Empty:pass
        if win.winfo_exists():win.after(150,poll)
    button=ttk.Button(bar,text='Run elastic + nonlinear comparison',command=run);button.pack(side='left',padx=8)
    # [REF components/ui/output_folder.py] shared output-folder action.
    from components.ui.output_folder import add_open_output_button
    def selected_result_folder():
        return state['last_run'] if state['selection'] == out.get() and state['last_run'] else out.get()
    add_open_output_button(bar,selected_result_folder,window=win)
    ttk.Button(bar,text='View saved graphs / animation',
               command=lambda: show_results(win,selected_result_folder())).pack(side='left')
    def cards():
        from OpenSees_Literature_Materials_V137 import export_cards
        from components.nonlinear_time_history.literature_demo import _demo_output_folder
        selected = filedialog.askdirectory(parent=win, title='Choose a folder for the PEER wall material cards')
        if selected:
            try:
                folder = _demo_output_folder(selected)
                export_cards(folder)
            except (OSError, ValueError) as exc:
                messagebox.showerror('Literature material cards', str(exc), parent=win)
            else:
                messagebox.showinfo('Literature material cards', f'PEER material cards written to {folder}.', parent=win)
    ttk.Button(win,text='Export cited PEER wall material cards',command=cards).pack(anchor='w',padx=10,pady=8)
    win.after(150,poll);return win

def show_results(parent,folder):
    """Read saved demo CSV histories and show them in a plotting window. [REF docs/source/components/ui/literature_demo_gui.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    import tkinter as tk
    from tkinter import ttk,messagebox
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg,NavigationToolbar2Tk
    import numpy as np
    from OpenSees_Literature_Demo_V137 import figure,PROFILE,read_saved_histories
    try:linear,nonlinear=read_saved_histories(folder)
    except Exception as e:messagebox.showerror('Saved demo results',str(e),parent=parent);return
    win=tk.Toplevel(parent);win.title('Actual nonlinear benchmark response - history and yielding');win.geometry('1200x850');tabs=ttk.Notebook(win);tabs.pack(fill='both',expand=True)
    first=ttk.Frame(tabs);tabs.add(first,text='Elastic / nonlinear + material loops')
    from OpenSees_Research_UI_V123 import embed_figures
    embed_figures(first,[('Recorded benchmark',figure(linear,nonlinear))])
    playtab=ttk.Frame(tabs);tabs.add(playtab,text='Actual recorded response playback')
    ttk.Label(playtab,text='Two-dimensional portal; actual recorded nodal translations. Straight member chords illustrate nodal movement, not distributed fiber curvature. Scale changes display only.',wraplength=1100).pack(anchor='w')
    bar=ttk.Frame(playtab);bar.pack(fill='x');scale=tk.DoubleVar(value=15.);clock=tk.DoubleVar(value=0.);readout=tk.StringVar();ttk.Label(bar,text='Display scale').pack(side='left');ttk.Entry(bar,textvariable=scale,width=8).pack(side='left')
    fig=Figure(figsize=(10,6),layout='constrained');ax=fig.add_subplot();chart=FigureCanvasTkAgg(fig,master=playtab);toolbar=ttk.Frame(playtab);toolbar.pack(side='bottom',fill='x');NavigationToolbar2Tk(chart,toolbar);chart.get_tk_widget().pack(fill='both',expand=True)
    w,h=PROFILE['span_m'],PROFILE['height_m'];source=np.array([[0,0],[0,h],[w,h],[w,0]]);ax.plot(source[:,0],source[:,1],color='gray',alpha=.6);line,=ax.plot([],[],color='#be2450',lw=2);ax.set(xlim=(-2,w+2),ylim=(-1,h+2),aspect='equal',xlabel='X (m)',ylabel='Y (m)');ax.grid(alpha=.2)
    times=np.array([r['time_s'] for r in nonlinear]);state={'playing':False,'job':None}
    def draw(value):
        t=float(value);r=nonlinear[min(np.searchsorted(times,t),len(times)-1)]
        try:a=float(scale.get())
        except Exception:return
        points=np.array([[0.,0.],[a*r['roof_ux_m'],h+a*r['roof_uy_m']],[w+a*r.get('roof4_ux_m',r['roof_ux_m']),h+a*r.get('roof4_uy_m',r['roof_uy_m'])],[w,0.]])
        line.set_data(points[:,0],points[:,1]);readout.set(f"t={r['time_s']:.3f} s | roof Ux={r['roof_ux_m']*1000:.3f} mm | steel strain={r['steel_strain']:.5g}");chart.draw_idle()
    def stop():state['playing']=False
    def tick():
        if not state['playing']:return
        t=clock.get()+.1
        if t>times[-1]:stop();return
        clock.set(t);draw(t);chart.draw();state['job']=win.after(100,tick)
    def play():
        if not state['playing']:state['playing']=True;tick()
    ttk.Button(bar,text='Play',command=play).pack(side='left');ttk.Button(bar,text='Pause',command=stop).pack(side='left');ttk.Scale(bar,from_=0,to=times[-1],variable=clock,command=draw,length=500).pack(side='left',fill='x',expand=True);ttk.Label(playtab,textvariable=readout).pack(anchor='w')
    win.bind('<Destroy>',lambda e:stop() if e.widget==win else None,add='+');draw(0.);return win
