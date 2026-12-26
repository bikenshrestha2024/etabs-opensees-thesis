"""Cross-check a full P25 rerun against the retained common schedule.
[REF docs/validation/P25.md, docs/validation/R90_PLATE_DETAIL.md]
"""

import csv
import json
import math
from pathlib import Path

import numpy as np

from components.nbc105.p25 import (
    OFFSET,
    checked_plan,
    require,
    sha256_file,
    verified_script,
)


def audit_arrays(block, nodes, tags):
    """One displacement per DOF and one global action per element-end DOF. [REF docs/source/components/nbc105/p25_review.py.md]"""
    for key, expected in (("nodes", nodes), ("tags", tags)):
        a = block[key]
        require(
            np.array_equal(np.sort(a), expected),
            f"Missing, overlapping or unexpected {key}",
        )
    u = block["displacements"]
    force = block["global_end_forces"]
    sizes = block["sizes"]
    require(u.shape == (len(nodes), 6) and np.isfinite(u).all(), "nodal response")
    require(
        sizes.shape == tags.shape
        and np.isin(sizes, [12, 24, 30]).all()
        and force.shape == (int(sizes.sum()),)
        and np.isfinite(force).all(),
        "element response",
    )


def coverage(case, batch, identity):
    """Compare elements, supports and recorders of a plated run with its plan. [REF docs/source/components/nbc105/p25_review.py.md]"""
    name = case.root.name
    folder = batch / name
    from components.nbc105.p25 import plan

    spec = (
        checked_plan(case, folder / "Plate.json")
        if "boundary_trial" in json.loads((folder / "Plate.json").read_bytes())
        else plan(case, verified_script(case))
    )
    identity["spec"] = sha256_file(folder / "Plate.json")
    identity["python"] = sha256_file(folder / (name + ".py"))

    def ids(kind, key):
        with (
            verified_script(case)
            .with_name(f"{name}_{kind}.csv")
            .open(encoding="utf-8-sig") as f
        ):
            return [int(row[key]) for row in csv.DictReader(f)]

    nodes = np.sort(ids("Nodes", "node"))
    plates = {t + OFFSET for t in spec["plate_ids"]}
    tags = np.sort(ids("Elements", "element") + list(plates))
    require(
        len(set(tags)) == len(tags) and len(set(nodes)) == len(nodes), "source tags"
    )
    path = folder / "analysis"
    files = sorted(path.glob("*_domain.npz"))
    modal = sorted(path.glob("*_elements.npz"))
    with (path / "uls_static.csv").open(encoding="utf-8-sig") as f:
        names = {x["case"] for x in csv.DictReader(f)}
    with (path / "sls_static.csv").open(encoding="utf-8-sig") as f:
        names.update(x["case"] for x in csv.DictReader(f))
    expected = names | {"gravity", "ULS_gravity", "uls_preload", "sls_preload"}
    require(
        len(files) == 36
        and len(modal) == 12
        and {p.stem.removesuffix("_domain") for p in files} == expected,
        "missing or repeated case",
    )
    for f in files + modal:
        with np.load(f) as a:
            audit_arrays(a, nodes, tags)
            require(
                (a["sizes"][np.isin(a["tags"], list(plates))] == 24).all(),
                "plate recorder",
            )
    inputs = json.loads((path / "complete.json").read_bytes())["inputs"]
    return dict(
        layout=name,
        nodes=len(nodes),
        elements=len(tags),
        plate_shells=len(plates),
        static_samples=len(files),
        modal_envelopes=len(modal),
        net_dead_added_kN=spec["full_added_kN"],
        seismic_added_kN=sum(spec["story_added_kN"]),
        gravity_kN=inputs["fullWeight"],
        seismic_kN=sum(inputs["weights"]),
        **spec["counts"],
    )


def yield_screen(actions, length):
    """Elastic section proxy, kN and m to MPa. No local buckling, weld or connector check.
    [REF docs/validation/P25.md, nominal project plate Fy 345 MPa]
    """
    p, v, _, _, m, _ = np.moveaxis(np.abs(actions), -1, 0)
    normal = (p + 6 * m / length) / (0.025 * length * 1000)
    shear = 1.5 * v / (0.025 * length * 1000)
    return np.hypot(normal, math.sqrt(3) * shear)


