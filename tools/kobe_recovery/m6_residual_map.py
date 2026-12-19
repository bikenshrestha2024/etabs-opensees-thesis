"""Locate accepted residual peaks independently from rejected corrections on revised M6 runs."""

import argparse
import csv
from html import escape
import io
import math
from pathlib import Path
import time

if __package__:
    from .m6_locations import source_index, csv_rows, read
    from .m6_live import write, read_pair
else:
    from m6_locations import source_index, csv_rows, read
    from m6_live import write, read_pair


def owners(index, metrics):
    _, coords, members, tied, _, _ = index
    for kind, start in (("force_kN", 1), ("moment_kNm", 4)):
        node, dof, signed = [
            metrics[kind + "_" + s] for s in ("owner", "dof", "signed")
        ]
        if (
            not all(math.isfinite(x) for x in (node, dof, signed))
            or node not in coords
            or not members.get(node)
            or dof not in range(start, start + 3)
            or dof in tied.get(node, set())
            or not math.isclose(abs(signed), metrics["max_" + kind], abs_tol=1e-12)
            or not math.isfinite(metrics["l2_" + kind])
            or metrics["l2_" + kind] + 1e-9 < abs(signed)
        ):
            raise ValueError(f"Unresolved residual {node} {dof}")
        yield dict(
            kind=kind,
            node=int(node),
            axis=("X", "Y", "Z")[int(dof) - start],
            signed=signed,
            norm=metrics["l2_" + kind],
            x=coords[node][0],
            y=coords[node][1],
            z=coords[node][2],
            attached=" | ".join(sorted(members[node])),
        )


def extract(folder, axis, index, limit):
    steps = {}
    samples = {}
    for r in csv_rows(folder / "Committed_Iterations.csv"):
        t = float(r["time_s"])
        if t > limit + 1e-9:
            break
        if (
            not math.isfinite(t)
            or t in steps
            or t <= 0
            or (steps and t <= next(reversed(steps)))
            or float(r["tolerance"]) > 1e-8
        ):
            raise ValueError("Unexpected integration history")
        steps[t] = r
    for r in csv_rows(folder / "Failure_Window_405_474.csv"):
        t = float(r["time_s"])
        if t > limit + 1e-9:
            break
        if r["group"] not in {"ASSEMBLED_EQUILIBRIUM", "SOLVER_TEST"}:
            key = (r["group"], r["tag"], r["response"])
            extra = {
                ("WALL_405_BOTTOM_CUT", "405", "Fz_kN"): "wall405_Fz_kN",
                (
                    "WALL_405_STRAIN_GAUGE",
                    "lower_jamb",
                    "vertical_strain",
                ): "wall405_strain",
            }.get(key)
            if r["group"] == "SPANDREL_474_HINGE" and r["response"] == "shear_kN":
                extra = "hinge474_kN"
            if not extra:
                continue
            r["response"] = extra
        d = samples.setdefault(t, {})
        if r["response"] in d:
            raise ValueError("Duplicate equilibrium channel")
        d[r["response"]] = float(r["value"])
    if (
        not steps
        or list(steps) != list(samples)
        or abs(next(reversed(steps)) - limit) > 1e-8
    ):
        raise ValueError("Incomplete RHS clock")
    rows = []
    for t, r in steps.items():
        d = samples[t]
        u = d["displacement_increment_norm"]
        if not 0 <= u <= float(r["tolerance"]) <= 1.0e-8 or any(
            v for k, v in d.items() if k.endswith(("_count", "_failures"))
        ):
            raise ValueError("Unverified solver step")
        extra = {k: d[k] for k in ("wall405_Fz_kN", "wall405_strain", "hinge474_kN")}
        if not all(math.isfinite(x) for x in extra.values()):
            raise ValueError("Nonfinite local response")
        rows.extend(
            dict(
                time_s=t,
                dt_s=float(r["dt_s"]),
                iterations=int(r["iterations"]),
                disp_norm=u,
                **extra,
                **p,
            )
            for p in owners(index, d)
        )
    return rows


