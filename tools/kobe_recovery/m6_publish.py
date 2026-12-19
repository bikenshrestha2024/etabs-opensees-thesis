"""Refresh local Excel and Word from the same audit. Never issue solver commands."""

import argparse
import datetime
import json
from pathlib import Path
import shutil
import subprocess
import time
import zipfile

if __package__:
    from .m6_live import read, read_pair, sha, write
    from .m6_results import snapshot
    from .m6_checks import verified_milestone
else:
    from m6_live import read, read_pair, sha, write
    from m6_results import snapshot
    from m6_checks import verified_milestone

FILES = ["M6_Kobe.xlsx", "M6_Kobe.docx"]
HEADERS = dict(
    Summary="I",
    Sizing="J",
    Inputs="D",
    Trials="L",
    Devices="N",
    Storeys="I",
    Gravity="I",
    Gauges="G",
    History="N",
)


def render(root, args, clocks):
    state = snapshot(root)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder = root / "Published" / stamp
    folder.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(root / "Results.json", folder / "Results.json")
    if read(folder / "Results.json") != json.loads(json.dumps(state)):
        raise ValueError("Concurrent snapshot changed")

    def run(*command, cwd=folder):
        subprocess.run(command, cwd=cwd, check=True, timeout=600)

    python = args.runtime / "python/python.exe"
    run(
        args.runtime / "node/bin/node.exe",
        "--max-old-space-size=1536",
        root / "build_m6.mjs",
    )
    book = folder / FILES[0]
    wd = args.sheets / "container_tools"
    printing = ["--middle"]
    styles = []
    for name, col in HEADERS.items():
        role = (
            "output"
            if name in ("Summary", "Sizing")
            else ("input" if name == "Inputs" else "support")
        )
        printing += ["--print-" + role, name]
        styles += [
            "--title",
            f"{name}!B2:{col}2",
            "--gutter",
            f"{name}!A",
            "--neutral-header",
            f"{name}!B6:{col}6",
        ]
    fmt = "import os,runpy; os.fchmod=getattr(os,'fchmod',lambda fd,mode: None);runpy.run_path('set_default_font.py',run_name='__main__')"
    for _ in range(2):
        run(python, "-c", fmt, book, *printing, cwd=wd)
    run(python, "check_style.py", book, *printing, *styles, cwd=wd)
    run(python, "check_formulas.py", book, "--direct-link", "Summary!B16:G19", cwd=wd)
    run(python, "check_worksheet_order.py", book, cwd=wd)
    run(python, root / "report_m6.py", args.docs)
    run(
        python,
        args.docs / "scripts/footnotes_report.py",
        folder / FILES[1],
        "--require-footnotes",
    )
    for name in FILES:
        with zipfile.ZipFile(folder / name) as archive:
            if archive.testzip() is not None:
                raise ValueError("Damaged Office package")
    receipt = root / "Publication.json"
    previous = read(receipt)["published"] if receipt.exists() else {}
    published = {}
    for name in FILES:
        target = root / name
        if target.exists() and previous.get(name) != sha(target):
            print("Keep untracked or edited copy", name, flush=True)
            continue
        tmp = root / ("new_" + name)
        shutil.copyfile(folder / name, tmp)
        try:
            tmp.replace(target)
        except PermissionError:
            print("Open report, new copy under", folder, flush=True)
            published[name] = previous.get(name)
        else:
            published[name] = sha(target)
    result = dict(
        folder=stamp,
        published=published,
        checked={n: sha(folder / n) for n in FILES},
        trigger=clocks,
        complete=state["complete"],
        accepted_s={r["axis"]: r["accepted_s"] for r in state["runs"]},
    )
    write(receipt, json.dumps(result))
    print(result, flush=True)


def triggers(root):
    values = {}
    for axis, folder in read_pair(root).items():
        p = read(root / folder / "Progress.json")
        t = p["accepted_s"]
        if t <= 0:
            raise ValueError("Awaiting first committed state")
        stage = p["status"]
        values[axis] = [
            folder,
            stage,
            verified_milestone(root / folder, p),
        ]
    return values


def main(args):
    root = Path(__file__).resolve().parent / "M6_Edge_Kobe"
    if not args.watch:
        render(root, args, triggers(root))
        return
    import msvcrt
    import traceback

    with (root / "publication.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        while True:
            try:
                clocks = triggers(root)
                receipt = root / "Publication.json"
                if not receipt.is_file() or clocks != read(receipt)["trigger"]:
                    render(root, args, clocks)
                if all(
                    q[1] in ("FAILED", "FULL SOLVER COMPLETE") for q in clocks.values()
                ):
                    return
                time.sleep(60)
            except (OSError, KeyError, ValueError, subprocess.SubprocessError):
                traceback.print_exc()
                time.sleep(120)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--runtime",
        type=Path,
        default=Path.home()
        / ".cache/codex-runtimes/codex-primary-runtime/dependencies",
    )
    cli.add_argument("--docs", type=Path, required=True)
    cli.add_argument("--sheets", type=Path, required=True)
    cli.add_argument("--watch", action="store_true")
    main(cli.parse_args())
