"""CHS406 net M45 result register and offline storey lookup.
[REF docs/validation/CHS406.md]
"""

import json
import shutil
from html import escape
from math import isclose, isfinite
from pathlib import Path

from components.inputs.output_contract import atomic_json
from components.nbc105 import chs406
from components.nbc105.chs457_net import wall_card
from components.nbc105.p28_linear import NAMES, require, rows, save, sha256_file

FOLDERS = (
    "Comparison",
    "Isolation",
    "Anchors",
    "BeamBars",
    "ColumnBars",
    "FVD",
    "Modes",
    "Plate",
    "Reactions45",
    "Transfer",
    "WallBars",
    "Ends",
    "Thickness",
    "Interface",
)
FORCES = ("Braces", "Initial", "Layouts", "Spectra")
NET_FOLDERS = ("Balance","Plate20","BraceEnds","Tcl20")


def asset(case, key):
    """Reject cross-layout links and stale receipts. [REF docs/validation/CHS406.md]"""
    name = case.root.name
    require(
        name in NAMES and case.root.parent.name in (chs406.SOURCE, chs406.SOURCE20),
        "Select a CHS406 M45 case",
    )
    current = case.root.parent.name == chs406.SOURCE20
    study = case.root.parent.with_name(chs406.NET20 if current else "CHS406_NET45")
    report = study / "REPORTS"
    folder = report / "ALL_LAYOUTS/Views"
    views = json.loads((folder / "Views.json").read_bytes())
    row = views["layouts"][name]
    trial = study / "Run" / name / "Trial.json"
    require(
        views["study"] == study.name
        and row["source_sha256"] == case.model_sha256
        and row["config_sha256"] == case.config_sha256
        and row["net_card"] == wall_card(45)
        and sha256_file(trial) == row["trial_sha256"],
        "Model or views changed. Refresh the CHS406 study.",
    )
    if current and key in ("Parts", "Use"):
        file = f"Revit20/{name}_{key}.ifc"
        require(sha256_file(folder / file) == row["files"][file], "Revit file changed")
        return folder / file
    if key in ("views", "ifc", "ospj", "osmodel"):
        file = "index.html" if key == "views" else name + "." + key
        digest = views["index_sha256"] if key == "views" else row["files"][file]
        require(sha256_file(folder / file) == digest, "Geometry file changed")
        return folder / file
    require(key in ("results", "bars", "fvd"), "Unrecognized action")
    proof = json.loads((report / "Receipt.json").read_bytes())
    require(
        proof["views"] == sha256_file(folder / "Views.json")
        and proof["runs"][name] == sha256_file(trial.parent / "Verified.json")
        and proof["files"]["index.html"] == sha256_file(report / "index.html"),
        "Stale analysis dashboard",
    )
    return report / "index.html"


def _peak(items, field):
    nums = [float(r[field]) for r in items]
    require(nums and all(isfinite(x) for x in nums), "Non-finite or missing demand")
    return max(nums)


