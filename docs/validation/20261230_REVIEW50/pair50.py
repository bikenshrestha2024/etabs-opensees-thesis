"""Build paired tables from the frozen comparison and the six-run catalogue.

[REF docs/source/docs/validation/20261230_REVIEW50/pair50.py.md]
"""
import csv
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
REPORT = HERE.parents[2] / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050"
NAMES = ("L5R40", "OutriggerBeamsT1")
PIN = "5066a24bd61435799652bfd7ef7abfd61e4f3502299054aa6b6084ea80d29165"


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _write(dest, name, rows):
    with (dest / (name + ".csv")).open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _paired(data, run_rows, detail_rows):
    assert data["status"] == "DIAGNOSTIC_COMPARED" and not data["pending"]
    assert set(data["runs"]) == set(NAMES) and len(data["checks"]) == 33
    changed = data["changes"]
    assert len(set(changed["changed_beams"])) == 56 and changed["changed_zones"] == 168
    assert len(set(changed["changed_pier_cages"])) == 110
    assert changed["changed_column_cages"] == changed["changed_coupling_cages"] == 0
    checks, projections, building, actions = {}, [], [], []
    for name, tag, count in zip(NAMES, ("L5", "T1"), (3131, 3133), strict=True):
        r = data["runs"][name]
        job = name + "_M5_Gorkha_XY_ULS_1"
        assert r["job"] == job and r["states"] == count and r["samples"] == 376
        assert r["signed"]["cuts"] == 375 and max(r["signed"]["max_abs_balance"].values()) < 1e-6
        assert r["relaxed_steps"] == 0 and r["numerical_screens"] == 18 and not r["over_screen"]
        assert len(r["above_reference"]) == 10 and r["fvd"] == "N/A in M5"
        ident = data["inputs"][name]
        assert (ident["start_s"], ident["duration_s"]) == (41.785, 7.5)
        closed, = [s for s in run_rows if s["job"] == job]
        for key in ("model_sha256", "identity_sha256", "finished_sha256", "completed_sha256", "member_sha256"):
            assert closed[key] == r[key]
        selected = [s for s in detail_rows if s["job"] == job]
        by_key = {s["key"]: s for s in selected}
        assert len(by_key) == len(selected) == 38
        assert sum(s["status"] == "REVIEW" for s in selected) == 11
        for item in data["checks"]:
            row = by_key[item["key"]]
            assert math.isclose(float(row["ratio"]), item[name]["ratio"], abs_tol=1e-9)
        for key, row in by_key.items():
            d = checks.setdefault(key, dict(key=key, family=row["family"], check=row["check"], role=row["role"]))
            assert d["family"] == row["family"] and d["role"] == row["role"]
            for field in ("status", "ratio", "storey", "object", "record_s", "above", "coverage"):
                d[tag + "_" + field] = row[field]
        col = data["sampled_column_interaction"][name]
        assert math.isclose(float(by_key["column_pmm_sample"]["ratio"]), float(col["peak_PMM"]))
        steel = r["material_yield"]["BEAM"]
        pier = r["signed"]["whole_pier"]
        building.append(dict(model=tag, states=count, bisections=r["bisections"], relaxed=r["relaxed_steps"],
                             gravity_kN=r["total_downward_load_kN"], **r["building"],
                             first_beam_s=steel["first_s"], first_beam=steel["first"][0]["member"],
                             beam_proxies=steel["elements"], column_proxies=r["material_yield"]["COLUMN"]["elements"],
                             pier=pier["cut"], peak_s=pier["total_record_s"], share=pier["plate_fraction"]))
        assert set(r["brace_pairs"]) == set(changed["changed_beams"])
        for beam, p in sorted(r["brace_pairs"].items(), key=lambda pair: int(pair[0])):
            a, b = p["legs_kN"]
            assert set(p["sampled_legs_kN"]) == {a, b}
            projections.append(dict(model=tag, storey=p["storey"], beam=beam, leg_a=a, leg_b=b,
                                    time_s=p["record_s"], leg_a_kN=p["legs_kN"][a], leg_b_kN=p["legs_kN"][b],
                                    down_kN=p["signed_down_kN"], sampled_s=p["sampled_record_s"],
                                    sampled_down_kN=p["sampled_down_kN"]))
            for element, forces in p["sampled_segments"].items():
                actions.append(dict(model=tag, storey=p["storey"], beam=beam, element=element,
                                    record_s=p["sampled_record_s"], **forces))
    assert len(checks) == 38 and len(projections) == 112 and len(actions) == 224
    sync = data["synchronous"]
    assert (sync["common_states"], sync["exclusive_L5R40"], sync["exclusive_T1"]) == (3011, 120, 122)
    wall = []
    for event in [*sync["at_governing_piers"], sync["largest_signed_total_shear_change"]]:
        assert event.get("shared", True)
        for name, tag in zip(NAMES, ("L5", "T1"), strict=True):
            w = event[name]
            assert abs(w["total_kN"] - w["net_RC_kN"] - w["plate_kN"] - w["link_kN"]) < 1e-6
            wall.append(dict(instant=event.get("governs", "Largest change"), model=tag, cut=event["cut"],
                             time_s=event["record_s"], **w))
    return dict(PairChecks=list(checks.values()), Building=building, PairedCuts=wall,
                BracePairs=projections, ReceiverActions=actions)


def _main(src, dest):
    assert __debug__ and _digest(src / "Evidence.json") == PIN
    for name, value in json.loads((src / "Evidence.json").read_bytes()).items():
        assert _digest(src / name) == value
    data = json.loads((src / "GorkhaXY.json").read_bytes())
    catalogue = REPORT / "T1_INTERACTION"
    tables = _paired(data, _rows(catalogue / "ClosedRuns.csv"), _rows(catalogue / "ClosedChecks.csv"))
    for sub in ("L5", "T1"):
        for row in _rows(src / sub / "Sources.csv"):
            path = HERE.parents[3] / row["path"]
            assert path.stat().st_size == int(row["bytes"]) and _digest(path) == row["sha256"], path
    for key in ("Summary", "Flags", "Cages"):
        tables["Column" + key] = [row for sub in ("L5", "T1") for row in _rows(src / sub / (key + ".csv"))]
    dest.mkdir(parents=True, exist_ok=True)
    assert not (dest / "GorkhaXY.json").exists()
    for name, values in tables.items():
        _write(dest, name, values)
    shutil.copyfile(src / "GorkhaXY.json", dest / "GorkhaXY.json")
    print({k: len(v) for k, v in tables.items()})


if __name__ == "__main__":
    _main(Path(sys.argv[1]), Path(sys.argv[2]))
