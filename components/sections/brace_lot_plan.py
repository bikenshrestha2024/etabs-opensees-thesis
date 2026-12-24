"""Three-lot brace plan: conventional braces, FVD and BRB, bound to the override schema.

Roles come from the exported topology (a brace with one end on a core-wall joint is a conventional outrigger CO; a brace
between perimeter-column joints is a belt truss BT; cap truss CT uses brace geometry within the roof storey). Devices replace only the CO diagonals; BT and CT stay elastic conventional braces so the belt and
cap trusses keep distributing the outrigger force to the columns. This follows the damped-outrigger practice of L001, L056,
L116 and L042 and is a modelling ruling, not a measured result. Every device value comes from a declared literature
procedure or is named as a pending native input; nothing is invented. A solver run of any lot is not engineering acceptance.
[REF L001 Smith and Willford 2007; L012 Guerrero 2025 Tables 2, 4, 5; L042 Systematic outrigger review; L056 Lin 2018;
L115; L116 Tan 2014; L158; Malik 2023 keys malik2023.eta_opt.*; docs/source/components/sections/brace_lot_plan.py.md]
"""
from __future__ import annotations

import json
from pathlib import Path

from . import verified_source_values as _v
from .damped_outrigger_analysis import fvd_setup_from_literature
from .literature_parameter_sets import guerrero2025_brb_steel02
from .mapping_audit import DEVICE_INPUTS

LOT_FILES = (("CONVENTIONAL", "lot1_conventional.json"), ("FVD", "lot2_fvd.json"), ("BRB", "lot3_brb.json"))
DEVICE_ROLES = ("CO",)
PERIPHERY_LOT = ("FVD_PERIPHERY", "lot4_fvd_periphery.json")  # optional fourth lot: FVD on the CO diagonals and the BT periphery braces
PERIPHERY_ROLES = ("CO", "BT")
_TARGETS = {"FVD": "FVD_MAXWELL", "BRB": "BRB_STEEL02"}
STATUS = "CANDIDATE; not calibrated; physical-weight review and native inputs pending"


def classify_brace_roles(connectivity: dict) -> dict:
    """{etabs_object: {role, storey, z_mid_m}} for every BRACE of an exported ``OpenSees_Element_Connectivity.json``. [REF docs/source/components/sections/brace_lot_plan.py.md]"""
    nodes = {str(n["opensees_node_tag"]): n["coordinates_m"] for n in connectivity["node_map"]}
    elements = connectivity["elements"]
    model = dict(nodes=nodes, frames=[], shells=[])
    storeys = {}
    for element in elements:
        category = element["category"]
        if category not in ("COLUMN", "BRACE", "SHEAR WALL", "FLOOR"):
            continue
        obj = element["etabs_object"]
        member = dict(object=obj, category=category, nodes=element["node_tags"])
        key = "frames" if category in ("COLUMN", "BRACE") else "shells"
        model[key].append(member)
        if category == "BRACE":
            storeys[obj] = element["storey_number"]
    if not storeys:
        raise ValueError("The connectivity export contains no BRACE element.")
    return {obj: dict(role, storey=storeys[obj]) for obj, role in classify_model_brace_roles(model).items()}


def brace_ids_by_level(model: dict) -> dict:
    """{mean brace elevation m: {brace objects}} from ``OpenSees_Complete_Model_Data_V118.json``. [REF docs/source/components/sections/brace_lot_plan.py.md]"""
    nodes = model["nodes"]
    levels = {}
    for f in model["frames"]:
        if f["category"] == "BRACE":
            z = round(sum(nodes[str(t)][2] for t in f["nodes"]) / len(f["nodes"]), 3)
            levels.setdefault(z, set()).add(f["object"])
    return dict(sorted(levels.items()))


