"""Write the installed OpenSees Studio handoff from a verified thesis assembly.

[REF docs/source/components/ui/opensees_studio_project.py.md]
"""
from __future__ import annotations

import json
import math
from hashlib import sha256
from uuid import uuid4

from components.shared.shell_actions import FLOOR_SHELL
from components.ui import etabs_grid_display, opensees_studio_cases

from components.inputs.output_contract import atomic_json, safe_component, stage_new_report_bundle
from components.inputs.output_layout import export_root_for
from components.model.support_case_contract import PROJECT_PRIMARY_32, select_support_case
from components.nonlinear_time_history import wall_steel_plates
from components.nonlinear_time_history.material_source_sets import SINGLE_SOURCE_BASIS, peer_single_source
from components.sections import definitions, devices
from components.sections.literature_parameter_sets import guerrero2025_brb_steel02
from components.sections.verified_source_values import damping_coefficient
from components.ui.opensees_studio_inputs import studio_input_fields
from components.ui.opensees_studio_view import _FIRST_ELEMENT_TAG, _MASTER_RESTRAINTS
from components.validation import material_catalog


_PEER_CITATION = (
    "Kolozvari, Orakcal and Wallace (2015), Shear-Flexure Interaction Modeling for Reinforced Concrete "
    "Structural Walls and Columns under Reversed Cyclic Loading, PEER Report 2015/12, Appendix B.3, pp. 90–91"
)
_BRB_CITATION = (
    "Guerrero Bobadilla et al. (2025), Cumulative ductility and fatigue life of Buckling-Restrained "
    "Braces under severe seismic loading conditions: An experimental study, Table 5, p. 5"
)
_BRB_SOURCE = "https://doi.org/10.1016/j.soildyn.2025.109700"


def _number(value, label, *, positive=False):
    if (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
            or (positive and value <= 0)):
        raise ValueError(f"Saved assembly has an invalid {label}: {value!r}")
    return float(value)


def _coupling_beams(case):
    """Coupling beams of this case as Studio parts, or None. The spring at midspan is rigid here, so both halves share one node.

    [REF docs/source/components/ui/opensees_studio_project.py.md]
    """
    from components.model.lintel_beam_hinge import coupling_beam_parts, rigid_link_section
    from components.sections.coupling_beam_hinge import stiffness_factors

    path = getattr(case, "config_path", None)
    parts = coupling_beam_parts(case.payload, json.loads(path.read_bytes())) if path else None
    if parts is None:
        return None
    joined = dict(e["nodes"][::-1] for e in parts["elements"] if e["category"] == "LINTEL_SHEAR_HINGE")
    rows = []
    for part in parts["elements"]:
        if part["category"] not in ("LINTEL_BEAM", "LINTEL_RIGID_LINK"):
            continue
        beam = parts["plan"][part["object"]]
        width, depth, along = beam["tw_m"], beam["depth_m"], [float(beam["axis"] == k) for k in range(3)]
        if part["category"] == "LINTEL_BEAM":
            factor = stiffness_factors(beam["ln_m"] / depth, beam["basis"])[0]
            section = dict(name=f"Coupling beam {width * 1000:g} x {depth * 1000:g}", A=width * depth, Iy=width * depth ** 3 / 12 * factor,
                           Iz=depth * width ** 3 / 12, J=1e-3 * width * depth, b=width, h=depth)
            group, vecxz = "COUPLING BEAM", [0., 0., 1.]
        else:
            link = rigid_link_section(width, depth)
            section = dict(name="Coupling beam link", A=link["area"], Iy=link["iy"], Iz=link["iz"], J=link["j"], b=width, h=depth)
            group, vecxz = "COUPLING BEAM LINK", along
        rows.append(dict(tag=part["tag"], object=part["object"], group=group, vecxz=vecxz, section=section,
                         nodes=[joined.get(n, n) for n in part["nodes"]]))
    return dict(objects=set(parts["plan"]), nodes={n: xyz for n, xyz in parts["nodes"].items() if n not in joined}, elements=rows)


