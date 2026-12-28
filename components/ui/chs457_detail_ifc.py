"""Detail-only Revit overlay for the shared CHS457 trial.
[REF docs/validation/CHS457_DETAIL.md]
"""

import json
from pathlib import Path

import numpy as np

from components.nbc105.chs457_plate import FLOOR, grid
from components.nbc105.p28_linear import NAMES, require, rows, sha256_file
from components.ui import chs457_export as export
from components.ui import r90_revit as rev
from components.ui.opensees_studio_case import load_case

NAME = "Trial_ends_and_base.ifc"


def _plates(folder, model):
    trials = [
        r
        for r in rows(folder / "Plate/Anchorage.csv")
        if r["embed_mm"] == "2400" and r["pitch_mm"] == "125"
    ]
    fixed = {(r["pier"], int(r["nx"]), int(r["nz"])) for r in trials}
    actions = {
        "gravity",
        "ULS_gravity",
        "IS_INITIAL",
        "ESM_ULS",
        "ESM_SLS",
        "MRSM_ULS_bound",
        "MRSM_SLS_bound",
    }
    keys = {(r["layout"], r["action"], r["pier"]) for r in trials}
    require(
        len(fixed) == 9
        and len(trials) == len(keys) == 9 * 7 * 7
        and keys
        == {
            (name, case, pier)
            for name in NAMES
            for case in actions
            for pier, _, _ in fixed
        },
        "incomplete anchor grids",
    )
    total = 0
    for direction, line, start, end in sorted(FLOOR):
        axis = "XY".index(direction)
        n = 1 - axis
        key = f"{direction}{line}_Z0-{'3.8' if axis else '2.3'}_X{start}-{end}"
        [(nx, nz)] = [(x, z) for pier, x, z in fixed if pier == key]
        width = (end - start) * 1000
        expected = grid(width, 2400, 125, foundation=True)
        require(nz == expected[1] and nx == expected[0], "anchor count")
        # Keep the X plate continuous and stop the Y plate at each X face.
        # End welds and the two outer corners still need design.
        centre = np.array([0.0, 0.0, -1.2])
        centre[axis] = (start + end) / 2
        centre[n] = line
        size = np.array([0.028, 0.028, 2.4])
        size[axis] = end - start - (0.028 if axis else 0.0)
        model.add(
            rev.Part(
                "PLATE",
                "Base-" + key,
                1,
                "Trial extension 28 mm",
                (rev.box(centre, size),),
            )
        )
        for sign in (-1, 1):
            direction_vector = np.eye(3)[n] * sign
            shapes = []
            for i in range(nx):
                point = centre + 0.014 * direction_vector
                point[axis] += (i - (nx - 1) / 2) * 0.125
                if width == 4000:
                    require(
                        abs(point[axis] - 12) > 0.014 + 0.016,
                        "head overlaps perpendicular plate",
                    )
                for j in range(nz):
                    point[2] = -1.2 + (j - (nz - 1) / 2) * 0.125
                    shapes.extend(
                        [
                            model.cylinder(
                                "STUD", point, direction_vector, 0.019, 0.15
                            ),
                            model.cylinder(
                                "STUD",
                                point + direction_vector * 0.15,
                                direction_vector,
                                0.032,
                                0.01,
                            ),
                        ]
                    )
                    total += 1
            model.product(
                rev.Part(
                    "STUD", f"Grid-{key}-{sign}", 1, f"Trial D19 {nx} by {nz}", ()
                ),
                shapes,
            )
    require(total == 7776, "anchor coverage")
    return total


def _stubs(folder, model, payload):
    # A single extension is shown per exterior beam end. No hooks or hoops
    # are fabricated by this envelope. The analytical mass remains unchanged.
    ends = rows(folder / "Frame/Ends.csv")
    support = {int(r["node"]) for r in ends}
    axis = {}
    for f in payload["frames"]:
        if f["category"] != "BEAM":
            continue
        for k, node in enumerate(f["nodes"]):
            if node in support:
                axis[node, str(f["object"])] = (2 * k - 1) * np.array(f["basis"][0])
    for r in ends:
        node = int(r["node"])
        origin = np.array(payload["nodes"][str(node)], dtype=float)
        outward = axis[node, r["beam"]]
        i = "XY".index(r["axis"])
        require(abs(abs(outward[i]) - 1) < 1e-7, "stub orientation")
        length = float(r["extension_mm"]) / 1000
        centre = origin + outward * (float(r["column_mm"]) / 1000 + length) / 2
        dims = [0.48, 0.48, 1.0]
        dims[i] = length
        model.add(
            rev.Part(
                "BEAM",
                f"Stub-{r['beam']}-{node}",
                int(r["level"]),
                "Trial projection",
                (rev.box(centre, dims),),
            )
        )
    require(len(ends) == 550, "end coverage")
    return len(ends)


def build(study):
    """Write one optional overlay for the seven matched geometry files. [REF docs/validation/CHS457_DETAIL.md]"""
    from components.ui.common_revit import MANIFEST

    study = Path(study)
    folder = study / "REPORTS/ALL_LAYOUTS/Revit"
    manifest = json.loads((folder / MANIFEST).read_bytes())
    require(set(manifest["layouts"]) == set(NAMES), "layouts")
    for f, digest in manifest["files"].items():
        require(sha256_file(folder / f) == digest, "changed IFC data")
    case = load_case(study / "M0")
    require(
        case.model_sha256 == manifest["layouts"]["M0"]["model"], "overlay reference"
    )
    model = rev.Ifc("CHS457_details")
    studs = _plates(study, model)
    stubs = _stubs(study, model, case.payload)
    data = (
        model.finish()
        .replace(f"R90_{model.layout}_P25.ifc", NAME)
        .replace("'R90'", "'CHS457'")
        .replace("OpenSees R90 geometry", "CHS457 research details")
        .replace("R90 CHS457_details", "CHS457_details")
    )
    require(
        data.count("IFCCIRCLEPROFILEDEF(") == 2 * studs
        and data.count("IFCBEAM(") == stubs,
        "export counts",
    )
    (folder / NAME).write_text(data, encoding="ascii")
    export._index(folder, manifest["layouts"])
    return folder / NAME
