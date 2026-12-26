"""Validate and present matched CHS457 full linear runs. [REF docs/validation/CHS457_RECHECK.md]"""

import json
import shutil
from html import escape
from math import isclose, sqrt
from pathlib import Path

from components.nbc105 import chs457 as trial
from components.nbc105 import chs457_forces as ff
from components.nbc105.p28_linear import NAMES, require, rows, save, sha256_file

EXTRA = {
    "End": "Summary Actions Checks Detail",
    "Transfer": "Summary Anchorage Buckling Walls",
    "Hooks": "Summary Ends Conflicts",
}
FILES = {
    **EXTRA,
    "Split": "Summary Ends",
    "Horizontal": "Bands Piers Actions Openings",
    "Vertical": "Bands Schedule Checks Summary",
    "Reactions": "Balance Summary",
    "Forces": "Initial Spectra Layouts Members Braces",
    "Modes": "Audit WallChecks",
    "Brace": "Summary Legs",
    "Frame": "Summary Columns Joints Ends Flags Schedule",
    "Coupling": "Summary Checks Schedule Flags",
    "Plate": "Summary Connectors Anchorage",
}
GROUPS = (
    "gravity",
    "ULS_gravity",
    "ESM_ULS",
    "ESM_SLS",
    "MRSM_ULS",
    "MRSM_SLS",
    "IS_INITIAL",
)


def _verify(root, study, repeat, option):
    initial = rows(option / "Forces/Initial.csv")
    spectra = rows(option / "Forces/Spectra.csv")
    require(len(initial) == 56 and len(spectra) == 84, "incomplete seismic outputs")
    old = {r["layout"]: r for r in rows(study / "Forces/Layouts.csv")}
    new = {r["layout"]: r for r in rows(option / "Forces/Layouts.csv")}
    for name in NAMES:
        a, b = old[name], new[name]
        previous = study / "Run" / name
        fresh = repeat / "Run" / name
        alt = option / "Run" / name
        # Digest every recorded file. Neither the timestamp nor the receipt alone suffices.
        base = trial.mv.receipt(previous)
        rerun = trial.mv.receipt(fresh)
        rerun60 = trial.mv.receipt(alt)
        require(base == rerun and len(rerun) == len(rerun60) == 112, "repeat mismatch")
        for folder, files in ((previous, base), (fresh, rerun), (alt, rerun60)):
            require(
                all(
                    Path(k).name == k and sha256_file(folder / k) == digest
                    for k, digest in files.items()
                ),
                "file digest mismatch",
            )
        require(
            sha256_file(previous / "Verified.json") == a["manifest"]
            and sha256_file(alt / "Verified.json") == b["manifest"],
            "layout binding",
        )
        # Verify the options against the same source geometry even on re-publication.
        ff.verify(root, option, name, geometry=study)
        require(
            a["trial"] != b["trial"]
            and all(
                a[k] == b[k]
                for k in (
                    "reference",
                    "model",
                    "config",
                    "steel",
                    "dampers",
                    "supports",
                    "reinforcement",
                )
            ),
            "crossed trial",
        )
        require(
            int(b["steel"]) == trial.LEGS[name]
            and int(b["dampers"]) == ff.DEVICES[name]
            and int(b["supports"]) == 32,
            "changed layout",
        )
        require(
            all(
                isclose(float(a[k]), float(b[k]), abs_tol=0.001, rel_tol=0)
                for k in ("gravity_kN", "seismic_kN", "preload_kN")
            ),
            "changed mass",
        )
        ic = [r for r in initial if r["layout"] == name]
        sp = [r for r in spectra if r["layout"] == name]
        require(
            len(ic) == 8
            and {r["case"] for r in ic}
            == {
                f"IS_INITIAL_{d}_{sign}_E{e}"
                for d in "XY"
                for sign in ("POS", "NEG")
                for e in ("minus", "plus")
            }
            and all(
                (float(r["D"]), float(r["L"]), abs(float(r["E"]))) == (1.2, 0.5, 1.5)
                for r in ic
            ),
            "initial cases",
        )
        require(
            len(sp) == 12
            and {(r["state"], r["axis"], r["ecc"]) for r in sp}
            == {
                (s, a, e)
                for s in ("ULS", "SLS")
                for a in "XY"
                for e in ("E0", "Eminus", "Eplus")
            },
            "spectra",
        )
        for r in sp:
            raw, esm, scale, scaled = [
                float(r[k]) for k in ("raw_kN", "esm_kN", "scale", "scaled_kN")
            ]
            require(
                raw > 0
                and isclose(scale, max(1, esm / raw))
                and isclose(scaled, raw * scale),
                "force scaling",
            )
        yield {
            "layout": name,
            "reference_files_matched": len(rerun),
            "alternative_files": len(rerun60),
            "M45_trial": a["trial"],
            "M60_trial": b["trial"],
            "M45_repeat_manifest": sha256_file(fresh / "Verified.json"),
            "M60_manifest": b["manifest"],
            "initial_cases": len(ic),
            "spectra": len(sp),
            "min_scale": min(float(r["scale"]) for r in sp),
            "max_scale": max(float(r["scale"]) for r in sp),
        }


