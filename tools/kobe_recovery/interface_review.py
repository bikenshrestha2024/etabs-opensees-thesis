"""Reconcile signed force histories and numerical stiffness evidence. [REF interface_review.py.md]"""

import csv
import hashlib
import json
import math
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from .inverted_design import check, read, sha, study
from .nodal_review import table
from .stress_review import checked_scans

AXES = ("XY", "YX")
COLUMNS = (
    "apex_Fz_kN",
    "h462_kN",
    "h710_kN",
    "drift_pct",
    "link105009_kN",
    "link105010_kN",
)


def grid(path, step, expected):
    """Ignore off-grid subdivisions only after verifying clocks and hashes."""
    check(sha(path) == expected, "Changed history")
    with path.open(newline="") as f:
        rows = np.asarray(
            [[float(r[key]) for key in ("t", *COLUMNS)] for r in csv.DictReader(f)]
        )
    check(
        rows.size and np.isfinite(rows).all() and np.all(np.diff(rows[:, 0]) > 0),
        "Invalid accepted clocks",
    )
    ticks = np.rint(rows[:, 0] / step)
    kept = abs(rows[:, 0] - step * ticks) < 1e-8
    check(
        np.array_equal(ticks[kept], np.arange(round(7 / step) + 1))
        and abs(rows[-1, 0] - 7) < 1e-8,
        "Incomplete common grid",
    )
    check(
        np.max(abs(rows[:, 1] + (rows[:, 5] + rows[:, 6]) * 3.8 / math.hypot(3, 3.8)))
        < 1e-7,
        "Incorrect signed action",
    )
    return rows[kept, 1:], rows[:, 0]


def local(root, axis, n, rig):
    folder = root.parent / "KobeReversal/MotionRepeat" / f"{axis}_{n}"
    meta = read(folder / "Interface.json")
    r = read(folder / "Report.json")
    ref = rig["cases"][axis]
    control = root.parent / "KobeReversal/Corrected" / (axis + "_32") / "Damping.json"
    hashes = read(root / "Common_cut.json")["cases"][axis + "_32"]["hashes"]
    check(sha(control) == hashes["Damping.json"], "Changed preload control")
    damping = read(control)
    # Git can check out the same text with either Windows or Unix newlines.
    driver = Path(__file__).with_name("interface_cut.py").read_text(encoding="utf8")
    check(
        meta["driver"]
        in {
            hashlib.sha256(driver.replace("\n", end).encode()).hexdigest()
            for end in ("\n", "\r\n")
        },
        "Unmatched interface driver",
    )
    check(
        meta["model"] == rig["model"]
        and meta["preload"] == damping["preload_basis"] == "M6_SOURCE_FACTORED_ONCE_V2"
        and abs(meta["gravity_kN"] - damping["preload_total_kN"]) < 1e-7
        and all(
            meta[k] == damping[k]
            for k in (
                "alpha",
                "beta",
                "periods",
                "receipt",
                "mass_only",
                "counts",
                "structural",
            )
        )
        and meta["axis"] == r["axis"] == axis
        and meta["basis"] == read(root / "Interface/Verified.json")
        and meta["schedule_sha256"] == rig["schedule"]
        and meta["apex"] == 4860
        and meta["peak_boundary_error"] < 1e-8
        and len(set(meta["lower"] + meta["upper"])) == 48
        and {1204, 1208}.issubset(meta["lower"])
        and {1304, 1308}.issubset(meta["upper"])
        and 4860 not in meta["upper"] + meta["lower"]
        and r["research_runtime"]["pyd_sha256"] == ref["cut_solver_sha256"]
        and r["input"]["identity"] == ref["identity"]
        and r["complete"]
        and r["smooth"]
        and r["test"] == "NormDispAndUnbalance"
        and r["tol"] == 1e-8
        and r["mixed_rhs"] == 1e-5
        and r["balanced"]
        and r["divisions"] == n
        and r["through_s"] == 7
        and not r.get("failure"),
        "Boundary study mismatch",
    )
    values, times = grid(folder / "History.csv", 0.0025, r["sha256"])
    check(len(times) == r["states"], "State count")
    stress, _, _ = checked_scans(folder, times, core=False, use_wall_limit=True)
    peaks = r["response"]["peak_abs"]
    return values, {
        "retries": r["retries"],
        "states": len(times),
        "elapsed_s": r["elapsed_s"],
        "peak_drift_pct": r["peak_drift_pct"],
        "stress_kPa": stress,
        "residual_kN": peaks["node_force_kN"],
        "apex_residual_kN": peaks["n4860_error_kN"],
        "sha256": r["sha256"],
        "inputs_sha256": {
            f.name: sha(f)
            for f in (
                folder / name
                for name in (
                    "Interface.json",
                    "Report.json",
                    "Wall_Scan.csv",
                    "Coupling_Scan.csv",
                )
            )
        },
        "driver": meta["driver"],
    }


