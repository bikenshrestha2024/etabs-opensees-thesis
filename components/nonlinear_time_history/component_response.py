"""Stream accepted NLTHA frame and wall panel responses in kN, m and s.

[REF docs/source/components/nonlinear_time_history/component_response.py.md]
[REF L007 E-SFI-MVLEM-3D, doi:10.1016/j.engstruct.2023.116700]
"""
from contextlib import contextmanager
from bisect import bisect_left
import csv
import json
import math
from itertools import pairwise
from pathlib import Path

from components.model.display_ids import member_identity
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE, prepare_member_sampler, write_rows
from components.validation.reaction_common_cut import _resultant, _sum

ROLE_NAMES = {"CO": "CONVENTIONAL OUTRIGGER", "BT": "BELT TRUSS", "CT": "CAP TRUSS", "BR": "BRACE"}
REQUESTED_CATEGORIES = ("BEAM", "COLUMN", *tuple(ROLE_NAMES.values()), "SHEAR WALL")
IDENTITY = ("element_tag", "source_namespace", "source_object", "category")
FRAME_ACTIONS = tuple(f"frame_{end}_{channel}" for end in ("I", "J")
                      for channel in ("N_kN", "Vy_kN", "Vz_kN", "T_kNm", "My_kNm", "Mz_kNm"))
WALL_ACTIONS = ("wall_bottom_Fx_kN", "wall_bottom_Fy_kN", "wall_bottom_Fz_kN",
                "wall_bottom_Mx_kNm", "wall_bottom_My_kNm", "wall_bottom_Mz_kNm")
WALL_TRANSLATIONS = tuple(f"wall_U{axis}_top_minus_bottom_m" for axis in "XYZ")
AXIAL_CHANNELS = ("axial_extension_m", "axial_force_tension_positive_kN")
REQUIRED_COMPONENT_CHANNELS = {
    **dict.fromkeys(("BEAM", "COLUMN"), (*AXIAL_CHANNELS, *FRAME_ACTIONS)),
    **dict.fromkeys(ROLE_NAMES.values(), AXIAL_CHANNELS),
    "SHEAR WALL": (*WALL_ACTIONS, *WALL_TRANSLATIONS),
}
NUMERIC = (*AXIAL_CHANNELS, *FRAME_ACTIONS, *WALL_ACTIONS, *WALL_TRANSLATIONS)
NATIVE = ("frame_local_force_native", "section_1_force_native", "section_1_deformation_native",
          "wall_global_force_native", "wall_shear_deformation_native", "wall_curvature_native")
HISTORY_FILE = "Component_Accepted_History.csv"
ENVELOPE_FILE = "Component_Response_Envelopes.csv"
COVERAGE_FILE = "Component_Recorder_Coverage.json"


def select_components(data, explicit_roles, *, mode, device_tags=()):
    """Resolve target solver tags from the staged ETABS role map.

    [REF docs/source/components/nonlinear_time_history/component_response.py.md]
    A generic brace stays generic. Replaced brace tags belong to device
    recorders. Default representatives use the first solver tag per category.
    """
    if mode not in ("representative", "all"):
        raise ValueError(f"Unknown component history mode: {mode}")
    frames = data["frames"]
    if not isinstance(explicit_roles, dict):
        raise ValueError("display_member_roles must map ETABS frame IDs to brace roles.")
    absent = set(explicit_roles) - {str(element["object"]) for element in frames}
    if absent:
        raise ValueError("display_member_roles references absent ETABS frames: " + ", ".join(sorted(absent)))
    targets = []
    seen = set()
    devices = set(device_tags)
    for namespace, elements, start in (("FRAME", frames, FRAME_SOLVER_TAG_BASE),
                                       ("AREA", data["shells"], FRAME_SOLVER_TAG_BASE + len(frames))):
        for tag, element in enumerate(elements, start):
            obj = str(element["object"])
            category = element["category"]
            if namespace == "FRAME":
                identity = member_identity(category, explicit_roles.get(obj))
                category = ROLE_NAMES.get(identity["brace_role"], identity["family"])
            if category not in REQUESTED_CATEGORIES or tag in devices:
                continue
            if mode == "representative" and category in seen:
                continue
            seen.add(category)
            targets.append(dict(element_tag=tag, source_namespace=namespace, source_object=obj,
                                category=category, nodes=element["nodes"]))
    return targets


