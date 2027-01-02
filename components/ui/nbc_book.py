"""Read-only calculation book for Trial 3. [REF docs/source/components/ui/nbc_book.py.md]"""
from __future__ import annotations

import gzip
import hashlib
import json
import math
from pathlib import Path

from components.nbc105.constants import NBC105_TABLE_5_1_SEISMIC_WEIGHT_FACTORS as SHARE
from components.ui import size_results as sizes

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "REPORTS"
REPORT = sizes.REPORT.parents[1] / "NBC_BOOK"
BOOK = "NBC_105_Calculations_M0-M6"
STORE = ROOT / "docs/validation/20270102_NBC_BOOK"
LAYOUTS = tuple(f"M{i}" for i in range(7))
SCHEDULES = {"original": "Original · four legs", "earlier": "Earlier · six legs", "latest": "Latest · line bars"}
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


def _recorders(data):
    """Use only signed Form 46 summaries, without reopening model or recorder files."""
    from components.ui import acceptance46 as archive, strain46
    saved, piers, beams = archive._snapshot(data)
    native = strain46._read(archive.STORE / "Native54.json.gz", data, archive._hash)
    records = {}
    published = sizes._unique_responses(data)
    names = {row["table_sha"]: row["version"] for row in saved.values()}
    for row in native["records"]:
        key = row["run"]
        version = names.get(row["table"])
        if key in records or key not in published or version not in SCHEDULES.values():
            raise ValueError("Duplicate, missing or unknown Form 46 schedule")
        if (published[key]["bars"] != ("new" if version == SCHEDULES["latest"] else "earlier")
                or key in saved and (row["table"], row["design"]) !=
                (saved[key]["table_sha"], saved[key]["installed_sha"])):
            raise ValueError("Member schedule differs from the published interval")
        if row["mismatches"] or set(row["peaks"]) != set(strain46.LABELS):
            raise ValueError("Incomplete native strain regions")
        records[key] = dict(row, schedule=version)
    extra_runs = set(records) - set(saved)
    for page in native["transfers"]:
        key = page["run"]
        if key not in extra_runs or page["identity"] != records[key]["identity"]:
            raise ValueError("Duplicate or mismatched additional transfer evidence")
        extra_runs.remove(key)
        for field, source, target, count in (("pier", "walls", piers, 225), ("beam", "beams", beams, 100)):
            rows = page[source]
            if len(rows) != count or len({r[field] for r in rows if r.get("run", key) == key}) != count:
                raise ValueError("Incomplete transfer locations")
            target.extend(dict(r, run=key) for r in rows)
    if extra_runs or set(saved) - set(records):
        raise ValueError("Missing matched recorder evidence")
    return records, piers, beams


def evidence(data):
    """Join matching motions and signed intervals. [REF docs/source/components/ui/nbc_book.py.md]"""
    from components.ui import run_checks
    pages = {}
    refs = run_checks._references(data, sizes.FOLDER.parent / "Runs", matched_pages=pages)
    records, piers, beams = _recorders(data)
    index = sizes._review_rows(data, [], [], refs)
    for key, rec in records.items():
        # Native Concrete01 fibres replace the older estimate from section kinematics.
        flags = []
        for member in ("Beam", "Column"):
            ratio, _, _, tag, level, *_ = rec["peaks"][f"{member} cover"]
            if ratio >= 1:
                flags.append(f"{member} {tag} S{level} cover {ratio:.5f}")
        row, _, *review = index[key]
        index[key] = row, flags, *review
    for row in run_checks.column_evidence(data):
        pages.setdefault(row["run"], {})["axial_use"] = {
            "demand": row["sample_force_kN"], "limit": row["sample_cap_kN"], "unit": "kN",
            "member": row["sample_column"], "storey": row["sample_storey"]}
    return index, pages, refs, piers, beams, records


def nonlinear(layout, data=None, joined=None):
    """Separate published schedules and windows. [REF docs/source/components/ui/nbc_book.py.md]"""
    if layout not in LAYOUTS:
        raise ValueError("Unknown layout")
    data = sizes.read(sizes.FOLDER) if data is None else data
    index, pages, refs, piers, beams, records = evidence(data) if joined is None else joined
    results = {r["run"]: r for r in sizes.by_run(data)}
    intervals, checks, families, travel, drifts, design = [], [], [], [], [], []
    identities, strains = {}, []
    selected = [r for r in data["Response"] if r["layout"] == layout]
    for r in selected:
        key = r["run"]
        if key in identities or key in sizes._ambiguous(data):
            raise ValueError("Duplicate or ambiguous interval. Check the published data.")
        row = results[key]
        label = f"{r['event']} {r['direction']} · {r['part']}"
        native = records.get(key)
        bars = native["schedule"].split(" · ")[0].lower() if native else "unverified"
        identities[key] = dict(Interval=label, Bars=bars)
        notice = sizes._review_notice([r], index)
        if native:
            for region, (ratio, value, limit, member, level, where, strength) in native["peaks"].items():
                if not (limit > 0 and math.isclose(value / limit, ratio)):
                    raise ValueError("Native strain calculation mismatch")
                strains.append({**identities[key], "Region": region, "Reference ratio": ratio,
                                "Compression": value, "Limit": limit, "Strength (MPa)": strength,
                                "Location": member, "Storey": level, "Recorder": where.strip(" /")})
        screen = {"PASS": "Inside", "FAIL": "Over"}.get(row["result"], "Incomplete")
        intervals.append({**identities[key], "Start (s)": float(r["start_s"]), "Window (s)": float(r["length_s"]),
                          "D/C": row["use"], "Member": row["member"], "Screen": screen,
                          "Independent review": notice or "No flags in matched data",
                          "Acceptance": "Open", "Storey": row["storey"],
                          "Schedule": SCHEDULES.get(bars, "Pending independent review"),
                          "Published bars": row["bars"], "Tables SHA256": native["table"] if native else None,
                          "Run": key})
        for axis in "XY":
            drift = float(r[f"drift_{axis}_percent"])
            drifts.append({**identities[key], "Axis": axis, "Peak (%)": drift, "ULS limit (%)": 2.5,
                           "Drift D/C": drift / 2.5, "Storey": int(r[f"drift_{axis}_storey"]),
                           "Roof (mm)": float(r[f"top_{axis}_mm"]), "Base shear (kN)": float(r[f"base_shear_{axis}_kN"])})
    for bars in SCHEDULES:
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
    for bars, event in sorted({(identities[r["run"]]["Bars"], r["event"]) for r in selected
                               if identities[r["run"]]["Bars"] in SCHEDULES}):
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
            "Transfer review": transfer, "Native strains": strains,
            "NLTHA checks": checks, "References": supplemental, "FVD demand": travel, "Linear checks": design}


