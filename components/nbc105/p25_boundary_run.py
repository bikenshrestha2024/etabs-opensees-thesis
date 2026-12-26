"""Framed P25 quantity and mass sensitivity. Reference stiffness only.
[REF docs/validation/P25_BOUNDARY.md] No material changes to retained cases.
"""

import csv
from collections import Counter, defaultdict
from math import isclose, pi
from pathlib import Path

from components.model import p25_boundary as b
from components.model import p25_connector_grid as stud
from components.nbc105 import p25
from components.nbc105.p25_restraint import grid

LABEL = "C-H6.2 quantity trial / P25 reference stiffness only"


def segment(axis, at, u, level):
    """Boundary section at one position and storey of a wall line. [REF docs/source/components/nbc105/p25_boundary_run.py.md]"""
    if axis == "X":
        p25.require(
            at in b.X_LINES
            and (6000 <= u <= 8000 or 10000 <= u <= 14000 or 16000 <= u <= 18000),
            "outside fixed X pier",
        )
        return axis, at, 6000 if u <= 8000 else 10000 if u <= 14000 else 16000, level
    p25.require(
        axis == "Y" and at in b.Y_LINES and 6000 <= u <= 12000, "outside Y pier"
    )
    return axis, at, 6000, level


def takeoff():
    """Volumes in m³ by physical pier and storey. Split shared boxes once. [REF docs/source/components/nbc105/p25_boundary_run.py.md]"""
    quantities = defaultdict(Counter)
    webs = {x["tag"]: x for x in b.panels()}
    stud_m3 = (
        pi
        / 4
        * (
            stud.STEM_MM**2 * (stud.LENGTH_MM - stud.HEAD_THICKNESS_MM)
            + stud.HEAD_MM**2 * stud.HEAD_THICKNESS_MM
        )
        / 1e9
    )
    for row in b.members():
        kind, a, c, _ = row["tag"].split("-")
        level = row["level"]
        if kind == "VBE":
            x, y = int(a), int(c)
            keys = []
            if y in b.X_LINES:
                keys.append(segment("X", y, x, level))
            if x in b.Y_LINES:
                keys.append(segment("Y", x, y, level))
            p25.require(
                len(keys) == (2 if row["section"] == "BOX" else 1),
                "intersection accounting",
            )
        else:
            keys = [segment(a[0], int(a[1:]), int(c), level)]
        for key in keys:
            quantities[key][row["section"]] += b.volume(row) / len(keys)
        if kind == "WEB":
            web = webs[row["tag"]]
            count = 2 * len(grid(web["width"], web["height"]))
            quantities[key]["STUD"] += count * stud_m3
    p25.require(len(quantities) == 225, "pier coverage")
    return quantities


def apply(case, spec):
    """Replace P25 weight only. Same centreline RC volumes and quarter-load policy. [REF docs/source/components/nbc105/p25_boundary_run.py.md]"""
    p25.require("sensitivity_m" not in spec, "use reference P25")
    model = case.payload
    ledger = takeoff()
    script = p25.verified_script(case)
    with script.with_name(case.root.name + "_Elements.csv").open(
        encoding="utf-8-sig"
    ) as f:
        ids = {r["source"] for r in csv.DictReader(f) if r["family"] == "SHEAR WALL"}
    groups = defaultdict(list)
    for s in model["shells"]:
        if s["category"] != "SHEAR WALL" or str(s["object"]) not in ids:
            continue
        xyz = list(zip(*(model["nodes"][str(n)][:3] for n in s["nodes"])))
        x, y, z = [round(1000 * sum(a) / len(a)) for a in xyz]
        level = z // 3800 + 1
        key = (
            segment("X", y, x, level)
            if len(set(xyz[1])) == 1
            else segment("Y", x, y, level)
        )
        groups[key].append(s)
    p25.require(set(groups) == set(ledger), "reference wall coordinates")
    extra = defaultdict(float)
    totals = Counter()
    for key, group in groups.items():
        area = sum(s["area"] for s in group)
        length = 6 if key[0] == "Y" else 4 if key[2] == 10000 else 2
        p25.require(isclose(area, 3.8 * length, abs_tol=1e-6), "source pier area")
        totals.update(ledger[key])
        density = sum(ledger[key].values()) / area * (p25.STEEL - 24.992618)
        for s in group:
            for n in s["nodes"]:
                extra[int(n)] += s["area"] * density / 4
    dz = [0.0] * 25
    masses = {}
    z = [3.8 * (i + 1) for i in range(25)]
    p25.require(set(extra) == set(spec["dm"]), "mass nodes changed")
    for n, w in sorted(extra.items()):
        key = str(n)
        fixed = all(model["supports"].get(key, [0] * 6)[:2])
        masses[n] = [0 if fixed else w / p25.G, w / p25.G]
        if not fixed:
            for j, share in p25.storey_shares(model["nodes"][key][2], z, 0.0):
                dz[j] += w * share
    p25.require(
        isclose(sum(extra.values()), sum(totals.values()) * (p25.STEEL - 24.992618))
        and isclose(sum(dz), sum(m[0] for m in masses.values()) * p25.G),
        "weight balance",
    )
    return dict(
        spec,
        boundary_trial=LABEL,
        steel_m3=dict(totals),
        volume_m3=sum(totals.values()),
        dm=masses,
        delta_kN=dict(extra),
        story_added_kN=dz,
        full_added_kN=sum(extra.values()),
    )


