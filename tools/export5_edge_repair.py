"""Restore source-audited Export 5 shell contacts in an isolated native assembly.

[REF docs/source/tools/export5_edge_repair.py.md]
"""

from collections import Counter, defaultdict, deque
import csv
import math
from pathlib import Path

import numpy as np

from components.inputs.output_contract import atomic_json, write_table


MAP_FILE = "OpenSees_Complete_Element_Map_V118.json"
REPAIR_FILE = "Export5_Edge_Repair_Assignment.json"
TOL = 1e-7
WALL_SLAB = "WALL → SLAB"
WALL_RETURN = "WALL → WALL"
EXPECTED_COUNTS = {WALL_SLAB: 1100, WALL_RETURN: 50}


def read_stations(path):
    groups = defaultdict(lambda: defaultdict(list))
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            relation, node = row["direction"], int(row["opensees_node"])
            if relation not in EXPECTED_COUNTS or row["source_shell_auto_edge"] != "True" or row["host_shell_auto_edge"] != "True":
                raise ValueError(f"Station {node} lacks the verified ETABS wall-edge assignment.")
            groups[relation][node].append(row)
    actual = {key: len(nodes) for key, nodes in groups.items()}
    if actual != EXPECTED_COUNTS or set(groups[WALL_SLAB]) & groups[WALL_RETURN].keys():
        raise ValueError(f"Unexpected building edge repair scope {actual}.")
    return groups


def hosts_for(rows):
    edges = {tuple(sorted(map(int, value.split("-"))))
             for row in rows for value in row["host_native_edges"].split(";")}
    if len(edges) != 1:
        raise ValueError(f"Station {rows[0]['opensees_node']} lacks a unique host edge.")
    return next(iter(edges))


def shell_area(points):
    a, b, c, d = points
    return float((np.linalg.norm(np.cross(b-a, c-a)) + np.linalg.norm(np.cross(c-a, d-a))) / 2)


def shell_edges(data):
    result = defaultdict(list)
    for panel in data["shells"]:
        tags = panel["nodes"]
        for a, b in zip(tags, tags[1:] + tags[:1], strict=True):
            result[tuple(sorted((a, b)))].append(panel)
    return result


def plan_slabs(nodes, xyz, panel_edges, mapping, api):
    planned = []
    for node, rows in sorted(nodes.items()):
        a, b = hosts_for(rows)
        xa, xb, x = xyz[a], xyz[b], xyz[node]
        vector = xb-xa
        f = float((x-xa) @ vector / (vector @ vector))
        if not TOL < f < 1.-TOL or np.linalg.norm(x-xa-f*vector) > TOL:
            raise ValueError(f"Wall node {node} falls outside its verified slab line.")
        candidate_objects = {row["to_etabs_object"] for row in rows}
        triangles = []
        for quad in panel_edges[(a, b)]:
            obj = str(quad["object"])
            if quad["category"] != "FLOOR" or obj not in candidate_objects:
                continue
            if not any(set(api.eleNodes(tag)) == set(quad["nodes"]) for tag in mapping[f"AREA:{obj}"]):
                raise ValueError(f"Audited slab {obj} has no matching native shell at station {node}.")
            for c in set(quad["nodes"]) - {a, b}:
                area = float(np.linalg.norm(np.cross(vector, xyz[c]-xa)) / 2)
                triangles.append((area, obj, c, float(quad["properties"]["E"])))
        if not triangles:
            raise ValueError(f"No host slab triangle for wall node {node}.")
        area, obj, c, elastic_modulus = max(triangles)
        if area <= TOL or not math.isfinite(elastic_modulus) or elastic_modulus <= 0.:
            raise ValueError(f"Invalid host triangle at wall station {node}.")
        # Retain the true barycentric weights of the native slab triangle.
        # The mesh rounds XYZ, so a surveyed edge point can give the third
        # vertex a tiny nonzero weight even though its nominal value is zero.
        b_weight, c_weight = np.linalg.solve(np.column_stack((vector[:2], (xyz[c]-xa)[:2])), (x-xa)[:2])
        if abs(c_weight) > TOL or abs(b_weight-f) > TOL:
            raise ValueError(f"Wall station {node} is too far from the host triangle edge.")
        planned.append(dict(node=node, host_nodes=[a, b, c],
                            weights=[float(1.-b_weight-c_weight), float(b_weight), float(c_weight)],
                            host_object=obj, area_m2=area, host_e_kPa=elastic_modulus,
                            storey=int(rows[0]["storey"])))
    return planned


