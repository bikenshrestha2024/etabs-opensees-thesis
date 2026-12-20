"""Check Q4 loading, mesh refinement, attachment connectivity and imposed motion."""

import numpy as np
import pytest

from tools.kobe_recovery.m6_opening_refinement import (
    Jamb,
    grid,
    floor_shares,
    verify_floor_ledger,
)
from tools.kobe_recovery.m6_storey15 import select_motion

TRAP = ((0, 0, 7.6), (0.5, 0, 7.6), (1, 0.5, 7.6), (0, 0.5, 7.6))


@pytest.mark.parametrize("n", [1, 2, 4, 8])
def test_nodal_quadrature_preserves_force_and_moments(n):
    parts = list(grid(TRAP, n))
    assert len(parts) == n * n
    assert len({p for c in parts for p in c}) == (n + 1) ** 2
    shares = floor_shares(TRAP)
    assert shares == pytest.approx([5 / 64 + 1 / 192] * 2 + [5 / 48] * 2)
    m = np.sum(
        [np.array(floor_shares(p)) @ np.column_stack((np.ones(4), p)) for p in parts],
        axis=0,
    )
    assert m == pytest.approx([0.375, 7 / 48, 5 / 48, 0.375 * 7.6])
    if n == 2:
        assert [sum(floor_shares(p)) for p in parts] == pytest.approx(
            [0.078125] * 2 + [0.109375] * 2
        )


def test_audit_rejects_duplicate_or_shifted_weight():
    ns = [1, 2, 3, 4]
    data = {
        "nodes": dict(zip(map(str, ns), TRAP, strict=True)),
        "shells": [
            dict(
                category="FLOOR",
                object="1",
                area=0.375,
                nodes=ns,
                properties=dict(weight=25.0, thickness=0.15),
            )
        ],
    }
    ledger = data["load_provenance"] = [
        dict(
            source="AREA:1",
            node=n,
            pattern=k,
            component="self_weight_floor" if k == "Self Weight" else "area_load",
            downward_kN=s * v,
        )
        for n, s in zip(ns, floor_shares(TRAP), strict=True)
        for k, v in zip(
            ("Floor Finish", "Partition", "Self Weight", "Live"),
            (1.5, 1.5, 3.75, 4.0),
            strict=True,
        )
    ]
    assert verify_floor_ledger(data)[2:] == (16, 0.0)
    ledger.append(ledger[0])
    with pytest.raises(ValueError, match="duplicate"):
        verify_floor_ledger(data)
    ledger.pop()
    ledger[0]["downward_kN"] += 0.01
    ledger[4]["downward_kN"] -= 0.01
    with pytest.raises(ValueError, match="nodal load"):
        verify_floor_ledger(data)


def test_unsafe_cells():
    with pytest.raises(ValueError, match="Inverted"):
        floor_shares(TRAP[::-1])
    with pytest.raises(ValueError, match="Horizontal"):
        floor_shares([*TRAP[:3], (0, 0.5, 7.8)])


def test_jamb_uses_refined_interface_nodes_only():
    class API:
        calls = []
        coords = {1: [8.0, 6.0, 6.1], 2: [8.0, 6.0, 6.475], 3: [8.0, 6.0, 6.85]}

        def nodeCoord(self, n):
            return self.coords[n]

        def element(self, *args):
            self.calls.append(args)

    api = API()
    j = Jamb(api, {tuple(v): k for k, v in api.coords.items()}, 2)
    j.element("elasticBeamColumn", 8000000, 1, 3, 88)
    j.element("zeroLength", 9000001, 4, 5, 89)
    assert [(a, b, c) for _, _, a, b, c in api.calls] == [
        (1, 2, 88),
        (2, 3, 88),
        (4, 5, 89),
    ]
    assert len({t for _, t, *_ in api.calls}) == 3


def test_motion_swap_keeps_clock_and_other_axes():
    a = np.array([[0.0, 0.0, 0.0, 0.0], [0.01, 1.0, 2.0, 3.0]])
    b = np.array([[0.0, 0.0, 0.0, 0.0], [0.01, -3.0, -2.0, -1.0]])
    np.testing.assert_equal(select_motion(a, b, "rz")[-1], [0.01, 1.0, 2.0, -1.0])
    np.testing.assert_equal(
        select_motion(a, b, "translations")[-1], [0.01, -3.0, -2.0, 3.0]
    )
    assert a[-1, 3] == 3
    b[-1, 0] = 0.02
    with pytest.raises(ValueError, match="clocks"):
        select_motion(a, b, "all")