def compare(home, root, rig, axis, idx):
    file = study(home, "M6") / "M6" / ("M6_Kobe_" + axis) / "History.npz"
    check(sha(file) == rig["cases"][axis]["history_sha256"], "Wrong projection")
    with np.load(file) as h:
        check(
            np.allclose(h["time_s"][:701], np.arange(701) / 100, rtol=0, atol=1e-8),
            "Clock",
        )
        modal = -3.8 / np.hypot(3, 3.8) * h["force_kN"][:701, idx].sum(axis=1)
    key = axis + "_32"
    fixed, _ = grid(
        root.parent / "KobeReversal/Corrected" / key / "History.csv",
        0.01,
        read(root / "Common_cut.json")["cases"][key]["hashes"]["History.csv"],
    )
    coarse, a = local(root, axis, 4, rig)
    fine, b = local(root, axis, 8, rig)
    mask = np.minimum(coarse[:, 3], fine[:, 3]) >= 0.30
    check(mask.any() and a["driver"] == b["driver"], "No matched higher drift")
    change = np.max(abs(fine[mask] - coarse[mask]), axis=0)
    z = fine[::4, 0]
    diff = abs(z - modal)
    control = abs(fixed[:, 0] - modal)
    ref = rig["cases"][axis]
    check(
        abs(control.max() - ref["grid_max_gap_kN"]) < 0.002,
        "Inconsistent fixed-base control",
    )
    return {
        "coarse": a,
        "fine": b,
        "higher_samples": int(mask.sum()),
        "refinement_kN": {
            name: float(x)
            for name, x in zip(COLUMNS, change, strict=True)
            if name.endswith("kN")
        },
        "fixed_peak_kN": float(abs(fixed[:, 0]).max()),
        "moving_peak_kN": float(abs(z).max()),
        "modal_peak_kN": float(abs(modal).max()),
        "fixed_gap_kN": float(control.max()),
        "moving_gap_kN": float(diff.max()),
        "at_s": float(np.argmax(diff) / 100),
        "rig_gap_kN": ref["max_difference_from_modal_kN"][
            "rig_modal_vertical_and_feet"
        ],
        "signed_kN": np.column_stack([modal, fixed[:, 0], z]).round(6).tolist(),
    }


def build(home):
    root = home / "Joint_Review/Consistency/NodePhases"
    rig, k, features, ritz = [
        read(root / (key + ".json"))
        for key in (
            "Apex_compatibility",
            "Condition_trace",
            "Stiffness_review",
            "Interface_ritz",
        )
    ]
    plan = study(home, "M6") / "Selected/M6.json"
    check(
        sha(plan)
        == rig["schedule"]
        == k["selection"]
        == features["schedule_sha256"]
        == ritz["selection"]
        and features["capture_sha256"] == k["capture_sha256"]
        and ritz["modes_sha256"]
        == k["preload_modes_sha256"]
        == sha(root / "PreloadModes.npz")
        and sha(root / "Common_cut.json") == rig["cut_sha256"]
        and sha(root / "Interface/Verified.json") == rig["interface_sha256"],
        "Checks from different studies",
    )
    idx = [j for j, x in enumerate(read(plan)["links"]) if x["node_j"] == 4860]
    check(len(idx) == 2, "Incorrect legs")
    for axis in AXES:
        identity = rig["cases"][axis]["identity"]
        check(
            ritz["inputs"][axis] == [identity["x_sha256"], identity["y_sha256"]],
            "Record mismatch",
        )
    series = {axis: compare(home, root, rig, axis, idx) for axis in AXES}
    check(
        series["XY"]["fine"]["driver"] == series["YX"]["fine"]["driver"],
        "Different cut drivers",
    )
    data = {
        "cases": series,
        "model": rig["model"],
        "schedule": rig["schedule"],
        "scope": "Research only, production held",
        "checks": {
            f.name: sha(f)
            for f in [
                root / (name + ".json")
                for name in (
                    "Apex_compatibility",
                    "Condition_trace",
                    "Stiffness_review",
                    "Interface_ritz",
                )
            ]
        },
    }
    return data, k, features, ritz


