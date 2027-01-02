"""Read-only calculation book for Trial 3. [REF docs/source/components/ui/nbc_book.py.md]"""
from __future__ import annotations

import gzip
import hashlib
import json
import math
from pathlib import Path

from components.ui import size_results as sizes

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "REPORTS"
REPORT = sizes.REPORT.parents[1] / "NBC_BOOK"
BOOK = "NBC_105_Calculations_M0-M6"
STORE = ROOT / "docs/validation/20270102_NBC_BOOK"
LAYOUTS = tuple(f"M{i}" for i in range(7))
TITLE = "47  NBC 105 Calculation Book"
NOTICE = "Short ULS windows only  ·  Design acceptance open  ·  Full records and independent checks required"
DECISIONS = {
    "Beams": "Check core and cover strain, plastic rotation, shear and torsion. Verify receiver actions and bar restraint.",
    "Columns": "Use concurrent axial force and biaxial moments. Check force-controlled shear, cover, core strain and restraint separately.",
    "Joints": "Check joint shear, development and confinement. A joint demand estimate does not establish cyclic panel capacity.",
    "Shear walls": "Compare web shear, boundary strains and force transfer. Verify collectors, jambs, foundation and the composite interface.",
    "Steel plates": "Distinguish first yield from cyclic strain, buckling, N-M-V interaction and transfer through studs and anchorage.",
    "Coupling beams": "Check hinge rotation and degradation plus shear, diagonal development and the wall-face load path.",
    "Steel braces": "Check tension, buckling, shortening, cyclic fracture, gussets and receiver forces after buckling.",
    "Dampers": "Verify force, stroke, speed, energy, temperature, repeated cycles, supports and supplier test envelope.",
    "Storeys": "Check peak edge drift, settled residual drift, torsion, floor acceleration, stability and gravity support.",
}
GUIDE = [
    ("Action", "Force", "Demand / resistance. Match the load combination, resistance factors and force path. Protect brittle actions against inelastic force transfer.", "PEER TBI §§2.2, 6 and App. E"),
    ("Action", "Deformation", "Strain, rotation or shortening / permitted deformation at the target performance level. Validate the cyclic model and detailing.", "NBC §9.3.3.2"),
    ("Global", "Drift", "ULS 2.5% and SLS 0.6%. The printed §9.3.3.1 points to §5.6. Numerical drift limits appear in §5.5.3. Confirm interpretation.", "NBC §§5.5.3, 9.3.3.1"),
    ("Model", "Nonlinear behaviour", "Verify 3D hysteresis, degradation, pinching, §5.2 gravity, P–Δ, torsion, damping and foundation constraints. A converged step alone proves none of these.", "NBC §9.3.1"),
    ("Model", "Strengths", "M45 cube. The model uses 0.8 × 45 = 36 MPa for plain cover and webs. Confined core and wall ends use their own laws. Gross axial screen uses 0.80 P0.", "T3 assigned material paths"),
    ("Motions", "Hazard and scaling", "Check record suitability. Target C(T)/Ωu over Tn to √Rμ × T1. Scale 0.33 to 3 and apply the lower fitted factor to both components.", "NBC §§9.3.2.1–2"),
    ("Motions", "Axes and increments", "Apply both components together, then swap axes. Check Δt ≤ min(record increment, T1/100, Tn, 0.01 s). Tn reaches 90% modal mass in the direction.", "NBC §§9.3.2.3–4"),
    ("Suite", "Evaluation", "Below seven records take the maximum. Above seven take the mean. Exactly seven is unspecified. Count independent motions, never parts or swaps. No suite value from short windows.", "NBC §9.3.3"),
    ("Device", "Maxwell model", "F = 5200 sign(v) |v|^0.4 kN for dashpot speed in m/s. The series spring adds F/K to displacement. Confirm the actual device by qualification tests.", "OpenSees ViscousDamper"),
    ("Design", "Controlled building", "Check the NBC minimum earthquake forces and justify supplementary criteria. Confirm the structural classification and frame share before using system factors.", "NBC §§1.2, 1.3, 5.3"),
]


def linear(layout):
    """Load verified linear calculations. [REF docs/source/components/ui/nbc_book.py.md]"""
    if layout not in LAYOUTS:
        raise ValueError("Unknown layout")
    blob = (STORE / f"{layout}.json.gz").read_bytes()
    digest = json.loads((STORE / "Manifest.json").read_bytes())[layout]
    if hashlib.sha256(blob).hexdigest() != digest:
        raise ValueError("Incomplete calculation book. Refresh the matched copy.")
    obj = json.loads(gzip.decompress(blob))
    if obj["layout"] != layout or not obj["tables"]:
        raise ValueError("Mismatched calculation set")
    return obj["tables"]


