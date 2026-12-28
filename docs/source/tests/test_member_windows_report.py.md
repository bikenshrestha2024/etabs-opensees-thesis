# Tests of the peak time report

[Test](../../../tests/test_member_windows_report.py) · [Source](../components/nonlinear_time_history/member_windows_report.py.md)

Made-up results with known peaks check the peak times, the demands over the height and the choice of the intervals. A later interval may be added only when one interval misses a late peak, two may never overlap, a longer one must show enough more, and one odd demand must not decide. An interval must run on past a peak that follows its end. The first run must be the one that shows most. A building that had no part in the choice must be shown beside it. The workbook, the Word report, the figures and the settings must be written into a new folder, without private paths.
