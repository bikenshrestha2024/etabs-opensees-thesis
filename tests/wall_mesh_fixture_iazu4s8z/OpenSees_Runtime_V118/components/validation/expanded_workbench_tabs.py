"""Additional native materials in the existing V149 Tk visual workbench.

Four extra panels use the established eight-model catalog/parameter-study engine.
All simulations are isolated subprocesses, never the active building domain.
References: PEER 2015/12, Kolozvari et al. (2023) doi:10.1016/j.engstruct.2023.116700,
OpenSees Concrete02/CM, SteelMPF, FSAM and ViscousDamper manuals.
"""
from __future__ import annotations
import csv
import datetime
import json
from pathlib import Path
import subprocess
import sys
import threading
import webbrowser

from components.inputs.output_contract import atomic_json, create_case_run, inspect_case_manifest, record_case_status
from components.inputs.output_layout import existing_export_root
from components.shared.file_hashing import sha256_file

ROOT=Path(__file__).resolve().parents[2]
ALL_MODELS=("Concrete01","Concrete02","ConcreteCM","Steel02","SteelMPF","FVD","BRB","SFI_MVLEM_3D")
EXTRA_MODELS=("Concrete02","ConcreteCM","SteelMPF","SFI_MVLEM_3D")
STUDY_PREFIX = 'MATERIAL_STUDY_'


def _create_tab_study(card, project):
    from components.validation.parameter_studies import check

    check(card)
    root = existing_export_root(project if project is not None else ROOT)
    run = create_case_run(root, 'SOFTWARE_DIAGNOSTICS', STUDY_PREFIX + card['model'],
                          state='SOURCE_ONLY', source_script_sha256=sha256_file(
                              Path(__file__).with_name('parameter_studies.py')))
    try:
        atomic_json(run / '00_INPUT_SOURCE' / 'input.json', card)
    except (OSError, ValueError, TypeError):
        record_case_status(run, 'FAILED', message='Could not save the study input card.')
        raise
    return run


def _tab_study_layout(folder, model):
    run = folder.parent if folder.name == '02_RESULTS' else folder
    if not (run / '00_INPUT_SOURCE').exists():
        return folder, folder / 'run.log', None
    case = inspect_case_manifest(run, expected_stage='SOFTWARE_DIAGNOSTICS')
    if not case['valid'] or case['case_id'] != STUDY_PREFIX + model or case['state'] != 'SOURCE_ONLY':
        raise ValueError('Managed study does not match the selected tab: ' + model)
    return run / '02_RESULTS', run / '01_LOGS' / 'run.log', case


