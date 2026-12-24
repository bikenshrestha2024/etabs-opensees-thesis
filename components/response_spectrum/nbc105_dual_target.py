"""NBC 105:2025 Eq. 4.1(2) target builder, RC shear-wall dual system.

The code uses the official MODAL/NLTHA spectral shape, not the ESM shape.
Source (GoN DUDBC), pp. 22–24 Table 4-1 and 2025 Table 5-2:
https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf

Each soil C/D case is a DIFFERENT target. The nominal source-matching
scaling factor is already embedded in the SeismoMatch matched waveform:
never multiply it a second time in the OpenSees Path timeSeries.
"""
from __future__ import annotations
import csv
import json
import math
from pathlib import Path

from components.nbc105.clause_04_seismic_hazard import (
    TABLE_4_1, T_MAX_S, spectral_shape_factor, validate_zoning_factor,
)
from components.nbc105.clause_05_dynamic_characteristics import (
    RC_DUAL_SHEAR_WALL_ROW, RC_DUAL_SHEAR_WALL_SOURCE, table_5_2_system_factors)
from components.shared.file_hashing import sha256_file

SOURCE = "https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf"
# Public compatibility snapshots; the calculation uses the canonical owners.
SOIL = {soil: dict(TABLE_4_1[soil]) for soil in ("C", "D")}
_DUAL_FACTORS = table_5_2_system_factors(RC_DUAL_SHEAR_WALL_ROW)
RC_DUAL_SHEAR_WALL = {
    "system": "RC_DUAL_RC_SHEAR_WALL",
    "R_mu_ULS": _DUAL_FACTORS["Rmu"],
    "omega_u_ULS": _DUAL_FACTORS["Omega_u"],
    "omega_s_SLS": _DUAL_FACTORS["Omega_s"],
    "basis": RC_DUAL_SHEAR_WALL_SOURCE,
}


# Bound allocation/work for an interactive text export; not an NBC limit.
_MAX_GRID_POINTS = 1_000_001


def _finite(value, name):
    if isinstance(value, bool):
        raise ValueError(name + " must be numeric, not boolean")
    try: result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(name + " must be numeric") from exc
    if not math.isfinite(result):
        raise ValueError(name + " must be finite")
    return result


def _positive(value, name):
    result = _finite(value, name)
    if result <= 0:
        raise ValueError(name + " must be positive and finite")
    return result


def _target_factors(zoning_Z, importance_I, omega_u):
    """Validate the declared factors once; the site/system are not certified."""
    Z = validate_zoning_factor(_positive(zoning_Z, "zoning_Z"))
    I = _positive(importance_I, "importance_I")
    omega = _positive(omega_u, "omega_u")
    if not math.isclose(omega, _DUAL_FACTORS["Omega_u"], rel_tol=0., abs_tol=1e-10):
        raise ValueError("RC dual wall system uses omega_u=1.4 in NBC Table 5-2")
    return Z, I, omega


def _target_ordinate(T_s, soil, Z, I, omega):
    """Preserve the original multiplication/division order."""
    value = ch_modal_nltha(T_s, soil) * Z * I / omega
    if not math.isfinite(value) or value <= 0.:
        raise ValueError("Target acceleration is outside finite positive floating-point range")
    return value


def ch_modal_nltha(T_s, soil):
    """Exact published Figure 4-2 / Eq 4.1(2), strictly 0 <= T <= 6 s. [REF NBC105-2025 §4.1.2 Eq. 4.1(2), Table 4-1, Figure 4-2, printed pp. 22-24]"""
    if soil not in SOIL:
        raise ValueError("Select soil C or D explicitly")
    T = _finite(T_s, "period_s")
    if T < 0 or T > T_MAX_S:
        raise ValueError("NBC Fig 4-2 is specified only for 0..6 s; no silent extrapolation")
    return spectral_shape_factor(T, soil, method="dynamic")


