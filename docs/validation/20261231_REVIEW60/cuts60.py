"""[REF docs/source/docs/validation/20261231_REVIEW60/cuts60.py.md]
Review 60 signed cuts and coupling beams for the newly finished M0 T3 window.

From the repository root use python -B cuts60.py M0 <fresh output directory>.
The reusable Review 58 calculation accepts an explicit finished-job identity.
Only the frozen M0 receipt is admitted. No analysis is started.
"""

import argparse
import hashlib
import json
import runpy
from pathlib import Path

AUDIT = Path("docs/validation/20261231_REVIEW58/cuts58.py")
RECEIPTS = {
    "M0": (
        "Loma-Prieta",
        2258,
        "0b776d29461c185f6c2560813f3fe0c8ecf2168acc96732e5d0523978022d82c",
    )
}


def main(layout, destination):
    """[REF docs/source/docs/validation/20261231_REVIEW60/cuts60.py.md]"""
    if not __debug__:
        raise RuntimeError("Assertion checks are required")
    event, states, digest = RECEIPTS[layout]
    job = f"OutriggerBeamsT3_{layout}_{event}_XY_ULS_1"
    calculation = runpy.run_path(str(AUDIT))
    base = calculation["BASE"]
    target = base / "Runs" / job
    reports = base / "Reports" / job
    marker = (target / "Finished.json").read_bytes()
    assert hashlib.sha256(marker).hexdigest() == digest
    receipt = json.loads(marker)
    assert receipt["gate"]["accepted_states"] == states == receipt["cuts"]["states"]
    assert (
        receipt["gate"]["achieved_time_s"]
        == receipt["gate"]["requested_duration_s"]
        == 5.5
    )
    assert receipt["gate"]["max_accepted_step_s"] <= 0.002500001
    report = json.loads((reports / "Run_Report.json").read_bytes())
    assert (
        report["layout"] == layout and report["status"] == "COMPLETED_TRUNCATED_TRIAL"
    )
    assert report["run"].startswith("Loma Prieta XY, ULS,")
    for name in ("Run_Report.xlsx", "Run_Report.docx", "Member_Checks.csv"):
        assert (reports / name).stat().st_size > 0
    assert not destination.exists()
    calculation["main"](job, destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", choices=tuple(RECEIPTS))
    parser.add_argument("destination", type=Path)
    arguments = parser.parse_args()
    main(arguments.layout, arguments.destination)
