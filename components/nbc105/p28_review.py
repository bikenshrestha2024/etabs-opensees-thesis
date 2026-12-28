"""Whole-building evidence and offline comparison. [REF docs/validation/P28_LINEAR.md]"""

import json
from collections import defaultdict
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from shutil import copyfile

from components.nbc105.p28_linear import BASE, NAMES, TRIALS, require, rows, save
from components.shared.file_hashing import sha256_file
from components.ui.r90_plated_ifc import PINS, _matches
from components.validation.report_folder import TOGETHER, reports_root


def aggregate(batch, out):
    """Join the member checks of all layouts and trials. [REF docs/validation/P28_LINEAR.md]"""
    tables = defaultdict(list)
    expected = {(BASE, n) for n in NAMES} | {
        (t, n) for n in ("M1", "M6") for t in TRIALS
    }
    for trial, n in sorted(expected):
        folder = batch / "review" / trial / n
        data = rows(folder / "Checks.csv")
        families = {"walls": 225, "coupling_beams": 100, "columns": 450, "beams": 1750}
        legs = (0, 20, 0, 56, 36, 112, 72)[NAMES.index(n)]
        if legs:
            families["braces"] = legs
        require(
            len(data) == len(families) * 25
            and all(
                r["layout"] == n
                and r["trial"] == trial
                and families.get(r["family"]) == int(r["checked"])
                for r in data
            )
            and len({(r["family"], r["pair"]) for r in data}) == len(data)
            and len({r["pair"] for r in data}) == 25,
            "incomplete member review",
        )
        for path in sorted(folder.glob("*.csv")):
            items = rows(path)
            require(
                all(r["layout"] == n and r.get("trial", trial) == trial for r in items),
                "mixed layouts",
            )
            tables[path.stem].extend(items)
    require(
        sum(int(r["checked"]) for r in tables["Checks"] if r["trial"] == BASE)
        == 449275,
        "unexpected member count",
    )
    require(
        len(tables["Identity"]) == 7
        and all(
            PINS[r["layout"]][:2] == (r["model"], r["config"])
            for r in tables["Identity"]
        ),
        "wrong model",
    )
    for key, count in {
        "Roof": 60,
        "Net_wall": 16875,
        "Response": 56,
        "Trial_scale": 64,
        "FVD": 3,
        "Schedule": 17,
        "Braces": 888,
        "Annex_B": 1184,
        "IS": 11375,
    }.items():
        require(len(tables[key]) == count, f"incomplete {key}")
    require(
        sum(int(r["over"]) for r in tables["Checks"])
        == sum(float(r["use"]) > 1 for r in tables["Flags"]),
        "missing flags",
    )
    for k, items in tables.items():
        if items:
            save(out / (k + ".csv"), items)


def table(head, body):
    """HTML table from a header and rows. [REF docs/validation/P28_LINEAR.md]"""
    def line(tag, values):
        return (
            "<tr>"
            + "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in values)
            + "</tr>"
        )

    return (
        '<div class="scroll"><table><thead>'
        + line("th", head)
        + "</thead><tbody>"
        + "".join(line("td", v) for v in body)
        + "</tbody></table></div>"
    )


