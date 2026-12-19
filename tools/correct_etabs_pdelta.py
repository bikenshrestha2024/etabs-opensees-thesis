"""Audit and repair Storey 13 ETABS combinations in an isolated EDB copy.

[REF docs/source/tools/correct_etabs_pdelta.py.md]
Windows, Python 3.12, comtypes and registered ETABS. Default is audit only.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from components.shared.file_hashing import sha256_file
from components.validation.eq_pdelta_case_contract import CASE_LABELS, DEAD, initial_pattern_factors
from components.validation.etabs_wall_combinations import _check_label, _terms
from components.validation.gravity_etabs_direct import (
    _get_case_status, _gravity_run_flags, _new_etabs_instance, _release_owned_instance,
)
from components.validation.etabs_eq_pdelta_native_extract import (
    _db_display_snapshot, _db_restore, _db_select_case,
)
from components.validation.gravity_etabs_direct import _base, _restore, _select, _snapshot

TARGETS = (6, 10, 12, 18, 20)
INITIAL = {v["initial_"+s] for v in CASE_LABELS.values() for s in ("positive", "negative")}
SPECTRUM = {"RSX P Delta", "RSY P Delta"}
PD_LABEL = re.compile(r"p[\s_-]*(?:delta|Δ)|(?:^|[\s_])PD(?:[\s_]|$)", re.I)


def _require(test, message):
    if not test:
        raise ValueError(message)


def _ok(code, method):
    if type(code) is not int or code != 0:
        raise RuntimeError(f"{method} returned {code!r}")


def _get(raw, count, label):
    _require(isinstance(raw, (tuple, list)) and len(raw) == count+1, f"{label}: unexpected API signature")
    _ok(raw[-1], label)
    return raw[:-1]


def _arrays(raw, count, label):
    n, *columns = _get(raw, count+1, label)
    _require(type(n) is int and n > 0 and all(len(c) == n for c in columns),
             f"{label}: missing or truncated rows")
    return columns


def _names(group):
    names, = _arrays(group.GetNameList(), 1, "GetNameList")
    _require(all(isinstance(n, str) and n.strip() for n in names)
             and len(set(n.casefold() for n in names)) == len(names), "Empty or ambiguous name")
    return set(names)


def _factors(raw, label, component):
    kinds, names, factors = _arrays(raw, 3, label)
    _require(all(k == component for k in kinds), f"{label}: nested combo, acceleration or unsupported type")
    _require(len(set(names)) == len(names) and all(names), f"{label}: repeated or blank term")
    _require(all(type(v) in (int, float) and math.isfinite(v) for v in factors), f"{label}: invalid factor")
    return dict(zip(names, factors))


def _same(actual, expected):
    return actual.keys() == expected.keys() and all(
        math.isclose(actual[n], v, rel_tol=0, abs_tol=1e-9) for n, v in expected.items())


def _static_specs():
    yield "Dead", {p: 1.0 for p in DEAD}, ""
    yield "Live", {"Live": 1.0}, ""
    for axis, names in CASE_LABELS.items():
        yield names["plain"], {"EQ"+axis: 1.0}, ""
        for direction, sign in (("positive", 1), ("negative", -1)):
            start = names["initial_"+direction]
            yield start, initial_pattern_factors(axis, sign), ""
            yield names["dependent_"+direction], {"EQ"+axis: sign}, start


def _static(cases, name, expected, source, data):
    nonlinear = name in INITIAL
    kind, subtype = _get(cases.GetTypeOAPI(name), 2, name)
    _require(kind == (2 if nonlinear else 1) and (not nonlinear or subtype == 1),
             f"{name}: unexpected case type/subtype {kind}/{subtype}")
    api = cases.StaticNonlinear if nonlinear else cases.StaticLinear
    data["factors"] = _factors(api.GetLoads(name), name, "Load")
    initial, = _get(api.GetInitialCase(name), 1, name)
    data["initial_case"] = initial
    _require(isinstance(initial, str), f"{name}: missing initial condition")
    if source:
        _require(initial == source, f"{name}: expected stiffness from {source}, got {initial!r}")
    else:
        _require(initial.strip().casefold() in ("", "none"), f"{name}: unexpected initial state {initial!r}")
    if nonlinear:
        data["geometry"], = _get(api.GetGeometricNonlinearity(name), 1, name)
        data["control"] = _get(api.GetLoadApplication(name), 7, name)[0]
        _require(data["geometry"] == 1 and data["control"] == 1, f"{name}: requires P-Delta and full load")
    _require(_same(data["factors"], expected), f"{name}: expected pattern factors {expected}")


def _spectrum(cases, axis, reference, data):
    name = "RS"+axis+" P Delta"
    _require(_get(cases.GetTypeOAPI(name), 2, name)[0] == 4, f"{name}: expected response spectrum")
    rs = cases.ResponseSpectrum
    directions, functions, scales, systems, angles = _arrays(rs.GetLoads(name), 5, name)
    _require(all(math.isfinite(v) for v in [*scales, *angles]), f"{name}: nonfinite scale or angle")
    data["loads"] = list(zip(directions, functions, scales, systems, angles))
    modal, = _get(rs.GetModalCase(name), 1, name)
    data["modal"] = modal
    kind, sub = _get(cases.GetTypeOAPI(modal), 2, modal)
    _require(kind == 3 and sub in (1, 2), f"{name}: invalid modal case")
    api = cases.ModalEigen if sub == 1 else cases.ModalRitz
    start, = _get(api.GetInitialCase(modal), 1, modal)
    data["modal_initial"] = start
    _require(len(scales) == 1 and directions[0] == ("U1" if axis == "X" else "U2")
             and systems[0].casefold() == "global" and angles[0] == 0,
             f"{name}: expected one global, zero-angle component on its own axis")
    if not reference:
        reason = f"{name}: provide --rs-{axis.lower()} FUNCTION SCALE in m/s²"
        if start not in INITIAL:
            reason += f", also verify modal P-Delta stiffness from {start!r}"
        raise ValueError(reason)
    function, factor = reference
    factor = float(factor)
    _require(function == functions[0] and math.isfinite(factor) and factor > 0
             and math.isclose(scales[0], factor, rel_tol=1e-8),
             f"{name}: function or scale differs from independent reference")
    _require(start in INITIAL, f"{name}: cannot verify modal P-Delta stiffness from {start!r}")


def _expected(i):
    d, l, term, sign = _terms(i)
    return {"Dead": d, **({"Live": l} if l else {}), term: sign}


def _combination(api, name, i):
    _require(_get(api.GetTypeCombo(name), 1, name)[0] == 0, f"{name}: requires Linear Add")
    actual = _factors(api.GetCaseList(name), name, 0)
    expected = _expected(i)
    if _same(actual, expected):
        return actual, None
    # Only the documented EQY substitution and second reversal are repairable.
    old = dict(expected)
    if i == 6:
        old["EQY"] = old.pop("EQX")
    elif i in TARGETS:
        old[_terms(i)[2]] = -1.
    _require(i in TARGETS and _same(actual, old), f"{name}: unexpected terms {actual}, expected {expected}")
    return actual, {"name": name, "before": actual, "after": expected}


def _inspect(sap, spectra):
    _ok(sap.SetPresentUnits(6), "SetPresentUnits(kN,m,C)")
    _require(sap.GetPresentUnits() == 6, "Failed to establish metre units")
    cases = _names(sap.LoadCases)
    names = _names(sap.RespCombo)
    static = {}
    dynamic = {}
    combos = {}
    changes = {}
    errors, hold = [], []
    for name, factors, start in _static_specs():
        static[name] = {}
        try:
            _require(name in cases, f"Missing {name}")
            _static(sap.LoadCases, name, factors, start, static[name])
        except Exception as exc:
            errors.append(f"{name}: {exc}")
    for name in sorted(cases - static.keys() - SPECTRUM):
        if PD_LABEL.search(name):
            errors.append(f"Unclassified P-Delta case {name}")
            continue
        try:
            kind, sub = _get(sap.LoadCases.GetTypeOAPI(name), 2, name)
            if kind == 2 and sub == 1:
                geom, = _get(sap.LoadCases.StaticNonlinear.GetGeometricNonlinearity(name), 1, name)
                _require(geom == 0, f"Additional nonlinear geometry case {name}")
            if kind == 1:
                start, = _get(sap.LoadCases.StaticLinear.GetInitialCase(name), 1, name)
                _require(start not in INITIAL, f"Additional dependent static case {name}")
        except Exception as exc:
            hold.append(f"{name}: {exc}")
    indexed = {}
    signed = {c for c, row in static.items() if row.get("initial_case") in INITIAL}
    unrelated = {}
    for name in sorted(names):
        m = re.match(r"^\s*(\d+)\.\s*(.*)$", name)
        if m and 5 <= int(m[1]) <= 24:
            indexed.setdefault(int(m[1]), []).append((name, m[2]))
        else:
            try:
                _require(not PD_LABEL.search(name), f"Unclassified P-Delta combination {name}")
                cols = _arrays(sap.RespCombo.GetCaseList(name), 3, name)
                _require(all(math.isfinite(v) for v in cols[2]), f"{name}: nonfinite combination factor")
                unrelated[name] = sorted(zip(*cols))
                for kind, term, factor in unrelated[name]:
                    if kind == 0 and term in (INITIAL | SPECTRUM | signed):
                        hold.append(f"Unverified additional combination {name}: {term} x {factor}")
            except Exception as exc:
                hold.append(f"{name}: {exc}")
    has_rs = bool(cases & SPECTRUM or indexed.keys() & {21, 22, 23, 24})
    if has_rs:
        for axis in "XY":
            name = "RS"+axis+" P Delta"
            dynamic[name] = {}
            try:
                _require(name in cases, f"Missing {name}")
                _spectrum(sap.LoadCases, axis, spectra.get(axis), dynamic[name])
            except Exception as exc:
                hold.append(f"{name}: {exc}")
    for i in range(5, 25 if has_rs else 21):
        try:
            _require(len(indexed.get(i, [])) == 1, f"Expected one combination numbered {i}")
            name, label = indexed[i][0]
            _check_label(i, label)
            combos[name], change = _combination(sap.RespCombo, name, i)
            if change:
                changes[i] = change
        except Exception as exc:
            (hold if i >= 21 else errors).append(f"Combination {i}: {exc}")
    return dict(static=static, spectrum=dynamic, combos=combos, changes=changes,
                errors=errors, analysis_holds=hold, combination_names=sorted(names), other_combos=unrelated)


def _selected_for_output(snapshot):
    return {key: [name for name, flag in snapshot[key] if flag] for key in ("cases", "combos")}


def _inspect_selectors(sap, static, combos):
    """Read run flags, then check each output selector on the private ETABS copy."""
    report = dict(run_flags=_gravity_run_flags(sap), case_status=_get_case_status(sap),
                  exact_case_tests={}, combination_tests={})
    try:
        before = _snapshot(sap)
    except Exception as exc:
        report["results_selector_error"] = str(exc)
        return report
    report["results_setup_before"] = _selected_for_output(before)
    try:
        table_before = _db_display_snapshot(sap)
        report["table_display_before"] = table_before
    except Exception as exc:
        table_before = None
        report["table_selector_error"] = str(exc)
    try:
        for name, spec in static.items():
            if name in {"Dead", "Live"} or not spec:
                continue
            row = report["exact_case_tests"].setdefault(name, {})
            try:
                _select(sap, name)
                row["results_selection"] = _selected_for_output(_snapshot(sap))
                if table_before is not None:
                    _db_select_case(sap, name)
                    row["table_selection"] = _db_display_snapshot(sap)
                try:
                    row["base_reactions"] = _base(sap, name)
                except Exception as exc:
                    row["base_results_error"] = str(exc)
            except Exception as exc:
                row["selection_error"] = str(exc)
        for name in combos:
            if int(name.split(".", 1)[0]) not in TARGETS:
                continue
            try:
                _select(sap, name, combo=True)
                report["combination_tests"][name] = _selected_for_output(_snapshot(sap))
            except Exception as exc:
                report["combination_tests"][name] = {"selection_error": str(exc)}
    finally:
        try:
            if table_before is not None:
                _db_restore(sap, table_before)
        finally:
            _restore(sap, before)
    report["results_setup_restored"] = _selected_for_output(_snapshot(sap)) == report["results_setup_before"]
    if table_before is not None:
        report["table_display_restored"] = _db_display_snapshot(sap) == table_before
    return report


def _repair(sap, changes):
    if sap.GetModelIsLocked():
        _ok(sap.SetModelIsLocked(False), "Unlock private copy")
    api = sap.RespCombo
    for i, change in changes.items():
        name = change["name"]
        _require(_combination(api, name, i)[1] == change, f"{name}: changed after audit")
        if i == 6:
            _ok(api.DeleteCase(name, 0, "EQY"), f"{name}: remove EQY")
        term = _terms(i)[2]
        result = api.SetCaseList(name, 0, term, change["after"][term])
        # cCombo.SetCaseList passes CNameType by reference in the CSI type library.
        if isinstance(result, (tuple, list)):
            _require(len(result) == 2 and result[0] == 0, f"{name}: invalid case type return")
            result = result[-1]
        _ok(result, f"{name}: set {term}")
        _require(_combination(api, name, i)[1] is None, f"{name}: failed readback")


def _verify(sap, report, spectra):
    check = _inspect(sap, spectra)
    expected = report["combos"] | {c["name"]: c["after"] for c in report["changes"].values()}
    _require(not check["errors"] and not check["changes"] and check["combos"] == expected,
             f"Combination or case readback failed: {check['errors']} {check['changes']}")
    for key in ("static", "spectrum", "combination_names", "analysis_holds", "other_combos"):
        _require(report[key] == check[key], f"{key} changed during correction")


def _analyse(sap, report, path, spectra):
    enabled = set(report["static"]) | set(report["spectrum"])
    enabled.update(s["modal"] for s in report["spectrum"].values())
    a = sap.Analyze
    if sap.GetModelIsLocked():
        _ok(sap.SetModelIsLocked(False), "Unlock verified copy before rerun")
    _ok(a.SetRunCaseFlag("", False, True), "Clear run flags on copy")
    for case in sorted(enabled):
        _ok(a.SetRunCaseFlag(case, True, False), "Enable "+case)
    _ok(sap.File.Save(str(path)), "Save verified run flags")
    _verify(sap, report, spectra)
    selected = {k for k, v in _gravity_run_flags(sap).items() if v}
    _require(selected == enabled, f"Unexpected analysis selection: {selected ^ enabled}")
    report["run_cases"] = sorted(enabled)
    _require(Path(sap.GetModelFilename()).resolve() == path.resolve(), "Model changed before analysis")
    _ok(a.RunAnalysis(), "RunAnalysis")
    report["case_status"] = _get_case_status(sap)
    incomplete = [n for n in enabled if report["case_status"].get(n) != 4]
    _require(not incomplete, f"Cases did not finish: {sorted(incomplete)}")
    _verify(sap, report, spectra)
    report["status"] = "ANALYSIS_FINISHED"


def execute(source, *, apply=False, run=False, spectra=None, output=None, exe=None):
    """Audit a source snapshot, optionally repair and analyse the isolated copy only."""
    _require(not run or apply, "--run requires --apply")
    source = Path(source).expanduser().resolve(strict=True)
    _require(source.is_file() and source.suffix.lower() == ".edb", "Select a saved .EDB file")
    parent = Path(output).expanduser().resolve() if output else source.parent
    parent.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="ETABS_check_", dir=parent))
    path = directory / "working.edb"
    spectra = spectra or {}
    report = dict(status="BLOCKED", errors=[], source=str(source), folder=str(directory),
                  mode="run" if run else "apply" if apply else "audit", spectrum_reference=spectra,
                  units="kN, m, C", code_accepted=False)
    app = None
    try:
        digest = report["source_sha256"] = sha256_file(source)
        shutil.copyfile(source, path)
        _require(sha256_file(path) == digest, "Copy SHA-256 mismatch")
        app = _new_etabs_instance(path, exe_path=exe)
        sap = app.SapModel
        report.update(_inspect(sap, spectra))
        if not apply:
            report["selectors"] = _inspect_selectors(sap, report["static"], report["combos"])
        if report["errors"]:
            return report
        if not apply:
            report["status"] = "AUDIT_ONLY"
            return report
        _require(Path(sap.GetModelFilename()).resolve() == path.resolve(), "Model changed before editing")
        if report["changes"]:
            _repair(sap, report["changes"])
        _verify(sap, report, spectra)
        _ok(sap.File.Save(str(path)), "Save corrected copy")
        _ok(sap.File.OpenFile(str(path)), "Reopen corrected copy")
        _require(Path(sap.GetModelFilename()).resolve() == path.resolve(), "ETABS reopened a different model")
        _verify(sap, report, spectra)
        report["combination_readback_verified"] = True
        report["verified_terms"] = {i: _expected(i) for i in TARGETS}
        if run:
            if report["analysis_holds"]:
                report["errors"].extend(report["analysis_holds"])
                return report
            _require(sha256_file(source) == digest, "Source changed before analysis")
            _analyse(sap, report, path, spectra)
        else:
            report["status"] = "COPY_VERIFIED"
    except Exception as exc:
        report["errors"].append(str(exc))
    finally:
        try:
            _release_owned_instance(app)
            _require(sha256_file(source) == report.get("source_sha256"), "Source file changed")
            if path.is_file():
                report["copy_sha256"] = sha256_file(path)
            if report.get("combination_readback_verified"):
                report["verified_copy"] = str(path)
        except Exception as exc:
            report["errors"].append(str(exc))
        if report["errors"]:
            report["status"] = "BLOCKED"
            if "run_cases" in report:
                report.pop("verified_copy", None)
        (directory/"audit.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edb", type=Path, help="Saved project EDB (read-only source)")
    parser.add_argument("--output", type=Path, help="Parent for a new private run directory")
    parser.add_argument("--exe", type=Path, help="Optional ETABS executable")
    parser.add_argument("--apply", action="store_true", help="Repair only combinations 6, 10, 12, 18 and 20 on the copy")
    parser.add_argument("--run", action="store_true", help="Run verified cases after saving and reopening the copy")
    for axis in "xy":
        parser.add_argument("--rs-"+axis, nargs=2, metavar=("FUNCTION", "SCALE"),
                            help="Independent approved spectrum function name and scale in m/s²")
    args = parser.parse_args(argv)
    if args.run and not args.apply:
        parser.error("--run requires --apply")
    refs = {k: v for k, v in (("X", args.rs_x), ("Y", args.rs_y)) if v}
    result = execute(args.edb, apply=args.apply, run=args.run, spectra=refs, output=args.output, exe=args.exe)
    print(result["status"], Path(result["folder"])/"audit.json")
    for i, change in result.get("changes", {}).items():
        print(i, change["before"], "->", change["after"])
    for reason in dict.fromkeys(result["errors"] + result.get("analysis_holds", [])):
        print("REVIEW", reason)
    if "verified_copy" in result:
        print("Verified combinations in", result["verified_copy"])
    return 1 if result["status"] == "BLOCKED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
