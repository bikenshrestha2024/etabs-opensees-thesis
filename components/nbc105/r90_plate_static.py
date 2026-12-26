"""Fixed-load first-order sensitivity. Never change a retained model or apply plate credit.
[REF docs/validation/R90_PLATE_REVIEW.md]
"""

import csv
import json
import math
import runpy
from collections import defaultdict
from pathlib import Path

import numpy as np

from components.model.linear_domain import verified_script
from components.nonlinear_time_history.wall_steel_plates import require_no_plate
from components.shared.file_hashing import sha256_file
from components.ui.opensees_studio_case import load_case
from components.validation.report_folder import TOGETHER, reports_root


def pier(axis, line, lo, hi):
    """R90 wall lines and opening edges. Reject a panel straddling a void.

    [REF docs/validation/R90_PLATE_REVIEW.md]
    """
    for coordinate in ((6, 12), (6, 12, 18))[axis]:
        if abs(coordinate - line) > 1e-6:
            continue
        for a, b in (((6, 8), (10, 14), (16, 18)), ((6, 12),))[axis]:
            if a - 1e-6 <= lo < hi <= b + 1e-6:
                return coordinate, a, b
    raise ValueError("Wall crosses a void or is off the R90 grid")


def overlay(ops, mm):
    """Identify actual vertical panels after wall-edge splitting. Headers are line beams.
    [REF OpenSees ElasticMembranePlateSection and ShellMITC4, docs/validation/R90_PLATE_REVIEW.md]
    """
    tags = set(ops.getEleTags())
    cuts = defaultdict(list)
    panels = []
    volume = 0.0
    for tag in sorted(tags):
        if ops.eleType(tag) != "ShellMITC4":
            continue
        nodes = list(ops.eleNodes(tag))
        xyz = np.array([ops.nodeCoord(n) for n in nodes])
        dx, dy, dz = np.ptp(xyz, axis=0)
        if dz < 1e-6:
            continue
        if min(dx, dy) > 1e-6 or max(dx, dy) < 1e-6:
            raise ValueError("Unexpected wall plane")
        axis = 0 if dx > dy else 1
        z = min(xyz[:, 2])
        level = round(z / 3.8)
        panels.append((tag, nodes))
        volume += max(dx, dy) * dz * mm / 1000
        if abs(z - level * 3.8) < 1e-6:
            bottom = np.flatnonzero(abs(xyz[:, 2] - z) < 1e-6)
            if len(bottom) != 2:
                raise ValueError("Check lower wall edge")
            line = float(xyz[0, 1 - axis])
            lo, hi = min(xyz[:, axis]), max(xyz[:, axis])
            key = pier(axis, line, lo, hi)
            cuts[level, axis, key].append((tag, bottom * 6 + axis, max(dx, dy)))
    if len(cuts) != 225 or len(panels) < 3200:
        raise ValueError("Missing cuts")
    for (level, axis, key), items in cuts.items():
        length = sum(w for _, _, w in items)
        if not math.isclose(length, key[-1] - key[1], abs_tol=1e-5):
            raise ValueError(f"Check wall widths {level} {axis} {length}")
    if mm:
        # Co-located, fully compatible elastic steel for comparison only.
        # Constant original RC stiffness and reference forces. No inertia in this static experiment.
        ops.section("ElasticMembranePlateSection", 8700000, 2e8, 0.3, mm / 1000, 0.0)
        for tag, nodes in panels:
            if 8000000 + tag in tags:
                raise ValueError("Plate tag collision")
            ops.element("ShellMITC4", 8000000 + tag, *nodes, 8700000)
    return cuts, volume, len(panels)


