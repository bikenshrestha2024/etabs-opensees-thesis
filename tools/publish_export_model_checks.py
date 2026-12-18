"""Audit slab joint loads and link the isolated Kobe component result.

[REF docs/source/tools/publish_export_model_checks.py.md]
"""
from __future__ import annotations

import argparse
import csv
import json
from math import isclose
from pathlib import Path

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json, record_gui_analysis_outputs, write_table
from components.model.single_count_self_weight import audit_slab_weight_delivery
from components.nonlinear_time_history.coupled_wall_history import _motion
from components.ui.opensees_studio_case import load_case
from components.ui.opensees_studio_runs import (
    COMBINED_COMPONENT_TRIAL_RECEIPT, COMBINED_COMPONENT_TRIAL_STATE,
    SLAB_WEIGHT_AUDIT_RECEIPT, SLAB_WEIGHT_AUDIT_STATE, publish_results_page,
)


def save_slab_audit(case, output):
    """Write and register the slab-to-joint evidence. [REF docs/source/tools/publish_export_model_checks.py.md]"""
    result, rows = audit_slab_weight_delivery(case.payload)
    result.update(model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                  source_edb_sha256=case.source_edb_sha256)
    receipt = output / SLAB_WEIGHT_AUDIT_RECEIPT
    table = output / "Slab_Joint_Weight_Audit.csv"
    atomic_json(receipt, result)
    write_table(table, rows, columns=rows[0].keys())
    return record_gui_analysis_outputs(
        case.root, "GRAVITY", "Slab_Self_Weight_At_Joints", SLAB_WEIGHT_AUDIT_STATE,
        model_sha256=case.model_sha256, status="PREFLIGHT_ONLY_NO_SOLVER_RUN",
        files=[receipt, table], snapshot=True,
    )


def link_combined_trial(case, directory):
    """Verify and link a source-bound isolated trial. [REF docs/source/tools/publish_export_model_checks.py.md]"""
    required = [COMBINED_COMPONENT_TRIAL_RECEIPT, "Combined_Kobe_History.csv",
                "Combined_Trial_Envelopes.csv", "Combined_Trial_Gravity.csv"]
    files = [require_unlinked_export_path(directory / name) for name in required]
    receipt = json.loads(files[0].read_bytes())
    bindings = {name: getattr(case, name) for name in ("model_sha256", "config_sha256", "source_edb_sha256")}
    if any(receipt.get(name) != value for name, value in bindings.items()):
        raise ValueError("The isolated trial belongs to another assembly or source EDB.")
    if (receipt["full_building"] is not False or receipt["brace_count"] != 1 or receipt["FVD_count"] != 1
            or receipt["structural_acceptance"] != "NOT_VERIFIED"):
        raise ValueError("The combined component trial must carry its isolated research scope.")
    pair, records = _motion(case, "XY")
    if receipt["source_motion_pair"] != pair:
        raise ValueError("The isolated trial must use the registered Kobe pair.")
    dt = pair["runtime_dt_s"]
    end = pair["runtime_duration_s"]
    with files[1].open(encoding="utf-8-sig", newline="") as stream:
        count = 0
        for i, row in enumerate(csv.DictReader(stream), 1):
            if not isclose(float(row["time_s"]), (i-1)*dt, abs_tol=1e-8, rel_tol=0.):
                raise ValueError("The isolated trial has a missing or off-clock history sample.")
            count = i
    if not 0 < count <= len(records[0]) or (count-1)*dt > receipt["reached_time_s"]+1e-8:
        raise ValueError("The recorded history exceeds the accepted analysis clock.")
    full = (count == len(records[0]) and isclose(receipt["reached_time_s"], end, abs_tol=1e-8)
            and receipt["status"] == "COMPLETE_COMPONENT_TRIAL")
    if not full and receipt["status"] != "INCOMPLETE_COMPONENT_TRIAL":
        raise ValueError("The complete isolated receipt requires every registered sample.")
    for name in ("Combined_Kobe_Trial.png", "Combined_Trial_Report.html"):
        optional = require_unlinked_export_path(directory / name)
        if optional.is_file():
            files.append(optional)
    return record_gui_analysis_outputs(
        case.root, "NLTHA", "Kobe_XY_Isolated_Combined_Trial", COMBINED_COMPONENT_TRIAL_STATE,
        model_sha256=case.model_sha256, status="COMPLETED_SOLVER_ONLY" if full else "INCOMPLETE",
        files=files, snapshot=True,
    )


def main():
    """Publish the requested checks. [REF docs/source/tools/publish_export_model_checks.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--skip-slab-audit", action="store_true")
    parser.add_argument("--combined-trial", type=Path)
    args = parser.parse_args()
    case = load_case(args.export)
    if not args.skip_slab_audit:
        print(save_slab_audit(case, args.output))
    if args.combined_trial:
        print(link_combined_trial(case, args.combined_trial))
    print(publish_results_page(case))


if __name__ == "__main__":
    main()
