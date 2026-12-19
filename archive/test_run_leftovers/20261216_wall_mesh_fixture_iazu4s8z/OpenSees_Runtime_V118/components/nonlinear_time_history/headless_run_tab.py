"""Exploratory full-record NLTHA run tab: command building, config checks and a Tk tab.

[REF docs/validation/20261210_FIRST_FULL_NLTHA_EXPLORATORY_RUN.md]
[REF docs/source/components/nonlinear_time_history/headless_run_tab.py.md]

The tab only wraps ``tools/run_nltha_headless.py`` (preflight, trial, plan, run). It does not
set ``approved_for_nltha``, does not change any gate and labels every result exploratory.
The pure helpers (no Tk) are unit-tested; Tk is imported only inside ``build_tab``.
"""
import json
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "tools" / "run_nltha_headless.py"
TEMPLATE = ROOT / "engineering" / "run_configs" / "RunConfig_KOBE_FULL_EXPLORATORY_NLWALLS_20261202.json"
EXPLORATORY_LABEL = ("EXPLORATORY: literature values (PEER 2015/12), not project-calibrated. "
                     "Engineering acceptance NOT_VERIFIED; the production readiness gate is not passed or bypassed.")
TRIAL_DURATION_S = 0.05
FIRST_FULL_RUN_DT_S = 0.01  # NBC 105:2025 9.3.2.4 upper bound for the shipped Kobe record
PLACEHOLDER = "EDIT_ME"


def config_problems(config):
    """List reasons a RunConfig cannot be launched yet. Empty list means launchable.

    [REF docs/source/components/nonlinear_time_history/headless_run_tab.py.md]
    """
    problems = []
    for key in ("model_folder", "output_dir"):
        value = str(config.get(key, ""))
        if not value or PLACEHOLDER in value:
            problems.append(key + " is not set")
    model = str(config.get("model_folder", ""))
    if model and PLACEHOLDER not in model and not Path(model).is_dir():
        problems.append("model_folder does not exist: " + model)
    out = str(config.get("output_dir", ""))
    if out and model and Path(out).resolve() == Path(model).resolve():
        problems.append("output_dir must differ from model_folder")
    for key in ("x_path", "y_path"):
        path = Path(str(config.get(key, "")))
        if not (path if path.is_absolute() else ROOT / path).is_file():
            problems.append(key + " file not found: " + str(path))
    dt = config.get("dt_s")
    if not isinstance(dt, (int, float)) or dt <= 0:
        problems.append("dt_s must be a positive number")
    return problems


def trial_config(config, duration_s=TRIAL_DURATION_S):
    """Copy of a RunConfig limited to a short trial for measuring seconds per step.

    [REF docs/source/components/nonlinear_time_history/headless_run_tab.py.md]
    """
    copy = dict(config)
    copy["duration_s"] = float(duration_s)
    return copy


def first_full_run_config(config):
    """Copy of a RunConfig for the first full record: full duration and dt_s 0.01.

    [REF docs/source/components/nonlinear_time_history/headless_run_tab.py.md]
    """
    copy = dict(config)
    copy.pop("duration_s", None)
    copy["dt_s"] = FIRST_FULL_RUN_DT_S
    return copy


def build_command(action, *, model_folder=None, config_path=None, output_root=None,
                  seconds_per_step=None, gravity_seconds=None, allow_long=False,
                  python=None):
    """argv for one runner action: preflight | plan | run.

    [REF docs/source/components/nonlinear_time_history/headless_run_tab.py.md]
    """
    if action not in ("preflight", "plan", "run"):
        raise ValueError("action must be preflight, plan or run")
    argv = [python or sys.executable, str(RUNNER), action]
    if action == "preflight":
        if not model_folder:
            raise ValueError("preflight needs model_folder")
        return argv + [str(model_folder)]
    if not config_path:
        raise ValueError(action + " needs config_path")
    argv.append(str(config_path))
    if action == "run" and output_root:
        argv += ["--output-root", str(output_root)]
    if seconds_per_step:
        argv += ["--seconds-per-step", str(seconds_per_step)]
    if gravity_seconds and action == "plan":
        argv += ["--gravity-seconds", str(gravity_seconds)]
    if action == "run" and allow_long:
        argv.append("--allow-long")
    return argv


def write_config(config, path):
    """Write a RunConfig to a new or existing local file (never the shipped template).

    [REF docs/source/components/nonlinear_time_history/headless_run_tab.py.md]
    """
    path = Path(path)
    if path.resolve() == TEMPLATE.resolve():
        raise ValueError("refusing to overwrite the shipped template; save a local copy")
    path.write_text(json.dumps(config, indent=1), encoding="utf-8")
    return path


