"""Review full M6 direct integration progress in Tk and the two linked Studio projects."""

import argparse
import html
import json
import os
import subprocess
import sys
import time
from pathlib import Path

if __package__:
    from . import m6_fitted_review as review
    from .m6_direct_queue import DEST, FIELDS, REF, digest, read, write
else:
    import m6_fitted_review as review
    from m6_direct_queue import DEST, FIELDS, REF, digest, read, write


CURRENT_STUDIO = "Current_Inverted_Studio.json"


def material_file(dest):
    return review.local_report(dest / "Materials.html")


def _layout_file(dest, name):
    """Only the Direct dashboard has a sibling layout study at One_Metre."""
    direct = dest.absolute()
    if direct.parts[-4:] != ("M6_Edge_Kobe", "Load_Path", "Step_Trials", "Direct"):
        return None
    return review.local_report(direct.parents[3] / "Layouts_Study" / name)


def fitted_root(dest):
    directory = dest.absolute()
    if directory.parts[-4:] == ("M6_Edge_Kobe", "Load_Path", "Step_Trials", "Direct"):
        return directory.parents[3] / "Fitted_Kobe"
    return None


def sensitivity_file(dest):
    location = fitted_root(dest)
    return review.local_report(location / "Review.html") if location else None


def fitted_file(dest):
    location = fitted_root(dest)
    if location:
        return review.local_report(location / "Cube.html") or review.local_report(
            location / "Review.html"
        )
    return None


def batch_file(dest):
    location = fitted_root(dest)
    return review.local_report(location / "Batch.html") if location else None


def stress_file(dest):
    location = fitted_root(dest)
    return review.stress_file(location) if location else None


def direct_kobe_file(dest):
    location = fitted_root(dest)
    if location:
        return review.local_report(
            location.parent / "Joint_Review/Consistency/NodePhases/Interface.html"
        )
    return None


def comparison_file(dest):
    return _layout_file(dest, "Comparison.html")


def mesh_file(dest):
    return _layout_file(dest, "Mesh.html")


def historical(source, data, now):
    """A republished dashboard may have a fresh timestamp and an old controller."""
    return bool(
        data.get("historical")
        or (source.parent / "Exit.json").is_file()
        or now - source.stat().st_mtime > 90
    )


def snapshot_rows(rows):
    """Retain completed and failed outcomes while masking obsolete worker states."""
    display = []
    for row in rows:
        item = list(row)
        item[-1] = "—"
        if item[1] not in {"FAILED", "FULL SOLVER COMPLETE"}:
            item[1] = "Historical"
        display.append(item)
    return display


