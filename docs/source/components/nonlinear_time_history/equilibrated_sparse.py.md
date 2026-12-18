# Equilibrated Newton tangent solves

[Source](../../../../components/nonlinear_time_history/equilibrated_sparse.py)

`EquilibratedSparse` receives the tangent and right-hand side from the
OpenSeesPy CSR callback. It solves the equivalent system
`D A D y = D b` with pivoted SuperLU and returns `x = D y` to OpenSees.
The scale starts from the diagonal magnitude when available. Twelve
row-balancing iterations apply the same scaling on both sides. The
first-call condition estimates are optional evidence. The original
matrix and right-hand side remain read-only.

The adapter attempts one refinement and keeps it if the original
residual decreases. It checks
`||b - A x||∞ / (||A||∞ ||x||∞ + ||b||∞)`
against `1e-10` before filling the solution buffer. The report callback
receives linear solve and failure events. The linear backward-error
check is independent from OpenSees' nonlinear convergence test.

## Opt-in use

After gravity or at a verified committed replay clock, pass
`linear_solver="PythonSparse"` and
`python_sparse_solver=EquilibratedSparse(on_report=...)` to the shared
Newmark configuration. Pass the same settings during rejected-step
rebuilds so each fresh OpenSees analysis invalidates the old factors.
This preserves the existing constraint handler, numberer, algorithm,
time integrator and nonlinear tolerance. Existing launcher defaults use
their configured native solvers. The installed OpenSeesPy build needs
the PythonSparse linear-system interface and the worker needs SciPy.
On the checked Windows runtime the pilot process used
`MKL_THREADING_LAYER=SEQUENTIAL` before imports.

## Export 5 research evidence

The local 0.02 s Kobe XY check used 32 physical supports and 40 active
Maxwell devices. It accepted two increments at the original
`NormDispIncr = 1e-8` tolerance. The first effective tangent estimate
fell from about `1.46e9` to `3.21e6`. The largest observed normalized
linear backward error was `6.41e-17`. This was a startup comparison.
The 2.50 s failure-window diagnostic and the five-second and full
record gates require their own saved results. The native model,
motion files and per-device or joint results remain in the project
export. These results do not establish ETABS equivalence, stability
through the Kobe record or NBC acceptance.

- OpenSeesPy, *PythonSparse system*, §5.3.10 and SciPy example §5.3.10.2. [Documentation](https://openseespydoc.readthedocs.io/en/latest/src/PythonSparse.html)
- Daniel Ruiz (2001), *A Scaling Algorithm to Equilibrate Both Rows and Columns Norms in Matrices*, RAL-TR-2001-034, §§2 and 5. [Report](https://epubs.stfc.ac.uk/manifestation/271/raltr-2001034.pdf)
- SciPy, *splu*, SuperLU factorization and options. [Documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.linalg.splu.html)
