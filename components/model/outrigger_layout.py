"""Build an isolated OpenSees truss variant from existing ETABS joint geometry.

[REF docs/source/components/model/outrigger_layout.py.md]
"""

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
import json
import math
from pathlib import Path

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json
from components.model.display_ids import member_identity
from components.nonlinear_time_history.variant_comparison import VARIANTS
from components.sections.brace_lot_plan import classify_brace_roles


STOREYS = tuple(range(3, 24, 2))
TEMPLATE_STOREY = 13
CAP_STOREY = 25  # roof band that holds the source cap truss (top storey)
PRESETS = {
    "M0": (False, False, False),
    "M1": (False, False, False),
    "M2": (False, False, True),
    "M3": (True, False, False),
    "M4": (True, False, True),
    "M5": (True, True, False),
    "M6": (True, True, True),
}
assert tuple(PRESETS) == tuple(VARIANTS)
TOPOLOGY = "OpenSees_Element_Connectivity.json"
ASSIGNMENTS = "OpenSees_Section_Assignment_Audit.json"
METADATA = "OpenSees_Source_Model_Metadata_V118.json"
LOADS = "OpenSees_Load_Conversion_Audit.json"
CONFIG = "OpenSees_Complete_Model_Config_V118.json"
MODEL = "OpenSees_Complete_Model_Data_V118.json"
MATERIALS = "ETABS_Materials.csv"
RECEIPT = "Outrigger_Layout.json"
# Square tubes of the steel comparison, width and wall in mm. 450 x 20 is a fabricated or special order size.
TUBES = ((300, 12), (300, 16), (350, 12), (350, 16), (350, 20), (400, 12), (400, 16), (400, 20), (450, 16), (450, 20), (500, 16), (500, 20))
# APL Apollo, Column Brochure 2026, PDF p.30. A in cm², I and J in cm⁴.
CATALOGUE_SHS = {(450, 16): (271.17, 84067.43, 134689.76),
                 (500, 16): (303.17, 117050.41, 186842.34),
                 (500, 20): (373.70, 141469.80, 227475.22)}


def invert_steel(nodes, frames, roles, damped, basis, *, lower=False, crossed=False, storey_height_m=3.8, storey_heights_mm=None):
    """Route full steel pairs to existing beam cuts before computing weight and mass. ``crossed`` keeps the X and only marks it.

    [REF docs/source/components/model/outrigger_layout.py.md]
    """
    intervals = None
    if storey_heights_mm is not None:
        if not storey_heights_mm or any(type(h) is not int or h <= 0 for h in storey_heights_mm):
            raise ValueError("Expected positive storey heights in mm.")
        elevations = [sum(storey_heights_mm[:i])/1000 for i in range(len(storey_heights_mm)+1)]
        intervals = set(zip(elevations, elevations[1:]))
    points, arms, pairs = defaultdict(list), defaultdict(list), defaultdict(list)
    def xyz(n):
        return tuple(round(v, 6) for v in nodes[n])

    for n in nodes:
        points[xyz(n)].append(n)
    for f in frames:
        i, j = f["nodes"]
        if f["category"] == "BEAM":
            arms[i].append((f["object"], j))
            arms[j].append((f["object"], i))
        if f["category"] != "BRACE":
            continue
        role = roles.get(str(f["object"]))
        if role not in {"CO", "BT", "CT"} or not f["hinged_brace"]:
            raise ValueError("Expected classified, pin-ended steel pairs.")
        foot, head = sorted((i, j), key=lambda n: xyz(n)[2])
        a, b = xyz(foot), xyz(head)
        bay = tuple(sorted((a[:2], b[:2])))
        adjacent = ((a[2], b[2]) in intervals if intervals is not None
                    else math.isclose(b[2] - a[2], storey_height_m))
        if not math.isclose(math.dist(*bay), 6.) or not adjacent:
            raise ValueError(f"Check single-storey 6 m brace bay at {a}.")
        pairs[role, bay, b[2]].append((f, foot, head))
    device_bays = {bay for role, bay, _ in pairs if role == "CO"} if damped else set()
    changes = []
    for (role, bay, z), pair in pairs.items():
        if len(pair) != 2 or len({foot for _, foot, _ in pair}) != 2 or len({head for _, _, head in pair}) != 2:
            raise ValueError(f"Missing or repeated diagonal at {bay}, z={z}.")
        if bay in device_bays and role in {"CO", "CT"}:
            continue  # Keep source IDs and coordinates for the separate inverted-V FVD review.
        if crossed:
            changes += [(f, dict(object=f["object"], source_end=None, apex=None, beam=None), dict(brace_layout="X")) for f, _, _ in pair]
            continue
        if lower:
            z = xyz(pair[0][1])[2]
        mid = tuple(round((a + b) / 2, 6) for a, b in zip(*bay)) + (z,)
        if len(points[mid]) != 1:
            raise ValueError(f"Missing or ambiguous beam apex at {mid}.")
        apex = points[mid][0]
        neighbours = sorted(xyz(n) for _, n in arms[apex])
        if (len(neighbours) != 2 or len({obj for obj, _ in arms[apex]}) != 1 or
                any(p == mid or not math.isclose(math.dist(mid, p) + math.dist(p, end + (z,)), 3., abs_tol=1e-6)
                    for p, end in zip(neighbours, bay))):
            raise ValueError(f"Check both continuous beam arms at {mid}.")
        for f, foot, head in pair:
            replaced = foot if lower else head
            ends = [apex if n == replaced else n for n in f["nodes"]]
            p, q = (nodes[n] for n in ends)
            changes.append((f, dict(object=f["object"], source_end=replaced, apex=apex, beam=arms[apex][0][0]),
                            dict(nodes=ends, length=math.dist(p, q), start=0., end=math.dist(p, q),
                                 basis=basis(p, q), brace_layout="V" if lower else "Inverted V")))
    for f, _, props in changes:
        f.update(props)
    return [record for _, record, _ in changes]


