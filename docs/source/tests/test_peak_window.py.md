# Peak window tests

[Test](../../../tests/test_peak_window.py) · [Source](../components/nonlinear_time_history/peak_window.py.md)

Two made-up records with known peaks check the start, the end and the quiet first instant. The solver must cut the same seconds from both components, refuse a start outside the record and leave a record without a later start untouched. One extra sample at the end of one component must be left out, never filled. A later start must never count as a full record. Finished peak trials are left out of a new queue, older full records still count, and figure titles name the seconds of the record. Each registered pair must get its own window in both orders, with both ground peaks inside and a start on a sample. The same pair scaled by 5% must fall back to the general rule.