def run(root, out, jobs=2):
    """Conda workers run in isolated processes. Never overwrite an earlier analysis. [REF docs/source/components/nbc105/p25_boundary_run.py.md]"""
    import os
    import subprocess
    import sys
    from concurrent.futures import ThreadPoolExecutor

    out.mkdir(parents=True, exist_ok=True)
    env = dict(
        os.environ,
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        PYTHONUTF8="1",
    )

    def worker(i):
        name = f"M{i}"
        if (out / name / "analysis/complete.json").exists():
            case = p25.load_case(root / name)
            spec = p25.checked_plan(case, out / name / "Plate.json")
            p25.require(spec.get("boundary_trial") == LABEL, "not a boundary trial")
            return
        with (out / (name + ".log")).open("x", encoding="utf8") as log:
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "components.nbc105.p25_boundary_run",
                    str(root),
                    str(out),
                    "--case",
                    name,
                ],
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
            )

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        list(pool.map(worker, range(7)))


def native_exe():
    """Path of the native OpenSees program in the active environment. [REF docs/source/components/nbc105/p25_boundary_run.py.md]"""
    import sys

    return Path(sys.prefix) / "native-opensees/04ed155c/bin/OpenSees.exe"


def queue_plan(root):
    """One cancellable job per action. Completed bundles remain separate. [REF docs/source/components/nbc105/p25_boundary_run.py.md]"""
    from datetime import UTC, datetime

    from components.validation.report_folder import TOGETHER, reports_root

    p25.require(native_exe().is_file(), "Conda native Tcl engine required")
    batch = (
        reports_root(root / "M0")
        / TOGETHER
        / datetime.now(UTC).strftime("Boundary25_%Y%m%d_%H%M%S_%f")
    )
    jobs = []

    def add(label, module, *args):
        jobs.append(
            (label, ["-m", "components.nbc105." + module, str(root), str(batch), *args])
        )

    for i in range(7):
        name = f"M{i}"
        case = p25.load_case(root / name)
        p25.require(
            case.can_launch_analyses and p25.verified_script(case),
            "Verified R90 beam scripts required",
        )
        add(name + "-weight", "p25_boundary_run", "--case", name)
        add(name + "-Tcl-gravity", "p25_boundary_run", "--native", name)
        for state in ("ULS", "SLS"):
            add(name + "-" + state, "p25_members", name, state)
    jobs.append(("Tcl-parity", ["-m", "components.nbc105.p25_parity", str(batch)]))
    add("Boundary-review", "p25_boundary_run", "--finish")
    batch.mkdir(parents=True, exist_ok=False)
    return batch, jobs


def native(root, batch, name):
    """Run the exported Tcl model of one layout with the native OpenSees program. [REF docs/source/components/nbc105/p25_boundary_run.py.md]"""
    import os
    import subprocess
    import sys

    from components.nbc105.p25_tcl import generate
    from components.shared.disk_space import compress

    folder = batch / name
    p25.require(
        not list(folder.glob(name + "_tcl_*")), "use a fresh native output folder"
    )
    script = generate(p25.load_case(root / name), batch, check=True)
    lib = Path(sys.prefix) / "Library"
    env = dict(
        os.environ,
        TCL_LIBRARY=str(lib / "lib/tcl8.6"),
        PATH=str(lib / "bin") + os.pathsep + os.environ["PATH"],
    )
    subprocess.run(
        [native_exe(), script.name, "--run", "gravity"],
        cwd=folder,
        env=env,
        stdin=subprocess.DEVNULL,
        check=True,
    )
    compress(next(folder.glob(name + "_tcl_*")))


def finish(root, batch):
    """Run the replay and the review after the analyses. [REF docs/source/components/nbc105/p25_boundary_run.py.md]"""
    from components.nbc105.p25_boundary_diagonals import replay
    from components.nbc105.p25_boundary_review import build
    from components.nbc105.r90_checks import common_review
    from components.ui.p25_boundary_ifc import generate
    from components.ui.p25_rise_ifc import generate as rise_layer
    from components.validation.report_folder import TOGETHER, reports_root

    p25.require(
        batch.parent == reports_root(root / "M0") / TOGETHER
        and batch.name.startswith("Boundary25"),
        "wrong report location",
    )
    common_review(root, batch / "review", beam_batch=batch, plate=True)
    replay(batch)
    generate(root, study=batch.name)
    rise_layer(root, study=batch.name)
    build(batch)
    print(batch / "index.html")


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--case", choices=[f"M{i}" for i in range(7)])
    mode.add_argument("--native", choices=[f"M{i}" for i in range(7)])
    mode.add_argument("--finish", action="store_true")
    p.add_argument("--jobs", type=int, choices=(1, 2, 3), default=2)
    a = p.parse_args()
    if a.finish:
        finish(a.root.resolve(), a.out.resolve())
    elif a.native:
        native(a.root.resolve(), a.out.resolve(), a.native)
    elif a.case:
        p25.solve(a.root.resolve(), a.out.resolve(), a.case, boundary=True)
    else:
        run(a.root.resolve(), a.out.resolve(), a.jobs)
