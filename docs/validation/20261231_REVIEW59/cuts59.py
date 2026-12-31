"""[REF docs/source/docs/validation/20261231_REVIEW59/cuts59.py.md]
Review 59 signed cuts and coupling beams for the three newly finished T3 windows.

From the repository root use python -B cuts59.py M2 <fresh output directory>.
The reusable Review 58 calculation accepts an explicit finished-job identity.
Only the three frozen receipts below are admitted. No analysis is started.
"""

import argparse
import hashlib
import json
import runpy
from pathlib import Path

AUDIT = Path("docs/validation/20261231_REVIEW58/cuts58.py")
RECEIPTS = {
    "M2": (
        "Kocaeli",
        3096,
        "19db91ab65ecb01ef21e24704f93ee25c5a88d8cf0b5a67de9b953f0d9aafb82",
    ),
    "M5": (
        "Gorkha",
        3117,
        "272f4f3782dc8f725bd36923ae4bd20529571d2603d78677182856d151eff0b1",
    ),
    "M6": (
        "Gorkha",
        3135,
        "30b309b8106f7cdb62b155af7df1ab341b414b0fac05798657d0cdbc1a510635",
    ),
}


def main(layout, destination):
    """[REF docs/source/docs/validation/20261231_REVIEW59/cuts59.py.md]"""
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
        == 7.5
    )
    assert receipt["gate"]["max_accepted_step_s"] <= 0.002500001
    report = json.loads((reports / "Run_Report.json").read_bytes())
    assert (
        report["layout"] == layout and report["status"] == "COMPLETED_TRUNCATED_TRIAL"
    )
    assert report["run"].startswith(f"{event} XY, ULS,")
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