def _reconcile(t):
    """Check frozen arithmetic by state and direction. No change to stiffness or analysis."""
    full, = (r for r in t["Gravity"] if r["Case"] == "D + L")
    gravity = full["Reaction (kN)"] - sum(full[k] for k in ("Dead (kN)", "Live ex roof (kN)", "Roof (kN)"))
    floors = t["Seismic weights"]
    if len(floors) != 25 or {r["Storey"] for r in floors} != set(range(1, 26)):
        raise ValueError("Missing or repeated active floor")
    weight = sum(r["Dead (kN)"] + SHARE["other_live"] * r["Other live (kN)"] + SHARE["storage_live"] * r["Storage (kN)"] for r in floors)
    audit, systems = [], []
    for f in t["ESM factors"]:
        state, axis = f["State"], f["Axis"]
        def select(key):
            return [r for r in t[key] if (r["State"], r["Axis"]) == (state, axis)]

        p, = select("Periods")
        steps, esm, scales = select("Rayleigh steps"), select("ESM storeys"), select("MRSM scaling")
        if any(sorted(r["Storey"] for r in seq) != list(range(1, 26)) for seq in (steps, esm)):
            raise ValueError("Incomplete Rayleigh or ESM distribution")
        tr = 2 * math.pi * math.sqrt(sum(r["W (kN)"] * (r["d (mm)"] / 1000) ** 2 for r in steps) /
                                     (9.81 * sum(r["F (kN)"] * r["d (mm)"] / 1000 for r in steps)))
        adopted = min(tr, 1.25 * p["Empirical (s)"])
        if state == "ULS":
            dual, wall = (3.5, 1.4), (3., 1.3)
        elif state == "SLS":
            dual, wall = (1., 1.2), (1., 1.15)
        else:
            raise ValueError("Unknown NBC limit state")
        if (f["Ductility"], f["Overstrength"]) != dual:
            raise ValueError("Review Table 5-2 system factors before comparing")
        coefficient = f["C or Cs"] / math.prod(dual)
        base = coefficient * weight
        alternative = f["C or Cs"] / math.prod(wall) * weight
        systems.append({"State": state, "Axis": axis, "Period (s)": f["Period (s)"], "W (kN)": weight,
                        "C or Cs": f["C or Cs"], "Dual R": dual[0], "Dual Ω": dual[1],
                        "Dual Cd": coefficient, "Dual V (kN)": base, "Wall R": wall[0], "Wall Ω": wall[1],
                        "Wall Cd": alternative / weight, "Wall V (kN)": alternative,
                        "Change (kN)": alternative - base, "Change (%)": 100 * (alternative / base - 1),
                        "Basis": "Table 5-2 rows 20 and 10. Fixed classification inputs except R and Ω. "
                                 "Confirm independent frame capacity. Force comparison only."})
        if len(scales) != 3 or len({r["Eccentricity"] for r in scales}) != 3:
            raise ValueError("Incomplete MRSM eccentricity set")
        for scale in scales:
            cqc = scale["Saved CQC (kN)"]
            ratio = max(1., base / cqc)
            delta = {"Gravity Δ (kN)": gravity, "W Δ (kN)": weight - f["W (kN)"],
                     "Rayleigh Δ (s)": tr - p["Rayleigh (s)"], "Adopted Δ (s)": adopted - f["Period (s)"],
                     "Cd W Δ (kN)": base - f["Saved (kN)"],
                     "ΣFi Δ (kN)": sum(r["Force (kN)"] for r in esm) - base,
                     "CQC Δ (kN)": scale["CQC (kN)"] - cqc,
                     "MRSM V Δ (kN)": cqc * ratio - scale["Scaled shear (kN)"],
                     "Displacement factor Δ": scale["Displacement factor"] - 1}
            # Numerical tolerances only. The material capacities and code limits are independent.
            matched = all(abs(x) <= (.001 if "(kN)" in k else 1e-6) for k, x in delta.items())
            audit.append({"State": state, "Axis": axis, "Eccentricity": scale["Eccentricity"],
                          "Arithmetic": "Matches" if matched else "Inspect", "Force factor": ratio,
                          "V (kN)": base, "Saved CQC (kN)": cqc, **delta})
    return {"Calculation audit": audit, "System benchmark": systems}


def tables(layout, data=None, joined=None):
    """Supply the viewer and exports with identical rows. [REF docs/source/components/ui/nbc_book.py.md]"""
    frozen = linear(layout)
    return {**nonlinear(layout, data, joined), **_reconcile(frozen), **frozen}


def policy():
    """Show the scope of the acceptance checks. [REF docs/source/components/ui/nbc_book.py.md]"""
    return [dict(zip(("Scope", "Quantity", "Review", "Source"), row)) for row in GUIDE]
