"""Run the linked Taylor research history and publish it to the owning export.

[REF docs/source/components/ui/opensees_studio_direct_history.py.md]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
import traceback

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json, record_gui_analysis_outputs
from components.shared.file_hashing import sha256_file
from components.ui.opensees_studio_case import load_case
from components.ui.opensees_studio_inputs import linked_gui_pairs


DIRECT_HISTORY = "DIRECT_TAYLOR_HISTORY"
DIRECT_HISTORY_LABEL = "Direct time history · Taylor FVD research trial"
DIRECT_HISTORY_STATE = "STUDIO_RESEARCH_ULS"
DIRECT_INPUTS = "Studio_Trial_Inputs.json"
_SUMMARY = "Native_Trial_Summary.json"
_SOLVER_FILES = (_SUMMARY, "Native_Device_History.csv", "Native_Link_Demands.csv",
                 "Gravity.json", "Gravity_Failure.json", "Direct_Trial_Error.log")


def case_fingerprints(case):
    """Return the saved model, configuration and source EDB hashes.

    [REF docs/source/components/ui/opensees_studio_direct_history.py.md]
    """
    return case.model_sha256, case.config_sha256, case.source_edb_sha256


def run(export, fingerprints, workbook, event, orientation, duration, edition):
    """Run and publish the linked Taylor research trial.

    [REF docs/source/components/ui/opensees_studio_direct_history.py.md]
    """
    from components.nonlinear_time_history import taylor_native_research

    case = load_case(export)
    if not case.can_launch_analyses or case_fingerprints(case) != tuple(fingerprints):
        raise ValueError("The linked export changed. Reopen it in Studio before running the trial.")
    pair = next((row for row in linked_gui_pairs(case) if row["pair_id"] == event), None)
    if pair is None:
        raise ValueError("Choose an A/B pair from the linked ground-motion catalog.")

    workbook = require_unlinked_export_path(Path(workbook).expanduser().absolute())
    workbook_hash = sha256_file(workbook)
    with TemporaryDirectory(prefix="studio-taylor-") as temp:
        scratch = Path(temp)
        snapshot = scratch / "Taylor_FVD_Sizing.xlsx"
        copyfile(workbook, snapshot)
        if sha256_file(snapshot) != workbook_hash:
            raise ValueError("The sizing workbook changed while it was being copied.")
        out = scratch / "solver"
        status = "FAILED"
        try:
            rc = taylor_native_research.main([
                str(case.root), str(snapshot), pair["x_path"], pair["y_path"], str(out),
                "--orientation", orientation, "--duration-s", str(duration),
            ])
            summary = json.loads((out / _SUMMARY).read_bytes())
            if rc or summary["status"] != "COMPLETED_NATIVE_RESEARCH_PREFIX":
                raise ValueError("The native solver did not complete the research trial.")
            status = "COMPLETED_SOLVER_ONLY"
        except (OSError, ValueError, KeyError, RuntimeError, ImportError) as error:
            out.mkdir(exist_ok=True)
            (out / "Direct_Trial_Error.log").write_text(traceback.format_exc(), encoding="utf-8")
            if not (out / _SUMMARY).is_file():
                atomic_json(out / _SUMMARY, dict(status="FAILED_NATIVE_RESEARCH_PREFIX", failure=str(error)))
        if case_fingerprints(load_case(case.root)) != tuple(fingerprints):
            raise ValueError("The export changed during the trial. Results cannot be linked to it.")
        atomic_json(out / DIRECT_INPUTS, dict(
            edition=edition, case="Taylor FVD native research prefix", event=event,
            orientation=orientation, requested_duration_s=duration, workbook_sha256=workbook_hash,
            model_sha256=case.model_sha256, config_sha256=case.config_sha256,
            source_edb_sha256=case.source_edb_sha256, motion_sha256_A=pair["x_sha256"],
            motion_sha256_B=pair["y_sha256"],
        ))
        saved = record_gui_analysis_outputs(
            case.root, "NLTHA", f"STUDIO_TAYLOR_{event}_{orientation}", DIRECT_HISTORY_STATE,
            model_sha256=case.model_sha256, status=status,
            files=[*(out / name for name in _SOLVER_FILES), out / DIRECT_INPUTS, snapshot],
            snapshot=True,
        )
    return saved, status


def main(argv=None):
    """Accept and validate the research trial arguments from Studio.

    [REF docs/source/components/ui/opensees_studio_direct_history.py.md]
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("event")
    parser.add_argument("orientation", choices=("XY", "YX"))
    parser.add_argument("duration", type=float)
    parser.add_argument("edition", choices=("openseespy", "tcl"))
    parser.add_argument("fingerprints", nargs=3)
    args = parser.parse_args(argv)
    if not 0 < args.duration <= 1:
        parser.error("Choose a diagnostic interval greater than zero and at most one second.")
    saved, status = run(args.export, args.fingerprints, args.workbook, args.event,
                        args.orientation, args.duration, args.edition)
    if status == "FAILED":
        print(f"Trial failed. See Direct_Trial_Error.log in {saved}", flush=True)
        return 1
    print(f"Trial completed. Saved results in {saved}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
