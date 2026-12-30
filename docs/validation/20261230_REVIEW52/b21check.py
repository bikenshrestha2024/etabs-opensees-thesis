"""Audit the one closed M5 B21 window, with the same checks as the six reviewed trials.

[REF docs/source/docs/validation/20261230_REVIEW52/b21check.py.md]
"""
import argparse
import math
import os
from pathlib import Path
import shutil
import sys
from unittest.mock import patch

if not __debug__:
    raise RuntimeError("The offline review needs active assertions.")
for variable in ("MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "20261230_T1_INTERACTION"))
import closed
from closed import m, r

STUDY = "OutriggerBeamsB21"
JOB = STUDY + "_M5_Gorkha_XY_ULS_1"
LOCATION = "OutriggerBeams/B21/Nonlinear"
PIN = "491554e12702f4e7b0484351ef4a05695126ebd33450f743a5be02dc70b10ad0"
END = "9670b0851d72da87b527358b6d0c2e43bbd919fd1878d81d09139eee27f031ce"
MODEL = "5d52dca209503f73f5ff8f20e510065f00cc3ffe87cb03da9346dbb63222b8b9"
CONFIG = "bf711390a3fab04f43e93810acf04ef829ed36c5ca5b1068377a474e4a0cadbf"
TABLE = "ed82f5b1d3daaa2df5a14a8b35141e2ae0b21262de6c74ae5bb18cca0b4b605f"
FRAME = "4b1b49dcb266c4155d420e26791e736ace0d9fc3bc2424d3eb349a04b06845e1"
REPORT = {
    "Run_Report.json": "f8c49387ad0a5653d29ba32a58c074b13e655cf59f5101d3454c3f6c55fa986c",
    "Member_Checks.csv": "d4752c4259a9c874e1365372e35d6df5590d89ff72c896668426e8184aca9404",
    "Run_Report.xlsx": "cc8dae5e133539dea90ab4f5be289af3c4a69310aa924ba15068966e469150c3",
    "Run_Report.docx": "56b43d9aa871a6fe61e9ab9b256625a0d7c44ea0ba04adb09e6f67247ddbcf2e",
}


def _bind(root, target, data):
    base = root.parent
    assert r.read(base / "Progress.json")["status"] == "Interval complete"
    for name, digest in REPORT.items():
        r.sha(base / "Report" / name, digest)
    report = r.read(base / "Report/Run_Report.json")
    assert report["layout"] == "M5" and report["status"] == "COMPLETED_TRUNCATED_TRIAL"
    assert "41.785 to 49.285" in report["run"] and report["missing"] == ["Section strengths"]
    # The workbook Checks table and the standalone member CSV are separate inventories.
    assert report["tables"]["Checks"] == 16
    assert len(r.rows(base / "Report/Member_Checks.csv")) == 30
    end = r.read(target / "Finished.json", END)
    identity, card = r.input_card(target, STUDY, PIN)
    assert identity == r.read(root / "Prepared" / JOB / "Identity.json", PIN)
    assert end["identity_sha256"] == PIN and end["cuts"]["states"] == end["gate"]["accepted_states"] == 3128
    assert card["devices"] == [] and identity["job"]["frame_sha256"] == FRAME
    assert identity["job"]["design_table_sha256"] == TABLE
    engine = base / "Engine/components/nonlinear_time_history"
    for path, key in ((root / "nonlinear_run.py", "script_sha256"), (root / "Setup.json", "setup_sha256"),
                      (root / "wall_cuts/step_cuts.py", "recorder_sha256"),
                      (engine / "building_exploratory.py", "solver_sha256"),
                      (engine / "damped_outrigger.py", "engine_sha256")):
        r.sha(path, identity[key])
    tables = root / "Adapter/Tables"
    for file, digest in r.read(tables / "Digest.json", TABLE).items():
        r.sha(tables / file, digest)
    built = r.read(base / "Built.json", "24b5a4c93432a934057b5dfc3961b18ce4d74c14fe3609886d22405ecf95b790")
    assert built["brace_mm"] == [406.4, 21] and built["steel_legs"] == 112 and built["dampers"] == 0
    assert (built["beams"], built["width_mm"], built["depth_mm"]) == (56, 950, 1150)
    setup = r.read(root / "Setup.json")
    assert (setup["changed_zones"], setup["changed_beams"]) == (74, 26)
    bars = root / "Bars"
    verify = r.read(bars / "Verified.json", identity["bars_sha256"])
    assert verify["verified_commands"] and verify["mechanical_frame_sha256"] == FRAME
    for key, val in (("model_sha256", MODEL), ("config_sha256", CONFIG)):
        assert verify[key] == built[key] == identity["job"][key] == val
    for name, digest in verify["sha256"].items():
        r.sha(bars / name, digest)
        if name == "Designed_Reinforcement_In_Model.json":
            installed = r.read(data / name)
            assert all(installed[k] == v for k, v in r.read(bars / name).items())
        elif name.endswith(".json"):
            assert r.read(bars / name) == r.read(data.parents[1] / name)
    h = r.read(bars / "Coupling_Beam_Strength.json")
    assert h["support_case"] == "PHYSICAL_32" and h["nmodes"] == 96
    assert h["geometry"] == dict(depth_m=1.5, fck_mpa=45., ln_m=2., tw_m=.6)
    supports = r.read(data / "NLTHA_Active_Foundation_Supports.json")
    assert supports["selected_case"] == "PHYSICAL_32" and len(set(supports["active_tags"])) == 32
    legs = r.read(data / "Buckling_Braces.json")["braces"]
    assert len(legs) == len({leg["tag"] for leg in legs}) == 112
    assert all(leg["round"] and math.isclose(leg["wall_m"], .021)
               and math.isclose(leg["width_m"], .4064) for leg in legs)
    assert (data / "Member_History.f32").is_file() and not r.read(data / "Nonlinear_Member_Inventory.json")["problems"]
    return built, verify["sha256"]["HeaderMap.csv"]


def _physical(groups):
    for key, rows in groups.items():
        maxima = {}
        for row in rows:
            obj = str(row["object"]).split(" / ")[0]
            pair = (int(row["storey"]), obj)
            if pair not in maxima or row["ratio"] > maxima[pair]["ratio"]:
                maxima[pair] = row
        for (level, obj), row in sorted(maxima.items()):
            role = row["role"]
            status = ("OVER" if role == "Screen" else "REVIEW") if row["ratio"] > 1 else "WITHIN"
            yield dict(key=key, family=row["member"], storey=level, member=obj, location=row["object"],
                       role=role, ratio=row["ratio"], status=status, record_s=row["time_s"],
                       demand=row.get("demand"), capacity=row.get("capacity"), unit=row["unit"])


def _audit(output, dest):
    if dest.exists() or dest.is_relative_to(output / "OutriggerBeams"):
        raise ValueError("Choose a new evidence folder outside the trial tree.")
    if shutil.disk_usage(output).free < 18 * 2**30:
        raise RuntimeError("Disk gate")
    root = output / LOCATION
    target = root / "Runs" / JOB
    data = target / r.RUN / "NONLINEAR_RC/XY"
    built, header_hash = _bind(root, target, data)
    r.prepare(output)
    audit = r.audit.Audit(data)
    cuts, floors, extra = [], [], {}
    single, floor_rows, signed_check = r.cuts.member, r.cuts.floor_rows, r.signed_check
    pmm, screens = m._pmm, r.screens

    def inventory(path):
        assert path == data
        for key in ("gate", "catalog", "members", "native", "piers", "history", "devices"):
            getattr(audit, key)()
        assert not any(v["status"] in {"UNAVAILABLE", "PARTIAL", "SIGN OPEN", "ERROR"} for v in audit.cover)
        return audit.time

    def member(*args):
        result = single(*args)
        cuts.append(result[0])
        return result

    def storeys(*args):
        floors.extend(floor_rows(*args))
        return floors

    def read_members(*args):
        groups, history, frame, design = screens(*args)
        extra.update(groups=groups, frame=frame)
        return groups, history, frame, design

    def signed(*args):
        evidence, positions, stream, labels = signed_check(*args)
        model = r.read(data.parent / "isolated_model" / r.rt.MODEL)
        pairs, first = r.actions(data, model, audit.time, args[6], positions, extra["frame"], 41.785)
        extra.update(evidence=evidence, pairs=pairs, first=first)
        return evidence, positions, stream, labels

    def columns(*args, **kwargs):
        ends, flags, alternatives = pmm(*args, **kwargs)
        extra.update(ends=ends, flags=flags)
        return ends, flags, alternatives

    # Extend the established review with this explicit study binding. Capture the
    # detailed outputs while the same verified readers compute the summary.
    spec = (LOCATION, PIN, LOCATION + "/Bars", header_hash)
    with (patch.dict(r.STUDIES, {STUDY: spec}), patch.object(r, "inventory", inventory),
          patch.object(r.cuts, "member", member), patch.object(r.cuts, "floor_rows", storeys),
          patch.object(r, "screens", read_members), patch.object(r, "signed_check", signed),
          patch.object(m, "_pmm", columns)):
        receipt, checks = closed._read_one(output, target, PIN, "B21")
    assert receipt["states"] == 3128 and receipt["samples"] == 376
    assert len(cuts) == len({row["cut"] for row in cuts}) == 375
    assert len(floors) == len({(row["storey"], row["axis"]) for row in floors}) == 50
    assert len(extra["pairs"]) == 56 and len(extra["ends"]) == 900
    assert len(extra["groups"]) == 33 and len(checks) == 38
    balance = extra["evidence"]["max_abs_balance"]
    assert max(balance.values()) < 1.e-6
    case = r.read(data / "Case_Summary.json")
    d = case["diagnostics"]
    assert d["accepted_steps"] + 1 == receipt["states"]
    energy = r.read(data / "Energy_Balance.json")
    assert energy["status"] == "PASS" and energy["max_relative_error"] <= energy["tolerance"]
    fields = ("max_floor_edge_drift_X", "max_floor_edge_drift_Y", "peak_roof_UX_m", "peak_roof_UY_m",
              "peak_base_shear_X_kN", "peak_base_shear_Y_kN", "peak_roof_torsion_rad")
    steel, pier = extra["first"]["BEAM"], extra["evidence"]["whole_pier"]
    building = dict(model="B21", states=len(audit.time), bisections=d["bisections"], relaxed=0,
                    gravity_kN=built["total_kN"], **{k: case[k] for k in fields},
                    first_beam_s=steel["first_s"], first_beam=steel["first"][0]["member"],
                    beam_proxies=steel["elements"], column_proxies=extra["first"]["COLUMN"]["elements"],
                    pier=pier["cut"], peak_s=pier["total_record_s"], share=pier["plate_fraction"])
    pairs = []
    for beam, entry in sorted(extra["pairs"].items(), key=lambda v: int(v[0])):
        left, right = sorted(entry["legs_kN"], key=int)
        pairs.append(dict(model="B21", storey=entry["storey"], beam=beam, leg_a=left, leg_b=right,
                          time_s=entry["record_s"], leg_a_kN=entry["legs_kN"][left], leg_b_kN=entry["legs_kN"][right],
                          down_kN=entry["signed_down_kN"], sampled_s=entry["sampled_record_s"],
                          sampled_down_kN=entry["sampled_down_kN"]))
    summary = dict(job=JOB, report_files=REPORT, energy_relative_error=energy["max_relative_error"],
                   energy_limit=energy["tolerance"], diagnostics_attempts=d["attempts"],
                   failed_attempts=d["failed_attempts"], signed=extra["evidence"], first_yield=extra["first"],
                   capture_sha256=r.sha(target / "Capture.json"), header_map_sha256=header_hash,
                   original_report_gap="Section strengths missing in supervisor output.",
                   scope="41.785 to 49.285 s only. No common T1 M5 building result to isolate the changes.")
    import json
    text = json.dumps(summary, allow_nan=False, indent=2, default=r.scalar)
    tables = dict(ClosedRuns=[receipt], ClosedChecks=checks, B21Cuts=cuts, B21Floors=floors, BracePairs=pairs,
                  Building=[building], ColumnEnds=extra["ends"], ColumnFlags=extra["flags"],
                  Coverage=audit.cover, Members=list(_physical(extra["groups"])), Channels=list(audit.peaks.values()))
    assert not any(name.startswith("openseespy") for name in sys.modules)
    r.sha(target / "Finished.json", END)
    dest.mkdir(parents=True)
    for name, rows in tables.items():
        if rows:
            m._write(dest / f"{name}.csv", rows)
            print(name, len(rows))
    with (dest / "Summary.json").open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(text + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    _audit(args.outputs.resolve(), args.destination.resolve())
