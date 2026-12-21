"""Audit the two local M6 openings and inverted V legs. [REF refined_inverted.py.md]"""

import argparse
import csv
import json
import math
from itertools import pairwise
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import force_replay as fr
from . import kobe_joint_motion as motion
from .damped_cut import inverted_selection
from .m6_wall_audit import digest, read, require
from .nodal_review import STYLE, link, table
from .reversal_review import nanoseconds
from .stress_review import checked_scans

CENTRES = {462: 16822, 710: 17029}
LEGS = (105009, 105010)
FILES = (
    "Report.json",
    "History.csv",
    "Experiment.json",
    "Damping.json",
    "Wall_Scan.csv",
    "Coupling_Scan.csv",
)
EVENTS = "Wall_Scan_Nodes.csv"


def events(folder):
    """Ensure sparse peak records agree with the summaries at each affected instant."""
    by_time = {}
    if (folder / EVENTS).is_file():
        with (folder / EVENTS).open(newline="") as rows:
            for r in csv.DictReader(rows):
                nodes = by_time.setdefault(float(r["time_s"]), {})
                node = int(r["node"])
                change = float(r["max_stress_change_kPa"])
                require(
                    node not in nodes
                    and float(r["max_strain_change"]) == 0
                    and 0
                    < change
                    == abs(
                        float(r["stress_kPa_after"]) - float(r["stress_kPa_before"])
                    ),
                    "Duplicate or inconsistent wall incidence",
                )
                nodes[node] = change
    unique = set()
    with (folder / "Wall_Scan.csv").open(newline="") as rows:
        for r in csv.DictReader(rows):
            nodes = by_time.pop(float(r["time_s"]), {})
            require(
                len(nodes) == int(r["affected_nodes"])
                and max(nodes.values(), default=0) == float(r["max_stress_change_kPa"]),
                "Missing wall incidences",
            )
            unique.update(nodes)
    require(not by_time, "Extra wall incidences")
    return sorted(unique)


def clocks(a, b, expected):
    common = sorted(a.keys() & b.keys())
    require(
        len(common) >= expected
        and all(
            abs(a[t][key] - b[t][key]) < 1e-8
            for key in ("dx_mm", "dy_mm", "drift_pct")
            for t in common
        ),
        "Missing stations or changed motion",
    )
    high = [t for t in common if min(a[t]["drift_pct"], b[t]["drift_pct"]) >= 0.30]
    require(high, "No common higher-drift observations")
    return common, high


def difference(a, b, times, channel):
    """Keep force signs, relative slip and clock together, even across reversals."""
    force, displacement = channel + "_kN", channel + "_mm"
    delta, t = max((abs(b[t][force] - a[t][force]), t) for t in times)
    return {
        "time_s": t / 1e9,
        "absolute_kN": delta,
        "coarse_kN": a[t][force],
        "fine_kN": b[t][force],
        "delta_mm": b[t][displacement] - a[t][displacement],
    }


def compare(a, b, n, masses, device, through=3.6):
    common, high = clocks(a, b, round(through / motion.DT) * n + 1)
    out = {"common": len(common), "high": len(high), "legs": {}}
    for tag in LEGS:
        span = fr.rate_range(a, b, f"link{tag}_mps")
        out["legs"][tag] = {
            "continuous_bound_kN": device["K"] * span,
            "velocity_integral_range_mm": 1000 * span,
        }
    for label, times in (("all", common), ("higher", high)):
        out[label] = {}
        for oid, centre in CENTRES.items():
            value = difference(a, b, times, f"h{oid}")
            t = nanoseconds(value["time_s"])

            def diff(key, k=t):
                return b[k][key] - a[k][key]

            right = diff(f"opening{oid}_right_Fz_kN")
            inertia = masses[str(centre)] * diff(f"n{centre}_az")
            damping = diff(f"n{centre}_damping_kN")
            error = diff(f"h{oid}_error")
            require(
                abs(diff(f"h{oid}_kN") - right + inertia + damping - error) < 1e-8,
                "Opening force decomposition inconsistent",
            )
            value.update(
                right_kN=right, inertia_kN=inertia, damping_kN=damping, error_kN=error
            )
            out[label][oid] = value
        for tag in LEGS:
            out[label][tag] = difference(a, b, times, f"link{tag}")
    return out


def opening_work(rows, oid):
    """Signed work over the actual path, including any open cycle, kN mm to kJ."""
    key = f"h{oid}_"
    return math.fsum(
        (a[key + "kN"] + b[key + "kN"]) * (b[key + "mm"] - a[key + "mm"]) / 2000
        for a, b in pairwise(rows)
    )


