"""Are the eight earthquakes applied in the right direction and with the right scale? It reads records and finished runs and starts nothing.

    python -B docs/validation/20270102_RECORD_SCALING/record_scaling.py <folder of the 16 matched records> <outputs folder>

``Records.csv`` holds the 5 % spectrum of every component against the NBC 105:2025 target C(T)/Omega_u (main code §9.3.2.2(a), p. 46) between Tn and sqrt(R_mu) T1
(§9.3.2.2(b)), and the factor that would still be needed (§9.3.2.2(c) and (d), pp. 46-47). ``Applied.csv`` compares the ground acceleration that OpenSees
recorded in every finished run with the record, component by component. ``Spectra.csv`` holds the curves and ``Spectra.png`` shows them.
[REF docs/validation/20270102_RECORD_SCALING/README.md; components/response_spectrum/site_spectrum_and_scaling.py]
"""
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from components.nonlinear_time_history.soil_c_nltha_suite import register_rows
from components.response_spectrum import site_spectrum_and_scaling as site

SITE = dict(soil_type="C", zoning_factor_Z=.35, importance_factor_I=1.0)
OMEGA_U, R_MU = 1.4, 3.5                                                      # NBC 105:2025 main code Table 5-2, p. 32, RC dual system with shear walls
UNIT = 9.81                                                                   # m/s² for 1 g, the path factor in OpenSees_Bidirectional_Input_Commands.json
RUNS = ("OutriggerBeams/T3/Nonlinear_M0_M6/Runs", "OutriggerBeams/T3/Critical/Runs")


