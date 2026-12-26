"""Join independent CHS builds and keep R84 histories separate from the linear trial.
[REF docs/validation/CHS457.md]
"""

import json
import shutil
from datetime import datetime, timezone
from html import escape
from pathlib import Path

from components.nbc105 import chs457_forces as ff
from components.nbc105.p28_linear import NAMES, require, rows, sha256_file


def _table(headers, series):
    heading = "".join('<th scope="col">' + escape(str(k)) + "</th>" for k in headers)
    body = "".join(
        "<tr>" + "".join("<td>" + escape(str(x)) + "</td>" for x in row) + "</tr>"
        for row in series
    )
    return f'<div class="scroll"><table><thead><tr>{heading}</tr></thead><tbody>{body}</tbody></table></div>'


def _views(out):
    layouts = rows(out / "Forces/Layouts.csv")
    require([r["layout"] for r in layouts] == list(NAMES), "layout set")
    frames = rows(out / "Forces/Members.csv")
    braces = rows(out / "Forces/Braces.csv")
    walls = rows(out / "Modes/WallChecks.csv")
    require(
        len(braces) == sum(ff.trial.LEGS.values())
        and len(frames) == 147
        and len(walls) == 7 * 225 * 7,
        "incomplete screens",
    )
    for d in layouts:
        n = d["layout"]
        require(
            int(d["steel"]) == ff.trial.LEGS[n]
            and int(d["dampers"]) == ff.DEVICES[n]
            and int(d["supports"]) == 32,
            "layout mismatch",
        )
    response = _table(
        [
            "Layout",
            "CHS",
            "FVD",
            "D + L · kN",
            "P–Δ max ratio",
            "Modes · min mass",
            "ESM ULS",
            "MRSM ULS",
            "ESM SLS",
            "MRSM SLS",
        ],
        (
            [
                r["layout"],
                r["steel"],
                r["dampers"],
                f"{float(r['gravity_kN']):,.2f}",
                f"{float(r['initial_ratio']):.4f}",
                f"{float(r['min_mass_pct']):.2f}%",
            ]
            + [
                f"{float(r[k + '_pct']):.3f}%"
                for k in ("uls_esm", "uls_mrsm", "sls_esm", "sls_mrsm")
            ]
            for r in layouts
        ),
    )
    table = []
    for name in NAMES:
        for action in ("MRSM_ULS", "ESM_ULS"):
            f = {
                r["family"]: r
                for r in frames
                if r["layout"] == name and r["action"] == action
            }
            b = [float(r[action + "_full"]) for r in braces if r["layout"] == name]
            w = [r for r in walls if r["layout"] == name and r["action"] == action]
            require(
                len(w) == 225 and len(f) == 3 and len(b) == ff.trial.LEGS[name],
                "layout counts",
            )
            table.append(
                [name, action.replace("_ULS", "")]
                + [
                    f"{float(f[k]['peak']):.4f} · {f[k]['over']}"
                    for k in ("beams", "columns", "coupling_beams")
                ]
                + [f"{max(b):.4f}" if b else "—"]
                + [
                    f"{max(float(r[k]) for r in w):.4f}"
                    for k in ("gross_index", "plate_V_index", "IS_fixed_reference")
                ]
            )
    strength = _table(
        [
            "Layout",
            "ULS",
            "Beam zones",
            "Columns",
            "Coupling",
            "CHS",
            "Wall gross",
            "Plate V",
            "IS ref.",
        ],
        table,
    )
    history = []
    for r in rows(out / "History/Runs.csv"):
        if r["current_R84"] != "True" or r["issue"]:
            continue

        def fmt(key, digits, r=r):
            return f"{float(r[key]):.{digits}f}" if r[key] else "—"

        history.append(
            [
                r["layout"],
                r["event"],
                r["orientation"],
                r["status"].replace("_", " "),
                fmt("achieved_s", 3),
                r["peak_beam"],
                fmt("max_rotation_rad", 8),
                fmt("max_plateau_use", 6),
                r["main_over"] or "—",
            ]
        )
    return (
        response,
        strength,
        _table(
            [
                "Layout",
                "Record",
                "Axis",
                "Receipt",
                "Time · s",
                "Beam",
                "Peak · rad",
                "Max ratio",
                "Flags",
            ],
            history,
        ),
    )


