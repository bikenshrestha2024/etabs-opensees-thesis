"""Read the retained R90 sizing only for the case and leg geometry used in that study.
[REF docs/source/components/sections/retained_fvd.py.md]
"""
import csv
import hashlib
import json
from pathlib import Path

from components.model.common_sections import DAMPER
from components.model.damper_hosts import review_path
from components.shared.file_hashing import sha256_file

BUNDLE = Path("REPORTS/STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453")
REPORT = Path(__file__).resolve().parents[2] / BUNDLE
SELECTION_SHA = "969b93ab646708fb7c1b6de797f800beb028e285741928da5815d8bac5b73142"


def selection(case):
    """Return None for other studies. Refuse to apply archived demands to modified inputs. [REF docs/source/components/sections/retained_fvd.py.md]"""
    from components.model.outrigger_layout import LOADS

    path = REPORT / "Selection.csv"
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    if hashlib.sha256(text.encode()).hexdigest() != SELECTION_SHA:
        raise ValueError("Restore the published R90 selection table before using its results.")
    row = next((q for q in csv.DictReader(text.splitlines()) if q["layout"] == Path(case.root).name
                and q["model"] == case.model_sha256 and q["config"] == case.config_sha256), None)
    if not row:
        return None
    if sha256_file(case.root / LOADS) != row["loads"]:
        raise ValueError("R90 load audit changed. Review the saved sizing.")
    if int(row["legs"]):
        review = json.loads(review_path(case.root, case.model_sha256).read_bytes())
        identity = review["identity"]
        data = json.dumps(review["proposed"], sort_keys=True, separators=(",", ":")).encode()
        if (identity["model_sha256"] != case.model_sha256 or identity["config_sha256"] != case.config_sha256
                or review["layout"] != row["layout"] or review["selected"] != DAMPER
                or any(float(row[k]) != v for k, v in DAMPER.items())
                or review["active"] is not False or hashlib.sha256(data).hexdigest() != row["placement"]):
            raise ValueError("R90 device parameters or work points changed. Review the saved sizing.")
    return row


def study_layout(case):
    """Identity and member counts of a layout that both Studios and the standalone scripts can show in full; None for other models.

    This includes the retained and pinned P28 studies and layouts with current sections. Archived results stay with the retained study: use ``selection``.
    [REF docs/source/components/sections/retained_fvd.py.md]
    """
    from components.model.common_sections import case_differences
    from components.model.damper_hosts import find_hosts
    from components.model.outrigger_layout import LOADS

    row = selection(case)
    if row:
        return row
    if case_differences(case.root) and case_differences(case.root, former=True):
        # The archived R84 study still opens. Only the archived P28 R90 identities
        # can reopen their own scripts. Never apply old FVD sizing to a new case.
        from components.ui.r90_plated_ifc import _matches
        if not _matches(case):
            return None
    config = json.loads(case.config_path.read_bytes())
    layout = config.get("outrigger_layout") or {}
    hosts = set(find_hosts(case.root, model_sha256=case.model_sha256, config_sha256=case.config_sha256, layout=layout)["frames"])
    if not config.get("elastic_wall_edge_plan") or bool(layout.get("damped")) != bool(hosts):
        return None
    braces = [f for f in case.payload["frames"] if f["category"] == "BRACE" and str(f["object"]) not in hosts]
    return dict(layout=Path(case.root).name, model=case.model_sha256, config=case.config_sha256, loads=sha256_file(case.root / LOADS),
                braces=len(braces), legs=len(hosts))


def column_review(row):
    """Read the published linear proposal only for the matching M5 snapshot. [REF docs/source/components/sections/retained_fvd.py.md]"""
    if row["layout"] != "M5":
        return []
    path = REPORT / "R90Columns.csv"
    if not path.is_file():
        raise ValueError("Restore the M5 column replay from the R90 bundle.")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        data = list(csv.DictReader(stream))
    if len(data) != 48 or any(r["model"] != row["model"] or r["config"] != row["config"]
                             or r["loads"] != row["loads"] for r in data):
        raise ValueError("M5 replay and retained model disagree.")
    transfer = [r for r in data if r["storey"] == "12"]
    if {(r["method"], r["column"]) for r in transfer} != {
            (method, tag) for method in ("ESM", "MRSM") for tag in ("90", "110")}:
        raise ValueError("Incomplete M5 transfer review.")
    return transfer


