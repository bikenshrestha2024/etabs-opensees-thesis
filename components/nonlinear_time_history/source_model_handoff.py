"""Source-frozen NLTHA model handoff and literature section inventory.

[REF docs/source/components/nonlinear_time_history/source_model_handoff.py.md]
The original ETABS-derived OpenSees export is immutable. No fabricated
reinforcement, material parameters, MPC transfers, or physical acceptance.
"""
from __future__ import annotations
import json
import math
import re
import shutil
from collections import Counter
from pathlib import Path

from components.inputs.project_output_layout import sha256_file as source_sha256

ELEMENT_MAP_FILE = "OpenSees_Complete_Element_Map_V118.json"
REQUIRED_SOURCE_FILES = (
    "OpenSees_Complete_Model_Data_V118.json",
    "OpenSees_Complete_Model_Config_V118.json",
    "OpenSees_Complete_Export_Report_V118.json",
    "OpenSees_Load_Conversion_Audit.json",
    "OpenSees_Source_Model_Metadata_V118.json",
    "OpenSees_Element_Connectivity.json",
)
OPTIONAL_SOURCE_FILES = (
    "Taylor_FVD_Input.xlsx", "Taylor_FVD_Review.json",
    "OpenSees_Complete_Story_Masters_V118.csv",
    "OpenSees_Element_Overrides_V125.json",
    ELEMENT_MAP_FILE,
)


def missing_source_files(source):
    """[REF docs/source/components/nonlinear_time_history/source_model_handoff.py.md]
    Names of the required source files absent from ``source``, in the order of REQUIRED_SOURCE_FILES."""
    source = Path(source).expanduser().resolve()
    return [name for name in REQUIRED_SOURCE_FILES if not (source / name).is_file()]


def required_source_files(source):
    """[REF docs/source/components/nonlinear_time_history/source_model_handoff.py.md]
    Ensure all primary 32-support topology inputs exist before writing outputs."""
    source=Path(source).expanduser().resolve()
    if not source.is_dir():
        raise FileNotFoundError("Existing OpenSees model folder missing: " + str(source))
    missing = missing_source_files(source)
    if missing:
        raise FileNotFoundError(
            f"{len(missing)} required NLTHA source file(s) missing in {source}: " + ", ".join(missing)
            + ". They come from a fresh Windows ETABS conversion of the model; they are never recreated or edited by hand.")
    return source


def source_file_fingerprints(source):
    """[REF docs/source/components/nonlinear_time_history/source_model_handoff.py.md]
    Bind the complete required and present optional source set to its bytes."""
    source=required_source_files(source)
    selected=[*REQUIRED_SOURCE_FILES]
    selected.extend(filename for filename in OPTIONAL_SOURCE_FILES
                    if (source/filename).is_file())
    return {filename:source_sha256(source/filename) for filename in selected}


def stage_existing_model_sources(source, destination, *, expected_fingerprints=None):
    """[REF docs/source/components/nonlinear_time_history/source_model_handoff.py.md]
    Copy exact source inputs into one isolated NLTHA run; verify byte hashes.

    No edits to user source; refuses to overwrite preexisting different copies.
    Model reassembly is performed separately by the existing builder.
    """
    source=required_source_files(source)
    destination=Path(destination).expanduser().resolve()
    if source==destination:
        raise ValueError("NLTHA model destination must differ from source")
    fingerprints=source_file_fingerprints(source)
    if expected_fingerprints is not None and fingerprints!=expected_fingerprints:
        raise ValueError("NLTHA source file set or SHA changed since preflight")
    selected=list(fingerprints)
    for filename in OPTIONAL_SOURCE_FILES:
        output=destination/filename
        if filename not in fingerprints and (output.exists() or output.is_symlink()):
            raise FileExistsError("Unselected optional staged source: "+str(output))
    for filename,current in fingerprints.items():
        output=destination/filename
        if output.is_symlink():
            raise FileExistsError("Refusing staged source symlink: "+str(output))
        if output.exists() and source_sha256(output)!=current:
            raise FileExistsError("Refusing to overwrite different staged source: "+str(output))
    destination.mkdir(parents=True, exist_ok=True)
    for filename in selected:
        output=destination/filename
        if not output.exists():
            shutil.copy2(source/filename,output)
        if source_sha256(output)!=fingerprints[filename]:
            raise IOError("NLTHA isolated copy SHA mismatch: "+filename)
    return fingerprints


