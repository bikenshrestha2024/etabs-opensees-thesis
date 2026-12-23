"""Isolated section sensitivity for the 25-storey clear-beam reference.

[REF docs/source/components/model/core_trial.py.md]
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json
from components.model.outrigger_layout import (
    ASSIGNMENTS, CONFIG, LOADS, MATERIALS, METADATA, MODEL, PRESETS, TOPOLOGY, build_layout,
)
from components.model.input_identity import geometry_sha256
from components.nbc105.clause_05_dynamic_characteristics import effective_wall_area_m2
from components.nonlinear_time_history.wall_boundary_mapping import node_derived_pier_layout


def sections(model, digest, widths):
    """Map whole ETABS objects from node-derived cuts. [REF docs/source/components/model/core_trial.py.md]"""
    layout = node_derived_pier_layout(model, digest)
    shells = model["shells"]
    mapped, counts = {}, Counter()
    if len(widths) != 4 or any(not math.isfinite(w) or w < .3 for w in widths):
        raise ValueError("Enter four positive trial thicknesses of at least 300 mm.")
    for row in layout["piers"] + layout["openings"]:
        if "header_shell_indices" in row:
            key, indices = 3, row["header_shell_indices"]
        else:
            length = round(math.dist(row["start_xy_m"], row["end_xy_m"]), 5)
            key, indices = (2, 4, 6).index(length), row["source_shell_indices"]
            if (key == 2) != row["id"].startswith("Y") or length < 4 * widths[key]:
                raise ValueError("Wrong reference orientation or short pier in " + row["id"])
        counts[key] += 1
        for i in indices:
            panel = shells[i]
            obj = str(panel["object"])
            props = panel["properties"]
            if (props["material"] != "M45" or props["thickness"] != .6
                    or mapped.setdefault(obj, key) != key):
                raise ValueError("Unexpected wall assignment " + obj)
    if counts != Counter({0: 100, 1: 50, 2: 75, 3: 100}) or set(mapped) != {
            str(p["object"]) for p in shells if p["category"] == "SHEAR WALL"}:
        raise ValueError("Expected the complete 225-pier, 100-opening reference.")
    return mapped


def build_template(source, dest, widths, declarations=None):
    """Keep the source evidence untouched. [REF docs/source/components/model/core_trial.py.md]"""
    from components.model.assembly import prepare_complete_export

    source = require_unlinked_export_path(Path(source).resolve())
    dest = require_unlinked_export_path(Path(dest).absolute())
    if source == dest or source in dest.parents or dest in source.parents:
        raise ValueError("Choose a new sibling outside the export.")
    files = (TOPOLOGY, ASSIGNMENTS, METADATA, LOADS, CONFIG, MODEL)
    raw = {n: require_unlinked_export_path(source / n).read_bytes() for n in files}
    digests = {n: sha256(b).hexdigest() for n, b in raw.items()}
    cfg, model, assignments = (json.loads(raw[n]) for n in (CONFIG, MODEL, ASSIGNMENTS))
    if (cfg.get("outrigger_layout") or cfg.get("area_property_overrides")
            or model["config_sha256"] != digests[CONFIG]
            or cfg["elastic_wall_edge_plan"]["geometry_sha256"] != geometry_sha256(model)):
        raise ValueError("Choose the original wall-edge export with matching configuration.")
    mapping = sections(model, digests[MODEL], widths)
    for area in assignments["area_assignments"]:
        name = str(area["etabs_area_object"])
        if name in mapping:
            t = widths[mapping[name]]
            area["source_property_api"] = area.pop("raw_property_api", {})
            area.update(assigned_property=f"Trial wall {t:g} m", thickness_m=t,
                        extraction_status="RESEARCH SECTION OVERRIDE")
    if declarations:
        cfg.setdefault("nbc105_linear_combinations", {}).update(declarations)
    h = max(x[2] for x in model["nodes"].values())
    if not math.isclose(h, 95.):
        raise ValueError("Reference height mismatch.")
    areas = {k: effective_wall_area_m2([(a, 6.)], h)
             for k, a in (("X", 8 * (widths[0] + widths[1])), ("Y", 18 * widths[2]))}
    cfg.update(core_trial=dict(source=str(source), hashes=digests, widths_m=widths, aw_m2=areas,
                               acceptance="SENSITIVITY_ONLY_VERIFY_JOINTS_AND_CLEARANCES"),
               nonlinear_materials_file="", nonlinear_parameters_reviewed=False, nonlinear_wall_fsam_tags={})
    dest.mkdir(parents=True)
    for key in (TOPOLOGY, METADATA, LOADS):
        (dest / key).write_bytes(raw[key])
    mat = require_unlinked_export_path(source / MATERIALS)
    if mat.is_file():
        (dest / MATERIALS).write_bytes(mat.read_bytes())
    atomic_json(dest / CONFIG, cfg)
    atomic_json(dest / ASSIGNMENTS, assignments)
    _, report = prepare_complete_export(dest)
    if not report.get("elastic_assembled"):
        raise ValueError("Template assembly failed. Inspect the assembly report.")
    actual = json.loads((dest / MODEL).read_bytes())
    if (geometry_sha256(actual) != geometry_sha256(model) or actual["supports"] != model["supports"]
            or actual["frames"] != model["frames"] or actual["diaphragms"] != model["diaphragms"]):
        raise ValueError("The trial changed reference geometry, supports, frames or diaphragms.")
    for s in actual["shells"]:
        if s["category"] == "SHEAR WALL" and s["properties"]["thickness"] != widths[mapping[str(s["object"])]]:
            raise ValueError("Trial thickness did not reach the solver model.")
    return sha256((dest / MODEL).read_bytes()).hexdigest()


def main():
    """Build fresh layout copies. [REF docs/source/components/model/core_trial.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--widths", type=float, nargs=4, required=True, metavar=("END", "CENTRE", "Y", "HEADER"))
    args = parser.parse_args()
    template = args.output / "Template"
    digest = build_template(args.source, template, args.widths)
    for name in ("M3", "M5", "M0", "M1", "M2", "M4", "M6"):
        belt, cap, damped = PRESETS[name]
        build_layout(template, args.output / name, [] if name == "M0" else [13],
                     belt=belt, cap=cap, damped=damped, source_model_sha=digest)
        print("[BUILT]", name, flush=True)


if __name__ == "__main__":
    main()
