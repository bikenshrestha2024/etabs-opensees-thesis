"""Storey drift and P-Delta effect of the signed equivalent-static combinations.

[REF docs/source/components/nbc105/esm_drift_pdelta.py.md]

Every signed ESM combination is solved twice on the same elastic building: once with first-order
geometry and once with P-Delta frames and geometrically nonlinear shells. The gravity-only solution
of the same geometry is subtracted, so the reported drift comes from the earthquake action alone.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from components.equivalent_static.calculation_and_gui import read_story_csv
from components.inputs.output_contract import atomic_json, write_table
from components.inputs.project_workbooks import require_source_state
from components.model.analysis_basis import IS16700_INITIAL_PDELTA_FACTORS
from components.model.assembly import build_complete_model
from components.model.damper_hosts import hosts_for_case
from components.model.support_case_contract import require_runtime_support_case, solver_reaction_support_tags
from components.nbc105.clause_05_dynamic_characteristics import drift_limit_ratio
from components.nbc105.clause_06_equivalent_static import esm_deflection_factor
from components.nbc105.linear_combination_schedule import build_schedule
from components.nbc105.linear_foundation_combinations import (
    _STATIC_TAG, AXES, _clean_state, _esm_basis, _floor_geometry, _reactions, _resultant, _signed_response_terms,
    _site_inputs, _vectors,
)
from components.nonlinear_time_history.source_model_handoff import (
    source_file_fingerprints, stage_existing_model_sources,
)
from components.ui.opensees_studio_case import load_case

RESULT = "ESM_Drift_and_PDelta.json"
TABLE = "ESM_Drift_and_PDelta.csv"
# ASCE/SEI 7 §12.8.7 allows P-Delta to be left out below this coefficient. NBC 105:2025 prints no such
# limit, so the value only labels the result.
THETA_REFERENCE = 0.10
TOLERANCE_KN = 1e-3


def stability_coefficient(gravity_kN, elastic_drift_m, storey_shear_kN, height_m):
    """Return theta = P*delta/(V*h) with the elastic storey drift.

    [REF ASCE/SEI 7 §12.8.7 as a comparison label; docs/source/components/nbc105/esm_drift_pdelta.py.md]
    """
    if height_m <= 0 or abs(storey_shear_kN) < 1e-9:
        raise ValueError("Storey height and storey shear must be nonzero.")
    return abs(gravity_kN * elastic_drift_m / (storey_shear_kN * height_m))


def edge_drifts(displacements, corners, heights):
    """Signed X and Y storey drift ratios at the corners of each floor.

    ``displacements`` holds (ux, uy, rz) at each master from the lowest floor up. ``corners`` holds the
    corner offsets from that master. Both floors of a storey are read at the upper floor's corner.

    [REF docs/source/components/nbc105/esm_drift_pdelta.py.md]
    """
    u = np.asarray(displacements, dtype=float)
    below = np.vstack([np.zeros(3), u[:-1]])
    out = np.empty((len(u), 2, len(corners[0]["x"])))
    for i, corner in enumerate(corners):
        for level, sign in ((u[i], 1.0), (below[i], -1.0)):
            x, y = (corner["x"], corner["y"]) if sign > 0 else (corner["x_below"], corner["y_below"])
            part = np.array([level[0] - level[2] * y, level[1] + level[2] * x])
            out[i] = part if sign > 0 else out[i] - part
        out[i] /= heights[i]
    return out


def _corners(payload, groups):
    rows = []
    for i, group in enumerate(groups):
        xy = np.array([payload["nodes"][str(n)][:2] for n in group["slave_node_tags"]])
        (x0, y0), (x1, y1) = xy.min(axis=0), xy.max(axis=0)
        x, y = np.array([x0, x1, x1, x0]), np.array([y0, y0, y1, y1])
        here = group["master_xyz"]
        below = groups[i - 1]["master_xyz"] if i else here
        rows.append(dict(x=x - here[0], y=y - here[1], x_below=x - below[0], y_below=y - below[1]))
    return rows


def _solve(ops, supports, coords, loads, masters, *, pdelta):
    _clean_state(ops)
    ops.timeSeries("Linear", _STATIC_TAG)
    ops.pattern("Plain", _STATIC_TAG, _STATIC_TAG)
    for node, vector in loads.items():
        ops.load(node, *vector)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    if pdelta:
        ops.test("NormUnbalance", TOLERANCE_KN, 30)
        ops.algorithm("Newton")
    else:
        ops.algorithm("Linear")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    if ops.analyze(1):
        raise RuntimeError("The P-Delta solve did not converge." if pdelta else "The first-order solve failed.")
    applied = _resultant(np.asarray(list(loads.values())), np.asarray([coords[n] for n in loads]))
    restored = _resultant(_reactions(ops, supports), np.asarray([coords[n] for n in supports]))
    # Forces must balance in both geometries. Moments include P*u in the deformed shape, so they are
    # compared only between the two solutions.
    if not np.allclose(applied[:3], -restored[:3], rtol=1e-6, atol=max(.05, 50 * TOLERANCE_KN)):
        raise RuntimeError(f"Support forces do not balance the load: {(applied + restored)[:3].tolist()}")
    return np.array([[ops.nodeDisp(n, d) for d in (1, 2, 6)] for n in masters]), -restored


def _add(target, source, factor=1.0):
    for node, vector in source.items():
        target.setdefault(node, np.zeros(6))
        target[node] = target[node] + factor * vector
    return target


def evaluate(rows, solutions, *, groups, corners, gravity_above, base_z, r_mu, limit_state):
    """Turn solved combinations into one row per storey and direction plus a summary.

    [REF NBC105-2025 §§5.5.3, 5.6, 6.5 Table 6-1, printed pp. 37, 39 and docs/source/components/nbc105/esm_drift_pdelta.py.md]
    """
    levels = np.array([g["master_xyz"][2] for g in groups])
    heights = np.diff(levels, prepend=base_z)
    limit, kd = drift_limit_ratio(limit_state), esm_deflection_factor(len(groups))
    amplifier = kd * (r_mu if limit_state == "ULS" else 1.0)
    table = []
    for row in rows:
        first, second = (solutions[row["case"], geometry] for geometry in ("FIRST_ORDER", "P_DELTA"))
        drift1, drift2 = (edge_drifts(s["u"], corners, heights) for s in (first, second))
        for direction, axis in enumerate(AXES):
            if not row[f"E{axis.lower()}_factor"]:
                continue
            for i, group in enumerate(groups):
                corner = int(np.argmax(abs(drift2[i, direction])))
                d1, d2 = float(abs(drift1[i, direction]).max()), float(abs(drift2[i, direction, corner]))
                shear = float(second["shear"][i][direction])
                table.append(dict(
                    case=row["case"], axis=axis, storey=i + 1, height_m=float(levels[i] - base_z),
                    master_first_mm=float(first["u"][i, direction]) * 1000,
                    master_pdelta_mm=float(second["u"][i, direction]) * 1000,
                    master_rz_rad=float(second["u"][i, 2]),
                    base_overturning_abs_kNm=float(second["overturning"][axis]),
                    elastic_drift_first_order=d1, elastic_drift_pdelta=d2, pdelta_ratio=d2 / d1 if d1 else math.nan,
                    design_drift=d2 * amplifier, limit=limit, use=d2 * amplifier / limit,
                    storey_gravity_kN=float(gravity_above[row["case"]][i]), storey_shear_kN=shear,
                    theta=stability_coefficient(gravity_above[row["case"]][i], d2 * heights[i], shear, heights[i]),
                    screen="BELOW_LIMIT" if d2 * amplifier <= limit else "ABOVE_LIMIT"))
    summary = {}
    for axis in AXES:
        own = [r for r in table if r["axis"] == axis]
        if own:
            worst, theta = max(own, key=lambda r: r["design_drift"]), max(own, key=lambda r: r["theta"])
            summary[axis] = dict(
                design_drift=worst["design_drift"], limit=limit, storey=worst["storey"], case=worst["case"],
                screen=worst["screen"], pdelta_ratio_at_worst_storey=worst["pdelta_ratio"],
                theta_max=theta["theta"], theta_storey=theta["storey"],
                theta_note="ABOVE_0.10_REFERENCE" if theta["theta"] > THETA_REFERENCE else "BELOW_0.10_REFERENCE",
                overturning_ratio_max=max(solutions[r["case"], "P_DELTA"]["overturning"][axis] /
                                          solutions[r["case"], "FIRST_ORDER"]["overturning"][axis]
                                          for r in rows if r[f"E{axis.lower()}_factor"]))
    return table, summary, dict(kd=kd, amplifier=amplifier, r_mu=r_mu)


def initial_rows(patterns):
    """IS 16700:2023 §7.2(d) factors with NBC earthquake action for a separate sensitivity.

    [REF IS 16700:2023 §7.2(d), components/model/analysis_basis.py IS16700_INITIAL_PDELTA_FACTORS]
    """
    basis = IS16700_INITIAL_PDELTA_FACTORS
    lateral = basis["EL_or_WL"]
    factors = {"DEAD": basis["DL"], "STORAGE_LIVE": basis["IL"],
               "OTHER_LIVE": basis["IL"], "ROOF_LIVE": basis["IL"]}
    if "DEAD" not in patterns.values() or set(patterns.values()) - factors.keys():
        raise ValueError("Review dead and imposed load categories for the IS initial combination.")
    gravity = {name: factors[category] for name, category in patterns.items()}
    return [dict(case=f"IS_INITIAL_{axis}_{sign}_{ecc}", load_pattern_factors=gravity,
                 Ex_factor=value if axis == "X" else 0, Ey_factor=value if axis == "Y" else 0,
                 X_eccentricity=ecc if axis == "X" else "", Y_eccentricity=ecc if axis == "Y" else "")
            for axis in AXES for sign, value in (("POS", lateral), ("NEG", -lateral)) for ecc in ("Eminus", "Eplus")]


def checked_initial_rows(item, payload, config, *, static=None):
    """Verify all eight signed §7.2(d) cases. [REF docs/source/components/nbc105/esm_drift_pdelta.py.md]"""
    from components.nbc105.linear_combination_schedule import _patterns

    expected = initial_rows(_patterns(payload["unfactored_patterns"], config, {}))
    if item["limit_state"] != "ULS" or item["combinations"] != expected:
        raise ValueError("Check IS 16700 §7.2(d) dead, imposed, earthquake and eccentricity factors.")
    if static is not None:
        if static["site"] != item["site"]:
            raise ValueError("Initial and ULS ESM site inputs differ.")
        for axis in AXES:
            for key in ("base_shear_kN", "adopted_s"):
                if not math.isclose(static["esm_axes"][axis][key], item["esm_axes"][axis][key], rel_tol=1e-6):
                    raise ValueError(f"Initial and ULS ESM {axis} {key} differ.")
    return expected


def run(source, output, *, state="ULS", site=None, is_initial=False):
    """Solve every signed ESM combination in both geometries and save the drift table.

    [REF NBC105-2025 §§3.6, 5.5.3, 5.6, 6, printed pp. 19–21, 37–39 and docs/source/components/nbc105/esm_drift_pdelta.py.md]
    """
    import openseespy.opensees as ops

    case, state = load_case(source), str(state).strip().upper()
    require_source_state(case.root, state)
    out = Path(output)
    out.mkdir(parents=True, exist_ok=True)
    fingerprint = source_file_fingerprints(case.root)
    hosts = hosts_for_case(case)
    site_values, wall = _site_inputs(case, state, site)
    stories = read_story_csv(case.root / "NBC105_ESM_Story_Weights_Assembled_V118.csv")
    rows = [r for r in build_schedule(case.payload, json.loads(case.config_path.read_bytes()), method="ESM",
                                      state=state, zoning=site_values["Z"])
            if r["status"] == "REQUIRES_RESPONSE_BASIS"]
    if not rows:
        raise ValueError("No signed ESM combination is ready. Open Cases & combinations and resolve its notes.")
    if is_initial:
        from components.nbc105.linear_combination_schedule import _patterns
        if state != "ULS" or any(r["system"] != "parallel" for r in rows):
            raise ValueError("This separate sensitivity requires ULS and an orthogonal layout.")
        rows = initial_rows(_patterns(case.payload["unfactored_patterns"], json.loads(case.config_path.read_bytes()), {}))
    groups = sorted(case.payload["diaphragms"], key=lambda g: g["master_xyz"][2])
    masters = [int(g["master_tag"]) for g in groups]
    levels, base_z = [g["master_xyz"][2] for g in groups], case.payload["base_z_m"]
    coords = {int(n): v for n, v in case.payload["nodes"].items()}
    coords.update({int(g["master_tag"]): g["master_xyz"] for g in groups})
    gravity = {r["case"]: _vectors(case.payload, r["load_pattern_factors"]) for r in rows}
    below = np.array([base_z, *levels[:-1]])
    gravity_above = {name: [sum(-v[2] for n, v in loads.items() if coords[n][2] > z + 1e-6) for z in below]
                     for name, loads in gravity.items()}
    widths, corners = _floor_geometry(case.payload, groups), _corners(case.payload, groups)
    environment = dict(OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE", OPENSEES_SUPPORT_CASE="PHYSICAL_32",
                       OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED", OPENSEES_GRAVITY_GUI_MODE="")
    before = {key: os.environ.get(key) for key in environment}
    solutions, esm, axes = {}, None, None
    try:
        with TemporaryDirectory(prefix="nbc-pdelta-") as tmp:
            local = Path(tmp) / "model"
            stage_existing_model_sources(case.root, local, expected_fingerprints=fingerprint)
            os.environ.update(environment)
            for geometry in ("FIRST_ORDER", "P_DELTA"):
                built = build_complete_model(local, mode="elastic", preload=False, limit_state=state,
                                             first_order=geometry == "FIRST_ORDER", damper_hosts=hosts)
                require_runtime_support_case("PHYSICAL_32", built)
                supports = sorted(solver_reaction_support_tags(built, "PHYSICAL_32"))
                if esm is None:
                    basis, axes = _esm_basis(ops, supports, coords, stories, widths, site_values, wall, state)
                    esm = {key: value[1] for key, value in basis.items()}
                if geometry == "FIRST_ORDER":
                    # The bare first-order building is linear, so one solve per earthquake case is enough.
                    unit = {key: _solve(ops, supports, coords, loads, masters, pdelta=False)
                            for key, loads in esm.items()}
                bare = {}
                for row in rows:
                    key = tuple(sorted(row["load_pattern_factors"].items()))
                    if geometry == "P_DELTA" and key not in bare:
                        bare[key] = _solve(ops, supports, coords, gravity[row["case"]], masters, pdelta=True)
                    lateral = {}
                    for axis, factor, ecc in _signed_response_terms(row):
                        _add(lateral, esm[axis, ecc], factor)
                    if geometry == "FIRST_ORDER":
                        terms = [(factor, unit[axis, ecc]) for axis, factor, ecc in _signed_response_terms(row)]
                        u, reaction = (sum(factor * part[i] for factor, part in terms) for i in (0, 1))
                    else:
                        total = _add({n: v.copy() for n, v in gravity[row["case"]].items()}, lateral)
                        u, reaction = _solve(ops, supports, coords, total, masters, pdelta=True)
                        u, reaction = u - bare[key][0], reaction - bare[key][1]
                    storey = np.array([sum((lateral.get(n, np.zeros(6))[:2] for n in masters[i:]), np.zeros(2))
                                       for i in range(len(masters))])
                    solutions[row["case"], geometry] = dict(
                        u=u, shear=storey, overturning=dict(X=abs(reaction[4]), Y=abs(reaction[3])))
                    print(f"[{geometry}] {row['case']} ready.", flush=True)
    finally:
        ops.wipe()
        for key, value in before.items():
            os.environ.pop(key, None) if value is None else os.environ.__setitem__(key, value)
    if source_file_fingerprints(case.root) != fingerprint:
        raise ValueError("The selected export changed while the drift check was running.")
    table, summary, factors = evaluate(rows, solutions, groups=groups, corners=corners, gravity_above=gravity_above,
                                       base_z=base_z, r_mu=site_values["rmu"], limit_state=state)
    if is_initial:
        # Keep factored elastic response out of the NBC design drift envelope.
        for item in table:
            for field in ("design_drift", "use", "limit", "screen"):
                del item[field]
        peaks = {axis: max((r for r in table if r["axis"] == axis), key=lambda r: r["elastic_drift_pdelta"])
                 for axis in AXES}
        result = dict(scope="IS 16700:2023 7.2(d) sensitivity using NBC ULS static E, no wind or IS spectrum",
                      model_sha256=case.model_sha256, config_sha256=case.config_sha256, limit_state=state,
                      site=site_values, esm_axes=axes, combinations=rows, summary=peaks,
                      theta_reference="Elastic P*drift/V only. No IS 7.3.10 assessment.", design_acceptance="NOT_VERIFIED")
        write_table(out / "Initial.csv", table, columns=tuple(table[0]))
        atomic_json(out / "Initial.json", result)
        for axis, row in peaks.items():
            print(f"[RESULT] Initial sensitivity {axis} at storey {row['storey']} P-Delta x{row['pdelta_ratio']:.4f}")
        return result
    write_table(out / TABLE, table, columns=tuple(table[0]))
    result = dict(limit_state=state, model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                  site=site_values, esm_axes=axes, factors=factors, damper_hosts_left_out=hosts, combinations=len(rows), summary=summary,
                  theta_reference="ASCE/SEI 7 §12.8.7 label. NBC 105:2025 prints no coefficient limit.",
                  design_acceptance="NOT_VERIFIED")
    atomic_json(out / RESULT, result)
    for axis, row in summary.items():
        print(f"[DRIFT] {state} {axis}: {100 * row['design_drift']:.3f}% of {100 * row['limit']:.2f}% at Storey "
              f"{row['storey']} · P-Delta x{row['pdelta_ratio_at_worst_storey']:.3f} · theta {row['theta_max']:.3f}",
              flush=True)
    return result


def main(argv=None):
    """Command line entry. [REF docs/source/components/nbc105/esm_drift_pdelta.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("export")
    parser.add_argument("output")
    parser.add_argument("--state", choices=("ULS", "SLS"), default="ULS")
    parser.add_argument("--site", type=Path, help="JSON with soil, Z, I, rmu, omegau, omegas and optional wall areas")
    parser.add_argument("--is-initial", action="store_true", help="Separate IS 16700 7.2(d) sensitivity with NBC ULS E")
    opts = parser.parse_args(argv)
    run(opts.export, opts.output, state=opts.state, is_initial=opts.is_initial,
        site=json.loads(opts.site.read_text(encoding="utf-8")) if opts.site else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
