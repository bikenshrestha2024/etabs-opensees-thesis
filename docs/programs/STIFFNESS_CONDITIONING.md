# 38 — Stiffness conditioning (ill-conditioning check)

Checks the stiffness matrix of an assembled OpenSees model and reports what makes it ill-conditioned:
zero or negative diagonals, stiffness contrast per DOF type, raw and scaled condition numbers, digits at
risk, and the nodes that control the weakest direction. **Diagnostic only, not engineering acceptance.**
Method, sources and limits: [module note](../source/components/validation/stiffness_conditioning.py.md).

## Main building (from an assembled export)

```powershell
python 38_STIFFNESS_CONDITIONING.py --export 'D:\Thesis\Saved export'
python 38_STIFFNESS_CONDITIONING.py --export 'D:\Thesis\Saved export' --preload
python 38_STIFFNESS_CONDITIONING.py --export 'D:\Thesis\Saved export' --mode nonlinear --research-profile LITERATURE_BUILDING_NL_V161
```

The model is built with the same `build_complete_model` as gravity and modal analysis (32 physical supports;
the 44 shear-wall mesh points stay shell nodes). Without `--preload` the tangent is unloaded; with it, the tangent
is taken after the builder's gravity preload. Results go to a new
`09_SOFTWARE_DIAGNOSTICS/RUNS/<UNLOADED|PRELOADED>/STIFFNESS_CONDITIONING/<run>/02_RESULTS/` folder unless `--out`
is given.

## Any other domain (M6 cuts, sub-assemblies)

Save the matrix from the domain with `save_matrix` (see the module note), then:

```powershell
python 38_STIFFNESS_CONDITIONING.py --matrix K_storey13.npz --out 'D:\Thesis\Conditioning\storey13'
```

## Outputs

| File | Content |
|---|---|
| `Stiffness_Conditioning.docx` | Word report: summary, figure, controlling nodes, read-first note |
| `Stiffness_Conditioning.xlsx` | Excel: summary, diagonal contrast, nonpositive diagonals, extreme directions |
| `Diagonal_Contrast.png` | log10 of the diagonal contrast per DOF type, labelled with the softest node |
| `*.csv`, `Stiffness_Conditioning.json` | Same tables and the full result for checking |

Systems above 2,500 equations use the sparse route and need scipy (`--dense-limit` changes the switch point).
Without openpyxl or python-docx the Excel or Word file is skipped and the launcher says so.
