"""Optional beam-plus-shear-hinge lintel for the assembly (default OFF, retain the source shells).

[REF L112 Naish, Fry, Klemencic & Wallace (2013) ACI Struct J 110(6): Table 5 diagonally reinforced hinge, via components/sections/coupling_beam_hinge.py]
[REF L046 PEER TBI Guidelines v2.03 Table 4-3: coupling-beam stiffness, via components/sections/coupling_beam_hinge.py]
[REF NBC105-2025 Annex A §5.5, pp.78–80, diagonal bars, via components/sections/lintel_diagonal_design.py]
[REF docs/source/components/model/lintel_beam_hinge.py.md]

Set OPENSEES_LINTEL_BEAM_HINGE=TBI (or NAISH) to replace each verified 2×1 or regular 4×2 lintel listed in
engineering/model_candidates/lintel_wall_objects.json by: two ElasticTimoshenkoBeam halves on the lintel mid-height axis, a mid-span zeroLength
shear hinge (elastic during modal analysis, Hysteretic with Vn = Vu/0.87 in the nonlinear stage), and stiff elastic rigid links to the pier-edge and mid-span nodes.
Rigid links are elastic beam elements, not MP constraints, because the floor-level nodes can already be diaphragm slaves.
They are excluded from Rayleigh damping (damping_regions.RIGID_LINK_TAG_BASE).

The default Vu source is the ETABS spandrel envelope for all 25 storeys. The alternative is checked OpenSees modal demand. The spandrel-to-bay
map S1..S4 -> W21,W22,W37,W42 is USER-CONFIRMED (2026-12-13).
Not an ETABS equivalence claim and not engineering acceptance.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

DEMAND_FILENAME = "Lintel_Vu_OpenSees_Elastic.json"
DATA_FILENAME = "OpenSees_Complete_Model_Data_V118.json"
ETABS_DEMAND = Path("engineering/model_candidates/lintel_shear_demand_etabs_storey13_case.json")
OBJECT_REGISTER = Path("engineering/model_candidates/lintel_wall_objects.json")
DEFAULT_SPANDREL_BAY = {"S1": "W21", "S2": "W22", "S3": "W37", "S4": "W42"}
ELEMENT_TAG_BASE = 9_000_000          # rigid links from RIGID_LINK_TAG_BASE upward (see damping_regions)
RIGID_LINK_TAG_BASE = 9_500_000
MATERIAL_TAG_BASE = 20_000_000
RIGID_LINK_TAG_END = 9_800_000
TRANSF_TAG_BASE = RIGID_LINK_TAG_END
FY_MPA_DEFAULT = 500.0               # user-confirmed Fe500
ALPHA_DEG_DEFAULT = 33.0             # atan((1.5 - 0.2) / 2.0), the assumed diagonal angle
RIGID_AREA_M2 = 10.0                 # fixed arm section kept for coupling_beam_probe; the builder uses rigid_link_section
RIGID_INERTIA_M4 = 10.0
JAMB_CONNECTION = "DETERMINATE_JAMB_LINKS"   # saved with the Vu demand, so a demand from the earlier links is not reused
JAMB_LINK_FREE_FACTOR = 1.0e-6       # area and torsion factor of a jamb link that must not brace the wall edge
RIGID_LINK_SECTION_FACTOR = 10.0     # builder link section = factor x the lintel's gross section (A, Iy, Iz, J)
HINGE_RIGID_STIFFNESS = 1.0e8        # kN/m and kN m/rad for the non-shear hinge components
# Default first. 20 is the solver trial of docs/validation/20261223_WALL_TANGENT/README.md; neither is a published value.
HINGE_STIFFNESS_FACTORS = (200.0, 20.0)


def _find(name, override_env=None):
    override = os.environ.get(override_env, "").strip() if override_env else ""
    if override:
        path = Path(override)
        if not path.is_file():
            raise FileNotFoundError(f"{override_env} file not found: {path}")
        return path
    path = Path(__file__).resolve().parents[2] / name
    if not path.is_file():
        raise FileNotFoundError(f"Missing lintel input {name}. Rebuild the portable runtime.")
    return path


def lintel_beam_hinge_basis():
    """'' when the option is off, else 'TBI' or 'NAISH' (OPENSEES_LINTEL_BEAM_HINGE).

    [REF docs/source/components/model/lintel_beam_hinge.py.md]
    """
    raw = os.environ.get("OPENSEES_LINTEL_BEAM_HINGE", "").strip().upper()
    if raw in ("", "0", "OFF", "NO", "FALSE"):
        return ""
    if raw in ("1", "ON", "TRUE", "YES"):
        raw = "TBI"
    if raw not in ("TBI", "NAISH"):
        raise ValueError("OPENSEES_LINTEL_BEAM_HINGE must be OFF, TBI or NAISH")
    return raw


def takes_beam_elements(data):
    """True when every coupling beam of this model has a shell mesh that the beam elements can replace.

    A mesh with one panel above each door is too coarse, and a model without the registered doors has nothing to replace.
    [REF docs/source/components/model/lintel_beam_hinge.py.md]
    """
    registered = set(lintel_objects())
    if not any(str(shell.get("object")) in registered for shell in data.get("shells", ())):
        return False
    try:
        return bool(lintel_beam_hinge_plan(data, "TBI", with_demand=False))
    except ValueError:
        return False


def coupling_beam_basis(cfg, mode, data=None):
    """Stiffness basis of the beam elements that model the coupling beams in this build, or '' for wall shells.

    Every model that can take them uses beam elements in gravity, ESM, MRSM and elastic time histories, as in the nonlinear
    runs. ``data`` is needed for models outside the size study. OPENSEES_LINTEL_BEAM_HINGE=OFF builds the earlier shells
    for a comparison, for example with an ETABS model that has shells too.
    [REF L046 PEER TBI Guidelines v2.03 Table 4-3, printed p. 4-24]
    [REF ASCE/SEI 41-23 §7.5.1, printed p. 130, a beam element with bending and shear deformation]
    [REF NBC105-2025 §3.4, printed p. 18, effective stiffness from a rational analysis]
    """
    basis, trial = lintel_beam_hinge_basis(), cfg.get("core_trial") or {}
    asked = os.environ.get("OPENSEES_LINTEL_BEAM_HINGE", "").strip()
    if mode == "elastic" and not asked and not trial.get("guided_header") and (
            trial.get("beam_shell_objects") or (data is not None and takes_beam_elements(data))):
        return "TBI"
    return basis


def linear_coupling_beams(root):
    """How the linear model of an export models its coupling beams now: the stiffness basis, "SHELL", or None without a model file.

    [REF docs/source/components/model/lintel_beam_hinge.py.md]
    """
    config, model = Path(root) / "OpenSees_Complete_Model_Config_V118.json", Path(root) / DATA_FILENAME
    if not config.is_file():
        return None
    cfg = json.loads(config.read_bytes())
    known = (cfg.get("core_trial") or {}).get("beam_shell_objects") or not model.is_file()
    return coupling_beam_basis(cfg, "elastic", None if known else json.loads(model.read_bytes())) or "SHELL"


def hinge_stiffness_factor():
    """Stiffness of the shear hinge before yield, as a multiple of the beam's own shear stiffness (numerical choice).

    [REF docs/source/components/model/lintel_beam_hinge.py.md]
    """
    raw = os.environ.get("OPENSEES_LINTEL_HINGE_STIFFNESS", "").strip()
    value = float(raw) if raw else HINGE_STIFFNESS_FACTORS[0]
    if value not in HINGE_STIFFNESS_FACTORS:
        raise ValueError("OPENSEES_LINTEL_HINGE_STIFFNESS must be " + " or ".join(f"{v:g}" for v in HINGE_STIFFNESS_FACTORS))
    return value


def hinge_pinching():
    """Reloading rule of the shear hinge, TESTED unless a run asks for NONE.

    [REF docs/source/components/sections/coupling_beam_hinge.py.md]
    """
    from components.sections.coupling_beam_hinge import CHOICES, PINCHING

    value = os.environ.get("OPENSEES_LINTEL_HINGE_PINCHING", "").strip().upper() or PINCHING[0]
    if value not in PINCHING:
        raise ValueError("OPENSEES_LINTEL_HINGE_PINCHING must be " + CHOICES)
    return value


def spandrel_bay_map():
    """Return the confirmed mapping or an explicit override.

    [REF docs/source/components/model/lintel_beam_hinge.py.md]
    """
    raw = os.environ.get("OPENSEES_LINTEL_SPANDREL_BAY_MAP", "").strip()
    return json.loads(raw) if raw else dict(DEFAULT_SPANDREL_BAY)


def model_identity(folder):
    """Hash the exact assembled model and configuration bytes.

    [REF components/shared/file_hashing.py sha256_file]
    """
    from components.shared.file_hashing import sha256_file
    return dict(model_data_sha256=sha256_file(Path(folder) / DATA_FILENAME),
                model_config_sha256=sha256_file(Path(folder) / "OpenSees_Complete_Model_Config_V118.json"))


def lintel_objects():
    """Index unique wall objects by source ID.

    [REF engineering/model_candidates/lintel_wall_objects.json]
    """
    path = _find(OBJECT_REGISTER, "OPENSEES_LINTEL_OBJECTS_JSON")
    objects = json.loads(path.read_text(encoding="utf-8-sig"))["objects"]
    by_id = {str(o["id"]): o for o in objects}
    if not objects or len(objects) != len(by_id) or len({(o["story"], o["bay"]) for o in objects}) != len(objects):
        raise ValueError("Empty or duplicate lintel object IDs or story/bay locations")
    return by_id


def validate_modal_demand(demand, *, model_dir=None, basis=None, limit_state=None,
                          support_case=None, mass_policy=None, spectrum=None):
    """Reject legacy gravity-contaminated results and unmatched analysis inputs.

    [REF NBC105-2025 §7.3, p. 40]
    """
    from components.nbc105.clause_07_modal_response_spectrum import MODAL_MASS_THRESHOLD_PERCENT
    if demand.get("jamb_connection") != JAMB_CONNECTION:
        raise ValueError("Lintel Vu was solved with the earlier coupling-beam wall links. Rerun for the corrected connection.")
    ratios = demand.get("effective_modal_mass_ratio", {})
    if demand.get("modal_mass_gate") != "PASS_90_PERCENT" or any(
        type(ratios.get(axis)) not in (float, int) or
        not MODAL_MASS_THRESHOLD_PERCENT / 100 <= ratios.get(axis, 0) <= 1.00000001 for axis in "XY"
    ):
        raise ValueError("Lintel Vu needs at least 90% effective mass in both X and Y. Increase modes and rerun.")
    if demand.get("gravity_patterns_removed") is not True:
        raise ValueError("Rerun lintel Vu with gravity patterns removed")
    expected = dict(basis=basis, support_case=support_case, seismic_mass_policy=mass_policy)
    if model_dir is not None:
        identity = model_identity(model_dir)
        expected.update(identity)
        from components.model.damper_hosts import find_hosts
        config = Path(model_dir) / "OpenSees_Complete_Model_Config_V118.json"
        layout = json.loads(config.read_bytes()).get("outrigger_layout") if config.is_file() else None
        if (layout or {}).get("damped"):
            hosts = find_hosts(model_dir, model_sha256=identity["model_data_sha256"],
                               config_sha256=identity["model_config_sha256"], layout=layout)
            used = demand.get("damper_hosts") or {}
            # A staged run copy has no sizing review beside it, so only the saved status can be checked there.
            if used.get("status") != "OMITTED" or (hosts["frames"] and used != hosts):
                raise ValueError("Lintel Vu was solved with other steel braces in the damper bays. Rerun for this layout.")
    for key, value in expected.items():
        if value is not None and demand.get(key) != value:
            raise ValueError(f"Lintel Vu {key} mismatch. Rerun for the selected model.")
    cfg = demand.get("spectrum_config", {})
    if limit_state and cfg.get("limit_state") != limit_state:
        raise ValueError("Lintel Vu limit_state mismatch")
    if spectrum:
        from components.model.lintel_demand_opensees import spectrum_inputs
        if cfg != spectrum_inputs(json.loads(Path(spectrum).read_text(encoding="utf-8-sig"))):
            raise ValueError("Lintel Vu spectrum mismatch. Rerun for the selected spectrum.")


def _demand_values(demand, objects, bay_map, **context):
    rows = demand["lintels"]
    modal = any("object" in r for r in rows)
    if modal:
        validate_modal_demand(demand, **context)
    expected = {oid if modal else (o["story"], bay_map.get(o["bay"])): oid for oid, o in objects.items()}
    values = {}
    for r in rows:
        if ("object" in r) != modal:
            raise ValueError("Mixed OpenSees and ETABS lintel rows")
        key = str(r["object"]) if modal else (r["story"], r["spandrel"])
        if key not in expected:
            raise ValueError(f"Unexpected lintel demand key {key}")
        oid = expected[key]
        if oid in values:
            raise ValueError(f"duplicate lintel demand for {key}")
        if modal and any(r[k] != objects[oid][k] for k in ("story", "bay")):
            raise ValueError(f"Lintel {oid} story/bay mismatch")
        v = r["vu_kN"]
        if type(v) not in (float, int) or not math.isfinite(v) or v <= 0:
            raise ValueError(f"Invalid Vu for lintel {oid}")
        values[oid] = v
    if values.keys() != objects.keys():
        raise ValueError("Incomplete lintel demand coverage")
    return values, demand.get("source") or ("OpenSees elastic analysis" if modal else "ETABS spandrel envelope")


def _require_etabs_case(demand, identity, model_dir=None):
    reference = demand.get("input_identity")
    if not isinstance(reference, dict) or not reference.get("outrigger_storeys"):
        raise ValueError("ETABS lintel envelope lacks outrigger identity. Regenerate it with --model-data.")
    keys = ("outrigger_storeys", "cap_truss_storeys", "n_storeys")
    if not identity or any(k not in reference or reference[k] != identity.get(k) for k in keys):
        raise ValueError(f"ETABS lintel envelope requires outrigger {reference['outrigger_storeys']}, "
                         f"cap {reference.get('cap_truss_storeys')} of {reference.get('n_storeys')}. "
                         f"Selected model has outrigger {(identity or {}).get('outrigger_storeys')}, "
                         f"cap {(identity or {}).get('cap_truss_storeys')} of {(identity or {}).get('n_storeys')}. "
                         "Select the matching export or use its own OpenSees Vu.")
    if "model_data_sha256" in demand:
        from components.shared.file_hashing import sha256_file
        if not model_dir or sha256_file(Path(model_dir) / DATA_FILENAME) != demand["model_data_sha256"]:
            raise ValueError("ETABS lintel envelope model SHA-256 mismatch")


def compare_etabs_envelope(rows, *, identity=None, model_dir=None):
    """Attach reference shears by object location, never scale or replace the computed Vu.

    [REF engineering/model_candidates/lintel_shear_demand_etabs_storey13_case.json]
    """
    from components.shared.file_hashing import sha256_file
    try:
        path = _find(ETABS_DEMAND)
    except FileNotFoundError:
        return dict(matched=0, status="ETABS_REFERENCE_UNAVAILABLE")
    demand = json.loads(path.read_text(encoding="utf-8-sig"))
    try:
        _require_etabs_case(demand, identity, model_dir)
    except ValueError as exc:
        return dict(matched=0, status="ETABS_MODEL_MISMATCH", reason=str(exc))
    objects = lintel_objects()
    mapping = spandrel_bay_map()
    expected = {(o["story"], o["bay"]) for o in objects.values()}
    reference = {(r["story"], mapping.get(r["spandrel"])) for r in demand["lintels"]}
    if mapping != DEFAULT_SPANDREL_BAY or expected != reference:
        return dict(matched=0, status="REFERENCE_LOCATIONS_OR_MAPPING_DIFFER")
    values, _ = _demand_values(demand, objects, {b: s for s, b in mapping.items()})
    for row in rows:
        reference_vu = values[row["object"]]
        row.update(etabs_vu_kN=reference_vu, delta_kN=row["vu_kN"] - reference_vu)
    return dict(matched=len(rows), range_kN=[min(values.values()), max(values.values())],
                reference_sha256=sha256_file(path),
                status=("ETABS_COMBINATION_REVIEW_REQUIRED" if demand.get("combination_review_required")
                        else "DIFFERENT_LOAD_COMBINATIONS_NOT_ACCEPTANCE"))


def nbc_lintel_review(design, *, modal, evidence, prop, fck, fy, alpha, span, depth):
    """Keep the exploratory hinge proxy separate from the project detailing review.

    [REF NBC105-2025 Annex A §5.5, pp.78–80]
    """
    from components.sections.lintel_diagonal_design import (
        MAX_CONFINEMENT_SPACING_MM, diagonal_area_mm2, diagonal_detailing, diagonal_shear_resistance_kN)

    factored = evidence.get("factored_vu_kN")
    asd = None if factored is None else diagonal_area_mm2(factored, fy, alpha)
    groups = evidence.get("diagonals", [{}, {}])
    if not isinstance(groups, list) or len(groups) != 2 or not all(isinstance(g, dict) for g in groups):
        raise ValueError("Supply two diagonal groups per coupling beam")
    group_fields = {"bar_count", "diameter_mm", "confinement_spacing_mm", "development_length_mm", "anchorage_mm"}
    if any(set(g) - group_fields for g in groups):
        raise ValueError("Unexpected diagonal detailing field")
    checks = [diagonal_detailing(asd_mm2=asd, **group) for group in groups]
    areas = [group["provided_area_mm2"] for group in checks]
    resistance = None
    if all(areas) and fy is not None and alpha is not None:
        resistance = diagonal_shear_resistance_kN(min(areas), fy, alpha)
    missing = {"verified_fck_and_diagonal_layout"}
    if "asd_mm2" in design:
        missing.add("project_hinge_capacity")
    if factored is None:
        missing.add("factored_vu_kN")
    if evidence.get("tau_ve_mpa") is None:
        missing.add("verified_earthquake_stress")
    for check in checks:
        missing.update(check["missing_evidence"])
    return dict(clause="NBC 105:2025 Annex A §5.5", code_accepted=False,
                source=evidence.get("source"), shell_material=prop.get("material"),
                assumed_fck_mpa=fck, fy_mpa=fy, alpha_deg=alpha,
                ln_m=span, depth_m=depth, tw_m=prop["thickness"],
                stress_basis=("SUPPLIED_EARTHQUAKE_STRESS" if evidence.get("tau_ve_mpa") is not None else
                              "MODAL_GROSS_AREA_SCREEN_ONLY" if modal else "UNKNOWN_COMBINATION_ONLY"),
                tau_ve_mpa=design["tau_ve_mpa"], trigger_tau_mpa=design["trigger_tau_mpa"],
                diagonals_required=design["diagonals_required"],
                factored_vu_kN=factored, asd_mm2=asd, candidate_asd_mm2=design.get("asd_mm2"),
                design_confinement_spacing_mm=MAX_CONFINEMENT_SPACING_MM,
                supplied_bar_shear_resistance_kN=resistance,
                shear_demand_capacity_ratio=factored/resistance if factored and resistance else None,
                diagonals=checks, missing_evidence=sorted(missing),
                violations=sorted({v for group in checks for v in group["violations"]}))


def _header_stations(oid, cells, coord, axis, *, columns=4):
    """Verify a two-row header with an explicit centre station.

    [REF docs/source/components/model/lintel_beam_hinge.py.md]
    """
    def key(point):
        return round(point[axis], 8), round(point[2], 8)

    positions = sorted({key(p)[0] for p in coord.values()})
    heights = sorted({key(p)[1] for p in coord.values()})
    locations = {key(p): n for n, p in coord.items()}
    if (columns not in (2, 4) or len(positions) != columns+1 or len(heights) != 3 or len(locations) != len(coord)
            or len(locations) != 3*(columns+1) or len({round(p[1-axis], 8) for p in coord.values()}) != 1
            or any(abs(b - a - (series[-1]-series[0])/(len(series)-1)) > 1e-7
                   for series in (positions, heights) for a, b in zip(series, series[1:]))):
        raise ValueError(f"lintel {oid} needs a planar {columns} by 2 rectangular grid")
    stations = [tuple(locations[x, z] for z in heights) for x in positions]
    expected = {frozenset((*a[j:j+2], *b[j:j+2])) for a, b in zip(stations, stations[1:]) for j in (0, 1)}
    for cell in cells:
        corners = cell["nodes"]
        if (len(corners) != 4 or cell["category"] != "SHEAR WALL" or frozenset(corners) not in expected
                or any(all(u != v for u, v in zip(key(coord[a]), key(coord[b])))
                       for a, b in zip(corners, corners[1:]+corners[:1]))):
            raise ValueError(f"lintel {oid} has an invalid regular header cell")
        expected.remove(frozenset(corners))
    if expected:
        raise ValueError(f"lintel {oid} has incomplete header coverage")
    return stations


def _lintel_grade(data, model_dir):
    """Use Fe550 for the 4 m cases, including preview calls that have no model directory."""
    from components.model.common_sections import SCHEDULES, FRAMES, REBAR_MPA, REFERENCE_STUDY
    from components.model.outrigger_layout import CONFIG

    path = Path(model_dir) / CONFIG if model_dir is not None else None
    cfg = json.loads(path.read_bytes()) if path and path.is_file() else {}
    marked = cfg.get("member_scope", {}).get("study") in (*SCHEDULES, REFERENCE_STUDY)
    current = marked or any(f.get("properties", {}).get("section") in FRAMES["BEAM"]
                            for f in data.get("frames", ()))
    grade = float(os.environ.get("OPENSEES_LINTEL_FY_MPA", REBAR_MPA if current else FY_MPA_DEFAULT))
    if (marked and cfg.get("roof_trial", {}).get("reinforcement_trial_MPa") != REBAR_MPA
            or current and grade != REBAR_MPA):
        raise ValueError("The 4 m study requires Fe550 coupling reinforcement")
    return grade


def lintel_beam_hinge_plan(data, basis, with_demand=True, *, model_dir=None, limit_state=None,
                           support_case=None, mass_policy=None, demand_path=None):
    """Map each complete header to one demand. An elastic build never reads hinge demand.

    [REF components/sections/lintel_diagonal_design.py hinge_for_demand]
    """
    from components.sections.lintel_diagonal_design import hinge_for_demand
    by_id = lintel_objects()
    mapping = spandrel_bay_map()
    bay_to_spandrel = {bay: sp for sp, bay in mapping.items()}
    if len(bay_to_spandrel) != len(mapping) or set(bay_to_spandrel) != {o["bay"] for o in by_id.values()}:
        raise ValueError("Expected one spandrel per lintel bay")
    values, demand_source = {}, "NONE_ELASTIC_STAGE_NO_HINGE"
    if with_demand and model_dir:
        from components.model.common_sections import SCHEDULES, REFERENCE_STUDY
        from components.model.outrigger_layout import CONFIG
        config_path = Path(model_dir) / CONFIG
        if config_path.is_file() and json.loads(config_path.read_bytes()).get("member_scope", {}).get("study") in (*SCHEDULES, REFERENCE_STUDY):
            if not demand_path or not all("object" in r for r in json.loads(Path(demand_path).read_bytes())["lintels"]):
                raise ValueError("The 4 m study requires an explicit current OpenSees coupling demand file")
    if with_demand:
        path = Path(demand_path) if demand_path else _find(ETABS_DEMAND, "OPENSEES_LINTEL_DEMAND_JSON")
        demand = json.loads(path.read_text(encoding="utf-8-sig"))
        geo = demand["geometry"]
        values, demand_source = _demand_values(
            demand, by_id, bay_to_spandrel, basis=basis, model_dir=model_dir,
            limit_state=limit_state, support_case=support_case,
            mass_policy=mass_policy or os.environ.get("OPENSEES_SEISMIC_MASS_POLICY", "SOURCE_DISTRIBUTED").strip().upper())
        modal = any("object" in row for row in demand["lintels"])
        if modal and model_dir is None:
            raise ValueError("OpenSees lintel demand requires model_dir for model and configuration hashes")
        from components.model.input_identity import input_identity
        if modal and "input_identity" in demand:
            case = input_identity(data)
            if any(demand["input_identity"].get(k) != case[k] for k in
                   ("outrigger_storeys", "cap_truss_storeys", "n_storeys")):
                raise ValueError("Modal lintel demand storeys mismatch")
        if not modal:
            _require_etabs_case(demand, input_identity(data), model_dir)
            if demand.get("combination_review_required"):
                raise ValueError("ETABS combination review required before hinge sizing. "
                                 + demand.get("combination_review_reason", "Verify and regenerate the demand."))
        evidence = demand.get("nbc105_5_5_evidence", {})
        if not isinstance(evidence, dict) or set(evidence) - by_id.keys():
            raise ValueError("Expected §5.5 evidence keyed by registered lintel object")
        if evidence and not demand.get("model_data_sha256"):
            raise ValueError("Lintel §5.5 evidence needs the model data SHA-256")
        for row in evidence.values():
            if not isinstance(row, dict) or not isinstance(row.get("source"), str) or not row["source"].strip():
                raise ValueError("Lintel §5.5 evidence needs a source")
            stress = row.get("tau_ve_mpa")
            if stress is not None and (type(stress) not in (float, int) or not math.isfinite(stress) or stress < 0):
                raise ValueError("Earthquake stress tau_ve_mpa must be finite and nonnegative")
            if set(row) - {"source", "factored_vu_kN", "tau_ve_mpa", "diagonals"}:
                raise ValueError("Unexpected §5.5 evidence field")
    fy = _lintel_grade(data, model_dir)
    alpha = float(os.environ.get("OPENSEES_LINTEL_ALPHA_DEG", ALPHA_DEG_DEFAULT))
    shells = {}
    for s in data["shells"]:
        if str(s["object"]) in by_id:
            shells.setdefault(str(s["object"]), []).append(s)
    plan, cache = {}, {}
    for oid, obj in by_id.items():
        grid = data.get("regular_grid_m")
        found = len(shells.get(oid, []))
        # Without a regular grid the wall mesh (historical or wall_max_cell_size_m) sets the header:
        # 2 panels = legacy 2x1, 4 panels = 2x2 header verified below.
        count = (4 if tuple(grid[:2]) == (1., 1.) else 8) if grid else (4 if found == 4 else 2)
        header = bool(grid) or count == 4
        if oid not in shells or found != count:
            raise ValueError(f"lintel {oid} needs exactly {count} shell panels, found {found}")
        node_ids = [n for s in shells[oid] for n in s["nodes"]]
        shared = sorted({n for n in node_ids if node_ids.count(n) == 2})
        coord = {n: data["nodes"][str(n)] for n in set(node_ids)}
        xr = max(c[0] for c in coord.values()) - min(c[0] for c in coord.values())
        yr = max(c[1] for c in coord.values()) - min(c[1] for c in coord.values())
        ax = 0 if xr >= yr else 1
        smin = min(c[ax] for c in coord.values()); smax = max(c[ax] for c in coord.values())
        ends = {"L": [n for n, c in coord.items() if abs(c[ax] - smin) < 1e-6], "R": [n for n, c in coord.items() if abs(c[ax] - smax) < 1e-6]}
        if header:
            stations = _header_stations(oid, shells[oid], coord, ax, columns=count//2)
            if grid and count == 4 and abs(max(xr, yr) - 2.) > 1.e-7:
                raise ValueError(f"lintel {oid} requires a two-metre opening on the one-metre grid")
            shared = stations[len(stations)//2]
        elif len(shared) != 2 or any(len(v) != 2 for v in ends.values()):
            raise ValueError(f"lintel {oid}: unexpected 2x1 panel topology")
        zs = sorted(c[2] for c in coord.values())
        zb, zt = zs[0], zs[-1]
        def pick(group, z):
            return next(n for n in group if abs(coord[n][2] - z) < 1e-6)
        sp = bay_to_spandrel.get(obj["bay"])
        v = values.get(oid)
        prop = shells[oid][0]["properties"]
        if any(prop.get(k) != cell["properties"].get(k) for cell in shells[oid][1:]
               for k in ("thickness", "E", "nu", "material")):
            raise ValueError(f"lintel {oid} has inconsistent shell properties")
        h = review = None
        if with_demand:
            dimensions = dict(ln_m=smax - smin, depth_m=zt - zb, tw_m=prop["thickness"])
            for name, actual in dimensions.items():
                if name in geo and not math.isclose(geo[name], actual, abs_tol=1e-6):
                    raise ValueError(f"lintel {oid} demand geometry mismatch for {name}")
            row = evidence.get(oid, {})
            # Never reuse legacy ETABS tau_ve_mpa, which included gravity.
            tau = row.get("tau_ve_mpa")
            if tau is None and modal:
                tau = v / (1000. * prop["thickness"] * (zt - zb))
            key = (v, tau, prop["E"], prop["nu"], *dimensions.values())
            if key not in cache:
                cache[key] = hinge_for_demand(vu_kN=v, tau_ve_mpa=tau, fck_mpa=geo["fck_mpa"],
                                              fy_mpa=fy, alpha_deg=alpha, e_kpa=prop["E"],
                                              nu=prop["nu"], basis=basis, rigidity=hinge_stiffness_factor(), **dimensions)
            h = cache[key]
            review = nbc_lintel_review(h["design"], modal=modal, evidence=row, prop=prop,
                                        fck=geo["fck_mpa"], fy=fy, alpha=alpha, span=smax - smin, depth=zt - zb)
        plan[oid] = dict(
            object=oid, story=obj["story"], bay=obj["bay"], spandrel=sp, spandrel_bay_map="USER_CONFIRMED" if mapping == DEFAULT_SPANDREL_BAY else "OVERRIDE", axis=ax,
            left_bottom=pick(ends["L"], zb), left_top=pick(ends["L"], zt), right_bottom=pick(ends["R"], zb), right_top=pick(ends["R"], zt),
            mid_bottom=pick(shared, zb), mid_top=pick(shared, zt), s_left=smin, s_right=smax, z_bottom=zb, z_top=zt,
            ln_m=smax - smin, depth_m=zt - zb, tw_m=prop["thickness"], e_kpa=prop["E"], nu=prop["nu"], vu_kN=v,
            nbc105_5_5=review, vn_kN=h["design"]["vn_nominal_kN"] if h else None, backbone=h["backbone"] if h else None,
            k_beam_kN_per_m=h["k_beam_kN_per_m"] if h else None, basis=basis, fy_mpa=fy, alpha_deg=alpha, demand_source=demand_source,
            status="HINGE_CANDIDATE_NOT_ACCEPTANCE" if h else "ELASTIC_STAGE_BEAM_NO_HINGE_NOT_ACCEPTANCE")
        if header:
            plan[oid]["header_stations"] = stations
    return plan


def plan_lintel_top_edges(data, plan, fractions):
    """Attach interior stations only to physically coincident floor shell edges.

    [REF docs/source/components/model/lintel_beam_hinge.py.md native end cuts and top-edge transfer]
    """
    if (not isinstance(fractions, (list, tuple)) or len(fractions) < 2
            or any(type(f) not in (int, float) or not 0 < f < 1 or abs(f - .5) < 1e-6 for f in fractions)
            or sorted(set(fractions)) != list(fractions)):
        raise ValueError("Expected strictly increasing interior top-edge fractions away from the existing midspan link")
    nodes = data["nodes"]
    floors = {}
    for shell in data["shells"]:
        if shell["category"] == "FLOOR":
            corners = shell["nodes"]
            floors.setdefault(round(nodes[str(corners[0])][2], 6), []).append(shell)
    tolerance = 1e-6
    for oid, beam in plan.items():
        axis = beam["axis"]
        transverse = 1 - axis
        offset = nodes[str(beam["left_top"])][transverse]
        height = beam["z_top"]
        edges = []
        for shell in floors.get(round(height, 6), ()):
            corners = shell["nodes"]
            xyz = {node: nodes[str(node)] for node in corners}
            if any(abs(p[2] - height) > tolerance for p in xyz.values()):
                continue
            for i, a in enumerate(corners):
                b = corners[(i + 1) % len(corners)]
                if any(abs(xyz[node][transverse] - offset) > tolerance for node in (a, b)):
                    continue
                a, b = sorted((a, b), key=lambda node: xyz[node][axis])
                lo, hi = xyz[a][axis], xyz[b][axis]
                if hi <= beam["s_left"] or lo >= beam["s_right"]:
                    continue
                c = max(corners, key=lambda node: abs(xyz[node][transverse] - offset))
                triangle_height = abs(xyz[c][transverse] - offset)
                e = float(shell["properties"]["E"])
                if triangle_height > tolerance and hi - lo > tolerance and math.isfinite(e) and e > 0:
                    edges.append((triangle_height * (hi - lo) / 2, (a, b, c), lo, hi, e, str(shell["object"])))
        stations = []
        for fraction in fractions:
            position = beam["s_left"] + fraction * beam["ln_m"]
            if any(abs(nodes[str(row[2])][axis]-position) < tolerance
                   for row in beam.get("header_stations", ())):
                raise ValueError(f"Lintel {oid} already connects directly to the slab at {fraction:g}")
            hosts = [edge for edge in edges if edge[2] - tolerance <= position <= edge[3] + tolerance]
            if not hosts:
                raise ValueError(f"Lintel {oid}: no coincident floor shell edge at fraction {fraction:g}")
            area, triangle, lo, hi, e, floor = min(hosts, key=lambda edge: (-edge[0], edge[1]))
            right_weight = min(1., max(0., (position - lo) / (hi - lo)))
            stations.append(dict(fraction=fraction, position_m=position, host_nodes=triangle,
                                 weights=(1. - right_weight, right_weight, 0.), floor_object=floor,
                                 host_area_m2=area, host_e_kpa=e))
        beam["top_edge"] = stations


def rigid_link_section(tw_m, depth_m, factor=None):
    """Section of a lintel rigid link: factor x the lintel's gross section, so the link stays stiff relative to the beam
    it serves without the fixed 10 m2 / 10 m4 arm that put the link nodes ~4000 times stiffer than the adjacent shells.

    Returns area, torsion J, in-plane Iy (about local y of the vertical-link transformation) and out-of-plane Iz.
    [REF docs/validation/20261221_TBI_RIGID_LINK_STIFFNESS.md]
    """
    f = RIGID_LINK_SECTION_FACTOR if factor is None else float(factor)
    if not math.isfinite(f) or f <= 0:
        raise ValueError("Rigid-link section factor must be a finite positive number")
    iy = tw_m * depth_m ** 3 / 12.0
    iz = depth_m * tw_m ** 3 / 12.0
    return dict(area=f * tw_m * depth_m, j=f * (iy + iz), iy=f * iy, iz=f * iz)


def jamb_link(arm, lower, end_on_wall, connection=JAMB_CONNECTION):
    """Section and end release of one link between a beam end and the wall edge.

    The two links at a jamb run along the wall edge. Fixed at the wall and stiff in tension and
    compression, they form a column beside the wall over the beam depth: on their own, with no beam,
    they stiffen the pier and unload the panels next to the opening. Here they only pass the beam end
    forces: the end moment as a horizontal couple over the beam depth, and the end shear once.

    A beam end on a wall node, or tied to the wall edge at mid-depth, passes its shear there, so both
    links are free along the edge. Without either, the lower link takes the shear. Wall ends are pinned. ``RIGID_ARMS`` keeps the earlier
    links for comparison only.

    [REF PEER-TBI-v2.03 §4.2.1, p. 34; docs/validation/20261223_JAMB_LINK_LOAD_SHEDDING.md]
    """
    if connection == "RIGID_ARMS":
        return arm, (), "elasticBeamColumn rigid"
    if connection != JAMB_CONNECTION:
        raise ValueError(f"Unknown coupling-beam jamb connection {connection!r}")
    free = end_on_wall or not lower
    section = dict(arm, area=arm["area"] * JAMB_LINK_FREE_FACTOR, j=arm["j"] * JAMB_LINK_FREE_FACTOR) if free else arm
    wall_end = 1 if lower else 2
    return (section, ("-releasey", wall_end, "-releasez", wall_end),
            "elasticBeamColumn jamb link, wall end pinned" + (", free along the wall edge" if free else ""))


def _jamb_tie_nodes(data, plan, edges, present):
    """Four retained nodes for a tie at mid-height of each jamb edge: the edge, a pier node and a node off the wall.

    Only the edge nodes have a weight. The last two complete a tetrahedron: the three-node form without
    ``-rot`` drops global Z, so on a vertical edge it would send the whole shear to one node.
    Returns {edge: nodes} for the edges that have a pier panel and an off-plane node.

    [REF OpenSees SRC/element/CEqElement/ASDEmbeddedNodeElement.cpp TRI_3D_U, TET_3D_U]
    """
    import numpy as np
    xyz = {int(n): np.array(p, dtype=float) for n, p in data["nodes"].items()}
    tags = np.array(sorted({int(n) for s in data.get("shells", ()) for n in s["nodes"]} & present), dtype=int)
    if not len(tags):
        return {}
    points = np.array([xyz[n] for n in tags])
    panel = {}
    for shell in data["shells"]:
        if shell["category"] == "SHEAR WALL" and str(shell["object"]) not in plan and present.issuperset(shell["nodes"]):
            for a in shell["nodes"]:
                for b in shell["nodes"]:
                    if a != b and (a, b) in edges:
                        panel.setdefault((a, b), next(int(n) for n in shell["nodes"] if n not in (a, b)))
    found = {}
    for (bottom, top), third in panel.items():
        origin = xyz[bottom]
        normal = np.cross(xyz[top] - origin, xyz[third] - origin)
        distance = np.linalg.norm(points - origin, axis=1)
        offset = (points - origin) @ (normal / np.linalg.norm(normal))
        distance[np.abs(offset) < 0.1 * np.linalg.norm(xyz[top] - origin)] = np.inf
        best = int(np.argmin(distance))
        if np.isfinite(distance[best]):
            off = int(tags[best])
            found[bottom, top] = (bottom, top, third, off) if offset[best] > 0 else (bottom, top, off, third)
    return found


def build_lintel_beam_hinges(ops, data, plan, reserved_nodes=(), connection=JAMB_CONNECTION):
    """Create nodes, elements and materials in the open domain; returns {object id: [element tags]} and a label dict per element tag.

    New node tags start above the source nodes and above reserved_nodes, the tags another plan adds later.

    [REF components/sections/coupling_beam_hinge.py stiffness_factors and shear_hinge_backbone]
    """
    from components.sections import coupling_beam_hinge as H
    node_tags = [int(n) for n in data["nodes"]] + [int(g["master_tag"]) for g in data["diaphragms"]]
    next_node = max(node_tags + [int(n) for n in reserved_nodes]) + 1
    elem = ELEMENT_TAG_BASE; link = RIGID_LINK_TAG_BASE; tr = TRANSF_TAG_BASE; mat = MATERIAL_TAG_BASE
    element_map, labels, mats = {}, {}, {}
    ops.uniaxialMaterial("Elastic", mat, HINGE_RIGID_STIFFNESS); k_rigid = mat; mat += 1
    pinching = hinge_pinching()
    transf_h = {}
    # Nodes already held by the structure in the open domain (elements built before the lintels, or MP-constrained,
    # e.g. rigid-diaphragm slaves). Only there can a moment-rigid floor tie restrain the beam.
    held_nodes = {int(n) for t in ops.getEleTags() for n in ops.eleNodes(t)} | {int(n) for n in ops.getConstrainedNodes()}

    def hz(ax):
        nonlocal tr
        if ax not in transf_h:
            tr += 1; transf_h[ax] = tr
            ops.geomTransf("Linear", tr, 0.0, 0.0, 1.0)
        return transf_h[ax]
    transf_v = {}
    ties = {} if connection != JAMB_CONNECTION else _jamb_tie_nodes(data, plan, {
        (r[side + "_bottom"], r[side + "_top"]) for r in plan.values() if not r.get("header_stations") for side in ("left", "right")},
        {int(n) for n in ops.getNodeTags()})

    def vt(ax):
        nonlocal tr
        if ax not in transf_v:
            tr += 1; transf_v[ax] = tr
            ops.geomTransf("Linear", tr, 1.0 if ax == 0 else 0.0, 0.0 if ax == 0 else 1.0, 0.0)
        return transf_v[ax]
    for oid, r in plan.items():
        ax = r["axis"]; zmid = 0.5 * (r["z_bottom"] + r["z_top"])
        xyz = data["nodes"][str(r["left_bottom"])]
        def at(s):
            p = [xyz[0], xyz[1], zmid]; p[ax] = s; return p
        smid = 0.5 * (r["s_left"] + r["s_right"])
        stations = r.get("header_stations")
        if stations:
            # Reuse the full centre row. Only the second side of the shear
            # spring needs a duplicate node. The original nodal loads stay put.
            nl, m1, nr = (stations[j][1] for j in (0, len(stations)//2, -1))
            m2 = next_node
            next_node += 1
            ops.node(m2, *data["nodes"][str(m1)])
        else:
            nl, nr, m1, m2 = next_node, next_node + 1, next_node + 2, next_node + 3; next_node += 4
            ops.node(nl, *at(r["s_left"])); ops.node(nr, *at(r["s_right"])); ops.node(m1, *at(smid)); ops.node(m2, *at(smid))
        e, nu, tw, h, ln = r["e_kpa"], r["nu"], r["tw_m"], r["depth_m"], r["ln_m"]
        bf, sf = H.stiffness_factors(ln / h, r["basis"])
        g = e / (2 * (1 + nu)); area = tw * h
        iy = tw * h ** 3 / 12.0 * bf; iz = h * tw ** 3 / 12.0
        av = ((sf * e * area) if sf is not None else 5.0 / 6.0 * g * area) / g
        arm = rigid_link_section(tw, h)
        tags = []
        connections = [(nl, (r["left_bottom"], r["left_top"])), (nr, (r["right_bottom"], r["right_top"])),
                       (m1, (r["mid_top"],)), (m2, (r["mid_bottom"],))]
        interior = []
        if stations and len(stations) == 5:
            for bottom, center, top in (stations[1], stations[3]):
                connections.append((center, (bottom, top)))
                interior.append((data["nodes"][str(center)][ax], center))
        on_wall = {nl, nr} if stations else set()
        if not stations and connection == JAMB_CONNECTION:
            # Hold the beam end at mid-height of the pier panel edge, so the end shear goes half to each jamb
            # node and no stiff column is added.
            # [REF OpenSees ASDEmbeddedNodeElement; docs/validation/20261223_JAMB_LINK_LOAD_SHEDDING.md]
            for beam_node, side in ((nl, "left"), (nr, "right")):
                retained = ties.get((r[side + "_bottom"], r[side + "_top"]))
                if retained is None:
                    print(f"[COUPLING BEAMS] {oid} {side} jamb has no pier panel to tie to. "
                          "Its full shear goes to the lower jamb node.", flush=True)
                    continue
                link += 1; tags.append(link); on_wall.add(beam_node)
                ops.element("ASDEmbeddedNodeElement", link, beam_node, *retained[:3], str(retained[3]), "-K", RIGID_LINK_SECTION_FACTOR * e)
                if list(ops.eleNodes(link)) != [beam_node, *retained]:
                    raise RuntimeError(f"OpenSees did not build the jamb tie of coupling beam {oid} as planned.")
                labels[link] = dict(source_object=oid, category="LINTEL_JAMB_SHEAR_TIE", property="ASDEmbeddedNodeElement",
                                    nodes=[beam_node, *retained], lintel_beam_hinge=True)
        upper_xyz = {}
        for station in r.get("top_edge", ()):
            center, upper = next_node, next_node + 1
            next_node += 2
            position = station["position_m"]
            point = at(position)
            ops.node(center, *point)
            point[2] = r["z_top"]
            ops.node(upper, *point)
            upper_xyz[upper] = point
            interior.append((position, center))
            connections.append((center, (upper,)))
            link += 1
            tags.append(link)
            # Couple translations to the host slab without creating chained diaphragm MPCs.
            # See OpenSees ASDEmbeddedNode Element, embedding geometry for 3D shells.
            ops.element("ASDEmbeddedNodeElement", link, upper, *station["host_nodes"],
                        "-K", station["host_e_kpa"])
            labels[link] = dict(source_object=oid, category="LINTEL_TOP_EDGE_TRANSFER",
                                property="ASDEmbeddedNodeElement", nodes=[upper, *station["host_nodes"]],
                                station=station, lintel_beam_hinge=True)
        left = [nl] + [n for s, n in sorted(interior) if s < smid] + [m1]
        right = [m2] + [n for s, n in sorted(interior) if s > smid] + [nr]
        for a, b in (*zip(left, left[1:]), *zip(right, right[1:])):
            elem += 1; tags.append(elem)
            ops.element("ElasticTimoshenkoBeam", elem, a, b, e, g, area, 1.0e-3 * area, iy, iz, 5.0 / 6.0 * area, av, hz(ax))
            labels[elem] = dict(source_object=oid, category="LINTEL_BEAM", property="ElasticTimoshenkoBeam", nodes=[a, b], lintel_beam_hinge=True)
        bb = r["backbone"]
        if bb is None:      # elastic stage: no yielding, rigid mid-span shear spring; beam stiffness is the literature effective value
            mkey = None; mats[mkey] = k_rigid
        else:
            mkey = tuple(round(x, 9) for point in bb["points"] for x in point)
        if mkey not in mats:
            mats[mkey] = mat; mat += 1
            kind, arguments = H.hinge_material(bb["points"], pinching)
            ops.uniaxialMaterial(kind, mats[mkey], *arguments)
        elem += 1; tags.append(elem)
        ops.element("zeroLength", elem, m1, m2, "-mat", mats[mkey], k_rigid, k_rigid, k_rigid, k_rigid, k_rigid, "-dir", 3, 1, 2, 4, 5, 6)
        labels[elem] = dict(source_object=oid, category="LINTEL_SHEAR_HINGE", pinching=pinching if bb else None, property={"TESTED": "Pinching4 Naish2013 Table5, Koh2017 pinching", "NONE": "Hysteretic Naish2013 Table5", "D80_FIT": "Hysteretic Naish2013 Table5, D80-1.5 fit", "TRIAL": "Hysteretic Naish2013 Table5, illustrative pinching"}[pinching] if bb else "rigid elastic (elastic stage)", nodes=[m1, m2], vu_kN=r["vu_kN"], vn_kN=r["vn_kN"], status=r["status"], nbc105_5_5=r["nbc105_5_5"])
        for beam_node, pier_nodes in connections:
            for pn in pier_nodes:
                link += 1; tags.append(link)
                point = upper_xyz[pn] if pn in upper_xyz else data["nodes"][str(pn)]
                a, b = (pn, beam_node) if point[2] < zmid else (beam_node, pn)
                section, release, prop_text = arm, (), "elasticBeamColumn rigid"
                if beam_node in (nl, nr):
                    section, release, prop_text = jamb_link(arm, point[2] < zmid, beam_node in on_wall, connection)
                elif point[2] > zmid and int(pn) in held_nodes:
                    # A top node held by the floor (diaphragm slave or floor shell): mid_top, or the top of an
                    # interior grid station. A moment-rigid link (lever h/2) would let the diaphragm hold the
                    # section rotation there and remove the guided beam's mid-span inflection point (assembled V156:
                    # 2.6 times too stiff; synthetic 4x2 header: 3.8). Pin both ends in the wall plane (local y of vt)
                    # so the link carries vertical and out-of-plane slab forces only, not along-axis shear.
                    # [REF docs/validation/20261221_LINTEL_TBI_MIDSPAN_RESTRAINT_DIAGNOSIS.md]
                    release = ("-releasey", 3)
                    prop_text = "elasticBeamColumn rigid, in-plane moment released at both ends (floor tie)"
                ops.element("elasticBeamColumn", link, a, b, section["area"], e, g, section["j"], section["iy"], section["iz"], vt(ax), *release)
                labels[link] = dict(source_object=oid, category="LINTEL_RIGID_LINK", property=prop_text, nodes=[a, b],
                                    section=section, lintel_beam_hinge=True)
        element_map[oid] = tags
    return element_map, labels


class _Drawing:
    """Takes the place of OpenSees and keeps the nodes and elements of the coupling beams. Nothing is solved.

    [REF docs/source/components/model/lintel_beam_hinge.py.md]
    """

    def __init__(self, tags):
        self.tags, self.nodes, self.elements = [int(t) for t in tags], {}, {}

    def getNodeTags(self):
        return [*self.tags, *self.nodes]

    def getEleTags(self):
        return []

    getConstrainedNodes = getEleTags

    def eleNodes(self, tag):
        return self.elements[tag]

    def node(self, tag, *xyz):
        self.nodes[tag] = [float(v) for v in xyz]

    def element(self, kind, tag, *rest):
        count = 5 if kind == "ASDEmbeddedNodeElement" else 2
        self.elements[tag] = [int(n) for n in rest[:count]]

    def uniaxialMaterial(self, *_):
        return None

    geomTransf = uniaxialMaterial


def coupling_beam_parts(data, cfg, mode="elastic"):
    """Nodes and elements of the coupling beams of a linear model with their solver tags. None when shells model them.

    The mesh check, the exported scripts and both Studios use it, so they show the elements that are solved.
    [REF docs/source/components/model/lintel_beam_hinge.py.md]
    """
    basis = coupling_beam_basis(cfg, mode, data)
    if not basis:
        return None
    plan, drawing = lintel_beam_hinge_plan(data, basis, with_demand=False), _Drawing(data["nodes"])
    reserved = (cfg.get("elastic_wall_edge_plan") or {}).get("new_nodes", ())
    objects, labels = build_lintel_beam_hinges(drawing, data, plan, reserved_nodes=reserved)
    return dict(plan=plan, objects=objects, nodes=drawing.nodes, keeps_shell_tags=bool(cfg.get("elastic_wall_edge_plan")),
                elements=[dict(tag=tag, nodes=drawing.elements[tag], object=labels[tag]["source_object"],
                               category=labels[tag]["category"]) for tags in objects.values() for tag in tags])


def env_value_for_choice(choice):
    """GUI/config choice text -> OPENSEES_LINTEL_BEAM_HINGE value. "OFF" asks for shell panels, '' asks for nothing.

    [REF docs/source/components/model/lintel_beam_hinge.py.md]
    """
    text = str(choice or "").upper()
    if "COUPLING BEAM" not in text:
        return "OFF" if text.strip() else ""
    return "NAISH" if "NAISH" in text else "TBI"


def demand_json_for_choice(choice, model_dir, **context):
    """Select only an eligible result for the current model and analysis settings.

    [REF docs/source/components/model/lintel_beam_hinge.py.md]
    """
    if "OPENSEES" not in str(choice or "").upper():
        return ""
    path = Path(model_dir) / DEMAND_FILENAME
    if not path.is_file():
        raise FileNotFoundError(f"{path} missing. Analyze lintel Vu first or choose ETABS.")
    demand = json.loads(path.read_text(encoding="utf-8-sig"))
    validate_modal_demand(demand, model_dir=model_dir, **context)
    if not demand.get("lintels") or any("object" not in r for r in demand["lintels"]):
        raise ValueError("Expected OpenSees object demand rows")
    return str(path)


def preview_text(choice, model_script="", demand_choice="", *, expected_outrigger_storeys=None, **context):
    """Preview the selected model and source without changing the process environment.

    [REF docs/source/components/model/lintel_beam_hinge.py.md]
    """
    basis = env_value_for_choice(choice).replace("OFF", "")
    if not basis and not expected_outrigger_storeys:
        return "Shell panels selected. Nothing is converted."
    if not model_script or not Path(model_script).is_file():
        raise FileNotFoundError("Choose a model script first")
    folder = Path(model_script).resolve().parent
    from components.model.input_identity import input_identity, verify_expected_outrigger_storeys
    data = json.loads((folder / DATA_FILENAME).read_bytes())
    identity = verify_expected_outrigger_storeys(input_identity(data), expected_outrigger_storeys)
    if not basis:
        return identity["label"] + ". Shell panels selected. Nothing is converted."
    path = demand_json_for_choice(demand_choice, folder, basis=basis, **context)
    plan = lintel_beam_hinge_plan(
        data, basis, demand_path=path or _find(ETABS_DEMAND), model_dir=folder,
        limit_state=context.get("limit_state"), support_case=context.get("support_case"),
        mass_policy=context.get("mass_policy"))
    vu = [r["vu_kN"] for r in plan.values()]
    first = next(iter(plan.values()))
    reviews = [r["nbc105_5_5"] for r in plan.values()]
    triggered = sum(r["diagonals_required"] is True for r in reviews)
    unknown = sum(r["diagonals_required"] is None for r in reviews)
    missing_vu = sum(r["factored_vu_kN"] is None for r in reviews)
    failed = sum(bool(r["violations"]) for r in reviews)
    return (f"Outrigger {identity['outrigger_storeys']}, cap {identity['cap_truss_storeys']} of {identity['n_storeys']}.\n"
            f"{sum(2*(len(r['header_stations'])-1) if 'header_stations' in r else 2 for r in plan.values())} shell panels replaced by {len(plan)} coupling beams "
            "(two halves and one mid-span shear hinge each).\n"
            f"{basis} stiffness. Vu spans {min(vu):.1f} to {max(vu):.1f} kN "
            f"from {first['demand_source']}.\nVn = Vu/0.87, fy {first['fy_mpa']:.0f} MPa. "
            f"\nNBC 105 Annex A §5.5 screen with assumed fck {reviews[0]['assumed_fck_mpa']:g} MPa. "
            f"{triggered} above the stress threshold, {unknown} unknown. "
            f"Missing factored shear in {missing_vu} beams. Detailing discrepancies in {failed} beams. "
            "Candidate only. Engineering acceptance pending.")
