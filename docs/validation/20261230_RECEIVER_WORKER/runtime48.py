"""One already admitted, isolated R46A or R46B M5 window. No CLI or scheduler."""
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import sys
from unittest.mock import patch


HERE = Path(__file__).resolve().parent
SCOPE = "Truncated M5 research window. No full-record verification or member acceptance."


def _require(test, message):
    if not test:
        raise ValueError(message)


def _write(path, payload):
    _require(path.resolve() == path and path.is_relative_to(HERE), "Redirected worker output")
    data = json.dumps(payload, sort_keys=True, allow_nan=False, indent=2).encode() + b"\n"
    with path.open("xb") as stream:
        _require(stream.write(data) == len(data), "Incomplete evidence")


def _offline():
    _require(not any(k.startswith("openseespy") for k in sys.modules), "Solver loaded before admission")


def _engine_first(arm):
    # The signed-cut loader prepends the application root. Keep the four legacy
    # top-level imports made inside building_exploratory._run in this arm too.
    entry = str(arm.engine)
    sys.path[:] = [entry, *(p for p in sys.path if p != entry)]
    for name, mod in list(sys.modules.items()):
        if name == "components" or name.startswith(("components.", "OpenSees_")):
            src = getattr(mod, "__file__", None)
            _require(src and Path(src).resolve().is_relative_to(arm.engine), "Foreign module " + name)


def _oriented(pair, job, records):
    from components.nonlinear_time_history import peak_window
    plan = job["plan"]
    axis = plan["orientation"]
    _require(axis in ("XY", "YX") and [r["component"] for r in records] == ["A", "B"],
             "Physical motion order required")
    intervals = pair.APP / peak_window.STUDY
    pair.checked(intervals / "Intervals.json", job["intervals_sha256"])
    with patch.object(peak_window, "STUDY", str(intervals)):
        selected = peak_window.published_piece(plan["event"], axis, plan["peak_part"], records)
    _require(all(selected[k] == plan[k] for k in ("start_s", "duration_s")), "Wrong motion window")
    ordered = records if axis == "XY" else records[::-1]
    for direction, r in zip("xy", ordered, strict=True):
        _require(r["source_sha256"] == job[f"source_{direction}_sha256"]
                 and r["content_hash"] == job[f"motion_{direction}_sha256"], "Motion digest mismatch")
    return ordered


def _assignment(arm, job):
    schedule = arm.schedule
    _require(all(schedule[k] == job[k] for k in ("study", "layout", "model_sha256", "config_sha256",
                                                "plate_schedule_mm"))
             and schedule["mechanical_frame_sha256"] == job["frame_sha256"]
             and schedule["table_digest_sha256"] == job["design_table_sha256"]
             and schedule["approved"] is False and schedule["summary"] == {}
             and schedule["confine_all_ends"] is True and schedule["steel_fy_MPa"] == 550
             and schedule["witness_rebar_law"][0] == "Steel02"
             and len(schedule["walls"]) == 225 and len(schedule["coupling_beams"]) == 100,
             "Unbound mechanical assignment")
    # Verify all frame indices, including the ordered column roster consumed by PMM.
    frames = arm.payload["frames"]
    seen = set()
    for link in schedule["frame_map"]:
        kind = link["kind"]
        _require(schedule["sections"][link["matched_id"]]["kind"] == kind, "Wrong section kind")
        for index in link["indices"]:
            _require(index in arm.sections and index not in seen and arm.sections[index][0] == kind
                     and str(frames[index]["object"]) == str(link["member"]), "Wrong member map")
            seen.add(index)
    _require(len(seen) == len(arm.sections) == 3750, "Incomplete frame map")
    return schedule