def select_native_components(ops, data, explicit_roles, element_map, *, mode, device_tags=()):
    """Resolve source roles against the assembled solver tags and connectivity.

    [REF docs/source/components/nonlinear_time_history/component_response.py.md]
    """
    if mode not in ("representative", "all"):
        raise ValueError(f"Unknown component history mode: {mode}")
    source = select_components(data, explicit_roles, mode="all")
    identities = {(row["source_namespace"], row["source_object"]): row["category"] for row in source}
    present, devices = set(ops.getEleTags()), set(device_tags)
    wall_types = ("shell", "asdshell", "mvlem", "sfi_mvlem", "e_sfi_mvlem")
    targets, seen = [], set()
    for (namespace, obj), category in identities.items():
        key = f"{namespace}:{obj}"
        if key not in element_map:
            raise ValueError(f"The assembled component map is missing {key}.")
        for tag in element_map[key]:
            if tag in seen or tag not in present:
                raise ValueError(f"Invalid or duplicate native component {tag} for {key}.")
            seen.add(tag)
            if tag in devices or (namespace == "AREA" and not ops.eleType(tag).lower().startswith(wall_types)):
                continue
            targets.append(dict(element_tag=tag, source_namespace=namespace, source_object=obj, category=category,
                                nodes=list(ops.eleNodes(tag)), identity_basis="ASSEMBLED_ELEMENT_MAP"))
    targets.sort(key=lambda row: row["element_tag"])
    if mode == "all":
        return targets
    representatives = {}
    for target in targets:
        representatives.setdefault(target["category"], target)
    return list(representatives.values())


def _native_vector(ops, tag, *args):
    response = ops.eleResponse(tag, *args)
    if response is None:
        return []
    if isinstance(response, (int, float)):
        response = [response]
    values = [float(value) for value in response]
    if any(not math.isfinite(value) for value in values):
        raise ValueError(f"Nonfinite component response for element {tag}: {args}")
    return values


def _json_vector(row, channel, values):
    if values:
        row[channel] = json.dumps(values, separators=(",", ":"), allow_nan=False)


def _frame_sampler(ops, data, target):
    tag = target["element_tag"]
    nodes = target["nodes"]
    translations = {int(node): ops.nodeDisp(int(node)) for node in nodes}
    member = prepare_member_sampler(ops, tag, nodes, data["nodes"], translations)
    beam_or_column = target["category"] in ("BEAM", "COLUMN")

    def sample():
        response = member()
        forces = response["local_end_forces_kN_kNm"]
        row = {"axial_extension_m": response["axial_extension_m"]}
        # Query native localForce separately when the legacy helper supplies its
        # two-entry axialForce fallback. Do not label that pair as native localForce.
        if len(forces) != 12:
            forces = _native_vector(ops, tag, "localForce")
        _json_vector(row, "frame_local_force_native", forces)
        if len(forces) == 12:
            row.update(zip(FRAME_ACTIONS, forces))
        axial = [] if beam_or_column else _native_vector(ops, tag, "axialForce")
        if len(axial) == 1:
            row["axial_force_tension_positive_kN"] = axial[0]
        elif len(forces) == 12:
            row["axial_force_tension_positive_kN"] = -forces[0]
        if beam_or_column:
            _json_vector(row, "section_1_force_native", _native_vector(ops, tag, "section", 1, "force"))
            _json_vector(row, "section_1_deformation_native",
                         _native_vector(ops, tag, "section", 1, "deformation"))
        return row

    return sample