def build_tab(parent):
    """Tk frame with config fields, action buttons and a live log. Returns the frame.

    [REF docs/source/components/nonlinear_time_history/headless_run_tab.py.md]
    """
    import tkinter as tk
    from tkinter import filedialog, ttk

    frame = ttk.Frame(parent)
    state = {"proc": None}
    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    vars_ = {k: tk.StringVar(value=str(template.get(k, ""))) for k in ("model_folder", "output_dir", "dt_s")}
    vars_["seconds_per_step"] = tk.StringVar(value="")
    vars_["config_file"] = tk.StringVar(value="")
    ttk.Label(frame, text=EXPLORATORY_LABEL, foreground="#9a3412", wraplength=1000).pack(fill="x", padx=8, pady=6)
    grid = ttk.Frame(frame); grid.pack(fill="x", padx=8)
    labels = (("model_folder", "Verified rebuild (model folder)", True), ("output_dir", "Output folder (new, separate)", True),
              ("dt_s", "dt_s (first full run: 0.01)", False), ("seconds_per_step", "Measured s per step (after trial)", False))
    for row, (key, text, browse) in enumerate(labels):
        ttk.Label(grid, text=text).grid(row=row, column=0, sticky="w", pady=2)
        ttk.Entry(grid, textvariable=vars_[key], width=90).grid(row=row, column=1, sticky="we", padx=4)
        if browse:
            ttk.Button(grid, text="Browse", command=lambda k=key: vars_[k].set(filedialog.askdirectory() or vars_[k].get())).grid(row=row, column=2)
    grid.columnconfigure(1, weight=1)
    log = tk.Text(frame, height=24, bg="#0b1220", fg="#dbeafe", font=("Cascadia Mono", 9), wrap="none")

    def say(text):
        log.after(0, lambda: (log.insert("end", text), log.see("end")))

    def current_config(full):
        config = dict(template)
        config["model_folder"] = vars_["model_folder"].get().strip()
        config["output_dir"] = vars_["output_dir"].get().strip()
        try:
            config["dt_s"] = float(vars_["dt_s"].get())
        except ValueError:
            config["dt_s"] = 0
        return config

    def launch(argv, label):
        if state["proc"] is not None:
            say("[BUSY] a run is already active; stop it first\n"); return
        say("\n$ " + " ".join(argv) + "\n")

        def work():
            try:
                proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=str(ROOT))
                state["proc"] = proc
                for line in proc.stdout:
                    say(line)
                say("[" + label + " exit " + str(proc.wait()) + "] " + EXPLORATORY_LABEL + "\n")
            finally:
                state["proc"] = None
        threading.Thread(target=work, daemon=True).start()

    def local_config(config, name):
        problems = config_problems(config)
        if problems:
            say("[NOT LAUNCHED] " + "; ".join(problems) + "\n"); return None
        out = Path(config["output_dir"]); out.mkdir(parents=True, exist_ok=True)
        return write_config(config, out.parent / (out.name + "_" + name + ".json"))

    def do_preflight():
        folder = vars_["model_folder"].get().strip()
        if not folder or PLACEHOLDER in folder:
            say("[NOT LAUNCHED] model_folder is not set\n"); return
        launch(build_command("preflight", model_folder=folder), "preflight")

    def do_trial():
        path = local_config(trial_config(current_config(False)), "trial")
        if path:
            launch(build_command("run", config_path=path), "trial")

    def do_plan():
        path = local_config(current_config(True), "plan")
        sps = vars_["seconds_per_step"].get().strip() or None
        if path:
            launch(build_command("plan", config_path=path, seconds_per_step=sps), "plan")

    def do_run():
        cfg = current_config(True); cfg.pop("duration_s", None)
        path = local_config(cfg, "full")
        sps = vars_["seconds_per_step"].get().strip() or None
        if path:
            launch(build_command("run", config_path=path, seconds_per_step=sps, allow_long=True), "full run")

    def do_stop():
        proc = state["proc"]
        if proc is not None:
            proc.terminate(); say("[STOP requested for the run this tab started]\n")

    bar = ttk.Frame(frame); bar.pack(fill="x", padx=8, pady=6)
    for text, cmd in (("1 Preflight", do_preflight), ("2 Trial 0.05 s", do_trial), ("3 Plan (hours)", do_plan),
                      ("4 Run full record (exploratory)", do_run), ("Stop", do_stop)):
        ttk.Button(bar, text=text, command=cmd).pack(side="left", padx=4)
    log.pack(fill="both", expand=True, padx=8, pady=4)
    return frame
