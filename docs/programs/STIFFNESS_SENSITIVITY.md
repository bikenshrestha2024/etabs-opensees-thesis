# 40 — Stiffness modifier sensitivity

Shows how the building's response depends on the effective stiffness assumed for walls, columns, beams and slabs,
or on your own variants for coupling beams, wall sets or FVD links. For each variant it reports:

* the change in the first periods;
* peak storey drift and roof displacement;
* the storey stiffness profile;
* how the base shear splits between element families (walls, columns, slabs, links).

**Diagnostic only, not engineering acceptance.** Method, sources and limits:
[module note](../source/components/validation/stiffness_sensitivity.py.md).

## Main building

```powershell
python 40_STIFFNESS_SENSITIVITY.py --export 'D:\Thesis\Saved export'
python 40_STIFFNESS_SENSITIVITY.py --export 'D:\Thesis\Saved export' --limit-state SLS
python 40_STIFFNESS_SENSITIVITY.py --export 'D:\Thesis\Saved export' --variants my_variants.json --groups groups.json
```

Without `--variants`, the defaults move one group at a time to the NBC 105:2025 Table 3-1 values (walls, columns,
beams) and the IS 16700:2023 Table 5 slab values. At ULS an extra ALL_SLS case sets all four groups to serviceability.
Variants equal to the as-built model are skipped. Nonlinear mode (`--mode nonlinear`) needs a variants file, for
example FVD `K` or `C` by element tag.

The model is built unloaded with the same `build_complete_model` as the other analyses (32 physical supports; the
44 shear-wall mesh points stay shell nodes). Existing load patterns are removed, and a reference lateral load of
1% of the master-node seismic weight, distributed as m·h, is applied alone in X and in Y. It compares variants and is
not the NBC design load.

Results go to `09_SOFTWARE_DIAGNOSTICS/RUNS/UNLOADED/STIFFNESS_SENSITIVITY/<run>/02_RESULTS/` unless `--out` is given.
`--modes 0` skips the eigen step; `--solver` passes a native solver name to `solve_eigen`.

## Outputs

| File | Content |
|---|---|
| `Stiffness_Sensitivity.docx` | Word report: variants with sources, change table, figure, base-shear shares |
| `Stiffness_Sensitivity.xlsx` | Excel: every table below |
| `Stiffness_Sensitivity.png` | Change in T1 per variant and drift profiles in X and Y |
| `Sensitivity_Summary.csv` | Periods, drift and roof change, base-shear share per family, per case |
| `Variants.csv`, `Storey_Response.csv`, `Unsupported_Elements.csv` | Changes applied, storey responses, elements that could not take a change |
| `Stiffness_Sensitivity.json` | Full result |

Shell variants keep the as-built ShellMITC4 drilling stiffness. In the repository test they were within 1.2% of a
rebuilt model; frame variants are exact.