class _HingeCommands:
    """Forward native declarations unchanged and retain the material used at each hinge."""
    def __init__(self, ops):
        self.ops = ops
        self.materials = {}
        self.springs = {}

    def __getattr__(self, name):
        return getattr(self.ops, name)

    def uniaxialMaterial(self, kind, tag, *args):
        _require(tag not in self.materials, "Duplicate hinge material")
        self.materials[tag] = (kind, args)
        return self.ops.uniaxialMaterial(kind, tag, *args)

    def element(self, kind, tag, *args):
        if kind == "zeroLength":
            _require(tag not in self.springs and len(args) == 16 and args[2] == "-mat"
                     and args[9:] == ("-dir", 3, 1, 2, 4, 5, 6), "Hinge directions")
            self.springs[tag] = args
        return self.ops.element(kind, tag, *args)

    def verify(self, plan, labels, specs):
        by_object = {}
        _require(set(plan) == set(specs) and len(specs) == len(self.springs) == 100, "Hinge inventory")
        for tag, args in self.springs.items():
            label = labels[tag]
            key = label["source_object"]
            row, spec = plan[key], specs[key]
            _require(key not in by_object and label["category"] == "LINTEL_SHEAR_HINGE"
                     and label["pinching"] == "TESTED" and list(self.ops.eleNodes(tag)) == list(args[:2])
                     and [row[s] for s in ("left_bottom", "left_top", "right_bottom", "right_top")] == spec["end_nodes"]
                     and [row["mid_bottom"], row["mid_top"]] == spec["mid_nodes"]
                     and row["bay"] == spec["bay"] and int(row["story"][5:]) == spec["storey"]
                     and row["alpha_deg"] == spec["angle_deg"] and row["fy_mpa"] == 550
                     and math.isclose(label["vn_kN"], spec["nominal_kN"])
                     and math.isclose(label["vu_kN"], spec["design_kN"]), "Hinge mapping " + key)
            kind, values = self.materials[args[3]]
            expected = spec["arguments"]
            _require(kind == spec["material"] == "Pinching4" and values[-1] == expected[-1] == "energy"
                     and all(math.isclose(a, b, rel_tol=1e-11, abs_tol=1e-13)
                             for a, b in zip(values[:-1], expected[:-1], strict=True))
                     and len(set(args[4:9])) == 1 and self.materials[args[4]][0] == "Elastic",
                     "Hinge material " + key)
            by_object[key] = tag
        return by_object


def _map_edges(panels, mapped):
    """Rebuild both edge tags in the original local shell order, including web-only panels."""
    edges = {}
    for index, (web, end) in panels.items():
        regions = mapped[index]["regions"] if index in mapped else ["WEB"]
        _require(regions and set(regions) <= {"WEB", "BOUNDARY"}, "Invalid strip classification")
        edges[index] = [end if r == "BOUNDARY" else web for r in (regions[0], regions[-1])]
    _require(set(mapped) <= set(edges), "Boundary not in wall roster")
    return edges


def _trace(pair, arm, folder, cfg, specs):
    """Exercise the actual bound frame, wall and hinge builders on declaration-only objects."""
    import check_adapter
    _require(Path(check_adapter.__file__).resolve() == pair.AD / "check_adapter.py", "Foreign trace")
    trace_dir = folder.parent / "Assignment"
    trace_dir.mkdir()
    ops = check_adapter.Trace()
    with patch.dict(os.environ, {arm.dr.ENV_DESIGN: cfg["reinforcement_design"]}):
        installed = arm.dr.install(ops, arm.payload, trace_dir, arm.pin["model"], torsion=arm.torsion)
    check_adapter.check_frames(arm, ops, installed)
    plan = arm.wm.load_boundary_plan(arm.payload, arm.pin["model"], cfg["wall_boundary_manifest"],
        int(arm.cfg.get("wall_macro_fibers", 5)), expected_sha256=cfg["expected_boundary_sha256"])
    edges = _map_edges(installed["walls"], plan["mapped_panels"])
    _require(len(edges) == 3200, "Incomplete wall edges")
    installed["save_edges"](edges)
    ledger = pair.read(trace_dir / arm.dr.REPORT)
    _require(ledger["design_sha256"] == cfg["expected_reinforcement_sha256"]
             and ledger["frame_sections"] == 90 and ledger["frame_elements"] == 3750
             and ledger["wall_shells_with_steel_plate"] == 3200
             and ledger["frame_cores_confined"] == {"BEAM": True, "COLUMN": True}
             and ledger["steel_law"] == arm.schedule["witness_rebar_law"], "Unexpected frame declaration")
    plan = arm.lh.lintel_beam_hinge_plan(arm.payload, "TBI", True, model_dir=arm.case, limit_state="ULS",
        support_case="PHYSICAL_32", mass_policy="SOURCE_DISTRIBUTED", demand_path=folder / "Coupling_Beam_Strength.json")
    drawing = _HingeCommands(arm.lh._Drawing(arm.payload["nodes"]))
    _, labels = arm.lh.build_lintel_beam_hinges(drawing, arm.payload, plan)
    drawing.verify(plan, labels, specs)
    return ledger


