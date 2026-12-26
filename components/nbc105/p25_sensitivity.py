"""Paired linear trials beside the sealed P25 study. Never change the reference.
[REF docs/validation/P25_H6.md] kN, m, s. No time histories.
"""

import argparse
import json
import math
from datetime import UTC, datetime
from pathlib import Path

from components.nbc105 import p25, p25_review, p25_tcl
from components.nbc105.p25 import require, sha256_file
from components.nbc105.p25_h6 import _read, _write

VARIANTS = {
    "20": (0.020, 1.0),
    "25": (0.025, 1.0),
    "30": (0.030, 1.0),
    "25soft": (0.025, 0.5),
}
LAYOUTS = tuple(f"M{i}" for i in range(7))


def identity(layout, key, spec, run):
    """Reject stale cases and mixed profiles even when the base model SHA is identical. [REF docs/source/components/nbc105/p25_sensitivity.py.md]"""
    model = (spec.get("sensitivity_m", p25.T), spec.get("stiffness_factor", 1.0))
    require(
        layout in LAYOUTS
        and "boundary_trial" not in spec
        and "boundary_trial" not in run["inputs"]
        and run["layout"] == layout
        and run["stage"] == "all"
        and run["model_sha256"] == spec["model"]
        and VARIANTS[key] == model
        and tuple(run["inputs"].get("plate_variant", (0.025, 1.0))) == model,
        "wrong trial",
    )


def report(batch, study, layout, key):
    """Read and validate every static and modal capture for a layout. [REF docs/source/components/nbc105/p25_sensitivity.py.md]"""
    root = batch.parents[2]
    case = p25.load_case(root / layout)
    parent = batch if key == "25" else study / key
    folder = parent / layout
    spec = json.loads((folder / "Plate.json").read_bytes())
    run = json.loads((folder / "analysis/complete.json").read_bytes())
    identity(layout, key, spec, run)
    t, factor = VARIANTS[key]
    p25_tcl.generate(case, parent, check=True)
    anchor = json.loads((batch / "review/Snapshot.json").read_bytes())["study"][layout]
    required = ("spec", "python", "tcl")
    for f, category in zip(
        ("Plate.json", layout + ".py", layout + ".tcl"), required, strict=True
    ):
        require(
            sha256_file(batch / layout / f) == anchor[category], "P25 reference changed"
        )
    require(
        spec["model"] == anchor["model"] and spec["config"] == anchor["config"],
        "source changed",
    )
    fingerprint = {}
    coverage = p25_review.coverage(case, parent, fingerprint)
    inputs = run["inputs"]
    weight = sum(inputs["weights"])
    gravity = run["gravity_kN"]
    net = spec["full_added_kN"]
    dm = sum(spec["story_added_kN"])
    require(
        math.isclose(coverage["net_dead_added_kN"] * t / p25.T, net, abs_tol=1e-6)
        and math.isclose(coverage["seismic_added_kN"] * t / p25.T, dm, abs_tol=1e-6),
        "incorrect thickness correction",
    )
    ref = json.loads((batch / layout / "analysis/complete.json").read_bytes())
    for name in (
        "aw",
        "liveWeight",
        "schedule",
        "masters",
        "z",
        "width",
        "weights_sha256",
    ):
        require(inputs[name] == ref["inputs"][name], "changed input " + name)
    require(
        abs(gravity - ref["gravity_kN"] - net + coverage["net_dead_added_kN"]) < 0.01
        and abs(
            weight - sum(ref["inputs"]["weights"]) - dm + coverage["seismic_added_kN"]
        )
        < 0.01,
        "gravity or seismic mass inconsistent",
    )
    rows = []
    for state in ("uls", "sls"):
        actions = run[state]
        static = _read(folder / f"analysis/{state}_static.csv")
        initial = [
            float(r["ratio"])
            for r in static
            if r["case"].startswith("IS_INITIAL") and r["ratio"]
        ]
        require(len(initial) == (200 if state == "uls" else 0), "initial case count")
        with (folder / f"analysis/{state}_modes.csv").open() as stream:
            modes = stream.read().splitlines()[1:]
        require(len(modes) == 40, "mode count")
        for axis in "XY":
            ref_force = actions["reference"][axis]["esm_kN"]
            spectra = [
                actions["mrsm"][axis + "_" + e] for e in ("Eplus", "Eminus", "E0")
            ]
            require(
                all(
                    r["mass_pct"] >= 90
                    and r["displacement_factor"] == 1
                    and math.isclose(r["scale"], max(1, ref_force / r["raw_kN"]))
                    and math.isclose(r["scaled_kN"], r["raw_kN"] * r["scale"])
                    for r in spectra
                ),
                "spectrum scale or participation mismatch",
            )
            esm = actions["peak"]["ESM_" + axis] * 100
            mrsm = max(r["drift"] for r in spectra) * 100
            row = {
                "layout": layout,
                "variant": key,
                "thickness_mm": int(t * 1000),
                "steel_stiffness": factor,
                "state": state.upper(),
                "axis": axis,
                "gravity_kN": gravity,
                "seismic_kN": weight,
                "T1_s": float(modes[0].split(",")[0]),
                "ESM_base_kN": ref_force,
                "min_raw_MRSM_kN": min(r["raw_kN"] for r in spectra),
                "max_force_scale": max(r["scale"] for r in spectra),
                "min_mass_pct": min(r["mass_pct"] for r in spectra),
                "ESM_pct": esm,
                "MRSM_pct": mrsm,
                "max_initial_ratio": max(initial, default=""),
                "limit_pct": actions["limit"] * 100,
                "nodes": coverage["nodes"],
                "elements": coverage["elements"],
                "captures": coverage["static_samples"] + coverage["modal_envelopes"],
                "strength": "See retained study" if key == "25" else "Not assessed",
            }
            require(
                all(math.isfinite(v) for v in row.values() if isinstance(v, float)),
                "nonfinite result",
            )
            rows.append(row)
    audit = {
        "layout": layout,
        "variant": key,
        "reference": anchor["spec"],
        "spec": fingerprint["spec"],
        "script": fingerprint["python"],
        "tcl": sha256_file(folder / (layout + ".tcl")),
        "response": sha256_file(folder / "analysis/complete.json"),
    }
    return rows, audit