def _cuts(study, option):
    previous = rows(study / "Modes/WallChecks.csv")
    new = rows(option / "Modes/WallChecks.csv")

    def index(data):
        keys = {(r["layout"], r["pier"], r["action"]): r for r in data}
        require(len(keys) == len(data) == 11025, "incomplete or duplicate wall cuts")
        return keys

    old, updated = index(previous), index(new)
    require(old.keys() == updated.keys(), "unmatched cuts")
    for name in NAMES:
        for case in GROUPS:
            pairs = [
                (r, updated[k]) for k, r in old.items() if k[0] == name and k[2] == case
            ]
            require(len(pairs) == 225, "incomplete wall case")
            for r, s in pairs:
                require(
                    r["L_mm"] == s["L_mm"]
                    and all(
                        isclose(float(rec["saved_limit_MPa"]), 0.62 * sqrt(grade))
                        for rec, grade in ((r, 45), (s, 60))
                    ),
                    "wall mismatch",
                )
            ref, new = zip(*pairs, strict=True)
            peak = max(new, key=lambda r: float(r["gross_index"]))
            gross = [float(r["gross_index"]) for r in new]
            net_all = [v * 600 / 572 for v in gross]
            yield {
                "layout": name,
                "action": case,
                "M45_peak": max(float(r["gross_index"]) for r in ref),
                "M45_over": sum(float(r["gross_index"]) > 1 for r in ref),
                "M60_peak": max(gross),
                "M60_over": sum(v > 1 for v in gross),
                "M60_critical": peak["pier"],
                "M60_net_concrete_only": max(net_all),
                "M60_net_over": sum(v > 1 for v in net_all),
                "M60_bonded_RC": max(float(r["rc_net_index"]) for r in new),
                "M60_plate": max(float(r["plate_interaction"]) for r in new),
                "min_transfer_kN": max(
                    0,
                    (float(peak["gross_MPa"]) * 600 - 0.62 * sqrt(60) * 572)
                    * 0.8
                    * float(peak["L_mm"])
                    / 1000,
                ),
                "release": "OPEN",
            }


