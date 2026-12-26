"""Compare like components at the same section cut, end and paired load.
[REF docs/validation/P28_LINEAR.md] No combination of nonconcurrent maxima.
"""

from collections import defaultdict
from pathlib import Path

import numpy as np

from components.nbc105.linear_foundation_combinations import MEMBER_COMPONENTS
from components.nbc105.p28_linear import BASE, TRIALS, rd, require, rows, save
from components.nbc105.wall_section_actions import WALL_COMPONENTS


def locate(batch, layout, trial, baseline):
    """Folder of the ULS and SLS member forces of one layout and trial. [REF docs/validation/P28_LINEAR.md]"""
    source = batch / baseline if trial == BASE else batch / "interaction" / trial
    found = {}
    for state in ("ULS", "SLS"):
        for method in ("ESM", "MRSM"):
            p = source / f"{layout}_{state}" / method
            for case in p.iterdir():
                if case.is_dir():
                    require(case.name not in found, "duplicate case")
                    found[case.name] = case
    require(len(found) == 49, "missing signed case")
    return rd.Actions(found)


def movement(values):
    """Change at the reference maximum, keeping member and cut fixed. [REF docs/validation/P28_LINEAR.md]"""
    ref = values[BASE]
    require(ref > 0 and np.isfinite(list(values.values())).all(), "missing force")
    delta = {key: 100 * (values[key] / ref - 1) for key in TRIALS}
    return dict(
        baseline=ref,
        **values,
        **{k + "_change_pct": v for k, v in delta.items()},
        cross_term_pct=delta["Both50"] - delta["Brace50"] - delta["Plate50"],
    )


