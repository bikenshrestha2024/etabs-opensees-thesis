"""Separate, hash-bound release review for the R90 trial.
[REF docs/validation/P25_BOUNDARY.md] No structural release is implied.
"""

import json
from collections import Counter
from html import escape
from pathlib import Path

from components.nbc105 import p25_ribs
from components.nbc105.p25 import require, sha256_file
from components.nbc105.p25_h6 import FY, RY, _read, _write, bucket
from components.validation.report_folder import TOGETHER, reports_root

LAYOUTS = tuple(f"M{i}" for i in range(7))


def widths(width):
    """Only one horizontal cut, never add vertically stacked bays in series. [REF docs/source/components/nbc105/p25_boundary_review.py.md]"""
    return {2000: 1250, 4000: 2500, 6000: 4650}[width]


def cuts(batch):
    """Compare the plate and boundary forces at the pier cuts. [REF docs/source/components/nbc105/p25_boundary_review.py.md]"""
    folder = batch / "review"
    piers = _read(folder / "Piers.csv")
    cases = _read(folder / "Plate.csv")
    rows = []
    for name in LAYOUTS:
        sizes = {
            r["member"]: int(float(r["length_mm"]))
            for r in piers
            if r["layout"] == name
        }
        require(
            Counter(sizes.values()) == {2000: 100, 4000: 50, 6000: 75}, "fixed openings"
        )
        peaks = {r["case"]: r["peak_proxy_MPa"] for r in cases if r["layout"] == name}
        for row in bucket(
            name,
            sorted(batch.glob(f"matched/{name}_*/*/*/Plate_cuts.npz")),
            peaks,
            sizes,
        ):
            clear = widths(row["width_mm"])
            nominal = 0.6 * FY * 25 * clear / 1000
            # Forces from continuous P25 shells, capacity based on trimmed trial only.
            for k in (
                "conditional_phi_Vn_kN",
                "conditional_steel_V_use",
                "studs_both_faces",
            ):
                row.pop(k)
            row.update(
                clear_mm=clear,
                phiVn_kN=0.90 * nominal,
                expected_kN=RY * nominal,
                reference_force_over_trial_capacity=row["max_steel_V_kN"]
                / (0.90 * nominal),
            )
            rows.append(row)
    require(len(rows) == 1575, "partial pier screen")
    return rows


