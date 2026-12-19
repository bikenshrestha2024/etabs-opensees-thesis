"""Recorded current-building trial plots; no invented fiber stresses or elastic baseline."""
from pathlib import Path
import csv,re

def figure(history,tracked='recorded member', *, roof=None):
    from matplotlib.figure import Figure
    with Path(history).open(encoding='utf-8-sig',newline='') as stream:rows=list(csv.DictReader(stream))
    if not rows:raise ValueError('History has no recorded rows')
    fig=Figure(figsize=(12,8),layout='constrained');axes=fig.subplots(2,2)
    if roof is None:
        roof=max((k for k in rows[0] if re.match(r'Storey_\d+_UX_m$',k)),key=lambda k:int(k.split('_')[1]))
    time=[float(r['time_s']) for r in rows]
    for key,label in [(roof,'X'),(roof.replace('_UX_','_UY_'),'Y')]:axes[0,0].plot(time,[float(r[key])*1000 for r in rows],label=label)
    axes[0,0].set(title='Recorded roof response',xlabel='Time (s)',ylabel='Relative translation (mm)');axes[0,0].legend()
    def plot(ax,x,y,title,xlabel,ylabel,xfactor=1):
        if x in rows[0] and y in rows[0]:ax.plot([float(r[x])*xfactor for r in rows],[float(r[y]) for r in rows],lw=.8)
        else:ax.text(.08,.5,'Selected member or section response\nwas unavailable in this history.',transform=ax.transAxes)
        ax.set(title=title,xlabel=xlabel,ylabel=ylabel)
    plot(axes[0,1],roof,'selected_frame_Mz_kNm','Selected member end Mz vs roof Ux','Roof Ux (mm)','Local Mz (kN m)',1000)
    plot(axes[1,0],'section_kappa_z_1_per_m','selected_frame_Mz_kNm','Section-end curvature / moment','Curvature z (1/m)','End Mz (kN m)')
    plot(axes[1,1],'section_axial_strain','selected_frame_N_kN','Section-end axial strain / force','Axial strain','End N (kN)')
    for ax in axes.flat:ax.grid(alpha=.25)
    fig.suptitle('Saved building response | member '+str(tracked)+'\nMember forces use the recorded local sign convention.')
    return fig

def plot_response(history,out,tracked='recorded member', *, roof=None):
    fig=figure(history,tracked,roof=roof)
    for ext in ('png','pdf'):fig.savefig(Path(out)/('Building_Response_V144.'+ext),dpi=150)
    return fig

def launch(parent,folder):
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from components.inputs.output_contract import stage_new_report_bundle
    from OpenSees_Research_UI_V123 import embed_figures

    win = tk.Toplevel(parent)
    win.title('Recorded building response')
    win.geometry('1200x820')
    files = sorted(Path(folder).rglob('Building_Nonlinear_history.csv'))
    value = tk.StringVar(master=win, value=str(files[-1]) if files else '')
    bar = ttk.Frame(win)
    bar.pack(fill='x')
    selector = ttk.Combobox(bar, textvariable=value, values=[str(path) for path in files],
                            width=120, state='readonly')
    selector.pack(side='left', fill='x', expand=True)
    body = ttk.Frame(win)
    body.pack(fill='both', expand=True)
    current_figure = None

    def refresh(_event=None):
        nonlocal current_figure
        for child in body.winfo_children():
            child.destroy()
        current_figure = None
        save.configure(state='disabled')
        try:
            if value.get():
                current_figure = figure(value.get())
                embed_figures(body, [('Recorded building response', current_figure)])
                save.configure(state='normal')
            else:
                ttk.Label(body, text='No recorded building history found.').pack()
        except (OSError, ValueError, KeyError) as exc:
            messagebox.showerror('Recorded building response', str(exc), parent=win)

    def export():
        path = filedialog.asksaveasfilename(parent=win, defaultextension='.png',
                                           filetypes=[('PNG', '*.png'), ('PDF', '*.pdf')])
        if path and current_figure is not None:
            target = Path(path)
            try:
                with stage_new_report_bundle(target.parent, (target.name,)) as (_, staged):
                    current_figure.savefig(staged / target.name, dpi=150)
            except (OSError, ValueError) as exc:
                messagebox.showerror('Export plot', str(exc), parent=win)

    save = ttk.Button(bar, text='Save plot…', command=export)
    save.pack(side='left')
    selector.bind('<<ComboboxSelected>>', refresh)
    refresh()
    return win