def _source_contract(pair, arm):
    from components.model import common_sections, load_case_purpose, support_case_contract
    from components.nonlinear_time_history import source_model_handoff
    common_sections.require_current(arm.case)
    fingerprints = source_model_handoff.source_file_fingerprints(arm.case)
    for name, digest in fingerprints.items():
        pair.checked(arm.case / name, digest)
    foundation = support_case_contract.select_support_case(arm.payload, None, "PHYSICAL_32")
    audit = load_case_purpose.require_nbc_seismic_basis(arm.payload, arm.cfg)
    braces = {100001 + i: arm.rd.chs_resistance(frame, arm.payload["nodes"])
              for i, frame in enumerate(arm.payload["frames"]) if frame["category"] == "BRACE"}
    _require(len(braces) == 112 and all(r["nbc_klr_pass"] and r["K"] == 1 for r in braces.values()),
             "Unexpected CHS assignment")
    return dict(source_files=fingerprints, support_tags=sorted(map(int, foundation["supports"])),
                gravity="SEISMIC_SOURCE", seismic_mass_policy="SOURCE_DISTRIBUTED",
                weight_kN=audit["seismic_weight_including_fixed_nodes_kN"],
                braces=len(braces), brace_properties_sha256=pair.digest(braces))


def _check_braces(arm, ops, rows):
    present = set(ops.getEleTags())
    expected = {i + 100001: f for i, f in enumerate(arm.payload["frames"]) if f["category"] == "BRACE"}
    _require(len(rows) == len(expected) == 112 and {r["tag"] for r in rows} == set(expected),
             "Active brace roster")
    tags = set()
    for row in rows:
        f = expected[row["tag"]]
        _require(row["source"] == str(f["object"]) and list(map(int, row["ends"])) == list(map(int, f["nodes"]))
                 and row["round"] and row["K"] == 1 and row["nbc_klr_pass"]
                 and math.isclose(row["length_m"], f["length"])
                 and len(row["elements"]) == 4 and row["tag"] in row["elements"], "Installed brace mismatch")
        tags.update(row["elements"])
    _require(len(tags) == 448 and tags <= present
             and all(100001 + i in present for i in arm.sections), "Missing brace or frame elements")


@contextmanager
def _watch_installation(pair, arm, folder, specs, ledger, contract):
    """Observe the native calls once, before any accepted transient sample."""
    from components.model import load_case_purpose, support_case_contract
    from components.nonlinear_time_history import buckling_braces
    make_hinges = arm.lh.build_lintel_beam_hinges
    make_braces = buckling_braces.install_buckling_braces
    check_loads = load_case_purpose.require_seismic_build_report
    proof = {}

    def hinges(ops, data, plan, *args, **kwargs):
        _require(not proof, "Unexpected additional hinge assembly")
        seen = _HingeCommands(ops)
        result = make_hinges(seen, data, plan, *args, **kwargs)
        proof["hinges"] = seen.verify(plan, result[1], specs)
        return result

    def braces(ops, data, **kwargs):
        _require(set(proof) == {"hinges"}, "Brace assembly order")
        rows = make_braces(ops, data, **kwargs)
        _check_braces(arm, ops, rows)
        proof["braces"] = len(rows)
        isolated = folder / "NONLINEAR_RC/isolated_model"
        _require(pair.read(isolated / arm.dr.REPORT) == ledger, "Installed frame or wall differs from trace")
        _require(pair.read(isolated.parent / "NLTHA_Isolated_Model_Source_Hashes.json") == contract["source_files"],
                 "Staged model changed")
        proof["assignment_sha256"] = pair.sha(isolated / arm.dr.REPORT)
        return rows

    def assembled(report):
        audit = check_loads(report)
        supports = support_case_contract.solver_reaction_support_tags(report, "PHYSICAL_32")
        _require(proof.get("braces") == 112 and "supports" not in proof
                 and sorted(supports) == contract["support_tags"]
                 and report["mode"] == "nonlinear" and report["preload_completed"] is True
                 and report["model_config_sha256"] == arm.pin["config"]
                 and report["geometric_transformation"] == "PDelta"
                 and report["seismic_mass_policy"] == contract["seismic_mass_policy"]
                 and math.isclose(report["applied_vertical_load_kN"], contract["weight_kN"])
                 and report["lintel_basis"] == "TBI" and report["lintel_hinge_tags"] == proof["hinges"]
                 and not report["fvd_parameters"], "Unexpected assembled model or preload")
        proof.update(supports=sorted(supports), mass_policy=report["seismic_mass_policy"],
                     gravity=audit["profile"], preload_kN=report["applied_vertical_load_kN"])
        return audit

    with patch.object(arm.lh, "build_lintel_beam_hinges", hinges), \
         patch.object(buckling_braces, "install_buckling_braces", braces), \
         patch.object(load_case_purpose, "require_seismic_build_report", assembled):
        yield proof
    _require("supports" in proof, "Runtime assembly was not verified")


