# Peak times and intervals of the eight earthquakes

[Source](../../../../components/nonlinear_time_history/member_windows_report.py) · [Calculation](member_windows.py.md) · [Intervals in use](peak_window.py.md) · [Run](damped_outrigger.py.md) · [Published result](../../../../REPORTS/STUDIES/Peak_Times_8_Earthquakes/Peak_Times_and_Intervals.docx) · [Tests](../../tests/test_member_windows_report.py.md)

Turns the saved histories into peak times, one or two intervals for each earthquake and order, and a run order. It writes an Excel workbook, a Word report, three figures, `Intervals.json` for the run code and CSV tables for other programs. It never writes over an older report.

| Rule | Reason |
|---|---|
| An interval should show 90% of the largest demand of a member type and 80% in every fifth of the height | A size is set by the largest member. Bars change over the height |
| 85% and 70% are enough in the stiffer and softer case | They cover a change of the sizes, not the expected building |
| The root mean square of all shortfalls counts | One odd demand must not decide the interval for all others |
| Another second must cut it by `WORTH` | One second takes about 14 min of computing for one layout |
| Two intervals never overlap | They would pay twice for the same seconds |
| An interval that ends just before a peak runs on past it | The nonlinear peak can come a little later than in this study |

`run_order` sorts the intervals. The next one is always the one that adds most to the largest demands found so far. `compare` sets the roof movement and base shear of a finished nonlinear run beside this method. `--other` takes the runs of a building that had no part in the choice and shows how well the intervals suit it.

The part shown is the largest demand in the interval over the largest one in the full record. A value from a trial can be divided by it for a first estimate, but the full record decides.