def _read(study):
    def get(name):
        return rows(study / (name + ".csv"))

    data = {
        k: get(k)
        for k in (
            "Forces/Layouts",
            "Forces/Spectra",
            "Forces/Initial",
            "Forces/Braces",
            "Modes/Audit",
            "Reactions45/Summary",
            "BeamBars/Summary",
            "ColumnBars/Summary",
            "WallBars/Summary",
            "Anchors/Summary",
            "FVD/Comparisons",
            "FVD/Demands",
        )
    }
    result = []

    def by(k, n):
        return [r for r in data[k] if r.get("layout", r.get("model")) == n]

    for n in chs406.PRIORITY:
        [r] = by("Forces/Layouts", n)
        [a] = by("Reactions45/Summary", n)
        [c] = by("Anchors/Summary", n)
        [f] = by("FVD/Comparisons", n)
        base = study / "Run" / n
        spec = json.loads((base / "Trial.json").read_bytes())
        receipt = json.loads((base / "Verified.json").read_bytes())
        require(
            r["manifest"] == sha256_file(base / "Verified.json")
            and receipt["Trial.json"] == sha256_file(base / "Trial.json")
            and spec["comparison_sha256"] == r["model"]
            and spec["section_mm"] == chs406.section(study)
            and spec["wall_trial"] == wall_card(45)
            and a["trial"] == c["trial_sha256"] == r["trial"],
            "study identity",
        )
        spectrum = by("Forces/Spectra", n)
        audit = by("Modes/Audit", n)
        require(
            len(audit) == len(spectrum) == 12
            and len({(s["state"], s["axis"], s["ecc"]) for s in spectrum}) == 12
            and all(s["trial"] == r["trial"] for s in audit)
            and int(a["supports"]) == int(r["supports"]) == 32
            and int(a["signed_cases"]) == 34
            and int(r["static"]) == 36
            and len(by("Forces/Initial", n)) == 8
            and all(
                isclose(
                    float(s["scaled_kN"]),
                    float(s["raw_kN"]) * float(s["scale"]),
                    rel_tol=1e-8,
                )
                for s in spectrum
            ),
            "incomplete seismic schedule",
        )
        steel = by("Forces/Braces", n)
        dampers = by("FVD/Demands", n)
        require(
            len(steel) == int(r["steel"]) == int(f["braces"])
            and int(f["legs"])
            == int(r["dampers"])
            == sum(int(t["legs"]) for t in dampers),
            "assignment mismatch",
        )
        for action in (
            "gravity",
            "ULS_gravity",
            "ESM_ULS",
            "MRSM_ULS",
            "ESM_SLS",
            "MRSM_SLS",
        ):
            [b] = [z for z in by("BeamBars/Summary", n) if z["group"] == action]
            [col] = [z for z in by("ColumnBars/Summary", n) if z["action"] == action]
            [w] = [z for z in by("WallBars/Summary", n) if z["action"] == action]
            require(
                [
                    int(t)
                    for t in (
                        b["checked"],
                        col["checked"],
                        w["positions"],
                        c["checked"],
                    )
                ]
                == [1786, 450, 225, 100],
                "member coverage",
            )
            result.append(
                {
                    "layout": n,
                    "action": action,
                    "beam": b["peak"],
                    "common_link_peak": b["shared_link_peak"],
                    "common_link_flags": b["shared_link_flags"],
                    "column": col["peak"],
                    "wall_section": w["peak"],
                    "gross_shear": w["gross_index"],
                    "net_shear": w["net_index"],
                    "bonded_RC": w["bonded_RC_index"],
                    "web_steel": w["web_provision_index"],
                    "diagonal_area": c[action + "_peak"],
                    "brace_pin": _peak(steel, action + "_full") if steel else "",
                    "brace_face": _peak(steel, action + "_face") if steel else "",
                    "gross_over": w["gross_index_over"],
                    "brace_pin_over": sum(
                        float(t[action + "_full"]) > 1 for t in steel
                    ),
                    "release": "OPEN",
                }
            )
    return result


def _num(v, digits=3):
    if v == "":
        return "—"
    return f"{float(v):,.{digits}f}"


def _brace_ratio(count, value):
    if not int(count):
        require(value == "", "unexpected ratio without CHS members")
        return "N/A"
    require(value != "" and isfinite(float(value)), "missing CHS ratio")
    return _num(value, 4)


def _period_rows(records):
    """Confirm the workbook wall convention and §5.1 decision against each archived result."""
    for r in records:
        h = float(r["H_m"])
        require(isclose(h, 95.0), "check seismic height")
        for a, count, length, solid in (("X", 2, 12, 8), ("Y", 3, 6, 6)):
            aw = float(r[a + "_Aw_m2"])
            emp = float(r[a + "_empirical_s"])
            ray = float(r[a + "_rayleigh_s"])
            adopted = float(r[a + "_adopted_s"])
            cap = 1.25 * emp
            require(
                isclose(aw, count * 0.6 * solid * (0.2 + (length / h) ** 2))
                and isclose(emp, 0.075 * h**0.75 / aw**0.5)
                and ray > 0 and isfinite(ray) and isclose(adopted, min(ray, cap)),
                "check archived wall area and period " + r["layout"] + a,
            )
            yield (r["layout"], a, _num(aw, 5), _num(emp, 4), _num(cap, 4),
                   _num(ray, 4), _num(adopted, 4),
                   "Rayleigh" if ray <= cap else "Empirical cap")


