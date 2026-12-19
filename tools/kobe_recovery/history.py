"""One fresh 40.94 s M0–M6 Kobe orientation. Keep all native checks and input histories."""

import csv
import math
import sys
from functools import partial
from pathlib import Path
from modal import (
    COUNTS,
    BOOK,
    base,
    checked,
    edge_case,
    directory,
    driver,
    ops,
    RD,
    source_file_fingerprints,
)
from paths import OUT, REPO
from Build_Regular import PROJECT_PRIMARY_32, atomic_json, digest, read
import numpy as np
from Regular_M0_History import remap, gravity_check, GridRecorder as ReferenceRecorder
from collections import defaultdict
from components.nonlinear_time_history.taylor_native_research import (
    _trial_motion,
    _trial_inputs,
)
from Run_M6_Graded_Kobe_Diagnostic import (
    confined,
    layered,
    _build_trial_domain,
    _rc_coupling_inputs,
    _attach_devices,
    MAP_FILE,
)


def shared_advance(ops, dt, **kwargs):
    """Allow two additional bisections of full 10 ms increments after rejection."""
    if abs(dt - 0.01) < 1e-10:
        kwargs["max_depth"] = 7
    return kobe_advance(ops, dt, **kwargs)


def kobe_advance(ops, dt, **kwargs):
    """Use the tested opt-in only in this process, at a full recorded interval."""
    state = kwargs["diagnostics"]
    state["bisect_after_line_search"] = abs(dt - 0.01) < 1.0e-10
    return native_advance(ops, dt, **kwargs)


native_advance = driver._advance_nonlinear_interval


def reversal_scope(layout, home, shared, peak, *, fallback=False):
    """Identify this control and its unchanged input tree before assembly."""
    from components.nonlinear_time_history.runner_and_gui import (
        M6_REVERSAL_ARGS,
        M6_REVERSAL_METHOD,
    )

    source = "PeakPair" if peak else "SharedPair"
    if (
        layout != "M6"
        or not shared
        or home != OUT.parent / "M6_Edge_Kobe" / "Load_Path" / source
    ):
        raise ValueError("M6 reversal control requires its shared-node input tree")
    scope = {
        "diagnostic_only": True,
        "input_study": source,
        "primary_algorithm": M6_REVERSAL_METHOD,
        "primary_algorithm_args": list(M6_REVERSAL_ARGS),
        "recovery_policy": (
            f"{M6_REVERSAL_METHOD} then line search at all depths, "
            "depth 7 for 10 ms, depth 5 otherwise, Maxwell cutback retained"
        ),
    }
    if fallback:
        scope.update(
            primary_algorithm="Newton",
            primary_algorithm_args=["Newton"],
            fallback_algorithm=M6_REVERSAL_METHOD,
            fallback_algorithm_args=list(M6_REVERSAL_ARGS),
            recovery_policy="Newton then NewtonInitialThenCurrent then line search on full steps. Maxwell cutback first. "
            "Line search on subdivisions except the first retry for slab-opening RY peaks after Maxwell rollback. "
            "Depth 7 for 10 ms, depth 5 otherwise.",
        )
    return scope


def reversal_advance(
    ops,
    dt,
    *,
    out,
    on_accept,
    diagnostics,
    fallback=False,
    verified_flag=None,
    **kwargs,
):
    """Record the actual accepting method, including every accepted subdivision."""

    if verified_flag:
        diagnostics["m6_verified_newton"] = ("Newton", verified_flag)

    def accepted():
        on_accept()
        with (out / "Accepted_Algorithms.csv").open(
            "a", encoding="utf-8", newline=""
        ) as stream:
            writer = csv.writer(stream)
            if not stream.tell():
                writer.writerow(("time_s", "algorithm", "tolerance"))
            writer.writerow(
                (
                    ops.getTime(),
                    diagnostics["accepted_algorithm"],
                    diagnostics["accepted_test_tolerance"],
                )
            )

    return shared_advance(
        ops,
        dt,
        diagnostics=diagnostics,
        on_accept=accepted,
        m6_initial_then_current=not fallback,
        m6_reversal_fallback=fallback,
        **kwargs,
    )