def split_returns(api, nodes, xyz, mapping, directory, next_node, next_element, read):
    return_objects = defaultdict(dict)
    for node, rows in nodes.items():
        objects = {row["to_etabs_object"] for row in rows}
        if len(objects) != 1:
            raise ValueError(f"Return node {node} has more than one adjacent return object.")
        return_objects[objects.pop()][hosts_for(rows)] = node
    if len(return_objects) != 25 or any(len(ends) != 2 for ends in return_objects.values()):
        raise ValueError("Each of the 25 return strips must have exactly two shared seam stations.")
    layered_path = directory / "Layered_Core_Transfer.json"
    confined_path = directory / "Confined_Wall_Panels.json"
    layered, confined = read(layered_path), read(confined_path)
    default_section = layered["wall_section"]["section_tag"]
    branches = confined["panel_assignments"]
    new_panels, new_nodes = [], []
    for obj, ends in sorted(return_objects.items()):
        z0, z1 = tuple(xyz[node][2] for node in ends.values())
        if abs(z0-z1) > TOL:
            raise ValueError(f"Return wall {obj} has two different seam elevations.")
        section_map = mapping[f"AREA:{obj}"]
        for panel in tuple(section_map):
            a, b, c, d = api.eleNodes(panel)
            lo, hi = xyz[a][2], xyz[d][2]
            if api.eleType(panel) != "ShellMITC4" or any(
                abs(v) > TOL for v in (lo-xyz[b][2], hi-xyz[c][2],
                                      np.linalg.norm(xyz[a][:2]-xyz[d][:2]),
                                      np.linalg.norm(xyz[b][:2]-xyz[c][:2]))
            ) or not lo+TOL < z0 < hi-TOL:
                raise ValueError(f"Cannot split native return panel {panel} along one horizontal row.")
            stations = []
            for low, high in ((a, d), (b, c)):
                edge = tuple(sorted((low, high)))
                position = np.array([*xyz[low][:2], z0])
                station = ends.get(edge)
                if station is None:
                    station = next(next_node)
                    ends[edge], xyz[station] = station, position
                    api.node(station, *position)
                    new_nodes.append(station)
                if np.linalg.norm(xyz[station]-position) > TOL:
                    raise ValueError(f"Nonconforming return station {station}.")
                stations.append(station)
            p, q = stations
            lower, upper = (a, b, q, p), (p, q, c, d)
            before = shell_area([xyz[n] for n in (a, b, c, d)])
            after = sum(shell_area([xyz[n] for n in quad]) for quad in (lower, upper))
            if not math.isclose(before, after, rel_tol=0., abs_tol=1e-8):
                raise ValueError(f"Return split changed shell area for panel {panel}.")
            boundary = branches.get(str(panel))
            section = boundary["section_tag"] if boundary else default_section
            upper_tag = next(next_element)
            api.remove("element", panel)
            api.element("ShellMITC4", panel, *lower, section)
            api.element("ShellMITC4", upper_tag, *upper, section)
            if api.eleNodes(panel) != list(lower) or api.eleNodes(upper_tag) != list(upper):
                raise ValueError(f"The native return panel split is incomplete for {panel}.")
            section_map.append(upper_tag)
            layered["wall_tags"].append(upper_tag)
            if boundary:
                branches[str(upper_tag)] = dict(boundary, conforming_split_parent_tag=panel)
            new_panels.append(dict(source_wall=obj, retained_lower_tag=panel, new_upper_tag=upper_tag,
                                  section_tag=section, lower_nodes=lower, upper_nodes=upper,
                                  retained_plan_area_m2=before))
    layered["wall_panel_count"] = len(layered["wall_tags"])
    layered["confined_boundary_panel_count"] = confined["panel_count"] = len(branches)
    atomic_json(layered_path, layered)
    atomic_json(confined_path, confined)
    return new_nodes, new_panels


def _vertical_edges(quad):
    a, b, c, d = quad
    return (a, d), (b, c)


