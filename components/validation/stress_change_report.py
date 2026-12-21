"""Publish the stress-change check: tables, height plots, wall elevation and floor plan maps, Excel and Word.

[REF docs/source/components/validation/stress_change_report.py.md]
"""
from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from components.validation.stiffness_conditioning_report import _jsonable
from components.validation.stiffness_sensitivity_report import _project
from components.validation.stress_change import (
    FAMILIES, STATUS, classify, coordinate_key, storey_of,
)

READ_FIRST = (
    "Elastic first-order NBC 105:2025 screen on the 32 physical supports (the 44 shear-wall mesh points stay "
    "shell nodes), not engineering acceptance. Stresses in MPa, tension positive, on the uncracked gross "
    "section: wall and floor shells at the element corners (membrane N/t and faces N/t +/- 6M/t^2), frames P/A "
    "plus bending at the four section corners of each end, piers as gross sections at every floor cut. "
    "gravity_full is 1.0D + 1.0L (full gravity, not the NBC Table 5-1 seismic weight). ESM and MRSM columns "
    "are envelopes over the section 3.6 combinations (D + lambda L +/- E and 0.9D +/- E with +/-5 % "
    "eccentricity); MRSM values are CQC component envelopes, not concurrent. eq_change is the largest "
    "earthquake-only stress; change_from_gravity compares the envelope with full gravity. A node jump is the "
    "largest difference between the adjacent element corner values at that node (full gravity and the "
    "concurrent ESM combinations): high values mark stress concentrations such as opening corners and also "
    "depend on the mesh. No P-Delta, cracking or reinforcement. The Annex A section 5.3 check uses the "
    "gross-section extreme compression of the pier cut.")

SUMMARY_COLUMNS = ("export", "identity", "eq_basis", "mass_X", "mass_Y", "wall_gravity_min_mpa", "wall_env_min_mpa",
                   "wall_env_max_mpa", "wall_eq_change_max_mpa", "floor_eq_change_max_mpa",
                   "column_eq_change_max_mpa", "beam_eq_change_max_mpa", "brace_eq_change_max_mpa",
                   "elements_compression_to_tension", "pier_cuts_boundary_required", "pier_cuts_in_tension",
                   "top_node", "top_node_eq_change_mpa", "status")
ELEMENT_COLUMNS = ("export", "family", "kind", "object", "tag", "section", "storey", "x_m", "y_m", "z_m",
                   "gravity_min", "gravity_max", "esm_min", "esm_max", "mrsm_min", "mrsm_max", "eq_change",
                   "gravity_shear", "eq_shear", "reversal")
NODE_COLUMNS = ("export", "family", "node", "storey", "x_m", "y_m", "z_m", "gravity_min", "gravity_max", "env_min",
                "env_max", "eq_change", "eq_shear", "change_from_gravity", "jump_gravity", "jump_eq")
HOT_COLUMNS = ("export", "metric", "rank", "family", "item", "storey", "x_m", "y_m", "z_m", "value_mpa",
               "gravity_min", "env_min", "env_max", "eq_change")
PIER_COLUMNS = ("export", "pier", "level", "z_m", "fck_mpa", "trigger_mpa", "area_m2", "gravity_min_mpa",
                "gravity_max_mpa", "esm_min_mpa", "esm_max_mpa", "esm_eq_change_mpa", "esm_boundary_required",
                "esm_may_discontinue", "esm_tension", "mrsm_min_mpa", "mrsm_max_mpa", "mrsm_eq_change_mpa",
                "mrsm_boundary_required", "mrsm_may_discontinue", "mrsm_tension")
STOREY_COLUMNS = ("export", "group", "storey", "count", "gravity_min", "env_min", "env_max", "eq_change_max")
VARIANT_COLUMNS = ("baseline", "variant", "group", "matched", "only_baseline", "only_variant",
                   "max_abs_delta_eq_change", "max_abs_delta_gravity_min", "max_increase_eq_change",
                   "max_decrease_eq_change")
DELTA_COLUMNS = ("baseline", "variant", "metric", "rank", "group", "item", "storey", "x_m", "y_m", "z_m",
                 "baseline_mpa", "variant_mpa", "delta_mpa")
HOT_METRICS = ("eq_change", "change_from_gravity", "jump_gravity", "jump_eq")