def _table(head, data):
    def cells(tag, values):
        return (
            "<tr>"
            + "".join(f"<{tag}>{escape(str(s))}</{tag}>" for s in values)
            + "</tr>"
        )

    return (
        '<div class="grid"><table><thead>'
        + cells("th", head.split("|"))
        + "</thead><tbody>"
        + "".join(cells("td", r) for r in data)
        + "</tbody></table></div>"
    )


def _floor(get):
    beams, marks, cols, walls, coupling = [
        get(s)
        for s in (
            "BeamBars/Members",
            "BeamBars/Marks",
            "ColumnBars/Schedule",
            "WallBars/Schedule",
            "Anchors/Schedule",
        )
    ]

    def at(data, l, key="storey"):
        return [r for r in data if int(r[key]) == l]

    for l in range(1, 26):
        b, c, w, a = at(beams, l, "level"), at(cols, l), at(walls, l), at(coupling, l)
        require(list(map(len, [b, c, w, a])) == [30, 18, 9, 4], "floor inventory")
        used = {r[k] for r in b for k in ("start", "middle", "end") if r[k]}
        m = {r["mark"]: r for r in marks if r["mark"] in used}
        require(used == m.keys(), "beam schedule mismatch")
        body = (
            f'<article data-level="{l}"'
            + (" hidden" if l != 13 else "")
            + f"><h3>Storey {l} · Common reinforcement proposal</h3>"
        )
        body += _table(
            "Pier|Length|Vertical per face|Horizontal per face|Bars each end|Boundary hoops",
            (
                (
                    r["pier"],
                    r["length_mm"],
                    r["web_mm"] + " @ " + r["spacing_mm"],
                    r["horizontal_mm"] + " @ " + r["horizontal_pitch_mm"],
                    r["bars_each_end"]
                    + "Ø"
                    + r["end_mm"]
                    + (" + 4Ø" + r["extra_mm"] if r["extra_each_end"] != "0" else ""),
                    r["hoop_mm"] + " @ " + r["hoop_pitch_mm"],
                )
                for r in w
            ),
        )
        body += _table(
            "Coupling beam|Per diagonal|Angle °|Embed each end|Area ratio|Clearance target|Straight hoops",
            (
                (
                    r["member"],
                    r["each_diagonal_bars"] + "Ø" + r["db_mm"],
                    r["angle_deg"],
                    r["anchor_each_end_mm"],
                    _num(r["peak"]),
                    "Met" if r["vertical_target_ok"] == "True" else "Review",
                    "Review" if r["straight_hoop_path_ok"] != "True" else "Met",
                )
                for r in a
            ),
        )
        body += _table(
            "Column|Grid X, Y (m)|Side|Longitudinal|Links|PM ratio|Shear ratio",
            (
                (
                    r["column"],
                    r["x_m"] + ", " + r["y_m"],
                    r["size_mm"],
                    r["bars"] + "Ø" + r["bar_mm"],
                    r["legs"] + " × Ø" + r["hoop_mm"] + " @ " + r["pitch_mm"],
                    _num(r["pm_use"]),
                    _num(r["shear_use"]),
                )
                for r in c
            ),
        )
        body += _table(
            "Beam|Start|Middle|End|Links|Ratio",
            (
                (
                    r["beam"],
                    r["start"],
                    r["middle"] or "Continuous",
                    r["end"],
                    r["link_schedule"],
                    _num(r["envelope"], 4),
                )
                for r in b
            ),
        )
        body += _table(
            "Mark|Top|Bottom|Side each face|Straight Ld, top / bottom",
            (
                (
                    i,
                    r["top"],
                    r["bottom"],
                    r["side_each_face"],
                    r["top_Ld_mm"] + " / " + r["bottom_Ld_mm"],
                )
                for i, r in m.items()
            ),
        )
        yield body + "</article>"