def _review_model(case, peer, brb, beams=True):
    from components.model.load_and_diaphragm_audit import rigid_floor_check
    payload = case.payload
    floor_plan = rigid_floor_check(payload)
    source_supports = payload["supports"]
    # This is the established project signature. Keep other saved exports on their own support basis.
    if len(source_supports) == 76 and all(str(tag) in source_supports for tag in PROJECT_PRIMARY_32):
        support_case = select_support_case(payload, None, "PHYSICAL_32")
        supports = support_case["supports"]
        excluded = support_case["excluded_mesh_point_tags"]
        support_basis = support_case["purpose"]
    else:
        supports, excluded, support_basis = source_supports, [], "SAVED_ASSEMBLY_RESTRAINTS"

    def node(tag, xyz, restraint):
        return dict(tag=int(tag), **dict(zip("xyz", (coord * 1000.0 for coord in xyz))),
                    support=[bool(flag) for flag in restraint])

    nodes = [node(tag, point, supports.get(tag, [0] * 6)) for tag, point in payload["nodes"].items()]
    beams = _coupling_beams(case) if beams else None
    if beams:
        nodes += [node(tag, point, [0] * 6) for tag, point in beams["nodes"].items()]
    constraints = []
    for index, diaphragm in enumerate(payload.get("diaphragms", ()), 1):
        tag = int(diaphragm["master_tag"])
        nodes.append(node(tag, diaphragm["master_xyz"], _MASTER_RESTRAINTS))
        constraints.append(dict(tag=index, kind="rigid_diaphragm", master=tag,
                                slaves=[int(n) for n in diaphragm["slave_node_tags"]], perp=3))

    frame = peer["frame_section"]
    wall = peer["wall_concrete"]
    braces = {f["properties"]["E"] for f in payload["frames"] if f["category"] == "BRACE" and f["properties"].get("E")}
    brace_modulus = braces.pop() / 1e6 if len(braces) == 1 else brb["E0"] / 1000          # the saved model decides, in kN/mm2
    materials = [
        dict(tag=1, kind="Elastic", category="Concrete", name="PEER B.3 - frame Concrete01 initial tangent",
             E=-2 * frame["cover_fc_mpa"] / frame["cover_epsc0"] / 1000, nu=.20, rho=0),
        dict(tag=2, kind="Elastic", category="Concrete", name="PEER B.3 - shell review, ConcreteCM web tangent",
             E=wall["Ec"] / 1000, nu=.20, rho=0),
        dict(tag=3, kind="Elastic", category="Steel", name=f"Steel braces - {brace_modulus:g} GPa",
             E=brace_modulus, nu=.30, rho=0),
        dict(tag=4, kind="Steel02", category="Steel", name="PEER B.3 - reinforcing steel reference",
             E=frame["E0_mpa"] / 1000, fy=frame["fy_rebar_mpa"] / 1000, b=frame["steel_b"], nu=.30, rho=0),
        dict(tag=5, kind="Steel02", category="Steel", name="Guerrero 2025 Table 5 - BRB core reference",
             E=brb["E0"] / 1000, fy=brb["Fy"] / 1000, b=brb["b"], nu=.30, rho=0),
    ]
    plated = [(i, s) for i, s in enumerate(payload["shells"]) if s["properties"].get(wall_steel_plates.PROPERTY)]
    if plated:                                                      # tag 6 belongs to the portable file
        materials.append(dict(tag=7, kind="Elastic", category="Steel", name=f"Steel plates in the walls - fy {wall_steel_plates.FY:g} MPa",
                              E=wall_steel_plates.E / 1e6, nu=wall_steel_plates.POISSON, rho=0))
    sections = {}
    elements, assignments, number = [], [], _FIRST_ELEMENT_TAG - 1

    def add(element, owner, role):
        elements.append(element)
        assignments.append(dict(studio_element=element["tag"], source_object=owner, source_role=role,
                                studio_material=element["mat"], studio_section=element["sec"],
                                studio_kind=element["kind"]))

    def shell_section(material, mm, name):
        return sections.setdefault(("plate", material, mm), dict(tag=len(sections) + 1, name=name, shape="Custom", catalog="Custom", h=mm, t=mm))["tag"]

    for family in ("frames", "shells"):
        for record in payload[family]:
            number += 1
            if beams and family == "shells" and str(record.get("object", "")) in beams["objects"]:
                continue
            p = record["properties"]
            role = record["category"]
            owner = str(record.get("object", ""))
            tag = number
            material = 3 if role == "BRACE" else 2 if family == "shells" else 1
            element = dict(tag=tag, nodes=[int(n) for n in record["nodes"]], mat=material, group=role)
            if family == "frames":
                name = str(p.get("section") or role)
                area, iy, iz, torsion = (_number(p.get(k), f"{name} {k}", positive=True) for k in ("A", "Iy", "Iz", "J"))
                width = _number(record.get("physical_width_m") or 0.0, f"{name} width") * 1000
                depth = _number(record.get("physical_depth_m") or 0.0, f"{name} depth") * 1000
                section_key = (name, area, iy, iz, torsion, width, depth)
                section = sections.get(section_key)
                if section is None:
                    section = dict(tag=len(sections) + 1, name=name, shape="Custom", catalog="Custom",
                                   A=area * 1e6, Iy=iy * 1e12, Iz=iz * 1e12, J=torsion * 1e12,
                                   b=width, h=depth)
                    sections[section_key] = section
                element.update(kind="truss" if record.get("hinged_brace") else "beam", sec=section["tag"])
                if element["kind"] == "beam" and record.get("basis"):
                    element["vecxz"] = record["basis"][2]
            else:
                thickness = _number(p.get("thickness"), f"{role} {owner} thickness", positive=True)
                # Studio validates sec on shells, then builds PlateFiber from
                # the element material and thickness. Keep the two in sync.
                # The plate of a wall is a shell of its own, so the wall shell gets the concrete beside it.
                mm = round(wall_steel_plates.concrete_only(thickness * 1000.0, p.get(wall_steel_plates.PROPERTY, 0.) * 1000.0)[0], 6)
                element.update(kind="shell", sec=shell_section(material, mm, f"Shell {mm:g} mm"), thickness=mm,
                               shell_type=FLOOR_SHELL if role == "FLOOR" else "ShellMITC4")
            add(element, owner, role)
    for index, shell in plated:                                         # on the nodes of the wall, with the tags of the solver
        mm = round(shell["properties"][wall_steel_plates.PROPERTY] * 1000., 6)
        add(dict(tag=wall_steel_plates.TAG_BASE + index, nodes=[int(n) for n in shell["nodes"]], mat=7, group=wall_steel_plates.GROUP, kind="shell",
                 sec=shell_section(7, mm, f"Steel plate {mm:g} mm"), shell_type="ShellMITC4", thickness=mm), str(shell["object"]), wall_steel_plates.GROUP)
    for row in beams["elements"] if beams else ():
        section = row["section"]
        if section["name"] not in sections:
            sections[section["name"]] = dict(
                tag=len(sections) + 1, name=section["name"], shape="Custom", catalog="Custom", A=section["A"] * 1e6,
                **{k: section[k] * 1e12 for k in ("Iy", "Iz", "J")}, b=section["b"] * 1000, h=section["h"] * 1000)
        add(dict(tag=row["tag"], nodes=row["nodes"], mat=1, group=row["group"], kind="beam",
                 sec=sections[section["name"]]["tag"], vecxz=row["vecxz"]), row["object"], row["group"])

    project = dict(format="OpenSeesStudio", version=1, units="kN-mm-t",
                   title=f"Thesis literature materials - {case.model_sha256[:12]}",
                   nodes=nodes, elements=elements, materials=materials,
                   sections=list(sections.values()), constraints=constraints,
                   elem_loads=[],
                   settings={"mass_from_density": False})
    evidence = dict(model_sha256=case.model_sha256, studio_units="kN, mm, tonne, s",
                    rigid_floor_plan=floor_plan, regular_grid_m=payload.get("regular_grid_m"),
                    scope="MATERIAL_AND_GEOMETRY_REVIEW_COPY",
                    material_basis=SINGLE_SOURCE_BASIS,
                    studio_material_sources=[
                        dict(tags=[1, 2, 4], citation=_PEER_CITATION, source=peer["source"],
                             application="Frame and shell review tangents; unassigned rebar preview"),
                        dict(tags=[3], citation=_BRB_CITATION, source=_BRB_SOURCE,
                             application="Profiles column: elastic modulus for conventional steel"),
                        dict(tags=[5], citation=_BRB_CITATION, source=_BRB_SOURCE,
                             application="BRB column: unassigned core material preview"),
                    ],
                    studio_material_assumptions=["Isotropic Poisson ratios 0.20 (concrete), 0.30 (steel)",
                                                 "Density set to zero in this review copy"],
                    support_basis=support_basis, physical_support_tags=sorted(map(int, supports)),
                    omitted_source_wall_mesh_restraint_tags=excluded,
                    unrepresented=["native mesh edge transfer", "full member release and stiffness model",
                                   "seismic mass", "reinforced member fiber assignments",
                                   "nonlinear wall assembly", "BRB assemblies",
                                   *(["coupling beam shear stiffness 0.4 EcAg and end ties"] if beams else [])],
                    element_assignments=assignments)
    return project, evidence