def _name(run):
    return Path(run["export"]).name


def _group(family, kind):
    return {"wall": "WALL", "floor": "FLOOR"}.get(family, kind)


def _element_rows(run):
    levels = run["layout"]["levels_z"]
    rows = []
    for family in FAMILIES:
        m = run["elements"][family]
        for i, item in enumerate(run["layout"][family]):
            x, y, z = item["centre"]
            row = dict(export=_name(run), family=family, kind=item["kind"], object=item["object"], tag=item["tag"],
                       section=item["section"], storey=storey_of(z, levels), x_m=x, y_m=y, z_m=z)
            for k in ("gravity_min", "gravity_max", "esm_min", "esm_max", "mrsm_min", "mrsm_max", "eq_change",
                      "gravity_shear", "eq_shear"):
                row[k] = float(m[k][i]) if k in m else None
            env_min = min(v for v in (row["esm_min"], row["mrsm_min"]) if v is not None)
            env_max = max(v for v in (row["esm_max"], row["mrsm_max"]) if v is not None)
            row["reversal"] = classify(row["gravity_min"], row["gravity_max"], env_min, env_max)
            rows.append(row)
    return rows


def _node_rows(run):
    levels = run["layout"]["levels_z"]
    rows = []
    for family in ("wall", "floor"):
        m = run["nodes"][family]
        for i, item in enumerate(run["layout"][family + "_node"]):
            x, y, z = item["xyz"]
            row = dict(export=_name(run), family=family, node=item["node"], storey=storey_of(z, levels),
                       x_m=x, y_m=y, z_m=z)
            row.update({k: float(m[k][i]) for k in NODE_COLUMNS[7:]})
            rows.append(row)
    return rows


def _hot_rows(run, nodes, elements, top):
    rows = []
    for metric in HOT_METRICS:
        pool = [dict(r, family=r["family"] + " node", item=r["node"], value_mpa=r[metric]) for r in nodes]
        if metric in ("eq_change", "change_from_gravity"):
            for r in elements:
                if r["family"] == "frame":
                    env_min = min(v for v in (r["esm_min"], r["mrsm_min"]) if v is not None)
                    env_max = max(v for v in (r["esm_max"], r["mrsm_max"]) if v is not None)
                    value = (r["eq_change"] if metric == "eq_change" else
                             max(abs(env_min - r["gravity_min"]), abs(env_max - r["gravity_max"])))
                    pool.append(dict(r, family=r["kind"].lower(), item=f"{r['object']} (tag {r['tag']})",
                                     value_mpa=value, env_min=env_min, env_max=env_max))
        for family in sorted({p["family"] for p in pool}):
            chosen = sorted((p for p in pool if p["family"] == family), key=lambda p: -abs(p["value_mpa"]))[:top]
            for rank, p in enumerate(chosen, 1):
                rows.append(dict(export=_name(run), metric=metric, rank=rank, family=family, item=p["item"],
                                 storey=p["storey"], x_m=p["x_m"], y_m=p["y_m"], z_m=p["z_m"],
                                 value_mpa=p["value_mpa"], gravity_min=p.get("gravity_min"),
                                 env_min=p.get("env_min"), env_max=p.get("env_max"), eq_change=p.get("eq_change")))
    return rows


def _storey_rows(run, elements):
    out = {}
    for r in elements:
        key = (_group(r["family"], r["kind"]), r["storey"])
        env_min = min(v for v in (r["esm_min"], r["mrsm_min"]) if v is not None)
        env_max = max(v for v in (r["esm_max"], r["mrsm_max"]) if v is not None)
        s = out.setdefault(key, dict(export=_name(run), group=key[0], storey=key[1], count=0, gravity_min=np.inf,
                                     env_min=np.inf, env_max=-np.inf, eq_change_max=0.0))
        s["count"] += 1
        s["gravity_min"] = min(s["gravity_min"], r["gravity_min"])
        s["env_min"], s["env_max"] = min(s["env_min"], env_min), max(s["env_max"], env_max)
        s["eq_change_max"] = max(s["eq_change_max"], r["eq_change"])
    return [out[k] for k in sorted(out)]


