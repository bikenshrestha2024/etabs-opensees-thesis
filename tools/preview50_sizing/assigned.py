"""Read-only Trial F assignment cross-check. No implicit approval of candidate cages.
[REF tools/preview50_sizing/README.md]
"""

import gzip
import json
import math
from .replay import ROOT, PLATES, guard, require, sha, read, save


def frame_map(frames, cage):
    """Bind every segment to its exact zone, retaining the specific face and hoop data."""
    index = {}
    for kind, key in (("BEAM", "beams"), ("COLUMN", "columns")):
        for r in cage[key]:
            beam = kind == "BEAM"
            oid = r["beam" if beam else "column"]
            w, h = (r["width_mm"], r["depth_mm"]) if beam else (r["size_mm"],) * 2
            require(
                r["longitudinal_fy_MPa"] == 550 and r["fck_MPa"] == 45,
                "Material mismatch",
            )
            for i in r["segments"] if beam else [r["segment"]]:
                require(
                    type(i) is int and 0 <= i < len(frames) and i not in index,
                    "Missing or repeated ID",
                )
                f = frames[i]
                require(
                    f["category"] == kind and str(f["object"]) == oid, "Object mismatch"
                )
                require(
                    (1000 * f["physical_width_m"], 1000 * f["physical_depth_m"])
                    == (w, h),
                    "Section mismatch",
                )
                index[i] = r
    require(
        set(index)
        == {i for i, f in enumerate(frames) if f["category"] in {"BEAM", "COLUMN"}},
        "Incomplete assignment",
    )
    return index


def plates(data, cfg):
    """Check the actual mesh. Only the explicitly designated coupling panels may lack steel."""
    p = cfg["plate_by_object_mm"]
    coupling = set(map(str, cfg["beam_shell_objects"]))
    require(
        len(p) == 275
        and len(coupling) == 100
        and not set(p) & coupling
        and cfg["plate_schedule_mm"] == PLATES,
        "Wrong plate inventory",
    )
    seen = set()
    for s in data["shells"]:
        if s["category"] != "SHEAR WALL":
            continue
        oid = str(s["object"])
        props = s["properties"]
        require(oid in p or oid in coupling, "Unknown panel")
        require(
            props["thickness"] == 0.6
            and math.isclose(1000 * props.get("steel_plate_m", 0), p.get(oid, 0)),
            "Plate or net section mismatch",
        )
        seen.add(oid)
    require(seen == set(p) | coupling, "Missing object")


def audit(out):
    base = out / "Study33"
    result = []
    for row in read(
        ROOT
        / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_35/TrialBuilds.csv"
    ):
        guard()
        layout = row["layout"]
        path = base / "TrialF/Cases" / layout
        model = path / "OpenSees_Complete_Model_Data_V118.json"
        config = path / "OpenSees_Complete_Model_Config_V118.json"
        f = base / "Cages" / layout / "FrameSections.json.gz"
        require(
            sha(f) == row["frame_sha256"]
            and sha(model) == row["model_sha256"]
            and sha(config) == row["config"],
            "Changed source",
        )
        cage = json.loads(gzip.decompress(f.read_bytes()))
        require(
            cage["layout"] == layout
            and cage["trial"] == "F"
            and cage["approved"] is False
            and cage["trial_sha256"] == row["trial_sha256"],
            "Changed trial",
        )
        data = json.loads(model.read_bytes())
        require(data["config_sha256"] == row["config"], "Wrong configuration")
        index = frame_map(data["frames"], cage)
        plates(data, json.loads(config.read_bytes())["core_trial"])
        require(
            len(index) == 3750
            and len(cage["beams"]) == 1778
            and len(cage["columns"]) == 450,
            "Frame inventory",
        )
        result.append(
            dict(
                layout=layout,
                model_sha256=row["model_sha256"],
                config_sha256=row["config"],
                cage_sha256=row["frame_sha256"],
                frame_schedule=row["frame_schedule"],
                beam_segments=3300,
                beam_zones=1778,
                columns=450,
                plated_wall_objects=275,
                coupling_objects=100,
                geometry="MATCHED",
                nonlinear_cages="UNVERIFIED",
                release="HELD",
            )
        )
    require(
        {r["layout"] for r in result} == {f"M{i}" for i in range(7)}
        and len(result) == 7,
        "Missing layout",
    )
    return result


if __name__ == "__main__":
    output = ROOT.parent / "outputs"
    save(output / "Study36/AssignmentAudit.csv", audit(output))
