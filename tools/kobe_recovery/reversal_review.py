"""Opening 462 observations from checked native histories. [REF reversal_review.py.md]"""

import argparse
import csv
import json
import math
from html import escape
from itertools import pairwise
from pathlib import Path

from .m6_wall_audit import digest, require
from .stress_review import checked_scans

FORCE = "h462_kN"
RIGHT = "opening462_right_Fz_kN"
EVENT = 350781250
WINDOW = 350000000
COLUMNS = (
    FORCE,
    RIGHT,
    "opening462_left_Fz_kN",
    "h710_kN",
    "shear_kN",
    "h462_mm",
    "link105009_kN",
    "step_s",
    "node_force_kN",
    "node_moment_kNm",
)
CONTROLS = {
    "Base": (0, 0.5),
    "Average00": (0, 0.5),
    "Damped00": (0, 0.55),
    "Average90": (0.9, 0.5),
    "Damped90": (0.9, 0.55),
    "Original": (0, 0.5),
    "DampingOnly": (0, 0.55),
    "Series90": (0.9, 0.55),
    "Smooth90": (0.9, 0.55),
}


def read(path):
    return json.loads(path.read_bytes())


def nanoseconds(t):
    """The finest reversal spacing is 19,531.25 ns. Keep its quarter-ticks."""
    return round(t * 4e9) / 4


def history(path, sha, kobe):
    require(digest(path) == sha, "History changed")
    records = {}
    prev = -1
    with path.open(newline="") as stream:
        for row in csv.DictReader(stream):
            time = nanoseconds(float(row["t"]))
            keys = (
                (*COLUMNS, "shear_y_kN", "drift_pct")
                if kobe
                else (*COLUMNS, "n16822_az", "h462_error")
            )
            x = {key: float(row[key]) for key in keys}
            h = x["step_s"]
            require(
                all(map(math.isfinite, x.values()))
                and (
                    (not records and time == h == 0)
                    or (
                        records
                        and h > 0
                        and time > prev
                        and abs(time - prev - h * 1e9) < 0.125
                    )
                ),
                "Clock or channel failure",
            )
            records[time] = x
            prev = time
    require(len(records) > 1, "Empty experiment")
    return records


def check_control(name, method, part):
    fraction, gamma = CONTROLS[name]
    require(
        part == fraction
        and method == ["Newmark", gamma, 0.25 if gamma == 0.5 else 0.275625],
        "Changed integrator or shear fraction",
    )


def select(root, group, case, solver):
    kobe = group in (
        "Original",
        "OriginalReplay",
        "DampingOnly",
        "Series90",
        "Series90Replay",
        "Smooth90",
    )
    if kobe:
        folder = root / "KobeReversal" / group / case
        doc = read(folder / "Report.json")
        name = group.removesuffix("Replay")
        axis, n = case.split("_")
        identity = doc["input"]["identity"]
        require(
            identity["layout"] == "M6"
            and identity["event"] == "Kobe"
            and identity["assignment"] == doc["axis"] == axis
            and doc["divisions"] == int(n)
            and doc["through_s"] == 3.6
            and doc["dt_s"] == 0.01 / int(n)
            and doc.get("smooth", False) == (name == "Smooth90")
            and (doc["test"], doc["tol"], doc["mixed_rhs"])
            == ("NormDispAndUnbalance", 1e-8, 1e-5)
            and doc["retries"] == len(doc["rejected"]),
            "Kobe controls",
        )
        if name != "Original" or (folder / "Experiment.json").exists():
            control = read(folder / "Experiment.json")
            require(control["solver"] == solver, "Inconsistent runtime")
            check_control(name, control["method"], control["fraction"])
        path = folder / "History.csv"
        rows = history(path, doc["sha256"], True)
        require(
            len(rows) == doc["states"]
            and doc["complete"] == (max(rows) == 3600000000)
            and doc["attempts"] == doc["states"] - 1 + doc["retries"]
            and all(t in rows for t in range(0, math.floor(max(rows)) + 1, 10000000)),
            "Incomplete Kobe clock",
        )
        scan = folder
    else:
        folder = root / "Reversal" / (group + "_" + case)
        doc = read(folder / "stress2p5.json")
        path = folder / "stress2p5.csv"
        rows = history(path, doc["history_sha256"], False)
        check_control(group, doc["method"], doc["transfer"])
        start = 0.35 if group == "Base" else 0.30
        step = {
            "coarse": 0.15625,
            "mid": 0.078125,
            "fine": 0.0390625,
            "half": 0.01953125,
        }[case]
        require(
            doc["baseline"] == digest(root / "SelectiveTail/stress2p5.csv")
            and doc["input_s"] == 0.0025
            and doc["start"] == start
            and doc["step_ms"] == step
            and doc["replay_failure"] is None
            and doc.get("window_complete", True) is True
            and max(rows) == 420000000
            and int(start * 1e9) in rows
            and EVENT in rows
            and all(
                abs(x["h462_error"]) < 1e-4
                and (t <= start * 1e9 or abs(1000 * x["step_s"] - step) < 1e-9)
                for t, x in rows.items()
            ),
            "Changed reversal settings",
        )
        scan = folder / "Scan"
    require(
        doc["research_runtime"] == solver
        and bool(solver)
        and doc["balanced"]
        and abs(doc["accepted_s"] - max(rows) * 1e-9) < 1e-9,
        "Check balance and runtime",
    )
    if kobe or group != "Average90":
        doc["wall_change"] = checked_scans(
            scan, [t * 1e-9 for t in rows], False, use_wall_limit=True
        )[0]
    return doc, rows, "../" + path.relative_to(root).as_posix()