def _wall_sampler(ops, data, target):
    tag = target["element_tag"]
    nodes = [int(node) for node in target["nodes"]]
    coords = [data["nodes"][str(node)] for node in nodes]
    bottom = tuple(i for i in sorted(range(4), key=lambda i: coords[i][2])[:2])
    top = tuple(i for i in range(4) if i not in bottom)
    if max(coords[i][2] for i in bottom) >= min(coords[i][2] for i in top):
        raise ValueError(f"Wall {tag} has no unambiguous bottom and top edge.")
    origin = [sum(coords[i][axis] for i in bottom) / 2 for axis in range(3)]

    def edge_translation():
        displacements = [ops.nodeDisp(node) for node in nodes]
        return [(sum(displacements[i][axis] for i in top) -
                 sum(displacements[i][axis] for i in bottom)) / 2 for axis in range(3)]

    baseline = edge_translation()

    def sample():
        forces = _native_vector(ops, tag, "globalForce")
        row = dict(zip(WALL_TRANSLATIONS, (v - ref for v, ref in zip(edge_translation(), baseline))))
        _json_vector(row, "wall_global_force_native", forces)
        if len(forces) == 24:
            nodal = ({"xyz": coords[i], "reaction": forces[6*i:6*i+6]} for i in bottom)
            row.update(zip(WALL_ACTIONS, _sum(_resultant(node, origin) for node in nodal)))
        _json_vector(row, "wall_shear_deformation_native", _native_vector(ops, tag, "ShearDef"))
        _json_vector(row, "wall_curvature_native", _native_vector(ops, tag, "Curvature"))
        return row

    return sample


@contextmanager
def record_components(output, ops, data, targets):
    """Yield a sampler called at the gravity baseline and each accepted time.

    [REF docs/source/components/nonlinear_time_history/component_response.py.md]
    Stream full synchronized rows. Publish signed extrema on normal recorder
    close. The independent accepted-history gate qualifies the run duration.
    """
    out = Path(output)
    coverage = {target["element_tag"]: set() for target in targets}
    complete_channels = {tag: set() for tag in coverage}
    accepted_samples = 0
    extrema = {}
    native_nodes = {str(node): ops.nodeCoord(node) for target in targets
                    if target.get("identity_basis") == "ASSEMBLED_ELEMENT_MAP" for node in target["nodes"]}
    if native_nodes:
        data = dict(data, nodes={**data["nodes"], **native_nodes})
    samplers = [(target, (_wall_sampler if target["category"] == "SHEAR WALL" else _frame_sampler)(
        ops, data, target)) for target in targets]
    completed = False
    with (out / HISTORY_FILE).open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=("time_s", *IDENTITY, *NUMERIC, *NATIVE))
        writer.writeheader()

        def accepted(time_s):
            nonlocal accepted_samples
            for target, sampler in samplers:
                identity = {key: target[key] for key in IDENTITY}
                row = sampler()
                tag = target["element_tag"]
                for channel, value in row.items():
                    if channel not in NUMERIC:
                        continue
                    if not math.isfinite(value):
                        raise ValueError(f"Nonfinite {channel} for component {tag}.")
                    key = tag, channel
                    if key not in extrema:
                        extrema[key] = dict(identity, channel=channel, min=value, min_time_s=time_s,
                                            max=value, max_time_s=time_s)
                    bounds = extrema[key]
                    if value < bounds["min"]:
                        bounds.update(min=value, min_time_s=time_s)
                    if value > bounds["max"]:
                        bounds.update(max=value, max_time_s=time_s)
                writer.writerow(dict(time_s=time_s, **identity, **row))
                coverage[tag].update(row)
                if accepted_samples:
                    complete_channels[tag].intersection_update(row)
                else:
                    complete_channels[tag].update(row)
            stream.flush()
            accepted_samples += 1

        try:
            yield accepted
            completed = True
        finally:
            payload = {
                "recording_status": "SAMPLING_ENDED" if completed else "PARTIAL_OR_FAILED",
                "accepted_samples": accepted_samples,
                "missing_categories": [name for name in REQUESTED_CATEGORIES
                                       if all(item["category"] != name for item in targets)],
                "components": [
                    dict(target, recorded_channels=sorted(coverage[target["element_tag"]]),
                         all_accepted_channels=sorted(complete_channels[target["element_tag"]]))
                    for target in targets
                ],
            }
            (out / COVERAGE_FILE).write_text(json.dumps(payload, indent=2, allow_nan=False), encoding="utf-8")
    if extrema:
        write_rows(out / ENVELOPE_FILE, extrema.values())


