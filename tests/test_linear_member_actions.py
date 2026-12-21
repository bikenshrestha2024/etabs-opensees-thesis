from pathlib import Path

import numpy as np
import pytest

from components.inputs.output_contract import write_table
from components.shared.linear_member_actions import (
    ENVELOPE_SCOPE,
    MEMBER_ACTIONS,
    MEMBER_COMPONENTS,
    MEMBER_ENVELOPES,
    SIGNED_SCOPE,
    frame_targets,
    local_end_actions,
    member_rows,
    member_table_name,
)


def source_frame():
    return dict(
        category="BEAM", object="B1", properties={"section": "B"}, start=0.0, end=4.0
    )


def test_native_cantilever_local_section_actions():
    ops = pytest.importorskip("openseespy.opensees")
    tag, frame = frame_targets({"frames": [source_frame()]})[0]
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
        targets = [(tag, frame)]
        actions = local_end_actions(ops, targets)
        start, end = member_rows("Test ESM", targets, actions)
        assert start["scope"] == end["scope"] == SIGNED_SCOPE
        assert [start[k] for k in MEMBER_COMPONENTS] == pytest.approx(
            [5, 3, -7, 2, 24, 18]
        )
        assert [end[k] for k in MEMBER_COMPONENTS] == pytest.approx(
            [5, 3, -7, 2, -4, 6]
        )
    finally:
        ops.wipe()


@pytest.mark.parametrize(
    "name",
    [
        MEMBER_ACTIONS,
        "Native_Member_Actions_ULS_X+_E0.csv",
        MEMBER_ENVELOPES,
        "Native_Member_Component_Envelopes_ULS_Y_E0.csv",
    ],
)
def test_each_studio_member_table_is_recognized(name):
    assert member_table_name(name)
    assert not member_table_name(Path(name).with_suffix(".json").name)
    assert not member_table_name("Element_Force_Envelopes_V132.csv")


def test_component_envelope_diagram_keeps_its_response_basis(tmp_path):
    from components.ui.plot_utilities import frame_action_figure

    target = [(1, source_frame())]
    envelope = np.arange(1.0, 13.0).reshape(1, 12)
    rows = list(member_rows("ULS X_E0", target, np.zeros_like(envelope), envelope))
    output = tmp_path / MEMBER_ENVELOPES
    write_table(output, rows, columns=tuple(rows[0]))
    assert rows[0]["scope"] == ENVELOPE_SCOPE
    assert all(row["P_kN"] > 0 for row in rows)
    figure = frame_action_figure(output, "B1")
    assert len(figure.axes) == 6
    assert "CQC component envelopes" in figure._suptitle.get_text()
