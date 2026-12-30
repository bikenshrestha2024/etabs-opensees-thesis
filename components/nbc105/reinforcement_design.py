"""Design the reinforcement of every member from the saved NBC 105 strength combinations.

[REF NBC105-2025 §3.6 and Annex A §§4.1-4.4, 5.1-5.7, printed pp.60-80]
[REF IS 456:2000 §§38-41 for the section strength that Annex A §5.4 asks for]
[REF docs/source/components/nbc105/reinforcement_design.py.md]

Input: N, V, M and T of the combination stage (gravity and MRSM; ESM on request). Output: bars and hoops of each
beam zone, column, wall pier storey and coupling beam, joint and strong-column checks, brace use, tables, figures and
one JSON file that the nonlinear model can read. It is a calculated design, not the project drawings, and needs an
engineer's review before any other use.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import time

import numpy as np

from components.inputs.output_contract import atomic_json, write_table
from components.nbc105 import rc_section_design as rc, slab_design
from components.nbc105.annex_a_rc_detailing import (
    coupling_beam_diagonal_required, rc_wall_boundary_length_mm, rc_wall_construction_joint, rc_wall_shear_design)

STATE = "REINFORCEMENT_DESIGN"
DESIGN = "Reinforcement_Design.json"
LOADS = "Gravity_Source_Load_Detail_V131.csv"
SCOPE = "CALCULATED_FROM_NBC105_COMBINATIONS_NOT_PROJECT_DRAWINGS"
FY = 500.                                 # user-confirmed Fe500, as in lintel_beam_hinge
COVER = dict(BEAM=25., COLUMN=40., WALL=40.)        # clear cover to the hoop, from the section templates
HOOP_ALLOWANCE = 16.                      # hoop size assumed when the bar position is set
# Horizontal wall bars carry the largest shear the section may take, 0.62 sqrt(fck) of NBC 105:2025 Annex A §5.2(3), printed p. 77.
# A wall that stays strong in bending takes more shear in an earthquake than the reduced ULS forces show, most of all in the upper
# storeys. Three times the ULS shear, the upper limit of ACI 318-19 Eq. 18.10.3.1, was too little in storeys 22 and 23 of the Kobe
# trials. A number sizes the bars for that many times the analysis shear instead. It only changes steel, and 1 gives the NBC minimum.
WALL_SHEAR_FACTOR = None
# One bar setup for all shear walls of M0 to M6: every wall has the same bars, and only the wall ends change above the last storey named.
# ``end_bars`` is (count, diameter) for each 400 mm of wall end, so longer ends hold the same steel ratio. Two curtains of web and horizontal
# bars. The setup is a design choice; ``design_walls`` checks every pier with it and names a pier that needs more.
SAME_WALL_BARS = (
    dict(storeys=5, web=(20., 100.), end_bars=(12, 32.), horizontal=(20., 100.), hoop_mm=16.),
    dict(storeys=None, web=(20., 100.), end_bars=(18, 16.), horizontal=(20., 100.), hoop_mm=12.))
END_BAR_LENGTH = 400.                     # mm of wall end that ``end_bars`` stands for, the end zone of the shortest pier
IS_SHEAR, WALL_SCREEN = "IS_16700_8_5_8_SHEAR", "SHEAR_STRESS_ABOVE_WALL_LIMIT"   # comparisons, never a failure
DIAGONAL_DEG = 33.                        # steepest diagonal, as in lintel_beam_hinge. Deeper bar groups lie flatter
WALL_BAR_FACE = 90.                       # cover 40 with a 25 mm horizontal and a 25 mm vertical bar, when the wall bars are unknown
BRACE_FY, BRACE_GAMMA, BRACE_ALPHA = 345., 1.1, .21   # IS 800:2007 §7.1.2.1, curve a for hot-finished hollow sections
CHS_BASIS = "CHS_IS800_PIN_V1"  # new inverted V models only. Untagged exports keep their historical basis.
CHS_OVERSTRENGTH = 1.25  # [REF NBC 105:2025 Annex B §2.2, printed p. 86] no measured expected yield supplied
RIBBED_ALPHA = .34                                       # curve b of a welded box section with ordinary welds, IS 800:2007 Table 10, printed p. 44
BUCKLED_SHARE = .54          # push left beside a yielding brace, over the yield force: 1 less the largest pull, 0.46, in the trials with the common round tube
END_BAR_STEP = 1.05          # growth of the top bars at the beam ends when the bars at the apex are not enough
MESH_MOMENT = 1.005     # beam bars are chosen for 0.5% more moment: the 1.5 m floor mesh gives 96% of the gravity moment at the column face
MESH_SHEAR = 1.02        # hoops are chosen for 2% more shear: loads within 0.75 m of a column go straight into its node on this mesh
CODE_BUCKLED_SHARE = .3      # the same share in ANSI/AISC 341-22 §F2.3, printed p. 9.1-69. Shown for review
BRACE_NEIGHBOUR = 1.1 * 1.25 * 2.         # NBC 105:2025 Annex B §6.2, Eqs. 6.2.1-2, printed p. 94: P and M of the earthquake part
SIGNS3 = np.array([(a, b, c) for a in (1, -1) for b in (1, -1) for c in (1, -1)], dtype=float)


# --- actions -----------------------------------------------------------------------------------------------------

def validate_cuts(keys, *, wall):
    """Require complete, ordered end pairs before reshaping. [REF docs/source/components/nbc105/reinforcement_design.py.md]"""
    if not keys or len(keys) % 2 or len(set(keys)) != len(keys):
        raise ValueError("Incomplete or repeated member cuts.")
    for a, b in zip(keys[::2], keys[1::2]):
        if wall:
            ends = {"PIER": ("BOTTOM", "TOP"), "COUPLING_BEAM": ("LEFT", "RIGHT")}.get(a[1])
            same = a[:-1] == b[:-1]
        else:
            ends = ("I+", "J-")
            same = a[:-2] == b[:-2] and float(a[-2]) < float(b[-2])
        if not same or (a[-1], b[-1]) != ends:
            raise ValueError(f"Mismatched member or face at {a[0]}.")


def _latest(root, stage, model_sha256, state="LINEAR_FOUNDATION_ULS"):
    """Newest published folder of each strength combination of this exact model."""
    found = {}
    for case in sorted((Path(root) / stage / "RUNS" / state).glob("*")):
        for run in sorted(case.glob("*"), reverse=True):
            card = run / "02_RESULTS" / f"{case.name}.json"
            if card.is_file() and json.loads(card.read_bytes())["model_sha256"] == model_sha256:
                found[case.name] = run / "02_RESULTS"
                break
    return found


def _refuse_other_elements(root, folders, state):
    """Stop when saved combinations model the coupling beams with other elements, or count concrete where the wall plates are now.

    Shell panels were stiffer than the beam elements, so their forces are higher and must not be mixed in.
    [REF docs/source/components/nbc105/reinforcement_design.py.md]
    """
    from components.model.lintel_beam_hinge import linear_coupling_beams
    from components.nbc105.linear_combination_schedule import FOUNDATION_RECEIPT
    from components.nonlinear_time_history.wall_steel_plates import concrete_basis

    now, concrete = linear_coupling_beams(root), concrete_basis(root)
    if now is None:
        return

    def saved(path):
        receipt = next((folder / FOUNDATION_RECEIPT for folder in (path, path.parent) if (folder / FOUNDATION_RECEIPT).is_file()), None)
        return json.loads(receipt.read_bytes()) if receipt else {}

    receipts = {name: saved(path) for name, path in folders.items()}
    full = [name for name, receipt in receipts.items() if concrete and receipt.get("wall_concrete") != concrete]
    if full:
        raise ValueError(f"{len(full)} saved combinations count concrete where the wall plates are. Run the {state} combinations again.")
    other = [name for name, receipt in receipts.items() if receipt.get("coupling_beam_basis", "SHELL") != now]
    if other:
        kind = "shell" if now != "SHELL" else "beam element"
        raise ValueError(f"{len(other)} saved combinations have {kind} coupling beams, this model has not. "
                         f"Run the {state} combinations again.")


def combination_folders(root, model_sha256, *, include_esm=True, source=None, state="ULS"):
    """Folder of every combination used for the design (ULS) or for the serviceability check (SLS).

    ``source`` is a working folder of the combination stage; without it the published runs are used.
    [REF docs/source/components/nbc105/reinforcement_design.py.md]
    """
    from components.nbc105.linear_foundation_combinations import WALL_ACTIONS

    if source:
        found = {p.name: p for method in ("ESM", "MRSM") for p in (Path(source) / method).glob("*") if p.is_dir()}
        for path in found.values():
            if json.loads(path.with_suffix(".json").read_bytes())["model_sha256"] != model_sha256:
                raise ValueError("The combination folder belongs to another model.")
    else:
        found = {**_latest(root, "03_ESM", model_sha256, f"LINEAR_FOUNDATION_{state}"), **_latest(root, "05_MRSM", model_sha256, f"LINEAR_FOUNDATION_{state}")}
    found = {k: v for k, v in found.items() if k.startswith((f"{state}_GRAVITY", f"MRSM_{state}")) or include_esm and k.startswith(f"ESM_{state}")}
    if state == "ULS" and "ULS_GRAVITY" not in found or not any(k.startswith(f"MRSM_{state}") for k in found):
        raise ValueError(f"Run the NBC load combinations for {state} on this export first (gravity and MRSM).")
    old = [name for name, path in found.items() if not (path / WALL_ACTIONS).is_file()]
    if old:
        raise ValueError(f"{len(old)} saved combinations hold no wall section forces. Run the {state} combinations again.")
    _refuse_other_elements(root, found, state)
    return found


def design_folders(root, model_sha256, *, include_esm=True, source=None):
    """ULS combinations, and the SLS combinations when they are saved. Without them the design covers ULS only.

    The serviceability forces have no ductility reduction (R = 1) and a stiffer model, so they govern some members.
    [REF NBC105-2025 §§2.1.3, 4.2, 5.3.2.2, printed pp. 10, 27, 31]
    """
    found = combination_folders(root, model_sha256, include_esm=include_esm, source=source)
    try:
        return found | combination_folders(root, model_sha256, include_esm=include_esm, state="SLS")
    except ValueError as error:
        print(f"[NOTE] The steel covers ULS only. {error}", flush=True)
        return found


class Actions:
    """Gravity part and earthquake part of every combination pair, for frames and walls.

    A spectrum peak has no sign, so each component of the earthquake part may add or subtract by itself.
    [REF docs/source/components/nbc105/reinforcement_design.py.md]
    """
    adjacent = {}                                        # place of a beam or column beside a brace: its earthquake factor
    plates = {}                                          # pier: thickness and elastic share of the steel plate in the wall

    def __init__(self, folders):
        from components.nbc105.linear_foundation_combinations import (
            CAPACITY_GRAVITY, MEMBER_ACTIONS, MEMBER_COMPONENTS, MEMBER_ENVELOPES, WALL_ACTIONS)
        from components.nbc105.wall_section_actions import WALL_COMPONENTS

        from components.shared.response_recorders import action_block
        inventory, labels = {}, {}

        def table(path, names, case):
            keys, values = action_block(path, case, names, inventory.get(names))
            if names not in inventory:
                wall = names == WALL_COMPONENTS
                validate_cuts(keys, wall=wall)
                fields = (("member", "kind", "z_low_m", "z_high_m", "length_m", "thickness_m", "material", "cut")
                          if wall else ("object", "tag", "category", "section", "station_m", "cut"))
                labels[names] = [dict(zip(fields, k, strict=True)) for k in keys[::2]]
                inventory[names] = keys
            return labels[names], values.reshape(-1, 2, 6)

        def load(name):
            folder = folders[name]
            member = folder / (MEMBER_ENVELOPES if name.startswith("MRSM") else MEMBER_ACTIONS)
            return table(member, MEMBER_COMPONENTS, name), table(folder / WALL_ACTIONS, WALL_COMPONENTS, name)

        # The serviceability state has no gravity-only combination, so its first earthquake pair gives the member list.
        gravity = "ULS_GRAVITY" in folders
        (self.frames, frame0), (self.walls, wall0) = load("ULS_GRAVITY" if gravity else next(n for n in sorted(folders) if "_POS_" in n))
        self.names, self.signed = ["ULS_GRAVITY"] * gravity, [True] * gravity
        frame, wall = [(frame0, 0 * frame0)] * gravity, [(wall0, 0 * wall0)] * gravity
        for name in sorted(folders):
            if name.startswith("ULS_GRAVITY_"):
                (_, fg), (_, wg) = load(name)
                frame.append((fg, np.zeros_like(fg)))
                wall.append((wg, np.zeros_like(wg)))
                self.names.append(name)
                self.signed.append(True)
                continue
            if name == "ULS_GRAVITY":
                continue
            if "_NEG_" in name and name.replace("_NEG_", "_POS_") in folders:
                continue
            if "_POS_" not in name or name.replace("_POS_", "_NEG_") not in folders:
                raise ValueError(f"Missing signed action pair for {name}.")
            pair = [load(n) for n in (name, name.replace("_POS_", "_NEG_"))]
            for k, store in enumerate((frame, wall)):
                a, b = pair[0][k][1], pair[1][k][1]
                store.append(((a + b) / 2, (a - b) / 2))
            self.names.append(name.replace("_POS_", "_PM_"))
            self.signed.append(name.startswith("ESM"))
        self.frame_g, self.frame_e = (np.array([v[k] for v in frame]) for k in (0, 1))    # case, member, end, component
        self.wall_g, self.wall_e = (np.array([v[k] for v in wall]) for k in (0, 1))
        if gravity:
            _, self.shear_gravity = table(folders["ULS_GRAVITY"] / CAPACITY_GRAVITY, MEMBER_COMPONENTS, "GRAVITY_1.0D_0.5L")

    def gravity_shear(self, at):
        """Forces of 1.0D + 0.5L of the given members, one array for each layout. [REF docs/source/components/nbc105/common_design.py.md]"""
        return [self.shear_gravity[at]]

    def bending_sets(self, index, components, *, at=None, factor=None):
        """Sets for axial force and bending, with G + factor x E added for a beam or column beside a brace.

        The factor comes from ``brace_factors``. Pass ``factor`` to look at another one, such as the uncapped 2.75.
        [REF NBC105-2025 Annex B §6.2, Eqs. 6.2.1-2, printed p. 94]
        """
        values, cases = self.sets("frame", index, components, at=at)
        if index not in self.adjacent:
            return values, cases
        raised = [k for k, name in enumerate(self.names) if name.startswith(("ESM_ULS_", "MRSM_ULS_"))]
        raise_by = self.adjacent[index] if factor is None else factor
        factor = np.array([raise_by if c in (0, 4, 5) else 1. for c in components])
        more, where = self.sets("frame", index, components, at=at, factor=factor)
        keep = np.isin(where, raised)
        return np.concatenate((values, more[keep])), np.concatenate((cases, where[keep]))

    def sets(self, which, index, components, *, at=None, factor=1.):
        """Every sign combination of the chosen components at both ends: (values, case numbers)."""
        g, e = (self.frame_g, self.frame_e) if which == "frame" else (self.wall_g, self.wall_e)
        g, e = g[:, index][..., components], factor * e[:, index][..., components]
        if at is not None:                               # straight line between the ends; the envelope is convex
            w = np.array([1 - at, at])[None, :, None]
            g, e = (g * w).sum(1, keepdims=True), (e * w).sum(1, keepdims=True)
        signs = SIGNS3[:, :len(components)] if len(components) < 3 else SIGNS3
        signs = np.unique(signs, axis=0)
        same = np.abs(np.abs(signs.sum(1)) - signs.shape[1]) < .5
        out, where = [], []
        for case in range(len(g)):
            s = signs[same] if self.signed[case] else signs
            values = (g[case][:, None, :] + s[None] * e[case][:, None, :]).reshape(-1, signs.shape[1])
            out.append(values)
            where += [case] * len(values)
        return np.concatenate(out), np.array(where)


# --- frames ------------------------------------------------------------------------------------------------------

def _brace_joints(payload, place):
    """{node: [(direction in plan, brace index)]} of the active braces."""
    found = defaultdict(list)
    for i in place:
        frame = payload["frames"][i]
        if frame["category"] == "BRACE":
            for node in frame["nodes"]:
                found[node].append((_plan_direction(payload, frame), i))
    return found


def _plan_direction(payload, frame):
    a, b = (np.array(payload["nodes"][str(n)][:2], float) for n in (frame["nodes"][0], frame["nodes"][-1]))
    length = float(np.hypot(*(b - a)))
    return (b - a) / length if length > 1e-6 else None


def _pushing(payload, frame, joints):
    """Active braces at the ends of a beam or column that push along it. A beam at right angles to a brace takes none of its force."""
    own = _plan_direction(payload, frame) if frame["category"] == "BEAM" else None
    return [i for node in frame["nodes"] for way, i in joints.get(node, ())
            if own is None or way is None or abs(float(own @ way)) > .1]


def beside_braces(payload, place):
    """Places of every segment of the columns that share a node with an active brace, and of the beams that also lie along its plane.

    A brace yields along its own vertical plane. It gives a beam at right angles to that plane neither axial force nor bending, so
    such a beam keeps the ordinary combinations. ``place`` lists the solved members only, so diagonals that stand for dampers do
    not count. [REF NBC105-2025 Annex B §6.2, printed p. 94]
    """
    frames, joints = payload["frames"], _brace_joints(payload, place)
    names = {(frames[i]["category"], str(frames[i]["object"])) for i in place
             if frames[i]["category"] in ("BEAM", "COLUMN") and _pushing(payload, frames[i], joints)}
    return {at for i, at in place.items() if (frames[i]["category"], str(frames[i]["object"])) in names}


def brace_factors(payload, actions, place):
    """Earthquake factor for each beam and column beside a brace: 1.1 x 1.25 x theta, with theta at most 2.0.

    NBC 105 gives theta = 2.0 for steel structures. New pinned CHS trials retain that factor for an adjacent-member
    comparison. Archived models cap theta at the yield force / earthquake force of the most loaded brace on the level.
    [REF NBC105-2025 Annex B §§1, 6.1, 6.2, printed pp. 81, 93-94; IS 800:2007 §§12.2.3, 12.5.1.1-2, printed pp. 87-88]
    """
    # The archived yield cap is a study convention. Keep the full §6.2 comparison for the revised steel.
    if _workpoint_legs(payload, place):
        return {at: BRACE_NEIGHBOUR for at in beside_braces(payload, place)}
    frames, cases = payload["frames"], [k for k, name in enumerate(actions.names) if name.startswith(("ESM_ULS_", "MRSM_ULS_"))]
    worked, level = defaultdict(float), {}
    for i, at in place.items():
        if frames[i]["category"] == "BRACE":
            z = round(min(payload["nodes"][str(n)][2] for n in frames[i]["nodes"]), 3)
            level[i] = z
            yield_kn = BRACE_FY * 1e3 * frames[i]["properties"]["A"]
            force = float(np.abs(actions.frame_e[cases, at][..., 0]).max()) if cases else 0.
            worked[z] = max(worked[z], force / yield_kn)
    theta = {z: max(1., min(2., 1 / v)) if v else 2. for z, v in worked.items()}
    joints, names = _brace_joints(payload, place), defaultdict(float)
    for i in place:
        if frames[i]["category"] in ("BEAM", "COLUMN"):
            key = frames[i]["category"], str(frames[i]["object"])
            names[key] = max([names[key], *(theta[level[b]] for b in _pushing(payload, frames[i], joints))])
    beside = beside_braces(payload, place)
    return {at: 1.1 * 1.25 * names[frames[i]["category"], str(frames[i]["object"])] for i, at in place.items() if at in beside}


def _grade(modulus):
    """fck from the exported concrete modulus. [REF IS 456:2000 §6.2.3.1]"""
    return round((modulus / 1e3 / 5000) ** 2, 1)


def _supports(payload):
    """Nodes that hold a beam: column and wall nodes, with the half width of a column."""
    half = {}
    for shell in payload["shells"]:
        if shell["category"] == "SHEAR WALL":
            half.update((n, 0.) for n in shell["nodes"])
    for frame in payload["frames"]:
        if frame["category"] == "COLUMN":
            half.update((n, frame["physical_width_m"] / 2) for n in frame["nodes"])
    return half


def _expected_push(frame, length):
    """Expected strength of a buckling brace in kN: the smaller of Ry Fy A and Fne A / 0.877, with Fne from Ry Fy and K = 1.

    [REF ANSI/AISC 341-22 §F2.3, printed p. 9.1-69; ANSI/AISC 360-22 §E3, printed pp. 16.1-40 to 41]
    """
    p, expected = frame["properties"], CHS_OVERSTRENGTH * BRACE_FY
    elastic = math.pi ** 2 * p["E"] / 1e3 * min(p["Iy"], p["Iz"]) / p["A"] / length ** 2
    stress = .658 ** (expected / elastic) * expected if expected <= 2.25 * elastic else .877 * elastic
    return min(expected, stress / .877) * 1e3 * p["A"]


def brace_pulls(payload, place, residual=0.):
    """{beam node: downward force in kN} where two active braces meet a beam from below, away from a column or wall.

    The revised sensitivity uses expected tension with no residual compression credit. Earlier trials used a residual
    share of nominal yield. ``place`` lists solved members, so diagonals that dampers replace do not count.
    ``residual`` is the share of its expected compression strength that the pushed pinned round brace keeps, at most 0.3 by ANSI/AISC 341-22.
    [REF NBC105-2025 Annex B §6.1, printed p. 93; ANSI/AISC 341-22 §F2.3(b), printed p. 9.1-69; docs/source/components/nbc105/reinforcement_design.py.md]
    """
    nodes, held, meeting = payload["nodes"], _supports(payload), defaultdict(list)
    # Upper sensitivity for vertical imbalance at each apex. No residual compression is relied on unless ``residual`` is given.
    pinned = _workpoint_legs(payload, place)
    if not 0 <= residual <= CODE_BUCKLED_SHARE or (residual and not pinned):
        raise ValueError(f"The share left after buckling is 0 to {CODE_BUCKLED_SHARE:g} and belongs to pinned round braces.")
    imbalance = CHS_OVERSTRENGTH if pinned else 1 - BUCKLED_SHARE
    for i in place:
        frame = payload["frames"][i]
        if frame["category"] == "BRACE":
            low, high = sorted((frame["nodes"][0], frame["nodes"][-1]), key=lambda n: nodes[str(n)][2])
            way = np.array(nodes[str(high)], float) - nodes[str(low)]
            push = residual * _expected_push(frame, float(np.linalg.norm(way))) if residual else 0.
            meeting[high].append((way / np.linalg.norm(way), BRACE_FY * 1e3 * frame["properties"]["A"], push))
    found = {}
    for node, braces in meeting.items():
        if node in held or len(braces) != 2:
            continue
        (a, first, one), (b, second, two) = braces
        if float(a[:2] @ b[:2]) < 0 < min(a[2], b[2]):
            found[node] = max(imbalance * first * a[2] - two * b[2], imbalance * second * b[2] - one * a[2])
    return found


def beam_zones(payload, apexes=()):
    """Runs of beam segments between supports, cut into end and middle zones of 2d.

    ``apexes`` are nodes where braces meet the beam. The pieces on both sides of such a node are one middle zone, so they get the same bars.
    [REF NBC105-2025 Annex A §4.1.3(f), printed p.63]
    """
    support = _supports(payload)
    beams = defaultdict(list)
    for index, frame in enumerate(payload["frames"]):
        if frame["category"] == "BEAM":
            beams[str(frame["object"])].append(index)
    spans = []
    for name, indices in beams.items():
        indices.sort(key=lambda i: payload["frames"][i]["start"])
        run = []
        for i in indices:
            run.append(i)
            if payload["frames"][i]["nodes"][1] in support or i == indices[-1]:
                spans.append((name, run))
                run = []
    out = []
    for name, run in spans:
        rows = [payload["frames"][i] for i in run]
        start, end = rows[0]["start"], rows[-1]["end"]
        depth = rows[0]["physical_depth_m"]
        reach = 2 * depth
        faces = [support.get(rows[0]["nodes"][0]), support.get(rows[-1]["nodes"][1])]
        kinds = []
        for row in rows:
            middle = (row["start"] + row["end"]) / 2
            kinds.append("START" if faces[0] is not None and middle < start + faces[0] + reach else
                         "END" if faces[1] is not None and middle > end - faces[1] - reach else "MIDDLE")
        apex = next((row["end"] for row in rows[:-1] if row["nodes"][1] in apexes), None)
        if apex is not None:
            kinds = ["MIDDLE" if apex in (row["start"], row["end"]) else "START" if row["end"] < apex else "END" for row in rows]
        out.append(dict(beam=name, segments=run, zones=kinds, start_m=start, end_m=end, half_width_m=faces) | ({} if apex is None else dict(
            apex_m=apex, apex_node=next(row["nodes"][1] for row in rows if row["end"] == apex))))
    return out


def zone_actions(payload, actions, place, span, kind, *, factor=None):
    """Axial force, hogging moment and torque of one beam zone at its supports' faces: (values, case numbers).

    [REF NBC105-2025 Annex A §4.1.3(f), printed p. 63]
    """
    parts, cases = [], []
    for i, zone in zip(span["segments"], span["zones"]):
        if zone != kind:
            continue
        row, half = payload["frames"][i], span["half_width_m"]
        size = row["end"] - row["start"]
        # Moments are taken at the column face, not at the joint centre.
        low = half[0] if i == span["segments"][0] and half[0] else 0.
        high = size - (half[1] if i == span["segments"][-1] and half[1] else 0.)
        for x in {min(low, size), max(high, 0.)}:
            values, where = actions.bending_sets(place[i], [0, 4, 3], at=x / size, factor=factor)
            parts.append(values)
            cases.append(where)
    return np.concatenate(parts), np.concatenate(cases)


def _carry_pull(pull, span, faces, simple, *, width, depth, edge, fck, workpoint=False):
    """Bottom bars at a brace apex that let the beam carry the pull with hinges at the apex and at both column faces.

    Returns the face, the numbers of the check and the reason. ``simple`` is the largest shear of the span under 1.0D + 0.5L as a simple beam.
    [REF NBC105-2025 Annex B §6.1, printed p. 93, and Annex A §4.1.2(c), printed p. 60; docs/source/components/nbc105/reinforcement_design.py.md]
    """
    left, right = span["apex_m"] - span["start_m"] - (span["half_width_m"][0] or 0.), span["end_m"] - span["apex_m"] - (span["half_width_m"][1] or 0.)
    clear, length = left + right, span["end_m"] - span["start_m"]
    def strength(tension, compression):
        return float(rc.moment_capacity(rc.beam_curve(width, depth, tension, compression, edge, fck, FY), 0.))
    ends = [strength(*faces[kind][:2]) if kind in faces and half is not None else 0. for kind, half in zip(("START", "END"), span["half_width_m"])]
    held, gravity = (ends[0] * right + ends[1] * left) / clear, simple * clear ** 2 / (4 * length)
    top, bottom = faces["MIDDLE"][:2]
    need = pull * left * right / clear + gravity
    fits = [f for f in rc.beam_faces(width, edge) if bottom.area <= f.area <= rc.BEAM_MAX_RATIO * width * rc.effective_depth(depth, f, edge)]
    chosen = next((f for f in fits if held + strength(f, top) >= need), fits[-1])
    carried = held + strength(chosen, top)
    # The older 0.54-to-0.30 conversion cannot be applied to the new full expected tension case.
    check = dict(apex_node=span["apex_node"], brace_pull_kN=pull, brace_pull_gravity_kNm=gravity, brace_pull_use=need / carried)
    if workpoint:
        check.update(brace_pull_basis="EXPECTED_TENSION_ZERO_COMPRESSION_SCREEN", chs_basis=CHS_BASIS)
    else:
        code = pull * (1 - CODE_BUCKLED_SHARE) / (1 - BUCKLED_SHARE) * left * right / clear + gravity
        check["brace_pull_code_use"] = code / carried
    return chosen, check, "" if carried >= need else "SECTION_TOO_SMALL_FOR_BRACE_PULL", pull * max(left, right) / clear + simple


def design_beams(payload, actions, place, *, minimum_faces=None):
    """Bars and hoops of every beam zone. [REF NBC105-2025 Annex A §4.1, printed pp. 60–64; IS 456 §§38, 40, 41]"""
    edge = COVER["BEAM"] + HOOP_ALLOWANCE
    result, pulls = [], getattr(actions, "pulls", {})
    # CommonActions can use the bare M0 frame as the carrier for governing pulls from M1–M6.
    workpoint = _workpoint_legs(payload, place, getattr(actions, "parts", ()))
    if workpoint and not hasattr(actions, "pulls"):
        pulls = brace_pulls(payload, place)
    for span in beam_zones(payload, pulls):
        rows = [payload["frames"][i] for i in span["segments"]]
        width, depth = 1e3 * rows[0]["physical_width_m"], 1e3 * rows[0]["physical_depth_m"]
        fck, length = _grade(rows[0]["properties"]["E"]), span["end_m"] - span["start_m"]
        clear = length - sum(h or 0. for h in span["half_width_m"])
        data = {}
        for kind in dict.fromkeys(span["zones"]):
            shear, torque, axial = [], [], 0.
            for i, zone in zip(span["segments"], span["zones"]):
                if zone != kind:
                    continue
                at = place[i]
                g, e = actions.frame_g[:, at], actions.frame_e[:, at]
                shear.append((np.abs(g[..., 2]) + np.abs(e[..., 2])).max())
                torque.append((np.abs(g[..., 3]) + np.abs(e[..., 3])).max())
                axial = max(axial, float((np.abs(e[..., 0]) - g[..., 0]).max()))
            values, cases = zone_actions(payload, actions, place, span, kind)
            data[kind] = dict(N=-values[:, 0], M=values[:, 1], T=values[:, 2], case=cases, V=float(max(shear)),
                              Tmax=float(max(torque)), Nmax=axial)

        def select(least, data=data, width=width, depth=depth, fck=fck):
            faces, floor = {}, 0.
            for _ in range(3):
                for kind, d in data.items():
                    faces[kind] = rc.select_beam_faces(d["N"], MESH_MOMENT * d["M"], d["T"], width=width, depth=depth, edge=edge, fck=fck, fy=FY,
                                                       column_face=kind != "MIDDLE", floor_area=floor, minimum_areas=least[kind])
                need = .25 * max(faces[k][0].area for k in faces if k != "MIDDLE") if set(faces) - {"MIDDLE"} else 0.
                if need <= floor:
                    break
                floor = need
            return faces

        least = {kind: minimum_faces[(span["beam"], kind)] if minimum_faces else (0., 0.) for kind in data}
        faces = select(least)
        at = [place[i] for i in span["segments"]]
        floors = [(gravity, (gravity[-1, 1, 4] - gravity[0, 0, 4]) / length) for gravity in actions.gravity_shear(at)]
        pulled, pull_reason, pull_shear = {}, "", 0.
        if "apex_node" in span:
            hanging = max(float(np.abs(gravity[:, :, 2] - turn).max()) for gravity, turn in floors)
            while True:
                bars, pulled, pull_reason, pull_shear = _carry_pull(pulls[span["apex_node"]], span, faces, hanging, width=width, depth=depth, edge=edge, fck=fck, workpoint=workpoint)
                if not pull_reason:
                    break
                least = {k: v if k == "MIDDLE" else (END_BAR_STEP * faces[k][0].area, v[1]) for k, v in least.items()}      # the middle is full
                try:
                    faces = select(least)
                except ValueError:                        # no larger bars fit at the ends either
                    break
            faces["MIDDLE"] = (faces["MIDDLE"][0], bars, *faces["MIDDLE"][2:])
        strength = {}
        for kind, (top, bottom, *_rest) in faces.items():
            strength[kind] = [float(rc.moment_capacity(rc.beam_curve(width, depth, a, b, edge, fck, FY), 0.))
                              for a, b in ((top, bottom), (bottom, top))]          # hogging, sagging
        ends = [strength.get("START"), strength.get("END")]
        sway = 0.
        if all(ends):
            sway = rc.OVERSTRENGTH * max(ends[0][1] + ends[1][0], ends[0][0] + ends[1][1]) / clear
        for kind, d in data.items():
            chosen = [k for k, zone in enumerate(span["zones"]) if zone == kind]
            simple = max(float(np.abs(gravity[chosen][:, :, 2] - turn).max()) for gravity, turn in floors)
            capacity = simple + sway if sway else 0.
            top, bottom, bending, reason = faces[kind]
            twist = rc.torsion_moment(d["T"], width, depth)
            def uses(axial, moment, extra, top=top, bottom=bottom):
                return [float(rc.use(np.maximum(need, 0.), rc.moment_capacity(rc.beam_curve(width, depth, a, b, edge, fck, FY), axial)).max())
                        for need, a, b in ((moment + extra, top, bottom), (extra - moment, bottom, top))]

            use_hogging, use_sagging = uses(d["N"], d["M"], twist)
            factor, full = actions.adjacent.get(place[span["segments"][0]], 1.), None
            if factor > 1:                                # the uncapped rule of Annex B §6.2, for review only
                values, _ = zone_actions(payload, actions, place, span, kind, factor=BRACE_NEIGHBOUR)
                full = min(9.99, max(uses(-values[:, 0], values[:, 1], rc.torsion_moment(values[:, 2], width, depth))))
            hoops = rc.select_beam_hoops(MESH_SHEAR * max(d["V"], capacity, pull_shear), d["Tmax"], width=width, depth=depth, edge=edge,
                                         tension=top, opposite=bottom, fck=fck, fy=FY,
                                         hinge=kind != "MIDDLE" or bool(pulled), smallest_bar=min(top.diameter, bottom.diameter),
                                         tie_centre=COVER["BEAM"] + 6)
            worst = int(np.argmax(np.abs(d["M"])))
            compressed = d["Nmax"] * 1e3 / (width * depth) > .08 * fck
            result.append(dict(
                beam=span["beam"], zone=kind, segments=[span["segments"][k] for k in chosen], width_mm=width, depth_mm=depth,
                fck_MPa=fck, z_m=float(payload["nodes"][str(rows[0]["nodes"][0])][2]), span_m=length,
                case=actions.names[d["case"][worst]], M_kNm=float(d["M"][worst]), M_hogging_kNm=float(d["M"].max()),
                M_sagging_kNm=float(-d["M"].min()), N_compression_kN=float(d["N"].max()), N_tension_kN=float(-d["N"].min()),
                T_kNm=d["Tmax"], V_analysis_kN=d["V"], V_capacity_kN=capacity,
                top=[top.count, top.diameter, top.layers], bottom=[bottom.count, bottom.diameter, bottom.layers], side=list(rc.side_bars(width, depth)),
                Mr_hogging_kNm=strength[kind][0], Mr_sagging_kNm=strength[kind][1], hoops=hoops, bending_use=bending,
                use_hogging=use_hogging, use_sagging=use_sagging,
                beside_brace=factor > 1, brace_factor=factor, full_rule_use=full,
                use=max(bending, hoops["use"], pulled["brace_pull_use"] if pulled and kind == "MIDDLE" else 0.),
                reason=";".join(v for v in (reason, pull_reason if kind == "MIDDLE" else "", hoops["reason"], "COLUMN_RULES_FOR_AXIAL_FORCE" if compressed else "") if v))
                | (dict(pulled if kind == "MIDDLE" else {}, V_brace_pull_kN=pull_shear) if pulled else {}))
    return result


def _joints(payload, beams):
    """Beam ends at every column node: node -> axis -> side -> strength row."""
    out = defaultdict(lambda: defaultdict(dict))
    columns = {n for f in payload["frames"] if f["category"] == "COLUMN" for n in f["nodes"]}
    for beam in beams:
        if beam["zone"] == "MIDDLE":
            continue
        frame = payload["frames"][beam["segments"][0 if beam["zone"] == "START" else -1]]
        node = frame["nodes"][0 if beam["zone"] == "START" else 1]
        if node in columns:
            direction = np.array(frame["basis"][0]) * (1 if beam["zone"] == "START" else -1)
            axis = int(np.argmax(np.abs(direction[:2])))
            out[node][axis][int(np.sign(direction[axis]))] = beam
    return out


def _beam_sum(sides):
    """Largest beam moment sum at a joint: one side hogs while the other sags."""
    pair = [sides.get(s) for s in (1, -1)]
    value = lambda row, key: row[key] if row else 0.
    return max(value(pair[0], "Mr_hogging_kNm") + value(pair[1], "Mr_sagging_kNm"),
               value(pair[0], "Mr_sagging_kNm") + value(pair[1], "Mr_hogging_kNm"))


def design_columns(payload, actions, place, beams, *, column_fy=FY, fixed_cages=None):
    """Cages, hoops, strong-column and joint checks. [REF NBC105-2025 Annex A §§4.2-4.4, printed pp. 64–74; IS 456 §39]"""
    if column_fy not in (500., 550.):
        raise ValueError("Trial column bars must be Fe500 or Fe550")
    edge = COVER["COLUMN"] + HOOP_ALLOWANCE
    joints = _joints(payload, beams)
    lines = defaultdict(list)
    for index, frame in enumerate(payload["frames"]):
        if frame["category"] == "COLUMN":
            lines[tuple(round(v, 4) for v in payload["nodes"][str(frame["nodes"][0])][:2])].append(index)
    rows, joint_rows = [], []
    shaken = [k for k, name in enumerate(actions.names) if not name.endswith("ULS_GRAVITY")]
    for xy, indices in lines.items():
        indices.sort(key=lambda i: payload["frames"][i]["start"] + payload["nodes"][str(payload["frames"][i]["nodes"][0])][2])
        store = []
        for i in indices:
            frame = payload["frames"][i]
            size = 1e3 * frame["physical_width_m"]
            if abs(frame["physical_depth_m"] * 1e3 - size) > 1e-6:
                raise ValueError("Only square columns are designed here.")
            fck = _grade(frame["properties"]["E"])
            values, where = actions.bending_sets(place[i], [0, 4, 5])
            plain, plain_case = actions.sets("frame", place[i], [0, 4, 5])        # shear and joints follow the plain combinations
            # A longitudinal layout with too few tie positions may pass flexure
            # yet fail the outer link dimension in Annex A §4.3(c). Screen before
            # strength, vertical continuity and joint capacity select a cage.
            g, e = actions.frame_g[:, place[i]], actions.frame_e[:, place[i]]
            analysis = float((np.abs(g[..., 1:3]) + np.abs(e[..., 1:3])).max())
            sides = [s for node in frame["nodes"] for s in joints.get(node, {}).values()]
            capacity = rc.OVERSTRENGTH * max(map(_beam_sum, sides), default=0.) / frame["length"]
            beam_depth = max((s["depth_mm"] for side in sides for s in side.values()), default=0.)
            menu = rc.column_cages(size, edge)
            if fixed_cages is not None:
                # P25 rechecks the full common column cage, even when the new elastic
                # load envelope alone would allow fewer bars. [REF docs/validation/P25.md]
                retained = fixed_cages[i]
                if retained["size_mm"] != size or str(frame["object"]) != retained["column"]:
                    raise ValueError("Mismatched fixed column cage")
                menu = (rc.saved_cage(retained),)
            options = {cage: rc.select_column_hoops(
                max(analysis, capacity), float((-plain[:, 0]).min()), size=size, edge=edge, cover=COVER["COLUMN"],
                cage=cage, fck=fck, fy=FY, clear_mm=1e3 * frame["length"] - beam_depth) for cage in menu}
            feasible = tuple(cage for cage in menu if not options[cage]["reason"])
            store.append(dict(index=i, frame=frame, size=size, fck=fck, plain=-plain[np.isin(plain_case, shaken), 0],
                              N=-values[:, 0], My=values[:, 1], Mz=values[:, 2], case=where,
                              menu=feasible or menu, pick=0, options=options, analysis=analysis, capacity=capacity))

        def used(c, k):
            return rc.column_use(c["menu"][k], c["N"], c["My"], c["Mz"], size=c["size"], edge=edge, fck=c["fck"], fy=column_fy,
                                 height_mm=1e3 * c["frame"]["length"])

        for c in store:
            c["pick"] = next((k for k in range(len(c["menu"])) if used(c, k).max() <= 1), len(c["menu"]) - 1)
            c["needed"] = c["menu"][c["pick"]].area       # before vertical continuity and the strong-column rule add steel

        def strength(c):
            curve = rc.column_curve(c["size"], c["menu"][c["pick"]], edge, c["fck"], column_fy)
            return float(np.nan_to_num(rc.moment_capacity(curve, c["plain"])).min())

        def continuous():
            # Bars may stop going up, never start.
            for below, above in zip(store[-2::-1], store[:0:-1]):
                need = above["menu"][above["pick"]].area
                while below["menu"][below["pick"]].area < need - 1 and below["pick"] < len(below["menu"]) - 1:
                    below["pick"] += 1

        continuous()
        checks = []
        for k, c in enumerate(store):
            node = c["frame"]["nodes"][1]
            above = store[k + 1] if k + 1 < len(store) else None
            for axis, sides in joints.get(node, {}).items():
                need = _beam_sum(sides)
                pair = [c] + ([above] if above else [])
                while above and sum(map(strength, pair)) <= rc.COLUMN_BEAM_RATIO * need:
                    weak = min((p for p in pair if p["pick"] < len(p["menu"]) - 1), key=strength, default=None)
                    if weak is None:
                        break
                    weak["pick"] += 1
                checks.append((k, node, axis, sides, need, above is None))
        continuous()
        for k, c in enumerate(store):
            frame, cage = c["frame"], c["menu"][c["pick"]]
            ratio = used(c, c["pick"])
            worst = int(np.argmax(ratio))
            g, e = actions.frame_g[:, place[c["index"]]], actions.frame_e[:, place[c["index"]]]
            analysis, capacity, hoops = c["analysis"], c["capacity"], c["options"][cage]
            c["hoops"], c["shear"] = hoops, max(analysis, capacity)
            factor, full = actions.adjacent.get(place[c["index"]], 1.), None
            if factor > 1:                                # the uncapped rule of Annex B §6.2, for review only
                values, _ = actions.bending_sets(place[c["index"]], [0, 4, 5], factor=BRACE_NEIGHBOUR)
                full = min(9.99, float(rc.column_use(cage, -values[:, 0], values[:, 1], values[:, 2], size=c["size"], edge=edge, fck=c["fck"], fy=column_fy,
                                           height_mm=1e3 * frame["length"]).max()))
            rows.append(dict(
                column=str(frame["object"]), longitudinal_fy_MPa=column_fy, segment=c["index"], x_m=xy[0], y_m=xy[1],
                z_m=float(payload["nodes"][str(frame["nodes"][0])][2]), storey=k + 1, size_mm=c["size"], fck_MPa=c["fck"],
                case=actions.names[c["case"][worst]], N_kN=float(c["N"][worst]), My_kNm=float(c["My"][worst]), Mz_kNm=float(c["Mz"][worst]),
                N_max_kN=float(c["N"].max()), N_min_kN=float(c["N"].min()), V_analysis_kN=analysis, V_capacity_kN=capacity,
                T_kNm=float((np.abs(g[..., 3]) + np.abs(e[..., 3])).max()),
                beside_brace=factor > 1, brace_factor=factor, full_rule_use=full,
                bars_per_side=cage.per_side, bar_mm=cage.diameter, bars=cage.count, bundle=cage.bundle, corner_bars=cage.corner, steel_needed_mm2=c["needed"], steel_ratio=cage.area / c["size"] ** 2,
                Mr_kNm=strength(c), hoops=hoops, bending_use=float(ratio.max()), use=float(max(ratio.max(), hoops["use"])),
                reason=";".join(v for v in ("SECTION_TOO_SMALL_FOR_BENDING" if ratio.max() > 1 else "", hoops["reason"]) if v)))
        for k, node, axis, sides, need, roof in checks:
            c, above = store[k], store[k + 1] if k + 1 < len(store) else None
            total = strength(c) + (strength(above) if above else 0.)
            faces = sum(len(s) for s in joints[node].values())
            bj, hc = min(max(s["width_mm"] for s in sides.values()), c["size"]), c["size"]
            shear_strength = {4: 1.5, 3: 1.2}.get(faces, 1.) * bj * hc * math.sqrt(c["fck"]) / 1e3
            area = lambda bars: bars[0] * rc.bar_area(bars[1])
            tension = max(area(sides[s]["top"]) + (area(sides[-s]["bottom"]) if -s in sides else 0.) for s in sides)
            # §4.4.1.2 with the column shear that goes with yielding beams (Eq. 4.2.3.1).
            demand = 1.25 * FY * tension / 1e3 - rc.OVERSTRENGTH * need / c["frame"]["length"]
            needed = max(demand - shear_strength, 0.) * 1e3 / FY
            layers = math.floor(min(s["depth_mm"] for s in sides.values()) / c["hoops"].get("spacing_mm", 100.))
            provided = layers * c["hoops"].get("legs", 0) * rc.bar_area(c["hoops"].get("hoop_mm", 0.))
            joint_rows.append(dict(
                node=node, x_m=xy[0], y_m=xy[1], z_m=float(payload["nodes"][str(node)][2]), direction="XY"[axis], beam_faces=faces,
                column_moment_kNm=total, beam_moment_kNm=need, ratio=total / need, needed=rc.COLUMN_BEAM_RATIO, roof=roof,
                strong_column="WAIVED_AT_ROOF" if roof else "PASS" if total > rc.COLUMN_BEAM_RATIO * need else "FAIL",
                joint_shear_kN=demand, joint_strength_kN=shear_strength, joint_steel_needed_mm2=needed, joint_steel_provided_mm2=provided,
                joint_shear="PASS" if needed <= provided else "FAIL"))
    return rows, joint_rows


def brace_strengths(area, slender, fy, imperfection):
    """Axial gross tension yield and compression resistance in kN for mm², KL/r and MPa.

    Supplementary IS 800:2007 §§6.2, 7.1.2.1 and Tables 7, 10. No connection or local class check.
    [REF docs/source/components/nbc105/reinforcement_design.py.md]
    """
    if not all(math.isfinite(x) and x > 0 for x in (area, slender, fy, imperfection)):
        raise ValueError("Expected positive area, slenderness, yield stress and imperfection factor")
    lam = math.sqrt(fy * slender ** 2 / (math.pi ** 2 * rc.E_STEEL))
    phi = .5 * (1 + imperfection * (lam - .2) + lam ** 2)
    yielding = fy / BRACE_GAMMA * area / 1e3
    return yielding, yielding * min(1., 1 / (phi + math.sqrt(phi ** 2 - lam ** 2)))


def _workpoint_legs(payload, place, parts=()):
    """The solved set excludes mass-only FVD placeholders. Do not combine incompatible leg models."""
    cases = [(part.payload, part.place) for part in parts] if parts else [(payload, place)]
    bases = {model["frames"][i].get("properties", {}).get("chs_basis")
             for model, active in cases for i in active if model["frames"][i]["category"] == "BRACE"}
    if bases - {None} and bases != {CHS_BASIS}:
        raise ValueError("Mixed or unrecognised CHS design bases in the active steel legs.")
    return bases == {CHS_BASIS}


def chs_moduli():
    """Return the common project E and isotropically consistent G in kN/m².

    [REF IS 800:2007 §2.2.4.1, E and Poisson ratio. docs/source/components/nbc105/reinforcement_design.py.md]
    """
    from components.sections.strip_buckling import POISSON

    e = rc.E_STEEL * 1000.
    return e, e / (2 * (1 + POISSON))


def chs_resistance(frame, nodes, *, fy_kPa=None, e_kPa=None):
    """Verify a pinned CHS at its actual workpoints and return both resistance and comparison values.

    [REF IS 800:2007 §§2.2.4.1, 6.2, 7.1.2.1, 7.2 and Tables 5, 7, 10. NBC 105:2025 Annex B §§2, 6]
    [REF docs/source/components/nbc105/reinforcement_design.py.md]
    """
    from components.nbc105.annex_b_steel_detailing import concentric_brace_slenderness
    from components.nonlinear_time_history.buckling_braces import round_section

    p = frame["properties"]
    if (p.get("chs_basis") != CHS_BASIS or frame.get("brace_layout") != "Inverted V"
            or not all(frame.get(k) for k in ("hinged_brace", "release_i", "release_j"))
            or len(frame["nodes"]) != 2 or p.get("ribs_m") or len(p.get("round_m", ())) != 2):
        raise ValueError("Expected a tagged CHS inverted V leg with two released workpoints and no ribs.")
    e, g = chs_moduli()
    if ((fy_kPa is not None and not math.isclose(fy_kPa, 1e3 * BRACE_FY))
            or (e_kPa is not None and not math.isclose(e_kPa, e))):
        raise ValueError("CHS material override conflicts with the design basis.")
    a, b = [nodes[str(n)] for n in frame["nodes"]]
    length = math.dist(a, b)
    if (not math.isfinite(length) or not math.isclose(frame["length"], length)
            or math.isclose(a[2], b[2]) or math.dist(a[:2], b[:2]) <= 0):
        raise ValueError("CHS workpoint length disagrees with the inclined leg geometry.")
    area, inertia = round_section(*p["round_m"])
    expected = dict(A=area, Iy=inertia, Iz=inertia, J=2 * inertia, E=e, G=g)
    name = "{:g}*{:g} CHS".format(*(x * 1000 for x in p["round_m"]))
    if p.get("section") != name or any(not math.isclose(p[k], v) for k, v in expected.items()):
        raise ValueError("CHS properties disagree with the declared round section or steel stiffness.")
    limit = concentric_brace_slenderness(brace_type=frame["brace_layout"], brace_length_mm=length * 1e3,
        effective_length_factor=1., radius_gyration_mm=1e3 * math.sqrt(inertia / area), E_mpa=e / 1e3, fy_mpa=BRACE_FY)
    alpha = brace_curve(p["section"])
    td, cd = brace_strengths(area * 1e6, limit["slenderness"], BRACE_FY, alpha)
    return dict(chs_basis=CHS_BASIS, E_MPa=e / 1e3, G_MPa=g / 1e3, fy_MPa=BRACE_FY,
                effective_length_m=length, K=1., slenderness=limit["slenderness"], buckling_alpha=alpha,
                nbc_klr_limit=limit["upper_inclusive"], nbc_klr_pass=limit["slenderness_pass"],
                gamma_m0=BRACE_GAMMA, design_tension_kN=td, design_compression_kN=cd,
                nominal_tension_kN=td * BRACE_GAMMA, nominal_compression_kN=cd * BRACE_GAMMA,
                expected_factor=CHS_OVERSTRENGTH, product_status="NOT_VERIFIED")


def brace_free_lengths(payload):
    """Length of every steel brace between the faces of the beams that hold its ends, {place in the frame list: metres}.

    New pinned CHS models use both workpoints. The archived model deducts half the depth of each in-plane beam.
    The gusset plates stay in the length and both ends count as pinned, K = 1.0.
    [REF NBC105-2025 Annex B §1, printed p. 82, effective length between points of effective restraint;
    ASCE/SEI 41-17 §9.5.2.3.2, printed p. 125, end to end of the brace with gusset plates]
    """
    beams = defaultdict(list)
    for frame in payload["frames"]:
        if frame["category"] == "BEAM" and frame.get("physical_depth_m"):
            for node in (frame["nodes"][0], frame["nodes"][-1]):
                beams[str(node)].append(frame)
    line = lambda frame: np.subtract(*(payload["nodes"][str(frame["nodes"][k])] for k in (-1, 0)))

    def in_plane(beam, along):
        across = line(beam)
        return abs(across[0] * along[1] - across[1] * along[0]) < 1e-6 * math.hypot(*across[:2]) * math.hypot(*along[:2])

    lengths = {}
    for index, frame in enumerate(payload["frames"]):
        if frame["category"] != "BRACE":
            continue
        if "chs_basis" in frame["properties"]:
            lengths[index] = chs_resistance(frame, payload["nodes"])["effective_length_m"]
            continue
        along, inside = line(frame), 0.
        for node in (frame["nodes"][0], frame["nodes"][-1]):
            inside += min((beam["physical_depth_m"] for beam in beams[str(node)] if in_plane(beam, along)), default=0.) / 2
        lengths[index] = frame["length"] * (1 - inside / abs(along[2])) if abs(along[2]) > inside else frame["length"]
    return lengths


def brace_curve(section):
    """Imperfection factor of the buckling curve of one brace section.

    Use curve b for the provisional cold-formed CHS. Do not credit the hot-rolled curve without evidence.
    [REF IS 800:2007 §7.1.2.1, Tables 7 and 10; docs/source/components/nbc105/reinforcement_design.py.md]
    """
    return (RIBBED_ALPHA if " ribs " in section or section.endswith(" CHS") else
            .49 if section in ("450*450*16 SHS", "500*500*16 SHS", "500*500*20 SHS") else BRACE_ALPHA)


def design_braces(payload, actions, place):
    """Axial use of the steel outrigger members, and the force their end connections must carry.

    Connection force is a demand for detailing. Actual connection strength and rotation capacity require separate checks.
    ``floor_pull_kN`` is the horizontal part of the raised force, capped at yield only in archived trials. Rigid floors hide it, so the
    steel it needs along the beam line is listed apart and is not in the beam bars.
    [REF IS 800:2007 §§6.2, 7.1.2.1, curve a; NBC105-2025 Annex B §3.1(c), Eq. 3.1, printed p. 87; §6.1.4, printed p. 94]
    """
    workpoint = _workpoint_legs(payload, place)
    out, factor = [], max(getattr(actions, "adjacent", {}).values(), default=1.)
    free = {} if workpoint else brace_free_lengths(payload)
    for index, at in place.items():
        frame = payload["frames"][index]
        if frame["category"] != "BRACE":
            continue
        p = frame["properties"]
        area = p["A"] * 1e6
        if workpoint:
            details = chs_resistance(frame, payload["nodes"])
            yielding, buckling = details["design_tension_kN"], details["design_compression_kN"]
        else:
            radius = 1e3 * math.sqrt(min(p["Iy"], p["Iz"]) / p["A"])
            slender = 1e3 * free[index] / radius
            alpha = brace_curve(p["section"])
            yielding, buckling = brace_strengths(area, slender, BRACE_FY, alpha)
            details = dict(effective_length_m=free[index], slenderness=slender, buckling_alpha=alpha)
        g, e = actions.frame_g[:, at, :, 0], actions.frame_e[:, at, :, 0]
        pull, push = float((g + abs(e)).max()), float((abs(e) - g).max())
        ratio = max(pull / yielding, push / buckling)
        ends = [np.array(payload["nodes"][str(n)], float) for n in (frame["nodes"][0], frame["nodes"][-1])]
        raised = float((abs(g) + factor * abs(e)).max())
        if not workpoint:
            raised = min(BRACE_FY * area / 1e3, raised)
        floor = raised * float(np.hypot(*(ends[1] - ends[0])[:2])) / frame["length"]
        out.append(dict(brace=str(frame["object"]), segment=index, z_m=float(payload["nodes"][str(frame["nodes"][0])][2]),
                        section=p["section"], brace_layout=frame.get("brace_layout", "X"),
                        length_m=frame["length"], tension_kN=pull, compression_kN=push,
                        yield_kN=yielding, buckling_kN=buckling, use=ratio, **details,
                        connection_kN=1.1 * 1.25 * BRACE_FY * area / 1e3, floor_pull_kN=floor, floor_steel_mm2=floor * 1e3 / (.87 * FY),
                        reason="NBC_BRACE_SLENDERNESS" if not details.get("nbc_klr_pass", True) else
                        "" if ratio <= 1 else "BRACE_TOO_SMALL"))
    return out


# --- walls -------------------------------------------------------------------------------------------------------

def nbc_failure(member):
    """True when a wall or coupling beam fails an NBC 105 Annex A rule.

    Designs saved before 24 December 2026 keep the side references in the reason, so they are left out here.
    [REF docs/source/components/nbc105/reinforcement_design.py.md]
    """
    return bool(set(member["reason"].split(";")) - {"", IS_SHEAR, WALL_SCREEN})


def connected_lengths(walls):
    """Length in mm of the whole wall that each pier belongs to. Piers joined by coupling beams above the doors are one wall with openings.

    [REF NBC105-2025 Annex A §§5.1(3), 5.6(1), printed pp. 76, 79; docs/source/components/nbc105/reinforcement_design.py.md]
    """
    lines = defaultdict(lambda: defaultdict(set))
    for row in walls:
        plane, _, extent = row["member"].split("_", 2)
        lines[plane][row["kind"]].add(tuple(float(v) for v in extent.removeprefix("gap").lstrip("XY").split("-")))
    joined = {}
    for plane, kinds in lines.items():
        runs = []
        for low, high in sorted(kinds["PIER"] | kinds["COUPLING_BEAM"]):
            if runs and low <= runs[-1][1] + 1e-6:
                runs[-1][1] = max(high, runs[-1][1])
            else:
                runs.append([low, high])
        joined[plane] = runs
    out = {}
    for row in walls:
        if row["kind"] == "PIER":
            plane, _, extent = row["member"].split("_", 2)
            start = float(extent.lstrip("XY").split("-")[0])
            low, high = next(r for r in joined[plane] if r[0] - 1e-6 <= start < r[1])
            out[row["member"]] = round(1e3 * (high - low), 3)
    return out


def diagonal_anchorage_mm(fck, diameter):
    """Fe500 tension bars, NBC 105:2025 Annex A Table 4.3 p.74 and §5.5(3) p.79. [REF docs/source/components/nbc105/reinforcement_design.py.md]"""
    if not math.isfinite(fck) or fck < 20 or not math.isfinite(diameter) or diameter <= 0 or FY != 500:
        raise ValueError("Check the concrete and Fe500 diagonal bar grade and size.")
    # Round an intermediate concrete grade down to the next tabulated grade.
    factor = next(ld for grade, ld in ((40, 36), (35, 40), (30, 45), (25, 49), (20, 57)) if fck >= grade)
    return 1.5 * factor * diameter


def joined_walls(walls, beam, *, seats=False):
    """Adjacent pier thicknesses, or plan length available to each end (mm).

    Split a jamb between two adjacent headers at mid-length for the straight-bar
    projection screen only. Always verify the vertical path and boundary steel.
    [REF docs/source/components/nbc105/reinforcement_design.py.md]
    """
    plane, _, extent = beam["member"].split("_", 2)
    low, high = (float(v) for v in extent.removeprefix("gap").split("-"))
    neighbours = []
    if seats:
        for row in walls:
            if (row["kind"] == "COUPLING_BEAM" and row["member"].startswith(plane + "_")
                    and abs(float(row["z_low_m"]) - float(beam["z_low_m"])) < 1e-3):
                neighbours.extend(float(v) for v in row["member"].split("_gap")[1].split("-"))
    found = {}
    for row in walls:
        side, _, run = row["member"].split("_", 2)
        if row["kind"] == "PIER" and side == plane and abs(float(row["z_high_m"]) - float(beam["z_low_m"])) < 1e-3:
            start, end = (float(v) for v in run.lstrip("XY").split("-"))
            def dimension(far):
                if not seats:
                    return round(1e3 * float(row["thickness_m"]), 3)
                shared = any(abs(edge - far) < 1e-3 for edge in neighbours)
                return round((end - start) * (500 if shared else 1000), 3)

            if abs(end - low) < 1e-3:
                found["left"] = dimension(start)
            if abs(start - high) < 1e-3:
                found["right"] = dimension(end)
    return tuple(found[k] for k in ("left", "right") if k in found)


def _piers_beside(piers, beam):
    """The designed piers beside, below and above a coupling beam, where its diagonals run on."""
    line, _, opening = beam["member"].split("_", 2)
    low, high = (float(v) for v in opening.removeprefix("gap").split("-"))
    bottom, top = float(beam["z_low_m"]) - 1., float(beam["z_high_m"]) + 1.
    for pier in piers:
        side, levels, run = pier["pier"].split("_", 2)
        start, end = (float(v) for v in run.lstrip("XY").split("-"))
        z0, z1 = (float(v) for v in levels.lstrip("Z").split("-"))
        if side == line and min(abs(end - low), abs(start - high)) < 1e-3 and z0 < top and z1 > bottom:
            yield pier


def wall_bar_face(piers, beam):
    """Distance in mm from the wall face to the inner side of its vertical bars, where the diagonals of a beam pass.

    The diagonals run into the piers beside, below and above the beam, so the thickest bars of these piers count.
    [REF docs/source/components/nbc105/reinforcement_design.py.md]
    """
    faces = []
    for pier in _piers_beside(piers, beam):
        vertical = max(bars[-1 if name == "end_bars" else 0] for name in ("web_bars", "end_bars") if (bars := pier.get(name)))
        faces.append(COVER["WALL"] + (pier["horizontal_bars"] or (25.,))[0] + vertical)
    return max(faces, default=WALL_BAR_FACE)


def beam_width_flag(width, joined):
    """A coupling beam needs a wall at both ends and may not be wider than either. [REF NBC105-2025 Annex A §5.5(1), printed p. 78]"""
    if len(joined) != 2:
        return "COUPLING_BEAM_WITHOUT_TWO_WALLS"
    return "COUPLING_BEAM_WIDER_THAN_WALL" if width > min(joined) + .5 else ""


def core_limits(*, fck, width, depth, force, axial_min=None, wall_length=None):
    """NBC detailing flags and the IS side reference, in mm, kN and MPa. Compression positive, None for a beam.

    NBC 105 decides: ``core_flags`` holds only Annex A violations. ``reference_flags`` names an exceeded IS limit and
    never fails a member. ``wall_length`` is the length of the whole wall when ``depth`` is only one pier of it.
    [REF NBC105-2025 Annex A §§5.1-5.2; side reference IS 16700:2023 §8.5.8 p.13, IS 456 Table 20]
    """
    from components.nbc105.annex_a_rc_detailing import rc_wall_detailing_screen

    if not all(math.isfinite(v) for v in (fck, width, depth, force)) or min(width, depth) <= 0 or force < 0:
        raise ValueError("Invalid section or factored shear.")
    beam = axial_min is None
    if not beam and not math.isfinite(axial_min):
        raise ValueError("Unknown pier axial envelope.")
    limit = rc.TABLE_20_M40 if fck >= 40 else {15: 2.5, 20: 2.8, 25: 3.1, 30: 3.5, 35: 3.7}.get(fck)
    if limit is None:
        raise ValueError("Check concrete grade against IS 456 Table 20.")
    half = beam or axial_min < 0
    if half:
        limit *= .5
    # Gross D gives a lower bound on V/(b*d) until actual beam steel centroids are known.
    d = depth if beam else .8 * depth
    stress = 1000 * force / (width * d)
    reasons = [] if beam else rc_wall_detailing_screen(
        thickness_mm=width, wall_length_mm=wall_length or depth, coupled=True)["violations"]
    return dict(is_shear_MPa=stress, is_limit_MPa=limit, is_shear_use=stress / limit,
                is_basis="COUPLING_GROSS_DEPTH_LOWER_BOUND" if beam else
                ("PIER_TENSION" if half else "NO_TENSION_IN_CHECKED_CASES"),
                is_min_width_at_fixed_V_mm=1000 * force / (d * limit),
                is_min_effective_depth_mm=1000 * force / (width * limit),
                core_review="VERIFY_EFFECTIVE_DEPTH_ANCHORAGE_AND_SUPPORT" if beam else "VERIFY_COMPLETE_AXIAL_ENVELOPE",
                core_flags=";".join(reasons), reference_flags=IS_SHEAR if stress > limit else "")


def end_zone_hoops(zone, thickness, bar, fck):
    """Smallest hoop that confines a wall end, sizes in mm. None when no listed hoop is enough.

    [REF NBC105-2025 Annex A §4.3(c), printed pp. 67–70, with a hoop link of at most 300 mm on 12 or 16 mm hoops]
    """
    pitch = float(25 * math.floor(min(min(zone, thickness) / 4, 8 * bar, 100.) / 25))
    term = max(.18 * (zone * thickness / ((zone - 80) * (thickness - 80)) - 1), .05) * pitch * fck / FY
    return next((dict(hoop_mm=d, link_mm=h, spacing_mm=pitch, ash_needed_mm2=term * h, ash_provided_mm2=rc.bar_area(d))
                 for d in (12., 16.) for h in (300., 250., 200., 150.) if rc.bar_area(d) >= term * h), None)


def _chosen_wall_bars(setup, storey, length, thickness, zone):
    """(the chosen bars of this storey, the one entry they give in the menu of the pier).

    [REF NBC105-2025 Annex A §§5.1(4), 5.3(4), printed pp. 76 and 78; docs/source/components/nbc105/reinforcement_design.py.md]
    """
    bars = next(b for b in setup if b["storeys"] is None or storey < b["storeys"])
    count, diameter = bars["end_bars"]
    count *= max(1, round(zone / END_BAR_LENGTH))
    web, edge = rc.web_ratio(bars["web"], thickness), count * rc.bar_area(diameter) / (thickness * zone)
    steel = thickness * (web * (length - 2 * zone) + 2 * edge * zone)
    return bars, ((steel, bars["web"], web, (count, diameter, edge), edge),)


def design_walls(actions, shear_factor=WALL_SHEAR_FACTOR, *, practical=False, history=None, setup=None):
    """Web bars, end zones and horizontal bars of every pier storey. [REF NBC105-2025 Annex A §§5.1-5.8, printed pp. 76–80]

    The shear check uses the analysis shear. The horizontal bars carry the shear limit of the section, or ``shear_factor`` times the analysis shear.
    ``history`` gives the use of a pier with chosen bars under the elastic time histories, where X and Y act at the same instant (§8, printed
    pp. 42–43). A pier gets more vertical bars until that use is at most 1. Its size stays.
    ``setup`` gives every pier the same chosen bars, as in ``SAME_WALL_BARS``, instead of the smallest ones that are enough. All checks stay,
    and ``reason`` names a pier for which the chosen bars are too few.
    """
    from components.nonlinear_time_history import wall_steel_plates

    piers = defaultdict(list)
    for at, row in enumerate(actions.walls):
        if row["kind"] == "PIER":
            piers[row["member"]].append(at)
    stacks = defaultdict(list)
    for name, rows in piers.items():
        plane, _, extent = name.split("_", 2)
        stacks[plane, extent].append((float(actions.walls[rows[0]]["z_low_m"]), name, rows))
    out, whole = [], connected_lengths(actions.walls)
    for (plane, extent), storeys in stacks.items():
        storeys.sort()
        store = []
        for storey, (low, name, rows) in enumerate(storeys):
            first = actions.walls[rows[0]]
            length, t = 1e3 * float(first["length_m"]), 1e3 * float(first["thickness_m"])
            length, fck = round(length, 3), float(first["material"].lstrip("M"))
            zone = round(rc_wall_boundary_length_mm(length), 3)
            plate = actions.plates[name][0] if name in actions.plates else 0.
            net, grow = wall_steel_plates.concrete_only(t, plate, 1.)          # strength counts the concrete beside the plate, bars keep their area
            parts = [actions.sets("wall", at, [0, 4]) for at in rows]
            values, where = (np.concatenate([p[k] for p in parts]) for k in (0, 1))
            n, m = -values[:, 0], np.abs(values[:, 1])
            stress = float((n * 1e3 / (length * net) + 6 * m * 1e6 / (net * length ** 2)).max())
            g, e = np.abs(actions.wall_g[:, rows]), np.abs(actions.wall_e[:, rows])
            at = np.unravel_index((g[..., 1] + e[..., 1]).argmax(), g.shape[:-1])
            chosen, menu = _chosen_wall_bars(setup, storey, length, t, zone) if setup else (None, rc.wall_choices(length, t, zone, practical=practical))
            store.append(dict(name=name, low=low, chosen=chosen, length=length, t=t, net=net, grow=grow, plate=plate, fck=fck, zone=zone, n=n, m=m, where=where, stress=stress,
                              shear_case=actions.names[at[0]], shear_face=("BOTTOM", "TOP")[at[2]],
                              v=float((g[..., 1] + e[..., 1]).max()), out=float((g[..., 5] + e[..., 5]).max()), pick=0,
                              menu=menu,
                              push=float((n * zone / length + m * 1e3 / (length - zone)).max())))
        started = False
        for c in store:
            # §5.3(1): start above 0.2 fck, stop only below 0.15 fck.
            started = c["stress"] > .2 * c["fck"] or started and c["stress"] >= .15 * c["fck"]
            c["edge"] = started
            c["joint"] = rc_wall_construction_joint(
                gross_area_mm2=c["net"] * c["length"], shear_stress_mpa=c["v"] * 1e3 / (.8 * c["net"] * c["length"]),
                axial_force_kn=float(c["n"].min()), fy_mpa=FY)["minimum_vertical_mm2"]

        def short(c, k):
            """Axial strength of an end zone as a short column. [REF Annex A §5.3(3); IS 456 §39.3]"""
            ratio, area = c["menu"][k][4] * c["grow"], c["net"] * c["zone"]
            return (.4 * c["fck"] * area * (1 - ratio) + .67 * FY * ratio * area) / 1e3

        def across(c, k):
            """Out-of-plane use at the smallest and largest axial force."""
            curve = rc.wall_weak_curve(c["length"], c["net"], c["menu"][k][0], c["fck"], FY)
            return float(rc.use(c["out"], rc.moment_capacity(curve, np.array([c["n"].min(), c["n"].max()]))).max())

        def allowed(c, k, web=0., edge=0.):
            steel, _, w, ends, e = c["menu"][k]
            return (steel >= c["joint"] and w >= web and e >= edge and across(c, k) <= 1
                    and (not c["edge"] or ends is not None and c["push"] <= short(c, k)))

        def used(c, k):
            _, _, web, _, edge = c["menu"][k]
            curve = rc.wall_curve(c["length"], c["net"], web * c["grow"], edge * c["grow"], c["zone"], c["fck"], FY)
            return rc.use(c["m"], rc.moment_capacity(curve, c["n"]))

        def followed(c, k):
            """Use of the pier under the elastic time histories with these bars."""
            steel, _, web, ends, edge = c["menu"][k]
            return None if history is None else float(history(dict(
                pier=c["name"], length_mm=c["length"], thickness_mm=c["t"], plate_mm=c["plate"], end_zone_mm=c["zone"], fck_MPa=c["fck"], web_ratio=web, end_ratio=edge,
                vertical_steel_mm2=steel, end_zone_required=bool(c["edge"]), end_zone_strength_kN=short(c, k),
                shear_stress_limit_MPa=math.inf)))              # the bars do not change the shear limit of the section

        def enough(c, k):
            return used(c, k).max() <= 1 and (history is None or followed(c, k) <= 1)

        for c in store:
            c["pick"] = next((k for k in range(len(c["menu"])) if allowed(c, k) and enough(c, k)), len(c["menu"]) - 1)
            c["needed"] = c["menu"][c["pick"]][0]         # before the bars of the storey above are carried down
        for below, above in zip(store[-2::-1], store[:0:-1]):
            need = above["menu"][above["pick"]]
            if not allowed(below, below["pick"], need[2], need[4]):
                below["pick"] = next((k for k in range(len(below["menu"])) if allowed(below, k, need[2], need[4])
                                      and enough(below, k)), below["pick"])
        for c in store:
            steel, web_bars, web, ends, edge = c["menu"][c["pick"]]
            ratio = used(c, c["pick"])
            worst = int(np.argmax(ratio))
            shear = rc_wall_shear_design(thickness_mm=c["net"], wall_length_mm=c["length"], fck_mpa=c["fck"], fy_mpa=FY,
                                         vertical_ratio=steel / (c["net"] * c["length"]), horizontal_spacing_mm=100.,
                                         factored_shear_kn=c["v"], rectangular=True)
            too_small = shear["required_horizontal_mm2"] is None
            # A section over its shear limit keeps the bars for that limit, and the reason stays on the row.
            most = .999 * shear["maximum_shear_strength_mpa"] * .8 * c["net"] * c["length"] / 1e3
            strong = most if shear_factor is None else min(shear_factor * c["v"], most)
            needed = rc_wall_shear_design(thickness_mm=c["net"], wall_length_mm=c["length"], fck_mpa=c["fck"], fy_mpa=FY,
                                          vertical_ratio=steel / (c["net"] * c["length"]), horizontal_spacing_mm=100., rectangular=True,
                                          factored_shear_kn=strong)["required_horizontal_mm2"]
            level = c["chosen"]["horizontal"] if setup else rc.horizontal_bars(needed / 100, c["t"], c["length"])
            few = level is not None and rc.web_ratio(level, c["t"]) * c["t"] * 100 < needed
            push, strength = c["push"], short(c, c["pick"])
            hoops = end_zone_hoops(c["zone"], c["t"], ends[1], c["fck"]) if ends else None
            if setup and hoops and hoops["hoop_mm"] < c["chosen"]["hoop_mm"]:
                hoops = dict(hoops, hoop_mm=c["chosen"]["hoop_mm"], ash_provided_mm2=rc.bar_area(c["chosen"]["hoop_mm"]))
            sideways, shaken = across(c, c["pick"]), followed(c, c["pick"])
            core = core_limits(fck=c["fck"], width=c["t"], depth=c["length"], force=c["v"], axial_min=float(c["n"].min()), wall_length=whole[c["name"]])
            reasons = [core["core_flags"], "SECTION_TOO_SMALL_FOR_BENDING" if ratio.max() > 1 else "", "OUT_OF_PLANE_BENDING" if sideways > 1 else "",
                       "SECTION_TOO_SMALL_FOR_SHEAR" if too_small or level is None else "",
                       "END_ZONE_COMPRESSION" if c["edge"] and push > strength else "",
                       "CONSTRUCTION_JOINT_STEEL" if c["joint"] > steel else "", "HORIZONTAL_BARS" if few else "",
                       "NO_END_ZONE_HOOP" if ends and hoops is None else "", "ELASTIC_TIME_HISTORY" if shaken is not None and shaken > 1 else ""]
            plate = {}
            if c["name"] in actions.plates:
                size, share = actions.plates[c["name"]]
                plate = dict(plate_mm=size, net_mm=c["net"], plate_share=share)
                plate.update(wall_steel_plates.elastic_use(dict(plate, length_mm=c["length"]), share["N"] * c["n"], share["N"] * c["m"], share["V"] * c["v"])[0])
                reasons += ["STEEL_PLATE_SHEAR" if plate["plate_shear_use"] > 1 else "", "STEEL_PLATE" if plate["plate_use"] > 1 else ""]
            out.append(dict(
                elastic_history_use=shaken, pier=c["name"], stack=f"{plane}_{extent}", z_m=c["low"], length_mm=c["length"], thickness_mm=c["t"], fck_MPa=c["fck"],
                case=actions.names[c["where"][worst]], N_kN=float(c["n"][worst]), M_kNm=float(c["m"][worst]), N_max_kN=float(c["n"].max()),
                N_min_kN=float(c["n"].min()), M_max_kNm=float(c["m"].max()), M_out_of_plane_kNm=c["out"], V_kN=c["v"],
                edge_stress_MPa=c["stress"], end_zone_required=bool(c["edge"]), end_zone_mm=c["zone"],
                web_bars=list(web_bars), web_ratio=web, end_bars=list(ends[:2]) if ends else None, end_ratio=edge, end_hoops=hoops,
                horizontal_bars=list(level) if level else None, horizontal_ratio=rc.web_ratio(level, c["t"]) if level else None,
                horizontal_steel_shear_kN=strong,
                shear_stress_MPa=shear["shear_stress_mpa"], shear_stress_limit_MPa=shear["maximum_shear_strength_mpa"],
                end_zone_push_kN=push, end_zone_strength_kN=strength, vertical_needed_mm2=c["needed"], vertical_steel_mm2=steel, horizontal_needed_mm2_per_m=1e1 * needed, joint_steel_needed_mm2=c["joint"], bending_use=float(ratio.max()), out_of_plane_use=sideways,
                shear_use=shear["shear_stress_mpa"] / shear["maximum_shear_strength_mpa"],
                **core, shear_case=c["shear_case"], shear_face=c["shear_face"],
                use=float(max(ratio.max(), sideways, shear["shear_stress_mpa"] / shear["maximum_shear_strength_mpa"], push / strength if c["edge"] else 0.)),
                **plate,
                length_over_thickness=c["length"] / c["t"], wall_length_mm=whole[c["name"]], wall_length_over_thickness=whole[c["name"]] / c["t"], more_end_steel_than_4_percent=edge > .04,
                reason=";".join(v for v in reasons if v)))
    return out


def diagonal_forces(total, span):
    """Shear, or 2M / span if larger, and axial force that the diagonals carry together, for every combination and beam end.

    A straight diagonal pair carries M = V x span / 2 at the wall face. ``total`` ends with N, V, V_out, T, M, M_out.
    [REF NBC105-2025 Annex A §5.5(2), printed p. 79] [REF docs/source/components/nbc105/reinforcement_design.py.md]
    """
    return np.maximum(total[..., 1], 2 * total[..., 4] / span), total[..., 0]


def design_coupling_beams(actions, piers=()):
    """Diagonal bars from V with the moment that goes with it, and the axial force. A coupling beam is only the part above a door.

    The diagonals carry the shear and the axial force of one combination at one beam end, never the largest of each together.
    ``piers`` are the designed wall piers. The diagonals have to pass between their bars and beside their steel plate.
    [REF NBC105-2025 Annex A §5.5, printed pp.78-80]
    """
    out = []
    for at, row in enumerate(actions.walls):
        if row["kind"] != "COUPLING_BEAM":
            continue
        span, depth, t = float(row["length_m"]), float(row["z_high_m"]) - float(row["z_low_m"]), float(row["thickness_m"])
        fck = float(row["material"].lstrip("M"))
        g, e = np.abs(actions.wall_g[:, at]), np.abs(actions.wall_e[:, at])
        total = g + e
        pairs = diagonal_forces(total, span)
        shear = float(pairs[0].max())
        quake = float(e[..., 1].max() / (t * depth) / 1e3)
        needed = coupling_beam_diagonal_required(shear_stress_mpa=quake, fck_mpa=fck, clear_span_mm=1e3 * span, depth_mm=1e3 * depth)
        axial, seats = float(total[..., 0].max()), joined_walls(actions.walls, row, seats=True)
        face_mm = wall_bar_face(piers, row)
        plate_mm = max((p.get("plate_mm") or 0. for p in _piers_beside(piers, row)), default=0.)
        # The straight end of a bar, 1.5 times the development length, has to stay inside the pier with its cover and hoop.
        reach = [d for d in (16., 20., 25., 32.) if diagonal_anchorage_mm(fck, d) + COVER["WALL"] + 16 + d / 2 <= min(seats, default=math.inf)]
        group = rc.coupling_beam_bars(*pairs, thickness=1e3 * t, depth=1e3 * depth, span=1e3 * span, fck=fck, fy=FY, wall_face=face_mm,
                                      plate=plate_mm, bars=reach)
        count, db = (group["count"], group["db"]) if group else (None, None)
        angle = group["angle_deg"] if group else DIAGONAL_DEG
        steel = rc.diagonal_steel_mm2(*pairs, fy=FY, angle_deg=angle)
        area, worst = float(steel.max()), np.unravel_index(steel.argmax(), steel.shape)
        provided = count * rc.bar_area(db) if count else 0.
        stress = shear / (t * depth) / 1e3
        limit = .62 * math.sqrt(fck)
        forces = total[..., 1]
        case, face = np.unravel_index(forces.argmax(), forces.shape)
        joined = joined_walls(actions.walls, row)
        line, _, opening = row["member"].split("_", 2)
        misfit = beam_width_flag(1e3 * t, joined)
        core = core_limits(fck=fck, width=t * 1000, depth=depth * 1000, force=float(forces.max()))
        # Annex A §5.5 asks for diagonal steel and sets no maximum stress. The wall limit of Annex A §5.2(3) is a comparison only.
        core["reference_flags"] = ";".join(v for v in (core["reference_flags"], WALL_SCREEN if stress > limit else "") if v)
        out.append(dict(
            **core, shear_case=actions.names[case], shear_face=("LEFT", "RIGHT")[face],
            beam=row["member"], z_m=float(row["z_low_m"]), span_m=span, depth_m=depth, thickness_m=t, fck_MPa=fck,
            V_kN=float(total[..., 1].max()), M_kNm=float(total[..., 4].max()), N_kN=axial, design_shear_kN=shear,
            diagonal_case=actions.names[worst[0]], diagonal_V_kN=float(pairs[0][worst]), diagonal_N_kN=float(pairs[1][worst]),
            earthquake_stress_MPa=quake, diagonals_required=bool(needed), diagonal_bars=[count, db] if count else None,
            diagonal_needed_mm2=area, diagonal_provided_mm2=provided, design_strength_kN=1.74 * provided * FY * math.sin(math.radians(angle)) / 1e3,
            diagonal_angle_deg=angle, diagonal_columns=group["across"] if group else None, diagonal_cage_mm=group["cage_mm"] if group else None,
            diagonal_hoops_mm=group["hoops_mm"] if group else None, wall_bar_face_mm=face_mm, wall_plate_mm=plate_mm,
            hoop_spacing_limit_mm=100., anchorage_mm=diagonal_anchorage_mm(fck, db) if db else None, shear_stress_MPa=stress, wall_shear_stress_limit_MPa=limit,
            wall_line=line, opening_m=[float(v) for v in opening.removeprefix("gap").split("-")], joined_wall_mm=list(joined),
            seat_lengths_mm=list(seats),
            width_matches_wall=len(joined) == 2 and all(abs(v - 1e3 * t) < .5 for v in joined),
            use=area / provided if provided else math.inf,
            reason=";".join(v for v in (core["core_flags"], misfit, "" if count else "NO_DIAGONAL_BAR_CHOICE") if v)))
    return out


# --- run ---------------------------------------------------------------------------------------------------------

def design_slabs(case):
    """Floor panels of a saved layout, or none when its floor loads were not saved. [REF docs/source/components/nbc105/slab_design.py.md]"""
    path = Path(case.root) / LOADS
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        loads = list(csv.DictReader(stream))
    width = min(f["physical_width_m"] for f in case.payload["frames"] if f["category"] == "BEAM")
    return slab_design.design(case.payload, loads, beam_width=width, fy=FY)


def _flat(rows):
    out = []
    for row in rows:
        flat = {}
        for key, value in row.items():
            if isinstance(value, dict):
                flat.update((f"{key}_{k}", v) for k, v in value.items())
            else:
                flat[key] = " ".join(map(str, value)) if isinstance(value, (list, tuple)) else value
        out.append(flat)
    names = list(dict.fromkeys(k for row in out for k in row))
    return [{k: row.get(k, "") for k in names} for row in out]


def table_rows(rows):
    """Flat rows for a CSV. A member without a possible bar choice has no use ratio, so its cell names the reason.

    [REF docs/source/components/nbc105/reinforcement_design.py.md]
    """
    rows = _flat(rows)
    for row in rows:
        missing = [code for code in str(row.get("reason", "")).split(";") if code in ("NO_HOOP_CHOICE", "NO_DIAGONAL_BAR_CHOICE")]
        for key in ("hoops_use", "use"):
            if missing and row.get(key) == math.inf:
                row[key] = "UNAVAILABLE_" + missing[0]
    return rows


def summarize(design):
    """Counts and governing members of each group. [REF docs/source/components/nbc105/reinforcement_design.py.md]"""
    out = {}
    groups = [("beams", "beam"), ("columns", "column"), ("walls", "pier"), ("coupling_beams", "beam"), ("braces", "brace")]
    groups += [(group, label) for group, label in (("slabs", "slab"), ("dampers", "axis")) if design.get(group)]
    for group, label in groups:
        rows = design[group]
        if not rows:
            out[group] = dict(designed=0, not_satisfied=0)
            continue
        worst = max(rows, key=lambda r: r["use"])
        reasons = defaultdict(int)
        for row in rows:
            for reason in filter(None, row["reason"].split(";")):
                reasons[reason] += 1
        out[group] = dict(designed=len(rows), not_satisfied=sum(bool(r["reason"]) for r in rows), reasons=dict(reasons),
                          highest_use=worst["use"] if math.isfinite(worst["use"]) else None, highest_use_member=str(worst[label]), highest_use_z_m=worst["z_m"])
    joints = design["joints"]
    out["joints"] = dict(designed=len(joints), strong_column_fail=sum(j["strong_column"] == "FAIL" for j in joints),
                         joint_shear_fail=sum(j["joint_shear"] == "FAIL" for j in joints),
                         not_satisfied=sum("FAIL" in (j["strong_column"], j["joint_shear"]) for j in joints))
    return out


def member_places(payload, actions):
    """{number of a frame in the model: its row in the saved forces}. [REF docs/source/components/nbc105/reinforcement_design.py.md]"""
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE

    place = {}
    for at, row in enumerate(actions.frames):
        index = int(row["tag"]) - FRAME_SOLVER_TAG_BASE
        if str(payload["frames"][index]["object"]) != row["object"]:
            raise ValueError("The saved member forces do not match the model's member list.")
        place[index] = at
    return place


def design(payload, model_sha256, folders, *, wall_shear_factor=WALL_SHEAR_FACTOR, frame_alone=None, history=None):
    """Design every member of one layout and return one dictionary.

    ``frame_alone`` is the case folder. With it the beams and columns also carry 25% of the base shear without the walls and braces.
    ``history`` is the use of a wall pier under the elastic time histories, see ``design_walls``.
    [REF NBC105-2025 §1.3 dual system, printed p. 3; docs/source/components/nbc105/reinforcement_design.py.md]
    """
    actions, place, quarter = gather(payload, model_sha256, folders, frame_alone=frame_alone)
    beams = design_beams(payload, actions, place)
    columns, joints = design_columns(payload, actions, place, beams)
    walls = design_walls(actions, wall_shear_factor, history=history)
    members = dict(beams=beams, columns=columns, joints=joints, walls=walls, coupling_beams=design_coupling_beams(actions, walls))
    result = layout_design(payload, model_sha256, folders, actions, place, quarter, members, wall_shear_factor=wall_shear_factor, history=history is not None)
    return result, actions, place


def gather(payload, model_sha256, folders, *, frame_alone=None):
    """Forces of one layout with the frame-alone cases and the brace factors: (actions, places, what the file says of the frame alone).

    [REF docs/source/components/nbc105/reinforcement_design.py.md]
    """
    from components.nonlinear_time_history import wall_steel_plates

    actions, quarter = Actions(folders), None
    place = member_places(payload, actions)
    if frame_alone:
        from components.nbc105 import frame_quarter

        quarter = frame_quarter.design_cases(frame_alone, payload, model_sha256, folders, actions, place)
    actions.adjacent, actions.pulls = brace_factors(payload, actions, place), brace_pulls(payload, place)
    actions.plates = wall_steel_plates.of_piers(payload, model_sha256)
    return actions, place, quarter


def layout_design(payload, model_sha256, folders, actions, place, quarter, members, *, wall_shear_factor, history):
    """Contents of the design file of one layout: the given concrete members and the braces of this layout.

    [REF docs/source/components/nbc105/reinforcement_design.py.md]
    """
    result = dict(scope=SCOPE, model_sha256=model_sha256, steel_fy_MPa=FY, cover_mm=COVER, combinations=sorted(folders),
                  basis="NBC 105:2025 Annex A with IS 456:2000 section strength. IS 16700:2023 §8.5.8 is a side reference and decides nothing", approved=False,
                  beside_brace=dict(factors=sorted({round(v, 3) for v in actions.adjacent.values()}), uncapped=BRACE_NEIGHBOUR, segments=len(actions.adjacent),
                                    basis="Annex B §6.2, printed p. 94, for steel structures. The factor stops where the braces yield (§6.1, printed p. 93)"),
                  frame_alone=quarter,
                  **members, wall_shear_factor=wall_shear_factor, piers_follow_elastic_history=history,
                  braces=design_braces(payload, actions, place))
    if _workpoint_legs(payload, place):
        result["beside_brace"]["basis"] = ("NBC 105 Annex B §6.2 steel-frame comparison at full 2.75. "
            "Inverted V apex check uses expected tension without residual compression credit.")
    result["summary"] = summarize(result)
    return result


def _clean(value):
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if isinstance(value, np.generic):
        value = value.item()
    return None if isinstance(value, float) and not math.isfinite(value) else value


def run(export, output=None, *, include_esm=True, source=None, figures=True, wall_shear_factor=WALL_SHEAR_FACTOR):
    """Design one saved export and publish the result inside it.

    [REF docs/source/components/nbc105/reinforcement_design.py.md]
    """
    from components.ui.opensees_studio_case import load_case

    started = time.perf_counter()
    case = load_case(export)
    folders = design_folders(case.root, case.model_sha256, include_esm=include_esm, source=source)
    frames = include_esm and any(name.startswith("ESM_ULS_") for name in folders)
    from components.linear_time_history.member_check import pier_history

    history = pier_history(case)
    result, actions, place = design(case.payload, case.model_sha256, folders, wall_shear_factor=wall_shear_factor,
                                    frame_alone=case.root if frames else None, history=history)
    print("[NOTE] The wall piers also follow the elastic time histories, X and Y together." if history else
          "[NOTE] No elastic time history of the members is saved yet, so the wall piers follow the load combinations only.", flush=True)
    if frames:
        share = result["frame_alone"]["base_shear_kN"]
        print(f"[FRAME] Beams and columns also carry 25% of the base shear alone, with P-Delta: X {share['X']:,.0f} kN, Y {share['Y']:,.0f} kN", flush=True)
    else:
        print("[NOTE] The frame alone under 25% of the base shear is not in this design. It needs the ESM combinations.", flush=True)
    out = save(case, result, actions, place, folders, output=output, figures=figures)
    print(f"[DONE] Reinforcement design in {time.perf_counter() - started:.0f} s", flush=True)
    print("[NOTE] These bars suit this layout alone. For the same bars in M0 to M6 run components.nbc105.common_design on the folder that holds them.", flush=True)
    print("[OUTPUT]", out, flush=True)
    return out, result


def save(case, result, actions, place, folders, *, output=None, figures=True, stamp=None):
    """Add slabs and dampers, then write the design, its tables and figures inside the layout. Returns the new folder.

    [REF docs/source/components/nbc105/reinforcement_design.py.md]
    """
    from components.sections import damper_sizing

    result["slabs"], result["dampers"] = design_slabs(case), damper_sizing.case_rows(case)
    result["summary"] = summarize(result)
    result["earthquake_method"] = "MRSM and ESM" if any(name.startswith("ESM") for name in folders) else "MRSM scaled to the ESM base shear"
    result["limit_states"] = [state for state in ("ULS", "SLS") if any(f"{state}_" in name for name in folders)]
    out = Path(output) if output else Path(case.root) / "09_SOFTWARE_DIAGNOSTICS" / STATE / (stamp or time.strftime("%Y%m%d_%H%M%S"))
    out.mkdir(parents=True, exist_ok=False)
    files = [out / DESIGN]
    for group, name in (("beams", "Beam_Design.csv"), ("columns", "Column_Design.csv"), ("joints", "Joint_Checks.csv"),
                        ("walls", "Wall_Pier_Design.csv"), ("coupling_beams", "Coupling_Beam_Design.csv"), ("braces", "Brace_Checks.csv"),
                        ("slabs", slab_design.FILE), ("dampers", damper_sizing.FILE)):
        if result[group]:
            rows = table_rows(result[group])
            write_table(out / name, rows, columns=tuple(rows[0]))
            files.append(out / name)
    from components.nbc105 import member_design_table

    rows = member_design_table.member_rows(result, actions, place)
    write_table(out / member_design_table.FILE, [{k: "" if v is None else v for k, v in row.items()} for row in rows], columns=member_design_table.COLUMNS)
    files.append(out / member_design_table.FILE)
    if figures:
        from components.nbc105.reinforcement_figures import draw

        files += draw(case.payload, result, actions, place, out)
    atomic_json(out / DESIGN, _clean(result))
    for group, row in result["summary"].items():
        text = f"{row['designed']} designed · {row['not_satisfied']} not satisfied"
        if row.get("highest_use"):
            level = "" if row["highest_use_z_m"] is None else f", z {row['highest_use_z_m']:.1f} m"
            text += f" · highest use {row['highest_use']:.2f} ({row['highest_use_member']}{level})"
        if group == "joints":
            text += f" · strong column fails {row['strong_column_fail']} · joint shear fails {row['joint_shear_fail']}"
        print(f"[RESULT] {group.replace('_', ' ')}: {text}", flush=True)
    return out


def latest_design(root, model_sha256):
    """Newest saved design of this exact model, or None. [REF docs/source/components/nbc105/reinforcement_design.py.md]"""
    for path in sorted((Path(root) / "09_SOFTWARE_DIAGNOSTICS" / STATE).glob(f"*/{DESIGN}"), reverse=True):
        if json.loads(path.read_bytes())["model_sha256"] == model_sha256:
            return path
    return None


def main(argv=None):
    """[REF docs/source/components/nbc105/reinforcement_design.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("export", type=Path)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--combinations", type=Path, help="Working folder of the ULS combination stage")
    parser.add_argument("--spectrum-only", action="store_true", help="Leave the ESM combinations out of the design")
    parser.add_argument("--no-figures", action="store_true")
    parser.add_argument("--wall-shear-factor", type=float, default=WALL_SHEAR_FACTOR,
                        help="Horizontal wall bars for this many times the analysis shear, 1 for the NBC minimum. Left out, they carry the shear limit of the wall")
    args = parser.parse_args(argv)
    run(args.export, args.output, include_esm=not args.spectrum_only, source=args.combinations, figures=not args.no_figures,
        wall_shear_factor=args.wall_shear_factor)


if __name__ == "__main__":
    main()
