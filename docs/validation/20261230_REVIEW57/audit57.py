"""Check prepared identities and both geometry exports without advancing a model.
[REF docs/source/docs/validation/20261230_REVIEW57/audit57.py.md]
"""

import argparse
import csv
import io
from pathlib import Path

from batch57 import BASE, ORDER, PLACE, STUDY, TABLE, read, sha


def validate(trial, job):
    root = trial / PLACE
    setup = read(root / "Setup.json")
    m = job["layout"]
    spec = setup["cases"][m]
    model, config = spec["model_sha256"], spec["config_sha256"]
    run = f"{m}_{job['event'].replace(' ', '-')}_XY_ULS_1"
    label = STUDY + "_" + run
    prepared = root / "Prepared" / label
    identity = read(prepared / "Identity.json")
    bars = root / "Bars" / m
    verified = read(bars / "Verified.json")
    assert sha(bars / "Verified.json") == identity["bars_sha256"]
    assert (
        identity["job"]["id"],
        identity["job"]["layout"],
        identity["job"]["study"],
    ) == (label, m, STUDY)
    assert identity["job"]["frame_sha256"] == setup["frame_sha256"]
    assert TABLE == identity["job"]["design_table_sha256"] == setup["table_sha256"]
    assert sha(root / "Setup.json") == identity["setup_sha256"]
    assert sha(root / "nonlinear_run.py") == identity["script_sha256"]
    assert sha(prepared / run / "Inputs.json") == identity["inputs_sha256"]
    assert all(sha(bars / n) == h for n, h in verified["sha256"].items())
    for k, v in spec.items():
        assert identity["job"][k] == identity["binding"][k] == verified[k] == v
    actual = root / "Runs" / label / "Identity.json"
    if actual.exists():
        assert read(actual) == identity, label
    config_nl = identity["config"]
    for key in (
        "base_motion_audit",
        "all_members_nonlinear",
        "member_histories",
        "full_recorders",
        "energy_balance",
        "wall_coupling_checks",
        "nonlinear_walls",
    ):
        assert config_nl[key] is True
    assert (
        config_nl["brace_model"] == "BUCKLING"
        and config_nl["final_relaxed_tolerance"] is None
    )
    assert (
        config_nl["dt_s"] == 0.0025
        and config_nl["convergence_tolerance"] == 1e-7
        and config_nl["inherent_damping_ratio"] == 0.025
    )
    assert (
        config_nl["record_start_s"],
        config_nl["duration_s"],
        config_nl["orientations"],
    ) == (job["start_s"], job["length_s"], ["XY"])
    assert identity["cuts"] == 375 and identity["actions_per_cut"] == 24
    header = (
        trial
        / "Cases"
        / m
        / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/Coupling_Beam_Demand"
        / f"ULS_TBI_{model[:12]}_{config[:12]}.json"
    )
    assert verified["header_sha256"] == sha(header)
    demand = read(header)
    assert len(demand["lintels"]) == 100 and demand["nmodes"] == 96
    ratio = demand["effective_modal_mass_ratio"]
    assert min(ratio["X"], ratio["Y"]) >= 0.9
    row = read(trial / ("Built.json" if m == "M5" else f"Built_{m}.json"))
    damper = config_nl["supplemental_fvd"]
    devices = damper["devices"]
    assert damper["host_policy"] == "REPLACE" and len(devices) == row["dampers"]
    assert len({dev["source_frame"] for dev in devices}) == len(devices)
    assert all(
        (dev["parameters"]["Cd"], dev["parameters"]["alpha"], dev["parameters"]["K"])
        == (5200, 0.4, 362478.46104403114)
        for dev in devices
    )
    ledger = read(bars / "Designed_Reinforcement_In_Model.json")
    assert (
        ledger["frame_elements"] == 3750
        and ledger["wall_shells_with_steel_plate"] == 3200
    )
    assert ledger["pier_ends_confined_beyond_the_design"] == 0
    laws = [x for x in ledger["layouts"] if x["kind"] in ("BEAM", "COLUMN")]
    ends = [x for x in ledger["layouts"] if x["kind"] == "WALL_END_ZONE"]
    assert len(ends) == 6 and all(0 < x["eps_cc"] < x["eps_cu"] for x in ends)
    assert sum(x["kind"] == "WALL_WEB" for x in ledger["layouts"]) == 2
    assert len(laws) == 181
    assert all(
        0 < x["eps_cc"] < x["eps_cu"]
        and x["fco_MPa"] == 36
        and x["fck_MPa"] == 45
        and x["core_law"][0] == "Concrete04"
        for x in laws
    )
    pack = read(bars / "Reinforcement_Design.json")
    assert (
        pack["plate_schedule_mm"] == [55] * 5 + [36] * 20
        and pack["steel_fy_MPa"] == 550
    )
    assert (
        len(pack["sections"]) == 172
        and len(pack["walls"]) == 225
        and len(pack["coupling_beams"]) == 100
    )
    assert sum(h["diagonal_bars"][1] == 32 for h in pack["coupling_beams"]) == 72
    return {
        "job": label,
        "layout": m,
        "event": job["event"],
        "axis": "XY",
        "part": 1,
        "start_s": job["start_s"],
        "duration_s": job["length_s"],
        "braces": row["steel_legs"],
        "FVD": len(devices),
        "Cd": 5200 if devices else "",
        "alpha": 0.4 if devices else "",
        "K_kN_m": 362478.46104403114 if devices else "",
        "modes": 96,
        "mass_X": ratio["X"],
        "mass_Y": ratio["Y"],
        "elastic_hinge_max": verified["max_elastic_CQC_over_design_strength"],
        "steel_Fy_MPa": 550,
        "fco_MPa": 36,
        "frame_laws": len(laws),
        "confined_wall_cards": len(ends),
        "wall_end_fcc_min_MPa": min(x["fcc_MPa"] for x in ends),
        "wall_end_fcc_max_MPa": max(x["fcc_MPa"] for x in ends),
        "min_eps_cu_minus_eps_cc": min(x["eps_cu"] - x["eps_cc"] for x in laws),
        "dt_s": config_nl["dt_s"],
        "tolerance_m": config_nl["convergence_tolerance"],
        "damping": config_nl["inherent_damping_ratio"],
        "model_sha256": model,
        "config_sha256": config,
        "bars_sha256": identity["bars_sha256"],
        "identity_sha256": sha(prepared / "Identity.json"),
        "setup_sha256": identity["setup_sha256"],
        "solver_sha256": identity["solver_sha256"],
        "recorder_sha256": identity["recorder_sha256"],
        "status": "Prepared input only",
    }


