"""Audit saved modes and compare NBC 105 §7 combinations without rerunning a domain."""

import csv
import hashlib
import json
import math
import sys
from pathlib import Path


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def write(file, rows):
    with file.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def audit(home, repo):
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))
    from components.nbc105.clause_07_modal_response_spectrum import (
        srss_close_mode_groups,
        srss,
        cqc_correlation_matrix,
    )
    from components.nbc105.constants import GRAVITY_M_S2
    from components.response_spectrum.model_analysis import design_cd
    from components.model.lintel_demand_opensees import cqc_combine

    layouts = home / "Layouts"
    basis = layouts / "M0/07_NONLINEAR_TIME_HISTORY/Kobe_1m/Modal_96"
    check(
        read(basis / "Verified.json")
        == dict(layout="M0", demand=digest(basis / "Demand.json")),
        "M0 demand",
    )
    cfg = read(basis / "Demand.json")["spectrum_config"]
    check(cfg["limit_state"] == "ULS" and cfg["damping"] == 0.05, "Spectrum basis")
    output, series = [], []
    for i, count in enumerate([0, 0, 20, 0, 20, 0, 40]):
        k = f"M{i}"
        case = layouts / k
        proof = read(layouts / f"{k}_Direct_Verified.json")
        model = digest(case / "OpenSees_Complete_Model_Data_V118.json")
        config = digest(case / "OpenSees_Complete_Model_Config_V118.json")
        check(proof["model_sha256"] == model and len(set(proof["tags"])) == count, k)
        for n in [0, count] if count else [0]:
            where = (
                case
                / "07_NONLINEAR_TIME_HISTORY/Kobe_1m"
                / ("DeviceMass_96" if n else "Mass_96")
            )
            r = read(where / "Participation.json")
            check(
                (
                    r["layout"],
                    r["nmodes"],
                    r.get("device_count", 0),
                    r["model_sha256"],
                    r["config_sha256"],
                )
                == (k, 96, n, model, config),
                f"{k} inventory",
            )
            with (where / "Modes.csv").open(encoding="utf-8-sig") as f:
                rows = list(csv.DictReader(f))
            check(
                len(rows) == 96
                and all(
                    x["layout"] == k and int(x["mode"]) == j
                    for j, x in enumerate(rows, 1)
                ),
                "Incomplete mode register",
            )
            freq = [float(x["frequency_Hz"]) for x in rows]
            periods = [float(x["period_s"]) for x in rows]
            check(
                freq == sorted(freq)
                and 0 < freq[0] <= freq[-1] < 33
                and all(math.isclose(f * t, 1) for f, t in zip(freq, periods)),
                "Frequency mismatch",
            )
            groups = srss_close_mode_groups(freq)
            check(
                sorted(j for group in groups for j in group) == list(range(96)),
                "Overlapping groups",
            )
            rho = cqc_correlation_matrix(
                [2 * math.pi * f for f in freq], cfg["damping"]
            )
            cd = [design_cd(t, cfg) for t in periods]
            for axis in "XY":
                a = r[axis]
                project = a["project_mass_t"]
                free = a["free_mass_t"]
                check(
                    free > 0 and math.isclose(free + a["fixed_edge_mass_t"], project),
                    "Mass ledger",
                )
                m = [float(x[axis + "_modal_t"]) for x in rows]
                check(all(math.isfinite(v) and v >= 0 for v in m), "Bad modal mass")
                pct = [100 * math.fsum(m[:j]) / project for j in range(1, 97)]
                free_pct = [100 * math.fsum(m[:j]) / free for j in range(1, 97)]
                first = next((j for j, v in enumerate(pct, 1) if v >= 90), None)
                check(
                    first == a["first_project_90"]
                    and abs(a["projection_balance_t"]) < 1.0e-6 * free
                    and math.isclose(math.fsum(m), a["captured_t"]),
                    "Projection disagreement",
                )
                for j, x in enumerate(rows):
                    check(
                        abs(pct[j] - float(x[axis + "_project_pct"])) < 1.0e-8
                        and abs(free_pct[j] - float(x[axis + "_free_pct"])) < 1.0e-8,
                        "Cumulative discrepancy",
                    )
                # Modal base shear sensitivity only. No change to coupling design inputs.
                v = [GRAVITY_M_S2 * c * t for c, t in zip(cd, m)]
                cqc = cqc_combine(v, rho)
                grouped = srss(
                    [math.fsum(abs(v[j]) for j in group) for group in groups]
                )
                jmax = max(range(40, 96), key=m.__getitem__)
                row = dict(
                    layout=k,
                    FVDs=n,
                    basis="layout" if n == count else "steel_reference",
                    axis=axis,
                    first_90=first,
                    at_40=pct[39],
                    at_65=pct[64],
                    at_66=pct[65],
                    at_80=pct[79],
                    at_96=pct[-1],
                    free_96=free_pct[-1],
                    max_possible=100 * free / project,
                    largest_mode_after_40=jmax + 1,
                    largest_gain_pp=100 * m[jmax] / project,
                    remaining_free_t=free - math.fsum(m),
                    project_mass_t=project,
                    highest_Hz=freq[-1],
                    groups=len(groups),
                    adjacent_close_pairs=96 - len(groups),
                    CQC_kN=cqc,
                    grouped_SRSS_kN=grouped,
                    change_pct=100 * (grouped / cqc - 1),
                    modes_sha256=digest(where / "Modes.csv"),
                    model_sha256=model,
                )
                output.append(row)
                for g, group in enumerate(groups, 1):
                    for j in group:
                        series.append(
                            dict(
                                layout=k,
                                FVDs=n,
                                basis=row["basis"],
                                axis=axis,
                                mode=j + 1,
                                Hz=freq[j],
                                group=g,
                                modal_t=m[j],
                                gain_pp=100 * m[j] / project,
                                cumulative_pct=pct[j],
                                free_pct=free_pct[j],
                                shear_kN=v[j],
                            )
                        )
    write(home / "Mode_Audit.csv", output)
    write(home / "Mode_Contributions.csv", series)
    (home / "Mode_Audit.html").write_text(
        render_report(output, series), encoding="utf-8"
    )
    return output


