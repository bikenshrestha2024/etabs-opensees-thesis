"""NBC 105:2025 clause map and receipt screens for each stage of the analysis sequence.

[REF docs/source/components/nbc105/stage_checks.py.md]
[REF NBC105-2025 printed contents pp.xiv-xx; §7.3, printed pp. 40–41; §9.3.2.4, printed p. 47]

Every stage lists the register clauses that govern it, read live from the repository's source register
(title, printed page, approval, test reference). Where a saved receipt exists, a numeric screen is
shown (modal mass, time step, drift, P-Delta). A screen is not code compliance: it never certifies, the register stays
open and a solver or screen result is not engineering acceptance.
"""
from __future__ import annotations

import json
from pathlib import Path

from components.inputs.output_layout import result_roots
from components.nbc105.compliance_coverage import read_source_index

STAGE_CLAUSES = {
    "GRAVITY": ("5.2", "5.TABLE_5_1", "8.1.1.2", "9.3.1.2"),
    "MODAL": ("5.1.1", "7.2", "7.3", "5.4.2.1"),
    "ESM": ("6.1", "6.2", "6.3", "6.4", "5.5.3"),
    "MRSM": ("7.1", "7.4", "7.5"),
    "LTHA": ("8.1.1", "8.1.1.3", "8.1.3", "8.1.3.1"),
    "NLTHA": ("9.3.1", "9.3.1.3", "9.3.2.1", "9.3.2.2", "9.3.2.3", "9.3.2.4", "9.3.3", "9.3.3.1"),
}
MODAL_FILE = "NBC105_Modal_V111.json"
SCREEN_STATES = ("SCREEN_MET", "SCREEN_NOT_MET", "NO_RECEIPT", "NOT_CHECKED")
DISCLAIMER = ("Screens only: not code compliance, not certification, not engineering acceptance. "
              "The register stays NOT_CERTIFIED_SOURCE_AND_NATIVE_EVIDENCE_OPEN.")


def clause_rows(stage, index=None):
    """Return the register rows named for a stage; an id missing from the register is reported, not hidden.

    [REF docs/source/components/nbc105/stage_checks.py.md]
    """
    index = {row["id"]: row for row in (index if index is not None else read_source_index())}
    rows = []
    for clause in STAGE_CLAUSES[stage]:
        row = index.get(clause)
        rows.append(dict(id=clause, title=row["title"] if row else "NOT IN REGISTER",
                         page=row["printed_page"] if row else None,
                         approval=row["approval"] if row else "UNKNOWN", has_test=bool(row and row["test_ref"])))
    return rows


def latest_modal(export_root):
    """Newest saved modal receipt below the modal stage folders, or None.

    [REF docs/source/components/nbc105/stage_checks.py.md]
    """
    found = []
    for root in result_roots(export_root, stages=("MODAL",), include_legacy=False):
        found += [p for p in Path(root).rglob(MODAL_FILE) if p.is_file()]
    return max(found, key=lambda p: p.stat().st_mtime) if found else None


def _period(rows, axis, mode):
    for row in rows:
        if row.get("mode") == mode:
            return row.get("period_s")
    return None


def modal_screens(path):
    """§7.3 directional mass screen and the §9.3.2.4 periods read from one modal receipt.

    [REF docs/source/components/nbc105/stage_checks.py.md]
    """
    data = json.loads(Path(path).read_bytes())
    target = data.get("target_directional_mass_percent", 90.0)
    out = []
    for axis in ("X", "Y"):
        got = data.get(f"cumulative_U{axis}_percent")
        met = isinstance(got, (int, float)) and got >= target
        out.append(dict(clause="7.3", item=f"Directional modal mass {axis}",
                        value=f"{got:.1f} % of {target:g} % over {data.get('returned_modes')} modes"
                        if isinstance(got, (int, float)) else "missing",
                        state="SCREEN_MET" if met else "SCREEN_NOT_MET"))
    high = data.get("modes_at_or_above_33_Hz")
    out.append(dict(clause="7.3", item="Modes at or above 33 Hz",
                    value="none returned; missing-mass follow-up per receipt" if high == [] else str(high),
                    state="NOT_CHECKED"))
    rows = data.get("rows", [])
    periods = {}
    for axis in ("X", "Y"):
        first = data.get("first_mode_reaching_target", {}).get(axis)
        best = max(rows, key=lambda r: r.get(f"U{axis}_participation_percent", 0), default=None)
        periods[axis] = dict(t1=best["period_s"] if best else None, tn90=_period(rows, axis, first))
    return out, periods


