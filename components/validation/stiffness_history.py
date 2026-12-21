"""Stiffness change during a completed time history, cycle by cycle, from recorded files only.

Reads what the NLTHA runner already writes (components/nonlinear_time_history/runner_and_gui.py;
the direct existing-model route writes BaseShear_RoofDisplacement_<orientation>.csv and
Device_Accepted_Step_History.csv with the same columns):
- NBC105_NLTHA_<case>_Base_Shear_Roof.csv: time, roof UX/UY, base shear X/Y (support reactions,
  gravity baseline removed, element resisting forces only: no inertia, no Rayleigh term);
- NBC105_NLTHA_<case>_Device_Force_Stroke.csv: per FVD/BRB element, relative displacement and force;
- NBC105_NLTHA_<case>_history.csv.metadata.json: run status.

Method (defined here, no literature value is used):
1. Turning points of the displacement signal are found with a reversal threshold h: a peak or valley
   counts only once the signal has moved back by at least h. This ignores small ripples and works
   when the response drifts away from zero.
2. Each pair of consecutive turning points a, b is a half cycle. Its peak-to-peak secant stiffness is
   K = (F_b - F_a) / (u_b - u_a). At the turning points the velocity is near zero, so a linear
   viscous force (an FVD dashpot, stiffness-proportional damping) adds almost nothing to K.
3. K is compared with a reference: a value you give (for example the elastic base-shear/roof
   stiffness), or else the first half cycle. sqrt(K_ref / K_min) is reported as a period-elongation
   indicator for the base-shear/roof channel; it is not a modal period.
Signed work per half cycle is the trapezoidal integral of F du.

Storey shears are not recorded by the NLTHA runner, so this check is global (base shear against roof
displacement) plus each device. Diagnostic, not acceptance.

[REF docs/source/components/validation/stiffness_history.py.md]
"""
from __future__ import annotations

import csv
import json
import math
import re
from pathlib import Path

DEFAULT_REVERSAL_FRACTION = 0.10
TINY = 1e-12
# (pattern, file kind). The first two are the NLTHA runner's names; the last two are the direct
# existing-model route's (components/nonlinear_time_history/building_exploratory.py), same columns.
_PATTERNS = ((re.compile(r"^NBC105_NLTHA_(?P<case>.+)_Base_Shear_Roof\.csv$"), "roof"),
             (re.compile(r"^NBC105_NLTHA_(?P<case>.+)_Device_Force_Stroke\.csv$"), "devices"),
             (re.compile(r"^BaseShear_RoofDisplacement_(?P<case>.+)\.csv$"), "roof"),
             (re.compile(r"^Device_Accepted_Step_History\.csv$"), "devices"))


def turning_points(u, threshold):
    """Indices of confirmed peaks and valleys of u, using a reversal threshold (same units as u). [REF docs/source/components/validation/stiffness_history.py.md]"""
    if threshold <= 0 or not math.isfinite(threshold):
        raise ValueError("The reversal threshold must be positive and finite.")
    n = len(u)
    if n < 2:
        return []
    points, direction, hi, lo, cand = [], 0, 0, 0, 0
    for i in range(1, n):
        x = u[i]
        if direction == 0:
            if x > u[hi]:
                hi = i
            if x < u[lo]:
                lo = i
            # The first sample is never a turning point: the record starts, it does not reverse.
            if x - u[lo] >= threshold:
                points.extend([lo] if lo else []); direction, cand = 1, i
            elif u[hi] - x >= threshold:
                points.extend([hi] if hi else []); direction, cand = -1, i
        elif direction == 1:
            if x >= u[cand]:
                cand = i
            elif u[cand] - x >= threshold:
                points.append(cand); direction, cand = -1, i
        else:
            if x <= u[cand]:
                cand = i
            elif x - u[cand] >= threshold:
                points.append(cand); direction, cand = 1, i
    # The running extreme at the end of the record is not confirmed by a reversal (the velocity
    # there need not be zero), so it is not a turning point.
    return points


