"""Single set of live receipts for 14 records, shared with the two Studio review formats."""

from pathlib import Path
from html import escape
import os, subprocess, json, time, csv

H = Path(__file__).resolve().parent
installed = (
    Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData/Local")))
    / "Programs/OpenSees Studio/OpenSeesStudio.exe"
)
portable = Path(
    "D:/IDM Downloads/Compressed/OpenSeesStudio-0.0.93-windows/OpenSeesStudio/OpenSeesStudio.exe"
)


def load(p):
    return json.loads(p.read_bytes())


def proof(k):
    return load(H / "Layouts" / f"{k}_Direct_Verified.json")


models = [f"M{n}" for n in range(7)]


def mass_rows(live):
    for k in models:
        slot = live["mass"].get(k, {})
        r = slot.get("devices", slot.get("result"))
        if not r:
            yield [k, slot.get("stage", "Queued")] + ["—"] * 7
        else:
            x, y = r["X"], r["Y"]
            label = str(r["nmodes"]) + (
                " · FVD"
                if "devices" in slot
                else " · steel"
                if k in ("M2", "M4", "M6")
                else ""
            )
            yield [
                k,
                label,
                f"{x['project_40_pct']:.3f} / {y['project_40_pct']:.3f}",
                f"{x['first_project_90'] or '—'} / {y['first_project_90'] or '—'}",
                f"{x['project_pct']:.3f} / {y['project_pct']:.3f}",
                f"{x['free_pct']:.3f} / {y['free_pct']:.3f}",
                f"{x['residual_free_t']:.2f} / {y['residual_free_t']:.2f}",
                " / ".join("Yes" if r[a]["free_100"] else "No" for a in "XY"),
                f"{r['highest_hz']:.2f}",
            ]


MHEAD = [
    "Layout",
    "Modes",
    "40 modes (%)",
    "First ≥90%",
    "Project (%)",
    "Free (%)",
    "Free mass left (t)",
    "100% free",
    "Max Hz",
]
NHEAD = [
    "Kobe",
    "FVDs",
    "State",
    "Accepted (s)",
    "Target (s)",
    "Retries",
    "Finish (NPT)",
    "Time left",
]


def collect(r):
    return [
        r[k]
        for k in (
            "case",
            "fvds",
            "status",
            "accepted",
            "target",
            "retries",
            "estimated_finish_local",
            "remaining",
        )
    ]


def banner(s):
    c = s["resources"]
    return f"{sum(r['complete'] for r in s['rows'])}/14 complete   ·   {c['workers']} running   ·   {c['ram']:.1f} GiB RAM free   ·   {c['commit']:.1f} GiB commit free   ·   {s['observed'][11:19]} NPT"


def site(s):
    def link(path, label):
        return (
            '<a href="'
            + escape(os.path.relpath(path, H).replace(chr(92), "/"))
            + '">'
            + escape(label)
            + "</a>"
        )

    def table(headers, rows):
        return (
            "<table><thead><tr>"
            + "".join("<th>" + x + "</th>" for x in headers)
            + "</tr></thead><tbody>"
            + "".join(
                "<tr>" + "".join("<td>" + str(v) + "</td>" for v in r) + "</tr>"
                for r in rows
            )
            + "</tbody></table>"
        )

    text = """<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><meta http-equiv=refresh content=25>
    <title>Kobe · 1 m · M0–M6</title>
    <style>body{max-width:1280px;margin:auto;padding:3vw;background:#f3f7f8;color:#142e40;font:16px system-ui;font-variant-numeric:tabular-nums}h1,h2{letter-spacing:-.03em}small{color:#46616b}table{width:100%;border-collapse:collapse;background:white;text-align:right;font-size:15px}td,th{padding:9px 12px;border-bottom:1px solid #dbe3e5}th{background:#12354c;color:white}td:first-child,th:first-child{text-align:left;font-weight:650}a{color:#056654}tr:hover{background:#e4f4f1}section{overflow:auto}p{line-height:1.5}</style>"""
    text += (
        "<small>OpenSeesPy &nbsp; / &nbsp; EXPORT 5 &nbsp; / &nbsp; 25 STOREYS</small><h1>Kobe · 1 m slab mesh</h1><p>"
        + banner(s)
        + "</p>"
    )
    text += (
        "<p>32 physical supports per layout. The original M0 runs are separate. "
        + link(H.parent / "Uniform_Grid/M0_Kobe.html", "Original M0")
        + " · "
        + link(H / "Report.md", "Method and limits")
        + "</p>"
    )
    text += (
        "<h2>Modal mass &nbsp; <small>X / Y</small></h2><section>"
        + table(MHEAD, mass_rows(s))
        + "</section>"
    )
    text += (
        "<p>Project mass includes the tied base stations. Free mass excludes them. The first mode reaching 90% uses project mass. FVD rows show real elastic modes after link substitution. The CSV also includes the steel demand references. "
        + link(H / "Participation.csv", "Modal summary")
        + "</p>"
    )
    mr = []
    for k, info in s["mass"].items():
        if "result" not in info:
            continue
        for source in ("result", "devices"):
            if source not in info:
                continue
            r = info[source]
            for a in "XY":
                mr.append(
                    dict(
                        layout=k,
                        direction=a,
                        FVDs=r.get("device_count", 0),
                        modes=r["nmodes"],
                        highest_Hz=r["highest_hz"],
                        **r[a],
                        model_sha256=r["model_sha256"],
                    )
                )
    if mr:
        tmp = H / "Participation.tmp"
        with tmp.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(mr[0]))
            w.writeheader()
            w.writerows(mr)
        try:
            tmp.replace(H / "Participation.csv")
        except PermissionError:
            pass
    rows = []
    for r in s["rows"]:
        line = list(map(lambda v: escape(str(v)), collect(r)))
        k = r["case"][:2]
        if k in s["pages"]:
            line[0] = link(s["pages"][k], r["case"])
        rows.append(line)
    text += "<h2>Nonlinear records</h2><section>" + table(NHEAD, rows) + "</section>"
    text += "<p>New workers wait for available memory. An ETA needs recent accepted steps. This page is a research log. Solver completion alone does not establish accuracy or design adequacy.</p>"
    text += "<h2>Studio review projects</h2>"
    rows = []
    for k in models:
        v = proof(k)["studio"]
        slot = s["mass"].get(k, {})
        modes = (
            H
            / "Layouts"
            / k
            / "07_NONLINEAR_TIME_HISTORY/Kobe_1m"
            / f"Mass_{slot.get('modes')}/Modes.csv"
        )
        extra = modes.parent.parent / f"DeviceMass_{slot.get('modes')}/Modes.csv"
        rows.append(
            [
                k,
                link(v[".ospj"], "Installed .ospj"),
                link(v[".osmodel"], "Portable .osmodel"),
                (link(modes, "Reference") if modes.exists() else "Pending")
                + (" · " + link(extra, "FVD") if extra.exists() else ""),
            ]
        )
    text += table(["Layout", "Installed", "Portable", "Participation"], rows)
    trial = H / "M6_Edge_Kobe" / "Progress.html"
    if trial.is_file():
        text += "<p>" + link(trial, "M6 edge-beam trial and ETA (separate model)") + "</p>"
    text += "<p>Updated " + escape(s["observed"]) + "</p></html>"
    tmp = H / "Kobe.tmp"
    tmp.write_text(text, encoding="utf8")
    tmp.replace(H / "Kobe.html")


