# Readiness window layout (2026-11-28)

Read-first triad read. User asked for a better interface. Model label: Claude Sonnet 5.5.

Changed `components/model/readiness_gui.py`: status chips (`readiness_status_summary`, 5 tests), three grouped button panels, compact per-check rows, shortened labels, red production paragraph replaced by chips. No behaviour of save, bulk accept, approval, rebind or apply changed.

Not verified: the Tk window was not rendered (no tkinter or display in this session); py_compile and the helper tests only. Check it once on Windows. No approval or native acceptance implied.