def half_cycles(t, u, f, *, reversal_fraction=DEFAULT_REVERSAL_FRACTION, reversal=None):
    """Half cycles between turning points with secant stiffness and signed work. [REF docs/source/components/validation/stiffness_history.py.md]"""
    if not (len(t) == len(u) == len(f)):
        raise ValueError("Time, displacement and force must have the same length.")
    if any(not math.isfinite(x) for x in (*t, *u, *f)):
        raise ValueError("Nonfinite sample in the history.")
    if any(b <= a for a, b in zip(t, t[1:])):
        raise ValueError("Sample times must increase.")
    span = (max(u) - min(u)) if u else 0.0
    h = reversal if reversal is not None else reversal_fraction * span
    if span <= TINY or h <= TINY:
        return [], h
    pts = turning_points(u, h)
    rows = []
    for k, (a, b) in enumerate(zip(pts, pts[1:]), 1):
        du = u[b] - u[a]
        work = sum(0.5 * (f[i] + f[i - 1]) * (u[i] - u[i - 1]) for i in range(a + 1, b + 1))
        rows.append(dict(index=k, t_start=t[a], t_end=t[b], u_start=u[a], u_end=u[b],
                         f_start=f[a], f_end=f[b], amplitude=abs(du) / 2, offset=(u[a] + u[b]) / 2,
                         secant_stiffness=(f[b] - f[a]) / du, work=work))
    return rows, h


def summarise(rows, *, reference=None, period_indicator=False):
    """Reference, ratios and the summary of one channel; adds ratio_to_reference to the rows. [REF docs/source/components/validation/stiffness_history.py.md]"""
    if not rows:
        return dict(n_half_cycles=0, status="NO CYCLES ABOVE THRESHOLD")
    basis = "given" if reference is not None else "first half cycle"
    ref = reference if reference is not None else rows[0]["secant_stiffness"]
    usable = abs(ref) > TINY
    for r in rows:
        r["ratio_to_reference"] = r["secant_stiffness"] / ref if usable else None
    peak = max(rows, key=lambda r: r["amplitude"])
    low = min(rows, key=lambda r: r["secant_stiffness"])
    last = rows[-1]
    out = dict(n_half_cycles=len(rows), reference_stiffness=ref, reference_basis=basis,
               peak_amplitude=peak["amplitude"], stiffness_at_peak_amplitude=peak["secant_stiffness"],
               time_at_peak_amplitude=peak["t_end"], min_stiffness=low["secant_stiffness"],
               time_at_min_stiffness=low["t_end"], last_stiffness=last["secant_stiffness"],
               ratio_at_peak_amplitude=peak["ratio_to_reference"], min_ratio=low["ratio_to_reference"],
               last_ratio=last["ratio_to_reference"], total_work=sum(r["work"] for r in rows),
               status="EVALUATED" if usable else "REFERENCE STIFFNESS NEAR ZERO: RATIOS NOT REPORTED")
    if any(r["secant_stiffness"] <= 0 for r in rows):
        out["status"] += "; NON-POSITIVE SECANT IN SOME HALF CYCLES (CHECK SIGN OR INSTABILITY)"
    if period_indicator and usable:
        out["period_ratio_indicator_max"] = (math.sqrt(1 / low["ratio_to_reference"])
                                             if low["ratio_to_reference"] and low["ratio_to_reference"] > 0 else None)
    return out