def preload(d, rows, model, apex_load):
    """Reconcile the applied load via all signed terms, independent of the receipt."""
    from .m6_joint_trial import GRAVITY_BASIS

    require(
        d.get("preload_basis") == GRAVITY_BASIS
        and d["preload_model"] == model
        and d["preload_module"] == d["joint_module"]
        and d["preload_total_kN"] < 0
        and abs(d["preload_apex_kN"] - apex_load) < 1e-9,
        "Unverified local preload",
    )
    for row in rows:
        action = math.fsum(
            row["n4860_" + k + "_kN"]
            for k in ("beam", "slab", "link", "inertia", "damping")
        )
        require(
            abs(action - row["n4860_error_kN"] - apex_load) < 1e-8, "Wrong apex preload"
        )


def case(folder, axis, n, identity, selection, device, through, corrected):
    r, d, links, rows = fr._load(folder)
    if corrected is not None:
        preload(d, rows, *corrected)
    else:
        require("preload_basis" not in d, "Mixed archived and corrected preloads")
    ex = read(folder / "Experiment.json")
    require(
        r["axis"] == axis
        and r["input"] == identity
        and r["through_s"] == through
        and r["smooth"] is True
        and r["divisions"] == n
        and r["test"] == "NormDispAndUnbalance"
        and r["tol"] == 1e-8
        and r["mixed_rhs"] == 1e-5
        and ex["solver"] == r["research_runtime"]
        and ex["fraction"] == 0
        and ex["method"] == ["Newmark", 0.5, 0.25]
        and d["selection"] == selection
        and d["device"] == device
        and tuple(links) == LEGS
        and d["apex"] == 4860
        and d["endpoints"] == {"105009": [1204, 4860], "105010": [1208, 4860]},
        "Incorrect inverted V history or test controls",
    )
    stress, force, moment = checked_scans(
        folder, (row["t"] for row in rows), core=False, use_wall_limit=True
    )
    touched = events(folder)
    peak = {
        key: max(abs(row[key]) for row in rows)
        for key in (
            "h462_error",
            "h710_error",
            "n4860_error_kN",
            "n1204_error_kN",
            "n1208_error_kN",
            "node_force_kN",
            "node_moment_kNm",
            "apex_Fz_kN",
            "apex_H_kN",
            "h462_kN",
            "h710_kN",
            "drift_pct",
        )
    }
    require(
        all(peak[key] < 1e-4 for key in peak if "error" in key)
        and peak["drift_pct"] == r["peak_drift_pct"],
        "Unbalanced local joint",
    )
    data = {nanoseconds(row["t"]): row for row in rows}
    require(
        len(data) == len(rows) and max(data) == nanoseconds(through),
        "Invalid accepted clock",
    )
    result = {
        k: r[k]
        for k in (
            "states",
            "retries",
            "iterations",
            "solve_s",
            "elapsed_s",
            "peak_drift_pct",
            "dt_s",
        )
    }
    result.update(
        peak=peak,
        peak_s={
            key: max(rows, key=lambda r, k=key: abs(r[k]))["t"]
            for key in ("h462_kN", "h710_kN", "drift_pct")
        },
        opening_work_kJ={oid: opening_work(rows, oid) for oid in CENTRES},
        stress_kPa=stress,
        affected_wall_nodes=touched,
        coupling_force_kN=force,
        coupling_moment_kNm=moment,
        legs={tag: fr.summary(rows, tag, d["device"]) for tag in links},
        hashes={
            file: digest(folder / file)
            for file in (*FILES, EVENTS)
            if (folder / file).is_file()
        },
    )
    return result, data, (d, ex, r["driver_sha256"])


