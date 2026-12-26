"""Review R90 line-beam forces without publishing over shell or history runs.

[REF docs/source/components/nbc105/r90_beam_review.py.md; docs/validation/R90_FIXED_SECTIONS.md]
"""

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np

from components.model.run_all_checks import study_wall_areas
from components.nbc105.annex_a_rc_detailing import rc_wall_shear_design
from components.nbc105.linear_combination_schedule import FOUNDATION_RECEIPT
from components.shared.file_hashing import sha256_file


def initial_pdelta(path):
    """Eight signed IS 16700 §7.2(d) cases on 25 floors using the R90 ULS earthquake.

    [REF docs/source/components/nbc105/r90_beam_review.py.md]
    """
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r["case"].startswith("IS_INITIAL")]
    expected = {
        (axis, factor, ecc, level)
        for axis in "XY"
        for factor in (-1.5, 1.5)
        for ecc in (-1, 1)
        for level in range(1, 26)
    }
    seen = set()
    peak = 0.0
    for row in rows:
        ratio = float(row["ratio"])
        if (
            (float(row["D"]), float(row["L"])) != (1.2, 0.5)
            or not math.isfinite(ratio)
            or ratio <= 0
        ):
            raise ValueError("Invalid IS initial factors or drift ratio")
        peak = max(peak, ratio)
        seen.add((row["axis"], float(row["E"]), int(row["ecc"]), int(row["storey"])))
    if seen != expected or len(rows) != len(expected):
        raise ValueError("Missing or repeated IS initial case")
    return peak


