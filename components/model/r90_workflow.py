"""Check the retained R90 layouts and bind linear evidence to history input.
[REF docs/validation/R90_HISTORY_LINKS.md]
"""

import csv
import json
import math
from pathlib import Path

from components.sections import retained_fvd
from components.shared.file_hashing import sha256_file

SITE = ("soil", "Z", "I", "rmu", "omegau", "omegas")


def require(value, message):
    """Stop with this message when a check fails. [REF docs/validation/R90_HISTORY_LINKS.md]"""
    if not value:
        raise ValueError("R90 workflow: " + message)


def rows(path):
    """Rows of a CSV file. [REF docs/validation/R90_HISTORY_LINKS.md]"""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def same(a, b):
    """Two numbers agree within rounding. [REF docs/validation/R90_HISTORY_LINKS.md]"""
    return math.isclose(float(a), float(b), rel_tol=1e-8, abs_tol=1e-8)


def check_spectrum(esm, spectrum, model, config, state, modal=None):
    """Verify §7.5 force scaling independently from displacements and record amplitudes.
    [REF NBC 105:2025 §§7.3–7.5 and 8.1, pp.40–43]
    """
    require(
        esm["model_sha256"] == model
        and esm["config_sha256"] == config
        and esm["limit_state"] == state,
        "foreign static result",
    )
    require(
        set(spectrum) == {a + "_" + e for a in "XY" for e in ("E0", "Eplus", "Eminus")},
        "six MRSM results required",
    )
    if modal is not None:
        require(
            modal["model_sha256"] == model
            and modal["model_config_sha256"] == config
            and modal["limit_state"] == state,
            "foreign modal result",
        )
    results = {}
    for key, case in spectrum.items():
        axis = key[0]
        static = esm["esm_axes"][axis]
        require(
            case["model_sha256"] == model
            and case["limit_state"] == state
            and case["axis"] == axis,
            "foreign MRSM result",
        )
        require(
            case["support_case"] == "PHYSICAL_32"
            and case["gravity_profile"] == "SEISMIC_SOURCE"
            and case["seismic_mass_policy"] == "SOURCE_DISTRIBUTED",
            "support or mass policy",
        )
        require(
            90 <= float(case["mass_participation_percent"]) <= 100.001,
            "modal participation below 90%",
        )
        if modal is not None:
            require(
                case["modal_numeric_sha256"] == modal["modal_numeric_sha256"],
                "MRSM mode set differs",
            )
        ref = case["spectrum_basis"]
        site = dict(
            zip(
                SITE,
                [ref[k] for k in ("soil", "Z", "I", "R_mu", "Omega_u", "Omega_s")],
                strict=True,
            )
        )
        require(
            all(site[k] == esm["site"][k] for k in SITE), "spectrum site factors differ"
        )
        weight = static["seismic_weight_kN"]
        period = static["adopted_s"]
        shear = static["base_shear_kN"]
        raw = case["unscaled_modal_base_shear_kN"]
        require(
            all(math.isfinite(x) and x > 0 for x in (weight, period, shear, raw)),
            "invalid seismic demand",
        )
        require(
            same(ref["esm_reference_period_s"], period)
            and same(ref["esm_reference_weight_kN"], weight)
            and same(ref["esm_reference_design_cd"] * weight, shear)
            and same(case["reference_ESM_base_shear_kN"], shear),
            "inconsistent ESM reference",
        )
        scale = max(1.0, shear / raw)
        require(
            same(case["force_scale"], scale)
            and same(case["scaled_modal_base_shear_kN"], scale * raw)
            and same(case["displacement_scale_from_7_5"], 1),
            "force or displacement scaling",
        )
        results[key] = {
            "period_s": period,
            "weight_kN": weight,
            "esm_kN": shear,
            "mrsm_raw_kN": raw,
            "force_factor": scale,
            "scaled_kN": scale * raw,
            "displacement_factor": 1.0,
            "mass_pct": case["mass_participation_percent"],
        }
    return results


