# Extender stiffness sensitivity

Use the gravity-loaded modal basis, nominal schedule and registered Kobe pair from [the M6 workflow](M6.md). This check uses the saved modes and launches no building analysis.

Run these commands from the repository root with the prepared One_Metre path and the project Python environment.

```powershell
python -B -m tools.kobe_recovery.m6_extender --study <One_Metre> --shared
python -B -m tools.kobe_recovery.m6_extender --study <One_Metre> --shared --check-only
```

`--shared` selects `M6_Edge_Kobe/Load_Path/SharedPair/Sizing` after staging the [shared-node basis](m6_shared_sizing.py.md). The default selects `M6_Edge_Kobe/Sizing`. The shared path checks the gravity receipt, modal demand, case identity, replacement modes and ordered motion hashes. The registered waveforms come from the original motion catalog, whose model and configuration hashes must match. The run refuses to overwrite an existing Sensitivity folder. `--check-only` validates the saved evidence with the report reader.

The workbook supplies the device spring and axial rigidity. The four illustrative alternatives use the remaining clearance after subtracting the clevis–base dimension, 5 m, 4 m and the rigid-extender limit. Two orientations, three coefficient levels and 40 dampers produce 960 rows in `Sensitivity/Extender_Trials.csv`. The report reads the envelopes and hashes from `Sensitivity/Extender.json`. The nonlinear workers retain the original full-chord stiffness. Installed dimensions and connection flexibility remain unverified.
