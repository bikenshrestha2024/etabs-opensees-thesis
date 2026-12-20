"""Build a read-only crosswalk of the Direct M6 material calls and sensitivity evidence.

[REF m6_material_register.py.md]
[REF components/sections/verified_source_values.py]
"""

import argparse
import csv
import hashlib
import json
import math
import re
from pathlib import Path
from urllib.parse import urlsplit

from .m6_wall_audit import read, require

FIELDS = (
    "id",
    "group",
    "model",
    "parameter",
    "value",
    "unit",
    "status",
    "sensitivity",
    "basis",
    "impact",
    "source",
    "refs",
)
CITE = ("id", "authors", "year", "title", "venue", "doi", "url", "locator", "use")
ARCHIVE = "Native_Assembly_And_Gravity.json"


def controls(direct):
    """Use the archived solution and reconcile the published example separately."""
    from components.sections.verified_source_values import value

    a, b = (read(direct / o / ARCHIVE) for o in ("XY", "YX"))
    for item in (a, b):
        require(
            item["scope"]["layout"] == "M6" and item["gravity"]["gravity_frozen"],
            "Expected M6 with frozen gravity",
        )
    require(
        a["scope"]["orientation"] == "XY" and b["scope"]["orientation"] == "YX",
        "Orientation mismatch",
    )
    for section, skip in (
        ("damping", ()),
        ("scope", ("orientation",)),
        ("gravity", ("elapsed_seconds", "elapsed_seconds_before_freeze")),
        ("step_trial", ("available_at_launch_gib", "commit_free_at_launch_gib")),
    ):
        left, right = (
            {k: v for k, v in item[section].items() if k not in skip} for item in (a, b)
        )
        require(left == right, "Inconsistent XY and YX " + section)
    d = a["damping"]
    st = a["step_trial"]
    grav = a["gravity"]
    scope = a["scope"]
    ref = "nist_rc_frame_example.rayleigh_"
    z = value(ref + "ratio", "1")
    T = d["fundamental_period_s"]
    t1, t2 = d["anchor_periods_s"]
    require(
        math.isclose(
            T, math.tau / math.sqrt(d["gravity_loaded_eigenvalues_rad2_s2"][0])
        ),
        "Inconsistent fundamental period",
    )
    require(
        d["target_damping_ratio"] == z
        and all(
            math.isclose(t / T, value(ref + "period_" + suffix, "1"))
            for t, suffix in [(t1, "long"), (t2, "short")]
        ),
        "NIST example changed",
    )
    alpha = d["alpha_mass_per_s"]
    beta = d["beta_initial_stiffness_s"]
    for t in (t1, t2):
        omega = math.tau / t
        require(
            math.isclose(0.5 * (alpha / omega + beta * omega), z),
            "Damping coefficient mismatch",
        )
    require(
        d["method"] == "INITIAL_STIFFNESS_STRUCTURAL_REGIONS"
        and len(d["active_fvd_tags"]) == 40
        and d["excluded_element_types"]["TwoNodeLink"] == 40,
        "Damper exclusion changed",
    )
    require(
        len(scope["physical_supports"]) == 32
        and st["test"] == "NormDispIncr"
        and st["adaptive_halving"],
        "Support or test mismatch",
    )
    citations = [
        (
            "A01",
            "Applied Technology Council",
            "2017",
            "Guidelines for Nonlinear Structural Analysis for Design of Buildings, Part IIb – Reinforced Concrete Moment Frames",
            "NIST GCR 17-917-46v3",
            d["source_doi"],
            "https://doi.org/" + d["source_doi"],
            "Appendix B, §B.4.7, printed p. B-18. Damping paragraph, no table or figure.",
            "The RC example supplies two periods relative to T1 and the target ratio. The periods in seconds and coefficients were computed for M6.",
        ),
        (
            "A02",
            "OpenSees developers",
            "Online",
            "NormDispIncr test",
            "OpenSees documentation",
            "—",
            "https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispIncr.html",
            "§3.2.4.2, command and notes. Unpaginated.",
            "Defines the displacement increment norm. The tolerance and iteration limit are project controls.",
        ),
        (
            "A03",
            "OpenSeesPy contributors",
            "Online",
            "Newmark method",
            "OpenSeesPy documentation",
            "—",
            "https://openseespydoc.readthedocs.io/en/latest/src/newmark.html",
            "Command and Notes, average acceleration. Unpaginated.",
            "Integrator meaning. Step size and retry rules are separate project choices.",
        ),
        (
            "A04",
            "M6 project team",
            "2026",
            "M6 Edge Kobe, Direct XY and YX assembly and gravity receipts",
            "Private analysis archive",
            "—",
            "",
            ARCHIVE
            + " in each orientation, scope, gravity, step_trial and damping objects.",
            "Run inputs and derivations, not independent validation. Model and driver fingerprints are retained in the register.",
        ),
        (
            "A05",
            "OpenSeesPy contributors",
            "Online",
            "Krylov-Newton algorithm",
            "OpenSeesPy documentation",
            "—",
            "https://openseespydoc.readthedocs.io/en/latest/src/krylovNewton.html",
            "§5.5.5, algorithm and arguments. Unpaginated.",
            "Method for local solver comparison. All timings are local measurements.",
        ),
    ]
    rows = []

    def add(n, group, model, key, num, unit, status, sens, basis, effect, where, refs):
        rows.append(
            dict(
                zip(
                    FIELDS,
                    (
                        f"A{n:03}",
                        group,
                        model,
                        key,
                        num,
                        unit,
                        status,
                        sens,
                        basis,
                        effect,
                        ARCHIVE + " · " + where,
                        refs,
                    ),
                    strict=True,
                )
            )
        )

    active = "Active · project"
    damp = "Structural damping"
    dyn = "Time integration"
    observed = "One setting in Direct. No calibrated sensitivity interval."
    add(
        1,
        damp,
        "Eigenanalysis",
        "Loaded first period",
        T,
        "s",
        "Computed",
        observed,
        "2π divided by the square root of the first eigenvalue after gravity.",
        "Changes with the assembled stiffness and mass. Recompute after changing wall laws.",
        "damping.fundamental_period_s",
        ["A04"],
    )
    add(
        2,
        damp,
        "Regional Rayleigh",
        "Target damping",
        z,
        "ratio",
        "Active · literature example",
        observed,
        "NIST RC example, 2.5% at both anchors. Transfer to this core requires justification.",
        "Controls inherent dissipation. Count the FVD response separately.",
        "damping.target_damping_ratio",
        ["A01", "A04"],
    )
    for i, (label, t, formula) in enumerate(
        [("Long", t1, "1.5 × T1"), ("Short", t2, "0.25 × T1")], 3
    ):
        add(
            i,
            damp,
            "Regional Rayleigh",
            label + " anchor",
            t,
            "s",
            "Computed",
            observed,
            formula + " from the gravity-loaded eigenproblem.",
            "Sets the frequencies where the damping ratio is enforced.",
            "damping.anchor_periods_s",
            ["A01", "A04"],
        )
    for i, key, num, unit in (
        (5, "Mass coefficient", alpha, "1/s"),
        (6, "Initial stiffness coefficient", beta, "s"),
    ):
        add(
            i,
            damp,
            "Regional Rayleigh",
            key,
            num,
            unit,
            "Computed",
            observed,
            "Solve 2ζ = α/ω + βω at both anchor frequencies. Both equations checked against XY and YX.",
            "Mass contribution increases at long periods. Stiffness contribution increases at short periods.",
            "damping.alpha_mass_per_s"
            if i == 5
            else "damping.beta_initial_stiffness_s",
            ["A01", "A04"],
        )
    add(
        7,
        damp,
        "Regional Rayleigh",
        "Excluded element families",
        ", ".join(sorted(d["excluded_element_types"])),
        "—",
        active,
        observed,
        "Archived region exclusions for the initial-stiffness term.",
        "Excludes the device links from stiffness damping. Mass damping still requires its own check.",
        "damping.excluded_element_types",
        ["A04"],
    )
    add(
        8,
        "Gravity",
        "Static preload",
        "Vertical applied load",
        grav["applied_vertical_load_kN"],
        "kN",
        "Computed",
        observed,
        "Frozen D + 0.30L on the Direct building, downward magnitude.",
        "Sets axial forces before the earthquake. Keep 1D + 1L and NBC seismic weight separate.",
        "gravity.applied_vertical_load_kN",
        ["A04"],
    )
    add(
        9,
        "Gravity",
        "Static preload",
        "Load steps",
        grav["steps"],
        "count",
        active,
        observed,
        "Equal increments before freezing gravity at 32 supports.",
        "A changed path can change the initial nonlinear state.",
        "gravity.steps",
        ["A04"],
    )
    add(
        10,
        dyn,
        "Adaptive Newmark",
        "Nominal step",
        st["dt_s"],
        "s",
        active,
        "Local joint tests at 10, 5 and 2.5 ms. Tower halves on rejection.",
        "Recorded step before adaptive cuts.",
        "Compare common times and local extrema. Smaller steps need independent convergence checks.",
        "step_trial.dt_s",
        ["A03", "A04"],
    )
    add(
        11,
        dyn,
        st["test"],
        "Tolerance",
        st["tolerance"],
        "mixed",
        active,
        "Local reversal uses 1e-8. Different problem, no direct equivalence.",
        "Limits the norm of the solution increment. Translational and rotational terms coexist.",
        "Small corrections can coexist with large unbalanced forces. Check free force and moment separately.",
        "step_trial.tolerance",
        ["A02", "A04"],
    )
    add(
        12,
        dyn,
        st["test"],
        "Iteration cap",
        st["max_iterations"],
        "count",
        active,
        "24 in Direct and joint controls.",
        "Each rejected attempt uses solver work without advancing time.",
        "An iteration cap does not test physical capacity.",
        "step_trial.max_iterations",
        ["A02", "A04"],
    )
    add(
        13,
        dyn,
        "Adaptive Newmark",
        "Maximum halving depth",
        st["max_depth"],
        "count",
        active,
        "Minimum permitted step "
        + format(st["dt_s"] * 1000 / 2 ** st["max_depth"], ".7g")
        + " ms.",
        "The nominal step is halved at each subdivision level.",
        "Frequent cuts increase solve cost. The minimum permitted step is not a measured minimum.",
        "step_trial.max_depth",
        ["A04"],
    )
    add(
        14,
        dyn,
        "Nonlinear solution",
        "First algorithm",
        st["algorithm"],
        "—",
        active,
        "Tested locally against Krylov–Newton. Rejected tower steps use line search.",
        "Direct uses Newton on the first attempt.",
        "Tangent reuse can reduce local cost. A new algorithm can change accepted steps.",
        "step_trial.algorithm and scope.recovery_policy",
        ["A04", "A05"],
    )
    return rows, [dict(zip(CITE, r, strict=True)) for r in citations]