def summary(batch, steel):
    """One row per layout with the governing results. [REF docs/source/components/nbc105/p25_boundary_review.py.md]"""
    def read(key):
        return _read(batch / "review" / (key + ".csv"))

    files = {
        k: read(k)
        for k in (
            "Coverage",
            "Response",
            "Proposed_checks",
            "Proposed_Annex_B",
            "Proposed_IS",
            "Proposed_net_shear",
            "Diagonal_trial",
            "Rib_forces",
            "FVD_reference",
        )
    }
    files["rise"] = _read(batch / "Rise.csv")
    bars = _read(batch / "IFC/Rise_contacts.csv")
    require(
        len(bars) == len({bar["global_id"] for bar in bars}) == 2880
        and len({bar["beam"] for bar in bars}) == 100,
        "incomplete straight anchorage study",
    )
    clashes = sum(int(bar["steel_contacts"]) > 0 for bar in bars)
    stud_alerts = sum(int(bar["stud_contacts"]) > 0 for bar in bars)
    files["cuts"] = steel
    files["geometry"] = _read(batch / "IFC/Manifest.csv")
    files["native"] = _read(batch / "Native_gravity.csv")
    for name in LAYOUTS:

        def grab(key, name=name):
            return [r for r in files[key] if r["layout"] == name]

        (cfg,) = grab("Coverage")
        (geo,) = grab("geometry")
        (native,) = grab("native")
        spec = json.loads((batch / name / "Plate.json").read_bytes())
        require(
            "boundary_trial" in spec
            and spec["model"] == geo["model"]
            and spec["config"] == geo["config"]
            and int(native["supports"]) == 32
            and abs(float(native["python_gravity_kN"]) - float(cfg["gravity_kN"]))
            < 0.005,
            "wrong model, supports or trial",
        )
        braces, dampers = int(cfg["BRACE"]), int(cfg["FVD_sites"])
        require(
            (int(geo["steel_legs"]), int(geo["fvd_axes"])) == (braces, dampers)
            and sum(int(r["legs"]) for r in grab("FVD_reference")) == dampers
            and len(grab("Rib_forces")) == 3 * braces,
            "layout or physical leg mismatch",
        )
        rows = grab("Proposed_checks")
        require(
            len(rows) == 25 * (4 + bool(braces))
            and len(grab("Diagonal_trial")) == 100
            and len(grab("Response")) == 8
            and len(grab("Proposed_net_shear")) == 675
            and len(grab("Proposed_IS")) == 1625,
            "incomplete checks",
        )
        result = {
            "layout": name,
            "braces": braces,
            "fvd_sites": dampers,
            "gravity_kN": cfg["gravity_kN"],
            "seismic_kN": cfg["seismic_kN"],
            "member_checks": sum(int(r["checked"]) for r in rows),
            "force_flags": sum(int(r["checked"]) - int(r["passed"]) for r in rows),
            "steel_cut_peak": max(
                float(r["reference_force_over_trial_capacity"]) for r in grab("cuts")
            ),
            "diagonal_flags": sum(
                int(r["proposed_flags"]) for r in grab("Diagonal_trial")
            ),
            "net_RC_flags": sum(
                r["result"] != "CHECKED" for r in grab("Proposed_net_shear")
            ),
            "short_arm_exceptions": sum(
                int(r["width_mm"]) == 2000 for r in grab("cuts")
            ),
            "straight_bar_steel_hits": clashes,
            "straight_bar_stud_alerts": stud_alerts,
            "legacy_roof_contacts": int(geo["roof_combined"]),
            "tube_contacts": int(geo["tube_hits"]),
            "rib_contacts": int(geo["rib_hits"]),
        }
        for group in (
            "RC beams",
            "RC columns",
            "Steel braces",
            "Shear wall piers",
            "Coupling beams",
        ):
            result[group] = max(
                (float(r["highest_use"]) for r in rows if r["group"] == group),
                default=None,
            )
        # Replace only the paired coupling entries and retain the original count.
        original = {r["member"] for r in grab("Diagonal_trial")}
        require(
            len(original) == 100
            and result["diagonal_flags"]
            == sum(
                int(r["checked"]) - int(r["passed"])
                for r in rows
                if r["group"] == "Coupling beams"
            ),
            "diagonal case reconciliation",
        )
        for delta, label in [(-2, "minus2"), (0, "nominal"), (2, "plus2")]:
            checks = [r for r in grab("rise") if int(r["offset_mm"]) == delta]
            require(
                len(checks) == 100
                and {r["member"] for r in checks} == original
                and all(int(r["pairs"]) == 25 for r in checks),
                "incomplete diagonal replay",
            )
            result[label + "_coupling_peak"] = max(float(r["use"]) for r in checks)
            result[label + "_force_flags"] = (
                result["force_flags"]
                - result["diagonal_flags"]
                + sum(int(r["proposed_flags"]) for r in checks)
            )
            result[label + "_dim_flags"] = sum(
                r["dimension_area_screen"] != "WITHIN" for r in checks
            )
        for width in (0, 90, 100):
            result["full_length_IS_rib_" + str(width)] = max(
                (
                    float(r["IS_full_use"])
                    for r in grab("Rib_forces")
                    if int(r["rib_mm"]) == width
                ),
                default=None,
            )
        for method in ("ESM", "MRSM"):
            result["Annex_B_" + method] = sum(
                r["result"] == "FLAG"
                for r in grab("Proposed_Annex_B")
                if r["method"] == method
            )
            result["IS_depth_" + method] = sum(
                float(r["depth_use"]) > 1
                for r in grab("Proposed_IS")
                if r["method"] == method
            )
            for state in ("ULS", "SLS"):
                result[f"{method}_{state}_pct"] = max(
                    float(r[method + "_pct"])
                    for r in grab("Response")
                    if r["state"] == state
                )
        result["release"] = "OPEN"
        yield result


