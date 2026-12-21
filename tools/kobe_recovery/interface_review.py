"""Reconcile signed force histories and numerical stiffness evidence. [REF interface_review.py.md]"""

import argparse
import csv
import hashlib
import json
import math
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from .inverted_design import check, read, sha, study
from .inverted_review import phase_section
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


def check_motion(axis, motion, identity):
    """Match the original A/B files to the axes used by the signed force study."""
    check(
        axis in AXES
        and motion["event"] == "Kobe"
        and [motion["source_sha256_" + key] for key in ("AB" if axis == "XY" else "BA")]
        == [identity["x_sha256"], identity["y_sha256"]],
        "Kobe phase input mismatch",
    )


def phase_evidence(root, rig, trace):
    """Require complete tower evidence even though the sizing view allows pending data."""
    files = [
        "Condition.json",
        "InvertedCommon/Report.json",
        "InvertedCommon/Capture.json",
        *(f"InvertedCommonDynamic1/{axis}/Report.json" for axis in AXES),
    ]
    hashes = {name: sha(root / name) for name in files}
    matrix, receipt, capture = (read(root / f) for f in files[:3])
    check(
        capture["scope"]["layout"] == "M6"
        and capture["scope"]["model_sha256"] == receipt["model_sha256"] == rig["model"]
        and capture["selection"]["schedule_sha256"]
        == rig["schedule"]
        == sha(root / "InvertedCommon/Schedule.json")
        and receipt["openings"] == 100
        and receipt["active_fvds"] == 40
        and matrix["capture_sha256"] == trace["capture_sha256"]
        and matrix["matrix_sha256"]
        == trace["matrix_sha256"]
        == capture["files"]["K.npz"]
        and matrix["phases"][-1]["csv_sha256"] == trace["node_map_sha256"]
        and matrix["phases"][-1]["equations"] == trace["launcher38"]["equations"],
        "Unmatched phase capture",
    )
    for axis in AXES:
        pilot = read(root / f"InvertedCommonDynamic1/{axis}/Report.json")
        check_motion(axis, pilot["motion"], rig["cases"][axis]["identity"])
    html = phase_section(root, rig["schedule"])
    check(
        all(sha(root / name) == digest for name, digest in hashes.items()),
        "Phase receipts changed during review",
    )
    return html, hashes


def build(home, pilot_pair=None, terminal_runs=(), release_pair=None):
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
    features["phase_html"], phase_hashes = phase_evidence(root, rig, k)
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
    data["checks"].update(phase_hashes)
    experiment = root / "UpperArmSensitivity.json"
    if experiment.is_file():
        sensitivity = read(experiment)
        check(
            all(
                sensitivity[name] == k[name]
                for name in ("capture_sha256", "matrix_sha256", "selection")
            )
            and sensitivity["builder_sha256"]
            == read(root / "InvertedCommon/Report.json")["inputs_sha256"][
                "header_builder_checked"
            ]
            and len(sensitivity["arms"]) == 100,
            "Unmatched floor tie experiment",
        )
        data["checks"][experiment.name] = sha(experiment)
        features["release_html"] = release_table(sensitivity)
    sweep_file = root / "Interface/Midpoint_Frozen_Bending_Sweep.json"
    if sweep_file.is_file():
        sweep = read(sweep_file)
        csv_file = sweep_file.with_suffix(".csv")
        check(
            sweep["matrix_sha256"] == k["matrix_sha256"]
            and sweep["capture_sha256"] == k["capture_sha256"]
            and sweep["csv_sha256"] == sha(csv_file),
            "Changed midpoint stiffness sweep",
        )
        with csv_file.open(newline="", encoding="utf-8") as stream:
            data["midpoint_sweep"] = list(csv.DictReader(stream))
        data["checks"][str(sweep_file.relative_to(root))] = sha(sweep_file)
    if pilot_pair is not None:
        from .phase_incidence import ties
        from .phase_pilot import snapshot

        data["gravity_arms"] = ties(root)
        data["pilot_phases"] = snapshot(
            root, pilot_pair, ritz["inputs"], data["gravity_arms"]
        )
    if terminal_runs:
        from .phase_release import terminal_evidence

        data["terminal_runs"] = [
            terminal_evidence(case, root, rig["model"], rig["schedule"])
            for case in terminal_runs
        ]
    if release_pair is not None:
        from .phase_incidence import ties
        from .phase_pilot import released_snapshot

        arms = data.get("gravity_arms") or ties(root)
        data["released_pilots"] = released_snapshot(
            root, release_pair, ritz["inputs"], arms
        )
    return data, k, features, ritz