def _web(root, study, option):
    # [REF NBC105-2025 Annex A §§5.1–5.2, printed pp. 76–77]
    # Only web bars count toward pt. Omit edge cages and use the gross ratio
    # even on the narrower net sensitivity. No plate or steel credit at the cap.
    from math import pi

    from components.nbc105.annex_a_rc_detailing import rc_wall_shear_design

    steel = 2 * pi * 20**2 / 4
    ratio = steel / (600 * 100)
    inventory = {}
    for n in NAMES:
        path = (
            root
            / n
            / "09_SOFTWARE_DIAGNOSTICS/REINFORCEMENT_DESIGN/20261226_114843/Reinforcement_Design.json"
        )
        require(sha256_file(path) == ff.DESIGN[n], "web schedule identity")
        design = json.loads(path.read_bytes())
        require(
            design["steel_fy_MPa"] == 500 and len(design["walls"]) == 225,
            "web inventory",
        )
        for w in design["walls"]:
            require(
                w["web_bars"] == w["horizontal_bars"] == [20, 100]
                and (w["thickness_mm"], w["plate_mm"]) == (600, 28)
                and isclose(w["web_ratio"], ratio)
                and 100 <= min(w["length_mm"] / 5, 450, 3 * 572)
                and ratio >= 0.0025,
                "changed wall reinforcement",
            )
            inventory[n, w["pier"]] = w["length_mm"]
    require(len(inventory) == 1575, "duplicate wall inventory")
    for grade, folder in ((45, study), (60, option)):
        for r in rows(folder / "Modes/WallChecks.csv"):
            n, pier = r["layout"], r["pier"]
            L = inventory[n, pier]
            require(L == float(r["L_mm"]), "wall length mismatch")
            demand = float(r["gross_MPa"]) * 600 * 0.8 * L / 1000
            rc = float(r["rc_net_MPa"]) * 572 * 0.8 * L / 1000
            record = {
                "layout": n,
                "pier": pier,
                "action": r["action"],
                "grade_MPa": grade,
                "L_mm": L,
                "web_pct": 100 * ratio,
                "provided_mm2_per_100": steel,
                "total_kN": demand,
                "bonded_RC_kN": rc,
            }
            for label, width, v in (
                ("gross", 600, demand),
                ("net_all", 572, demand),
                ("bonded", 572, rc),
            ):
                result = rc_wall_shear_design(
                    thickness_mm=width,
                    wall_length_mm=L,
                    fck_mpa=grade,
                    fy_mpa=500,
                    vertical_ratio=ratio,
                    horizontal_spacing_mm=100,
                    factored_shear_kn=v,
                    rectangular=True,
                )
                required = result["required_horizontal_mm2"]
                record[label + "_area_index"] = (
                    max(0.0025 * 600 * 100, required) / steel
                    if required is not None
                    else "SECTION"
                )
            yield dict(record, release="OPEN")


def collect(root, study, repeat, option):
    """Freeze a portable evidence set after checking physical layout and file hashes.
    [REF docs/validation/CHS457_RECHECK.md]
    """
    out = study / "Recheck"
    verified = list(_verify(root, study, repeat, option))
    summary = list(_cuts(study, option))
    save(out / "Web.csv", list(_web(root, study, option)))
    save(out / "Matched.csv", verified)
    save(out / "WallCases.csv", summary)
    for folder, names in FILES.items():
        for name in names.split():
            source = option / folder / (name + ".csv")
            require(source.stat().st_size > 0, "empty trial " + source.name)
            shutil.copyfile(source, out / (folder + "_" + name + ".csv"))
    return out


def links():
    """Table names for native and public editions. [REF docs/validation/CHS457_RECHECK.md]"""
    return {
        **{k: (k + " · M45", v.split()) for k, v in EXTRA.items()},
        "Recheck": (
            "M60 trial and paired reruns",
            [
                "Matched",
                "WallCases",
                "Web",
                *(k + "_" + s for k, v in FILES.items() for s in v.split()),
            ],
        ),
    }