def build(
    out,
    orientation,
    *,
    target,
    layout,
    layout_demand,
    wall_flags,
    edge=False,
    peak=False,
    initial_then_current=False,
    reversal_fallback=False,
    verified_flag=None,
):
    assert layout in COUNTS and target == 40.94 and not wall_flags
    case = edge_case(layout) if edge else checked(layout)
    demand_path = out / f"{layout}_Coupling_Research_Demand.json"
    demand = read(layout_demand)
    shared = edge and demand.get("header_attachment") == "SHARED_NODES"
    home = layout_demand.parent.parent
    if initial_then_current or reversal_fallback:
        control = reversal_scope(layout, home, shared, peak, fallback=reversal_fallback)
        if verified_flag:
            control[
                "fallback_algorithm_args"
                if reversal_fallback
                else "primary_algorithm_args"
            ] = ["Newton", verified_flag]
    if shared:
        from m6_joint_checks import verify_revision

        verify_revision(layout_demand, case.model_sha256)
    atomic_json(demand_path, demand)
    (motion,) = [
        row for row in driver.linked_gui_pairs(case) if row["pair_id"] == "Kobe"
    ]
    pair, values, steps = _trial_motion(
        Path(motion["x_path"]), Path(motion["y_path"]), target, orientation
    )
    assert steps == 4094 and all(
        len(v) == 4095 and np.isfinite(v).all() for v in values
    )
    fingerprints = source_file_fingerprints(case.root)
    assert "OpenSees_Element_Overrides_V125.json" not in fingerprints
    plan = dict(
        links=[],
        model_sha256=case.model_sha256,
        source_sha256=fingerprints,
        connectivity_sha256=fingerprints["OpenSees_Element_Connectivity.json"],
    )
    device_count = COUNTS[layout]
    proof = read(OUT / f"{layout}_Direct_Verified.json")
    if device_count:
        _, plan, pair, values, steps = _trial_inputs(
            case.root,
            BOOK,
            Path(motion["x_path"]),
            Path(motion["y_path"]),
            target,
            orientation,
            layout_trial=True,
        )
        assert plan["model_sha256"] == case.model_sha256
        assert plan["source_sha256"] == fingerprints
        links = {r["solver_tag"]: r for r in proof["links"]}
        assert len(links) == device_count and sorted(links) == sorted(
            row["tag"] for row in plan["links"]
        )
        for row in plan["links"]:
            r = links[row["tag"]]
            assert r["host"] == ("CT" if row["level"] == 25 else "CO")
            assert row["nodes"] == [r["node_i"], r["node_j"]] and row["bay"] == r["bay"]
            assert row["axis"] == r["axis"] and row["source_frame"] == r["source_frame"]
        assert sum(row["axis"] == "X" for row in plan["links"]) == device_count * 2 // 5
    if edge:
        from m6_checks import selected

        sizing = selected(layout_demand.parent.parent / "Sizing", plan, digest)
        atomic_json(out / "FVD_Sizing.json", sizing)
        for name, g in plan["groups"].items():
            cd = sizing["groups"][name]["Cd"]
            g.update(Cd=cd, Cd_lower=0.85 * cd, Cd_upper=1.15 * cd)
    atomic_json(
        out / "Native_Device_Assignment.json",
        dict(
            layout=layout,
            active=device_count,
            selected=sizing["groups"] if edge else None,
            links=plan["links"],
            model_sha256=case.model_sha256,
            workbook_sha256=digest(BOOK),
        ),
    )
    rc = _rc_coupling_inputs(case, demand_path)
    cages, zones = remap(case)
    peer = layered.core.peer_single_source()
    props = {
        tuple(row["nodes"]): row["properties"]
        for row in case.payload["shells"]
        if row["category"] == "SHEAR WALL"
    }
    sections, walls = {}, []
    add = ops.element

    wall_api = layered
    core_api = confined
    if peak:
        from m6_peak_basis import basis
        from m6_peak_control import prepare

        study = home.parents[1]
        fit = basis(study)
        if (
            not shared
            or home.name != "PeakPair"
            or fit != read(home / "Wall_Fit.json")
            or ops.version() != fit["version"]
            or case.model_sha256 != fit["model"]
        ):
            raise ValueError("Invalid peak-matched wall control")
        env, changed, _ = prepare(sys.modules[__name__], study, "both")
        wall_api, core_api = env.layered, env.confined

    def wall_element(kind, tag, *args):
        if kind != "E_SFI_MVLEM_3D":
            return add(kind, tag, *args)
        nodes = tuple(args[:4])
        if not walls:
            layered.core._define_layered_wall(
                wall_api.LayeredSectionTags(), props[nodes], peer
            )
        section = layered.WALL_SECTION
        if node_zone := zones.get(nodes):
            section = confined.OFFSET + 2 * len(sections)
            sections[str(tag)] = core_api.section(
                ops,
                section,
                props[nodes],
                cages[node_zone["source_object"]],
                node_zone,
                peer,
            )
        walls.append(tag)
        return add("ShellMITC4", tag, *nodes, section)

    ops.element = wall_element
    try:
        slab_audit = (
            RD
            / "Storey13_Desktop_Source_Export/01_ETABS_EXPORT/05_AUDITS/OpenSees_Area_Section_Assignment_Audit.csv"
        )
        report, _ = _build_trial_domain(
            case,
            plan,
            out / "model",
            rc_coupling=rc,
            thin_floor_audit=slab_audit.read_bytes(),
        )
    finally:
        ops.element = add
    if len(sections) != len(zones) or len(report["lintel_hinge_tags"]) != 100:
        raise ValueError(
            "The one-metre trial changed the confined wall or coupling-beam inventory."
        )
    inventory = _attach_devices(ops, plan, expected_count=device_count)
    if edge and any(
        row["parameters"] != dict(K=sizing["groups"]["C"]["K"], Cd=5471, alpha=0.4)
        for row in inventory
    ):
        raise ValueError("M6 installed device parameters differ")
    devices = sorted(row["tag"] for row in inventory)
    supports = sorted(PROJECT_PRIMARY_32)
    assert len(walls) == 4250 and len(report["lintel_top_edge_tags"]) == (
        0 if shared else 400
    )
    assert len(set(walls)) == 4250 and all(
        ops.eleType(t) == "ShellMITC4" for t in walls
    )
    assert sum(ops.eleType(t) == "ShellMITC4" for t in ops.getEleTags()) == 4250
    assert sum(ops.eleType(t) == "ShellDKGQ" for t in ops.getEleTags()) == (
        14800 if edge else 12000
    )
    assert devices == proof["tags"] and len(sections) == 3000
    assert (
        sorted(t for t in ops.getEleTags() if ops.eleType(t) == "TwoNodeLink")
        == devices
    )
    assert len(ops.getEleTags()) == (
        25500 if shared else 26700 if edge else 23300
    ) + sum(proof["truss_diagonals"].values())
    assert all(set(ops.eleNodes(t)) for t in ops.getEleTags())
    base_edges = base(case, out)
    reactions = defaultdict(list)
    for node, station in base_edges.items():
        for anchor, matrix in zip(
            station["supports"], station["operators"], strict=True
        ):
            reactions[anchor].append((node, np.asarray(matrix).T))

    def recovered(tag, dof=None):
        vector = np.asarray(ops.nodeReaction(tag))
        for node, transform in reactions.get(tag, ()):
            vector += transform @ np.asarray(ops.nodeReaction(node))
        return vector.tolist() if dof is None else float(vector[dof - 1])

    atomic_json(
        out / "Layered_Core_Transfer.json",
        dict(
            wall_section={"section_tag": layered.WALL_SECTION},
            wall_tags=walls,
            model_sha256=case.model_sha256,
            confined_boundary_panel_count=len(sections),
        ),
    )
    atomic_json(out / "Confined_Wall_Panels.json", dict(panel_assignments=sections))
    expected = dict(
        physical_supports=supports,
        wall_mesh_points=sorted(base_edges),
        rayleigh_calibration={"active_fvd_tags": devices},
        model_sha256=case.model_sha256,
    )
    scope = dict(
        layout=layout,
        model_sha256=case.model_sha256,
        physical_supports=supports,
        active_fvd_tags=devices,
        motion=pair,
        orientation=orientation,
        grid_m=case.payload["regular_grid_m"],
        wall_panels=len(walls),
        boundary_panels=len(sections),
        slab_panels=14800 if edge else 12000,
        edge_members=50 if edge else 0,
        shear_hinges=100,
        header_attachment="SHARED_NODES" if shared else "FOUR_INTERPOLATED_STATIONS",
        wall_405_panel_tags=read(out / "model" / MAP_FILE)["AREA:405"],
        recovery_policy=(
            "Newton then line search, depth 7 for 10 ms, depth 5 otherwise"
            if shared
            else "Newton then line search, bisect on two exhausted 10 ms attempts"
        ),
        recovery_sha256=digest(Path(sys.modules[native_advance.__module__].__file__)),
        energy_sha256=digest(
            Path(sys.modules[driver.EnergyBalanceRecorder.__module__].__file__)
        ),
        driver_sha256=digest(Path(driver.__file__)),
        builder_sha256=digest(Path(__file__)),
        input_sha256=digest(demand_path),
        source_edb_sha256=case.source_edb_sha256,
        formulation="Nonlinear layered ShellMITC4 walls, elastic ShellDKGQ slabs, rigid floor, confined RC frames",
        hinge_reference=layout
        + " 1 m elastic first-order CQC, steel reference, ShellMITC4 floor with 0.25 bending factor",
        slab_audit=report["thin_floor_trial"],
    )
    if initial_then_current or reversal_fallback:
        scope.update(control)
    if peak:
        if (
            len(changed) != 3001
            or sections
            != read(study / "XY_02/Confined_Wall_Panels.json")["panel_assignments"]
            or set(changed) != {11, *(s["section_tag"] for s in sections.values())}
        ):
            raise ValueError("Incomplete matrix substitution")
        atomic_json(
            out / "Wall_Cards_Used.json",
            {str(tag): list(args) for tag, args in changed.items()},
        )
        scope.update(
            wall_control="COMPRESSION_PEAK_FIT",
            wall_fit_sha256=digest(home / "Wall_Fit.json"),
            wall_cards_sha256=digest(out / "Wall_Cards_Used.json"),
            formulation="Diagnostic. Peak-matched nonlinear plastic-damage matrices in all layered ShellMITC4 walls. Separate steel. Shared nodes, rigid floors, confined RC frames.",
        )
    tags = set(ops.getConstrainedNodes())
    sl = {int(n) for d in case.payload["diaphragms"] for n in d["slave_node_tags"]}
    assert sl <= tags and len(sl) == 25 * (667 if edge else 549)
    wall_floor = set(n for t in walls for n in ops.eleNodes(t)) & sl
    slabs = {
        int(n)
        for p in case.payload["shells"]
        if p["category"] != "SHEAR WALL"
        for n in p["nodes"]
    }
    assert wall_floor <= slabs and len(slabs) == len(sl)
    repair = dict(edges=base_edges, shared_nodes=sorted(wall_floor))
    atomic_json(
        out / "Native_Contact_Check.json",
        dict(
            shared_wall_joints=len(wall_floor),
            slab_joints=len(slabs),
            join="common tag",
        ),
    )
    return (
        case,
        pair,
        values,
        steps,
        inventory,
        report,
        expected,
        scope,
        repair,
        recovered,
    )


