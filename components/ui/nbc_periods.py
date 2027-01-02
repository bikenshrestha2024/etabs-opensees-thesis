"""Floor weights and periods for the saved Trial 3 elastic cases. No solver calls.

[REF docs/source/components/ui/nbc_periods.py.md]
"""
import csv
import hashlib
import json
import math
from pathlib import Path

from components.equivalent_static.code_basis import calculate_esm
from components.model.wall_effective_stiffness import wall_stiffness_factor
from components.nbc105 import clause_05_dynamic_characteristics as nbc
from components.nbc105.constants import GRAVITY_M_S2

CASES = Path(__file__).resolve().parents[3] / "outputs/OutriggerBeams/T3/Cases"
_MODEL = "OpenSees_Complete_Model_Data_V118.json"
_CONFIG = "OpenSees_Complete_Model_Config_V118.json"
_EXPORT = "OpenSees_Complete_Export_Report_V118.json"
_WEIGHT = "NBC105_ESM_Story_Weights_Assembled_V118.csv"


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _same(a, b, name):
    _require(math.isfinite(a) and math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-8),
             f"Check {name} ({a} versus {b})")


def _one(folder, pattern):
    paths = list(folder.glob(pattern))
    _require(len(paths) == 1, f"Expected one saved {pattern} for {folder.name}, found {len(paths)}")
    return paths[0]


def _json(path):
    return json.loads(path.read_bytes())


def _sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _loads(dead, other, storage, roof):
    return dead + other + storage + roof, nbc.seismic_weight_kN(dead, storage, other, roof)


def _areas(trial, height):
    # Trial 3 connects each 12 m X line across two 2 m doorways.
    # [REF docs/source/components/inputs/grouped_wall_aw.py.md]
    widths = trial["widths_m"]
    lines = trial["wall_line_lengths_m"]
    _require(widths == [.6] * 4 and lines == {"X": [12, 12], "Y": [6, 6, 6]},
             "Trial 3 first-storey wall dimensions do not match")
    area, details = {}, []
    for axis, lengths in lines.items():
        openings = 4.0 if axis == "X" else 0.0
        values = [((length - openings) * widths[0], length) for length in lengths]
        area[axis] = nbc.effective_wall_area_m2(values, height)
        for line, (awi, length) in enumerate(values, 1):
            details.append({"Axis": axis, "Line": line, "Overall L (m)": length, "Doors (m)": openings,
                            "Thickness (m)": widths[0], "Awi (m²)": awi, "L / H": length / height,
                            "L / H limit": nbc.LWI_OVER_H_MAX, "Aw term (m²)": awi * (.2 + (length / height)**2)})
    return area, details


