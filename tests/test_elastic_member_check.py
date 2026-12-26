"""Elastic time history of every member from its modes. [REF docs/source/components/linear_time_history/member_check.py.md]"""
import numpy as np
import pytest

from components.linear_time_history import member_check as mc

DT = .01


def _ground(seed, steps=800):
    """A short irregular ground acceleration in m/s²."""
    t = np.arange(steps) * DT
    rng = np.random.default_rng(seed)
    wave = sum(a * np.sin(2 * np.pi * f * t + p) for a, f, p in zip(rng.uniform(.3, 1, 6), rng.uniform(.4, 6, 6), rng.uniform(0, 6, 6)))
    return wave * np.minimum(1, t) * np.exp(-.15 * t)


def _stick(ops, axial=None):
    """Three storeys of one column with different stiffness each way. Returns the masses and heights."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    mass, height = [300., 280., 200.], [3.8, 3.8, 3.8]
    for k in range(4):
        ops.node(k + 1, 0., 0., sum(height[:k]))
    ops.fix(1, 1, 1, 1, 1, 1, 1)
    for k, m in enumerate(mass):
        ops.mass(k + 2, m, m, 0., 0., 0., m * 5.)
        ops.fix(k + 2, 0, 0, 1, 1, 1, 0)
    ops.geomTransf("Linear", 1, 1., 0., 0.)
    for k in range(3):
        ops.element("elasticBeamColumn", k + 1, k + 1, k + 2, 1., 3e7, 1.2e7, .02, .015, .03 - .004 * k, 1)
    return mass, height


def _basis(ops, mass, height, modes):
    omega = np.sqrt(ops.eigen("-fullGenLapack", modes))
    phi = np.array([[[ops.nodeEigenvector(n, m + 1, d) for d in (1, 2, 6)] for n in (2, 3, 4)] for m in range(modes)])
    generalized = (phi ** 2 * np.array([[m, m, 5 * m] for m in mass])).sum((1, 2))
    phi /= np.sqrt(generalized)[:, None, None]
    factors = np.array([(phi[:, :, a] * mass).sum(1) for a in (0, 1)])
    unit = []
    for m in range(modes):                                                  # member force of the inertia load of one mode
        ops.timeSeries("Linear", 1)
        ops.pattern("Plain", 1, 1)
        for k, n in enumerate((2, 3, 4)):
            ops.load(n, *(mass[k] * phi[m, k, :2]), 0., 0., 0., 5 * mass[k] * phi[m, k, 2])
        for call, args in (("constraints", ["Plain"]), ("numberer", ["Plain"]), ("system", ["FullGeneral"]), ("algorithm", ["Linear"]),
                           ("integrator", ["LoadControl", 1.]), ("analysis", ["Static"])):
            getattr(ops, call)(*args)
        assert ops.analyze(1) == 0
        unit.append([ops.eleResponse(e, "localForce") for e in (1, 2, 3)])
        ops.remove("loadPattern", 1); ops.remove("timeSeries", 1); ops.reset(); ops.wipeAnalysis()
    return omega, phi, factors, np.array(unit)


def test_member_forces_from_the_modes_equal_a_direct_time_history():
    import openseespy.opensees as ops

    mass, height = _stick(ops)
    omega, phi, factors, unit = _basis(ops, mass, height, 9)
    pair = [_ground(1), _ground(2)]
    basis = mc.with_pdelta(omega, factors, unit, phi, weight_kN=[0., 0., 0.], height_m=height, turn_m2=0.)
    found = np.einsum("tk,kec->tec", mc.modal_history(basis.omega, basis.factors, pair, DT, damping=.05), basis.unit)

    ops.eigen("-fullGenLapack", 9)
    ops.modalDamping(.05)
    for axis, a in enumerate(pair, 1):
        ops.timeSeries("Path", axis, "-dt", DT, "-values", *a, 0., "-factor", 1.)
        ops.pattern("UniformExcitation", axis, axis, "-accel", axis)
    for call, args in (("constraints", ["Plain"]), ("numberer", ["Plain"]), ("system", ["FullGeneral"]), ("algorithm", ["Linear"]),
                       ("integrator", ["Newmark", .5, .25]), ("analysis", ["Transient"])):
        getattr(ops, call)(*args)
    direct = [np.zeros((3, 12))]
    for _ in range(len(pair[0]) - 1):
        for _ in range(5):
            assert ops.analyze(1, DT / 5) == 0
        direct.append([ops.eleResponse(e, "localForce") for e in (1, 2, 3)])
    ops.wipe()
    direct = np.array(direct, float)
    assert abs(direct).max() > 100
    assert abs(found - direct).max() < .01 * abs(direct).max()


def test_pdelta_lengthens_the_period_as_a_leaning_load_does():
    # One storey, one mass: k = m w², and the load on it takes away P / h.
    m, h, w, load = 400., 4., 3., 9000.
    phi = np.zeros((1, 1, 3)); phi[0, 0, 0] = 1 / m ** .5
    unit = np.array([[[m * phi[0, 0, 0]]]])
    basis = mc.with_pdelta(np.array([w]), np.array([[m ** .5], [0.]]), unit, phi, weight_kN=[load], height_m=[h], turn_m2=0.)
    assert basis.omega[0] == pytest.approx(np.sqrt(w * w - load / h / m))
    # Under a steady 1 m/s² the member carries k u = m w² / (w² - P / h m), more than the inertia of the mass.
    force = basis.unit[0, 0, 0] * basis.factors[0, 0] / basis.omega[0] ** 2
    assert force == pytest.approx(m * w ** 2 / basis.omega[0] ** 2)


def test_a_load_that_buckles_the_storey_is_refused():
    phi = np.zeros((1, 1, 3)); phi[0, 0, 0] = 1.
    with pytest.raises(ValueError, match="P-Delta"):
        mc.with_pdelta(np.array([1.]), np.array([[1.], [0.]]), np.ones((1, 1, 1)), phi, weight_kN=[50.], height_m=[4.], turn_m2=0.)


def test_the_chosen_instants_hold_the_worst_force_and_moment_together():
    rng = np.random.default_rng(4)
    modal = rng.normal(size=(3000, 12)).cumsum(0) * .02
    modal -= modal.mean(0)
    unit = rng.normal(size=(12, 5, 2, 6)) * [900, 80, 80, 20, 500, 400]
    chosen = mc.instants(modal, unit)
    assert chosen.shape == (2 * len(mc.DIRECTIONS), 5, 2, 6)
    every = np.einsum("tk,kmec->tmec", modal, unit)
    use = lambda f: np.abs(f[..., 0]) / 9000 + ((np.abs(f[..., 4]) / 1500) ** 1.5 + (np.abs(f[..., 5]) / 1500) ** 1.5) ** (1 / 1.5)
    assert (use(chosen).max(0) <= use(every).max(0) * (1 + 1e-5)).all()                    # stored in single precision
    assert (use(chosen).max(0) > .98 * use(every).max(0)).all()
    for c in range(6):
        assert np.abs(chosen[..., c]).max(0) == pytest.approx(np.abs(every[..., c]).max(0), rel=1e-6)


def test_the_quick_search_finds_the_same_peaks_of_a_smooth_history():
    t = np.arange(4000) * .005
    modal = np.stack([np.sin(w * t + p) * np.exp(-.05 * abs(t - 9)) for w, p in ((2.5, 0), (3.1, 1), (9., 2), (20., .5), (41., 3))], 1)
    unit = np.random.default_rng(7).normal(size=(5, 6, 2, 6)) * np.array([1, 1, .5, .3, .1])[:, None, None, None]
    quick, full = mc.instants(modal, unit, every=4), mc.instants(modal, unit)       # equal peaks may lie at different instants
    for c in range(6):
        assert np.abs(quick[..., c]).max(0) == pytest.approx(np.abs(full[..., c]).max(0), rel=1e-5)
    use = lambda f: (np.abs(f[..., [0, 4, 5]]) ** 1.5).sum(-1).max(0)
    assert use(quick) == pytest.approx(use(full), rel=5e-3)


def test_only_the_earthquake_part_is_divided_by_the_ductility_factor():
    gravity = np.full((1, 2, 6), 100.)
    quake = np.full((4, 1, 2, 6), 70.)
    held = mc.HistoryActions.build([dict(tag=100001)], [], gravity=[("DL + 0.3 LL", gravity)], quakes={"Kobe": quake}, ductility=3.5)
    values, cases = held.sets("frame", 0, [0, 4])
    assert np.unique(values).tolist() == [120.] and set(cases) == {0, 1, 2, 3}      # one sign only: the record has its own signs
    assert held.names[0] == "Kobe | DL + 0.3 LL"


def test_the_mean_is_taken_only_above_seven_records():
    uses = np.array([[.5, 1.5, .4, .6, .5, .5, .5, .5]])
    assert mc.deciding(uses) == pytest.approx([.625])
    assert mc.deciding(uses[:, :7]) == pytest.approx([1.5])


def test_storey_drift_counts_the_turn_of_the_floor():
    phi = np.zeros((1, 2, 3)); phi[0] = [[.01, 0, .002], [.03, 0, .004]]
    corners = [np.array([[10., 6.], [-10., -6.]])] * 2
    drift = mc.storey_drift(np.array([[2.]]), phi, height_m=[4., 4.], corners_m=corners)
    # Upper storey, corner at y = -6: 0.02 + 0.002 x 6 for a unit of the mode, twice that here, over 4 m.
    assert drift["X"][1] == pytest.approx(2 * (.02 + .002 * 6) / 4)
    assert drift["Y"][1] == pytest.approx(2 * .002 * 10 / 4)


def _pier_actions(axial=500., shear=700.):
    from tests.test_reinforcement_design import _core_actions

    return _core_actions("PIER", .5, shear, axial=axial)


def test_a_pier_gets_more_bars_only_where_the_history_asks_for_them():
    from components.nbc105.reinforcement_design import design_walls

    plain = design_walls(_pier_actions())[0]
    same = design_walls(_pier_actions(), history=lambda row: .8)[0]
    need = 1.5 * plain["vertical_steel_mm2"]
    more = design_walls(_pier_actions(), history=lambda row: need / row["vertical_steel_mm2"])[0]
    assert {k: v for k, v in same.items() if k != "elastic_history_use"} == {k: v for k, v in plain.items() if k != "elastic_history_use"}
    assert plain["elastic_history_use"] is None and same["elastic_history_use"] == .8
    assert more["vertical_steel_mm2"] >= need and more["elastic_history_use"] <= 1 and not more["reason"]
    assert (more["length_mm"], more["thickness_mm"]) == (plain["length_mm"], plain["thickness_mm"])


def test_a_pier_that_no_bars_can_help_is_reported():
    from components.nbc105.reinforcement_design import design_walls

    assert "ELASTIC_TIME_HISTORY" in design_walls(_pier_actions(), history=lambda row: 2.)[0]["reason"]


def test_the_saved_modes_give_the_history_of_any_member(tmp_path):
    rng = np.random.default_rng(3)
    found = dict(omega=np.array([3., 8.]), factors=rng.normal(size=(2, 2)), unit=rng.normal(size=(2, 2, 2, 6)), residual=rng.normal(size=(2, 2, 2, 6)),
                 phi=np.zeros((2, 1, 3)), mass_t=np.ones(2), weight_kN=np.ones(1), height_m=np.array([4.]), turn_m2=np.ones(1),
                 corners_m=np.zeros((1, 4, 2)), gravity={"DL + 0.3 LL": rng.normal(size=(2, 2, 6))}, frames=[dict(object="7", tag=100001, category="BEAM")],
                 walls=[dict(member="X6_Z0-2.3_X6-8", kind="PIER")], dampers_left_out=0, modes_asked=2)
    mc.save_basis(tmp_path / mc.MODES, found, "abc")
    read = mc.read_basis(tmp_path / mc.MODES)
    assert read["model_sha256"] == "abc" and read["frames"] == found["frames"] and list(read["gravity"]) == ["DL + 0.3 LL"]
    pair = [_ground(1), _ground(2)]
    history = mc.member_history(read, "X6_Z0-2.3_X6-8", pair, DT)
    modes = mc.with_pdelta(*(found[k] for k in ("omega", "factors", "unit", "phi")), weight_kN=found["weight_kN"], height_m=found["height_m"], turn_m2=found["turn_m2"])
    expected = np.einsum("tk,kec->tec", mc.modal_history(modes.omega, modes.factors, pair, DT), modes.unit[:, 1]) - np.einsum("at,aec->tec", np.array(pair), found["residual"][:, 1])
    assert history[0].shape == (len(pair[0]), 2, 6) and history[0] == pytest.approx(expected, abs=1e-4)


@pytest.mark.parametrize("kept, plate, concrete, used", [(None, None, None, False), ("SHELL", None, None, False), ("TBI", None, None, True),
                                                           ("TBI", 36., None, False), ("TBI", 36., "BESIDE_PLATE", True)])
def test_saved_modes_with_other_coupling_beams_are_not_used_again(tmp_path, monkeypatch, kept, plate, concrete, used):
    """Modes saved while the coupling beams were shells, or with concrete in the place of the wall plate, belong to another structure, although the
    model file is the same."""
    import json

    from components.inputs.output_contract import canonical_stage_folder

    monkeypatch.delenv("OPENSEES_LINTEL_BEAM_HINGE", raising=False)
    (tmp_path / "OpenSees_Complete_Model_Config_V118.json").write_text(json.dumps(dict(core_trial=dict(beam_shell_objects=["450"], wall_plate_mm=plate))), encoding="utf-8")
    folder = tmp_path / canonical_stage_folder("LTHA") / mc.FOLDER / "20261225_120000"
    folder.mkdir(parents=True)
    one = np.zeros(1)
    found = dict(omega=one, factors=np.zeros((1, 2)), unit=np.zeros((1, 1, 2, 6)), residual=np.zeros((2, 1, 2, 6)), phi=np.zeros((1, 1, 3)), mass_t=np.ones(2),
                 weight_kN=one, height_m=one, turn_m2=one, corners_m=np.zeros((1, 4, 2)), gravity={"DL": np.zeros((1, 2, 6))}, frames=[], walls=[], dampers_left_out=0,
                 modes_asked=1, wall_concrete=concrete) | (dict(coupling_beam_basis=kept) if kept else {})
    mc.save_basis(folder / mc.MODES, found, "abc")
    assert (mc.saved_basis(tmp_path, "abc") is not None) == used
