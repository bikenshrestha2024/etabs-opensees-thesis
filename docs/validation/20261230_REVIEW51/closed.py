"""Manual export of finished common T1 Kocaeli YX diagnostic intervals.

python -B -X utf8 docs/validation/20261230_REVIEW51/closed.py ../outputs ../outputs/Study51/Closed
All three layouts are required unless --layout M2, --layout M4 or --layout M6 is given.
The destination must be new. No controls, partial results, solver or publication.
[REF docs/source/docs/validation/20261230_REVIEW51/closed.py.md]
"""

import argparse
import gc
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

if not __debug__:
    raise RuntimeError("Enable assertions")

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "20261230_FVD_T1")]
import members as m
from members import r
from schedule import PINS

LINEAR = {
    "M2": "84f3dd36b6225a3386d0be80b39a1209fbf46b686a07a95ace10a6ddf445a94f",
    "M4": "6a44d06bef4e2b2ae9ed3cbdf3f7a71ea35a3de5ecfeb69c98b11acce343fb6a",
    "M6": "8e92f19493acd899b9541022bf210a5da070d81246cae0f0315f43a64068adec",
}
BRACES = {"M2": 0, "M4": 36, "M6": 72}
START = 2.125
DURATION = 5.5


def paths(root, layout):
    run = layout + "_Kocaeli_YX_ULS_1"
    target = root / "Runs" / ("OutriggerBeamsT1_" + run)
    folder = target / run
    return target, folder, folder / "NONLINEAR_RC/YX"


def ready(root, layouts):
    """Look only for the final marker before opening any run files."""
    import psutil

    if not layouts or len(set(layouts)) != len(layouts) or not set(layouts) <= PINS.keys():
        raise ValueError("Select each damped layout at most once")
    missing = [layout for layout in layouts if not (root / layout / "Recorded.json").is_file()]
    if missing:
        raise RuntimeError("Waiting for final Recorded.json in " + ", ".join(missing))
    for layout in layouts:
        launch = r.read(root / layout / "Launch.json")
        try:
            if psutil.Process(launch["pid"]).create_time() == launch["birth"]:
                raise RuntimeError(layout + " worker has not exited")
        except psutil.NoSuchProcess:
            pass