def verified_cases(case, batch, tables, *, plate=False, member_directory="matched"):
    """Keep first-order member actions separate from second-order drift and initial IS cases.

    [REF docs/source/components/nbc105/r90_beam_review.py.md]
    """
    from components.model.linear_domain import verified_script
    from components.model.outrigger_storey_sweep import SYSTEM

    name = case.root.name
    config = json.loads(case.config_path.read_bytes())
    aw = study_wall_areas(config)
    script = verified_script(case)
    if not script or (not plate and script.parent != batch.parent):
        raise ValueError(f"{name} needs a matching TBI export")
    domain = batch / name
    if plate:
        from components.nbc105.p25 import checked_plan
        specfile = domain / "Plate.json"
        spec = checked_plan(case, specfile)
        domain /= "analysis"
    data = json.loads((domain / "complete.json").read_bytes())
    inputs = data["inputs"]
    if plate and inputs.get("boundary_trial") != spec.get("boundary_trial"):
        raise ValueError("Mixed reference stiffness and boundary quantity results")
    if (
        data["layout"] != name
        or data["model_sha256"] != case.model_sha256
        or data["stage"] != "all"
        or inputs["aw"] != [aw["X"], aw["Y"]]
        or inputs["weights_sha256"]
        != sha256_file(case.root / "NBC105_ESM_Story_Weights_Assembled_V118.csv")
        or not math.isclose(data["gravity_kN"], inputs["fullWeight"], abs_tol=0.005)
    ):
        raise ValueError(f"{name} stale gravity, ledger or wall area")
    amplification = initial_pdelta(domain / "uls_static.csv")
    cases = {}
    for state in ("ULS", "SLS"):
        run = data[state.lower()]
        pair = None
        for method in ("ESM", "MRSM"):
            folder = batch / member_directory / f"{name}_{state}" / method
            receipt = json.loads((folder / FOUNDATION_RECEIPT).read_bytes())
            if receipt.get("interaction"):
                raise ValueError("Stiffness sensitivities cannot replace baseline results")
            if plate:
                info = receipt["plate"]
                if (info["spec_sha256"] != sha256_file(specfile)
                    or info["mm"] != 25 or info["plate_count"] != 3400
                    or abs(info["gravity_delta_kN"] - spec["full_added_kN"]) > 1e-6
                    or not math.isclose(info["W_kN"],sum(inputs["weights"]), abs_tol=.005)):
                    raise ValueError("Unmatched member analysis or mass")
            elif receipt.get("plate"):
                raise ValueError("Unexpected plated member solution")
            if (
                receipt["method"] != method
                or receipt.get("coupling_beam_basis", receipt.get("coupling_basis"))
                != "TBI"
                or receipt["limit_state"] != state
                or receipt["wall"]["aw_candidate_m2"] != aw
                or receipt["story_weight_sha256"] != inputs["weights_sha256"]
                or receipt["model_sha256"] != case.model_sha256
                or receipt["config_sha256"] != case.config_sha256
                or any(
                    receipt["site"][k] != SYSTEM[k]
                    for k in ("soil", "Z", "I", "rmu", "omegau", "omegas")
                )
                or len(set(receipt["physical_supports"])) != 32
                or receipt["wall_sections"] != 475
                or receipt["esm_member_direct_recheck_max_residual"] > 0.005
                or receipt["esm_direct_recheck_max_residual"] > 0.005
            ):
                raise ValueError(
                    f"Mixed beam inputs or unresolved force residual in {folder}"
                )
            basis = {
                k: receipt[k]
                for k in (
                    "site",
                    "wall",
                    "physical_supports",
                    "esm_axes",
                    "source_sha256",
                    "stiffness_basis",
                )
            }
            if pair is not None and basis != pair:
                raise ValueError(f"{name} mixed ESM and MRSM receipts")
            pair = basis
            for axis in "XY":
                if not math.isclose(
                    receipt["esm_axes"][axis]["base_shear_kN"],
                    run["reference"][axis]["esm_kN"],
                    abs_tol=0.005,
                ):
                    raise ValueError(f"{name} inconsistent ESM reference in {folder}")
            paths = {p.name: p for p in folder.iterdir() if p.is_dir()}
            if (
                len(paths) != (8 if state == "SLS" else 16 + int(method == "ESM"))
                or cases.keys() & paths.keys()
            ):
                raise ValueError(f"Missing or repeated load cases in {folder}")
            cases.update(paths)
        modal = receipt["modal"]
        if modal["modes_recovered"] != 40 or min(modal["mass_percent"].values()) < 90:
            raise ValueError(f"{name} insufficient modes or mass")
        if set(run["mrsm"]) != {
            a + "_" + e for a in "XY" for e in ("E0", "Eminus", "Eplus")
        }:
            raise ValueError(f"{name} missing MRSM eccentricities")
        for key, result in run["mrsm"].items():
            with np.load(domain / f"{state.lower()}_{key}_elements.npz") as block:
                tags, sizes = block["tags"], block["sizes"]
                mask = (tags > 9000000) & (tags <= 9000300)
                if (
                    not np.array_equal(np.sort(tags[mask]), np.arange(9000001, 9000301))
                    or not (sizes[mask] == 12).all()
                    or sizes.sum() != block["global_end_forces"].size
                    or not np.isfinite(block["global_end_forces"]).all()
                ):
                    raise ValueError(f"{name} incomplete beam recorders")
            if not 90 <= result["mass_pct"] <= 100.001:
                raise ValueError(f"{name} missing modal mass")
            if key.endswith("E0"):
                continue
            axis = key[0]
            target = run["reference"][axis]["esm_kN"]
            member = modal["cases"][key]
            for raw, scaled, factor in (
                (result["raw_kN"], result["scaled_kN"], result["scale"]),
                (
                    member["unscaled_base_shear_kN"],
                    member["scaled_base_shear_kN"],
                    member["force_scale"],
                ),
            ):
                if (
                    raw <= 0
                    or not math.isclose(scaled, max(target, raw), abs_tol=0.005)
                    or not math.isclose(raw * factor, scaled, abs_tol=0.005)
                ):
                    raise ValueError(f"{name} inconsistent scaling for {key}")
            tables["Response"].append(
                {
                    "layout": name,
                    "state": state,
                    "direction": key,
                    "Aw_m2": aw[axis],
                    "gravity_kN": data["gravity_kN"],
                    "seismic_kN": sum(inputs["weights"]),
                    "ESM_kN": target,
                    "MRSM_raw_kN": result["raw_kN"],
                    "force_scale": result["scale"],
                    "scaled_kN": result["scaled_kN"],
                    "member_raw_kN": member["unscaled_base_shear_kN"],
                    "member_scale": member["force_scale"],
                    "member_scaled_kN": member["scaled_base_shear_kN"],
                    "mass_pct": result["mass_pct"],
                    "ESM_pct": 100 * run["peak"]["ESM_" + axis],
                    "MRSM_pct": 100 * result["drift"],
                    "initial_IS_pct": 100 * run["peak"]["IS_" + axis]
                    if state == "ULS"
                    else "",
                    "initial_IS_peak_ratio": amplification if state == "ULS" else "",
                    "ESM_drift_ok": run["esm_drift_ok"],
                    "MRSM_drift_ok": run["mrsm_drift_ok"],
                }
            )
    return cases


