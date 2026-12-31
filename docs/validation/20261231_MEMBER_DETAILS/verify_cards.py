"""Which concrete and steel cards do the members of a model really use?

    python -B docs/validation/20261231_MEMBER_DETAILS/verify_cards.py <Direct_OpenSeesPy_Model.py> ...

A model script also holds cards that no member uses. This check starts at the elements and follows their sections and wall materials down to the cards. It
stops where a member reaches a strength outside the tables of member_details. [REF README.md beside this file]
"""
from __future__ import annotations

import collections
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from components.nbc105 import member_details as details

COMMAND = re.compile(r"\s*(?:\w+\.)?(uniaxialMaterial|nDMaterial|section|patch|layer|fiber|beamIntegration|element)\((.*)\)")
FRAMES, WALLS = "forceBeamColumn", "E_SFI_MVLEM_3D"


def read(lines):
    """Cards, wall materials, sections, integration rules and elements of a script."""
    out, section = collections.defaultdict(dict), None
    for line in lines:
        found = COMMAND.match(line)
        if not found:
            continue
        kind, a = found[1], [v.strip().strip("'\"") for v in found[2].split(",")]
        if kind == "section":
            section = out["section"][a[1]] = set()
        elif kind in ("patch", "layer", "fiber"):
            section.add(a[3] if kind == "fiber" else a[1])
        else:
            out[kind][a[1]] = a[0], a[2:]
    return out


def used(model):
    """{kind of member: tags of the cards it reaches}"""
    out = collections.defaultdict(set)
    for kind, values in model["element"].values():
        if kind == FRAMES:
            for rule in (v for v in values if v in model["beamIntegration"]):
                for name in model["beamIntegration"][rule][1]:
                    out[kind] |= model["section"].get(name, set())
        elif kind == WALLS:
            for name in values[values.index("-mat") + 1:]:
                if name in model["nDMaterial"] and model["nDMaterial"][name][0] == "FSAM":
                    out[kind] |= {v for v in model["nDMaterial"][name][1][1:4]}
    return out


def strengths(model, tags):
    """({concrete strengths in MPa}, {steel strengths in MPa}) of these cards."""
    concrete, steel = set(), set()
    for tag in tags:
        kind, values = model["uniaxialMaterial"][tag]
        (concrete if kind.startswith("Concrete") else steel).add(round(abs(float(values[0])) / 1000, 1))
    return concrete, steel


def check(model):
    """Compare with the tables. Returns {kind: (concrete, steel)} and the cards that no member uses."""
    curves, reached = details.curves(), used(model)
    cylinder = curves["concrete"]["cylinder_MPa"]
    allowed = {FRAMES: {round(v["fcc"], 1) for v in curves["sections"].values()} | {cylinder}, WALLS: {round(v["fcc"], 1) for v in curves["walls"].values()} | {cylinder}}
    out = {kind: strengths(model, tags) for kind, tags in reached.items()}
    for kind, (concrete, steel) in out.items():
        odd = {v for v in concrete if min(abs(v - w) for w in allowed[kind]) > .11}
        if odd or max(concrete) <= cylinder:
            raise ValueError(f"{kind}: concrete strengths {sorted(odd) or sorted(concrete)} are not in the tables.")
        if not steel <= {details.BAR_FY, details.BRACE_FY}:
            raise ValueError(f"{kind}: steel strengths {sorted(steel)}")
    every = set().union(*reached.values())
    idle = {t: (k, round(abs(float(v[0])) / 1000, 1)) for t, (k, v) in model["uniaxialMaterial"].items() if t not in every and k.startswith(("Concrete", "Steel"))}
    return out, idle


if __name__ == "__main__":
    for path in sys.argv[1:]:
        with open(path, encoding="utf-8", errors="replace") as file:
            reached, idle = check(read(file))
        print(Path(path).parts[-5], *(f"{k}: concrete {min(c)} to {max(c)} MPa ({len(c)} strengths), steel {sorted(s)}" for k, (c, s) in reached.items()), f"cards without a member: {sorted(set(idle.values()))}", sep="\n  ")
