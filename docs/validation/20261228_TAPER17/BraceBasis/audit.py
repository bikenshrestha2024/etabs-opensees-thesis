"""Rebuild the read-only CHS audit from archived Taper17 inputs. No solver or queue access.

[REF docs/validation/20261228_TAPER17/BraceBasis/README.md]
"""
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))
from components.nbc105 import reinforcement_design as rd

MODEL = "OpenSees_Complete_Model_Data_V118.json"
CONFIG = "OpenSees_Complete_Model_Config_V118.json"
REVIEW = "Inverted_V_Review.json"


def _need(ok, detail):
    if not ok:
        raise ValueError(detail)


def _read(z, files, filename):
    data = z.read(filename)
    _need(hashlib.sha256(data).hexdigest() == files[filename]["included_sha256"], filename)
    return json.loads(data)


def _case(i):
    layout = f"M{i}"
    with ZipFile(HERE.parent / "Taper17" / "Evidence" / f"{layout}.zip") as z:
        files = json.loads(z.read("Files.json"))
        saved, cfg = (_read(z, files, fn) for fn in (MODEL, CONFIG))
        sha = files[MODEL]["original_sha256"]
        _need(sha == files[MODEL]["included_sha256"] and saved["config_sha256"] == files[CONFIG]["original_sha256"], layout)
        _need(cfg["outrigger_layout"]["variant"] == layout and cfg["core_trial"]["steel_round_mm"] == [406.4, 20.], layout)
        hosts = {}
        if REVIEW in files:
            review = _read(z, files, REVIEW)
            _need(review["identity"]["model_sha256"] == sha and review["layout"] == layout, layout)
            hosts = {str(d["source_frame"]): d for d in review["proposed"]}
            _need(len(hosts) == len(review["proposed"]), "Repeated device host")
    old = rd.brace_free_lengths(saved)
    result, groups, objects, storeys = [], defaultdict(list), set(), Counter()
    for k, frame in enumerate(saved["frames"]):
        if frame["category"] != "BRACE":
            continue
        obj = str(frame["object"])
        _need(obj not in objects, f"Repeated leg {layout} {obj}")
        objects.add(obj)
        p = frame["properties"]
        device = obj in hosts
        _need(bool(p.get("round_m")) != device, f"Steel and host classification {layout} {obj}")
        ids = [hosts[obj][key] for key in ("node_i", "node_j")] if device else frame["nodes"]
        low, apex = sorted(ids, key=lambda n: saved["nodes"][str(n)][2])
        a, b = [saved["nodes"][str(node)] for node in (low, apex)]
        run, rise = math.dist(a[:2], b[:2]), b[2] - a[2]
        storey = {48.: 13, 95.8: 25}[round(a[2], 6)]
        _need(math.isclose(run, 3.) and math.isclose(rise, 3.8), f"Leg geometry {layout} {obj}")
        groups[device, apex].append(a)
        if device:
            continue
        storeys[storey] += 1
        _need(p["round_m"] == [.4064, .02] and "chs_basis" not in p and math.isclose(p["E"], 210e6), layout)
        e, g = rd.chs_moduli()
        # Evaluate the proposed properties on a copy of this one member. The source model remains unchanged.
        leg = dict(frame, properties=dict(p, E=e, G=g, chs_basis=rd.CHS_BASIS))
        r = rd.chs_resistance(leg, saved["nodes"])
        length = r["effective_length_m"]
        _, cd_old = rd.brace_strengths(p["A"] * 1e6, r["slenderness"] * old[k] / length, r["fy_MPa"], r["buckling_alpha"])
        result.append(dict(layout=layout, storey=storey, brace=obj, foot=low, apex=apex,
                           run_m=run, rise_m=rise, old_face_m=old[k], old_E_MPa=p["E"]/1e3, old_design_C_kN=cd_old,
                           area_mm2=p["A"]*1e6, radius_mm=1e3 * math.sqrt(p["Iy"] / p["A"]), **r,
                           axial_kN_per_m=e*p["A"]/length, tension_expected_kN=r["nominal_tension_kN"]*r["expected_factor"],
                           apex_zero_compression_kN=r["nominal_tension_kN"]*r["expected_factor"]*rise/length,
                           source_model_sha256=sha))
    for (_, apex), feet in groups.items():
        top = saved["nodes"][str(apex)]
        _need(len(feet) == 2 and math.isclose(math.dist(*feet), 6.) and
              all(math.isclose((feet[0][j]+feet[1][j])/2, top[j], abs_tol=1e-7) for j in (0, 1)),
              f"Unpaired inverted V {layout} {apex}")
    _need(len(result) == (0, 20, 0, 56, 36, 112, 72)[i] and len(hosts) == (0, 0, 20, 0, 20, 0, 40)[i], layout)
    summary = dict(layout=layout, CHS_13=storeys[13], CHS_25=storeys[25], CHS_legs=len(result), FVD_hosts=len(hosts),
                   verified_V_pairs=len(groups), source_model_sha256=sha)
    for key in ("old_E_MPa", "E_MPa", "effective_length_m", "slenderness", "nbc_klr_limit", "design_tension_kN",
                "design_compression_kN", "nominal_compression_kN", "tension_expected_kN", "apex_zero_compression_kN"):
        values = {round(float(row[key]), 6) for row in result}
        _need(len(values) <= 1, f"Nonuniform {key} {layout}")
        summary[key] = next(iter(values), None)
    return result, summary


def _write(filename, rows):
    with (HERE / filename).open("w", encoding="utf-8", newline="") as out:
        w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow({k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()})


if __name__ == "__main__":
    cases = [_case(i) for i in range(7)]
    _write("Legs.csv", [leg for rows, _ in cases for leg in rows])
    _write("Summary.csv", [summary for _, summary in cases])
