"""Read only completed P36 M3 and M4 Chi-Chi YX windows. Execute from repository root."""

import csv
import hashlib
import json
import math
import os
from pathlib import Path
import psutil

if not __debug__:
    raise RuntimeError("Assertions required")
if os.name == "nt":
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
out = Path("../outputs")
d = out / "Study36/ChiChi"
p = out / "Depth650_4000"


def read(f):
    return json.loads(f.read_bytes())


def rows(f):
    with f.open(encoding="utf-8-sig", newline="") as s:
        return list(csv.DictReader(s))


def sha(f):
    with f.open("rb") as s:
        return hashlib.file_digest(s, "sha256").hexdigest()


def save(name, data):
    with (d / name).open("x", encoding="utf8", newline="") as s:
        w = csv.DictWriter(s, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)


summary = []
peak = []
files = []
for m in ["M3", "M4"]:
    (run,) = (p / "Cases" / m / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER").glob(
        "*Chi-Chi_YX_ULS_*"
    )
    h = run / "NONLINEAR_RC/YX"
    s = read(h / "Case_Summary.json")
    gate = read(h / "Accepted_History_Completion_Gate.json")
    assert (
        s["status"] == "COMPLETED_TRUNCATED_TRIAL"
        and s["pair_id"] == "Chi-Chi"
        and s["orientation"] == "YX"
        and s["limit_state"] == "ULS"
    )
    assert s["record_start_s"] == 34.875 and s["physical_time_s"] == 4.0
    assert (
        s["diagnostics"]["accepted_test_tolerance"] == 1e-7
        and s["diagnostics"]["final_relaxed_tolerance"] is None
    )
    assert (
        gate["status"] == "TRUNCATED_DIAGNOSTIC"
        and gate["time_monotonic"]
        and gate["accepted_channels_finite"]
    )
    time = [0.0]
    for r in rows(h / "Step_Performance.csv"):
        time.append(time[-1] + float(r["dt_s"]))
        assert (
            abs(time[-1] - float(r["time_s"])) < 5.01e-6
        )  # native clock printed to 5 decimals
    assert (
        len(time) == gate["accepted_states"] == 1 + s["diagnostics"]["accepted_steps"]
    )
    assert math.isclose(time[-1], 4) and all(
        0 < b - a <= 0.00250001 for a, b in zip(time, time[1:])
    )
    w = read(h / "Wall_Coupling_Checks.json")
    assert s["model_sha256"] == w["model_sha256"]
    assert {
        r["model_sha256"]
        for r in rows(out / "Study35/P36/Windows.csv")
        if r["layout"] == m
    } == {s["model_sha256"]}
    cuts = read(h / "Wall_Pier_Section_Forces.json")["cuts"]
    assert len({(z["pier"], z["z_m"]) for z in cuts}) == len(cuts) == 375
    for z in cuts:
        b = z["at_peak_shear_kN"]
        assert abs(sum(b[k] for k in ("plate", "rc", "link")) - b["total"]) < 1e-5
        assert abs(abs(b["total"]) - max(map(abs, z["shear_kN"]))) < 1e-5
        assert any(abs(t - z["peak_shear_time_s"]) < 1e-7 for t in time)
        peak.append(
            dict(
                layout=m,
                pier=z["pier"],
                cut_m=z["z_m"],
                record_s=s["record_start_s"] + z["peak_shear_time_s"],
                **{k + "_kN": b[k] for k in ("total", "plate", "rc", "link")},
            )
        )
    top = max(w["piers"], key=lambda t: abs(t["signed_total_kN"]) / t["length_mm"])
    assert math.isclose(
        1.3
        * abs(top["signed_total_kN"])
        * 1000
        / (0.9 * 0.6 * 345 * 36 * top["length_mm"]),
        w["summary"]["aci_wall_shear_use"]["PIER"],
        rel_tol=1.0e-6,
    )
    dev = (
        rows(h / "Device_Demand_Summary.csv")
        if (h / "Device_Demand_Summary.csv").is_file()
        else []
    )
    assert len(dev) == len({a["element_tag"] for a in dev}) == (
        20 if m == "M4" else 0
    ) and all(int(r["samples"]) == len(time) for r in dev)
    summary.append(
        dict(
            layout=m,
            motion="Chi-Chi",
            direction="YX",
            state="ULS",
            start_s=34.875,
            end_s=38.875,
            steps=len(time) - 1,
            edge_X=100 * s["max_floor_edge_drift_X"],
            edge_Y=100 * s["max_floor_edge_drift_Y"],
            roof_X=1000 * s["peak_roof_UX_m"],
            roof_Y=1000 * s["peak_roof_UY_m"],
            Vx=s["peak_base_shear_X_kN"],
            Vy=s["peak_base_shear_Y_kN"],
            devices=len(dev),
            force=max([float(i["peak_force_kN"]) for i in dev], default=""),
            stroke=max(
                [1000 * float(i["peak_displacement_m"]) for i in dev], default=""
            ),
            work_kJ=sum(float(i["signed_force_displacement_work_kNm"]) for i in dev)
            if dev
            else "",
            screen=w["summary"]["aci_wall_shear_use"]["PIER"],
            pier=top["pier"],
            time_s=34.875 + top["peak_s"],
            RC_stress_reference=max(
                r["rc_peak_stress_MPa"] / r["rc_reference_MPa"] for r in w["piers"]
            ),
            run=run.name,
            model_sha256=s["model_sha256"],
        )
    )
    for name in [
        "Case_Summary.json",
        "Accepted_History_Completion_Gate.json",
        "Wall_Coupling_Checks.json",
        "Step_Performance.csv",
        "Wall_Pier_Section_Forces.json",
    ] + (["Device_Demand_Summary.csv"] if dev else []):
        files.append(dict(layout=m, run=run.name, file=name, sha256=sha(h / name)))
    print(m, list(summary[-1].values())[:-2])
d.mkdir(exist_ok=False)
save("Latest.csv", summary)
save("LatestCuts.csv", peak)
save("LatestSources.csv", files)