DETAILS = {
    "Frame": (
        "Common beam schedule and wall exceptions",
        ("Summary", "Schedule", "Joints", "Columns", "Ends", "Flags", "Walls"),
    ),
    "Coupling": ("Explicit coupling beams", ("Summary", "Flags", "Schedule", "Checks")),
    "Brace": (
        "Brace product and connection trials",
        ("Summary", "Sections", "Legs", "Transition", "Collector"),
    ),
    "Plate": (
        "P28 anchor and connector trials",
        ("Summary", "Cuts", "Anchorage", "Connectors", "Qi", "Development"),
    ),
}


def _details(out):
    if not any((out / f).exists() for f in DETAILS):
        return ""
    for folder, (_, names) in DETAILS.items():
        require(
            all((out / folder / (f + ".csv")).is_file() for f in names),
            "incomplete detail tables",
        )

    def indexed(folder, count):
        data = rows(out / folder / "Summary.csv")
        by_key = {(r["layout"], r["action"]): r for r in data}
        require(
            len(data) == len(by_key) == count and {k[0] for k in by_key} == set(NAMES),
            "detail coverage",
        )
        return by_key

    beams = indexed("Frame", 42)
    coupling = indexed("Coupling", 49)
    brace_rows = rows(out / "Brace/Summary.csv")
    brace = {r["layout"]: r for r in brace_rows}
    require(
        len(brace_rows) == len(NAMES) and set(brace) == set(NAMES),
        "missing brace layout",
    )
    plates = [
        r
        for r in rows(out / "Plate/Summary.csv")
        if r["embed_mm"] == "2400" and r["pitch_mm"] == "125"
    ]
    require(
        len(plates) == 49 and len({(r["layout"], r["action"]) for r in plates}) == 49,
        "incomplete anchor summary",
    )
    wall = rows(out / "Frame/Walls.csv")
    require(len(wall) == 6, "wall sensitivity changed")
    series = []
    for name in NAMES:

        def change(r):
            return f"{r['baseline_over']} → {r['trial_over']}"

        anchor = max(
            float(r["steel_interaction"]) for r in plates if r["layout"] == name
        )
        steel = brace[name]["ESM_ULS"]
        series.append(
            [
                name,
                change(beams[name, "ESM_ULS"]),
                change(beams[name, "ESM_SLS"]),
                change(coupling[name, "ESM_ULS"]),
                sum(r["layout"] == name for r in wall),
                f"{float(steel):.4f}" if steel else "—",
                f"{anchor:.3f}",
            ]
        )
    matrix = _table(
        [
            "Layout",
            "Beam ULS",
            "Beam SLS",
            "Coupling ULS",
            "Wall ULS",
            "CHS ULS",
            "Anchor steel",
        ],
        series,
    )
    links = "".join(
        f'<a href="{folder}/Summary.csv">{folder} summary</a>' for folder in DETAILS
    )
    return f"""<section id="details"><h2>Reinforcement and connections · trial</h2>
<p>Arrows count ESM flags before and after changing bars under identical actions. Wall ULS counts gross stress flags. CHS ULS is the ESM axial index on nominal A1085 geometry. Anchor steel is the peak interaction for the 2,400 mm extension at 125 mm pitch across all actions, including the separate initial case.</p>
{matrix}
<p><b>Still open</b> · M3 and M5 wall stress, tube transition and collector transfer, stud groups, concrete failure, hook confinement and cage tolerances. The initial IS and Annex B reviews remain separate. The overlay adds no weight to the saved analyses.</p>
{links}<a href="Frame/Walls.csv">Wall redesign</a><a href="Frame/Ends.csv">Hook projections</a>
<a href="Coupling/Schedule.csv">Diagonal bars</a><a href="Brace/Transition.csv">Yoke</a>
<a href="Brace/Collector.csv">Collector alternatives</a><a href="Plate/Anchorage.csv">Anchor groups</a></section>"""