def bind(root, layout):
    target, folder, data = paths(root, layout)
    common = root.parent / "Nonlinear_M0_M6"
    pin = PINS[layout]
    launch = r.read(root / layout / "Launch.json")
    assert (launch["layout"], launch["job"], launch["identity"], launch["member_step_s"]) == (
        layout,
        target.name,
        pin,
        0,
    )
    r.sha(HERE / "critical.py", launch["script"])
    assert len(launch["samples"]) == 3
    for sample in launch["samples"]:
        assert all(
            math.isfinite(sample[k]) and sample[k] >= v for k, v in {"ram": 5, "commit": 7, "disk": 25}.items()
        )
    assert not any((p / f).exists() for p in (target, folder, data) for f in ("Failed.json", "Error.json"))
    recorded = r.read(root / layout / "Recorded.json")
    end = r.read(target / "Finished.json", recorded["finished_sha256"])
    assert end["run"] == folder.name and end["identity_sha256"] == pin
    identity = r.read(target / "Identity.json", pin)
    assert identity == r.read(common / "Prepared" / target.name / "Identity.json", pin)
    engine = common.parent / "Engine/components/nonlinear_time_history"
    for source, key in (
        (common / "Setup.json", "setup_sha256"),
        (common / "nonlinear_run.py", "script_sha256"),
        (common / "wall_cuts/step_cuts.py", "recorder_sha256"),
        (engine / "damped_outrigger.py", "engine_sha256"),
        (engine / "building_exploratory.py", "solver_sha256"),
    ):
        r.sha(source, identity[key])
    job = identity["job"]
    assert job["id"] == target.name and job["study"] == "OutriggerBeamsT1" and job["layout"] == layout
    card = r.read(folder / "Inputs.json", identity["inputs_sha256"])
    assert identity["binding"]["inputs_sha256"] == identity["inputs_sha256"]
    plan = job["plan"]
    assert card["plan"] == plan and card["layout"] == layout
    assert (plan["event"], plan["orientation"], plan["peak_part"], plan["limit_state"]) == (
        "Kocaeli",
        "YX",
        1,
        "ULS",
    )
    assert (plan["start_s"], plan["duration_s"], plan["dt_s"], plan["modes"], plan["tolerance"]) == (
        START,
        DURATION,
        0.0025,
        96,
        1e-7,
    )
    assert (plan["cd"], plan["alpha"], plan["cd_factor"], plan["host_policy"]) == (5200, 0.4, 1, "REPLACE")
    config = r.read(folder / "Nonlinear_RC_Config.json")
    assert config.keys() - identity["config"].keys() == r.PATHS
    assert all(config[key] == value for key, value in identity["config"].items())
    assert config["supplemental_fvd"]["devices"] == card["devices"]
    # The engine takes original components A,B then applies YX. The installed card records B,A.
    for component, key, path, rec in zip("BA", "xy", "yx", card["records"], strict=True):
        assert rec["component"] == component and rec["source_sha256"] == job[f"source_{key}_sha256"]
        r.sha(Path(config[path + "_path"]), rec["source_sha256"])
    for kind, key in (("Data", "model_sha256"), ("Config", "config_sha256")):
        assert job[key] == card[key] == identity["binding"][key]
        r.sha(data.parent / "isolated_model" / f"OpenSees_Complete_Model_{kind}_V118.json", job[key])
    bars = common / "Bars" / layout
    v = r.read(bars / "Verified.json", identity["bars_sha256"])
    for name, key in (
        ("Reinforcement_Design.json", "expected_reinforcement_sha256"),
        ("Wall_Boundary_Zones.json", "expected_boundary_sha256"),
        ("Coupling_Beam_Strength.json", "coupling_beam_demand_sha256"),
    ):
        assert r.read(folder / name, config[key]) == r.read(bars / name, v["sha256"][name])
    header = bars / "HeaderMap.csv"
    r.sha(header, v["sha256"][header.name])
    design = r.read(folder / "Reinforcement_Design.json")
    assert design["layout"] == layout and design["steel_fy_MPa"] == 550
    assert design["model_sha256"] == v["model_sha256"] == job["model_sha256"]
    assert design["plate_schedule_mm"] == job["plate_schedule_mm"] == [55] * 5 + [36] * 20
    assert len(design["walls"]) == 225 and all(
        w["net_mm"] + w["plate_mm"] == 600 and w["plate_mm"] == (55 if w["z_m"] < 20 else 36)
        for w in design["walls"]
    )
    name = "Designed_Reinforcement_In_Model.json"
    actual = r.read(data / name)
    assert all(actual[k] == value for k, value in r.read(bars / name, v["sha256"][name]).items())
    assert actual["design_sha256"] == config["expected_reinforcement_sha256"]
    assert actual["frame_elements"] == 3750 and actual["wall_shells_with_steel_plate"] == 3200
    strength = r.read(folder / "Coupling_Beam_Strength.json")
    assert strength["support_case"] == "PHYSICAL_32" and strength["nmodes"] == 96
    done = r.read(folder / "Completed.json", end["completed_sha256"])
    case = r.read(data / "Case_Summary.json")
    assert done["status"] == "NONLINEAR_RC_PROCESS_FINISHED" and case in done["summary"]["cases"]
    gate = end["gate"]
    assert case["completion_gate"] == gate and gate["status"] == "TRUNCATED_DIAGNOSTIC"
    assert gate["accepted_states"] == recorded["states"] and not gate["full_record_completed"]
    assert case["record_start_s"] == START and case["energy_balance_status"] == "PASS"
    assert (
        not case["diagnostics"].get("relaxed_tolerance_steps")
        and r.read(data / "Energy_Balance.json")["status"] == "PASS"
    )
    r.sha(data / "Member_History.f32", end["member_sha256"])
    r.sha(data / "Member_History_Index.json", recorded["index_sha256"])
    return common, identity, end, recorded, design, actual, header