def _material_commands(evidence, peer, brb):
    from types import SimpleNamespace

    lines = []

    def record(name):
        def command(*args):
            lines.append(f"ops.{name}{args!r}")
        return command

    ops = SimpleNamespace(**{name: record(name) for name in ("uniaxialMaterial", "section", "patch", "fiber")})
    lines.append(f"# {_PEER_CITATION}. Exploratory RC frame transfer with existing reinforcement templates.")
    template_rows = []
    for key in definitions.RC_SECTION_CONFIG:
        section = definitions._define_rc(ops, key, material_parameters=peer["frame_section"])
        template_rows.append(dict(profile=key, **section))
    evidence["fiber_templates"] = template_rows
    evidence["fiber_template_basis"] = (
        "Exploratory PEER frame material transfer. Existing assumed bar layouts and IS 456 torsion modulus "
        "estimate. Cover and core use the same unconfined transfer."
    )

    wall_entry = next(entry for entry in material_catalog.profiles() if entry["id"] == "PEER_Web_ESFI_Patch")
    wall = material_catalog.read_profile(wall_entry)
    lines.extend(("", f"# {_PEER_CITATION}. Wall web reference.",
                  material_catalog.commands(wall, 960001), "", f"# {_BRB_CITATION}"))
    devices.define_brb_core_material(ops, material_tag=961001,
                                    **{**brb, "Fy": brb["Fy"] * 1000, "E0": brb["E0"] * 1000})
    evidence["native_reference_materials"] = [
        dict(profile=peer["specimen"], citation=_PEER_CITATION, source=peer["source"],
             parameters=peer["rows"], applied_to_assembly=False),
        dict(profile=wall_entry["id"], native_base_tag=960001, citation=_PEER_CITATION, source=wall["source"],
             parameters=material_catalog.parameter_rows(wall), applied_to_assembly=False),
        dict(profile="Guerrero 2025 numerical BRB core Steel02", native_base_tag=961001,
             citation=_BRB_CITATION, source=_BRB_SOURCE, parameters=brb,
             units={"Fy": "MPa", "E0": "MPa", "other": "dimensionless"}, applied_to_assembly=False),
    ]
    return lines


