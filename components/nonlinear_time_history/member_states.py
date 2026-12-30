"""Prove that every structural member of a run is nonlinear and confined, and report the state each one reached.

[REF docs/source/components/nonlinear_time_history/member_states.py.md]
[REF L073 Shegay et al. 2019, doi:10.1193/080118EQS193M, Table 1 (NZ Assessment Guideline), eps_cu = 0.004 + 0.6 rho_st fyh eps_su / f'cc of the confined core, from the in-model report of the run]

``inventory`` runs once on the assembled model. ``states`` reads the saved peaks, so it also works on a run that
is still going or was stopped. A state is a strain comparison and not a code acceptance.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

import numpy as np

from components.inputs.output_contract import atomic_json
from components.model import beam_axial_release
from components.nonlinear_time_history import full_recorders as recorders

INVENTORY = "Nonlinear_Member_Inventory.json"
STATES = "Member_States.csv"
STOREYS = "Member_States_by_Storey.csv"
ELASTIC, YIELDED, CRUSHED = "ELASTIC", "YIELDED", "CORE_STRAIN_LIMIT"
SCOPE = "STRAIN_SCREEN_NOT_ENGINEERING_ACCEPTANCE"


def _confined(row):
    return bool(row) and row.get("fcc_MPa", 0) > row.get("fco_MPa", 0) and row.get("eps_cu", 0) > 0


def inventory(ops, folder, *, frames, walls, hinges=(), devices=(), braces=(), report=None, frame_tag_base, required=True, beam_axial=None, frame_cores=None):
    """Count elements by category and check fibres, bars and confinement of each one in the assembled model.

    ``report`` is the in-model report of the designed steel. With ``required`` a member that stayed elastic or
    unconfined stops the run before the earthquake starts. ``beam_axial`` is the beam axial stiffness ratio that was
    asked for; a model with another one is refused too.
    [REF docs/source/components/nonlinear_time_history/member_states.py.md]
    """
    report = report or {}
    layouts = {r.get("section_tag", r.get("panel_tag")): r for r in report.get("layouts", ())}
    section_of, bar = report.get("frame_section", {}), report.get("bar_material_tag")
    rows, problems = [], []

    def add(category, tags, nonlinear, confined=None, note=""):
        tags = list(tags)
        plain = [t for t in tags if not nonlinear(t)]
        loose = [t for t in tags if not confined(t)] if confined else []
        rows.append(dict(category=category, elements=len(tags), types=dict(Counter(ops.eleType(t) for t in tags)),
                         nonlinear=len(tags) - len(plain), confined=len(tags) - len(loose) if confined else None, note=note))
        problems.extend([f"{len(plain)} {category} elements are elastic"] if plain else [])
        problems.extend([f"{len(loose)} {category} elements are not confined"] if loose else [])

    far = recorders.CORNER_M
    fibre = lambda t: bool(ops.eleResponse(t, "section", 1, "fiber", far, far, *([int(bar)] if bar else []), "stressStrain"))
    comparison = False
    for category in ("BEAM", "COLUMN"):
        tags = list(frames.get(category, ()))
        def section(t):
            return layouts.get(section_of.get(str(t - frame_tag_base))) or {}
        if (frame_cores or {}).get(category) is False:
            # Only a deliberate plain-core control can take this path. All
            # other nonlinear, wall, hinge and axial checks remain mandatory.
            comparison = True
            add(category, tags, fibre, None, "Unconfined fibre control, comparison only")
            rows[-1]["confined"] = sum(_confined(section(t)) for t in tags)
            for tag in tags:
                r = section(tag)
                if not (r.get("core_material_tag") is not None and r["core_material_tag"] == r.get("cover_material_tag")
                        and r.get("core_law") and r["core_law"] == r.get("cover_law")
                        and r["core_law"][0] == "Concrete01" and not _confined(r)):
                    problems.append(f"{category} {tag} does not match the requested plain core")
        else:
            add(category, tags, fibre, lambda t: _confined(section(t)), "Fibre section, hoop-confined core")
    end = [r for r in layouts.values() if r.get("kind") == "WALL_END_ZONE"]
    ends_of = report.get("wall_panels_by_shell", {})
    plain_ends = sum(v[0] == v[1] for v in ends_of.values())
    add("WALL", walls, lambda t: bool(ops.eleResponse(t, "RCPanel", 1, "panel_strain")), None,
        "Cyclic membrane panels. Confined concrete at the pier ends, plain concrete in the web between them")
    rows[-1].update(shells=len(ends_of), shells_with_confined_ends=len(ends_of) - plain_ends,
                    weakest_end_eps_cu=min((r.get("eps_cu", 0) for r in end), default=None))
    if plain_ends:
        problems.append(f"{plain_ends} wall shells have no confined end panel")
    add("COUPLING BEAM", hinges, lambda t: len(ops.eleResponse(t, "deformation") or ()) > 0, None, "Shear hinge at mid-span")
    add("STEEL BRACE", braces, lambda t: bool(ops.eleResponse(t, "section", 3, "fiber", far, far, "stressStrain")), None,
        "Steel fibre sections with a small camber. Yields in tension and buckles in compression")
    add("DAMPER", devices, lambda t: len(ops.eleResponse(t, "force") or ops.eleResponse(t, "localForce") or ()) > 0, None, "Nonlinear viscous damper")
    beams = list(frames.get("BEAM", ()))
    released = sum(bool(ops.eleResponse(t, "section", beam_axial_release.RELEASE_POINT, "deformation")) for t in beams)
    if beam_axial is not None and released != (len(beams) if beam_axial < beam_axial_release.HELD else 0):
        problems.append(f"{released} of {len(beams)} beams have the beam axial release, but the ratio asked for is {beam_axial:g}")
    known = {t for tags in (*frames.values(), walls, hinges, braces, devices) for t in tags}
    rest = Counter(ops.eleType(t) for t in ops.getEleTags() if t not in known)
    success = "UNCONFINED_COMPARISON" if comparison else "ALL_NONLINEAR_AND_CONFINED"
    result = dict(status=success if not problems else "INCOMPLETE", problems=problems, members=rows,
                  beam_axial=dict(ratio=beam_axial, released_beams=released, beams=len(beams)),
                  other_elements=dict(rest),
                  note="The inventory checks the listed assignments before loading. It does not establish yielding. "
                       "Other elements can include nonlinear steel plate shells, brace segments and elastic arms. "
                       "Check their material and section bindings separately.",
                  scope=SCOPE)
    atomic_json(Path(folder) / INVENTORY, result)
    if problems and required:
        raise ValueError("The nonlinear model is not complete: " + "; ".join(problems) + ".")
    return result


def _limit_state(tension, compression, yield_strain, core_limit):
    if core_limit and -compression >= core_limit:
        return CRUSHED
    return YIELDED if max(tension, -compression) >= yield_strain else ELASTIC


def _first_time(folder, file, count):
    path = Path(folder) / (file + ".first_time")
    if not path.is_file():
        return np.full(count, np.nan)
    value = np.loadtxt(path, ndmin=2).reshape(count, -1)[:, 1]
    return value


def states(folder, report):
    """One row per beam, column and wall element with its largest strains, rotations and state.

    ``report`` is the in-model report of the designed steel. The strain at the corner bar stands for the edge of the
    confined core beside it.
    [REF docs/source/components/nonlinear_time_history/member_states.py.md]
    """
    folder = Path(folder)
    index = json.loads((folder / recorders.INDEX).read_text(encoding="utf-8"))
    base, files = np.array(index["storey_base_z_m"]), {r["file"]: r for r in index["native"]}
    layouts = {r.get("section_tag", r.get("panel_tag")): r for r in report["layouts"]}
    yielding, out = report["steel_fy_MPa"] / report["steel_E_MPa"], []
    place = index["storey_of"]
    for category in ("Column", "Beam"):
        names = [f for f in files if f.startswith(category + "_Peak_Bar_")]
        if not names:
            continue
        tags, source = files[names[0]]["tags"], files[names[0]]["source"]
        low, high, first = np.full(len(tags), np.inf), np.full(len(tags), -np.inf), np.full(len(tags), np.nan)
        for file in names:
            _, peak = recorders.read_peaks(folder, file)
            low, high = np.minimum(low, peak[0][:, 1]), np.maximum(high, peak[1][:, 1])
            first = np.fmin(first, _first_time(folder, file, len(tags)))
        turn = recorders.read_peaks(folder, f"{category}_Peak_Plastic_Rotation.out")[1][2]
        turn = turn[:, 3:5].max(axis=1) if category == "Beam" else np.hypot(turn[:, 1:3].max(axis=1), turn[:, 3:5].max(axis=1))
        force = recorders.read_peaks(folder, f"{category}_Peak_Local_Force.out")[1][2]
        for k, tag in enumerate(tags):
            section = layouts[report["frame_section"][str(tag - index["frame_tag_base"])]]
            out.append(dict(
                category=category.upper(), member=source[k], element=tag, storey=place[str(tag)] + 1, tension_strain=high[k], compression_strain=low[k],
                yield_ratio=max(high[k], -low[k]) / yielding, core_strain_limit=section["eps_cu"], core_ratio=max(0., -low[k]) / section["eps_cu"],
                plastic_rotation_rad=turn[k], shear_kN=float(np.hypot(*force[k][[1, 2]])), moment_kNm=float(max(force[k][[4, 5, 10, 11]])),
                state=_limit_state(high[k], low[k], yielding, section["eps_cu"]), first_yield_before_s=first[k]))
    edges = [f for f in files if f.startswith("Wall_Peak_") and "_Panel_Strain_" in f]
    shell_of = {tag: index_ for index_, tag in index.get("wall_shell_tags", {}).items()}
    rows = {}
    for file in edges:
        _, peak = recorders.read_peaks(folder, file)
        for k, tag in enumerate(files[file]["tags"]):
            shell = str(shell_of.get(tag, ""))
            pair = report.get("wall_edge_panels_by_shell", {}).get(shell)
            panel = layouts[pair["_Last_" in file]] if pair else layouts.get(report["wall_panels_by_shell"].get(shell, [None])[-1], {})
            limit = panel.get("eps_cu") or panel.get("eps_cover_lost")      # a confined edge, or plain web concrete
            low, high, worst = rows.get(tag, (np.inf, -np.inf, (0., None)))
            here = max(0., -peak[0][k, 1])
            rows[tag] = (min(low, peak[0][k, 1]), max(high, peak[1][k, 1]), max(worst, (here / limit, limit), key=lambda v: (v[0], v[1] or 0)) if limit else worst)
    for tag, (low, high, (ratio, limit)) in rows.items():
        out.append(dict(
            category="WALL", member=shell_of.get(tag, str(tag)), element=tag, storey=place[str(tag)] + 1, tension_strain=high, compression_strain=low,
            yield_ratio=max(high, -low) / yielding, core_strain_limit=limit or "", core_ratio=ratio if limit else "",
            plastic_rotation_rad="", shear_kN="", moment_kNm="", state=CRUSHED if ratio >= 1 else _limit_state(high, low, yielding, None), first_yield_before_s=""))
    return dict(through_s=index["through_s"], storeys=len(base), rows=out)


def tables(folder, report):
    """The member rows and the storey counts, ready for a CSV file.

    [REF docs/source/components/nonlinear_time_history/member_states.py.md]
    """
    found = states(folder, report)
    count, worst = defaultdict(Counter), defaultdict(lambda: [0., 0.])
    for r in found["rows"]:
        key = r["storey"], r["category"]
        count[key][r["state"]] += 1
        worst[key] = [max(worst[key][0], r["yield_ratio"]), max(worst[key][1], r["core_ratio"] or 0.)]

    def clean(v):
        v = v.item() if isinstance(v, np.generic) else v
        return v if not isinstance(v, float) else f"{v:.6g}" if np.isfinite(v) else ""

    storeys = [dict(storey=s, category=c, members=sum(n.values()), **{k: n[k] for k in (ELASTIC, YIELDED, CRUSHED)},
                    largest_yield_ratio=clean(worst[s, c][0]), largest_core_ratio=clean(worst[s, c][1])) for (s, c), n in sorted(count.items())]
    return found["through_s"], [{k: clean(v) for k, v in r.items()} for r in found["rows"]], storeys


def write(folder, report):
    """Save the member table and the storey counts, and return a short summary.

    [REF docs/source/components/nonlinear_time_history/member_states.py.md]
    """
    through, rows, storeys = tables(folder, report)
    if not rows:
        return dict(status="NO_STRAIN_RECORDS")
    for name, table in ((STATES, rows), (STOREYS, storeys)):
        with (Path(folder) / name).open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, list(table[0]))
            writer.writeheader()
            writer.writerows(table)
    total = defaultdict(Counter)
    for r in storeys:
        total[r["category"]].update({k: r[k] for k in (ELASTIC, YIELDED, CRUSHED)})
    return dict(status="WRITTEN", through_s=through, members={k: dict(v) for k, v in total.items()}, scope=SCOPE)
