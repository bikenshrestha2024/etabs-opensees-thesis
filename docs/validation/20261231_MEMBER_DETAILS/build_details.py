"""Tables and curves of every member of the final sizes, read from the models that are running.

    python -B docs/validation/20261231_MEMBER_DETAILS/build_details.py <outputs folder>

Reads the material commands and the section list that the solver saved, the geometry of the seven models and both bar tables: the one of the running
models and the one with continuous beam bars. The confined concrete of the second table comes from the same function, after it gave the strengths of all
running sections. Writes Tables/Members.csv and Tables/Curves.json. The section curves are calculated here in OpenSees. No building model is run.
[REF README.md beside this file]
"""
from __future__ import annotations

import ast
import csv
import json
import math
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
import numpy as np

T3 = "OutriggerBeams/T3"
LAYOUTS = tuple(f"M{k}" for k in range(7))
COLUMNS = ("layouts", "family", "member", "storey", "x1_m", "y1_m", "z1_m", "x2_m", "y2_m", "z2_m", "length_m", "start", "middle", "end", "start_m", "end_m", "gravity_kN", "plate_mm", "source")
LEVELS = (1, 2, 4, 8)                                                         # cycles of the section curves, times the yield curvature


def load(path):
    return json.loads(Path(path).read_bytes())


def record(root, layout):
    """Folder with the record of one run of a layout with the first set of bars. The tables compare the new bars with it. [REF README.md beside this file]"""
    from components.nonlinear_time_history.bar_pack import bar_set

    found = [p.parent for p in sorted(root.glob(f"Nonlinear_M0_M6/Runs/*_{layout}_*/*/NONLINEAR_RC/[XY][XY]/Designed_Reinforcement_In_Model.json")) if bar_set(p.parents[2]) == "first"]
    return found[0]


def commands(folder):
    """Material and element commands of the model that the solver saved, by OpenSees command."""
    out = dict(uniaxialMaterial=[], element=[])
    with (folder / "Direct_OpenSeesPy_Model.py").open(encoding="utf-8") as file:
        for line in file:
            hit = re.match(r"ops\.(uniaxialMaterial|element)\((.*)\)\s*$", line)
            if hit and (hit[1] != "element" or "'zeroLength'" in line):
                out[hit[1]].append(ast.literal_eval(f"({hit[2]},)"))
    return out


# --- places ---

