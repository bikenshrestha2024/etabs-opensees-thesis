"""Optional per-worker Windows affinity. [REF m6_performance_cores.py.md]"""

import ctypes as ct
import json
import runpy
import struct
import sys
from pathlib import Path


def select(data, allowed):
    """Split physical cores by Windows class, using one logical CPU per core."""
    offset = 0
    ids, indices, classes, eligible = set(), set(), {}, {}
    width = 8 * ct.sizeof(ct.c_size_t)
    while offset < len(data):
        if len(data) - offset < 8:
            raise ValueError("Truncated CPU set header")
        size, kind = struct.unpack_from("<II", data, offset)
        if size < 8 or size > len(data) - offset:
            raise ValueError("Invalid CPU set size")
        start = offset
        offset += size
        if kind != 0:  # Future record types
            continue
        if size < 32:
            raise ValueError("Truncated CPU set")
        uid, group, logical, core, level, flags = struct.unpack_from(
            "<IHBB2xBB", data, start + 8
        )
        if group or logical >= width or core >= width:
            raise ValueError(
                "Only processor group zero within a single mask is supported"
            )
        if uid in ids or logical in indices:
            raise ValueError("Duplicate CPU set or logical processor")
        ids.add(uid)
        indices.add(logical)
        if classes.setdefault(core, level) != level:
            raise ValueError("Conflicting efficiency class on one core")
        # Parking is transient. Never select allocated or real-time processors.
        if allowed & (1 << logical) and not flags & 0x0E:
            eligible.setdefault(core, []).append(logical)

    if len(set(classes.values())) < 2:
        raise ValueError("Windows did not distinguish performance cores")
    best = max(classes.values())
    physical = sorted(k for k, v in classes.items() if v == best)
    half = len(physical) // 2
    if half < 4:
        raise ValueError("Need at least eight performance cores")
    pools = {}
    for axis, first in (("XY", 0), ("YX", half)):
        selected = physical[first + 1 : first + 4]
        if any(core not in eligible for core in selected):
            raise ValueError("Required performance core unavailable")
        pools[axis] = [min(eligible[core]) for core in selected]
    return {
        "policy": "Windows P-core pools",
        "group": 0,
        "efficiency_class": best,
        "physical_cores": physical,
        "logical_processors": pools,
    }


def _windows():
    if sys.platform != "win32":
        raise RuntimeError("Windows CPU sets required")
    kernel = ct.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = ct.c_void_p
    return kernel, ct.c_void_p(kernel.GetCurrentProcess())


def _mask(kernel, process):
    current, system = ct.c_size_t(), ct.c_size_t()
    if not kernel.GetProcessAffinityMask(process, ct.byref(current), ct.byref(system)):
        raise ct.WinError(ct.get_last_error())
    return current.value & system.value


def plan():
    """Read-only before queue admission and again in each child."""
    kernel, process = _windows()
    query = kernel.GetSystemCpuSetInformation
    n = ct.c_uint32()
    if not query(None, 0, ct.byref(n), process, 0) and ct.get_last_error() != 122:
        raise ct.WinError(ct.get_last_error())
    if not n.value:
        raise ValueError("No CPU sets")
    data = ct.create_string_buffer(n.value)
    if not query(data, n.value, ct.byref(n), process, 0):
        raise ct.WinError(ct.get_last_error())
    return select(data.raw[: n.value], _mask(kernel, process))


def _bind(logical):
    kernel, process = _windows()
    wanted = sum(1 << cpu for cpu in logical)
    if wanted & _mask(kernel, process) != wanted:
        raise RuntimeError("Worker affinity narrowed before launch")
    if not kernel.SetProcessAffinityMask(process, ct.c_size_t(wanted)):
        raise ct.WinError(ct.get_last_error())
    if _mask(kernel, process) != wanted:
        raise RuntimeError("Worker affinity readback failed")


def worker(expected, trial, axis, *options):
    """Execute only the sibling trial in this process, after checking affinity."""
    source = Path(__file__).resolve().with_name("m6_direct_trial.py")
    if Path(trial).resolve() != source or axis not in ("XY", "YX"):
        raise ValueError("Expected the sibling M6 trial and orientation")
    actual = plan()
    if actual != json.loads(expected):
        raise RuntimeError("Windows CPU pools changed since queue admission")
    logical = actual["logical_processors"][axis]
    _bind(logical)
    print(f"Verified Windows P-core pool {axis} {logical}", flush=True)
    sys.argv = [str(source), axis, *options]
    runpy.run_path(str(source), run_name="__main__")


if __name__ == "__main__":
    worker(*sys.argv[1:])