def page(case):
    """Reject stale reports, incomplete bundles and changed studies. [REF docs/source/components/nbc105/p25_boundary_review.py.md]"""
    try:
        parent = reports_root(case.root) / TOGETHER
        evidence = max(
            parent.glob("Boundary25*/Evidence.json"),
            key=lambda f: f.stat().st_mtime_ns,
            default=None,
        )
        if evidence is None or evidence.parent.resolve().parent != parent.resolve():
            return None
        folder = evidence.parent
        records = json.loads((folder / "Evidence.json").read_bytes())
        if records["cases"][case.root.name] != [case.model_sha256, case.config_sha256]:
            return None
        keys = {
            "index.html",
            "Layouts.csv",
            "review/Snapshot.json",
            "IFC/index.html",
            "IFC/Rise_contacts.csv",
            "IFC/Rise.ifc",
            "Restraint/Slip.csv",
            "Joints/Shear.csv",
        }
        if not keys.issubset(records["files"]):
            return None
        for name, digest in records["files"].items():
            file = (folder / name).resolve()
            if not file.is_relative_to(folder.resolve()) or sha256_file(file) != digest:
                return None
        return folder / "index.html"
    except (KeyError, TypeError, ValueError, OSError):
        return None


def build(batch):
    """Write all review tables of a finished batch. [REF docs/source/components/nbc105/p25_boundary_review.py.md]"""
    batch = Path(batch).resolve()
    from components.nbc105 import p25_joints, p25_restraint, p25_slip
    from components.nbc105.p25_boundary_run import takeoff

    root = batch.parents[2]
    require(
        batch.parent == reports_root(root / "M0") / TOGETHER
        and batch.name.startswith("Boundary25"),
        "expected Boundary25 location",
    )
    manifest = json.loads((batch / "review/Snapshot.json").read_bytes())
    for k, v in manifest["files"].items():
        require(sha256_file(batch / "review" / k) == v, "review changed")
    cases = {}
    for name in LAYOUTS:
        d = manifest["study"][name]
        cases[name] = [d["model"], d["config"]]
        for ext, key in ((".py", "python"), (".tcl", "tcl")):
            require(
                sha256_file(batch / name / (name + ext)) == d[key], "script changed"
            )
        require(
            sha256_file(batch / name / "Plate.json") == d["spec"],
            "quantity basis changed",
        )
    p25_joints.write(batch / "Joints")
    p25_restraint.write(batch / "Restraint")
    p25_slip.write(batch / "Restraint")
    _write(batch, "Classification", list(p25_ribs.classification()))
    _write(
        batch,
        "Takeoff",
        [
            dict(
                axis=a,
                line_mm=v,
                start_mm=u,
                storey=z,
                **{
                    key + "_m3": row[key]
                    for key in ("BOX", "JAMB", "RAIL", "P25", "STUD")
                },
            )
            for (a, v, u, z), row in sorted(takeoff().items())
        ],
    )
    steel = cuts(batch)
    _write(batch, "Clear_width", steel)
    layouts = list(summary(batch, steel))
    _write(batch, "Layouts", layouts)
    (batch / "index.html").write_text(html(layouts), encoding="utf8")
    targets = [
        *batch.glob("*.csv"),
        batch / "index.html",
        batch / "review/Snapshot.json",
        batch / "review/Members.html",
        *batch.glob("review/*.csv"),
        *batch.glob("IFC/*.*"),
        *batch.glob("Joints/*.csv"),
        *batch.glob("Restraint/*.csv"),
        *batch.glob("M?/*.tcl"),
        *batch.glob("M?/*.py"),
    ]
    records = {
        "cases": cases,
        "files": {p.relative_to(batch).as_posix(): sha256_file(p) for p in targets},
    }
    (batch / "Evidence.json").write_text(json.dumps(records, indent=2), encoding="utf8")
    return layouts


