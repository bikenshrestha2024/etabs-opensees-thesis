# build_concrete_parameter_register.py — source documentation

**Python source:** [tools/build_concrete_parameter_register.py](../../../tools/build_concrete_parameter_register.py)
**Outputs:** [LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md](../../../LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md) and `.csv`

## What it does
Writes one row per nonlinear concrete value used by the frame and wall models (14 rows, C01 to C14). Code-held numbers are read from the live modules and Material_Catalog cards, so the register cannot drift from them. Source, "what was read" and status text is authored in the tool and states honestly which parts of each source were actually read.

## Use
`python tools/build_concrete_parameter_register.py` regenerates; `--check` returns non-zero if the files are stale. `tests/test_concrete_parameter_register.py` runs the check, requires every cited L-number to exist in the master index, rejects any claim of EXPERIMENT_VALIDATED, CODE_ACCEPTED or ETABS_OPENSEES_MATCHED, and pins the installed OpenSees Concrete04 behaviour beyond the crushing strain.

## Limits
A register row records evidence for a number; it is not calibration or acceptance. fib Model Code 2020 and EN 1992-1-1:2023 were checked for existence only. Related: [column confinement option guide](../components/sections/column_confinement_option.py.md).

[Module documentation index](../00_SOURCE_GUIDE_INDEX.md)