def _summary(run, elements, nodes, piers):
    def peak(group, key, fn):
        values = [r[key] for r in elements if _group(r["family"], r["kind"]) == group and r[key] is not None]
        return fn(values) if values else None
    wall_env_min = min(min(v for v in (r["esm_min"], r["mrsm_min"]) if v is not None)
                       for r in elements if r["family"] == "wall")
    wall_env_max = max(max(v for v in (r["esm_max"], r["mrsm_max"]) if v is not None)
                       for r in elements if r["family"] == "wall")
    top = max(nodes, key=lambda r: r["eq_change"])
    modal = run["meta"].get("modal") or {}
    mass = modal.get("mass_percent", {})
    method = "mrsm" if any("mrsm_boundary_required" in p for p in piers) else "esm"
    return dict(export=_name(run), identity=run["identity"].get("label"), eq_basis=run["nodes"]["wall"]["eq_basis"],
                mass_X=mass.get("X"), mass_Y=mass.get("Y"),
                wall_gravity_min_mpa=peak("WALL", "gravity_min", min), wall_env_min_mpa=wall_env_min,
                wall_env_max_mpa=wall_env_max, wall_eq_change_max_mpa=peak("WALL", "eq_change", max),
                floor_eq_change_max_mpa=peak("FLOOR", "eq_change", max),
                column_eq_change_max_mpa=peak("COLUMN", "eq_change", max),
                beam_eq_change_max_mpa=peak("BEAM", "eq_change", max),
                brace_eq_change_max_mpa=peak("BRACE", "eq_change", max),
                elements_compression_to_tension=sum(r["reversal"] == "COMPRESSION_TO_TENSION" for r in elements),
                pier_cuts_boundary_required=sum(bool(p.get(f"{method}_boundary_required")) for p in piers),
                pier_cuts_in_tension=sum(bool(p.get(f"{method}_tension")) for p in piers),
                top_node=f"{top['family']} node {top['node']} storey {top['storey']}",
                top_node_eq_change_mpa=top["eq_change"], status=run["status"])


def _variant_rows(base, variant, comparison, top):
    levels = base["layout"]["levels_z"]
    summary, deltas = [], []
    for family, data in comparison["families"].items():
        is_node = family.endswith("_node")
        items = base["layout"][family]
        b_metrics = (base["nodes"][family[:-5]] if is_node else base["elements"][family])
        v_metrics = (variant["nodes"][family[:-5]] if is_node else variant["elements"][family])
        groups = {}
        for n, (i, j) in enumerate(data["pairs"]):
            item = items[i]
            group = (family.replace("_node", " node").upper() if is_node else _group(family, item["kind"]))
            groups.setdefault(group, []).append((n, i, j, item))
        only = comparison["unmatched"][family]
        for group, members in sorted(groups.items()):
            de = np.asarray([data["eq_change"][n] for n, *_ in members])
            dg = np.asarray([data["gravity_min"][n] for n, *_ in members])
            summary.append(dict(baseline=_name(base), variant=_name(variant), group=group, matched=len(members),
                                only_baseline=only[0], only_variant=only[1],
                                max_abs_delta_eq_change=float(abs(de).max()),
                                max_abs_delta_gravity_min=float(abs(dg).max()),
                                max_increase_eq_change=float(de.max()), max_decrease_eq_change=float(de.min())))
            for metric, values in (("eq_change", de), ("gravity_min", dg)):
                order = np.argsort(-abs(values))[:top]
                for rank, k in enumerate(order, 1):
                    n, i, j, item = members[k]
                    xyz = item["xyz"] if is_node else item["centre"]
                    deltas.append(dict(baseline=_name(base), variant=_name(variant), metric=metric, rank=rank,
                                       group=group, item=item["node"] if is_node else f"{item['object']} (tag {item['tag']})",
                                       storey=storey_of(xyz[2], levels), x_m=xyz[0], y_m=xyz[1], z_m=xyz[2],
                                       baseline_mpa=float(b_metrics[metric][i]),
                                       variant_mpa=float(v_metrics[metric][j]), delta_mpa=float(values[k])))
    return summary, deltas


