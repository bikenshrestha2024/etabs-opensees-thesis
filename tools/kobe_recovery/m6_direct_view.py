"""Review full M6 direct integration progress in Tk and the two linked Studio projects."""

import argparse
import html
import os
from pathlib import Path
import subprocess
import sys
import time

if __package__:
    from .m6_direct_queue import REF, DEST, FIELDS, digest, read
else:
    from m6_direct_queue import REF, DEST, FIELDS, digest, read


def verify():
    data = read(REF / "Studio.json")
    if set(data["projects"]) != {".ospj", ".osmodel"}:
        raise ValueError("Expected both Studio projects")
    base = (REF / "Layouts/M6").resolve()
    for suffix, item in data["projects"].items():
        path = Path(item["file"]).resolve()
        if (
            not path.is_relative_to(base)
            or path.suffix != suffix
            or digest(path) != item["sha256"]
        ):
            raise ValueError("Changed Studio project")
    page = Path(data["shared_page"]).resolve()
    if (
        page.parent.name != data["model"]
        or not page.is_relative_to(base)
        or page.name != "Linked_Analysis_Results.html"
        or not page.is_file()
    ):
        raise ValueError("Invalid assembly link")
    return page, data["projects"]


def link():
    page, _ = verify()
    text = page.read_text(encoding="utf-8")
    dashboard = DEST / "Progress.html"
    if not dashboard.is_file() or "</h1>" not in text:
        raise ValueError("Missing direct progress or page heading")
    url = html.escape(
        os.path.relpath(dashboard.resolve(), page.parent).replace(os.sep, "/"),
        quote=True,
    )
    badge = f'<p id="m6-direct"><a href="{url}">M6 · full nonlinear XY/YX trial and ETA</a> · shared joints · 10 ms adaptive · research only</p>'
    if badge not in text:
        if 'id="m6-direct"' in text:
            raise ValueError("Review existing link")
        backup = DEST / "Before_Studio_Link.html"
        with backup.open("xb") as f:
            f.write(page.read_bytes())
        tmp = page.with_suffix(".direct.tmp")
        tmp.write_text(text.replace("</h1>", "</h1>" + badge, 1), encoding="utf-8")
        tmp.replace(page)
    print(page)


def window():
    import tkinter as tk
    from tkinter import ttk

    sys.path.insert(0, str(Path.cwd()))
    from kobe_gui import installed, portable

    root = tk.Tk()
    root.title("OpenSeesPy   ·   M6 direct NLTHA")
    main = ttk.Frame(root, padding=16)
    main.pack(fill="both", expand=True)
    ttk.Label(
        main, text="M6 damped outrigger · Kobe XY and YX", font=("Segoe UI", 15, "bold")
    ).pack(anchor="w")
    ttk.Label(
        main,
        text="40.94 s each   ·   32 supports   ·   40 FVDs   ·   10 ms adaptive   ·   NormDispIncr 1e-7   ·   24 iterations",
    ).pack(anchor="w", pady=8)
    table = ttk.Treeview(main, height=4, show="headings", columns=FIELDS)
    for i, (col, width) in enumerate(
        zip(FIELDS, (100, 176, 112, 74, 115, 204, 130), strict=True)
    ):
        table.heading(col, text=col)
        table.column(col, width=width, anchor="w" if i < 2 else "center")
    table.tag_configure("trial", background="#e1f5f1")
    table.pack(fill="x")
    status = ttk.Label(main)
    status.pack(anchor="w", pady=6)
    ttk.Label(
        main,
        text="¹ Latest committed state. Original YX uses earlier header links. The trials keep the original wall material.",
    ).pack(anchor="w")
    buttons = ttk.Frame(main)
    buttons.pack(fill="x", pady=8)
    hint = ttk.Label(
        main, text="Research only. Closing this view leaves the jobs running."
    )
    hint.pack(anchor="w")

    def launch(ext):
        _, projects = verify()
        path = projects[ext]["file"]
        exe = installed if ext == ".ospj" else portable
        args = [str(exe)]
        if ext == ".ospj":
            args.extend(["--open", path])
        else:
            root.clipboard_clear()
            root.clipboard_append(path)
            hint.config(
                text="Portable project path copied. In Studio, use Ctrl+O, Ctrl+V and Enter."
            )
        env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("PYTHONPATH", "PYTHONHOME", "MPLBACKEND")
        }
        subprocess.Popen(args, cwd=exe.parent, env=env)

    for caption, path in [
        ("Live details", DEST / "Progress.html"),
        ("Excel", DEST.parent / "M6_Step_Trials.xlsx"),
        ("Word", DEST.parent / "M6_Step_Trials.docx"),
        ("Linked results", verify()[0]),
    ]:
        if path.exists():
            ttk.Button(
                buttons, text=caption, command=lambda p=path: os.startfile(p.resolve())
            ).pack(side="left", padx=2)
    for suffix, caption in [
        (".ospj", "Installed Studio"),
        (".osmodel", "Portable Studio (copy path)"),
    ]:
        ttk.Button(buttons, text=caption, command=lambda s=suffix: launch(s)).pack(
            side="left", padx=2
        )

    def tick():
        try:
            source = DEST / "Live.json"
            data = read(source)
            stale = (
                time.time() - source.stat().st_mtime > 90
                and not (DEST / "Exit.json").is_file()
            )
            rows = data["rows"]
            for i, row in enumerate(rows):
                if stale:
                    row[-1] = "—"
                if table.exists(str(i)):
                    table.item(str(i), values=row)
                else:
                    table.insert(
                        "",
                        "end",
                        iid=str(i),
                        values=row,
                        tags=("trial",) if i < 2 else (),
                    )
            status.config(
                text=("Stale receipt · " if stale else "")
                + data["updated"]
                + f"   ·   Available RAM {data['available_gib']:.1f} GiB"
            )
        except (OSError, ValueError, KeyError):
            status.config(text="Awaiting a readable progress receipt")
        root.after(10000, tick)

    tick()
    root.mainloop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--link-studios", action="store_true")
    if parser.parse_args().link_studios:
        link()
    else:
        window()