def work(rows):
    return math.fsum(
        (a[FORCE] + b[FORCE]) * (b["h462_mm"] - a["h462_mm"]) / 2000
        for a, b in pairwise(rows.values())
    )


def differences(a, b, start=0):
    require(max(a) == max(b), "Different comparison ends")
    times = [t for t in a if t >= start and t in b]
    require(len(times) > 1 and times[0] == start, "Missing common history")

    if start == WINDOW:
        require(all(t in b for t in a if t >= start), "Missing nested reversal times")

    def peak(series, key):
        return max(abs(row[key]) for row in series.values())

    def delta(key):
        return max(abs(a[t][key] - b[t][key]) for t in times)

    return [
        len(times),
        delta(FORCE),
        delta("h710_kN"),
        delta("opening462_left_Fz_kN"),
        delta(RIGHT),
        delta("shear_kN"),
        delta("shear_y_kN") if "shear_y_kN" in a[0] else None,
        delta("link105009_kN"),
        abs(peak(a, FORCE) - peak(b, FORCE)),
        abs(work(a) - work(b)),
    ]


def table(headings, rows):
    columns = "".join(f"<th>{t}</th>" for t in headings.split("|"))
    body = ""
    for line in rows:
        cells = "".join(
            "<td>"
            + (
                "—"
                if cell is None
                else f"{cell:,.6g}"
                if isinstance(cell, float)
                else str(cell)
            )
            + "</td>"
            for cell in line
        )
        body += "<tr>" + cells + "</tr>"
    return f"<section><table><thead><tr>{columns}</tr></thead><tbody>{body}</tbody></table></section>"


def link(data, label):
    return f'<a href="{escape(data[2])}">{escape(label)}</a>'


def spark(a, b):
    def line(rows, color):
        points = " ".join(
            f"{45 + (t - 349000000) * 920 / 7000000:.2f},{103 - x[FORCE] * 0.115:.3f}"
            for t, x in rows.items()
            if 349000000 <= t <= 356000000
        )
        return f'<polyline fill="none" stroke="{color}" stroke-width="2.8" points="{points}"/>'

    return f"""<svg role="img" aria-label="Spring shear at reversal, two time steps" viewBox="0 0 984 232">
    <path d="M45 21V195H965 M45 103H965 M279 10V195" stroke="#97acbd" fill="none"/>
    <g fill="#39546b" font-size="13"><text x="4" y="23">+700</text><text x="22" y="106">0</text>
    <text x="4" y="188">−700</text><text x="45" y="216">0.349 s</text><text x="284" y="216">0.35078125 s</text><text x="913" y="216">0.356 s</text></g>
    {line(a, "#00766b")}{line(b, "#bb520d")}</svg>"""