def link_materials():
    """Extend the registered evidence section without replacing earlier shortcuts."""
    page, _ = verify()
    register = material_file(DEST)
    comparison = comparison_file(DEST)
    mesh = mesh_file(DEST)
    stress = stress_file(DEST)
    batch = batch_file(DEST)
    earlier = sensitivity_file(DEST)
    fitted = fitted_file(DEST)
    kobe = direct_kobe_file(DEST)
    if not any((register, comparison, mesh, stress, fitted, batch, kobe)):
        raise ValueError(
            "Expected a local report such as Direct/Materials.html, Layouts_Study/Mesh.html or Joint_Review/Consistency/Review.html"
        )
    evidence = DEST / "Evidence.html"
    if not evidence.is_file() or evidence.resolve() != evidence.absolute():
        raise ValueError("Missing or redirected Studio evidence")

    def relative(path):
        return html.escape(
            os.path.relpath(path.resolve(), page.parent).replace(os.sep, "/"),
            quote=True,
        )

    raw = page.read_bytes()
    text = raw.decode("utf-8")
    marker = '<section id="m6-evidence">'
    _, _, tail = text.partition(marker)
    section, end, _ = tail.partition("</section>")
    expected = relative(evidence)
    if (
        text.count(marker) != 1
        or not end
        or section.count(f'href="{expected}"') != 1
        or section.count("<iframe ") != 1
        or section.count(f'src="{expected}"') != 1
    ):
        raise ValueError(
            "Review the existing Studio evidence link before adding reports"
        )

    pending = {}
    for key, path, title, backup in (
        ("m6-materials", register, "Material register", "Before_Material_Link.html"),
        ("m6-comparison", comparison, "M0–M6 screening", "Before_Comparison_Link.html"),
        ("m6-batch", batch, "M0–M6 nonlinear Kobe", "Before_Batch_Link.html"),
        ("m6-stress", stress, "Stress checks", "Before_Stress_Link.html"),
        ("m6-native-kobe", kobe, "Direct Kobe pilots", "Before_Native_Kobe_Link.html"),
        ("m6-mesh", mesh, "Mesh check", "Before_Mesh_Link.html"),
        ("m6-fitted", earlier, "Fitted M6 trials", "Before_Fitted_Link.html"),
        (
            "m6-cube",
            fitted if fitted != earlier else None,
            "M45 cube trials",
            "Before_Cube_Link.html",
        ),
    ):
        if path is None:
            continue
        url = relative(path)
        badge = (
            f' <a id="{key}" href="{url}" target="_blank" rel="noopener">{title}</a>'
        )
        if key in text or url in text:
            if section.count(badge) == text.count(key) == text.count(url) == 1:
                continue
            raise ValueError(f"Review the existing Studio link {key}")
        pending[DEST / backup] = badge
    if not pending:
        return page
    for backup in pending:
        if backup.resolve() != backup.absolute() or (
            backup.exists() and backup.read_bytes() != raw
        ):
            raise ValueError("Studio link backup changed")
    for backup in pending:
        if not backup.exists():
            with backup.open("xb") as handle:
                handle.write(raw)
    if page.read_bytes() != raw:
        raise ValueError("Studio results changed during link generation")
    updated = section.replace("<iframe ", "".join(pending.values()) + "<iframe ", 1)
    # Preserve existing line endings when the queue's Windows writer encodes text.
    write(
        page, text.replace(marker + section, marker + updated, 1).replace("\r\n", "\n")
    )
    return page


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


def review_paths(*, short=False):
    """Produce browser-safe review copies without changing either registered project."""
    import re
    from hashlib import sha256
    from urllib.parse import urljoin, urlsplit
    from urllib.request import url2pathname

    page, projects = verify()
    if not short and (os.name != "nt" or len(str(page).encode("utf-16-le")) < 520):
        return page, projects

    # Bind both copies to the exact project pair and page. An older copy may
    # have been edited in Studio. Never overwrite or silently use such a file.
    source = page.read_bytes()
    model = page.parent.name
    if not re.fullmatch("[0-9a-f]{64}", model) or model.encode() not in source:
        raise ValueError("Unverified Studio results assembly")
    key = sha256(source + json.dumps(projects, sort_keys=True).encode()).hexdigest()[
        :16
    ]
    root = REF.absolute() / "StudioLinks" / key
    target = root / page.name
    if root.resolve() != root:
        raise ValueError("Redirected Studio links")
    paths = [target]
    for item in projects.values():
        path = root / Path(item["file"]).name
        paths.extend([path, path.with_suffix(".materials.json")])
    if len(set(paths)) != len(paths) or any(
        p.resolve() != p or len(str(p).encode("utf-16-le")) >= 520 for p in paths
    ):
        raise ValueError("Need separate short local Studio paths")

    studies = {
        comparison_file(DEST),
        mesh_file(DEST),
        stress_file(DEST),
        fitted_file(DEST),
        sensitivity_file(DEST),
        batch_file(DEST),
        direct_kobe_file(DEST),
    }

    def rebase(match):
        link = html.unescape(match["link"])
        parts = urlsplit(link)
        if parts.scheme or link.startswith(("#", "//")):
            return match[0]
        resolved = urlsplit(urljoin(page.as_uri(), link))
        path = Path(url2pathname(resolved.path)).resolve()
        if not path.is_file() or (
            not path.is_relative_to(REF.resolve().parent) and path not in studies
        ):
            raise ValueError("Missing or external Studio result")
        uri = resolved._replace(path=urlsplit(path.as_uri()).path).geturl()
        return match["prefix"] + html.escape(uri, quote=True) + match["quote"]

    content = re.sub(
        r"""(?P<prefix>\b(?:href|src)\s*=\s*(?P<quote>["']))(?P<link>.*?)(?P=quote)""",
        rebase,
        source.decode("utf-8"),
        flags=re.IGNORECASE,
    ).encode("utf-8")
    old, new = page.as_uri().encode(), target.as_uri().encode()
    outputs = {target: content}
    copies = {}
    for suffix, item in projects.items():
        original = Path(item["file"]).resolve()
        material = original.with_suffix(".materials.json")
        raw = original.read_bytes()
        info = material.read_bytes()
        metadata = json.loads(info)
        if (
            sha256(raw).hexdigest() != item["sha256"]
            or raw.count(old) != 1
            or metadata.get("model_sha256") != model
            or metadata.get("linked_analysis_results") != page.as_uri()
            or metadata.get("studio_project_sha256") != item["sha256"]
            or info.count(old) != 1
            or info.count(item["sha256"].encode()) != 1
        ):
            raise ValueError("Changed Studio project or material receipt")
        path = root / original.name
        outputs[path] = raw.replace(old, new)
        checksum = sha256(outputs[path]).hexdigest()
        outputs[path.with_suffix(".materials.json")] = info.replace(old, new).replace(
            item["sha256"].encode(), checksum.encode()
        )
        copies[suffix] = {"file": str(path), "sha256": checksum}

    root.mkdir(parents=True, exist_ok=True)
    for path, content in outputs.items():
        if not path.exists():
            with path.open("xb") as stream:
                stream.write(content)
        if digest(path) != sha256(content).hexdigest():
            raise ValueError("Changed Studio review copy")
    return target, copies