def release_progress(pilots):
    rows, forces, springs = [], [], []
    for axis, case in pilots.items():
        row = [axis, escape(case["status"])]
        if "through_s" not in case:
            rows.append([*row, "—", "—", "—", "—", "—"])
            continue
        rows.append(
            [
                *row,
                f"{case['through_s']:.4f}",
                case["states"],
                f"{case['max_drift_pct']:.4f}",
                f"{case['stress_change_kPa']:.3g}",
                f"{case['max_mixed']:.3g}",
            ]
        )
        for tag, arm in case["arm_peaks"].items():
            forces.append(
                [
                    axis,
                    tag,
                    f"{arm['time_s']:.5f}",
                    f"{arm['Fx_kN']:+.3f}",
                    f"{arm['Fz_kN']:+.3f}",
                    f"{arm['My_kNm']:+.3f}",
                ]
            )
        for tag, spring in case["springs"].items():
            springs.append(
                [
                    axis,
                    tag,
                    f"{spring['signed_peak_kN']:+.2f}",
                    f"{spring['peak_s']:.5f}",
                    f"{spring['min_kN_m']:.3g}",
                    f"{spring['max_kN_m']:.3g}",
                ]
            )
    return (
        "<h3>Released arms in the 3.50 s Kobe pilots</h3>"
        + table(
            "Case|Solver status|Verified through s|States|Peak centre drift %|Wall Δ kPa|Mixed residual norm",
            rows,
        )
        + "<p>Committed rows check 100 opening spring histories, wall layer stress "
        "at unchanged strain and the independent dynamic equations. The terminal "
        "audit measures attached stresses and actions across all building nodes and "
        "extracts the current tangent. Look for its separate result below after capture.</p>"
        + (
            table(
                "Case|Instrumented opening|Time of peak absolute Fz s|Fx kN|Signed Fz kN|My kN·m",
                forces,
            )
            if forces
            else ""
        )
        + (
            "<details><summary>Shear and tangent at all 100 openings per case</summary>"
            + table(
                "Case|Opening|Signed peak shear kN|Time s|Min kN/m|Max kN/m", springs
            )
            + "</details>"
            if springs
            else ""
        )
    )


def stiffness_sweep(rows):
    """Show frozen-tangent sensitivity apart from the fresh equilibrium trials."""
    values = [
        [
            f"{float(r['midpoint_in_plane_bending_factor']):.2f}",
            f"{float(r['scaled_condition_lower']):.3g}",
            f"{float(r['roof_X_mm_per_kN']):.8f}",
            f"{float(r['relative_4860_mm_per_kN']):.8f}",
            f"{float(r['max_unbalanced_at_original_preload_kN']):.2f}",
        ]
        for r in rows
    ]
    return (
        "<h3>Intermediate upper-arm stiffness</h3>"
        "<p>Each sample changes only in-plane bending on the saved M6 gravity tangent. "
        "The last column gives the imbalance that would result if the original gravity "
        "displacements were kept. Any candidate used in a time history needs fresh gravity equilibrium.</p>"
        + table(
            "Retained bending fraction|Scaled condition estimate|Roof X mm/kN|4860 mm/kN|Imbalance kN",
            values,
        )
        + '<p><a href="Interface/Midpoint_Frozen_Bending_Sweep.csv">Download the stiffness sweep</a></p>'
    )


