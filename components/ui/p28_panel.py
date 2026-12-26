"""Launch a verified, isolated whole-building comparison. No history solver.
[REF docs/validation/P28_LINEAR.md]
"""

import os
import subprocess
import sys
import tempfile
import webbrowser
from pathlib import Path


def open_panel(case):
    from components.ui.opensees_studio_module import _same_case
    from components.ui.r90_plated_ifc import _matches

    if not _matches(_same_case(case)):
        raise ValueError("Open a current P28 / R90 layout first.")
    subprocess.Popen(
        [sys.executable, "-m", "components.ui.p28_panel", str(case.root)],
        cwd=Path(__file__).resolve().parents[2],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def show(window, case):
    from tkinter import StringVar, messagebox, ttk

    from components.nbc105.p28_review import page
    from components.ui.r90_plated_ifc import page as ifc

    window.title("P28  /  M0–M6  •  Whole-building checks")
    outer = ttk.Frame(window, padding=18)
    outer.pack(fill="both", expand=True)
    ttk.Label(
        outer,
        text="28 mm wall plate   /   90 × 14 mm ribs",
        font=("Segoe UI", 14, "bold"),
    ).pack(anchor="w")
    ttk.Label(
        outer,
        text=f"{case.root.name}   ·   {case.model_sha256[:12]}    |    Explicit coupling beams    |    Fixed openings",
    ).pack(anchor="w", pady=(4, 12))
    status = StringVar(
        value="Saved observations only. Open a report to check its run dates."
    )

    def link(get):
        try:
            report = get(case)
            if not report or not report.exists():
                raise ValueError(
                    "No complete report for the selected source. Rebuild the matching study."
                )
            webbrowser.open(report.as_uri())
        except (ValueError, OSError, KeyError) as error:
            messagebox.showerror("P28", str(error), parent=window)

    links = ttk.Frame(outer)
    links.pack(fill="x")
    for label, func in [
        ("Member and interaction results", page),
        ("Revit host and plates", ifc),
    ]:
        ttk.Button(links, text=label, command=lambda f=func: link(f)).pack(
            side="left", padx=(0, 8)
        )
    ttk.Label(
        outer,
        wraplength=510,
        justify="left",
        text="Open the results for the revised roof cage, connector checks and linked IFC layers. The 70 × 18 comparison retains the same brace area. Local buckling and composite transfer remain under review.",
    ).pack(anchor="w", pady=14)
    box = ttk.LabelFrame(outer, text="New analysis  ·  all seven layouts", padding=12)
    box.pack(fill="x")
    ttk.Label(
        box,
        wraplength=480,
        justify="left",
        text="Full D + L, initial P–Δ, ESM and MRSM at ULS and SLS, signed member checks, M1 and M6 sensitivities and static recorders. Reads finished motion files. Starts no time histories.",
    ).pack(anchor="w")
    job = {}

    def poll():
        code = job["process"].poll()
        if code is None:
            with job["log"].open("rb") as f:
                f.seek(max(0, job["log"].stat().st_size - 4096))
                lines = f.read().decode("utf8", "replace").strip().splitlines()
            if not job["stop"].exists():
                status.set(lines[-1][:160] if lines else "Preparing verified scripts…")
            window.after(1200, poll)
        else:
            run.configure(state="normal")
            stop.configure(state="disabled")
            status.set(
                "Complete. Open the new results above."
                if code == 0
                else "Stopped. See the log for the last completed job."
            )

    def begin():
        folder = Path(tempfile.mkdtemp(prefix="P28-"))
        job.update(log=folder / "run.log", stop=folder / "stop")
        env = dict(
            os.environ,
            PYTHONUTF8="1",
            MKL_THREADING_LAYER="SEQUENTIAL",
            OPENBLAS_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
        )
        with job["log"].open("wb") as stream:
            job["process"] = subprocess.Popen(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    "-u",
                    "-m",
                    "components.nbc105.p28_pipeline",
                    str(case.root.parent),
                    "--stop",
                    str(job["stop"]),
                ],
                cwd=Path(__file__).resolve().parents[2],
                env=env,
                stdout=stream,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        run.configure(state="disabled")
        stop.configure(state="normal")
        log.configure(state="normal")
        poll()

    def request_stop():
        job["stop"].touch()
        status.set("Stopping after the active jobs finish…")

    bar = ttk.Frame(box)
    bar.pack(anchor="w", pady=(10, 0))
    run = ttk.Button(bar, text="Run M0–M6", command=begin)
    stop = ttk.Button(
        bar, text="Stop after current jobs", command=request_stop, state="disabled"
    )
    log = ttk.Button(
        bar, text="Open log", command=lambda: os.startfile(job["log"]), state="disabled"
    )
    for button in (run, stop, log):
        button.pack(side="left", padx=4)
    ttk.Label(outer, textvariable=status, wraplength=510, foreground="#305773").pack(
        anchor="w", pady=(12, 0)
    )

    def close():
        if job.get("process") and job["process"].poll() is None:
            messagebox.showinfo(
                "P28",
                "Use Stop or wait for the current queue before closing.",
                parent=window,
            )
        else:
            window.destroy()

    window.protocol("WM_DELETE_WINDOW", close)


if __name__ == "__main__":
    import tkinter as tk

    from components.ui.opensees_studio_case import load_case

    window = tk.Tk()
    show(window, load_case(Path(sys.argv[1])))
    window.mainloop()