def _bars(sub, table, matched):
    bands = rows(sub / "Horizontal_Bands.csv")
    end = rows(sub / "Vertical_Bands.csv")
    reactions = rows(sub / "Reactions_Summary.csv")
    require(
        len(reactions) == 7
        and {r["layout"] for r in reactions} == set(NAMES)
        and all(
            r["trial"] == matched[r["layout"]]["M60_trial"]
            and r["supports"] == "32"
            and r["base_piers"] == "9"
            and r["signed_cases"] == "34"
            for r in reactions
        ),
        "reaction identity",
    )
    groups = {(r["length_mm"], r["from_storey"]): r for r in end}
    require(
        len(bands) == len(groups) == len(end) == 15
        and set(groups) == {(r["length_mm"], r["first"]) for r in bands},
        "wall bands",
    )
    result = []
    for r in bands:
        b = groups[r["length_mm"], r["first"]]
        result.append(
            [
                f"{int(r['length_mm']) / 1000:g} m",
                r["first"] + "–" + r["last"],
                f"Ø{b['web_mm']} @ {b['spacing_mm']}",
                f"Ø{r['each_face_mm']} @ {r['design_pitch_mm']}",
                f"Ø{r['each_face_mm']} @ {r['pitch_mm']}",
                f"{b['bars_each_end']} × Ø{b['end_mm']}",
                f"{100 * float(b['end_ratio']):.2f}%",
                f"Ø{b['hoop_mm']} @ {b['hoop_pitch_mm']}",
                r["net_section_flags"],
            ]
        )
    critical = max(float(r["max_cut_kN"]) for r in reactions)
    return f"""<h3 id="wall-bars">Wall reinforcement from pier forces · M0–M6</h3>
<p>238 signed cases reconciled against 32 supports. After accounting for direct loads at the base, the largest force difference between the nine base pier cuts and 14 core supports was {critical:.2e} kN. Upper storeys use their own cuts. MRSM uses modal combinations.</p>
<p>Both web directions use two faces. Dimensions and spacing are in mm. The design column uses factored gravity and MRSM. The next column also covers the ESM comparison wherever the section limit permits an area calculation. Boundary quantities apply to each end.</p>
{table(["Length", "Storeys", "Vertical", "Horizontal design", "+ ESM check", "End bars", "End ratio", "Trial hoops", "Net flags"], result)}
<aside>Proposed reinforcement only. The lowest five storeys of the 2 m piers exceed the 4% practical boundary guidance. Opening trim, plate clearance, anchorage and splices need coordination. The short-pier geometry and transfer exceptions remain open.</aside>
<a href="Recheck/Horizontal_Piers.csv">225 pier schedules</a><a href="Recheck/Horizontal_Actions.csv">Shear by cut</a><a href="Recheck/Vertical_Checks.csv">Axial and bending</a><a href="Recheck/Vertical_Summary.csv">Vertical checks by layout</a><a href="Recheck/Horizontal_Openings.csv">100 openings</a><a href="Recheck/Reactions_Balance.csv">Support reactions</a>"""