def _configuration(cfg, folder):
    _require(cfg["requested_frame_cores"] == {"BEAM": True, "COLUMN": True}
             and cfg["recovery_strategy"] == "KRYLOV_ONLY" and cfg["column_core_model"] == "Concrete04"
             and cfg["column_core_confinement"] == cfg["beam_core_confinement"] == "LITERATURE_CONSISTENT"
             and cfg["coupling_beam_hinge_pinching"] == "TESTED"
             and cfg["coupling_beam_hinge_stiffness_factor"] == 20
             and cfg["gravity_system"] == "UmfPack" and cfg["nonlinear_walls"] is True
             and cfg["limit_state"] == "ULS" and cfg["material_basis"] == "PEER_2015_12_SINGLE_SOURCE"
             and cfg["steelmpf_transition"] == "PEER_APPENDIX_EXACT", "Unexpected RC controls")
    # Only these four path roots may differ between Inspection and Runs.
    normalized = dict(cfg)
    for key in ("output_dir", "live_control_folder", "reinforcement_design", "wall_boundary_manifest"):
        path = Path(cfg[key])
        _require(path.resolve() == path and path.parent == folder, "Unexpected local config path")
        normalized[key] = path.name
    return normalized


def _check_clock(gate, diag, plan):
    """Check accepted steps independently of the existence of recorder files."""
    _require(diag["convergence_test"] == "NormDispIncr"
             and diag["convergence_tolerance"] == plan["tolerance"] == 1e-7
             and 0 < diag["accepted_test_tolerance"] <= 1e-7
             and diag["final_relaxed_tolerance"] is None and not diag.get("relaxed_tolerance_steps")
             and diag["accepted_steps"] + 1 == gate["accepted_states"]
             and abs(diag["last_accepted_time_s"] - plan["duration_s"]) <= 1e-8
             and 0 < gate["min_accepted_step_s"] <= gate["max_accepted_step_s"] <= plan["dt_s"] + 1e-10
             and math.isclose(diag["minimum_accepted_dt_s"], gate["min_accepted_step_s"], abs_tol=1e-10),
             "Unexpected tolerance or accepted clock")


