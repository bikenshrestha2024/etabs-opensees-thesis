"""Full-duration coupled Maxwell sizing screen for the revised M6. Not the building NLTHA."""

from pathlib import Path
import sys, csv
import modal as m
from m6_checks import screen_group
from components.nonlinear_time_history.taylor_native_research import _trial_motion
import numpy as np
from components.ui.opensees_studio_inputs import linked_gui_pairs


def screen(root, revised=True):
    case = m.edge_case("M6")
    plan = m.read(root / "Plan.json")
    assert plan["model_sha256"] == case.model_sha256 and plan[
        "workbook_sha256"
    ] == m.digest(m.BOOK)
    sys.path.append(str(m.BOOK.parent))
    import run_coupled_sizing as solver

    modes = dict(np.load(root / "Modes.npz"))
    (motion,) = [p for p in linked_gui_pairs(case) if p["pair_id"] == "Kobe"]
    pair, values, steps = _trial_motion(
        Path(motion["x_path"]), Path(motion["y_path"]), 40.94, "XY"
    )
    assert steps == 4094 and pair["additional_spectral_scale"] == 1
    record = {
        key: (0.01, np.array(v) * pair["opensees_path_unit_factor"])
        for key, v in zip("AB", values)
    }
    groups = plan["groups"]
    catalog, coefficients, alpha = solver.solve_book()
    assert 5471 in coefficients and alpha == 0.4 and catalog[20880][5] is None
    assert all(
        p["force_limit_kN"] == catalog[20870][2]
        and p["stroke_limit_mm"] == catalog[20870][3]
        and p["pin_length_mm"] > catalog[20870][5]
        for p in groups.values()
    )
    if revised:
        groups["C"].update(Cd=5471, Cd_lower=0.85 * 5471, Cd_upper=1.15 * 5471)
    root = root / ("Selected" if revised else "Baseline")
    root.mkdir(exist_ok=False)
    rows = []
    history = []
    for direction in ("XY", "YX"):
        for scale in (0.85, 1.0, 1.15):
            params = [groups[r["group"]] for r in plan["links"]]
            for p in params:
                assert (
                    p["model"] == 20870
                    and p["alpha"] == solver.ALPHA == 0.4
                    and p["total_units"] in (8, 12)
                )
            k = [p["K"] for p in params]
            c = [scale * p["Cd"] for p in params]
            a = solver.history(modes, record, direction, k, c, True, step=0.0025)
            b = solver.history(modes, record, direction, k, c, True, step=0.00125)
            assert b["duration"] == 40.94 and b["dt_internal"] <= 0.00125
            delta = np.max(abs(a["force"] - b["force"]) / np.maximum(b["force"], 1))
            history.append(
                dict(
                    direction=direction,
                    scale=scale,
                    roof_m=b["peak_roof"].tolist(),
                    drift=b["peak_drift"].tolist(),
                    max_step_force_diff_ratio=delta,
                )
            )
            print(direction, scale, delta, max(b["force"]), flush=True)
            for i, (l, p) in enumerate(zip(plan["links"], params)):
                rows.append(
                    dict(
                        direction=direction,
                        coefficient_scale=scale,
                        tag=l["tag"],
                        level=l["level"],
                        bay=l["bay"],
                        axis=l["axis"],
                        group=l["group"],
                        Cd=c[i],
                        stiffness=k[i],
                        alpha=solver.ALPHA,
                        force_kN=b["force"][i],
                        speed_mps=b["piston_speed"][i],
                        stroke_mm=1000 * b["piston_travel"][i],
                        energy_kNm=b["energy"][i],
                        dt_s=b["dt_internal"],
                        max_step_force_diff_ratio=delta,
                    )
                )
    with (root / "Link_Screen.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    report = {}
    for g, p in groups.items():
        sample = [r for r in rows if r["group"] == g]
        report[g] = screen_group(p, sample, p["Cd"])
    m.atomic_json(
        root / "Sizing.json",
        dict(
            groups=report,
            histories=history,
            plan=m.digest(root.parent / "Plan.json"),
            basis=m.digest(root.parent / "Modes.npz"),
            model=case.model_sha256,
            source=m.digest(m.BOOK),
            mode_count=len(modes["periods"]),
            modal_mass_pct=modes["pct"].tolist(),
            method=m.digest(Path(solver.__file__)),
            links=m.digest(root / "Link_Screen.csv"),
            max_step_force_diff_ratio=max(r["max_step_force_diff_ratio"] for r in rows),
        ),
    )
    print(report)


if __name__ == "__main__":
    for revised in (True, False):
        screen(Path("M6_Edge_Kobe/Sizing"), revised)
