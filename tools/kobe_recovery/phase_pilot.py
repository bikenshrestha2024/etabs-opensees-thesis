"""Read the common inverted V verification pair through committed times. [REF phase_pilot.py.md]"""

import csv
import math

from . import m6_gauge_records as gauges
from . import phase_incidence
from .inverted_design import COMMON, check, read, sha
from .m6_building_records import read_building
from .m6_fitted_kobe import DISP, DUAL, RHS, check_equilibrium
from .m6_header_records import read_headers
from .nodal_review import table
from .stress_review import checked_scans, prefix


def openings(times, channels):
    """Keep signed peaks, native shear tangent extrema and concurrent zero counts."""
    springs = {}
    simultaneous = [0] * len(times)
    for h in channels:
        k = h["tangent_kN_per_m"]
        force = h["shear_kN"]
        obj = h["object"]
        check(
            obj.isdecimal()
            and obj not in springs
            and len(times) == len(force) == len(k),
            "Opening inventory",
        )
        for j, value in enumerate(k):
            simultaneous[j] += value == 0
        peak = max(range(len(force)), key=lambda j: abs(force[j]))
        springs[obj] = {
            "signed_peak_kN": force[peak],
            "peak_s": times[peak],
            "min_kN_m": min(k),
            "max_kN_m": max(k),
            "first_zero_s": times[k.index(0)] if 0 in k else None,
        }
    return {
        "springs": springs,
        "ever_zero": sum(r["first_zero_s"] is not None for r in springs.values()),
        "ever_negative": sum(r["min_kN_m"] < 0 for r in springs.values()),
        "max_simultaneous_zero": max(simultaneous),
        "simultaneous_at_s": times[simultaneous.index(max(simultaneous))],
    }


def balance(series, limit):
    """Classify every recorded mixed RHS. Gravity has no dynamic RHS entry."""
    norm = 0.0
    for values in zip(*(series[k][1:] for k in gauges.RESIDUALS), strict=True):
        row = dict(zip(gauges.RESIDUALS, values, strict=True))
        check_equilibrium(
            {f"{gauges.EQUILIBRIUM}/0/{k}": v for k, v in row.items()}, limit
        )
        norm = max(norm, math.hypot(row["l2_force_kN"], row["l2_moment_kNm"]))
    return norm


def reactions(folder, times):
    """Check same-clock post-reaction peaks and the two simultaneous leg actions."""
    wall, moment, residual, peak = 0.0, 0.0, 0.0, 0.0
    with (
        (folder / "Wall_Balance.csv").open(newline="") as w,
        (folder / "Apex4860.csv").open(newline="") as a,
    ):
        walls = prefix(csv.DictReader(w), times[-1])
        legs = prefix(csv.DictReader(a), times[-1])
        for t, r in zip(times, legs, strict=True):
            fz = float(r["apex_Fz_kN"])
            signed = sum(float(r[f"{i}_F_kN"]) for i in (105009, 105010))
            err = abs(float(r["4860_RZ_kN"]))
            check(
                float(r["time_s"]) == t
                and abs(fz + signed * 3.8 / math.hypot(3, 3.8)) < 1e-7
                and err <= RHS,
                "4860 clock, vertical action or residual",
            )
            residual, peak = max(residual, err), max(peak, abs(fz))
        for t, r in zip(times[1:], walls, strict=True):
            f, m = abs(float(r["signed_force_kN"])), abs(float(r["signed_moment_kNm"]))
            check(
                float(r["time_s"]) == t
                and int(r["free_nodes"]) == 3900
                and f <= RHS
                and m <= RHS
                and int(r["changed_vectors"]) == 0
                and float(r["max_stress_change_kPa"])
                == float(r["max_strain_change"])
                == 0,
                "Wall reaction coverage or re-evaluation",
            )
            wall, moment = max(wall, f), max(moment, m)
    return {
        "peak_wall_kN": wall,
        "peak_wall_kNm": moment,
        "peak_residual_kN": residual,
        "peak_action_kN": peak,
    }


