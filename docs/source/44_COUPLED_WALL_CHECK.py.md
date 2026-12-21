# 44_COUPLED_WALL_CHECK.py

[`44_COUPLED_WALL_CHECK.py`](../../44_COUPLED_WALL_CHECK.py) is the numbered launcher for the check of the shear
walls with openings and their coupling beams. For each export and lintel model it:

1. reads the spectrum file and checks it with [`coupled_wall.spectrum_config`](components/validation/coupled_wall.py.md);
2. builds the export elastic with the existing builder (shell lintels, or the TBI / Naish beam-plus-hinge candidate);
3. runs ESM and RSA and measures piers, lintels and the degree of coupling with
   [`coupled_wall.run_export`](components/validation/coupled_wall.py.md);
4. writes the report through [`coupled_wall_report.publish`](components/validation/coupled_wall_report.py.md).

`--out` must lie outside every export. Guide: [COUPLED_WALL_CHECK.md](../programs/COUPLED_WALL_CHECK.md).
