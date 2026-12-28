"""Reproduce P28 detail checks without starting a history or changing a case.
[REF docs/validation/P28_DETAIL.md]
"""

import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from html import escape
from pathlib import Path

from components.nbc105 import p28_joint_report as joint
from components.nbc105.p28_linear import NAMES, require, rows, sha256_file
from components.ui.opensees_studio_case import load_case

REQUIRED = {
    "index.html",
    "As_of.txt",
    "RC/Layouts.csv",
    "Channels/Index.csv",
    "Channels/Critical.csv",
    "History/Inventory.csv",
    "History/Completed.csv",
    "History/Coupling.csv",
    "History/MaterialEvents.csv",
    "Window/Summary.csv",
    "Beam/Summary.csv",
    "Beam/Single_Summary.csv",
    "Brace/Summary.csv",
    "Plate/Summary.csv",
    "Stubs/Stub_trials.ifc",
    "Plate/Edge_paths.ifc",
    "Stubs/Summary.csv",
    "RC/Beams.csv",
    "RC/Columns.csv",
    "RC/Boundary.csv",
    "RC/Diagonals.csv",
}


def validate(out):
    """Check counts, keys and governing values of the tables. [REF docs/source/components/nbc105/p28_detail_report.py.md]"""
    def table(path):
        return rows(out / (path + ".csv"))

    for name in ("RC/Layouts", "Stubs/Summary", "Plate/Summary"):
        require(
            [r["layout"] for r in table(name)] == list(NAMES),
            "missing or reordered layouts",
        )
    for k, number in {
        "RC/Beams": 1750,
        "RC/Columns": 450,
        "RC/Boundary": 1575,
        "RC/Diagonals": 700,
        "RC/Steel": 296,
        "Beam/Reserve_Checks": 75,
        "Beam/Single_Columns": 1800,
        "Stubs/Locations": 550,
    }.items():
        require(len(table(k)) == number, "incomplete " + k)
    digest = sha256_file(out / "Beam/Reserve_Beams.csv")
    for k in ("Beam/Single_Summary", "Window/History", "Stubs/Summary"):
        require(
            all(
                r.get("reserve_sha256", r.get("schedule_sha256")) == digest
                for r in table(k)
            ),
            "changed beam proposal",
        )
    for r in table("Brace/Index"):
        require(
            sha256_file(out / "Brace" / r["file"]) == r["sha256"],
            "brace geometry drift",
        )
    for key, n in (("History/Coupling", 100), ("History/MaterialEvents", 3)):
        require(
            Counter(r["run"] for r in table(key))
            == {r["run"]: n for r in table("History/Completed")},
            "incomplete material coverage",
        )
    if (out / "RC/Selective.csv").exists():
        proposed = {
            r["beam"] for r in table("RC/Selective") if int(r["depth_mm"]) > 1000
        }
        if proposed:
            require(
                Counter((r["layout"], r["beam"]) for r in table("RC/Spans"))
                == {(n, key): 1 for n in NAMES for key in proposed},
                "incomplete span review",
            )
    inventory = table("Channels/Index")
    require(
        len(inventory)
        == len({(r["layout"], r["trial"], r["file"]) for r in inventory})
        == 1008
        and Counter((r["layout"], r["trial"]) for r in inventory)
        == {(n, t): 48 for n in NAMES for t in ("P28", "B90P90", "B75P75")},
        "incomplete recorder inventory",
    )

    def receipts(name):
        data = [r for r in table(name) if r["completed_sha256"]]
        result = {
            r["run"]: (r["completed_sha256"], r["inputs_sha256"], r["steel_sha256"])
            for r in data
            if r.get("layout", "M1") == "M1"
        }
        require(
            result and len(result) == sum(r.get("layout", "M1") == "M1" for r in data),
            "duplicate run",
        )
        return result

    require(
        receipts("Window/History")
        == receipts("History/Completed")
        == receipts("Brace/History"),
        "motion receipts changed during the comparison",
    )
    require(
        len(table("Window/Beam")) == 3300 * len(table("Window/History")),
        "incomplete response",
    )


def seal(out, source):
    """Validate the tables, then write the time and the hashes. [REF docs/source/components/nbc105/p28_detail_report.py.md]"""
    validate(out)
    (out / "As_of.txt").write_text(
        datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), encoding="utf8"
    )
    dashboard(out)
    files = {
        p.relative_to(out).as_posix(): sha256_file(p)
        for p in sorted(out.rglob("*"))
        if p.suffix in (".ifc", ".csv", ".html", ".txt")
    }
    require(REQUIRED <= files.keys(), "incomplete report")
    temp = out / "Evidence.tmp"
    temp.write_text(
        json.dumps(
            {"joint": sha256_file(source / "Evidence.json"), "files": files}, indent=2
        ),
        encoding="utf8",
    )
    temp.replace(out / "Evidence.json")


