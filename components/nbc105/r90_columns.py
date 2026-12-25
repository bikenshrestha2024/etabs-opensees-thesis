"""R90 M5 linear-only transfer cage replay. Never write the history worker's bar schedule.

[REF docs/source/components/nbc105/r90_columns.py.md]
"""
from functools import lru_cache
from types import SimpleNamespace

import numpy as np

from components.nbc105 import rc_section_design as rc
from components.nbc105 import reinforcement_design as rd
from components.nbc105.annex_a_rc_detailing import rc_column_confinement_requirement
from components.nbc105.size480_cages import transfer_options
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE

TARGETS = {"90", "110"}
LABEL = "60 D36 + 4 D20"


def require(condition, message):
    """Stop with a clear message. [REF docs/source/components/nbc105/r90_columns.py.md]"""
    if not condition:
        raise ValueError("R90 M5: " + message)


@lru_cache(None)
def section():
    """Exact separated coordinates in mm. NBC 105 Annex A §§4.2.2–4.3, pp.65–69. [REF docs/source/components/nbc105/r90_columns.py.md]"""
    area, _, points, curve, gap = next(item for item in transfer_options(1250) if item[1] == LABEL)
    outer = sorted(x for x, y, _ in points if y == 551)
    # Restrain every outer position. Use the largest cell to the outside of the links.
    cell = float(max(np.diff(outer))) + 36 + 2 * 16
    require(len(outer) == 11 and gap >= 40 and cell <= 300, "check spacing")
    require(.01 <= area / 1250**2 <= .04, "longitudinal ratio")
    return SimpleNamespace(area=area, diameter=36, per_side=len(outer), count=len(points),
                           curve=curve, gap=gap, cell=cell, points=points)


def interaction(values, height):
    """Both moments at the same axial load. Compression is positive in the section routine. [REF docs/source/components/nbc105/r90_columns.py.md]"""
    cage = section()
    ratios = rc.column_use(cage, -values[:, 0], values[:, 1], values[:, 2], size=1250, edge=56,
                           fck=45, fy=500, height_mm=height, curve=cage.curve)
    require(np.isfinite(ratios).all(), "action outside the interaction curve")
    return ratios


def transverse(row, height):
    """D16 at 100 throughout. Take credit for only six of eleven legs in each direction. [REF docs/source/components/nbc105/r90_columns.py.md]"""
    cage = section()
    # Mixed diameters: use the smallest bar for spacing and the actual area for rho.
    # The clear height is bounded above by the full storey height.
    conf = rc_column_confinement_requirement(
        width_mm=1250, depth_mm=1250, clear_length_mm=height, cover_mm=40,
        longitudinal_bar_diameter_mm=20, longitudinal_bar_count=cage.count,
        hoop_diameter_mm=16, hoop_spacing_mm=100, leg_spacing_mm=cage.cell, fck_mpa=45, fy_hoop_mpa=500)
    require(all(v for k, v in conf["checks"].items() if k != "rho_between_0.01_and_0.04"),
            "confinement limits")
    # IS 456 Table 20 and §40.4. Ignore all concrete shear resistance.
    shear = max(row["V_analysis_kN"], row["V_capacity_kN"])
    depth = 1250 - 56 - 36 / 2
    steel = 6 * rc.bar_area(16) * .87 * rc.STIRRUP_FY_LIMIT * depth / 100 / 1000
    return dict(shear_kN=shear, shear_use=max(shear / steel, shear * 1000 / (1250 * depth * rc.table_20(45))),
                hoop_mm=16, pitch_mm=100, cell_mm=cage.cell, ash_needed_mm2=conf["ash_required_mm2"],
                ash_provided_mm2=conf["ash_provided_mm2"])


def lines(columns):
    """Carry the cage down both stacks, checking the transition above storey 12. [REF docs/source/components/nbc105/r90_columns.py.md]"""
    selected = [c for c in columns if c["column"] in TARGETS]
    require(len(selected) == 2 and {c["column"] for c in selected} == TARGETS, "missing transfer columns")
    for target in selected:
        require(target["storey"] == 12 and abs(target["z_m"] - 41.8) < 1e-6, "wrong transfer level")
        stack = sorted((c for c in columns if (c["x_m"], c["y_m"]) == (target["x_m"], target["y_m"])),
                       key=lambda c: c["storey"])
        require([c["storey"] for c in stack[:13]] == list(range(1, 14)), "incomplete stack")
        require(rc.saved_cage(stack[12]).area <= section().area, "steel increase above transfer")
        yield stack[:12]


