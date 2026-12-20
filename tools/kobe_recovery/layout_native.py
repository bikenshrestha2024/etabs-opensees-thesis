"""One fresh full Kobe research history on a verified shared-node layout.
[REF layout_native.py.md] Use a dedicated process in the private One_Metre directory.
"""

import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path
from unittest.mock import patch

# Import the reviewed adapters before the pinned runtime changes the Python path.
from . import layout_native_build as builder
from . import layout_native_record as records
from . import layout_steps as steps
from . import m6_direct_trial as direct
from . import m6_fitted_kobe as base
from . import m6_fitted_sections as sections
from . import m6_shared_modal as modal
from . import m6_substep_plan as substep
from .m6_shared_modal import require

LAYOUTS = (*modal.FITTED_LAYOUTS, "M6")
AXES = ("XY", "YX")
LINKS = {
    layout: (40 if layout == "M6" else 20 if layout in ("M2", "M4") else 0)
    for layout in LAYOUTS
}


def location(root, layout, axis):
    require(layout in LAYOUTS and axis in AXES, "Unknown Kobe case")
    return (root / "Cube" if layout == "M6" else root / "Layouts" / layout) / axis


def check_scope(data, layout, axis, pair, model):
    require(
        data["layout"] == layout
        and data["orientation"] == axis
        and data["header_attachment"] == "SHARED_NODES"
        and data["motion"] == pair
        and data["model_sha256"] == model
        and data["grid_m"] == [1.0, 1.0, 0.8]
        and (
            data["wall_panels"],
            data["boundary_panels"],
            data["slab_panels"],
            data["shear_hinges"],
        )
        == (4250, 3000, 14800, 100)
        and len(data["physical_supports"]) == len(set(data["physical_supports"])) == 32
        and len(data["active_fvd_tags"])
        == len(set(data["active_fvd_tags"]))
        == LINKS[layout],
        "Different fitted layout, devices or assembly",
    )


def wall_inventory(panels):
    return Counter(
        (
            p["source_wall"],
            p["confined_peak_mpa"],
            p["confined_peak_strain"],
            p["covered_panel_width_fraction"],
            p["effective_core_depth_m"],
        )
        for p in panels.values()
    )


def verify_sections(out, model, evidence):
    src = direct.read(direct.DEST / "XY" / sections.audit.GENERIC)
    actual = direct.read(out / sections.audit.GENERIC)
    require(
        actual == {**src, "serialized_model_sha256": model},
        "Changed base material assignment",
    )
    original = direct.read(direct.DEST / "XY" / sections.audit.PANELS)[
        "panel_assignments"
    ]
    panels = direct.read(out / sections.audit.PANELS)["panel_assignments"]
    cards = {(v["target_mpa"], v["target_strain"]): v["args_kPa"] for v in evidence}
    require(
        len(panels) == 3000
        and wall_inventory(panels) == wall_inventory(original)
        and all(
            p["matrix"] == sections.LAW
            and list(p["parameters_kPa"])
            == list(cards[(p["confined_peak_mpa"], p["confined_peak_strain"])])
            for p in panels.values()
        ),
        "Changed boundary material or assignment",
    )


def prepare(h, proof, layout, axis, m6_demand, props):
    require(layout in LAYOUTS and axis in AXES, "Unknown analysis")
    if layout == "M6":
        return proof["model_sha256"], m6_demand
    case = builder.edge_case(h, layout)
    pair, _, n = builder.kobe_motion(h, case, layout, axis)
    require(n == 4094 and pair == proof["motion"], "Unexpected registered record")
    rows = [
        r["properties"] for r in case.payload["shells"] if r["category"] == "SHEAR WALL"
    ]
    require(
        len(rows) == 4650 and all(r == props for r in rows),
        "Changed source wall properties",
    )
    plan, _, _ = builder.device_plan(h, case, layout)
    require(len(plan["links"]) == LINKS[layout], "Wrong native link count")
    return case.model_sha256, modal.verify_inputs(Path.cwd(), layout)


def check_all():
    h, proof, demand = direct.load_runtime(Path.cwd())
    checked = {}
    for axis in AXES:
        props, _, coupons = sections.preflight(h, axis, proof)
        require(
            len(coupons) == 16 and coupons[0]["target_mpa"] == 36,
            "Unexpected wall cards",
        )
        for layout in LAYOUTS:
            model, path = prepare(h, proof, layout, axis, demand, props)
            checked[layout + axis] = {
                "motion": proof["motion"],
                "physical_supports": proof["physical_supports"],
                "model_sha256": model,
                "demand_sha256": direct.digest(path),
                "links": LINKS[layout],
            }
    return checked


def free_wall_nodes(ops):
    """Exclude both ends of every multipoint constraint and all fixed nodes."""
    nodes = set()
    for element in ops.getEleTags():
        if ops.eleType(element) in (
            "ShellMITC4",
            "ElasticTimoshenkoBeam3d",
            "ZeroLength",
        ):
            nodes.update(ops.eleNodes(element))
    for excluded in (ops.getFixedNodes, ops.getConstrainedNodes, ops.getRetainedNodes):
        nodes.difference_update(excluded())
    require(nodes, "Missing unrestrained wall stations")
    return tuple(sorted(nodes))