def write_storey_envelopes(output, stories, rows):
    """Export accepted signed storey and interstorey extremes for X and Y.

    [REF docs/source/components/nonlinear_time_history/component_response.py.md]
    Interstorey displacement is the existing centroidal drift ratio multiplied
    by floor height. The existing floor-edge checks remain separate evidence.
    """
    results = []
    for story in stories:
        name, height = story["story_name"], story["height"]
        for axis in "XY":
            drift_key = f"{name}_drift_{axis}"
            for channel, key, factor, unit in (
                ("storey_displacement", f"{name}_U{axis}_m", 1, "m"),
                ("interstorey_displacement", drift_key, height, "m"),
                ("interstorey_drift_ratio", drift_key, 1, "1"),
            ):
                lowest = min(rows, key=lambda row: row[key])
                highest = max(rows, key=lambda row: row[key])
                results.append(dict(story=name, direction=axis, channel=channel, unit=unit,
                                    min=lowest[key]*factor, min_time_s=lowest["time_s"],
                                    max=highest[key]*factor, max_time_s=highest["time_s"]))
    return write_rows(Path(output) / "Storey_Response_Envelopes.csv", results)


def _interpolate_branch(branch, strokes, stroke):
    right = bisect_left(strokes, stroke)
    if strokes[right] == stroke:
        return branch[right][1]
    left_x, left_force = branch[right - 1]
    right_x, right_force = branch[right]
    fraction = (stroke - left_x) / (right_x - left_x)
    return (1. - fraction) * left_force + fraction * right_force


def force_displacement_reversals(points):
    """Compare adjacent loading branches at common strokes in a chronological kN–m curve.

    [REF docs/source/components/nonlinear_time_history/component_response.py.md]
    The maximum force separation does not establish a material yield state.
    """
    tolerance_m = 1e-12
    moving = []
    sample_count = 0
    for stroke, force in points:
        if not math.isfinite(stroke) or not math.isfinite(force):
            raise ValueError("Force–displacement reversal review requires finite samples")
        sample_count += 1
        if not moving or abs(stroke - moving[-1][0]) > tolerance_m:
            moving.append((stroke, force))

    branches = []
    current = moving[:1]
    increasing = None
    for first, second in pairwise(moving):
        direction = second[0] > first[0]
        if increasing is not None and increasing != direction:
            branches.append(current if increasing else current[::-1])
            current = [first]
        increasing = direction
        current.append(second)
    if len(current) > 1:
        branches.append(current if increasing else current[::-1])

    best_gap = best_stroke = None
    matches = 0
    for first, second in pairwise(branches):
        lower, upper = max(first[0][0], second[0][0]), min(first[-1][0], second[-1][0])
        if upper - lower <= tolerance_m:
            continue
        matches += 1
        x_first, x_second = ([stroke for stroke, _ in branch] for branch in (first, second))
        # The difference of two piecewise-linear branches is also piecewise
        # linear. Its absolute maximum is attained at a knot or overlap end.
        knots = sorted({lower, upper, *(x for x in x_first + x_second if lower < x < upper)})
        for stroke in knots:
            gap = abs(_interpolate_branch(first, x_first, stroke)
                      - _interpolate_branch(second, x_second, stroke))
            if not math.isfinite(gap):
                raise ValueError("Nonfinite force–displacement branch separation")
            if best_gap is None or gap > best_gap:
                best_gap, best_stroke = gap, stroke
    return dict(sample_count=sample_count, stroke_reversals=max(0, len(branches) - 1),
                matched_reversals=matches, max_branch_gap_kN=best_gap, gap_displacement_m=best_stroke)


def _fiber_bending_lines(rows):
    """Pair local moment and curvature from native FiberSection3d responses."""
    pairs = []
    for row in rows:
        try:
            force = json.loads(row.get("section_1_force_native") or "[]")
            deformation = json.loads(row.get("section_1_deformation_native") or "[]")
            # In FiberSection3d the paired order is P, Mz, My, T.
            if any(not isinstance(vector, list) or len(vector) != 4
                   or not all(type(value) in (int, float) and math.isfinite(value) for value in vector)
                   for vector in (force, deformation)):
                return []
        except (ValueError, TypeError, OverflowError):
            return []
        pairs.append((force, deformation))
    if len(pairs) < 2:
        return []
    initial_force, initial_deformation = pairs[0]
    return [([(deformation[i] - initial_deformation[i], force[i] - initial_force[i])
              for force, deformation in pairs], label)
            for i, label in ((1, "Local z"), (2, "Local y"))]


