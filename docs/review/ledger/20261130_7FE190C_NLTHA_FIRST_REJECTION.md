# Transient first rejection preservation

Baseline `7fe190c085a3d74983944d8ebbbb1bb344d3d962`. The saved native Kobe XY log first recorded a rejected Newton attempt starting at 2.575 s with a 0.005 s increment. The rolling failure report retained a later failure instead. The shared interval code removed the previous snapshot after recovery and could replace it on the next rejection.

Both active building drivers now request a separate first rejected interval archive per orientation. The archive includes the pre-attempt clock and increment, retry depth, solver result and observed response snapshot. Its location is recorded with the case diagnostics. An existing archive remains intact. No extra solver query is needed because the new file records the same full-domain response screen already gathered on the first rejection.

Two deterministic regressions initially failed and then passed. They exercise recovery followed by another rejection and a terminal nonfinite response when an older archive exists. The focused recovery, transition and direct-run test set passed 54 tests and 36 subtests in Windows Python 3.12. A separate OpenSeesPy 3.8.0 Steel01 spring witness deliberately induced two native Newton rejections, then reached 0.020 s through three accepted increments. The archive retained the first rejection at a 0.020 s proposed increment. The later rejection had a 0.010 s proposed increment. The legacy rolling file was removed after recovery in this control.

The component witness verifies diagnostic retention following genuine solver rejection. It supplies no building calibration or full-record convergence evidence. The 32 physical supports, 44 wall mesh points, full gravity comparison, separate NBC 105:2025 Table 5-1 weight and transient solver settings are preserved.