def dashboard(out, private=True):
    """Offline page of the review tables. [REF docs/validation/P28_LINEAR.md]"""
    def get(name):
        path = out / (name + ".csv")
        return rows(path) if path.is_file() else []

    checks = get("Checks")
    flags = get("Flags")
    response = get("Response")
    baseline = [r for r in checks if r["trial"] == BASE]

    def total(data, k="over"):
        return sum(int(r[k]) for r in data)

    def peak(data, k="peak"):
        return max(float(r[k]) for r in data)

    def links(*files):
        return (
            "<nav>"
            + "".join(
                f'<a href="{f}">{escape(Path(f).stem.replace("_", " "))}</a>'
                for f in files
                if (out / f).is_file()
            )
            + "</nav>"
        )

    def csvlinks(*names):
        return links(*[k + ".csv" for k in names])

    by_layout = []
    for info in get("Identity"):
        n = info["layout"]
        sample = [r for r in response if r["layout"] == n]
        drifts = [
            f"{peak([r for r in sample if r['state'] == s], method + '_pct'):.3f}"
            for method in ("ESM", "MRSM")
            for s in ("ULS", "SLS")
        ]
        subset = [r for r in baseline if r["layout"] == n]
        by_layout.append(
            [
                n,
                info["steel"],
                info["dampers"],
                f"{float(sample[0]['gravity_kN']):,.0f}",
                *drifts,
                f"{peak(subset):.5f}",
                total(subset),
                total(subset, "proposed_over"),
            ]
        )
    base_grid = table(
        [
            "Layout",
            "Braces",
            "FVDs",
            "D + L · kN",
            "ESM ULS",
            "ESM SLS",
            "MRSM ULS",
            "MRSM SLS",
            "Peak ratio",
            "Flags",
            "Revised flags",
        ],
        by_layout,
    )
    scenarios = []
    for n in ("M1", "M6"):
        for t in (BASE, *TRIALS):
            sample = [r for r in checks if (r["layout"], r["trial"]) == (n, t)]
            distinct = {
                (r["family"], r["member"])
                for r in flags
                if (r["layout"], r["trial"]) == (n, t) and float(r["use"]) > 1
            }
            scenarios.append(
                [
                    n,
                    t,
                    *[
                        f"{peak([r for r in sample if r['family'] == family]):.5f}"
                        for family in (
                            "braces",
                            "walls",
                            "coupling_beams",
                            "beams",
                            "columns",
                        )
                    ],
                    total(sample),
                    len(distinct),
                ]
            )
    interaction = table(
        [
            "Layout",
            "Trial",
            "Brace",
            "Pier",
            "Coupling",
            "Beam",
            "Column",
            "Flags",
            "Distinct IDs",
        ],
        scenarios,
    )
    channels = {
        "BRACE": "P_kN",
        "PIER": "V_in_kN",
        "COUPLING_BEAM": "V_in_kN",
        "BEAM": "My_kNm",
        "COLUMN": "Mz_kNm",
    }
    forces = table(
        [
            "Layout",
            "Family",
            "ID",
            "Component",
            "P28",
            "R70",
            "Brace50",
            "Plate50",
            "Both50",
        ],
        [
            [
                r["layout"],
                r["family"],
                r["member"],
                r["component"],
                f"{float(r['P28']):,.1f}",
                *[f"{float(r[t + '_change_pct']):+.2f}%" for t in TRIALS],
            ]
            for r in get("Interaction")
            if r["state"] == "ULS"
            and r["method"] == "MRSM"
            and channels.get(r["family"]) == r["component"]
        ],
    )
    path_rows = []
    frame = get("Transfer_floor")
    for layout, brace in (("M1", "1239"), ("M6", "1242")):
        for family, component in channels.items():
            sample = [
                r
                for r in frame
                if r["layout"] == layout
                and r["state"] == "ULS"
                and r["method"] == "ESM"
                and r["family"] == family
                and r["component"] == component
                and (family != "BRACE" or r["member"] == brace)
            ]
            selected = max(sample, key=lambda r: abs(float(r[BASE])))
            path_rows.append(
                [
                    layout,
                    family,
                    selected["member"],
                    selected["component"],
                    *[f"{float(selected[t]):+,.1f}" for t in (BASE, *TRIALS)],
                ]
            )
    linked = table(
        [
            "Layout",
            "Family",
            "ID",
            "Local action",
            "P28",
            "R70",
            "Brace50",
            "Plate50",
            "Both50",
        ],
        path_rows,
    )
    history = []
    peaks = get("History/Peaks")
    for run in get("History/Runs"):
        if run["status"] not in ("WINDOW", "FULL"):
            continue

        def value(k, run=run):
            x = [r for r in peaks if r["run"] == run["run"] and r["check"] == k]
            return f"{peak(x, 'use'):.3f}" if x else "—"

        history.append(
            [
                run["layout"],
                run["event"],
                run["orientation"],
                run["state"],
                run["status"],
                f"{float(run['achieved_s']):.2f} / {float(run['full_s']):.2f}",
                *[
                    value(k)
                    for k in (
                        "brace_shortening",
                        "beam_shear",
                        "column_shear",
                        "wall_shear_pier",
                        "coupling_turn",
                    )
                ],
                run["main_over"],
            ]
        )
    history_grid = (
        table(
            [
                "Layout",
                "Event",
                "Axes",
                "State",
                "Scope",
                "Seconds",
                "Brace Δ",
                "Beam V",
                "Column V",
                "Pier V",
                "Coupling θ",
                "Flags",
            ],
            history,
        )
        if history
        else "<p>No completed records.</p>"
    )
    geometry = (
        '<nav><a href="../R90_P28_IFC/index.html">Revit hosts and plates</a><a href="Anchorage/P28_Cages.ifc">Roof option · cages</a><a href="Connectors/Studs.ifc">Stud grid</a></nav>'
        if private
        else ""
    )
    annex = get("Annex_B")
    net = get("Net_wall")
    recording = get("Recorders/Coverage")
    source_date = (out / "As_of.txt").read_text().strip()
    markup = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>P28 · Whole building</title>