def nlth_dt_screen(export_root, periods):
    """§9.3.2.4: compare each Progress.json runtime step with the limit from the modal receipt.

    [REF docs/source/components/nbc105/stage_checks.py.md]
    """
    from components.nonlinear_time_history.nbc105_2025_audit import nbc105_time_step_limit

    records = []
    for root in result_roots(export_root, stages=("NLTHA",), include_legacy=False):
        records += [p for p in Path(root).rglob("Progress.json") if p.is_file()]
    if not records:
        return [dict(clause="9.3.2.4", item="Integration time step", value="no Progress.json found", state="NO_RECEIPT")]
    if not periods or any(periods[a]["t1"] is None or periods[a]["tn90"] is None for a in "XY"):
        return [dict(clause="9.3.2.4", item="Integration time step", value="needs a modal receipt with T1 and Tn90",
                     state="NOT_CHECKED")]
    out = []
    for path in sorted(records)[:8]:
        try:
            dt = float(json.loads(path.read_bytes()).get("motion", {}).get("runtime_dt_s"))
            limit = nbc105_time_step_limit(record_dt_s=dt, t1_x_s=periods["X"]["t1"], t1_y_s=periods["Y"]["t1"],
                                           tn90_x_s=min(periods["X"]["tn90"], periods["X"]["t1"]),
                                           tn90_y_s=min(periods["Y"]["tn90"], periods["Y"]["t1"]))
        except (OSError, ValueError, TypeError):
            out.append(dict(clause="9.3.2.4", item=f"Time step {path.parent.name}", value="receipt unreadable",
                            state="NOT_CHECKED"))
            continue
        out.append(dict(clause="9.3.2.4", item=f"Time step {path.parent.name}",
                        value=f"runtime dt {dt:g} s against limit {limit:g} s (record dt taken as runtime dt)",
                        state="SCREEN_MET" if dt <= limit + 1e-12 else "SCREEN_NOT_MET"))
    return out


def _progress_files(export_root):
    found = []
    for root in result_roots(export_root, stages=("NLTHA",), include_legacy=False):
        found += [p for p in Path(root).rglob("Progress.json") if p.is_file()]
    return sorted(found)[:8]


def nlth_drift_screens(export_root):
    """§9.3.3.1 / §5.5.3: per-run peak inter-storey drift ratio against the ULS or SLS limit.

    Uses ``peak_drift`` (X, Y) that a run writes once it reaches RESULTS. Floor-master drift of one run
    only: the record-set aggregation of §9.3.3 (maximum below seven, average above seven) is not applied.

[REF docs/source/components/nbc105/stage_checks.py.md]
    """
    from components.nonlinear_time_history.nbc105_2025_audit import history_drift_check

    out = []
    for path in _progress_files(export_root):
        item = f"Drift {path.parent.name}"
        try:
            record = json.loads(path.read_bytes())
        except (OSError, ValueError):
            out.append(dict(clause="9.3.3.1", item=item, value="receipt unreadable", state="NOT_CHECKED"))
            continue
        peaks = record.get("peak_drift")
        state_name = str(record.get("limit_state", "ULS")).upper()
        if not (isinstance(peaks, list) and len(peaks) == 2):
            out.append(dict(clause="9.3.3.1", item=item, value="run has not reached results (no peak_drift)",
                            state="NO_RECEIPT"))
            continue
        try:
            checks = [history_drift_check(float(v), state_name) for v in peaks]
        except (TypeError, ValueError):
            out.append(dict(clause="9.3.3.1", item=item, value="drift or limit state invalid", state="NOT_CHECKED"))
            continue
        out.append(dict(clause="9.3.3.1", item=item,
                        value=f"peak X {checks[0]['ratio']:.4f}, Y {checks[1]['ratio']:.4f} against {state_name} limit "
                              f"{checks[0]['limit']:g} (single run, elastic floor masters)",
                        state="SCREEN_MET" if all(c["pass"] for c in checks) else "SCREEN_NOT_MET"))
    return out