def _roof_band(model):
    from components.model.input_identity import storey_elevations

    levels = storey_elevations(model)
    if len(levels) < 2:
        return None
    roof = levels[-1]
    # A partial brace inventory cannot establish the roof. When the model
    # has no columns, require a diaphragm or primary shell at that elevation.
    if not any(f["category"] == "COLUMN" for f in model["frames"]):
        roof_elevations = {round(float(g["master_xyz"][2]), 3) for g in model.get("diaphragms", ())}
        roof_elevations.update(round(float(model["nodes"][str(tag)][2]), 3)
                               for shell in model.get("shells", ())
                               if shell["category"] in ("FLOOR", "SHEAR WALL") for tag in shell["nodes"])
        if roof not in roof_elevations:
            return None
    return levels[-2], roof


def classify_model_brace_roles(model: dict) -> dict:
    """Classify braces using the roof geometry and wall-joint connectivity.

    [REF docs/source/components/sections/brace_lot_plan.py.md]
    """
    wall = {tag for shell in model.get("shells", ()) if shell["category"] == "SHEAR WALL" for tag in shell["nodes"]}
    band = _roof_band(model)
    roles = {}
    for frame in model["frames"]:
        if frame["category"] != "BRACE":
            continue
        tags = frame["nodes"]
        raw_z = [float(model["nodes"][str(tag)][2]) for tag in tags]
        elevations = [round(z, 3) for z in raw_z]
        z_mid = round(sum(raw_z) / len(raw_z), 3)
        at_cap = (band is not None and band[0] < z_mid <= band[1]
                  and min(elevations) >= band[0] and max(elevations) == band[1])
        role = "CT" if at_cap else ("CO" if any(tag in wall for tag in tags) else "BT")
        roles[frame["object"]] = dict(role=role, storey=None, z_mid_m=z_mid)
    return roles


def etabs_workbook_brace_ids(path) -> dict:
    """{Story name: {unique brace names}} from the 'Brace Object Connectivity' table of an ETABS table export. [REF docs/source/components/sections/brace_lot_plan.py.md]"""
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True)
    out = {}
    for row in list(wb["Brace Object Connectivity"].iter_rows(values_only=True))[3:]:
        if row and row[0]:
            out.setdefault(str(row[1]), set()).add(str(row[0]))
    return out


def verify_brace_source(model: dict, workbook_ids: dict) -> dict:
    """Does the converted model carry exactly the brace objects, grouped by level, of the supplied ETABS workbook? [REF docs/source/components/sections/brace_lot_plan.py.md]"""
    levels = list(brace_ids_by_level(model).values())
    want = list(workbook_ids.values())
    model_ids = set().union(*levels) if levels else set()
    want_ids = set().union(*want) if want else set()
    same_groups = sorted(map(sorted, levels)) == sorted(map(sorted, want))
    return dict(matches=same_groups, missing_in_model=sorted(want_ids - model_ids), extra_in_model=sorted(model_ids - want_ids),
                model_level_counts=[len(v) for v in levels], workbook_stories={k: len(v) for k, v in workbook_ids.items()})


def placement_check(*, z_mid_m: float, height_m: float) -> dict:
    """Compare the outrigger level eta = z/H with the optimum ranges published for damped and conventional outriggers. [REF L017 Malik 2023, doi:10.1002/tal.2003]"""
    if not (height_m > 0 and 0 <= z_mid_m <= height_m):
        raise ValueError("Need 0 <= z_mid_m <= height_m and height_m > 0.")
    eta = z_mid_m / height_m
    dmp = (_v.value("malik2023.eta_opt.min"), _v.value("malik2023.eta_opt.max"))
    con = (_v.value("malik2023.eta_opt_conventional.min"), _v.value("malik2023.eta_opt_conventional.max"))
    return dict(eta=eta, damped_range=dmp, conventional_range=con,
                inside_damped_range=dmp[0] <= eta <= dmp[1], inside_conventional_range=con[0] <= eta <= con[1])