def solver_reaction_support_tags(report, support_case="PHYSICAL_32"):
    """[REF docs/source/components/nonlinear_time_history/source_model_handoff.py.md]
    Compatibility import for the shared model's runtime reaction tag selector.

    NLTHA and MRSM use the same actual supported nodes; historical callers
    keep the original NLTHA import path. Native ETABS parity is unverified.
    """
    from components.model.support_case_contract import (
        solver_reaction_support_tags as shared_solver_reaction_support_tags
    )
    return shared_solver_reaction_support_tags(report, support_case)


def _own_tube(name, frames):
    """Outer width and wall of hinged steel braces, or None when the name does not give the size of their own area and stiffness."""
    from components.nonlinear_time_history.buckling_braces import round_section, source_tube, square_tube
    named=re.fullmatch(r"([\d.]+)\*([\d.]+) CHS",name)
    if named:
        tube=[float(v)/1000 for v in named.groups()]
        wanted=round_section(*tube)
        if any(item.get("category")!="BRACE" or not item.get("hinged_brace") or
               not all(math.isclose(item["properties"][k],v,rel_tol=1e-6) for k,v in zip(("A","Iy","Iz"),(*wanted,wanted[1])))
               for item in frames):
            return None
        return dict(width=tube[0],wall=tube[1])
    size=re.fullmatch(r"(\d+)\*(\d+)\*(\d+) SHS(?: ribs ([\d.]+)\*([\d.]+))?",name)
    if not size or size[1]!=size[2]:
        return None
    for item in frames:
        if item.get("category")!="BRACE" or not item.get("hinged_brace"):
            return None
        area,inertia,ribs=source_tube(item)
        if [round(1e3*v,3) for v in ribs]!=[float(v) for v in (size[4],size[5]) if v]:
            return None
        tube=square_tube(area,inertia)
        if not all(math.isclose(got,int(named)/1000,rel_tol=.01) for got,named in zip(tube,(size[1],size[3]))):
            return None
    return dict(width=tube[0],wall=tube[1])


