"""Regression checks for linear-only runs, evidence and ranking."""
import pytest

from components.model import run_all_checks as runner
from components.nbc105 import esm_drift_pdelta as static


def test_adjacent_pairs_retain_sign_and_do_not_amplify_gravity():
    import numpy as np
    from types import SimpleNamespace
    from components.model.core_review import amplified_vectors

    g = np.zeros((3, 1, 2, 6))
    e = np.zeros_like(g)
    g[0] = 1e7
    g[1:, 0, :, 0] = -50
    e[1:, 0, :, 0] = 4
    e[1:, 0, :, 4] = -8
    e[1:, 0, :, 5] = 12
    actions = SimpleNamespace(frame_g=g, frame_e=e, signed=[True, True, False],
                              names=["ULS_GRAVITY", "ESM", "MRSM"])
    vec, cases, ends = amplified_vectors(actions, 0)
    assert set(ends) == {0, 1}
    assert {tuple(v) for v in vec[cases == 1]} == {(-39, -22, 33), (-61, 22, -33)}
    assert len(set(map(tuple, vec[cases == 2]))) == 8
    assert 0 not in cases
    g[1:, 0, 1, 0] = -10
    vec, _, _ = amplified_vectors(actions, 0, (.25, .75))
    assert set(vec[:, 0]) == {-51, -29, -31, -9}


def test_capacity_trial_preserves_gravity_service_and_nonadjacent_forces():
    import numpy as np
    from types import SimpleNamespace
    from components.model.core_review import amplify_adjacent

    a = SimpleNamespace(names=["ULS_GRAVITY", "ESM_ULS_X", "MRSM_ULS_Y", "ESM_SLS_X"],
                        frames=[dict(category="BEAM", object=i) for i in ("1", "2")],
                        frame_e=np.ones((4, 2, 2, 6)))
    amplify_adjacent(a, {("BEAM", "1")})
    assert np.all(a.frame_e[1:3, 0, :, [0, 4, 5]] == 2.75)
    assert np.count_nonzero(a.frame_e != 1) == 12


def test_adjacent_demand_uses_active_braces_and_amplifies_only_seismic_component():
    from types import SimpleNamespace
    import numpy as np
    from components.model.core_review import brace_neighbours
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE

    parts = [("BRACE", "1", [1, 2]), ("BEAM", "7", [2, 3]), ("BEAM", "7", [3, 4]),
             ("COLUMN", "2", [5, 6]), ("BRACE", "3", [5, 7])]
    data = dict(frames=[dict(category=c, object=o, nodes=n) for c, o, n in parts])
    labels = [dict(tag=FRAME_SOLVER_TAG_BASE + i, category=c, object=o)
              for i, (c, o, _) in enumerate(parts[:-1])]
    g = np.zeros((2, 4, 2, 6))
    e = np.zeros_like(g)
    g[0, :, :, :] = 999  # Separate gravity-only case
    g[1, 2, 1, 0], e[1, 2, 1, 0] = -10, 4
    e[1, 1, 0, 5] = -8
    actions = SimpleNamespace(frames=labels, names=["ULS_GRAVITY", "pair"], frame_g=g, frame_e=e)
    rows = brace_neighbours("M4", "MRSM", data, actions)
    assert len(rows) == 3 and {r["member"] for r in rows} == {"7"}
    assert [(r["cut"], r["peak_abs"]) for r in rows] == [("J-", 21), ("I+", 0), ("I+", 22)]
    e[1, 1, 0, 0] = np.nan
    with pytest.raises(ValueError):
        brace_neighbours("M4", "MRSM", data, actions)


def test_live_mesh_rejects_reversed_connectivity_wrong_fixity_and_missing_shell():
    from types import SimpleNamespace
    from components.model.linear_domain import read_domain
    coordinates = {1: [0., 0., 0.], 2: [1., 0., 0.], 3: [1., 0., 1.], 4: [0., 0., 1.]}
    model = dict(nodes=coordinates, diaphragms=[], frames=[], shells=[
        dict(nodes=[1, 2, 3, 4], category="SHEAR WALL", object="44", properties={})])
    ops = SimpleNamespace(getNodeTags=lambda: list(coordinates), getEleTags=lambda: [100001],
                          nodeCoord=coordinates.get, eleType=lambda t: "ShellMITC4", eleNodes=lambda t: [1, 2, 3, 4],
                          getFixedNodes=lambda: [1], getFixedDOFs=lambda t: [1, 2, 3, 4, 5, 6],
                          getConstrainedNodes=lambda: [], getRetainedNodes=lambda: [])
    nodes, elements = read_domain(ops, model, {}, [], [1])
    assert len(nodes) == 4 and elements[0]["source"] == "44"
    for method, bad in (("eleNodes", lambda t: [1, 4, 3, 2]), ("getFixedDOFs", lambda t: [1]),
                        ("getEleTags", lambda: []), ("nodeCoord", lambda t: [0., 0., 0.])):
        with pytest.raises(ValueError):
            read_domain(SimpleNamespace(**{**vars(ops), method: bad}), model, {}, [], [1])
    model["diaphragms"] = [dict(master_tag=5, master_xyz=[.5, 0., 1.], slave_node_tags=[3, 4])]
    ops.getNodeTags = lambda: [1, 2, 3, 4, 5]
    ops.getFixedNodes = lambda: [1, 5]
    ops.getConstrainedNodes = lambda: [3, 4]
    ops.getRetainedNodes = lambda tag=None: [5] if tag is None else [6]
    with pytest.raises(ValueError, match="Wrong diaphragm master at 3"):
        read_domain(ops, model, {}, [], [1])