def normalize(batches):
    """Keep different locators for one document, without repeating its bibliographic entry."""
    rows = []
    bibliography = {}
    index = {}
    targets = {}
    for records, citations in batches:
        for c in citations:
            require(
                set(c) == set(CITE) and all(isinstance(v, str) for v in c.values()),
                "Invalid reference",
            )
            uid = c["id"]
            require(
                uid not in targets and re.fullmatch(r"[A-Z]+[0-9]+", uid),
                "Invalid or repeated reference " + uid,
            )
            require(
                not c["url"] or urlsplit(c["url"]).scheme == "https",
                "Unsafe URL for " + uid,
            )
            doi = c["doi"].lower().strip().removeprefix("https://doi.org/")
            key = (
                doi
                if doi.startswith("10.")
                else (c["url"].rstrip("/") or c["title"]).casefold()
            )
            if uid in ("W08", "F14") and "2025" in c["year"] and "Nepal" in c["title"]:
                key = "NBC105-2025"
            dest = index.setdefault(key, uid)
            if dest == uid:
                bibliography[uid] = dict(c)
            else:
                ref = bibliography[dest]
                for field in ("locator", "use"):
                    if c[field] and c[field] not in ref[field]:
                        ref[field] += " · " + c[field]
            targets[uid] = dest
        rows.extend(records)
    ids = set()
    output = []
    for rec in rows:
        require(
            set(rec) == set(FIELDS),
            "Incomplete or unexpected fields " + str(rec.get("id")),
        )
        uid = rec["id"]
        require(
            re.fullmatch(r"[A-Z]+[0-9]+", uid) and uid not in ids,
            "Duplicate or invalid parameter " + uid,
        )
        ids.add(uid)
        require(
            isinstance(rec["refs"], list)
            and rec["refs"]
            and all(r in targets for r in rec["refs"]),
            "Missing provenance " + uid,
        )
        require(
            all(
                str(rec[k]).strip() and rec[k] is not None
                for k in FIELDS
                if k != "refs"
            ),
            "Blank field " + uid,
        )
        require(
            not isinstance(rec["value"], float) or math.isfinite(rec["value"]),
            "Nonfinite value " + uid,
        )
        output.append(
            dict(rec, refs=list(dict.fromkeys(targets[x] for x in rec["refs"])))
        )
    referenced = {rid for r in output for rid in r["refs"]}
    return output, [c for k, c in bibliography.items() if k in referenced]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def evidence(direct):
    w = direct / "Window_245_345"
    a = read(direct / "XY" / ARCHIVE)
    devices = read(direct / "XY" / "Native_Device_Assignment.json")
    require(
        devices == read(direct / "YX" / "Native_Device_Assignment.json")
        and devices["model_sha256"] == a["scope"]["model_sha256"],
        "Device or model fingerprint changed",
    )
    review = read(w / "Review.json")
    result = []
    locations = {}
    checks = []
    for axis in ("XY", "YX"):
        window = review[axis]["window"]
        total = review[axis]["total"]
        peak = total["peak"]
        require(
            math.isclose(total["end"], 3.45) and math.isclose(window["start"], 2.45),
            "Window endpoints changed",
        )
        moves = read_csv(w / (axis + "_Devices.csv"))
        locations[axis] = {int(r["tag"]): r for r in moves}
        signals = read_csv(
            direct / "Response_Checkpoints" / ("M6_Kobe_3p45s_" + axis + ".csv")
        )
        require(
            math.isclose(float(signals[-1]["time_s"]), 3.45)
            and len(signals) == total["accepted_steps"] + 1,
            "Recorder clock mismatch",
        )

        def largest(signal, rows=signals):
            return max((float(row[signal]) for row in rows), key=abs)

        result.append(
            {
                "Input": axis,
                "Through s": total["end"],
                "Steps": total["accepted_steps"],
                "Window retries": window["rejected"],
                "Recovered": window["recovered"],
                "Wall 405 kN": peak["wall_Fz_kN"][0],
                "Strain µε": peak["strain_ue"][0],
                "FVD kN": peak["FVD_kN"][0],
                "Free kN": peak["max_force_kN"][0],
                "Free kN m": peak["max_moment_kNm"][0],
                "Gap %": total["peak_gap_pct_of_peak_input"],
                "Device work kJ": total["device_work_kJ"],
                "Base X kN": largest("base_X_kN"),
                "Base Y kN": largest("base_Y_kN"),
                "Roof X mm": largest("roof_X_mm"),
                "Roof Y mm": largest("roof_Y_mm"),
                "Drift X %": largest("max_abs_drift_X_pct"),
                "Drift Y %": largest("max_abs_drift_Y_pct"),
            }
        )
    links = []
    for e in sorted(devices["links"], key=lambda x: x["solver_tag"]):
        tag = e["solver_tag"]
        links.append(
            {
                "Tag": tag,
                "Group": e["group"],
                "Axis": e["axis"],
                "Storey": e["level"],
                "Actual bay": e["bay"],
                "Source frame": e["source_frame"],
                "Workbook bay": e["workbook_bay"],
                "Workbook cell": e["cell"],
                "Node i": e["nodes"][0],
                "Node j": e["nodes"][1],
                **{
                    f"{axis} peak kN": float(data[tag]["all_force_kN"])
                    for axis, data in locations.items()
                },
            }
        )
    require(len(links) == len({x["Tag"] for x in links}) == 40, "Device count")
    sub = w / "WallTrial" / "Native"
    wall = read(sub / "Report.json")
    require(
        digest(sub / "History.csv") == wall["history_sha256"],
        "Wall trial history changed",
    )
    tests = []
    for r in wall["full"]:
        tests.append(
            {
                "Wall": r["area"],
                "Law": r["variant"],
                "Subdivision": r["subdivision"],
                "Status": r["status"],
                "Through s": r.get("last_s"),
                "Shear kN": r.get("peak_shear_kN"),
                "Free kN": r.get("max_free_force_kN"),
                "Free kN m": r.get("max_free_moment_kNm"),
                "Signed work kJ": r.get("signed_work_kNm"),
            }
        )
    bench = [
        {
            "Wall": r["area"],
            "Law": r["variant"],
            "Through s": r["coarse"]["last_s"],
            "Shear kN": r["coarse"]["peak_shear_kN"],
            "Speed vs Direct": r["solve_speedup_vs_direct"],
            "Free kN": r["coarse"]["max_free_force_kN"],
        }
        for r in wall["benchmark"]
    ]
    for suite in ("Native", "Algorithms", "Series", "Fine"):
        folder = w / "JointTrial" / suite
        report = read(folder / "Report.json")
        require(
            digest(folder / "History.csv") == report["history_sha256"],
            "Joint history changed",
        )
        for key, info in report["results"].items():
            r = info["runs"][0]
            require(
                all(
                    run["complete"] == r["complete"]
                    and run["accepted_s"] == r["accepted_s"]
                    for run in info["runs"]
                ),
                "Repeatability failure " + key,
            )
            p = r["peak_abs"]
            checks.append(
                {
                    "Suite": suite,
                    "Case": key,
                    "Wall": r["variant"],
                    "Solver": r["algorithm"],
                    "K factor": r["K_factor"],
                    "Drift %": 100 * r["drift"],
                    "Step ms": 1000 * r["dt"],
                    "Through s": round(r["accepted_s"], 8),
                    "Outcome": "Completed" if r["complete"] else "Stopped",
                    "Repeats": len(info["runs"]),
                    "Solve s": info.get("median_solve_s"),
                    "Shear kN": p["shear_kN"],
                    "Free kN": p["free_kN"],
                    "Slip 462 mm": p["h462_mm"],
                    "Slip 710 mm": p["h710_mm"],
                    "Link 105009 kN": p["link105009_kN"],
                }
            )
    return {
        "Kobe": result,
        "Links": links,
        "Pier cost": bench,
        "Wall tests": tests,
        "Joint tests": checks,
    }, wall["coupons"]


