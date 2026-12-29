"""Read finished Preview50 stages only. Optional argument is a new snapshot name."""
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import sys

if not __debug__:
    raise RuntimeError("Assertions must be enabled")
if os.name == "nt":
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
for var in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[var] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"

here = Path(__file__).resolve().parent
trial = here.parents[1] / "Study28/Preview50"
if len(sys.argv) == 2:
    assert sys.argv[1].isalnum()
    here = here / sys.argv[1]
    here.mkdir()
else:
    assert len(sys.argv) == 1


def digest(p):
    with p.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def same(x, y):
    assert math.isclose(float(x), float(y), rel_tol=1e-8, abs_tol=1e-12), (x, y)


def read(p):
    return json.loads(p.read_bytes())


def audit(label):
    root = trial / "Cases" / label
    built = read(trial / "Build" / ("Built" + label + ".json"))
    model, cfg = built["model_sha256"], built["config"]
    assert digest(root / "OpenSees_Complete_Model_Data_V118.json") == model
    assert digest(root / "OpenSees_Complete_Model_Config_V118.json") == cfg
    status, = root.glob("09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/Status.json")
    solved = trial / "Build" / ("Solved" + label + ".json")
    data = (solved if solved.exists() else status).read_bytes()
    current = json.loads(data)
    assert current["model_sha256"] == model and current["config_sha256"] == cfg
    stages = {j["key"]:j["status"] for j in current["jobs"]}
    assert len(stages) == len(current["jobs"]) == 13
    if label == "M0":
        assert current["source_sha256"] == digest(status)
        assert [(j["key"], j["status"]) for j in read(status)["jobs"] if j["status"] != "DONE"] == [("COMBINATIONS_ULS", "FAILED")]
    if current["status"] == "FINISHED":
        assert set(stages.values()) == {"DONE"}
    proof = dict(layout=label, model_sha256=model, config_sha256=cfg,
                 status=current["status"], status_sha256=hashlib.sha256(data).hexdigest(),
                 stages=stages, complete=list(stages.values()).count("DONE"),
                 design_acceptance="NOT_VERIFIED", hashes={})

    def source(key, path, config_key="config_sha256"):
        proof["hashes"][key] = digest(path)
        obj = read(path)
        if config_key:
            assert obj["model_sha256"] == model and obj[config_key] == cfg
        return obj

    for state, limit, count in (("ULS", .025, 16), ("SLS", .006, 8)):
        def done(stage):
            return stages[stage + "_" + state] == "DONE"

        if not done("COMBINATIONS"):
            continue
        for method, folder, size in (("ESM","03_ESM",count+int(state=="ULS")), ("MRSM","05_MRSM",count)):
            paths = list((root / folder / "RUNS" / ("LINEAR_FOUNDATION_" + state)).rglob("Linear_Combination_Source.json"))
            assert len(paths) == size and len({digest(p) for p in paths}) == 1
            card = source(method + "_combos_" + state, paths[0])
            assert card["limit_state"] == state and card["method"] == method
            assert len(set(card["physical_supports"])) == 32 and card["wall_concrete"] == "BESIDE_PLATE"
            if method == "ESM":
                continue
            mo = card["modal"]
            assert mo["highest_frequency_hz"] < 33 and mo["modes"] == mo["modes_recovered"]
            assert min(mo["mass_percent"][k] for k in "XY") >= 90
            if (label, state) == ("M0", "ULS"):
                retry, = [job for job in current["jobs"] if job["key"] == "COMBINATIONS_ULS"]
                assert mo["modes"] == 96 and "--mrsm-only" in retry["command"]
                assert digest(paths[0]) == digest(trial / "Recovery96/ULS/MRSM/Linear_Combination_Source.json") == retry["receipt_sha256"]
            for case, z in mo["cases"].items():
                ref = card["esm_axes"][case[0]]["base_shear_kN"]
                raw = z["unscaled_base_shear_kN"]
                same(z["force_scale"], max(1, ref/raw))
                same(z["scaled_base_shear_kN"], raw*z["force_scale"])
                scales.append(dict(layout=label, state=state, case=case, modes=mo["modes"], combinations=size,
                                   mass_percent=mo["mass_percent"][case[0]], raw_kN=raw, ESM_kN=ref,
                                   force_scale=z["force_scale"], scaled_kN=z["scaled_base_shear_kN"]))
        if done("RAYLEIGH"):
            ray = source("Rayleigh_"+state, status.parent / ("RAYLEIGH_"+state) / "Rayleigh_Check.json")
            assert ray["state"] == state and ray["agrees"]
        if done("DRIFT"):
            path = status.parent / ("DRIFT_" + state) / "ESM_Drift_and_PDelta.json"
            meta = source("Drift_"+state, path)
            assert meta["limit_state"] == state and meta["combinations"] == count
            proof["hashes"]["Drift_rows_"+state] = digest(path.with_suffix(".csv"))
            with path.with_suffix(".csv").open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
            assert len(rows) == len({(r["case"], r["storey"]) for r in rows}) == 25*count
            for r in rows:
                same(r["limit"], limit)
                same(r["use"], float(r["design_drift"])/limit)
            for axis in "XY":
                a = meta["esm_axes"][axis]
                assert a["eligible"] == (state == "SLS")
                same(a["adopted_s"], min(1.25*a["empirical_s"], a["rayleigh_s"]))
                for key in ("adopted_s", "empirical_s", "rayleigh_s"):
                    same(a[key], ray["axes"][axis][key])
                sub = [r for r in rows if r["axis"] == axis]
                peak = max(sub, key=lambda r: float(r["design_drift"]))
                reported = meta["summary"][axis]
                same(peak["design_drift"], reported["design_drift"])
                same(max(float(r["theta"]) for r in sub), reported["theta_max"])
                esm.append(dict(layout=label, state=state, axis=axis, ESM_eligible=a["eligible"],
                                empirical_s=a["empirical_s"], rayleigh_s=a["rayleigh_s"], used_s=a["adopted_s"],
                                ESM_kN=a["base_shear_kN"], peak_case=peak["case"], storey=peak["storey"],
                                drift=peak["design_drift"], limit=limit, use=peak["use"],
                                Pdelta_at_peak=peak["pdelta_ratio"], theta_max=reported["theta_max"]))
        if not done("MODAL"):
            continue
        src, = (root/"04_MODAL/RUNS"/state).rglob("NBC105_Modal_V111.json")
        md = source("Modal_"+state, src, "model_config_sha256")
        assert len(md["rows"]) == md["returned_modes"] == 96
        assert all(0 < r["frequency_Hz"] < 33 for r in md["rows"])
        for axis in "XY":
            mass = md["cumulative_U"+axis+"_percent"]
            same(mass, sum(r["U"+axis+"_participation_percent"] for r in md["rows"]))
            assert 90 <= mass <= 100.0001
            first = next(r["mode"] for r in md["rows"] if r["U"+axis+"_cumulative_percent"] >= 90)
            assert first == md["first_mode_reaching_target"][axis]
            modal.append(dict(layout=label, state=state, axis=axis, modes=96, first_90=first,
                              mass_percent=mass, T1_s=md["rows"][0]["period_s"]))
        if not done("MRSM"):
            continue
        src, = (root/"05_MRSM/RUNS"/state).rglob("MRSM_Results_V132.json")
        cases = source("MRSM_"+state, src, None)
        assert set(cases) == {a+"_"+e for a in "XY" for e in ("E0","Eplus","Eminus")}
        for case, z in sorted(cases.items()):
            assert z["model_sha256"] == model and z["limit_state"] == state and z["axis"] == case[0]
            assert z["modal_numeric_sha256"] == md["modal_numeric_sha256"] and len(z["modal_rows"]) == 96
            assert z["support_case"] == "PHYSICAL_32" and z["gravity_profile"] == "SEISMIC_SOURCE"
            same(z["mass_participation_percent"], md["cumulative_U"+case[0]+"_percent"])
            raw, ref = z["unscaled_modal_base_shear_kN"], z["reference_ESM_base_shear_kN"]
            same(ref, card["esm_axes"][case[0]]["base_shear_kN"])
            same(z["force_scale"], max(1, ref/raw))
            same(z["scaled_modal_base_shear_kN"], raw*z["force_scale"])
            assert z["displacement_scale_from_7_5"] == 1 and z["drift_basis"] == "ETABS_COMPARISON"
            hist = z["stories"]
            assert sorted(r["story_number"] for r in hist) == list(range(1,26))
            roof = max(hist, key=lambda r:r["story_number"])
            same(roof["height_m"], 99.6)
            peak = max(hist, key=lambda r:r["design_drift_ratio"])
            v = peak["design_drift_ratio"]
            spectra.append(dict(layout=label, state=state, case=case, raw_kN=raw, ESM_kN=ref,
                                force_scale=z["force_scale"], scaled_kN=z["scaled_modal_base_shear_kN"],
                                displacement_scale=z["displacement_scale_from_7_5"], drift_basis=z["drift_basis"],
                                drift_amplification=z["drift_amplification"], storey=peak["story_number"],
                                drift=v, limit=limit, use=v/limit, roof_mm=1000*roof["design_displacement_m"]))
    return proof


modal, esm, scales, spectra = [], [], [], []
status = [audit(label) for label in ("M0", "M1", "M5")]
for name, rows in (("Modal", modal), ("ESM", esm), ("CombinationScale", scales), ("MRSM", spectra)):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    with (here/("Preview"+name+".csv")).open("x", encoding="utf8", newline="") as file:
        file.write(out.getvalue())
with (here/"PreviewStatus.json").open("x", encoding="utf8") as file:
    json.dump(status, file, indent=2, allow_nan=False)
    file.write("\n")
for s in status:
    print(s["layout"], s["complete"], "of 13", s["status"])
for r in spectra:
    if r["layout"] == "M1":
        print(r["state"], r["case"], r["storey"], r["use"], r["force_scale"])