def _apply_fvd_preview(project, lines, evidence, case):
    from components.nonlinear_time_history.device_recording import active_device_catalog
    from components.ui.opensees_studio_fvd import studio_fvd_scenario

    device_rows = []
    problems = []
    elements = {element["tag"]: element for element in project["elements"]}
    trace = {row["studio_element"]: row for row in evidence["element_assignments"]}
    scenario = {}
    try:
        scenario = studio_fvd_scenario(case)
        for key, assignment in scenario.get("assignments", {}).items():
            if (key.startswith("SOLVER:") and assignment.get("target") == "FVD_MAXWELL"
                    and assignment.get("source_model_sha256") != case.model_sha256):
                raise ValueError(f"{key} FVD source binding refers to a different loaded assembly.")
        mappings = active_device_catalog(case.root, case.payload["frames"],
                                         scenario=scenario, include_inactive=True)
        mappings = (mapping for mapping in mappings if mapping["kind"] == "FVD")
        for tag, mapping in enumerate(mappings, 964001):
            element = elements[mapping["tag"]]
            nodes = [mapping["node_i"], mapping["node_j"]]
            if (element["nodes"] != nodes or element["group"] != "BRACE"
                    or math.dist(*(case.payload["nodes"][str(node)] for node in nodes)) <= 0):
                raise ValueError(f"FVD {mapping['tag']} has a stale or zero-length Studio brace axis.")
            p = mapping["parameters"]
            spring, damping, exponent = (_number(p.get(k), f"FVD {mapping['tag']} {k}", positive=True)
                                         for k in ("K", "Cd", "alpha"))
            if exponent > 1:
                raise ValueError(f"FVD {mapping['tag']} exponent exceeds the thesis range.")
            cd_mm = damping_coefficient(damping, "kN/(m/s)^a", "kN/(mm/s)^a", exponent)
            spec = dict(type="damper_viscous", direction=1, gap=0.0, nm=1,
                        k_el=spring / 1000, cd=cd_mm, alpha=exponent)
            device_rows.append(dict(source_frame=mapping["source_frame"], studio_element=element["tag"],
                                    nodes=nodes, replaced_source_section=case.payload["frames"][
                                        element["tag"] - _FIRST_ELEMENT_TAG]["properties"]["section"],
                                    native_material_tag=tag, K_kN_m=spring, Cd_kN_s_m_alpha=damping,
                                    alpha=exponent, studio_device=spec,
                                    active_in_source=bool(scenario.get("active")),
                                    source_provenance=mapping["source_provenance"], applied_to_studio_assembly=True))
    except (OSError, KeyError, TypeError, AttributeError, ValueError) as error:
        problems.append(str(error))
        device_rows.clear()
    for row in device_rows:
        tag = row["studio_element"]
        # Keep valid source references for Studio's generic check. The
        # device branch exclusively uses the Maxwell card for its response.
        elements[tag].update(kind="damper", group="FVD", vecxz=None, device=row["studio_device"])
        trace[tag].update(studio_kind="damper", studio_material=None, studio_section=None)
        command = ("ViscousDamper", row["native_material_tag"], row["K_kN_m"], row["Cd_kN_s_m_alpha"], row["alpha"])
        lines.append(f"ops.uniaxialMaterial{command!r}")
    evidence["fvd_reference_materials"] = device_rows
    evidence["fvd_override_problems"] = problems
    evidence["fvd_review_source"] = scenario.get("source_model_sha256")
    evidence["fvd_review_only"] = bool(scenario.get("studio_review_only"))
    if evidence["fvd_review_only"]:
        evidence["fvd_review_source_edb"] = scenario.get("source_edb_sha256")
        evidence["fvd_review_display_edb"] = scenario.get("display_edb_sha256")
        if "taylor_workbook_sha256" in scenario:
            evidence["taylor_workbook_sha256"] = scenario["taylor_workbook_sha256"]
            evidence["taylor_bound"] = scenario["taylor_bound"]