def keeps_exported_tube(trial):
    """True for the plain 350 x 16 mm tube, which keeps the rounded section of the export. With ribs it is a new section.

    [REF docs/source/components/model/outrigger_layout.py.md]
    """
    return (trial.get("steel_width_mm"), trial.get("steel_wall_mm")) == (350, 16) and not trial.get("steel_rib_mm")


def _common_legs(frames, rows):
    """Steel legs of the chevrons with their source rows. Each still has the common 400 mm tube."""
    for f in frames:
        if f.get("brace_layout") not in ("X", "V", "Inverted V"):
            continue
        row = rows[f["object"]]
        if (row["assigned_section"] != "400*400*20 SHS" or
                row["tube_flange_thickness_m"] != .02 or row["tube_web_thickness_m"] != .02):
            raise ValueError("Check the common 400 mm tube before resizing.")
        yield f, row


def round_chevrons(frames, rows, round_mm, properties, *, chs_basis=None):
    """Give every steel leg one round tube without ribs. ``round_mm`` is its outer diameter and wall in mm.

    Dampers and the steel that stands for their weight stay as they are.
    [REF docs/source/components/model/outrigger_layout.py.md]
    """
    from components.nonlinear_time_history.buckling_braces import round_section

    if len(round_mm) != 2:
        raise ValueError("Give the outer diameter and the wall of the round tube.")
    outer, wall = (round(v / 1000., 9) for v in round_mm)
    area, inertia = round_section(outer, wall)
    if chs_basis is not None:
        from components.nbc105.reinforcement_design import CHS_BASIS, chs_moduli
        if chs_basis != CHS_BASIS:
            raise ValueError("Unrecognised CHS material and buckling basis.")
        e, g = chs_moduli()
    for f, row in _common_legs(frames, rows):
        if chs_basis is not None:
            if f["brace_layout"] != "Inverted V":
                raise ValueError("The pinned CHS basis requires inverted V steel.")
            row.update(E_kN_m2=e, G_kN_m2=g)
        row.update(assigned_section="{:g}*{:g} CHS".format(*round_mm), width_m=outer, depth_m=outer, tube_flange_thickness_m=wall, tube_web_thickness_m=wall)
        f.update(properties=dict(properties(row), A=area, Iy=inertia, Iz=inertia, J=2 * inertia, round_m=[outer, wall]),
                 physical_width_m=outer, physical_depth_m=outer)
        if chs_basis is not None:
            f["properties"]["chs_basis"] = chs_basis


