"""Window for the modal time history of all registered record pairs (launcher 45).

[REF docs/source/components/ui/modal_history_gui.py.md]
[REF NBC 105:2025 8.1.1.5, 8.1.3 and 8.1.3.2, pp. 42-43]

It collects the inputs of ``45_MODAL_TIME_HISTORY.py``, runs it in its own process and shows its log. The calculation
and every check of the inputs stay in ``components/linear_time_history/modal_history.py``.
"""
from __future__ import annotations

import datetime
from pathlib import Path

MODULE_ID = "modal_time_history"
ALL_PAIRS = "All eight pairs"


def command_lines(values):
    """Arguments of launcher 45, one per line as ``studio_workflow.start_numbered_command`` takes them.

    [REF docs/programs/MODAL_TIME_HISTORY.md]
    """
    lines = ["--mrsm-dir", values["mrsm_dir"], "--output-dir", values["output_dir"], "--state", values["state"],
             "--r-mu", f"{float(values['r_mu']):g}", "--damping-percent", f"{float(values['damping_percent']):g}"]
    if values["event"] != ALL_PAIRS:
        lines += ["--events", values["event"]]
    if values.get("model_folder"):
        lines += ["--model-folder", values["model_folder"]]
    if not values["case_tables"]:
        lines.append("--suite-tables-only")
    if not values["static_correction"]:
        lines.append("--no-static-correction")
    if any(not str(line).strip() or "\n" in str(line) for line in lines):
        raise ValueError("Choose the response spectrum output folder and an output folder.")
    return lines


def launch(parent, folder=None):
    """Open the window. ``folder`` is the assembled project, used for the output folder and the Studio run list.

    [REF docs/source/components/ui/modal_history_gui.py.md]
    """
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    from components.inputs.output_layout import owned_run_destination
    from components.linear_time_history.modal_history import EVENT_FOLDERS
    from components.ui import studio_workflow
    from components.ui.output_folder import add_open_output_button

    win = tk.Toplevel(parent)
    win.title("45 - Modal time history of all records - NBC 105:2025 chapter 8")
    win.geometry("980x640")
    ttk.Label(win, wraplength=940, justify="left", text=(
        "Solves every matched pair in both orientations from a finished response spectrum run of the same model. It writes the "
        "component, member, support and storey demands of every case and the suite value of 8.1.3. "
        "Linear elastic: no yielding, damper or uplift.")).pack(anchor="w", padx=10, pady=8)
    form = ttk.Frame(win)
    form.pack(fill="x", padx=10)
    form.columnconfigure(1, weight=1)
    values = dict(mrsm_dir=tk.StringVar(win), model_folder=tk.StringVar(win, value=str(folder or "")), output_dir=tk.StringVar(win),
                  state=tk.StringVar(win, value="ULS"), r_mu=tk.StringVar(win, value="3.5"),
                  damping_percent=tk.StringVar(win, value="5"), event=tk.StringVar(win, value=ALL_PAIRS),
                  case_tables=tk.BooleanVar(win, value=True), static_correction=tk.BooleanVar(win, value=True))

    def browse(key):
        path = filedialog.askdirectory(parent=win)
        if path:
            values[key].set(path)
    for row, (key, label) in enumerate((("mrsm_dir", "Response spectrum output (MRSM_Results_V132.json)"),
                                        ("model_folder", "Assembled project (optional, lists the run in Studio)"),
                                        ("output_dir", "Output folder (blank: new folder in the project)"))):
        ttk.Label(form, text=label).grid(row=row, column=0, sticky="w", pady=3)
        ttk.Entry(form, textvariable=values[key]).grid(row=row, column=1, sticky="ew", padx=6)
        ttk.Button(form, text="Browse", command=lambda key=key: browse(key)).grid(row=row, column=2)
    options = ttk.Frame(win)
    options.pack(fill="x", padx=10, pady=6)
    for label, key, choices, width in (("Limit state", "state", ("ULS", "SLS"), 6), ("Ductility factor R\u03bc", "r_mu", None, 6),
                                       ("Damping (%), at most 5", "damping_percent", None, 6),
                                       ("Records", "event", (ALL_PAIRS, *EVENT_FOLDERS), 16)):
        ttk.Label(options, text=label).pack(side="left", padx=(0, 4))
        box = (ttk.Combobox(options, textvariable=values[key], values=choices, state="readonly", width=width) if choices
               else ttk.Entry(options, textvariable=values[key], width=width))
        box.pack(side="left", padx=(0, 12))
    ttk.Checkbutton(win, text="Write the tables of every single case (about 15 MB each)", variable=values["case_tables"]).pack(anchor="w", padx=10)
    ttk.Checkbutton(win, text="Add the static response of the truncated modes", variable=values["static_correction"]).pack(anchor="w", padx=10)
    bar = ttk.Frame(win)
    bar.pack(fill="x", padx=10, pady=6)
    log = tk.Text(win, height=18, wrap="none", font=("Consolas", 9))
    log.pack(fill="both", expand=True, padx=10, pady=(0, 10))
    active = dict(process=None, log=None, read=0)

    def write(text):
        log.insert("end", text)
        log.see("end")

    def start():
        if active["process"] is not None:
            return
        try:
            chosen = {key: variable.get() for key, variable in values.items()}
            if not chosen["output_dir"].strip() and chosen["model_folder"].strip():
                base = owned_run_destination(Path(chosen["model_folder"]), "LTHA", "MODAL_LTHA_" + chosen["state"])
                chosen["output_dir"] = str(base / datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
                values["output_dir"].set(chosen["output_dir"])
            process, path = studio_workflow.start_numbered_command(
                MODULE_ID, None, "\n".join(command_lines(chosen)), chosen["model_folder"].strip() or None)
        except (OSError, ValueError) as error:
            messagebox.showerror("Modal time history", str(error), parent=win)
            return
        active.update(process=process, log=path, read=0)
        run.configure(state="disabled")
        write(f"[START] {path}\n")
        win.after(300, poll)

    def poll():
        code = active["process"].poll()
        with active["log"].open("rb") as stream:
            stream.seek(active["read"])
            text = stream.read()
        active["read"] += len(text)
        write(text.decode("utf-8", "replace").replace("\r\n", "\n"))
        if code is None:
            win.after(300, poll)
            return
        active["process"] = None
        run.configure(state="normal")
        write("[COMPLETED]\n" if code == 0 else f"[FAILED] exit code {code}\n")

    def figure():
        path = Path(values["output_dir"].get()) / f"{values['state'].get()}_Modal_LTHA_vs_MRSM.png"
        if not path.is_file():
            messagebox.showinfo("Modal time history", "Run the analysis first.", parent=win)
            return
        view = tk.Toplevel(win)
        view.title(path.name)
        view.picture = tk.PhotoImage(master=view, file=str(path)).subsample(2)
        ttk.Label(view, image=view.picture).pack()

    run = ttk.Button(bar, text="Run", command=start)
    run.pack(side="left")
    ttk.Button(bar, text="Comparison with the response spectrum", command=figure).pack(side="left", padx=8)
    add_open_output_button(bar, values["output_dir"], window=win, padx=8)
    win.modal_history = dict(values=values, start=start, figure=figure, active=active, log=log)
    return win
