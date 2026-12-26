"""Launch a verified, isolated whole-building comparison. No history solver.
[REF docs/validation/P28_LINEAR.md]
[REF docs/validation/P28_JOINT.md]
[REF docs/validation/P28_DETAIL.md]
"""

import os
import subprocess
import sys
import tempfile
import webbrowser
from pathlib import Path


def _check_case(case):
    from components.ui.opensees_studio_module import _same_case
    from components.ui.r90_plated_ifc import _matches

    if not _matches(_same_case(case)):
        raise ValueError("Open a current P28 / R90 layout first.")


def open_panel(case):
    """Open the comparison window of a case in its own process. [REF docs/validation/P28_LINEAR.md]"""
    _check_case(case)
    subprocess.Popen(
        [sys.executable, "-m", "components.ui.p28_panel", str(case.root)],
        cwd=Path(__file__).resolve().parents[2],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def show(window, case):
    """Build the comparison window. [REF docs/validation/P28_LINEAR.md]"""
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

    def joint_page(selected):
        from components.nbc105.p28_joint_report import page as report

        return report(selected)

    def detail_page(selected):
        from components.nbc105.p28_detail_report import page as report

        return report(selected)

    def link(get):
        try:
            report = get(case)
            if not report or not report.exists():
                raise ValueError(
                    "No complete report for the selected source. Rebuild the matching study."
                )
            webbrowser.open(report.as_uri())
        except (ValueError, OSError, KeyError, ImportError) as error:
            messagebox.showerror("P28", str(error), parent=window)

    links = ttk.Frame(outer)
    links.pack(fill="x")
    for label, func in [
        ("Ribs & connectors", joint_page),
        ("Sizes & confinement", detail_page),
        ("Baseline results", page),
        ("Revit host and plates", ifc),
    ]:
        ttk.Button(links, text=label, command=lambda f=func: link(f)).pack(
            side="left", padx=(0, 8)
        )
    ttk.Label(
        outer,
        wraplength=510,
        justify="left",
        text="Review the current sections, beam and column trials, connector demands and saved motion windows. All alternatives remain under review.",
    ).pack(anchor="w", pady=14)
    box = ttk.LabelFrame(outer, text="New analysis  ·  all seven layouts", padding=12)
    box.pack(fill="x")
    ttk.Label(
        box,
        wraplength=480,
        justify="left",
        text=(
            "1. Run the M0–M6 baseline for full D + L, initial P–Δ, ULS and SLS "
            "ESM and MRSM, member checks and static recorders.\n\n"
            "2. Use the completed baseline for the joint study across M0–M6 "
            "and the M1 and M6 crossover trials.\n\n"
            "3. Check detailing against the pinned P28 force sets and read saved motion windows. These jobs never start time histories."
        ),
    ).pack(anchor="w")
    job = {}

    def poll():
        code = job["process"].poll()
        if code is None:
            with job["log"].open("rb") as f:
                f.seek(max(0, job["log"].stat().st_size - 4096))
                lines = f.read().decode("utf8", "replace").strip().splitlines()
            if not job["stop"].exists():
                progress = lines[-1][:160] if lines else "Preparing verified scripts…"
                status.set(f"{job['label']} · {progress}")
            window.after(1200, poll)
        else:
            run.configure(state="normal")
            joint.configure(state="normal")
            detail.configure(state="normal")
            stop.configure(state="disabled")
            if job["stop"].exists():
                result = "Stop requested. Check the log for the last completed job."
            elif code:
                result = f"Failed (exit {code}). Open the log for details."
            else:
                result = "Complete. Open the new results above."
            status.set(f"{job['label']} · {result}")

    def begin(study=False):
        try:
            _check_case(case)
            if study and not page(case):
                raise ValueError(
                    "Complete the matching M0–M6 baseline before the joint study."
                )
            if study == "detail" and not joint_page(case):
                raise ValueError("Open a matching completed joint study first.")
            launch(study)
        except (ValueError, OSError, KeyError) as error:
            messagebox.showerror("P28", str(error), parent=window)

    def launch(study):
        folder = Path(tempfile.mkdtemp(prefix="P28-"))
        path = folder / "run.log"
        marker = folder / "stop"
        module = (
            "components.nbc105.p28_detail_report"
            if study == "detail"
            else "components.nbc105.p28_joint_report"
            if study
            else "components.nbc105.p28_pipeline"
        )
        env = dict(
            os.environ,
            PYTHONUTF8="1",
            MKL_THREADING_LAYER="SEQUENTIAL",
            OPENBLAS_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
        )
        with path.open("wb") as stream:
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    "-u",
                    "-m",
                    module,
                    str(case.root.parent),
                    "--stop",
                    str(marker),
                ],
                cwd=Path(__file__).resolve().parents[2],
                env=env,
                stdout=stream,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        job.update(
            log=path,
            stop=marker,
            process=process,
            label="Detail checks"
            if study == "detail"
            else "Joint study"
            if study
            else "Baseline",
        )
        run.configure(state="disabled")
        joint.configure(state="disabled")
        detail.configure(state="disabled")
        stop.configure(state="normal")
        log.configure(state="normal")
        poll()

    def request_stop():
        job["stop"].touch()
        stop.configure(state="disabled")
        status.set(f"{job['label']} · Stopping after the active jobs finish…")

    bar = ttk.Frame(box)
    bar.pack(anchor="w", pady=(10, 0))
    run = ttk.Button(bar, text="Run M0–M6 baseline", command=begin)
    joint = ttk.Button(bar, text="Run joint study", command=lambda: begin(True))
    detail = ttk.Button(bar, text="Check detailing", command=lambda: begin("detail"))
    stop = ttk.Button(
        bar, text="Stop after current jobs", command=request_stop, state="disabled"
    )
    log = ttk.Button(
        bar, text="Open log", command=lambda: os.startfile(job["log"]), state="disabled"
    )
    for button in (run, joint, detail, stop, log):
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