def _optional(x):
    return None if x in ("", None) else float(x)


def evidence(data):
    """Join matching motions and signed intervals. [REF docs/source/components/ui/nbc_book.py.md]"""
    from components.ui import run_checks
    pages = {}
    refs = run_checks._references(data, sizes.FOLDER.parent / "Runs", matched_pages=pages)
    index = sizes._review_rows(data, sizes._rows(sizes.AUDITS / "Clock_Audit.csv"),
                               sizes._rows(sizes.AUDITS / "Cover_Audit.csv"), refs)
    for row in run_checks.column_evidence(data):
        pages.setdefault(row["run"], {})["axial_use"] = {
            "demand": row["sample_force_kN"], "limit": row["sample_cap_kN"], "unit": "kN",
            "member": row["sample_column"], "storey": row["sample_storey"]}
    verified = [r for r in refs if "review" in r]
    return (index, pages, refs, run_checks._members(verified, "Piers.csv", "pier", 225),
            run_checks._members(verified, "Coupling.csv", "beam", 100))


def nonlinear(layout, data=None, joined=None):
    """Separate published schedules and windows. [REF docs/source/components/ui/nbc_book.py.md]"""
    if layout not in LAYOUTS:
        raise ValueError("Unknown layout")
    data = sizes.read(sizes.FOLDER) if data is None else data
    index, pages, refs, piers, beams = evidence(data) if joined is None else joined
    results = {r["run"]: r for r in sizes.by_run(data)}
    intervals, checks, families, travel, drifts, design = [], [], [], [], [], []
    identities = {}
    selected = [r for r in data["Response"] if r["layout"] == layout]
    for r in selected:
        key = r["run"]
        if key in identities or key in sizes._ambiguous(data):
            raise ValueError("Duplicate or ambiguous interval. Check the published data.")
        row = results[key]
        label = f"{r['event']} {r['direction']} · {r['part']}"
        identities[key] = dict(Interval=label, Bars=row["bars"])
        notice = sizes._review_notice([r], index)
        critical = ("Loma Prieta", "Gorkha", "Kocaeli", "Gorkha", "Loma Prieta", "Gorkha", "Gorkha")
        if row["bars"] == "earlier" and r["event"] == critical[LAYOUTS.index(layout)] and r["direction"] == "XY" and r["part"] == "1":
            notice = notice.replace("reference page missing", "Original window · see Review 63")
        screen = {"PASS": "Inside", "FAIL": "Over"}.get(row["result"], "Incomplete")
        intervals.append({**identities[key], "Start (s)": float(r["start_s"]), "Window (s)": float(r["length_s"]),
                          "D/C": row["use"], "Member": row["member"], "Screen": screen,
                          "Independent review": notice or "No flags in matched data",
                          "Acceptance": "Open", "Storey": row["storey"]})
        for axis in "XY":
            drift = float(r[f"drift_{axis}_percent"])
            drifts.append({**identities[key], "Axis": axis, "Peak (%)": drift, "ULS limit (%)": 2.5,
                           "Drift D/C": drift / 2.5, "Storey": int(r[f"drift_{axis}_storey"]),
                           "Roof (mm)": float(r[f"top_{axis}_mm"]), "Base shear (kN)": float(r[f"base_shear_{axis}_kN"])})
    for bars in ("earlier", "latest"):
        chosen = [r for r in selected if identities[r["run"]]["Bars"] == bars]
        if not chosen:
            continue
        ids = {r["run"] for r in chosen}
        cohort = dict(data, Response=chosen, Checks=[r for r in data["Checks"] if r["run"] in ids])
        for kind, top, status, coverage, _ in sizes._family_evidence(cohort):
            c = top or {}
            families.append({"Bars": bars, "Member": kind, "D/C": _optional(c.get("use")),
                             "Screen": {"PASS": "Inside", "FAIL": "Over"}.get(status, status),
                             "Interval": identities[c["run"]]["Interval"] if c else None, "Storey": c.get("storey"),
                             "Check": sizes.PLAIN.get(c.get("check"), c.get("compared")), "Coverage": coverage,
                             "Design review": DECISIONS[kind] if status != "Absent" else "Absent from layout"})
    for r in data["Checks"]:
        if r["run"] in identities:
            native = pages.get(r["run"], {}).get(r["check"], {})
            if native and r["check"] == "axial_use" and (str(native["member"]), str(native["storey"])) != (r["place"], r["storey"]):
                native = {}
            demand, limit = _optional(native.get("demand")), _optional(native.get("limit"))
            use = _optional(r["use"])
            calc = demand / limit if demand is not None and limit and limit > 0 else None
            quality = "Summary only" if calc is None else "Matches" if use is not None and math.isclose(calc, use, abs_tol=5.01e-6) else "Inspect"
            checks.append({**identities[r["run"]], "Member": sizes.RECORDED.get(r["member"], r["member"]),
                           "D/C": _optional(r["use"]), "Storey": r["storey"], "Location": r["place"],
                           "Comparison": r["compared"], "Key": r["check"], "Demand": demand, "Limit": limit,
                           "Unit": native.get("unit"), "Division": calc, "Arithmetic": quality})
    for r in data.get("Dampers", []):
        if r["run"] in identities:
            travel.append({**identities[r["run"]], "Storey": int(r["storey"]), "Axis": r["along"],
                           "Units": int(r["dampers"]), "Force (kN)": float(r["force_kN"]),
                           "Design (kN)": float(r["design_force_kN"]), "Rated (kN)": float(r["rated_force_kN"]),
                           "Force D/C": float(r["force_use"]), "Travel (mm)": float(r["stroke_mm"]),
                           "Design (mm)": float(r["design_stroke_mm"]), "Rated (mm)": float(r["rated_stroke_mm"]),
                           "Stroke D/C": float(r["stroke_use"]), "Speed (m/s)": _optional(r["speed_m_s"]),
                           "Work (kJ)": _optional(r["energy_kJ"]), "Force ID": r["force_damper"], "Travel ID": r["stroke_damper"]})
    for r in data.get("Methods", []):
        if r["layout"] == layout:
            design.append({"Method": r["method"], "Member": r["member"], "D/C": _optional(r["use"]),
                           "Location": r["place"], "Level (m)": _optional(r["z_m"]), "Case": r["case"]})
    supplemental = [{**identities[r["run"]], "Member": r["Member"], "Comparison": r["Check"],
                     "Reference ratio": r["use"] if r["use"] >= 0 else None,
                     "Location": r["Element"], "Storey": r["Storey"], "Result": r["Result"],
                     "Follow-up": r.get("Finding"), "Demand": _optional(r.get("demand")),
                     "Limit": _optional(r.get("limit")), "Unit": r.get("unit"), "Key": r["key"]}
                    for r in refs if r["run"] in identities]
    transfer = []
    for key, meta in identities.items():
        for label, source, value, obj, clock in (
                ("Net RC", piers, "rc_ratio", "pier", "rc_time_s"),
                ("Plate N-M-V", piers, "plate_ratio", "pier", "plate_time_s"),
                ("Coupling transfer", beams, "ratio", "beam", "time_s")):
            cases = [r for r in source if r["run"] == key]
            high = max(cases, key=lambda r: float(r[value]), default=None)
            transfer.append({**meta, "Comparison": label, "Reference ratio": float(high[value]) if high else None,
                             "Object": high[obj] if high else None, "Storey": high["storey"] if high else None,
                             "Local time (s)": float(high[clock]) if high else None,
                             "Over 1": sum(float(r[value]) > 1 for r in cases) if cases else None,
                             "Locations": len(cases), "Evidence": "Separate diagnostic" if high else "No matched set"})
    coverage = []
    for bars, event in sorted({(identities[r["run"]]["Bars"], r["event"]) for r in selected}):
        group = [r for r in selected if r["event"] == event and identities[r["run"]]["Bars"] == bars]
        axes = {r["direction"] for r in group}
        if axes - {"XY", "YX"}:
            raise ValueError("Unknown motion orientation")
        missing = sorted({"XY", "YX"} - axes)
        coverage.append({"Bars": bars, "Earthquake": event, "Windows": len(group),
                         "XY parts": ", ".join(sorted(r["part"] for r in group if r["direction"] == "XY")),
                         "YX parts": ", ".join(sorted(r["part"] for r in group if r["direction"] == "YX")),
                         "Orientation coverage": "Missing " + ", ".join(missing) if missing else "Both in short windows",
                         "Suite evaluation": "Open. Full histories required for this schedule."})
    return {"Member limits": families, "NLTHA windows": intervals, "Motion coverage": coverage, "Drift and shear": drifts,
            "Transfer review": transfer,
            "NLTHA checks": checks, "References": supplemental, "FVD demand": travel, "Linear checks": design}


def tables(layout, data=None, joined=None):
    """Supply the viewer and exports with identical rows. [REF docs/source/components/ui/nbc_book.py.md]"""
    return {**nonlinear(layout, data, joined), **linear(layout)}


def policy():
    """Show the scope of the acceptance checks. [REF docs/source/components/ui/nbc_book.py.md]"""
    return [dict(zip(("Scope", "Quantity", "Review", "Source"), row)) for row in GUIDE]
