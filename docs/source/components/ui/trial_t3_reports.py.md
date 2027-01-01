# Local Trial 3 reports

[Reader](../../../../components/ui/trial_t3_reports.py) · [Trial monitor](trial_runs.py.md) · [Tests](../../tests/test_trial_t3_reports.py.md)

In either Studio, choose **Live trials & sizes** and then **Progress and individual sizes**. Double-click a completed run of T3 critical or of the final sizes, or select it and click **Member checks**. **Excel** and **Word** open the available local files for that exact run. The first line says **PASS**, **FAIL** or **OPEN**. Tick **Only failures and missing values** to shorten the list. Selecting a check shows its demand, limit and basis.

## What the reader checks

* The isolated folder is `OutriggerBeams/T3/<place>/Runs/<job>/<run>`. The place is `Critical` for the first seven runs and `Nonlinear_M0_M6` for the run queue with the final sizes. A finished interval requires both final receipts and no failure marker. The reader compares the recorded SHA-256 values of the identity, setup, input card and completion record, plus the layout, model, motion, duration, clock and 375 cut matches.
* Reports come only from the matching `<place>/Reports/<job>` folder. The publisher of the queue makes the report of every finished run there before it publishes the run. The layout, exact interval title and completion status in `Run_Report.json` must agree. The reader checks the drift in `Member_Checks.csv` against the final response and checks the reported units, role, basis and rounded arithmetic. A missing file or receipt never falls back to another trial.
* On each Office click, the reader rechecks the run and local summary. It compares the dashboard title, interval and two drift values in `Run_Report.xlsx` or the title, interval and initial findings in `Run_Report.docx`. These checks establish local consistency. The controller does not supply independent hashes of these three local exports.
* The CSV reports the highest use for each check, rounded to three decimals. Ratios displayed as **1.000** stay open because rounding can hide a small exceedance. The reader separates screens, references, missing checks and absent components. Column bending in both directions and the shear of the joints come from `Results/Checks.csv` beside the queue, which the publisher renews after every run. Until then they stay open. These summaries do not count toward indexed reviews or grant design approval.

The reader never starts a worker, rebuilds reports, uploads files or requests a queue change.

## Review 61

The reader accepts the stored plate declarations for 0.9 Fy and 1.1 Fy separately. It rejects duplicate declarations and incompatible records. The original catalogue predates four checks. Old residual wall labels are recognized by an exact pair of title and basis and displayed as RC plus links.

## Reports from before the real strength rule

Since 31 December 2026 the real strength of the hoops decides for the shear of beams and columns, and the design strength is a reference. The seven first Trial 3 reports were written the other way round, and their files stay as they are. `_EARLIER_SHEAR` holds their wording, and `_roles` checks such a file with the roles of the day it was written. Any other wording still stops the reader. The form then judges every run by the present rule.

## One list of checks

Since 1 January 2027 the form and the [Results tab](size_results.py.md) judge a run by the same checks, so both show the same highest value. Before, M1 Gorkha XY had 0.98 in the member review, from the design strength, and 0.77 in the results, from the real strength. A check that the report of a run does not have comes from `Results/Checks.csv` of the queue: axial force over 0.80 P0, bending in both directions, joints, and the later checks of the first reports. The shear that is left for the wall concrete decides in both places.