def every_state(a):
    """Study 42's members() explicitly requires positive sampling spacing. Here the spacing must be zero."""
    import numpy as np

    idx = a.a
    assert idx["step_s"] == 0 and idx["data"] == "Member_History.f32" and idx["first_column"] == "time_s"
    raw = a.h / idx["data"]
    assert raw.stat().st_size == 4 * a.n * idx["columns"]
    x = np.memmap(raw, mode="r", dtype="<f4", shape=(a.n, idx["columns"]))
    assert np.array_equal(x[:, 0], a.time.astype("<f4")) and np.all(np.diff(x[:, 0]) > 0)
    for j in range(0, a.n, 16):
        assert np.isfinite(x[j : j + 16]).all()
    a.sel = np.arange(a.n)
    a.joint = {}
    for kind, channels in {
        "BRACE": ["N"],
        "COUPLING BEAM": ["V_kN", "slip_m"],
        "COLUMN": ["N"],
        "PIER": ["V_kN", "V_PLATE_kN"],
    }.items():
        if kind == "BRACE" and not a.nb:
            continue
        g = a.group[kind]
        width = len(g["channels"])
        offset = 1 + g["first"]
        stop = offset + width * len(g["members"])
        for channel in channels:
            a.joint[kind, channel] = x[:, offset + g["channels"].index(channel) : stop : width].copy()
    assert sum("PLATE" in c for c in a.group["PIER"]["channels"]) == 6
    a.log(
        raw.name,
        "Every channel and every accepted state including initial",
        n=a.n,
        width=idx["columns"],
        size=raw.stat().st_size,
    )


def audit(data, layout, states):
    a = r.audit.Audit(data)
    a.gate()
    a.catalog()
    assert a.n == states and a.nb == BRACES[layout] and a.nf == (40 if layout == "M6" else 20)
    every_state(a)
    for check in (a.native, a.piers, a.history, a.devices):
        check()
    gaps = [x for x in a.cover if x["status"] in ("UNAVAILABLE", "PARTIAL", "SIGN OPEN", "ERROR")]
    assert len(gaps) == 1 and gaps[0]["status"] == "SIGN OPEN" and gaps[0]["rows"] == a.n * a.nf
    return a


def devices(data, layout, a):
    from components.sections import damper_sizing as sizing

    legs = m.trial_devices._inventory(data, layout)
    values, n, t, error = m.trial_devices._measure(data, legs, DURATION, True)
    assert n == a.n and abs(t - DURATION) < 1e-8
    reports = {x["tag"]: x for x in a.device_rows}
    assert reports.keys() == legs.keys()
    for tag, d in sorted(legs.items()):
        v = values[tag]
        ref = reports[tag]
        assert math.isclose(v["force_kN"], max(abs(ref["min_force_kN"]), abs(ref["max_force_kN"])))
        assert math.isclose(v["travel_mm"], ref["terminal_travel_mm"]) and math.isclose(
            v["speed_m_s"], ref["max_speed_m_s"]
        )
        (row,) = sizing.demand_rows(layout, [d], {tag: (v["force_kN"], v["travel_mm"] / 1000)}, "Kocaeli YX")
        yield {
            "layout": layout,
            "tag": tag,
            "storey": d["storey"],
            "axis": d["axis"],
            "bay": d["bay"],
            "source_frame": d["source_frame"],
            "states": n,
            **v,
            "force_record_s": START + v["force_time_s"],
            "travel_record_s": START + v["travel_time_s"],
            "speed_record_s": START + v["speed_time_s"],
            **{
                k: row[k]
                for k in (
                    "design_force_kN",
                    "rated_force_kN",
                    "force_use",
                    "design_stroke_mm",
                    "rated_stroke_mm",
                    "stroke_use",
                )
            },
            "work_difference_kJ": error,
            "scope": "Terminal displacement and velocity. Signed work convention open.",
        }