def _wall_row_cuts(quads, xyz, seeds, max_height_m, min_aspect, *, source=None, seams=()):
    """Plan horizontal rows across shared shell edges, stopping at open edges."""
    edges = defaultdict(set)
    vertical_lines = defaultdict(list)
    for tag, quad in quads.items():
        for edge in _vertical_edges(quad):
            edges[edge].add(tag)
            if seams:
                vertical_lines[tuple(np.round(xyz[edge[0]][:2], 7))].append((tag, edge))
    queue = deque()
    for tag in sorted(seeds):
        a, b, _, d = quads[tag]
        z = xyz[a][2]
        height = xyz[d][2] - z
        width = np.linalg.norm(xyz[b] - xyz[a])
        if height > max_height_m and height / width >= min_aspect:
            count = math.ceil(height / max_height_m)
            queue.extend((tag, round(z + i * height / count, 9)) for i in range(1, count))
    cuts = defaultdict(set)
    while queue:
        tag, level = queue.popleft()
        if level in cuts[tag]:
            continue
        cuts[tag].add(level)
        for edge in _vertical_edges(quads[tag]):
            queue.extend((neighbor, level) for neighbor in edges[edge] if neighbor != tag)
            if seams:
                for neighbor, (low, high) in vertical_lines[tuple(np.round(xyz[edge[0]][:2], 7))]:
                    if (frozenset((source.get(tag), source.get(neighbor))) in seams
                            and xyz[low][2] + TOL < level < xyz[high][2] - TOL):
                        queue.append((neighbor, level))
    return cuts


def split_opening_rows(api, xyz, mapping, directory, next_node, next_element, read, refinement):
    """Refine source-selected wall strips while retaining sections and common nodes.

    [REF docs/source/tools/export5_edge_repair.py.md]
    """
    max_height = float(refinement["max_height_m"])
    min_aspect = float(refinement["min_aspect"])
    if not math.isfinite(max_height) or max_height <= 0 or not math.isfinite(min_aspect) or min_aspect <= 1:
        raise ValueError("Invalid wall strip refinement thresholds.")
    layered_path = directory / "Layered_Core_Transfer.json"
    confined_path = directory / "Confined_Wall_Panels.json"
    layered, confined = read(layered_path), read(confined_path)
    branches = confined["panel_assignments"]
    default_section = layered["wall_section"]["section_tag"]
    wall_tags = set(layered["wall_tags"])
    source = {tag: key for key, tags in mapping.items() if key.startswith("AREA:")
              for tag in tags if tag in wall_tags}
    seeds = {tag for obj in refinement["source_walls"] for tag in mapping[f"AREA:{obj}"] if tag in wall_tags}
    quads = {}
    for tag in sorted(wall_tags):
        nodes = tuple(api.eleNodes(tag))
        if api.eleType(tag) != "ShellMITC4" or len(nodes) != 4:
            continue
        a, b, c, d = (xyz[n] for n in nodes)
        if (d[2] - a[2] > TOL and np.linalg.norm(a[:2] - b[:2]) > TOL
                and max(abs(a[2] - b[2]), abs(c[2] - d[2]),
                        np.linalg.norm(a[:2] - d[:2]), np.linalg.norm(b[:2] - c[:2])) <= TOL):
            quads[tag] = nodes
    if not seeds or not seeds <= quads.keys():
        raise ValueError("Opening refinement requires upright rectangular source wall shells.")
    seams = {frozenset(f"AREA:{obj}" for obj in pair) for pair in refinement.get("verified_wall_seams", ())}
    cuts = _wall_row_cuts(quads, xyz, seeds, max_height, min_aspect, source=source, seams=seams)
    if not cuts:
        raise ValueError("No source-selected wall strips met the refinement criteria.")
    # The independent building edge audit checks interfaces with slabs, frames
    # and walls that have nonmatching edge tags.
    for tag in cuts:
        if tag not in source:
            raise ValueError(f"Refined native panel {tag} has no source area owner.")
    station_tags = {}
    station_owners = {}
    split_panels = []
    for tag, levels in sorted(cuts.items()):
        a, b, c, d = quads[tag]
        rows = [(a, b)]
        for level in sorted(levels):
            row = []
            for low, high in _vertical_edges(quads[tag]):
                key = (*np.round(xyz[low][:2], 7), level)
                edge = (low, high)
                if key not in station_tags:
                    station = station_tags[key] = next(next_node)
                    station_owners[key] = (tag, edge)
                    ratio = (level - xyz[low][2]) / (xyz[high][2] - xyz[low][2])
                    xyz[station] = xyz[low] + ratio * (xyz[high] - xyz[low])
                    api.node(station, *xyz[station])
                else:
                    owner, prior_edge = station_owners[key]
                    if prior_edge != edge and frozenset((source[owner], source[tag])) not in seams:
                        raise ValueError(f"Unverified overlap at a new wall station {key}.")
                row.append(station_tags[key])
            rows.append(tuple(row))
        rows.append((d, c))
        children = [(p, q, s, r) for (p, q), (r, s) in zip(rows[:-1], rows[1:], strict=True)]
        area = shell_area([xyz[n] for n in quads[tag]])
        areas = [shell_area([xyz[n] for n in child]) for child in children]
        if min(areas) <= TOL or abs(sum(areas) - area) > 1e-8:
            raise ValueError(f"Opening refinement changed the native shell area of panel {tag}.")
        boundary = branches.get(str(tag))
        section = boundary["section_tag"] if boundary else default_section
        child_tags = [tag, *(next(next_element) for _ in levels)]
        api.remove("element", tag)
        for child_tag, child in zip(child_tags, children, strict=True):
            api.element("ShellMITC4", child_tag, *child, section)
            if api.eleNodes(child_tag) != list(child):
                raise ValueError(f"Opening refinement did not install panel {child_tag}.")
        new_tags = child_tags[1:]
        mapping[source[tag]].extend(new_tags)
        layered["wall_tags"].extend(new_tags)
        if boundary:
            branches.update({str(child_tag): dict(boundary, conforming_split_parent_tag=tag) for child_tag in new_tags})
        split_panels.append(dict(source_wall=source[tag].split(":", 1)[1], parent_tag=tag,
                                 child_tags=child_tags, section_tag=section, parent_area_m2=area,
                                 levels_m=sorted(levels), child_nodes=children))
    layered["wall_panel_count"] = len(layered["wall_tags"])
    layered["confined_boundary_panel_count"] = confined["panel_count"] = len(branches)
    atomic_json(layered_path, layered)
    atomic_json(confined_path, confined)
    return list(station_tags.values()), split_panels