def published_range_check(*, eta: float, n_storeys: int) -> dict:
    """Compare eta = z/H with the storey-dependent optimum ranges of the L042 review Table 6 (ref. [14]: 20, 25, 30 and 35 storeys).

    SECONDARY_REVIEW_SUMMARY: L042 quotes these ranges from another study that was not re-read, for an elastic outrigger
    (drift criterion and fundamental-period criterion). They are context for a storey-position study, not an NBC 105:2025
    requirement and not a nonlinear time-history optimum. Returns ``{}`` when no printed range exists for ``n_storeys``.
    [REF L042 Alhaddad 2020 Table 6; keys alhaddad2020.t6.r5..r8 (drift) and r11..r14 (period)]"""
    rows = {35: (5, 11), 30: (6, 12), 25: (7, 13), 20: (8, 14)}
    if n_storeys not in rows:
        return {}
    out = {"basis": "SECONDARY_REVIEW_SUMMARY L042 Table 6 ref. [14], %d storeys" % n_storeys}
    for name, r in zip(("drift", "fundamental_period"), rows[n_storeys]):
        lo, hi = _v.value(f"alhaddad2020.t6.r{r}.x1_over_H.lo"), _v.value(f"alhaddad2020.t6.r{r}.x1_over_H.hi")
        out[name] = dict(range=(lo, hi), inside=lo <= eta <= hi)
    return out


def outrigger_level_summary(connectivity: dict) -> dict:
    """Outrigger geometry read only from the supplied ``OpenSees_Element_Connectivity.json`` (no storey number is fixed in code).

    Returns the building height H (highest node), every braced level with its storey number, mean brace elevation, eta = z/H and
    role counts (CO, BT, CT), and ``outrigger_levels``: the braced levels that carry at least one CO diagonal, each with the
    ``placement_check`` against the published optimum ranges. A different ETABS file (outrigger at storey 3, 13, 23 or any other)
    therefore needs no code change; the thesis building uses the mid-height outrigger at storey 13 of 25 when that file is supplied.
    [REF L017 Malik 2023, doi:10.1002/tal.2003 via placement_check; docs/source/components/sections/brace_lot_plan.py.md]"""
    roles = classify_brace_roles(connectivity)
    height = max(n["coordinates_m"][2] for n in connectivity["node_map"])
    n_storeys = max(e["storey_number"] for e in connectivity["elements"] if "storey_number" in e)
    levels = {}
    for obj, r in roles.items():
        lv = levels.setdefault(r["storey"], dict(storey=r["storey"], z_mid_m_values=[], roles={"CO": 0, "BT": 0, "CT": 0}))
        lv["z_mid_m_values"].append(r["z_mid_m"])
        lv["roles"][r["role"]] += 1
    out = []
    for storey in sorted(levels):
        lv = levels[storey]
        z = sum(lv["z_mid_m_values"]) / len(lv["z_mid_m_values"])
        out.append(dict(storey=storey, z_mid_m=z, eta=z / height, roles=lv["roles"]))
    outrigger = []
    for lv in out:
        if lv["roles"]["CO"]:
            outrigger.append(dict(lv, placement=placement_check(z_mid_m=lv["z_mid_m"], height_m=height),
                                  published_ranges=published_range_check(eta=lv["eta"], n_storeys=n_storeys)))
    return dict(height_m=height, n_storeys=n_storeys, braced_levels=out, outrigger_levels=outrigger,
                source_edb=connectivity.get("source_edb"))


def _fvd_parameters(fvd_inputs):
    if not fvd_inputs:
        return {}
    kw = fvd_setup_from_literature(**fvd_inputs)["material_kwargs"]
    return dict(K=kw["K"], Cd=kw["Cd"], alpha=kw["alpha"])


def _brb_parameters(brb_inputs):
    s = guerrero2025_brb_steel02()["steel02"]
    p = {k: s[k] for k in ("b", "R0", "cR1", "cR2", "a1", "a2", "a3", "a4")}
    p.update(Fy=s["Fy"] * 1000.0, E0=s["E0"] * 1000.0)  # MPa to kN/m2, the unit the device builder declares
    p.update(brb_inputs or {})
    return p


