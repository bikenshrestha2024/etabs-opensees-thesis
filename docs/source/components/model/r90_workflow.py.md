# Linear results behind the R90 history runs

[Source](../../../../components/model/r90_workflow.py) · [Test](../../../../tests/test_r90_workflow.py) · [Method, limits and commands](../../../validation/R90_HISTORY_LINKS.md)

Checks that a time history run of the ribbed-brace study belongs to the reviewed static and spectrum results of the same model.

| Function | Use |
|---|---|
| `check_spectrum` | compares model, state, mass, period and base shear of the six spectrum results with the static result, and the force scale of NBC 105:2025 §7.5, printed p. 41 |
| `linear_reference` | reads one matching pair of static and spectrum results. It never mixes two runs |
| `assignments` | counts the steel braces and damper legs of the layout |
| `mesh_counts` | nodes, frames, shells and connectors that the saved results must have. With coupling beams as beam elements each of the 100 beams replaces two wall shells |
| `retained_history` | joins both for a history run |
| `audit` | does this for M0 to M6 and writes `Assigned.csv` and `Scaling.csv` |

The force scale is a rule of the spectrum method. It never changes a ground motion.