def link():
    page, _ = verify()
    text = page.read_text(encoding="utf-8")
    if 'id="m6-evidence"' in text and (DEST / "Evidence.html").is_file():
        print(page)
        return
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


def studio_paths():
    """Open the checked inverted V review when published for this assembly."""
    receipt = REF / CURRENT_STUDIO
    if not receipt.exists():
        return review_paths()
    if receipt.resolve() != receipt.absolute():
        raise ValueError("Redirected Studio selection receipt")
    doc = read(receipt)
    page = Path(doc["page"])
    root = (REF / "StudioLinks").resolve()
    model = read(REF / "Studio.json")["model"]
    if not (
        doc["model"] == model
        and page.parent.parent == root
        and page.resolve() == page
        and page.is_file()
        and set(doc["projects"]) == {".ospj", ".osmodel"}
    ):
        raise ValueError("Invalid current Studio review receipt")
    for ext, item in doc["projects"].items():
        p = Path(item["file"])
        material = p.with_suffix(".materials.json")
        if (
            p.parent != page.parent
            or p.resolve() != p
            or p.suffix != ext
            or material.resolve() != material
            or digest(p) != item["sha256"]
            or digest(material) != item["materials_sha256"]
        ):
            raise ValueError("Current Studio project changed")
    return page, doc["projects"]


def studio_executable(configured, suffix):
    """A sandbox can redirect LOCALAPPDATA away from the per-user installation."""
    if configured.is_file():
        return configured
    if suffix == ".ospj":
        installed = (
            Path.home() / "AppData/Local/Programs/OpenSees Studio/OpenSeesStudio.exe"
        )
        if installed.is_file():
            return installed
    return None


def screened_rows(items, event):
    """Display absolute envelope components with assignment identity preserved."""
    import math

    keys = (
        "roof_X_mm",
        "roof_Y_mm",
        "drift_X_pct",
        "drift_Y_pct",
        "base_X_kN",
        "base_Y_kN",
        "max_force_kN",
    )
    selected = {}
    for case in items:
        if case["event"] != event:
            continue
        key = case["layout"], case["assignment"]
        values = [abs(float(case[k])) for k in keys]
        if key in selected or not all(math.isfinite(x) for x in values):
            raise ValueError("Duplicate or nonfinite screen row")
        selected[key] = (
            *key,
            *(
                f"{x:,.{digits}f}"
                for x, digits in zip(values, (1, 1, 4, 4, 0, 0, 0), strict=True)
            ),
        )
    if set(selected) != {(f"M{i}", axis) for i in range(7) for axis in ("XY", "YX")}:
        raise ValueError("Need both assignments for all layouts")
    return [selected[k] for k in sorted(selected)]