def audit(home, *, beyond=False, common=False):
    require(not (common and beyond), "Cannot mix common and archived coefficients")
    group = "Corrected" if common else "Beyond" if beyond else "Inverted"
    root = home / "Joint_Review/Consistency/KobeReversal" / group
    extended = common or beyond
    grids = (2, 4, 8, 16, 32) if extended else (8, 16, 32)
    through = 7.0 if extended else 3.6
    model = (
        home
        / "M6_Edge_Kobe/Load_Path/Step_Trials/Direct/XY/model/OpenSees_Complete_Model_Data_V118.json"
    )
    schedule, doc, folder = inverted_selection(home, digest(model), common=common)
    source = read(model)
    masses = source["nodal_mass"]
    corrected = None
    if common:
        from .m6_joint_trial import gravity

        corrected = (doc["model_sha256"], gravity({"m": source}, 4860)[2])
    selection = digest(schedule)
    params = {
        leg["tag"]: leg["parameters"] for leg in doc["links"] if leg["tag"] in LEGS
    }
    device = params[LEGS[0]]
    require(
        device == params[LEGS[1]]
        and device["alpha"] == 0.4
        and device["Cd"] == doc["nominal"]
        and device["K"] > 0,
        "Changed M6 leg parameters",
    )
    report = {
        "module": digest(Path(__file__)),
        "group": group,
        "stem": "Common_cut" if common else "Beyond" if beyond else "Refined_Inverted",
        "through_s": through,
        "live_factor": 0.30 if common else 0.09,
        "excluded": [],
        "schedule": selection,
        "model": doc["model_sha256"],
        "device": device,
        "cases": {},
        "comparisons": {},
        "scope": "M6 storey 13 local prescribed cut only",
    }
    for axis in ("XY", "YX"):
        _, _, identity = motion.source(home, axis, selected=folder)
        receipt = read(folder / ("M6_Kobe_" + axis) / "Complete.json")
        original = (
            home / "Layouts_Study/Diagonal" / doc["folder"] / axis / "Response.csv"
        )
        require(
            identity["identity"]["basis"] == doc["basis"]
            and receipt["candidate"] == doc["selected"]
            and receipt["cd"] == doc["nominal"]
            and identity["response_sha256"] == digest(original),
            "M6 motion basis mismatch",
        )
        prev = None
        for n in grids:
            key = f"{axis}_{n}"
            path = root / key / "Report.json"
            if extended and (
                not path.is_file()
                or not read(path).get("complete")
                or not (path.parent / "Damping.json").is_file()
            ):
                report["excluded"].append(key)
                prev = None
                continue
            result, data, basis = case(
                root / key, axis, n, identity, selection, device, through, corrected
            )
            report["cases"][key] = result
            if prev is not None:
                require(prev[2] == basis and n == 2 * prev[0], "Changed analysis basis")
                report["comparisons"][f"{axis} {prev[0]}→{n}"] = compare(
                    prev[1], data, prev[0], masses, basis[0]["device"], through
                )
            prev = (n, data, basis)
    return report


