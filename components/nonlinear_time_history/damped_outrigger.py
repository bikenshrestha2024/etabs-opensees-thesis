"""Run damped-outrigger NLTHA on any linked M0-M6 case with the sized FVD legs in the model.

[REF docs/source/components/nonlinear_time_history/damped_outrigger.py.md]
Two model levels share one device plan, one record pair and one output folder:
ELASTIC_TOWER keeps the frame, wall and slab elements elastic (P-Delta, code stiffness) and
makes the FVDs the only nonlinear elements. NONLINEAR_RC hands the same devices to the
confined-fibre frame and nonlinear-wall research runner. Neither level sets
approved_for_nltha, and a finished solve is not engineering acceptance.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import shutil
from pathlib import Path
import sys
import time
import traceback

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json
from components.model import beam_axial_release
from components.model.lintel_beam_hinge import HINGE_STIFFNESS_FACTORS as HINGE_STIFFNESS
from components.sections.coupling_beam_hinge import PINCHING
from components.nbc105.clause_05_dynamic_characteristics import DRIFT_LIMITS
from components.shared import disk_space
from components.shared.file_hashing import sha256_file
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE

STATE = "DAMPED_OUTRIGGER"
SCOPE = "RESEARCH_NLTHA_NOT_ENGINEERING_ACCEPTANCE"
DEVICE_TAG_BASE = 710000
LEVELS = ("ELASTIC_TOWER", "NONLINEAR_RC")
HOSTS = ("REPLACE", "RETAIN")
# Property bounds used by the linked sizing study; not a test-based qualification.
CD_FACTORS = (0.85, 1.0, 1.15)
MAX_DT_S = 0.01
# FACTOR_ONCE forms the tangent on its first step and keeps that factorization.
METHODS = {
    "NEWTON": ("Newton",),
    "KRYLOV": ("KrylovNewton", "-maxDim", 5),
    "FACTOR_ONCE": ("ModifiedNewton", "-factorOnce"),
}
MAX_SUBDIVISION = 5
# Choices of the nonlinear RC level. Confinement follows the NBC 105 Annex A 4.3 minimum hoops, an assumption.
CORES = {"CONFINED": dict(column_core_confinement="LITERATURE_CONSISTENT", column_core_model="Concrete04"),
         "UNCONFINED": dict(column_core_confinement="UNCONFINED")}
COUPLING = ("HINGE", "WALL_ELEMENTS")
BOUNDARIES = ("ALL_ENDS", "END_ZONES", "WEB")
REINFORCEMENT = ("DESIGNED", "TEMPLATE")
BRACES = ("BUCKLING", "YIELD_ONLY")
RECOVERY = ("KRYLOV_ONLY", "KRYLOV_FIRST")
BEAM_CORES = {"CONFINED": "LITERATURE_CONSISTENT", "UNCONFINED": ""}
HINGE_BASIS = "TBI"
# Coupling-beam hinge stiffness before yield, as a multiple of the beam stiffness, for every M0 to M6 run.
# [REF docs/validation/20261223_WALL_TANGENT/README.md]
HINGE_START = 20.0
# Largest accepted change of any displacement (m) in the last iteration of a step.
# 1e-5 gave the nonlinear RC response of 1e-6 without its stalls. [REF docs/validation/20261223_NLTHA_SPEED/README.md]
TOLERANCES = (1e-7, 1e-6, 1e-5)
TOLERANCE = {"ELASTIC_TOWER": 1e-7, "NONLINEAR_RC": 1e-5}
# Time step (s) when none is given. None keeps the step of the record. Floor accelerations of the nonlinear RC model
# need the smaller step. [REF docs/validation/20261223_NLTHA_SPEED/README.md]
STEP_S = {"ELASTIC_TOWER": None, "NONLINEAR_RC": 0.005}


def analysis_clock(record_a, record_b, duration_s=0.0, dt_s=None, start_s=0.0):
    """Return (dt, steps, end, full). Zero duration means the longer of the two components.

    The end counts from ``start_s``, the second of the record at which the run begins.

    [REF docs/source/components/nonlinear_time_history/damped_outrigger.py.md]
    """
    full = max(float(record_a["duration"]), float(record_b["duration"]))
    limit = min(MAX_DT_S, float(record_a["dt"]), float(record_b["dt"]))
    dt = limit if dt_s is None else float(dt_s)
    duration = float(duration_s)
    if not math.isfinite(dt) or not 0 < dt <= limit + 1e-12:
        raise ValueError(f"The time step must be positive and at most {limit:g} s for this pair.")
    if not math.isfinite(duration) or duration < 0:
        raise ValueError("Duration must be zero (full record) or a positive number of seconds.")
    start = float(start_s)
    if not 0 <= start < full:
        raise ValueError("The start must lie inside the record.")
    left = full - start
    end = left if duration == 0 else min(duration, left)
    steps = math.ceil(end / dt - 1e-9)
    return dt, steps, steps * dt, full


def select_devices(case, review, *, cd=None, cd_factor=1.0):
    """Bind the reviewed inverted-V legs to this exact model. An empty proposal means no FVDs.

    [REF docs/source/components/nonlinear_time_history/damped_outrigger.py.md]
    """
    from components.ui.opensees_studio_inputs import _identity

    if review["identity"] != _identity(case):
        raise ValueError("The FVD sizing review belongs to another model. Recheck sizing first.")
    if cd_factor not in CD_FACTORS:
        raise ValueError("Choose a Cd factor of " + ", ".join(map(str, CD_FACTORS)) + ".")
    layout = (json.loads(case.config_path.read_bytes()).get("outrigger_layout") or {})
    if layout.get("damped") and not review["proposed"]:
        raise ValueError(f"{layout.get('variant')} is a damped layout but its sizing review lists no FVD legs.")
    if not layout.get("damped"):
        return []
    sizes = {row["cd"] for row in review["grid"] if row["eligible"]}
    rows = []
    for number, leg in enumerate(review["proposed"], 1):
        p = dict(leg["parameters"])
        nominal = p["Cd"] if cd is None else float(cd)
        if nominal not in sizes:
            raise ValueError(f"Cd {nominal:g} did not pass the linked sizing grid for this layout family.")
        p["Cd"] = nominal * cd_factor
        rows.append(dict(leg, kind="FVD", tag=DEVICE_TAG_BASE + number, nominal_cd=nominal, cd_factor=cd_factor, parameters=p))
    return rows


def _nominated_quick_devices(case, review, plan):
    """Use the unqualified Depth650 nomination only for published sizing windows.

    The empty grid is never converted to a positive qualification. A failed or stale
    grid cannot enter here. Full records continue to require an eligible size.
    """
    from components.model.damper_hosts import trial_hosts
    from components.ui.opensees_studio_inputs import _identity

    cfg = json.loads(case.config_path.read_bytes())
    name = cfg.get("outrigger_layout", {}).get("variant")
    count = {"M2": 20, "M4": 20, "M6": 40}.get(name)
    if (not count or cfg.get("member_scope", {}).get("study") != "Depth650_4000"
            or review.get("layout") != name or review.get("identity") != _identity(case)
            or review.get("grid") != [] or review.get("active") is not False
            or not plan.get("peak_window") or plan.get("level") != "NONLINEAR_RC"
            or plan.get("host_policy") != "REPLACE" or plan["cd_factor"] != 1.
            or plan["cd"] not in (None, 5200.)):
        raise ValueError("Unqualified device nomination is valid only for the fixed Depth650 quick check.")
    hosts = trial_hosts(case.root, case.model_sha256, case.config_sha256, cfg)
    legs = review["proposed"]
    if len(legs) != count or sorted(str(d["source_frame"]) for d in legs) != sorted(hosts):
        raise ValueError("Proposed FVDs do not replace the assigned hosts.")
    devices = []
    for n, leg in enumerate(legs, 1):
        params = leg["parameters"]
        if (params["Cd"] != 5200 or params["alpha"] != .4 or params.get("LGap", 0) != 0
                or not math.isclose(params["K"], 362478.46104403114, rel_tol=1e-10)):
            raise ValueError("Unexpected FVD parameters in numerical study.")
        devices.append(dict(leg, kind="FVD", tag=DEVICE_TAG_BASE+n, nominal_cd=5200., cd_factor=1.))
    if len(set(host_element_tags(case.payload, devices))) != count:
        raise ValueError("Damper and brace inventory mismatch.")
    return devices


def _depth650_rating(rows, events):
    """Check each factor, orientation and earthquake before deriving the numerical grid."""
    from components.sections import fvd_building_sizing as sizing

    counts = {"M2": 20, "M4": 20, "M6": 40}
    expected = {(name, event, direction, factor) for name in counts for event in events
                for direction in ("XY", "YX") for factor in (.85, 1., 1.15)}
    actual = {(r["layout"], r["event"], r["orientation"], r["factor"]) for r in rows}
    if expected != actual or len(actual) != len(rows) or len(rows) != 144:
        raise ValueError("The full model-specific FVD sensitivity matrix is incomplete.")
    if sizing.damper_card() != dict(Cd=5200, K=362478.46104403114, alpha=.4):
        raise ValueError("The reference device has changed.")
    for r in rows:
        if (r["cd"] != 5200 or r["legs"] != counts[r["layout"]] or not 0 <= r["energy_error"] <= 1e-3
                or not all(0 <= r[k] < math.inf for k in
                           ("force_kN", "speed_m_s", "stroke_mm", "drift_X_percent", "drift_Y_percent"))
                or min(r["force_kN"], r["speed_m_s"], r["stroke_mm"]) <= 0):
            raise ValueError("Missing or invalid FVD response in the sizing matrix.")
    return [dict(row, eligible=bool(row["passes"])) for row in sizing.demands(rows)]


def _finished_intervals(queue, models):
    """{(layout, event, direction, part)} that any queue in ``queue`` finished with the present model of its layout.

    [REF docs/source/components/nonlinear_time_history/damped_outrigger.py.md]
    """
    return {(j["layout"], j["pair"], j["direction"], str(j["part"])) for path in sorted(Path(queue).glob("*/Status.json"))
            for j in json.loads(path.read_bytes())["jobs"] if j["status"] == "DONE" and j.get("part") and models.get(j["layout"]) == j["model_sha256"]}


def _depth650_full_review(case, review, plan, digest):
    """Read the separate common sizing study only for the gated full Northridge pair, applied as XY or as YX."""
    from components.nbc105.reinforcement_design import latest_design

    target = make_plan(event="Northridge", orientation=plan["orientation"], level="NONLINEAR_RC", reinforcement="DESIGNED",
                       limit_state="ULS", tolerance=1e-7, dt_s=.0025, damping_percent=2.5, hinge_pinching="TESTED",
                       beam_axial=1e-5, braces="BUCKLING", duration_s=0., start_s=0., peak_window=False)
    queue = case.root.parent / "Nonlinear_Queue"
    path = next((p for p in sorted(queue.glob("*/NumericalSizing.json")) if sha256_file(p) == digest), None)
    if path is None or plan["orientation"] not in ("XY", "YX") or plan != target:
        raise ValueError("The numerical FVD evidence does not match the full requested record.")
    data = json.loads(path.read_bytes())
    name = review["layout"]
    source = data["sources"][name]
    ledger = path.with_name("WindowChecks.csv")
    if (data["batch"] != path.parent.name or data["approval"] is not False
            or data["ledger_sha256"] != sha256_file(ledger)
            or source["model"] != case.model_sha256 or source["config"] != case.config_sha256
            or source["design"] != sha256_file(latest_design(case.root, case.model_sha256))
            or source["links"] != review["proposed"] or review["active"] is not False or review["grid"] != []):
        raise ValueError("The model, scheduled bars, proposed legs or reviewed windows changed.")
    from components.nonlinear_time_history import peak_window
    from components.ui.opensees_studio_inputs import _linked_motions
    status = json.loads(path.with_name("Status.json").read_bytes())
    with ledger.open(encoding="utf-8", newline="") as stream:
        checked = list(csv.DictReader(stream))
    expected = {(f"M{i}", event, axis, str(part)) for i in range(7)
                for event, axis, part in peak_window.RUN_ORDER}
    recorded = {(r["layout"], r["event"], r["orientation"], r["part"]) for r in checked}
    completed = _finished_intervals(queue, {r["layout"]: r["model_sha256"] for r in checked})
    if (status["status"] != "FINISHED" or expected != recorded or expected != completed
            or len(checked) != 133 or len(expected) != 133
            or any(r["job"] != "DONE" or r["screen"] != "MEMBER_SCREEN_ONLY" or r["flags"] != "0"
                   or not r["governing"] or not 0 <= float(r["peak_use"]) <= 1
                   or not math.isclose(float(r["reached_s"]), float(r["duration_s"]), abs_tol=1e-8)
                   or (r["layout"] == name and r["model_sha256"] != case.model_sha256) for r in checked)):
        raise ValueError("Full Northridge requires all 133 matching window screens.")
    records = {r["event"] + "/" + r["component"]: r["source_sha256"] for r in _linked_motions(case)}
    if records != data["motions"]:
        raise ValueError("The paired earthquake records have changed since sizing.")
    grid = _depth650_rating(data["responses"], peak_window.STUDIED)
    if len(grid) != 3 or not all(r["eligible"] for r in grid):
        raise ValueError("The proposed Cd did not meet the common force and stroke checks.")
    return dict(review, grid=grid)


def _verify_nominated_locations(case, name, devices):
    """Compare actual link nodes with the released layout, including the V apex."""
    path = case.root.parent.parent / "Build" / "LegsM2M4M6.csv"
    with path.open(encoding="utf-8-sig", newline="") as stream:
        expected = sorted(
            (r["source"], int(r["i"]), int(r["j"]), int(r["storey"]), r["bay"])
            for r in csv.DictReader(stream)
            if r["layout"] == name and r["model_sha256"] == case.model_sha256
        )
    actual = sorted((str(d["source_frame"]), int(d["node_i"]), int(d["node_j"]),
                     int(d["storey"]), d["bay"]) for d in devices)
    if not expected or actual != expected:
        raise ValueError(f"{name} damper endpoints do not match the released leg schedule.")


def host_element_tags(payload, devices):
    """Solver tags of the steel braces whose bays the FVD legs occupy.

    [REF docs/source/components/nonlinear_time_history/damped_outrigger.py.md]
    """
    wanted = {str(row["source_frame"]) for row in devices}
    found = {}
    for tag, frame in enumerate(payload["frames"], FRAME_SOLVER_TAG_BASE):
        if str(frame["object"]) in wanted:
            if frame["category"] != "BRACE":
                raise ValueError(f"Host {frame['object']} is not a brace.")
            found.setdefault(str(frame["object"]), []).append(tag)
    if set(found) != wanted:
        raise ValueError("Missing host braces: " + ", ".join(sorted(wanted - set(found))))
    return sorted(tag for tags in found.values() for tag in tags)


def install_devices(ops, payload, devices, host_policy):
    """Add the FVD links, and remove their host braces when the layout replaces them.

    Call before gravity so a link starts from zero force. Host self-weight stays as nodal load
    and mass. [REF docs/source/components/nonlinear_time_history/damped_outrigger.py.md]
    """
    from components.sections.devices import add_fvd_link, define_fvd_material

    if host_policy not in HOSTS:
        raise ValueError("Host brace policy must be REPLACE or RETAIN.")
    hosts = host_element_tags(payload, devices) if devices and host_policy == "REPLACE" else []
    missing = set(hosts) - set(ops.getEleTags())
    if missing:
        raise ValueError(f"{len(missing)} host brace elements are not in the assembled model.")
    for tag in hosts:
        ops.remove("element", tag)
    for row in devices:
        p = row["parameters"]
        define_fvd_material(ops, material_tag=row["tag"], K=p["K"], Cd=p["Cd"], alpha=p["alpha"],
                            gap_length=p.get("LGap", 0.0))
        add_fvd_link(ops, element_tag=row["tag"], i_node=row["node_i"], j_node=row["node_j"],
                     material_tag=row["tag"])
    return hosts


def solver_method(method, devices):
    """AUTO picks Krylov with FVDs and one reused factorization for a tower without them.

    [REF docs/source/components/nonlinear_time_history/damped_outrigger.py.md]
    """
    return method if method != "AUTO" else "KRYLOV" if devices else "FACTOR_ONCE"


class Stepper:
    """Advance accepted increments at one fixed tolerance.

    A rejected step is retried with a fresh tangent, then the other solvers, then halved.
    The tolerance is never relaxed. [REF docs/source/components/nonlinear_time_history/damped_outrigger.py.md]
    """

    def __init__(self, ops, method, dt):
        self.ops, self.algorithm, self.dt = ops, METHODS[method], dt
        self.active = None
        self.iterations = self.refreshes = self.subdivisions = 0

    def _try(self, algorithm, dt):
        # A kept factorization belongs to one step size, so the size is part of its key.
        if (algorithm, dt) != self.active:
            self.ops.algorithm(*algorithm)
            self.active = (algorithm, dt)
        code = self.ops.analyze(1, dt)
        self.iterations += max(0, int(self.ops.testIter()))
        return code == 0

    def step(self):
        self._advance(self.dt, 0)

    def _advance(self, dt, depth):
        kept = self.active == (self.algorithm, dt)
        if self._try(self.algorithm, dt):
            return
        self.refreshes += 1
        if kept and "-factorOnce" in self.algorithm:
            self.active = None
            if self._try(self.algorithm, dt):
                return
        for algorithm in (METHODS["KRYLOV"], METHODS["NEWTON"]):
            if algorithm != self.algorithm and self._try(algorithm, dt):
                return
        if depth >= MAX_SUBDIVISION:
            raise RuntimeError(f"No convergence at {self.ops.getTime():g} s with step {dt:g} s.")
        self.subdivisions += 1
        self._advance(dt / 2, depth + 1)
        self._advance(dt / 2, depth + 1)


def _edge_drifts(u, axis, bounds, floor_xyz, heights):
    """Storey drift ratios at both plan edges, including floor rotation."""
    import numpy as np

    perp = 1 - axis
    positions = bounds[:, :, perp]
    sign = -1 if axis == 0 else 1
    upper = u[:, axis, None] + sign * (positions - floor_xyz[:, perp, None]) * u[:, 5, None]
    lower = np.zeros_like(upper)
    lower[1:] = u[:-1, axis, None] + sign * (positions[1:] - floor_xyz[:-1, perp, None]) * u[:-1, 5, None]
    return (upper - lower) / heights[:, None]


def _periods(ops, modes):
    from components.shared.eigen_solver import solve_eigen

    values = list(solve_eigen(ops, modes))
    props = ops.modalProperties("-return")
    periods = [2 * math.pi / math.sqrt(v) for v in values]
    result = dict(periods_s=periods, rayleigh_periods_s=[periods[0], periods[-1]])
    for axis in "XY":
        ratios = props[f"partiMassRatiosCumuM{axis}"]
        result[f"mass_{axis}_percent"] = float(ratios[-1])
        result[f"Tn90_{axis}_s"] = next((t for t, r in zip(periods, ratios) if r >= 90), None)
    return result


def run_elastic_tower(case, plan, devices, records, out):
    """Integrate one orientation with the FVDs as the only nonlinear elements.

    [REF NBC105-2025 §9.3.1, printed pp. 45–46 (3D, gravity, P-Delta)] [REF docs/source/components/nonlinear_time_history/damped_outrigger.py.md]
    """
    import numpy as np
    import openseespy.opensees as ops
    from components.gravity.solver_stack import run_gravity_stage
    from components.model.analysis_basis import rayleigh_coefficients
    from components.model.assembly import build_complete_model
    from components.model.support_case_contract import PROJECT_PRIMARY_32
    from components.nbc105.constants import GRAVITY_M_S2
    from components.shared.response_recorders import append_base_shear, support_resultants
    from components.shared.runtime_utilities import add_path_excitation

    started = time.perf_counter()
    status = out / "Progress.json"
    dt, steps, end, full = analysis_clock(*records, plan["duration_s"], plan.get("dt_s"))
    state = plan["limit_state"]
    os.environ.update(OPENSEES_SUPPORT_CASE="PHYSICAL_32", OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED",
                      OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE")

    def report(stage, **values):
        row = dict(status=stage, orientation=plan["orientation"], event=plan["event"], target_s=end, **values)
        atomic_json(status, row)
        print("[PROGRESS]", json.dumps(row), flush=True)

    report("BUILDING")
    native = build_complete_model(case.root, limit_state=state, preload=False, element_map_output=out / "Element_Map.json",
                                  damper_hosts="KEEP")
    if native["geometric_transformation"] != "PDelta" or native["fvd_parameters"]:
        raise ValueError("The tower needs P-Delta transformations and no other active device file.")
    hosts = install_devices(ops, case.payload, devices, plan["host_policy"])
    report("GRAVITY")
    supports = sorted(PROJECT_PRIMARY_32)
    gravity = run_gravity_stage(ops, supports, native["applied_vertical_load_kN"], model_nodes=ops.getNodeTags(),
                                nsteps=10, system="UmfPack")
    if not gravity["gravity_frozen"]:
        raise RuntimeError("Gravity did not freeze.")
    atomic_json(out / "Gravity.json", gravity)
    report("MODAL")
    modal = _periods(ops, plan["modes"])
    zeta = plan["damping_percent"] / 100
    alpha_m, beta_kc = rayleigh_coefficients(*modal["rayleigh_periods_s"], zeta)
    modal.update(damping_ratio=zeta, alpha_m=alpha_m, beta_kc=beta_kc, limit_state=state,
                 model_sha256=case.model_sha256, removed_hosts=hosts)
    atomic_json(out / "Modal.json", modal)

    def device_values(name):
        return np.array([float(ops.eleResponse(r["tag"], name)[0]) for r in devices])

    force0 = device_values("basicForce")
    length0 = device_values("basicDeformation")
    if devices and max(abs(force0)) >= 1e-3:
        raise RuntimeError("An FVD carries force after gravity.")
    base0 = support_resultants(ops, supports)
    floors = sorted(case.payload["diaphragms"], key=lambda f: f["master_xyz"][2])
    masters = [f["master_tag"] for f in floors]
    floor_xyz = np.array([f["master_xyz"] for f in floors])
    heights = np.diff(floor_xyz[:, 2], prepend=case.payload["base_z_m"])
    plan_xy = [np.array([case.payload["nodes"][str(n)] for n in f["slave_node_tags"]
                         if str(n) in case.payload["nodes"]])[:, :2] for f in floors]
    bounds = np.array([[xy.min(0), xy.max(0)] for xy in plan_xy])
    u0 = np.array([ops.nodeDisp(n) for n in masters])
    from components.nonlinear_time_history.full_recorders import FullRecorders, LiveTable
    from components.nbc105.wall_section_actions import wall_elements
    walls = wall_elements(ops, case.payload, json.loads((out / "Element_Map.json").read_bytes()))
    recorders = FullRecorders(ops, case.payload, out, supports=supports, devices=devices,
                              wall_tags=[tag for parts in walls.values() for tag in parts])
    recorders.sample(0.0)
    # The same member forces as in the nonlinear model, so an elastic and a nonlinear run can be laid side by side.
    from components.nonlinear_time_history.member_histories import MemberHistories
    from components.nonlinear_time_history.wall_coupling_checks import PierForces
    piers = PierForces(ops, case.payload, case.model_sha256, json.loads((out / "Element_Map.json").read_bytes()), out)
    piers.sample(0.0)
    members = MemberHistories(ops, out, frames=recorders.frames, source=recorders.source, piers=piers, elastic=True)
    members.sample(0.0)
    # Rayleigh damping skips the FVD links: twoNodeLink is created without -doRayleigh.
    ops.rayleigh(alpha_m, 0.0, 0.0, beta_kc)
    for direction, row in enumerate(records, 1):
        add_path_excitation(ops, direction=direction, dt=row["dt"], file_path=Path(row["samples_path"]),
                            factor=GRAVITY_M_S2)
    ops.wipeAnalysis()
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test("NormDispIncr", plan["tolerance"], 40)
    ops.algorithm("Newton")
    ops.integrator("Newmark", 0.5, 0.25)
    ops.analysis("Transient")
    ground = [(np.arange(r["npts"]) * r["dt"], np.loadtxt(r["samples_path"]) * GRAVITY_M_S2) for r in records]
    from components.nonlinear_time_history.damping_regions import classify_elements
    from components.nonlinear_time_history.energy_balance import EnergyBalanceRecorder, work_groups

    groups = classify_elements(ops, extra_excluded_tags=[r["tag"] for r in devices])
    from components.nonlinear_time_history import member_energy

    member_kinds = member_energy.kinds(recorders)
    energy_balance = EnergyBalanceRecorder(
        ops, **work_groups(groups, devices), alpha_m=alpha_m, beta_k=beta_kc,
        append_only_history=True, kinds=member_kinds, ground_accel={axis + 1: (lambda t, g=g: float(np.interp(t, *g, right=0.0)))
                                                for axis, g in enumerate(ground)})
    energy_balance.start(0.0)
    count = len(floors)
    peak = {key: np.zeros((2, count, 2)) if key == "drift" else np.zeros((2, count)) for key in ("drift", "accel", "disp")}
    spring_k = np.array([r["parameters"]["K"] for r in devices])
    force_peak, stroke_peak, speed_peak, energy = (np.zeros(len(devices)) for _ in range(4))
    last_force, last_stroke = np.zeros(len(devices)), np.zeros(len(devices))
    shear_peak = np.zeros(2)
    method = solver_method(plan["method"], devices)
    stepper = Stepper(ops, method, dt)
    solver_s, last_print = 0.0, 0.0
    drift = [None, None]
    from components.nonlinear_time_history.pilot_control import PilotControl
    with PilotControl(out / "Control", event=plan["event"], orientation=plan["orientation"]) as control, \
         (out / "Story_and_Base_History.csv").open("w", newline="", encoding="utf-8") as g, \
         (out / "Device_History.csv").open("w", newline="", encoding="utf-8") as d:
        writers = [None, None]
        for step in range(1, steps + 1):
            control.boundary("STEP", time_s=float(ops.getTime()), streams=(g, d), target_s=steps * dt)
            tick = time.perf_counter()
            try:
                stepper.step()
            except RuntimeError as error:
                report("FAILED_STEP", accepted_steps=step - 1, accepted_s=float(ops.getTime()), reason=str(error))
                raise
            solver_s += time.perf_counter() - tick
            t = float(ops.getTime())
            if not math.isclose(t, step * dt, rel_tol=0, abs_tol=1e-7):
                raise RuntimeError(f"The solver clock reads {t:g} s at step {step}.")
            u = np.array([ops.nodeDisp(n) for n in masters]) - u0
            a = np.array([ops.nodeAccel(n) for n in masters])
            force = device_values("basicForce")
            stroke = device_values("basicDeformation") - length0 - (force - force0) / spring_k
            energy += 0.5 * (force + last_force) * (stroke - last_stroke)
            speed = abs(stroke - last_stroke) / dt
            force_peak, stroke_peak, speed_peak = (np.maximum(p, abs(v)) for p, v in
                                                   ((force_peak, force), (stroke_peak, stroke), (speed_peak, speed)))
            last_force, last_stroke = force, stroke
            row = dict(time_s=t)
            append_base_shear(row, ops, supports, base0)
            for axis, name in enumerate("XY"):
                drift[axis] = _edge_drifts(u, axis, bounds, floor_xyz, heights)
                total = a[:, axis] + np.interp(t, *ground[axis], right=0.0)
                peak["drift"][axis] = np.maximum(peak["drift"][axis], abs(drift[axis]))
                peak["accel"][axis] = np.maximum(peak["accel"][axis], abs(total))
                peak["disp"][axis] = np.maximum(peak["disp"][axis], abs(u[:, axis]))
                shear_peak[axis] = max(shear_peak[axis], abs(row[f"base_shear_{name}_kN"]))
                for k in range(count):
                    row.update({f"S{k+1}_{name}_disp_m": u[k, axis], f"S{k+1}_{name}_absolute_accel_m_s2": total[k],
                                f"S{k+1}_{name}_edge1_drift": drift[axis][k, 0],
                                f"S{k+1}_{name}_edge2_drift": drift[axis][k, 1]})
            recorders.sample(t)
            piers.sample(t)
            members.sample(t)
            energy_balance.step(t)
            links = dict(time_s=t)
            for r, f, s in zip(devices, force, stroke):
                links.update({f"{r['tag']}_force_kN": f, f"{r['tag']}_piston_stroke_m": s})
            if not all(math.isfinite(v) for v in (*row.values(), *links.values())):
                raise RuntimeError(f"Nonfinite response at {t:g} s.")
            for index, (stream, values) in enumerate(((g, row), (d, links))):
                if writers[index] is None:
                    writers[index] = csv.DictWriter(stream, list(values))
                    writers[index].writeheader()
                writers[index].writerow(values)
            if step == steps or time.perf_counter() - last_print > 5:
                last_print = time.perf_counter()
                g.flush()
                d.flush()
                rate = solver_s / step
                report("RUNNING", accepted_steps=step, accepted_s=t, solver_seconds=solver_s,
                       seconds_per_step=rate, remaining_hours=rate * (steps - step) / 3600,
                       iterations=stepper.iterations, tangent_refreshes=stepper.refreshes,
                       subdivisions=stepper.subdivisions,
                       peak_drift={n: float(peak["drift"][i].max()) for i, n in enumerate("XY")})
    recorders.close()
    members.close()
    piers.save()
    balance = energy_balance.write(out)
    kind_table = LiveTable(out / member_energy.KINDS)
    for row in energy_balance.kind_rows:
        kind_table.add([row])
    kind_table.close()
    member_energy.write(out, energy_balance.member_energy(), member_kinds, recorders)
    ops.wipe()
    limit = DRIFT_LIMITS[state]
    complete = end >= full - 1e-9
    result = dict(
        status="COMPLETED_FULL_RECORD" if complete else "COMPLETED_TRUNCATED_TRIAL", scope=SCOPE,
        level="ELASTIC_TOWER", event=plan["event"], orientation=plan["orientation"], limit_state=state,
        model_sha256=case.model_sha256, method=method, tolerance=plan["tolerance"], dt_s=dt,
        accepted_steps=steps, accepted_s=end, record_s=full, devices=len(devices), hosts_removed=len(hosts),
        energy_balance={k: balance.get(k) for k in ("status", "max_relative_error")},
        drift_limit=limit, drift_screen={}, base_shear_peak_kN=dict(zip("XY", map(float, shear_peak))),
        end_drift={n: float(abs(drift[i]).max()) for i, n in enumerate("XY")},
        storey_peaks=[dict(storey=k + 1, **{f"{n}_{key}": float(peak[key][i][k].max()) for i, n in enumerate("XY")
                                            for key in ("drift", "accel", "disp")}) for k in range(count)],
        device_peaks=[dict(tag=r["tag"], storey=r["storey"], axis=r["axis"], bay=r["bay"], Cd=r["parameters"]["Cd"],
                           force_kN=float(force_peak[i]), stroke_mm=float(1000 * stroke_peak[i]),
                           speed_m_s=float(speed_peak[i]), energy_kJ=float(energy[i])) for i, r in enumerate(devices)],
        solver_seconds=solver_s, elapsed_s=time.perf_counter() - started, iterations=stepper.iterations,
        tangent_refreshes=stepper.refreshes, subdivisions=stepper.subdivisions)
    for i, name in enumerate("XY"):
        value = float(peak["drift"][i].max())
        storey = int(np.argmax(peak["drift"][i].max(axis=1))) + 1
        verdict = "ABOVE_LIMIT" if value > limit else "BELOW_LIMIT" if complete else "PARTIAL_RECORD"
        result["drift_screen"][name] = dict(ratio=value, storey=storey, screen=verdict)
    return result


def coupling_demand_saved(root, model_sha256, limit_state):
    """True when an earlier run of this model saved the elastic coupling-beam shear. Its solution needs the most memory.

    [REF docs/source/components/nonlinear_time_history/damped_outrigger.py.md]
    """
    name = f"{limit_state}_{HINGE_BASIS}_{str(model_sha256)[:12]}_*.json"
    return any((runs_folder(root) / "Coupling_Beam_Demand").glob(name))


def coupling_demand(case, limit_state, site=None):
    """Elastic coupling-beam shear of this exact model, solved once and reused. Sizes the hinges only.

    [REF docs/source/components/model/lintel_demand_opensees.py.md]
    """
    from components.model.lintel_beam_hinge import lintel_objects, validate_modal_demand
    from components.model.lintel_demand_opensees import lintel_geometry, run_lintel_demand

    spectrum = dict(limit_state=limit_state, soil="C", Z=0.35, I=1.0, rmu=3.5, omegau=1.4, omegas=1.2, damping=0.05)
    folder = runs_folder(case.root) / "Coupling_Beam_Demand"
    if site and any(spectrum[key] != value for key, value in site.items()):
        import hashlib
        spectrum.update(site)
        folder /= hashlib.sha256(json.dumps(spectrum, sort_keys=True).encode()).hexdigest()[:16]
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{limit_state}_{HINGE_BASIS}_{case.model_sha256[:12]}_{case.config_sha256[:12]}.json"
    if path.is_file():
        try:
            saved = json.loads(path.read_bytes())
            validate_modal_demand(saved, model_dir=case.root, basis=HINGE_BASIS, limit_state=limit_state,
                                  support_case="PHYSICAL_32", mass_policy="SOURCE_DISTRIBUTED")
            # Files before 24 December 2026 carry a fixed 0.6 m beam and 55.8 MPa instead of the sizes of the model.
            if saved["geometry"] == lintel_geometry(case.payload, lintel_objects()):
                return path
        except ValueError:
            pass
    print("[COUPLING BEAMS] Solving elastic shear for hinge sizing", flush=True)
    result = run_lintel_demand(case.root, spectrum, basis=HINGE_BASIS, nmodes=40)
    validate_modal_demand(result, model_dir=case.root, basis=HINGE_BASIS, limit_state=limit_state,
                          support_case="PHYSICAL_32", mass_policy="SOURCE_DISTRIBUTED")
    atomic_json(path, result)
    return path


def _depth650_boundaries(case, payload, design):
    """Require a current Fe550/P36 schedule before constructing any nonlinear walls.

    [REF docs/source/components/nonlinear_time_history/damped_outrigger.py.md]
    """
    from components.nbc105.slab550_setup import check_schedule
    from components.nonlinear_time_history.wall_boundary_mapping import designed_boundary_manifest

    if (design.get("model_sha256") != case.model_sha256
            or design.get("config_sha256") != case.config_sha256
            or design.get("steel_fy_MPa") != 550 or not design.get("beams") or not design.get("columns")
            or len(design.get("coupling_beams", ())) != 100):
        raise ValueError("Depth650_4000 requires the full Fe550 schedule for this model and config.")
    check_schedule(design.get("walls", []))
    return designed_boundary_manifest(payload, case.model_sha256, design["walls"])


def run_nonlinear_rc(case, plan, devices, records, out, *, linear_reference=None):
    """Send the same devices to the confined-frame and nonlinear-wall research runner.

    [REF docs/source/components/nonlinear_time_history/building_exploratory.py.md]
    """
    from components.nonlinear_time_history import building_exploratory, pardiso_system

    dt, _, end, full = analysis_clock(*records, plan["duration_s"], plan.get("dt_s"), plan.get("start_s", 0.0))
    pair = records if plan["orientation"] == "XY" else records[::-1]
    config = dict(
        model_folder=str(case.root), output_dir=str(out / "NONLINEAR_RC"), x_path=pair[0]["source"],
        y_path=pair[1]["source"], dt_s=dt, duration_s=None if end >= full - 1e-9 else end, scale=1.0,
        record_start_s=plan.get("start_s", 0.0),
        orientations=[plan["orientation"]], limit_state=plan["limit_state"], tracked_frame_tag=FRAME_SOLVER_TAG_BASE,
        nonlinear_walls=True, material_basis="PEER_2015_12_SINGLE_SOURCE", steelmpf_transition="PEER_APPENDIX_EXACT",
        gravity_system="UmfPack", transient_system="Pardiso" if pardiso_system.library() else "UmfPack",
        inherent_damping_ratio=plan["damping_percent"] / 100,
        inherent_damping_five_percent=plan["damping_percent"] > 2.5,
        recovery_strategy=plan["recovery"], convergence_tolerance=plan["tolerance"], final_relaxed_tolerance=None,
        pair_id=plan["event"], expected_model_sha256=case.model_sha256,
        supplemental_fvd=dict(devices=devices, host_policy=plan["host_policy"]))
    from components.nonlinear_time_history import wall_coupling_checks

    config.update(CORES[plan["column_core"]], beam_core_confinement=BEAM_CORES[plan["beam_core"]],
                  wall_coupling_checks=True, full_recorders=True, member_histories=True,
                  all_members_nonlinear=(plan["reinforcement"], plan["wall_boundaries"], plan["braces"]) == ("DESIGNED", "ALL_ENDS", "BUCKLING"), energy_balance=True, brace_model=plan["braces"])
    payload = json.loads(case.model_path.read_text(encoding="utf-8-sig"))
    # A P36 model without the selected design can omit all steel shells from
    # the nonlinear domain even when the gravity weight includes the steel.
    # [REF docs/validation/FLOOR_TRANSFER.md]
    plated_550 = any(s.get("properties", {}).get("steel_plate_m") == .036
                     for s in payload.get("shells", ())) and any(
        f.get("properties", {}).get("section") == "Beam 550*1000" for f in payload.get("frames", ()))
    settings = json.loads(case.config_path.read_bytes())
    depth650 = settings.get("member_scope", {}).get("study") == "Depth650_4000"
    if depth650 and plan["reinforcement"] != "DESIGNED":
        raise ValueError("Depth650_4000 requires designed P36 reinforcement.")
    if plated_550 and plan["reinforcement"] != "DESIGNED":
        raise ValueError("The 550/P36 nonlinear study needs the matching reinforcement to install its plate.")
    design = None
    if plan["reinforcement"] == "DESIGNED":
        from components.nbc105.reinforcement_design import DESIGN, latest_design, run as run_design
        from components.nonlinear_time_history.designed_reinforcement import coupling_beam_demand, load_design

        saved = latest_design(case.root, case.model_sha256)
        if (plated_550 or depth650) and not saved:
            raise ValueError("No matched P36 common reinforcement schedule. Check all seven layouts before histories.")
        saved = saved or run_design(case.root)[0] / DESIGN
        shutil.copyfile(saved, out / DESIGN)
        design = load_design(out / DESIGN, case.model_sha256)
        if depth650:
            boundaries = _depth650_boundaries(case, payload, design)
        if plated_550:
            from components.nbc105.slab550_setup import check_schedule
            from components.nonlinear_time_history import wall_steel_plates
            check_schedule(design["walls"])
            if not hasattr(wall_steel_plates, "nonlinear_concrete"):
                raise ValueError("Use a P36 runtime with net nonlinear wall sections before starting histories.")
        if linear_reference and (len(set(design["combinations"])) != 49 or len(design["coupling_beams"]) != 100
                                 or any(sum(name.startswith(prefix) for name in design["combinations"]) != count
                                        for prefix, count in (("ESM_ULS_", 16), ("MRSM_ULS_", 16),
                                                              ("ESM_SLS_", 8), ("MRSM_SLS_", 8)))):
            raise ValueError("Rebuild the R90 design with both ESM and MRSM at ULS and SLS.")
        config.update(reinforcement_design=str(out / DESIGN), expected_reinforcement_sha256=sha256_file(out / DESIGN))
    if plan["wall_boundaries"] != "WEB":
        from components.nonlinear_time_history.wall_boundary_mapping import node_derived_manifest

        manifest = out / "Wall_Boundary_Zones.json"
        atomic_json(manifest, boundaries if depth650 else node_derived_manifest(payload, case.model_sha256))
        config.update(wall_boundary_manifest=str(manifest), expected_boundary_sha256=sha256_file(manifest))
    switches = dict(OPENSEES_SUPPORT_CASE="PHYSICAL_32", OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED",
                    OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE", OPENSEES_LINTEL_BEAM_HINGE="", OPENSEES_LINTEL_DEMAND_JSON="",
                    OPENSEES_CONFINE_ALL_WALL_ENDS="1" if plan["wall_boundaries"] == "ALL_ENDS" else "",
                    OPENSEES_LINTEL_HINGE_STIFFNESS=f"{plan['hinge_stiffness']:g}",
                    OPENSEES_LINTEL_HINGE_PINCHING=plan.get("hinge_pinching", "NONE"))     # not named before the pinching was added
    # A plan saved before 24 December 2026 has no choice and keeps the beams it was run with.
    switches[beam_axial_release.SETTING] = repr(plan.get("beam_axial", beam_axial_release.HELD))
    config["beam_axial_stiffness_ratio"] = plan.get("beam_axial", beam_axial_release.HELD)
    previous = {key: os.environ.get(key) for key in switches}
    os.environ.update(switches)
    hinges = None
    try:
        if plan["coupling_beams"] == "HINGE":
            demand = coupling_demand(case, plan["limit_state"], (linear_reference or {}).get("site"))
            if design:
                strengths = coupling_beam_demand(design, payload, json.loads(demand.read_bytes()))
                demand = out / "Coupling_Beam_Strength.json"
                atomic_json(demand, strengths)
            hinges = wall_coupling_checks.hinge_plan(payload, HINGE_BASIS, demand, case.root, plan["limit_state"])
            os.environ.update(OPENSEES_LINTEL_BEAM_HINGE=HINGE_BASIS, OPENSEES_LINTEL_DEMAND_JSON=str(demand))
            config["coupling_beam_hinge_stiffness_factor"] = plan["hinge_stiffness"]
            config["coupling_beam_hinge_pinching"] = switches["OPENSEES_LINTEL_HINGE_PINCHING"]
            config["coupling_beam_demand_sha256"] = sha256_file(demand)
        (out / "NONLINEAR_RC").mkdir()
        config["live_control_folder"] = str((out / "Control").resolve())
        config["base_motion_audit"] = True
        config["requested_frame_cores"] = {"BEAM": plan["beam_core"] == "CONFINED",
                                           "COLUMN": plan["column_core"] == "CONFINED"}
        atomic_json(out / "Nonlinear_RC_Config.json", config)
        summary = building_exploratory.run(config)
    finally:
        for key, value in previous.items():
            os.environ.pop(key, None) if value is None else os.environ.__setitem__(key, value)
    checks = wall_coupling_checks.review(payload, case.model_sha256, out / "NONLINEAR_RC" / plan["orientation"], plan=hinges,
                                         material_basis=config["material_basis"], complete=end >= full - 1e-9, design=design)
    return dict(status="NONLINEAR_RC_PROCESS_FINISHED", level="NONLINEAR_RC", scope=SCOPE, event=plan["event"],
                orientation=plan["orientation"], limit_state=plan["limit_state"], model_sha256=case.model_sha256,
                devices=len(devices), results=str(out / "NONLINEAR_RC"), column_core=plan["column_core"],
                beam_core=plan["beam_core"], coupling_beams=plan["coupling_beams"], hinge_stiffness=plan["hinge_stiffness"], hinge_pinching=switches["OPENSEES_LINTEL_HINGE_PINCHING"], beam_axial=config["beam_axial_stiffness_ratio"], wall_boundaries=plan["wall_boundaries"],
                reinforcement=plan["reinforcement"], braces=plan["braces"], wall_checks=checks["summary"],
                summary=summary if isinstance(summary, dict) else None)


def partial_checks(out, *, save=True):
    """Wall and coupling-beam checks of a run that did not finish, from the peaks it has saved.

    [REF docs/source/components/nonlinear_time_history/damped_outrigger.py.md]
    """
    from components.nonlinear_time_history import wall_coupling_checks
    from components.ui.opensees_studio_case import load_case

    out = Path(out)
    inputs = json.loads((out / "Inputs.json").read_bytes())
    plan = inputs["plan"]
    linear_reference = inputs.get("linear_reference")
    config = json.loads((out / "Nonlinear_RC_Config.json").read_bytes())
    case = load_case(Path(config["model_folder"]))
    if case.model_sha256 != config["expected_model_sha256"]:
        raise ValueError("The model changed after this run was started.")
    payload = json.loads(case.model_path.read_text(encoding="utf-8-sig"))
    design = hinges = None
    if config.get("reinforcement_design"):
        from components.nbc105.reinforcement_design import DESIGN
        from components.nonlinear_time_history.designed_reinforcement import load_design

        design = load_design(out / DESIGN, case.model_sha256)
    if plan["coupling_beams"] == "HINGE":
        demand = out / "Coupling_Beam_Strength.json" if design else coupling_demand(case, plan["limit_state"], (linear_reference or {}).get("site"))
        hinges = wall_coupling_checks.hinge_plan(payload, HINGE_BASIS, demand, case.root, plan["limit_state"])
    return wall_coupling_checks.review(payload, case.model_sha256, out / "NONLINEAR_RC" / plan["orientation"], plan=hinges,
                                       material_basis=config["material_basis"], complete=False, design=design, save=save)


def make_plan(*, event, orientation, limit_state, duration_s=0.0, dt_s=None, method="AUTO",
              host_policy="REPLACE", level="ELASTIC_TOWER", damping_percent=2.5, modes=40, tolerance=None,
              cd=None, cd_factor=1.0, column_core="CONFINED", beam_core="CONFINED",
              coupling_beams="HINGE", wall_boundaries="ALL_ENDS", reinforcement="TEMPLATE",
              braces="BUCKLING", recovery="KRYLOV_ONLY", hinge_stiffness=HINGE_START, hinge_pinching=PINCHING[0], beam_axial=beam_axial_release.START,
              start_s=0.0, peak_window=False, peak_part=1):
    """Validate the run choices shared by the command line and the Studio form.

    ``peak_window`` leaves the start and the length to the records: a short trial over the seconds with the largest demands. Some pairs have
    a second piece, ``peak_part`` 2.

    [REF NBC105-2025 §8.1.1, printed p. 42 (5% cap on linear viscous damping)] [REF docs/source/components/nonlinear_time_history/damped_outrigger.py.md]
    """
    for value, choices, label in ((orientation, ("XY", "YX"), "orientation"), (limit_state, tuple(DRIFT_LIMITS), "limit state"),
                                  (method, ("AUTO", *METHODS), "solver method"), (host_policy, HOSTS, "host policy"),
                                  (level, LEVELS, "model level"), (column_core, tuple(CORES), "column core"),
                                  (beam_core, tuple(BEAM_CORES), "beam core"),
                                  (coupling_beams, COUPLING, "coupling-beam model"), (wall_boundaries, BOUNDARIES, "wall boundary zones"),
                                  (reinforcement, REINFORCEMENT, "reinforcement"), (braces, BRACES, "steel-brace model"),
                                  (recovery, RECOVERY, "nonlinear solver sequence"), (hinge_pinching, PINCHING, "coupling-beam hinge pinching")):
        if value not in choices:
            raise ValueError(f"Choose {label} from " + ", ".join(choices) + ".")
    if level == "NONLINEAR_RC" and beam_core == "CONFINED" and column_core != "CONFINED":
        raise ValueError("Confined beam cores need confined column cores.")
    if level == "NONLINEAR_RC" and reinforcement == "DESIGNED" and (wall_boundaries == "WEB" or coupling_beams != "HINGE"):
        raise ValueError("The designed reinforcement needs wall end zones and coupling-beam hinges.")
    start_s = float(start_s)
    if not 0 <= start_s < float("inf") or (start_s and not float(duration_s) > 0):
        raise ValueError("A later start needs a positive start second and a length in seconds.")
    if (start_s or peak_window) and level != "NONLINEAR_RC":
        raise ValueError("A later start is available for the nonlinear building only.")
    if peak_window and (start_s or float(duration_s)):
        raise ValueError("The peak window sets the start and the length itself. Leave both at zero.")
    if int(peak_part) not in (1, 2) or (int(peak_part) == 2 and not peak_window):
        raise ValueError("The part is 1 or 2 and belongs to a trial over the peak window.")
    if hinge_pinching in ("TRIAL", "D80_FIT") and (level != "NONLINEAR_RC" or coupling_beams != "HINGE"):
        raise ValueError("Trial pinching requires nonlinear RC with hinged coupling beams.")
    if hinge_stiffness not in HINGE_STIFFNESS:
        raise ValueError("Choose a hinge stiffness factor of " + " or ".join(f"{v:g}" for v in HINGE_STIFFNESS) + ".")
    if not 0 < float(damping_percent) <= 5:
        raise ValueError("Inherent damping must be above 0% and at most 5% (NBC 105:2025 §8.1.1).")
    tolerance = TOLERANCE[level] if tolerance is None else tolerance
    dt_s = STEP_S[level] if dt_s is None else float(dt_s)
    if float(tolerance) not in TOLERANCES:
        raise ValueError("Choose a displacement-increment tolerance of " + ", ".join(f"{v:g}" for v in TOLERANCES) + ".")
    return dict(event=event, orientation=orientation, limit_state=limit_state, duration_s=float(duration_s),
                dt_s=dt_s, method=method, host_policy=host_policy, level=level, damping_percent=float(damping_percent),
                modes=int(modes), tolerance=float(tolerance), cd=cd, cd_factor=float(cd_factor), column_core=column_core, beam_core=beam_core,
                coupling_beams=coupling_beams, wall_boundaries=wall_boundaries, reinforcement=reinforcement, braces=braces, recovery=recovery,
                hinge_stiffness=float(hinge_stiffness), hinge_pinching=hinge_pinching, beam_axial=beam_axial_release.checked(beam_axial),
                start_s=start_s, peak_window=bool(peak_window), peak_part=int(peak_part) if peak_window else 0)


def runs_folder(root):
    """[REF docs/source/components/nonlinear_time_history/damped_outrigger.py.md]"""
    return require_unlinked_export_path(Path(root) / "07_NONLINEAR_TIME_HISTORY" / STATE)


def _draw_book(out):
    """Draw the result book and write the Excel and Word report. The run and its error stay as they are when only the figures fail."""
    from components.nonlinear_time_history import result_book, run_report

    for name, make in (("RESULT BOOK", result_book.build), ("RUN REPORT", run_report.build)):
        try:
            print(f"[{name}]", make(out), flush=True)
        except Exception:
            print(f"[{name} FAILED]\n{traceback.format_exc()}", flush=True)


def run(export, plan, *, expected_model_sha256=None, linear_static=None, linear_mrsm=None):
    """Run one orientation from saved inputs and publish it under the owning case.

    [REF docs/source/components/nonlinear_time_history/damped_outrigger.py.md]
    """
    from components.ui.opensees_studio_case import load_case
    from components.ui.opensees_studio_inputs import _linked_motions
    from components.ui.studio_device_workflow import _receipt

    from components.model import common_sections

    case = load_case(Path(export))
    if not case.can_launch_analyses:
        raise ValueError("Select a complete, runnable export.")
    if expected_model_sha256 and case.model_sha256 != expected_model_sha256:
        raise ValueError("The model changed after this run was requested. Reopen the case.")
    common_sections.require_current(case.root)
    if json.loads(case.config_path.read_bytes()).get("member_scope", {}).get("study") == common_sections.CURRENT_STUDY:
        # This runner would design other bars for each layout. The common bars of Trial 3 are installed by its own program.
        raise ValueError("Start a run of Trial 3 with the steps in docs/validation/20261230_REVIEW57/README.md. They install the common bars of all layouts.")
    records = [row for row in _linked_motions(case) if row["event"] == plan["event"]]
    if len(records) != 2:
        raise ValueError(f"Link the registered {plan['event']} pair in the Ground motions tab first.")
    if plan.get("peak_window"):
        from components.nonlinear_time_history import peak_window

        found = peak_window.published_piece(plan["event"], plan["orientation"], plan.get("peak_part") or 1, records)
        plan = dict(plan, start_s=found["start_s"], duration_s=found["duration_s"])
        print(f"[PEAK WINDOW] largest ground acceleration at {found['peak_s']} s, run from {found['start_s']:g} s for {found['duration_s']:g} s", flush=True)
    if plan["orientation"] == "YX":
        records = records[::-1]
    layout = (json.loads(case.config_path.read_bytes()).get("outrigger_layout") or {})
    from components.sections import retained_fvd
    basis = None
    if linear_static or linear_mrsm or (layout and retained_fvd.selection(case)):
        from components.model.r90_workflow import retained_history
        basis = retained_history(case, plan["limit_state"], linear_static, linear_mrsm)
    depth650 = (json.loads(case.config_path.read_bytes()).get("member_scope", {}).get("study") == "Depth650_4000")
    nomination = False
    numerical_sha = None
    receipt = _receipt(case)
    devices = []
    if layout.get("damped"):
        if not receipt.is_file():
            raise ValueError("Recheck FVD sizing for this damped layout first.")
        review = json.loads(receipt.read_bytes())
        if depth650 and plan.get("peak_window") and review.get("grid") == []:
            devices = _nominated_quick_devices(case, review, plan)
            _verify_nominated_locations(case, layout["variant"], devices)
            nomination = True
        else:
            if depth650 and not plan.get("peak_window") and review.get("grid") == []:
                numerical_sha = os.environ.get("OPENSEES_DEPTH650_RATING_SHA256")
                if numerical_sha:
                    review = _depth650_full_review(case, review, plan, numerical_sha)
                    _verify_nominated_locations(case, layout["variant"], review["proposed"])
            devices = select_devices(case, review, cd=plan["cd"], cd_factor=plan["cd_factor"])
    name = "_".join((layout.get("variant") or "SOURCE", plan["event"].replace(" ", "-"), plan["orientation"],
                     plan["limit_state"], str(time.time_ns()), str(os.getpid())))
    out = runs_folder(case.root) / name
    out.mkdir(parents=True)
    print("[OUTPUT]", out, flush=True)
    atomic_json(out / "Inputs.json", dict(
        numerical_sizing_sha256=numerical_sha,
        device_basis="NUMERICAL_SENSITIVITY_ONLY" if numerical_sha else "NUMERICAL_NOMINATION_ONLY" if nomination else "ELIGIBLE_GRID" if devices else "NO_DEVICES",
        other_sections=[], linear_reference=basis,
        plan=plan, scope=SCOPE, layout=layout.get("variant"), storeys=layout.get("storeys"), devices=devices,
        model_sha256=case.model_sha256, config_sha256=case.config_sha256, source_edb_sha256=case.source_edb_sha256,
        sizing_sha256=sha256_file(receipt) if devices else None,
        records=[{k: r[k] for k in ("event", "component", "dt", "duration", "source_sha256")} for r in records]))
    solve = run_elastic_tower if plan["level"] == "ELASTIC_TOWER" else run_nonlinear_rc
    try:
        extra = {"linear_reference": basis} if basis and plan["level"] == "NONLINEAR_RC" else {}
        if depth650 and plan["level"] == "NONLINEAR_RC":
            from components.nonlinear_time_history.depth650_sections import build_design, exact_sections
            from components.nbc105.reinforcement_design import latest_design

            expected = build_design(case, case.root.parent.parent)
            source = latest_design(case.root, case.model_sha256)
            if not source or json.loads(source.read_bytes()) != json.loads(json.dumps(expected, allow_nan=False)):
                raise ValueError("Installed reinforcement differs from the current Depth650 common schedule.")
            with exact_sections(case, expected):
                result = solve(case, plan, devices, records, out, **extra)
        else:
            result = solve(case, plan, devices, records, out, **extra)
    except Exception as error:
        (out / "Failure.log").write_text(traceback.format_exc(), encoding="utf-8")
        atomic_json(out / "Failed.json", dict(status="FAILED", reason=str(error), scope=SCOPE))
        _draw_book(out)
        disk_space.after_run(out)
        raise
    atomic_json(out / "Completed.json", result)
    atomic_json(out / "Progress.json", {k: v for k, v in result.items() if k not in ("storey_peaks", "device_peaks", "summary")})
    _draw_book(out)
    disk_space.after_run(out)
    return out, result


def outcome(saved):
    """The saved result of a run in one shape for the tables, the report and the queue.

    A fully nonlinear run keeps its completion gate and its peaks one level down, under ``summary`` and ``cases``.
    A full record only means that the analysis reached the end of the motion. It is not an acceptance.
    [REF docs/source/components/nonlinear_time_history/damped_outrigger.py.md]
    """
    case = next(iter((saved.get("summary") or {}).get("cases") or ()), {})
    gate = case.get("completion_gate")
    if saved.get("status") != "NONLINEAR_RC_PROCESS_FINISHED" or not gate:
        return saved
    found = dict(saved, completion_gate=gate, accepted_s=gate["achieved_time_s"], record_s=gate["full_record_duration_s"],
                 status="COMPLETED_FULL_RECORD" if gate["full_record_completed"] else "COMPLETED_TRUNCATED_TRIAL")
    for key, name in (("peak_drift", "max_floor_edge_drift_{}"), ("base_shear_peak_kN", "peak_base_shear_{}_kN"),
                      ("peak_top_displacement_m", "peak_roof_U{}_m")):
        found[key] = {a: case[name.format(a)] for a in "XY" if case.get(name.format(a)) is not None}
    return found


def saved_runs(root, model_sha256):
    """Read finished, failed and active runs of this exact model for the results table.

    [REF docs/source/components/nonlinear_time_history/damped_outrigger.py.md]
    """
    rows = []
    for path in sorted(runs_folder(root).glob("*/Inputs.json"), key=lambda p: p.stat().st_mtime_ns, reverse=True):
        folder = path.parent
        try:
            card = json.loads(path.read_bytes())
            if card["model_sha256"] != model_sha256:
                continue
            source = next((folder / n for n in ("Completed.json", "Failed.json", "Progress.json") if (folder / n).is_file()), None)
            rows.append(dict(folder=folder, card=card, result=outcome(json.loads(source.read_bytes())) if source else {}))
        except (OSError, ValueError, KeyError):
            continue
    return rows


def main(argv=None):
    """[REF docs/source/components/nonlinear_time_history/damped_outrigger.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("export", type=Path)
    parser.add_argument("--model-sha256")
    parser.add_argument("--event", action="append", required=True, help="Registered pair; repeat for several")
    parser.add_argument("--orientation", choices=("XY", "YX", "BOTH"), default="BOTH")
    parser.add_argument("--limit-state", choices=tuple(DRIFT_LIMITS), default="ULS")
    parser.add_argument("--duration", type=float, default=0.0, help="Seconds; 0 runs the full record")
    parser.add_argument("--start", type=float, default=0.0, help="Second of the record at which the run begins; needs --duration")
    parser.add_argument("--peak-window", action="store_true", help="Short trials over the seconds with the largest member demands of each pair")
    parser.add_argument("--peak-part", type=int, choices=(1, 2), help="Run only this piece of a pair that has two. Default: every piece")
    parser.add_argument("--dt", type=float)
    parser.add_argument("--method", choices=("AUTO", *METHODS), default="AUTO")
    parser.add_argument("--hosts", choices=HOSTS, default="REPLACE")
    parser.add_argument("--level", choices=LEVELS, default="ELASTIC_TOWER")
    parser.add_argument("--damping", type=float, default=2.5, help="Inherent damping, percent")
    parser.add_argument("--tolerance", type=float,
                        help="Largest displacement change, m. Default " + " and ".join(f"{v:g} for {k}" for k, v in TOLERANCE.items()))
    parser.add_argument("--cd", type=float, help="A nominal Cd that passed the linked sizing grid")
    parser.add_argument("--cd-factor", type=float, choices=CD_FACTORS, default=1.0)
    parser.add_argument("--column-core", choices=tuple(CORES), default="CONFINED", help="Nonlinear RC level only")
    parser.add_argument("--beam-core", choices=tuple(BEAM_CORES), default="CONFINED", help="Nonlinear RC level only")
    parser.add_argument("--coupling-beams", choices=COUPLING, default="HINGE", help="Nonlinear RC level only")
    parser.add_argument("--reinforcement", choices=REINFORCEMENT, default="DESIGNED",
                        help="Nonlinear RC level only: bars designed from the ULS combinations, or the earlier fixed template")
    parser.add_argument("--wall-boundaries", choices=BOUNDARIES, default="ALL_ENDS",
                        help="Nonlinear RC level only: confine every pier end, or only the ends where the design needs it, or none")
    parser.add_argument("--braces", choices=BRACES, default="BUCKLING",
                        help="Nonlinear RC level only: fibre braces that buckle, or axial bars that only yield")
    parser.add_argument("--recovery", choices=RECOVERY, default="KRYLOV_ONLY",
                        help="Nonlinear RC level only: Krylov iterations from the start, or Newton first")
    parser.add_argument("--linear-static", type=Path)
    parser.add_argument("--linear-mrsm", type=Path)
    parser.add_argument("--hinge-stiffness", type=float, choices=HINGE_STIFFNESS, default=HINGE_START,
                        help="Nonlinear RC level only: coupling-beam hinge stiffness before yield, as a multiple of the beam stiffness")
    parser.add_argument("--hinge-pinching", choices=PINCHING, default=PINCHING[0],
                        help="Nonlinear RC level only: pinched loops of the coupling-beam hinge as tested, NONE for older runs, TRIAL for illustration, D80_FIT for specimen fit")
    parser.add_argument("--beam-axial", type=float, choices=beam_axial_release.RATIOS, default=beam_axial_release.START,
                        help="Nonlinear RC level only: axial stiffness of the beams under the rigid floor. 1 holds their length, a small value lets them lengthen")
    args = parser.parse_args(argv)
    from components.nonlinear_time_history import batch_execution, peak_window

    batch_execution.use_fast_cores(os.getpid())      # a run from the queue is there already
    failures = 0
    if args.peak_part and not args.peak_window:
        parser.error("--peak-part requires --peak-window")
    orientations = ("XY", "YX") if args.orientation == "BOTH" else (args.orientation,)
    tasks = [(event, order, n + 1) for event in dict.fromkeys(args.event) for order in orientations
             for n in range(peak_window.parts(event, order) if args.peak_window else 1)]
    if args.peak_window:
        tasks.sort(key=lambda job: peak_window.rank(*job))
        if args.peak_part:
            tasks = [job for job in tasks if job[2] == args.peak_part]
        if not tasks or any(job not in peak_window.RUN_ORDER for job in tasks):
            parser.error("Select a published event, direction and interval part.")
    for event, orientation, part in tasks:
        plan = make_plan(event=event, orientation=orientation, limit_state=args.limit_state,
                         duration_s=args.duration, start_s=args.start, peak_window=args.peak_window, peak_part=part, dt_s=args.dt, method=args.method, host_policy=args.hosts,
                         level=args.level, damping_percent=args.damping, tolerance=args.tolerance,
                         cd=args.cd, cd_factor=args.cd_factor, column_core=args.column_core, beam_core=args.beam_core,
                         coupling_beams=args.coupling_beams, wall_boundaries=args.wall_boundaries,
                         braces=args.braces, recovery=args.recovery, hinge_stiffness=args.hinge_stiffness, hinge_pinching=args.hinge_pinching, beam_axial=args.beam_axial,
                         reinforcement=args.reinforcement if args.level == "NONLINEAR_RC" else "TEMPLATE")
        try:
            links = {}
            if args.linear_static or args.linear_mrsm:
                links = dict(linear_static=args.linear_static, linear_mrsm=args.linear_mrsm)
            out, result = run(args.export, plan, expected_model_sha256=args.model_sha256, **links)
            print(f"[DONE] {event} {orientation} {result['status']} {out}", flush=True)
        except Exception:
            failures += 1
            print(f"[FAILED] {event} {orientation}\n{traceback.format_exc()}", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
