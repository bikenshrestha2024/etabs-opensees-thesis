# 42_STIFFNESS_CHANGE.py

[`42_STIFFNESS_CHANGE.py`](../../42_STIFFNESS_CHANGE.py) is the numbered launcher for the stiffness change during
completed time histories. It searches `--results` for the base-shear/roof and device force-stroke files of both
time-history routes. It then runs [`stiffness_history.run`](components/validation/stiffness_history.py.md) and writes
the outputs of [`stiffness_history_report.publish`](components/validation/stiffness_history_report.py.md) to
`--out`. `--out` must be outside `--results`, so the run's evidence folder is not changed. Guide:
[STIFFNESS_CHANGE.md](../programs/STIFFNESS_CHANGE.md).
