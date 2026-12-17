# Analysis sequence

[Source](../../../../components/model/analysis_sequence.py)

The run order for one converted export, with what each stage needs and what is already
saved. It reads folders only and creates nothing.

| # | Stage | Needs (blocks if no saved run) | Recommended first | Purpose |
| --- | --- | --- | --- | --- |
| 1 | Gravity (100% DL + 100% LL) | — | — | Load path, 32 physical supports, joint reactions |
| 2 | Modal | Gravity | — | Periods, mass participation of at least 90% |
| 3 | Equivalent static (NBC 105:2025) | Modal | — | Base shear and storey forces |
| 4 | Response spectrum (NBC 105:2025) | Modal | ESM | Modal combination, scaling to the static base shear |
| 5 | Linear time history | Modal | MRSM | Cross-check of the paired records |
| 6 | Nonlinear time history | Gravity, Modal | Linear time history | Paired XY/YX records, P-Delta, reviewed wall/frame/damper models |

The order follows `00_READ_FIRST_RUN_ORDER.md` and the canonical run-order review.
Linear time history is a cross-check and never blocks the nonlinear run. A stage is
**Blocked** only when a required earlier stage has no saved run, **Ready** when its
requirements are saved, and **Saved run** when its stage folder (`02_GRAVITY`,
`04_MODAL`, `03_ESM`, `05_MRSM`, `06_LINEAR_TIME_HISTORY`, `07_NONLINEAR_TIME_HISTORY`,
or legacy aliases) holds run content. Sidecars (`*.processing.json`), logs and hidden
files do not count. This is not a solver pass, not matched-identity evidence and not
acceptance: each stage's own form checks the model hashes. The model setup line shows the
saved outrigger layout and wall-set modes. See [wall sets](wall_sets.py.md) and
[outrigger layouts](outrigger_layout.py.md).
