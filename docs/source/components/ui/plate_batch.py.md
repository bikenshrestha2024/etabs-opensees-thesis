# Plate comparison runs

[Code](../../../../components/ui/plate_batch.py) · [Window](plate_comparison.py.md) · [Tests](../../../../tests/test_plate_comparison.py) · [Review 40](../../../validation/20261229_REVIEW40/README.md)

Runs the elastic checks of three M5 buildings one after another: initial stiffness, load combinations, Rayleigh period, ESM drift and MRSM. The buildings differ only in the steel plate of the walls: 55 mm in storeys 1 to 5, 55 mm in all storeys, and 36 mm in all storeys.

- The scripts and receipts of each building are fixed by SHA-256. A changed file stops the run.
- `Batch.lock` lets one batch run at a time. A file named `Pause` stops it after the present model.
- The run has the lowest Windows priority and never touches the queue of the nonlinear runs.
- `snapshot` only reads finished results. Without the local study folder the published tables are shown.