<style>body{{margin:0;background:#f3f6f9;color:#132d43;font:16px/1.52 system-ui}}main{{max-width:1160px;margin:auto;padding:2vw}}header,section{{background:white;padding:clamp(15px,2vw,32px);margin:16px 0;border-radius:12px}}header{{background:#123750;color:white}}h1,h2{{margin:0 0 12px;line-height:1.24}}h1{{font-size:clamp(26px,3vw,40px)}}header small{{color:#94e1d9;letter-spacing:1px}}p{{max-width:94ch}}strong{{color:#963710}}header strong{{color:#ffce95}}nav{{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0 0}}a{{background:#e7f3f5;color:#075461;padding:5px 10px;border-radius:5px;font-size:14px}}.scroll{{overflow:auto}}table{{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums;white-space:nowrap}}td,th{{padding:8px;text-align:right;border-bottom:1px solid #dde6ed}}th{{color:#105166;background:#e7f3f5}}tr:nth-child(even){{background:#f4f8fb}}td:first-child,th:first-child{{text-align:left;font-weight:600}}@media print{{.scroll{{overflow:visible}}main,section{{padding:0}}td,th{{font-size:10px;padding:3px}}}}</style>
<main><header><small>M0 – M6 &nbsp; / &nbsp; OPENSEESPY &nbsp; / &nbsp; {escape(source_date)}</small>
<h1>How the frame and plated core share demand</h1>
28 mm centred plate · SHS 350 × 350 × 16 with four 90 × 14 ribs · explicit coupling beams · Cd 5200 where fitted
<p><strong>Engineering review open.</strong> {total(baseline):,} exceedances in {total(baseline, "checked"):,} baseline member and zone checks. Local buckling, dynamic demands and connector transfer remain separate decisions.</p></header>
<section><h2>Gravity, P–Δ and peak drift</h2><p>Drift in percent, maximum over both directions and eccentricities. ULS ESM provides the comparison. MRSM governs the project review. Revised flags use the roof cage option.</p>
{base_grid}<p>The peak ratio uses the saved reinforcement, rounded to five decimals. Counts use unrounded values. Joint, slab and FVD rows come from saved schedules. Dynamic device qualification remains open.</p>
{csvlinks("Response", "Identity", "Checks", "Schedule", "FVD", "Roof")}</section>
<section><h2>What changes when the load path softens?</h2>
<p>Each cell shows the largest ratio for that family across states and cases. R70 changes the ribs to 70 × 18 mm. Brace50 and Plate50 halve the indicated elastic stiffness at fixed weight. Both50 combines them. These are sensitivity tests. They do not simulate measured buckling or slip.</p>
{interaction}<p>One beam can have several reinforcement zones and load pairs. Distinct IDs collapse repeated flags. Gross-section checks and the separate net wall shear screen have different scopes.</p>
{csvlinks("Flags", "Trial_scale", "Braces", "Net_wall")}
<h2 style="margin-top:28px">Force changes at the same cuts</h2><p>Each row holds the P28 ULS MRSM controlling section, end and case pair fixed. Entries show percentage changes from its baseline force or moment. These peaks occur under different cases. The transfer floor file follows one brace-driven pattern through the adjoining frame and core at storey 13.</p>
{forces}<h2 style="margin-top:28px">One load pattern through the structure</h2>
<p>ULS ESM with the sign that gives the greatest absolute axial force in M1 brace 1239 or M6 brace 1242. Within each layout the table keeps that sign, direction and eccentricity. Rows show signed actions at the same local cuts. Core candidates include the transfer storey and the lower X pier. Only the connected frame members and the selected brace enter the frame rows.</p>
{linked}{csvlinks("Interaction", "Transfer_floor")}</section>
<section><h2>Available nonlinear records</h2><p>Ratios above 1 exceed the indicated check. A window covers only part of one motion. No response is inferred for missing layouts or other rib geometries.</p>{history_grid}
{csvlinks("History/Runs", "History/Coverage", "History/Peaks", "History/Flags", "History/Rib_sensitivity", "History/Plate_sensitivity")}</section>
<section><h2>Detailing and composite transfer</h2>
<p>Roof option with 24 D20 per diagonal. Maximum roof demand ratio {peak([r for r in get("Roof") if r["trial"] == BASE], "demand_ratio"):.4f}. Check hoop clearances, boundary framing and foundations before release. The connector grid clears the proposed diagonal cages but reaches {peak(get("Connectors/Transfer"), "steel_use"):.2f} × the steel limit in a transfer sensitivity. Trial stud and extra cage mass are excluded.</p>
<p>Link one matching host and one plate layer by shared origin. The cages and studs are alternatives for coordination. Keep the older boundary flanges out of this overlay.</p>
{geometry}{csvlinks("Anchorage/Anchorage", "Anchorage/Bar_axes", "Connectors/Transfer", "Connectors/Slip", "Connectors/Buckling", "Connectors/Spacing", "Connectors/Tension", "Connectors/Patterns")}
</section>
<section><h2>Independent checks and recorder coverage</h2><p>572 mm net wall shear reviews flagged {sum(r["result"] != "CHECKED" and r["trial"] == BASE for r in net)} baseline checks and {sum(r["result"] != "CHECKED" and r["trial"] != BASE for r in net)} sensitivity checks. The 2 m end piers keep their local geometry exception. Annex B adjacent-member flags total {sum(r["result"] == "FLAG" and r["method"] == "ESM" for r in annex)} for ESM and {sum(r["result"] == "FLAG" and r["method"] == "MRSM" for r in annex)} for MRSM. IS shear remains separate.</p>
<p>{total(recording, "static")} static snapshots and {total(recording, "modal")} modal envelopes. Compare all six support components in {total(recording, "support_parity")} cases. The {total(recording, "preload_weight")} remaining preloads have weight checks only.</p>
{csvlinks("Annex_B", "IS", "Recorders/Coverage", "Recorders/Families", "Recorders/Parity")}</section></main></html>"""
    (out / "index.html").write_bytes(markup.encode("utf8"))


def seal(out):
    """Write the hashes of the review files. [REF docs/validation/P28_LINEAR.md]"""
    paths = [
        p
        for p in out.rglob("*")
        if p.suffix in {".html", ".csv", ".ifc", ".txt"} and p.is_file()
    ]
    require(
        all(
            (out / f).is_file()
            for f in (
                "index.html",
                "Connectors/Studs.ifc",
                "Anchorage/P28_Cages.ifc",
                "Checks.csv",
                "Identity.csv",
                "Recorders/Coverage.csv",
            )
        ),
        "incomplete report",
    )
    files = {p.relative_to(out).as_posix(): sha256_file(p) for p in paths}
    (out / "Evidence.json").write_text(
        json.dumps({"pins": PINS, "files": files}, indent=2), encoding="utf8"
    )
    return out / "index.html"


def page(case):
    """Path of the latest review page of a case, or none. [REF docs/validation/P28_LINEAR.md]"""
    from components.nbc105.p28_linear import schedule

    try:
        if not _matches(case):
            return None
        root = reports_root(case.root) / TOGETHER
        folder = max(
            root.glob("P28_linear*/Evidence.json"), key=lambda p: p.stat().st_mtime_ns
        ).parent
        receipt = json.loads((folder / "Evidence.json").read_bytes())
        require(
            receipt["pins"] == {k: list(v) for k, v in PINS.items()}, "model changed"
        )
        required = {
            "index.html",
            "Identity.csv",
            "Checks.csv",
            "Recorders/Coverage.csv",
            "Connectors/Studs.ifc",
            "Anchorage/P28_Cages.ifc",
        }
        require(required <= set(receipt["files"]), "missing evidence")
        for key, digest in receipt["files"].items():
            path = (folder / key).resolve()
            require(
                path.is_relative_to(folder.resolve()) and sha256_file(path) == digest,
                "changed report",
            )
        design = next(
            r for r in rows(folder / "Identity.csv") if r["layout"] == case.root.name
        )
        require(
            schedule(case.root.parent, case.root.name)[2]["design"] == design["design"],
            "new reinforcement",
        )
        return folder / "index.html"
    except (KeyError, TypeError, OSError, ValueError, StopIteration):
        return None


def build(batch, out, baseline="matched"):
    """Write the whole-building review of a finished batch. [REF docs/validation/P28_LINEAR.md]"""
    from components.nbc105 import p28_forces, p28_history

    batch, out = Path(batch).resolve(), Path(out).resolve()
    aggregate(batch, out)
    p28_forces.build(batch, out, baseline)
    p28_history.build(batch.parents[2], out / "History")
    (out / "Recorders").mkdir(exist_ok=True)
    for filename in ("Coverage.csv", "Parity.csv", "Families.csv"):
        copyfile(batch / "recorders" / filename, out / "Recorders" / filename)
    (out / "As_of.txt").write_text(
        datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), encoding="utf8"
    )
    dashboard(out)
    return seal(out)