def tables(result, top=50):
    """Flat rows for every output table. [REF docs/source/components/validation/stress_change_report.py.md]"""
    out = {k: [] for k in ("summary", "elements", "nodes", "hot", "piers", "storeys", "variants", "deltas")}
    for run in result["runs"]:
        elements, nodes = _element_rows(run), _node_rows(run)
        out["elements"] += elements
        out["nodes"] += nodes
        out["hot"] += _hot_rows(run, nodes, elements, top)
        out["piers"] += [dict(p, export=_name(run)) for p in run["piers"]]
        out["storeys"] += _storey_rows(run, elements)
        out["summary"].append(_summary(run, elements, nodes, run["piers"]))
    for base, variant, comparison in result.get("comparisons", []):
        summary, deltas = _variant_rows(base, variant, comparison, top)
        out["variants"] += summary
        out["deltas"] += deltas
    return out


# ----------------------------------------------------------------------------------------------- figures
def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def _height_figure(result, t, path):
    plt = _plt()
    fig, axes = plt.subplots(1, 4, figsize=(17, 6), dpi=150)
    styles = ("-", "--", ":", "-.")
    for n, run in enumerate(result["runs"]):
        ls = styles[n % len(styles)]
        rows = [r for r in t["storeys"] if r["export"] == _name(run)]
        for group in sorted({r["group"] for r in rows}):
            g = sorted((r for r in rows if r["group"] == group), key=lambda r: r["storey"])
            line, = axes[0].plot([r["eq_change_max"] for r in g], [r["storey"] for r in g], ls=ls, marker=".",
                                 label=f"{_name(run)} {group}")
            if group in ("WALL", "COLUMN"):
                axes[1].plot([r["gravity_min"] for r in g], [r["storey"] for r in g], ls=ls, color=line.get_color(),
                             label=f"{_name(run)} {group} full gravity")
                axes[1].plot([r["env_min"] for r in g], [r["storey"] for r in g], ls=ls, marker="x",
                             color=line.get_color(), label=f"{_name(run)} {group} NBC envelope")
        piers = [p for p in t["piers"] if p["export"] == _name(run)]
        method = "mrsm" if any(p.get("mrsm_min_mpa") is not None for p in piers) else "esm"
        # Distinct markers and sizes keep symmetric piers (identical curves) visible on top of each other.
        for j, pier in enumerate(sorted({p["pier"] for p in piers})):
            g = sorted((p for p in piers if p["pier"] == pier), key=lambda p: p["z_m"])
            style = dict(ls=ls, marker="osd^v"[j % 5], ms=7 - 1.5 * (j % 3), mfc="none")
            axes[2].plot([-p[f"{method}_min_mpa"] for p in g], [p["z_m"] for p in g],
                         label=f"{_name(run)} {pier} {method.upper()}", **style)
            axes[3].plot([p[f"{method}_max_mpa"] for p in g], [p["z_m"] for p in g],
                         label=f"{_name(run)} {pier}", **style)
    triggers = sorted({round(p["trigger_mpa"], 3) for p in t["piers"] if p.get("trigger_mpa")})
    for value in triggers:
        axes[2].axvline(value, color="red", ls="--", lw=0.8, label=f"Annex A 5.3: 0.2 fck = {value:g} MPa")
        axes[2].axvline(0.75 * value, color="orange", ls=":", lw=0.8, label=f"0.15 fck = {0.75 * value:g} MPa")
    axes[3].axvline(0.0, color="grey", lw=0.6)
    axes[0].set_xlabel("Largest earthquake-only stress change (MPa)")
    axes[1].set_xlabel("Most compressive stress (MPa)")
    axes[2].set_xlabel("Pier extreme compression, gross section (MPa)")
    axes[3].set_xlabel("Pier extreme tension, gross section (MPa)")
    for ax, label in zip(axes, ("Storey", "Storey", "Height (m)", "Height (m)")):
        ax.set_ylabel(label)
        ax.grid(alpha=0.3)
        if ax.get_legend_handles_labels()[0]:
            ax.legend(fontsize=5)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def wall_planes(run):
    """Group wall shells by plane: {(axis, offset): [element index]} with axis 'x' (plane x = const) or 'y'.

    [REF docs/source/components/validation/stress_change_report.py.md]
    """
    planes = {}
    coords = run["coords"]
    for i, item in enumerate(run["layout"]["wall"]):
        pts = np.asarray([coords[str(n)] for n in item["nodes"]])
        span = pts.max(axis=0) - pts.min(axis=0)
        axis = "x" if span[0] <= span[1] else "y"
        offset = round(float(pts[:, 0 if axis == "x" else 1].mean()), 2)
        planes.setdefault((axis, offset), []).append(i)
    return planes