def pier_shear(name, actions, design, *, excluded_mm=0, include_sls=False):
    """Check both faces and all pier rows without taking credit for extra steel above the cap.

    [REF NBC 105:2025 Annex A §§5.1–5.2, printed pp. 76–77]
    """
    from components.nbc105.rc_section_design import bar_area

    for pier in design["walls"]:
        indices = [
            i
            for i, w in enumerate(actions.walls)
            if w["kind"] == "PIER" and w["member"] == pier["pier"]
        ]
        length, thickness = pier["length_mm"], pier["thickness_mm"] - excluded_mm
        diameter, spacing = pier["horizontal_bars"]
        provided = 2 * bar_area(diameter)
        states = ("ULS", "SLS") if include_sls else ("ULS",)
        for method, state in [("Gravity", "ULS"), *((m, s) for m in ("ESM", "MRSM") for s in states)]:
            ids = [
                i
                for i, v in enumerate(actions.names)
                if v == "ULS_GRAVITY"
                and method == "Gravity"
                or v.startswith(f"{method}_{state}_")
            ]
            values = np.abs(actions.wall_g[ids][:, indices][..., 1]) + np.abs(
                actions.wall_e[ids][:, indices][..., 1]
            )
            i, j, k = np.unravel_index(values.argmax(), values.shape)
            v = float(values[i, j, k])
            check = rc_wall_shear_design(
                thickness_mm=thickness,
                wall_length_mm=length,
                fck_mpa=pier["fck_MPa"],
                fy_mpa=design["steel_fy_MPa"],
                vertical_ratio=pier["vertical_steel_mm2"] / (length * thickness),
                horizontal_spacing_mm=spacing,
                factored_shear_kn=v,
                rectangular=True,
            )
            required = check["required_horizontal_mm2"]
            fits = diameter <= thickness / 10 and spacing <= min(
                length / 5, 3 * thickness, 450
            )
            status = (
                "SECTION REVIEW"
                if required is None
                else "CHECKED"
                if fits and provided >= required
                else "STEEL REVIEW"
            )
            yield {
                "layout": name,
                "member": pier["pier"],
                "method": method,
                "case": actions.names[ids[i]],
                "cut": ("BOTTOM", "TOP")[k],
                "z_low_m": actions.walls[indices[j]]["z_low_m"],
                "V_kN": v,
                "tau_MPa": check["shear_stress_mpa"],
                "limit_MPa": check["maximum_shear_strength_mpa"],
                "concrete_MPa": check["concrete_shear_strength_mpa"],
                "diameter_mm": diameter,
                "spacing_mm": spacing,
                "provided_mm2": provided,
                "required_mm2": required,
                "result": status,
            }


def plan(root):
    """Fresh serial jobs for the same queue and stop button in all three GUIs.

    [REF docs/source/components/nbc105/r90_beam_review.py.md]
    """
    from datetime import datetime, timezone

    from components.model.linear_domain import verified_script
    from components.model.outrigger_storey_sweep import SYSTEM
    from components.ui.opensees_studio_case import load_case

    jobs = []
    for i in range(7):
        name = f"M{i}"
        case = load_case(root / name)
        script = verified_script(case)
        if not script or not case.can_launch_analyses:
            raise ValueError(f"Write reviewed beam scripts for {name} first")
        aw = study_wall_areas(json.loads(case.config_path.read_bytes()))
        if not aw:
            raise ValueError(f"{name} missing wall areas")
        if i == 0:
            batch = script.parent / datetime.now(timezone.utc).strftime(
                "BeamChecks_%Y%m%d_%H%M%S_%f"
            )
            site = {k: SYSTEM[k] for k in ("soil", "Z", "I", "rmu", "omegau", "omegas")}
            site.update(aw_x_m2=aw["X"], aw_y_m2=aw["Y"])
        if script.parent != batch.parent or [aw["X"], aw["Y"]] != [
            site["aw_x_m2"],
            site["aw_y_m2"],
        ]:
            raise ValueError(
                "Mixed script export or wall areas. Rebuild all seven layouts."
            )
        jobs.append(
            (
                name + "-all",
                [
                    "-c",
                    "import sys,runpy; runpy.run_path(sys.argv[1])['run_standalone']('all',output=sys.argv[2])",
                    str(script),
                    str(batch / name),
                ],
            )
        )
        for state in ("ULS", "SLS"):
            jobs.append(
                (
                    name + "-" + state,
                    [
                        "-m",
                        "components.nbc105.linear_foundation_combinations",
                        str(case.root),
                        str(batch / "matched" / f"{name}_{state}"),
                        "--line-beams",
                        "--modes",
                        "40",
                        "--state",
                        state,
                        "--site",
                        str(batch / "site.json"),
                    ],
                )
            )
        jobs.append(
            (
                name + "-compress",
                [
                    "-c",
                    ("from components.shared.disk_space import compress; import sys; "
                    "[compress(p) for p in sys.argv[1:]]"),
                    str(batch / name),
                    str(batch / "matched" / (name + "_ULS")),
                    str(batch / "matched" / (name + "_SLS")),
                ],
            )
        )
    jobs.append(
        ("Member-review", ["-m", "components.nbc105.r90_beam_review", str(batch)])
    )
    batch.mkdir()
    (batch / "site.json").write_text(json.dumps(site), encoding="utf8")
    return batch, jobs


def main():
    """Check one finished batch and save its tables. [REF docs/source/components/nbc105/r90_beam_review.py.md]"""
    from components.nbc105.r90_checks import common_review

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    args = parser.parse_args()
    batch = args.batch.resolve()
    root = batch.parents[2]
    from time import time_ns

    output = (
        root / "REPORTS" / "ALL_LAYOUTS" / "Beam_review" / f"{batch.name}_{time_ns()}"
    )
    common_review(root, output, beam_batch=batch)
    from components.shared.disk_space import compress

    compress(output)


if __name__ == "__main__":
    main()
