"""Isolated section sensitivity for the 25-storey clear-beam reference.

[REF docs/source/components/model/core_trial.py.md]
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.grouped_wall_aw import pier_wall_areas
from components.inputs.output_contract import atomic_json
from components.model.outrigger_layout import (
    TUBES,
    ASSIGNMENTS, CONFIG, LOADS, MATERIALS, METADATA, MODEL, PRESETS, TOPOLOGY, build_layout,
)
from components.model.input_identity import geometry_sha256
from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout


def inner_jamb_x(x):
    """[REF docs/source/components/model/core_trial.py.md] Preserve both slab voids and the central return."""
    if any(abs(x - anchor) < 1.e-7 for anchor in (9., 12., 15.)):
        return x
    if 9 < x < 10:
        return 9 + .5 * (x - 9)
    if 10 <= x <= 14:
        return 12 + 1.25 * (x - 12)
    if 14 < x < 15:
        return 15 - .5 * (15 - x)
    return x


def narrow_mesh(nodes, shells, width):
    """[REF docs/source/components/model/core_trial.py.md] Before load, mass and frame integration."""
    if width != 1.5:
        raise ValueError("Only the 1.5 m opening trial is supported.")
    for tag, (x, y, z) in nodes.items():
        nodes[tag] = [inner_jamb_x(x), y, z]
    floor = Counter()
    for panel in shells:
        a, b, c, d = (nodes[tag if tag in nodes else str(tag)] for tag in panel["nodes"])
        # The reference panels are rectangles in coordinate planes.
        ab, ad = math.dist(a, b), math.dist(a, d)
        if (min(ab, ad) < 1e-6 or not math.isclose(ab**2 + ad**2, math.dist(b, d)**2, abs_tol=1e-6)
                or any(abs(i + k - j - l) > 1e-6 for i, j, k, l in zip(a, b, c, d))):
            raise ValueError("Unexpected cell in the inner jamb mesh.")
        panel["area"] = ab * ad
        if panel["category"] == "FLOOR":
            floor[round(a[2], 5)] += panel["area"]
    if len(floor) != 25 or any(abs(area - 480) > 1e-5 for area in floor.values()):
        raise ValueError("Opening trial changed the floor area.")


def sections(model, digest, widths, *, source_600=False):
    """Map whole ETABS objects from node-derived cuts. [REF docs/source/components/model/core_trial.py.md]"""
    layout = node_derived_pier_layout(model, digest)
    shells = model["shells"]
    mapped, counts = {}, Counter()
    if len(widths) != 4 or any(not math.isfinite(w) or w < .3 for w in widths):
        raise ValueError("Enter four positive trial thicknesses of at least 300 mm.")
    if source_600 and list(widths) != [.6] * 4:
        raise ValueError("The source control requires all four widths to be 600 mm.")
    for row in layout["piers"] + layout["openings"]:
        if "header_shell_indices" in row:
            key, indices = 3, row["header_shell_indices"]
        else:
            length = round(math.dist(row["start_xy_m"], row["end_xy_m"]), 5)
            key, indices = (2, 4, 6).index(length), row["source_shell_indices"]
            # With one X thickness the 12 m wall with its openings is the wall whose length counts, Annex A §5.1(3), p. 76.
            uniform = widths[0] == widths[1] == widths[3]
            if (key == 2) != row["id"].startswith("Y") or (not (source_600 or uniform) and length < 4 * widths[key]):
                raise ValueError("Wrong reference orientation or short pier in " + row["id"])
        counts[key] += 1
        for i in indices:
            panel = shells[i]
            obj = str(panel["object"])
            props = panel["properties"]
            if (props["material"] != "M45" or props["thickness"] != .6
                    or mapped.setdefault(obj, key) != key):
                raise ValueError("Unexpected wall assignment " + obj)
    if counts != Counter({0: 100, 1: 50, 2: 75, 3: 100}) or set(mapped) != {
            str(p["object"]) for p in shells if p["category"] == "SHEAR WALL"}:
        raise ValueError("Expected the complete 225-pier, 100-opening reference.")
    return mapped


FRAME_TRIAL = {
    "Beam 600*800": ("Beam 700*1050", .70, 1.05),
    "Col 1100*1100": ("Col 1250*1250", 1.25, 1.25),
    "Col 1250*1250": ("Col 1400*1400", 1.40, 1.40),
}


def column_trial(sizes_mm):
    """Common column sizes in place of 1100 and 1250 mm. [REF docs/source/components/model/core_trial.py.md]"""
    small, large = (float(v) for v in sizes_mm)
    if not (1100 <= small <= large <= 1600 and large >= 1250 and small % 50 == 0 and large % 50 == 0):
        raise ValueError("Give two square column sizes in steps of 50 mm, the first at least 1100, the second at least 1250.")
    name = lambda v: f"Col {v:.0f}*{v:.0f}"
    return {name(old): (name(new), new / 1e3, new / 1e3) for old, new in ((1100., small), (1250., large)) if new != old}


M3_FACTORS = ("transfer", "coupling", "braces", "column-control", "columns")


def m3_factor(factor, widths, transfer_y, slab, deep, source_600):
    """Isolate a single change against Wall600 or the matched gross column control.

    [REF docs/source/components/model/core_trial.py.md]
    """
    if (factor not in M3_FACTORS or not source_600 or list(widths) != [.6] * 4
            or transfer_y != .6 or slab != .15 or deep):
        raise ValueError("M3 factors start from Wall600 with the 150 mm slab and original frame beams.")
    return ([.6, .6, .6, .5 if factor == "coupling" else .6], .7 if factor == "transfer" else .6)


def _slab(slab):
    if not .125 <= slab <= .15:
        raise ValueError("Use a trial slab of 125 to 150 mm.")
    return slab


def beam_size(choice):
    """Width and depth in m of the frame beams, the same on every storey. True is 480 x 1000 mm, a pair is another size.

    [REF docs/source/components/model/core_trial.py.md]
    """
    width, depth = (.48, 1.) if choice is True else (.6, .8) if not choice else (float(v) for v in choice)
    mm = [round(1e3 * v, 6) for v in (width, depth)]
    if mm not in ([600., 800.], [480., 1000.]) and not (300 <= mm[0] <= 600 and 600 <= mm[1] <= 1000 and mm[0] % 50 == mm[1] % 50 == 0
                                                       and width * depth <= .55 + 1e-9):
        raise ValueError("Give one beam size in steps of 50 mm, 300 to 600 mm wide, 600 to 1000 mm deep and no heavier than 550 x 1000 mm.")
    return [width, depth]


def beam_name(size):
    """Section name of a beam size in m. [REF docs/source/components/model/core_trial.py.md]"""
    return "Beam {:.0f}*{:.0f}".format(*(1e3 * v for v in size))


def resize_plan(widths, transfer_y, slab, deep_beams):
    """Keep header seats centred and fully supported. [REF NBC 105:2025 Annex A §5.1(3), printed p. 76]"""
    beam = beam_size(deep_beams)
    end, centre, y, header = widths
    source = list(widths) == [.6] * 4 and transfer_y == .6
    if not source and end == centre == header and y == transfer_y and .3 <= end <= .9 and .3 <= y <= .9:
        ratio = min(12. / end, 6. / y)
        return dict(slab_m=_slab(slab), beam_m=beam,
                    review=(f"One X thickness, one Y thickness and matching coupling beams. The 12 m and 6 m walls have a length of at least {ratio:.1f} "
                            f"times their thickness. The 2 m piers beside the openings have {2. / end:.2f}, so review them as wall piers"))
    if not ((source or .30 <= end <= .50) and end <= centre <= 1. and .30 <= y <= transfer_y <= 1.5
            and header == end and .125 <= slab <= .15):
        raise ValueError("Check wall proportions, flush end seat, transfer walls and trial slab.")
    return dict(slab_m=slab, beam_m=beam,
                review=("Original 600 mm wall and coupling width. Review the 2 m pier ratio of 3.33 independently."
                        if source else "Verify slab deflection, punching, vibration, joint anchorage and clearances"))


def centre_y_sections(layout, widths, centre, transfer):
    """Assign the three 6 m Y lines by coordinate at every level, including storey 13. [REF docs/source/components/model/core_trial.py.md]"""
    x, middle_x, outer, header = widths
    if not (x == middle_x == header and transfer == outer and .3 <= outer < centre <= 1.5):
        raise ValueError("Use one X thickness including the headers and two equal, thinner outer Y lines.")
    result, levels = {}, set()
    for pier in layout["piers"]:
        a, b = pier["start_xy_m"], pier["end_xy_m"]
        if a[1] == b[1]:
            continue
        line = a[0]
        key = line, pier["z_min_m"]
        if (line != b[0] or line not in (6., 12., 18.) or sorted([a[1], b[1]]) != [6., 12.]
                or key in levels or not pier["source_objects"]):
            raise ValueError("Unexpected Y line in " + pier["id"])
        levels.add(key)
        width = centre if line == 12 else outer
        for obj in pier["source_objects"]:
            if result.setdefault(str(obj), width) != width:
                raise ValueError("One object spans different Y lines.")
    if len(levels) != 75 or len({z for _, z in levels}) != 25:
        raise ValueError("Expected all three Y walls on 25 storeys.")
    return result


def floor_beams(model, levels):
    """Beam objects on the given floors, sorted. Every floor must hold at least one. [REF docs/source/components/model/core_trial.py.md]"""
    found = {}
    for frame in model["frames"]:
        heights = {round(model["nodes"][str(n)][2], 3) for n in frame["nodes"]}
        if frame["category"] == "BEAM" and len(heights) == 1:
            found.setdefault(heights.pop(), set()).add(str(frame["object"]))
    missing = [z for z in levels if round(z, 3) not in found]
    if missing:
        raise ValueError(f"No beams on floor level {missing}.")
    return sorted(set().union(*(found[round(z, 3)] for z in levels)))


def _same_frame(before, after, enlarged, deep=False, sizes=None, kept=()):
    key = before["properties"]["section"]
    if kept and str(before["object"]) in kept:
        return before == after
    if deep and key == "Beam 600*800":
        props = after["properties"]
        w, d = beam_size(deep)
        return (after == dict(before, physical_width_m=w, physical_depth_m=d, properties=props)
                and props["section"] == beam_name((w, d)) and math.isclose(props["A"], w * d)
                and all(math.isclose(props[k], before["properties"][k]) for k in ("E", "G", "weight"))
                and math.isclose(props["Iy"], w * d**3 / 12) and math.isclose(props["Iz"], d * w**3 / 12)
                and 0 < props["J"] <= before["properties"]["J"] * max(1., w * d / before["properties"]["A"]) ** 2 * (1 + 1e-9))
    sizes = FRAME_TRIAL if sizes is None else sizes
    if not enlarged or key not in sizes:
        return before == after
    section, width, depth = sizes[key]
    props = after["properties"]
    return (after == dict(before, physical_width_m=width, physical_depth_m=depth, properties=props)
            and props["section"] == section and math.isclose(props["A"], width * depth)
            and all(props[k] == before["properties"][k] for k in ("E", "G", "weight"))
            and all(props[k] > before["properties"][k] for k in ("Iy", "Iz", "J")))


def steel_tube(round_mm, *, square=(400, 20), ribs=None, chevrons=True):
    """Settings of a round tube for the steel legs. It replaces the square tube and its ribs, so it cannot be combined with them.

    [REF docs/source/components/model/core_trial.py.md]
    """
    if ribs or tuple(square) != (400, 20) or not chevrons:
        raise ValueError("A round tube needs X, V or inverted V braces, and no square tube size or ribs beside it.")
    return dict(steel_round_mm=[float(v) for v in round_mm])


def build_template(source, dest, widths, declarations=None, transfer_y=None, *, fixed=False, frame_trial=None,
                   beam_shell_trial=False, guided_header=False, compatibility_torsion=False,
                   trial_slab=None, deep_beams=False, source_600=False, isolate=None, common_shs=False,
                   inverted_v_steel=False, v_steel=False, steel_width_mm=400, steel_wall_mm=20, steel_rib_mm=None, steel_round_mm=None, narrow=False,
                   columns_mm=None, shallow_floors=(), centre_y=None, wall_plate_mm=None):
    """Keep the source evidence untouched. [REF docs/source/components/model/core_trial.py.md]"""
    from components.model.assembly import prepare_complete_export

    source = require_unlinked_export_path(Path(source).resolve())
    dest = require_unlinked_export_path(Path(dest).absolute())
    if source == dest or source in dest.parents or dest in source.parents:
        raise ValueError("Choose a new sibling outside the export.")
    files = (TOPOLOGY, ASSIGNMENTS, METADATA, LOADS, CONFIG, MODEL)
    raw = {n: require_unlinked_export_path(source / n).read_bytes() for n in files}
    digests = {n: sha256(b).hexdigest() for n, b in raw.items()}
    cfg, model, assignments = (json.loads(raw[n]) for n in (CONFIG, MODEL, ASSIGNMENTS))
    if (cfg.get("outrigger_layout") or cfg.get("area_property_overrides")
            or model["config_sha256"] != digests[CONFIG]
            or cfg["elastic_wall_edge_plan"]["geometry_sha256"] != geometry_sha256(model)):
        raise ValueError("Choose the original wall-edge export with matching configuration.")
    if source_600 and (trial_slab is None or transfer_y != .6):
        raise ValueError("Use the original 600 mm transfer walls and specify the slab for this control.")
    mapping = sections(model, digests[MODEL], widths, source_600=source_600)
    if narrow:
        if not (fixed and compatibility_torsion and deep_beams and trial_slab == .15
                and list(widths) == [.5, 1., .8, .5] and transfer_y == 1.2 and not isolate):
            raise ValueError("The 1.5 m comparison requires the common section schedule.")
        plan_edges = cfg["elastic_wall_edge_plan"]
        if any(inner_jamb_x(pt[0]) != pt[0] for pt in plan_edges["new_nodes"].values()):
            raise ValueError("The return wall must stay fixed.")
        narrow_mesh(model["nodes"], model["shells"], 1.5)
        plan_edges["geometry_sha256"] = geometry_sha256(model)
        for seg in model["frames"]:
            length = math.dist(*(model["nodes"][str(i)] for i in seg["nodes"]))
            if seg["category"] != "BEAM" and abs(length - seg["length"]) > 1.e-6:
                raise ValueError("Unexpected change to a column or diagonal.")
    if trial_slab is not None:
        if not fixed or not compatibility_torsion or transfer_y is None or frame_trial or cfg.get("section_overrides"):
            raise ValueError("Resizing requires the fixed compatibility trial and a transfer wall thickness.")
        plan = resize_plan(widths, transfer_y, trial_slab, deep_beams)
        if isolate:
            widths, transfer_y = m3_factor(isolate, widths, transfer_y, trial_slab, deep_beams, source_600)
            plan["review"] = f"M3 {isolate} sensitivity. Check pier geometry, anchorage and transfer separately."
    elif deep_beams:
        raise ValueError("Set a trial slab for the equal-area beam comparison.")
    elif fixed and (list(widths) != [.5, .75, .7, .5] or transfer_y != 1.):
        raise ValueError("Preserve trial C piers and use a flush 500 mm header.")
    sizes = {obj: widths[k] for obj, k in mapping.items()}
    if transfer_y is not None:
        if not widths[2] <= transfer_y <= 1.5:
            raise ValueError("Check the 6 m transfer pier aspect ratio.")
        levels = {}
        for panel in model["shells"]:
            obj = str(panel["object"])
            if mapping.get(obj) == 2:
                levels.setdefault(obj, set()).update(round(model["nodes"][str(tag)][2], 6) for tag in panel["nodes"])
        transfer = [obj for obj, zs in levels.items() if min(zs) == 45.6 and max(zs) == 49.4]
        if len(transfer) != 3:
            raise ValueError("Expected three complete storey 13 Y wall objects.")
        sizes.update(dict.fromkeys(transfer, transfer_y))
    if centre_y is not None:
        if (not inverted_v_steel or trial_slab is None or isolate or source_600 or narrow):
            raise ValueError("Use the inverted V section trial with the original doors for the centre Y study.")
        y_sizes = centre_y_sections(node_derived_pier_layout(model, geometry_sha256(model)), widths, centre_y, transfer_y)
        if set(y_sizes) != {key for key, kind in mapping.items() if kind == 2}:
            raise ValueError("Centre Y schedule does not cover exactly the three Y lines.")
        sizes.update(y_sizes)
        plan["review"] = f"Uniform X with matching headers. Y at x=12 m is {centre_y:g} m, both outer Y walls {transfer_y:g} m throughout."
    for area in assignments["area_assignments"]:
        name = str(area["etabs_area_object"])
        if name in mapping and (not source_600 or sizes[name] != .6):
            t = sizes[name]
            area["source_property_api"] = area.pop("raw_property_api", {})
            area.update(assigned_property=f"Trial wall {t:g} m", thickness_m=t,
                        extraction_status="RESEARCH SECTION OVERRIDE")
        elif trial_slab not in (None, .15) and area.get("assigned_property") == "Slab 150":
            area["source_property_api"] = area.pop("raw_property_api", {})
            area.update(assigned_property=f"Slab trial {trial_slab:g} m", thickness_m=trial_slab,
                        extraction_status="RESEARCH SECTION OVERRIDE")
    if declarations:
        cfg.setdefault("nbc105_linear_combinations", {}).update(declarations)
    h = max(x[2] for x in model["nodes"].values())
    if not math.isclose(h, 95.):
        raise ValueError("Reference height mismatch.")
    layout = node_derived_pier_layout(model, geometry_sha256(model))
    if narrow and (len(layout["openings"]) != 100 or any(
            abs(o["width_m"] - 1.5) > 1.e-6 for o in layout["openings"])):
        raise ValueError("Expected 100 clear openings of 1.5 m.")
    areas = pier_wall_areas(layout, sizes, h)
    cfg.update(core_trial=dict(source=str(source), hashes=digests, widths_m=widths, aw_m2=areas, transfer_y_m=transfer_y,
                               wall_line_lengths_m=dict(X=[12., 12.], Y=[6., 6., 6.]),
                               acceptance="SENSITIVITY_ONLY_VERIFY_JOINTS_AND_CLEARANCES"),
               nonlinear_materials_file="", nonlinear_parameters_reviewed=False, nonlinear_wall_fsam_tags={})
    if centre_y is not None:
        cfg["core_trial"]["centre_y_m"] = centre_y
    if narrow:
        cfg["core_trial"]["inner_jamb_opening_m"] = 1.5
    if fixed:
        cfg["core_trial"]["fixed_footprint"] = True
    if sum(map(bool, (common_shs, inverted_v_steel, v_steel))) > 1:
        raise ValueError("Choose exactly one steel arrangement.")
    if (steel_width_mm, steel_wall_mm) not in TUBES or ((steel_width_mm, steel_wall_mm) != (400, 20)
                                                       and not (common_shs or inverted_v_steel or v_steel)):
        raise ValueError(f"Choose X, V or inverted V with one tube from {TUBES}.")
    if common_shs or inverted_v_steel or v_steel:
        if not (fixed and compatibility_torsion and not isolate and trial_slab is not None):
            raise ValueError("Common braces need fixed geometry, a trial slab and compatibility torsion.")
        cfg["core_trial"]["common_shs"] = True
        if inverted_v_steel or v_steel:
            cfg["core_trial"]["v_steel" if v_steel else "inverted_v_steel"] = True
        if (steel_width_mm, steel_wall_mm) != (400, 20):
            cfg["core_trial"].update(steel_width_mm=steel_width_mm, steel_wall_mm=steel_wall_mm)
    if wall_plate_mm:
        from components.nonlinear_time_history.wall_steel_plates import of_wall
        if not compatibility_torsion:
            raise ValueError("Wall plates need the common section schedule with the coupling beam list.")
        of_wall(dict(wall_plate_mm=wall_plate_mm, beam_shell_objects=["door header"]), "SHEAR WALL", "")
        cfg["core_trial"]["wall_plate_mm"] = float(wall_plate_mm)
    if steel_rib_mm:
        if (steel_width_mm, steel_wall_mm) == (400, 20) or not cfg["core_trial"].get("common_shs"):
            raise ValueError("Ribs need X, V or inverted V braces with a resized tube.")
        cfg["core_trial"]["steel_rib_mm"] = list(steel_rib_mm)
    if steel_round_mm:
        cfg["core_trial"].update(steel_tube(steel_round_mm, square=(steel_width_mm, steel_wall_mm), ribs=steel_rib_mm,
                                            chevrons=cfg["core_trial"].get("common_shs")))
        if inverted_v_steel:
            from components.nbc105.reinforcement_design import CHS_BASIS
            cfg["core_trial"]["chs_basis"] = CHS_BASIS
    if trial_slab is not None:
        cfg["core_trial"]["resize"] = plan
        if deep_beams:
            width, depth = plan["beam_m"]
            cfg["section_overrides"] = {"Beam 600*800": dict(assigned_section=beam_name(plan["beam_m"]), width_m=width, depth_m=depth)}
    larger = column_trial(columns_mm) if columns_mm else {}
    if larger:
        if trial_slab is None or isolate or frame_trial:
            raise ValueError("Larger common columns belong to the common section schedule.")
        # The ETABS clear beam lengths stay, so the beam weight inside the wider column is counted on the safe side.
        cfg.setdefault("section_overrides", {}).update({
            key: dict(assigned_section=name, width_m=w, depth_m=d) for key, (name, w, d) in larger.items()
        })
        cfg["core_trial"]["columns_mm"] = [float(v) for v in columns_mm]
    kept = floor_beams(model, shallow_floors) if shallow_floors else []
    if kept:
        if not deep_beams or trial_slab is None:
            raise ValueError("Keeping 600 x 800 mm on chosen floors needs the 480 x 1000 mm schedule.")
        cfg["frame_property_overrides"] = {k: dict(assigned_section="Beam 600*800", width_m=.6, depth_m=.8) for k in kept}
        cfg["core_trial"]["shallow_floors_m"] = [float(z) for z in shallow_floors]
    if isolate:
        if trial_slab is None:
            raise ValueError("Set the control slab thickness for the M3 sensitivity.")
        cfg["core_trial"]["m3_factor"] = isolate
        if isolate in ("columns", "column-control"):
            # A larger column changes the clear beam weight deduction. There is
            # no revised ETABS offset evidence, so compare two gross-weight runs.
            cfg.update(etabs_beam_weight_policy="GROSS_SECTION_LENGTH", etabs_clear_beam_weight_confirmed=False)
            cfg["core_trial"]["gross_frame_trial"] = isolate
            if isolate == "columns":
                cfg["section_overrides"] = {key: dict(assigned_section=name, width_m=w, depth_m=d)
                                            for key, (name, w, d) in FRAME_TRIAL.items() if key.startswith("Col ")}
    if compatibility_torsion:
        from components.model.wall_effective_stiffness import compatibility_candidates
        ids = compatibility_candidates(model)
        if len(ids) != 42 or frame_trial or guided_header:
            raise ValueError("The fixed torsion trial requires 42 screened RC beams and unchanged framing.")
        cfg["core_trial"]["compatibility_candidates"] = ids
    if beam_shell_trial or guided_header or compatibility_torsion:
        if not fixed:
            raise ValueError("The header comparison needs the fixed layout.")
        cfg["core_trial"]["beam_shell_objects"] = sorted(k for k, v in mapping.items() if v == 3)
        if guided_header:
            cfg["core_trial"]["guided_header"] = True
    if frame_trial is not None:
        if not fixed or frame_trial not in ("control", "larger") or cfg.get("section_overrides"):
            raise ValueError("Frame comparison needs the fixed trial with original frame assignments.")
        # Revised offsets have no native ETABS quantity proof. Use the same gross
        # convention on both sides and keep this pair out of the clear-span series.
        cfg.update(etabs_beam_weight_policy="GROSS_SECTION_LENGTH", etabs_clear_beam_weight_confirmed=False)
        cfg["core_trial"]["gross_frame_trial"] = frame_trial
        if frame_trial == "larger":
            if not set(FRAME_TRIAL) <= {f["properties"]["section"] for f in model["frames"]}:
                raise ValueError("Reference beam and both column sizes required.")
            cfg["section_overrides"] = {key: dict(assigned_section=name, width_m=w, depth_m=d)
                                        for key, (name, w, d) in FRAME_TRIAL.items()}
    dest.mkdir(parents=True)
    for key in (TOPOLOGY, METADATA, LOADS):
        (dest / key).write_bytes(raw[key])
    mat = require_unlinked_export_path(source / MATERIALS)
    if mat.is_file():
        (dest / MATERIALS).write_bytes(mat.read_bytes())
    atomic_json(dest / CONFIG, cfg)
    atomic_json(dest / ASSIGNMENTS, assignments)
    _, report = prepare_complete_export(dest)
    if not report.get("elastic_assembled"):
        raise ValueError("Template assembly failed. Inspect the assembly report.")
    actual = json.loads((dest / MODEL).read_bytes())
    if narrow:
        for old, new in zip(model["frames"], actual["frames"], strict=True):
            length = math.dist(*(model["nodes"][str(i)] for i in old["nodes"]))
            if abs(length - new["length"]) > 1e-6 or abs(new["end"] - new["start"] - length) > 1e-6:
                raise ValueError("Frame cuts disagree with opening geometry.")
            old.update(length=new["length"], start=new["start"], end=new["end"])
    if (geometry_sha256(actual) != geometry_sha256(model) or actual["supports"] != model["supports"]
            or any(not _same_frame(a, b, frame_trial == "larger" or
                                   ((larger or isolate == "columns") and a["category"] == "COLUMN"), deep_beams, larger or None, kept)
                   for a, b in zip(model["frames"], actual["frames"], strict=True))
            or actual["diaphragms"] != model["diaphragms"]):
        raise ValueError("The trial changed reference geometry, supports, frames or diaphragms.")
    for s in actual["shells"]:
        if trial_slab is not None and s["category"] == "FLOOR" and s["properties"]["thickness"] != trial_slab:
            raise ValueError("Trial slab thickness did not reach the solver model.")
        if s["category"] == "SHEAR WALL" and s["properties"]["thickness"] != sizes[str(s["object"])]:
            raise ValueError("Trial thickness did not reach the solver model.")
        if s["properties"].get("steel_plate_m", 0.) != (
                (wall_plate_mm or 0.) / 1e3 if s["category"] == "SHEAR WALL" and mapping[str(s["object"])] != 3 else 0.):
            raise ValueError("The wall plates did not reach the solver model.")
    return sha256((dest / MODEL).read_bytes()).hexdigest()


def main():
    """Build fresh layout copies. [REF docs/source/components/model/core_trial.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--widths", type=float, nargs=4, required=True, metavar=("END", "CENTRE", "Y", "HEADER"))
    parser.add_argument("--transfer-y", type=float, help="Trial thickness of the three level 13 Y walls, metres")
    parser.add_argument("--fixed", action="store_true", help="Keep trial C piers, fit headers and test M1 SHS 400 x 20")
    headers = parser.add_mutually_exclusive_group()
    headers.add_argument("--compatibility-torsion", action="store_true",
                         help="NBC beam shell trial with 10 percent J for screened RC beam objects")
    headers.add_argument("--beam-shell-trial", action="store_true", help="Table 3-1 beam E sensitivity on opening shells")
    headers.add_argument("--guided-header", action="store_true", help="2x1 shell matched to guided PEER beam stiffness")
    parser.add_argument("--frame-trial", choices=("control", "larger"), help="Paired gross-weight sensitivity only")
    parser.add_argument("--trial-slab", type=float, help="Section study slab thickness in m, 0.125 to 0.15")
    parser.add_argument("--deep-beams", action="store_true", help="Try 480 by 1000 mm beams at equal area")
    parser.add_argument("--beam-mm", type=float, nargs=2, metavar=("WIDTH", "DEPTH"), help="One beam size for every storey, in place of 600 x 800 mm")
    parser.add_argument("--wall-plate-mm", type=float, metavar="T", help="Steel plate in the middle of every wall pier, one thickness for every storey and layout")
    parser.add_argument("--centre-y", type=float, help="Thickness in metres of Y at x=12 m, all storeys. Use inverted V and equal X widths.")
    parser.add_argument("--concrete-mpa", type=int, choices=(30, 35, 40), help="Optional derived RC trial instead of M45")
    parser.add_argument("--columns-mm", type=float, nargs=2, metavar=("SMALL", "LARGE"),
                        help="Common square columns in place of 1100 and 1250 mm")
    parser.add_argument("--shallow-floors", type=float, nargs="+", default=(), metavar="Z",
                        help="Floor levels in m that keep 600 by 800 mm beams, at the same weight")
    parser.add_argument("--narrow", action="store_true", help="Move inner jambs for 1.5 m doors without changing slab voids")
    parser.add_argument("--source-600", action="store_true", help="Retain native 600 mm walls and report short pier flags")
    parser.add_argument("--m3-factor", choices=M3_FACTORS, help="Single sizing sensitivity based on Wall600")
    parser.add_argument("--common-shs", action="store_true", help="Use the M1 trial tube on all conventional diagonals")
    parser.add_argument("--v-steel", action="store_true", help="Pair steel tubes at lower beam midpoints")
    parser.add_argument("--inverted-v-steel", action="store_true", help="Pair steel tubes at upper beam midpoints")
    parser.add_argument("--steel-width-mm", type=int, choices=sorted({w for w, _ in TUBES}), default=400, help="Active square tube, X, V or inverted V")
    parser.add_argument("--steel-wall-mm", type=int, choices=sorted({t for _, t in TUBES}), default=20, help="Wall thickness of that tube")
    parser.add_argument("--steel-rib-mm", type=float, nargs=2, metavar=("DEPTH", "THICKNESS"), help="One flat rib along the middle of each tube face")
    parser.add_argument("--steel-round-mm", type=float, nargs=2, metavar=("DIAMETER", "WALL"), help="Round tube without ribs for the steel legs")
    parser.add_argument("--layouts", nargs="+", choices=tuple(PRESETS), help="Limit pilot builds to selected layouts")
    parser.add_argument("--declarations", type=Path, help="Documented NBC combination settings for new copies")
    parser.add_argument("--motions", type=Path, help="Folder holding the eight registered pairs")
    parser.add_argument("--sizing-archive", type=Path, help="Common inverted-V study root")
    args = parser.parse_args()
    if args.m3_factor and args.layouts != ["M3"]:
        parser.error("Use --layouts M3 for an isolated transfer study.")
    if bool(args.motions) != bool(args.sizing_archive):
        parser.error("Provide both --motions and --sizing-archive to link the damped layouts.")
    template = args.output / "Template"
    settings = json.loads(args.declarations.read_bytes()) if args.declarations else None
    digest = build_template(args.source, template, args.widths, settings, transfer_y=args.transfer_y,
                            fixed=args.fixed, frame_trial=args.frame_trial, beam_shell_trial=args.beam_shell_trial,
                            guided_header=args.guided_header, compatibility_torsion=args.compatibility_torsion,
                            trial_slab=args.trial_slab, deep_beams=[v / 1e3 for v in args.beam_mm] if args.beam_mm else args.deep_beams, source_600=args.source_600,
                            isolate=args.m3_factor, common_shs=args.common_shs, inverted_v_steel=args.inverted_v_steel,
                            steel_width_mm=args.steel_width_mm, steel_wall_mm=args.steel_wall_mm, steel_rib_mm=args.steel_rib_mm, steel_round_mm=args.steel_round_mm, v_steel=args.v_steel, narrow=args.narrow,
                            columns_mm=args.columns_mm, shallow_floors=args.shallow_floors, centre_y=args.centre_y, wall_plate_mm=args.wall_plate_mm)
    for name in (args.layouts or ("M3", "M5", "M0", "M1", "M2", "M4", "M6")):
        belt, cap, damped = PRESETS[name]
        build_layout(template, args.output / name, [] if name == "M0" else [13],
                     belt=belt, cap=cap, damped=damped, source_model_sha=digest, concrete_mpa=args.concrete_mpa)
        if damped and args.motions:
            from components.ui.opensees_studio_case import load_case
            from components.ui.opensees_studio_inputs import link_registered_motions
            from components.ui.studio_device_workflow import save_review, sizing
            case = load_case(args.output / name)
            link_registered_motions(case, args.motions)
            save_review(case, sizing(case, args.sizing_archive))
        elif damped:
            print("[REQUIRED]", name, "Link motions and save the inverted-V sizing review before running.")
        print("[BUILT]", name, flush=True)


if __name__ == "__main__":
    main()
