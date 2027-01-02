"""Trial 3 wall force transfer sensitivity from published concurrent plate envelopes.

[REF docs/source/components/ui/transfer_walls.py.md]
"""
from __future__ import annotations

import math
import re

# Fixed Trial 3 geometry and strength basis. See wall_steel_plates.elastic_use
# and docs/validation/20261231_FINAL_RUNS/saved_evidence.py::_plate_fields.
_WIDTH = 600.
_RC = .8 * .62 * math.sqrt(45.) / 1000  # kN per mm² of L × net t, rectangular pier


def _parse(row):
    pier, run = row["pier"], row["run"]
    match = re.fullmatch(r"[XY][0-9]+_Z[\d.]+-[\d.]+_X(\d+)-(\d+)", pier)
    if not match or not run:
        raise ValueError("Missing run or unknown pier")
    length = 1000 * (int(match[2]) - int(match[1]))
    level = int(row["storey"])
    if length not in (2000, 4000, 6000) or not 1 <= level <= 25:
        raise ValueError("Unexpected Trial 3 pier dimensions")
    fields = ("plate_mm", "rc_shear_kN", "rc_limit_kN", "rc_ratio", "plate_ratio", "required_mm",
              "rc_time_s", "plate_time_s", "required_time_s", "rc_z_m", "plate_ratio_z_m", "required_mm_z_m")
    values = [float(row[k]) for k in fields]
    if not all(math.isfinite(v) and v >= 0 for v in values):
        raise ValueError("Invalid wall envelope")
    t, shear, cap, ratio, interaction, need = values[:6]
    if (t != (55 if level <= 5 else 36)
            or not math.isclose(cap, _RC * length * (_WIDTH - t), rel_tol=1e-7)
            or not math.isclose(shear, ratio * cap, rel_tol=1e-7, abs_tol=1e-7)
            or (need > t) != (interaction > 1)):
        raise ValueError("Mismatched wall forces, thickness or interaction")
    return {"Run": run, "Pier": pier, "Storey": level, "L (mm)": length,
            "Installed (mm)": t, "RC (kN)": shear, "RC limit (kN)": cap, "RC ratio": ratio,
            "Plate ratio": interaction, "Need 1.1Fy (mm)": need,
            "RC time (s)": values[6], "Plate time (s)": values[7], "Need time (s)": values[8],
            "RC z (m)": values[9], "Plate z (m)": values[10], "Need z (m)": values[11]}


def evaluate(rows):
    """Retain each pier’s separate RC and plate reference peaks at installed sizes.

    The RC excess is the difference above the net concrete reference only.
    Peak times and elevations can differ. Do not infer simultaneous transfer
    from the independent maxima or credit any combined capacity.
    [REF docs/source/components/ui/transfer_walls.py.md]
    """
    out, seen = [], set()
    for row in rows:
        r = _parse(row)
        key = r["Run"], r["Pier"]
        if key in seen:
            raise ValueError("Duplicate pier in run")
        seen.add(key)
        r["RC excess (kN)"] = max(0., r["RC (kN)"] - r["RC limit (kN)"])
        r["Review"] = ("Net RC shear and plate interaction are diagnostics. Check plate-alone shear, "
                       "residual RC and jamb shear, and plate strain separately. Verify anchorage and restraint.")
        out.append(r)
    return out