def arm_peaks(folder, times, ties, *, released=False):
    """Retain concurrent upper arm actions at the two instrumented midpoints."""
    series = {"463": [], "474": []}
    tags = {ties[obj]["tag"]: obj for obj in series}
    with (folder / "Joint_Actions.csv").open(newline="") as stream:
        for r in prefix(csv.DictReader(stream), times[-1]):
            obj = tags.get(int(r["element"]))
            if obj is None:
                continue
            t, fx, my = (float(r[k]) for k in ("time_s", "Fx_kN", "My_kNm"))
            step = len(series[obj]) + 1
            check(
                r["source"] == "AREA:" + obj
                and int(r["node"]) == ties[obj]["node_i"]
                and step < len(times)
                and times[step] == t
                and math.isfinite(fx)
                and math.isfinite(my),
                "Incorrect tie, end, action or clock",
            )
            sample = {"time_s": t, "Fx_kN": fx, "My_kNm": my}
            if released:
                fz = float(r["Fz_kN"])
                check(
                    math.isfinite(fz) and max(abs(fx), abs(my)) <= 1e-7,
                    "Unexpected released arm action",
                )
                sample["Fz_kN"] = fz
            series[obj].append(sample)
    check(all(len(s) == len(times) - 1 for s in series.values()), "Missing arm samples")
    key = "Fz_kN" if released else "My_kNm"
    return {obj: max(s, key=lambda r: abs(r[key])) for obj, s in series.items()}


def check_preload(channels, ties):
    """Identical tags can cover different releases. Reconcile all initial spring states."""
    check(set(ties) == {r["object"] for r in channels}, "Unmatched openings")
    for h in channels:
        tie = ties[h["object"]]
        shear, slip, tangent = tie["spring_gravity"]
        check(
            h["node_i"] == tie["node_i"]
            and h["tag"] == tie["spring_tag"]
            and math.isclose(h["shear_kN"][0], shear, rel_tol=1e-9, abs_tol=1e-8)
            and math.isclose(h["slip_mm"][0], 1000 * slip, rel_tol=1e-9, abs_tol=1e-10)
            and math.isclose(
                h["tangent_kN_per_m"][0], tangent, rel_tol=1e-9, abs_tol=1e-8
            ),
            f"Unmatched preload at opening {h['object']}",
        )


def responses(folder, progress, nodes, ties, *, released=False):
    """Audit only the clock committed in the progress receipt."""
    end = progress["accepted_s"]
    state = read_building(folder, end)
    times = state["time_s"]
    check(len(times) == progress["accepted_states"], "Incomplete state count")
    channels = read_headers(folder, times)
    check(
        {r["object"]: (r["node_i"], r["tag"]) for r in channels}
        == {obj: (r["node_i"], r["spring_tag"]) for obj, r in ties.items()}
        and len(channels) == nodes["openings"],
        "Unmatched opening histories",
    )
    if not released:
        check_preload(channels, ties)
    stress, _, _ = checked_scans(folder, times, through=end, use_wall_limit=True)
    iterations = gauges.read_iterations(folder, times)
    data = gauges.read_gauges(folder, times)
    check(
        all(x == DISP for x in iterations["tolerance"][1:])
        and max(data["SOLVER_TEST"]["0"]["displacement_increment_norm"][1:]) <= DISP,
        "Displacement convergence",
    )
    return dict(
        through_s=end,
        states=len(times),
        nodes=nodes,
        max_mixed=balance(data[gauges.EQUILIBRIUM]["0"], RHS),
        stress_change_kPa=stress,
        max_drift_pct=100
        * max(abs(d) for a in "XY" for d in state["building"]["max_drift_" + a]),
        arm_peaks=arm_peaks(folder, times, ties, released=released),
        trial_sha256=sha(folder / "Trial.json"),
        **openings(times, channels),
        **reactions(folder, times),
    )