def render(study, cache):
    dest = study / "Load_Path"
    cards = []
    complete = True
    for name, title in [
        ("SharedPair", "Shared joints, original wall law"),
        ("PeakPair", "Shared joints, compression fit sensitivity"),
    ]:
        home = dest / name
        if not (home / "Pair.json").is_file():
            continue
        for axis, folder in sorted(read_pair(home).items()):
            p = home / folder
            tag = name + "_" + folder
            if not (p / "Progress.json").is_file():
                complete = False
                continue
            q = read(p / "Progress.json")
            if q["status"] not in ("FAILED", "FULL SOLVER COMPLETE"):
                complete = False
            t = q["accepted_s"]
            if t <= 0:
                continue
            s = q["scope"]
            if (
                s["header_attachment"] != "SHARED_NODES"
                or (s.get("wall_control") == "COMPRESSION_PEAK_FIT")
                != (name == "PeakPair")
                or len(set(s["physical_supports"])) != 32
                or len(set(s["active_fvd_tags"])) != 40
            ):
                raise ValueError("Wrong model")
            if tag not in cache:
                cache[tag] = source_index(p, axis)
            idx = cache[tag]
            if s["model_sha256"] != idx[0]:
                raise ValueError("Model changed")
            rows = extract(p, axis, idx, t)
            output = io.StringIO(newline="")
            writer = csv.DictWriter(
                output, fieldnames=list(rows[0]), lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(rows)
            filename = "Residuals_" + tag + ".csv"
            write(dest / filename, output.getvalue())
            tables = []
            for kind, label in (
                ("force_kN", "Translational · kN"),
                ("moment_kNm", "Rotational · kN m"),
            ):
                ordered = sorted(
                    (r for r in rows if r["kind"] == kind),
                    key=lambda r: -abs(r["signed"]),
                )
                seen = set()
                body = []
                for r in ordered:
                    pair = r["node"], r["axis"]
                    if pair in seen:
                        continue
                    seen.add(pair)
                    clr = "#a04c28" if r["signed"] < 0 else "#096863"
                    length = 100 * abs(r["signed"]) / (abs(ordered[0]["signed"]) or 1)
                    body.append(f"""<tr><td>{r["time_s"]:.7g}</td><td>{r["node"]} {r["axis"]}</td>
                      <td style="color:{clr}">{r["signed"]:+.5g}<i style="width:{length}%;background:{clr}"></i></td>
                      <td>{r["norm"]:.5g}</td><td>{r["disp_norm"]:.3g}</td>
                      <td>{r["x"]:g}, {r["y"]:g}, {r["z"]:g}</td><td>{escape(r["attached"])}</td></tr>""")
                    if len(body) == 8:
                        break
                tables.append(
                    f"""<h3>{label}</h3><div><table><thead><tr><th>Time (s)</th><th>Node / axis</th><th>Signed RHS</th><th>RHS norm</th><th>Δ norm</th><th>X, Y, Z (m)</th><th>Incident objects</th></tr></thead><tbody>{"".join(body)}</tbody></table></div>"""
                )
            cards.append(
                f"""<section><h2>{title} · {axis}</h2><p>{len(rows) // 2:,} accepted steps through {t:.7f} s. <a href="{filename}">Download all peak locations</a> · <a href="{name}/Progress.html">Run and ETA</a></p>{"".join(tables)}</section>"""
            )
    page = (
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="refresh" content="90"><title>M6 · Free equation residuals</title>
<style>body{max-width:1150px;margin:32px auto;padding:0 15px;font:16px/1.5 'Segoe UI',sans-serif;color:#142d47;background:#f0f4f8}a{color:#0a685f}section{background:white;border:1px solid #d9e4ea;border-radius:10px;padding:16px 22px;margin:20px 0}h2{margin:0;font-size:21px}h3{font-size:16px}div{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}td,th{padding:7px 9px;text-align:right;white-space:nowrap}td:last-child,th:last-child{text-align:left}td:nth-child(3){min-width:85px}th{background:#193a55;color:white}tr:nth-child(even){background:#f3f7fa}i{display:block;height:4px;margin-top:2px}</style>
<a href="Joint_Review.html">Joint investigation</a> · <a href="Corner_2434.html">Joint 2434 forces</a>
<h1>M6 equilibrium after each accepted step</h1>
<p>Each step supplies the largest absolute free force and moment separately. The tables show up to eight different node and axis pairs per group, ranked by their largest recorded value. Bars use the largest magnitude in each table.</p>
<p>The signed OpenSees right-hand side measures imbalance. The displacement increment norm combines translations and rotations. Neither quantity is a member capacity. A successful iteration can leave a force imbalance after a material changes state. The baseline lacks location channels. The downloads also include the simultaneous wall 405 base force, lower jamb strain and hinge 474 shear.</p>"""
        + "".join(cards)
        + "</html>"
    )
    write(dest / "Residuals.html", page)
    return complete and bool(cards)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("study", type=Path)
    cli.add_argument("--watch", action="store_true")
    args = cli.parse_args()
    cache = {}
    while True:
        try:
            if render(args.study.resolve(), cache):
                break
        except (OSError, ValueError, KeyError) as err:
            if not args.watch:
                raise
            print(time.ctime(), str(err), flush=True)
        if not args.watch:
            break
        time.sleep(90)