def _weight_tables(export, stories):
    gravity = export["storey_gravity"]
    source = gravity["rows"]
    _require(len(source) == 26 and len(stories) == 25, "Expected BASE and 25 occupied or roof levels")
    breakdown, active = [], []
    categories = {"Beams": "beam_self_weight", "Columns": "column_self_weight", "Braces": "brace_self_weight",
                  "Wall": "shear_wall_self_weight", "Slab": "slab_self_weight", "Other self": "other_self_weight",
                  "Finish": "floor_finish", "Partitions": "partition", "Other dead": "other_dead"}
    for i, row in enumerate(source):
        _require(row["storey"] == (f"Storey {i}" if i else "BASE"), "Gravity floor order")
        _same(row["unclassified_kN"], 0, "unclassified load")
        dead = {k + " (kN)": row[v + "_kN"] for k, v in categories.items()}
        _same(sum(dead.values()), row["dead_total_kN"], "dead load total")
        full, weighted = _loads(row["dead_total_kN"], row["live_kN"], row["storage_live_kN"], row["roof_live_kN"])
        _same(full, row["unfactored_total_kN"], "D + L")
        _same(weighted, row["configured_mass_source_weight_kN"], "gravity mass source")
        breakdown.append({"Storey": i, **dead, "Dead (kN)": row["dead_total_kN"],
                          "Live (kN)": row["live_total_kN"], "Full D + L (kN)": full})
        if i == 0:
            continue
        floor = stories[i - 1]
        _require(floor["story_number"] == i, "Seismic floor order")
        _same(floor["height_m"], row["elevation_m"], "height")
        d, other, storage, roof = (floor[k] for k in ("dead_load_kN", "other_live_load_kN",
                                                      "storage_live_load_kN", "roof_live_load_kN_ignored"))
        _, weight = _loads(d, other, storage, roof)
        for k, value in (("live_kN", other), ("storage_live_kN", storage), ("roof_live_kN", roof)):
            _same(value, row[k], f"storey {i} {k}")
        active.append({"Storey": i, "Height (m)": floor["height_m"], "Dead (kN)": d,
                       "Other live (kN)": other, "Storage (kN)": storage, "Roof live (kN)": roof,
                       "Full D + L (kN)": full, "W (kN)": weight, "Mass (t)": weight / GRAVITY_M_S2,
                       "Dead allocation Δ (kN)": d - row["dead_total_kN"]})
    full = math.fsum(r["Full D + L (kN)"] for r in breakdown)
    _same(full, gravity["full_unfactored_gravity_total_kN"], "full gravity sum")
    dead = math.fsum(r["Dead (kN)"] for r in breakdown)
    gross = export["total_seismic_weight_including_fixed_nodes_kN"]
    _same(gross, gravity["configured_mass_source_weight_before_support_screen_kN"], "seismic preload")
    w = math.fsum(r["W (kN)"] for r in active)
    _same(w, export["active_horizontal_seismic_weight_kN"], "seismic weight")
    _same(w, export["story_ledger_active_weight_kN"], "active mass ledger")
    scale = nbc.LIVE_LOAD_FACTORS
    totals = [
        ("Dead", dead, "All permanent actions including the base row"),
        ("Live", full - dead, "All live actions including the assigned roof load"),
        ("Full D + L", full, "Sum of the 26 load breakdown rows"),
        ("Before support exclusion", gross,
         f"D + {scale['other']} other live + {scale['storage']} storage + {scale['roof']} roof live"),
        ("BASE gravity row", breakdown[0]["Dead (kN)"], "Gravity allocation only"),
        ("Reallocated dead", math.fsum(r["Dead allocation Δ (kN)"] for r in active), "Active floor dead minus gravity floor dead"),
        ("Excluded at fixed supports", gross - w, "Before support exclusion minus active W"),
        ("Active W", w, "Sum of Wi over 25 levels for ESM"),
    ]
    return {"Weight totals": [{"Item": k, "Weight (kN)": v, "Basis": note} for k, v, note in totals],
            "Load breakdown": breakdown, "Seismic weights": active}


def _empirical(height, area):
    rows = []
    for label, aw, kt, status in [
        *((f"Shear walls {a}", area[a], nbc.SHEAR_WALL_KT_NUMERATOR / math.sqrt(area[a]),
           "Selected model basis") for a in "XY"),
        *((k, None, v, "Comparison only") for k, v in nbc.KT_BY_SYSTEM.items()),
    ]:
        t = nbc.empirical_period_s(height, "concrete shear-wall" if aw else label, aw)
        rows.append({"System": label, "H (m)": height, "Aw (m²)": aw, "kt": kt, "H^0.75": height**.75,
                     "Empirical (s)": t, "Cap (s)": nbc.amplified_period_s(t), "Use": status})
    return rows