def study_matrix(rows, tables):
    """Separate deliberate perturbations from spatial variation and unknown bounds."""
    val = {x["id"]: x["value"] for x in rows}
    labels = {x["id"]: x["parameter"] for x in rows}
    for code, expected in {
        "W024": "Compression input",
        "W127": "wall.fpcc_mpa",
        "W233": "Direct peak",
        "F207": "Cd",
        "F208": "alpha",
        "F209": "K",
        "F247": "Upper Cd factor",
        "F248": "Lower Cd factor",
        "A002": "Target damping",
    }.items():
        require(labels.get(code) == expected, "Sensitivity ID changed " + code)

    def levels(field):
        return ", ".join(
            f"{a:g}" for a in sorted({r[field] for r in tables["Joint tests"]})
        )

    result = []

    def add(topic, ids, settings, scope, decision):
        result.append(
            {
                "Factor": topic,
                "Parameter IDs": ids,
                "Values or alternatives": settings,
                "Evidence": scope,
                "Interpretation": decision,
            }
        )

    add(
        "Web strength (MPa)",
        "W024, W127, W233–W239",
        f"Threshold {val['W024']:.4f} → {val['W238']:.4f}. Peak {val['W233']:.4f} → {val['W235']:.4f}. Target {abs(val['W127']):g}.",
        "Uniaxial simulation",
        "Vary the complete constitutive law. Check initial slope, tension and unloading independently.",
    )
    add(
        "Distributed steel",
        "W033–W051, W128–W132",
        f"Yield {val['W033']:.2f} → {val['W128']:g} MPa. Ratios X {val['W045']:.4%} → {val['W130']:.4%}, Y {val['W048']:.4%} → {val['W131']:.4%}.",
        "Bundled with web changes",
        "Direct versus Matched changes several inputs together. Confirm bar sizes, directions and spacing.",
    )
    add(
        "Boundary zone",
        "W063–W082, W240–W245",
        f"Two local confined targets {val['W240']:.3f} and {val['W243']:.3f} MPa. FSAM with ConcreteCM versus fitted plane stress.",
        "Connected joint cut",
        "Compare Matched with Fitted at identical time steps. Cage variation describes locations. Ultimate strain is unresolved.",
    )
    add(
        "Openings",
        "W165–W183",
        "One hinge assignment per opening. 100 individual backbones.",
        "Assignment spread only",
        "Check actual reinforcement and axial restraint before testing cyclic pinching, unloading and chord rotation.",
    )
    add(
        "Frame and slab",
        "F001–F005, W133–W149",
        "No verified bounds on cracked torsion, slab participation or joint flexibility.",
        "Further study",
        "Define bounds from drawings and matched tests before a stiffness sweep. Verify anchorage, joint shear and P–Δ effects.",
    )
    add(
        "Steel diagonals",
        "F077",
        "Single idealization. No calibrated buckling, gusset or fracture range.",
        "Further study",
        "Compare measured imperfection and connection flexibility against the axial model before reporting brace damage.",
    )
    add(
        "FVD coefficient",
        "F207, F247–F248",
        f"{val['F207'] * val['F248']:g}, {val['F207']:g}, {val['F207'] * val['F247']:g} kN (s/m)^α at α = {val['F208']:g}.",
        "Reduced Kobe screen",
        "Test force, stroke, work and sensitivity to the series elastic stiffness with actual vendor bounds.",
    )
    add(
        "Series stiffness",
        "F209, F252–F255",
        levels("K factor") + " times nominal K in local tests.",
        "Connected joint cut",
        "Additional series flexibility changed completion. Confirm actual pins and extenders. See Joint tests for the smaller-step failures.",
    )
    add(
        "Local reversal",
        "A010–A014",
        levels("Drift %")
        + "% peak drift. "
        + levels("Step ms")
        + " ms. Newton and Krylov–Newton.",
        "Selected combinations",
        "Check duration before comparing peaks. The matrix is incomplete. The higher target failed refinement.",
    )
    add(
        "Structural damping",
        "A001–A007",
        f"{val['A002']:.2%} at {val['A003']:.6g} and {val['A004']:.6g} s.",
        "One tower setting",
        "Document the basis for damping and test other supported levels separately from device dissipation.",
    )
    return result