def resize_chevrons(frames, rows, width_mm, properties, *, wall_mm=20, ribs_mm=()):
    """Change the active steel. ``ribs_mm`` is the depth and thickness of one flat rib along the middle of each face.

    Dampers get no ribs, and the steel that stands for their weight keeps its section. The ribs count in the area, the weight and the bending stiffness. They leave the torsion constant of the tube as it is.
    [REF docs/source/components/model/outrigger_layout.py.md]
    """
    from components.nonlinear_time_history.buckling_braces import rib_section

    if (width_mm, wall_mm) not in TUBES:
        raise ValueError(f"Choose a trial tube from {TUBES}.")
    if ribs_mm and (len(ribs_mm) != 2 or not all(math.isfinite(x) and x > 0 for x in ribs_mm)):
        raise ValueError("Give the depth and the thickness of the ribs in mm.")
    width, wall, ribs = width_mm / 1000., wall_mm / 1000., [v / 1000. for v in ribs_mm or ()]
    name = f"{width_mm}*{width_mm}*{wall_mm} SHS" + (f" ribs {ribs_mm[0]:g}*{ribs_mm[1]:g}" if ribs else "")
    for f, row in _common_legs(frames, rows):
        row.update(assigned_section=name, width_m=width, depth_m=width,
                   tube_flange_thickness_m=wall, tube_web_thickness_m=wall)
        section = properties(row)
        if (width_mm, wall_mm) in CATALOGUE_SHS:
            # APL Apollo Column brochure, SHS table. Area cm² to m², I and J cm⁴ to m⁴.
            # Rounded corners affect both stiffness and weight. Grade requires separate certification.
            area, inertia, torsion = CATALOGUE_SHS[width_mm, wall_mm]
            section.update(A=area*1e-4, Iy=inertia*1e-8, Iz=inertia*1e-8, J=torsion*1e-8)
        if ribs:
            area, inertia = rib_section(width, ribs)
            section.update(A=section["A"] + area, Iy=section["Iy"] + inertia, Iz=section["Iz"] + inertia, ribs_m=ribs)
        f.update(properties=section, physical_width_m=width, physical_depth_m=width)


def resolve_belt_storeys(storeys, belt=False, belt_storeys=None):
    """Return the outrigger storeys that carry a belt truss.

    ``belt_storeys`` (an explicit subset) overrides the legacy ``belt`` flag,
    which means "every selected outrigger storey".

    [REF docs/source/components/model/outrigger_layout.py.md]
    """
    storeys = tuple(sorted(set(storeys)))
    if belt_storeys is None:
        return storeys if belt else ()
    chosen = tuple(sorted(set(belt_storeys)))
    if not set(chosen) <= set(storeys):
        raise ValueError("Belt trusses can only sit at selected outrigger storeys.")
    return chosen


def layout_name(storeys, belt, cap, damped, belt_storeys=None):
    """Name the selected geometry using the existing study variants.

    A belt on only part of the outrigger storeys is a ``Custom`` layout.

    [REF docs/source/components/model/outrigger_layout.py.md]
    """
    if belt_storeys is not None:
        chosen = resolve_belt_storeys(storeys, False, belt_storeys)
        if chosen and chosen != tuple(sorted(set(storeys))):
            return "Custom"
        belt = bool(chosen)
    if not storeys:
        return "Custom" if belt or cap or damped else "M0"
    flags = (belt, cap, damped)
    return next((key for key, value in PRESETS.items() if key != "M0" and value == flags), "Custom")


def _source_roles(topology, settings):
    frames = [row for row in topology["elements"] if row["dimension"] == "line_2_node"]
    checked = settings.get("display_member_roles", {})
    fallback = classify_brace_roles(topology) if any(row["category"] == "BRACE" for row in frames) else {}
    roles = {}
    for row in frames:
        key = str(row["etabs_object"])
        role = member_identity(row["category"], checked.get(key))["brace_role"]
        if role == "BR" and key not in checked:
            role = fallback.get(row["etabs_object"], {}).get("role", "BR")
        if role in {"CO", "BT", "CT"}:
            roles[key] = role
    return frames, roles


