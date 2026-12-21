"""Existing two-sided beam work points for chevron trials. [REF apex_projection.py.md]"""

from collections import Counter, defaultdict
from math import isclose


def axes(model, links):
    nodes = model["nodes"]
    lookup = defaultdict(list)
    for n, p in nodes.items():
        lookup[tuple(round(x, 6) for x in p)].append(int(n))
    beams = defaultdict(list)
    for f in model["frames"]:
        if f["category"] == "BEAM":
            a, b = f["nodes"]
            beams[a].append(b)
            beams[b].append(a)
    out = {"V": [], "Inverted": []}
    for link in links:
        i, j = link["nodes"]
        a, b = nodes[str(i)], nodes[str(j)]
        k = "XY".index(link["axis"])
        if not (
            isclose(b[2] - a[2], 3.8)
            and isclose(abs(b[k] - a[k]), 6)
            and b[1 - k] == a[1 - k]
        ):
            raise ValueError("Unexpected bay span or elevation")
        c = [round((a[h] + b[h]) / 2, 6) for h in (0, 1)]
        for name, z in (("V", a[2]), ("Inverted", b[2])):
            (mid,) = lookup[(*c, round(z, 6))]
            signs = {
                nodes[str(n)][k] > c[k]
                for n in beams[mid]
                if nodes[str(n)][k] != c[k]
                and nodes[str(n)][1 - k] == c[1 - k]
                and isclose(nodes[str(n)][2], z)
            }
            if signs != {True, False}:
                raise ValueError(f"Missing beam continuity at {mid}")
            out[name].append([mid, j] if name == "V" else [i, mid])
    for name, legs in out.items():
        if set(Counter(p[name != "V"] for p in legs).values()) != {2} or len(
            {tuple(p) for p in legs}
        ) != len(legs):
            raise ValueError("Expected two distinct legs per apex")
    return out