def rows_of(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(name, rows):
    with (HERE / name).open("w", encoding="utf-8", newline="") as f:
        out = csv.DictWriter(f, rows[0], lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def periods_of_runs(cases):
    """Shortest Tn and longest T1 of the nonlinear models, so that the range covers all layouts."""
    steps = [json.loads((c / "NLTHA_Resolved_Integration_Step.json").read_bytes()) for c in cases]
    bounds = [s["component_bounds_s"] for s in steps]
    return (min(min(b["Tn90_X_s"], b["Tn90_Y_s"]) for b in bounds), max(100 * b["global_T1_over_100_s"] for b in bounds),
            max(s["applied_dt_s"] for s in steps), min(s["modal_bound_s"] for s in steps))


def spectra(records, folder, low, high):
    """One row for every component and the curves, all for 5 % damping."""
    grid = np.unique(np.concatenate([np.geomspace(.05, 6, 140), [low, high]]))
    inside = (grid >= low) & (grid <= high)
    target = site.elastic_site_spectrum_g(grid, **SITE) / OMEGA_U
    rows, curves = [], {"period_s": grid, "target_g": target}
    for (event, component), r in records.items():
        path = folder / r["source_filename"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != r["matched_sha256"]:
            raise SystemExit(f"{path.name} is not the registered file")
        accel, dt = site._read_record(path)
        sa = site.response_spectrum_5pct(accel, dt, grid)
        ratio = sa[inside] / target[inside]
        linear = np.linspace(low, high, 100)                                  # the same mean that candidate_scale_factor takes
        factor = np.interp(linear, grid, target).mean() / np.interp(linear, grid, sa).mean()
        rows.append(dict(event=event, component=component, file=Path(r["source_filename"]).stem.removeprefix("Matched_"), step_s=dt, peak_g=round(float(abs(accel).max()), 5),
                         period_from_s=round(low, 3), period_to_s=round(high, 3), mean_record_over_target=round(float(ratio.mean()), 4),
                         lowest_record_over_target=round(float(ratio.min()), 4), highest_record_over_target=round(float(ratio.max()), 4),
                         factor_still_needed=round(float(factor), 4), factor_taken=1.0))
        curves[f"{event} {component}"] = sa
    return rows, curves


def applied(cases, records, folder):
    """Largest difference between the recorded ground motion and the record, for X and for Y."""
    rows, held = [], {}
    for case in cases:
        config = json.loads((case.parents[1] / "Nonlinear_RC_Config.json").read_bytes())
        commands = json.loads((case / "OpenSees_Bidirectional_Input_Commands.json").read_bytes())["commands"]
        event, way, start = config["pair_id"], case.name, config["record_start_s"]
        row = dict(run=case.parents[2].name, event=event, direction=way, scale=config["scale"], factor_m_s2=commands[0]["path_factor_m_s2"])
        with (case / "Base_Motion_Audit.csv").open(encoding="utf-8-sig") as f:
            next(f)
            motion = np.array([line.split(",", 3)[:3] for line in f], dtype=float)
        for axis, column, component, other, command in zip("XY", (1, 2), way.replace("X", "A").replace("Y", "B"), way.replace("X", "B").replace("Y", "A"), commands):
            for c in (component, other):
                if (event, c) not in held:
                    held[event, c] = site._read_record(folder / records[event, c]["source_filename"])
            expected, swapped = (UNIT * np.interp(start + motion[:, 0], np.arange(len(a)) * dt, a) for a, dt in (held[event, component], held[event, other]))
            row |= {f"component_in_{axis}": command["source_component"], f"peak_{axis}_g": round(float(abs(motion[:, column]).max()) / UNIT, 4),
                    f"difference_{axis}_percent": round(100 * float(abs(motion[:, column] - expected).max() / abs(expected).max()), 4),
                    f"difference_if_swapped_{axis}_percent": round(100 * float(abs(motion[:, column] - swapped).max() / abs(expected).max()), 1)}
            if command["global_axis"] != axis or command["source_component"] != component:
                raise SystemExit(f"{row['run']}: {command['source_component']} acts in {axis}")
        rows.append(row)
    return rows


def draw(curves, low, high, records):
    """Spectra of the eight pairs with the target and the range that counts."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    events = list(dict.fromkeys(e for e, _ in records))
    fig, axes = plt.subplots(2, 4, figsize=(15, 7.2), sharex=True, sharey=True, constrained_layout=True)
    for ax, event in zip(axes.flat, events):
        ax.axvspan(low, high, color="#EEF2F4", lw=0, label=f"Range that counts, {low:.2f} to {high:.2f} s")
        ax.plot(curves["period_s"], curves["target_g"], color="#1F2933", lw=2, label="Target, NBC 105:2025 C(T) / Ωu")
        for c, colour in (("A", "#2A78D6"), ("B", "#EB6834")):
            ax.plot(curves["period_s"], curves[f"{event} {c}"], color=colour, lw=1.6, label=f"Component {c}")
        ax.set_title(event, loc="left", fontsize=11, fontweight="bold")
        ax.set_xlim(0, 6), ax.set_ylim(0, 1)
        ax.grid(color="#DDE3E7", lw=.6), ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
    for ax in axes[1]:
        ax.set_xlabel("Period (s)")
    for ax in axes[:, 0]:
        ax.set_ylabel("Spectral acceleration (g), 5 % damping")
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="outside lower center", ncol=4, frameon=False)
    fig.savefig(HERE / "Spectra.png", dpi=130)


def main(folder, outputs):
    folder, outputs = Path(folder), Path(outputs)
    cases = sorted(p.parent for root in RUNS for p in (outputs / root).glob("*/Finished.json"))
    cases = [c for run in cases for c in run.glob("*/NONLINEAR_RC/[XY][XY]") if (c / "Base_Motion_Audit.csv").is_file()]
    records = register_rows()
    shortest, longest, step, bound = periods_of_runs(cases)
    low, high = shortest, math.sqrt(R_MU) * longest
    rows, curves = spectra(records, folder, low, high)
    save("Records.csv", rows)
    save("Spectra.csv", [{k: round(float(v[i]), 5) for k, v in curves.items()} for i in range(len(curves["period_s"]))])
    found = applied(cases, records, folder)
    save("Applied.csv", found)
    draw(curves, low, high, records)
    factors = [r["factor_still_needed"] for r in rows]
    worst = max(max(r["difference_X_percent"], r["difference_Y_percent"]) for r in found)
    print(f"{len(rows)} components, {len(found)} runs. T1 up to {longest:.3f} s, range {low:.3f} to {high:.3f} s, step {step} s (limit {bound} s)")
    print(f"mean record/target {min(r['mean_record_over_target'] for r in rows):.3f} to {max(r['mean_record_over_target'] for r in rows):.3f}; factor still needed {min(factors):.3f} to {max(factors):.3f}")
    print(f"applied motion against the record: largest difference {worst} %")


if __name__ == "__main__":
    main(*sys.argv[1:3])