def linear_reference(case, state, static=None, spectrum=None):
    """Read an explicit run pair or the latest matching reviewed pair, never mix them.
    [REF docs/validation/R90_HISTORY_LINKS.md]
    """
    from components.model.headless_stage_runs import damping_modes
    from components.ui.opensees_studio_runs import matched_linear_review

    require((static is None) == (spectrum is None), "need both ESM and MRSM paths")
    if static is None:
        page = matched_linear_review(case)
        require(page, "rebuild the linear review for this layout")
        own = [
            v
            for v in rows(page.with_name("Sources.csv"))
            if v["layout"] == case.root.name and v["state"] == state
        ]
        require(
            len(own) == 2
            and {v["axis"] for v in own} == set("XY")
            and len({(q["ESM"], q["MRSM"], q["modal"]) for q in own}) == 1,
            "missing axis or mixed source runs",
        )
        static, spectrum, modal = [Path(own[0][k]) for k in ("ESM", "MRSM", "modal")]
    else:
        static, spectrum = Path(static), Path(spectrum)
        modal = (
            spectrum.parent
            / "Modal_Reference"
            / state
            / "SEISMIC_SOURCE"
            / "NBC105_Modal_V111.json"
        )
    paths = {"ESM": static, "MRSM": spectrum, "modal": modal}
    require(
        all(
            file.resolve().is_relative_to(case.root.resolve()) and file.is_file()
            for file in paths.values()
        ),
        "missing or foreign source files",
    )
    esm, mrsm, modes = [json.loads(q.read_bytes()) for q in paths.values()]
    scale = check_spectrum(
        esm, mrsm, case.model_sha256, case.config_sha256, state, modes
    )
    return {
        "layout": case.root.name,
        "model": case.model_sha256,
        "config": case.config_sha256,
        "state": state,
        "site": {k: esm["site"][k] for k in SITE},
        "damping_modes": damping_modes(modes),
        "scaling": scale,
        "sha256": {k: sha256_file(v) for k, v in paths.items()},
        "record_scale_policy": "Linked accelerograms, no MRSM force multiplier",
    }


def assignments(case, selection):
    """Check active steel independently from the omitted damper host placeholders.
    [REF docs/validation/R90_HISTORY_LINKS.md]
    """
    from components.model.damper_hosts import hosts_for_case
    from components.model.outrigger_layout import PRESETS
    from components.nonlinear_time_history.damped_outrigger import select_devices
    from components.ui.opensees_studio_inputs import _linked_motions, linked_gui_pairs
    from components.ui.studio_device_workflow import _receipt

    name = case.root.name
    belt, cap, damped = PRESETS[name]
    spec = json.loads(case.config_path.read_bytes())["outrigger_layout"]
    require(
        spec["variant"] == name
        and spec["storeys"] == ([] if name == "M0" else [13])
        and spec["belt_storeys"] == ([13] if belt else [])
        and (spec["belt"], spec["cap"], spec["damped"]) == (belt, cap, damped),
        "layout switches",
    )
    hosts = set(hosts_for_case(case))
    braces = [v for v in case.payload["frames"] if v["category"] == "BRACE"]
    active = [v for v in braces if str(v["object"]) not in hosts]
    require(
        len(active) == int(selection["braces"])
        and len(braces) == len(active) + len(hosts)
        and all(
            v["properties"]["section"] == "350*350*16 SHS ribs 90*14" for v in active
        ),
        "active steel",
    )
    devices = (
        select_devices(case, json.loads(_receipt(case).read_bytes())) if damped else []
    )
    require(
        len(devices) == int(selection["legs"])
        and {str(q["source_frame"]) for q in devices} == hosts,
        "FVD hosts",
    )
    for q in devices:
        require(
            all(same(q["parameters"][k], selection[k]) for k in ("Cd", "K", "alpha")),
            "FVD sizing",
        )
        require(
            all(str(q[k]) in case.payload["nodes"] for k in ("node_i", "node_j")),
            "missing FVD pin",
        )
    direct = _linked_motions(case)
    pairs = linked_gui_pairs(case)
    components = {
        (v["event"].replace(" ", "-"), v["component"]): v["source_sha256"]
        for v in direct
    }
    require(
        len(pairs) == len({q["pair_id"] for q in pairs}) == 8
        and len(components) == len(direct) == 16
        and all(
            q[a + "_sha256"] == components.get((q["pair_id"], b))
            for q in pairs
            for a, b in zip("xy", "AB")
        ),
        "ground motion pair mismatch",
    )
    return {
        "layout": name,
        "steel": len(active),
        "legs": len(devices),
        "belt": belt,
        "cap": cap,
        "pairs": len(pairs),
        "events": list(dict.fromkeys(v["event"] for v in direct)),
    }


