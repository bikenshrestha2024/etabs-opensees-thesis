"""Shared time-history tag allocation and workbook cell conversion.

OpenSees time series and load-pattern tags have separate namespaces.
loadConst freezes existing patterns; it does not release their tags.
Command reference: https://openseespydoc.readthedocs.io/en/latest/src/pathTs.html
"""

__release__ = '134'
from importlib import metadata
import json
import math
from pathlib import Path
import sys

from components.shared.file_hashing import sha256_file


def native_solver_identity(ops):
    """Identify the loaded OpenSees binary independently of its version banner.

    [REF docs/source/components/shared/runtime_utilities.py.md]
    """
    identity = {"native_solver": ops.version()}
    for package in ("openseespywin", "openseespylinux", "openseespymac"):
        backend = sys.modules.get(f"{package}.opensees")
        if backend is None:
            continue
        identity["native_backend"] = package
        try:
            identity["native_backend_version"] = metadata.version(package)
        except metadata.PackageNotFoundError:
            pass
        path = getattr(backend, "__file__", None)
        if path:
            identity["native_backend_sha256"] = sha256_file(Path(path))
        break
    return identity


def excel_cell(value):
    """Keep scalar cells native and preserve nested audit values as JSON.

    Args:
        value: Any workbook cell value.

    Returns: a JSON string (ensure_ascii=False) for a dict, list or tuple,
    otherwise the value unchanged.

    References:
        [REF docs/source/components/shared/runtime_utilities.py.md]
    """
    return json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list, tuple)) else value


def uniform_acceleration(ops, pattern_tags, *, length_to_m=1.):
    """Read applied UniformExcitation acceleration at the current native time.

    [REF OpenSees UniformExcitation getLoadFactor and Node Recorder absolute acceleration]
    A None tag denotes an unexcited axis. Convert the already scaled native
    acceleration to m/s² once. Do not use this helper for non-uniform patterns.
    """
    values = tuple(float(ops.getLoadFactor(tag)) * length_to_m if tag is not None else 0.
                   for tag in pattern_tags)
    if not all(map(math.isfinite, values)):
        raise ValueError("Nonfinite native ground acceleration.")
    return values


def add_path_excitation(ops, *, direction, dt, file_path, factor, base_tag=910000):
    """Create an excitation without reusing the model builder's gravity tags.

    Some OpenSeesPy builds cannot enumerate time-series tags. In those builds
    creation is the authoritative uniqueness check; failed duplicate inserts
    leave the existing series intact. Retry a bounded number of candidate tags,
    and propagate failure before running any transient steps.

    Args:
        ops: The openseespy.opensees module.
        direction: Exact integer translational DOF 1-3 of the UniformExcitation.
        dt: Record time step, finite and positive.
        file_path: Existing record file.
        factor: Finite scale factor passed to the Path time series.
        base_tag: First candidate tag (default 910000).

    Returns: (tag, tag). One integer names both the Path time series and the
    UniformExcitation load pattern.

    Raises: ValueError for a missing record file, a non-positive or non-finite
    dt, a non-finite factor or a direction outside 1-3; RuntimeError when the
    build cannot enumerate load patterns, a time series cannot be created, or
    no free tag is found in 128 attempts.

    Units: dt in seconds; the record is applied as ground acceleration
    (UniformExcitation -accel) and its values are scaled by factor, whose unit
    meaning is set by the caller (the record's own unit is not checked here).

    References:
        [REF OpenSees 'timeSeries Path' command]
        [REF OpenSees 'pattern UniformExcitation' command]
    """
    path = Path(file_path)
    if not path.is_file() or not math.isfinite(float(dt)) or float(dt) <= 0 or not math.isfinite(float(factor)):
        raise ValueError("Excitation needs an existing record file, positive finite dt and finite factor.")
    # Reject lossy coercion before querying or mutating the solver domain.
    try:
        dof = int(direction)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("UniformExcitation direction must be an integer DOF (1–3).") from exc
    if (isinstance(direction, bool) or dof not in (1, 2, 3)
            or (not isinstance(direction, str) and direction != dof)):
        raise ValueError("UniformExcitation direction must be an integer DOF (1–3).")
    get_patterns = getattr(ops, "getLoadPatternTags", None) or getattr(ops, "getPatterns", None)
    if not callable(get_patterns):
        raise RuntimeError("This OpenSees build cannot enumerate load patterns; cannot safely allocate excitation tags.")
    used_patterns = set(map(int, get_patterns()))
    get_series = getattr(ops, "getTimeSeriesTags", None)
    used_series = set(map(int, get_series())) if callable(get_series) else set()
    tag = max(int(base_tag), 1)
    for _ in range(128):
        while tag in used_patterns or tag in used_series:
            tag += 1
        try:
            ops.timeSeries("Path", tag, "-dt", float(dt), "-filePath", str(path), "-factor", float(factor))
        except Exception as exc:
            if callable(get_series):
                raise RuntimeError(f"Could not create Path time series {tag}.") from exc
            # The API exposes only a generic error when an existing time-series
            # tag collides. A different candidate is safe to attempt.
            last_error = exc
            tag += 1
            continue
        ops.pattern("UniformExcitation", tag, dof, "-accel", tag)
        return tag, tag
    raise RuntimeError("Could not allocate an excitation time-series tag after 128 attempts; inspect the OpenSees errors and record input.") from last_error
