"""M0–M6 joint sensitivity report and isolated rerun. [REF docs/validation/P28_JOINT.md]"""

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from html import escape
from math import isfinite
from pathlib import Path
from shutil import copyfile, copytree

from components.nbc105 import p28_forces, p28_joint, p28_review, p28_transfer
from components.nbc105.p28_interaction import JOINT_TRIALS
from components.nbc105.p28_linear import (
    BASE,
    NAMES,
    STATES,
    require,
    rows,
    save,
    schedule,
    sha256_file,
)
from components.nbc105.p28_review import table
from components.ui.r90_plated_ifc import PINS, _matches
from components.validation.report_folder import TOGETHER, reports_root

MAIN = ("B90P90", "B75P75")
COMBINATIONS = [(BASE, n) for n in NAMES] + sorted(p28_joint.cases())


def change(v):
    """Two-factor difference of differences at one fixed response component. [REF docs/source/components/nbc105/p28_joint_report.py.md]"""
    require(
        set(v) == {BASE, *JOINT_TRIALS}
        and all(isfinite(x) for x in v.values())
        and v[BASE] > 0,
        "invalid component",
    )
    base = v[BASE]
    return dict(
        **v,
        brace_effect_pct=100 * (v["B75P90"] - v["B90P90"]) / base,
        plate_effect_pct=100 * (v["B90P75"] - v["B90P90"]) / base,
        cross_pct=100 * (v["B75P75"] - v["B75P90"] - v["B90P75"] + v["B90P90"]) / base,
    )


def interaction(batch, out, baseline):
    """Fixed cut comparison of the brace and plate trials. [REF docs/source/components/nbc105/p28_joint_report.py.md]"""
    trace = []
    data = [
        r
        for n in ("M1", "M6")
        for r in p28_forces.compare(
            batch, n, baseline, trace, trials=JOINT_TRIALS, change=change
        )
    ]
    require(
        all(
            {r["layout"] for r in data if r["family"] == family} == {"M1", "M6"}
            for family in ("BEAM", "COLUMN", "BRACE", "PIER", "COUPLING_BEAM")
        ),
        "unmatched cuts",
    )
    require(
        trace
        and all(all(isfinite(r[t]) for t in (BASE, *JOINT_TRIALS)) for r in trace),
        "transfer floor",
    )
    save(out / "Interaction.csv", data)
    save(out / "Transfer_floor.csv", trace)


def summarize(trial, name, block):
    """Counts and largest use of one trial and layout. [REF docs/source/components/nbc105/p28_joint_report.py.md]"""
    checks = block["Checks"]
    flags = block["Flags"]
    require(checks, "missing checks")
    worst = max(checks, key=lambda r: float(r["peak"]))
    require(
        len(block["Net_wall"]) == 1125
        and len(block["IS"]) == 1625
        and len(flags) == sum(int(r["over"]) for r in checks)
        and all(
            r["layout"] == name and r["trial"] == trial
            for data in block.values()
            for r in data
        ),
        "missing or mixed member results",
    )
    require(
        all(isfinite(float(r["peak"])) for r in checks)
        and len({r["pair"] for r in checks}) == 25,
        "incomplete checks",
    )

    def count(m, s):
        return sum(
            int(r["over"]) for r in checks if r["method"] == m and r["state"] == s
        )

    legs = block["End_travel"]
    result = {
        "trial": trial,
        "layout": name,
        "checked": sum(int(r["checked"]) for r in checks),
        "over": len(flags),
        "affected": len({(r["family"], r["member"]) for r in flags}),
        "gravity": count("Gravity", "ULS"),
        "esm_uls": count("ESM", "ULS"),
        "esm_sls": count("ESM", "SLS"),
        "mrsm_uls": count("MRSM", "ULS"),
        "mrsm_sls": count("MRSM", "SLS"),
        "peak": worst["peak"],
        "family": worst["family"],
        "member": worst["member"],
        "pair": worst["pair"],
        "net_wall_flags": sum(r["result"] != "CHECKED" for r in block["Net_wall"]),
        "annex_esm": sum(
            r["result"] != "WITHIN" and r["method"] == "ESM" for r in block["Annex_B"]
        ),
        "annex_mrsm": sum(
            r["result"] != "WITHIN" and r["method"] == "MRSM" for r in block["Annex_B"]
        ),
        "is_depth_flags": sum(float(r["depth_use"]) > 1 for r in block["IS"]),
        "peak_end_mm": max((float(r["one_end_mm"]) for r in legs), default=""),
        "peak_apex_ESM_kN": max(
            (float(r["vertical_kN"]) for r in block["Apex"] if r["method"] == "ESM"),
            default="",
        ),
    }
    for family in ("beams", "columns", "walls", "coupling_beams", "braces"):
        result[family] = max(
            (float(r["peak"]) for r in checks if r["family"] == family), default=""
        )
    return result