def retained_history(case, state, static=None, spectrum=None):
    """The other section trials remain disabled. [REF docs/validation/R90_HISTORY_LINKS.md]"""
    selection = retained_fvd.selection(case)
    require(selection, "unverified section trial")
    return dict(
        **linear_reference(case, state, static, spectrum),
        assignments=assignments(case, selection),
    )


def mesh_counts(case, steel):
    """Nodes and elements that the linear domain of a layout must hold, with its coupling beams as they are modelled now.

    [REF docs/source/components/model/lintel_beam_hinge.py.md]
    """
    from components.model.elastic_wall_edges import plan_for_model
    from components.model.lintel_beam_hinge import coupling_beam_parts
    from components.nonlinear_time_history.wall_steel_plates import wall_parts

    settings = json.loads(case.config_path.read_text(encoding="utf-8"))
    count = dict(nodes=11272, elements=15550 + steel, frames=3750 + steel, shells=10600, connectors=1200)
    plan = settings.get("elastic_wall_edge_plan")
    plan = plan_for_model(plan, case.payload, settings["outrigger_layout"]) if plan else None
    plates = sum(map(len, wall_parts(case.payload, plan).values()))
    count["elements"] += plates
    count["shells"] += plates
    parts = coupling_beam_parts(case.payload, settings)
    if parts:
        panels = sum(str(v["object"]) in parts["plan"] for v in case.payload["shells"])
        ties = sum(e["category"] == "LINTEL_JAMB_SHEAR_TIE" for e in parts["elements"])
        count["nodes"] += len(parts["nodes"])
        count["elements"] += len(parts["elements"]) - panels
        count["frames"] += len(parts["elements"]) - ties
        count["shells"] -= panels
        count["connectors"] += ties
    return count