def check_openings(rows, openings):
    """Recalculate NBC 105:2025 Annex A 5.5.2 at the archived proxy demands."""
    fields = {row["id"]: row for row in rows}

    def number(code, key):
        require(fields[code]["parameter"] == key, f"Opening parameter changed {code}")
        return fields[code]["value"]

    strength = number("W156", "fck_mpa")
    fy = number("W179", "Diagonal fy")
    angle = number("W180", "Diagonal angle")
    require(
        number("W181", "Area coefficient") == 1.74
        and number("W184", "Trigger coefficient") == 0.1,
        "Wrong NBC equation coefficient",
    )
    require(strength > 0 and fy > 0 and 0 < angle < 90, "Opening material or angle")
    require(
        len(openings) == 100 and len({o["object"] for o in openings}) == 100,
        "Missing or repeated opening",
    )
    above = 0
    for o in openings:
        span, depth, width = (o[k] for k in ("span_m", "depth_m", "width_m"))
        require(min(span, depth, width) > 0, "Opening geometry")
        demand = max(abs(o["v_X_kN"]), abs(o["v_Y_kN"]))
        stress = demand / (1000 * width * depth)
        limit = 0.1 * math.sqrt(strength) * span / depth
        area = 1000 * demand / (1.74 * fy * math.sin(math.radians(angle)))
        for key, target in (
            ("vu_kN", demand),
            ("tau_ve_mpa", stress),
            ("trigger_tau_mpa", limit),
            ("trigger_shear_kN", limit * 1000 * width * depth),
            ("asd_mm2", area),
        ):
            require(
                math.isclose(o[key], target, rel_tol=1e-10, abs_tol=1e-10),
                f"Opening {o['object']} inconsistent {key}",
            )
        require(
            o["above_proxy_threshold"] == ("Yes" if stress > limit else "No"),
            "Opening trigger flag",
        )
        above += int(stress > limit)
    require(
        above == number("W182", "Hinges above modal stress trigger"),
        "Opening trigger count",
    )
    fields["W182"]["basis"] = (
        "NBC Annex A Eq. 5.5.2(a). Rechecked 100 modal proxies using 0.1 √fck × clear span / depth in MPa. Factored earthquake demands remain unverified."
    )
    fields["W181"]["basis"] = (
        "NBC Annex A Eq. 5.5.2(b). Recomputed each diagonal area as 1,000 × shear (kN) / (1.74 fy sin α) in mm² using the stated assumptions."
    )
    fields["W181"]["impact"] = (
        "Changing fy or α changes required steel area. The modeled backbone is sized from the same demand, so strength is not independently verified."
    )