def places(root):
    """Every member once, with the layouts that have it. [REF README.md beside this file]"""
    from components.nbc105 import member_details as details

    bars = [dict(r, indices=json.loads(r["indices"])) for r in csv.DictReader((details.BARS / "Map.csv").open(encoding="utf-8-sig"))]
    zones = {}
    for r in bars:
        zones.setdefault((r["kind"], r["member"]), {})[r["zone"] or "START"] = (r["matched_id"], r["indices"])
    found = {}
    for layout in LAYOUTS:
        case = root / "Cases" / layout
        model, config = load(case / "OpenSees_Complete_Model_Data_V118.json"), load(case / "OpenSees_Complete_Model_Config_V118.json")
        nodes, levels = model["nodes"], np.cumsum([0, *config["storey_heights_mm"]]) / 1e3
        floor = lambda z: int(np.searchsorted(levels, z - .01))
        at = lambda ids: np.array([nodes[str(n)] for n in ids], float)
        frames = {}
        for i, f in enumerate(model["frames"]):
            frames.setdefault((f["category"], str(f["object"])), []).append(i)
        for (category, name), parts in frames.items():
            p = at([n for i in parts for n in model["frames"][i]["nodes"]])
            order = p[np.lexsort((p[:, 1], p[:, 0], p[:, 2]))] if category == "COLUMN" else p
            ends = (order[0], order[-1])
            row = dict(family={"BEAM": "Beam", "COLUMN": "Column", "BRACE": "Steel brace"}[category], member=name, storey=floor(p[:, 2].max()), ends=ends, length_m=float(np.linalg.norm(ends[1] - ends[0])))
            if category != "BRACE":
                own = zones[category, name]
                row.update(start=own["START"][0], middle=own.get("MIDDLE", ("",))[0], end=own.get("END", ("",))[0])
                if category == "BEAM":
                    reach = lambda z: sum(model["frames"][i]["length"] for i in own[z][1]) if z in own else ""
                    row.update(start_m=round(reach("START"), 4), end_m=round(reach("END"), 4) if "END" in own else "")
            found.setdefault((row["family"], name), (row, set()))[1].add(layout)
        plates = {}
        for s in model["shells"]:
            if s["category"] == "SHEAR WALL" and s["properties"].get("steel_plate_m"):
                plates.setdefault(floor(at(s["nodes"])[:, 2].max()), set()).add(round(1e3 * s["properties"]["steel_plate_m"], 3))
        for name in details._walls()[0]:
            line, low, high, first, last = re.match(r"([XY]\d+)_Z([\d.]+)-([\d.]+)_[XY]([\d.]+)-([\d.]+)$", name).groups()
            found.setdefault(("Shear wall", name), (dict(family="Shear wall", member=name, storey=floor(float(high)), ends=span(line, first, last, float(low), float(high)), length_m=float(last) - float(first), plate_mm=one(plates[floor(float(high))])), set()))[1].add(layout)
        for name in details._walls()[1]:
            line, low, first, last = re.match(r"([XY]\d+)_Z([\d.]+)_gap([\d.]+)-([\d.]+)$", name).groups()
            top = levels[floor(float(low) + .02)]
            found.setdefault(("Coupling beam", name), (dict(family="Coupling beam", member=name, storey=floor(float(low) + .02), ends=span(line, first, last, float(low), float(top)), length_m=float(last) - float(first)), set()))[1].add(layout)
    return found


def one(values):
    """The only value of a set. Two plate thicknesses in one storey would be an error."""
    value, = values
    return value


def span(line, first, last, low, high):
    """Two corners of a wall part from its name. X6 runs along X at Y = 6 m, Y6 runs along Y at X = 6 m."""
    fixed, a, b = float(line[1:]), float(first), float(last)
    return (np.array([a, fixed, low]), np.array([b, fixed, high])) if line[0] == "X" else (np.array([fixed, a, low]), np.array([fixed, b, high]))


def damper_legs(root, found):
    """The dampers stand in place of the steel braces of the source model. [REF README.md beside this file]"""
    for layout in ("M2", "M4", "M6"):
        folder = next(iter(sorted(root.glob(f"Critical/Runs/*_{layout}_*/*/NONLINEAR_RC/XY/Supplemental_FVD_Installation.json"))))
        for d in load(folder)["devices"]:
            brace, owners = found["Steel brace", str(d["source_frame"])]
            owners.discard(layout)
            row = {**brace, "family": "Damper", "member": str(d["source_frame"]), "source": f"{d['bay']}, {d['axis']}"}
            found.setdefault(("Damper", row["member"]), (row, set()))[1].add(layout)


# --- curves ---

def curve(kind, *values, reach, sign=1., scale=1e-3, points=60, cycles=(), peak=None):
    """Stress of one OpenSees material along a growing strain, and along cycles. [REF README.md beside this file]"""
    from components.nonlinear_time_history.material_states import replay

    strain = np.union1d(np.linspace(0, reach, points), [] if peak is None else [peak])
    out = dict(law=[kind, *values], strain=strain, stress=sign * replay(sign * strain, kind, *values) * scale)
    if cycles:
        path = [0.]
        for target in cycles:
            path += list(np.linspace(path[-1], target, 25)[1:])
        out.update(cycle_strain=path, cycle_stress=sign * replay(sign * np.array(path), kind, *values) * scale)
    return out