def _finished(pair, label, job, target, folder, inputs, result, capture_sha, identity_sha):
    plan = job["plan"]
    data = folder / "NONLINEAR_RC" / plan["orientation"]
    gate = result["summary"]["cases"][0]["completion_gate"]
    _require(result["status"] == "NONLINEAR_RC_PROCESS_FINISHED" and result["devices"] == 0
             and result["model_sha256"] == job["model_sha256"] and result["event"] == plan["event"]
             and result["orientation"] == plan["orientation"] and result["limit_state"] == "ULS"
             and gate["status"] == "TRUNCATED_DIAGNOSTIC" and gate["full_record_completed"] is False
             and gate["time_monotonic"] and gate["accepted_channels_finite"] and gate["first_time_s"] == 0
             and gate["requested_duration_s"] == plan["duration_s"]
             and abs(gate["achieved_time_s"] - plan["duration_s"]) <= 1e-8, "Unfinished diagnostic")
    summary = pair.read(data / "Case_Summary.json")
    _require(summary["model_sha256"] == job["model_sha256"] and summary["orientation"] == plan["orientation"]
             and summary["pair_id"] == plan["event"] and summary["completion_gate"] == gate, "Mismatched case")
    _check_clock(gate, summary["diagnostics"], plan)
    pair.checked(target / "Identity.json", identity_sha)
    pair.checked(folder / "Inputs.json", inputs)
    _write(folder / "Completed.json", result)
    proof = pair.readback(label, folder, job, inputs, target / "Capture.json", capture_sha)
    _require(proof["columns"]["states"] == proof["signed"]["states"] == gate["accepted_states"],
             "Capture count differs from solver")
    final = dict(run=folder.name, gate=gate, completed_sha256=pair.sha(folder / "Completed.json"),
                 identity_sha256=identity_sha, capture_sha256=capture_sha,
                 installation_sha256=pair.sha(target / "Installation.json"),
                 member_sha256=pair.sha(data / "Member_History.f32"), signed=proof["signed"],
                 columns=proof["columns"], scope=SCOPE, approved=False)
    _write(target / "Finished.json", final)
    return final


class _Inspected(BaseException):
    """Exit from the native configuration builder before it enters the solver."""


