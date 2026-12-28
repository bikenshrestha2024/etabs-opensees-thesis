"""Read completed R90 plate trials without launching a solver or modifying runs.
[REF docs/validation/R90_PLATE_REVIEW.md]
"""

import csv
import json
import math
from hashlib import sha256
from pathlib import Path

import numpy as np

from components.validation.report_folder import reports_root


def split(history, index, duration):
    """Signed same-cut, same-state subtraction. Column zero is time, offsets exclude it.
    [REF Member_History_Index.json, PIER V_kN and V_PLATE_kN]
    """
    (g,) = [x for x in index["groups"] if x["category"] == "PIER"]
    channels = g["channels"]
    start = 1 + g["first"]
    names = g["members"]
    end = start + len(names) * len(channels)
    if (
        index["first_column"] != "time_s"
        or history.shape[1] != index["columns"]
        or start < 1
        or end > index["columns"]
        or len(set(names)) != len(names)
    ):
        raise ValueError("Invalid history index")
    time = history[:, 0]
    if not (
        len(time) > 1
        and np.isfinite(time).all()
        and np.all(np.diff(time) > 0)
        and time[0] == 0
        and abs(time[-1] - duration) < 1e-4
    ):
        raise ValueError("Incomplete record window")
    cuts = history[:, start:end].reshape(len(time), len(names), len(channels))
    total = cuts[:, :, channels.index("V_kN")].astype(float)
    plate = cuts[:, :, channels.index("V_PLATE_kN")].astype(float)
    if not np.isfinite([total, plate]).all():
        raise ValueError("Nonfinite shear")
    # The recorder includes the connecting links in V. This residual is NOT a concrete stress measurement.
    return names, total, plate, total - plate


def material_rows(wall, fy, total_kN, plate_kN, residual_kN):
    """Three distinct screens at a single pier. Peak forces can occur at different times.

    No addition of strengths and no switching an ACI row to a steel resistance.
    [REF VIVA/11_NONLINEAR_ACCEPTANCE.md, NBC 105:2025 A §5.2, AISC 341-22 H6.5b–c]
    """
    from components.nonlinear_time_history.aci_wall_shear import limit

    length = wall["length_mm"]
    t = wall["thickness_mm"]
    plate = float(wall.get("plate_mm") or 0)
    if not (
        0 <= plate < t
        and length > 0
        and all(math.isfinite(x) and x >= 0 for x in (total_kN, plate_kN, residual_kN))
        and (plate or plate_kN <= 1.0e-4)
    ):
        raise ValueError("Invalid plate or force record")
    net = length * (t - plate)
    rc = limit(
        wall["fck_MPa"], fy, wall["horizontal_ratio"] * t / (t - plate), single=True
    )
    # Only a hypothetical stiffened-plate resistance against the entire shear.
    # AISC H6 boundaries, buckling restraint, studs and load transfer are unverified.
    steel = 0.9 * 0.6 * 345 * plate * length / 1000 / 1.3
    return {
        "rc_link_NBC_MPa": residual_kN * 1000 / (0.8 * net),
        "rc_link_NBC_limit_MPa": 0.62 * math.sqrt(wall["fck_MPa"]),
        "rc_link_ACI_use": residual_kN * 1000 / net / rc.allowed,
        "ACI_total_use": total_kN * 1000 / net / rc.allowed,
        "ACI_RC_only_limit_MPa": rc.allowed,
        "plate_mean_MPa": plate_kN * 1000 / (length * plate) if plate else None,
        "plate_only_kN": steel if plate else None,
        "plate_whole_demand_use": total_kN / steel if plate else None,
        "release": "OPEN",
    }


