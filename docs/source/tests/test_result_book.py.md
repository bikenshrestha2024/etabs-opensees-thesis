# Result book tests

[Test](../../../tests/test_result_book.py) · [Module](../components/nonlinear_time_history/result_book.py.md)

Small saved runs check the figure list, the missing-data list, the storey table, the partial-run title and the layout comparison. An unfinished run gets its wall and beam checks from the saved peaks, and a failed run is not called a trial. Books are never overwritten, and runs with different settings are not compared. Damper energy leaves out coupling beams, braces and links. A run without an end file is drawn and named as not finished. No solver runs.

## Recorder audit and stiffness review

Both paths for unfinished histories verify that a preview leaves the running solver's check files alone.

The whole-wall checks of an unfinished run come from the same preview as its pier checks.

It also checks that a loop without bending is left out.
