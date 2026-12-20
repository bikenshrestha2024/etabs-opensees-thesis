"""Publish the current study mesh check alongside the comparison.

[REF layout_mesh_view.py.md] Mesh coordinates and evidence come from the project workspace.
"""

import json
from pathlib import Path

from . import layout_mesh
from .layout_screen import read, require, sha


def refinement(rows, model):
    chosen = [r for r in rows if r["slab"] == "True" and r["conforming_arms"] == "True"]
    chosen.sort(key=lambda r: int(r["division"]))
    require(
        [int(r["division"]) for r in chosen] == [1, 2, 4, 8]
        and all(r["model_sha256"] == model for r in chosen)
        and len({r["demand_sha256"] for r in chosen}) == 1,
        "Mismatched local cut",
    )
    data = []
    for r in chosen:
        require(
            int(r["panels"]) == 128 * int(r["division"]) ** 2
            and float(r["elapsed_s"]) > 0,
            "Cut scale",
        )
        result = {
            k: float(r[k])
            for k in (
                "division",
                "panels",
                "hinge_shear_kN",
                "base_shear_kN",
                "chord_mrad",
                "elapsed_s",
            )
        }
        for key in ("hinge_shear_kN", "base_shear_kN", "chord_mrad"):
            result[key + "_delta"] = 100 * abs(
                float(r[key]) / float(chosen[-1][key]) - 1
            )
        data.append(result)
    return data


def publish(root):
    from .layout_report import output, rows

    root = Path(root).resolve()
    one = root.parent
    data = layout_mesh.inspect(one)
    model = read(root / "Bases/M6/Basis.json")["model"]
    matches = [
        r for r in data["layouts"] if r["layout"] == "M6" and r["model_sha256"] == model
    ]
    require(len(matches) == 1 and len(data["layouts"]) == 7, "Unmatched mesh")
    local = one / "M6_Edge_Kobe/Load_Path/Refinement_473.csv"
    data["refinement"] = refinement(rows(local), model)
    data["refinement_sha256"] = sha(local)
    summary = json.dumps(data, allow_nan=False, default=str)
    template = Path(__file__).with_name("mesh_check.html").read_text(encoding="utf-8")
    output(root / "Mesh.json", summary)
    output(
        root / "Mesh.html",
        template.replace("__MESH__", summary.replace("<", "\\u003c")),
    )
    return data


if __name__ == "__main__":
    publish(Path("Layouts_Study"))