def aggregate(batch, out):
    """Join the tables of all trials and layouts. [REF docs/source/components/nbc105/p28_joint_report.py.md]"""
    merged = defaultdict(list)
    for trial, name in COMBINATIONS:
        folder = batch / "review" / trial / name
        block = {}
        for key in (
            "Checks",
            "Flags",
            "Net_wall",
            "Roof",
            "Trial_scale",
            "IS",
            "Annex_B",
            "End_travel",
            "Apex",
        ):
            path = folder / (key + ".csv")
            block[key] = (
                [dict(trial=trial, **r) if "trial" not in r else r for r in rows(path)]
                if path.is_file()
                else []
            )
            merged[key].extend(block[key])
        merged["Summary"].append(summarize(trial, name, block))
    for trial in (BASE, *JOINT_TRIALS):
        require(
            sum(r["checked"] for r in merged["Summary"] if r["trial"] == trial)
            == (449275 if trial in (BASE, *MAIN) else 128550),
            "member scope",
        )
    for key, total in (
        ("Net_wall", 28125),
        ("End_travel", 776),
        ("Apex", 1552),
        ("Trial_scale", 144),
    ):
        require(len(merged[key]) == total, f"missing {key}")
    for key, data in merged.items():
        if data:
            save(out / (key + ".csv"), data)
    p28_transfer.project_demands(out / "Transfer", out / "Net_wall.csv")


def direct(batch, out):
    """Join the audited direct solutions and check their row counts. [REF docs/source/components/nbc105/p28_joint_report.py.md]"""
    paths = [batch / "joint/audit" / t / n for t in MAIN for n in NAMES]
    for key, count in (("Response", 168), ("Plate_cuts", 6300), ("Captures", 14)):
        records = [r for path in paths for r in rows(path / (key + ".csv"))]
        require(
            len(records) == count
            and {(r["trial"], r["layout"]) for r in records}
            == {(t, n) for t in MAIN for n in NAMES},
            "incomplete captures",
        )
        save(out / (key + ".csv"), records)
    # Member recovery and the standalone run have different spectrum implementations.
    # Compare their raw results and check each scaled base shear against its own target.
    members = {
        (r["trial"], r["layout"], r["state"], r["case"]): r
        for r in rows(out / "Trial_scale.csv")
    }
    require(len(members) == 144, "spectrum identity")
    combined = []
    for r in rows(out / "Response.csv"):
        if r["direction"].endswith("_E0"):
            continue
        m = members[r["trial"], r["layout"], r["state"], r["direction"]]
        s = float(m["raw_kN"]) * float(m["scale"])
        require(
            abs(float(m["ESM_kN"]) - float(r["esm_kN"])) < 0.01
            and abs(s - max(float(m["raw_kN"]), float(m["ESM_kN"]))) < 0.01,
            "member scale",
        )
        combined.append(
            dict(
                **r,
                member_raw_kN=m["raw_kN"],
                member_scaled_kN=s,
                raw_delta_pct=100 * (float(m["raw_kN"]) / float(r["raw_kN"]) - 1),
            )
        )
    require(len(combined) == 112, "missing scaled spectra")
    save(out / "Scale_comparison.csv", combined)


