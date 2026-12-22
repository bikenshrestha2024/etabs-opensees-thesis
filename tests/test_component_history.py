"""Recorders of a time history on the small building: peaks, damping closure, modal against direct solution, suite rules."""
import csv
import json

import numpy as np
import pytest

from components.linear_time_history import modal_history as modal
from components.nonlinear_time_history.modal_damper_history import link_arrays
from components.shared import component_history as history
from components.shared import component_transfer as ct
from components.shared import member_actions
from components.shared.peak_tracker import PeakTracker
from tests import coupled_wall_fixture as wall
from tests.test_component_transfer import FRAME, _building, building, ops  # noqa: F401 (fixture)

MASS = {9001: (60.0, 60.0, 400.0), 9002: (50.0, 50.0, 330.0)}  # t, t, t m2
DT = 0.005


@pytest.fixture()
def tower(building):  # noqa: F811
    for group in building["diaphragms"]:
        z = group["master_xyz"][2]
        group["slave_node_tags"] = [int(n) for n, p in building["nodes"].items() if p[2] == z]
    return building


def _domain(data, *, turn=0):
    """The small building with floor masses and its gravity load; ``turn`` starts the shell nodes at another corner."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for tag, xyz in data["nodes"].items():
        ops.node(int(tag), *xyz)
        if xyz[2] == 0.0:
            ops.fix(int(tag), 1, 1, 1, 1, 1, 1)
    for group in data["diaphragms"]:
        tag = group["master_tag"]
        ops.node(tag, *group["master_xyz"])
        ops.fix(tag, 0, 0, 1, 1, 1, 0)
        ops.mass(tag, MASS[tag][0], MASS[tag][1], 0.0, 0.0, 0.0, MASS[tag][2])
        ops.rigidDiaphragm(3, tag, *group["slave_node_tags"])
    ops.section("ElasticMembranePlateSection", 1, wall.E, wall.NU, wall.T, 0.0)
    ops.section("ElasticMembranePlateSection", 2, wall.E, wall.NU, 0.15, 0.0)
    for tag, cell in enumerate(data["shells"], 1):
        nodes = cell["nodes"][turn:] + cell["nodes"][:turn]
        ops.element("ShellMITC4", tag, *nodes, 1 if cell["category"] == "SHEAR WALL" else 2)
    ops.geomTransf("Linear", 1, 0.0, 1.0, 0.0)
    for tag, member in enumerate(data["frames"], ct.FRAME_SOLVER_TAG_BASE):
        ops.element("elasticBeamColumn", tag, *member["nodes"], FRAME["A"], FRAME["E"], FRAME["G"], FRAME["J"],
                    FRAME["I"], FRAME["I"], 1)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for node in data["nodes"]:
        vector = np.sum([p[node] for p in data["unfactored_patterns"].values() if node in p], axis=0)
        ops.load(int(node), *map(float, vector))
    _analysis("LoadControl", 1.0)
    assert ops.analyze(1) == 0
    ops.loadConst("-time", 0.0)


def _analysis(*integrator):
    ops.wipeAnalysis()
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("BandGeneral")
    ops.test("NormDispIncr", 1e-12, 30)
    ops.algorithm("Newton")
    ops.integrator(*integrator)
    ops.analysis("Transient" if integrator[0] == "Newmark" else "Static")


def _ground(steps=400):
    """Two different smooth motions, straight lines between the samples of ``DT``."""
    t = np.arange(steps) * DT
    window = np.sin(np.pi * t / t[-1]) ** 2
    return np.column_stack([3.0 * window * np.sin(14.0 * t), 2.0 * window * np.sin(23.0 * t + 0.4) * np.cos(3.0 * t)])


def _direct(data, out, *, rayleigh, ground, substeps=1, recorder=None):
    recorder = recorder or history.StepRecorder(ops, data, out, "T", case="TOY", state="ULS", method="LTHA_DIRECT", basis="CHANGE")
    ops.rayleigh(rayleigh[0], 0.0, 0.0, rayleigh[1])
    for direction in (1, 2):
        ops.timeSeries("Path", 10 + direction, "-dt", DT, "-values", *ground[:, direction - 1].tolist())
        ops.pattern("UniformExcitation", 10 + direction, direction, "-accel", 10 + direction)
    _analysis("Newmark", 0.5, 0.25)
    recorder.step(ground[0])
    for k in range(1, len(ground)):
        assert ops.analyze(substeps, DT / substeps) == 0
        recorder.step(ground[k])
    return recorder


# ---------------------------------------------------------------- peak tracker

def test_peaks_keep_their_time_and_the_other_actions_of_that_time():
    rng = np.random.default_rng(3)
    values, times = rng.normal(size=(50, 4, 3)), np.arange(50) * 0.1
    whole, single = PeakTracker({"a": (4, 3)}), PeakTracker({"a": (4, 3)})
    whole.update(times[:20], {"a": values[:20]})
    whole.update(times[20:], {"a": values[20:]})
    for t, v in zip(times, values):
        single.update([t], {"a": v[None]})
    for tracker in (whole, single):
        table = tracker.tables["a"]
        assert np.array_equal(table["value"], [values.max(axis=0), values.min(axis=0)])
        for sense, at in enumerate((values.argmax(axis=0), values.argmin(axis=0))):
            assert np.array_equal(table["time"][sense], times[at])
            assert all(np.array_equal(table["together"][sense, r, c], values[at[r, c], r]) for r in range(4) for c in range(3))
        assert np.array_equal(tracker.absolute("a"), np.abs(values).max(axis=0)) and tracker.steps == 50
    with pytest.raises(ValueError, match="shape"):
        whole.update([5.0], {"a": np.zeros((1, 3, 3))})


# ---------------------------------------------------------------- running analysis

def _story_cuts(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return {(row["storey"], row["family"]): float(row["Fx_kN"]) for row in csv.DictReader(stream) if row["cut"] == "BOTTOM"}


def test_what_a_storey_cut_leaves_is_the_damping_force(tower, tmp_path):
    """Forces of the storey cut minus the applied and inertia load above it: -a_M sum(m v), and zero without damping."""
    ground = _ground(200)
    for name, alpha in (("undamped", 0.0), ("mass", 1.7)):
        _domain(tower)
        states = []
        recorder = history.StepRecorder(ops, tower, tmp_path / name, "T", case="TOY", state="ULS", method="LTHA_DIRECT", basis="CHANGE")
        keep = recorder._keep_peak_states

        def keep_all(time, state, base):
            keep(time, state, base)
            speed = {tag: ops.nodeVel(tag, 1) for tag in MASS}
            states.append((time, {k: state[k] for k in ("element_force", "displacement", "applied", "reaction")}, speed))
        recorder._keep_peak_states = keep_all
        _direct(tower, None, rayleigh=(alpha, 0.0), ground=ground, recorder=recorder)
        damping = [alpha * sum(MASS[n][0] * v for n, v in speed.items()) for _, _, speed in states]
        at = int(np.argmax(np.abs(damping))) if alpha else 100
        time, state, speed = states[at]
        assert recorder.peak_state[0][0] > 50.0
        recorder.peak_state = {0: (0.0, time, state)}  # the state with the largest damping force
        paths = recorder.finish()
        cut = _story_cuts(tmp_path / name / "T_AT_MAX_BASE_SHEAR_X_Storey_Family_Actions.csv")
        left = 0.0
        for storey, tag in (("2", 9002), ("1", 9001)):
            left -= alpha * MASS[tag][0] * speed[tag]
            assert cut[storey, "TOTAL"] - cut[storey, "APPLIED_ABOVE"] == pytest.approx(left, abs=1e-4)
        assert abs(left) > (1.0 if alpha else -1.0) and paths[-1].name == "T_Component_History_Index.json"
        columns, lines = history.read_history(tmp_path / name / "T_Component_History_Layout.json")
        roof = columns.index(["storey", "2", "ux_m"])
        assert columns[0] == ["time", "", "time_s"] and len(lines) == len(ground)
        assert np.abs(lines[:, roof]).max() == pytest.approx(recorder.tracker.absolute("storey")[1, 0], rel=1e-6)


def test_signed_totals_add_gravity_and_ductility_divides_the_history_only(tower, tmp_path):
    _domain(tower)
    recorder = _direct(tower, tmp_path, rayleigh=(0.5, 0.0), ground=_ground(120))
    recorder.finish()
    name, row = "support", 0
    tracked, gravity = recorder.tracker.tables[name]["value"], recorder.baselines[name]
    history.write_case(tmp_path / "divided", "D", recorder.layout, recorder.tracker, case="C", state="ULS", method="M", basis="B",
                       baselines={k: v for k, v in recorder.baselines.items() if k != "section"}, force_divisor=3.5)
    with (tmp_path / "divided" / "D_Support_Reactions_Signed_Peaks.csv").open(encoding="utf-8-sig", newline="") as stream:
        line = list(csv.DictReader(stream))[row]
    assert abs(gravity[row, 2]) > 10.0
    assert float(line["Fz_kN_max"]) == pytest.approx(gravity[row, 2] + tracked[0, row, 2] / 3.5, rel=1e-5)
    assert float(line["Fz_kN_min"]) == pytest.approx(gravity[row, 2] + tracked[1, row, 2] / 3.5, rel=1e-5)
    with (tmp_path / "divided" / "D_Storey_Response_Signed_Peaks.csv").open(encoding="utf-8-sig", newline="") as stream:
        roof = list(csv.DictReader(stream))[-1]
    assert float(roof["ux_m_max"]) == pytest.approx(recorder.baselines["storey"][-1, 0] + recorder.tracker.tables["storey"]["value"][0, -1, 0], rel=1e-5)
    index = json.loads((tmp_path / "divided" / "D_Component_History_Index.json").read_text(encoding="utf-8"))
    assert index["force_divisor"] == 3.5 and index["accepted_states"] == 120
    assert {topic["topic"] for topic in index["coverage"]} >= {"Fluid viscous damper sizing", "Foundation", "Confined column"}


def test_wall_shells_may_start_at_any_corner(tower):
    """A layered wall element numbers its nodes in another order than the shell it replaces."""
    seen = []
    for turn in (0, 2):
        _domain(tower, turn=turn)
        state = ct.capture_state(ops)
        plan = ct.build_plan(tower, state, tables=(*ct.HISTORY_TABLES, "joint"))
        values = ct.evaluate(plan, state["element_force"], state["displacement"], state["applied"])
        seen.append([ct.table_values(plan, name, values) for name in ("storey_family", "pier", "coupling_beam", "wall_strain")])
        assert not plan.unresolved and ct.balance_checks(plan, state, values)["max_free_joint_force_residual_kN"] < 1e-7
    assert all(np.allclose(a, b, atol=1e-7) for a, b in zip(*seen)) and np.abs(seen[0][1]).max() > 10.0


# ---------------------------------------------------------------- modal solution

def test_oscillators_are_exact_for_a_straight_line_between_samples():
    from scipy.signal import lsim
    omega, zeta, a = np.array([2.0, 14.0, 90.0]), np.array([0.05, 0.02, 0.0]), _ground(300)[:, 0]
    a[0] = 0.7  # a record may start with a value
    D, V, A = modal.oscillators(omega, zeta, a, DT)
    t = np.arange(len(a)) * DT
    for m, (w, z) in enumerate(zip(omega, zeta)):
        system = (np.array([[0, 1.0], [-w * w, -2 * z * w]]), np.array([[0.0], [-1.0]]), np.eye(2), np.zeros((2, 1)))
        _, y, _ = lsim(system, a, t)
        assert np.allclose(D[:, m], y[:, 0], atol=1e-10 * np.abs(D[:, m]).max() + 1e-14)
        assert np.allclose(V[:, m], y[:, 1], atol=1e-9 * np.abs(V[:, m]).max())
    assert np.allclose(A + 2 * zeta * omega * V + omega ** 2 * D, -a[:, None])
    fine, step = modal.refine(a, DT, 0.002)
    assert step == pytest.approx(DT / 3) and np.array_equal(fine[::3], a) and np.allclose(modal.oscillators(omega, zeta, fine, step)[0][::3], D, atol=1e-12)
    with pytest.raises(ValueError):
        modal.oscillators([1.0], 1.0, a, DT)


def _archives(data, folder, modes, sha="0" * 64, links=()):
    """Unit-response archives of the small building, each mode recovered from its own inertia load."""
    _domain(data)
    eigenvalues = np.array(ops.eigen("-fullGenLapack", 6))
    tags = sorted(int(n) for n in ops.getNodeTags())
    shapes = np.array([[ct._six(ops.nodeEigenvector(n, m + 1)) for n in tags] for m in range(6)])
    mass = np.array([ct._six(ops.nodeMass(n)) for n in tags])
    for axis in "XY":
        _domain(data)
        ops.eigen("-fullGenLapack", 6)
        properties = ops.modalProperties("-unorm", "-return")
        gravity = ct.capture_state(ops)
        frames = member_actions.frame_members(data)
        supports = [int(n) for n, p in data["nodes"].items() if p[2] == 0.0]
        ends0, reactions0 = member_actions.capture_local_end_forces(ops, frames), np.array([ops.nodeReaction(n) for n in supports])
        unit = modal.UnitResponse(data, gravity, support_tags=supports)
        for m in range(modes):
            load = eigenvalues[m] * mass * shapes[m]
            ops.timeSeries("Constant", 70 + m)
            ops.pattern("Plain", 70 + m, 70 + m)
            for n, vector in zip(tags, load):
                if np.abs(vector).max() > 0:
                    ops.load(n, *map(float, vector))
            _analysis("LoadControl", 1.0)
            assert ops.analyze(1) == 0
            state = ct.subtract_state(ct.read_values(ops, gravity), gravity)
            gamma = (shapes[m] * mass)[:, "XY".index(axis)].sum() / (shapes[m] ** 2 * mass).sum()
            unit.add_mode(np.sqrt(eigenvalues[m]), gamma, state["element_force"], state["displacement"], load,
                          member_actions.capture_local_end_forces(ops, frames) - ends0,
                          np.array([ops.nodeReaction(n) for n in supports]) - reactions0)
            ops.remove("loadPattern", 70 + m)
        _domain(data)
        ops.eigen("-fullGenLapack", 6)
        # the shapes of the archive and of the static correction must come from one eigen solution
        carried = [(shapes[m] * mass)[:, "XY".index(axis)].sum() / (shapes[m] ** 2 * mass).sum() for m in range(modes)]
        load = modal.truncated_inertia(mass, shapes[:modes], carried, "XY".index(axis) + 1)
        states = modal.truncated_and_gravity_states(ops, unit, frames, supports, load)
        dampers = link_arrays(ops, unit, frames, supports, links, shapes[:modes], mass, states) if links else None
        effective = [g ** 2 * (shapes[m] ** 2 * mass).sum() for m, g in enumerate(carried)]
        unit.write(folder / f"ULS_{axis}_{modal.UNIT_SUFFIX}", axis=axis, participation=carried, effective_mass_t=effective,
                   total_mass_t=110.0, static=states["static"], gravity=states["gravity"], links=dampers, model_sha256=sha, limit_state="ULS")
        assert properties["totalFreeMass"][0] == pytest.approx(110.0)
    return np.sqrt(eigenvalues)


def test_modal_history_equals_the_direct_integration(tower, tmp_path):
    omega, ground = _archives(tower, tmp_path, 6), _ground()
    model = modal.ModalModel(tmp_path)
    assert model.mass_ratio == pytest.approx([1.0, 1.0], abs=1e-6)
    alpha, beta = 0.05 * 2 * omega[0] * omega[2] / (omega[0] + omega[2]), 0.05 * 2 / (omega[0] + omega[2])
    ratio = modal.rayleigh_ratios(omega, 0.05, 2 * np.pi / omega[0], 2 * np.pi / omega[2])
    assert np.allclose(ratio, alpha / (2 * omega) + beta * omega / 2)
    solved = [modal.oscillators(model.omega, ratio, ground[:, k], DT) for k in (0, 1)]
    tracker, line = modal.run_case(model, solved, ground, DT, block=37)
    _domain(tower)
    direct = _direct(tower, tmp_path / "direct", rayleigh=(alpha, beta), ground=ground, substeps=10)
    direct.history.close()
    assert len(line) == len(ground) and model.layout.keys() == direct.layout.keys()
    for name, t in model.layout.items():
        a, b = direct.tracker.absolute(name), tracker.absolute(name)
        for c, channel in enumerate(t["channels"]):
            assert np.allclose(b[:, c], a[:, c], atol=0.012 * a[:, c].max() + 1e-6), (name, channel)
    # gravity of the archive is the state the direct recorder started from
    assert np.allclose(model.gravity["support"], direct.baselines["support"], atol=1e-3)


def test_static_correction_restores_the_truncated_modes(tower, tmp_path):
    ground = _ground()
    (tmp_path / "all").mkdir(), (tmp_path / "few").mkdir()
    omega = _archives(tower, tmp_path / "all", 6)
    _archives(tower, tmp_path / "few", 3)
    base = {}
    for label, folder, use in (("all", "all", True), ("few", "few", True), ("few without", "few", False)):
        model = modal.ModalModel(tmp_path / folder, static_correction=use)
        solved = [modal.oscillators(model.omega, 0.05, ground[:, k], DT) for k in (0, 1)]
        base[label] = modal.run_case(model, solved, ground, DT)[1][:, 1]
    size = np.abs(base["all"]).max()
    with_static, without = (np.abs(base[k] - base["all"]).max() / size for k in ("few", "few without"))
    assert omega[3] > 1.5 * omega[2] and with_static < 0.35 * without and without > 0.005


# ---------------------------------------------------------------- suite

def test_suite_statistic_follows_the_number_of_pairs(tower, tmp_path):
    _archives(tower, tmp_path, 6)
    motion = _ground(200)
    records = [dict(event=f"E{i}", folder=f"E{i}", dt=DT, a=[motion[:, 0] * (1 + 0.1 * i), motion[:, 1]]) for i in range(8)]
    for count, rule in ((8, "MEAN_OF_PAIR_MAXIMA"), (3, "MAXIMUM_OF_PAIR_MAXIMA")):
        out = tmp_path / str(count)
        result = modal.run_suite(tmp_path, out, records=records[:count], r_mu=3.5, case_tables=False, progress=lambda text: None)
        assert result["info"]["response_rule"] == ("AVERAGE" if count == 8 else "MAXIMUM") and len(result["rows"]) == 2 * count
        k = result["layout"]["support"]["channels"].index("Fx_kN")
        peak = np.stack([np.max([np.abs(np.load(p)["history"][:, 1]).max() for p in out.glob(f"ULS_E{i}_*_Base_Roof_History.npz")])
                         for i in range(count)])
        assert [r["base_shear_X_kN"] for r in result["rows"][::2]] == pytest.approx(
            [np.abs(np.load(out / f"ULS_E{i}_XY_Base_Roof_History.npz")["history"][:, 1]).max() for i in range(count)], rel=1e-5)
        total = result["layout"]["storey_family"]
        row = next(i for i, key in enumerate(total["keys"]) if (key["family"], key["cut"], key["storey"]) == ("TOTAL", "BOTTOM", 1))
        value = result["chosen"]["storey_family"][row, 0]
        assert value * 3.5 == pytest.approx(peak.mean() if count == 8 else peak.max(), rel=1e-4)
        with (out / "ULS_SUITE_Support_Reactions_Statistics.csv").open(encoding="utf-8-sig", newline="") as stream:
            line = next(csv.DictReader(stream))
        assert line["statistic"] == rule and float(line["Fx_kN_mean_abs"]) * 3.5 == pytest.approx(
            result["statistics"]["support"]["absolute"][0, k], rel=1e-5)
    with pytest.raises(ValueError, match="8.1.1.5"):
        modal.run_suite(tmp_path, tmp_path / "x", records=records[:1], damping=0.06)


def test_registered_pairs_are_checked_by_their_hash(tmp_path):
    pair, = modal.registered_records(events=["Loma Prieta"])
    assert len(pair["a"][0]) == len(pair["a"][1]) == 7997 and pair["dt"] == 0.005  # A is one sample shorter and ends with zero
    assert [np.abs(a).max() / modal.GRAVITY_M_S2 for a in pair["a"]] == pytest.approx([0.294, 0.340], abs=0.001)
    root = tmp_path / "docs/ground_motions/seismomatch_20261104"
    root.mkdir(parents=True)
    (root / "matched_component_register.csv").write_bytes(
        (modal.ROOT / "docs/ground_motions/seismomatch_20261104/matched_component_register.csv").read_bytes())
    folder = tmp_path / "Input_Records_V141" / modal.EVENT_FOLDERS["Kobe"]
    folder.mkdir(parents=True)
    (folder / "X.txt").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="not the registered matched record"):
        modal.registered_records(tmp_path, events=["Kobe"])


def test_window_and_launcher_use_the_same_arguments(monkeypatch, tmp_path):
    from components.ui.modal_history_gui import ALL_PAIRS, command_lines
    from components.ui.studio_workflow import command_arguments
    values = dict(mrsm_dir="/a b", output_dir="/out", state="ULS", r_mu="3.5", damping_percent="5", event=ALL_PAIRS, model_folder="",
                  case_tables=True, static_correction=True)
    seen = {}

    def solve(mrsm_dir, output_dir, **options):
        seen.update(options, mrsm_dir=mrsm_dir)
        return dict(pairs={"Kobe": 1}, info=dict(response_rule="MAXIMUM", elapsed_s=1.0), suite_paths=[])
    monkeypatch.setattr(modal, "run_suite", solve)
    monkeypatch.setattr(modal, "compare_with_mrsm", lambda *a, **k: [])
    assert modal.main(command_arguments("modal_time_history", None, "\n".join(command_lines(values)))) == 0
    assert seen["events"] is None and seen["r_mu"] == 3.5 and seen["damping"] == pytest.approx(0.05) and seen["mrsm_dir"] == "/a b"
    modal.main(command_lines(dict(values, event="Hector Mine", case_tables=False, static_correction=False)))
    assert seen["events"] == ["Hector Mine"] and seen["case_tables"] is False and seen["static_correction"] is False
    with pytest.raises(ValueError):
        command_lines(dict(values, mrsm_dir=" "))


# ---------------------------------------------------------------- fibre mesh

def test_fibre_mesh_option_changes_the_mesh_only(monkeypatch):
    from components.sections import definitions
    monkeypatch.delenv("OPENSEES_RC_FIBER_MESH", raising=False)
    assert definitions.rc_fiber_mesh() == {} and definitions.rc_fiber_mesh("EFFICIENT") == {"core_fibers": 12, "cover_fibers": 1}
    monkeypatch.setenv("OPENSEES_RC_FIBER_MESH", "EFFICIENT")
    assert definitions.rc_fiber_mesh()["core_fibers"] == 12
    with pytest.raises(ValueError, match="fibre mesh"):
        definitions.rc_fiber_mesh("COARSE")


def test_section_strain_follows_the_plane_section():
    q = dict(width_mm=600, depth_mm=800, cover_mm=25, tie_diameter_mm=10, bar_diameter_mm=16)
    points = history.rc_section_points(q)
    assert np.allclose(points, [[0.3, 0.4], [0.275, 0.375], [0.257, 0.357]])
    row = history.section_channels([[-1e-4, 2e-3, -1e-3]], points[None])[0]
    assert np.allclose(row[:3], [-1e-4, 2e-3, -1e-3])
    assert row[3] == pytest.approx(-1e-4 - 2e-3 * 0.3 - 1e-3 * 0.4) and row[4] == pytest.approx(-1e-4 - 2e-3 * 0.275 - 1e-3 * 0.375)
    assert row[5] == pytest.approx(-1e-4 + 2e-3 * 0.257 + 1e-3 * 0.357) and row[6] == pytest.approx(-1e-4 - 2e-3 * 0.257 - 1e-3 * 0.357)