def build(direct):
    from . import m6_register_frame, m6_register_walls

    direct = direct.resolve()
    analysis = controls(direct)
    wall_rows, wall_refs = m6_register_walls.catalog(direct)
    wall_refs.append(
        dict(
            zip(
                CITE,
                (
                    "W18",
                    "R.-J. Tsai, R. S. Henry, K. J. Elwood, S.-J. Hwang and M.-Y. Cheng",
                    "2026",
                    "Dataset of diagonally reinforced coupling beams: Axial restraint and strength design",
                    "Engineering Structures, article 121759",
                    "10.1016/j.engstruct.2025.121759",
                    "https://doi.org/10.1016/j.engstruct.2025.121759",
                    "Publisher abstract, dataset of 45 beams including 21 with axial restraint",
                    "Motivates a restraint check. No multiplier or specimen input transferred to M6.",
                ),
                strict=True,
            )
        )
    )
    next(row for row in wall_rows if row["id"] == "W183")["refs"].append("W18")
    rows, refs = normalize(
        [(wall_rows, wall_refs), m6_register_frame.catalog(direct), analysis]
    )
    for row in rows:
        if row["parameter"] == "K" and row["group"].startswith("FVD "):
            row["sensitivity"] = (
                "Extender screen and local joint tests at 0.5 and 1.0 times K"
            )
        if row["id"] == "W024":
            require(
                math.isclose(row["value"], 8.09 * 6.894757293168, rel_tol=1e-7),
                "Specimen unit conversion changed",
            )
            row["basis"] = (
                "PEER Appendix B.3 uses 8.09 ksi with ConcreteCM. The builder transfers it to plane stress as 55.7786 MPa. The simulated peak is W233."
            )
        if row["id"] == "W149":
            row.update(
                model="ShellMITC4",
                parameter="Coupling-beam CQC floor",
                basis="The steel modal reference supplies the coupling-beam demand. Direct uses the thin-floor assembly.",
            )
        if row["id"] == "F262":
            row["parameter"] = "Link and brace Rayleigh exclusion"
    tables, coupons = evidence(direct)
    tables = {
        "Sensitivity": study_matrix(rows, tables),
        **tables,
        **m6_register_walls.assignments(direct),
    }
    check_openings(rows, tables["Openings"])
    lock = read(direct / "XY" / ARCHIVE)["scope"]
    files = [
        a + "/" + n
        for a in ("XY", "YX")
        for n in (
            ARCHIVE,
            "Native_Device_Assignment.json",
            "M6_Coupling_Research_Demand.json",
            "Thin_Floor_Trial.json",
            "Confined_Wall_Panels.json",
        )
    ]
    files += [
        "Window_245_345/Review.json",
        "Window_245_345/WallTrial/Native/Report.json",
    ]
    files.extend(
        "Window_245_345/JointTrial/" + s + "/Report.json"
        for s in ("Native", "Algorithms", "Series", "Fine")
    )
    for axis in ("XY", "YX"):
        files.extend(
            [
                f"Window_245_345/{axis}_Devices.csv",
                f"Response_Checkpoints/M6_Kobe_3p45s_{axis}.csv",
            ]
        )
    files.extend(
        [
            "../../SharedPair/Sizing/" + n
            for n in (
                "Comparison.json",
                "Sensitivity/Extender.json",
                "Selected/Sizing.json",
            )
        ]
    )
    if "Core fits" in tables:
        files.extend(
            "../../Law/" + n
            for n in ("Calibrated.json", "Trial.json", "Calibrated_Curves.csv")
        )
    tables["Files"] = [
        {"File": name, "SHA256": digest(direct / name)} for name in files
    ]
    result = {
        "rows": rows,
        "references": refs,
        "tables": tables,
        "coupons": coupons,
        "scope": {k: v for k, v in lock.items() if k.endswith("_sha256")},
    }
    result["id"] = hashlib.sha256(
        json.dumps(result, sort_keys=True, allow_nan=False, ensure_ascii=False).encode()
    ).hexdigest()
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("direct", type=Path)
    args = ap.parse_args()
    data = build(args.direct)
    tpl = Path(__file__).with_name("m6_materials.html").read_text(encoding="utf-8")
    js = json.dumps(
        data, allow_nan=False, ensure_ascii=False, separators=(",", ":")
    ).replace("<", "\\u003c")
    page = tpl.replace("__M6_DATA__", js)
    for name, content in (("Materials.json", js), ("Materials.html", page)):
        path = args.direct / name
        temp = path.with_suffix(path.suffix + ".temp")
        temp.write_text(content, encoding="utf-8")
        temp.replace(path)
    print(data["id"], len(data["rows"]), len(data["references"]))


if __name__ == "__main__":
    main()