def build_lot_scenarios(roles: dict, *, fvd_inputs: dict | None = None, brb_inputs: dict | None = None) -> dict:
    """Three override scenarios (CONVENTIONAL, FVD, BRB). All inactive: activation needs a human weight review and native inputs. [REF docs/source/components/sections/brace_lot_plan.py.md]"""
    co = sorted(o for o, r in roles.items() if r["role"] in DEVICE_ROLES)
    if not co:
        raise ValueError("No conventional outrigger diagonal was classified, so no device placement exists.")
    lots = {"CONVENTIONAL": dict(schema_version=125, active=False, assignments={}, lot="CONVENTIONAL",
                                 note="Source braces kept elastic (full conventional brace set).")}
    cites = {"FVD": "L116 Tan 2014 Cd; L115 alpha bracket; L158 series damper-brace K",
             "BRB": "L012 Guerrero 2025 Steel02 shape parameters (reference only until project-calibrated)"}
    params = {"FVD": _fvd_parameters(fvd_inputs), "BRB": _brb_parameters(brb_inputs)}
    for lot in ("FVD", "BRB"):
        assignments = {f"FRAME:{o}": dict(target=_TARGETS[lot], parameters=dict(params[lot], weight_reviewed=False),
                                          citation=cites[lot], status=STATUS, study_role="CO") for o in co}
        lots[lot] = dict(schema_version=125, active=False, assignments=assignments, lot=lot,
                         note=f"{lot} replaces the {len(co)} conventional-outrigger diagonals; belt and cap trusses stay elastic.")
    return lots


def build_periphery_fvd_lot(roles: dict, *, fvd_inputs: dict | None = None) -> dict:
    """Optional lot 4: FVD on the CO diagonals and on the BT periphery braces; the cap truss CT stays elastic. Inactive.

    The owner asked for the periphery-connecting braces of the conventional outrigger to become FVD. This is a study variant beside
    lot 2, not a replacement: L172 (Morales-Beltran 2018) warns that a fixed outrigger below a damped one lowers the damping, so the
    comparison against lot 2 is the evidence. Only ``fvd_inputs`` the caller supplies are written; the Tan 2014 sizing covers the
    core-outrigger diagonals, so BT braces carry no K, Cd or alpha until they are screened. [REF L172; L116 Tan 2014; L158]
    """
    chosen = sorted(o for o, r in roles.items() if r["role"] in PERIPHERY_ROLES)
    if not any(roles[o]["role"] == "BT" for o in chosen):
        raise ValueError("No belt-truss periphery brace was classified, so the periphery lot has nothing to add to lot 2.")
    params = _fvd_parameters(fvd_inputs)
    cite = "L116 Tan 2014 Cd; L115 alpha bracket; L158 series damper-brace K; L172 placement caution"
    assignments = {f"FRAME:{o}": dict(target=_TARGETS["FVD"], parameters=dict(params, weight_reviewed=False), citation=cite,
                                      status=STATUS, study_role=roles[o]["role"]) for o in chosen}
    n_bt = sum(1 for o in chosen if roles[o]["role"] == "BT")
    return dict(schema_version=125, active=False, assignments=assignments, lot=PERIPHERY_LOT[0],
                note=f"FVD replaces {len(chosen) - n_bt} CO diagonals and {n_bt} BT periphery braces; cap truss stays elastic. "
                     "BT sizing pending its own screening; owner-requested variant of lot 2.")


def readiness(lots: dict) -> dict:
    """Per lot: ready flag and the device inputs still missing, using the same keys the activation gate requires. [REF docs/source/components/sections/brace_lot_plan.py.md]"""
    out = {}
    for name, scenario in lots.items():
        missing, reviewed = set(), True
        for sel in scenario["assignments"].values():
            p = sel.get("parameters", {})
            missing.update(k for k in DEVICE_INPUTS[sel["target"]] if k not in p)
            reviewed = reviewed and p.get("weight_reviewed") is True
        out[name] = dict(ready=not missing and reviewed, missing=sorted(missing), weight_reviewed=reviewed)
    return out


def write_lot_scenarios(lots: dict, folder) -> list:
    """Write the three scenario files; copy one over ``OpenSees_Element_Overrides_V125.json`` of a run folder to select that lot. [REF docs/source/components/sections/brace_lot_plan.py.md]"""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, filename in LOT_FILES + (PERIPHERY_LOT,) * (PERIPHERY_LOT[0] in lots):
        path = folder / filename
        path.write_text(json.dumps(lots[name], indent=2), encoding="utf-8")
        paths.append(path)
    return paths
