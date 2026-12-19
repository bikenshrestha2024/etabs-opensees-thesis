"""Check source story coverage and full-core desktop routing."""
from types import SimpleNamespace
from unittest.mock import Mock
import math

import pytest

from components.nonlinear_time_history import core_wall_history as core


def test_full_kobe_duration_retains_last_fractional_step():
    steps = list(core._intervals(40.94, .0025))
    assert len(steps) == 16376
    assert set(steps) == {.0025}
    assert sum(steps) == pytest.approx(40.94)
    assert list(core._intervals(.023, .01)) == pytest.approx([.01, .01, .003])


def test_core_reads_post_commit_balance_from_native_equations():
    ops = SimpleNamespace(printB=lambda flag: [3., 4.], systemSize=lambda: 2)
    assert core._committed_equilibrium_norm(ops) == 5.
    ops.printB = lambda flag: [3., float("nan")]
    with pytest.raises(ValueError, match="residual"):
        core._committed_equilibrium_norm(ops)


def test_core_inherent_damping_matches_both_native_period_anchors():
    ops = SimpleNamespace(eigen=Mock(return_value=[math.pi**2, 70., 130.]), rayleigh=Mock())
    result = core._apply_inherent_damping(ops)
    assert result["fundamental_period_s"] == pytest.approx(2.)
    assert result["anchor_periods_s"] == pytest.approx([3., .5])
    alpha, current, beta, committed = ops.rayleigh.call_args.args
    assert current == committed == 0.
    for period in result["anchor_periods_s"]:
        omega = 2. * math.pi / period
        assert alpha / (2. * omega) + beta * omega / 2. == pytest.approx(.025)
    ops.eigen.return_value = [math.pi**2, 70., float("nan")]
    with pytest.raises(ValueError, match="positive native eigenvalues"):
        core._apply_inherent_damping(ops)
    ops.rayleigh.assert_called_once()


def test_full_core_keeps_source_supports_and_all_lintel_storeys(monkeypatch):
    diaphragm = [{"storey_number": i} for i in range(1, 26)]
    plan = {str(i*10+j): dict(story=f"Story{i}", bay=f"W{j}")
            for i in range(1, 26) for j in range(4)}
    monkeypatch.setattr(core, "lintel_beam_hinge_plan", lambda *args, **kwargs: plan)
    data = dict(shells=[dict(category="SHEAR WALL", nodes=[8, 9, 102, 103])],
                nodes={"8": [0, 0, 0], "9": [1, 0, 0], "102": [1, 0, 95], "103": [0, 0, 95]},
                base_z_m=0., diaphragms=diaphragm, supports={"8": [1]*6, "9": [1]*6})
    assert core._core_geometry(data)[-1] == [8]
    plan["10"]["story"] = "Story26"
    with pytest.raises(ValueError, match="storeys"):
        core._core_geometry(data)


def test_full_core_uses_shared_wall_dialog(monkeypatch):
    from components.ui import opensees_studio_module as gui
    from components.ui import opensees_studio_native as native
    from components.ui.opensees_studio_runs import _BOUND_RECEIPTS

    case = SimpleNamespace(can_launch_analyses=True)
    launch = Mock()
    monkeypatch.setattr(gui, "_open_wall_diagnostic", launch)
    parent = object()
    gui._launch_analysis(parent, case, core.ACTION)
    launch.assert_called_once_with(parent, case, full_core=True)
    assert native._ANALYSIS_ACTIONS[core.ACTION] == core.LABEL
    assert _BOUND_RECEIPTS[core.STATE] == core.RECEIPT
    assert _BOUND_RECEIPTS[core.FULL_RECORD_STATE] == core.RECEIPT


def test_wall_seam_refinement_shares_existing_junction_and_preserves_source_area():
    coords = {1: (0, 0, 0), 2: (1, 0, 0), 3: (1, 0, 3), 4: (0, 0, 3),
              5: (1, 0, 1), 6: (1, 2, 0), 7: (1, 2, 1), 8: (1, 2, 3)}
    panels = [dict(object="A", nodes=[1, 2, 3, 4], area=3.),
              dict(object="B", nodes=[2, 6, 7, 5], area=2.),
              dict(object="B", nodes=[5, 7, 8, 3], area=4.)]
    source = panels, coords, {}, [1]
    fixed, repairs = core._conform_vertical_seams(source)

    assert repairs == dict(source_unmatched_vertical_seam_nodes=1,
                           added_wall_nodes=1, added_wall_panels=1)
    new_panels, new_coords, _, fixed_supports = fixed
    assert [panel["nodes"] for panel in new_panels[:2]] == [[1, 2, 5, 9], [9, 5, 3, 4]]
    assert [panel["area"] for panel in new_panels[:2]] == [1., 2.]
    assert new_coords[9] == (0, 0, 1)
    assert 9 not in coords and panels[0]["nodes"] == [1, 2, 3, 4]
    assert fixed_supports == [1]
    assert core._conform_vertical_seams(fixed)[0] == fixed


def test_layered_core_panel_retains_geometry_mass_and_gravity():
    ops = pytest.importorskip("openseespy.opensees")
    coords = {1: (0., 0., 0.), 2: (1., 0., 0.), 3: (1., 0., 1.5), 4: (0., 0., 1.5)}
    props = {"thickness": .6, "nu": .2, "property": "Coupon"}
    panel = {"object": "Coupon", "nodes": list(coords), "properties": props}
    weights = dict.fromkeys(coords, 45.)
    ops.wipe()
    try:
        core._assemble(ops, ([panel], coords, {}, [1, 2]), weights, "PANEL", core.peer_single_source(),
                       formulation="LAYERED_DAMAGE")
        assert ops.eleNodes(1) == list(coords)
        assert sum(ops.nodeMass(tag, 1) for tag in coords) == pytest.approx(180. / core.GRAVITY_M_S2)
        result = core._gravity(ops, weights, {"pier_left": [1, 2], "pier_right": []}, 1.e-9,
                               reequilibrate=True)
        assert result["reacted_kN"] == pytest.approx(180., abs=.001)
    finally:
        ops.wipe()