def exchange(trial):
    setup = read(trial / PLACE / "Setup.json")
    links = []
    for m in sorted(ORDER):
        spec = setup["cases"][m]
        model, config = spec["model_sha256"], spec["config_sha256"]
        for k, ext in (("OpenSeesPy", "osmodel"), ("Tcl", "ospj"), ("Revit", "ifc")):
            if k == "Revit":
                receipt = trial / "Revit" / (m + ".json")
                info = read(receipt)
                file = receipt.with_name(info["file"])
                assert (
                    file.name == f"T3_{m}.ifc"
                    and sha(file) == info["sha256"]
                    and config == info["config_sha256"]
                )
                assert file.read_bytes().startswith(b"ISO-10303-21")
                count = ""
            else:
                file = trial / "Studios" / f"Beam_{m}_{k}.{ext}"
                receipt = file.with_suffix(".materials.json")
                info = read(receipt)
                assert (
                    config == info["linked_config_sha256"]
                    and sha(file) == info["studio_project_sha256"]
                ), file
                count = len(info["element_assignments"])
                assert count > 0
            assert model == info["model_sha256"]
            links.append(
                {
                    "layout": m,
                    "destination": k,
                    "file": file.relative_to(trial).as_posix(),
                    "assignments": count,
                    "sha256": sha(file),
                    "receipt_sha256": sha(receipt),
                    "model_sha256": model,
                    "config_sha256": config,
                    "scope": "Linked geometry. Nonlinear assignment in analysis pack.",
                }
            )
    return links