def execute(pair, arm, label, job, records, target, inspect_only, precheck, worker_sha):
    """Prepare or execute one exact job. The caller owns admission and all shared locks."""
    _offline()
    _require(__debug__ and type(inspect_only) is bool and label in ("A", "B")
             and job["enable"] is False and job["layout"] == "M5"
             and job["study"] == "R46" + label and job == pair.motion_jobs(label)[job["id"]]
             and arm.engine == pair.EA / label / "Engine" and arm.case == pair.EA / label / "Cases/M5",
             "Unknown arm or window")
    pair.bind_proxy(arm, label)
    pair.checked(HERE / "worker48.py", worker_sha)
    runtime_sha = pair.sha(Path(__file__))
    dry = HERE / "Inspection" / job["id"]
    run = HERE / "Runs" / job["id"]
    _require(target == (dry if inspect_only else run) and dry.resolve() == dry and run.resolve() == run
             and not target.exists() and not run.exists(), "Existing or redirected reservation")
    if not inspect_only:
        reservation = pair.read(HERE / (job["id"] + ".admission.json"))
        _require(reservation["pid"] == os.getpid() and reservation["created"] == pair.psutil.Process().create_time()
                 and len(reservation["samples"]) == 3 and reservation["worker_sha256"] == worker_sha
                 and reservation["runtime_sha256"] == runtime_sha
                 and reservation["job_sha256"] == pair.digest(job)
                 and reservation["proxy_sha256"] == pair.PROXY_PINS[label], "Stale admission")
        inspected = pair.checked(dry / "Identity.json", reservation["inspection_sha256"])
    _engine_first(arm)
    import matched_sections
    from components.model import lintel_demand_opensees
    from components.ui.opensees_studio_case import load_case
    from components.nonlinear_time_history import building_exploratory as building, wall_coupling_checks as wall
    from components.nonlinear_time_history.batch_execution import _native_worker_environment
    _require(Path(matched_sections.__file__).resolve() == pair.AD / "matched_sections.py"
             and _native_worker_environment() == dict(os.environ), "Wrong binding or thread controls")
    case = load_case(arm.case)
    layout = arm.cfg["outrigger_layout"]
    _require(case.can_launch_analyses and case.root == arm.case and not layout["damped"]
             and layout["variant"] == "M5" and case.model_sha256 == arm.pin["model"] == job["model_sha256"]
             and case.config_sha256 == arm.pin["config"] == job["config_sha256"], "Case mismatch")
    contract = _source_contract(pair, arm)
    schedule = _assignment(arm, job)
    specs = pair.read(pair.checked(pair.HEADERS / "Verified" / (label + "Hinges.json"),
                                  job["header_parameters_sha256"]))["assignments"]
    plan = job["plan"]
    oriented = _oriented(pair, job, records)
    cuts, _ = pair.recorders(label)
    _engine_first(arm)
    _offline()
    precheck()
    target.mkdir(parents=True, exist_ok=False)
    folder = target / job["id"].removeprefix(job["study"] + "_")
    folder.mkdir()
    # The native runner always copies this file into the result subfolder.
    source = target / "Reinforcement_Design.json"
    _write(source, schedule)
    native = building.run
    native_sample = wall.PierForces.sample
    with matched_sections.bindings(arm, source) as ctx:
        engine = ctx.runner
        _require(engine.coupling_demand(case, "ULS") == arm.header, "Unbound hinge demand")
        card = dict(plan=plan, layout="M5", storeys=layout.get("storeys"), devices=[], device_basis="NO_DEVICES",
                    numerical_sizing_sha256=None, sizing_sha256=None, other_sections=[], linear_reference=None,
                    model_sha256=case.model_sha256, config_sha256=case.config_sha256, scope=engine.SCOPE,
                    source_edb_sha256=case.source_edb_sha256,
                    records=[{k: r[k] for k in ("event", "component", "dt", "duration", "source_sha256")}
                             for r in oriented])
        _write(folder / "Inputs.json", card)
        inputs = pair.sha(folder / "Inputs.json")
        binding = cuts._identity(job, inputs)
        identity = {}
        capture_sha = identity_sha = None

        def boundary(cfg):
            nonlocal capture_sha, identity_sha
            _require(not identity, "Unexpected additional solver call")
            pair.runtime_check(arm, label, folder, job, inputs, cfg)
            _require(cfg["expected_reinforcement_sha256"] == ctx.schedule_sha256
                     and pair.read(folder / "Coupling_Beam_Strength.json") == ctx.strength,
                     "Unexpected schedule or hinge strength")
            config = _configuration(cfg, folder)
            ledger = _trace(pair, arm, folder, cfg, specs)
            identity.update(job=job, binding=binding, config=config, source=contract, worker_sha256=worker_sha,
                            runtime_sha256=runtime_sha, adapter_sha256=pair.sha(Path(pair.__file__)),
                            source_pins_sha256=pair.digest(pair.PINS), proxy_sha256=pair.PROXY_PINS[label],
                            raw_proxy_sha256=arm.pin["header"], assignment_sha256=pair.digest(ledger),
                            columns=450, column_ends=900, cuts=375, actions_per_cut=24,
                            bytes_per_state=93616, approved=False, scope=SCOPE)
            _offline()
            if not inspect_only:
                pair.checked(inspected, reservation["inspection_sha256"])
                _require(pair.digest(pair.read(inspected)) == pair.digest(identity), "Inspection mismatch")
            precheck()
            _write(target / "Identity.json", identity)
            identity_sha = pair.sha(target / "Identity.json")
            if inspect_only:
                raise _Inspected
            _require(identity_sha == reservation["inspection_sha256"], "Inspection bytes differ")
            with pair.capture(arm, label, folder, job, inputs, cfg, native_sample) as (sample, receipt):
                _engine_first(arm)
                with _watch_installation(pair, arm, folder, specs, ledger, contract) as installation, \
                     patch.object(wall.PierForces, "sample", sample):
                    summary = native(cfg)
            _require(receipt["binding"] == binding and receipt["states"] > 1, "Incomplete capture")
            _write(target / "Installation.json", installation)
            _write(target / "Capture.json", receipt)
            capture_sha = pair.sha(target / "Capture.json")
            return summary

        with patch.object(building, "run", boundary), \
             patch.object(lintel_demand_opensees, "run_lintel_demand", side_effect=RuntimeError("No demand solve")), \
             patch.object(arm.rd, "run", side_effect=RuntimeError("No design generation")):
            try:
                result = engine.run_nonlinear_rc(case, plan, [], oriented, folder)
            except _Inspected:
                _require(inspect_only and identity_sha, "Unexpected inspection exit")
                _offline()
                return identity
        _require(not inspect_only and capture_sha and identity_sha, "Missing boundary receipt")
    return _finished(pair, label, job, target, folder, inputs, result, capture_sha, identity_sha)