def snapshot(root, cube, inputs, ties):
    """Use only the explicit paired trial. Never splice two revisions or issue a release."""
    result = {}
    identity = None
    capture = read(root / "InvertedCommon/Capture.json")["scope"]
    for axis in ("XY", "YX"):
        folder = cube / axis
        nodes = phase_incidence.audit(root, folder)
        p = read(folder / "Progress.json")
        trial = read(folder / "Trial.json")
        stop = folder / "Runtime_Stop.json"
        if stop.is_file():
            check(
                read(stop)["progress_sha256"] == sha(folder / "Progress.json"),
                "Stopped comparison receipt does not match its accepted prefix",
            )
        motion = p["scope"]["motion"]
        end = p["accepted_s"]
        check(
            p["status"] in ("DYNAMIC", "BOUNDED SOLVER COMPLETE")
            and trial["nominal"] == COMMON
            and trial["test"] == DUAL
            and trial["mixed_rhs_limit"]
            == trial["free_wall_reaction_component_limit"]
            == RHS
            and trial["tolerance"] == DISP
            and trial["bounded_intervals"] == 700
            and 0 < end <= p["target_s"] + 1e-8
            and p["target_s"] == 7
            and all(
                capture[k] == p["scope"][k]
                for k in (
                    "model_sha256",
                    "input_sha256",
                    "builder_sha256",
                    "driver_sha256",
                    "recovery_sha256",
                )
            )
            and [motion["source_sha256_" + s] for s in ("AB" if axis == "XY" else "BA")]
            == inputs[axis],
            "Unexpected M6 trial, orientation or terminal state",
        )
        current = (
            p["runtime_sha256"],
            trial["source"],
            trial["policy"],
            trial["research_runtime"],
            nodes["scan_sha256"],
        )
        check(
            identity is None or current == identity,
            "Different XY/YX workers or inventories",
        )
        identity = current
        result[axis] = responses(folder, p, nodes, ties)
        result[axis]["status"] = "Stopped · partial" if stop.is_file() else p["status"]
    return result


def released_snapshot(root, cube, inputs, ties):
    """Audit the independently rebuilt release pilots as each orientation starts."""
    capture_path = root / "InvertedCommon/Capture.json"
    capture_hash = sha(capture_path)
    capture = read(capture_path)["scope"]
    check(
        cube.name == "Cube" and cube.parent.name == "Adaptive_350_ReleasedUpperArm",
        "Unexpected release comparison directory",
    )
    result = {}
    source = None
    for axis in ("XY", "YX"):
        folder = cube / axis
        if not (folder / "Progress.json").is_file():
            result[axis] = {"status": "Awaiting first progress receipt"}
            continue
        p = read(folder / "Progress.json")
        trial = read(folder / "Trial.json")
        # Launcher 38's matrix utility participates only in the terminal
        # export. Retain its individual identity without equating it to the
        # source modules that produce the accepted dynamic history.
        dynamic_source = {
            key: value
            for key, value in trial["source"].items()
            if key != "stiffness_conditioning.py"
        }
        check(
            p["orientation"] == axis
            and trial["midpoint"]
            == {"released": True, "preload_capture_sha256": capture_hash}
            and trial["bounded_intervals"] == 350
            and trial["tolerance"] == DISP
            and trial["test"] == DUAL
            and trial["mixed_rhs_limit"]
            == trial["free_wall_reaction_component_limit"]
            == RHS
            and trial["nominal"] == COMMON
            and (source is None or source == dynamic_source),
            "Mismatched released-arm trial settings",
        )
        source = dynamic_source
        status = p["status"]
        if (folder / "Runtime_Stop.json").is_file():
            status = "Stopped"
        result[axis] = {
            "status": status,
            "target_s": 3.5,
            "terminal_matrix_source_sha256": trial["source"][
                "stiffness_conditioning.py"
            ],
        }
        if status not in ("DYNAMIC", "BOUNDED SOLVER COMPLETE"):
            continue
        scope = p["scope"]
        check(
            p["target_s"] == 3.5
            and 0 < p["accepted_s"] <= 3.5 + 1e-9
            and all(
                capture[k] == scope[k]
                for k in (
                    "model_sha256",
                    "input_sha256",
                    "builder_sha256",
                    "driver_sha256",
                    "recovery_sha256",
                )
            )
            and [
                scope["motion"]["source_sha256_" + s]
                for s in ("AB" if axis == "XY" else "BA")
            ]
            == inputs[axis],
            "Mismatched released-arm motion or assembly",
        )
        nodes = phase_incidence.audit(root, folder)
        result[axis].update(responses(folder, p, nodes, ties, released=True))
    return result


