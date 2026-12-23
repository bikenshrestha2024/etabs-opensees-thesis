"""Correct two programming errors in the OpenSees wall concrete, ConcreteCM, for the running process.

[REF docs/source/components/nonlinear_time_history/concretecm_correction.py.md]
[REF OpenSees SRC/material/uniaxial/ConcreteCM.cpp, commit 04ed155cffe8fa22735cbef1347c7566e05594c3]
[REF Chang & Mander 1994, NCEER-94-0006]

The library file is not changed. Only the copy that Windows has loaded for this process is, and only when the file is
the registered one and the code to be replaced is exactly the expected code.
"""
from __future__ import annotations

import ctypes
import hashlib
import math
from pathlib import Path
import sys

SOURCE = "OpenSees SRC/material/uniaxial/ConcreteCM.cpp, commit 04ed155cffe8fa22735cbef1347c7566e05594c3"
LIBRARY_SHA256 = "6489088a018c13ee72b2c4f15d80c36b9b1fa35dec872b371da6ecf11c652900"
MODES = ("REQUIRED", "OFF")

# "address" counts from where the library is loaded. "before" is the compiler's code, "after" the corrected code.
CORRECTIONS = (
    dict(name="RULE_12_END_POINT", source_change="after lines 821 and 3330: fca=fc; Eta=Et;", address=0xB345F2,
         before=bytes.fromhex(
            "f20f108b30010000f20f118b10030000f20f109338010000f20f119328030000f20f105b30f20f119b40030000f20f10ab68010000f2"
            "0f11ab580300000f1083e00300000f11442428f20f116c2420"),
         after=bytes.fromhex(
            "0f1083d00300000f1183e00300000f114424280f108b300100000f138b10030000f20f1093380100000f139328030000f20f105b300f"
            "139b40030000488b8368010000488983580300004889442420")),
    dict(name="ONE_CURVE_CHOICE", source_change="end of RAf, after line 4068: if (R<0.0) A=1.0e300;", address=0xB2F037,
         before=bytes.fromhex(
            "0f57c9660f2ec17a027449f20f10156e610901660f2fc2773bf20f100d68610901660f2fc8772d66410f2ef87a027424f20f5ef0660f"
            "2ff2f20f11b3b80300007706660f2fce761d48b89c7500883ce4377eeb0a48b859f3f8c21f6ea501488983b80300000f287424400f28"
            "7c2430440f284424204883c4505bc3cccccccccccccccccccccccccccc"),
         after=bytes.fromhex(
            "0f57c9660f2f8ba0030000773f660f2ec17a027443f20f101564610901660f2fc2773566410f2ef87a02742cf20f5ef0660f2ff2f20f"
            "11b3b8030000770ef20f100d43610901660f2fce761d48b89c7500883ce4377eeb0a48b859f3f8c21f6ea501488983b80300000f2874"
            "24400f287c2430440f284424204883c4505bc3cccccccccccccccccccc")),
)

# Synthetic concrete in kPa and strain. No building data.
CARD = (-50_000.0, -0.005, 30_000_000.0, 1.5, 1.022, 2_500.0, 0.00008, 1.2, 10_000.0)
# Stress and tangent after the last strain, from the corrected source compiled on its own.
CASES = (
    dict(defect="RULE_12_END_POINT", microstrain=(100, 80, 90, 85, 88), expected=(2037.128127505303, 26057870.797245)),
    dict(defect="RULE_12_END_POINT", microstrain=(100, 80, 90, 85, 88, 89), expected=(2063.185998302548, 26057870.797245)),
    dict(defect="ONE_CURVE_CHOICE", microstrain=(745, -122, 143, 142.9999), expected=(361.66088769045643, 10306563.748933)),
    dict(defect="ONE_CURVE_CHOICE", microstrain=(774, 358, -37, 65, 64.9999), expected=(162.7363047052959, 10838288.477048)),
    dict(defect="ONE_CURVE_CHOICE", microstrain=(675, 794, -100, 126, 125.9999), expected=(308.2612568414148, 10760789.688834)),
    dict(defect="ONE_CURVE_CHOICE", microstrain=(13, -190, 62, -10, -9.9999), expected=(-363.4775203090243, 30162441.328095)),
)


def _loaded_file(ops):
    return Path(sys.modules[ops.version.__module__].__file__)