def steel(name, walls, files):
    """Envelope steel cut forces separately from the RC. Do not add peaks from different modes. [REF docs/source/components/nbc105/p25_review.py.md]"""
    pier = np.array([w["kind"] == "PIER" for w in walls])
    length = np.array([float(w["length_m"]) for w in walls])[pier, None]
    for key, folder in sorted(files.items()):
        with np.load(folder / "Plate_cuts.npz") as a:
            require(
                a["members"].tolist() == [w["member"] for w in walls],
                "steel cut mismatch",
            )
            data = np.abs(a["static"]) + np.abs(a["spectrum"])
            require(
                data.shape == (475, 12)
                and np.isfinite(data).all()
                and not data[~pier].any(),
                "unexpected plate action",
            )
        stress = yield_screen(data[pier].reshape(-1, 2, 6), length)
        i, j = np.unravel_index(stress.argmax(), stress.shape)
        peak = stress[i, j]
        yield {
            "layout": name,
            "case": key,
            "member": walls[np.flatnonzero(pier)[i]]["member"],
            "end": ("BOTTOM", "TOP")[j],
            "cuts": len(length) * 2,
            "peak_proxy_MPa": peak,
            "nominal_yield_MPa": 345,
            "ratio": peak / 345,
            "above": int((stress > 345).sum()),
        }


def extra(tables, case, a, m, files, batch, identity):
    """Add the coverage, plate, diagonal and source rows of one layout. [REF docs/source/components/nbc105/p25_review.py.md]"""
    from components.nbc105.p25_coupling import trial
    from components.nbc105.p25_schedule import compare_source
    from components.nbc105.p25_tcl import generate

    name = case.root.name
    row = coverage(case, batch, identity)
    row.update(
        BRACE=row.get("BRACE", 0), FVD_sites=sum(x["legs"] for x in m["dampers"])
    )
    layout = int(name[1:])
    require(
        row["BRACE"] == [0, 20, 0, 56, 36, 112, 72][layout]
        and row["FVD_sites"] == [0, 0, 20, 0, 20, 0, 40][layout],
        "R90 configuration",
    )
    if "boundary_trial" in json.loads((batch / name / "Plate.json").read_bytes()):
        from components.nbc105.p25_ribs import add

        add(tables, case, a, m)
    tables["Coverage"].append(row)
    tables["Plate"].extend(steel(name, a.walls, files))
    for candidate in trial(name, a, m):
        candidate["angle"] = candidate.pop("angle_deg")
        tables["Diagonal_trial"].append(candidate)
    tables["Source_check"].append(
        compare_source(case, json.loads((batch / name / "Plate.json").read_bytes()))
    )
    identity["tcl"] = sha256_file(generate(case, batch, check=True))


def score(rows):
    """Number of checks and number of failed checks. [REF docs/source/components/nbc105/p25_review.py.md]"""
    return sum(int(r["checked"]) for r in rows), sum(
        int(r["checked"]) - int(r["passed"]) for r in rows
    )


def comparison(tables):
    """Saved and proposed bars side by side for each layout, method and limit state. [REF docs/source/components/nbc105/p25_review.py.md]"""
    for name in [f"M{i}" for i in range(7)]:
        for method in ("Gravity", "ESM", "MRSM"):
            for state in ("ULS", "SLS"):
                if state == "SLS" and method == "Gravity":
                    continue

                def matches(row, name=name, method=method, state=state):
                    return (row["layout"], row["method"], row["state"]) == (
                        name,
                        method,
                        state,
                    )

                old = [x for x in tables["Combinations"] if matches(x)]
                new = [x for x in tables["Proposed_checks"] if matches(x)]
                count, before = score(old)
                second, after = score(new)
                require(
                    count
                    and count == second
                    and {(x["case"], x["group"]) for x in old}
                    == {(x["case"], x["group"]) for x in new},
                    "comparison inventory",
                )
                peak = max(new, key=lambda x: x["highest_use"])
                yield {
                    "layout": name,
                    "method": method,
                    "state": state,
                    "checks": count,
                    "retained_flags": before,
                    "proposed_flags": after,
                    "proposed_max": peak["highest_use"],
                    "group": peak["group"],
                    "member": peak["member"],
                }


