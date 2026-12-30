"""Fixed-action plate options for four completed common T1 Loma Prieta XY intervals.

[REF docs/source/docs/validation/20261230_T1_INTERACTION/wall.py.md]
[REF docs/source/docs/validation/20261230_FVD_T1/plate.py.md]
"""
import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "docs/validation/20261230_FVD_T1"))
import plate as audit
from plate import _check, _read, _sha, steel

# Schedules are trial inputs only. Keep 600 mm gross and replace concrete volume once.
_PLANS = {
    "T1": [55] * 5 + [36] * 20,
    "70-60": [70, 60] + [55] * 3 + [36] * 20,
    "72-58": [72, 58] + [55] * 3 + [36] * 20,
    "75-60": [75, 60] + [55] * 3 + [36] * 20,
    "80-60": [80, 60] + [55] * 3 + [36] * 20,
    "75-65-S6x40": [75, 65, 55, 55, 55, 40] + [36] * 19,
}
_CASES = [("345", 345, 1.), ("335", 335, 1.), ("335_plus5pct", 335, 1.05)]


def _area(path):
    model = _read(path)
    tops = sorted(d["master_xyz"][2] for d in model["diaphragms"])
    shells = [s for s in model["shells"] if s["category"] == "SHEAR WALL"
              and "steel_plate_m" in s["properties"]]
    _check(len(tops) == 25 and len(shells) == 3200, "Changed shell inventory")
    area = np.zeros(25)
    for s in shells:
        z = [model["nodes"][str(k)][2] for k in s["nodes"]]
        i = np.searchsorted(tops, (min(z) + max(z)) / 2)
        p = s["properties"]
        _check(p["material"] == "M45" and p["thickness"] == .6 and s["area"] > 0
               and abs(p["weight"] - 24.992618) < 1e-9
               and p["steel_plate_m"] == _PLANS["T1"][i] / 1000, "Unexpected wall material or plate")
        area[i] += s["area"]
    _check(np.allclose(area, 34 * np.diff([0] + tops)) and np.isclose(area.sum(), 3386.4),
           "Net plated shell area mismatch")
    return area


