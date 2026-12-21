# 45_STRESS_CHANGE.py

[`45_STRESS_CHANGE.py`](../../45_STRESS_CHANGE.py) is the numbered launcher for the stress-change check. For each
export it:

1. builds the first-order model on the 32 physical supports and solves full gravity, the ESM basis and (unless
   `--esm-only`) the MRSM basis with [`stress_change.run_export`](components/validation/stress_change.py.md);
2. saves the run to `out/runs/<export name>` (`Stress_Change_Run.json`, `Stress_Change_States.npz`);
3. compares every later export with the first, node by node and element by element (`compare_runs`);
4. writes the report through [`stress_change_report.publish`](components/validation/stress_change_report.py.md).

`--runs` compares saved runs without solving. `--out` must lie outside every export. Guide:
[STRESS_CHANGE.md](../programs/STRESS_CHANGE.md).