def trial(case):
    """Bare and plated walls of one layout under the same lateral forces. Rows for every pier, direction and eccentricity.

    [REF docs/validation/R90_PLATE_REVIEW.md]
    """
    require_no_plate(case.payload)
    path = verified_script(case)
    if not path:
        raise ValueError("Regenerate verified explicit beam scripts first")
    domain = runpy.run_path(str(path))
    ops = domain["ops"]
    rows = {}
    forces = {}
    for mm in (0, 25):
        domain["STRUCTURES"]["uls"](first=True)
        cuts, volume, count = overlay(ops, mm)
        print(case.root.name, mm, count, volume, flush=True)
        for i, axis in enumerate("XY"):
            if mm == 0:
                inputs = domain["INPUT"]
                t = 0.075 * inputs["z"][-1] ** 0.75 / math.sqrt(inputs["aw"][i])
                seed = domain["_forces"](t, "uls")
                u = domain["_static"](None, seed, axis, second=False)[0][:, i]
                rayleigh = (
                    2
                    * math.pi
                    * math.sqrt(
                        (np.asarray(inputs["weights"]) @ (u * u)) / (9.81 * (seed @ u))
                    )
                )
                forces[i] = domain["_forces"](min(rayleigh, 1.25 * t), "uls")
            for ecc in (-1, 1):
                u, _ = domain["_static"](None, forces[i], axis, ecc, False)
                for (level, orientation, key), group in sorted(cuts.items()):
                    if orientation != i:
                        continue
                    line, start, end = key
                    area = 0.8 * 0.6 * (end - start)

                    def force(offset, group=group):
                        return sum(
                            sum(np.asarray(ops.eleForce(offset + tag))[indices])
                            for tag, indices, _ in group
                        )

                    rc = force(0)
                    plate = force(8000000) if mm else 0.0
                    if not np.isfinite([rc, plate]).all():
                        raise ValueError("Invalid shell force")
                    row = rows.setdefault(
                        (axis, ecc, level, key),
                        {
                            "layout": case.root.name,
                            "axis": axis,
                            "ecc": ecc,
                            "line": line,
                            "start_m": start,
                            "end_m": end,
                            "storey": level + 1,
                            "Vbase_kN": sum(forces[i]),
                        },
                    )
                    if not mm:
                        row.update(
                            bare_MPa=abs(rc) / area / 1000,
                            bare_RC_kN=rc,
                            bare_roof_mm=1000 * u[-1, i],
                        )
                    else:
                        row.update(
                            plated_MPa=abs(rc) / area / 1000,
                            plated_RC_kN=rc,
                            steel_kN=plate,
                            combined_kN=rc + plate,
                            plated_roof_mm=1000 * u[-1, i],
                            steel_m3=volume,
                            RC_drop_pct=100 * (1 - abs(rc / row["bare_RC_kN"]))
                            if abs(row["bare_RC_kN"]) > 1e-6
                            else None,
                        )
    ops.wipe()
    if len(rows) != 450 or not math.isclose(volume, 80.75, abs_tol=1e-4):
        raise ValueError("Incomplete or unexpected R90 coverage")
    return list(rows.values())


def sensitivity(rows):
    """Check each pier at both eccentricities before comparing absolute envelopes.

    [REF docs/validation/R90_PLATE_REVIEW.md]
    """
    summary = []
    for axis in "XY":
        subset = [x for x in rows if x["axis"] == axis]
        pairs = defaultdict(dict)
        for x in subset:
            key = tuple(int(x[k]) for k in ("storey", "line", "start_m", "end_m"))
            ecc = int(x["ecc"])
            if ecc not in (-1, 1) or ecc in pairs[key]:
                raise ValueError("Duplicate or invalid eccentricity")
            pier("XY".index(axis), *key[1:])
            if not 1 <= key[0] <= 25:
                raise ValueError("Invalid storey")
            pairs[key][ecc] = x
        expected = 150 if axis == "X" else 75
        if len(pairs) != expected or any(len(pair) != 2 for pair in pairs.values()):
            raise ValueError("Incomplete pier comparison")

        def peak(field, pair):
            v = [float(x[field]) for x in pair.values()]
            if not np.isfinite(v).all() or min(v) < 0:
                raise ValueError("Invalid stress")
            return max(v)

        envelope = {
            key: (peak("bare_MPa", pair), peak("plated_MPa", pair))
            for key, pair in pairs.items()
        }
        initial = max(v[0] for v in envelope.values())
        high = max(envelope, key=lambda k: envelope[k][1])
        last = envelope[high][1]
        summary.append(
            {
                "layout": subset[0]["layout"],
                "axis": axis,
                "piers": len(pairs),
                "bare_max_MPa": initial,
                "plated_max_MPa": last,
                "peak_drop_pct": 100 * (1 - last / initial),
                "increased": sum(b > a + 1e-6 for a, b in envelope.values()),
                "max_increase_MPa": max([0.0] + [b - a for a, b in envelope.values()]),
                "critical_storey": high[0],
                "line": high[1],
                "start_m": high[2],
                "end_m": high[3],
            }
        )
    return summary


def identity(case):
    """Hashes of the model, its settings and its written script.

    [REF docs/validation/R90_PLATE_REVIEW.md]
    """
    script = verified_script(case)
    if not script:
        raise ValueError("Missing R90 beam script")
    return [case.model_sha256, case.config_sha256, sha256_file(script)]


