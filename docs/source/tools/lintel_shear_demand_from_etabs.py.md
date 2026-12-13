# lintel_shear_demand_from_etabs.py — Lintel shear envelope and diagonal trigger from ETABS spandrel forces

**Python source:** [tools/lintel_shear_demand_from_etabs.py](../../../tools/lintel_shear_demand_from_etabs.py)
**Current Git blob SHA:** 565591fa7fdec8e726f5f3c80fd97ebd6cf93bf9
**Review status:** Source content was inspected for these specific behaviors. Run on the user's Storey_13_Spandrel_Forces.xlsx; physical validation not executed.

## Extraction and use

The tool requires V2 in kN and keeps the largest absolute shear at either end among Combination rows for each story and spandrel. It records the workbook digest and the governing combination. Use `--model-data PATH --expect-outrigger-storey N` together to record and check the assembled case and SHA-256 for hinge sizing. Without those options the output supports inspection only. Keep source and output paths distinct.

The reported `combination_stress_mpa` and `n_combination_above_threshold` describe the mixed envelope. The load factors require independent verification. `tau_ve_mpa`, `diagonals_required` and `n_above_trigger` are null because the combinations do not isolate earthquake stress. Historical counts such as 84 of 100 are combination comparisons only.

## Proposed schedule

The [NBC 105:2025 Annex A §5.5 check](../components/sections/lintel_diagonal_design.py.md) supplies the area equation and bar minima. The scheduling heuristic uses even counts through 16 and D16–D32, which are choices for this candidate. It assumes a 33° angle and Fe500 unless overridden. The assumed 55.8 MPa concrete strength requires project verification. Review the fit, both diagonal groups, confinement and anchorage against drawings. The tool never verifies installed reinforcement.