def replay(data, design, actions, method):
    """Apply to an in-memory method design only. Source design and nonlinear inputs stay immutable. [REF docs/source/components/nbc105/r90_columns.py.md]"""
    require(len(design["combinations"]) == 17 and "ULS_GRAVITY" in design["combinations"]
            and sum(k.startswith(method + "_ULS_") for k in design["combinations"]) == 16, "load set")
    place = {int(r["tag"]) - FRAME_SOLVER_TAG_BASE: at for at, r in enumerate(actions.frames)}
    cage = section()
    rows, joints = [], []
    for stack in lines(design["columns"]):
        changes = {}
        for col in stack:
            i = col["segment"]
            frame = data["frames"][i]
            at = place[i]
            require((col["size_mm"], col["fck_MPa"], col["longitudinal_fy_MPa"]) == (1250, 45, 500)
                    and actions.frames[at]["object"] == col["column"], "unexpected section or recorder")
            height = 1000 * frame["length"]
            values, ids = actions.sets("frame", at, [0, 4, 5])
            direct = interaction(values, height)
            original = rc.saved_cage(col)
            prior = rc.column_use(original, -values[:, 0], values[:, 1], values[:, 2],
                                  size=1250, edge=56, fck=45, fy=500, height_mm=height)
            capped, _ = actions.bending_sets(at, [0, 4, 5])
            j = int(direct.argmax())
            raised, tags = actions.bending_sets(at, [0, 4, 5], factor=rd.BRACE_NEIGHBOUR)
            sensitivity = interaction(raised, height)
            k = int(sensitivity.argmax())
            cap = rc.moment_capacity(cage.curve, -values[ids > 0, 0])
            require(np.isfinite(cap).all(), "invalid joint capacity")
            mr = float(cap.min())
            for node in frame["nodes"]:
                changes[node] = changes.get(node, 0.) + mr - col["Mr_kNm"]
            ties = transverse(col, height)
            rows.append(dict(layout="M5", method=method, column=col["column"], storey=col["storey"],
                             elevation_m=round(col["z_m"], 3), original=rc.bar_text(col),
                             before_ordinary=float(prior.max()), before_capped=col["bending_use"],
                             saved_factor=col["brace_factor"], capped_use=float(interaction(capped, height).max()),
                             proposed=LABEL, steel_pct=cage.area / 15625,
                             clear_mm=cage.gap, ordinary_use=float(direct[j]), ordinary_case=actions.names[ids[j]],
                             annex_B_factor=rd.BRACE_NEIGHBOUR if at in actions.adjacent else 1.,
                             envelope_use=float(sensitivity[k]), envelope_case=actions.names[tags[k]],
                             compression_kN=-raised[k, 0], My_kNm=raised[k, 1], Mz_kNm=raised[k, 2], **ties))
            require(not set(filter(None, col["reason"].split(";"))) - {
                "SECTION_TOO_SMALL_FOR_BENDING", "SECTION_TOO_SMALL_FOR_SHEAR", "NO_HOOP_CHOICE"}, "unexpected flag")
            reasons = []
            if direct[j] > 1:
                reasons.append("SECTION_TOO_SMALL_FOR_BENDING")
            if ties["shear_use"] > 1:
                reasons.append("SECTION_TOO_SMALL_FOR_SHEAR")
            col.update(use=max(float(direct[j]), ties["shear_use"]), case=actions.names[ids[j]],
                       reason=";".join(reasons), linear_cage=LABEL)
        found = set()
        for joint in design["joints"]:
            if joint["node"] not in changes:
                continue
            found.add(joint["node"])
            moment = joint["column_moment_kNm"] + changes[joint["node"]]
            ratio = moment / joint["beam_moment_kNm"]
            # Beam reinforcement unchanged. Restrict credit to the previous joint steel area.
            require(joint["joint_steel_provided_mm2"] <= 10 * 11 * rc.bar_area(16), "check joint ties")
            joint.update(column_moment_kNm=moment, ratio=ratio,
                         strong_column="PASS" if ratio > joint["needed"] else "FAIL")
            joints.append(dict(layout="M5", method=method, node=joint["node"], direction=joint["direction"],
                               ratio=ratio, required=joint["needed"], strength=joint["strong_column"],
                               shear=joint["joint_shear"]))
        require(found == set(changes) - {data["frames"][stack[0]["segment"]]["nodes"][0]}, "joint coverage")
    design["summary"] = rd.summarize(design)
    return rows, joints
