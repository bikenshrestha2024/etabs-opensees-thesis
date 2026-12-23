"""Synthetic series-compliance checks. [REF tools/kobe_recovery/shear_partition.py.md]"""

from copy import deepcopy

import pytest

from components.model import lintel_beam_hinge as lintel
from tools.kobe_recovery import shear_partition as sp


@pytest.fixture
def assembly():
    """Two unattached cuts of different widths, so a swapped shear area would fail."""
    nodes, plans = {}, {}
    for oid, y, width in (("462", 0, 0.3), ("710", 6, 0.4)):
        stations = []
        for x in (0, 1, 2):
            tags = tuple(range(len(nodes) + 1, len(nodes) + 4))
            for n, z in zip(tags, (0, 0.75, 1.5), strict=True):
                nodes[str(n)] = [x, y, z]
            stations.append(tags)
        left, mid, right = stations
        plans[oid] = {
            "axis": 0,
            "basis": "TBI",
            "ln_m": 2.0,
            "depth_m": 1.5,
            "tw_m": width,
            "e_kpa": 30e6,
            "nu": 0.2,
            "s_left": 0.0,
            "s_right": 2.0,
            "z_bottom": 0.0,
            "z_top": 1.5,
            "header_stations": stations,
            "left_bottom": left[0],
            "left_top": left[2],
            "right_bottom": right[0],
            "right_top": right[2],
            "mid_bottom": mid[0],
            "mid_top": mid[2],
            "vu_kN": None,
            "vn_kN": 700.0,
            "status": "SYNTHETIC",
            "nbc105_5_5": None,
            "backbone": {
                "points": [(5e-6, 700.0), (0.090005, 700.0), (0.130005, 210.0)]
            },
        }
    return {"nodes": nodes, "diaphragms": []}, plans


@pytest.mark.parametrize("fraction", [0.0, 0.5, 0.9])
def test_series_backbone_and_source_unchanged(assembly, fraction):
    _, plans = assembly
    source = deepcopy(plans)
    for r in plans.values():
        changed, area, adjusted = sp.partition(r, fraction)
        g = r["e_kpa"] / (2 * (1 + r["nu"]))
        assert g * area == pytest.approx(0.4 * r["e_kpa"] * r["tw_m"] * r["depth_m"])
        assert area / adjusted == pytest.approx(1 - fraction)
        for (u0, f0), (u1, f1) in zip(
            r["backbone"]["points"], changed["backbone"]["points"], strict=True
        ):
            assert f0 == f1
            assert u0 + f0 * r["ln_m"] / (g * area) == pytest.approx(
                u1 + f1 * r["ln_m"] / (g * adjusted), rel=1e-12
            )
    assert plans == source


@pytest.mark.parametrize("fraction", [-0.01, 1.0, 1.01, float("nan")])
def test_reject_invalid_fraction(assembly, fraction):
    with pytest.raises(ValueError):
        sp.partition(assembly[1]["462"], fraction)


@pytest.mark.parametrize(
    "edits",
    [
        {"basis": "NAISH"},
        {"axis": 1},
        {"backbone": {"points": [(0.0, 700.0)]}},
        {"backbone": {"points": [(0.1, 700.0), (0.1, 700.0), (0.2, 200.0)]}},
        {"backbone": {"points": [(0.01, 700.0), (0.1, 700.0), (0.2, float("nan"))]}},
    ],
)
def test_reject_incompatible_plan(assembly, edits):
    with pytest.raises(ValueError):
        sp.partition(assembly[1]["462"] | edits, 0.5)


def test_transfer_is_local_and_restores_builder_after_error(assembly):
    data, plans = assembly
    original = lintel.build_lintel_beam_hinges
    with pytest.raises(ValueError, match="Unexpected cut"), sp.transfer(0.9):
        lintel.build_lintel_beam_hinges(None, data, {"462": plans["462"]})
    assert lintel.build_lintel_beam_hinges is original


@pytest.mark.parametrize("fraction", [0.0, 0.5, 0.9])
def test_guided_end_unit_load_through_real_builder(assembly, fraction):
    """At fixed end rotations, the bending moment vanishes at the central shear spring."""
    op = pytest.importorskip("openseespy.opensees")
    data, plans = assembly
    source = deepcopy(plans)
    op.wipe()
    try:
        op.model("basic", "-ndm", 3, "-ndf", 6)
        for tag, xyz in data["nodes"].items():
            op.node(int(tag), *xyz)
        with sp.transfer(fraction):
            groups, labels = lintel.build_lintel_beam_hinges(op, data, plans)
        assert plans == source
        op.timeSeries("Linear", 1)
        op.pattern("Plain", 1, 1)
        forces = {"462": 1.0, "710": -1.0}
        for oid, r in plans.items():
            left, _, right = (s[1] for s in r["header_stations"])
            op.fix(left, 1, 1, 1, 1, 1, 1)
            op.fix(right, 1, 1, 0, 1, 1, 1)
            # The pier that would hold the other jamb nodes is not built here.
            for stations, fixed in ((r["header_stations"][0], 1), (r["header_stations"][-1], 0)):
                for n in (stations[0], stations[2]):
                    op.fix(n, 1, 1, fixed, 1, 1, 1)
            op.load(right, 0.0, 0.0, forces[oid], 0.0, 0.0, 0.0)
        op.constraints("Transformation")
        op.numberer("RCM")
        op.system("BandGeneral")
        op.algorithm("Linear")
        op.integrator("LoadControl", 1.0)
        op.analysis("Static")
        assert op.analyze(1) == 0
        op.reactions()
        for oid, r in plans.items():
            tags = groups[oid]
            assert sum(op.eleType(t) == "ElasticTimoshenkoBeam3d" for t in tags) == 2
            (hinge,) = (
                t for t in tags if labels[t]["category"] == "LINTEL_SHEAR_HINGE"
            )
            a, b = op.eleNodes(hinge)
            left, _, right = (s[1] for s in r["header_stations"])
            p = forces[oid]
            # Independent TBI Table 4-3 expressions in the local vertical shear plane.
            length, depth, width, e = r["ln_m"], r["depth_m"], r["tw_m"], r["e_kpa"]
            ei = 0.07 * (length / depth) * e * width * depth**3 / 12
            shear = length / (0.4 * e * width * depth)
            spring = 5e-6 / 700.0
            compliance = length**3 / (12 * ei) + shear + spring
            assert op.nodeReaction(left, 3) == pytest.approx(-p, abs=1e-8)
            for n in (left, right):
                assert op.nodeReaction(n, 5) == pytest.approx(p * length / 2, abs=1e-8)
            assert op.eleForce(hinge)[8] == pytest.approx(p, abs=1e-8)
            assert op.eleForce(hinge)[10] == pytest.approx(0.0, abs=1e-8)
            assert op.nodeDisp(right, 3) == pytest.approx(
                p * compliance, rel=1e-8, abs=1e-15
            )
            assert op.nodeDisp(b, 3) - op.nodeDisp(a, 3) == pytest.approx(
                p * (spring + fraction * shear), rel=1e-8, abs=1e-15
            )
    finally:
        op.wipe()
