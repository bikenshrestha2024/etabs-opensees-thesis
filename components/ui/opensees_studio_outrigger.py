"""Shared M0–M6 layout controls for the converter and both Studio editions.

[REF docs/source/components/ui/opensees_studio_outrigger.py.md]
"""

import json
from pathlib import Path
import subprocess
import sys
from time import time_ns

from components.inputs.export_mirror import require_unlinked_export_path
from components.model import outrigger_layout as layout
from components.nonlinear_time_history.variant_comparison import VARIANTS


ACTION = "OUTRIGGER_LAYOUT"
LABEL = "Outrigger layouts M0–M6"


def open_layout(parent, case):
    """Select target levels and build a new export in a background process.

    [REF docs/source/components/ui/opensees_studio_outrigger.py.md]
    """
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    from components.ui.opensees_studio_module import _same_case

    config = json.loads(case.config_path.read_bytes())
    variant = config.get("outrigger_layout")
    source = case.root
    source_model_sha = case.model_sha256
    if variant:
        from components.shared.file_hashing import sha256_file

        source = require_unlinked_export_path(Path(variant["source_export"]))
        source_model_sha = variant["source_sha256"][layout.MODEL]
        if any(sha256_file(require_unlinked_export_path(source / name)) != digest
               for name, digest in variant["source_sha256"].items()):
            raise ValueError("The original truss template changed. Reopen its revised export.")
    win = tk.Toplevel(parent)
    win.title(LABEL)
    ttk.Label(win, text="Storey 13 template").grid(row=0, column=0, sticky="w", padx=10, pady=(10, 3))
    ttk.Label(win, text=str(source), wraplength=600).grid(row=0, column=1, sticky="w", padx=10, pady=(10, 3))
    presets = {f"{key} · {value}": key for key, value in VARIANTS.items()}
    preset = tk.StringVar()
    choose_preset = ttk.Combobox(win, state="readonly", values=tuple(presets), textvariable=preset, width=45)
    ttk.Label(win, text="Preset").grid(row=1, column=0, sticky="w", padx=10)
    choose_preset.grid(row=1, column=1, sticky="ew", padx=10)
    selected = {storey: tk.BooleanVar(value=storey in (variant or {}).get("storeys", [13]))
                for storey in layout.STOREYS}
    previous_belts = (variant or {}).get("belt_storeys")
    if previous_belts is None:
        previous_belts = (variant or {}).get("storeys", [13]) if (variant or {}).get("belt", True) else []
    belts = {storey: tk.BooleanVar(value=storey in previous_belts) for storey in layout.STOREYS}
    cap = tk.BooleanVar(value=(variant or {}).get("cap", True))
    damped = tk.BooleanVar(value=(variant or {}).get("damped", False))
    status = tk.StringVar()
    out = None
    running = None

    def options():
        levels = tuple(level for level, checked in selected.items() if checked.get())
        belt_levels = tuple(level for level in levels if belts[level].get())
        return levels, belt_levels, cap.get(), damped.get()

    def refresh():
        levels, belt_levels, use_cap, use_fvd = options()
        key = layout.layout_name(levels, bool(belt_levels), use_cap, use_fvd, belt_levels)
        preset.set(next((label for label, model in presets.items() if model == key), key))
        qualifier = " · FVD assignment review required" if use_fvd else ""
        status.set("Proposed layout · " + key + qualifier)

    def pick_preset(_event):
        key = presets.get(preset.get())
        if key is None:
            return
        if key == "M0":
            for checked in selected.values():
                checked.set(False)
        elif not options()[0]:
            selected[13].set(True)
        use_belt, use_cap, use_fvd = layout.PRESETS[key]
        for level, checked in belts.items():
            checked.set(use_belt and selected[level].get())
        cap.set(use_cap)
        damped.set(use_fvd)
        refresh()

    def set_storeys(levels):
        for level, checked in selected.items():
            checked.set(level in levels)
            if level not in levels:
                belts[level].set(False)
        refresh()

    def set_belts(on):
        for level, checked in belts.items():
            if selected[level].get():
                checked.set(on)
        refresh()

    def set_cap(on):
        cap.set(on)
        refresh()

    def drop_unselected_belts():
        for level, checked in belts.items():
            if not selected[level].get():
                checked.set(False)
        refresh()

    choose_preset.bind("<<ComboboxSelected>>", pick_preset)
    ttk.Label(win, text="Outrigger storeys").grid(row=2, column=0, sticky="w", padx=10)
    floors = ttk.Frame(win)
    floors.grid(row=2, column=1, sticky="w", padx=8, pady=4)
    editable = [choose_preset]
    for index, (level, checked) in enumerate(selected.items()):
        button = ttk.Checkbutton(floors, text=str(level), variable=checked, command=drop_unselected_belts)
        button.grid(row=index // 6, column=index % 6, sticky="w", padx=3)
        editable.append(button)
    ttk.Label(win, text="Belt truss at storey").grid(row=3, column=0, sticky="w", padx=10)
    belt_frame = ttk.Frame(win)
    belt_frame.grid(row=3, column=1, sticky="w", padx=8, pady=4)
    for index, (level, checked) in enumerate(belts.items()):
        button = ttk.Checkbutton(belt_frame, text=str(level), variable=checked, command=refresh)
        button.grid(row=index // 6, column=index % 6, sticky="w", padx=3)
        editable.append(button)
    ttk.Label(win, text="Quick edit").grid(row=4, column=0, sticky="w", padx=10)
    quick = ttk.Frame(win)
    quick.grid(row=4, column=1, sticky="w", padx=8, pady=2)
    for label, command in (
            ("Replicate 13 to all", lambda: set_storeys(layout.STOREYS)), ("Storey 13 only", lambda: set_storeys((13,))),
            ("Add belt", lambda: set_belts(True)), ("Remove belt", lambda: set_belts(False)),
            ("Add cap", lambda: set_cap(True)), ("Remove cap", lambda: set_cap(False))):
        button = ttk.Button(quick, text=label, command=command)
        button.pack(side="left", padx=2)
        editable.append(button)
    button = ttk.Checkbutton(win, text="Damped layout", variable=damped, command=refresh)
    button.grid(row=5, column=1, sticky="w", padx=8)
    editable.append(button)

    def open_export():
        from components.ui.opensees_studio_module import launch

        launch(win, out)

    def poll(log):
        nonlocal running
        rc = running.poll()
        if rc is None:
            with log.open("rb") as reader:
                reader.seek(max(0, log.stat().st_size - 4096))
                lines = reader.read().decode("utf-8", errors="replace").splitlines()
            if lines:
                status.set(lines[-1])
            win.after(700, poll, log)
            return
        running = None
        build_button.configure(state="normal")
        for button in editable:
            button.state(["!disabled"])
        if rc == 0 and (out / layout.RECEIPT).is_file():
            status.set(f"Saved {out.name}. Open the variant to review the load and member inventory.")
            view_button.configure(state="normal")
        else:
            status.set(f"Assembly stopped. Review {log.name} in the selected output folder.")

    def build():
        nonlocal out, running
        try:
            _same_case(case)
            levels, belt_levels, use_cap, use_fvd = options()
            if use_fvd and not levels:
                raise ValueError("Choose an outrigger storey for a damped layout.")
            parent_dir = filedialog.askdirectory(parent=win, title="Select a folder for the new variant")
            if not parent_dir:
                return
            folder = require_unlinked_export_path(Path(parent_dir).resolve())
            if folder == source or source in folder.parents:
                raise ValueError("Choose an output folder outside the original ETABS export.")
            model = layout.layout_name(levels, bool(belt_levels), use_cap, use_fvd, belt_levels)
            levels_text = "-".join(map(str, levels)) or "NoOutrigger"
            out = folder / f"{model}_{levels_text}_{time_ns() // 10**6}"
            log = out.with_suffix(".log")
            argv = [sys.executable, "-u", "-m", layout.__name__, str(source), str(out),
                    "--source-model-sha256", source_model_sha]
            for level in levels:
                argv.extend(("--storey", str(level)))
            for level in belt_levels:
                argv.extend(("--belt-storey", str(level)))
            argv.extend(name for name, flag in (("--cap", use_cap), ("--damped", use_fvd)) if flag)
            with log.open("xb") as stream:
                running = subprocess.Popen(argv, cwd=Path(__file__).resolve().parents[2], stdout=stream,
                                           stderr=subprocess.STDOUT,
                                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            for button in editable:
                button.state(["disabled"])
            build_button.configure(state="disabled")
            view_button.configure(state="disabled")
            status.set("Building the variant in its own folder.")
            win.after(700, poll, log)
        except (OSError, ValueError) as error:
            messagebox.showerror(LABEL, str(error), parent=win)

    actions = ttk.Frame(win)
    actions.grid(row=6, column=1, sticky="w", padx=8, pady=7)
    build_button = ttk.Button(actions, text="Build variant…", command=build)
    build_button.pack(side="left")
    view_button = ttk.Button(actions, text="Open variant", command=open_export, state="disabled")
    view_button.pack(side="left", padx=6)
    ttk.Label(win, textvariable=status, wraplength=630).grid(row=7, column=0, columnspan=2,
                                                             sticky="w", padx=10, pady=(0, 10))
    win.columnconfigure(1, weight=1)
    refresh()
    return win