def test_offline_view_uses_solver_tags_and_escapes_source_labels(tmp_path):
    from components.model.linear_domain import _viewer
    nodes = [dict(node=n, x_m=n, y_m=0., z_m=1., role="structural", source_master="") for n in (4, 7)]
    elements = [dict(element=100001, family="BEAM", opensees_type="ElasticBeam3d", source="</script>",
                     node_1=7, node_2=4, node_3="", node_4="", node_5="")]
    _viewer(tmp_path, "M6", nodes, elements)
    html = (tmp_path / "M6.html").read_text(encoding="utf-8")
    assert html.count("</script>") == 1
    assert '100001,"BEAM","ElasticBeam3d"' in html and '[7,4]' in html
    assert "M6_Nodes.csv" in html and "M6_Elements.csv" in html


def test_linear_preset_avoids_histories_and_adds_separate_initial_check(tmp_path):
    jobs = runner.make_jobs(tmp_path, tmp_path, stages=runner.LINEAR_STAGES)
    assert not any("THA" in job["stage"] for job in jobs)
    initial, = [j for j in jobs if j["stage"] == "IS_INITIAL"]
    assert "--is-initial" in initial["command"] and initial["state"] == "ULS"
    assert len([j for j in jobs if j["stage"] == "DRIFT"]) == 2


def test_initial_check_preserves_signed_accidental_cases_and_gravity():
    rows = static.initial_rows({"Self Weight": "DEAD", "Roof": "ROOF_LIVE", "LL": "OTHER_LIVE"})
    assert len({r["case"] for r in rows}) == 8
    assert {r["Ex_factor"] for r in rows} == {-1.5, 0, 1.5}
    assert {r["Y_eccentricity"] for r in rows if r["Ey_factor"]} == {"Eminus", "Eplus"}
    assert rows[0]["load_pattern_factors"] == {"Self Weight": 1.2, "Roof": .5, "LL": .5}
    with pytest.raises(ValueError):
        static.initial_rows({"DL": "DEAD", "Other": "UNCLASSIFIED"})


def test_storey_recorders_keep_independent_peaks_and_signed_motion():
    from components.model.linear_layout_matrix import _storey_records
    tag = dict(layout="M1", state="SLS", axis="X")
    esm = [dict(case=k, axis="X", storey=i, height_m=i * 3., design_drift=ratio, storey_shear_kN=-52.,
                master_pdelta_mm=mm, master_rz_rad=-.001)
           for i in range(1, 26) for k, ratio, mm in [("A", .004, 50.), ("B", .003, -55.)]]
    mrsm = {k: dict(stories=[dict(story_number=i, design_displacement_m=mm / 1000, design_drift_ratio=r,
                                  scaled_story_shear_kN=80., diaphragm_Rz_envelope_rad=.002)
                             for i in range(1, 26)]) for k, r, mm in
            [("X_E0", .003, 23.), ("X_Eminus", .004, 22.), ("X_Eplus", .002, 25.)]}
    roof = list(_storey_records(tag, esm, mrsm))[-1]
    assert roof["ESM_elastic_signed_mm"] == -55 and roof["ESM_drift_case"] == "A"
    assert roof["MRSM_design_mm"] == 25 and roof["MRSM_drift_case"] == "X_Eminus"
    with pytest.raises(ValueError, match="floor"):
        list(_storey_records(tag, esm[:-1], mrsm))


def test_matrix_rejects_missing_or_duplicate_and_separates_damper_estimates():
    from components.model import linear_layout_matrix as matrix
    rows = [dict(layout=name, storey=k, limit_state=state, method=method, axis=axis,
                 drift=.002 if name == "M0" else .001 + k * .00001,
                 roof_mm=90., mass_percent=94., base_shear_kN=500., limit=.025 if state == "ULS" else .006,
                 **(dict(damped_drift=.0009 - k * .00001, reduction=.8) if
                    name in ("M2", "M4", "M6") and method == "MRSM" else {}))
            for name, k, state, method, axis in matrix.required()]
    ranks = matrix.rankings(rows)
    assert len(ranks) == 24
    assert all(r["best"] == 3 for r in ranks)
    assert {r["fvd_estimate"] for r in ranks if r["layout"] == "M2" and r["method"] == "MRSM"} == {23}
    for bad in (rows[:-1], rows + rows[:1], [dict(rows[0], drift=float("nan")), *rows[1:]]):
        with pytest.raises(ValueError):
            matrix.rankings(bad)


def test_stale_config_and_mixed_sources_do_not_count():
    from components.model.linear_layout_matrix import bound
    with pytest.raises(ValueError):
        bound({"model_sha256": "a", "config_sha256": "old"}, "a", "current")
    with pytest.raises(ValueError):
        bound({"model_sha256": "b", "config_sha256": "current"}, "a", "current")


def test_cycle_jacobian_matches_both_force_signs_and_reversal(monkeypatch):
    import numpy as np
    import scipy.integrate
    from components.sections.devices import maxwell_harmonic_cycle

    original = scipy.integrate.solve_ivp

    def verify(rhs, *args, **kwargs):
        for x in (-.45, 0., .45):
            y = np.array([x, 0., 0.])
            jac = kwargs["jac"](.3, y)
            for j, step in enumerate(1e-6 * np.eye(3)):
                numeric = (np.array(rhs(.3, y+step)) - rhs(.3, y-step)) / 2e-6
                np.testing.assert_allclose(np.asarray(jac)[:, j], numeric, rtol=1e-6, atol=1e-7)
        return original(rhs, *args, **kwargs)

    monkeypatch.setattr(scipy.integrate, "solve_ivp", verify)
    for exponent in (.3, 1.):
        maxwell_harmonic_cycle(amplitude_m=.04, period_s=3., K_kN_m=25000., Cd_kN_s_m_alpha=369., alpha=exponent)