def render(data, k, features, ritz):
    pairs, steps = [], []
    for axis, case in data["cases"].items():
        pairs.append(
            [
                axis,
                *[
                    f"{case[q]:.2f}"
                    for q in (
                        "modal_peak_kN",
                        "fixed_peak_kN",
                        "moving_peak_kN",
                        "fixed_gap_kN",
                        "moving_gap_kN",
                        "at_s",
                    )
                ],
                f"{case['rig_gap_kN']:.4f}",
            ]
        )
        d, fine = case["refinement_kN"], case["fine"]
        steps.append(
            [
                axis,
                f"{fine['peak_drift_pct']:.4f}",
                f"{case['coarse']['retries']} / {fine['retries']}",
                *[f"{d[q]:.4f}" for q in COLUMNS[:3]],
                f"{fine['stress_kPa']:.2g}",
                f"{fine['residual_kN']:.2g}",
            ]
        )
    static = k["static"]
    cond = k["launcher38"]["condition"]
    tr = features["transfer"]["counts"]
    rows = [
        [
            r["assignment"],
            r["modes"],
            f"{r['flexibility_mm_per_kN']:.8f}",
            f"{r['roof_mm']:.2f}",
            f"{r['drift_pct']:.4f}",
            f"{r['first7_apex_kN']:.2f}",
            f"{r['peak_apex_kN']:.2f}",
            f"{r['refinement_apex_kN']:.5f}",
            f"{r['basis_apex_kN']:.3f}" if r["modes"] > 96 else "—",
        ]
        for r in ritz["rows"]
        if "refinement_apex_kN" in r
    ]
    check(
        len(rows) == 6
        and {(r[0], r[1]) for r in rows}
        == {(a, n) for a in AXES for n in (96, 138, 180)}
        and ritz["duration_s"] == 40.94
        and math.isclose(
            ritz["static_mm_per_kN"], k["compliance"]["full_mm_per_kN"], rel_tol=1e-7
        ),
        "Missing refinement or inconsistent compliance",
    )
    profiles = [
        [
            r["axis"],
            r["basis"],
            f"{r['moving_mass_t']:,.1f}",
            f"{r['min_adjacent']:.3f}",
            f"{r['min_three']:.3f}",
            len(r["flagged_storeys"]),
        ]
        for r in features["static"]
    ]
    template = (
        Path(__file__).with_name("interface_plot.html").read_text(encoding="utf8")
    )
    sections = {
        "flexibility": f"{k['compliance']['full_mm_per_kN']:.8f}",
        "fraction": f"{k['compliance']['preload96_fraction']:.3%}",
        "pairs": table(
            "Kobe|Modal peak|Fixed peak|Moving peak|Fixed gap|Moving gap|At s|Rig gap",
            pairs,
        ),
        "steps": table(
            "Kobe|Peak drift %|Retries|Δ4860 kN|Δ462 kN|Δ710 kN|Wall Δ kPa|Residual kN",
            steps,
        ),
        "stiffness": table(
            "System|Measure|Value",
            [
                ["Entire tower", "Raw κ₁ estimate", f"{cond['raw']:.3g}"],
                ["Entire tower", "Scaled κ₁ estimate", f"{cond['scaled']:.3g}"],
                [
                    "Interior",
                    "Scaled κ₁ estimate",
                    f"{static['interior_condition_1_lower']:,.0f}",
                ],
                [
                    "Diaphragm complement",
                    "Scaled κ₁",
                    f"{static['retained_condition_1']:,.0f}",
                ],
                [
                    "Recovered equations",
                    "Largest force residual",
                    f"{static['residual_force_kN_max']:.3g} kN",
                ],
                [
                    "Recovered equations",
                    "Largest moment residual",
                    f"{static['residual_moment_kNm_max']:.3g} kN·m",
                ],
            ],
        ),
        "counts": f"{tr['nodes']:,} nodes · {tr['elements']:,} elements · {tr['free_dof_flags']} free-DOF flags · {tr['consistency_flags']} consistency flags",
        "profiles": table(
            "Axis|Forcing basis|Moving t|Min adjacent|Min three above|Flags", profiles
        ),
        "modes": table(
            "Kobe|Vectors|mm/kN|Roof mm|Drift %|7 s peak kN|40.94 s peak kN|Step Δ kN|Basis Δ kN",
            rows,
        ),
        "traces": json.dumps(
            {a: c["signed_kN"] for a, c in data["cases"].items()}, allow_nan=False
        ),
    }
    for key, value in sections.items():
        template = template.replace("<!--" + key + "-->", value)
    return template


def publish(home):
    values = build(home)
    html = render(*values)
    root = home / "Joint_Review/Consistency/NodePhases"
    for name, content in (
        ("Interface.json", json.dumps(values[0], allow_nan=False)),
        ("Interface.html", html),
    ):
        with NamedTemporaryFile("w", dir=root, encoding="utf8", delete=False) as f:
            f.write(content)
        Path(f.name).replace(root / name)


if __name__ == "__main__":
    publish(Path.cwd())