def _read(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _floats(rows, key):
    return [float(r[key]) for r in rows]


def _status(folder, case):
    meta = Path(folder) / f"NBC105_NLTHA_{case}_history.csv.metadata.json"
    if not meta.is_file():
        return "UNKNOWN (no history metadata)"
    try:
        return str(json.loads(meta.read_text(encoding="utf-8")).get("status", "UNKNOWN"))
    except (OSError, ValueError):
        return "UNKNOWN (unreadable history metadata)"


def analyse_base_shear_roof(path, *, references=None, reversal_fraction=DEFAULT_REVERSAL_FRACTION):
    """Base shear against roof displacement, X and Y. [REF docs/source/components/validation/stiffness_history.py.md]"""
    rows = _read(path)
    t = _floats(rows, "time_s")
    channels = []
    for axis in "XY":
        cycles, h = half_cycles(t, _floats(rows, f"roof_U{axis}_m"), _floats(rows, f"base_shear_{axis}_kN"),
                                reversal_fraction=reversal_fraction)
        summary = summarise(cycles, reference=(references or {}).get(axis), period_indicator=True)
        channels.append(dict(channel="BASE_SHEAR_ROOF", item=axis, units="kN/m", reversal_threshold=h,
                             summary=summary, half_cycles=cycles))
    return channels


def analyse_devices(path, *, reversal_fraction=DEFAULT_REVERSAL_FRACTION):
    """Every device in a force-stroke file: storage (secant) stiffness per half cycle. [REF docs/source/components/validation/stiffness_history.py.md]"""
    by = {}
    for r in _read(path):
        by.setdefault((r.get("device_kind", ""), r["element_tag"]), []).append(r)
    channels = []
    for (kind, tag), rows in sorted(by.items(), key=lambda kv: (kv[0][0], int(float(kv[0][1])))):
        cycles, h = half_cycles(_floats(rows, "time_s"), _floats(rows, "relative_displacement_m"),
                                _floats(rows, "signed_force_kN"), reversal_fraction=reversal_fraction)
        channels.append(dict(channel=f"DEVICE_{kind or 'UNKNOWN'}", item=str(int(float(tag))), units="kN/m",
                             reversal_threshold=h, summary=summarise(cycles), half_cycles=cycles,
                             sign_convention=rows[0].get("sign_convention", "")))
    return channels


def discover(folder):
    """Find NLTHA case files under folder (recursive, so run matrices and M6 sets work). [REF docs/source/components/validation/stiffness_history.py.md]"""
    cases, loose_devices = {}, {}
    for path in sorted(Path(folder).rglob("*.csv")):
        for pattern, kind in _PATTERNS:
            m = pattern.match(path.name)
            if not m:
                continue
            if "case" in pattern.groupindex:
                cases.setdefault((str(path.parent), m["case"]), {})[kind] = path
            else:
                loose_devices[str(path.parent)] = path
            break
    for parent, path in loose_devices.items():
        # The direct route writes one device file per case folder: attach it to that folder's single
        # roof file, or list it on its own when the folder holds several or none.
        roofs = [key for key in cases if key[0] == parent and "devices" not in cases[key]]
        key = roofs[0] if len(roofs) == 1 else (parent, path.stem)
        cases.setdefault(key, {})["devices"] = path
    return [dict(folder=f, case=c, **files) for (f, c), files in sorted(cases.items())]


def run(folder, *, references=None, reversal_fraction=DEFAULT_REVERSAL_FRACTION, devices=True):
    """Analyse every case found under folder. [REF docs/source/components/validation/stiffness_history.py.md]"""
    if not 0 < reversal_fraction < 1:
        raise ValueError("The reversal fraction must be between 0 and 1.")
    found = discover(folder)
    if not found:
        raise FileNotFoundError(f"No base-shear/roof or device force-stroke history under {folder}")
    root = Path(folder).resolve()
    cases = []
    for item in found:
        label = str(Path(item["folder"]).resolve().relative_to(root) / item["case"]).replace("\\", "/")
        channels = []
        if "roof" in item:
            channels += analyse_base_shear_roof(item["roof"], references=references, reversal_fraction=reversal_fraction)
        if devices and "devices" in item:
            channels += analyse_devices(item["devices"], reversal_fraction=reversal_fraction)
        cases.append(dict(case=label, run_status=_status(item["folder"], item["case"]),
                          files=[str(item[k]) for k in ("roof", "devices") if k in item], channels=channels))
    return dict(cases=cases, reversal_fraction=reversal_fraction, references=references or {},
                note="Peak-to-peak secant stiffness per half cycle from recorded files. Global base shear "
                     "against roof displacement, and each device. Storey shears are not recorded. "
                     "Diagnostic, not acceptance.")