def _apply_sized_dampers(project, lines, evidence, case, *, proposed_geometry=None):
    """Replace host braces with the sized inverted-V legs. Layouts without dampers only get the reference size.

    [REF docs/source/components/ui/opensees_studio_cases.py.md]
    """
    if evidence["fvd_reference_materials"]:
        return
    try:
        sized = proposed_geometry if proposed_geometry is not None else opensees_studio_cases.sized_dampers(case)
        if sized is None:
            return
        nodes = {node["tag"] for node in project["nodes"]}
        if any({leg["node_i"], leg["node_j"]} - nodes for leg in sized["legs"]):
            raise ValueError("A sized FVD leg ends at a node that is not in the Studio copy.")
    except (OSError, KeyError, TypeError, ValueError) as error:
        evidence["fvd_override_problems"].append(str(error))
        return
    size = sized["nominal"]
    evidence["fvd_nominal_size"] = dict(size, applied_to_studio_assembly=bool(sized["legs"]))
    if not sized["legs"]:
        project["settings"]["thesis_fvd_reference"] = size
        lines.append("# FVD size of the damped layouts. This layout has no dampers.")
        lines.append(f"ops.uniaxialMaterial('ViscousDamper', 964000, {size['K']!r}, {size['Cd']!r}, {size['alpha']!r})")
        return
    hosts = set(sized["hosts"])
    frames = {row["studio_element"]: row for row in evidence["element_assignments"]}
    evidence["fvd_replaced_braces"] = [frames[tag] for tag in sorted(hosts)]
    model = next(row for row in project["elements"] if row["tag"] in hosts)
    project["elements"][:] = [row for row in project["elements"] if row["tag"] not in hosts]
    evidence["element_assignments"][:] = [row for row in evidence["element_assignments"] if row["studio_element"] not in hosts]
    labels, groups = project["settings"].setdefault("thesis_fvd_labels", {}), project.setdefault("structure_groups", {})
    for number, leg in enumerate(sized["legs"], 1):
        p, tag, ends = leg["parameters"], leg["tag"], [int(leg["node_i"]), int(leg["node_j"])]
        spec = dict(type="damper_viscous", direction=1, gap=0.0, nm=1, k_el=p["K"] / 1000,
                    cd=damping_coefficient(p["Cd"], "kN/(m/s)^a", "kN/(mm/s)^a", p["alpha"]), alpha=p["alpha"])
        # mat and sec stay valid for Studio's own check. The device card alone gives the response.
        project["elements"].append(dict(tag=tag, nodes=ends, mat=model["mat"], sec=model["sec"], group="FVD", kind="damper",
                                        vecxz=None, device=spec))
        evidence["element_assignments"].append(dict(studio_element=tag, source_object=str(leg["source_frame"]), source_role="FVD",
                                                    studio_material=None, studio_section=None, studio_kind="damper"))
        evidence["fvd_reference_materials"].append(dict(
            source_frame=leg["source_frame"], studio_element=tag, nodes=ends, native_material_tag=964000 + number,
            K_kN_m=p["K"], Cd_kN_s_m_alpha=p["Cd"], alpha=p["alpha"], studio_device=spec, active_in_source=True,
            source_provenance="Saved inverted-V sizing review of this model", applied_to_studio_assembly=True))
        lines.append(f"ops.uniaxialMaterial('ViscousDamper', {964000 + number}, {p['K']!r}, {p['Cd']!r}, {p['alpha']!r})")
        labels[str(tag)] = f"FVD · Storey {leg['storey']} · {leg['bay']}"
        groups.setdefault(labels[str(tag)], []).append(tag)


def _apply_fvd_locations(project, evidence, case):
    from components.ui.opensees_studio_fvd import studio_fvd_locations

    try:
        locations = studio_fvd_locations(case)
        elements = {row["tag"]: row for row in project["elements"]}
        groups = {}
        labels = {}
        for row in locations:
            element = elements[row["solver_tag"]]
            if sorted(element["nodes"]) != sorted(row["nodes"]):
                raise ValueError(f"FVD location tag {row['solver_tag']} has different endpoints in Studio.")
            label = f"FVD locations · Storey {row['level']} {row['axis']}"
            groups.setdefault(label, []).append(element["tag"])
            if row.get("bay"):
                label = f"FVD · Storey {row['level']} · {row['bay']}"
                groups.setdefault(label, []).append(element["tag"])
                labels[str(element["tag"])] = label
        if groups:
            project.setdefault("structure_groups", {}).update(groups)
            evidence["fvd_placement_locations"] = locations
        if labels:
            project["settings"].setdefault("thesis_fvd_labels", {}).update(labels)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        evidence["fvd_placement_problem"] = str(exc)


def _portable_axis_angle(vector, node_i, node_j):
    import numpy as np

    x = np.subtract(node_j, node_i)
    length = np.linalg.norm(x)
    if length < 1e-12:
        raise ValueError("A portable Studio frame has coincident endpoints.")
    x /= length
    # ogunc v0.0.93 measures the twist from this projected global axis.
    # [REF docs/source/components/ui/opensees_studio_project.py.md]
    reference = np.eye(3)[0 if abs(x[2]) > abs(x[0]) + 1e-6 else 2]
    y_reference = np.cross(reference, x)
    y_target = np.cross(vector, x)
    if np.linalg.norm(y_target) < 1e-12:
        raise ValueError("A portable Studio frame has an invalid saved orientation.")
    return math.degrees(math.atan2(x @ np.cross(y_reference, y_target), y_reference @ y_target))


