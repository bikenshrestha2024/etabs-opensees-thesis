"""Shear in the beam-column joints of a nonlinear run, from the saved forces of every beam and column.

The linear design gives each joint the largest pull its beam bars can have. A nonlinear run knows the real moments. Below the middle of the joint act the
lower halves of the beam forces and the column below, so their sum is the shear in the joint at that moment. The strength is that of the code:
the concrete of the joint and its hoops. No factor for a stronger material is used.
[REF NBC105-2025 Annex A §4.4.1.1, printed p. 70 (joint strength), §4.4.1.2, p. 71 (joint shear), §4.4.1.3, p. 72 (hoops in the joint)]
[REF docs/source/components/nonlinear_time_history/joint_shear.py.md]
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np

FY = 550.                          # MPa, hoops
CHECK = "joint_shear"


def lever_arm(depth, bars):
    """Distance in m between the pull and the push in a beam: 0.9 of the smaller effective depth. Side bars do not count.

    ``depth`` is in mm and ``bars`` holds (y, z, area) of every bar from the middle of the section. [REF docs/source/components/nonlinear_time_history/joint_shear.py.md]
    """
    faces = [[(abs(z), area) for _, z, area in bars if s * z > .3 * depth] for s in (1, -1)]
    return .9 * min(depth / 2 + sum(z * a for z, a in f) / sum(a for _, a in f) for f in faces) / 1e3


def rows(members, frames, strengths, arms, tag_base):
    """One row for each joint and direction with its largest shear in the run.

    ``members`` are the saved histories, ``frames`` the frame elements of the model by index, ``strengths`` the joint rows of the linear check
    (node, direction, strength of the concrete, hoop area) and ``arms`` the lever arm of every beam element by index.
    [REF docs/source/components/nonlinear_time_history/joint_shear.py.md]
    """
    shear, columns = defaultdict(lambda: np.zeros((len(members.time), 2))), set()
    for category in ("BEAM", "COLUMN"):
        _, channels, values = members.group(category)
        at = channels.index
        tags = next(g["tags"] for g in members.index["groups"] if g["category"] == category)
        values = np.asarray(values[:, :, :at("MZ_J") + 1], float)
        for j, tag in enumerate(tags):
            index = tag - tag_base
            frame, own = frames[index], values[:, j]
            if frame["category"] != category:
                raise ValueError(f"Element {tag} is no {category.lower()} in this model.")
            x, y, z = np.array(frame["basis"], float)
            if category == "COLUMN":                                      # its upper end stands in the joint, with the opposite shear of its foot
                columns.add(frame["nodes"][1])
                shear[frame["nodes"][1]] -= own[:, [at("VY")]] * y[:2] + own[:, [at("VZ")]] * z[:2]
                continue
            for end, side in (("I", -1), ("J", 1)):
                moment = own[:, [at("T")]] * side * x + own[:, [at("MY_" + end)]] * y + own[:, [at("MZ_" + end)]] * z
                pull = np.stack([-moment[:, 1], moment[:, 0]], axis=1) / arms[index] * abs(x[:2])      # force of the lower half along the beam
                shear[frame["nodes"][end == "J"]] += pull + side * own[:, [at("N")]] * x[:2] / 2
    known = {(r["node"], r["direction"]): r for r in strengths}
    lost = [n for n in columns for d in "XY" if (n, d) not in known]
    if lost:
        raise ValueError(f"{len(lost)} joints without a strength in the linear check.")
    out = []
    for (node, direction), r in known.items():
        history = abs(shear[node][:, "XY".index(direction)])
        top, concrete = int(history.argmax()), float(r["joint_strength_kN"])
        demand, limit = float(history[top]), concrete + float(r["joint_steel_provided_mm2"]) * FY / 1e3
        out.append(dict(check=CHECK, member=str(r["column"]), storey=int(r["storey"]), direction=direction, node=node, faces=r["beam_faces"], demand=demand, limit=limit, unit="kN",
                        use=demand / limit, concrete_kN=concrete, concrete_use=demand / concrete, time_s=float(members.time[top])))
    return out