def queue_plan(case):
    """Use the same cancellable queue as the standalone controller. [REF docs/source/components/nbc105/p25_sensitivity.py.md]"""
    current = p25_review.page(case)
    if current is None:
        raise ValueError(
            "Finish the current P25 comparison before running sensitivity."
        )
    batch = current.parents[1]
    study = batch.parent / datetime.now(UTC).strftime("PlateFlex_%Y%m%d_%H%M%S_%f")
    jobs = []
    for key in VARIANTS:
        if key == "25":
            continue
        for layout in LAYOUTS:
            jobs.append(
                (
                    f"{layout}-{key}",
                    ["-m", __name__, str(batch), str(study), key, layout],
                )
            )
    # Regenerate both roof grids against the same seven layouts before the H6 analysis.
    jobs.append(("P25-IFC", ["-m", "components.ui.r90_revit", str(case.root.parent)]))
    for suffix, arg in (("piers", batch / "review"), ("roof", batch), ("h6", batch)):
        jobs.append(
            ("P25-" + suffix, ["-m", "components.nbc105.p25_" + suffix, str(arg)])
        )
    jobs.append(("Plate-comparison", ["-m", __name__, str(batch), str(study)]))
    study.mkdir(exist_ok=False)
    return study, jobs


def review(batch, study):
    """Read every thickness trial, compare it with its reference and save the table. [REF docs/source/components/nbc105/p25_sensitivity.py.md]"""
    rows = []
    evidence = []
    for layout in LAYOUTS:
        for key in VARIANTS:
            print("Auditing", layout, key, flush=True)
            data, audit = report(batch, study, layout, key)
            rows.extend(data)
            evidence.append(audit)
    out = batch / "review" / "Details"
    _write(out, "Sensitivity", rows)
    _write(out, "Identity", evidence)
    from components.nbc105.p25_detail_report import publish

    publish(batch / "review", study)


def main():
    """Command line of the thickness trials. [REF docs/source/components/nbc105/p25_sensitivity.py.md]"""
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("batch", type=Path)
    cli.add_argument("study", type=Path)
    cli.add_argument("variant", choices=("20", "30", "25soft"), nargs="?")
    cli.add_argument("layout", choices=LAYOUTS, nargs="?")
    opts = cli.parse_args()
    batch, study = opts.batch.resolve(), opts.study.resolve()
    require(
        batch.parent == study.parent and study != batch,
        "use a sibling sensitivity directory",
    )
    if opts.variant and opts.layout:
        t, eff = VARIANTS[opts.variant]
        p25.solve(
            batch.parents[2],
            study / opts.variant,
            opts.layout,
            thickness=t,
            participation=eff,
        )
    elif opts.variant or opts.layout:
        cli.error("supply both variant and layout")
    else:
        review(batch, study)


if __name__ == "__main__":
    main()