def nlth_record_set_drift_screens(export_root):
    """§9.3.3 / §9.3.3.1: aggregate peak drift over the accepted full-record runs of each variant and orientation.

    Accepted means ``status == COMPLETE_FULL_RECORD``. A five-second diagnostic or unfinished run is not
    counted. One run per ``motion.pair_id`` (the newest) is used. Fewer than seven accepted records give the
    maximum, more than seven the average and exactly seven is BLOCKED, as printed in the shared Clause 8 rule.
    The declared set is eight records, so a smaller accepted set is reported as not meeting it.

[REF docs/source/components/nbc105/stage_checks.py.md]
    """
    from components.nonlinear_time_history.nbc105_2025_audit import (
        history_drift_check, project_response_aggregation)

    newest = {}
    for path in _progress_files(export_root):
        try:
            record = json.loads(path.read_bytes())
            pair = record["motion"]["pair_id"]
            key = (str(record.get("variant", "?")), str(record.get("orientation", "?")), pair)
            peaks = [float(v) for v in record["peak_drift"]]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if record.get("status") != "COMPLETE_FULL_RECORD" or len(peaks) != 2:
            continue
        if key not in newest or path.stat().st_mtime >= newest[key][0]:
            newest[key] = (path.stat().st_mtime, peaks, str(record.get("limit_state", "ULS")).upper())
    groups = {}
    for (variant, orientation, _pair), (_t, peaks, limit_state) in newest.items():
        groups.setdefault((variant, orientation, limit_state), []).append(peaks)
    if not groups:
        return [dict(clause="9.3.3", item="Record-set drift", state="NO_RECEIPT",
                     value="no completed full-record run with peak_drift and a pair id")]
    out = []
    for (variant, orientation, limit_state), runs in sorted(groups.items()):
        try:
            values = [project_response_aggregation([r[i] for r in runs]) for i in (0, 1)]
        except ValueError:
            continue
        item = f"Record-set drift {variant} {orientation}"
        if any(v["status"] == "BLOCKED" for v in values):
            out.append(dict(clause="9.3.3", item=item, state="NOT_CHECKED",
                            value=f"{len(runs)} accepted records: {values[0]['rule']}; the printed rule does not define it"))
            continue
        checks = [history_drift_check(v["value"], limit_state) for v in values]
        met = values[0]["declared_count_met"]
        out.append(dict(clause="9.3.3.1", item=item,
                        value=f"{len(runs)} of {values[0]['declared_count']} records, rule {values[0]['rule']}: "
                              f"X {checks[0]['ratio']:.4f}, Y {checks[1]['ratio']:.4f} against {limit_state} limit "
                              f"{checks[0]['limit']:g}" + ("" if met else "; declared record count not met"),
                        state="SCREEN_MET" if all(c["pass"] for c in checks) and met else "SCREEN_NOT_MET"))
    return out


INPUT_SCREEN_FILE = "NBC105_2025_NLTHA_Input_Screen.json"
MIN_PAIRS = 3


