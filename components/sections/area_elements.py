# WALL FORMULATION NOTE: this source handles physical shell/wall element interfaces.
# E-SFI-MVLEM-3D per-panel construction alone does not prove core-opening compatibility,
# junction bending, re-entrant torsion, experimental calibration or mesh convergence.
# [REF R02 Kolozvari, Lopez and Massone (2023), DOI 10.1016/j.engstruct.2023.116700]
# [REF R13 Tura et al. (2026), DOI 10.1007/s10518-025-02165-2] Alternative wall formulation.
# -*- coding: utf-8 -*-
"""ETABS area-object integration for OpenSeesPy (V116).

Creates floor ShellMITC4 elements and 3D E-SFI-MVLEM wall panels from the
existing ETABS topology export. The export is used as-is: a missing wall quad
stays an opening; this module never fills holes or creates guessed panels.

This is an area-element stage, not a ready-made building analysis. Wall FSAM
materials, floor section parameters, total mass, gravity combination, diaphragm
strategy, and panel direction/material calibration must be reviewed first.
See the companion JSON template and README for the required input provenance.

References:
* Kolozvari, Lopez & Massone (2023), Engineering Structures 294, 116700,
  E-SFI-MVLEM-3D; https://doi.org/10.1016/j.engstruct.2023.116700
* E-SFI-MVLEM-3D command and benchmark documentation:
  https://github.com/kkolozvari/E-SFI-MVLEM-3D
* [REF R10 NBC 105:2025 §9.3.1.1 and Annex A §§5.5–5.6, printed pp. 45, 78–80] Main text covers 3D
  nonlinear modeling. Annex A covers coupling-beam detailing and wall openings.
* IS 16700:2023 §7.3.12 asks for wall models to represent solid/coupled/
  perforated/punched wall segment and coupling-beam behavior (supplementary).
* OpenSees ShellDKGQ is an elastic shell formulation when paired with an
  ElasticMembranePlateSection; it is not a nonlinear RC slab constitutive law.
"""
from __future__ import annotations

__release__ = '134'

import ast
import csv
import json
import math
from pathlib import Path
from typing import Any

from components.inputs.project_output_layout import sha256_file
from components.nbc105.constants import GRAVITY_M_S2
from components.sections import verified_source_values as _vsv
from components.shared.shell_actions import FLOOR_SHELL

AREA_BUILDER_EXECUTION_DEFAULT = False
E_SFI_REFERENCE = "Kolozvari, Lopez & Massone (2023), Eng. Struct. 294, 116700, doi:10.1016/j.engstruct.2023.116700"


def _load_topology(path: str | Path) -> tuple[dict[int, tuple[float, float, float]], list[dict[str, Any]]]:
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    node_map = {}
    for row in data.get("node_map", []):
        tag = int(row["opensees_node_tag"])
        xyz = tuple(float(x) for x in row["coordinates_m"])
        if tag in node_map or len(xyz) != 3 or not all(map(math.isfinite, xyz)):
            raise ValueError(f"Duplicate or invalid topology node {tag}.")
        node_map[tag] = xyz
    elements = list(data.get("elements", []))
    if not node_map or not elements:
        raise ValueError("Topology JSON must contain node_map and elements from OpenSees_Element_Connectivity.json.")
    return node_map, elements


def _area_assignments(path: str | Path) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    with Path(path).open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            obj = row["etabs_area_object"].strip()
            if not obj or obj in result:
                raise ValueError(f"Missing or duplicate ETABS area assignment ID {obj!r}.")
            result[obj] = row
    return result


def _quad_geometry(node_tags: list[int], xyz: dict[int, tuple[float, float, float]], *,
                   horizontal: bool = False, tolerance: float = 1.0e-6) -> dict[str, float]:
    if len(node_tags) != 4 or len(set(node_tags)) != 4:
        raise ValueError("Area element must be a four-node quad with four distinct nodes.")
    try:
        p = [xyz[n] for n in node_tags]
    except KeyError as exc:
        raise ValueError(f"Area mesh references unknown OpenSees node tag {exc.args[0]}.") from exc
    distances = [math.dist(p[i], p[(i + 1) % 4]) for i in range(4)]
    if min(distances) <= tolerance:
        raise ValueError("Area quad has a zero-length edge.")
    # Parallelogram-like opposing edge check and Newell normal for a robust
    # planarity/degeneracy check. ETABS mesh remains the source of geometry.
    n = [0.0, 0.0, 0.0]
    for i in range(4):
        a, b = p[i], p[(i + 1) % 4]
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    area2 = math.sqrt(sum(v * v for v in n))
    if area2 <= tolerance:
        raise ValueError("Area quad has zero area or invalid node winding.")
    unit = [v / area2 for v in n]
    scale = max(distances)
    plane_error = max(abs(sum((p[i][k] - p[0][k]) * unit[k] for k in range(3))) for i in range(1, 4))
    if plane_error > max(tolerance, 1.0e-5 * scale):
        raise ValueError(f"Non-planar area quad (warpage {plane_error:g} m); repair the ETABS mesh before conversion.")
    if horizontal and max(q[2] for q in p) - min(q[2] for q in p) > max(tolerance, 1.0e-6 * scale):
        raise ValueError("Floor shell input is not horizontal; this helper handles horizontal floor quads only.")
    for a, b, c in zip(p, p[1:] + p[:1], p[2:] + p[:2]):
        ab = [y - x for x, y in zip(a, b)]
        bc = [z - y for y, z in zip(b, c)]
        turn = sum(unit[i] * (ab[(i + 1) % 3] * bc[(i + 2) % 3]
                              - ab[(i + 2) % 3] * bc[(i + 1) % 3]) for i in range(3))
        if turn <= tolerance**2:
            raise ValueError("Area quad must be convex with perimeter-ordered nodes.")
    return {"edge_ij_m": distances[0], "edge_jk_m": distances[1], "area_m2": 0.5 * area2,
            "normal_z": unit[2], "warpage_m": plane_error}