def render(data, ties):
    if not data:
        return ""
    cases, detail, measured = [], [], []
    for axis in ("XY", "YX"):
        row = data[axis]
        for obj, r in row["arm_peaks"].items():
            measured.append(
                [
                    axis,
                    obj,
                    ties[obj]["tag"],
                    f"{r['time_s']:.6f}",
                    f"{r['Fx_kN']:+.2f}",
                    f"{r['My_kNm']:+.2f}",
                ]
            )
        cases.append(
            [
                axis,
                row.get("status", "Audited prefix"),
                f"{row['through_s']:.6f}",
                f"{row['states']:,}",
                f"{row['max_drift_pct']:.4f}",
                row["ever_zero"],
                row["max_simultaneous_zero"],
                f"{row['simultaneous_at_s']:.6f}",
                row["ever_negative"],
                f"{row['stress_change_kPa']:.3g}",
                f"{row['peak_wall_kN']:.6f}",
                f"{row['peak_wall_kNm']:.6f}",
                f"{row['max_mixed']:.6f}",
                f"{row['peak_action_kN']:.3f}",
                f"{row['peak_residual_kN']:.6f}",
            ]
        )
        for tag, r in row["springs"].items():
            detail.append(
                [
                    axis,
                    tag,
                    f"{r['signed_peak_kN']:+.2f}",
                    f"{r['peak_s']:.6f}",
                    f"{r['min_kN_m']:,.3f}",
                    f"{r['max_kN_m']:,.3f}",
                    "—" if r["first_zero_s"] is None else f"{r['first_zero_s']:.6f}",
                ]
            )
    n = data["XY"]["nodes"]
    static = [
        [
            obj,
            r["tag"],
            r["node_i"],
            r["node_j"],
            r["master"],
            f"{r['Fx_kN']:+.2f}",
            f"{r['My_kNm']:+.2f}",
        ]
        for obj, r in ties.items()
    ]
    force = max(r["force_error_kN"] for r in ties.values())
    moment = max(r["moment_error_kNm"] for r in ties.values())
    return f"""<h2>Direct M6 pilot snapshot</h2>
    <p>1. The {n["opening_nodes"]:,} opening nodes include {n["header_nodes"]:,} coupling nodes and {n["perimeter_only_nodes"]} other perimeter nodes. Counts below track springs reaching zero tangent at any time and at the same instant. A local plateau alone cannot diagnose a tower mechanism.</p>
    {table("Kobe|Status|Through s|States|Peak drift %|Ever zero|Most at once|At s|Ever negative|Wall Δ kPa|Wall kN|Wall kN·m|Mixed norm|4860 kN|4860 residual kN", cases)}
    <details><summary>Shear and tangent stiffness for all 100 openings in both orientations</summary>
    {table("Kobe|Opening|Peak shear kN|At s|Min kN/m|Max kN/m|First zero s", detail)}</details>
    <h3>Floor restraint at coupling beam midpoints</h3>
    <p>At gravity, the largest end equilibrium errors including the moment arm were {force:.3g} kN and {moment:.3g} kN·m. A balanced connection can still impose excessive restraint. Check whether the slab should transmit this moment.</p>
    <details><summary>All 100 upper arms at gravity, including 462 and 710</summary>{table("Opening|Arm|Spring node|Floor node|Master|Fx kN|My kN·m", static)}</details>
    <p>Only two upper arms have direct histories of their spring-end forces. Each row pairs the largest absolute My with the signed horizontal force at that instant. These local actions require a separate check against the intended beam and slab connection.</p>
    {table("Kobe|Opening|Arm|At s|Fx kN|My kN·m", measured)}
    <p>2. Both node maps match all {n["wall_nodes"]:,} wall nodes. The combined scan covers {n["scan_nodes"]:,} unique nodes. Wall Δ measures the largest stress change on re-evaluation at unchanged strain over 119,000 vectors per sample. The 100 coupling assemblies showed no measured change. Wall reaction peaks cover 3,900 free nodes.</p>
    <p>3. The building check reconstructs 25 floor histories and 32 support resultants and checks free-equation classification and the mixed residual norm at each positive step. No single force unit applies to that norm. The 4860 columns show absolute applied and residual peaks. Full-building material repeatability is limited to the earlier snapshots. No high-drift global tangent was recorded. This table stops at the times shown. See the live monitor for later states.</p>"""