def _more(out):
    if not (out / "Recheck").is_dir():
        return {}
    from components.nbc105 import chs457_recheck

    tables = chs457_recheck.links()
    from components.nbc105 import chs457_bars
    if any((out / key).exists() for key in chs457_bars.links()):
        tables.update(chs457_bars.links())
    for folder, (_, names) in tables.items():
        require(
            all((out / folder / (s + ".csv")).is_file() for s in names),
            f"incomplete comparison {folder}",
        )
    return tables


def _material_views(out):
    from components.nbc105 import chs457_net

    studio = out.parent / "StudioNet60"
    revit = out.parent / "Revit/Net60"
    manifests = [studio / "Views.json", revit / "Net60.json"]
    projects, ifc = [json.loads(p.read_bytes()) for p in manifests]
    require(
        projects["solver_wall_card"] == chs457_net.wall_card()
        and set(projects["layouts"]) == set(NAMES),
        "changed M60 trial",
    )
    studio_files = {"index.html": projects["index_sha256"]}
    for layout, editions in projects["layouts"].items():
        require(set(editions) == {"OpenSeesPy", "Tcl"}, "missing Studio edition")
        for key, record in editions.items():
            suffix = "osmodel" if key == "OpenSeesPy" else "ospj"
            name = f"CHS457_NET60_{layout}_P28_View_{key}.{suffix}"
            require(record["name"] == name, "wrong M60 project")
            studio_files[name] = record["sha256"]
    require(
        set(ifc["files"])
        == {
            "index.html",
            *(f"Net60_{n}.{ext}" for n in NAMES for ext in ("ifc", "csv")),
        },
        "missing M60 IFC or schedule",
    )
    for folder, files in ((studio, studio_files), (revit, ifc["files"])):
        require(
            all(sha256_file(folder / name) == digest for name, digest in files.items()),
            "changed M60 views",
        )
    return [sha256_file(p) for p in manifests]


def dashboard(out, local=False):
    """Render only the audited CSVs and explicit evidence boundaries. [REF docs/validation/CHS457.md]"""
    response, strength, history = _views(out)
    details = _details(out)
    detail_link = '<a href="#details">Detail trials</a>' if details else ""
    extra = _more(out)
    comparison = ""
    if extra:
        from components.nbc105 import chs457_recheck

        require(bool(details), "missing reference tables")
        comparison = chs457_recheck.render(out, _table, local)
        detail_link = '<a href="#rerun">M60 comparison</a><a href="#wall-bars">Wall bars &amp; reactions</a>' + detail_link
    if "WallBars" in extra:
        from components.nbc105 import chs457_bars
        comparison = chs457_bars.render(out, _table) + comparison
        detail_link = '<a href="#m45-bars">M45 bars by storey</a>' + detail_link
    evidence = ""
    for category, title in [
        ("Forces", "Linear actions"),
        ("Modes", "Mode-wise wall cuts"),
        ("Walls", "Static wall cuts"),
        ("Connections", "Connection trials"),
        ("History", "R84 history records"),
        *(
            (folder, title)
            for folder, (title, _) in {**DETAILS, **extra}.items()
            if details
        ),
    ]:
        links = "".join(
            f'<a href="{category}/{p.name}">{escape(p.stem.replace("_", " "))}</a>'
            for p in sorted((out / category).glob("*.csv"))
        )
        evidence += f"<h3>{title}</h3>{links}"
    when = escape((out / "As_of.txt").read_text().strip())
    review = (
        '<a href="../Revit/index.html">Studio projects &amp; Revit IFC ↗</a>'
        if local
        else '<a href="../../../VIVA/13_READING_LIST.md">Thesis papers ↗</a>'
    )
    evidence_root = (
        (Path(__file__).resolve().parents[2] / "VIVA").as_uri()
        if local
        else "../../../VIVA"
    )
    evidence += f'<h3>Thesis evidence</h3><a href="{escape(evidence_root)}/14_EVIDENCE.md">26 papers and model checks</a>'
    if details:
        evidence += f'<a href="{escape(evidence_root)}/15_MOTIONS.md">Spectrum, damping and brace flexibility</a>'
        evidence += f'<a href="{escape(evidence_root)}/../docs/validation/CHS457_DETAIL.md">Assumptions and remaining issues</a>'
    text = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CHS 457 · Linear comparison</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f2f5f8;color:#132d42;font:16px/1.55 system-ui,sans-serif}}
