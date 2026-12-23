"""My own checks tab, shared by the main GUI and both Studios.

[REF docs/source/components/ui/studio_own_checks.py.md]
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import time

from components.validation import own_checks as checks

TITLE = "7   My own checks"


def command(exports, keys, out):
    """The command a terminal user would type. [REF docs/source/components/ui/studio_own_checks.py.md]"""
    if not keys:
        raise ValueError("Tick at least one check.")
    return [sys.executable, "-u", str(checks.ROOT / "45_MY_OWN_CHECKS.py"), *map(str, exports), "--checks", *keys, "--out", str(out)]


def latest(root):
    """Newest check folder of an export, or None. [REF docs/source/components/ui/studio_own_checks.py.md]"""
    return max((p.parent for p in (Path(root) / checks.FOLDER).glob("*/Status.json")), default=None, key=lambda p: p.name)


def build_tab(tab, case, linked_cases, guarded):
    """Tick checks, start them and read the results. [REF docs/source/components/ui/studio_own_checks.py.md]"""
    import tkinter as tk
    from tkinter import ttk
    from components.ui.output_folder import open_folder

    win = tab.winfo_toplevel()
    live = dict(process=None, out=latest(case.root), timer=None)
    ttk.Label(tab, wraplength=960, justify="left", text=(
        "Run these without any assistant. Every check is a normal program with its own log, so anyone can repeat it. "
        "A finished check is not design acceptance.")).pack(anchor="w")
    form = ttk.Frame(tab)
    form.pack(fill="x", pady=6)
    ticks = {}
    for i, (key, text) in enumerate(checks.CHECKS.items()):
        ticks[key] = tk.BooleanVar(win, value=key in checks.QUICK)
        ttk.Checkbutton(form, text=text, variable=ticks[key]).grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 18))
    every = tk.BooleanVar(win, value=False)
    ttk.Checkbutton(form, text="Include all linked M0–M6", variable=every).grid(row=len(ticks) // 2, column=1, sticky="w")
    line = tk.StringVar(win)
    bar = ttk.Frame(tab)
    bar.pack(fill="x", pady=4)
    columns = dict(check=330, status=80, seconds=60, result=520)
    table = ttk.Treeview(tab, columns=tuple(columns), show="headings", height=8, selectmode="browse")
    for (key, width), title in zip(columns.items(), ("Check", "Status", "Time s", "Result"), strict=True):
        table.heading(key, text=title)
        table.column(key, width=width, stretch=key == "result")
    for status, colour in (("RUNNING", "#095D8C"), ("FAILED", "#9C2C24"), ("ATTENTION", "#9C2C24")):
        table.tag_configure(status, foreground=colour)
    table.pack(fill="both", expand=True)
    detail = tk.StringVar(win, value="Select a check to read its full result.")
    ttk.Label(tab, textvariable=detail, wraplength=960, justify="left").pack(anchor="w", pady=4)
    ttk.Label(tab, textvariable=line, wraplength=960, justify="left").pack(anchor="w")

    def rows():
        path = live["out"] and live["out"] / "Status.json"
        return json.loads(path.read_text(encoding="utf-8"))["rows"] if path and path.is_file() else []

    def show(_event=None):
        picked = next(iter(table.selection()), None)
        if picked:
            detail.set(next((r["result"] or r["status"] for r in rows() if r["key"] == picked), ""))

    def draw():
        try:
            found = rows()
        except (OSError, ValueError):
            return
        for row in found:
            values = [row[key] for key in columns]
            values[-1] = row["result"].split("\n")[0]
            tags = ("ATTENTION" if "\nFAIL " in row["result"] else row["status"],)
            if table.exists(row["key"]):
                table.item(row["key"], values=values, tags=tags)
            else:
                table.insert("", "end", iid=row["key"], values=values, tags=tags)
        process = live["process"]
        if process is not None and process.poll() is not None:
            live["process"] = None
            start_button.configure(state="normal")
            if not found:
                line.set("The checks did not start. Open the log beside the result folder.")
        if found:
            line.set(("Running  ·  " if live["process"] else "Results  ·  ") + str(live["out"]))

    def refresh():
        live["timer"] = win.after(1500, refresh)
        draw()

    def start():
        roots = [case.root]
        if every.get():
            roots += [Path(e["root"]) for name, e in linked_cases().items() if name != "Source study" and Path(e["root"]) != case.root]
            if len(roots) == 1:
                raise ValueError("Link the M0–M6 folder at the top of this window first.")
        out = Path(case.root) / checks.FOLDER / time.strftime("%Y%m%d_%H%M%S")
        line_args = command(roots, [k for k, v in ticks.items() if v.get()], out)
        out.parent.mkdir(parents=True, exist_ok=True)
        with (out.parent / f"{out.name}.log").open("wb") as stream:
            live["process"] = subprocess.Popen(
                line_args, cwd=checks.ROOT, env={**os.environ, "PYTHONUTF8": "1", "PYTHONPATH": str(checks.ROOT)},
                stdout=stream, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        live["out"] = out
        table.delete(*table.get_children())
        start_button.configure(state="disabled")
        line.set("Starting…")

    def results():
        if not (live["out"] and live["out"].is_dir()):
            raise ValueError("Run a check first.")
        open_folder(live["out"], parent=win, title=TITLE)

    def log():
        picked = next(iter(table.selection()), None)
        path = live["out"] / f"{picked}.log" if picked and live["out"] else None
        if path is None or not path.is_file():
            raise ValueError("Select a finished check first.")
        os.startfile(path)

    start_button = ttk.Button(bar, text="Start", command=guarded(start))
    for button in (start_button, ttk.Button(bar, text="Open results", command=guarded(results)),
                   ttk.Button(bar, text="Open log", command=guarded(log)),
                   ttk.Button(bar, text="How to read these", command=guarded(
                       lambda: os.startfile(checks.ROOT / "docs/programs/MY_OWN_CHECKS.md")))):
        button.pack(side="left", padx=(0, 6))
    table.bind("<<TreeviewSelect>>", show)
    win.bind("<Destroy>", lambda e: win.after_cancel(live["timer"]) if e.widget is win and live["timer"] else None, add="+")
    refresh()
    return live