def html(rows, private=True):
    """Offline page of the review tables. [REF docs/source/components/nbc105/p25_boundary_review.py.md]"""
    def link(dest, label):
        return f'<a href="{dest}">{escape(label)}</a>'

    links = [
        ("Layouts.csv", "All results"),
        ("IFC/Rise_contacts.csv", "Revised bar contacts"),
        ("review/Response.csv", "Drift and scaling"),
        ("Native_gravity.csv", "Tcl gravity cross-check"),
        ("review/Coverage.csv", "Recorders"),
    ]
    if private:
        links.extend(
            [
                ("IFC/index.html", "Revit · link IFC"),
                ("IFC/Rise.ifc", "Revised bars · IFC"),
                ("review/Members.html", "Member detail"),
            ]
        )
    else:
        links.append(("IFC/Legs.csv", "Brace locations"))

    def table(columns):
        head = "".join(f"<th>{escape(title)}</th>" for key, title in columns)
        body = ""
        for row in rows:
            cells = []
            for key, _ in columns:
                val = row[key]
                pretty = (
                    "—"
                    if val is None or val == ""
                    else f"{val:.4f}"
                    if isinstance(val, float)
                    else str(val)
                )
                cells.append(f"<td>{escape(pretty)}</td>")
            body += "<tr>" + "".join(cells) + "</tr>"
        return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

    def section(title, items):
        return f"<h3>{title}</h3>" + " ".join(link(k, v) for k, v in items)

    files = ""
    if private:
        files = section(
            "Mass trial scripts",
            [
                (f"{m}/{m}.{ext}", f"{m}.{ext}")
                for m in LAYOUTS
                for ext in ("py", "tcl")
            ],
        )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>R90 / P25 • Boundary study</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f3f5f7;color:#192f44;font:16px/1.5 'Segoe UI',Arial,sans-serif}}