def install(api, build, directory, model, expected, read, *, stations, wall_refinement=None):
    """Apply an independently verified station register to a fresh Export 5 domain.

    The calling research runner must match the register and model fingerprints
    to its qualified receipts before using this entry point. Geometry uses
    metres and the host modulus uses kPa. Discard the domain if assembly fails.
    """
    directory = Path(directory)
    groups = read_stations(stations)
    station_nodes = set(groups[WALL_SLAB]) | set(groups[WALL_RETURN])
    excluded = set(expected["physical_supports"]) | set(expected["wall_mesh_points"])
    xyz = {tag: np.asarray(api.nodeCoord(tag)) for tag in api.getNodeTags()}
    if station_nodes & excluded or not station_nodes <= xyz.keys():
        raise ValueError("The repair touches an excluded base station or a missing native node.")
    original_elements = set(api.getEleTags())
    source_masses = {tag: api.nodeMass(tag) for tag in xyz}
    mapping_path = directory / "model" / MAP_FILE
    mapping = read(mapping_path)
    slabs = plan_slabs(groups[WALL_SLAB], xyz, shell_edges(model), mapping, api)
    node_sequence = iter(range(max(xyz)+1, max(xyz)+1000))
    element_sequence = iter(range(max(original_elements)+1, max(original_elements)+10000))
    for ele in original_elements:
        if api.eleType(ele) == "ASDEmbeddedNodeElement" and api.eleNodes(ele)[0] in station_nodes:
            raise ValueError(f"Existing edge connector would be duplicated by the repair at element {ele}.")
    new_nodes, new_panels = split_returns(api, groups[WALL_RETURN], xyz, mapping, directory,
                                          node_sequence, element_sequence, read)
    refinement_nodes, refinement_panels = [], []
    if wall_refinement is not None:
        refinement_nodes, refinement_panels = split_opening_rows(
            api, xyz, mapping, directory, node_sequence, element_sequence, read, wall_refinement)
    for row in slabs:
        tag = row["element"] = next(element_sequence)
        api.element("ASDEmbeddedNodeElement", tag, row["node"], *row["host_nodes"], "-K", row["host_e_kPa"])
        if api.eleNodes(tag) != [row["node"], *row["host_nodes"]]:
            raise ValueError(f"Incorrect native slab connection at wall node {row['node']}.")
    if any(api.nodeMass(tag) != values for tag, values in source_masses.items()) or any(
            any(api.nodeMass(tag)) for tag in new_nodes + refinement_nodes):
        raise ValueError("The edge repair changed the exported nodal mass ledger.")
    all_elements = set(api.getEleTags())
    planned_tags = {row["element"] for row in slabs} | {row["new_upper_tag"] for row in new_panels}
    planned_tags.update(tag for row in refinement_panels for tag in row["child_tags"][1:])
    if all_elements != original_elements | planned_tags:
        raise ValueError("The assembled change differs from the planned native element inventory.")
    counts = Counter(row["storey"] for row in slabs)
    if len(counts) != 25 or set(counts.values()) != {44}:
        raise ValueError("The updated slab transfer must cover 44 stations per storey.")
    for node, rows in groups[WALL_RETURN].items():
        obj = rows[0]["to_etabs_object"]
        if sum(node in api.eleNodes(tag) for tag in mapping[f"AREA:{obj}"]) != 2:
            raise ValueError(f"Return station {node} is not shared by both remeshed host panels.")
    build.update(nodes=len(api.getNodeTags()), elements=len(all_elements))
    atomic_json(mapping_path, mapping)
    repair = dict(
        slab_connections=slabs, return_station_nodes=sorted(groups[WALL_RETURN]),
        return_split_panels=new_panels, new_return_nodes=new_nodes,
        physical_supports=expected["physical_supports"],
        active_fvd_tags=expected["rayleigh_calibration"]["active_fvd_tags"],
        source_edb_sha256=expected["source_edb_sha256"], model_sha256=expected["model_sha256"],
    )
    if wall_refinement is not None:
        repair["opening_wall_refinement"] = dict(settings=wall_refinement, new_nodes=refinement_nodes,
                                                split_panels=refinement_panels)
    atomic_json(directory / REPAIR_FILE, repair)
    return repair