def plan_layout(topology, settings, storeys, *, belt=False, cap=False, damped=False, belt_storeys=None):
    """Plan the move of the Storey 13 outrigger (and its belt) to one target storey.

    The outrigger exists at only one storey at a time; every source truss that
    is not kept is removed. The cap truss stays at the top storey. Coordinates
    are in metres.

    [REF docs/source/components/model/outrigger_layout.py.md]
    """
    storeys = tuple(sorted(set(storeys)))
    if any(type(level) is not int or level not in STOREYS for level in storeys):
        raise ValueError(f"Choose target storeys from {STOREYS}.")
    if len(storeys) > 1:
        raise ValueError("An outrigger sits at one storey at a time. Move it by choosing a single storey.")
    belts = resolve_belt_storeys(storeys, belt, belt_storeys)
    belt = bool(belts)
    if not storeys and (belt or damped or belt_storeys):
        raise ValueError("Select an outrigger storey for belts or a damped variant.")
    frames, roles = _source_roles(topology, settings)
    by_id = {str(row["etabs_object"]): row for row in frames}
    owner = {name: by_id[name]["storey_number"] for name in roles}
    template = {role: [by_id[name] for name in roles
                       if roles[name] == role and owner[name] == TEMPLATE_STOREY]
                for role in ("CO", "BT")}
    if storeys and (not template["CO"] or belt and not template["BT"]):
        raise ValueError("The source needs its Storey 13 outrigger and requested belt template.")
    if cap and "CT" not in roles.values():
        raise ValueError("The source needs a cap truss template to add a cap.")

    # Keep the points and all non-truss members, including the existing chords.
    nodes = {int(row["opensees_node_tag"]): row for row in topology["node_map"]}
    connected = {int(tag) for row in topology["elements"]
                 if row["dimension"] != "line_2_node" or str(row["etabs_object"]) not in roles
                 for tag in row["node_tags"]}
    coords = defaultdict(list)
    levels = {}
    for tag, row in nodes.items():
        xyz = row["coordinates_m"]
        level = row.get("etabs_storey_number")
        if isinstance(level, int):
            levels[level] = max(levels.get(level, float("-inf")), xyz[2])
        if tag in connected:
            coords[tuple(round(v, 6) for v in xyz)].append(tag)

    kept = {name for name, role in roles.items() if (
        role == "CT" and cap or owner[name] in storeys and (role == "CO" or role == "BT" and owner[name] in belts))}
    removed = set(roles) - kept
    lookup = {tuple(sorted(map(int, row["node_tags"]))): str(row["etabs_object"])
              for row in frames if str(row["etabs_object"]) not in removed}
    next_tag = max(int(row["element_tag"]) for row in topology["elements"]) + 1
    added = []
    for level in storeys:
        for role in (("CO", "BT") if level in belts else ("CO",)):
            if any(roles[name] == role and owner[name] == level for name in kept):
                continue
            for row in template[role]:
                original = str(row["etabs_object"])
                endpoints = []
                for tag in row["node_tags"]:
                    x, y, z = nodes[int(tag)]["coordinates_m"]
                    source_base, source_top = (levels[k] for k in (TEMPLATE_STOREY - 1, TEMPLATE_STOREY))
                    if not source_base - 1e-6 <= z <= source_top + 1e-6:
                        raise ValueError(f"Template frame {original} spans outside Storey 13.")
                    ratio = (z - source_base) / (source_top - source_base)
                    if level - 1 not in levels or level not in levels:
                        raise ValueError(f"The source has no complete Storey {level} band.")
                    target_z = levels[level - 1] + ratio * (levels[level] - levels[level - 1])
                    matches = coords[tuple(round(v, 6) for v in (x, y, target_z))]
                    if len(matches) != 1:
                        raise ValueError(f"Storey {level}, frame {original} needs one connected joint at "
                                         f"({x:g}, {y:g}, {target_z:g}) m. Found {len(matches)}.")
                    endpoints.append(matches[0])
                pair = tuple(sorted(endpoints))
                if pair[0] == pair[1] or pair in lookup:
                    raise ValueError(f"Storey {level}, frame {original} conflicts with {lookup.get(pair, 'itself')}.")
                new_id = f"Layout_{role}_S{level:02d}_{original}"
                if new_id in by_id:
                    raise ValueError(f"The source already uses generated ID {new_id}.")
                clone = dict(row, etabs_object=new_id, element_tag=next_tag, opensees_element_tag=next_tag,
                             storey_number=level, node_tags=endpoints,
                             node_names=[nodes[tag]["etabs_point_name"] for tag in endpoints])
                added.append((original, role, clone))
                lookup[pair] = new_id
                next_tag += 1
    result = deepcopy(topology)
    result["elements"] = [row for row in result["elements"] if
                          row["dimension"] != "line_2_node" or str(row["etabs_object"]) not in removed]
    result["elements"].extend(row for _, _, row in added)
    result.update(element_record_count=len(result["elements"]),
                  element_counts=dict(Counter(row["category"] for row in result["elements"])))
    final_roles = {name: role for name, role in roles.items() if name not in removed}
    final_roles.update((row["etabs_object"], role) for _, role, row in added)
    return result, removed, added, final_roles