def nlth_scaling_screens(export_root):
    """§9.3.2.2: read the saved reviewer-metadata screen and check the shared pair scale and matching windows.

    The receipt is written by ``write_preflight`` only after ``validate_nbc105_design_metadata`` accepted the
    inputs, so the independent X and Y factors (each 0.33 to 3) are not in it. This screen re-reads the shared
    pair scale (lower factor, §9.3.2.2(c,d)) and the matching period window (§9.3.2.2(b)). The target spectrum is
    never reproduced here.

[REF docs/source/components/nbc105/stage_checks.py.md]
    """
    found = []
    for root in result_roots(export_root, stages=("NLTHA",), include_legacy=False):
        found += [p for p in Path(root).rglob(INPUT_SCREEN_FILE) if p.is_file()]
    if not found:
        return [dict(clause="9.3.2.2", item="Ground motion scaling", state="NO_RECEIPT",
                     value=f"no {INPUT_SCREEN_FILE} found")]
    out = []
    for path in sorted(found)[:4]:
        item = f"Scaling {path.parent.name}"
        try:
            record = json.loads(path.read_bytes())
            scale = float(record["shared_pair_scale"])
            windows = {a: tuple(float(v) for v in record["matching_period_windows_s"][a]) for a in ("x", "y")}
        except (OSError, ValueError, KeyError, TypeError):
            out.append(dict(clause="9.3.2.2", item=item, value="receipt unreadable or incomplete", state="NOT_CHECKED"))
            continue
        ok = .33 <= scale <= 3 and all(0 < lo < hi for lo, hi in windows.values())
        text = ", ".join(f"{a.upper()} {lo:.3f}-{hi:.3f} s" for a, (lo, hi) in windows.items())
        out.append(dict(clause="9.3.2.2", item=item, state="SCREEN_MET" if ok else "SCREEN_NOT_MET",
                        value=f"shared pair scale {scale:g} (limits 0.33-3), matching windows {text}; "
                              "spectrum fit not reproduced"))
    return out