def _run_tab_study(run, model):
    results, log, case = _tab_study_layout(run, model)
    if not case or case['solver_status'] != 'CREATED':
        raise ValueError('Select a fresh managed material study.')
    with log.open('x', encoding='utf-8') as stream:
        try:
            record_case_status(run, 'RUNNING')
            process = subprocess.run(
                [sys.executable, '-u', '-m', 'components.validation.parameter_studies',
                 str(run / '00_INPUT_SOURCE' / 'input.json'), str(results)],
                cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=False,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            if process.returncode:
                record_case_status(run, 'FAILED', message=f'Worker exited {process.returncode}. See run.log.')
                return process.returncode
            report = json.loads((results / 'report.json').read_text(encoding='utf-8-sig'))
            moves = {'response.png': '04_FIGURES', 'Parameter_Study.xlsx': '03_EXCEL'}
            if (not isinstance(report, dict)
                    or report.get('status') not in ('NUMERICAL_PARAMETER_STUDY', 'EXPERIMENTAL_COMPARISON')
                    or report.get('project_transfer_approved') is not False
                    or not isinstance(report.get('input'), dict) or report['input'].get('model') != model
                    or (results / 'failure.json').exists()
                    or any(not (results / name).is_file() for name in ('response.csv', *moves))):
                raise ValueError('Worker did not publish a complete matching study bundle.')
            if (results / 'Native_Command_Trace.txt').is_file():
                moves['Native_Command_Trace.txt'] = '06_REVIEW'
            for name, destination in moves.items():
                (results / name).replace(run / destination / name)
            record_case_status(run, 'COMPLETED_SOLVER_ONLY')
        except (OSError, ValueError, RuntimeError) as exc:
            stream.write(f'\n[WORKBENCH FAILURE] {exc}\n')
            record_case_status(run, 'FAILED', message=str(exc))
            raise
    return process.returncode

def catalog_for(model, entries=None):
    """Return catalog entries whose model matches the given model name. [REF docs/source/components/validation/expanded_workbench_tabs.py.md (software rule; no external source)]"""
    from components.validation.material_catalog import profiles
    return [x for x in (profiles() if entries is None else entries) if x.get("model")==model]

def source_card(model,entry=None):
    """Load a catalog or default parameter card for a model and validate it. [REF docs/source/components/validation/expanded_workbench_tabs.py.md (software rule; no external source)]"""
    from components.validation.material_catalog import read_profile
    from components.validation.parameter_studies import card,check
    data=read_profile(entry) if entry else card(model)
    if data.get("model")!=model:raise ValueError("Card model mismatch")
    check(data)
    return data

def validate_measured_csv(path):
    """Validate that a measured reference CSV has ordered finite x,y rows. [REF docs/source/components/validation/expanded_workbench_tabs.py.md (software rule; no external source)]"""
    import math
    with Path(path).open(newline="",encoding="utf-8-sig") as stream:
        reader=csv.DictReader(stream)
        if not reader.fieldnames or not {"x","y"}.issubset(reader.fieldnames):
            raise ValueError("Measured reference CSV needs x,y columns")
        rows=list(reader)
    if len(rows)<3:raise ValueError("At least 3 ordered measured rows required")
    for i,r in enumerate(rows):
        if any(not math.isfinite(float(r[k])) for k in ("x","y")):
            raise ValueError("Nonfinite measured entry at row "+str(i))
    return len(rows)

def add_material_tab(book,frames,win,model,*,project=None):
    """Add a material research tab with card, catalog, run and playback controls to the workbench. [REF docs/source/components/validation/expanded_workbench_tabs.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg,NavigationToolbar2Tk
    from components.validation.material_catalog import FORMULAS,commands
    from components.validation.research_results_gui import _read_component_curve
    from components.validation.visual_workbench import playback
    name="E-SFI / wall materials" if model=="SFI_MVLEM_3D" else model
    frame=ttk.Frame(book)
    book.add(frame,text=name)
    frames[model]=frame
    items=catalog_for(model)
    labels=["Illustrative starting parameters"]+[x["id"]+" | "+x.get("status","UNVERIFIED") for x in items]
    selected=tk.StringVar(value=labels[0])
    status=tk.StringVar(value="No component calculation performed")
    top=ttk.Frame(frame);top.pack(fill="x")
    ttk.Label(top,text="Research source:").pack(side="left")
    menu=ttk.Combobox(top,textvariable=selected,values=labels,state="readonly",width=55)
    menu.pack(side="left",fill="x",expand=True)
    ttk.Label(frame,textvariable=status,wraplength=1100).pack(fill="x")
    pane=ttk.Notebook(frame);pane.pack(fill="both",expand=True)
    graph=ttk.Frame(pane);detail=ttk.Frame(pane);logtab=ttk.Frame(pane)
    pane.add(graph,text="Native response plots")
    pane.add(detail,text="Source / parameters / citations")
    pane.add(logtab,text="Report / logs")
    fig=Figure(figsize=(10,6),layout="constrained")
    canvas=FigureCanvasTkAgg(fig,master=graph)
    canvas.get_tk_widget().pack(fill="both",expand=True)
    NavigationToolbar2Tk(canvas,graph)
    notes=tk.Text(detail,wrap="word")
    notes.pack(fill="both",expand=True)
    logs=tk.Text(logtab,wrap="none")
    logs.pack(fill="both",expand=True)
    state={"card":None,"curve":None,"busy":False}
    def setcard(_event=None):
        """Load the selected parameter card and show its source, citation and native commands.

        Sets the status line to a not-validated notice, or to the error text on failure.
        """
        try:
            idx=labels.index(selected.get())
            data=source_card(model,items[idx-1] if idx else None)
            state["card"]=data
            notes.delete("1.0","end")
            notes.insert("end","SOURCE CLASSIFICATION: "+str(data.get("parameter_basis",""))+
                "\nSOURCE: "+str(data.get("source",""))+
                "\nCITATION: "+str(data.get("citation",""))+
                "\nSPECIMEN: "+str(data.get("specimen_id",""))+
                "\n\nFORMULATION\n"+FORMULAS.get(model,"")+
                "\n\nNATIVE COMMANDS (kN/m/s where applicable)\n"+
                commands(data)+"\n\nCOMPLETE CARD\n"+json.dumps(data,indent=2))
            status.set("Selected "+model+"; NOT experimentally or project validated")
        except Exception as exc:
            status.set("CARD ERROR: "+str(exc))
    menu.bind("<<ComboboxSelected>>",setcard)
    def display(path):
        state["curve"]=None
        folder,run_log,case=_tab_study_layout(Path(path),model)
        logs.delete("1.0","end")
        for p in (folder/"report.json",folder/"failure.json",run_log):
            if p.is_file():
                logs.insert("end","== "+p.name+" ==\n"+
                            p.read_text(encoding="utf-8-sig",errors="replace")[-30000:]+"\n")
        f=folder/"response.csv"
        partial=folder/"partial_wall_response.csv"
        if model=="SFI_MVLEM_3D" and not f.is_file() and partial.is_file():
            f=partial
        curve=_read_component_curve(f) if f.is_file() else None
        label=model
        if model=="SFI_MVLEM_3D":
            # A wall tab can contain two distinct native formulations.
            label="Wall patch"
            snapshot=(folder.parent/"00_INPUT_SOURCE" if case else folder)/"input.json"
            report=folder/"report.json"
            try:
                if snapshot.is_file():
                    card=json.loads(snapshot.read_text(encoding="utf-8-sig"))
                else:
                    card=json.loads(report.read_text(encoding="utf-8-sig"))["input"]
                formulation=card["wall_formulation"]
            except (OSError, ValueError, TypeError, KeyError):
                formulation=None
            if formulation in ("SFI_MVLEM_3D", "E_SFI_MVLEM_3D"):
                label=formulation
        fig.clear()
        a=fig.add_subplot(121);b=fig.add_subplot(122)
        if curve is None:
            a.text(.1,.5,"No response history. Inspect report or log.")
            status.set("INCOMPLETE/FAILED: "+str(folder))
        else:
            x,y,t,measured,axis=curve
            physical=model=="SFI_MVLEM_3D"
            a.plot(x,y,label="Native")
            b.plot(t,y,label="Native")
            if measured:
                a.plot(x,measured,ls="--",label="Measured — same protocol")
            unfinished=(f==partial or (folder/"failure.json").exists()
                        or (case is not None and case['solver_status']!='COMPLETED_SOLVER_ONLY'))
            a.set(xlabel="Wall displacement (m)" if physical else "Strain",
                  ylabel="Force (kN)" if physical else "Stress (MPa)",
                  title=label+(" partial or unverified response" if unfinished else " cyclic response"))
            b.set(xlabel="Time (s)" if axis=="time_s" else "Protocol step",title="Recorded numerical history")
            a.legend()
            for axis in (a,b):axis.grid(alpha=.25)
            status.set(("Partial or unverified history | " if unfinished else "Numerical study only | ")+str(folder))
            if not unfinished:
                state["curve"]=f
        canvas.draw_idle()
        pane.select(graph)
    def run_selected():
        """Write the selected card to a new run folder and start the native study in the background.

        Does nothing while another run is active; input errors are shown in a message box.
        """
        if state["busy"]:return
        try:
            folder=_create_tab_study(state["card"],project)
        except Exception as exc:
            messagebox.showerror("Native input",str(exc),parent=win)
            return
        state["busy"]=True
        status.set("RUNNING separate native "+model+" process")
        def worker():
            """Run ``parameter_studies`` for the saved card in a subprocess and update the UI."""
            try:
                exit_code=_run_tab_study(folder,model)
                def completed():
                    """Clear the busy flag, display the run folder and flag a non-zero exit code."""
                    state["busy"]=False
                    try:display(folder)
                    except Exception as e:status.set("DISPLAY ERROR: "+str(e))
                    if exit_code:
                        status.set("NATIVE FAILURE; inspect saved logs: "+str(folder))
                win.after(0,completed)
            except Exception as exc:
                error=str(exc)
                def fail():
                    """Clear the busy flag and show the execution failure text."""
                    state["busy"]=False
                    status.set("EXECUTION FAILURE: "+error)
                win.after(0,fail)
        try:
            threading.Thread(target=worker,daemon=True).start()
        except RuntimeError as exc:
            state["busy"]=False
            record_case_status(folder,'FAILED',message=str(exc))
            status.set("EXECUTION FAILURE: "+str(exc))
    def browse():
        """Ask for a result directory and display it."""
        folder=filedialog.askdirectory(parent=win,title="Choose "+model+" result directory")
        if folder:
            try:display(folder)
            except Exception as exc:messagebox.showerror("Result",str(exc),parent=win)
    def source():
        """Open the card source URL in the browser when it is an https address."""
        url=(state["card"] or {}).get("source")
        if isinstance(url,str) and url.startswith("https://"):webbrowser.open(url)
        else:messagebox.showinfo("Paper","Source URL unavailable",parent=win)
    def setup():
        """Open the parameter editor with the current card."""
        from components.validation.parameter_gui import launch
        launch(win,initial_card=state["card"])
    def play():
        p=state["curve"]
        if not p or not p.is_file():
            messagebox.showinfo("Playback","Run or open a complete saved case first",parent=win)
            return
        force=model=="SFI_MVLEM_3D"
        playback(win,p,"Displacement (m)" if force else "Strain",
                 "Force (kN)" if force else "Stress (MPa)",model)
    ttk.Button(top,text="Run selected",command=run_selected).pack(side="left")
    actions=ttk.Frame(frame);actions.pack(fill="x")
    for label,fn in [
        ("Open saved result",browse),("Edit / measured data / fit",setup),
        ("Playback / GIF",play),("Official source",source)]:
        ttk.Button(actions,text=label,command=fn).pack(side="left")
    setcard()
    return state

def install_extra_tabs(book,frames,win,output,set_status,*,project=None):
    """Install the extra material model tabs and the full library tab in the workbench. [REF docs/source/components/validation/expanded_workbench_tabs.py.md (software rule; no external source)]"""
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    panels={model:add_material_tab(book,frames,win,model,project=project) for model in EXTRA_MODELS}
    tools=ttk.Frame(book)
    book.add(tools,text="Full library / calibration")
    frames["Full library / calibration"]=tools
    ttk.Label(tools,text="Eight-component research suite: Concrete01 / Concrete02 / ConcreteCM / Steel02 / SteelMPF / FVD / BRB / SFI-MVLEM-3D.\nPaper inputs, numerical examples and project-verified parameters are NOT equivalent.",wraplength=1100).pack(fill="x",pady=15,padx=10)
    def open_catalog():
        """Open the material catalog window."""
        from components.validation.material_catalog import launch
        launch(win)
    def open_setup():
        """Open the parameter setup window."""
        from components.validation.parameter_gui import launch
        launch(win)
    def open_results():
        """Open the saved-results window for the eight-component suite."""
        from components.validation.research_results_gui import launch
        launch(win)
    def tool_process(cmd,where,title,*,log_file=None):
        folder=Path(where).resolve()
        log=log_file if log_file is not None else folder/"Workbench_Tool.log"
        log_mode="x" if log_file is not None else "w"
        set_status(title+" — native process running")
        def work():
            """Run the command, write its output to the log file and post the result status."""
            try:
                log.parent.mkdir(parents=True,exist_ok=True)
                with log.open(log_mode,encoding="utf-8") as logfile:
                    p=subprocess.run(cmd,cwd=ROOT,stdout=logfile,
                        stderr=subprocess.STDOUT,check=False,
                        creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                result="COMPLETED" if p.returncode==0 else "FAILED — inspect "+str(log)
                win.after(0,lambda:set_status(title+" "+result+" | "+str(folder)))
            except Exception as e:
                msg=str(e)
                win.after(0,lambda:set_status("FAILED "+title+" "+msg))
        threading.Thread(target=work,daemon=True).start()
    def native_devices():
        """Ask for an output folder and run the native FVD/BRB device recorder benchmark script."""
        folder=filedialog.askdirectory(parent=win,title="Select FVD/BRB native output folder")
        if folder:
            tool_process([sys.executable,str(ROOT/"11_NATIVE_DEVICE_BENCHMARK.py"),
                          "--output",folder],folder,"Native device recorder benchmark")
    def fit_fvd():
        """Ask for a measured FVD CSV and a results folder, then run the FVD calibration script."""
        src=filedialog.askopenfilename(parent=win,title="Measured FVD time-displacement-force CSV",filetypes=[("CSV","*.csv")])
        if not src:return
        folder=filedialog.askdirectory(parent=win,title="Parent folder for a new calibration run")
        if folder:
            from components.inputs.export_mirror import require_unlinked_export_path
            try:
                root = require_unlinked_export_path(folder)
            except (OSError, ValueError) as exc:
                set_status(f"Measured FVD fit failed — {exc}")
                return
            out=root/datetime.datetime.now().strftime("FVD_Fit_%Y%m%d_%H%M%S_%f")
            # Leave the run directory empty for the calibration owner's reservation.
            tool_process([sys.executable,str(ROOT/"09_CALIBRATE_FVD_FROM_TEST.py"),
                          src,"--output",str(out)],out,"Measured FVD fit",
                          log_file=out.with_suffix(".log"))
    for name,func in [
        ("Open every catalog material card",open_catalog),
        ("Edit and tune all eight material models",open_setup),
        ("Open eight-component saved results",open_results),
        ("Native FVD / BRB element recorder test",native_devices),
        ("Calibrate FVD against measured CSV",fit_fvd)]:
        ttk.Button(tools,text=name,command=func).pack(fill="x",padx=12,pady=4)
    return panels