def test_core_screen_keeps_both_raw_sources_and_swaps_only_axes(monkeypatch):
    import components.nonlinear_time_history.soil_c_nltha_suite as suite
    import components.ui.opensees_studio_inputs as inputs
    from tools import verify_matched_waveforms as files

    components = {"A": [0.] * 1002, "B": [1.] * 1003}
    monkeypatch.setattr(inputs, "linked_gui_pairs", lambda case: [
        dict(pair_id="Loma-Prieta", x_path="first", y_path="second", x_sha256="a", y_sha256="b")])
    monkeypatch.setattr(suite, "register_rows", lambda: {
        ("Loma Prieta", key): {"matched_sha256": key.lower()} for key in "AB"})

    def read(path, entry):
        key = {"first": "A", "second": "B"}[str(path)]
        values = components[key]
        return dict(status="SOURCE_REGISTER_MATCH", sha256=key.lower(), dt_s=.005,
                    end_time_s=(len(values)-1)*.005, samples=len(values)), values

    monkeypatch.setattr(files, "read_checked_matched", read)
    for axis, first in (("XY", 0.), ("YX", 1.)):
        info, series = core._screen_motion(None, "Loma Prieta", axis)
        assert series[0][0] == first and series[1][0] == 1. - first
        assert info["source_sample_counts"] == [1002, 1003]
        assert info["runtime_dt_s"] == .005 and info["opensees_path_unit_factor"] == 9.81
        assert info["additional_spectral_scale"] == 1. and info["full_record_approved"] is False
        assert list(map(len, series)) == [1002, 1002]
    components["A"].pop()
    components["A"].pop()
    with pytest.raises(ValueError, match="cover"):
        core._screen_motion(None, "Loma Prieta", "XY")


def test_core_screen_rejects_unverified_identity_and_full_record(monkeypatch):
    import components.ui.opensees_studio_inputs as inputs
    monkeypatch.setattr(inputs, "linked_gui_pairs", lambda case: [
        dict(pair_id="Kobe", x_path="a", y_path="b", x_sha256="wrong", y_sha256="wrong")])
    with pytest.raises(ValueError, match="identity"):
        core._screen_motion(None, "Kobe", "XY")
    with pytest.raises(ValueError, match="five"):
        core._validate_screen("Kobe", None, False)
    with pytest.raises(ValueError, match="five"):
        core._validate_screen("Kobe", 5., True)


def test_wall_gauge_sums_bottom_force_and_signed_vertical_strain():
    coords = {1: (3., 0., 0.), 2: (1., 0., 0.), 3: (1., 0., 2.), 4: (3., 0., 2.)}
    panels = [dict(object=str(i), nodes=[1, 2, 3, 4]) for i in (405, 476, 479)]
    ops = SimpleNamespace(eleForce=lambda tag: [1., 2., 3., 0., 0., 0.] * 4,
                          nodeDisp=lambda tag, axis: {1: 0., 2: 0., 3: -.006, 4: .004}[tag])
    sample = core._wall_gauges(ops, panels, coords)()
    assert sample["wall_405_bottom_FZ_kN"] == 6.
    assert sample["wall_476_min_vertical_strain"] == pytest.approx(-.003)
    assert sample["wall_479_max_vertical_strain"] == pytest.approx(.002)


def test_rebuilding_transformed_dofs_after_failure_matches_clean_native_step():
    ops = pytest.importorskip("openseespy.opensees")
    from components.nonlinear_time_history.runner_and_gui import (
        _advance_nonlinear_interval, _configure_nonlinear_transient,
    )

    def configure():
        _configure_nonlinear_transient(ops, tolerance=1.e-12, linear_solver="UmfPack")

    def trace(fail_first):
        ops.wipe()
        ops.model("basic", "-ndm", 2, "-ndf", 3)
        for node in (1, 2, 3):
            ops.node(node, node-1., 0.)
        ops.fix(1, 1, 1, 1)
        for node in (2, 3):
            ops.mass(node, .7, 1., .05)
        ops.geomTransf("Linear", 1)
        ops.element("elasticBeamColumn", 1, 1, 2, .1, 2.e7, 1.e-4, 1)
        ops.rigidLink("beam", 2, 3)
        ops.timeSeries("Linear", 1)
        ops.pattern("Plain", 1, 1)
        ops.load(3, 0., 200., 0.)
        configure()
        assert ops.analyze(1, .02) == 0
        proxy = Mock(wraps=ops)
        if fail_first:
            config = [(1.e-30, 1), (1.e-12, 40)]

            def retry_test(name, tolerance, iterations, flag):
                tol, count = config.pop(0)
                ops.test(name, tol, count, flag)

            proxy.test.side_effect = retry_test
        rebuild = Mock(side_effect=configure)
        _advance_nonlinear_interval(proxy, .02, diagnostics={"convergence_tolerance": 1.e-12},
                                    on_reject=rebuild)
        assert rebuild.call_count == int(fail_first)
        return [getter(3, 2) for getter in (ops.nodeDisp, ops.nodeVel, ops.nodeAccel)]

    try:
        assert trace(True) == pytest.approx(trace(False), abs=1.e-12)
    finally:
        ops.wipe()
