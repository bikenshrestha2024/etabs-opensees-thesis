"""Sensitivity to the trial axial extender length. The active pair remains unchanged."""

import argparse
import csv
import math
import os
import sys
from pathlib import Path

if __package__:
    from .m6_checks import screen_group, selected
    from .m6_live import read, sha
else:
    from m6_checks import screen_group, selected
    from m6_live import read, sha


def sizing_folder(study, shared):
    case = study / "M6_Edge_Kobe"
    return (case / "Load_Path/SharedPair" if shared else case) / "Sizing"


def check_shared(basis, mode_hash, source_motion, motion):
    """The original and shared assemblies have matching source data but different modes."""
    inventory = basis["before_host_removal"]
    if (
        basis["header_attachment"] != "SHARED_NODES"
        or inventory.get("ASDEmbeddedNodeElement", 0)
        or inventory.get("ElasticTimoshenkoBeam3d") != 200
        or basis["artifacts"]["Modes.npz"] != mode_hash
        or source_motion != [motion["x_sha256"], motion["y_sha256"]]
    ):
        raise ValueError("Shared header basis or Kobe waveform identity mismatch")


def verify(root, *, shared=False, check_only=False):
    """Validate saved rows or generate a new reduced screen in the chosen study."""
    if __package__:
        from .m6_results import check_extender
    else:
        from m6_results import check_extender

    plan = read(root / "Plan.json")
    screen = selected(root, plan, sha)
    home = root.parent
    if shared:
        if __package__:
            from .m6_joint_checks import verify_revision
        else:
            from m6_joint_checks import verify_revision
        verify_revision(home / "Modal_96/Demand.json", screen["model"])
        basis = read(root / "Basis.json")
        comparison = read(root / "Comparison.json")
        home = root.parents[2]
    if check_only:
        saved = check_extender(root, plan, screen)
        if shared:
            check_shared(basis, screen["basis"], comparison["motion"], saved["motion"])
        return saved
    out = root / "Sensitivity"
    if out.exists():
        raise FileExistsError(
            f"Preserve existing results at {out}. Use --check-only to verify."
        )
    sys.path.insert(0, str(home.parent))
    if (home.parent / "edge_modal.py").is_file():
        import edge_modal as m
    else:
        import modal as m
    import numpy as np
    from components.nonlinear_time_history.taylor_native_research import _trial_motion
    from components.ui.opensees_studio_inputs import linked_gui_pairs
    from openpyxl import load_workbook

    case = m.load_case(home / "Layouts/M6") if shared else m.edge_case("M6")
    if screen["source"] != m.digest(m.BOOK) or screen["model"] != case.model_sha256:
        raise ValueError("Changed assembly or workbook")
    if shared and case.config_sha256 != plan["source_sha256"][case.config_path.name]:
        raise ValueError("Changed linked motion case configuration")
    sys.path.append(str(m.BOOK.parent))
    import run_coupled_sizing as solver

    if screen["method"] != m.digest(Path(solver.__file__)):
        raise ValueError("Changed sizing method")
    data = load_workbook(m.BOOK, data_only=True, read_only=True)
    cat = data["Catalog"]
    if (cat["A13"].value, cat["A14"].value, cat["I5"].value, cat["I14"].value) != (
        20870,
        20880,
        "CB mm",
        None,
    ):
        raise ValueError("Review catalog dimensions")
    k_device = cat["H13"].value
    cb = cat["I13"].value
    props = {
        (plan["groups"][g]["inputs"]["Sizing!" + g + str(r)])
        for g in "CDEF"
        for r in [50]
    }
    (length,) = props
    (ea,) = {
        plan["groups"][g]["inputs"]["Sizing!" + g + "48"]
        * plan["groups"][g]["inputs"]["Sizing!" + g + "49"]
        for g in "CDEF"
    }
    data.close()

    def stiffness(mm):
        return 1 / (1 / k_device + mm / ea)

    if not all(
        math.isclose(group["K"], stiffness(length))
        for group in screen["groups"].values()
    ):
        raise ValueError("Inconsistent series spring")
    with np.load(root / "Modes.npz") as arrays:
        modes = dict(arrays)
    (motion,) = [p for p in linked_gui_pairs(case) if p["pair_id"] == "Kobe"]
    if shared:
        check_shared(basis, screen["basis"], comparison["motion"], motion)
    pair, values, steps = _trial_motion(
        Path(motion["x_path"]), Path(motion["y_path"]), 40.94, "XY"
    )
    if not (
        steps == 4094
        and pair["additional_spectral_scale"] == 1
        and pair["opensees_path_unit_factor"] == 9.81
    ):
        raise ValueError("Kobe record length or factor mismatch")
    record = {key: (0.01, np.array(v) * 9.81) for key, v in zip("AB", values)}
    rows = []
    cases = []
    for label, mm in [
        ("Clearance only", length - cb),
        ("Illustrative 5 m", 5000.0),
        ("Illustrative 4 m", 4000.0),
        ("Rigid extender", 0.0),
    ]:
        k = stiffness(mm)
        group_rows = {name: [] for name in plan["groups"]}
        for axis in ("XY", "YX"):
            for scale in (0.85, 1.0, 1.15):
                a, b = [
                    solver.history(
                        modes,
                        record,
                        axis,
                        [k] * 40,
                        [5471 * scale] * 40,
                        True,
                        step=dt,
                    )
                    for dt in (0.0025, 0.00125)
                ]
                err = float(
                    np.max(abs(a["force"] - b["force"]) / np.maximum(b["force"], 1))
                )
                if not (
                    a["duration"] == b["duration"] == 40.94
                    and 0 <= err <= 0.005
                    and b["dt_internal"] <= 0.00125
                ):
                    raise ValueError("Review sensitivity time step")
                for i, l in enumerate(plan["links"]):
                    r = {
                        "scenario": label,
                        "length_mm": mm,
                        "K": k,
                        "axis": axis,
                        "scale": scale,
                        "group": l["group"],
                        "tag": l["tag"],
                        "speed_mps": b["piston_speed"][i],
                        "force_kN": b["force"][i],
                        "stroke_mm": 1000 * b["piston_travel"][i],
                        "step_diff": err,
                    }
                    if not all(
                        math.isfinite(r[x]) and r[x] >= 0
                        for x in ("speed_mps", "force_kN", "stroke_mm")
                    ):
                        raise ValueError("Nonfinite sensitivity")
                    rows.append(r)
                    group_rows[l["group"]].append(r)
        groups = {
            g: screen_group(dict(plan["groups"][g], K=k), group_rows[g], 5471)
            for g in group_rows
        }
        cases.append(
            {
                "label": label,
                "length_mm": mm,
                "K": k,
                "groups": groups,
                "step_diff": max(
                    r["step_diff"] for r in rows if r["scenario"] == label
                ),
            }
        )
        print(
            label,
            k,
            max(g["screen_force_kN"] for g in groups.values()),
            max(g["screen_travel_mm"] for g in groups.values()),
            flush=True,
        )
    out.mkdir(exist_ok=False)
    with (out / "Extender_Trials.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    m.atomic_json(
        out / "Extender.json",
        {
            "screen": m.digest(root / "Selected/Sizing.json"),
            "data": m.digest(out / "Extender_Trials.csv"),
            "ea": ea,
            "k_device": k_device,
            "cb_mm": cb,
            "trial_mm": length,
            "cases": cases,
            "motion": {k: motion[k] for k in ("x_sha256", "y_sha256")},
        },
    )
    return check_extender(root, plan, screen)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--shared", action="store_true")
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    os.environ.update(
        KOBE_REVIEW_WORKER="1",
        MKL_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
        NUMBA_NUM_THREADS="1",
    )
    if __package__:
        os.environ["KOBE_WORKER_REPO"] = str(Path(__file__).resolve().parents[2])
    folder = sizing_folder(args.study.resolve(), args.shared)
    result = verify(folder, shared=args.shared, check_only=args.check_only)
    print("Verified", len(result["cases"]), "extender cases in", folder)