def audit(root):
    """Reconcile saved reports and actual assignment receipts. [REF docs/validation/R90_HISTORY_LINKS.md]"""
    from components.ui.opensees_studio_case import load_case
    from components.ui.opensees_studio_runs import matched_linear_review

    mesh = max((root / "OpenSees_mesh").glob("*/Domains.csv"))
    domains = {q["layout"]: q for q in rows(mesh)}
    output = []
    records = []
    for i in range(7):
        name = f"M{i}"
        case = load_case(root / name)
        sel = retained_fvd.selection(case)
        require(sel and case.can_launch_analyses, "case incomplete")
        ass = assignments(case, sel)
        m = domains[name]
        require(
            m["model"] == sel["model"]
            and m["config"] == sel["config"]
            and int(m["omitted_hosts"]) == ass["legs"]
            and int(m["supports"]) == 32
            and all(int(m[k]) == v for k, v in mesh_counts(case, ass["steel"]).items()),
            "mesh mismatch",
        )
        review = matched_linear_review(case)
        require(review, f"no matching linear review for {name}")
        base = review.parent

        def own(table, base=base, name=name):
            return [q for q in rows(base / (table + ".csv")) if q["layout"] == name]

        (gravity,) = own("Gravity")
        g = json.loads(Path(gravity["file"]).read_bytes())
        require(
            Path(gravity["file"]).resolve().is_relative_to(case.root.resolve())
            and g["ok"]
            and g["support_count"] == 32
            and g["profile"] == "GRAVITY_1.0D_1.0L"
            and abs(g["global_vertical_residual_kN"]) < 0.001
            and same(g["global_vertical_residual_kN"], gravity["residual_kN"])
            and abs(g["total_vertical_reaction_kN"] - g["applied_downward_load_kN"])
            < 0.001
            and same(g["applied_downward_load_kN"], gravity["load_kN"]),
            "gravity imbalance",
        )
        initial = own("Initial")
        require(
            {q["axis"] for q in initial} == set("XY")
            and len(initial) == 2
            and len({q["file"] for q in initial}) == 1,
            "missing initial P-Delta",
        )
        pre = json.loads(Path(initial[0]["file"]).read_bytes())
        combos = pre["combinations"]
        require(
            len(combos) == 8
            and pre["model_sha256"] == sel["model"]
            and pre["config_sha256"] == sel["config"]
            and {v["case"] for v in combos}
            == {
                f"IS_INITIAL_{a}_{sign}_{ecc}"
                for a in "XY"
                for sign in ["NEG", "POS"]
                for ecc in ["Eplus", "Eminus"]
            }
            and all(
                v["load_pattern_factors"]
                == {
                    "Floor Finish": 1.2,
                    "Live": 0.5,
                    "Partition": 1.2,
                    "Self Weight": 1.2,
                    "Wall": 1.2,
                }
                and all(
                    v["E" + a.lower() + "_factor"]
                    == (
                        (1.5 if "_POS_" in v["case"] else -1.5)
                        if "_" + a + "_" in v["case"]
                        else 0
                    )
                    for a in "XY"
                )
                for v in combos
            ),
            "initial combination mismatch",
        )
        cases = [q for q in own("Combinations") if q["status"] == "SOLVER_OUTPUT"]
        require(
            len(cases) == len({v["case"] for v in cases}) == 49
            and all(
                Path(v["file"]).is_file()
                and Path(v["file"]).resolve().is_relative_to(case.root.resolve())
                for v in cases
            )
            and any(v["case"] == "ULS_GRAVITY" for v in cases)
            and all(
                sum(v["case"].startswith(method + "_" + state + "_") for v in cases)
                == count
                for method in ("ESM", "MRSM")
                for state, count in (("ULS", 16), ("SLS", 8))
            ),
            "missing combinations",
        )
        require(
            len(own("Braces")) == ass["steel"] and len(own("Devices")) == ass["legs"],
            "member register mismatch",
        )
        records.append(
            {
                "layout": name,
                "gravity_kN": gravity["load_kN"],
                "residual_kN": gravity["residual_kN"],
                "supports": 32,
                "nodes": m["nodes"],
                "elements": m["elements"],
                "steel": ass["steel"],
                "legs": ass["legs"],
                "Cd": sel["Cd"],
                "belt13": ass["belt"],
                "cap25": ass["cap"],
                "pairs": ass["pairs"],
                "initial_cases": len(combos),
                "design_combinations": 49,
            }
        )
        for state in ("ULS", "SLS"):
            ref = linear_reference(case, state)
            for key, data in ref["scaling"].items():
                output.append(dict(layout=name, state=state, case=key, **data))
        print(name, ass["steel"], ass["legs"], flush=True)
    return records, output


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    assignments_table, scales = audit(args.root.resolve())
    args.output.mkdir(parents=True, exist_ok=False)
    for name, table in (("Assigned", assignments_table), ("Scaling", scales)):
        with (args.output / (name + ".csv")).open(
            "x", encoding="utf-8", newline=""
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=table[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(table)
