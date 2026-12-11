"""Reference-only helpers for the L150-L163 upload set (2026-12-09): wall and frame modelling validation, Rayleigh damping, viscous dampers, record selection.

Every number comes from ``verified_source_values``; nothing here is an NBC 105:2025 value, a model default or an engineering acceptance.
Verdict gate: SOURCE_CHECKED only.
"""
from __future__ import annotations

from . import verified_source_values as _v


def rayleigh_coefficients(zeta: float, omega_1: float, omega_2: float) -> tuple[float, float]:
    """[REF L150] Rayleigh mass and stiffness coefficients (a0, a1) giving damping ratio ``zeta`` at circular frequencies omega_1 and omega_2 (rad/s)."""
    if zeta < 0:
        raise ValueError("damping ratio must not be negative")
    if omega_1 <= 0 or omega_2 <= 0 or omega_1 == omega_2:
        raise ValueError("anchor frequencies must be positive and different")
    s = omega_1 + omega_2
    return 2.0 * zeta * omega_1 * omega_2 / s, 2.0 * zeta / s


def rayleigh_ratio(a0: float, a1: float, omega: float) -> float:
    """[REF L150] Damping ratio a0/(2 omega) + a1 omega/2 produced by Rayleigh coefficients at circular frequency omega."""
    if omega <= 0:
        raise ValueError("omega must be positive")
    return a0 / (2.0 * omega) + a1 * omega / 2.0


def sun2023_target_within_asce_cap() -> bool:
    """[REF L150] True when the paper's Rayleigh target ratio does not exceed the ASCE 7-16 cap it quotes."""
    return _v.value("sun2023.damping.target") <= _v.value("sun2023.damping.asce7_cap")


def relative_error(calculated: float, measured: float) -> float:
    """[REF L151] (calculated - measured) / measured; positive means over-prediction."""
    if measured == 0:
        raise ValueError("measured reference must be non-zero")
    return (calculated - measured) / measured


def _j(key_calc: str, key_meas: str) -> float:
    return relative_error(_v.value("janevski2023." + key_calc), _v.value("janevski2023." + key_meas))


def janevski2023_wall_drift_error() -> float:
    """[REF L151] Relative error of the maximum wall-direction drift, strongest test."""
    return _j("drift.wall_calc", "drift.wall_meas")


def janevski2023_frame_drift_error() -> float:
    """[REF L151] Relative error of the maximum frame-direction drift."""
    return _j("drift.frame_calc", "drift.frame_meas")


def janevski2023_wall_acc_error() -> float:
    """[REF L151] Relative error of the maximum wall-direction acceleration."""
    return _j("acc.wall_calc", "acc.wall_meas")


def janevski2023_frame_acc_error() -> float:
    """[REF L151] Relative error of the maximum frame-direction acceleration."""
    return _j("acc.frame_calc", "acc.frame_meas")


def alpha_in_range(alpha: float, source: str) -> bool:
    """[REF L158] Whether a damper velocity exponent lies in the range quoted by ``dedomenico2021`` (L158) or ``kiral2024`` (L159)."""
    if source == "dedomenico2021":
        return _v.value("dedomenico2021.alpha.comm_min") <= alpha <= _v.value("dedomenico2021.alpha.comm_max")
    if source == "kiral2024":
        return _v.value("kiral2024.alpha.min") <= alpha <= _v.value("kiral2024.alpha.max")
    raise ValueError("source must be 'dedomenico2021' or 'kiral2024'")


def pant2016_count_meets_minimum(n_records: int) -> bool:
    """[REF L160] Whether a record count reaches the seven time histories found sufficient for isolation displacement demand (isolated structures only)."""
    return n_records >= _v.value("pant2016.records.min")
