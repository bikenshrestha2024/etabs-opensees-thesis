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
    from .m6_direct_queue import DEST, FIELDS, REF, digest, read, write
else:
    from m6_direct_queue import DEST, FIELDS, REF, digest, read, write


def material_file(dest):
    """The register is an optional local report, independent of the solver inputs."""
    path = dest / "Materials.html"
    try:
        if path.is_file() and path.stat().st_size and path.resolve() == path.absolute():
            return path
    except OSError:
        return None
    return None


def link_materials():
    """Add a shortcut beside the existing Direct evidence link in both Studios."""
    page, _ = verify()
    register = material_file(DEST)
    if register is None:
        raise ValueError("Expected a local Direct/Materials.html")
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
            "Review the existing Studio evidence link before adding materials"
        )
    badge = (
        f' <a id="m6-materials" href="{relative(register)}" target="_blank" '
        'rel="noopener">Material register</a>'
    )
    if 'id="m6-materials"' in text:
        if section.count(badge) == 1 and text.count('id="m6-materials"') == 1:
            return page
        raise ValueError("Review the existing Studio material link")
    backup = DEST / "Before_Material_Link.html"
    if not backup.exists():
        with backup.open("xb") as handle:
            handle.write(raw)
    if backup.read_bytes() != raw or page.read_bytes() != raw:
        raise ValueError("Studio results or material link backup changed")
    updated = section.replace("<iframe ", badge + "<iframe ", 1)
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

    def rebase(match):
        link = html.unescape(match["link"])
        parts = urlsplit(link)
        if parts.scheme or link.startswith(("#", "//")):
            return match[0]
        resolved = urlsplit(urljoin(page.as_uri(), link))
        path = Path(url2pathname(resolved.path)).resolve()
        if not path.is_file() or not path.is_relative_to(REF.resolve().parent):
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


def window():
    import tkinter as tk
    from tkinter import ttk

    sys.path.insert(0, str(Path.cwd()))
    from kobe_gui import installed, portable

    root = tk.Tk()
    root.title("OpenSeesPy   ·   M6 Kobe response, retries and ETA")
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
    buttons = ttk.Frame(main)
    buttons.pack(fill="x", pady=8)
    hint = ttk.Label(
        main,
        text="Research only. See Retry history for the 2.45–3.45 s window and solver costs. Closing this view leaves the jobs running.",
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
            page, copies = review_paths()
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
            "Live details",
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

    def open_register():
        path = material_file(DEST)
        if path is not None:
            os.startfile(path.resolve())
        else:
            hint.config(text="The material register is not available yet.")

    register = ttk.Button(reviews, text="Material register", command=open_register)
    register.pack(side="left", padx=2)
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
        register.configure(state="normal" if material_file(DEST) else "disabled")
        try:
            source = evidence if peaks is not None else DEST / "Live.json"
            data = read(source)
            stale = (
                time.time() - source.stat().st_mtime > 90
                and not (DEST / "Exit.json").is_file()
            )
            rows = data["rows"]
            for i, row in enumerate(rows):
                if stale:
                    row[-1] = "—"
                    if row[1] not in {"FAILED", "FULL SOLVER COMPLETE"}:
                        row[1] = "Verify worker"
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
                    text="Stale interval data"
                    if stale
                    else "\n".join(data.get("interval_lines", []))
                )
                pace.config(
                    text="Finish estimates held"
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
                text=("Stale receipt · " if stale else "")
                + data["updated"]
                + f"   ·   Available RAM {data['available_gib']:.1f} GiB"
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
        help="Link an existing Materials.html directly from the registered Studio evidence page",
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