def render_report(rows, series):
    """Offline, per-direction modal audit with the project's two mass denominators."""
    cards = []
    for r in rows:
        subset = [
            x
            for x in series
            if (x["layout"], x["FVDs"], x["axis"])
            == (r["layout"], r["FVDs"], r["axis"])
        ]
        p = [(i, x["cumulative_pct"]) for i, x in enumerate(subset, 1)]
        plot = " ".join(f"{i * 8},{195 - 12 * (max(v, 85) - 85):.3f}" for i, v in p)
        details = "".join(
            (
                "<tr><td>{mode}</td><td>{Hz:.5f}</td><td>{group}</td><td>{gain_pp:.7f}</td>"
                "<td>{cumulative_pct:.5f}</td><td>{free_pct:.5f}</td><td>{shear_kN:.3f}</td></tr>"
            ).format(**x)
            for x in subset
        )
        cards.append(
            (
                "<details><summary>{layout} · {FVDs} devices · {axis} direction · first ≥90% at mode {first_90}</summary>"
                "<p>Project mass at 40 modes is {at_40:.4f}% and at 96 modes is {at_96:.4f}%. "
                "The largest contribution beyond 40 is mode {largest_mode_after_40} at {largest_gain_pp:.4f} percentage points.</p>"
                '<svg viewBox="0 0 825 228" role="img" aria-label="Cumulative mass, zoomed to 85–100 percent">'
                '<path d="M8 15H768 M8 195H768 M320 15V195" stroke="#cbd5df"/>'
                '<path d="M8 135H768" stroke="#c75326" stroke-dasharray="5,4"/>'
                '<polyline fill="none" stroke="#08796a" stroke-width="3" points="{plot}"/>'
                '<g font-size="13"><text x="774" y="20">100%</text><text x="774" y="139">90%</text>'
                '<text x="774" y="198">85%</text><text x="8" y="217">1</text><text x="310" y="217">40</text>'
                '<text x="519" y="217">66</text><text x="750" y="217">96</text></g></svg>'
                '<div class="scroll"><table><thead><tr><th>Mode</th><th>Hz</th><th>Group</th><th>Gain (pp)</th>'
                "<th>Project %</th><th>Free %</th><th>Vᵢ kN</th></tr></thead><tbody>{details}</tbody></table></div>"
                "<p>Mode file SHA-256 <code>{modes_sha256}</code></p></details>"
            ).format(**r, plot=plot, details=details)
        )

    def summary(kind):
        return (
            "<div><table><thead><tr><th>Case</th><th>FVD</th><th>First ≥90%</th><th>40 (%)</th><th>96 (%)</th>"
            "<th>CQC (kN)</th><th>Grouped SRSS (kN)</th><th>Change</th></tr></thead><tbody>"
            + "".join(
                (
                    "<tr><td>{layout} {axis}</td><td>{FVDs}</td><td>{first_90}</td><td>{at_40:.4f}</td>"
                    "<td>{at_96:.4f}</td><td>{CQC_kN:,.1f}</td><td>{grouped_SRSS_kN:,.1f}</td>"
                    "<td>{change_pct:+.2f}%</td></tr>"
                ).format(**r)
                for r in rows
                if r["basis"] == kind
            )
            + "</tbody></table></div>"
        )

    return (
        """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kobe study | Modal mass and response combination</title>
<style>body{font:16px/1.5 system-ui;color:#18324a;background:#f3f7fa;max-width:1080px;margin:auto;padding:2vw}
h1{letter-spacing:-.04em}a,summary{color:#036759}summary{cursor:pointer;font-weight:650}details,div{background:white;
border-radius:9px;margin:10px 0;padding:12px;overflow:auto}table{border-collapse:collapse;width:100%;
white-space:nowrap;font-variant-numeric:tabular-nums}th,td{text-align:right;padding:7px 10px;border-bottom:1px solid #dedede}
thead{background:#1e405c;color:white;position:sticky;top:0}th:first-child,td:first-child{text-align:left}
tr:nth-child(even){background:#eff7f6}.scroll{max-height:375px}code{overflow-wrap:anywhere}</style>
<h1>Where each layout reaches 90% mass</h1>
<p>Export 5 · 1 m slab · 32 supports · Elastic reference · 96 modes per basis</p>
<p><a href="Mode_Audit.csv">Summary CSV</a> · <a href="Mode_Contributions.csv">All individual modes</a> ·
<a href="Recovery.html">Live Kobe queue</a></p>
<p>Mass comes from the mode shapes, mass matrix and excitation direction. CQC and SRSS act on the resulting response.
The two methods use identical modal masses. The last column compares unscaled spectral base shear only.</p>"""
        + summary("layout")
        + """
<h2>Steel references before device replacement</h2><p>These separate calculations supply the study's coupling demand basis.</p>"""
        + summary("steel_reference")
        + """
<h2>Interpretation and limits</h2><p>Modal mass is (φᵀMr)²/(φᵀMφ). Percentages use the project total including tied base mass.
The expandable tables also show free mass coverage. The small difference between denominators cannot explain the full gap to 100%.
The truncation residual includes free mass in higher modes. No residual correction is claimed.</p>
<p>NBC 105:2025 §§7.2–7.4. The comparison uses the saved M0 ULS spectrum for all layouts, soil C, 5% equal modal damping,
and no credit for velocity-dependent damping. Maxwell layouts use the real elastic K–M problem.
The grouped SRSS calculation sums magnitudes before SRSS within connected groups of adjacent frequency ratios ≤1.15.
Joining overlaps is a study convention. All 96 supplied frequencies are below 33 Hz. Higher frequencies, horizontal-mode
classification, missing mass, §7.5 scaling and final design adequacy require separate checks. No hinge or NLTHA inputs changed.</p>
<p><a href="https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=63">NBC 105:2025, pp. 40–41</a> ·
<a href="https://openseespydoc.readthedocs.io/en/latest/src/modalProperties.html">OpenSeesPy modal properties</a></p>
<h2>Inspect individual modes</h2><p>Horizontal axis shows mode number. Plots clip values below 85%. The dashed line marks 90%.</p>"""
        + "".join(cards)
    )


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    rows = audit(
        Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else here,
        Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else here.parents[1],
    )
    for r in rows:
        if r["basis"] == "layout":
            print(
                "{layout} {axis} {first_90} {at_40:.4f} {at_96:.4f} {groups} {CQC_kN:.1f} {grouped_SRSS_kN:.1f} {change_pct:.2f}%".format(
                    **r
                )
            )
