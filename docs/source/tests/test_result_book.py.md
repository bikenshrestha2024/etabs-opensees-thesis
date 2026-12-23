# Result book tests

[Test](../../../tests/test_result_book.py) · [Module](../components/nonlinear_time_history/result_book.py.md)

Small saved runs check the figure list, the missing-data list, the storey table, the partial-run title and the layout comparison. Books are never overwritten, and runs with different settings are not compared. Damper energy leaves out coupling beams, braces and links. A run without an end file is drawn and named as not finished. No solver runs.