def _periods(tables, state, axis, area, stories, esm, ray, modal):
    check = ray["axes"][axis]
    saved = esm["esm_axes"][axis]
    height = stories[-1]["height_m"]
    _same(check["height_m"], height, "height")
    _same(esm["wall"]["aw_candidate_m2"][axis], area, "wall area")
    _same(check["aw_m2"], area, "Rayleigh wall area")
    t = nbc.empirical_period_s(height, "concrete shear-wall", area)
    _same(t, saved["empirical_s"], "ESM empirical period")
    _same(t, check["empirical_s"], "Rayleigh empirical period")
    site = esm["site"]
    # Reproduce the elastic force pattern at Te, before taking the lesser period.
    elastic = calculate_esm(stories, period_s=t, soil_type=site["soil"], zoning_factor_z=site["Z"],
                            importance_factor_i=site["I"], limit_state=state, r_mu=site["rmu"],
                            omega_u=site["omegau"], omega_s=site["omegas"], diagnostic_reference=True)
    _same(saved["seismic_weight_kN"], elastic["total_seismic_weight_kN"], "ESM weight")
    series = check["floors"]
    _require(len(series) == len(stories), "Missing Rayleigh floor")
    common = {"Axis": axis, "State": state}
    for i, (row, step) in enumerate(zip(series, elastic["stories"], strict=True), 1):
        _require(row["Storey"] == i, "Rayleigh floor order")
        w, f, d = row["Wi kN"], row["Fi kN"], row["di m"]
        _same(row["Height m"], step["height_m"], "Rayleigh height")
        _same(w, step["seismic_weight_kN"], "Rayleigh weight")
        _same(f, step["lateral_force_kN"], "Rayleigh force")
        _same(w * d**2, row["Wi di² kN m²"], "Wi di²")
        _same(f * d, row["Fi di kN m"], "Fi di")
        tables["Rayleigh steps"].append({"Storey": i, **common, "Height (m)": row["Height m"], "W (kN)": w,
                                         "F (kN)": f, "d (mm)": 1000 * d, "W d² (kN m²)": w * d**2,
                                         "F d (kN m)": f * d})
    tr = nbc.rayleigh_period_s(*([r[k] for r in series] for k in ("Wi kN", "di m", "Fi kN")))
    cap = nbc.amplified_period_s(t)
    used = nbc.adopted_period_s(t, tr)["adopted_s"]
    for key, value in (("rayleigh_s", tr), ("limit_s", cap), ("adopted_s", used)):
        _same(check[key], value, key)
    _same(check["saved_esm_rayleigh_s"], saved["rayleigh_s"], "saved Rayleigh period link")
    _same(saved["adopted_s"], min(cap, saved["rayleigh_s"]), "design period")
    _require(abs(tr / saved["rayleigh_s"] - 1) <= .001 and check["governs"] in ("Rayleigh", "1.25 × empirical"),
             "Rayleigh and design cases differ, review required")
    mode = max(modal["rows"], key=lambda r: r[f"U{axis}_participation_percent"])
    tables["Periods"].append({**common, "Empirical (s)": t, "Cap (s)": cap, "Rayleigh (s)": tr,
                              "Adopted (s)": saved["adopted_s"], "Modal (s)": mode["period_s"],
                              "Source": "Rayleigh" if saved["rayleigh_s"] <= cap else "1.25 × empirical",
                              "Mode": mode["mode"], "Participation (%)": mode[f"U{axis}_participation_percent"]})
    tables["Rayleigh totals"].append({**common, "k at Te": elastic["period_exponent_k"],
                                      "Cd at Te": elastic["design_coefficient_Cd"],
                                      "ΣF at Te (kN)": math.fsum(r["Fi kN"] for r in series),
                                      "ΣW d² (kN m²)": math.fsum(r["Wi di² kN m²"] for r in series),
                                      "ΣF d (kN m)": math.fsum(r["Fi di kN m"] for r in series),
                                      "g (m/s²)": GRAVITY_M_S2, "Held twist (s)": tr,
                                      "Saved ESM TR (s)": saved["rayleigh_s"],
                                      "Difference (%)": 100 * (tr / saved["rayleigh_s"] - 1)})