def library_identity(ops):
    """Name and SHA-256 of the OpenSees library in use.

    [REF docs/source/components/nonlinear_time_history/concretecm_correction.py.md]
    """
    path = _loaded_file(ops)
    with path.open("rb") as stream:
        return dict(name=path.name, sha256=hashlib.file_digest(stream, "sha256").hexdigest())


def behaviour(ops):
    """Replay the short strain paths and compare with the corrected source. Clears the OpenSees model.

    [REF docs/source/components/nonlinear_time_history/concretecm_correction.py.md]
    """
    rows = []
    try:
        for case in CASES:
            ops.wipe()
            ops.uniaxialMaterial("ConcreteCM", 1, *CARD)
            ops.testUniaxialMaterial(1)
            for value in case["microstrain"]:
                ops.setStrain(value * 1e-6)
            got = (ops.getStress(), ops.getTangent())
            rows.append(dict(defect=case["defect"], microstrain=list(case["microstrain"]),
                             stress_kPa=got[0] if math.isfinite(got[0]) else str(got[0]), expected_stress_kPa=case["expected"][0],
                             matches=all(math.isclose(a, b, rel_tol=1e-7, abs_tol=1e-6) for a, b in zip(got, case["expected"]))))
    finally:
        ops.wipe()
    return rows


def _kernel():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetModuleHandleW.restype = kernel.GetCurrentProcess.restype = ctypes.c_void_p
    kernel.GetModuleHandleW.argtypes = [ctypes.c_wchar_p]
    kernel.VirtualProtect.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32)]
    kernel.FlushInstructionCache.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
    return kernel


def _start(ops):
    start = _kernel().GetModuleHandleW(str(_loaded_file(ops)))
    if not start:
        raise RuntimeError("Windows does not list the OpenSees library as loaded.")
    return start


def _read(ops, address, size):
    return ctypes.string_at(_start(ops) + address, size)


def _write(ops, address, data):
    kernel, place, old = _kernel(), _start(ops) + address, ctypes.c_uint32()
    if not kernel.VirtualProtect(place, len(data), 0x40, ctypes.byref(old)):
        raise RuntimeError(f"Windows refused the correction (error {ctypes.get_last_error()}).")
    try:
        ctypes.memmove(place, data, len(data))
    finally:
        kernel.VirtualProtect(place, len(data), old.value, ctypes.byref(old))
    kernel.FlushInstructionCache(kernel.GetCurrentProcess(), place, len(data))


def _use(ops, wanted):
    """Put the "before" or the "after" code in place. Checks every place before it writes to any."""
    found = [_read(ops, item["address"], len(item["before"])) for item in CORRECTIONS]
    for item, code in zip(CORRECTIONS, found):
        if code not in (item["before"], item["after"]):
            raise RuntimeError(f"The loaded library has unexpected code at {item['name']}. Nothing was changed.")
    for item, code in zip(CORRECTIONS, found):
        if code != item[wanted]:
            _write(ops, item["address"], item[wanted])


def prepare(ops, mode="REQUIRED"):
    """Call before the model is built. Returns the evidence to save with the run. Clears the OpenSees model.

    REQUIRED corrects the registered library, or accepts another one whose concrete already gives the right values, and
    otherwise stops. OFF uses the original code, to repeat older runs.

    [REF docs/source/components/nonlinear_time_history/concretecm_correction.py.md]
    """
    if mode not in MODES:
        raise ValueError("concretecm_correction must be one of " + ", ".join(MODES))
    library = library_identity(ops)
    registered = sys.platform == "win32" and library["sha256"] == LIBRARY_SHA256
    evidence = dict(source=SOURCE, library=library["name"], library_sha256=library["sha256"], file_on_disk_changed=False)
    if mode == "OFF":
        if registered:
            _use(ops, "before")
        return dict(evidence, status="ORIGINAL_BY_REQUEST", corrections=[], checks=[],
                    warning="The original ConcreteCM can give impossible stresses after a load reversal.")
    if registered:
        _use(ops, "after")
    checks = behaviour(ops)
    if not all(row["matches"] for row in checks):
        raise RuntimeError("This OpenSees library has the known ConcreteCM errors and cannot be corrected here. Use the "
                           "registered library, or set concretecm_correction to OFF to run with the uncorrected concrete.")
    return dict(evidence, status="CORRECTED_IN_MEMORY" if registered else "LIBRARY_ALREADY_CORRECT", checks=checks,
                corrections=[dict(name=c["name"], source_change=c["source_change"], address=hex(c["address"]))
                             for c in CORRECTIONS] if registered else [])