def verify_gravity(api, stations, path):
    rows = []
    for station in stations:
        ids = [station["node"], *station["host_nodes"]]
        coords = np.asarray([api.nodeCoord(tag) for tag in ids])
        forces = np.asarray(api.eleForce(station["element"]), dtype=float).reshape((4, 6))
        u = np.asarray([api.nodeDisp(tag)[:3] for tag in ids])
        weights = np.asarray(station["weights"])
        slip = u[0] - weights @ u[1:]
        reaction_error = np.max(abs(forces[1:, :3]+weights[:, None]*forces[0, :3]))
        force_error = np.max(abs(np.sum(forces[:, :3], axis=0)))
        moment_error = np.max(abs(np.sum(forces[:, 3:] + np.cross(coords-coords[0], forces[:, :3]), axis=0)))
        penalty_error = np.max(abs(forces[0, :3]-math.sqrt(station["area_m2"])*station["host_e_kPa"]*slip))
        rows.append(dict(node=station["node"], storey=station["storey"], element=station["element"],
                         Fz_at_wall_kN=float(forces[0, 2]), vertical_slip_m=float(slip[2]),
                         force_balance_kN=float(force_error), moment_balance_kNm=float(moment_error),
                         interpolation_force_error_kN=float(reaction_error), penalty_law_error_kN=float(penalty_error)))
    write_table(path, rows, columns=tuple(rows[0]))
    checks = ("force_balance_kN", "moment_balance_kNm", "interpolation_force_error_kN", "penalty_law_error_kN")
    failed = [row for row in rows if any(not math.isfinite(row[key]) or row[key] > 1e-6 for key in checks)]
    if failed:
        raise ValueError(f"{len(failed)} gravity connectors exceeded the force/interpolation check. First {failed[0]}")
    return dict(stations=len(rows), max_force_balance_kN=max(row["force_balance_kN"] for row in rows),
                max_moment_balance_kNm=max(row["moment_balance_kNm"] for row in rows),
                max_vertical_slip_m=max(abs(row["vertical_slip_m"]) for row in rows))