def render(out, table, local):
    """Present both material assumptions without merging their governing checks.
    [REF docs/validation/CHS457_RECHECK.md]
    """
    sub = out / "Recheck"
    data = {
        n: rows(sub / (n + ".csv"))
        for n in (
            "Forces_Layouts",
            "Matched",
            "WallCases",
            "Frame_Summary",
            "Coupling_Summary",
            "Brace_Summary",
            "Transfer_Summary",
            "Hooks_Summary",
            "Frame_Columns",
            "Frame_Joints",
        )
    }

    def by_layout(k):
        data_rows = data[k]
        require(
            len(data_rows) == 7 and [r["layout"] for r in data_rows] == list(NAMES),
            "layout order " + k,
        )
        return {r["layout"]: r for r in data_rows}

    layouts = by_layout("Forces_Layouts")
    matched = by_layout("Matched")
    braces = by_layout("Brace_Summary")

    def by_case(k):
        index = {(r["layout"], r["action"]): r for r in data[k]}
        required = set(GROUPS[:-1] if k == "Frame_Summary" else GROUPS)
        require(
            len(index) == len(data[k])
            and set(index) == {(n, g) for n in NAMES for g in required},
            "case set " + k,
        )
        return index

    cuts, frame, coupling = map(
        by_case, ("WallCases", "Frame_Summary", "Coupling_Summary")
    )
    response = []
    redesign = []
    for name in NAMES:
        row = layouts[name]
        require(
            matched[name]["M60_trial"] == row["trial"]
            and matched[name]["reference_files_matched"] == "112",
            "unbound grade",
        )
        response.append(
            [
                name,
                f"{float(row['gravity_kN']):,.0f}",
                f"{float(row['seismic_kN']):,.0f}",
                f"{float(row['initial_ratio']):.4f}",
                f"{float(row['min_mass_pct']):.2f}",
                *(
                    f"{float(row[k + '_pct']):.4f}%"
                    for k in ("uls_esm", "uls_mrsm", "sls_esm", "sls_mrsm")
                ),
            ]
        )
        w = cuts[name, "ESM_ULS"]
        redesign.append(
            [
                name,
                w["M45_over"],
                w["M60_over"],
                f"{float(w['M60_peak']):.4f}",
                f"{float(w['M60_net_concrete_only']):.4f}",
                f"{float(w['M60_bonded_RC']):.4f}",
                f"{float(cuts[name, 'MRSM_ULS']['M60_peak']):.4f}",
                f"{float(w['min_transfer_kN']):.1f}",
            ]
        )
    cases = []
    for case in GROUPS:

        def results(index, case=case):
            if (NAMES[0], case) not in index:
                return "Separate"
            rr = [index[n, case] for n in NAMES]
            return f"{max(float(r['trial_peak']) for r in rr):.6f} / {sum(int(r['trial_over']) for r in rr)}"

        anchor = [
            r
            for r in data["Transfer_Summary"]
            if r["embed_mm"] == "2400" and r["action"].removesuffix("_bound") == case
        ]
        require(len(anchor) == 7, "anchor case")
        cases.append(
            [
                case,
                results(frame),
                results(coupling),
                sum(int(cuts[n, case]["M60_over"]) for n in NAMES),
                sum(int(r[case + "_over"]) for r in braces.values()),
                sum(int(r["pryout_over"]) for r in anchor),
            ]
        )
    [ends] = [r for r in data["Hooks_Summary"] if r["level"] == "ALL"]
    split = rows(sub / "Split_Ends.csv")
    require(
        len(split) == len({(r["beam"], r["zone"]) for r in split}) == 550,
        "incomplete split trial",
    )
    columns = data["Frame_Columns"]
    joints = data["Frame_Joints"]
    require(len(columns) == 450 and len(joints) == 900, "joint checks")
    web = rows(sub / "Web.csv")
    require(
        len(web)
        == len({(r["layout"], r["pier"], r["action"], r["grade_MPa"]) for r in web})
        == 22050,
        "missing or duplicate web checks",
    )
    design = [r for r in web if r["action"] != "IS_INITIAL" and r["grade_MPa"] == "60"]
    require(len(design) == 9450, "web coverage")
    section = sum(r["net_all_area_index"] == "SECTION" for r in design)
    webpeak = max(
        float(r["gross_area_index"])
        for r in design
        if r["gross_area_index"] != "SECTION"
    )
    embed = []
    for depth in ("2400", "3000", "4000", "5000", "6000"):
        indices = []
        for action in ("ESM_ULS", "MRSM_ULS_bound", "IS_INITIAL"):
            checks = [
                r
                for r in data["Transfer_Summary"]
                if r["embed_mm"] == depth and r["action"] == action
            ]
            require(
                len(checks) == 7 and {r["layout"] for r in checks} == set(NAMES),
                "missing base checks",
            )
            indices.append(
                f"{max(float(r['pryout_index']) for r in checks):.3f} / {sum(int(r['pryout_over']) for r in checks)}"
            )
        embed.append([depth, *indices])
    references = (
        '<a href="../StudioNet60/index.html">Both Studios · M60 views</a><a href="../Revit/Net60/index.html">Revit · M60 IFC</a>'
        if local
        else ""
    )
    guide = (
        (
            Path(__file__).resolve().parents[2] / "docs/validation/CHS457_RECHECK.md"
        ).as_uri()
        if local
        else "../../../docs/validation/CHS457_RECHECK.md"
    )
    return f"""<section id="rerun"><h2>M60 wall trial · seven fresh linear analyses</h2>
<p>CHS 457.2 × 19.05 · 600 mm overall wall · centred P28 · 572 mm net concrete. Only plated wall concrete changes grade and stiffness representation. M45 reference reruns matched 784 files. Reference sections and Claude's R84 histories stay separate.</p>
{references}<a href="{escape(guide)}">Method and limits</a><a href="Recheck/Matched.csv">Run identity</a><a href="Recheck/Forces_Spectra.csv">Base shear scaling</a>
<h3>Response and peak drift</h3>
{table(["Layout", "D + L kN", "Seismic kN", "P–Δ", "Min mass %", "ESM ULS", "MRSM ULS", "ESM SLS", "MRSM SLS"], response)}
<h3>ULS wall shear · ESM comparison and MRSM design</h3>
{table(["Layout", "M45 ESM flags", "M60 ESM flags", "ESM gross", "All shear on 572", "Bonded RC", "MRSM gross", "Min transfer kN"], redesign)}
<p>Indices divide shear stress by the grade-specific NBC limit. The minimum transfer is a lower bound at the governing ESM cut if the concrete alone takes no more than its net limit. The bonded model enforces shared motion. It cannot establish connector strength.</p>
{_bars(sub, table, matched)}
<details><summary>Original assumption · Ø20 at 100 mm each way</summary><p>Original two-curtain assumption only. Maximum gross horizontal area demand / provision is {webpeak:.3f} outside the initial diagnostic. On the net web with no transfer, {section} cuts reach the section limit. Extra bars alone cannot clear them.</p></details>
<h3>M60 trial · common reinforcement and separate sensitivities</h3>
{table(["Action", "Beam peak / flags", "Coupling peak / flags", "Gross wall flags", "CHS axial flags", "Pryout over / 63"], cases)}
<p>Column peak {max(float(r["use"]) for r in columns):.4f} across 450 positions. {sum(r["joint_shear"] != "PASS" for r in joints)} joint shear exceptions across 900 directions. IS initial is a stability diagnostic. Pryout is a separate 2.4 m embedment sensitivity with assumed foundation concrete.</p>
<details><summary>Foundation sensitivity · pryout index and flagged bases out of 63</summary>
{table(["Extension mm", "ULS ESM", "ULS MRSM bound", "IS initial"], embed)}
<p>Assumed 5,000 psi cracked concrete, idealized stud groups. Extension is the depth of plate below the base. Raft geometry, edge distances and transfer of overturning moment remain unverified. No extension has been adopted.</p></details>
<aside><b>Detailing remains open.</b> The compact beam-end option has {ends["vertical_overlaps"]} overlaps and {ends["vertical_contacts"]} contacts. Split layers change {ends["changed_depth"]} bar depths and exceed the strength limit at {sum(float(r["trial_peak"]) > 1 for r in split)} of 550 ends. Reject this arrangement. No seat, stub or extra anchorage mass has been added. Check the receiver, pin clearance, cyclic behaviour and foundation group before adoption.</aside>
<a href="Recheck/Split_Ends.csv">Split layers</a><a href="Recheck/End_Checks.csv">Brace ends</a><a href="Recheck/Transfer_Summary.csv">Anchor depths</a><a href="Recheck/Hooks_Ends.csv">Hook conflicts</a><a href="Recheck/Frame_Schedule.csv">Beam bars</a><a href="Recheck/Coupling_Schedule.csv">Coupling cages</a><a href="Recheck/Web.csv">Original web comparison</a><a href="Recheck/WallCases.csv">All wall cases</a></section>"""
