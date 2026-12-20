# Beam 776 and column 139/138 end offsets

Run [m6_offset_trial.py](m6_offset_trial.py) in a **separate Python process** with OpenSeesPy and an unused output path. Each variant creates and wipes its own native domain. If `$homeM6` is the private M6 study directory, use

```powershell
python -B tools/kobe_recovery/m6_offset_trial.py "$homeM6/XY_02" "$homeM6/Load_Path/Offset.json"
```

The trial isolates the sensitivity of vertical displacement at node 10730. Six beam segments connect 233 to 237. Column 139 connects 137 to 237 and column 138 connects 237 to 337. All six degrees of freedom are fixed at the three **artificial cuts** 233, 137 and 337. These are isolated boundaries in an elastic screening model. The building's foundation remains unchanged.

The [elastic section compiler](../../components/model/elastic_conversion_settings.py) uses the saved frame axes, stiffnesses and inertias, native shear areas and stiffness modifiers. All four trials use three-point Lobatto elastic force-based members and first-order 3D transformations. Only selected outer segments receive source offsets. The compiler scales area and torsional inertia to preserve axial and torsional flexibility over the full length. See the [rigid zone method](../../docs/source/components/model/elastic_conversion_settings.py.md).

Each case applies the same consistent nodal forces and end couples, derived from the three members' gross self-weight and the Wall pattern on 776. The script checks vertical contributions against the saved per-member ledger. It checks joint equilibrium from member end forces and transports reactions and loads to the global origin for six-component closure. The absolute tolerance per component is 1e-7 kN or kN·m. Reactions and member actions use global FX, FY, FZ, MX, MY, MZ. Displacements use metres and radians except explicitly labelled millimetres.

Compare `runs.centerline`, `beam_only`, `columns_only` and `combined`. The signed percentage is relative to centerline UZ. A negative change in a downward displacement means less downward movement. The trial omits slab and diaphragm restraint, adjacent walls and frames, live load, material nonlinearity and earthquake effects. It cannot establish the cause of rejected increments, validate the building against ETABS or replace either gravity benchmark or seismic preload.

Run [the regression tests](../../tests/test_m6_offset_trial.py) using `python -B -m unittest discover -s tests -p test_m6_offset_trial.py -v`.