def _portable_project(review, evidence, peer, brb):
    # ogunc schema v3 uses the native thesis metre convention. The review
    # snapshot shared with the .ospj writer stores geometry in millimetres.
    nodes = [dict(id=node["tag"], coords=[node[k] / 1000 for k in "xyz"], restraint=node["support"])
             for node in review["nodes"]]
    coordinates = {node["id"]: node["coords"] for node in nodes}
    sections_by_tag = {row["tag"]: row for row in review["sections"]}
    by_material = {row["tag"]: row for row in review["materials"]}
    fvd = {row["studio_element"]: row for row in evidence["fvd_reference_materials"]}
    fvd_labels = review["settings"].get("thesis_fvd_labels", {})
    materials = [dict(id=card["tag"], name=card["name"], type="ElasticIsotropic", E=card["E"] * 1e6,
                      nu=card["nu"], rho=0) for card in review["materials"][:2]]
    brace_card = by_material[3]
    materials.append(dict(id=3, name=brace_card["name"], type="Elastic", E=brace_card["E"] * 1e6))
    frame = peer["frame_section"]
    materials.extend((
        dict(id=4, name=by_material[4]["name"], type="Steel02", Fy=frame["fy_rebar_mpa"] * 1000,
             E0=frame["E0_mpa"] * 1000, b=frame["steel_b"], R0=frame["steel_R0"],
             cR1=frame["steel_cR1"], cR2=frame["steel_cR2"]),
        dict(id=5, name=by_material[5]["name"], type="Steel02", Fy=brb["Fy"] * 1000, E0=brb["E0"] * 1000,
             **{key: brb[key] for key in ("b", "R0", "cR1", "cR2")}),
        dict(id=6, name="PEER B.3 - unconfined frame Concrete01 transfer", type="Concrete01",
             fpc=-frame["cover_fc_mpa"] * 1000, epsc0=frame["cover_epsc0"],
             fpcu=-frame["cover_fcu_mpa"] * 1000, epsU=frame["cover_epsU"]),
    ))
    if 7 in by_material:
        plate = by_material[7]
        materials.append(dict(id=7, name=plate["name"], type="ElasticIsotropic", E=plate["E"] * 1e6, nu=plate["nu"], rho=0))
    reference = review["settings"].get("thesis_fvd_reference")
    if reference:
        materials.append(dict(id=964000, name="FVD reference size (no dampers in this layout)", type="ViscousDamper",
                              K_el=reference["K"], Cd=reference["Cd"], alpha=reference["alpha"], LGap=0.0, NM=1))
    sections, elements = {}, []
    for row, assignment in zip(review["elements"], evidence["element_assignments"], strict=True):
        tag, node_ids, kind = row["tag"], row["nodes"], row["kind"]
        element = dict(id=tag, nodes=node_ids, name=f"{row['group']} {assignment['source_object']}".strip())
        if kind == "damper":
            binding = fvd[tag]
            material = binding["native_material_tag"]
            if str(tag) in fvd_labels:
                element["name"] = f"{fvd_labels[str(tag)]} · #{tag}"
            materials.append(dict(id=material, name=element["name"], type="ViscousDamper",
                                  K_el=binding["K_kN_m"], Cd=binding["Cd_kN_s_m_alpha"],
                                  alpha=binding["alpha"], LGap=0.0, NM=1))
            element.update(type="TwoNodeLink", material_ids=[material], dirs=[1], do_rayleigh=False)
            binding["portable_material_tag"] = material
            assignment["studio_material"] = material
        elif kind == "truss":
            element.update(type="Truss", area=sections_by_tag[row["sec"]]["A"] / 1e6,
                           material_id=row["mat"], auto_mesh=False)
        else:
            material = by_material[row["mat"]]
            E, nu = material["E"] * 1e6, material["nu"]
            key = (kind, row["mat"], row["sec"])
            if key not in sections:
                section_id = len(sections) + 1
                if kind == "shell":
                    thickness = row["thickness"] / 1000
                    sections[key] = dict(id=section_id, type="ElasticMembranePlateSection",
                                         name=(sections_by_tag[row["sec"]]["name"] if "member_group_counts" in evidence
                                               else f"PEER B.3 shell {thickness:g} m"), E=E, nu=nu, h=thickness)
                else:
                    geometry = sections_by_tag[row["sec"]]
                    sections[key] = dict(id=section_id, type="ElasticSection", name=geometry["name"],
                                         E=E, G=E / (2 * (1 + nu)), A=geometry["A"] / 1e6,
                                         **{axis: geometry[axis] / 1e12 for axis in ("Iy", "Iz", "J")})
            element["section_id"] = sections[key]["id"]
            if kind == "shell":
                element["type"] = "ShellDKGT" if len(node_ids) == 3 else row["shell_type"]
            else:
                element.update(type="ElasticBeamColumn", auto_mesh=False)
                if row.get("vecxz"):
                    element["local_axis_angle"] = _portable_axis_angle(
                        row["vecxz"], *(coordinates[node] for node in node_ids))
        assignment.update(studio_kind=element["type"], studio_section=element.get("section_id"))
        elements.append(element)

    evidence["studio_units"] = "kN, m, tonne, s"
    evidence["studio_material_sources"][0]["tags"].append(6)
    diaphragms = [dict(id=group["tag"], retained_node=group["master"], constrained_nodes=group["slaves"],
                       perp_dirn=group["perp"]) for group in review["constraints"]]
    groups = [dict(id=i, name=name, element_ids=tags)
              for i, (name, tags) in enumerate(review.get("structure_groups", {}).items(), 1)]
    return dict(schema_version=3, ndm=3, ndf=6, auto_mesh_frames=False,
                meta=dict(name=review["title"],
                          description=f"Thesis review. Use the linked GUI Analysis controls for thesis runs. "
                                      f"Assembled model SHA-256 {evidence['model_sha256']}.",
                          units="SI (m, kN, t, s, kPa)"),
                materials=materials, nodes=nodes, elements=elements,
                sections=list(sections.values()), diaphragms=diaphragms,
                **({"groups": groups} if groups else {}))


