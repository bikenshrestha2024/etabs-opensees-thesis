"""Project the verified R90 beam centre lines into both Studio review schemas.

[REF docs/source/components/ui/studio_line_beams.py.md]
"""

import json
from pathlib import Path


def replace_headers(project, evidence, data, plan):
    """Keep only physical beam segments in the view. The native scripts own all ties.

    [REF docs/source/components/ui/studio_line_beams.py.md]
    """
    from components.model.r90_line_beams import line_inventory
    from components.sections.coupling_beam_hinge import stiffness_factors
    from components.ui.studio_member_groups import SIZED

    coords, members, headers = line_inventory(data, plan)
    name = SIZED["COUPLING BEAM"]
    assigned = {}
    kept = []
    for el, a in zip(project["elements"], evidence["element_assignments"], strict=True):
        if el["group"] == "COUPLING BEAM":
            if el["kind"] != "shell" or a["selection_group"] != name:
                raise ValueError("Unexpected coupling shell assignment")
            assigned[el["tag"]] = (el["sec"], str(a["source_object"]))
        else:
            kept.append((el, a))
    if (
        set(assigned) != set(project["structure_groups"][name])
        or len(assigned) != 200
        or {v[1] for v in assigned.values()} != headers
        or coords.keys() & {n["tag"] for n in project["nodes"]}
    ):
        raise ValueError("Coupling review conflicts with the existing geometry")
    (sec,) = {v[0] for v in assigned.values()}
    (section,) = [s for s in project["sections"] if s["tag"] == sec]
    bf, _ = stiffness_factors(2 / 1.5, "TBI")
    section.pop("t")
    section.update(
        b=600.0,
        h=1500.0,
        A=900000.0,
        Iy=600 * 1500**3 / 12 * bf,
        Iz=1500 * 600**3 / 12,
        J=0.001 * 0.9 * 1e12,
    )
    for tag, xyz in coords.items():
        project["nodes"].append(
            dict(
                tag=tag,
                support=[False] * 6,
                **dict(zip("xyz", [v * 1000 for v in xyz])),
            )
        )
    tags = []
    for tag, (role, oid, nodes) in members.items():
        if role != "COUPLING BEAM":
            continue
        tags.append(tag)
        kept.append(
            (
                {
                    "tag": tag,
                    "nodes": nodes,
                    "mat": 1,
                    "sec": sec,
                    "group": role,
                    "kind": "beam",
                    "vecxz": [0.0, 0.0, 1.0],
                },
                {
                    "studio_element": tag,
                    "source_object": oid,
                    "source_role": role,
                    "studio_section": sec,
                    "studio_kind": "beam",
                    "studio_material": 1,
                    "selection_group": name,
                },
            )
        )
    if len(tags) != 200 or set(tags) & {el["tag"] for el in project["elements"]}:
        raise ValueError("Invalid coupling beam tags")
    project["elements"], evidence["element_assignments"] = map(list, zip(*kept))
    project["structure_groups"][name] = tags
    evidence["beam_review"] = "TBI"
    evidence["unrepresented"].append(
        "Shear flexibility, midspan joints and transfer arms. Use standalone solver scripts."
    )


def path_for(script, edition):
    """[REF docs/source/components/ui/studio_line_beams.py.md]"""
    suffix = {"openseespy": "OpenSeesPy.osmodel", "tcl": "Tcl.ospj"}[edition]
    return script.with_name(f"Beam_{script.stem}_{suffix}")


def write_pair(case, folder):
    """[REF docs/source/components/ui/studio_line_beams.py.md]"""
    from components.ui.opensees_studio import _write_windows_case_launcher
    from components.ui.opensees_studio_project import write_case_project

    for edition in ("openseespy", "tcl"):
        dest = path_for(folder / (case.root.name + ".py"), edition)
        actual = write_case_project(
            case,
            dest.suffix,
            output_dir=folder,
            project_name=dest.stem,
            line_review=True,
        )
        if actual != dest:
            raise ValueError("Unexpected Studio beam filename")
        _write_windows_case_launcher(dest.with_suffix(".cmd"), dest.name)


def is_beam_view(project):
    """[REF docs/source/components/ui/studio_line_beams.py.md]"""
    receipt = Path(project).with_suffix(".materials.json")
    return (
        receipt.is_file()
        and json.loads(receipt.read_bytes()).get("beam_review") == "TBI"
    )


def beam_project(case, edition):
    """[REF docs/source/components/ui/studio_line_beams.py.md]"""
    from components.model.linear_domain import verified_script

    from components.model.common_sections import case_differences
    from components.shared.file_hashing import sha256_file
    if case.root.parent.match("Depth650_4000/Cases"):                    # this study keeps its Studio files in one folder beside its cases
        if other := case_differences(case.root):
            raise ValueError(f"{case.root.name} does not have the sections of its study. {'. '.join(other)}")
        project = path_for(case.root.parent.parent / "Studios" / (case.root.name + ".py"), edition)
        receipt = project.with_suffix(".materials.json")
        if not project.is_file() or not receipt.is_file():
            raise ValueError("Regenerate both Studio views using Build/studios.py")
        saved = json.loads(receipt.read_bytes())
        if (saved.get("model_sha256") != case.model_sha256 or saved.get("linked_config_sha256") != case.config_sha256
                or saved.get("beam_review") != "TBI" or saved.get("studio_project_sha256") != sha256_file(project)):
            raise ValueError("A Studio view differs from the current geometry")
        return project
    script = verified_script(case)
    if not script:
        from components.sections.retained_fvd import study_layout
        if case.root.name in {f"M{i}" for i in range(7)} and study_layout(case):
            raise ValueError("Use Model & sizes → Write beam scripts + Studios first. The shell reference is separate.")
        return None
    project = path_for(script, edition)
    if not project.is_file() or not is_beam_view(project):
        raise ValueError(
            "Rewrite the standalone beam exports to restore both Studio files."
        )
    return project