class GridRecorder(ReferenceRecorder):
    def __init__(self, ops, attempt, status, prior, *, wall_types, story_masters):
        self.ops, self.attempt, self.rows, self.slab = ops, attempt, [], {}
        self._numbering = None
        self.supports = status["physical_supports"]
        mapping = read(attempt / "model" / MAP_FILE)
        self.joint_actions = None
        self.opening_history = None
        receipt = read(attempt / "Native_Assembly_And_Gravity.json")
        if receipt["scope"].get("fallback_algorithm") == "NewtonInitialThenCurrent":
            from m6_opening_history import OpeningHistory

            self.opening_history = OpeningHistory(ops, attempt, mapping)
            self.preload = abs(receipt["gravity"]["applied_vertical_load_kN"])
        if (
            read(attempt / "Native_Assembly_And_Gravity.json")["scope"].get(
                "header_attachment"
            )
            == "SHARED_NODES"
        ):
            from m6_joint_checks import JointActions

            self.joint_actions = JointActions(ops, attempt, mapping)
        self.layer_file = None
        if (
            read(attempt / "Native_Assembly_And_Gravity.json")["scope"].get(
                "wall_control"
            )
            == "COMPRESSION_PEAK_FIT"
        ):
            if tuple(ops.eleNodes(106138)) != (4074, 2434, 4080, 4075):
                raise ValueError("East wall corner changed")
            self.layer_file = attempt / "Corner_Layers.csv"
        self.walls = {
            t: [(n, ops.nodeCoord(n)) for n in ops.eleNodes(t)]
            for t in mapping["AREA:405"]
        }
        assert len(self.walls) == 10 and all(
            ops.eleType(t) == "ShellMITC4" for t in self.walls
        )
        (self.hinge,) = [
            t for t in mapping["AREA:474"] if ops.eleType(t).lower() == "zerolength"
        ]
        self.hinge_nodes = tuple(ops.eleNodes(self.hinge))
        self.cut_z = 0.0
        self.story_masters = sorted(
            (float(d["master_xyz"][2]), int(d["master_tag"])) for d in story_masters
        )
        jamb = sorted(
            {
                (round(x[2], 7), n)
                for w in self.walls.values()
                for n, x in w
                if abs(x[0] - 14.0) < 1.0e-7 and abs(x[1] - 6.0) < 1.0e-7
            }
        )
        assert len(jamb) == 6 and jamb[0][0] == 0.0 and jamb[-1][0] == 3.8
        j = [v[1] for v in jamb]
        self.other_wall = mapping["AREA:483"]
        (self.other_hinge,) = [
            t for t in mapping["AREA:722"] if ops.eleType(t).lower() == "zerolength"
        ]
        assert len(self.other_wall) == 10
        self.cut483 = [
            (t, i, n)
            for t in self.other_wall
            for i, n in enumerate(ops.eleNodes(t))
            if abs(ops.nodeCoord(n)[2]) < 1e-7
        ]
        assert len(self.cut483) == 4
        self.strain_gauges = {"lower_jamb": (j[0], j[3]), "upper_jamb": (j[3], j[5])}
        self.strain_gauges.update(
            {f"row_{i + 1}": (n, m) for i, (n, m) in enumerate(zip(j, j[1:]))}
        )
        atomic_json(
            attempt / "Failure_Window_Gauges.json",
            dict(
                wall_405_panels=sorted(self.walls),
                wall_405_vertical_strain_gauges=self.strain_gauges,
                jamb_z_node=jamb,
                spandrel_474_hinge=self.hinge,
                hinge_nodes=self.hinge_nodes,
                physical_supports=self.supports,
                fvds=sorted(status["rayleigh_calibration"]["active_fvd_tags"]),
                wall_405_base_cut_origin_m=[0.0, 0.0, 0.0],
            ),
        )

    def equilibrium(self):
        """Retain actual free-equation owners for peaks separately from the rejected iterates."""
        previous = self._numbering
        metrics = super().equilibrium()
        if previous is not self._numbering:
            from components.nonlinear_time_history.failure_evidence import (
                transformed_equation_owners,
            )

            self._owners = {
                i: (n, k) for i, n, k in transformed_equation_owners(self.ops)
            }
        from m6_joint_checks import locate_rhs

        metrics.update(locate_rhs(self.ops.printB("-ret"), self._owners, metrics))
        if self.opening_history:
            from m6_opening_history import screen_equilibrium

            screen_equilibrium(self.attempt, self.ops.getTime(), metrics, self.preload)
        return metrics

    def record(self, time_s):
        super().record(time_s)
        if self.opening_history:
            self.opening_history.record(time_s)
        if self.joint_actions:
            self.joint_actions.record(time_s)
        op = self.ops
        if self.layer_file:
            from m6_peak_control import record

            records = [dict(time_s=time_s, **s) for s in record(op)]
            with self.layer_file.open("a", newline="") as f:
                writer = csv.DictWriter(f, list(records[0]))
                if not f.tell():
                    writer.writeheader()
                writer.writerows(records)
        f = [
            (op.eleForce(t)[i * 6 : i * 6 + 6], op.nodeCoord(n))
            for t, i, n in self.cut483
        ]
        a, b = op.eleNodes(self.other_hinge)
        for label, tag, resp, v in [
            ("WALL_483_BOTTOM_CUT", 483, "Fx_kN", sum(v[0] for v, p in f)),
            ("WALL_483_BOTTOM_CUT", 483, "Fz_kN", sum(v[2] for v, p in f)),
            (
                "WALL_483_BOTTOM_CUT",
                483,
                "My_x17_kNm",
                sum(v[4] - (p[0] - 17.0) * v[2] for v, p in f),
            ),
            (
                "SPANDREL_722_HINGE",
                self.other_hinge,
                "shear_slip_m",
                op.nodeDisp(b, 3) - op.nodeDisp(a, 3),
            ),
            (
                "SPANDREL_722_HINGE",
                self.other_hinge,
                "shear_kN",
                op.eleForce(self.other_hinge)[8],
            ),
        ]:
            assert math.isfinite(v)
            self.rows.append(
                dict(time_s=time_s, group=label, tag=tag, response=resp, value=v)
            )