def label(row):
    """Keep ordinary results and the full brace sensitivity visible together. [REF docs/source/components/sections/retained_fvd.py.md]"""
    if not int(row["legs"]):
        checks = column_review(row)
        if checks:
            def peak(method, key):
                return max(float(r[key]) for r in checks if r["method"] == method)
            return (f"M5 · no FVDs · #90 / #110 · {checks[0]['proposed']} · MRSM {peak('MRSM', 'ordinary_use'):.3f}"
                    f" · Annex B ×2.75 MRSM {peak('MRSM', 'before_capped'):.3f} → {peak('MRSM', 'envelope_use'):.3f}"
                    f" · ESM ×2.75 {peak('ESM', 'envelope_use'):.3f}")
        return f"{row['layout']} · no FVDs"
    return (f"{row['layout']} · {row['legs']} FVDs · Cd {row['Cd']} · reduced sizing per leg "
            f"{float(row['design_kN']):,.1f} kN · {float(row['travel_mm']):.2f} mm")


def grid():
    """Use the refined envelope for the retained row of the coarse sweep. [REF docs/source/components/sections/retained_fvd.py.md]"""
    with (REPORT / "Envelope.csv").open(encoding="utf-8-sig", newline="") as f:
        envelope = {r["layout"]: r for r in csv.DictReader(f)}
    with (REPORT / "Sweep.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            cd = int(row["cd"])
            chosen = envelope[row["layout"]] if cd == DAMPER["Cd"] else {}
            force = float(chosen.get("design_kN", row["design_force_kN"]))
            stroke = float(chosen.get("travel_mm", row["design_stroke_mm"]))
            yield dict(layout=row["layout"], cd=cd, drift=float(row["max_drift_percent"]),
                       force=float(row["peak_force_kN"]), travel=stroke, reserve=force,
                       margin=3000 - force, eligible=force <= 3000 and stroke <= 125)


def sensitivities(row):
    """Published comparisons for a matched R90 layout. [REF docs/validation/R90_FIXED_SECTIONS.md]"""
    with (REPORT / "FixedSections.csv").open(encoding="utf-8-sig", newline="") as stream:
        return next(v for v in csv.DictReader(stream) if v["layout"] == row["layout"])


def check_label(row):
    """Avoid conflating the two screens with ordinary strength. [REF docs/validation/R90_FIXED_SECTIONS.md]"""
    v = sensitivities(row)
    return (f"Diagonal peak {v['peak']} · Annex B ESM {v['B_ESM']} flags · "
            f"IS MRSM {v['IS_MRSM_pier']} piers / {v['IS_MRSM_beam']} beams")


def open_report(case, *, checks=False):
    """Recheck the current case before opening the archived seven-layout comparison. [REF docs/source/components/sections/retained_fvd.py.md]"""
    import webbrowser
    page = REPORT / ("Checks.html" if checks else "Review.html")
    if not selection(case) or not page.is_file():
        raise ValueError("No matching R90 report for this case.")
    webbrowser.open(page.as_uri())


def summary_rows(root, sources):
    """Only attach sizing when the direct table covers the seven matching exports. [REF docs/source/components/sections/retained_fvd.py.md]"""
    from components.ui.opensees_studio_case import load_case
    from components.model.outrigger_layout import PRESETS

    if {(s["layout"], s["state"], s["axis"]) for s in sources} != {
            (m, state, axis) for m in PRESETS for state in ("ULS", "SLS") for axis in "XY"}:
        return []
    rows = []
    for layout in PRESETS:
        case = load_case(root / layout)
        match = selection(case)
        if not match or any(s["model"] != match["model"] or s["config"] != match["config"]
                            for s in sources if s["layout"] == layout):
            return []
        rows.append(dict(layout=layout, steel_braces=int(match["braces"]), legs=int(match["legs"]),
                         **{k: float(match[k]) if match[k] else "" for k in
                            ("Cd", "K", "alpha", "peak_kN", "stroke_mm", "design_kN", "travel_mm")}))
    return rows


def linear_evidence(row):
    """Expose the reviewed references in both editions. [REF docs/validation/R90_HISTORY_LINKS.md]"""
    def own(name):
        with (REPORT / name).open(encoding="utf-8-sig", newline="") as stream:
            return [q for q in csv.DictReader(stream) if q["layout"] == row["layout"]]
    assignment, = own("Assigned.csv")
    scaling = own("Scaling.csv")
    if (any(assignment[k] != row[v] for k, v in (("legs", "legs"), ("steel", "braces")))
            or len(scaling) != 12 or {(q["state"], q["case"]) for q in scaling} != {
                (s, a + "_" + e) for s in ("ULS", "SLS") for a in "XY" for e in ("E0", "Eplus", "Eminus")}):
        raise ValueError("Restore the matching R90 assignments and force factors.")
    return dict(assignment=assignment, scaling=scaling, history="Direct OpenSeesPy · controls only",
                pinching="TESTED (P07) by default, D80_FIT specimen sensitivity available")
