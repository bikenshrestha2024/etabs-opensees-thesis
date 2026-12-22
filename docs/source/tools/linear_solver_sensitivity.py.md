# `tools/linear_solver_sensitivity.py`

Measures how much the elastic gravity and lateral results of one saved export depend on the displacement tolerance and
on the number of load steps. The export is only read.

## Run it

From the repository root (V156: about 2 min with three cases at a time; the 1 m mesh about 6 min):

```sh
python tools/linear_solver_sensitivity.py Saved_Project_V156 ../sensitivity/V156_solver.csv
```

`--jobs 1` solves one case at a time on a small computer (about 1.5 GB of memory per case for V156).

## What it does

Each case builds the ULS elastic model with the 32 physical supports, solves the seismic-weight gravity state (NBC
105:2025 Table 5-1, p. 30), then a lateral probe of 10 % of the active seismic mass times g in X. All cases use
`ELASTIC_SOLVER` of [solver_stack.py](../components/gravity/solver_stack.py.md) and the `NormDispIncr` test. Displacements
and element end forces are compared with the reference case (20 load steps, 1e-12 m); errors are relative to the largest
value. Cases: 1e-4, 1e-6, 1e-8 and 1e-10 m with 5 steps, and 1, 2, 10 and 20 steps with 1e-8 m.

The result says how accurate the solver is. It does not say how accurate the model is.

Results: [linear solver speed and tolerance](../../validation/20261222_LINEAR_SOLVER_SPEED_AND_TOLERANCE.md).

[Source module index](../00_SOURCE_GUIDE_INDEX.md)