header{{background:#102e43;color:white;padding:25px 5vw}}main{{max-width:1190px;margin:auto;padding:24px}}
h1,h2,h3,p{{margin:0 0 .7em}}h2{{font-size:22px;margin-top:1.4em}}h3{{font-size:17px;margin-top:1em}}
b,.tab{{color:#00675f}}strong{{color:#ffd49b}}a{{display:inline-block;color:#005380;text-underline-offset:3px;padding:4px 13px 4px 0}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(325px,100%),1fr));gap:18px;margin-top:18px}}
article{{background:white;padding:18px;border-top:4px solid #00857b}}svg{{display:block;max-width:100%;margin:0 auto 15px}}
.scroll{{overflow:auto}}table{{width:100%;border-collapse:collapse;text-align:right;background:white;font-variant-numeric:tabular-nums}}
td,th{{white-space:nowrap;padding:7px 12px;border-bottom:1px solid #d5dee3}}th{{background:#daeaee;font-size:14px}}td:first-child,th:first-child{{text-align:left;font-weight:600}}.note{{padding:14px 16px;background:#ffefd9;border-left:4px solid #b25b00;margin:18px 0}}small{{font-size:14px}}</style>
<header><small>R90 &nbsp; / &nbsp; M0–M6 &nbsp; / &nbsp; FIXED OPENINGS</small><h1>Wall plates and brace ribs</h1>
<strong>Design release open</strong> · Boundary weight applied to the P25 reference stiffness. No nonlinear acceptance.</header>
<main><nav>{" ".join(link(k, v) for k, v in links)}</nav>
<div class="grid"><article><h3>Wall cross-section • 600 mm</h3>
<svg viewBox="0 0 400 136" width="400" role="img" aria-label="25 mm wall plate centred between two concrete leaves">
<rect x="20" y="13" width="360" height="83" fill="#dce9ec"/><rect x="192.5" y="13" width="15" height="83" fill="#b65416"/>
<path d="M85 35H192.5 M85 29V41 M85 72H192.5 M85 66V78 M315 35H207.5 M315 29V41 M315 72H207.5 M315 66V78" stroke="#1b475e" stroke-width="4"/>
<g text-anchor="middle" fill="#133f50" font-size="16"><text x="100" y="120">287.5</text><text x="200" y="120">25</text><text x="300" y="120">287.5</text></g></svg>
<p>One centred web between boundaries, 12.5 mm each side of the wall axis. Keep every opening and explicit RC coupling beam clear. Two tiers per storey, 850 panels per tower.</p>
{link("Restraint/Panels.csv", "XYZ panel schedule")} {link("Takeoff.csv", "Steel quantities")}</article>
<article><h3>Inverted V • SHS 350 × 350 × 16 mm</h3>
<svg viewBox="0 0 400 136" width="400" role="img" aria-label="Square steel tube with four centred external ribs">
<rect x="158.25" y="26.25" width="83.5" height="83.5" fill="none" stroke="#1b475e" stroke-width="4"/>
<path d="M200 1.75V24.25 M200 111.75V134.25 M133.75 68H156.25 M243.75 68H266.25" stroke="#b65416" stroke-width="3.5"/>
<text x="275" y="62" fill="#133f50">90 × 14</text><text x="275" y="82" fill="#133f50">each face</text></svg>
<p>Four full-length external ribs at face centres. Centroids at ±220 mm on the local axes. Outside envelope 530 × 530 mm. FVD axes have no ribs.</p>
{link("IFC/Legs.csv", "Legs and end conflicts")} {link("review/Rib_forces.csv", "Brace alternatives")} {link("Classification.csv", "Ductility")}</article></div>
<h2>Common reinforcement • peak ratios</h2>
{table([("layout", "Model"), ("RC beams", "Beams"), ("RC columns", "Columns"), ("Steel braces", "Braces"), ("Shear wall piers", "Piers"), ("nominal_coupling_peak", "Coupling"), ("nominal_force_flags", "Force flags"), ("fvd_sites", "FVD sites")])}
<p>{link("Rise.csv", "Revised diagonals")} · 694 mm rise below the roof, 294 mm at the roof, over 2,000 mm. The first schedule and ±2 mm checks follow.</p>
{table([("layout", "Model"), ("Coupling beams", "First ratio"), ("force_flags", "First flags"), ("minus2_coupling_peak", "−2 mm"), ("nominal_coupling_peak", "Proposed"), ("plus2_coupling_peak", "+2 mm"), ("nominal_dim_flags", "2D flags")])}
<p><small>Peak checked force ratios rounded to four decimals. Flags use unrounded values. A dash means absent. FVD ratings come from the earlier reduced model. The static and modal runs provide no device acceptance.</small></p>
<div class="note"><b>Separate limits.</b> The assumed edge restraint clears the elastic plate screen. The connector load-sharing, anchorage, joint and cage checks remain open. 100 local pier proportions per tower remain exceptions. In the revised 3D trial, {rows[0]["straight_bar_steel_hits"]:,} of 2,880 straight bars intersect steel and {rows[0]["straight_bar_stud_alerts"]:,} have stud alerts across 100 openings in the common geometry. The 2D check covers only cage spacing. The optional end cuts require new gussets and force transfer.</div>
<h2>Component checks and comparisons</h2>
{table([("layout", "Model"), ("steel_cut_peak", "Plate shear¹"), ("diagonal_flags", "First diagonal flags"), ("net_RC_flags", "RC shear flags"), ("Annex_B_ESM", "Annex B · ESM"), ("Annex_B_MRSM", "Annex B · MRSM"), ("IS_depth_ESM", "IS · ESM"), ("IS_depth_MRSM", "IS · MRSM")])}
<p><small>¹ Reference shell shear divided by conditional clear-width resistance. IS counts use depth_use &gt; 1. Annex B counts are separate adjacent-member sensitivities. See raw files for sign and state.</small></p>
{section("Force and reinforcement tables", [(f"review/{k}.csv", v) for k, v in [("Proposed_checks", "First schedule"), ("Proposed_beams", "Beams"), ("Proposed_columns", "Columns"), ("Proposed_joints", "RC joints"), ("Proposed_boundary", "Wall bars"), ("Diagonal_trial", "First diagonals"), ("Proposed_net_shear", "Wall shear"), ("FVD_reference", "FVD reference"), ("Proposed_Annex_B", "Annex B"), ("Proposed_IS", "IS shear")]])}
{section("Plate, anchors and steel load path", [("Clear_width.csv", "All cuts")] + [(f"Restraint/{k}.csv", k.replace("_", " ")) for k in ("Buckling", "Connectors", "Tension", "Slip", "Grid_sensitivity", "Anchor_limits")] + [(f"Joints/{k}.csv", k.replace("_", " ")) for k in ("Stiffness", "Slenderness", "Shear", "MomentRatio", "VBE_Sensitivity", "PanelZone")])}
{files}<p><small>Research comparison under NBC 105:2025. Initial P–Δ per IS 16700 §7.2(d). Supplementary steel screens per AISC 341-22 §H6 and AISC 360-22. All dimensions in mm.</small></p></main></html>"""


if __name__ == "__main__":
    import sys

    build(Path(sys.argv[1]))
