# coupled_wall_report.py — tables, figure, Excel and Word for the coupled-wall check

[`coupled_wall_report.py`](../../../../components/validation/coupled_wall_report.py) turns the results of
[`coupled_wall.run_export`](coupled_wall.py.md) into files for review.

* `tables(result)`: summary per run and direction (base shear ESM and RSA, force scale, modal mass, DC at the base
  and maximum, wall shear and overturning shares, count of lintels needing diagonals, maximum τ, maximum
  plastic/a), degree of coupling per level, pier forces, coupling beams, modes, and each lintel model against
  `SHELL`. A run whose modal mass is below 90 % gets `; MODAL_MASS_BELOW_90_PERCENT` in its status.
* `publish(result, folder)`: `Coupled_Wall_Check.json`, `Summary.csv`, `Degree_Of_Coupling.csv`,
  `Pier_Forces.csv`, `Coupling_Beams.csv`, `Lintel_Model_Comparison.csv`, `Modes.csv`, `Coupled_Wall_Check.png`,
  `Coupled_Wall_Check.xlsx` (Inputs, every table, Read first) and `Coupled_Wall_Check.docx`.

The figure has three panels: DC against height (ESM X), the walls' overturning moment against the applied overturning moment, and the design shear of
the first spandrel against height with the §5.5.2(a) trigger shear. Every file states that it is an elastic,
earthquake-only screen and not acceptance.
