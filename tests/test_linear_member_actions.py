from pathlib import Path

import numpy as np
import pytest

from components.inputs.output_contract import write_table
from components.nbc105.linear_foundation_combinations import MEMBER_ACTIONS, MEMBER_ENVELOPES
from components.shared.member_actions import (
    COMPONENTS, capture_local_end_forces, frame_members, member_table_name, section_actions,
    write_member_actions,
)


def test_combination_eigen_sets_sparse_storage_after_reset(monkeypatch):
    from unittest.mock import Mock, call
    from components.nbc105 import linear_foundation_combinations as combinations

    ops = Mock()
    monkeypatch.setattr(combinations, "_clean_state", lambda obj: obj.wipeAnalysis())

    def stop_at_eigen(obj, modes):
        assert obj.mock_calls == [call.wipeAnalysis(), call.constraints("Transformation"),
                                  call.numberer("RCM"), call.system("UmfPack")]
        assert modes == 48
        raise RuntimeError("checked sparse setup")

    monkeypatch.setattr(combinations, "solve_eigen", stop_at_eigen)
    with pytest.raises(RuntimeError, match="checked sparse setup"):
        combinations._mrsm_basis(ops, [], {}, [], {}, {}, {}, "SLS", 48)


def source_frame():
    return dict(
        category="BEAM", object="B1", properties={"section": "B"}, start=2.0, end=6.0, nodes=[1, 2]
    )


def test_native_cantilever_local_section_actions():
    ops = pytest.importorskip("openseespy.opensees")
    members = frame_members({"frames": [source_frame()], "nodes": {"1": [0, 0, 0], "2": [4, 0, 0]}})
    tag = members[0]["solver_tag"]
    try:
        ops.wipe()
        ops.model("basic", "-ndm", 3, "-ndf", 6)
        ops.node(1, 0.0, 0.0, 0.0)
        ops.node(2, 4.0, 0.0, 0.0)
        ops.fix(1, 1, 1, 1, 1, 1, 1)
        ops.geomTransf("Linear", 1, 0.0, 0.0, 1.0)
        ops.element(
            "elasticBeamColumn", tag, 1, 2, 0.2, 25e6, 10e6, 0.01, 0.02, 0.02, 1
        )
        ops.timeSeries("Linear", 1)
        ops.pattern("Plain", 1, 1)
        ops.load(2, 5.0, 3.0, -7.0, 2.0, -4.0, 6.0)
        ops.constraints("Plain")
        ops.numberer("Plain")
        ops.system("BandGeneral")
        ops.algorithm("Linear")
        ops.integrator("LoadControl", 1.0)
        ops.analysis("Static")
        assert ops.analyze(1) == 0
        actions = capture_local_end_forces(ops, members)
        cuts = section_actions(actions, [4.0])
        assert cuts[0, 0] == pytest.approx([5, 3, -7, 2, 24, 18])
        assert cuts[0, -1] == pytest.approx([5, 3, -7, 2, -4, 6])
    finally:
        ops.wipe()


@pytest.mark.parametrize(
    "name",
    [
        MEMBER_ACTIONS,
        "Native_Member_Actions_ULS_X+_E0.csv",
        MEMBER_ENVELOPES,
        "NBC105_ESM_ULS_X+_E0_Member_Actions.csv",
        "ULS_Y_E0_Member_Actions.csv",
        "Native_Member_Component_Envelopes_ULS_Y_E0.csv",
    ],
)
def test_each_studio_member_table_is_recognized(name):
    assert member_table_name(name)
    assert not member_table_name(Path(name).with_suffix(".json").name)
    assert not member_table_name("Element_Force_Envelopes_V132.csv")


@pytest.mark.parametrize("legacy", [True, False])
def test_component_envelope_diagram_keeps_its_response_basis(tmp_path, legacy):
    from components.ui.plot_utilities import frame_action_figure

    if legacy:
        rows = [dict(object="B1", category="BEAM", combination="ULS X_E0", tag=1,
                     station_m=station, scope="CQC_COMPONENT_ENVELOPE_NOT_CONCURRENT",
                     P_kN=value, **{key: value for key in COMPONENTS[1:]})
                for station, value in [(2, 1), (6, 3)]]
        output = tmp_path / MEMBER_ENVELOPES
        write_table(output, rows, columns=tuple(rows[0]))
    else:
        members = frame_members({"frames": [source_frame()], "nodes": {"1": [0, 0, 0], "2": [4, 0, 0]}})
        output, *_ = write_member_actions(
            tmp_path, "ULS_X_E0", members, np.arange(1.0, 31.0).reshape(1, 5, 6),
            case="X_E0", state="ULS", method="MRSM", basis="CQC_ENVELOPE_SCALED_NBC_7_5",
        )
    figure = frame_action_figure(output, "B1")
    assert len(figure.axes) == 6
    assert "CQC component envelopes" in figure._suptitle.get_text()
    assert tuple(figure.axes[0].lines[1].get_xdata()[[0, -1]]) == (2, 6)