def compare(batch, name, baseline, trace=None, *, trials=TRIALS, change=movement):
    """Forces of one layout in each trial at the same cut, end and load pair as the baseline. [REF docs/validation/P28_LINEAR.md]"""
    base = locate(batch, name, BASE, baseline)
    demands = {}
    if trace is not None:
        leg = {"M1": "1239", "M6": "1242"}[name]
        elements = rows(batch.parent / (name + "_Elements.csv"))
        active = next(
            e for e in elements if e["family"] == "BRACE" and e["source"] == leg
        )
        joints = {active["node_1"], active["node_2"]}
        attached = {
            e["element"]: e
            for e in elements
            if e["family"] in ("COLUMN", "BEAM", "BRACE")
            and joints.intersection((e["node_1"], e["node_2"]))
        }
        index = next(
            i for i, r in enumerate(base.frames) if r["tag"] == active["element"]
        )
        points = []
        for j, row in enumerate(base.frames):
            item = attached.get(row["tag"])
            if item:
                for end in (0, 1):
                    if item["node_" + str(end + 1)] in joints:
                        points.append(
                            (0, j, end, row["category"], row["object"], row["tag"])
                        )
        # The story 13 core and the flagged lower pier are observed under the same pattern.
        for j, row in enumerate(base.walls):
            if (
                float(row["z_low_m"]) >= 45.5999
                and float(row["z_high_m"]) <= 49.4001
                or row["member"] == "X6_Z3.8-6.1_X10-14"
            ):
                for end in (0, 1):
                    points.append(
                        (1, j, end, row["kind"], row["member"], row["z_low_m"])
                    )
        traced = {}
    for trial in (BASE, *trials):
        a = base if trial == BASE else locate(batch, name, trial, baseline)
        require(
            a.frames == base.frames
            and a.walls == base.walls
            and set(a.names) == set(base.names),
            "different member inventory",
        )
        order = [list(a.names).index(n) for n in base.names]
        demands[trial] = (
            np.abs(a.frame_g[order]) + np.abs(a.frame_e[order]),
            np.abs(a.wall_g[order]) + np.abs(a.wall_e[order]),
        )
        if trace is not None:
            for method in ("ESM", "MRSM"):
                for state in ("ULS", "SLS"):
                    ids = [
                        p
                        for p, c in enumerate(base.names)
                        if c.startswith(f"{method}_{state}_")
                    ]
                    p = max(ids, key=lambda n: demands[BASE][0][n, index, 0, 0])
                    sign = (
                        1
                        if base.frame_g[p, index, 0, 0] * base.frame_e[p, index, 0, 0]
                        >= 0
                        else -1
                    )
                    for k, j, end, family, obj, tag in points:
                        g, e = (a.wall_g, a.wall_e) if k else (a.frame_g, a.frame_e)
                        vector = (
                            g[order[p], j, end] + sign * e[order[p], j, end]
                            if method == "ESM"
                            else demands[trial][k][p, j, end]
                        )
                        labels = WALL_COMPONENTS if k else MEMBER_COMPONENTS
                        for col, component in enumerate(labels):
                            if family == "BRACE" and col:
                                continue
                            record = traced.setdefault(
                                (p, k, j, end, col),
                                {
                                    "layout": name,
                                    "reference": leg,
                                    "state": state,
                                    "method": method,
                                    "pair": base.names[p],
                                    "branch": ("POS" if sign > 0 else "NEG")
                                    if method == "ESM"
                                    else "ABSOLUTE COMPONENT ENVELOPE",
                                    "family": family,
                                    "member": obj,
                                    "tag_or_z_low": tag,
                                    "end": end,
                                    "component": component,
                                },
                            )
                            record[trial] = float(vector[col])
    if trace is not None:
        trace.extend(traced.values())
    groups = defaultdict(list)
    for j, r in enumerate(base.frames):
        groups[0, r["category"]].append(j)
        if name == "M1" and r["category"] == "BRACE" and str(r["object"]) == "1239":
            groups[0, "BRACE 1239"].append(j)
    for j, r in enumerate(base.walls):
        groups[1, r["kind"]].append(j)
        if name == "M1" and r["member"] == "X6_Z3.8-6.1_X10-14":
            groups[1, "M1 LEVEL 2 PIER"].append(j)
    for (kind, family), indices in groups.items():
        meta = base.walls if kind else base.frames
        channels = WALL_COMPONENTS if kind else MEMBER_COMPONENTS
        for state in ("ULS", "SLS"):
            for method in ("ESM", "MRSM"):
                pairs = [
                    i
                    for i, c in enumerate(base.names)
                    if c.startswith(f"{method}_{state}_")
                ]
                require(
                    len(pairs) == (8 if state == "ULS" else 4),
                    "paired spectrum or ESM cases",
                )
                for col, label in enumerate(channels):
                    if family.startswith("BRACE") and col != 0:
                        continue
                    block = demands[BASE][kind][pairs][:, indices][..., col]
                    i, j, end = np.unravel_index(block.argmax(), block.shape)
                    if block[i, j, end] < 1.0e-6:
                        continue
                    p, q = pairs[i], indices[j]
                    values = {k: v[kind][p, q, end, col] for k, v in demands.items()}
                    row = meta[q]
                    yield dict(
                        layout=name,
                        family=family,
                        state=state,
                        method=method,
                        component=label,
                        member=row.get("member", row.get("object")),
                        segment=row.get("tag", row.get("z_low_m")),
                        end=int(end),
                        pair=base.names[p],
                        **change(values),
                    )


def build(batch, out, baseline):
    """Write the force comparison of M1 and M6 and return its rows. [REF docs/validation/P28_LINEAR.md]"""
    trace = []
    data = [r for m in ("M1", "M6") for r in compare(Path(batch), m, baseline, trace)]
    require(
        all(np.isfinite([r[k] for k in (BASE, *TRIALS)]).all() for r in trace),
        "missing trace",
    )
    save(Path(out) / "Transfer_floor.csv", trace)
    require(
        all(
            {r["layout"] for r in data if r["family"] == k} == {"M1", "M6"}
            for k in ("COLUMN", "BEAM", "BRACE", "COUPLING_BEAM", "PIER")
        ),
        "missing family",
    )
    save(Path(out) / "Interaction.csv", data)
    return data
