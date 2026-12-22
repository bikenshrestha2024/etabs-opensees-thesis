"""Member actions: sign convention on a cantilever, residuals, CQC and file output."""
import json
import math

import numpy as np
import pytest

from components.shared import member_actions as ma


def _cantilever(ops, load):
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    ops.node(1, 0., 0., 0.)
    ops.node(2, 4., 0., 0.)
    ops.fix(1, 1, 1, 1, 1, 1, 1)
    ops.geomTransf("Linear", 100001, 0., 0., 1.)
    ops.element("elasticBeamColumn", 100001, 1, 2, .1, 30e6, 12e6, .01, .02, .03, 100001)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(2, *load)
    ops.constraints("Plain"); ops.numberer("Plain"); ops.system("BandGeneral")
    ops.algorithm("Linear"); ops.integrator("LoadControl", 1.); ops.analysis("Static")
    assert ops.analyze(1) == 0


DATA = dict(nodes={"1": [0., 0., 0.], "2": [4., 0., 0.]},
            frames=[dict(object="B1", category="BEAM", nodes=[1, 2], properties=dict(section="S"),
                         basis=[[1, 0, 0], [0, 1, 0], [0, 0, 1]])])


def test_cantilever_internal_actions_match_statics():
    ops = pytest.importorskip("openseespy.opensees")
    try:
        # Tip: axial pull 5, lateral y 2, vertical z -3, torque 7.
        _cantilever(ops, (5., 2., -3., 7., 0., 0.))
        members = ma.frame_members(DATA)
        assert members[0]["solver_tag"] == 100001 and members[0]["length_m"] == pytest.approx(4.)
        f = ma.capture_local_end_forces(ops, members)
        a = ma.section_actions(f, [4.], ma.STATIONS)[0]
        x = np.asarray(ma.STATIONS) * 4.
        assert a[:, 0] == pytest.approx([5.] * 5)                  # tension positive
        assert np.abs(a[:, 1]) == pytest.approx([2.] * 5)           # constant shear
        assert np.abs(a[:, 2]) == pytest.approx([3.] * 5)
        assert np.abs(a[:, 3]) == pytest.approx([7.] * 5)
        assert np.abs(a[:, 5]) == pytest.approx(2. * (4. - x), abs=1e-9)   # zero at the free tip
        assert np.abs(a[:, 4]) == pytest.approx(3. * (4. - x), abs=1e-9)
        assert ma.end_residuals(f, [4.])[0] == pytest.approx(0., abs=1e-9)
    finally:
        ops.wipe()


def test_missing_element_is_nan_and_wrong_nodes_raise():
    ops = pytest.importorskip("openseespy.opensees")
    try:
        _cantilever(ops, (1., 0., 0., 0., 0., 0.))
        extra = dict(DATA, frames=DATA["frames"] + [dict(object="B2", category="BEAM", nodes=[2, 1],
                                                         properties={}, basis=[[], [], [0, 0, 1]])])
        members = ma.frame_members(extra)
        members[1]["solver_tag"] = 999
        f = ma.capture_local_end_forces(ops, members)
        assert np.isfinite(f[0]).all() and np.isnan(f[1]).all()
        members[1]["solver_tag"] = 100001
        with pytest.raises(ValueError, match="does not connect"):
            ma.capture_local_end_forces(ops, members)
    finally:
        ops.wipe()


def test_cqc_reduces_to_srss_and_absolute_sum():
    modal = np.array([[3., -1.], [4., 1.]])
    assert ma.cqc_envelope(modal, np.eye(2)) == pytest.approx([5., math.sqrt(2.)])
    assert ma.cqc_envelope(modal, np.ones((2, 2))) == pytest.approx([7., 0.])


def test_write_member_actions(tmp_path):
    members = ma.frame_members(DATA)
    f = np.array([[-5., -2., 3., -7., -12., -8., 5., 2., -3., 7., 0., 0.]])
    actions = ma.section_actions(f, [4.])
    paths = ma.write_member_actions(tmp_path, "ULS_X_E0", members, actions, case="X_E0", state="ULS",
                                    method="ESM", basis="TEST", residuals=ma.end_residuals(f, [4.]))
    index = json.loads(paths[2].read_text(encoding="utf-8"))
    assert index["schema"] == ma.SCHEMA and index["members_reported"] == 1
    assert index["max_end_equilibrium_residual"] == pytest.approx(0.)
    assert index["category_peaks"]["BEAM"]["max_abs_Mz_kNm"]["value"] == pytest.approx(8.)
    assert len(paths[0].read_text(encoding="utf-8-sig").strip().splitlines()) == 1 + len(ma.STATIONS)
