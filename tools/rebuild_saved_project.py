"""Rebuild a saved export in a NEW folder with a chosen wall mesh and NBC wall stiffness basis.

[REF docs/source/tools/rebuild_saved_project.py.md]

The source export is read only: Saved_Project_V156 is immutable evidence (docs/NLTHA_READINESS_WORKFLOW.md 5a).
The new folder gets a current runtime copy, so its scripts apply the selected wall settings.
Old runtime copies, analysis results and processing records are not carried over.

Example (repository root):
    python tools/rebuild_saved_project.py Saved_Project_V156 ../Saved_Project_V156_1M_CRACKED
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

CONFIG = "OpenSees_Complete_Model_Config_V118.json"
DATA = "OpenSees_Complete_Model_Data_V118.json"
REPORT = "OpenSees_Complete_Export_Report_V118.json"
RECORD = "REBUILD_RECORD.json"
# Results and runtime of the old mesh must not sit beside the new model.
SKIP = ("OpenSees_Runtime_*", "OpenSees_Analysis_Results", "00_PROCESSING_METADATA", "*.processing.json",
        "OpenSees_Complete_Gravity_Check_*", "Processing_Timings_*", "OUTPUT_TIMING_INDEX_*",
        "RELEASE_HEALTH_*", "OpenSees_Complete_Element_Map_*", "OpenSees_Initial_PDelta_*",
        "OpenSees_IS16700_Initial_PDelta_*", "__pycache__")


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _check_folders(source, target):
    source, target = Path(source).resolve(), Path(target).resolve()
    if not (source / CONFIG).is_file():
        raise ValueError(f"Not a saved export (missing {CONFIG}): {source}")
    if target.exists():
        raise ValueError(f"Target already exists; choose a new folder: {target}")
    if target.is_relative_to(source) or source.is_relative_to(target):
        raise ValueError("Source and target must be separate folders")
    return source, target


def rebuild_saved_project(source, target, *, wall_mesh_m=1.0, wall_basis="NBC_TABLE_3_1_CRACKED"):
    """Copy the export inputs of source to target, apply the two wall settings and reassemble target.

    [REF NBC105-2025 §3.4 Table 3-1, printed pp. 18–19] [REF docs/source/tools/rebuild_saved_project.py.md]
    """
    from components.model.assembly import prepare_complete_export
    from components.model.shell_mesh_quality import validate_wall_max_cell_size
    from components.model.wall_effective_stiffness import wall_stiffness_factor

    source, target = _check_folders(source, target)
    wall_mesh_m = validate_wall_max_cell_size(wall_mesh_m)
    factors = {state: wall_stiffness_factor(wall_basis, state) for state in ("ULS", "SLS")}
    shutil.copytree(source, target, ignore=shutil.ignore_patterns(*SKIP))
    config = json.loads((target / CONFIG).read_text(encoding="utf-8-sig"))
    config.update(wall_max_cell_size_m=wall_mesh_m, wall_flexural_stiffness_basis=wall_basis)
    (target / CONFIG).write_text(json.dumps(config, indent=2), encoding="utf-8")
    prepare_complete_export(target, runtime_dir=REPO)
    report = json.loads((target / REPORT).read_text(encoding="utf-8-sig"))
    if report.get("assembly_errors"):
        raise RuntimeError("Assembly errors: " + "; ".join(report["assembly_errors"]))
    record = dict(
        schema="saved-project-rebuild-v1", source_folder=source.name,
        source_model_data_sha256=_sha256(source / DATA) if (source / DATA).is_file() else None,
        model_data_sha256=_sha256(target / DATA), wall_max_cell_size_m=wall_mesh_m,
        wall_flexural_stiffness_basis=wall_basis, wall_stiffness_factors=factors,
        mesh_nodes=report.get("mesh_nodes"), shell_mesh_cells=report.get("shell_mesh_cells"),
        frame_segments=report.get("frame_segments"), total_downward_load_kN=report.get("total_downward_load_kN"),
        scope="Assembled model only. No analysis was run; not engineering acceptance.")
    (target / RECORD).write_text(json.dumps(record, indent=2), encoding="utf-8")
    return record


def main(argv=None):
    """Command line entry. [REF docs/source/tools/rebuild_saved_project.py.md]"""
    parser = argparse.ArgumentParser(description="Rebuild a saved export in a new folder; the source is not changed.")
    parser.add_argument("source", help="saved export folder, for example Saved_Project_V156")
    parser.add_argument("target", help="new folder to create")
    parser.add_argument("--wall-mesh", type=float, default=1.0, help="largest wall cell edge in m (default 1.0)")
    parser.add_argument("--wall-basis", default="NBC_TABLE_3_1_CRACKED",
                        choices=("NBC_TABLE_3_1_CRACKED", "NBC_TABLE_3_1_UNCRACKED", "GROSS"))
    args = parser.parse_args(argv)
    try:
        record = rebuild_saved_project(args.source, args.target, wall_mesh_m=args.wall_mesh, wall_basis=args.wall_basis)
    except (ValueError, RuntimeError) as error:
        parser.error(str(error))
    print(json.dumps(record, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
