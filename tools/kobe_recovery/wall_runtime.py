"""Run one isolated Windows research process with reviewed artifact hashes.

[REF wall_runtime.py.md] Never changes a package or overwrites an installed solver.
"""

import argparse
import hashlib
import os
import runpy
import sys
from pathlib import Path

from .wall_source import REVISION

MODULES = (
    "m6_joint_reform",
    "m6_joint_inertia",
    "m6_joint_equilibrium",
    "layout_native",
    "wall_replay",
    "sequence_probe",
    "core_probe",
    "opening_reversal",
    "damped_cut",
    "interface_cut",
    "tower_steps",
    "joint_condition",
    "nodal_phases",
)
KEY = "openseespywin.opensees"


def sha(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def verify(root, pyd, omp):
    root = root.resolve(strict=True)
    binary = root / "bin" / "opensees.pyd"
    library = root / "bin" / "libiomp5md.dll"
    if (root / "REVISION").read_text(encoding="ascii").strip() != REVISION or any(
        path.resolve() != path or sha(path) != digest.lower()
        for path, digest in ((binary, pyd), (library, omp))
    ):
        raise ValueError("Unexpected research binary, DLL or revision")
    return binary


def identity():
    """State is process-local. No environment variable can turn on the new solver."""
    return getattr(sys.modules.get(KEY), "_kobe_build", None)


def activate(root, pyd, omp):
    import ctypes
    import importlib.util

    if (
        sys.platform != "win32"
        or sys.version_info[:2] != (3, 12)
        or any(
            k in sys.modules
            for k in (KEY, "openseespy.opensees", "opensees", "openseespywin")
        )
    ):
        raise RuntimeError("Start a fresh Windows Python 3.12 process")
    if os.environ.get("KMP_DUPLICATE_LIB_OK", "").upper() in {"1", "TRUE", "YES"}:
        raise RuntimeError("Duplicate OpenMP bypass is unsafe for research runs")
    # Keep NumPy's MKL runtime sequential when OpenSees owns Intel OpenMP.
    if "numpy" in sys.modules:
        raise RuntimeError("Activate the research runtime before importing NumPy")
    os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
    binary = verify(root, pyd, omp)
    with os.add_dll_directory(str(binary.parent)):
        library = ctypes.WinDLL(str(binary.with_name("libiomp5md.dll")))
        spec = importlib.util.spec_from_file_location(KEY, binary)
        native = importlib.util.module_from_spec(spec)
        sys.modules[KEY] = native
        spec.loader.exec_module(native)
        import openseespy.opensees as op
    if (
        op.version() != "3.8.0"
        or op.analyze is not native.analyze
        or Path(native.__file__).resolve() != binary
    ):
        raise RuntimeError("Unexpected OpenSees runtime")
    native._kobe_omp = library
    native._kobe_build = {
        "upstream": REVISION,
        "pyd_sha256": pyd.lower(),
        "omp_sha256": omp.lower(),
    }
    print("Research runtime", identity(), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("pyd_sha256")
    parser.add_argument("omp_sha256")
    parser.add_argument("module", choices=MODULES)
    parser.add_argument("args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    activate(args.root, args.pyd_sha256, args.omp_sha256)
    sys.argv = [args.module, *args.args]
    runpy.run_module(f"tools.kobe_recovery.{args.module}", run_name="__main__")


if __name__ == "__main__":
    main()