def _wall_map(run, values, path, title, cmap="viridis", symmetric=False):
    plt = _plt()
    from matplotlib.collections import PolyCollection
    planes = wall_planes(run)
    keys = sorted(planes)
    cols = min(4, len(keys)) or 1
    rows = -(-len(keys) // cols) or 1
    fig, axes = plt.subplots(rows, cols, figsize=(4.2 * cols, 5.2 * rows), dpi=130, squeeze=False)
    vmax = float(np.nanmax(abs(values))) if len(values) else 1.0
    from matplotlib.colors import Normalize
    norm = Normalize(-vmax, vmax) if symmetric else Normalize(float(np.nanmin(values)), vmax)
    coords = run["coords"]
    collection = None
    for ax, key in zip(axes.flat, keys):
        h = 1 if key[0] == "x" else 0
        polys = [[(coords[str(n)][h], coords[str(n)][2]) for n in run["layout"]["wall"][i]["nodes"]]
                 for i in planes[key]]
        collection = PolyCollection(polys, array=np.asarray([values[i] for i in planes[key]]), cmap=cmap,
                                    edgecolors="none", norm=norm)
        ax.add_collection(collection)
        ax.autoscale_view()
        ax.set_title(f"wall plane {key[0]} = {key[1]} m", fontsize=8)
        ax.set_xlabel("y (m)" if key[0] == "x" else "x (m)", fontsize=7)
        ax.set_ylabel("z (m)", fontsize=7)
        ax.tick_params(labelsize=6)
    for ax in list(axes.flat)[len(keys):]:
        ax.axis("off")
    if collection is not None:
        fig.colorbar(collection, ax=axes.ravel().tolist(), shrink=0.6, label="MPa")
    fig.suptitle(title, fontsize=10)
    fig.savefig(path)
    plt.close(fig)


def _element_from_nodes(run, family, metric):
    """Element value as the mean of its corner nodes' values (smooth maps)."""
    index = {item["node"]: i for i, item in enumerate(run["layout"][family + "_node"])}
    values = run["nodes"][family][metric]
    return np.asarray([np.mean([values[index[n]] for n in item["nodes"]]) for item in run["layout"][family]])


def _plan_map(run, path, metric="eq_change"):
    plt = _plt()
    from matplotlib.collections import LineCollection, PolyCollection
    from matplotlib.colors import Normalize
    levels = run["layout"]["levels_z"]
    coords = run["coords"]
    floor_values = _element_from_nodes(run, "floor", metric) if run["layout"]["floor"] else np.zeros(0)
    frame_values = np.asarray(run["elements"]["frame"]["eq_change"])
    by_storey = {}
    for i, item in enumerate(run["layout"]["floor"]):
        # A floor slab closes the storey below it: the slab at the first floor level is storey 1.
        by_storey.setdefault(storey_of(item["centre"][2], levels), []).append(i)
    storeys = sorted(by_storey)
    if not storeys:
        return None
    worst = max(storeys, key=lambda s: max(floor_values[i] for i in by_storey[s]))
    chosen = sorted({storeys[0], worst, storeys[len(storeys) // 2], storeys[-1]})
    cols = 2 if len(chosen) > 1 else 1
    rows = -(-len(chosen) // cols)
    fig, axes = plt.subplots(rows, cols, figsize=(6.5 * cols, 4.2 * rows + 0.8), dpi=140, squeeze=False,
                             layout="constrained")
    floor_norm = Normalize(0, float(max(floor_values.max(), 1e-9)))
    # Scale the beams on beams only: brace stresses are an order of magnitude larger and would hide them.
    beam_values = [frame_values[i] for i, f in enumerate(run["layout"]["frame"]) if f["kind"] == "BEAM"]
    beam_norm = Normalize(0, float(max(max(beam_values, default=0.0), 1e-9)))
    pc = lc = None
    for ax, s in zip(axes.flat, chosen):
        polys = [[coords[str(n)][:2] for n in run["layout"]["floor"][i]["nodes"]] for i in by_storey[s]]
        pc = PolyCollection(polys, array=floor_values[by_storey[s]], cmap="viridis", norm=floor_norm,
                            edgecolors="none")
        ax.add_collection(pc)
        z = run["layout"]["floor"][by_storey[s][0]]["centre"][2]
        segs, vals = [], []
        for i, item in enumerate(run["layout"]["frame"]):
            a, b = (coords[str(n)] for n in item["nodes"])
            if item["kind"] == "BEAM" and abs(a[2] - z) < 0.05 and abs(b[2] - z) < 0.05:
                segs.append([a[:2], b[:2]])
                vals.append(frame_values[i])
        if segs:
            lc = LineCollection(segs, array=np.asarray(vals), cmap="plasma", norm=beam_norm, linewidths=1.8)
            ax.add_collection(lc)
        ax.autoscale_view()
        ax.set_aspect("equal")
        ax.set_xlabel("x (m)", fontsize=8)
        ax.set_ylabel("y (m)", fontsize=8)
        ax.set_title(f"floor at top of storey {s} (z {z:.1f} m)" + ("  [largest floor change]" if s == worst else ""),
                     fontsize=9)
    for ax in list(axes.flat)[len(chosen):]:
        ax.set_visible(False)
    # One shared scale per family, so the storeys can be compared directly.
    fig.colorbar(pc, ax=axes, shrink=0.8, label="floor slab eq change (MPa)")
    if lc is not None:
        fig.colorbar(lc, ax=axes, shrink=0.8, label="beam eq change (MPa)")
    fig.suptitle(f"{_name(run)}: earthquake-only stress change in the floors and beams (NBC envelope)", fontsize=10)
    fig.savefig(path)
    plt.close(fig)
    return path


# ----------------------------------------------------------------------------------------------- outputs
def publish(result, folder, top=50):
    """Write every output into folder. Returns the written paths.

    [REF docs/source/components/validation/stress_change_report.py.md]
    """
    from components.inputs.output_contract import atomic_json, write_table
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    t = tables(result, top)
    written = [atomic_json(folder / "Stress_Change.json",
                           dict(created_utc=datetime.now(UTC).isoformat(timespec="seconds"), read_first=READ_FIRST,
                                status=STATUS, summary=_jsonable(t["summary"]), variants=_jsonable(t["variants"]),
                                runs=[dict(export=r["export"], identity=r["identity"], meta=_jsonable(r["meta"]))
                                      for r in result["runs"]]))]
    for name, key, cols in (("Summary.csv", "summary", SUMMARY_COLUMNS), ("Element_Stresses.csv", "elements", ELEMENT_COLUMNS),
                            ("Node_Stresses.csv", "nodes", NODE_COLUMNS), ("Hot_Spots.csv", "hot", HOT_COLUMNS),
                            ("Pier_Edge_Stress.csv", "piers", PIER_COLUMNS), ("Storey_Profile.csv", "storeys", STOREY_COLUMNS),
                            ("Variant_Summary.csv", "variants", VARIANT_COLUMNS), ("Variant_Changes.csv", "deltas", DELTA_COLUMNS)):
        written.append(write_table(folder / name, _project(t[key], cols), columns=cols))
    figures = []
    height = folder / "Stress_Change_Height.png"
    _height_figure(result, t, height)
    figures.append(height)
    for run in result["runs"]:
        name = _name(run)
        for metric, title, cmap in (("eq_change", "earthquake-only stress change (NBC envelope)", "viridis"),
                                    ("jump_gravity", "jump between adjacent elements under full gravity", "magma")):
            path = folder / f"Stress_Change_Walls_{metric}_{name}.png"
            _wall_map(run, _element_from_nodes(run, "wall", metric), path, f"{name}: wall {title} (MPa)", cmap)
            figures.append(path)
        plan = _plan_map(run, folder / f"Stress_Change_Floors_{name}.png")
        if plan:
            figures.append(plan)
    for base, variant, comparison in result.get("comparisons", []):
        data = comparison["families"]["wall_node"]
        values = np.full(len(base["layout"]["wall_node"]), np.nan)
        for n, (i, _) in enumerate(data["pairs"]):
            values[i] = data["eq_change"][n]
        delta = dict(base, nodes=dict(base["nodes"], wall=dict(base["nodes"]["wall"], delta=np.nan_to_num(values))))
        path = folder / f"Stress_Change_Variant_{_name(variant)}_vs_{_name(base)}.png"
        _wall_map(delta, _element_from_nodes(delta, "wall", "delta"), path,
                  f"{_name(variant)} minus {_name(base)}: wall earthquake-only stress change (MPa)", "coolwarm",
                  symmetric=True)
        figures.append(path)
    written += figures
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        print("[45] openpyxl not installed: Excel workbook skipped (CSV files hold the same tables)")
    else:
        written.append(_workbook(result, t, folder))
    try:
        import docx  # noqa: F401
    except ImportError:
        print("[45] python-docx not installed: Word report skipped")
    else:
        written.append(_word(result, t, figures, folder))
    return [Path(p) for p in written]


def _workbook(result, t, folder):
    from openpyxl import Workbook
    from components.inputs.output_contract import style_workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Inputs"
    ws.append(["key", "value"])
    for run in result["runs"]:
        ws.append(["export", run["export"]])
        ws.append(["identity", json.dumps(_jsonable(run["identity"]))])
        ws.append(["site", json.dumps(_jsonable(run["meta"].get("site")))])
        ws.append(["full gravity factors", json.dumps(run["meta"].get("full_gravity_factors"))])
    for title, key, cols in (("Summary", "summary", SUMMARY_COLUMNS), ("Hot spots", "hot", HOT_COLUMNS),
                             ("Pier edge stress", "piers", PIER_COLUMNS), ("Storey profile", "storeys", STOREY_COLUMNS),
                             ("Variant summary", "variants", VARIANT_COLUMNS), ("Variant changes", "deltas", DELTA_COLUMNS),
                             ("Elements", "elements", ELEMENT_COLUMNS), ("Nodes", "nodes", NODE_COLUMNS)):
        sheet = wb.create_sheet(title)
        sheet.append(list(cols))
        for r in _project(t[key], cols):
            sheet.append([r[c] if not isinstance(r[c], (list, dict)) else json.dumps(r[c]) for c in cols])
    wb.create_sheet("Read first").append([READ_FIRST])
    style_workbook(wb).save(folder / "Stress_Change.xlsx")
    return folder / "Stress_Change.xlsx"


def _word(result, t, figures, folder):
    from docx import Document
    from docx.shared import Inches
    doc = Document()
    doc.add_heading("Stress change: full gravity, NBC combinations and variants", level=1)
    doc.add_paragraph(READ_FIRST)

    def table(rows, cols):
        tb = doc.add_table(rows=1, cols=len(cols))
        tb.style = "Light Grid Accent 1"
        for cell, head in zip(tb.rows[0].cells, cols):
            cell.text = head
        for r in rows:
            for cell, c in zip(tb.add_row().cells, cols):
                v = r.get(c)
                cell.text = f"{v:.4g}" if isinstance(v, float) else "" if v is None else str(v)
    doc.add_heading("Summary", level=2)
    table(t["summary"], ("export", "eq_basis", "wall_gravity_min_mpa", "wall_env_min_mpa", "wall_eq_change_max_mpa",
                         "column_eq_change_max_mpa", "elements_compression_to_tension",
                         "pier_cuts_boundary_required", "top_node"))
    if t["variants"]:
        doc.add_heading("Variants", level=2)
        table(t["variants"], ("baseline", "variant", "group", "matched", "max_increase_eq_change",
                              "max_decrease_eq_change", "max_abs_delta_gravity_min"))
    doc.add_heading("Highest earthquake stress change at nodes", level=2)
    table([r for r in t["hot"] if r["metric"] == "eq_change" and r["rank"] <= 5],
          ("export", "family", "rank", "item", "storey", "value_mpa", "gravity_min", "env_min", "env_max"))
    doc.add_heading("Largest jumps between adjacent elements (full gravity)", level=2)
    table([r for r in t["hot"] if r["metric"] == "jump_gravity" and r["rank"] <= 5],
          ("export", "family", "rank", "item", "storey", "x_m", "y_m", "z_m", "value_mpa"))
    for png in figures:
        doc.add_picture(str(png), width=Inches(6.5))
        doc.add_paragraph(png.name)
    doc.add_paragraph("Full tables: Stress_Change.xlsx and the CSV files. Method and limits: "
                      "docs/programs/STRESS_CHANGE.md.")
    doc.save(folder / "Stress_Change.docx")
    return folder / "Stress_Change.docx"