def installed(trial, outputs):
    """Compare installed-member maxima with the actual published layout table."""
    import math

    from batch57 import FINAL, ns
    from check_trials import joint_result

    confirmed = []
    alternatives = []
    for summary in ns.rows(FINAL / "Layouts.csv"):
        m = summary["layout"]
        data = read(trial / PLACE / "Linear" / f"T3_{m}_AISC.json")
        assert (
            data["model_sha256"]
            == read(trial / PLACE / "Setup.json")["cases"][m]["model_sha256"]
        )
        zero = read(outputs / "Study57/Linear" / f"T3_{m}_ZERO.json")
        assert zero["model_sha256"] == data["model_sha256"] and zero["share"] == 0.0
        for family, key, member in (
            ("beams", "beams", "beam"),
            ("columns", "columns", "column"),
            ("joints", "joints", "node"),
            ("walls", "walls", "pier"),
            ("coupling", "coupling_beams", "beam"),
            ("braces", "braces", "brace"),
        ):
            group = data[key if key == "braces" else key + "_present_bars"]
            if not group:
                assert (
                    key == "braces"
                    and not summary[family]
                    and int(summary["steel_legs"]) == 0
                )
                continue
            if key == "joints":
                group = [{**x, **joint_result(x)} for x in group]
            worst = max(group, key=lambda x: x["use"])
            assert all(not x["reason"] and 0 <= x["use"] <= 1 for x in group)
            assert math.isclose(worst["use"], float(summary[family]), rel_tol=1e-8), (
                m,
                family,
            )
            confirmed.append(
                {
                    "layout": m,
                    "family": family,
                    "checked_rows": len(group),
                    "highest": worst["use"],
                    "id": worst[member],
                    "zone": worst.get("zone", ""),
                    "z_m": worst.get("z_m", ""),
                    "case": worst.get("case", ""),
                    "scope": "Installed bars. Elastic ULS combinations and 30% residual brace assumption.",
                }
            )
            if key not in ("beams", "columns", "coupling_beams") or not int(
                summary["steel_legs"]
            ):
                continue
            flagged = [x for x in zero[key] if x.get("reason")]
            alternatives.append(
                {
                    "layout": m,
                    "family": family,
                    "rows": len(zero[key]),
                    "flagged_rows": len(flagged),
                    "distinct_flagged_ids": len(
                        {x[member] for x in flagged if member in x}
                    )
                    if all(member in x for x in flagged)
                    else "",
                    "reason": " | ".join(sorted({x["reason"] for x in flagged})),
                    "scope": "Separate zero residual design search with adjacent-force sensitivity. Not installed-member NLTHA.",
                }
            )
    return confirmed, alternatives


def save(path, records):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=records[0], lineterminator="\n")
    w.writeheader()
    w.writerows(records)
    raw = buf.getvalue().encode()
    if path.exists():
        assert path.read_bytes() == raw, path
    else:
        with path.open("xb") as f:
            f.write(raw)
    print(path.name, len(records))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Require assertions")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("outputs", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument(
        "--partial",
        action="store_true",
        help="Inspect ready inputs without writing a partial list",
    )
    args = p.parse_args()
    path = args.outputs.resolve() / BASE
    jobs = read(path / PLACE / "Setup.json")["plan"]
    assert [j["layout"] for j in jobs] == ORDER
    references = exchange(path)
    checked = [
        validate(path, j)
        for j in jobs
        if not args.partial
        or (path / PLACE / "Bars" / j["layout"] / "Verified.json").is_file()
    ]
    installed_rows, zero = installed(path, args.outputs.resolve())
    if args.partial:
        print(len(references), "exports", len(checked), "ready")
    else:
        save(args.destination / "Exchange57.csv", references)
        save(args.destination / "T3_Inputs57.csv", checked)
        save(args.destination / "T3_Elastic57.csv", installed_rows)
        save(args.destination / "T3_Zero57.csv", zero)