def concrete_trial(sections, grade):
    """Update derived assignments only. E in kN/m² per IS 456 §6.2.3.1, unit weight and Poisson ratio unchanged. [REF docs/source/components/model/outrigger_layout.py.md]"""
    if grade not in (30, 35, 40):
        raise ValueError("Use M30, M35 or M40 for a sensitivity, or leave the M45 template unchanged.")
    elastic = 5e6 * math.sqrt(grade)
    label = f"M{grade}"
    note = "RESEARCH GRADE OVERRIDE. Raw API values refer to the source M45."
    for row in sections["frame_assignments"]:
        if row.get("material_name") == "M45":
            shear = elastic / (2 * (1 + float(row["poisson_ratio"])))
            row.update(material_name=label, E_kN_m2=elastic, G_kN_m2=shear, G_from_E_nu=shear, material_values_status=note)
    for row in [*sections["area_assignments"], *sections["area_property_definitions"].values()]:
        if row.get("material_name") == "M45":
            values = row["material_values"]
            shear = elastic / (2 * (1 + float(values["poisson_ratio"])))
            values.update(material_name=label, E=elastic, G=shear, G_from_E_nu=shear, status=note)
            row.update(material_name=label, extraction_status=note)


def build_layout(source, destination, storeys, *, belt=False, cap=False, damped=False, source_model_sha=None,
                 belt_storeys=None, concrete_mpa=None):
    """Assemble a fresh, separately identifiable OpenSees export using the canonical builder.

    [REF docs/source/components/model/outrigger_layout.py.md]
    """
    from components.model.assembly import prepare_complete_export

    source = require_unlinked_export_path(Path(source).resolve())
    destination = require_unlinked_export_path(Path(destination).absolute())
    if destination == source or source in destination.parents or destination in source.parents:
        raise ValueError("Choose a new variant folder outside the source export.")
    files = (TOPOLOGY, ASSIGNMENTS, METADATA, LOADS, CONFIG, MODEL)
    snapshots = {name: require_unlinked_export_path(source / name).read_bytes() for name in files}
    if source_model_sha and sha256(snapshots[MODEL]).hexdigest() != source_model_sha:
        raise ValueError("The model changed since the layout controls opened.")
    topology, sections, metadata, loads, config, base_model = (json.loads(snapshots[name]) for name in files)
    if base_model.get("config_sha256") != sha256(snapshots[CONFIG]).hexdigest() or config.get("outrigger_layout"):
        raise ValueError("Choose the original assembled Export 5 as the template.")
    storeys = tuple(sorted(set(storeys)))
    belts = resolve_belt_storeys(storeys, belt, belt_storeys)
    belt = bool(belts)
    topology, removed, added, roles = plan_layout(topology, config, storeys, cap=cap, damped=damped,
                                                  belt_storeys=belts)

    applied = loads.get("applied_frame_loads_as_equivalent_nodal_forces", [])
    affected = removed | {original for original, _, _ in added}
    if affected & {str(row["object"]) for row in applied}:
        raise ValueError("A changed truss carries an assigned distributed load. Review the load transfer first.")
    original_rows = {str(row["etabs_object"]): row for row in sections["frame_assignments"]}
    sections["frame_assignments"] = [row for key, row in original_rows.items() if key not in removed]
    original_meta = metadata["frames"]
    metadata["frames"] = {key: row for key, row in original_meta.items() if key not in removed}
    for original, _, clone in added:
        new_id = clone["etabs_object"]
        settings = original_meta[original]
        offset = settings.get("GetEndLengthOffset", ())
        if offset and (offset[-1] != 0 or any(offset[1:3])):
            raise ValueError(f"Template frame {original} has end offsets that need destination review.")
        sections["frame_assignments"].append(dict(original_rows[original], etabs_object=new_id))
        metadata["frames"][new_id] = settings
    loads["frame_connectivity"] = {str(row["etabs_object"]): row["node_names"] for row in topology["elements"]
                                   if row["dimension"] == "line_2_node"}
    loads["frame_count"] = len(loads["frame_connectivity"])
    for payload in (topology, sections, loads):
        payload.pop("source_edb", None)
    config["display_member_roles"] = {
        **{key: value for key, value in config.get("display_member_roles", {}).items() if key not in removed},
        **roles,
    }
    config["nonlinear_parameters_reviewed"] = False
    config["nonlinear_materials_file"] = ""
    config["outrigger_layout"] = dict(
        variant=layout_name(storeys, belt, cap, damped, belts), storeys=list(storeys), belt=belt,
        belt_storeys=list(belts), cap=cap, damped=damped,
        source_export=str(source), source_sha256={name: sha256(data).hexdigest() for name, data in snapshots.items()},
        device_assignment="REVIEW_REQUIRED" if damped else "CONVENTIONAL_BRACES",
    )
    trial = config.get("core_trial", {})
    if concrete_mpa is not None:
        if not config.get("core_trial"):
            raise ValueError("A concrete trial needs a separate M45 core template.")
        concrete_trial(sections, concrete_mpa)
        config["core_trial"]["concrete_trial_mpa"] = concrete_mpa
        config["outrigger_layout"]["concrete_trial_mpa"] = concrete_mpa
    variant = config["outrigger_layout"]["variant"]
    if trial.get("m3_factor") and variant != "M3":
        raise ValueError("The transfer pier sensitivity is limited to M3.")
    brace_study = trial.get("m3_factor") == "braces"
    if trial.get("fixed_footprint") and (variant == "M1" or brace_study or (trial.get("common_shs") and roles)):
        braces = [r for r in sections["frame_assignments"] if str(r["etabs_object"]) in roles]
        count = {"M1": 20, "M2": 20, "M3": 56, "M4": 56, "M5": 112, "M6": 112}[variant]
        if len(braces) != count or any(r["assigned_section"] != "350*350*16 SHS" for r in braces):
            raise ValueError(f"Check the original {variant} steel diagonals.")
        config["core_trial"]["brace_assumption"] = "400*400*20 SHS, ideal sharp corners, verify product and connections"
        tube = (trial.get("steel_width_mm", 400), trial.get("steel_wall_mm", 20))
        if trial.get("steel_round_mm"):
            trial["brace_assumption"] = "{:g}*{:g} CHS active steel only. Retain 400*400*20 host mass. Verify both.".format(*trial["steel_round_mm"])
        elif tube != (400, 20):
            trial["brace_assumption"] = f"{tube[0]}*{tube[0]}*{tube[1]} SHS active steel only. Retain 400*400*20 host mass. Verify both."
        if keeps_exported_tube(trial):
            # Keep the exported A, I22, I33 and J for the native section, including any device hosts.
            section = "350*350*16 SHS"
            native = metadata.get("frame_section_properties", {}).get(section, {})
            if any(not math.isfinite(float(native.get(k, 0))) or float(native[k]) <= 0 for k in ("A", "Iy", "Iz", "J")):
                raise ValueError("The 350 mm baseline needs the original ETABS section properties.")
            trial["native_shs"] = section
            trial["brace_assumption"] = section + " with exported section properties including host mass."
        if trial.get("steel_rib_mm"):
            trial["brace_assumption"] += " One {:g} x {:g} mm flat rib along the middle of each face of the active steel, none at the dampers.".format(
                *trial["steel_rib_mm"])
        if tube in CATALOGUE_SHS:
            trial["brace_assumption"] += " APL Apollo catalogue section. Verify grade, fabrication and buckling curve."
        if not trial.get("native_shs"):
            config.setdefault("section_overrides", {})["350*350*16 SHS"] = dict(
                assigned_section="400*400*20 SHS", width_m=.4, depth_m=.4,
                tube_flange_thickness_m=.02, tube_web_thickness_m=.02)
    receipt = dict(config["outrigger_layout"], source_role_basis="EXPLICIT_ROLES_OR_WALL_AND_ROOF_TOPOLOGY",
                   role_counts=dict(Counter(roles.values())), removed=sorted(removed), added=[
                       dict(template=original, role=role, member=row["etabs_object"], storey=row["storey_number"],
                            nodes=row["node_tags"]) for original, role, row in added],
                   acceptance="RESEARCH_LAYOUT_ONLY")

    materials = require_unlinked_export_path(source / MATERIALS)
    material_snapshot = materials.read_bytes() if materials.is_file() else None
    if material_snapshot is not None:
        receipt["source_sha256"][MATERIALS] = sha256(material_snapshot).hexdigest()
    destination.mkdir()
    for name, data in zip((TOPOLOGY, ASSIGNMENTS, METADATA, LOADS, CONFIG),
                          (topology, sections, metadata, loads, config), strict=True):
        atomic_json(destination / name, data)
    if material_snapshot is not None:
        (destination / MATERIALS).write_bytes(material_snapshot)
    _, report = prepare_complete_export(destination)
    if not report.get("elastic_assembled"):
        raise ValueError("Variant assembly failed. See the export report for its original errors.")
    assembled = json.loads((destination / MODEL).read_bytes())
    if concrete_mpa is not None:
        target = 5e6 * math.sqrt(concrete_mpa)
        rc = [f for f in assembled["frames"] if f["category"] in ("BEAM", "COLUMN")]
        if (not rc or not assembled["shells"] or
                any(not math.isclose(f["properties"]["E"], target) for f in rc + assembled["shells"]) or
                any(f["properties"]["material"] != f"M{concrete_mpa}" for f in assembled["shells"])):
            raise ValueError("Incomplete concrete grade assignment. Check the M45 source.")
    if trial.get("native_shs"):
        for frame in assembled["frames"]:
            if frame["category"] == "BRACE" and (frame["properties"]["section"] != section or any(
                    frame["properties"][k] != native[k] for k in ("A", "Iy", "Iz", "J"))):
                raise ValueError("The assembled brace lost the ETABS section properties.")
    if assembled["supports"] != base_model["supports"]:
        raise ValueError("The variant changed the source base restraint inventory.")
    actual = {str(member["object"]) for member in assembled["frames"]}
    if not set(roles) <= actual or removed & actual:
        raise ValueError("The native assembly did not apply the requested truss inventory.")
    receipt["model_sha256"] = sha256((destination / MODEL).read_bytes()).hexdigest()
    atomic_json(destination / RECEIPT, receipt)
    return receipt


def main():
    """Build the requested source-bound layout from command-line options.

    [REF docs/source/components/model/outrigger_layout.py.md]
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--storey", action="append", type=int, default=[],
                        help="the one storey the outrigger is moved to (omit for M0)")
    parser.add_argument("--belt", action="store_true", help="belt truss at the outrigger storey")
    parser.add_argument("--belt-storey", action="append", type=int, default=None,
                        help="belt truss storey; must equal the single outrigger storey (overrides --belt)")
    parser.add_argument("--cap", action="store_true")
    parser.add_argument("--damped", action="store_true")
    parser.add_argument("--source-model-sha256")
    args = parser.parse_args()
    build_layout(args.source, args.destination, args.storey, belt=args.belt, cap=args.cap, damped=args.damped,
                 source_model_sha=args.source_model_sha256, belt_storeys=args.belt_storey)


if __name__ == "__main__":
    main()
