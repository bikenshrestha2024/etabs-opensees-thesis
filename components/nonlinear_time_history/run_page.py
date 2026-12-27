"""One published page for one finished nonlinear run: values, every member check with its code clause, and figures.

``write`` makes the page of a run and ``write_list`` the list of all pages. The files hold no local path, so they can go to GitHub as they are.
It reads saved results and starts no analysis. A run that covers only the seconds with the largest demands is a sizing trial.
[REF docs/source/components/nonlinear_time_history/run_page.py.md]
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from components.nonlinear_time_history import record_demands, report_tables, result_book

SOURCE = "../../../../../source/components/nonlinear_time_history"       # guides, seen from a page in QuickResults/Runs
LIST = ("layout", "event", "direction", "length_s", "accepted_steps", "top_X_mm", "top_X_at_s", "top_Y_mm", "top_Y_at_s", "drift_X_percent", "drift_Y_percent",
        "base_shear_X_kN", "base_shear_Y_kN", "wall_storey_use", "wall_pier_use", "coupling_rotation_rad", "members")
DAMPERS = (("force_kN", "Force (kN)", ".0f"), ("stroke_mm", "Displacement (mm)", ".1f"), ("velocity_m_s", "Velocity (m/s)", ".3f"), ("energy_kJ", "Energy taken (kJ)", ".0f"))


def largest(rows):
    """The member with the highest use of every check, in the order of ``record_demands.CHECKS``.

    [REF docs/source/components/nonlinear_time_history/run_page.py.md]
    """
    found = {}
    for row in rows:
        if row["check"] not in found or row["use"] > found[row["check"]]["use"]:
            found[row["check"]] = row
    return [found[check] for check in record_demands.CHECKS if check in found]


def _csv(path, rows, *, encoding="utf-8-sig"):
    with path.open("w", newline="", encoding=encoding) as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _use(worst):
    """Bars of the highest use of every check. Side values are pale."""
    fig, (ax,) = result_book._figure(1, 1, (9.2, 1.2 + .27 * len(worst)))
    checks = [record_demands.CHECKS[r["check"]] for r in worst]
    at = np.arange(len(worst))[::-1]
    ax.barh(at, [r["use"] for r in worst], height=.62, color=[result_book.PALE if c.side else result_book.COLOURS[0] for c in checks])
    for y, row in zip(at, worst):
        ax.text(row["use"] + .015, y, f"{row['use']:.2f}", va="center", fontsize=8, color=result_book.INK)
    ax.axvline(1., color=result_book.INK, linestyle="--", linewidth=1.2)
    ax.set_yticks(at, [f"{c.member}: {c.title[0].lower()}{c.title[1:]}" + " (side value)" * c.side for c in checks])
    ax.set(xlabel="Demand / limit", xlim=(0, max(1.1, 1.1 * max(r["use"] for r in worst))))
    ax.grid(axis="y", visible=False)
    return fig


def _figures(run, worst):
    """Name, title and figure of what this run can show."""
    drawn = [("01_Use", "Highest use of every check. 1.00 is the limit", _use(worst)), ("02_Drift", "Largest storey drift at the floor edges", result_book._drift(run)),
             ("03_Top_Movement", "Movement of the top storey", result_book._roof(run)), ("04_Storey_Shear", "Largest storey shear by member group", result_book._storey_shear(run)),
             ("05_Damper_Peaks", "Largest force and displacement of every damper", result_book._damper_peaks(run) if run["dampers"] else None)]
    return [(name, title, figure) for name, title, figure in drawn if figure is not None]


def _values(run, worst):
    """Numbers of the run for the page and for the list of runs."""
    plan, card = run["plan"], json.loads((Path(run["folder"]) / "Inputs.json").read_text(encoding="utf-8"))
    use, time = {r["check"]: r for r in worst}, run["time"]
    deciding = [r for r in worst if not record_demands.CHECKS[r["check"]].side]
    top = max(deciding, key=lambda r: r["use"])
    found = dict(layout=card.get("layout", ""), event=plan["event"], direction=plan["orientation"], part=plan.get("peak_part", 0), full_record=bool(run["complete"]),
                 start_s=float(plan.get("start_s") or 0.), length_s=round(float(time[-1]), 6), accepted_steps=len(time) - 1, damping_percent=plan["damping_percent"],
                 model_sha256=card.get("model_sha256"), highest_use=round(top["use"], 4), highest_check=top["check"], above=[r["check"] for r in deciding if r["use"] > 1])
    for a in result_book.AXES:
        move = abs(run["disp"][a][-1])
        found.update({f"top_{a}_mm": round(1e3 * float(move.max()), 1), f"top_{a}_at_s": round(float(time[int(move.argmax())]), 3),
                      f"drift_{a}_percent": round(100 * float(np.max(run["drift"][a])), 4), f"base_shear_{a}_kN": round(float(abs(run["shear"][a]).max()))})
    found.update(wall_storey_use=round(use["wall_shear_storey"]["use"], 3) if "wall_shear_storey" in use else None,
                 wall_pier_use=round(use["wall_shear_pier"]["use"], 3) if "wall_shear_pier" in use else None,
                 coupling_rotation_rad=round(use["coupling_turn"]["demand"] / 1e3, 5) if "coupling_turn" in use else None,
                 members="Above the limit: " + ", ".join(found["above"]) if found["above"] else "All deciding checks inside their limits")
    return found


def _number(value):
    return f"{value:,.0f}" if abs(value) >= 100 else f"{value:.3g}"


def _checks_table(rows):
    lines = ["| Member | Check | Demand | Limit | Use | Where | Basis |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        c = record_demands.CHECKS[r["check"]]
        lines.append(f"| {c.member} | {c.title} ({c.unit}) | {_number(r['demand'])} | {_number(r['limit'])} | **{r['use']:.2f}** | Storey {r['storey']}, {r['member']} | {c.basis} |")
    return lines


def _damper_table(rows):
    lines = ["| Storey | Direction | Dampers | " + " | ".join(title for _, title, _ in DAMPERS) + " |", "| --- " * (3 + len(DAMPERS)) + "|"]
    for storey, axis in sorted({(str(r["storey"]), r["axis"]) for r in rows}):
        group = [r for r in rows if (str(r["storey"]), r["axis"]) == (storey, axis)]
        cells = [format(max(float(r[k]) for r in group if r.get(k) is not None), f) for k, _, f in DAMPERS]
        lines.append(f"| {storey} | {axis} | {len(group)} | " + " | ".join(cells) + " |")
    return lines


def _text(values, worst, figures, dampers, archive):
    v = values
    span = "full record" if v["full_record"] else f"{v['start_s']:g} to {v['start_s'] + v['length_s']:g} s of the record"
    side = [r for r in worst if record_demands.CHECKS[r["check"]].side]
    top = record_demands.CHECKS[v["highest_check"]]
    verdict = ("**Above the limit: " + "; ".join(f"{record_demands.CHECKS[c].member.lower()}, {record_demands.CHECKS[c].title.lower()}" for c in v["above"]) + ".**" if v["above"]
               else "**Every deciding check is met.**")
    lines = [f"# {v['layout']}, {v['event']} {v['direction']}, {span}", "", f"{verdict} The highest use is **{v['highest_use']:.2f}**: {top.member.lower()}, {top.title.lower()}.", "",
             ("This is a full record." if v["full_record"] else "This is a short sizing trial and no full record of NBC 105:2025 main code §9.3, printed pp. 45–48.")
             + " It is a research result and no design approval.", "",
             "| Response | X | Y |", "| --- | --- | --- |",
             f"| Top storey movement (mm) | {v['top_X_mm']:,.1f} at {v['top_X_at_s']:.2f} s | {v['top_Y_mm']:,.1f} at {v['top_Y_at_s']:.2f} s |",
             f"| Largest storey drift (%), limit 2.5, NBC 105:2025 §5.5.3, p. 37 | {v['drift_X_percent']:.2f} | {v['drift_Y_percent']:.2f} |",
             f"| Largest base shear (kN) | {v['base_shear_X_kN']:,} | {v['base_shear_Y_kN']:,} |", "",
             f"Accepted steps {v['accepted_steps']:,}. Inherent damping {v['damping_percent']:g} %. The times start at the first second of this run.", "",
             "## Checks that decide", "", *_checks_table([r for r in worst if r not in side])]
    if side:
        lines += ["", "## Side values", "", "These inform. Another check decides, as the last column says.", "", *_checks_table(side)]
    if dampers:
        lines += ["", "## Fluid viscous dampers", "", "Largest value of one damper in each group. [All dampers](Dampers.csv).", "", *_damper_table(dampers)]
    lines += ["", "## Figures", ""]
    for name, title, _ in figures:
        lines += [f"![{title}]({name}.png)", "", f"*{title}.*", ""]
    lines += ["## Data", "", "[Checks](Checks.csv) · [Use by storey](Use_By_Storey.csv) · [Values](Values.json)"]
    if archive:
        lines += ["", f"[Complete recorder output]({archive['url']}), {archive['bytes'] / 1e6:,.0f} MB. It holds the forces, moments, torsion, strains and rotations of every beam, column, wall, "
                  f"coupling beam, brace, damper and steel plate over time. SHA-256 `{archive['sha256']}`."]
    lines += ["", f"Model SHA-256 `{v['model_sha256']}`.", "", "## Sources", "",
              f"How each limit is found, with authors, pages and DOI: [member checks]({SOURCE}/record_demands.py.md), [wall shear]({SOURCE}/aci_wall_shear.py.md), "
              f"[steel plates]({SOURCE}/wall_steel_plates.py.md), [braces]({SOURCE}/buckling_braces.py.md). How the seconds were chosen: [peak time intervals]({SOURCE}/peak_window.py.md), after "
              "Chopra and Goel 2002, [doi:10.1002/eqe.144](https://doi.org/10.1002/eqe.144), and Lin and Chopra 2002, [doi:10.1002/eqe.179](https://doi.org/10.1002/eqe.179).", ""]
    return "\n".join(lines)


def write(run, rows, target, *, archive=None):
    """Write the page of one run into the new folder ``target`` and return its values.

    ``run`` comes from ``result_book.load_run`` and ``rows`` from ``record_demands.member_rows``. ``archive`` names the uploaded ZIP file.
    [REF docs/source/components/nonlinear_time_history/run_page.py.md]
    """
    target = result_book._fresh(target)
    worst = largest(rows)
    values, figures, dampers = _values(run, worst), _figures(run, worst), report_tables.dampers(run)
    dampers = dampers.rows if dampers else []
    for name, title, figure in figures:
        record_demands._captioned(figure, f"{title}\n{values['layout']}, {values['event']} {values['direction']}").savefig(target / f"{name}.png", dpi=100)
    _csv(target / "Checks.csv", [dict(check=r["check"], member_kind=c.member, title=c.title, demand=r["demand"], limit=r["limit"], unit=c.unit, use=r["use"], storey=r["storey"],
                                      member=r["member"], counts="side value" if c.side else "decides", basis=c.basis) for r in worst for c in (record_demands.CHECKS[r["check"]],)])
    highest = {}
    for r in rows:
        highest[r["storey"], r["check"]] = max(highest.get((r["storey"], r["check"]), 0.), r["use"])
    _csv(target / "Use_By_Storey.csv", [dict(storey=k, **{r["check"]: round(highest[k, r["check"]], 4) if (k, r["check"]) in highest else "" for r in worst})
                                        for k in sorted({k for k, _ in highest})])
    if dampers:
        _csv(target / "Dampers.csv", dampers)
    (target / "Values.json").write_text(json.dumps(dict(values, archive=archive), indent=1, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    (target / "README.md").write_text(_text(values, worst, figures, dampers, archive), encoding="utf-8", newline="\n")
    return values


def write_list(folder, table, *, total):
    """Make the list of all pages in ``folder`` and the CSV file ``table`` from their values. Return their number.

    [REF docs/source/components/nonlinear_time_history/run_page.py.md]
    """
    pages = [(path.parent.name, json.loads(path.read_text(encoding="utf-8"))) for path in sorted(Path(folder).glob("*/Values.json"))]
    short = [v for _, v in pages if not v["full_record"]]
    above = [name for name, v in pages if v["above"]]
    lines = ["# Finished nonlinear runs of the Depth650_4000 building", "", f"**{len(short)} of {total} short intervals are finished.** "
             + (f"{len(above)} of all {len(pages)} runs have a check above its limit." if above else "Every deciding check of all finished runs is met."), "",
             "Each run has its own page with values, checks, code clauses, figures and data. The list is made again after every finished run. [Table as CSV](../Runs.csv).", "",
             "| Run | Top X, Y (mm) | Drift X, Y (%) | Base shear X, Y (MN) | Highest use | Check |", "| --- | --- | --- | --- | --- | --- |"]
    for name, v in pages:
        check = record_demands.CHECKS[v["highest_check"]]
        part = f" part {v['part']}" if v["part"] else ""
        lines.append(f"| [{v['layout']} {v['event']} {v['direction']}{' full' if v['full_record'] else part}]({name}/README.md) | {v['top_X_mm']:,.0f}, {v['top_Y_mm']:,.0f} | "
                     f"{v['drift_X_percent']:.2f}, {v['drift_Y_percent']:.2f} | {v['base_shear_X_kN'] / 1e3:.1f}, {v['base_shear_Y_kN'] / 1e3:.1f} | **{v['highest_use']:.2f}** | "
                     f"{check.member}: {check.title.lower()} |")
    (Path(folder) / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    if pages:
        _csv(Path(table), [{k: v.get(k) for k in LIST} for _, v in pages], encoding="utf-8")
    return len(pages)