def terminal_table(runs):
    rows = []
    for run in runs:
        case = f"{run['axis']} · {'Released' if run['released'] else 'Control'}"
        phases = [
            [
                phase["name"],
                phase["energy"]["status"],
                f"{phase['scaled']['condition_1_lower']:.3g}"
                if "scaled" in phase
                else "Unavailable",
            ]
            for phase in run["phases"]
        ]
        channels = [
            [name, metric["nodes"], f"{metric['max']:.3g}"]
            for name, metric in run["refresh"]["channels"].items()
        ]
        arms = [
            [
                tag,
                f"{end['Fx_kN']:+.3f}",
                f"{end['Fz_kN']:+.3f}",
                f"{end['My_kNm']:+.3f}",
            ]
            for tag in ("462", "710")
            for end in [run["arm_actions"][tag]]
        ]
        rows.append(f"""<details><summary>{case} · {run["time_s"]:.4f} s · {run["drift_pct"]:.4g}% centre drift</summary>
        {table("Phase|Strain-energy screen|Scaled condition estimate", phases)}
        {table("Incident response|Nodes|Maximum same-state change", channels)}
        {table("Opening|Upper arm Fx kN|Upper arm Fz kN|Upper arm My kN·m", arms)}
        <p>Maximum FVD force refresh change {run["device_change_kN"]:.3g} kN.
        Maximum mixed free-equation residual norm through this time {run["max_mixed"]:.3g}.
        <a href="{escape(run["nodes_csv"], quote=True)}">Node-by-node CSV</a></p></details>""")
    return """<h3>Rebuilt M6 terminal checks</h3>
    <p>Each row comes from a fresh seismic gravity preload and a bounded Kobe run. The matrix is the
    current structural tangent at the stated time. Stress changes measure same-state re-evaluation
    on incident elements. Compare cases at matching times and use the reported drift to judge
    which motion range the cases cover.</p>""" + "".join(rows)


def release_table(record):
    """Keep the frozen-matrix sensitivity distinct from re-equilibrated histories."""
    rows = []
    for key, title in (
        ("control", "As captured"),
        ("released", "Bending terms removed"),
    ):
        r = record[key]
        values = [
            r["roof_X_mm_per_kN"],
            r["balanced_4860_mm_per_kN"],
            r["scaled"]["condition_1_lower"],
        ]
        check(
            r["energy"]["status"] == "positive"
            and all(0 < x < math.inf for x in values),
            "Invalid arm sensitivity",
        )
        rows.append([title, f"{values[0]:.9f}", f"{values[1]:.9f}", f"{values[2]:.4g}"])
    return (
        """<h2>How much does floor restraint matter?</h2>
    <p>In a copy of the preload matrix, remove the in-plane bending contribution of all 100 vertical upper arms. Apply a horizontal unit load at the roof, then a separate balanced vertical load at 4860 and its two feet. Larger flexibility means greater movement per unit load.</p>"""
        + table("Frozen matrix|Roof X mm/kN|4860 mm/kN|Scaled κ₁ estimate", rows)
        + """
    <aside>The alternative matrix is evaluated at the original displacements. A change to the physical connection requires fresh gravity equilibrium, damping checks and new dynamic histories. No pilot used this modification. <a href="UpperArmSensitivity.json">Arm checks and unit loads</a></aside>"""
    )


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
        "phases": features["phase_html"],
        "pilot_phases": "",
        "release": features.get("release_html", "")
        + (
            stiffness_sweep(data["midpoint_sweep"])
            if data.get("midpoint_sweep")
            else ""
        ),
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
    if "pilot_phases" in data:
        from .phase_pilot import render as pilot_table

        sections["pilot_phases"] = pilot_table(
            data["pilot_phases"], data["gravity_arms"]
        )
    sections["terminal_runs"] = (
        terminal_table(data["terminal_runs"]) if data.get("terminal_runs") else ""
    )
    sections["release_progress"] = (
        release_progress(data["released_pilots"]) if data.get("released_pilots") else ""
    )
    for key, value in sections.items():
        template = template.replace("<!--" + key + "-->", value)
    return template


def publish(home, pilot_pair=None, terminal_runs=(), release_pair=None):
    values = build(home, pilot_pair, terminal_runs, release_pair)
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pilot-pair",
        type=Path,
        help="Explicit Adaptive_700/Cube folder containing both orientations",
    )
    parser.add_argument("--terminal-run", action="append", type=Path, default=[])
    parser.add_argument("--release-pair", type=Path)
    args = parser.parse_args()
    publish(Path.cwd(), args.pilot_pair, args.terminal_run, args.release_pair)
