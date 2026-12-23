# PARDISO solver for the nonlinear building runs

[Source](../../../../components/nonlinear_time_history/pardiso_system.py) · [Tests](../../tests/test_pardiso_system.py.md) · [Speed and accuracy study](../../../validation/20261223_NLTHA_SPEED/README.md) · [Runner](damped_outrigger.py.md)

Solves the linear equations of each Newton iteration with Intel oneMKL PARDISO. OpenSees still builds the model, takes the step and decides whether the step has converged, so the accepted tolerance does not depend on this solver.

- **When it is used.** `NONLINEAR_RC` runs pick it when oneMKL is installed in the Python environment. Otherwise they use UmfPack. The run configuration records which one was used.
- **Gravity.** The gravity stage keeps UmfPack.
- **Factor reuse.** The matrix is factored again only when OpenSees reports changed coefficients. An unchanged matrix reuses the last factor.
- **Threads.** Two threads through the TBB layer. OpenSeesPy already loads an Intel OpenMP library, and a second copy in the same process is unsafe.
- **Failure.** A PARDISO error code is returned to OpenSees as a failed solution. The step is then rejected and retried by the normal recovery.

A faster solver does not make a rejected step converge. It only shortens each iteration.
