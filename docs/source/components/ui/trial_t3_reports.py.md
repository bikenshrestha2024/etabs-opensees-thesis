# Local Trial 3 reports

[Reader](../../../../components/ui/trial_t3_reports.py) · [Trial monitor](trial_runs.py.md) · [Tests](../../tests/test_trial_t3_reports.py.md)

In either Studio, choose **Live trials & sizes** and then **Progress and individual sizes**. Double-click a completed T3 critical run, or select it and click **Member checks**. **Excel** and **Word** open the available local files for that exact run. Clear **Flags or gaps** to see the remaining checks. Selecting a check shows its demand, limit and basis.

## What the reader checks

* The isolated folder is `OutriggerBeams/T3/Critical/Runs/<job>/<run>`. A finished interval requires both final receipts and no failure marker. The reader compares the recorded SHA-256 values of the identity, setup, input card and completion record, plus the layout, model, motion, duration, clock and 375 cut matches.
* Reports come only from the matching `Critical/Reports/<job>` folder. The layout, exact interval title and completion status in `Run_Report.json` must agree. The reader checks the drift in `Member_Checks.csv` against the final response and checks the reported units, role, basis and rounded arithmetic. A missing file or receipt never falls back to another trial.
* On each Office click, the reader rechecks the run and local summary. It compares the dashboard title, interval and two drift values in `Run_Report.xlsx` or the title, interval and initial findings in `Run_Report.docx`. These checks establish local consistency. The controller does not supply independent hashes of these three local exports.
* The CSV reports the highest use for each check, rounded to three decimals. Ratios displayed as **1.000** stay open because rounding can hide a small exceedance. The reader separates screens, references, missing checks and absent components. It leaves column interaction and joint demand open. These summaries do not count toward indexed reviews or grant design approval.

The reader never starts a worker, rebuilds reports, uploads files or requests a queue change.

## Review 61

The reader accepts the stored plate declarations for 0.9 Fy and 1.1 Fy separately. It rejects duplicate declarations and incompatible records. The original catalogue predates four checks. Old residual wall labels are recognized by an exact pair of title and basis and displayed as RC plus links.

## Reports from before the real strength rule

Since 31 December 2026 the real strength of the hoops decides for the shear of beams and columns, and the design strength is a reference. The seven first Trial 3 reports were written the other way round. `_EARLIER_SHEAR` holds their wording, and `_roles` gives such a report the roles of the day it was written. Any other wording still stops the reader.