def build(layout, cases=CASES):
    """Return verified, display-ready Trial 3 tables from private saved elastic outputs only.

    [REF docs/source/components/ui/nbc_periods.py.md]
    [REF NBC105-2025 §§5.1–5.2, pp. 28–30 and §6.3, p. 39]
    """
    _require(layout in {f"M{i}" for i in range(7)}, "Expected M0 through M6")
    case = Path(cases) / layout
    _require(case.is_dir(), f"{layout} saved Trial 3 cases unavailable")
    cfg = _json(case / _CONFIG)
    trial = cfg["core_trial"]
    _require(cfg["outrigger_layout"]["variant"] == layout, "Layout does not match saved configuration")
    hashes = {k: _sha(case / k) for k in (_MODEL, _CONFIG, _EXPORT, _WEIGHT)}
    export = _json(case / _EXPORT)
    _require(export["storey_gravity"]["source_model_config_sha256"] == hashes[_CONFIG], "Gravity configuration mismatch")
    with (case / _WEIGHT).open(encoding="utf-8-sig", newline="") as f:
        stories = [{k: float(v) for k, v in row.items() if k in ("story_number", "height_m", "dead_load_kN",
                    "other_live_load_kN", "storage_live_load_kN", "roof_live_load_kN_ignored")}
                   for row in csv.DictReader(f)]
    tables = _weight_tables(export, stories)
    height = stories[-1]["height_m"]
    _same(height, 99.6, "Trial 3 roof height")
    area, tables["Wall areas"] = _areas(trial, height)
    for axis in "XY":
        _same(area[axis], trial["aw_m2"][axis], "Trial 3 wall area")
    tables["Empirical periods"] = _empirical(height, area)
    for title in ("Periods", "Rayleigh totals", "Rayleigh steps", "Stiffness basis"):
        tables[title] = []
    for state in ("ULS", "SLS"):
        es = case / "03_ESM/RUNS" / f"LINEAR_FOUNDATION_{state}"
        esm = _json(_one(es, f"ESM_{state}_E_X_POS_PARALLEL_XEplus/*/02_RESULTS/Linear_Combination_Source.json"))
        ray_file = _one(case / "09_SOFTWARE_DIAGNOSTICS/Run_All_Checks", f"*/RAYLEIGH_{state}/Rayleigh_Check.json")
        ray = _json(ray_file)
        modal = _json(_one(case / "04_MODAL/RUNS" / state, "*/02_RESULTS/NBC105_Modal_V111.json"))
        _require(esm["limit_state"] == state == ray["state"] == modal["limit_state"] and ray["agrees"] is True
                 and esm["method"] == "ESM" and len(set(esm["physical_supports"])) == 32
                 and modal["selected_support_case_verification"]["selected_profile"] == "PHYSICAL_32",
                 f"{state} state, supports or Rayleigh agreement unavailable")
        _require(esm["model_sha256"] == hashes[_MODEL] == ray["model_sha256"] == modal["model_sha256"]
                 and esm["config_sha256"] == hashes[_CONFIG] == ray["config_sha256"] == modal["model_config_sha256"]
                 and esm["story_weight_sha256"] == hashes[_WEIGHT]
                 and all(esm["source_sha256"][k] == hashes[k] for k in (_MODEL, _CONFIG, _EXPORT)),
                 f"Mismatch in {state} model, configuration, export or weight source")
        log = ray_file.parent.with_suffix(".log").read_text(encoding="utf-8-sig", errors="replace")
        basis = cfg["wall_flexural_stiffness_basis"]
        factor = wall_stiffness_factor(basis, state)
        _require(f"[WALL FLEXURAL STIFFNESS BASIS] {state} {basis} {factor}" in log
                 and modal["modal_model_basis_audit"]["case_stiffness_basis"] == esm["stiffness_basis"]
                 and esm["wall_concrete"] == "BESIDE_PLATE", "Review shell and wall stiffness sources")
        tables["Stiffness basis"].append({"State": state, "Shell policy": esm["stiffness_basis"],
                                          "Wall basis": basis, "Wall E factor": factor,
                                          "Slab Ig factor": cfg["slab_bending_factor_sls" if state == "SLS" else "slab_bending_factor"],
                                          "Slab source": "IS 16700 Table 5, project setting",
                                          "Elastic response": esm["geometry"]})
        for axis in "XY":
            _periods(tables, state, axis, area[axis], stories, esm, ray, modal)
    candidate = esm["wall"]["aw_evidence"]["X"]["diagnostic"].get("continuous_pier_candidate_m2")
    x_review = ("Separate-pier comparison unavailable." if candidate is None else
                f"Separate-pier X comparison gives Aw = {candidate:.6f} m². "
                f"The saved cases use grouped X walls at {area['X']:.6f} m². Verify coupling and effective area.")
    notes = [
        ("Full gravity", "Sum D + L across Load breakdown including row 0 (base). Downward positive. See Gravity for support balance."),
        ("Seismic weight", "NBC §5.2. Wi uses mid-height allocation. Full D + L follows gravity allocation. Mass = Wi / g."),
        ("Empirical equation", "NBC §5.1.2. Aw = Σ Awi [0.2 + (L/H)²]. kt = 0.075 / √Aw for concrete walls. Te = kt H^0.75."),
        ("Wall grouping", "Use each coupled X line end to end. Omit openings in Awi. The selected geometric thickness includes the plate."),
        ("Wall review", x_review),
        ("Rayleigh forces", "NBC §6.3. Fi = Cd(Te) W Wi hi^k / Σ(Wj hj^k). This trial pattern precedes design period selection."),
        ("Rayleigh method", "NBC §5.1.1. Convert mm to m. TR = 2π √[Σ(Wi di²) / (g Σ Fi di)]. Elastic floor twist held at zero."),
        ("Adoption", "NBC §§5.1 and 5.1.3. Use min(saved ESM TR, 1.25 Te). Compare the held-twist check with the design run separately."),
        ("Modal period", "Eigenmode with greatest individual mass participation along the selected axis. Separate from Rayleigh."),
        ("Limit", "Elastic model only. No latest-bar nonlinear stiffness inferred. Native EDB/workbook equivalence remains unverified."),
        ("Model SHA256", hashes[_MODEL]), ("Configuration SHA256", hashes[_CONFIG]),
        ("Weight SHA256", hashes[_WEIGHT]), ("Export report SHA256", hashes[_EXPORT]),
    ]
    tables["Period basis"] = [{"Item": title, "Calculation or source": note} for title, note in notes]
    return tables