def literature_section_inventory(data, config):
    """[REF docs/source/components/nonlinear_time_history/source_model_handoff.py.md]
    Create a non-approving, geometry-bound frame/wall/source literature ledger.

    Frame dimensions/rebar cards originate from existing repository templates;
    NOT an experimental specimen or source ETABS bar schedule.
    """
    from components.model.readiness import trial_only_material_basis
    from components.sections.definitions import RC_SECTION_CONFIG, SECTION_TAGS
    if not isinstance(data,dict) or not isinstance(config,dict):
        raise TypeError("OpenSees model data/config must be JSON objects")
    frames=data.get("frames",[])
    shells=data.get("shells",[])
    mapping=config.get("frame_section_mapping") or {}
    if not isinstance(mapping,dict):
        raise ValueError("frame_section_mapping must be an object")
    counts=Counter()
    families={}
    for item in frames:
        category=item.get("category")
        name=(item.get("properties") or {}).get("section")
        if not name:
            raise ValueError("Source frame has no original ETABS section name")
        counts[name]+=1
        families.setdefault(name,set()).add(category)
    result={}
    # A size study gives a member a new section. It has no template, so its fibres come from the reinforcement design or the tube itself.
    resized={row.get("assigned_section"):source for source,row in (config.get("section_overrides") or {}).items() if source in mapping}
    # A transfer span may override the base beam. Match the object AND its geometry
    # before admitting that name. Its bars must still come from the selected design.
    from components.model.common_sections import SCHEDULES, _widths
    if config.get("member_scope", {}).get("study") in SCHEDULES and "beam_depths_mm" in config:
        widths = _widths(config)
        depths = config["beam_depths_mm"]
        baseline = [key for key, row in config["section_overrides"].items()
                    if row.get("assigned_section") == "Beam 650*1050" and key in mapping]
        if len(baseline) != 1:
            raise ValueError("Missing the current base beam mapping")
        seen = set()
        for f in frames:
            if f["category"] != "BEAM":
                continue
            key = str(f["object"])
            if key not in widths:
                raise ValueError("Unknown scheduled beam " + key)
            w, h = widths[key], depths[key]
            assigned = f"Beam {w}*{h}"
            if (f["properties"]["section"] != assigned or f.get("physical_width_m") != w/1000
                    or f.get("physical_depth_m") != h/1000
                    or not math.isclose(f["properties"]["A"], w*h/1e6, rel_tol=1e-7)
                    or families[assigned] != {"BEAM"}):
                raise ValueError("Stale member override for beam " + key)
            resized[assigned] = baseline[0]
            seen.add(key)
        if seen != set(widths):
            raise ValueError("Incomplete beam map in the frame inventory")
    for name in sorted(counts):
        target=mapping.get(name)
        if target is None and name in resized:
            result[name]=dict(source_section=name,resized_from=resized[name],solver_section_name=None,solver_section_tag=None,
                              member_count=counts[name],categories=sorted(map(str,families[name])),research_template=None,
                              assignment_status="RESIZED_SECTION_NEEDS_DESIGNED_STEEL_OR_ITS_OWN_TUBE")
            continue
        tube=_own_tube(name,[f for f in frames if f["properties"]["section"]==name]) if target is None else None
        if tube:
            # The brace element is built from the area and stiffness in the model, so its name only has to agree with them.
            result[name]=dict(source_section=name,solver_section_name=None,solver_section_tag=None,member_count=counts[name],
                              categories=["BRACE"],tube_m=tube,research_template=None,assignment_status="STEEL_TUBE_FROM_ITS_OWN_AREA_AND_STIFFNESS")
            continue
        if not isinstance(target,str) or not target or target not in SECTION_TAGS:
            raise ValueError("Unmapped source frame section: "+str(name))
        template=RC_SECTION_CONFIG.get(target)
        # Braces do not use RC confinement; preserve existing steel section tag.
        result[name]=dict(
            source_section=name,solver_section_name=target,
            solver_section_tag=SECTION_TAGS[target],
            member_count=counts[name],categories=sorted(map(str,families[name])),
            research_template={
                key:template.get(key) for key in (
                    "width_mm","depth_mm","cover_mm","tie_diameter_mm",
                    "bar_diameter_mm","bars_per_side","cover_fc_mpa",
                    "core_fcc_mpa","fy_rebar_mpa","E0_mpa")
                if template is not None
            } if template else None,
            assignment_status="ILLUSTRATIVE_SECTION_NOT_PROJECT_REINFORCEMENT"
        )
    walls={}
    for item in shells:
        if item.get("category")!="SHEAR WALL":
            continue
        props=item.get("properties") or {}
        name=props.get("property")
        if not name:
            raise ValueError("Source shear wall missing property name")
        thick=props.get("thickness")
        if isinstance(thick,bool) or not isinstance(thick,(int,float)) or not math.isfinite(thick) or thick<=0:
            raise ValueError("Source shear wall thickness missing or nonpositive: "+name)
        current=walls.get(name)
        if current and (current["thickness_m"]!=thick or current["source_concrete"]!=props.get("material")):
            raise ValueError("Mixed thickness/material under same wall property: "+name)
        if not current:
            current=dict(thickness_m=thick,source_concrete=props.get("material"),
                         source_property=name,panel_count=0)
            walls[name]=current
        current["panel_count"]+=1
    reviewed=(config.get("nonlinear_parameters_reviewed") is True
              and not trial_only_material_basis(config.get('nonlinear_parameters_review_basis')))
    configured=bool(config.get("nonlinear_materials_file")) and bool(config.get("nonlinear_wall_fsam_tags"))
    return dict(
        status=("PROJECT_CARDS_EXIST_REQUIRE_INDEPENDENT_CALIBRATION"
                if reviewed and configured else "RESEARCH_TEMPLATE_UNCALIBRATED"),
        project_materials_calibrated=False,
        source_model_scope="EXISTING_ETABS_DERIVED_OPENSEES_EXPORT",
        frame_sections=result,wall_properties=walls,
        adopted_literature_formulations=[
            {"id":"R01","model":"ConcreteCM/SteelMPF/FSAM",
             "url":"https://peer.berkeley.edu/publications/2015-12",
             "role":"Specimen-derived research baseline; not source building reinforcement"},
            {"id":"R02","model":"E_SFI_MVLEM_3D",
             "url":"https://doi.org/10.1016/j.engstruct.2023.116700",
             "role":"Nonlinear wall shear-flexure model; not building acceptance"},
            {"id":"OpenSees","model":"forceBeamColumn/Fiber",
             "url":"https://opensees.github.io/OpenSeesDocumentation/",
             "role":"Frame nonlinear section and integration formulation"}
        ],
        warnings=[
            "Actual ETABS M45 concrete properties may not match M35/Fe550 illustrative frame fiber cards.",
            "Source walls require their own verified reinforcement and FSAM orientation/region mapping.",
            "A paper's measured specimen constants do not establish actual 25-storey member calibration.",
            "All native E-SFI material, wall openings, damping, connection and support transfers remain review gates."
        ],
    )