def corner(root, solver):
    pairs = []
    for label, group in (
        ("Original · refine from 0.35 s", "Base"),
        ("Original · from 0.30 s", "Average00"),
        ("Newmark damping only", "Damped00"),
        ("Redistribute 90% only", "Average90"),
        ("Both changes", "Damped90"),
    ):
        x, y = (select(root, group, key, solver) for key in ("coarse", "mid"))
        if group == "Base":
            a, b = x[1], y[1]
        pairs.append(
            [
                label,
                link(x, "0.15625"),
                link(y, "0.078125"),
                *differences(x[1], y[1], WINDOW),
            ]
        )
    z = select(root, "Damped90", "fine", solver)
    pairs.append(
        [
            "Both · finer",
            link(y, "0.078125"),
            link(z, "0.0390625"),
            *differences(y[1], z[1], WINDOW),
        ]
    )
    if (root / "Reversal/Damped90_half/stress2p5.json").is_file():
        w = select(root, "Damped90", "half", solver)
        pairs.append(
            [
                "Both · finest",
                link(z, "0.0390625"),
                link(w, "0.01953125"),
                *differences(z[1], w[1], WINDOW),
            ]
        )
    final = y[1][EVENT][FORCE]
    at = [x[EVENT] for x in (a, b)]
    events = [
        [
            x["step_s"] * 1000,
            x["h462_mm"],
            x["n16822_az"],
            x[RIGHT],
            x[FORCE],
            x["h462_error"],
        ]
        for x in at
    ]
    d = at[1][FORCE] - at[0][FORCE]
    end = at[1][RIGHT] - at[0][RIGHT]
    return f"""<h2>Where the {d:.2f} kN difference comes from</h2>
    <p>At 0.35078125 s the lower assembly at node 16822 balances spring shear against right beam shear, gravity and vertical inertia.
    The right end changed by {end:+.2f} kN. With gravity fixed, the inertia contribution changed by {d - end:+.2f} kN.
    The last column checks equilibrium inside each accepted state.</p>
    {table("Step ms|Slip mm|Vertical m/s²|Right end kN|Spring kN|Error kN", events)}
    <figure>{spark(a, b)}<figcaption>Opening 462 · signed spring shear in kN · <b>0.15625 ms</b> and <b style="color:#bb520d">0.078125 ms</b>. The line marks the comparison time. Both runs use the original hinge.</figcaption></figure>
    <h2>Controlled reversal at 0.30% drift</h2>
    <p>At the original comparison time, the two revised histories give {x[1][EVENT][FORCE]:.3f} and {final:.3f} kN. Both are on the force plateau. The table checks the entire interval for a shift in the reversal.</p>
    <p>Fixed 2.5 ms motion samples. Only the first pair begins refinement at 0.35 s. All others start at 0.30 s. The redistribution-only pair has no separate wall scan. All comparisons run from 0.35 to 0.42 s. The first two numeric columns link to accepted records. The 90% trial transfers beam shear compliance to the spring, preserving the series backbone. Newmark γ = 0.55 adds numerical damping. The reference uses γ = 0.50.</p>
    {table("Control|A ms|B ms|" + HEAD, pairs)}"""


HEAD = "Times|462|710|Left 462|Right 462|Cut X|Cut Y|FVD 105009|Peak 462|Work kJ"