def _reject_existing_area_overlap(ops, used_tags, planned, source_xyz, tolerance=1e-6):
    """Reject positive-area overlap with existing shells or wall panels before changing the domain."""
    def footprint(points):
        p, q, r, _ = points
        a, b = (tuple(y - x for x, y in zip(p, point)) for point in (q, r))
        normal = tuple(a[(i + 1) % 3] * b[(i + 2) % 3] -
                       a[(i + 2) % 3] * b[(i + 1) % 3] for i in range(3))
        norm = math.hypot(*normal)
        if norm <= tolerance**2:
            return None
        normal = tuple(x / norm for x in normal)
        if max(abs(sum(a * (b - c) for a, b, c in zip(normal, point, p)))
               for point in points) > tolerance:
            return None
        return points, normal, tuple((min(axis), max(axis)) for axis in zip(*points))

    def positive_overlap(left, right):
        p, normal, bounds = left
        q, _, other_bounds = right
        if any(hi < other_lo - tolerance or other_hi < lo - tolerance
               for (lo, hi), (other_lo, other_hi) in zip(bounds, other_bounds)):
            return False
        if max(abs(sum(a * (b - c) for a, b, c in zip(normal, point, p[0])))
               for point in q) > tolerance:
            return False
        drop = max(range(3), key=lambda i: abs(normal[i]))
        i, j = [k for k in range(3) if k != drop]
        xy = [(r[i], r[j]) for r in p]
        uv = [(r[i], r[j]) for r in q]
        # A separating edge axis, including a shared boundary, rules out overlap.
        for poly in (xy, uv):
            for (x, y), (u, v) in zip(poly, poly[1:] + poly[:1]):
                dx, dy = u - x, v - y
                a = [dx * yy - dy * xx for xx, yy in xy]
                b = [dx * yy - dy * xx for xx, yy in uv]
                if min(max(a), max(b)) - max(min(a), min(b)) <= tolerance * math.hypot(dx, dy):
                    return False
        return True

    proposals = []
    for row in planned:
        panel = footprint([source_xyz[n] for n in row["nodes"]])
        if panel is None:
            raise ValueError(f"Cannot verify planar footprint of ETABS area {row['object']}.")
        for other, other_panel in proposals:
            if positive_overlap(panel, other_panel):
                raise ValueError(f"ETABS areas {row['object']} and {other} overlap in the same plane.")
        proposals.append((row["object"], panel))
    coordinates = {}
    for tag in used_tags:
        kind = ops.eleType(tag).upper()
        if "SHELL" not in kind and "MVLEM" not in kind:
            continue
        nodes = ops.eleNodes(tag)
        if len(nodes) != 4:
            continue
        for n in nodes:
            if n not in coordinates:
                coordinates[n] = tuple(ops.nodeCoord(n))
        panel = footprint([coordinates[n] for n in nodes])
        if panel is None:
            continue
        for obj, candidate in proposals:
            if positive_overlap(candidate, panel):
                raise ValueError(f"ETABS area {obj} overlaps existing OpenSees element {tag}. "
                                 "Use the complete model builder or an unmeshed target region.")


def _area_audit_path(config_path, config):
    selected = config.get('audit_output_json')
    if not isinstance(selected, str) or not selected.strip():
        raise ValueError('Area config has no selected audit_output_json')
    path = Path(selected).expanduser()
    if not path.is_absolute():
        if '..' in path.parts:
            raise ValueError('Area audit report cannot escape selected config folder')
        path = config_path.resolve().parent / path
    if any(candidate.is_symlink() for candidate in (path, *path.parents)):
        raise ValueError('Refusing a linked area-instantiation audit path')
    return path


def _section_mapping_path(config_path, config):
    selected = config.get('section_mapping_json')
    if not selected:
        return None
    path = Path(selected).expanduser()
    return path if path.is_absolute() else config_path.resolve().parent / path