def target_nltha_g(T_s, soil, *, zoning_Z, importance_I,
                   omega_u=RC_DUAL_SHEAR_WALL["omega_u_ULS"]):
    """Dimensionless C(T)/Omega_u in gravitational-acceleration units g.

    Do not apply this formula to SLS without a separate reviewed SLS target.

    [REF NBC105-2025 §4.1.2 Eq. 4.1(2) and §5.3 Table 5-2, printed pp. 22–24, 30–32 (omega_u=1.4, RC dual wall)]
    """
    Z, I, omega = _target_factors(zoning_Z, importance_I, omega_u)
    return _target_ordinate(T_s, soil, Z, I, omega)


def load_target_csv(path, *, expected_soil, expected_units="g"):
    """Read T_s,Sa_g (or legacy period_s,Sa_g) with strict numeric validation.

    CSV itself is only a target data carrier. The caller must separately
    establish its originating Z, I, Omega, code edition and source SHA.

    [REF docs/source/components/response_spectrum/nbc105_dual_target.py.md (orchestration or I/O; engineering rules are cited where they are implemented)]
    """
    if expected_soil not in SOIL:
        raise ValueError("Expected soil label C or D")
    if expected_units != "g":
        raise ValueError("Expected spectrum ordinates in g")
    try:
        with Path(path).open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh, strict=True)
            fields = reader.fieldnames or []
            period_fields = {"T_s", "period_s"}.intersection(fields)
            if ("Sa_g" not in fields or len(period_fields) != 1
                    or len(fields) != len(set(fields))):
                raise ValueError("Target CSV requires Sa_g and exactly one of T_s or period_s")
            period_field = next(iter(period_fields))
            data = []
            for row in reader:
                if None in row or any(value is None for value in row.values()):
                    raise ValueError(f"Malformed target CSV row {reader.line_num}")
                data.append((_finite(row[period_field], period_field), _finite(row["Sa_g"], "Sa_g")))
    except csv.Error as exc:
        raise ValueError(f"Malformed target CSV: {exc}") from exc
    if len(data) < 3:
        raise ValueError("Target spectrum has fewer than three ordinates")
    previous = -1.
    for t,sa in data:
        if not (math.isfinite(t) and math.isfinite(sa) and 0 <= t <= 6
                and sa >= 0 and t > previous):
            raise ValueError("Target periods or acceleration invalid")
        previous = t
    return data


def verify_target_csv(path, soil, *, zoning_Z, importance_I,
                      abs_tolerance_g=1e-4):
    """Compare a target spectrum CSV with the NBC formula and report any mismatching ordinates. [REF NBC105-2025 §4.1.2 Eq. 4.1(2), printed pp. 22–24 target ordinates (compared via target_nltha_g)]"""
    observed = load_target_csv(path, expected_soil=soil)
    tolerance = _positive(abs_tolerance_g, "abs_tolerance_g")
    Z, I, omega = _target_factors(zoning_Z, importance_I, _DUAL_FACTORS["Omega_u"])
    mismatch_count = 0
    first_mismatches = []
    for T, actual in observed:
        expected = _target_ordinate(T, soil, Z, I, omega)
        # The formula is strictly positive for validated factors and periods.
        # Absolute tolerance must not turn a zero target into a valid ordinate.
        if actual <= 0. or abs(expected-actual) > tolerance:
            mismatch_count += 1
            if len(first_mismatches) < 20:
                first_mismatches.append(dict(period_s=T, expected_g=expected,
                                             file_g=actual, diff_g=actual-expected))
    return dict(soil=soil, system=RC_DUAL_SHEAR_WALL["system"],
                target_source=SOURCE, source_rows=len(observed),
                period_min_s=observed[0][0], period_max_s=observed[-1][0],
                full_code_period_domain_spanned=(observed[0][0] == 0.
                                                 and observed[-1][0] == T_MAX_S),
                site_and_system_qualification_verified=False,
                status="TARGET_ORDINATES_MATCH_REVIEWED_PARAMETERS" if not mismatch_count
                else "TARGET_ORDINATES_DIFFER_FROM_NBC_FORMULA",
                mismatch_count=mismatch_count,
                first_mismatches=first_mismatches,
                other_soil_target_verified=False,
                matched_accelerogram_spectra_verified=False,
                seismomatch_scaling_session_verified=False)


