"""Write the installed OpenSees Studio handoff from a verified thesis assembly.

[REF docs/source/components/ui/opensees_studio_project.py.md]
"""
from __future__ import annotations

import json
import math
from uuid import uuid4

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json, stage_new_report_bundle
from components.inputs.output_layout import export_root_for
from components.model.support_case_contract import PROJECT_PRIMARY_32, select_support_case
from components.nonlinear_time_history.material_source_sets import SINGLE_SOURCE_BASIS, peer_single_source
from components.sections import definitions, devices
from components.sections.literature_parameter_sets import guerrero2025_brb_steel02
from components.sections.verified_source_values import damping_coefficient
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


def _review_model(case, peer, brb):
    payload = case.payload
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
    constraints = []
    for index, diaphragm in enumerate(payload.get("diaphragms", ()), 1):
        tag = int(diaphragm["master_tag"])
        nodes.append(node(tag, diaphragm["master_xyz"], _MASTER_RESTRAINTS))
        constraints.append(dict(tag=index, kind="rigid_diaphragm", master=tag,
                                slaves=[int(n) for n in diaphragm["slave_node_tags"]], perp=3))

    frame = peer["frame_section"]
    wall = peer["wall_concrete"]
    materials = [
        dict(tag=1, kind="Elastic", category="Concrete", name="PEER B.3 - frame Concrete01 initial tangent",
             E=-2 * frame["cover_fc_mpa"] / frame["cover_epsc0"] / 1000, nu=.20, rho=0),
        dict(tag=2, kind="Elastic", category="Concrete", name="PEER B.3 - shell review, ConcreteCM web tangent",
             E=wall["Ec"] / 1000, nu=.20, rho=0),
        dict(tag=3, kind="Elastic", category="Steel", name="Conventional steel brace - 200 GPa review modulus",
             E=brb["E0"], nu=.30, rho=0),
        dict(tag=4, kind="Steel02", category="Steel", name="PEER B.3 - reinforcing steel reference",
             E=frame["E0_mpa"] / 1000, fy=frame["fy_rebar_mpa"] / 1000, b=frame["steel_b"], nu=.30, rho=0),
        dict(tag=5, kind="Steel02", category="Steel", name="Guerrero 2025 Table 5 - BRB core reference",
             E=brb["E0"], fy=brb["Fy"] / 1000, b=brb["b"], nu=.30, rho=0),
    ]
    sections = {}
    elements, assignments = [], []
    for family in ("frames", "shells"):
        for record in payload[family]:
            p = record["properties"]
            role = record["category"]
            owner = str(record.get("object", ""))
            tag = _FIRST_ELEMENT_TAG + len(elements)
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
                element.update(kind="shell", sec=0, shell_type="ShellMITC4", thickness=thickness * 1000.0)
            elements.append(element)
            assignments.append(dict(studio_element=tag, source_object=owner, source_role=role,
                                    studio_material=element["mat"], studio_section=element["sec"],
                                    studio_kind=element["kind"]))

    project = dict(format="OpenSeesStudio", version=1, units="kN-mm-t",
                   title=f"Thesis literature materials - {case.model_sha256[:12]}",
                   nodes=nodes, elements=elements, materials=materials,
                   sections=list(sections.values()), constraints=constraints,
                   cases=[], combos=[], nodal_loads=[], elem_loads=[], self_weight={},
                   settings={"mass_from_density": False})
    evidence = dict(model_sha256=case.model_sha256, studio_units="kN, mm, tonne, s",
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
                                   "seismic mass", "load cases", "reinforced member fiber assignments",
                                   "nonlinear wall assembly", "BRB assemblies"],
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
                                    **{**brb, "Fy": brb["Fy"] * 1000, "E0": brb["E0"] * 1e6})
    evidence["native_reference_materials"] = [
        dict(profile=peer["specimen"], citation=_PEER_CITATION, source=peer["source"],
             parameters=peer["rows"], applied_to_assembly=False),
        dict(profile=wall_entry["id"], native_base_tag=960001, citation=_PEER_CITATION, source=wall["source"],
             parameters=material_catalog.parameter_rows(wall), applied_to_assembly=False),
        dict(profile="Guerrero 2025 numerical BRB core Steel02", native_base_tag=961001,
             citation=_BRB_CITATION, source=_BRB_SOURCE, parameters=brb,
             units={"Fy": "MPa", "E0": "GPa", "other": "dimensionless"}, applied_to_assembly=False),
    ]
    return lines


def _apply_fvd_preview(project, lines, evidence, case):
    from components.nonlinear_time_history.device_recording import active_device_catalog
    from components.sections.mapping_audit import OVERRIDES, read

    device_rows = []
    problems = []
    elements = {element["tag"]: element for element in project["elements"]}
    trace = {row["studio_element"]: row for row in evidence["element_assignments"]}
    try:
        require_unlinked_export_path(case.root / OVERRIDES)
        scenario = read(case.root, OVERRIDES)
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
        elements[tag].update(kind="damper", group="FVD", mat=0, sec=0, vecxz=None, device=row["studio_device"])
        trace[tag].update(studio_kind="damper", studio_material=None, studio_section=None)
        command = ("ViscousDamper", row["native_material_tag"], row["K_kN_m"], row["Cd_kN_s_m_alpha"], row["alpha"])
        lines.append(f"ops.uniaxialMaterial{command!r}")
    evidence["fvd_reference_materials"] = device_rows
    evidence["fvd_override_problems"] = problems


def write_installed_case_project(case, *, output_dir=None):
    """Create a Studio project, its exact OpenSees definitions, and the trace to source objects.

    [REF docs/source/components/ui/opensees_studio_project.py.md]
    Existing cases and native solver inputs are read-only.
    """
    peer = peer_single_source()
    brb = guerrero2025_brb_steel02()["steel02"]
    project, evidence = _review_model(case, peer, brb)
    lines = _material_commands(evidence, peer, brb)
    _apply_fvd_preview(project, lines, evidence, case)
    destination = (export_root_for(case.root) / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio"
                   if output_dir is None else output_dir)
    stem = f"Thesis_Materials_{case.model_sha256[:12]}_{uuid4().hex[:8]}"
    project_name, script_name, report_name = (stem + suffix for suffix in (".ospj", ".materials.py", ".materials.json"))
    with stage_new_report_bundle(destination, (script_name, report_name, project_name)) as (folder, staged):
        script = ["# Native research materials and RC fiber templates, kN-m-s.",
                  "# Run in a fresh domain. The script neither builds nor analyzes the tower.",
                  "import openseespy.opensees as ops", "ops.model('basic', '-ndm', 3, '-ndf', 6)", "", *lines]
        (staged / script_name).write_text("\n".join(script) + "\n", encoding="utf-8")
        atomic_json(staged / report_name, evidence)
        (staged / project_name).write_text(json.dumps(project, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    return folder / project_name