def checks(run, design, actual, header, linear, a, legs):
    from components.nonlinear_time_history import bar_pack

    groups = defaultdict(list)
    for row in r.rd.member_rows(run, bar_pack.design_rows(design, linear)):
        groups[row["check"]].append(row)
    m._extra(groups, run, run["data"], design, actual, header)
    # _extra stores its uncapped torque peak on the original Loma Prieta clock.
    for row in groups["beam_uncapped"]:
        row["record"] += START - 4.355
    for key, n in {
        "beam_uncapped": 3300,
        "beam_shear": 3300,
        "beam_shear_torsion": 3300,
        "column_shear": 450,
        "wall_core": 3200,
        "coupling_turn": 100,
        "coupling_shear": 100,
        "plate_use": 225,
        "damper_force": 2,
        "damper_stroke": 2,
    }.items():
        assert len(groups[key]) == n, key
    for key in ("brace_shortening", "brace_extension", "brace_fracture", "brace_tension", "brace_compression"):
        assert len(groups.get(key, ())) == a.nb, key
    for key in ("force", "stroke"):
        for item in groups["damper_" + key]:
            # The old axis envelopes combine levels on M6. Rebuild them by level and axis.
            assert math.isclose(item["use"], max(d[key + "_use"] for d in legs if d["axis"] == item["member"]))
        groups["damper_" + key] = [
            {
                "storey": v["storey"],
                "member": str(v["tag"]) + " " + v["axis"],
                "demand": v["design_force_kN" if key == "force" else "design_stroke_mm"],
                "limit": v["rated_force_kN" if key == "force" else "rated_stroke_mm"],
                "use": v[key + "_use"],
                "record": v["force_record_s" if key == "force" else "travel_record_s"],
            }
            for v in legs
        ]
    return groups


