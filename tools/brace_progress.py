"""Read-only linear and building trial monitor. See REPORTS/STUDIES/Anchored480/README.md."""
from datetime import datetime
from functools import lru_cache
import json
from pathlib import Path
import sys

from components.model.outrigger_layout import CONFIG, MODEL
from components.model.run_all_checks import STATUS, latest_run
from components.shared.file_hashing import sha256_file


@lru_cache(maxsize=32)
def digest(path, stamp, size):
    return sha256_file(path)


def current(path):
    stat = path.stat()
    return digest(path,stat.st_mtime_ns,stat.st_size)


def building(folder,sha):
    files = sorted((folder/"07_NONLINEAR_TIME_HISTORY").glob("DAMPED_OUTRIGGER/*/Progress.json"),
                   key=lambda p:p.stat().st_mtime_ns,reverse=True)
    for file in files:
        data = json.loads(file.read_bytes())
        if data.get("model_sha256")!=sha:
            continue
        label = f"{data.get('event','')} {data.get('orientation','')}"
        cases = sorted(file.parent.glob("NONLINEAR_RC/*/Case_Summary.json"))
        done = []
        for p in cases:
            info = json.loads(p.read_bytes())
            if info.get("model_sha256")==sha:
                done.append(str(info["status"]))
        return label+" "+(", ".join(done) if done else str(data.get("status","No status")))
    return "No matching run recorded"


def stage_name(job):
    """Do not infer an active process from a saved RUNNING label alone."""
    import psutil
    pid = job.get("pid")
    if not pid:
        return "Check "+job["key"]
    try:
        process = psutil.Process(int(pid))
        if process.create_time()>job["started"]+30 or not process.is_running():
            return "Stopped "+job["key"]
    except psutil.NoSuchProcess:
        return "Stopped "+job["key"]
    except psutil.AccessDenied:
        return "Check "+job["key"]
    return job["key"]


def progress(folder):
    if not (folder/MODEL).is_file():
        return "No model","—","—","—","—"
    sha = current(folder/MODEL)
    history = building(folder,sha)
    run = latest_run(folder)
    if not run:
        return "Built","—","Waiting","—",history
    data = json.loads((run/STATUS).read_bytes())
    if data["model_sha256"]!=sha or data["config_sha256"]!=current(folder/CONFIG):
        return "Stale run","—","—","—",history
    jobs = data["jobs"]
    count = sum(v["status"]=="DONE" for v in jobs)
    active = ", ".join(stage_name(j) for j in jobs if j["status"]=="RUNNING")
    stage = active or data["status"]
    design = next((j for j in jobs if j["key"]=="DESIGN" and j["status"]=="DONE"),None)
    use,flags = "Pending","—"
    if design:
        path = (Path(design["output"])/"Reinforcement_Design.json").resolve()
        if not path.is_relative_to(folder.resolve()):
            raise ValueError("Check design path")
        result = json.loads(path.read_bytes())
        if result["model_sha256"]!=sha:
            raise ValueError("Stale design")
        summary = result["summary"]
        braces = summary["braces"]
        use = f"{braces['highest_use']:.5f}" if braces["designed"] else "None"
        flags = str(sum(int(item["not_satisfied"]) for item in summary.values() if "not_satisfied" in item))
    return stage,f"{count}/{len(jobs)}",use,flags,history


def main(roots):
    import tkinter as tk
    from tkinter import ttk
    app = tk.Tk()
    app.title("Brace and building checks")
    ttk.Label(app,text="  /  ".join(p.name for p in roots),font=("Segoe UI",14,"bold")).pack(anchor="w",padx=14,pady=10)
    cols = ("Layout","Latest linear stage","Done","Brace use","Design flags","Latest building trial")
    tree = ttk.Treeview(app,columns=cols,show="headings",height=7*len(roots))
    for c,w in zip(cols,(125,245,65,95,100,400)):
        tree.heading(c,text=c)
        tree.column(c,width=w,anchor="w")
    tree.pack(fill="both",expand=True,padx=14)
    cases = [(str(k)+"_"+str(i),p/f"M{i}") for k,p in enumerate(roots) for i in range(7)]
    for key,_ in cases:
        tree.insert("","end",iid=key)
    note = ttk.Label(app)
    note.pack(anchor="w",padx=14,pady=8)
    ttk.Label(app,text="Read-only • Stage completion counts solver jobs. Design flags come from the linear design summary. "
              "A truncated trial or completed process does not establish NLTHA acceptance.",wraplength=850).pack(anchor="w",padx=14,pady=8)

    def refresh():
        for key,folder in cases:
            label = folder.parent.name.split("_")[-1]+" / "+folder.name
            try:
                row = progress(folder)
            except (ValueError,KeyError,TypeError,OSError,RuntimeError) as error:
                row = ("Check files","—","—","—",str(error)[:90])
            tree.item(key,values=(label,*row))
        note.config(text="Read at "+datetime.now().strftime("%H:%M:%S")+"   •   Refreshes every 20 seconds   •   "+str(roots[0].parent))
        app.after(20000,refresh)
    app.after(100,refresh)
    app.mainloop()


if __name__=="__main__":
    main([Path(v).resolve(strict=True) for v in sys.argv[1:]])