def check(z, model, designs):
    """Keep plate stress, total demand, RC + link residual and Claude's independent metrics distinct.

    [REF docs/validation/R90_PLATE_REVIEW.md]
    """

    def get(name):
        return json.loads((z / (name + ".json")).read_bytes())

    s = get("Case_Summary")
    mapped = get("Designed_Reinforcement_In_Model")
    if s["model_sha256"] != sha256(model).hexdigest():
        raise ValueError("Model hash mismatch")
    bars = designs[mapped["design_sha256"]]
    walls = {w["pier"]: w for w in bars["walls"]}
    shell = json.loads(model)["shells"]
    plates = mapped["wall_plate_m_by_shell"]
    if not plates or len(plates) != mapped["wall_shells_with_steel_plate"]:
        raise ValueError("Incomplete plate mapping")
    volume = 0.0
    for pos, t in plates.items():
        panel = shell[int(pos)]
        if panel["category"] != "SHEAR WALL" or t <= 0 or not math.isfinite(t):
            raise ValueError("Unexpected plate assignment")
        volume += t * panel["area"]
    index = get("Member_History_Index")
    x = np.memmap(z / "Member_History.f32", mode="r", dtype="<f4").reshape(
        -1, index["columns"]
    )
    names, total, steel, rc = split(x, index, s["physical_time_s"])
    check = get("Wall_Coupling_Checks")
    envelope = {w["pier"]: w["shear_kN"] for w in check["piers"]}
    cuts = {}
    for i, key in enumerate(names):
        cuts.setdefault(key.split("@")[0], []).append(i)
    if set(cuts) != set(walls) or set(envelope) != set(walls) or len(walls) != 225:
        raise ValueError("Missing pier")
    meta = {
        k: s[k]
        for k in (
            "pair_id",
            "orientation",
            "limit_state",
            "record_start_s",
            "physical_time_s",
            "status",
        )
    }
    rows = []
    for key, indices in cuts.items():
        w = walls[key]
        length = w["length_mm"]
        t = float(w.get("plate_mm") or 0)
        area = 0.8 * length * w["thickness_mm"]

        def peak(v, indices=indices):
            return float(np.max(abs(v[:, indices])))

        if (not t and peak(steel) > 1e-4) or peak(total) > envelope[key] + 0.05:
            raise ValueError(
                f"Review recorder definition at {key}: {peak(total)} vs {envelope[key]}"
            )
        i, j = np.unravel_index(np.argmax(abs(rc[:, indices])), (len(x), len(indices)))
        k = indices[j]
        rows.append(
            dict(
                **meta,
                pier=key,
                plate_mm=t,
                **material_rows(
                    w, bars["steel_fy_MPa"], peak(total), peak(steel), peak(rc)
                ),
                cut=names[k],
                time_at_residual_s=float(x[i, 0]),
                total_at_residual_kN=total[i, k],
                plate_at_residual_kN=steel[i, k],
                residual_kN=rc[i, k],
                total_peak_MPa=peak(total) * 1000 / area,
                rc_link_peak_MPa=peak(rc) * 1000 / area,
                plate_peak_MPa=peak(steel) * 1000 / (length * t) if t else None,
            )
        )
    aci = check["summary"]["aci_wall_shear_use"]
    # Illustrative net gravity increment for steel replacing concrete inside the original section.
    # Do not adjust the archived masses, shear demands or code resistance.
    return dict(
        **meta,
        plate_shells=len(plates),
        plate_piers=sum(v["plate_mm"] > 0 for v in rows),
        volume_m3=volume,
        net_weight_scenario_kN=volume * (78.5 - 25),
        sample_s=index["step_s"],
        total_peak_MPa=max(v["total_peak_MPa"] for v in rows),
        residual_peak_MPa=max(v["rc_link_peak_MPa"] for v in rows),
        residual_pier=max(rows, key=lambda v: v["rc_link_peak_MPa"])["pier"],
        plate_peak_MPa=max(v["plate_peak_MPa"] or 0 for v in rows),
        reported_ACI_pier=aci["PIER"],
        reported_ACI_storey=aci["STOREY"],
        design_sha256=mapped["design_sha256"],
        model_sha256=s["model_sha256"],
        record_sha256=s["record_sha256"],
    ), rows


def audit(case):
    """Collect finalised windows only. Never read active .part data.

    [REF docs/validation/R90_PLATE_REVIEW.md]
    """
    model = (case / "OpenSees_Complete_Model_Data_V118.json").read_bytes()
    designs = {}
    for path in (case / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN").glob(
        "*/Reinforcement_Design.json"
    ):
        data = path.read_bytes()
        designs[sha256(data).hexdigest()] = json.loads(data)
    runs = case / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"
    summary, piers = [], []
    for path in sorted(runs.glob("*/NONLINEAR_RC/*/Case_Summary.json")):
        if json.loads(path.read_bytes())["status"] != "COMPLETED_TRUNCATED_TRIAL":
            continue
        row, details = check(path.parent, model, designs)
        summary.append(row)
        piers.extend(details)
    if not summary:
        raise ValueError("No completed diagnostic windows")
    out = reports_root(case) / case.name / "Plate_review"
    out.mkdir(parents=True, exist_ok=True)
    for name, table in (("Plate_windows", summary), ("Plate_cuts", piers)):
        with (out / (name + ".csv")).open(
            "w", encoding="utf-8-sig", newline=""
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=list(table[0]))
            writer.writeheader()
            writer.writerows(table)
    print(out)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    audit(parser.parse_args().case.resolve())
