"""Sensitivity to the trial axial extender length. The active pair remains unchanged."""

import sys
import csv
import math
from pathlib import Path
import modal as m
import numpy as np
from openpyxl import load_workbook
from m6_checks import selected, screen_group
from components.nonlinear_time_history.taylor_native_research import _trial_motion
from components.ui.opensees_studio_inputs import linked_gui_pairs


def verify(root):
    plan = m.read(root / "Plan.json")
    screen = selected(root, plan, m.digest)
    case = m.edge_case("M6")
    if screen["source"] != m.digest(m.BOOK) or screen["model"] != case.model_sha256:
        raise ValueError("Changed assembly or workbook")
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
    modes = dict(np.load(root / "Modes.npz"))
    (motion,) = [p for p in linked_gui_pairs(case) if p["pair_id"] == "Kobe"]
    pair, values, steps = _trial_motion(
        Path(motion["x_path"]), Path(motion["y_path"]), 40.94, "XY"
    )
    assert (
        steps == 4094
        and pair["additional_spectral_scale"] == 1
        and pair["opensees_path_unit_factor"] == 9.81
    )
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
                    b["duration"] == 40.94
                    and 0 <= err <= 0.005
                    and b["dt_internal"] <= 0.00125
                ):
                    raise ValueError("Review sensitivity time step")
                for i, l in enumerate(plan["links"]):
                    r = dict(
                        scenario=label,
                        length_mm=mm,
                        K=k,
                        axis=axis,
                        scale=scale,
                        group=l["group"],
                        tag=l["tag"],
                        speed_mps=b["piston_speed"][i],
                        force_kN=b["force"][i],
                        stroke_mm=1000 * b["piston_travel"][i],
                        step_diff=err,
                    )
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
            dict(
                label=label,
                length_mm=mm,
                K=k,
                groups=groups,
                step_diff=max(r["step_diff"] for r in rows if r["scenario"] == label),
            )
        )
        print(
            label,
            k,
            max(g["screen_force_kN"] for g in groups.values()),
            max(g["screen_travel_mm"] for g in groups.values()),
            flush=True,
        )
    out = root / "Sensitivity"
    out.mkdir(exist_ok=False)
    with (out / "Extender_Trials.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    m.atomic_json(
        out / "Extender.json",
        dict(
            screen=m.digest(root / "Selected/Sizing.json"),
            data=m.digest(out / "Extender_Trials.csv"),
            ea=ea,
            k_device=k_device,
            cb_mm=cb,
            trial_mm=length,
            cases=cases,
        ),
    )


if __name__ == "__main__":
    verify(Path(__file__).resolve().parent / "M6_Edge_Kobe/Sizing")
