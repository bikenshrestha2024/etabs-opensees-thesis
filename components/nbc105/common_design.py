"""One set of reinforcement bars for all layouts of a study, so that M0 to M6 differ only in their outriggers.

[REF NBC105-2025 §3.6.1 and Annex A §§4-5, printed pp. 19–20, 60–80; docs/source/components/nbc105/common_design.py.md]

Every beam zone, column storey, wall pier and coupling beam gets the smallest bars that carry the load combinations of every
layout at once. The capacity rules (strong column, hoops of yielding beams, joints) then use the common bars as well. Steel braces
and dampers belong to one layout and are checked there. Sizes are not changed.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import time
from typing import NamedTuple

import numpy as np

from components.nbc105 import reinforcement_design as design

HOOPS = ("legs", "hoop_mm", "spacing_mm", "middle_spacing_mm")
# What has to be the same in every layout: sizes, longitudinal bars and hoops.
BARS = dict(beams=("width_mm", "depth_mm", "top", "bottom", "side", "hoops"),
            columns=("size_mm", "bars_per_side", "bar_mm", "bundle", "corner_bars", "hoops"),
            walls=("length_mm", "thickness_mm", "plate_mm", "web_bars", "end_bars", "horizontal_bars", "end_hoops"),
            coupling_beams=("depth_m", "thickness_m", "diagonal_bars", "diagonal_columns", "diagonal_hoops_mm"), slabs=("thickness_mm", "strips"))


class Part(NamedTuple):
    """Model, forces and member places of one layout, and the use of its piers under the elastic time histories. [REF docs/source/components/nbc105/common_design.py.md]"""
    payload: dict
    actions: object
    place: dict
    history: object = None


class CommonActions(design.Actions):
    """Forces of several layouts as one list of combinations. The name of each combination starts with its layout. [REF docs/source/components/nbc105/common_design.py.md]"""

    def __init__(self, parts, members):
        self.parts, self.rows, self.names, self.signed = list(parts.values()), [], [], []
        self.adjacent = {}
        for part in self.parts:
            at = [part.place[i] for i in members]
            self.rows.append(at)
            for k, own in enumerate(at):
                if own in part.actions.adjacent:
                    self.adjacent[k] = max(self.adjacent.get(k, 0.), part.actions.adjacent[own])
        # A beam that carries braces in one layout keeps its bars in the others.
        self.pulls = {}
        for part in self.parts:
            for node, pull in getattr(part.actions, "pulls", {}).items():
                self.pulls[node] = max(self.pulls.get(node, 0.), pull)
        for name, part in parts.items():
            self.names += [f"{name} {case}" for case in part.actions.names]
            self.signed += list(part.actions.signed)
        first = self.parts[0].actions
        self.frames, self.walls, self.plates = [first.frames[k] for k in self.rows[0]], first.walls, first.plates
        self.frame_g, self.frame_e = (np.concatenate([getattr(p.actions, key)[:, at] for p, at in zip(self.parts, self.rows)]) for key in ("frame_g", "frame_e"))
        self.wall_g, self.wall_e = (np.concatenate([getattr(p.actions, key) for p in self.parts]) for key in ("wall_g", "wall_e"))

    def gravity_shear(self, at):
        return [part.actions.shear_gravity[[rows[k] for k in at]] for part, rows in zip(self.parts, self.rows)]

    def bending_sets(self, index, components, *, at=None, factor=None):
        """The raised brace force of Annex B §6.2 acts only in the layout that has the brace. [REF NBC105-2025 Annex B §6.2, printed p. 94]"""
        found, first = [], 0
        for part, rows in zip(self.parts, self.rows):
            values, cases = part.actions.bending_sets(rows[index], components, at=at, factor=factor)
            found.append((values, cases + first))
            first += len(part.actions.names)
        return tuple(np.concatenate(v) for v in zip(*found))


def _pieces(payload):
    """Beams and columns of a model by number, with everything the bars depend on."""
    return {i: (f["category"], str(f["object"]), tuple(map(str, f["nodes"])), f["start"], f["end"], f["physical_width_m"], f["physical_depth_m"],
                f["properties"]["E"]) for i, f in enumerate(payload["frames"]) if f["category"] in ("BEAM", "COLUMN")}


def combine(parts):
    """(forces of all layouts, places) after a check that every beam, column and wall is the same piece in each layout.

    [REF docs/source/components/nbc105/common_design.py.md]
    """
    name, first = next(iter(parts.items()))
    pieces, cuts = _pieces(first.payload), [{k: v for k, v in w.items() if k != "cut"} for w in first.actions.walls]
    for other, part in parts.items():
        own = _pieces(part.payload)
        wrong = sorted({(own.get(i) or pieces[i])[1] for i in pieces.keys() | own.keys() if own.get(i) != pieces.get(i)})
        if wrong:
            raise ValueError(f"{other} and {name} differ in {', '.join(wrong[:5])}. The bars can be the same only where size and place are.")
        if [{k: v for k, v in w.items() if k != "cut"} for w in part.actions.walls] != cuts:
            raise ValueError(f"The walls of {other} and {name} differ.")
        if part.actions.plates != first.actions.plates:
            raise ValueError(f"The steel plates in the walls of {other} and {name} differ.")
        if {n: xyz for n, xyz in part.payload["nodes"].items()} != first.payload["nodes"]:
            raise ValueError(f"The points of {other} and {name} differ.")
    members = sorted(i for i in pieces if i in first.place)
    return CommonActions(parts, members), {i: k for k, i in enumerate(members)}


def design_members(parts, *, wall_shear_factor=design.WALL_SHEAR_FACTOR, wall_bars=design.SAME_WALL_BARS):
    """Beams, columns, joints, walls and coupling beams with bars that carry every layout in ``parts``.

    ``wall_bars`` is the one setup of all shear walls. None gives each wall the smallest bars that are enough for it.

    [REF NBC105-2025 Annex A §§4-5, printed pp. 60–80; docs/source/components/nbc105/common_design.py.md]
    """
    actions, place = combine(parts)
    payload, histories = next(iter(parts.values())).payload, [p.history for p in parts.values() if p.history]
    beams = design.design_beams(payload, actions, place)
    columns, joints = design.design_columns(payload, actions, place, beams)
    walls = design.design_walls(actions, wall_shear_factor, history=(lambda row: max(use(row) for use in histories)) if histories else None, setup=wall_bars)
    return dict(beams=beams, columns=columns, joints=joints, walls=walls, coupling_beams=design.design_coupling_beams(actions, walls))


def _bars(row, keys):
    found = []
    for key in keys:
        value = row.get(key)
        found.append([value.get(k) for k in HOOPS] if key == "hoops" and value else value)
    return json.dumps(found)


def different_bars(designs):
    """{group: number of members whose size or bars are not the same in all given designs}. Empty when all are the same.

    [REF docs/source/components/nbc105/common_design.py.md]
    """
    out = {}
    for group, keys in BARS.items():
        lists = [[_bars(row, keys) for row in one.get(group) or []] for one in designs.values()]
        longest = max(map(len, lists), default=0)
        count = sum(len({rows[k] if k < len(rows) else None for rows in lists}) > 1 for k in range(longest))
        if count:
            out[group] = count
    return out


def saved_designs(folder):
    """{layout: newest saved design} of M0 to M6 inside ``folder``. A layout without a design is left out.

    [REF docs/source/components/nbc105/common_design.py.md]
    """
    from components.ui.studio_damped_nltha import layout_cases

    found = {name: design.latest_design(root, digest) for name, root, digest in layout_cases(folder)}
    return {name: json.loads(path.read_bytes()) for name, path in found.items() if path}


def _gather(root):
    """Forces of one layout. Runs in its own process, because the frame alone is solved in OpenSees."""
    from components.linear_time_history.member_check import pier_history
    from components.ui.opensees_studio_case import load_case

    case = load_case(root)
    folders = design.design_folders(case.root, case.model_sha256)
    frames = any(name.startswith("ESM_ULS_") for name in folders)
    actions, place, quarter = design.gather(case.payload, case.model_sha256, folders, frame_alone=case.root if frames else None)
    return Part(case.payload, actions, place, pier_history(case)), folders, quarter


def _publish(root, part, folders, quarter, members, common, stamp, figures):
    from components.ui.opensees_studio_case import load_case

    case = load_case(root)
    result = design.layout_design(case.payload, case.model_sha256, folders, part.actions, part.place, quarter, members,
                                  wall_shear_factor=design.WALL_SHEAR_FACTOR, history=common["elastic_histories"])
    return design.save(case, result | dict(common_bars=common), part.actions, part.place, folders, figures=figures, stamp=stamp)


def not_satisfied(members, designs):
    """Number of members that fail in each group. The concrete members are common to all layouts, the braces belong to one each.

    [REF docs/source/components/nbc105/common_design.py.md]
    """
    groups = {group: members[group] for group in ("beams", "columns", "walls", "coupling_beams")}
    groups |= {f"{name} braces": design["braces"] for name, design in designs.items()}
    return {group: count for group, rows in groups.items() if (count := sum(bool(row["reason"]) for row in rows))}


def run(folder, *, figures=True, workers=4):
    """Design the common bars of M0 to M6 inside ``folder`` and save them in every layout. Returns {layout: folder of its design}.

    [REF docs/source/components/nbc105/common_design.py.md]
    """
    from components.ui.studio_damped_nltha import layout_cases

    begun, roots = time.perf_counter(), {name: root for name, root, _ in layout_cases(folder)}
    with ProcessPoolExecutor(workers) as pool:
        read = dict(zip(roots, pool.map(_gather, roots.values())))
        parts = {name: found[0] for name, found in read.items()}
        print(f"[COMMON] Forces of {', '.join(parts)} read in {time.perf_counter() - begun:.0f} s", flush=True)
        members = design_members(parts)
        without = [name for name, part in parts.items() if part.history is None]
        if without:
            print(f"[NOTE] No elastic time history of the members is saved for {', '.join(without)}, so the wall piers follow the load combinations there.", flush=True)
        common = dict(layouts=list(parts), elastic_histories=not without,
                      wall_bars=[dict(one) for one in design.SAME_WALL_BARS],
                      basis="All shear walls have the one bar setup in wall_bars. Every other member has the smallest bars that carry the load combinations of all these layouts. Forces and uses in this file are the largest of all layouts.")
        stamp = time.strftime("%Y%m%d_%H%M%S")
        jobs = {name: pool.submit(_publish, roots[name], parts[name], *read[name][1:], members, common, stamp, figures) for name in parts}
        made = {name: job.result() for name, job in jobs.items()}
    saved = saved_designs(folder)
    different, failed = different_bars(saved), not_satisfied(members, saved)
    print("[RESULT] The bars are the same in " + ", ".join(parts) if not different else f"[RESULT] The bars differ: {different}", flush=True)
    print(f"[RESULT] Members not satisfied: {failed or 'none'}\n[DONE] Common design in {time.perf_counter() - begun:.0f} s", flush=True)
    for name, out in made.items():
        print("[OUTPUT]", out, flush=True)
    return made


def main(argv=None):
    """[REF docs/source/components/nbc105/common_design.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, help="Folder that holds M0 to M6")
    parser.add_argument("--no-figures", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--report", action="store_true", help="Then check every layout and write the Excel and Word report")
    args = parser.parse_args(argv)
    run(args.folder, figures=not args.no_figures, workers=args.workers)
    if args.report:
        from components.nbc105.common_design_report import publish

        publish(args.folder)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