def loop(job):
    """Moment against curvature of one section under growing cycles at constant axial force, calculated with the section of the model."""
    import openseespy.opensees as ops
    from components.nonlinear_time_history import designed_reinforcement as model
    from components.nonlinear_time_history.bar_pack import frame_row

    name, row, axial = job
    section = frame_row(row)["model_section"]
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    built = model.DesignedModel(ops, dict(steel_fy_MPa=550.))
    tag, half = built.section(*section), section[2] / 2e3
    for node in (1, 2):
        ops.node(node, 0., 0., 0.)
    ops.fix(1, *[1] * 6)
    ops.fix(2, 0, 1, 1, 1, 0, 1)
    ops.element("zeroLengthSection", 1, 1, 2, tag)
    ops.timeSeries("Constant", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(2, -axial, 0., 0., 0., 0., 0.)
    for command, *values in (("constraints", "Plain"), ("numberer", "Plain"), ("system", "BandGeneral"), ("test", "NormUnbalance", 1e-3, 200), ("algorithm", "Newton"), ("integrator", "LoadControl", 1.), ("analysis", "Static")):
        getattr(ops, command)(*values)
    if ops.analyze(1):
        raise RuntimeError(f"Section {name} does not carry its axial force.")
    ops.loadConst("-time", 0.)
    ops.timeSeries("Linear", 2)
    ops.pattern("Plain", 2, 2)
    ops.load(2, 0., 0., 0., 0., 1., 0.)
    bar, first = max(abs(z) for _, z, _ in section[4]) / 1e3, 550. / built.card["frame_section"]["E0_mpa"]
    yielded = first / (half + bar) * 1.35                                     # start value. The yield curvature is read from the curve below
    turn, moment, at = [0.], [0.], 0.
    probe, step = None, yielded / 12
    for level in LEVELS:
        for target in (level, -level):
            while True:
                aim = target * (probe or yielded)
                if abs(aim - at) < 1e-9:
                    break
                size = math.copysign(min(step, abs(aim - at)), aim - at)
                ops.integrator("DisplacementControl", 2, 5, size)
                if ops.analyze(1):
                    return name, dict(axial_kN=axial, curvature=turn, moment=moment, yield_curvature=probe or yielded, ended="no equilibrium")
                at = ops.nodeDisp(2, 5)
                turn.append(at)
                moment.append(ops.getTime())
                if probe is None and (ops.nodeDisp(2, 1) + at * bar >= first or at * half - ops.nodeDisp(2, 1) >= .002):
                    probe, step = at, at / 6
                if probe is None and at >= target * yielded - 1e-12:
                    yielded *= 1.5                                            # not yielded yet, go on
    ops.wipe()
    return name, dict(axial_kN=axial, curvature=turn, moment=moment, yield_curvature=probe, ended="all cycles")


def brace_loop(b):
    """Axial force against extension of the brace of the model under growing cycles. Tension is positive. [REF README.md beside this file]"""
    import openseespy.opensees as ops
    from components.nonlinear_time_history import buckling_braces as braces

    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    ops.node(1, 0., 0., 0.)
    ops.node(2, 0., 0., b["length_m"])
    ops.fix(1, *[1] * 6)
    ops.fix(2, 1, 1, 0, 1, 1, 1)
    area, inertia = braces.round_section(b["width_m"], b["wall_m"])
    braces.add_brace(ops, 10, (1, 2), area=area, inertia=inertia, fy=345e3, e=b["E_MPa"] * 1e3, g=b["G_MPa"] * 1e3, first_node=11, first_element=11, round_m=(b["width_m"], b["wall_m"]))
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(2, 0., 0., 1., 0., 0., 0.)
    for command, *values in (("constraints", "Transformation"), ("numberer", "RCM"), ("system", "BandGeneral"), ("test", "NormDispIncr", 1e-8, 200), ("algorithm", "KrylovNewton")):
        getattr(ops, command)(*values)
    ops.integrator("DisplacementControl", 2, 3, 1e-4)
    ops.analysis("Static")
    move, force, at, one = [0.], [0.], 0., b["yield_kN"] * b["length_m"] / (area * b["E_MPa"] * 1e3)
    for level in (.5, 1, 2, 4, 6):
        for target in (level * one, -level * one):
            steps = max(int(abs(target - at) / 2e-4), 1)
            size = (target - at) / steps
            for k in range(steps):
                ops.integrator("DisplacementControl", 2, 3, size)
                if ops.analyze(1):
                    return dict(extension_m=move, force_kN=force, ended="no equilibrium")
                at = ops.nodeDisp(2, 3)
                if k % 3 == 2 or k == steps - 1:
                    move.append(at)
                    force.append(ops.getTime())
    ops.wipe()
    return dict(extension_m=move, force_kN=force, ended="all cycles")


def damper_loops(d, period, strokes=(.025, .05, .075)):
    """Force of spring and damper in line for a sine movement: dF/dt = K (v - sign(F) (|F| / Cd)^(1/alpha)). The last of three cycles is kept."""
    out = []
    for stroke in strokes:
        steps, w = 6000, 2 * math.pi / period
        dt, force, saved = 3 * period / steps, 0., []
        for k in range(steps):
            rate = lambda t, f: d["K"] * (stroke * w * math.cos(w * t) - math.copysign((abs(f) / d["Cd"]) ** (1 / d["alpha"]), f))
            t = k * dt
            a = rate(t, force); b = rate(t + dt / 2, force + dt / 2 * a); c = rate(t + dt / 2, force + dt / 2 * b); e = rate(t + dt, force + dt * c)
            force += dt / 6 * (a + 2 * b + 2 * c + e)
            if k >= 2 * steps // 3 and k % 25 == 24:
                saved.append((stroke * math.sin(w * (t + dt)), force))
        out.append(dict(stroke_m=stroke, period_s=period, movement_m=[p[0] for p in (*saved, saved[0])], force_kN=[p[1] for p in (*saved, saved[0])]))
    return out


CURVES = ("strain", "stress", "cycle_strain", "cycle_stress", "curvature", "moment", "extension_m", "movement_m", "force_kN")


def short(value, curve=False):
    """Five significant figures are enough for a curve. Everything else keeps all its figures."""
    if isinstance(value, dict):
        return {k: short(v, k in CURVES) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [short(v, curve) for v in value]
    return (float(f"{float(value):.5g}") if curve else float(value)) if isinstance(value, (float, np.floating)) else value


def main(outputs):
    from components.nbc105 import member_details as details
    from components.nonlinear_time_history import buckling_braces, designed_reinforcement as model
    from components.nonlinear_time_history.member_histories import SavedHistories
    from components.sections.column_confinement_option import resolve_ecu_coefficient

    root = Path(outputs) / T3
    folder = record(root, "M0")
    report, called = load(folder / "Designed_Reinforcement_In_Model.json"), commands(folder)
    by_tag = {r.get("section_tag"): r for r in report["layouts"] if "section_tag" in r}
    zones = list(csv.DictReader((details.RUNNING / "Map.csv").open(encoding="utf-8-sig")))

    # The concrete law of every section, as the solver has it
    laws, own, names = {}, {}, {}
    cover = by_tag[report["frame_section"]["0"]]
    laws["cover"] = curve(*cover["cover_law"], reach=.008, peak=cover["eps_c0"], sign=-1., cycles=(.001, 0, .002, 0, .004, 0, .006, 0))
    for z in zones:
        for index in json.loads(z["indices"]):
            r = by_tag[report["frame_section"][str(index)]]
            key = tuple(r["core_law"])
            if key not in names:
                names[key] = f"core {len(names) + 1}"
                peak, last = r["eps_cc"], r["eps_cu"]
                laws[names[key]] = curve(*r["core_law"], reach=last * 1.0001, peak=peak, sign=-1., points=70, cycles=(peak / 2, 0, peak, 0, (peak + last) / 2, 0, last * .99, 0))
            value = dict(law=names[key], fcc=r["fcc_MPa"], ecc=r["eps_cc"], ecu=r["eps_cu"])
            if own.setdefault(z["matched_id"], value) != value:
                raise ValueError(f"Section {z['matched_id']} has two concrete laws in the model.")

    # The bars of the new table get their concrete from the function of the model, after it gave that of every running section
    from components.nonlinear_time_history.bar_pack import frame_row

    grade = model.DesignedModel._grade(45.)
    fco, eps = grade["fc_cylinder_mpa"], abs(grade["eps_c0"])
    core_of = lambda row: model.frame_core(frame_row(row)["model_section"], fco, eps, 550., resolve_ecu_coefficient())
    earlier = {r["id"]: r for r in csv.DictReader((details.RUNNING / "Sections.csv").open(encoding="utf-8-sig"))}
    for name, value in own.items():
        if any(abs(core_of(earlier[name])[k] / value[k] - 1) > 1e-9 for k in ("fcc", "ecc", "ecu")):
            raise ValueError(f"The concrete of section {name} differs in the model.")
    later = {r["id"]: r for folder in details.SCHEDULES.values() for r in details._rows(folder / "Sections.csv") if r["id"] not in earlier}
    for name, row in later.items():
        core = core_of(row)
        law = model.checked_concrete04(core, fco, eps, name)
        key = tuple(law)
        if key not in names:
            names[key], peak, last = f"core {len(names) + 1}", core["ecc"], core["ecu"]
            laws[names[key]] = curve(*law, reach=last * 1.0001, peak=peak, sign=-1., points=70, cycles=(peak / 2, 0, peak, 0, (peak + last) / 2, 0, last * .99, 0))
        own.setdefault(name, dict(law=names[key], fcc=core["fcc"], ecc=core["ecc"], ecu=core["ecu"]))

    # Walls: the ends from the function of the model, checked against the panels that the solver saved
    saved = {round(r["fcc_MPa"], 6) for r in report["layouts"] if r["kind"] == "WALL_END_ZONE"}
    walls = {}
    for name, w in details._walls()[0].items():
        core = model.wall_end_core(w, w["end_bars"][1], w["end_hoops"], grade["fc_cylinder_mpa"], abs(grade["eps_c0"]), 550., resolve_ecu_coefficient())
        if round(core["fcc"], 6) not in saved:
            raise ValueError(f"The end of pier {name} has another strength in the model.")
        walls[name] = core
    wall_laws = [c for c in called["uniaxialMaterial"] if c[0] == "ConcreteCM" and c[1] >= 310000 and c[1] < 320000]
    for kind, tag, *values in wall_laws:
        strength, peak = -values[0] / 1e3, -values[1]
        core = next((c for c in walls.values() if abs(c["fcc"] - strength) < 1e-6), None)
        label = f"wall end {strength:.1f}" if core else "wall web"
        reach = core["ecu"] if core else .01
        # The gap closing switch of the command is a word, and the test command takes the same list
        laws[label] = curve(kind, *values, reach=reach, peak=peak, sign=-1., cycles=(peak / 2, -.0005, peak, -.001, (peak + reach) / 2, -.002, reach, 0))
        for c in walls.values():
            if core and abs(c["fcc"] - strength) < 1e-6:
                c["law"] = label
    steel = report["steel_law"]
    laws["bar"] = curve(*steel, reach=.05, points=120, cycles=(.005, -.005, .01, -.01, .02, -.02, .03, 0))
    for (kind, tag, *values), label in zip([c for c in called["uniaxialMaterial"] if c[0] == "SteelMPF" and 310000 <= c[1] < 320000], ("wall bar, between the ends", "wall bar, ends")):
        laws[label] = curve(kind, *values, reach=.05, points=120, cycles=(.005, -.005, .01, -.01, .02, -.02, .03, 0))
    laws["plate"] = dict(law=["J2Plasticity", 345., 0.], strain=[0, 345 / 200000, .05], stress=[0, 345, 345], cycle_strain=[0, .005, .005 - 2 * 345 / 200000, -.005, -.005 + 2 * 345 / 200000, .005], cycle_stress=[0, 345, -345, -345, 345, 345])
    laws["plate"].update(cycle_strain=[0, 345 / 200000, *laws["plate"]["cycle_strain"][1:]], cycle_stress=[0, 345, *laws["plate"]["cycle_stress"][1:]])

    # Coupling beams: the hinge of each beam by its solver element
    material = {c[1]: c for c in called["uniaxialMaterial"] if c[0] == "Pinching4"}
    history = next(g for g in load(folder / "Member_History_Index.json")["groups"] if g["category"] == "COUPLING BEAM")
    of_element = {c[1]: c[c.index("-mat") + 1] for c in called["element"]}
    object_law = {str(n): of_element[t] for n, t in zip(history["members"], history["tags"])}
    data = load(root / "Cases/M0/OpenSees_Complete_Model_Data_V118.json")
    corners = {}
    for s in data["shells"]:
        if s["category"] == "SHEAR WALL" and str(s["object"]) in object_law:
            corners.setdefault(str(s["object"]), []).extend(data["nodes"][str(n)] for n in s["nodes"])
    hinges, objects = {}, {}
    found = places(root)
    damper_legs(root, found)
    for name, points in corners.items():
        p = np.array(points)
        middle = (p.min(0) + p.max(0)) / 2
        near = min((k for k in found if k[0] == "Coupling beam"), key=lambda k: np.linalg.norm(sum(found[k][0]["ends"]) / 2 - middle))
        if np.linalg.norm((sum(found[near][0]["ends"]) / 2 - middle)[:2]) > .05:
            raise ValueError(f"Coupling beam {name} was not found by its place.")
        objects[near[1]] = name
        values = material[object_law[name]][2:]
        hinges[near[1]] = dict(law=f"hinge {values[0]:.0f}", points=[(values[1], values[0]), (values[5], values[4]), (values[7], values[6])], object=name)
        found[near][0]["source"] = f"object {name}"
    if len(hinges) != 100:
        raise ValueError(f"{len(hinges)} of 100 coupling beams have a hinge.")
    for c in material.values():
        plateau = c[2 + 5]
        laws[f"hinge {c[2]:.0f}"] = curve(c[0], *c[2:], reach=c[2 + 7], scale=1., points=160, cycles=tuple(v * plateau for v in (.1, -.1, .25, -.25, .5, -.5, .9, -.9, 1.3, -1.3)))

    # Steel braces and dampers
    tubes = load(next(iter(sorted(root.glob("Critical/Runs/*_M3_*/*/NONLINEAR_RC/XY/Buckling_Braces.json")))))
    tube = (tubes if isinstance(tubes, list) else tubes["braces"])[0]
    limits = buckling_braces.deformation_limits(tube)
    m3 = next(iter(sorted(root.glob("Critical/Runs/*_M3_*/*/NONLINEAR_RC/XY/Direct_OpenSeesPy_Model.py")))).parent
    own_steel = {tuple(c[2:]) for c in commands(m3)["uniaxialMaterial"] if c[0] == "Steel02" and c[1] >= tube["elements"][1] and c[2] == 345e3}
    if len(own_steel) != 1:
        raise ValueError(f"{len(own_steel)} steels in the braces of M3.")
    laws["brace"] = curve("Steel02", *own_steel.pop(), reach=.05, points=120, cycles=(.005, -.005, .01, -.01, .02, -.02, .03, 0))
    brace = {k: tube[k] for k in ("width_m", "wall_m", "length_m", "slenderness", "E_MPa", "G_MPa", "yield_kN", "nominal_compression_kN", "nominal_tension_kN", "design_compression_kN", "design_tension_kN")}
    brace.update(shortening_mm=limits["shortening_mm"], extension_mm=limits["extension_mm"], loop=brace_loop(tube))
    installed = next(iter(sorted(root.glob("Critical/Runs/*_M2_*/*/NONLINEAR_RC/XY/Supplemental_FVD_Installation.json"))))
    damper = load(installed)["devices"][0]["parameters"]
    period = first_period(installed.parent)
    damper = dict(damper, loops=damper_loops(damper, period))

    # Gravity force of the columns in the run, for the section curves
    first = next(iter(sorted(root.glob("Critical/Runs/*_M0_*/*/NONLINEAR_RC/XY/Member_History_Index.json")))).parent
    columns, channels, history = SavedHistories(first).group("COLUMN")
    gravity = {n: abs(float(v)) for n, v in zip(columns, history[0, :, channels.index("N")])}
    pressed = {}
    for (family, name), (row, _) in found.items():
        if family == "Column":
            row["gravity_kN"] = round(gravity[name], 1)
            for section in {row["start"], *(details._held(s)["COLUMN", name, "START"]["id"] for s in details.SCHEDULES)}:
                pressed[section] = max(pressed.get(section, 0.), row["gravity_kN"])
    with ProcessPoolExecutor(6) as pool:
        loops = dict(pool.map(loop, [(n, r, pressed.get(n, 0.)) for n, r in {**earlier, **later}.items()], chunksize=8))

    from components.sections.concrete_grade import grade_properties
    g = grade_properties("M45")
    result = dict(source=dict(study="OutriggerBeamsT3", run=f"M0 {folder.parents[1].name}", design_sha256=report["design_sha256"], braces="M3", dampers="M2", made_by="docs/validation/20261231_MEMBER_DETAILS/build_details.py"),
                  concrete=dict(cube_MPa=45., cylinder_MPa=g["fc_cylinder_mpa"], eps_c0=abs(g["eps_c0"]), eps_lost=cover["eps_cover_lost"], Ec_MPa=g["Ec_mpa"], eps_crack=g["et"]),
                  steel=dict(fy_MPa=report["steel_fy_MPa"], E_MPa=report["steel_E_MPa"], b=steel[3]), sections=own, walls=walls, hinges=hinges, laws=laws, brace=brace, damper=damper, loops=loops)
    (HERE / "Tables").mkdir(exist_ok=True)
    (HERE / "Tables/Curves.json").write_text(json.dumps(short(result), separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    with (HERE / "Tables/Members.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, COLUMNS, restval="")
        writer.writeheader()
        order = {f: k for k, f in enumerate(details.FAMILIES)}
        for (family, name), (row, owners) in sorted(found.items(), key=lambda x: (order[x[0][0]], x[1][0]["storey"], x[0][1])):
            if owners:
                a, b = row.pop("ends")
                writer.writerow({**{k: v for k, v in row.items() if k in COLUMNS}, "layouts": " ".join(sorted(owners)), "length_m": round(row["length_m"], 4),
                                 **{f"{c}{i}_m": round(float(p[k]), 4) for i, p in ((1, a), (2, b)) for k, c in enumerate("xyz")}})
    ended = {v["ended"] for v in loops.values()}
    print(f"{len(found)} members, {len(own)} sections, {len(laws)} laws, {len(loops)} section curves ({', '.join(sorted(ended))}), brace {brace['loop']['ended']}, damper period {period:.2f} s")


def first_period(folder):
    """First period of the running model in seconds. [REF README.md beside this file]"""
    return 2 * math.pi / math.sqrt(min(load(folder / "Initial_Modal_Damping.json")["eigenvalues"]))


if __name__ == "__main__":
    main(sys.argv[1])