def introduction(output, tables):
    """Opening text of the review with links to the scripts. [REF docs/source/components/nbc105/p25_review.py.md]"""
    links = []
    for row in tables["Coverage"]:
        name = row["layout"]
        links.append(
            " · ".join(
                f'<a href="../{name}/{name}.{ext}">{name}.{ext}</a>'
                for ext in ("py", "tcl")
                if (output.parent / name / (name + "." + ext)).is_file()
            )
        )
    if "Rib_forces" in tables:
        links.append(
            '<a href="../index.html">Boundary weight only · fixed P25 stiffness · release open</a>'
        )
    elif (output.parent.parent / "Revit25/index.html").is_file():
        links.append('<a href="../../Revit25/index.html">Revit IFC</a>')
    count, before = score(tables["Combinations"])
    _, after = score(tables["Proposed_checks"])
    section = (
        "<h2>Common reinforcement proposal</h2>"
        f"<p>{count:,} paired force checks · {before:,} retained flags · {after:,} proposed flags. "
        '<a href="Comparison.csv">Compare layouts and states</a> · <a href="Proposed_checks.csv">Governing members</a></p>'
        "<p>Proposed beams, columns and joints share one schedule. Diagonal_trial includes axial force. "
        "Proposed_boundary uses the net RC section. Detail tables are dimensional checks. "
        "Local pier proportions, cage interference and composite load transfer remain open. "
        "Retained bars, alternative trials and Annex B and IS comparisons follow separately.</p>"
    )
    return (
        f"<h2>Embedded plate · elastic comparison</h2><p>{' | '.join(links)}</p>"
        f"<p>Concrete wall shear uses 575 mm net. Maximum steel section proxy {max(x['ratio'] for x in tables['Plate']):.3f} of assumed yield. "
        "Review plate connections, local stresses, pier geometry and bar paths. The retained gross section ratios are comparative. "
        "No composite design or nonlinear acceptance. See Coverage for recorders, Plate for steel and Diagonal_trial for the proposed bars.</p>"
        + section
    )


def page(case):
    """Newest review page that matches the saved model, or None. [REF docs/source/components/nbc105/p25_review.py.md]"""
    from components.nbc105.r90_fixed_detail import snapshot

    match = snapshot(case, beam=True, plate=True)
    if not match:
        return None
    from components.nbc105.p25_dashboard import html

    report = Path(match["page"])
    overview = report.with_name("P25.html")
    if overview.is_file() and overview.read_text("utf-8") == html(report.parent):
        return overview
    return report


def queue_plan(root):
    """Isolate the seven plated studies. The UI stops between tasks or cancels one child. [REF docs/source/components/nbc105/p25_review.py.md]"""
    from datetime import UTC, datetime

    from components.ui.opensees_studio_case import load_case
    from components.validation.report_folder import TOGETHER, reports_root

    folder = (
        reports_root(root / "M0")
        / TOGETHER
        / datetime.now(UTC).strftime("P25_%Y%m%d_%H%M%S_%f")
    )
    jobs = []
    for i in range(7):
        name = f"M{i}"
        case = load_case(root / name)
        if not case.can_launch_analyses or not verified_script(case):
            raise ValueError("Write reviewed R90 beam scripts first for " + name)

        def add(label, module, *args):
            jobs.append(
                (
                    label,
                    [
                        "-m",
                        "components.nbc105." + module,
                        str(root),
                        str(folder),
                        *args,
                    ],
                )
            )

        add(name + "-P25", "p25", name)
        add(name + "-Tcl", "p25_tcl", name)
        for state in ("ULS", "SLS"):
            add(name + "-" + state, "p25_members", name, state)
    jobs.append(
        ("P25-review", ["-m", "components.nbc105.p25_review", str(root), str(folder)])
    )
    folder.mkdir(parents=True, exist_ok=False)
    return folder, jobs


def review(root, batch):
    """Check all seven plated layouts and write the review. [REF docs/source/components/nbc105/p25_review.py.md]"""
    from components.nbc105.p25_dashboard import publish
    from components.nbc105.r90_checks import common_review

    common_review(root, batch / "review", beam_batch=batch, plate=True)
    publish(batch / "review")


if __name__ == "__main__":
    import sys

    review(*[Path(x).resolve() for x in sys.argv[1:]])