def page(case):
    """Path of the latest detail page of a case, or none. [REF docs/source/components/nbc105/p28_detail_report.py.md]"""
    source = joint.page(case)
    if not source:
        return None
    try:
        path = max(
            source.parent.parent.glob("P28_detail*/Evidence.json"),
            key=lambda f: f.stat().st_mtime_ns,
        )
        data = json.loads(path.read_bytes())
        require(
            data["joint"] == sha256_file(source.with_name("Evidence.json"))
            and REQUIRED <= data["files"].keys(),
            "stale detail report",
        )
        for k, digest in data["files"].items():
            f = (path.parent / k).resolve()
            require(
                f.is_relative_to(path.parent.resolve()) and sha256_file(f) == digest,
                "modified " + k,
            )
        return path.parent / "index.html"
    except (ValueError, TypeError, KeyError, OSError, RuntimeError, AttributeError):
        return None


def execute(root, stop=None):
    """Run all detail checks into a new report folder. [REF docs/source/components/nbc105/p28_detail_report.py.md]"""
    from components.nbc105 import (
        p28_beam_verify,
        p28_brace_path,
        p28_channels,
        p28_detailing,
        p28_plate_path,
        p28_run_index,
        p28_window_check,
    )
    from components.shared.disk_space import compress
    from components.ui import p28_stub_ifc

    root = Path(root).resolve()
    source, batch, _ = joint.source_for(root)
    case = load_case(root / "M0")
    original = source.parent / "P28_joint"
    require(
        batch == root / "OpenSees_Python" / p28_beam_verify.SOURCE / "BeamChecks_P28"
        and joint.page(case) == original / "index.html",
        "This study requires the original P28 force sets. Reconcile the new source before reusing their tags.",
    )
    stamp = sha256_file(original / "Evidence.json")
    out = source.parent / (
        "P28_detail_" + datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    )
    out.mkdir()
    try:
        for label, func in [
            ("Beam", p28_beam_verify.build),
            ("Window", p28_window_check.build),
            ("Brace", p28_brace_path.build),
            ("Plate", p28_plate_path.build),
            ("History", p28_run_index.build),
            ("Channels", p28_channels.build),
            ("RC", p28_detailing.build),
            ("Stubs", p28_stub_ifc.build),
        ]:
            if stop and stop.exists():
                raise RuntimeError("Stop requested")
            print(label, func.__module__, func.__name__, flush=True)
            if label == "Beam":
                func(root, out / label, include_alternatives=True)
            else:
                func(batch if label == "Channels" else root, out / label)
        require(
            joint.page(case) == original / "index.html"
            and stamp == sha256_file(original / "Evidence.json"),
            "source changed",
        )
        if not (stop and stop.exists()):
            seal(out, original)
    finally:
        compress(out)
    return out