def gui():
    import tkinter as tk
    from tkinter import ttk, messagebox

    root = tk.Tk()
    root.title("OpenSeesPy   ·   Kobe M0–M6   ·   1 m slab")
    root.geometry("1250x880")
    root.minsize(890, 680)
    style = ttk.Style()
    style.theme_use("clam")
    style.configure(
        ".", font=("Segoe UI", 10), background="#f2f6f8", foreground="#112e41"
    )
    style.configure(
        "Treeview", background="white", fieldbackground="white", rowheight=23
    )
    style.configure(
        "Treeview.Heading",
        background="#193b52",
        foreground="white",
        padding=5,
        font=("Segoe UI", 10, "bold"),
    )
    style.configure("TButton", padding=6)
    style.map(
        "Treeview",
        background=[("selected", "#086959")],
        foreground=[("selected", "white")],
    )
    wrap = ttk.Frame(root, padding=16)
    wrap.pack(fill="both", expand=True)
    title = tk.StringVar()
    msg = tk.StringVar()
    data = {}
    ttk.Label(
        wrap,
        text="Kobe   /   1 m slab   ·   32 physical supports   ·   40.94 s",
        font=("Segoe UI", 15, "bold"),
    ).pack(anchor="w")
    ttk.Label(wrap, textvariable=title, padding=(0, 5)).pack(anchor="w")

    def grid(head, widths, height):
        panel = ttk.Frame(wrap)
        panel.pack(fill="both", expand=True, pady=4)
        bar = ttk.Scrollbar(panel)
        tree = ttk.Treeview(
            panel,
            columns=head,
            show="headings",
            height=height,
            selectmode="browse",
            yscrollcommand=bar.set,
        )
        bar.configure(command=tree.yview)
        bar.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        for col, width in zip(head, widths):
            tree.heading(col, text=col)
            tree.column(
                col,
                width=width,
                anchor="w" if col in ("Kobe", "State", "Layout") else "center",
                minwidth=60,
            )
        tree.tag_configure("pass", foreground="#126143")
        tree.tag_configure("warn", foreground="#ab3e1c")
        return tree

    from recovery import HEAD

    ttk.Label(
        wrap,
        text="Original M0   /   0.5 × 1 m   ·   ETA uses average speed including retries",
        font=("Segoe UI", 11, "bold"),
    ).pack(anchor="w")
    prior = grid(HEAD, [105, 285, 120, 80, 90, 155, 115], 2)
    ttk.Label(
        wrap,
        text="New queue   /   1 m slab   ·   ETA after accepted steps",
        font=("Segoe UI", 11, "bold"),
    ).pack(anchor="w")
    runs = grid(NHEAD, [90, 50, 290, 110, 86, 60, 145, 105], 14)
    ttk.Label(
        wrap,
        text="Modal participation   /   X and Y   ·   Project total includes tied base mass",
        font=("Segoe UI", 11, "bold"),
    ).pack(anchor="w")
    mass = grid(MHEAD, [70, 150, 125, 92, 135, 130, 149, 90, 75], 7)
    bar = ttk.Frame(wrap)
    bar.pack(fill="x", pady=4)
    trial = H / "M6_Edge_Kobe" / "Progress.html"
    if trial.is_file():
        ttk.Button(wrap, text="M6 edge-beam trial and ETA (separate model)", command=lambda: open_file(trial)).pack(anchor="w")

    def key():
        return (runs.selection() or ["M0 XY"])[0]

    def select(event):
        if mass.selection():
            item = mass.selection()[0] + " XY"
            runs.selection_set(item)
            runs.see(item)

    mass.bind("<<TreeviewSelect>>", select)

    def open_file(file):
        try:
            os.startfile(str(file))
        except Exception as e:
            messagebox.showerror("Could not open", str(e))

    def review(suffix):
        try:
            f = Path(proof(key()[:2])["studio"][suffix])
            exe = installed if suffix == ".ospj" else portable
            if not f.is_file() or not exe.is_file():
                raise FileNotFoundError(str(f) + " or " + str(exe))
            env = {
                k: v
                for k, v in os.environ.items()
                if k not in ("PYTHONPATH", "PYTHONHOME", "MPLBACKEND")
            }
            args = [str(exe)]
            if suffix == ".ospj":
                args.extend(["--open", str(f)])
            else:
                root.clipboard_clear()
                root.clipboard_append(str(f))
                msg.set(
                    "Portable Studio · path copied. Press Ctrl+O, then Ctrl+V and Enter."
                )
            subprocess.Popen(args, cwd=exe.parent, env=env)
        except Exception as e:
            messagebox.showerror("Studio", str(e))

    for label, action in [
        ("All results", lambda: open_file(H / "Kobe.html")),
        ("Selected run", lambda: open_file(data[key()]["path"])),
        (
            "Mode audit",
            lambda: open_file(
                H
                / (
                    "Mode_Audit.html"
                    if (H / "Mode_Audit.html").is_file()
                    else "Participation.csv"
                )
            ),
        ),
        ("Installed Studio", lambda: review(".ospj")),
        ("Portable Studio · copy path", lambda: review(".osmodel")),
        ("Kobe timing", lambda: open_file(H / "Recovery.html")),
        (
            "Studio results",
            lambda: open_file(load(H / "Live.json")["pages"][key()[:2]]),
        ),
    ]:
        ttk.Button(bar, text=label, command=action).pack(side="left", padx=3)
    msg.set(
        "Select a run to open its project. Both Studio editions share the OpenSeesPy results. Closing this window leaves the queue running."
    )
    ttk.Label(wrap, textvariable=msg).pack(anchor="w")

    def refresh():
        try:
            s = load(H / "Live.json")
            stale = (
                not s["finished"]
                and time.time() - (H / "Live.json").stat().st_mtime > 120
            )
            title.set(("Update overdue   ·   " if stale else "") + banner(s))
            timing = load(H / "Recovery.json") if (H / "Recovery.json").exists() else {}
            fresh = 0 <= time.time() - timing.get("observed", 0) < 90
            samples = {r[0]: r for r in timing.get("queue", [])} if fresh else {}
            refs = (
                timing.get("reference", [])
                if fresh
                else [["M0", "Observer update overdue", "", "", "", "", ""]]
            )
            for ident in prior.get_children():
                prior.delete(ident)
            for line in refs:
                prior.insert(
                    "", "end", values=line, tags=("warn" if "Retry" in line[1] else "",)
                )
            for r in s["rows"]:
                ident = r["case"]
                data[ident] = r
                if not runs.exists(ident):
                    runs.insert("", "end", iid=ident)
                line = collect(r)
                sample = samples.get(ident)
                if (
                    sample
                    and r.get("pid")
                    and not r["terminal"]
                    and r["status"] in ("DYNAMIC", "Waiting for accepted step")
                    and float(sample[2]) >= float(r["accepted"])
                ):
                    line[2], line[3], line[5], line[6], line[7] = (
                        sample[1],
                        sample[2],
                        sample[3],
                        sample[5],
                        sample[6],
                    )
                if stale:
                    line[-2:] = ["", ""]
                runs.item(
                    ident,
                    values=line,
                    tags=(
                        "pass" if r["complete"] else "warn" if r["terminal"] else "",
                    ),
                )
            for line in mass_rows(s):
                if not mass.exists(line[0]):
                    mass.insert("", "end", iid=line[0])
                mass.item(
                    line[0],
                    values=line,
                    tags=(
                        "pass"
                        if s["mass"].get(line[0], {}).get("result", {}).get("pass_90")
                        else "",
                    ),
                )
            if not runs.selection():
                runs.selection_set("M0 XY")
        except Exception as e:
            title.set("Waiting for update · " + str(e))
        root.after(5000, refresh)

    refresh()
    root.mainloop()


if __name__ == "__main__":
    gui()