def latest_tab(tabs, summary):
    import tkinter as tk
    from tkinter import ttk

    body = ttk.Frame(tabs, padding=12)
    tabs.add(body, text="  M0–M6   ·   Paired earthquake screens  ")
    head = ttk.Frame(body)
    head.pack(fill="x", pady=(2, 10))
    ttk.Label(head, text="Peak response", font=("Segoe UI", 13, "bold")).pack(
        side="left"
    )
    event = tk.StringVar(value="Kobe")
    selector = ttk.Combobox(head, textvariable=event, state="readonly", width=18)
    selector.pack(side="right")
    ttk.Label(head, text="Earthquake   ").pack(side="right")
    info = ttk.Label(body, foreground="#096358")
    info.pack(anchor="w", pady=(0, 8))
    cols = (
        "Layout",
        "Axes",
        "Roof X · mm",
        "Roof Y · mm",
        "Drift X · %",
        "Drift Y · %",
        "Base X · kN",
        "Base Y · kN",
        "FVD · kN",
    )
    grid = ttk.Treeview(body, columns=cols, show="headings", height=14)
    for name, width in zip(
        cols, (75, 75, 125, 125, 125, 125, 130, 130, 105), strict=True
    ):
        grid.heading(name, text=name)
        grid.column(name, width=width, anchor="center")
    grid.tag_configure("band", background="#e1f5f1")
    grid.pack(fill="x")
    ttk.Label(
        body,
        text="Absolute peaks can occur at different times. Base shear is a modal estimate. Drift is the largest centre drift at any level.",
    ).pack(anchor="w", pady=7)
    ttk.Label(
        body,
        foreground="#8e400b",
        text="Research screen only. In the first 3.45 s of Kobe, M6 X base shear exceeded the nonlinear pilot by 105% in XY and 80% in YX.",
    ).pack(anchor="w")
    ttk.Label(
        body,
        text="Use Mesh check above for the shell geometry and local tests. Open M0–M6 comparison for plots and CSV exports.",
    ).pack(anchor="w", pady=6)

    def show(*_):
        grid.delete(*grid.get_children())
        try:
            dataset = read(summary)["cases"]
            selector.configure(values=list(dict.fromkeys(r["event"] for r in dataset)))
            viewed = screened_rows(dataset, event.get())
            record = next(r for r in dataset if r["event"] == event.get())
            note = "   ·   Sensitivity only" if record["sensitivity"] else ""
            info.configure(
                text=f"{event.get()}   ·   {record['duration']:.3f} s   ·   14 cases   ·   Elastic tower with nonlinear devices where assigned{note}"
            )
            for i, row in enumerate(viewed):
                grid.insert("", "end", values=row, tags=("band",) if i % 4 < 2 else ())
        except (KeyError, TypeError, ValueError, OSError):
            info.configure(text="Incomplete study export. Review the case receipts.")

    selector.bind("<<ComboboxSelected>>", show)
    show()