main{{max-width:1220px;margin:auto;padding:clamp(12px,3vw,36px)}}header,section{{padding:clamp(12px,2vw,26px);border:1px solid #d8e3ec;background:white;margin:0 0 18px;border-radius:12px}}
header{{background:#102c43;color:white}}h1,h2,h3,p{{margin:0 0 14px}}h1{{font-size:clamp(23px,4vw,38px)}}h2{{font-size:22px}}h3{{font-size:16px;margin-top:12px}}p{{max-width:96ch}}small{{color:#a1d8d9;letter-spacing:1px}}a{{display:inline-block;color:#075e6a;padding:6px 12px;background:#e6f5f5;border-radius:6px;margin:2px}}.scroll{{overflow-x:auto;margin-bottom:16px}}
table{{width:100%;font-size:14px;white-space:nowrap;border-collapse:collapse;text-align:right;font-variant-numeric:tabular-nums}}td,th{{padding:8px 10px;border-bottom:1px solid #dde6ed}}th{{background:#e9f0f6}}tr:nth-child(even){{background:#f6f9fc}}th:first-child,td:first-child{{text-align:left;position:sticky;left:0;background:#e9f0f6}}aside{{border-left:4px solid #c07127;padding:12px;background:#fff4df;color:#582902;margin:12px 0}}
#bars-floor{{padding:8px;font:inherit;border:1px solid #90abba;border-radius:6px}}#m45-bars summary{{cursor:pointer;color:#075e6a;font-weight:600}}#m45-bars [hidden]{{display:none}}
</style><main><header><small>DIRECT OPENSEESPY &nbsp; / &nbsp; M0–M6 &nbsp; / &nbsp; {when}</small>
<h1>Rib-free CHS 457.2 × 19.05 mm</h1>
<p>480 × 1000 beams · 1100 and 1250 square columns · 140 slab · 600 wall with centred 28 plate · 600 × 1500 explicit coupling beams. Dimensions in mm. M0 and M2 have no active steel braces.</p>
{detail_link}<a href="#forces">Member checks</a><a href="#events">R84 records</a><a href="#data">Data files</a>{review}</header>
{comparison}<section><h2>M45 reference · Linear response</h2>{response}
<p>Drift is the largest of X and Y. The initial stability check uses 1.2D + 0.5L ± 1.5E. The spectrum scale applies to forces only. Each stiffness profile uses 40 modes.</p></section>
<section id="forces"><h2>M45 member checks · design review open</h2>
<p>Beam, column and coupling cells give the largest index followed by the count above one. MRSM uses the gravity preload plus scaled component bounds. ULS ESM is a comparison. Use the data files for gravity, SLS and initial stability.</p>{strength}
<p>CHS assumes full pin length. The plate column checks steel shear alone. Gross wall demand includes steel and concrete. IS uses the saved reference limits separately. See WallChecks for net concrete and steel interaction. Annex B capacity design, independent frame resistance and final detailing remain separate.</p>
<aside>One 12 mm perimeter fillet is inadequate at the trial connection target. The two-fork concept needs verified sharing, collector anchorage and cyclic rotation. The solver shares nodes between the plate and wall. Individual stud forces need a calibrated interface model. Fixed opening and plate junction checks remain open.</aside>
<p>Cd 5200, α 0.4 is the historical FVD candidate. Device ends in the connection table use the earlier reduced study. The linear trial gives no new device force or stroke rating.</p></section>
{details}<section id="events"><h2>Saved R84 history records · square braces only</h2>{history}
<p>Each row is one attempt. Short windows and unfinished records cannot qualify a layout. Beam rotation is slip divided by clear span. A displayed 0.07 can be the rounded ratio to a softening reference. The largest rotation and largest ratio can occur on different members. See Hinges for the pair from each member.</p></section>
<section id="data"><h2>Evidence files</h2>{evidence}</section></main></html>"""
    (out / "index.html").write_bytes(text.encode("utf8"))


def publish(study):
    """Bind geometry, histories, connection records and linear receipts. [REF docs/validation/CHS457.md]"""
    out = study / "REPORTS/ALL_LAYOUTS/CHS457"
    out.mkdir(parents=True, exist_ok=True)
    rev = out.parent / "Revit/Revit.json"
    layouts = json.loads(rev.read_bytes())["layouts"]
    for r in rows(study / "Forces/Layouts.csv"):
        name = r["layout"]
        record = layouts[name]
        require(
            (r["model"], r["config"], r["reference"], r["source_config"])
            == (
                record["model"],
                record["config"],
                record["reference_model"],
                record["reference_config"],
            )
            and abs(float(r["preload_kN"]) - record["preload_kN"]) < 0.01,
            "Revit mismatch",
        )
        require(
            sha256_file(study / "Run" / name / "Verified.json") == r["manifest"],
            "changed solver evidence",
        )
    require(
        {
            r["CHS457_sha256"]
            for r in rows(study / "Connections/Summary.csv")
            if r["detail"] == "CHS457"
        }
        == {sha256_file(study / "Forces/Braces.csv")},
        "connection actions",
    )
    extra = _more(study)
    require(extra or not (out / "Recheck").exists(), "stale rerun")
    require("WallBars" in extra or not (out / "WallBars").exists(), "stale M45 schedules")
    views = _material_views(out) if extra else []
    if _details(study):
        for folder, (_, names) in {**DETAILS, **extra}.items():
            sub = out / folder
            sub.mkdir(exist_ok=True)
            for title in names:
                path = study / folder / (title + ".csv")
                shutil.copyfile(path, sub / path.name)
    else:
        require(not any((out / key).exists() for key in DETAILS), "stale detail tables")
    for category in ("Forces", "Modes", "Walls", "History", "Connections"):
        sub = out / category
        sub.mkdir(exist_ok=True)
        for p in (study / category).glob("*.csv"):
            shutil.copyfile(p, sub / p.name)
    (out / "As_of.txt").write_text(
        datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
    dashboard(out, local=True)
    lock = {
        str(p.relative_to(out).as_posix()): sha256_file(p)
        for p in out.rglob("*")
        if p.is_file() and p.name != "Receipt.json"
    }
    (out / "Receipt.json").write_text(
        json.dumps({"files": lock, "revit": sha256_file(rev), "views": views}, indent=2)
    )
    return out


def page(case):
    """Refuse a stale or mixed model or report. [REF docs/validation/CHS457.md]"""
    study = case.root.parent
    trial = study.name == "CHS457"
    require(
        trial or study.name == "Common480_SHS350x16_R84x15_P28", "select R84 or CHS457"
    )
    out = study.with_name("CHS457") / "REPORTS/ALL_LAYOUTS/CHS457"
    lock = json.loads((out / "Receipt.json").read_bytes())
    rev = out.parent / "Revit"
    require(
        sha256_file(rev / "Revit.json") == lock["revit"]
        and sha256_file(rev / "index.html")
        == json.loads((rev / "Revit.json").read_bytes())["files"]["index.html"],
        "changed Revit report",
    )
    require(
        {"index.html", "Forces/Layouts.csv"} <= set(lock["files"]), "incomplete report"
    )
    for rel, digest in lock["files"].items():
        path = (out / rel).resolve()
        require(
            path.is_relative_to(out.resolve()) and sha256_file(path) == digest,
            "changed report",
        )
    if lock.get("views") or "Recheck/Matched.csv" in lock["files"]:
        require(lock.get("views") == _material_views(out), "changed M60 manifests")
    names = ("model", "config") if trial else ("reference", "source_config")
    match = [
        r for r in rows(out / "Forces/Layouts.csv") if r["layout"] == case.root.name
    ]
    require(
        len(match) == 1
        and tuple(match[0][k] for k in names)
        == (case.model_sha256, case.config_sha256),
        "CHS457 study does not match the selected layout",
    )
    if (out / "Frame").is_dir():
        overlay = "Trial_ends_and_base.ifc"
        require(
            sha256_file(rev / overlay)
            == json.loads((rev / "Revit.json").read_bytes())["files"][overlay],
            "changed trial overlay",
        )
    return out / "index.html"
