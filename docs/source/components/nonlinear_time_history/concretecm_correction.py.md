# Correction of the OpenSees wall concrete

[Source](../../../../components/nonlinear_time_history/concretecm_correction.py) · [Tests](../../tests/test_concretecm_correction.py.md) · [Evidence](../../../validation/20261224_WALL_CONCRETE/README.md) · [Proposed source change](../../../../tools/kobe_recovery/concretecm_candidate/check_rule12.py.md) · [Runner](building_exploratory.py.md)

The nonlinear walls use the OpenSees material `ConcreteCM` (Chang and Mander 1994). Version 3.8.0 has two programming errors in it. Both appear when the strain reverses, and either can give stresses far above the strength of the concrete.

| Name | What goes wrong | Source change |
|---|---|---|
| `RULE_12_END_POINT` | One branch computes the end point of the curve but reads two other fields that were never set. The result depends on what was left in memory. | `fca=fc; Eta=Et;` after lines 821 and 3330 |
| `ONE_CURVE_CHOICE` | When no smooth curve joins two points, the material uses a straight line. It makes that choice twice, and rounding can turn the second answer around. It then uses a curve with a negative exponent, which has no limit near the reversal. | `if (R<0.0) A=1.0e300;` at the end of `RAf` |

No formula, parameter or rule of the published model is changed.

## What the module does

`prepare(ops)` runs before the model is built.

1. It reads the SHA-256 of the OpenSees library in use.
2. For the registered Windows library it replaces 79 and 137 bytes of machine code **in the memory of this process**. It first checks that both places hold exactly the expected code. The file on disk is never written.
3. It replays six short strain paths and compares them with the corrected source.
4. Another library is accepted only if its concrete already passes these six paths. If not, the run stops.

`building_exploratory` calls it for every run with nonlinear walls, so the command line, the GUI and both OpenSees Studios use it. The result is saved as `wall_concrete_library` in `ASSUMPTIONS_NOT_DESIGN.json` and in the run summary.

To repeat an older run, set `"concretecm_correction": "OFF"` in the run configuration. The original code is then put back and the evidence says so.

## Limits

- The Tcl program `OpenSees.exe` and the small wall probes are not corrected.
- A new OpenSees build needs new addresses, or the source change itself.
- The correction removes two errors. It does not validate the concrete parameters or approve a design.