def dashboard(folder, local=False):
    """Generate a self-contained schedule with links to row-level evidence. [REF docs/validation/CHS406.md]"""
    get = lambda k: rows(folder / (k + ".csv"))
    index = {r["layout"]: r for r in get("Forces/Layouts")}
    demands = get("FVD/Demands")
    checks = get("Checks")
    current = (folder/"Balance/Audit.csv").exists()
    content = [
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>M45 • Net wall comparison</title>
<style>
*{box-sizing:border-box}body{font:16px/1.5 system-ui;color:#16314a;background:#f3f6f8;margin:0}
main,header div,nav div{width:min(1220px,94%);margin:auto}header{background:#10304a;color:white;padding:28px 0}
header b{color:#72e0c4;letter-spacing:.09em}h1{margin:.25em 0;font-size:clamp(24px,4vw,40px)}h2,h3{margin:0 0 .6em}
nav{position:sticky;top:0;background:white;border-bottom:1px solid #ccd7e0;z-index:2}nav div{display:flex;overflow:auto;white-space:nowrap;gap:1.3em;padding:12px 2px}
a{color:#08626b;text-underline-offset:4px}nav a{font-weight:650}
section,article,tr{scroll-margin-top:75px}section{margin:22px auto;background:white;border:1px solid #d6e0e7;padding:clamp(12px,2vw,26px);border-radius:12px}
.grid{overflow:auto;margin:10px 0 20px}table{width:100%;font-size:14px;font-variant-numeric:tabular-nums;border-collapse:collapse;white-space:nowrap}
td,th{padding:8px 12px;border-bottom:1px solid #dae3ea;text-align:right}td:first-child,th:first-child{text-align:left}
th{background:#e6eff4}tr:target,tbody tr:hover{background:#dff5f1}.warn,.over{color:#8a3516;background:#fff0de;font-weight:600}.warn{padding:12px 16px;border-left:4px solid #d87525}
select{padding:6px 18px;font:inherit;margin-left:10px}article{margin-top:16px}summary{cursor:pointer}
.links{display:flex;gap:10px 22px;flex-wrap:wrap;font-size:14px}p{max-width:90ch}img{width:min(100%,960px);height:auto}
</style>
<header><div><b>DIRECT OPENSEESPY &nbsp; / &nbsp; 95 m · 25 STOREYS</b><h1>M45 &nbsp;·&nbsp; Net wall comparison</h1>
CHS 406.4 × 19.05 mm without ribs &nbsp; / &nbsp; 28 mm central plate &nbsp; / &nbsp; 572 mm concrete &nbsp; / &nbsp; 100 explicit coupling beams</div></header>
<nav><div><a href="#runs">Runs</a><a href="#compare">20 mm comparison</a><a href="#checks">Member checks</a><a href="#wall">Wall transfer</a><a href="#bars">Storey bars</a><a href="#fvd">FVD sizing</a><a href="#files">Evidence</a></div></nav><main>
<section id="runs"><h2>Seven completed linear analyses</h2><p class="warn">Design remains open. Review M1 braces, M3 wall shear and the anchorage details before adopting a common set.</p>
<p>Drifts are percentages of storey height. The first four rows are undamped references. Each run has 32 foundation supports. Gravity uses full live load. Seismic weight and stability preload are recorded independently.</p>"""
    ]
    if current:
        content[0] = (content[0].replace("406.4 × 19.05", "406.4 × 20")
                      .replace("Review M1 braces, M3 wall shear and the anchorage details before adopting a common set.",
                               "Review the current beam shear, M3 wall demand, anchorage and connection flags before adoption.")
                      .replace('<a href="#wall">', '<a href="#balance">Reaction checks</a><a href="#wall">'))
    if local:
        content.append(
            '<p class="links">'
            + "".join(
                f'<a href="ALL_LAYOUTS/Views/index.html#{n}">{n} in 3D</a>'
                for n in chs406.PRIORITY
            )
            + "</p>"
        )
    else:
        content.append(
            '<details><summary>View storey 13 in M6</summary><img alt="Storey 13 member assignments in M6" src="Floor13.png"></details>'
        )
    run = _table(
        "Layout|CHS|FVD|Gravity kN|Seismic kN|Max P-Δ|Min mass %|ULS ESM %|ULS MRSM %|SLS ESM %|SLS MRSM %",
        (
            (
                n,
                r["steel"],
                r["dampers"],
                _num(r["gravity_kN"], 1),
                _num(r["seismic_kN"], 1),
                _num(r["initial_ratio"], 4),
                _num(r["min_mass_pct"], 2),
                *(
                    _num(r[k])
                    for k in (
                        "uls_esm_pct",
                        "uls_mrsm_pct",
                        "sls_esm_pct",
                        "sls_mrsm_pct",
                    )
                ),
            )
            for n in chs406.PRIORITY
            for r in [index[n]]
        ),
    )
    for n in NAMES:
        run = run.replace("<tr><td>" + n + "</td>", f'<tr id="{n}"><td>{n}</td>')
    content.append(run)
    content.append(
        "<details><summary>84 spectra · base shear in kN, 40 modes and eccentricity cases</summary>"
        + _table(
            "Layout|State|Axis|Eccentricity|Empirical s|1.25 × emp. s|Rayleigh s|Adopted s|ESM|MRSM raw|Factor|MRSM scaled|Mass %|Drift check",
            (
                (
                    r["layout"],
                    r["state"],
                    r["axis"],
                    r["ecc"],
                    _num(r["empirical_s"], 4),
                    _num(1.25 * float(r["empirical_s"]), 4),
                    _num(r["rayleigh_s"], 4),
                    _num(r["period_s"], 4),
                    *(
                        _num(r[k])
                        for k in ("esm_kN", "raw_kN", "scale", "scaled_kN", "mass_pct")
                    ),
                    r["drift_check"],
                )
                for r in get("Forces/Spectra")
            ),
        )
        + "</details></section>"
    )
    content.append("""<section id="compare"><h2>Why the 20 mm results differ</h2>
<p>Claude’s saved common reinforcement design uses first-order forces and gross concrete stiffness. Read the unsatisfied counts for the indicated common-bar version below. Each archive marks approval false. Common cages share envelopes across the layouts.</p>""")
    archive = get("Comparison/Archive")
    if current:
        balance = get("Balance/Audit")
        applied = balance[0]["source"]
        residual = max(abs(float(r["base_error_kN"])) for r in balance)
        link = get("BeamBars/Summary")[0]
        content.append(f'<h3 id="balance">Reaction checks</h3><p>Across {len(balance)} spectra the maximum '
                       f'base shear difference was {residual:.6f} kN. Modal forces use gravity preload in the '
                       f'P-Delta tangent.</p><p class="warn">Archived slab assumption. '
                       f'{int(link["shared_link_flags"])} common shear and torsion flags, '
                       f'peak {float(link["shared_link_peak"]):.4f}. The action table lists flexure separately. '
                       'Recheck the floor mesh and brace pull before design use.</p>')
        require(all(r["archive"] == applied and r["design_sha256"]==index[r["layout"]]["reinforcement"]
                    for r in archive), "schedule version mismatch")
        content.append(f'<p class="warn">CHS20 common schedule {escape(applied)} · {archive[0]["beams_not_satisfied"]} beam zones flagged in the common design. The same zones recur across layouts. See the separate net-wall member checks below.</p>')
    require(
        [r["layout"] for r in archive] == list(NAMES)
        and all(r["braces_designed"] == index[r["layout"]]["steel"]
                and r["damper_legs"] == index[r["layout"]]["dampers"] for r in archive),
        "mismatched steel and damper counts",
    )
    content.append("""<p><b>CHS ratio</b> covers conventional steel braces only. N/A means zero such members.
M0 is the reference. M2 has 20 FVD legs in the damper model. Their host members are excluded from the linear steel check.
The FVD ratio is the greater force or stroke use from the archived eight-pair XY and YX study. See <a href="#fvd">FVD sizing</a> for the separate net-wall estimate. Connections and supports require their own checks.</p>""")
    content.append(
        _table(
            "20 mm|X adopted s|X kN|Y adopted s|Y kN|CHS legs|FVD legs|CHS ratio|FVD ratio|Unsatisfied|Approved",
            (
                (
                    r["layout"],
                    _num(r["X_adopted_s"]),
                    _num(r["X_base_shear_kN"], 1),
                    _num(r["Y_adopted_s"]),
                    _num(r["Y_base_shear_kN"], 1),
                    r["braces_designed"],
                    r["damper_legs"],
                    _brace_ratio(r["braces_designed"], r["braces_highest_use"]),
                    _num(r["FVD_use"], 4) if int(r["damper_legs"]) else "N/A",
                    sum(int(v) for k, v in r.items() if k.endswith("_not_satisfied")),
                    r["approved"],
                )
                for r in archive
            ),
        )
    )
    content.append(
        "<details><summary>Archived damper demand and proposed rating per leg</summary>"
        + _table("Layout|Storey|Legs|Demand kN|Rated kN|Stroke mm|Rated mm|Ratio",
                 ((r["layout"], r["FVD_storey"], r["damper_legs"],
                   *(_num(r["FVD_" + k], 2) for k in
                     ("design_force_kN", "rated_force_kN", "design_stroke_mm", "rated_stroke_mm")),
                   _num(r["FVD_use"], 4)) for r in archive if int(r["damper_legs"])))
        + "</details>"
    )
    content.append(
        """<h3 id="periods">20 mm study · ULS period selection</h3>
<p>NBC 105:2025 §§5.1–5.1.3, pp. 28–30. Adopt the smaller of the Rayleigh period and 1.25 × empirical period for the static reference. MRSM uses the computed modal periods. ULS ESM is a comparison for this 95 m building.</p>
<p><b>X</b> uses two 12 m wall lines, each with two 2 m openings and 8 m of solid wall.
<b>Y</b> uses three 6 m lines. The workbook uses 600 mm overall width for the area. Verify coupling across openings before relying on 12 m continuity.</p>
<p>A<sub>w</sub> = Σ A<sub>wi</sub> [0.2 + (L<sub>wi</sub>/H)²]. T<sub>emp</sub> = 0.075 H<sup>0.75</sup> / √A<sub>w</sub>.
Periods are in seconds. Selection uses unrounded values.</p>"""
        + _table("Layout|Axis|Aw m²|Empirical|1.25 × empirical|Rayleigh|Adopted|Governs",
                 _period_rows(archive))
    )
    content.append(
        "<h3>M1 · brace 1232 at the same Y base shear</h3><p>Face length 3.567 m gives 7,214 kN resistance. Pin length 4.841 m gives 6,839 kN. The adopted unsupported length depends on the actual restraint. Each row uses a 406.4 × 20 mm tube.</p>"
    )
    content.append(
        _table(
            "Concrete|P-Delta|Y base kN|Compression kN|Face ratio|Pin ratio",
            (
                (
                    r["RC"],
                    r["P_Delta"],
                    _num(r["base_Y_kN"], 2),
                    _num(r["compression_kN"], 2),
                    _num(r["face_ratio"], 5),
                    _num(r["pin_ratio"], 5),
                )
                for r in get("Isolation/M1")
            ),
        )
    )
    content.append(
        "<h3>M3 · Y12, bottom of storey 13, Y negative with negative eccentricity</h3><p>All three rows use the same Y base shear. The first plate contribution is inferred from stiffness. The replays recover the force in each layer from simultaneous cuts. The RC column uses concrete shear only. The total column assigns both forces to the gross concrete check as a conservative comparison.</p>"
    )
    content.append(
        _table(
            "Stiffness|Geometry|RC kN|Plate kN|Total kN|RC / 600|RC / 572|Total / 600",
            (
                (
                    r["wall_card"],
                    r["geometry"],
                    *(_num(r[k], 2) for k in ("RC_kN", "plate_kN", "total_kN")),
                    *(
                        _num(r[k], 4)
                        for k in ("RC_on_600", "RC_on_572", "total_on_600")
                    ),
                )
                for r in get("Comparison/M3")
            ),
        )
    )
    content.append(
        "<p class='warn'>Credit for steel requires verified composite transfer. The concrete checks cannot establish anchor, weld or buckling capacity.</p></section>"
    )
    content.append("""<section id="checks"><h2>Member demand / capacity</h2>
<p>ULS MRSM governs the seismic design study. ESM is the comparison. SLS entries compare forces against the same capacities. Serviceability still requires crack and deflection checks. Beam links and joint checks have separate tables.</p>""")
    for action in (
        "MRSM_ULS",
        "ESM_ULS",
        "gravity",
        "ULS_gravity",
        "ESM_SLS",
        "MRSM_SLS",
    ):
        content.append(
            ("<details open>" if action.endswith("_ULS") else "<details>")
            + "<summary>"
            + action.replace("_", " ")
            + "</summary>"
            + _table(
                "Layout|Beam|Column|Wall N–M & ends|Gross shear|Net, all V|Net, RC share|Web steel|CB area|CHS pin|CHS face",
                (
                    (
                        r["layout"],
                        *(
                            _num(r[k], 4)
                            for k in (
                                "beam",
                                "column",
                                "wall_section",
                                "gross_shear",
                                "net_shear",
                                "bonded_RC",
                                "web_steel",
                                "diagonal_area",
                            )
                        ),
                        _brace_ratio(index[r["layout"]]["steel"], r["brace_pin"]),
                        _brace_ratio(index[r["layout"]]["steel"], r["brace_face"]),
                    )
                    for r in checks
                    if r["action"] == action
                ),
            ).replace("<table>", '<table class="ratios">')
            + "</details>"
        )
    content.append(
        "<h3>Independent tube thickness reruns</h3><p>"
        + ("The seven primary runs use 20 mm tubes wherever CHS is present. The 19.05 mm rows are archived controls."
           if current else "The 20 mm tests apply to M1 and M3 only. The primary tables retain 19.05 mm throughout.")
        + " Full-pin and face lengths bracket the compression check. Connection restraint needs independent verification.</p>"
    )
    content.append(
        _table(
            "Layout|Tube mm|ESM ULS pin|Over|MRSM ULS pin|IS initial pin|Gravity kN",
            (
                (
                    r["layout"],
                    r["thickness_mm"],
                    _num(r["ESM_ULS_full"], 5),
                    r["ESM_ULS_full_flags"],
                    _num(r["MRSM_ULS_full"], 5),
                    _num(r["IS_INITIAL_full"]),
                    _num(r["gravity_kN"], 1),
                )
                for r in get("Thickness/Summary")
            ),
        )
    )
    content.append("""<p>IS 16700 §7.2(d) initial stability uses 1.2D + 0.5L ± 1.5E. Keep its amplified forces, the IS shear reference and the Annex B steel-frame sensitivity separate. A satisfactory initial drift ratio does not verify member strength under the amplified forces.</p></section>
<section id="wall"><h2>Storey 13 · Y wall transfer</h2><p>The recorded shear includes concrete, steel and any corner contribution at one face and sign. The net RC share assumes perfect bond. Diversion is the minimum shear the steel path would need to carry for the remaining 572 mm concrete. The implied thickness uses the current forces and would change the model if adopted.</p>""")
    content.append(
        _table(
            "Layout|Pier|Tube mm|Total kN|RC kN|Plate kN|Gross ratio|Min diversion kN|Min gross incl. plate mm",
            (
                (
                    r["layout"], r["pier"],
                    r["tube_mm"],
                    *(
                        _num(r[k], 4 if k == "gross_index" else 1)
                        for k in (
                            "total_kN",
                            "RC_kN",
                            "plate_kN",
                            "gross_index",
                            "need_kN",
                            "min_gross_mm_with_plate_at_fixed_V",
                        )
                    ),
                )
                for r in get("Interface/Storey13")
                if r["layout"] == "M3"
            ),
        )
    )
    content.append(
        "<h3>Foundation anchorage sensitivity</h3><p>Peak concrete pryout indices for 125 mm pitch. These use an independent 5,000 psi reference. Site foundation dimensions, reinforcement, failure surfaces and edge distances remain unverified.</p>"
    )
    anchors = get("Transfer/Summary")
    content.append(
        _table(
            "Embed mm|ESM ULS|MRSM ULS bound|IS initial",
            (
                (
                    d,
                    *(
                        _num(
                            _peak(
                                [
                                    r
                                    for r in anchors
                                    if r["action"] == g and int(r["embed_mm"]) == d
                                ],
                                "pryout_index",
                            )
                        )
                        for g in ("ESM_ULS", "MRSM_ULS_bound", "IS_INITIAL")
                    ),
                )
                for d in sorted({int(r["embed_mm"]) for r in anchors})
            ),
        )
    )
    content.append("""</section><section id="bars"><h2>Reinforcement by storey</h2>
<p>Dimensions in mm. Beam 480 × 1000, coupling beam 600 × 1500, two square column sizes, 600 walls and 140 slab. Each location uses the same schedule across all layouts. The 2 m end piers have L/t = 3.33 at 100 positions per layout. Openings stay fixed.</p>""")
    a = get("Anchors/Summary")[0]
    content.append(
        f'<p class="warn">Coupling beams · {a["trial_vertical_spacing_flags"]} positions miss the placement target. {a["straight_hoop_flags"]} have unresolved straight hoop paths. The proposed widths and development lengths are geometric trials.</p>'
    )
    [ends] = get("Ends/Summary")
    content.append(
        f"<p>Frame anchor trials · {ends['stub350_fit']} ends fit a 350 mm projection and {ends['stub400_needed']} need 400 mm. These add {_num(ends['stub_dead_kN'], 1)} kN before load factors. The runs exclude this addition. {ends['through_mismatch']} through ends and {ends['wall_ends']} wall ends need coordination. Only {ends['shifted_tie_routes']} joints fit the shifted tie trial.</p>"
    )
    content.append(
        '<label>Storey<select id="floor">'
        + "".join(
            "<option" + (" selected" if i == 13 else "") + f">{i}</option>"
            for i in range(1, 26)
        )
        + "</select></label>"
    )
    content.extend(_floor(get))
    content.append(
        """</section><section id="fvd"><h2>Fluid viscous dampers · reduced elastic study</h2><p>Per leg, Cd = 5,200 kN·(s/m)<sup>0.4</sup>, α = 0.4 and series stiffness 362,478.461 kN/m. Assumed rating 3,000 kN and 125 mm one-sided travel. Qualification requires the nonlinear suite, device testing and connection review.</p>"""
    )
    ref = {r["layout"]: r for r in get("FVD/Comparisons")}
    content.append(
        _table(
            "Layout|Reference|Storeys|Legs|Force kN|Travel mm|Force ratio|Stroke ratio",
            (
                (
                    n,
                    ref[n]["reference"],
                    ref[n]["FVD_storeys"],
                    r["legs"],
                    *(
                        _num(r[k], 2 if k.startswith("design") else 4)
                        for k in (
                            "design_force_kN",
                            "design_stroke_mm",
                            "force_use",
                            "stroke_use",
                        )
                    ),
                )
                for r in demands
                for n in [r["layout"]]
            ),
        )
    )
    content.append(
        '</section><section id="files"><h2>Evidence and full schedules</h2><p>Review initial stability, anchorage and connection assumptions individually. No nonlinear tower analysis is included.</p>'
    )
    for group in ("Forces", *FOLDERS, *(NET_FOLDERS if current else ())):
        content.append(
            "<h3>"
            + group
            + '</h3><div class="links">'
            + "".join(
                f'<a href="{group}/{p.name}">{p.stem}</a>'
                for p in sorted((folder / group).glob("*.csv"))
            )
            + "</div>"
        )
    content.append("""</section></main><script>
const f=document.querySelector('#floor');
f.onchange=()=>document.querySelectorAll('[data-level]').forEach(p=>p.hidden=p.dataset.level!==f.value);f.onchange();
document.querySelectorAll('.ratios td').forEach(c=>{if(Number(c.textContent)>1)c.classList.add('over')});
</script></html>""")
    (folder / "index.html").write_text(
        "\n".join(content), encoding="utf8", newline="\n"
    )


def publish(study):
    """Capture one coherent set of private results and view links. [REF docs/validation/CHS406.md]"""
    study = Path(study).resolve()
    target = study / "REPORTS"
    views = target / "ALL_LAYOUTS/Views/Views.json"
    ids = json.loads(views.read_bytes())["layouts"]
    for r in rows(study / "Forces/Layouts.csv"):
        n = r["layout"]
        require(
            ids[n]["trial_sha256"] == sha256_file(study / "Run" / n / "Trial.json")
            and ids[n]["source_sha256"] == r["model"]
            and ids[n]["config_sha256"] == r["config"],
            "unmatched geometry",
        )
    checks = _read(study)
    save(target / "Checks.csv", checks)
    files = [study / "Forces" / (s + ".csv") for s in FORCES]
    extra = ()
    if study.name == chs406.NET20:
        from components.nbc105 import net20_frames
        net20_frames.audit(study)
        extra = NET_FOLDERS
    for g in FOLDERS + extra:
        paths = sorted((study / g).glob("*.csv"))
        require(paths, "missing " + g)
        files.extend(paths)
    for src in files:
        dest = target / src.relative_to(study)
        dest.parent.mkdir(exist_ok=True)
        shutil.copyfile(src, dest)
    dashboard(target, local=True)
    hashes = {
        p: sha256_file(target / p)
        for p in [
            "index.html",
            "Checks.csv",
            *(f.relative_to(study).as_posix() for f in files),
        ]
    }
    atomic_json(
        target / "Receipt.json",
        {
            "views": sha256_file(views),
            "files": hashes,
            "runs": {
                n: sha256_file(study / "Run" / n / "Verified.json") for n in NAMES
            },
        },
    )
    return target
