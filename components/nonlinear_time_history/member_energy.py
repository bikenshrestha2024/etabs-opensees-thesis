"""Which kind of member, and which member, takes the earthquake energy of a nonlinear run.

The energy balance already works out the force times the movement of every element at every accepted step. Here each element gets the name of
its kind, so the same numbers also give the energy of beams, columns, walls, slabs, coupling beams, steel braces and dampers. Part of the
energy of a member is elastic and comes back. What is left at the end of the shaking was lost by yielding, cracking, slip or damping.

[REF docs/source/components/nonlinear_time_history/member_energy.py.md]
[REF L299 Uang & Bertero 1990, doi:10.1002/eqe.4290190108]
"""
from __future__ import annotations

import csv
from pathlib import Path

KINDS = "Energy_By_Member_Kind.csv"
MEMBERS = "Member_Energy.csv"
REST = "Links"              # rigid links and springs that belong to no member


def kinds(recorders, coupling_parts=()):
    """{solver tag: kind of member}. ``recorders`` is the FullRecorders of the run.

    ``coupling_parts`` are the elastic halves on both sides of the hinge of a coupling beam.
    [REF docs/source/components/nonlinear_time_history/member_energy.py.md]
    """
    found = {}
    for name, tags in (("Beams", recorders.frames.get("BEAM", ())), ("Columns", recorders.frames.get("COLUMN", ())),
                       ("Steel braces", recorders.frames.get("BRACE", ())), ("Walls", recorders.walls), ("Slabs", recorders.slabs),
                       ("Wall steel plates", getattr(recorders, "plates", ())),
                       ("Coupling beams", (*recorders.hinges.values(), *coupling_parts)), ("Dampers", recorders.devices),
                       ("Steel braces", (t for b in recorders.fibre_braces.values() for t in b["elements"]))):
        found.update(dict.fromkeys(map(int, tags), name))
    return found


def coupling_parts(ops, hinges):
    """{elastic part: hinge} of the coupling beams, whose parts are the only Timoshenko beams of the model. ``hinges`` is {name: hinge}.

    [REF docs/source/components/nonlinear_time_history/member_energy.py.md]
    """
    at = {int(n): int(t) for t in hinges.values() for n in ops.eleNodes(int(t))}
    parts = [int(t) for t in ops.getEleTags() if ops.eleType(t) == "ElasticTimoshenkoBeam3d"]
    return {t: next((at[n] for n in map(int, ops.eleNodes(t)) if n in at), t) for t in parts}


def write(folder, energy, names, recorders, parts=None):
    """Energy of every member at the end of the run, largest first within its kind. ``energy`` is {solver tag: kJ}.

    A buckling brace and a coupling beam consist of several elements. They get one row with the sum. ``parts`` is {part: hinge}.

    [REF docs/source/components/nonlinear_time_history/member_energy.py.md]
    """
    member = {**recorders.source, **{v: k for k, v in recorders.shells.items()}, **{v: k for k, v in recorders.hinges.items()}}
    order, whole, total = list(dict.fromkeys(names.values())), dict(parts or {}), {}
    whole.update({int(part): int(tag) for tag, brace in getattr(recorders, "fibre_braces", {}).items() for part in brace["elements"]})
    for tag, value in energy.items():
        if tag in names:
            total[whole.get(tag, tag)] = total.get(whole.get(tag, tag), 0.) + value
    place = {**recorders.storey_of, **getattr(recorders, "place_of", {})}
    rows = sorted(((names[t], t, e) for t, e in total.items()), key=lambda r: (order.index(r[0]), -r[2]))
    with (Path(folder) / MEMBERS).open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(("kind", "member", "element", "storey", "energy_kJ"))
        for kind, tag, value in rows:
            storey = place.get(tag)
            writer.writerow((kind, member.get(tag, tag), tag, "" if storey is None else storey + 1, f"{value:.7g}"))
