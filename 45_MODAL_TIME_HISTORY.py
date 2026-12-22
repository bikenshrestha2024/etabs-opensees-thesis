"""Modal time history of the elastic building for all eight matched ground-motion pairs (NBC 105:2025 chapter 8).

Workflow ID: modal_time_history
Reads the two modal unit-response files of a finished response spectrum run and solves every registered pair in both
orientations by exact modal superposition. It writes the component, member, support and storey demands of every case and the
suite statistic of 8.1.3, in the same tables as gravity, ESM and MRSM. Elastic: no yielding, damper or uplift; not acceptance.
[REF docs/programs/MODAL_TIME_HISTORY.md]
"""

from components.linear_time_history.modal_history import main

if __name__ == "__main__":
    raise SystemExit(main())