def publish(output, identities):
    """Link a completed comparison only after validation of all 3,150 cases.

    [REF docs/validation/R90_PLATE_REVIEW.md]
    """
    summary = []
    body = []
    for name in [f"M{i}" for i in range(7)]:
        with (output / f"{name}.csv").open(encoding="utf-8-sig") as f:
            table = list(csv.DictReader(f))
        if len(table) != 450 or any(x["layout"] != name for x in table):
            raise ValueError("Wrong layout")
        for row in sensitivity(table):
            summary.append(row)
            body.append(
                f'<tr><td><a href="{name}.csv">{name}</a></td><td>{row["axis"]}</td>'
                f"<td>{row['bare_max_MPa']:.3f}</td><td>{row['plated_max_MPa']:.3f}</td>"
                f"<td>{row['peak_drop_pct']:.1f}%</td><td>{row['increased']} / {row['piers']}</td>"
                f"<td>{row['critical_storey']} · {row['line']} m · {row['start_m']}–{row['end_m']} m</td></tr>"
            )
    with (output / "Plate_static.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    page = output / "Plate.html"
    page.write_text(
        """<!doctype html><meta charset="utf-8"><title>R90 · Plate comparison</title>
<style>body{font:16px/1.5 Segoe UI,sans-serif;color:#163550;margin:4% auto;max-width:1080px}
table{border-collapse:collapse;width:100%}td,th{padding:7px;text-align:right;border-bottom:1px solid #dae3ec}
th{background:#183853;color:white}tr:nth-child(even){background:#eff6fb}a{color:#095d94}</style>
<h1>Wall shear under the same lateral forces</h1>
<p>25 mm centre plate on all storeys · elastic comparison only · <a href="Plate_static.csv">Summary CSV</a></p>
<p>Each row shows the largest absolute RC shell shear stress proxy at a pier base, in MPa.
The two maxima can occur at different piers. Increases compare the same pier across both eccentricities.
Choose a layout for signed RC and steel forces.</p>
<table><tr><th>Layout</th><th>Load</th><th>Bare</th><th>Plated RC</th><th>Peak drop</th>
<th>Piers with increases</th><th>Plated peak · floor, line, span</th></tr>"""
        + "".join(body)
        + """</table><p>First-order ULS ESM forces from the original model, applied at ±5% eccentricity.
In-plane shell cuts only. The proxy uses 0.8 times pier length and 600 mm thickness.
No corner links, other load combinations, modal redistribution or added weight in this comparison.
Shared nodes assume full transfer. Check connections and foundations before taking design credit.</p>""",
        encoding="utf8",
    )
    files = [page, output / "Plate_static.csv"] + [
        output / f"M{i}.csv" for i in range(7)
    ]
    (output / "Plate.json").write_text(
        json.dumps(
            {"models": identities, "files": {f.name: sha256_file(f) for f in files}}
        ),
        encoding="utf8",
    )


def plate_page(case):
    """Hide incomplete, mismatched and edited comparisons.

    [REF docs/validation/R90_PLATE_REVIEW.md]
    """
    folder = reports_root(case.root) / TOGETHER / "Plate_static"
    stamp = max(folder.glob("*/Plate.json"), default=None)
    if not stamp:
        return None
    try:
        obj = json.loads(stamp.read_bytes())
        if obj["models"][case.root.name] != identity(case):
            return None
        for name in ["Plate.html", "Plate_static.csv"] + [
            f"M{i}.csv" for i in range(7)
        ]:
            if sha256_file(stamp.parent / name) != obj["files"][name]:
                return None
        return stamp.parent / "Plate.html"
    except (KeyError, TypeError, OSError, ValueError):
        return None


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    output = reports_root(args.root / "M0") / TOGETHER / "Plate_static"
    output.mkdir(parents=True, exist_ok=True)
    from datetime import UTC, datetime

    from threadpoolctl import threadpool_limits

    output = output / datetime.now(UTC).strftime("%Y%m%d_%H%M%S_%f")
    output.mkdir()
    print(output, flush=True)
    identities = {}
    for layout in range(7):
        name = f"M{layout}"
        with threadpool_limits(limits=1):
            case = load_case((args.root / name).resolve())
            identities[name] = identity(case)
            table = trial(case)
        with (output / (name + ".csv")).open(
            "w", encoding="utf-8-sig", newline=""
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=list(table[0]))
            writer.writeheader()
            writer.writerows(table)
    publish(output, identities)
