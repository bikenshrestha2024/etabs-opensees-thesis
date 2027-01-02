"""Reconcile saved Trial 3 first-order, P-Delta and response spectrum evidence.

This reader never imports a solver or writes into a case. Only global resultants,
storeys and modal scalars leave the local case. Units are kN, m and s.
[REF docs/source/components/ui/nbc_methods.py.md]
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path

from components.nbc105 import clause_04_seismic_hazard as hazard
from components.nbc105 import clause_05_dynamic_characteristics as dynamic
from components.nbc105 import clause_06_equivalent_static as static
from components.nbc105 import clause_07_modal_response_spectrum as modal
from components.nbc105.clause_01_scope_definitions import DUAL_SYSTEM_MIN_FRAME_SHARE
from components.nbc105.constants import NBC105_3_6_1_COMBINATIONS

CASES = Path(__file__).resolve().parents[3] / "outputs" / "OutriggerBeams" / "T3" / "Cases"
_ECC = {"E0": 0, "Eplus": 1, "Eminus": -1}


def _require(ok, message):
    if not ok:
        raise ValueError("Trial 3 linear evidence mismatch — " + message)


def _match(a, b, field):
    _require(math.isclose(float(a), float(b), abs_tol=1e-5, rel_tol=1e-8), field)


def _one(root, pattern):
    paths = list(root.glob(pattern))
    if not paths:
        raise FileNotFoundError("Missing Trial 3 evidence " + pattern)
    if len(paths) > 1:
        raise ValueError("Multiple saved results for " + pattern)
    return paths[0]


def _read(path):
    return json.loads(path.read_bytes())


def _csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _reactions(path):
    rows = _csv(path)
    _require(len(rows) == 33 and len({r["support_tag"] for r in rows}) == 33
             and all(r["combination"] == path.stem for r in rows), "support coverage")
    total, = (r for r in rows if r["support_tag"] == "GLOBAL_RESULTANT")
    # CQC of the resultant is not the sum of independently combined peaks.
    if not path.stem.startswith("MRSM_"):
        _match(sum(float(r["Fz_kN"]) for r in rows if r is not total),
               total["Fz_kN"], "vertical support sum")
    return total


def _gravity_provenance(path, identity, script_sha):
    # V110 places its identity before the report and the large force arrays.
    # Read a bounded prefix and reject unsupported layouts instead of guessing.
    with path.open("rb") as stream:
        prefix, marker, _ = stream.read(16384).partition(b'"report":')
    _require(marker and prefix.rstrip().endswith(b","), "gravity header")
    header = json.loads(prefix.rstrip()[:-1] + b"}")
    hashes = header["model_input_sha256"]
    _require(header["ok"] and not header["response_output_errors"] and
             header["model_sha256"] == hashes["OpenSees_Complete_Gravity_Model.py"] == script_sha and
             (hashes["OpenSees_Complete_Model_Data_V118.json"],
              hashes["OpenSees_Complete_Model_Config_V118.json"]) == identity,
             "gravity input identity")


def _gravity(root, results, identity):
    ledger = _csv(root / "Gravity_Storey_Load_Breakdown_V131.csv")
    _require([r["storey"] for r in ledger] == ["BASE"] + [f"Storey {i}" for i in range(1, 26)],
             "gravity levels")
    def total(key):
        return math.fsum(float(r[key]) for r in ledger)

    dead, live, roof = total("dead_total_kN"), total("live_kN"), total("roof_live_kN")
    _require(total("storage_live_kN") == total("unclassified_kN") == 0, "occupancy classification")
    _match(live + roof, total("live_total_kN"), "live load")
    path = _one(root, "02_GRAVITY/**/Direct_OpenSees_Gravity_Summary.json")
    _gravity_provenance(path.with_name("Gravity_Result_V110.json"), identity,
                        _sha(root / "OpenSees_Complete_Gravity_Model.py"))
    summary = _read(path)
    _require(summary["profile"] == "GRAVITY_1.0D_1.0L" and summary["support_count"] == 32 and
             summary["ok"] and summary["support_case"] == "PHYSICAL_32", "full gravity case")

    def add(purpose, case, d, l, r, applied, reaction):
        calculated = d * dead + l * live + r * roof
        _match(applied, calculated, purpose + " vertical load")
        results["Gravity"].append({
            "Purpose": purpose, "Case": case, "Dead (kN)": dead, "Live ex roof (kN)": live,
            "Roof (kN)": roof, "D factor": d, "L factor": l, "Roof factor": r,
            "Applied (kN)": calculated, "Reaction (kN)": reaction, "Balance (kN)": reaction - calculated,
        })

    add("Full gravity", "D + L", 1., 1., 1., summary["applied_downward_load_kN"],
        summary["total_vertical_reaction_kN"])
    uls = _one(root, "03_ESM/RUNS/LINEAR_FOUNDATION_ULS/ULS_GRAVITY/*/02_RESULTS/ULS_GRAVITY.csv")
    gravity = NBC105_3_6_1_COMBINATIONS["gravity"]
    add("NBC §3.6", "1.2D + 1.5L", gravity["DL"], gravity["LL"], gravity["LL"], gravity["DL"] * dead + gravity["LL"] * (live + roof),
        float(_reactions(uls)["Fz_kN"]))
    for state in ("ULS", "SLS"):
        profile = _read(root / f"Gravity_Profile_{state}_SEISMIC_SOURCE_V142.json")
        context = profile["gravity_context"]
        _require(profile["limit_state"] == state and context["profile"] == "SEISMIC_SOURCE"
                 and profile["gravity_frozen"], "preload")
        f = context["factors"]
        _require((f["DL"], f["Live"], f["Roof Live"]) == (1., .3, 0.), "preload factors")
        add(state + " gravity profile", "D + 0.3L ex roof", 1., .3, 0.,
            profile["applied_vertical_load_kN"], profile["support_vertical_reaction_kN"])
    return dead, live, roof


def _combinations(root, folder, state, identity, loads, results):
    schedule = _csv(folder / "NBC105_2025_Linear_Load_Combinations.csv")
    expected = 22 if state == "ULS" else 8
    _require(len(schedule) == len({x["case"] for x in schedule}) == expected, "combination schedule")
    dead, live, roof = loads
    for row in schedule:
        _require((row["model_sha256"], row["model_config_sha256"]) == identity
                 and row["state"] == state, "combination identity")
        f = json.loads(row["load_pattern_factors"])
        d, l, r = f["Self Weight"], f.get("Live", 0.), f.get("Roof Live", 0.)
        _require(all(f[k] == d for k in ("Floor Finish", "Partition", "Wall")), "permanent factors")
        lateral = float(row["Ex_factor"]) or float(row["Ey_factor"])
        for method in (("ESM", "MRSM") if lateral else (row["method"],)):
            case = row["case"].replace("MRSM_", method + "_", 1)
            reaction = {}
            if lateral or case == "ULS_GRAVITY":
                step = "05_MRSM" if method == "MRSM" else "03_ESM"
                path = _one(root, f"{step}/RUNS/LINEAR_FOUNDATION_{state}/{case}/*/02_RESULTS/{case}.json")
                saved = _read(path)
                _require((saved["model_sha256"], saved["model_config_sha256"]) == identity
                         and saved["case"] == case and saved["load_pattern_factors"] == f
                         and all(float(row[k]) == saved[k] for k in ("Ex_factor", "Ey_factor")),
                         "saved combination " + case)
                reaction = _reactions(path.with_suffix(".csv"))
            results["Load combinations"].append({
                "State": state, "Case": case, "Method": method, "Clause": row["clause"],
                "D": d, "L": l, "Roof L": r, "Gravity (kN)": d * dead + l * live + r * roof,
                "Ex": float(row["Ex_factor"]), "Ey": float(row["Ey_factor"]),
                "Ev": float(row["E_factor"]), "Eccentricity": row["X_eccentricity"] or row["Y_eccentricity"],
                "Other action": row["additional_action"], "Other factor": float(row["additional_factor"]),
                **{f"R{a} (kN)": float(reaction[f"F{a}_kN"]) if reaction else None for a in "xyz"},
                "Basis": reaction["scope"] if reaction else "Marked inapplicable in saved schedule",
            })


def _spectrum(t, site, state, method):
    args = t, site["soil"], site["Z"], site["I"]
    ch = hazard.spectral_shape_factor(t, site["soil"], method=method)
    c = hazard.elastic_site_spectrum(*args, method=method)
    uls = state == "ULS"
    ordinate = c if uls else hazard.serviceability_spectrum(*args, method=method)
    cd = static.base_shear_coefficient(ordinate, overstrength=site["omegau" if uls else "omegas"],
                                      ductility=site["rmu"] if uls else None, limit_state=state)
    return ch, c, ordinate, cd


def _esm(results, state, axis, info, weights, levels, drift):
    f, site = info["esm_axes"][axis], info["site"]
    t = f["adopted_s"]
    ch, c, ordinate, cd = _spectrum(t, site, state, "equivalent_static")
    w = math.fsum(weights)
    v = static.base_shear(cd, w)
    _match(w, f["seismic_weight_kN"], "weight")
    _match(v, f["base_shear_kN"], "ESM base shear")
    k = static.distribution_exponent(t)
    forces = static.distribute_forces(v, weights, levels, k)
    terms = [wi * hi ** k for wi, hi in zip(weights, levels)]
    kd = static.esm_deflection_factor(len(levels))
    ductility = site["rmu"] if state == "ULS" else 1.
    _match(info["factors"]["amplifier"], ductility * kd, "ESM deflection factor")
    _require(f["eligible"] == (state == "SLS"), "§3.2.1 applicability to Trial 3")
    results["ESM factors"].append({
        "State": state, "Axis": axis, "Use": "SLS permitted" if f["eligible"] else "Comparison only",
        "Soil": site["soil"], "Z": site["Z"], "I": site["I"], "Period (s)": t,
        "Ch": ch, "C": c, "C or Cs": ordinate, "Ductility": ductility,
        "Overstrength": site["omegau" if state == "ULS" else "omegas"], "Cd": cd, "W (kN)": w,
        "Base shear (kN)": v, "Saved (kN)": f["base_shear_kN"], "k": k,
        "Sum Wi hi^k": math.fsum(terms), "kd": kd, "Drift factor": kd * ductility,
    })
    groups = [[] for _ in levels]
    for row in drift:
        if row["axis"] == axis:
            groups[int(row["storey"]) - 1].append(row)
    for i, group in enumerate(groups):
        _require(len(group) == len({x["case"] for x in group}) == (8 if state == "ULS" else 4),
                 "ESM drift case coverage")
        r = max(group, key=lambda x: float(x["design_drift"]))
        shear = math.fsum(forces[i:])
        _match(levels[i], r["height_m"], "ESM level")
        _match(shear, abs(float(r["storey_shear_kN"])), "ESM shear")
        design = float(r["elastic_drift_pdelta"]) * kd * ductility
        _match(design, r["design_drift"], "ESM drift")
        limit = dynamic.drift_limit_ratio(state)
        results["ESM storeys"].append({
            "State": state, "Axis": axis, "Storey": i + 1, "Height (m)": levels[i],
            "Wi (kN)": weights[i], "Wi hi^k": terms[i], "Fraction": forces[i] / v,
            "Force (kN)": forces[i], "Shear (kN)": shear, "Drift case": r["case"],
            "Elastic drift (%)": 100 * float(r["elastic_drift_first_order"]),
            "P-Delta drift (%)": 100 * float(r["elastic_drift_pdelta"]),
            "Drift (%)": 100 * design, "Limit (%)": 100 * limit, "Drift D/C": design / limit,
            "Master P-Delta (mm)": float(r["master_pdelta_mm"]), "Theta": float(r["theta"]),
        })
    return v

def _cqc(values, rho):
    _require(len(values) == len(rho) and all(len(r) == len(values) for r in rho), "CQC dimensions")
    return math.sqrt(math.fsum(x * math.fsum(r * y for r, y in zip(row, values))
                               for x, row in zip(values, rho)))


def _mrsm(results, state, axis, info, modes, cases, levels, v):
    site = info["site"]
    w = info["esm_axes"][axis]["seismic_weight_kN"]
    rows = modes["rows"]
    _require(len(rows) == modes["returned_modes"] and all(r["frequency_Hz"] < 33 for r in rows),
             "modal selection or missing mass correction")
    base = cases[axis + "_E0"]
    damping = base["spectrum_basis"]["modal_damping_ratio"]
    rho = modal.cqc_correlation_matrix([r["omega_rad_s"] for r in rows], damping)
    mass = 0.
    first = None
    for r, saved in zip(rows, base["modal_base_shears_kN"], strict=True):
        ch, c, spectrum, cd = _spectrum(r["period_s"], site, state, "dynamic")
        part = r["U" + axis + "_participation_percent"]
        mass += part
        _match(mass, r["U" + axis + "_cumulative_percent"], "modal mass")
        if mass >= 90 and first is None:
            first = r["mode"]
        wi = .01 * part * w
        results["MRSM modes"].append({
            "State": state, "Axis": axis, "Mode": r["mode"], "Period (s)": r["period_s"],
            "Frequency (Hz)": r["frequency_Hz"], "Mass (%)": part, "Cumulative (%)": mass,
            "Effective W (kN)": wi, "Ch": ch, "C": c, "C or Cs": spectrum, "Cd": cd,
            "Cd Wi (kN)": cd * wi, "Saved E0 Vi (kN)": saved, "Difference (kN)": saved - cd * wi,
            "Mode review": r["mode_in_lateral_resisting_system"],
        })
    factor = site["rmu"] if state == "ULS" else 1.
    scale_rows = []
    for label, sign in _ECC.items():
        case = cases[axis + "_" + label]
        basis = case["spectrum_basis"]
        _require(case["axis"] == axis and case["accidental_eccentricity_sign"] == sign and
                 case["limit_state"] == state and case["model_sha256"] == modes["model_sha256"] and
                 case["modal_numeric_sha256"] == modes["modal_numeric_sha256"] and case["modal_rows"] == rows
                 and case["support_case"] == "PHYSICAL_32" and case["combination"] == "CQC, equal modal damping",
                 "modal identity for " + axis + label)
        _require(all(basis[k] == site[j] for k, j in (("soil", "soil"), ("Z", "Z"), ("I", "I"),
                 ("R_mu", "rmu"), ("Omega_u", "omegau"), ("Omega_s", "omegas"))), "spectrum basis")
        _match(damping, basis["modal_damping_ratio"], "modal damping")
        _match(v, case["reference_ESM_base_shear_kN"], "§7.5 reference")
        _match(mass, case["mass_participation_percent"], "participating mass")
        _match(factor, case["drift_amplification"], "drift amplification")
        _match(1., case["displacement_scale_from_7_5"], "displacement scale")
        vr = _cqc(case["modal_base_shears_kN"], rho)
        scale = modal.force_scale_factor(v, vr)
        _match(vr, case["unscaled_modal_base_shear_kN"], "CQC shear")
        _match(scale, case["force_scale"], "§7.5 scale")
        _match(scale * vr, case["scaled_modal_base_shear_kN"], "§7.5 shear")
        key = {"State": state, "Axis": axis, "Eccentricity": label}
        scale_rows.append({
            **key, "Modes": len(rows), "First ≥90%": first, "Mass (%)": mass, "Damping (%)": damping * 100,
            "ESM (kN)": v, "CQC (kN)": vr, "Saved CQC (kN)": case["unscaled_modal_base_shear_kN"],
            "Force factor": scale, "Scaled shear (kN)": vr * scale,
            "Support CQC (kN)": case["scaled_support_base_shear_kN"],
            "Displacement factor": case["displacement_scale_from_7_5"], "Drift factor": factor,
        })
        limit = dynamic.drift_limit_ratio(state)
        for i, (story, level) in enumerate(zip(case["stories"], levels, strict=True), 1):
            _require(story["story_number"] == i and story["height_m"] == level, "MRSM level")
            disp = 1000 * story["design_displacement_m"]
            _match(disp, 1000 * factor * story["elastic_displacement_m"], "MRSM displacement")
            master = story["elastic_drift_ratio"] * factor
            _match(master, story["master_design_drift_ratio"], "MRSM master drift")
            drift = story["design_drift_ratio"]
            shear = story["scaled_story_shear_kN"]
            results["MRSM storeys"].append({
                **key, "Storey": i, "Height (m)": level, "CQC shear before scale (kN)": shear / scale,
                "Shear (kN)": shear, "Displacement (mm)": disp, "Master drift (%)": master * 100,
                "Drift (%)": drift * 100, "Limit (%)": limit * 100, "Drift D/C": drift / limit,
                "Floor rotation (mrad)": 1000 * story["diaphragm_Rz_envelope_rad"],
            })
    target = DUAL_SYSTEM_MIN_FRAME_SHARE * max([v] + [s["Scaled shear (kN)"] for s in scale_rows])
    for item in scale_rows:
        item["Frame target (kN)"] = target if state == "ULS" else None
        results["MRSM scaling"].append(item)


def _notes(site, omitted):
    c = hazard.TABLE_4_1[site["soil"]]
    factors = dynamic.table_5_2_system_factors(20)
    _require((site["rmu"], site["omegau"], site["omegas"]) ==
             (factors["Rmu"], factors["Omega_u"], factors["Omega_s"]), "Table 5-2 factors")
    notes = [
        ("Gravity", "Benchmark", "D + L, including roof live load", "Compare the direct sum at 32 supports with the applied load. Joint equivalence remains unverified."),
        ("Gravity", "Preload", "D + 0.3L, excluding roof live load", "The saved gravity profile includes fixed levels. The §5.2 weight uses the assembled active levels."),
        ("Combinations", "§3.6", "Parallel axes, both polarities and ±5% transverse eccentricity",
         "Rx, Ry, Rz are saved global components. MRSM peaks are independent. Verify system classification, additional actions and vertical earthquake applicability."),
        ("Spectrum", "§4.1", f"Ta = 0 for ESM or {c['Ta']} s for MRSM, Tc = {c['Tc']} s, Td = {c['Td']} s, α = {c['alpha']}",
         "Check entered soil, zone and importance against site evidence."),
        ("Spectrum", "Table 4-1", "Ch = 1 + (α−1)T/Ta, α, αTc/T, αTcTd/T²",
         "Use successive branches below Ta, Tc, Td and up to 6 s. ESM skips the rising branch."),
        ("Spectrum", "§§4, 6.1, 7.1", "C = Ch Z I. ULS Cd = C/(Rμ Ωu). SLS Cs = 0.2C, Cd = Cs/Ωs.",
         "R for SLS is 1. SLS MRSM follows the project service spectrum convention. §7.1 explicitly addresses ULS."),
        ("System", "§§1.3, 5.3", "Table 5-2 row 20 dual composite wall factors match the saved values.",
         "Verify independent moment frame resistance at 25% of design base shear and detailing before adopting this classification."),
        ("ESM", "§3.2.1", "ULS requires H ≤ 15 m, T < 0.5 s, or regular construction below 40 m.",
         "Use ULS ESM as a comparison and §7.5 reference for this 99.6 m building. SLS ESM is permitted."),
        ("ESM", "§§6.2–6.3", "V = Cd W. Fi = V Wi hi^k / ΣWj hj^k. k = 1 to 2 by linear interpolation from 0.5 to 2.5 s, capped at both ends.",
         "Floor shear is the sum of applied forces at and above the level. See the peak drift case for the signed combination."),
        ("Drift", "§§5.5.3, 6.5", "ESM edge drift = P-Delta elastic drift × R × kd. MRSM uses R alone.",
         "Drift D/C divides by the state limit. ESM master movement and theta are concurrent with the governing drift case at that storey."),
        ("MRSM", "§§7.2–7.3", "Wi = W × effective modal mass fraction. Vi = Cd(Ti) Wi.",
         "E0 uses reported participation. The signed solver series governs CQC. Review mode shapes, ≥90% directional mass and the 33 Hz cutoff."),
        ("MRSM", "§§7.4–7.5", "VR = √(Σi Σj ρij Vi Vj). S = max(1,V/VR).",
         "E0, Eplus and Eminus use 0, +5% and −5% offsets. Scale forces, reactions and shears only. Drift uses the floor edges."),
        ("MRSM", "Equal damping", "ρij = 8ζ²(1+b)b^1.5 / [(1−b²)² + 4ζ²b(1+b)²], b = ωj/ωi",
         "CQC kernel from the project implementation. Wilson, Der Kiureghian and Bayo, DOI 10.1002/eqe.4290090207."),
        ("Scope", "Linear runs", f"{omitted} damper hosts excluded from the ULS linear foundation model.",
         "Use NLTHA for nonlinear device response. Short windows and linear checks cannot establish overall acceptance."),
    ]
    return [dict(zip(("Method", "Step", "Calculation", "Interpretation"), row)) for row in notes]


def build(layout, *, cases=CASES):
    """Read one saved layout and reconcile NBC calculations in kN, m, s.

    [REF docs/source/components/ui/nbc_methods.py.md]
    """
    _require(layout in {f"M{i}" for i in range(7)}, "layout")
    root = Path(cases) / layout
    identity = tuple(_sha(root / f"OpenSees_Complete_Model_{key}_V118.json") for key in ("Data", "Config"))
    layout_info = _read(root / "Outrigger_Layout.json")
    _require(layout_info["variant"] == layout and layout_info["model_sha256"] == identity[0], "model")
    results = {k: [] for k in ("Gravity", "Load combinations", "ESM factors", "ESM storeys",
                               "MRSM modes", "MRSM scaling", "MRSM storeys", "Method checks")}
    loads = _gravity(root, results, identity)
    weight_file = root / "NBC105_ESM_Story_Weights_Assembled_V118.csv"
    floors = _csv(weight_file)
    _require([int(r["story_number"]) for r in floors] == list(range(1, 26)), "seismic weight levels")
    weights = [dynamic.seismic_weight_kN(r["dead_load_kN"], r["storage_live_load_kN"],
               r["other_live_load_kN"], r["roof_live_load_kN_ignored"]) for r in floors]
    levels = [float(r["height_m"]) for r in floors]
    for state in ("ULS", "SLS"):
        source = _read(_one(root, f"03_ESM/RUNS/LINEAR_FOUNDATION_{state}/ESM_{state}_E_X_POS_PARALLEL_XEplus/*/02_RESULTS/Linear_Combination_Source.json"))
        diag = _one(root, "09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/DRIFT_" + state)
        info = _read(diag / "ESM_Drift_and_PDelta.json")
        drift = _csv(diag / "ESM_Drift_and_PDelta.csv")
        modes = _read(_one(root, f"04_MODAL/RUNS/{state}/*/02_RESULTS/NBC105_Modal_V111.json"))
        folder = _one(root, f"05_MRSM/RUNS/{state}/*/02_RESULTS")
        cases_by_axis = _read(folder / "MRSM_Results_V132.json")
        _require((source["model_sha256"], source["config_sha256"]) == identity
                 and (info["model_sha256"], info["config_sha256"]) == identity
                 and (modes["model_sha256"], modes["model_config_sha256"]) == identity
                 and source["limit_state"] == info["limit_state"] == modes["limit_state"] == state
                 and source["site"] == info["site"] and source["esm_axes"] == info["esm_axes"]
                 and source["story_weight_sha256"] == _sha(weight_file)
                 and len(set(source["physical_supports"])) == 32, state + " calculation sources")
        _combinations(root, folder, state, identity, loads, results)
        for axis in "XY":
            v = _esm(results, state, axis, info, weights, levels, drift)
            _mrsm(results, state, axis, info, modes, cases_by_axis, levels, v)
        if state == "ULS":
            results["Method checks"] = _notes(info["site"], len(source["damper_hosts_left_out"]))
    return results