def plot_component_curves(output, orientation):
    """Plot synchronized accepted force and displacement pairs.

    [REF docs/source/components/nonlinear_time_history/component_response.py.md]
    Use one solver tag per plotted category. Full tag and channel coverage
    stays available in the CSVs. No fit or smoothing is applied.
    """
    from matplotlib.figure import Figure
    from matplotlib.ticker import MaxNLocator

    out = Path(output)
    panels = []

    def add_panel(title, rows, channels, xlabel, ylabel):
        lines = []
        for x_key, y_key, label in channels:
            coords = [(1000 * float(row[x_key]), float(row[y_key]))
                      for row in rows if row.get(x_key) and row.get(y_key)]
            if len(coords) >= 2:
                lines.append((coords, label))
        if lines:
            panels.append((title, xlabel, ylabel, lines))

    def add_representatives(path, category_key, source_key, panel_spec, *, add_flexure=False):
        if not path.is_file():
            return
        selected = {}
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                category = row[category_key]
                tag, rows = selected.setdefault(category, (row["element_tag"], []))
                if row["element_tag"] == tag:
                    rows.append(row)
        for category, (tag, rows) in selected.items():
            title = f"{category.title()} · {rows[0][source_key]} / {tag}"
            add_panel(title, rows, *panel_spec(category))
            if add_flexure and category in ("BEAM", "COLUMN"):
                lines = _fiber_bending_lines(rows)
                if lines:
                    panels.append((title + " · section 1", "Curvature change (1/m)",
                                   "Moment change (kN m)", lines))

    base = out / f"BaseShear_RoofDisplacement_{orientation}.csv"
    if base.is_file():
        with base.open(encoding="utf-8-sig", newline="") as stream:
            add_panel("Base shear vs roof travel", list(csv.DictReader(stream)),
                      [(f"roof_U{axis}_m", f"base_shear_{axis}_kN", axis) for axis in "XY"],
                      "Roof translation (mm)", "Base shear (kN)")

    def frame_or_wall(category):
        if category == "SHEAR WALL":
            return ([(f"wall_U{axis}_top_minus_bottom_m", f"wall_bottom_F{axis.lower()}_kN", axis)
                     for axis in "XY"], "Top-to-bottom edge travel (mm)", "Bottom-edge resistance (kN)")
        return ([("axial_extension_m", "axial_force_tension_positive_kN", "")],
                "Projected axial extension (mm)", "Axial force, tension positive (kN)")

    add_representatives(out / HISTORY_FILE, "category", "source_object", frame_or_wall, add_flexure=True)
    add_representatives(out / "Device_Accepted_Step_History.csv", "device_kind", "source_frame",
                        lambda _: ([("relative_displacement_m", "signed_force_kN", "")],
                                   "Axial device travel (mm)", "Signed device force (kN)"))
    if not panels:
        return None
    columns = min(3, len(panels))
    rows = math.ceil(len(panels) / columns)
    fig = Figure(figsize=(5 * columns, 3.5 * rows + 0.4), layout="constrained", facecolor="#f4f6f9")
    axes = fig.subplots(rows, columns, squeeze=False).flat
    for ax, (title, xlabel, ylabel, lines) in zip(axes, panels):
        for index, (coords, label) in enumerate(lines):
            ax.plot(*zip(*coords), lw=1.5, color=("#175996", "#b95526")[index], label=label)
        ax.set(title=title, xlabel=xlabel, ylabel=ylabel)
        ax.grid(color="#e1e6ed", lw=0.7)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=5))
        ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
        ax.ticklabel_format(style="sci", scilimits=(-3, 4), useOffset=False)
        if len(lines) > 1:
            ax.legend(loc="best", frameon=False)
    for ax in list(fig.axes)[len(panels):]:
        ax.set_visible(False)
    fig.suptitle(f"{orientation} accepted response · research model", fontsize=15, color="#203451")
    path = out / "Component_Force_Displacement.png"
    fig.savefig(path, dpi=150)
    return path
