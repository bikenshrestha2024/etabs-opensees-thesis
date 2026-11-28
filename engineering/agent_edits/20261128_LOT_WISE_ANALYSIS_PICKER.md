# Lot-wise analysis Excel picker, 2026-11-28

Editor: Anthropic Claude (Claude Code, Sonnet 5.5; self-reported, see commit trailer).

Request: allow lot-wise selection for the analysis Excel as already exists for the beam-force parts. Read-first contract reviewed; no solver, assembly, g (9.81), gravity-factor or NBC ledger change.

Change: added `select_analysis_lots()` to `components/inputs/etabs_excel_selection.py`; the dedicated full-table picker in `components/gravity/gui_and_reports.py` now uses a multi-select dialog and that helper. One file keeps the old rules (CSV still allowed). Several files must all be analysis lots; Assignment or beam files are rejected; two Joint Reactions owners are rejected. Guide updated.

Tests: 5 new in `tests/test_etabs_excel_source_selection.py` (red first: ImportError), 15 pass in that file; documentation coverage and REF-tag gates pass. The GUI was not launched here (no tkinter display); wiring is checked by source assertions only.

Not established: that the selected lots share one ETABS model or case; native ETABS or OpenSees acceptance.