def window():
    import tkinter as tk
    from tkinter import ttk

    sys.path.insert(0, str(Path.cwd()))
    from kobe_gui import installed, portable

    root = tk.Tk()
    root.title("OpenSeesPy   ·   M0–M6 study and Kobe evidence")
    outer = ttk.Frame(root, padding=12)
    outer.pack(fill="both", expand=True)
    main = outer
    ttk.Label(
        main, text="M0–M6   ·   Layout study", font=("Segoe UI", 15, "bold")
    ).pack(anchor="w")
    study = ttk.Frame(main)
    study.pack(fill="x", pady=(5, 9))
    summary = _layout_file(DEST, "Summary.json")
    if summary and comparison_file(DEST):
        tabs = ttk.Notebook(outer)
        tabs.pack(fill="both", expand=True)
        location = fitted_root(DEST)
        if (
            location
            and location.resolve() == location
            and any((location / sub).is_dir() for sub in ("Cube", "Primary"))
        ):
            if __package__:
                from .m6_fitted_tab import fitted_tab
            else:
                from m6_fitted_tab import fitted_tab
            root.title("OpenSeesPy   ·   M45 cube trials and M0–M6 study")
            if (
                location.parent / "Joint_Review/Consistency/PatchedQuad.json"
            ).is_file():
                if __package__:
                    from .stress_tab import stress_tab
                else:
                    from stress_tab import stress_tab
                root.title("OpenSeesPy   ·   Live stress checks and Kobe verification")
                stress_tab(tabs, location, lambda: stress_file(DEST))
            fitted_tab(tabs, location)
        latest_tab(tabs, summary)
        main = ttk.Frame(tabs, padding=8)
        tabs.add(main, text="  M6   ·   Nonlinear pilot and recovery  ")
    ttk.Label(
        main,
        text="M6   ·   Kobe XY and YX nonlinear pilot",
        font=("Segoe UI", 11, "bold"),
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
    evidence = DEST / "Evidence.json"
    if evidence.exists():
        if __package__:
            from .m6_response_watch import METRICS, RETRIES
        else:
            from m6_response_watch import METRICS, RETRIES
        ttk.Label(
            main,
            text="Verified peak response · Wall 405, all 40 devices and free equations",
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", pady=6)
        peaks = ttk.Treeview(main, height=2, show="headings", columns=METRICS)
        for name, width in zip(
            METRICS, (58, 96, 100, 111, 104, 55, 99, 119, 130, 80), strict=True
        ):
            peaks.heading(name, text=name)
            peaks.column(name, width=width, anchor="center")
        peaks.pack(fill="x")
        ttk.Label(
            main,
            text="Wall force and strain retain their signs. Gap is the peak absolute energy error divided by peak absolute input work.",
        ).pack(anchor="w", pady=4)
        retries = ttk.Treeview(main, height=2, show="headings", columns=RETRIES)
        for h, width in zip(
            RETRIES, (58, 90, 123, 114, 106, 72, 103, 78, 97), strict=True
        ):
            retries.heading(h, text=h)
            retries.column(h, width=width, anchor="center")
        retries.pack(fill="x")
        interval_note = ttk.Label(
            main, text="Checking original intervals", justify="left"
        )
        interval_note.pack(anchor="w", pady=3)
        pace = ttk.Label(
            main, text="Checking accepted rates", justify="left", foreground="#145957"
        )
        pace.pack(anchor="w", pady=3)
    else:
        peaks = None
    buttons = ttk.Frame(outer)
    buttons.pack(fill="x", pady=8)
    hint = ttk.Label(
        outer,
        text="Research only. The nonlinear pilot has a separate history. Closing this view leaves running solver jobs unchanged.",
    )
    hint.pack(anchor="w")

    if (DEST / "Reference_Hold.json").is_file():
        if __package__:
            from .m6_power import panel
        else:
            from m6_power import panel
        panel(root, main)

    def launch(ext=None):
        try:
            page, copies = studio_paths()
            if ext is None:
                os.startfile(page)
                return
            path = copies[ext]["file"]
        except (OSError, ValueError, KeyError) as error:
            hint.config(text=f"Cannot open Studio results. {error}")
            return
        exe = studio_executable(installed if ext == ".ospj" else portable, ext)
        if exe is None:
            hint.config(
                text=f"Studio for {ext} is unavailable. Use Linked results for the report."
            )
            return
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
        try:
            subprocess.Popen(args, cwd=exe.parent, env=env)
        except OSError as error:
            hint.config(text=f"Could not start Studio. {error}")

    reviews = ttk.Frame(buttons)
    reviews.pack(fill="x", pady=(0, 3))
    projects = ttk.Frame(buttons)
    projects.pack(fill="x")
    for caption, path in [
        (
            "Pilot details",
            DEST / ("Evidence.html" if peaks is not None else "Progress.html"),
        ),
        ("Recorders", DEST / "Recorders.html"),
        ("Retry history", DEST / "Retry_History.html"),
        ("Thesis review", DEST / "Solver_Review.html"),
        ("13 / 25 layout", DEST / "Level_Layout.html"),
    ]:
        if path.is_file():
            ttk.Button(
                reviews, text=caption, command=lambda p=path: os.startfile(p.resolve())
            ).pack(side="left", padx=2)

    def open_report(resolve):
        path = resolve(DEST)
        if path is None:
            hint.config(text="This report is not available yet.")
            return
        try:
            os.startfile(path.resolve())
        except OSError as error:
            hint.config(text=f"Could not open the report. {error}")

    reports = {}
    for title, resolve in (
        ("M0–M6 nonlinear Kobe", batch_file),
        ("M0–M6 comparison", comparison_file),
        ("Mesh check", mesh_file),
        ("Stress checks", stress_file),
        ("Direct Kobe pilots", direct_kobe_file),
        ("Fitted M6 trials", fitted_file),
        ("Material register", material_file),
    ):
        button = ttk.Button(
            study, text=title, command=lambda fn=resolve: open_report(fn)
        )
        button.pack(side="left", padx=2)
        reports[resolve] = button
    for caption, path in [
        ("Step trials Excel", DEST.parent / "M6_Step_Trials.xlsx"),
        ("Step trials Word", DEST.parent / "M6_Step_Trials.docx"),
    ]:
        if path.is_file():
            ttk.Button(
                projects, text=caption, command=lambda p=path: os.startfile(p.resolve())
            ).pack(side="left", padx=2)
    ttk.Button(projects, text="Linked results", command=launch).pack(
        side="left", padx=2
    )
    for suffix, caption in [
        (".ospj", "Installed Studio"),
        (".osmodel", "Portable Studio (copy path)"),
    ]:
        ttk.Button(projects, text=caption, command=lambda s=suffix: launch(s)).pack(
            side="left", padx=2
        )

    def tick():
        for resolve, button in reports.items():
            button.configure(state="normal" if resolve(DEST) else "disabled")
        try:
            source = evidence if peaks is not None else DEST / "Live.json"
            data = read(source)
            stale = historical(source, data, time.time())
            rows = snapshot_rows(data["rows"]) if stale else data["rows"]
            for i, row in enumerate(rows):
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
            if peaks is not None:
                for i, metric in enumerate(data["metrics"]):
                    if peaks.exists(str(i)):
                        peaks.item(str(i), values=metric)
                    else:
                        peaks.insert("", "end", iid=str(i), values=metric)
                interval_note.config(
                    text="Saved interval data · Current activity unverified"
                    if stale
                    else "\n".join(data.get("interval_lines", []))
                )
                pace.config(
                    text="Historical pilot · No live finish estimate"
                    if stale
                    else "\n".join(data.get("pace_lines", []))
                )
                for iid in retries.get_children():
                    retries.delete(iid)
                for row in data.get("retry_rows", []):
                    if stale and row[2] != "Reached":
                        row[2] = "—"
                    retries.insert("", "end", values=row)
            status.config(
                foreground="#984109" if stale else "#145957",
                text=("Historical pilot · Last queue update " if stale else "")
                + data["updated"]
                + (
                    ""
                    if stale
                    else f"   ·   Available RAM {data['available_gib']:.1f} GiB"
                ),
            )
        except (OSError, ValueError, KeyError):
            status.config(text="Awaiting a readable progress receipt")
        root.after(5000, tick)

    tick()
    root.mainloop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--link-studios", action="store_true")
    parser.add_argument(
        "--material-links",
        action="store_true",
        help="Link the published Kobe and thesis reports from the registered Studio evidence page",
    )
    parser.add_argument(
        "--short-links",
        action="store_true",
        help="Verify and publish shorter Studio paths without launching the GUI",
    )
    args = parser.parse_args()
    if args.link_studios:
        link()
    if args.material_links:
        print(link_materials())
    if args.short_links:
        print(review_paths(short=True)[0])
    elif not args.link_studios and not args.material_links:
        window()