def main(argv):
    layout, axis, folder, modes, *options = argv
    if options not in (
        [],
        ["--edge"],
        ["--edge", "--shared"],
        ["--edge", "--shared", "--peak"],
        ["--edge", "--shared", "--initial-then-current"],
        ["--edge", "--shared", "--peak", "--initial-then-current"],
        ["--edge", "--shared", "--reversal-fallback"],
        ["--edge", "--shared", "--peak", "--reversal-fallback"],
    ):
        raise ValueError("Unknown M6 configuration")
    peak = "--peak" in options
    initial = "--initial-then-current" in options
    fallback = "--reversal-fallback" in options
    edge = bool(options)
    home = OUT.parent / "M6_Edge_Kobe" if edge else directory(layout)
    if "--shared" in options:
        home = home / "Load_Path" / ("PeakPair" if peak else "SharedPair")
        if (
            layout != "M6"
            or modes != "96"
            or read(home / "Modal_96" / "Demand.json").get("header_attachment")
            != "SHARED_NODES"
        ):
            raise ValueError("Shared-node M6 requires its own 96-mode demand")
    demand = home / f"Modal_{int(modes)}/Demand.json"
    out = Path(folder)
    if axis not in ("XY", "YX"):
        raise ValueError("Expected XY or YX")
    if initial or fallback:
        from inspect import signature

        if not {"m6_initial_then_current", "m6_reversal_fallback"} <= set(
            signature(native_advance).parameters
        ):
            raise ValueError("KOBE_WORKER_REPO lacks the M6 reversal control")
        if (
            out.exists()
            or out.is_symlink()
            or any(
                out.resolve().is_relative_to((home.parent / source).resolve())
                for source in ("SharedPair", "PeakPair")
            )
        ):
            raise ValueError("Use a fresh diagnostic folder outside both input trees")
    elif out.parent != home:
        raise ValueError("Output belongs under the selected study")
    if read(demand.parent / "Verified.json") != {
        "layout": layout,
        "demand": digest(demand),
    }:
        raise ValueError("Unverified modal demand")
    assert (
        Path(sys.modules[native_advance.__module__].__file__)
        .resolve()
        .is_relative_to(REPO)
    )
    assert (
        Path(sys.modules[driver.EnergyBalanceRecorder.__module__].__file__)
        .resolve()
        .is_relative_to(REPO)
    )
    flag = None
    advance = shared_advance if "--shared" in options else kobe_advance
    if initial or fallback:
        from m6_newton_probe import verify_newton

        flag = verify_newton(ops)["flag"]
        advance = partial(
            reversal_advance, out=out, fallback=fallback, verified_flag=flag
        )
    driver._advance_nonlinear_interval = advance
    driver.run(
        out,
        axis,
        target=40.94,
        gauge_start_s=0.0,
        layout=layout,
        layout_demand=demand,
        builder=partial(
            build,
            edge=edge,
            peak=peak,
            initial_then_current=initial,
            reversal_fallback=fallback,
            verified_flag=flag,
        ),
        gravity_check=gravity_check,
        recorder_type=GridRecorder,
    )


if __name__ == "__main__":
    main(sys.argv[1:])