def reaction_peaks(ops, nodes):
    """Read the committed dynamic reaction vector assembled by LayoutHistory.record."""
    maxima = [(0.0, nodes[0], 1, 0.0), (0.0, nodes[0], 4, 0.0)]
    for node in nodes:
        values = ops.nodeReaction(node)
        require(
            len(values) == 6 and all(map(math.isfinite, values)),
            "Invalid wall reaction",
        )
        for i, v in enumerate(values):
            if abs(v) > maxima[i // 3][0]:
                maxima[i // 3] = (abs(v), node, i + 1, v)
    return (*maxima[0][1:], *maxima[1][1:])


def audit_history(history, folder):
    class CheckedHistory(history):
        def record(self, ops, time_s, **kwargs):
            row = super().record(ops, time_s, **kwargs)
            if time_s == 0.0:
                self.wall_nodes = free_wall_nodes(ops)
                return row
            require(abs(time_s - ops.getTime()) < 1e-9, "Wrong reaction clock")
            peaks = reaction_peaks(ops, self.wall_nodes)
            log = folder / "Wall_Balance.csv"
            fresh = not log.exists()
            with log.open("x" if fresh else "a", newline="") as stream:
                writer = csv.writer(stream)
                if fresh:
                    writer.writerow(
                        [
                            "time_s",
                            "free_nodes",
                            "node_F",
                            "dof_F",
                            "signed_force_kN",
                            "node_M",
                            "dof_M",
                            "signed_moment_kNm",
                        ]
                    )
                writer.writerow([time_s, len(self.wall_nodes), *peaks])
            if max(abs(peaks[2]), abs(peaks[5])) > base.RHS:
                raise ValueError(
                    f"Committed dynamic wall balance needs review at {time_s} s. See Wall_Balance.csv."
                )
            return row

    return CheckedHistory


def verify_wall_balance(folder, p):
    """Verify one bounded peak pair per committed positive step, including retries."""
    trial = direct.read(folder / "Trial.json")
    require(
        isinstance(trial, dict)
        and trial.get("free_wall_reaction_component_limit") == base.RHS,
        "Missing or changed wall reaction guard",
    )
    count, prior, nodes = 0, 0.0, None
    try:
        with (
            (folder / "Wall_Balance.csv").open(newline="") as wall,
            (folder / "Committed_Iterations.csv").open(newline="") as iterations,
        ):
            rows = zip(csv.DictReader(wall), csv.DictReader(iterations), strict=True)
            for row, step in rows:
                t = float(row["time_s"])
                size = int(row["free_nodes"])
                require(
                    prior < t == float(step["time_s"])
                    and size > 0
                    and (nodes is None or size == nodes)
                    and int(row["node_F"]) > 0
                    and int(row["node_M"]) > 0
                    and 1 <= int(row["dof_F"]) <= 3
                    and 4 <= int(row["dof_M"]) <= 6
                    and abs(float(row["signed_force_kN"])) <= base.RHS
                    and abs(float(row["signed_moment_kNm"])) <= base.RHS,
                    f"Invalid wall reaction evidence at {t} s",
                )
                prior, nodes = t, size
                count += 1
    except (KeyError, TypeError, csv.Error) as error:
        raise ValueError("Malformed wall reaction history") from error
    require(
        count > 0
        and count + 1 == p["accepted_states"]
        and abs(prior - p["accepted_s"]) < 1e-9,
        "Incomplete wall reaction history",
    )


def worker(layout, axis, *, preflight=False, expected=None):
    import psutil

    here = Path.cwd().resolve()
    h, proof, original = direct.load_runtime(here)
    props, materials, evidence = sections.preflight(h, axis, proof)
    model, demand = prepare(h, proof, layout, axis, original, props)
    if expected is not None:
        require(
            list(expected) == [model, direct.digest(demand)],
            "Original batch inputs changed",
        )
    folder = location(here / base.ROOT, layout, axis)
    if preflight:
        folder = here / base.ROOT / "NativePreflight" / layout / axis
    require(
        folder.resolve() == folder
        and not folder.exists()
        and not folder.is_symlink()
        and direct.alongside_ready(
            psutil.virtual_memory().available / 2**30,
            direct.commit_gib(),
            direct.storage_gib(),
        ),
        "Occupied case, redirected path, or insufficient memory or disk",
    )
    trial = {
        "scope": layout,
        "trial_type": "FITTED_WALL_RESEARCH",
        "assignment": sections.REFERENCE_CARD,
        "model_sha256": model,
        "demand_sha256": direct.digest(demand),
        "basis": "M45 cube, assumed 36 MPa cylinder. Research only.",
        "cylinder_factor": 0.8,
        "wall_concrete": materials["wall_concrete"],
        "coupons": evidence,
        "test": base.DUAL,
        "tolerance": base.DISP,
        "mixed_rhs_limit": base.RHS,
        "algorithm": "ModifiedNewton",
        "free_wall_reaction_component_limit": base.RHS,
        "max_iterations": steps.CAP,
        "max_depth": steps.DEPTH,
        "dt_s": base.DT,
        "policy": "paired halves after two splits, selective quarters after two matching failed halves",
        "source": {
            **base.digest_sources(),
            **{
                Path(p).name: direct.digest(Path(p))
                for p in (
                    __file__,
                    builder.__file__,
                    records.__file__,
                    steps.__file__,
                    modal.__file__,
                    substep.__file__,
                )
            },
        },
        "software": h.ops.version(),
    }
    recorder = (
        direct.direct_recorder(h, trial)
        if layout == "M6"
        else records.recorder(h, trial)
    )
    d = h.driver
    save = d.atomic_json
    state = {}

    def checked(out, orientation, **kwargs):
        require(
            out == folder
            and orientation == axis
            and direct.digest(demand) == trial["demand_sha256"],
            "Case changed",
        )
        save(out / "Trial.json", trial)
        with sections.fitted(h, props, materials, evidence):
            result = (
                h.build(out, orientation, edge=True, **kwargs)
                if layout == "M6"
                else builder.build(h, out, orientation, **kwargs)
            )
        scope = result[7]
        require(
            scope["input_sha256"] == trial["demand_sha256"], "Changed staged demand"
        )
        if layout == "M6":
            direct.same_model(scope, proof, axis)
        check_scope(scope, layout, axis, proof["motion"], model)
        verify_sections(out, model, evidence)
        require(
            set(scope["physical_supports"]) == set(proof["physical_supports"])
            and len(result[6]["wall_mesh_points"]) == 23,
            "Changed base transfer",
        )
        scope.update(
            wall_control=trial["trial_type"],
            wall_card_sha256=trial["assignment"],
            staged_assignment_sha256=direct.digest(out / sections.audit.GENERIC),
            fitted_trial_sha256=direct.digest(out / "Trial.json"),
            recovery_policy=trial["policy"],
        )
        state["controller"] = steps.Controller(
            h, attempts, plan, scope["active_fvd_tags"], rejections
        )
        return result

    def integrate(ops, dt, **kwargs):
        return state["controller"](ops, dt, **kwargs)

    def persist(file, data, **kwargs):
        if file.name == "Progress.json":
            if data.get("status") == "DYNAMIC":
                base.check_equilibrium(data["gauge"], base.RHS)
            if data.get("status") == "FULL SOLVER COMPLETE":
                require(
                    state["controller"].step == 4094
                    and data["full_record"]
                    and math.isclose(
                        data["accepted_s"], direct.TARGET, rel_tol=0, abs_tol=1e-9
                    ),
                    "Incomplete native record",
                )
                try:
                    verify_wall_balance(folder, data)
                except (OSError, ValueError) as error:
                    data.update(status="FAILED", full_record=False, failure=str(error))
        return save(file, data, **kwargs)

    parent = folder.parent
    parent.mkdir(exist_ok=True, parents=True)
    with (
        (parent / f"{axis}_attempts.csv").open("x", newline="") as attempts,
        (parent / f"{axis}_dual.csv").open("x", newline="") as rejections,
        (parent / f"{axis}_steps.csv").open("x", newline="") as plan,
        patch.object(d, "_advance_nonlinear_interval", integrate),
        patch.object(d.rec, "kobe_step_targets", direct.targets),
        patch.object(
            d.rec, "LayoutHistory", audit_history(d.rec.LayoutHistory, folder)
        ),
        patch.object(d, "atomic_json", persist),
    ):
        d.run(
            folder,
            axis,
            target=direct.TARGET,
            preflight=preflight,
            gauge_start_s=0.0,
            layout=layout,
            layout_demand=demand,
            builder=checked,
            gravity_check=h.gravity_check,
            recorder_type=recorder,
        )
    expected_status = "NATIVE PREFLIGHT PASSED" if preflight else "FULL SOLVER COMPLETE"
    require(
        direct.read(folder / "Progress.json")["status"] == expected_status,
        "Incomplete solver history",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", choices=LAYOUTS, nargs="?")
    parser.add_argument("axis", choices=AXES, nargs="?")
    parser.add_argument("--check-all", action="store_true")
    parser.add_argument("--expected", nargs=2, metavar=("MODEL", "DEMAND"))
    parser.add_argument("--preflight", action="store_true")
    args = parser.parse_args()
    if args.check_all:
        require(
            not (args.layout or args.axis or args.preflight or args.expected),
            "Only check all inputs",
        )
        print("KOBE_INPUTS=" + json.dumps(check_all()), flush=True)
    elif args.layout and args.axis:
        worker(args.layout, args.axis, preflight=args.preflight, expected=args.expected)
    else:
        parser.error("Specify layout and orientation or --check-all")
