"""Force along the beams above the steel braces, together with their downward pull. No solver runs.

    python -B docs/validation/20261230_FINAL_SIZES/brace_axial.py <trial case M5> <result file of M5> <bar tables> <table to write>
    python -B docs/validation/20261230_FINAL_SIZES/brace_axial.py --runs <table to write> <saved model> <run folder> [<saved model> <run folder> ...]

The second form reads the same force from the brace histories of finished nonlinear runs.

The floors are rigid in the analysis, so the beams show no force along their length. Two braces that meet a beam from below push and pull it along its axis, and this part
does not fall when the beam yields. Two cases, for either brace in tension:
  FULL      one brace at its expected tension strength, the other at its full expected compression strength
  BUCKLED   the other brace keeps 0.3 of it
The horizontal force of the pair is shared equally by the two halves of the beam. Where the slab and the columns are softer than the wall, the half beside the wall takes more.
M5 has steel braces at every place where any layout has them, so its 56 beams cover all layouts.
[REF ANSI/AISC 341-22 F2.3(a) and (b), printed p. 9.1-69; Roeder et al. 2019, AISC research report Phase III, printed pp. 10-12; README.md beside this file]
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent


def brace_forces(tension, compression, *, up, out):
    """(downward pull, force along each half of the beam) in kN. ``up`` and ``out`` are the vertical and horizontal parts of a leg of length 1."""
    return (tension - compression) * up, (tension + compression) * out / 2


def mechanism_use(pull, along, gravity, left, right, strength):
    """Moment of the pull and of the floor load over the strength with hinges at both column faces and at the apex.

    One half of the beam is pulled and the other is pushed by ``along``. The apex hinge forms in the weaker half. Either half can be the pulled one.
    """
    span, worst = left + right, 0.
    for sign in (1., -1.):
        a, b = sign * along, -sign * along                                             # compression is positive
        carried = (strength["start"](a) * right + strength["end"](b) * left) / span + min(strength["apex"](a), strength["apex"](b))
        need = pull * left * right / span + gravity
        worst = max(worst, need / carried if carried > 0 else math.inf)                # a missing strength compares false and is no strength
    return worst


def part_in_beam(pull, along, gravity, left, right, strength):
    """Largest part of the force along the beam that the beam can take alone. The floor slab beside it has to take the rest."""
    fits = lambda part: mechanism_use(pull, part * along, gravity, left, right, strength) <= 1
    if fits(1.):
        return 1.
    if not fits(0.):
        return 0.
    low, high = 0., 1.
    for _ in range(40):
        middle = (low + high) / 2
        low, high = (middle, high) if fits(middle) else (low, middle)
    return low


def rows(case, result, tables, fy=550.):
    import numpy as np
    from components.nbc105 import rc_section_design as rc, reinforcement_design as rd

    payload = json.loads(next(case.glob("OpenSees_Complete_Model_Data_V118.json")).read_bytes())
    place, table = range(len(payload["frames"])), lambda name: csv.DictReader((tables / name).open(encoding="utf-8-sig", newline=""))
    held = {r["id"]: r for r in table("Sections.csv")}
    cages = {(r["member"], i): held[r["matched_id"]] for r in table("Map.csv") if r["kind"] == "BEAM" for i in json.loads(r["indices"])}
    gravity = {r["apex_node"]: r["brace_pull_gravity_kNm"] for r in result["beams"] if r.get("brace_pull_kN")}
    legs = {}
    for frame in payload["frames"]:
        if frame["category"] == "BRACE":
            low, high = sorted((frame["nodes"][0], frame["nodes"][-1]), key=lambda n: payload["nodes"][str(n)][2])
            way = np.array(payload["nodes"][str(high)], float) - payload["nodes"][str(low)]
            length = float(np.linalg.norm(way))
            legs.setdefault(high, []).append((float(way[2]) / length, float(np.hypot(*way[:2])) / length, rd.CHS_OVERSTRENGTH * rd.BRACE_FY * 1e3 * frame["properties"]["A"], rd._expected_push(frame, length)))
    curves, out = {}, []

    def strength(cage, side):
        key = cage["id"], side
        if key not in curves:
            b, d = float(cage["width_mm"]), float(cage["depth_mm"])
            curves[key] = rc.interaction(b, d, [(d / 2 + side * z, area) for _, z, area in json.loads(cage["fibres_y_z_mm_area_mm2"])], 45., fy)
        return lambda n: float(rc.moment_capacity(curves[key], n))

    for span in rd.beam_zones(payload, set(gravity)):
        if span.get("apex_node") not in gravity:
            continue
        (up, along, tension, push), (up2, along2, _, _) = legs[span["apex_node"]]
        if not (math.isclose(up, up2, rel_tol=1e-6) and math.isclose(along, along2, rel_tol=1e-6)):
            raise ValueError(f"{span['beam']}: the two braces are not alike.")
        name, faces = span["beam"], [h or 0. for h in span["half_width_m"]]
        left, right = span["apex_m"] - span["start_m"] - faces[0], span["end_m"] - span["apex_m"] - faces[1]
        middle = next(i for i, zone in zip(span["segments"], span["zones"]) if zone == "MIDDLE")
        at = dict(start=strength(cages[name, span["segments"][0]], 1), end=strength(cages[name, span["segments"][-1]], 1), apex=strength(cages[name, middle], -1))
        row = dict(beam=name, level_m=payload["nodes"][str(span["apex_node"])][2], clear_span_m=left + right, tension_kN=tension, compression_kN=push)
        for label, other in (("full", push), ("buckled", .3 * push)):
            down, along_kN = brace_forces(tension, other, up=up, out=along)
            part = part_in_beam(down, along_kN, gravity[span["apex_node"]], left, right, at)
            row.update({f"{label}_pull_kN": down, f"{label}_along_kN": along_kN, f"{label}_use_without_along": mechanism_use(down, 0., gravity[span["apex_node"]], left, right, at),
                        f"{label}_use_beam_alone": mechanism_use(down, along_kN, gravity[span["apex_node"]], left, right, at), f"{label}_part_in_beam": part,
                        f"{label}_slab_steel_mm2": (1 - part) * along_kN * 1e3 / (.87 * fy)})
        out.append(row)
    return sorted(out, key=lambda r: (r["level_m"], r["beam"]))


def largest_along(force, places, found):
    """(force along each half of the beam, height, force of one brace, force of the other) at the worst instant. ``force`` holds one column for each brace, tension positive."""
    best = (0., None, None, None)
    for height, legs in found.values():
        (a, rise), (b, _) = legs.items()
        if a in places and b in places:
            along = abs(force[:, places[a]] - force[:, places[b]]) * math.sqrt(1 - rise ** 2) / 2
            k = int(along.argmax())
            if along[k] > best[0]:
                best = float(along[k]), height, float(force[k, places[a]]), float(force[k, places[b]])
    return best


def recorded(model, run):
    import numpy as np
    import recorded_pulls

    index_file = next(run.glob("NONLINEAR_RC/*/Member_History_Index.json"))
    index = json.loads(index_file.read_text("utf8"))
    group = next(g for g in index["groups"] if g["category"] == "BRACE")
    step, first = len(group["channels"]), 1 + group["first"]
    data = np.memmap(index_file.parent / index["data"], dtype="<f4", mode="r").reshape(-1, index["columns"])
    force = np.array(data[:, first + group["channels"].index("N"):first + step * len(group["members"]):step])
    along, height, one, other = largest_along(force, {str(m): k for k, m in enumerate(group["members"])}, recorded_pulls.pairs(json.loads(model.read_bytes())))
    return dict(run=run.name, along_kN=along, level_m=height, force_one_kN=one, force_other_kN=other, largest_tension_kN=float(force.max()), largest_compression_kN=float(-force.min()))


def write(target, found):
    with target.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(found[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(found)


if __name__ == "__main__":
    sys.path[:0] = [str(HERE.parents[2]), str(HERE.parent / "20261230_OUTRIGGER_BEAMS")]
    if sys.argv[1] == "--runs":
        places = [Path(a).resolve() for a in sys.argv[2:]]
        write(places[0], [recorded(m, r) for m, r in zip(places[1::2], places[2::2])])
        sys.exit()
    case, result, tables, target = (Path(a).resolve() for a in sys.argv[1:5])
    found = rows(case, json.loads(result.read_text("utf8")), tables)
    write(target, found)
    print(len(found), "beams;", {k: f"{min(r[k] for r in found):.3f} to {max(r[k] for r in found):.3f}" for k in found[0] if k not in ("beam",)})