def write_case_project(case, suffix, *, output_dir=None, linked_results=None, project_name=None, line_review=False):
    """Publish one Studio edition's review and the shared OpenSeesPy material deck.

    [REF docs/source/components/ui/opensees_studio_project.py.md]
    A supplied portable name sets the project title and its companion filenames.
    Existing cases and native solver inputs are read-only.
    """
    if suffix not in (".osmodel", ".ospj"):
        raise ValueError(f"Unsupported Studio project format {suffix!r}.")
    title = safe_component(project_name, max_length=96) if project_name is not None else None
    peer = peer_single_source()
    from components.model.common_sections import REBAR_MPA, SCHEDULES, case_differences
    config = json.loads(case.config_path.read_bytes()) if getattr(case, "config_path", None) and case.config_path.is_file() else {}
    study = config.get("member_scope", {}).get("study")
    variable = study in SCHEDULES and "storey_heights_mm" in config
    proposed = None
    if variable:
        if other := case_differences(case.root):
            raise ValueError(f"{case.root.name} does not have the sections of its study. {'. '.join(other)}")
        if not line_review:
            raise ValueError("Use the linked geometry view for this study. Run analysis in the direct OpenSees workflow.")
        from components.model.damper_hosts import review_path
        from components.nonlinear_time_history.damped_outrigger import DEVICE_TAG_BASE, host_element_tags
        review_file = review_path(case.root, case.model_sha256)
        if review_file.is_file():
            review = json.loads(review_file.read_bytes())
            legs = [dict(x, tag=DEVICE_TAG_BASE+i) for i, x in enumerate(review["proposed"], 1)]
            proposed = dict(legs=legs, hosts=host_element_tags(case.payload, legs), nominal=review["selected"])
        # The reference card is not a calibrated nonlinear material.
        peer = dict(peer, frame_section=dict(peer["frame_section"], fy_rebar_mpa=REBAR_MPA))
    brb = guerrero2025_brb_steel02()["steel02"]
    # The geometry-only review replaces the wall panels above the doors by itself.
    project, evidence = _review_model(case, peer, brb, beams=not line_review)
    if title is not None:
        project["title"] = title
        evidence["studio_project_title"] = title
    lines = _material_commands(evidence, peer, brb)
    _apply_fvd_preview(project, lines, evidence, case)
    if variable:
        for tag, group, family in ((1, "frames", "COLUMN"), (2, "shells", "SHEAR WALL")):
            actual = {x["properties"]["E"] for x in case.payload[group] if x["category"] == family}
            E, = actual
            next(x for x in project["materials"] if x["tag"] == tag).update(
                name="M45 · saved " + family.lower() + " modulus", E=E / 1e6)
        next(x for x in project["materials"] if x["tag"] == 4)["name"] = "Fe550 · reference only"
        evidence["geometry_basis"] = dict(study=study, storey_heights_mm=config["storey_heights_mm"],
                                         rebar_reference_MPa=REBAR_MPA, devices_qualified=False)
        _apply_sized_dampers(project, lines, evidence, case, proposed_geometry=proposed)
    else:
        _apply_sized_dampers(project, lines, evidence, case)
    _apply_fvd_locations(project, evidence, case)
    from components.sections import retained_fvd
    from components.ui.chs457_export import studio_trial
    trial = studio_trial(case)
    retained, layout = retained_fvd.selection(case), trial or retained_fvd.study_layout(case)
    if trial:
        evidence["chs457_trial"] = trial
    if line_review and (not layout or linked_results is not None):
        raise ValueError("A beam geometry review needs the current common sections or R90, and no attached shell results.")
    if layout:
        from components.model.lintel_beam_hinge import lintel_objects
        from components.ui.studio_member_groups import assign, replay_wall_splits
        from components.model.elastic_wall_edges import plan_for_model
        config = json.loads(case.config_path.read_bytes())
        plan = plan_for_model(config["elastic_wall_edge_plan"], case.payload, config["outrigger_layout"])
        replay_wall_splits(project, evidence, plan)
        headers = {str(k) for k in config["core_trial"]["beam_shell_objects"]}
        if headers != set(lintel_objects()):
            raise ValueError("Review the R90 coupling beam register before grouping.")
        # The host of a damper is no steel brace. A layout without steel braces shows the common tube at its empty group.
        from components.model.common_sections import FRAMES as COMMON
        tubes = [f["properties"]["section"] for f in case.payload["frames"] if f["properties"].get("ribs_m") or f["properties"].get("round_m")]
        assign(project, evidence, headers, trial["section"] if trial else next(iter(tubes or COMMON["BRACE"])))
        if line_review:
            from components.ui.studio_line_beams import replace_headers
            replace_headers(project, evidence, case.payload, plan)
            evidence.update(linked_export=str(case.root), linked_config_sha256=case.config_sha256)
        legs = evidence["fvd_reference_materials"]
        if (len(legs) != int(layout["legs"]) or evidence["fvd_override_problems"]
                or any(not leg["applied_to_studio_assembly"] for leg in legs)
                or len([el for el in project["elements"] if el["group"] == "BRACE"]) != int(layout["braces"])):
            raise ValueError("Studio braces or damper assignments disagree with the saved layout.")
        if legs:
            expected = json.loads(retained_fvd.review_path(case.root, case.model_sha256).read_bytes())["proposed"]
            for leg, src in zip(legs, expected, strict=True):
                if (leg["source_frame"] != src["source_frame"] or leg["nodes"] != [src["node_i"], src["node_j"]]
                        or dict(Cd=leg["Cd_kN_s_m_alpha"], K=leg["K_kN_m"], alpha=leg["alpha"]) != src["parameters"]):
                    raise ValueError("Studio damper work points or properties disagree with the saved sizing.")
                leg.update(active_in_source=False, source_provenance=trial["scope"] if trial else "Reduced sizing study. Hosts omitted in direct linear runs.")
        if retained and not line_review:
            from components.nbc105.r90_fixed_detail import snapshot
            detail = snapshot(case)
            if detail:
                evidence["r90_member_review"] = detail
            evidence["retained_r90"] = retained
            evidence["r90_fixed_section_review"] = retained_fvd.sensitivities(retained)
            evidence["r90_workflow"] = retained_fvd.linear_evidence(retained)
            if retained["layout"] == "M5":
                evidence["linear_column_review"] = retained_fvd.column_review(retained)
        if int(layout["braces"]):
            # Both editions share the same review stiffness. Convert kN/m² to kN/mm².
            from components.nbc105.sizing_schedule import _section
            (modulus, section), = {(f["properties"]["E"], f["properties"]["section"]) for f in case.payload["frames"]
                                   if f["properties"].get("ribs_m") or f["properties"].get("round_m")}
            steel = next(card for card in project["materials"] if card["tag"] == 3)
            steel.update(E=modulus / 1e6, name=f"{_section(section).replace(' with ribs', ' · ribs')} · {modulus / 1e6:g} GPa")
            evidence["studio_material_sources"][1].update(source=case.model_sha256,
                citation="Saved model of this layout", application="Elastic modulus of the active steel braces")
    fields, inputs = ({}, {"load_patterns": [], "motion_series": [], "uniform_excitation": []}) if line_review else studio_input_fields(case, suffix)
    evidence["load_inputs"] = inputs
    evidence["studio_edition"] = "ogunc" if suffix == ".osmodel" else "sumonrh"
    grid_overlay = etabs_grid_display.load_grid(case)
    if suffix == ".osmodel":
        project = _portable_project(project, evidence, peer, brb)
        if fields.get("spectra") or trial:
            masses = opensees_studio_cases.horizontal_masses(case.payload)
            for node in project["nodes"]:
                if node["id"] in masses:
                    horizontal, vertical = masses[node["id"]]
                    node["mass"] = [horizontal, horizontal, vertical, 0.0, 0.0, 0.0]
            evidence["studio_horizontal_mass_t"] = sum(m for m, _ in masses.values())
            evidence["unrepresented"].remove("seismic mass")
        if grid_overlay:
            project["coord_systems"] = etabs_grid_display.portable_grid_systems(grid_overlay)
    else:
        if grid_overlay:
            project["settings"][etabs_grid_display.TCL_SETTINGS_KEY] = grid_overlay
        project["settings"]["thesis_load_inputs"] = bool(inputs["load_patterns"] or inputs["motion_series"])
        if inputs["uniform_excitation"]:
            project["settings"]["thesis_excitation_patterns"] = inputs["uniform_excitation"]
    if line_review:
        note = "Beam geometry only. Run the companion TBI scripts for joints, transfers and shear flexibility."
        if variable:
            note = f"{study} · Geometry only · Fe550 · proposed devices. Use the direct solver for loads and results."
        if suffix == ".osmodel":
            project["meta"]["description"] = note
        else:
            project["settings"]["thesis_beam_review"] = note
        evidence["load_inputs"] = {"review_only": True}
    else:
        project.update(fields)
    if trial:
        if suffix == ".osmodel":
            project["meta"]["description"] += " " + trial["scope"]
        else:
            project["settings"]["thesis_chs457"] = trial["scope"]
    if retained and not line_review:
        description = "R90 · " + retained_fvd.label(retained) + ". Direct ESM / MRSM exclude viscous action. " + retained_fvd.check_label(retained)
        if suffix == ".osmodel":
            project["meta"]["description"] += " " + description
        else:
            project["settings"]["thesis_retained_sizing"] = description
    if grid_overlay:
        evidence["etabs_grid_display"] = grid_overlay
    if linked_results is not None:
        uri = linked_results.as_uri()
        evidence["linked_analysis_results"] = uri
        evidence["linked_export"] = str(case.root)
        evidence["linked_config_sha256"] = case.config_sha256
        evidence["linked_source_edb_sha256"] = case.source_edb_sha256
        if suffix == ".osmodel":
            project["meta"]["description"] += f" Linked analysis and results: {uri}"
        else:
            project["settings"]["thesis_linked_analysis_results"] = uri
    project_bytes = json.dumps(project, ensure_ascii=False, allow_nan=False).encode("utf-8")
    evidence["studio_project_sha256"] = sha256(project_bytes).hexdigest()
    destination = (export_root_for(case.root) / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio"
                   if output_dir is None else output_dir)
    stem = title or f"Thesis_Materials_{case.model_sha256[:12]}_{uuid4().hex[:8]}"
    project_name, script_name, report_name = (stem + extension for extension in (suffix, ".materials.py", ".materials.json"))
    with stage_new_report_bundle(destination, (script_name, report_name, project_name)) as (folder, staged):
        script = ["# Native research materials and RC fiber templates, kN-m-s.",
                  "# Run in a fresh domain. The script neither builds nor analyzes the tower.",
                  "import openseespy.opensees as ops", "ops.model('basic', '-ndm', 3, '-ndf', 6)", "", *lines]
        (staged / script_name).write_text("\n".join(script) + "\n", encoding="utf-8")
        atomic_json(staged / report_name, evidence)
        (staged / project_name).write_bytes(project_bytes)
    return folder / project_name


def write_installed_case_project(case, *, output_dir=None, linked_results=None):
    """Publish the sumonrh review project. [REF docs/source/components/ui/opensees_studio_project.py.md]"""
    return write_case_project(case, ".ospj", output_dir=output_dir, linked_results=linked_results)