def dashboard(out, private=True):
    """Offline page of the detail tables. [REF docs/source/components/nbc105/p28_detail_report.py.md]"""
    def data(name):
        return rows(out / (name + ".csv"))

    def peak(group, key):
        return max(float(r[key]) for r in group)

    def field(v):
        if isinstance(v, float):
            return f"{v:.4f}"
        return escape(str(v))

    def table(headers, items):
        return (
            '<div class="scroll"><table><thead><tr>'
            + "".join("<th>" + escape(x) + "</th>" for x in headers.split("|"))
            + "</tr></thead><tbody>"
            + "".join(
                "<tr>" + "".join("<td>" + field(v) + "</td>" for v in item) + "</tr>"
                for item in items
            )
            + "</tbody></table></div>"
        )

    def files(folder, ext="csv"):
        return " ".join(
            f'<a href="{folder}/{f.name}">{escape(f.stem.replace("_", " "))}</a>'
            for f in sorted((out / folder).glob("*." + ext))
        )

    def part(head, body):
        html.append("<section><h2>" + head + "</h2>" + body + "</section>")

    rc = data("RC/Layouts")
    proposal = data("Beam/Summary")[-1]
    cols = next(r for r in data("Beam/Single_Summary") if r["option"] == "Redistribute")
    checks = data("Beam/Reserve_Checks")
    windows = data("Window/Summary")
    receipts = {r["run"]: r for r in data("History/Completed")}
    hinges = data("History/Coupling")
    counts = Counter(r["classification"] for r in data("History/Inventory"))
    plate = data("Plate/Summary")
    html = [
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>P28 · Member design and saved motions</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#eff3f6;color:#143346;font:16px/1.55 system-ui,sans-serif}
main{max-width:1120px;margin:auto;padding:clamp(12px,3vw,34px)}header,section{padding:clamp(15px,3vw,32px);border-radius:13px;margin-bottom:16px}
header{color:white;background:#102e46;border-bottom:5px solid #38a999}section{background:white}
h1,h2{line-height:1.16;letter-spacing:-.03em;margin:0 0 12px}h1{font-size:clamp(29px,4vw,44px)}h2{font-size:23px}
p{max-width:90ch}small{color:#aadfd9;letter-spacing:.06em}.scroll{overflow:auto;margin:12px 0}
table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}
td,th{text-align:right;padding:9px 12px;border-bottom:1px solid #e0e8ee;white-space:nowrap}
td:first-child,th:first-child{text-align:left}th{background:#e6f4f2;color:#005b56}
strong{color:#973c15}a{display:inline-block;padding:6px 10px;color:#04587a;background:#eff5fa;border-radius:6px;margin:3px 1px;font-size:14px}
a:hover,a:focus{background:#c9ebeb}summary{cursor:pointer;font-weight:600}details{margin:12px 0}
@media print{body{background:white}a{display:none}.scroll{overflow:visible}th,td{font-size:10px;padding:3px}}
</style><main>""",
        f"""<header><small>M0–M6 &nbsp; / &nbsp; P28 &nbsp; / &nbsp; {escape((out / "As_of.txt").read_text().strip())}</small>
<h1>Member design and saved motions</h1>Research comparison &nbsp; · &nbsp; Release open<br>Frozen force sets and partial motion records. No change to the solver inputs.</header>""",
    ]
    layout = []
    for r in rc:
        name = r["layout"]
        group = [x for x in checks if x["layout"] == name]
        system = [x for x in group if x["domain"] == "System"]
        pd = [x for x in group if x["domain"] == "Frame25_PD"]
        layout.append(
            (
                name,
                r["steel_legs"],
                r["FVD"],
                len(system),
                peak(system, "beam_peak"),
                peak(pd, "beam_peak"),
                peak(group, "column_peak"),
                r["short_piers"],
                sum(v["layout"] == name for v in receipts.values()),
            )
        )
    part(
        "01 &nbsp; Common sections",
        """<p>M45 concrete and Fe500 bars. Sizes in mm. Beams 480 × 1000, square columns 1100 and 1250, slab 140, walls 600 with a central 28 plate and two 286 leaves. Clear openings 2000. Explicit coupling beams 600 × 1500.</p>
<p>Inverted V layouts use SHS 350 × 350 × 16 with four 90 × 14 ribs where present. Damper settings are Cd 5200 and α 0.4. Counts refer to legs and devices.</p>"""
        + table(
            "Layout|Steel|FVD|Sets|Beam|Frame P–Δ beam|Column|Short piers|Saved motions",
            layout,
        )
        + "<p>Ratios show maximum utilization with revised reinforcement. Frame P–Δ covers the independent 25% lateral demand with P–Δ. The last column counts reviewed P28 records, including short windows.</p>"
        + files("RC"),
    )
    part(
        "02 &nbsp; Frame reinforcement",
        f"""<p>The Reserve proposal covers 1,750 zones and 450 columns. Peak tie use {float(proposal["hoop_peak"]):.4f}. {proposal["unconfined_flags"]} joint directions exceed the limit when confinement credit is removed.
    The eight-leg D12 at 75 trial checks area only. {proposal["stub_ends"]} trial end extensions up to {proposal["max_stub_mm"]} mm add {float(proposal["stub_gross_estimate_kN"]):,.1f} kN gross per tower, excluded from the saved actions.</p>
    <p>Separate the bars in {cols["replaced"]} column rows with the same area and diameters in two perimeters. Minimum nominal clearance {float(cols["replaced_clear_mm"]):.1f} mm. Verify inner restraints, splice zones, bar crossings and end development before adoption.</p>"""
        + files("Beam"),
    )
    part(
        "03 &nbsp; Saved M1 forces on the proposed bars",
        table(
            "Series|Motion|Elapsed s|Record s|Bar zones changed|Paired V/T|Upper bound|Paired flags|Whole pier|Plate share",
            [
                (
                    r["study"],
                    r["event"],
                    round(float(r["achieved_s"]), 3),
                    float(receipts[r["run"]]["full_s"]),
                    receipts[r["run"]]["reserve_changes"],
                    float(r["beam_peak"]),
                    float(r["upper_peak"]),
                    r["beam_over"],
                    float(r["whole_use"]),
                    float(r["plate_peak_use"]),
                )
                for r in windows
            ],
        )
        + """<p><strong>These forces come from a different reinforcement schedule.</strong> Paired ratios use simultaneous saved samples. The upper bound combines independent peaks. Whole pier and plate share are distinct maxima relative to the conditional steel-only resistance.</p>"""
        + selective(out)
        + files("Window"),
    )
    part(
        "04 &nbsp; Brace and connection alternatives",
        table(
            "Section|Width ratio|Linear|Movement|Axial F2|Axial Annex B|Bending",
            [
                (
                    r["section"],
                    *[
                        float(r[k]) if r[k] else "—"
                        for k in (
                            "flat_use",
                            "linear_use",
                            "motion_use",
                            "end_CJP_F2_use",
                            "end_CJP_annex_use",
                            "end_bending_use",
                        )
                    ],
                )
                for r in data("Brace/Summary")
            ],
        )
        + """<p>The R90 face cannot rely on rib restraint. CHS 323.9 × 35 with an internal thickening to 85 mm removes that flat face. These checks use the old demands. The axial and bending screens are separate. Material, weld qualification, connection interaction, RC receiver and changed mass and stiffness are open.</p>"""
        + files("Brace"),
    )
    part(
        "05 &nbsp; Wall plate and confinement",
        f"""<p>Maximum stud interaction for 1 mm bow {peak(plate, "interaction_1mm"):.3f}, for 2 mm {peak(plate, "interaction_2mm"):.3f}. Two-way sharing at 2 mm gives {peak(plate, "interaction_2mm_pair"):.3f} if developed.
    <strong>Collective transfer reaches {peak(plate, "collective_fixture_use"):.3f}.</strong> A 30 mm receiver at Fu ≥ 460 MPa checks pure shear only. The 28 mm web, perimeter continuity and group anchorage still require qualification.</p>
    <p>Separate closed loops in each leaf avoid drilling through the web. Of 1,575 pier rows, {sum(int(r["above_guidance"]) for r in rc)} exceed 4% using net concrete at the boundary. The 700 short-pier exceptions remain with the openings fixed. Review diagonal seats, curved paths and congestion alongside the roof proposal.</p>"""
        + files("Plate"),
    )
    part(
        "06 &nbsp; Recorder audit",
        """<p>1,008 captures across three stiffness cases and seven layouts. Static displacements and end forces retain signs. Modal combinations give force magnitudes. Select Critical for the governing file, end, tag and component. Separate peaks cannot be used as a simultaneous force vector.</p>"""
        + files("Channels")
        + f"<p>Coupling hinges reached {peak(hinges, 'rotation_to_loss'):.2%} of the recorded strength-loss rotation threshold at most. Hinge yield and core concrete strain are different observations. MaterialEvents counts only states actually reached in these windows.</p>"
        + f"<details><summary>Motion inventory · {sum(counts.values())} run folders</summary>"
        + table("Receipt class|Folders", sorted(counts.items()))
        + "<p>Legacy records lack a verified start. The separate archive contains summaries only. An unfinished run may still be active. The inventory establishes project provenance, not operator identity.</p>"
        + files("History")
        + "</details>",
    )
    layers = (
        "".join(files(k, "ifc") for k in ("Stubs", "Brace", "Plate"))
        if private
        else "<p>IFC files are in the local project report. Use the placement lists below for review.</p>"
    )
    part(
        "07 &nbsp; Revit coordination",
        "<p>Use the shared beam-end and plate-edge overlays with just one applicable brace layout. Keep alternatives in separate views. The stubs use the 1000 mm baseline depth.</p>"
        + layers
        + files("Stubs"),
    )
    html.append("</main></html>")
    (out / "index.html").write_bytes(("\n".join(html) + "\n").encode("utf8"))


def selective(out):
    """Text on the selective hoop table, if it exists. [REF docs/source/components/nbc105/p28_detail_report.py.md]"""
    path = out / "RC/Selective.csv"
    if not path.exists():
        return ""
    trial = rows(path)
    changed = sorted({r["beam"] for r in trial if r["depth_mm"] == "1200"})
    spans = out / "RC/Spans.csv"
    check = ""
    if spans.exists():
        limits = rows(spans)
        flags = sum(r["depth_limit"] != "True" for r in limits)
        check = f" NBC Annex A §4.1.1(c) span screen flags {flags} of {len(limits)} proposed locations. Check the actual wall returns."
    return f"""<p>Depth trial on beams {escape(", ".join(changed))} at 480 × 1200. Other members in this subset retain 1000 depth. With revised links, peak upper bound across this subset is {max(float(r["upper_use"]) for r in trial):.4f}. Added gross load is 2.4 kN/m per deepened span.{check} Recheck stiffness, loads, joints and flexure in a new analysis.</p>"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--stop", type=Path)
    execute(**vars(parser.parse_args()))
