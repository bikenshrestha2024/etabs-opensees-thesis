"""Direct solution of the building equations with Intel oneMKL PARDISO on several cores.

[REF docs/source/components/nonlinear_time_history/pardiso_system.py.md]

OpenSees keeps the model, the step and the convergence test. This class only solves the linear equations it is
handed through ``system("PythonSparse", ...)``.
"""
from __future__ import annotations

import ctypes
from functools import lru_cache
from pathlib import Path
import sys

import numpy as np


@lru_cache(None)
def library():
    """The installed oneMKL runtime, or None. [REF docs/source/components/nonlinear_time_history/pardiso_system.py.md]"""
    if sys.platform != "win32":
        return None
    folder = Path(sys.prefix) / "Library" / "bin"
    try:
        # TBB threads. OpenSeesPy already holds an Intel OpenMP copy and a second one in the process is unsafe.
        for name in ("tbb12.dll", "mkl_core.3.dll", "mkl_tbb_thread.3.dll"):
            ctypes.CDLL(str(folder / name))
        found = ctypes.CDLL(str(folder / "mkl_rt.3.dll"))
        found.MKL_Set_Threading_Layer(4)
        found.pardiso, found.MKL_Set_Num_Threads_Local
    except (OSError, AttributeError):
        return None
    return found


class Pardiso:
    """Factor when the coefficients change and reuse the factor otherwise.

    [REF docs/source/components/nonlinear_time_history/pardiso_system.py.md]
    """

    def __init__(self, threads=2):
        self.n, self.mkl, self.threads = 0, library(), int(threads)
        if self.mkl is None:
            raise RuntimeError("oneMKL is not installed in this Python environment.")
        self.handle = np.zeros(64, np.int64)
        self.iparm = np.zeros(64, np.int32)
        # oneMKL iparm, zero-based index: 1 nested dissection, 7 two refinement steps, 9 pivot shift 1e-13,
        # 10 scaling and 12 matching for nonsymmetric matrices, 34 zero-based arrays.
        for index, value in ((0, 1), (1, 2), (7, 2), (9, 13), (10, 1), (12, 1), (34, 1)):
            self.iparm[index] = value
        self.factors = self.solves = 0

    def _call(self, phase, values, rhs, x):
        integer = lambda value: ctypes.byref(ctypes.c_int(value))
        pointer = lambda array: array.ctypes.data_as(ctypes.c_void_p)
        error, previous = ctypes.c_int(0), self.mkl.MKL_Set_Num_Threads_Local(self.threads)
        try:
            self.mkl.pardiso(pointer(self.handle), integer(1), integer(1), integer(11), integer(phase), integer(self.n),
                             pointer(values), pointer(self.rows), pointer(self.columns), None, integer(1),
                             pointer(self.iparm), integer(0), pointer(rhs), pointer(x), ctypes.byref(error))
        finally:
            self.mkl.MKL_Set_Num_Threads_Local(previous)
        return error.value

    def solve(self, *, index_ptr, indices, values, rhs, x, num_eqn, nnz, matrix_status, **_):
        """Called by OpenSees for each solution. Zero means success.

        [REF docs/source/components/nonlinear_time_history/pardiso_system.py.md]
        """
        a = np.frombuffer(values, np.float64, nnz)
        b, out = np.frombuffer(rhs, np.float64, num_eqn), np.frombuffer(x, np.float64, num_eqn)
        if matrix_status == "STRUCTURE_CHANGED" or not self.n:
            self.close()
            self.n = num_eqn
            self.rows = np.frombuffer(index_ptr, np.int32, num_eqn + 1).copy()
            self.columns = np.frombuffer(indices, np.int32, nnz).copy()
            code = self._call(12, a, b, out)
        elif matrix_status == "COEFFICIENTS_CHANGED":
            code = self._call(22, a, b, out)
        else:
            code = 0
        self.factors += matrix_status != "UNCHANGED"
        code = code or self._call(33, a, b, out)
        self.solves += 1
        return code if not code else -abs(code)

    def close(self):
        """Release the factor. [REF docs/source/components/nonlinear_time_history/pardiso_system.py.md]"""
        if self.n:
            empty = np.zeros(1)
            self._call(-1, empty, empty, empty)
            self.handle[:], self.n = 0, 0

    __del__ = close


def use(ops, threads=2):
    """Make PARDISO the equation solver of the current analysis and return it.

    [REF docs/source/components/nonlinear_time_history/pardiso_system.py.md]
    """
    solver = Pardiso(threads)
    ops.system("PythonSparse", {"solver": solver, "scheme": "CSR"})
    return solver