def source_for(root):
    """Match the latest sealed P28 baseline to its own member-force folders. [REF docs/source/components/nbc105/p28_joint_report.py.md]"""
    source = p28_transfer._saved(root)
    for name in NAMES:
        case, _, _ = schedule(root, name)
        require(
            p28_review.page(case) == source / "index.html",
            "Rebuild the current P28 baseline first",
        )
    initial = source.name == "P28_linear"
    folder = "BeamChecks_P28" if initial else source.name.removeprefix("P28_linear_")
    prefix = "verified" if initial else "matched"
    found = [
        p
        for p in (root / "OpenSees_Python").glob("*/BeamChecks*")
        if p.name == folder and (p / prefix).is_dir()
    ]
    require(len(found) == 1, "Missing or ambiguous source batch")
    batch = found[0]
    reference = rows(source / "Checks.csv")
    for n in NAMES:
        require(
            rows(batch / "review" / BASE / n / "Checks.csv")
            == [r for r in reference if r["trial"] == BASE and r["layout"] == n],
            "Source differs from sealed checks",
        )
        for state in STATES:
            require(
                (batch / prefix / f"{n}_{state}" / "MRSM").is_dir(),
                "Missing force folders",
            )
    return source, batch, prefix


def verify_results(out, source):
    """Check keys, counts and governing values of the written tables. [REF docs/source/components/nbc105/p28_joint_report.py.md]"""
    checks = {
        (r["trial"], r["layout"], r["pair"]): r
        for r in rows(out / "Checks.csv")
        if r["family"] == "beams"
    }
    bars = rows(out / "Bars/Pairs.csv")
    require(len(bars) == len(checks) == 625, "incomplete beam trial")
    require(
        len({(r["trial"], r["layout"], r["pair"]) for r in bars}) == 625,
        "duplicate beam pair",
    )
    for r in bars:
        c = checks[r["trial"], r["layout"], r["pair"]]
        require(
            c["over"] == r["saved_over"]
            and abs(float(c["peak"]) - float(r["saved_peak"])) < 1.0e-10,
            "beam baseline",
        )
    require(
        [r for r in rows(out / "Checks.csv") if r["trial"] == BASE]
        == [r for r in rows(source / "Checks.csv") if r["trial"] == BASE],
        "reference drift",
    )
    require(len(rows(out / "IFC/Index.csv")) == 67, "IFC alternatives")
    for r in rows(out / "IFC/Index.csv"):
        require(sha256_file(out / "IFC" / r["file"]) == r["sha256"], "changed geometry")


REQUIRED = {
    "index.html",
    "Summary.csv",
    "Response.csv",
    "Interaction.csv",
    "Plate_cuts.csv",
    "Leg/Development.csv",
    "Transfer/Joint_demand.csv",
    "IFC/Index.csv",
    "Bars/Pairs.csv",
    "Bars/Sources.csv",
    "Captures.csv",
    "Transfer/Sparse_studs.ifc",
    "Scale_comparison.csv",
}


