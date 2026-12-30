# Common Trial 1 member coverage

[Reader](../../../../validation/20261230_T1_INTERACTION/coverage_check.py) · [Signed checks](../20261230_FVD_T1/members.py.md) · [Layout selection](../../../components/nonlinear_time_history/bar_pack.py.md)

Run this command from the repository using the project Python environment. It creates a new CSV or checks an identical existing copy.

```powershell
python -B -X utf8 docs/validation/20261230_T1_INTERACTION/coverage_check.py ../outputs/T1_INTERACTION/Coverage.csv --outputs ../outputs
```

Omit `--outputs ../outputs` for public reproduction from the indexed reports alone. The reader checks the file digests in `REPORTS/INDEX.csv`. It uses the common linear inventory from `TRIAL1_M0_M6`, device and brace assignments and the prepared register from `FVD_M246`, and the matched modes, sizing and M2 checks from `FVD_T1`. The preparation register describes input availability only. The M2 signed source receipt identifies the completed run.

The optional local check verifies model and configuration hashes, the section schedule, installed bar receipts, each prepared input and its device assignments, the layout-specific linear design and the set of completed receipts. New preparations or completions require a fresh review. The reader performs no structural analysis and writes no controls, model files or worker data.

Each of the three layouts has eight family rows. Linear counts refer to the checks for that family, including 1,778 beam zones and 900 joint directions. Steel plates contribute to the elastic wall check. A blank ratio means no separate value was available. For the M2 Loma Prieta XY interval the screen and comparison columns preserve the highest ratio in each class separately. Locations use storey and object identifiers. Times are seconds from record start when a simultaneous state is available. A missing location or time does not indicate zero demand.

Only M2 has a completed common Trial 1 damped interval in this snapshot. M4 and M6 each have 18 prepared windows out of 19, with Loma Prieta XY absent. The 96-mode force and stroke ratios use nonlinear devices on an elastic frame. They remain separate from nonlinear frame results. The beam zero-residual and column 2.75 comparisons are sensitivities. The 32 physical supports, source wall mesh, full dead plus live gravity benchmark and separate NBC seismic weight remain as recorded. The table does not establish native equivalence or final approval.