def one(root, layout):
    target, folder, data = paths(root, layout)
    common, identity, end, recorded, design, actual, header = bind(root, layout)
    a = audit(data, layout, recorded["states"])
    legs = list(devices(data, layout, a))
    linear = r.read(common / "Linear" / f"T1_{layout}_AISC.json", LINEAR[layout])
    assert linear["model_sha256"] == design["model_sha256"] and linear["name"] == "T1_" + layout
    from components.nonlinear_time_history import member_histories

    # Never attempt an archive restore if a local history disappears during the audit.
    with r.patch.object(
        member_histories, "_restore_member_file", side_effect=FileNotFoundError("Local history missing")
    ):
        run = r.result_book.load_run(folder)
    groups = checks(run, design, actual, header, linear, a, legs)
    signed = {}
    evidence, positions, _, _ = r.signed_check(
        target, folder, data, identity, end, a.time, run["members"], design, signed
    )
    assert len(positions) == a.n and max(abs(v) for v in evidence["max_abs_balance"].values()) < 1e-6
    summary = list(m._summary(groups, signed, states=a.n, samples=a.n, m2_coverage=False))
    for p in summary:
        if p["family"] == "FVD":
            p["coverage"] = f"{a.nf} devices, all states. Margins applied once to terminal demand."
    if a.nb:
        for kind in ("compression", "tension"):
            items = []
            for x in groups["brace_" + kind]:
                b = a.brace_by[x["member"]]
                assert b["chs_basis"] == "CHS_IS800_PIN_V1" and b["E_MPa"] == 200000
                limit = b["design_" + kind + "_kN"]
                items.append(dict(x, limit=limit, use=x["demand"] / limit))
            summary.append(
                m._peak(
                    "brace_design_" + kind,
                    "Brace",
                    "Design " + kind + " reference",
                    "kN",
                    True,
                    items,
                    "Pinned CHS reference at maximum recorded force.",
                )
            )
    ends, flags, _ = m._pmm(run, data, design, a.time, start=START, samples=a.n, alternatives=False)
    top = ends[0]
    summary.append(
        {
            "family": "Column",
            "key": "column_pmm",
            "check": "Axial and biaxial bending",
            "role": "Comparison",
            "status": "REVIEW" if flags else "WITHIN",
            "ratio": top["ratio"],
            "demand": top["ratio"],
            "capacity": 1.0,
            "unit": "ratio",
            "storey": top["storey"],
            "object": top["column"] + " " + top["end"],
            "record_s": top["record_s"],
            "rows": 900 * a.n,
            "above": len(flags),
            "coverage": "Both ends at all accepted states. Installed Fe550.",
        }
    )
    for family, key, note in [
        ("Joint", "joint", "Dynamic joint response unavailable."),
        ("FVD", "device_sign", "Energy ledger reconciled. Terminal work sign open."),
        ("Brace", "absent", "M2 replaces all brace hosts."),
    ]:
        if family == "Brace" and a.nb:
            continue
        row = dict.fromkeys(summary[0], "")
        row.update(
            family=family,
            key=key,
            check=note,
            role="Coverage",
            status="NA" if family == "Brace" else "GAP",
            coverage=note,
        )
        summary.append(row)
    assert len(summary) == len({p["key"] for p in summary})
    assert {"Beam", "Column", "Steel plate", "Shear wall", "Coupling beam", "Brace", "FVD"} <= {
        p["family"] for p in summary
    }
    counts = Counter(p["status"] for p in summary)
    record = {
        "layout": layout,
        "job": target.name,
        "event": "Kocaeli",
        "axis": "YX",
        "part": 1,
        "start_s": START,
        "duration_s": DURATION,
        "accepted_states": a.n,
        "member_rows": len(positions),
        "devices": a.nf,
        "braces": a.nb,
        "force_kN": max(v["force_kN"] for v in legs),
        "travel_mm": max(v["travel_mm"] for v in legs),
        "force_use": max(v["force_use"] for v in legs),
        "stroke_use": max(v["stroke_use"] for v in legs),
        "force_tag": max(legs, key=lambda v: v["force_kN"])["tag"],
        "travel_tag": max(legs, key=lambda v: v["travel_mm"])["tag"],
        "speed_m_s": max(v["speed_m_s"] for v in legs),
        "speed_tag": max(legs, key=lambda v: v["speed_m_s"])["tag"],
        "plate_reference": max(p["ratio"] for p in signed["plate_NMV"]),
        "column_reference": top["ratio"],
        "screen_over": counts["OVER"],
        "comparisons_above": counts["REVIEW"],
        "gaps": counts["GAP"],
        "identity_sha256": PINS[layout],
        "launch_sha256": r.sha(root / layout / "Launch.json"),
        "inputs_sha256": identity["inputs_sha256"],
        "bars_sha256": identity["bars_sha256"],
        "completed_sha256": end["completed_sha256"],
        "member_index_sha256": recorded["index_sha256"],
        "device_history_sha256": r.sha(data / "Device_Accepted_Step_History.csv"),
        "model_sha256": design["model_sha256"],
        "linear_sha256": LINEAR[layout],
        "member_sha256": end["member_sha256"],
        "signed_sha256": evidence["sha256"],
        "finished_sha256": recorded["finished_sha256"],
        "recorded_sha256": r.sha(root / layout / "Recorded.json"),
        "scope": "Short ULS window. Numerical comparisons only.",
    }
    cut_rows = [{"criterion": key, **v} for key, items in signed.items() for v in items]
    return {
        "CriticalRuns": [record],
        "CriticalDevices": legs,
        "CriticalChecks": summary,
        "CriticalColumnEnds": ends,
        "CriticalCuts": cut_rows,
        "CriticalCoverage": a.cover,
    }


def export(out, dest, layouts):
    root = out / "OutriggerBeams/T1/Critical"
    if dest.exists() or dest.is_relative_to(out / "OutriggerBeams"):
        raise ValueError("Use a new destination outside OutriggerBeams")
    ready(root, layouts)
    r.prepare(out)
    outputs = defaultdict(list)
    for layout in layouts:
        r.audit.usage()
        for name, items in one(root, layout).items():
            outputs[name].extend({"layout": layout, **row} for row in items)
        gc.collect()
    ready(root, layouts)
    for name, items in outputs.items():
        assert items and all(item.keys() == items[0].keys() for item in items), name
    dest.mkdir()
    for name, items in outputs.items():
        m._write(dest / (name + ".csv"), items)
        print(name, len(items))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--layout", action="append", choices=sorted(PINS))
    args = parser.parse_args()
    export(args.outputs.resolve(), args.destination.resolve(), args.layout or list(PINS))