def _run(root, layout):
    run = layout + "_Loma-Prieta_XY_ULS_1"
    target = root / "Runs" / ("OutriggerBeamsT1_" + run)
    folder = target / run
    data = folder / "NONLINEAR_RC/XY"
    model = root.parent / "Cases" / layout / "OpenSees_Complete_Model_Data_V118.json"
    done = _read(target / "Finished.json")
    identity = _read(target / "Identity.json")
    binding = identity["binding"]
    info = _read(folder / "SignedCuts/Receipt.json")
    design = folder / "Reinforcement_Design.json"
    _check(done["run"] == run and _sha(target / "Finished.json") == audit._FINISHED[layout]
           and _sha(target / "Identity.json") == done["identity_sha256"]
           and _sha(folder / "Completed.json") == done["completed_sha256"]
           and _sha(folder / "Inputs.json") == binding["inputs_sha256"]
           and _sha(folder / "SignedCuts/Receipt.json") == _read(target / "Capture.json")["receipt_sha256"]
           and info["identity"] == binding and binding["start_s"] == 4.355
           and _sha(design) == identity["config"]["expected_reinforcement_sha256"]
           and _sha(model) == binding["model_sha256"] and not (folder / "Failed.json").exists(),
           "Changed run, inputs, completion or cuts")
    _check(not _read(data / "Case_Summary.json")["material_overrides"]
           and _read(data / "Nonlinear_Member_Inventory.json")["other_elements"]["ASDShellQ4"] == 3200,
           "Changed material or shell count")
    area = _area(model)
    a, t, samples, ids = audit._aligned(folder, data, info, done)
    names, z = zip(*info["cuts"])
    walls = {w["pier"]: w for w in _read(design)["walls"]}
    bases = sorted({w["z_m"] for w in walls.values()})
    floor = np.array([bases.index(walls[p]["z_m"]) + 1 for p in names])
    length, plate, net = np.array([(walls[p]["length_mm"], walls[p]["plate_mm"], walls[p]["net_mm"])
                                    for p in names]).T
    _check(len(bases) == 25 and len(walls) == 225 and set(walls) == set(names)
           and np.all(np.bincount(floor)[1:] == 15) and np.all(net + plate == 600)
           and np.all(plate == np.array(_PLANS["T1"])[floor - 1]), "Unexpected wall schedule")
    v = 1e3 * np.abs(a[:, :, 6]) / length
    n = 1e3 * a[:, :, 7] / length
    m = 4e6 * np.abs(a[:, :, 8]) / length**2

    def ref(thickness, fy, scale=1.):
        # Divide resistance by scale to multiply simultaneous actions by the same factor.
        b = .9 * fy * thickness / scale
        x2 = b**2 - 3 * v**2
        _check(np.all(x2 > 0), "Shear exhausts interaction surface")
        return np.maximum(v / (.6 * b), n**2 / x2 + m / np.sqrt(x2))

    required = .5 * (m + np.sqrt(m**2 + 4 * n**2))
    minimum = np.maximum(np.sqrt(required**2 + 3 * v**2), v / .6).max(axis=0) / .9
    _check(np.allclose(ref(minimum / 335, 335).max(axis=0), 1), "Inverse check")
    base = ref(plate, 345)
    sampled = np.stack([steel.elastic_use(walls[p], *[samples[:, k, c].astype(float) for c in (7, 8)],
                                         np.abs(samples[:, k, 6]).astype(float))[1]
                        for k, p in enumerate(names)], axis=1)
    _check(np.allclose(sampled, base[ids], atol=1e-6, rtol=1e-6), "Sampled reference differs")
    i, k = np.unravel_index(base.argmax(), base.shape)
    evidence = dict(layout=layout, states=len(t), samples=len(ids), peak_ref=base[i, k],
                    sample_max=sampled.max(), pier=names[k], z_m=z[k], record_s=round(t[i] + 4.355, 9),
                    plate_N_kN=a[i, k, 7], plate_M_kNm=a[i, k, 8], plate_V_kN=a[i, k, 6],
                    total_V_kN=a[i, k, 0], RC_V_kN=a[i, k, 12], link_V_kN=a[i, k, 18],
                    max_ref_phi1_no_V=(m / (345 * plate) + (n / (345 * plate))**2).max(),
                    model_sha256=binding["model_sha256"], cuts_sha256=info["data_sha256"],
                    finished_sha256=audit._FINISHED[layout])
    options, levels = [], []
    for j in range(25):
        loc = floor == j + 1
        mm = minimum[loc].max()
        levels.append(dict(layout=layout, storey=j + 1, plated_area_m2=area[j],
                           T1_mm=_PLANS["T1"][j], min_345_mm=mm / 345, min_335_mm=mm / 335,
                           min_335_plus5pct_mm=mm * 1.05 / 335))
    for label, plan in _PLANS.items():
        delta = (np.array(plan) - _PLANS["T1"]) @ area / 1000
        row = dict(layout=layout, option=label, S1_mm=plan[0], S2_mm=plan[1], S3_5_mm=plan[2],
                   S6_mm=plan[5], S7_25_mm=plan[6], min_skin_mm=(600 - max(plan)) / 2,
                   steel_m3=np.dot(plan, area) / 1000, extra_steel_m3=delta,
                   net_added_kN=delta * (steel.WEIGHT - 24.992618))
        for tag, fy, scale in _CASES:
            u = ref(np.array(plan)[floor - 1], fy, scale)
            i, k = np.unravel_index(u.argmax(), u.shape)
            peak = u.max(axis=0)
            row.update({f"ref_{tag}": u[i, k], f"over_cuts_{tag}": int((peak > 1).sum()),
                        f"storey_{tag}": floor[k], f"pier_{tag}": names[k], f"z_m_{tag}": z[k],
                        f"record_s_{tag}": round(t[i] + 4.355, 9)})
            if label in ("T1", "75-60", "75-65-S6x40"):
                for level in levels:
                    values = peak[floor == level["storey"]]
                    level[f"{label}_ref_{tag}"] = values.max()
                    level[f"{label}_over_cuts_{tag}"] = int((values > 1).sum())
        options.append(row)
    return options, levels, [evidence]


def _main(outputs, target):
    root = outputs / "OutriggerBeams/T1/Nonlinear_M0_M6"
    engine = root.parent / "Engine/components"
    _check(_sha(engine / "nonlinear_time_history/wall_steel_plates.py")
           == "ee6c3a0ac69c0fb4bae19949a49f78ea5ad063284a33beda82fb3afc74c84c0b"
           and _sha(engine / "nbc105/reinforcement_design.py")
           == "5418870be3f862f00fc9f0ef7744338e7a3be17a737b4b20aabc77dc410dc967"
           and (steel.FY, steel.STRENGTH_FACTOR, steel.SHEAR_YIELD) == (345., .9, .6)
           and np.isclose(steel.WEIGHT, 77.0085), "Changed steel source or constants")
    options, levels, evidence = [sum(group, []) for group in zip(*(_run(root, name)
                                for name in audit._FINISHED), strict=True)]
    _check((len(options), len(levels), len(evidence)) == (24, 100, 4), "Coverage mismatch")
    target.mkdir(parents=True, exist_ok=True)
    for name, rows in (("WallOptions", options), ("WallLevels", levels), ("WallEvidence", evidence)):
        with (target / (name + ".csv")).open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        print(name, len(rows))


if __name__ == "__main__":
    _main(*map(Path, sys.argv[1:]))