def nlth_record_count_screens(export_root):
    """§9.3.2.1 / §9.3.2.3: distinct ground-motion pairs with a full-record run, and those with both XY and YX.

    One direction counts as the project check, because each run is long. The rule of §9.3.2.3(c) stays its own row.

    [REF docs/source/components/nbc105/stage_checks.py.md]
    """
    pairs = {}
    for path in _progress_files(export_root):
        try:
            record = json.loads(path.read_bytes())
            if record.get("status") != "COMPLETE_FULL_RECORD":
                continue
            variant = str(record.get("variant", "?"))
            pairs.setdefault(variant, {}).setdefault(record["motion"]["pair_id"], set()).add(record["orientation"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
    if not pairs:
        return [dict(clause="9.3.2.1", item="Record count", state="NO_RECEIPT",
                     value="no completed full-record run with a pair id")]
    from components.nbc105.clause_08_elastic_time_history import PROJECT_DECLARED_GROUND_MOTION_COUNT as declared

    out = []
    for variant, found in sorted(pairs.items()):
        both = sorted(name for name, axes in found.items() if axes >= {"XY", "YX"})
        met = len(found) >= MIN_PAIRS
        out.append(dict(clause="9.3.2.1", item=f"Record count {variant}", state="SCREEN_MET" if met else "SCREEN_NOT_MET",
                        value=f"{len(found)} pairs with a full-record run in at least one direction "
                              f"(minimum {MIN_PAIRS}, declared set {declared})"
                              + ("" if len(found) >= declared else "; declared set incomplete")))
        out.append(dict(clause="9.3.2.3(c)", item=f"Both directions {variant}",
                        state="SCREEN_MET" if len(both) == len(found) else "NOT_CHECKED",
                        value=f"{len(both)} of {len(found)} pairs with both XY and YX"
                              + ("" if len(both) == len(found) else "; one direction is a project check, the code asks for both")))
    return out


GATE_FILE = "Soil_C_Matched_Source_Gate.json"


def nlth_selection_screens(export_root):
    """§9.3.2.1: what the saved source gates show about the selected records, and what they cannot show.

    A gate (``Soil_C_Matched_Source_Gate.json``) records the event, the Soil C target, that no second spectral
    factor was applied, and the event-specific review (Gorkha provenance, Loma Prieta end-sample policy with a
    named reviewer). Magnitude, distance, mechanism, Vs30 and hazard compatibility are not in any receipt, so
    that row is always ``NOT_CHECKED`` and names the events found for the reviewer.

[REF docs/source/components/nbc105/stage_checks.py.md]
    """
    gates = []
    screens = []
    for root in result_roots(export_root, stages=("NLTHA",), include_legacy=False):
        gates += [p for p in Path(root).rglob(GATE_FILE) if p.is_file()]
        screens += [p for p in Path(root).rglob(INPUT_SCREEN_FILE) if p.is_file()]
    if not gates:
        return [dict(clause="9.3.2.1", item="Ground motion selection", state="NO_RECEIPT",
                     value=f"no {GATE_FILE} found; hazard compatibility needs reviewer evidence")]
    out, events = [], set()
    for path in sorted(gates)[:8]:
        try:
            gate = json.loads(path.read_bytes())["input_source"]
            event = str(gate["event"])
        except (OSError, ValueError, KeyError, TypeError):
            out.append(dict(clause="9.3.2.1", item=f"Selection {path.parent.name}", value="receipt unreadable",
                            state="NOT_CHECKED"))
            continue
        events.add(event)
        problems = []
        if str(gate.get("target_soil")) != "C":
            problems.append("target soil is not C")
        if gate.get("additional_spectral_scale") != 1.0:
            problems.append("a second spectral factor was applied")
        if event == "Gorkha" and gate.get("gorkha_provenance_reviewed") is not True:
            problems.append("Gorkha provenance not reviewed")
        if event == "Loma Prieta" and gate.get("loma_end_policy") == "append_zero_reviewed" and not gate.get("reviewer"):
            problems.append("Loma Prieta end policy has no named reviewer")
        out.append(dict(clause="9.3.2.1", item=f"Selection {path.parent.name}",
                        state="SCREEN_NOT_MET" if problems else "SCREEN_MET",
                        value=f"{event}, Soil C, no second spectral factor" if not problems else f"{event}: " + "; ".join(problems)))
    note = ("selection reviewed flag accepted by the preflight (reviewer-asserted)" if screens
            else "no input-screen receipt")
    out.append(dict(clause="9.3.2.1", item="Hazard compatibility (magnitude, distance, mechanism, Vs30)",
                    state="NOT_CHECKED",
                    value=f"events found: {', '.join(sorted(events)) or 'none'}; metadata is not in the receipts; {note}"))
    return out


TARGET_METADATA_FILE = "NBC105_2025_RC_DUAL_C_D_Target_Metadata.json"
SPECTRUM_PERIODS = 100


def _find_files(export_root, name):
    found = []
    for root in result_roots(export_root, stages=("NLTHA",), include_legacy=False):
        found += [p for p in Path(root).rglob(name) if p.is_file()]
    top = Path(export_root) / name
    if top.is_file():
        found.append(top)
    return sorted(found)


def nlth_spectrum_fit_screens(export_root):
    """§9.3.2.2: mean 5 % damped record spectrum against the saved Soil C target C(T)/Omega_u over the window.

    Inputs are the saved input screen (matching window), the target metadata and Soil C target CSV (its SHA-256
    must equal the metadata digest) and the record files named in each completed run's ``motion``. The factor shown
    is mean target / mean record, as in ``candidate_scale_factor``; the screen needs the lower factor of the pair
    inside 0.33 to 3. Records already matched should sit near 1. NBC prints no tolerance for the fit, so none is
    applied and the numbers are shown. Records are read where the run recorded them.

[REF docs/source/components/nbc105/stage_checks.py.md]
    """
    try:
        import numpy as np
    except ImportError:
        return [dict(clause="9.3.2.2", item="Spectrum fit", state="NOT_CHECKED", value="numpy is not available")]
    return _spectrum_fit(export_root, np)


def _spectrum_fit(export_root, np):
    import csv
    import hashlib

    screens, metas = _find_files(export_root, INPUT_SCREEN_FILE), _find_files(export_root, TARGET_METADATA_FILE)
    if not (screens and metas):
        missing = [n for n, f in ((INPUT_SCREEN_FILE, screens), (TARGET_METADATA_FILE, metas)) if not f]
        return [dict(clause="9.3.2.2", item="Spectrum fit", state="NO_RECEIPT", value="missing " + ", ".join(missing))]
    try:
        windows = json.loads(screens[-1].read_bytes())["matching_period_windows_s"]
        low = min(float(v[0]) for v in windows.values())
        high = max(float(v[1]) for v in windows.values())
        meta = json.loads(metas[-1].read_bytes())
        target_path = Path(meta["target_files"]["C"])
        if not target_path.is_file():
            target_path = metas[-1].parent / target_path.name
        digest = meta["target_files_sha256"]["C"]
        if hashlib.sha256(target_path.read_bytes()).hexdigest() != digest:
            return [dict(clause="9.3.2.2", item="Spectrum fit", state="NOT_CHECKED",
                         value="Soil C target file does not match its metadata digest")]
        with target_path.open(newline="", encoding="utf-8") as stream:
            table = [(float(r["T_s"]), float(r["Sa_g"])) for r in csv.DictReader(stream)]
        t_axis, sa_axis = (np.array(c) for c in zip(*table))
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return [dict(clause="9.3.2.2", item="Spectrum fit", state="NOT_CHECKED",
                     value="input screen or target evidence unreadable")]
    from components.response_spectrum.site_spectrum_and_scaling import _read_record, response_spectrum_5pct

    periods = np.linspace(low, high, SPECTRUM_PERIODS)
    target = np.interp(periods, t_axis, sa_axis)
    pairs = {}
    for path in _progress_files(export_root):
        try:
            motion = json.loads(path.read_bytes())["motion"]
            pairs[motion["pair_id"]] = motion
        except (OSError, ValueError, KeyError, TypeError):
            continue
    if not pairs:
        return [dict(clause="9.3.2.2", item="Spectrum fit", state="NO_RECEIPT", value="no run names its records")]
    out = []
    for pair_id, motion in sorted(pairs.items()):
        item = f"Spectrum fit {pair_id}"
        try:
            factors = []
            for key in ("x_path", "y_path"):
                samples, dt = _read_record(motion[key])
                record = response_spectrum_5pct(samples, dt, periods)
                factors.append(float(np.mean(target) / np.mean(record)))
        except (OSError, ValueError, KeyError, TypeError):
            out.append(dict(clause="9.3.2.2", item=item, state="NOT_CHECKED", value="record file not readable here"))
            continue
        lower = min(factors)
        out.append(dict(clause="9.3.2.2", item=item,
                        state="SCREEN_MET" if .33 <= lower <= 3 and max(factors) <= 3 else "SCREEN_NOT_MET",
                        value=f"mean target / mean record: X {factors[0]:.3f}, Y {factors[1]:.3f} over "
                              f"{low:.3f}-{high:.3f} s (limits 0.33-3, no fit tolerance printed)"))
    return out


def nlth_pdelta_screens(export_root):
    """§9.3.1.3: report what each run receipt records for the signed initial earthquake P-Delta case.

    [REF docs/source/components/nbc105/stage_checks.py.md]
    """
    out = []
    for path in _progress_files(export_root):
        item = f"P-Delta {path.parent.name}"
        try:
            value = json.loads(path.read_bytes()).get("signed_initial_earthquake_pdelta")
        except (OSError, ValueError):
            value = None
        if value is None:
            out.append(dict(clause="9.3.1.3", item=item, value="receipt does not record P-Delta", state="NOT_CHECKED"))
        elif str(value).upper() == "NOT_RUN":
            out.append(dict(clause="9.3.1.3", item=item, value="receipt records NOT_RUN", state="SCREEN_NOT_MET"))
        else:
            out.append(dict(clause="9.3.1.3", item=item, value=f"receipt records {value}; not independently verified",
                            state="NOT_CHECKED"))
    return out or [dict(clause="9.3.1.3", item="P-Delta", value="no Progress.json found", state="NO_RECEIPT")]


def stage_checks(export_root, stage, index=None):
    """Clause map plus receipt screens for one stage. Read only.

    [REF docs/source/components/nbc105/stage_checks.py.md]
    """
    result = dict(stage=stage, clauses=clause_rows(stage, index), screens=[], disclaimer=DISCLAIMER)
    if stage == "MODAL":
        path = latest_modal(export_root)
        result["screens"] = modal_screens(path)[0] if path else [
            dict(clause="7.3", item="Directional modal mass", value="no modal receipt found", state="NO_RECEIPT")]
    elif stage == "NLTHA":
        path = latest_modal(export_root)
        result["screens"] = (nlth_dt_screen(export_root, modal_screens(path)[1] if path else None)
                             + nlth_drift_screens(export_root)
                             + nlth_record_set_drift_screens(export_root) + nlth_scaling_screens(export_root) + nlth_selection_screens(export_root) + nlth_spectrum_fit_screens(export_root) + nlth_record_count_screens(export_root)
                             + nlth_pdelta_screens(export_root))
    return result
