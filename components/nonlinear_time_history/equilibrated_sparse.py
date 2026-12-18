"""Equilibrate the tangent while solving the original OpenSees equations.

[REF docs/source/components/nonlinear_time_history/equilibrated_sparse.py.md]
"""

import time

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import LinearOperator, onenormest, splu


class EquilibratedSparse:
    """OpenSeesPy CSR solver using DAD y = Db and returning x = Dy.

    [REF docs/source/components/nonlinear_time_history/equilibrated_sparse.py.md]
    """

    def __init__(self, on_report=None, *, estimate_first=True):
        self.on_report = on_report
        self.estimate_first = estimate_first
        self.calls = 0
        self.maximum_backward_error = 0.
        self.invalidate()

    def invalidate(self):
        """Release the factorization when OpenSees recreates its analysis.

        [REF docs/source/components/nonlinear_time_history/equilibrated_sparse.py.md]
        """
        self._matrix = self._scale = self._factorization = self._norm = None

    def _report(self, **row):
        if self.on_report is not None:
            self.on_report(row)

    def _factor(self, matrix):
        magnitudes = abs(matrix)
        rows = np.asarray(magnitudes.sum(axis=1)).ravel()
        diagonal = np.abs(matrix.diagonal())
        if not np.all(np.isfinite(rows)) or np.any(rows <= 0):
            raise ValueError("A tangent row is zero or nonfinite.")
        scale = 1. / np.sqrt(np.where(diagonal > 0, diagonal, rows))
        for _ in range(12):
            balanced_rows = scale * (magnitudes @ scale)
            if not np.all(np.isfinite(balanced_rows)) or np.any(balanced_rows <= 0):
                raise ValueError("A scaled tangent row is zero or nonfinite.")
            scale /= np.sqrt(balanced_rows)
        scaled = matrix.multiply(scale[:, None]).multiply(scale)
        factor = splu(scaled.tocsc(), options={"Equil": False})
        self._matrix, self._scale = matrix, scale
        self._factorization, self._norm = factor, float(rows.max())
        if self.estimate_first and self.calls == 1 and self.on_report is not None:
            self._report(event="first_tangent_condition",
                         unscaled_1norm_estimate=self._estimate(matrix),
                         equilibrated_1norm_estimate=self._estimate(scaled, factor))

    def _estimate(self, matrix, factor=None):
        try:
            if factor is None:
                factor = splu(matrix.tocsc(), options={"Equil": False})
            inverse = LinearOperator(
                matrix.shape, matvec=factor.solve,
                rmatvec=lambda rhs: factor.solve(rhs, trans="T"), dtype=np.float64,
            )
            estimate = float(sparse.linalg.norm(matrix, 1) * onenormest(inverse))
            return estimate if np.isfinite(estimate) else None
        except (ValueError, RuntimeError, FloatingPointError):
            # An estimate is optional evidence and may fail on the raw matrix.
            return None

    def _solve(self, rhs):
        return self._scale * self._factorization.solve(self._scale * rhs)

    def solve(self, *, index_ptr, indices, values, rhs, x, num_eqn, nnz, matrix_status,
              storage_scheme):
        """Fill the OpenSees solution buffer after checking the original residual.

        [REF docs/source/components/nonlinear_time_history/equilibrated_sparse.py.md]
        """
        started = time.perf_counter()
        self.calls += 1
        try:
            if storage_scheme != "CSR":
                raise ValueError("Equilibrated PythonSparse requires a CSR matrix.")
            if self._factorization is None or matrix_status != "UNCHANGED":
                matrix = sparse.csr_matrix(
                    (np.frombuffer(values, np.float64, nnz).copy(),
                     np.frombuffer(indices, np.int32, nnz).copy(),
                     np.frombuffer(index_ptr, np.int32, num_eqn + 1).copy()),
                    shape=(num_eqn, num_eqn),
                )
                matrix.sum_duplicates()
                matrix.eliminate_zeros()
                self._factor(matrix)
            b = np.frombuffer(rhs, np.float64, num_eqn)
            correction = self._solve(b)
            residual = b - self._matrix @ correction
            residual_inf = float(np.linalg.norm(residual, np.inf))
            refined = correction + self._solve(residual)
            refined_inf = float(np.linalg.norm(b - self._matrix @ refined, np.inf))
            if refined_inf < residual_inf:
                correction, residual_inf = refined, refined_inf
            rhs_inf = float(np.linalg.norm(b, np.inf))
            denominator = self._norm * float(np.linalg.norm(correction, np.inf)) + rhs_inf
            backward_error = residual_inf / denominator if denominator else residual_inf
            if (not np.all(np.isfinite(correction)) or not np.isfinite(denominator)
                    or not np.isfinite(backward_error) or backward_error > 1e-10):
                raise ValueError("The original-system backward error exceeds 1e-10.")
            np.frombuffer(x, np.float64, num_eqn)[:] = correction
        except (ValueError, RuntimeError, FloatingPointError) as exc:
            self.invalidate()
            self._report(event="linear_failure", call=self.calls, reason=str(exc))
            return -1
        self.maximum_backward_error = max(self.maximum_backward_error, backward_error)
        self._report(event="linear_solve", call=self.calls, equations=num_eqn,
                     nonzeros_assembled=nnz, matrix_status=matrix_status, residual_inf=residual_inf,
                     rhs_inf=rhs_inf, backward_error=backward_error, wall_s=time.perf_counter() - started)
        return 0