def write_target_spectra(folder, *, zoning_Z, importance_I,
                         start_s=0., end_s=6., step_s=.005):
    """Build distinct Soil C/D reference data; no event is assumed to match both. [REF NBC105-2025 §4.1.2 Eq. 4.1(2) and §5.3 Table 5-2, printed pp. 22–24, 30–32 (via target_nltha_g)]"""
    start = _finite(start_s, "start_s")
    end = _finite(end_s, "end_s")
    step = _positive(step_s, "step_s")
    Z, I, omega = _target_factors(zoning_Z, importance_I, _DUAL_FACTORS["Omega_u"])
    if not 0 <= start < end <= T_MAX_S:
        raise ValueError("NBC Fig 4-2 target domain must be within 0..6 s")
    # CSV periods use nine decimal places. Validate the exact serialized grid
    # using integer nanosecond ticks before creating any output files.
    ticks = [round(value * 1_000_000_000) for value in (start, end, step)
             if value <= T_MAX_S]
    if len(ticks) != 3 or any(tick / 1_000_000_000 != value
                               for tick, value in zip(ticks, (start, end, step))):
        raise ValueError("Period grid must be representable at 9 decimal places")
    first, last, increment = ticks
    if increment <= 0:
        raise ValueError("Period step must be at least 0.000000001 s")
    count, remainder = divmod(last - first, increment)
    if count < 2 or remainder:
        raise ValueError("Select a step that evenly divides the period range")
    if count + 1 > _MAX_GRID_POINTS:
        raise ValueError("Target grid exceeds the 1000001-point export limit")
    # The full published curve extrema bound every exported ordinate.
    # Check representability before any file or directory is created.
    for soil in SOIL:
        for period in (T_MAX_S, TABLE_4_1[soil]["Tc"]):
            _target_ordinate(period, soil, Z, I, omega)
    root = Path(folder)
    targets = {soil: root / f"NBC105_2025_RC_DUAL_Soil_{soil}_ULS_Target_g.csv"
               for soil in ("C", "D")}
    metadata_path = root / "NBC105_2025_RC_DUAL_C_D_Target_Metadata.json"
    for path in (*targets.values(), metadata_path):
        if path.exists() or path.is_symlink():
            raise FileExistsError("Refusing to overwrite existing target evidence: " + str(path))
    root.mkdir(parents=True, exist_ok=True)
    for soil, target in targets.items():
        with target.open("x",newline="",encoding="utf-8") as fh:
            writer=csv.writer(fh)
            writer.writerow(["T_s","Sa_g"])
            for i in range(count+1):
                T = (first + increment * i) / 1_000_000_000
                writer.writerow([f"{T:.9f}", f"{_target_ordinate(T, soil, Z, I, omega):.12g}"])
    metadata = dict(schema="NBC105_2025_RC_DUAL_C_D_TARGETS_V1",
        code_source=SOURCE, system=dict(RC_DUAL_SHEAR_WALL),
        Z=Z, I=I,
        target_kind="C_h(T) * Z * I / Omega_u_ULS",
        soil={soil: dict(TABLE_4_1[soil]) for soil in SOIL},
        period_min_s=start,period_max_s=end,period_step_s=step,
        period_count=count+1,
        target_files={soil: str(path) for soil, path in targets.items()},
        target_files_sha256={soil: sha256_file(path) for soil, path in targets.items()},
        site_and_system_qualification_verified=False,
        soil_type_selected_for_each_record=False,
        record_to_soil_mapping_provided=False,
        spectrum_match_approved=False,
        source_notes=[
          "Code Eq 4.1(2) is for modal/NLTHA spectrum, not equivalent static spectrum.",
          "Do not mix Soil C and D targets or assume both match the same record.",
          "Soil category requires Vs30/geotechnical justification for >40m buildings.",
          "No unreviewed extrapolation beyond 6 seconds.",
          "Already matched Acc(g) source Path factor remains 9.81 for kN-m-s."
        ])
    with metadata_path.open("x",encoding="utf-8") as stream:
        json.dump(metadata,stream,indent=2,allow_nan=False)
    return metadata