def seal(out, source):
    """Verify the tables, then write the time and the hashes. [REF docs/source/components/nbc105/p28_joint_report.py.md]"""
    verify_results(out, source)
    (out / "As_of.txt").write_text(
        datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), encoding="utf8"
    )
    dashboard(out)
    files = {
        p.relative_to(out).as_posix(): sha256_file(p)
        for p in sorted(out.rglob("*"))
        if p.is_file() and p.suffix in (".csv", ".html", ".txt", ".ifc")
    }
    require(REQUIRED <= files.keys(), "Incomplete joint report")
    receipt = {
        "pins": PINS,
        "files": files,
        "baseline": sha256_file(source / "Evidence.json"),
    }
    (out / "Evidence.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
    return out / "index.html"


def page(case):
    """Only display a sealed dashboard for the same model, design and baseline. [REF docs/source/components/nbc105/p28_joint_report.py.md]"""
    try:
        if not _matches(case):
            return None
        root = case.root.parent
        source = p28_review.page(case)
        require(source is not None, "Missing linear study")
        path = max(
            (reports_root(case.root) / TOGETHER).glob("P28_joint*/Evidence.json"),
            key=lambda p: p.stat().st_mtime_ns,
        )
        evidence = json.loads(path.read_bytes())
        require(
            evidence["pins"] == {k: list(v) for k, v in PINS.items()}
            and evidence["baseline"] == sha256_file(source.with_name("Evidence.json")),
            "study changed",
        )
        require(REQUIRED <= evidence["files"].keys(), "incomplete evidence")
        for key, digest in evidence["files"].items():
            f = (path.parent / key).resolve()
            require(
                f.is_relative_to(path.parent.resolve()) and sha256_file(f) == digest,
                "modified output",
            )
        designs = {
            r["layout"]: r["design"] for r in rows(path.parent / "Bars/Sources.csv")
        }
        # Rehash siblings without reparsing seven 47 MB model graphs on the GUI thread.
        from components.nbc105.reinforcement_design import latest_design

        for n in NAMES:
            model, config = PINS[n][:2]
            require(
                sha256_file(root / n / case.model_path.relative_to(case.root)) == model
                and sha256_file(root / n / case.config_path.relative_to(case.root))
                == config,
                "layout changed",
            )
            design = latest_design(root / n, model)
            require(
                design is not None and sha256_file(design) == designs[n],
                "design changed",
            )
        return path.parent / "index.html"
    except (OSError, ValueError, TypeError, KeyError, StopIteration, RuntimeError):
        return None


def execute(root, stop=None, workers=2):
    """Run the whole joint study into a new batch folder. [REF docs/source/components/nbc105/p28_joint_report.py.md]"""
    from components.nbc105 import p28_joint_audit, p28_joint_bars, p28_leg
    from components.shared.disk_space import compress
    from components.ui import p28_joint_ifc

    def check():
        if stop and stop.exists():
            raise RuntimeError("Stopped between jobs")

    root = Path(root).resolve()
    source, reference, prefix = source_for(root)
    baseline = reference / prefix
    started = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    batch = reference.parent / ("Joint_" + started)
    out = source.parent / ("P28_joint_" + started)
    check()
    print("Joint study", batch, flush=True)
    batch.mkdir()
    copyfile(reference / "site.json", batch / "site.json")
    copytree(reference / "review" / BASE, batch / "review" / BASE)
    for n in NAMES:
        (batch / n).mkdir()
        copyfile(reference / n / "complete.json", batch / n / "complete.json")
    p28_joint.launch(batch, workers, stop)
    check()
    p28_joint.review(batch, baseline, stop)
    check()
    p28_joint.global_queue(batch, workers, stop)
    check()
    for mod, label in (
        (p28_leg, "Leg"),
        (p28_transfer, "Transfer"),
        (p28_joint_ifc, "IFC"),
    ):
        print("Review", label, flush=True)
        mod.build(root, out / label)
        check()
    p28_joint_bars.build(batch, out / "Bars", baseline)
    aggregate(batch, out)
    interaction(batch, out, baseline)
    for trial in MAIN:
        for n in NAMES:
            check()
            print("Captures", trial, n, flush=True)
            p28_joint_audit.review_direct(batch, trial, n, source, out)
    direct(batch, out)
    require(source == p28_transfer._saved(root), "Baseline changed during run")
    report = seal(out, source)
    compress(batch)
    compress(out)
    print(report, flush=True)


def dashboard(out, private=True):
    """Offline report. Every CSV and geometry link is local to the study. [REF docs/source/components/nbc105/p28_joint_report.py.md]"""

    def data(name):
        return rows(out / (name + ".csv"))

    def peak(group, k):
        return max(float(r[k]) for r in group)

    def fmt(x):
        return f"{float(x):.4f}" if x != "" else "—"

    def link(p, title):
        return f'<a href="{escape(p)}">{escape(title)}</a>'

    members = {(r["trial"], r["layout"]): r for r in data("Summary")}
    forces = data("Response")
    bars = data("Bars/Summary")[0]
    refs = data("Scale_comparison")
    cuts = data("Plate_cuts")
    verify = data("Transfer/Verification")
    panel = data("Transfer/Summary")
    details = data("Leg/Excursions")
    scenarios = data("Leg/Sections")
    identity = {r["layout"]: r for r in data("Captures")}
    design = data("Bars/Sources")
    html = [
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>P28 | Ribs and connectors</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#eff3f6;color:#162f43;font:16px/1.52 system-ui,sans-serif}
main{max-width:1210px;margin:auto;padding:clamp(10px,3vw,36px)}header,section{border-radius:13px;padding:clamp(14px,2.5vw,30px);margin:0 0 18px}
header{background:#12344c;color:white}header a{color:#a4efdf;margin-right:16px;display:inline-block}section{background:white;border:1px solid #d6e2e7}
h1,h2,h3{margin:0 0 12px;line-height:1.2}h1{font-size:clamp(26px,4vw,42px);margin-top:8px}h2{font-size:22px}h3{font-size:16px;margin-top:21px}
a{color:#00625d;font-weight:600;text-underline-offset:3px}p{max-width:98ch;margin:10px 0 15px}
small{letter-spacing:1px}strong{color:#964211}header strong{color:#ffd492}
.scroll{overflow:auto;border:1px solid #dbe4e8;border-radius:7px;margin:12px 0}
table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums;white-space:nowrap}
td,th{padding:7px 10px;text-align:right}th{text-align:right;background:#e1eef2;color:#15445b}
td:first-child,th:first-child{text-align:left;position:sticky;left:0;background:#e7f2f5;font-weight:600}
tr:nth-child(even){background:#f3f7f9}button{border:1px solid #abbfc9;border-radius:6px;padding:8px 13px;margin:3px;font:inherit;background:#fff;color:#12344c;cursor:pointer}
button[aria-pressed=true]{background:#005e5a;color:white;border-color:#005e5a}
.files{display:flex;flex-wrap:wrap;gap:8px 19px;overflow-wrap:anywhere}details{padding:9px 0;border-top:1px solid #e2eaed}summary{cursor:pointer;font-weight:650}
</style><main><header><small>OpenSeesPy &nbsp; / &nbsp; M0 – M6 &nbsp; / &nbsp; P28</small>
<h1>Ribs, brace ends and wall connectors</h1>
<p><strong>Design open.</strong> The reference has no primary member exceedances. Allowing connection flexibility moves demand into the frame and wall. Local restraint and force transfer still require evidence.</p>
<nav><a href="#layouts">Layouts</a><a href="#path">Load path</a><a href="#steel">Brace ends</a><a href="#wall">Wall plate</a><a href="#geometry">Revit</a><a href="#files">Tables</a></nav></header>"""
    ]
    html.append(
        f"""<section id="layouts"><h2>01 &nbsp; Whole-building response</h2>
<p>28 mm centred plate in a 600 mm wall. Fixed openings and explicit coupling beams. B and P are percentages of reference brace axial stiffness and steel-layer modulus. Each brace has the same nominal area. The two stiffness brackets do not assign measured properties to any rib or connector.</p>
<p>Direct OpenSeesPy · D + L, initial P–Δ, ESM and MRSM · 40 modes · {len(forces)} response rows. The two additional combinations for M1 and M6 have member forces only. The ESM and MRSM columns count repeated exceedances in the retained schedule. D/C is the peak demand-to-capacity ratio.</p>
<div id="choose" role="group" aria-label="Layout filter">"""
        + "".join(
            f'<button aria-pressed="{str(i == 0).lower()}">{n}</button>'
            for i, n in enumerate(("All", *NAMES))
        )
        + "</div>"
    )

    def memberrow(n, t):
        r = members[t, n]
        return [
            n,
            t,
            r["gravity"],
            r["esm_uls"],
            r["esm_sls"],
            r["mrsm_uls"],
            r["mrsm_sls"],
            f"{float(r['peak']):.6f}",
            r["member"],
            r["annex_esm"] + " / " + r["annex_mrsm"],
            r["is_depth_flags"],
        ]

    html.append(
        table(
            [
                "Layout",
                "Trial",
                "Gravity",
                "ESM U",
                "ESM S",
                "MRSM U",
                "MRSM S",
                "Max D/C",
                "ID",
                "Annex B U¹",
                "IS²",
            ],
            [
                memberrow(n, t)
                for n in NAMES
                for t in (BASE, *JOINT_TRIALS)
                if (t, n) in members
            ],
        )
    )
    html.append(
        "<p>¹ Separate adjacent-member sensitivity, ESM / MRSM at ULS. ² Separate IS depth flags across load families. Counts can repeat a member. U = ULS, S = SLS.</p><h3>Drift envelopes in percent</h3>"
    )
    drift = []
    for n in NAMES:
        for t in MAIN:
            g = [r for r in forces if r["layout"] == n and r["trial"] == t]
            drift.append(
                [
                    n,
                    t,
                    *[
                        fmt(peak([r for r in g if r["state"] == s], key))
                        for s in STATES
                        for key in ("ESM_axis_peak_pct", "MRSM_pct")
                    ],
                    fmt(max(float(r["initial_axis_ratio"] or 0) for r in g)),
                    fmt(min(float(r["mass_pct"]) for r in g)),
                    fmt(peak(g, "scale")),
                ]
            )
    html.append(
        table(
            [
                "Layout",
                "Trial",
                "ESM U",
                "MRSM U",
                "ESM S",
                "MRSM S",
                "Initial ×",
                "Min mass %",
                "Max force scale",
            ],
            drift,
        )
    )
    html.append(f"""<p>Study limits are 2.50% ULS and 0.60% SLS. The two force recovery paths differ by up to {max(abs(float(r["raw_delta_pct"])) for r in refs):.3f}% before scaling. Maximum difference after force scaling is {max(abs(float(r["member_scaled_kN"]) - float(r["scaled_kN"])) for r in refs):.3g} kN over {len(refs)} eccentric cases. Scaling agreement alone cannot validate individual member actions.</p>
<h3>Common reinforcement trial</h3><p>Across {bars["layout_trials"]} layout and stiffness sets, changes to {bars["changed_beams"]} beams take affected zones from {bars["saved_over_zones"]} to {bars["trial_over_zones"]} and hoop flags from {bars["saved_hoop_flags"]} to {bars["trial_hoop_flags"]}. Paired peak {float(bars["trial_pair_peak"]):.6f}, hoop peak {float(bars["trial_hoop_peak"]):.6f}. <strong>Very little reserve.</strong> {escape(bars["review"])}</p>
<div class="files">{link("Bars/Beams.csv", "Proposed schedule")}{link("Bars/Pairs.csv", "625 paired results")}{link("Flags.csv", "Retained exceedances")}{link("Scale_comparison.csv", "Raw and scaled shear")}</div></section>
<section id="path"><h2>02 &nbsp; Where the force goes</h2>
<p>M6 · ULS ESM · same member, cut and load pair within each row. Each row follows a different reference peak. Read down a column as separate checks, never as a simultaneous equilibrium state. Brace and plate effects each change one stiffness from 90% to 75%, expressed as a percentage of the reference. The cross term measures their non-additive part.</p>""")
    wanted = {
        "COLUMN": "P_kN",
        "BRACE": "P_kN",
        "BEAM": "My_kNm",
        "PIER": "V_in_kN",
        "COUPLING_BEAM": "V_in_kN",
    }
    html.append(
        table(
            [
                "Family",
                "Member",
                "Action",
                "P28",
                "90 / 90",
                "75 / 75",
                "Brace %",
                "Plate %",
                "Cross %",
            ],
            [
                [
                    r["family"].replace("_", " ").title(),
                    r["member"],
                    r["component"],
                    *[
                        f"{float(r[k]):,.3f}"
                        for k in (
                            BASE,
                            *MAIN,
                            "brace_effect_pct",
                            "plate_effect_pct",
                            "cross_pct",
                        )
                    ],
                ]
                for r in data("Interaction")
                if r["state"] == "ULS"
                and r["method"] == "ESM"
                and r["layout"] == "M6"
                and wanted.get(r["family"]) == r["component"]
            ],
        )
    )
    html.append("""<p>At the inverted-V apex, ESM uses paired signs. MRSM gives an upper bound from absolute spectra. Neither is the post-buckling imbalance. FVD Cd 5200 and α 0.4 remain the comparison schedule. The 80 device locations require time-history force, stroke and thermal checks.</p>
<div class="files"><a href="Transfer_floor.csv">M1 and M6 transfer floor</a><a href="Apex.csv">Apex reactions</a><a href="End_travel.csv">End displacement</a></div></section>
<section id="steel"><h2>03 &nbsp; Brace ribs and end plates</h2><p>350 × 350 × 16 mm SHS. Twin uses two 45 × 14 mm ribs per face at ±80 mm. The shortening screen applies the same saved R90 window movements to comparison capacities. These are sensitivity ratios, not new motion runs.</p>""")

    def short(r, key):
        d = [x for x in details if x["rib"] == r["rib"] and x["study"] == "R90"]
        return fmt(peak(d, key)) if d else "—"

    html.append(
        table(
            [
                "Detail",
                "Rib mm",
                "Per face",
                "Area mm²",
                "Flat D/C¹",
                "If restrained",
                "Shortening¹",
                "If restrained",
            ],
            [
                [
                    r["rib"],
                    r["projection_mm"] + " × " + r["thickness_mm"],
                    r["per_face"],
                    r["area_mm2"],
                    fmt(r["width_unrestrained"]),
                    fmt(r["width_restrained"]),
                    short(r, "shortening_unrestrained"),
                    short(r, "shortening_restrained"),
                ]
                for r in scenarios
            ],
        )
    )
    html.append("""<p>¹ No credit for subdividing the whole face. Restraint must be proven under cyclic demand. Positive elastic buckling margins alone do not establish post-yield performance. The 150 mm cheek overlap lacks weld and tube development. A longer overlap interferes with the ribs. Check the joint against expected forces and recheck the embedment, load path and anchorage.</p>
<div class="files"><a href="Leg/Development.csv">Development lengths</a><a href="Leg/History.csv">History coverage</a><a href="Leg/Connections.csv">Cheek plate checks</a></div></section>
<section id="wall"><h2>04 &nbsp; Wall plate transfer</h2><p>Local panel comparison at an upper transfer target, separate from the building forces below. Edge12 and Edge40 assume 12,000 and 40,000 kN/mm per metre of edge restraint. η is the recovered fraction of steel stiffness. Sparse40 removes selected heads. All options remain open.</p>""")
    pg = []
    for key in ("StudOnly", "Edge12", "Edge40", "Sparse40"):
        g = [r for r in panel if r["scenario"] == key]
        v = [
            r for r in verify if r["scenario"] == key and float(r["stud_kN_mm"]) == 400
        ]
        pg.append(
            [
                key,
                fmt(min(float(r["eta_min"]) for r in g)),
                fmt(peak(g, "upper_stud_use_max")),
                fmt(peak(v, "upper_stud_use")),
                fmt(peak(g, "peak_edge_resultant_kN_mm_max")),
                fmt(peak(g, "interaction_2mm_max")),
                sum(int(r["upper_stud_flags"]) for r in g),
            ]
        )
    html.append(
        table(
            [
                "Scenario",
                "Min η",
                "100 kN/mm",
                "400 kN/mm¹",
                "Edge kN/mm",
                "Bow 2 mm",
                "Over at 100",
            ],
            pg,
        )
    )
    html.append(
        "<p>¹ Stud D/C on selected critical patterns. The independent bow sensitivity includes tension. Stiffer edge restraint transfers force to the boundaries. Connection weights are excluded from the fixed-mass comparisons.</p><h3>Signed ESM bottom cuts at the largest absolute steel shear in each trial</h3>"
    )
    view = []
    for t in MAIN:
        g = [r for r in cuts if r["trial"] == t]
        r = max(g, key=lambda x: abs(float(x["steel_kN"])))
        view.append(
            [
                t,
                r["layout"],
                r["member"],
                r["state"],
                *[f"{float(r[k]):,.1f}" for k in ("RC_kN", "steel_kN", "sum_kN")],
                fmt(peak(g, "stud_projection")),
            ]
        )
    html.append(
        table(
            [
                "Trial",
                "Layout",
                "Pier",
                "State",
                "RC kN",
                "Steel kN",
                "Total kN",
                "Max projected D/C¹",
            ],
            view,
        )
    )
    html.append("""<p>¹ Maximum over all cuts per trial. This projects the steel force onto a separate panel calculation and assumes the indicated restraint. Global nodes remain tied. These values cannot validate slip, buckling restraint, separation or force transfer across openings. The separate joint demand file uses the concrete force as a comparison load. Do not add nonconcurrent spectral peaks.</p>
<div class="files"><a href="Plate_cuts.csv">6,300 signed cut envelopes</a><a href="Transfer/Joint_demand.csv">Concrete comparison</a><a href="Transfer/Verification.csv">Mesh and stiffness checks</a></div></section>
<section id="geometry"><h2>05 &nbsp; Revit coordination</h2><p>Use shared coordinates in metres. Link one frame, the common wall-plate file and one brace option. Face150 includes the trimmed leg and plates. P150 and P600 are cheek-only overlays for the matching ribbed leg. Never stack competing options. The sparse stud option replaces the dense option. IFC intersections only cover the listed objects. A clear geometric model still needs a verified connection.</p>""")
    if private:
        html.append(
            '<div class="files">'
            + link("../R90_P28_IFC/P28_Plates.ifc", "Common P28 plates")
            + link("Transfer/Sparse_studs.ifc", "Sparse head alternative")
            + "</div>"
        )
        for n in NAMES:
            html.append(
                f'<details><summary>{n} · {identity[n]["elements"]} analysis elements</summary><div class="files">'
                + "".join(
                    link("IFC/" + r["file"], r["file"].removesuffix(".ifc"))
                    for r in data("IFC/Index")
                    if r["layout"] == n
                )
                + "</div></details>"
            )
    else:
        html.append(
            "<p>Geometry stays in the local study. The IFC index lists products, solids and file hashes.</p>"
        )
    html.append(
        '<div class="files">'
        + link("IFC/Summary.csv", "Clearance summary")
        + link("IFC/Index.csv", "IFC index")
        + '</div></section><section id="files"><h2>06 &nbsp; Evidence tables</h2>'
    )
    html.append(
        f"<p>{escape((out / 'As_of.txt').read_text())} · {len(design)} pinned layouts. The retained openings, short-pier exceptions, roof detailing and separate Annex B and IS checks remain visible in the baseline review. No new NLTHA.</p>"
    )
    groups = defaultdict(list)
    for p in sorted(out.rglob("*.csv")):
        groups["Building" if p.parent == out else p.parent.name].append(
            link(p.relative_to(out).as_posix(), p.stem.replace("_", " "))
        )
    for g, links in groups.items():
        html.append(
            f'<h3>{escape(g)}</h3><div class="files">' + "".join(links) + "</div>"
        )
    html.append("""</section></main><script>
const choices=document.querySelectorAll('#choose button');
choices.forEach(b=>b.onclick=()=>{
choices.forEach(c=>c.setAttribute('aria-pressed',String(c===b)));
document.querySelectorAll('#layouts tbody tr').forEach(r=>r.hidden=b.textContent!=='All'&&r.cells[0].textContent!==b.textContent);
});</script></html>""")
    (out / "index.html").write_bytes(("\n".join(html) + "\n").encode("utf8"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--stop", type=Path)
    p.add_argument("--workers", type=int, choices=range(1, 5), default=2)
    execute(**vars(p.parse_args()))