def instantiate_area_elements(ops, *, topology_json: str | Path,
                              area_assignment_csv: str | Path,
                              config_json: str | Path,
                              floor_shells: bool = True,
                              nonlinear_wall_panels: bool = True) -> dict[str, Any]:
    """Add audited floor and wall area elements to an existing 3D 6-DOF domain.

    Required config schema is documented in ``OpenSees_Area_Model_Config_TEMPLATE_V116.json``.
    Floor sections are linear shell sections. Wall panels use E-SFI-MVLEM_3D
    with multiple axial macro-fibers per ETABS quad and pre-defined FSAM tags.

    [REF R02 Kolozvari, Lopez and Massone (2023) E-SFI-MVLEM-3D]
    """
    sources = {role: Path(path).expanduser() for role, path in (
        ('topology', topology_json), ('assignments', area_assignment_csv), ('config', config_json),
    )}
    source_sha256 = {role: sha256_file(path) for role, path in sources.items()}
    cfg = json.loads(sources['config'].read_text(encoding="utf-8-sig"))
    if cfg.get("coordinate_units") != "m" or cfg.get("force_units") != "kN":
        raise ValueError("Area integration expects coordinates in metres and forces in kN; convert/confirm ETABS units first.")
    if cfg.get("source_reviewed_by_user") is not True:
        raise ValueError("Set source_reviewed_by_user=true only after reviewing the ETABS units, assignments, section/material values and modeling choice.")
    if not (floor_shells or nonlinear_wall_panels):
        return {"floor_shells": 0, "wall_panels": 0, "analysis_ready": False}
    xyz, records = _load_topology(sources['topology'])
    assignment = _area_assignments(sources['assignments'])
    audit_path = _area_audit_path(sources['config'], cfg)

    floor_sections = cfg.get("floor_sections", {})
    wall_properties = cfg.get("wall_properties", {})
    # The source ETABS area property is mapped to a named OpenSees wall-panel
    # definition. Keep this separate from line-member section mappings.
    etabs_wall_map = cfg.get("etabs_to_opensees_wall_mapping", {})
    wall_library = cfg.get("opensees_wall_sections", {})
    map_path = _section_mapping_path(sources['config'], cfg)
    if map_path is not None:
        if not map_path.is_file():
            raise FileNotFoundError(f"Configured ETABS-to-OpenSees section mapping JSON was not found: {map_path}")
        sources['section_mapping'] = map_path
        source_sha256['section_mapping'] = sha256_file(map_path)
        map_data = json.loads(map_path.read_text(encoding="utf-8-sig"))
        # GUI export is authoritative for the ETABS area-property -> named
        # OpenSees wall definition link when a mapping file is configured.
        etabs_wall_map = map_data.get("etabs_to_openseespy_wall_area_mapping", etabs_wall_map)
    if audit_path.resolve() in {path.resolve() for path in sources.values()}:
        raise ValueError('Area audit report must be separate from its source inputs')
    if audit_path.exists() and not audit_path.is_file():
        raise ValueError('Area audit report path is not a file')
    selected_categories = set()
    if floor_shells:
        selected_categories.add('FLOOR')
    if nonlinear_wall_panels:
        selected_categories.add('SHEAR WALL')
    used_tags = set(int(t) for t in ops.getEleTags())
    original_tags = tuple(sorted(used_tags))
    section_defs: dict[str, int] = {}
    floor_count = wall_count = 0
    warnings: list[str] = []
    element_audit: list[dict[str, Any]] = []
    commands = []

    for rec in records:
        category = str(rec.get("category", "")).upper()
        if rec.get("dimension") != "area_polygon" or category not in selected_categories:
            continue
        obj = str(rec.get("etabs_object", ""))
        nodes = [int(n) for n in rec.get("node_tags", [])]
        prop = str(assignment.get(obj, {}).get("assigned_property", "")).strip()
        tag = int(rec.get("opensees_element_tag") or rec.get("element_tag"))
        if tag in used_tags:
            raise ValueError(f"Reserved area element tag {tag} for ETABS area {obj} is already in use.")
        if category == "FLOOR":
            geom = _quad_geometry(nodes, xyz, horizontal=True)
            if geom["normal_z"] < 0.0:
                nodes.reverse()  # horizontal quad only: normalize shell normal to +Z
            spec = floor_sections.get(prop)
            if not isinstance(spec, dict):
                raise ValueError(f"No floor_sections entry for ETABS property {prop!r} (object {obj}).")
            e, nu, thickness = float(spec["E_kN_m2"]), float(spec["poisson_ratio"]), float(spec["thickness_m"])
            if not math.isfinite(e) or not math.isfinite(thickness) or e <= 0 or not -0.99 < nu < 0.5 or thickness <= 0:
                raise ValueError(f"Invalid elastic slab section for property {prop!r}.")
            # rho=0 is deliberate: do not silently double count mass. Transfer
            # seismic mass once from the verified project story-weight ledger.
            sec_key = f"{prop}|{e}|{nu}|{thickness}"
            if sec_key not in section_defs:
                sec_tag = int(spec["section_tag"])
                if sec_tag in section_defs.values():
                    sec_tag = max(section_defs.values()) + 1
                commands.append((ops.section, ("ElasticMembranePlateSection", sec_tag, e, nu, thickness, 0.0)))
                section_defs[sec_key] = sec_tag
            commands.append((ops.element, (FLOOR_SHELL, tag, *nodes, section_defs[sec_key])))
            used_tags.add(tag); floor_count += 1
            element_audit.append({"object": obj, "tag": tag, "category": category, "property": prop,
                                  "nodes": nodes, "area_m2": geom["area_m2"], "section_tag": section_defs[sec_key]})
        else:
            geom = _quad_geometry(nodes, xyz, horizontal=False)
            target_name = etabs_wall_map.get(prop)
            spec = wall_library.get(target_name) if target_name else None
            if not isinstance(spec, dict):
                # Backward-compatible direct config; new configs should use
                # the explicit ETABS property -> OpenSees wall section mapping.
                spec = wall_properties.get(prop)
            if not isinstance(spec, dict):
                raise ValueError(f"No OpenSees wall section mapping/definition for ETABS property {prop!r} (object {obj}). Set etabs_to_opensees_wall_mapping and opensees_wall_sections in the area config.")
            thickness = float(spec["thickness_m"])
            try:
                fsam = int(spec["fsam_material_tag"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"OpenSees wall target {target_name or prop!r} has no usable FSAM material tag. Define calibrated ConcreteCM/SteelMPF/FSAM materials first, then enter the FSAM tag in the OpenSees area config.") from exc
            source = str(spec.get("material_calibration_source", "")).strip()
            if not math.isfinite(thickness) or thickness <= 0 or fsam <= 0 or not source:
                raise ValueError(f"Wall {prop!r} requires positive thickness, existing FSAM tag, and a traceable calibration citation.")
            width_tolerance = float(spec.get("quad_width_tolerance_m", 0.001))
            if not math.isfinite(width_tolerance) or width_tolerance < 0:
                raise ValueError(f"Invalid quad width tolerance for wall property {prop!r}.")
            p, q, r, s = [xyz[node] for node in nodes]
            if (not math.isclose(p[2], q[2], rel_tol=0.0, abs_tol=1e-6)
                    or not math.isclose(r[2], s[2], rel_tol=0.0, abs_tol=1e-6)
                    or r[2] <= p[2] + 1e-6
                    or abs(math.dist(r, s) - geom["edge_ij_m"]) > width_tolerance + 1e-6):
                raise ValueError(f"Wall {obj} requires a lower i–j edge and equal-width upper k–l edge.")
            # Multiple separated axial fibers are required to represent flexure.
            fibers=int(spec.get("macro_fibers",5))
            if fibers<2:raise ValueError("Use at least two separated E_SFI axial fibers; verify discretization convergence")
            commands.append((ops.element, ("E_SFI_MVLEM_3D", tag, *nodes, fibers,
                        "-thick", *[thickness]*fibers, "-width", *[geom["edge_ij_m"]/fibers]*fibers,
                        "-mat", *[fsam]*fibers, "-CoR", float(spec.get("center_of_rotation", _vsv.value("element3d.CoR_default"))),
                        "-ThickMod", float(spec.get("out_of_plane_thickness_modifier", _vsv.value("element3d.ThickMod_default"))),
                        "-Poisson", float(spec.get("poisson_ratio", _vsv.value("element3d.Poisson_default"))),
                        "-Density", 0.0)))
            used_tags.add(tag); wall_count += 1
            element_audit.append({"object": obj, "tag": tag, "category": category, "property": prop,
                                  "opensees_wall_section": target_name,
                                  "nodes": nodes, "area_m2": geom["area_m2"], "thickness_m": thickness,
                                  "fsam_material_tag": fsam, "material_calibration_source": source,
                                  "reference": E_SFI_REFERENCE})

    _reject_existing_area_overlap(ops, original_tags, element_audit, xyz)
    for node in {n for row in element_audit for n in row["nodes"]}:
        if math.dist(ops.nodeCoord(node), xyz[node]) > 1e-6:
            raise ValueError(f"Active OpenSees node {node} differs from the selected ETABS coordinates.")

    if floor_shells and floor_count == 0:
        warnings.append("No FLOOR area quads were instantiated.")
    if nonlinear_wall_panels and wall_count == 0:
        warnings.append("No SHEAR WALL area quads were instantiated.")
    if floor_count and nonlinear_wall_panels and not cfg.get("floor_shell_nonlinearity_verified", False):
        warnings.append("Floor ShellDKGQ sections are elastic; they do not model nonlinear RC slab cracking/yielding.")
    warnings += [
        "Area loads and seismic mass are not applied by this function. Use a reconciled load ledger and merge nodal mass once.",
        "ETABS wall panels are preserved as separate quads, including any absent panel/opening; confirm wall object connectivity and local winding in the exported HTML before analysis.",
        "Rigid diaphragms plus shell slabs need a deliberate compatibility/constraint review. Do not assign both shell mass and master-node mass for the same weight.",
        "E-SFI wall panels require an OpenSees build with E_SFI_MVLEM_3D, FSAM, ConcreteCM and SteelMPF; run a material and single-panel benchmark before full-building NLTHA.",
    ]
    report = {"source_topology": str(sources['topology'].resolve()),
              "source_area_assignment_audit": str(sources['assignments'].resolve()),
              "source_sha256": source_sha256,
              "area_element_method": "ETABS four-node area mesh; missing wall panels remain gaps",
              "floor_shell_formulation": "linear ElasticMembranePlateSection + ShellDKGQ; no shell mass",
              "wall_panel_formulation": "nonlinear E_SFI_MVLEM_3D with multiple axial macro-fibers per exported ETABS wall quad",
              "floor_shell_count": floor_count, "nonlinear_wall_panel_count": wall_count,
              "element_audit": element_audit, "warnings": warnings, "analysis_ready": False}
    if any(sha256_file(path) != source_sha256[role] for role, path in sources.items()):
        raise ValueError('Area source files changed during instantiation preflight')
    audit_path.parent.mkdir(parents=True,exist_ok=True)
    for command, arguments in commands:
        command(*arguments)
    audit_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def calculate_area_seismic_mass_contribution(*, load_assignment_csv: str | Path,
                                              topology_json: str | Path,
                                              pattern_factors: dict[str, float],
                                              gravity_m_s2: float = GRAVITY_M_S2,
                                              raw_force_to_kN: float = 1.0) -> dict[int, float]:
    """Compute area-load-derived nodal translational mass in kN*s²/m.

    This returns only the selected area-load contribution. The caller must add
    ETABS frame/wall self-weight and other mass sources, reconcile the sum to
    the ETABS seismic-weight report, then assign the combined nodal masses.
    `pattern_factors` must implement the chosen NBC 105:2025 Table 5-1 factors
    and must not include Roof Live. No ETABS units/factors are inferred.

    [REF NBC105-2025 §5.2 Table 5-1, printed p. 30]
    """
    if gravity_m_s2 <= 0 or raw_force_to_kN <= 0:
        raise ValueError("g and raw-force conversion to kN must be positive.")
    node_map, _ = _load_topology(topology_json)
    etabs_to_tag = {str(n["etabs_point_name"]): int(n["opensees_node_tag"])
                    for n in json.loads(Path(topology_json).read_text(encoding="utf-8-sig")).get("node_map", [])}
    masses: dict[int, float] = {}
    with Path(load_assignment_csv).open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            pattern = str(row.get("pattern", "")).strip()
            if pattern not in pattern_factors:
                continue
            if pattern.casefold() == "roof live":
                raise ValueError("NBC 105:2025 Table 5-1 excludes roof live load from seismic weight.")
            down_force = -_area_global_vertical_force(row) * raw_force_to_kN
            if down_force < 0:
                raise ValueError(f"Area {row.get('object')} / {pattern} is upward; reconcile its seismic-weight treatment instead of taking an absolute value.")
            factor = float(pattern_factors[pattern])
            if factor < 0:
                raise ValueError("Seismic mass factors must be non-negative.")
            try:
                etabs_names = ast.literal_eval(row["node_names"])
            except Exception as exc:
                raise ValueError(f"Cannot parse area-load ETABS node list for area {row.get('object')}: {exc}") from exc
            if len(etabs_names) != 4:
                raise ValueError(f"Area-load object {row.get('object')} does not have four corner nodes.")
            nodal_mass = down_force * factor / gravity_m_s2 / 4.0
            for name in etabs_names:
                tag = etabs_to_tag.get(str(name))
                if tag is None or tag not in node_map:
                    raise ValueError(f"ETABS area-load node {name} is missing from the exported topology map.")
                masses[tag] = masses.get(tag, 0.0) + nodal_mass
    return masses


def _area_global_vertical_force(row):
    """Return signed global Fz; CSI 6 is +Z and 10 is gravity (-Z).

    The converter has already normalized total_force_raw_units to global Z.
    Never negate that total a second time. Check older exports against the
    original signed pressure when available so an old abs(value) error fails.
    """
    direction = str(row.get("direction_code", "")).strip().casefold().replace(" ", "")
    if str(row.get("coordinate_system", "")).strip().casefold() != "global" or direction not in ("6", "globalz", "10", "gravity"):
        raise ValueError(f"Area {row.get('object')} is not a global-Z or Gravity assignment.")
    force = float(row["total_force_raw_units"])
    if not math.isfinite(force):
        raise ValueError("Area vertical force must be finite.")
    if str(row.get("value", "")).strip() and str(row.get("area_m2", "")).strip():
        expected = float(row["value"]) * float(row["area_m2"]) * (-1 if direction in ("10", "gravity") else 1)
        if not math.isclose(force, expected, rel_tol=1e-8, abs_tol=1e-8):
            raise ValueError("Area force sign/magnitude disagrees with signed ETABS pressure; re-export with the updated converter.")
    return force


def apply_etabs_area_uniform_loads(ops, *, load_assignment_csv: str | Path,
                                   topology_json: str | Path,
                                   pattern_specs: dict[str, dict[str, float]],
                                   raw_force_to_kN: float,
                                   allowed_categories: tuple[str, ...] = ("FLOOR",)) -> dict[str, Any]:
    """Apply selected ETABS global-Z area loads as four-corner nodal loads.

    `pattern_specs` is explicit, for example ``{"Dead": {"pattern_tag": 901,
    "time_series_tag": 901, "factor": 1.0}}``. Verify `raw_force_to_kN` from
    the active ETABS units and select factors for the particular gravity/P-Δ
    case yourself. This applies only extracted area loads; it does not infer
    member/wall self-weight or combine the sources automatically.

    [REF docs/source/components/sections/area_elements.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]
    """
    if raw_force_to_kN <= 0:
        raise ValueError("raw_force_to_kN must be a positive, user-verified conversion factor.")
    data = json.loads(Path(topology_json).read_text(encoding="utf-8-sig"))
    etabs_to_tag = {str(n["etabs_point_name"]): int(n["opensees_node_tag"])
                    for n in data.get("node_map", [])}
    records = {str(e.get("etabs_object")): e for e in data.get("elements", [])
               if e.get("dimension") == "area_polygon"}
    if not etabs_to_tag or not records:
        raise ValueError("Topology JSON needs node_map and four-node area_polygon records.")
    get_patterns = getattr(ops, "getLoadPatternTags", None) or getattr(ops, "getPatterns", None)
    existing_lp = set(int(x) for x in (get_patterns() if callable(get_patterns) else []))
    existing_ts = set(int(x) for x in (ops.getTimeSeriesTags() if hasattr(ops, "getTimeSeriesTags") else []))
    for name, spec in pattern_specs.items():
        lp, ts = int(spec["pattern_tag"]), int(spec["time_series_tag"])
        if lp <= 0 or ts <= 0 or lp in existing_lp or ts in existing_ts:
            raise ValueError(f"Area-load pattern/time-series tags must be positive and unused; conflict for {name!r}.")
        if not math.isfinite(float(spec["factor"])):
            raise ValueError(f"Area-load factor for {name!r} must be finite.")
        existing_lp.add(lp); existing_ts.add(ts)
    allowed = {str(c).strip().upper() for c in allowed_categories}
    totals: dict[str, float] = {name: 0.0 for name in pattern_specs}
    applied_rows = 0
    # Validate and group all rows before changing the live domain.
    grouped = {name: [] for name in pattern_specs}
    with Path(load_assignment_csv).open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            name = str(row.get("pattern", "")).strip()
            if name not in pattern_specs:
                continue
            vertical_force = _area_global_vertical_force(row)
            rec = records.get(str(row.get("object", "")).strip())
            if rec is None:
                raise ValueError(f"Area-load object {row.get('object')} is absent from exported topology.")
            if str(rec.get("category", "")).upper() not in allowed:
                continue
            try:
                etabs_names = ast.literal_eval(row["node_names"])
            except Exception as exc:
                raise ValueError(f"Cannot parse ETABS point list for area {row.get('object')}: {exc}") from exc
            if len(etabs_names) != 4:
                raise ValueError(f"Area-load object {row.get('object')} needs exactly four corner points.")
            force_kN = vertical_force * raw_force_to_kN * float(pattern_specs[name]["factor"])
            nodal = force_kN / 4.0
            for point in etabs_names:
                node = etabs_to_tag.get(str(point))
                if node is None:
                    raise ValueError(f"ETABS point {point} from area {row.get('object')} is not mapped to an OpenSees node.")
                grouped[name].append((node, nodal))
            totals[name] += force_kN
            applied_rows += 1
    # OpenSees load() adds to the current Plain pattern: create each pattern
    # immediately before applying that pattern's own loads.
    for name, spec in pattern_specs.items():
        ops.timeSeries("Linear", int(spec["time_series_tag"]))
        ops.pattern("Plain", int(spec["pattern_tag"]), int(spec["time_series_tag"]))
        for node, nodal in grouped[name]:
            ops.load(node, 0.0, 0.0, nodal, 0.0, 0.0, 0.0)
    return {"applied_area_rows": applied_rows, "total_vertical_force_kN_by_pattern": totals,
            "patterns_and_factors": pattern_specs, "allowed_categories": sorted(allowed),
            "raw_force_to_kN": raw_force_to_kN,
            "coverage_note": "Area loads only; member/wall self-weight, complete ETABS story weights, and seismic mass still require separate accounting.",
            "analysis_ready": False}


def model_area_directory(export_dir):
    """Canonical model-owned area outputs; read-only and idempotent.

    [REF docs/source/components/sections/area_elements.py.md]
    Accepts the export root, 02_MODEL, AREA_INTEGRATION or their ZIP
    descendants. Never create nested 02_MODEL/02_MODEL or 07_EXPORT_ZIP
    siblings. Existing historical ZIPs are not moved or deleted.
    """
    from components.inputs.output_layout import export_root_for
    selected=Path(export_dir).expanduser()
    if any(p.is_symlink() for p in (selected,*selected.parents)):
        raise ValueError('Refusing symlinked model output selection')
    root=export_root_for(selected)
    target=root/'02_MODEL'/'AREA_INTEGRATION'
    if any(p.is_symlink() for p in (root,root/'02_MODEL',target)):
        raise ValueError('Refusing symlinked area output destination')
    return target


def export_area_integration_inventory(*, topology_json, area_assignment_csv,
                                      config_json, output_dir):
    """Source-only Excel + JSON inventory; does not mutate an OpenSees model.

    A four-node topology preview is not equivalent to instantiating a solver
    element and cannot prove calibrated FSAM material tags, floor loading,
    mass accounting, gravity load path or seismic verification.

    [REF components/sections/area_elements.py _load_topology/_quad_geometry]
    [REF docs/REF_TAG_CONVENTION.md] Source-only audit, not design approval.
    """
    from datetime import datetime, timezone
    from uuid import uuid4
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    paths={name:Path(value).expanduser() for name,value in
           [('topology',topology_json),('area_assignments',area_assignment_csv),('config',config_json)]}
    for name,path in paths.items():
        if any(part.is_symlink() for part in (path,*path.parents)):
            raise ValueError(f'Refusing linked area inventory source: {name}')
        if not path.is_file():
            raise FileNotFoundError(f'{name} does not exist: {path}')
    paths={name:path.absolute() for name,path in paths.items()}
    checksums={name:sha256_file(path) for name,path in paths.items()}
    xyz,records=_load_topology(paths['topology'])
    assignments=_area_assignments(paths['area_assignments'])
    cfg=json.loads(paths['config'].read_text(encoding='utf-8-sig'))
    if not isinstance(cfg,dict):
        raise ValueError('Area integration config must be a JSON object')
    if checksums!={name:sha256_file(path) for name,path in paths.items()}:
        raise ValueError('Area source changed while reading inventory')
    # A new review must not overwrite a prior inventory with the same topology.
    case=checksums['topology'][:10]+'_'+uuid4().hex
    base=model_area_directory(output_dir)
    excel=base/'excel';json_dir=base/'json'
    if any(p.is_symlink() for p in (excel,json_dir,base/'07_EXPORT_ZIP')):
        raise ValueError('Refusing linked area inventory output directory')
    excel.mkdir(parents=True,exist_ok=True);json_dir.mkdir(parents=True,exist_ok=True)
    wb=Workbook();summary=wb.active;summary.title='Summary'
    summary.append(['Field','Value'])
    for row in [
        ('Run scope','SOURCE TOPOLOGY INVENTORY ONLY — no native solver was run'),
        ('Analysis acceptance','NOT VERIFIED / NOT APPROVED'),
        ('Topology SHA256',checksums['topology']),
        ('Area assignment CSV SHA256',checksums['area_assignments']),
        ('Area integration config SHA256',checksums['config']),
        ('Source reviewed by user',str(cfg.get('source_reviewed_by_user') is True)),
        ('Node count in topology',len(xyz)),
        ('Area polygon objects',sum(rec.get('dimension')=='area_polygon' for rec in records)),
        ('Mesh semantics','These are exported ETABS source quads, NOT newly subdivided ShellMITC4 floor mesh'),
        ('Optional standalone build','Predefine nodes and materials, then add selected areas only to an unmeshed region'),
        ('Floor formulation','ElasticMembranePlateSection + ShellDKGQ; no automatic gravity loads or mass'),
        ('Wall formulation','E-SFI-MVLEM-3D; reviewed FSAM and nonlinear material definitions required'),
        ('Complete-model workflow','Use this inventory for review. The complete builder already creates its own floor and wall mesh'),
        ('Load path','Separate full-gravity 1D+1L, seismic preload, and mass; compare native ETABS reactions'),
        ('Source topology',str(paths['topology'])),
        ('Source area assignments',str(paths['area_assignments'])),
        ('Area config',str(paths['config']))
    ]:summary.append(row)
    areas=wb.create_sheet('Area objects')
    areas.append(['ETABS area object','Category','Reserved topology tag','Section property','Node tags',
                  'Area m2','Normal Z','Warp m','Validation','Note','Storey','Source material','Physical thickness m'])
    errors=[];counts={'FLOOR':0,'SHEAR WALL':0,'OTHER':0}
    for rec in records:
        if rec.get('dimension')!='area_polygon':continue
        obj=str(rec.get('etabs_object',''));cat=str(rec.get('category','')).upper()
        counts[cat if cat in counts else 'OTHER']+=1
        tags=[int(n) for n in rec.get('node_tags',[])]
        val='GEOMETRY CHECK ONLY';area=None;nz=None;warp=None;note=''
        try:
            geom=_quad_geometry(tags,xyz,horizontal=(cat=='FLOOR'))
            area=geom['area_m2'];nz=geom['normal_z'];warp=geom['warpage_m']
        except (ValueError,TypeError,KeyError) as exc:
            val='INVALID GEOMETRY';note=str(exc);errors.append(dict(object=obj,error=note))
        source=assignments.get(obj,{})
        prop=str(source.get('assigned_property',''))
        if not prop:
            val='MISSING SOURCE PROPERTY' if val!='INVALID GEOMETRY' else val
            note=(note+'; ' if note else '')+'No area section assignment'
        areas.append([obj,cat,rec.get('opensees_element_tag') or rec.get('element_tag'),
                      prop,','.join(map(str,tags)),area,nz,warp,val,note,rec.get('storey_number'),
                      source.get('material_name'),
                      float(source['thickness_m']) if source.get('thickness_m') else None])
    warnings=wb.create_sheet('Engineering limitations')
    for title in [
        'This workbook documents source topology and property assignments only.',
        'Area element integration adds finite elements to an existing OpenSees domain. It is NOT a model converter or complete NLTHA.',
        'Floor ShellDKGQ is linear elastic under ElasticMembranePlateSection; nonlinear RC slab response is not supplied.',
        'FSAM material tags must be previously defined and calibrated. A config name is not physical validation.',
        'Opening gaps are intentionally preserved; coupling beams/junctions need independent modeling checks.',
        'The complete model already creates its floor and wall mesh. The optional builder refuses overlapping existing shells or wall panels.',
        'Area loads and seismic mass are separate operations; neither is applied by instantiate_area_elements.',
        'Check exact source joint IDs, element tags, units, element winding, section mapping and restraints.',
        'For seismic cases, verify 100% dead + occupation-specific fractions of live and 0% roof live per NBC 105:2025 Table 5-1.',
        'Separate gravity and mass ledgers and do not infer support reactions from nodal Q/4 loads.',
        'Relevant source: https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/ShellMITC4.html',
        'Relevant wall research: https://doi.org/10.1016/j.engstruct.2023.116700'
    ]:warnings.append([title])
    for ws in (summary,areas,warnings):
        ws.freeze_panes='A2';ws.sheet_view.showGridLines=False
        if ws==areas:ws.auto_filter.ref=ws.dimensions
        for c in ws[1]:
            c.font=Font(color='FFFFFF',bold=True)
            c.fill=PatternFill('solid',fgColor='183153')
        for i in range(1,ws.max_column+1):
            ws.column_dimensions[get_column_letter(i)].width=min(72,max(20,len(str(ws.cell(1,i).value or ''))+6))
    summary.column_dimensions['A'].width=36;summary.column_dimensions['B'].width=100
    warnings.column_dimensions['A'].width=145
    out=excel/f'Area_Integration_Inventory_{case}.xlsx'
    manifest={
        'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'source_paths':{name:str(path) for name,path in paths.items()},
        'sha256':checksums,'source_quad_counts':counts,'node_count':len(xyz),
        'geometry_errors':errors,'excel_path':str(out),
        'status':'SOURCE_ONLY_NOT_SOLVER_OR_DESIGN_VALIDATED',
        'analysis_ready':False}
    json_path=json_dir/f'Area_Integration_Inventory_{case}.json'
    # Bind the ZIP to the bytes used by the inventory, rather than allowing
    # the archive publisher to silently adopt newer source bytes.
    from components.inputs.evidence_archive import publish_case_evidence_zip
    source_entries={
        'topology':'00_INPUT_SOURCE/OpenSees_Element_Connectivity.json',
        'area_assignments':'00_INPUT_SOURCE/OpenSees_Area_Section_Assignment_Audit.csv',
        'config':'00_INPUT_SOURCE/OpenSees_Area_Model_Config_V116.json',
    }
    excel_entry='02_MODEL/AREA_INTEGRATION/excel/'+out.name
    json_entry='02_MODEL/AREA_INTEGRATION/json/'+json_path.name
    created=[]
    published=False
    try:
        with out.open('xb') as stream:
            created.append(out)
            wb.save(stream)
        with json_path.open('x',encoding='utf-8') as stream:
            created.append(json_path)
            json.dump(manifest,stream,indent=2)
        files=[(entry,paths[role]) for role,entry in source_entries.items()]
        files.extend([(excel_entry,out),(json_entry,json_path)])
        expected_sha256={entry:checksums[role] for role,entry in source_entries.items()}
        expected_sha256.update({excel_entry:sha256_file(out),json_entry:sha256_file(json_path)})
        publish_case_evidence_zip(
            base, filename=f'Area_Integration_Inventory_{case}.zip',
            status='SOURCE_ONLY_TOPOLOGY_NOT_NATIVE_SOLVER_VALIDATED',
            files=files,expected_sha256=expected_sha256,overwrite=False)
        published=True
    finally:
        wb.close()
        if not published:
            # Only remove files created by this attempt, never prior evidence.
            for target in reversed(created):
                target.unlink(missing_ok=True)
    return out,json_path



def inspect_instantiated_area_evidence(*, config_json):
    """Read-only distinction between source inventory and saved area elements.

    This is a GUI explanation, NOT an instantiation, source approval, material
    validation, or ZIP acceptance check. package_area_instantiation_audit
    remains the authoritative count/source/tag verification before export.
    [REF docs/source/components/sections/area_elements.py.md]
    """
    config_path=Path(config_json).expanduser().resolve()
    if not config_path.is_file():
        raise FileNotFoundError('Area integration config does not exist: '+str(config_path))
    cfg=json.loads(config_path.read_text(encoding='utf-8-sig'))
    if not isinstance(cfg,dict):
        raise ValueError('Area integration config must be a JSON object')
    audit=_area_audit_path(config_path, cfg)
    # A file on disk can still be stale or forged. Its physical solver/source
    # identity is established ONLY by the existing packaging validator.
    exists=audit.is_file()
    wall_definitions=cfg.get('opensees_wall_sections') or {}
    if not isinstance(wall_definitions,dict):
        raise ValueError('opensees_wall_sections must be a dictionary')
    missing=[]
    for name,definition in wall_definitions.items():
        tag=definition.get('fsam_material_tag') if isinstance(definition,dict) else None
        try:
            valid=int(tag)>0 if tag is not None and not isinstance(tag,bool) else False
        except (TypeError,ValueError):
            valid=False
        if not valid:missing.append(str(name))
    reviewed=cfg.get('source_reviewed_by_user') is True
    guidance=(
        'Source inventory and an assembled elastic ShellMITC4 mesh do not '
        'automatically produce this optional area-instantiation audit. '
        'Do not add duplicate floor or wall elements to an already assembled '
        'OpenSees model. Review the original ETABS source, define and validate '
        'real project FSAM/ConcreteCM/SteelMPF materials, then run the '
        'area-instantiation helper only in a compatible model without those '
        'elements and preserve its source-matched report. A saved report is '
        'not proof of gravity, nonlinear convergence or design acceptance.'
    )
    return {
        'status':('SAVED_REPORT_PRESENT_NOT_VALIDATED' if exists else
                  'SOURCE_ONLY_NO_INSTANTIATION_REPORT'),
        'report_path':str(audit),
        'saved_report_present':bool(exists),
        'source_reviewed_by_user':reviewed,
        'missing_fsam_targets':sorted(missing),
        'analysis_ready':False,
        'engineering_accepted':False,
        'guidance':guidance,
    }


def package_area_instantiation_audit(*, topology_json, area_assignment_csv,
                                     config_json, output_dir):
    """[REF docs/source/components/sections/area_elements.py.md]
    Export evidence of already-instantiated area panels, without running a solver.

    A valid saved area-instantiation report is required. The source-only Excel
    inventory is a separate package and is not mistaken for this report.
    The ZIP is NOT an ETABS physical equivalence or NLTHA acceptance certificate.
    """
    from components.inputs.evidence_archive import publish_case_evidence_zip
    raw_paths={'topology':Path(topology_json).expanduser(),
               'assignments':Path(area_assignment_csv).expanduser(),
               'config':Path(config_json).expanduser()}
    for role,path in raw_paths.items():
        if not path.is_file() or path.is_symlink():
            raise FileNotFoundError('Missing or linked '+role+' input: '+str(path))
    cfg=json.loads(raw_paths['config'].read_text(encoding='utf-8-sig'))
    report_path=_area_audit_path(raw_paths['config'], cfg)
    if not report_path.is_file():
        raise FileNotFoundError('No instantiated area element audit to export: '+str(report_path))
    report_sha = sha256_file(report_path)
    report=json.loads(report_path.read_text(encoding='utf-8-sig'))
    if not isinstance(report,dict):
        raise ValueError('Area element audit must be an object')
    if (str(Path(str(report.get('source_topology',''))).expanduser().resolve())
            !=str(raw_paths['topology'].resolve()) or
        str(Path(str(report.get('source_area_assignment_audit',''))).expanduser().resolve())
            !=str(raw_paths['assignments'].resolve())):
        raise ValueError('Saved area-instantiation audit belongs to different topology/assignment sources')
    areas=report.get('element_audit')
    if not isinstance(areas,list):
        raise ValueError('No detailed area element records in saved instantiation audit')
    floor=int(report.get('floor_shell_count',0))
    wall=int(report.get('nonlinear_wall_panel_count',0))
    if floor<0 or wall<0 or floor+wall==0 or len(areas)!=floor+wall:
        raise ValueError('Saved area element counts are missing, zero, or inconsistent')
    tags=[int(item['tag']) for item in areas]
    if len(set(tags))!=len(tags):
        raise ValueError('Duplicate OpenSees element tag in saved area audit')
    if (sum(str(item.get('category','')).upper()=='FLOOR' for item in areas)!=floor or
        sum(str(item.get('category','')).upper()=='SHEAR WALL' for item in areas)!=wall):
        raise ValueError('Area element categories disagree with recorded counts')
    recorded_sha = report.get('source_sha256')
    if not isinstance(recorded_sha, dict):
        raise ValueError('Saved area audit has no source digests. Generate a new audit in a compatible model.')
    archive_names = {
        'topology': '00_INPUT_SOURCE/OpenSees_Element_Connectivity.json',
        'assignments': '00_INPUT_SOURCE/OpenSees_Area_Section_Assignment_Audit.csv',
        'config': '00_INPUT_SOURCE/OpenSees_Area_Model_Config_V116.json',
    }
    mapping = _section_mapping_path(raw_paths['config'], cfg)
    if mapping is not None:
        raw_paths['section_mapping'] = mapping
        archive_names['section_mapping'] = '00_INPUT_SOURCE/Section_Mapping.json'
    if recorded_sha != {role: sha256_file(path) for role, path in raw_paths.items()}:
        raise ValueError('Area source files changed since instantiation. Select the original inputs or generate a new audit.')
    report_name = '02_MODEL/AREA_INTEGRATION/INSTALLED_ELEMENTS/' + report_path.name
    files = [(archive_names[role], path) for role, path in raw_paths.items()]
    files.append((report_name, report_path))
    expected_sha256 = {archive_names[role]: recorded_sha[role] for role in raw_paths}
    expected_sha256[report_name] = report_sha
    base=model_area_directory(output_dir)
    base.mkdir(parents=True,exist_ok=True)
    return publish_case_evidence_zip(
        base,
        filename='Area_Instantiated_Elements_'+report_sha[:12]+'.zip',
        status='SAVED_ELEMENT_INSTANTIATION_REPORT_NOT_ANALYSIS_ACCEPTANCE',
        files=files, expected_sha256=expected_sha256)


def area_output_directory(export_dir=None, *, topology_json=None, generated_output=None):
    """Resolve the existing area-integration output folder for GUI browsing.

    [REF docs/source/components/sections/area_elements.py.md] This is purely
    navigational: never create folders, run analysis, or infer calibration.
    """
    if generated_output:
        generated=Path(generated_output).expanduser().resolve()
        if generated.is_file():
            return generated.parent
    if export_dir:
        export=Path(export_dir).expanduser().resolve()
    elif topology_json:
        export=Path(topology_json).expanduser().resolve().parent
    else:
        raise ValueError("Select an ETABS export directory or topology JSON")
    target=model_area_directory(export)
    source_root=target.parent.parent
    if not source_root.is_dir():
        raise FileNotFoundError(f"Selected ETABS export folder is absent: {source_root}")
    return target if target.is_dir() else source_root


def default_area_integration_script_path(export_dir):
    """Suggested working-call path (not an approval to execute FSAM walls).

    Always keep the generated, disabled-by-default Python call under the
    selected case's 02_MODEL/AREA_INTEGRATION/PYTHON directory.

    [REF docs/source/components/sections/area_elements.py.md]
    """
    area_root=model_area_directory(export_dir)
    target=area_root/"PYTHON"/"OpenSees_Area_Integration_Call_V116.py"
    if any(p.is_symlink() for p in (target.parent,target)):
        raise ValueError("Refusing linked area-integration Python output")
    return target


def launch_area_integration_gui(parent=None, export_dir=None):
    """Write a reviewed area-stage call for insertion into the model builder. [REF docs/source/components/sections/area_elements.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]"""
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    win = tk.Toplevel(parent) if parent else tk.Tk()
    win.title("ETABS area mesh → OpenSeesPy | floors + nonlinear walls")
    win.geometry("1050x580")
    win.minsize(850, 470)
    paths = {key: tk.StringVar() for key in ("topology", "audit", "config", "output")}
    if export_dir is not None:
        folder=Path(export_dir).expanduser().resolve()
        for key,name in (('topology','OpenSees_Element_Connectivity.json'),('audit','OpenSees_Area_Section_Assignment_Audit.csv'),('config','OpenSees_Area_Model_Config_V116.json')):
            if (folder/name).is_file(): paths[key].set(str(folder/name))
    rows = (
        ("ETABS topology JSON", "topology", "Select OpenSees_Element_Connectivity.json"),
        ("Area section audit CSV", "audit", "Select OpenSees_Area_Section_Assignment_Audit.csv"),
        ("Reviewed integration config", "config", "Select OpenSees_Area_Model_Config_V116.json"),
    )
    root = ttk.Frame(win, padding=14); root.pack(fill="both", expand=True)
    ttk.Label(root, text="Area integration", font=("Segoe UI", 15, "bold")).pack(anchor="w")
    ttk.Label(root, text="Review imported ETABS slab and wall areas, openings, and assigned properties. The complete model builder already creates its own shell mesh for gravity and seismic analysis.", wraplength=940).pack(anchor="w", pady=(6, 12))
    for label, key, title in rows:
        row = ttk.Frame(root); row.pack(fill="x", pady=4)
        ttk.Label(row, text=label, width=28).pack(side="left")
        ttk.Entry(row, textvariable=paths[key]).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="Browse…", command=lambda k=key, t=title: paths[k].set(filedialog.askopenfilename(title=t, parent=win, filetypes=[("JSON/CSV", "*.json *.csv"), ("All files", "*.*")]))).pack(side="left", padx=5)
    ttk.Label(root, text="The starter config is deliberately unapproved: set source_reviewed_by_user=true only after confirming ETABS units and material/property assignments, then provide calibrated FSAM tags and citations. Area load and seismic mass remain a separate, reconciled stage.", wraplength=1000, foreground="#8a3412").pack(anchor="w", pady=10)
    floors = tk.BooleanVar(value=False)
    walls = tk.BooleanVar(value=True)
    ttk.Checkbutton(root,text="Add floor ShellDKGQ elements (leave off if floors already exist)",variable=floors).pack(anchor="w")
    ttk.Checkbutton(root,text="Add nonlinear wall panels",variable=walls).pack(anchor="w")
    ttk.Label(root,text="Use the optional script for a custom OpenSees model with an unmeshed target region. It checks for overlapping panels before adding elements. The complete-model load and mass ledgers are handled in the gravity and seismic stages.",wraplength=1000).pack(anchor="w")
    def write_call():
        if not all(paths[k].get().strip() for k in ("topology", "audit", "config")):
            messagebox.showerror("Select inputs", "Choose the topology JSON, area section audit CSV and reviewed config JSON.", parent=win); return
        folder=Path(export_dir).resolve() if export_dir else Path(paths["topology"].get()).resolve().parent
        suggested=default_area_integration_script_path(folder)
        suggested.parent.mkdir(parents=True,exist_ok=True)
        target = filedialog.asksaveasfilename(
            title="Save area integration call (recommended 02_MODEL/AREA_INTEGRATION/PYTHON)",
            parent=win, defaultextension=".py",
            initialdir=str(suggested.parent),
            initialfile=suggested.name,
            filetypes=[("Python files", "*.py")])
        if not target: return
        target=Path(target).expanduser().resolve()
        if target.suffix.lower()!=".py":
            messagebox.showerror("Invalid extension","Area integration call must end in .py",parent=win)
            return
        if target.exists() and target.is_symlink():
            messagebox.showerror("Unsafe output","Refusing linked Python output file",parent=win)
            return
        target.parent.mkdir(parents=True,exist_ok=True)
        def q(value): return repr(str(Path(value).expanduser().resolve()))
        source = (
            "# Add this block after model nodes and required materials are defined.\n"
            "# Execution is deliberately OFF until the ETABS area inputs are reviewed.\n"
            "AREA_STAGE_EXECUTION = False\n"
            "if AREA_STAGE_EXECUTION:\n"
            "    from OpenSees_Area_Element_Integration_V116 import (instantiate_area_elements,\n"
            "        apply_etabs_area_uniform_loads, calculate_area_seismic_mass_contribution)\n"
            f"    AREA_REPORT = instantiate_area_elements(ops, topology_json={q(paths['topology'].get())},\n"
            f"        area_assignment_csv={q(paths['audit'].get())}, config_json={q(paths['config'].get())},\n"
            f"        floor_shells={floors.get()!r}, nonlinear_wall_panels={walls.get()!r})\n"
            "    print(AREA_REPORT)\n"
            "\n"
            "# Optional area gravity load transfer — set only after confirming ETABS raw units,\n"
            "# load signs, and the factors for this exact gravity/P-Delta case:\n"
            "# AREA_LOADS = apply_etabs_area_uniform_loads(ops, load_assignment_csv=r'PATH_TO_OpenSees_Load_Assignments.csv',\n"
            "#     topology_json=r'PATH_TO_OpenSees_Element_Connectivity.json', raw_force_to_kN=USER_VERIFIED_FACTOR,\n"
            "#     pattern_specs={'Floor Finish': {'pattern_tag': 901, 'time_series_tag': 901, 'factor': USER_FACTOR},\n"
            "#                    'Partition': {'pattern_tag': 902, 'time_series_tag': 902, 'factor': USER_FACTOR},\n"
            "#                    'Live': {'pattern_tag': 903, 'time_series_tag': 903, 'factor': USER_FACTOR}})\n"
            "# AREA_MASS_NODAL = calculate_area_seismic_mass_contribution(load_assignment_csv=r'PATH_TO_OpenSees_Load_Assignments.csv',\n"
            "#     topology_json=r'PATH_TO_OpenSees_Element_Connectivity.json',\n"
            "#     pattern_factors={'Floor Finish': 1.0, 'Partition': 1.0, 'Live': NBC105_VERIFIED_LL_FACTOR},\n"
            "#     raw_force_to_kN=USER_VERIFIED_FACTOR)\n"
            "# Merge AREA_MASS_NODAL with frame/wall self-weight and all other ETABS mass sources,\n"
            "# reconcile every floor to the ETABS seismic-weight report, then assign combined nodal mass once.\n"
        )
        # Save only the disabled-by-default source template; do not execute
        # it or alter the original ETABS source/assembled model.
        Path(target).write_text(source, encoding="utf-8")
        paths["output"].set(target)
        messagebox.showinfo("Integration call created", f"Review and insert this block into your model-builder after all ETABS nodes and FSAM materials are defined:\n\n{target}\n\nThis helper does not create gravity loads, total seismic mass, P-Delta preload, or an NLTHA-ready model.", parent=win)
    def export_inventory():
        if not all(paths[k].get().strip() for k in ("topology","audit","config")):
            messagebox.showerror('Source files required','Select topology, section audit and config.',parent=win);return
        try:
            destination=Path(export_dir).resolve() if export_dir else Path(paths['topology'].get()).resolve().parent
            workbook,manifest=export_area_integration_inventory(
                topology_json=paths['topology'].get(),
                area_assignment_csv=paths['audit'].get(),
                config_json=paths['config'].get(),output_dir=destination)
            zipfile=model_area_directory(destination)/'07_EXPORT_ZIP'/(
                workbook.stem+'.zip')
            messagebox.showinfo('Source inventory + ZIP saved',
                f'Excel: {workbook}\nJSON: {manifest}\nZIP: {zipfile}\n\nSource inventory saved for review.',parent=win)
        except Exception as exc:messagebox.showerror('Area inventory',str(exc),parent=win)
    ttk.Button(root,text="Export area inventory (Excel + JSON + ZIP)",command=export_inventory).pack(anchor="w",pady=4)
    ttk.Button(root, text="Save inactive area script", command=write_call).pack(anchor="w", pady=4)
    def export_instantiated_evidence():
        if not all(paths[k].get().strip() for k in ('topology','audit','config')):
            messagebox.showerror('Source inputs required',
                'Select source topology, assignment CSV and the area config.',parent=win)
            return
        try:
            evidence=inspect_instantiated_area_evidence(
                config_json=paths['config'].get())
            if not evidence['saved_report_present']:
                blockers=[]
                if not evidence['source_reviewed_by_user']:
                    blockers.append('ETABS source review is not approved in the selected config.')
                if evidence['missing_fsam_targets']:
                    blockers.append('Missing project FSAM material tag for: '+
                                    ', '.join(evidence['missing_fsam_targets']))
                messagebox.showwarning(
                    'No saved area-instantiation report',
                    '\n'.join(['Use Export area inventory for the current ETABS evidence.',
                               '', *blockers, '', 'Expected report', evidence['report_path']]),
                    parent=win)
                return
            destination=Path(export_dir).resolve() if export_dir else Path(paths['topology'].get()).resolve().parent
            archive=package_area_instantiation_audit(
                topology_json=paths['topology'].get(),
                area_assignment_csv=paths['audit'].get(),
                config_json=paths['config'].get(),output_dir=destination)
            messagebox.showinfo('Instantiated area evidence ZIP saved',
                f'ZIP: {archive}\n\nSaved element evidence packaged for engineering review.',
                parent=win)
        except Exception as exc:
            messagebox.showerror('Instantiated area ZIP export',str(exc),parent=win)
    ttk.Label(root, text="A saved element ZIP requires a matching audit from the optional area script. Import and elastic mesh review use the source inventory.",wraplength=940).pack(anchor="w",pady=(8,4))
    ttk.Button(root,text='Export saved instantiated element ZIP',
               command=export_instantiated_evidence).pack(anchor='w',pady=4)
    def open_output_folder():
        try:
            import os
            import subprocess
            import sys
            selected=area_output_directory(export_dir,
                topology_json=paths["topology"].get().strip() or None,
                generated_output=paths["output"].get().strip() or None)
            if sys.platform=="win32":
                os.startfile(str(selected))
            elif sys.platform=="darwin":
                subprocess.Popen(["open",str(selected)])
            else:
                subprocess.Popen(["xdg-open",str(selected)])
        except Exception as exc:
            messagebox.showerror("Open output folder",str(exc),parent=win)
    ttk.Button(root,text="Open output folder",command=open_output_folder).pack(anchor="w",pady=4)
    ttk.Label(root, text="E-SFI-MVLEM-3D formulation: Kolozvari, Lopez & Massone (2023), doi:10.1016/j.engstruct.2023.116700. NBC 105:2025 §9.3.1.1 covers nonlinear modeling. Annex A §§5.5–5.6 cover coupling beams and wall openings. ShellMITC4 with an elastic plate section models a linear floor panel.", wraplength=1000).pack(anchor="w", pady=(8, 0))
    return win