def compare_plot(axis, step, a, b):
    common = a.keys() & b.keys()
    t = max(sorted(common), key=lambda k: abs(a[k][FORCE] - b[k][FORCE]))
    delta = abs(a[t][FORCE] - b[t][FORCE])
    # Keep the actual adaptive points from each history. Do not interpolate forces.
    span = 120000000
    start = max(0, min(t - span // 2, max(a) - span))

    def x(k):
        return 57 + 880 * (k - start) / span

    def curve(rows, color):
        pts = " ".join(
            f"{x(k):.2f},{109 - row[FORCE] * 0.13:.3f}"
            for k, row in rows.items()
            if start <= k <= start + span
        )
        return f'<polyline points="{pts}" stroke="{color}" fill="none" stroke-width="2.2"/><circle cx="{x(t):.2f}" cy="{109 - rows[t][FORCE] * 0.13:.3f}" r="4" fill="{color}"/>'

    return f"""<figure><figcaption><strong>{axis} · Series90</strong> · largest common-time difference {delta:.2f} kN at {t * 1e-9:.8g} s · <b>{step * 2:g} ms</b> and <b style="color:#bb520d">{step:g} ms</b></figcaption>
    <svg role="img" aria-label="Kobe {axis} signed spring shear at opening 462 in kN" viewBox="0 0 960 238">
    <path d="M57 16V202H937 M57 109H937 M{x(t)} 13V205" fill="none" stroke="#97acbd"/>
    <g fill="#39546b" font-size="14"><text x="6" y="22">+700</text><text x="9" y="113">0 kN</text><text x="6" y="203">−700</text><text x="57" y="228">{start * 1e-9:.6g} s</text><text x="938" text-anchor="end" y="228">{(start + span) * 1e-9:.6g} s</text></g>
    {curve(a, "#00766b")}{curve(b, "#bb520d")}</svg></figure>"""


def high_drift(a, b):
    """Use the harmonic amplitude as a diagnostic slice of the imposed motion."""
    times = sorted(a.keys() & b.keys())
    require(
        all(abs(a[t]["drift_pct"] - b[t]["drift_pct"]) < 1e-8 for t in times),
        "Different prescribed drift at common times",
    )
    high = [t for t in times if min(a[t]["drift_pct"], b[t]["drift_pct"]) >= 0.30]
    if not high:
        return [0, None, None, None, None]
    delta = [abs(a[t][FORCE] - b[t][FORCE]) for t in high]
    return [
        len(high),
        max(delta),
        math.sqrt(math.fsum(x * x for x in delta) / len(delta)),
        max(abs(a[t]["h710_kN"] - b[t]["h710_kN"]) for t in high),
        max(abs(a[t][RIGHT] - b[t][RIGHT]) for t in high),
    ]


def kobe(root, solver):
    plots = []
    high = []
    timing = []
    diffs = []
    repeats = []
    sources = {}
    steps = [1, 2, 4, 8]
    for n in (16, 32):
        if not all(
            (root / f"KobeReversal/Series90/{a}_{n}/Report.json").is_file()
            for a in ("XY", "YX")
        ):
            break
        steps.append(n)
    for group, ns in (
        ("Original", [1, 2]),
        ("DampingOnly", [1, 2]),
        ("Series90", steps),
        ("Smooth90", [4, 8]),
    ):
        for axis in ("XY", "YX"):
            last = None
            for n in ns:
                case = f"{axis}_{n}"
                result = select(root, group, case, solver)
                doc, values, href = result
                require(
                    sources.setdefault(axis, doc["input"]) == doc["input"],
                    "Changed support history",
                )
                step = 10 / n
                timing.append(
                    [
                        group,
                        axis,
                        step,
                        link(result, f"{doc['accepted_s']:.4f}"),
                        "Reached" if doc["complete"] else escape(doc["failure"]),
                        doc["states"],
                        doc["retries"],
                        doc["elapsed_s"],
                        doc["solve_s"],
                        doc["peak_drift_pct"],
                        doc["wall_change"],
                        max(r["node_force_kN"] for r in values.values()),
                        max(r["node_moment_kNm"] for r in values.values()),
                        f'<a href="{href.replace("History.csv", "Report.json")}">Log</a>',
                    ]
                )
                if last and last[0]["complete"] and doc["complete"]:
                    if group == "Series90" and n == steps[-1]:
                        plots.append(compare_plot(axis, step, last[1], values))
                        high.append(
                            [
                                axis,
                                f"{2 * step:g} / {step:g}",
                                doc["peak_drift_pct"],
                                *high_drift(last[1], values),
                            ]
                        )
                    diffs.append(
                        [
                            group,
                            axis,
                            f"{2 * step:g} / {step:g}",
                            *differences(last[1], values),
                        ]
                    )
                last = result
                if (
                    n > 2
                    or group not in ("Original", "Series90")
                    or not doc["complete"]
                ):
                    continue
                rr = select(root, group + "Replay", case, solver)
                other, rows, _ = rr
                require(
                    other["replay_source_sha256"] == doc["sha256"]
                    and other["input"] == doc["input"]
                    and list(values)[: len(rows)] == list(rows)
                    and other["replay_identical"] == (other["sha256"] == doc["sha256"]),
                    "Replay source mismatch",
                )
                err = max(abs(x[FORCE] - values[t][FORCE]) for t, x in rows.items())
                repeats.append(
                    [
                        group,
                        axis,
                        step,
                        link(rr, f"{other['accepted_s']:.4f}"),
                        "Reached" if other["complete"] else escape(other["failure"]),
                        "Yes" if other["replay_identical"] else "No",
                        err,
                    ]
                )
    return f"""<h2 id="kobe">Kobe · sensitivity to step size</h2>
    <p>XY and YX drive both horizontal directions from gravity through 3.60 s. Inputs are storey 13 relative displacements from an elastic M6 tower with nonlinear dampers. The isolated cut contains 100 wall panels, two openings and adjoining members. Its imposed vector drift is an input. The cut forces cannot predict roof displacement or base shear.</p>
    <p>Original uses the 200× spring. DampingOnly changes Newmark. Series90 also moves 90% of the shear compliance to the spring. Smooth90 additionally uses quintic support paths through identical 10 ms samples. Compare adjacent maximum steps within each group. Partial pairs are excluded.</p>
    {table("Trial|Case|Steps ms|" + HEAD, diffs)}
    <h3>At and above 0.30% imposed drift</h3>
    <p>The two finest Series90 grids are compared where both vector drifts reach the amplitude of the separate reversal test. This threshold selects samples for study. It has no code acceptance meaning. RMS gives equal weight to each common station in this subset. All differences are in kN.</p>
    {table("Case|Steps ms|Peak drift %|Times|Max Δ462|RMS Δ462|Max Δ710|Max Δright 462", high)}
    <h3>Opening 462 · largest difference over the entire 3.60 s</h3>
    {"".join(plots)}
    <h2>Independent replays</h2>
    <p>Each replay starts at gravity and repeats accepted durations in order, skipping rejected attempts. CSV hashes include every recorded digit. The force difference covers the common prefix only.</p>
    {table("Trial|Case|Max ms|Through s|Replay|Same hash|Max Δ462 kN", repeats)}
    <h2>Runtime and evidence</h2>
    <p>Open a time for its full history or a log for settings and rejected attempts. Wall time includes checks and recording, with concurrent processes. Solver time covers dynamic analysis calls. Forces and moments below are peak node balance errors. Each accepted Kobe state includes a repeat assembly of the wall and coupling elements. Δwall shows the largest wall stress change at fixed strain against the existing 10⁻⁷ kPa check. Coupling changes must be zero. Tests use displacement and mixed residual limits of 10⁻⁸ and 10⁻⁵.</p>
    {table("Trial|Case|Max ms|Through s|Status|States|Retries|Wall s|Solve s|Drift %|Δwall kPa|kN|kN·m|File", timing)}"""


def render(root):
    solver = read(root / "SelectiveTail/Report.json")["research_runtime"]
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>M6 · Opening 462</title>
    <style>
    body{{background:#f2f7f8;color:#18364d;font:16px/1.52 system-ui;margin:auto;max-width:1280px;padding:2% 4%}}
    h1,h2{{line-height:1.2}}h1{{font-size:clamp(27px,4vw,42px);margin:.3em 0}}h2{{margin:1.6em 0 .6em}}
    a,b{{color:#00695f}} p{{max-width:100ch}}
    aside{{background:#fff0d6;border-left:5px solid #b75209;padding:1em}} section{{overflow:auto}}
    table{{border-collapse:collapse;font:14px system-ui;font-variant-numeric:tabular-nums;width:100%}}
    figure,table{{background:white}}figure{{padding:1.5em;margin:1.4em 0;max-width:990px}}
    th,td{{text-align:right;padding:.65em .8em;border-bottom:1px solid #d9e4ec}}
    th:first-child,td:first-child{{text-align:left}}td{{white-space:nowrap}}th{{background:#183d57;color:white}}
    tr:hover{{background:#e4f5f2}}figcaption,footer{{font-size:14px}}footer{{margin:2em 0}}
    </style><main><a href="../Review.html">← Wall and coupling checks</a> &nbsp; · &nbsp; <a href="#kobe">Kobe comparisons ↓</a>
    <h1>M6 · Opening 462 at reversal</h1>
    <aside><strong>Research only · Full M0–M6 runs on hold.</strong> These local checks show sensitivity to time step. They cannot qualify the full tower for nonlinear time history analysis.</aside>
    <p>In both comparison tables, forces in kN are maximum absolute differences of signed values at common times. Peak 462 compares absolute peak magnitudes on each complete path. Work compares signed trapezoidal spring force–slip integrals including all subdivisions and recoverable storage. Left and right refer to the beam ends at 462.</p>
    {corner(root, solver)}{kobe(root, solver)}
    <footer>Stiffness basis · <a href="https://peer.berkeley.edu/sites/default/files/publications/tbi-working-group-led-by-co-chairs-ron-hamburger-and-jack-moehle_10.9.2017.pdf#page=73">PEER TBI 2017 Table 4-3</a>
    · <a href="https://doi.org/10.14359/51686161">Naish et al. (2013)</a>
    · <a href="https://openseespydoc.readthedocs.io/en/latest/src/newmark.html">OpenSeesPy Newmark</a>
    · <a href="https://doi.org/10.6028/NIST.GCR.17-917-46v1">NIST §5.2.2.2</a>.
    The 90% allocation and numerical damping are sensitivity settings. Project cyclic calibration is open.</footer></main></html>"""


def publish(root):
    page = root / "Reversal/Review.html"
    body = render(root)
    tmp = page.with_suffix(".html.tmp")
    tmp.write_text(body, encoding="utf-8")
    tmp.replace(page)
    return page


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(publish(parser.parse_args().root))