def render(report):
    c = f"{report['device']['Cd']:,}"
    selection = (
        "Shared M2, M4 and M6 coefficient · D + 0.30L"
        if report["group"] == "Corrected"
        else "Excluded · archived trial with duplicate live factor (D + 0.09L)"
    )
    drift = []
    details = []
    legs = []
    scans = []
    balance = []
    work = []
    for name, v in report["comparisons"].items():
        for key, row in (("higher", "≥ 0.30%"), ("all", "All")):
            group = v[key]
            drift.append(
                (
                    name,
                    row,
                    v["high" if key == "higher" else "common"],
                    *(
                        f"{group[j]['absolute_kN']:.5g} @ {group[j]['time_s']:.7g}"
                        for j in (*CENTRES, *LEGS)
                    ),
                )
            )
        for oid in CENTRES:
            d = v["higher"][oid]
            details.append(
                (
                    name,
                    oid,
                    f"{d['time_s']:.7g}",
                    *(
                        f"{d[k]:+.6g}"
                        for k in (
                            "coarse_kN",
                            "fine_kN",
                            "right_kN",
                            "inertia_kN",
                            "damping_kN",
                            "error_kN",
                            "delta_mm",
                        )
                    ),
                )
            )
    for key, r in report["cases"].items():
        url = f"../KobeReversal/{report['group']}/{key}/"
        scans.append(
            (
                link(url + "Report.json", key),
                f"{1000 * r['dt_s']:g}",
                r["states"],
                r["retries"],
                f"{r['elapsed_s']:.1f}",
                f"{r['peak_drift_pct']:.5f}",
                link(url + "Wall_Scan.csv", f"{r['stress_kPa']:.4g}"),
                link(url + EVENTS, str(len(r["affected_wall_nodes"])))
                if EVENTS in r["hashes"]
                else 0,
                link(url + "Coupling_Scan.csv", f"{r['coupling_force_kN']:g}"),
            )
        )
        p = r["peak"]
        work.append(
            (
                key,
                *(
                    f"{p[f'h{oid}_kN']:.5f} @ {r['peak_s'][f'h{oid}_kN']:.7g}"
                    for oid in CENTRES
                ),
                *(f"{r['opening_work_kJ'][oid]:.7f}" for oid in CENTRES),
            )
        )
        balance.append(
            (
                link(url + "History.csv", key),
                *(
                    f"{p[k]:.4g}"
                    for k in (
                        "h462_error",
                        "h710_error",
                        "n1204_error_kN",
                        "n1208_error_kN",
                        "n4860_error_kN",
                        "node_force_kN",
                        "node_moment_kNm",
                        "apex_Fz_kN",
                        "apex_H_kN",
                    )
                ),
            )
        )
        for tag, leg in r["legs"].items():
            legs.append(
                (
                    key,
                    tag,
                    *(
                        f"{leg[k]:.5g}"
                        for k in (
                            "peak_kN",
                            "peak_mps",
                            "error_kN",
                            "refinement_kN",
                            "gap_mm",
                            "work_kJ",
                            "piston_kJ",
                            "spring_kJ",
                            "energy_residual_kJ",
                        )
                    ),
                )
            )
    note = (
        (
            "<aside>Missing or incomplete cases excluded · "
            + ", ".join(report["excluded"])
            + "</aside>"
        )
        if report["excluded"]
        else ""
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kobe M6 · openings 462 and 710</title><style>{STYLE}</style><header>
<small>M6 · INVERTED V · STOREY 13</small><h1>Kobe time-step sensitivity</h1>
<p>{selection} · C = {c} kN/(m/s)⁰·⁴ per leg</p>
<nav>{link("Inverted.html", "Inverted V study")} {link(report["stem"] + ".json", "Values and input hashes")} {link("#scans", "Stress scans")} {link("#legs", "Damper forces")}</nav></header>
<main><section><h2>How much does force change when the step halves?</h2>
<aside>Local 3–BC assembly and openings 462 and 710 · prescribed floor motions from rest to {report["through_s"]:.2f} s. Full-tower high-drift response and connection capacity remain unverified.</aside>{note}
<p>Force entries with @ give kN followed by the time in seconds.</p>
<p>Each row compares signed values at the same times. Each column gives the largest absolute difference in kN. The finer grid doubles the number of nominal steps per 10 ms. Both imposed vector drift values must reach 0.30% for inclusion in the higher-drift subset.</p>
{table("Kobe · divisions|Drift|Times|462|710|Leg 105009|Leg 105010", drift)}
</section><section><h2>Where the higher-drift shear difference comes from</h2>
<p>At each opening’s largest difference, fine minus coarse spring shear equals Δ right end − Δ inertia − Δ damping + Δ residual. Forces are in kN. The residual measures local imbalance. Small imbalance alone cannot establish time-step convergence.</p>
{table("Kobe · divisions|Opening|Time (s)|Coarse|Fine|Δ right end|Δ inertia|Δ damping|Δ residual|Δ slip (mm)", details)}</section>
<section><h2>Peak shear and signed spring work</h2>
<p>Each run uses every accepted step, including any subdivisions. Work includes the open part of the final cycle and recoverable energy.</p>
{table("Kobe|462 peak (kN)|710 peak (kN)|462 work (kJ)|710 work (kJ)", work)}</section>
<section id="scans"><h2>Stress at unchanged strain</h2>
<p>Each accepted state includes 2,800 wall integration-point and layer vectors across 100 panels incident on 132 nodes, plus 18 coupling elements at 20 nodes. Incidences count distinct nodes touching a panel with any recorded change. The same-state wall check allows 10⁻⁷ kPa for roundoff. Time includes diagnostic scans.</p>
{table("Report|Step (ms)|States|Retries|Wall time (s)|Drift (%)|Δ stress (kPa)|Incidences|Δ coupling (kN)", scans)}</section>
<section><h2>Joint equilibrium and peak apex actions</h2>
<p>The first seven numeric columns are maximum absolute residuals. The last two give separate peak absolute leg resultants at the beam midpoint. Values are in kN except moment in kN·m. Follow the case link for signed histories.</p>
{table("History|462|710|Foot 1204|Foot 1208|Apex 4860|Node force|Node moment|Apex vertical|Apex horizontal", balance)}</section>
<section id="legs"><h2>Independent Maxwell force replay</h2>
<p>The replay integrates measured axial velocities. Force error compares the native solver with 16 RK4 substeps. Refinement compares 8 and 16 RK4 substeps. Extension gap checks displacement against integrated velocity. Work and energy are in kJ.</p>
{table("Kobe|Leg|Peak (kN)|Speed (m/s)|Error (kN)|Refinement (kN)|Gap (mm)|Link work|Piston|Spring|Energy residual", legs)}
<p>{link("https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v1.pdf#page=88", "NIST time-step guidance")} · {link("https://openseespydoc.readthedocs.io/en/latest/src/ViscousDamper.html", "OpenSeesPy damper model")}</p></section></main></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--common", action="store_true", help="Review shared-coefficient 7 s runs"
    )
    modes.add_argument(
        "--archive", action="store_true", help="Review legacy 3.60 s M6 runs (default)"
    )
    modes.add_argument(
        "--beyond",
        action="store_true",
        help="Review archived 7 s M6 runs at 2, 4, 8, 16, 32 divisions",
    )
    home = Path.cwd()
    flags = parser.parse_args()
    report = audit(home, beyond=flags.beyond, common=flags.common)
    target = home / "Joint_Review/Consistency/NodePhases"
    for suffix, text in (
        ("json", json.dumps(report, indent=2, allow_nan=False)),
        ("html", render(report)),
    ):
        with NamedTemporaryFile("w", encoding="utf-8", dir=target, delete=False) as f:
            f.write(text)
        path = target / (report["stem"] + "." + suffix)
        Path(f.name).replace(path)
        print(path)


if __name__ == "__main__":
    main()
